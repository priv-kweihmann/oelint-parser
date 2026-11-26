import pytest  # noqa: I900

from .utils import TestBaseClass

class TestOelintLineNumbers(TestBaseClass):

    FILE_CONTENTS = [
                        (
                        '''
                        ''', 0),
                        (
                        '''
                        A = "1"
                        ''', 1),
                        (
                        '''
                        FOO = "1"

                        BAR = "abc"
                        ''', 3),
                    ]

    @pytest.mark.parametrize('bbappend', FILE_CONTENTS)
    @pytest.mark.parametrize('recipe', FILE_CONTENTS)
    def test_max_line(self, recipe, bbappend):
        from oelint_parser.cls_stash import Stash
        from oelint_parser.cls_item import Item

        self.__stash = Stash()
        recipe_path = self.create_tempfile("myrecipe_3.1.bb", recipe[0])
        self.__stash.AddFile(recipe_path)
        bbappend_path = self.create_tempfile("myrecipe_3.1.bbappend", bbappend[0])
        self.__stash.AddFile(bbappend_path)
        self.__stash.Finalize()

        recipe_items = self.__stash.GetItemsFor(
            attribute=Item.ATTR_ORIGIN,
            attributeValue=recipe_path,
            nolink=True,
        )
        expected = recipe[1]
        assert max((i.Line for i in recipe_items), default=0) == expected, \
                f"Last item in the recipe is on line {expected}"

        bbappend_items = self.__stash.GetItemsFor(
            attribute=Item.ATTR_ORIGIN,
            attributeValue=bbappend_path,
        )
        expected = recipe[1] + bbappend[1] if bbappend[1] else 0
        assert max((i.Line for i in bbappend_items), default=0) == expected, \
                f"Last item in the bbappend is on line {expected}"

    def test_unrelated_recipe(self):
        from oelint_parser.cls_stash import Stash
        from oelint_parser.cls_item import Item

        self.__stash = Stash()
        recipe_path = self.create_tempfile(
            "myrecipe_3.1.bb",
            '''
            A = "21"
            Z = "foo"
            ''')
        self.__stash.AddFile(recipe_path)
        bbappend_path = self.create_tempfile(
            "myrecipe_%.bbappend",
            '''
            FOO = "abc"
            BAR = "xyz"
            BAZ = "123"
            ''')
        self.__stash.AddFile(bbappend_path)
        other_recipe_path = self.create_tempfile(
            "otherrecipe_2.4.bb",
            '''
            M = "42"
            P = "bar"
            Q = "alpha"
            S = "${WORKDIR}/git"
            ''')
        self.__stash.AddFile(other_recipe_path)
        self.__stash.Finalize()

        recipe_items = self.__stash.GetItemsFor(
            attribute=Item.ATTR_ORIGIN,
            attributeValue=recipe_path,
            nolink=True,
        )
        expected = 2
        assert max((i.Line for i in recipe_items), default=0) == expected, \
                f"Last item in the recipe is on line {expected}"

        bbappend_items = self.__stash.GetItemsFor(
            attribute=Item.ATTR_ORIGIN,
            attributeValue=bbappend_path,
        )
        expected = 5
        assert max((i.Line for i in bbappend_items), default=0) == expected, \
                f"Last item in the bbappend is on line {expected}"

        other_recipe_items = self.__stash.GetItemsFor(
            attribute=Item.ATTR_ORIGIN,
            attributeValue=other_recipe_path,
        )
        expected = 4
        assert max((i.Line for i in other_recipe_items), default=0) == expected, \
                f"Last item in the other recipe is on line {expected}"

    def test_nested_include_order(self):
        from oelint_parser.cls_stash import Stash
        from oelint_parser.cls_item import Variable

        stash = Stash(quiet=True)
        self.create_tempfile("c.inc", '# pad\n' * 16 + 'SRC_URI = "https://x/y.tar.gz"\n')
        self.create_tempfile("b.inc", 'A = "1"\nrequire c.inc\nB = "2"\n')
        recipe_path = self.create_tempfile(
            "myrecipe_3.1.bb",
            '''
            require b.inc
            SRC_URI += "file://abc"
            ''')
        stash.AddFile(recipe_path)
        stash.Finalize()

        items = stash.GetItemsFor(filename=recipe_path, classifier=Variable.CLASSIFIER)
        assert [x.VarName for x in items] == ['A', 'SRC_URI', 'B', 'SRC_URI']
        assert [x.Origin.rsplit('/', 1)[-1] for x in items] == ['b.inc', 'c.inc', 'b.inc', 'myrecipe_3.1.bb']

    def test_nested_include_order_last_statement(self):
        from oelint_parser.cls_stash import Stash
        from oelint_parser.cls_item import Variable

        stash = Stash(quiet=True)
        self.create_tempfile("c.inc", '# pad\n' * 16 + 'SRC_URI = "https://x/y.tar.gz"\n')
        self.create_tempfile("b.inc", 'A = "1"\nrequire c.inc\n')
        recipe_path = self.create_tempfile(
            "myrecipe_3.1.bb",
            '''
            require b.inc
            SRC_URI += "file://abc"
            ''')
        stash.AddFile(recipe_path)
        stash.Finalize()

        items = stash.GetItemsFor(filename=recipe_path, classifier=Variable.CLASSIFIER)
        assert [x.Origin.rsplit('/', 1)[-1] for x in items] == ['b.inc', 'c.inc', 'myrecipe_3.1.bb']

    @pytest.mark.parametrize('inc', ['./b.inc', '../b.inc', '../sub/../b.inc'])
    def test_relative_include_order(self, inc):
        from oelint_parser.cls_stash import Stash

        stash = Stash(quiet=True)
        self.create_tempfile("b.inc", 'SRC_URI = "https://x/y.tar.gz"\n')
        recipe_path = self.create_tempfile(
            "sub/myrecipe_3.1.bb",
            f'''
            SUMMARY = "x"
            require {inc}
            SRC_URI += "file://f"
            inherit foo
            ''')
        if inc.startswith('./'):
            self.create_tempfile("sub/b.inc", 'SRC_URI = "https://x/y.tar.gz"\n')
        stash.AddFile(recipe_path)
        stash.Finalize()

        items = stash.GetItemsFor(filename=recipe_path)
        assert [x.Origin.rsplit('/', 1)[-1] for x in items] == [
            'myrecipe_3.1.bb', 'myrecipe_3.1.bb', 'b.inc', 'myrecipe_3.1.bb', 'myrecipe_3.1.bb']
        assert [x.InFileLine for x in items if x.Origin == recipe_path] == [1, 2, 3, 4]

    def test_nested_relative_include_order(self):
        from oelint_parser.cls_stash import Stash
        from oelint_parser.cls_item import Variable

        stash = Stash(quiet=True)
        self.create_tempfile("sub/c.inc", '# pad\n' * 16 + 'SRC_URI = "https://x/y.tar.gz"\n')
        self.create_tempfile("sub/b.inc", 'A = "1"\nrequire ./c.inc\n')
        recipe_path = self.create_tempfile(
            "sub/myrecipe_3.1.bb",
            '''
            require ./b.inc
            SRC_URI += "file://abc"
            ''')
        stash.AddFile(recipe_path)
        stash.Finalize()

        items = stash.GetItemsFor(filename=recipe_path, classifier=Variable.CLASSIFIER,
                                  attribute=Variable.ATTR_VAR, attributeValue='SRC_URI')
        assert [x.Origin.rsplit('/', 1)[-1] for x in items] == ['c.inc', 'myrecipe_3.1.bb']

    def test_empty_include_no_negative_offset(self):
        from oelint_parser.cls_stash import Stash

        stash = Stash(quiet=True)
        self.create_tempfile("b.inc", '')
        recipe_path = self.create_tempfile(
            "myrecipe_3.1.bb",
            '''
            A = "1"
            B = "2"
            require b.inc
            C = "3"
            ''')
        stash.AddFile(recipe_path)
        stash.Finalize()

        items = stash.GetItemsFor(filename=recipe_path)
        assert [x.Line for x in items] == sorted(x.Line for x in items)
        assert items[-1].Line > items[-2].Line

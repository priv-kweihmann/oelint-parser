import pytest  # noqa: I900

from .utils import TestBaseClass


class TestOelintSnippets(TestBaseClass):

    @pytest.mark.parametrize('input_',
                             [
                                 'VAR = "1"',
                                 '''
                                 python do_foo() {
                                    :
                                 }
                                 ''',
                                 '''
                                 fakeroot do_foo() {
                                    :
                                 }
                                 ''',
                                 '''
                                 python fakeroot do_foo() {
                                    :
                                 }
                                 ''',
                                 '''
                                 do_foo() {
                                    :
                                 }
                                 ''',
                                 'inherit foo',
                                 'inherit_defer foo',
                                 'INHERIT += "foo"',
                                 'export foo = 1',
                                 'export foo',
                                 '# foo',
                                 '## foo',
                                 '''
                                 def foo(d):
                                     pass
                                 ''',
                                 'include foo.inc',
                                 'require foo.inc',
                                 'addtask foo before bar',
                                 'addtask foo after bar',
                                 'addtask foo',
                                 'addtask foo before bar after baz',
                                 'addtask foo after baz before bar',
                                 'deltask foo',
                                 'foo[bar] = "baz"',
                                 'EXPORT_FUNCTIONS foo',
                                 'addpylib foo bar',
                                 'unset foo',
                                 'unset foo[bar]'
                             ],
                             )
    def test_item_classification(self, input_):
        from oelint_parser.cls_stash import Stash

        path = self.create_tempfile('test-snippet.bb', input_)

        self.__stash = Stash()
        self.__stash.AddFile(path)

        _stash = self.__stash.GetItemsFor()
        assert len(_stash.data) == 1

    @pytest.mark.parametrize('statement', [
        "sed -i '/^}/d' ${D}/config",
        'die "Could not find ${IMAGE}.cpio{.gz|.xz) for bundling"',
        r'echo "literal \" }" # not a closing brace',
        r'echo \}',
        'echo ${path##*/} # }',
        "printf '%s' 'first line\n    } last line'",
        "echo 'a literal backslash\\' # }",
    ])
    def test_literal_braces_in_function(self, statement):
        from oelint_parser.cls_item import Function, Variable
        from oelint_parser.cls_stash import Stash

        # A quoted '}' used to end the task early (#340), and a quoted '{'
        # could swallow the rest of the recipe.
        task = 'do_configure() {\n    ' + statement + '\n    echo done\n}\n'
        path = self.create_tempfile('test-braces.bb', task + 'AFTER = "1"\n')
        items = Stash().AddFile(path)
        assert len(items) == 2
        assert isinstance(items[0], Function)
        assert items[0].RealRaw == task
        assert items[0].Raw == task
        assert 'echo done' in items[0].FuncBody
        assert isinstance(items[1], Variable)
        assert items[1].InFileLine == task.count('\n') + 1

    def test_continued_function_header_with_literal_brace(self):
        from oelint_parser.cls_item import Function, Variable
        from oelint_parser.cls_stash import Stash

        task = "foo() { \\\n    echo '}'\n    echo done\n}\n"
        path = self.create_tempfile('test-continued.bb', task + 'AFTER = "1"\n')
        func, after = Stash().AddFile(path)
        assert isinstance(func, Function)
        assert func.RealRaw == task
        assert 'echo done' in func.FuncBody
        assert isinstance(after, Variable)
        assert after.InFileLine == 5

    @pytest.mark.parametrize('task', [
        "do_foo() { echo '}'; }\n",
        "do_foo() {\n    echo '}'\n    } # end\n",
        "do_foo() {\n    echo 'missing quote\n}\n",
    ])
    def test_lenient_function_end(self, task):
        from oelint_parser.cls_item import Function, Variable
        from oelint_parser.cls_stash import Stash

        path = self.create_tempfile('test-end.bb', task + 'AFTER = "1"\n')
        func, after = Stash().AddFile(path)
        assert isinstance(func, Function)
        assert func.RealRaw == task
        assert isinstance(after, Variable)

    def test_nested_function_braces(self):
        from oelint_parser.cls_item import Function, Variable
        from oelint_parser.cls_stash import Stash

        path = self.create_tempfile('test-nested.bb', '''
            python do_configure() {
                data = {
                    'key': '}',
                }
                text = """quoted " }
                    still quoted }"""
                # Not a new block: {
                bb.note(data['key'])
            }
            AFTER = "1"
        ''')
        task, after = Stash().AddFile(path)
        assert isinstance(task, Function)
        assert 'bb.note' in task.FuncBody
        assert isinstance(after, Variable)
        assert after.InFileLine == 10

    def test_commented_function_does_not_absorb_next_task(self):
        from oelint_parser.cls_item import Comment, Function, Variable
        from oelint_parser.cls_stash import Stash

        path = self.create_tempfile('test-disabled.bb', '''
            #do_compile() {
            #    oe_runmake
            #}
            EXTRA_OEMAKE = "-e"
            do_install:append() {
                echo done
            }
        ''')
        comment, variable, task = Stash().AddFile(path)
        assert isinstance(comment, Comment)
        assert isinstance(variable, Variable)
        assert isinstance(task, Function)
        assert task.InFileLine == 5

    def test_handler_after_def_blocks(self):
        # 'python ...() {}' event handlers following one or more 'def' helper
        # blocks must still parse as a single Function with the complete body,
        # not be merged with the preceding 'addhandler' line and have the body
        # spill out as loose Items.
        from oelint_parser.cls_item import Function, Item, PythonBlock
        from oelint_parser.cls_stash import Stash

        path = self.create_tempfile(
            'test-handler.bb',
            '''
            def _helper_a(d):
                return d.getVar('A')

            def _helper_b(d):
                return d.getVar('B')

            addhandler myclass_eventhandler
            python myclass_eventhandler() {
                if bb.event.getName(e) == "ConfigParsed":
                    _helper_a(e.data)
            }
            ''',
        )

        self.__stash = Stash()
        self.__stash.AddFile(path)

        _funcs = self.__stash.GetItemsFor(classifier=Function.CLASSIFIER)
        assert len(_funcs) == 1
        assert _funcs[0].FuncName == 'myclass_eventhandler'
        assert _funcs[0].IsPython
        # the whole body, up to the closing brace, belongs to the handler
        assert 'bb.event.getName' in _funcs[0].RealRaw
        assert _funcs[0].RealRaw.rstrip().endswith('}')

        # both helpers stay recognised as Python blocks
        assert len(self.__stash.GetItemsFor(classifier=PythonBlock.CLASSIFIER)) == 2

        # the handler body must not leak out as loose base Items
        _loose = [x for x in self.__stash.GetItemsFor()
                  if type(x) is Item and 'python' in x.RealRaw]
        assert not _loose

import pytest  # noqa: I900

from .utils import TestBaseClass

class TestOelintPackagesDynamic(TestBaseClass):
    def test_packages_dynamic(self):
        from oelint_parser.cls_stash import Stash
        from oelint_parser.cls_item import Item

        self.__stash = Stash()
        recipe_path = self.create_tempfile(
            "myrecipe_3.1.bb",
            '''
            PACKAGES_DYNAMIC = "^${PN}-lib.* ^foo-"
            RDEPENDS:${PN}-libfoo += "baz"
            RSUGGESTS:myrecipe-libbar += "baz"
            FILES:foo-bar += "baz"
            ''')
        self.__stash.AddFile(recipe_path)
        self.__stash.Finalize()

        assert self.__stash.IsDynamicPackage(recipe_path, "${PN}-libfoo")
        assert self.__stash.IsDynamicPackage(recipe_path, "myrecipe-libfoo")
        assert self.__stash.IsDynamicPackage(recipe_path, "foo-bar")
        assert not self.__stash.IsDynamicPackage(recipe_path, "myrecipe")

    def test_packages_known(self):
        from oelint_parser.cls_stash import Stash
        from oelint_parser.constants import CONSTANTS

        stash = Stash()
        recipe_path = self.create_tempfile(
            "myrecipe_3.1.bb",
            '''
            RDEPENDS:${PN}-mytests += "baz"
            ''')
        stash.AddFile(recipe_path)
        stash.Finalize()

        assert "${PN}-mytests" not in stash.GetValidPackageNames(recipe_path)

        CONSTANTS.AddConstants({'packages': {'known': ['${PN}-mytests', 'fixed-pkg']}})
        try:
            stash = Stash()
            stash.AddFile(recipe_path)
            stash.Finalize()
            res = stash.GetValidPackageNames(recipe_path)
            assert "${PN}-mytests" in res
            assert "myrecipe-mytests" in res
            assert "fixed-pkg" in res
            res = stash.GetValidPackageNames(recipe_path, strippn=True)
            assert "-mytests" in res
            assert "fixed-pkg" in res
        finally:
            CONSTANTS.RemoveConstants({'packages': {'known': ['${PN}-mytests', 'fixed-pkg']}})

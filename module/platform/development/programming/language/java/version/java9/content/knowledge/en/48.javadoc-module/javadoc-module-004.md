# Searching via the Search Box and `{@index ...}` Tag in Modular Javadoc

## 1. Objectives

Java API documentation often spans many modules, packages, classes, and methods. Readers need to locate the right declaration or domain term without walking the entire navigation tree. The `javadoc` tool's **Standard Doclet** produces HTML pages featuring a **Search box**, an **alphabetical Index (A–Z Index)**, and search entries declared by the author via the **`{@index ...}` inline tag**.

Since Java 9, two related capabilities have been built into Javadoc: searching indexed content and using the `{@index}` tag to add keywords that are not necessarily class or method names. Both remain supported in modern JDKs.

After completing this lesson, you will be able to:

- Know which kinds of items Javadoc can search and distinguish **index-based** search from full-text search.
- Use the Search box to look up modules, packages, types, members, and terms marked with `{@index}`.
- Write both `{@index word description}` and `{@index "multi word phrase" description}` forms correctly.
- Attach keywords to Javadoc in `module-info.java`, classes, or methods, creating links straight to the exact explanation.
- Generate module documentation with `javadoc --module-source-path ... --module ...`, verify the index, and troubleshoot search issues.
- Establish consistent keyword conventions so readers find business concepts without polluting the index.

**Scope:** APIs and documentation workflows on JDK 17+ with the Standard Doclet. Examples were verified on JDK 24. Legacy Javadoc mechanisms or obsolete HTML post-processing tools are not used.

## 2. Three Ways to Find Documentation: Navigation, Search, and A–Z Index

| Mechanism | How to Use | Purpose |
| --- | --- | --- |
| Module/package/class navigation | Open a module page and drill down to package, class, and member | Browse by API structure when the component is already known |
| **Search** box | Type a name or partial name in the search input on any doc page | Suggests and jumps to **indexed entries**; uses client-side JavaScript in the browser |
| **Index** / A–Z Index / **Search Tags** | Open the alphabetical index or the Search Tags listing page | Browse API names and tagged terms in HTML lists, useful when the exact keyword is not yet known |

**Key point:** Javadoc Search **queries an index built from API declarations and search tags**; it is not an arbitrary scan of every word in every prose paragraph across all pages. Simply writing "order lookup" inside a paragraph does not guarantee that phrase becomes a **distinct entry** in Search. If you want users to find that exact domain phrase, mark it with `{@index "order lookup"}`.

The Search box relies on JavaScript and static index data generated alongside the HTML. If a reader disables JavaScript, interactive search will not work, though they can still browse the alphabetical HTML index if index generation was enabled. Do not strip out JavaScript files or accompanying assets during documentation publishing.

## 3. What Javadoc Can Search

The Standard Doclet indexes the elements included in the documentation:

| Element | Search Example | Target Location |
| --- | --- | --- |
| Module | `com.example.catalog` | Module summary page |
| Package | `com.example.catalog` in its module | Package summary page |
| Type | `Catalog` | Class/interface/enum page |
| Member | `lookup(String)`, `lookup`, a specific field/constructor | Member section on the type page |
| Search Tag | `order lookup`, `SKU`, `product id` | Exact spot where `{@index}` is placed in Javadoc |

A partial name can suffice, especially at the start of a name or at word boundaries; search also supports CamelCase abbreviations and space-separated words according to the JDK version's search specification. For example, in the standard Java API, `InpStr` can find `InputStream`. When disambiguating overloaded methods, include enough of the signature or parameter types.

With modular documentation, searching by module name takes you to the module summary; searching a type/member jumps directly to the API. `{@index}` adds **the vocabulary readers actually use**: for example, they know "SKU" but do not yet know which Java class handles item codes.

Ranking rules, word boundaries, and string-matching details are defined in the **Javadoc Search Specification** for each JDK version. Do not build tooling that depends on exact suggestion ordering from a single build; ordering and result presentation can change across JDK upgrades.

## 4. Syntax of the `{@index}` Tag

`{@index}` is an **inline tag**: it appears inside a documentation comment starting with `/**` and ending with `*/`, not as a Java annotation and not as a standalone `@index` block tag at the start of a line.

Two standard forms:

```text
{@index word}
{@index word mô tả ngắn}
{@index "cụm từ nhiều chữ"}
{@index "cụm từ nhiều chữ" mô tả ngắn}
```

- **word**: a single-token term, such as `SKU`. Write `{@index SKU Stock Keeping Unit}` when you want to add an explanation of the abbreviation.
- **"multi-word phrase"**: wrap in double quotes so Javadoc treats the entire phrase as one entry, e.g. `{@index "order lookup" Tra cứu theo mã đơn}`.
- **Description** is optional. When present, it helps readers understand the term in the search results list. **The description is not part of the search term**.
- The tag is processed at the **exact spot where it appears** in the comment. The Standard Doclet creates an anchor at that location so clicking a search result jumps straight to that explanation.

Example:

```java
/**
 * Tra cứu một mặt hàng theo {@index SKU Stock Keeping Unit}.
 * Một {@index "product id" mã định danh sản phẩm} có thể là khóa tra cứu.
 */
public final class Catalog {
    // Các thành viên của lớp.
}
```

This is an illustrative snippet, not a standalone compilable program. `SKU` and `product id` are two **separate** search entries; "Stock Keeping Unit" and "mã định danh sản phẩm" are descriptions. The class name `Catalog` is already indexed by Javadoc as a type, so you do not need `{@index Catalog}` just to repeat the class name.

### 4.1. Where to Place `{@index}`

You can place the inline tag in the Javadoc description of a module, package, class/interface, constructor, method, field, and other descriptive locations supported by the Standard Doclet. In this lesson we illustrate three places:

1. **`module-info.java`:** introduces module-wide concepts so readers searching a keyword land on the module summary.
2. **Class Javadoc:** describes business concepts tied to a type.
3. **Method Javadoc:** documents a term directly on the relevant method.

Place the tag **nearest the most accurate explanation**. The goal is not just appearing in the autocomplete list, but landing the reader at the exact explanation when they click the result.

### 4.2. Comparing with `{@link}` and `@see`

| Tag | Question It Answers | Result |
| --- | --- | --- |
| `{@index "order lookup"}` | "If a user types this term, can they find it?" | Adds a search tag entry and anchor at that point in the text |
| `{@link Catalog}` or `{@link #lookup(String)}` | "From this paragraph, how do I jump to a Java declaration?" | Creates a link to the referenced API element |
| `@see Catalog` | "Which related APIs should be checked next?" | Creates a related entry in the See Also section |

`{@index}` does not replace cross-page API links. You can combine an indexed term with `{@link}` when a description needs both searchability and navigation.

## 5. Complete Example: Documenting a Java Module

Create a module named `com.example.catalog` with class `Catalog`. The example uses Java module syntax introduced in Java 9 and modern `javadoc` commands. Keywords are chosen so you can verify their presence in the generated Javadoc data.

### 5.1. Directory Structure

```text
catalog-docs-demo/
└── src/
    └── com.example.catalog/
        ├── module-info.java
        └── com/
            └── example/
                └── catalog/
                    └── Catalog.java
```

The commands below assume you are inside `catalog-docs-demo`. Note that **the module directory matches the module name**, while the package directories live inside the module directory.

### 5.2. File `src/com.example.catalog/module-info.java`

```java
/**
 * API ví dụ về tra cứu danh mục.
 * <p>Hỗ trợ {@index "order lookup" Tra cứu theo đơn}.
 * Từ viết tắt {@index SKU Stock Keeping Unit} có thể được tìm trong Javadoc.
 */
module com.example.catalog {
    exports com.example.catalog;
}
```

- The Javadoc sits **immediately before** the `module` declaration, so its content belongs to the module summary page.
- `{@index "order lookup" Tra cứu theo đơn}` adds a two-word term. Clicking the result takes the reader to this spot on the module page.
- `{@index SKU Stock Keeping Unit}` adds a single-token keyword with a description.
- `exports com.example.catalog;` allows the package's public API to be consumed from other modules and makes the example a valid Java module.

### 5.3. File `src/com.example.catalog/com/example/catalog/Catalog.java`

```java
package com.example.catalog;

/**
 * Lớp tra cứu mã sản phẩm.
 * <p>Tra cứu bằng {@index "product id" Mã sản phẩm}.
 */
public final class Catalog {
    private Catalog() { }

    /**
     * Tra cứu mã SKU.
     * <p>Sử dụng {@index "stock keeping unit" Thuật ngữ quản lý kho}.
     * @param sku mã hàng nhập vào
     * @return tên minh họa
     */
    public static String lookup(String sku) {
        return "item:" + sku;
    }
}
```

- Search can find **`Catalog`** as a type and **`lookup(String)`** as a member even without adding `{@index}` for those two identifiers.
- `"product id"` points to the class description; `"stock keeping unit"` points to the method description.
- `@param` and `@return` are standard method block tags that complete the API info. `{@index}` remains an inline tag within the description.
- The body of `lookup` merely returns an illustrative string; the goal of the example is **documentation and indexing**, not a real catalog system implementation.

### 5.4. Generating HTML with Javadoc

On Windows PowerShell, macOS, or Linux, you can run this single line:

```bash
javadoc -quiet -Xdoclint:all -encoding UTF-8 -charset UTF-8 -d docs --module-source-path src --module com.example.catalog
```

Explanation:

- `--module-source-path src` declares where the module sources reside.
- `--module com.example.catalog` selects the exact module to document; modules outside the input set will not appear automatically in the output.
- `-d docs` writes the HTML and search assets into `docs`.
- `-encoding UTF-8` tells the parser to read source files as UTF-8; `-charset UTF-8` sets the HTML output charset.
- `-Xdoclint:all` checks documentation more strictly, catching many HTML/Javadoc syntax and reference errors. `-quiet` reduces normal log noise without suppressing errors.

**Verification result:** The command above runs cleanly on JDK 24 with no errors on these two source files. `javadoc` is a **documentation-generation tool** and does not execute `main()`; therefore there is no fixed Java program stdout. Success is indicated by exit code 0 and the generated pages/assets.

You can also compile the module independently of generating docs:

```bash
javac -encoding UTF-8 -d out --module-source-path src --module com.example.catalog
```

`javac` checks Java code. `javadoc` checks and generates HTML/Javadoc. The two steps serve different purposes; documentation errors may still need fixing even when Java sources compile cleanly.

### 5.5. Output Files to Look For

With the Standard Doclet on JDK 24, important files include:

```text
docs/
├── index.html
├── index-all.html
├── search-tags.html
├── tag-search-index.js
└── com.example.catalog/
    ├── module-summary.html
    └── com/
        └── example/
            └── catalog/
                └── Catalog.html
```

These are **paths observed on JDK 24**. Internal JavaScript filenames and asset layouts may change across JDK releases; do not build tooling rigidly coupled to generated JS file structures. Verify functionality through the UI and public HTML paths that users actually visit.

Reliable checkpoints:

- Module page `com.example.catalog/module-summary.html` displays `order lookup` and `SKU` at the description locations.
- Class page `com.example.catalog/com/example/catalog/Catalog.html` displays `product id` and `stock keeping unit`, along with the member list.
- `search-tags.html` lets readers browse search tags separately.
- `index-all.html` is the HTML alphabetical index; on modern builds, it includes entries for terms declared with `{@index}`.
- Search data in the verified build records **four exact labels**: `order lookup`, `SKU`, `product id`, `stock keeping unit`, linking to their respective module/class/method pages.

**Do not hand-edit** generated JS/HTML files to add keywords; the next `javadoc` run will regenerate them. Edit Javadoc comments in the source code and re-run the tool instead.

## 6. Practicing with the Search Box

After opening `docs/index.html` in a JavaScript-enabled browser, try these queries in order:

| Type in Search | What You Expect to Find | What to Verify |
| --- | --- | --- |
| `com.example.catalog` | Example module or package | Results match the module/package and their paths |
| `Catalog` | `Catalog` class | Opens the class page |
| `lookup` | `lookup(String)` method | Jumps to the member on the class page |
| `order lookup` | Search tag in module documentation | Opens the module page at the term's explanation |
| `SKU` | Search tag in module documentation | Opens the module's SKU explanation entry |
| `product id` | Search tag in class documentation | Opens the `product id` paragraph of the class |
| `stock keeping unit` | Search tag in method documentation | Jumps to the explanation on the `lookup` member |

The UI may categorize or rank results differently depending on the JDK version and typed query. What tests should assert is that **the entry is found and its link points to the right content**; do not assert that it is always the first suggestion or has fixed styling/position.

### 6.1. Input Behavior and Result Matching

The modern search specification supports several convenient behaviors:

1. **Name or prefix matching:** Typing a valid prefix allows Javadoc to return matching type/member names. Do not expect arbitrary mid-word substrings to match like a full-text search engine.
2. **CamelCase:** For Java identifiers like `InputStream`, you can search using uppercase boundary abbreviations such as `InpStr`. This helps with long API names.
3. **Hierarchy separators:** `.` and `/` help qualify queries by type/package/module structure when disambiguating colliding names.
4. **Multiple words:** Search evaluates multi-word queries according to ordering and word-boundary rules. For example, `order lookup` matches a search tag declared with that phrase.
5. **Case sensitivity:** Search favors closer case matches in ranking; ranking should not be treated as a strict pass/fail criterion.

If a term is missing, first check whether it was actually declared with `{@index}` rather than just written in prose. Next check whether the containing module/package was included in the build, and try browsing `search-tags.html`.

### 6.2. Search Does Not Replace Arbitrary Content Filtering

By default, Search does not index every word in prose descriptions, code comments, external READMEs, or files outside the generated Javadoc set. If readers need to look up "mã đơn hàng" ("order id") while you only have a Java declaration named `OrderRepository` without tagging the corresponding term, they may not see a direct hit when typing that business phrase.

Use `{@index}` to create **intentional search entry points**, for example:

```java
/**
 * Tạo báo cáo tồn kho từ dữ liệu chuẩn.
 * <p>Quy trình {@index "stock report" Báo cáo tồn kho}
 * hỗ trợ đối chiếu trước khi xuất hàng.
 */
public final class InventoryReport {
    // Minh họa tài liệu cho thuật ngữ nghiệp vụ.
}
```

This is a **standalone illustrative snippet**, not a complete file or module. If "stock report" is what users actually type, the index tag guides them straight to the explanation without forcing them to guess `InventoryReport`.

## 7. Designing Search Tags for Modular APIs

Adding more `{@index}` tags does not automatically improve Search. A useful index has clear keywords, accurate explanatory targets, and minimal duplication.

### 7.1. Choosing Keywords

- **Users' real vocabulary:** "order lookup", "product id", "SKU", "stock keeping unit". Do not force readers to guess class names.
- **Specific phrases:** Prefer `"order lookup"` over a generic `lookup` if many APIs have lookup methods.
- **Acronyms with explanations:** `{@index SKU Stock Keeping Unit}` helps readers understand a short label.
- **Consistency with a glossary:** Pick one canonical phrasing per concept; add an alias when users commonly search two variants and both add value.
- **Avoid keyword stuffing:** Each term should point to content that actually explains it, rather than repeating the same keyword across every class just to boost hits.

### 7.2. Placement and Visibility

| Explanatory Content | Where to Place | Why |
| --- | --- | --- |
| General concept meaning and scope | `module-info.java` | Users find the term directly from the module overview |
| Concept represented by a single type | Class/interface Javadoc | Provides type context and member links |
| Specific behavior, scenario, or method algorithm | Javadoc on the method itself | Link goes straight to the concrete application |
| Package-wide conventions | `package-info.java` | Appropriate granularity without crowding the module page |

If you put `{@index}` inside a declaration excluded by build scope or visibility filters, do not expect that entry to appear in the generated index. For example, a module omitted from `--module` or an API excluded from the docs will not emit search entries for skipped comments.

### 7.3. Multilingual Keywords

For Vietnamese documentation, you can place Vietnamese terms inside `{@index "tra cứu mã hàng" ...}` when that is how readers will search. Test real input with Vietnamese diacritics, because accent normalization, Unicode characters, and query tokenization depend on the specification/implementation. If the documentation supports both Vietnamese and English, document the canonical keywords and needed aliases explicitly rather than leaving terms implicitly translated without tags.

Do not create "aliases" by renaming classes or packages merely to satisfy Search. `{@index}` lets you add search keywords **without changing the binary API**.

## 8. Quality Checks Before Publishing

Javadoc verification has two distinct layers.

**Layer 1 — Build and static artifacts:**

- Run `javadoc` with the right modules and check the exit code; address Javadoc warnings and errors.
- Use `-Xdoclint:all` or an appropriate doclint policy to catch syntax and reference issues.
- Confirm that module summary, class pages, `Index`, and `Search Tags` exist.
- Check that the lesson's four terms are present in the generated content/index and that Vietnamese diacritics have no encoding corruption.
- Click links from the index page to verify they jump to the exact **paragraph containing `{@index}`**.

**Layer 2 — Real browser testing:**

- Open the documentation with JavaScript enabled.
- Type a module name, class name, member name, and at least two custom search tags.
- Verify navigation accuracy, including overloaded methods or similarly named modules.
- Test keyboard navigation and readability on small screens if required by product standards.
- Test once with JavaScript disabled to ensure the HTML index remains a viable fallback.

In automated tests, you can check for the presence of keywords in generated HTML/assets, but **do not treat `tag-search-index.js` paths and internal JSON keys as a stable long-term API**. Checking public URLs and user-facing behavior holds up much better across JDK upgrades.

### 8.1. Why Run `javadoc` in CI?

Java sources can still compile even when Javadoc contains wrong terms, broken links, unclosed tags, or an omitted package/module. Compiling with `javac` checks the code, while running documentation generation in CI verifies **doclet** behavior and the actually published documentation scope.

Example acceptance test cases:

| Test Case | Expected Result |
| --- | --- |
| `{@index "order lookup"}` on module | Search Tags lists `order lookup`, linking to the module page |
| `{@index SKU ...}` on module | Search Tags lists `SKU` with its description |
| `{@index "product id" ...}` on class | Entry points to the `Catalog` class page |
| `{@index "stock keeping unit" ...}` on method | Entry points to the `lookup(String)` method section |
| Typing `Catalog` | Finds the type without needing a separate index tag for the class name |
| Typing `lookup` | Finds the public method in the docs |
| Removing the module from build inputs | The module and tags unique to it no longer appear |
| Browser with JS disabled | Search box does not work, but the HTML Index still allows browsing |
| Upgrading JDK and rebuilding | User-facing entries and URLs still work; avoid brittle assertions on JS structure |

## 9. Common Mistakes

| Issue | Cause | Resolution |
| --- | --- | --- |
| Typing a term present in a description yields no Search result | Prose does not create a **search tag** and is not an indexed API name | Add `{@index "term"}` near the explanation |
| Writing `@index` at the start of a line like a block tag | Invalid syntax for the `{@index}` inline tag | Use the full `{...}` form inside Javadoc |
| Writing `{@index order lookup}` intending to index both words | Without quotes, only `order` is the term and the rest becomes the description | Use `{@index "order lookup"}` |
| Description is too vague | Hard to distinguish terms in Search results | Write a concise, meaningful description and place the tag in context |
| Tag placed inside regular `//` or `/* ... */` comments | Standard Doclet does not process them as API documentation | Write inside `/** ... */` attached to a declaration |
| Tag in another module's code does not appear in HTML | Module/type was not included in the Javadoc build set | Check `--module`, source path, and API scope |
| `{@index}` links to the "wrong" page | Tag placed in too broad a scope or lacking context | Move the tag to the exact explanatory paragraph |
| Search is empty after deploying the site | Search JavaScript or assets are missing/blocked; broken asset paths | Publish the entire `docs` directory, check Console/Network tabs and CSP |
| Search fails when JS is disabled | Interactive search requires JavaScript | Direct readers to the HTML A–Z Index |
| Testing only `tag-search-index.js` from one JDK version | That is an implementation artifact, not a stable API | Verify user-facing functionality and HTML paths from real builds |
| Duplicate, noisy entries | Same tag repeated in multiple spots without adding new content | Pick a canonical location and establish term guidelines |
| Corrupted diacritics in Vietnamese terms | Inconsistent source/output charsets or test tooling | Standardize on UTF-8, pass `-encoding`/`-charset`, and verify in a browser |

**Note on `-noindex`:** this Standard Doclet option disables index generation. Do not use it in publishing pipelines that need Index and default search functionality; if documentation lacks the Index page, check build flags before debugging `{@index}`.

## 10. Hands-On Exercises

1. Create the exact module layout and two source files from Section 5, then run `javadoc`.
2. Open the module page and search for `order lookup` and `SKU` using the Search box; verify that each result leads to the exact explanatory paragraph.
3. Open the class page and type `product id` and `stock keeping unit`; verify the anchors and method position.
4. Try typing `Catalog` and `lookup`, comparing API name results with custom search tag results.
5. Add another business term using `{@index "catalog export" Xuất dữ liệu danh mục}` in an appropriate section, rebuild, and check the index.
6. Remove the new tag from source and rebuild from a clean output directory; confirm the new entry is no longer indexed while class/method names remain searchable.
7. Test in a browser with JavaScript enabled and then disabled; compare interactive Search with the A–Z Index.

Do not edit generated HTML or JS directly to complete the exercises: the sustainable source of truth is **Javadoc comments in source files**.

## 11. Self-Check

**Question 1.** A user searches for `"order lookup"`, but the source only has method `lookup(String)` with no `{@index}`. Why is a match for the full phrase not guaranteed?

**Question 2.** Write the exact index tag for the two-word phrase `product id` with the description "Mã sản phẩm".

**Question 3.** What is the difference between `{@index "product id"}` and `{@link Catalog}`?

**Question 4.** Should a module-wide keyword be placed in `module-info.java` or scattered across every method?

**Question 5.** When Javadoc finds the right term but links to an unrelated paragraph, should you edit the generated JavaScript file or move the tag in the source?

**Question 6.** If a user disables JavaScript, how can they still browse the index?

**Suggested answers:** (1) Search queries the API/search-tag index rather than performing full-text prose scanning; (2) `{@index "product id" Mã sản phẩm}`; (3) `{@index}` adds a search entry and anchor whereas `{@link}` links to a Java declaration; (4) place it on the module when the explanation covers the module overview; (5) fix the tag in the source code and rebuild; (6) use the generated HTML A–Z Index provided index generation was not disabled.

## 12. Official References

- [Oracle JDK 24 — Documentation Comment Specification: inline tag `{@index}`](https://docs.oracle.com/en/java/javase/24/docs/specs/javadoc/doc-comment-spec.html)
- [Oracle JDK 24 — Javadoc Search Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/javadoc/javadoc-search-spec.html)
- [Oracle JDK 24 — Javadoc Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javadoc.html)
- [Oracle JDK 24 — Javadoc API Help](https://docs.oracle.com/en/java/javase/24/docs/api/help-doc.html)

Easy-to-search module documentation needs two complementary layers: **automatic indexing of Java declaration names** and **deliberate domain keywords via `{@index}`**. When you build docs with modern Javadoc and verify both search results and destination anchors, readers can find information without knowing package layouts or class names in advance.

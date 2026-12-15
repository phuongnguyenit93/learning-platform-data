# Verifying Javadoc, Code Examples, and Link Integrity

Javadoc can generate a complete HTML documentation site even when code examples fail to compile, links point to wrong APIs, or external URLs are broken. Consequently, a successful `javadoc` run alone is not enough to declare documentation accurate. You must separately validate Javadoc syntax and references, compile and run code examples, verify API cross-links, and check URLs in the generated HTML.

With JDK 26, the workflow should build on `javadoc`, DocLint, `javac --release 26`, external snippets, and an independent link checker. All of these are stable development tools; `{@snippet}` has existed since JDK 18 and is not a preview feature unique to Java 26.

## 1. Four Layers of Documentation Verification

| Verification Layer | Question | Primary Tools |
|---|---|---|
| Documentation comments | Are comments placed properly, tags syntactically valid, HTML valid, and descriptions complete? | `javadoc`, DocLint, `javac -Xlint:dangling-doc-comments` |
| API references | Do `{@link}`, `@see`, `@param`, and `@throws` resolve to the right declarations? | DocLint `reference`, Javadoc `-link`/`-linkoffline` |
| Code examples | Do examples compile and produce expected results on the target JDK? | `javac --release 26`, test framework, running examples |
| Generated links | Do target files, URLs, redirects, and anchors actually work? | Link checker, HTTP client/crawler, HTML validator |

Each layer catches a different class of defects. DocLint does not execute code inside examples; the compiler does not verify HTTP URLs; `-link` does not verify whether an external server still serves the HTML page; and a link checker cannot prove a Java example behaves correctly. CI should run these steps independently and aggregate the results.

## 2. Writing Documentation Comments That Tools Can Verify

Javadoc recognizes documentation comments placed immediately before the declaration they describe. If a comment appears after annotations/modifiers or is separated from the declaration by another declaration, it may fail to attach to the intended element. When multiple comments appear consecutively, the one closest to the declaration is used.

Example comment for a method:

```java
import java.util.Collection;
import java.util.List;

/**
 * Returns an immutable copy of the supplied names.
 *
 * @param names source names; must not be {@code null}
 * @return an immutable list containing the same names
 * @throws NullPointerException if {@code names} is {@code null}
 * @see java.util.List#copyOf(java.util.Collection)
 */
public final class Names {
    public static List<String> immutableNames(Collection<String> names) {
        return List.copyOf(names);
    }
}
```

A solid documentation comment has these traits:

- The first sentence concisely describes behavior and serves as the summary in API pages, indexes, and method tables.
- Every parameter has a matching `@param` name; generic type parameters use `@param <T>`.
- Methods with a return value use `@return` to state the conditions and meaning of the result.
- Significant exceptions are documented with `@throws` or `@exception`, specifying the exact type and condition.
- Use `{@link ...}` when readers should navigate to a related declaration, and `{@code ...}` when displaying a code literal only.
- `@since` records the actual library version in which the API was added; do not enter the current JDK version merely because the docs were generated with that JDK.

For packages, use `package-info.java`; for modules, place the comment directly before the declaration in `module-info.java`. Do not start new documentation structures with `package.html`, which is a legacy compatibility mechanism; `package-info.java` is the standard approach.

## 3. DocLint in JDK 26

DocLint detects common errors in documentation comments before docs are published. In `javadoc`, DocLint is enabled by default. You can explicitly enable all check groups and turn warnings into errors:

```bash
javadoc --release 26 -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -Xdoclint:all -Werror -d build/javadoc -sourcepath src/main/java -subpackages com.example
```

This command uses JDK 26 or newer to run `javadoc`; `--release 26` sets the API/source baseline for documentation. `-Werror` causes any warning to fail the process, fitting CI once existing warnings have been resolved. If the project has external dependencies, add `--class-path` or `--module-path` accordingly.

DocLint groups checks into five categories:

| Group | Checks | Example Error |
|---|---|---|
| `accessibility` | Common accessibility issues | Image missing `alt`, table missing caption |
| `html` | Common HTML structure issues | Block element inside an inline element, missing required closing tag |
| `missing` | Missing comments or block tags | Missing class description, missing `@param` or `@return` |
| `reference` | References to Java elements | `{@link}`/`@see` cannot find class or method, wrong `@param` name |
| `syntax` | Documentation comment syntax | Unescaped `<`, `>`, or `&`, invalid Javadoc tag |

You can enable specific groups when investigating:

```bash
javadoc -Xdoclint:html,syntax,accessibility -d build/javadoc -sourcepath src/main/java com.example
```

`-Xdoclint:all` is the right setting for comprehensive checks. `-Xdoclint:none` disables all checks and should not be a permanent CI configuration. When migrating a legacy codebase with many warnings, you can address groups incrementally during a short transition while tracking remaining warnings and a removal plan.

### 3.1. DocLint Is Not a Full HTML Conformance Checker

DocLint catches common HTML mistakes, does not rewrite comments, and does not guarantee that all generated HTML satisfies every HTML5 rule. The Standard Doclet likewise does not validate or repair input HTML. After generating docs, run an HTML conformance checker and accessibility checks when the documentation is public-facing.

Example writing HTML inside a comment:

```java
/**
 * Returns a value less than {@code limit} when the input is valid.
 * <p>
 * The comparison is {@code value &lt; limit}.
 *
 * <table>
 *   <caption>Accepted ranges</caption>
 *   <thead>
 *     <tr><th scope="col">Name</th><th scope="col">Range</th></tr>
 *   </thead>
 *   <tbody>
 *     <tr><td>small</td><td>0 to 9</td></tr>
 *   </tbody>
 * </table>
 */
```

When displaying literal `<` or `&` characters, use `{@code ...}`, `{@literal ...}`, or HTML entities such as `&lt;` and `&amp;`. Write valid HTML5; provide meaningful `alt` text for images and captions for tables. Avoid embedding JavaScript or untrusted HTML in doc comments.

### 3.2. Detecting Misplaced Comments

`javadoc` reads only comments attached to declarations per its placement rules. To catch dangling or misplaced documentation comments, compile source code with:

```bash
javac --release 26 -Xlint:all,dangling-doc-comments -Werror -d build/classes @sources.txt
```

`javac` does not enable DocLint by default. To check comments right during compilation, you can add `-Xdoclint:all`; running `javadoc` is still required to verify actual doc generation and doclet-context reference resolution.

## 4. Verifying Link Tags in Javadoc

Javadoc provides tags for referencing Java elements and linking to external docs. Using the right tag enables DocLint to resolve names and produce valid HTML links.

| Tag | Purpose | Example |
|---|---|---|
| `{@link ...}` | Inline link to a type or member | `{@link java.util.List#copyOf(java.util.Collection)}` |
| `{@linkplain ...}` | Same as `{@link}` but rendered in plain text | `{@linkplain java.time.Instant Instant}` |
| `@see` | Adds a reference entry at the bottom of the comment | `@see java.util.List` |
| `{@docRoot}` | Relative path to the root of generated documentation | `{@docRoot}/resources/example.json` |
| `{@code ...}` | Displays code literal without creating a link | `{@code List.copyOf(input)}` |
| `{@value ...}` | Displays the value of a compile-time constant | `{@value #DEFAULT_LIMIT}` |

Example referencing a method within the same class:

```java
/**
 * Validates a name before storing it.
 * See {@link #normalize(String)} for the normalization rules.
 *
 * @param name input name
 * @return {@code true} when the name is accepted
 */
public boolean isAccepted(String name) {
    return !normalize(name).isBlank();
}

/**
 * Removes surrounding whitespace and normalizes the value.
 *
 * @param value value to normalize
 * @return normalized value
 */
public String normalize(String value) {
    return value.strip();
}
```

For overloaded methods, specify the exact target signature including parameter types and generics as needed. Prefer imported types or unambiguous fully qualified names; avoid writing a bare method name that leaves Javadoc uncertain which overload is meant. DocLint's `reference` group flags unresolvable types or members.

### 4.1. Linking to Dependency Javadoc

When referenced types live outside the packages being documented, use `-link` so Javadoc generates hyperlinks to external API docs. The URL must point to the Javadoc root directory containing `element-list` or `package-list`:

```bash
javadoc --release 26 -Xdoclint:all -Werror -d build/javadoc -sourcepath src/main/java -link https://docs.example.org/library/apidocs/ com.example
```

Javadoc reads `element-list` for modular docs or `package-list` for package-based docs to determine which packages/types can be linked. The URL must be the root directory, not the path to the `element-list` file itself.

If the build machine cannot fetch list files from the server but you have downloaded them beforehand, use `-linkoffline`:

```bash
javadoc --release 26 -Xdoclint:all -Werror -d build/javadoc -sourcepath src/main/java -linkoffline https://docs.example.org/library/apidocs/ tools/javadoc-index/library/ com.example
```

The `tools/javadoc-index/library/` directory must contain the matching `element-list` or `package-list` for the external documentation. Do not hand-edit list files generated by Javadoc.

Java SE docs have platform links supported out of the box by the Standard Doclet. For third-party dependencies, configure `-link` or `-linkoffline` matching the API version the library actually ships. If a dependency's docs lack an appropriate element list, check how the vendor publishes Javadoc and consider explicit URL links in comments.

### 4.2. What `-link` Does Not Check

`-link` resolves package/module names using `element-list` or `package-list` and constructs HTML URLs. It is not a crawler that verifies individual target pages, fragments/anchors, or live HTTP servers. Thus Javadoc can succeed even when hyperlinks return 404, redirect incorrectly, or target missing anchors.

`-linksource` generates HTML pages displaying source code and links API docs to that source. Think carefully before enabling it for public docs: it can expose implementation details, including private classes, fields, and method bodies present in the documented sources.

## 5. Using `@snippet` to Manage Code Examples

`{@snippet ...}` was introduced in JDK 18 via JEP 413. It lets you embed inline code or pull content from external files; the Standard Doclet supports syntax highlighting and markup to highlight, replace, or select regions. Snippets improve example presentation, **but do not automatically compile or execute code**.

Inline example:

```java
/**
 * Creates an immutable list.
 *
 * {@snippet lang="java" :
 *     List<String> names = List.of("Ada", "Linus");
 *     System.out.println(names);
 * }
 */
```

Inline snippets fit short fragments. Because their text sits inside a documentation comment, they cannot contain `*/` (which closes the comment), braces must balance, and Unicode escapes are processed during source parsing. If an example needs block comments, regexes containing `*/`, or longer code, use an external snippet.

### 5.1. External Snippets for Compiling and Running

Place example files inside a `snippet-files` directory beside the package sources. Example layout:

```text
src/main/java/
  com/example/api/
    NameFormatter.java
    snippet-files/
      NameFormatterExample.java
```

In `NameFormatter.java`'s Javadoc:

```java
/**
 * Formats a name for display.
 *
 * Example:
 * {@snippet class=NameFormatterExample region=basic}
 */
public final class NameFormatter {
    // API implementation
}
```

File `snippet-files/NameFormatterExample.java`:

```java
import java.util.List;

public class NameFormatterExample {
    public static void main(String[] args) {
        // @start region=basic
        List<String> names = List.of("Ada", "Linus");
        System.out.println(String.join(", ", names));
        // @end region=basic
    }
}
```

Javadoc extracts the `basic` region for display. The external file is real source code that can be compiled and tested independently. If snippets live in a separate directory tree, pass `--snippet-path`; on Windows, separate multiple paths with `;`, and on Linux/macOS with `:`.

```bash
javadoc --release 26 -Xdoclint:all -Werror -d build/javadoc -sourcepath src/main/java -subpackages com.example
```

The command above uses the `snippet-files` directory alongside the package. If snippets live in a separate `docs/snippets` tree, add `--snippet-path docs/snippets`.

For Java snippets, compile the external file as regular source code:

```bash
javac --release 26 -Xlint:all -Werror -d build/snippets src/main/java/com/example/api/snippet-files/NameFormatterExample.java
java -cp build/snippets NameFormatterExample
```

If the snippet depends on application classes or external libraries, add the corresponding classpath/module path. When an example is a code fragment that is not a standalone compilation unit, place it inside an external example class with required imports, methods, and context, then select a region so Javadoc displays only the instructional slice.

### 5.2. Testing Examples, Not Just Compiling Them

An example that compiles can still demonstrate wrong behavior or produce unexpected output. For examples with outputs or boundary conditions, write automated tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class NameFormatterExampleTest {
    @Test
    void joinsNamesInInputOrder() {
        List<String> names = List.of("Ada", "Linus");

        String result = String.join(", ", names);

        assertEquals("Ada, Linus", result);
    }
}
```

Place tests under the appropriate module/test source directory and run them with your project's build tool. If an example touches files, networking, or time, use a temporary directory, fake server, or fixed `Clock` so tests are repeatable. Never rely on copying code from rendered HTML pages to test manually once.

### 5.3. When to Use Hybrid Snippets

A hybrid snippet contains both inline text for presentation and a reference to an external file/region for verification. The Standard Doclet compares the processed output of both and reports an error if they diverge. This works well once examples stabilize and the team wants to ensure displayed code never drifts from compiled code.

During initial authoring, prefer standalone inline or external snippets to minimize synchronization overhead. Once stable, convert to hybrid if you need source-verified inline presentation.

## 6. Compiling Code Examples Against the Right Java Release

For a Java 26 learning module, all examples using Java 26 APIs or syntax must be verified on JDK 26 or newer. Check the versions of `java`, `javac`, and `javadoc`; passing `--release 26` to an older JDK does not give that tool JDK 26 APIs or doclets.

```bash
java --version
javac --version
javadoc --version
```

Compile application sources against the Java 26 API baseline:

```bash
javac --release 26 -Xlint:all -Werror -d build/classes @sources.txt
```

`--release 26` constrains language rules, class-file target, and available Java SE/JDK APIs to release 26. If source code calls an API newer than Java 26, the compiler emits an error instead of silently compiling against the installed JDK. When documentation targets an older baseline, use the exact `--release` the product supports and omit newer APIs from examples.

If an example uses a preview feature, state clearly which release's preview it belongs to and compile/run with that same JDK release using `--enable-preview --release 26`. Never present preview APIs as final APIs; this lesson prioritizes examples built on stable APIs.

For modular projects, pass `--module-path` and the corresponding module source path. For projects with annotation processors or generated sources, run generation/compilation before generating Javadoc so all declarations and types referenced by links exist on the classpath/module path.

## 7. Verifying Links in Generated HTML

Once `javadoc` finishes, treat the HTML output like a static website and check its links across three categories:

| Category | Examples | How to Verify |
|---|---|---|
| Internal links | Class, method, package, index, and fragment pages | Verify target files exist and `id` anchors exist in those files |
| Dependency Javadoc links | `{@link ExternalType}` generated via `-link` | Verify `element-list`/`package-list`, final URL, and target API page |
| External URLs in text | RFC links, vendor guides, websites | Run a separate HTTP link checker/crawler, follow redirects, check status |

A link checker can scan the entire `build/javadoc` output directory as well as source Markdown files. Tools such as Lychee or Linkinator can check both relative links and HTTP/HTTPS URLs. When CI runs in an air-gapped environment, separate external link checks into a dedicated job or use appropriate allowlists/caches.

When verifying HTTP URLs, keep in mind:

- Follow redirects to the final URL and verify the final response serves the expected content.
- Do not assume servers always support `HEAD`; some handle only `GET` or return 405 to `HEAD`.
- Configure timeouts, bounded retries, and reasonable concurrency to avoid rate limiting.
- Distinguish 401/403 access-policy responses from true 404 missing pages; flag auth-gated links explicitly rather than ignoring all failures.
- Check fragments/anchors after fetching HTML if the checker supports it; HTTP 200 does not guarantee `#method-name` exists.
- Verify relative links and images in `doc-files` resolve after Javadoc copies them to the output.
- Pin documentation links to a specific release when content must match Java 26 (such as Java SE 26 APIs), rather than always pointing to mutable `latest` pages.

Never treat `javadoc -link` as a substitute for a link checker. `-link` only builds hyperlinks from an external API index; it does not confirm target pages or anchors are alive.

## 8. Checking HTML Content and Accessibility

After link verification, open representative pages in a browser to inspect actual rendering:

- Package/module overviews and class pages have clear summaries.
- Overloaded method links navigate to the exact intended member.
- Code snippets preserve indentation, syntax highlighting, and regions as intended.
- Tables, images, headings, and lists render cleanly on narrow viewports.
- Accented Unicode text (e.g., Vietnamese) renders properly as UTF-8.
- No unintended links point to raw source files or internal resources.

DocLint checks common accessibility issues such as missing `alt` attributes on images and missing captions on tables, but does not replace dedicated accessibility testing. For public-facing Javadoc, run an HTML validator and accessibility checker on the generated output to catch structural errors, contrast issues, heading order, and keyboard navigation problems.

## 9. CI Integration

A documentation verification pipeline for Java 26 can be structured as follows:

```mermaid
flowchart TD
    A[Checkout source and dependencies] --> B[Verify JDK 26+]
    B --> C[Compile source with --release 26]
    C --> D[Run unit/integration tests]
    D --> E[Run javadoc with DocLint and -Werror]
    E --> F[Compile and run external snippets]
    F --> G[Validate HTML and check local links]
    G --> H[Check external URLs and anchors]
    H --> I[Review output and publish docs]
```

Sample commands in a CI job:

```bash
javac --release 26 -Xlint:all -Werror -d build/classes @sources.txt
java -jar test-runner.jar
javadoc --release 26 -Xdoclint:all -Werror -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -d build/javadoc -sourcepath src/main/java -subpackages com.example
javac --release 26 -Xlint:all -Werror -d build/snippets src/main/java/com/example/api/snippet-files/NameFormatterExample.java
java -cp build/snippets NameFormatterExample
```

These commands illustrate order and verification depth; substitute your project's actual `sources.txt`, test runner, package names, and snippet paths. With Maven or Gradle, configure the Javadoc task to pass `--release`, `-Xdoclint:all`, and `-Werror`, while keeping the same JDK toolchain across compilation, Javadoc, and tests. Do not allow the build tool to silently use a different JDK than the one compiling sources.

Archive the generated HTML artifact per build so reviewers can inspect the exact output for each commit. Publish only after Javadoc generation, example compilation, tests, and link checks all pass.

## 10. Common Errors and Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `reference not found` | Misspelled type/member, wrong overload, or missing dependency on classpath/module path | Fix `{@link}`/`@see`, add missing dependency, and check signature |
| `@param` mismatch | Parameter name in comment differs from source or missing type parameter tag | Align names; use `@param <T>` for generics |
| HTML warning/error | Mismatched closing tags, invalid block/inline nesting, unescaped special characters | Fix HTML5 structure and use `{@code}` or entities for literals |
| Missing comments/tags | Public API lacks summary, `@param`, or `@return` | Write meaningful descriptions; do not disable `missing` to hide gaps |
| Snippet renders but fails to compile | Standard Doclet only renders snippets | Use external snippets and compile with `javac` |
| Snippet diverges from real code | Example was copied separately and fell out of sync | Use external/hybrid snippets and test outputs |
| External API links missing | Missing `element-list`/`package-list`, wrong root URL, or modularity mismatch | Fix `-link`/`-linkoffline` and inspect the list file |
| Javadoc succeeds but URLs return 404 | `-link` does not check live HTTP pages or anchors | Run a link checker against generated output |
| Links return 403/429 | Server requires auth or rate-limits crawlers | Verify manually, throttle concurrency, configure justified allowlists |
| Docs pass locally but fail in CI | Mismatched JDK/toolchain or dependency versions | Pin JDK toolchain and dependency versions in CI |
| Output differs from expected source | Misplaced comment or Javadoc picked a closer comment | Enable `-Xlint:dangling-doc-comments` and check comment placement |

Never disable DocLint globally just to turn a build green. When suppressing a specific warning is justified, place `@SuppressWarnings("doclint:...")` on the specific declaration, document the reason, and suppress only the exact group needed. Suppression can hide both warnings and errors in that group, so keep its scope narrow.

## 11. Pre-Publish Javadoc Checklist

- [ ] `java`, `javac`, and `javadoc` run on JDK 26 or newer.
- [ ] Sources compile with `--release 26` and important warnings are resolved.
- [ ] Documentation comments sit directly before the right declarations; packages/modules use `package-info.java`/`module-info.java`.
- [ ] Summaries, `@param`, `@return`, `@throws`, and `@since` accurately reflect the API contract.
- [ ] `javadoc -Xdoclint:all -Werror` passes cleanly.
- [ ] `{@link}`, `{@linkplain}`, `@see`, and `{@docRoot}` point to valid elements/resources.
- [ ] External Javadoc links use matching `element-list`/`package-list` or `-linkoffline`.
- [ ] External snippets are compiled and tested; inline snippets are reviewed against source.
- [ ] Examples with non-trivial output or logic have unit/integration tests.
- [ ] HTML output is checked for internal links, external URLs, redirects, and anchors.
- [ ] Additional HTML/accessibility validation is run for public documentation.
- [ ] Rendered output is visually inspected before publishing.
- [ ] API documentation links are pinned to the exact Java release targeted by the lesson.

## 12. Distinguishing Stable Tools and JDK Releases

Javadoc, DocLint, `javac --release`, `-link`, `-linkoffline`, and `{@snippet}` are standard, current tools on JDK 26; none require `--enable-preview` or an incubator module. `{@snippet}` has been available since JDK 18, so treat it as the standard mechanism for presenting code examples on Java 26 rather than a brand-new feature of this release.

What must be pinned per release are the JDK toolchain and the example API baseline. `--release 26` checks sources and APIs against Java 26; running `javadoc` on JDK 26+ produces docs with the current doclet. Whenever upgrading to another JDK, rerun compilation, DocLint, snippet tests, and link checks to catch changed APIs or URLs.

## References

- [Java SE 26 Javadoc Guide](https://docs.oracle.com/en/java/javase/26/javadoc/index.html)
- [Java SE 26 `javadoc` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html)
- [Java SE 26 Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html)
- [Java SE 26 Snippets Guide](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html)
- [Java SE 26 `javac` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413)
- [W3C Nu Html Checker](https://validator.w3.org/nu/)

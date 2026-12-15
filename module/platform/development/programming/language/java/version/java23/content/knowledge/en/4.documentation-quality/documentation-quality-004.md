# DocLint and Checking Non-Existent References

## 1. Why does Java documentation need to be checked as part of the build?

A Java library can **compile, pass tests, and release successfully** yet have API documentation pointing to a non-existent class, misnaming a parameter, omitting a return value, or rendering broken markup. For libraries used across teams, Javadoc errors can cause callers to invoke APIs incorrectly, misread contracts, or lose confidence in the release.

**DocLint** is the documentation checker included in the JDK toolchain: it analyzes common issues in documentation comments, including **references to non-existent Java elements** as well as syntax/HTML/accessibility issues and missing documentation. DocLint is built into **`javadoc`** and can also be used with **`javac`**. Unlike Java syntax checking, it evaluates **Javadoc** content—the interface API consumers actually read.

The lesson **"DocLint and Checking Non-Existent References"** belongs to the **Documentation Quality** chapter of the **JAVA_VERSION_JAVA23** module. Its goal is to recognize the right **issue category**, reproduce a broken reference, fix it at source, and integrate checking into CI under a sustainable policy.

> **Scope still applicable through 2026-11-29:** DocLint groups and `-Xdoclint` usage are documented in **Oracle JDK 23 and JDK 27**. Markdown documentation comments **`///`** were formalized by **JEP 467 in Java 23** and remain active in current JDKs; no `--enable-preview` is needed for Javadoc Markdown. Examples in this lesson use stable Java APIs and do not depend on Java 23 preview syntaxes that have changed. For new tooling, use a vendor-maintained JDK/distribution rather than keeping an old JDK 23 solely to run DocLint.

**Expected outcomes:** be able to explain how **reference** differs from **missing**, run `javadoc -Xdoclint:all` and `-Werror`, fix broken `{@link ...}`/`@see`/Markdown reference links, verify HTML documentation, and know **what DocLint does not guarantee**.

Authoritative sources: [Oracle JDK 23 — JavaDoc Tool](https://docs.oracle.com/en/java/javase/23/javadoc/javadoc-tool.html), [Oracle JDK 23 — `javadoc` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html), [Oracle JDK 27 — `javadoc` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html), [JEP 467](https://openjdk.org/jeps/467).

## 2. Three verification layers that must not be conflated

When processing an `Api.java` file:

```mermaid
flowchart TD
    A[Java source: declarations + Javadoc] --> B[javac: parses Java and type checking]
    A --> C[javadoc + standard doclet]
    C --> D[DocLint: accessibility / html / missing / reference / syntax]
    D --> E{Any diagnostic?}
    E -->|Error| F[Doc build fails or output is unreliable]
    E -->|Warning| G[-Werror can turn into build failure]
    E -->|None| H[HTML is generated]
    G --> H
    H --> I[Review content, links, and actual appearance]
```

| Layer | What does it check? | What does it NOT guarantee? |
| --- | --- | --- |
| **Java compiler** | Syntactically valid source, names and types in **Java code**, Java language constraints | Accurate descriptions, valid Javadoc links, runnable examples in comments |
| **`javadoc` + DocLint** | Documentation comments included in docs, API references, missing tags, some syntax/HTML/accessibility | Does not replace full HTML conformance checkers, does not prove prose is business-accurate |
| **HTML review and supplemental link checking** | Proper rendering, useful navigation, live external URLs if checked separately | Does not replace compiler/business tests, does not guarantee source/binary compatibility |

**DocLint does not fix bugs for you.** It emits diagnostics at source lines and categorizes them for engineers to address. When seeing a warning, read the **file, location, message, reference kind, and JavaDoc visibility** before deciding on a fix.

## 3. The five DocLint check groups

Oracle JDK 23 and JDK 27 describe five groups:

| Group | Meaning | Examples | Typical diagnostic level |
| --- | --- | --- | --- |
| **`reference`** | References to **Java API elements** not found or misnamed | `{@link MissingType}`, `@see MissingType`, `@param wrongName` | Often **Error** |
| **`missing`** | Missing documentation comments or expected tags | Public method missing `@param` or `@return`; undocumented class | Often **Warning** |
| **`syntax`** | Invalid low-level Javadoc syntax | Invalid inline tag, unescaped `<`/`&` in traditional HTML content | Often **Error** |
| **`html`** | HTML markup issues | Unclosed tag requiring closing, block element inside inline element | Often **Error** |
| **`accessibility`** | Documentation content posing accessibility barriers | HTML image without `alt` attribute, tables missing info for assistive readers | **Error** may occur |

**Two crucial distinctions:**

1. `missing` **does not equal `reference`**. Missing `@param input` is a **completeness** issue; having `@param inputt` when the method only has `input` is a **broken reference to a parameter name**.
2. Do not assume every warning is an error or every error is only a warning. Oracle describes **typical severity**; actual severity depends on violation kind, JDK/doclet, and options. **`-Werror`** tells `javadoc` to **report an error if any warnings occur**.

### 3.1. What does the `reference` group actually check?

References must resolve against Java's **symbol table and API signatures**, not simply look like a clickable URL:

- `{@link Type}`, `{@linkplain Type label}`, and `@see Type`.
- `{@link Type#method(parameterTypes)}` or `{@link #method()}`.
- Markdown links recognized as **Java element references** when using `///`, e.g., `[String#strip()]`.
- Names in `@param` must match the exact formal parameter or type parameter.
- Type names in `@throws`/`@exception` must conform to JavaDoc rules.

To the Java compiler and DocLint, a method named `strip` is **different** from `stripp`; `input` **differs** from `imput`; `#method()` **differs** from `#method(int)`. Case sensitivity and overload signatures matter.

### 3.2. The `missing` group checks documentation coverage

Example:

```java
/// Multiplies a number by two.
public int doubleIt(int number) {
    return number * 2;
}
```

The code compiles and references are not invalid, yet under a strict `missing` policy the documentation comment may require **`@param number`** and **`@return`**. Conversely:

```java
/// Multiplies a number by two.
/// @param numberr number to multiply
/// @return doubled result
public int doubleIt(int number) {
    return number * 2;
}
```

`numberr` does not match `number`: this is a **reference problem**, while also leaving the valid tag for `number` missing. When investigating, prioritize fixing **the actually defined name** rather than disabling the `missing` group.

## 4. Configuring `javadoc`: all groups, individual groups, and CI policy

### 4.1. Options to remember

| Syntax | Effect | When to use |
| --- | --- | --- |
| `-Xdoclint` | Enables recommended DocLint checks | Checking docs during development |
| `-Xdoclint:all` | Enables all **five groups** | **Quality baseline** for public APIs |
| `-Xdoclint:reference` | Enables only the **reference** group | Focusing on invalid Java element references |
| `-Xdoclint:reference,missing` | Enables two groups | Checking symbol links and required tags |
| `-Xdoclint:all,-missing` | All except **missing** | Migrating repos with missing-doc debt while keeping reference/HTML checks |
| `-Xdoclint:none` | Disables DocLint checks | Only with clear justification; **not recommended as a long-term gate** |
| `-Xdoclint/package:-com.vendor.*` | Excludes a package region from DocLint via package filter syntax | Isolating separately managed code; must justify the exception |
| `-Werror` | Causes `javadoc` to error on **warnings** | CI wanting failures if documentation emits warnings |
| `-public`, `-protected`, `-package`, `-private` | Selects declarations included in docs | Fix visibility level before comparing diagnostics across runs |

**Default:** According to the Oracle JDK 23/27 `javadoc` manual, DocLint **is enabled** by default. Even so, write **`-Xdoclint:all` explicitly in pipelines** so reviewers see the policy and build configurations cannot silently turn checks off.

**Specifically:** `-Xdoclint:all,-missing` **does not disable `reference`**. It is useful as a **temporary bridge** when legacy projects have many undocumented public methods, yet a broken `{@link MissingType}` reference must still be fixed. Do not use it to mask documentation bugs that should be solved.

### 4.2. Sample commands

Suppose source resides at `src/demo/docs/ApiDocs.java`:

```bash
# Check all groups and export public API only.
javadoc -d docs-out -public -Xdoclint:all \
    -encoding UTF-8 -docencoding UTF-8 \
    src/demo/docs/ApiDocs.java

# Check only the reference group.
javadoc -d docs-ref-only -public -Xdoclint:reference \
    src/demo/docs/ApiDocs.java

# All except missing, while reference errors are still checked.
javadoc -d docs-migrate -public -Xdoclint:all,-missing \
    src/demo/docs/ApiDocs.java

# CI gate: warnings also cause command failure.
javadoc -d docs-ci -public -Xdoclint:all -Werror \
    -encoding UTF-8 -docencoding UTF-8 \
    src/demo/docs/ApiDocs.java
```

Paths are **illustrations for sources you create in a lab**, not implying files already exist in a study repository. **Use `-Werror` only after establishing a warning policy**, since it applies to `javadoc` warnings in general, not just `missing` warnings.

### 4.3. Checked scope depends on exported documentation scope

According to the Javadoc manual, when run via `javadoc`, DocLint **normally checks the documentation comments used in the generated documentation**. Consequently:

- `-public` checks exported public API documentation; ordinary private code is out of scope.
- `-private` widens what is documented, potentially surfacing more missing descriptions and reference bugs.
- `-protected` is the default visibility level in `javadoc`, though organizations may choose another.
- In some cases, private members of serializable classes still appear under **Serialized Forms** and are checked.

Therefore, **"DocLint PASS" must accompany "which declarations were checked"**. Never take a `-public` PASS as proof that internal/private Javadoc has no errors.

## 5. Three reference forms: JavaDoc tag, Markdown API reference, and regular URL

### 5.1. JavaDoc inline links

Valid example:

```java
/** Uses {@link String#strip()} to remove whitespace. */
public String normalize(String source) {
    return source.strip();
}
```

Conversely, a comment valid in **Javadoc syntax** yet containing a **broken reference**:

```java
/** WRONG: {@link String#stripp()} cannot resolve. */
public String wrongLink(String source) {
    return source.strip();
}
```

Place this snippet in a real class and put the method in the **exported `javadoc` scope**: the compiler still compiles `source.strip()` normally, while the `reference` group catches that `String#stripp()` does not exist. Section 7 provides a **standalone class** with multiple errors so you can observe real diagnostics.

### 5.2. Markdown documentation comments from JDK 23

JEP 467 enables concise API reference links:

```java
/// Uses [String#strip()] to remove whitespace.
///
/// See also [java.util.List] or [the Java String class][String].
public final class MarkdownApiLinks { }
```

Here:

- `[String#strip()]` corresponds to a link to a **Java method**.
- `[java.util.List]` references a **Java class/interface**.
- `[the Java String class][String]` uses custom display text; the label `String` is a valid Java reference.
- `[String#copyValueOf(char\[\])]` shows how Markdown requires escaping square brackets when a method takes an **array parameter**.

A reference to a Java program element must exist in the context `javadoc` can resolve, including **imports and provided dependencies**. If a label looks like a Java element yet does not exist, Javadoc may report a **reference error**.

**Not every `[text]` in Markdown is checked as a Java API link.** For a **Markdown reference definition** `[label]: https://...`, the label resolves per CommonMark. A Markdown pattern not matching Java program-element syntax may render as literal text rather than automatically becoming a JavaDoc error. Do not equate "no error" with a guarantee that every prose link works.

### 5.3. `@see` and method signatures

```java
/// Converts a label into displayable form.
///
/// @see String#strip()
public String display(String input) {
    return input.strip();
}
```

Reference forms must match the exact type/member and signature:

| Notation | Meaning |
| --- | --- |
| `{@link String}` | Type |
| `{@link java.lang.String}` | Fully qualified type |
| `{@link String#strip()}` | Zero-parameter instance method |
| `{@link #display(String)}` | Method on the comment's own class |
| `[String#strip()]` | Markdown link to method, JDK 23+ |
| `[String#copyValueOf(char\[\])]` | Markdown link with array parameter, brackets escaped |
| `@see String#strip()` | Link in "See Also" section |

For overloads, `#method()` does not represent all signatures. Use exact **parameter types**, full parentheses, and package/imports. Do not write `String.stripp` expecting Javadoc to "fuzzy-match" like a spell checker.

## 6. Distinguishing symbol errors from presentation errors

A reference has multiple verification layers:

```text
Author writes {@link Type#method(int)}
              │
              ▼
Javadoc resolves Type in classpath/module path/import scope
              │
              ▼
Checks member + parameter types + visibility / linkability
              │
              ▼
Generates matching URL/anchor in HTML, if doc target exists
              │
              ▼
Browser or external link checker verifies live navigation
```

**Two distinct failures:**

1. **Reference does not exist in the Java symbol graph**: e.g., `String#stripp()`. DocLint `reference` can detect this directly in source. This is the lesson's main topic.
2. **An outdated HTTP/HTTPS URL**: e.g., Markdown `[Guide](https://example.org/old-page)`. DocLint **is not a tool that constantly performs HTTP requests to check 404/redirect/TLS status**. Verifying external links requires a **separate link checker** running with network policies, retry/rate limits, and allowlists.

Do not treat `-Xdoclint:reference` as a guarantee that every URL in HTML is reachable. Conversely, a URL returning HTTP 200 **does not prove** it points to the right Java member or the right version's documentation.

### 6.1. `-link` is not a full-URL check

When documenting a library depending on Java SE or external libraries, `javadoc` offers options like `-link`/`-linkoffline` to configure links to external docs. That helps link to elements not generated in the current doc set, **but it is not a scanner for all broken links on the Internet**.

In CI:

- Ensure the **classpath/module path** includes types that need resolution.
- If linking to external docs, provide external documentation locations matching the Javadoc version/contract.
- When network access is unreliable, consider `-linkoffline` with **pre-staged docs metadata**, while still checking link destinations and version compatibility.
- Do not use a JDK 21 documentation URL to claim a method added only in JDK 25 has a corresponding doc page there.

## 7. Intentional-error lab: Java source compiles yet Javadoc fails

Create `src/docs/qc/BrokenApi.java` in a **separate lab workspace**. This example uses **stable Java source** with Markdown Javadoc `///` from JDK 23:

```java
package docs.qc;

/// An API demonstrating reference errors in documentation.
public final class BrokenApi {
    private BrokenApi() { }

    /// Normalizes a display label.
    ///
    /// WRONG: method [String#stripp()] does not exist.
    /// WRONG: class {@link docs.qc.MissingType} does not exist.
    ///
    /// @param inputt wrong parameter name compared to Java source
    /// @see docs.qc.OtherMissingType
    public static String normalize(String input) {
        return input.strip();
    }
}
```

**Why is the Java code above still valid?** The expression inside the method body calls `input.strip()`—the real `String` API. The names `stripp`, `MissingType`, `OtherMissingType`, and `inputt` reside **inside documentation comments**; the compiler does not need to resolve them to emit bytecode for the method. They become **Javadoc/DocLint issues**.

### 7.1. Step 1 — verify Java compilation

```bash
# Use JDK 23 or a newer JDK still supporting --release 23.
java --version
javac --version
javadoc --version

javac --release 23 -d classes src/docs/qc/BrokenApi.java
```

This is a command for **learners to practice**, not a report of a run on the lesson workspace. In normal compilation mode, `javac` can build `BrokenApi.class` successfully even though docs contain invalid references. Enabling DocLint in `javac` may yield different results; see section 11.

### 7.2. Step 2 — run `javadoc` with full DocLint

```bash
javadoc -d docs-broken -public \
    -Xdoclint:all -Werror \
    -encoding UTF-8 -docencoding UTF-8 \
    src/docs/qc/BrokenApi.java
```

**Expectation:** the command emits diagnostics and fails because the references cannot resolve. Depending on the JDK build and doclet, messages may say **`reference not found`**, **`invalid reference`**, **`@param name not found`**, or equivalent wording. **Do not assume exact line numbers or diagnostic ordering** across JDK 23 and 27.

| Problematic line | DocLint group | Why? |
| --- | --- | --- |
| `[String#stripp()]` | **reference** | No `stripp()` method on `java.lang.String` |
| `{@link docs.qc.MissingType}` | **reference** | No `MissingType` class in the package/context used to build docs |
| `@see docs.qc.OtherMissingType` | **reference** | See-also target does not exist |
| `@param inputt` | **reference** | Actual formal parameter is `input`, not `inputt` |
| Missing `@return` | **missing** | Public method returns `String` without describing the result |

**Takeaway:** `-Werror` is not required for DocLint to see bad references. Serious reference problems are usually reported as **errors even without `-Werror`**. `-Werror` acts as a hard gate on **warnings** such as missing doc comments/tags.

### 7.3. Step 3 — run `reference` alone

```bash
javadoc -d docs-broken-ref -public \
    -Xdoclint:reference \
    src/docs/qc/BrokenApi.java
```

With the same code and environment, you should still see issues for `stripp`, the two missing classes, and `inputt`. However, the **missing `@return`** warning under `missing` may not be emitted when only `reference` is enabled.

**Do not treat `-Xdoclint:reference` as "making Javadoc valid"**: it only narrows **checked groups**, neither fixing source nor certifying HTML/missing/accessibility compliance. Release gates should run a broader policy.

## 8. Fix lab: Javadoc sample with clear contract and valid links

Create **`src/docs/qc/FixedApi.java`**:

```java
package docs.qc;

/// Provides normalization for display labels.
///
/// Output aligns with [String#strip()] and Java string handling.
/// See also [java.util.List] when processing multiple labels.
public final class FixedApi {
    private FixedApi() { }

    /// Strips leading and trailing whitespace from the input string.
    ///
    /// This operation does not mutate the original `String`.
    ///
    /// @param input input string, must not be `null`
    /// @return string after stripping leading and trailing whitespace
    /// @throws NullPointerException if `input` is `null`
    /// @see String#strip()
    public static String normalize(String input) {
        return java.util.Objects.requireNonNull(input, "input").strip();
    }
}
```

**What was fixed:**

1. `String#stripp()` changed to **`String#strip()`**, present since Java 11.
2. `MissingType`/`OtherMissingType` replaced with real references (`String`, `java.util.List`).
3. `@param inputt` changed to **`@param input`**, matching the method signature.
4. Added **`@return`** for the `String`-returning method.
5. Added `@throws NullPointerException` matching the `requireNonNull` behavior in the body.
6. Used **one contiguous `///` group**, including blank `///` lines, so main description and tags are not accidentally lost.

### 8.1. Re-run checks

```bash
javac --release 23 -d classes src/docs/qc/FixedApi.java

javadoc -d docs-fixed -public \
    -Xdoclint:all -Werror \
    -encoding UTF-8 -docencoding UTF-8 \
    src/docs/qc/FixedApi.java
```

**Expectation:** with the source above, a JDK supporting Java 23+, and an appropriate classpath, `javadoc` no longer reports the intentional reference errors from BrokenApi. A specific environment build might still report other diagnostics if options, doclet, classpath, or build JDK change; inspect actual output and exit code.

Open **`docs-fixed/docs/qc/FixedApi.html`** and verify **summary, links, method description, and block tags**. Verification does not end at exit code: a reference can resolve while **descriptive prose** still omits critical business details.

### 8.2. Navigation verification is not HTTP verification

If HTML renders text for `java.util.List` without creating a link to an external Java SE page, inspect **external-doc links configuration** (`-link` or `-linkoffline`) rather than concluding `List` does not exist. DocLint checks **Java element name resolution** in context and has a specific rendering scope; generating/navigating external URLs also depends on how external docs are linked.

## 9. Reference resolution: classpath, module path, imports, and overloads

### 9.1. Many "not found" errors are actually missing build context

Suppose an application library contains:

```java
/// Uses {@link com.acme.contract.PaymentResult} to return the result.
public void pay() { }
```

If `PaymentResult` **does exist in a dependency**, yet when invoking `javadoc` you omit the right **classpath/module path**, DocLint can report **reference not found**. Distinguish:

- **Typo / genuinely absent**: fix the target in documentation.
- **Target exists but is not on the resolution path**: fix the invocation (`--class-path` or `--module-path`, source path, module relationships) to match the build.
- **Target was renamed/removed** in a dependency release: update docs to match the real API version rather than keeping an old dependency to silence warnings.
- **Target is an internal/private API** that should not be exposed: consider rewriting docs to point to an appropriate public API instead of arbitrarily adding `--add-exports` just to make the link appear.

Do not mask errors with `-Xdoclint:none` immediately upon seeing "cannot find symbol". First **compare dependency versions** against the artifacts actually used in production.

### 9.2. Write fully qualified names when ambiguous

References can use simple names via imports or be fully qualified:

```java
import java.util.List;

/// Returns results as a [List].
///
/// @see java.util.List
public final class ResultLists { }
```

In long documentation, use **fully qualified names** when two types share a simple name across different packages. For method overloads, include signatures:

```java
/// See [String#valueOf(int)] and [String#valueOf(long)].
public final class StringLinks { }
```

Do not write a non-existent signature and blame the doclet. JavaDoc needs to locate the exact **member with matching parameter types**; it is not a fuzzy text search.

### 9.3. Array example: escape Markdown before resolving Java method

```java
/// See [String#copyValueOf(char\[\])].
public final class ArrayLinks { }
```

In Markdown links, `[` and `]` in `char[]` must be escaped as `\[\]` so the parser captures the **full label**, enabling JavaDoc to resolve the Java signature. Without escaping, the failure may stem from **Markdown label syntax** rather than `String.copyValueOf(char[])` not existing.

**Do not change Java method signatures to appease the Markdown parser.** Check **both layers**: was the reference parsed as intended, and does the target exist in the Java symbol graph?

## 10. DocLint and Markdown Javadoc: where errors are flagged vs rendered literally

JEP 467 lets JavaDoc tags and Markdown coexist:

```java
/// Converts a string to a form without extra whitespace.
///
/// See [String#strip()].
///
/// @param input input string
/// @return normalized string
public static String normalize(String input) {
    return input.strip();
}
```

Key points to remember:

- **`///`** is the comment marker on **every source line**, even blank lines.
- `[String#strip()]` is understood by Javadoc as a Java element link and checked by the `reference` group.
- `@param` and `@return` remain **block tags** when placed outside literal code.
- **CommonMark** Markdown does not treat every awkward-looking sequence as a syntax error. Missing a closing fence may render markup as a large code block or literal text instead of producing a clear diagnostic.
- JavaDoc tags **inside code spans or fenced/indented code blocks** are treated as **literal**, not real `@param` or `{@link}` tags.

Example of a **text-only** reference:

````java
/// In this example, `{@link DoesNotExist}` sits inside a code span.
///
/// ```java
/// // {@link AlsoNotAType}
/// ```
public void showLiteralExamples() { }
````

In a real `.java` file, backticks around `{@link DoesNotExist}` keep it in a **literal code span**, and `{@link AlsoNotAType}` sits inside a code fence. **Do not use this pattern expecting DocLint to catch a missing symbol**: this exemplifies **non-resolved tag regions**.

A physical blank line **without `///`** in the middle of a Markdown comment splits the comment; only the group closest to the declaration is used. Thus a group with bad references that got dropped may **no longer be checked by DocLint when running `javadoc`**, because it is excluded from exported docs. That is why **source and HTML review** remain essential even when DocLint PASSES.

### 10.1. Markdown links that "look plausible" but are not program-element links

```java
/// [Project Introduction](https://example.org/docs) is an external URL.
///
/// [Main Documentation][project-docs] is a Markdown reference link.
///
/// [project-docs]: https://example.org/docs
public final class ExternalDocs { }
```

These are **Markdown links to HTTP URLs**, not Java types/members for the `reference` group to verify. If the URL changes, DocLint does not call HTTP endpoints and **cannot replace an external link checker**.

For reference definitions inside a Markdown documentation comment, **labels must be defined in the appropriate scope**; reference labels across the boundary between main description and Javadoc block tags are restricted by spec, so do not scatter definitions across comments expecting the parser to find them.

## 11. `javac` also has DocLint, but its scope differs from `javadoc`

The Oracle JDK 23 `javadoc` manual notes the distinction:

- When running **`javadoc`**, DocLint defaults to analyzing **documentation comments used to generate documentation**. The list is shaped by `-public`/`-protected`/`-package`/`-private` and included packages/modules.
- When running **`javac`**, DocLint relies on the compiler's **`-Xdoclint...`** options to decide which comments to check; it lacks `javadoc`'s "only comments emitted to generated HTML" scope.
- **`javac` does not enable DocLint by default**, unlike **`javadoc` which enables DocLint by default** per Oracle manuals. To have the compiler check comments, pass `-Xdoclint` or `-Xdoclint:all` explicitly.
- `javac` handles **compilation**, not replacing HTML generation or **standard doclet** layout/link-rendering checks.

Example:

```bash
# Compile Java source only targeting Java 23.
javac --release 23 -d classes src/docs/qc/FixedApi.java

# Compile and ask compiler DocLint to check all groups.
javac --release 23 -Xdoclint:all \
    -d classes src/docs/qc/FixedApi.java

# Generate HTML and enforce javadoc's DocLint + -Werror policy.
javadoc -public -d docs-fixed -Xdoclint:all -Werror \
    src/docs/qc/FixedApi.java
```

**Why run both?** Integrating `javac -Xdoclint` gives early feedback while editing source, yet the **shipped artifact is HTML**: opening it in a browser and checking layout, headings, code examples, and links remains the job of the `javadoc`/review stage.

**Do not assume enabling `-Xdoclint` on `javac` makes `javadoc` inherit the policy automatically.** Each command/tool invocation needs explicit configuration in CI or the corresponding build-system task.

### 11.1. Complementary check: `-Xlint:dangling-doc-comments`

Since **JDK 23**, `javac` includes an option directly relevant to documentation quality: **`-Xlint:dangling-doc-comments`** (JDK-8303689). It warns on documentation comments that are **redundant or misplaced** near declarations; Oracle continues documenting this flag in JDK 27.

```bash
# Warn on redundant or misplaced documentation comments.
javac --release 23 -Xlint:dangling-doc-comments \
    -d classes src/docs/qc/FixedApi.java

# Combine checking bad references in docs with comment placement checks.
javac --release 23 -Xdoclint:all -Xlint:dangling-doc-comments \
    -d classes src/docs/qc/FixedApi.java
```

**Distinguishing roles:** `-Xdoclint:reference` checks **Java elements mentioned inside documentation comments**; `-Xlint:dangling-doc-comments` finds **comments not properly attached to declarations** (such as a `///` group before a physical blank line). These are **two complementary checks**, not replacements for final HTML review.

If you want **CI to fail on compiler warnings**, add `-Werror` to the **corresponding `javac` command**. The `-Werror` flag on `javadoc` is a **separate invocation** and does not turn compiler warnings into errors when compilation runs in a separate task.

Sources: [Oracle JDK 23 Release Notes — JDK-8303689](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) and [Oracle JDK 27 `javac` manual](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

## 12. Visibility limits, classpath, and module path

DocLint depends not only on comment text, but also on **Java source resolution context**.

| Factor | Impact | Proper action |
| --- | --- | --- |
| `-public` | Primarily checks exported public API | Use for public library docs |
| `-protected` | Includes protected API (`javadoc` default) | Suitable for libraries designed for subclassing |
| `-private` | Broad scope, may expose internal undocumented comments | Use only when intentionally generating internal docs |
| `--class-path` | Supplies classes/dependencies on classpath | Ensure exact artifact versions; do not add old JARs to mask bugs |
| `--module-path` | Supplies modules in modular applications | Check readability/exports and actual module graph |
| `--source-path` or `-sourcepath` | Directs Javadoc to source tree for finding packages | Avoid checking a single file while skipping remaining packages |
| `-subpackages` | Selects package subtrees to generate docs for | Keep scope consistent between local and CI |
| `-Xdoclint/package:...` | Restricts or excludes packages from DocLint | Use as an intentional, documented exception |

**A "reference not found" is not always a typo.** When a target belongs to a dependent module, check:

1. Does the module/package/type still exist in the dependency version you are using?
2. Is the module on the module path, and is the referenced package exported/readable in the module graph?
3. Are the docs task's source path/classpath consistent with the production compile task?
4. Is the method an overload with the right signature, or was it renamed/removed across versions?
5. Does the reference accidentally point to an internal API outside the public contract?

If code compiles with a dependency yet `javadoc` fails, compare **options passed to both tools**. Never conclude "DocLint has a false positive" before checking classpath/module path and versions.

### 12.1. External dependencies and API versioning

Suppose Javadoc in package `docs.api` has `{@link com.vendor.lib.Result}`. If the library moved `Result` to another package in a new release, **update Javadoc** to reflect the new API. Merely keeping an old JAR on `--class-path` so docs "PASS" produces a **symbol-valid link** that is **wrong for the current product's usage contract**.

**DocLint's goal is reference consistency against the Java symbols the tool sees**, not knowing a vendor's roadmap or binary compatibility policy. Run against the **exact dependency graph of the release**.

## 13. Warning policy: fix, controlled exceptions, never hide everything

### 13.1. Migrating large repositories incrementally

A legacy codebase with thousands of public members missing `@param`/`@return` may struggle to enable `-Werror -Xdoclint:all` in one commit. Transition in stages:

**Stage 1 — block critical errors:**

```bash
javadoc -d docs-stage1 -public -Xdoclint:all,-missing \
    -Werror src/docs/qc/FixedApi.java
```

This command **does not disable `reference`**. It excludes `missing` from DocLint while still requiring zero warnings/errors in references, syntax, HTML, and accessibility.

**Stage 2 — pay down `missing` debt:** Inventory public types/methods lacking comments/tags, prioritize heavily used APIs, and schedule real contract writing rather than adding hollow comments just to "pass lint".

**Stage 3 — enable all groups:**

```bash
javadoc -d docs-strict -public -Xdoclint:all -Werror \
    src/docs/qc/FixedApi.java
```

This command is illustrative; in real project CI, replace `FixedApi.java` with **the full public API source scope to release**, ensuring all dependencies are present.

### 13.2. Package filtering — explicit exception choice

```bash
# Example: check all, but exclude a legacy package tree
# from DocLint if temporarily approved.
javadoc -d docs-packages -Xdoclint:all \
    -Xdoclint/package:-docs.legacy.* \
    -sourcepath src -subpackages docs
```

This **does not mean legacy code is safe or adequately documented**; it is purely a scope exception. Record **owner, rationale, review date**, and maintain an inventory of packages outside the gate.

### 13.3. Declaration-level suppression

Oracle JDK 23/27 supports `@SuppressWarnings` for DocLint, for example:

```java
/// Transitional API, maintained by another team.
@SuppressWarnings("doclint:missing")
public final class HistoricalAdapter {
    // Example of annotation scope, not complete production code.
}
```

`"doclint:missing"` silences a specific warning group within supported scope (which may affect lexically enclosed declarations per contract), **without suppressing the `reference` group**. A blanket `@SuppressWarnings("doclint")` suppresses **all five groups** and should be avoided except under strongly justified exceptions.

**Do not abuse suppression** to ignore `{@link NonexistentType}`: that link is useless to API users even if the tool stops complaining. Adding a suppression requires a code review explanation and a removal plan.

## 14. Practical CI gate: build docs, capture diagnostics, and check exit codes

A sound pipeline must **fail clearly**, preserve logs for investigation, and never confuse **warnings**, **errors**, and **post-build HTML content**.

### 14.1. Bash/Linux/macOS

Assuming in a dedicated project workspace that package `docs.qc` contains only the **fixed source** (no `BrokenApi` from the lab):

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p reports

javadoc \
  -d reports/api \
  -public \
  -sourcepath src \
  -subpackages docs.qc \
  -encoding UTF-8 \
  -docencoding UTF-8 \
  -Xdoclint:all \
  -Werror \
  2>&1 | tee reports/javadoc.log

echo "JavaDoc quality gate PASSED."
```

**Explanation:**

- `set -euo pipefail` prevents `tee` from masking a non-zero exit code from `javadoc` in Bash.
- `-sourcepath src -subpackages docs.qc` ensures documentation covers the **entire package subtree**, not just a single file.
- `-public` enforces public API scope. If shipping protected APIs, switch to `-protected` and stay consistent in CI.
- `-Werror` turns warnings into failure conditions (in addition to existing errors).
- `reports/javadoc.log` should be stored as a diagnostic artifact **according to log retention and security policies**.

If both `BrokenApi.java` and `FixedApi.java` remain in `src/docs/qc`, the gate **must fail** because BrokenApi contains intentional bugs. When practicing, use **two separate lab workspaces** or select only FixedApi when verifying fixes.

### 14.2. Windows PowerShell

Equivalent pattern using real exit codes:

```powershell
New-Item -ItemType Directory -Force -Path .\reports | Out-Null

& javadoc -d reports\api -public -sourcepath src -subpackages docs.qc -encoding UTF-8 -docencoding UTF-8 -Xdoclint:all -Werror

if ($LASTEXITCODE -ne 0) {
    throw "JavaDoc quality gate failed with exit code $LASTEXITCODE"
}

Write-Output "JavaDoc quality gate PASSED."
```

This is an example to run **in the learner's project workspace**. In PowerShell 5.1, do not copy Bash's `set -euo pipefail`. If logging is needed, use appropriate redirection/`Tee-Object` and **preserve `javadoc`'s exit code**, rather than checking the last pipeline command's exit status uncritically.

### 14.3. Integrating into modern build systems

With Maven/Gradle or another build tool, configure the **Javadoc generation task** as part of the quality gate:

1. Select the **exact JDK toolchain** used for the release.
2. Provide the same **dependencies, source path, and module path** as when building the library.
3. Configure **DocLint groups** and explicit warning policies.
4. Run docs generation **in CI** for all public/protected APIs to be shipped.
5. Retain **diagnostic logs and generated HTML** for inspection when the gate fails.
6. Enable `javac -Xlint:dangling-doc-comments` in compiler checks when detecting redundant/misplaced comments.
7. Run **smoke tests** checking HTML content, and an **external link checker** if documentation contains many HTTP URLs.

Do not copy an obsolete/unsupported plugin version just for illustration. How CLI options are passed to each build tool **may vary**; verify against the current plugin version actually used by the project.

## 15. Checking beyond DocLint: valid documentation can still mislead

DocLint **does not fully guarantee prose accuracy**. Example:

```java
/// Returns a result greater than or equal to 0.
///
/// @return non-negative result
public int offset() {
    return -42;
}
```

The description may have all tags and zero broken references, yet **contradict the method's real contract**. Source review, unit tests, or executable examples are what catch this.

Items requiring independent verification:

| Issue | Does DocLint guarantee detection? | Appropriate check |
| --- | --- | --- |
| `{@link MissingClass}` | **Detectable in `reference` group** | Run Javadoc with right classpath/module path |
| `@param wrongName` | **Detectable in `reference` group** | Align name with method declaration |
| Missing `@return` | **Detectable in `missing` group** | Add result description |
| Abnormal HTML/attributes | **Partially detectable** | DocLint + HTML accessibility validator if needed |
| An HTTP link returning 404 | **Not guaranteed** | External URL checker with rate limits |
| Code sample in prose fails at runtime | **Not guaranteed** | Compile/run snippet tests separately on target JDK |
| Javadoc misstates thread safety or exception semantics | **No** | Technical review against tests/implementation |
| Two `///` groups split, losing first paragraph | **Not guaranteed** | Source diff review + HTML inspection |
| Documentation comment redundant or improperly attached | **Not guaranteed by DocLint** | Add `javac -Xlint:dangling-doc-comments` from JDK 23 |
| `{@link ...}` inside a Markdown code fence | **Does not resolve as real JavaDoc tag** | Check fence syntax and author intent |
| Docs link to an old version where the type still exists | **Lacks business context** | Audit release docs and dependency API evolution |

**Never equate "zero DocLint diagnostics" with "production-grade documentation quality".** DocLint is an **automated layer**, whereas strong documentation requires accurate behavior, clear input/return conditions, exceptions, concurrency, resource lifecycle, and security.

## 16. Investigation workflow on a "reference not found" diagnostic

When `javadoc` reports an unresolved reference, follow this sequence:

```mermaid
flowchart TD
    A[DocLint: reference not found] --> B{Does target exist in current JDK/dependencies?}
    B -->|No| C[Fix or remove link per current public API]
    B -->|Yes| D{Is name exact? package/type/member/signature/case}
    D -->|Wrong| E[Fix name and overload signature]
    D -->|Right| F{Are classpath/module-path/source scope right?}
    F -->|No| G[Fix javadoc task & dependency graph]
    F -->|Yes| H{Inside literal/code fence or special Markdown link?}
    H -->|Yes| I[Review Markdown/Javadoc syntax]
    H -->|No| J[Check visibility/exports/doclet/JDK version]
    C --> K[Re-run DocLint and inspect HTML]
    E --> K
    G --> K
    I --> K
    J --> K
```

**Evidence-based fixes:**

- `String#stripp()` → typo, change to `String#strip()`.
- `@param inputt` when method has `input` → change `inputt` to `input`.
- `com.vendor.Result` unresolved → check the right dependency JAR/module/version; if API was removed or renamed, update the reference.
- Markdown `[String#copyValueOf(char[])]` renders wrong → check CommonMark's **escaping `[`/`]`** rule rather than altering the existing Java signature.
- `[Guide](https://...)` leads to a missing page → use an **external link checker**; this is not Java reference resolution.

In every case, **fix the root cause**, avoiding disabling `reference` or adding broad suppressions just to turn the pipeline "green" while readers still see broken docs.

## 17. Common mistakes when integrating DocLint

| Symptom | Possible cause | Current fix |
| --- | --- | --- |
| `reference not found` for `String#stripp()` | Method does not exist, typo | Fix to `String#strip()` and re-run `reference` |
| `@param name not found` | Tag name differs from formal parameter | Sync `@param` with method signature |
| `@see` to class fails even though code compiles | Type missing, wrong package, or missing dependency in Javadoc invocation | Check package/type and `--class-path`/`--module-path` |
| Only warns "no @return" | Missing block tag describing return value | Add `@return` or check whether method actually returns a value |
| No "missing" warnings appear | Command uses `-Xdoclint:reference` or `all,-missing` | Enable `-Xdoclint:all` when wanting full checks |
| DocLint misses a 404 HTTPS link | It is an **external URL**, not a Java program-element reference | Use a dedicated HTTP link checker |
| Source has Markdown link yet no error even though it renders literally | Link not recognized as Java element reference, or inside code span/fence | Check Markdown semantics and HTML |
| `javadoc` fails on private APIs when `-public` passed earlier | Generation scope changed to `-private` or Serialized Forms | State visibility scope, fix docs if needed |
| `javadoc` FAILS under `-Werror` despite zero reference errors | Other warnings exist, such as missing docs/tags | Read diagnostics; fix or set controlled exception policy |
| `javac` compiler PASSES yet CI `javadoc` FAILS | `javac` compilation does not cover Docs/DocLint policy | Do not treat the two tasks as equivalent |
| Warnings vanish after adding `@SuppressWarnings("doclint")` | Overly broad suppression | Narrow by group and document rationale |
| Links in generated pages are not clickable as expected | External-doc linking or target excluded from docs | Check `-link`, API scope, link targets, and HTML |
| Same source yields different diagnostics on JDK 23 vs 27 | Different JDK/doclet, scope options, or docs/markup updates | Pin toolchain per release, inspect target JDK docs |
| Switching to `-Xdoclint:none` makes build green | Checks were disabled; source errors remain | Restore at least `reference` and plan for `all` |
| Code in Javadoc fence is not linted as Java | Code sits in literal Markdown, not real compiled code | Use snippet compilation/tests when example correctness is needed |
| First paragraph of `///` disappears from HTML | Blank source line **without `///`** split the comment | Keep blank `///` lines in the same group and review HTML |
| Extra/misplaced `///` group not reported by DocLint | Dangling comment is not attached to a declaration | Add `javac -Xlint:dangling-doc-comments` |
| `///` unrecognized despite JDK 23+ | Tool invocation may have passed `--disable-line-doc-comments` | Remove disabling option if using Javadoc Markdown |

## 18. Exercises with answers

### Exercise A — Classifying bugs by DocLint group

Given public method:

```java
/// Returns a label string.
///
/// See [String#stripp()] to normalize.
///
/// @param labelName input label
public String label(String input) {
    return input.strip();
}
```

**Question:** what issues exist at minimum? Which groups detect them?

**Answer:** `[String#stripp()]` is a bad reference; `@param labelName` has no matching formal parameter, also a reference problem; missing `@return` and `@param input` belong to missing/documentation coverage, depending on diagnostics. `-Xdoclint:reference` focuses on name errors, while `-Xdoclint:all` checks missing tags as well. Fix to `[String#strip()]`, `@param input`, and add `@return`.

### Exercise B — Java symbol reference or external URL?

Consider:

```java
/// See [String#strip()] to normalize.
///
/// See [project documentation](https://example.org/guide) to install.
public final class Links { }
```

**Answer:** `[String#strip()]` is a **Java program-element reference** that DocLint can resolve; `https://example.org/guide` is an **external HTTP link** requiring a separate tool/process if you want to confirm it stays reachable. Never treat DocLint PASS as proof of HTTP 200.

### Exercise C — Fixing missing-dependency errors

Class `PaymentService` uses dependency `com.example.payment-client`, with docs pointing to `com.example.payment.Result`. Unit tests/compile have the dependency, yet `javadoc` reports `Result` not found.

**Question:** should `reference` be disabled or the build fixed?

**Answer:** first **compare the dependency graphs** of the `javadoc` task and compile task; verify `--class-path`/`--module-path`, package, and version of `Result`. If `Result` was genuinely renamed or is no longer public, **update the documentation** to match the supported API. Never disable `reference` to hide errors.

### Exercise D — Designing a transition policy

A public library has 400 warnings for missing `@param` but zero reference errors. The team wants to enable documentation quality checks today without fixing all comments at once.

**Suggested answer:** use **`-Xdoclint:all,-missing -Werror`** as a transition step, preserving `reference/html/syntax/accessibility`, inventory `missing` debt with owners and deadlines, fix incrementally, and then move to **`-Xdoclint:all -Werror`**. Do not use `-Xdoclint:none` or blanket `@SuppressWarnings("doclint")`.

### Exercise E — Checking split Markdown source

```java
/// This is the summary to keep.

/// @return processed value
public int compute() {
    return 1;
}
```

**Answer:** A physical blank line splits the two `///` groups; the summary is detached, and the `@return` group closest to the method is selected. Replace the physical blank line with **`///`**, regenerate HTML, and inspect the summary. DocLint may emit some description warnings, but **is not guaranteed** to catch all such cases.

### Exercise F — Writing accurate docs for overloaded methods

Suppose there are two methods `convert(int)` and `convert(long)`. Write two links pointing to the right overloads:

```java
/// Use [#convert(int)] for 32-bit integers.
///
/// Use [#convert(long)] for 64-bit integers.
public final class Converter {
    private Converter() { }

    /// @param number 32-bit integer
    /// @return converted integer
    public static String convert(int number) {
        return Integer.toString(number);
    }

    /// @param number 64-bit integer
    /// @return converted integer
    public static String convert(long number) {
        return Long.toString(number);
    }
}
```

**Answer:** The two references `[#convert(int)]` and `[#convert(long)]` target different overloads. Run DocLint to verify both. Do not shorten them to `[#convert()]`—a non-existent signature—just for brevity.

## 19. Pre-release documentation quality checklist

1. **Choose a vendor-supported JDK toolchain**, aligned with the product's API target. Markdown Javadoc `///` is stable since JDK 23, requiring no preview.
2. **Define documentation scope:** which public/protected APIs are exported, and are source packages/modules and dependencies accurate?
3. **Enable DocLint explicitly:** `-Xdoclint:all` in the target quality gate.
4. **Verify references:** `{@link ...}`, `{@linkplain ...}`, `@see`, Markdown `[Type#member()]`, and targets resolve to the exact type/signature.
5. **Verify `@param`:** formal parameter and type parameter names match Java declarations.
6. **Verify `@return` and `@throws`:** complete and contract-accurate, not empty boilerplate tags.
7. **Check `syntax/html/accessibility`:** avoid invalid markup or docs unsuitable for assistive technology users.
8. **Use `-Werror` when policy permits:** warnings must be resolved or have an explicitly justified temporary exception.
9. **If missing-doc debt remains:** `-Xdoclint:all,-missing` can be used temporarily, without turning off `reference`.
10. **No broad suppression:** every `@SuppressWarnings("doclint:...")` or package exemption needs an owner and rationale.
11. **Ensure resolution context:** classpath, module path, source path, and dependency versions match the actual release.
12. **Distinguish Java symbols from external URLs:** check HTTP links with a separate tool if needed.
13. **Preserve Markdown comment groups:** do not remove blank `///` lines; watch formatters and code fences.
14. **Run `javadoc` in CI** with full source scope, saving diagnostics/exit codes.
15. **Add `javac -Xlint:dangling-doc-comments`** for redundant/misplaced comments not fully caught by DocLint.
16. **Review generated HTML:** paragraphs, tables, headings, code fences, links, and tags on key APIs.
17. **Verify business accuracy:** descriptions of threading, nullability, timeouts, security, and exception behavior match code/tests.
18. **Do not trust a single-file PASS:** verify all shipped API packages, not only `FixedApi.java`.
19. **Compare per JDK version:** doc layouts/diagnostics may evolve; do not enforce an old HTML snapshot across every release.

## 20. Authoritative and still-applicable references

1. [Oracle JDK 23 — JavaDoc Tool](https://docs.oracle.com/en/java/javase/23/javadoc/javadoc-tool.html): role of standard doclet, DocLint, warning on checking limitations, and need to read generated HTML.
2. [Oracle JDK 23 — `javadoc` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): `-Xdoclint`, the five groups, `-Xdoclint/package`, `-Werror`, visibility options, classpath/module path.
3. [Oracle JDK 27 — `javadoc` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): confirms DocLint groups and options continue applying in current JDKs.
4. [Oracle JDK 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): reference resolution, `{@link}`, `@see`, `@param`, `@throws`, main description, CommonMark links, and comment boundaries.
5. [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): current Javadoc contract on syntax, links, Markdown, and tags.
6. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` syntax made an **official feature in JDK 23**.
7. [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): Markdown link syntax, reference labels, JavaDoc tags in code spans/fences, and CommonMark error diagnostic limits.
8. [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): syntax continues applying on newer JDKs.
9. [Oracle JDK 23 — `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): using `-Xdoclint` in the compiler, distinct from the HTML generator.
10. [Oracle JDK 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): current compiler options and compilation checks.
11. [Oracle JDK 23 — `Elements` API](https://docs.oracle.com/en/java/javase/23/docs/api/java.compiler/javax/lang/model/util/Elements.html): API for annotation processors/tooling to read documentation comments attached to elements.
12. [CommonMark Specification](https://spec.commonmark.org/0.31.2/): reference links, code spans/fences, escaping, and cases where malformed Markdown still renders literally.
13. [Oracle JDK 23 Release Notes — JDK-8303689](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): `-Xlint:dangling-doc-comments` checks redundant/misplaced documentation comments, still supported in JDK 27.

**Conclusion:** Javadoc quality is not merely lines of prose, but also **accurate resolution of Java API references**. DocLint `reference` catches invalid `{@link}`, `@see`, Markdown element links, or `@param` names; `missing` catches missing docs; `-Xdoclint:all -Werror` provides a CI gate. Nevertheless, DocLint **is not an HTTP link checker or a verifier of full prose semantics**. Combine **compiler + DocLint + HTML review + business-content verification** so documentation for Java 23 and modern JDKs is truly trustworthy.

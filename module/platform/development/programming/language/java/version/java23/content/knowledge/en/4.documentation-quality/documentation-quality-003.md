# Detecting Misplaced Comments with -Xlint:dangling-doc-comments

> **Chapter:** Documentation Quality — **JAVA_VERSION_JAVA23**. This lesson uses the **`javac -Xlint:dangling-doc-comments`** option to find documentation comments that are **redundant, unattached to a declaration, or placed after the start of a declaration**. This is a tooling improvement added in **JDK 23 (JDK-8303689)** and remains useful on current JDKs; the lesson also connects with **Markdown Javadoc `///`** standardized in JDK 23 (JEP 467).

**Currency — 2026-11-29:** `-Xlint:dangling-doc-comments` exists in **JDK 23** and remains documented in the **JDK 27** `javac` manual. It is a **compiler warning**, not a runtime API, preview, or incubator feature. `///` Markdown documentation comments have been a **stable** feature since JDK 23; no `--enable-preview` is required for this lesson. Use a currently supported JDK for production builds, and choose `--release` according to the true minimum runtime compatibility target.

## 1. Lesson objectives

After this lesson, you will be able to:

1. Explain what a **documentation comment** is and why its **position** affects the generated HTML documentation.
2. Distinguish documentation comments `/** ... */`, `///` from regular comments `/* ... */` or `// ...`.
3. Use `javac -Xlint:dangling-doc-comments` to locate documentation comments not properly attached to declarations.
4. Detect three primary cases: a class comment **before package/import**, a comment placed **after an annotation/modifier**, and **multiple documentation comments** before a single declaration.
5. Explain which comment `javadoc` actually uses when multiple comments appear in the same position.
6. Identify the `///`-specific pitfall where **a blank line without `///`** splits a comment into two parts.
7. Fix issues by **moving comments**, **merging comments**, or **converting decorative banners** into regular comments.
8. Combine `-Xlint` with `-Werror` intentionally in CI; avoid confusing warnings with default compiler errors.
9. Use `-Xlint:all`, `-Xlint:all,-dangling-doc-comments`, and `@SuppressWarnings("dangling-doc-comments")` in the right scenarios.
10. Distinguish **placement lint** from **DocLint** (`-Xdoclint`), which checks syntax/tags/links/content.
11. Configure Maven/Gradle workflows so builds do not break on generated sources containing decorative Javadoc.
12. Design positive/negative tests, review checklists, and a strictness rollout roadmap for large projects.
13. Identify linter limitations, including **false positives** and cases where documentation remains missing or wrong even when compilation emits no warnings.

**Prerequisites:** JDK 23 or newer with `javac`/`javadoc`. Basic Java examples, no external libraries. If running `--release 23` with a newer compiler, that compiler must still support target 23; verify via `javac --help`.

## 2. Regular comments vs documentation comments

In Java, different comment styles serve different purposes:

| Syntax | Kind | Treated by Javadoc as a documentation comment? | Notes |
|---|---|---|---|
| `// Note` | Single-line comment | **No** | Suitable for short explanations inside code |
| `/* Note */` | Regular block comment | **No** | Can be used for banners/implementation notes |
| `/** Documentation */` | **Traditional Javadoc** | **Yes** | Must be attached in the right spot before declaration |
| `/// Markdown documentation` | **Markdown Javadoc** | **Yes since JDK 23** | `///` lines must be contiguous |

**Documentation comments are tool-facing metadata**, not merely text for human source readers. Javadoc uses them to generate API docs for classes, methods, constructors, fields, enum constants, packages, and modules depending on context.

A well-written comment in the wrong place may still **fail to appear on the expected API page**.

### A correct example

~~~java
package example.docs;

/// Provides integer addition with overflow checking.
public final class Calculator {

    private Calculator() {
    }

    /// Adds two integers, throwing an error if `int` bounds are exceeded.
    ///
    /// @param a first operand
    /// @param b second operand
    /// @return sum
    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }
}
~~~

**Note:** `@param` must match the parameters of the declaration being documented; do not put `@param a`/`@param b` on the `Calculator` class documentation. Placement lint does not catch tag-content bugs like that; use `-Xdoclint` to check Javadoc content and references.

### Why is a separate warning category needed?

Javadoc can **ignore** documentation comments not located in valid positions. Looking only at generated HTML makes it hard for authors to notice a missing description. `-Xlint:dangling-doc-comments` catches them **at compile time** rather than waiting for an HTML documentation review.

## 3. Feature introduced in JDK 23 and still valid

The Oracle JDK 23 Release Notes, under **JDK-8303689**, introduced this lint category:

~~~shell
javac -Xlint:dangling-doc-comments Example.java
~~~

It can be enabled in three ways:

~~~shell
# Check only redundant/misplaced documentation comments:
javac -Xlint:dangling-doc-comments Example.java

# Enable all recommended lint categories:
javac -Xlint Example.java

# Explicit form for all categories:
javac -Xlint:all Example.java
~~~

**These are alternative ways to enable checks**; do not run all three on the same file thinking they perform three independent analyses. In CI, choose **one** centrally managed configuration.

### Warning or error?

- With `-Xlint:dangling-doc-comments`: the compiler can **emit warnings** yet still produce `.class` files if the source is valid and has no other errors.
- Adding **`-Werror`**: any warning emitted by the compiler during compilation can cause **compilation to fail**.
- `-Werror` **does not mean** only the dangling category is treated as an error; if other categories are enabled, those warnings can also cause failure.

~~~shell
javac -Xlint:dangling-doc-comments -Werror Example.java
~~~

**Version point:** `-Xlint:dangling-doc-comments` is new in JDK 23. A JDK 21 compiler cannot be expected to recognize this category. Do not try to work around it with `--enable-preview`; this is a **tooling** change, not a preview language feature.

## 4. Core rule: comments must precede the start of the declaration

Standard Javadoc documentation specifies that a valid documentation comment must appear **immediately before the start of the declaration**—that is, **before any annotation, modifier, keyword, or name** belonging to that declaration.

~~~mermaid
flowchart TD
    A["Java source"] --> B["Compiler receives documentation comment"]
    B --> C{"Comment precedes start of declaration?"}
    C -->|"Yes"| D{"Multiple documentation comments?"}
    D -->|"No"| E["Javadoc can use that comment"]
    D -->|"Yes"| F["Closest comment to declaration is used<br/>extra comments flagged by lint"]
    C -->|"No"| G["Dangling / misplaced comment<br/>compiler warns when Xlint enabled"]
    F --> H["Merge documentation into one comment"]
    G --> I["Move comment before annotation/modifier<br/>or convert to regular comment"]
~~~

### Valid position

~~~java
/** Data conversion API. */
@Deprecated
public class Converter {

    /** Converts text to uppercase. */
    public String upper(String value) {
        return value.toUpperCase();
    }
}
~~~

Here the class comment sits **before `@Deprecated`**. If a method has `@Override` or `@Deprecated` annotations, its documentation comment should likewise precede **the first annotation**, not sit between modifiers and the return type.

### Invalid position

~~~java
@Deprecated
/** This comment appears after the class annotation. */
public class Converter {
}
~~~

`@Deprecated` is **the start** of the declaration. A documentation comment appearing after it is considered misplaced. **Do not move annotations arbitrarily for style**; place Javadoc before all annotations/modifiers of the same declaration.

## 5. Scenario A: class comment placed before package/import

Suppose an author wants to describe `InvoiceService` but puts the comment at the **top of the file**, followed by `package` and `import` declarations.

### Wrong: comment stands far from the declaration

File `InvoiceService.java`:

~~~java
/** Manages invoices for the application. */
package example.docs;

import java.math.BigDecimal;

public class InvoiceService {

    public BigDecimal zero() {
        return BigDecimal.ZERO;
    }
}
~~~

This is a case explicitly listed by Oracle among scenarios the lint can detect: **a comment intended for a top-level class placed before the package/import declaration**.

**Do not misunderstand this to mean every comment before `package` is wrong.** Documentation comments **for the package itself** have a designated home; modern Java places them in `package-info.java` (below). What is wrong in the example is **intending to document the class** while positioning it before another declaration.

### Correct: move the comment right before the class

~~~java
package example.docs;

import java.math.BigDecimal;

/// Manages invoice-related operations.
public class InvoiceService {

    /// Returns zero for illustration.
    public BigDecimal zero() {
        return BigDecimal.ZERO;
    }
}
~~~

`///` is standard Markdown Javadoc from Java 23. Placing it before `public class` follows the exact same rule as traditional Javadoc.

### If the documentation actually describes the package

Create **`package-info.java`** (distinct from `InvoiceService.java`):

~~~java
/// Invoice processing APIs.
///
/// Package provides shared components for invoice models.
package example.docs;
~~~

**`package-info.java` is the recommended mechanism** for supplying package documentation. Do not use a Javadoc comment at the top of `InvoiceService.java` as an ambiguous substitute for package-level documentation.

### Note on file header comments

If you only want a license/header not attached to a Java declaration, use a **regular comment**:

~~~java
/*
 * Copyright (c) Example Organization.
 * License: SPDX-License-Identifier: Apache-2.0
 */
package example.docs;
~~~

This is not Javadoc. It is not a documentation comment and will not be flagged as dangling simply for appearing before `package`.

## 6. Scenario B: comment placed after an annotation or modifier

### Wrong: after an annotation

~~~java
package example.docs;

@Deprecated
/** Class documentation placed after annotation. */
public class LegacyAdapter {
}
~~~

Place the comment **before `@Deprecated`**:

~~~java
package example.docs;

/// Adapter for compatibility with remaining legacy APIs.
///
/// @deprecated Use the new API per product contract.
@Deprecated
public class LegacyAdapter {
}
~~~

Here `@Deprecated` and `@deprecated` have **different roles**:

- `@Deprecated`: Java annotation marking the API deprecated.
- `@deprecated`: Javadoc block tag describing the replacement/reason.

Placement linting does not replace deprecation-content checks; warning categories `deprecation` or `dep-ann` and DocLint have their own purposes.

### Wrong: between method modifiers

~~~java
package example.docs;

public final class PriceRules {

    public /** Comment placed after public modifier. */
    static int twice(int x) {
        return x * 2;
    }
}
~~~

### Correct

~~~java
package example.docs;

public final class PriceRules {

    /// Returns the doubled value.
    ///
    /// @param x input value
    /// @return twice x
    public static int twice(int x) {
        return x * 2;
    }
}
~~~

**General principle:** Place the doc comment before the **first token** of the declaration, whether that token is an annotation, `public`, `static`, `final`, or a type name.

### The `@Override` case

~~~java
public class Printable {
    @Override
    /** Wrong position for method documentation. */
    public String toString() {
        return "Printable";
    }
}
~~~

Fix to:

~~~java
public class Printable {
    /// Returns object name used when debugging.
    @Override
    public String toString() {
        return "Printable";
    }
}
~~~

This does not claim `@Override` always needs a comment; the example illustrates **doc comment ordering** when you decide to add method-specific documentation.

## 7. Scenario C: multiple documentation comments before one declaration

Javadoc selects **only one** comment—the one **closest to the declaration**. Other documentation comments may be ignored without making it into HTML.

### Wrong: two comment blocks both starting with `/**`

~~~java
/** Old API description. */
/** New API description. */
public class DuplicateDocs {
}
~~~

`javadoc` uses the comment closer to `class DuplicateDocs`; the old content is not merged automatically. With lint enabled, the compiler can warn about redundant documentation comments.

### Correct: merge into one comment

~~~java
/**
 * Shared application API.
 *
 * <p>Important notes are gathered in one place.
 */
public class DuplicateDocs {
}
~~~

Or use Markdown Javadoc:

~~~java
/// Shared application API.
///
/// - Keep all valuable descriptions.
/// - Do not split into multiple comments documenting one declaration.
public class DuplicateDocs {
}
~~~

### Review caution

Do not **immediately delete** a lint-flagged comment without reading its content. An ignored comment might contain concurrency warnings, important parameter notes, or API examples not yet copied to the closest comment. Fix at the **content level** before deleting the extra part.

## 8. Scenario D: Markdown Javadoc `///` broken by a blank line

Since **JEP 467**, documentation comments can be written as **consecutive lines beginning with `///`**. A blank line **without `///`** splits them into **two documentation comments**.

### Wrong

~~~java
package example.docs;

public class MarkdownBreak {

    /// Overview description of the method.

    /// @return default value
    public int value() {
        return 1;
    }
}
~~~

The blank line between the two `///` blocks has no `///` marker. Per the JavaDoc Documentation Comment Specification, the first part can become **dangling**, while the part adjacent to the declaration is picked up as the method's documentation.

### Correct: blank lines also begin with `///`

~~~java
package example.docs;

public class MarkdownBreak {

    /// Overview description of the method.
    ///
    /// @return default value
    public int value() {
        return 1;
    }
}
~~~

When writing Markdown Javadoc, remember:

1. Every line of the same comment starts with `///`.
2. To create a blank line inside the content, write a line containing only `///`.
3. A real blank line without `///` **terminates the preceding comment**.
4. Subsequent `///` comments after a gap are interpreted as a separate comment.
5. Another comment—even a non-`///` comment—inserted in between also terminates the `///` sequence.

**This rule remains true in JDK 27**, making it crucial for high-quality documentation written post-Java 23.

### Traditional and Markdown comments can coexist

A single Java file can use both `/** ... */` and `///` for **different declarations**. However, do not place two documentation comments back-to-back for the **same** declaration; tools pick the closest comment and lint can warn on the extra comment.

## 9. Scenario E: decorative banners mistaken for Javadoc

Some projects add decorative banners using multi-asterisk comments:

~~~java
/***********************************************
 * DATA PROCESSING SECTION
 ***********************************************/
public class DataProcessor {
}
~~~

Many assume this is just a `/* ... */` comment, yet it **starts with `/**`**, so tools recognize it as a **documentation comment**. If the banner is unattached to a declaration or followed by a real documentation comment, it can trigger a **false positive** when lint is enabled.

### Fix if the banner is not API documentation

~~~java
/*
 * =============================================
 * DATA PROCESSING SECTION
 * =============================================
 */
public class DataProcessor {
}
~~~

Or:

~~~java
// ---------------------------------------------
// DATA PROCESSING SECTION
// ---------------------------------------------
public class DataProcessor {
}
~~~

**This is recommended directly in the Oracle release notes:** If a decorative comment accidentally begins with `/**`, switch it to a regular comment—for example, replace the second asterisk or drop one asterisk.

If the content is **actual API documentation**, instead of switching to a regular comment, write it as a valid documentation comment right before the declaration without adding extra documentation comments.

### Do not silence false positives by disabling all lint immediately

Turning off `-Xlint` to dodge a few banners disables detection of genuinely misplaced comments too. Prefer **fixing the source comment syntax**, as it is straightforward and improves documentation quality.

## 10. Combining -Xlint, -Xlint:all, and -Werror intentionally

| Configuration | Meaning | When to use |
|---|---|---|
| `-Xlint:dangling-doc-comments` | Enables only the misplaced doc-comment category | Targeted checks in lessons, gradual adoption in large codebases |
| `-Xlint` | Enables the recommended warning categories | Broader code checks |
| `-Xlint:all` | Enables all lint categories | Projects wanting a comprehensive quality gate |
| `-Xlint:all,-dangling-doc-comments` | All except the dangling category | Only as a **temporary** exception when generated sources cannot yet be fixed |
| `-Xlint:dangling-doc-comments -Werror` | Turns compilation warnings into errors | CI with a clean baseline |
| `-Xlint:all -Werror` | Fails compilation on any warning | Codebases actively managing all categories |

### Correct command example

~~~shell
javac --release 23 -encoding UTF-8 \
  -Xlint:dangling-doc-comments \
  -d build/classes \
  src/main/java/example/docs/GoodDocs.java
~~~

In Bash/Linux/macOS, trailing `\` is shell line-continuation syntax. In PowerShell, use a **single line**:

~~~powershell
javac --release 23 -encoding UTF-8 -Xlint:dangling-doc-comments -d build/classes src/main/java/example/docs/GoodDocs.java
~~~

`--release 23` constrains the language/API/classfile target; **it is not what enables lint**. The linter comes from the JDK 23+ compiler and can still run when compiling for another target supported by the compiler. If the target is Java 25 LTS, use `--release 25` according to real needs.

### Negative test with Werror

~~~shell
javac --release 23 -Xlint:dangling-doc-comments \
  -Werror -d build/classes \
  src/test-fixtures/BadDocs.java
~~~

Paths are **examples for files learners create in their own repo**. In the lesson, `BadDocs.java` intentionally contains misplaced Javadoc; the expected outcome is **the compiler returning a non-zero exit code** when warnings occur and `-Werror` is set. Do not hard-code full English diagnostic wording since phrasing can vary across builds/JDKs.

## 11. Side-by-side practice: bad file, good file, and properly attached comments

Use **two independent files** in a dedicated practice directory.

### 11.1. BadDocs.java — intentionally flawed source

~~~java
/** Note intending to describe the class, but before package. */
package example.docs;

/** Extra doc block that will be ignored. */
/** Block right before the class is the one used. */
@Deprecated
public class BadDocs {

    public /** Wrong: comment after modifier. */
    int number() {
        return 42;
    }

    /// Method description split by a blank line.

    /// @return default string
    public String text() {
        return "demo";
    }
}
~~~

Issues to find:

1. File-top comment is misplaced relative to its intent to **describe the class**.
2. Two Javadoc blocks sit back-to-back before `@Deprecated`; the first may be ignored.
3. Javadoc for `number` appears **after `public`**, not before the declaration.
4. The Markdown Javadoc sequence for `text` is split by a blank line lacking `///`.

**This source intentionally triggers warnings**. Do not run `-Werror` on it in production sources; keep it in practice documentation/test-fixtures.

### 11.2. GoodDocs.java — corrected source

~~~java
package example.docs;

/// Example of properly positioned API documentation.
///
/// - Do not put class Javadoc before package.
/// - Keep one comment adjacent to the declaration.
@Deprecated
public class GoodDocs {

    /// Returns the default number.
    ///
    /// @return 42
    public int number() {
        return 42;
    }

    /// Returns a demo string.
    ///
    /// @return demo string
    public String text() {
        return "demo";
    }
}
~~~

Use a file whose **public class name matches the filename** when practicing. `GoodDocs` eliminates all intentional placement errors from `BadDocs`.

### 11.3. Comparison commands

~~~shell
# Use a separate directory; do not mix flawed source into production builds.
javac -Xlint:dangling-doc-comments -d build/classes BadDocs.java
javac -Xlint:dangling-doc-comments -Werror -d build/classes BadDocs.java

# After fixing comments:
javac -Xlint:dangling-doc-comments -Werror -d build/classes GoodDocs.java
~~~

**Path note:** commands in this section assume both files are placed **directly in the working directory**. If using a `src/test-fixtures` or `src/main/java` tree as before, adjust paths consistently. Package `example.docs` does not forbid running `javac -d` from any folder, though organizing source by package is best in real projects.

**Do not assert a fixed warning count.** Compilers may emit diagnostics with different line numbers and ordering across versions; verify each error type occurs and ensure the fixed file emits zero warnings in this category.

## 12. Run results and reading diagnostics

The command:

~~~shell
javac -Xlint:dangling-doc-comments BadDocs.java
~~~

may produce warnings formatted similarly to:

~~~text
BadDocs.java:<line>: warning: [dangling-doc-comments] ...
~~~

**This is an illustrative output pattern, not a literal transcript from an actual run.** Line numbers and phrasing depend on the compiler. Look for:

- **File and source location** of comments not attached properly.
- **Category `dangling-doc-comments`** if the compiler prints warning codes.
- Whether additional warnings appear if you enable `-Xlint:all`.
- **Exit code**: plain warnings usually do not block compilation; `-Werror` causes the compiler to fail.

### Remediation workflow

~~~mermaid
flowchart TD
    A["javac -Xlint:dangling-doc-comments"] --> B{"Any warnings?"}
    B -->|"No"| C["Proceed to DocLint/Javadoc output"]
    B -->|"Yes"| D["Open file and inspect actual declaration"]
    D --> E{"Is comment API documentation?"}
    E -->|"Yes"| F["Move before first token<br/>or merge into one comment"]
    E -->|"No"| G["Change /** to /* or //"]
    F --> H["Re-compile with -Werror"]
    G --> H
    H --> I{"Warnings remain?"}
    I -->|"Yes"| D
    I -->|"No"| J["Review HTML + API docs"]
~~~

**Do not rely on `javadoc` as the sole check** for these problems. Javadoc can skip misplaced comments and emit docs with missing descriptions without highlighting the root cause as clearly as `javac` with its dedicated lint category.

## 13. How does -Xlint:dangling-doc-comments differ from -Xdoclint?

These are **complementary**, not interchangeable mechanisms.

| Issue | `-Xlint:dangling-doc-comments` | `-Xdoclint` / Javadoc DocLint |
|---|---|---|
| Comment placed after modifier/annotation | **Primary target** | May not even see the ignored comment |
| Two doc comments before one declaration | **Primary target** | Usually analyzes only the comment accepted by Javadoc |
| `///` sequence cut by a blank line | **Primary target** | May inspect only the part closest to declaration |
| `@param` tag with wrong parameter name | Not checked | **`reference`/`syntax` group** |
| `{@link}` to non-existent type | Not checked | **`reference` group** |
| Malformed HTML markup | Not checked | **`html`/`syntax` group** |
| Missing public API description | Not checked | **`missing` group** depending on config/visibility |
| HTML docs accessibility | Not checked | **`accessibility` group** |

The DocLint groups described by Oracle are: **`accessibility`, `html`, `missing`, `reference`, `syntax`**. In `javac`, `-Xdoclint` is **disabled by default**, whereas `javadoc` checks DocLint when generating documentation for the selected scope.

### Two-layer check example

~~~shell
# Layer 1: comments placed in valid positions.
javac --release 23 -Xlint:dangling-doc-comments \
  -d build/classes src/main/java/example/docs/GoodDocs.java

# Layer 2: check Javadoc content and generate docs.
javadoc -encoding UTF-8 -Xdoclint:all \
  -d build/docs src/main/java/example/docs/GoodDocs.java
~~~

With JDK and sources having public APIs, Javadoc may also warn about **missing documentation** on undocumented elements; triage genuinely rather than disabling DocLint entirely.

### Example showing valid placement can still have content errors

~~~java
/// Adds two integers.
///
/// @param first first value
/// @return sum
public static int add(int a, int b) {
    return a + b;
}
~~~

This is a **method fragment** inside a class. The comment sits before the method so there is no placement error, yet `@param first` **does not exist** in the signature while `a` and `b` are undocumented. `-Xdoclint:all` is the right tool to catch that.

**Conclusion:** From source authoring to API docs publication, combine **placement lint + content DocLint + HTML review**.

## 14. @SuppressWarnings and when NOT to use it

Oracle documentation confirms you can suppress the warning category locally using:

~~~java
@SuppressWarnings("dangling-doc-comments")
~~~

Place the annotation on **a declaration enclosing the warning location** when scope and compiler support apply.

Example illustrating a class with legacy generator-created docs that cannot be fixed immediately:

~~~java
@SuppressWarnings("dangling-doc-comments")
public final class GeneratedWrapper {
    // Warnings may reside on members belonging to this class.
}
~~~

**Note:** this snippet only shows the syntax; it **does not itself generate a warning to suppress**. To verify a suppression takes effect on a specific warning, check compiler warnings **before and after**. File-top warnings **before `package`** typically do not sit under an enclosing declaration, so annotating an arbitrary class may **not** suppress them.

### Remediation priority order

1. **Fix directly** by adjusting comment placement or merging redundant comments.
2. Convert decorative banners to regular `/* ... */` or `//` comments if not Javadoc.
3. If warnings come from **generated code**, fix the generator/template at the source.
4. If the generator truly cannot be controlled, consider **isolating generated sources under a dedicated quality gate** or using tightly scoped, time-bound suppression.
5. Only as an exception, temporarily disable the category in build config; **record the reason and remediation plan**.

**Do not apply `@SuppressWarnings("dangling-doc-comments")` across an entire module as a default policy.** Doing so hides new documentation bugs in unrelated code.

## 15. Generated sources and false positives under -Werror

Systems often generate source via annotation processors, code generators, schema tools, or frameworks. Generated source may still include:

~~~java
/**
 * ==================================================
 * DO NOT EDIT — GENERATED SOURCE
 * ==================================================
 */
package generated.example;

public final class GeneratedConfig {
}
~~~

If a file-top comment is meant as a **reader-facing header note** yet begins with `/**`, the compiler may treat it as a documentation comment not attached to the intended declaration. Under `-Xlint:all -Werror`, a single warning like that can fail the build.

**That is not a reason to abandon the linter**. Identify who owns the generated source and fix the template.

### Approaches ranked by preference

| Approach | Advantage | Risk / note |
|---|---|---|
| Fix generator to use `/* ... */` for file headers | **Best**: fixes root cause, warnings disappear | May require upgrading the generator |
| Move real documentation before the class | Useful, semantically accurate Javadoc | Do not arbitrarily turn license headers into class docs |
| Compile generated source separately with narrowed lint policy | Preserves quality gate for team-owned source | Requires clear build config; avoid turning off too much |
| Temporarily use `-Xlint:all,-dangling-doc-comments` | Unblocks build | **Loses warnings** for this category across the entire compilation |
| Turn off `-Werror` project-wide | New warnings do not fail build | Easy to miss regressions and erode quality |

**Do not edit generated files directly**: the generator will overwrite them on the next build. If a plugin/framework lacks a fix, file an issue and track time-bound tech debt.

### Why can new warnings "suddenly" turn CI red on a JDK upgrade?

Unchanged source may build fine on JDK 21/22, yet when switching to a **JDK 23+** compiler, the new category becomes active under `-Xlint:all`. With `-Werror`, warnings become build errors. This is a change in **source diagnostics**, not a runtime bug or Java bytecode semantic change.

## 16. Maven and Gradle configuration

### 16.1. Maven — managing release and compiler warnings

Reference configuration in `pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
</properties>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.14.1</version>
      <configuration>
        <compilerArgs>
          <arg>-Xlint:dangling-doc-comments</arg>
          <arg>-Werror</arg>
        </compilerArgs>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

This is a **fragment** to place inside a valid POM, not a complete POM. The Maven Compiler Plugin version here is a **published example** and must be verified against versions approved by your organization before use; the selected `javac` compiler must be **JDK 23+**.

**Important:** `maven.compiler.release=23` does not automatically upgrade the JDK running Maven. If Maven/Toolchains selects JDK 21 `javac`, `-Xlint:dangling-doc-comments` is unsupported. Align the compiler toolchain with CI.

When `-Werror` fails on generated sources, fix the generator or intentionally separate source sets/profiles rather than silencing warnings for all code.

### 16.2. Gradle Kotlin DSL

An illustrative `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
    options.encoding = "UTF-8"
    options.compilerArgs.add("-Xlint:dangling-doc-comments")
    options.compilerArgs.add("-Werror")
}
~~~

This selects the **JDK 25 compiler** while targeting **Java 23** APIs/classfiles. `options.release` and the **compiler JDK** are two separate decisions; the linter must exist in the actual compiler.

The configuration above applies to **every JavaCompile task**, including test sources; do so only once the codebase is warning-free. To roll out module by module, scope to specific tasks/source sets and assign an owner.

### Do not lock target to Java 23 just to use the linter

If an application's minimum runtime is Java 25 LTS, set `options.release=25` or `maven.compiler.release=25`. `-Xlint:dangling-doc-comments` still works; it does not require a Java 23 class-file target. **JDK 23 is when the linter was introduced, not a required compilation target.**

## 17. Bash/PowerShell: smoke test for comment placement

### Bash/Linux/macOS

~~~bash
#!/usr/bin/env bash
set -euo pipefail

java --version
javac --version
mkdir -p build/classes

# Good file must compile cleanly under the quality gate:
javac --release 23 \
  -Xlint:dangling-doc-comments -Werror \
  -d build/classes GoodDocs.java

# Bad file must emit warnings; -Werror forces nonzero exit:
if javac --release 23 \
    -Xlint:dangling-doc-comments -Werror \
    -d build/classes BadDocs.java; then
    echo "ERROR: expected documentation placement warning"
    exit 1
else
    echo "PASS: misplaced comments detected"
fi
~~~

**Assumed paths:** `GoodDocs.java` and `BadDocs.java` sit in the working directory where the script runs (even though the package is `example.docs`); files are compiled in two separate invocations so negative-test warnings do not affect the positive test.

### Windows PowerShell

~~~powershell
java --version
javac --version
New-Item -ItemType Directory -Force -Path "build/classes" | Out-Null

javac --release 23 -Xlint:dangling-doc-comments -Werror -d build/classes GoodDocs.java
if ($LASTEXITCODE -ne 0) {
    throw "GoodDocs failed quality gate"
}

javac --release 23 -Xlint:dangling-doc-comments -Werror -d build/classes BadDocs.java
if ($LASTEXITCODE -eq 0) {
    throw "Expected BadDocs compilation to fail"
}

Write-Output "PASS: dangling docs detected"
~~~

**Note:** the negative test only checks that the compiler **returns nonzero**. To avoid false passes from an unrelated syntax error, also verify **stderr contains the `dangling-doc-comments` category or equivalent message**. Do not pin exact English diagnostic wording across all JDKs/vendors.

### Remember to check the compiler version

~~~shell
javac --version
javac --help
~~~

If using a JDK 21 compiler, `--release 23` is already invalid and the lint category does not exist yet; a negative test relying solely on exit code could easily give a false result. Verify the toolchain **before** running positive/negative tests.

## 18. Boundary scenario testing

| Test case | Input | What to verify |
|---|---|---|
| Valid comment before class | `/** doc */ public class` | No dangling placement warning |
| Valid comment before annotation | `/** doc */ @Deprecated class` | No placement warning |
| Comment after annotation | `@Deprecated /** doc */ class` | Placement warning when lint enabled |
| Comment after modifier | `public /** doc */ static method` | Placement warning |
| Two Javadocs on one declaration | `/** one */ /** two */ class` | Extra comment warned; Javadoc uses closest |
| Class doc before package/import | Header `/** ... */` then package/import | Warning when not attached to intended declaration |
| Package docs in package-info.java | `/// ...` right before `package` | Valid package documentation contract |
| Two `///` groups split by blank line | `/// A`, blank, `/// B` | First group can become dangling |
| Blank line inside `///` marked `///` | `/// A`, `///`, `/// B` | One valid Markdown comment |
| Decorative banner using `/***` | Comment separating sections | May be treated as Javadoc by linter |
| Decorative banner using `/*` | Regular comment | Not treated as Javadoc |
| Right position yet wrong `@param` | Signature mismatch | Placement lint silent; DocLint can report |
| CI using `-Werror` | Source with lint warning | Compilation aborted |
| JDK 21 compiler | Lint category not yet added | Do not treat test as valid; must use JDK 23+ |

**Do not claim every hypothetical source line always produces exactly one warning.** Java compilers can emit multiple diagnostics, and warning counts/orders vary by context. Verify each case's purpose and confirm the fix **eliminates warnings in the right category**.

## 19. Standardizing code review workflow

### Pre-merge checklist

- [ ] Class/method/field Javadoc stands **before all annotations/modifiers**.
- [ ] No redundant documentation comments for the same declaration.
- [ ] `///` lines are contiguous; blank lines inside comments have the `///` prefix.
- [ ] Licenses/banners use regular comments if not serving as API documentation.
- [ ] Package docs live in `package-info.java`; class docs are not pushed to the top of the file.
- [ ] JDK 23+ compiler enables `-Xlint:dangling-doc-comments` or `-Xlint:all`.
- [ ] New warnings are fixed at source, not suppressed wholesale.
- [ ] CI enforces `-Werror` rolled out after a clean baseline.
- [ ] If `@SuppressWarnings` is used, reason, scope, and deadline are explicit.
- [ ] Generated sources/templates are controlled rather than editing generated files.
- [ ] `javadoc`/DocLint runs alongside to check content, links, and tags.
- [ ] HTML/API docs of critical APIs are inspected, especially when using `///` Markdown.

### Rollout strategy for large codebases

1. Measure **existing warning counts** with `-Xlint:dangling-doc-comments` without `-Werror`.
2. Group by module, team-owned source, and generated source.
3. Fix easy cases: convert `/**` banners → `/*`, move docs before annotations, merge comments.
4. Inspect HTML docs after fixes to ensure no useful details were accidentally lost.
5. Separate generator warnings and upgrade/fix generators on a plan.
6. For clean modules, enable `-Werror` or an equivalent quality gate.
7. Monitor new warnings and periodically audit temporary suppressions.

## 20. Distinguishing from other Java 23 changes

The **JAVA_VERSION_JAVA23** module examines improvements still applicable to modern Java and distinguishes stable vs preview features.

| Capability | Status in JDK 23 | Status on current JDK |
|---|---|---|
| **`-Xlint:dangling-doc-comments`** | **New tooling enhancement** | Continues to be supported in JDK 27 `javac` |
| **Markdown Javadoc `///`** | **Standard, JEP 467** | Continues across JDK 25–27 |
| **`javadoc` + DocLint** | Stable tooling | Continues, checking content |
| **`javac --release`** | Stable tooling | Continues, selecting API/classfile target per minimum runtime |
| **Stream Gatherers** | Second preview (JEP 473) | Final since Java 24 (JEP 485), **unrelated to lint** |
| **Other Java 23 preview features** | Requires enabling preview on JDK 23 | Must check JEP on newer JDK; do not keep old preview binaries |

**Do not add `--enable-preview` for `-Xlint:dangling-doc-comments` or Javadoc Markdown**. Both have been official JDK 23 features. When writing new code, prefer a toolchain with security updates and finalized APIs rather than experimental features that changed or were dropped just to reproduce historical tutorials.

## 21. Practical troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `invalid flag: -Xlint:dangling-doc-comments` | `javac` too old, pre-JDK 23 | Upgrade compiler/toolchain to JDK 23+ |
| `release version 23 not supported` | Older compiler does not support target 23 | Check `javac --version`/`--help`, select supported target |
| Compiles cleanly yet Javadoc misses description | Misplaced comment or shadowed by another comment | Enable `-Xlint:dangling-doc-comments`, inspect comment order |
| Warning at file start before `package` | `/**` header parsed as misplaced class/package Javadoc | Convert to `/*` or use `package-info.java` for package docs |
| Warning at `@Override`/`@Deprecated` | Javadoc stands after annotation | Move Javadoc before annotation |
| Warning at method signature | Javadoc placed after modifier | Move before `public`, `static`, ... |
| Warning on initial `///` line | Markdown Javadoc sequence broken by blank line | Use `///` for blank lines inside the comment |
| Warning on `/****` banner | Banner begins with `/**` | Change to regular comment |
| `-Werror` fails CI after JDK upgrade | JDK 23+ added new lint category, warnings now errors | Fix source/generators, roll out per module |
| Suppression has no effect | Annotation does not enclose warning location, or wrong scope | Move comment to valid spot; re-verify compiler warnings |
| `-Xdoclint:all` fails even though placement lint is clean | Broken tags/HTML/references | Fix Javadoc content per DocLint |
| Placement lint warns yet Javadoc still builds HTML | Javadoc ignores extra comment and uses closest one | Read warnings and fix so docs are not lost |
| Builds in IDE, fails in CI | Different JDK compiler/lint flags | Pin toolchain, print `javac --version` |
| Generated source fails and file cannot be edited | Generator outputs `/**` header | Fix template/plugin, do not edit generated output |
| `-Xlint:all,-dangling-doc-comments` makes warnings vanish | Category was disabled | Re-enable once source/generator is fixed |
| `@SuppressWarnings("dangling-doc-comments")` still yields other warnings | Suppression applies only to matching category | Read other diagnostics and fix per target |
| Compiler emits no warnings yet docs are wrong | Linter checks placement only, not semantics | Run Javadoc DocLint and inspect HTML |

## 22. Practical exercises

1. **Classification:** Write down the differences between `/** ... */`, `///`, `/* ... */`, and `//`.
2. **Annotation:** Write a class with Javadoc after `@Deprecated`, run lint, then move the comment before the annotation.
3. **Modifier:** Write a method with Javadoc after `public`; fix it to precede `public`.
4. **Duplicate:** Place two Javadoc blocks before a class and observe which one `javadoc` uses.
5. **Package:** Misplace class Javadoc before `package`, then create `package-info.java` for package docs and move class docs to the right spot.
6. **Markdown split:** Write two `///` groups separated by a blank line, then fix with a `///` line.
7. **Banner:** Change a decorative `/**** ... */` to `/* ... */`; explain why the warning disappears.
8. **Warning vs error:** Compile `BadDocs.java` with and without `-Werror`; compare exit statuses.
9. **Lint all:** Compare `-Xlint:dangling-doc-comments` with `-Xlint:all` on the same source and note different warning categories.
10. **DocLint:** Write a method Javadoc with a wrong `@param`; prove placement lint does not replace `-Xdoclint:all`.
11. **Generated source:** Simulate a generator emitting a `/**` header before `package`; design the template fix.
12. **Suppression:** For a member warning inside a class, test `@SuppressWarnings("dangling-doc-comments")` on an enclosing declaration; compare results and explain scope limits.
13. **Bash:** Write a quality gate compiling positive and negative tests; check warning categories rather than exit codes alone.
14. **PowerShell:** Write an equivalent quality gate using `$LASTEXITCODE`; verify toolchain versions beforehand.
15. **Javadoc Markdown:** Place `///` before a method with `@Override`, then generate HTML with JDK 23+ `javadoc`.
16. **Maven:** Add the lint flag to Maven Compiler Plugin; ensure the actual compiler is JDK 23+ and release matches minimum runtime.
17. **Gradle:** Configure `options.compilerArgs`, `options.release`, and toolchain independently; explain the distinction.
18. **CI rollout:** Outline a baseline warnings → fix → `-Werror` rollout plan for a multi-module codebase.
19. **Quality review:** Create a checklist verifying API docs placement, content, links, and scope.
20. **Current JDK:** Run the linter on JDK 23 and a newer JDK; note any diagnostic differences while keeping the same placement contract.
21. **Security:** Explain why secrets/tokens or sensitive implementation details must not be placed in Javadoc that may be published publicly.

**Completion criteria:** You recognize misplaced comments, run `javac -Xlint:dangling-doc-comments` to see warnings, move comments before declarations, know how to apply `-Werror` in CI, distinguish `-Xdoclint`, and understand contiguous `///` rules from Java 23. No step requires preview.

## 23. Authoritative and still-valid references

1. Oracle, [JDK 23 Consolidated Release Notes — JDK-8303689](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) — formally adds `-Xlint:dangling-doc-comments`, the three placement fault types, decorative comment false positives, and suppression.
2. Oracle, [`javac` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `-Xlint` categories, `-Werror`, and `-Xdoclint`.
3. Oracle, [`javac` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — confirms the category remains supported on current JDKs.
4. Oracle, [`javadoc` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — comment-to-declaration attachment rules, closest comment rule, and placement lint.
5. Oracle, [JavaDoc Documentation Comment Specification — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — valid positions for traditional and Markdown docs, package docs, multiple comments.
6. Oracle, [Markdown in Documentation Comments — JDK 23](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html) — `///`, consecutive lines, blank lines, and dangling cases.
7. OpenJDK, [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — standard feature since Java 23.
8. Oracle, [`javadoc` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — DocLint, groups, and API docs.
9. Oracle, [`jdk.compiler` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/jdk.compiler/module-summary.html) — `@SuppressWarnings("dangling-doc-comments")`.
10. Oracle, [Markdown in Documentation Comments — JDK 24](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — Javadoc Markdown remains supported.
11. OpenJDK, [JEP 247: Compile for Older Platform Versions](https://openjdk.org/jeps/247) — using `--release` to lock language/API/classfile target.
12. Apache Maven, [Maven Compiler Plugin — Documentation](https://maven.apache.org/plugins/maven-compiler-plugin/) — configuring javac and `compilerArgs`.
13. Gradle, [Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — selecting compiler JDK independently of `options.release`.

> **Remember:** `-Xlint:dangling-doc-comments` is a **`javac` option added in JDK 23**, still present in JDK 27. It catches **misplaced, redundant, or detached documentation comments**. Place Javadoc **before annotations/modifiers**, keep `///` lines **contiguous**, put package docs in `package-info.java`, and use `/* ... */` comments for non-documentation banners. Combine **placement lint + content DocLint + HTML review**; enable `-Werror` once the baseline is clean. **No preview needed.**

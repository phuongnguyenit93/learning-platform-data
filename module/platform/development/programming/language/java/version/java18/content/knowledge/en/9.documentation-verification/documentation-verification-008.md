# Using `doclint`, Warning Levels, and `javadoc` Exit Codes to Catch Documentation Errors

## 1. Why Automate Documentation Checking?

A Java project may compile and run properly while its API documentation still contains errors: `{@link}` references pointing to non-existent types, `@param` names that do not match method signatures, malformed HTML tags, or descriptions inaccessible to users of assistive technologies. If you only open HTML pages manually, small issues easily slip through when APIs evolve.

**DocLint** is a built-in checker in `javadoc` and `javac` that catches common mistakes in documentation comments. In Javadoc, DocLint is enabled by default for comments belonging to generated documentation. You can explicitly configure check groups via `-Xdoclint` and use `-Werror` to promote warnings to build errors.

DocLint existed prior to Java 18 and remains supported in modern JDKs. This lesson focuses on current practices for verifying API documentation, including documentation using Java 18 `{@snippet}` external snippets.

DocLint catches errors in **comment sources** and pinpoints lines near the issue. It does not auto-fix comments, does not compile or execute code inside snippets, and is not a full validator for all generated HTML. Consequently, a sound workflow combines DocLint checks, process exit codes, and output HTML inspection.

### Learning Objectives

After this lesson, you will be able to:

1. Explain what DocLint checks and what falls outside its scope.
2. Identify the five check groups: `accessibility`, `html`, `missing`, `reference`, and `syntax`.
3. Select `-Xdoclint:all`, specific check groups, or exclude `missing`.
4. Distinguish warnings from errors and use `-Werror` to enforce CI policies.
5. Check `javadoc` exit codes in POSIX shells and PowerShell.
6. Avoid accidentally masking errors by disabling DocLint or suppressing too broadly.

## 2. What Does DocLint Check?

DocLint parses documentation comments in sources that Javadoc includes in output. It categorizes issues so checks can be toggled as needed:

| Group | Check scope | Examples |
| --- | --- | --- |
| `accessibility` | HTML content accessibility issues. | Images missing `alt`; tables missing appropriate captions. |
| `html` | Common HTML structural errors. | Block elements nested inside inline elements; unclosed required tags. |
| `missing` | Missing comments or documentation tags. | Missing Javadoc on declarations; missing `@param` or `@return`. |
| `reference` | References to Java elements inside Javadoc tags. | Unresolvable `{@link}`; non-existent `@param` name; `@throws` naming wrong exception type. |
| `syntax` | Low-level documentation comment syntax. | Unescaped `<`, `>`, or `&`; invalid Javadoc tags. |

DocLint reports errors or warnings depending on severity. A reference to a non-existent Java type is usually severe because it produces wrong documentation, whereas a missing comment may be treated as a quality issue. HTML or accessibility mistakes are reported as errors when the checker anticipates output validators would reject them.

### DocLint Does Not Replace Other Checks

- It does not verify that prose explanations are accurate in business logic.
- It does not execute Java examples or compile code inside `{@snippet}`.
- It does not guarantee external URLs remain reachable.
- It does not validate all HTML produced by the Standard Doclet, custom taglets, or extra build assets.
- It does not replace API behavior tests, contract tests, or HTML/accessibility validators run on generated pages.

DocLint is designed to surface common mistakes directly at the source, where diagnostics can point to exact files, lines, and columns.

## 3. Defaults and Selecting Check Groups

### 3.1. Javadoc Enables DocLint by Default

In `javadoc`, `-Xdoclint` is enabled by default. The following command already runs recommended checks:

```bash
javadoc -d build/docs src/main/java/com/example/docs/GreetingApi.java
```

Writing `-Xdoclint:all` explicitly in CI commands is still valuable: it documents the intent to enable all groups so readers do not need to infer defaults.

Which comments get checked depends on which declarations Javadoc includes in output. By default Javadoc documents public and protected APIs; if you pass `-private`, `-package`, or other visibility flags, the set of documented and checked declarations changes accordingly.

**Do not confuse with `javac`:** DocLint is not enabled by default in `javac`. To check comments during compilation, you must pass `-Xdoclint...` to `javac` itself. This lesson focuses on documentation generation with `javadoc`.

### 3.2. Enabling All Groups

```bash
javadoc -Xdoclint:all -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

`all` covers `accessibility`, `html`, `missing`, `reference`, and `syntax`.

### 3.3. Enabling Only Specific Groups

For example, checking only HTML, references, and syntax:

```bash
javadoc -Xdoclint:html,reference,syntax -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

You can pass multiple separate options or list multiple groups in a single option. In CI configurations, listing them in a single option is usually cleaner and less repetitive.

### 3.4. Enabling All Groups While Excluding Missing Docs

While migrating a legacy codebase toward full documentation coverage, you can temporarily exclude `missing`:

```bash
javadoc -Xdoclint:all,-missing -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

HTML, accessibility, reference, and syntax checks remain active. This helps teams fix critical content errors first, then add missing comments and tags and re-enable `missing`.

### 3.5. Disabling DocLint Entirely

```bash
javadoc -Xdoclint:none -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

`-Xdoclint:none` disables all DocLint groups. While it is a real configuration option, it should not be used as a default workaround when builds fail. Disabling checks only hides the signal; the mistakes in comments remain and get published.

## 4. Understanding Warnings and Errors

DocLint classifies diagnostics by impact. Typical rules:

| Issue | Typical severity | Why |
| --- | --- | --- |
| Missing comment or tag (`missing`) | Warning | Documentation may still produce valid HTML, though incomplete. |
| Invalid Java reference (`reference`) | Error | API links or descriptions may be wrong, misleading readers. |
| Comment syntax error (`syntax`) | Error | Content may be parsed or rendered incorrectly. |
| Malformed HTML (`html`) | Usually error | Risks emitting invalid HTML. |
| Accessibility (`accessibility`) | May be error | Output may fail basic accessibility requirements. |

These are typical severities per category, not a rule that every message in a group has identical severity. Inspect the `warning:` or `error:` prefix in actual output.

A typical diagnostic looks like:

```text
GreetingApi.java:18: warning: no @param for name
    public static String greet(String name) {
                         ^
```

The message provides the file, line, and caret near the spot to fix. Multiple diagnostics may appear for a single comment; resolve root errors first and re-run to verify.

## 5. Experiment: Introducing and Fixing Documentation Comment Errors

Create `src/main/java/com/example/docs/GreetingApi.java`:

```java
package com.example.docs;

/**
 * Operations for creating greetings.
 */
public final class GreetingApi {
    private GreetingApi() {
    }

    /**
     * Creates a greeting for a person.
     *
     * @param user recipient name
     * @throws IllegalArgumentException if name is blank
     */
    public static String greet(String name) {
        if (name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name;
    }

    public static String defaultGreeting() {
        return "Hello";
    }
}
```

`greet`'s comment has a reference mistake: the signature declares parameter `name`, yet the tag reads `@param user`. `defaultGreeting` lacks a comment, so the `missing` group can warn when this declaration is included in generated docs.

Run:

```bash
javadoc -Xdoclint:all -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

Expected output includes:

- A `reference`-group diagnostic because `user` is not a parameter of the method.
- A `missing`-group warning because public method `defaultGreeting` lacks a comment; depending on the comment, missing-tag warnings may also appear.

Fix the comments to:

```java
    /**
     * Creates a greeting for a person.
     *
     * @param name recipient name
     * @return the generated greeting
     * @throws IllegalArgumentException if name is blank
     */
    public static String greet(String name) {
        if (name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name;
    }

    /**
     * Returns the default greeting.
     *
     * @return the default greeting
     */
    public static String defaultGreeting() {
        return "Hello";
    }
```

After fixing, re-run Javadoc. Zero warnings in this example shows that tags match the signatures and public methods carry the required descriptions.

### Common Syntax and HTML Mistakes

In comments, an expression like `n < 0` must not be written as raw HTML text because `<` may be parsed as an opening tag. Use `{@code n < 0}` or `&lt;` when writing directly in prose.

When writing HTML, ensure tags are nested properly and closed as required. Add meaningful `alt` descriptions for images; provide appropriate captions for data tables. These are classic checks in the `syntax`, `html`, and `accessibility` groups.

## 6. Using `-Werror` to Turn Warnings into Build Errors

By default, some DocLint issues are only warnings. Thus Javadoc can still generate docs and finish cleanly when only warnings exist. In CI, this lets missing `@param` or `@return` tags slip through even though warnings were logged.

Javadoc's `-Werror` option changes that policy: **if any warning occurs, Javadoc reports an error**. Combined with DocLint:

```bash
javadoc -Xdoclint:all -Werror \
  -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

With `-Werror`, warnings from DocLint or other warnings emitted by Javadoc fail the command. This strict policy fits CI once a team has cleared existing warnings.

If a codebase is being cleaned up incrementally, you can temporarily exclude `missing` while still treating other warnings as errors:

```bash
javadoc -Xdoclint:all,-missing -Werror \
  -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

Once comments are complete, switch back to `-Xdoclint:all -Werror`. Do not use `-Xdoclint:none` merely to make pipelines green.

**Distinguish from `javac`:** `-Werror` is also a `javac` option, yet each tool has its own set of diagnostics. `javac -Werror` applies to compilation warnings; `javadoc -Werror` applies to warnings during documentation generation. Place the option on the right command.

## 7. Intentional Suppression and Limiting Printed Messages

### 7.1. Suppressing a Specific Group

DocLint recognizes `@SuppressWarnings` with values `doclint` or `doclint:LIST`. For instance, suppressing only `missing` on a declaration with a clear justification:

```java
@SuppressWarnings("doclint:missing")
public static void generatedHook() {
    // Generated hook; documentation is provided elsewhere.
}
```

Use suppression only when missing documentation is deliberate and explained in the project. It does not substitute for writing comments on public APIs that users must understand.

Important note: matching suppression ignores both warnings **and errors** in the named group. Therefore, never broadly suppress `reference`, `syntax`, `html`, or `accessibility` merely to pass a build. A `@SuppressWarnings("doclint")` on an enclosing declaration can also suppress all groups for that declaration and everything nested inside it.

### 7.2. Limiting Printed Diagnostics

Javadoc provides advanced options `-Xmaxerrs` and `-Xmaxwarns` to cap the number of printed errors or warnings:

```bash
javadoc -Xmaxerrs 100 -Xmaxwarns 100 \
  -Xdoclint:all -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

These two options only limit **how many diagnostics are displayed**, not an allowed quota of 100 errors or warnings. They also do not promote warnings to errors; use `-Werror` for that policy. Because these are advanced `-X` options, check `javadoc -X` on your CI JDK before standardizing them.

### 7.3. Keeping Logs Readable

`-quiet` suppresses normal progress messages so logs focus on warnings and errors:

```bash
javadoc -quiet -Xdoclint:all -Werror \
  -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

`-quiet` does not disable DocLint and does not hide warnings. Do not use it as a substitute for `-Werror` or fixing diagnostics.

## 8. `javadoc` Exit Codes in CI

CI must rely on the **process exit code**, not just grepping for `BUILD SUCCESS` in logs or checking whether the HTML directory exists.

| Javadoc result | Without `-Werror` | With `-Werror` |
| --- | --- | --- |
| No warnings/errors | Succeeds, exit code `0`. | Succeeds, exit code `0`. |
| Warnings only | Usually completes, exit code may be `0`. | Warnings promoted to errors, process fails. |
| Errors present | Process fails, non-zero exit code. | Process fails, non-zero exit code. |

Do not publish documentation merely because some HTML files were created. On errors, Javadoc may already have written partial files before halting; a non-zero exit code must fail the CI step.

### 8.1. POSIX Shell

```bash
set -eu

javadoc -Xdoclint:all -Werror \
  -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java

echo "Javadoc validation passed"
```

With `set -e`, the shell stops if `javadoc` returns a non-zero exit code; the success message prints only after Javadoc passes cleanly.

### 8.2. Windows PowerShell

```powershell
javadoc -Xdoclint:all -Werror -d build\docs src\main\java\com\example\docs\GreetingApi.java
if ($LASTEXITCODE -ne 0) {
    throw "Javadoc validation failed"
}
Write-Output "Javadoc validation passed"
```

`$LASTEXITCODE` holds the exit code of the last native program. Inspect it right after `javadoc`, before invoking any other native executable that would overwrite it.

### 8.3. Integrating into a Multi-Step Pipeline

```mermaid
flowchart TD
    A["Change source or Javadoc"] --> B["javac: compile source code"]
    B --> C{"Compilation passed?"}
    C -- "No" --> X["Stop pipeline"]
    C -- "Yes" --> D["javadoc -Xdoclint:all -Werror"]
    D --> E{"Exit code = 0?"}
    E -- "No" --> F["Fix comment warnings/errors"]
    F --> D
    E -- "Yes" --> G["Verify HTML and links"]
    G --> H{"HTML passed?"}
    H -- "No" --> I["Fix output, taglets, or markup"]
    H -- "Yes" --> J["Allow packaging / publishing"]
```

Each step has its own exit code. `javac` verifies Java code; `javadoc` with DocLint verifies comments; HTML checkers then validate generated pages. Never collapse these into a blanket claim that "the documentation is valid."

## 9. DocLint and Output HTML Verification

DocLint analyzes documentation comments in source files, so it pinpoints exact places to edit. However, the final HTML also includes output from the Standard Doclet, stylesheets, taglets, and command-line options. For fuller coverage, add:

- An HTML validator to catch issues across complete generated pages.
- Accessibility checks on actual HTML, especially tables, images, and interactive widgets.
- A link checker for internal links and external documentation links.
- Visual review of representative pages in a browser.
- Separate compile/run verification for external snippets and code examples; DocLint does not replace these.

DocLint does not guarantee every issue is caught. Its goal is to surface common mistakes conveniently at the source, while output validators cover markup DocLint cannot see.

### Practice Exercises

1. Remove `@return` from `greet`. Identify the DocLint group and typical diagnostic severity.
2. Change `@param name` to `@param user`. Explain why this is a reference error.
3. Add `{@link UnknownApi}`. Identify the check group and how to fix it.
4. Run with `-Xdoclint:all,-missing`. Which errors are still caught and which group was excluded?
5. Run with `-Werror` when one warning remains. How does Javadoc's exit code affect the pipeline?
6. Place `@SuppressWarnings("doclint:missing")` on one declaration. Why should you avoid `@SuppressWarnings("doclint")` on an entire class?
7. Create an external snippet with invalid Java syntax that Javadoc still extracts. What step is needed to verify the snippet code?
8. Generate HTML with a broken link produced by a custom taglet. Why is running DocLint alone insufficient?

## 10. Recommended Workflow and References

For Java libraries with actively maintained API documentation, apply this workflow:

1. Keep DocLint enabled; explicitly pass `-Xdoclint:all` in Javadoc commands.
2. Fix `reference`, `syntax`, `html`, and `accessibility` errors as soon as they appear.
3. Add missing comments and tags; once the codebase is complete, enable the `missing` group.
4. Use `-Werror` in CI so new warnings fail the documentation step.
5. Check Javadoc's exit code, not just whether HTML files exist.
6. Run validators and link checkers on the final HTML.
7. Separately compile and run examples/external snippets to verify API behavior.

Basic CI commands:

```bash
set -eu

javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/com/example/docs/GreetingApi.java

javadoc --release 18 -encoding UTF-8 \
  -Xdoclint:all -Werror \
  -d build/docs \
  src/main/java/com/example/docs/GreetingApi.java
```

While migrating a legacy codebase, you may start with `-Xdoclint:all,-missing -Werror`, track remaining undocumented items, and plan to re-enable `missing`. Never let temporary exceptions become permanent unowned configuration.

### Official Documentation

- [The javadoc Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `-Xdoclint`, check groups, `-Werror`, `-Xmaxerrs`, `-Xmaxwarns`, and DocLint scope.
- [The javac Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): using DocLint in the compiler and default differences from Javadoc.
- [Javadoc Documentation Comment Specification (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): syntax and rules for documentation comments.
- [HTML Living Standard](https://html.spec.whatwg.org/): foundation for checking output HTML structure.
- [Web Content Accessibility Guidelines (WCAG)](https://www.w3.org/TR/WCAG22/): guidelines for evaluating web content accessibility.

**Key Takeaway:** DocLint catches comment errors right at the source; `-Werror` makes warnings fail the Javadoc step; a non-zero exit code must stop CI. Afterward, still inspect the generated HTML and separately compile/run snippets to verify what documentation readers will actually use.

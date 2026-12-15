# Organizing Compilable Example Classes and Extracting Exact Regions into API Documentation

## 1. The Problem: Documentation Examples Must Match Runnable Code

In API documentation, a short code snippet helps readers quickly understand how to call a method, what it returns, and how errors are handled. However, if you copy code directly into a Javadoc comment and later modify the API elsewhere, the example may no longer compile or may produce incorrect results.

Starting in **Java 18**, JEP 413 introduced the **`{@snippet ...}`** tag to the Javadoc Standard Doclet. This feature remains supported in modern JDKs. Instead of duplicating an example in two places, you can:

1. Write **a complete Java class** that can be compiled and executed to verify its behavior.
2. Place **`@start region=...`** and **`@end region=...`** markers around the sections you want to include in the documentation.
3. Use **`{@snippet class=... region=...}`** in Javadoc to pull in that exact piece of code.
4. Run **`javac`**, the verification program, and **`javadoc`** during development or in CI.

This lesson belongs to the **Documentation Verification** section of the **JAVA_VERSION_JAVA18** module. The focus is on organizing and verifying examples for API documentation, specifically the snippet syntax introduced in Java 18 that remains useful when working with modern JDKs. No preview features or deprecated APIs are required.

### Learning Objectives

After completing this lesson, you will be able to:

- Place an example file where Javadoc can locate it while still compiling it as regular Java code.
- Create multiple **named regions** in a single file and know which region appears in which API's documentation.
- Distinguish between **compilable**, **behaves correctly at runtime**, and **extracts the exact content** — three independent checks.
- Detect and fix common mistakes when organizing external snippets.

## 2. Choosing External Snippets and Directory Layout

`{@snippet : ...}` is an **inline snippet**, suitable for very small examples. However, an inline snippet lives inside a comment, so it is not a standalone Java class that can be compiled on its own; it is also subject to comment syntax constraints, such as avoiding `*/` sequences and keeping braces balanced.

To verify examples with the compiler, use an **external snippet**: the code is placed in a separate file, while the Javadoc comment only references the file and region. For Java sources, the `class` attribute is usually more readable than `file`.

Example minimal layout:

```text
demo/
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── text/
                        ├── TokenNormalizer.java
                        └── snippet-files/
                            └── TokenNormalizerExample.java
```

- `TokenNormalizer.java` is the API to be documented, declaring `package com.example.text;`.
- `snippet-files/TokenNormalizerExample.java` is the real example class, also declaring **`package com.example.text;`** to use the API in the same package.
- `snippet-files` is the special directory that the Standard Doclet searches when resolving external snippets for classes in that package. This name must be spelled accurately with the hyphen.
- Files under `snippet-files` are still ordinary Java source files when passed to `javac`; do not assume your project's build system will automatically compile this directory. Configure or explicitly list it in your verification step.

**Practical convention:** name the class after the functionality being demonstrated, such as `TokenNormalizerExample`, and name regions after the scenario, such as `normalize` or `rejectNull`. Avoid names like `region1` or `demo2`, as it becomes hard to tell which behavior they belong to as the documentation grows.

## 3. Complete Example: One Runnable Class, Two Distinct Regions

### 3.1. The API with Snippet Reference Tags

Create `src/main/java/com/example/text/TokenNormalizer.java`:

```java
package com.example.text;

import java.util.Locale;
import java.util.Objects;

/**
 * Provides token normalization operations.
 */
public final class TokenNormalizer {
    private TokenNormalizer() {
    }

    /**
     * Strips leading and trailing whitespace and converts the string to lowercase
     * using a machine-independent locale.
     *
     * Example of normalizing input:
     *
     * {@snippet class=TokenNormalizerExample region=normalize}
     *
     * Example of checking null input:
     *
     * {@snippet class=TokenNormalizerExample region=rejectNull}
     *
     * @param input the string to normalize, must not be null
     * @return the string after stripping leading/trailing whitespace and converting to lowercase
     * @throws NullPointerException if input is null
     */
    public static String normalize(String input) {
        return Objects.requireNonNull(input, "input")
                .strip()
                .toLowerCase(Locale.ROOT);
    }
}
```

The key lies in the two references:

| Tag in Javadoc | Selected code region | Meaning |
| --- | --- | --- |
| `{@snippet class=TokenNormalizerExample region=normalize}` | `normalize` | How to call the API and verify the return value. |
| `{@snippet class=TokenNormalizerExample region=rejectNull}` | `rejectNull` | How to observe the error when passing `null`. |

Both tags read from the **same example file** but extract **two different sections**. Readers do not have to look through the class declaration, the `main` method, or unrelated verification lines.

### 3.2. The Compilable and Runnable Example Class

Create `src/main/java/com/example/text/snippet-files/TokenNormalizerExample.java`:

```java
package com.example.text;

/**
 * Executable examples for TokenNormalizer documentation.
 */
public final class TokenNormalizerExample {
    private TokenNormalizerExample() {
    }

    public static void main(String[] args) {
        // @start region=normalize
        String actual = TokenNormalizer.normalize("  JAVA 18  "); // @highlight substring="TokenNormalizer.normalize"
        if (!"java 18".equals(actual)) {
            throw new AssertionError("Unexpected result: " + actual);
        }
        System.out.println(actual);
        // @end region=normalize

        // @start region=rejectNull
        try {
            TokenNormalizer.normalize(null);
            throw new AssertionError("Expected NullPointerException");
        } catch (NullPointerException expected) {
            System.out.println(expected.getMessage());
        }
        // @end region=rejectNull
    }
}
```

This class is valid Java code: it has a `package` declaration, class declaration, `main` method, and behavior-checking statements. Lines starting with `// @...` are still valid comments to `javac`, while carrying special meaning when Javadoc extracts snippets.

- `// @start region=normalize` marks the beginning of the region to display; `// @end region=normalize` closes that exact region.
- `// @start region=rejectNull` and `// @end region=rejectNull` create another region in the same file.
- `// @highlight substring="TokenNormalizer.normalize"` only instructs Javadoc to highlight the matching substring on that line of code; it does not alter the statement executed by Java.
- Because both marker pairs are placed **on their own lines**, the displayed content begins right after `@start` and ends right before `@end`. The marker lines and markup comments do not appear as example code in the HTML output.

For the `normalize` region, the reader essentially sees:

```java
String actual = TokenNormalizer.normalize("  JAVA 18  ");
if (!"java 18".equals(actual)) {
    throw new AssertionError("Unexpected result: " + actual);
}
System.out.println(actual);
```

This region **is not a standalone Java class**: the variable and statements live inside `main` in the original file. Compilability is proven on the **complete example class**, whereas the snippet is just the presentation view extracted from it.

### 3.3. Verifying with Real Commands

Run the following commands from the `demo/` directory on JDK **18 or later**. The example demonstrates POSIX shell syntax; on PowerShell, you can create directories with `New-Item -ItemType Directory -Force build/classes` instead of `mkdir -p`.

```bash
mkdir -p build/classes

javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/com/example/text/TokenNormalizer.java \
  src/main/java/com/example/text/snippet-files/TokenNormalizerExample.java

java -cp build/classes com.example.text.TokenNormalizerExample

javadoc -d build/api-docs \
  -encoding UTF-8 -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  src/main/java/com/example/text/TokenNormalizer.java
```

Expected output of the `java` command:

```text
java 18
input
```

Explanation:

1. **`javac` succeeding** proves that both the API and the example file have valid syntax, types, and calls under Java 18. Depending on the project target, `--release` can be raised to a supported JDK level; `--release 18` is used here to keep the example compatible from Java 18 onward.
2. **Running `main` successfully** proves that the string result is `java 18` and the `null` branch throws the expected `NullPointerException`. `AssertionError` causes the program to fail if expectations are no longer met.
3. **`javadoc` succeeding** proves that the Standard Doclet resolved the file and regions, and processed the markers and documentation syntax. `-Xdoclint:all` and `-Werror` catch warnings during documentation generation.
4. Open **`build/api-docs/com/example/text/TokenNormalizer.html`** to verify that both snippets appear in the right order, no markers are exposed, `main` is not accidentally extracted, and `TokenNormalizer.normalize` is highlighted.

The first three steps should run automatically in CI. Inspecting the HTML verifies presentation whenever region names, example content, or documentation themes change.

> **Note on paths:** the compilation command explicitly lists both files. The Javadoc command only takes the API file to publish; it automatically locates external snippets in the `snippet-files` directory of the same package. `javac` succeeding **does not mean** Javadoc will extract the right region, and `javadoc` succeeding **does not mean** the example will run correctly.

## 4. Rules for Accurately Extracting a Region

### 4.1. Region Names Must Match Exactly

The tag `{@snippet class=TokenNormalizerExample region=normalize}` must find a region in the source file named `normalize`. If you change the marker to `region=normalise` without updating the reference, Javadoc will report an error when resolving the snippet.

Recommended pattern:

```java
// @start region=caseName
// Java statements to include in documentation.
// @end region=caseName
```

Keep start/end markers in pairs, use meaningful names, and never omit `@end`. You can define multiple regions in a single file; if you ever need to nest regions, define clear boundaries to avoid unpredictable partial extraction. For everyday API documentation, **non-overlapping regions** are the easiest to maintain.

### 4.2. Distinguishing Region Markers from Presentation Directives

| Element | Purpose | Affects running code? |
| --- | --- | --- |
| `@start region=name` / `@end region=name` | Defines the region boundaries to extract. | No, because it is inside a comment. |
| `@highlight substring="..."` | Highlights matching text within a line or region. | No. |
| `@replace substring="..." replacement="..."` | Replaces text **when displaying** the snippet. | Does not alter the compiled code. |
| `{@snippet class=Example region=name}` | References a region in an external Java file. | No. |
| `{@snippet file=sample.properties region=name}` | Extracts from a non-Java file, such as configuration. | Depends on file type; `javac` does not compile config files. |

`@replace` is useful when you want to shorten paths or hide details during presentation, but it risks making the text readers copy differ from the verified code. For instructional examples intended to be **copied and pasted to run**, minimize transformations to displayed code; if used, clearly note which parts are illustrative only.

### 4.3. When to Use `class`, `file`, and `--snippet-path`

- **`class=TokenNormalizerExample`**: expresses that the snippet resides in a Java file bearing that class name. Suitable for compilable example classes.
- **`file=example.properties`**: expresses extracting content from an arbitrary file, such as configuration or sample data. The filename and path must exist within Javadoc's search locations.
- **`--snippet-path`**: adds root directories to search for snippets if a project prefers keeping examples separate from the API source tree. When used, configure the path consistently across local development and CI.

Example with a separate snippet directory:

```bash
javadoc --snippet-path docs/snippets \
  -d build/api-docs \
  src/main/java/com/example/text/TokenNormalizer.java
```

The command above only **configures file lookup**: to work, the `docs/snippets` directory must contain the snippet file at a path matching the reference in the API. This option is not needed with the `snippet-files` layout of the main example.

## 5. Building a Verification Workflow to Prevent Documentation Drift

In a real project, maintain the following verification chain whenever the API or an example is updated:

```mermaid
flowchart TD
    A["Edit API / example class / markers"] --> B["Compile API and all example files"]
    B --> C{"Compilation succeeded?"}
    C -- No --> D["Fix syntax, types, or imports"]
    C -- Yes --> E["Run example / assertions"]
    E --> F{"Results correct?"}
    F -- No --> G["Fix expectations or runtime code"]
    F -- Yes --> H["Run javadoc + doclint"]
    H --> I{"Snippets resolved?"}
    I -- No --> J["Check file, class, region, and markers"]
    I -- Yes --> K["Inspect HTML, confirm right region displayed"]
    K --> L["Add automated commands to CI"]
    D --> B
    G --> E
    J --> H
```

To prevent content drift over time, apply these rules:

1. **Single primary source of example code**: documentation extracts from the same file that the compile and test steps execute. Do not maintain a second copy of the snippet inside comments.
2. **One scenario, one clear region**: bind names to API behavior rather than arbitrary sequence numbers.
3. **Verify expectations inside the example or an appropriate test**: the example should not merely print output—it must detect wrong results; `AssertionError` is used here for a concise illustration.
4. **Re-run Javadoc when changing markers or paths**: the Java compiler does not validate `region=...` references inside API comments.
5. **Keep error logs and HTML easy to inspect**: CI should retain Javadoc logs and optionally archive the generated HTML documentation as an artifact for review on changes.

## 6. Common Errors and How to Fix Them

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `javac` reports `cannot find symbol` at the API call | Missing API file in compile command; wrong `package`, import, or method name. | Compile both the API and example class, ensuring matching packages. |
| `java` reports `main` class not found | Missing `-cp build/classes` or invoking the wrong fully qualified class name. | Run `com.example.text.TokenNormalizerExample` with the compiled classpath. |
| Javadoc cannot find external snippet | File placed outside `snippet-files`; case mismatch; wrong `--snippet-path`. | Check actual location, class/file name, and search path configuration. |
| Javadoc cannot find `region` | Typo in `region=...` or missing/unpaired markers. | Cross-check the Javadoc tag with `@start` and `@end` in the same file. |
| HTML extracts more or fewer lines than intended | Misplaced markers, accidental nested regions, or test comments inside the region. | Place markers on standalone lines tight around the code to present; inspect generated HTML. |
| Code runs fine, but HTML example is misleading | Used `@replace` to alter content or hid necessary context (imports, variable declarations). | Minimize display transformations; clearly note prerequisites to run the excerpt. |
| Docs build cleanly, but example returns wrong result | Javadoc checks extraction syntax, not runtime behavior. | Run the example class and assertions or tests in CI. |

### Practical Scenario

Suppose the `normalize` method later changes its case-handling convention. If the sample code had been copied into Javadoc, the person editing the API might forget to update the example. With the organization above, that change causes `TokenNormalizerExample.main` to throw `AssertionError` if expectations are not updated, while the `@snippet` tags still extract the right regions of the example file. This creates two layers of protection: **behavior testing** and **presentation verification**.

### Self-Check Exercises

1. Add an `emptyInput` region to `TokenNormalizerExample` verifying that `normalize("   ")` returns an empty string; add that region reference to Javadoc.
2. Intentionally change `region=normalize` in Javadoc to a non-existent name and re-run `javadoc`. Record the error and restore the correct name.
3. Try changing the expected result from `"java 18"` to `"java18"` and run `main`. Observe how behavior verification fails even though the snippet markers remain valid.
4. Inspect the generated HTML file and identify which lines were extracted; explain why checking only source code or only running `javadoc` is insufficient.

## 7. Notes on Modern Compatibility

- `{@snippet}` is an official feature of **Javadoc since Java 18** and remains useful in modern JDKs; no legacy preview mechanisms are needed.
- `@start`, `@end`, `@highlight`, and `@replace` are **snippet comment markup**, not Java annotations or compiler directives.
- External snippets support both compilable Java examples and other text fragments. Only a complete Java class passed through `javac` proves compilability.
- For trustworthy documentation, connect **runnable example file → behavior verification → region extraction → Javadoc HTML inspection** into a single maintenance workflow.

### Official Documentation

- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): foundation introducing `{@snippet}` in Java 18.
- [Oracle Javadoc Guide — Snippets (JDK 25)](https://docs.oracle.com/en/java/javase/25/javadoc/snippets.html): examples of external snippets, markers, named regions, and presentation options.
- [Javadoc Documentation Comment Specification (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): formal syntax rules for snippets and regions.
- [The javadoc Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): options such as `--snippet-path`, `-encoding`, `-Xdoclint`, and `-Werror`.

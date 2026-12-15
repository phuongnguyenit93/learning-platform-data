# Choosing @snippet for Multi-Line Examples and @code for Identifiers or Short Expressions

## 1. Learning Objectives and Context

In the `JAVA_VERSION_JAVA18` module, Javadoc snippets are one of the Java 18 enhancements that remain useful on modern JDKs, alongside topics such as UTF-8 by default and the simple web server. This lesson focuses on **choosing how to present code in API documentation** and ensuring examples do not contradict the API contract.

After this lesson, you will be able to:

- Use `{@code ...}` for **type names, method names, values, and short expressions** embedded in prose sentences.
- Use `{@snippet ...}` for **one or more statements** meant to be read as a processing flow, especially when there are line breaks, conditions, loops, or result checks.
- Decide when to move a snippet into an external file to **compile, run, and verify** it.
- Distinguish code that is merely **displayed** from code that has **API links** or has been **tested**.

Both `{@code}` and `{@snippet}` are **Javadoc inline tags**, written inside Java documentation comments. `{@code}` has been supported for a long time and remains valid; `{@snippet}` was standardized through **JEP 413, starting in JDK 18**, and continues to be used in newer JDKs. Neither tag generates new Java statements, executes code, or automatically verifies that an example is correct.

## 2. Quick Selection Rules

| Content to Convey | Recommended Choice | Why? |
| --- | --- | --- |
| Class name `Path`, type `List<String>`, variable `timeout` | `{@code ...}` | Short content that reads naturally inline in a sentence. |
| Values `null`, `"READY"`, `-1` | `{@code ...}` | Clarifies literal or source-code values. |
| Expressions `index < size`, `value.isBlank()` | `{@code ...}` | Preserves special characters and renders as code. |
| An example with 3–10 statements, `if`, `try`, `return` | `{@snippet ...}` | Preserves line breaks, indentation, and control flow structure. |
| Long examples needing regions, reuse, or runnable tests | `{@snippet file="..."}` | Pulls code from a separate file, avoiding hard-to-maintain duplicate copies. |
| Letting the reader **click** an API name | `{@link ...}` | `@code` only formats text; it does not create links. |

You can ask yourself in order: **(1)** Need to link to an API documentation page? Choose `@link`. **(2)** Need to show multiple operations or code structure? Choose `@snippet`. **(3)** Just referencing a name or short expression in a sentence? Choose `@code`.

This is a guideline based on **reading comprehension**, not a strict line-count limit. Even a single statement that needs formatting as a standalone example can use `@snippet`. Conversely, a short expression does not need its own code block.

## 3. Using @code for Precision Directly in Prose

Syntax:

```java
{@code content_to_display}
```

With `@code`, the Standard Doclet renders content in a monospace code font and **does not interpret `<`, `>`, or `&` as HTML**, nor does it parse nested Javadoc tags inside it. This makes short code fragments easy to write and read directly:

```java
/**
 * Accepts a non-null {@code List<String>}.
 *
 * <p>The {@code index} value is valid when
 * {@code 0 <= index && index < size}.
 *
 * <p>Returns {@code "READY"} upon completion,
 * or {@code null} if no data is available.
 *
 * <p>You can check the string with {@code value.isBlank()}.
 */
```

The generated HTML displays `List<String>`, `0 <= index && index < size`, and `"READY"` as code, without turning `<String>` into an HTML tag or letting `&&` interfere with page rendering.

Some useful patterns in API documentation:

```java
/** Parameter {@code timeoutMillis} must be greater than {@code 0}. */
/** Call {@code Objects.requireNonNull(value, "value")} before using it. */
/** Keys have the form {@code namespace + ":" + id}. */
/** The default status is {@code "PENDING"}. */
```

**Important distinction:** `{@code String#isBlank()}` only displays the text `String#isBlank()`; if you want a hyperlink to the method, use `{@link String#isBlank()}`. `{@code ...}` also **does not check** whether the expression compiles or matches API behavior.

### When Not to Choose @code

If you want readers to follow a workflow of **initializing data → calling the API → checking the result**, cramming the whole workflow into a single long `{@code}` string makes documentation hard to read. `@code` does not automatically create a code-block layout with indentation and snippet features. When the content should look like a standalone example, switch to `@snippet`.

General rule for Javadoc inline tags: curly braces carry syntactic meaning. If the content contains `{` and `}`, they must be balanced so the tool can determine where the tag ends; you cannot arbitrarily place an unmatched brace inside `{@code ...}`.

## 4. Using Inline @snippet for a Short Multi-Line Workflow

Basic syntax:

```java
{@snippet :
    // Lines of code to display.
}
```

The body begins after `:` and the **subsequent newline**. In a traditional Java comment `/** ... */`, you place each line after the `*` prefix; Javadoc strips the comment decoration and adjusts indentation to render the code block.

Suppose there is a status-normalizing API that accepts a string, trims leading and trailing whitespace, and converts it to uppercase using a stable locale rule. Conditions for `null` and blank strings must be clearly documented. Illustrative file `src/main/java/demo/StatusNormalizer.java`:

```java
package demo;

import java.util.Locale;

/** Normalizes status labels in the application. */
public final class StatusNormalizer {
    private StatusNormalizer() {
    }

    /**
     * Normalizes a status label to uppercase.
     *
     * <p>For example, {@code " ready "} becomes {@code "READY"}.
     * The method uses {@code Locale.ROOT} to avoid depending on
     * the environment's default locale.
     *
     * <p>Full example:
     * {@snippet :
     * String result = StatusNormalizer.normalize(" ready ");
     * if (!"READY".equals(result)) {
     *     throw new AssertionError(result);
     * }
     * }
     *
     * @param value status label; must not be null or blank
     * @return label with leading/trailing whitespace removed and converted to uppercase
     * @throws IllegalArgumentException if value is null or blank
     */
    public static String normalize(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value must not be blank");
        }
        return value.strip().toUpperCase(Locale.ROOT);
    }
}
```

In this example, each tag has a distinct role:

- `{@code " ready "}`, `{@code "READY"}`, and `{@code Locale.ROOT}` are **short values or identifiers** inside prose explanations.
- `{@snippet : ... }` presents a **multi-line sequence of operations**, including the call, check branch, and error if the result is wrong.
- `@param`, `@return`, and `@throws` describe the **API contract**. The snippet illustrates one valid case and does not replace those conditions.

**Note:** the `javadoc` command reads and renders snippets, but **does not automatically compile or run inline content**. Just because the HTML page looks right is not proof that the example code runs properly on the target JDK.

### Rules for Reliable Inline Snippets

1. The `:` must appear in the tag, and the body starts on the **next line**, rather than placing all statements on the same line after `:`.
2. Inside a `/** ... */` comment, **do not insert the sequence `*/`** into the snippet because it terminates the Java comment, even inside a string literal or comment line.
3. `{` and `}` braces in the body must be balanced. For code containing syntax difficult to embed safely in a comment, use an external snippet.
4. How Javadoc formats indentation does not guarantee the snippet has all necessary `import`s, classes, or `main`. If it needs to actually run, organize it in a standalone example file.

## 5. When Compilation and Execution Are Needed: Switch to an External Snippet

A multi-line example often becomes critical when documentation promises a specific result or describes a public contract. In that case, managing the example as **executable source code** helps catch errors after every API change.

One way to organize it under package `demo`:

```text
src/main/java/
└── demo/
    ├── StatusNormalizer.java
    └── snippet-files/
        └── NormalizeExamples.java
```

Contents of `src/main/java/demo/snippet-files/NormalizeExamples.java`:

```java
package demo;

public final class NormalizeExamples {
    private NormalizeExamples() {
    }

    public static void main(String[] args) {
        // @start region=basic
        String result = StatusNormalizer.normalize(" ready "); // @highlight substring="StatusNormalizer.normalize"
        if (!"READY".equals(result)) {
            throw new AssertionError(result);
        }
        // @end region=basic
    }
}
```

In the method's Javadoc, **replace the inline snippet** from the previous section with:

```java
/**
 * Normalizes a status label to uppercase.
 *
 * <p>Usage example:
 * {@snippet file="NormalizeExamples.java" region=basic}
 *
 * @param value status label; must not be null or blank
 * @return label with leading/trailing whitespace removed and converted to uppercase
 * @throws IllegalArgumentException if value is null or blank
 */
```

Key points to understand:

- `file="NormalizeExamples.java"` tells Javadoc to locate the corresponding example file, by default in the `snippet-files` directory associated with the documented package. Additional search paths can be configured with `--snippet-path`.
- `// @start region=basic` and `// @end region=basic` mark the region to display. Readers only see the example body, while the class and `main` remain in the file so it can run.
- `@highlight` is a snippet markup comment that highlights the main call in the documentation. This comment does not alter Java behavior.
- A file can contain multiple differently named regions for independent scenarios; select only the region actually needed at the current location.

If using PowerShell with JDK 18 or later, you can run the following commands from the example's root directory:

```powershell
New-Item -ItemType Directory -Force build/classes | Out-Null

javadoc -encoding UTF-8 -d build/docs -sourcepath src/main/java demo

javac -encoding UTF-8 -d build/classes src/main/java/demo/StatusNormalizer.java src/main/java/demo/snippet-files/NormalizeExamples.java

java -cp build/classes demo.NormalizeExamples
```

When the program exits normally, the `" ready "` case produces the expected result. If you change the expected value in the example class to `"NOT_READY"`, compilation can still succeed, but the program will throw `AssertionError`. The two verification steps answer different questions:

- **Generating Javadoc:** are the tags, file paths, extraction regions, and documentation formatting valid?
- **Compiling/running:** does the example code use the API correctly, and does the result match expectations?

Run both steps in your project's verification pipeline when examples are an important part of API documentation. For production code, you can convert expectations into unit tests to check additional inputs and exception cases.

## 6. Combining @code and @snippet in the Same Javadoc Comment

A good comment often combines both tags to keep a smooth reading rhythm: **short prose phrases use @code**, **workflows use @snippet**.

```java
/**
 * Normalizes {@code value} into a status label.
 *
 * <p>{@code null} and blank strings are rejected.
 * For input {@code " open "}, the result is {@code "OPEN"}.
 *
 * <p>Usage example:
 * {@snippet :
 * String status = StatusNormalizer.normalize(" open ");
 * if (!status.equals("OPEN")) {
 *     throw new AssertionError(status);
 * }
 * }
 *
 * @param value input status label
 * @return normalized label
 * @throws IllegalArgumentException if value is null or blank
 */
```

Try reading this documentation as a newcomer to the API: the first sentence states the purpose, the second explains input boundaries, the third gives a concrete example, and then the multi-line block shows how to call and verify it. The prose is not broken up by unnecessary small code blocks.

Some misconceptions to avoid:

| Misconception | Correct Understanding |
| --- | --- |
| Using a separate `{@snippet}` for every variable name or value. | Short names and values belong in `{@code}` inside sentences. |
| Writing an entire long workflow inside `{@code}`. | Use `{@snippet}` when line breaks, structure, and indentation need to be preserved. |
| Thinking `{@code SomeClass}` automatically links to the class documentation. | Use `{@link SomeClass}` if you want a link. |
| Thinking `{@snippet}` guarantees the code compiles. | Javadoc processes it for display; to verify behavior, you must compile/run it or write separate tests. |
| Thinking the displayed code snippet is the entire API contract. | You must state input conditions, results, exceptions, and guarantees in prose and appropriate doc tags. |
| Placing a long snippet inside a comment when it contains a comment-closing sequence. | Move the code to an external snippet, which does not have this `/** ... */` restriction. |

### When Do You Not Need a Separate External File?

For very short examples purely illustrating how 2–3 operations fit together and unlikely to change, an inline snippet is usually simple and easy to read on the spot. When an example describes a **mandatory contract result**, is reused across multiple places, or has multiple branches, an external file enables reuse and independent testing. Not every snippet needs `main`, but important documentation should have a way to verify its examples.

## 7. Classification and Hands-On Exercises

### Exercise A: Choose the Appropriate Tag

For each scenario, choose `@code`, `@snippet`, or `@link`:

1. Explain that the `retryCount` parameter must be greater than `0`.
2. Display the type `Map<String, Integer>` inside a description sentence.
3. Show how to instantiate an object, call a method, and verify the result with `if`.
4. Direct readers to the documentation of method `String#isBlank()`.
5. Present a multi-step example that needs to be re-run after every API update.

**Answers and rationale:** (1) `@code`; (2) `@code`; (3) inline `@snippet`; (4) `@link`; (5) runnable external-file `@snippet`. If scenario (3) needs automated testing or is used in multiple places, consider moving it to an external snippet.

### Exercise B: Document an API

Create `StatusNormalizer.normalize(String)` as in the example, then:

1. Write a sentence using `{@code ...}` explaining input string `" pending "` and result `"PENDING"`.
2. Add `{@snippet : ... }` showing at least three lines: calling the API, checking the result, and throwing `AssertionError` if wrong.
3. Move the example into `NormalizeExamples.java`, define `region=pending`, and reference it using `{@snippet file="NormalizeExamples.java" region=pending}`.
4. Run Javadoc, compile, and run the example on your current JDK. Try altering the expectation to observe which step catches the mismatch.
5. Add separate checks for `null`, empty string, and blank string according to `@throws`.

**Self-check:** documentation uses `@code` for short expressions; multi-line block has readable indentation; input/output/exception contract is clearly stated; external snippet runs and fails when expectations do not match.

## 8. Key Takeaways

- **`@code` fits small code fragments inside prose.** It preserves special source characters when displayed and does not create API links.
- **`@snippet` fits examples with structure and line breaks.** This Javadoc feature from JDK 18 continues to be supported on modern JDKs.
- **External snippets facilitate testing.** Javadoc can extract code regions, while compilation and execution must be performed separately.
- **Examples do not replace the API contract.** Prose descriptions, `@param`, `@return`, `@throws`, and tests must stay consistent with each other.
- **Choose tags by what you want to convey:** name/value → `@code`; demonstrating operations → `@snippet`; linking to an API → `@link`.

## Official References

- [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
- [Oracle — JavaDoc Documentation Comment Specification for the Standard Doclet, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html).
- [Oracle — JavaDoc Guide, JDK 27](https://docs.oracle.com/en/java/javase/27/javadoc/index.html).

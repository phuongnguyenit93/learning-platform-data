# JEP 413 and the Role of Code Snippets in API Documentation Contracts

## 1. Objectives and Scope

**JEP 413 – Code Snippets in Java API Documentation** introduces the `{@snippet ...}` inline tag to the Javadoc tool starting in **JDK 18**. This is a standard integrated feature that continues to be available in modern JDKs. It helps API documentation authors include clearly formatted code examples that can be extracted from external files, highlight important parts, and link to related APIs.

After this lesson, you will be able to:

- Explain why code examples are an important part of **API contract documentation** and distinguish examples from mandatory contract conditions.
- Write `@snippet` tags in **inline** and **external** forms, and recognize the **hybrid** form.
- Use `region`, `@start`, `@end`, `@highlight`, `@link`, and `@replace` to present the exact code sections readers need.
- Generate Javadoc documentation, compile and run external examples, and detect discrepancies between illustrative code and actual behavior.

The scope here is **Java API documentation**, not a new Java code execution mechanism. `@snippet` is processed by the **Javadoc** tool when generating documentation; it does not itself generate methods, modify bytecode, or automatically execute examples.

## 2. How Do Code Snippets Help Express an API Contract?

A useful API needs to explain at least: **valid inputs**, **results**, **exceptions**, **side effects**, and **proper usage**. Java type declarations alone are often insufficient: `String create(String namespace, long id)` does not tell you what format the resulting string has or how negative `id` values are handled.

| Documentation Component | Question to Answer | Role of the Snippet |
| --- | --- | --- |
| Method description | What does the API do, and does it have side effects? | Shows readers a typical call flow. |
| `@param` | Which values are valid? | Provides examples with valid, easily recognizable data. |
| `@return` | What form or meaning does the return value have? | Shows the expected value in a specific situation. |
| `@throws` | When does an error occur and what kind of error is it? | May illustrate an error case, but does not replace describing error conditions. |
| Tested examples | How should callers write their code? | Helps detect outdated documentation when the API changes. |

**Boundary to maintain:** prose descriptions, method signatures, and `@param`, `@return`, and `@throws` tags still define the published conditions. Code examples clarify one or a few cases. A successful example run **does not prove** that all inputs are valid, that all exceptions have been documented, or that the API provides new guarantees beyond the written contract.

Javadoc has long supported `{@code ...}` for short fragments and `<pre>{@code ...}</pre>` for multi-line blocks; they remain valid. `{@snippet}` is especially useful when an example is important enough to be managed as source code, to select a specific region for display, or to highlight syntax worth noticing.

## 3. Three Ways to Declare a Snippet

The `@snippet` tag resides **inside a Javadoc comment** and has these main forms:

```java
// Inline: content appears directly after ":" and a newline.
{@snippet :
    String text = "Java 18";
    System.out.println(text);
}

// External: pulls code from an example file (optionally just one region).
{@snippet file="EventKeyExamples.java" region=basic}

// Hybrid: both provides inline code and points to an external file.
{@snippet file="EventKeyExamples.java" region=basic :
    String key = EventKeys.create("order", 7L);
    if (!"order:7".equals(key)) {
        throw new AssertionError(key);
    }
}
```

The forms above **illustrate the syntax of content placed inside Javadoc**, not Java statements placed directly inside a class body. Two other common attributes:

- `lang="java"`: declares the display language; inline code defaults to Java. You can use `lang="properties"` when illustrating configuration.
- `id="example-name"`: assigns an identifier to the snippet in HTML, useful when linking to a specific example.

For inline snippets, the body begins **after the newline following `:`**; curly brace pairs `{` and `}` in the body must be balanced so Javadoc can determine the closing delimiter of the tag. Common indentation is removed according to rules equivalent to `String.stripIndent()`.

## 4. Writing an Inline Snippet to Explain a Specific Contract

Suppose a library provides `EventKeys.create(namespace, id)` to generate event keys. The desired contract:

- `namespace` must not be `null`, empty, or blank; characters of a valid string are preserved.
- `id` must be non-negative.
- The result has the form `namespace:id`; the method does not mutate input data and does not write external state.

File `src/main/java/example/EventKeys.java`:

```java
package example;

import java.util.Objects;

/** Operations for creating identifier keys for events. */
public final class EventKeys {
    private EventKeys() {
    }

    /**
     * Creates an event key in the form {@code namespace:id}.
     *
     * <p>This method preserves the namespace and has no side effects.
     * Example with a valid event ID:
     *
     * {@snippet :
     * String key = EventKeys.create("order", 7L);
     * if (!"order:7".equals(key)) {
     *     throw new AssertionError(key);
     * }
     * }
     *
     * @param namespace must not be null, empty, or blank
     * @param id non-negative integer
     * @return string consisting of namespace, a colon, and id in decimal form
     * @throws NullPointerException if namespace is null
     * @throws IllegalArgumentException if namespace is empty or blank,
     *         or if id is negative
     */
    public static String create(String namespace, long id) {
        Objects.requireNonNull(namespace, "namespace");
        if (namespace.isBlank()) {
            throw new IllegalArgumentException("namespace is blank");
        }
        if (id < 0) {
            throw new IllegalArgumentException("id must be non-negative");
        }
        return namespace + ":" + id;
    }
}
```

When Javadoc runs, the example is rendered as an easy-to-copy code block without displaying the leading `*` markers of the comment. Readers can see the **actual call and expected result**. The `@throws` clauses remain the place that formally states the error conditions; the snippet above only illustrates one valid input.

Note: inline snippets are not automatically compiled by Javadoc. Having one next to a method also does not prove that it has been tested. In addition, an inline snippet sits inside `/** ... */`, so it **cannot contain the comment-closing sequence** `*/`, even inside a string literal; unbalanced curly braces also cause errors. When an example needs block comments, multiple lines, or runnable tests, switch to an external snippet.

## 5. External Snippets: An Example That Both Appears in Docs and Can Run

Moving illustrative code into a separate file lets you use standard Java tools to **compile and run the exact source that the documentation quotes**. For the `example` package, you can organize it as:

```text
src/main/java/
└── example/
    ├── EventKeys.java
    └── snippet-files/
        └── EventKeyExamples.java
```

The file `src/main/java/example/snippet-files/EventKeyExamples.java` contains an executable class:

```java
package example;

public final class EventKeyExamples {
    private EventKeyExamples() {
    }

    public static void main(String[] args) {
        // @start region=basic
        String key = EventKeys.create("order", 7L);
        if (!"order:7".equals(key)) {
            throw new AssertionError(key);
        }
        // @end region=basic
    }
}
```

In the Javadoc of `EventKeys.create`, replace the inline tag with:

```java
/**
 * Creates an event key in the form {@code namespace:id}.
 *
 * <p>Usage example:
 * {@snippet file="EventKeyExamples.java" region=basic}
 *
 * @param namespace must not be null, empty, or blank
 * @param id non-negative integer
 * @return string consisting of namespace, a colon, and id
 * @throws NullPointerException if namespace is null
 * @throws IllegalArgumentException if namespace is empty or blank,
 *         or if id is negative
 */
```

In this setup:

1. The `file` attribute looks up the example file in the `snippet-files` directory of the package containing the Javadoc (or via additional paths specified with `--snippet-path`).
2. `// @start region=basic` and `// @end region=basic` define the **code region** to extract; the class and `main` method definitions remain present to run the example without taking up space on the documentation page.
3. The region markers are **markup comments** for Javadoc and are stripped from the displayed content.
4. If you need to extract multiple scenarios from one file, each scenario can be placed in a differently named region.

Example commands to practice on a JDK supporting `@snippet` (JDK 18 or later), run from the project root directory:

```sh
# Generate API documentation for the example package.
javadoc -encoding UTF-8 -d build/docs -sourcepath src/main/java example

# Compile both the API and the file containing the runnable snippet.
javac -encoding UTF-8 -d build/classes \
  src/main/java/example/EventKeys.java \
  src/main/java/example/snippet-files/EventKeyExamples.java

# Run the behavior check: succeeds if the program exits normally.
java -cp build/classes example.EventKeyExamples
```

**Key takeaway:** the `javadoc` command generates documentation and processes presentation directives; compiling and running `EventKeyExamples` is a **separate** step. If `javadoc` succeeds but you skip `javac` and running the class, there is still no proof that the snippet is actually compatible with the API.

## 6. Markup Comments Direct Attention Without Changing Source Code

These directives are placed inside **comments within the snippet code**. When rendering HTML, Javadoc processes and hides comments containing markup. They can be placed at the end of a line of code or on a standalone comment line ending with `:` to apply to the next line.

| Directive | Effect | Key Point |
| --- | --- | --- |
| `@highlight` | Bold or highlight an entire line, a `substring`, or text matching a `regex`. | Controls **visual presentation**, does not change Java behavior. |
| `@link` | Creates a link from text in the snippet to an API declaration. | `target` uses a reference syntax similar to the Javadoc `{@link ...}` tag. |
| `@replace` | Replaces characters in **display** with another string. | The real source code remains intact so it can compile and run. |
| `@start region=name` / `@end region=name` | Marks a region for extraction or applying markup. | Choose clear region names and close regions properly. |

A simple inline example highlighting the key call:

```java
/**
 * {@snippet :
 * String key = EventKeys.create("order", 7L); // @highlight substring="EventKeys.create"
 * System.out.println(key);                    // @link substring="println" target="java.io.PrintStream#println(String)"
 * }
 */
```

`EventKeys.create` is highlighted so readers focus on the main operation; `println` becomes a link to the corresponding API. There is no need to alter the example body to achieve this effect.

Example using `@replace` to shorten a displayed value:

```java
/**
 * {@snippet :
 * String key = EventKeys.create("some-long-namespace", 7L); // @replace substring='"some-long-namespace"' replacement='"demo"'
 * }
 */
```

The documentation page displays the argument `"demo"` in the replaced position; the string in the actual source code remains `"some-long-namespace"`. Therefore, only use `@replace` to **omit non-essential details**, never to hide differences in input rules, data types, or API results.

When you need to highlight **multiple lines**, use a region:

```java
/**
 * {@snippet :
 * // @highlight region=check substring="key" type=bold :
 * String key = EventKeys.create("order", 7L);
 * System.out.println(key);
 * // @end region=check
 * }
 */
```

The trailing `:` in the comment containing `@highlight` makes the directive take effect starting from the **next line**. `@end region=check` ends the highlight scope. For external examples, the extraction region `@start region=basic` can be independent of regions used for highlighting; avoid ambiguous region names or missing `@end` tags.

## 7. Hybrid Snippets and the Content Synchronization Problem

Hybrid snippets combine the benefits of both forms: readers of the source file see the example right next to the description, while Javadoc also has an external file to reference. In the documentation of `EventKeys.create`, you can write:

```java
/**
 * {@snippet file="EventKeyExamples.java" region=basic :
 * String key = EventKeys.create("order", 7L);
 * if (!"order:7".equals(key)) {
 *     throw new AssertionError(key);
 * }
 * }
 */
```

With hybrid snippets, the Standard Doclet **compares the processed output** of the inline part and the external part; if they do not match, Javadoc reports an error. This mechanism catches content drift when an author edits only one side. However, it **does not replace behavioral testing**: two pieces of code with the same logical bug can still match textually.

Because you must maintain two copies, only use hybrid snippets when reading the code directly inside the comment is truly important. For long examples, examples with extensive tests, or reused examples, external snippets are usually easier to maintain.

## 8. Keeping API Contracts and Examples Consistent Over Time

A practical workflow for public APIs:

1. **Write the contract first:** clearly state valid conditions, return values, exceptions, and side effects. Examples must not lead readers to infer anything contradicting the contract.
2. **Choose representative examples:** include a minimal call and a verifiable result. If showing an error, specify the expected exception type; do not assume all errors have the same type.
3. **Place important code in external snippets:** keep the file compilable; prefer executable examples over vague illustrative fragments.
4. **Test on the target JDK:** generate Javadoc to catch tag/region errors; compile and run the examples to catch API, signature, or result errors.
5. **Re-verify when the API changes:** for example, changing `id` to a string, changing the separator, changing whitespace acceptance rules, or changing exceptions; update the prose description, snippet, and tests together.

For `EventKeys.create`, an additional contract check can be added:

```java
import example.EventKeys;

class EventKeysContractCheck {
    public static void main(String[] args) {
        if (!"order:7".equals(EventKeys.create("order", 7))) {
            throw new AssertionError("Incorrect result");
        }

        try {
            EventKeys.create(" ", 7);
            throw new AssertionError("Must reject blank namespace");
        } catch (IllegalArgumentException expected) {
            // Matches the documented exception type.
        }

        try {
            EventKeys.create(null, 7);
            throw new AssertionError("Must reject null");
        } catch (NullPointerException expected) {
            // Matches the documented exception type.
        }
    }
}
```

This is **illustrative supplemental verification code**, not Javadoc-generated content or code that `javadoc` runs automatically. In a real project, you can turn these checks into standalone unit tests run as part of your CI pipeline. Be sure to also test `id < 0` and boundary inputs matching your project's contract.

### Common Pitfalls

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Javadoc cannot find the external snippet. | File placed in the wrong `snippet-files` directory, wrong `file` name, or `--snippet-path` not configured. | Check the relative path based on the package of the source file containing the tag. |
| Javadoc cannot find the `region`. | Misspelled region name or missing `@start`/`@end`. | Match the exact region name in both the tag and the markup comments. |
| Inline snippet syntax error. | Contains a comment-closing sequence or unbalanced `{`/`}` braces. | Switch to an external snippet when the content cannot be safely represented inside Javadoc. |
| Documentation page looks good, but the example does not run. | Only HTML was generated; the example file was never compiled/run. | Run separate compilation and execution checks. |
| Documentation promises behavior different from the program. | Implementation changed, but the contract or example was forgotten. | Update them in the same change and re-check boundary cases. |
| `@replace` displays a misleading example. | Displayed text differs semantically from the tested code. | Only shorten secondary details; preserve all contract assumptions. |

## 9. Hands-On Practice

Extend `EventKeys.create(namespace, id)` with a new external snippet for the `id = 0` case. The snippet file should:

- Be referenced by a dedicated `region`, such as `zeroId`.
- Compile with `javac` and verify that the result equals `"order:0"`.
- Be displayed in documentation using `{@snippet file="EventKeyExamples.java" region=zeroId}`.
- Include a `@highlight` directive highlighting the API call without obscuring input data or results.

Then intentionally change `"order:0"` to `"order-0"` in the example's assertion. Observe that **compilation can still succeed, while running the example fails**. This is why behavioral testing is needed alongside documentation generation.

## 10. Key Takeaways

- **JEP 413 is a Javadoc feature from Java 18 that continues to work on modern JDKs.** `@snippet` aids code presentation; it does not alter runtime behavior.
- **An API contract consists of published rules**, not just examples. Every example must be consistent with `@param`, `@return`, `@throws`, and the method description.
- **External snippets can be tested like real Java code.** Building Javadoc and compiling/running snippets are two complementary tasks.
- **Markup comments adjust display**, and hybrid snippets check alignment between two representations; neither replaces behavioral tests.

## Official References

- [OpenJDK – JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
- [Oracle Javadoc Guide – Snippets (JDK 25)](https://docs.oracle.com/en/java/javase/25/javadoc/snippets.html).
- [Oracle – Documentation Comment Specification for the Standard Doclet (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html).

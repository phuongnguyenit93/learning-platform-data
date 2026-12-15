# External Snippets with file: Separating Examples from Documentation Comments

## 1. Objectives and Context

JEP 413 added the `{@snippet ...}` tag to Javadoc starting in **JDK 18**. This feature continues to be supported on modern JDKs, helping API documentation present clear code examples with region selection and reuse. When content is long, contains syntax awkward inside comments, or needs to be compiled/run as real source code, an **external snippet** is the right choice.

External snippets pull content from a separate file or Java class. Inside the Javadoc comment, the author declares the source using the `file` or `class` attribute. That way, API documentation comments do not have to hold all illustrative code inline.

After this lesson, you will be able to:

- Explain external snippets and distinguish them from inline and hybrid snippets.
- Organize files inside the `snippet-files` directory per package containing Javadoc.
- Use `--snippet-path` when storing examples in a separate directory.
- Choose `file` for structured text files and `class` for Java sources.
- Extract part of a file using `region` and markup comments.
- Compile and run external examples separately from Javadoc generation.

This lesson belongs to the **Javadoc snippet** chapter of module `JAVA_VERSION_JAVA18`. The chapter focuses on Java 18 features that remain useful on modern JDKs, including how to write verifiable API examples. External snippets are part of JEP 413, not a new runtime API.

## 2. What Is an External Snippet?

An external snippet is a `{@snippet ...}` tag whose content comes from a **separate file or Java class**. Inside the documentation comment, the tag merely references the source:

~~~java
/**
 * Usage example:
 *
 * {@snippet file="OrderExamples.java"}
 */
public class OrderService {
}
~~~

There is no colon, body-starting newline, or inline code inside the tag. The Standard Doclet locates the specified file, reads its contents, and generates the code block in the HTML page.

External snippets have these characteristics:

- Content is stored independently of the Javadoc comment.
- Can contain many lines, `/* ... */` block comments, string literals, or characters that inline snippets cannot safely represent in traditional comments.
- One file can hold multiple regions, each referenced by a different snippet tag.
- Can contain Java source or other structured text such as Properties, JSON, XML, or HTML.
- Can be compiled and run separately if the file contains suitable executable source code.

The Standard Doclet does not compile or run snippets when generating Javadoc. Moving code into external files makes it easier for standard build and test tools to verify examples.

## 3. Why Separate Examples from Documentation Comments?

Inline snippets are convenient for short code fragments, but suffer limitations because content lives inside a `/** ... */` comment:

- Cannot contain the sequence `*/`, because that pair closes the outer comment.
- Unicode escapes in source code are translated before Javadoc reads the comment.
- Curly braces inside inline content must be balanced and properly nested.

These limitations make inline snippets difficult when examples need:

- Java block comments.
- Regexes or globs containing `*/`.
- String literals, text blocks, or JSON data with complex braces.
- A complete Java class with imports, constructors, `main`, and multiple methods.
- Multiple code regions reused across different parts of documentation.

External snippets read content from files outside the enclosing comment, avoiding those inline syntax limitations. The following example can live intact in a separate file:

~~~java
String glob = "reports/*.csv";
String regex = "a.*/b";

/* A block comment inside the example. */
System.out.println(regex);
~~~

In an inline snippet inside a traditional documentation comment, `*/` would close the comment. With an external snippet, Javadoc reads the content from a separate file and can display those lines intact.

## 4. Organizing the snippet-files Directory

The simplest layout places a `snippet-files` directory alongside the package source containing the comment with the snippet tag.

Example structure:

~~~text
src/
└── example/
    ├── OrderService.java
    └── snippet-files/
        ├── OrderExamples.java
        ├── OrderProperties.properties
        └── samples/
            └── response.json
~~~

In this structure:

- `OrderService.java` contains Javadoc with `{@snippet ...}` tags.
- `snippet-files/` holds snippet sources for that package.
- `OrderExamples.java` is a Java example.
- `OrderProperties.properties` is a configuration example.
- `samples/response.json` is a JSON file inside a subdirectory of snippet sources.

The Standard Doclet automatically searches `snippet-files` relative to the package containing the tag. With this local layout, you normally **do not** need to pass extra search options when running Javadoc.

### Example Comment Referencing Files

In `src/example/OrderService.java`:

~~~java
package example;

/**
 * Order-related examples:
 *
 * {@snippet file="OrderExamples.java"}
 *
 * Default configuration:
 *
 * {@snippet file="OrderProperties.properties"}
 *
 * API response:
 *
 * {@snippet file="samples/response.json"}
 */
public class OrderService {
}
~~~

The path in the `file` attribute is relative to the corresponding snippet root directory. Thus:

- `OrderExamples.java` points to `snippet-files/OrderExamples.java`.
- `OrderProperties.properties` points to `snippet-files/OrderProperties.properties`.
- `samples/response.json` points to `snippet-files/samples/response.json`.

Do not include the `snippet-files/` prefix in the `file` value when using the package-local folder. Use the short relative path from the snippet root.

### Note on Build Systems

Some build systems may mistake the `snippet-files` directory for part of the package hierarchy or include files inside it in the main Java compilation sources. It is an auxiliary folder for snippet content, not a Java package. If a build tool mishandles this layout, move snippet files into a separate directory and configure `--snippet-path`.

## 5. Using --snippet-path for Directories Outside Packages

When storing examples in a separate location outside package sources, you can pass the root path using the `javadoc` command's `--snippet-path` option.

Example layout:

~~~text
project/
├── src/
│   └── example/
│       └── OrderService.java
└── snippets/
    ├── OrderExamples.java
    ├── OrderProperties.properties
    └── samples/
        └── response.json
~~~

In Javadoc, still reference using relative paths from the configured root directory:

~~~java
/**
 * Example creating an order:
 *
 * {@snippet file="OrderExamples.java" region=create-order}
 *
 * Configuration:
 *
 * {@snippet file="OrderProperties.properties" region=server}
 */
public class OrderService {
}
~~~

Run Javadoc from the project root directory:

~~~sh
javadoc --snippet-path snippets -d build/docs -sourcepath src example
~~~

The `--snippet-path snippets` option tells the Standard Doclet where to look for external files. The `file` value remains a relative path inside that root directory.

You can specify multiple snippet paths according to Javadoc option syntax, separated by the OS path separator. On Windows, the separator is typically a semicolon; on Linux/macOS, typically a colon. In cross-platform build configurations, let the build tool manage path lists instead of hardcoding separators.

**Do not use machine-specific absolute paths** in the `file` attribute. Relative paths inside `snippet-files` or `--snippet-path` keep documentation reproducible on other machines and in CI.

## 6. Choosing file or class?

There are two ways to specify an external source:

| Attribute | Source | When to Use |
| --- | --- | --- |
| `file` | File by relative path | Use for Java source or structured text files like Properties, JSON, XML, HTML. |
| `class` | Java class name | Use when the snippet source is a Java file identified by class name. |

### Using file

`file` is suitable when you want to name the file explicitly and works for both Java source and non-Java data:

~~~java
/**
 * Java example:
 *
 * {@snippet file="OrderExamples.java"}
 *
 * Configuration:
 *
 * {@snippet file="OrderProperties.properties"}
 */
~~~

For non-Java files, `file` is the required way to specify the source. Javadoc displays structured text inside an HTML code block; it does not parse or execute that format's semantics.

### Using class for Java Source

If the external file is Java code, you can reference it by class name:

~~~java
/**
 * Example creating an order:
 *
 * {@snippet class=OrderExamples}
 */
~~~

The Standard Doclet uses the class name to locate the Java file in the snippet directory structure. The official guide shows `{@snippet class=HelloWorld}`, referencing `snippet-files/HelloWorld.java` under the package containing the snippet tag. Pass the simple class name as the `class` value; if you want an explicit file path or a non-Java source, use `file`.

Do not use `class` for JSON, Properties, or plain text files; those formats are not Java classes. Use `file` for them.

## 7. Extracting Part of a File Using region

If an external file contains multiple examples, you do not have to display the whole file. Mark each region with `@start` and `@end` markup comments and select it with the `region` attribute.

File `snippet-files/OrderExamples.java`:

~~~java
package example;

public final class OrderExamples {
    private OrderExamples() {
    }

    public static void main(String[] args) {
        // @start region=create-order
        String id = OrderService.createOrder("customer-42");
        if (!"order:customer-42".equals(id)) {
            throw new AssertionError(id);
        }
        // @end region=create-order

        // @start region=cancel-order
        OrderService.cancelOrder("order-42");
        // @end region=cancel-order
    }
}
~~~

Reference each region separately in Javadoc:

~~~java
/**
 * Create an order:
 *
 * {@snippet file="OrderExamples.java" region=create-order}
 *
 * Cancel an order:
 *
 * {@snippet file="OrderExamples.java" region=cancel-order}
 */
~~~

Result:

- The first snippet displays only the code inside `create-order`.
- The second snippet displays only the code inside `cancel-order`.
- The `@start` and `@end` lines are markup comments and do not appear in the displayed code.

An external file can hold multiple regions so different documentation sections can reuse it. Region names must match between markup comments and the `region` attribute.

### Nested and Overlapping Regions

Regions can be nested. Nested regions may be named or unnamed as needed. If regions overlap without being strictly nested, names are required to pair each start and end marker.

When documentation pulls multiple snippets from the same file, pick descriptive region names like `create-order`, `validate-customer`, or `serialize-response`. Avoid generic names like `part1` or `part2` for long-lived docs.

## 8. Markup Comments in External Files

Markup comments control how Javadoc renders a snippet. They can highlight text, link to APIs, or replace displayed text. Markup comments are stripped from the HTML output.

Example in a Java file:

~~~java
// @start region=create-order
String id = OrderService.createOrder("customer-42"); // @highlight substring="createOrder"
System.out.println(id);
// @end region=create-order
~~~

Reference tag:

~~~java
{@snippet file="OrderExamples.java" region=create-order}
~~~

A markup comment can sit at the end of a code line or on its own line. If the comment ends with a colon, the directive applies to the immediately following line:

~~~java
// @highlight substring="createOrder" :
String id = OrderService.createOrder("customer-42");
~~~

For Java, markup typically uses `//` line comments. For Properties files, markup comments must begin with `#` at the start of the line after optional whitespace. Do not assume one language's comment syntax works in another format.

### Markup Is Not Program Content

Markup comments are written for the Standard Doclet to process. They do not appear in the final snippet. Therefore, if a comment carries real meaning for readers or is part of the example itself, use a regular comment not starting with a recognized markup tag name, or put the explanation outside the snippet.

Do not confuse markup comments with ordinary source comments. Comments starting with recognized Standard Doclet markup names are processed; unrecognized comments may appear verbatim in the output.

## 9. Complete Practical Example: Order API

Suppose an API provides two operations: creating and canceling orders. File `src/example/OrderService.java`:

~~~java
package example;

/**
 * Order operations API.
 *
 * <p>Example creating an order:
 *
 * {@snippet file="OrderExamples.java" region=create-order}
 */
public final class OrderService {
    private OrderService() {
    }

    /**
     * Creates an order ID for a customer.
     *
     * @param customerId customer ID; must not be null or blank
     * @return order ID in the form order:customerId
     * @throws IllegalArgumentException if customerId is null or blank
     */
    public static String createOrder(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId must not be blank");
        }
        return "order:" + customerId;
    }

    /** Cancels an order by ID. */
    public static void cancelOrder(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
    }
}
~~~

File `src/example/snippet-files/OrderExamples.java`:

~~~java
package example;

public final class OrderExamples {
    private OrderExamples() {
    }

    public static void main(String[] args) {
        // @start region=create-order
        String id = OrderService.createOrder("customer-42");
        if (!"order:customer-42".equals(id)) {
            throw new AssertionError(id);
        }
        // @end region=create-order

        // @start region=cancel-order
        OrderService.cancelOrder("order:customer-42");
        // @end region=cancel-order
    }
}
~~~

From the project root directory, generate Javadoc:

~~~sh
javadoc -d build/docs -sourcepath src example
~~~

Because the file resides in `src/example/snippet-files`, the Standard Doclet finds it via the package layout without needing `--snippet-path`.

Compile both the API and the example class:

~~~sh
javac -d build/classes src/example/OrderService.java src/example/snippet-files/OrderExamples.java
~~~

Run the example:

~~~sh
java -cp build/classes example.OrderExamples
~~~

The program exits normally if order creation returns the right result and cancellation throws no errors. This is a separate verification of the example code. The `javadoc` command only builds documentation pages; it does not replace compiling or running.

### Inspecting HTML Content

After generating documentation, open `OrderService.html` and verify:

- The order creation example displays only the `create-order` region.
- `@start` and `@end` comments do not appear.
- Code indentation and line breaks are preserved.
- The snippet copy button copies the intended content.
- After editing an external file, re-run Javadoc to update the HTML page.

## 10. When to Use External, Inline, or Hybrid?

| Form | Characteristics | When to Use |
| --- | --- | --- |
| Inline | Content sits directly inside the Javadoc comment. | Short examples easy to read next to the API description. |
| External | Content lives in a separate file/class; tag only references the source. | Long examples, multiple regions, block comments, or separate compile/run needs. |
| Hybrid | Has both inline content and a reference to an external file. | When source readers should see code in place while cross-checking against an external file. |

Hybrid snippets require the processed inline and external outputs to match; otherwise, the Standard Doclet reports an error. Therefore, it is usually best to develop examples as inline or external first, converting to hybrid only once the content stabilizes.

For most long, runnable examples, external snippets are easier to test and maintain. There is no reason to use hybrid unless maintaining two representations provides clear value.

## 11. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Javadoc cannot find the file. | Wrong filename or file placed outside `snippet-files` without configuring `--snippet-path`. | Check the relative path and search root directories. |
| Wrong region referenced. | `region` attribute differs from `@start`/`@end` name. | Match region names and open/close markers accurately. |
| Entire file renders instead of the desired section. | Missing `region` attribute. | Declare the corresponding region in the snippet tag. |
| Properties file displays markup comments. | Used Java end-of-line comments instead of leading `#` comments. | Use markup comment syntax appropriate for Properties. |
| External example renders but does not compile. | Javadoc only reads and displays the file; compiler was never run. | Compile and run the Java file separately. |
| Build tool treats `snippet-files` as a package. | Build tool scans snippet folders as ordinary source packages. | Use a separate snippet directory and configure `--snippet-path`. |
| Paths work on one machine but fail on another. | Used absolute paths or local-only directory structure. | Use relative paths and check snippet sources into the repository. |
| Hybrid snippet reports a mismatch error. | Inline body and processed external output differ. | Synchronize both copies or stick to pure external snippets. |

## 12. Workflow for Building Verifiable External Snippets

1. **Define the example's purpose:** API usage, configuration, or data to present.
2. **Choose the source type:** Java source can use `class` or `file`; structured data uses `file`.
3. **Place files properly:** use package-local `snippet-files` or a separate folder with `--snippet-path`.
4. **Mark regions to display:** use `@start region=name` and `@end region=name` if the file holds multiple examples.
5. **Add needed markup:** highlight, link, or replace using language-appropriate comments.
6. **Reference from Javadoc:** declare `file` or `class`, plus `region` when needed.
7. **Generate documentation:** run Javadoc on the target JDK and check for path or region errors.
8. **Compile/run the example:** use `javac` and `java` or a parser appropriate to the file type.
9. **Sync on API changes:** update contracts, snippet sources, and tests in the same change.

## 13. Hands-On Practice

### Exercise 1: Create an External Snippet from Java Source

Create package `example` with class `OrderService` and folder `snippet-files`. Place `OrderExamples.java` inside it, mark region `create-order`, and reference it using:

~~~java
{@snippet file="OrderExamples.java" region=create-order}
~~~

Generate Javadoc and confirm only the selected region appears.

### Exercise 2: Use --snippet-path

Move the example file into a `snippets` folder outside the source package. Run Javadoc with `--snippet-path snippets`. Keep the relative path in the `file` attribute and confirm documentation still finds the source.

### Exercise 3: Compare file and class

For `OrderExamples.java`, write both forms: `file="OrderExamples.java"` and `class=OrderExamples`. For `application.properties`, use `file`. Explain why `class` only fits Java sources.

### Exercise 4: Verify Behavior

Inside the `create-order` region, call the API and check the result with `if` and `AssertionError`. Intentionally alter the expected string so the program fails. Observe that Javadoc still builds documentation while the execution step catches the mismatch.

### Exercise 5: Present Special Characters

Put a block comment and a string literal containing `*/` into an external file. Reference the file via `file`. Explain why this content cannot be placed directly in an inline snippet of a traditional documentation comment.

**Self-check:** files are in the right directory; relative paths are valid; regions match; markup comments are stripped from output; examples are compiled/run separately; documentation and API behavior do not contradict each other.

## 14. Key Takeaways

- **External snippets pull code from separate files or Java classes.** The Javadoc tag only references the source via `file` or `class`.
- **`snippet-files` is the default package-local directory.** Use `--snippet-path` when snippet sources live in a separate directory.
- **`file` is for structured text files; `class` is for Java sources.** Pick the attribute matching the source type.
- **`region` lets one file serve multiple examples.** Regions are marked with `@start` and `@end`.
- **External snippets can hold content that cannot be embedded inline**, such as block comments or `*/` sequences.
- **Javadoc does not test snippets.** Compile, run, or validate sources separately with the right tools.
- **Keep relative paths and source layouts in the repository** so documentation builds reproducibly across machines and CI.

## Official References

- [OpenJDK – JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
- [Oracle – JDK 26 Javadoc Snippets Guide, External Snippets section](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – JDK 26 Documentation Comment Specification, External snippets](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
- [Oracle – JDK 26 The javadoc Command, --snippet-path option](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html).

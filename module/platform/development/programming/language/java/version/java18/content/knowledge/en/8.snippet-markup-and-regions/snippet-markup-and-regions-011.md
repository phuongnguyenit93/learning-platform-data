# `@start`, `@end`, and the `region` Attribute to Select Part of an External Source File

## Lesson Objectives

An API documentation example often sits inside a larger class, method, or configuration file. Including the entire file in Javadoc forces readers to wade through unrelated lines. **External snippets** let Javadoc pull content from a separate file; `@start` and `@end` markers delimit a region, and the `region` attribute of `{@snippet}` chooses which region to display.

This Javadoc mechanism was introduced alongside `{@snippet}` in Java 18 and remains supported in modern JDKs.

This lesson belongs to the **Markup and Regions** chapter of module `JAVA_VERSION_JAVA18`. The module focuses on Java 18 changes still useful on modern JDKs, especially snippets in API documentation and verifying generated content.

After this lesson, you will be able to:

- Place `@start region="..."` and `@end region="..."` markers in an external snippet file.
- Use `region` on `{@snippet}` to extract the exact code section to present.
- Organize one external file with multiple regions for reuse in several places across documentation.
- Distinguish a region selected for **display** from a region opened as the **scope of markup** like `@highlight` or `@replace`.
- Choose the proper `snippet-files` directory or configure `--snippet-path` so Javadoc locates files.
- Use markers matching the comment syntax of Java, properties, and other text formats.
- Verify source files, regions, and HTML using `javac`/`javadoc`.

## 1. Why Select a Region in an External Snippet?

Suppose a Java file contains a class, imports, multiple methods, and an API usage example. Documentation needs to display only one method or a short API call sequence. Manually copying code into Javadoc risks drifting out of sync with source when code changes.

External snippets solve this by referencing a separate file:

~~~java
/**
 * API usage example:
 * {@snippet file="SearchExamples.java"}
 */
public class SearchApiDoc {
}
~~~

Without `region`, Javadoc includes the entire external file content in the snippet after processing markup comments. If the file holds multiple classes or examples, the output can be overly long.

You can mark the exact segment directly in the source file:

~~~java
public class SearchExamples {
    public static void main(String... args) {
        // @start region="basic-search"
        String query = "java";
        int limit = 10;
        System.out.println(query + ": " + limit);
        // @end region="basic-search"

        // Other part of the example not belonging to basic-search.
        System.out.println("finished");
    }
}
~~~

Then select that region in Javadoc:

~~~java
/**
 * Shows only the basic search example:
 * {@snippet file="SearchExamples.java" region="basic-search"}
 */
public class SearchApiDoc {
}
~~~

Rendered code content:

~~~java
String query = "java";
int limit = 10;
System.out.println(query + ": " + limit);
~~~

Javadoc extracts only the lines between the two markers named `basic-search`. The `@start` and `@end` marker lines are markup comments and do not appear in the displayed code block.

## 2. Syntax of `@start` and `@end`

A region is a line range that can be named. Common form:

~~~java
// @start region="region-name"
...
// @end region="region-name"
~~~

- `@start region="region-name"` marks the start of a named region.
- `@end region="region-name"` closes the region with the same name.
- Code lines in between form the region's content.
- Markers are control comments and are omitted from the generated snippet.

Only comments recognized as markup comments are stripped. Ordinary Java comments inside the selected region can still appear in the snippet alongside other code lines.

Quotes around the value can be omitted if the region name is a simple identifier:

~~~java
// @start region=main
System.out.println("Hello");
// @end region=main
~~~

In this lesson, enclosing region names in quotes helps separate attribute values visually from surrounding code.

### 2.1. Named Regions

Example:

~~~java
// @start region="connection"
var connection = dataSource.getConnection();
connection.setAutoCommit(false);
// @end region="connection"
~~~

Javadoc reference:

~~~java
{@snippet file="DatabaseExample.java" region="connection"}
~~~

`region="connection"` selects the exact region named `connection`. Names at `@start`, `@end`, and `{@snippet}` must match consistently.

Region names are identifiers chosen by the documentation author. Pick descriptive names indicating purpose, such as `connection`, `request`, `validation`, or `cleanup`, rather than generic names like `part1`.

### 2.2. Unnamed Regions

The specification also allows unnamed markers:

~~~java
// @start
String query = "java";
System.out.println(query);
// @end
~~~

An unnamed `@end` closes the most recently opened unclosed region. This is handy for a temporary scope or when a region scopes a markup action.

However, `{@snippet}`'s `region` attribute needs a name to specify which external file section to extract. Therefore, when selecting a region to display via `{@snippet file=... region=...}`, use named regions.

### 2.3. Placing Markers on Their Own Lines for Readability

Place markers on separate lines:

~~~java
// @start region="request"
var request = HttpRequest.newBuilder(uri)
        .GET()
        .build();
// @end region="request"
~~~

This keeps region boundaries easy to spot and prevents confusing markers with Java statements. When a file contains several regions, clear marker placement also makes change reviews easier.

## 3. What Does the `region` Attribute of `{@snippet}` Select?

For external snippets, the basic syntax is:

~~~java
{@snippet file="FileName.ext" region="RegionName"}
~~~

Or when referencing a Java class:

~~~java
{@snippet class=ExternalExamples region="main"}
~~~

| Attribute | Purpose |
| --- | --- |
| `file` | Specifies an external file by relative path. Works for Java source or other text formats. |
| `class` | Specifies a Java class whose source contains the snippet. |
| `region` | Selects a named region inside the external file/class to include in documentation. |
| `lang` | Specifies content language when needed; for external snippets, default language is usually inferred from the file extension. |

Example:

~~~java
/**
 * Example building an HTTP request:
 * {@snippet file="HttpExamples.java" region="build-request"}
 */
public class HttpApiDoc {
}
~~~

`HttpExamples.java` may contain multiple methods or examples. Javadoc extracts only region `build-request`.

**Distinguish two cases:**

- `{@snippet file="HttpExamples.java"}` without `region`: includes the entire file in the snippet.
- `{@snippet file="HttpExamples.java" region="build-request"}`: includes only the content inside region `build-request`.

Thus, omitting the `region` attribute causes lines outside marked regions to appear; `@start`/`@end` markers are still processed as markup comments and hidden.

The `@start` and `@end` markers are still treated as markup comments; readers do not see them in the code block.

## 4. One External File Can Hold Multiple Regions

You do not need a separate file for every small code fragment. One external file can define multiple regions referenced in different parts of the documentation.

Example `SearchExamples.java`:

~~~java
package demo;

import java.util.List;

public final class SearchExamples {
    private SearchExamples() {
    }

    public static void main(String[] args) {
        // @start region="basic-search"
        String query = "java";
        int limit = 10;
        System.out.println(query + ": " + limit);
        // @end region="basic-search"

        // @start region="filter-results"
        List<String> results = List.of("Java", "Kotlin", "Scala");
        List<String> filtered = results.stream()
                .filter(name -> name.startsWith("J"))
                .toList();
        System.out.println(filtered);
        // @end region="filter-results"

        // @start region="print-results"
        filtered.forEach(System.out::println);
        // @end region="print-results"
    }
}
~~~

A single documentation comment can reuse that file multiple times:

~~~java
/**
 * Initialize query:
 * {@snippet file="SearchExamples.java" region="basic-search"}
 *
 * Filter results:
 * {@snippet file="SearchExamples.java" region="filter-results"}
 *
 * Print results:
 * {@snippet file="SearchExamples.java" region="print-results"}
 */
public class SearchApiDoc {
}
~~~

Three snippets are created from the same external file:

| Selected Region | Extracted Content |
| --- | --- |
| `basic-search` | Query string initialization, limit, and print statement. |
| `filter-results` | Creating list, filtering elements, and storing results. |
| `print-results` | Iterating and printing each result. |

The advantage is having a single source location for examples. If filtering logic changes, the author updates the external file; every snippet referencing that region picks up the update on the next Javadoc build.

## 5. Region Markers Must Follow the File's Comment Syntax

Markup tags sit inside comments so they do not alter source content. Comment syntax depends on the external file's language.

### 5.1. Java Files Use `//`

~~~java
// @start region="usage"
var result = service.find("java");
System.out.println(result);
// @end region="usage"
~~~

Javadoc recognizes markers inside Java comments. Marker lines are stripped from the generated code block; statements in between remain visible.

### 5.2. Properties Files Use `#`

Properties files use `#` to start comments:

~~~properties
# @start region="server"
server.host=localhost
server.port=8080
server.protocol=https
# @end region="server"
~~~

In Javadoc:

~~~java
/**
 * Server configuration:
 * {@snippet file="application.properties" region="server"}
 */
public class ServerConfigDoc {
}
~~~

Rendered output:

~~~properties
server.host=localhost
server.port=8080
server.protocol=https
~~~

Do not use `//` in properties files because that is not comment syntax for this format. Markers must be written in comment syntax recognized by the format's parser.

### 5.3. Other Structured Text Files

External snippets are not limited to Java source. You can reference properties, HTML, XML, sample JSON, or structured text suitable for HTML `pre` blocks. Pick comment syntax appropriate for the format if using markup comments.

For instance, an XML file can use XML comments:

~~~xml
<configuration>
    <!-- @start region="database" -->
    <database>
        <host>localhost</host>
        <port>5432</port>
    </database>
    <!-- @end region="database" -->
</configuration>
~~~

If an external file's format does not support comments, you cannot arbitrarily insert `// @start` or `# @start` because they could become real data or break syntax. Choose a comment-supporting format or organize content another way.

## 6. Distinguishing Content-Selecting Regions from Markup-Action Regions

The word `region` appears in two places:

1. `{@snippet}`'s `region` attribute selects **which code segment is included in documentation**.
2. A markup tag's `region` attribute, such as on `@highlight`, `@replace`, or `@link`, specifies **the scope where that action applies**.

Example:

~~~java
/**
 * Extracts only the request region:
 * {@snippet file="HttpExamples.java" region="request"}
 */
public class HttpApiDoc {
}
~~~

Here, `region="request"` selects the displayed content.

Inside the external file, there may be another markup action:

~~~java
// @highlight region="request" substring="GET" type=bold
...
// @end region="request"
~~~

In that case, `region="request"` opens a scope for `@highlight`. It controls highlighted text rather than `{@snippet}`'s content-selection attribute.

A more common pattern is defining a region with `@start`/`@end` markers and referencing the same region name in both places:

~~~java
// @start region="request"
var request = HttpRequest.newBuilder(uri)
        .GET()
        .build();
// @end region="request"
~~~

~~~java
/**
 * {@snippet file="HttpExamples.java" region="request"}
 */
~~~

The snippet selects region `request` for display. To add formatting inside that region, add markup tags with suitable selectors.

## 7. Nested Regions and Overlapping Regions

A file may have many regions. Regions can nest or overlap; when structure gets complex, name them so start and end markers pair unambiguously.

### 7.1. Nested Regions

Example:

~~~java
// @start region="transaction"
beginTransaction();

// @start region="write"
writeRecords();
flush();
// @end region="write"

commitTransaction();
// @end region="transaction"
~~~

In this example:

- `transaction` covers everything from `beginTransaction()` through `commitTransaction()`.
- `write` is a sub-region inside `transaction`.
- `@end region="write"` closes `write`.
- `@end region="transaction"` closes the outer region.

Each region can be referenced independently:

~~~java
{@snippet file="TransactionExample.java" region="transaction"}
~~~

~~~java
{@snippet file="TransactionExample.java" region="write"}
~~~

This lets a single source illustrate both the full transaction flow and the data-writing step on its own.

### 7.2. Using Unnamed `@end`

If opening markers are unnamed, an unnamed `@end` closes the most recently opened unclosed region:

~~~java
// @start
String query = "java";

// @start
int limit = 10;
// @end

System.out.println(query + ": " + limit);
// @end
~~~

With multiple regions, unnamed usage forces readers to track open/close order. Region names clarify structure, especially when multiple contributors edit the source.

When `@end region="name"` carries a name, it closes the region opened with that matching name. When `@end` is unnamed, it closes the nearest region lacking a closing marker.

### 7.3. Overlapping Regions

Region pairs are not restricted to nesting; they can overlap. For overlapping regions, place names on both start and end markers so Javadoc pairs them accurately.

Avoid overlapping regions when simple regions suffice. Clear names and readable structure reduce mistakes when adding, removing, or moving markers.

## 8. Organizing Files in `snippet-files`

The standard layout puts external files in a `snippet-files` directory directly under the package directory containing the source with documentation comments.

Example layout:

~~~text
src/
└── demo/
    ├── SearchApiDoc.java
    └── snippet-files/
        ├── SearchExamples.java
        └── application.properties
~~~

In `SearchApiDoc.java`:

~~~java
/**
 * Search example:
 * {@snippet file="SearchExamples.java" region="basic-search"}
 *
 * Configuration:
 * {@snippet file="application.properties" region="server"}
 */
public class SearchApiDoc {
}
~~~

Javadoc looks up files in the corresponding package's `snippet-files` directory. Above, both external files reside under `src/demo/snippet-files`.

### 8.1. Why Not Put External Files Directly in the Source Package?

`snippet-files` is a directory for documentation assets, not a Java package. It separates example files from package sources and prevents sample files from being mistaken for package classes.

Some build tools automatically scan files inside the source tree. If a build tool mishandles `snippet-files`, place external files in a dedicated directory and pass `--snippet-path`.

### 8.2. Using `--snippet-path`

When external files live outside the default `snippet-files` directory, pass the search root(s) to Javadoc:

~~~text
project/
├── src/
│   └── demo/
│       └── SearchApiDoc.java
└── snippets/
    └── SearchExamples.java
~~~

Command:

~~~bash
javadoc -d docs -sourcepath src --snippet-path snippets demo
~~~

Inside the documentation comment, still reference by relative path:

~~~java
{@snippet file="SearchExamples.java" region="basic-search"}
~~~

`--snippet-path` accepts multiple search directories separated by the OS path separator:

- Windows: semicolon (`;`).
- Linux/macOS: colon (`:`).

Windows example:

~~~powershell
javadoc -d docs -sourcepath src --snippet-path "snippets;shared-snippets" demo
~~~

Linux/macOS example:

~~~bash
javadoc -d docs -sourcepath src --snippet-path "snippets:shared-snippets" demo
~~~

The standard doclet searches the package's `snippet-files` first, then the directories listed in `--snippet-path`.

## 9. When to Use `file` vs. When to Use `class`?

There are two common ways to point to external source:

| Approach | Attribute | Best Suited For |
| --- | --- | --- |
| File reference | `file="SearchExamples.java"` | Java source or text files like properties, XML, HTML. |
| Class reference | `class=SearchExamples` | Java source of a class resolvable by class name. |

Example with `file`:

~~~java
{@snippet file="SearchExamples.java" region="basic-search"}
~~~

Example with `class`:

~~~java
{@snippet class=SearchExamples region="basic-search"}
~~~

When illustrating non-Java files, use `file`. When the source is a Java class and you want to reference it by class name, `class` expresses intent clearly.

External snippets are free from inline snippet restrictions. For instance, an external file can contain `/* ... */` block comments or the character sequence `*/` without prematurely terminating the documentation comment enclosing `{@snippet}`.

## 10. Complete Example: Extracting Multiple Regions from One Java File

Create the layout:

~~~text
src/
└── demo/
    ├── OrderApiDoc.java
    └── snippet-files/
        └── OrderExamples.java
~~~

### 10.1. External File `OrderExamples.java`

~~~java
package demo;

import java.util.List;

public final class OrderExamples {
    private OrderExamples() {
    }

    public static void main(String[] args) {
        // @start region="create-order"
        String orderId = "ORD-1001";
        List<String> items = List.of("book", "pen");
        System.out.println(orderId + ": " + items);
        // @end region="create-order"

        // @start region="validate-order"
        boolean valid = !items.isEmpty() && orderId.startsWith("ORD-");
        if (!valid) {
            throw new IllegalArgumentException("Invalid order");
        }
        // @end region="validate-order"

        // @start region="complete-order"
        System.out.println("Order accepted");
        // @end region="complete-order"
    }
}
~~~

### 10.2. Documentation File `OrderApiDoc.java`

~~~java
package demo;

/**
 * Create an order:
 * {@snippet file="OrderExamples.java" region="create-order"}
 *
 * Validate the order:
 * {@snippet file="OrderExamples.java" region="validate-order"}
 *
 * Complete the order:
 * {@snippet file="OrderExamples.java" region="complete-order"}
 */
public final class OrderApiDoc {
}
~~~

### 10.3. Displayed Content

Snippet `create-order`:

~~~java
String orderId = "ORD-1001";
List<String> items = List.of("book", "pen");
System.out.println(orderId + ": " + items);
~~~

Snippet `validate-order`:

~~~java
boolean valid = !items.isEmpty() && orderId.startsWith("ORD-");
if (!valid) {
    throw new IllegalArgumentException("Invalid order");
}
~~~

Snippet `complete-order`:

~~~java
System.out.println("Order accepted");
~~~

All three segments come from the same external file. `@start`/`@end` markers are hidden. Imports, the class wrapper, and other regions are omitted when each `{@snippet}` selects a specific region.

## 11. Verifying with `javac` and `javadoc`

To verify that regions work properly, check the source file and HTML documentation separately.

### 11.1. Compiling the External File

From the example root directory:

~~~bash
javac -d out src/demo/snippet-files/OrderExamples.java
~~~

If the command succeeds, the external file is a valid Java compilation unit. `@start`/`@end` markers are comments and do not alter Java syntax.

### 11.2. Generating Javadoc

Run:

~~~bash
javadoc -d docs -sourcepath src demo
~~~

Javadoc locates the file under `src/demo/snippet-files` and processes each region referenced in `OrderApiDoc.java`.

### 11.3. Inspecting HTML

Open:

~~~text
docs/demo/OrderApiDoc.html
~~~

Check:

1. The "Create an order" section has only the three lines from region `create-order`.
2. The "Validate the order" section has only the lines from region `validate-order`.
3. The "Complete the order" section has only the status print statement.
4. No `@start` or `@end` marker lines appear in the code blocks.
5. Imports, class wrapper, and out-of-scope regions do not appear.

If Javadoc reports file not found, check `snippet-files` paths or `--snippet-path`. If the desired region fails to extract, check the region name in three places: `@start`, `@end`, and `{@snippet}`'s `region` attribute.

### 11.4. Verifying a Properties File

Given `application.properties`:

~~~properties
# @start region="server"
server.host=localhost
server.port=8080
# @end region="server"
logging.level=INFO
~~~

In Javadoc:

~~~java
{@snippet lang="properties" file="application.properties" region="server"}
~~~

The output contains only the two server properties; the logging line outside the region does not appear.

## 12. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Writing `region="main"` when the file has no marker named `main`. | Region name in the tag does not match any defined region. | Match names exactly across `@start`, `@end`, and `{@snippet}`. |
| Forgetting the `@end` marker. | The region has no clear endpoint. | Add `@end region="..."` for the corresponding region. |
| Using `@end region="other"` to close region `main`. | A closing marker with another name does not close the selected region. | Use the same region name at both ends. |
| Writing `// @start` in a properties file. | Properties files use `#` for comments. | Use `# @start region="..."` and `# @end region="..."`. |
| Placing an external file without configuring search paths. | Javadoc searches only default `snippet-files` and configured paths. | Put the file in the right directory or pass `--snippet-path`. |
| Using an absolute path in the `file` attribute. | External files are referenced relatively under snippet lookup rules. | Use a path relative to `snippet-files` or a `--snippet-path` root. |
| Assuming region markers are ordinary comments. | `@start`/`@end` are markup comments and are stripped from output. | Inspect source and HTML separately. |
| Thinking `region` on `{@snippet}` is the same as `region` on `@highlight`. | One selects displayed content; the other defines a markup action's scope. | Clarify your goal before adding attributes. |
| Creating too many unnamed regions. | Hard to tell which closing marker pairs with which opening marker. | Give regions clear names. |
| Creating overlapping regions without names. | Relationships between marker pairs cannot be determined unambiguously. | Use distinct names for each start/end pair. |
| Including the whole external file when only a fragment is needed. | Without `region`, the entire file is selected. | Mark a region and add `region` to `{@snippet}`. |
| Editing source and forgetting to rebuild Javadoc. | Existing HTML still reflects the previous run. | Re-run `javadoc` and inspect the new HTML. |

## 13. Self-Check Exercises

### Exercise 1 — Selecting One Specific Region

External file:

~~~java
// @start region="request"
var request = HttpRequest.newBuilder(uri).GET().build();
// @end region="request"

// @start region="response"
var response = client.send(request, BodyHandlers.ofString());
// @end region="response"
~~~

To display only the request-building part, what tag do you write?

**Answer:**

~~~java
{@snippet file="HttpExamples.java" region="request"}
~~~

### Exercise 2 — Why Do Markers Not Appear?

An external file has:

~~~java
// @start region="main"
System.out.println("Hello");
// @end region="main"
~~~

Why does the snippet omit the two marker lines?

**Answer:** They are markup comments defining region boundaries. Javadoc processes markers when extracting the snippet and strips markup comments from rendered content.

### Exercise 3 — Fixing a Properties File

The fragment below uses wrong comment syntax:

~~~properties
// @start region="server"
server.host=localhost
// @end region="server"
~~~

**Answer:**

~~~properties
# @start region="server"
server.host=localhost
# @end region="server"
~~~

### Exercise 4 — Picking the Right Directory

A documentation file belongs to package `demo` at `src/demo/ApiDoc.java`. Where should default snippet files be placed?

**Answer:** Inside `src/demo/snippet-files/`. For example, `src/demo/snippet-files/ApiExamples.java` is referenced via `{@snippet file="ApiExamples.java" region="main"}`.

### Exercise 5 — Distinguishing Two `region` Attributes

Do `{@snippet file="Example.java" region="request"}` and `@highlight region="request"` have the same purpose?

**Answer:** No. The attribute on `{@snippet}` selects the region included in documentation. The attribute on `@highlight` defines the scope over which highlighting applies.

### Exercise 6 — One File, Multiple Snippets

An external file has two regions `setup` and `cleanup`. Can both regions be referenced in the same documentation comment?

**Answer:** Yes. Write two separate `{@snippet}` tags, each pointing to the same file with a different `region` value.

## Summary

- `@start region="name"` and `@end region="name"` mark a named region in an external file.
- `{@snippet file="..." region="name"}` includes only content inside the selected region in documentation.
- Region markers are markup comments and do not appear in the HTML code block; ordinary comments inside the region can still be kept.
- One external file can hold multiple regions for reuse across many snippets.
- Use `snippet-files` under the doc-comment package or configure `--snippet-path` when files live in a separate directory.
- Java uses `//` and properties files use `#`; markers must follow the source format's comment syntax.
- Regions can nest or overlap. Clear naming simplifies marker pairing and maintenance.
- `region` on `{@snippet}` selects displayed content; `region` on a markup action defines formatting/replacement/linking scope.
- Check Java files with `javac` and HTML output with `javadoc` to validate both source and extracted content.

## Official References

1. [Oracle — JavaDoc Documentation Comment Specification, JDK 27, section External snippets and Regions](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html#snippet): `file`, `class`, `region` attributes, `@start`/`@end` markers, and `snippet-files` lookup.
2. [Oracle — JavaDoc Guide: Snippets, JDK 26, section External Snippets](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html): organizing `snippet-files`, `--snippet-path`, named regions, and non-Java files.
3. [Oracle — The javadoc Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): `--snippet-path` option and path separator rules.
4. [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): `{@snippet}` design introduced in Java 18.

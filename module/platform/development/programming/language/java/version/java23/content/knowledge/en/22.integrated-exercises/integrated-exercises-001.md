# Writing and Generating API Documentation with Javadoc Markdown

Since JDK 23, Javadoc supports writing API documentation in Markdown directly inside Java source code. Instead of relying solely on `/** ... */` comments containing HTML and Javadoc tags, you can use multi-line comments starting with `///`, writing headings, lists, tables, links, and code blocks in Markdown. The Standard Doclet converts that content into HTML along with links to classes, methods, and fields in the API.

This feature was standardized in **JEP 467: Markdown Documentation Comments**, officially released in JDK 23. On JDK 23 and later, it is a stable feature and does not require `--enable-preview`. The examples and hands-on commands in this lesson use JDK 27; when a project targets JDK 23, you can run Javadoc with JDK 23 or use a newer JDK with `--release 23`.

## 1. Scope of Javadoc Markdown

Javadoc still has two kinds of documentation comments:

| Comment kind | Syntax | Interpretation |
| --- | --- | --- |
| Traditional documentation comment | `/** ... */` | HTML, Javadoc inline tags, and block tags |
| Markdown documentation comment | Consecutive lines starting with `///` | CommonMark, necessary HTML, Javadoc inline tags, and block tags |

Both styles can coexist in the same source file. Existing `/** ... */` comments continue to be processed as before; the JDK does not automatically convert them to Markdown. Markdown is supported by the default Standard Doclet. A custom doclet may interpret documentation comments according to its own rules, so do not assume every doclet renders Markdown the same way the Standard Doclet does.

Javadoc Markdown is not a preview feature of the Java language. It is a capability of the Javadoc tool and the Standard Doclet, supported since JDK 23. You do not need to enable preview features when compiling or generating documentation.

## 2. Syntax of `///` Comments

A Markdown documentation comment is a sequence of consecutive lines, each beginning with three forward slashes `///`, optionally preceded by whitespace:

```java
package com.example.hello;

/// A program demonstrating documentation comments written in Markdown.
///
/// You can use **bold**, *italic*, `code`, and lists:
///
/// - First item
/// - Second item
public class HelloApi {
}
```

Javadoc strips leading whitespace and the first three `/` characters, then normalizes common indentation. Remaining indentation whitespace and trailing whitespace are preserved because they may be significant in code blocks or hard line breaks.

### Rules for Blank Lines and Placement

- The `///` lines belonging to the same documentation comment must be contiguous. Do not insert `//` comments or other comments in between.
- To create a blank line inside a comment, write a line containing only `///`.
- An actual blank line without `///` terminates the documentation comment. If another group of `///` lines follows, only the group closest to the declaration is used as documentation for that declaration.
- The comment must be placed immediately before the declaration it describes, before any annotations, modifiers, or declaration keywords.
- A declaration receives only one documentation comment; if multiple comments precede it, the one closest to the declaration is used.

Valid example:

```java
/// API description applied to the class below.
///
/// The second `///` line creates a new paragraph.
@Deprecated
public class LegacyOrderApi {
}
```

Invalid example:

```java
/// This comment is terminated by an actual blank line.

/// Only this second comment is attached to the declaration below.
public class OrderApi {
}
```

If a comment appears in the wrong position or is not attached to a declaration, you can use `javac -Xlint:dangling-doc-comments` to find documentation comments that are ignored.

## 3. Markdown, HTML, and Javadoc Tags

The Standard Doclet supports CommonMark in `///` comments, along with several extensions for API documentation:

| Element | Syntax in `///` |
| --- | --- |
| Headings | `#`, `##`, `###` |
| Bold/italic | `**bold**`, `*italic*` |
| Inline code | `` `Order` `` |
| Lists | `- item` or `1. item` |
| Code blocks | Fenced blocks with three backticks or three tildes |
| Simple tables | GitHub Flavored Markdown pipe tables |
| Web links | `[JDK 27](https://docs.oracle.com/en/java/javase/27/)` |
| Java API links | `[Order]`, `[#findById(String)]` |
| HTML | Inline HTML or HTML blocks when Markdown does not cover the need |

Markdown headings should start from `#` and increase progressively (`##`, `###`). The Standard Doclet automatically adjusts heading levels to fit the declaration's position in the generated HTML page.

### Markdown Tables and HTML Tables

Simple pipe tables are supported:

```java
/// | Component | Description |
/// | --- | --- |
/// | `id` | Order ID |
/// | `amount` | Order amount |
/// | `createdAt` | Creation timestamp |
```

Pipe tables do not support captions or certain accessibility features. If a table needs a caption or complex header structure, use an HTML table:

```java
/// <table>
///   <caption>Order fields</caption>
///   <thead>
///     <tr><th scope="col">Field</th><th scope="col">Meaning</th></tr>
///   </thead>
///   <tbody>
///     <tr><th scope="row">id</th><td>Order ID</td></tr>
///     <tr><th scope="row">amount</th><td>Order amount</td></tr>
///   </tbody>
/// </table>
```

HTML inside a Markdown comment is raw HTML. In particular, Markdown syntax is not interpreted inside an HTML block; close the HTML block before resuming Markdown. HTML should conform to HTML5. DocLint can detect some common HTML mistakes, but it does not replace an HTML conformance validator.

### Distinguishing Markdown from HTML in Comments

```java
/// **This is Markdown bold.**
///
/// This is a link to [Order].
///
/// <span class="api-note">This is inline HTML.</span>
```

In a traditional `/** ... */` comment, `**` markers do not turn into bold text because that comment is interpreted using traditional HTML/Javadoc rules. To make text bold in a traditional comment, use `<strong>...</strong>`. In `///` comments, prefer Markdown for common structures and use HTML only when you need structures that Markdown does not support well.

## 4. Linking to Classes, Methods, and Fields

A useful feature of Javadoc Markdown is the ability to write reference links that look like Markdown but target a Java program element. When the label inside square brackets matches a valid reference, the Standard Doclet generates a link to the corresponding API page.

```java
/// Uses [Order] to represent an order.
///
/// You can read the order ID via [Order#id()] and the amount via [Order#amount()].
///
/// The service for creating orders is provided by [OrderService].
```

Common forms:

| Syntax | Result |
| --- | --- |
| `[Order]` | Link to class `Order`, displayed with the element name as the label |
| `[Order#amount()]` | Link to method `amount()` |
| `[the order amount][Order#amount()]` | Link to method with a custom label |
| `[Order#id()][]` | Collapsed reference link form |
| `[java.base/]` | Link to module `java.base` |
| `[java.util]` | Link to package `java.util` |

Links within the same API are resolved based on declarations, imports, and the scope of the source file. When a method is overloaded, specify the parameter type list, such as `[#find(String)]` or `[OrderService#create(String, BigDecimal)]`. If a reference contains an array parameter, escape the square brackets according to Markdown rules, for example `[String#copyValueOf(char\[\])]`.

To link to a heading or custom anchor in an API page, use `##` before the fragment, such as `[identifier rules][OrderService##validation-rules]`. Regular Markdown links can be used for external URLs:

```java
/// See [JEP 467](https://openjdk.org/jeps/467) for the background of this feature.
```

If you do not want the link label rendered in monospace font, use a custom label `[an order][Order]` or the inline tag `{@linkplain Order an order}`. The `[Order]` form is equivalent to `{@link Order}`.

## 5. Block Tags and Inline Tags

Markdown documentation comments still support standard Javadoc tags. Block tags must appear at the beginning of a line (after `///`), while inline tags appear within text content.

| Group | Tag | Purpose |
| --- | --- | --- |
| Block | `@param` | Describe a parameter or type parameter |
| Block | `@return` | Describe the return value |
| Block | `@throws` | Describe an exception that may be thrown |
| Block | `@since` | API version in which the element was introduced |
| Block | `@see` | Add a reference entry |
| Block | `@deprecated` | Explain a deprecated API |
| Inline | `{@link ...}` | API link with default or custom label |
| Inline | `{@linkplain ...}` | API link with plain-text label |
| Inline | `{@code ...}` | Render literal code |
| Inline | `{@snippet ...}` | Embed a code snippet supporting formatting and markup |
| Inline | `{@inheritDoc}` | Inherit documentation from an overridden method |
| Inline | `{@summary ...}` | Explicitly specify the API summary |

Block tags example:

```java
/// Creates a new order from an identifier and an amount.
///
/// @param id order ID, must not be blank
/// @param amount amount, must be greater than 0
/// @return the newly created order
/// @throws IllegalArgumentException if the ID already exists or the amount is invalid
/// @throws NullPointerException if a required parameter is `null`
public Order create(String id, BigDecimal amount) { ... }
```

For generic methods, a type parameter must be written in angle brackets, for example `@param <T> the element type`. Do not confuse a type parameter with a regular method parameter.

Inline tags example:

```java
/// Method equivalent to {@link #findById(String)}.
///
/// Returns {@code Optional<Order>}.
```

In Markdown comments, `@param`, `@return`, and `{@link ...}` are still recognized as Javadoc tags. However, tag sequences inside a code span or fenced/indented code block are treated as literal text and are not processed as tags:

```java
/// Note: `{@link Order}` is an example of inline tag syntax.
///
/// ```java
/// // @Override here is an annotation in sample code.
/// @Override
/// public String toString() { ... }
/// ```
```

If you want to start a text line with `@` without creating a block tag, use the HTML entity `&#064;` or place it in a code span. For deprecated APIs, a Markdown comment still needs the `@Deprecated` annotation on the declaration; the `@deprecated` tag provides the explanation and replacement guidance.

## 6. Code Blocks and `{@snippet}`

There are two common ways to include code in documentation:

1. Markdown fenced code blocks: simple and well-suited for illustrative examples.
2. Javadoc `{@snippet}`: supports syntax highlighting, external snippets, regions, and markup to highlight or link to other APIs.

Fenced code block example:

```java
/// Example of using the service:
///
/// ```java
/// OrderService service = new OrderService();
/// Order order = service.create("ORD-42", new BigDecimal("125.50"));
/// System.out.println(order.id());
/// ```
```

Inline snippet tag example:

```java
/// {@snippet lang="java" :
/// OrderService service = new OrderService();
/// Order order = service.create("ORD-42", new BigDecimal("125.50"));
/// System.out.println(order.id());
/// }
```

The inline snippet content is everything after the `:` and the first newline up to the closing `}` of the tag. A snippet can specify `lang="java"` to identify the language. For long or reusable examples, place the code in a separate file under the `snippet-files` directory following the package hierarchy and reference it with `{@snippet file="..."}`. If the file is outside the default directory, pass the search path with `--snippet-path`.

Snippets support markup comments in code such as `// @highlight`, `// @start region=...`, `// @end`, and `// @link`. Markup comments control how the code is displayed in HTML and do not appear as regular code. When using external snippets, you can keep a complete compilable/testable source file for other tools and select a region to include in the documentation.

Do not treat a code block or snippet as proof that the code actually runs. If an example is critical to the API contract, put the example in separate source/test code and verify it in the project build.

## 7. Integrated Exercise: Building an Order Management API

In this exercise, create a small API consisting of `Order` and `OrderService`. The goal is to document the package, classes, constructors, and methods; use Markdown links, tables, block tags, and code snippets; then generate HTML and fix DocLint issues.

### 7.1. Source Structure

Create the following files:

```text
src/main/java/
└── com/example/orders/
    ├── package-info.java
    ├── Order.java
    └── OrderService.java
```

### 7.2. Package Documentation in Markdown

File `src/main/java/com/example/orders/package-info.java`:

```java
/// Provides an API for creating and looking up orders.
///
/// The primary types of this package are [com.example.orders.Order] and
/// [com.example.orders.OrderService].
/// The service returns immutable order objects so callers can safely use
/// them in subsequent processing steps.
package com.example.orders;
```

`package-info.java` is the standard location for package documentation and package annotations. This approach is preferable to `package.html`, which remains supported only for historical compatibility.

### 7.3. Writing the Order Class

File `src/main/java/com/example/orders/Order.java`:

```java
package com.example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

/// Represents an immutable accepted order.
///
/// Each order has an identifier, a positive amount, and a creation timestamp.
/// The amount uses [BigDecimal] to avoid binary representation errors of `double`.
///
/// | Accessor | Meaning |
/// | --- | --- |
/// | [#id()] | Order identifier |
/// | [#amount()] | Order amount |
/// | [#createdAt()] | Order creation timestamp |
///
/// Use [OrderService] to create new orders.
///
/// @see OrderService
/// @since 1.0
public final class Order {
    private final String id;
    private final BigDecimal amount;
    private final Instant createdAt;

    /// Creates an immutable order value.
    ///
    /// @param id order ID, must not be null or blank
    /// @param amount amount, must be greater than 0
    /// @param createdAt order creation timestamp
    /// @throws NullPointerException if any parameter is `null`
    /// @throws IllegalArgumentException if the ID is blank or the amount is non-positive
    public Order(String id, BigDecimal amount, Instant createdAt) {
        this.id = Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }

        this.amount = Objects.requireNonNull(amount, "amount");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    /// Returns the order identifier.
    ///
    /// @return order ID
    public String id() {
        return id;
    }

    /// Returns the order amount.
    ///
    /// @return positive amount stored as [BigDecimal]
    public BigDecimal amount() {
        return amount;
    }

    /// Returns the order creation timestamp.
    ///
    /// @return creation timestamp as [Instant]
    public Instant createdAt() {
        return createdAt;
    }
}
```

Key points to observe:

- The class comment has a summary sentence, description, and Markdown table.
- `[BigDecimal]`, `[Instant]`, `[OrderService]`, and the accessor links are resolved by the Standard Doclet into API links.
- The constructor has `@param` tags for all three parameters and `@throws` tags for error cases.
- Every public method has a description and an `@return` tag.

### 7.4. Writing the OrderService Class

File `src/main/java/com/example/orders/OrderService.java`:

```java
package com.example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

/// Creates and looks up orders in memory.
///
/// The service stores orders by identifier. Returned objects are immutable [Order]
/// instances. After creation, callers can retrieve an order with
/// [#findById(String)].
///
/// ## Example
///
/// {@snippet lang="java" :
/// OrderService service = new OrderService();
/// Order order = service.create("ORD-42", new BigDecimal("125.50"));
/// System.out.println(order.id());
/// }
///
/// @see Order
/// @since 1.0
public final class OrderService {
    private final Map<String, Order> orders = new ConcurrentHashMap<>();

    /// Creates a new service with an empty order store.
    public OrderService() {
    }

    /// Creates and stores a new order.
    ///
    /// The order ID must be unique. The amount must be greater than 0. The created
    /// order can be queried using [#findById(String)].
    ///
    /// @param id unique order identifier
    /// @param amount amount, must be greater than 0
    /// @return the newly created and stored order
    /// @throws NullPointerException if `id` or `amount` is `null`
    /// @throws IllegalArgumentException if the ID is blank, the amount is non-positive,
    ///         or the ID already exists
    public Order create(String id, BigDecimal amount) {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }

        Objects.requireNonNull(amount, "amount");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        Order order = new Order(id, amount, Instant.now());
        if (orders.putIfAbsent(id, order) != null) {
            throw new IllegalArgumentException("order id already exists: " + id);
        }
        return order;
    }

    /// Finds an order by its identifier.
    ///
    /// @param id order ID to look up
    /// @return an `Optional` containing the order if found, otherwise empty
    /// @throws NullPointerException if `id` is `null`
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(Objects.requireNonNull(id, "id")));
    }
}
```

This example illustrates a small API, not a production storage design. The focus is on API documentation: describing behavior, input preconditions, return values, exceptions, and links between declarations.

## 8. Checking the JDK and Javadoc Tool

Before generating documentation, verify that `java`, `javac`, and `javadoc` come from the same JDK. On Windows PowerShell:

```powershell
Get-Command java, javac, javadoc | Select-Object Name, Source
java --version
javac --version
javadoc --version
```

Javadoc Markdown requires JDK 23 or later. If `java` is JDK 27 but `javadoc` comes from an older JDK in `PATH`, the command may fail to recognize `///` as a Markdown documentation comment. Fix `PATH` or invoke `javadoc.exe` directly from the proper JDK.

## 9. Compiling and Generating API HTML

Create output directories:

```powershell
New-Item -ItemType Directory -Force .\build\classes, .\build\apidocs | Out-Null
```

Compile the sources using JDK 27:

```powershell
$javaSources = Get-ChildItem .\src\main\java -Recurse -Filter *.java |
    ForEach-Object { $_.FullName }

javac --release 27 -encoding UTF-8 -d .\build\classes $javaSources
```

Then run Javadoc for the package and its subpackages:

```powershell
javadoc --release 27 `
    -d .\build\apidocs `
    -sourcepath .\src\main\java `
    -subpackages com.example.orders `
    -encoding UTF-8 `
    -docencoding UTF-8 `
    -Xdoclint:all `
    -Werror `
    -notimestamp
```

Option meanings:

| Option | Meaning |
| --- | --- |
| `--release 27` | Use Java 27 API and source level; change to `23` if the library targets Java 23 |
| `-d` | Destination directory for generated HTML |
| `-sourcepath` | Root directory containing package sources |
| `-subpackages` | Generate documentation for the specified package and its subpackages |
| `-encoding UTF-8` | Source file encoding |
| `-docencoding UTF-8` | Output HTML file encoding |
| `-Xdoclint:all` | Enable all DocLint check groups |
| `-Werror` | Treat warnings as errors so the build fails if any warning remains |
| `-notimestamp` | Omit timestamps from output to make build artifacts easier to compare |

Javadoc also supports passing source files directly instead of `-subpackages`. For modules or multi-package projects, use `-sourcepath`, `-subpackages`, `--module-source-path`, or `--module` depending on the actual source layout.

In a single invocation, use `-encoding` for source files and choose one output option, either `-docencoding` or `-charset`; do not pass both output options simultaneously. The example above uses `-docencoding UTF-8` to write HTML in UTF-8.

If the API targets Java 23, you can run the same JDK 27 tool while changing `--release 27` to `--release 23`. This checks sources and APIs against Java 23 compatibility while using the newer Javadoc tool.

### Linking to External Library Documentation

Links to the Java platform API are usually generated by the Standard Doclet by default. For third-party libraries, use `-link` to point to the root directory of generated Javadoc documentation:

```text
javadoc -link <external-javadoc-root-URL> ...
```

The linked directory must contain `element-list` or `package-list`. If the build machine cannot access external documentation over the network, use `-linkoffline` with the target URL and a local directory containing the corresponding package/module list. Do not pass a URL to a single class HTML page instead of the documentation root directory.

## 10. Inspecting the Generated HTML

After a successful run, the output structure typically looks like:

```text
build/apidocs/
├── index.html
├── element-list
├── help-doc.html
├── index-all.html
└── com/example/orders/
    ├── package-summary.html
    ├── Order.html
    └── OrderService.html
```

List the HTML files:

```powershell
Get-ChildItem .\build\apidocs -Recurse -Filter *.html |
    Select-Object -ExpandProperty FullName
```

Search for content and links in an API page:

```powershell
Select-String `
    -Path .\build\apidocs\com\example\orders\OrderService.html `
    -Pattern 'Creates and stores', 'findById', 'Order.html'
```

Open the documentation in a browser:

```powershell
Start-Process .\build\apidocs\index.html
```

When reviewing the pages, verify:

- The class/method summary displays the first sentence accurately.
- Headings and paragraphs do not run together.
- Tables, lists, code blocks, and inline code render properly.
- Links `[Order]`, `[Order#amount()]`, and `[#findById(String)]` point to the right declarations.
- The Parameters, Returns, and Throws sections appear with appropriate content.
- Code snippets are displayed, with syntax highlighting if enabled in the output.
- No raw HTML is accidentally rendered as plain text.

Do not rely solely on Javadoc exiting with code 0. An external link may have a broken URL, CSS may make content hard to read, or HTML may still fail accessibility checks even when DocLint reports no errors.

## 11. Using DocLint to Find and Fix Errors

DocLint is a built-in documentation comment checker in `javadoc` and `javac`. Javadoc enables recommended checks by default; you can explicitly pass `-Xdoclint:all` to request all check groups.

| Group | Detections |
| --- | --- |
| `accessibility` | Accessibility issues, such as images missing `alt` or HTML tables missing captions |
| `html` | Malformed HTML, missing closing tags, or invalid block/inline nesting |
| `missing` | Missing documentation comments or missing tags such as `@param` or `@return` |
| `reference` | Links to non-existent Java elements or incorrect parameter names in tags |
| `syntax` | Invalid tag syntax, or unescaped `<`, `>`, `&` characters |

### Scenario 1: Link to a Non-Existent Class

Suppose `OrderService` contains a typo:

```java
/// Returns a newly created [Ordre].
```

`Ordre` is not a declaration in the API. DocLint's `reference` group will report that the reference cannot be found. Fix it to:

```java
/// Returns a newly created [Order].
```

### Scenario 2: Link to a Method with the Wrong Name or Signature

If you write `[#findOrder(String)]` when the actual declaration is `findById(String)`, DocLint cannot resolve the reference. Fix it to:

```java
/// Can be queried with [#findById(String)].
```

For overloaded methods, include enough parameter types for Javadoc to identify the exact declaration. If linking to a method with an array parameter, escape `[` and `]` inside the reference according to Markdown rules.

### Scenario 3: `@param` Name Does Not Match the Declaration

Suppose a method accepts parameter `id` but the comment says `@param orderId`. DocLint can report that the tag describes a non-existent parameter and that parameter `id` is undocumented.

```java
/// @param id order ID to look up
```

The name in `@param` must match the parameter name in the declaration exactly. For generic methods, write `@param <T>` for the type parameter.

### Scenario 4: Invalid HTML

The following example is missing a closing tag:

```java
/// <strong>Important: the amount must be positive.
```

Fix it by closing the tag or switching to Markdown:

```java
/// **Important:** the amount must be positive.
```

If using an HTML table, add `<caption>` and appropriate `<thead>`, `<tbody>`, and `<th scope="...">` structure to improve accessibility.

### Scenario 5: Special Characters or Misplaced Tags

In an HTML context, `&` must be escaped if it does not begin a valid HTML entity. To display less-than/greater-than signs as literal text, use a code span or `{@code ...}`. Do not place `@param` in the middle of a sentence; block tags must start at the beginning of a line. To show `@Override` in prose, place it inside a code span or fenced code block.

### Re-running After Fixes

Run the same command to verify the documentation has zero warnings:

```powershell
javadoc --release 27 `
    -d .\build\apidocs `
    -sourcepath .\src\main\java `
    -subpackages com.example.orders `
    -encoding UTF-8 `
    -docencoding UTF-8 `
    -Xdoclint:all `
    -Werror `
    -notimestamp
```

Do not use `-Xdoclint:none` just to make the build green. If a check group truly does not apply to a specific package, intentionally scope it with `-Xdoclint/package:` and document the reason in the build configuration.

DocLint reports the location and category of errors so developers can fix the source; it does not rewrite comments automatically. DocLint is also not a full HTML validator and does not verify that all external URLs are reachable. Once DocLint is clean, still open the generated HTML and run appropriate HTML/link validation tools when documentation quality requires it.

## 12. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Markdown displays literal `**` | Comment uses `/** ... */` | Use `///` for Markdown; or use HTML in traditional comments |
| Only the last part of a comment is generated | An actual blank line or another comment splits the `///` group | Use `///` on every line, including blank lines |
| Javadoc does not recognize `///` | Running Javadoc/JDK earlier than Java 23 or picking up the wrong executable on `PATH` | Check `javadoc --version` and use JDK 23+ |
| Link `[Type]` reports not found | Misspelled name, missing source/class on sourcepath/classpath, or wrong method signature | Check declaration, imports, `-sourcepath`, `-classpath`, and reference |
| `@param` tag reported as invalid | Tag name does not match parameter or type parameter | Compare directly against the declaration and fix the tag name |
| Markdown does not render inside an HTML block | CommonMark is not applied inside raw HTML blocks | Write Markdown outside HTML blocks or use pure HTML inside the block |
| Code tags in examples are processed as Javadoc | Tag appears outside a code span or fenced block | Put the example in backticks or a fenced code block |
| Table fails accessibility checks | Pipe tables do not support captions | Use an HTML table with a caption and appropriate headers |
| Build reports warnings even though HTML is generated | DocLint found errors or missing information | Fix the comments; do not disable DocLint to hide errors |
| External link fails to open | Wrong URL, external docs changed versions, or missing external link metadata | Verify the URL; pass the proper documentation root directory to `-link`/`-linkoffline` |

## 13. Standalone Markdown Documents in Javadoc

Beyond `///` comments attached to declarations, the Standard Doclet also supports Markdown files inside a package's `doc-files` directory. For example:

```text
src/main/java/com/example/orders/
├── Order.java
├── OrderService.java
└── doc-files/
    └── order-lifecycle.md
```

The `order-lifecycle.md` file is processed like Markdown documentation comment content. You can link to it from package or class documentation using an appropriate relative path. Additionally, the `-overview` option accepts `.md` files to generate content for the overview page:

```powershell
javadoc --release 27 `
    -overview .\docs\overview.md `
    -doctitle "Order API" `
    -d .\build\apidocs `
    -sourcepath .\src\main\java `
    -subpackages com.example.orders
```

Here, the contents of the Markdown file become the overview page content; the page title can be set with `-doctitle`. This provides a way to include extended guides, business workflow examples, or usage notes alongside documentation attached directly to API declarations.

## 14. Exercise Completion Checklist

1. Create `package-info.java`, `Order.java`, and `OrderService.java` in the proper package.
2. Write all documentation comments using `///` and keep comment lines contiguous.
3. Use Markdown headings, paragraphs, lists, tables, and fenced code blocks.
4. Use reference links to classes, methods, and accessors within the same API.
5. Use `@param`, `@return`, `@throws`, `@see`, and `@since` on appropriate declarations.
6. Add at least one `{@snippet}` demonstrating how to call the API.
7. Confirm `java`, `javac`, and `javadoc` all belong to the same JDK 23 or later installation.
8. Compile the sources using `javac` with the appropriate `--release`.
9. Generate HTML using `javadoc` with `-Xdoclint:all` and `-Werror`.
10. Intentionally introduce a broken reference, observe the DocLint error, fix it, and re-run.
11. Open `index.html` and verify package/class/method pages, code snippets, and links.
12. Validate generated HTML and links with suitable tools if publishing the documentation publicly.

## 15. Feature Status and References

| Component | Status |
| --- | --- |
| Markdown documentation comments `///` | Stable since JDK 23 per JEP 467 |
| Traditional documentation comments `/** ... */` | Still supported; content uses HTML/Javadoc tags |
| Standard Doclet Markdown | CommonMark combined with Javadoc tags and links to program elements |
| `{@snippet}` | Stable Javadoc API since JDK 18; usable inside Markdown documentation comments |
| DocLint | Built into `javadoc`/`javac`; not a full HTML validator |
| `--enable-preview` | Not required for Javadoc Markdown |

- [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — goals and scope of the feature released in JDK 23.
- [JavaDoc Guide — JDK 27](https://docs.oracle.com/en/java/javase/27/javadoc/index.html) — Javadoc tool documentation; Chapter 4 covers Markdown in Documentation Comments.
- [JavaDoc Documentation Comment Specification — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) — comment structure, references, tags, snippets, and Standard Doclet rules.
- [The `javadoc` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — `--release`, `-d`, `-sourcepath`, `-subpackages`, `-link`, `-Werror`, `-Xdoclint`, and DocLint groups.
- [JavaDoc Tool — JavaDoc Guide JDK 27](https://docs.oracle.com/en/java/javase/27/javadoc/javadoc-tool.html) — Standard Doclet, HTML output, snippets, and DocLint.
- [Significant Changes in JDK 23](https://docs.oracle.com/en/java/javase/23/migrate/significant-changes-jdk-release.html) — confirms Javadoc documentation comments can be written in Markdown starting in JDK 23.

Javadoc Markdown makes API documentation readable directly in source code while preserving semantic links to Java declarations. Use `///` for Markdown content, keep Javadoc tags to specify API contracts, generate HTML with JDK 23 or later, run strict DocLint checks, and inspect the final HTML pages before publishing.

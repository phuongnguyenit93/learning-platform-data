# Javadoc, Markdown Doc Comments, and API Documentation Checking

In Java 27, **API documentation is part of the software contract**. Consumers of a library need to know what parameters a method accepts, what it returns, whether it accepts **null**, when it throws exceptions, whether it performs I/O, and whether results can be shared across threads.

The **javadoc** tool included in the JDK generates HTML documentation from Java source code and **documentation comments**. Current Java supports both traditional **`/** ... */`** comments and **Markdown documentation comments** written with consecutive **`///`** lines (introduced in JDK 23 and still applicable in JDK 27). The tool also includes **DocLint** to catch many errors in tags, references, HTML structure, and missing documentation.

This lesson belongs to the **Builds and Dependency Management** chapter of the **Java 27 and Related Knowledge** course. It focuses on building API documentation that is **generable, checkable, and released alongside library versions**, using only capabilities applicable today.

Learning objectives:

1. Write valid traditional Javadoc and Markdown **`///`** syntax.
2. Effectively use descriptions, parameter tags, return values, exceptions, and API links.
3. Understand how **`{@snippet}`**, **`{@inheritDoc}`**, and package/module docs work.
4. Generate documentation via javadoc CLI, Maven, and Gradle.
5. Enable DocLint and warning-as-error policies in CI.
6. Recognize the limits of automated checks: documentation building cleanly does not prove business correctness.

## 1. Why Does Javadoc Belong in the Build Process?

Java code can compile cleanly yet expose an API that is hard to use:

~~~java
public int retry(int attempts) {
    return attempts;
}
~~~

The signature above does not state whether **attempts** is total attempts or retry attempts, whether negative numbers are allowed, or what the return value represents.

Good documentation describes **observable behavior** rather than simply repeating the method name:

~~~java
/// Returns the maximum retry limit after validating bounds.
///
/// A value of 0 means no retries are performed.
///
/// @param attempts permitted retry count, from 0 to 10
/// @return accepted retry count
/// @throws IllegalArgumentException if attempts is outside 0..10
public static int retryLimit(int attempts) {
    if (attempts < 0 || attempts > 10) {
        throw new IllegalArgumentException("Invalid retry count");
    }
    return attempts;
}
~~~

The documentation above clarifies the conditions callers can rely on. Whenever an implementation changes its contract, **Javadoc must be updated alongside the code**.

A release pipeline should verify:

- Code compiles against the target JDK/toolchain.
- HTML documentation generates cleanly.
- Javadoc tags and internal links are valid.
- No new warnings violate policy.
- Public examples match current API signatures.
- Documentation artifacts are tagged with the exact library version.

Javadoc does not replace unit tests, yet serves as a valuable **quality gate** in the build.

## 2. Distinguishing Ordinary Comments from Documentation Comments

Three comment forms have different meanings:

~~~java
// Note for code readers; not Javadoc.
public void refresh() {}

/* Regular block comment; also not Javadoc. */
public void rebuild() {}

/**
 * Traditional documentation comment.
 */
public void validate() {}

/// Markdown documentation comment.
public void publish() {}
~~~

A documentation comment must be placed **immediately before the declaration**, ahead of annotations, modifiers, or the rest of the declaration.

~~~java
/// Returns a string representation of the object.
@Override
public String toString() {
    return "Example";
}
~~~

If a comment appears after a declaration has started, it can be ignored. If multiple documentation comments precede the same declaration, the tool uses the one closest to the declaration per the specification; **it does not concatenate separate comments**.

A single source file may contain both traditional and Markdown styles, though each declaration should have **one clear comment**.

## 3. Traditional `/** ... */` Comments

The long-standing Javadoc format remains fully supported in Java 27:

~~~java
/**
 * Normalizes a user name.
 *
 * <p>Strips leading and trailing whitespace using String.strip().
 *
 * @param name input name, must not be null
 * @return normalized name
 * @throws NullPointerException if name is null
 * @throws IllegalArgumentException if the normalized name is empty
 */
public static String normalizeName(String name) {
    String result = java.util.Objects.requireNonNull(name).strip();
    if (result.isEmpty()) {
        throw new IllegalArgumentException("empty name");
    }
    return result;
}
~~~

Components:

- Main description at the top of the comment.
- Explanatory paragraphs using text/HTML.
- **@param** for parameters.
- **@return** for return values.
- **@throws** for error conditions meaningful to callers.

In traditional comments, HTML can be used for paragraphs, tables, and other elements. However, verbose HTML syntax can reduce readability, especially when embedding multi-line code blocks.

A block comment **cannot contain the comment-closing sequence** inside its body without breaking the comment structure. The Markdown `///` form avoids this restriction and makes writing examples more direct.

**There is no need to convert all legacy comments to `///`** if traditional documentation is already clear and working well.

## 4. Markdown Documentation Comments with `///`

Since **JDK 23**, the standard doclet supports consecutive lines starting with three forward slashes:

~~~java
/// Normalizes a user name.
///
/// Strips leading and trailing whitespace using [String#strip()].
///
/// @param name non-null name
/// @return normalized name
/// @throws NullPointerException if name is null
/// @throws IllegalArgumentException if the result is empty
public static String normalizeName(String name) {
    String result = java.util.Objects.requireNonNull(name).strip();
    if (result.isEmpty()) {
        throw new IllegalArgumentException("empty name");
    }
    return result;
}
~~~

This form is a **Java documentation comment with Markdown content**, not an external Markdown file. The standard doclet processes `///` lines, Markdown content, and JavaDoc tags to generate HTML.

### Blank Lines Must Start with `///`

Correct:

~~~java
/// Summary sentence.
///
/// A second explanatory paragraph.
public void run() {}
~~~

Wrong if intended as one merged comment:

~~~java
/// First paragraph gets detached.

/// Only the second paragraph belongs to the comment closest to the declaration.
public void run() {}
~~~

A completely blank line without **`///`** splits the documentation comments. The preceding part can become a **dangling doc comment** and is not attached to the declaration.

**Rule:** every line of a Markdown documentation comment, including blank separator lines between paragraphs, has the **`///`** prefix.

### Do Not Use `//` When Writing Javadoc

A `//` comment remains an ordinary Java comment. Only three slashes are recognized as Markdown documentation comment syntax here.

## 5. Which Markdown Features Can Be Used?

The Java 27 standard doclet supports **CommonMark**, JavaDoc-specific extensions, and **simple GFM pipe tables**.

Example:

~~~java
/// Formats a string for display.
///
/// **Rules:**
///
/// - Result is never `null`.
/// - Strips leading and trailing whitespace.
/// - Preserves letter casing.
///
/// | Input | Output |
/// | --- | --- |
/// | `" A "` | `"A"` |
/// | `"B"` | `"B"` |
///
/// @param value non-null string
/// @return normalized string
public static String format(String value) {
    return java.util.Objects.requireNonNull(value).strip();
}
~~~

You can use:

- Paragraphs, bold, and italics.
- Ordered and unordered lists.
- Inline code and fenced code blocks.
- Headings and links.
- Simple pipe tables.
- JavaDoc inline/block tags.

**Do not assume every Markdown feature from a web hosting service renders identically in Javadoc.** Inspect the generated HTML, especially for tables, code blocks, and complex links.

## 6. Summary: Concise and Accurate First Sentence

The opening summary sentence appears in class/method listings and navigation views across the documentation.

Weak example:

~~~java
/// This is a method that processes data.
public String convert(String input) {
    return input;
}
~~~

Better:

~~~java
/// Normalizes an identifier by removing leading and trailing whitespace.
///
/// Preserves the letter casing of remaining characters.
///
/// @param input non-null input identifier
/// @return normalized identifier
public String convert(String input) {
    return java.util.Objects.requireNonNull(input).strip();
}
~~~

In Markdown comments, the summary is also affected by the boundary of the first Markdown block. Avoid putting headings or lists before a brief description if doing so makes the summary unclear.

JavaDoc also provides the **`{@summary ...}`** inline tag:

~~~java
/// {@summary Creates an immutable configuration with valid default values.}
///
/// Does not open any network connections during creation.
public Config createConfig() {
    return new Config();
}
~~~

This example assumes a **Config** type exists. The summary tag affects only documentation, not method behavior.

## 7. Key Block Tags

A **block tag** begins with **`@`** at the start of a comment content line, after stripping comment prefixes and whitespace.

| Tag | Purpose |
|---|---|
| **@param name** | Describes a method, constructor, or record component parameter |
| **@param \<T\>** | Describes a generic type parameter |
| **@return** | Describes the return value |
| **@throws ExceptionType** | Explains conditions under which an exception is thrown |
| **@exception ExceptionType** | Alias of `@throws`, still supported |
| **@since** | API version in which the element was introduced |
| **@see** | Links to related documentation or program elements |
| **@deprecated** | Explains deprecated API and migration path |
| **@apiNote** | Notes directed at API callers |
| **@implSpec** | Specification requirements for implementations |
| **@implNote** | Notes about the current implementation choices |

Example:

~~~java
/// Looks up an order by ID without mutating state.
///
/// @param id non-blank order ID
/// @return Optional containing the order if found, otherwise empty Optional
/// @throws IllegalArgumentException if id is blank
/// @since 2.0
/// @see java.util.Optional
public java.util.Optional<Order> findOrder(String id) {
    return java.util.Optional.empty();
}
~~~

The **Order** type is assumed to exist; the snippet illustrates API documentation.

**The main description must precede block tags.** Content after a block tag is generally treated as part of that tag until the next tag or the end of the comment, rather than returning to the main description.

## 8. Writing Useful `@param` and `@return` Tags

Comments like **`@param count count`** are too terse when callers need to know the contract:

~~~java
/// Adds a product to the shopping cart.
///
/// If the product is already present, the new quantity is added to the current count.
///
/// @param product non-null product
/// @param count number of units to add, must be greater than 0
/// @throws NullPointerException if product is null
/// @throws IllegalArgumentException if count is not positive
public void add(Product product, int count) {}
~~~

This example assumes a **Product** class and full implementation exist. In practice, documentation must accurately reflect the validations performed.

A `@param` **`timeoutMillis`** should specify milliseconds as the unit and the meaning of 0 or negative numbers if permitted.

**`@return`** should describe:

- Whether **`null`** can be returned.
- Whether an empty list is returned or an exception thrown when data is absent.
- Whether values are sorted.
- Whether a copy, view, or shared object is returned.
- How long the value remains valid.
- Whether the result is atomic or only an approximation.

Example:

~~~java
/// Returns a list that cannot be modified through its API.
///
/// @return non-null list, may be empty
public java.util.List<String> names() {
    return java.util.List.of("Lan", "Minh");
}
~~~

## 9. `@throws` Describes Error Conditions, Not Just Class Names

A good API helps callers know **when to handle errors**:

~~~java
/// Divides two integers using integer division.
///
/// @param numerator dividend
/// @param denominator divisor
/// @return quotient following Java integer division rules
/// @throws ArithmeticException if denominator is 0
public static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
~~~

Both checked and unchecked exceptions can be documented when they are meaningful parts of the contract.

Do not list every JVM error throwable under arbitrary conditions. Prioritize exceptions meaningful to callers and constraints specific to the API.

When an implementation switches from returning a fallback value to throwing an exception, **`@throws`** and **`@return`** comments must change alongside the method.

## 10. Generic APIs and Record Components

For generics, use **`@param <T>`**:

~~~java
/// Returns the first element if the list is non-empty.
///
/// @param <T> element type
/// @param values non-null list containing no null elements
/// @return Optional containing the first element or empty Optional
/// @throws NullPointerException if values is null
public static <T> java.util.Optional<T> first(
        java.util.List<T> values) {

    java.util.Objects.requireNonNull(values);

    return values.isEmpty()
            ? java.util.Optional.empty()
            : java.util.Optional.of(values.get(0));
}
~~~

The "containing no null elements" promise is a **caller precondition** in the example; if the first element is null, **`Optional.of(...)`** will throw `NullPointerException`. Do not state preconditions the implementation fails to honor or callers cannot satisfy.

For records, **`@param`** documents the components:

~~~java
import java.math.BigDecimal;

/// Represents a monetary amount.
///
/// @param amount non-null monetary amount
/// @param currency non-empty currency code
public record Money(BigDecimal amount, String currency) {}
~~~

**Documentation comments do not enforce constraints at runtime.** If the record should actually reject null or empty currency, appropriate validation must be written in its constructor.

## 11. Inline Tags and Links to Java APIs

**Inline tags** appear inside descriptions:

| Tag | Role |
|---|---|
| **`{@link ...}`** | Creates a link to a class, method, field, or Java element |
| **`{@linkplain ...}`** | Links with plain-text label formatting |
| **`{@code ...}`** | Renders code literals |
| **`{@literal ...}`** | Renders literal text |
| **`{@value ...}`** | Displays an eligible compile-time constant |
| **`{@summary ...}`** | Explicitly specifies the summary |
| **`{@inheritDoc}`** | Inherits documentation from a supertype per JavaDoc rules |
| **`{@snippet ...}`** | Embeds code samples using snippet syntax |

Traditional example:

~~~java
/**
 * Normalizes a string using {@link String#strip()}.
 *
 * Returns {@code ""} if input contains only whitespace.
 *
 * @param input non-null string
 * @return normalized string
 */
public static String trimText(String input) {
    return input.strip();
}
~~~

With Markdown, use code spans and shorthand links:

~~~java
/// Normalizes a string using [String#strip()].
///
/// Returns `""` if input contains only whitespace.
///
/// @param input non-null string
/// @return normalized string
public static String trimText(String input) {
    return input.strip();
}
~~~

Do not use **`{@value}`** expecting Javadoc to invoke a method and compute a runtime value. This tag is for eligible constants only.

## 12. Markdown Reference Links to Program Elements

The JDK 27 standard doclet supports Markdown links to Java elements, such as:

~~~java
/// See [String], [String#strip()], and [java.util.Optional].
///
/// You can use [java.base/] to reference the base Java module.
public void inspect() {}
~~~

Common examples:

- **`[String]`** — type.
- **`[String#strip()]`** — method.
- **`[String#CASE_INSENSITIVE_ORDER]`** — field.
- **`[java.util]`** — package.
- **`[java.base/]`** — module.

Explicit label form:

~~~java
/// Use the [normalization method][String#strip()] on the input string.
public void normalize() {}
~~~

If a reference name looks valid yet the class/method does not exist, Javadoc can report a **reference** error. Fix the link or configure dependency resolution instead of disabling checks altogether.

### External Links

~~~java
/// See the [JavaDoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/).
public void help() {}
~~~

External links should be reviewed against dependency versions and maintained periodically. **DocLint is not a tool that checks whether every HTTP URL remains reachable**.

## 13. `@since` and API Versions

**`@since`** typically refers to the **library/API version**, not automatically **27** simply because the application uses Java 27.

~~~java
/// Converts a string to URL-encoded form.
///
/// @param value non-null string
/// @return encoded string
/// @since 1.4
/// @see java.net.URLEncoder
public String encode(String value) {
    return value;
}
~~~

If the method was introduced in version 1.4 of the library itself, documentation should say `1.4` per versioning policy. JDK 27 is the execution environment, not when every API of yours was added.

If users still use older versions of the library, maintain **versioned API docs**, rather than only a "latest" site pointing exclusively to new code.

## 14. Deprecated APIs Need Both the Annotation and Replacement Guidance

Example:

~~~java
/**
 * Generates a report in the legacy format.
 *
 * @deprecated Use {@link #render(String)} instead.
 */
@Deprecated(since = "2.0", forRemoval = false)
public String createReport(String input) {
    return render(input);
}
~~~

The example assumes the class has a matching **`render(String)`** method.

- **`@Deprecated`** is the Java annotation recognized by the compiler and tools.
- **`@deprecated`** is the JavaDoc block tag explaining why and how to migrate.
- **`forRemoval=true`** indicates the owner plans to remove the API, not that it is already gone.

Even when an API is deprecated, its documentation still helps users migrating away from it. Do not delete all guidance for the old API before a migration path is in place.

## 15. Inheriting Documentation with `{@inheritDoc}`

An overriding method can reuse documentation from an interface or superclass:

~~~java
interface Formatter {
    /// Formats text into a display string.
    ///
    /// @param input non-null string
    /// @return display string
    String format(String input);
}

final class UpperFormatter implements Formatter {
    /// {@inheritDoc}
    @Override
    public String format(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

Notes:

- **`@Override`** lets the compiler verify overriding.
- **`{@inheritDoc}`** instructs Javadoc to inherit documentation following the appropriate lookup order.
- Do not overuse inheritDoc when an implementation adds important extra conditions.
- With multiple interfaces, documentation source lookup follows a defined order rather than picking an arbitrary comment.

If an implementation has specific deadlines, side effects, or threading policies, add that information to the documentation rather than using inheritDoc alone.

## 16. `@apiNote`, `@implSpec`, and `@implNote`

Three block tags separate audience perspectives:

| Tag | Primary Reader | Example Content |
|---|---|---|
| **@apiNote** | API caller | Usage advice, operational notes |
| **@implSpec** | API implementer | Requirements implementations must satisfy |
| **@implNote** | Implementation maintainer | Notes on current technical implementation choices |

Example:

~~~java
/// Processes an input request per the service contract.
///
/// @param request non-null request
/// @return valid result
/// @apiNote This method may be called multiple times with identical data.
/// @implSpec Implementations must return a non-null result.
/// @implNote The default implementation may use an intermediate buffer.
public Result process(Request request) {
    return new Result();
}
~~~

The snippet assumes **Result** and **Request** types exist. The descriptions only illustrate organizing tags.

**A requirement mandatory for all implementations should not be written only inside `@implNote`.** Distinguish contract guarantees from implementation details.

## 17. Code Blocks in Markdown Documentation Comments

Fenced code blocks keep short examples readable:

~~~java
/// Builds a greeting for the given name.
///
/// Example:
///
/// ~~~java
/// String message = Greeter.greet("Lan");
/// System.out.println(message);
/// ~~~
///
/// @param name non-null name
/// @return greeting string
public static String greet(String name) {
    return "Xin chào, " + name;
}
~~~

The standard doclet renders the code in HTML. However, **a fenced code block is not compiled or executed automatically by javadoc**.

If an example calls a renamed method, HTML can still be generated cleanly. For critical code samples, add separate compilation/testing in real projects.

## 18. `{@snippet}` and Structured Examples

**`{@snippet ...}`** is an inline tag supported in current Javadoc to present code samples.

~~~java
/// Returns a normalized name.
///
/// {@snippet :
///     String normalized = "  Lan  ".strip();
///     System.out.println(normalized);
/// }
///
/// @return normalized string
public String normalizedName() {
    return "Lan";
}
~~~

Snippets also support features such as region selection and display formatting using standard doclet syntax.

**Javadoc does not execute snippets as unit tests**. A nicely rendered snippet does not prove it compiles, produces the printed output, or remains valid after refactoring.

When documentation contains important snippets:

1. Use public APIs that actually exist.
2. Update them in the same commit whenever signatures change.
3. Consider backing sources/examples that can be compiled and tested.
4. Never include real tokens or secrets in examples.
5. Inspect the generated HTML output.

## 19. External Snippets and `doc-files`

For longer examples, snippet sources can be kept in external files and referenced with the appropriate tag:

~~~java
/// Usage:
///
/// {@snippet file="GreeterExamples.java" region="basic"}
public final class Greeter {
    // API implementation.
}
~~~

This is illustrative syntax only. To work, the snippet source file must exist in a javadoc-supported location, the region must be delimited using snippet markup, and the source path must be configured appropriately (e.g., via **`--snippet-path`** when needed).

For longer package-level guides, the standard doclet also processes **`.md`** or **`.html`** files placed inside **`doc-files`** directories per convention:

~~~text
src/main/java/
  com/example/api/
    package-info.java
    Greeter.java
    doc-files/
      usage.md
      format.html
~~~

**This is an illustrative directory tree**; there is no requirement to create extra files in this Markdown lesson task.

## 20. Package Documentation with `package-info.java`

An API is more than isolated methods. Users need to understand the overall purpose of a package.

Example **src/main/java/com/example/api/package-info.java**:

~~~java
/// Provides string formatting operations.
///
/// This package contains operations that perform no I/O
/// and share no mutable state.
///
/// ## Getting Started
///
/// See [com.example.api.Greeter] to construct greetings.
///
/// @since 1.0
package com.example.api;
~~~

Useful package documentation should cover:

- Problems the package solves.
- Entry-point public classes/interfaces to start from.
- General conventions on nullability and exceptions.
- Resource ownership if the package contains I/O APIs.
- Key dependencies or configuration requirements.

**`package-info.java`** is the modern way to write package documentation. Legacy projects may have **`package.html`**, though new projects do not need to create `package.html`.

## 21. Module Docs and JPMS

If a project uses the Java Platform Module System, **`module-info.java`** can carry a documentation comment:

~~~java
/// Provides string formatting APIs for Java applications.
///
/// Only exported packages belong to the
/// published module API.
///
/// @since 1.0
module com.example.library {
    exports com.example.api;
}
~~~

When generating documentation:

- Describe the module's purpose and its public packages.
- Configure module path/source path properly.
- Do not accidentally export internal packages just so they appear in HTML.
- Do not confuse Javadoc visibility options with actual JVM access control.

**`exports`**, class visibility, and documentation visibility options serve different purposes. Hiding a class from documentation does not make that class private.

## 22. Generating HTML with the `javadoc` Tool

Suppose sources reside under **src/main/java** and the main package is **com.example.api**:

~~~text
javadoc -d build/apidocs -encoding UTF-8 -sourcepath src/main/java -subpackages com.example.api
~~~

Meaning:

| Option | Effect |
|---|---|
| **-d** | Selects the HTML output directory |
| **-encoding UTF-8** | Reads source files containing Unicode/Vietnamese characters as UTF-8 |
| **-sourcepath** | Root directory containing sources for packages |
| **-subpackages** | Processes the named package and its subpackages |
| **--release 27** | Selects the appropriate Java platform/source level when using JDK 27 Javadoc |
| **-public** | Limits scope to public API only |
| **-protected** | Public and protected scope, usually the default |
| **-package** | Includes package-private members |
| **-private** | Includes private members as well |
| **-link URL** | Links to external API documentation |

You can also pass source files directly:

~~~text
javadoc -d build/apidocs -encoding UTF-8 src/main/java/com/example/api/Greeter.java
~~~

When sources have dependencies, configure the appropriate **classpath** or **module path**. A simple classpath command does not replace a modular project's configuration.

### Checking JDK/Toolchain

~~~text
javadoc --version
javac --version
java --version
~~~

If sources use **`///`**, the Javadoc tool running on CI must be a JDK that supports Markdown documentation comments. Do not develop locally on JDK 27 while the build server runs an overly old JDK.

## 23. What Does DocLint Check?

**DocLint** detects many structural and reference problems in documentation comments.

| Group | Example Issues |
|---|---|
| **missing** | Missing comments or missing required `@param`/`@return` tags |
| **reference** | `@link`/`@see` target not found, invalid tag name |
| **syntax** | Invalid comment syntax |
| **html** | Certain HTML structural errors |
| **accessibility** | Missing accessibility details, such as alt text |

Enable all groups:

~~~text
javadoc -d build/apidocs -Xdoclint:all -sourcepath src/main/java -subpackages com.example.api
~~~

DocLint checks are generally enabled by default in the standard doclet, though **`-Xdoclint:all`** is useful for an explicit CI policy.

### DocLint Does Not Check Everything

DocLint **does not prove**:

- Example code actually compiles or runs properly.
- Thread-safety notes match implementation.
- Methods always return what documentation claims.
- All external URLs are still reachable.
- All HTML meets every standard and security check.
- Readers properly understand the API contract.

Pair DocLint with **code review, testing, and inspecting the HTML output artifact**.

## 24. Using `-Werror` to Fail on Warnings

To treat Javadoc warnings as build errors:

~~~text
javadoc -d build/apidocs -encoding UTF-8 -Xdoclint:all -Werror -sourcepath src/main/java -subpackages com.example.api
~~~

**`-Werror`** causes the tool to error out if any warning is emitted. This ensures CI does not overlook new warnings about tags or public documentation.

### Roadmap for Legacy Projects

If an existing codebase has too many missing comments, improve incrementally:

1. Fix severe reference and syntax errors.
2. Document key public APIs.
3. Add `@param`, `@return`, and `@throws` tags.
4. Enable full DocLint and warning-as-error.
5. Enforce the quality gate on subsequent changes.

You can temporarily use:

~~~text
javadoc -Xdoclint:all,-missing -d build/apidocs -sourcepath src/main/java -subpackages com.example.api
~~~

This option suppresses the **missing** group during transition; it is not a recommended long-term design for new projects.

**Do not use `-Xdoclint:none` as a default workaround** for broken links or missing contracts. Fix the root causes.

## 25. Detecting Dangling Documentation Comments at Compile Time

If a `///` comment is separated from a declaration, its description may be left orphaned.

~~~java
/// This block is no longer attached to the declaration.

/// Block closer to the declaration.
public void work() {}
~~~

In JDK 27, you can enable **`javac -Xlint:dangling-doc-comments`**:

~~~text
javac -Xlint:dangling-doc-comments src/main/java/com/example/api/Greeter.java
~~~

This check complements Javadoc DocLint by catching comments that are not attached as the author intended.

Do not use **`///`** for ordinary internal notes inside method bodies:

~~~java
// Explain a tricky branch.
if (condition) {
    // ...
}
~~~

Choose ordinary comments when you do not intend to produce API docs.

## 26. Integrating Javadoc in Maven

The **Maven Javadoc Plugin** generates and packages documentation. A project can run:

~~~text
mvn javadoc:javadoc
~~~

Example configuration in **`pom.xml`**:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-javadoc-plugin</artifactId>
      <version>REPLACE_WITH_VERIFIED_PLUGIN_VERSION</version>
      <configuration>
        <encoding>UTF-8</encoding>
        <doclint>all</doclint>
        <failOnError>true</failOnError>
        <failOnWarnings>true</failOnWarnings>
      </configuration>
      <executions>
        <execution>
          <id>check-api-docs</id>
          <phase>verify</phase>
          <goals>
            <goal>javadoc</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

**`REPLACE_WITH_VERIFIED_PLUGIN_VERSION` is a mandatory placeholder to replace with a chosen, verified plugin version**, not a runnable literal value. Manage plugin versions explicitly (or via parent POM `pluginManagement`) so builds stay reproducible.

Key options:

- **`doclint=all`:** enables all check categories.
- **`failOnError=true`:** fails the build on Javadoc errors.
- **`failOnWarnings=true`:** fails the build on Javadoc warnings as supported by the plugin.
- **`verify`:** example phase to validate documentation before release.

With this lifecycle setup:

~~~text
mvn verify
~~~

Maven executes the configured goal during the `verify` phase. Beyond HTML files, goals like **`javadoc:jar`** can package a Javadoc artifact for release alongside the library.

When publishing source JARs and Javadoc JARs, attach the **same version** as the binary artifact.

## 27. Integrating Javadoc in Gradle

With the Gradle Java plugin, the **`javadoc`** task is available:

~~~text
./gradlew javadoc
~~~

On Windows:

~~~text
gradlew.bat javadoc
~~~

Example **`build.gradle`** using Groovy DSL:

~~~groovy
tasks.withType(Javadoc).configureEach {
    options.encoding = 'UTF-8'
    options.addBooleanOption('Xdoclint:all', true)
    options.addBooleanOption('Werror', true)
    failOnError = true
}
~~~

Example declaring a Java 27 toolchain:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}
~~~

Requirements: **the actual Gradle version must support the configured JDK/toolchain** and the build machine must have a compatible JDK or properly configured toolchain provisioning.

In multi-project builds, decide which modules generate Javadoc, which packages are public, and which tasks run on CI. **Having a `javadoc` task without running it before publishing** provides no real quality gate.

## 28. Linking to Dependency and JDK Documentation

When public APIs expose types from external dependencies, readers benefit from links to version-matched documentation.

Example:

~~~text
javadoc -d build/apidocs -link https://docs.oracle.com/en/java/javase/27/docs/api/ -sourcepath src/main/java -subpackages com.example.api
~~~

**`-link`** instructs the tool to link to appropriate external API documentation.

Notes:

- Link to the library version **compatible with the current artifact**.
- Configure the dependency classpath/module path so Javadoc can resolve types.
- If CI is offline, establish a policy for cached documentation/links or appropriate offline configuration.
- External URLs may still need periodic checks since DocLint does not verify all HTTP destinations.

Do not point a 1.x dependency API to 3.x documentation if contracts have changed.

## 29. Documenting Subtle Constraints: Nulls, Side Effects, and Lifecycles

An API can be very short yet demand clear details for proper usage.

### Asynchronous APIs

~~~java
/// Fetches data from an external service.
///
/// The returned future may complete exceptionally on network errors.
/// Cancelling the returned future does not necessarily stop the running operation.
///
/// @param id non-null request ID
/// @return non-null future holding the data on success
public java.util.concurrent.CompletableFuture<Data> fetch(String id) {
    return java.util.concurrent.CompletableFuture.failedFuture(
            new UnsupportedOperationException("illustration"));
}
~~~

This example assumes a **Data** type exists and uses a stub body solely to illustrate documenting constraints. Never use stubs as real implementations.

### Resource-Managing APIs

~~~java
/// Opens a new reader for a file.
///
/// The caller owns the reader and must close it after use.
///
/// @param path non-null file path
/// @return opened reader
/// @throws java.io.IOException if the file cannot be opened
public java.io.BufferedReader open(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newBufferedReader(path);
}
~~~

For resource-managing APIs, state clearly:

- Who owns and who closes the resource.
- Whether it is safe to use across multiple threads.
- How timeouts and cancellation behave.
- Whether a view or a copy is returned.
- Whether related objects remain valid after closing.

Such information is far more valuable than describing internal implementation details.

## 30. Complete Example: Two Java 27 Source Files

Illustrative project layout:

~~~text
sample/
  src/main/java/com/example/greeting/
    package-info.java
    Greeter.java
~~~

**Contents of `package-info.java`:**

~~~java
/// APIs for building and validating greetings.
///
/// This package provides pure operations
/// that maintain no shared mutable state.
///
/// @since 1.0
package com.example.greeting;
~~~

**Contents of `Greeter.java`:**

~~~java
package com.example.greeting;

import java.util.Objects;

/// Builds Vietnamese greetings from user names.
///
/// Class methods retain no shared state.
///
/// Example:
///
/// {@snippet :
///     String greeting = Greeter.greet("Lan");
///     System.out.println(greeting);
/// }
///
/// @since 1.0
public final class Greeter {
    private Greeter() {
        // Utility class.
    }

    /// Returns a greeting for a non-blank name.
    ///
    /// The result starts with `"Xin chào, "`.
    ///
    /// @param name non-null, non-whitespace-only name
    /// @return non-null greeting
    /// @throws NullPointerException if name is null
    /// @throws IllegalArgumentException if the stripped name is empty
    /// @since 1.0
    public static String greet(String name) {
        String normalized = Objects.requireNonNull(name).strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name is empty");
        }

        return "Xin chào, " + normalized;
    }
}
~~~

Using the API:

~~~java
System.out.println(
        com.example.greeting.Greeter.greet("  Lan  "));
// Xin chào, Lan
~~~

From the **`sample`** directory, documentation generation command:

~~~text
javadoc -d build/apidocs -encoding UTF-8 -Xdoclint:all -Werror -sourcepath src/main/java -subpackages com.example.greeting
~~~

If completed cleanly, open **`build/apidocs/index.html`** and navigate to the package and `Greeter` class.

**Files in this example section are described solely inside the Markdown lesson; there is no need to create these Java files in the worker task.**

Explanation:

1. `package-info.java` documents the overall package.
2. Class `Greeter` describes its purpose and includes a snippet.
3. `greet()` documents input, return value, and both exceptions.
4. Implementation uses **`Objects.requireNonNull`** and validates empty names in line with the contract.
5. Documentation does not invent new semantics for a method merely because it has a snippet.
6. The `javadoc` command enables both DocLint and warning-as-error.

## 31. Integrating Documentation Checks into CI

A reference pipeline:

~~~text
Public API changes
         |
         v
Compile + unit tests
         |
         v
Dangling-comment check
         |
         v
Javadoc + DocLint
         |
         v
Block warnings per quality gate
         |
         v
Compile/test critical code samples
         |
         v
Review HTML and API contracts
         |
         v
Package and publish Javadoc with version
~~~

Rules worth enforcing in pull requests:

1. When changing signatures, update `@param` and corresponding links.
2. When changing errors/nullability, update `@throws`/`@return`.
3. When deprecating an API, provide a migration path.
4. When changing dependency versions, inspect external links.
5. When new DocLint warnings appear, explain or fix them before merging.
6. Do not save only build logs; publish the HTML artifact so reviewers can inspect it.
7. Critical snippets should be compiled/tested wherever automation is feasible.
8. HTML/JAR documentation must carry the exact same version/release as the code.

Do not write overly verbose Javadoc for every tiny private method. Prioritize **public/protected contracts** and places with non-obvious usage constraints.

## 32. HTML Documentation, Security, and Artifact Publication

Javadoc emits HTML. Beyond valid tags, follow security and publication requirements:

- Never put tokens, passwords, private keys, or real customer data into examples.
- Never include internal URLs or sensitive configuration details in public API docs.
- Never embed untrusted HTML/JavaScript in documentation.
- Do not assume DocLint is a comprehensive HTML security scanner.
- Verify output paths and published package/module scopes.
- Version Javadoc artifacts so consumers consult the right API docs.
- Respect copyright/licensing for code snippets, images, and reference materials.
- Maintain a retention policy for older documentation versions still in use.

**`@hidden`** or **`-public`** affects the scope of generated documentation; **neither turns a public API into a private one nor alters JVM access permissions**.

## 33. Common Errors Table

| Symptom | Cause | Resolution |
|---|---|---|
| Comment missing from HTML | Used `//` instead of `///`, or misplaced | Place proper doc comment immediately before declaration |
| Only the last Markdown paragraph appears | Blank line without `///` split the comment | Put `///` on blank separator lines too |
| Wrong `@param` name | Signature changed without updating comment | Update alongside the signature |
| Generic missing `@param <T>` | Forgot type parameter | Document type parameters |
| Missing `@return` | Return contract undocumented | Clarify return value, nullability, ownership |
| Unresolved `@link` | Wrong name or missing dependency | Fix reference and path |
| `@since` shows JDK version | Confused with API version | Record the library's own version |
| Snippet renders yet code is invalid | Javadoc does not execute snippets | Compile/test examples separately |
| External snippet not found | Wrong path/region | Check snippet path and region markers |
| CI reports many legacy warnings | Enabled `missing` on under-documented codebase | Adopt a phased baseline roadmap |
| Disabled `-Xdoclint` completely | Hides broken structures and links | Fix root errors; restrict scope only temporarily if needed |
| Maven/Gradle uses wrong JDK | Toolchain differs from local | Pin and verify versions |
| Class missing from output | Outside documented package/module scope | Check source path and access scope |
| Docs claim thread-safe yet code is unsafe | Contract/implementation mismatch | Review, test, and fix |
| Wrong artifact version | Docs published out of sync with release | Attach explicit version to Javadoc JAR/site |
| Using `@hidden` for "security" | Does not alter access control | Design proper visibility/exports |

## 34. Pre-Release API Docs Checklist

- Does the **`javadoc`** tool run on the target JDK and support **`///`**?
- Does every new public API have a concise, accurate summary?
- Are comments immediately before declarations without blank lines missing `///`?
- Are required **`@param`**, **`@param <T>`**, **`@return`**, and **`@throws`** tags present?
- Does `@return` clarify nullability, ordering, mutability, and ownership?
- If deprecated, are both `@Deprecated` and `@deprecated` guidance included?
- Does **`@since`** reflect API versions rather than JDK versions?
- Do JavaDoc links resolve to the exact elements and dependency versions?
- Do critical snippets have backing compilable/tested sources?
- Do `package-info.java` and `module-info.java` explain API scope?
- Are thread safety, timeouts, I/O, closing, and cancellation documented where relevant?
- Are DocLint and appropriate warning-as-error checks enabled?
- Are dangling comments checked?
- Has the generated HTML been opened to check navigation and rendering?
- Confirmed no sensitive info appears in docs?
- Does the Javadoc artifact share the exact released library version?
- Is CI configured with consistent, reproducible toolchains/plugins?

## 35. Official References

Useful sources to cross-check Java 27 syntax and tooling:

- [JavaDoc Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/javadoc/): overview guide, Markdown comments, and snippets.
- [The javadoc Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): command-line options, DocLint, and HTML generation.
- [JavaDoc Documentation Comment Specification — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): comment structure, tags, references, and documentation inheritance.
- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): the `///` feature introduced in JDK 23.
- [Apache Maven Javadoc Plugin](https://maven.apache.org/plugins/maven-javadoc-plugin/): Maven integration and warning checks.
- [Gradle Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): Javadoc task, build configuration, and toolchains.

When upgrading JDKs or build plugins, consult documentation for the exact versions your pipeline uses rather than copying outdated Java instructions arbitrarily.

## Conclusion

In Java 27, **Javadoc** turns public API contracts into searchable, verifiable, distributable HTML documentation. Both **traditional `/** ... */` comments** and **Markdown `///` comments** are valid. The Markdown form makes lists, code samples, tables, and links to Java elements cleaner to write.

Tags such as **`@param`**, **`@return`**, **`@throws`**, **`@since`**, **`{@link}`**, **`{@inheritDoc}`**, and **`{@snippet}`** clarify what callers need to know. **DocLint** catches missing docs, invalid tags, and broken references; **`-Werror`** or equivalent Maven/Gradle settings block new warnings before release.

Yet generating Javadoc cleanly **does not prove semantic accuracy or that examples actually run**. A mature build and dependency management workflow pairs **documentation comments, automated checks, code reviews, tests, and versioned artifacts** so consumers can trust the published API contract.

# `///` Syntax and Attaching Comments to Declarations

> **Module:** `JAVA_VERSION_JAVA23` · **Chapter:** Javadoc Markdown.
>
> **Objective:** write valid **Markdown documentation comments** using `///`, understand accurately **which comment attaches to which declaration**, recognize mistakes when placing comments before `package`/`import`, after annotations or modifiers, or between multiple comment groups, and verify results with `javac` / `javadoc` on a modern JDK.

**Version and stability (29/11/2026):** **JEP 467 — Markdown Documentation Comments** is a **standard feature since JDK 23**, continuing to be supported in **JDK 27** documentation. No `--enable-preview` is needed to use `///`. This is **documentation comment** syntax and `javadoc` tool handling, **not** a preview feature like some other language/API additions introduced in Java 23. Examples in this lesson use **Java 23 standard**; verify with the `javadoc` of the **JDK used in production**.

**Key takeaway:** a `///` group does not mean “any note sitting near source code.” It is only recognized as a **Javadoc comment for a declaration** when it appears in the **right position, immediately before the start of that declaration**. The start can be an **annotation**, **modifier**, **keyword**, or element name; placing the comment after that usually causes Javadoc to **ignore** it.

## 1. Distinguishing Regular Comments from Markdown Javadoc

Java has several comment styles:

| Syntax | Example | Purpose |
| --- | --- | --- |
| `//` | `// implementation note` | Ordinary comment; **does not** generate API documentation |
| `/* ... */` | `/* multi-line note */` | Ordinary comment; **not** Javadoc |
| `/** ... */` | `/** API description. */` | Traditional Javadoc; still supported |
| **`///`** | `/// API description in Markdown.` | **Markdown Javadoc** from JDK 23 |

A simple, valid example on JDK 23:

~~~java
/// Returns a normalized account name.
public final class AccountName {
    private AccountName() { }
}
~~~

When running `javadoc`, the description after `///` is processed as **documentation for class `AccountName`**. It is neither a comment inside the class body nor an executable Java statement.

**What has not changed:** Javadoc has long supported `/** ... */`. You can still mix both documentation comment styles in **the same source file** for gradual migration; you do not have to convert the entire source at once. However, **only one documentation comment is used per declaration**—two groups are never merged into one.

### 1.1. Purpose of JEP 467

JEP 467 makes documentation in Java source easier to write and read using **CommonMark**:

- Use `-` lists and `**...**` **emphasis**.
- Write headings with `#` and simple Markdown tables.
- Use **fenced code blocks** to hold Java examples, including `*/` sequences that would terminate `/** ... */`.
- Still support **Javadoc inline tags** and **block tags** such as `{@link ...}`, `{@code ...}`, `@param`, `@return`, `@throws`.
- Generate HTML pages using `javadoc`'s **standard doclet**, not a standalone Markdown processor.

**Limitation to remember:** not every Markdown dialect is supported like a GitHub README. The standard doclet uses **CommonMark plus certain extensions** (for example GitHub Flavored Markdown pipe tables, links to Java elements). Rely on the **JavaDoc Specification of the target JDK** rather than an arbitrary IDE Markdown plugin.

## 2. Rules for Recognizing a `///` Group

A **Markdown documentation comment** is a **sequence of consecutive lines**, each line:

1. May have **leading whitespace**.
2. Then starts with exact **`///`**.
3. The rest of the line is the comment content.

Diagram:

~~~text
[optional whitespace] /// [Markdown content]
[optional whitespace] /// [Markdown content]
[optional whitespace] /// [Markdown content]
                      └─ 1 single Javadoc group
~~~

Example:

~~~java
/// Represents an order summary.
///
/// This is additional description in the **same** comment.
///
/// - Order code must not be empty.
/// - Creation date must be valid.
public record OrderSummary(String code, java.time.LocalDate createdAt) { }
~~~

The three lines with text and two lines containing only `///` all belong to one contiguous comment. When processed as Markdown, a `///`-only line produces a **blank line in the content**, typically separating paragraphs or lists.

### 2.1. Internal Blank Lines Must Have `///`

**CORRECT**:

~~~java
/// First paragraph description.
///
/// Second paragraph description.
public class GoodDocumentation { }
~~~

**WRONG RELATIVE TO INTENT**:

~~~java
/// First paragraph meant to belong to the same comment.

/// Second paragraph becomes a separate comment.
public class SplitDocumentation { }
~~~

In the second example, the **truly blank** line terminates the first group. The later `///` group is the documentation comment **closer to the declaration**; the first group becomes **dangling/unattached** and will not be merged into `SplitDocumentation`'s description.

Similarly, a `// note` line inserted between two `///` groups also **terminates** the preceding group. Do not try to merge content with a formatter that simply deletes or moves `///` prefixes.

### 2.2. Whitespace, Indentation, and Markdown Indentation

The standard doclet processes content as follows:

1. Remove all whitespace **before** the three slashes and remove the three `/` characters.
2. **Left-align the content** by removing the smallest common amount of leading whitespace across non-blank lines.
3. Preserve **additional indentation** and trailing whitespace that has Markdown significance.

Example:

~~~java
    /// Formula applied:
    ///
    ///     int total = price * quantity;
    ///
    /// This is the closing sentence.
    class Example { }
~~~

The four spaces before `///` are Java indentation, not a code block inside the Markdown content. The four spaces **after `///`** on the `int total...` line can denote an **indented Markdown code block** after subtracting common indentation.

**Do not arbitrarily re-indent content after `///`** if the documentation contains code blocks, nested lists, or tables: a formatter that changes indentation can alter the HTML output while the source still compiles normally.

### 2.3. `///` Must Start a Comment Line

**CORRECT**:

~~~java
/// Describes the field.
/// Used to measure timeout duration.
private int timeoutSeconds;
~~~

**NOT a documentation comment for the field**:

~~~java
private int timeoutSeconds; /// end-of-line annotation
~~~

The Javadoc Markdown rule refers to **end-of-line comments on their own lines** placed before a declaration. A comment at the **end of a code line** may be a valid Java comment, but is not used as Javadoc attached to the field. Do not bring syntax from other languages like `///<` into Java.

## 3. Attaching Comments Properly: Before the **First Token** of a Declaration

Javadoc recognizes a documentation comment when it stands **immediately before the start of the declaration**. The start can be:

- An annotation such as `@Deprecated`, `@Override`, `@FunctionalInterface`.
- A modifier such as `public`, `protected`, `private`, `static`, `final`, `sealed`.
- A keyword such as `class`, `interface`, `enum`, `record`, `module`, `package`.
- The name of a constructor, method, field, or enum constant, if no other opening token is present.

~~~text
CORRECT:
  /// documentation for declaration X
  @SomeAnnotation
  public final class X { }

INCORRECT:
  @SomeAnnotation
  /// documentation placed AFTER the first token of the declaration
  public final class X { }
~~~

In other words: **the comment must precede the first annotation if any annotation exists**. A documentation block placed **between an annotation and a modifier**, or **between modifiers**, is typically treated as **misplaced/dangling documentation**.

### 3.1. Why This Rule Matters

You can write a syntactically valid Java class that compiles successfully, yet `javadoc` **does not display the description as intended** because the comment is misplaced. This error easily occurs when:

- Refactoring tools automatically insert an annotation before the `///` group.
- An author adds the `public` modifier and places `///` between tokens.
- A class comment is placed **at the top of the file before `import` statements**.
- Two consecutive Javadoc groups exist and the author assumes they combine.
- A comment intended for a method accidentally sits inside the method body instead of before the method declaration.

The fix is not adding a preview flag, but **moving the comment to the right position** and enabling compiler warnings for misplaced documentation.

## 4. Attachment Examples with Class, Interface, Enum, and Record

The following examples use standard Java syntax available on JDK 23. **No `--enable-preview` needed**.

### 4.1. Class

~~~java
/// Represents a validated result.
///
/// This class holds no session state.
public final class ValidationResult {
    private final boolean valid;

    public ValidationResult(boolean valid) {
        this.valid = valid;
    }

    public boolean valid() {
        return valid;
    }
}
~~~

The class documentation attaches to `ValidationResult` because the comment sits before `public final class`. Public members inside the class **do not automatically have their own descriptions**; add Javadoc for public constructors/methods when building a real API.

### 4.2. Interface with Annotation

~~~java
/// A simple input predicate.
///
/// @param <T> the type of data being checked
@FunctionalInterface
public interface Validator<T> {
    /// Determines whether the object is valid.
    ///
    /// @param value data to check
    /// @return `true` if data satisfies the rules
    boolean isValid(T value);
}
~~~

**CORRECT:** `///` precedes `@FunctionalInterface`.

**WRONG PLACEMENT** (even though the Java compiler accepts the annotation/declaration):

~~~java
@FunctionalInterface
/// Description line placed AFTER the annotation, not at the start of the declaration.
public interface MisplacedValidator {
    boolean test(String input);
}
~~~

Use `javac -Xlint:dangling-doc-comments` to catch cases like this.

### 4.3. Enum and Enum Constants

~~~java
/// Severity level of an event.
public enum Severity {
    /// Normal operational information.
    INFO,

    /// Warning that may need monitoring.
    WARN,

    /// Error requiring action.
    ERROR
}
~~~

Each `///` sits **before the exact enum constant** it describes. A comment placed after `INFO,` cannot be interpreted as documentation at the start of `INFO`'s declaration.

### 4.4. Record and Record Components

~~~java
/// Required data for a product.
///
/// @param sku item code
/// @param quantity quantity, non-negative
public record StockItem(String sku, int quantity) {

    /// Determines whether the item is in stock.
    ///
    /// @return `true` when quantity is greater than 0
    public boolean inStock() {
        return quantity > 0;
    }
}
~~~

**Distinction:** documentation before `record StockItem(...)` describes the **record**; use `@param sku` and `@param quantity` to describe **record components**. Writing `///` interleaved among component tokens in the header is **not** a substitute for record documentation rules.

## 5. Placement with Methods and Constructors

### 5.1. Method Without Annotations

~~~java
public final class Prices {
    private Prices() { }

    /// Computes total cost from unit price and quantity.
    ///
    /// @param unitPrice unit price, non-negative
    /// @param quantity quantity, non-negative
    /// @return total cost
    /// @throws IllegalArgumentException if price or quantity is negative
    public static long total(long unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException("negative input");
        }
        return Math.multiplyExact(unitPrice, quantity);
    }
}
~~~

`@param`, `@return`, and `@throws` remain valid **Javadoc tags** inside `///` Markdown. When documenting a **method**, put the comment **before modifiers** and state the method contract clearly.

### 5.2. Method with Annotation

**CORRECT**:

~~~java
public class Handler {
    /// Processes UTF-8 input data.
    ///
    /// @param data the data
    @Deprecated(since = "23")
    public void handle(byte[] data) { }
}
~~~

**WRONG PLACEMENT**:

~~~java
public class HandlerBad {
    @Deprecated(since = "23")
    /// Comment does not stand at the start of the declaration.
    public void handle(byte[] data) { }
}
~~~

`@Deprecated` in the example is a **real annotation** on the method. `@param` inside `///` is a **Javadoc block tag**; do not mix the two roles. Note that `@Deprecated(since = "23")` here is an **annotation syntax example**, not a statement that a method is actually deprecated in any product.

### 5.3. Constructor

~~~java
public class RetryPolicy {
    private final int attempts;

    /// Creates a retry policy.
    ///
    /// @param attempts number of attempts, at least 1
    /// @throws IllegalArgumentException if `attempts` is less than 1
    public RetryPolicy(int attempts) {
        if (attempts < 1) {
            throw new IllegalArgumentException("attempts must be >= 1");
        }
        this.attempts = attempts;
    }

    /// Returns the configured number of attempts.
    ///
    /// @return number of attempts
    public int attempts() {
        return attempts;
    }
}
~~~

The constructor's comment sits before the **constructor name** (since there are no other annotations/modifiers); the method's comment sits before `public`. Do not place documentation inside the parameter list or constructor body expecting Javadoc to attach it to the constructor.

## 6. Fields, Constants, and Documentation Inside a Class

~~~java
/// Limit parameters for the filter.
public final class FilterLimits {

    /// Maximum number of items that can be processed per batch.
    public static final int MAX_ITEMS = 500;

    /// Default error code.
    public static final String DEFAULT_ERROR = "UNKNOWN";

    private FilterLimits() { }
}
~~~

The two member comments attach to **two separate fields**. Having only a comment on the class **does not automatically make it documentation for individual fields**.

**Visibility note:** by default `javadoc` generates documentation for **public/protected APIs**, not necessarily displaying private members. If you comment a `private` field and do not see it in HTML, do not immediately assume wrong placement: try `javadoc -private` in a practice environment to export implementation docs, or check JavaDoc tool options.

### 6.1. Using Markdown Javadoc Beside Field Annotations

~~~java
public class FeatureSwitch {

    /// Name of the deployed feature.
    @Deprecated(since = "23")
    public static final String LEGACY_NAME = "old";

}
~~~

**Rule:** if documenting an annotated element, place `///` **before the annotation**; do not insert `///` between `@Deprecated` and `public static final`.

## 7. Comments at the Top of a File: Differences Between Class, Package, and Module

This is the most common placement mistake when starting with `///`.

### 7.1. **Top-Level Class** Comment Must Come After `package` and `import`

**CORRECT — `src/main/java/com/example/api/Invoice.java`:**

~~~java
package com.example.api;

import java.time.LocalDate;

/// An invoice associated with an issue date.
///
/// @param issuedAt the invoice issue date
public record Invoice(LocalDate issuedAt) { }
~~~

**INCORRECT if meant to document `Invoice`:**

~~~java
/// This is NOT where to describe Invoice when package/import sit below.
package com.example.api;

import java.time.LocalDate;

public record Invoice(LocalDate issuedAt) { }
~~~

The `///` group before `package` in the incorrect example **may be interpreted as package documentation**, or trigger a warning when you meant it to describe the class. It does **not** jump over `package` and `import` to attach to `Invoice`.

**Rule of thumb:** place **class** documentation right next to the class declaration, **after the declarations and imports preceding the class**. To document a **package**, use a dedicated `package-info.java`.

### 7.2. **Package** Comment in `package-info.java`

**File:** `src/main/java/com/example/api/package-info.java`

~~~java
/// API data types for the invoicing system.
///
/// This package contains public components with a stable contract.
package com.example.api;
~~~

The comment group stands **immediately before the `package` declaration**, so it attaches to the **package**. This is the **currently recommended structure**; there is no need to use the historical `package.html` file.

If `package-info.java` has a package-level annotation, place the comment **before the first annotation**:

~~~java
/// Input validation package.
@Deprecated
package com.example.legacy;
~~~

`@Deprecated` is allowed on a package declaration in the example above; this illustrates placement, **not a recommendation to deprecate packages lightly**.

### 7.3. **Module** Comment in `module-info.java`

**File:** `src/main/java/module-info.java`

~~~java
/// Module providing invoicing APIs for the application.
///
/// - Exports types with public contracts.
/// - Does not export internal implementation packages.
module com.example.billing {
    exports com.example.api;
}
~~~

Correct structure: the comment **stands before `module com.example.billing`**, not inside the `module { ... }` block expecting it to describe the module. Module documentation usually provides broader context than class documentation, while still following `///` syntax.

**Condition for the module example to build:** package `com.example.api` must exist and contain corresponding source types in the module source tree. This is a **structural example**, not a claim that a standalone `module-info.java` with a nonexistent package creates a runnable module.

### 7.4. Three Questions to Determine Where a Comment Attaches

For any `///` group:

1. **Which declaration token appears closest after the comment?**
2. **Do `package/import` or another declaration intervene before the element you want to describe?**
3. **Is the comment before the first annotation/modifier of that exact element?**

If the answer is unclear, run `javac -Xlint:dangling-doc-comments` and open the generated Javadoc HTML. Do not rely on IDE syntax highlighting colors to conclude it attached properly.

## 8. Two Documentation Comment Groups Before the Same Declaration

Java allows both `/** ... */` and `///` in the same file, but **does not accumulate** them for the same declaration.

~~~java
/** Old note. */
/// New note is the one used.
public class OnlyOneDoc { }
~~~

Per the JavaDoc Specification: **only one doc comment per declaration is recognized**, and if multiple comments precede a declaration, the comment **closest to the start of the declaration** is used. Above, `New note` belongs to `OnlyOneDoc`; `/** Old note. */` is ignored in the class documentation.

Conversely:

~~~java
/// Markdown part is ignored.
/** Traditional comment is closer to the class. */
public class TraditionalWins { }
~~~

The proper fix is to **merge the content into one valid comment**, rather than hoping `javadoc` concatenates two sources.

### 8.1. When a Regular Comment Intervenes

~~~java
/// First part of API documentation.
// TODO: recheck API contract.
/// Later part closer to declaration.
public class DifferentGroups { }
~~~

`// TODO` **terminates** the preceding `///` group. If you want to keep `TODO` as an implementation note, move it outside the documentation group; if it should appear in API docs, write a **line starting with `///`** and ensure no internal details leak.

## 9. Markdown Syntax Inside a `///` Group

JEP 467 uses **CommonMark**, supporting many common constructs. Example:

~~~java
/// Computes points for a shopping cart.
///
/// # Rules
///
/// - Minimum score is `0`.
/// - Only customers with valid orders earn points.
///
/// | Tier  | Bonus Points |
/// |-------|--------------|
/// | Basic | 10           |
/// | Gold  | 20           |
///
/// Example:
///
/// ```java
/// int points = 10;
/// System.out.println(points);
/// ```
///
/// @return reward points
int rewardPoints() {
    return 10;
}
~~~

**Explanation of syntax layers:**

- The `///` markers belong to **Java source**.
- `# Rules`, `- Minimum...`, `| Tier |...`, ````java` belong to **Markdown content**.
- `@return` is a **Javadoc block tag**, not a Markdown list.
- `int rewardPoints()` is the **Java declaration** being documented.

Because the comments are `///` lines, inside a fenced code block you can write characters like `/*`, `*/`, and `//` without escaping them to avoid prematurely closing a traditional Javadoc comment.

### 9.1. Placing `@param` and `@return` Lines Properly

Javadoc has two main sections:

1. **Main description**: from the start of the comment up to before the first block tag.
2. **Block tags**: `@param`, `@return`, `@throws`, `@since`, etc., at the start of a line (after whitespace and comment prefix).

Example:

~~~java
/// Selects a display name for the user.
///
/// The fallback name is used only if the primary name is blank.
///
/// @param primary primary name
/// @param fallback fallback name
/// @return selected name
String displayName(String primary, String fallback) {
    return primary == null || primary.isBlank() ? fallback : primary;
}
~~~

Do not place additional **main description** text after block tags expecting `javadoc` to merge it back at the top. Lines following `@param` may be interpreted as **continuations of that tag's content** until the next block tag.

### 9.2. Inline Tags Still Work

~~~java
/// Normalizes a name following [String] rules.
///
/// See also: {@link java.lang.String#strip()}.
///
/// @param raw string to trim leading/trailing whitespace from
/// @return normalized result
String normalize(String raw) {
    return raw.strip();
}
~~~

The `[String]` link is **JavaDoc's Markdown reference extension** for linking to a Java element; `{@link ...}` is the traditional Javadoc inline tag syntax. Both remain supported.

**Do not assume every `[name]` is an external URL link.** Inside Markdown documentation comments, JavaDoc has rules for resolving types/modules/packages/members; unresolved or misspelled names easily trigger DocLint `reference` errors. Use fully qualified names when ambiguous.

### 9.3. JavaDoc Tags Inside Code Spans/Blocks Are Plain Text

~~~java
/// Write `@param` in documentation; not every @ character becomes a tag.
///
/// Literal example:
///
/// ```java
/// // @Override here is just example content.
/// String text = "{@link String}";
/// ```
int answer() { return 42; }
~~~

Inside an **inline code span** or **fenced code block**, strings like `@param` and `{@link ...}` are treated as **literal text** instead of Javadoc tags. Thus, to create a real link, place the tag **outside** the code span/fence.

## 10. Full Application Example: One File with Class, Record, Field, Constructor, and Method

**File:** `Shipment.java` · **JDK:** 23+ · **Status:** Standard Javadoc Markdown, no preview.

~~~java
import java.time.LocalDate;
import java.util.Objects;

/// A shipment with a shipping date and tracking identifier.
///
/// # Data Contract
///
/// - `trackingId` is non-blank.
/// - `shippedOn` must not be `null`.
///
/// See also [LocalDate] for representing calendar dates.
///
/// @since 23
public final class Shipment {

    /// Shipment tracking code.
    private final String trackingId;

    /// Date shipping started.
    private final LocalDate shippedOn;

    /// Creates a shipment.
    ///
    /// @param trackingId non-blank code
    /// @param shippedOn shipping start date
    /// @throws IllegalArgumentException if code is blank
    /// @throws NullPointerException if date is `null`
    public Shipment(String trackingId, LocalDate shippedOn) {
        if (trackingId == null || trackingId.isBlank()) {
            throw new IllegalArgumentException("trackingId is blank");
        }
        this.trackingId = trackingId;
        this.shippedOn = Objects.requireNonNull(shippedOn);
    }

    /// Returns the validated tracking code.
    ///
    /// @return tracking code
    public String trackingId() {
        return trackingId;
    }

    /// Returns the shipping start date.
    ///
    /// @return start date
    public LocalDate shippedOn() {
        return shippedOn;
    }

    /// Determines whether the shipment was sent before a given date.
    ///
    /// @param referenceDate date to compare against
    /// @return `true` if `shippedOn` is before this date
    /// @throws NullPointerException if `referenceDate` is `null`
    public boolean shippedBefore(LocalDate referenceDate) {
        return shippedOn.isBefore(
                Objects.requireNonNull(referenceDate));
    }

    /// Shipping service type.
    public enum Service {
        /// Standard service.
        STANDARD,

        /// Priority service.
        EXPRESS
    }
}
~~~

**Placement explanation:**

| Comment | Declaration It Describes |
| --- | --- |
| `/// A shipment...` right before `public final class` | Class `Shipment` |
| `/// Shipment tracking code.` right before `private final String` | Field `trackingId` |
| `/// Date shipping started.` right before `private final LocalDate` | Field `shippedOn` |
| `/// Creates a shipment.` right before `public Shipment(...)` | Constructor |
| `/// Returns the validated...` right before `public String trackingId()` | Method |
| `/// Determines whether...` right before `public boolean shippedBefore(...)` | Method |
| `/// Shipping service type.` right before `public enum Service` | Nested enum |
| `/// Standard service.` right before `STANDARD` | Enum constant |

**Documentation output:** if running `javadoc` in default mode, private fields are normally excluded from public HTML. Do not misjudge comment attachment just because these fields are hidden; use `-private` to inspect all members during practice.

### 10.1. Compile and Javadoc Generation Commands

With a **full JDK 23+**, in the directory containing `Shipment.java`:

~~~bash
java --version
javac --version

# Compile standard Java 23, enable comment placement warnings.
javac --release 23 -encoding UTF-8 -Xlint:dangling-doc-comments Shipment.java

# Generate HTML and check documentation.
javadoc -encoding UTF-8 -d docs -Xdoclint:all Shipment.java
~~~

**No `--enable-preview` needed**. `javac --release 23` requires a **JDK 23 or newer compiler supporting target 23**; the `javadoc` command uses the tool from the **current JDK**, processing documentation per that tool's rules. To reproduce **exact JDK 23 behavior**, use JDK 23's own `javadoc`.

### 10.2. With Maven/Gradle/CI

A practical maintenance workflow:

1. Choose **JDK 25 LTS (if vendor-supported)** or a maintained JDK per policy to run builds/CI; use an appropriate source target for the project.
2. Enable compiler lint `-Xlint:dangling-doc-comments` for Java 23+ code when wanting to catch misplaced comments.
3. Run `javadoc` with `-Xdoclint:all` according to the public scope to publish.
4. Open HTML to check **comments attach to the right elements**, Java API links, headings, code blocks, and rendered tables.
5. Do not disable DocLint wholesale just to make the pipeline green if real doc errors need fixing.

**Note:** `-Xdoclint:all` may report missing documentation across many public members in legacy projects; adjust scope or remediation plans realistically rather than treating it as a defect specific to `///` syntax.

## 11. Catching Placement Errors with `javac -Xlint:dangling-doc-comments`

**Current JDK 23 feature:** `-Xlint:dangling-doc-comments` was added via **JDK-8303689**; it is a **compiler lint for documentation comment placement**, not a JEP 467 preview flag.

Command:

~~~bash
javac -Xlint:dangling-doc-comments Shipment.java
~~~

It can warn for cases such as:

- A documentation comment intended for a **class** placed before `package`/`import`.
- A documentation comment placed **after an annotation or modifier** of a declaration.
- **Multiple documentation comments** adjacent to one declaration, where a comment is not the one selected.
- A `///` group split by a blank line/comment and becoming **dangling** documentation.

The JDK 23 release notes confirm this warning category and recommend `-Xlint` or `-Xlint:all`. Decorative comments like `/*** ... ***/` can also be flagged as unintended doc comments; change them to regular comments instead of suppressing all warnings.

### 11.1. Distinguishing Two Kinds of Checks

| Tool | Primary Issues | Example |
| --- | --- | --- |
| **`javac -Xlint:dangling-doc-comments`** | **Placement** of dangling/misplaced comments | `///` after `@Deprecated`, class doc before `import` |
| **`javadoc -Xdoclint:all`** | **Content and references** in documentation | Missing `@param`, unresolved `{@link ...}`, bad HTML |
| **Inspecting real HTML** | Layout, meaning, usability | Wrong heading level, hard-to-read table, comment attached to wrong item |

**Do not** assume `-Xdoclint:all` automatically replaces the compiler lint for all dangling comment cases: use **both** in your documentation review workflow.

### 11.2. Should You Use `@SuppressWarnings("dangling-doc-comments")`?

The compiler supports suppression in appropriate scopes, but **using it to mask comment placement mistakes when writing new API docs is discouraged**. Fixing the placement is clearer and safer:

~~~java
// Wrong intent: class description sits before import.
/// This is the API.
import java.util.List;
public class Example { }

// Correct: import first, documentation adjacent to class.
import java.util.List;
/// This is the API.
public class Example { }
~~~

The two snippets above are **separate illustrations**; do not paste both into one file and compile due to duplicate declarations/imports. To test a runnable example, place one of them into an appropriate file.

## 12. Checklist for Placing Comments Before Declarations

| Declaration Type | Correct Position for `///` | Examples to Avoid |
| --- | --- | --- |
| **Top-level class/interface/record/enum** | After `package` and `import`, before annotations/modifiers/keyword | Placing class doc before `package` |
| **Nested class/interface/enum/record** | Immediately before nested declaration inside outer type | Placing doc inside nested type body |
| **Field** | Before field's modifiers/annotations | Trailing `///` after `;` |
| **Constructor** | Before annotations/modifiers or constructor name | `///` inside parameter list |
| **Method** | Before method's annotations/modifiers | `///` after `@Override` |
| **Enum constant** | Before constant name | `///` after constant's comma |
| **Record** | Before `record` keyword; component docs via `@param` | Inserting doc comments arbitrarily between components |
| **Package** | In `package-info.java`, before `package` or package annotation | Writing class docs at top of file thinking they are package docs |
| **Module** | In `module-info.java`, before `module`/module annotation | Placing documentation inside `module { }` block |
| **Annotation interface element** | Before element declaration | Inserting `///` after modifier |

**There is no way to attach Javadoc to an ordinary statement** such as `if`, `for`, `return`, or a local variable inside a method. They are not among the API declarations recognized by the standard doclet for exporting documentation. Use `//` to explain internal logic if needed.

## 13. Debugging Scenarios: Why Did Documentation Not Appear?

### Scenario A — `///` Group Split by a Blank Line

~~~java
/// Summary intended for class.

/// Additional details.
public class MissingSummary { }
~~~

**Symptom:** HTML only shows `Additional details`, missing the intended summary.

**Fix:** replace the true blank line with `///` to keep it as **one contiguous group**.

### Scenario B — Annotation Preceding the Comment

~~~java
@Deprecated
/// This documentation is placed too late.
public class AnnotationFirst { }
~~~

**Symptom:** compiler lint warns or Javadoc ignores the comment.

**Fix:** move `///` above `@Deprecated`.

### Scenario C — Class Docs at Top of File, Above Imports

~~~java
/// Documentation intended for Demo but placed before import.
import java.util.List;

public class Demo { }
~~~

**Symptom:** class `Demo` does not receive the documentation at the top of the file.

**Fix:** move the `///` block down immediately before `public class Demo`.

### Scenario D — Two Docs for the Same Element

~~~java
/// First version.
/** Second version. */
public class DuplicateDocs { }
~~~

**Symptom:** only one part of the documentation appears.

**Fix:** merge into **one** comment block; if Markdown is needed, convert all content to `///`.

### Scenario E — Output Missing Private Field Description

~~~java
public class HiddenField {
    /// Internal-only data.
    private int secretCounter;
}
~~~

**Symptom:** default HTML page does not show `secretCounter`.

**Fix:** check `javadoc` visibility level; use `-private` in labs if you want to see implementation docs. **Do not** change private to public just to make documentation visible.

### Scenario F — Markdown Syntax Differs from README

~~~java
/// | Key | Value |
/// | --- | --- |
/// | A | 1 |
public class TableDemo { }
~~~

**Symptom:** Markdown table renders differently from GitHub libraries or lacks a caption.

**Fix:** check **standard doclet** capabilities. Simple pipe tables are supported; if a table needs a caption or complex accessibility markup, use appropriate HTML or restructure the content.

## 14. Difference Between Declaration-Attached `///` Docs and Standalone Markdown

Two cases are **both supported by Javadoc**:

| Form | Where It Lives | Role |
| --- | --- | --- |
| **`///` comment** | Before a declaration in `*.java` | Attaches to a specific Java element |
| **`doc-files/*.md`** | In the package's `doc-files` directory | Supplemental info page, **not attached to a declaration via `///` syntax** |

Example **supplemental Markdown content file**:

~~~text
src/main/java/com/example/api/doc-files/migration.md
~~~

Inside it you can place headings, links, and Javadoc tags per standard doclet rules. However, do not put `///` at the start of every line in a `.md` file: **`///` is for comments inside Java source files**.

A historical mechanism like `package.html` is still accepted by tools for compatibility, but new documentation should use **`package-info.java`** and `///`. This aligns with the goal of **not treating legacy mechanisms as current recommendations**.

## 15. Maintenance Across JDK Upgrades: Do Not Misuse Preview Flags

| JDK | Status of `///` Markdown Javadoc | Usage |
| --- | --- | --- |
| **JDK 22 and earlier** | JEP 467 standard not yet present | Keep `/** ... */` if compatibility with older Javadoc tools is needed |
| **JDK 23** | **JEP 467 final/standard** | Write `///`, run `javadoc` without preview |
| **JDK 24** | Continues standard | Use `///` and other tool improvements; do not alter syntax just to “move to 24” |
| **JDK 25/26/27** | Continues standard | Verify docs and output with actual tools, maintain lint/doclint |

**If a project compiles targeting Java 17 while running builds on JDK 25/27:**

- Java 17 source can still be compiled with `javac --release 17` when not using newer APIs/language features, but `///` documentation syntax relates to **JDK 23+ tooling**.
- Do not assume a JDK 17 `javadoc` tool understands `///`. If project docs must still be built by JDK 17, use `/** ... */` for code supporting that build path or upgrade the Javadoc toolchain itself.
- Do not rely only on `java --version`: check **`javadoc --version`** and the actual compiler version in IDE/CI.
- Other Java 23 preview JEPs do not make `///` a preview feature. Conversely, standard `///` does not exempt source using other preview features from preview flags.

**Recommendation:** for new applications and libraries targeting modern Java, use a JDK version with an appropriate support policy, enable Javadoc lint in CI, and review output HTML. Java 23 is the starting milestone for the syntax; you do not need to stay on Java 23 as a production runtime just to use `///`.

## 16. CI and Code Review Verification Workflow

A lightweight but durable workflow:

~~~text
Source .java
   │
   ├── Check compiler warnings:
   │      javac -Xlint:dangling-doc-comments
   │
   ├── Check Javadoc content:
   │      javadoc -Xdoclint:all
   │
   ├── Open HTML pages:
   │      class / member / package / module pages
   │
   └── Review doc contract:
          parameters, return values, exceptions, links, visibility
~~~

**Review checklist:**

1. JDK toolchain ≥23 for files using `///`.
2. Comment sits immediately before the **first token of the element**.
3. If annotations exist, the comment sits **above the first annotation**.
4. All internal blank lines in the group carry the `///` prefix.
5. No `//` or `/** ... */` is inserted inside a group expecting them to join.
6. Class documentation sits **after `package/import`**; package docs use `package-info.java`.
7. Module docs in `module-info.java` sit immediately before the declaration.
8. Every public method has `@param`/`@return`/`@throws` matching the API contract.
9. `[Type]` and `{@link ...}` links resolve properly in output.
10. Markdown fenced blocks, headings, tables, and HTML readability are checked.
11. Do not make private fields public just to see their docs.
12. Do not confuse compiler lint with DocLint, or assume clean source compilation means perfect docs.

## 17. Practice Exercises

**Exercise 1 — Contiguous group.** Write a three-paragraph `///` comment. Try a true blank line between paragraphs 1 and 2; compare output, then fix it with a `///` line.

**Exercise 2 — Before annotation.** Create a method with `@Deprecated(since="23")`; intentionally place `///` after the annotation, enable `-Xlint:dangling-doc-comments`, then move it above the annotation.

**Exercise 3 — Class after imports.** Create `package com.example.api;` and `import java.util.List;`; try placing the class documentation comment at the top of the file, then move it down immediately before the class. Compare HTML.

**Exercise 4 — Record.** Create `record Customer(String id, String fullName)` with `///` before the declaration and `@param id`, `@param fullName`. Add a separately documented method.

**Exercise 5 — Enum.** Create `enum Priority { LOW, NORMAL, HIGH }`; place a `///` group before each enum constant. Check whether the HTML page describes each constant.

**Exercise 6 — Constructor.** Create a class with a constructor that validates inputs, `@param`, and `@throws`. Place the comment before the constructor, then try moving it into the parameter list to observe misplacement.

**Exercise 7 — Two doc comments.** Place `/** ... */` immediately before a `///` group and then a class declaration; predict which block is used. Swap their order and run again.

**Exercise 8 — `package-info` and `module-info`.** Create a minimal modular project, placing `///` before `package` and before `module` in the properly named files. Generate docs for the package and module, and verify descriptions appear on the right pages.

**Exercise 9 — Markdown code.** Inside `///`, use a Markdown fence containing `/*...*/`, `*/`, and a `System.out.println` call. Explain why `///` can hold those characters without closing the comment.

**Exercise 10 — JavaDoc tags.** Write a comment using `[String]`, `{@link java.lang.String#strip()}`, `@param`, `@return`, and an inline code span containing literal `@param`. Check links and tags.

**Exercise 11 — Visibility.** Create a public class with a private field and a public getter. Compare default `javadoc` with `javadoc -private`; distinguish visibility issues from placement issues.

**Exercise 12 — CI.** Write a verification plan using `javac -Xlint:dangling-doc-comments` and `javadoc -Xdoclint:all`, requiring HTML inspection for public API docs. Propose how to handle warnings in legacy code without suppressing everything.

**Exercise 13 — Older JDK.** A repo uses JDK 17 to build HTML but wants to add `///`. Evaluate two options: maintaining `/** ... */` or upgrading the Javadoc toolchain in CI and testing output; do not attach `--enable-preview` as a workaround.

## 18. Quick Check Questions

| Question | Answer |
| --- | --- |
| Which JEP introduced Markdown Javadoc to Java? | **JEP 467, JDK 23, standard** |
| Does `///` require `--enable-preview` on JDK 23? | **No** |
| What happens with a completely blank line between `///` lines? | **Splits the comment into two groups** |
| What must you write for an internal blank line inside a comment? | A line containing only **`///`** (which may follow indentation) |
| Does `///` after `@Override` attach to the method properly? | **No;** it must be placed before the annotation |
| Where should class docs be placed if imports exist? | **After imports**, immediately before the class |
| Which file holds package documentation? | **`package-info.java`**, before `package` |
| Which file holds module documentation? | **`module-info.java`**, before `module` |
| Do two doc comments before a class stack together? | **No, the comment closest to the declaration is chosen** |
| Which tool catches misplaced doc comments? | **`javac -Xlint:dangling-doc-comments`** |
| Which tool checks Javadoc references/tags? | **`javadoc -Xdoclint:all`** |
| Can `///` contain Markdown tables and code fences? | **Yes**, per syntax supported by the standard doclet |
| Does a `///` comment inside a method body become API docs? | **No**, it does not precede a Javadoc-recognized declaration |
| Must `doc-files/help.md` add `///` before each line? | **No**, it is a standalone Markdown file |
| Can code targeting JDK 27 use `///`? | **Yes**, standard since JDK 23 |

## 19. Official Resources Worth Reading

1. [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): goals, introduction of `///` syntax, and standard status from JDK 23.
2. [Oracle JDK 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): recognition conditions, **placement before the start of a declaration**, contiguous groups, multiple comment types, and package/module placement.
3. [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): cross-check that `///` rules remain in effect on newer JDKs.
4. [Oracle JDK 24 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html): practical guide to CommonMark, Markdown links, tables, Javadoc tags, code fences, and `doc-files/*.md`.
5. [Oracle JDK 23 — `javadoc` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): placement, `-Xdoclint`, visibility/output, and interaction with compiler lint.
6. [Oracle JDK 23 — `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `-Xlint:dangling-doc-comments` and `-Xdoclint`.
7. [Oracle JDK 23 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): change **JDK-8303689** adding misplaced comment warnings.
8. [Oracle JDK 27 — `javadoc` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): verifying `javadoc` functionality on current JDKs.
9. [Java SE 23 — `Elements.getDocCommentKind`](https://docs.oracle.com/en/java/javase/23/docs/api/java.compiler/javax/lang/model/util/Elements.html): compiler API distinguishing doc comments and `///` handling.
10. [CommonMark Specification](https://spec.commonmark.org/): Markdown syntax foundation used by the standard doclet (with Javadoc-specific extensions).

**Remember:** `///` is **standard Markdown Javadoc from JDK 23**, requiring no preview. Every line of the same comment must be **contiguous**; for an internal blank line, write a `///` line. The comment must stand **before the first annotation/modifier/token of the declaration**, not after part of the declaration. Class docs go after package/import; package docs belong in `package-info.java` and module docs in `module-info.java`; if multiple comments exist, only the **comment closest to the declaration** is used. To catch real bugs, use **`javac -Xlint:dangling-doc-comments`**, **`javadoc -Xdoclint:all`**, and **inspect the generated HTML pages**. All of this remains applicable to modern JDKs and does not depend on preview features that have since changed.

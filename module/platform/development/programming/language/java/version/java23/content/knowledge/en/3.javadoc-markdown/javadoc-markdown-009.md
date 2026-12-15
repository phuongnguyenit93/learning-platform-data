# Combining Markdown with `@param`, `@return`, `@throws`, and Inline Tags

## 1. Why Combine Markdown and Javadoc Tags?

**JEP 467 — Markdown Documentation Comments** brings `///` syntax to the Javadoc tool as an **official feature since Java 23**, not preview or incubator. A contiguous group of `///` lines placed immediately before a Java declaration can contain **CommonMark**, simple tables, Javadoc **block tags** (`@param`, `@return`, `@throws`), and **inline tags** (`{@link}`, `{@code}`, `{@inheritDoc}`, etc.).

For Java libraries, this combination delivers two benefits at once: **readable source comments** and **structured HTML API documentation**. Markdown supplies descriptions, headings, lists, and examples; tags tell `javadoc` about parameters, return values, exceptions, and links to Java elements.

This lesson belongs to the **Javadoc Markdown** chapter of module **`JAVA_VERSION_JAVA23`**, focusing on Java 23 capabilities that **still apply to modern Java**. You will learn how to:

1. Write Markdown comments following contiguous `///` rules.
2. Use `@param`, `@return`, and `@throws` as **block tags** at the end of a comment while using Markdown inside tag descriptions.
3. Combine `{@link}`, `{@linkplain}`, `{@code}`, `{@literal}`, `{@return}`, and `{@inheritDoc}`.
4. Understand where tags **are processed** versus where they remain **literal text**.
5. Generate docs with `javadoc`, enable `-Xdoclint:all -Werror`, and inspect generated HTML.

> **Status as of November 2026:** Markdown Javadoc has been **final since JDK 23** and remains used on JDK 24–27. JDK 23 and 24 are older non-LTS releases, suitable only for reproducing lessons/migrations. For new libraries, use a supported JDK such as **JDK 25 LTS**; **no `--enable-preview`, `--add-modules`, or incubator APIs are needed** just to write `///`.

## 2. Two Documentation Comment Styles Still Valid

| Style | Source Form | How Processed |
| --- | --- | --- |
| **Traditional** | `/** ... */` | Text, HTML, and Javadoc tags per traditional rules; **does not** parse the whole comment as CommonMark |
| **Markdown Javadoc** | Consecutive lines starting with `///` | CommonMark, simple GFM pipe tables, extended Markdown links, and **Javadoc tags** |

**Traditional style remains valid:**

```java
/**
 * Converts a value to its decimal text form.
 *
 * @param value the input integer
 * @return its decimal representation
 */
public static String asText(int value) {
    return Integer.toString(value);
}
```

**Markdown style standardized since Java 23:**

```java
/// Converts an integer to its **decimal string** form.
///
/// - No side effects.
/// - See also [Integer#toString(int)].
///
/// @param value integer to convert
/// @return decimal string, e.g., `"42"`
public static String asText(int value) {
    return Integer.toString(value);
}
```

In the second example, `@param` and `@return` remain **block tags**; `**...**` and code spans inside their content render as Markdown. `[Integer#toString(int)]` is **Javadoc's extended Markdown reference link** to a Java element, not mere bracketed text.

### Important `///` Rules

- Each line may start with whitespace followed by **three slashes** `///`; lines form one **contiguous group**.
- Blank lines **inside** a comment must be `///`, without plain blank lines inserted in between.
- The comment must appear **immediately before a declaration** (module, package, class, interface, field, constructor, method, etc.), not inside a method body.
- Javadoc normalizes indentation based on the least-indented line, while remaining whitespace still matters to Markdown.
- Both styles may appear in one file; if multiple doc comments sit next to one declaration, Javadoc takes the comment **closest to the declaration**.

**Wrong — group split by a plain blank line:**

```java
/// Describes purpose.

/// @param input source data
/// @return unchanged data
public static String identity(String input) {
    return input;
}
```

**Correct — keep the group contiguous:**

```java
/// Describes purpose.
///
/// @param input source data
/// @return unchanged data
public static String identity(String input) {
    return input;
}
```

Note: these are **method fragments** for illustration; a complete program appears in a later section.

## 3. Placement of Block Tags and the Main Description

A documentation comment consists of the **main description** first, followed by **block tags**:

```text
/// Short summary sentence stating what the method does.
///
/// # Details
///
/// - A Markdown point.
/// - Link to a Java API.
///
/// @param first first parameter description
/// @param second second parameter description
/// @return return value description
/// @throws SomeException condition raising the exception
```

A block tag starts at the **beginning of a line**, ignoring leading whitespace and comment prefix. **`@param`** or **`@throws`** mid-sentence is not treated as a block tag unless positioned at the start of a line. Once the **first block tag** appears, the main description **has ended**; subsequent content belongs to the latest block tag until the next block tag or the end of the comment.

Therefore, **do not** write a new explanatory paragraph after `@throws` assuming it returns to the main description. For maintainability, follow a consistent order:

1. Opening **summary sentence** (stating purpose clearly).
2. **Markdown body** containing details, examples, links, and headings.
3. **`@param` for each parameter** (including type parameters if present).
4. **`@return`** for value-returning methods.
5. **`@throws`** for documented exceptions; optionally `@since` or `@see` when genuinely helpful.

**That ordering is a readability convention**, not a claim that the parser only works in that exact order. What matters is accurate tag content placed **after the main description**.

## 4. `@param`: Documenting Parameters with Markdown

**Syntax:**

```text
/// @param paramName parameter description
```

`paramName` must match the Java-declared parameter **exactly**. Renaming `value` to `input` while forgetting `@param` leaves a broken reference in docs. Description text after the name may use **emphasis, code spans, lists**, and **links**.

```java
/// Strips Unicode whitespace from both ends of a string.
///
/// Similar to [String#strip()], yet does **not** convert
/// `null` values into empty strings.
///
/// @param value input string, **must not** be `null`.
///   Use [String#isBlank()] to check beforehand.
/// @return processed string, possibly empty
/// @throws NullPointerException if `value` is `null`
public static String normalize(String value) {
    return java.util.Objects.requireNonNull(value).strip();
}
```

In the example:

- The `@param value` description renders as Markdown, including **bold** and code spans.
- `[String#isBlank()]` is resolved by JavaDoc to `String`, producing a link.
- The next line starting with `///   Use ...` still belongs to **`@param value`'s description**, rather than returning to the body.

### Generic Parameters: `@param <T>`

A generic method can use a **type-parameter tag**:

```java
/// Retrieves the first element of a non-empty list.
///
/// @param <T> element type
/// @param values element list, **must not be empty**
/// @return element at index `0`
/// @throws java.util.NoSuchElementException if the list is empty
public static <T> T first(java.util.List<T> values) {
    if (values.isEmpty()) {
        throw new java.util.NoSuchElementException("empty");
    }
    return values.get(0);
}
```

`@param <T>` documents the **type parameter**, not an ordinary variable named `T`, whereas `@param values` is a **value parameter**. `@param <T>` is tag syntax recognized directly by Javadoc; there is **no** need to escape `<` and `>` in the tag's type-parameter name position.

**Do not add tags for nonexistent parameters** or misspell casing. For public APIs, review `@param` lists whenever refactoring method signatures.

## 5. `@return` and Inline `{@return ...}`

**`@return`** is a block tag describing the **semantics of the returned value**:

```text
/// @return result and guarantees callers need to know
```

Do not merely write “returns a list” when the return type is already `List<String>`. More important guarantees include **nullability**, **order preservation**, **mutability**, **empty cases**, and **boundary handling**.

```java
/// Splits a string using a literal delimiter.
///
/// @param input source string, must not be `null`
/// @param delimiter separator, **must not be empty**
/// @return **unmodifiable** list retaining trailing empty fields
/// @throws NullPointerException if input or delimiter is `null`
/// @throws IllegalArgumentException if delimiter is empty
public static java.util.List<String> split(
        String input, String delimiter) {
    java.util.Objects.requireNonNull(input, "input");
    java.util.Objects.requireNonNull(delimiter, "delimiter");
    if (delimiter.isEmpty()) {
        throw new IllegalArgumentException("empty delimiter");
    }
    String[] parts = input.split(
            java.util.regex.Pattern.quote(delimiter), -1);
    return java.util.List.copyOf(java.util.Arrays.asList(parts));
}
```

The two guarantees in `@return`—**unmodifiable** and **retaining trailing empty fields**—cannot be inferred from the Java signature alone, so they must be stated explicitly in the contract.

### Inline Tag `{@return}`: Already Stable

Javadoc has supported inline `{@return description}` since **JDK 16**; it behaves specially: placed at the **start of a method's main description**, it generates both the **summary sentence** and the **Returns** section without repeating block `@return`.

```java
/// {@return number of Unicode code points in the string}
///
/// @param text string to count, must not be `null`
public static int codePointLength(String text) {
    return text.codePointCount(0, text.length());
}
```

**Use only one of the two forms**: either block `@return`, or inline `{@return ...}` in the right spot. Do not use inline `{@return}` in constructor/field comments or mid-body. If a method returns `void`, **do not** write `@return`/`{@return}`.

## 6. `@throws` and `@exception`: Documenting Error Conditions

**Syntax:**

```text
/// @throws SomeException condition causing the exception
```

`@exception` is a long-standing alias for `@throws`, yet for new docs you should **standardize on `@throws`**. State the exact **condition** leading to failure rather than repeating the exception name.

**Not informative enough:**

```java
/// @throws IllegalArgumentException if an error occurs
```

**Helpful to callers:**

```java
/// @throws IllegalArgumentException if `delimiter` is empty;
///   a **non-empty** delimiter is always matched literally,
///   not interpreted as a regex pattern.
```

`@throws` descriptions can span multiple lines and use Markdown plus **inline links**. For instance, `{@link IllegalArgumentException}` in prose links to the exception type. **Javadoc does not verify whether method logic actually throws the documented exception**: separate runtime tests are needed to verify contracts, especially checked exceptions, error branches, and validation behavior.

## 7. Other Useful Inline Tags on Modern JDKs

An **inline tag** has the form `{@tagName content}`, appearing inside the main description or an appropriate block tag's description.

| Inline Tag | Purpose | How Used |
| --- | --- | --- |
| `{@link java.util.List}` | Creates an API hyperlink with a code-style label | Points to a type, method, or field |
| `{@linkplain java.util.List a list}` | Creates a hyperlink with a plain-text label | Reads naturally in prose |
| `{@code value}` | Prints literal code, escapes HTML | Symbols or short code fragments |
| `{@literal <value>}` | Prints literal text, escapes HTML | Symbols without code font |
| `{@inheritDoc}` | Inherits documentation from eligible parent method | Method overrides |
| `{@return result}` | Summary and Returns section | Only at start of method's main description |
| `{@snippet : ... }` | Code example with snippet support | When highlights/regions are needed |
| `{@value}` | Displays constant field value | Constant field documentation |

Markdown **code spans** such as `null`, `String`, or `<T>` are also handy when only presenting literal code, yet **do not auto-generate hyperlinks** to Java APIs.

### `{@link}` Inside Block Tags

```java
/// Copies a collection into an unmodifiable list.
///
/// @param values source data;
///   see {@link java.util.List#copyOf(java.util.Collection)}
///   for rules regarding null elements
/// @return an unmodifiable {@link java.util.List}
/// @throws NullPointerException if `values` is `null`
public static <T> java.util.List<T> immutableCopy(
        java.util.Collection<? extends T> values) {
    return java.util.List.copyOf(values);
}
```

`{@link}` can appear inside `@param`, `@return`, and `@throws`. For overloaded methods or generics, use valid **Javadoc reference syntax**; avoid stuffing overly complex generic signatures into labels.

### `{@code}`, `{@literal}`, and Special Characters

```java
/// If condition `x < 10`, returns {@code true}.
///
/// - Generic form is written `<T>`.
/// - Text {@literal <not-an-html-tag>} is literal text.
/// - See {@link java.util.Objects#requireNonNull(Object)}.
```

This is an illustrative documentation comment fragment. `{@code}` renders in code style, while `{@literal}` keeps text without defaulting to code font; Markdown code spans are often shorter. When inline tags contain curly braces, maintain **balanced braces** so Javadoc finds the closing delimiter.

## 8. Markdown Reference Links to Java Elements

Javadoc extends CommonMark reference links to recognize **references to Java elements**:

```java
/// See [String], [String#strip()], and [java.util.List].
///
/// Use [a collection][java.util.Collection] to display
/// a reader-friendly label.
///
/// @param text source string; see [String#isBlank()]
/// @return value of type [String]
```

- `[String]` or `[String#strip()]`: Java type/method reference generating an API link.
- `[a collection][java.util.Collection]`: Java link with custom label.
- `[Oracle](https://www.oracle.com/)`: regular Markdown link to a URL.
- `{@link java.util.List}`: traditional inline Javadoc tag equivalent for many cases.

**Rules when writing links:**

1. **The referenced element must exist/resolve.** If a short name is ambiguous, use a package-qualified name or full method signature.
2. For methods with an **array parameter**, escape square brackets inside the reference label: `[String#copyValueOf(char\[\])]`.
3. An **explicit reference definition** such as `[guide]: https://example.org` must sit in the same processed section (main description or a specific inline/block tag) as the reference using it; do not define it in the main description and cross-use it inside `@param`.
4. **Implicit Java-element references** like `[String]` need no URL definition if the Java name is valid.
5. For a plain-text label instead of code font, use `[label][String]` or `{@linkplain ...}`.

**Do not disable doclint to hide broken links.** Unresolved references must be fixed, or changed to valid URLs/identifiers in context.

### Markdown Tables in Javadoc

```java
/// | Input | Result |
/// | --- | --- |
/// | `"a"` | `"A"` |
/// | `"b"` | `"B"` |
```

Javadoc supports **simple GFM pipe tables**, though tables needing captions or complex accessibility structure may still need appropriate HTML.

## 9. Literal Code Regions Do Not Parse Javadoc Tags

Inside a **Markdown code span**, **indented code block**, or **fenced code block**, Javadoc tags **are not interpreted**.

```java
/// Example describing an annotation.
///
/// Outside code span: {@link java.lang.Override} is an API link.
/// Inside code span: `{@link java.lang.Override}` is just text.
///
/// ```java
/// @Override
/// public String toString() {
///     return "{@link java.lang.String}";
/// }
/// ```
///
/// @return result of the method carrying this comment
```

Above, `@Override` and `{@link ...}` **inside the fenced block** are merely displayed code. **After closing the fence**, `@return` at the start of the line acts as a block tag again. Every line inside the code fence must still **start with `///`** so the documentation comment group stays unbroken.

| Presentation Form | Advantage | Limitation |
| --- | --- | --- |
| Code span `code` | Short, easy to read inline | Does not automatically link to Java elements |
| Fenced block `java ...` | Easy multi-line CommonMark | Lacks specialized Javadoc snippet markup |
| `{@snippet : ... }` | Supports regions, highlighting, and snippet files | Requires snippet-specific syntax |

**Pick the simplest solution:** for a few lines of example code, code spans/fenced blocks usually suffice. When pulling sample code from standalone files or needing links/highlights, use `{@snippet}`—a Javadoc mechanism present since before Java 23, **requiring no preview**.

## 10. Complete Java Example: API Contract and Javadoc HTML

Create **`DocContractDemo.java`**. It uses **stable Java SE APIs**, requiring no preview or incubator modules:

```java
import java.util.Arrays;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.regex.Pattern;

/// A collection of string operations demonstrating **Markdown Javadoc**.
///
/// # Documentation Contract
///
/// - Uses Markdown for prose and links to [String], [List].
/// - Uses JavaDoc tags for parameters, return values, and errors.
/// - No preview needed on Java 23 or newer JDKs.
public final class DocContractDemo {
    private DocContractDemo() {}

    /// Splits a string by a **literal** delimiter.
    ///
    /// # Characteristics
    ///
    /// - Retains trailing empty elements.
    /// - Returned list is **unmodifiable**.
    /// - See [Pattern#quote(String)] for delimiter escaping.
    ///
    /// ```text
    /// split("a|b|", "|") -> ["a", "b", ""]
    /// ```
    ///
    /// @param input input string, must not be `null`
    /// @param delimiter separator, **must not be empty**;
    ///   treated literally, not as a regex
    /// @return a [List] in encounter order;
    ///   does not support adding, removing, or replacing elements
    /// @throws NullPointerException if `input` or `delimiter` is `null`
    /// @throws IllegalArgumentException if `delimiter` is empty
    public static List<String> split(String input, String delimiter) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(delimiter, "delimiter");
        if (delimiter.isEmpty()) {
            throw new IllegalArgumentException(
                    "delimiter must not be empty");
        }
        String[] parts = input.split(Pattern.quote(delimiter), -1);
        return List.copyOf(Arrays.asList(parts));
    }

    /// {@return number of Unicode code points in `text`}
    ///
    /// Distinguish [String#length()] counting UTF-16 code units
    /// from [String#codePointCount(int, int)].
    ///
    /// @param text source string, must not be `null`
    /// @throws NullPointerException if `text` is `null`
    public static int countCodePoints(String text) {
        Objects.requireNonNull(text, "text");
        return text.codePointCount(0, text.length());
    }

    /// Returns the first element of the list.
    ///
    /// @param <T> element type
    /// @param values source list, **must not be empty**
    /// @return element at index `0`
    /// @throws NullPointerException if `values` is `null`
    /// @throws NoSuchElementException if the list is empty
    public static <T> T first(List<T> values) {
        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            throw new NoSuchElementException("empty list");
        }
        return values.get(0);
    }

    /// Runs three sample checks.
    ///
    /// @param args command-line arguments, unused in demo
    public static void main(String[] args) {
        System.out.println(split("a|b|", "|"));
        System.out.println(split("a|b|", "|").size());
        System.out.println(countCodePoints("😀"));
        System.out.println(first(List.of("first", "second")));
    }
}
```

**Verifying example logic:**

- `split` uses `Pattern.quote(delimiter)` so delimiters are literal and `String.split(..., -1)` to **keep trailing empty fields**.
- `List.copyOf` returns a list **unmodifiable via the List interface**, matching `@return`.
- `countCodePoints` uses **inline `{@return}`**, without repeating a block `@return`.
- `first` has `@param <T>` for the type parameter and two `@throws` for error conditions.
- `main` returns `void`, so **no `@return` is written**.

### Compile and Run

```bash
java -version
javac -version
javac --release 23 DocContractDemo.java
java DocContractDemo
```

These commands apply when using the **JDK 23 compiler/runtime**. With **JDK 25** or **JDK 27**, use that version's compiler to build standard API source. If targeting Java 23 class files, a newer compiler still supports `--release 23` within its supported target range.

**Expected output:**

```text
[a, b, ]
3
1
first
```

Output `[a, b, ]` can look deceptive since the final element is an empty string; the next line `3` confirms **three elements** exist. The emoji has **one Unicode code point** even though it occupies two UTF-16 code units.

### Generate Javadoc HTML and Enable DocLint

```bash
# Use javadoc from JDK 23 or newer.
javadoc -encoding UTF-8 -d docs/jdk23 \
    -Xdoclint:all -Werror DocContractDemo.java
```

**Windows PowerShell** single-line command:

```powershell
javadoc -encoding UTF-8 -d docs/jdk23 -Xdoclint:all -Werror DocContractDemo.java
```

**No `--enable-preview` needed** for Markdown comments. When running on JDK 25/27, pick `docs/jdk25` or `docs/jdk27` to avoid overwriting HTML from another tool version. Verify on **`docs/jdk23/DocContractDemo.html`** (or corresponding path) that:

1. The class description renders the **heading and bullet list**.
2. `split` has **Parameters** containing `input` and `delimiter`.
3. `split` has **Returns** stating the collection is unmodifiable.
4. `split` has **Throws** listing `NullPointerException` and `IllegalArgumentException`.
5. API references like `List` and `Pattern#quote(String)` resolve into links.
6. `countCodePoints` has **Returns** even though source used `{@return ...}` instead of `@return`.
7. The code fence in `split` renders literally without turning code content into tags.

**`-Xdoclint:all`** checks groups including **syntax, reference, missing, HTML, and accessibility**; **`-Werror`** turns warnings into a failing command exit, useful for CI. A project with older docs may need existing warnings fixed before enabling strict rules. Never use `-Xdoclint:none` arbitrarily to hide broken links/tags.

## 11. Inheriting Documentation Between Traditional and Markdown Comments

`{@inheritDoc}` **does not depend** on whether the parent uses `/** ... */` or the override uses `///`. It inherits documentation from a **validly overridden method**, never copying docs between unrelated methods.

```java
import java.util.Locale;

interface Formatter {
    /**
     * Formats an input into a normalized representation.
     *
     * @param input the text to format
     * @return normalized text
     * @throws NullPointerException if input is null
     */
    String format(String input);
}

final class UpperFormatter implements Formatter {
    /// {@inheritDoc}
    ///
    /// Implementation detail: uses [String#toUpperCase(java.util.Locale)]
    /// with [Locale#ROOT].
    @Override
    public String format(String input) {
        return input.toUpperCase(Locale.ROOT);
    }
}
```

**What happens?**

- The interface documents using **traditional comments**.
- The override uses **Markdown `///`** and inline `{@inheritDoc}`.
- Javadoc inherits the description, Parameters, Returns, and Throws from the parent method while appending implementation details to the main description as appropriate.

**Practical note:** if an override **changes constraints or exception handling**, do not merely inherit outdated text when it no longer holds. Document contract changes explicitly and verify with DocLint.

### `{@inheritDoc}` Inside a Block Tag

```java
/// Converts text to uppercase.
///
/// @param input {@inheritDoc}
/// @return {@inheritDoc}
/// @throws NullPointerException {@inheritDoc}
public String format(String input) {
    return input.toUpperCase(java.util.Locale.ROOT);
}
```

This is a **method fragment of a class implementing `Formatter`**, not a standalone complete file. `{@inheritDoc}` inside `@param`/`@return`/`@throws` **inherits specific descriptions**, which does not mean every comment with that tag is valid—use it only when an eligible parent method/member exists to inherit from.

## 12. Tricky Cases: Multiline Tags, Markdown Lists, and `@` Position

### Multiline `@param` with a List

**A block tag can span multiple lines, even multiple Markdown blocks.** This is useful when a parameter has several constraints:

```java
/// Writes data according to configured options.
///
/// @param options configuration set, where:
///
///   - `retryCount` must be non-negative.
///   - `timeout` must be greater than `0`.
///   - `charset` should be UTF-8 for text data.
///
/// @throws IllegalArgumentException if any required
///   value falls outside its valid range
```

This is an **illustrative comment snippet** without the method signature. The empty `///` line and subsequent list **do not** end `@param`; only `@throws` starts a new block tag. When putting a list inside a tag, inspect HTML because **CommonMark indentation** decides whether it is a list or indented code.

### Distinguishing `@` in Prose from Block Tags

A block tag is recognized when `@tagName` sits at the **start of a content line**. Example:

```java
/// Email values may contain @, such as a@example.org.
///
/// `@param` inside a code span is display text.
///
/// @param email required address
/// @return address after stripping excess whitespace
```

To start a line with `@` **without** creating a tag, place it **inside a code fence** or use HTML entity **`&#064;`** where appropriate. Do not write `/// @param ...` as a literal example outside a code block expecting Javadoc to ignore it as a block tag.

### Method Names, Links, and Tags Inside Description Blocks

When referring to the method itself being documented:

```java
/// Uses [#normalize(String)] to process data.
///
/// @param input input content, see {@link java.util.Objects}
/// @return resulting string; see [String#strip()]
```

**`[#normalize(String)]`** resolves only if the enclosing type actually declares a matching **`normalize(String)`** method. This is a **reminder about reference checks**, not a comment attached to a class in this example. When unsure about overload names, use a fully qualified method name or inspect generated HTML.

## 13. Controlling Javadoc Quality in Projects

### 13.1. What DocLint Checks vs. Does Not Check

| Group | Can Check | Should Not Be Treated as Proven |
| --- | --- | --- |
| **syntax** | Tag structure, Javadoc comment syntax | Algorithmic correctness |
| **reference** | Java elements targeted by `{@link}` or Markdown references | Long-term stability of external URLs |
| **missing** | Missing comments/tags per visibility and doclint rules | Whether API semantics are explained sufficiently |
| **html** | Certain HTML errors inside documentation | Cross-browser rendering differences |
| **accessibility** | Detectable structural issues | All needs of assistive technology users |

**Recommended workflow:**

1. Run unit/integration tests for **actual method behavior**.
2. Generate Javadoc using the **exact toolchain used for releases**.
3. Enable **`-Xdoclint:all -Werror`** in documentation check jobs once baseline warnings are resolved.
4. Inspect **generated HTML** to confirm Summary, Parameters, Returns, Throws, and hyperlinks.
5. Whenever changing method signatures or generic type parameters, update `@param` and links, then re-run the documentation job.
6. When upgrading JDK/doclet, compare the **documentation contract** rather than expecting byte-for-byte HTML equivalence across versions.

### 13.2. Tools and Versions Must Be Kept Distinct

```bash
# Use the same JDK when reproducing Java 23:
java -version
javac -version
javadoc --version

# Doc job in CI:
javadoc -encoding UTF-8 -d docs/api \
    -Xdoclint:all -Werror DocContractDemo.java
```

`javac --release 23` on a newer JDK sets the **language/API/class-file target**—it **does not** make JDK 22-and-earlier `javadoc` understand `///`. If a build server hosts multiple JDKs, invoke the **exact `bin/javadoc`** of the intended JDK, or configure Maven/Gradle Javadoc toolchains explicitly.

**With Maven:** use a **Maven Javadoc Plugin** version compatible with the target compiler/toolchain JDK, and configure DocLint per project policy. **With Gradle:** configure the `Javadoc` task with the right Java Toolchain/Javadoc tool. Never assume `maven.compiler.release` or `java.sourceCompatibility` automatically selects the `javadoc` binary.

**If using a custom doclet:** `///` Markdown support may differ from the **standard doclet**. JEP 467 and the Javadoc guide specify **standard doclet** behavior, so verify your plugin/doclet.

### 13.3. Migrating Legacy Docs to Markdown

You do not need to convert all `/** ... */` to `///` at once. Both styles can coexist, even when **an override inherits docs from an older interface**. Migrate incrementally by these principles:

- Prioritize **public APIs** currently being modified or hard to read.
- Preserve the **meaning** of `@param`, `@return`, `@throws`; modernize presentation without altering contracts.
- Convert ordinary HTML lists/paragraphs to Markdown, yet **never blindly convert** complex tables with captions/accessibility.
- Switch API links to **resolvable** `{@link}` or Markdown reference links.
- Review **summary sentences** and block-tag sections before committing.
- Check that `///` groups are not broken by blank lines, formatters, or linters.
- Use **source control diffs** to ensure new docs do not drop existing exceptions or edge-case conditions.

**Do not stuff Markdown syntax inside `/** ... */` hoping the doclet infers CommonMark.** Use `///` for standard Markdown Javadoc syntax, or keep traditional comments with HTML/Javadoc tags, which remain fully supported.

## 14. Common Mistakes and Troubleshooting

| Issue | Typical Cause | Fix |
| --- | --- | --- |
| `///` does not render Markdown in HTML | Running pre-JDK 23 `javadoc` or unsupported doclet | Use **JDK 23+ standard doclet** and verify toolchain |
| Opening paragraph lost | Plain blank line split two `///` groups | Replace with a `///` line |
| `@param` renders as text or is ignored | Tag written in wrong spot or inside code fence | Place tag at start of line **outside code fence**, after main description |
| `@return` merges into `@throws` | Wrong line start or tag swallowed into code block | Fix block tag placement, inspect HTML |
| DocLint reports unknown parameter | Name in `@param` mismatches method signature | Fix name, including casing |
| Generic docs miss type parameter | Forgot `@param <T>` | Document type parameter when API declares `<T>` |
| Javadoc has two Returns descriptions | Used both `{@return}` and `@return` redundantly | Pick **one** style |
| Used `@return` on `void` method | No return value exists | Remove `@return`; describe side effects and exceptions |
| `@throws` says “if an error occurs” | Lacks specific condition | State exact input/state triggering the error |
| `{@link}` appears verbatim in HTML | Tag sits inside code span/fence | Move outside literal code for a real link |
| `[Type#method()]` fails to resolve | Wrong name, signature, import, or visibility | Fix reference; use fully qualified name when needed |
| Link to array-parameter method fails | Forgot to escape `[`/`]` inside Markdown reference | Example `[String#copyValueOf(char\[\])]` |
| Prose after `@throws` merges into Throws | Main description cannot resume after block tags | Move description above all block tags |
| `{@inheritDoc}` produces no content | No eligible parent method or no parent docs | Write docs directly or fix inheritance source |
| Markdown table fails accessibility | Pipe table lacks needed captions/semantics | Use HTML table with valid caption/headers |
| Javadoc job fails with `-Werror` | DocLint warnings or doclet mismatch | Fix root cause; only relax checks deliberately |
| Upgraded Java 23 to 25 yet kept preview flag for `///` | Mistook Markdown Javadoc for preview | Remove unnecessary flag; `///` has been final since JDK 23 |

## 15. Practice Exercises

### Exercise 1 — Fix a Split `///` Group

Given a comment with a plain blank line between body and `@param`. **Fix:** replace that blank line with **`///`**. Then regenerate Javadoc and confirm both main description and Parameters appear.

### Exercise 2 — Document the Exact Contract

A method returns an unmodifiable `List<String>` and always retains trailing empty elements. A **good `@return` sentence** must state **both** guarantees, not just “returns a list.”

### Exercise 3 — Type Parameter

What must `public static <T> T first(List<T> values)` document? **`@param <T>`** for the type, **`@param values`** for the list, and **`@return`** plus `@throws` for empty/null cases.

### Exercise 4 — Inline `{@return}`

Should you write both `{@return result}` at the top of a method comment and block `@return result`? **No**: the inline tag already builds the Returns section. Pick one consistently.

### Exercise 5 — Code Fence

If a fenced Java code block contains `@Override` and `{@link String}`, does Javadoc treat them as block/inline tags? **No**; they are literal code inside the Markdown fence.

### Exercise 6 — API Reference

To reference `String.copyValueOf(char[])` with a Markdown link, what must you escape? **Both square brackets** of the array type inside the reference label: `[String#copyValueOf(char\[\])]`.

### Exercise 7 — Comment on Method Override

Can an interface use `/** ... */` while an implementation uses `/// {@inheritDoc}`? **Yes**, when it is a valid override and inheritable documentation exists.

### Exercise 8 — Choosing Tools

An app runs JDK 25 while CI invokes `javadoc` from JDK 22; should you add `--enable-preview` to parse `///`? **No**. Select an appropriate **JDK 23+ `javadoc` tool**; Markdown Javadoc is final and needs no preview.

### Checklist Before Merging Documentation

- [ ] Verified `java -version`, `javac -version`, and **`javadoc --version`**.
- [ ] Every Markdown doc comment has **contiguous** `///` lines, including blank lines.
- [ ] Clear **summary sentence** and Markdown body precede block tags.
- [ ] Each `@param` matches its formal parameter; type parameters use `@param <T>` when present.
- [ ] Value-returning methods have `@return` or inline `{@return}` in the right spot.
- [ ] `@throws` states **error conditions**, not merely repeating exception names.
- [ ] No active Javadoc tags placed inside code spans/fences.
- [ ] All `{@link}`/Markdown API links resolve.
- [ ] `{@inheritDoc}` used only in overrides with parent documentation.
- [ ] Chose code fences, snippets, or HTML by need; avoid overcomplicating examples.
- [ ] Ran `javadoc -Xdoclint:all -Werror` per policy and inspected **actual HTML**.
- [ ] No preview/incubator flags used for Markdown Javadoc final since Java 23.

## Official Documentation Still Applicable

1. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): official `///` syntax since Java 23, combining CommonMark and Javadoc tags.
2. [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): contiguous `///` lines, Markdown tables, links, code blocks, and block/inline tags.
3. [Oracle Java 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): main description, `@param`, `@return`, `@throws`, `{@link}`, `{@inheritDoc}`, and references.
4. [Oracle Java 23 — The `javadoc` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): `-encoding`, `-d`, `-Xdoclint:all`, and `-Werror`.
5. [Oracle Java 25 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html): Markdown Javadoc behavior continuing in LTS JDK.
6. [Oracle Java 25 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): linking Java elements, tag positions, and CommonMark interactions on newer JDKs.
7. [Oracle Java 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): verifying standard syntax remains in use on JDK 27.

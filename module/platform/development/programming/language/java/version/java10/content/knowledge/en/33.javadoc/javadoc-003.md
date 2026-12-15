# Distinguishing Explicit Summaries from First-Sentence Inference in Javadoc

## 1. Why Does Javadoc Need a Short Summary?

When reading Java API documentation, users usually look at the **Class Summary**, **Method Summary**, **Field Summary**, or search results before diving into the long description. Each row in a table needs a **summary**, short enough to tell the reader what the API does.

The JDK `javadoc` tool has two ways to choose an element's summary:

1. **Infer from the first sentence of the main description** when the author does not specify an explicit summary.
2. **Take the content from the `{@summary ...}` inline tag** when this tag appears **right at the beginning of the main description** of the Javadoc comment.

Example of a method:

~~~java
/**
 * Returns a greeting for the user's name.
 * Leading and trailing whitespace is stripped from the name.
 *
 * @param name the recipient's name
 * @return the greeting
 */
public static String greet(String name) {
    return "Hello, " + name.strip() + "!";
}
~~~

Without a dedicated tag, the tool typically infers the summary from the first sentence:

~~~text
Returns a greeting for the user's name.
~~~

You can choose the summary explicitly by writing:

~~~java
/**
 * {@summary Creates a short greeting from a normalized name.}
 * The method removes leading and trailing whitespace from the name
 * before assembling the greeting string.
 *
 * @param name the recipient's name
 * @return the greeting
 */
public static String greet(String name) {
    return "Hello, " + name.strip() + "!";
}
~~~

In this case, the summary is taken from the **tag's content**, without guessing the first-sentence boundary of the longer description.

**Java 10 connection:** the **`{@summary}` tag was added in JDK 10** under enhancement **JDK-8173425**. Oracle Java SE 17, 25, and 26 still describe this tag in the **Documentation Comment Specification for the Standard Doclet**. Therefore, this is a Javadoc feature **still supported today**, not deprecated syntax or something requiring replacement by an internal API.

This lesson explains the difference between the two mechanisms, how to place the tag properly, the limits of first-sentence detection algorithms, a runnable Java 17+ example, and how to inspect **actual Javadoc HTML**.

## 2. Identifying Main Description, Inline Tags, and Block Tags

### 2.1. Which Comments Are Javadoc?

~~~java
// A single-line regular comment; does not generate API documentation.

/* Regular multi-line comment. */

/**
 * This is a Javadoc comment for the declaration immediately following it.
 */
public class Example {
}
~~~

The traditional `/** ... */` syntax is a **documentation comment**. The `javadoc` tool uses it to generate documentation for classes, interfaces, records, enums, fields, constructors, methods, packages, or modules when sources and configuration match.

A `// ...` comment, even if it contains the word `summary`, plays no role in automatically creating a summary entry in standard Javadoc.

### 2.2. The Main Description and Tags

~~~java
/**
 * Short descriptive sentence for the method.
 * Subsequent description explains conditions.
 *
 * <p>This is a more detailed paragraph.
 *
 * @param text the input string
 * @return the length of text
 * @throws NullPointerException if text is null
 */
public static int length(String text) {
    return java.util.Objects.requireNonNull(text).length();
}
~~~

Here:

- The **main description** starts at the beginning of the comment content and ends before the **first block tag**.
- The default summary is taken from the **first sentence of the main description**.
- **Block tags** such as `@param`, `@return`, `@throws` start at the beginning of a line (ignoring decorative `*` characters and whitespace) to add structured documentation.
- **Inline tags** have the form `{@name content}` inside a descriptive paragraph, such as `{@code ...}`, `{@link ...}`, and `{@summary ...}`.
- The main description **does not continue** after a block tag.

This very distinction explains why placing `{@summary}` inside `@param` has no effect on choosing the API summary.

### 2.3. Easily Confused Syntax

| Written in Comment | Kind | Purpose |
| --- | --- | --- |
| `{@summary Short description.}` | Inline tag | Selects the API summary when at the start of the main description |
| `@summary Short description.` | Not standard summary syntax | Do not use as a substitute |
| `@param name ...` | Block tag | Explains a parameter |
| `@return ...` | Block tag | Explains the return value |
| `@throws Exception ...` | Block tag | Explains an exception |
| `{@code expression}` | Inline tag | Renders code appropriately |
| `{@link java.lang.String}` | Inline tag | Creates an API link |
| `{@inheritDoc}` | Inline tag | Inherits part of documentation per Javadoc rules |

Do not write `@summary` on its own line expecting the standard doclet to treat it as a summary. The exact tag name is **`{@summary ...}`**, with curly braces.

## 3. Default Mechanism: Inferring Summary from the First Sentence

### 3.1. Simple Case

~~~java
/**
 * Computes the sum of two integers. The function does not mutate
 * the received arguments.
 *
 * @param a first number
 * @param b second number
 * @return the sum of a and b
 */
public int add(int a, int b) {
    return a + b;
}
~~~

The summary inferred from the first sentence:

~~~text
Computes the sum of two integers.
~~~

"The function does not mutate the received arguments" belongs to the full description; `@param` and `@return` are presented separately.

**This remains a valid mechanism in modern JDKs.** You do not need to add an explicit tag to every Javadoc comment if the first sentence is already concise, meaningful, and detected accurately by the tool.

### 3.2. "First Sentence" Is Not Simply Text Up to the First Period

Examples that can make sentence-boundary detection tricky for the tool:

~~~text
Supports configuration syntax v2.1 in test environments.
~~~

The period between `2` and `1` is **not** a sentence terminator.

~~~text
Returns the formatted name for Dr. Smith. The method is pure.
~~~

The period after `Dr.` is part of an abbreviation.

Periods can also appear inside class names like `com.example.Service`, filenames like `config.properties`, URLs, or API names. An overly naive algorithm that splits right after the first period can produce a meaningless summary.

Oracle JDK 10 Release Notes explain that standard Javadoc defaults to a **heuristic** for detecting the first sentence (either a simple algorithm or `java.text.BreakIterator`), which sometimes detects the wrong endpoint. That is why `{@summary}` was added.

### 3.3. `-breakiterator` and Locale

`javadoc` still provides the option:

~~~bash
javadoc -breakiterator ...
~~~

It requests using `java.text.BreakIterator` to locate sentence boundaries. According to the Javadoc tool documentation, the default strategy can vary by **locale**: English typically uses the simple algorithm when the option is omitted, while other locales may use `BreakIterator` by default.

Therefore:

- Do not assume the same string splits at the exact same spot across all JDKs and locales.
- Do not test Javadoc using a regex that "grabs text before the first period".
- Do not assume `-breakiterator` fixes every abbreviation: sentence iterators also have edge cases.
- When you need a summary with deterministic content, place `{@summary}` in the right spot.

### 3.4. Question Marks, Exclamation Marks, and HTML Structure

A description starting with a question:

~~~java
/**
 * Is the service ready? The method checks
 * operating conditions.
 */
public boolean ready() {
    return true;
}
~~~

You cannot guarantee every default configuration produces the same summary with a question mark. With HTML blocks or Markdown doc comments in newer JDKs, boundary detection rules also have nuances.

If it matters that the Summary always describes the functionality, write:

~~~java
/**
 * {@summary Checks the readiness status of the service.}
 * The method does not mutate internal state.
 */
public boolean ready() {
    return true;
}
~~~

## 4. Explicit Summary with `{@summary ...}`

### 4.1. Definition Still Applied Today

According to the Oracle Documentation Comment Specification JDK 25/26:

~~~text
{@summary text}
~~~

This inline tag specifies the summary content as an **alternative** to inferring the summary from the first sentence. It **only has summary-selection meaning when placed at the beginning of the main description**.

Example:

~~~java
/**
 * {@summary Retrieves a record by identifier.}
 * The result may be empty if no record is found.
 */
public String find(String id) {
    return id;
}
~~~

The summary does not depend on the text of the explanation that follows. The text inside the tag is still **rendered as part of the description** on the detail page.

### 4.2. Proper Placement

Correct:

~~~java
/**
 * {@summary Maps a status to the label READY or WAIT.}
 * The labels are independent of the active locale.
 */
public String label(boolean ready) {
    return ready ? "READY" : "WAIT";
}
~~~

Leading whitespace and `*` characters on lines are Javadoc comment formatting, and do not stop the tag from being the first meaningful content.

Wrong for the goal of **overriding the summary**:

~~~java
/**
 * Maps a status to a label.
 * {@summary Label READY or WAIT.}
 * There are two output values.
 */
public String label(boolean ready) {
    return ready ? "READY" : "WAIT";
}
~~~

This snippet places `{@summary}` **after the first sentence**. Per the specification, the tag here may still render as text, but it is no longer the tag with **explicit summary-selection** meaning.

### 4.3. Do Not Place Inside `@param` or `@return`

~~~java
/**
 * Converts data to text.
 *
 * @param value {@summary Converts a value to text.}
 * @return the created string
 */
public String format(String value) {
    return value;
}
~~~

The tag in this example sits **inside a parameter description**, not at the start of the main description. Do not use it there to select the summary.

Correct way:

~~~java
/**
 * {@summary Converts a value to a text string.}
 * In this example the method returns the original string.
 *
 * @param value the input string
 * @return value itself
 */
public String format(String value) {
    return value;
}
~~~

### 4.4. The Tag Is Rendered Even When It Does Not Select the Summary

One sentence in the specification is easily overlooked: **the content of `{@summary}` is rendered in all cases**. This does not mean every position changes the summary.

Consequence: if a tag is placed in the middle of a long paragraph, you might see the **tag's text** inside Method Details and think it worked properly. To QA properly, you must **check the Method Summary table**, not merely search for the string across the whole HTML file.

### 4.5. Summaries Should Be Short, Complete, and Accurate to the Contract

Good content:

~~~java
/**
 * {@summary Checks whether a record exists.}
 * Does not create a new record when missing.
 */
public boolean exists(String id) {
    return id != null;
}
~~~

Poor content:

~~~java
/**
 * {@summary Performs an invocation of the exists method in a way that
 * checks certain conditions users might need, while
 * handling all cases according to internal implementation.}
 */
public boolean exists(String id) {
    return id != null;
}
~~~

A summary should help readers identify the **primary behavior** without packing in every detail about caching, performance, errors, and examples. The detail section is for deeper explanation.

And avoid false descriptions: if the code has no persistent storage and only checks `id != null`, do not write "queries the database to determine existence". Examples only illustrate comment-writing technique; in real projects, documentation must match the implementation/contract.

## 5. Direct Comparison of Both Summary Mechanisms

| Question | First-Sentence Inference | `{@summary ...}` at Start of Main Description |
| --- | --- | --- |
| Who chooses the short text? | Standard doclet finds the first sentence | The author specifies it |
| Requires a special tag? | No | Yes |
| Depends on heuristics/locale? | Possibly | No need to infer first sentence to pick summary |
| Available since? | Basic Javadoc behavior | JDK 10 |
| Still supported on Java 17/25? | Yes | Yes |
| Can detailed description follow? | Yes | Yes |
| Affects runtime bytecode? | No | No |
| When to use? | First sentence is clear, short, and stable | Need text control, has abbreviations/markup |
| Replaces `@param`/`@return`? | No | No |
| Works inside `//` comments? | No | No |

### 5.1. Do Not Use `{@summary}` Simply Because It Is "Newer"

If the first sentence is already good:

~~~java
/**
 * Reads the current state of the counter. The operation does
 * not mutate the counter value.
 */
public int current() {
    return 0;
}
~~~

then the default mechanism is a reasonable choice. The explicit tag is a tool for **clarifying intent** and avoiding unwanted heuristic splits; it is not a mandatory requirement for valid Javadoc.

### 5.2. Cases Where an Explicit Tag Is Worth Considering

- The opening description contains a version name like `v2.1` or abbreviations.
- A method has a long opening sentence due to multiple business conditions.
- Documentation is written in Vietnamese and generated across multiple locales.
- The opening description contains HTML, inline links, or complex structure.
- The team wants a stable summary sentence when updating the details section.
- QA already observed the summary in the table getting truncated or merged incorrectly.

## 6. Complete Java 17+ Program with Both Javadoc Styles

The program below allows independent verification:

- **`javac` and `java`:** code runs with deterministic stdout.
- **`javadoc`:** generates HTML for methods with explicit and default summaries.

Save the file **`JavadocSummaryGuide.java`** in UTF-8:

~~~java
import java.util.Objects;

/**
 * Demonstrates how Javadoc documentation summaries are generated.
 * The class includes small methods to compare the Method Summary
 * with each method's full description.
 */
public final class JavadocSummaryGuide {

    private JavadocSummaryGuide() {
    }

    /**
     * {@summary Creates a short greeting from a valid name.}
     * The method strips whitespace from both ends of the name
     * before constructing the greeting.
     *
     * @param name recipient name, non-null and non-blank
     * @return greeting formatted with Hello
     * @throws IllegalArgumentException if name is null or blank
     */
    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("blank name");
        }
        return "Hello, " + name.strip() + "!";
    }

    /**
     * Counts the number of UTF-16 code units in the input string.
     * This method uses String.length(), rather than counting
     * Unicode code points.
     *
     * @param text the string to measure
     * @return the number of UTF-16 code units
     * @throws NullPointerException if text is null
     */
    public static int count(String text) {
        return Objects.requireNonNull(text, "text").length();
    }

    /**
     * {@summary Selects the READY or WAIT label based on status.}
     * The result is uppercase and locale-independent.
     *
     * @param ready true if status is ready
     * @return READY when ready, WAIT when not ready
     */
    public static String label(boolean ready) {
        return ready ? "READY" : "WAIT";
    }

    /**
     * Runs the example and prints deterministic output.
     *
     * @param args unused
     */
    public static void main(String[] args) {
        System.out.println("greet=" + greet("  Lan  "));
        System.out.println("count=" + count("Java"));
        System.out.println("label=" + label(true));

        try {
            greet("   ");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "rejectBlank=" + ex.getMessage());
        }
    }
}
~~~

### 6.1. Compiling and Running

Requires JDK 17 or newer, with `javac` and `java` on `PATH`:

~~~bash
javac --release 17 -encoding UTF-8 -d out JavadocSummaryGuide.java
java -cp out JavadocSummaryGuide
~~~

**Exact stdout:**

~~~text
greet=Hello, Lan!
count=4
label=READY
rejectBlank=blank name
~~~

Explanation:

- `greet("  Lan  ")` trims the name using `String.strip()` and returns `Hello, Lan!`.
- `count("Java")` uses `String.length()` and prints 4.
- `label(true)` returns `READY`.
- `greet("   ")` is rejected by `String.isBlank()`, and the exception is caught to print the exact message.
- There are no file inputs, timestamps, randomness, network calls, or locale-sensitive formatting in this stdout.

**Version boundary:** the Javadoc tag `{@summary}` was introduced in JDK 10, but the **runnable code** here requires Java 11+ because of `String.strip()` and `String.isBlank()`, and the example intentionally uses `--release 17`. Do not confuse "comment syntax available since Java 10" with "every API in the program runs on Java 10".

### 6.2. Generating Javadoc Documentation

On POSIX/Linux/macOS shells:

~~~bash
javadoc -quiet -Xdoclint:all -encoding UTF-8 \
  -docencoding UTF-8 -charset UTF-8 \
  -d docs JavadocSummaryGuide.java
~~~

On Windows, use a single line:

~~~text
javadoc -quiet -Xdoclint:all -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -d docs JavadocSummaryGuide.java
~~~

When documentation generation succeeds for a class **with no package declaration**, the HTML file is typically at:

~~~text
docs/JavadocSummaryGuide.html
~~~

Do not assert that the console output of `javadoc` is always identical across JDKs, locales, or platforms. Verify **the generated files and content** rather than matching log lines verbatim.

### 6.3. How to Inspect Method Summary

Open `docs/JavadocSummaryGuide.html` and locate the **Method Summary** section (or its localized UI label):

| Method | Expected Summary Content | Mechanism |
| --- | --- | --- |
| `greet(String)` | "Creates a short greeting from a valid name." | `{@summary}` |
| `count(String)` | "Counts the number of UTF-16 code units in the input string." | Inferred from first sentence |
| `label(boolean)` | "Selects the READY or WAIT label based on status." | `{@summary}` |
| `main(String[])` | "Runs the example and prints deterministic output." | Inferred from first sentence |

Then check **Method Details**. The detail entry for `greet` still contains the rendered summary text, the longer descriptive sentence, and the parameter, return value, and exception sections.

**Do not merely search for "Creates a short greeting..." across the whole HTML**: text is also rendered in details even when a tag is misplaced. You must check **specifically inside the Summary section**.

### 6.4. Two Independent Checks

| Command/Check | Question Answered |
| --- | --- |
| `javac --release 17` | Is the source valid and compatible with Java 17 APIs? |
| `java -cp out JavadocSummaryGuide` | Are runtime behavior and stdout correct? |
| `javadoc -Xdoclint:all` | Can documentation comments be processed/generated into HTML? |
| Inspect HTML `Method Summary` | Which text was actually used as the summary? |
| Inspect HTML `Method Details` | Are the long description and tags rendered properly? |

Java compilation succeeding alone is **not evidence** that the HTML summary section is right.

## 7. Contrasting Examples of Tag Placement

### 7.1. Clear First Sentence: No Summary Tag Needed

~~~java
/**
 * Reads a record by identifier. The system returns null
 * when no data is found.
 *
 * @param id the record identifier
 * @return the record or null
 */
public String read(String id) {
    return id;
}
~~~

This is a simple method example. The standard doclet infers the summary from the first sentence; all details about parameters and return values belong to the supplementary sections.

### 7.2. Tag Right at the Start: Explicitly Selects Summary

~~~java
/**
 * {@summary Retrieves a record by identifier.}
 * Names may contain periods and the v2.1 prefix.
 *
 * @param id the record identifier
 * @return the record or null
 */
public String read(String id) {
    return id;
}
~~~

The summary is explicitly chosen, independent of periods in the explanation.

### 7.3. Tag After the First Sentence: Does Not Override Summary

~~~java
/**
 * Reads a record by identifier.
 * {@summary Retrieves a record by identifier.}
 *
 * @param id the record identifier
 * @return the record or null
 */
public String read(String id) {
    return id;
}
~~~

Even though the text inside `{@summary ...}` may appear in the description, placement **after the first sentence** violates the rule for explicit summary selection.

### 7.4. Tag Inside `@return`: Wrong Context

~~~java
/**
 * Reads a record by identifier.
 *
 * @param id the record identifier
 * @return {@summary Desired summary here.}
 */
public String read(String id) {
    return id;
}
~~~

This is inside the `@return` block tag content, **not the beginning of the main description**. To set a summary, place `{@summary ...}` before `@param` and `@return`.

## 8. Handling Punctuation, Code, Paths, and Locales

### 8.1. Version Names

~~~java
/**
 * {@summary Reads configuration for the v2.1 format.}
 * v2.1 records may contain different internal codes.
 */
public String readConfiguration() {
    return "ok";
}
~~~

This is where an explicit summary adds value: it both contains a version with a period and avoids relying on how the tool splits sentences.

### 8.2. Class, Package, and File Names

A descriptive sentence containing `com.example.api`, `config.properties`, or `https://example.org/docs` may have multiple periods that do not end a sentence. Do not strip out necessary technical details just to appease the first-sentence heuristic; use an explicit tag if it genuinely causes misparsing.

### 8.3. Vietnamese Content and Unicode

Punctuation such as periods, question marks, and Vietnamese abbreviations can cause sentence splitting to vary when running `javadoc` under different locales. When building public multilingual libraries, verify the summary directly in the HTML rather than checking only text length.

For Vietnamese documentation, pass `-encoding UTF-8` to read source files accurately and configure matching HTML encoding; if source bytes were already decoded incorrectly, `{@summary}` cannot fix corrupted Vietnamese diacritics.

### 8.4. HTML and Inline Code

~~~java
/**
 * {@summary Returns the text label for a status.}
 * The label is stored as a {@code String}.
 * See also {@link java.lang.String}.
 */
public String status() {
    return "READY";
}
~~~

`{@code}` and `{@link}` are rendered with their own semantics and do not replace `{@summary}`. When multiple HTML paragraphs are needed, place the summary before the detailed paragraphs.

### 8.5. Markdown Documentation Comments on Newer JDKs

**JDK 23** introduced Markdown documentation comments (JEP 467), using lines prefixed with `///`. These comments have their own rules for text blocks, code spans, and first-sentence boundaries.

**Do not treat JDK 23's `///` Markdown comment syntax as mandatory on Java 17.** This lesson uses traditional `/** ... */`, matching the goal of learning a JDK 10 feature runnable on Java 17+.

If a project adopts JDK 23+ and Markdown comments, read that release's Documentation Comment Specification for how inline tags and the first sentence are handled rather than blindly applying older HTML rules.

## 9. Do Not Confuse `{@summary}` with Other Tags

### 9.1. Summary and `@return`

~~~java
/**
 * {@summary Picks a label based on a boolean flag.}
 * The method always returns one of two strings.
 *
 * @param ready readiness status
 * @return READY if ready, otherwise WAIT
 */
public String label(boolean ready) {
    return ready ? "READY" : "WAIT";
}
~~~

The summary describes **overall behavior**. `@return` describes the **returned value**. Neither replaces the other.

### 9.2. Summary and Inline `{@return}`

Modern JDKs also provide the inline `{@return description}` tag, whose semantics attach a return description to a method and require placement at the **beginning of the main description**. It differs from `{@summary}`.

If you want both a custom summary and return documentation, the readable, maintainable approach is placing `{@summary ...}` at the start and using the `@return` block tag at the end as shown above. Do not place multiple tags that each require the first position and guess which one the doclet prioritizes.

### 9.3. Summary and `@since`

`@since` states the **API version** in which a declaration was introduced in the project/library. `{@summary}` states the **short descriptive summary**. The fact that the summary tag was introduced in JDK 10 **does not** mean every method using this tag gets `@since 10`.

### 9.4. Summary and Deprecation

An API marked deprecated must accurately communicate its status and migration path. Choosing an explicit summary does not replace `@Deprecated`, `@deprecated`, and replacement API documentation when required. Do not use the summary tag to obscure an important deprecation condition.

### 9.5. Summary and `inheritDoc`

`{@inheritDoc}` inherits documentation where supported by Javadoc rules. When overriding an API without changing its contract, consider inheriting documentation rather than writing a new summary sentence that contradicts the superclass/interface.

The `{@summary}` feature **does not** automatically synchronize descriptions across related declarations; code reviews must still verify API documentation consistency.

## 10. Diagnosing Unexpected Generated HTML

### 10.1. Verify the Right File and Command

Run:

~~~bash
java -version
javadoc -help
~~~

Confirm `javadoc` comes from a JDK supporting `{@summary}` (JDK 10+). On systems with multiple JDKs, `java`, `javac`, and `javadoc` may point to different JDKs depending on `PATH`/`JAVA_HOME`.

Verify that the right source file is passed to `javadoc` and output goes to the right directory. If there is a `package`, the HTML file sits inside the corresponding subdirectory, not directly under `docs/`.

### 10.2. Verify the Tag Is at the Start of the Main Description

Ask yourself:

1. Is there a `/** ... */` comment actually attached to the declaration being documented?
2. Does any text/HTML/link precede `{@summary}`?
3. Does the tag have proper `{@ ... }` braces and meaningful content?
4. Was the tag placed inside `@param` or `@return`?
5. Is the first line rendered properly for Vietnamese/encoding?
6. Is another comment being used due to code generation or source path?

### 10.3. Check Visibility and Element Kind

`javadoc` only generates documentation for declarations within the configured visibility scope. A `private` member may not appear in the default tables.

Before concluding "summary doesn't work", check whether the method is documented at all, whether the command selects the right package/module, and whether visibility options match.

### 10.4. DocLint and Content Quality

~~~bash
javadoc -Xdoclint:all -encoding UTF-8 \
  -docencoding UTF-8 -charset UTF-8 \
  -d docs JavadocSummaryGuide.java
~~~

`-Xdoclint:all` helps catch syntax, HTML, reference, and missing-documentation errors within tool capabilities. Still, a summary can be **syntactically valid yet describe the wrong behavior**. Content review and HTML inspection remain necessary.

### 10.5. Avoid Tests Too Coupled to HTML Internals

HTML structure, CSS classes, ids/anchors, and doclet messages can change between JDK 17, 21, 25, or 26. Verify:

- The class documentation page exists.
- Method Summary actually contains the sentence the author intended.
- Method Details preserves the long description and block tags.
- There are no broken links or malformed HTML elements.
- Correct overloads and class packages are documented.

Do not test by comparing `JavadocSummaryGuide.html` byte-for-byte across different JDK versions.

### 10.6. Do Not Equate Compile Success with Documentation Success

`javac` compiles code into class files; `javadoc` uses documentation comments to generate documentation. The `{@summary}` tag **does not** generate runtime annotations and **does not** change class/method signatures, bytecode, or exceptions.

`javac` succeeding is **not sufficient to verify** summary placement in Javadoc output. A quality CI pipeline should include **both code checks and documentation checks**.

## 11. Principles for Writing Quality Summaries

### 11.1. Answer "What Does the API Do?" in One Sentence

Weak:

~~~java
/**
 * {@summary Executes the getStatus method.}
 */
public String getStatus() {
    return "OK";
}
~~~

Better:

~~~java
/**
 * {@summary Returns the current status of the task.}
 * The result is OK if the task has completed.
 */
public String getStatus() {
    return "OK";
}
~~~

A summary should add **useful semantics**, not just echo the method name.

### 11.2. Match the Level of Guarantee

Do not write "always completes within 1 ms" when the method has no verified latency contract. Avoid unguaranteed absolutes like "never fails", "always thread-safe", or "requires no configuration" if the code/contract does not back them up.

### 11.3. Keep Full Implementation Details Out of the Summary

A summary saying "uses a HashMap" becomes outdated quickly if the implementation switches data structures while preserving API behavior. Describe the **public contract**; put implementation details in the longer description if needed.

### 11.4. Stay Consistent Across Members

In a large API with methods named `find`, `read`, `load`, `parse`, use consistent verbs and clarify how they differ in data or conditions. Summary tables matter even more when dozens of methods share similar names.

### 11.5. Do Not Add Summaries Just to Meet a Quota

If the natural first sentence is already an accurate short description, do not mechanically attach a separate tag. The reason to use `{@summary}` is **increased control and clarity**, not because first-sentence inference is considered legacy.

## 12. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Writing `@summary` | Standard explicit summary syntax is inline | Use `{@summary ...}` |
| Placing tag after first sentence | Not at beginning of main description | Move it to the beginning |
| Placing tag inside `@param` | Wrong region for summary selection | Place before block tags |
| Placing tag inside `//` | Not a Javadoc comment | Use `/** ... */` |
| Requiring the tag on every API | First-sentence inference remains valid | Use the tag when genuinely needed |
| Treating the tag as replacing all docs | Does not explain parameters/exceptions | Use `@param`, `@return`, `@throws` |
| Writing overly long sentences | Makes summary table hard to read | Pick one single-idea sentence |
| Always splitting at first period | Abbreviations/versions/URLs exist | Use doclet or explicit summary |
| Thinking `-breakiterator` fixes everything | Algorithm still has limits | Inspect output/locale |
| Only searching tag text in HTML | Misplaced tags can also render | Inspect Method Summary |
| Running only `javac` | Does not verify HTML docs | Run `javadoc` |
| Confusing the tag with an annotation | Generates no runtime metadata | Separate docs from code |
| Assuming tag exists only in JDK 10 | Modern JDKs still support it | Use JDK 17+ |
| Using `///` on Java 17 | Markdown doc comments came in JDK 23 | Use `/** ... */` |
| Copying `javadoc` warnings as golden output | JDK/locale varies | Inspect HTML files |
| Explicit tag containing wrong info | Tool cannot check all semantics | Review contract/API |
| Unconditionally attaching `@since 10` | `@since` tracks API version | Follow the library's version |
| Omitting detailed descriptions | Summaries cannot convey complex contracts | Add details in the right place |
| Blindly mixing inline `{@return}` and `{@summary}` | Separate placement rules | Use `@return` block tag if needed |
| Not picking the right `javadoc` toolchain | Docs may be built by another JDK | Check `javadoc -help`/PATH |

## 13. Pre-Publication Checklist for API Documentation

### Before Running the Tool

- [ ] Identified which classes/methods are truly public/protected and need documentation.
- [ ] Every API has a meaningful main description.
- [ ] Without `{@summary}`, the first sentence is clear and concise.
- [ ] With `{@summary}`, it is the first meaningful content in the main description.
- [ ] Did not confuse `@summary` with `{@summary ...}`.
- [ ] Did not put a summary inside `@param`/`@return`.
- [ ] Summary content accurately reflects behavior without false promises.
- [ ] Parameter/return/throws docs are written separately.
- [ ] Source encoding fits Vietnamese content.
- [ ] No JDK-specific syntax beyond target source level was introduced.

### After Generating Documentation

- [ ] Ran the exact `javadoc` from the chosen toolchain.
- [ ] `javadoc -Xdoclint:all` passed per project configuration.
- [ ] HTML pages contain the intended classes/methods to publish.
- [ ] Summary contains the expected text.
- [ ] Method Details still contains full descriptions and tags.
- [ ] Periods in abbreviations/version strings did not corrupt the summary.
- [ ] No broken links, HTML errors, or important warnings.
- [ ] Did not treat full HTML/CSS as a rigid snapshot across multiple JDKs.
- [ ] Code tests are independent from documentation tests.
- [ ] Re-read the API content from a library user's perspective.

### Self-Check Questions

**Question 1.** Without `{@summary}`, where does the standard doclet get the summary from?

**Answer:** The first sentence of the main description, determined by the corresponding sentence-splitting rules.

**Question 2.** Which JDK introduced the `{@summary ...}` tag?

**Answer:** JDK 10, and it remains supported in modern JDKs.

**Question 3.** Where must the tag be placed to select an explicit summary?

**Answer:** Right at the beginning of the main description, before explanatory sentences and block tags.

**Question 4.** If the tag is placed after the first sentence, can its text still be rendered?

**Answer:** Yes, though rendering text does not mean the tag was used to select the summary.

**Question 5.** Can you write `@summary` at the start of a line?

**Answer:** Do not use it instead of `{@summary ...}`, because standard summary syntax is an inline tag.

**Question 6.** Why does a name like `v2.1` break a naive "first period" model?

**Answer:** A period between digits does not end a sentence, yet a naive regex will misinterpret it.

**Question 7.** Does `-breakiterator` change Java runtime behavior?

**Answer:** No, it is an option of the documentation generation tool.

**Question 8.** Does `{@summary}` replace `@param` and `@return`?

**Answer:** No, the summary briefly describes the API; block tags document the detailed contract.

**Question 9.** Does `javac` succeeding prove the HTML summary is right?

**Answer:** No. You must generate docs with `javadoc` and inspect the Summary section.

**Question 10.** Is it mandatory to use the tag on every API to avoid legacy patterns?

**Answer:** No. First-sentence inference remains valid and is currently supported.

**Question 11.** Does JDK 17 support the `{@summary}` tag?

**Answer:** Yes, the Oracle Java SE 17 Documentation Comment Specification clearly describes it.

**Question 12.** Can JDK 17 use `///` comments under the new Javadoc Markdown standard?

**Answer:** No. Markdown documentation comments were introduced in JDK 23; this example uses `/** ... */`.

## 14. Official References Still Applicable

- [Oracle Java SE 26 — Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html): `{@summary}` only has summary-selection meaning at the beginning of the main description; tag content is always rendered.
- [Oracle Java SE 25 — Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): main description, block/inline tags, first sentence, and summary.
- [Oracle Java SE 17 — Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/17/docs/specs/javadoc/doc-comment-spec.html): confirms the tag remains valid in Java 17.
- [Oracle JDK 10 Release Notes — Comment Tag for Summary of an API Description](https://www.oracle.com/java/technologies/javase/10all-relnotes.html): JDK-8173425, motivation for adding the tag to avoid faulty first-sentence heuristics.
- [Oracle Java SE 25 — The javadoc Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `-breakiterator`, encoding, and standard doclet options.
- [Oracle Java SE 17 — The javadoc Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html): HTML generation and doclint on JDK 17.
- [Oracle Java SE 17 — The javac Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): `--release 17` for the runnable example.
- [OpenJDK JDK-8173425 — Javadoc needs a new tag to specify the summary](https://bugs.openjdk.org/browse/JDK-8173425): original issue for the JDK 10 enhancement.
- [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): Markdown documentation comments support from JDK 23.

**Remember:** without `{@summary}`, Javadoc typically takes the **first sentence** of the main description and can suffer from sentence-splitting/locale pitfalls. Since **JDK 10**, placing **`{@summary text}` right at the beginning of the main description** allows choosing an **explicit summary**; the tag remains supported in Java 17/25/26. To verify properly, run **`javadoc` and inspect Summary in the HTML**, rather than only compiling Java code.

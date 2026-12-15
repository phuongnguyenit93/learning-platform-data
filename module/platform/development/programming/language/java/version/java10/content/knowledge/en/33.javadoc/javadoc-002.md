# Placement and Usage Limits of the `{@summary ...}` Tag in Javadoc (Java 10+)

## 1. The Problem: A Long Description Needs a Clear Summary Sentence

Javadoc turns Java **documentation comments** into API documentation: class pages, method pages, member summaries, and detailed content. Summary tables typically show only a short snippet to help readers locate the right API before inspecting the member's full contract.

Unless specified otherwise, the **standard doclet** typically takes the **first sentence of the main description** as the summary. However, an opening paragraph containing periods in version names, abbreviations, markup, or complex sentence breaks can cause automatic sentence splitting to differ from what the author intended.

Starting in **JDK 10**, Javadoc supports the inline tag:

```java
/**
 * {@summary Builds a reference code from a prefix and an integer.}
 *
 * <p>Detailed description of the algorithm, input conditions, and results.
 *
 * @param prefix the prefix
 * @param number the integer
 * @return the reference code
 */
public String format(String prefix, int number) {
    return prefix + number;
}
```

The **`{@summary ...}`** line at the beginning of the main description **explicitly specifies the summary content**, instead of letting the standard doclet infer where the first sentence ends.

**The most important rule of this lesson:**

> `{@summary ...}` is an **inline tag** and only has **API summary selection** meaning when placed at the **beginning of the main description**. Elsewhere, it does not replace the summary sentence; the tag's content may still be rendered as ordinary text, and the Javadoc tool may report invalid placement.

This information is confirmed in **Oracle Java SE 26 — Documentation Comment Specification for the Standard Doclet**. Therefore, the tag added in Java 10 **is still used in modern JDKs**, matching the goal of learning only non-legacy knowledge.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Write the exact **`{@summary content}`** syntax.
2. Understand that `summary` is an **inline tag**, not an `@summary` block tag.
3. Identify where the **beginning of the main description** lies inside `/** ... */`.
4. Distinguish an inferred summary sentence from an explicitly specified summary sentence.
5. Know that the tag applies to modules, packages, types, constructors, methods, fields, and other documentation contexts supported by the standard doclet.
6. Understand that `{@summary ...}` does not replace `@param`, `@return`, `@throws`, or the detailed description.
7. Understand that placing the tag after a sentence no longer controls the API summary.
8. Recognize the `invalid use of @summary` diagnostic and errors from mistyping `@summary`.
9. Use `javadoc` with `-Werror` and `-Xdoclint:all` to validate API documentation.
10. Inspect the generated HTML and distinguish the **Summary** section from **Details**.
11. Compile and run a Java 17+ example while also generating real Javadoc.
12. Understand the difference between Java source compatibility and Javadoc tool behavior.
13. Know the limitations when documentation uses `///` Markdown documentation comments on newer JDKs.
14. Write concise, semantically accurate summaries that make sense standalone in an API table.
15. Distinguish `{@summary ...}` from the method inline `{@return ...}` tag and other tags.
16. Avoid assuming all custom doclets, IDEs, or older JDKs handle the tag identically to the standard doclet.

## 3. Why Did JDK 10 Add `{@summary}`?

In the **Java 10 release notes**, Oracle described the feature *Comment Tag for Summary of an API Description*, linked to issue JDK-8173425.

Previously, the standard doclet inferred the summary from the first sentence using a sentence-detection algorithm, either simple rules or `java.text.BreakIterator` in appropriate modes. Those algorithms did not always recognize the documentation author's intent.

Consider this description:

```text
Supports version v1.0 data. Reading operations use a different path.
```

The period in `v1.0`, abbreviations, filenames, Markdown/HTML markup, or phrasing style can cause readers and an automatic sentence splitter to interpret boundaries differently. Rather than rewriting prose awkwardly just to "trick" sentence splitting, you can write:

```java
/**
 * {@summary Processes data for a specific API version.}
 * Supports input using the v1.0 version notation.
 * The rest explains the detailed contract.
 */
public class VersionedReader {
}
```

**Meaning:** the author proactively defines the summary part; the content after the tag remains the main description and can be longer.

### Current Status

- Introduced in **JDK 10**, requiring no preview flag.
- **Oracle JDK 26 still documents** `{@summary text}` in the standard doclet documentation.
- Not a Java keyword or new syntax for the Java compiler.
- Fundamentally a **documentation generation tool** feature that does not change runtime behavior.
- Does not need to be written in every documentation comment; it is a useful option when you want explicit control over the summary.
- If an application builds with JDK 17 or 21, the tag is still supported by the corresponding standard doclet.

## 4. Exact Form of the Tag

Syntax according to the current specification:

```text
{@summary text}
```

The tag has:

- Opening `{`.
- `@summary` as the **inline tag** name.
- **text** as the content to display/summarize.
- Closing `}` for the inline tag.

Example:

```java
/**
 * {@summary Converts input data into an identifier.}
 * Describes constraints, examples, and edge cases.
 */
public String idOf(String input) {
    return input;
}
```

**Do not write it as:**

```java
/**
 * @summary Converts data into an identifier.
 */
```

`@summary` is not a standard doclet block tag. In **JDK 24 testing**, writing it this way produces the error:

```text
error: incorrect use of inline tag
```

Keep the **curly braces** of the inline tag intact. Do not confuse it with `@param`, `@return`, and block tags at the start of a line.

### Whitespace and Line Breaks

In a traditional doc comment, leading `*` characters and initial whitespace are handled according to Javadoc rules. For example:

```java
/**
 *
 * {@summary Builds a compact result from two inputs.}
 * Remaining description...
 */
```

Initial blank lines/whitespace do not count as content preceding the tag; this is still the opening tag of the main description after whitespace normalization.

**Clear best practice:** place `{@summary ...}` right on the first descriptive line after `/**` and before any prose sentence, HTML paragraph, or block tags.

## 5. Where Does the Main Description Start and End?

A Javadoc comment typically has:

```text
/**
 * [MAIN DESCRIPTION]
 * General explanatory content, possibly multiple paragraphs.
 *
 * @param name ...      <-- BLOCK TAGS
 * @return ...
 * @throws ...
 */
```

The **main description** is the portion from the beginning of the comment content up to immediately before the **first block tag** (or to the end of the comment if there are no block tags). Oracle 26 documentation confirms that **the main description cannot continue after block tags**.

Example:

```java
/**
 * {@summary Returns the customer name by code.}
 *
 * <p>Details: looks up from an available data source.
 *
 * @param code the customer code
 * @return the customer name
 */
public String findName(String code) {
    return code;
}
```

Structure:

1. `{@summary Returns the customer name by code.}`: **beginning of the main description**.
2. `<p>Details...`: detailed **main description** portion.
3. `@param code ...`: **block tag** starting the parameter documentation.
4. `@return ...`: **block tag** describing the return value.

### Placement Mistake to Avoid

```java
/**
 * @param code the customer code
 * {@summary Finds the customer name by code.}
 * @return the customer name
 */
```

This is **not** placing the tag at the beginning of the main description. Placing it after `@param` does not bring the tag back to the start of the comment; Javadoc has dedicated block-tag parsing rules. Do not put a summary inside the parameters/returns section and expect it to populate the API summary table.

## 6. The Tag Only Has Meaning at the Beginning of the Main Description

The JDK 26 standard doclet specification states explicitly: `{@summary text}` only has meaning for defining the summary **when used at the beginning of the main description**; everywhere else, the tag is still rendered by rendering its content.

Compare:

**CORRECT**

```java
/**
 * {@summary Sums valid elements.}
 * The method skips elements that do not satisfy the filtering policy.
 *
 * @param a first number
 * @param b second number
 * @return sum of the two numbers
 */
public int sum(int a, int b) {
    return a + b;
}
```

**MISPLACED**

```java
/**
 * This is the first sentence and has become the automatic summary.
 * {@summary Late content is no longer the main summary.}
 *
 * @return an illustrative number
 */
public int late() {
    return 1;
}
```

In the misplaced example, the tag does not control the summary because **descriptive text already preceded it**. With the tested JDK 24 `javadoc`, this case emits:

```text
warning: invalid use of @summary
```

Although the tag's content may still appear in the **details** section, the method's summary is selected by the default first-sentence rule. Therefore, **do not rely on the absence of Java compilation errors** to assume Javadoc accepted the tag's placement.

### Do Not Precede the Tag with an Introductory Sentence or Heading

Avoid examples such as:

```java
/**
 * Introduction.
 * {@summary Processes data in memory.}
 */
```

or:

```java
/**
 * <p>
 * {@summary Processes data in memory.}
 */
```

If you want `summary` to take effect, **place it before `<p>` and before any other text**, rather than guessing that the standard doclet will skip leading tokens.

## 7. How Do Automatic Summaries and Explicit Summaries Differ?

**Without `{@summary}`:**

```java
/**
 * Creates a code with the default prefix. Additional explanation is not in the summary.
 *
 * @param number the number to append
 * @return the resulting code
 */
public String defaultFormat(int number) {
    return "ref-" + number;
}
```

The standard doclet normally uses the first sentence:

```text
Creates a code with the default prefix.
```

**With `{@summary}` right at the start:**

```java
/**
 * {@summary Creates a reference code with an optional prefix.}
 * The method has several special processing rules.
 *
 * @param prefix prefix of the code
 * @param number numeric part
 * @return the resulting code
 */
public String format(String prefix, int number) {
    return prefix + number;
}
```

The specified summary content is:

```text
Creates a reference code with an optional prefix.
```

**There is no need to use the tag when the first sentence is already concise and clear.** If the description is well written with an accurate opening sentence, the automatically inferred summary is usually sufficient.

### Punctuation Inside Tag Content

`{@summary ...}` is not an API that infers sentence semantics and adds periods for the author. Write a **complete summary sentence with appropriate punctuation**, usually ending with a period in Javadoc style.

If the summary contains periods in a name like `v1.0` or a code string, using the tag explicitly specifies **the full desired content** instead of hoping the sentence splitter gets it right.

## 8. Tag Placement Relative to `@param`, `@return`, and `@throws`

Complete method example:

```java
/**
 * {@summary Appends content to a buffer.}
 * Writes at the end of the buffer without modifying existing data regions.
 *
 * @param text the string to write
 * @return the number of characters written
 * @throws IllegalArgumentException if the input is invalid
 */
public int append(String text) {
    if (text == null) {
        throw new IllegalArgumentException("text");
    }
    return text.length();
}
```

Different tag types handle **different jobs**:

| Tag | Role | Primary Placement |
| --- | --- | --- |
| `{@summary text}` | Specifies the API summary sentence | **Beginning of the main description** |
| `@param name text` | Describes a parameter | Block tag after main description |
| `@return text` | Describes the return value | Method block tag |
| `@throws Type text` | Describes an exception | Method/constructor block tag |
| `@see ...` | References another API | Block tag |
| `{@link ...}` | Creates an inline link | Within appropriate prose |
| `{@code ...}` | Displays inline code | Within appropriate prose |

**Do not think the summary replaces the method's contract.** It is designed to be short and meaningful, while details on parameters, return values, error conditions, and edge cases belong in their proper sections.

### Do Not Move the Entire Documentation into the Summary

A summary like the following is far too long:

```java
/**
 * {@summary This method reads a file, checks permissions,
 * catches all connection errors, writes logs, retries the server, handles whitespace,
 * sets up buffers, adjusts state, and supports many cases...}
 */
```

Even if it renders, readers have to read a whole paragraph inside the summary table and struggle to scan APIs. Put **the main purpose** in the summary, and place the detailed contract in the main description and block tags.

## 9. Which Declarations Can Use It?

According to the **Where Tags Can Be Used** table in the Oracle JDK 26 standard doclet, `summary` can be used in the following documentation contexts:

| Context | Supports `{@summary}`? | Notes |
| --- | --- | --- |
| **Module** (`module-info.java`) | Yes | Beginning of the module's main description |
| **Package** (`package-info.java`) | Yes | Beginning of the package description |
| **Type**: class/interface/enum/record/annotation interface | Yes | API summary for the type |
| **Constructor** | Yes | Summarizes a constructor |
| **Method** | Yes | Summarizes a method |
| **Field** | Yes | Summarizes a field |
| **Overview/other doc content** supported by the standard doclet | Yes | Depending on page/doc kind, still must be at the beginning of the main description |

**The tag is not restricted to methods only.** The practical test below includes valid tags on **a class, field, constructor, and method**.

Because `{@summary}` belongs to Javadoc docs, it must not be placed arbitrarily inside Java strings, ordinary `//` comments, or annotations expecting the documentation tool to pick it up.

### Package Documentation

Example in `package-info.java`:

```java
/**
 * {@summary Provides components for handling reference codes.}
 * The package includes converters, input validators,
 * and classes serving the application layer.
 */
package com.example.reference;
```

This is an **illustration of a `package-info.java` file**, not part of the standalone program `SummaryTagExample.java`. When actually using it, place the file in the directory matching the package name.

### Module Documentation

Example in `module-info.java`:

```java
/**
 * {@summary Provides a module for structured reference processing.}
 * Details on API exports and dependencies.
 */
module com.example.reference {
    exports com.example.reference;
}
```

This is also a **separate illustration**. A module requires an actual source layout and matching package; do not compile it directly alongside a demo class placed in the default package.

## 10. The Tag in Class and Field Documentation

A class can have:

```java
/**
 * {@summary Provides identifier conversion operations.}
 *
 * <p>Class documentation explains general guarantees and limitations.
 *
 * @since 10
 */
public final class IdFormatter {
    /**
     * {@summary Default prefix for codes.}
     * Can be overridden by passing a custom value per call.
     */
    public static final String PREFIX = "id-";
}
```

The class description can appear in the package's types table, while the field summary can appear in the class's field summary table.

**HTML table count/markup depends on the standard doclet and JDK version.** Do not write tooling hardcoded to a CSS class or internal HTML string without checking it on the specific version.

### Avoid Redundant Documentation

If a field's name is self-explanatory, the summary should add **usage meaning**, not just repeat the identifier.

Example:

- Poor: "`PREFIX` is PREFIX."
- Good: "Default prefix for reference codes."
- Better when there is a constraint: "Default prefix used only when the caller does not supply a custom prefix."

## 11. Constructors and Methods Have Different Documentation Scopes

A constructor can have `{@summary ...}` at the beginning of its main description just like a method:

```java
/**
 * {@summary Creates a stateless formatter instance.}
 * Retains no data across calls.
 */
public IdFormatter() {
}
```

A method needs to describe its behavior:

```java
/**
 * {@summary Builds a code from a prefix and a positive number.}
 * Returns a string formed by concatenating the prefix directly with the number.
 *
 * @param prefix the prefix to prepend
 * @param number the integer
 * @return the resulting string
 */
public String build(String prefix, int number) {
    return prefix + number;
}
```

In the example above, the phrase "positive number" is a **contract requirement that should only be written if the code enforces it**. The sample code does not check for positivity, so the summary should more accurately say "integer", or validation must be added. This is a crucial API documentation principle: **the summary must accurately match the implementation** and must not overpromise beyond what the method guarantees.

### What a Good Summary Sentence Must Answer

- What does the API do?
- What is the main applicability condition (if important)?
- Can the reader decide whether to open Details?

The summary **does not** need to explain the entire implementation, performance, or stack traces.

## 12. The Main Description Does Not Continue After Block Tags

Consider this example:

```java
/**
 * {@summary Validates an identifier.}
 * Details of the validation algorithm.
 *
 * @param code the identifier
 * @return the validation result
 */
```

The summary sentence precedes `@param`.

If you write:

```java
/**
 * @param code the identifier
 * {@summary Validates an identifier.}
 * @return the validation result
 */
```

then **the main description already ended before `@param`**. You cannot reopen it simply by placing an inline tag on a later line.

**Practical limit:** `{@summary ...}` is not used to document parameters or return values; those descriptions have their own tags. Therefore, do not put a summary inside `@param`/`@return` hoping it will represent the whole method.

### Reasonable Ordering

In code review, prefer:

1. `{@summary ...}` right at the start of the comment.
2. Detailed main description.
3. A blank line.
4. `@param` for parameters.
5. `@return` if there is a return value.
6. `@throws` for exceptions worth documenting.
7. `@since`, `@see`, and other block tags when useful.

The strict ordering among every block tag is not the essence of `{@summary}`; the essence is that **the main description region precedes block tags**.

## 13. Do Not Confuse `{@summary}` with Inline `{@return}`

Modern standard doclets also support an **inline** form:

```text
{@return description}
```

According to Oracle JDK 26, inline `{@return ...}`:

- Is used **only for methods**.
- May only be placed **at the beginning of a method's main description**.
- Simultaneously provides the **Returns** section description and an opening sentence of the form "Returns ..." in the appropriate default locale.

Meanwhile, `{@summary ...}`:

- Works across many API contexts, not just methods.
- Specifies a custom summary.
- **Does not** automatically create a `@return` block or returns section.

**When a method needs both a custom summary and a return description**, use:

```java
/**
 * {@summary Reads the customer's reference code.}
 * Detailed section about data sources and errors.
 *
 * @return the reference code, or an empty string if none exists
 */
public String readId() {
    return "";
}
```

Do not try to put both inline tags `{@summary ...}` and `{@return ...}` into the same **first position** of a description; each tag has its own placement rule, so the clear approach is to **pick one to open with and use the `@return` block tag if you choose summary**.

**Note:** The inline `{@return}` form was added to Javadoc after Java 10; mentioning it here is solely to prevent confusion on **modern JDKs**, not to require demo programs to use it.

## 14. Interaction with Other Inline Tags

The `{@summary}` tag belongs to the inline tag family alongside tags such as:

- `{@code ...}`: renders code within prose.
- `{@literal ...}`: literal content.
- `{@link ...}`: links to another API.
- `{@index ...}`: marks an entry for the Javadoc index.
- `{@inheritDoc}`: inherits documentation from the overridden declaration where applicable.

**They do not replace each other's roles.** If a summary contains a link or code, it must follow the inline tag/HTML syntax accepted by the standard doclet.

Simple, safe example:

```java
/**
 * {@summary Builds a simple classification code.}
 * See {@link java.lang.String} regarding the output string.
 */
```

Here `{@summary ...}` comes first, while `{@link ...}` is in the detailed part. Using a link tag does not create a summary sentence by itself.

### A Summary Must Not Turn into a Very Long Technical Paragraph

Tag content can contain valid markup, but **the Summary table must remain readable**. Avoid stuffing a code snippet, HTML table, or multiple long paragraphs into the summary. Use `{@code ...}`/`{@link ...}` sparingly and place examples in the detail section.

### When a Method Inherits Documentation

Overriding methods have the `{@inheritDoc}` mechanism and their own documentation inheritance rules. Do not assume that adding `{@summary}` to a subclass method automatically inherits all `@param`, `@return`, or `@throws` descriptions. Inspect the Javadoc generated output of both the declaration and hierarchy when documenting overrides.

## 15. Standalone, Compilable Java 17+ Example

Create the file **`SummaryTagExample.java`**:

```java
/**
 * {@summary Demonstrates how to declare an API summary sentence explicitly.}
 *
 * <p>The detailed description explains the role of the class and its methods.
 *
 * @since 10
 */
public final class SummaryTagExample {
    /**
     * {@summary Default prefix for reference codes.}
     * This value is used when no custom prefix is passed.
     */
    public static final String DEFAULT_PREFIX = "ref-";

    /**
     * {@summary Creates an instance for demonstrating Javadoc.}
     * The constructor holds no state.
     */
    public SummaryTagExample() {
    }

    /**
     * {@summary Combines a prefix and an integer into a reference code.}
     * The detailed description can contain multiple sentences.
     * The summary remains only the content of the leading tag.
     *
     * @param prefix the prefix to combine
     * @param number the number to represent
     * @return a string consisting of the prefix and number
     */
    public String format(String prefix, int number) {
        return prefix + number;
    }

    /**
     * Creates a code with the default prefix. Extra description is not part of the summary sentence.
     *
     * @param number the number to represent
     * @return a reference code using the default prefix
     */
    public String defaultFormat(int number) {
        return format(DEFAULT_PREFIX, number);
    }

    /**
     * Runs the example and prints the result.
     *
     * @param args command-line arguments, unused
     */
    public static void main(String[] args) {
        var example = new SummaryTagExample();
        System.out.println("explicit=" + example.format("order-", 12));
        System.out.println("implicit=" + example.defaultFormat(7));
        System.out.println("summaryChangesRuntime=false");
    }
}
```

The program:

- Places `{@summary}` at the **beginning of the main description** of the **class, field, constructor, and `format` method**.
- Has a `defaultFormat` method **without the tag**, letting Javadoc choose the first sentence automatically.
- Uses `@param` and `@return` for the remaining necessary detailed descriptions.
- Contains no preview/legacy APIs or behavior tied to old Java 10.
- Java source code never reads summary tags for computation; Javadoc is **documentation tooling**, not runtime logic.

**Compile with JDK 17+:**

```bash
javac --release 17 -encoding UTF-8 SummaryTagExample.java
```

**Run:**

```bash
java SummaryTagExample
```

**Exact stdout:**

```text
explicit=order-12
implicit=ref-7
summaryChangesRuntime=false
```

Explanation:

- `explicit=order-12`: `format("order-",12)` concatenates the two parts.
- `implicit=ref-7`: `defaultFormat(7)` uses the `DEFAULT_PREFIX` constant.
- `summaryChangesRuntime=false`: illustrates that the tag affects only **generated documentation**, not how the JVM executes the method.

All three output lines were verified when running the class compiled with `javac --release 17` on HotSpot JDK 24.

## 16. Generating Real Javadoc with the Standard Doclet

In the directory containing `SummaryTagExample.java`, run:

```bash
javadoc -quiet -Werror -Xdoclint:all \
        -encoding UTF-8 -charset UTF-8 \
        -d docs SummaryTagExample.java
```

On **PowerShell**, you can enter it on **one line**:

```powershell
javadoc -quiet -Werror -Xdoclint:all -encoding UTF-8 -charset UTF-8 -d docs SummaryTagExample.java
```

Notes:

- `-d docs`: documentation output directory.
- `-encoding UTF-8`: charset for Java source documentation.
- `-charset UTF-8`: declares the encoding of HTML output.
- `-quiet`: reduces unnecessary progress messages.
- `-Xdoclint:all`: enables documentation checks.
- `-Werror`: treats warnings reported by Javadoc as errors, useful for CI pipelines.
- `SummaryTagExample.java`: source file used to generate documentation.

**Test result:** with JDK 24, the `javadoc` command above **succeeded with `-Werror`**, with no warnings/errors in the valid example.

### Reading the Generated HTML File

Open:

```text
docs/SummaryTagExample.html
```

In the **Method Summary** section, look for:

```text
Combines a prefix and an integer into a reference code.
Creates a code with the default prefix.
```

The detailed descriptions:

```text
The detailed description can contain multiple sentences.
Extra description is not part of the summary sentence.
```

are not pulled into **Method Summary**, yet appear in each method's detailed section.

In the **Field Summary** section, look for:

```text
Default prefix for reference codes.
```

This is a visual check that the `{@summary ...}` tag took effect rather than merely appearing in the HTML as plain text.

**Do not hardcode HTML CSS class/id names from JDK 24** in custom tooling; HTML structure can change across standard doclet releases. When automation needs to parse docs, check the exact version/build and use verified selectors.

## 17. Misplacement Experiment: What Does the Warning Mean?

An **intentionally wrong** example:

```java
/**
 * First sentence appears before the tag. {@summary A late tag does not set the summary.}
 *
 * @return an integer
 */
public static int late() {
    return 1;
}
```

With the tested JDK 24 standard doclet, the tool reports:

```text
warning: invalid use of @summary
```

This illustrates the exact rule in the specification: `{@summary}` no longer defines the summary if it appears **after** the opening text of the main description.

With `-Werror`, this warning causes the **Javadoc generation step to fail**; a pipeline should not treat the documentation as valid.

### Why Might the Tag's Content Still Appear?

The specification states that the tag is always rendered by rendering its text. However, **rendering text** and **specifying the summary** are two separate things:

- Placed properly at the start → controls the summary while also displaying the content.
- Placed elsewhere → may display text in details, **does not** control the summary, and may be flagged as invalid use.

Therefore, do not just open the detail section, see the tag's content, and conclude it replaced the summary.

### Conclusion from Testing

The misplaced example above is **not** included in the valid Java file `SummaryTagExample.java`. Putting it in the main source while enabling `-Werror` will fail the pipeline, defeating the goal of having a clean Javadoc-generating demo.

## 18. Another Confusion: Using `@summary` as a Block Tag

An **intentionally wrong** example, not code to copy:

```java
/**
 * First description line.
 *
 * @summary This is not a valid usage
 * @return an integer
 */
public static int wrongBlock() {
    return 2;
}
```

`@summary` is at the start of the line, but **lacks the `{...}` braces** of an inline tag.

On the tested JDK 24 standard doclet, this case reports:

```text
error: incorrect use of inline tag
```

**How to fix:**

```java
/**
 * {@summary Creates an illustrative integer.}
 *
 * @return an integer
 */
public static int correct() {
    return 2;
}
```

Quick comparison:

| Way of Writing | Verdict |
| --- | --- |
| `{@summary Content.}` **at the beginning of the main description** | Correct |
| `{@summary Content.}` **after the first sentence** | Misplaced; does not select the summary |
| `@summary Content.` at the start of a line | Syntax error; not a block tag |
| `{@summary ...}` after `@param` | Not the beginning of the main description |
| Opening description with a clear sentence, **no tag** | Valid; automatic summary |

## 19. How to Organize Standard Documentation for a Public API

Method documentation is usually easy to read in this order:

```java
/**
 * {@summary Converts an input string into a normalized code.}
 *
 * <p>Contract: trims leading/trailing whitespace and replaces separators
 * according to system conventions. Does not handle null data.
 *
 * @param input the input string, must not be null
 * @return the normalized code
 * @throws IllegalArgumentException if input is invalid
 * @since 10
 */
```

This is a **documentation comment illustration** without a method declaration/implementation, so it is not standalone Java source. It demonstrates the division:

- **Summary**: one sentence stating the API's purpose.
- **Main description**: behavior, limits, rules, examples.
- **Parameters/returns/exceptions**: per-component contract.
- **Metadata**: `@since` and useful supplementary info.

### Write Summaries That Make Sense Standalone

In an API table, a summary stands beside the signature without showing the entire long description. Avoid:

- "Read below."
- "Does this work."
- "Processes normally."
- "New method."

Prefer writing:

- "Builds a reference code by combining a prefix with an integer."
- "Returns the current buffer size in characters."
- "Validates the input code against the declared rules."

Do not mention behavior that the implementation **does not guarantee**, even if it makes the sentence sound stronger.

## 20. Periods, Abbreviations, First Sentences, and the Need for the Tag

A traditional Javadoc issue is distinguishing a **sentence-ending period** from periods inside:

- Version names (`v1.0`, `2.3.4`).
- Domain names (`example.com`).
- Filenames (`config.properties`).
- Abbreviations (`e.g.`, `i.e.`), depending on locale.
- HTML elements or marked-up text.
- Code expressions containing periods and spaces.

Javadoc can select the first sentence using its corresponding algorithm, but **you should not write documentation assuming every period will be recognized properly**.

`{@summary ...}` gives the author an explicit boundary, especially when the explanation must start with complexly formatted data.

Example:

```java
/**
 * {@summary Reads configuration for an application version.}
 * The system supports filenames formatted as config.v1.0.properties.
 * The remainder describes file lookup rules and error handling.
 */
```

The summary is still determined by the **tag**, independent of the filename containing multiple periods.

### Do Not Turn the Tag into a Trick to Hide Wrong Content

If an API lacks a clear contract, writing a summary or not does not solve the problem. A good explicit summary must rest on **accurate API semantics**, without hiding exceptions, side effects, or important breaking behavior.

## 21. `{@summary}` in Modern Markdown Documentation Comments

Starting in **JDK 23**, Javadoc adds **Markdown documentation comments** using the `///` prefix per line, alongside traditional `/** ... */`.

Inline tags (including `{@summary ...}`) can still be used in Markdown documentation comments per the current standard doclet, provided the tag is at the **beginning of the main description** when controlling the summary.

**JDK 23+** illustrative example:

```java
/// {@summary Provides a utility for encoding short data.}
///
/// Further explanation using **Markdown** syntax.
public final class MarkdownSummaryExample {
}
```

**Compatibility note:** the `///` example requires a modern JDK toolchain supporting Markdown documentation comments to be recognized as Javadoc. It is **not** a replacement for the traditional example compiled with `--release 17`.

In a project targeting JDK 17, prefer traditional Javadoc `/** ... */` as in the complete program in Section 15. Do not take a JDK 23 feature and claim it existed in Java 10.

### Using Markup in Markdown Comments

Per the specification, inline tags are recognized outside code spans/fenced code blocks. Writing the string `{@summary ...}` **inside a code span** or Markdown code fence makes it **literal illustrative text**, not treated by the standard doclet as creating a summary.

For the tag to work, place it as **real Javadoc markup at the start of the comment**, not inside an example code block.

## 22. API, Tool, and Doclet Limitations

`{@summary}` is not a Java language feature affecting bytecode/runtime. Support scope depends on the tool reading Javadoc comments.

| Situation | What You Need to Know |
| --- | --- |
| `javac` compiles Java source | Tags inside comments do not alter code behavior |
| Standard `javadoc` JDK 10+ | Recognizes `{@summary}` per standard doclet rules |
| Javadoc JDK 26 | Still documents the tag and placement limits |
| JDK older than Java 10 | Not supported by default; requires an appropriate toolchain |
| Custom doclet or IDE parser | May interpret or display differently |
| Ordinary Java `//` comment | Not a Javadoc comment |
| String literal containing `{@summary}` | Not a documentation tag |
| `///` Markdown comment on modern JDK | Can be supported; requires an appropriate JDK/doclet |
| Markdown code fence inside a doc comment | Inline tags inside the fence are literal |

### How to Choose the Javadoc Version When Building

- Use a **pinned JDK toolchain** for documentation builds.
- If providing source for multiple JDKs, determine the **minimum Javadoc tool version**.
- Check `javadoc -version`/`java -version` in the pipeline when needed.
- Do not assume `javac --release 17` makes **every** `javadoc` version generate HTML identical to JDK 17; `--release` controls `javac` compilation compatibility, whereas the standard doclet is determined by the running JDK tool.

Documentation generated by JDK 17 and JDK 26 may differ in **HTML structure, styling, and doclet features**, even while respecting the same summary tag semantics.

## 23. Testing Javadoc in CI/CD

A simple pipeline:

```bash
javac --release 17 -encoding UTF-8 SummaryTagExample.java

javadoc -quiet -Werror -Xdoclint:all \
        -encoding UTF-8 -charset UTF-8 \
        -d docs SummaryTagExample.java
```

**Meaning of the two steps:**

1. `javac` checks that the Java source compiles against the target API/bytecode.
2. `javadoc` validates Javadoc comments and generates documentation.

A file can **compile in Java successfully** yet **fail Javadoc generation** due to an invalid tag. That is why both steps are needed when a project treats API documentation as part of release quality.

### When Is `-Werror` Useful?

In the tested JDK 24, misplacing `{@summary}` may only produce a **warning**. If the build does not treat warnings as failures, documentation may still be generated with an unintended summary. Using `-Werror` ensures CI does not ignore such warnings.

**Not every warning originates from summaries.** `-Xdoclint:all` also detects issues such as missing or wrong `@param`, `@return`, malformed HTML, etc. When the build fails, read the full diagnostic and fix by error type rather than disabling doclint by default.

### Why Not Disable DocLint Just to "Go Green"?

Turning off `doclint` or `-Werror` only hides presentation/contract issues in documentation. For public APIs, a wrong summary can mislead users or cause them to pick the wrong overload. Fix the tag/position instead of treating documentation as secondary.

## 24. Common Mistakes Regarding Tag Placement

### Mistake A — Writing `@summary` like `@param`

Syntax error. **Fix:** use `{@summary ...}`.

### Mistake B — Placing the tag after the first sentence

No longer selects the summary and may trigger a warning. **Fix:** move it to the beginning of the main description.

### Mistake C — Placing `<p>` before the tag

Avoid if you want the tag to open the description. **Fix:** put `{@summary ...}` before paragraph markup.

### Mistake D — Placing the tag inside `@return` or `@param`

Wrong scope. **Fix:** place it in the main description; document return/param using separate block tags.

### Mistake E — Thinking the tag is only for methods

Wrong. The standard doclet supports module/package/type/constructor/method/field and appropriate documentation contexts.

### Mistake F — Thinking you must use the tag on every API

Not necessary. If the first sentence naturally makes a good summary, Javadoc can choose it automatically.

### Mistake G — Thinking `{@summary}` changes runtime output

Wrong. Comments are for documentation tooling, not changing Java algorithms.

### Mistake H — Copying the entire long description into the summary

Makes the Summary table hard to scan. **Fix:** one sentence stating the purpose clearly; move details below.

### Mistake I — Using the summary to replace `@param`/`@return`

Cannot replace parameter/return value contracts. **Fix:** each part gets its proper tag.

### Mistake J — Assuming a tag visible in Details controlled the summary

Not guaranteed. A misplaced tag can still render its content in Details. **Fix:** inspect the actual Summary table in HTML.

### Mistake K — Running only `javac`, not `javadoc`

Misses doclet diagnostics. **Fix:** include a docs generation step, preferring `-Werror`.

### Mistake L — Thinking Markdown code fences parse Javadoc tags

Wrong. Tags inside code fences/spans in Markdown doc comments are literal. **Fix:** place the tag in valid syntax outside the code block.

### Mistake M — Treating JDK 23 `///` as a JDK 10 feature

Historically wrong. **Fix:** distinguish the JDK 10 Javadoc summary tag from JDK 23+ Markdown doc comments.

### Mistake N — Writing summaries that claim things the code does not do

Content error. **Fix:** verify against Java behavior, tests, and exceptions.

### Mistake O — Depending permanently on HTML CSS/ids

The standard doclet can change layout across versions. **Fix:** verify the actual toolchain and output.

### Mistake P — Assuming custom doclets definitely behave like the standard doclet

No universal guarantee. **Fix:** check the actual doclet/IDE used in the build.

## 25. Code Review Checklist for `{@summary}`

1. **Correct syntax `{@summary ...}`**, not `@summary`?
2. **At the beginning of the main description**?
3. No sentence, `<p>`, or block tag preceding it?
4. Contains exactly **one main idea** rather than multiple hard-to-scan paragraphs?
5. Is the summary sentence semantically complete with reasonable punctuation?
6. Does it avoid claiming behavior that differs from the Java source?
7. For methods, does `@param` document all required parameters?
8. For methods returning a value, does `@return` describe the output?
9. For exceptions, does `@throws` reflect the contract?
10. For types, does the class-level summary describe the type's purpose?
11. For fields, does the summary describe meaning instead of repeating the identifier?
12. For constructors, does the summary clarify the object being created?
13. For packages/modules, is the documentation in the right file/declaration?
14. Is the tag needed, or is the automatic first sentence already clear enough?
15. Does it contain abbreviations/periods that make automatic summaries unstable?
16. Is `{@summary}` kept out of `@param`, code spans, and code fences?
17. If inline `{@return ...}` is present, did you avoid two tags competing for the first position?
18. Not confusing Javadoc with ordinary `//` comments?
19. Checked that the toolchain is recent enough to support the tag?
20. Ran `javac` and `javadoc -Xdoclint:all -Werror`?
21. Checked the actual **Summary table** rather than just Details?
22. Verified output after changing the JDK/doclet?
23. Eliminated `invalid use of @summary` warnings?
24. Ensured no **intentionally wrong** examples were copied into production code?
25. Does the summary help users choose the API quickly?

## 26. Practice Exercises

**Exercise 1.** Given the comment:

```java
/**
 * {@summary Finds a code by key.}
 * Details on lookup and errors.
 * @param key the lookup key
 * @return the matching code
 */
```

Is the tag in the right position?

**Exercise 2.** Given the comment:

```java
/**
 * General description. {@summary Finds a code by key.}
 */
```

Which sentence does the standard doclet pick as the summary?

**Exercise 3.** Can you write `@summary Description.` at the start of a line?

**Exercise 4.** Can the main description continue after `@return`?

**Exercise 5.** Without `{@summary}`, how does Javadoc choose the summary?

**Exercise 6.** Can the tag be used on fields?

**Exercise 7.** Can the tag be used on packages/modules?

**Exercise 8.** Can a summary replace `@throws`?

**Exercise 9.** If `javadoc` warns about an invalid tag while `javac` succeeds, does the code need fixing?

**Exercise 10.** When a description has multiple periods in a filename, why is `{@summary}` useful?

**Exercise 11.** Does `{@summary}` make a method run faster?

**Exercise 12.** When you want to document both return value and a separate summary, which tags should you use?

**Exercise 13.** Did `///` Markdown doc comments exist in Java 10?

**Exercise 14.** Is an `{@summary}` inside a Markdown code fence parsed as a tag?

**Exercise 15.** Can the content of a misplaced tag still appear in Details?

**Exercise 16.** Why enable `-Werror` in an API docs generation CI pipeline?

**Exercise 17.** If there are both a class summary and a method summary, where is each tag placed?

**Exercise 18.** Should you write a summary like "Processes according to the conditions stated below"?

**Exercise 19.** When switching from JDK 17 to JDK 26, must the HTML output be byte-identical?

**Exercise 20.** If the source already has a clear first sentence, is adding the tag mandatory?

**Answers:**

1. Yes, the tag opens the main description.
2. The first sentence "General description." is selected; the late tag does not change the summary and may trigger a warning.
3. No. The valid syntax is **inline `{@summary ...}`**.
4. No. The main description ends before the first block tag.
5. By the mechanism that determines the first sentence of the main description.
6. Yes, the standard doclet supports fields.
7. Yes, in appropriate package/module documentation comments.
8. No; `@throws` has its own role.
9. Yes; `javac` does not replace Javadoc validation.
10. It lets you explicitly specify the boundary of the summary sentence.
11. No; the tag does not change bytecode/runtime behavior.
12. `{@summary ...}` at the start and `@return ...` in block tags.
13. No; Markdown documentation comment support was added after Java 10 (JDK 23).
14. No, it is literal text inside the Markdown code block.
15. Yes; rendering text does not mean selecting it as the summary.
16. So warnings like tag misplacement fail the pipeline.
17. At the beginning of the **main description of each respective declaration**.
18. Avoid it; the summary provides no main functionality when standing alone.
19. No. Doclet versions can change layout/HTML structure.
20. No; the default first-sentence summary is usually sufficient.

## 27. Summary

- **Java 10 added the inline tag `{@summary text}`** to specify the summary of an API description.
- **The tag must be at the beginning of the main description** to have summary-selection meaning; leading whitespace is different from actual prose/paragraph markup preceding the tag.
- **`@summary` is not a valid block tag**; curly braces `{...}` are required.
- If the tag is placed late, it may still render text without changing the summary, and modern Javadoc may warn `invalid use of @summary`.
- Without the tag, Javadoc **infers the first sentence** of the main description.
- The standard doclet allows the tag in **modules, packages, types, constructors, methods, fields**, and appropriate documentation contexts.
- The tag **does not replace `@param`, `@return`, `@throws`**, does not alter Java behavior, and is not a substitute for detailed documentation.
- The Java 17+ demo and `javadoc -Xdoclint:all -Werror` verified both explicit and automatic summaries in HTML.
- **Markdown `///`** is a newer JDK feature and should not be attributed to Java 10; the summary tag still works within doclet-supported scope.
- Choose a concise, complete sentence that matches the code accurately; keep Javadoc warnings at zero in API releases.

## 28. Official References

1. [Oracle Java SE 26 — Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html): `{@summary text}` only has meaning at the beginning of the main description; table of supported contexts; inline/block tag rules.
2. [Oracle Java SE 10 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/10all-relnotes.html): feature *Comment Tag for Summary of an API Description*, JDK-8173425.
3. [OpenJDK JDK-8173425 — Javadoc needs a new tag to specify the summary](https://bugs.openjdk.org/browse/JDK-8173425): motivation for adding the tag.
4. [Oracle Java SE 26 — The javadoc Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html): `-encoding`, `-charset`, `-d`, `-Werror`, and generating API documentation.
5. [Oracle Java SE 26 — Documentation Comment Overview](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html#documentation-comments): main description, block tags, inline tags, and traditional/Markdown documentation comments.
6. [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` support from JDK 23, to distinguish from `{@summary}` in JDK 10.
7. [Oracle Java SE 26 — DocLint](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html): checking Javadoc quality and handling diagnostics.
8. [Oracle Java SE 26 — `{@return}` inline tag](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html#return): comparing placement and different role from `{@summary}`.

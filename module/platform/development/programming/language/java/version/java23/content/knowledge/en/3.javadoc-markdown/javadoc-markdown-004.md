# Stripping Common Indentation and Preserving Meaningful Whitespace

## 1. Lesson Objectives

This lesson belongs to the **Javadoc Markdown** chapter of module `JAVA_VERSION_JAVA23`, focusing on **how the `javadoc` tool normalizes leading whitespace while preserving semantically meaningful whitespace** in documentation comments beginning with `///`. This is not merely cosmetic: indentation and trailing spaces can turn a paragraph into a code block, alter list nesting levels, or create line breaks in HTML.

After this lesson, you will be able to:

1. Explain the **three processing steps** for `///` comment content and determine the common indentation across **non-empty lines**.
2. Distinguish **Java indentation before `///`** from **Markdown indentation after `///`**.
3. Demonstrate how stripping common indentation still preserves **relative** indentation for displaying code blocks, sublists, and list continuation text.
4. Understand why **two trailing spaces** can carry meaning in CommonMark and why `trim()` can break documentation.
5. Write blank lines using proper `///` syntax so a documentation comment is not split into two independent groups.
6. Generate Javadoc HTML using JDK 23 or a supported newer JDK, verify the rendered output, and incorporate whitespace checks into code review/CI.

> **Knowledge still valid as of 29/11/2026:** **JEP 467 — Markdown Documentation Comments** was released in **JDK 23**, remains present in newer JDKs, is **not preview**, and **does not require `--enable-preview`**. The rules for stripping common indentation and preserving whitespace are documented consistently in both the **Oracle JDK 23 Javadoc Specification** and the **JDK 27 Specification**. JDK 23 is a non-LTS release past its regular update cycle; use it for learning in a controlled environment, while for project doc builds prefer a **vendor-supported JDK** and verify tools on the exact deployed version.

**Scope of knowledge:** Markdown in Javadoc is based on **CommonMark**, plus support for Javadoc tags/links and simple GFM tables. Do not assume every GitHub Markdown extension is supported or that external Markdown viewers behave identically.

## 2. Three Normalization Steps per the Specification

A Markdown documentation comment is a sequence of **consecutive lines**, each starting with optional whitespace followed by `///`. Its content is determined in order:

1. **Strip whitespace before `///` and the three `/` characters** on each line. This is Java source indentation, not text indentation.
2. **Shift content left**, removing **common** indentation until the **least-indented non-empty line** has no leading indentation. Empty lines are excluded when finding the minimum indentation.
3. **Preserve leading whitespace beyond the common indentation and all trailing whitespace**. Those spaces can have Markdown semantics, especially code blocks and hard line breaks.

```text
Java source line:
  [Java indent][///][Markdown content indent][text][trailing]
        |        |               |               |
        +--------+--> stripped   |               |
                      in step 1  +-- minus common-+
                                       indent
                 => keep RELATIVE indent + trailing whitespace
                                  |
                                  v
                     CommonMark / Javadoc render
```

**Do not implement this by calling `trim()` or `strip()` on every line.** Those two methods remove spaces that still carry meaning; the specification does not require every line after normalization to be pushed to column 0.

### 2.1. Java Indentation Differs from Content Indentation

```java
public class Receipt {
    /// Explanation for the field.
    ///
    ///     int total = 42;
    int total;
}
```

On the two lines with text:

- Before `///` there are **4 spaces** from being inside the class: **all stripped** in step 1.
- After `///` there is **1 space** on the explanation line and **5 spaces** on `int total = 42;`.
- The common indentation is **1 space**, so normalized content has 0 and 4 spaces respectively.
- Thanks to the empty `///` line in between, the four-space section can form an **indented code block** rather than joining the paragraph.

**Do not add the 4 spaces of Java indent to the 5 spaces of content and claim Markdown indentation is 9.**

### 2.2. Omitting the Space After `///` Is Allowed, but Avoid Arbitrary Mixing

```java
///No space after the slashes.
class First {}

/// One space after the slashes.
class Second {}
```

In a single-line group, both are valid documentation comments. However, in a **multi-line group**, mixing `///Text` with `/// Text` can drop the minimum indentation to 0, altering the remaining indentation of other lines. An easy-to-review convention: **one space after `///` for lines with text**, and **only `///` for blank lines**.

## 3. Computing Common Indentation with Visual Markers

In this section, `·` represents **one ASCII space**; **do not** paste that symbol into real Java files.

### 3.1. Case Where Common Indent Equals 5

Java source:

```java
public final class Example {
    ///     Value description.
    ///
    ///         int value = 42;
    int value;
}
```

After step 1, stripping Java indentation and the three slashes:

```text
·····Value description.
<blank line>
·········int value = 42;
```

Among **non-empty** lines, the minimum indent is **5**. Removing 5 common spaces yields:

```text
Value description.
<blank line>
····int value = 42;
```

The remaining four spaces **are not removed**, because they represent **intentional** indentation. With the blank separator line as shown, CommonMark recognizes `int value = 42;` as an indented code snippet.

**Easy mistake:** an indented code block cannot interrupt and terminate an ongoing paragraph on its own. If two lines are written consecutively without a block boundary, four spaces might not produce the expected result.

### 3.2. Case Where Common Indent Equals 0

```java
public final class Mixed {
    ///This line has zero whitespace after the slashes.
    ///    This line has four spaces.
    int n;
}
```

The least-indented line has indent 0; therefore **no additional spaces are stripped** in step 2. The second line keeps all four spaces, though whether it becomes indented code or continues the paragraph depends on CommonMark structure.

### 3.3. Do Not Strip Indentation Line-by-Line Independently

Suppose after step 1 a group has these indentations:

| Content Line | Initial Indent | Remaining Indent with Common Indent = 2 |
|---|---:|---:|
| Description sentence | 2 | **0** |
| Sublist item | 4 | **2** |
| Code line | 6 | **4** |
| Another line | 3 | **1** |
| Empty `///` line | Excluded | Does not lower min |

Calling `line.stripLeading()` per line reduces all of them to 0, flattening list/code hierarchy. Calling `line.strip()` also destroys trailing spaces.

## 4. What Meaning Does Leading Whitespace Carry After Normalization?

| Markdown Construct | What Can Remaining Indent Determine? | Notes |
|---|---|---|
| **Paragraph** | A single newline is normally treated as a *soft line break* | Not an automatic HTML line break |
| **Indented code block** | 4 leading spaces can form a code block | Requires a valid block boundary |
| **List** | Space count determines nested items and continuations | Must account for list marker width |
| **Fenced code block** | Preserves code indentation inside fences | Must open/close fences properly |
| **Blockquote** | Indent and `>` marker define quote structure | Do not strip arbitrarily |
| **Simple GFM table** | `\|` characters structure the table; spaces align source | Subject to Javadoc limits |
| **Javadoc tags** | `@param`, `@return` remain tags outside code spans/blocks | Do not use spaces to escape tags |

When pasting multi-line code into Javadoc, a **fenced code block is usually easier to maintain than counting 4 spaces**. Still, for an intentional indented code block, common-indent normalization must preserve the four-space difference.

### 4.1. Indented Code Block with Blank Separator Lines

```java
public final class Total {
    /// Simple example:
    ///
    ///     int total = 4;
    ///     total += 2;
    ///
    /// Expected result is 6.
    public static int value() {
        return 6;
    }
}
```

After stripping common indentation, the code lines still start with four spaces; the snippet is separated by `///` lines. Without the preceding blank line, CommonMark may treat the indented line as a continuation of the paragraph.

### 4.2. Fenced Code Block Preserves Program Body Indentation

To display Java source **containing triple backticks**, this lesson uses **four backticks on the outer fence**; when copying into a `.java` file, keep only the lines starting with `///`.

````java
public final class ExampleFence {
    /// How to compute the sum:
    ///
    /// ```java
    /// int sum = 0;
    /// if (sum == 0) {
    ///     sum += 2;
    /// }
    /// ```
    ///
    /// See also [Integer].
    public static int next(int value) {
        return value + 1;
    }
}
````

In the rendered content, the `if` body preserves its indentation because it is **literal code inside the fence**. JavaDoc tags like `{@link String}` if placed **inside a code fence** are literal text, not interpreted as Javadoc links.

No preview flag is needed for Javadoc Markdown; do not confuse it with `{@snippet ...}`, another Javadoc feature for code examples with deeper annotation/control capabilities.

## 5. Preserving Trailing Whitespace: Soft Breaks and Hard Line Breaks

In CommonMark, **a newline inside a paragraph is not always an HTML line break**. Content like:

```java
public final class LineBreaks {
    /// First line of text.
    /// Second line of text.
    public static void example() {}
}
```

is usually treated as **one paragraph** with a *soft line break*. Browsers may render both lines as one text line with a space, depending on CSS/rendering. Do not infer “two `///` lines = two forced lines on the HTML page.”

### 5.1. Two Trailing Spaces Create a Hard Break

In CommonMark, **at least two spaces at the end of a line** before a newline create a **hard line break** (typically rendered as a break element equivalent to `<br>`). **Javadoc preserves trailing whitespace** during normalization, so this rule remains meaningful.

The Java sample below has **two real ASCII spaces after the period** on `Step one.`:

```java
public final class TwoSpaceBreak {
    /// Step one.  
    /// Step two.
    public static void run() {}
}
```

To see the two invisible spaces, represent the same content with `·` **only in the diagram**:

```text
///·Step·one.··
///·Step·two.
              ^^ two spaces AFTER period, BEFORE newline
```

The expected result is **two lines in the same paragraph**, not two distinct paragraphs. This is why you should **not run automatic `trimTrailingWhitespace`** over every `///` line when a project intentionally uses two-space breaks.

### 5.2. Alternatives Easier to Review

If your team's formatter always strips trailing spaces, you can choose options that do not rely on invisible whitespace:

**CommonMark line break using a trailing backslash:**

```java
public final class BackslashBreak {
    /// Step one.\
    /// Step two.
    public static void run() {}
}
```

**Create a new paragraph with an empty `///` line:**

```java
public final class ParagraphBreak {
    /// First paragraph.
    ///
    /// Second paragraph.
    public static void run() {}
}
```

The two approaches differ:

- A trailing backslash (or two trailing spaces) creates a **hard break inside the same paragraph**.
- An empty `///` line creates a **boundary between two paragraphs**, usually with different layout spacing.
- Inline HTML `<br>` can also create a line break, but prefer clear Markdown syntax and avoid overusing HTML when unnecessary.

**Do not intentionally add trailing spaces to align columns in a paragraph.** Preserving trailing spaces deliberately is only appropriate where Markdown rules define a meaning. To preserve multiple spaces *in the middle* of text, use code spans/blocks or appropriate HTML/CSS: normal HTML paragraphs collapse consecutive spaces.

### 5.3. Adding a Line Break Is Not Adding Spaces Before `///`

Comparison:

| Source Editor Change | What Can It Do? |
|---|---|
| Remove four spaces **before** `///` while keeping valid Java syntax | Only changes source indentation; Markdown content after step 1 can remain identical |
| Remove four spaces **after** `///` on a code line | Alters indented code / list nesting |
| Remove **two trailing spaces** before newline | Hard break turns into a soft break |
| Insert a truly blank line between two `///` lines | Splits into **two documentation comment groups**, risking losing the first part |
| Replace `///` line with `/// ` line | Still an empty documentation comment line; indent computation relies on non-empty lines |

**Review rule:** enable visible whitespace in the IDE when debugging, without requiring preserving all trailing spaces; preserve only those needed for documentation with corresponding render tests.

## 6. Preserving Indentation of Lists and Continuation Content

### 6.1. Lists and Nested Lists

```java
public final class ListDoc {
    /// Workflow:
    ///
    /// - Initialize data.
    ///   - Create an empty list.
    ///   - Add two items.
    /// - Verify results.
    ///   Additional note for the verification step.
    public static void execute() {}
}
```

So that the relative structure after stripping common indentation remains accurate:

- The `-` of level-1 items starts at Markdown column 0.
- The `-` of the two level-2 items retains **2 spaces** before the marker.
- The `Additional note...` line retains **2 spaces** to stay within the continuation content of the preceding item.
- Do not run a “normalize” script that strips all leading spaces after `///`, because that can flatten items to the same level or detach continuation prose from the list.

Compute list indentation based on **list marker width and content indent**, not a blanket “every two spaces is a sublist” rule. With markers like `10.` or checkboxes, content indentation must adjust accordingly to avoid misalignment when numbers change.

### 6.2. Code Content Inside a List

Fenced code is usually more stable when nested inside long lists:

````java
public final class ListWithCode {
    /// Execution steps:
    ///
    /// 1. Initialize counter.
    /// 2. Increment counter:
    ///
    ///    ```java
    ///    int count = 1;
    ///    count += 2;
    ///    ```
    ///
    /// 3. Verify results.
    public static void example() {}
}
````

For the fence to belong to the right list item, you must preserve the **indentation of the code fence and related lines** per CommonMark rules; this is why relative indentation must be kept. If HTML rendering places the code block outside the list, inspect the output and adjust indentation/source rather than counting spaces before `///`.

**Do not over-indent the start of a paragraph to “make it look pretty.”** CommonMark has strict block container rules; accidental 4-space indentation can turn prose into code.

## 7. Consecutive Empty `///` Lines vs. an Empty Source Line

A documentation comment sequence requires `///` lines to be **adjacent**.

### 7.1. Correct: The Blank Line Is Part of the Comment

```java
public final class GoodGap {
    /// First description paragraph.
    ///
    /// Second description paragraph.
    public static void run() {}
}
```

The `///` line between the two sentences **is still a documentation comment**, with empty content. Javadoc sees **one three-line sequence**, so it can render two paragraphs.

### 7.2. Wrong: Empty Source Line Terminates the Sequence

```java
public final class BrokenGap {
    /// First paragraph will not be part of the method description.

    /// Second paragraph is the comment closer to the method.
    public static void run() {}
}
```

A **completely empty source line** in between splits the two `///` sequences; when multiple documentation comments precede a declaration, **only the comment closest to the declaration is chosen**, and the earlier part is a dangling comment that does not describe the method.

This mistake happens easily when an IDE inserts blank lines automatically or when someone deletes `///` to “give code breathing room.”

### 7.3. Wrong: Inserting Another Comment Style into the Sequence

```java
public final class InterruptedDoc {
    /// Part A will be broken by an ordinary comment.
    // Note for developers, not a doc comment.
    /// Part B is closer to the method.
    public static void run() {}
}
```

An ordinary `//` comment also cuts a `///` sequence. If writing an explanation **for documentation**, continue with `///`. If writing only a developer note, place it outside the documentation comment group properly so public docs are not split accidentally.

### 7.4. Empty Lines Do Not Drop Common Indent to 0

```java
public final class GapAndIndent {
    ///    A paragraph with large common indent.
    ///
    ///        int n = 7;
    public static int value() {
        return 7;
    }
}
```

The empty `///` line **does not force common indent to 0**; only **non-empty lines** are used to find the minimum indent. Thus after normalization, `int n = 7;` still retains four extra spaces.

## 8. Tabs, Invisible Spaces, and Formatters

The specification mentions **whitespace characters**, yet tabs have **varying visual widths** across editors and column-measuring algorithms. Mixing tabs and spaces makes list/code indentation hard to predict when rendered.

**Helpful project conventions:**

1. **Use spaces in Markdown content after `///`**; do not rely on one IDE's tab width.
2. Allow Java indentation before `///` per the style guide, since that region is stripped before Markdown processing.
3. Use one space after `///` for normal prose; use extra spaces only intentionally.
4. Keep line endings consistent across the repo (LF or CRLF) and UTF-8 encoding; do not insert invisible non-breaking spaces pretending to be ordinary indentation.
5. When wanting a hard break, consider a **trailing backslash** if the team enforces stripping trailing whitespace.
6. Review generated HTML, because indentation that looks “clean” in Java source **is not enough to prove correct output**.

**Do not treat `String.stripIndent()` as an exact second normalization rule for Javadoc content.** The specification states common-indent removal is **similar** to `String.stripIndent` except **without special handling of trailing blank lines**; using that API to emulate every case 1:1 can diverge. For real parsing/rendering, the `javadoc` tool itself is the canonical source of truth.

## 9. Complete Lab: `MarkdownSpacing23.java`

Create **`MarkdownSpacing23.java`** with the following content. The example requires no dependencies, uses no preview features, and does not depend on a specific JVM implementation.

````java
/// Demonstrates whitespace rules of **Javadoc Markdown** since JDK 23.
///
/// # Usage
///
/// Call [MarkdownSpacing23#increment(int)] to increment an integer.
/// The code/list descriptions below keep **relative** indentation.
public final class MarkdownSpacing23 {

    private MarkdownSpacing23() {
        // Utility class.
    }

    /// Increments the input value by one.
    ///
    /// - Receives the current value.
    ///   - In this example there is no I/O or shared state.
    /// - Returns the new result.
    ///
    /// Indented code illustration:
    ///
    ///     int total = 3;
    ///     total += 1;
    ///
    /// Fenced code illustration:
    ///
    /// ```java
    /// int result = increment(3);
    /// System.out.println(result); // 4
    /// ```
    ///
    /// Preparation step.  
    /// Execution step.
    ///
    /// @param value value to increment
    /// @return input value plus one
    public static int increment(int value) {
        return value + 1;
    }
}
````

**Important:** on the line `Preparation step.` there are **two real ASCII spaces at the end of the line, before the newline**. Some copy-paste interfaces or formatters may strip them; if missing, this becomes a soft break. Check by **turning on whitespace visibility** in your IDE or inspecting raw characters on the line in your editor. If your team cannot retain trailing spaces, change the example to a trailing backslash or use separate paragraphs.

### 9.1. Compiling and Generating Documentation

In a terminal where `java`, `javac`, and `javadoc` all point to JDK 23 or a suitable newer JDK:

```bash
java --version
javac --version
javadoc --version

javac -encoding UTF-8 --release 23 MarkdownSpacing23.java

javadoc -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all \
    -d docs \
    MarkdownSpacing23.java
```

**Windows PowerShell:** run the `javadoc` command on **one line**, or use PowerShell's line continuation character, the backtick (unlike `\` in POSIX shells):

```powershell
javadoc -encoding UTF-8 -docencoding UTF-8 -Xdoclint:all -d docs MarkdownSpacing23.java
```

**Expected result:** creates the `docs/` directory and the class documentation page, typically `docs/MarkdownSpacing23.html` in the default package. Content includes the class description, nested list, two code snippets, and `@param`/`@return` descriptions for the method.

**Do not rely solely on `javac`'s exit code.** Successful Java compilation does not prove the Markdown rendered accurately: run **`javadoc` itself** and open the HTML.

### 9.2. Checking Results in HTML

Open the generated HTML page in a browser or safe HTML viewer and verify:

| Component | Expected | Error Sign |
|---|---|---|
| Class description | Has heading and link to `increment(int)` | Doc comment did not attach to class or link failed to resolve |
| Main list | Two level-1 items, one sub-item under the first | Formatter stripped 2 indentation spaces |
| Indented code | Two `int total...` lines inside a code block | Missing empty `///` or lost 4 spaces |
| Fenced code | Preserves braces and statement order | Missing opening/closing backticks or missing `///` prefix |
| Hard break | `Preparation step.` and `Execution step.` appear on two lines of the same paragraph | Two trailing spaces were stripped |
| Method tags | Contains text for `@param value` and `@return` | Tag got swallowed into code block or comment split |

**Do not verify by counting lines of HTML.** The doclet may adjust layout, CSS, and element structure across JDK updates. Verify **visual/semantic meaning** and decisive elements such as code blocks/lists/breaks/anchors.

### 9.3. Comparing with Negative Tests

Copy the file **inside your own lab directory** into experimental versions (do not write to the knowledge module):

1. **Remove the `///` line** between `Indented code illustration:` and `int total`. Rerun Javadoc; observe whether the code lines remain a code block.
2. **Delete four spaces after `///`** before the `int total` lines. The code block may become plain text.
3. **Delete the two trailing spaces** on `Preparation step.`. The hard break may become a soft break.
4. **Replace a `///` line with a truly blank line** between descriptions. Javadoc may take only the comment group closest to the declaration.
5. **Shift the method's entire `///` block 4 spaces right before the slashes**, without changing spaces after the slashes. Markdown output **should keep the same structure** because indentation before the slashes is stripped.

After each test, **output to a new directory** or delete the `docs` directory inside your lab directory and regenerate, avoiding viewing stale HTML. This exercise is meant to observe behavioral changes, **not to recommend intentionally breaking real project Javadoc**.

## 10. Measuring Indentation Lab with Plain Java SE

You can write a small program **simulating** the common-indent removal step to see the calculation clearly. This is **not a full Javadoc parser**: it assumes the learner already stripped the `///` prefix and uses only **ASCII spaces**, without full handling of tabs/Unicode or all CommonMark block rules.

Create **`IndentTrace23.java`**:

```java
import java.util.List;

public final class IndentTrace23 {

    private static int leadingSpaces(String line) {
        int count = 0;
        while (count < line.length()
                && line.charAt(count) == ' ') {
            count++;
        }
        return count;
    }

    public static void main(String[] args) {
        // Content AFTER stripping Java indent and the "///"" prefix.
        List<String> lines = List.of(
                "     Value description.",
                "",
                "         int value = 42;",
                "     First line.  ",
                "     Second line.");

        int common = Integer.MAX_VALUE;
        for (String line : lines) {
            if (!line.isBlank()) {
                common = Math.min(common, leadingSpaces(line));
            }
        }
        if (common == Integer.MAX_VALUE) {
            common = 0;
        }

        System.out.println("Common indent: " + common);

        for (String line : lines) {
            // Operates only on ASCII space example, does not trim end.
            int remove = Math.min(common, leadingSpaces(line));
            String result = line.substring(remove);

            if (result.isEmpty()) {
                System.out.println("<empty>");
            } else {
                System.out.println(result.replace(' ', '·'));
            }
        }
    }
}
```

Compile/run on JDK 23 or a modern JDK:

```bash
javac -encoding UTF-8 --release 23 IndentTrace23.java
java IndentTrace23
```

Expected output (`·` represents a space):

```text
Common indent: 5
Value·description.
<empty>
····int·value·=·42;
First·line.··
Second·line.
```

**Why does `First·line.··` keep two spaces?** Because the code only strips common indentation **at the start of lines**, without calling `trim` at the end. The program is designed to help visualize the preprocessing step; **do not use it as a replacement for Javadoc** on real documentation. Differences due to tabs, Unicode whitespace, CommonMark, and tag parsing must still be checked with `javadoc`.

### 10.1. Boundary with `String.stripIndent()`

Javadoc documentation notes a rule similar to `String.stripIndent()` yet **not a 1:1 equivalent call** in all cases, especially regarding trailing blank lines. `IndentTrace23` intentionally illustrates common indentation on sample strings and **preserves trailing spaces**, rather than teaching how to replicate `javadoc`'s entire implementation.

If your parser reads Java source and interprets documentation comments, **do not** write a regex stripping every `///` and calling `stripIndent()` assuming the result is always right; rely on the appropriate compiler/doclet API or verify against the Javadoc spec and test cases.

## 11. Surprising Edge Cases

### 11.1. A Line with Only `///` Is Not a “No-Op” Comment

This line can **connect two blocks of content into two paragraphs** while staying in the same documentation comment. The blank line counts as **content of the sequence**, yet **does not determine common indentation**.

### 11.2. `///` in the Middle of a Code Line Is Not a Doc Prefix

To be a Markdown documentation comment, a line must begin with **optional whitespace followed by `///`** and appear where Javadoc recognizes attachment to a declaration. Putting `///` inside a string literal or at the end of a line containing Java code does not make it a documentation comment.

### 11.3. `///` Allows Examples Containing Sequences Hard to Write in Block Comments

One advantage of line-comment syntax is illustrating characters such as the block-comment terminator `*/` without accidentally closing the documentation comment, as long as the text sits **inside a `///` line's content**. For example, inside a fenced code block:

````java
public final class ParserExample {
    /// Sample code with comment syntax:
    ///
    /// ```java
    /// /* internal description inside example */
    /// int value = 7;
    /// ```
    public static int sample() {
        return 7;
    }
}
````

No unusual escaping is needed to present comments in examples. This **differs** from using `/** ... */` itself to wrap traditional Javadoc content.

### 11.4. `@param` and `{@link}` Still Recognized in Context

- In the main description, `{@link String}` is an inline Javadoc tag; Javadoc also supports Markdown reference links such as `[String]`.
- `@param` at the start of a content line can open a **block tag**; indentation is not a reliable way to turn it into literal text.
- Inside a code span or code block, strings like `{@link ...}` and `@param` are treated as **text**, not tags.
- A Markdown comment has a main description and block tags: **the main description does not resume after block tags**. Do not use whitespace or blank lines expecting content after `@param` to return to the main description.

### 11.5. Javadoc May Still Generate HTML Even When Markdown Is Unintended

Per the specification, CommonMark can interpret certain “seemingly wrong” syntax as **plain text** without reporting an error. `javadoc` exiting with code 0 **does not prove indentation, hard breaks, or lists are right**. Hence review must inspect real HTML pages or have suitable snapshot/HTML assertions.

## 12. Troubleshooting and Verification Table

| Symptom | Likely Cause | Fix |
|---|---|---|
| Example code renders as a paragraph | Missing separator `///` line before **indented code block** | Add `///` line, keep four spaces beyond common indent; or use fenced code |
| One code line shifts left | Formatter stripped spaces **after `///`** | Restore relative indentation inside comment content |
| Description line renders as a code block | A line unintentionally kept 4 spaces | Recompute common indent of the sequence; check least-indented line |
| Sublist item becomes a top-level item | Spaces before child bullet were deleted | Keep proper indentation per CommonMark marker rules |
| Continuation prose leaves list | Continuation text lost indentation | Indent to match the list item's content indent |
| Two sentences fail to wrap onto separate lines as expected | Trailing spaces were stripped, leaving a *soft break* | Use 2 trailing spaces, trailing backslash hard break, or split paragraphs |
| HTML has too much vertical gap between paragraphs | Added `///` line instead of a hard break | Use a hard break if intending the same paragraph |
| First half of documentation comment vanishes | Blank source line exists between two `///` groups | Replace with a `///` line to keep the sequence contiguous |
| Javadoc warns of missing method description | `///` is not immediately before declaration or another comment intervened | Move comment right before declaration without breaking the group |
| `@param` renders weirdly or opens unintended section | Placed `@param` outside code literal / wrong block tag structure | Put tag in proper description spot; use code span/fence for literal text |
| Fenced code loses second half | Missing closing fence, mismatched backticks, or dropped `///` | Keep matching fences, review HTML |
| Source has literal `·` dots in content | Used whitespace visualization symbol as real source | Replace `·` with **ASCII spaces**; never put symbols in code |
| Tabs render differently between IDE and HTML | Mixed tabs/spaces, differing tab stops | Use spaces consistently in comment content |
| `javadoc` does not recognize `///` as doc comment | Running Javadoc older than JDK 23 or misplaced comment | Check `javadoc --version`, switch to supported JDK 23+ |
| Newer JDK Javadoc produces different HTML layout | Doclet/CSS evolved across updates | Compare block/line-break semantics and links, do not rely on byte-for-byte HTML |
| `javac` PASSES yet documentation is wrong | Compiling does not evaluate CommonMark rendering | Run `javadoc`, open HTML, inspect structure and doclint |
| `trim()` per line gives wrong output | Strips relative indentation / trailing spaces | Strip only common indent per spec; let `javadoc` perform it |

### 12.1. Ordered Diagnostic Steps

When output differs from expectations, proceed in sequence:

1. **Verify tools:** `javadoc --version` is JDK 23 or newer, processing the exact source file.
2. **Check `///` continuity:** are all lines adjacent, with no blank source lines or ordinary `//` comments intervening?
3. **Mentally strip prefix:** distinguish exact Java indentation before the slashes from Markdown indentation after the slashes.
4. **Find common indent:** consider only non-empty lines; locate the least-indented line.
5. **Compute remainder:** for each line, subtract common indent from initial indent; **do not trim trailing spaces**.
6. **Identify blocks:** paragraph, list, nested list, indented/fenced code, block tags, or raw HTML.
7. **Inspect HTML page:** check visually/in browser and check `javadoc` logs, adding decisive tests.
8. **Minimal fix:** restore spaces or add `///`/fences in the right spot; rerun Javadoc.

**Do not and should not** alter preview compiler flags, Java module opens, or install a different Markdown parser just to “solve” indentation issues in standard Javadoc.

## 13. Verification Workflow in Projects/CI

### 13.1. Code Review Checklist

A reviewer inspecting a change that adds or edits `///` should ask:

- Which line after `///` has the smallest indentation? Did it accidentally change the common indent?
- Are code blocks properly separated by `///` lines or using fences?
- Is a line with two trailing spaces an **intentional** hard break? If so, does the project formatter preserve it?
- Do sublists/continuation text stay under their parent item after indentation calculation?
- Are documentation comments **contiguous** and placed immediately before the declaration?
- Are block tags like `@param`/`@return` in the right section rather than mistaken for literal code?
- Do reference links point to valid Java elements without broken links?
- Is rendered HTML accessible (especially code blocks, headings, lists) and accurate?

**Do not set a blanket rule “all trailing spaces are errors” without exceptions or a safe replacement** for Markdown hard breaks. If the repo mandates stripping trailing spaces, **choose backslash hard breaks** in source to comply with both policies.

### 13.2. What Should Automation Check?

A documentation pipeline can follow these steps:

```text
Fetch exact commit and supported JDK vendor/build
                    |
                    v
Verify javadoc --version and UTF-8 encoding
                    |
                    v
Compile source / verify Java language level if needed
                    |
                    v
Run javadoc with -Xdoclint:all
                    |
                    v
Collect diagnostics and check Javadoc tags/links
                    |
                    v
Check HTML output or intentional snapshot:
  - paragraph vs code block
  - nested list
  - hard break
  - non-split comment
                    |
                    v
Approve merge or fix source whitespace properly
```

Simple project docs build example:

```bash
javadoc -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all \
    -d docs \
    MarkdownSpacing23.java
```

In real projects, the Maven Javadoc Plugin or Gradle `javadoc` task may select a **separate toolchain/doclet**. Verify the **JDK actually running Javadoc**, not just the terminal's JDK. Do not assume a `README.md` rendering Markdown means `///` in source will be handled identically in Javadoc.

**Automation limit:** `-Xdoclint:all` catches valid Javadoc/HTML/tag mistakes, yet cannot know the **intent** behind a deleted hard break if the result remains valid Markdown. Semantic HTML tests or visual review remain necessary for critical docs.

### 13.3. Diff Review Tips

When reviewing Markdown Javadoc documentation:

- Use **show whitespace changes** mode or diffs that do not ignore whitespace. “Ignore whitespace” options can hide the exact change that broke a code block.
- In an IDE, open **Render/Preview Javadoc** if supported, while treating the **target JDK's Javadoc tool** as the final reference.
- If source defines a public API, keep an automated doc-generation job running on PRs.
- Avoid putting secrets, tokens, credentials, or user data in code examples exported to API docs.
- Set appropriate publishing permissions, since Javadoc can generate public HTML pages from internal comments.

## 14. Practice Exercises with Solutions

### Exercise 1 — Compute Common Indent

Given content after stripping prefixes:

```text
····Line A
········Line B
<empty>
·····Line C
```

What is the common indent and how many spaces remain before each non-empty line?

**Answer:** common indent = **4**; line A has **0**, line B has **4**, line C has **1**. Empty lines do not determine minimum indent. This is subtracting the same amount across lines, not calling `stripLeading()` per line.

### Exercise 2 — Why Doesn't a Code Line Become a Code Block?

```java
/// Here is an example:
///     int n = 1;
public class MissingGap {}
```

Explain why it can still be a continuing paragraph, and how to fix it.

**Answer:** CommonMark does not allow an indented code block to interrupt an ongoing paragraph; add an empty `///` line before the code line or use a fence.

### Exercise 3 — Which Indentation Is Removed?

```java
public class Alignment {
        /// Documentation indented inward.
        ///   This line has two extra spaces.
        public void run() {}
}
```

**Answer:** Java indentation (8 spaces before `///`) is **completely removed**. Content indentation after the slashes is 1 and 3, so common indent is 1; the second line **retains two spaces**. Do not add 8 into the calculation.

### Exercise 4 — Lost Hard Break

Two `///` lines previously rendered on separate lines, then merged onto one line after enabling a “trim trailing whitespace” formatter. Name **at least two fixes**.

**Answer:** intentionally retain **at least two trailing spaces** and configure a suitable formatter exception; or use a **trailing backslash hard break** at the end of the line. If two separate paragraphs are desired instead of two lines in the same paragraph, use an empty `///` line. Always rerun Javadoc to check actual output.

### Exercise 5 — Broken Comment Sequence

```java
/// First explanation.

/// Second explanation.
public class Split {}
```

Which sentence attaches to the class?

**Answer:** only the **comment group closer to the declaration** (the second group). Replace the completely blank line with `///` so both belong to one documentation comment.

### Exercise 6 — Nested Lists

Given:

```java
/// - Step 1
///   - Step 1.1
/// - Step 2
public class Steps {}
```

If two spaces after the slash before `- Step 1.1` are removed, what can happen?

**Answer:** item 1.1 can shift to the **same level** as the main items instead of being a sub-item. Do not rely on Java indentation before `///` to restore list nesting.

### Exercise 7 — Fenced Code and Javadoc Tags

Inside a fence, the text contains `@Override` and `{@link String}`. Should JavaDoc interpret those characters as tags/links?

**Answer:** **No**. Inside fenced/indented code blocks or inline code spans, content is literal text. Outside those regions, Javadoc tags are processed normally.

### Exercise 8 — End-to-End Practice

Create `MarkdownSpacing23.java` yourself, run `javac` and `javadoc`, and verify:

- Exactly 2 list levels.
- Both indented and fenced code blocks present.
- A hard break between `Preparation step.` and `Execution step.`.
- Valid `@param` and `@return`.
- No forgotten documentation paragraph caused by splitting the `///` group.

**Self-grading answer:** mark “pass” only once you have HTML output and verified all five items above. Compiling alone does not complete the exercise.

## 15. Retention Checklist

- [ ] Know JEP 467 Javadoc Markdown exists since JDK 23 and remains supported on modern JDKs; **no preview required**.
- [ ] Recognize valid comments as **consecutive** lines, each optionally indented before `///`.
- [ ] Know Java indentation before `///` is stripped before processing Markdown content.
- [ ] Find **min indent only across non-empty lines** after prefix removal.
- [ ] Subtract only **common indent**, keeping excess indentation of code/lists.
- [ ] Do not substitute `trim`/`strip`/`stripLeading` per line as the algorithm.
- [ ] Understand 4-space indented code blocks require a proper block boundary.
- [ ] Know how to use fenced code and preserve internal indentation.
- [ ] Know two trailing spaces or a trailing backslash can create a **hard line break**.
- [ ] Know an ordinary newline inside a paragraph may just be a **soft break**.
- [ ] Know a `///` line keeps a blank line **inside the comment**, unlike a blank source line.
- [ ] Do not insert `//` or a blank source line inside a `///` sequence attached to a declaration.
- [ ] Use spaces consistently after `///`, avoiding mixed tabs.
- [ ] Do not treat `@param` as literal text outside code blocks/spans.
- [ ] Ran `javadoc` on an appropriate JDK 23+, read warnings, and inspected HTML.
- [ ] Have a plan when formatters strip trailing whitespace or change list indentation.
- [ ] Choose a vendor-updated JDK for production doc builds; record exact JDK/toolchain used in CI.

## 16. Official Sources and Active References

1. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — origin of `///`, common-indent stripping algorithm, and trailing whitespace preservation; delivered in JDK 23.
2. [Oracle — JavaDoc Documentation Comment Specification, JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — specification at feature introduction; sections **Markdown Content** and **Markdown Documentation Comments**.
3. [Oracle — Markdown in Documentation Comments, JDK 24](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — guide to `///`, common indent, code blocks, Javadoc tags, GFM tables, links, and HTML.
4. [Oracle — JavaDoc Documentation Comment Specification, JDK 27](https://download.java.net/java/early_access/jdk27/docs/specs/javadoc/doc-comment-spec.html) — confirms indentation/whitespace rules continue in newer JDK docs; check official release docs matching your vendor/build when deploying.
5. [Oracle — The `javadoc` Command, JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — `-d`, encoding, doclint, and generating docs.
6. [Oracle — The `javac` Command, JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release` and compiling Java source, distinguishing compiler from doclet.
7. [CommonMark Specification](https://spec.commonmark.org/) — indented/fenced code blocks, whitespace, soft/hard line breaks, and lists.
8. [GitHub Flavored Markdown Specification — Tables](https://github.github.com/gfm/#tables-extension-) — basis for simple pipe tables supported by Javadoc.
9. [Oracle — Javadoc DocLint](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — `-Xdoclint` support, though valid output still needs semantic review.
10. [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) — example distinguishing an API feature standardized in JDK 24 from Javadoc Markdown standardized in JDK 23; do not use preview flags to handle indentation.

**Action summary:** Strip **only common indentation**, keep **differential indentation and trailing spaces**, write blank lines as **`///`**, then **inspect the HTML** generated by `javadoc`. That verification approach remains accurate on modern Java.

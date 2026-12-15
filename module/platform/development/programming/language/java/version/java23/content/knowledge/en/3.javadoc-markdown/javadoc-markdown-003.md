# Empty `///` Lines and Comment Termination Boundaries

## 1. Core Rule of Markdown Javadoc Since Java 23

**JEP 467 — Markdown Documentation Comments** adds syntax for writing API documentation directly in Java source using consecutive **`///`** lines containing CommonMark Markdown alongside JavaDoc tags. This feature is **official since JDK 23**, not preview, and continues to be supported in **JDK 24–27**.

The most important rule of this lesson:

> **To include an empty line inside a Markdown documentation comment, that source line must still begin with `///`. A physical empty line without `///` terminates the current comment group. If another `///` group is added closer to the declaration, the standard doclet selects the group closest to the declaration and does not merge the earlier group.**

Correct pattern:

```java
/// First description paragraph.
///
/// Second description paragraph.
public final class CorrectDoc { }
```

Wrong pattern if the intent is **one** documentation comment with two paragraphs:

```java
/// First description paragraph.

/// Second description paragraph.
public final class SplitDoc { }
```

In the wrong pattern, the blank space without `///` splits the source into **two groups**. The first comment is a **dangling comment**; only the paragraph near `SplitDoc` is used as Javadoc for the class. The Java source **can still compile normally**, making the lost description paragraph in HTML easy to miss.

This is the lesson **“Empty `///` Lines and Comment Termination Boundaries”** in the **Javadoc Markdown** chapter of module **JAVA_VERSION_JAVA23**. Following the principle of learning only knowledge **still applicable on modern Java**: rules from Java 23 remain valid on JDK 27, require no `--enable-preview`, and do not force running on an older JDK 23 release.

**Objective:** distinguish **source-comment boundaries** from **Markdown paragraph boundaries**, recognize split comments, write code fences/lists/tags properly, know how to inspect docs using `javadoc`, and prevent formatters from dropping API descriptions.

Sources: [OpenJDK JEP 467](https://openjdk.org/jeps/467), [Oracle JDK 23 Markdown Javadoc Guide](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html), [Oracle JDK 23 Doc Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html), [Oracle JDK 27 Markdown Javadoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html).

## 2. Comment Types to Distinguish

| Syntax in Java Source | Type | Used by `javadoc` as API Description? |
| --- | --- | --- |
| `// Internal note` | Ordinary end-of-line comment | **No** |
| `/* Internal note */` | Ordinary block comment | **No** |
| `/** API description. */` | Traditional documentation comment | **Yes** |
| `/// API description.` | One line of a Markdown documentation comment | **Yes**, if attached to a valid declaration |
| `    /// Indented description.` | Markdown documentation comment | **Yes**; leading whitespace allowed |
| `///` on its own line | Comment line with **empty** content | **Preserves the group**, creates a blank line in Markdown |
| `///   ` | Comment line with only whitespace after prefix | **Preserves the group** |
| Completely empty source line | No `///` | **Breaks the documentation comment group** |
| `//// multiple slashes` | Starts with `///` | Content still has a `/` character; should **not** be used as a blank line |

The specification states that Markdown documentation comments consist of **consecutive source lines**, each starting with **optional whitespace followed by three slashes**. Therefore:

```java
int code = 200; /// Comment after statement
```

is not suitable syntax for documenting variable `code`: Java source **precedes `///` on the same line**. Place documentation comments on their **own lines before the declaration**.

Declarations eligible for Javadoc include modules, packages, types, fields, constructors, methods, enum constants, etc. A `///` before a local variable inside a method body **does not make that variable an API** exported to HTML.

### 2.1. Markdown Comments and Traditional Comments Coexist

```java
/** Documentation in traditional Javadoc style. */
public class OldStyle { }

/// Documentation in Markdown.
public class NewStyle { }
```

Both are valid. However, **only one documentation comment is selected per declaration**; different comment styles or multiple adjacent `///` groups **do not** automatically concatenate into a single document.

## 3. An Empty `///` Line Creates a Paragraph Boundary **Inside One Comment**

### 3.1. Two Paragraphs Done Right

```java
/// Reads normalized data.
///
/// Returns elements in the order they appear in the source.
public final class DataReader {
    private DataReader() { }
}
```

After stripping the delimiter, Markdown receives content equivalent to:

```text
Reads normalized data.

Returns elements in the order they appear in the source.
```

That is **two Markdown paragraphs but only one Java documentation comment**. Because all three source lines begin with `///`, both paragraphs are included in `DataReader`'s HTML.

The following is also valid:

```java
    /// First paragraph.
    /// 
    /// Second paragraph.
    void process() { }
```

Spaces **before** `///` are source indentation. Whitespace **after** `///` is processed per Markdown rules; even if the middle line has a space after the delimiter, it remains a **blank line in the documentation content**, not a source comment termination boundary.

### 3.2. One Paragraph vs. Two Paragraphs

```java
/// A.
/// B.
void oneParagraph() { }
```

Two consecutive text lines usually belong to the same paragraph (soft line break) under CommonMark.

```java
/// A.
///
/// B.
void twoParagraphs() { }
```

Still one comment, but **two paragraphs**, thanks to an empty `///` line.

```java
/// A.

/// B.
void twoComments() { }
```

Here there are **two comments**, and **only B** is attached as documentation for `twoComments()`. Do not call a physical empty line a Markdown paragraph separator in this situation: it **ends the `///` group before CommonMark processes the content**.

### 3.3. Headings and Lists Still Belong to One Comment

```java
/// Display label processor.
///
/// # Processing Steps
///
/// - Read input.
/// - Strip whitespace.
/// - Preserve order.
///
/// See also [String#strip()].
public final class Labels {
    private Labels() { }
}
```

`///` lines separate paragraphs, lists, and headings without **splitting the source comment**. The standard doclet adjusts heading levels automatically when placing Markdown into the appropriate position in the API documentation.

## 4. Source Lines Without `///` Split the Comment

### 4.1. Physical Blank Space Causes the First Group to Be Dropped

```java
/// Important summary for the API.
/// This is the contract users need to read.

/// Another sentence closest to the declaration.
public final class SplitComment {
    private SplitComment() { }
}
```

The accurate reading:

1. Group **A** consists of the first two `///` lines.
2. The physical blank line **without `///`** terminates group A.
3. Group **B** starts at `/// Another sentence...`.
4. For declaration `SplitComment`, Javadoc picks group **B, closest to the declaration**.
5. Group A becomes **dangling**, not merged with group B.

One-line fix:

```java
/// Important summary for the API.
/// This is the contract users need to read.
///
/// Another sentence closest to the declaration.
public final class SplitComment {
    private SplitComment() { }
}
```

### 4.2. `//` and `/* ... */` Also Break the Sequence

```java
/// Summary A.
// Just an ordinary note.
/// Description B.
void doWork() { }
```

`//` in the middle **does not** begin with `///`, so A and B are **two comment groups**. The same happens with `/* note */` inserted in between. If the content belongs to API consumers, write it as a `///` line; if it is only for maintainers, move the ordinary note elsewhere so it does not split Javadoc.

### 4.3. Two Javadoc Styles Do Not Automatically Merge

```java
/** Description in the old style. */
/// Description in Markdown closer to the declaration.
public class MixedComment { }
```

They are **two separate documentation comments**, not a single two-part comment. The standard doclet takes the comment closest to the declaration. When migrating `/** ... */` to `///`, transfer **all content** and avoid leaving overlapping comments behind.

## 5. Two Kinds of Boundaries at Two Layers

```mermaid
flowchart TD
    A[Java source] --> B{Line starts with optional whitespace + ///?}
    B -->|Yes| C[Append content to documentation comment group]
    C --> A
    B -->|No| D[End group]
    D --> E[Select appropriate comment closest to declaration]
    E --> F[Normalize indentation and strip ///]
    F --> G[CommonMark paragraphs / lists / code fences]
    G --> H[Javadoc tags and links]
    H --> I[API HTML]
```

| Layer | Signal | Meaning |
| --- | --- | --- |
| **Java source** | Multiple consecutive lines starting with `///` | **One documentation comment** |
| **Java source** | Physical blank line, `//`, or other comment without `///` | **Ends** the group |
| **Markdown** | Blank line **after stripping `///`** | Separates **paragraphs** or Markdown blocks |
| **JavaDoc association** | Comment closest to a valid declaration | Determines the **one comment** attached |
| **Rendering** | Markdown + Javadoc tags | Generates HTML displaying documentation |

**Do not equate the number of blank lines with the number of comments.** One comment group can contain many paragraphs, code blocks, and lists; conversely, two comment groups may look like one long paragraph in Java source yet must not be joined automatically.

## 6. Whitespace and Indentation: Why Formatters Must Understand `///`

The Oracle JDK 23 Documentation Comment Specification describes three steps for processing content:

1. Remove **leading whitespace** on the source line and the first three slashes.
2. Shift content left by the **smallest indentation of non-empty lines**.
3. Preserve **remaining** leading and trailing whitespace, as it can create indented code blocks, list continuations, or hard line breaks in Markdown.

```java
public final class IndentationDemo {
    /// Description paragraph.
    ///
    ///     An indented code block line.
    ///
    /// Closing paragraph.
    public void run() { }
}
```

In the example, spaces **before `///`** are Java source indentation and do not break the group. Spaces **after `///`** are Markdown content after normalization.

Two common formatter pitfalls:

- **Deleting blank `///` lines entirely** when “cleaning up whitespace,” accidentally creating two comment groups.
- **Re-adjusting indentation after `///`**, causing code blocks or lists to render differently from the author's intent.

Turning `///   ` into `///` to trim trailing spaces usually keeps the comment contiguous. However, deleting **the `///` prefix itself** or turning it into a physical blank line **changes the boundary**.

## 7. JDK 23+ Lab: Class with Two Paragraphs, Heading, Code Fence, and Tags

Create **`src/docs/ParagraphDemo23.java`**. The program uses stable Java APIs; **`///`** is the Java 23 feature to practice:

````java
package docs;

/// Provides normalization for display labels.
///
/// Input labels may contain leading or trailing whitespace.
/// Normalization does not mutate the source string.
///
/// # Example
///
/// ```java
/// String label = ParagraphDemo23.normalize("  Java 23  ");
/// System.out.println(label); // Java 23
/// ```
///
/// See also [String#strip()] to understand whitespace removal.
public final class ParagraphDemo23 {
    private ParagraphDemo23() { }

    /// Normalizes a label by removing leading and trailing whitespace.
    ///
    /// `input` must not be `null`.
    ///
    /// @param input label to normalize
    /// @return string after stripping leading and trailing whitespace
    /// @throws NullPointerException if `input` is `null`
    public static String normalize(String input) {
        return java.util.Objects.requireNonNull(input, "input").strip();
    }
}
````

**Note on code fences in this article:** To show source containing **triple-backtick** fences inside, the lesson uses an **outer four-backtick fence**. When copying into a real Java file, copy only the lines **inside the code block**, not the lesson's four-backtick fence.

Key points to remember:

- The summary, second paragraph, heading, example, and closing sentence **form one `///` group**, attached to the class.
- Opening/closing Markdown code fence lines **must also start with `///`**. Backticks inside content are Markdown symbols, **not** Java comment terminators.
- The `normalize` comment has `///` before `@param`, keeping **main description and block tags in the same comment**.
- Neither `String.strip()` nor `Objects.requireNonNull` requires preview flags.

### 7.1. Compiling and Generating HTML

Run from the working directory containing `src/`:

```bash
java --version
javac --version
javadoc --version

# Use JDK 23-27 or a compiler still supporting --release 23.
javac --release 23 -d out src/docs/ParagraphDemo23.java

# Javadoc is a separate tool; no --enable-preview needed.
javadoc -d api-docs -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all src/docs/ParagraphDemo23.java
```

On Windows PowerShell, place the `javadoc` command on one line or use PowerShell's line continuation instead of Bash's `\`.

Open **`api-docs/docs/ParagraphDemo23.html`**. Verify the summary, **second paragraph**, “Example” heading, Java code block, `String.strip()` link, and `normalize` documentation including parameter, return, and exception.

**HTML from JDK 23 and JDK 27 does not have to match byte-for-byte.** Standard doclet layout can evolve; check **meaning and content**. `javac` can succeed even if the author accidentally splits comments, and `-Xdoclint:all` is not guaranteed to detect every dangling comment.

## 8. Control Lab: Change One Line and Lose the First Paragraph

Create **`src/docs/SplitParagraph23.java`**:

```java
package docs;

/// Paragraph A that should appear in Javadoc.
/// This is important information about the API.

/// Paragraph B closest to the declaration.
public final class SplitParagraph23 {
    private SplitParagraph23() { }
}
```

Generate Javadoc:

```bash
javadoc -d split-docs -encoding UTF-8 -docencoding UTF-8 \
    src/docs/SplitParagraph23.java
```

In **`split-docs/docs/SplitParagraph23.html`**, only paragraph B is attached to the class. Group A terminated because of the physical blank line.

Fix one line:

```java
/// Paragraph A that should appear in Javadoc.
/// This is important information about the API.
///
/// Paragraph B closest to the declaration.
public final class SplitParagraph23 {
    private SplitParagraph23() { }
}
```

Regenerate Javadoc into a **new output directory** and confirm **both paragraphs A and B** appear. That proves an empty `///` line operates at the **structural level**, not merely style.

## 9. Code Fences: Backticks Do Not Close a `///` Comment

Correct snippet:

````java
/// API usage example:
///
/// ```java
/// String name = "Ada";
///
/// System.out.println(name);
/// ```
public void showExample() { }
````

**Two separate syntax systems:**

- `///` on each line is the **Java source** prefix, defining one documentation comment group.
- Opening/closing fence markers **after `///`** are just **Markdown** content.
- A `///` line between two statements creates **a blank line inside the code fence**, without ending the comment.
- A line with only a fence marker **without `///`** is not how you close a Java comment, and may even fail to compile.

Broken snippet if expecting a single fenced code block:

````java
/// ```java
/// int a = 1;

/// int b = 2;
/// ```
public void brokenFence() { }
````

The physical blank line splits the group, leaving only the portion from `int b = 2;` to the closing fence attached to the method. The renderer may output unexpected HTML **without a clear Markdown error**.

### 9.1. Benefit of `///` When Examples Contain `*/`

In traditional `/** ... */` Javadoc, the `*/` sequence closes the block comment. Because `///` is an end-of-line comment, it can contain that sequence inside code examples:

````java
/// An example containing Java comments:
///
/// ```java
/// /* begin */
/// String regex = ".*/";
/// // Regular comment inside example
/// ```
public void demo() { }
````

**Every documentation line must still carry `///`**. The line `/// // Regular comment...` is a documentation line containing text `//`, unlike a standalone `//` line sitting between two `///` groups.

## 10. `@param`, `@return`, and Separating `///` Lines

JavaDoc divides a comment into the **main description** followed by **block tags**. `@param`, `@return`, and `@throws` need to stay inside the **same documentation comment** as the summary to document a method completely.

Correct example:

```java
/// Joins two label parts into one string.
///
/// Returns a label with a single space in between.
///
/// @param left left-hand label
/// @param right right-hand label
/// @return joined string of both labels
public static String combine(String left, String right) {
    return left + " " + right;
}
```

If the `///` line before `@param` is replaced by a physical blank line:

```java
/// Joins two label parts into one string.
/// Returns a label with a single space in between.

/// @param left left-hand label
/// @param right right-hand label
/// @return joined string of both labels
public static String combine(String left, String right) {
    return left + " " + right;
}
```

then the group closest to the method contains only **block tags**; the preceding main description was split off and dropped. Do not assume `@param` automatically picks up description sentences from another comment group.

**A separate pitfall:** After the first block tag, adding an empty `///` line and writing an ordinary sentence **does not return to the main description**. That text may be treated as **content of the currently open tag** until the next tag. A maintainable pattern is: **summary and prose first; an empty `///` line; block tags last**.

If you want to display `@param` as text rather than a JavaDoc tag, put it inside a Markdown inline code span or code block. Javadoc tags inside literal regions are processed as **text**, without creating tags.

## 11. Comment Position Relative to Declarations

A documentation comment should sit **immediately before the declaration** being documented, before annotations, modifiers, and declaration keywords:

```java
/// Describes the method API.
@Deprecated(forRemoval = false)
public void olderButSupported() { }
```

Do not insert another declaration between the comment and the target:

```java
/// Intended to document the process method.
private static final int LIMIT = 5;
public void process() { }
```

The comment above is closer to **field `LIMIT`**. It does not automatically move down to `process()` just because the prose talks about a method. Fixing `///` lines will not solve **attaching to the wrong declaration**.

Markdown documentation comments also apply to packages and modules when written in `package-info.java` or `module-info.java` at their proper declaration positions. The rule that **every line in the group must have `///`** does not change.

## 12. Checking in CI: Compiling Is Not Enough to Verify Content

A Javadoc verification workflow should have three layers:

### 12.1. Source Review

When reviewing `///` regions:

1. Look for physical blank lines sitting between two `///` lines intended to be one comment.
2. Look for `//` or `/* ... */` lines inserted inside a group.
3. Verify every line of a **fenced code block** starts with `///`.
4. Verify `@param/@return/@throws` are not separated from the summary.
5. Verify the comment precedes the **right declaration**, before annotations.
6. Check whether formatters/editors replace empty `///` lines with physical blank lines.

A tiny diff can drop a description:

```diff
 /// Important description.
-///
+
 /// Additional explanation.
 public void process() { }
```

**That is not a purely whitespace change.** Removing `///` splits the preceding group from the following group.

### 12.2. Generate Javadoc and Enable DocLint

```bash
javadoc -d api-docs -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all src/docs/ParagraphDemo23.java
```

`-Xdoclint:all` helps catch certain tag, reference, and HTML errors depending on the case; it is **not guaranteed** to catch every dangling comment. A valid comment B closest to the declaration can produce normal HTML even though the author accidentally lost content A.

### 12.3. Inspect Generated HTML Content

For critical APIs, add smoke checks:

- The HTML file for the documented class/method was created.
- Both **introductory sentence A** and **supplemental sentence B** are present.
- Parameters/Returns/Throws sections appear when needed.
- Code examples render as code blocks and links resolve.

Do not compare **verbatim full HTML** between JDK 23 and 27; the standard doclet may change valid markup/structure across versions. Use an HTML parser or check **meaningful content** on the corresponding target JDK.

## 13. Advanced Tooling: `Elements.getDocCommentKind`

The Java Compiler API in `javax.lang.model.util.Elements` supports reading documentation comments attached to elements:

- `getDocComment(Element)` returns the extracted and normalized comment content per the API contract.
- `getDocCommentKind(Element)` distinguishes comment kinds, where `Elements.DocCommentKind.END_OF_LINE` corresponds to `///` and `TRADITIONAL` corresponds to `/** ... */`.

**Limitation:** `getDocComment` for an element only returns the attached comment. It **does not list all dangling comment groups** excluded from API docs. If building a migration/lint tool to detect split sources, combine source-position/token analysis with the compiler API rather than only calling `getDocComment` and assuming all paragraphs survived.

For example, a `/** ... */` to `///` converter producing:

```java
/// Paragraph A.

/// Paragraph B.
public void m() { }
```

has **dropped paragraph A from the method's documentation comment**, even though the code compiles. That is a migration bug with **real educational and operational impact**, not a stylistic difference.

Sources: [Oracle JDK 23 Elements API](https://docs.oracle.com/en/java/javase/23/docs/api/java.compiler/javax/lang/model/util/Elements.html), [Oracle JDK 27 Elements API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/util/Elements.html).

## 14. Common Errors and Troubleshooting Table

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| HTML only has the last paragraph | Physical blank line split the `///` group | Replace with empty `///` and regenerate docs |
| `@return` exists but summary is lost | Blank source line precedes tags | Keep `///` on the line separating description and tags |
| Fenced code renders as literal text | A line lacks `///` or fence markers are unpaired | Keep prefix on **all lines** and inspect HTML |
| Description A missing while B remains | Two comment groups, B closer to declaration | Use one group or join with empty `///` |
| Extra slash appears | Used `////` as a blank line | Use `///` |
| Code block turned into prose | Incorrect whitespace after `///` | Check indentation or use fenced code |
| `javac` PASSES but Javadoc loses content | Compiler does not know the author wanted two paragraphs in one group | Run `javadoc` and inspect HTML |
| Formatter removes opening part | Deletes all empty `///` lines | Adjust formatter and review diff |
| `///` before local variable has no Javadoc page | Local variables are not public API declarations documented by standard doclet like methods/classes | Write comments on appropriate declarations |
| `///` not recognized on JDK 21 toolchain | JEP 467 was added in JDK 23 | Use JDK 23+ or traditional Javadoc when targeting lower |
| Thought `--enable-preview` was mandatory | Confused JEP 467 with Java 23 preview features | JEP 467 is **official**, no preview needed |
| `[Type#member()]` link fails | Reference does not exist or did not resolve | Use doclint and fix the JavaDoc link |

## 15. Exercises with Answers: Classifying Comment Boundaries

For each snippet, determine **how many `///` groups exist** and **which group Javadoc attaches to the method**.

### A1 — Empty `///` Line

```java
/// Alpha.
///
/// Beta.
void a() { }
```

**Answer:** One group; both Alpha and Beta belong to one comment, creating two Markdown paragraphs.

### A2 — Physical Blank Line

```java
/// Alpha.

/// Beta.
void b() { }
```

**Answer:** Two groups; only Beta attaches to `b()`. Alpha is dangling.

### A3 — Ordinary `//` Comment Intervening

```java
/// Alpha.
// Note only for source readers.
/// Beta.
void c() { }
```

**Answer:** Two groups; the ordinary comment splits the group; only Beta closest to the declaration is used.

### A4 — Indentation and Whitespace

```java
    /// Alpha.
    /// 
    /// Beta.
    void d() { }
```

**Answer:** One group, two paragraphs. Leading whitespace before `///` is allowed; the middle line has `///`, so it does not break the group.

### A5 — Four Slashes

```java
/// Alpha.
//// Remaining slash character.
/// Beta.
void e() { }
```

**Answer:** Still one group because `////` begins with `///`, but after stripping three slashes the content still has **one slash character**, so it is not a blank line. Not recommended for separating two paragraphs.

### A6 — JavaDoc Block Tag

```java
/// Checks the task.
///
/// @return true when processing succeeds
public boolean f() { return true; }
```

**Answer:** One group; has a main description together with `@return`. This is a valid way to separate block tags.

**Key distinction:** Number of comment groups and number of HTML paragraphs are **two different metrics**. In A5, a line with an extra slash can create unintended prose without ending the comment group.

## 16. Extended Practice Exercises

### Exercise B — Recover Lost Description

```java
/// Returns operation status code.
/// Code 0 means success.

/// @return status code
public static int status() {
    return 0;
}
```

**Task:** fix **one line** so the description includes both sentences and `@return`. Answer: replace the physical blank line with **`///`**, keeping the other lines.

### Exercise C — Code Fence with Internal Blank Line

Write a Markdown Javadoc on a method containing:

1. A summary sentence.
2. An empty `///` line.
3. A fenced code block with **two Java statements** separated by a blank line.
4. An empty `///` line.
5. A `@return` tag if the method returns a value.

Generate HTML with JDK 23+ and prove both statements are **inside the same code block**. Then intentionally replace the empty `///` inside the fence with a physical blank line, observe the change, and revert it.

### Exercise D — Write a Rule to Detect Suspicious Boundaries

Design a review/CI rule looking for the pattern: a `///` line, followed by a **physical blank line**, then another `///` before the same declaration. The rule can warn **“possible split Markdown documentation comment”**, but **should not blindly delete blank lines or join comments**: some separated groups may be intentional.

Combine the rule with generating Javadoc and **inspecting HTML content**. Do not claim a simple regex can completely handle Java syntax, annotations, nested declarations, and valid comment cases.

## 17. Checklist for Code Review and Java 23 → Modern JDK Migration

1. **Right JDK:** JEP 467 is official since **Java 23**, still documented in **JDK 27**, not preview.
2. **Keep prefix:** every line in a Markdown documentation comment must start with **`///`**, after optional leading whitespace.
3. **Preserve internal blank lines:** for paragraph separation, use an **empty `///` line**, not a physical blank line.
4. **Spot split comments:** broken `///` groups do not merge automatically; the comment closest to the declaration is chosen.
5. **Do not insert `//`/`/*...*/` arbitrarily** between lines intended to be one comment.
6. **Valid code fences:** opening/closing fences and code lines (including blank lines) must carry the `///` prefix.
7. **JavaDoc tags in the same group:** `@param`, `@return`, `@throws` belong in the same comment as the main description.
8. **Do not append prose after block tags expecting a new summary**; the main description ends at the first block tag.
9. **Watch whitespace and indentation:** Javadoc strips common prefix/indent, but remaining whitespace is meaningful in CommonMark.
10. **Attach comment to the right declaration:** place before annotations/modifiers without another declaration intervening.
11. **Choose one primary comment per API:** do not stack traditional and Markdown expecting merged output.
12. **Write a clear summary sentence:** a lone `///` is not enough to describe a public API.
13. **Do not just compile:** run `javadoc` with appropriate doclint and inspect HTML pages.
14. **Watch formatters and diffs:** a deleted `///` line can make the opening paragraph vanish.
15. **Use tooling with right semantics:** Compiler API/AST for attached comments, source scanning when checking dangling groups.
16. **Do not pin JDK 23 just for this feature:** the syntax keeps working on newer vendor-supported releases.

## 18. Official Sources and Ongoing References

1. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): milestone for **official Java 23** feature, rationale for Markdown in Javadoc.
2. [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): explains **contiguous `///`**, writing blank lines, CommonMark, JavaDoc tags, code fences, and links.
3. [Oracle Java 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): confirms comment grouping, dangling groups, indentation normalization, selecting the comment closest to a declaration, and main description/tag behavior.
4. [Oracle Java 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): verifies rules **remain unchanged** on newer JDKs.
5. [Oracle Java 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): current details on Markdown, comment association, and block tags.
6. [Oracle Java 23 — `javadoc` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): `-d`, `-encoding`, `-docencoding`, `-Xdoclint` options.
7. [Oracle Java 27 — `javadoc` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): generating docs on newer releases without preview.
8. [Oracle Java 23 — `Elements` Javadoc](https://docs.oracle.com/en/java/javase/23/docs/api/java.compiler/javax/lang/model/util/Elements.html): `getDocComment`, `getDocCommentKind`, and `DocCommentKind.END_OF_LINE`.
9. [Oracle Java 27 — `Elements` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/util/Elements.html): contract for modern source-processing tools.
10. [CommonMark Specification](https://spec.commonmark.org/0.31.2/): handling paragraphs, blank lines, indentation, and code fences **after** Javadoc has determined comment content.

**Conclusion:** With Markdown Javadoc, **an empty `///` creates a blank line inside documentation**, while **a physical blank line without `///` breaks comment groups in Java source**. When groups split, only the documentation comment closest to the declaration is used, so authors can lose multiple description paragraphs while the program still compiles. Official rules from Java 23 remain true on JDK 27; **keep `///` in diffs and inspect actual HTML**, rather than relying only on `javac` or doclint warnings.

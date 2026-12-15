# Impact When Formatters Change the Closing Delimiter Position of a Java Text Block

## Objectives

A Java code formatter can automatically align indentation, shift entire code blocks, move content lines, or reposition the **closing triple double quotes** (`"""`) of a **text block**. Unlike indentation adjustments in many ordinary code constructs, these changes **can alter the compiled `String` value itself**, even when the visible words in the content still look the same.

This lesson explains **why the closing delimiter's position is part of the semantics**, when formatting changes only appearance versus when it alters white space or newline characters, and how to verify the result before accepting an automated reformat.

After studying this lesson, you will be able to:

- Explain the relationship between the **closing delimiter** `"""` and Java's **incidental indentation** removal mechanism.
- Predict the effect of shifting the closing delimiter **left, right, or onto the last content line**.
- Distinguish a formatter's effect when **shifting an entire text block together** versus **shifting only the closing delimiter or only content lines**.
- Detect discrepancies in leading spaces, trailing newlines, trailing spaces, and the byte/character sequences actually used by the application.
- Write a regression check for white-space-sensitive `String` values, combining `javac` warnings with actual-value verification.
- Choose safe formatting practices for JSON, SQL, HTML, templates, and snapshots without assuming "the formatter only changes cosmetic layout."

**Applicable versions:** Text blocks were standardized in **Java 15** via [JEP 378](https://openjdk.org/jeps/378). They were previewed during the Java 14 cycle, but all syntax and behavior here are **standard rules that still apply to Java 17+**, without using `--enable-preview`, obsolete preview syntax, or bytecode tricks.

## 1. Why Can the Value Change Just by Moving `"""`?

Consider:

~~~java
String text = """
    ALPHA
      BETA
    """;
~~~

This is **illustrative code**. The `"""` on the last line is not a decorative symbol outside processing; in a text block, **the closing delimiter's position** can affect how much leading white space the compiler treats as **incidental**.

After processing white space according to text block rules, the example above is equivalent to:

~~~java
String text = "ALPHA\n  BETA\n";
~~~

Specifically:

- The first line has no spaces before `ALPHA`.
- The second line has **two essential spaces** before `BETA`.
- After `BETA` there is still a trailing newline `\n` because the closing delimiter sits on **its own line**.

If a formatter moves only the `"""` line to the left while leaving the two content lines stationary, the number of spaces stripped by the compiler changes. That is a **semantic change to the literal**, not merely a style change.

## 2. Text Block Content Processing Steps

A text block is written with an opening delimiter `"""`, a mandatory line terminator, content, and a closing delimiter `"""`:

~~~java
String html = """
    <p>Hello</p>
    """;
~~~

Key steps according to the Java specification:

1. **Normalize line terminators** in the content: source line endings such as CR and CRLF are normalized to LF (`\n`).
2. **Strip incidental white space**: compute incidental indentation, remove part of each line's leading white space, and strip incidental trailing white space at line ends.
3. **Interpret escape sequences**: such as `\s` to intentionally preserve a space, `\\` to produce a backslash, or trailing `\` at the end of a line to join lines.

This order matters: a formatter alters indentation **before the compiler computes incidental white space**, whereas escapes are interpreted after the white-space cleanup step.

### How the amount of stripped leading white space is determined

For non-empty content lines, Java inspects the count of white space characters preceding the first content character. If the closing delimiter sits on **its own line**, the closing line's indentation also contributes to determining the minimum margin. In practice, the common margin is taken from the **smallest indentation** among the participating lines; the compiler strips that same amount from the start of lines.

Simple mental model:

~~~text
content line 1: 8 spaces + ALPHA
content line 2: 10 spaces + BETA
closing line:  8 spaces + """
minimum = 8
result: ALPHA\n··BETA\n
~~~

In this diagram, `·` represents **one real space**, while `\n` represents a visible LF, not the letter `n`.

If a formatter changes the closing delimiter's position from **8 spaces** to **4 spaces** without **changing the content lines**, the minimum margin becomes `4`. The compiler strips only the first four spaces, so the string **retains four extra spaces on every line**.

**Important detail:** Moving the closing delimiter **to the right** does not always change the content. If it is already indented deeper than the content line with the smallest margin, that content line determines how much white space is stripped. In that case, shifting the closing delimiter further right can still produce the exact same `String`.

## 3. Formatting Scenarios That Commonly Cause Impact

### 3.1. Shifting both content and closing delimiter together

~~~java
// Original formatting.
String a = """
    ALPHA
      BETA
    """;

// Formatter shifts the entire block right by four spaces.
String b = """
        ALPHA
          BETA
        """;
~~~

These snippets are **illustrative code** inside a method or class.

Because **every content line and the closing-delimiter line shift by the same amount**, the common margin increases by that exact amount. The compiler still strips all incidental white space, so both `a` and `b` evaluate to:

~~~text
ALPHA\n··BETA\n
~~~

**Do not conclude from appearance alone** that every auto-indent is harmless. It is specifically the **uniform shifting of all participating parts** that preserves semantics in this case. If a formatter shifts only one part, the result can differ.

### 3.2. Shifting only the closing delimiter left: preserving extra spaces

~~~java
String closingLeft = """
        ALPHA
          BETA
    """;
~~~

The closing delimiter now has only **4 spaces** of indentation, while the content has **8** and **10** spaces. The compiler strips only four spaces, so the actual value is:

~~~text
····ALPHA\n······BETA\n
~~~

The content keeps **four spaces before `ALPHA`** and **six spaces before `BETA`**, instead of `0` and `2` as in the original case. If a snapshot, email template, or signed string depends on exact white space, this is a behavioral change.

### 3.3. Shifting only the closing delimiter right: value may remain unchanged

~~~java
String closingRight = """
        ALPHA
          BETA
            """;
~~~

The closing delimiter is indented deeper than the `ALPHA` line. The content line with the smallest margin still determines how many characters are stripped (8 spaces), so the actual result remains:

~~~text
ALPHA\n··BETA\n
~~~

**Consequence:** Changing the number of spaces before `"""` does not always guarantee the string value differs. The exact rule is to look at the **minimum margin of the entire text block**, not just count the closing delimiter's column.

In an example where the closing line is intentionally indented deeply, `javac -Xlint:text-blocks` may emit a warning like **"trailing white space will be removed"**. That warning is useful for reviewing formatting, but the warning itself does not mean the result differs from the previous version.

### 3.4. Shifting only the content lines right: preserving extra margin

~~~java
String contentMoved = """
            ALPHA
              BETA
        """;
~~~

The closing line stays at 8 spaces, while the content has 12 and 14 spaces respectively. The result mirrors shifting the closing delimiter left by four characters: the content keeps four extra spaces before each line compared to the original.

If the content is a Markdown snippet inside a string, those spaces can turn a paragraph into a code block; if it is YAML, changing indentation can alter structure; if it is plain JSON, parsers usually ignore white space outside strings, yet the **raw payload still differs**. Evaluate the exact format and contract rather than applying one conclusion to every data type.

### 3.5. Moving the closing delimiter onto the last content line: losing the trailing LF

~~~java
String closingOnOwnLine = """
    ALPHA
      BETA
    """;

String closingInline = """
    ALPHA
      BETA""";
~~~

The two corresponding values:

~~~text
closingOnOwnLine = "ALPHA\n  BETA\n"
closingInline     = "ALPHA\n  BETA"
~~~

Moving `"""` from its own line to **immediately after `BETA`** removes the **LF character after `BETA`**, because content ends immediately before the first quote of the closing delimiter. This difference is **independent of indentation**.

When the closing delimiter sits at the end of the content line, the closing delimiter **is no longer a separate line** participating in indentation calculation. The compiler uses the content lines according to text block rules. Thus moving the closing delimiter between the two positions can change **both the trailing newline and the amount of leading white space** depending on the layout.

**Note:** Not every formatter automatically moves the closing delimiter onto the last content line. Do not assume your project's tool does so; inspect the actual diff produced by the tool.

## 4. Complete Runnable Example: Comparing Results Across Six Formatting Variations

Create **`TextBlockClosingFormatterDemo.java`**:

~~~java
public final class TextBlockClosingFormatterDemo {
    static String show(String value) {
        return "[" + value.replace(" ", "·")
                .replace("\n", "\\n") + "] len=" + value.length();
    }

    public static void main(String[] args) {
        String baseline = """
            ALPHA
              BETA
            """;

        String wholeBlockShifted = """
                ALPHA
                  BETA
                """;

        String closingLeft = """
            ALPHA
              BETA
        """;

        String closingRight = """
            ALPHA
              BETA
                """;

        String onlyContentShifted = """
                ALPHA
                  BETA
            """;

        String closingInline = """
            ALPHA
              BETA""";

        String continuation = """
            ALPHA
              BETA\
            """;

        System.out.println("baseline=" + show(baseline));
        System.out.println("wholeBlockShifted=" + show(wholeBlockShifted));
        System.out.println("closingLeft=" + show(closingLeft));
        System.out.println("closingRight=" + show(closingRight));
        System.out.println("onlyContentShifted=" + show(onlyContentShifted));
        System.out.println("closingInline=" + show(closingInline));
        System.out.println("continuation=" + show(continuation));
        System.out.println("jointShiftSame="
                + baseline.equals(wholeBlockShifted));
        System.out.println("closingRightSame="
                + baseline.equals(closingRight));
        System.out.println("closingLeftSame="
                + baseline.equals(closingLeft));
        System.out.println("inlineEqualsContinuation="
                + closingInline.equals(continuation));
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 TextBlockClosingFormatterDemo.java
java TextBlockClosingFormatterDemo
~~~

**Exact output verified by compilation and execution:**

~~~text
baseline=[ALPHA\n··BETA\n] len=13
wholeBlockShifted=[ALPHA\n··BETA\n] len=13
closingLeft=[····ALPHA\n······BETA\n] len=21
closingRight=[ALPHA\n··BETA\n] len=13
onlyContentShifted=[····ALPHA\n······BETA\n] len=21
closingInline=[ALPHA\n··BETA] len=12
continuation=[ALPHA\n··BETA] len=12
jointShiftSame=true
closingRightSame=true
closingLeftSame=false
inlineEqualsContinuation=true
~~~

**How to read the output:**

- `show` replaces each real space with `·` and each real LF with **two visible characters** `\` and `n`. It does not add a newline to the compared content. The `len` field is `String.length()` measured in UTF-16 code units.
- `baseline` has `ALPHA` (5 chars), LF (1), two spaces (2), `BETA` (4), final LF (1) → total **13**.
- `closingLeft` and `onlyContentShifted` keep **four extra spaces per line**, adding `8` characters → `21`.
- `closingRight` has the same content and length as baseline because the minimum indentation is still determined by the `ALPHA` line.
- `closingInline` has no trailing LF, so its length is **12**.
- `continuation` uses **`\` at the end of the `BETA` line** to suppress the LF after that line, giving the same value as `closingInline` in this example even though the closing delimiter remains on its own line.
- The `equals` checks confirm **actual values**, not just character counts (two strings of the same length can still have different contents).

**Note on compiler lint:** If you compile the example with:

~~~bash
javac --release 17 -encoding UTF-8 -Xlint:text-blocks TextBlockClosingFormatterDemo.java
~~~

the compiler may warn about trailing white space being removed in the `closingRight` case. The warning does not alter the program's stdout. It **does not** prove the formatter preserved the content, nor does it catch every meaningful change; you must combine it with actual `String` comparisons.

## 5. Safe Verification Practices When Automated Formatters Run

### 5.1. Compare before-and-after strings, not just source code

A formatting change is acceptable when **the compiled string value still satisfies the contract**, or when the difference is reviewed as an intentional content change.

With `baseline` from Section 4, you can write a check **requiring no external library**:

~~~java
// Illustrative code placed after baseline is declared in a method.
String expected = "ALPHA\n  BETA\n";
if (!expected.equals(baseline)) {
    throw new AssertionError("Text block value changed");
}
~~~

When applying to real applications:

1. Store `expected` using a clear **canonical string literal** (or an independent fixture) rather than deriving it from the text block being edited by the formatter.
2. Compile and run tests before formatting.
3. Run the exact formatter and configuration used by your IDE/CI.
4. Recompile and rerun tests; compare with `String.equals` or byte-array checks when the contract is byte-level.
5. If a test fails, inspect the closing delimiter's margin, content line margins, and trailing newline before accepting the PR.

**Do not call `trim()`, `strip()`, or `stripIndent()` on both sides just to make tests pass** when white space itself is what you need to protect. Those methods can erase the very differences you need to catch.

### 5.2. Visualizing invisible characters

When investigating a text block failure, log in a way that clearly shows:

- LF as `\n` (two visible characters).
- Space as `·`.
- Tab as `\t` (if the text contains tabs).
- `String.length()` or byte length when the protocol requires exactness.

More complete helper example—**illustrative code only**, not a standalone runnable snippet:

~~~java
static String visible(String s) {
    return s.replace(" ", "·")
            .replace("\t", "\\t")
            .replace("\n", "\\n");
}
~~~

For text containing Unicode characters outside the BMP, `String.length()` counts UTF-16 code units rather than Unicode code points. If the contract is **byte-level**, use a specific encoding such as UTF-8 when testing; **do not** assume character count and byte count are always equal.

### 5.3. Use lint, but do not treat lint as sufficient

`javac -Xlint:text-blocks` helps uncover suspicious white-space patterns, such as:

- **Inconsistent white space indentation**: lines mixing tabs and spaces can yield unintended indentation levels.
- **Trailing white space will be removed**: trailing white space characters on text block lines will be stripped.

However:

- A formatter can reposition the closing delimiter and alter the string **without triggering any warning**.
- A warning can appear on a layout even though the string value **matches** the previous version.
- Exact checks using `equals`, output tests, or byte comparisons are what verify the feature's output contract.

### 5.4. Inspect diffs and actual formatter settings

When reviewing a PR containing text blocks:

- Look simultaneously at the **opening delimiter, all content lines, and closing delimiter**, not just the `"""` line.
- Check whether the formatter **shifted the whole block uniformly** or shifted **only part of it**.
- Watch for changes moving `"""` from its own line onto the last line, or vice versa.
- Check whether the editor automatically converts tabs ↔ spaces, strips trailing white space, normalizes line endings, or runs "format on save."
- If the formatter supports **ignoring a region of code**, use the syntax/configuration documented by that tool. Do not assume every formatter understands the same directive such as `@formatter:off`.
- Keep tests for sensitive strings in CI so a formatter version upgrade cannot silently alter data.

**Acceptance criterion:** "Formatting only" is a statement about the **author's intent**, not proof of **unchanged semantics**. With text blocks, verify the compiled content.

## 6. Practical Impact Depending on Data Type

| Text block usage | Potential impact when margin/newline changes | Appropriate verification level |
|---|---|---|
| **Sample JSON** in tests | Parsers usually ignore white space outside strings, yet raw JSON and byte snapshots can differ | Test semantic parsing **and** exact text if comparing textually |
| **YAML** | Indentation can affect structural data relationships | Parse YAML and compare structure |
| **Markdown** | Leading spaces can turn a paragraph into a code block or change block formatting | Test rendering/snapshot per use case |
| **HTML template** | Margins/newlines can affect white space between elements and snapshots | Check rendering/DOM and raw output if required by contract |
| **Static SQL** | White space changes can affect certain token/string/comment boundaries or only formatting | Test queries and parameterize properly |
| **Notifications/emails** | Leading margins and trailing newlines change presentation | Compare actual sent text |
| **Snapshot/golden file** | Usually character-sensitive | Exact `String.equals` or byte comparison |
| **Signatures, checksums, protocols** | Changing a single byte can invalidate a signature/contract | Byte comparison with specified charset, end-to-end tests |

**Safety note:** Text blocks **do not automatically protect against SQL injection or JSON escaping**. White-space/formatter behavior is an orthogonal concern; user data in SQL must use prepared statements, and dynamic JSON should use a proper serializer library. Never work around template bugs by concatenating untrusted input directly.

## 7. Preserving Intentional White Space Instead of Relying on Accidental Spacing

If the application needs **a trailing space at the end of a line**, `\s` can represent intentional space even if editors strip trailing white space from source:

~~~java
String padded = """
    X\s
    """;
~~~

The value is `"X \n"`: the letter `X`, one space, and LF. By contrast, if you merely type an invisible space after `X` in a text block, the compiler can remove it while stripping incidental trailing white space.

If you need to **omit the final LF**, consider:

- Placing the closing delimiter **right after the final character** (like `closingInline`), while ensuring code formatting does not rearrange the layout in a way that breaks the contract.
- Using **line continuation** `\` after the last character while keeping the closing delimiter on its own line (like `continuation` in the example). This makes the intent to suppress LF at that point explicit.
- Using a named, tested `String` transformation if the contract requires more complex rules.

Do not apply `stripTrailing()` unconditionally when trailing spaces or tabs carry meaning: that method can remove more than just the final LF.

If a large text file must be preserved verbatim at the byte level, consider moving the data to a **resource file** loaded with an explicit charset and testing its content as an asset. This avoids depending on text block normalization steps, though resource files still need line-ending/formatter control and byte-level tests if required by the system.

## 8. Common Misconceptions and Mistakes

| Misconception | Why it is wrong | Right approach |
| --- | --- | --- |
| "The formatter only changes Java source white space, so the `String` does not change." | Text block white space is interpreted by the compiler into the literal value | Compare literal output before and after formatting |
| "Shifting the closing delimiter left is still just alignment." | The incidental indentation level can decrease, keeping extra spaces in the content | Check the minimum indentation and output |
| "Shifting the closing delimiter right definitely changes the String." | If a content line still defines the minimum margin, it may stay unchanged | Compute across the entire text block and test with `equals` |
| "Moving `"""` onto the end of the line just makes it compact." | It can drop the final LF and even alter indentation calculation | Check trailing LF and leading spaces |
| "You only need to check the first line's indent." | The closing delimiter and all non-blank lines can participate | Inspect all participating lines |
| "Increasing the indent of the whole block always changes the String." | If content and closing delimiter shift uniformly, incidental indent cancels out | Verify rather than inferring from the source diff |
| "Using `trim()` in tests is safe." | It hides the exact white-space differences you need to catch | Compare exact strings/bytes |
| "If `-Xlint:text-blocks` passes, semantics are guaranteed unchanged." | Lint is not designed to compare two versions of a literal | Combine lint with regression tests |
| "Editor line endings are always preserved as in source." | Text blocks normalize line terminators in content to LF | Define output contracts and test byte-level where needed |
| "Record/JSON/SQL parsers ignore white space anyway so it does not matter." | Each format has its own rules; raw payloads and snapshots still change | Test at the right semantic layer and byte layer when needed |
| "Trailing spaces at line ends are kept as typed in the editor." | Java removes incidental trailing white space | Use `\s` or an explicit construct |
| "Every formatter understands `@formatter:off`." | That may be a tool-specific directive | Check the documentation/config of your formatter |

## 9. Checklist for Reviewing a Format Change to a Text Block

1. **Identify what changed**: did the formatter move the opening delimiter, content lines, closing delimiter, or all three?
2. **Check the closing delimiter**: is it still on its own line? If moved onto the last line, did the final LF disappear?
3. **Recalculate incidental indent**: which non-blank line has the least white space; is the closing line on its own line and deciding the margin?
4. **Spot intentional white space**: relative indentation, `\s`, tabs, and line continuation.
5. **Inspect actual data**: render spaces as `·` and LFs as `\n`, and check length if needed.
6. **Run contract tests**: compare exact `String`/bytes, then parse/render according to the application format.
7. **Enable compiler lint if appropriate**: `javac -Xlint:text-blocks`; treat warnings as prompts to check, not guarantees.
8. **Decide on the PR**: if the string is unchanged, a style change can be accepted; if the string changed, treat it as a content/behavior change or fix the formatter/configuration.
9. **Maintain CI tests**: ensure new formatter/IDE versions do not introduce regressions in critical multiline text.

## 10. Self-Check Exercises

**Question 1.** Given:

~~~java
String a = """
        X
        Y
        """;
~~~

If a formatter **shifts all three relevant lines 4 spaces to the right**, does the result necessarily change?

**Answer:** No. When content lines and the closing delimiter shift by the same amount, the incidental indent increases by the same amount and is stripped by the compiler, so the value here **remains** `"X\nY\n"`.

**Question 2.** If only the closing delimiter in Question 1 is shifted 4 spaces to the left while the content stays fixed, how can the string change?

**Answer:** The compiler strips fewer spaces. With content lines indented by 8 spaces and the closing delimiter at 4, the result becomes `"    X\n    Y\n"`, keeping four extra spaces on each line.

**Question 3.** If only the closing delimiter is shifted right past the least-indented content, does the result always change?

**Answer:** No. The least-indented content line can still determine how much white space is stripped. In the lesson's example, `closingRight` and `baseline` produce identical results.

**Question 4.** If a formatter moves `"""` from its own line to immediately after `Y`, what must definitely be checked?

**Answer:** The **final LF of the string** and possible changes to incidental indentation calculation. In the basic example, `"X\nY\n"` becomes `"X\nY"`.

**Question 5.** Why is `assertEquals(actual.trim(), expected.trim())` unsuitable when protecting a template?

**Answer:** `trim()` strips leading/trailing white space, which can mask bugs where the formatter introduced or removed characters that needed to be preserved. Compare the **exact value** when the contract requires exactness.

**Question 6.** Does `javac -Xlint:text-blocks` prove that a formatter preserved the String?

**Answer:** No. It helps detect suspicious indentation or trailing white space, not compare before-and-after strings. You must have tests comparing actual values.

**Question 7.** Why can a JSON parser reading two payloads into identical objects still be insufficient to confirm a text block is unchanged?

**Answer:** JSON ignores insignificant white space outside strings, yet the raw payload has changed and may affect snapshots, signatures, or byte-level tests. Test against the actual application contract.

## Official Documentation

- [JEP 378 — Text Blocks](https://openjdk.org/jeps/378): standard feature since Java 15; details on incidental white space, closing delimiter placement, and escaping.
- [Java Language Specification SE 17 — §3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.6): opening/closing delimiter syntax, processing steps, and literal value.
- [Java Language Specification SE 17 — §3.10.7 Escape Sequences](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.7): `\s`, `\\`, and `\` line continuation.
- [Oracle Java 17 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): examples when the closing delimiter shifts left/right, final newlines, and formatting principles.
- [Oracle Java 17 — Text Blocks](https://docs.oracle.com/en/java/javase/17/language/text-blocks.html): standard syntax guide.
- [Java SE 17 — `String.equals`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#equals(java.lang.Object)): exact string value comparison.
- [Java SE 17 — `String.indent` and `stripIndent`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): modern indentation methods; use only when data processing intentionally calls for them.

**Key takeaway:** In a text block, **the closing `"""` delimiter is a component that affects content**. Formatters shifting the entire block uniformly can be safe; shifting only the closing delimiter, only the content, or moving the closing delimiter onto the last line can change **leading spaces** and **trailing LF**. Measure with `String.equals`/byte tests, inspect diffs, and accept formatting only when protected semantics remain intact.
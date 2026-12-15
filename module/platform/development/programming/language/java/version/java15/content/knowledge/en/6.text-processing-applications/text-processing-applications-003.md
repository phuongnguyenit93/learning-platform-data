# Multi-line Regex and the Escape Layers to Handle in Java 15+

## 1. Three Layers to Understand Before Writing Regex with Text Blocks

When processing logs, error messages, or multi-line text, Java 15+ lets you place regular expressions (**regex**) inside **text blocks** `""" ... """`. This syntax makes long patterns easier to read, but it is very easy to confuse the interpretation layers:

1. **Java source layer:** The compiler reads the text block, strips common indentation, normalizes newlines, and processes Java escapes such as `\\`, `\n`, `\t`, and `\s`. The result is a `String`.
2. **Regex syntax layer:** `java.util.regex.Pattern` reads that `String` and interprets constructs such as `\d` (digit), `\s` (whitespace), `\b` (word boundary), `^` and `$` (anchors), `.`, or `\R` (linebreak).
3. **Replacement string layer (if applicable):** `Matcher.replaceAll` / `String.replaceAll` also interprets `$1`, `$2`, or `\` in the *replacement* argument. This is its own syntax, distinct from the regex *pattern*.

In addition, **the input text** is the actual data to match, which may contain LF (`\n`), CRLF (`\r\n`), or Unicode characters. Characters in the data **do not automatically** pass through Java source-code escaping again.

Text blocks and regex solve **two independent problems**: a text block only helps **write a `String` value in source code**; flags such as `Pattern.MULTILINE`, `Pattern.DOTALL`, and `Pattern.COMMENTS` decide how regex interprets that content.

All APIs and syntax in this lesson are supported in modern Java. Text blocks have been a standard feature since **Java 15**, requiring no `--enable-preview`. The standalone examples use Java 17+ for easy compilation and execution.

## 2. How Do `MULTILINE`, `DOTALL`, and `COMMENTS` Differ?

### 2.1. `MULTILINE`: Changes the Scope of `^` and `$`

By default, `^` and `$` primarily anchor to the start/end of **the entire input** (with special rules for a final line terminator). When `Pattern.MULTILINE` or `(?m)` is enabled, they can match at the **start/end of each line**:

```java
import java.util.regex.Pattern;

String input = "OK\nERROR 503\nOK\n";

boolean withoutMultiline = Pattern.compile("^ERROR.*$")
        .matcher(input).find();
boolean withMultiline = Pattern.compile("(?m)^ERROR.*$")
        .matcher(input).find();

System.out.println(withoutMultiline); // false
System.out.println(withMultiline);    // true
```

`(?m)` does not make `.` match newline characters, nor does it **split the string into separate elements**; `Matcher.find()` scans the same input and locates positions that match the pattern.

- `^` with `MULTILINE`: the beginning of the entire input or the start of a line after a line terminator.
- `$` with `MULTILINE`: the end of a line, just before a line terminator, or the end of the entire input.
- `\A` always means **the beginning of the entire input** and `\z` always means **the absolute end** of the input, regardless of `MULTILINE`. They must be written as `\\A` and `\\z` in Java source.
- `Matcher.find()` searches for **a matching subsequence** at any valid position; `Matcher.matches()` requires **the entire input region** to match the pattern. Enabling `MULTILINE` does not turn `matches()` into a check for "at least one matching line."

For multi-line logs, a common combination is `(?m)^...$` together with `matcher.find()` to extract each matching line.

### 2.2. `DOTALL`: Allows `.` to Match Newlines

By default, `.` does not match line terminators. Enable `Pattern.DOTALL` or `(?s)` if you want it to match newline characters as well:

```java
import java.util.regex.Pattern;

String text = "BEGIN\nEND";
System.out.println(
        Pattern.compile("^BEGIN.*END$").matcher(text).matches()
); // false

System.out.println(
        Pattern.compile("(?s)^BEGIN.*END$").matcher(text).matches()
); // true
```

**Do not confuse them:** `MULTILINE` changes `^` and `$`; `DOTALL` changes `.`. Both can be enabled together, but only when the problem requires it.

When using `(?s).*` on long text, `.*` is a **greedy** quantifier and can consume multiple blocks at once. `.*?` (non-greedy) can be useful for matching shorter blocks, though you still need clearly designed terminators and tests covering multiple blocks, empty strings, and very long inputs.

### 2.3. `COMMENTS`: Writing Long Regex Across Multiple Lines for Readability

Enable `Pattern.COMMENTS` or `(?x)` so that Java regex **ignores unescaped whitespace and comments from `#` to the end of the line in the regex expression**. This lets you lay out a long expression across multiple text block lines and annotate each part.

```java
import java.util.regex.Pattern;

String regex = """
        (?x)
        \\d{2}  # First two digits
        -       # Hyphen
        \\d{2}  # Last two digits
        """;

System.out.println(
        Pattern.compile(regex).matcher("12-34").matches()
); // true
```

The text block above contains multiple newlines and spaces in the **regex source value**, but `(?x)` instructs the regex engine to ignore them when parsing the pattern. If `COMMENTS` is **not** enabled, those newlines in the text block are real regex characters and typically change the matching condition.

Things to watch out for with `(?x)`:

- To match a **literal space**, use an explicit regex representation such as `\x20` (written `\\x20` in Java source) or an appropriate character class, rather than relying on a visible space in the pattern.
- To match a literal `#`, escape it appropriately (e.g., `\\#` in Java source) or use `Pattern.quote` for literal data.
- Whitespace and comments in the **pattern** are ignored under `COMMENTS` rules; spaces in the **input text** are not automatically stripped.
- Java's `Pattern.COMMENTS` can also be passed via the flags parameter of `Pattern.compile(regex, flags)`. There is no need to add both `(?x)` and the flag unless you have a clear reason.

Inline flags can be combined: `(?mx)` means **MULTILINE + COMMENTS**. `(?ms)` means **MULTILINE + DOTALL**; do not enable `s` merely because the data spans multiple lines.

## 3. Complete Example: Parsing Multi-Line Logs with a Text Block

Problem: find log lines starting with `[ERROR]` or `[WARN]`, followed by a three-digit code and a message. Skip `INFO` lines, and cleanly capture **level**, **code**, and **message**. A text block lays out the pattern line by line, `(?m)` enables line anchors, and `(?x)` allows splitting and commenting the pattern.

Save the file as **`RegexMultilineTextBlockDemo.java`**:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class RegexMultilineTextBlockDemo {
    public static void main(String[] args) {
        String regex = """
                (?mx)
                ^\\h*\\[(?<level>ERROR|WARN)\\]\\h+  # Event level
                (?<code>\\d{3}):\\h*                   # Three-digit code
                (?<message>[^\\r\\n]+)$                # Content to end of line
                """;

        String log = """
                INFO 200: Started
                [ERROR] 503: Database unavailable
                [WARN] 429: Retry later
                """;

        Matcher matcher = Pattern.compile(regex).matcher(log);
        while (matcher.find()) {
            System.out.println(
                    matcher.group("level") + "|" +
                    matcher.group("code") + "|" +
                    matcher.group("message")
            );
        }

        System.out.println("default=" +
                Pattern.compile("^ERROR.*$")
                        .matcher("OK\nERROR 1\nOK").find());
        System.out.println("multi=" +
                Pattern.compile("(?m)^ERROR.*$")
                        .matcher("OK\nERROR 1\nOK").find());
        System.out.println("dotall0=" +
                Pattern.compile("^start.*end$")
                        .matcher("start\nend").matches());
        System.out.println("dotall1=" +
                Pattern.compile("(?s)^start.*end$")
                        .matcher("start\nend").matches());

        // Java \s is a single space; regex \\s is the whitespace class.
        String wrong = """
                A\s+B""";
        String right = """
                A\\s+B""";

        System.out.println("wrong=" +
                Pattern.compile(wrong).matcher("A\tB").matches());
        System.out.println("right=" +
                Pattern.compile(right).matcher("A\tB").matches());

        System.out.println("linebreak=" +
                Pattern.compile("A\\RB\\RC")
                        .matcher("A\r\nB\nC").matches());

        System.out.println("wholeAnchor=" +
                Pattern.compile("\\AERROR")
                        .matcher("ok\nERROR").find());

        String replacement = "$1\\backup";
        System.out.println("literalReplacement=" +
                Pattern.compile("(?m)^PATH=.*$")
                        .matcher("PATH=old\n")
                        .replaceAll(Matcher.quoteReplacement(replacement))
                        .equals("$1\\backup\n"));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 RegexMultilineTextBlockDemo.java
java RegexMultilineTextBlockDemo
```

Output:

```text
ERROR|503|Database unavailable
WARN|429|Retry later
default=false
multi=true
dotall0=false
dotall1=true
wrong=false
right=true
linebreak=true
wholeAnchor=false
literalReplacement=true
```

Why does the main pattern work?

1. `(?mx)` enables both line-by-line anchors and regex whitespace/comment-ignoring mode.
2. `^\\h*` in **Java source code** produces regex `^\h*`: start of a line, allowing zero or more **horizontal** whitespace characters such as space/tab.
3. `\\[` and `\\]` produce regex `\[` and `\]` to match **literal square brackets**. Without escaping, `[ ... ]` in regex means a character class.
4. `(?<level>ERROR|WARN)` is a **named** capturing group; `matcher.group("level")` extracts the value from the matched line.
5. `\\h+` produces regex `\h+` to match at least one horizontal whitespace character; `(?<code>\\d{3})` captures three ASCII or Unicode digits depending on active regex flags.
6. `(?<message>[^\\r\\n]+)$` captures one or more characters **other than CR/LF** up to the end of the line. `$` marks the end of the line thanks to `(?m)`. This pattern does not strip trailing spaces from the message; if stripping is desired, define that explicitly in business rules.
7. `matcher.find()` sequentially finds matching lines across all of `log`; the loop stops when no further match is found.

This is a demonstration of processing **log text**, not a complete parser for every log format. If real messages span multiple lines, the pattern must be explicitly designed to identify record boundaries; merely adding `(?s)` to the pattern above will not solve all cases properly.

## 4. Counting Escapes Properly: Java Source → Runtime String → Regex Engine

In **Java string literals** and **Java text blocks**, a `\` in the runtime value typically must be written `\\` in source. The regex engine then treats that `\` in the value as a regex command.

| Regex Purpose | Written in Java Source (Including Text Blocks) | `String` Received by `Pattern` | Meaning |
| --- | --- | --- | --- |
| One or more digits | `\\d+` | `\d+` | Digit class with `+`. |
| One or more whitespace chars | `\\s+` | `\s+` | Regex whitespace class. |
| Word boundary anchors | `\\bJava\\b` | `\bJava\b` | Word boundaries on both sides. |
| Any linebreak sequence supported by `\R` | `\\R` | `\R` | A linebreak sequence, including CRLF. |
| A literal dot character | `\\.` | `\.` | Literal period, not wildcard `.`. |
| A literal backslash in data | `\\\\` | `\\` | Regex escape for one literal `\`. |
| Absolute start of input | `\\A` | `\A` | Anchor at start of entire input. |
| Absolute end of input | `\\z` | `\z` | Anchor at end of entire input. |

**Two particularly memorable mistakes in Java 15+:**

- Writing `\s` with **a single backslash** in source is a **valid Java escape** representing **a single space U+0020**. `Pattern` receives a space, **not regex `\s`**. For regex whitespace, you must write `\\s`.
- Writing `\b` in source is a Java escape producing a **backspace** character, **not a regex word boundary**. For a word boundary, you must write `\\b`.

Other regex sequences like `\d` or `\R` typed with a single backslash in source usually trigger a compile error `illegal escape character` because they are not valid Java escapes. Therefore, **the consistent rule is: whenever you want the regex engine to see a `\`, write `\\` in Java source**.

### 4.1. Illustrating the `\s` Trap

This example is included in the program above:

```java
String wrong = """
        A\s+B""";   // Runtime String: "A +B"

String right = """
        A\\s+B""";  // Runtime String: "A\\s+B"

System.out.println(
        Pattern.compile(wrong).matcher("A\tB").matches()
); // false

System.out.println(
        Pattern.compile(right).matcher("A\tB").matches()
); // true
```

In `wrong`, the regex `+` repeats a **literal space**, which cannot match the tab in `"A\tB"`. In `right`, the actual regex is `A\s+B`, so the whitespace class matches the tab.

If `(?x)` is enabled, an unescaped space in the **pattern** may also be ignored, making the single-backslash `\s` bug even harder to notice. Compare actual values with `System.out.println`, `length()`, or character inspection whenever hidden characters are suspected.

### 4.2. The `\b` Trap and Word-Matching Expressions

```java
String good = """
        \\bJava\\b""";

String bad = """
        \bJava\b""";

System.out.println(
        Pattern.compile(good).matcher("Java 15").find()
); // true

System.out.println(
        Pattern.compile(bad).matcher("Java 15").find()
); // false
```

In `good`, the regex engine sees the word boundary `\b`. In `bad`, Java has already replaced `\b` with a backspace character before the regex is compiled. `\b` in Java source and `\b` in regex belong to **two different rule sets at two different stages**.

### 4.3. Literal Backslashes and Special Regex Characters

For example, data containing `C:\logs` has a literal backslash. A regex to match a backslash must use `\\` at the regex layer; hence Java source code needs `\\\\`:

```java
import java.util.regex.Pattern;

String actualText = "C:\\logs";
String regexForBackslash = """
        \\\\""";

System.out.println(
        Pattern.compile(regexForBackslash).matcher(actualText).find()
); // true
```

If the goal is simply to search for a **fixed piece of text**, you do not need to escape each metacharacter manually. Use `Pattern.quote`:

```java
String needle = "[ERROR] C:\\logs";
Pattern literalSearch = Pattern.compile(Pattern.quote(needle));

System.out.println(
        literalSearch.matcher("[ERROR] C:\\logs").find()
); // true
```

`Pattern.quote` takes an **already-constructed runtime value**, not Java source syntax. It quotes the entire string as a regex literal, which is helpful when users enter characters like `.`, `*`, `[`, or `\` that you want to match literally.

## 5. Newlines Appear in Two Different Places

### 5.1. Newlines in the **Pattern Text Block**

When you write:

```java
String patternText = """
        ^a
        b$""";
```

The regex value contains a **literal LF** between `^a` and `b$`. This pattern matches `"a\nb"`, not `"ab"`:

```java
System.out.println(
        Pattern.compile(patternText).matcher("a\nb").matches()
); // true
```

If your goal is only to format *the same regex* across multiple lines, use `(?x)` / `Pattern.COMMENTS`, or explicitly construct a string without LF between segments. `(?m)` **does not** automatically strip newlines inside the pattern text.

Note the closing delimiter of a text block:

```java
String trailingLf = """
        \\d+
        """;

String noTrailingLf = """
        \\d+""";

System.out.println(trailingLf.endsWith("\n"));   // true
System.out.println(noTrailingLf.endsWith("\n")); // false
```

A closing `"""` on its own line normally retains a **trailing LF** in the `String`; placing the closing delimiter right after the last character avoids creating a trailing LF. That LF can change the behavior of a simple regex not using `(?x)`. In `COMMENTS` mode, LF is handled according to pattern whitespace/comment rules.

### 5.2. Newlines in the **Data to Match**

Text blocks normalize line terminators **within source code itself** to LF; real-world data may contain CRLF, LF, CR, or other Unicode line terminators. If you want to match **a line terminator sequence** flexibly, Java regex provides `\R`:

```java
import java.util.regex.Pattern;

String mixed = "A\r\nB\nC";
boolean same = Pattern.compile("A\\RB\\RC")
        .matcher(mixed).matches();

System.out.println(same); // true
```

`\R` matches CRLF as **a single linebreak sequence** as well as several other line-ending types. In Java source, you must write `\\R`.

If a regex wants to capture **a single line's content** without consuming CR/LF, you can use `[^\\r\\n]+` in Java source. This explicitly excludes CR and LF; if input needs to support **all** Unicode line terminators, design and test an appropriate splitter rather than assuming `[^\r\n]` covers every case.

For strings read from files or sockets, **do not** arbitrarily replace CRLF with LF if a protocol format requires preserving exact original characters.

### 5.3. `\A` / `\z` When Checking the Entire Input

When you need to ensure a pattern matches **from start to end of the entire data**, use `Matcher.matches()` with an appropriate pattern, or anchor with `\A` and `\z`:

```java
String input = "OK\nERROR";
System.out.println(
        Pattern.compile("(?m)^ERROR").matcher(input).find()
); // true

System.out.println(
        Pattern.compile("\\AERROR").matcher(input).find()
); // false
```

`(?m)^ERROR` finds `ERROR` at the start of **the second line**; `\AERROR` requires `ERROR` at the start of **the entire input**. Note that `$` has rules matching **before a final line terminator**; when demanding the absolute end, `\z` is unambiguous.

## 6. Multi-line Replacement: Another Escape Layer for Replacement Strings

When using `replaceAll`, the Java regex engine interprets two arguments using **two different syntaxes**:

- The `regex` parameter: search rules like `^`, `\d`, `(?m)`, and capturing groups `(...)`.
- The `replacement` parameter: `$1` and `$2` reference capturing groups (or named-group syntax if needed), and `\` escapes characters at the **replacement** layer. It is not a second regex pattern.

For example, renaming a key on each line using a capturing group:

```java
import java.util.regex.Pattern;

String input = "user=Lan\nuser=Minh\n";
String updated = Pattern.compile("(?m)^user=(.+)$")
        .matcher(input)
        .replaceAll("name=$1");

System.out.print(updated);
```

Output:

```text
name=Lan
name=Minh
```

If you want the replacement to be **literal text** containing `$` and `\`, use `Matcher.quoteReplacement` to prevent those characters from being interpreted as group references or escapes:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

String replacement = "$1\\backup"; // Runtime: $1\backup
String result = Pattern.compile("(?m)^PATH=.*$")
        .matcher("PATH=old\n")
        .replaceAll(Matcher.quoteReplacement(replacement));

System.out.println(result.equals("$1\\backup\n")); // true
```

Without `quoteReplacement`, `$1` in the replacement could be interpreted as requesting the **first capturing group** (and throw an error if no such group exists); backslashes are also interpreted under replacement rules. **Do not manually escape with stacked `replace` calls** when `Matcher.quoteReplacement` already expresses the literal insertion intent cleanly.

Similarly, when turning a runtime string into a regex purely for **literal** matching, use `Pattern.quote`. These two methods serve **two different parameters and two different parsing layers**:

| Data to Keep Literal | Method to Use | Where Applied |
| --- | --- | --- |
| Fixed text with special characters, used as a search pattern | `Pattern.quote(text)` | Regex `pattern`. |
| Text containing `$` or `\`, used as a replacement string | `Matcher.quoteReplacement(text)` | Regex `replacement`. |

## 7. Writing and Testing Multi-Line Regex in Real Projects

1. **Identify the matching unit:** a single line, a multi-line block, or the whole input. For line-by-line matching, use `(?m)^...$` with `find()` or split lines intentionally; for blocks, define block boundaries first and then consider `DOTALL`.
2. **Write the regex value first:** on paper, decide what the regex engine must receive, such as `^\d{3}\s+\w+$`. Only then add Java escapes: `^\\d{3}\\s+\\w+$`.
3. **Choose source presentation:** short patterns can use `"..."`; multi-line patterns with comments can use a text block with `(?x)`. Never treat a text block as a raw string.
4. **Manage newlines:** distinguish newlines inside the source text block, newlines in the runtime regex, and actual newlines in the data. Pay special attention to trailing LF caused by the closing `"""` position.
5. **Use the right API:** call `Pattern.compile` once when reusing a pattern; obtain a `Matcher` for each match run. Use `find()` to locate matching regions and `matches()` to validate the entire region.
6. **Test at least the edge cases:** no matching lines, multiple matching lines, first/last lines, CRLF, tabs, extra whitespace, empty messages, `#`/`\` in data, and very long inputs.
7. **Guard against expensive regex:** ambiguous nested quantifiers like `(a+)+` or overly broad `.*` can cause costly backtracking on large or untrusted data. Restrict scopes, use clear character classes and boundaries, and benchmark if processing large logs.
8. **Separate data from dynamic regex:** if users enter keywords to match literally, pass them through `Pattern.quote` instead of concatenating into the regex; if they enter a literal replacement, pass it through `Matcher.quoteReplacement`.

Tests should compare the **actual output value** against an expected string, for example:

```java
String expected = """
        ERROR|503|Database unavailable
        WARN|429|Retry later
        """;

String actual = /* string accumulated from matcher.find() */ "";

System.out.println(expected.equals(actual)); // True only if results match
```

This is **code illustrating the comparison approach**: replace `actual` with the real output under test. In unit tests, JUnit's `assertEquals(expected, actual)` reports content diffs more clearly. Do not treat the empty placeholder `actual` string as a tested result.

## 8. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Regex source contains `\d`, `\R` and Java reports `illegal escape character` | Writing regex syntax directly as Java escapes. | Write `\\d`, `\\R` in source. |
| `\s` in a text block matches spaces only, not tabs | `\s` was turned into U+0020 by Java before creating the `Pattern`. | Write `\\s` so the regex receives `\s`. |
| `\bword\b` fails to match word boundaries | Java source `\b` is backspace. | Write `\\bword\\b`. |
| Using `(?m)` yet `.` still does not cross newlines | `MULTILINE` is not `DOTALL`. | Use `(?s)` if `.` **truly** needs to match newlines. |
| Splitting a pattern across text block lines suddenly stops matching | LFs in the text block become regex characters. | Use `(?x)` / `Pattern.COMMENTS` or explicitly construct a single-line pattern. |
| Placing the text block closing delimiter on its own line adds a trailing LF to the pattern | Closing delimiter placement determines trailing LF. | Place the closing delimiter on the last content line when no trailing LF is desired. |
| Pattern has `(?m)^...$` yet `matches()` returns `false` | `matches()` requires matching the whole input. | Use `find()` to search per line; `matches()` to validate the whole input. |
| Using `(?x)` fails to match spaces or literal `#` | `COMMENTS` ignores whitespace and treats `#` as a comment. | Escape/represent the character explicitly, or use `Pattern.quote`. |
| Matches LF logs but misses CRLF logs | Wrong assumption about line terminators in real data. | Use `\\R` for flexible linebreaks and test with CRLF. |
| `replaceAll` fails on group references or drops backslashes | `$` and `\` have special meaning in replacement strings. | Use `Matcher.quoteReplacement` for literal replacements. |

## 9. Self-Check Questions

**Question 1.** Can `(?m)^ERROR.*$` match the line `ERROR 42` inside a multi-line string, and why?

**Answer:** Yes, when using `find()`. `(?m)` lets `^` and `$` operate at the start/end of each line; it does not require matching the entire input.

**Question 2.** To make `.` match newlines, is enabling `MULTILINE` enough?

**Answer:** No. You need to consider `DOTALL` / `(?s)`. `MULTILINE` only changes the `^`/`$` anchors.

**Question 3.** In a Java 15 text block, do `A\s+B` and `A\\s+B` produce the same runtime value?

**Answer:** No. The first produces a regex equivalent to `A +B`, where `+` repeats an ordinary space; the second produces the regex `A\s+B` with the whitespace class.

**Question 4.** If regex source spans multiple lines and uses `(?x)`, is intended whitespace always preserved?

**Answer:** No. `COMMENTS` ignores unescaped whitespace in the pattern and uses `#` for comments. You must explicitly escape or represent characters you actually want to match.

**Question 5.** When a user enters literal `$1\backup` to replace an entire line's content with that string, should it be passed directly to `replaceAll`?

**Answer:** No. Use `Matcher.quoteReplacement(userText)` to preserve the `$` and backslash literally.

## Key Takeaways

- **Text blocks are syntax for writing a `String`, not regex raw strings.** Java escapes are still processed before `Pattern`.
- **`(?m)` enables line anchors; `(?s)` lets dot cross newlines; `(?x)` enables multi-line regex with ignored whitespace and comments.** These flags serve independent purposes.
- **Regex `\d`, `\s`, `\b`, `\R` must pass through Java's escape layer**: in source code, write `\\d`, `\\s`, `\\b`, `\\R`.
- **Newlines inside the pattern and newlines inside the data are two separate issues.** Check trailing LFs in text blocks, CRLF in data, and `find()` vs. `matches()`.
- For literal data, `Pattern.quote` protects the **pattern**; `Matcher.quoteReplacement` protects the **replacement**.
- Write simple examples, run them and verify actual output, and only then increase regex complexity.

### Current Official Documentation

- [Oracle Java — Text Blocks](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html): syntax, newlines, indentation, and escape handling for text blocks.
- [Java SE — Pattern](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html): `MULTILINE`, `DOTALL`, `COMMENTS`, character classes, `\R`, anchors, `Pattern.quote`.
- [Java SE — Matcher](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Matcher.html): `find`, `matches`, capturing groups, `replaceAll`, `quoteReplacement`.
- [Java Language Specification — `3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): how a text block value is formed from Java source code.

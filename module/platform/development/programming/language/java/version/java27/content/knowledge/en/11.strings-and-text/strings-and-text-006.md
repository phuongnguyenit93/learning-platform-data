# Regular Expressions with Pattern and Matcher in Java 27

When processing text, we often need to validate that an order code matches a format, find all numbers in a message, split comma-separated fields, mask sensitive data, or extract information from logs. A **regular expression** (*regex*) describes rules for recognizing character sequences. Java provides its official toolkit in the `java.util.regex` package, primarily consisting of **`Pattern`**, **`Matcher`**, and **`MatchResult`**.

In **Java 27**, these APIs remain the standard way to search, validate, split, and replace text using regex. This lesson covers everything from syntax to safe usage with Unicode, untrusted input, and real-world problems; it uses only current Java features without depending on deprecated APIs or preview features.

Official reference sources: [Java SE 27 – Pattern](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/Pattern.html), [Matcher](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/Matcher.html), [MatchResult](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/MatchResult.html), and [PatternSyntaxException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/PatternSyntaxException.html).

## 1. Three Components of Regex in Java

| Component | Role | Characteristics |
| --- | --- | --- |
| `Pattern` | A **compiled** regular expression | Immutable; can be reused and shared across threads |
| `Matcher` | Performs matching against a `CharSequence` | Stateful; **not safe** to share concurrently across threads |
| `MatchResult` | Provides information about a match | Queries matched text, groups, start/end positions; does not control search progression |

The basic flow is **compile regex into Pattern → create Matcher for text → invoke a match operation → read results**:

~~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class RegexFirstExample {
    public static void main(String[] args) {
        Pattern invoice = Pattern.compile("INV-\\d{4}");
        Matcher matcher = invoice.matcher("Order A: INV-0248; order B: INV-1052");

        while (matcher.find()) {
            System.out.println(matcher.group());
        }
        // INV-0248
        // INV-1052
    }
}
~~~~

In this example, `\\d` represents a digit (defaulting to `[0-9]` when Unicode character-class mode is not enabled) and `{4}` requires exactly four occurrences. `find()` locates each matching subsequence; `group()` retrieves the text of the most recent match.

You can visualize the relationship as:

~~~~text
Regex: "INV-\\d{4}"
        |
        v
Pattern.compile(...)   -> Immutable, reusable Pattern
        |
        +-- matcher(text A) -> Matcher A, independent state
        |
        +-- matcher(text B) -> Matcher B, independent state
~~~~

If the same rule is used repeatedly, compile it once (typically stored in a `private static final Pattern`) and create a new `Matcher` for each text. `Pattern.matches(regex, input)` is a convenience method for a single check, yet it **recompiles** the regex every time it is called.

## 2. Why Must You Write Two Backslashes?

A regex can contain `\d`, `\s`, `\w`, or `\b`. However, when written inside a **Java string**, the `\` character also introduces Java string escapes. Therefore, two layers must be distinguished:

| What the regex engine should receive | Java string code to write | Meaning |
| --- | --- | --- |
| `\d+` | `"\\d+"` | One or more digits |
| `\s+` | `"\\s+"` | One or more whitespace characters |
| `\.` | `"\\."` | A literal dot rather than any character |
| `\bword\b` | `"\\bword\\b"` | The word `word` at two word boundaries |
| `\\` | `"\\\\"` | A literal backslash in text |

Example:

~~~~java
Pattern dot = Pattern.compile("\\.");     // Match a literal dot
Pattern number = Pattern.compile("\\d+"); // Match a sequence of digits

System.out.println(dot.matcher("a.b").find());    // true
System.out.println(number.matcher("x123").find()); // true
~~~~

If you write `"."` as a regex, the dot is a special character matching any character (except certain line terminators in default mode). If you mistakenly write `"\\b"` as `"\b"`, Java produces a backspace character, giving the regex an entirely different meaning.

Java **text blocks** also process escapes; they do not turn text into raw regex. The rule of distinguishing escape layers still applies when placing regex inside a text block.

## 3. Essential Regex Syntax

### 3.1. Literal Characters, Character Classes, and Predefined Classes

| Regex | Meaning | Match example |
| --- | --- | --- |
| `cat` | Exact string `cat` | `cat` |
| `.` | Any single character, depending on mode for newlines | `A` |
| `[abc]` | One of the three characters `a`, `b`, `c` | `b` |
| `[A-Z]` | ASCII uppercase letter from A to Z | `Q` |
| `[^0-9]` | One character outside the ASCII digit range | `x` |
| `[a-zA-Z0-9_]` | ASCII letter, digit, or underscore | `_` |
| `\d` | Digit; ASCII by default, changeable via flag | `5` |
| `\D` | Character not in `\d` | `!` |
| `\s` | Whitespace according to regex mode | Space, tab |
| `\S` | Character not in `\s` | `X` |
| `\w` | "Word" character; defaults to `[a-zA-Z_0-9]` | `x` |
| `\W` | Character not in `\w` | `-` |
| `\p{L}` | Character in Unicode Letter category | `Đ` |
| `\p{M}` | Unicode combining mark | Separate tone mark |
| `\p{Nd}` | Unicode decimal digit | `7` |
| `\R` | Any Unicode linebreak sequence | `\r\n` |
| `\X` | One Unicode extended grapheme cluster | Accented character with combining marks |

For Vietnamese, `[a-zA-Z]` does not cover many accented letters. `\p{L}` has broader coverage, though Unicode strings with decomposed diacritics can also include `\p{M}`. Choose regexes based on **actual data rules**, rather than assuming every "letter" is ASCII.

Example matching a product code consisting solely of uppercase Latin letters and ASCII digits:

~~~~java
Pattern productCode = Pattern.compile("[A-Z]{2,5}-[0-9]{3,6}");

System.out.println(productCode.matcher("ABC-2501").matches());  // true
System.out.println(productCode.matcher("ABC_2501").matches());  // false
~~~~

Here `[0-9]` is intentional because the system only allows ASCII digits. If business rules accept digits from other scripts, check the definition of "digit" and normalization rules before using `\p{Nd}`.

### 3.2. Quantifiers

Quantifiers indicate how many times an element may appear:

| Syntax | Occurrences | Example |
| --- | --- | --- |
| `X?` | 0 or 1 | `colou?r` |
| `X*` | 0 or more | `ab*` |
| `X+` | 1 or more | `ab+` |
| `X{3}` | Exactly 3 | `[0-9]{3}` |
| `X{2,}` | 2 or more | `[A-Z]{2,}` |
| `X{2,5}` | From 2 to 5 | `[A-Z]{2,5}` |

Example allowing codes with 2–4 uppercase letters and exactly 3 digits:

~~~~java
Pattern code = Pattern.compile("[A-Z]{2,4}-\\d{3}");

System.out.println(code.matcher("AB-123").matches());   // true
System.out.println(code.matcher("ABCDE-123").matches()); // false
~~~~

Quantifiers default to **greedy** mode: trying to consume as much as possible and backtracking if needed. Java also supports **reluctant** (`*?`, `+?`, `??`) and **possessive** (`*+`, `++`, `?+`) quantifiers:

~~~~java
String input = "<b>one</b><i>two</i>";

System.out.println(
        Pattern.compile("<.*>").matcher(input).find()); // true

Matcher reluctant = Pattern.compile("<.*?>").matcher(input);
while (reluctant.find()) {
    System.out.println(reluctant.group());
}
// <b>, </b>, <i>, </i>
~~~~

`<.*>` matches a long span from the first opening bracket to the last usable closing bracket; `<.*?>` prefers the earliest ending point. This example only illustrates quantifier behavior: **do not use general regex to parse full HTML/XML**, as both formats require dedicated parsers.

Possessive quantifiers never release already-matched characters to try other branches:

~~~~java
System.out.println(Pattern.matches("a+a", "aaa"));  // true
System.out.println(Pattern.matches("a++a", "aaa")); // false
~~~~

With `a++a`, the `a++` part consumes all `a` characters and does not backtrack for the trailing `a`. Possessive quantifiers are useful for limiting backtracking when appropriate to the matching semantics.

### 3.3. Boundaries and Anchors

| Regex | Meaning |
| --- | --- |
| `^` | Start of input, or start of line when `MULTILINE` is enabled |
| `$` | End of input (with special rules for line terminators), or end of line when `MULTILINE` is enabled |
| `\A` | Absolute start of input |
| `\z` | Absolute end of input |
| `\Z` | End of input, optionally ignoring a final line terminator |
| `\b` | Word boundary per regex rules |
| `\B` | Non-word boundary |

To validate **the entire input**, `matcher.matches()` is usually more readable than wrapping with `^...$`, because `matches()` checks the entire matching region. When using anchors in regex, keep in mind that `MULTILINE` changes the meaning of `^` and `$`.

Word boundaries are useful for finding `cat` in `"a cat sleeps"` without matching `"catalog"`:

~~~~java
Pattern word = Pattern.compile("\\bcat\\b");
System.out.println(word.matcher("a cat sleeps").find()); // true
System.out.println(word.matcher("catalog").find());      // false
~~~~

Regex word boundaries are not natural word segmenters for every language. When Vietnamese or complex linguistic word segmentation is needed, define the linguistic processing requirements instead of assuming `\b` always matches linguistic word boundaries.

### 3.4. Alternation, Grouping, and Precedence

`|` expresses "or" between branches. Parentheses group an expression into a single unit:

~~~~java
Pattern imageName = Pattern.compile("photo\\.(?:jpg|jpeg|png)");

System.out.println(imageName.matcher("photo.jpeg").matches()); // true
System.out.println(imageName.matcher("photo.gif").matches());  // false
~~~~

`(?:...)` is a **non-capturing group**: used to group subexpressions without creating a group readable via `group(n)`. It is useful when you only need alternation precedence without extracting text.

Do not write `photo\\.jpg|png` if you intend `photo.jpg` or `photo.png`: alternation would otherwise match a bare `png` without the `photo.` prefix. Place branches inside parentheses at the right position.

## 4. `matches()`, `lookingAt()`, and `find()`

These three Matcher operations serve different needs:

| Method | How it checks | Use case |
| --- | --- | --- |
| `matches()` | The entire input region must match | Validating that a value conforms to a format |
| `lookingAt()` | Must match from the **start of the input region**, not necessarily to the end | Checking a prefix |
| `find()` | Searches for the next matching subsequence | Extracting one or more matches in text |

Example:

~~~~java
Pattern pattern = Pattern.compile("[A-Z]{2}-\\d{3}");

System.out.println(pattern.matcher("AB-123").matches());       // true
System.out.println(pattern.matcher("AB-123 extra").matches()); // false

System.out.println(pattern.matcher("AB-123 extra").lookingAt()); // true
System.out.println(pattern.matcher("prefix AB-123").lookingAt()); // false

System.out.println(pattern.matcher("prefix AB-123").find()); // true
~~~~

After a **successful** match, `group()` retrieves the matched text, and `start()` and `end()` return positions:

~~~~java
String text = "Ticket AB-123, ticket CD-456";
Matcher matcher = pattern.matcher(text);

while (matcher.find()) {
    System.out.printf("%s at [%d, %d)%n",
            matcher.group(), matcher.start(), matcher.end());
}
// AB-123 at [7, 13)
// CD-456 at [22, 28)
~~~~

`start()` is inclusive and `end()` is exclusive: the corresponding substring is `text.substring(start, end)`. These are **UTF-16 indexes** into the `CharSequence`, not UTF-8 byte counts and not Unicode grapheme / "visible character" counts.

**State warning:** calling `group()`, `start()`, or `end()` before a successful match throws `IllegalStateException`. A failed match attempt also leaves no current match to inspect:

~~~~java
Matcher matcher = Pattern.compile("\\d+").matcher("no digits");
if (matcher.find()) {
    System.out.println(matcher.group());
} else {
    System.out.println("No digits found");
}
~~~~

If you need to search from the start again or change input, use `matcher.reset()` or `matcher.reset(newInput)`. Do not reuse the same Matcher across independent calls without controlling its current state.

### 4.1. Restricting Searches to a Subregion with `region`

`Matcher.region(start, end)` restricts matching to a slice of the input:

~~~~java
String source = "abc123xyz456";
Matcher matcher = Pattern.compile("\\d+").matcher(source);

matcher.region(6, source.length());
System.out.println(matcher.find());  // true
System.out.println(matcher.group()); // 456
System.out.println(matcher.start()); // 9: position in original input
~~~~

The region `[start, end)` has an exclusive end index. By default, a region has **anchoring bounds**, meaning anchors like `^` and `$` treat the region boundaries as input boundaries. By default, a region has **opaque bounds**, so lookarounds cannot inspect past region limits. For advanced control, see Matcher's `useAnchoringBounds(boolean)` and `useTransparentBounds(boolean)`.

## 5. Capturing Groups, Named Groups, and Lookaround

### 5.1. Indexed Capturing Groups

Parentheses `(...)` create a **capturing group** by default. Groups are numbered starting at 1 in order of opening parentheses, while `group(0)` is the entire match:

~~~~java
Pattern id = Pattern.compile("([A-Z]{2})-(\\d{4})");
Matcher matcher = id.matcher("Code: AB-2048");

if (matcher.find()) {
    System.out.println(matcher.group(0)); // AB-2048
    System.out.println(matcher.group(1)); // AB
    System.out.println(matcher.group(2)); // 2048
    System.out.println(matcher.groupCount()); // 2
}
~~~~

`groupCount()` does not count group 0. For an optional group that did not participate in a successful match, `group(n)` returns `null`, and `start(n)`/`end(n)` return `-1`. This differs from a group that participated and matched the **empty string**, in which case `group(n)` returns `""`.

### 5.2. Named Capturing Groups

The syntax `(?<name>...)` names a group so you do not have to rely on positional numbering:

~~~~java
Pattern order = Pattern.compile(
        "(?<prefix>[A-Z]{3})-(?<year>\\d{4})-(?<seq>\\d{3})");
Matcher matcher = order.matcher("ORD-2026-042");

if (matcher.matches()) {
    System.out.println(matcher.group("prefix")); // ORD
    System.out.println(matcher.group("year"));   // 2026
    System.out.println(matcher.group("seq"));    // 042
}
~~~~

Group names are case-sensitive; each name must be unique and follow Java's prescribed syntax. `group("name")` clarifies data meaning better than `group(2)` in long regexes. Java 27 also provides `namedGroups()` to retrieve the map of group names to group numbers.

Backreferences `\1` or `\k<name>` require a subsequence matching the exact content captured earlier by that group:

~~~~java
Pattern repeatedWord = Pattern.compile(
        "(?<word>[A-Za-z]+)\\s+\\k<word>");

System.out.println(repeatedWord.matcher("hello hello").matches()); // true
System.out.println(repeatedWord.matcher("hello world").matches()); // false
~~~~

This example matches words case-sensitively; if case should be ignored, configure that intentionally in the regex.

### 5.3. Lookahead and Lookbehind

**Lookaround** checks surrounding context without consuming characters as part of the match result:

| Syntax | Meaning |
| --- | --- |
| `(?=X)` | Positive lookahead: what follows must match `X` |
| `(?!X)` | Negative lookahead: what follows must not match `X` |
| `(?<=X)` | Positive lookbehind: what precedes must match `X` |
| `(?<!X)` | Negative lookbehind: what precedes must not match `X` |

For example, capturing digits following `#` without including `#` itself:

~~~~java
Pattern ticketNumber = Pattern.compile("(?<=#)\\d+");
Matcher matcher = ticketNumber.matcher("Ticket #125, ticket #207");

while (matcher.find()) {
    System.out.println(matcher.group());
}
// 125
// 207
~~~~

Regexes with long lookarounds and nested quantifiers can become hard to maintain and unpredictable in performance. If the task requires parsing a language or complex structure, consider a parser or clearer string operations.

## 6. Flags Adjusting Regex Interpretation

Flags can be passed to `Pattern.compile(regex, flags)` using bitwise `|`:

| Flag | Effect |
| --- | --- |
| `CASE_INSENSITIVE` | Ignores case when matching |
| `UNICODE_CASE` | Applies Unicode case-folding rules when combined with case-insensitive matching |
| `MULTILINE` | `^` and `$` can match at the start/end of each line |
| `DOTALL` | `.` can also match line terminators |
| `UNICODE_CHARACTER_CLASS` | Uses Unicode versions of predefined and POSIX character classes; also enables Unicode case |
| `COMMENTS` | Permits whitespace and comments inside regex per flag rules |
| `LITERAL` | Treats the entire supplied pattern as literal characters rather than regex syntax |
| `UNIX_LINES` | Recognizes only Unix line terminators in relevant operations |

Example finding a field across multiple lines, case-insensitively:

~~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

String text = """
        Code: AB-2048
        Note: received
        CODE: CD-1033
        """;

Pattern codeLine = Pattern.compile(
        "^code:\\h*(?<code>[A-Z]{2}-\\d{4})$",
        Pattern.MULTILINE | Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);

Matcher matcher = codeLine.matcher(text);
while (matcher.find()) {
    System.out.println(matcher.group("code"));
}
// AB-2048
// CD-1033
~~~~

Here `MULTILINE` makes anchors operate per line, and `\\h*` matches only **horizontal whitespace** after the colon, avoiding accidentally consuming newline characters as `\\s*` might.

Java also supports inline flags such as `(?i)`, `(?m)`, `(?s)`, or scoped flags like `(?i:...)`. Choose one consistent configuration style so readers can easily spot which rules are active.

### 6.1. Regex and Unicode in Vietnamese Text

By default, `\\d`, `\\w`, and `\\s` do not cover the full corresponding Unicode character classes. When Unicode behavior is truly needed, enable:

~~~~java
Pattern unicodeWords = Pattern.compile(
        "\\w+", Pattern.UNICODE_CHARACTER_CLASS);

System.out.println(unicodeWords.matcher("Tiếng Việt").find()); // true
~~~~

However, "Unicode character" does not equal "valid person name," "Vietnamese word," or "any letter accepted by business rules." Business rules may need to distinguish combining marks, control characters, digits from other scripts, or visually similar characters.

If you must match text across equivalent Unicode forms (for instance, accented characters represented as a single code point or a combining sequence), normalize with `java.text.Normalizer` into the form specified by your contract before applying regex. Do not automatically strip diacritics or normalize sensitive data if input rules prohibit it.

**Do not use `CANON_EQ` by habit** for all Unicode strings: Java 27 API documentation warns that this mode can consume large amounts of memory on input with many combining marks. In many common tasks, intentional normalization and length checks are more controllable.

### 6.2. Match Indexes and Multi-Unit UTF-16 Unicode Characters

`Matcher.start()` and `end()` use offsets into `CharSequence`. On a Java `String`, offsets are **UTF-16 code unit** positions, so a supplementary character outside the Basic Multilingual Plane can occupy two units. For example, an emoji can make display positions differ from code point counts or grapheme cluster counts.

When measuring text length from a reader's perspective, distinguish code units, code points, and grapheme clusters. Java provides `String.codePoints()` and the `\\X` regex for certain cluster-level tasks; do not treat `end() - start()` as the number of "visible characters" across all text.

## 7. Replacing with `replaceAll`, `replaceFirst`, and `quoteReplacement`

### 7.1. Static Replacement

`Matcher.replaceAll(replacement)` returns a new String with all matches replaced; `replaceFirst` replaces only the first match:

~~~~java
Pattern digits = Pattern.compile("\\d+");

System.out.println(digits.matcher("A12 B345").replaceAll("#"));
// A# B#

System.out.println(digits.matcher("A12 B345").replaceFirst("#"));
// A# B345
~~~~

Replacement strings have their own syntax: `$1`, `$2` reference numbered groups; `${name}` references named groups.

~~~~java
Pattern name = Pattern.compile("(?<first>[A-Za-z]+)\\s+(?<last>[A-Za-z]+)");
String result = name.matcher("An Nguyen").replaceAll("${last}, ${first}");
System.out.println(result); // Nguyen, An
~~~~

**Attention:** in a replacement string, `$` and `\` have special meaning. If the replacement comes from user input or must be inserted **literally**, use `Matcher.quoteReplacement`:

~~~~java
String userReplacement = "$5\\docs";
String safeReplacement = Matcher.quoteReplacement(userReplacement);

String result = Pattern.compile("PLACEHOLDER")
        .matcher("Value: PLACEHOLDER")
        .replaceAll(safeReplacement);

System.out.println(result); // Value: $5\docs
~~~~

Do not confuse `Pattern.quote` with `Matcher.quoteReplacement`: one escapes the **search expression**, while the other escapes the **replacement content**.

### 7.2. Computed Replacement per Match

Java 27 supports the `replaceAll(Function<MatchResult, String>)` overload. On each match, the lambda is invoked with that match's result:

~~~~java
Pattern number = Pattern.compile("\\d+");

String changed = number.matcher("A12 B345")
        .replaceAll(result -> "[" + result.group() + "]");

System.out.println(changed); // A[12] B[345]
~~~~

The String returned by the lambda **is still interpreted according to replacement syntax**, so if the lambda produces a string containing literal `$` or `\`, wrap it with `Matcher.quoteReplacement(...)`. Do not mutate the Matcher's state from inside the lambda; the API documentation warns against modifying the Matcher during replacement.

When building output step by step, Java also supports `appendReplacement(StringBuilder, ...)` and `appendTail(StringBuilder)`:

~~~~java
Matcher matcher = Pattern.compile("\\d+").matcher("A12 B345");
StringBuilder builder = new StringBuilder();

while (matcher.find()) {
    matcher.appendReplacement(builder, "[" + matcher.group() + "]");
}
matcher.appendTail(builder);

System.out.println(builder); // A[12] B[345]
~~~~

There is no need to use the `StringBuffer` version when building strings on a single thread; the `StringBuilder` overload is the current API suited for this case.

### 7.3. Distinguishing `String.replace` and `String.replaceAll`

| API | Search argument interpreted as | When to use |
| --- | --- | --- |
| `String.replace(CharSequence, CharSequence)` | Literal string | Simply replacing a fixed text snippet |
| `String.replaceAll(String, String)` | Regex | Replacing substrings matching a pattern |
| `Pattern.matcher(input).replaceAll(...)` | Compiled Pattern | Reusing a pattern or accessing groups and match results |

Example replacing every **literal** dot in a filename:

~~~~java
String fileName = "report.v2.txt";
System.out.println(fileName.replace(".", "_"));      // report_v2_txt
System.out.println(fileName.replaceAll("\\.", "_")); // report_v2_txt
~~~~

When the target string is fixed and regex is unnecessary, `String.replace` expresses intent more clearly and avoids mistakes with special characters.

## 8. Splitting Strings with `Pattern.split` and `splitAsStream`

`Pattern.split(input)` splits input at matches of the regex. For splitting on commas and surrounding whitespace:

~~~~java
import java.util.Arrays;
import java.util.regex.Pattern;

Pattern comma = Pattern.compile("\\s*,\\s*");

System.out.println(Arrays.toString(comma.split("An, Binh, Lan")));
// [An, Binh, Lan]
~~~~

The `split(input, limit)` method controls the number of output elements:

| `limit` | Key behavior |
| --- | --- |
| Positive | Applies at most `limit - 1` splits; the last element holds the remaining data |
| 0 | Splits as many times as possible and **discards trailing empty strings** |
| Negative | Splits as many times as possible and **keeps trailing empty strings** |

~~~~java
Pattern comma = Pattern.compile(",");
String data = "A,B,";

System.out.println(Arrays.toString(comma.split(data)));
// [A, B]

System.out.println(Arrays.toString(comma.split(data, -1)));
// [A, B, ]

System.out.println(Arrays.toString(comma.split(data, 2)));
// [A, B,]
~~~~

`splitAsStream(input)` creates a `Stream<String>` from the split segments; trailing empty strings are discarded. This is a convenient API for further filtering or transforming data:

~~~~java
Pattern comma = Pattern.compile("\\s*,\\s*");
java.util.List<String> codes = comma
        .splitAsStream(" AB-123, CD-456, EF-789 ")
        .map(String::strip)
        .filter(s -> !s.isEmpty())
        .toList();
~~~~

For full CSV, where fields may be quoted and contain commas or newlines, a comma-splitting regex is **insufficient**. Use a CSV parser compliant with the input specification.

## 9. `Matcher.results()` and `Pattern` as a Predicate

### 9.1. Collecting Matches with a Stream

`Matcher.results()` returns a sequential `Stream<MatchResult>`, very convenient when extracting all matches:

~~~~java
import java.util.List;
import java.util.regex.MatchResult;
import java.util.regex.Pattern;

String text = "Order 103, order 204, order 305";

List<String> ids = Pattern.compile("\\d+")
        .matcher(text)
        .results()
        .map(MatchResult::group)
        .toList();

System.out.println(ids); // [103, 204, 305]
~~~~

Each `MatchResult` yielded by the stream holds the data for that match. Do not invoke other operations that mutate the Matcher while the stream is being consumed. If you need to reuse the Matcher after the stream finishes, call `reset()` first.

### 9.2. Predicate: Full String or Substring?

`Pattern.asMatchPredicate()` checks the **entire string** (equivalent to `matches()`), whereas `Pattern.asPredicate()` searches for **a matching subsequence** (equivalent to `find()`).

~~~~java
import java.util.List;
import java.util.regex.Pattern;

Pattern code = Pattern.compile("[A-Z]{2}-\\d{4}");
List<String> values = List.of("AB-2027", "prefix AB-2027", "BAD");

System.out.println(values.stream()
        .filter(code.asMatchPredicate())
        .toList());
// [AB-2027]

System.out.println(values.stream()
        .filter(code.asPredicate())
        .toList());
// [AB-2027, prefix AB-2027]
~~~~

Choose the right Predicate for your pipeline goal: **data validation** usually needs full-string matching; **detecting text containing a pattern** usually only needs a subsequence.

## 10. Dynamic Regex and Untrusted Data

### 10.1. Use `Pattern.quote` When Searching for Literal Input

Suppose a user wants to search for the string `a.b`. If concatenated directly into a regex, the dot matches any character and yields false positives:

~~~~java
String keyword = "a.b"; // User-supplied content

Pattern unsafe = Pattern.compile(keyword);
System.out.println(unsafe.matcher("aXb").find()); // true (unintended)

Pattern literal = Pattern.compile(Pattern.quote(keyword));
System.out.println(literal.matcher("aXb").find()); // false
System.out.println(literal.matcher("a.b").find()); // true
~~~~

`Pattern.quote(keyword)` turns the entire keyword into an expression matching literal characters, even if the string contains `.`, `*`, `[`, or backslashes. For this purpose, you can also use `Pattern.compile(keyword, Pattern.LITERAL)`.

Only allow users to enter **actual regexes** when the product explicitly offers regex search and has appropriate resource controls in place.

### 10.2. Avoiding Overly Expensive Regexes

Some regexes with nested alternations or repeated quantifiers can cause **massive backtracking** on near-matching strings. For example, a pattern like `(a+)+$` can take a long time on a long string of many `a` characters followed by a non-matching character.

In applications accepting untrusted input:

- Limit input size before running regex.
- Keep regexes simple, avoiding ambiguous nested quantifiers and overlapping alternatives.
- Anchor full-string checks with `matches()` when genuinely validating formats; avoid unnecessary `find()` scans over long text.
- When semantics permit, consider possessive quantifiers or atomic groups `(?>...)` to avoid unnecessary backtracking.
- Evaluate complexity against both valid inputs and near-matching strings that fail at the end.
- Use a parser or dedicated string processing if the task involves multi-level structure or complex semantics.

The `java.util.regex` API does not directly provide a **timeout parameter per match call**. Do not assume external task cancellation guarantees that a regex call immediately stops consuming resources. With untrusted data and arbitrary user-defined regexes, design resource limits at an appropriate architectural layer and test overload resilience.

### 10.3. Avoid Treating Regex as a Universal Validator for Every Data Type

A regex can check the **preliminary shape** of a date, email, or URL, yet does not necessarily validate meaning:

- `\\d{4}-\\d{2}-\\d{2}` accepts `2026-02-30`, even though that date does not exist.
- Emails have complex syntax rules and practical policies; a short regex cannot replace address verification or product email acceptance policies.
- URIs/URLs require parsing APIs and context-dependent scheme/host/path controls.
- Complex HTML, XML, JSON, and CSV require proper format parsers.

Use regex to **detect or extract suitable text structures**, then apply validation via data types or specialized libraries.

## 11. End-to-End Example: Parsing a Log Line

The following example extracts the date, log level, and message from a structured line:

~~~~text
2026-11-27 INFO Processing session started
2026-11-27 WARN Cache memory nearly full
2026-02-30 ERROR Date does not exist
~~~~

Requirements:

1. The line must match the **entire** pattern containing three groups: `date`, `level`, and `message`.
2. The date must be a real calendar date, not merely shaped like `YYYY-MM-DD`.
3. The log level must be `INFO`, `WARN`, or `ERROR`.
4. Do not construct an object when data is invalid.
5. Compile the regex once and create a Matcher per line.

Save the following program as `LogParserDemo.java`:

~~~~java
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

enum Level {
    INFO, WARN, ERROR
}

record LogEntry(LocalDate date, Level level, String message) {
}

public class LogParserDemo {
    private static final Pattern LOG_LINE = Pattern.compile(
            "^(?<date>\\d{4}-\\d{2}-\\d{2})\\h+"
            + "(?<level>INFO|WARN|ERROR)\\h+"
            + "(?<message>.+)$");

    static Optional<LogEntry> parse(String line) {
        Objects.requireNonNull(line, "line");
        Matcher matcher = LOG_LINE.matcher(line);
        if (!matcher.matches()) {
            return Optional.empty();
        }

        try {
            LocalDate date = LocalDate.parse(matcher.group("date"));
            Level level = Level.valueOf(matcher.group("level"));
            return Optional.of(new LogEntry(
                    date, level, matcher.group("message")));
        } catch (DateTimeParseException exception) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        List<String> lines = List.of(
                "2026-11-27 INFO Processing session started",
                "2026-11-27 WARN Cache memory nearly full",
                "2026-02-30 ERROR Date does not exist",
                "2026-11-27 DEBUG Unsupported log level");

        lines.stream()
                .map(LogParserDemo::parse)
                .flatMap(Optional::stream)
                .forEach(System.out::println);
    }
}
~~~~

**Why does the example separate regex and validation?** The regex verifies structure and excludes log levels outside `INFO|WARN|ERROR`. `LocalDate.parse` validates real calendar dates, so the line `2026-02-30` is rejected. Many data formats require multi-step validation like this; cramming all logic into a single regex usually makes the program hard to test.

If log data can contain very long lines, check a length limit before calling `matcher.matches()`. If messages need multi-line support, redefine the format and log-reading rules rather than blindly turning on `DOTALL`.

## 12. Common Errors and Fixes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Regex `"\\d+"` written as `"\d+"` in Java | Forgot the String literal escape layer | Write `"\\d+"` |
| `matches()` returns `false` even when a matching segment is visible | `matches()` checks the **entire input region** | Use `find()` to locate a substring, or fix the validation rule |
| `find()` misses expected cases | Regex too strict, wrong region, or altered Matcher state | Check pattern, flags, `region`, and `reset` |
| `group()` throws `IllegalStateException` | No successful match yet, or most recent attempt failed | Only read groups after `find`/`matches`/`lookingAt` returns true |
| `group(1)` has no data | Group is optional and did not participate in the match | Check for null and use named groups where helpful |
| `replaceAll` fails on `$` or `\` in input data | Replacement is parsed for group references | Use `Matcher.quoteReplacement` for literal replacements |
| Searching for keyword `a.b` also matches `aXb` | Keyword is interpreted as regex | Use `Pattern.quote(keyword)` or `Pattern.LITERAL` |
| `^`/`$` does not match per line | `MULTILINE` is not enabled | Enable the flag if needed; note `matches()` still requires the full region |
| `.` does not match newline characters | Default mode excludes line terminators | Use `DOTALL` when business rules require it |
| Vietnamese letters fail to match `[A-Za-z]` or default `\\w` | ASCII classes exclude many Unicode characters | Use `\\p{L}`/`\\p{M}` or `UNICODE_CHARACTER_CLASS` per requirements |
| `start/end` indexes differ from visible positions | Offsets are in UTF-16 code units | Distinguish code units, code points, and graphemes |
| `split` drops trailing empty elements | `limit = 0` discards trailing empty strings by default | Use `split(input, -1)` when trailing empties must be kept |
| Regex runs very slowly on long input | Excessive backtracking | Simplify pattern, limit input, test near-matching inputs |
| Sharing a Matcher across threads gives inconsistent results | Matcher is stateful and not thread-safe | Share `Pattern` and create a separate `Matcher` per execution |
| `Pattern.compile` throws `PatternSyntaxException` | Invalid regex syntax | Fix the expression; if users only enter literal keywords, use `Pattern.quote` |

## 13. API Selection Checklist

- [ ] The problem genuinely needs regex rather than literal string operations, a parser, or a dedicated data type.
- [ ] Clearly decided between **full-string match** (`matches`), **prefix** (`lookingAt`), or **subsequence search** (`find`).
- [ ] Both escape layers are written correctly: Java String and regex syntax.
- [ ] Appropriate character classes are chosen for ASCII/Unicode and actual data rules.
- [ ] Use `(?:...)` when only grouping subexpressions, and `(...)`/`(?<name>...)` when extracting text.
- [ ] Access `group`, `start`, and `end` only after a successful match.
- [ ] Reuse `Pattern` for repeated matches; create a separate `Matcher` per input or per thread.
- [ ] Distinguished `Pattern.quote` (literal regex) and `Matcher.quoteReplacement` (literal replacement).
- [ ] For `split`, decided whether trailing empty elements must be retained.
- [ ] For untrusted input, bounded input size and evaluated backtracking risk.
- [ ] For dates, URIs, emails, or complex structures, applied semantic validation beyond regex.
- [ ] Tested valid input, invalid input, empty strings, Unicode, and near-matching cases.

## Official References for Further Lookup

- [Pattern – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/Pattern.html): regex syntax summary, Unicode, flags, `compile`, `quote`, `split`, Predicate.
- [Matcher – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/Matcher.html): `find`, `matches`, `lookingAt`, groups, region, replacement, `results`.
- [MatchResult – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/MatchResult.html): match positions and data, indexed and named groups.
- [PatternSyntaxException – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/PatternSyntaxException.html): syntax error details and index in regular expressions.

Mastering `Pattern` and `Matcher` means knowing how to specify **the right rule**, choose **the right match operation**, read **the right groups/positions**, and apply regex **within the right scope**. When needed, combine it with parsers and data-type validation to build clear, efficient, and reliable text processing in Java 27.

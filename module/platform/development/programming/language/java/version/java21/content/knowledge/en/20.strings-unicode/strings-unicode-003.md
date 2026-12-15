# Pattern.splitWithDelimiters and Reusing Regular Expressions

Java 21 adds `Pattern.splitWithDelimiters`, allowing you to split a string by a regular expression while still preserving the segments that match the regular expression in the result. This feature is useful when you need to parse a string and retain separators for further processing, such as tokenizing an expression into values and operators, parsing logs, or dividing text into segments alternating with punctuation.

When a regular expression is used multiple times, it should be compiled into a `Pattern` once and reused. `Pattern` is immutable and safe to share across multiple threads; each split or operation requiring match state uses its own matcher. This organization avoids repeated compilation while keeping a clear boundary between regex configuration and the state of an individual processing run.

## 1. How do split() and splitWithDelimiters() differ?

`Pattern.split(input, limit)` splits a string at segments matching the regex and strips the delimiters from the result. `Pattern.splitWithDelimiters(input, limit)` also splits by regex, but includes each matched delimiter in the resulting array, interleaved between the text segments.

Example:

```java
import java.util.Arrays;
import java.util.regex.Pattern;

Pattern separator = Pattern.compile("[,;]");
String input = "red,green;blue";

System.out.println(Arrays.toString(separator.split(input, 0)));
// [red, green, blue]

System.out.println(Arrays.toString(
        separator.splitWithDelimiters(input, 0)));
// [red, ,, green, ;, blue]
```

The result of `splitWithDelimiters` has the following order:

1. The text segment before the first delimiter.
2. The first matched delimiter.
3. The text segment between the first and second delimiters.
4. The next matched delimiter.
5. Continuing to alternate until the final text segment.

The delimiter in the result is the entire substring matched by the pattern. If the regex contains capturing groups, the groups are not emitted as separate elements; only the entire match is preserved.

## 2. When should delimiters be kept?

Keeping delimiters is useful when the next step needs to know not only the tokens, but also the symbols connecting them.

For example, when splitting a simple expression string:

```java
Pattern operator = Pattern.compile("[+*/-]");
String expression = "12+7*3-2";

String[] parts = operator.splitWithDelimiters(expression, 0);
System.out.println(Arrays.toString(parts));
// [12, +, 7, *, 3, -, 2]
```

The result preserves both operands and operators. A subsequent parsing step can iterate over the array to classify tokens, build syntax nodes, or apply business rules.

`splitWithDelimiters` is not a complete parser. The example above only splits by operator characters and does not handle operator precedence, parentheses, negative numbers, string literals, or escapes. For languages with complex syntax, use an appropriate tokenizer/parser rather than expanding a single regex into a full parser.

## 3. How to use Pattern.splitWithDelimiters

The method has the signature:

```java
String[] splitWithDelimiters(CharSequence input, int limit)
```

- `input`: the character sequence to split; can be a `String` or another `CharSequence`.
- `limit`: limits how many times the pattern is applied and affects whether trailing empty strings are kept.
- Result: a `String` array containing the text segments and delimiters in order of appearance.

Example with a multi-character separator:

```java
Pattern arrow = Pattern.compile("->");
String input = "source->transform->destination";

String[] tokens = arrow.splitWithDelimiters(input, -1);
System.out.println(Arrays.toString(tokens));
// [source, ->, transform, ->, destination]
```

A `Pattern` can match a single-character delimiter or a multi-character sequence. Therefore, if you need to keep a multi-character delimiter intact, place the entire delimiter within a single pattern match.

## 4. Understanding the limit parameter precisely

`limit` controls how many times the pattern is applied. When delimiters are kept, the number of elements in the array can be larger than the number of text segments.

| `limit` value | Number of pattern applications | Trailing behavior |
|---|---|---|
| `limit > 0` | At most `limit - 1` times | The remainder after the last delimiter is kept in the last element |
| `limit == 0` | As many times as possible | Discards trailing empty strings at the end of the result |
| `limit < 0` | As many times as possible | Keeps trailing empty strings at the end of the result |

With a positive `limit`, the array has at most `2 * limit - 1` elements because each match can contribute one text segment and one delimiter, followed by the final text segment.

### Positive limit

```java
Pattern comma = Pattern.compile(",");
String input = "one,two,three,four";

System.out.println(Arrays.toString(
        comma.splitWithDelimiters(input, 2)));
// [one, ,, two,three,four]
```

With `limit = 2`, the pattern is applied at most once. The result consists of the segment before the delimiter, that delimiter, and the entire remainder. `limit = 1` does not apply the pattern at all, so the result contains only the original input string.

### Zero and negative limit

```java
Pattern comma = Pattern.compile(",");
String input = "one,two,";

System.out.println(Arrays.toString(
        comma.splitWithDelimiters(input, 0)));
// [one, ,, two, ,]

System.out.println(Arrays.toString(
        comma.splitWithDelimiters(input, -1)));
// [one, ,, two, ,, ]
```

With `limit = 0`, the trailing empty string is discarded, but the matched delimiter is still kept. With `limit = -1`, the empty text segment after the last delimiter is also preserved.

If you need to clearly distinguish an empty trailing field from the absence of a trailing field, use a negative `limit`. If you only care about non-empty content tokens, `limit = 0` is often more convenient.

## 5. Empty strings, consecutive delimiters, and zero-width matches

Boundary cases affect the result structure and should be tested when designing a regex.

### Consecutive delimiters

```java
Pattern comma = Pattern.compile(",");
String input = "a,,b";

System.out.println(Arrays.toString(
        comma.splitWithDelimiters(input, -1)));
// [a, ,, , ,, b]
```

Two consecutive delimiters produce an empty text segment in between. These empty elements are meaningful: they indicate that two separators appear side by side in the input.

### Delimiter at the start of the string

```java
Pattern comma = Pattern.compile(",");
String input = ",alpha,beta";

System.out.println(Arrays.toString(
        comma.splitWithDelimiters(input, -1)));
// [, ,, alpha, ,, beta]
```

A positive-width match right at the beginning of the string produces an empty text segment before the delimiter. This preserves the exact position of the delimiter in the original string.

### Zero-width matches

A pattern can match at a position without consuming any characters, such as a lookahead. A zero-width match at the start of the input does not create a leading empty text element before it. This rule prevents generating a spurious leading empty string simply because the pattern matched at position zero without consuming characters.

Example using lookahead to split before a digit:

```java
Pattern beforeDigit = Pattern.compile("(?=\\d)");
String input = "A1B2";

System.out.println(Arrays.toString(
        beforeDigit.splitWithDelimiters(input, -1)));
```

Because this is a zero-width delimiter, the delimiter elements are kept as empty strings. With zero-width patterns, inspect the output carefully and test empty inputs, leading matches, and trailing matches to avoid confusing token structures. In many problems, positive-width delimiters are easier to control.

If the pattern does not match the input, the result is a single-element array containing the entire input. For an empty input, the result also contains a single empty string, except when a zero-width pattern matches the empty string at the start according to the rule above.

## 6. Reusing Pattern instead of repeatedly compiling regexes

`Pattern.compile(regex)` creates an object representing the compiled regular expression. If the same regex is used for multiple inputs, create the pattern once and keep it for reuse.

Avoid:

```java
String[] splitLine(String line) {
    return Pattern.compile("[,;]")
            .splitWithDelimiters(line, 0);
}
```

Each call to `splitLine` recompiles the same regex.

Prefer:

```java
private static final Pattern FIELD_DELIMITER =
        Pattern.compile("[,;]");

String[] splitLine(String line) {
    return FIELD_DELIMITER.splitWithDelimiters(line, 0);
}
```

`Pattern` is immutable and thread-safe. You can share a single `static final` instance across multiple requests or threads without synchronizing calls to `splitWithDelimiters`.

Reusing `Pattern` is especially useful when the regex is complex, applied frequently, or located on a high-throughput processing path. It avoids repeated compilation cost and makes the regex an explicit part of the component's configuration.

## 7. Pattern is safe to share, Matcher is not

`Pattern` describes the compiled expression. `Matcher` holds the state of a specific match run, such as current position, matched groups, and the result of the latest search.

- A `Pattern` can be shared across multiple threads.
- A `Matcher` is not designed for concurrent use by multiple threads.
- Each call to `pattern.matcher(input)` creates a separate matcher for that input.
- The `split` and `splitWithDelimiters` methods perform splitting directly from the pattern and do not require the application to share a global matcher.

Example when a matcher is needed for repeated searches:

```java
private static final Pattern ID_PATTERN =
        Pattern.compile("ID-[A-Z]{2}-\\d{4}");

boolean containsId(String input) {
    return ID_PATTERN.matcher(input).find();
}
```

Each call to `containsId` creates a new `Matcher`. Do not store a matcher in a static field and reuse it across requests, because state from a previous search can affect subsequent searches and is not safe under concurrency.

## 8. Using String.splitWithDelimiters for a one-off split

Java 21 also provides `String.splitWithDelimiters(String regex, int limit)`. This is a convenient call when you do not need to keep a `Pattern` for reuse:

```java
String input = "north|south|west";

String[] parts = input.splitWithDelimiters("\\|", -1);
System.out.println(Arrays.toString(parts));
// [north, |, south, |, west]
```

When a regex is used repeatedly, `Pattern` remains preferable because it can be compiled once. `String.splitWithDelimiters` does not change the semantics of `limit`; it is a convenience method on `String` that uses regular expressions.

## 9. Literal delimiters and Pattern.quote

The argument to `Pattern.compile` is a regular expression, not a literal delimiter string. Characters such as `.`, `|`, `*`, `+`, `?`, `(`, `)`, and `[` have special meaning in regex.

If a delimiter is supplied by a user or configuration and must be treated as literal text, use `Pattern.quote`:

```java
String delimiter = "||";
Pattern literalDelimiter = Pattern.compile(Pattern.quote(delimiter));

String input = "left||middle||right";
String[] parts = literalDelimiter.splitWithDelimiters(input, -1);

System.out.println(Arrays.toString(parts));
// [left, ||, middle, ||, right]
```

Do not concatenate arbitrary delimiters directly into a regex. `Pattern.quote` prevents special characters from being interpreted as regex operators and makes handling configuration inputs safer.

## 10. Unicode and character classes in regular expressions

Java strings store data as UTF-16. A Unicode character outside the Basic Multilingual Plane can occupy two `char`s (a surrogate pair), while a display character can be formed from multiple code points, such as a base letter combined with a diacritic.

Regex operates according to `Pattern`'s Unicode rules, but shorthand character classes such as `\s`, `\w`, and `\d` must be understood according to the active flags. By default, predefined and POSIX classes have ASCII-compatible behavior; if Unicode classification is needed, you can enable `UNICODE_CHARACTER_CLASS` using the embedded flag `(?U)` or `Pattern.UNICODE_CHARACTER_CLASS`.

Example splitting on Unicode whitespace groups:

```java
Pattern whitespace = Pattern.compile("(?U)\\s+");
String input = "Java\u00A021\tUnicode";

String[] parts = whitespace.splitWithDelimiters(input, -1);
System.out.println(Arrays.toString(parts));
```

In this example, `\u00A0` is a non-breaking space and `\t` is a tab. The `(?U)` flag makes `\s` recognize the Unicode whitespace class, which is more suitable when processing text containing diverse whitespace characters.

Regex does not automatically normalize Unicode. Two visually identical strings can use different encodings, such as a precomposed character or a base letter plus a combining mark. If business logic requires matching or splitting by canonical Unicode form, consider normalizing with `java.text.Normalizer` before processing.

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(input, Normalizer.Form.NFC);
```

Do not confuse code points with grapheme clusters: a user-perceived character can consist of multiple code points. If the requirement is to process display character units, use an appropriate grapheme segmentation approach rather than assuming every `char` or every code point is a complete character.

## 11. Performance and safety when using regex

Reusing `Pattern` avoids recompiling the regex, but it does not make every regex fast or safe. Execution time also depends on the structure of the expression and the size of the input.

Some guidelines:

1. Compile fixed regexes once and reuse the `Pattern`.
2. Use simple, clear patterns; avoid nested repetition groups that can cause heavy backtracking.
3. If the delimiter is literal, use `Pattern.quote` instead of arbitrary regex string concatenation.
4. Validate large or untrusted inputs; Java regex does not provide a general timeout for a single match.
5. `limit` restricts the number of pattern applications; it does not limit input length and is not an anti-ReDoS mechanism.
6. Benchmark with representative data if the regex lies on a hot path.

If you need to split data formats that have escaping, quoting, or nested structures, use a dedicated parser. For instance, CSV with commas inside quoted fields cannot be parsed reliably by simply splitting on commas.

## 12. Comprehensive example: parsing logs while keeping delimiters

Suppose a log uses `|` to separate fields and the next processing step needs to keep the separators to reconstruct the line or mark positions:

```java
import java.util.Arrays;
import java.util.regex.Pattern;

public final class LogTokenizer {
    private static final Pattern PIPE = Pattern.compile("\\|");

    private LogTokenizer() {
    }

    public static String[] tokenize(String line) {
        return PIPE.splitWithDelimiters(line, -1);
    }

    public static void main(String[] args) {
        String line = "2026-11-16|INFO|order-created|orderId=42";
        System.out.println(Arrays.toString(tokenize(line)));
    }
}
```

The result preserves each `|` between fields. `PIPE` is compiled once and reused for all log lines. Because `Pattern` is immutable, the same tokenizer can be called from multiple threads without sharing a mutable `Matcher`.

This example only demonstrates preserving delimiters. If you need to parse logs with escaping or fields containing the `|` character itself, define a format with quoting/escaping and use an appropriate parser.

## 13. Summary

`Pattern.splitWithDelimiters` in Java 21 splits a string by a regular expression and keeps all matched delimiters interleaved between text segments. The `limit` parameter controls the number of matches; with a positive `limit`, the pattern is applied at most `limit - 1` times and the array has at most `2 * limit - 1` elements. `limit = 0` discards trailing empty strings, while a negative `limit` preserves them.

For efficient processing, compile the regex into a `Pattern` once and reuse it. `Pattern` is immutable and thread-safe; create a separate `Matcher` for each search or match-state operation. With Unicode data, pay attention to character classes like `\s`, apply Unicode normalization when business rules require it, and do not confuse code points with display characters. Reusing patterns avoids repeated compilation, though you still need safe regex design and validation on real inputs.

## References

- [Java SE 21 API — Pattern.splitWithDelimiters](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Pattern.html#splitWithDelimiters(java.lang.CharSequence,int)) — semantics of delimiters, limit, trailing empty strings, and zero-width matches.
- [Java SE 21 API — String.splitWithDelimiters](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#splitWithDelimiters(java.lang.String,int)) — convenience method on `String` added in Java 21.
- [Java SE 21 API — Pattern](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Pattern.html) — compilation, flags, Unicode character classes, `Pattern` immutability, and thread safety.
- [Java SE 21 API — Matcher](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Matcher.html) — match state and note that `Matcher` is not thread-safe.
- [Java SE 21 API — Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html) — Unicode string normalization.

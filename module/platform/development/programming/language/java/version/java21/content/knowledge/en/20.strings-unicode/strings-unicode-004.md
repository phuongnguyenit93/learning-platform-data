# Effects of limit and Empty Results When Splitting Strings

In Java, `String.split(regex, limit)` splits a string at positions matching the regular expression `regex`. The `limit` parameter determines how many times the regex is applied and how trailing empty elements at the end of the result are preserved or discarded. This is an important distinction when reading simple CSVs, splitting paths, processing text lines, or parsing Unicode data.

The three `limit` values have different meanings:

- `limit > 0`: splits at most `limit - 1` times; the remainder is kept in the last element.
- `limit == 0`: splits as many times as possible and then discards trailing empty elements from the array.
- `limit < 0`: splits as many times as possible and preserves trailing empty elements.

No `limit` value means "keep at most N non-empty elements." `limit` controls the number of splits, and when set to 0 it also specifies discarding trailing empty results.

## 1. split() takes a regex, not a plain character delimiter

`String.split(String regex)` is equivalent to `split(regex, 0)`. The first parameter is a regular expression, so certain characters have special meaning in regex.

```java
String csv = "An,Bình,Chi";
String[] names = csv.split(",");

System.out.println(Arrays.toString(names));
// [An, Bình, Chi]
```

For a comma, the regex `,` is also the desired separator itself. However, the dot `.` is a regex symbol matching any character (except certain line terminators in default mode), not a literal dot:

```java
String version = "21.0.2";

String[] wrong = version.split(".");
String[] correct = version.split("\\.");

System.out.println(Arrays.toString(correct));
// [21, 0, 2]
```

For any literal delimiter, use `Pattern.quote()` to convert the entire delimiter string into a safe literal regex:

```java
String text = "red|green|blue";
String delimiter = "|";

String[] colors = text.split(Pattern.quote(delimiter), -1);
System.out.println(Arrays.toString(colors));
// [red, green, blue]
```

If the delimiter is intentionally a regex, write the corresponding regex. If the delimiter is user-supplied data, do not concatenate it directly into a regex without quoting or validating it; special character sequences can alter how the split behaves or cause a regex syntax error.

## 2. Positive limit: capping the number of splits

When `limit` is positive, the regex is applied at most `limit - 1` times. The resulting array has at most `limit` elements; the last element contains the entire remainder after the last split, even if that remainder still contains delimiters.

```java
String value = "A,B,C,D";

System.out.println(Arrays.toString(value.split(",", 1)));
// [A,B,C,D]

System.out.println(Arrays.toString(value.split(",", 2)));
// [A, B,C,D]

System.out.println(Arrays.toString(value.split(",", 3)));
// [A, B, C,D]

System.out.println(Arrays.toString(value.split(",", 4)));
// [A, B, C, D]
```

`limit = 1` performs no splits. `limit = 2` splits only at the first comma; the remainder `B,C,D` is kept intact in the second element.

A positive `limit` also preserves trailing empty elements if the splits produce them:

```java
String value = "A,B,,";

System.out.println(Arrays.toString(value.split(",", 3)));
// [A, B, ,]

System.out.println(Arrays.toString(value.split(",", 4)));
// [A, B, , ]
```

To avoid the hard-to-read output of `Arrays.toString()` for empty strings, you can print the length and wrap each token in angle brackets:

```java
static void printTokens(String[] tokens) {
    System.out.println("length = " + tokens.length);
    for (int i = 0; i < tokens.length; i++) {
        System.out.printf("[%d] = <%s>%n", i, tokens[i]);
    }
}
```

When parsing a line with a fixed number of columns, a positive `limit` can keep the tail as a single field. For example, `line.split(",", 3)` splits at most two commas and leaves the entire remainder in the third column. If you need to verify the exact column count, you must check `tokens.length` and the data formatting rules.

## 3. limit equal to 0: discarding trailing empty elements

When `limit == 0`, Java applies the regex as many times as possible and then discards empty strings at the end of the array. Empty strings located between non-empty tokens are still kept.

```java
String value = "A,B,,C,,";

String[] tokens = value.split(",", 0);
System.out.println(Arrays.toString(tokens));
// [A, B, , C]
```

Two consecutive commas between `B` and `C` produce an empty field in the middle, so that field remains in the result. The trailing commas produce trailing empty tokens, and those tokens are discarded.

The overload without `limit` has the exact same behavior:

```java
String[] a = "A,B,,".split(",");
String[] b = "A,B,,".split(",", 0);

System.out.println(Arrays.equals(a, b)); // true
```

### When every token is empty, the array can have zero elements

An error-prone case is a string consisting solely of delimiters:

```java
String value = ",,";

String[] tokens = value.split(",", 0);
System.out.println(tokens.length); // 0
System.out.println(Arrays.toString(tokens)); // []
```

Each split produces an empty string; all of them are at the end of the result, so they are discarded. The result is a zero-length array, not an array containing one empty string element.

Therefore, do not access `tokens[0]` immediately after `split(regex)` if the input can be empty or contain only delimiters. Check the length first:

```java
String[] tokens = input.split(",");

if (tokens.length == 0) {
    System.out.println("No tokens after splitting");
} else {
    System.out.println("First token: " + tokens[0]);
}
```

## 4. Negative limit: preserving all trailing empty elements

When `limit < 0`, Java applies the regex as many times as possible and keeps trailing empty tokens. This is the right choice when trailing delimiter positions carry data meaning, such as a CSV line whose last field is left blank.

```java
String value = "A,B,,";

String[] tokens = value.split(",", -1);
System.out.println(tokens.length); // 4

for (String token : tokens) {
    System.out.println("<" + token + ">");
}
// <A>
// <B>
// <>
// <>
```

The two trailing commas represent two trailing empty fields, and both are preserved. Comparing all three modes on the same string:

```java
String value = "A,B,,";

System.out.println("limit 0:");
printTokens(value.split(",", 0));
// length = 2; <A>, <B>

System.out.println("limit -1:");
printTokens(value.split(",", -1));
// length = 4; <A>, <B>, <>, <>

System.out.println("limit 3:");
printTokens(value.split(",", 3));
// length = 3; <A>, <B>, <,>
```

| Expression | Maximum splits | Trailing empty tokens |
|---|---:|---|
| `split(",", 0)` | Not bounded by limit | Discarded |
| `split(",", -1)` | Not bounded by limit | Preserved |
| `split(",", 3)` | 2 | Preserved in the remainder |

If the input format has a fixed number of fields, using `-1` is usually safer when you want to detect missing trailing fields. Using limit `0` causes information about trailing empty fields to be lost.

## 5. Distinguishing an empty string from an empty result array

These two states are different:

- `new String[] { "" }`: an array with one token; that token is the empty string.
- `new String[0]`: an array with no tokens at all.

Example:

```java
String[] oneEmptyToken = "".split(",", -1);
String[] noTokens = ",,".split(",", 0);

System.out.println(oneEmptyToken.length); // 1
System.out.println(noTokens.length);      // 0
```

With an empty string and a regex delimiter that does not match, `split` returns a single-element array containing the input string itself. Conversely, if the input consists solely of delimiters and `limit` is `0`, all trailing empty tokens can be discarded, resulting in an empty array.

When processing data, distinguish at least three cases: input with zero characters; input with delimiters and no content between them; and input with non-empty tokens. If business rules require distinguishing "no field" from "field present with empty value," choose the appropriate `limit` and validation rules.

## 6. Leading empty strings and the zero-width match rule

If the regex matches at the start of the string with a positive-length match, `split` can produce a leading empty token. However, if the match at the start is zero-width (matching without consuming any characters), Java does not produce a leading empty token solely due to that match.

```java
String value = ",A,B";
System.out.println(Arrays.toString(value.split(",", -1)));
// [, A, B]
```

The comma at the starting position is a match of length one character, so the first token is an empty string.

Conversely, a zero-width regex such as a lookahead can identify a boundary without consuming characters:

```java
String value = "AB";
String[] tokens = value.split("(?=B)", -1);

System.out.println(Arrays.toString(tokens));
// [A, B]
```

The lookahead `(?=B)` matches right before `B` without consuming `B`; it does not create a leading empty token at the beginning of the string. When using complex regexes or lookarounds, verify the match positions and lengths rather than inferring purely from how the delimiter looks.

## 7. Choosing limit based on data format

| Data | Usually suitable split | Reason |
|---|---|---|
| Simple list, trailing empty fields irrelevant | `split(regex)` or `split(regex, 0)` | Concise syntax and drops trailing empty tokens |
| Simple CSV needing trailing empty fields kept | `split(",", -1)` | Does not lose trailing blank columns |
| Only splitting the first few parts, keeping the rest | `split(regex, positiveLimit)` | At most `limit - 1` splits |
| Delimiter-only string needing empty field detection | `split(regex, -1)` | Result preserves empty tokens |
| Protocol requiring exact field count | Positive limit or `-1`, then check count | Can detect missing or extra fields per contract |

`String.split` is only a regex-based splitting tool; it is not a complete CSV parser. Real-world CSV may contain commas inside quotes, escaped quotes, newlines inside fields, and encoding rules. For full CSV compliance, use a dedicated CSV parser instead of `split(",", -1)`.

## 8. Splitting by Unicode delimiters

`String.split` accepts Java regexes, so you can use character classes and line-break patterns that support Unicode. This is useful when processing text containing non-ASCII line breaks or whitespace characters.

### Splitting lines with `\R`

In Java regex, `\R` matches any Unicode line-break sequence. It handles common line endings such as LF (`\n`), CRLF (`\r\n`), CR (`\r`), and Unicode line separators:

```java
String text = "Line 1\r\nLine 2\u2028Line 3\u2029Line 4";
String[] lines = text.split("\\R", -1);

System.out.println(Arrays.toString(lines));
// [Line 1, Line 2, Line 3, Line 4]
```

CRLF is treated as a single line-break sequence and does not create two consecutive empty lines. Use `limit = -1` if you want to keep a trailing empty line when the text ends with a line break.

### Splitting on Unicode whitespace

In Java regex, `\s` defaults to the ASCII whitespace group. If you need the Unicode whitespace class, enable `UNICODE_CHARACTER_CLASS` with the embedded flag `(?U)` or `Pattern.UNICODE_CHARACTER_CLASS`:

```java
String text = "Java\u00A021\u2003Unicode";

String[] words = text.split("(?U)\\s+");
System.out.println(Arrays.toString(words));
// [Java, 21, Unicode]
```

In this example, `\u00A0` is NO-BREAK SPACE and `\u2003` is EM SPACE. If you only want to split horizontal whitespace, `\h+` is a suitable choice; if you want to split line breaks, use `\R` instead of manually listing every newline character.

### Unicode does not change limit rules

Whether the delimiter is an ASCII comma, Unicode whitespace, or a Unicode line break does not change how `limit` behaves. Trailing empty tokens are still dropped when `limit` is `0` and kept when `limit` is negative or positive. Choose the regex to identify boundaries, then choose `limit` according to whether empty fields must be kept.

## 9. Example processing a record with an empty trailing field

Suppose an internal data line has three fields: order ID, status, and note. The note can be empty:

```java
record OrderRow(String id, String status, String note) { }

static OrderRow parseOrderRow(String line) {
    String[] fields = line.split("\\|", -1);

    if (fields.length != 3) {
        throw new IllegalArgumentException(
                "Expected exactly 3 fields, got " + fields.length);
    }

    return new OrderRow(fields[0], fields[1], fields[2]);
}

OrderRow row = parseOrderRow("ORD-42|PAID|");
System.out.println(row.note().isEmpty()); // true
```

If you used `line.split("\\|")` with the default limit of `0`, the trailing empty `note` field would be discarded. The array would only have two elements, and the field-count validation would fail. Using `-1` preserves all three fields, distinguishing an empty note from a line missing its final delimiter.

This example uses `|` as a simple application-controlled format. If the data contains escaping, quoting, or delimiters inside fields, use a parser matching the format's grammar instead of splitting directly.

## 10. Common mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Using `split(",")` when trailing empty fields must be kept | Trailing empty tokens are dropped | Use `split(",", -1)` |
| Thinking `limit = 2` returns at most two non-empty tokens | The second element can contain remaining delimiters and empty tokens | Understand `limit` as max splits plus one remainder element |
| Accessing `tokens[0]` without checking length | `ArrayIndexOutOfBoundsException` when the result is an empty array | Check `tokens.length` |
| Using `split(".")` to split on a dot | Regex `.` matches any character | Use `split("\\.")` or `Pattern.quote(".")` |
| Using `split("\\s+")` expecting all Unicode whitespace | Some non-ASCII whitespace is not matched in default mode | Use `(?U)\\s+` or an appropriate Unicode regex |
| Using `split` to parse full CSV | Fails to handle quotes, escaped delimiters, and multiline fields | Use a dedicated CSV parser |
| Assuming an empty string and an empty array are the same | Loses distinction between one empty field and no tokens | Check both `length` and token content |

## 11. Workflow for choosing limit

1. Determine whether the regex is a literal delimiter or an actual regex pattern.
2. Determine whether the data allows empty fields at the start, middle, or end.
3. If all empty fields must be preserved, use a negative limit, typically `-1`.
4. If trailing empty fields should be discarded according to format rules, use limit `0`.
5. If you want to cap the number of splits and keep the remainder, use a positive limit.
6. Check `tokens.length` before indexing and validate the field count against the data contract.
7. For Unicode whitespace or line breaks, choose an appropriate regex such as `(?U)\\s+`, `\\h+`, or `\\R`.
8. If the data has a complex grammar like CSV, use a dedicated parser instead of simple regex splitting.

## Official references

- [Java SE 21 API — String.split(String, int)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#split(java.lang.String,int))
- [Java SE 21 API — Pattern](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Pattern.html)
- [Java SE 21 API — Pattern.quote(String)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Pattern.html#quote(java.lang.String))
- [Java SE 21 API — Pattern.UNICODE_CHARACTER_CLASS](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Pattern.html#UNICODE_CHARACTER_CLASS)
- [Java Language Specification, Java SE 21 — String Literals and Escape Sequences](https://docs.oracle.com/javase/specs/jls/se21/html/jls-3.html#jls-3.10.5)

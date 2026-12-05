# Pattern Matching with findInLine, findWithinHorizon, and skip

## 1. Context and Objectives

`Scanner` typically reads tokens by delimiter, such as numbers and words separated by spaces. Beyond `next()` and `nextInt()`, Scanner has three methods for searching by regular expression:

- `findInLine(pattern)` finds the next occurrence within the remainder of the current line.
- `findWithinHorizon(pattern, horizon)` searches within a character range starting from the current position; a horizon of 0 means unlimited.
- `skip(pattern)` skips input matching the pattern only immediately at the current position.

These three methods have been provided since Java 5 and remain useful when parsing logs, headers, markers, or semi-structured text. They operate directly on the current read position and have different search rules.

After this lesson, you will be able to choose the right method, understand Scanner's position after searching, handle non-matching cases, use regexes with capturing groups, control horizons, and manage stream-based input.

## 2. Comparing the Three Methods

`Scanner` maintains read-position state on the input source. By default, the delimiter is whitespace. Token methods like `next()` normally skip delimiters and then read the next token. The find/skip methods operate by pattern on the input at Scanner's position.

| Method | Scope | When found | When not found |
| --- | --- | --- | --- |
| `findInLine(pattern)` | Remainder of the current line. | Advances scanner to end of match and returns matched string. | Returns `null`; scanner position is unchanged. |
| `findWithinHorizon(pattern, horizon)` | Horizon range from current position; 0 is unlimited. | Advances scanner to end of match and returns matched string. | Returns `null`; scanner position is unchanged. |
| `skip(pattern)` | Only at the current position. | Skips matched portion and returns scanner itself. | Throws `NoSuchElementException`; does not search ahead. |

~~~text
Input:  prefix=ABC; status=READY
        ^
        vị trí hiện tại

findInLine("status=\\w+")
        tìm về phía trước trong dòng hiện tại
        scanner tiến tới cuối "status=READY"

skip("prefix=")
        chỉ kiểm tra ngay tại vị trí hiện tại
        không tự tìm "prefix=" ở phía sau
~~~

After a find/skip succeeds, subsequent token calls start from the new position. If not found, the two find methods preserve the position and return null; skip throws an exception.

## 3. findInLine: Searching Within the Current Line

Two overloads:

~~~java
String findInLine(String pattern);
String findInLine(Pattern pattern);
~~~

The method finds the next occurrence of the pattern before the next line separator. It does not search across newlines into subsequent lines.

Example reading an order code in a log line:

~~~java
import java.util.Scanner;

String line = "time=10:30 order=ORD-2048 status=PAID";
Scanner scanner = new Scanner(line);

String match = scanner.findInLine("order=[A-Z]+-\\d+");
if (match != null) {
    System.out.println(match);
}
scanner.close();
~~~

The result `match` is the entire matched substring, e.g., `order=ORD-2048`. Scanner advances from its old position to the end of the match; the remainder can still be read with other methods.

### 3.1. Result Is Not a Capture Group

Even if the pattern contains capturing groups, the returned value is still the entire matched string:

~~~java
String match = scanner.findInLine("order=([A-Z]+-\\d+)");
~~~

To extract the order ID separately, use `Matcher` on the matched string:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

Pattern orderPattern = Pattern.compile("order=([A-Z]+-\\d+)");
Matcher matcher = orderPattern.matcher(match);
if (matcher.matches()) {
    String orderId = matcher.group(1);
}
~~~

`matches()` is suitable because match is already the entire string confirmed by Scanner to match the pattern. Use `find()` if you want to search for a sub-segment inside a string.

### 3.2. Does Not Search Across Newlines

Given input:

~~~text
header=orders
order=ORD-2048
status=PAID
~~~

If scanner is at the beginning of input and `findInLine("status=\\w+")` is called, the method only searches within the `header=orders` line; it returns `null` and leaves the position unchanged. To search across multiple lines, use `findWithinHorizon` or read line by line with `nextLine()` and parse.

## 4. findWithinHorizon: Searching Within a Character Range

Two overloads:

~~~java
String findWithinHorizon(String pattern, int horizon);
String findWithinHorizon(Pattern pattern, int horizon);
~~~

`horizon` is the maximum number of characters starting from the current position that scanner uses to search for the pattern:

- `horizon > 0` bounds the search region.
- `horizon == 0` removes the limit and continues searching up to the end of input.
- `horizon < 0` is invalid and throws `IllegalArgumentException`.

Unlike `findInLine`, this method can search across line separators if the pattern allows it.

Example finding a marker block in multi-line text:

~~~java
import java.util.Scanner;

String input =
        "header\nBEGIN\nitem=one\nitem=two\nEND\nfooter";
Scanner scanner = new Scanner(input);

String block = scanner.findWithinHorizon(
        "(?s)BEGIN\\s*.*?\\s*END",
        4096);

if (block != null) {
    System.out.println(block);
}
scanner.close();
~~~

The regex flag `(?s)` enables DOTALL mode so the dot matches newlines too. A horizon of 4096 bounds the search region from the current position. If the marker does not appear within that range, the method returns `null` and the position is unchanged.

### 4.1. Horizon Equal to 0

A horizon of 0 is useful when the source is a finite string or file and the marker may be far ahead:

~~~java
String block = scanner.findWithinHorizon("(?s)BEGIN.*?END", 0);
~~~

Only use horizon 0 when searching to the end of the source is intentional. With log streams, sockets, or interactive input, unbounded searching can keep waiting for input and consume large amounts of data. Choose a reasonable limit or read record by record / line by line.

### 4.2. Horizon Is Not a Timeout

Horizon bounds the character search scope, not the wait duration. When the input source is a stream and there is not yet enough data to determine a match, Scanner can block waiting for more input or end-of-input. If the application needs a deadline, manage timeouts at the source-reading layer; do not use horizon as a millisecond timeout.

## 5. skip: Skipping a Pattern at the Current Position

Two overloads:

~~~java
Scanner skip(String pattern);
Scanner skip(Pattern pattern);
~~~

`skip` does not search ahead. The pattern must match immediately at scanner's current position. If it matches, scanner advances past that portion of input and returns scanner itself.

Example where input starts with whitespace and a fixed label:

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("   key=42");
scanner.skip("\\s*key=");

int value = scanner.nextInt();
System.out.println(value);
scanner.close();
~~~

The pattern `\\s*key=` consumes the leading whitespace and the label `key=` at the current position. Then `nextInt()` reads the number 42.

### 5.1. When the Pattern Does Not Match

If the pattern does not match at the current position, `skip` throws `NoSuchElementException` and does not advance scanner. This differs from the two find methods, which return `null` when not found.

~~~java
try {
    scanner.skip("key=");
    int value = scanner.nextInt();
} catch (java.util.NoSuchElementException e) {
    // Input không có key= tại vị trí hiện tại hoặc không có token tiếp theo.
}
~~~

Do not use `skip("key=")` to search for a label at an arbitrary position. If the label can appear further ahead, use `findInLine` or `findWithinHorizon`.

### 5.2. Avoid Patterns Matching Empty Strings

The pattern `\\s*` can match an empty string when there is no whitespace at the current position. In that case `skip` can succeed without advancing the read position. If placed in a loop, scanner can spin infinitely.

Ensure the pattern passed to `skip` consumes at least one character in every successful case, or check the loop condition so progress is always guaranteed.

## 6. Combining the Three Methods in One Parser

A configuration line might consist of a fixed prefix, a value located by pattern, and trailing tokens:

~~~java
import java.util.Scanner;

String line = "record: id=USR-17 active=true";
Scanner scanner = new Scanner(line);

scanner.skip("record:\\s*");
String id = scanner.findInLine("id=[A-Z]+-\\d+");
if (id == null) {
    throw new IllegalArgumentException("Missing id");
}

scanner.skip("\\s*");
String activeToken = scanner.next();

System.out.println(id);
System.out.println(activeToken);
scanner.close();
~~~

Sequence:

1. `skip` discards the prefix if it sits right at the start of input.
2. `findInLine` locates the id field in the remainder of the line.
3. If id is absent, `findInLine` returns `null` and the parser reports invalid input.
4. `skip("\\s*")` skips whitespace right at the new position.
5. `next()` retrieves the next token.

This is an illustrative parser for controlled structure. For complex formats or precise position-based error reporting, you can use `Pattern`/`Matcher` directly on strings or build a grammar-driven parser.

## 7. Delimiters and Scanner Position

`useDelimiter` affects how token methods like `next()` and `hasNext()` identify tokens. The find/skip methods work using regex on input at scanner's position and serve a different purpose from token reading.

~~~java
Scanner scanner = new Scanner("name=Lan;age=30");
scanner.useDelimiter(";");

String first = scanner.next();
String second = scanner.next();
~~~

Here `next()` reads tokens separated by semicolons. If you need to search for a pattern within the current input, use a find method; if you need to consume a prefix at the exact current position, use skip. Do not assume changing the delimiter automatically turns `skip` into a token-searching operation.

Principles:

- `findInLine` is bounded to the current line, regardless of the configured token delimiter.
- `findWithinHorizon` uses the horizon range and can cross newlines.
- `skip` checks immediately at the current position and does not search ahead.
- After a find/skip succeeds, the next token call starts from the new position.
- If a regex can match an empty string, check for the risk of failing to advance position.

## 8. Using Pattern to Reuse Regexes

When the same regex is used repeatedly, it can be compiled into a `Pattern`:

~~~java
import java.util.Scanner;
import java.util.regex.Pattern;

Pattern marker = Pattern.compile("BEGIN-[A-Z]{3}-\\d+");
Scanner scanner = new Scanner("prefix BEGIN-ORD-2048 suffix");

String found = scanner.findWithinHorizon(marker, 256);
if (found != null) {
    System.out.println(found);
}
scanner.close();
~~~

The overload accepting `Pattern` lets you reuse a compiled regex and configure flags such as CASE_INSENSITIVE or MULTILINE. Pattern is immutable and shareable; scanner remains the object holding a separate read position for each source.

The returned result is still the entire matched input substring. If capturing groups are needed, use Matcher on the returned string or pick another parser to extract groups directly.

## 9. Stream Inputs and Resource Management

`Scanner` can read from `InputStream`, `Readable`, a file, or a string. With stream sources:

- Search methods may have to read more data before determining whether there is a match.
- A finite horizon bounds the search region but does not guarantee return time.
- Horizon 0 can keep searching all the way to EOF.
- If a source never terminates and the marker does not appear, an unbounded search can wait for a very long time.

Example reading from a file:

~~~java
import java.io.File;
import java.io.FileNotFoundException;
import java.util.Scanner;

public static String findMarker(File file)
        throws FileNotFoundException {
    Scanner scanner = new Scanner(file, "UTF-8");
    try {
        return scanner.findWithinHorizon(
                "BEGIN-[A-Z]+-\\d+",
                8192);
    } finally {
        scanner.close();
    }
}
~~~

The constructor accepting a charset name specifies the encoding rather than relying on the environment's default charset. In Java 5, this overload is appropriate; constructors taking `Charset` appeared in later Java versions.

Closing Scanner closes the source if the source is `Closeable`. Do not close a Scanner wrapping `System.in` if another part of the application still needs to read standard input. Let the component owning the source decide when to close it.

## 10. Locale and Numeric Tokens

If after finding a marker you need to read numbers according to a locale, configure `useLocale`:

~~~java
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("amount=1.234,50");
scanner.useLocale(Locale.GERMANY);
scanner.skip("amount=");
double amount = scanner.nextDouble();
~~~

`useLocale` affects how Scanner parses numeric tokens like `nextDouble()`. It does not change the regex syntax used by `findInLine`, `findWithinHorizon`, or `skip`.

For monetary data requiring decimal accuracy, do not use `double` just because Scanner has `nextDouble()`. Retrieve the token as a string and parse using `DecimalFormat` with `setParseBigDecimal(true)` or a parser suited to the business grammar and rounding rules.

## 11. Scanner Is Not Thread-Safe

`Scanner` is not safe when multiple threads operate concurrently on a single instance. Both search and token methods mutate or depend on the current read position.

Do not share one Scanner across multiple workers and have them call `next()`, `findInLine()`, or `skip()` concurrently. One thread can change the position and cause another thread to read the wrong portion of input.

Design options:

- One Scanner is owned by a single reading thread.
- Read input into independent records and send records to workers for processing.
- If sharing is mandatory, synchronize the entire sequence of read operations on the same monitor; this serializes reading and is usually less clear than single-reader.

## 12. Common Mistakes

| False assumption | Reality |
| --- | --- |
| `findInLine` searches until end of input. | It only searches in the remainder of the current line. |
| `findWithinHorizon` with horizon 0 means a timeout of 0. | 0 means unlimited search range up to EOF. |
| `skip` searches for the pattern anywhere ahead. | `skip` only matches immediately at the current position. |
| All three methods return null on mismatch. | The two find methods return null; `skip` throws `NoSuchElementException`. |
| Find methods return the first capture group. | They return the entire matched string; use Matcher to get groups. |
| `findInLine` can search across newlines. | It stops at the end of the current line. |
| Horizon limits wait time. | Horizon limits character search range, not time. |
| `skip("\\s*")` always advances scanner. | The pattern can match an empty string and leave the position unchanged. |
| `useDelimiter` determines regex search range. | Delimiter mainly controls token methods; find/skip have their own pattern rules. |
| One Scanner can be shared safely across workers. | Scanner is not thread-safe and maintains a mutable read position. |

## 13. Self-Check Exercises

**Question 1.** Can `findInLine("id=\\d+")` find a marker on the next line?

**Answer:** No. It only searches in the remainder of the current line.

**Question 2.** What does `findWithinHorizon(pattern, 0)` mean?

**Answer:** Unlimited horizon; searches until the end of input if no match is found yet.

**Question 3.** If `findWithinHorizon` does not find the pattern, does scanner's position change?

**Answer:** No. The method returns null and leaves scanner's position unchanged.

**Question 4.** Does `skip("header=")` search for the header string further ahead?

**Answer:** No. The pattern must match immediately at the current position; otherwise, the method throws `NoSuchElementException`.

**Question 5.** What does `findInLine("id=([A-Z]+)")` return?

**Answer:** The entire matched string, including `id=`; use Matcher to retrieve the capture group content.

**Question 6.** Can horizon be used instead of a socket read timeout?

**Answer:** No. Horizon limits character range; timeouts must be configured at the I/O layer or orchestration layer.

**Question 7.** Why can `skip("\\s*")` cause a non-advancing loop?

**Answer:** `\\s*` can match an empty string; scanner succeeds yet the position does not change.

**Question 8.** Should one Scanner be shared among multiple workers?

**Answer:** No. Scanner is not thread-safe and workers will contend over the read position.

## Key Takeaways

`findInLine` searches for a pattern within the remainder of the current line; `findWithinHorizon` searches within a limited number of characters or up to EOF if horizon is 0; `skip` only consumes a pattern matching immediately at the current position. The two find methods return `null` and leave the position unchanged when not found, whereas skip throws `NoSuchElementException`. The find result is the entire matched string, not a capture group. Horizon is not a timeout; avoid unbounded searches on infinite streams, avoid empty-matching regexes in loops, and do not share Scanner across multiple threads.

### References

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): findInLine, findWithinHorizon, skip, delimiter, locale, and input behavior.
- [Java SE API — Pattern](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html): regular expression syntax and flags.
- [Java SE API — Matcher](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Matcher.html): extracting capture groups from matched strings.

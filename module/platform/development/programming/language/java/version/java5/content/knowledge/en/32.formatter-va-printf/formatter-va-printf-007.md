# Formatting Booleans, Characters, and Strings

## 1. Formatter and related APIs

Java has `java.util.Formatter` along with the APIs:
- `Formatter.format()` writes to an Appendable.
- `PrintStream.printf()` writes to a stream.
- `String.format()` returns a String.
- `Formattable` allows data types to define custom presentation using `%s`.

The Formatter and printf APIs date back to Java 5 and are still used in modern Java. This lesson focuses on boolean (`%b`), character (`%c`), string (`%s`), width, precision, flags, locale, and formatting errors.

## 2. Format specifier structure

~~~text
%[argument_index$][flags][width][.precision]conversion
~~~

Argument index starts at 1. Width is a minimum width; precision for `%s` limits the number of output characters. The `-` flag left-aligns and requires width.

~~~java
String name = "An";
boolean active = true;
char grade = (char) 65;
System.out.printf("name=%-10s active=%5b grade=%2c%n",
        name, active, grade);
~~~

## 3. %b and %B: formatting booleans

`%b` returns `false` if the argument is null; if it is a Boolean, it uses its value; any other non-null object yields `true`. `%B` prints uppercase.

~~~java
System.out.printf("%b%n", Boolean.TRUE);  // true
System.out.printf("%b%n", Boolean.FALSE); // false
System.out.printf("%b%n", null);          // false
System.out.printf("%b%n", "false");       // true
System.out.printf("%B%n", Boolean.TRUE);  // TRUE
~~~

The string "false" is not Boolean false. Formatter does not parse string content when using %b.

## 4. Width with boolean

By default the field is right-aligned. The `-` flag left-aligns and must be accompanied by width.

~~~java
System.out.printf("|%8b|%n", true);
System.out.printf("|%-8b|%n", true);
System.out.printf("|%8B|%n", false);
~~~

Precision does not apply to %b and will cause IllegalFormatPrecisionException.

## 5. %c and %C: formatting characters

`%c` accepts Character or Byte, Short, Integer representing a valid Unicode code point. `%C` converts the character to uppercase according to locale.

~~~java
System.out.printf("%c%n", Character.valueOf((char) 90));
System.out.printf("%c%n", Integer.valueOf(0x0041));
System.out.printf("%c%n", 0x1F600);
~~~

Integer is interpreted as a code point, not a number to print. Invalid code points cause IllegalFormatCodePointException.

## 6. char and Unicode code point

In Java, `char` is a 16-bit UTF-16 code unit. Some Unicode characters outside the Basic Multilingual Plane require a surrogate pair, meaning two char values, to represent in a String.

Formatter allows passing an Integer containing a code point so `%c` represents that character:

~~~java
int smile = 0x1F600;
System.out.printf("symbol=%c%n", smile);
~~~

`%c` accepts one code point; it does not combine multiple code points into a grapheme cluster. If you need to count or truncate display characters, process Unicode before passing into Formatter.

## 7. Width with character

Width specifies the minimum width; default is right-aligned, flag `-` left-aligns.

~~~java
System.out.printf("|%4c|%n", 81);
System.out.printf("|%-4C|%n", 113);
~~~

Width is not terminal display column width. CJK characters, combining marks, and emoji may occupy different column counts depending on font and terminal. Precision does not apply to `%c`.

## 8. %s and %S: formatting strings and objects

`%s` has the following rules:

- A null argument is represented as the string "null".
- If the argument implements `Formattable`, Formatter calls `formatTo()`.
- For other objects, Formatter uses string representation, typically via `String.valueOf(argument)` and `toString()`.

`%S` converts the resulting string to uppercase according to locale.

~~~java
System.out.printf("%s%n", "Minh");
System.out.printf("%s%n", Integer.valueOf(25));
System.out.printf("%s%n", null);
System.out.printf("%S%n", "java");
~~~

`%s` is not a serializer for JSON, XML, or object graphs. For custom objects, the result depends on toString or Formattable; do not assume it contains all fields or has a stable machine-readable structure.

## 9. Precision of %s

With string conversion, precision sets the maximum number of characters placed into the field.

~~~java
String title = "Concurrency";
System.out.printf("|%s|%n", title);
System.out.printf("|%.5s|%n", title);
System.out.printf("|%10.5s|%n", title);
System.out.printf("|%-10.5s|%n", title);
~~~

`%.5s` displays at most the first 5 characters. Combine width and precision to both limit content and align. If the string is shorter than precision, Formatter does not pad to reach precision.

String length is measured in UTF-16 units. Precision is not a grapheme cluster limit; cutting between a surrogate pair or between a character and a combining mark can produce undesirable display output. For multilingual text, truncate by code point or grapheme cluster beforehand if preserving display characters is needed.

## 10. Combining multiple conversions in reports

~~~java
String user = "Lan";
boolean enabled = true;
char role = (char) 65;

System.out.printf(
        "user=%-8s enabled=%-5b role=%2c%n",
        user, enabled, role);
~~~

Keeping stable column widths makes tables easy to read. A format string is a contract between specifiers and arguments: the count, order, and types of arguments must be compatible. When changing a format string, re-check all arguments, especially when multiple fields have the same String or Boolean type.

## 11. Argument index: selecting arguments by position

Arguments can be specified using `n$, where n starts at 1. This is useful when changing display order without changing the order of passed parameters.

~~~java
String first = "An";
String second = "Binh";
System.out.printf("%2$s / %1$s%n", first, second);
~~~

The first specifier uses the second argument, and the next specifier uses the first argument. Argument indices are useful in multilingual messages, where word order may vary by locale. Do not confuse argument index with array index or 0-based positions.

## 12. Reuse flag: reusing the previous argument

The `<` flag tells the current specifier to reuse the argument referenced by the preceding specifier, rather than taking the next argument.

~~~java
String user = "Hoa";
System.out.printf("%1$s | %<S | %<10s%n", user);
~~~

The first specifier takes the first argument. The next two specifiers reuse that same argument; `%<S` prints uppercase and `%<10s` formats the string again in width 10.

Do not use `<` when no preceding specifier has referenced an argument; that case causes `MissingFormatArgumentException`. When format strings are complex, explicit argument indices are usually easier to read.

## 13. Percent and newline

Two specifiers commonly appear in reports:

- `%%` prints the percent character.
- `%n` prints the newline character appropriate for the current platform.

~~~java
int completed = 75;
System.out.printf("progress=%d%%%n", completed);
System.out.printf("user=%s%nstatus=%b%n", "Mai", true);
~~~

`%%` and `%n` do not consume arguments. If you need to format data with a fixed newline protocol, use the exact character per protocol instead of relying on the operating system newline.

## 14. Locale affects uppercase conversion

The `%B`, `%C`, and `%S` forms are uppercase conversions. For strings and characters, uppercase conversion rules can depend on locale. The same lowercase letter may have different uppercase forms depending on language.

~~~java
import java.util.Locale;

String value = "indigo";
System.out.printf(Locale.ENGLISH, "%S%n", value);
String stable = String.format(Locale.ENGLISH, "%S", value);
~~~

If no Locale is passed, formatting APIs usually use the environment's default locale. That can cause logs, snapshot files, or test output to vary by machine configuration.

For user-facing formatting, choose a locale matching the user's language. For technical output needing stability, pass a fixed locale. `Locale.ROOT` is a neutral choice in Java 6 and later; on a Java 5 baseline, `Locale.ENGLISH` or an appropriate fixed locale can be used.

## 15. Choosing between String.format, printf, and Formatter

| API | Output destination | When to use |
| --- | --- | --- |
| `String.format(...)` | Creates and returns a String | Need to build messages or content to store |
| `System.out.printf(...)` | Writes to standard output | Demos, CLIs, command-line tools |
| `PrintStream.printf(...)` | Writes to a PrintStream | Writing to a chosen stream |
| `Formatter` | Appendable provided by caller | Building reports across multiple appends or controlling locale |
| `Formattable` | Customizes how an object is formatted by `%s` | Data types needing custom representation with width/precision/flags |

String creation example:

~~~java
String message = String.format(
        Locale.ENGLISH, "user=%s active=%b", "Khanh", true);
~~~

Example using Formatter with StringBuilder:

~~~java
import java.util.Formatter;
import java.util.Locale;

StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.ENGLISH);
try {
    formatter.format("%-10s %b%n", "worker", true);
    formatter.format("%-10s %b%n", "scheduler", false);
} finally {
    formatter.close();
}
System.out.print(output.toString());
~~~

When using Formatter with files or streams, manage close inside finally. Closing Formatter may close the underlying destination if the destination implements Closeable. Do not share a mutable Formatter across multiple threads without proper synchronization.

## 16. Formattable: customizing how an object is formatted

A data type can implement `java.util.Formattable` to control how Formatter displays it. The `formatTo()` method receives the Formatter along with flags, width, and precision. This is useful when a data type has custom presentation rules, such as job status, identifiers, or truncatable labels.

Three notable flags:

- `FormattableFlags.LEFT_JUSTIFY`: left-align.
- `FormattableFlags.UPPERCASE`: request uppercase form.
- `FormattableFlags.ALTERNATE`: request alternate representation form.

If customization is not needed, provide a clear `toString()` and use `%s`. Only implement Formattable when the data type genuinely needs to respond to width, precision, or flags.

## 17. Common formatting errors

Format strings are checked at runtime. If a specifier does not match arguments or flags, Formatter throws a subtype of `IllegalFormatException`.

| Error | Example cause | Common exception |
| --- | --- | --- |
| Missing argument | Has `%s` but no value passed | `MissingFormatArgumentException` |
| Type mismatch | Passing String to `%c` | `IllegalFormatConversionException` |
| Invalid code point | Passing Integer outside Unicode range to `%c` | `IllegalFormatCodePointException` |
| Unsupported precision | Using `%.2b` or `%.2c` | `IllegalFormatPrecisionException` |
| Invalid flag | Using a flag not supported by the conversion | `FormatFlagsConversionMismatchException` or related format exception |
| `-` without width | Using `%-s` | `MissingFormatWidthException` |
| Reuse without preceding argument | Using `%<s` in the first position | `MissingFormatArgumentException` |

Formatting error handling example:

~~~java
try {
    System.out.printf("active=%b name=%s%n", true, "Nhi");
} catch (IllegalFormatException e) {
    reportInvalidFormat(e);
}
~~~

In regular code, format strings should be constants or controlled in source code. Do not catch `IllegalFormatException` to hide programming bugs and continue producing wrong output. If format templates are user-configurable, validate templates early and report configuration errors with context.

## 18. Formatter does not escape data for HTML, JSON, or SQL

`%s` only converts a value to a string representation. It does not automatically escape quotes, brackets, control characters, HTML tags, or special content per the target protocol.

~~~java
String userInput = "<script>alert('x')</script>";
String logLine = String.format("user=%s", userInput);
~~~

`logLine` still contains the verbatim input content. Formatter does not make that string safe to insert into HTML, JavaScript, JSON, SQL, or shell commands.

Use the right encoder/serializer or prepared statement for the context:

- HTML: encode according to HTML text/attribute position.
- JSON: use a JSON serializer.
- SQL: use PreparedStatement with parameter binding.
- Log: strip or encode control characters per log policy to prevent log forging.

Keep format strings controlled by the program and pass data as arguments. Do not use untrusted content as a format string because it can introduce invalid specifiers, alter display, or cause unwanted processing costs.

## 19. Practice exercises

A CLI program displays a list of workers with fields: name, active status, group character, and description. Sample data:

~~~java
String name = "indexer";
boolean active = true;
char group = (char) 66;
String description = "Builds the search index";
~~~

**Questions:**

1. Write a format string to left-align name within width 12.
2. Print active in width 7 and right-aligned.
3. Print group using `%c`.
4. Display only the first 10 characters of description.
5. Reformat name in uppercase.
6. Use argument indices to print description before name even though arguments are passed in the order name then description.
7. Why does `%b` with the string `"false"` return `true`?
8. If an Integer code point outside the Unicode range is passed to `%c`, what error can occur?
9. Why is precision of `%s` unsuitable for truncating grapheme clusters?
10. Why can output produced by Formatter not be placed directly into SQL or HTML?

### Guided answers

1. Use `%-12s`.
2. Use `%7b`.
3. Use `%c`.
4. Use `%.10s`.
5. Use `%S`; if output needs to be stable, pass an explicit Locale.
6. Use `%2$s %1$s`.
7. Because the argument is a non-null String, not Boolean false.
8. `IllegalFormatCodePointException`.
9. Precision operates on Java string length, is unaware of grapheme clusters, and can cut between combining Unicode units.
10. Formatter does not escape per context; use an appropriate encoder, serializer, or parameter binding.

## 20. Checklist for choosing conversions and verifying output

Before putting a format string into production, check:

1. **Conversion:** is the value a boolean, code point, or string/object?
2. **Null semantics:** `%b` with null becomes false; `%s` represents null as `"null"`.
3. **Type:** is the argument compatible with `%c`?
4. **Unicode:** is character data a char or a code point?
5. **Width:** is width sufficient for expected content?
6. **Precision:** is `%s` truncation needed and does it preserve Unicode?
7. **Flags:** does `-` have width and does the conversion support the flag?
8. **Argument mapping:** are order, indices, and reuse flags clear?
9. **Locale:** is output for users or fixed technical output?
10. **Destination:** need String, PrintStream, or Appendable?
11. **Lifecycle:** is Formatter closed if the destination is a resource needing close?
12. **Concurrency:** is a mutable Formatter shared across multiple threads?
13. **Errors:** are format strings verified in tests?
14. **Security:** does data require separate HTML/JSON/SQL/log escaping?
15. **Tests:** test null, empty strings, long strings, Unicode characters, locales, and invalid formats?

`%b` expresses Formatter's boolean rules, `%c` represents a character by code point, and `%s` converts objects to strings and can use width/precision to control layout. Choosing the right conversion, passing explicit locales, and verifying format strings keep output stable and readable. Formatter only formats text; escaping for HTML, JSON, SQL, or logs must still be handled by mechanisms specific to the output destination. These APIs remain practical in modern Java.

# Configuring Regex Delimiters

## 1. Delimiters Determine Token Boundaries

`Scanner` reads text by token. A token is the data located between separating regions, while a **delimiter** is the pattern used to recognize those separating regions. By default, Scanner treats consecutive whitespace characters as a delimiter.

When an input format uses commas, semicolons, tabs, vertical bars, or a custom separator string, you can change the rule with `useDelimiter()`. The method parameter is a regular expression (regex), so a delimiter can describe a single character, a group of characters, or a complex pattern.

Regex delimiters have existed since Java 5 along with Scanner and remain useful in modern Java. This lesson focuses on how to write patterns, escaping in Java strings, using `Pattern.quote()` for literal delimiters, and the limitations when parsing structured data formats.

After this lesson, you will be able to:

- Understand the default delimiter and how Scanner finds token boundaries.
- Set delimiters with `useDelimiter(String)` or `useDelimiter(Pattern)`.
- Write regex for commas, semicolons, pipes, tabs, and multiple separators.
- Distinguish regex syntax from Java string literal escaping.
- Use `Pattern.quote()` when the delimiter is literal data.
- Recognize the impact of delimiters on `next()`, `hasNext()`, and typed token-reading methods.
- Choose an appropriate parser when data has empty fields or a grammar like CSV.

## 2. Default Delimiter

If `useDelimiter()` is not called, Scanner uses a whitespace pattern as its delimiter. In other words, one or more whitespace characters separate tokens:

```java
import java.util.Scanner;

public class DefaultDelimiterDemo {
    public static void main(String[] args) {
        String input = "Java   concurrency\tand\ncollections";
        Scanner scanner = new Scanner(input);

        try {
            while (scanner.hasNext()) {
                System.out.println(scanner.next());
            }
        } finally {
            scanner.close();
        }
    }
}
```

The output consists of four tokens:

```text
Java
concurrency
and
collections
```

Spaces, tabs, and newline characters can all act as token boundaries. Multiple adjacent whitespace characters are treated as one separating region; Scanner does not return empty tokens simply because there are multiple consecutive spaces.

The default pattern is based on Java's concept of whitespace. If the input format specifies a particular kind of whitespace or requires Unicode control, specify the pattern explicitly rather than assuming all whitespace regexes have the same semantics.

## 3. Setting a Delimiter with useDelimiter()

Scanner has two common overloads:

```java
Scanner useDelimiter(String pattern)
Scanner useDelimiter(Pattern pattern)
```

- `useDelimiter(String)` takes a regular expression as a string and sets the separating pattern.
- `useDelimiter(Pattern)` takes a compiled Pattern object.

Both return the current Scanner itself, so calls can be chained:

```java
Scanner scanner = new Scanner("red,green,blue")
        .useDelimiter(",");
```

From that point on, token operations such as `next()`, `hasNext()`, and `nextInt()` use the new delimiter to determine boundaries. `nextLine()` has its own semantics: it reads the remainder of the current line and does not use the token delimiter to split lines.

### 3.1. Comma Delimiter

```java
String input = "Lan,28,Hanoi";
Scanner scanner = new Scanner(input);
scanner.useDelimiter(",");

try {
    String name = scanner.next();
    int age = scanner.nextInt();
    String city = scanner.next();
    System.out.println(name + " / " + age + " / " + city);
} finally {
    scanner.close();
}
```

Output:

```text
Lan / 28 / Hanoi
```

The comma in this pattern is a literal character, not a special regex metacharacter, so it can be written directly.

## 4. Regex for One or More Delimiters

When multiple characters can separate tokens, use a character class. For example, `[;,]+` means one or more commas or semicolons:

```java
String input = "red,green;blue,,yellow";
Scanner scanner = new Scanner(input);
scanner.useDelimiter("[;,]+");

try {
    while (scanner.hasNext()) {
        System.out.println(scanner.next());
    }
} finally {
    scanner.close();
}
```

Output:

```text
red
green
blue
yellow
```

Regex components:

| Pattern | Meaning |
| --- | --- |
| `,` | Literal comma |
| `[;,]` | A comma or semicolon |
| `[;,]+` | One or more commas/semicolons |
| `\\s+` | One or more whitespace characters according to Java regex's `\s` class |
| `\\t+` | One or more tabs |
| `\\p{javaWhitespace}+` | One or more characters recognized by Java as whitespace |

Use `+` when one or more consecutive separators are treated as a single boundary. Use a pattern without `+` when each individual separator is meaningful and must be handled under different rules.

### 4.1. Allowing Whitespace Around Separators

If data may have whitespace around commas or semicolons, you can use:

```java
String input = "Lan , 28 ; Hanoi";
Scanner scanner = new Scanner(input);
scanner.useDelimiter("\\s*[,;]\\s*");

try {
    while (scanner.hasNext()) {
        System.out.println(scanner.next());
    }
} finally {
    scanner.close();
}
```

The pattern above allows zero or more whitespace characters on both sides of a comma/semicolon. If you need to recognize Unicode whitespace according to Java's definition, you can replace `\\s` with `\\p{javaWhitespace}`.

## 5. Escaping: Distinguishing Regex and Java Strings

A regex passed to Scanner as a Java String goes through two layers of syntax:

1. The Java compiler processes string literal escapes.
2. The regex engine processes the string after Java has produced it.

For example, the regex needed to recognize one or more whitespace characters is `\s+`. In Java code, the backslash must be escaped as `\\`:

```java
scanner.useDelimiter("\\s+");
```

Some common cases:

| Desired regex match | Regex | Java string literal |
| --- | --- | --- |
| Whitespace | `\\s+` | `"\\s+"` |
| Tab | `\\t+` | `"\\t+"` |
| Literal dot | `\\.` | `"\\."` |
| Literal pipe | `\\|` | `"\\|"` |
| One or more commas | `,+` | `",+"` |
| Comma or semicolon | `[,;]+` | `"[,;]+"` |

Do not confuse `|` in regex with a literal pipe. In regex, `|` is the alternation operator. If you want to separate by a pipe, you must escape it as `\\|` in regex, corresponding to the Java string `"\\|"`.

## 6. Delimiter as Any Literal String: Pattern.quote()

If a separator comes from configuration or user data, do not guess whether those characters have special meaning in regex. `Pattern.quote()` turns a string into a regex pattern that matches literally:

```java
import java.util.Scanner;
import java.util.regex.Pattern;

public class LiteralDelimiterDemo {
    public static void main(String[] args) {
        String separator = "||";
        String input = "north||south||east";

        Scanner scanner = new Scanner(input);
        scanner.useDelimiter(Pattern.quote(separator));

        try {
            while (scanner.hasNext()) {
                System.out.println(scanner.next());
            }
        } finally {
            scanner.close();
        }
    }
}
```

Output:

```text
north
south
east
```

If `||` were passed directly to regex, the two pipes would be interpreted as alternation operators and produce a pattern without the intended separating meaning. `Pattern.quote("||")` ensures those two characters are treated as literal data.

Delimiters like `.`, `|`, `*`, `+`, `?`, `(`, `)`, or `[` have special meaning in regex. When a separator is configuration data, `Pattern.quote()` is usually safer and easier to maintain than manually escaping individual characters.

## 7. Using a Compiled Pattern

When a pattern is used across multiple Scanners or multiple places in a program, it can be precompiled using `Pattern.compile()`:

```java
import java.util.Scanner;
import java.util.regex.Pattern;

public class CompiledDelimiterDemo {
    private static final Pattern FIELD_SEPARATOR =
            Pattern.compile("[,;]\\s*");

    public static void main(String[] args) {
        String input = "alpha, beta; gamma";
        Scanner scanner = new Scanner(input);
        scanner.useDelimiter(FIELD_SEPARATOR);

        try {
            while (scanner.hasNext()) {
                System.out.println(scanner.next());
            }
        } finally {
            scanner.close();
        }
    }
}
```

`Pattern` is an immutable object and can be reused. This avoids recompiling the same pattern in multiple places. If the pattern is created from external data, validate or limit the input because overly complex regexes can make parsing take a long time.

## 8. Multi-Character Delimiters and Match Ordering

Delimiters do not have to be a single character. You can use a fixed string, a group of alternatives, or a variable-length pattern:

```java
String input = "A<->B<=>C";
Scanner scanner = new Scanner(input);
scanner.useDelimiter("<->|<=>");

try {
    while (scanner.hasNext()) {
        System.out.println(scanner.next());
    }
} finally {
    scanner.close();
}
```

The regex `|` selects between the two patterns `<->` and `<=>`. For alternatives sharing a common prefix or having different lengths, design the order and regex grouping so that a longer separator is not mistakenly matched by a shorter one. Real-world examples should be tested against all valid format variations.

Multiple types of separators can be combined:

```java
String input = "one,two;three|four";
Scanner scanner = new Scanner(input);
scanner.useDelimiter("[,;|]+");
```

Inside a character class, the pipe here is a literal character, not the alternation operator. If an expression has multiple complex branches, use `(?:...)` groups to clarify the scope of alternation.

## 9. How Delimiters Affect Token-Reading Operations

After setting a delimiter, token-reading methods use the same splitting rules:

| Method | Effect of delimiter |
| --- | --- |
| `hasNext()` | Checks whether there is a next token after skipping delimiters |
| `next()` | Skips delimiters and returns the next token |
| `hasNextInt()` | Checks whether the next token can be converted to int |
| `nextInt()` | Reads the next token and converts it to int |
| `hasNextDouble()` / `nextDouble()` | Checks and reads a floating-point token |
| `nextLine()` | Reads the remainder of the line; does not use the token delimiter to split lines |

Example reading integers separated by semicolons:

```java
String input = "10;20;35";
Scanner scanner = new Scanner(input);
scanner.useDelimiter(";");

try {
    while (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println(value);
    }
} finally {
    scanner.close();
}
```

If the next token cannot be converted to the requested type, `nextInt()` can throw `InputMismatchException`. The delimiter does not validate token content; it only defines boundaries.

### 9.1. nextLine() Does Not Change with useDelimiter()

Example:

```java
String input = "alpha,beta" + ((char) 10) + "gamma,delta";
Scanner scanner = new Scanner(input);
scanner.useDelimiter(",");

try {
    System.out.println(scanner.next());     // alpha
    System.out.println(scanner.nextLine()); // ,beta
    System.out.println(scanner.next());     // gamma
} finally {
    scanner.close();
}
```

`next()` uses the comma as the token delimiter but stops at the end of the token; the delimiter after the token remains in the source for the next read. Therefore, after the token `alpha` is read, `nextLine()` takes the remainder of the current line, which is `,beta`, including the comma. It does not continue splitting by the token delimiter. When you need to read data line by line, use `nextLine()` and then parse each line's content according to the appropriate grammar.

## 10. Delimiters and Empty Fields

Scanner is geared toward reading tokens, so leading, trailing, or consecutive delimiters are generally skipped when looking for the next token. It is not a specialized API for preserving every empty field of a delimited format.

Example data:

```text
red,,blue,
```

With a comma delimiter, token reading does not fully represent the empty field between two commas or the trailing empty field as standalone values. If every field position is meaningful, including empty fields, Scanner may not be the right choice.

For a simple string without quote/escape rules, consider `String.split(regex, -1)` to preserve trailing empty elements. For CSV or formats with quotes, delimiters inside fields, escapes, and newlines inside fields, use a dedicated parser.

## 11. Regex Delimiter Is Not a CSV Parser

A pattern like `,` or `\\s*,\\s*` only splits on commas and whitespace. It does not understand commas inside fields enclosed in quotation marks:

```text
id,name,note
7,"Nguyen An","likes tea, coffee"
```

If you use Scanner with a comma delimiter, the second data line will also be split at the comma inside `"likes tea, coffee"`. The result no longer corresponds to the three logical CSV fields.

Regex delimiters suit simple formats with clear separators and without complex quote/escape states. When a format has its own grammar, use a parser that understands that grammar instead of trying to expand a delimiter regex into a complete parser.

## 12. Regex Errors and Hard-to-Control Patterns

An invalid regex can cause `PatternSyntaxException` when Scanner compiles the delimiter from a String or when `Pattern.compile()` is called.

Example of an invalid pattern:

```java
Scanner scanner = new Scanner("a,b");
scanner.useDelimiter("[,"); // Character class chưa đóng
```

For delimiters taken from configuration, compile and validate the pattern during configuration initialization to catch errors early. If the separator is a literal string, use `Pattern.quote()` to avoid depending on regex syntax.

Avoid delimiter patterns that can match an empty string or match zero-width boundaries without explicit intent. Such patterns create non-intuitive token boundaries and easily lead readers to misinterpret the data. If lookarounds or zero-width boundaries are genuinely needed, write tests covering the start of string, end of string, adjacent separators, and empty tokens.

For regexes with nested quantifiers or complex branches, evaluate the risk of costly backtracking on untrusted data. Limiting input size and choosing simple patterns are practical safeguards.

## 13. Choosing a Delimiter Pattern by Format

| Data | Suggested pattern | Notes |
| --- | --- | --- |
| Split by whitespace | `\\p{javaWhitespace}+` | Uses Java whitespace explicitly |
| Split by comma | `,` | Simple separator |
| Comma or semicolon | `[,;]+` | One or more consecutive separators |
| Comma with surrounding whitespace | `\\s*,\\s*` | Does not handle CSV quotes |
| Split by tab | `\\t+` | One or more tabs |
| Split by literal pipe | `\\|` | Pipe must be escaped in regex |
| Split by any literal string | `Pattern.quote(separator)` | Suitable for separators from configuration |
| Split by one of several strings | `(?:<->|<=>)` | Uses clear grouping and alternation |

A suggested pattern is only correct when it reflects the actual data grammar. Clearly determine whether consecutive separators merge into one boundary or produce empty fields, whether whitespace is allowed around separators, and whether data has quotes/escapes.

## 14. Common Mistakes

| Mistake | Cause | Remedy |
| --- | --- | --- |
| Passing `.` to split by dot | Dot is a metacharacter matching almost any character | Use `\\.` or `Pattern.quote(".")` |
| Passing `|` to split by pipe | Pipe is the alternation operator | Use `\\|` or `Pattern.quote("|")` |
| Escaping only once in a Java String | Java processes escapes before the regex engine | Write two backslashes in source code when the regex needs one backslash |
| Using `\\s` while expecting all Unicode whitespace | `\\s` depends on Pattern semantics/flags | Use `\\p{javaWhitespace}` when Java whitespace is needed |
| Thinking `nextLine()` also uses the new delimiter | nextLine reads the remainder of the line | Use token APIs or parse lines yourself |
| Thinking Scanner preserves all empty fields | Token APIs skip delimiter regions when looking for tokens | Use a parser/approach that preserves empty fields |
| Using a comma regex to read quoted CSV | Regex separator does not understand quote/escape states | Use a CSV parser |
| Using a delimiter from config directly as regex | Config characters may be metacharacters | Use `Pattern.quote()` if the separator is literal |
| Using complex regex on unbounded large data | Can cause high backtracking cost | Simplify regex and bound input |
| Not handling PatternSyntaxException | Bad config regex only surfaces at read time | Compile and validate pattern at initialization |

## 15. Self-Check Exercises

1. Use the default delimiter to read a string containing multiple spaces, tabs, and newlines. Record the tokens.
2. Read the string `Lan,28,Hanoi` with a comma delimiter and convert the second token to int.
3. Write a regex splitting by comma or semicolon, allowing multiple consecutive separators.
4. Split data using a literal pipe. Explain why `|` must be escaped in regex.
5. Use `Pattern.quote()` to split by the string `||` and by `.`.
6. Compile a delimiter Pattern and reuse it across two Scanners.
7. Create data with commas and spaces around the separator. Write an appropriate regex.
8. Explain why `nextLine()` is not split by the delimiter set via `useDelimiter()`.
9. Use a comma delimiter with the string `red,,blue,`. Observe why token reading does not preserve empty fields.
10. Explain why a comma regex does not properly parse CSV fields containing commas inside quotation marks.
11. Try an invalid regex and identify where `PatternSyntaxException` occurs.
12. Describe how to handle a delimiter supplied from configuration that must be treated as a literal string.

## 16. Principles for Modern Java

- Treat delimiters as regex, not literal strings by default.
- Use `useDelimiter(String)` for short patterns and `useDelimiter(Pattern)` when reusing a compiled pattern.
- Escape both syntax layers properly: Java string literal and regex.
- Use `Pattern.quote()` when the separator comes from data and needs literal matching.
- Use character classes and quantifiers to describe multiple equivalent separators.
- Use `\\p{javaWhitespace}` if Java-defined whitespace is needed.
- Remember `nextLine()` reads the remainder of the line and does not follow the token delimiter.
- Do not rely on Scanner to preserve empty fields or parse CSV with quotes/escapes.
- Validate regexes from configuration early and avoid patterns with unnecessary backtracking.
- Choose a parser suited to the data grammar instead of forcing one delimiter regex to fit every format.

## References

- [Java SE 25 API – Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html) — `useDelimiter`, token methods, line methods, and delimiter patterns.
- [Java SE 25 API – Pattern](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html) — regex syntax, character classes, `compile()`, and `quote()`.
- [Java SE 25 API – Matcher](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Matcher.html) — how the regex engine searches and matches patterns.
- [Java SE 25 API – String.split](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#split(java.lang.String,int)) — splitting strings by regex and the limit parameter for preserving empty elements.

# Scanner and Tokenizing Text Input

## 1. What Problem Does Scanner Solve?

When a program receives data from the keyboard, a file, a string, or another character source, the raw input is usually a continuous text stream. The application needs to split that stream into meaningful units such as words, integers, floating-point numbers, dates, or individual lines.

`Scanner` is a class in `java.util` that supports reading and parsing a text source into tokens. Scanner uses regular expressions to determine delimiters, recognize tokens, and convert tokens into basic data types.

For example, given the input:

```text
An 28 72.5 true
```

Scanner can sequentially read:

- First token: the string `"An"`.
- Second token: the integer `28`.
- Third token: the floating-point number `72.5`.
- Fourth token: the boolean value `true`.

Scanner does not read only from the keyboard. It can read from `String`, `File`, `Path`, `InputStream`, `Readable`, or other suitable input sources.

`Scanner` was introduced in Java 5 and remains a modern standard API. It is well suited for simply structured text input, command-line tools, small files, and tasks that require flexible token splitting. For very large data streams or high-performance requirements, buffered reading and specialized parsers should be considered.

## 2. Operating Model: Source, Delimiter, and Token

Scanner can be understood through three components:

1. **Source:** where data is read from, such as the keyboard, a string, a file, or a reader.
2. **Delimiter:** the pattern separating tokens, which defaults to whitespace.
3. **Token:** the content located between delimiters.

Diagram:

```text
Nguồn văn bản
"An   28\n72.5 true"
       |
       v
Scanner đọc theo nhu cầu
       |
       v
Delimiter pattern (mặc định: whitespace)
       |
       +------> "An"
       +------> "28"
       +------> "72.5"
       +------> "true"
```

Scanner does not necessarily read and split the entire source upon initialization. It reads on demand when methods such as `hasNext()`, `next()`, `nextInt()`, or `nextLine()` are called.

An important point is that tokenization depends on the delimiter. The same source can be split into different tokens if the delimiter is changed.

## 3. Initializing Scanner from the Keyboard

A common approach in console programs:

```java
import java.util.Scanner;

public class ConsoleInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        System.out.print("Nhap ten: ");
        String name = scanner.next();

        System.out.print("Nhap tuoi: ");
        int age = scanner.nextInt();

        System.out.println(name + " - " + age);
    }
}
```

`System.in` is an `InputStream` representing standard input. Scanner reads data from this stream and parses it into tokens.

The `Scanner(InputStream)` constructor uses the environment's default charset. If console input contains Vietnamese or requires a deterministic encoding, specify the charset explicitly:

```java
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

Scanner scanner = new Scanner(
        new InputStreamReader(System.in, StandardCharsets.UTF_8));
```

Since Java 10, constructors accepting `InputStream` and `Charset` directly are available. When older JDKs must be supported, wrap the stream with `InputStreamReader` as in the example above.

Lifecycle considerations:

- If the program owns the entire lifecycle of `System.in`, it can close the scanner when the program ends.
- If multiple components still need to read `System.in`, do not close the scanner prematurely because closing Scanner also closes the underlying source when the source supports closing.
- In an application where multiple classes read from the console, centralize input ownership in a single component and pass parsed data to other classes.

Do not create multiple independent Scanners reading from `System.in` at the same time; they may read ahead of each other's data due to buffering and make the input stream unpredictable.

## 4. Reading Scanner from String

When data is already in a string, you can create a Scanner directly:

```java
import java.util.Scanner;

public class ScanString {
    public static void main(String[] args) {
        String input = "Java 5 2004";

        Scanner scanner = new Scanner(input);
        try {
            String language = scanner.next();
            int version = scanner.nextInt();
            int year = scanner.nextInt();

            System.out.println(language);
            System.out.println(version);
            System.out.println(year);
        } finally {
            scanner.close();
        }
    }
}
```

Because the source is a String, closing Scanner does not affect external resources, but closing it in `finally` makes the lifecycle explicit and consistent with handling other sources.

Scanner from String is useful when:

- Parsing a configuration line.
- Reading sample data in unit tests.
- Extracting tokens from a string received through an API.
- Validating input format before business processing.

For small data already in memory, the overhead of creating a Scanner is usually acceptable. For a parser processing millions of records, measure performance before choosing Scanner.

## 5. Reading Files with an Explicit Charset

Text in a file is encoded into bytes. When reading, the application needs to decode bytes according to the file's actual charset.

In modern Java, you can use the constructor accepting `Path` and `Charset`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public class ScanFile {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("users.txt");

        try (Scanner scanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                String line = scanner.nextLine();
                System.out.println(line);
            }
        }
    }
}
```

The `Scanner(Path, Charset)` constructor has been available since Java 10. Specifying UTF-8 ensures the program reads the file with a deterministic encoding, avoiding dependence on the environment's default charset.

Another approach is to create a reader with an explicit charset and pass the reader to Scanner:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class ScanFileWithReader {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("users.txt");

        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8);
             Scanner scanner = new Scanner(reader)) {
            while (scanner.hasNextLine()) {
                String line = scanner.nextLine();
                System.out.println(line);
            }
        }
    }
}
```

When Scanner is closed, the source reader is also closed. Declaring both in try-with-resources is still safe because standard readers support repeated closing, though choosing a single owner can make the lifecycle easier to track. The example above declares both to clearly show that both the reader and Scanner belong to the resource scope of the read operation.

## 6. next() and hasNext(): Reading Tokens

Two basic methods:

- `hasNext()`: checks whether another token exists, without consuming the token.
- `next()`: retrieves the next token and consumes it.

```java
Scanner scanner = new Scanner("red green blue");

while (scanner.hasNext()) {
    String token = scanner.next();
    System.out.println(token);
}
scanner.close();
```

Output:

```text
red
green
blue
```

`hasNext()` is useful for checking before calling `next()`, avoiding exceptions when the source is exhausted. However, if the source is interactive input or an unclosed stream, the check call may wait for additional data to determine the next token.

Variants can check tokens by type or pattern, such as `hasNextInt()`, `hasNextDouble()`, and `hasNext(Pattern)`. They help decide how to read without manually splitting strings.

## 7. Reading Tokens Directly into Data Types

Scanner provides methods to convert tokens into data types:

| Method | Return type |
|---|---|
| `next()` | `String` |
| `nextInt()` | `int` |
| `nextLong()` | `long` |
| `nextShort()` | `short` |
| `nextByte()` | `byte` |
| `nextFloat()` | `float` |
| `nextDouble()` | `double` |
| `nextBoolean()` | `boolean` |
| `nextBigInteger()` | `BigInteger` |
| `nextBigDecimal()` | `BigDecimal` |

Example:

```java
Scanner scanner = new Scanner("42 123456789 19.75 true");

int count = scanner.nextInt();
long id = scanner.nextLong();
double price = scanner.nextDouble();
boolean enabled = scanner.nextBoolean();

System.out.println(count);
System.out.println(id);
System.out.println(price);
System.out.println(enabled);
scanner.close();
```

Numeric methods apply Scanner's current locale and radix. Therefore, if data comes from a file or protocol with a fixed format, configure the locale/radix explicitly rather than relying on the environment.

## 8. hasNextInt() and Handling Invalid Data

`hasNextInt()` checks whether the next token can be parsed as an integer in the current radix. If it returns false, the token is not consumed.

```java
Scanner scanner = new Scanner("10 abc 20");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("number=" + value);
    } else {
        String invalid = scanner.next();
        System.out.println("invalid token=" + invalid);
    }
}
scanner.close();
```

Output:

```text
number=10
invalid token=abc
number=20
```

Important point: if `hasNextInt()` returns false and the program keeps calling `hasNextInt()` without consuming the invalid token, the loop will repeatedly inspect the exact same token.

When input is invalid, there must be a concrete policy:

- Consume the invalid token with `next()` and report an error.
- Stop parsing and return an input error.
- Collect invalid tokens into an error list for later handling.
- Use a line-based parser if you need to report line numbers and richer context.

## 9. nextInt() and InputMismatchException

`nextInt()` reads the next token and converts it to int. If the token is invalid or outside the range of int, Scanner throws `InputMismatchException`.

```java
Scanner scanner = new Scanner("12 abc 34");

int first = scanner.nextInt();

try {
    int second = scanner.nextInt();
} catch (java.util.InputMismatchException ex) {
    System.out.println("Token khong phai so nguyen");
    String invalid = scanner.next();
    System.out.println("Bo qua: " + invalid);
}

int third = scanner.nextInt();
System.out.println(first + ", " + third);
scanner.close();
```

When `nextInt()` throws `InputMismatchException`, the offending token is not consumed. Therefore, to continue, the program must skip or handle that token before calling again.

Do not catch exceptions broadly around the entire loop and ignore errors without advancing the token; that approach easily creates an infinite loop or hides invalid data.

## 10. Tokens and Lines Are Two Different Concepts

Scanner provides two reading approaches with different semantics:

- `next()`: reads one token according to the current delimiter.
- `nextLine()`: returns the remainder of the current line and advances to the next line.

Example:

```java
Scanner scanner = new Scanner(
        "An Nguyen 28\nBinh Tran 31");

String firstToken = scanner.next();
String restOfLine = scanner.nextLine();
String secondLine = scanner.nextLine();

System.out.println(firstToken);
System.out.println(restOfLine);
System.out.println(secondLine);
scanner.close();
```

Output:

```text
An
 Nguyen 28
Binh Tran 31
```

After `next()`, the remainder of the first line has not yet been consumed. Consequently, `nextLine()` immediately afterward returns the remainder of that same line, which may be a string starting with whitespace.

This is a common reason why programs appear to "skip" `nextLine()`.

## 11. Common Pitfall When Mixing nextInt() and nextLine()

Suppose the user enters age and then full name:

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Age: ");
int age = scanner.nextInt();

System.out.print("Full name: ");
String fullName = scanner.nextLine();

System.out.println(age + " - " + fullName);
```

After `nextInt()` reads the age number, the newline character remains in the input. `nextLine()` reads the remainder of that line, usually an empty string; thus the program does not wait for the user to enter the name as expected.

There are two common ways to handle this.

**Approach 1: consume the remainder of the line after reading the number**

```java
int age = scanner.nextInt();
scanner.nextLine(); // Bỏ phần còn lại của dòng tuổi.

String fullName = scanner.nextLine();
```

**Approach 2: read everything by line and then parse**

```java
int age = Integer.parseInt(scanner.nextLine().trim());
String fullName = scanner.nextLine();
```

Reading line by line helps control record boundaries and produce clearer error messages. For interactive input, catch `NumberFormatException` and prompt again when data is invalid.

For names or addresses containing spaces, use `nextLine()` for text fields instead of `next()`, because `next()` only returns a single token under the current delimiter.

## 12. Default Delimiter and Whitespace

By default, Scanner uses a delimiter matching whitespace. Thus, one or more spaces, tabs, or newline characters can separate tokens.

```java
Scanner scanner = new Scanner("A   B\tC\nD");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
scanner.close();
```

Output:

```text
A
B
C
D
```

Consecutive whitespace sequences do not produce empty tokens in between. Scanner skips delimiters when searching for the next token.

For data with custom separators such as CSV, semicolons, or commas, configure the delimiter or use a dedicated parser. Do not assume every comma can be split with a simple regex, because real-world CSV has quoting, escaping, and commas inside data fields.

## 13. Changing Delimiters with useDelimiter()

`useDelimiter(String pattern)` changes the token separator pattern. You can pass a regex directly:

```java
Scanner scanner = new Scanner("red,green;blue|yellow");
scanner.useDelimiter("[,;|]");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
scanner.close();
```

The pattern `[,;|]` means one of the characters comma, semicolon, or vertical bar.

You can use a compiled `Pattern`:

```java
import java.util.Scanner;
import java.util.regex.Pattern;

Pattern delimiter = Pattern.compile("[,;|]+");

Scanner scanner = new Scanner("red,,green;blue|||yellow");
scanner.useDelimiter(delimiter);
```

Use `+` to treat consecutive delimiters as a single separator. If you omit `+`, each individual delimiter character is a separate match.

`useDelimiter()` returns the Scanner itself so calls can be chained. Changing the delimiter only affects how tokens are read; it does not change how `nextLine()` reads the remainder of a line.

## 14. Delimiters Are Regex, Not Ordinary Literal Strings

Because a delimiter is a regular expression, special characters must be escaped if meant literally.

Example splitting by semicolon:

```java
Scanner scanner = new Scanner("A;B;C");
scanner.useDelimiter(";");
```

Example splitting by dot `.`:

```java
Scanner scanner = new Scanner("one.two.three");
scanner.useDelimiter("\\.");
```

In regex, a dot means "any character"; `\\.` in a Java string produces the regex `\.`, meaning a literal dot.

Some special characters that commonly need attention: `.`, `*`, `+`, `?`, `|`, `(`, `)`, `[`, `]`, `{`, `}`, `^`, `$`, and backslash.

If the delimiter comes from user input and is intended as a literal string separator, use `Pattern.quote(delimiter)` to avoid accidentally interpreting its contents as regex.

## 15. Using Delimiters to Read Structured Records

Example data using `|` to separate fields:

```text
user-01|Lan|28
user-02|Minh|31
```

You can read line by line and create a Scanner for each record. Complete example:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class PipeRecordReader {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("users.txt");

        try (Scanner fileScanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (fileScanner.hasNextLine()) {
                String line = fileScanner.nextLine();

                try (Scanner row = new Scanner(line)) {
                    row.useDelimiter("\\|");

                    String id = row.next();
                    String name = row.next();
                    int age = row.nextInt();

                    System.out.println(id + " " + name + " " + age);
                }
            }
        }
    }
}
```

This example suits simple formats where the delimiter does not appear inside fields. If a field may contain `|`, quotes, or escapes, define an explicit grammar or use a parser for that format.

In application code, use try-with-resources for the file source scanner and ensure the per-line scanner is closed even if parsing throws an exception. A safer example:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class ValidatedPipeRecordReader {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("users.txt");
        int lineNumber = 0;

        try (Scanner fileScanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (fileScanner.hasNextLine()) {
                String line = fileScanner.nextLine();
                lineNumber++;

                try (Scanner row = new Scanner(line)) {
                    row.useDelimiter("\\|");

                    if (!row.hasNext()) {
                        continue;
                    }

                    String id = row.next();
                    if (!row.hasNext()) {
                        throw new IllegalArgumentException(
                                "Missing name at line " + lineNumber);
                    }
                    String name = row.next();

                    if (!row.hasNextInt()) {
                        throw new IllegalArgumentException(
                                "Invalid age at line " + lineNumber);
                    }

                    int age = row.nextInt();
                    if (row.hasNext()) {
                        throw new IllegalArgumentException(
                                "Unexpected field at line " + lineNumber);
                    }

                    System.out.println(id + " " + name + " " + age);
                }
            }
        }
    }
}
```

## 16. Locale Affects Number Parsing

Scanner uses locale to recognize number formats. Decimal separators and grouping separators can differ across locales.

```java
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("1.234,50");
scanner.useLocale(Locale.GERMANY);

double amount = scanner.nextDouble();
System.out.println(amount);
scanner.close();
```

In the Germany locale, a comma is the decimal separator and a dot is commonly the grouping separator. If data was generated under a different locale, configure the proper locale before reading numbers.

For data-exchange files or protocols, do not rely on the machine's default locale. Specify the number format and locale explicitly on both the producing and reading sides.

The example uses `double` only to illustrate parsing. For money or calculations requiring exact decimals, consider `nextBigDecimal()` to avoid binary representation errors of `double`.

You can inspect the current locale with `locale()` and change it with `useLocale(Locale)`.

## 17. Radix When Reading Integers

By default, Scanner reads integers in radix 10. You can change the radix:

```java
Scanner scanner = new Scanner("1010 FF");
scanner.useRadix(16);

int first = scanner.nextInt();
int second = scanner.nextInt();

System.out.println(first);  // 4112 (0x1010)
System.out.println(second); // 255
scanner.close();
```

With radix 16, the token `1010` has the value 4112 in hexadecimal; `FF` has the value 255.

You can specify the radix for an individual read using the overload:

```java
Scanner scanner = new Scanner("1010 FF");

int binary = scanner.nextInt(2);
int hexadecimal = scanner.nextInt(16);

System.out.println(binary);      // 10
System.out.println(hexadecimal); // 255
scanner.close();
```

`useRadix()` changes the default radix for subsequent integer operations. The overload accepting a radix allows each token to use its own base. The radix must be within the range supported by Java, from `Character.MIN_RADIX` to `Character.MAX_RADIX`.

## 18. hasNext(Pattern) and next(Pattern)

Scanner can check the next token against a regex:

```java
import java.util.Scanner;
import java.util.regex.Pattern;

Pattern codePattern = Pattern.compile("[A-Z]{2}-[0-9]{4}");

Scanner scanner = new Scanner("AB-1234 invalid CD-5678");

while (scanner.hasNext()) {
    if (scanner.hasNext(codePattern)) {
        String code = scanner.next(codePattern);
        System.out.println("valid=" + code);
    } else {
        System.out.println("invalid=" + scanner.next());
    }
}
scanner.close();
```

`hasNext(pattern)` checks whether the next token matches the pattern without consuming it. `next(pattern)` reads the token if it matches; otherwise, it throws `InputMismatchException` and the token is not consumed.

This pattern is useful when tokens have a simple grammar such as order codes, postal codes, or identifiers. For complex multi-line grammars or detailed character-position error reporting, a dedicated parser is usually more appropriate.

## 19. nextLine(), hasNextLine(), and Reading by Line

When data is structured line by line, you can use:

- `hasNextLine()`: checks whether another line of input exists.
- `nextLine()`: returns the remainder of the current line, excluding the line-termination character(s).

```java
Scanner scanner = new Scanner(
        "first line\nsecond line\nthird line");

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    System.out.println("[" + line + "]");
}
scanner.close();
```

Reading line by line is appropriate when each line is a record or when you want to control the parsing of each line yourself.

If each line has multiple fields, you can read the line and then use a parser or a second Scanner on the String. This approach associates error messages with line numbers and avoids confusing tokens with lines.

## 20. findInLine(), findWithinHorizon(), and skip()

Beyond the token model, Scanner also has operations to search for patterns within an input region:

- `findInLine(pattern)`: searches for the pattern in the remainder of the current line.
- `findWithinHorizon(pattern, horizon)`: searches for the pattern within a character limit; a horizon of 0 means no horizon limit.
- `skip(pattern)`: skips the next portion of input if it matches the pattern at the current position.

Example finding a code within a line:

```java
Scanner scanner = new Scanner("Order: AB-1234 status: ready");

String orderCode = scanner.findInLine("[A-Z]{2}-[0-9]{4}");
System.out.println(orderCode); // AB-1234

scanner.close();
```

These methods are useful when the source has free-form text mixed with fields to extract. They have different input-consumption semantics from `next()`; carefully review the current position and search scope to avoid skipping unwanted data.

## 21. Error Handling and Scanner State

Some common errors:

| Exception/API | Cause |
|---|---|
| `NoSuchElementException` | Calling `next()`, `nextInt()`, or `nextLine()` when no element/line remains |
| `InputMismatchException` | The next token does not match the requested type or pattern |
| `IllegalStateException` | Using Scanner after it has been closed |
| `ioException()` | Returns the last IOException thrown while reading the underlying source, if any |

Scanner can treat an IOException from the source as end of input during scanning; therefore, when you need to distinguish normal EOF from an I/O error, check `ioException()` after reading finishes.

Example:

```java
import java.io.IOException;
import java.util.Scanner;

public final class ReadFailureCheck {
    private static void process(String line) {
        System.out.println(line);
    }

    public static void read(Readable readable) {
        Scanner scanner = new Scanner(readable);

        try {
            while (scanner.hasNextLine()) {
                process(scanner.nextLine());
            }

            IOException failure = scanner.ioException();
            if (failure != null) {
                throw new IllegalStateException(
                        "Cannot read input", failure);
            }
        } finally {
            scanner.close();
        }
    }
}
```

If Scanner is created from a String source, I/O errors are usually not a concern. With files, sockets, or custom readers, clearly decide how to handle errors and source lifecycle.

## 22. Scanner Is Not Thread-Safe

Scanner is not designed for concurrent calls by multiple threads on the same instance. If multiple threads read from one Scanner simultaneously, they may race to consume tokens and make data ordering nondeterministic relative to application intent.

Good organization approaches:

- Have one thread own the Scanner and distribute read records to other workers.
- Use a separate Scanner for each independent source.
- If sharing an instance is unavoidable, synchronize all related read operations with a common lock, though this should usually be avoided because reading can block.

Do not confuse a thread-safe underlying source with Scanner itself being thread-safe. Scanner maintains internal state such as delimiter, locale, token position, and buffer; this state needs a clear owner.

## 23. Performance and When Not to Use Scanner

Scanner is convenient because it integrates tokenization, regex, and number parsing. In return, it incurs pattern-processing and type-conversion overhead.

Consider choices according to workload:

| Need | Suitable choice |
|---|---|
| Reading interactive console input | Scanner |
| Parsing strings or small files into tokens | Scanner |
| Reading large files line by line with a custom parser | BufferedReader or Files.newBufferedReader |
| Parsing formats with complex grammars | Dedicated parser |
| Reading CSV with quoting/escaping | Dedicated CSV parser |
| Reading byte/binary protocols | InputStream/DataInputStream or ByteBuffer depending on format |
| High-speed data processing | Buffered reading and an optimized parser, after benchmarking |

Scanner is not an obsolete API; it still has a clear place for simple text parsing. However, it should not be used by default for every format or large data stream.

If a delimiter regex is complex and input is untrusted, limit input size and avoid patterns that can cause excessive backtracking. An expensive regex can slow parsing down significantly.

## 24. Comprehensive Example: Reading a List of Scores with Validation

Example reading floating-point numbers, skipping invalid tokens, and ending when input is exhausted:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Scanner;

public final class ScoreReader {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);
        scanner.useLocale(Locale.US);

        List<Double> scores = new ArrayList<Double>();

        System.out.println("Nhap diem, token khong hop le se bi bo qua:");

        while (scanner.hasNext()) {
            if (scanner.hasNextDouble()) {
                scores.add(scanner.nextDouble());
            } else {
                String invalid = scanner.next();
                System.out.println("Bo qua token: " + invalid);
            }
        }

        double total = 0.0;
        for (Double score : scores) {
            total += score;
        }

        if (!scores.isEmpty()) {
            System.out.println("Count = " + scores.size());
            System.out.println("Average = " + total / scores.size());
        }

        // Không đóng System.in nếu ứng dụng còn thành phần khác cần đọc.
    }
}
```

This example uses the US locale so the decimal point has a clear meaning. The loop always consumes each token whether valid or not, avoiding getting stuck on an invalid token.

In a real application, define how input terminates, limit the number of scores, and handle IOException if the source is not System.in.

## 25. Common Mistakes

| Error | Consequence | Remedy |
|---|---|---|
| Mixing `nextInt()` then `nextLine()` without consuming the rest of the line | Receives an unexpected empty string | Call nextLine to discard the remainder or read line by line and parse |
| `hasNextInt()` is false without consuming the token | Loop repeats indefinitely on the same token | Skip the invalid token or stop and report an error |
| Calling `next()` without checking EOF | NoSuchElementException | Check hasNext first |
| Assuming delimiter is a literal string | Regex may split incorrectly | Escape characters or use Pattern.quote |
| Using Scanner for complex CSV | Breaks fields containing quotes/escapes/delimiters | Use a CSV parser |
| Not configuring locale for fixed numeric data | Decimal/grouping separators do not match | Use useLocale explicitly |
| Using default radix for hex/binary numbers | Mis-parsing or InputMismatchException | Use useRadix or the nextInt(radix) overload |
| Closing Scanner on System.in too early | Other components cannot read input | Designate one owner for System.in |
| Not specifying charset when reading files | Results depend on the environment | Use Path/Reader with an explicit Charset |
| Sharing Scanner across multiple threads | Tokens are consumed competitively | One thread owns it or synchronize explicitly |
| Not checking ioException() | Confusing I/O errors with EOF | Check after scanning sources that may fail |
| Using complex delimiter regex with untrusted input | Parsing consumes high CPU | Limit input and design safe patterns |

## 26. Practice Exercises

**Scenario:** Build a command-line tool that reads a list of users from the console and a file. Each record consists of an ID, a name, and an age; the data may contain invalid tokens or configurable delimiters.

### Exercise A — Basic Tokens

1. Create a Scanner from a String containing a name, age, and status.
2. Read using next(), nextInt(), and nextBoolean().
3. Check hasNext before each read.
4. Try adding invalid tokens.
5. Explain when Scanner consumes a token.

### Exercise B — Tokens and Lines

1. Read an integer using nextInt().
2. Call nextLine() and observe the remainder of the line.
3. Fix it by consuming the newline or reading everything by line.
4. Enter a name containing spaces.
5. Choose the model suited to real data.

### Exercise C — Regex Delimiters

1. Split a string by commas, semicolons, and pipes.
2. Try a literal dot as the delimiter.
3. Use Pattern.quote with a user-supplied delimiter.
4. Test consecutive repeated delimiters.
5. Explain the limitations when data contains quoting/escaping.

### Exercise D — Locale and Radix

1. Read decimal numbers using Locale.US.
2. Read numbers using Locale.GERMANY.
3. Read integer tokens in radix 2 and radix 16.
4. Test invalid tokens and handle InputMismatchException.
5. Inspect results when changing locale/radix.

### Exercise E — Reading Files and Managing Resources

1. Create a multi-line UTF-8 file.
2. Read it using Scanner(Path, Charset).
3. Parse each line into fields.
4. Validate and report errors with line numbers.
5. Ensure Scanner/Reader is closed and check ioException when needed.

**Completion criteria:** explain source/delimiter/token, distinguish next from nextLine, handle invalid tokens without causing infinite loops, configure delimiter/locale/radix, and manage source charset/lifecycle.

## 27. Key Takeaways

- Scanner reads a text source and extracts tokens based on a regex delimiter; the default delimiter is whitespace.
- `hasNext()` checks for a token without consuming it; `next()` reads and consumes the token.
- Methods such as `nextInt()`, `nextDouble()`, and `nextBoolean()` convert tokens to the corresponding types; invalid tokens can cause InputMismatchException.
- After InputMismatchException, the offending token has not been consumed; skip or handle the token before retrying.
- `nextLine()` reads the remainder of the line, which is not equivalent to `next()`; watch for the remaining newline after nextInt/next.
- `useDelimiter()` accepts a regex; escape special characters or use Pattern.quote when a literal delimiter is needed.
- Locale affects number parsing; radix affects integer parsing. Configure them explicitly when the data format is specified.
- Use an explicit charset when reading files so results do not depend on the environment.
- Scanner closes its underlying source when Scanner is closed; do not close System.in if other components still need to use it.
- Scanner is not thread-safe; a single thread should own each instance.
- `ioException()` helps distinguish the last I/O error from end of input.
- Scanner suits simple text input; complex CSV, binary protocols, or very large files may require specialized parsers/readers.

### Standard References

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html)
- [Java SE API — Pattern](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html)
- [Java SE API — Files.newBufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#newBufferedReader(java.nio.file.Path,java.nio.charset.Charset))
- [Java SE API — StandardCharsets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [Java SE API — InputMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/InputMismatchException.html)

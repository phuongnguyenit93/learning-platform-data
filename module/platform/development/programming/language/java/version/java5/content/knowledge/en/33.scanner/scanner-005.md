# next, hasNext, and Typed Numeric Readers

## 1. Scanner Reads Data by Token

`java.util.Scanner` is a standard API since Java 5 for reading data from an `InputStream`, `Readable`, file, or string. Scanner divides data into tokens according to a delimiter and provides methods to read tokens and convert them into data types.

Commonly used operations:

- `next()` gets the next token as a `String`.
- `hasNext()` checks whether there is a next token.
- `nextInt()`, `nextLong()`, `nextDouble()`, and similar methods read a token and convert it to a numeric type.
- `hasNextInt()`, `hasNextLong()`, `hasNextDouble()` check whether the next token can be converted without consuming the token.
- `nextLine()` reads the remainder of the current line.
- `useDelimiter()` changes the token-splitting rule.

Scanner remains useful for command-line programs, small input data, administrative tools, and scenarios requiring token reading with type conversion. For large files or processing paths requiring high throughput, Scanner's regex parsing and flexible conversion can introduce overhead; benchmark and consider `BufferedReader` with a specialized parser where appropriate.

This lesson belongs to the **Scanner** chapter of module `JAVA_VERSION_JAVA5`. The module focuses on Java 5 APIs that are still used in modern Java. The content explains how to read tokens, validate data before conversion, read numbers by radix and locale, handle EOF, recover after invalid data, and manage resources.

## 2. Tokens, Delimiters, and Text Lines

By default, Scanner uses whitespace as its delimiter. Whitespace can include spaces, tabs, and newline characters.

Given the data:

```text
42 Alice Nguyen
18 Bob Tran
```

The statements:

```java
Scanner scanner = new Scanner(input);

int age = scanner.nextInt();
String firstName = scanner.next();

int nextAge = scanner.nextInt();
String nextFirstName = scanner.next();
```

read by token, not line by line. After `nextInt()`, Scanner is right after the numeric token; `next()` continues by taking the next token.

For the input string `42 Alice Nguyen`, the tokens are `42`, `Alice`, `Nguyen`. `next()` does not know that `Alice Nguyen` might be a full name; it simply retrieves tokens according to the delimiter.

### 2.1. Changing the Delimiter

You can use `useDelimiter(String)` to specify a separating regex:

```java
Scanner scanner = new Scanner("red,green,blue");
scanner.useDelimiter(",");

while (scanner.hasNext()) {
    String color = scanner.next();
    System.out.println(color);
}
```

A delimiter is a regular expression, not always a literal string. If the delimiter contains characters with special meaning in regex, escape them properly.

Example reading fields separated by commas with surrounding spaces:

```java
Scanner scanner = new Scanner("alpha, beta, gamma");
scanner.useDelimiter("\\s*,\\s*");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
```

`useDelimiter` affects token operations such as `next()` and `hasNext()`. It does not turn `nextLine()` into a token-reading operation; `nextLine()` still operates along line boundaries.

### 2.2. Scanner Is Not a Full CSV Parser

A simple comma regex is only suitable for simply separated data. Real-world CSV can contain:

- Fields enclosed in quotation marks.
- Commas inside quoted fields.
- Escaped quotation marks.
- Fields containing newlines.
- Varying encoding and line rules.

For example, `name,description` with description `"cache, distributed"` cannot be parsed properly using only `useDelimiter(",")`. When handling real-world CSV, use a CSV library that supports quoting/escaping rules instead of extending Scanner regexes yourself.

## 3. next() and hasNext()

### 3.1. next() Consumes One Token

`next()` returns the next token and advances the read position past that token.

```java
Scanner scanner = new Scanner("java concurrency");

String first = scanner.next();  // "java"
String second = scanner.next(); // "concurrency"
```

If no token remains, `next()` throws `NoSuchElementException`. If Scanner has been closed, the operation throws `IllegalStateException`.

### 3.2. hasNext() Checks Without Consuming the Token

`hasNext()` returns `true` if a next token exists and `false` if input is exhausted.

```java
Scanner scanner = new Scanner("one two three");

while (scanner.hasNext()) {
    String token = scanner.next();
    System.out.println(token);
}
```

`hasNext()` does not consume the token. Thus, you can call it to check before calling `next()`.

However, with interactive input or an unclosed stream, `hasNext()` may have to wait for data to arrive. Do not treat `hasNext()` as an instant, non-blocking check. When reading from `System.in`, it typically waits for the user to type more or send EOF.

### 3.3. hasNext() Does Not Check Data Types

`hasNext()` only confirms a token remains. It does not guarantee the token can be converted to a number:

```java
Scanner scanner = new Scanner("123 hello");

System.out.println(scanner.hasNext()); // true
System.out.println(scanner.nextInt()); // 123
System.out.println(scanner.hasNext()); // true
```

After token `123`, token `hello` still exists so `hasNext()` returns `true`. If `nextInt()` is called at that point, Scanner throws `InputMismatchException`.

When the expected data type is known, use `hasNextInt()`, `hasNextLong()`, `hasNextDouble()`, or the corresponding check method instead of only `hasNext()`.

## 4. Reading Numeric Types with nextInt and Related Methods

Scanner provides methods to read tokens as numeric types:

| Method | Return type | Check method |
| --- | --- | --- |
| `nextByte()` | `byte` | `hasNextByte()` |
| `nextShort()` | `short` | `hasNextShort()` |
| `nextInt()` | `int` | `hasNextInt()` |
| `nextLong()` | `long` | `hasNextLong()` |
| `nextFloat()` | `float` | `hasNextFloat()` |
| `nextDouble()` | `double` | `hasNextDouble()` |
| `nextBigInteger()` | `BigInteger` | `hasNextBigInteger()` |
| `nextBigDecimal()` | `BigDecimal` | `hasNextBigDecimal()` |

Each `next...` method takes the next token and converts it according to the rules of the data type, radix, or locale currently in effect.

Example:

```java
Scanner scanner = new Scanner("25 9000000000 3.75");

int count = scanner.nextInt();
long total = scanner.nextLong();
double ratio = scanner.nextDouble();
```

Scanner also has `nextBoolean()` and `hasNextBoolean()` for reading boolean values. This method accepts tokens representing `true` or `false` per the API rules; other tokens are not treated as false and instead cause `InputMismatchException` when `nextBoolean()` is called.

### 4.1. Checking Before Reading

When input data may be invalid, checking beforehand avoids exceptions in the normal case:

```java
Scanner scanner = new Scanner("18 twenty 30");

if (scanner.hasNextInt()) {
    int first = scanner.nextInt();
    System.out.println(first);
}

if (scanner.hasNextInt()) {
    int second = scanner.nextInt();
    System.out.println(second);
} else if (scanner.hasNext()) {
    String invalid = scanner.next();
    System.out.println("Invalid token: " + invalid);
}

if (scanner.hasNextInt()) {
    int third = scanner.nextInt();
    System.out.println(third);
}
```

`hasNextInt()` does not consume the token. When the current token is invalid, decide how to handle it: discard the token with `next()`, report an error, prompt again, or stop. If you simply repeat `hasNextInt()` without consuming the invalid token, the loop will check the exact same token forever.

### 4.2. Checking Does Not Replace Exception Handling

Between `hasNextInt()` and `nextInt()`, input can change if multiple threads access Scanner concurrently; Scanner is not thread-safe. In addition, the input source state can raise errors. In high-reliability code, still handle exceptions according to the API contract.

Usually, one thread should own Scanner and perform both the check and the read within the same control flow.

## 5. InputMismatchException and Recovery

`nextInt()` throws `InputMismatchException` when the next token cannot be converted to `int`, for example when the token contains letters or a number outside the `int` range.

An important detail: when `nextInt()` throws `InputMismatchException`, the offending token **is not consumed**. If you keep calling `nextInt()` without handling the token, the error repeats.

Recovery example:

```java
Scanner scanner = new Scanner("12 abc 34");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("value=" + value);
    } else {
        String invalid = scanner.next();
        System.out.println("skip invalid token=" + invalid);
    }
}
```

Processing flow:

1. `hasNext()` confirms a token remains.
2. `hasNextInt()` checks the current token.
3. If valid, `nextInt()` consumes and converts it.
4. If invalid, `next()` consumes the bad token so the loop progresses.

Do not catch `InputMismatchException` and ignore it without consuming the token. Define a clear policy: discard the token, prompt again, record the error, or stop processing.

### 5.1. Distinguishing Main Exceptions

| Exception | Situation |
| --- | --- |
| `InputMismatchException` | A token exists but cannot be converted under the requested type/radix/locale |
| `NoSuchElementException` | No token or line remains to read |
| `IllegalStateException` | Scanner has already been closed |
| `IllegalArgumentException` | An argument such as radix or pattern is invalid |

`InputMismatchException` is a subclass of `NoSuchElementException`, so when catching exceptions in order, catch the specific class before the parent class if different handling is needed.

## 6. Reading Numbers by Radix

Integer methods have overloads accepting a radix:

- `nextInt(int radix)`.
- `nextLong(int radix)`.
- `nextShort(int radix)`.
- `nextByte(int radix)`.
- The corresponding `hasNext...` methods also have radix overloads.

Radix is the base of a number's representation. Scanner supports radices from `Character.MIN_RADIX` to `Character.MAX_RADIX`, i.e., from 2 to 36.

Example reading hexadecimal:

```java
Scanner scanner = new Scanner("FF 10");

int first = scanner.nextInt(16);  // 255
int second = scanner.nextInt(16); // 16
```

You can set Scanner's default radix with `useRadix()`:

```java
Scanner scanner = new Scanner("1010 1111");
scanner.useRadix(2);

int first = scanner.nextInt();  // 10
int second = scanner.nextInt(); // 15
```

`radix()` returns the current radix. If unconfigured, the default radix is 10.

Using an explicit radix makes code easier to read when data follows a specific base convention. Do not change the radix mid-stream without making each field's format clear.

## 7. Locale and Number Parsing

Scanner uses locale to interpret number representations with thousands grouping separators or decimal separators. The default locale comes from the JVM environment, so the same string can be interpreted differently when run on machines with different locales.

You can specify the locale:

```java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Scanner;

Scanner us = new Scanner("1,234.50");
us.useLocale(Locale.US);

BigDecimal usAmount = us.nextBigDecimal();

Scanner germany = new Scanner("1.234,50");
germany.useLocale(Locale.GERMANY);

BigDecimal germanAmount = germany.nextBigDecimal();
```

In the example:

- `Locale.US` uses a comma for grouping and a dot for decimals.
- `Locale.GERMANY` uses a dot for grouping and a comma for decimals.
- Both tokens are converted into `BigDecimal` with the corresponding decimal values.

### 7.1. Set the Locale Before Reading

Locale affects number-parsing rules. Call `useLocale()` before `hasNextDouble()`, `nextDouble()`, or `nextBigDecimal()` operations.

Example:

```java
Scanner scanner = new Scanner("12,75");
scanner.useLocale(Locale.GERMANY);

if (scanner.hasNextDouble()) {
    double value = scanner.nextDouble();
}
```

If no locale is specified, Scanner uses the default locale. This can cause bugs that are hard to reproduce between developer machines, CI, and production. For protocol input, fixed-format files, or machine-readable data, specify the locale rather than relying on the default locale.

### 7.2. Use BigDecimal for Decimal Values Requiring Exactness

`nextFloat()` and `nextDouble()` produce binary floating-point values. They suit scientific calculations or quantities where representation error is acceptable.

For currency, measurements requiring exact decimal rules, or financial data, consider `nextBigDecimal()`:

```java
Scanner scanner = new Scanner("1250.30");
scanner.useLocale(Locale.US);

BigDecimal amount = scanner.nextBigDecimal();
```

`BigDecimal` preserves the exact decimal representation of the parsed token. During subsequent calculations, still specify scale and rounding mode appropriate to business rules.

## 8. How Does nextLine Differ from next?

`next()` reads one token according to the delimiter. `nextLine()` reads the remainder of the current line up to the line-termination character(s) and returns that line's content, excluding the line separator.

Example:

```java
Scanner scanner = new Scanner("Ada Lovelace\nGrace Hopper");

String first = scanner.nextLine();
String second = scanner.nextLine();
```

`first` is `Ada Lovelace`; `second` is `Grace Hopper`.

### 8.1. Common Pitfall When Mixing nextInt and nextLine

Consider the input:

```text
25
Ada Lovelace
```

The following code often surprises beginners:

```java
Scanner scanner = new Scanner(input);

int age = scanner.nextInt();
String name = scanner.nextLine();
```

`nextInt()` only consumes token `25`, not the rest of the line. Immediately after the token is a newline, so `nextLine()` reads the remainder of the current line and usually returns an empty string. It does not automatically jump to the next line.

How to handle when you want to read the next line:

```java
int age = scanner.nextInt();
scanner.nextLine(); // Tiêu thụ phần còn lại của dòng chứa số.
String name = scanner.nextLine();
```

If input can contain spaces or multi-word text fields, consider reading each line with `nextLine()` and parsing each line separately. That makes record boundaries clearer.

### 8.2. hasNextLine and EOF

`hasNextLine()` checks whether a line remains to read; `nextLine()` reads the next line. An empty line is still a valid line, so `nextLine()` can return an empty string without being at EOF.

Distinguish:

- `hasNext()` checks whether a token remains under the delimiter.
- `hasNextLine()` checks whether a line remains.
- `next()` retrieves a token.
- `nextLine()` retrieves the remainder of the line.

Both `hasNextLine()` and `hasNext()` can wait for more data when the source has not ended, such as a terminal waiting for user input.

## 9. Validated Interactive Input Pattern

Example program requiring age to be a positive integer. If the token is invalid, the program consumes that token and prompts again:

```java
import java.util.Scanner;

public class ReadIntegerDemo {

    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);
        int age = -1;

        while (age <= 0) {
            System.out.print("Enter age (positive integer): ");

            if (!scanner.hasNext()) {
                System.out.println("No more input.");
                return;
            }

            if (scanner.hasNextInt()) {
                int candidate = scanner.nextInt();

                if (candidate > 0) {
                    age = candidate;
                } else {
                    System.out.println("Age must be positive.");
                }
            } else {
                String invalid = scanner.next();
                System.out.println("Invalid integer: " + invalid);
            }
        }

        scanner.nextLine(); // Bỏ phần còn lại của dòng chứa tuổi.
        System.out.print("Enter full name: ");

        if (!scanner.hasNextLine()) {
            System.out.println("Name is missing.");
            return;
        }

        String name = scanner.nextLine();
        System.out.println("age=" + age + ", name=" + name);

        // Không đóng scanner vì chương trình không sở hữu System.in.
    }
}
```

This loop handles both EOF and invalid tokens. `hasNext()` may block while waiting for the user to type, which is normal behavior for interactive input.

In large applications, one component should own `System.in` and be responsible for closing or keeping it for the application lifecycle. Do not create multiple independent Scanners reading the same `System.in`, because they may read ahead of each other's data.

## 10. Reading Files and Resource Management

Scanner can read files with a specified charset:

```java
import java.io.File;
import java.io.FileNotFoundException;
import java.util.Scanner;

public class ReadFileDemo {

    public static void main(String[] args) throws FileNotFoundException {
        Scanner scanner = null;

        try {
            scanner = new Scanner(
                    new File("numbers.txt"),
                    "UTF-8"
            );

            while (scanner.hasNext()) {
                if (scanner.hasNextInt()) {
                    int value = scanner.nextInt();
                    System.out.println(value);
                } else {
                    String invalid = scanner.next();
                    System.out.println("skip=" + invalid);
                }
            }

            if (scanner.ioException() != null) {
                System.err.println(
                    "Read failed: " + scanner.ioException()
                );
            }
        } finally {
            if (scanner != null) {
                scanner.close();
            }
        }
    }
}
```

The `try/finally` form is used to preserve Java 5 compatibility. `try-with-resources` was only added in Java 7 and is therefore not used in examples required to run on Java 5.

### 10.1. Scanner Closes the Input Source

When `close()` is called, Scanner closes the underlying source if that source implements `Closeable`. Therefore:

- Close a Scanner reading a file when finished.
- Do not close a Scanner wrapping `System.in` if the application or another component still needs to read from standard input.
- Do not create multiple Scanners co-owning a single stream.
- Clearly determine which component is responsible for the source's lifecycle.

After closing, subsequent read operations will throw `IllegalStateException`.

### 10.2. Checking I/O Errors

Scanner can catch and store an `IOException` raised from the read source instead of throwing it directly during scanning. `ioException()` returns the last IOException recorded by Scanner, or `null` if no error was recorded.

If you need to distinguish normal EOF from a file-read error, check `ioException()` after scanning. Do not rely solely on `hasNext()` returning `false` to conclude the file was read successfully.

## 11. Is Scanner Thread-Safe?

`Scanner` is not thread-safe. Do not share one instance across multiple threads reading concurrently without external synchronization.

Having multiple threads call `hasNext()` and `nextInt()` together can make token consumption order nondeterministic relative to application logic. Even if individual calls are synchronized, the check-then-read pair must still be protected as one operation region if consistency must be preserved.

A simple design is usually:

- One thread owns Scanner.
- That thread reads and validates input.
- Convert parsed data into immutable objects or messages.
- Place objects/messages onto a queue for other workers to process.

This approach separates sequential source reading from parallel processing while avoiding contention on the same Scanner.

## 12. When Is Scanner Not the Right Choice?

Scanner is convenient, but not the fastest parser for every kind of data.

| Situation | Approach |
| --- | --- |
| Reading commands or small interactive input | Scanner is easy to use because it has `hasNext...` and type conversions |
| Reading small text files with simple tokens | Scanner can be sufficiently clear |
| Reading large files with millions of lines | Benchmark; consider `BufferedReader` and a line-based parser |
| Protocols with complex delimiters and escaping | Use a grammar-based parser or specialized library |
| CSV with quotes, escapes, and newlines in fields | Use a full CSV parser |
| Multiple threads needing to process data in parallel | One thread reads, parses into messages, and distributes via queue |
| Encoding control needed | Specify charset explicitly when creating Scanner |

Scanner uses regex to split and recognize tokens. This is convenient but can cost more CPU and allocations than a specialized parser. Measure on actual data, charset, record size, and target JDK before optimizing.

## 13. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using `hasNext()` to check if a token is a number | `hasNext()` only checks if a token remains | Use `hasNextInt()` or the appropriate method |
| Calling `nextInt()` without checking untrusted input | May receive `InputMismatchException` | Check beforehand or catch and handle the exception |
| Catching mismatch without consuming the bad token | Infinite loop repeating the same error | Use `next()` to discard the token or stop |
| Thinking `hasNext()` does not block | Interactive input can make the caller wait | Design timeouts at the source or protocol layer |
| Mixing `nextInt()` with `nextLine()` without handling newline | Receives an unexpected empty string | Consume the remainder of the line or read line by line |
| Relying on default locale | Number parsing varies across environments | Call `useLocale()` explicitly |
| Using a radix that does not match input format | Wrong parse or mismatch | Specify radix and document the convention |
| Using `double` for currency | Binary floating-point inaccuracy | Use `BigDecimal` |
| Using a comma delimiter to read full CSV | Fails when fields have quotes or embedded commas | Use a CSV parser |
| Closing Scanner wrapping `System.in` too early | Other components cannot read standard input | Manage stream ownership |
| Not checking `ioException()` when reading critical files | Confusing an I/O error with EOF | Check for errors after scanning |
| Sharing Scanner across multiple threads | Tokens consumed out of expected order | One thread owns it and distributes parsed data |
| Using Scanner on a large hot path without measuring | Regex and conversions can add overhead | Benchmark, consider a specialized parser |

## 14. Scanner Usage Checklist

Before putting data-reading code into an application, determine:

1. Is the source `System.in`, a file, a String, or another `Readable`?
2. Is data split by token or by line?
3. Does the default delimiter match the input format?
4. Does a charset need to be specified when reading a byte stream?
5. Is the number locale explicitly specified?
6. Is the integer radix 10 or another base?
7. Should invalid data be skipped, re-prompted, or stop the program?
8. Is the remaining token handled after `InputMismatchException`?
9. Are `next()`/`nextInt()` mixed with `nextLine()`?
10. Which component owns and closes Scanner?
11. Does `ioException()` need to be checked after reading a file?
12. Do multiple threads access the same Scanner?
13. Is the input CSV or a complex grammar requiring a dedicated parser?
14. Is the data volume large enough to require performance benchmarking?

## 15. Self-Check Exercises

1. How does `next()` differ from `nextLine()`?
2. Does `hasNext()` consume a token?
3. Can `hasNext()` block when reading from `System.in`?
4. Why can `hasNext()` not replace `hasNextInt()`?
5. When `nextInt()` throws `InputMismatchException`, is the bad token consumed?
6. How do you make a loop skip non-numeric tokens while still advancing?
7. What is a radix and what radix range does Scanner support?
8. How does `useRadix(16)` affect `nextInt()`?
9. Why should `useLocale()` be called before parsing numbers?
10. When should `nextBigDecimal()` be used instead of `nextDouble()`?
11. Why does `nextInt()` followed by `nextLine()` often return an empty string?
12. How does `hasNextLine()` differ from `hasNext()`?
13. Why should you not close a Scanner wrapping `System.in` in a shared component?
14. What situation does `Scanner.ioException()` help distinguish?
15. Why is Scanner not a good choice for all large files or complex CSV?
16. What organization pattern fits when multiple workers need to process sequentially read data?

**Suggested answers:**

1. `next()` reads one token under the delimiter; `nextLine()` reads the remainder of the line.
2. No, it only checks.
3. Yes, if the source has not yet provided enough data or ended.
4. Because `hasNext()` does not check whether the token can be converted to a number.
5. No, the mismatching token remains.
6. Use `hasNextInt()`; if false, call `next()` to consume the token.
7. Radix is the number base; Scanner supports 2 through 36.
8. `nextInt()` uses the current radix to interpret the token.
9. Locale determines grouping separators and decimal separators when parsing.
10. When exact decimal representation is needed, such as currency or financial data.
11. `nextInt()` stops after the token, while the newline still belongs to the remainder of the line.
12. `hasNextLine()` checks for a line; `hasNext()` checks for a token under the delimiter.
13. Because `close()` can close `System.in` itself.
14. An I/O error recorded by Scanner while reading the source.
15. Because Scanner uses regex and CSV has complex quote/escape rules.
16. One thread reads and parses, then sends parsed messages through a queue to workers.

## 16. References

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): tokens, delimiters, locale, radix, `hasNext...`, and `next...` methods.
- [Java SE API — InputMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/InputMismatchException.html): error when a token cannot be converted.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): exact decimal numbers for business logic requiring decimal rules.
- [Java SE API — BufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): line-by-line text reading option.
- [Java SE API — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): locale conventions when formatting and parsing data.

**Key takeaway:** `hasNext()` checks whether a token remains, `next()` consumes a token, and `hasNextInt()` checks whether the next token can be converted to a number without consuming it. When parsing untrusted input, handle invalid tokens so the loop progresses; set locale and radix per the data format; clearly understand the difference between tokens and lines; manage input source ownership and check `ioException()` when file reading requires reliability. Scanner remains a current API, but choose a parser suited to the data size and grammar.

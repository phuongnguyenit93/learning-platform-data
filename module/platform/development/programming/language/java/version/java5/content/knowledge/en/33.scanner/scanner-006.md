# Distinguishing nextLine from Token Reading

## 1. Scanner Has Two Ways of Viewing Input Data

`java.util.Scanner` reads data from a source such as the console, a file, a string, or a `Readable`. It can divide input into **tokens** by a delimiter or read **the remainder of a line**. These two reading approaches have different rules for advancing position:

- `next()` gets the next token after skipping delimiters.
- `nextInt()`, `nextDouble()`, and corresponding typed methods get the next token and convert it to a data type.
- `nextLine()` returns the remainder of the current line, excluding the line-termination character(s), then advances to the next line.

The most common confusion is calling `nextInt()` and then calling `nextLine()` to read a name. If a newline follows the integer, the first `nextLine()` call only retrieves the remainder of the line containing the integer, usually an empty string. The name on the following line has not been read yet.

To use Scanner properly, determine whether the input is a stream of whitespace/delimiter-separated tokens or line-based records. Do not mix the two reading approaches arbitrarily.

## 2. How Do Tokens and Lines Differ?

| API | Reading unit | How delimiters are handled |
| --- | --- | --- |
| `next()` | One token | Skips leading delimiters, reads up to the next delimiter |
| `nextInt()` / `nextDouble()` | One token parsed into a number | Uses delimiter to identify token; converts token per locale/radix |
| `hasNext()` / `hasNextInt()` | Checks next token | Does not consume token if check succeeds |
| `nextLine()` | Remainder of current line | Does not use token delimiter; reads up to line separator |
| `hasNextLine()` | Checks if another line exists to read | Does not consume line content |

Example input:

```text
42
Nguyen Van An
java concurrency
```

If reading by token:

```java
String input = "42\nNguyen Van An\njava concurrency";
Scanner scanner = new Scanner(input);
int age = scanner.nextInt();
String firstName = scanner.next();
String middleName = scanner.next();
String lastName = scanner.next();
String topicFirst = scanner.next();
String topicSecond = scanner.next();
scanner.close();
```

If reading by line:

```java
String input = "42\nNguyen Van An\njava concurrency";
Scanner scanner = new Scanner(input);
String ageText = scanner.nextLine();
String fullName = scanner.nextLine();
String topic = scanner.nextLine();
scanner.close();
```

The results of the two approaches differ. Tokens are suitable when whitespace only serves as a separator; lines are suitable when the content of a line must be preserved intact, including internal spaces.

## 3. Why Does nextInt() Followed by nextLine() Often Cause Errors?

Suppose the user enters:

```text
21
Nguyen Van An
```

Error-prone code:

```java
import java.util.Scanner;

public class MixedInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        System.out.print("Tuoi: ");
        int age = scanner.nextInt();

        System.out.print("Ho ten: ");
        String fullName = scanner.nextLine();

        System.out.println(age + " - " + fullName);
    }
}
```

After `nextInt()` reads token `21`, the read position stops right after the numeric token. The newline character still belongs to the remainder of the current line. The next `nextLine()` gets that remainder; if the user only pressed Enter after the number, the result is an empty string. Thus the program appears to skip the full name prompt.

Read position diagram:

```text
Input:  2 1 \n N g u y e n   V a n   A n \n
        |---|
          ^
          nextInt() đã đọc token 21

nextLine() tiếp theo đọc phần còn lại trước \n: chuỗi rỗng
nextLine() lần nữa mới đọc "Nguyen Van An"
```

This is not a Scanner bug. The two methods are following two different reading rules.

## 4. How to Fix When Mixing Tokens and Lines Is Necessary

If you genuinely need to read a numeric token and then read a full line, proactively consume the remainder of the line containing the token before reading the next line:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

public class MixedInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in, StandardCharsets.UTF_8);

        System.out.print("Tuoi: ");
        int age = scanner.nextInt();
        scanner.nextLine(); // Bỏ phần còn lại của dòng chứa tuổi.

        System.out.print("Ho ten: ");
        String fullName = scanner.nextLine();

        System.out.printf("Tuoi=%d, ho ten=%s%n", age, fullName);
    }
}
```

Notes:

- The extra `nextLine()` call discards the remainder of the number line, including spaces and the line separator.
- If the user enters extra data after the number on the same line, such as `21 ghi chú`, the ` ghi chú` portion is also discarded. Only use this approach when the input protocol specifies that the remainder of the line has no meaning.
- If the remainder of the line contains data that must be kept, read it and parse it according to its own rules rather than discarding it.

Do not unconditionally add a `nextLine()` everywhere. Add it because you are transitioning from token reading to line reading and know for certain that the remainder of the current line is no longer needed.

## 5. A Simpler Approach: Reading Everything by Line

For console forms or input where each answer occupies one line, it is usually easier to understand if you use `nextLine()` for everything and parse strings afterward:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

public class LineOrientedInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in, StandardCharsets.UTF_8);

        System.out.print("Tuoi: ");
        String ageText = scanner.nextLine().strip();
        int age = Integer.parseInt(ageText);

        System.out.print("Ho ten: ");
        String fullName = scanner.nextLine();

        System.out.printf("Tuoi=%d, ho ten=%s%n", age, fullName);
    }
}
```

Advantages:

- Each read corresponds to exactly one answer.
- There is no situation where a numeric token leaves a newline for the next read.
- You can validate the entire line, report clear errors, and prompt again.
- Easy to handle spaces inside names, addresses, or free-form content.

`String.strip()` was introduced in Java 11 and removes Unicode whitespace from both ends of a string. This is a suitable choice for code running on modern Java when normalizing leading and trailing whitespace on input.

Example handling invalid numbers:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

Scanner scanner = new Scanner(System.in, StandardCharsets.UTF_8);
int age;
while (true) {
    System.out.print("Tuoi: ");
    String line = scanner.nextLine().strip();
    try {
        age = Integer.parseInt(line);
        if (age < 0) {
            System.out.println("Tuoi khong duoc am.");
            continue;
        }
        break;
    } catch (NumberFormatException e) {
        System.out.println("Hay nhap mot so nguyen hop le.");
    }
}
```

Here each attempt consumes an entire line. Bad input does not stay behind in Scanner to cause an infinite error loop.

## 6. Reading Tokens When Whitespace Is Purely a Separator

If data is defined as a sequence of whitespace-separated tokens, use `next()` and typed methods:

```java
import java.util.Scanner;

Scanner scanner = new Scanner("100 250 375");
int total = 0;

while (scanner.hasNextInt()) {
    total += scanner.nextInt();
}

System.out.println(total);
scanner.close();
```

Scanner's default delimiter is whitespace. Spaces, tabs, and line separators can all separate tokens. Given the input:

```text
100
250    375
```

three `nextInt()` calls still retrieve the three numbers regardless of whether they are on one line or multiple lines.

Do not use `nextLine()` to read the next token if you do not need line boundaries. Conversely, do not use `next()` to read a full name because it stops at the first space.

## 7. Custom Delimiters Do Not Change nextLine Meaning

You can change the delimiter with `useDelimiter(Pattern)` or `useDelimiter(String)`:

```java
import java.util.Scanner;

Scanner scanner = new Scanner("red,green,blue");
scanner.useDelimiter(",");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
```

The new delimiter affects token operations like `next()` and `hasNext()`. `nextLine()` still reads the remainder up to the end of the line, without splitting the line by the custom delimiter.

Example:

```java
Scanner scanner = new Scanner("red,green,blue\nnext,line");
scanner.useDelimiter(",");

String first = scanner.next(); // red
String restOfLine = scanner.nextLine(); // ,green,blue
String nextLine = scanner.nextLine(); // next,line
```

After `next()` takes `red`, the read position sits before the comma. `nextLine()` returns the remainder of the line, including the remaining commas. This is an important point when combining custom delimiters with line reading.

If the data is real-world CSV with commas inside quoted fields, do not treat `useDelimiter(",")` as a complete CSV parser. CSV has its own quoting, escaping, and newline rules; use an appropriate CSV library.

## 8. Empty Lines and Last Lines Without a Newline

`nextLine()` can return an empty string if the current line is empty:

```text
Alice

Bob
```

The second line read returns `""`, rather than skipping the line. If the application needs to let users submit empty answers, it must distinguish an empty string from end of input.

`hasNextLine()` helps check if a line remains to read:

```java
while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    process(line);
}
```

The last line does not necessarily have to end with a newline to be readable. If characters remain at the end of the source, `nextLine()` can return that remainder. When input is exhausted and no line remains, `nextLine()` throws `NoSuchElementException`.

Do not use `line.isEmpty()` to conclude input has ended. An empty string can be a valid line.

## 9. hasNext and next Can Block

`hasNext()`, `next()`, `hasNextInt()`, `nextInt()`, `hasNextLine()`, and `nextLine()` may have to wait for the source to supply more data. With a console, the user may need to type more and press Enter; with a socket or pipe, the source may not have sent enough data yet.

Therefore:

- Do not call `hasNext()` in a busy-wait loop expecting data to arrive immediately.
- Do not assume `hasNextLine()` always returns instantaneously.
- For sockets/networks, configure timeouts at the source or protocol layer; Scanner does not automatically provide a general timeout for every Readable.
- If a read operation needs to be canceled, design source-closing or interruption mechanisms appropriate to the source type; not every Readable responds to interruption the same way.

`hasNextX()` is a pre-check before the corresponding read, not a guarantee that the data will remain unchanged if multiple threads use the same Scanner.

## 10. Handling Wrongly Typed Tokens

`nextInt()` throws `InputMismatchException` if the next token does not represent an integer under the current radix/locale. When this error occurs, the offending token is not consumed. If you catch the exception and call `nextInt()` again immediately, the program will encounter the exact same token and may loop infinitely.

You can use `hasNextInt()` to check first, then consume the bad token with `next()`:

```java
import java.util.Scanner;

Scanner scanner = new Scanner("12 abc 34");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("number=" + value);
    } else {
        String invalidToken = scanner.next();
        System.out.println("invalid token=" + invalidToken);
    }
}
```

In this example, the `abc` token is retrieved so the loop progresses; the following `34` token is still processed.

If you want to discard the entire line containing invalid data, use `nextLine()` after identifying the error and accept discarding the remainder of the line. Choose the strategy based on the input format: discard token or discard record.

## 11. Locale and Radix Affect Number Reading

Scanner uses locale to parse number representations with grouping or decimal separators. The default locale depends on the runtime environment; machine-readable data should set an explicit locale.

Example reading a number in the US locale:

```java
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("1,234.50");
scanner.useLocale(Locale.US);

double amount = scanner.nextDouble();
System.out.println(amount);
```

If input is internal interchange data, standardize format and locale between producer/consumer. Do not let the same file be interpreted differently simply because machines run with different locales.

Radix controls the base when reading integers:

```java
import java.util.Scanner;

Scanner scanner = new Scanner("ff 100");
scanner.useRadix(16);

int first = scanner.nextInt(); // 255
int second = scanner.nextInt(); // 256
```

You can pass the radix directly to overloads supporting radix. When reading numbers, align the data's radix and validation rules; a digit string valid in base 16 may not be valid in base 10.

## 12. Reading Files with an Explicit Charset

When reading text files, specify the charset instead of relying on the default charset. You can open a BufferedReader via Files.newBufferedReader and pass it into Scanner:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Scanner;

public static void readLines(Path path) throws IOException {
    try (Scanner scanner = new Scanner(
            Files.newBufferedReader(path, StandardCharsets.UTF_8))) {

        while (scanner.hasNextLine()) {
            String line = scanner.nextLine();
            process(line);
        }

        IOException inputFailure = scanner.ioException();
        if (inputFailure != null) {
            throw inputFailure;
        }
    }
}
```

`Scanner` stores an IOException thrown by the Readable source and exposes it via `ioException()`. When you need to distinguish normal EOF from an I/O error, check this value after the read loop. Relying solely on `hasNextLine()` returning false can miss that the source ended due to an error.

In the example, Scanner is the owner of the passed-in BufferedReader. Closing Scanner closes the reader and releases the file handle; the caller does not need to create a separate scope to close the reader.

## 13. Scanner Ownership and System.in

`Scanner` implements `Closeable`. Calling `close()` closes Scanner and closes the underlying source if that source also implements `Closeable`.

This is especially important with `System.in`:

- In a standalone CLI program, `main` may own Scanner and close it when the application ends.
- In a helper method or library, if Scanner is passed in from outside, the helper should not close Scanner because the caller owns the lifecycle.
- Do not close `System.in` inside a helper if other parts of the application still need to read the console.
- Do not create multiple independent Scanners on the same `System.in`; Scanners can pre-buffer each other's data and desynchronize reading.

Example of a helper that does not close a caller-owned Scanner:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

static String askName(Scanner scanner) {
    System.out.print("Ho ten: ");
    return scanner.nextLine();
}

public static void main(String[] args) {
    try (Scanner scanner =
            new Scanner(System.in, StandardCharsets.UTF_8)) {
        String name = askName(scanner);
        System.out.println("Xin chao " + name);
    }
}
```

In the example, `main` is the owner and closes Scanner at the end of the program. The helper only uses the passed-in resource.

## 14. Is Scanner Thread-Safe?

Scanner is not guaranteed to be thread-safe. Do not let multiple threads concurrently call `next()`, `nextLine()`, or other methods on the same instance without external synchronization.

If an input source must be shared among multiple consumers:

- Use one dedicated thread to read and distribute records via a `BlockingQueue`.
- Or synchronize the entire read and position-state handling if the protocol truly requires a shared Scanner.
- Usually, creating a separate Scanner on a separate source per task is easier to reason about.

Synchronizing individual calls alone can still be wrong at the business level. For example, `hasNextInt()` and `nextInt()` must be treated as one check/consume pair; if another thread reads in between, the token can change.

## 15. When Should You Choose Scanner, BufferedReader, or Another Parser?

| Need | Suitable choice |
| --- | --- |
| Simple console reading needing token and primitive parsing | `Scanner` |
| Reading text line by line needing good throughput | `BufferedReader` |
| Reading large files, processing by line and parsing yourself | `BufferedReader` or an appropriate streaming API |
| Parsing data with complex grammars like CSV/JSON/XML | Specialized parser/library |
| Reading tokens with a custom regex delimiter | `Scanner` |

Scanner is convenient but incurs regex processing and type conversion overhead. For large files or high-performance read paths, `BufferedReader` is usually more appropriate; parse numbers with `Integer.parseInt`, `Long.parseLong`, or an equivalent parser after retrieving the line/token.

Do not use Scanner as a full CSV parser just by setting a comma delimiter. Data with quotes, escapes, newlines inside fields, and encoding rules requires a parser that properly understands the format.

## 16. Common Mistakes

| Mistake | Why it is wrong | Remedy |
| --- | --- | --- |
| Calling `nextInt()` then `nextLine()` expecting the next line | `nextLine()` gets the remainder of the current line, usually empty | Intentionally consume the remainder or read everything by line |
| Using `next()` to read a full name | Token stops at whitespace | Use `nextLine()` |
| Using `nextLine()` when input is a list of tokens | Reads the entire remainder of the line instead of the next token | Use `next()`/`nextInt()` |
| Ignoring empty lines | May be valid data | Distinguish empty string from EOF |
| Catching `InputMismatchException` and immediately re-reading | Bad token has not been consumed | Use `next()` or discard the bad line |
| Assuming custom delimiter applies to `nextLine()` | `nextLine()` still reads by line separator | Separate token and line logic clearly |
| Using default locale for interchange data | Number parsing can be machine-dependent | Set `useLocale()` explicitly |
| Closing Scanner received from caller | May close a shared source | Only the owner closes resources |
| Multiple Scanners reading `System.in` | Buffers can read ahead of each other's data | Use one Scanner shared under clear ownership |
| Calling Scanner concurrently from multiple threads | Read position and state are not thread-safe | One reader thread or protocol synchronization |
| Ignoring `ioException()` | May mistake an I/O error for end of input | Check after the read loop when source errors must be handled |
| Using Scanner for huge files or complex CSV | Regex/tokenization has overhead and does not replace format parsers | Use BufferedReader or a dedicated parser |

## 17. Self-Check Exercises

### Exercise 1: nextInt then nextLine

The user enters `18`, presses Enter, then enters `Tran Thi B`. Why can `nextLine()` right after `nextInt()` return an empty string?

**Answer:** `nextInt()` only consumes token `18`; the line separator remains. The first `nextLine()` retrieves the remainder of that line, usually an empty string. Calling `nextLine()` again reads the name, or read the age by taking the whole line and parsing.

### Exercise 2: Reading a Full Name

The input is `Nguyen Van An`. Does using `next()` retrieve the entire name?

**Answer:** No. `next()` only returns the first token `Nguyen`. Use `nextLine()` to retrieve the entire line.

### Exercise 3: Wrongly Typed Token

`nextInt()` encounters token `abc` and throws `InputMismatchException`. Does Scanner automatically skip that token?

**Answer:** No. The mismatching token remains at the read position. It must be consumed with `next()` or the remainder of the line discarded before retrying.

### Exercise 4: Comma Delimiter

After calling `useDelimiter(",")`, does `nextLine()` stop at a comma?

**Answer:** No. The delimiter applies to token operations. `nextLine()` still reads up to the line separator.

### Exercise 5: Empty Line

`nextLine()` returns `""`. Can you conclude the source has reached end of input?

**Answer:** No. It could be an empty line. Use `hasNextLine()` or handle `NoSuchElementException` to distinguish end of input.

### Exercise 6: Locale

A data file uses a dot as the decimal separator. Why should `useLocale(Locale.ROOT)` or the protocol-specified locale be called?

**Answer:** So number parsing is stable and does not depend on the host machine's default locale.

### Exercise 7: Ownership

A helper receives a Scanner reading `System.in`. Should the helper call `close()` when finished?

**Answer:** No if the Scanner is owned by the caller. Closing Scanner closes the underlying source if it is Closeable, which can cause other parts of the application to lose console reading capability.

### Exercise 8: Large Files

An application needs to read tens of GB of text line by line, parsing only a few simple fields. Is Scanner or BufferedReader more suitable?

**Answer:** BufferedReader is usually chosen to read lines with lower overhead and then parse needed fields. Scanner is convenient for tokens/regex, but is not the default choice for large-file processing.

## 18. Reference Documentation

- [Java SE 25 API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): tokens, lines, delimiters, locale, radix, exceptions, and ioException().
- [Java SE 25 API — Readable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Readable.html): character source abstraction for Scanner.
- [Java SE 25 API — BufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): line-by-line text reading with buffering.
- [Java SE 25 API — Files.newBufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): opening text files with a specified charset.
- [Java SE 25 API — InputMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/InputMismatchException.html): error when a token does not match the requested type.

**Key takeaway:** next() and nextInt() read tokens by delimiter; nextLine() reads the remainder of the line by line separator. After reading a token, if you need to move to the next line, handle the remainder of the current line intentionally. For form-style input, reading the entire line and then parsing is usually easier to control.

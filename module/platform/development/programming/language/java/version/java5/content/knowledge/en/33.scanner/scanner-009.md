# InputMismatchException and Handling Invalid Tokens

Scanner reads data from a source such as the keyboard, a file, or a string, splits the input into tokens, and converts tokens into the requested data type. When calling nextInt(), nextDouble(), or a typed next...() method and the next token does not match, scanner can throw InputMismatchException.

The key point for recovery is that **the offending token still remains inside Scanner**. If you simply catch the exception and call nextInt() again, the program will encounter the exact same bad token and repeat the error. You must actively consume the invalid token with next() or discard the remainder of the line with nextLine(), depending on the input rules.

This lesson belongs to the **Scanner** chapter of module JAVA_VERSION_JAVA5. The content focuses on validating tokens, handling type and range errors, distinguishing token errors from end of input, controlling locale/radix, and avoiding common pitfalls when mixing nextInt() with nextLine(). These are standard APIs that still apply in modern Java.

## 1. Scanner Reads Tokens by Delimiter

By default, Scanner uses whitespace as its delimiter. Methods such as next(), nextInt(), nextDouble(), and others in the same group operate on the next token.

Example:

```java
Scanner scanner = new Scanner("12 34 hello");

int first = scanner.nextInt();  // 12
int second = scanner.nextInt(); // 34
String third = scanner.next();  // "hello"
```

The input is processed into three tokens. If the next token cannot represent the type requested by the method, the typed conversion method will not automatically skip that token to look for a valid token further ahead.

## 2. What Is InputMismatchException?

InputMismatchException is an unchecked exception thrown by typed reading methods when the next token does not match the pattern or cannot be converted to the requested type.

Example:

```java
Scanner scanner = new Scanner("abc 25");
int age = scanner.nextInt(); // InputMismatchException
```

The first token is abc, which is not a valid integer representation. Calling nextInt() throws InputMismatchException.

Another case is a token formatted as an integer but outside the range of int:

```java
Scanner scanner = new Scanner("999999999999999999999");
int value = scanner.nextInt(); // InputMismatchException
```

nextInt() requires a value representable by type int. An overly large token also cannot be converted successfully.

## 3. Tokens Are Not Consumed When Conversion Fails

When nextInt() throws InputMismatchException because of an invalid token, that token remains scanner's next token. This is why a faulty error-catching loop can spin infinitely:

```java
Scanner scanner = new Scanner("abc 25");

while (true) {
    try {
        int value = scanner.nextInt();
        System.out.println(value);
    } catch (InputMismatchException e) {
        System.out.println("Input không phải số nguyên");
        // Sai: không tiêu thụ token "abc".
    }
}
```

On every iteration, nextInt() encounters abc again and throws the same exception. The program never reaches token 25.

Recovery rule: after identifying an invalid token, consume at least that token or discard the remainder of the line before retrying.

## 4. Simple Approach: Consume the Bad Token with next()

If input is a sequence of independent tokens, use next() in the error branch to discard the current token:

```java
Scanner scanner = new Scanner("abc 25");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("Số hợp lệ: " + value);
    } else {
        String invalidToken = scanner.next();
        System.out.println("Bỏ token không hợp lệ: " + invalidToken);
    }
}
```

hasNextInt() checks whether the next token can be read as int without consuming the token. If it returns false while hasNext() still returns true, a token exists but is invalid for the requested integer type; next() consumes that token so the loop advances.

This pattern fits when each token is processed independently. If the entire line is one record and a single bad field invalidates the record, discard the remainder of the line instead of continuing to read subsequent tokens on the same line.

## 5. Using hasNextInt() Before nextInt()

When you do not want to use exceptions for routine invalid input, check beforehand:

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Nhập tuổi: ");
if (scanner.hasNextInt()) {
    int age = scanner.nextInt();
    System.out.println("Tuổi: " + age);
} else if (scanner.hasNext()) {
    String invalid = scanner.next();
    System.out.println("Token không hợp lệ: " + invalid);
} else {
    System.out.println("Đã hết input");
}
```

hasNextInt() returns false when there is no token or the next token cannot be read as int under the current radix. Therefore, combine it with hasNext() to distinguish a bad token from an exhausted input source.

On interactive sources like System.in, hasNext...() methods can wait for the next data; they are not non-blocking checks. If the program needs a deadline or cancellation of waiting operations, design an input-reading layer tailored to that requirement.

Corresponding method pairs are also available for other types, such as hasNextLong()/nextLong(), hasNextDouble()/nextDouble(), and hasNextBigDecimal()/nextBigDecimal().

## 6. hasNextInt() Does Not Replace EOF Handling

When reading files or closeable input, distinguish:

- hasNext() is false: no token remains.
- hasNextInt() is false while hasNext() is true: a token exists, but cannot be read as int.
- nextInt() when no token remains: throws NoSuchElementException.
- nextInt() when the current token has the wrong type or is out of range: throws InputMismatchException.

InputMismatchException is a subclass of NoSuchElementException. If using exception handling, catch the subclass before the superclass if different handling is needed:

```java
try {
    int value = scanner.nextInt();
} catch (InputMismatchException e) {
    // Có token nhưng token không chuyển được thành int.
} catch (NoSuchElementException e) {
    // Không còn phần tử/token để đọc.
}
```

In ordinary read loops, checking hasNext() beforehand is usually simpler and clearer than using exceptions to control EOF.

## 7. Choosing a Recovery Approach by Data Unit

Two ways of consuming input have different meanings:

| Method | Portion of input consumed | When suitable |
| --- | --- | --- |
| next() | One token under current delimiter | Independent tokens; bad tokens can be skipped individually |
| nextLine() | Remainder of current line | One line is one record; one bad field discards the whole line |

Example discarding the whole line if the age field is invalid:

```java
Scanner scanner = new Scanner(System.in);

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    try (Scanner fields = new Scanner(line)) {
        if (!fields.hasNextInt()) {
            System.out.println("Bỏ dòng vì tuổi không hợp lệ");
            continue;
        }

        int age = fields.nextInt();
        if (fields.hasNext()) {
            System.out.println("Dòng có dữ liệu thừa");
            continue;
        }

        System.out.println("Tuổi: " + age);
    }
}
```

The child Scanner processes only one line, so record parsing does not affect the outer scanner's read position. This approach is useful when each line has its own schema.

## 8. Common Trap When Mixing nextInt() and nextLine()

nextInt() only consumes the integer token; the delimiter following the token, usually a newline character, remains in the input. nextLine() reads the remainder of the current line, so it can return an empty string immediately:

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Nhập tuổi: ");
int age = scanner.nextInt();

System.out.print("Nhập họ tên: ");
String name = scanner.nextLine(); // Thường nhận phần còn lại rỗng.
```

Fix if still using the token model:

```java
int age = scanner.nextInt();
scanner.nextLine(); // Tiêu thụ phần còn lại của dòng tuổi.

String name = scanner.nextLine();
```

An option that is often easier to control is reading each full line with nextLine() and then parsing each field from the string. Then record boundaries are clear and token delimiters are not confused with line delimiters.

## 9. Reading a Line and Parsing with Integer.parseInt()

For line-oriented input forms, you can combine nextLine() with Integer.parseInt():

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Nhập số lượng: ");
if (!scanner.hasNextLine()) {
    return;
}

String raw = scanner.nextLine().trim();
try {
    int quantity = Integer.parseInt(raw);
    if (quantity < 0) {
        System.out.println("Số lượng không được âm");
    } else {
        System.out.println("Số lượng: " + quantity);
    }
} catch (NumberFormatException e) {
    System.out.println("Vui lòng nhập số nguyên hợp lệ");
}
```

Integer.parseInt() throws NumberFormatException if the string is empty, syntactically invalid, or outside int range. This cleanly separates two phases: reading a full record and converting/validating its content.

Do not catch InputMismatchException around Integer.parseInt(); the two APIs use different exceptions. InputMismatchException belongs to Scanner, whereas direct string parsing uses NumberFormatException.

## 10. Locale and Reading Decimal Numbers

Scanner uses locale to recognize regional number representations. Decimal separators and grouping separators can differ:

```java
Scanner scanner = new Scanner("12.5");
scanner.useLocale(Locale.US);
double value = scanner.nextDouble();
```

If input is entered by a user under a specific locale, set the appropriate locale:

```java
Scanner scanner = new Scanner("12,5");
scanner.useLocale(Locale.GERMANY);
double value = scanner.nextDouble();
```

Do not rely on the machine's default locale if input follows a fixed contract. For data exchanged between systems, define the format explicitly and use a stable locale instead of depending on host configuration.

Locale does not make every numeric string valid. The token must still match the number rules of the chosen locale and fall within the target type's range.

## 11. Radix When Reading Integers

By default, Scanner reads integers in radix 10. You can change the radix for the scanner or specify the radix on individual check/read calls:

```java
Scanner scanner = new Scanner("ff 100");
scanner.useRadix(16);

int hex = scanner.nextInt(); // 255
int decimalLookingToken = scanner.nextInt(); // 256 theo radix 16
```

Or specify explicitly:

```java
Scanner scanner = new Scanner("ff");
if (scanner.hasNextInt(16)) {
    int value = scanner.nextInt(16);
}
```

hasNextInt(radix) and nextInt(radix) must use the same radix if you want to check before reading. A token valid in radix 10 may not be valid in radix 2, 8, or 16.

## 12. Validating Business Constraints After Parsing

hasNextInt() only checks whether a token can be represented as int, not business rules. For example, an age may parse as an integer yet still fall outside the acceptable range:

```java
if (scanner.hasNextInt()) {
    int age = scanner.nextInt();
    if (age < 0 || age > 130) {
        System.out.println("Tuổi nằm ngoài phạm vi cho phép");
    }
} else if (scanner.hasNext()) {
    scanner.next(); // Tiêu thụ token sai kiểu.
}
```

Separate validation into two layers:

1. **Syntax/type validation:** whether the token can be converted to int, long, decimal, etc.
2. **Business validation:** whether the value falls within the allowed range, satisfies invariants, and conforms to relationships with other fields.

Do not use InputMismatchException to represent all business errors. When a value parses successfully but violates business domain rules, return a dedicated validation message and re-prompt or reject the record.

## 13. Scanner and Input Sources

Scanner can read from System.in, File, Readable, ReadableByteChannel, or a string. Choose the constructor matching the data source and charset:

```java
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

try (Scanner scanner = new Scanner(
        new File("numbers.txt"),
        StandardCharsets.UTF_8.name())) {
    while (scanner.hasNext()) {
        if (scanner.hasNextInt()) {
            System.out.println(scanner.nextInt());
        } else {
            String invalid = scanner.next();
            System.err.println("Token không hợp lệ: " + invalid);
        }
    }
}
```

For files opened by the program, use try-with-resources to close the scanner and corresponding source. For System.in, do not close the scanner inside a utility method if the rest of the application still needs to read the console; closing scanner closes the underlying source if it is closeable.

Scanner.ioException() returns the most recent I/O error encountered by the scanner when reading the source. Scanner can treat I/O errors as end of input; if complete reading matters, check this accessor after the read loop.

## 14. Other States and Errors to Distinguish

| Case | Result |
| --- | --- |
| Token cannot be converted to requested type | InputMismatchException from typed next...() method |
| No token remains | NoSuchElementException from reading method |
| Scanner is already closed | IllegalStateException |
| Source encountered an I/O error | Check ioException() |
| Token parses but violates business rules | Application reports its own validation error |
| Checked with hasNextInt() on an invalid token | Returns false, does not throw InputMismatchException |

Do not lump all cases together as "bad input". Distinguish user-entered invalid data, normal end of input, closed resources, and source read errors.

## 15. Scanner Is Not Optimal for All Large Inputs

Scanner is convenient for tokenization, regex delimiters, and parsing many data types. However, it can be slower than simple byte/line reading on very large inputs due to tokenization and pattern-matching overhead.

For large files or high throughput:

- Measure performance with a realistic workload.
- Consider BufferedReader to read lines and parse separately when data is line-structured.
- Consider a specialized parser if the format is complex.
- Do not switch to lower-level APIs based purely on guesswork; prefer clarity if performance is not yet an issue.

Scanner is not designed for concurrent reading by multiple threads. If an input source must be shared, have one thread own the scanner and pass read data through a queue or thread coordination mechanism.

## 16. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Catching InputMismatchException and immediately calling nextInt() again | Encounters the exact same bad token | Consume the token with next() or discard the line with nextLine() |
| Using hasNextInt() without distinguishing EOF | Reports bad data even when source has ended | Combine with hasNext() or check hasNextLine() |
| Using next() when intending to discard the whole record | Remaining tokens on the line may be processed mistakenly | Use nextLine() to discard the remainder of the line |
| Mixing nextInt() and nextLine() without handling delimiters | Next line string may be empty | Consume the remainder or read consistently by line |
| Thinking hasNextInt() checks business domain | Values like negative age still pass type checks | Validate business domain after parsing |
| Not setting locale when parsing localized numbers | Decimal separator may not match | Use useLocale() explicitly |
| Changing radix when checking but forgetting when reading | Checking and parsing in two different bases | Use the same radix for hasNextInt(radix) and nextInt(radix) |
| Closing scanner wrapping System.in too early | Other parts cannot read the console | Manage scanner according to application lifecycle |
| Ignoring ioException() when reading critical files | May treat I/O errors as EOF | Check I/O errors after reading |
| Sharing one Scanner across multiple threads | Read operations can interleave and corrupt token stream | One thread owns input, passes results via queue |

## 17. Practice Exercises

### Exercise 1: Invalid Token Remains

```java
Scanner scanner = new Scanner("abc 10");
try {
    scanner.nextInt();
} catch (InputMismatchException e) {
    System.out.println(scanner.next());
}
```

**Question:** What line is printed?

**Answer:** abc. Calling nextInt() does not consume the bad token; next() reads and discards that token.

### Exercise 2: Distinguishing Bad Token from EOF

Scanner has input "hello". hasNextInt() returns false.

**Question:** How do you know this is a bad token rather than EOF?

**Answer:** Call hasNext(). If true, a token still exists but cannot be converted to int; if false, no token remains.

### Exercise 3: Discarding an Invalid Line

A record has its fields on the same line. The first field has the wrong type and the whole line must be rejected.

**Hint:** Read the line with nextLine() and parse with a child scanner, or in the error branch consume the remainder of the line with nextLine().

### Exercise 4: Mistake from Mixing nextInt and nextLine

After calling nextInt(), nextLine() returns an empty string.

**Answer:** nextInt() only consumes the numeric token; the delimiter and remainder of the line have not been consumed. Call nextLine() once to retrieve the remainder before reading the next line.

### Exercise 5: Type Error or Business Range Error?

The input is -5; the program reads it with nextInt() successfully, but quantity must not be negative.

**Answer:** This is a business validation error, not InputMismatchException. Parse successfully and then check quantity >= 0.

## 18. Rules for Modern Java

1. Use hasNextInt()/hasNextDouble() to check tokens before calling typed read methods when invalid input is an expected occurrence.
2. Remember hasNext...() does not consume tokens; when it returns false, check whether a token remains or EOF was reached.
3. If next...() throws InputMismatchException, consume the bad token with next() or discard the line with nextLine() before retrying.
4. Choose the recovery unit per schema: for independent tokens, skip the token; for line-based records, discard the entire line.
5. Do not confuse InputMismatchException with NoSuchElementException, IllegalStateException, I/O errors, or business validation errors.
6. Set locale and radix explicitly when the input contract requires deterministic results.
7. Read line by line and parse separately when you need control over an entire record or mix multiple field types.
8. Avoid closing a scanner wrapping System.in before the application finishes.
9. Check ioException() when completeness of reading the source is an important requirement.
10. Do not share one Scanner for concurrent reading across multiple threads; organize a single input owner and pass parsed data through a thread-safe mechanism.

InputMismatchException reports that the current token cannot be converted to the type requested by the program. Proper recovery means handling the offending token or record, distinguishing it from EOF, and re-checking conditions before continuing. When the right token/line boundaries are chosen, Scanner becomes an easily controlled input-reading tool and remains useful in modern Java.

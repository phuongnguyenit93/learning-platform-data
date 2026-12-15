# Reading Input, Printing Output, and Error Handling for Small Command-Line Programs

Starting from Java 25, small console programs can use `java.lang.IO` to read line by line from standard input and write results to standard output. Combined with compact source files and instance main methods, you can write a command-line utility without an explicit class declaration or `public static void main(String[] args)`.

`IO` has been a stable API since JDK 25 under JEP 512. JDK 27 continues to support this API; no preview flag is needed. This lesson focuses on reading data, validating input, printing messages, and handling three common situations: invalid user format, end of input stream (EOF), and I/O errors.

## 1. Simple Console API with `java.lang.IO`

`java.lang.IO` is a class containing static methods for working with `System.in` and `System.out` line by line.

| Method | Effect |
|---|---|
| `IO.print(value)` | Writes content to standard output without automatically starting a new line |
| `IO.println(value)` | Writes content and then starts a new line |
| `IO.println()` | Writes only a newline character |
| `IO.readln()` | Reads a line from standard input |
| `IO.readln(prompt)` | Writes a prompt and then reads a line |

Example:

```java
void main() {
    IO.print("Hello");
    IO.println(", Java!");
    IO.println("This is a new line.");
}
```

Output:

```text
Hello, Java!
This is a new line.
```

`print` is useful when you need to display multiple parts on the same line. `println` is suitable for messages or results that need a line ending.

In a compact source file, the `IO` class name is available because it belongs to `java.lang`. However, the static methods of the class are not automatically static-imported. Therefore, call `IO.println(...)` or `IO.readln(...)`, and do not write bare `println(...)`.

## 2. Reading a Line and Handling the EOF Case

`IO.readln()` returns a `String` without the line terminator characters. If the end of the input stream has been reached without reading any characters, the method returns `null`.

The `IO.readln(prompt)` overload displays a prompt and then reads input:

```java
void main() {
    String name = IO.readln("Your name: ");

    if (name == null) {
        IO.println();
        IO.println("Input ended. Goodbye.");
        return;
    }

    IO.println("Hello, " + name + "!");
}
```

When run, the program displays the prompt and waits for the user to enter a line. If the user sends EOF (for example `Ctrl+D` on a Unix-like terminal or `Ctrl+Z` then Enter on a Windows console), `readln` may return `null`.

EOF is a normal end-of-input state, not an empty string and not a format error. Check for `null` before calling `trim()`, `strip()`, or other string-processing methods.

An empty string (`""`) is the case where the user submits a line with no characters. It differs from EOF. Depending on the business logic, the program may prompt for re-entry on an empty string.

## 3. Reading Numbers: Parsing and Validating Data

`readln` always returns a string. If you need an integer, parse the string using `Integer.parseInt` or `Integer.valueOf`.

Strings such as `""` (empty), `abc`, or `12.5` are not valid integer representations and will cause a `NumberFormatException`.

Example parsing only once:

```java
void main() {
    String line = IO.readln("Enter quantity: ");

    if (line == null) {
        IO.println("No input was received.");
        return;
    }

    try {
        int quantity = Integer.parseInt(line.strip());
        IO.println("Quantity: " + quantity);
    } catch (NumberFormatException error) {
        IO.println("Please enter a whole number.");
    }
}
```

For interactive programs, it is usually better to prompt the user to re-enter rather than exiting immediately on a format error. You can encapsulate this loop in a helper method:

```java
Integer readPositiveInt(String prompt) {
    while (true) {
        String line = IO.readln(prompt);

        if (line == null) {
            return null;
        }

        try {
            int value = Integer.parseInt(line.strip());

            if (value > 0) {
                return value;
            }
        } catch (NumberFormatException ignored) {
            // The string does not represent an integer.
        }

        IO.println("Enter a positive whole number and try again.");
    }
}
```

The method returns:

- A positive integer if the user enters a valid value.
- `null` if the input ends before a valid value is received.

`NumberFormatException` is caught only around the number-parsing operation. Do not catch every `RuntimeException` or every `Exception` and mask programming bugs unrelated to input data.

## 4. Complete Example: Calculating the Total Price for an Item

The following program asks for an item name, quantity, and unit price. It validates input, prompts again if a number is invalid, handles EOF, and detects integer overflow when multiplying quantity by unit price.

```java
import java.io.IOError;

String readRequiredText(String prompt) {
    while (true) {
        String line = IO.readln(prompt);

        if (line == null) {
            return null;
        }

        String value = line.strip();

        if (!value.isEmpty()) {
            return value;
        }

        IO.println("This field cannot be empty.");
    }
}

Integer readPositiveInt(String prompt) {
    while (true) {
        String line = IO.readln(prompt);

        if (line == null) {
            return null;
        }

        try {
            int value = Integer.parseInt(line.strip());

            if (value > 0) {
                return value;
            }
        } catch (NumberFormatException ignored) {
            // Ask the user to re-enter.
        }

        IO.println("Enter a positive whole number.");
    }
}

void main() {
    try {
        String productName = readRequiredText("Product name: ");

        if (productName == null) {
            IO.println();
            IO.println("Input ended. No order was created.");
            return;
        }

        Integer quantity = readPositiveInt("Quantity: ");

        if (quantity == null) {
            IO.println();
            IO.println("Input ended. No order was created.");
            return;
        }

        Integer unitPrice = readPositiveInt("Unit price: ");

        if (unitPrice == null) {
            IO.println();
            IO.println("Input ended. No order was created.");
            return;
        }

        int total;
        try {
            total = Math.multiplyExact(quantity, unitPrice);
        } catch (ArithmeticException error) {
            IO.println("The total is too large to represent as an int.");
            return;
        }

        IO.println();
        IO.println("Order summary");
        IO.println("Product: " + productName);
        IO.println("Quantity: " + quantity);
        IO.println("Unit price: " + unitPrice);
        IO.println("Total: " + total);

    } catch (IOError error) {
        IO.println("Could not read from standard input: " + error.getMessage());
    }
}
```

Key points to note:

1. `readRequiredText` strips leading and trailing whitespace, then requires a non-empty value.
2. `readPositiveInt` returns only when a positive integer is parsed.
3. The methods return `null` to notify `main` that the input stream has ended.
4. `NumberFormatException` is handled at the site of number parsing so the user can retry.
5. `Math.multiplyExact` detects integer overflow and throws `ArithmeticException` instead of returning an incorrect overflowed total.
6. `IOError` is caught at the `main` level to handle errors when reading standard input.

The example uses `int` to keep the arithmetic simple. For real-world currency, use `BigDecimal` and rounding rules appropriate to the domain rather than binary floating-point numbers or assuming every monetary value fits in an `int`.

## 5. Distinguishing Input Format Errors, EOF, and I/O Errors

These three cases must be handled separately because their meanings differ:

| Situation | Signal | Typical Handling |
|---|---|---|
| User enters invalid format | `NumberFormatException` when parsing | Display guidance and prompt for re-entry |
| User ends input | `readln` returns `null` | Stop reading input, exit program, or cancel current operation |
| Error occurred while reading data | `IOError` | Display an appropriate error and stop the read operation |

`IOError` is an `Error`, not a checked exception. Nevertheless, catching this specific error type at the I/O boundary allows a console program to show a clear message. Avoid catching `Error` too broadly, as that can mask serious JVM errors or programming bugs.

Do not use a special string or value like `-1` to represent EOF if `-1` could also be valid data. Using `null` from `readln` or an explicit result type avoids confusion.

## 6. Do Not Mix Multiple Reading Mechanisms on `System.in`

After the first call to `IO.readln`, `IO` initializes a charset decoder and may buffer additional bytes from `System.in`. Therefore, the API documentation specifies that continuing to use `System.in` via another reading mechanism afterward has undefined behavior.

In the same program, avoid mixing:

- `IO.readln()` with `Scanner(System.in)`.
- `IO.readln()` with a `BufferedReader` wrapping `System.in`.
- `IO.readln()` with manually reading bytes from `System.in`.

Choose one reading mechanism for all of standard input. If a program needs complex parsing, special formatting, or byte reading, design the entire input flow with the appropriate API from the start rather than switching back and forth between multiple readers.

`IO.readln` reads line by line and strips line terminators. The charset is chosen from the `stdin.encoding` property; if the property does not exist or the specified charset cannot be loaded, UTF-8 is used as the default. Invalid byte sequences are replaced with the charset's replacement character.

## 7. When to Use `IO` and When Another API Is Needed?

`java.lang.IO` is suitable for small console programs that need to read and write line-oriented text. It is not a general-purpose API for every kind of I/O.

| Need | Suitable API |
|---|---|
| Read a line from the console | `IO.readln()` |
| Display a prompt and read a line | `IO.readln(prompt)` |
| Print console messages | `IO.print/println` |
| Read and write text files | `Files` with an explicit charset, or an appropriate reader/writer |
| Read binary data | `InputStream`, `ByteBuffer`, or specialized I/O APIs |
| Network communication | `java.net.http` or an appropriate socket API |
| Password input without echoing characters | `System.console().readPassword()` when the environment provides a console |

If you need password input, do not use `IO.readln` because characters typed by the user are sent through the regular console stream. `System.console()` may return `null` inside an IDE, service, or environment without an interactive console; handle that case before calling `readPassword`.

`System.out.println` and `System.in` remain valid APIs for cases requiring lower-level control. `IO` is a convenience for line-oriented console I/O, not a reason to replace all other I/O APIs.

## 8. Versions and the Stable/Preview Boundary on Modern JDKs

As of November 25, 2026:

- JDK 27 is the latest feature release, GA on September 15, 2026.
- JDK 25 is the latest LTS.
- Compact Source Files and Instance Main Methods (JEP 512) has been a final feature since Java 25. `java.lang.IO` has been a stable class in `java.lang` since Java 25.
- Scoped Values (JEP 506) has also been final since Java 25. `ScopedValue` is useful when passing immutable contextual data across method calls within an execution scope; a console program reading line by line does not need it.
- Structured Concurrency is still a preview API on JDK 27 under JEP 533 (Seventh Preview). Do not treat `StructuredTaskScope` as a stable API, and there is no need to introduce it into a sequential console program.

If another application actually tries `StructuredTaskScope` on JDK 27, preview must be enabled for both compiling and running:

```bash
javac --enable-preview --release 27 Example.java
java --enable-preview Example
```

Previews apply only to the corresponding JDK release; class files depending on a preview of one release are not compatible artifacts to run on another JDK release. The `IO` examples in this article have been stable since Java 25, so they do not use these flags.

Historical note: `IO` previously appeared as a preview in the `java.io` package in Java 22–24. The stable API since Java 25 moved to `java.lang.IO` and uses `System.in/System.out`. When writing new code, use the final API of JDK 25 and later rather than copying imports or assumptions from old preview examples.

## Conclusion

For small command-line programs, `IO.readln` reads data line by line, `IO.print/println` writes output, and `java.lang.IO` provides a concise approach that has been stable since Java 25. You should distinguish empty strings, EOF (`null`), format errors (`NumberFormatException`), and I/O errors (`IOError`).

Validate data directly at the parsing point, catch only expected exception types, stop cleanly on EOF, and do not mix multiple `System.in` reading mechanisms. Organizing code this way keeps console programs concise while handling common input scenarios on modern JDKs.

## References

- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506)
- [JEP 533: Structured Concurrency (Seventh Preview), JDK 27](https://openjdk.org/jeps/533)
- [Java SE 27 API — java.lang.IO](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IO.html)
- [Java SE 27 API — java.io.IOError](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/IOError.html)
- [Java SE 27 API — java.lang.ScopedValue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html)
- [Oracle Java 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [Oracle Java 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [JEP 12: Preview Features](https://openjdk.org/jeps/12)

# Using IO to Read Input and Print Output in Small Programs

## Learning Objectives

In **Java 25**, you can create a **compact source file** with just a `void main()` method, then read input and print output through the static methods of **`java.lang.IO`**. You do not need to declare a `public class` just to run a short example, nor do you need to instantiate a `Scanner` just to read a line of text.

This content is part of the **Compact Source Files** chapter in module **JAVA_VERSION_JAVA25**. Within the scope of learning Java 25 capabilities still applicable to modern Java development, this lesson focuses on **command-line IO**, handling valid input, end-of-stream (EOF), running via terminal/pipes, and knowing when to switch to specialized I/O APIs.

After this lesson, learners will be able to:

1. Explain the role of `java.lang.IO` and its relationship to compact source files in Java 25.
2. Correctly use **five methods**: `IO.print(Object)`, `IO.println(Object)`, `IO.println()`, `IO.readln()`, and `IO.readln(String)`.
3. Distinguish a blank line from EOF; never treat `null` as a valid string.
4. Convert `String` input to numbers, check syntax errors, and handle integer overflow.
5. Run programs interactively or feed data from stdin using pipes and file redirection.
6. Choose output conventions appropriate for interactive user-facing programs vs. automated batch programs.
7. Avoid confusing Java 25's official API with syntax from older preview releases.

> **Environment requirement:** **JDK 25 or later** with JEP 512 finalized. Run `java -version` and `javac -version` to confirm the actual tool versions. Examples in this lesson do not require `--enable-preview`. Printed output may vary in character encoding or paths if your terminal uses a different charset or display setup.

## 1. Why does Java 25 have `java.lang.IO`?

Previously, to explain a program that reads a name and prints a greeting, learners had to encounter `class`, `public static void main(String[] args)`, `System.in`, `System.out`, and stream reader classes early on. Those APIs remain valid and important, yet they lengthen exercises that only need a single line of input.

**JEP 512 — Compact Source Files and Instance Main Methods** became an official feature in Java 25. Alongside compact source file syntax, Java 25 provides **`java.lang.IO`** offering simple operations on **standard input** and **standard output**.

Example `Hello.java`:

~~~java
// Java 25 — Hello.java
void main() {
    IO.println("Hello Java 25!");
}
~~~

Run in the directory containing the file:

~~~bash
java -version
java Hello.java
~~~

Output:

~~~text
Hello Java 25!
~~~

Here:

- `void main()` is a valid **instance main method** in Java 25.
- The compiler creates an implicitly declared class for the compact source file; Java still organizes code inside classes.
- `IO` resides in package **`java.lang`**, so it can be referenced by simple name without `import java.lang.IO;`.
- The **static methods of `IO` are not automatically imported**; you must write `IO.println(...)`, not bare `println(...)` unless you add an explicit static import.

`IO` is not exclusive to compact source files. An ordinary Java class in Java 25 can also use `IO.readln` or `IO.println`. Combining it with compact syntax simply makes examples easier to read.

## 2. Five methods of `java.lang.IO`

According to the **Java SE 25 API Specification**, class `java.lang.IO` has the following static methods:

| Method | Purpose | Key detail |
|---|---|---|
| `IO.print(Object value)` | Prints the string representation of a value to stdout | Does **not** append a line terminator |
| `IO.println(Object value)` | Prints a value followed by a line break | Equivalent to `System.out.println(value)` per spec |
| `IO.println()` | Prints only a line terminator | Useful for creating a blank line |
| `IO.readln()` | Reads a line from stdin | Returns `String`, or `null` at EOF |
| `IO.readln(String prompt)` | Prints a prompt then reads a line from stdin | Equivalent to printing the prompt with `print` then calling `readln()` |

Example `Output.java`:

~~~java
void main() {
    IO.print("Result: ");
    IO.println(42);
    IO.println();
    IO.println("Done");
}
~~~

Output:

~~~text
Result: 42

Done
~~~

On the first line, `IO.print("Result: ")` **does not break the line**; therefore `42` prints on the same line. `IO.println()` takes no arguments and creates a blank line between the two output sections.

### 2.1. Printing numbers, strings, booleans, and objects

`print(Object)` and `println(Object)` take one parameter of type `Object`. You can pass strings, boolean values, integers, or other objects; primitive types are boxed when necessary.

~~~java
void main() {
    int count = 5;
    double price = 12.5;
    boolean available = true;

    IO.println("Quantity: " + count);
    IO.println("Unit price: " + price);
    IO.println("In stock: " + available);
    IO.println((Object) null);
}
~~~

The last line prints the text `null`, without throwing `NullPointerException` merely from passing a `null` reference to `println(Object)`. However, when **receiving `null` from `readln()`**, you must handle EOF logic before calling methods such as `trim()`, `strip()`, or `isBlank()` on that variable.

To format numbers or text, you can use current Java APIs such as `String.format(...)` or `"...".formatted(...)`, then pass the resulting string to `IO.println`. **`IO` has no `printf` method** in Java 25; `System.out.printf` remains valid when direct format control is needed.

### 2.2. `readln(prompt)` does not automatically append a newline to the prompt

File `Ask.java`:

~~~java
void main() {
    String name = IO.readln("What is your name? ");
    IO.println("Received: " + name);
}
~~~

An interactive session may display:

~~~text
What is your name? Lan
Received: Lan
~~~

The `Lan` part on the first line is **user input**, and whether the terminal echoes typed characters depends on the terminal environment. `IO.readln("What is your name? ")` only writes the prompt to stdout and then reads; it does not automatically append `\n` to the prompt.

An equivalent way to write it:

~~~java
void main() {
    IO.print("What is your name? ");
    String name = IO.readln();
    IO.println("Hello, " + name);
}
~~~

Using `IO.readln("...")` is typically more concise in small Q&A programs. For automated processing via pipes, consider **not printing prompts to stdout**, because stdout is usually output data consumed by another program.

## 3. Name input program handling EOF and blank lines

A call to `IO.readln()` returns:

- **A `String` without line-termination characters** when a line is read.
- **An empty string `""`** when the user merely presses Enter on a blank line.
- **`null`** when the end of stream (EOF) is reached without reading any characters.

These are three distinct situations. If code writes `name.strip()` right after `IO.readln()`, an empty stream from a pipe or file can trigger a `NullPointerException`.

Example `Greeting.java`:

~~~java
void main() {
    String input = IO.readln("Enter name: ");

    if (input == null) {
        IO.println("No input (EOF).");
        return;
    }

    String name = input.strip();

    if (name.isEmpty()) {
        IO.println("Name cannot be blank.");
        return;
    }

    IO.println("Hello, " + name + "!");
}
~~~

Step-by-step explanation:

1. Read a line of input via `readln`.
2. Check for EOF **before** calling any method on the string.
3. Use `strip()` to remove leading/trailing whitespace according to Java's Unicode definition; inner characters remain untouched.
4. Handle empty lines after stripping whitespace.
5. Print a friendly result and exit.

These steps form the basis for small input exercises and remain useful later when moving logic into ordinary classes, web controllers, or services. String validation logic does not depend on compact source files.

### 3.1. How is EOF produced?

EOF is not the user typing the text `"EOF"`. It is a state of the **input stream**. Examples on Linux/macOS:

~~~bash
printf 'Lan\n' | java Greeting.java
printf '' | java Greeting.java
printf '\n' | java Greeting.java
~~~

Their respective meanings:

- Input with one line `Lan` → greeting.
- Input with zero bytes → `readln` returns `null`, prints EOF message.
- Input with one blank line → `readln` returns `""`, reports blank name.

On Windows PowerShell, you can pipe a string:

~~~powershell
"Lan" | java Greeting.java
~~~

In an interactive terminal, how EOF is sent depends on the OS and terminal (usually Ctrl+D on Unix-like systems or Ctrl+Z followed by Enter on Windows console). Prefer testing with pipes/files to reproduce cases deterministically.

> **Testing note:** when redirecting input, the prompt from `IO.readln("Enter name: ")` can still appear on stdout. Thus stdout will not necessarily contain only the greeting line. If using automated output comparison tools, design a dedicated command-line interface for batch mode.

## 4. Safely reading integers from a line

`IO.readln` **always returns a string**; it does not automatically convert to `int`, `double`, or `BigDecimal`. Convert types explicitly and distinguish:

- No input line (`null`).
- Blank line containing only whitespace.
- Non-numeric line (`NumberFormatException`).
- Number too large or too small for the target type.
- Values outside business range despite valid syntax.

An unsafe example:

~~~java
void main() {
    int age = Integer.parseInt(IO.readln("Age: "));
    IO.println("Your age: " + age);
}
~~~

This snippet easily fails on EOF, input `abc`, or an oversized value. It is acceptable for quick illustration, but should not be used as a template for programs handling real data.

### 4.1. Writing a retry-capable integer input method

File `Sum.java`:

~~~java
Integer readInteger(String prompt) {
    while (true) {
        String line = IO.readln(prompt);

        if (line == null) {
            return null; // EOF: cannot continue prompting for input.
        }

        String text = line.strip();

        if (text.isEmpty()) {
            IO.println("Please enter an integer.");
            continue;
        }

        try {
            return Integer.valueOf(text);
        } catch (NumberFormatException exception) {
            IO.println("Invalid value, please try again.");
        }
    }
}

void main() {
    Integer first = readInteger("First number: ");
    if (first == null) {
        IO.println("End of input reached, stopping program.");
        return;
    }

    Integer second = readInteger("Second number: ");
    if (second == null) {
        IO.println("End of input reached, stopping program.");
        return;
    }

    try {
        int sum = Math.addExact(first, second);
        IO.println("Sum: " + sum);
    } catch (ArithmeticException exception) {
        IO.println("Sum exceeds 32-bit integer range.");
    }
}
~~~

Interactive run:

~~~bash
java Sum.java
~~~

Sample session:

~~~text
First number: abc
Invalid value, please try again.
First number: 12
Second number: 30
Sum: 42
~~~

**Why is each part needed?**

- `while (true)` allows retrying when input format is invalid.
- `null` is used specifically as the EOF signal; the method exits instead of looping forever.
- `Integer.valueOf(text)` checks syntax and 32-bit integer range; it can throw `NumberFormatException`.
- `Math.addExact` detects **addition overflow**, a distinct error from malformed input numbers.
- `try/catch` wraps only the scope that can fail conversion/addition; it does not swallow every exception and continue unconditionally.

In larger programs, extract conversion and validation into independently testable logic, leaving `IO` solely for the user interaction layer.

### 4.2. Reading monetary values

Do not use `double` as the canonical source of value for monetary calculations requiring decimal precision. Modern Java includes `BigDecimal` in `java.math` (part of `java.base`):

~~~java
void main() {
    String input = IO.readln("Product price (e.g. 12.50): ");

    if (input == null || input.isBlank()) {
        IO.println("No valid price provided.");
        return;
    }

    try {
        BigDecimal price = new BigDecimal(input.strip());

        if (price.signum() < 0) {
            IO.println("Price cannot be negative.");
            return;
        }

        IO.println("Entered price: " + price.toPlainString());
    } catch (NumberFormatException exception) {
        IO.println("Price is not in a valid decimal format.");
    }
}
~~~

Because compact source files automatically import public types from `java.base` on demand, the name `BigDecimal` works directly. If transitioning to an ordinary source file, import `java.math.BigDecimal` explicitly or use its fully qualified name.

In real payment systems, currency units, decimal separators, scale, rounding modes, and business validations must be defined; `new BigDecimal(text)` only handles string parsing, not pricing rules.

## 5. Reading multiple lines until EOF

For line-oriented input, `IO.readln()` works well for reading data continuously until the stream ends. File `CountLines.java`:

~~~java
void main() {
    long nonBlankLines = 0;

    String line;
    while ((line = IO.readln()) != null) {
        if (!line.isBlank()) {
            nonBlankLines++;
        }
    }

    IO.println("Non-blank lines: " + nonBlankLines);
}
~~~

Run with piped data:

~~~bash
printf 'Java\n\nSpring\nJDK 25\n' | java CountLines.java
~~~

Output:

~~~text
Non-blank lines: 3
~~~

Why is this pattern useful?

- `readln()` prints no prompt: stdout contains only the result.
- Blank lines are not mistaken for EOF; the loop continues until `readln()` returns `null`.
- Reusable by supplying stdin from a terminal, file, or another program.

Redirect a text file into stdin on a terminal supporting redirection:

~~~bash
java CountLines.java < input.txt
~~~

`IO` itself does not enforce data size limits or read timeouts. A program reading all of stdin line by line will wait indefinitely if the sender never closes the stream or the user never sends EOF. For services accepting untrusted input, design appropriate bounds and timeouts rather than relying on an unbounded loop.

### 5.1. How are line endings handled?

`IO.readln()` returns content **excluding line-termination characters**. Input commonly uses LF (`\n`), CR (`\r`), or CRLF (`\r\n`), and the API returns the read line `String` without those line separators.

For example, when reading a file containing:

~~~text
A
B
~~~

Successive reads yield `"A"`, `"B"`, and then `null`. Do not manually `substring` to strip a newline: doing so can chop off the last character of valid data.

## 6. Building an interactive menu with `IO.readln` and `IO.println`

A small program can combine output, input, and `switch` to build a menu. Example `Menu.java`:

~~~java
void showMenu() {
    IO.println();
    IO.println("=== SMALL PROGRAM ===");
    IO.println("1. Show greeting");
    IO.println("2. Show current timestamp");
    IO.println("0. Exit");
}

void main() {
    while (true) {
        showMenu();

        String choice = IO.readln("Choose option: ");

        if (choice == null) {
            IO.println("End of input (EOF).");
            return;
        }

        switch (choice.strip()) {
            case "1" -> IO.println("Hello from Java 25!");
            case "2" -> IO.println(Instant.now());
            case "0" -> {
                IO.println("Goodbye!");
                return;
            }
            default -> IO.println("Invalid choice.");
        }
    }
}
~~~

`Instant` belongs to `java.time` in `java.base`, so compact source files can use it without explicit imports. The `switch` statement with `->` has been official Java syntax from earlier releases and remains supported in Java 25.

An important practical detail is the `choice == null` branch. Simply comparing `choice.equals("0")` without checking EOF can throw `NullPointerException` when the user closes stdin.

There is no need to call `System.exit(0)` to exit a simple menu: `return` from `main` already terminates the program in this example. In larger applications with open resources, exiting should follow the corresponding lifecycle.

## 7. Using `main(String[] args)` to support batch mode

Interactive programs and piped programs have different output requirements:

- For **users in a terminal**, prompts like `"Enter name: "` make interaction clear.
- For **a pipeline or script**, prompts often cause trouble because they mix into stdout data.

In Java 25, a compact source file can declare `void main(String[] args)` instead of `void main()`.

Example `Normalize.java`:

~~~java
void main(String[] args) {
    boolean batch = args.length == 1 && args[0].equals("--batch");

    String line = batch
            ? IO.readln()
            : IO.readln("Enter product code: ");

    if (line == null || line.isBlank()) {
        System.err.println("Missing input data.");
        return;
    }

    String normalized = line.strip().toUpperCase(Locale.ROOT);
    IO.println(normalized);
}
~~~

Interactive run:

~~~bash
java Normalize.java
~~~

Batch run on Linux/macOS:

~~~bash
printf '  ab-21 \n' | java Normalize.java --batch
~~~

Stdout output in batch mode:

~~~text
AB-21
~~~

Here `Locale.ROOT` avoids machine locale dependence when uppercasing identifier codes. For automated output, use `System.err.println` for errors so error messages do not mix with stdout results. `System.err` remains a current API and is not replaced by `IO`.

**Example limitation:** if command-line arguments are incorrect, `batch` becomes false and the program falls back to interactive mode. In a real tool, explicitly validate the number/values of arguments and print usage instructions; do not silently fall back on unexpected arguments.

## 8. Charsets, stream redirection, and things not to mix

### 8.1. How `IO.readln` decodes input in Java 25

According to the **`java.lang.IO`** specification:

- `readln()` and `readln(String)` read bytes from **`System.in`** and decode them into characters.
- The charset is chosen from the system property **`stdin.encoding`**.
- If the property is absent or the charset cannot be loaded, the reader uses **UTF-8** as a fallback.
- Malformed or unmappable bytes may be replaced by the charset's replacement string rather than preserved as raw bytes.
- Decoder setup occurs on the **first `readln` call**.

This matters when piping Vietnamese or non-ASCII text files: the piped file's encoding must match the decoder configuration. Do not assume stdin and stdout always use the same charset merely because both go through `IO`; `IO.print`/`IO.println` behave like `System.out` methods.

If a program requires strict encoding control, byte-level parsing, binary handling, charset error policies, or buffer sizing, choose dedicated APIs such as `InputStream`, `Reader`, or `Files` with explicit charsets and error policies.

### 8.2. Do not mix `IO.readln` with other ways of reading `System.in`

This constraint is **documented in the Java SE 25 API Specification**:

> `readln` may buffer additional bytes from `System.in`. After the first call to `readln`, continuing to use `System.in` by other means has unspecified behavior.

Example of **what not to do**:

~~~java
void main() {
    String first = IO.readln();

    // DO NOT: mix two readers on the same System.in.
    Scanner scanner = new Scanner(System.in);
    String second = scanner.nextLine();

    IO.println(first + " / " + second);
}
~~~

`Scanner` remains a valid Java API; the issue here is **mixing two consumers on the same stream after `IO` has set up buffering**. To read multiple lines, stick to one strategy throughout:

- Use only `IO.readln` for short programs.
- Or use dedicated `Scanner`/`BufferedReader`/`InputStreamReader` from start to finish if more features are needed.

Do not create a new `Scanner` for each input expecting safe buffer sharing; that can also cause issues and complicate resource management.

### 8.3. Do not use `IO.readln` for secrets

`IO.readln` provides no mechanism to **mask typed characters** or clear sensitive memory. In standard terminals, passwords entered via `readln` may appear on screen. When interactive password input is required, use an appropriate mechanism such as `Console.readPassword` if a console exists and is designed for that case, or use your application's secret manager/authentication flow.

Never print passwords, access tokens, or personal data via `IO.println`, logs, or CI output just to debug an example.

## 9. How does `IO` differ from `System.out`, `Scanner`, and `Console`?

Do not teach that older APIs are obsolete just because `IO` arrived in Java 25. They serve **different scopes**.

| Tool | Best suited for | Limitations to know |
|---|---|---|
| `java.lang.IO` | Single-line input, printing results, small CLIs, compact source files | Few methods; does not replace complex parsing or secure prompts |
| `System.out`/`System.err` | Standard/error output and formatted output | Input requires another API |
| `Scanner` | Token splitting, multi-type parsing, simple structured data | Requires understanding delimiters, locale, lifetime, and buffering |
| `BufferedReader` | Controlled line reading paired with Reader/charset | Must choose source and manage resources manually |
| `java.io.Console` | Console terminals, supported password reading | `System.console()` can be `null` in IDEs, pipes, or CI |
| `Files` / NIO.2 | Files, Paths, charsets, I/O resources | Requires explicit `IOException` and path handling |

For instance, a program invoked via a **pipe** can still use `IO.readln` because it reads from `System.in` without needing an interactive console. That is an advantage of `IO` for small shell tools. By contrast, `Console` is not always present in automated environments.

### 9.1. When should you move beyond compact source files?

If a program needs multiple files, named packages, public classes, unit tests across components, dependency injection, complex network/file I/O, or integration into a library, refactor into ordinary Java classes with clear responsibilities.

I/O logic should sit at the program boundary; business computation can move into pure methods or dedicated classes. For instance, a discount calculation should not call `IO.readln` directly inside a function meant to be unit tested. Separating input, validation, calculation, and output makes transitioning from a learning program to a modern application much easier.

## 10. Misconceptions from old preview releases

JEP 512 became **official in Java 25**. In Java 23/24 preview documentation, the `IO` class and its import rules differed from the finalized release.

| Misconception | Rule to follow in Java 25 |
|---|---|
| Must enable `--enable-preview` for compact source files | **Not** needed; JEP 512 is final in Java 25 |
| Use `java.io.IO` | Use **`java.lang.IO`** |
| Can automatically call `println("Hello")` in compact files | Must call **`IO.println("Hello")`** or add an explicit static import |
| `IO.readln` works only when `System.console()` is non-null | Java 25 API uses **`System.in`**, works with pipes/redirection |
| `IO.print` also adds a newline | **No**; only `IO.println` adds a newline |
| `IO.readln` returns an empty string at end of file | EOF returns **`null`**; a blank line returns `""` |
| Using `IO` means no exception handling or validation is needed | Still must handle bad input and EOF; `readln` can throw `IOError` on I/O failure |

Compile-time errors or unexpected runtime behavior can come from running a different JDK than intended. Do not adopt preview syntax merely because you saw it in an older blog post; verify against the **Java SE 25 API Specification** and the finalized JEP.

### 10.1. Common errors

| Symptom | Likely cause | Fix |
|---|---|---|
| `cannot find symbol: IO` | JDK/source level does not support `java.lang.IO` | Check `java -version`, `javac -version`, and Java 25 toolchain |
| `cannot find symbol: println` | Calling `println` without `IO.` or explicit import | Change to `IO.println(...)` |
| `NullPointerException` when calling `strip()` | Did not check EOF from `readln` | Compare `line == null` first |
| `NumberFormatException` | Non-numeric input or out of type range | Normalize/validate string and prompt to retry |
| Integer sum unexpectedly negative | `int` overflow | Use `Math.addExact`, `long`, or an appropriate type |
| Lost lines when using `Scanner` after `IO.readln` | Mixing buffers of two readers | Use one reading mechanism consistently |
| Prompts mixed into piped data | Using `readln(prompt)` in batch mode | Use `readln()` and a clean output contract |
| Garbled non-ASCII/Vietnamese text from file | Stdin charset mismatches configuration | Check file encoding, `stdin.encoding`, and data source |
| Program hangs despite sending data | Missing newline or EOF; stream still open | Ensure sender finishes the line and closes stdin |
| Old tutorial example fails to run | Example uses pre-Java 25 preview syntax | Check against JEP 512 and the official API |

## 11. Test matrix for small programs

You do not need a large framework to test the programs in this lesson. While practicing, run the following cases with a Java 25 process and record **stdout**, **stderr**, **exit code**, and the sent input.

| ID | Program | Input | Expected result |
|---|---|---|---|
| T1 | `Hello.java` | No stdin needed | Prints greeting, exits normally |
| T2 | `Output.java` | No stdin needed | `print` stays on same line as value and `println()` adds a blank line |
| T3 | `Greeting.java` | `Lan` | Prints `Hello, Lan!` |
| T4 | `Greeting.java` | Single blank line | Reports blank name, not EOF |
| T5 | `Greeting.java` | Empty stdin (immediate EOF) | Reports no input, no NPE |
| T6 | `Sum.java` | `12`, `30` | Prints sum 42 |
| T7 | `Sum.java` | `abc`, `12`, `30` | Prompts to retry then prints 42 |
| T8 | `Sum.java` | `2147483647`, `1` | Detects addition overflow |
| T9 | `CountLines.java` | 3 non-blank lines with one blank line | Prints non-blank line count 3 |
| T10 | `Menu.java` | Choice `0` | Exits without infinite loop |
| T11 | `Menu.java` | EOF before choice | Prints EOF message then exits |
| T12 | `Normalize.java --batch` | `  ab-21 ` | Prints only `AB-21` on stdout, no prompt |

### 11.1. End-to-end shell test suggestions

On Linux/macOS:

~~~bash
printf '12\n30\n' | java Sum.java
printf 'abc\n12\n30\n' | java Sum.java
printf '2147483647\n1\n' | java Sum.java
printf '  ab-21 \n' | java Normalize.java --batch
~~~

Note that `Sum.java`'s prompts are printed to stdout when data arrives via a pipe; that is the **intended behavior of an interactive program**. For batch tools, keep stdout formatting stable so other scripts can parse it.

When automating output checks, compare after normalizing line endings if necessary rather than assuming Windows and Unix always use identical line separators.

## 12. Applied exercises

### Exercise 1 — Four-operation calculator

Create `Calculator.java` as a compact source file:

- Read two numbers via `IO.readln`.
- Read operator `+`, `-`, `*`, or `/`.
- Handle EOF, blank strings, invalid numbers, and division by zero.
- Print the result using `IO.println`.
- If using `double`, state precision limitations clearly. If using `BigDecimal`, choose explicit division and rounding policies.

**Completion criteria:** bad input does not terminate the program with an unhandled stack trace; clear messages are shown and edge cases are handled.

### Exercise 2 — Statistics from stdin

Write `Stats.java` using only `IO.readln()` to read lines of `integers` until EOF, then print:

- Count of valid lines.
- Sum of entered numbers.
- Count of skipped invalid lines.

Use `Long.parseLong` or a type suited to the data, and define how to handle sums that may exceed range. Test with empty stdin as well.

**Completion criteria:** never confuse EOF with an empty string, never loop infinitely when input ends, and ensure output can be consumed by another program.

### Exercise 3 — Refactor into a testable application

Convert `Sum.java` into an ordinary Java source file with a package:

- Create a `parseInteger(String)` or validation function separated from I/O.
- Write unit tests for the parser and addition (including overflow).
- Keep `IO.readln`/`IO.println` in the entry-point class if it remains a CLI.
- Explain why ordinary classes/packages fit better when code is reused.

**Completion criteria:** the application still reads and prints results properly, number-processing logic does not depend directly on stdin/stdout, and it can be tested independently.

## 13. Modern Java 25 checklist

Before finalizing a program using `java.lang.IO`, verify:

- [ ] JDK is version **25+**, requiring no preview flags for JEP 512.
- [ ] Compact source file has a valid `void main()` or `void main(String[] args)`.
- [ ] IO calls use `IO.` or an explicit static import; no old preview syntax copied.
- [ ] Properly distinguishes `print` (no newline) and `println` (with newline).
- [ ] Handles **`null` on EOF** and distinguishes it from blank lines.
- [ ] Input is validated before computation or resource access.
- [ ] Picks one stdin reading mechanism; never mixes `IO.readln` with `Scanner(System.in)` afterward.
- [ ] Considers charset and non-ASCII/Vietnamese output when reading from files or pipes.
- [ ] Batch mode does not mix prompts into stdout data; errors can go to stderr.
- [ ] Never reads passwords with normal echoed input or prints secrets to output.
- [ ] As the program grows, computation is separated from I/O and organized into appropriate classes/packages.

## Official References

- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): design and official status of compact source files, instance main, and `java.lang.IO`.
- [Java SE 25 API Specification — `java.lang.IO`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): **canonical source** for all five methods, EOF, `stdin.encoding`, and `System.in` usage restrictions.
- [Java SE 25 Language Guide — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): compact source examples and using `IO`.
- [Java SE 25 Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms final status and changes compared to pre-Java 25 previews.
- [Java SE 25 API Specification — `java.io.Console`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Console.html): appropriate option when interacting with a console terminal, including reading passwords.

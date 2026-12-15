# Basic Input and Output With Java 25 `java.lang.IO`

## 1. Objectives and Scope

This lesson belongs to the **Compact Source Programs** chapter in the `JAVA_VERSION_JAVA23` module. Although the ideas behind *implicitly declared classes* and *instance main methods* were prototyped around Java 23, the direct focus of this lesson is **basic input/output via `java.lang.IO` standardized in Java 25**, a mechanism that remains valuable on modern JDKs.

After this lesson, learners will be able to:

1. Properly use `IO.print(Object)`, `IO.println(Object)`, `IO.println()`, `IO.readln()`, and `IO.readln(String prompt)`.
2. Distinguish **printing without a newline**, **printing with line termination**, **prompting**, and **reading a line from standard input**.
3. Write compact source files with `void main()` and traditional class-based Java programs using the same API.
4. Understand why `IO` can be used without a package import in any Java 25+ source, yet its static methods **are not implicitly imported**.
5. Distinguish a blank line `""` from **EOF returning `null`**, parse numbers, and handle input errors appropriately.
6. Run via terminal, IDE, pipe/redirect; identify issues with charsets, buffering, and mixing `System.in` reading APIs.
7. Decide when to use `IO`, `Console`, `Scanner`, `BufferedReader`, or specialized file/binary APIs.
8. Migrate legacy Java 23–24 preview code to standard `java.lang.IO` on Java 25+ without carrying outdated syntax.

> **Current Status as of 29/11/2026:** **JEP 512 — Compact Source Files and Instance Main Methods** became **final/standard in Java 25**. The `java.lang.IO` class exists starting in Java 25 and remains applicable on newer JDKs; `--enable-preview` is not needed for `IO` or compact source files. Java 23 was a **non-LTS** release that has passed its regular update cycle: use a vendor-supported JDK for new code, and do not confuse old preview APIs with the current API.

**Scope:** `IO` is a small API for **line-oriented standard I/O** in lessons, short programs, and simple command-line tools; it is **not** a library for file reading, networking, password-safe input, or structured logging.

## 2. Distinguishing Java 23 Preview and Java 25 Final

| JDK | Milestone | Location of `IO` Class | Status and Usage |
|---|---|---|---|
| Java 23 | **JEP 477**, Implicitly Declared Classes and Instance Main Methods (Third Preview) | `java.io.IO` in preview | Compact source previously static-imported I/O methods implicitly |
| Java 24 | **JEP 495**, Simple Source Files and Instance Main Methods (Fourth Preview) | Preview `java.io.IO` | API/semantics not yet finalized |
| **Java 25** | **JEP 512**, Compact Source Files and Instance Main Methods | **`java.lang.IO`** | **Final**: write `IO.println(...)` or explicit static import |
| Java 26–27 | Uses the API standardized in 25 | `java.lang.IO` | No preview needed solely for `IO` or compact source |

**Three changes to remember:**

1. Java 25 moved the utility I/O class from **preview `java.io.IO`** to **standard `java.lang.IO`**.
2. Static methods of `IO` **are no longer implicitly imported** into compact source files; `println("Hi")` is not automatically valid—you must write `IO.println("Hi")` or add `import static java.lang.IO.println;`.
3. The Java 25 implementation reads/writes via **`System.in`/`System.out`**, without requiring the terminal to have an interactive console device.

This is why the lesson sits in the module examining the **evolution from Java 23**, yet concrete programming instructions rely on **Java 25+** rather than continuing to use unstable preview code. A Java 23 program using `java.io.IO` **cannot** be upgraded merely by keeping the source/binary unchanged and dropping the preview flag.

## 3. Actual API of `java.lang.IO`

Per the standard Java 25 Javadoc, `java.lang.IO` is a `final class` with these static methods:

| Method | Return Type | Effect | Notes |
|---|---|---|---|
| `IO.print(Object obj)` | `void` | Writes string form to `System.out` | **Does not** append newline |
| `IO.println(Object obj)` | `void` | Writes object and newline | Equivalent to `System.out.println(obj)` |
| `IO.println()` | `void` | Writes an empty line | Uses line separator |
| `IO.readln()` | `String` / `null` | Reads one line from `System.in` | Does not retain newline; EOF at start of line returns `null` |
| `IO.readln(String prompt)` | `String` / `null` | Prints prompt like `IO.print`, then reads a line | Prompt **does not** automatically append newline |

`IO.readln()` returns data **as a string**. There is no `IO.readInt()`, `IO.readDouble()`, `IO.printf()`, `IO.readPassword()`, or `IO.readFile()`. Parse numbers yourself, use `String.format`/`System.out.printf` for advanced formatting, or use dedicated I/O libraries.

### 3.1. Printing to Screen

Create compact program **`Print25.java`**:

```java
void main() {
    IO.print("Tổng = ");
    IO.println(3 + 4);
    IO.println();
    IO.println(true);
    IO.println((Object) null);
}
```

Output:

```text
Tổng = 7

true
null
```

`IO.print` **does not automatically end the line**, so `println(3 + 4)` continues on the same line. `IO.println()` with no arguments emits a blank line. For `null`, the method accepting `Object` prints the string representation `null`.

**Watch out for arrays and overloads:** `IO.println(new int[] {1, 2})` does not pretty-print numeric arrays; `IO.println` has only an `Object` overload, unlike the rich overload set of `PrintStream`. Use `Arrays.toString(...)` (or `List`) when wanting to display elements, for example:

```java
void main() {
    int[] values = {1, 2, 3};
    IO.println(Arrays.toString(values));
}
```

Java 25 compact source files auto-import public **types** from `java.base`, including `java.util.Arrays`. Source inside an ordinary class requires `import java.util.Arrays;` to use that simple name.

### 3.2. Reading a Line

`IO.readln()` reads characters up to a line terminator (e.g. Enter) or EOF; the line terminator **is not included in the result**. It **does not auto-trim** whitespace. Distinction table:

| Input | `readln` Result | Proper Handling |
|---|---|---|
| `Lan` then Enter | `"Lan"` | Usable directly |
| `  Lan  ` then Enter | `"  Lan  "` | `strip()` if the app wants outer whitespace removed |
| Enter only | `""` | Empty line, **not** EOF |
| EOF before any character of the line | `null` | End processing or report EOF |
| `42` then Enter | `"42"` | If needing a number, parse via `Integer.parseInt` |
| Input read failure | Throws `java.io.IOError` | Distinguish I/O errors from malformed data |

A line `"  "` with two spaces is **not empty** per `isEmpty()`, yet **is blank** per `isBlank()`. When sanitizing input, pick the method matching business logic; do not blindly lump `null` and `""` into the same message.

### 3.3. Input Prompts

`IO.readln("Tên: ")` does two steps: **prints `"Tên: "` without trailing newline**, then reads. Equivalent to:

```java
IO.print("Tên: ");
String name = IO.readln();
```

Do not put `\n` inside the prompt unless genuinely wanting the prompt on its own line. When **piping** data from a file, the keyboard does not echo typed characters; thus the prompt and subsequent output may appear on the same line. This is a presentation difference, **not misreading input**.

### 3.4. Behaviors You Should Not Guess

- `IO.println` writes lines per `System.out.println`; `IO.print` writes without adding a line separator.
- `IO.readln` can **block** while waiting for a line or EOF; it sets no automatic timeout.
- `IO.readln` **does not validate data**: parsing, range checks, masking, and error handling are the application's job.
- `readln` does not require `System.console() != null`; it reads from `System.in` and works with pipes/redirects.
- `IO` does not manage echo-masked passwords, nor does it offer whitespace token-splitting methods like `Scanner`.

## 4. Hello World Example in a Compact Source File

Create **`Hello25.java`**:

```java
void main() {
    IO.println("Xin chào từ Java 25!");
}
```

Run:

```bash
java --version
javac --version
java Hello25.java
```

Expected:

```text
Xin chào từ Java 25!
```

**Why is the code valid?**

- The compact source file has a `void main()` method at file level, with no enclosing `class` declaration. The compiler generates an **implicitly declared class** in the unnamed package.
- `main()` can be an **instance main** and needs neither `public static` nor `String[] args` in this example.
- `IO` is available by **simple class name** because it belongs to `java.lang`, a package implicitly imported in every Java source.
- There is **no** implicit static import for `println`; writing `IO.println(...)` is required unless using `import static`.
- `java Hello25.java` performs a source-file launch (compile then run), needing no separate `javac` step.

You can also compile and then run:

```bash
javac --release 25 Hello25.java
java Hello25
```

`--release 25` uses Java 25 APIs/syntax and emits a class-file typically with major **69**. When the target JVM is only Java 23 (major **67**), Java 25 classes **cannot** run on it. `javac --release 23 Hello25.java` on a newer compiler **does not** backport `java.lang.IO`; nor is it valid when using Java 25 compact source syntax not finalized in target 23.

> **No `--enable-preview` is needed when using only compact source files and `java.lang.IO` on Java 25+.** Enabling that flag on newer JDKs merely from reading an old preview tutorial misidentifies the feature's status.

## 5. Using `IO` With Ordinary Classes and Static Imports

`java.lang.IO` **is not restricted to compact source files**. Create **`NamedHello25.java`**:

```java
public final class NamedHello25 {
    public static void main(String[] args) {
        IO.print("Xin chào, ");
        IO.println(args.length == 0 ? "khách" : args[0]);
    }
}
```

Compile/run on JDK 25+:

```bash
javac --release 25 NamedHello25.java
java NamedHello25
java NamedHello25 Lan
```

Corresponding output:

```text
Xin chào, khách
Xin chào, Lan
```

These are **two separate runs**, each printing one line. `IO` works without `import java.lang.IO;` because Java always implicitly imports public types in `java.lang`; you do not need to write a compact program to access this API.

### 5.1. Static Methods Are Not Implicitly Imported

If you write in **`Wrong25.java`**:

```java
void main() {
    println("Hello");
}
```

the Java 25 compiler may report `cannot find symbol: method println(String)`. Fix with **`IO.println("Hello")`** — the clearest approach.

Or explicitly import the method. File **`StaticHello25.java`**:

```java
import static java.lang.IO.println;

public final class StaticHello25 {
    public static void main(String[] args) {
        println("Xin chào với static import!");
    }
}
```

`import static java.lang.IO.*;` is also allowed by Java, though heavy use of wildcard static imports can cause name collisions and obscure origin. **Do not** assume compact source files automatically import all methods from `java.lang.IO` just because Java 23 preview used to do so with `java.io.IO`.

### 5.2. Compact Source Files Import Types More Broadly

A Java 25 compact source file is treated as having an **on-demand module import of `java.base`**. Therefore, besides `String` and `IO`, the following uses `List` without `import java.util.List;`:

```java
void main() {
    List<String> names = List.of("Lan", "Minh", "An");
    IO.println("Số người = " + names.size());
}
```

The version **inside an ordinary class** needs `import java.util.List;` or an equivalent valid import:

```java
import java.util.List;

public final class NamedList25 {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        IO.println(names.size());
    }
}
```

**Distinction to keep clear:** compact source auto-imports **public type names** from packages exported by `java.base`; that **does not** mean auto static-importing methods from `IO`. If two type names collide, explicit imports or fully qualified names are still required.

## 6. Reading a Name: Prompts, Blank Input, and EOF

Create **`Greet25.java`**:

```java
void main() {
    String name = IO.readln("Tên của bạn: ");

    if (name == null) {
        IO.println();
        IO.println("Đã hết dữ liệu đầu vào (EOF).");
        return;
    }

    String cleaned = name.strip();
    if (cleaned.isEmpty()) {
        IO.println("Bạn chưa nhập tên.");
        return;
    }

    IO.println("Xin chào, " + cleaned + "!");
}
```

Run interactively:

```bash
java Greet25.java
```

Example where the user types `Lan` and presses Enter:

```text
Tên của bạn: Lan
Xin chào, Lan!
```

**This shows interactive terminal rendering:** the `Lan` on the first line was typed by the user and echoed by the terminal, **not `IO.readln` printing the input back**.

### 6.1. Using Pipes to Test Without Typing

Linux/macOS or POSIX terminal:

```bash
printf 'Lan\n' | java Greet25.java
printf '\n' | java Greet25.java
printf '' | java Greet25.java
```

With piped input `Lan`, output may look like:

```text
Tên của bạn: Xin chào, Lan!
```

Because pipes **do not echo `Lan` and Enter**; the prompt has no automatic newline. This is a display difference, **not** incorrect behavior. With a blank line, output is `Bạn chưa nhập tên.`; with EOF, execution enters the `name == null` branch.

In Windows PowerShell, you can use:

```powershell
"Lan" | java Greet25.java
"" | java Greet25.java
```

To test true EOF, pass an empty file as standard input via an appropriate command runner, or enter your terminal's EOF signal. Unlike POSIX, PowerShell pipeline commands have their own encoding/line-ending rules: for Vietnamese Unicode data, verify terminal encoding rather than treating display differences as bugs in the application's logic.

### 6.2. Explaining the Three States

| State | `name == null` | `name.isEmpty()` | `name.isBlank()` |
|---|---:|---:|---:|
| EOF before reading characters | **true** | Must not call (NullPointerException) | Must not call |
| User pressed Enter only, `""` | false | **true** | **true** |
| Entered three spaces, `"   "` | false | false | **true** |
| Entered `" Lan "` | false | false | false |

**Always check `null` before calling `strip()`/`isBlank()`/`length()`**. `String.strip()` creates a new string, stripping leading/trailing Unicode whitespace; such normalization should match business rules (names may need internal spaces preserved).

## 7. Reading Numbers and a Simple Validation Loop

`IO.readln` **does not parse numbers**. Write **`Number25.java`**:

```java
void main() {
    while (true) {
        String line = IO.readln("Nhập số nguyên từ 0 đến 120 (q để thoát): ");

        if (line == null) {
            IO.println();
            IO.println("Kết thúc đầu vào.");
            return;
        }

        String value = line.strip();
        if (value.equalsIgnoreCase("q")) {
            IO.println("Đã thoát.");
            return;
        }

        if (value.isEmpty()) {
            IO.println("Dòng trống; vui lòng nhập số.");
            continue;
        }

        try {
            int number = Integer.parseInt(value);
            if (number < 0 || number > 120) {
                IO.println("Số phải trong khoảng 0..120.");
                continue;
            }
            IO.println("Giá trị hợp lệ: " + number);
        } catch (NumberFormatException ex) {
            IO.println("Không phải số nguyên 32-bit hợp lệ.");
        }
    }
}
```

Run interactively with:

```bash
java Number25.java
```

Verify via pipe on POSIX:

```bash
printf 'abc\n200\n42\nq\n' | java Number25.java
```

Business responses (ignoring adjacent prompts when piped) must contain:

```text
Không phải số nguyên 32-bit hợp lệ.
Số phải trong khoảng 0..120.
Giá trị hợp lệ: 42
Đã thoát.
```

**Avoid infinite loops:** when a pipe runs out of data, `IO.readln` returns `null` and the program **returns**. Do not write `if (line == null) continue;`, because once EOF occurs, the loop would never terminate.

### 7.1. Why `strip()` Before `parseInt`?

`Integer.parseInt(" 42 ")` throws `NumberFormatException`. If requirements accept surrounding spaces around numbers, use `Integer.parseInt(line.strip())`. The program must still handle:

- Empty or whitespace-only strings.
- Letters, decimal points, or invalid characters.
- Values exceeding `int` range (very large numbers).
- Syntactically valid integers outside the 0..120 business range.

**Do not catch `NumberFormatException` and echo raw input containing sensitive data.** Generic messages and controlled event logging are safer.

### 7.2. Do Not Allow Unbounded Input Length in Public Services

`IO.readln` is a convenience for standard input; it does not provide built-in per-line character limits, deadlines/timeouts, or schema parsing. For untrusted data (especially servers/protocols), choose a reader/parser with **input bounds**, quotas, cancellation, and security controls. Short code is no substitute for a threat model.

## 8. A Compact Program With Multi-Step Input/Output

Create **`Sum25.java`**:

```java
void main() {
    String left = IO.readln("Số A: ");
    if (left == null) {
        IO.println();
        IO.println("Không có dữ liệu A.");
        return;
    }

    String right = IO.readln("Số B: ");
    if (right == null) {
        IO.println();
        IO.println("Không có dữ liệu B.");
        return;
    }

    try {
        int a = Integer.parseInt(left.strip());
        int b = Integer.parseInt(right.strip());
        int sum = Math.addExact(a, b);

        IO.print("Tổng = ");
        IO.println(sum);
    } catch (NumberFormatException ex) {
        IO.println("Lỗi: A và B phải là số nguyên.");
    } catch (ArithmeticException ex) {
        IO.println("Lỗi: tổng vượt giới hạn số nguyên int.");
    }
}
```

Run directly:

```bash
java Sum25.java
```

Example where user enters 2 and 3:

```text
Số A: 2
Số B: 3
Tổng = 5
```

Run via pipe:

```bash
printf '2\n3\n' | java Sum25.java
```

Typical output:

```text
Số A: Số B: Tổng = 5
```

Because prompts append no newline and pipes do not echo input. If needing stable line breaks in scripts, the app can call `IO.println()` after reading (accepting extra blank lines interactively), or **separate interactive vs. batch modes** rather than forcing one presentation format onto all channels.

**Why use `Math.addExact`?** Ordinary `int` addition can overflow silently. As an exercise grows into a real calculation CLI, input and overflow validation make results trustworthy, even though it is not an `IO`-specific feature.

## 9. Encoding, Buffering, and `System.in`: Critical Constraints

### 9.1. How Is the Input Encoding Selected?

Per the `java.lang.IO` specification in Java 25:

- `IO.readln()` and `IO.readln(prompt)` **read bytes from `System.in` and decode them into characters**.
- The decoding charset comes from the **`stdin.encoding`** property if valid and supported.
- If the property **does not exist** or cannot be loaded, `IO` defaults to **UTF-8**.
- Malformed or unmappable byte sequences are replaced by the charset's **replacement string**; bad byte input does not always throw `MalformedInputException`.
- The decoder is initialized on the **first call to either `readln` method**.

**Do not equate `stdin.encoding` with `file.encoding` or `stdout.encoding`**. In CLI environments, input and output may be encoded/decoded under different settings. For Vietnamese labs:

1. Save Java source files as UTF-8.
2. Use a terminal/pipe sending text with an encoding matching input settings.
3. Record `java --version`, OS, shell, and relevant properties when Vietnamese diacritics display incorrectly.
4. Validate input in the application via business logic; do not assume every garbled character is a bug in `java.lang.IO`.

Example inspecting properties:

```bash
java -XshowSettings:properties -version
```

This command can print many properties; when sharing logs, keep only charset/JDK-related entries and avoid exposing environments with tokens/sensitive paths. For batch processing requiring a fixed protocol charset, use `InputStreamReader(System.in, StandardCharsets.UTF_8)` in a dedicated program **instead of** `IO.readln`, and test real byte streams.

### 9.2. Do Not Mix `IO.readln` With Other Ways of Reading `System.in`

**Official API constraint:** `IO.readln` may **buffer extra bytes beyond a single line**. After the **first `readln` call**, if the program accesses `System.in` by other means, **behavior is unspecified**. Therefore, avoid:

```java
// BAD READING STRATEGY EXAMPLE, DO NOT USE IN AN APP:
String name = IO.readln("Tên: ");
Scanner scanner = new Scanner(System.in);
String age = scanner.nextLine();
```

The bug is not that `Scanner` is inherently bad, but that **two different readers compete over the same already-buffered byte source**. Pick a single input owner:

| Scenario | Chosen Reader | Approach |
|---|---|---|
| Learning Java, simple scripts, all input line-based | `IO.readln` | Use only `IO.readln` for all lines |
| Need token parsing/regex/typed numbers | `Scanner` | Use **one** `Scanner` over `System.in`; do not mix with `IO.readln` |
| Need configurable charset, buffering, test DI | `BufferedReader` | Construct reader yourself and pass into handlers |
| Reading terminal password without echo | `Console.readPassword` | Must have an appropriate console; handle null console |
| Reading text/CSV/JSON files | `Files` or dedicated parser | Specify charset/schema, size limits, and errors |
| Binary/protocol data | InputStream / binary decoder | Do not use `readln` as it is line-oriented |

**In unit tests:** libraries may swap `System.in` and `System.out` to mock I/O, yet `IO` may have already cached its reader state. To test end-to-end, **launch a separate Java process** with stdin supplied by the test and check stdout/exit status; or extract logic into functions accepting `String`/`Reader` so `IO` acts solely as the CLI adapter.

### 9.3. Output Differs From Input

`IO.print`/`IO.println` write to **`System.out`** with the semantics of `System.out.print/println`; they do not read `System.in`. Programs can still use other output APIs when warranted, while keeping formatting and logging consistent:

- **User messages:** `IO.println(...)` in small CLIs.
- **Error messages for shell scripts:** use `System.err.println(...)` to separate stderr from stdout where needed.
- **Machine-readable output:** use a stable format (CSV/JSON/protocol), omit interactive prompts, and send errors to stderr.
- **Server/service apps:** use structured logging, correlation IDs, and policies; do not replace a logger with `IO.println`.

`IO` has no API to create a separate `PrintStream`, manage output files, or provide structured logging. Keeping the API small is intentional.

## 10. Security and Usability Limitations

### 10.1. Do Not Use `IO.readln` to Input Sensitive Passwords

`IO.readln` reads line-by-line from standard input; when typed in a normal terminal, **characters may be echoed on screen**. Do not use:

```java
// NOT A SAFE PASSWORD INPUT API:
String password = IO.readln("Password: ");
```

For terminal programs needing passphrase input, `java.io.Console.readPassword()` disables echo when a console is available:

```java
import java.io.Console;
import java.util.Arrays;

public final class PasswordExample25 {
    public static void main(String[] args) {
        Console console = System.console();
        if (console == null) {
            System.err.println(
                    "Không có terminal an toàn để nhập mật khẩu.");
            return;
        }

        char[] password = console.readPassword("Mật khẩu: ");
        if (password == null) {
            System.err.println("EOF khi nhập mật khẩu.");
            return;
        }

        try {
            // Pass char[] to a dedicated authentication component.
            // Do not print, log, or carelessly convert to String.
            System.out.println("Đã nhận thông tin nhập.");
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

**This illustrates Console's capability, not a full authentication implementation.** Never store passwords or compare plaintext in real code; clearing `char[]` after use reduces retention in ordinary heap memory, though it does not guarantee erasing every copy in the system.

### 10.2. When `System.console() == null`

When the JVM runs in a container, IDE, CI, or behind a pipe, `System.console()` can return `null`. This **does not prove standard input has no data**: `IO.readln` can still read from `System.in` (when a valid stream is provided).

**Do not** replace `IO.readln` with `System.console().readLine()` without checking for `null`. For applications requiring a secure console, failing explicitly when no console exists is safer than silently falling back to `IO.readln` for secrets.

### 10.3. Do Not Use `IO` for Unbounded Untrusted Data

A simple number-reading CLI can use `IO.readln`, whereas a hostile environment may send huge lines, anomalous Unicode, or drop connections mid-stream. In security-sensitive systems:

- Bound line length and total data size at the transport/reader layer.
- Set timeouts/cancellation if the protocol requires them.
- Parse and validate types/ranges before use.
- Log errors per policy, never echoing secrets or sensitive data.
- Use try-with-resources and dedicated APIs with buffering/backpressure where needed.

**Being a standard feature does not mean it fits every use case**. `java.lang.IO` is optimized for *programming-in-the-small* and learning experiences rather than replacing resource-managed I/O layers.

## 11. Comparing `IO` With Other Input/Output APIs

| API | Strengths | When to Choose | Common Pitfalls |
|---|---|---|---|
| **`java.lang.IO` (Java 25+)** | Concise, prompt + one line | Lessons, quick CLIs, all input line-oriented | EOF `null`, mixed `System.in` unspecified |
| **`System.out.print/println`** | Longstanding standard, runs on old JDKs, many overloads | App/CLI output across many Java versions | No paired `readln`, unstructured logging |
| **`BufferedReader`** | Full control of Reader/charset/buffering, easy to inject | Complex CLIs, testable code, controlled text reading | Must handle `IOException`/EOF and lifecycle yourself |
| **`Scanner`** | Token/number parsing, delimiters, locale | Simple token-structured input | `nextInt()`/`nextLine()` leftover newline trap; closing Scanner closes stream |
| **`Console`** | Tied to interactive terminal, supports `readPassword` | Secure prompts, terminal input | `System.console()` may be null in IDE/pipes |
| **`Files.readString`/`newBufferedReader`** | Reads/writes files by path and charset | File data, configs, documents | Does not read keyboard/terminal |
| **`InputStream` / binary protocols** | Processes raw bytes directly | Network, binary files, protocols | Must not decode arbitrarily with `readln` |
| **Logging libraries** | Structured logs, levels, routing, privacy controls | Services, production monitoring | Do not use a logger instead of interactive prompts |

### 11.1. Separating Core Logic From I/O

As a program grows, evolve from *read in main, compute in main, print in main* to:

```java
public final class SumLogic25 {
    private SumLogic25() {}

    public static String calculate(String left, String right) {
        int a = Integer.parseInt(left.strip());
        int b = Integer.parseInt(right.strip());
        return "Tổng = " + Math.addExact(a, b);
    }

    public static void main(String[] args) {
        String a = IO.readln("Số A: ");
        if (a == null) return;

        String b = IO.readln("Số B: ");
        if (b == null) return;

        try {
            IO.println(calculate(a, b));
        } catch (NumberFormatException | ArithmeticException ex) {
            IO.println("Dữ liệu không hợp lệ.");
        }
    }
}
```

`calculate` is deterministic and easy to unit test by passing strings directly, while `main` serves only as the read/write adapter. When migrating to an HTTP handler, test harness, or message consumer, **core logic is reusable** without mocking standard input.

### 11.2. Distinguishing `java.base` Standard Library From Project Dependencies

`java.lang.IO` lives in **`java.base`**, always a core part of Java SE 25+; no separate Maven dependency is needed. If a build tool cannot find `IO`, usually:

- The compiler/toolchain is running an older JDK.
- `--release` is set below 25, intentionally hiding newer APIs.
- The IDE uses a different Project SDK or language level than the CLI.
- Source defines its own class named `IO`, causing name resolution shadowing.

**Never add an external JAR from the Internet named `java.lang.IO`** to fix a JDK mismatch. Switch to the proper compiler/runtime toolchain or use APIs compatible with your older target.

## 12. Building and Testing on a Real JDK

### 12.1. Checking Versions and Class-Files

Typical commands (POSIX shell; Windows PowerShell can run each command as well):

```bash
java --version
javac --version

javac --release 25 -d out Greet25.java
java -cp out Greet25
javap -verbose -classpath out Greet25
```

For a standard Java 25 class-file, `javap -verbose` includes:

```text
minor version: 0
major version: 69
```

Do not infer the compiler is JDK 25 solely from major 69: a newer compiler can still emit major 69 with `--release 25`. Check `javac --version`, toolchain configs, and IDE/CI logs to confirm the **actual compiler**.

### 12.2. Maven/Gradle — Configuring Language/API Target

**Maven**: snippet inside a real project's `pom.xml`:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
```

**Gradle Kotlin DSL**: snippet inside `build.gradle.kts` with the Java plugin applied:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
```

**Note:** Maven/Gradle can run on their own JVM distinct from the compiler toolchain and test JVM; wrapper/plugin versions must support the chosen JDK. The snippets above configure only `release` and toolchain—they **do not constitute a complete project**, nor turn a Java 21 runtime into Java 25.

### 12.3. Testing Output, EOF, and Errors With Separate Runs

To prove a program is robust, construct a test suite covering:

| Scenario | Input | Result to Confirm |
|---|---|---|
| Valid input | `Lan\n` | Greets Lan |
| Enter only | `\n` | Reports empty name |
| Spaces only | `   \n` | `strip()` reduces to empty |
| Immediate EOF | 0 bytes | Does not throw NullPointerException, exits cleanly |
| Valid number | `42\nq\n` | Reports valid value 42 and exits |
| Alphabetic input | `abc\nq\n` | Reports invalid format and exits |
| Out-of-range number | `999\nq\n` | Reports out-of-range error |
| `int` overflow | `999999999999999999\nq\n` | Reports invalid 32-bit integer format |
| Unicode line | `Hòa\n` with matching encoding | Returns exact text |
| Piped input | Characters sent without terminal echo | Prompt has no newline, processing still succeeds |

**Do not only compare stdout byte-for-byte across interactive and piped runs** without normalizing output per test requirements. For functional checks, verify stdout contains expected business responses; if writing golden tests, fix the execution mode and newline/charset.

### 12.4. IDEs, CI, and Custom Runtimes

- IntelliJ/Eclipse/VS Code may use a **different JDK to run the IDE than the Project SDK/compiler/Run JRE**.
- `java Source.java` uses the JDK of the **`java` launcher**, not necessarily `javac` on PATH.
- JUnit/test runners may run on a different JVM than the compiler. Print `Runtime.version().feature()` in tests if verification is needed.
- Containers or custom `jlink` images must include Java 25+ APIs matching the target. `java.base` contains `IO`, yet an image based on Java 23 **will not** have this API.
- Record vendor, full build, OS/architecture, and image digest in deployment docs. Java 25 is used here because the feature is standard; production must still receive vendor-supported patches.

## 13. Common Errors and Proper Fixes

| Error / Symptom | Common Cause | Appropriate Action |
|---|---|---|
| `cannot find symbol: class IO` | Using JDK < 25, or `--release` set below 25 | Check compiler/toolchain, choose JDK 25+ or target-compatible APIs |
| `package java.io.IO does not exist` | Copied **Java 23/24 preview** source using old class location | Switch to `java.lang.IO`, update calls, and rebuild on JDK 25+ |
| `cannot find symbol: method println(...)` | Wrote `println(...)` without `IO.` in Java 25 compact source | Use `IO.println(...)` or explicit static import |
| `--enable-preview` still cannot find `IO` | Preview flag does not backport new APIs to older JDKs | Use JDK matching the API release, do not “patch” with flags |
| `UnsupportedClassVersionError: ... 69 ...` | Running major 69 class on an older JVM | Upgrade to compatible runtime or rebuild for older target **without IO25** |
| `String.strip()` throws NullPointerException | `IO.readln` returned `null` on EOF | Check `line == null` before any string operations |
| Empty line treated as EOF | Conflated `""` with `null` | Distinguish empty/blank/EOF with separate checks |
| `NumberFormatException` | Input has letters, unstripped spaces, or exceeds `int` range | `strip`, validate, and `try/catch` appropriately |
| Input loop hangs/loops forever on empty pipe | EOF branch used `continue` | Return/break loop when `readln` returns `null` |
| Prompt and result appear on same line in pipe | `readln(prompt)` prints prompt **without newline**; pipe doesn't echo input | Expected behavior; separate interactive and batch modes if needed |
| Garbled Vietnamese characters | Input/output/terminal charsets misaligned | Check `stdin.encoding`, UTF-8, and real environment |
| Missing lines after `IO.readln` | Mixed `IO.readln` with `Scanner`/`System.in` | Use a single reader strategy per process |
| Seeing `[I@...` instead of number list | `IO.println(Object)` invokes array's Object string representation | Use `Arrays.toString(values)` |
| `System.console() == null` in IDE/CI | No interactive console device | `IO.readln` still works with `System.in` when stream is valid |
| Password echoed on screen | Used `IO.readln` to read a secret | Use `Console.readPassword` when a secure terminal is available |
| Source-file launcher works, project build fails | Maven/Gradle compiler/toolchain/release differs from launcher | Compare `java --version`, `javac --version`, toolchains, build logs |
| `IO` compiles yet final artifact fails to run | Container/runtime image is still Java 23/21 | Check actual JDK in deployment image, major version, and CI |
| I/O unit tests depend on test order | Reused input stream cached by reader, global state | Test core logic separately; use process isolation for end-to-end |
| Wanting `IO.printf` | `java.lang.IO` API does not provide it | Use `String.formatted(...)` or `System.out.printf(...)` |
| Confusing compact source with public API class | Compact file has implicitly declared class not referenceable by source name | Create an explicit class with clear package/API when project requires it |

**Practical debugging workflow:** verify compiler and runtime JDK → verify `java.lang.IO` API from JDK 25 → verify `--release`/build tool flags → check input EOF/encoding → check stdout/stderr/pipes → re-run tests. **Do not** copy Java 23/24 preview examples from forums assuming Java 25 only requires dropping `--enable-preview`.

## 14. Self-Assessment Exercises With Answers

### Exercise 1 — Distinguishing `print` and `println`

Predict output:

```java
void main() {
    IO.print("A");
    IO.print("B");
    IO.println("C");
    IO.println();
    IO.println("D");
}
```

**Answer:**

```text
ABC

D
```

Both `print` calls append no newline; `println("C")` ends the line; `println()` outputs an empty line.

### Exercise 2 — Shorthand `println`

Why is the following source invalid on Java 25?

```java
void main() {
    println("Hello");
}
```

**Answer:** Java 25 no longer automatically static-imports methods from `IO` into compact source files. Use `IO.println("Hello");`, or `import static java.lang.IO.println;`.

### Exercise 3 — Does `readln(prompt)` Append a Newline?

Given:

```java
void main() {
    String x = IO.readln("Value: ");
    IO.println("Got: " + x);
}
```

**Answer:** prompt is printed like `IO.print` **without** a newline. With keyboard echo, the user sees their typed characters; when piped in, input is not echoed so the prompt may sit directly before `Got:...` on the same line.

### Exercise 4 — EOF and Blank Lines

What does `IO.readln()` return when:

1. The user presses Enter only?
2. Standard input hits EOF before any characters?
3. The user types three spaces and presses Enter?

**Answer:** (1) `""`; (2) `null`; (3) `"   "`. Check for null before calling `isBlank`/`strip`.

### Exercise 5 — Numeric Input

Write a program asking for an integer from 1 to 10, accepting input `"  7  "` and handling input `"seven"` without crashing.

**Suggested answer:**

```java
void main() {
    String line = IO.readln("Số 1..10: ");
    if (line == null) {
        IO.println("EOF");
        return;
    }

    try {
        int n = Integer.parseInt(line.strip());
        if (n < 1 || n > 10) {
            IO.println("Ngoài khoảng 1..10.");
        } else {
            IO.println("Đã nhận " + n);
        }
    } catch (NumberFormatException ex) {
        IO.println("Cần nhập số nguyên.");
    }
}
```

### Exercise 6 — Can the API Be Used on Java 23?

A project running JDK 23 with `--release 23` wants to compile `IO.readln()` from a Java 25 tutorial. Is merely adding `--enable-preview` enough?

**Answer:** **No**. Java 23 preview had a different `java.io.IO`, whereas final `java.lang.IO` belongs to Java 25+. Flags cannot backport it. Upgrade compiler/runtime to a supported JDK 25+ or use Java 23-compatible I/O without relying on old preview APIs.

### Exercise 7 — Printing Arrays

Predict the difference between:

```java
void main() {
    int[] a = {1, 2, 3};
    IO.println(a);
    IO.println(Arrays.toString(a));
}
```

**Answer:** the first line prints the array's Object representation such as `[I@...`, while the second prints **`[1, 2, 3]`**. `IO.println(Object)` provides no special overload to pretty-print arrays.

### Exercise 8 — Can Multi-Line Input Mix Readers?

A method called `IO.readln`, and then instantiated `Scanner(System.in)`. Why might both calls receive unexpected lines?

**Answer:** `IO.readln` can buffer extra bytes; the API spec states using `System.in` after the first `readln` call has **unspecified behavior**. Pick a single I/O strategy or run scenarios in separate processes.

### Exercise 9 — Passwords

Why does `IO.readln("Password: ")` not replace `Console.readPassword(...)`?

**Answer:** `IO.readln` makes no guarantee to disable terminal echo or mask input. For secrets, use a dedicated password flow/API and handle `System.console() == null` safely without silently falling back to echo-visible input.

### Exercise 10 — Separating Logic From I/O

Convert `Sum25.java` into a calculation function testable independently of stdin. Why is that better than creating a `Scanner`/`IO` mock using global streams in every unit test?

**Answer:** create a function like `SumLogic25.calculate(String, String)` returning a result or throwing clear errors; unit tests invoke it directly without depending on terminals or global reader caches, while integration tests run the program in a separate process with pipes to verify the I/O adapter.

### Exercise 11 — Testing Input With Pipes

On POSIX, run:

```bash
printf 'abc\n150\n42\nq\n' | java Number25.java
```

**Answer:** the program outputs in sequence: invalid format → out of range → valid value 42 → exited. Prompts may join onto responses since there is no keyboard echo. Tests should verify **logic and deterministic formatting policies**, not expect piped stdout to look identical to interactive typing.

### Exercise 12 — Choosing Techniques for Real Projects

What should a small tool reading a name and printing a greeting use? What should a service accepting 10 MB JSON payloads with request limits use?

**Answer:** a small CLI can use `java.lang.IO` if only line-oriented reading is needed. A service needs a streaming/JSON parser with quotas, size limits, timeouts, and proper logging; never use `IO.readln` in place of a protocol parser.

## 15. Lesson Completion Checklist

- [ ] Know `java.lang.IO` is the **standard API starting in Java 25**, not Java 23/24 preview `java.io.IO`.
- [ ] Know JEP 512 is final in Java 25; do not enable `--enable-preview` when only using compact source/IO.
- [ ] Know `IO.print(Object)` **does not append a newline**, while `IO.println(Object)`/`IO.println()` append a newline.
- [ ] Know `IO.readln()` reads a line, and `IO.readln(prompt)` prints the prompt **without an automatic newline**.
- [ ] Check `null` on EOF; distinguish null, empty, blank, and invalid values.
- [ ] Know how to parse numbers from `String` and handle `NumberFormatException` plus business bounds.
- [ ] Know `IO` lives in `java.lang` and thus works in both **traditional classes** and **compact source files**.
- [ ] Know static methods are not implicitly imported: `println(...)` needs an explicit static import or `IO.println(...)`.
- [ ] Know compact source files auto-import on demand **types from `java.base`**, which does not static-import `IO` methods.
- [ ] Know `java Hello25.java` is the source-file launcher and `javac --release 25` produces class-file major 69.
- [ ] Know Unicode input follows `stdin.encoding`, defaulting to UTF-8 if no valid charset is set.
- [ ] Do not mix `IO.readln` with `Scanner`/other `System.in` readers once reading starts.
- [ ] Know piped input is not echoed by the terminal, so prompts/output may appear on the same line.
- [ ] Know `IO.readln` does not mask passwords; use `Console.readPassword` when appropriate.
- [ ] Know how to distinguish `IOError`, EOF, and `NumberFormatException`.
- [ ] Know `IO` has no `readInt`/`printf`/`readFile` and is not a production logging tool.
- [ ] Know how to extract core logic from I/O for unit tests, using separate process tests for stdin/stdout.
- [ ] Know when to use `BufferedReader`, `Scanner`, `Files`, binary streams, or logging libraries.
- [ ] Verify Maven/Gradle toolchain, compiler, and deployment runtime are Java 25+.
- [ ] Tested normal, blank, EOF, invalid, overflow, piped, and Unicode cases (where environment permits).
- [ ] Have an upgrade path to vendor-maintained JDKs; do not keep old preview APIs as the new standard.

## 16. Official and Authoritative Documentation

1. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — final in Java 25, moving `IO` to `java.lang` and removing old implicit static imports.
2. [Oracle — `java.lang.IO` API, Java 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html) — **authoritative source** for signatures, `System.in/out`, `stdin.encoding`, EOF, buffered reads, and `IOError`.
3. [Oracle — Compact Source Files and Instance Main Methods, Java 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — `void main()`, compact sources, `java.base` imports, and `IO`.
4. [Oracle — Java Language Changes by Release, Java 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — JEP 512 final, differences from Java 23/24 previews.
5. [OpenJDK — JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — Java 23 milestone; for historical understanding only, do not copy old APIs.
6. [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — Java 24 milestone prior to final.
7. [Oracle — Implicitly Declared Classes and Instance Main Methods, Java 23](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — how preview used to auto static-import `java.io.IO`.
8. [Oracle — `java.io.Console`, Java 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Console.html) — `System.console()` and `readPassword`, distinct from utility I/O.
9. [Oracle — `java.io.BufferedReader`, Java 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html) — `readLine` and EOF semantics.
10. [Oracle — `java.util.Scanner`, Java 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html) — token parsing and typed input when separate input control is needed.
11. [Oracle — `java.lang.System`, Java 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html) — standard input/output streams and JVM properties.
12. [Oracle — `javac` Command, Java 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release 25` / toolchain.
13. [Oracle — `java` Command, Java 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — source-file launcher and runtime options.
14. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — final API for module-import of `java.base` types (distinct from static `IO` methods).
15. [Oracle — Java Language Changes by Release, Java 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — confirms standardization history and how to avoid carrying outdated preview semantics to newer JDKs.

**Conclusion:** With Java 25+, use `IO.println(...)` for line-terminated printing, `IO.print(...)` for prompts without a newline, and `IO.readln(...)` to read **one `String` line**, always checking `null` on EOF. Maintain a consistent `System.in` reading strategy; switch to `Console`/`Reader`/`Scanner`/`Files` when requirements are more complex. **Do not carry Java 23–24 preview `java.io.IO` or old implicitly imported `println(...)` syntax into modern Java code.**

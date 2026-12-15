# Console I/O with `print`, `println`, and `readln` from the Preview API

> **Version Note (29/11/2026):** This topic originates from **Java 24**, when `java.io.IO` and direct calls to `print(...)`, `println(...)`, and `readln(...)` in a *simple source file* were still a **preview** feature under JEP 495. Starting in **Java 25 (JEP 512)**, the feature became **final** under the name *compact source files*, and the I/O API moved to **`java.lang.IO`**. On JDK 25, 26, and 27, the recommended idioms are **`IO.print(...)`, `IO.println(...)`, `IO.readln(...)`**. This lesson explains the Java 24 milestone so you can read or migrate older code, while the main hands-on practice uses the current stable API.

## 1. Learning Objectives and Scope

After this lesson, you will:

1. Distinguish `print` (no newline), `println` (with newline), and `readln` (reads one line from input).
2. Run interactive single-file `.java` programs using **JDK 25 LTS or later**, without needing to enable preview for finalized APIs.
3. Handle **EOF**, empty strings, invalid input, and differences across terminals, IDEs, and pipelines/redirected input.
4. Explain why Java 24 examples using bare `print(...)`/`readln(...)` no longer compile verbatim on newer JDKs, and convert them to current syntax.

`java.lang.IO` serves short text input/output examples, especially when learning Java or writing small command-line utilities. For a large system requiring structured logging, complex input formatting, or input security, API choices must follow actual system requirements. Whether an application uses **Stream Gatherers, the Class-File API, virtual threads, AOT, or post-quantum cryptography** does not change the console I/O rules covered here.

## 2. Context: From Java 24 Preview `java.io.IO` to Stable `java.lang.IO`

| Aspect | **Java 24** — JEP 495 (*Fourth Preview*) | **Java 25 and later** — JEP 512 (*Final*) |
|---|---|---|
| Feature name | *Simple Source Files and Instance Main Methods* | *Compact Source Files and Instance Main Methods* |
| Status | **Preview**, must pass `--enable-preview` when using this feature | **Final**, no `--enable-preview` needed for this feature |
| I/O class | `java.io.IO` — the class itself is a preview API | **`java.lang.IO`** — standard API from Java 25 onward |
| Calling in a minimal source file | Implicit static import of `java.io.IO` methods: call `println("Chào")` directly | **No longer implicitly static-imported**: call `IO.println("Chào")` or add `import static java.lang.IO.*;` explicitly |
| Underlying I/O mechanism | Based on `System.console()`; calling the API throws `IOError` if there is no system console | Based on **`System.in` and `System.out`**; works with standard streams when redirected or piped |
| Running a single-file example | On **JDK 24**: `java --enable-preview --source 24 Hello24.java` | On **JDK 25+**: `java Hello.java` |

Therefore, do not memorize the preview syntax from 2025 mechanically. Java 24 is a **non-LTS release**; when creating new documentation or projects today, check which JDK versions are maintained by your vendor and prefer an appropriate release, typically **JDK 25 LTS** if the application's libraries are compatible.

### Two Easily Confused Snippets

**Only for recognizing legacy Java 24 code, do not use as a current template** (`Hello24.java`, run on JDK 24 with preview enabled):

```java
// Java 24 (JEP 495 preview) — historical example
void main() {
    String name = readln("Tên bạn: ");
    print("Xin chào, ");
    println(name);
}
```

**Recommended style from JDK 25 onward** (`Hello.java`, no preview required):

```java
// Java 25+ (JEP 512 final)
void main() {
    String name = IO.readln("Tên bạn: ");
    IO.print("Xin chào, ");
    IO.println(name);
}
```

In both examples, `void main()` is a `main` method without an explicit `class` declaration. It resides inside the **implicitly declared class** of the *simple/compact source file*. In Java 25+, the `IO` class name is recognized automatically because it is in `java.lang`; the **`static` method names** of `IO` are not auto-imported, so you must prefix them with `IO.` or write an explicit `import static`.

> **Note:** The Java 24 version above can also fail in IDEs, redirected input, or CI if `System.console()` returns `null`. **Do not use Java 24 syntax to test redirect/pipeline behavior on JDK 25**; the two versions use different underlying I/O mechanisms.

## 3. Three Core Operations in the `java.lang.IO` API

Signatures confirmed by official **Java SE 25** documentation and still present in **Java SE 27**:

| Method | Effect | Example |
|---|---|---|
| `IO.print(Object value)` | Writes the text representation of the object to **standard output**, **without** appending a newline | `IO.print("Tên: ");` |
| `IO.println(Object value)` | Writes the text representation and **terminates the line** | `IO.println("Lan");` |
| `IO.println()` | Writes only the line terminator (produces a blank line) | `IO.println();` |
| `IO.readln(String prompt)` | Prints `prompt` **without a newline**, reads one line from **standard input**, returns `String` | `String name = IO.readln("Tên: ");` |
| `IO.readln()` | Reads one line **without printing a prompt**, returns `String` | `String line = IO.readln();` |

`print` and `println` accept an `Object` (including `String`, boxed integers, lists, etc.). These are not `printf` methods: if you need number formatting or layout alignment, build the string with `String.format(...)` before printing, or use an appropriate formatting API.

`readln` **does not automatically convert input to numbers**, does not read multiple lines at once, and strips line-termination characters (`\n`, `\r\n`) from the returned string. **When input has ended and no characters can be read, the result is `null`**, unlike `""` when the user simply presses Enter. The API can throw `IOError` on I/O failures.

### Why Is `readln("Tên: ")` Useful?

Instead of calling two separate methods:

```java
IO.print("Tên: ");
String name = IO.readln();
```

You can write:

```java
String name = IO.readln("Tên: ");
```

Both express the common operation: display a prompt on the current line and read **one line**. The user sees the cursor right after the colon instead of moving to a new line to type.

## 4. Examples That Run Immediately on JDK 25+

### 4.1. Check Your JDK

Open a terminal (PowerShell on Windows, Bash/zsh on macOS/Linux) and run:

```bash
java -version
javac -version
```

If the output reports version **25 or higher**, you can run the main examples below. For a single `.java` file, `java TenTep.java` compiles the source in memory and runs the program, so no separate `javac` step is required. For code updated to JDK 25+, **do not add `--enable-preview`** for `IO` or compact source files.

### 4.2. Comparing `print` and `println`

Create `OutputDemo.java` (UTF-8):

```java
void main() {
    IO.print("Xin chào, ");
    IO.println("Java!");
    IO.println();
    IO.println("Số mục: " + 3);
    IO.print("Hoàn ");
    IO.println("tất.");
}
```

Run:

```bash
java OutputDemo.java
```

Output:

```text
Xin chào, Java!

Số mục: 3
Hoàn tất.
```

On the first line, `IO.print` keeps the cursor on the **same line** so `IO.println` continues writing and ends the line. `IO.println()` with no arguments produces a blank line.

### 4.3. Reading Input and Responding in the Terminal

Create `Greeting.java`:

```java
void main() {
    String name = IO.readln("Tên của bạn: ");

    if (name == null) {
        IO.println("Không có dữ liệu đầu vào (EOF).");
        return;
    }

    name = name.strip();
    if (name.isEmpty()) {
        IO.println("Bạn chưa nhập tên.");
        return;
    }

    IO.print("Chào ");
    IO.println(name + "!");
}
```

Run:

```bash
java Greeting.java
```

An illustrative session:

```text
Tên của bạn: Lan
Chào Lan!
```

Three cases to test individually:

1. Type `Lan` and press Enter → `readln` returns `"Lan"`; the program greets the user.
2. Press only Enter → `readln` returns `""`; the program reports no name was entered.
3. Send **EOF** before typing any characters → `readln` returns `null`; the program exits via the EOF branch without calling `.strip()` on `null`.

The key point is checking `null` **before** calling `strip()`, `trim()`, `isBlank()`, or type conversions. EOF commonly occurs when reading to the end of a file/pipe or when the user sends the end-of-input signal.

### 4.4. Valid and Invalid Input

Create `Order.java` to input a quantity and calculate the total price. This pattern can serve as a skeleton for simple terminal utilities:

```java
void main() {
    final long unitPrice = 25_000;

    while (true) {
        String line = IO.readln("Số lượng sản phẩm (> 0): ");

        if (line == null) {
            IO.println("Đã kết thúc đầu vào.");
            return;
        }

        try {
            int quantity = Integer.parseInt(line.strip());
            if (quantity <= 0) {
                IO.println("Hãy nhập số nguyên dương.");
                continue;
            }

            long total = unitPrice * quantity;
            IO.println("Tổng tiền: " + total + " VND");
            return;
        } catch (NumberFormatException ex) {
            IO.println("Đầu vào không phải số nguyên hợp lệ; thử lại.");
        }
    }
}
```

Sample test session:

```text
Số lượng sản phẩm (> 0): abc
Đầu vào không phải số nguyên hợp lệ; thử lại.
Số lượng sản phẩm (> 0): -3
Hãy nhập số nguyên dương.
Số lượng sản phẩm (> 0): 4
Tổng tiền: 100000 VND
```

`Integer.parseInt` can throw `NumberFormatException` on invalid characters or numbers outside the `int` range; the loop allows retrying input. Multiplying with `long` (`unitPrice`) avoids `int` overflow in the example; real monetary calculations need further range checks, proper money representation, and business rules.

## 5. Running with Pipes or Input Redirection

Starting in JDK 25, `java.lang.IO` operates over **standard input/output**, so it works in scripts and CI without an interactive terminal. Using `Greeting.java` above:

**Bash (Linux/macOS):**

```bash
printf 'Lan\n' | java Greeting.java
```

**PowerShell (Windows):**

```powershell
"Lan" | java Greeting.java
```

Output will include the prompt followed by the greeting message:

```text
Tên của bạn: Chào Lan!
```

When input is redirected, `Lan` is no longer **echoed** by the terminal as when typed interactively, so the output does not show `Lan` right after the prompt; only the greeting printed by the program appears. To read from a separate file, Bash can use `java Greeting.java < input.txt`; on Windows PowerShell 5.1, you can use `Get-Content input.txt | java Greeting.java`. With piped commands, the program must handle empty files/EOF as shown in the example.

> **Historical difference to remember:** `java.io.IO` in the **JDK 24 preview** relied on `System.console()` and could throw `IOError` when no console was present. Do not use piped execution results on JDK 25+ to infer the behavior of the JDK 24 preview API.

### UTF-8 Input and Buffering

According to Java 25+ Javadoc, `IO.readln` decodes bytes from `System.in` using the `stdin.encoding` property, falling back to **UTF-8** if the property is absent or its charset cannot be loaded. Therefore, for Vietnamese exercises, save files and prepare input data in UTF-8; if the environment passes data in another encoding, configure and test it explicitly.

`IO.readln` may **buffer bytes beyond the line just returned**. After the first call to `IO.readln`, using `System.in` directly through another reader has **unspecified behavior** according to the API documentation. Use one consistent way to read standard input within a program, and avoid mixing `IO.readln`, `Scanner(System.in)`, and `BufferedReader(System.in)` once reading has started.

## 6. Using `IO` in Ordinary Java Programs

From Java 25 onward, `IO` is a class in `java.lang`, so it is **not restricted** to compact source files. An application with a traditional class and `main` can also use this stable API:

```java
public class NormalApp {
    public static void main(String[] args) {
        IO.println("Chạy từ lớp thông thường.");
    }
}
```

Running `java NormalApp.java` on JDK 25+ prints the corresponding line. Be clear about the distinction:

- **Compact source file**: concise source form allowing `void main()` without an explicit `class` declaration; finalized in Java 25.
- **`java.lang.IO`**: helper API for basic input/output on standard streams; finalized in Java 25 and usable in ordinary classes too.
- **`import static java.lang.IO.*;`**: valid Java syntax if you want to call `print(...)`, `println(...)`, `readln(...)` without a prefix, though **not implicitly imported** in Java 25+ compact source files. For documentation and new projects, `IO.` is usually clearer.

The `IO` class is suited for simple interaction; it does not replace `System.out.printf`, leveled logging frameworks, file APIs, parsing libraries, or secure password input. For sensitive input requiring character masking, choose an appropriate API such as `Console.readPassword` when a console is available and design securely for cases where no console exists.

## 7. Migrating Examples from Java 24 to Java 25–27

When encountering documentation or snippets about "Java 24's preview `print`, `println`, `readln` API", inspect and migrate them deliberately:

| In Java 24 preview code | In current Java 25+ code | Why |
|---|---|---|
| `println("Hello")` in a simple source file | `IO.println("Hello")` | `IO` methods are no longer implicitly static-imported. |
| `print("Nhập: ")` | `IO.print("Nhập: ")` | Explicitly shows the static method of `java.lang.IO`. |
| `String x = readln("Tên: ");` | `String x = IO.readln("Tên: ");` | Migrates to the final API with the same interactive intent. |
| `import static java.io.IO.*;` | `import static java.lang.IO.*;` if genuinely needed | `IO` moved from `java.io` to `java.lang`. |
| `java --enable-preview --source 24 Demo.java` on JDK 24 | `java Demo.java` on JDK 25+ | Compact source files and `java.lang.IO` no longer require preview. |
| Assuming `System.console()` is always present | Read from `System.in`, write to `System.out`, and check EOF | Underlying I/O changed, affecting CI/piped execution. |

You **cannot** compile code using `java.lang.IO` targeting Java 24 simply by passing `--release 24`: the `java.lang.IO` API was introduced in Java 25. If a product must still support Java 24 due to a specific constraint, use code compatible with APIs actually present in Java 24 and manage preview flags, or use pre-existing stable APIs such as `BufferedReader`/`System.out` where appropriate.

A production application with a Java 21 baseline should not bump its baseline to 25 **just to** use `IO.println` instead of `System.out.println`. Weigh the JDK lifecycle, security updates, dependencies, and other finalized features such as Stream Gatherers or the Class-File API before deciding to upgrade.

## 8. Common Mistakes and Diagnostics

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `cannot find symbol: method println(...)` when writing `println(...)` in a JDK 25 compact source file | Static methods are no longer auto-imported | Use `IO.println(...)` or `import static java.lang.IO.*;`. |
| `package java.io` does not contain `IO` on JDK 25+ | Code still uses Java 24's preview class | Switch to `java.lang.IO` and remove outdated imports. |
| JDK 24 reports a preview feature error | Preview is not enabled for Java 24-only code | If you genuinely must test on JDK 24, run with JDK 24 and `--enable-preview --source 24`; better yet, move to the final API on a maintained JDK. |
| `NullPointerException` after `readln` | EOF returns `null`, not an empty string | Check `line == null` before calling methods on `line`. |
| Value fails to convert to a number | `readln` always returns a string | Use `Integer.parseInt`/`Double.parseDouble` and catch format errors; validate domain ranges. |
| Prompt and output appear on the same line in a pipeline | Piped data is not echoed by the terminal like interactive input | This is a normal display difference; format output according to script requirements. |
| Incorrect results when mixing `readln` with reading `System.in` via another API | Buffer and input decoding conflict | Pick one consistent reading API across the input stream. |
| `IOError` on JDK 24 when running in IDE/CI | Preview `java.io.IO` depends on a real console | Check the version and use `java.lang.IO` from JDK 25+ if the platform allows. |

### Verification Checklist for a Maintained Example

1. **Version**: check `java -version` and `javac -version` to verify the runtime/libraries actually support the APIs called.
2. **API status**: Java 24 `java.io.IO` is preview; Java 25+ `java.lang.IO` is final. Do not carry preview syntax across versions unmodified.
3. **Input**: test normal strings, Enter alone, EOF, and invalid numbers; distinguish `null` from empty strings.
4. **Execution environment**: test both interactive terminals and pipes/files/CI if the app must support them.
5. **Suitability**: lessons and short console tools can use `IO`; large apps need dedicated logging, data, and security strategies.

## 9. Practice Exercises

1. Write `Price.java` to prompt for an item name and quantity, then print the total cost on two separate lines. At minimum, handle empty strings, EOF, and invalid quantities.
2. Use `IO.print` and `IO.println` to produce the exact output `Mã: A01 | SL: 3` on a single line without using `printf`.
3. Rewrite a Java 24 program using `readln`, `print`, `println` into `IO.readln`, `IO.print`, `IO.println` to run on JDK 25+; explain why `java.io.IO` imports must be removed and CLI flags changed.
4. Compare the output of `java Greeting.java` with interactive input vs. `printf 'Lan\n' | java Greeting.java` in Bash. Why doesn't the piped output include the characters typed after the prompt?
5. Explain why you should not read the next line with `new java.util.Scanner(System.in)` after calling `IO.readln()`.

## 10. Official Reference Sources

- [Oracle — Java 24: Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): **preview** status in JDK 24, the *simple source file* name, and the static import mechanism for `java.io.IO`.
- [Oracle — Java SE 24 `java.io.IO` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/IO.html): confirms the preview class uses `System.console()`, throws `IOError` without a console, and lists method signatures.
- [Oracle — Java 25: Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): finalized feature, `IO.println(...)` syntax, and direct single-file execution.
- [Oracle — Java SE 25 `java.lang.IO` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): signatures and behavior of `print`, `println`, `readln`, EOF, character decoding, and `System.in` buffering notes.
- [Oracle — Java SE 27 `java.lang.IO` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IO.html): confirms the standard API remains present in JDK 27.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): relocation of `IO`, import changes, and implementation switch from console to standard streams.
- [OpenJDK — JEP 495](https://openjdk.org/jeps/495) and [JEP 512](https://openjdk.org/jeps/512): historical preview design in Java 24 and finalized release in Java 25.

**Key takeaway:** In **Java 24**, `print`, `println`, and `readln` from `java.io.IO` appeared in preview and were called directly inside simple source files. Starting in **Java 25**, the standard syntax—still valid in JDK 27—is **`IO.print(...)`, `IO.println(...)`, `IO.readln(...)`** from `java.lang.IO`. Learning the version differences helps you avoid errors when copying legacy examples while writing simple console programs that properly handle EOF and input validation.

# Passing Arguments to Single-File Programs (Java 11)

In Java 11, you can run a source file directly with `java FileName.java`. **Arguments placed after the file name** are passed into the `String[] args` array of the `main` method, just like when running a compiled Java class. This feature remains useful on modern JDKs for lessons, quick experiments, and small utilities.

This lesson uses only syntax and APIs already present in **Java 11** and still applicable today. You can use an **actively maintained JDK 25 LTS** to run the examples, with `--source 11` if you want to enforce the Java 11 knowledge boundary. If using another JDK, verify that it is still vendor-supported and still accepts source level 11.

## 1. Objectives

After this lesson, you can:

1. Run a Java source program directly without typing a separate `javac` command.
2. Determine **which arguments are passed to the program** and **which options are meant for the JVM/Java launcher**.
3. Read, count, and index into `args`; understand that all arguments initially arrive as strings.
4. Use quotes to pass strings containing spaces, numbers, and flags such as `--option`.
5. Validate argument counts, safely convert numeric types, report clear errors, and use appropriate exit codes.
6. Recognize the limits of single-file programs and how argument passing carries over to real projects.

## 2. Syntax: Where Do Arguments Go?

```text
java [JVM/launcher-options] [--source 11] FileName.java [program-arguments...]
```

- `java`: the JVM launcher; when given a `.java` file, it selects **source-file mode**.
- `[JVM/launcher-options]`: options for `java` or the JVM, **placed before the source file**, such as `-Ddemo.mode=practice` or `-Xmx256m`.
- `--source 11`: optional flag to run at the Java 11 language/API level, provided the active JDK supports that target level. It must appear **before the source file name**.
- `FileName.java`: the actual source file; the program has the entry point `public static void main(String[] args)`.
- `[program-arguments...]`: **all tokens placed after the source file name** go into `main(String[] args)` in exact order.

Example:

```sh
java --source 11 ArgsEcho.java Lan 42 --verbose
```

In this example, `--source 11` is a launcher option; `Lan`, `42`, and `--verbose` are **three program arguments**. `--verbose` is just a string: Java does not automatically interpret it or enable verbose mode. Your own code must define what the arguments mean.

> **Do not confuse source files with compiled classes:** `java ArgsEcho.java ...` runs the source file and compiles it in memory; `java ArgsEcho ...` runs a compiled class located on the classpath. Both ways pass `args` identically, but their launch prerequisites differ.

### Data Flow

```text
Terminal / shell
     |
     | Token splitting and quote processing
     v
java [JVM options] ArgsEcho.java [program arguments]
     |
     | Java launcher compiles/runs source in memory
     v
public static void main(String[] args)
     |
     +-- args[0] -> first argument
     +-- args[1] -> second argument
     +-- args[2] -> third argument
```

Normally, the shell processes quotes before Java receives the arguments. Quotes are used to **group text into a single argument**; they do not become part of the received string content.

## 3. Example 1 — Seeing the Exact Arguments Java Receives

Create the file **`ArgsEcho.java`** with all of the following content:

```java
public class ArgsEcho {
    public static void main(String[] args) {
        System.out.println("Argument count: " + args.length);

        for (int i = 0; i < args.length; i++) {
            System.out.println("args[" + i + "]: <" + args[i] + ">");
        }

        System.out.println(
                "mode: " + System.getProperty("demo.mode", "none"));
    }
}
```

Open a terminal in the directory containing `ArgsEcho.java` and run:

```sh
java -Ddemo.mode=practice --source 11 ArgsEcho.java "Lan Anh" 42 --verbose
```

**Standard output (stdout):**

```text
Argument count: 3
args[0]: <Lan Anh>
args[1]: <42>
args[2]: <--verbose>
mode: practice
```

Analysis:

- `args.length` is **3**, not 5, because `-Ddemo.mode=practice` and `--source 11` are Java launcher options, not entries in `args`.
- `args[0]` contains `Lan Anh` as **a single string**, because the two words were enclosed in double quotes.
- `args[1]` contains the string `"42"`, **not an integer**. If arithmetic is needed, the program must call `Integer.parseInt` or an appropriate conversion method.
- `args[2]` is the string `--verbose`. The program merely prints it back because no flag-handling logic has been written yet.
- `System.getProperty("demo.mode", "none")` reads the **system property** set by the launcher via `-Ddemo.mode=practice`. This is a separate mechanism from `args`.

If run **with no arguments**:

```sh
java --source 11 ArgsEcho.java
```

Output:

```text
Argument count: 0
mode: none
```

`args` is a zero-length array; reading `args[0]` now would throw `ArrayIndexOutOfBoundsException`. Always check `args.length` before accessing elements.

### Comparing the Position of `-D`

Run:

```sh
java --source 11 ArgsEcho.java -Ddemo.mode=practice
```

Output:

```text
Argument count: 1
args[0]: <-Ddemo.mode=practice>
mode: none
```

Here `-Ddemo.mode=practice` appears **after** `ArgsEcho.java`, so it is an **application argument** and does not set a system property.

Positioning rules are critical:

| Position | Example | Who Receives It? |
| --- | --- | --- |
| Before source file | `-Ddemo.mode=practice` | Java launcher/JVM, read in code via `System.getProperty` |
| Before source file | `-Xmx256m` | JVM, configuring heap memory limit |
| Before source file | `--source 11` | Java launcher/compiler in source-file mode |
| After source file | `-Ddemo.mode=practice` | `args[0]` as a string |
| After source file | `--verbose` | An element of `args`; the application decides whether to handle it |

## 4. Quoting, Spaces, and Argument Order

Example with `ArgsEcho.java` from the previous section:

```sh
java --source 11 ArgsEcho.java "Nguyen Van A" "0012" "--dry-run"
```

**Output:**

```text
Argument count: 3
args[0]: <Nguyen Van A>
args[1]: <0012>
args[2]: <--dry-run>
mode: none
```

Points to note:

- `"Nguyen Van A"` is **one argument**, not three.
- `"0012"` preserves leading zeros because Java receives a **string**; only when converted to an integer does the value become 12.
- A string starting with `--` does not automatically become a "Java option" if placed after the source file name.
- Passing order determines the indices `args[0]`, `args[1]`, ...; reversing the order changes the meaning for programs using positional arguments.
- Source file paths containing spaces also need quotes, e.g., `java --source 11 "demo source/ArgsEcho.java" "Lan Anh"` if the file actually resides at that path.

**Each shell has its own rules.** Double quotes in these examples are the common way across bash, zsh, PowerShell, and Windows Command Prompt to group an argument containing spaces. However, escaping quotes inside strings, environment variable expansion, special characters, and wildcards can differ across shells. When passing data with special characters, test with `ArgsEcho` in the exact terminal you use.

### Empty Arguments

Example:

```sh
java --source 11 ArgsEcho.java "" value
```

Output in shells supporting empty-argument syntax like the above:

```text
Argument count: 2
args[0]: <>
args[1]: <value>
mode: none
```

An empty string `""` is still an element of the array; it is different from **passing no element at all**. This distinction matters when separating missing data, empty data, and valid values.

## 5. Example 2 — Accepting Arguments, Type Conversion, and Data Validation

A practical command-line utility should never read `args[0]` or parse numbers immediately without checking the input. The following example uses a single file and only APIs available in Java 11.

Create **`Receipt.java`**:

```java
public class Receipt {
    public static void main(String[] args) {
        if (args.length != 3) {
            fail("Expected exactly 3 arguments");
            return;
        }

        String item = args[0].strip();
        if (item.isBlank()) {
            fail("Item name must not be blank");
            return;
        }

        final int quantity;
        final long unitPrice;

        try {
            quantity = Integer.parseInt(args[1]);
            unitPrice = Long.parseLong(args[2]);
        } catch (NumberFormatException e) {
            fail("Quantity and unit price must be whole numbers");
            return;
        }

        if (quantity <= 0 || unitPrice < 0) {
            fail("Quantity must be positive; unit price cannot be negative");
            return;
        }

        final long total;
        try {
            total = Math.multiplyExact((long) quantity, unitPrice);
        } catch (ArithmeticException e) {
            fail("Total exceeds the supported numeric range");
            return;
        }

        System.out.println("Item: " + item);
        System.out.println("Quantity: " + quantity);
        System.out.println("Unit price: " + unitPrice);
        System.out.println("Total: " + total);
    }

    private static void fail(String message) {
        System.err.println("Error: " + message);
        System.err.println(
                "Usage: java --source 11 Receipt.java " +
                "<item> <quantity> <unit-price>");
        System.exit(2);
    }
}
```

Here `<item>`, `<quantity>`, and `<unit-price>` are **placeholders in usage instructions**; when running the actual command, replace them with values and **do not type the literal `<`/`>` brackets**.

Run:

```sh
java --source 11 Receipt.java "USB cable" 3 45000
```

**Exact stdout output:**

```text
Item: USB cable
Quantity: 3
Unit price: 45000
Total: 135000
```

Meaning:

1. `args.length != 3` verifies exactly three values according to the CLI contract.
2. `args[0].strip()` removes leading/trailing whitespace from the item name; `isBlank()` (Java 11) catches empty or whitespace-only names.
3. `Integer.parseInt(args[1])` and `Long.parseLong(args[2])` convert strings to whole numbers. On invalid input (such as `abc` or `1.5`), `NumberFormatException` is caught to return a clear message.
4. `quantity > 0` and `unitPrice >= 0` are the example's business rules. Using `long` for prices in **integer units** avoids floating-point rounding concerns in this lesson.
5. `Math.multiplyExact` detects multiplication overflow; if the value exceeds the `long` range, the program reports an error instead of silently printing a wrong total.
6. `System.err` is used for errors, and `System.out` for normal output. `System.exit(2)` sets a non-zero exit code so automation tools can detect failure.

Try invalid input:

```sh
java --source 11 Receipt.java "USB cable" abc 45000
```

**Message on stderr:**

```text
Error: Quantity and unit price must be whole numbers
Usage: java --source 11 Receipt.java <item> <quantity> <unit-price>
```

The application exits with exit code **2**. You can check this via `echo $?` in bash/zsh or `$LASTEXITCODE` in PowerShell right after running the command. This output is fixed for the stated code and input; error lines are written to **stderr**, so display order between stdout/stderr may vary if a log collector merges both streams.

### Why Not Write `int quantity = Integer.parseInt(args[1]);` on the First Line?

Because that statement leaves at least two conditions unverified: `args[1]` might **not exist**, or the string might **not represent a valid integer**. Checking argument count, catching parse errors, and validating value ranges make the CLI friendlier and easier to integrate into CI/scripts.

## 6. Which Argument Handling Fits Which Case?

| Need | Sample Data | How to Handle |
| --- | --- | --- |
| Names, labels, paths | `"Lan Anh"`, `"data/report.txt"` | Read string `args[i]`; use `Path.of(args[i])` when an actual path is needed |
| Counts | `3` | `Integer.parseInt` then check bounds |
| Whole-number monetary amounts in simple examples | `45000` | `Long.parseLong`; validate sign, overflow, and unit rules |
| Application-defined flags | `--verbose`, `--dry-run` | Compare `args[i]` against flag names; define errors or defaults yourself |
| JVM options | `-Xmx256m` | Place **before the source file** so the launcher/JVM processes it |
| JVM system property config values | `-Ddemo.mode=practice` | Place before the file; read via `System.getProperty` |

### Positional Arguments vs. Named Options

`Receipt.java` currently uses three **positional arguments**. This is a simple interface suitable for the example. With many optional flags, a real CLI can design flags like `--item`, `--quantity`, `--unit-price` or use a well-maintained CLI parsing library. Yet there is no magic inside `main(String[] args)`: the Java launcher still passes **raw strings**, and the application or library parses the rules.

For example, `java --source 11 ArgsEcho.java --quantity=3` only produces a single string `args[0] = "--quantity=3"`. It does not automatically create a `quantity` variable or convert `3` into a number.

## 7. Running from Terminal, IDE, or CI: Respect the Boundary

**Terminal:** use `java --source 11 FileName.java ...` when you want to quickly test a single source file. Source-file mode compiles temporarily in memory and does not require prior `.class` files on disk.

**IDE:** the "Program arguments" field corresponds to arguments for `main`, while "VM options" corresponds to options such as `-D...` or `-Xmx...`. Field names depend on the IDE, but the two groups remain distinct. Check your run configuration if `args.length` does not match expectations.

**CI/scripts:** separate the command, arguments, and JVM configuration; check the **exit code** before treating the run as successful. If relying on data files or the working directory, use deterministic paths and working directories instead of assuming the terminal is already in the right place.

**Larger applications:** source-file mode fits experiments, small tools, and learning. For multi-module projects, dependencies, tests, or release packaging, configure a build tool (Maven/Gradle) and explicit runtime deployment. The same `String[] args` mechanism works when running a main class or JAR, differing only in invocation form:

```text
java --source 11 ArgsEcho.java arg1 arg2   # Run source file directly
java -cp out ArgsEcho arg1 arg2           # Run compiled class
java -jar app.jar arg1 arg2              # Run JAR with Main-Class
```

The latter two commands only work when **`out` already contains the matching class** or **`app.jar` actually exists with an entry point**; they illustrate where arguments go, not commands ready to run right after creating the source file.

### Sensitive Data

Do not pass passwords, API tokens, or secrets as command-line arguments: on some systems, arguments can appear in process lists, shell history, build/CI logs, or monitoring tools. In real applications, choose an appropriate secret-management mechanism (secret manager, credential provider, or access-controlled config) and avoid echoing sensitive content. `ArgsEcho` intentionally **prints every argument**, so use only non-sensitive test data.

## 8. Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `java: command not found` or `--source` unrecognized | Suitable JDK not installed, `PATH` misconfigured, or launcher version does not support invocation | Check `java --version`, `javac --version`, `java --help`, and active environment |
| `Could not find or load main class ArgsEcho.java` | Wrong file name/path or launcher not in the right mode | Verify the file exists, exact name, working directory, and JDK supports source-file mode |
| `ArrayIndexOutOfBoundsException` | Accessing `args[i]` when fewer values were passed | Check `args.length` first |
| `NumberFormatException` | Actual value cannot be parsed as a whole number | Catch exception and print valid usage guidance |
| A name with spaces gets split into multiple arguments | Missing quotes when invoking from the shell | Quote the value using the active shell's syntax |
| `-Dkey=value` shows up inside `args` | Option placed **after** the source file | Move `-D...` **before** the source file if intended as a system property |
| Typed `--help`, but program shows no help | Application does not handle this flag yet | Add `--help` handling in code or use a parser library |
| Unexpected wrong/negative numeric result | Missing validation or integer overflow | Validate input ranges and use `Math.multiplyExact` when appropriate |
| Source runs on one machine but fails with version error on another | Different JDKs or unsupported `--source` level | Align toolchains and check source levels accepted by the active JDK |

**Note on `--source`:** supported release values change across JDK versions; future JDKs may drop compilation support for very old levels. Always check the actual tool's help output rather than assuming `--source 11` is supported forever. If a lesson requires exact Java 11 APIs, use a maintained JDK and verify the compiler still supports level 11.

## 9. Self-Check Exercises

**Exercise 1 — Counting and preserving literal text.** Run:

```sh
java --source 11 ArgsEcho.java "Hello Java" 007 --dry-run
```

Predict `args.length` and each `args[i]` before running. Verify: there are **3 arguments**, respectively `Hello Java`, `007`, and `--dry-run`. None is automatically converted to a number or boolean flag.

**Exercise 2 — Distinguishing JVM options.** Run `ArgsEcho` twice, once with `-Ddemo.mode=study` **before** the source file name and once **after**. Explain why the `mode:` and `Argument count:` lines differ.

**Exercise 3 — Testing invalid inputs.** Run `Receipt` with **0 arguments**, with `quantity=abc`, with `quantity=0`, with `unit-price=-1`, and with three valid arguments. Confirm the stderr message, non-zero exit code on errors, and correct `Total` on the valid case.

**Exercise 4 — Extending the CLI.** Add support for a `--help` flag. When a user invokes `java --source 11 Receipt.java --help`, the program prints usage instructions and exits successfully; all other inputs should still be validated. Write tests for both with and without this flag. Hint: handle `args.length == 1 && "--help".equals(args[0])` **before** checking the required argument count.

### Completion Checklist

- [ ] Invoked `java --source 11 FileName.java ...` on a maintained JDK and verified the exact file.
- [ ] Can explain `args.length`, `args[0]`, and argument order.
- [ ] Ran examples with spaces, numbers as strings, and flags starting with `--`.
- [ ] Distinguished `-D...`/`-Xmx...` before the file from arguments after the file.
- [ ] Implemented count checks, parse-error handling, stderr output, and exit codes.
- [ ] Avoided passing secrets in arguments or test logs.

## 10. Current References

- [dev.java — Launching Simple Source-Code Programs](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/) — official guide to launching source directly and passing arguments.
- [Oracle JDK 25 — The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — launcher syntax, source-file mode, `--source`, and handling arguments after the file name.
- [OpenJDK JEP 330 — Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330) — the mechanism introduced in Java 11.
- [Java SE 11 — String API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html) and [Integer API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Integer.html) — the `strip`, `isBlank`, and `parseInt` methods used in the examples.

**Key point to remember:** For Java 11 source programs, **Java/JVM options go before the source file**, while **all application arguments go after the source file** into `main(String[] args)` as strings, in exact order. The application itself is responsible for interpreting, validating, and handling errors for those strings.
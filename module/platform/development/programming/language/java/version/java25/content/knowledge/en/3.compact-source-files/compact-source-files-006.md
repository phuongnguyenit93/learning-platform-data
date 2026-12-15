# Running Source Files Directly and Passing Command-Line Arguments

> **Chapter:** Compact Source Files  
> **Module:** `JAVA_VERSION_JAVA25` — learning Java 25 capabilities that remain useful for modern development, especially compact source files, module imports, flexible constructors, `ScopedValue`, and JDK tools.  
> **Topic:** Using `java File.java` to run a program directly from source code and receive arguments after the filename via `main(String[] args)`.  
> **Update scope:** Content follows Java SE 25 and official launcher documentation; uses only **finalized (official)** syntax, not older preview forms. Reference date: **27/11/2026**.

When you need to write a quick data-checking program, run a small calculation, or test a Java idea, you can create a `.java` file and run it directly **without running a separate `javac` command**. The Java launcher handles compilation and execution. In Java 25, JEP 512's **compact source files and instance main methods** syntax is final, keeping file contents concise.

For example, just one file `Greet.java`:

```java
void main(String[] args) {
    String name = args.length > 0 ? args[0] : "Java";
    IO.println("Hello, " + name + "!");
}
```

Open a terminal in the file's directory and run:

```bash
java Greet.java "Lan Anh"
```

Output:

```text
Hello, Lan Anh!
```

Here `"Lan Anh"` is **a single argument** because the shell keeps the quoted string with spaces as one argument. Java receives it at `args[0]`. The example also runs with no arguments: `java Greet.java` prints `Hello, Java!`.

## 1. Two related but distinct mechanisms

Two technologies meet in the command `java Greet.java`:

| Mechanism | What does it solve? | Status in JDK 25 |
|---|---|---|
| **`java` source-file mode** | Reads a source-file program, compiles before execution, locates entry point `main`, passes application arguments | Official launcher capability available since earlier JDKs and **still applicable** |
| **Compact source files + instance `main`, JEP 512** | Allows declaring methods/fields without an enclosing `class`; `main` need not be `public static` and may or may not take `String[] args` | **Final as of Java 25**; no `--enable-preview` needed |

Therefore, do not say "Java 25 just introduced `java File.java`." What Java 25 finalized is **compact source syntax and the expanded `main` invocation protocol**. A Java file with `public class App` and `public static void main(String[] args)` can also run via source-file mode without converting the whole project to compact source files.

Visualization:

```mermaid
flowchart TD
    A[Terminal: java Greet.java Lan] --> B[Java launcher: source-file mode]
    B --> C[Compiler compiles source code]
    C --> D{Has launchable main?}
    D -- No --> E[Report error and exit non-zero]
    D -- Yes --> F[Invoke main with appropriate args]
    F --> G[Print output to terminal]
```

The launcher compiles the source program into **memory for this run**. You do not manage `.class` files produced by direct execution. This **does not mean skipping compilation**: a file with syntax errors still fails before running.

## 2. Preparing the right JDK 25

Before starting the exercises, check the `java` and `javac` versions on your `PATH`:

```bash
java -version
javac -version
```

The output should indicate JDK 25; if it is an older JDK (such as 21 or 24), do not use it to verify JEP 512's finalized examples. Ensure the right runtime is used across your terminal, IDE, CI runner, and containers, as each environment may point to a different JDK.

A minimal lab directory:

```text
java25-cli-lab/
    Greet.java
    ArgsAudit.java
    Invoice.java
```

These files are **three standalone examples** from the following sections; none needs to import another. You can create each file in order and execute it directly from its directory.

### Running a source file vs. running a compiled class

| Need | Command | Behavior |
|---|---|---|
| Run directly from source | `java Greet.java` | Compiles and runs in a single launcher step |
| Run with two arguments | `java Greet.java Alice Bob` | `args[0]="Alice"`, `args[1]="Bob"` if used by the program |
| Lock language version when running source | `java --source 25 Greet.java Alice` | Compiles source under release 25 rules |
| Compile explicitly | `javac --release 25 Greet.java` | Generates class output for a subsequent run step |
| Run compiled class | `java Greet` | Uses class on classpath, **without** `.java` |

The commands on the last two rows are **two separate executions** (entered on separate terminal lines), shown for contrast against direct execution. `javac` and `java` are two different tools. For classes generated from compact source files, Java 25 documentation permits compiling with `javac Greet.java` and running `java Greet`; the class name chosen by the compiler is an implementation detail and should not be used as an API across components of a large application.

**Important:** `--source 25` sets the source release and available APIs when the launcher compiles; it **does not** install JDK 25 or enable an older JDK to understand Java 25 syntax. Compact source files are final, so `--enable-preview` is **not needed**.

## 3. Two forms of `main`: with and without parameters

In a Java 25 compact source file, both forms below are valid:

### 3.1. `void main()`: program does not read arguments

`Hello.java`:

```java
void main() {
    IO.println("Hello from Java 25");
}
```

Command:

```bash
java Hello.java
```

This suits beginners learning Java, fixed self-checks, or demos that need no terminal parameters.

**Limitation:** `main()` itself has no `String[] args`. If the task requires reading arguments, switch to `main(String[] args)` rather than assuming the launcher creates an implicit `args` variable inside a parameterless method. Tokens after the source filename do not become global variables.

### 3.2. `void main(String[] args)`: program reads arguments

`Who.java`:

```java
void main(String[] args) {
    if (args.length == 0) {
        IO.println("No name provided; usage: java Who.java <name>");
        return;
    }

    IO.println("Hello, " + args[0]);
}
```

Commands:

```bash
java Who.java Mai
java Who.java "Mai Anh"
java Who.java
```

The first prints `Hello, Mai`; the second prints `Hello, Mai Anh`; the third displays usage instructions instead of throwing `ArrayIndexOutOfBoundsException`.

**Entry-point selection rule in Java 25:** if a launchable `main(String[] args)` exists, the launcher prioritizes it; otherwise, the launcher looks for a launchable `main()`. A `main` method can be an **instance method**, without requiring `static` or `public`, provided it satisfies access/signature rules. When an instance method is selected, the launcher creates an instance of the implicitly declared class and invokes that method.

Comparison example:

```java
void main() {
    IO.println("no-args main");
}

void main(String[] args) {
    IO.println("args main: " + args.length);
}
```

Save as `ChooseMain.java` and run `java ChooseMain.java a b`. The output is `args main: 2`, not the `main()` call. In real applications, keep **a single clear entry point** so readers never have to recall precedence rules.

### 3.3. `IO.println(...)` is the finalized Java 25 syntax

`IO` is a class in `java.lang`; in Java 25 call **`IO.println(...)`**, **`IO.print(...)`**, or `System.out.println(...)`. **Do not use** unqualified `println("...")` calls seen in older preview docs: `IO`'s static methods **are no longer automatically static-imported** into compact source files now that JEP 512 is final.

In addition, compact source files auto-import public types of packages exported by `java.base`, matching the idea of `import module java.base;`. You can use `List`, `Map`, and `Path` without writing many explicit imports in a compact file. This **does not** add module dependencies for libraries outside `java.base`, nor does it expose unexported packages.

## 4. Command-line boundary: launcher options vs. program args

This rule resolves most CLI errors:

```text
java [JVM/launcher options] <source-file.java> [application arguments]
     |                     |                  |
     Processed by Java      source file        received by main(String[] args)
```

Tokens **before** the filename are where Java/VM options go, such as `-D`, `-Xmx`, `--class-path`, and `--source`. Every token **after** the source filename is passed to the program; the launcher never turns them into JVM options.

Create `ArgsAudit.java`:

```java
void main(String[] args) {
    IO.println("app.mode (JVM property): "
            + System.getProperty("app.mode", "unset"));

    IO.println("Arg count: " + args.length);
    for (int i = 0; i < args.length; i++) {
        IO.println("args[" + i + "] = [" + args[i] + "]");
    }
}
```

Valid example:

```bash
java -Dapp.mode=dev ArgsAudit.java --mode=fast "hello world"
```

Expected output:

```text
app.mode (JVM property): dev
Arg count: 2
args[0] = [--mode=fast]
args[1] = [hello world]
```

Now swap the order:

```bash
java ArgsAudit.java -Dapp.mode=dev
```

Output:

```text
app.mode (JVM property): unset
Arg count: 1
args[0] = [-Dapp.mode=dev]
```

In the second command, `-Dapp.mode=dev` **is just an application argument string**, not a system property. Token position alone changes its meaning.

| Command | What does `main` receive? | Meaning |
|---|---|---|
| `java ArgsAudit.java alpha beta` | `["alpha", "beta"]` | Two separate arguments |
| `java ArgsAudit.java "alpha beta"` | `["alpha beta"]` | One argument containing spaces |
| `java ArgsAudit.java --verbose` | `["--verbose"]` | Flag **interpreted by the application itself** |
| `java -Xmx256m ArgsAudit.java x` | `["x"]` | `-Xmx256m` is a JVM option |
| `java ArgsAudit.java -Xmx256m` | `["-Xmx256m"]` | String `-Xmx256m` is just application input |
| `java --source 25 ArgsAudit.java x` | `["x"]` | Selects source version 25; not an application argument |
| `java -Dapp.mode=test ArgsAudit.java x` | `["x"]` | Sets JVM property; read in code via `System.getProperty` |

`args[]` contains **`String`** values; it does not automatically parse numbers, booleans, key=value pairs, or dates. A `--verbose` token does nothing unless your code reads and handles it. Likewise, `--` after the filename does not create a GNU-style parser: it remains an application token unless you implement that convention.

## 5. Quotes, spaces, and argument ordering

Splitting a command line into tokens is done by the **shell** before Java receives `args`. Java receives an **already-split string array**, not the raw command line typed by the user.

```bash
java ArgsAudit.java "Nguyen Van A" 2026 --debug
```

In code:

```text
args.length = 3
args[0] = Nguyen Van A
args[1] = 2026
args[2] = --debug
```

Practical notes:

- Quote **values containing spaces**, such as `"Sample data"` or paths like `"C:\Users\Public\My Data\input.csv"` on Windows.
- For Unicode arguments, save source files as UTF-8 and ensure your terminal/font supports those characters; garbled terminal display does not mean `args` failed if the code points are intact.
- In PowerShell, Bash, and CMD, escaping and expansion rules differ; when passing literal quotes, `$`, or special characters, use the **specific shell's** syntax and verify with `ArgsAudit`.
- Do not concatenate user-input parameters into a single shell command string unless necessary: injection and quoting bugs are far more likely. When invoking external programs from Java, prefer `ProcessBuilder` with an argument list.
- Arguments are **untrusted data**. Validate length, types, ranges, paths, permissions, and formats before use.

If the source filename itself contains spaces, remember to quote the **file path** as well:

```bash
java "examples/quick scripts/ArgsAudit.java" "hello world"
```

Condition: the file must actually exist at that path relative to the **current working directory**. The `/` separator in the example is cross-platform; on Windows you can also use `.\examples\quick scripts\ArgsAudit.java` with appropriate quotes.

## 6. Complete practice: billing program from arguments

Problem: the user passes unit price and quantity in the terminal, and the program computes the total **without silent overflow**. A display currency `VND` or `USD` may be chosen; the example **performs no currency conversion**.

Create `Invoice.java`:

```java
void main(String[] args) {
    if (args.length < 2 || args.length > 3) {
        usage();
        System.exit(2);
    }

    try {
        long unitPrice = Long.parseLong(args[0]);
        int quantity = Integer.parseInt(args[1]);
        String currency = args.length == 3 ? args[2] : "VND";

        if (unitPrice < 0 || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Unit price must be >= 0 and quantity must be > 0");
        }

        if (!currency.equals("VND") && !currency.equals("USD")) {
            throw new IllegalArgumentException(
                    "Currency accepts only VND or USD");
        }

        long total = Math.multiplyExact(unitPrice, (long) quantity);

        IO.println("Unit price: " + unitPrice + " " + currency);
        IO.println("Quantity  : " + quantity);
        IO.println("Total     : " + total + " " + currency);

    } catch (IllegalArgumentException | ArithmeticException ex) {
        System.err.println("Error: " + ex.getMessage());
        usage();
        System.exit(2);
    }
}

void usage() {
    System.err.println(
        "Usage: java Invoice.java <unit-price> <quantity> [VND|USD]");
}
```

**Design explanation:**

1. `args.length` must be 2 or 3; never access `args[0]` immediately on a potentially empty array.
2. `Long.parseLong` and `Integer.parseInt` convert `String` to numbers; invalid input throws `NumberFormatException` (a subclass of `IllegalArgumentException`).
3. Only positive quantities are accepted; do not treat any parsable integer as valid.
4. `Math.multiplyExact` throws `ArithmeticException` when `long` multiplication overflows, instead of silently producing a wrong wrapped value.
5. `System.err` is used for usage/errors; `IO.println` prints results to standard output. `System.exit(2)` is a CLI error code; successful runs exit normally with code 0.
6. `currency` is only a **unit label**. The program does not convert exchange rates. For real money calculations, consider `BigDecimal`, rounding rules, and domain standards instead of arbitrary `long` math.

Run the following cases:

```bash
java Invoice.java 25000 3
java Invoice.java 15 4 USD
java Invoice.java 25000 0
java Invoice.java abc 2
java Invoice.java
```

Expected results:

| Command | Result |
|---|---|
| `java Invoice.java 25000 3` | `Total     : 75000 VND` (display includes alignment spaces) |
| `java Invoice.java 15 4 USD` | `Total     : 60 USD` |
| `java Invoice.java 25000 0` | Invalid quantity message, exit code 2 |
| `java Invoice.java abc 2` | Number parsing error and usage, exit code 2 |
| `java Invoice.java` | Usage instructions, exit code 2 |

In Bash check the exit code of the last command with `echo $?`; in PowerShell check `$LASTEXITCODE`. Do not inspect the exit code after running an **unrelated** command in between, as it will no longer reflect `Invoice.java`.

### 6.1. Overflow case

```bash
java Invoice.java 9223372036854775807 2
```

`9223372036854775807` is `Long.MAX_VALUE`. Multiplying by 2 exceeds `long` bounds, so `Math.multiplyExact` throws `ArithmeticException` and the program reports an error. This exercise demonstrates a practical CLI skill: **validating input and failing controllably** instead of continuing with corrupted values.

### 6.2. Separating user errors from system errors

In long-lived tools, separate exit codes: for instance, code 2 for invalid invocation/input; code 1 for execution/infrastructure errors. This is a **convention chosen by the tool**, not mandated by Java. Avoid catching `Throwable` and exiting 0, which tricks automation/CI into thinking a failed job succeeded.

## 7. Running on Windows, macOS, and Linux

The core syntax is the same because `java` is the JDK launcher:

| Environment | Sample command | Key detail |
|---|---|---|
| Windows PowerShell | `java .\Invoice.java 25000 3` | `.\` specifies a relative file in the current directory |
| Windows CMD | `java Invoice.java 25000 3` | Requires JDK on `PATH` |
| Bash on macOS/Linux | `java ./Invoice.java 25000 3` | `./` points to a file in the current directory |
| Any environment | `java --source 25 Invoice.java 25000 3` | Explicitly specifies source release; requires a runtime supporting Java 25 |

**You do not need `chmod +x` just to run `java Invoice.java ...`**. You are invoking `java`, not executing the Java file directly as an OS binary. Shell scripts and shebangs have separate OS and launcher rules; they are a different topic and not a requirement for compact source files.

If you run the command from the wrong directory, you will get a file-not-found error. Use a relative or absolute path to the file and check your working directory:

```bash
pwd
```

In PowerShell you can use `Get-Location`. Do not assume Java automatically changes the working directory to the source file's folder. When a program uses `Path.of("data.txt")`, relative paths are normally resolved against the **process working directory**, not the source file's location.

## 8. Advanced source-file mode: `--source`, classpath, and multiple files

### 8.1. When to use `--source 25`?

For `.java` files run on JDK 25, usually you only need:

```bash
java Invoice.java 25000 3
```

You can explicitly specify the syntax/API version:

```bash
java --source 25 Invoice.java 25000 3
```

For files **without a `.java` extension**, the launcher recognizes source-file mode only if `--source` is supplied. For instance, a text file named `quickcheck` containing:

```java
void main(String[] args) {
    IO.println("Arg count: " + args.length);
}
```

is run as:

```bash
java --source 25 quickcheck abc def
```

Do not run `java quickcheck abc def` when `quickcheck` is a source file lacking `.java`: the launcher may interpret `quickcheck` as a class name to run.

In source-file mode, `--source 25` specifies the release for the launcher's compilation step, constraining language/APIs to that release. It does not turn JDK 25 preview features into final ones, nor does it let a JDK below 25 run Java 25 source.

### 8.2. Dependencies outside the JDK

If the code depends on a prepared JAR, pass the classpath **before** the source file:

```bash
java --class-path "lib/example.jar" Program.java arg1
```

`Program.java` must actually import/use APIs present in the JAR; `example.jar` is an illustrative path. A classpath flag placed after the source filename is not recognized as a launcher option. With the Java Platform Module System, configure `--module-path`/`--add-modules` as needed for each library.

For larger projects with multiple JARs, annotation processors, dependency locking, tests, packaging, and releases, **using Maven/Gradle with an explicit toolchain** is usually far more maintainable than ad-hoc source-run commands. Source-file mode compiles automatically without running annotation processors the way a configured `javac` build does; pay special attention if trying Lombok or code generation.

### 8.3. Do not equate source-file mode with "only one Java file allowed"

With **launch multi-file source-code programs** (JEP 458), the Java launcher can compile additional related source files found in the source tree when running in source-file mode. Thus `java Main.java` does not strictly limit an entire program to a single file, though it still requires a valid source root, package layout, and dependencies.

Compact source files are a way to **reduce enclosing boilerplate in a file**; the source-file launcher is a way to **launch source code directly**. They have independent purposes. When splitting an application into multiple packages/modules, favor ordinary structure with clear class names and a build tool rather than forcing implicit classes everywhere.

### 8.4. When is explicit compilation needed?

```bash
javac --release 25 Invoice.java
java Invoice 25000 3
```

In this lab, this option illustrates inspecting class output, controlling compilation separately, or preparing for packaging. Here `java Invoice` runs the compiled **class**, not source-file mode. If you do not want `.class` files generated on disk, `java Invoice.java ...` suffices.

In source-file mode, compilation errors print to stderr and the Java launcher exits with a non-zero status code. CI scripts can therefore rely on exit status rather than parsing English error messages.

## 9. Common errors when passing arguments

| Symptom | Typical cause | Fix |
|---|---|---|
| `ArrayIndexOutOfBoundsException` on `args[0]` | No arguments passed | Check `args.length`, provide defaults, or print usage |
| `NumberFormatException` | Token is not a valid number | Parse inside `try/catch` and explain the valid format |
| A name with spaces becomes multiple arguments | Missing quotes in shell invocation | `java Who.java "Mai Anh"` |
| `-Dmode=test` does not set a JVM property | Placed `-D` **after** the filename | Move before `.java`: `java -Dmode=test App.java ...` |
| `--source` ends up inside `args` | Placed after the filename | Put `--source 25` before the source file |
| `IO.println(...)` reported missing | Old JDK or IDE not set to Java 25 | Verify `java -version` and toolchain |
| `println("...")` fails to compile | Copied old preview syntax without `IO.` | Use `IO.println("...")` in finalized Java 25 |
| `NoSuchFileException` when reading input file | Relative path incorrect for current working directory | Check `pwd`/`Get-Location` and passed path |
| `Could not find or load main class` | Ran `java File` without compiling or mistyped filename | For source use `java File.java`; for class use `java File` after `javac` |
| Source file without `.java` treated as class name | Did not specify source-file mode | Use `java --source 25 filename ...` |
| Command accepted but input is ignored | Used `void main()` which has no `args` | Choose `void main(String[] args)` |
| Build fails on an older JDK | Compact source files are not final there | Use JDK 25+ or write class/main for the target version |
| Class/file naming confusion | Created compact file then tried using implicit class as public API | Use explicit class/package when code must be reused or built as a library |

Note: run `java -version` in the **same terminal** as the examples to avoid confusion when multiple JDKs are installed or IDE/CI uses a different version.

## 10. Misconceptions to eliminate

### Misconception 1: "Direct execution does not compile"

False. The Java launcher compiles the source code before invoking the entry point; it only skips a manual `javac` step by the user. Syntax errors will still fail compilation.

### Misconception 2: "Without `class`, it is not standard Java"

False. JEP 512 finalized this in Java 25 as a **compact source file** with an implicitly declared class. This construct simplifies small programs rather than replacing classes, packages, and modules in large-scale programming.

### Misconception 3: "Typing `--help` after the filename makes Java print help automatically"

False. That is an **application argument**. If `Invoice.java` does not implement `--help`, it will treat `--help` as invalid input. To support `--help`, the application must implement its own parser or use a CLI library.

### Misconception 4: "Compact source files still need `--enable-preview`"

False on **Java 25 or later**. JEP 512 is final, so `IO.println` and instance `main` run normally on a compatible JDK. Only if you simultaneously use **another preview feature** do you need `--enable-preview` for that feature under the matching release.

### Misconception 5: "`void main()` automatically gets `args` if arguments are passed"

False. To receive arguments, declare `void main(String[] args)`. A parameterless method has no implicit `args` variable.

### Misconception 6: "Passing passwords on the command line is safe because it only runs once"

Bad practice. Command-line arguments can be recorded in shell history, process listings, job logs, or observability tools. For passwords/tokens, prefer secret management mechanisms or secure input appropriate to the environment; never print secrets in `ArgsAudit` and send logs to shared systems.

## 11. Testing CLI programs without a framework

Create `ArgsAudit.java` from section 4 and `Invoice.java` from section 6, then run the scenarios. Verify not only the output but also the **exit code**.

| Test | Input | Expected |
|---|---|---|
| Empty args | `java ArgsAudit.java` | `args.length=0` |
| Two tokens | `java ArgsAudit.java a b` | Two elements: `a` and `b` |
| One token with spaces | `java ArgsAudit.java "a b"` | One element `a b` |
| JVM property before source | `java -Dapp.mode=dev ArgsAudit.java x` | Property `dev`, args array contains only `x` |
| JVM-looking token after source | `java ArgsAudit.java -Dapp.mode=dev` | Property `unset`, args array contains `-Dapp.mode=dev` |
| Valid calculation | `java Invoice.java 25000 3` | `75000 VND`, exit code 0 |
| Missing parameters | `java Invoice.java` | Usage, exit code 2 |
| Invalid format | `java Invoice.java abc 2` | Error, exit code 2 |
| Overflow | `java Invoice.java 9223372036854775807 2` | Error, exit code 2 |
| Locked source version | `java --source 25 Invoice.java 10 2` | `20 VND` on compatible JDK 25 |

On Bash you can check immediately:

```bash
java Invoice.java abc 2
echo $?
```

On PowerShell:

```powershell
java .\Invoice.java abc 2
$LASTEXITCODE
```

When teaching or reviewing, ask learners to explain **which terminal token produced each `args` element**, and how the invocation changes if an option moves from before `Invoice.java` to after it.

## 12. When to use compact source files vs. a standard project?

**Use them** for small programs: lessons, quick verification tools, small-scale CSV processing, Java 25 feature demos, and local maintenance scripts that do not depend on large frameworks.

**Move to standard Java project structure** when introducing multiple packages, integration tests, external libraries, complex config/secret handling, critical data, or tools that must be released and maintained across environments. At that point, use explicit classes/packages, Maven/Gradle toolchains, and proper distribution artifacts (JARs, containers).

You can still keep `main(String[] args)` as the entry point in large applications; **compact files are not required** in order to use program arguments. What matters is defining a clear CLI, validating inputs, and documenting the contract of every flag and positional parameter.

### Checklist before using in real work

- [ ] Use JDK 25+ when writing compact source files with final syntax; verify toolchain across all environments.
- [ ] Distinguish source-file mode from JEP 512 syntax.
- [ ] If reading arguments, declare `main(String[] args)` and check `args.length`.
- [ ] Distinguish JVM options **before** the filename from arguments **after** the filename.
- [ ] Validate numbers, enums, paths, and handle exceptions with clear messages.
- [ ] Separate stdout for results and stderr for errors/usage; return appropriate exit codes.
- [ ] Never pass or log secrets via arguments when safer options exist.
- [ ] Do not pass `--enable-preview` just for finalized JEP 512; do not use unqualified `println` from old docs.
- [ ] For larger projects, prefer explicit packages/classes and a build tool instead of maintaining ad-hoc scripts.

## 13. Extended practice exercises

**Exercise 1 — Language-selectable greeter.** Write `GreetCli.java` accepting `<name> [vi|en]`. If no name is given, print usage and exit with a non-zero code. Running `java GreetCli.java "Mai Anh" vi` must produce a Vietnamese greeting; `en` produces an English greeting. Reject language codes outside the supported list.

**Exercise 2 — Path checker.** Write `Exists.java` taking exactly one path: `java Exists.java "data/my file.txt"`. Use `Path.of(args[0])` and `Files.exists(...)`, noting that relative paths resolve against the working directory. Do not read or write sensitive data.

**Exercise 3 — Comparing JVM options and program arguments.** Using `ArgsAudit.java`: run `java -Dapp.mode=prod ArgsAudit.java --dry-run`, then move `-Dapp.mode=prod` after `ArgsAudit.java`. Record `System.getProperty` and the full `args[]`, and explain the difference.

**Exercise 4 — Standardizing error handling.** Upgrade `Invoice.java` to support `--help` and `--currency=USD` using a custom parser written in the app. Test missing data, negative numbers, overflow, and unknown flags; standardize exit codes and output streams.

**Exercise 5 — Migrating to an explicit class.** Rewrite `Invoice.java` as `public class Invoice` with `public static void main(String[] args)` in a regular package. Keep CLI behavior and tests identical. This proves compact source files are a **concise expression** of Java, not a separate language or runtime.

**Completion criteria:** learners can run source files directly, accurately predict each `args[i]`, handle errors and exit codes, avoid confusing program args with VM options, understand the scope limits of compact source files, and know that JEP 512 is final.

## 14. Official References

1. [Java SE 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): compact syntax, `IO`, implicit imports, and `main` selection order.
2. [Java SE 25 — The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): source-file mode, ordering of launcher options/source file/arguments, `--source`, classpath, and compilation.
3. [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): language design **finalized** in JDK 25.
4. [JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458): extends the source-file launcher to multiple related source files.
5. [Java SE 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): `import module java.base` and the implicit import mechanism in compact source files.
6. [Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms JEP 512 final status and differences from Java 21–24 previews.
7. [Java SE 25 — `java.lang.IO` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): using `IO.println` and basic console I/O.

**Remember:** `java File.java arg1 arg2` performs a compile-and-run of the source file; `arg1` and `arg2` are the inputs to `main(String[] args)`. Put JVM options **before** the filename; put application arguments **after** the filename. In Java 25, `void main(String[] args)` in a compact source file is an **official feature**, simple and practical when used within its intended scope.

# Using main with String[] to Handle Command-Line Arguments in Java 25

A Java program does not necessarily receive all its input from the keyboard or a configuration file. When running from a terminal, CI/CD, or an automated task, you can pass **command-line arguments** directly to the application. The `main(String[] args)` method is the entry point that receives these values, such as a file name to process, iteration count, execution mode, or display options.

This lesson belongs to the **Main Methods** chapter of the `JAVA_VERSION_JAVA25` module. In Java 25, **compact source files and instance main methods** have become official features (JEP 512), so you can write short programs without an explicit class declaration or `static`. Even so, `String[] args` **remains the standard mechanism for receiving arguments**; understanding it helps you design reliable CLIs and prepare for more modern Java 25 hands-on exercises.

> **Current scope:** The examples use Java 25 GA without requiring `--enable-preview`. This lesson focuses on syntax and behavior still supported in Java 25; legacy APIs kept only for backward compatibility or preview `main` mechanisms from before Java 25 are not used as guidance for new implementations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how the `String[] args` array is created and which parts of the `java` command become array elements.
2. Use `main(String[] args)` in both **ordinary classes** and **compact source files** in Java 25.
3. Distinguish `main(String[])`, `main(String...)`, and `main()`; know which method Java 25 prioritizes at launch.
4. Read positional arguments and named options such as `--name`, `--times`, and `--uppercase`.
5. Validate missing, invalid, and duplicate arguments, and handle strings containing whitespace.
6. Return clear exit codes so terminals/CI can recognize success or failure.
7. Write tests for CLI logic without having to call `System.exit` inside each test.

The running example is a user-greeting application. Though simple, it demonstrates enough principles to scale into a data-ingestion tool, batch processor, or automated task.

## 2. Which Forms of main Does Java 25 Allow?

The familiar way remains valid:

```java
public class HelloCli {
    public static void main(String[] args) {
        System.out.println("Số đối số: " + args.length);
    }
}
```

Java 25 extends the entry point lookup protocol under Java Language Specification `12.1.4` and JEP 512. A method can serve as a starting point if its name is `main`, it returns `void`, it has **one `String[]` parameter or no parameters**, and it has `public`, `protected`, or package-private access; it can be `static` **or instance**.

| Declaration | Valid Java 25 entry point? | Receives CLI arguments? |
|---|---|---|
| `public static void main(String[] args)` | Yes | Yes |
| `static void main(String[] args)` | Yes | Yes |
| `void main(String[] args)` | Yes, as an instance main | Yes |
| `void main(String... args)` | Yes, `String...` is equivalent to an array in method declarations | Yes |
| `public static void main()` | Yes | No |
| `void main()` | Yes, as an instance main | No |
| `private static void main(String[] args)` | Not a valid entry point | — |
| `int main(String[] args)` | Not a valid entry point | — |
| `void main(String text)` | Not a valid entry point | — |

**Selection rule:** if the class has a valid `main(String[])`, Java **prioritizes that method**, regardless of whether it is static or instance. Only when no matching method taking an array exists does Java select the parameterless `main()`.

Example:

```java
class SelectionDemo {
    static void main() {
        System.out.println("Không có args");
    }

    void main(String[] args) {
        System.out.println("Có args: " + args.length);
    }
}
```

Running `java SelectionDemo.java abc` will invoke **instance `main(String[])`** and print `Có args: 1`. If the selected method is an instance method, Java must create an object using a suitable no-argument constructor. Do not try to declare both static and instance `main(String[])` with the same signature: Java does not allow two methods differing only by `static`.

### 2.1. Compact Source File with `main(String[] args)`

Create `ArgsDemo.java` **without declaring a class**:

```java
void main(String[] args) {
    System.out.println("Số đối số: " + args.length);

    for (int i = 0; i < args.length; i++) {
        System.out.printf("args[%d] = <%s>%n", i, args[i]);
    }
}
```

Run directly with Java 25:

```bash
java ArgsDemo.java red "Nguyễn An" --debug
```

Expected output:

```text
Số đối số: 3
args[0] = <red>
args[1] = <Nguyễn An>
args[2] = <--debug>
```

In Java 25, this file is a **compact source file**: the compiler generates an implicit class to hold the top-level members. You can still write helper functions, loops, expressions, and `main(String[])` just as in an ordinary class. This feature is **finalized** and does not require `--enable-preview`.

As an application scales to multiple packages, modules, or entry points, explicitly named classes remain useful for managing APIs, testing, and distribution. Java 25's support for compact source files does not force every project to abandon class structure.

## 3. What Values Does the Java Launcher Pass into args?

JDK 25 launcher syntax:

```text
java [JVM-options] ClassName [app-arguments...]
java [JVM-options] FileName.java [app-arguments...]
java [JVM-options] -jar app.jar [app-arguments...]
java [JVM-options] --module module.name[/ClassName] [app-arguments...]
```

**Everything after the class/file name or after `app.jar`** is passed to `main(String[] args)`. Everything before it is processed by the `java` launcher/JVM. Java **does not automatically parse** `--name`, `--times`, or `--format=json` into configuration objects; each token is initially just a `String`.

Examples with `ArgsDemo.java`:

| Command | Program's `args` |
|---|---|
| `java ArgsDemo.java` | Empty array, `length == 0` |
| `java ArgsDemo.java a b` | `["a", "b"]` |
| `java ArgsDemo.java "a b" c` | `["a b", "c"]` |
| `java ArgsDemo.java --times 3` | `["--times", "3"]` |
| `java ArgsDemo.java --times=3` | `["--times=3"]`, only **one** string |
| `java -Xmx256m ArgsDemo.java a` | `["a"]`, `-Xmx256m` is a JVM option |
| `java ArgsDemo.java -Xmx256m` | `["-Xmx256m"]`, the program decides how to handle it |

With `java -jar tool.jar --name "Nguyễn An"`, the two elements passed to the application are `"--name"` and `"Nguyễn An"`. The JAR needs an appropriate entry point declared in its manifest or a launchable packager.

### 3.1. The Shell Splits Arguments Before Java Runs

In common terminals, double quotes wrap a value containing spaces into **one** argument:

```bash
java ArgsDemo.java --name "Nguyễn Văn An"
```

When executed, `args.length == 2`: `args[0] == "--name"` and `args[1] == "Nguyễn Văn An"`. If quotes are omitted, the shell usually splits it into multiple tokens. Escaping rules and variable/special-character expansion depend on Bash, Zsh, PowerShell, or CMD; test in the actual terminal rather than manually concatenating shell strings.

### 3.2. What Does the args Array Contain and Not Contain?

- Elements are `String` values in the order passed; the first element is at index `0`.
- Under normal launching, **no arguments** means `args.length == 0`; there is no need to assume `args == null`.
- `args` does **not** contain the class name or `.java` filename being run.
- `args` does **not** contain JVM options already consumed by the launcher.
- `--help`, `--dry-run`, `--`, and `--key=value` have meaning only if the **application's parser** or a CLI library explicitly defines them.
- Java does not automatically coerce `"12"` to an `int`, does not verify valid paths, and does not stop users from passing the same option twice.

This example requires distinguishing raw data from type-checked data; use `Integer.parseInt`, `Path.of`, or validation according to the CLI contract before passing values into business logic.

## 4. Reading Positional Arguments

A minimal CLI may require the **name** as the first element and the **greeting count** as the second element.

```java
public class PositionalGreeting {

    public static void main(String[] args) {
        if (args.length != 2) {
            System.err.println(
                "Cách dùng: java PositionalGreeting.java <ten> <so-lan>");
            System.exit(2);
        }

        String name = args[0];

        if (name.isBlank()) {
            System.err.println("Tên không được rỗng.");
            System.exit(2);
        }

        int count;
        try {
            count = Integer.parseInt(args[1]);
        } catch (NumberFormatException ex) {
            System.err.println("Số lần phải là số nguyên.");
            System.exit(2);
            return;
        }

        if (count < 1 || count > 5) {
            System.err.println("Số lần phải nằm trong khoảng 1..5.");
            System.exit(2);
        }

        for (int i = 0; i < count; i++) {
            System.out.println("Xin chào, " + name + "!");
        }
    }
}
```

Save `PositionalGreeting.java` and run:

```bash
java PositionalGreeting.java "Nguyễn An" 2
```

Output:

```text
Xin chào, Nguyễn An!
Xin chào, Nguyễn An!
```

**Why check `args.length` before reading `args[0]` or `args[1]`?** If run with insufficient arguments, accessing a non-existent element causes an `ArrayIndexOutOfBoundsException` and prints a confusing stack trace. Validating the input contract helps return consistent messages and error codes.

**Why is `try/catch` needed when parsing numbers?** `Integer.parseInt("hai")` throws `NumberFormatException`; invalid CLI input should not become an unhandled runtime error. The snippet uses `System.exit` to illustrate error codes inside `main`; the next section separates logic to make testing easier.

### 4.1. Drawbacks of Positional Arguments

With `PositionalGreeting "An" 3`, users must remember the position of each parameter. When an application has many optional values, inserting an element in the middle can cause older commands to be misinterpreted.

| Suitable for positional arguments | Suitable for named options |
|---|---|
| Only 1–2 clear mandatory parameters | Many optional parameters with default values |
| Order carries domain meaning | Want to pass parameters in arbitrary order |
| Short, manually executed commands | CLIs used in CI/scripts needing self-description |

The next section uses `--name`, `--times`, and `--uppercase` for a more usable contract.

## 5. Designing the CLI Interface Before Coding

Choose a contract for the `GreetingCli` command:

```text
java GreetingCli.java --name <ten> [--times <1..5>] [--uppercase]
java GreetingCli.java --help
```

| Option | Type | Required | Rules |
|---|---|---|---|
| `--name` | String | Yes | Non-empty, not blank-only, max length 60 characters |
| `--times` | Integer | No | Default 1, from 1 to 5 |
| `--uppercase` | Boolean flag | No | Does not take `true` or `false` |
| `--help` | Help flag | No | Used **alone** to print usage |
| Unrecognized option | — | — | Error, exit code 2 |
| Duplicate option | — | — | Error to avoid ambiguous configuration |

Examples:

```bash
java GreetingCli.java --name "Nguyễn An" --times 2
java GreetingCli.java --uppercase --name Lan
java GreetingCli.java --help
```

Also define exit codes:

- `0`: ran successfully or printed `--help`.
- `2`: invalid argument syntax/value.

This is a **convention chosen by the application**, not a JVM rule requiring all argument errors to return `2`. For real batch programs, additional codes can be added for file I/O, network, or business errors and documented in the CLI contract.

## 6. Complete CLI: Parsing, Validating, and Returning an Exit Code

Create `GreetingCli.java` below. This example uses an **explicit class** so learners can easily isolate the parser for testing; `switch` expressions and `String.isBlank()` are stable Java features still well suited on Java 25.

```java
import java.io.PrintStream;
import java.util.Locale;

public final class GreetingCli {

    private GreetingCli() {
    }

    public static void main(String[] args) {
        int exitCode = run(args, System.out, System.err);
        if (exitCode != 0) {
            System.exit(exitCode);
        }
    }

    // Package-private so tests can call it directly without terminating the JVM.
    static int run(String[] args, PrintStream out, PrintStream err) {
        if (args.length == 1 && "--help".equals(args[0])) {
            printUsage(out);
            return 0;
        }

        String name = null;
        int times = 1;
        boolean timesSpecified = false;
        boolean uppercase = false;

        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--name" -> {
                    if (name != null) {
                        return invalid(err, "--name bị lặp.");
                    }
                    if (i + 1 >= args.length) {
                        return invalid(err, "--name thiếu giá trị.");
                    }
                    name = args[++i].trim();
                    if (name.isBlank() || name.length() > 60
                            || name.startsWith("--")) {
                        return invalid(err, "--name không hợp lệ.");
                    }
                }
                case "--times" -> {
                    if (timesSpecified) {
                        return invalid(err, "--times bị lặp.");
                    }
                    if (i + 1 >= args.length) {
                        return invalid(err, "--times thiếu giá trị.");
                    }

                    String rawTimes = args[++i];
                    try {
                        times = Integer.parseInt(rawTimes);
                    } catch (NumberFormatException ex) {
                        return invalid(err, "--times phải là số nguyên.");
                    }

                    if (times < 1 || times > 5) {
                        return invalid(err, "--times phải nằm trong 1..5.");
                    }
                    timesSpecified = true;
                }
                case "--uppercase" -> {
                    if (uppercase) {
                        return invalid(err, "--uppercase bị lặp.");
                    }
                    uppercase = true;
                }
                default -> {
                    return invalid(err, "Không hỗ trợ: " + args[i]);
                }
            }
        }

        if (name == null) {
            return invalid(err, "Thiếu tham số bắt buộc --name.");
        }

        String message = "Xin chào, " + name + "!";
        if (uppercase) {
            message = message.toUpperCase(Locale.ROOT);
        }

        for (int i = 0; i < times; i++) {
            out.println(message);
        }
        return 0;
    }

    private static int invalid(PrintStream err, String message) {
        err.println("Lỗi: " + message);
        err.println("Dùng --help để xem hướng dẫn.");
        return 2;
    }

    private static void printUsage(PrintStream out) {
        out.println("""
            Cách dùng:
              java GreetingCli.java --name <ten> [--times <1..5>] [--uppercase]
              java GreetingCli.java --help

            Ví dụ:
              java GreetingCli.java --name "Nguyễn An" --times 2
            """);
    }
}
```

**Key decisions in the code:**

1. `main(String[])` only coordinates and returns the exit code; the logic in `run(...)` is easy to invoke directly from tests.
2. `switch(args[i])` processes each token; options taking a value increment `i` to consume the next element.
3. `Integer.parseInt` converts the string into a numeric type and catches errors at the right place.
4. `timesSpecified` distinguishes "no `--times` yet" from "the user supplied `--times 1`", enabling duplicate-option detection.
5. `--uppercase` is a boolean flag; the code does not automatically support `--uppercase=true`.
6. `Locale.ROOT` keeps uppercase conversion independent of the server's default locale; if a product requires language-specific rules, choose the appropriate `Locale`.
7. Do not pass `String[] args` directly into OS commands, SQL statements, or sensitive logs; data is only used after parsing and validation.

**Defined limitations:** `--help` is only valid as the sole argument; a `--name` starting with `--` is rejected; `--name=An` and `--times=3` are not yet supported. These choices belong to the **parser contract**, not limitations of Java 25.

### 6.1. Running in Source-File Mode

```bash
java --version
java GreetingCli.java --name "Nguyễn An" --times 2
java GreetingCli.java --uppercase --name Lan
java GreetingCli.java --help
```

To run the source file directly, use **JDK 25** with no manual `javac` step needed. The launcher compiles and executes the source code. This is a supported execution mode, not a preview feature.

### 6.2. Compiling and Running the Class

```bash
javac --release 25 GreetingCli.java
java GreetingCli --name "Nguyễn An" --times 2
```

Clearly distinguish the two forms:

- `java GreetingCli.java ...`: the launcher processes a **source file**.
- `java GreetingCli ...`: the launcher searches for a **compiled class** on the appropriate classpath.

Do not append `.class` to the class name in the second command. If using a package, place the file in the matching directory structure and supply the fully qualified class name when launching.

### 6.3. Packaging a JAR with an Entry Point

For the class example in the unnamed package:

```bash
javac GreetingCli.java
jar --create --file greeting-cli.jar --main-class GreetingCli GreetingCli.class
java -jar greeting-cli.jar --name "Nguyễn An" --times 2
```

`java -jar` forwards tokens after the JAR name to the application's entry point. For large Maven/Gradle projects, use the appropriate packaging plugin and verify the actual configured manifest/main class.

## 7. Success and Failure Scenarios

| Command (shortened after `GreetingCli.java`) | Expected result | Exit code |
|---|---|---:|
| `--name Lan` | Prints one greeting | 0 |
| `--name "Nguyễn An" --times 2` | Prints two greetings | 0 |
| `--uppercase --name Lan` | Prints uppercase greeting | 0 |
| `--help` | Prints usage guide | 0 |
| No arguments passed | Reports missing `--name` | 2 |
| `--times 2` | Reports missing `--name` | 2 |
| `--name Lan --times abc` | Reports invalid integer value | 2 |
| `--name Lan --times 0` | Reports out of range | 2 |
| `--name Lan --times 999999999999` | Reports invalid or too-large integer | 2 |
| `--name ""` | Reports empty name | 2 |
| `--name Lan --name Mai` | Reports duplicate option | 2 |
| `--name Lan --unknown` | Reports unsupported option | 2 |
| `--name` | Reports missing value | 2 |

In **Bash/Zsh**, after a failing command you can inspect the exit code:

```bash
java GreetingCli.java --name Lan --times 0
echo $?
```

In **PowerShell**:

```powershell
java GreetingCli.java --name Lan --times 0
$LASTEXITCODE
```

An automation-friendly CLI should write error diagnostics to `stderr` and normal output data to `stdout`. Operators can use the exit code to halt a pipeline instead of grepping for the string "Lỗi" in logs.

## 8. Separating the Parser from main for Testing

When `main` calls `System.exit` directly on every branch, unit tests can terminate the entire test-runner JVM. The approach in section 6 uses `System.exit` only at the launch boundary; `run(...)` returns `int` and accepts two `PrintStream` instances, making output easy to assert.

JUnit 5 example, placing `GreetingCliTest.java` in the same package as `GreetingCli`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class GreetingCliTest {

    @Test
    void printsTwoGreetings() {
        var stdout = new ByteArrayOutputStream();
        var stderr = new ByteArrayOutputStream();

        int exitCode = GreetingCli.run(
            new String[]{"--name", "Lan", "--times", "2"},
            new PrintStream(stdout, true, StandardCharsets.UTF_8),
            new PrintStream(stderr, true, StandardCharsets.UTF_8)
        );

        assertEquals(0, exitCode);
        assertEquals(
            2,
            stdout.toString(StandardCharsets.UTF_8).lines().count()
        );
        assertEquals("", stderr.toString(StandardCharsets.UTF_8));
    }

    @Test
    void rejectsInvalidInteger() {
        var stdout = new ByteArrayOutputStream();
        var stderr = new ByteArrayOutputStream();

        int exitCode = GreetingCli.run(
            new String[]{"--name", "Lan", "--times", "abc"},
            new PrintStream(stdout, true, StandardCharsets.UTF_8),
            new PrintStream(stderr, true, StandardCharsets.UTF_8)
        );

        assertEquals(2, exitCode);
        assertTrue(
            stderr.toString(StandardCharsets.UTF_8)
                .contains("--times phải là số nguyên")
        );
    }

    @Test
    void rejectsUnknownOption() {
        var stdout = new ByteArrayOutputStream();
        var stderr = new ByteArrayOutputStream();

        int exitCode = GreetingCli.run(
            new String[]{"--name", "Lan", "--unknown"},
            new PrintStream(stdout, true, StandardCharsets.UTF_8),
            new PrintStream(stderr, true, StandardCharsets.UTF_8)
        );

        assertEquals(2, exitCode);
        assertTrue(
            stderr.toString(StandardCharsets.UTF_8)
                .contains("Không hỗ trợ: --unknown")
        );
    }
}
```

These tests require JUnit 5 on the test classpath and do not depend on a container environment or real shell. For a Java 25 project, choose compatible JUnit/Maven Surefire or Gradle Test versions. This is an **example for learners to run**, not a build result executed in this article.

### 8.1. Unit Tests and CLI Integration Tests Complement Each Other

| Test type | Catches well | Does not fully catch |
|---|---|---|
| Unit testing `run(...)` | Parser, validation, output, exit code logic | Wrong launcher commands, JAR packaging, shell quoting |
| Running `java GreetingCli.java ...` | Source-file mode, real arguments, and exit codes | Full packaged and deployed behavior |
| Running `java -jar ...` | Manifest entry point and forwarding arguments after `-jar` | Untested parser branches |
| CI across different OSes | Shell/script differences, terminal encoding, Java distributions | Business quality not covered by test cases |

When an application must guarantee behavior on both Windows and Linux, include at least one real CLI smoke test for each target platform.

## 9. Common Mistakes When Using String[] args

### 9.1. Reading `args[0]` When the Array Is Empty

```java
// Wrong when run with no arguments:
System.out.println(args[0]);
```

Fix by checking `args.length` or using a parser with a clearly defined contract.

### 9.2. Confusing a String with a Number

```java
// Cannot use a string directly as an integer:
String raw = args[0];

// Correct: validate and convert at a clear boundary:
int number = Integer.parseInt(raw);
```

Handle `NumberFormatException` and constrain the domain range according to business rules, such as `1..5` in the example.

### 9.3. Confusing JVM Options with Application Options

```bash
# -Xmx is a JVM option:
java -Xmx256m GreetingCli.java --name Lan

# -Xmx after the filename is received and rejected by GreetingCli's parser:
java GreetingCli.java --name Lan -Xmx256m
```

Similarly, `-Dapp.mode=test` placed **before** the class/file name is a JVM system property; placed **after** the class/file name, it is a string inside `args`. To read a system property, use `System.getProperty("app.mode")`; do not conflate it with CLI options.

### 9.4. Assuming Java Automatically Understands `--key=value`

```text
--times 3    -> two elements ["--times", "3"]
--times=3    -> one element ["--times=3"]
```

The sample parser supports only the **two-element** form. To add `--times=3`, you must parse the string yourself or choose a CLI library with an actively maintained contract and version.

### 9.5. Mixing Multiple Configuration Sources

In large systems, the same option may come from the CLI, environment variables, configuration files, and a secret manager. Without a clear **precedence order**, operators will not know which value takes effect. Define a rule such as `CLI > environment variables > config file > default` (if the product chooses that rule) and avoid ad-hoc reads scattered across layers.

### 9.6. Using a Parameterless main While Expecting args

```java
void main() {
    System.out.println("Không truy cập trực tiếp args trong phương thức này");
}
```

`main()` can be launched in Java 25, but **no `args` variable is passed to the method**. For CLIs that need to read arguments, declare `main(String[] args)` from the start.

## 10. Designing a Safe and Operable CLI

Command-line arguments are **untrusted input**. Even if an application runs only in internal CI, someone may pass the wrong type, a sensitive path, or an extremely long string.

- **Guard ranges:** validate types, lengths, counts, valid values, and relationships between options before executing business logic.
- **Do not print secrets:** passwords, access tokens, private keys, and sensitive personal data should not be passed via CLI when a suitable secret manager/credential provider is available; process arguments can appear in process listings, shell history, CI logs, or monitoring tools.
- **Do not concatenate shell commands with raw strings:** use a process creation API taking an argument list (`ProcessBuilder`) if spawning a process is truly necessary; still validate permissions and inputs.
- **File paths:** when adding an `--input` option, use `Path.of(...)` and verify the path, permissions, allowed directories, and file type before reading/writing; shell quoting only solves token splitting, not path safety.
- **Actionable errors:** send clear messages to `stderr`, point to `--help`, and return a non-zero exit code; avoid printing stack traces for user syntax errors.
- **Do not log all args in production:** this can inadvertently record secrets or sensitive information. If telemetry is needed, log only the command name, error category, or allowlisted fields.
- **Do not confuse exit codes with business outcomes:** a technically successful command execution might record a business outcome of "data not found"; status/output conventions should be documented.

In the example, `String.isBlank()` rejects whitespace-only strings, `Integer.parseInt` parses integers, `PrintStream err` separates error output, and `System.exit(2)` is invoked only at the CLI boundary.

## 11. Applying in Java 25 and Automation Environments

### 11.1. Repeated Execution Scenarios in CI

A stable CLI is a contract between Java code and scripts:

```bash
java GreetingCli.java --name "CI Runner" --times 2
```

If the CLI returns exit code `2`, the pipeline should stop or report an error according to the build policy. Do not write scripts that ignore all exit codes simply because the program printed output.

When upgrading the JDK to 25, verify `java --version` in the **actual environment running the script**. If the application uses compact source files or instance `main` from Java 25, older runtimes will not necessarily be able to launch it. Maven/Gradle toolchain settings and container images must also match the target.

### 11.2. When to Use a Parser Library?

With only a few options, the sample parser is enough to learn `String[]`. When there are multiple subcommands, auto-generated help, repeatable options, config files, or complex validation, consider a maintained CLI library (such as `picocli`) with a project-vetted locked version. A library reduces boilerplate parser code but **does not change** the underlying mechanism: the Java launcher still delivers raw tokens through `String[] args`.

### 11.3. Relation to Other Java 25 Capabilities

`main(String[] args)` can act as the configuration boundary for a tool evaluating **AOT cache**, collecting **JFR**, testing **ScopedValue**, or invoking key derivation APIs; however, each task needs its own validation policies. Do not use command-line arguments to pass **secret keys** or sensitive data merely because writing `--secret <value>` is convenient.

Java 25 compact source files make writing small tools or terminal experiments faster, while large modular applications can keep `public static void main(String[] args)` and familiar package structures. Both are current Java.

## 12. Hands-On Exercises

### Exercise A — Exploring the args Array

Create `ArgsDemo.java` as a compact source file and run these five commands:

```bash
java ArgsDemo.java
java ArgsDemo.java one
java ArgsDemo.java one two
java ArgsDemo.java "one two"
java ArgsDemo.java --times=3
```

Record `args.length` and each element, explaining why `"one two"` becomes one element and `--times=3` remains an unparsed string.

### Exercise B — Testing main Selection

Write a class with `static void main()` and `void main(String[] args)` as in section 2. Run without args and with args, verifying that Java 25 always selects the `String[]` version when it exists. Change `main(String[])` to `private` and note the launch behavior after recompiling; use JLS 12.1.4 to explain.

### Exercise C — Extending the Parser

Add `--language vi|en` to `GreetingCli`:

1. `vi` is the default.
2. `en` prints `Hello, <name>!`.
3. Values outside `vi`/`en` return exit code `2`.
4. Duplicate options must report an error.
5. Write unit tests for valid and invalid values.

Do not use `String.contains(...)` to accept approximate values; validate against the exact allowed set per the contract.

### Exercise D — Adding a File Path Input

Create `--input <file>`, convert the string to a `Path`, and verify existence, read permission, and file type. Test with a path containing spaces; explain why quoting the path in the shell is necessary. Do not print the entire file content or sensitive paths in logs.

### Exercise E — Guarding the CLI Contract

Write tests for missing options, duplicates, negative numbers, very large numbers, empty strings, unknown options, and `--help`. For each test, verify **stdout**, **stderr**, and **exit code** rather than only checking that no exception is thrown.

## 13. Acceptance Matrix

| ID | Check | Expectation |
|---|---|---|
| MAIN-01 | Run compact source file `void main(String[] args)` on JDK 25 | Runs without `--enable-preview` |
| MAIN-02 | Run with no CLI args | `args.length == 0` |
| MAIN-03 | Run with a quoted value | Preserves string with spaces as a single element |
| MAIN-04 | Both `main(String[])` and `main()` present | Java 25 selects the `String[]` version |
| MAIN-05 | `java -Xmx256m File.java value` | `-Xmx256m` is a JVM option; `args` only contains `value` |
| MAIN-06 | `--name Lan --times 2` | Two greetings; exit code `0` |
| MAIN-07 | `--name Lan --times abc` | Error message on stderr; exit code `2` |
| MAIN-08 | `--name` without a value | No out-of-bounds array access; exit code `2` |
| MAIN-09 | Duplicate or unrecognized option passed | Clear error reported, no silent overwrite |
| MAIN-10 | `--help` alone | Prints usage guide, exit code `0` |
| MAIN-11 | Unit tests call `run(...)` | No need to call `System.exit` in tests |
| MAIN-12 | Run `java -jar` from JAR with proper manifest | Receives arguments just like source/class execution |
| MAIN-13 | Run via CI on a Java 25 environment | Exit code propagated properly to pipeline |
| MAIN-14 | Verify no IDs/secrets in logs | Raw args not printed and sensitive values not attached to telemetry |

**Deliverables:** `ArgsDemo.java`, `GreetingCli.java`, test commands, `GreetingCliTest` results, an exit code table, and a short description of the CLI contract. Specify which **JDK 25** build and shell you tested on, as argument quoting syntax can vary by environment.

### Self-Check Questions

1. Why is `main(String[] args)` still important even though Java 25 allows parameterless `main()`?
2. When running `java Program.java a "b c"`, how many elements does `args` have?
3. Why does `--times=3` not automatically become two elements?
4. Which method does Java 25 prioritize when a class has both `main(String[])` and `main()`?
5. Why check `args.length` before reading `args[0]`?
6. What exception can `Integer.parseInt` throw, and why is range checking still needed after parsing?
7. Why does separating `run(String[], PrintStream, PrintStream)` from `main` help testing?
8. What is the difference between `java -Dapp.mode=test Program` and `java Program -Dapp.mode=test`?
9. What are the benefits of `stderr` and exit codes in scripts/CI?
10. When should you use a CLI library supporting subcommands instead of writing a manual parser?
11. Why should passwords or tokens not be accepted via the command line when safer alternatives exist?
12. Given that Java 25 has both compact source files and ordinary classes, which would you pick for a small tool and why?

## 14. Official References

The documents below describe **standardized Java 25 behavior**, used to verify syntax and how the launcher passes `args`:

- [Java Language Specification, Java SE 25 — §12.1.4 Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4)
- [Oracle Java SE 25 Language Guide — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html)
- [Oracle JDK 25 — java Command: class, JAR, module, and source-file modes](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)

**Key takeaway:** `String[] args` is the simple and stable bridge between the shell and a Java program. Java 25 makes writing `main` more concise, but **parsing, validation, error messages, exit codes, and data safety** remain the application's responsibility. When this boundary is well designed, a small Java program can become a testable and reliable CLI tool in modern development.

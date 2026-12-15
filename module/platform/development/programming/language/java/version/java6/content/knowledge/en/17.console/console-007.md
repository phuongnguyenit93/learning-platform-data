# Distinguishing Terminal Applications from I/O-Redirected Processes in Java

## 1. Why Must Two Execution Environments Be Distinguished?

A Java command-line application may be launched from an **interactive terminal** (a user types commands, reads messages, and answers prompts), or run via a **pipeline**, **file redirection**, IDE, CI/CD, scheduler, service, or under another process's control.

For example, the same program:

```bash
java IoModes --interactive
java IoModes --batch < input.txt > output.txt 2> errors.txt
cat input.txt | java IoModes --batch | sort
```

In the first scenario, the application may need **prompts, line editing, and non-echoing password input**. In the latter two scenarios, it must treat **stdin as data**, **stdout as machine-readable output**, and **stderr as diagnostics**; printing prompts to stdout or waiting for keyboard input after a pipeline ends can hang the tool or corrupt data.

**Lesson objectives:**

- Distinguish *terminal*, *Java Console*, *standard streams*, and *OS-level redirection*.
- Understand the exact roles of `System.in`, `System.out`, `System.err`, and `System.console()`.
- Know why **`System.console() != null` is not a reliable terminal check across all JDKs**.
- Use `Console.isTerminal()` (**available since Java 22**) when deciding interactivity on supported JDKs.
- Design CLIs with explicit **`--interactive`** and **`--batch`** modes instead of risky guesswork.
- Read data from pipes/files, separate data from diagnostics, and handle EOF and encodings.
- Use `ProcessBuilder` to run child processes and redirect input/output/error without relying on a shell.
- Test runnable examples on a modern JDK and understand differences across JDK releases.

**Current scope:** The APIs in this lesson belong to actively maintained Java SE. The main program uses **Java 22+** to call `Console.isTerminal()`, compiled with `javac --release 22` and run on OpenJDK 24. Section 13 explains how to implement for Java 17–21 when this newer method is unavailable.

## 2. Three Standard Streams Do Not Make a Terminal

When the JVM starts, the host environment supplies three standard I/O streams:

| Java API | Data Direction | Typical Role | Actual Endpoints Possible |
| --- | --- | --- | --- |
| `System.in` (`InputStream`) | Into process | Input data | Keyboard, file, pipe, parent process stream |
| `System.out` (`PrintStream`) | Out of process | Primary data/results | Terminal, file, pipe, log collector |
| `System.err` (`PrintStream`) | Out of process | Errors, warnings, progress, diagnostics | Terminal, separate file, separate pipe, log collector |

`System.in`, `System.out`, and `System.err` **do not by themselves prove a human is at a terminal**. All three remain Java objects even when the OS has redirected where bytes come from or go.

Stream illustration:

```text
              Interactive terminal
              ┌────────────────┐
user typing ──►│   stdin (fd 0) │
              │                │
display     ◄──│  stdout (fd 1) │
display     ◄──│  stderr (fd 2) │
              └────────────────┘

              Redirected / automated process
              ┌────────────────┐
input.txt  ───►│    System.in   │
output.txt ◄───│    System.out  │
errors.txt ◄───│    System.err  │
              └────────────────┘

              Pipeline
producer stdout ──pipe──► consumer System.in
consumer System.out ──pipe──► next command
consumer System.err ────────► separate diagnostic destination
```

A **terminal** is an interactive I/O device/interface (which may be a terminal emulator or pseudo-terminal). **Java's Console** is a `java.io.Console` object attached to the JVM when the runtime environment provides one. **Standard streams** are the byte I/O channels provided by the JVM. A **shell** is a command interpreter that can wire or redirect those channels before launching Java.

A process **launched from a terminal window** may still have **neither stdin nor stdout connected to the terminal** if the user applies `<`, `>`, or `|`. Thus "started from a terminal" does not mean "running interactively".

### Redirection Examples

In a POSIX shell:

```bash
# Input from file; stdout to file; stderr to a different file.
java IoModes --batch < input.txt > output.txt 2> errors.txt

# stdout of program A becomes stdin of program B.
java IoModes --batch < input.txt | grep '^DATA:'

# Merge stderr into stdout; loses protocol separation.
java IoModes --batch < input.txt > all.log 2>&1
```

`>` typically creates/overwrites an output file; `>>` typically appends. `2>` redirects **file descriptor 2** (stderr) to a file. `2>&1` merges stderr into stdout's current destination at the point the shell processes the redirection; the order of redirects can change the outcome.

These examples use POSIX shell syntax; PowerShell has important differences in pipelines and encoding, explained in section 10.

## 3. What Does `System.console()` Return?

`System.console()` returns **the JVM's `Console` if present**, or `null` otherwise:

```java
Console console = System.console();
if (console == null) {
    System.err.println("No console available.");
}
```

`Console` provides:

- `readLine(...)`: reads one line, optionally displaying a prompt.
- `readPassword(...)`: reads a password/passphrase with echo disabled when supported by the console.
- `printf(...)`, `format(...)`, `writer()`: writes text to the console.
- `reader()`: reads characters from the console.
- `charset()`: charset used for **writing** on the console (since Java 17).
- `isTerminal()`: reports whether the console instance is a terminal (**since Java 22**).

**Note:** `Console` is not another flavor of `System.out`. Documentation describes it as the console device attached to the JVM, with its own semantics. Do not call `System.setOut(...)` or inspect `System.out`'s runtime class to reliably infer terminal status.

### JDK Version Differences — A Critical Point

`Console` implementation details have changed across JDK releases. Distinguish **the API contract you rely on** from habits tied to one specific JDK.

| Version / Contract | `System.console()` Under Redirection | Recommended Check |
| --- | --- | --- |
| Java 17–21 (API lacks `isTerminal`) | Usually `null` when standard input/output are redirected; depends on platform/JVM | No `Console.isTerminal()`; prefer explicit CLI/options mode selection and check console only for capability availability |
| Java 22–25, with bundled JLine console provider | **May be non-`null`** even when stdin/stdout are redirected or attached to a virtual terminal | Check `console != null && console.isTerminal()`, not merely `console != null` |
| Current Oracle Java SE 26 API | Javadoc states that when stdin/stdout are redirected or the JVM runs in the background, **no console exists**; `isTerminal()` is always `true` if an instance exists | Keep using `console != null && console.isTerminal()` to express intent and stay API-compatible |

Direct sources:

- [Oracle Java SE 26 — Console](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Console.html): current contract on console availability, `readLine`, `readPassword`, `isTerminal`.
- [Oracle Java SE 22 — Console](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/io/Console.html): `isTerminal` introduced in Java 22 and how it checks for a terminal.
- [OpenJDK / Inside Java — JLine is now the Default Console Provider](https://inside.java/2023/07/31/quality-heads-up/): explains `System.console()` behavior when redirected and the purpose of `isTerminal()` in JDK 22.
- [Oracle Java SE 26 — System.console()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html): returns console or `null`.

**Practical consequence:** The statement:

```java
boolean interactive = System.console() != null;
```

**is not reliable across many JDKs** for enabling ANSI escape codes, printing prompts, or concluding "a user is sitting at the keyboard". On Java 22+, write more explicitly:

```java
Console console = System.console();
boolean interactive =
        console != null && console.isTerminal();
```

This remains a **current environment signal**, not a replacement for explicit `--interactive`/`--batch` application policies and EOF/timeout handling. Nor does terminal capability imply every feature—colors, Unicode, screen width, passwords, or cursor movement—is supported.

### Verified Example on OpenJDK 24

When run in an environment without an interactive terminal, checking with Java 24 yields:

```text
consolePresent=true
terminal=false
```

This is an **observation from an OpenJDK 24 test environment**, not mandatory stdout across Windows/Linux, IDEs, or JDK 26. It illustrates precisely why checking only `console != null` can lead to the wrong decision.

## 4. Choose Operating Mode by CLI Contract, Not Guesswork

Design two modes with clear purposes:

| Mode | Input | Output | When to Choose |
| --- | --- | --- | --- |
| `--interactive` | `Console.readLine` / `readPassword` when a real terminal exists | Prompts/human-friendly presentation | User is actively working at a terminal |
| `--batch` | `System.in` or configured file/stream | Machine-readable data on stdout; diagnostics on stderr | Pipes, file redirection, CI/CD, schedulers, automation |
| `--probe` | No input needed | Prints environment info only | Debugging Console/terminal availability; not an absolute permissions check |

**Recommended implementation rules:**

1. **Respect the explicitly passed mode.** With `--batch`, never print prompts or wait for interactive input.
2. With `--interactive`, check capability requirements and **fail fast** if no terminal exists; guide the user to switch to `--batch`.
3. If auto-selecting modes, only do so when the app has an explicit policy for stdin/stdout, `null`/`false` cases, and interactivity expectations. For critical systems, requiring an explicit mode is safer.
4. Never use `System.console() == null` to conclude **input was redirected in a specific way**. It only indicates no suitable console is present, which could stem from an IDE, background task, or JVM policy.
5. **Never use Console presence to decide whether to consume all of `System.in`**. Batch input is a stream that may or may not have data, pipes may stay open long, and EOF may arrive late.

### Interactive Mode Should Check Both Console and Terminal

In Java 22+:

```java
Console console = System.console();
if (console == null || !console.isTerminal()) {
    System.err.println(
            "Interactive terminal required; use --batch.");
    System.exit(2);
}
String name = console.readLine("Name: ");
if (name == null) {
    // EOF: handle rather than dereferencing null.
}
```

This snippet is **not standalone**; section 7 has the complete program. `Console.readLine` can return `null` at EOF. A missing terminal should never be handled by silently reading `System.in` inside a pipeline, which could consume data intended for another program.

## 5. Reading Redirected Data with `System.in`

A batch application typically consumes input via `System.in` and a suitable `Reader`:

```java
String encoding = System.getProperty("stdin.encoding");
Charset charset = encoding == null
        ? StandardCharsets.UTF_8
        : Charset.forName(encoding);

BufferedReader input = new BufferedReader(
        new InputStreamReader(System.in, charset));

for (String line; (line = input.readLine()) != null;) {
    // Process each input line.
}
```

This code is **not a standalone app**; it requires importing `BufferedReader`, `InputStreamReader`, `Charset`, and `StandardCharsets`. `System.in` is a **byte stream**, so you must know how to decode bytes into text. `stdin.encoding` is a useful system property on modern JDKs; for file formats with fixed contracts, **standardizing UTF-8 on both sides** is usually clearer than depending on terminal/shell encodings.

**Distinguish three states:**

- `readLine()` returns **empty `""`**: there is an empty line in the input.
- `readLine()` returns whitespace-only string: there is a line, though it may count as blank under business rules; `String.isBlank()` (Java 11+) checks this.
- `readLine()` returns **`null`**: **EOF** — the input stream has ended. If a pipe writer remains open without a complete line, the read may **block** rather than returning `null`.

Never write:

```java
while (true) {
    String line = reader.readLine();
    // Forgetting null handling => may loop wrongly or throw errors.
}
```

Replace with the EOF stop condition shown in the correct example above.

### Note on Closing `System.in`

`System.in` is a standard resource typically provided by the JVM/host. A short CLI can let it close when the process exits; when writing a library or a system sharing `System.in`, **closing a `BufferedReader` wrapper also closes `System.in`**, which can break other components. Never use multiple concurrent Readers/Scanners on the same `System.in`: buffering can cause components to steal data from one another.

For input files **opened by your application**, use `try-with-resources` to close them. For global standard streams, determine ownership before deciding to close.

## 6. Stdout for Data; Stderr for Diagnostics

Automation-friendly CLIs should follow a clear convention:

- `System.out`: primary data/output. For example, lines prefixed with `DATA:` that downstream commands can parse.
- `System.err`: progress info, warnings, processed line counts, error messages, and usage help.
- **Exit code:** 0 for success; non-zero for errors or unfulfillable requests. Numbers like 2, 3, and 64 in the examples are **program conventions**, not Java-mandated codes.
- **Prompts:** emitted only in interactive mode. Never print prompts to stdout in batch mode, as scripts will treat prompts as data records.

Example output when processing two records:

```text
stdout:
DATA:ALPHA
DATA:BETA

stderr:
processed=2,blank=1
```

If stdout is redirected to a file, stderr often still shows in the terminal, though it can also be redirected or collected separately by the host. Never assume `System.err` is always immediately visible to a human.

### When Streams Are Merged

If run as:

```bash
java IoModes --batch < input.txt > all.log 2>&1
```

then **stdout and stderr go to the same destination**. That is the caller's or parent process's decision, not a change in Java code. The application still keeps the two streams logically separate, though a parser reading `all.log` must account for their interleaving.

A `PrintStream` like `System.out` records I/O errors differently from ordinary `Writer`s: write failures do not throw checked exceptions via `println`; if a tool must respond accurately to a broken pipe or full disk, design a policy around `checkError()`, flushing, and logging/exit codes instead of assuming printing always succeeds.

## 7. Complete Java 22+ Program: `IoModes.java`

This file has three modes:

- `--probe`: reports the presence of Java Console and the result of `Console.isTerminal()`.
- `--batch`: reads stdin until EOF, skips blank lines, prints uppercase records to stdout, and prints a summary to stderr.
- `--interactive`: prompts only if a real terminal exists; rejects non-interactive CI/pipes.

### 7.1. Source `IoModes.java`

```java
import java.io.BufferedReader;
import java.io.Console;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class IoModes {
    private static Charset inputCharset() {
        String name = System.getProperty("stdin.encoding");
        return name == null ? StandardCharsets.UTF_8
                : Charset.forName(name);
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println(
                    "usage: IoModes --probe|--batch|--interactive");
            System.exit(64);
        }

        switch (args[0]) {
            case "--probe" -> {
                Console console = System.console();
                System.out.println(
                        "consolePresent=" + (console != null));
                System.out.println(
                        "terminal=" + (console != null
                                && console.isTerminal()));
            }
            case "--batch" -> {
                BufferedReader input = new BufferedReader(
                        new InputStreamReader(
                                System.in, inputCharset()));
                int processed = 0;
                int blank = 0;

                for (String line;
                        (line = input.readLine()) != null;) {
                    if (line.isBlank()) {
                        blank++;
                        continue;
                    }
                    System.out.println("DATA:"
                            + line.strip().toUpperCase(Locale.ROOT));
                    processed++;
                }

                System.err.println(
                        "processed=" + processed + ",blank=" + blank);
            }
            case "--interactive" -> {
                Console console = System.console();
                if (console == null || !console.isTerminal()) {
                    System.err.println(
                            "Interactive terminal required; use --batch.");
                    System.exit(2);
                    return;
                }

                String name = console.readLine("Name: ");
                if (name == null) {
                    System.err.println("No input.");
                    System.exit(3);
                    return;
                }
                console.printf("Hello, %s%n", name);
            }
            default -> {
                System.err.println(
                        "usage: IoModes --probe|--batch|--interactive");
                System.exit(64);
            }
        }
    }
}
```

**Version compatibility:** `Console.isTerminal()` was added in **Java 22**, so compile with:

```bash
javac --release 22 IoModes.java
```

**JDK 22 or newer** is required to compile and run this exact program. Java 17 lacks that method; the Java 17–21 solution is presented in section 13—do not run this section's commands on JDK 17 expecting them to succeed.

### 7.2. Testing in a Terminal

```bash
java IoModes --probe
java IoModes --interactive
```

`--probe` output **depends on the environment**. In a real interactive terminal you may see:

```text
consolePresent=true
terminal=true
```

Without a console, you may see:

```text
consolePresent=false
terminal=false
```

However, **JDK 22–25 may return a non-null Console even without a terminal**, giving a third valid case:

```text
consolePresent=true
terminal=false
```

This exact result was observed in the OpenJDK 24 test environment. The examples above are **possibilities**, not fixed stdout across every machine.

`--interactive` should only be run in a terminal when a user is ready to enter data; it prints `Name:` and then prints `Hello, Alice` if you type `Alice`. Never use real human input to write golden tests with hardcoded stdout.

### 7.3. Running in Batch/Pipeline

Create `input.txt` (UTF-8) with contents:

```text
alpha

 beta 
```

Then on Linux/macOS:

```bash
java IoModes --batch < input.txt > output.txt 2> errors.txt
cat output.txt
cat errors.txt
```

Resulting `output.txt` contents:

```text
DATA:ALPHA
DATA:BETA
```

Resulting `errors.txt` contents:

```text
processed=2,blank=1
```

`line.strip()` trims leading/trailing whitespace; `toUpperCase(Locale.ROOT)` keeps output independent of the machine's default locale; `line.isBlank()` detects blank lines. No messages are printed to stdout other than data records in `--batch`.

If input is empty and stdin hits EOF immediately, the valid output is **no DATA lines on stdout**, and `processed=0,blank=0` on stderr. If stdin is an open pipe whose producer has not yet sent EOF, the consumer may wait for more data; that is not evidence of having a terminal.

## 8. Testing Exact Redirection with `ProcessBuilder`

Unlike running through a shell, `java.lang.ProcessBuilder` lets a parent Java process **directly configure** stdin/stdout/stderr of a child process. This is useful for stable CI tests, avoiding differences among Bash, PowerShell 5.1, and PowerShell 7 in encoding or pipeline text handling.

### 8.1. Redirections in ProcessBuilder

| Call | Effect |
| --- | --- |
| `redirectInput(file)` | Feeds file contents as the **child's stdin**. |
| `redirectOutput(file)` | Writes the **child's stdout** to a file. |
| `redirectError(file)` | Writes the **child's stderr** to a separate file. |
| `inheritIO()` | Has the child **inherit** the parent's current stdin/out/err. |
| `redirectErrorStream(true)` | Merges the child's stderr into the child's stdout. |
| `ProcessBuilder.Redirect.PIPE` | Connects child streams to the parent via pipes (default). |
| `ProcessBuilder.Redirect.INHERIT` | Uses the parent's existing standard stream channel. |

`inheritIO()` **does not create a terminal**. If the parent's I/O is a pipeline or file, the child inherits those exact channels rather than suddenly becoming an interactive terminal app.

When redirecting to a file, the corresponding streams on `Process` in the parent are **null streams** per the API contract (e.g., `Process.getInputStream()` reads `-1` when child stdout is redirected to a file). Do not redirect output to a file and also expect to read all child stdout via `Process.getInputStream()`. Read the file when using file redirection.

### 8.2. Second File: `RunRedirected.java`

Save next to `IoModes.java`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.Locale;
import java.util.stream.Stream;

public final class RunRedirected {
    private static String javaBinary() {
        String exe = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win")
                ? "java.exe" : "java";
        return Path.of(
                System.getProperty("java.home"), "bin", exe).toString();
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("io-redirect-test-");

        try {
            Path input = dir.resolve("input.txt");
            Path out = dir.resolve("stdout.txt");
            Path err = dir.resolve("stderr.txt");

            Files.writeString(
                    input, "alpha\n\n beta \n", StandardCharsets.UTF_8);

            Process child = new ProcessBuilder(
                    javaBinary(),
                    "-cp", System.getProperty("java.class.path"),
                    "IoModes", "--batch")
                    .redirectInput(input.toFile())
                    .redirectOutput(out.toFile())
                    .redirectError(err.toFile())
                    .start();

            int exit = child.waitFor();
            String stdout = Files.readString(
                    out, StandardCharsets.UTF_8);
            String stderr = Files.readString(
                    err, StandardCharsets.UTF_8);

            System.out.println("exit=" + exit);
            System.out.println("stdoutLines="
                    + stdout.lines()
                            .reduce((a, b) -> a + "|" + b)
                            .orElse(""));
            System.out.println(
                    "stderrLine=" + stderr.strip());
        } finally {
            try (Stream<Path> files = Files.walk(dir)) {
                for (Path p : files
                        .sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(p);
                }
            }
        }
    }
}
```

The program invokes `ProcessBuilder` with **an argument list**, without launching a shell, so OS-specific escaping of `<`, `>`, or `|` is unnecessary. It writes an input file in **UTF-8 without BOM**, configures redirection, waits for the child to exit, and reads the output files. Finally, it cleans up the temp files.

`RunRedirected.java` alone uses APIs that work on Java 17+, but because it launches the **Java 22+ `IoModes`**, JDK 22+ is required to run the full two-file demo.

### 8.3. Compiling and Testing

From the directory containing both files:

```bash
javac --release 22 IoModes.java RunRedirected.java
java RunRedirected
```

**Verified stdout:**

```text
exit=0
stdoutLines=DATA:ALPHA|DATA:BETA
stderrLine=processed=2,blank=1
```

The output above was verified on **OpenJDK 24**, compiled with `javac --release 22`. This is a **deterministic fixture output** because the input is ASCII, the file is written in Java UTF-8, ProcessBuilder redirects each stream directly, and the program prints in the designed format.

Capturing stdout and stderr into separate files lets the test assert cleanly that "data is not mixed with diagnostics". If changed to `redirectErrorStream(true)`, stderr/output reading rules change; do not keep the same expected stdout when streams are merged.

### 8.4. Why avoid shells for byte-exact tests?

POSIX `<`, `>`, and `|` generally operate on raw byte streams. In **Windows PowerShell 5.1**, command pipelines can convert output through string objects and intermediate encodings, producing a BOM or differing bytes from the original. Newer PowerShell versions improve some behaviors, yet cross-version scripts should not assume uniformity.

Therefore, to test **byte-exact** output in CI, prefer:

- Using `Files.writeString(..., StandardCharsets.UTF_8)` to create fixtures.
- Using `ProcessBuilder.redirectInput/redirectOutput/redirectError` to pass file bytes.
- Reading back with an explicit charset.
- Comparing contents/exit codes and verifying resource cleanup.

For ASCII demos, shell commands remain fine for learning, but never equate "looks the same as text" with "identical byte encoding".

## 9. When the Parent Uses PIPE Instead of File Redirection

`ProcessBuilder` defaults to `Redirect.PIPE` for subprocess stdin/stdout/stderr. In that mode:

- `child.getOutputStream()` on the parent **writes to the child's stdin**.
- `child.getInputStream()` on the parent **reads the child's stdout**.
- `child.getErrorStream()` on the parent **reads the child's stderr**.

The accessor names appear reversed from the child's perspective because they are named from the **parent process** viewpoint: OutputStream lets the parent send input to the child, while InputStreams let the parent receive output.

Illustrative example, **not a standalone program**:

```java
Process child = new ProcessBuilder(
        "java", "IoModes", "--batch").start();

// Parent writes data to the child's stdin.
try (var childInput = child.getOutputStream()) {
    childInput.write("alpha\n".getBytes(StandardCharsets.UTF_8));
}
// Closing childInput signals EOF to the child.
```

If you do not close `child.getOutputStream()`, a child reading until EOF may **wait forever**.

**Deadlock when output is not drained:** OS pipes have finite buffer capacity. If the child writes lots of data to stdout/stderr while the parent merely calls `child.waitFor()`, the buffer can fill up, blocking the child from writing more while the parent waits for the child to exit. To avoid this:

1. Drain stdout **and** stderr promptly, typically via separate consumer tasks; or
2. Redirect them explicitly to files with `ProcessBuilder`; or
3. Use `redirectErrorStream(true)` to merge streams if the output protocol permits, while still draining that merged stream.

Do not call `readAllBytes()` unboundedly on a child producing massive logs without memory limits. When timeouts are needed, use `Process.waitFor(timeout, TimeUnit)`, handle timeouts/termination per policy, and ensure streams are closed.

## 10. Shell Examples by Operating System

### Linux/macOS, Bash/Zsh

```bash
# Read from file, write data and diagnostics separately:
java IoModes --batch < input.txt > output.txt 2> errors.txt

# Data from another program:
printf 'alpha\n\n beta \n' | java IoModes --batch

# Pipe Java stdout to a downstream command:
java IoModes --batch < input.txt | grep 'DATA:'

# Run probe in terminal or over a pipe:
java IoModes --probe
java IoModes --probe | cat

# Intentionally merge both channels into one file:
java IoModes --batch < input.txt > all.log 2>&1
```

Do not assume the last two `--probe` commands always report the same `consolePresent`. Attaching stdin/stdout to a pipe and the Console provider version can alter the result.

### Windows PowerShell

```powershell
# Can run probe in PowerShell:
java IoModes --probe

# Run batch receiving text from pipeline:
Get-Content -Path .\input.txt | java IoModes --batch

# Redirect stdout and stderr with PowerShell syntax:
Get-Content -Path .\input.txt |
    java IoModes --batch 1> .\output.txt 2> .\errors.txt

# Send output to the next command:
Get-Content -Path .\input.txt | java IoModes --batch |
    Select-String '^DATA:'
```

**Warning:** PowerShell 5.1 and PowerShell 7 can handle encodings and stdout/stderr from native commands differently; in particular, a text pipeline from `Get-Content` is not guaranteed to preserve a file's **exact original bytes**. For binary-safe tests, use `ProcessBuilder` per section 8 or byte-level tools with explicit contracts.

In PowerShell 5.1, POSIX `< input.txt` is **not** equivalent to Bash input redirection. Do not copy `java ... < input.txt` verbatim into PowerShell assuming it works. `Get-Content | java` works for text data; `ProcessBuilder.redirectInput` works for strict automated tests.

## 11. Passwords and Sensitive Input

For passwords, an interactive terminal application should never use:

```java
System.out.print("Password: ");
String password = new Scanner(System.in).nextLine();
```

While this reads text, it usually **displays password characters on screen**, keeps them in a `String`, and risks logging or capture. Prefer `Console.readPassword(...)` when the console genuinely supports it:

```java
Console console = System.console();
if (console == null || !console.isTerminal()) {
    throw new IllegalStateException(
            "Interactive terminal required for password input");
}

char[] password = console.readPassword("Password: ");
if (password == null) {
    throw new IllegalStateException("End of input");
}

try {
    // Pass password to an appropriate authentication mechanism,
    // without logging or converting to String when avoidable.
} finally {
    java.util.Arrays.fill(password, '\0');
}
```

This is an **illustrative integration snippet**, requiring JDK 22+ for `isTerminal` and importing `Console`. The `char[]` array can be wiped manually after use; immutable `String` contents cannot be cleared the same way.

**Do not automatically fall back to `System.in` to read secrets from a pipe** unless the system defines an explicit secret protocol and the operator opts in; pipelines, stdout, and CI logs risk exposing secrets. Production systems normally use secret managers, appropriately restricted OS/environment facilities, dedicated file descriptors, or protected credential-injection mechanisms; never expose secrets in process arguments or logs.

`Console.readPassword` disables echo by contract, yet **does not secure the entire device or host**. Secret provenance, transport, memory lifetime, and logging policies remain essential.

## 12. Charset, Buffering, and Line Endings

### 12.1. Never assume the default charset always fits

`System.in` is bytes. `InputStreamReader` must decode using the charset the producer uses. Modern Java runtimes provide useful properties:

- `stdin.encoding`: encoding of standard input specified by the host/runtime.
- `stdout.encoding`: encoding used for standard output.
- `stderr.encoding`: encoding used for standard error.

`Console.charset()` (since Java 17) returns the charset used for **console write operations** under the current contract; do not assume stdin, stdout, stderr, and files/pipes all use the exact same charset.

In the program, `inputCharset()` reads `System.getProperty("stdin.encoding")`, falling back to UTF-8 if absent. That is a **demo** policy, not a rule that all redirected sources are UTF-8.

For file/pipe protocols controlled on both ends, **specify the charset explicitly in the contract**. For instance, `RunRedirected` writes UTF-8 files with `Files.writeString(..., UTF_8)` and uses ASCII-only data for code-page-independent tests.

### 12.2. Newlines and EOF

`BufferedReader.readLine()` recognizes `\n`, `\r`, or `\r\n` as line terminators; the returned text excludes line-ending characters. It returns `null` at EOF. Never infer EOF just from encountering a blank line.

`System.out.println` emits the platform's line separator—typically `\n` on Unix and `\r\n` on Windows. When testing text content, `String.lines()` extracts logical lines without assuming byte-identical line endings.

If a protocol requires exact byte formatting (such as UTF-8 JSON Lines with LF), consider `OutputStreamWriter` with `StandardCharsets.UTF_8` and explicit `'\n'` writes, plus controlled flushing/closing per ownership.

### 12.3. Prompts do not belong on stdout in batch mode

Printing `"Enter value: "` to stdout when stdout goes into a pipeline injects an unexpected line at the start of the data. Interactive mode should use `Console.readLine("Prompt: ")`; batch mode **has no prompts** and must rely on a clearly defined input format.

## 13. If You Must Support Java 17–21

`Console.isTerminal()` was added only in **Java 22**. To build apps running on JDK 17–21, you can still use:

```java
Console console = System.console();

if (console == null) {
    // No suitable interactive Console API available.
} else {
    // Console present; do not turn presence
    // into an absolute cross-version TTY check.
}
```

The **most verifiable** approach for cross-JDK CLIs is providing **explicit `--interactive` and `--batch`** modes. `--batch` always reads `System.in` and writes data to `System.out`, independent of `Console`; `--interactive` uses `Console` when present and requires the user to run in a suitable environment. If an app **strictly** needs reliable TTY detection on older JDKs, use a platform/runtime-contract solution or dedicated library instead of guessing across all environments from `console != null`.

Avoid complex reflection hacks to invoke a nonexistent method when the straightforward goal is reading stdin and writing stdout in batch mode. Once your minimum JDK moves to 22+, `isTerminal()` is the direct, clear option.

**Important:** the `IoModes.java` code in section 7 does not compile with `--release 17` because it calls `Console.isTerminal()`. `RunRedirected` can be used alone on Java 17+, but running the exact **two-file fixture** in this lesson requires JDK 22+.

## 14. Decision Table by Environment

| Environment | Typical Std Streams | Console/Terminal | CLI Decision to Make |
| --- | --- | --- | --- |
| Local interactive terminal | In/out/err normally attached to terminal | Usually has terminal if JVM/host supports it | Allow `--interactive` after check; `--batch` still works |
| Interactive SSH with pseudo-terminal | I/O over PTY | Can appear as a real terminal to APIs | Check terminal, while handling resize/encoding and disconnects |
| SSH without PTY | Stream/pipe | Usually not a terminal | Batch, no prompts |
| `java App < file` | stdin from file | Depends on JDK/host; do not assume console present | `--batch`, read until EOF |
| `java App > file` | stdout to file | Depends on JDK/host | Never print prompts into data output |
| `producer \| java App` | stdin from pipe | May have Console object without terminal in JDK 22–25 | `--batch`, read protocol |
| IDE Run console | Streams managed by IDE | Usually not an OS terminal despite console UI | Use explicit mode; do not rely on `console != null` |
| CI/CD, scheduler, service | Pipes/files/log collectors | Usually non-interactive | Default to batch or explicit config; never wait on prompts |
| Default ProcessBuilder | stdin/stdout/stderr use PIPE | No terminal created by builder alone | Parent must write input, drain output/err, close input stream |
| `ProcessBuilder.inheritIO()` | Inherits parent's streams | Only a terminal if parent actually has a terminal | Never assume interactive solely due to `inheritIO()` |
| `redirectErrorStream(true)` | Child stderr merged into child stdout | Does not change terminal nature | Parser must expect both streams merged |

These are **common behaviors**, not absolute guarantees across every shell, container, pseudo-terminal, JDK provider, or OS. When data integrity matters, design an explicit protocol and test in the target deployment environment.

## 15. Automated Testing and QA Checklist

### 15.1. Cases to Test

| Case | How to Run | Assertion |
| --- | --- | --- |
| Batch with 2 valid lines, 1 blank line | `RunRedirected` | Exit 0, stdout has two DATA lines, stderr summary matches |
| Empty input | Redirect empty file to `--batch` | No DATA lines, `processed=0,blank=0` |
| Input with whitespace | `" beta "` | `DATA:BETA` |
| Console probe in terminal | `--probe` | Returns two boolean flags; do not hardcode per machine |
| Console probe in CI/pipe | `--probe` | `terminal=false` in non-terminal environment; `consolePresent` varies by JDK |
| Interactive without TTY | `--interactive` | No prompt, stderr states terminal required, non-zero exit |
| EOF during prompt | Terminal present but input ended | Handles `readLine == null`, no NPE |
| Separate stdout and stderr redirection | `ProcessBuilder.redirectOutput/redirectError` | Data file contains no diagnostics |
| Merge stderr into stdout | `redirectErrorStream(true)` or shell | Intentionally merged output; test parser accordingly |
| Child hangs because stdin not closed | ProcessBuilder.PIPE | Parent closes `getOutputStream` promptly and uses timeout as needed |
| Non-UTF-8 charset | Input bytes with Unicode | Properly configured decoding; do not assume identical behavior across all shells |
| No console in IDE | Run via IDE/CI | App runs batch or fails fast without hanging on prompts |

### 15.2. Fixture Golden Output

With `IoModes.java` and `RunRedirected.java` compiled via `javac --release 22`:

```text
exit=0
stdoutLines=DATA:ALPHA|DATA:BETA
stderrLine=processed=2,blank=1
```

This is **the verified fixture output**, excluding `consolePresent` because its value depends on JDK and environment. Separating environment probes from data-processing tests keeps CI stable.

### 15.3. Checklist for Production CLIs

1. Declare `--interactive`/`--batch` modes and default policy explicitly.
2. In interactive mode, check Console/terminal APIs appropriate to the minimum supported JDK.
3. In batch mode, never prompt; read stdin per a defined schema and stop cleanly at EOF.
4. Write only primary output to stdout; diagnostics to stderr; set meaningful exit codes.
5. Document input/output charsets explicitly instead of guessing shell defaults in CI.
6. Never use `System.console() != null` as a universal TTY test across all JDKs.
7. Never mix `Console.reader()` and `System.in` arbitrarily to read the same input.
8. When spawning child processes via ProcessBuilder, track exactly which pipes to read/write/close to prevent deadlocks.
9. Test file redirection, pipelines, no-TTY, EOF, empty input, broken pipes, and large output.
10. For passwords, use `readPassword` and clear `char[]`; never log secrets or fall back unsafely.

## 16. Common Mistakes

**Mistake 1 — Equating `System.console() != null` with "a user is sitting at a terminal".**  
Not true across all JDK versions; specifically JDK 22–25 can provide a non-terminal Console. Use `isTerminal` on Java 22+ when available.

**Mistake 2 — Assuming `System.console() == null` means "stdin was redirected from a file".**  
Not necessarily. IDEs, CI, background schedulers, or console-less hosts can also produce that state.

**Mistake 3 — Calling `readLine` without checking Console for null.**  
Throws `NullPointerException` in environments without a console. Check capabilities first.

**Mistake 4 — Prompting in batch mode.**  
Can hang indefinitely, consume data lines as prompt answers, or corrupt stdout meant for parsers.

**Mistake 5 — Reading only child stdout and ignoring stderr.**  
The stderr pipe buffer can fill up and block the child. Drain concurrently or redirect to separate files.

**Mistake 6 — Parent failing to close `child.getOutputStream()` after sending input.**  
A child reading until EOF may hang forever. Close it to signal end of input.

**Mistake 7 — Using `ProcessBuilder.inheritIO()` and expecting the child to get a terminal.**  
`inheritIO` inherits **the exact channels the parent already has**, including files or pipes.

**Mistake 8 — Confusing `Process.getInputStream()` with child stdin.**  
Accessors are named from the parent's perspective: `getInputStream()` reads **child stdout**; `getOutputStream()` writes to **child stdin**.

**Mistake 9 — Treating an empty line as EOF.**  
`readLine() == null` is EOF. `""` is simply a blank line.

**Mistake 10 — Leaving charset unspecified in pipelines.**  
Text corrupts or BOMs appear across differing shells/encodings. Enforce charset contracts and byte-safe tests.

**Mistake 11 — Writing diagnostics to stdout.**  
Breaks NDJSON/CSV/line protocols. Use stderr for diagnostics whenever the protocol demands clean stdout.

**Mistake 12 — Reading passwords with `Scanner(System.in)` without managing echo.**  
Can expose secrets. Use `Console.readPassword` when a terminal exists, or a securely designed credential-injection channel.

**Mistake 13 — Forgetting to clear secret buffers.**  
For `char[]` from `readPassword`, call `Arrays.fill` in `finally` whenever feasible.

**Mistake 14 — Compiling `Console.isTerminal()` on Java 17.**  
That method was added in Java 22, so `javac --release 17` cannot compile calls to it. Raise the target or design explicit modes without depending on it.

**Mistake 15 — Assuming every `println` call succeeds.**  
`PrintStream` tracks an internal error state; if output is closed or full, consider `checkError` and error policies instead of assuming infallibility.

**Mistake 16 — Treating terminal detection as a security check.**  
TTY detection reports I/O environment metadata—not user authentication, authorization, or proof that output isn't being captured.

## 17. Self-Check Questions

**Question 1.** Does `System.out` always appear on screen?  
**No.** It can point to a terminal, file, pipe, or another collector configured by the host/parent/shell.

**Question 2.** If `System.console() == null`, can you conclude stdin comes from a file?  
**No.** You only know the JVM has no corresponding Console object; the cause could be an IDE, CI, scheduler, or redirection depending on the JDK version.

**Question 3.** On JDK 24, does `System.console() != null` guarantee a terminal?  
**No.** Since the change in JDK 22, the object can exist with `isTerminal() == false`.

**Question 4.** Which Java version introduced `Console.isTerminal()`?  
**Java 22.** Do not call it directly in classes targeting Java 17–21.

**Question 5.** Per Oracle Java SE 26 Javadoc, if Console exists, what does `isTerminal()` typically return?  
**`true`**; current documentation states Console is only supplied when stdin/stdout are unredirected and connected to an interactive terminal. Keeping the double check still expresses intent clearly.

**Question 6.** With `java App < input.txt > out.txt 2> err.txt`, where do the three streams go?  
`System.in` reads from `input.txt`, `System.out` writes to `out.txt`, and `System.err` writes to `err.txt`.

**Question 7.** Is `BufferedReader.readLine()` returning `""` an EOF?  
**No.** EOF is `null`.

**Question 8.** In `ProcessBuilder`, which method does the parent use to send data to the child?  
`Process.getOutputStream()` to write to **child stdin** when input redirection is PIPE.

**Question 9.** Should `readPassword` automatically fall back to stdin in CI?  
**No.** Without an interactive terminal, require a dedicated secret-provisioning policy rather than silently opening an echoing password path.

**Question 10.** Why should diagnostics go to stderr?  
To keep stdout a clean data protocol for files/pipelines, and let callers redirect or observe errors independently.

**Question 11.** Does `ProcessBuilder.inheritIO()` guarantee the child becomes a terminal application?  
**No.** It merely inherits the parent's I/O endpoints.

**Question 12.** In the fixture, what does the deterministic output `stdoutLines=DATA:ALPHA|DATA:BETA` rely on?  
A deterministic UTF-8 input file, stdin/stdout/stderr redirection via ProcessBuilder, prompt-free batch processing, and comparing logical lines without depending on a terminal.

## Official API Documentation and Version Information

- [Oracle Java SE 26 — `Console`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Console.html): `readLine`, `readPassword`, `charset`, `isTerminal`, and conditions for console presence/absence in the current contract.
- [Oracle Java SE 22 — `Console`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/io/Console.html): origin of `isTerminal()` and terminal-check semantics when a console provider may exist under redirection.
- [Oracle Java SE 26 — `System`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html): `in`, `out`, `err`, `console()`, and related system properties.
- [Oracle Java SE 26 — `ProcessBuilder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): `Redirect.PIPE`, `INHERIT`, `redirectInput`, `redirectOutput`, `redirectError`, `inheritIO`, `redirectErrorStream`.
- [Oracle Java SE 26 — `Process`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): streams from the parent's perspective and child-process handling rules.
- [Oracle Java SE 26 — `BufferedReader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedReader.html): `readLine()` and EOF.
- [Oracle Java SE 26 — `InputStreamReader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStreamReader.html): converting input bytes to characters using a charset.
- [Inside Java / OpenJDK — JLine as Default Console Provider (JDK 22)](https://inside.java/2023/07/31/quality-heads-up/): change to `System.console()` in redirected environments and motivation for adding `isTerminal()`.

**Takeaway:** For a Java program, **"launched from a terminal"**, **"has a Console object"**, **"has an interactive terminal"**, and **"where the three standard streams are connected"** are four distinct questions. Separating `--interactive` from `--batch`, using `Console.isTerminal()` on supported JDKs, reading stdin to EOF, and keeping stdout clean form the foundation for a CLI that works reliably both under a human keyboard and inside pipelines/CI.

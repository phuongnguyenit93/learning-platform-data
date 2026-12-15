# Testing EOF, Empty Input, and Interrupted Operations with Java Console

## 1. Why Are These Separate Cases?

A Java application running in a terminal often calls `java.io.Console.readLine(...)` to prompt and read a line; when no console exists, it may read `System.in` via `BufferedReader`. Although both handle line-oriented input, they must be tested against **independent states**:

1. The user enters valid data.
2. The user presses Enter without typing any characters.
3. The user types only spaces or tabs.
4. The input stream has reached **EOF (end of file / end of stream)**.
5. The final line has characters but **no trailing newline** before EOF.
6. A real I/O error occurs, or a read operation is interrupted in an I/O implementation that supports reporting it.
7. A read is **stuck/blocked** and a test or app wants to cancel on timeout.

Distinguish carefully: **`null` is not `""`; a blocked read is not EOF; `Thread.interrupt()` does not guarantee every console read call will cancel.**

This lesson uses APIs valid in **Java 17+**, prioritizing pure Java tests with controllable input alongside integration tests for real consoles/pipes. Never assume all Java launch environments provide a `Console`.

## 2. Return Contract of `readLine()`

With `Console`:

~~~java
Console console = System.console();
if (console == null) {
    throw new IllegalStateException("No interactive console available.");
}

String value = console.readLine("Enter a line: ");
if (value == null) {
    System.out.println("EOF");
} else if (value.isEmpty()) {
    System.out.println("Empty line");
} else if (value.isBlank()) {
    System.out.println("Whitespace only");
} else {
    System.out.println("Has data: " + value);
}
~~~

This is an **illustrative snippet** inside a method, requiring `import java.io.Console;`; it is not a standalone runnable file. `System.console()` may return `null` if the launch environment lacks a suitable console. `Console.readLine("...")` prints a prompt and reads one line, stripping trailing newline characters. `readLine()` with no arguments reads **without printing a prompt**.

With input from a file or pipeline:

~~~java
BufferedReader reader = new BufferedReader(
        new InputStreamReader(System.in, StandardCharsets.UTF_8));
String value = reader.readLine();
~~~

This is a **method-embedded snippet** requiring `java.io.BufferedReader`, `java.io.InputStreamReader`, `java.nio.charset.StandardCharsets`, and declaring/handling `IOException`. `BufferedReader.readLine()` reads up to `\n`, `\r`, `\r\n`, or EOF. That is the core mechanism for writing deterministic unit tests.

### Outcome Matrix

| Input Supplied to Read | Return Value | Meaning to Verify |
| --- | --- | --- |
| `"An\n"` | `"An"` | Normal data; excludes newline |
| `"\n"` | `""` | Empty line: has line terminator, no content |
| `"   \t\n"` | `"   \t"` | Non-empty line containing only whitespace; `isBlank() == true` |
| `""` (empty stream ending immediately) | `null` | EOF before reading any characters |
| `"Cuoi"` (no newline) | `"Cuoi"` first, `null` next | Valid final line followed by EOF |
| `"A\r\nB\r\n"` | `"A"`, `"B"`, then `null` | CRLF is stripped from strings |
| `"\n\n"` | `""`, `""`, then `null` | Two empty lines, **not** an immediate EOF |

Note that **`BufferedReader.readLine()` returns `null` when EOF is reached without reading any characters of a new line**. If some characters were already read before EOF without a newline, it returns that final line first; the next read returns `null`. For `Console.readLine()`, the general contract is also returning `null` at EOF, though typing an EOF signal directly on a terminal can depend on OS and console provider. Use files/pipes when reproducible testing is needed.

### Do Not Collapse States in One Condition

~~~java
String line = reader.readLine();

if (line == null) {
    // End of input source, no more lines.
} else if (line.isEmpty()) {
    // Line exists, zero characters of content.
} else if (line.isBlank()) {
    // Characters exist, all are Unicode whitespace.
} else {
    // Non-whitespace content present.
}
~~~

This is a **method-embedded snippet**. `String.isBlank()` exists since Java 11 and applies to Java 17+. Calling `line.strip()` and then checking emptiness is a **business normalization rule**, not raw input classification. A whitespace-only answer could be meaningful data in another app; tests must follow the product's input contract.

**Never use** `line == ""` to check string values, because `==` checks object identity, not content. Never call `line.length()`, `line.isEmpty()`, or `line.strip()` before handling `null`.

## 3. EOF Is Not an I/O Error

Both `Console.readLine()` and `BufferedReader.readLine()` use **`null`** to represent EOF by contract. This differs from `java.io.EOFException`: that exception appears in **some other data-reading APIs** when end-of-stream is unexpected, not as the default behavior of these two `readLine` methods.

When an application reads multiple lines until input ends:

~~~java
String line;
while ((line = reader.readLine()) != null) {
    processLine(line);
}
~~~

This is an illustrative snippet; `processLine(...)` is supplied by the app. This loop still **processes empty lines**; skipping blank lines requires an explicit check **inside the loop**. Never write `while (!(line = reader.readLine()).isBlank())` because at EOF, `line` is `null` and throws `NullPointerException`; moreover, it treats a blank line as a stop signal before actual EOF.

For interactive terminals, the `Console` Javadoc notes that after an EOF event (such as a keyboard-generated EOF signal), **subsequent reads may still succeed if the user later enters more characters on the console device**. In ordinary prompt-response applications, treat a `null` result as **ending the interaction**. Never loop prompting infinitely after EOF, especially when a pipeline has closed input.

### EOF Mid-Form

Suppose a program prompts for a name and then a city. If the first step receives data yet the second hits EOF, the right rule is normally "incomplete form", not converting `null` to `""` and saving empty fields.

~~~java
String name = console.readLine("Name: ");
if (name == null) {
    return;  // No name provided.
}
String city = console.readLine("City: ");
if (city == null) {
    return;  // Input stopped before all data was entered.
}
saveForm(name, city);
~~~

This is an **illustrative snippet inside a method** with a valid `console` and application-defined `saveForm(...)`. Real systems may distinguish `CANCELLED_BY_EOF` from `INVALID_EMPTY_LINE` for accurate messaging and auditing.

## 4. "Interrupted" Has at Least Three Meanings

| Situation | Technical Signal | Is It EOF? |
| --- | --- | --- |
| Reader encounters I/O error | `IOException` from `BufferedReader` / custom reader | No |
| Console encounters I/O error | `IOError` from `Console.readLine(...)` | No |
| An I/O implementation reports interruption | May be `InterruptedIOException`, `ClosedByInterruptException`, or custom mechanism | No |
| `interrupt()` called on thread | Interrupt flag and reaction **depend on the blocking operation** | Not automatically |
| `Future.get(...)` call interrupted | `InterruptedException` for the thread **waiting on the Future** | No; distinct from the reading thread |
| No data yet and source still open | `readLine()` may **block** | No; no result yet |
| Stream ended, no characters left | `readLine() == null` | Yes |

`Console.readLine(...)` declares that it may throw **`IOError`**, not checked `InterruptedException`. `BufferedReader.readLine()` declares **`IOException`**. `InterruptedIOException` is a subtype of `IOException` describing certain interrupted I/O transfers; its `bytesTransferred` field may report bytes moved, yet **never turns an exception into "a valid line was read"**.

**Very important:** `SocketTimeoutException` is a subtype of `InterruptedIOException`. Hence a `catch (InterruptedIOException ex)` block can also receive timeout errors from other input types; it **does not prove** anyone called `Thread.interrupt()`. If an application must distinguish timeouts from genuine interrupts, check the specific exception type and source contract.

### Why isn't `Thread.interrupt()` a universal "cancel readLine button"?

Java's `Thread.interrupt()` has defined handling for operations like `wait`/`sleep`/`join` and `InterruptibleChannel`. However, **there is no general contract** guaranteeing that interrupting a thread blocked in `Console.readLine()` or any arbitrary `Reader/InputStream` will make it exit immediately. Behavior depends on the backend, OS, channel, thread type, and JDK version.

Never write a test shaped like "start console-reading thread -> call `thread.interrupt()` -> wait up to 100 ms -> assert the thread always stops". In another environment, it can hang; CI test suites can stall.

- `Future.cancel(true)` **requests an interrupt** on the task's thread. It cannot guarantee console-reading code will unblock and release resources.
- `Thread.interrupted()` **clears the interrupt flag** of the current thread when reading it; in status-checking code, normally prefer `Thread.currentThread().isInterrupted()` to inspect without clearing.
- When catching **`InterruptedException`** at the orchestration level, you normally restore the flag with `Thread.currentThread().interrupt()` and exit/propagate appropriately. Do not restore it mechanically merely upon catching `InterruptedIOException`, since that exception can represent a timeout and does not share `InterruptedException`'s contract.

For programs requiring a **hard timeout** when input is controlled externally, running console/input interaction in a **separate process** managed by a supervisor that can terminate the process is safer than trying to interrupt a reading thread directly inside a server JVM.

## 5. Testing Strategy: Decouple Input Classification from Devices

You cannot assume unit tests have a physical console; `Console` is JVM-supplied, `System.console()` can be `null`, and tests under IDEs, CI, or redirected I/O behave differently from real typing. Moreover, JDK versions may ship different console providers, making `console != null` insufficient to infer an interactive terminal.

Separate business logic from reading:

~~~java
@FunctionalInterface
interface LineInput {
    String readLine() throws IOException;
}
~~~

This is an **illustrative interface** that can be nested inside a test class and requires importing `IOException`. At runtime, an implementation can call `Console.readLine("Prompt: ")` or `BufferedReader.readLine()`; in unit tests, an implementation can read a `StringReader` or intentionally throw exceptions.

Benefits:

1. **No real console needed** to test EOF, empty input, whitespace, or exceptions.
2. Each case has deterministic input and asserts one clear outcome.
3. Avoids mutating global `System.in`, which would interfere with parallel unit tests.
4. Supports testing multiple reads on **the same reader**: e.g., final line `"Cuoi"` without newline, followed by EOF on the next call.
5. Classifies I/O errors separately from EOF; never turns exceptions into `null` or empty strings.

These tests prove **business logic upon receiving results from an input source**, not that all real terminals react identically to Ctrl+C/Ctrl+D. That requires integration tests with a real terminal or PTY and explicit timeout policies.

## 6. Complete Java 17+ Program: Automated Testing Without a Terminal

Create **a single file `ConsoleBoundaryTest.java`**. The program has three modes:

- No arguments: runs **9 deterministic unit scenarios**, including EOF, empty input, trailing data without newline, and **simulated** exceptions.
- `--stdin`: reads one actual line from `System.in`, for testing with files/pipes independent of console providers.
- `--console`: if `System.console()` exists, calls `Console.readLine("...")`; otherwise reports unavailable. This mode requires a human or test runner with a suitable terminal/PTY.

~~~java
import java.io.BufferedReader;
import java.io.Console;
import java.io.IOError;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.InterruptedIOException;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;

public final class ConsoleBoundaryTest {
    private enum State { TEXT, EMPTY, WHITESPACE, EOF, INTERRUPTED_IO, IO_ERROR }
    private record Outcome(State state, String text) {}

    @FunctionalInterface
    private interface LineInput {
        String readLine() throws IOException;
    }

    private static Outcome classify(LineInput input) {
        try {
            String line = input.readLine();
            if (line == null) return new Outcome(State.EOF, null);
            if (line.isEmpty()) return new Outcome(State.EMPTY, line);
            if (line.isBlank()) return new Outcome(State.WHITESPACE, line);
            return new Outcome(State.TEXT, line);
        } catch (InterruptedIOException ex) {
            // This class can also represent a timeout; do not infer the cause.
            return new Outcome(State.INTERRUPTED_IO, null);
        } catch (IOException | IOError ex) {
            return new Outcome(State.IO_ERROR, null);
        }
    }

    private static String describe(Outcome result) {
        return result.state() == State.TEXT
                ? "TEXT(" + result.text() + ")"
                : result.state().name();
    }

    private static void test(String name, LineInput input) {
        System.out.println(name + " -> " + describe(classify(input)));
    }

    public static void main(String[] args) throws IOException {
        if (args.length > 0 && "--console".equals(args[0])) {
            Console console = System.console();
            if (console == null) {
                System.out.println("console -> UNAVAILABLE");
                return;
            }
            Outcome result = classify(
                    () -> console.readLine("Enter a line: "));
            System.out.println("console -> " + describe(result));
            return;
        }

        if (args.length > 0 && "--stdin".equals(args[0])) {
            BufferedReader reader = new BufferedReader(
                    new InputStreamReader(System.in, StandardCharsets.UTF_8));
            System.out.print("Enter a line: ");
            System.out.flush();
            Outcome result = classify(reader::readLine);
            System.out.println();
            System.out.println("stdin -> " + describe(result));
            return;
        }

        test("text", new BufferedReader(new StringReader("An\n"))::readLine);
        test("empty", new BufferedReader(new StringReader("\n"))::readLine);
        test("spaces", new BufferedReader(new StringReader("  \t\n"))::readLine);
        test("eof", new BufferedReader(new StringReader(""))::readLine);

        BufferedReader last = new BufferedReader(new StringReader("Cuoi"));
        test("last-no-newline", last::readLine);
        test("eof-after-last", last::readLine);

        test("simulated-interrupted-io", () -> {
            throw new InterruptedIOException("synthetic test");
        });
        test("simulated-io-error", () -> {
            throw new IOException("synthetic test");
        });
        test("simulated-console-ioerror", () -> {
            throw new IOError(new IOException("synthetic test"));
        });
    }
}
~~~

### 6.1. Compiling and Running

Using JDK 17 or newer, in the directory containing `ConsoleBoundaryTest.java`:

~~~bash
javac -encoding UTF-8 --release 17 ConsoleBoundaryTest.java
java ConsoleBoundaryTest
~~~

**Exact stdout** from the no-argument mode (compiled and run on JDK 24 with `--release 17`):

~~~text
text -> TEXT(An)
empty -> EMPTY
spaces -> WHITESPACE
eof -> EOF
last-no-newline -> TEXT(Cuoi)
eof-after-last -> EOF
simulated-interrupted-io -> INTERRUPTED_IO
simulated-io-error -> IO_ERROR
simulated-console-ioerror -> IO_ERROR
~~~

Result analysis:

1. `"An\n"` becomes `TEXT(An)`, without carrying `\n`.
2. `"\n"` becomes `EMPTY`; `"  \t\n"` becomes `WHITESPACE` because `isBlank()` is true.
3. `StringReader("")` reaches EOF immediately, so `readLine() == null`.
4. `StringReader("Cuoi")` without a newline still returns `"Cuoi"` on the first call. Only the **next call** is `EOF`. This is an important regression test, since line-reading code often mishandles a final line lacking a trailing newline.
5. The three `simulated-` cases **do not simulate Ctrl+C or real thread cancellation**; they solely test branching logic when the adapter throws `InterruptedIOException`, `IOException`, and `IOError`. Unit tests thus stay deterministic and never hang.

**Note on classification:** in the program, `INTERRUPTED_IO` is a label for `InterruptedIOException`. This label does not prove the operation was caused by Java's `Thread.interrupt()` or solely by a timeout. If an adapter has a specific cancellation contract, extend `Outcome` to capture causes, error codes, or corresponding timeout types. Do not treat this demo as a complete classifier for all possible I/O errors.

### 6.2. Why catch `IOError` in addition to `IOException`?

`Console.readLine(...)` throws `IOError` on I/O failures; this is a subclass of `Error`, **not** a subclass of `IOException`. `BufferedReader.readLine()` throws checked `IOException`. The `LineInput` adapter declares only `throws IOException`, yet a lambda calling `Console.readLine(...)` still compiles because `IOError` is unchecked.

Catch example:

~~~java
try {
    String value = console.readLine("Input: ");
    // Check value == null, isEmpty(), isBlank()...
} catch (IOError ex) {
    // Log/warn about console I/O error; decide to terminate input session.
}
~~~

This is **illustrative code** with a valid `console`. Never catch every `Error` and swallow it, as severe JVM errors cannot be treated as invalid input. The demo intentionally catches specifically `IOError` to evaluate console device status.

### 6.3. Why avoid printing raw input in every case?

The program prints raw content only in the `TEXT` state for demonstration. In production, logging user input directly can leak secrets or cause log/terminal injection (ANSI control characters, newlines). In a real system, `Outcome` can hold the value without logging it externally; tests assert state and in-memory values without unnecessary echoing.

## 7. Testing with Files and Pipes (stdin Integration Tests)

The following tests **do not** need a real console because the program is invoked with `--stdin`, forcing execution through `BufferedReader(System.in)`. This is especially important since `System.console()` can return `null` in CI/IDEs and console providers may vary when I/O is redirected.

### 7.1. Linux/macOS/Bash

~~~bash
# A line with data:
printf 'An\n' | java ConsoleBoundaryTest --stdin

# An empty line:
printf '\n' | java ConsoleBoundaryTest --stdin

# Immediate EOF:
printf '' | java ConsoleBoundaryTest --stdin

# Final line without newline:
printf 'Cuoi' | java ConsoleBoundaryTest --stdin
~~~

The commands above are **separate test invocations**. Do not combine them into one process because each run reads only **one line**.

Stdout of `printf 'An\n'`:

~~~text
Enter a line: 
stdin -> TEXT(An)
~~~

Stdout of `printf '\n'`:

~~~text
Enter a line: 
stdin -> EMPTY
~~~

Stdout of `printf ''`:

~~~text
Enter a line: 
stdin -> EOF
~~~

Stdout of `printf 'Cuoi'`:

~~~text
Enter a line: 
stdin -> TEXT(Cuoi)
~~~

The trailing space after `Enter a line: ` is part of the prompt printed by the program; piped input **does not echo automatically**, so the helper prints a newline after reading to put the result on a fresh line. For byte-for-byte tests, mind OS line endings (`\n` vs `\r\n`).

### 7.2. Windows PowerShell / cmd.exe

On Windows, you can create **UTF-8 without BOM** input files:

~~~powershell
$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText(
    "input.txt", "An" + [Environment]::NewLine, $utf8)
[System.IO.File]::WriteAllText(
    "empty.txt", [Environment]::NewLine, $utf8)
[System.IO.File]::WriteAllText("eof.txt", "", $utf8)
~~~

Then run with file redirection in **cmd.exe**:

~~~bat
java ConsoleBoundaryTest --stdin < input.txt
java ConsoleBoundaryTest --stdin < empty.txt
java ConsoleBoundaryTest --stdin < eof.txt
~~~

`<` in the commands above is **cmd.exe redirection syntax**; do not assume the same syntax works in Windows PowerShell 5.1. When running from PowerShell, invoke a properly quoted/escaped `cmd` command or use a tool supplying stdin via the process API. `eof.txt` has zero bytes, so on the first read `BufferedReader.readLine()` returns `null`.

For cross-platform automated tests, never use terminal-**echoed** input as expected stdout. Assert the code's classification outcome and separate stdout streams; terminal echo is an environmental artifact rather than data returned by Java methods.

## 8. Testing Real Terminals and Ctrl+C/Ctrl+D/Ctrl+Z

Run:

~~~bash
java ConsoleBoundaryTest --console
~~~

When an interactive console exists, the program prints `Enter a line: `. You can try:

- Typing `An` then Enter: state `TEXT(An)`.
- Pressing Enter immediately: `EMPTY`.
- Typing spaces then Enter: `WHITESPACE`.
- On Unix terminals, **Ctrl+D at the start of a line** typically signals EOF.
- On Windows consoles, **Ctrl+Z then Enter** typically signals EOF.

This is a **manual testing guide**, because OS/terminal/console-provider event handling varies. Note that pressing Ctrl+D after typing partial content may produce a **final line without a newline** rather than immediate EOF; behavior depends on terminal rules.

**Ctrl+C is not a unit test for `InterruptedIOException`:** on most terminals it sends a termination signal to the JVM process, killing the process rather than making `readLine()` throw a consistent exception. Never write a Java test expecting "Ctrl+C must produce `InterruptedException`", because `Console.readLine` makes no such contract.

### Why specify terminal mode instead of relying on `System.console()!=null`?

`System.console()` depends on how the JVM starts. In some JDK 22–24 builds with the JLine console provider, a console object may exist even when I/O is redirected; JDK 25 changed the default provider. With **Java 22+**, `Console.isTerminal()` checks whether the console is truly connected to a terminal; this API **is unavailable when compiling with `--release 17`**. The sample program uses `--stdin` for consistent testing on Java 17+ without relying on provider heuristics.

In GUIs, IDEs, background services, and CI, often no human controls a console. In those environments, test logic with `StringReader` and test real input via files/pipes; require a PTY/interactive console only when it is part of the product contract.

## 9. Testing Interruption and Timeouts Safely

### 9.1. Exception unit tests: fast and deterministic

In the complete example, these callbacks **intentionally** throw errors:

~~~java
test("simulated-interrupted-io", () -> {
    throw new InterruptedIOException("synthetic test");
});
test("simulated-io-error", () -> {
    throw new IOException("synthetic test");
});
test("simulated-console-ioerror", () -> {
    throw new IOError(new IOException("synthetic test"));
});
~~~

This is **code integrated into `ConsoleBoundaryTest`**. It proves `classify` does not turn errors into EOF/empty; it does not prove the OS can interrupt a console read the same way. If a test requires a genuinely cancellable source, pick an abstraction/input provider **with a cancellation contract**, rather than assuming one for console.

### 9.2. `Future.cancel(true)` is not a hard timeout for every console

A snippet like the following only **requests** cancellation, without guaranteeing the console-reading thread stops:

~~~java
try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true); // Requests interrupt; does not guarantee Console read will exit.
    throw timeout;
}
~~~

This is an **illustrative snippet inside a method** that has `future` (a `Future<T>`) and imports `TimeUnit` and `TimeoutException`. If `future.get` runs on a waiting thread and receives `InterruptedException`, handle interruption **of the waiting thread** separately:

~~~java
try {
    return future.get();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw interrupted;
}
~~~

This is also an **illustrative snippet inside a method** with `future`, not a standalone file. The two examples are intentionally separate: timing out while **waiting** for a task and a task blocked in a console read are distinct events. Never write a unit test that spawns a thread blocked on `System.in` and expects it to terminate after `cancel(true)`; tests can hang on CI.

### 9.3. Hard timeout via an independent process

When testing a program **that may wait on input indefinitely**, run it under a **process supervisor** and enforce a deadline outside the child JVM. In Java 17, `Process.waitFor(timeout, unit)` returns `false` if the process has not exited before the deadline. You can then call `destroy()`, and if needed `destroyForcibly()`.

~~~java
Process child = new ProcessBuilder(
        javaExecutable, "-cp", classPath,
        "ConsoleBoundaryTest", "--stdin").start();

try {
    if (!child.waitFor(2, TimeUnit.SECONDS)) {
        child.destroy();  // Request graceful termination.
        if (!child.waitFor(1, TimeUnit.SECONDS)) {
            child.destroyForcibly();
            child.waitFor(); // Wait for the process to actually terminate.
        }
    }
} finally {
    if (child.isAlive()) {
        child.destroyForcibly();
    }
}
~~~

This is an **illustrative snippet inside a method**: `javaExecutable` and `classPath` are supplied by the harness; import `java.util.concurrent.TimeUnit` and handle `IOException`/`InterruptedException` per contract. When the harness leaves the child's stdin **open without writing data**, the child blocks waiting to read; when the harness explicitly closes stdin, the child sees EOF and can exit normally.

In production tests, **drain or redirect the child's stdout/stderr** to avoid buffer-full deadlocks; wait for process exit after forcible destroy and clean up handles/resources. Define distinct outcomes for `TIMED_OUT` or `CANCELLED` rather than disguising them as `EOF`. This provides a hard timeout at the **process boundary**, not a guarantee that `Thread.interrupt()` aborts console reads.

### 9.4. Do not equate InterruptedIOException with partial results

If an I/O read/write throws `InterruptedIOException`, it **does not return a String** of a complete line. Even if `bytesTransferred` is populated, that count does not guarantee a valid UTF-8 string or a complete line, especially with multibyte characters. Applications should handle the error, roll back, or retry per the specific data source's contract rather than guessing the rest and treating partial data as valid.

## 10. Password Checks: EOF and Empty Must Also Be Distinguished

`Console.readPassword(...)` is used for passwords to avoid echo, returning **`char[]`**, not `String`. It also returns `null` on EOF. For a line with zero characters, the result can be a **zero-length array**; that is empty input, **not EOF**.

~~~java
Console console = System.console();
if (console == null) {
    throw new IllegalStateException("A suitable console is required to enter password.");
}

char[] password = console.readPassword("Password: ");
if (password == null) {
    System.out.println("EOF during password input.");
    return;
}

try {
    if (password.length == 0) {
        System.out.println("Password cannot be empty.");
    } else {
        // Pass to authentication component without printing data.
    }
} finally {
    java.util.Arrays.fill(password, '\0');
}
~~~

This is an **illustrative snippet inside a method**. Never use `readLine` instead of `readPassword` to test password prompts, as terminal echo may expose characters. Never store passwords in logs, snapshots, or test output; once processing finishes, clear the `char[]` while you still own it.

## 11. Table of Common Mistakes

| Mistake | What Happens | Fix |
| --- | --- | --- |
| Using `readLine() == ""` | `==` compares references rather than content | After null check, use `isEmpty()`/`isBlank()` |
| Reading `null` then calling `strip()` | `NullPointerException` | Handle EOF first |
| Treating tab/space-only lines as completely empty | Loses raw data distinction | `isEmpty` differs from `isBlank`; normalize per policy |
| Assuming a file without a trailing newline is invalid | Drops the final line | Test `"Cuoi"` input followed by EOF on the next read |
| Catching `EOFException` for `Console.readLine` | Does not match normal return behavior | Check for `null` result |
| Calling `System.console().readLine` in CI | Throws `NullPointerException` when no console exists | Check null; provide reader/CLI fallback mode |
| Confusing `IOError` with `IOException` | Misses console failure branch | Handle the right exception type at the boundary |
| Catching `IOException` and returning `""` | Turns I/O failures into empty user input | Use a dedicated `IO_ERROR` state |
| Catching `InterruptedIOException` and concluding `Thread.interrupt` occurred | May be a timeout or provider-specific cause | Inspect cause/subtype per contract |
| Assuming `Future.cancel(true)` always stops console reads | Hanging tests / stuck workers | Use an input source with cancellation or a process supervisor |
| Leaving integration tests without timeouts | A prompt waits forever in CI | Provide fixed input or run under a process hard timeout |
| Using one test for both terminal echo and piped stdin | Output varies by OS/provider | Unit-test classification; integration-test modes separately |
| Mixing `Scanner`, `BufferedReader`, and `System.in.read` on the same source | Input can be buffered/read-ahead | Use one abstraction and one consistent reader |
| Leaving encoding unspecified when redirecting input | Unicode text corrupts on some OSes | Use matching charsets for files, pipes, and `InputStreamReader` |
| Using `Console.readLine` for passwords | Sensitive data may echo | Use `readPassword` and clear array after use |

## 12. QA Checklist for Line-Reading Features

Before releasing a CLI or stdin-reading task:

1. **Clear state contract:** `TEXT`, `EMPTY`, `WHITESPACE`, `EOF`, `IO_ERROR`, and `INTERRUPTED_IO`/`TIMEOUT` if supported by the environment.
2. **Preserve raw values:** inspect the exact line read; only `strip`/normalize when business rules require it.
3. **Test without a terminal:** use `StringReader` or a mock `LineInput` in unit tests without depending on `System.console()`.
4. **Test consecutive reads:** final line without a trailing newline, followed by EOF.
5. **Test injected exceptions:** `IOException` and `IOError` are never treated as EOF; `InterruptedIOException` is classified separately.
6. **Test real stdin:** files with data, single newline, empty file, no trailing newline, and CRLF if targeting Windows.
7. **Test real terminals when needed:** prompts, echo, EOF key sequences, missing-console environments, and supported providers/JDKs.
8. **Time-bound tests:** never assume interrupting a terminal read works instantaneously; use process timeouts when blocking is possible.
9. **Manage resources:** do not arbitrarily close shared `System.in` or mix buffered readers; clean up child processes on timeout.
10. **Input safety:** never echo passwords, enforce length and rate limits as needed, and never log inputs containing control characters or secrets.

## 13. Self-Check Questions

1. **What does `BufferedReader.readLine()` return on `StringReader("")`?** `null` due to EOF before the first character.
2. **What does `StringReader("\n")` return on the first read?** `""`; the next read returns `null`.
3. **Does `StringReader("Last")` without a newline lose the last line?** No. The first read returns `"Last"`, and the next returns `null`.
4. **How do `" \t ".isEmpty()` and `.isBlank()` differ?** `isEmpty()` is `false`, whereas `isBlank()` is `true`.
5. **Does `Console.readLine(...)` always throw `EOFException` on EOF?** No; it returns `null` by contract.
6. **Are console I/O errors usually reported via `IOException` or `IOError`?** `IOError` from `Console.readLine`.
7. **Why must tests simulate `InterruptedIOException` rather than forcing console interrupts in CI?** To verify state handling deterministically without relying on whether a backend supports interruption.
8. **Is `Future.cancel(true)` sufficient as a hard timeout for terminal input?** No; it is an interrupt request, not a guaranteed kill.
9. **Does `System.console() == null` mean EOF?** No. It only means the JVM did not provide a console for that launch/provider; `System.in` may still hold data.
10. **How does whitespace-only data differ from an empty line?** `isEmpty` is false while `isBlank` is true; acceptance rules depend on business requirements.
11. **Does EOF during password entry differ from an empty password?** Yes: `null` vs. a zero-length `char[]`.
12. **How should you test a program that might wait forever for input?** Supply input/EOF via pipe or run under a process supervisor with timeouts and cleanup.

## 14. Current Official References

- [Java SE 25 — `Console`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Console.html): `readLine`, EOF, `IOError`, `readPassword`, console provider.
- [Java SE 25 — `BufferedReader`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): lines terminated by LF/CR/CRLF/EOF, `null` result, `IOException`.
- [Java SE 25 — `StringReader`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/StringReader.html): creating in-memory character sources for unit tests.
- [Java SE 25 — `InterruptedIOException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InterruptedIOException.html): exception type and `bytesTransferred`.
- [Java SE 25 — `Thread.interrupt`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#interrupt()): guarantees and limitations for cancelling blocking operations.
- [Java SE 25 — `Process.waitFor(timeout, unit)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html#waitFor(long,java.util.concurrent.TimeUnit)): deadlines when running child processes.
- [Java SE 25 — `Future.cancel(boolean)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html#cancel(boolean)): task cancellation requests and interruption guarantee limits.
- [Java SE 25 — `System.console`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#console()): environments without a console.

**Summary:** EOF is a **`null` return from line reading**, empty is **`""`**, whitespace-only is **a non-empty line with `isBlank() == true`**, I/O failure is an **exception**, and a blocked operation has no result yet. Good testing requires **controlled input sources**, an **explicit state table**, and **environment-appropriate timeout rules**, rather than relying on a universal interrupt mechanism across every console type.

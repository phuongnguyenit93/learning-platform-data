# Testing Success Paths, Failures, and Resource Cleanup

Testing code that launches operating system processes requires verifying both business results and the resource lifecycle. A test that only checks correct output is insufficient if the child process keeps running after the test ends, streams remain open, or full pipes cause the test to hang. Conversely, a test that only verifies `Process.close()` was called does not prove the child program returned the right exit code or error message.

Java 26 allows using `Process` directly in `try-with-resources` because `Process` implements `Closeable` and `AutoCloseable`. This lesson builds a test suite covering successful launch, process returning a non-zero exit code, launch failure, timeout, and abrupt test termination. A small Java program acting as the child process gives tests deterministic results across Windows, macOS, and Linux without depending on a shell or preinstalled OS utilities.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish process launch failures, I/O errors, and processes exiting with a non-zero exit code.
- Create a process fixture using the same JDK running the tests for shell-independent testing.
- Verify stdout, stderr, exit code, and completion time on the success path.
- Verify that `try-with-resources` closes the process even when the test body throws an exception.
- Use `waitFor(Duration)`, `destroy()`, and `destroyForcibly()` to test timeouts.
- Use `Process.onExit()` to verify child process termination and `@TempDir` to isolate test files.
- Avoid deadlocks, timing-dependent flaky tests, and process/stream leaks after tests finish.

## 1. Identifying the Branches to Test

A `ProcessBuilder.start()` call and process execution have multiple distinct outcomes. Separate them into dedicated test cases:

| Case | Condition | What to verify |
|---|---|---|
| Launch and normal completion | Executable exists, process runs and terminates normally | Correct output, exit code `0`, process is no longer alive |
| Process returns error | Process launches but terminates with a non-zero exit code | Output/error collected, exit code read accurately; Java does not throw automatically solely for non-zero exit code |
| Cannot launch | Executable does not exist, lacks execute permission, or OS rejects | `start()` throws `IOException`; there is no `Process` on which to call `close()` |
| Stream read/write error | Stream closed, I/O failure, or protocol mismatch | I/O exception observed and opened resources are still closed |
| Timeout | Process runs longer than deadline | `waitFor(Duration)` returns `false`; test requests termination and waits for process to exit |
| Test fails mid-execution | Assertion or code inside `try` body throws an exception | `Process.close()` still runs; child process terminates and original exception is preserved |
| Thread interrupted | Owner is interrupted while waiting for process | `InterruptedException` is handled properly; process is cleaned up per chosen policy |

Do not lump all cases into one large test. When a test fails, its name should indicate whether it was a launch failure, exit status, timeout, or cleanup issue to speed up diagnosis.

## 2. Using a Java Program as a Process Fixture

Avoid writing tests that call `sh -c`, `cmd /c`, `grep`, `sleep`, or a utility that may not be installed on CI machines. Shell syntax, quoting, paths, and utility behaviors differ across operating systems. Instead, create a small Java class in the test source set and run it using the Java executable of the current runtime itself.

Place the following file in `src/test/java/example/process/ProcessFixture.java`:

```java
package example.process;

import java.io.OutputStream;
import java.time.Duration;

public final class ProcessFixture {
    private ProcessFixture() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Expected one fixture mode");
            System.exit(64);
        }

        switch (args[0]) {
            case "success" -> {
                System.out.println("stdout-success");
                System.err.println("stderr-diagnostic");
            }
            case "nonzero" -> {
                System.out.println("output-before-failure");
                System.err.println("fixture-failed");
                System.out.flush();
                System.err.flush();
                System.exit(7);
            }
            case "wait-for-eof" ->
                    System.in.transferTo(OutputStream.nullOutputStream());
            case "sleep" -> {
                System.out.println("started");
                System.out.flush();
                Thread.sleep(Duration.ofMinutes(1));
            }
            case "large-output" -> {
                for (int i = 0; i < 20_000; i++) {
                    System.out.println("out-" + i);
                    System.err.println("err-" + i);
                }
            }
            default -> {
                System.err.println("Unknown fixture mode: " + args[0]);
                System.exit(64);
            }
        }
    }
}
```

The modes are designed for specific purposes:

- `success`: writes one line to stdout and one line to stderr, then exits with code `0`.
- `nonzero`: writes output and exits with code `7`, simulating a business failure in the child program.
- `wait-for-eof`: reads stdin until EOF and then exits. This mode tests closing the input stream when `Process.close()` runs.
- `sleep`: announces it has started and then waits for a long time, used to test timeouts and cancellation.
- `large-output`: writes large amounts of data to both stdout and stderr to test pipe draining.

The fixture makes no network calls, reads no machine config files, and depends on no programs outside the JDK. Tests simply pass the mode name via argument, making results repeatable.

## 3. Launching the Fixture with the JDK Running the Tests

Place tests in `src/test/java/example/process/ProcessLifecycleTest.java`. The following helper locates the Java launcher alongside the current runtime and passes the test classpath to the child process:

```java
package example.process;

import java.nio.file.Path;
import java.util.List;

final class ProcessCommands {
    private ProcessCommands() {}

    static List<String> fixtureCommand(String mode) {
        boolean windows = System.getProperty("os.name")
                .startsWith("Windows");

        Path java = Path.of(
                System.getProperty("java.home"),
                "bin",
                windows ? "java.exe" : "java");

        return List.of(
                java.toString(),
                "-cp",
                System.getProperty("java.class.path"),
                ProcessFixture.class.getName(),
                mode);
    }
}
```

Each argument is a separate element of `List<String>`. Do not concatenate into a shell command string; that way paths containing spaces are passed accurately and tests do not have to handle Windows- or POSIX-specific quoting rules.

This helper suits test runners that place test classes on the classpath. If a build tool runs tests via module path or a worker-specific classpath, configure the test runtime so the child process can see `ProcessFixture`; do not assume every test runner sets the exact same `java.class.path` value.

## 4. Testing the Success Path: Output and Exit Code

For a fast-exiting process with small output, stdout and stderr can be read separately. Specify `Charset` explicitly so results do not depend on the machine's default encoding:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class ProcessSuccessTest {
    @Test
    @Timeout(value = 5, unit = java.util.concurrent.TimeUnit.SECONDS)
    void capturesOutputAndZeroExitCode() throws Exception {
        try (Process process = new ProcessBuilder(
                ProcessCommands.fixtureCommand("success")).start();
             var stdout = process.inputReader(StandardCharsets.UTF_8);
             var stderr = process.errorReader(StandardCharsets.UTF_8)) {

            assertEquals("stdout-success", stdout.readLine());
            assertEquals("stderr-diagnostic", stderr.readLine());

            assertTrue(process.waitFor(Duration.ofSeconds(2)));
            assertEquals(0, process.exitValue());
        }
    }
}
```

Resources are declared in order: `Process`, stdout reader, stderr reader; when exiting the block, Java closes them in reverse order: stderr, stdout, then process. Since the needed data has been read and the process has terminated, `Process.close()` completes quickly.

`@Timeout` bounds the duration of the entire test. It protects the suite against a faulty fixture or a hung process; JUnit's timeout does not replace process timeouts in production code. In real applications, you must still configure `waitFor(Duration)` and a dedicated destroy policy.

## 5. Testing a Process Exiting with a Non-Zero Exit Code

A process that launches successfully but returns code `7` does not cause `Process.waitFor()` to throw an exception automatically. The method returns the exit code; the application must interpret that code per the child program's contract.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;

import org.junit.jupiter.api.Test;

class ProcessExitFailureTest {
    @Test
    void capturesNonZeroExitAndMergedOutput() throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
                ProcessCommands.fixtureCommand("nonzero"));
        builder.redirectErrorStream(true);

        try (Process process = builder.start();
             var output = process.inputReader(StandardCharsets.UTF_8)) {

            List<String> lines = output.lines().toList();

            assertTrue(process.waitFor(Duration.ofSeconds(2)));
            assertEquals(7, process.exitValue());
            assertTrue(lines.contains("output-before-failure"));
            assertTrue(lines.contains("fixture-failed"));
        }
    }
}
```

The test merges stderr into stdout so only one reader is needed. Do not assert the relative order between merged stdout/stderr lines; observed order can depend on write timing and how the operating system schedules data transfer. The test only verifies both messages are present and the exit code is `7`.

In business code, you should convert non-zero codes into an exception or structured failure result:

```java
int exitCode = process.waitFor();
if (exitCode != 0) {
    throw new ExternalCommandException(command, exitCode);
}
```

Do not treat non-empty stderr as conclusive proof that a process failed. A tool may write warnings to stderr and exit with code `0`; conversely, a process may return a non-zero code without writing any message.

## 6. Testing Launch Failures

An error when calling `start()` differs from a process that ran and returned a non-zero code. If the executable does not exist or the operating system refuses to create the process, `ProcessBuilder.start()` throws `IOException` and does not return a `Process` object to close.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ProcessStartFailureTest {
    @TempDir
    Path tempDir;

    @Test
    void missingExecutableFailsAtStart() {
        Path missing = tempDir.resolve("no-such-program.exe");
        ProcessBuilder builder = new ProcessBuilder(List.of(missing.toString()));

        assertThrows(IOException.class, builder::start);
    }
}
```

An absolute path to a non-existent file inside an isolated test directory prevents the test from depending on the machine's `PATH`. Do not use generic command names like `fake-command` because a developer or CI machine might happen to have a program with that name installed.

When `start()` fails, there is no process handle on which to call `close()`. Resources created earlier in the calling method must still be closed with `try-with-resources` as usual.

## 7. Testing Cleanup When the Test Body Throws an Exception

This is an important Java 26 test. The `wait-for-eof` fixture waits until stdin closes. When `Process.close()` runs, it closes the process's readers/writers; the child receives EOF, exits, and `close()` waits until the process actually stops.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class ProcessCleanupTest {
    @Test
    @Timeout(value = 5, unit = java.util.concurrent.TimeUnit.SECONDS)
    void closesProcessWhenTestBodyThrows() throws Exception {
        Process process = new ProcessBuilder(
                ProcessCommands.fixtureCommand("wait-for-eof")).start();
        CompletableFuture<Process> exited = process.onExit();

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> {
                    try (process) {
                        assertTrue(process.isAlive());
                        throw new IllegalStateException("simulated test failure");
                    }
                });

        assertEquals("simulated test failure", failure.getMessage());
        assertEquals(process, exited.get(2, java.util.concurrent.TimeUnit.SECONDS));
        assertFalse(process.isAlive());
        assertEquals(0, process.exitValue());
    }
}
```

The test intentionally throws an exception in the `try` body. Even so, `Process.close()` is still invoked. Because the child reads stdin until EOF, closing the stream causes the child to exit; `close()` waits for the child to terminate before returning control to the test. Afterward, `onExit()` has completed and `isAlive()` returns `false`.

This is stronger evidence than merely checking that the `Process` variable is no longer referenced. The JVM does not automatically kill a process when references to the Java object are dropped; the process can keep running asynchronously. The test must verify the state of the operating system process.

## 8. Testing Timeouts and Process Termination

Timeouts must be tested with `waitFor(Duration)`, not by using `Process.close()` as a timer. The `sleep` fixture prints a line confirming it started and then sleeps longer than the test deadline:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class ProcessTimeoutTest {
    @Test
    @Timeout(value = 5, unit = java.util.concurrent.TimeUnit.SECONDS)
    void destroysProcessAfterDeadline() throws Exception {
        try (Process process = new ProcessBuilder(
                ProcessCommands.fixtureCommand("sleep")).start();
             var output = process.inputReader(StandardCharsets.UTF_8)) {

            assertEquals("started", output.readLine());
            assertFalse(process.waitFor(Duration.ofMillis(100)));

            process.destroy();
            if (!process.waitFor(Duration.ofSeconds(1))) {
                process.destroyForcibly();
            }

            assertTrue(process.waitFor(Duration.ofSeconds(2)));
            assertFalse(process.isAlive());
            process.exitValue(); // Exit status is available; its exact value is OS-dependent.
        }
    }
}
```

The test reads the `started` line to know the child has entered sleep mode before measuring the timeout. If you only call `waitFor(Duration.ofMillis(100))` immediately after `start()`, child JVM startup time can consume most of the interval and cause the result not to reflect the behavior under test.

`destroy()` has platform-dependent behavior. If the process has not terminated after the grace period, `destroyForcibly()` requests forcible termination; you must still call `waitFor()` to confirm it has stopped. `destroyForcibly()` does not mean the process vanishes instantaneously.

## 9. Testing Output Redirection and File Cleanup with @TempDir

When a process writes large amounts of data, redirecting stdout/stderr to files is usually easier to control than holding all output in memory. JUnit Jupiter `@TempDir` creates an isolated directory for the test and deletes it recursively by default when the test scope ends.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ProcessRedirectTest {
    @TempDir
    Path tempDir;

    @Test
    void redirectsOutputAndErrorToTemporaryFiles() throws Exception {
        Path stdoutFile = tempDir.resolve("stdout.txt");
        Path stderrFile = tempDir.resolve("stderr.txt");

        ProcessBuilder builder = new ProcessBuilder(
                ProcessCommands.fixtureCommand("success"));
        builder.redirectOutput(stdoutFile.toFile());
        builder.redirectError(stderrFile.toFile());

        try (Process process = builder.start()) {
            process.getOutputStream().close();
            assertTrue(process.waitFor(Duration.ofSeconds(2)));
            assertEquals(0, process.exitValue());
        }

        assertEquals("stdout-success" + System.lineSeparator(),
                Files.readString(stdoutFile, StandardCharsets.UTF_8));
        assertEquals("stderr-diagnostic" + System.lineSeparator(),
                Files.readString(stderrFile, StandardCharsets.UTF_8));
    }
}
```

The process is awaited until termination before the test reads the files. `@TempDir` isolates output across tests and cleans up the directory after the test/class completes. If a process still holds file handles or is still running, file cleanup may fail on some operating systems; that is a sign to investigate cleanup rather than ignoring it by switching to a shared directory.

Do not use fixed output paths inside the project directory. Test data may overwrite developer files, cause parallel tests to contend, or leave debris behind after failures.

## 10. Testing Pipes and Avoiding Deadlocks in Tests

stdout and stderr pipes have finite capacity. If the fixture writes a lot of data to both pipes while the test only reads stdout, the child can block when stderr fills up. The test then waits for stdout EOF or `waitFor()` while the child waits for the parent to read stderr; the two deadlock.

With the `large-output` fixture, choose one of two strategies:

**Strategy A: merge stderr into stdout**

```java
ProcessBuilder builder = new ProcessBuilder(
        ProcessCommands.fixtureCommand("large-output"));
builder.redirectErrorStream(true);

try (Process process = builder.start();
     var output = process.inputReader(StandardCharsets.UTF_8)) {
    long lines = output.lines().count();
    assertTrue(process.waitFor(Duration.ofSeconds(5)));
    assertEquals(40_000, lines);
}
```

**Strategy B: redirect each stream to a separate file**

```java
ProcessBuilder builder = new ProcessBuilder(
        ProcessCommands.fixtureCommand("large-output"));
builder.redirectOutput(stdoutFile.toFile());
builder.redirectError(stderrFile.toFile());
```

Strategy B avoids pipes on the parent side and avoids holding all output on the heap. If you need to distinguish stdout and stderr while still reading directly from pipes, run two concurrent readers and wait for both to complete before closing the process.

Do not read `process.getInputStream()` and `process.inputReader()` simultaneously on the same process. The reader maintains its own buffer and will consume bytes from the same stream; the two read paths will compete for data. The same rule applies to the stderr stream and `errorReader()`.

## 11. Testing Interruption and Distinguishing It from Process Errors

`Process.waitFor()` can throw `InterruptedException` if the owner thread is interrupted while waiting. The thread being interrupted does not automatically mean the child process failed; it is a cancellation signal from the parent thread side. The application must decide whether to destroy the process or propagate the interruption to the calling layer.

When `Process.close()` is interrupted while waiting for the process to terminate, the Java 26 API specifies that the process is destroyed via `destroyForcibly()`, `close()` continues waiting until the process terminates, and restores the interrupted status before returning or throwing `IOException`.

When writing tests for interruption:

- Use a latch or confirmation signal to know when the worker has started waiting; avoid arbitrary `Thread.sleep()` calls that introduce races.
- Interrupt the exact waiting thread, then confirm it receives `InterruptedException` if calling `waitFor()`.
- Clearly specify who is responsible for terminating the process after the owner is interrupted.
- In `finally` or `try-with-resources`, ensure the process is no longer alive before the test returns.
- If catching `InterruptedException` without rethrowing, restore status via `Thread.currentThread().interrupt()` when appropriate for the method contract.

Do not catch `InterruptedException` and ignore it to continue waiting indefinitely on the process. Nor should you assert the process was killed solely because the waiting thread was interrupted; `waitFor()` and `close()` have different behaviors.

## 12. Checking Suppressed Exceptions and Multi-Resource Cleanup

`try-with-resources` closes resources in the reverse order of declaration. If the `try` body throws an exception and `close()` also throws an exception, the `try` body's exception remains primary; closing errors are attached to `getSuppressed()`.

Example resource structure:

```java
try (Process process = builder.start();
     var stdout = process.inputReader(StandardCharsets.UTF_8);
     var stderr = process.errorReader(StandardCharsets.UTF_8)) {

    // Read needed output, waitFor, and check the exit code.
}
```

The closing order is stderr reader, stdout reader, then process. `Process.close()` continues closing readers/writers attached to the process and waits for the process to terminate. Declaring separate readers helps tests control encoding and each stream's lifecycle; the outermost process resource guarantees cleanup when code in the test body throws an exception.

When a test fails, print both the primary exception and suppressed exceptions in the test report. Do not log only `getMessage()` because stream-closing error details may appear only in suppressed exceptions. Do not attempt to manufacture synthetic close errors by closing streams multiple times; re-closing behavior is stream-dependent and rarely produces predictable errors.

## 13. Test Stability Checklist

- [ ] Fixture is a small Java program in the test source set, independent of shell or externally installed tools.
- [ ] Java executable is resolved from `java.home` of the runtime executing the tests.
- [ ] Command and arguments are passed as separate elements.
- [ ] Encoding of stdout/stderr is explicitly specified.
- [ ] Success path verifies output, exit code `0`, and that the process has terminated.
- [ ] Non-zero path verifies exit code and output; does not confuse stderr with failure status.
- [ ] `start()` failure is tested separately; never attempts to call close on an uncreated process.
- [ ] Every started process is inside `try-with-resources` or equivalent `finally` cleanup.
- [ ] Cleanup tests prove the child terminates after resources are closed.
- [ ] Timeouts have a grace period, force destroy, and `waitFor()` confirming process stop.
- [ ] stdout/stderr are drained concurrently, merged, or redirected; never allow pipes to fill.
- [ ] Output files reside in `@TempDir`; process terminates before JUnit deletes the directory.
- [ ] Tests have deadlines so a faulty fixture cannot hang the entire test suite.
- [ ] Interruption is distinguished from child program errors.
- [ ] CI runs on the target JDK, especially since testing `Process.close()` requires Java 26 or later.

## 14. Practical Exercise

Create an `ExternalToolRunner` utility that runs an external program using `ProcessBuilder`. The utility takes a command, timeout, and log directory; it returns the exit code along with stdout/stderr contents or throws a business exception if the process cannot launch, times out, or exits with an error code.

**Requirements:**

1. Create `ProcessFixture` with modes `success`, `nonzero`, `wait-for-eof`, `sleep`, and `large-output`.
2. Write a success-path test verifying output and exit code using `waitFor()`.
3. Write a test for a process exiting with a non-zero code, confirming Java does not automatically throw an exception due to the exit code.
4. Write a test for a non-existent executable, confirming `ProcessBuilder.start()` throws `IOException`.
5. Write a test where the `try` body throws an exception yet the child process still terminates because `Process.close()` closes stdin.
6. Write a timeout test using `waitFor(Duration)`, `destroy()`, and `destroyForcibly()`.
7. Redirect large output to files in `@TempDir` and verify there is no deadlock.
8. Write an interruption test with a latch, distinguishing owner interruption from process exit failure.
9. Run the tests with JDK 26 and verify `--enable-preview` is not needed for `Process.close()`.

**Expected outcomes:**

- Tests distinguish launch failure, non-zero exit, I/O failure, timeout, and interruption.
- Every launched process terminates before the test completes.
- `Process.close()` is invoked even when the test body throws an exception.
- Exit code is read only after the process terminates; output data is read before close.
- Large output tests do not depend on pipe buffers and do not hold unbounded data in memory.
- Temporary directories are cleaned up after tests, leaving no log files or lingering processes in the workspace.

## References

- [Process — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): `close()`, `waitFor(Duration)`, exit value, I/O streams, and behavior when interrupted.
- [ProcessBuilder — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): `start()`, launch failures, command arguments, and I/O redirection.
- [ProcessHandle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html): `onExit()` and observing process lifecycle.
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/): test lifecycle, assertions, and test time limits.
- [TempDir — JUnit Jupiter API](https://docs.junit.org/current/api/org.junit.jupiter.api/org/junit/jupiter/api/io/TempDir.html): creating and cleaning up temporary directories per test scope.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html): change making `Process` implement `Closeable` and `AutoCloseable` starting in Java 26.

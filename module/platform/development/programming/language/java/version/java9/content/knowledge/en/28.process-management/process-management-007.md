# Distinguishing Observation Completion from Successful Exit Code

## 1. Process Termination and Process Success Are Two Different States

When Java launches an external program with `ProcessBuilder`, the `Process` object represents the child process. There are two separate questions to answer:

1. **Has the process terminated?** This is a question about lifecycle and process observation.
2. **Did the process terminate with success or failure?** This is a question about the exit code returned by the child program.

A process can terminate normally in terms of its lifecycle while returning a non-zero exit code to signal an error. Therefore, a completed future, `waitFor` returning, or `isAlive()` becoming `false` does not by itself prove the task succeeded.

By common operating system convention, exit code `0` indicates success and a non-zero code indicates some form of failure. However, the specific meaning of each code is defined by the child program and the application's contract. Java supplies the exit code; the caller must interpret it according to the convention agreed upon by both sides.

## 2. Process.onExit(): Observation Completes When the Process Terminates

Since Java 9, `Process.onExit()` returns a `CompletableFuture<Process>`. This future completes when the child process terminates. It allows registering callbacks or composing with asynchronous operations instead of blocking a thread with `waitFor()`.

```java
Process process = new ProcessBuilder(command).start();

CompletableFuture<Process> completion = process.onExit();

completion.thenAccept(terminated -> {
    int exitCode = terminated.exitValue();
    System.out.println("exit code = " + exitCode);
});
```

Key points:

- The future completes when the process has terminated, regardless of whether the exit code is 0 or non-zero.
- Normal completion of the future does not mean the child process succeeded.
- After the future completes, the exit code can be obtained with `exitValue()`.
- `onExit()` does not itself start, stop, or cancel the process; it provides a lifecycle observation signal.

If success needs to be determined, the callback must read the exit code and apply the application's rule:

```java
completion.thenAccept(terminated -> {
    int exitCode = terminated.exitValue();

    if (exitCode == 0) {
        handleSuccess();
    } else {
        handleFailure(exitCode);
    }
});
```

Callback names like `thenAccept` or states like `isDone()` only describe the future. They do not replace checking the exit code.

## 3. waitFor(): Waiting for Termination and Directly Receiving the Exit Code

The parameterless method:

```java
int exitCode = process.waitFor();
```

blocks the calling thread until the process terminates, then returns the exit code. This is an important difference compared to `onExit()`: `waitFor()` not only confirms that the process terminated, it also immediately returns the exit code value.

The caller still must interpret that code:

```java
int exitCode = process.waitFor();

if (exitCode == 0) {
    System.out.println("Process succeeded");
} else {
    System.out.println("Process failed with code " + exitCode);
}
```

If the exit code is 7, `waitFor()` still returns 7 normally. The method completing without throwing an exception does not mean the child program succeeded.

### waitFor(timeout, unit) Returns a boolean

The timeout overload:

```java
boolean terminated = process.waitFor(10, TimeUnit.SECONDS);
```

means:

- `true`: the process terminated within the waiting period.
- `false`: the waiting period expired while the process had still not terminated.

This `boolean` value is neither the exit code nor a success/failure outcome. If it returns `true`, call `exitValue()` or `waitFor()` to retrieve the exit code. If it returns `false`, the process may still continue running.

A timeout only ends the wait. It does not automatically send a stop signal to the process. If the application decides to abort the process, it can call `destroy()` or `destroyForcibly()`, then continue waiting to confirm the process actually terminates.

## 4. isAlive() and exitValue()

These two methods answer two different questions:

- `process.isAlive()` returns `true` if the process has not terminated and `false` if the process has terminated.
- `process.exitValue()` returns the exit code if the process has terminated. If the process is still running, the method throws `IllegalThreadStateException`.

Example:

```java
if (!process.isAlive()) {
    int exitCode = process.exitValue();
}
```

Checking `isAlive()` only determines lifecycle state. A process that terminated with code 1 still has `isAlive() == false`. To evaluate success, you must check the exit code according to the application contract.

Do not use `exitValue()` as a continuous polling mechanism while the process is running. If you need to wait, use `waitFor()`, its timeout overload, or `onExit()`.

## 5. Distinguishing Common Outcomes

| Observation | Meaning | Does It Prove Success? |
|---|---|---|
| `onExit()` future completes | Process has terminated | No |
| `waitFor()` returns | Process has terminated and exit code is available | Only if the exit code satisfies the success convention |
| `waitFor(timeout, unit)` returns `true` | Process terminated within the wait time | No |
| `waitFor(timeout, unit)` returns `false` | Process did not terminate before timeout | No |
| `isAlive() == false` | Process is no longer running | No |
| `exitValue() == 0` | Exit code equals 0 | Usually yes, if the child program uses the `0 = success` convention |
| `exitValue() != 0` | Non-zero exit code | Usually indicates an error per the child program's convention |

Another exception to keep separate is a launch failure: `ProcessBuilder.start()` may throw `IOException` if the process cannot be created, for example if the executable does not exist or cannot be launched. In that case, there is no valid child process whose exit code can be observed. A launch failure is different from a process that ran and exited with a non-zero code.

## 6. Runnable Java Example: Completed Future with Different Exit Codes

The following program launches two child processes using the current Java runtime. One process exits with code 0, and the other exits with code 7. Both futures from `onExit()` complete; only the exit code reveals whether the outcome is success or failure.

The example also tests `waitFor(timeout, unit)`: the child process sleeps for 250 ms so the initial 1 ms wait expires, yet the process continues running and later exits with code 0.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class ProcessOutcomeDemo {
    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].startsWith("child-")) {
            runChildMode(args[0]);
            return;
        }

        inspectExit("success");
        inspectExit("failure");
        inspectTimeout();
    }

    private static void runChildMode(String mode) throws InterruptedException {
        if (mode.equals("child-slow")) {
            Thread.sleep(250);
            return;
        }
        System.out.println("child completed: " + mode);
        if (mode.equals("child-failure")) {
            System.exit(7);
        }
    }

    private static Process startChild(String mode) throws Exception {
        String executable = Path.of(
                System.getProperty("java.home"), "bin",
                isWindows() ? "java.exe" : "java").toString();
        return new ProcessBuilder(
                executable, "-cp", System.getProperty("java.class.path"),
                ProcessOutcomeDemo.class.getName(), "child-" + mode)
                .redirectErrorStream(true)
                .start();
    }

    private static void inspectExit(String mode) throws Exception {
        Process process = startChild(mode);
        CompletableFuture<Process> completion = process.onExit();
        Process terminated;
        try {
            terminated = completion.get(10, TimeUnit.SECONDS);
        } catch (TimeoutException ex) {
            process.destroyForcibly();
            throw ex;
        }

        String output = new String(
                terminated.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8).trim();
        int exitCode = terminated.exitValue();
        System.out.println("mode = " + mode);
        System.out.println("onExit completed = " + completion.isDone());
        System.out.println("process alive = " + terminated.isAlive());
        System.out.println("exit code = " + exitCode);
        System.out.println("success = " + (exitCode == 0));
        System.out.println("child output = " + output);
    }

    private static void inspectTimeout() throws Exception {
        Process process = startChild("slow");
        boolean terminatedQuickly = process.waitFor(1, TimeUnit.MILLISECONDS);
        System.out.println("terminated within 1 ms = " + terminatedQuickly);
        Process terminated = process.onExit().get(10, TimeUnit.SECONDS);
        System.out.println("later exit code = " + terminated.exitValue());
    }

    private static boolean isWindows() {
        return System.getProperty("os.name").toLowerCase().contains("win");
    }
}
```

Save the source code in `ProcessOutcomeDemo.java`, then compile and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all ProcessOutcomeDemo.java
java ProcessOutcomeDemo
```

Output:

```text
mode = success
onExit completed = true
process alive = false
exit code = 0
success = true
child output = child completed: child-success
mode = failure
onExit completed = true
process alive = false
exit code = 7
success = false
child output = child completed: child-failure
terminated within 1 ms = false
later exit code = 0
```

Both `onExit()` calls complete and `isAlive()` is `false` for both. However, the first process returns code 0 while the second returns code 7. The timeout line also shows that `false` only means the 1 ms wait was insufficient; the process continued and later exited with code 0.

The example was compiled with `javac --release 17 -Xlint:all` and ran successfully. It uses the Java path from `java.home`, so it does not depend on having a `java` executable in `PATH`; the filename is chosen based on the operating system.

## 7. Timeout, Aborting the Process, and Confirming Termination

When a timeout occurs, the application must decide whether to continue waiting or abort the process. A commonly used sequence:

```java
if (!process.waitFor(5, TimeUnit.SECONDS)) {
    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor();
    }
}

int exitCode = process.exitValue();
```

`destroy()` requests the process to terminate according to the platform's mechanism. The process might not stop immediately or might not respond to that request. `destroyForcibly()` requests stronger termination, yet waiting is still required to confirm the lifecycle has ended.

After a process is aborted, the exit code is usually non-zero; the application should distinguish timeout/cancellation status from a business error reported by the child program. If you need to preserve the cancellation reason, store that status separately rather than relying solely on the exit code.

Note: `waitFor()` and `CompletableFuture.get()` can be interrupted or time out. `InterruptedException` indicates the waiting thread was interrupted; it does not prove the child process terminated. If caught and not rethrown, it is usually necessary to restore the interrupt flag with `Thread.currentThread().interrupt()`.

## 8. Reading stdout and stderr Without Deadlocking

A child process can write data to stdout or stderr. If the pipe buffer fills up while the parent process only waits on `waitFor()` or `onExit()` before reading output, the child process may block on write and never terminate. Then the parent process will also wait forever.

The example above only writes a single short line so the data does not fill the pipe. In real applications, if output can be large, choose an appropriate handling method:

- Use `redirectOutput(...)` and `redirectError(...)` to write to files.
- Use `inheritIO()` if you want the child process to use the parent process's I/O streams directly.
- Read stdout and stderr concurrently in separate tasks when output needs to be processed in memory.
- Use `redirectErrorStream(true)` if stderr can be merged into stdout.

Lifecycle observation and output consumption are two separate responsibilities. Completing a future does not unblock a full pipe if the child process is blocked before exiting.

## 9. ProcessHandle and External Processes

Java 9 added `ProcessHandle` to query and manage processes at the operating system level. `Process.toHandle()` provides the handle of the child process; `ProcessHandle.onExit()` also returns a `CompletableFuture<ProcessHandle>` that completes when the corresponding process terminates.

`ProcessHandle` is useful when you need the PID, process information, process tree, or to monitor a process not created directly by a `Process` object. However, `ProcessHandle.onExit()` also only confirms that the process terminated. To know the exit code of a process launched via `Process`, retrieve the code from the `Process` object after it terminates.

Not every operating system process has an exit status readable through the same API. For child processes created by `ProcessBuilder`, use `Process.exitValue()` or `waitFor()` to obtain the exit status.

## 10. Code Review Checklist

1. Does the code need to know whether the process terminated or whether the task succeeded?
2. If using `onExit()`, does the callback read and check `exitValue()`?
3. If using `waitFor(timeout, unit)`, does the code treat `false` as wait timeout expiration rather than an exit code?
4. Is `exitValue()` ever called before the process terminates?
5. When the exit code is non-zero, does the application handle the failure according to the child program's contract?
6. Upon timeout, is the policy for continuing to wait, calling `destroy()`, or calling `destroyForcibly()` clear?
7. Are stdout/stderr consumed to prevent pipe deadlocks?
8. Are launch errors, interrupted waits, timeouts, and non-zero exit codes distinguished?

`onExit()`, `waitFor()`, and `isAlive()` describe process lifecycle. The exit code describes the outcome reported by the child program. Conclude success only after obtaining the exit code and verifying it against the application's contract.

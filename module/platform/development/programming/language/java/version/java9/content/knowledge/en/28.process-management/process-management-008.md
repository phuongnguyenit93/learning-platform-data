# Requesting Termination with destroy or destroyForcibly

When Java launches a child process with `ProcessBuilder`, the application receives a `Process` object to monitor and control that process. When the process no longer needs to continue running, you can request termination with `destroy()` or request forcible termination with `destroyForcibly()`.

The two methods have different purposes, yet both must be combined with waiting for the process to actually terminate. Calling a stop request does not mean the process has already terminated when the method returns.

## 1. Two Process Termination Methods

The API on `Process` has two primary methods:

~~~java
void destroy()
Process destroyForcibly()
~~~

**`destroy()`**

Requests termination of the child process. How the operating system and implementation carry out this request can vary; do not assume it always corresponds to a gentle termination signal or always allows the process to finish all cleanup work.

**`destroyForcibly()`**

Requests forcible termination of the process. The method returns the `Process` object for convenient chaining of subsequent operations. Even so, the process may not have disappeared immediately when the call returns.

Because termination can occur asynchronously, check with `isAlive()` or wait with `waitFor()` before assuming the process has stopped.

## 2. Waiting for the Process to Terminate

Methods commonly used alongside the two termination requests:

~~~java
boolean isAlive()
int waitFor() throws InterruptedException
boolean waitFor(long timeout, TimeUnit unit)
        throws InterruptedException
int exitValue()
~~~

- `isAlive()` indicates whether the process is still running.
- `waitFor()` waits indefinitely until the process terminates, then returns the exit code.
- `waitFor(timeout, unit)` waits at most the specified duration; returns `true` if the process has terminated, `false` if the time elapsed while the process is still running.
- `exitValue()` retrieves the exit code, throwing `IllegalThreadStateException` if the process has not yet terminated.

Example:

~~~java
process.destroy();

if (!process.waitFor(3, TimeUnit.SECONDS)) {
    process.destroyForcibly();
    process.waitFor();
}

int exitCode = process.exitValue();
~~~

This approach gives a grace period for the first termination request. If the process is still running after the timeout, the application sends a forcible request and then waits until it terminates.

Do not call `waitFor()` indefinitely right after `destroy()` if the application must guarantee a bounded wait time. If the implementation or process does not terminate, the calling thread may wait for a very long time.

## 3. Termination Procedure with Timeout

A practical workflow typically consists of these steps:

1. Stop sending additional work to the child process.
2. If the process's protocol uses EOF on stdin to signal end of input, close `process.getOutputStream()` after sending all input.
3. Call `destroy()` to request termination.
4. Wait for a finite duration using `waitFor(timeout, unit)`.
5. If the process is still alive, call `destroyForcibly()`.
6. Wait to confirm termination and retrieve the exit code if needed.
7. Close streams owned by the application and complete resource cleanup.

Not every child program uses EOF on stdin as a stop signal. Only close the input stream when doing so fits the process's protocol.

Example helper:

~~~java
static int terminate(Process process, long timeout, TimeUnit unit)
        throws InterruptedException {

    process.destroy();

    if (!process.waitFor(timeout, unit)) {
        process.destroyForcibly();
        process.waitFor();
    }

    return process.exitValue();
}
~~~

Once the helper returns, the process has terminated and the exit code can be read. The timeout only bounds the waiting phase after `destroy()`; how long forcible termination takes still depends on the operating system and implementation.

## 4. destroyForcibly Does Not Mean Immediately Stopped

`destroyForcibly()` is a request for forcible termination. The API does not guarantee the process is already dead at the moment the method returns.

Therefore, the following code is insufficient if the next step depends on the process already having stopped:

~~~java
process.destroyForcibly();
// Do not assume the process has definitely terminated here.
~~~

Wait or check status instead:

~~~java
process.destroyForcibly();
process.waitFor();
System.out.println(process.isAlive()); // false after waitFor completes normally
~~~

If you do not want to wait indefinitely, you can use `waitFor(timeout, unit)` and handle the case where it is still alive. Do not spin in an infinite loop just waiting for `isAlive()` to turn `false`, as that can waste CPU.

## 5. Exit Code and Reading Too Early Errors

The exit code indicates the termination outcome according to the child program's or operating system's convention. Normally, 0 is used to indicate success, though the specific meaning is defined by the child program.

Only read the exit code after the process has terminated:

~~~java
if (!process.waitFor(5, TimeUnit.SECONDS)) {
    process.destroyForcibly();
    process.waitFor();
}

int code = process.exitValue();
~~~

If `exitValue()` is called while the process is still running, Java throws `IllegalThreadStateException`. Do not use the exit code to infer that the process finished successfully without knowing the child program's exit-code contract.

## 6. destroy Does Not Automatically Terminate All Descendant Processes

A `Process` object represents one specific process. Calling `destroy()` or `destroyForcibly()` on that object should not be treated as a guarantee that the entire process tree it spawned will automatically terminate.

Since Java 9, `ProcessHandle` provides APIs to observe and control processes by handle, including:

~~~java
ProcessHandle handle = process.toHandle();
handle.descendants();
handle.destroy();
handle.destroyForcibly();
~~~

`descendants()` returns the descendant processes observable at query time. If the application needs to clean up the whole process tree, it must clearly define the scope of processes to terminate and handle each handle appropriately. The process list can change while the application is processing it, so design for cases where new processes are spawned or existing ones have already exited on their own.

Do not terminate arbitrary system processes by program name or by an unverified PID. Only control processes that the application owns or is authorized to manage.

## 7. Managing stdin, stdout, and stderr

A process can hang even after the application calls `waitFor()` if the two sides do not handle data streams properly.

- `process.getOutputStream()` is the stream writing from the parent process into the child process's stdin.
- `process.getInputStream()` is the stream reading the child process's stdout.
- `process.getErrorStream()` is the stream reading the child process's stderr.

If the child process writes large amounts of data to stdout or stderr while the parent process does not read, the pipe can fill up and the child process blocks on write. Then the parent waits for termination while the child waits for its data to be read.

Solutions depending on requirements:

- Read stdout and stderr concurrently in appropriate tasks.
- Merge stderr into stdout using `redirectErrorStream(true)` if distinguishing the two streams is unnecessary.
- Redirect output to a file or an appropriate destination using `ProcessBuilder.Redirect`.
- If output data is not needed, configure an appropriate redirect rather than leaving an unconsumed pipe.

Closing a process's streams does not replace `destroy()`. Likewise, calling `destroy()` does not replace collecting output if the application needs that content.

## 8. Handling InterruptedException and Cleanup

`waitFor()` and `waitFor(timeout, unit)` can throw `InterruptedException`. When the waiting thread is interrupted, the application needs a cleanup policy and must preserve the interrupt status if not handling the exception further up.

Example:

~~~java
try {
    if (!process.waitFor(3, TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor();
    }
} catch (InterruptedException exception) {
    process.destroyForcibly();
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "Interrupted while waiting for child process",
            exception
    );
}
~~~

In production code, consider a bounded wait even after a forcible request, log the PID/exit code appropriately, and close streams. If cleanup must be guaranteed across all branches, place termination logic in `finally` or a process lifecycle management abstraction.

Do not swallow `InterruptedException` and keep waiting as if nothing happened. Doing so loses the application's task cancellation signal.

## 9. Runnable Example with Java 17+

Create file **ProcessTerminationDemo.java**:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public class ProcessTerminationDemo {
    private static Process startChild() throws IOException {
        String executable = Path.of(
                System.getProperty("java.home"),
                "bin",
                isWindows() ? "java.exe" : "java"
        ).toString();

        return new ProcessBuilder(
                executable,
                "-cp",
                System.getProperty("java.class.path"),
                ProcessTerminationDemo.class.getName(),
                "child"
        ).start();
    }

    private static boolean isWindows() {
        return System.getProperty("os.name")
                .toLowerCase()
                .contains("win");
    }

    private static void stopWithFallback(Process process)
            throws InterruptedException {

        process.destroy();

        if (!process.waitFor(3, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 0 && args[0].equals("child")) {
            while (true) {
                Thread.sleep(1_000);
            }
        }

        Process requested = startChild();
        stopWithFallback(requested);
        System.out.println("destroy(): child exited");

        Process forced = startChild();
        forced.destroyForcibly();
        forced.waitFor();
        System.out.println("destroyForcibly(): child exited");
    }
}
~~~

Compile and run:

~~~bash
javac ProcessTerminationDemo.java
java ProcessTerminationDemo
~~~

Stdout output:

~~~text
destroy(): child exited
destroyForcibly(): child exited
~~~

The example creates two continuously running child processes. For the first process, the program requests termination with `destroy()`, waits up to three seconds, and only uses `destroyForcibly()` if needed. For the second process, the program immediately requests forcible termination and still calls `waitFor()` to confirm the process has terminated.

The output does not print the exit code because the exit code of a terminated process can vary across operating systems and how the implementation carries out the termination request.

## 10. Common Mistakes

**Assuming destroy is always a graceful termination**

How the request is executed by the operating system depends on the implementation. Do not rely on `destroy()` as a guarantee that the process will complete all cleanup steps.

**Assuming destroyForcibly terminates immediately**

The method can return before the process has actually exited. Use `waitFor()` or check status afterward.

**Calling exitValue while the process is still alive**

This call throws `IllegalThreadStateException`. Wait for the process to terminate before reading the exit code.

**Waiting indefinitely without a timeout policy**

If the process does not respond to the termination request, the application can hang. Use `waitFor(timeout, unit)` and then decide whether forcible termination is needed.

**Assuming destroy stops the entire process tree**

`Process` represents one specific process. If you need to manage descendant processes, use `ProcessHandle` and clearly define the cleanup scope.

**Not reading stdout or stderr**

Full pipes can cause the child process to block. Collect output or redirect as needed before waiting on the process.

**Ignoring InterruptedException**

Clean up the process according to application policy and restore the interrupt flag or propagate the exception to the caller.

## 11. Process Termination Checklist

- Identify which processes fall under the application's management.
- Stop sending new work and complete the stdin protocol if needed.
- Call `destroy()` to request termination.
- Use `waitFor(timeout, unit)` to bound the wait time.
- If still running, call `destroyForcibly()` and wait to confirm termination.
- Only read `exitValue()` after the process has stopped.
- Handle stdout/stderr to prevent full pipes.
- Clean up streams and handle `InterruptedException`.
- Use `ProcessHandle` if business requirements need management of descendant processes.

`destroy()` and `destroyForcibly()` are two levels of child process termination requests. A safe design must combine termination requests, timeouts, confirmation via `waitFor()`, exit code handling, and resource cleanup aligned with the process lifecycle.

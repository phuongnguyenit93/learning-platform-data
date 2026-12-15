# Closing a Scope and Guaranteeing Child Tasks Have Terminated

A StructuredTaskScope does not merely group concurrently running tasks together. It also binds the lifetime of child tasks to the parent task: when the scope closes, the scope owner thread must wait until every child thread created by the scope has genuinely terminated.

In JDK 26, this API belongs to JEP 525 – Structured Concurrency (Sixth Preview). A key part of this lesson is distinguishing join() from close(): join() waits for results according to the scope's policy; close() cancels any still-running tasks and waits for them to finish completely. Use try-with-resources to guarantee close() is called even if result processing throws an exception.

## 1. API Version and Preview Status

Structured Concurrency in JDK 26 remains a preview API. The main API lives in java.util.concurrent.StructuredTaskScope, with open(), fork(), join(), and close() operations. By default, each fork() creates a new thread; the default configuration uses virtual threads.

Compile and run the example with JDK 26:

~~~powershell
javac --enable-preview --release 26 -d out src\ScopeCloseDemo.java
java --enable-preview -cp out ScopeCloseDemo
~~~

Preview must be enabled at both compiler and runtime. You cannot use JDK 27 with --release 26 to run JDK 26's preview API; the compiler and runtime must match the release of the preview being tested.

As of 27/11/2026:

| JDK | JEP | Status |
|---|---|---|
| JDK 26 | JEP 525 | Structured Concurrency – Sixth Preview |
| JDK 27 | JEP 533 | Structured Concurrency – Seventh Preview |

JDK 27 is already GA, yet Structured Concurrency remains a preview feature. Several generic types and exceptions of StructuredTaskScope changed between the two releases. The main examples in this article use the JDK 26 API; the final section highlights items to check when upgrading.

## 2. Lifecycle of a Scope

A scope is opened by a thread called the owner thread. Only the owner is allowed to call fork(), join(), and close() on that scope.

~~~text
Owner thread
    |
    | open()
    v
StructuredTaskScope
    |
    +---- fork(task A) ----> Subtask A
    |
    +---- fork(task B) ----> Subtask B
    |
    | join()
    |   Wait for tasks to complete or scope to be cancelled
    v
Handle result / exception
    |
    | exit try block
    v
close()
    |
    +---- Cancel scope if not yet cancelled
    +---- Interrupt unfinished tasks
    +---- Wait for all child threads to terminate
    |
    v
Owner continues running after try block
~~~

Standard usage:

1. Open a scope with StructuredTaskScope.open() inside a try-with-resources block.
2. Call fork() to run subtasks.
3. Call join() to wait for the outcome per the scope's policy.
4. Read results after join() finishes.
5. Upon leaving the try block, Java automatically calls close() and waits for child threads to terminate.

Each scope may only be operated on by its owner thread. Do not pass a scope to a subtask for the subtask to call fork(), join(), or close() on the parent scope. If a subtask needs to spawn its own concurrent work, that subtask can open a nested scope and manage that scope itself.

## 3. Distinguishing join() and close()

The two methods have different responsibilities:

| Method | Responsibility | When It Finishes |
|---|---|---|
| join() | Waits for tasks to complete or until the scope is cancelled; then returns an outcome or throws an exception | Can finish once the scope has been cancelled even if some child threads are still finishing their shutdown |
| close() | Cancels the scope if needed, interrupts unfinished tasks, and waits for all child threads to terminate | Returns only after the threads created by the scope have terminated |

join() is not a thread-stopping command. With the default policy, join() waits for all tasks to succeed or stops waiting when a task fails and the scope is cancelled. With a joiner that picks the first successful result, join() can return as soon as one task succeeds and the remaining tasks are interrupted.

After a scope is cancelled, isCancelled() can return true before child threads actually terminate. Therefore, do not use isCancelled() to conclude that every subtask resource has been released.

close() performs the final waiting phase:

- If the scope has not been cancelled yet, close() cancels the scope.
- Cancellation prevents new child threads from starting and interrupts unfinished tasks.
- close() waits for every thread created by the scope to terminate.
- If the owner is interrupted while close() is waiting, close() keeps waiting until child threads finish and then restores the owner's interrupt status.

This is a fundamental guarantee of structured concurrency: the owner thread never proceeds outside the scope boundary while a child thread of the scope is still running.

## 4. Success Example: Joining Results Then Closing the Scope

The example below calls two independent services to fetch a profile and the number of open orders. Both tasks run concurrently; the owner waits for both via join() before reading results.

~~~java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class ScopeCloseDemo {

    record Profile(String displayName) {}
    record Dashboard(Profile profile, int openOrders) {}

    static Profile fetchProfile() {
        return new Profile("Duke");
    }

    static Integer fetchOpenOrders() {
        return 3;
    }

    static Dashboard loadDashboard()
            throws InterruptedException,
                   StructuredTaskScope.FailedException {

        try (var scope = StructuredTaskScope.open()) {
            Subtask<Profile> profile =
                    scope.fork(ScopeCloseDemo::fetchProfile);

            Subtask<Integer> orders =
                    scope.fork(ScopeCloseDemo::fetchOpenOrders);

            // Wait for tasks to finish per default policy.
            scope.join();

            // Read results only after joining.
            return new Dashboard(profile.get(), orders.get());
        }
        // close() is called automatically before loadDashboard() returns.
    }

    public static void main(String[] args) throws Exception {
        Dashboard dashboard = loadDashboard();
        System.out.println(dashboard);
    }
}
~~~

With StructuredTaskScope.open() in JDK 26, the default policy waits for all tasks to succeed or cancels the scope when a task fails. If all succeed, join() completes normally; Subtask.get() can be called to retrieve results.

When the try block ends, close() is still invoked. In the case where all tasks already finished, there are no tasks left to interrupt or wait for. The owner proceeds only after scope closing finishes.

Do not call Subtask.get() before join(). A subtask's result may only be read by the owner after joining and when the subtask has completed successfully. If the subtask failed or the scope was cancelled before producing a result, that handle must not be treated as a valid result.

## 5. When a Task Fails, close Still Waits for Remaining Tasks

With the default policy, when a subtask fails, the scope is cancelled and unfinished subtasks are interrupted. join() throws StructuredTaskScope.FailedException, whose cause is the failed task's exception.

The point to remember is that join() can report the failure before the remaining task finishes shutting down. Afterward, try-with-resources calls close(), and close() waits until the remaining thread genuinely terminates.

~~~java
import java.io.IOException;
import java.util.concurrent.StructuredTaskScope;

public class ScopeFailureCloseDemo {

    static String fetchProfile() {
        return "profile";
    }

    static String fetchOrders() throws IOException {
        throw new IOException("Order service unavailable");
    }

    static void load() throws InterruptedException {
        try (var scope = StructuredTaskScope.open()) {
            scope.fork(ScopeFailureCloseDemo::fetchProfile);
            scope.fork(ScopeFailureCloseDemo::fetchOrders);

            scope.join();
        } catch (StructuredTaskScope.FailedException failure) {
            Throwable cause = failure.getCause();
            System.err.println("Subtask failed: " + cause);
        }
        // By the time catch is reached, scope's close() has finished.
    }

    public static void main(String[] args) throws Exception {
        load();
    }
}
~~~

In this example, fetchOrders() throws IOException. The default Joiner cancels the scope upon detecting the error and join() throws FailedException. Upon leaving the try block, close() interrupts the unfinished task and waits for that thread to terminate before execution enters catch.

Do not catch FailedException inside the try block and continue using results of cancelled subtasks. Handle the outcome after the scope closes, or only read results of subtasks that completed successfully after join() according to the chosen policy.

## 6. Cancelling a Task Does Not Mean the Thread Has Terminated

Cancelling a scope sends an interrupt signal to threads running subtasks. Java does not forcibly kill threads immediately. Child tasks must cooperate with the interrupt mechanism and exit early upon receiving a cancellation request.

A task executing a long CPU loop should check interrupt status periodically:

~~~java
static long calculate() throws InterruptedException {
    long result = 0;

    for (int i = 0; i < 1_000_000_000; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Subtask cancelled");
        }

        result += i;
    }

    return result;
}
~~~

With blocking APIs that can throw InterruptedException, terminate the task upon receiving interruption. If you need to pass the exception up to the caller, let the exception propagate. If you catch the exception and cannot propagate it, restore the interrupt status with Thread.currentThread().interrupt() and exit the task.

~~~java
static String readRemoteData() throws InterruptedException {
    try {
        return interruptibleRemoteRead();
    } catch (InterruptedException exception) {
        Thread.currentThread().interrupt();
        throw exception;
    }
}
~~~

Do not write code that ignores interruption:

~~~java
// Avoid: task keeps running after the scope requested cancellation.
try {
    blockingOperation();
} catch (InterruptedException ignored) {
    // Keep processing as if no cancellation request occurred.
}
~~~

If a subtask ignores interrupts, gets stuck in a non-interruptible operation, or waits on a resource that is never released, close() can wait indefinitely. StructuredTaskScope guarantees the owner does not leave the scope while child threads are still running; it provides no mechanism to forcibly kill threads.

Therefore, subtasks need to:

- Use blocking operations capable of responding to interruption when appropriate.
- Check interrupt status in long computation loops.
- Close files, streams, sockets, and local resources in finally or try-with-resources.
- Never swallow InterruptedException and continue working.
- Set timeouts for I/O or external dependencies when supported by the API.

## 7. When the Owner Is Interrupted During join

join() throws InterruptedException if the owner is interrupted before or while waiting. When this exception is thrown, the owner's interrupt status is cleared per Java's rules.

If join() is inside a try-with-resources block, control exits the block and close() is still called. close() cancels the scope if not already cancelled, interrupts unfinished tasks, and waits for them to stop. If the owner is interrupted again while close() is waiting, close() keeps waiting and sets the interrupt status again before returning.

Example of handling interruption at the calling layer:

~~~java
static void runConcurrentWork() {
    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> performTaskA());
        scope.fork(() -> performTaskB());

        scope.join();

    } catch (InterruptedException exception) {
        // close() has already been called before entering catch.
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
                "Concurrent work interrupted", exception);

    } catch (StructuredTaskScope.FailedException exception) {
        throw new IllegalStateException(
                "A subtask failed", exception.getCause());
    }
}
~~~

This code preserves the interrupt status after handling the exception at the application layer. If the current method can declare throws InterruptedException, it is usually better to propagate the exception rather than converting it to an unchecked exception. The choice depends on the contract of the API being written.

Do not use Thread.interrupted() to check status if you do not want to clear the interrupt flag. In a task that needs periodic checks while keeping the status, use Thread.currentThread().isInterrupted().

## 8. Closing a Scope Without Calling join

After calling fork(), the owner must call join() to obtain the outcome before closing the scope. If the owner exits the try block without ever calling join(), close() still cancels the scope and waits for child threads to finish, then throws IllegalStateException.

Incorrect example:

~~~java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> performTask());

    // Wrong: exiting scope after fork without calling join().
}
~~~

Do not rely on the fact that a task might finish very quickly to skip join(). This rule is part of the API contract: the owner needs to perform the outcome-retrieval step after forking. If processing before join throws an exception, try-with-resources still closes the scope; the exception from close() due to missing join may be recorded as a suppressed exception if a primary exception already came from the try body.

Lifecycle rules to obey:

| Rule | Meaning |
|---|---|
| fork() before join() | Do not fork further after the owner has joined |
| join() after fork | Must be called to obtain the subtasks' outcome |
| close() by owner | Another thread must not close the scope on behalf of the owner |
| Close in nested order | Inner scopes must close before outer scopes |
| try-with-resources | Ensures close is called whether the block exits normally or via exception |

If a scope is nested inside another scope, use try-with-resources at the proper level. Inner scopes must close before outer scopes. Closing an outer scope while an inner nested scope is still open can cause StructureViolationException once the structure closes.

## 9. Using a Timeout Yet Still Waiting for Child Threads to Finish

JDK 26 allows configuring a timeout when opening a scope. The timeout begins counting from the moment the scope opens. If it expires before or during join(), the scope is cancelled and unfinished tasks are interrupted.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

static List<String> fetchBoth() throws Exception {
    Duration timeout = Duration.ofSeconds(3);

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
            config -> config.withTimeout(timeout))) {

        scope.fork(() -> fetchFromPrimary());
        scope.fork(() -> fetchFromReplica());

        return scope.join();
    }
}
~~~

With the allSuccessfulOrThrow() joiner, join() returns a list of results when all subtasks succeed. If there is a failure or timeout per the joiner policy, join() throws the corresponding exception. When the try block ends, close() still waits for the interrupted threads to finish.

A timeout is not a command that kills threads at the exact moment it expires. It triggers scope cancellation and sends interrupts. If a task does not respond to interruption, close() still has to wait and may extend past the configured timeout. To bound actual completion time, I/O operations and loops inside tasks must also have suitable timeout or cancellation mechanisms.

## 10. Testing That close Actually Waits for Child Tasks

You can verify this using a joiner that returns on the first successful task. The remaining task is cancelled but needs some time to run finally and exit. After the try block closes the scope, the owner verifies that cleanup ran.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.atomic.AtomicBoolean;

public class ScopeCloseWaitCheck {

    public static void main(String[] args) throws Exception {
        CountDownLatch slowStarted = new CountDownLatch(1);
        AtomicBoolean slowExited = new AtomicBoolean();

        try (var scope = StructuredTaskScope.open(
                StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {

            scope.fork(() -> {
                slowStarted.await();
                return "fast";
            });

            scope.fork(() -> {
                slowStarted.countDown();

                try {
                    // Wait indefinitely until the scope interrupts this task.
                    new CountDownLatch(1).await();
                    return "slow";
                } finally {
                    slowExited.set(true);
                }
            });

            String result = scope.join();

            if (!"fast".equals(result)) {
                throw new AssertionError("Unexpected result: " + result);
            }

            // join() may return after the slow task is interrupted,
            // yet before that thread finishes cleanup.
        }

        // This line runs only after close() has waited for the child thread to finish.
        if (!slowExited.get()) {
            throw new AssertionError("Subtask cleanup did not finish");
        }

        System.out.println("PASS: close waited for child termination");
    }
}
~~~

slowStarted ensures the slow task has started before the fast task returns. When anySuccessfulOrThrow() receives a successful result, the scope cancels the remaining task. The slow task receives the interruption, exits await(), and runs finally.

join() may return before the slow thread terminates. close() in try-with-resources waits for that thread to terminate. Consequently, after execution exits the try block, slowExited must be true.

This test verifies the completion condition of close() through the task's cleanup state. Do not inspect thread names, monitors, stack traces, or internal JDK fields; those are not part of StructuredTaskScope's public contract.

## 11. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| close() throws IllegalStateException | Owner forked but never called join() | Call join() after the forking phase to obtain the outcome |
| Owner keeps waiting after scope is cancelled | Child task has not finished or ignores interrupts | Fix task to respond to interrupts and release resources |
| join() returns while a child thread is still cleaning up | Joiner cancelled scope and returned outcome before interrupted thread terminated | Let try-with-resources call close(); do not leave resource scope before close |
| Subtask.get() throws IllegalStateException | Read result before join or subtask did not succeed | Read only after join and confirm subtask succeeded per policy |
| fork() fails after join | Attempting to add a task after the join phase | Fork all necessary work before joining |
| close() waits a very long time after timeout | Timeout only sends cancellation; task does not respond to interruption | Set I/O timeouts, check interrupts, and close resources in finally |
| join() throws InterruptedException | Owner was interrupted while waiting | Let try-with-resources close scope; propagate or restore interrupt status in caller |
| WrongThreadException | A thread other than owner called fork, join, or close | Only the owner manages the scope lifecycle |
| StructureViolationException | Scope closed out of order relative to nested scope or scoped value binding | Close scopes in nested structure and proper order |

## 12. Differences When Upgrading to JDK 27

JDK 27 continues Structured Concurrency in JEP 533 – Seventh Preview. The core rule of close() remains cancelling the scope if needed, interrupting unfinished subtasks, and waiting for all child threads to terminate. The rule that the owner must call join() after forking is also preserved.

However, the API and exception types of join() changed:

| Aspect | JDK 26 – JEP 525 | JDK 27 – JEP 533 |
|---|---|---|
| Status | Sixth Preview | Seventh Preview |
| Scope type | StructuredTaskScope<T, R> | StructuredTaskScope<T, R, R_X extends Throwable> |
| Default failure | StructuredTaskScope.FailedException | ExecutionException |
| Cause of subtask error | Exception from the failed subtask | Exception from the failed subtask |
| Timeout | StructuredTaskScope.TimeoutException per Joiner | CancelledByTimeoutException as cause of timeout outcome |
| Opening scope with timeout | open(joiner, configOperator) | Adds open(configOperator) for the default policy |
| Closing scope | Cancel, interrupt unfinished tasks, wait for all threads to finish | Same closing and waiting guarantee |

Do not copy JDK 26 exception-handling code verbatim to JDK 27. When upgrading, use the JDK 27 compiler/runtime, enable JDK 27 preview, and verify the new exception types in StructuredTaskScope and the corresponding Joiner.

Older examples from earlier previews may use dedicated policy classes like ShutdownOnFailure or ShutdownOnSuccess. The JDK 26 API uses Joiner to represent policies. Follow the Javadoc of the exact release rather than mixing examples from multiple previews.

## 13. Hands-On Exercises

Perform on JDK 26 with preview enabled and record the results:

1. Open a scope, fork two tasks returning two different data types, call join(), and retrieve results with Subtask.get().
2. Have one task throw an exception. Confirm the default joiner cancels the scope, join() throws FailedException, and the cause is the original exception.
3. Make the remaining task wait on an interruptible operation. Confirm close() sends an interrupt and waits for the task to finish running finally.
4. Use Joiner.anySuccessfulOrThrow() so one task succeeds early. Observe join() returning a result before the cancelled task finishes cleanup; confirm cleanup finished after the try block.
5. Try exiting the try block after fork() without calling join(). Confirm close() still stops and waits for the task, then reports IllegalStateException.
6. Interrupt the owner during join(). Verify close() still waits for child threads to finish and handle the interrupt status in the calling layer.
7. Configure a timeout with withTimeout(). Confirm the timeout triggers scope cancellation, while close() still waits for child tasks to respond to interruption.
8. Create a nested scope inside a child task. Ensure the inner scope closes before the child task ends and the outer scope closes afterward.
9. Rerun the tests on JDK 27 with JEP 533, updating ExecutionException handling and timeout exception types.

**Completion Criteria:** able to explain the difference between join() and close(); understand why close() is the boundary guaranteeing child threads have terminated; use try-with-resources and call join in the right order; handle failure, timeout, and interruption; write subtasks that cooperate with cancellation; test cleanup completion before the owner continues; identify API differences between JDK 26 and JDK 27.

## 14. Official References

- [JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525) — status and goals of Structured Concurrency in JDK 26.
- [Java 26 StructuredTaskScope API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — open(), fork(), join(), close(), cancellation, timeout, and owner thread rules.
- [Java 26 Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html) — sequence of opening scope, forking, joining, and closing.
- [Java 26 Preview API List](https://docs.oracle.com/en/java/javase/26/docs/api/preview-list.html) — confirms StructuredTaskScope and related types are preview APIs.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — changes in JDK 27.
- [Java 27 StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — API, exceptions, and close guarantees in JDK 27.
- [Java 27 Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — using the API in JDK 27.

The Javadoc of the target JDK is the canonical source for determining exceptions, scope-closing rules, and thread guarantees. Structured Concurrency remains a preview feature in JDK 26 and JDK 27; verify the API before every upgrade.

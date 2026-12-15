# Launching Subtasks, Waiting for Completion, and Retrieving Results Under the Scope Contract

## 1. Scope and API Milestone Used

Within the **Structured Concurrency** chapter of the `JAVA_VERSION_JAVA22` module, this article focuses on the cycle of opening a scope, launching subtasks, waiting for results, and closing the scope. This knowledge is useful when a request needs to perform multiple related tasks, such as loading a profile and counting notifications to build a user page.

Java 22 provides Structured Concurrency as its second preview via JEP 462. In **JDK 27**, this API is still in preview, in its seventh round via JEP 533. Because we only rely on knowledge that remains applicable, the code in this article uses the **JDK 27 API**; do not assume Java 22 preview code can be kept unchanged on modern JDKs. [Oracle: Structured Concurrency in Java 22](https://docs.oracle.com/en/java/javase/22/core/structured-concurrency.html), [Oracle: Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).

To run the `PageDemo.java` example in section 3, use JDK 27 and enable preview at both compilation and execution:

```powershell
javac --enable-preview --release 27 PageDemo.java
java --enable-preview PageDemo
```

Or run directly from source:

```powershell
java --enable-preview --source 27 PageDemo.java
```

Preview features are not yet a permanent API contract. When upgrading the JDK, always check the target version's documentation. [Oracle: Preview Language and VM Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html).

## 2. Three Operations Serving Three Responsibilities

| Operation | Responsibility in the Program |
| --- | --- |
| `fork(...)` | Launches a subtask and returns a `Subtask<T>` handle |
| `join()` | Waits for the overall outcome according to the scope's policy |
| `Subtask.get()` | Reads the successful value after joining per contract |

Open the scope with `StructuredTaskScope.open()` inside `try`-with-resources. Under the default configuration, each subtask runs on a virtual thread. After forking tasks, the owner calls `join()`, processes the outcome, and lets `close()` close the scope. [Oracle: Using Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

An easy-to-verify sequence when reading code is:

```text
Open scope
    → fork task A
    → fork task B
    → join according to policy
    → read or handle outcome
    → close before leaving scope
```

The key question to settle before writing code is **the sufficient condition for the parent task to succeed**. If the user page requires both profile and notification count, missing either means the page is incomplete. If only data from one of two replicas is needed, the success condition will differ.

## 3. Complete Example: Combining Two Results of Different Types

Save the following content to `PageDemo.java`. The two functions using `Thread.sleep` only simulate service wait times; the example makes no network calls.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class PageDemo {
    record User(long id, String name) {}
    record Page(User user, int unreadCount) {}

    static User findUser(long userId) throws InterruptedException {
        if (userId <= 0) {
            throw new IllegalArgumentException("userId must be positive");
        }
        Thread.sleep(100);
        return new User(userId, "Lan");
    }

    static int countUnread(long userId) throws InterruptedException {
        Thread.sleep(180);
        return 3;
    }

    static Page loadPage(long userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            Subtask<User> user = scope.fork(() -> findUser(userId));
            Subtask<Integer> unread = scope.fork(() -> countUnread(userId));

            scope.join();

            return new Page(user.get(), unread.get());
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        System.out.println(loadPage(42));
    }
}
```

Expected output:

```text
Page[user=User[id=42, name=Lan], unreadCount=3]
```

With the JDK 27 default policy, `join()` returns `null` when all tasks succeed. One task failing causes the scope to cancel the remaining work and join throws `ExecutionException`. The line constructing `Page` runs only when both results succeed. [JDK 27 Javadoc: StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

Both `fork` calls appear before `join`, so the tasks have the opportunity to run concurrently. Declaration order does not guarantee completion order. If `loadPage(42)` is replaced with `loadPage(-1)`, the page will not be constructed; you should not assert how far the unread-count task had progressed at the moment of cancellation.

Even `return new Page(...)` does not skip closing resources: `try`-with-resources still executes `close()` before the method actually returns to the caller. [JLS 27, §14.20.3](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.20.3).

## 4. A Handle Is Not a Value, and `get()` Is Not a Waiting Step

With the declaration:

```java
Subtask<User> user = scope.fork(() -> findUser(userId));
```

`user` is a handle to a task returning `User`; it is not yet the profile object to display. In owner code, you must join before using `get()` or `exception()`. `get()` only returns a successful result; calling it too early or on a non-successful task causes `IllegalStateException`. A successful result may still be `null`. [Javadoc: Subtask](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

Do not wait like this:

```java
Subtask<User> user = scope.fork(() -> findUser(userId));
User result = user.get(); // Wrong: owner has not joined yet.
```

Even if the task runs very fast and already has state `SUCCESS`, the owner must still follow the join step. Checking state or adding `Thread.sleep` in the owner does not replace this step.

The method name is easily confused with `Future.get()`: that method can block to wait for a result. With `Subtask`, use `scope.join()` as the group synchronization step, then read the ready outcomes. [Javadoc: Future.get](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html#get()).

In this article, all outcome reads are performed directly in the owner after joining. The callback mechanism of a custom `Joiner` has its own access context and is not the usage pattern illustrated here.

## 5. Check State Before Choosing an Accessor Method

`Subtask` has three states:

| State | Meaning | Appropriate Access After Join |
| --- | --- | --- |
| `SUCCESS` | Task completed successfully | `get()` |
| `FAILED` | Task failed with an exception or error | `exception()` |
| `UNAVAILABLE` | No usable outcome yet; may be incomplete or related to scope cancellation | Do not call either method above to fetch an outcome |

`UNAVAILABLE` can also appear if a task is forked after the scope has been cancelled, or completes after cancellation time. It is not proof that the thread is still running; after the scope closes, the handle is not required to transition to `SUCCESS` or `FAILED`. [Javadoc: Subtask.State](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html).

In the `loadPage` example, the default policy already guarantees both succeeded when join returns normally, so both `get()` calls can be invoked directly. With policies that allow errors or early stopping, re-check that condition. **Join returning normally carries meaning according to the policy; it does not automatically imply every handle can be read with `get()`.**

## 6. Policy Defines the Contract of `join()`

JDK 27 uses `Joiner` to describe how outcomes are combined and the cancellation condition:

| Scope Opening or Joiner Choice | Outcome When Join Succeeds | When a Task Fails |
| --- | --- | --- |
| `StructuredTaskScope.open()` | `null`; keep handles to read individual values | One error cancels the scope and join throws `ExecutionException` |
| `Joiner.<T>allSuccessfulOrThrow()` | `List<T>` in fork order | One error causes join to throw `ExecutionException` |
| `Joiner.<T>anySuccessfulOrThrow()` | One successful value | Fails only if no task succeeds |
| `Joiner.<T>allUntil(predicate)` | List of handles to process manually | Task failure does not automatically cause join to throw an exception |

`anySuccessfulOrThrow()` cancels the scope when a task succeeds. `allUntil` cancels when the predicate returns `true`; it can also return the list of handles on timeout. Each scope needs a new joiner. [JDK 27 Javadoc: Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html).

### 6.1. Collecting Results of the Same Type

If you want a list of labels from multiple tasks, you can let the joiner return the result directly. Place the following method in `PageDemo`, and add imports for `java.util.List` and `java.util.concurrent.StructuredTaskScope.Joiner`:

```java
static List<String> loadLabels()
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allSuccessfulOrThrow())) {
        scope.fork(() -> {
            Thread.sleep(100);
            return "Ho so";
        });
        scope.fork(() -> "Thong bao");

        return scope.join();
    }
}
```

The result is `[Ho so, Thong bao]`. This order reflects fork order, even though the second task may finish earlier. You do not need to manually build a list of handles just to collect the same result type.

### 6.2. Accepting Mixed Outcomes

To observe both successes and failures, add the following imports to `PageDemo` if not already present:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.StructuredTaskScope.Joiner;
```

Then add the method:

```java
static void inspectBoth() throws InterruptedException {
    Callable<String> failingTask = () -> {
        throw new IllegalStateException("Khong doc duoc thong bao");
    };

    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allUntil(task -> false))) {
        scope.fork(() -> "Da doc ho so");
        scope.fork(failingTask);

        var tasks = scope.join();

        for (var task : tasks) {
            switch (task.state()) {
                case SUCCESS -> System.out.println(task.get());
                case FAILED -> System.out.println(task.exception().getMessage());
                case UNAVAILABLE -> System.out.println("Khong co outcome");
            }
        }
    }
}
```

Expected output when calling `inspectBoth()`:

```text
Da doc ho so
Khong doc duoc thong bao
```

The predicate always returns `false` and the example configures no timeout, so both tasks are awaited for processing. The `FAILED` branch is an intentional outcome of the example. The `UNAVAILABLE` branch clearly expresses how to handle it if cancellation conditions or timeouts are added later.

From the two implementations above, outcome-reading code must match the policy: `loadPage` requires complete data, whereas `inspectBoth` intentionally accepts mixed results.

## 7. `join()` and `close()` Guarantee Different Things

`join()` may finish because the policy already has an outcome, while a cancelled task's thread has not yet stopped. `close()` cancels remaining work and waits for every thread started by the scope to finish. Thus, exiting the `try` block is the thread lifecycle boundary, even when join throws an exception. [Oracle: Scope Lifecycle and Cancellation](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

Consider a two-task scenario: A reports an error, while B is cleaning up resources after being interrupted. The default policy has already determined failure from A; exiting the method still has to wait for B to stop. That is why early failure detection does not mean the method returns instantaneously.

Subtasks must cooperate with interruption. Operations like `Thread.sleep` can throw `InterruptedException`; long computational loops should check interrupt status appropriately. Do not swallow the signal and continue working indefinitely. [Javadoc: Thread and Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html#interrupt()).

A scope manages task lifecycles; it does not undo an email already sent or a committed record. When using tasks with side effects, the application still needs transactions or business compensation logic.

## 8. Distinguishing Task Failure, Owner Interruption, and API Misuse

In the JDK 27 default example:

| Situation | How to Handle in the Application |
| --- | --- |
| Subtask throws an error | Handle `ExecutionException`, inspect `getCause()` |
| Owner is interrupted while joining | Propagate `InterruptedException`, or restore interrupt status if caught |
| Calling `get()` at the wrong time or state | Fix synchronization order and outcome-reading logic |

`ExecutionException` wraps errors from asynchronous work; `getCause()` gives access to the underlying cause. Do not log it as if it were always a thread-creation error or an error of the owner itself. [Javadoc: ExecutionException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutionException.html).

Example of a method at a display boundary, placed additionally in `PageDemo`:

```java
static void printPage(long userId) {
    try {
        System.out.println(loadPage(userId));
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        System.err.println("Da dung cho trang nguoi dung");
    } catch (ExecutionException e) {
        System.err.println("Khong tao duoc trang: " + e.getCause());
    }
}
```

`loadPage` has already closed the scope before these `catch` branches run. The example prints to the console for easy observation; in a service layer, the error can be translated into an appropriate domain error.

If a subtask itself throws `InterruptedException`, that is a task failure from the default policy's perspective. Distinguish that case from the owner being interrupted while waiting.

## 9. Timeout Is a Cancellation Condition, Not a Return-Time Guarantee

A timeout can be configured when opening the scope. Add `import java.time.Duration`, then add the following method to `PageDemo`:

```java
static Page loadPageWithTimeout(long userId)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            config -> config.withTimeout(Duration.ofMillis(150)))) {
        Subtask<User> user = scope.fork(() -> findUser(userId));
        Subtask<Integer> unread = scope.fork(() -> countUnread(userId));

        scope.join();
        return new Page(user.get(), unread.get());
    }
}
```

The timeout starts when the scope opens, including preparation and fork time. Expiring before or during join can cause the scope to be cancelled. [Javadoc: Scope Configuration](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html), [Javadoc: Open Scope with Timeout](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

Under the JDK 27 default policy, timeout causes join to throw `ExecutionException` with `StructuredTaskScope.CancelledByTimeoutException` as its cause. When classifying errors, you can check for this cause. [Javadoc: CancelledByTimeoutException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.CancelledByTimeoutException.html).

Do not take `150 ms` as a guarantee of the entire method's maximum duration: `close()` still has to wait for tasks to finish. With real I/O, configure timeouts on the I/O operations and ensure tasks can stop when cancelled.

## 10. Ownership Contract and Operation Ordering

Only the owner calls `fork`, `join`, and `close`; subtasks need their own scope to break work down further. Once forked, you must attempt to join before closing, and do not fork more after joining. Join obtains the outcome once, unless the previous call threw `InterruptedException`.

Violating the contract can cause `WrongThreadException` or `IllegalStateException`. When join is missing, close still cleans up the scope before throwing the error. Thus, a `fork A → join → fork B` sequence needs to be redesigned. [Javadoc: StructuredTaskScope Contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

## 11. Applying the Contract to Result Design

When implementing a task group, decide four points before reading `get()`:

1. Does the parent task need all results, one result, or accept mixed outcomes?
2. Does the chosen policy actually guarantee that condition when join returns normally?
3. If a handle is not in state `SUCCESS`, should the application handle an error or ignore it per business rules?
4. How will still-running tasks stop and release resources when the scope is cancelled?

For the user page in section 3, both profile and notification count are required, so the default policy and reading two `get()` calls after join match each other. If notifications become optional, redesign the outcome and page assembly; merely catching errors and still calling every `get()` will not produce valid fallback data.

The additional examples are standalone methods to place in `PageDemo`; you can call them sequentially from `main` to observe each contract. When integrating into a real application, keep business data as the function's return value and keep the scope within the task-coordination boundary.
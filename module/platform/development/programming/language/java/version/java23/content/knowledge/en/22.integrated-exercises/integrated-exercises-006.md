# Trying Cancellable Task Groups on the JDK 27 Preview API

## Exercise Objectives

In this exercise, you will build an operation that aggregates a user dashboard page. The main operation must concurrently invoke two independent services:

- The profile service, returning `Profile`.
- The permissions service, returning `Permissions`.

The final result is a `Dashboard`, constructed only when both tasks succeed. This exercise helps you:

- Open a `StructuredTaskScope`, fork two subtasks, and join them as a single unit of work.
- Retrieve results after a successful join.
- Handle failure of one subtask and observe cancellation of the sibling subtask.
- Handle interruption of the scope owner thread.
- Ensure the scope is closed and prevent subtasks from outliving the main operation's bounds.
- Compare with using stable `ExecutorService` in modern Java.

## API Status: Seventh Preview in JDK 27

`StructuredTaskScope` belongs to Structured Concurrency, introduced via JEP 428 and evolved across multiple preview rounds. In JDK 27, this feature is in its **seventh preview**, under JEP 533. The API resides in package `java.util.concurrent` and still requires enabling preview at both compile time and runtime.

This is not yet a stable API. Signatures, join policies, cancellation behavior, or API structure may continue to change or be removed in future JDK releases. Do not use examples from older previews as if they were the JDK 27 API contract; this lesson uses the exact JDK 27 API form:

```java
StructuredTaskScope<T, R, R_X>
StructuredTaskScope.open()
scope.fork(callable)
scope.join()
scope.close()
```

Key aspects of the current API:

- `open()` creates a scope owned by the calling thread.
- `fork(Callable)` starts a subtask in its own thread; by default JDK 27 uses virtual threads.
- `join()` waits according to the scope's policy and returns a result or throws an exception.
- `close()` cancels unfinished subtasks and then waits for their threads to terminate.
- Only the owner thread may call `fork`, `join`, and `close`.

## Preparing the JDK 27 Environment

Verify that both compiler and runtime are JDK 27:

```bash
javac --version
java --version
```

Create `StructuredTaskScopeDemo.java` with the source code in the next section. Compile and run with JDK 27:

```bash
mkdir out
javac --enable-preview --release 27 -d out StructuredTaskScopeDemo.java

java --enable-preview -cp out StructuredTaskScopeDemo success
java --enable-preview -cp out StructuredTaskScopeDemo failure
java --enable-preview -cp out StructuredTaskScopeDemo interrupt
```

The two options serve distinct roles:

- `javac --enable-preview --release 27`: allows the JDK 27 compiler to accept preview APIs of release 27 and emit class files bound to that preview.
- `java --enable-preview`: allows the JDK 27 JVM to load and execute class files using preview features.

Enabling preview on only one side is not enough. Class files using preview features of a release are tied to that release; you cannot take JDK 27 preview class files and expect them to run on JDK 28 merely by passing `--enable-preview`. When switching JDKs, recompile with the target JDK and check that release's preview API.

## Problem Statement and Design

Suppose endpoint `GET /users/{id}/dashboard` needs both profile and permissions. The two calls do not depend on each other's results and can run concurrently. However, the page is only meaningful when both results are present.

```mermaid
flowchart TD
    A[Request dashboard] --> B[Open StructuredTaskScope]
    B --> C[Fork loadProfile]
    B --> D[Fork loadPermissions]
    C --> E{Profile result}
    D --> F{Permissions result}
    E --> G[Join]
    F --> G
    G --> H{Both succeeded?}
    H -->|Yes| I[Build Dashboard]
    H -->|No| J[Cancel unfinished sibling]
    I --> K[Close scope]
    J --> K
    K --> L[Return / report error]
```

With the default `StructuredTaskScope.open()`, the join policy waits for all subtasks to succeed or cancels the scope if any subtask fails. If all succeed, `join()` returns `null`; if a subtask fails, `join()` throws `ExecutionException` with the first failing exception as its cause. Unfinished subtasks are interrupted.

## Complete Source Code

```java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class StructuredTaskScopeDemo {

    record Profile(String userId, String displayName) { }

    record Permissions(boolean canRead, boolean canWrite) { }

    record Dashboard(Profile profile, Permissions permissions) { }

    public static void main(String[] args) {
        String mode = args.length == 0 ? "success" : args[0];
        if (!mode.equals("success")
                && !mode.equals("failure")
                && !mode.equals("interrupt")) {
            throw new IllegalArgumentException(
                    "Mode must be success, failure, or interrupt");
        }

        boolean failPermissions = mode.equals("failure");
        boolean slowProfile = mode.equals("failure") || mode.equals("interrupt");
        boolean slowPermissions = mode.equals("interrupt");

        // Used only in this exercise to simulate owner interruption.
        if (mode.equals("interrupt")) {
            Thread owner = Thread.currentThread();
            Thread.ofPlatform().daemon(true).name("owner-interrupter").start(() -> {
                try {
                    Thread.sleep(300);
                } catch (InterruptedException e) {
                    return;
                }
                owner.interrupt();
            });
        }

        try (var scope = StructuredTaskScope.<Object>open()) {
            Subtask<Profile> profileTask = scope.fork(
                    () -> loadProfile("user-42", slowProfile));

            Subtask<Permissions> permissionsTask = scope.fork(
                    () -> loadPermissions("user-42", failPermissions, slowPermissions));

            try {
                // Wait for both subtasks under the default policy.
                scope.join();

                // Only read results after join succeeds.
                Dashboard dashboard = new Dashboard(
                        profileTask.get(),
                        permissionsTask.get());

                System.out.println("SUCCESS: " + dashboard);

            } catch (ExecutionException e) {
                System.out.println("SUBTASK FAILED: " + e.getCause());
                System.out.println("profile state = " + profileTask.state());
                System.out.println("permissions state = " + permissionsTask.state());
                // Scope was already cancelled under the default policy.
                // Exiting the try block invokes close() to await subtasks.
            }

        } catch (InterruptedException e) {
            // close() already ran before catch: scope cancelled and awaited remaining subtasks.
            // Restore interrupt status so callers above can observe it.
            Thread.currentThread().interrupt();
            System.out.println(
                    "OWNER INTERRUPTED: unfinished subtasks were cancelled and awaited.");
        }
    }

    private static Profile loadProfile(String userId, boolean slow)
            throws InterruptedException {
        try {
            Thread.sleep(slow ? 10_000 : 150);
        } catch (InterruptedException e) {
            System.out.println("profile: interrupted; stop work and release resources");
            throw e;
        }

        return new Profile(userId, "Lan");
    }

    private static Permissions loadPermissions(
            String userId, boolean fail, boolean slow)
            throws IOException, InterruptedException {
        try {
            Thread.sleep(slow ? 10_000 : 250);
        } catch (InterruptedException e) {
            System.out.println("permissions: interrupted; stop work and release resources");
            throw e;
        }

        if (fail) {
            throw new IOException("permission service unavailable for " + userId);
        }

        return new Permissions(true, false);
    }
}
```

`Profile` and `Permissions` are distinct record types, so the scope is opened with a common subtask type `Object`. Each `fork` call still preserves its specific result type in `Subtask<Profile>` and `Subtask<Permissions>`.

## Running the Success Scenario

Run:

```bash
java --enable-preview -cp out StructuredTaskScopeDemo success
```

Expected output:

```text
SUCCESS: Dashboard[profile=Profile[userId=user-42, displayName=Lan], permissions=Permissions[canRead=true, canWrite=false]]
```

Both subtasks run concurrently. `scope.join()` returns normally only after both succeed. Only then does the owner call `profileTask.get()` and `permissionsTask.get()` to assemble `Dashboard`.

Do not call `Subtask.get()` before joining. If a subtask is unfinished or unsuccessful, `get()` may throw `IllegalStateException`. If a subtask failed, use `exception()` after joining to inspect the exception of a subtask in state `FAILED`.

## Running the Subtask Failure Scenario

Run:

```bash
java --enable-preview -cp out StructuredTaskScopeDemo failure
```

`loadPermissions` fails after about 250 ms, while `loadProfile` simulates long-running work. Under the default policy, when one subtask fails, the scope is cancelled and the thread running the sibling subtask receives an interrupt.

Output looks like:

```text
SUBTASK FAILED: java.io.IOException: permission service unavailable for user-42
profile state = UNAVAILABLE
permissions state = FAILED
profile: interrupted; stop work and release resources
```

Line ordering may vary because threads execute concurrently. `FAILED` means the subtask failed; `UNAVAILABLE` means no result is available, for instance because the subtask was still running or finished after scope cancellation. Do not call `get()` on an `UNAVAILABLE` subtask.

`ExecutionException.getCause()` holds the original failure from the subtask. In real applications, you can classify the cause into business errors, I/O errors, timeouts, or unexpected errors to map to an appropriate response.

## Running the Owner Interruption Scenario

Run:

```bash
java --enable-preview -cp out StructuredTaskScopeDemo interrupt
```

In this mode, both subtasks simulate long-running work. A helper thread interrupts the owner thread after 300 ms. While the owner is waiting in `scope.join()`, the method throws `InterruptedException`.

Before entering `catch`, Java automatically invokes `scope.close()` via try-with-resources. `close()` cancels the scope if not already cancelled, interrupts unfinished subtasks, and waits for all scope threads to finish. Then `catch` restores the owner's interrupt status with `Thread.currentThread().interrupt()`.

Expected output looks like:

```text
profile: interrupted; stop work and release resources
permissions: interrupted; stop work and release resources
OWNER INTERRUPTED: unfinished subtasks were cancelled and awaited.
```

The order of the two subtask messages may vary. The key observation is that the owner's message appears only after `close()` has finished waiting for the subtasks.

## Role of `close()` and Cancellation Rules

`StructuredTaskScope` is designed for use in try-with-resources. When leaving the block, `close()`:

1. Cancels the scope if it has not already been cancelled.
2. Sends interrupts to threads executing unfinished subtasks.
3. Waits for all threads belonging to the scope to terminate before returning control outside the block.

For this mechanism to work effectively, subtasks must cooperate with interruption:

- Use interruptible APIs or timeouts for I/O and waiting operations.
- When catching `InterruptedException`, clean up resources and rethrow or terminate the task.
- If catching interruption without rethrowing, check the interrupt status and actively stop work.
- Never swallow an interrupt and continue an infinite loop.
- Close sockets, streams, response bodies, or other resources with try-with-resources.

`close()` does not forcibly kill a Java thread. If a subtask calls an uninterruptible API or ignores interruption, `close()` can wait for a very long time or indefinitely. Therefore, cancellation must be designed into the subtask execution code itself, not just the owner code.

After forking subtasks, the owner must call `join()` to obtain the outcome before the scope closes. Do not exit the block immediately after `fork()` without calling `join()`; JDK 27 may throw `IllegalStateException` upon closing if the owner never attempted to join.

## Extension: Cancelling Remaining Subtasks Once One Good Result Arrives

The dashboard problem requires both results and therefore uses the default policy. Another scenario is sending the same query to two replicas and needing only the first successful response. In that case, use `Joiner.anySuccessfulOrThrow()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static String fetchFirstReplica() throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {

        scope.fork(() -> fetchReplica("replica-a"));
        scope.fork(() -> fetchReplica("replica-b"));

        // Returns the result of the first successful subtask.
        // The remaining subtask is cancelled and interrupted.
        return scope.join();
    }
}

static String fetchReplica(String name) throws InterruptedException {
    // Replace with a network call that has a timeout and supports interruption.
    Thread.sleep(name.equals("replica-a") ? 150 : 800);
    return "response from " + name;
}
```

If one replica succeeds, `join()` returns its result and the scope cancels the other subtask. If all replicas fail, `join()` throws `ExecutionException`. `Joiner` is a preview API; use this example only with the JDK 27 compiler/runtime and `--enable-preview`.

## Comparison with Stable `ExecutorService`

When a stable API is needed, you can use `ExecutorService` with `Future`. `ExecutorService` and `Executors.newVirtualThreadPerTaskExecutor()` are stable APIs; the virtual-thread executor has been stable since JDK 21. This approach does not need `--enable-preview`.

```java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static Dashboard loadWithExecutor(String userId)
        throws IOException, InterruptedException {

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<Profile> profileFuture = executor.submit(
                () -> loadProfile(userId, false));

        Future<Permissions> permissionsFuture = executor.submit(
                () -> loadPermissions(userId, false, false));

        try {
            Profile profile = profileFuture.get();
            Permissions permissions = permissionsFuture.get();
            return new Dashboard(profile, permissions);

        } catch (ExecutionException e) {
            // Future does not automatically cancel sibling tasks when one fails.
            profileFuture.cancel(true);
            permissionsFuture.cancel(true);

            Throwable cause = e.getCause();
            if (cause instanceof IOException ioException) {
                throw ioException;
            }
            throw new IllegalStateException("Subtask failed", cause);

        } catch (InterruptedException e) {
            profileFuture.cancel(true);
            permissionsFuture.cancel(true);
            throw e;
        }
    }
}
```

With `ExecutorService`, the developer manually manages `Future` handles, result retrieval order, error policies, and calling `cancel(true)` on remaining tasks. `cancel(true)` requests an interrupt on the thread running the task; the task must still cooperate with interruption. `ExecutorService.close()` performs an orderly shutdown and waits for tasks to finish.

In the snippet above, `get()` is called in order: profile first, then permissions. If permissions fails early while profile takes a long time, the owner still waits on `profileFuture.get()` before seeing the permissions error. This requires extra handling with `ExecutorService`, such as tracking completion order via `ExecutorCompletionService` or custom coordination logic. `StructuredTaskScope` with its default policy expresses parent-child relationships and fail-fast cancellation more directly.

| Criterion | JDK 27 `StructuredTaskScope` | Stable `ExecutorService` |
|---|---|---|
| API status | Seventh preview; requires `--enable-preview`. | Stable; no preview required. |
| Task grouping | Scope establishes parent-child relationships and bounds lifetime to the block. | Must manually manage the group of Futures and executor. |
| Waiting for results | `join()` waits according to a unified policy. | Call `Future.get()`, `invokeAll()`, or `ExecutorCompletionService`. |
| Cancel on failure | Default Joiner cancels the scope when any subtask fails. | Must explicitly call `cancel(true)` on related Futures. |
| Cancel on owner interrupt | `join()` throws `InterruptedException`; `close()` cancels and awaits subtasks. | Catch `InterruptedException`, cancel Futures, and manage shutdown. |
| Observability | `Subtask.State`, scopes, and task relationships support structured observability. | Must manually track Futures, IDs, and state information. |
| Future release compatibility | Preview API may change or be removed. | Stable API, suitable when long-term contracts are needed. |

## Self-Check Exercises

1. Run `success` mode. Explain why `Dashboard` is only constructed after `join()` returns normally.
2. Run `failure` mode. Identify the failing subtask via `ExecutionException.getCause()` and explain why the sibling subtask receives an interrupt.
3. Observe `Subtask.State`: distinguish `SUCCESS`, `FAILED`, and `UNAVAILABLE`. Why must you not call `get()` when the state is `UNAVAILABLE`?
4. Run `interrupt` mode. Trace the execution order of `join()`, `close()`, and `catch (InterruptedException)` in try-with-resources.
5. Temporarily modify `loadProfile` to ignore interruption. Observe why `close()` stalls; then restore controlled stopping.
6. Run the `anySuccessfulOrThrow()` variant. Explain why the remaining subtask is cancelled as soon as one result succeeds.
7. Port the problem to `ExecutorService`. List the cancellation, joining, and lifecycle management steps you must write yourself.
8. Compile the same source with JDK 27 without `--enable-preview`. Note the compiler error and explain why the runtime also requires preview to be enabled.

## Expected Results

| Scenario | Observable behavior |
|---|---|
| `success` | Both subtasks finish; `join()` succeeds; owner retrieves both results and builds `Dashboard`. |
| `failure` | One subtask throws `IOException`; `join()` throws `ExecutionException`; scope cancels unfinished subtask; `close()` waits for them to finish. |
| `interrupt` | Owner is interrupted during join; `join()` throws `InterruptedException`; `close()` cancels and awaits subtasks; code restores interrupt status. |
| `anySuccessfulOrThrow()` | First successful subtask determines the result; remaining subtask is interrupted; if all fail, `join()` throws `ExecutionException`. |

Timing and log ordering may vary across runs because threads execute concurrently. What matters is the completion and cancellation relationships, not a fixed log order.

## Notes When Using Preview APIs

- JDK 27 marks `StructuredTaskScope`, `Joiner`, `Subtask`, `Subtask.State`, and related APIs as preview.
- Use the exact JDK 27 installation to compile and run class files compiled with JDK 27 preview.
- Do not treat this API as a stable contract for shared libraries or artifacts that must run across multiple releases.
- When upgrading JDKs, re-read the JEP and Javadoc for the new release; you may need to update source code and recompile.
- If production needs stable APIs immediately, use `ExecutorService`/`Future` or appropriate stable concurrency APIs.
- Do not rely on `Thread.sleep()` as a production timeout mechanism. Use I/O client timeouts or appropriate scope timeouts while still ensuring tasks respond to interruption.

## Conclusion

JDK 27's `StructuredTaskScope` treats related subtasks as a single unit of work with a clear lifetime. With the default `open()`, the owner forks two subtasks, calls `join()`, and retrieves results when both succeed; if one task fails, the scope cancels unfinished tasks and `join()` throws `ExecutionException`. If the owner is interrupted, `join()` throws `InterruptedException`; try-with-resources calls `close()` to cancel and await the tasks. This mechanism only completes promptly when subtasks cooperate with interruption. It remains in seventh preview under JEP 533, requiring `--enable-preview` at both compile time and runtime. `ExecutorService` is the stable alternative, though cancellation, result aggregation, and lifecycle management must be coordinated more explicitly by the developer.

## References

- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — seventh preview status in JDK 27.
- [Oracle Java SE 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — opening scopes, forking, joining, error handling, cancellation, and closing.
- [Java SE 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — current API signatures, ownership, join, close, and default policy.
- [Java SE 27 API — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — `allSuccessfulOrThrow`, `awaitAllSuccessfulOrThrow`, `anySuccessfulOrThrow`, and `allUntil` policies.
- [Java SE 27 API — `StructuredTaskScope.Subtask`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html) — retrieving results, exceptions, and subtask state after join.
- [Java SE 27 API — `StructuredTaskScope.Subtask.State`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html) — meanings of `SUCCESS`, `FAILED`, and `UNAVAILABLE`.
- [Oracle Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — enabling preview at compiler/runtime and class-file compatibility limits.
- [Oracle Java SE 27 — `ExecutorService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — submit, Future, cancellation, and stable lifecycle.
- [Oracle Java SE 27 — `Executors`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html) — `newVirtualThreadPerTaskExecutor()` stable since JDK 21.

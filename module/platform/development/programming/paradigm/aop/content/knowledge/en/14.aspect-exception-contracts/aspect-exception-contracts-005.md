# Resource Cleanup When Advice or Target Code Fails in AOP

## 1. Why Is Cleanup Part of the Contract?

In **Aspect-Oriented Programming (AOP)**, a business call may traverse multiple **advices**: before, after-returning, after-throwing, after/finally, and around. An advice may open connections, files, trace spans, locks, resource leases, buffers, transaction contexts, or thread-bound data scopes. Core business code may also open its own resources.

If the call fails at any link in the chain, control flow does not follow the normal path. Acquired resources must be released per the **ownership/lifecycle contract** even when the target throws, an advice throws, or the cleanup step itself fails.

~~~text
Caller
  |
  v
Around A: acquire resource A
  |
  v
Around B: acquire resource B
  |
  v
Before advice -> Target method -> After advice
                     |
                 return / throw
                     |
                     v
                 B cleanup
                     |
                     v
                 A cleanup
                     |
                     v
               Caller result/error
~~~

Five essential invariants:

1. **No leaks:** acquired resources must be released or have ownership explicitly transferred.
2. **No double-release:** do not close twice if the resource does not support it.
3. **Do not close what was never acquired:** failures during acquisition should clean up only what succeeded.
4. **Do not lose the primary exception:** secondary cleanup failures need a place to be recorded, such as suppressed exceptions.
5. **Do not unintentionally alter business semantics:** logging, metrics, or trace cleanup must not arbitrarily alter returns or exceptions.

The goal is not merely writing `finally`, but **precisely defining who owns each resource, how long it lives, which exception the caller sees, and how cleanup failures are preserved**.

This lesson focuses on general basic and advanced AOP. The Java 17 example uses guard functions to simulate advice scopes, without implementing a compiler or bytecode weaving. Specific AOP language rules and advice ordering must be verified against the actual tool.

## 2. Where Can Failures Occur?

| Location | Failure Mode | Cleanup Question |
|---|---|---|
| Before advice | Authorization/validation throws | Are previously acquired resources released? |
| Acquire resource | Opening file/connection fails | Are earlier opened resources cleaned up? |
| Around before `proceed` | Trace/context setup fails | Target never ran; do outer resources have owners? |
| Target/`proceed` | Business exception | Are resources in all nested scopes released? |
| Around after `proceed` | Result conversion / telemetry throws | Target returned, yet caller sees an exception? |
| After-returning | Reporter or metric fails | Does a normal return turn into an error? |
| After-throwing | Logger error | Does it mask the original exception? |
| After/finally | Close/unlock throws | Keep primary error or let cleanup error replace it? |
| Transaction completion | Commit/rollback fails | Can durable outcome be determined? |
| Async completion | Task fails after method returns | Was a resource closed too early? |
| Retry | Multiple `proceed` calls | Should the resource live per attempt or per request? |

One operation can produce **more than one error**. For example, the target throws X, inner resource close throws Y, and outer resource close throws Z. You cannot simply pick the last exception at random; you must define a **primary/secondary policy**.

## 3. One Call, Multiple Scopes, and LIFO Cleanup

With around composition:

~~~text
A(B(Target))
~~~

A acquires resource A first; B acquires resource B second. Upon unwinding, B cleans up first and then A cleans up.

~~~text
open A
  open B
    target
  close B
close A
~~~

This is the **last-in, first-out (LIFO)** model, matching nested `try/finally` or `try-with-resources`.

**Placing `close` after `proceed` is not enough:**

~~~text
resource = acquire()
result = proceed()    // may throw
resource.close()      // skipped when throwing
return result
~~~

Safer pattern:

~~~text
resource = acquire()
try:
    return proceed()
finally:
    resource.close()
~~~

`finally` gets a chance to run on normal return/throw control flow, yet **`close` itself can still throw**, or the process can crash before cleanup. Do not equate "entered `finally`" with "resource release succeeded".

### 3.1. When Both Outer and Inner Advice Throw

Suppose `B.close` throws while `Target` already threw. Outer A must still run cleanup if it has a proper `finally`. If `A.close` also throws, preserve enough information from all errors for diagnostics. Java allows storing secondary errors as **suppressed exceptions**, though hand-written `try/finally` does not do this automatically.

### 3.2. No Universal AOP Application Order

Before/after/around ordering across multiple aspects depends on **precedence**, join point kind, and the engine. Do not infer a fixed outer advice purely from class names, file order, or annotations. This lesson uses `A(B(Target))` to clarify semantics, not to claim it is every weaver's default order.

## 4. Before Advice Can Prevent Inner Advices from Running

A before advice can throw an exception **before `proceed` or the target begins**. In that case, advices nested deeper inside may never have been activated.

~~~text
Outer around: acquire A
  Before security: throw AccessDenied
Outer around: finally close A
Caller receives AccessDenied
~~~

If, before throwing, the before advice acquired a resource itself without a local `finally`, that resource can leak. Do not assume after-returning or after-throwing on a join point will compensate for an error thrown **inside the before advice before the join point runs**; actual semantics depend on structure.

Good design wraps fallible operations in **an around scope with explicit cleanup**, or protects any resource acquired by a before advice locally.

### 4.1. What If Before Advice Has Not Acquired Yet?

Do not close a resource that does not exist yet. If before validation throws before opening a file, `close(file)` makes no sense. If acquisition fails mid-way, the creation code must clean up whatever parts it already owned before throwing.

## 5. After-Returning, After-Throwing, and After/Finally Differ

**After-returning** is suited for recording that an observed join point returned normally. It is **not** guaranteed to run when the target throws, so it is insufficient for cleanup required on all paths.

**After-throwing** observes exceptions escaping the join point; it does **not** clean up on normal return, so it too is insufficient as the sole cleanup mechanism.

**After/finally** generally covers both exit paths per engine semantics, making it suited for work that must run on both success and failure. However, if the finally advice itself throws, it can mask earlier errors unless secondary-error preservation is in place.

**Around** wraps the full continuation and can control the acquire/use/release lifecycle. It can also short-circuit or `proceed` multiple times (depending on the engine); therefore, resource lifetimes must be tested for every flow.

### 5.1. Do Not Equate After-Returning with Operation Success

A business method may return OK while an outer transaction has not yet committed, or a resource `close` may throw afterward. An after-returning attached to the method body does not prove **the entire transaction/operation completed**.

Log distinct milestones—**`business-returned`**, **`resource-closed`**, or **`transaction-committed`**—rather than an ambiguous `SUCCESS` label.

## 6. Java `try/finally`: Guaranteeing Cleanup Calls in Control Flow

~~~java
Lease lease = acquire();
try {
    return execute();
} finally {
    lease.close();
}
~~~

This is an illustrative snippet, not standalone since `Lease`/`acquire`/`execute` are undefined. When `execute` returns or throws normally, `finally` runs before control flow leaves the operation.

**However, if `finally` throws, it can replace the original exception:**

~~~java
try {
    throw new IllegalStateException("core-failed");
} finally {
    throw new IllegalStateException("cleanup-failed");
}
~~~

The caller may see only `cleanup-failed`. `core-failed` does not automatically become suppressed in this `finally` form. That is why you should consider `try-with-resources` or a properly written and tested primary/secondary recording mechanism.

Do not promise `finally` runs under all physical conditions. JVM/process crashes, abrupt termination, system errors, or power loss can cut off cleanup.

## 7. Java `try-with-resources` and `AutoCloseable`

`try-with-resources` calls `close()` on **`AutoCloseable`** resources at block exit. Declared resources are closed in the reverse order of successful initialization.

~~~java
try (Lease lease = acquire()) {
    return execute();
}
~~~

If the body throws X and `close` throws Y:

- **X is the primary exception**.
- **Y is stored in `X.getSuppressed()`**.
- The caller can inspect both without losing the original error.

If the body succeeds yet `close` throws Y:

- The entire operation exits with **Y**, not a normal return.
- Code in the body logging "business returned" may have executed, yet the caller receives no normal result.

If multiple resources are declared and initializing a later resource fails, previously opened resources are closed per `try-with-resources` semantics. If a constructor itself acquires internal native handles and throws before returning the `AutoCloseable` object, the constructor/factory must clean up what it already owns.

### 7.1. Is `AutoCloseable` Always Idempotent?

Never assume so. One resource may allow multiple `close` calls; another may throw or trigger side effects on repeated `close`. Read the implementation's contract and avoid dual ownership.

## 8. Primary, Suppressed, and Cause: Do Not Confuse Them

**Primary exception:** the main error exiting the scope.

**Suppressed exception:** a secondary error attached via `Throwable.addSuppressed`/`getSuppressed`, typically when `close` fails after the body already threw.

**Cause:** the underlying reason an exception wrapper was created, linked via the cause chain—not synonymous with suppressed.

~~~text
IllegalStateException: core-failed
  suppressed:
    IllegalStateException: close-failed
~~~

A `try-with-resources` block with multiple `AutoCloseable`s can hold **multiple suppressed errors**. Do not log only the primary and ignore suppressed errors, as they can signal leaked connections or cleanup failures.

### 8.1. Assumptions to Avoid

- Primary always comes from target: before, around, after, or close can also be primary.
- Throws in `finally` are automatically suppressed: false for plain `try/finally`.
- `close` throwing proves the resource was never cleaned up: you only know `close` reported an error; final state depends on the resource.
- `close` returning normally proves data was durably flushed to a remote system: depends on I/O and durability contracts.

## 9. Runnable Java 17 Example: Six Failure Paths

The following program simulates an advice-like guard, before, target, after-like observation, `Lease.close`, and outer `finally`. It uses plain JDK 17; it is not a bytecode weaver or an AOP toolkit.

Create the file **`AdviceCleanupDemo.java`**:

~~~java
public class AdviceCleanupDemo {
    static final class Lease implements AutoCloseable {
        private final String id;
        private final boolean failClose;

        Lease(String id, boolean failClose) {
            this.id = id;
            this.failClose = failClose;
            System.out.println("resource:open " + id);
        }

        @Override
        public void close() {
            System.out.println("resource:close " + id);
            if (failClose) {
                throw new IllegalStateException("close-failed");
            }
        }
    }

    static String operation(String id, boolean failBefore,
                            boolean failCore, boolean failClose,
                            boolean failAfter) {
        System.out.println("guard:enter");
        try {
            System.out.println("advice:before");
            if (failBefore) {
                throw new IllegalArgumentException("before-failed");
            }

            try (Lease lease = new Lease(id, failClose)) {
                System.out.println("core:execute");
                if (failCore) {
                    throw new IllegalStateException("core-failed");
                }
                System.out.println("advice:observed-core-return");
                if (failAfter) {
                    throw new IllegalStateException("after-failed");
                }
                return "OK";
            }
        } finally {
            System.out.println("guard:finally");
        }
    }

    static void scenario(String id, boolean before, boolean core,
                         boolean close, boolean after) {
        System.out.println("=== " + id + " ===");
        try {
            System.out.println("caller:result " +
                operation(id, before, core, close, after));
        } catch (RuntimeException error) {
            System.out.println("caller:error " + error.getMessage());
            for (Throwable suppressed : error.getSuppressed()) {
                System.out.println("caller:suppressed " + suppressed.getMessage());
            }
        }
    }

    public static void main(String[] args) {
        scenario("success", false, false, false, false);
        scenario("before-fails", true, false, false, false);
        scenario("core-fails", false, true, false, false);
        scenario("core-and-close-fail", false, true, true, false);
        scenario("close-fails", false, false, true, false);
        scenario("after-and-close-fail", false, false, true, true);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AdviceCleanupDemo.java
java AdviceCleanupDemo
~~~

**Verified exact stdout:**

~~~text
=== success ===
guard:enter
advice:before
resource:open success
core:execute
advice:observed-core-return
resource:close success
guard:finally
caller:result OK
=== before-fails ===
guard:enter
advice:before
guard:finally
caller:error before-failed
=== core-fails ===
guard:enter
advice:before
resource:open core-fails
core:execute
resource:close core-fails
guard:finally
caller:error core-failed
=== core-and-close-fail ===
guard:enter
advice:before
resource:open core-and-close-fail
core:execute
resource:close core-and-close-fail
guard:finally
caller:error core-failed
caller:suppressed close-failed
=== close-fails ===
guard:enter
advice:before
resource:open close-fails
core:execute
advice:observed-core-return
resource:close close-fails
guard:finally
caller:error close-failed
=== after-and-close-fail ===
guard:enter
advice:before
resource:open after-and-close-fail
core:execute
advice:observed-core-return
resource:close after-and-close-fail
guard:finally
caller:error after-failed
caller:suppressed close-failed
~~~

### 9.1. Success

The resource is opened, core runs, core-return observation runs, `close` executes, and then outer `finally` runs. The caller receives `OK`.

### 9.2. Before Fails

Before throws **before `Lease` exists**, so there is no open/close. Outer `finally` still runs. If before had acquired a partial resource and then failed, it would still have to clean up that resource, though this demo has no acquisition prior to that error.

### 9.3. Core Fails

Core throws **`core-failed`**; `try-with-resources` still closes and `finally` still runs. Core-return observation does not run.

### 9.4. Core Fails and Close Fails

The core error is primary. The close error is retained in **`getSuppressed()`**, so the caller prints both `core-failed` and `close-failed`.

### 9.5. Core Succeeds Yet Close Fails

The after-like segment observes core returning, yet `close` throws and the caller does not receive `OK`. This shows that **the body returning does not mean the overall operation returned**.

### 9.6. Both After-Like and Close Fail

After-like throws **`after-failed`** before leaving `try-with-resources`. `close` throws next, yet `after-failed` is primary; `close-failed` is suppressed.

**Note:** after-like is Java code placed inside the `try` block for illustration, not an advice implementation with universal semantics across all AOP engines.

## 10. Ownership: Distinguish Owning from Borrowing

The **owner of a resource** is the scope/component ultimately responsible for releasing it. Every resource should have clear ownership rather than every advice holding a reference assuming it has the right to close it.

| Resource | Example Owner | Cleanup |
|---|---|---|
| File opened inside advice | That advice | `try-with-resources` |
| Temporary buffer | Scope that created it | release/recycle if contract requires |
| Trace span opened at boundary | Scope that created span | mark error/end |
| Lock acquired by advice | Advice holding lock | unlock on right thread/scope |
| Transaction context | Transaction boundary | commit/rollback/restore/release |
| Connection passed by caller to target | Caller or agreed owner | Advice only borrows |
| Stream returned to caller | Caller after ownership transfer | Caller closes per API |

**Borrowing a resource does not mean owning it.** If an advice merely receives a connection from an active transaction, closing the connection before the transaction owner finishes can break the operation.

### 10.1. When a Resource Is Returned Outward

If a target returns an `InputStream` for the caller to read afterward, an advice must not open the stream and **close it immediately in `finally` before the caller uses it**, unless the API intentionally returns data already read into memory or another abstraction. The stream's lifetime must outlast caller usage, or ownership must be transferred to the caller.

### 10.2. Ownership Transfer and Close-Once

Transferring ownership needs a precise contract: when transfer succeeds, who closes if transfer fails, and whether the old holder can still use it. A close-once wrapper does not automatically fix races or ambiguous transfer.

## 11. Resource Acquisition Can Fail Partially

Suppose an aspect:

1. Opens connection A.
2. Opens file B.
3. Registers listener C.

If step 2 throws, A must be released. If step 3 throws, both A and B must be cleaned up.

~~~text
acquire A
try:
    acquire B
    try:
        acquire C
        try:
            proceed
        finally:
            release C
    finally:
        release B
finally:
    release A
~~~

This is pseudocode illustrating LIFO, not standalone Java.

Nested `try-with-resources` can close previously initialized `AutoCloseable`s when a later resource declaration fails. However, if a constructor or factory allocates native handles and throws before returning an object, it must clean up those handles inside the acquisition implementation.

## 12. When Resource `close` Also Fails

A cleanup failure has two dimensions:

- **Reliability:** the resource might or might not have been released; alerts/state tracking are needed.
- **Exceptions:** the caller may need to see the failure per the error contract.

### 12.1. Target Already Threw

Prefer keeping the target exception when it is the primary business error, attaching the close failure as secondary/suppressed. `try-with-resources` provides the right structure for `AutoCloseable`.

### 12.2. Target Returned Normally

If `close` is required for the operation to complete, a `close` throw may be the primary error and the caller receives no normal result. For example, flushing a buffer or closing a stream can detect an I/O failure after the body wrote data.

### 12.3. Logger Fails During Cleanup

If a logger's purpose is best-effort observability, exporter failures generally should not accidentally mask business errors. For mandatory auditing, failure may require fail-closed behavior, yet that must be an explicit policy—not an accidental `IOException` from a reporter.

### 12.4. Cleanup Failures Are Not Always Retryable

If `close` commits or flushes work that already happened, retrying the entire business operation when `close` throws can create duplicates. Verify resource state, idempotency, and error recovery semantics.

## 13. Locks and Semaphores: Release Only What Was Acquired

For locks, the resource contract differs from files:

~~~java
lock.lock();
try {
    return proceed();
} finally {
    lock.unlock();
}
~~~

This is an illustrative snippet without `lock`/`proceed` defined. Placing `try` right after `lock.lock` works if `lock()` only returns after acquiring successfully per contract. With `tryLock` returning a boolean or `lockInterruptibly` throwing `InterruptedException`, verify acquisition actually succeeded before unlocking.

For `Semaphore`, **release only acquired permits**. If acquire throws or is interrupted before obtaining a permit and `finally` still releases, permit counts become corrupted.

### 13.1. Thread Affinity

Some locks may only be unlocked by the owning thread. If an advice acquires a resource on thread A while a cleanup callback runs on thread B, it can violate the contract. **Do not move cleanup to another thread** merely by using a future callback without verifying the resource supports it.

## 14. `ThreadLocal` Context: Restore Rather Than Arbitrarily Clearing

A nested advice may store trace/security context in a `ThreadLocal`:

~~~text
Before inner advice: Context = A
Inside inner advice: Context = B
After inner advice: Context must return to A
~~~

If the inner `finally` blindly calls **`remove`** without knowing A existed, it destroys the outer context. For nested scopes, save the previous value and restore it in `finally`.

For a brand-new request scope you created with no prior value, `remove` may be right. Document the difference explicitly.

Never allow context from a previous request to leak into a new request on a reused worker thread. Thread-local state can affect tracing, security, locale, or transactional routing; context cleanup bugs are correctness bugs, not just log noise.

## 15. Retries Alter Resource Lifetimes

Consider:

~~~text
Retry(Resource(Target))
~~~

If `Retry` invokes `proceed` three times, each attempt can enter `Resource` anew, acquiring and closing fresh resources. This fits when each attempt requires an independent transaction or connection scope.

Conversely:

~~~text
Resource(Retry(Target))
~~~

opens one resource and runs multiple attempts within the same scope. This can be wrong if the resource is already in a broken state or the transaction is marked rollback-only.

### 15.1. Idempotency Under Retry

An attempt may produce a side effect and then throw during `close`/`commit`. The caller does not know whether the final outcome succeeded. Retrying without an idempotency key or reconciliation can duplicate orders, payments, or messages.

### 15.2. Errors from Earlier Attempts

If only the final attempt's exception is thrown, cleanup failures from earlier attempts can be lost. Logging/tracing can preserve attempt IDs and secondary diagnostics, or the error contract can aggregate errors—without ever creating a cause/suppressed cycle.

## 16. Async and Cancellation

A naive around advice:

~~~text
resource = open()
try:
    return proceed()  // returns CompletableFuture immediately
finally:
    resource.close()
~~~

If the future is still running and needs that resource, `close` happened **too early**. Resource lifetimes must align with **actual task completion**, not just when the method returns a handle.

Still, do not casually move locks, transactions, or thread-bound contexts into async callbacks: thread affinity and resource manager constraints can make cleanup on another thread invalid.

### 16.1. Cancellation Does Not Mean the Task Has Stopped

A cancel request can arrive while a task is executing or child operations still hold resources. Determine:

- When does the task actually stop using the resource?
- Who is authorized to cancel and release?
- Is release guaranteed to execute exactly once across races between complete/error/cancel?
- Is cleanup blocking?
- Is an interrupt signal needed?
- How are context/correlation IDs propagated?

### 16.2. `InterruptedException`

If code hits `InterruptedException`, usually rethrow when the API permits, or restore the interrupt flag if catching and continuing per policy; do not swallow interruption to mask cancellation. Resource cleanup should still run in `finally` if acquired.

## 17. Reflection and Exception Contracts

A proxy/interceptor using reflection may receive **`InvocationTargetException`** wrapping the target's error. If the handler propagates the wrapper directly, the caller may receive a different exception type than the method contract specifies.

When preserving target errors, unwrap the cause per contract while preserving suppressed exceptions and necessary stack/context. Do not catch `Throwable` and turn everything into a `RuntimeException` without a cause.

**Checked exceptions** also depend on method signatures and invocation APIs; with JDK dynamic proxies, undeclared checked exceptions have specific wrapping rules. Check the interface contract before translating errors.

### 17.1. Critical `Error`s

`finally` usually executes during normal stack unwinding even when an `Error` is thrown, though process termination/crash scenarios offer no guarantees. Do not swallow all `Error`s and pretend resource cleanup makes the program safe to keep running.

## 18. Resource Management and Transactions

A transaction aspect may need to distinguish:

~~~text
begin transaction
try:
    result = proceed()
    commit
    return result
catch:
    rollback if policy permits
    rethrow
finally:
    restore transaction context
    release connection
~~~

Commit, rollback, context restoration, and connection release are **distinct steps**.

- Business throws before commit: rollback may be executed per policy.
- Commit throws: durable outcome may be uncertain; a rollback attempt does not prove rollback succeeded.
- Rollback throws: preserve information about both the business error and the rollback error.
- Releasing the connection throws: caller may see an error after the transaction already finished.
- Logging in `finally` throws: may mask critical errors.

Do not treat `close()` on an arbitrary connection as synonymous with commit/rollback. When a transaction manager has its own state machine, adhere to its API and visibility rules.

### 18.1. Side Effects Outside the Transaction

An email sent, HTTP call made, or event published before the target throws is not automatically undone by a database rollback. Proper resource cleanup **does not provide atomicity for all side effects**. Outbox, idempotency, or compensation must be designed at the business level.

## 19. Reentrancy and Advice Triggering Itself

A logging advice may call `logger.write`. If the pointcut also selects `logger.write`, the system can enter recursion:

~~~text
logging advice
  -> logger.write
      -> logging advice
          -> logger.write
              -> ...
~~~

Avoidance strategies:

- Exclude infrastructure methods from the relevant pointcut.
- Use a properly scoped reentrancy guard if the engine supports it.
- Restore the guard in `finally` even if the logger throws.
- Avoid thread-unsafe global mutable guards.
- Test nested calls, multithreading, and cases where the logger throws.

Legitimate nested advice may still need multiple scopes. Distinguish intentional nested business operations from infinite instrumentation recursion.

## 20. Observability: Measure Cleanup at the Right Layer

Logging only **`finally entered`** does not prove resource release succeeded. Track:

| Event | Meaning |
|---|---|
| `acquire.start` | Started acquiring ownership |
| `acquire.success` | Resource is now owned by the scope |
| `release.attempt` | Cleanup was invoked |
| `release.success` | Cleanup reported success |
| `release.failure` | Cleanup reported an error |
| `operation.primary.failure` | Primary error |
| `operation.suppressed.failure` | Secondary error |
| `operation.completed` | Scope completed as defined |

Attach **`requestId`, `attemptId`, `resourceId`, `ownerScope`, `joinPointKind`, `exceptionType`**. Never store credentials, tokens, or sensitive data in exception messages.

Acquire count equaling release **attempts** proves only that release was invoked, not that the system freed physical resources. Distinguish success/failure/unknown per contract.

## 21. Testing Matrix

| Scenario | Cleanup | Caller/Diagnostic |
|---|---|---|
| Before fails prior to acquire | Do not close unacquired resource | Before error |
| Partial acquire then fail | Clean up acquired parts | Acquire error, close secondary if any |
| Target returns | Close exactly once | Return when close succeeds |
| Target throws | Close exactly once | Target primary |
| Target throws + close throws | Attempt close | Target primary, close suppressed |
| Target returns + close throws | Attempt close | Close error may be primary |
| After-like throws | Outer cleanup runs | After primary |
| After-like + close throw | Attempt close | After primary, close suppressed |
| Two nested resources | Close inner before outer | Keep primary and all suppressed |
| Advice short-circuits | No `proceed` | Clean up any opened resources |
| Retry three attempts | Acquire/release per proper scope | Attempt metrics/exception chain |
| Async not yet complete | Do not close too early | Future completion semantics |
| Cancellation | No use-after-close | Cancel/error contract |
| Nested `ThreadLocal` | Restore prior value | No context leak |
| Logger throws in `catch` | Do not accidentally mask root error | Original error remains traceable |
| Commit/rollback error | Clean up context per policy | Do not guess outcome |
| Lock not acquired | Do not unlock wrongly | Permit/ownership invariant |
| Multithreaded | No wrong-thread release/races | Concurrency tests |

### 21.1. Fault Injection

Intentionally inject failures at: before acquire, mid-way among multiple acquires, inside target, inside after-like, inside inner close, inside outer close, during logging failure, during retry, and inside async callbacks. For each test case verify:

1. Which resources were actually opened.
2. Which resources had close attempted.
3. Whether close order matched ownership/LIFO.
4. Which primary exception the caller received.
5. Whether suppressed/cause remained intact.
6. No double-close or use-after-close occurred.
7. `ThreadLocal`/lock state was restored.
8. No policy-violating side effects occurred.

## 22. Common Mistakes

**Mistake 1 — Putting `close` after `proceed`.** If `proceed` throws, `close` is skipped.

**Mistake 2 — Cleaning up only in after-returning.** Target throws lose cleanup.

**Mistake 3 — Using only after-throwing.** Normal returns still require release.

**Mistake 4 — `finally` throw masking the original error.** Need a primary/secondary policy and `try-with-resources` where suitable.

**Mistake 5 — Assuming `finally` runs even on JVM/process crash.** False.

**Mistake 6 — Calling `close` even if acquire failed earlier.** Can cause NPE or release the wrong resource.

**Mistake 7 — Failing to clean up after partial acquisition.** Resources opened before the failing step can leak.

**Mistake 8 — Closing a borrowed resource.** Causes use-after-close for the real owner.

**Mistake 9 — Closing twice and assuming idempotency.** Cannot be assumed from `AutoCloseable` in general.

**Mistake 10 — Treating `suppressed` as `cause`.** Two different exception relationships.

**Mistake 11 — Letting logging failures alter business exceptions.** Can affect rollback and callers.

**Mistake 12 — Returning a stream already closed by `finally`.** Resource lifetime mismatches ownership transfer.

**Mistake 13 — Retrying inside a broken resource scope.** Can reuse a rollback-only transaction.

**Mistake 14 — Closing immediately because an async method returned a future.** The task may still need the resource.

**Mistake 15 — Cleaning up a lock on another thread.** Can violate thread ownership.

**Mistake 16 — `remove` on `ThreadLocal` breaking outer context.** Nested scopes must restore the previous value.

**Mistake 17 — Auditing only `finally entered`.** Does not tell whether release succeeded.

**Mistake 18 — Pointcut intercepting the logger itself.** Causes reentrancy/recursion.

**Mistake 19 — Treating close and rollback as identical.** Transaction outcome differs from connection/resource cleanup.

**Mistake 20 — Believing proper cleanup undoes all side effects.** External effects need idempotency/compensation/outbox.

## 23. Implementation Checklist

1. **List every resource** each advice and target may acquire.
2. **Assign an explicit owner**, distinguishing borrowing from transfer.
3. **Choose lifetimes** per invocation, request, attempt, or async completion.
4. **Read the contracts** for close, unlock, commit, rollback, and context restoration.
5. **Use proper cleanup scopes**: `try-with-resources` or suitable `finally`.
6. **Guard partial acquisitions** and release only acquired resources.
7. **Specify primary/secondary exception rules** and non-masking logging.
8. **Check advice precedence**, short-circuiting, and multiple `proceed` calls.
9. **Account for concurrency/async** and thread affinity.
10. **Define retry/idempotency** for failures during close/commit.
11. **Check reentrancy** if advice invokes infrastructure.
12. **Write tests for success, target throw, advice throw, and close throw**.
13. **Track `release.success`/`release.failure` metrics**, not just `finally` counts.
14. **Document limitations** of the AOP engine and resources.

## 24. Review Questions

**Q1.** Why can `resource.close` after `proceed` without `finally` leak?

**A:** If `proceed` throws, control flow skips `close`.

**Q2.** Does `finally` guarantee `close` succeeds?

**A:** No, it only provides a chance to invoke cleanup along normal scope-exit paths; `close` itself can throw.

**Q3.** Body throws X, `close` throws Y in `try-with-resources`: what does the caller see?

**A:** X is primary, and Y is typically in `X.getSuppressed()`.

**Q4.** Body returns OK, `close` throws Y: does the caller receive OK?

**A:** No; the operation exits with Y.

**Q5.** Before throws before `Lease` is created: should `Lease` be closed?

**A:** No. What was never acquired must not be closed.

**Q6.** Acquire A succeeds, acquire B throws: what must happen to A?

**A:** A must be cleaned up per the ownership contract; nested `try-with-resources` helps enforce this.

**Q7.** Can after-returning replace `finally` for releasing resources?

**A:** No, because it does not cover the target-throw path.

**Q8.** Why is a logging exception in `finally` dangerous?

**A:** It can mask the primary error and alter the outcome seen by outer layers.

**Q9.** How does `Retry(Resource(Target))` differ from `Resource(Retry(Target))`?

**A:** The first can acquire/close per attempt, while the second shares one scope across multiple attempts.

**Q10.** `CompletableFuture` is not yet completed, yet around `finally` closes the resource right away: what is the risk?

**A:** The async task can suffer use-after-close; scopes must match actual lifetimes.

**Q11.** Can you unlock regardless of whether `lock.lockInterruptibly` succeeded?

**A:** No; unlock only after valid acquisition.

**Q12.** Is only calling `remove` on a nested `ThreadLocal` scope in `finally` always right?

**A:** No; if an outer scope had a prior context, it must be restored.

**Q13.** Are suppressed exceptions the same as a cause chain?

**A:** No; `suppressed` stores secondary errors encountered during unwinding/cleanup.

**Q14.** Does a commit throw mean the database definitely rolled back?

**A:** No; the outcome can be uncertain.

**Q15.** An aspect returns an `InputStream` already closed by `finally`—what is wrong?

**A:** Resource ownership/lifetime does not match the API the caller needs to use.

**Q16.** Why must `release.success` be counted separately from `release.attempt`?

**A:** The release step may run yet throw; you cannot conclude the resource was cleaned up successfully.

## 25. Memory Diagram

~~~text
Caller
  |
  v
Outer around: acquire A
  |
  +-- try
       |
       v
     Inner around: acquire B
       |
       +-- try-with-resources
              |
              v
          Before / Target / After-like
                 |
               return / throw
                 |
                 v
            close B (can throw)
                 |
                 v
            primary + suppressed
       |
       v
     outer finally: cleanup A
  |
  v
Caller result/error

Invariants:
- Clear owner, clear scope.
- Clean up only acquired resources.
- Close inner before outer where appropriate.
- Do not accidentally mask primary exceptions.
- Do not equate cleanup attempt with cleanup success.
~~~

**Conclusion:** When advice or core code fails, resource cleanup must be designed around **ownership, scope, exception contracts, and precedence**. In Java, use `try/finally` and `try-with-resources` appropriately, leveraging suppressed exceptions to preserve secondary cleanup errors. With retries, transactions, thread-local contexts, and async work, extend your analysis beyond method return to **the actual lifetime of each resource**, and verify thoroughly with fault-injection tests.

## References

- [Java SE 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close` lifecycle and the `AutoCloseable` contract.
- [Java Language Specification SE 17 — try](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20): `try/finally` and `try-with-resources`.
- [Java SE 17 — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): suppressed exceptions and cause.
- [Java SE 17 — InvocationTargetException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationTargetException.html): reflection exception wrapper.
- [Java SE 17 — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): completion and cancellation in async APIs.
- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): join point model, advice, and precedence in a concrete AOP language.

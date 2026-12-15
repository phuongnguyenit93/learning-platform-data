# Request Context Exercise: ScopedValue and Task Trees on Corresponding Supporting JDKs

## 1. Objectives and Practice Versions

This lesson belongs to the **Practice and Migration** chapter of the Java 22 module. You will design a request-processing flow with multiple child tasks, share context via `ScopedValue`, and control work lifetimes via structured concurrency.

The knowledge worth carrying forward across upgrades is how to place context boundaries, propagate immutable data down a task tree, restore bindings, and handle failures structurally. The main practice code uses **JDK 27**, per documentation cross-referenced on **2026-11-25**, to use current API signatures.

| JDK | ScopedValue | Structured Concurrency | Role in This Lesson |
| --- | --- | --- | --- |
| 22 | Second preview | Second preview | Feature background of the module |
| 25 | Standardized API | Fifth preview | Milestone where ScopedValue became permanent |
| 27 | Standardized API | Seventh preview | Version used for the reference solution |

These statuses are documented in [JDK 22 release notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html), [JDK 25 release notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html), and [JDK 27 release notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

**Version note:** on JDK 27, `StructuredTaskScope` is still preview. This lesson uses JDK 27's `StructuredTaskScope.open()` and exception model; do not treat Java 22 preview code as code that can stay unchanged during an upgrade.

After completing this exercise, you should be able to explain:

- Why a shared `ScopedValue` key still maintains separate bindings per thread and execution scope.
- Which tasks in the tree inherit a binding.
- Where rebinding inside a branch takes effect.
- Why an immutable context object is preferable to a concurrently mutated map.
- The difference between `join()`, closing a scope, requesting cancellation, and tasks actually finishing.

## 2. Scenario: Aggregating a Dashboard Page

A service builds a dashboard for a user belonging to a tenant. After identifying the request, the ingress layer builds a context containing:

| Attribute | Meaning |
| --- | --- |
| `requestId` | Identifier to correlate activities of the same request |
| `tenantId` | Tenant being served by the request |
| `userId` | User associated with the request |
| `phase` | Processing phase label, initially `request` |

The dashboard needs both profile details and offers details. The offers branch in turn needs price and stock:

```mermaid
flowchart TD
    R["handleRequest: phase=request"] --> P["profile"]
    R --> O["offers: rebind phase=offers"]
    O --> Q["price"]
    O --> S["stock"]
```

Every branch must keep the original request's `requestId`, `tenantId`, and `userId`. Only the `offers` branch creates a new context with `phase=offers`; its two child tasks `price` and `stock` read that new context.

Example:

| Observation Point | requestId | tenantId | phase |
| --- | --- | --- | --- |
| Root of request A | `req-A` | `tenant-A` | `request` |
| Profile of A | `req-A` | `tenant-A` | `request` |
| Price and stock of A | `req-A` | `tenant-A` | `offers` |
| Root of request B | `req-B` | `tenant-B` | `request` |
| Price and stock of B | `req-B` | `tenant-B` | `offers` |

Two requests may run concurrently inside the same JVM. Request A's results must never contain context observations from request B.

In this exercise, backend calls are simulated in memory. The goal is observing context propagation and task lifecycles; no HTTP server or database is needed.

## 3. Core Concepts Needed

### 3.1. Distinguishing Key, Value, and Binding

Three distinct concepts:

- **Key:** the `ScopedValue<RequestContext>` object, created via `newInstance()`.
- **Value:** one `RequestContext` instance for a given request.
- **Binding:** associating the key with a value for the execution duration of an operation.

The key is typically stored in a `private static final` field; that does not turn every request's value into a shared mutable variable that can be overwritten.

Basic usage form:

```java
ScopedValue.where(CONTEXT, context).call(() -> processRequest());
```

`where` creates a carrier holding the mapping; `call` executes the operation under that binding. `call` returns a value, whereas `run` suits operations returning nothing. When the operation finishes or throws an exception, the binding reverts to its previous state. Source: [JDK 27 ScopedValue.Carrier](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html).

In any method invoked directly or indirectly from the bound operation, code with access to the key can call `CONTEXT.get()`. This is the dynamic scope of the execution, not merely the lexical scope of a pair of braces.

Do not make the key public just so arbitrary layers can rebind it at will. The exercise keeps the key private inside the coordinator class and exposes a context-reading helper for components that need it. The documentation describes a `ScopedValue` object as an access key and advises restricting access to it. Source: [ScopedValue — model and access control](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html).

### 3.2. Read-Only Binding Does Not Automatically Make Objects Immutable

There is no operation inside a binding to reassign the current value like `ThreadLocal.set`. However, if the bound value is a mutable map, tasks can still mutate that map.

In this exercise, `RequestContext` is a record containing only `String` fields. When changing `phase`, create a new record instead of mutating a shared object.

If you add collections later, examine the contents of those collections as well. A `final` field pointing to a mutable list does not provide deep immutability.

Context is for passing data down layers. Business results flow upward through task return values; do not use context as a shared result container mutated concurrently by multiple tasks.

### 3.3. Structured Inheritance Down the Task Tree

Required nesting order:

```text
Bind request context
    Open task scope inside the binding
        Fork child tasks
        Join
    Close task scope
End binding
```

When a task scope opens, current bindings are captured so tasks forked by that scope inherit them. A child task can open its own nested scope, continuing to propagate bindings down to grandchild tasks. Source: [StructuredTaskScope — inheritance of scoped value bindings](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

This is what makes the tree in Section 2 work: the `offers` branch binds a new context and opens its child scope inside that binding.

Do not overgeneralize this rule as “all async work automatically receives context”. `CompletableFuture`, executors, callbacks finishing after the request, or manually spawned threads do not automatically become structured subtasks of this scope.

### 3.4. Rebinding Creates a Nested Sub-Scope

Inside the `offers` branch:

1. Read the inherited context.
2. Create a new context keeping identifiers intact and changing `phase`.
3. Bind the new context for the offers operation.
4. Open the scope for `price` and `stock` inside that operation.
5. Once the operation ends, the branch's context reverts to its original value.

The `profile` branch keeps its own binding. Rebinding inside `offers` does not alter `profile`'s record, nor does it alter the root task's binding.

Distinguish **restoring a binding** from freeing an object from memory: if the program stores a context in a result or cache, that reference persists. `ScopedValue` manages only readability through the key within the corresponding scope.

## 4. Problem Requirements and Acceptance Criteria

Build `RequestContextExercise` meeting these requirements:

| ID | Requirement |
| --- | --- |
| R1 | Context is an immutable object validating required identifiers |
| R2 | Each request binds exactly one root context in `handleRequest` |
| R3 | `profile`, `price`, `stock` read context via an accessor, not via intermediate parameters |
| R4 | Tree has two fork levels: dashboard and offers |
| R5 | Only the offers branch and its descendants see `phase=offers` |
| R6 | After rebinding, the offers branch restores its original context |
| R7 | Two requests for different tenants can run concurrently and return their own tree's context |
| R8 | Reading context outside a binding throws a clear error rather than falling back to a default tenant |
| R9 | If a required part fails, do not return a partially successful dashboard |
| R10 | Scopes close before exiting bindings; tasks support cancellation via interruption |
| R11 | After both success and failure, the caller thread retains no new request binding |

Method-specific business inputs should remain explicit parameters. The goal here is not stuffing every argument into context, but avoiding repetitive forwarding of cross-cutting request metadata.

Input context in the example is assumed already verified by an ingress layer. Binding a `tenantId` merely propagates that value down the tree; it does not perform authentication or authorization checks on its own.

Before looking at the solution, sketch the methods:

```text
handleRequest(context, failPrice)
    -> loadDashboard(failPrice)
        -> loadProfile()
        -> loadOffers(failPrice)
            -> loadPrice(failPrice)
            -> loadStock()
```

Mark where binding, scope opening, forking, joining, and scope closing happen on your sketch. If any scope outlives the binding it depends on, adjust boundaries before writing code.

## 5. Reference Solution on JDK 27

The example returns observation records instead of real backend payloads so each task's observed context can be checked directly.

Save the practice code as `RequestContextExercise.java`:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public final class RequestContextExercise {
    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private record RequestContext(
            String requestId,
            String tenantId,
            String userId,
            String phase) {

        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(phase, "phase");
            if (requestId.isBlank() || tenantId.isBlank()
                    || userId.isBlank() || phase.isBlank()) {
                throw new IllegalArgumentException(
                        "Context fields must not be blank");
            }
        }

        RequestContext withPhase(String nextPhase) {
            return new RequestContext(
                    requestId, tenantId, userId, nextPhase);
        }
    }

    private record Observation(
            String component, RequestContext context) {
    }

    private record Offer(Observation price, Observation stock) {
    }

    private record Dashboard(Observation profile, Offer offer) {
    }

    private static RequestContext currentContext() {
        if (!CONTEXT.isBound()) {
            throw new IllegalStateException(
                    "This operation requires a request context");
        }
        return CONTEXT.get();
    }

    private static Observation observe(String component) {
        return new Observation(component, currentContext());
    }

    private static Dashboard handleRequest(
            RequestContext context, boolean failPrice) throws Exception {
        Objects.requireNonNull(context, "context");

        return ScopedValue.where(CONTEXT, context)
                .call(() -> loadDashboard(failPrice));
    }

    private static Dashboard loadDashboard(boolean failPrice)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(configuration ->
                configuration
                        .withName("request-" + currentContext().requestId())
                        .withTimeout(Duration.ofSeconds(5)))) {

            var profile = scope.fork(
                    RequestContextExercise::loadProfile);
            var offer = scope.fork(
                    () -> loadOffers(failPrice));

            scope.join();
            return new Dashboard(profile.get(), offer.get());
        }
    }

    private static Offer loadOffers(boolean failPrice) throws Exception {
        RequestContext inherited = currentContext();
        RequestContext offersContext = inherited.withPhase("offers");

        Offer result = ScopedValue.where(CONTEXT, offersContext).call(() -> {
            try (var scope = StructuredTaskScope.open(configuration ->
                    configuration.withName(
                            "offers-" + offersContext.requestId()))) {

                var price = scope.fork(() -> loadPrice(failPrice));
                var stock = scope.fork(
                        RequestContextExercise::loadStock);

                scope.join();
                return new Offer(price.get(), stock.get());
            }
        });

        if (!inherited.equals(currentContext())) {
            throw new AssertionError("Nested binding was not restored");
        }
        return result;
    }

    private static Observation loadProfile() throws InterruptedException {
        Thread.sleep(40);
        return observe("profile");
    }

    private static Observation loadPrice(boolean fail)
            throws InterruptedException {
        if (fail) {
            throw new IllegalStateException(
                    "Simulated price failure for "
                            + currentContext().requestId());
        }
        Thread.sleep(30);
        return observe("price");
    }

    private static Observation loadStock() throws InterruptedException {
        Thread.sleep(60);
        return observe("stock");
    }

    private static void verify(
            RequestContext original, Dashboard dashboard) {
        if (!original.equals(dashboard.profile().context())) {
            throw new AssertionError("Profile context differs");
        }

        RequestContext offersContext = original.withPhase("offers");
        if (!offersContext.equals(dashboard.offer().price().context())
                || !offersContext.equals(
                        dashboard.offer().stock().context())) {
            throw new AssertionError("Offer context differs");
        }
    }

    private static void requireUnbound() {
        if (CONTEXT.isBound()) {
            throw new AssertionError(
                    "Request context remains bound in the caller");
        }
    }

    public static void main(String[] args) throws Exception {
        requireUnbound();

        try {
            currentContext();
            throw new AssertionError("Missing context was accepted");
        } catch (IllegalStateException expected) {
            // Access outside a binding must fail.
        }

        var firstContext = new RequestContext(
                "req-A", "tenant-A", "user-A", "request");
        var secondContext = new RequestContext(
                "req-B", "tenant-B", "user-B", "request");

        try (var requests = StructuredTaskScope.open()) {
            var first = requests.fork(() -> {
                try {
                    return handleRequest(firstContext, false);
                } finally {
                    requireUnbound();
                }
            });
            var second = requests.fork(() -> {
                try {
                    return handleRequest(secondContext, false);
                } finally {
                    requireUnbound();
                }
            });

            requests.join();
            verify(firstContext, first.get());
            verify(secondContext, second.get());
        }

        requireUnbound();
        System.out.println("Two request trees: OK");

        var failingContext = new RequestContext(
                "req-failure", "tenant-A", "user-A", "request");

        try {
            handleRequest(failingContext, true);
            throw new AssertionError(
                    "A failed required subtask was accepted");
        } catch (ExecutionException expected) {
            System.out.println(
                    "Expected request failure: "
                            + expected.getClass().getSimpleName());
        }

        requireUnbound();
        System.out.println("Request binding cleanup: OK");
    }
}
```

### 5.1. Compiling and Running

Use `java` and `javac` from **the same JDK 27** inside your practice directory:

```powershell
javac --version
java --version
javac --enable-preview --release 27 -encoding UTF-8 -d out RequestContextExercise.java
java --enable-preview -cp out RequestContextExercise
```

Preview must be enabled here because of `StructuredTaskScope`. If a JDK 25+ program uses only the standardized `ScopedValue`, `ScopedValue` itself does not require enabling preview.

All classes used belong to `java.base`; no incubator module is needed. Compiler and launcher flags are documented in [JDK 27 javac docs](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) and [JDK 27 java docs](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

When operations finish within the simulated timeout, expected output is:

```text
Two request trees: OK
Expected request failure: ExecutionException
Request binding cleanup: OK
```

This example is meant for learners to run in the corresponding environment. It makes no real backend calls and measures no performance.

### 5.2. Why Is There an Outermost Scope?

The `requests` scope in `main` is just the exercise driver used to run two independent requests concurrently. It opens while no request context is bound.

Each task in this scope calls `handleRequest`, binds its own request context, and builds its own dashboard tree. From there downward, context inheritance happens within each respective tree.

This structure does not imply that all requests in a real server must share one `StructuredTaskScope`. In a real application, the ingress layer determines where each request starts; the outer scope in `main` simply sets up a concurrent test scenario.

### 5.3. Why Both throws Exception and Specific Exceptions?

`loadDashboard` uses JDK 27's default policy, so it declares `InterruptedException` and `ExecutionException`. Methods passing through `ScopedValue.Carrier.call` use `throws Exception` to keep the example concise when propagating multiple checked exceptions.

Crucially, these methods **propagate exceptions** rather than converting failures into success values. In a real application, boundary layers can map exceptions to system error types while preserving root causes and interruption semantics.

`Subtask.get()` is called after `join()` succeeds to retrieve the result; do not use it as a waiting mechanism in place of `join()`. Source: [JDK 27 StructuredTaskScope.Subtask](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

## 6. Lifecycle and Failure-Path Analysis

### 6.1. Success Path

A request crosses these boundaries:

```text
handleRequest binds phase=request
    loadDashboard opens root scope
        profile reads phase=request
        offers inherits phase=request
            offers binds phase=offers
                opens child scope
                    price reads phase=offers
                    stock reads phase=offers
                joins and closes child scope
            restores phase=request in offers branch
        joins and closes root scope
handleRequest exits, restoring caller thread binding
```

Returned data is combined after required parts succeed. Context is not a channel for two sibling branches to write results to each other.

`Observation` objects intentionally retain references to context so the exercise can inspect them. Thus, returned results can still contain context objects after the binding ends; that does not mean `CONTEXT.get()` can still read that value on the caller thread.

### 6.2. When the price Branch Fails

Under JDK 27's default policy, a failure in one subtask causes the scope to cancel remaining work and `join()` throws `ExecutionException`. Because `offers` is itself a subtask of the dashboard scope, its failure propagates up to the outer scope. Closing scopes keeps child tasks within the parent's lifetime. Source: [JDK 27 Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

Conceptual sequence:

1. `price` throws the simulated exception.
2. The offers scope handles the failure; if `stock` is still running, cancellation is requested.
3. The offers branch fails to return a successful `Offer`.
4. The dashboard scope receives the offers failure; if `profile` is still running, cancellation is requested there too.
5. Scopes close before their enclosing bindings end.
6. The caller receives the error; no partial dashboard is presented as complete.

In real execution, a sibling task might already have finished or not yet started when the failure occurs. Never assert that a log line like “stock was interrupted” must always appear.

With nested scopes, the exception cause chain may contain multiple layers. Do not assume the first `getCause()` is always the root backend error; if error classification is needed, design appropriate cause unwrapping or mapping at the boundary layer.

Cancelling a task also does not roll back side effects already committed to external systems. For write operations, design appropriate transactions or compensating business logic; this exercise uses simulated read-only operations to focus on lifecycles.

### 6.3. Interruption Is a Cooperative Request

Simulated backend calls invoke `Thread.sleep`, an interruptible operation that throws `InterruptedException`. They propagate the exception rather than swallowing it and continuing.

In production code:

- Propagate `InterruptedException` upward whenever possible so the caller decides.
- If a boundary catches interruption and cannot rethrow, stop work appropriately and restore the interrupt flag when required by contract.
- In long compute loops, design explicit cancellation checkpoints if the work must support cancellation.
- Check the behavior of the I/O libraries you use; do not assume every blocking call reacts like `sleep`.

`Thread` documentation defines interruption as a request to stop or cancel current activity, not a forced thread termination. Source: [Thread — Thread Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html).

### 6.4. Timeout Does Not Guarantee Return at the Exact Instant

The example sets a five-second timeout on the dashboard scope. The timeout starts when the scope opens.

On JDK 27 with the default policy used here, when a timeout triggers cancellation, `join()` throws `ExecutionException` whose cause is `StructuredTaskScope.CancelledByTimeoutException`. Do not write error handling assuming this call always throws `TimeoutException` directly. Sources: [CancelledByTimeoutException in JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.CancelledByTimeoutException.html), [JDK 27 StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

Closing a scope still waits for its managed subtasks to finish. A subtask that ignores interruption can extend scope exit beyond the timeout. Therefore, “the wait budget expired” and “all resources were reclaimed” are two separate events.

The five-second figure is illustrative. When a request has an overall deadline, calculate remaining budget for each scope that waits rather than granting the full budget anew at every level. The configuration API supports timeouts via `withTimeout(Duration)`. Source: [StructuredTaskScope.Configuration](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html).

## 7. Modifications to Implement Yourself

### 7.1. Verifying Binding Restoration When an Inner Branch Throws

Inside a method that already has a request context, add a rebinding scope that intentionally throws:

```java
RequestContext before = currentContext();

try {
    ScopedValue.where(CONTEXT, before.withPhase("failure-demo")).run(() -> {
        throw new IllegalStateException("Simulated nested failure");
    });
} catch (IllegalStateException expected) {
    // Only the simulated nested operation failed.
}

if (!before.equals(currentContext())) {
    throw new AssertionError("Outer context was not restored");
}
```

This snippet must execute inside the root binding, such as through a helper called from `handleRequest`. The goal is testing that the outer value is restored after an inner failure, not just testing unbound state after the entire request finishes.

Never simulate rebinding by mutating `tenantId` on a shared object. Create a new context and scope it to the nested operation.

### 7.2. Creating a Deterministic Cancellation Check

The failure in `price` in the reference solution can happen before `stock` starts. To prove an active task gets cancelled, construct a coordinated scenario:

1. The slow task signals “started” via a `CountDownLatch`.
2. The failing task waits for that signal before throwing.
3. The slow task blocks on an interruptible operation and records completion inside `finally`.
4. After the request handler exits with an error, assert that the slow task has exited `finally`.

This tests lifecycle ordering. Do not use arbitrary `sleep` durations to guess that two tasks ran concurrently.

If you add an active-task counter, increment it when the task actually begins and decrement it inside `finally`. Once the request exits completely, the counter for that tree must return to zero.

### 7.3. Adding a Deadline to the Context

Extend the context with an immutable deadline. Before opening a timeout-configured scope, compute the remaining duration; handle already-expired deadlines explicitly.

Points to explain in your submission:

- Why should a request deadline not be reset every time a child scope opens?
- Which component turns the deadline into a concrete timeout configuration?
- If a backend keeps running after cancellation is requested, which layer is responsible for waiting on it to finish?
- At which boundary is expiration mapped to an application error?

Storing a deadline in context merely propagates deadline data. It does not automatically configure timeouts on every library or subtask.

## 8. Design Mistakes to Recognize

### 8.1. Opening a Scope Before Binding, Then Forking Inside a New Binding

The pattern below intentionally places boundaries incorrectly; it assumes `CONTEXT` and `observe` exist as in the reference solution:

```java
// Wrong: the scope is opened before the binding that tasks need to inherit.
try (var scope = StructuredTaskScope.open()) {
    ScopedValue.where(CONTEXT, context).run(() -> {
        scope.fork(() -> observe("incorrect-boundary"));
    });
    scope.join();
}
```

The scope was opened with the initial binding set, whereas a new binding is active at fork time. The API validates binding consistency on fork; structural violations can trigger `StructureViolationException`.

The fix is placing scope creation and its full lifetime inside the bound operation, as `handleRequest` and `loadDashboard` do in the reference solution. Sources: [StructuredTaskScope — binding and structural rules](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [StructureViolationException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructureViolationException.html).

Similarly, never open a scope and let it outlive the `call` or `run` that established its binding.

### 8.2. Using Context to Collect Subtask Results

Suppose you add `Map<String, Object> results` to the context and let profile, price, and stock all write into it. This introduces synchronization issues and obscures data flow.

In this exercise, each task returns its own result. The parent task merges results after `join()` succeeds. Context flows down the tree; results flow up via return values.

### 8.3. Returning a Future or Callback and Ending the Request

If `handleRequest` returns unfinished work and exits its binding, a callback running later is no longer inside the bound execution scope merely because it was created there.

For work that truly belongs to the request, keep it inside the scope and finish before leaving the boundary. For independent background jobs, pass explicit job data and create a fresh context at job execution time.

When using async frameworks with their own context propagation mechanisms, check the framework's contract. Do not assume `StructuredTaskScope` inheritance applies to another scheduler.

### 8.4. Assuming ThreadLocal Is Completely Obsolete

This exercise does not require replacing every `ThreadLocal` in an application. `ScopedValue` fits one-way data propagation down a call chain or bounded task tree. Designs requiring mutable per-thread state must be evaluated according to their actual purpose.

When upgrading an application, classify each use case first: immutable request metadata, per-thread caches, mutable resources, or framework state do not all migrate identically.

### 8.5. Equating “No Longer Bound” with “No Longer Stored Anywhere”

After exiting `call`, checking `CONTEXT.isBound()` on the caller thread confirms the binding boundary on that thread. It does not prove the context has vanished from the heap or wasn't saved elsewhere.

To avoid retaining metadata longer than necessary, inspect caches, results, messages, and callbacks created by the program. Reference retention is an application data-flow property, distinct from restoring the binding.

## 9. Verification Matrix for Your Submission

Learners should record JDK version, launch commands, inputs, and observed results for these cases:

| Scenario | Setup | Pass Condition |
| --- | --- | --- |
| Single successful request | Run full dashboard tree | All three leaf tasks carry the request's identifiers |
| Two concurrent tenants | Run two trees with synchronization as needed | No result carries the other tree's context |
| Normal rebinding | Change phase inside offers | Profile keeps `request`; price and stock see `offers` |
| Rebinding with failure | Throw inside temporary phase scope | Enclosing scope's context is restored |
| Missing context | Call accessor outside binding | Clear error, no fallback to default tenant |
| Required subtask fails | Throw after sibling has started | No partial dashboard returned; sibling finishes before scope closes |
| Owner interrupted | Interrupt owner while waiting on join | Interruption is not converted into success |
| Timeout | Use slow task supporting cancellation | Error classified per JDK 27 API and scope closes |
| Post-success and post-error | Check on corresponding caller thread | No lingering request binding |
| Invalid scope boundary | Open outer scope, bind at fork | Recognizes structure violation and explains fix |

Do not verify concurrency solely via log ordering because the scheduler can vary execution order. Do not assert exact millisecond wall-clock timings.

To verify two requests genuinely overlap, use a latch or suitable synchronization primitive at chosen points. Synchronization objects used for testing need not enter the business context.

## 10. Porting the Exercise to Another JDK

`ScopedValue` becoming standardized in JDK 25 does not automatically standardize every API paired with it. Always check the documentation for structured concurrency matching your exact target version.

| Point to Compare | JDK 25 | JDK 27 Used Here |
| --- | --- | --- |
| Scope type | `StructuredTaskScope<T, R>` | `StructuredTaskScope<T, R, R_X>` |
| Subtask failure under default policy | `StructuredTaskScope.FailedException` | `ExecutionException` |
| Opening scope with configuration | Check version 25 overloads | Solution uses version 27 `open(configuration -> ...)` overload |
| Timeout | Uses version 25 timeout contract | Cause `CancelledByTimeoutException` under this lesson's policy |
| Practice preview flag | Tied to release 25 | Tied to release 27 |

Signature differences are shown in [JDK 25 StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) and [JDK 27 StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

Thus, merely changing `--release 27` to `--release 25` does not port the solution. You must compile preview code with the target JDK, check signatures and error handling, and re-run the corresponding test cases.

A sound upgrade sequence for this exercise:

1. Select the target JDK and open the API docs for that exact release.
2. Keep the immutable context model and request binding boundaries.
3. Adjust task-scope orchestration to match that release's API.
4. Re-verify two-level context propagation and error restoration.
5. Configure preview flags across compilation, execution, and test processes if applicable.
6. Document which parts are standardized and which still depend on preview APIs.

## 11. Exercise Deliverables

A complete submission includes runnable code on the chosen JDK, a task-tree diagram, and a verification results table. Accompany them with a brief explanation of three boundaries:

- **Data boundary:** what request context holds, who may read the key, and which inputs remain explicit parameters.
- **Execution boundary:** which scope opens inside which binding, and which tasks inherit which context.
- **Failure boundary:** which tasks are required, how interruption and timeout are handled, and when all request tasks have finished.

For the solution in this lesson, the core evidence is that profile keeps the root context, price and stock use the rebound offers context, the two request trees preserve their respective tenants, and every scope closes before its enclosing binding ends.

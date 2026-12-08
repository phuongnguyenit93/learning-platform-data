# Isolating State per Request or Task

When multiple requests are processed concurrently, a shared object can accidentally retain data from an earlier request: Person A's order ID shows up in Person B's response, a task counter adds up wrongly, or a retry mistakenly reuses stale state. These bugs are often hard to reproduce because outcomes depend on thread scheduling order.

This lesson belongs to the **Data and State** chapter of **CODE_QUALITY_FUNDAMENTALS**, aimed at understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. It focuses on determining **who owns state, how long state lives, who is allowed to change it**, and how to ensure independent requests or tasks do not interfere with one another unintentionally.

## 1. What Is State and Why Does Ownership Scope Matter?

**State** is data that can influence behavior or processing results at a given time. It may be an accumulator variable, a list of records being processed, a correlation ID, workflow status, a database record, or cached data.

Not all state is dangerous. Problems appear when **multiple execution flows share read/write access to a value** without proper boundaries or synchronization rules.

Examples in a pricing service:

- **Tax policy** can be immutable configuration shared across many requests.
- **The cart and request ID** belong strictly to one pricing calculation.
- **The product catalog** may be shared data, but requires an update and consistency contract.
- **Account balance** is durable business state requiring transactions/concurrency control; it must never be treated merely as a private in-memory variable of one request.

The core question is: **Does this data belong to one call, one task, one session, one process, or the whole system?**

### 1.1. Table of Common State Scopes

| Scope | Example | Lifetime | Design rule |
| --- | --- | --- | --- |
| Method-local | Running total, validation variables | Within one invocation | Prefer local variables; do not leak mutable references |
| Single request | Correlation ID, caller identity, input validation results | From request start to end | Do not store in mutable fields of singletons |
| Single task / job | Processed count, temporary checkpoint, batch error list | Within one task execution | Create fresh state per run; define retry lifecycle |
| Session | Login session or user session context | Across multiple requests | Include expiration, synchronization, and authorization |
| Process-wide | Configuration, connection pools, caches, metrics | Lives with the application | Share deliberately with thread-safety and bounds |
| Durable shared business state | Inventory, balances, order status | Across processes and deployments | Manage via data stores/transactions, consistency, and permissions |

In particular, **request-scoped** does not mean **thread-scoped**: a thread in a pool can serve multiple requests sequentially, and a single request can spawn multiple tasks running on other threads.

### 1.2. Who Owns the State?

A practical way to determine scope is to ask:

1. Who creates the data and who is responsible for ending its lifetime?
2. How many requests/tasks are permitted to read and modify this data?
3. If two requests interleave, can Request A's result depend on Request B's private data?
4. On retry or rerun, must fresh state be created or restored from a verified checkpoint?
5. Must the data survive process shutdown or only exist during one execution?

If data matters only to a single call, the first home should be **parameters and local variables**. If multiple components within the same request need it, pass an **explicit context** or create a short-lived object owned by that request.

## 2. Anti-Pattern: Storing Request Data in a Shared Field

Suppose a Java application handles multiple order-processing requests concurrently. For simplicity, the example just doubles work units and returns a result. One worker object is reused across requests:

~~~java
record WorkItem(String requestId, int units) {}
record WorkResult(String requestId, int processedUnits) {}

final class UnsafeWorker {
    private String currentRequestId;

    WorkResult execute(WorkItem item) {
        currentRequestId = item.requestId();
        int result = Math.multiplyExact(item.units(), 2);

        return new WorkResult(currentRequestId, result);
    }
}
~~~

If two threads share one `UnsafeWorker`, the following can occur:

| Time | Thread A (request A) | Thread B (request B) |
| --- | --- | --- |
| T1 | Sets `currentRequestId = "A"` | |
| T2 | | Sets `currentRequestId = "B"` |
| T3 | Computes `result` for A | |
| T4 | Reads `currentRequestId`, now `"B"` | |
| T5 | Returns `WorkResult("B", result-of-A)` | |

This interleaving is just one possibility. Because the field is accessed concurrently without protection, the code also has a **data race** under the Java Memory Model; results depend on synchronization and observation timing. Never rely on "I ran it several times and saw no bug" to conclude safety.

This becomes especially dangerous when the field holds **customerId**, permissions, tokens, personal data, or values driving business decisions. A tiny scheduling shift can turn into a correctness bug or a cross-user data leak.

### 2.1. Why `volatile` and `AtomicReference` Do Not Fix the Real Problem

You could replace the field with `volatile String currentRequestId` or `AtomicReference<String>`. Those tools help with **value visibility** or individual atomic updates, yet **do not make each request an independent owner**.

Thread A can still read B's ID because both are trying to use **the same memory slot** for two separate values. Similarly, putting `synchronized` around all of `execute` avoids interleaving within one instance, yet serializes requests and reduces concurrency for zero business gain.

**Fix the root cause:** place `requestId` in per-call data or local variables.

~~~java
import java.util.Objects;

final class StatelessWorker {
    WorkResult execute(WorkItem item) {
        Objects.requireNonNull(item, "item");
        if (item.requestId() == null || item.requestId().isBlank()) {
            throw new IllegalArgumentException(
                    "requestId must not be blank");
        }
        if (item.units() < 0) {
            throw new IllegalArgumentException("units must be nonnegative");
        }

        int result = Math.multiplyExact(item.units(), 2);
        return new WorkResult(item.requestId(), result);
    }
}
~~~

`StatelessWorker` has no mutable request field, so multiple threads can invoke the same instance without mixing request IDs. It still needs valid business rules and tests; **stateless** does not automatically mean **bug-free**.

## 3. Designing Per-Request State in a Realistic Example

Consider a cart total calculation service. Input includes a request ID and multiple order lines; each line has a unit price in VND and a quantity. Monetary values use `long` for this example, and quantity is a positive integer.

Design goals:

- Each invocation has its own validated input data.
- Computation uses only that invocation's state.
- The service object can be reused concurrently.
- Returned results carry no references to caller-mutable lists.
- Numeric overflow is detected instead of silently producing wrong totals.

### 3.1. Input Data with a Clear Contract

Java 17 example using `record`:

~~~java
import java.util.List;
import java.util.Objects;

record CartLine(String sku, long unitPriceVnd, int quantity) {
    CartLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException(
                    "unitPriceVnd must not be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
    }
}

record QuoteRequest(String requestId, List<CartLine> lines) {
    QuoteRequest {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException(
                    "requestId must not be blank");
        }
        Objects.requireNonNull(lines, "lines");
        // Protect the list from caller edits after submitting the request.
        lines = List.copyOf(lines);
    }
}

record QuoteResult(String requestId, long totalVnd) {}
~~~

`List.copyOf` produces a list unmodifiable via its returned interface and protects against structural changes to the source list after constructing `QuoteRequest`. This is a **shallow copy**; it suffices here because `CartLine` elements are records holding immutable fields. If elements are mutable objects or contain mutable references, design deeper data ownership.

Note: this example accepts an empty list with a total of 0. In real business logic, confirm this against the contract: the system might require at least one order line.

### 3.2. Computation State Lives Inside the Invocation

~~~java
final class QuoteService {
    QuoteResult calculate(QuoteRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("request is required");
        }

        long totalVnd = 0L;
        for (CartLine line : request.lines()) {
            long lineTotal = Math.multiplyExact(
                    line.unitPriceVnd(), (long) line.quantity());
            totalVnd = Math.addExact(totalVnd, lineTotal);
        }

        return new QuoteResult(request.requestId(), totalVnd);
    }
}
~~~

`QuoteService` stores no `currentRequest`, `totalVnd`, or item list in fields. The `totalVnd` variable exists separately per call, and `QuoteRequest` objects act as input snapshots.

This calculator touches no database or shared state. Thus, **provided input objects uphold immutability as described**, concurrent invocations have no shared mutable request data to contend over. Calling `Math.addExact` and `Math.multiplyExact` also raises an error if the total exceeds `long` range instead of producing wrong overflowed results.

A usage pattern requiring no separate service instance per request:

~~~java
QuoteService service = new QuoteService();

QuoteRequest first = new QuoteRequest(
        "REQ-A",
        List.of(new CartLine("P-01", 120_000L, 2)));

QuoteRequest second = new QuoteRequest(
        "REQ-B",
        List.of(new CartLine("P-02", 75_000L, 3)));

QuoteResult a = service.calculate(first);  // REQ-A, 240000
QuoteResult b = service.calculate(second); // REQ-B, 225000
~~~

There is no need to make `service` request-scoped when it is **stateless** and its dependencies are also safe for concurrent access. Creating a new instance per call helps only when the object itself holds private state that genuinely needs that lifetime.

### 3.3. Distinguishing "Object Has No Fields" from "Safe Behavior Under Sharing"

A class with no mutable fields of its own can still be unsafe if it calls a dependency with unprotected shared state:

~~~java
final class QuoteCounter {
    private long count;

    void recorded() {
        count++; // Not an atomic operation when multiple threads call it.
    }

    long getCount() {
        return count;
    }
}

final class QuotingFacade {
    private final QuoteService service = new QuoteService();
    private final QuoteCounter counter = new QuoteCounter();

    QuoteResult handle(QuoteRequest request) {
        QuoteResult result = service.calculate(request);
        counter.recorded();
        return result;
    }
}
~~~

`QuotingFacade` stores no per-request state, yet `QuoteCounter` holds a **shared** counter updated by multiple threads. `count++` consists of read, increment, and write steps, so updates can be lost under concurrency.

If the counter is merely a metric, use a dedicated metric collector or `LongAdder` for high-concurrency updates. If it is a **business-critical value that must be exact** and drives transaction decisions, management must consider atomicity, durability, multiple processes, and databases. Never let an in-memory counter substitute for system-wide business state.

## 4. Request-Scoped State, Task-Scoped State, and Shared Data

### 4.1. Request State

An HTTP request often carries a correlation ID, authenticated principal, locale, pagination info, or in-flow validation results. These should travel with the request from the ingestion layer to components that need them.

**Never trust client-supplied data merely because it was placed in a `RequestContext`.** For example, `userId` in a security context must be verified by a trustworthy authentication mechanism—never taken directly from a self-declared client parameter and treated as a verified identity.

Business components should not secretly read "current user" from a static variable mutated per request. Doing so creates hidden dependencies and makes testing hard.

### 4.2. Task State

A background task may have a `taskId`, processed record count, error list, and checkpoint status. Its lifetime **differs from the HTTP request that triggered it**:

- The request may return `202 Accepted` while the task keeps running.
- The task may retry after a failure or run on another worker.
- One task may split into multiple subtasks running in parallel.
- The process may stop before the task finishes.

Therefore, **temporary in-memory** state should serve only a single execution attempt; state that must survive restarts or support retries needs durable storage, task identification, and clear update rules.

### 4.3. Deliberately Shared Configuration and Resources

Safe to share:

- Immutable configuration and rule tables that do not change mid-processing.
- Network clients or connection pools documented by their libraries as thread-safe for sharing.
- Caches with proper key, update, capacity-limit, and concurrency policies.
- Metric collectors designed for concurrent updates.

Not "everything must be isolated." Creating a fresh connection or thread pool for every request hurts performance and exhausts resources. Good design **shares safe resources** while **isolating per-operation private data**.

## 5. Request Context: Passing Explicitly for Clarity and Testability

When multiple layers need a correlation ID or locale info, an immutable context object works well:

~~~java
record RequestContext(String correlationId, String locale) {
    RequestContext {
        if (correlationId == null || correlationId.isBlank()) {
            throw new IllegalArgumentException(
                    "correlationId must not be blank");
        }
        if (locale == null || locale.isBlank()) {
            throw new IllegalArgumentException(
                    "locale must not be blank");
        }
    }
}
~~~

A method accepting the context explicitly:

~~~java
final class ReceiptFormatter {
    String format(QuoteResult quote, RequestContext context) {
        if (quote == null || context == null) {
            throw new IllegalArgumentException("inputs are required");
        }
        return context.locale().equals("vi")
                ? "Total: " + quote.totalVnd() + " VND"
                : "Total: " + quote.totalVnd() + " VND";
    }
}
~~~

Passing parameters brings clear advantages:

- Dependencies are visible right in method signatures.
- Unit tests can supply any context without booting an entire web framework.
- When context structure changes, call sites can be found and updated proactively.
- In async processing, context can be forwarded explicitly.

However, do not build a bloated `RequestContext` stuffed with every piece of data and pass it into every method. Pass only information meaningful to that function; avoid turning context into a **"data bag" replacing contract design**. For authentication details, use properly verified objects and check authorization at appropriate business boundaries.

## 6. Major Caveats with `ThreadLocal` and Thread Pools

Java provides `ThreadLocal<T>` to store values **per thread**. Some frameworks use it for request context in synchronous models. Yet `ThreadLocal` does not automatically tie a value's lifetime to a request.

Bug-prone example:

~~~java
final class CurrentRequest {
    static final ThreadLocal<String> ID = new ThreadLocal<>();
}

// Request A runs on thread #1:
CurrentRequest.ID.set("A");
// ... processes, but forgets remove().

// Later Request B is also served by thread #1:
String inheritedFromPreviousWork = CurrentRequest.ID.get();
// May still be "A".
~~~

When a thread pool reuses a thread, leftover data can bleed into the next request; large payloads or strong references inside `ThreadLocal` also increase the risk of holding memory longer than intended.

If `ThreadLocal` is required by a framework contract, bind its lifecycle with `try/finally`:

~~~java
final class RequestScope {
    private static final ThreadLocal<String> CURRENT_ID =
            new ThreadLocal<>();

    static void runWith(String requestId, Runnable action) {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("requestId is required");
        }
        if (action == null) {
            throw new IllegalArgumentException("action is required");
        }

        CURRENT_ID.set(requestId);
        try {
            action.run();
        } finally {
            CURRENT_ID.remove();
        }
    }

    static String currentId() {
        return CURRENT_ID.get();
    }
}
~~~

This pattern clears the value when `action` exits, even if an exception is thrown. It **does not propagate automatically to other threads** and does not handle nested scopes on the same thread; if nesting is needed, design controlled saving/restoring of prior context.

In applications using reactive models, `CompletableFuture`, custom thread pools, or virtual threads, never assume `ThreadLocal` holds the right business info at every execution point. Prefer framework-supported context propagation APIs or pass needed data as immutable parameters.

**Thread scope is a technical mechanism, not proof of per-request ownership.**

## 7. Async Processing: Request Ends While Task Still Runs

Suppose an HTTP request kicks off a quote calculation on another executor. If the task references a mutable object that the request continues modifying, what the task processes may no longer match what was submitted.

A clean approach is creating an **input snapshot** and **immutable context** before submitting the task:

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record TracedQuote(String correlationId, QuoteResult result) {}

final class AsyncQuoteFacade {
    private final QuoteService service;
    private final Executor executor;

    AsyncQuoteFacade(QuoteService service, Executor executor) {
        this.service = Objects.requireNonNull(service, "service");
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    CompletableFuture<TracedQuote> submit(
            QuoteRequest request, RequestContext context) {

        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(context, "context");

        return CompletableFuture.supplyAsync(
                () -> new TracedQuote(
                        context.correlationId(),
                        service.calculate(request)),
                executor);
    }
}
~~~

Here, `QuoteRequest` holds a structurally copied list, `CartLine` is an immutable record, and `RequestContext` is also immutable. `AsyncQuoteFacade` retains only shared dependencies; each task owns its own data. The same `QuoteService` can serve many tasks because its calculation logic holds no shared mutable state.

Still, overall safety also depends on the **Executor contract**, task concurrency limits, queue bounds, and how results are consumed. Do not spawn unbounded tasks just because each task has isolated data.

### 7.1. What Happens When a Task Fails or Is Cancelled?

When a `CompletableFuture` fails, something must receive and handle the failure. When a caller disconnects, do not assume background work stopped: **cancelling a `CompletableFuture` does not guarantee immediately interrupting a running task**.

A long-running task should have a deadline policy, cooperative cancellation, resource cleanup, and clear completion states. If a task has side effects like writing orders, enforce retries and idempotency; isolated task data does not prevent duplicate writes on its own.

### 7.2. Can Subtasks Share a Parent Task's Context?

You can forward **immutable data** such as `correlationId` and config thresholds to subtasks. For a mutable accumulator, two subtasks updating the same list or counter need explicit synchronization—or better yet, each subtask computes its **own result** and the parent merges them.

Example:

~~~java
long total = partialResults.stream()
        .mapToLong(Long::longValue)
        .reduce(0L, Math::addExact);
~~~

This sums completed results rather than letting multiple threads mutate a shared `total` variable. Mind `long` bounds and ensure each input partition is counted once per business requirements.

## 8. Retried Tasks: Separating State of "One Attempt" from "The Job"

In background processing, the same business job may execute multiple times due to retries, timeouts, or sudden process crashes.

Consider an import job of 10,000 records:

- **Job ID:** identifies the work requested by the user.
- **Attempt ID:** identifies a single execution attempt.
- **Attempt temporary state:** in-memory counters, buffers, accumulated error list.
- **Durable checkpoint:** confirmed completed position, readable after restart.
- **Business state:** imported records, updated under consistency mechanisms.

A design using just `static int processedCount` across all jobs mixes numbers across runs and loses progress on restart. Conversely, a local counter per attempt isolates memory better, yet **does not prevent duplicate processing** if a prior attempt already wrote partial data.

### 8.1. State Lifecycle Within One Execution

~~~mermaid
flowchart TD
    A[Receive request or task] --> B[Create execution data/context]
    B --> C[Execute with local state]
    C --> D{How did it end?}
    D -- Success --> E[Write result per contract]
    D -- Failure --> F[Log error and clean up resources]
    D -- Cancelled --> G[Clean up resources, record cancelled status if needed]
    E --> H[End processing scope]
    F --> H
    G --> H
~~~

If checkpoints or durable outputs are needed, write through storage with clear concurrency contracts and acknowledgments. Once the processing scope ends, references to private data must not linger in caches or global maps without reason and eviction policies.

### 8.2. "Using a Map Keyed by `requestId`" Is Not Automatically Proper Isolation

A common workaround replaces a field with:

~~~java
// Illustrating one structure you might encounter:
Map<String, MutableTaskState> statesByRequestId;
~~~

This is still **shared state** at the map level. To make it safe, you must answer:

- Is the ID truly unique within scope? Should tenant and attempt IDs be included?
- Can multiple threads mutate `MutableTaskState` simultaneously?
- Who removes entries upon completion? Is there a TTL or capacity bound?
- How are task cancellations, timeouts, restarts, or crashes handled?
- Does updating multiple fields require atomicity?
- Is this transient data or state that must be durably persisted?

`ConcurrentHashMap` only ensures thread safety for **map operations under its contract**; it does not make mutations inside `MutableTaskState` atomic or business-valid.

If state does not need to be shared across requests, **do not put it in a global map** just to "find it easily."

## 9. Testing Request Isolation

A service can pass sequential unit tests and still break under concurrent requests. Therefore, test both **individual correctness** and **cross-call independence**.

### 9.1. Testing That Data Does Not Mix

JUnit 5 example (based on `CartLine`, `QuoteRequest`, `QuoteResult`, `QuoteService` from section 3):

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class QuoteServiceTest {
    @Test
    void keepsResultsIndependentAcrossConcurrentRequests()
            throws Exception {

        QuoteService service = new QuoteService();
        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            List<QuoteRequest> requests = new ArrayList<>();
            List<Callable<QuoteResult>> tasks = new ArrayList<>();

            for (int i = 1; i <= 100; i++) {
                QuoteRequest request = new QuoteRequest(
                        "REQ-" + i,
                        List.of(new CartLine("P-01", 1_000L, i)));
                requests.add(request);
                tasks.add(() -> service.calculate(request));
            }

            List<Future<QuoteResult>> futures = pool.invokeAll(tasks);

            for (int i = 0; i < requests.size(); i++) {
                QuoteResult result = futures.get(i).get();
                QuoteRequest input = requests.get(i);

                assertEquals(input.requestId(), result.requestId());
                assertEquals((long) (i + 1) * 1_000L,
                        result.totalVnd());
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

This test invokes **the same instance** from multiple threads and verifies each output stays paired with its request. It helps catch certain isolation bugs, yet **passing a concurrent test a few times does not prove zero race conditions**. Combine this with ownership analysis of mutable state, boundary tests, and deterministic interleaving tests when a contention point is suspected.

### 9.2. Testing That Inputs Cannot Be Mutated After Receipt

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import org.junit.jupiter.api.Test;

class RequestSnapshotTest {
    @Test
    void snapshotsLineList() {
        ArrayList<CartLine> original = new ArrayList<>();
        original.add(new CartLine("P-01", 10_000L, 2));

        QuoteRequest request = new QuoteRequest("REQ-1", original);
        original.clear();

        QuoteResult result = new QuoteService().calculate(request);

        assertEquals(20_000L, result.totalVnd());
        assertEquals(1, request.lines().size());
    }
}
~~~

This test shows that mutating the source list **after the constructor returns** does not alter the created request. It does not cover concurrent reads/writes happening *during* the copy of a mutable list; before creating a snapshot, ensure the creator is not mutating it concurrently without synchronization.

### 9.3. Failure Cases Worth Testing

| Case | Behavior to verify |
| --- | --- |
| Two concurrent requests with different IDs | Each request's result stays attached to its own ID |
| One request fails while another succeeds | Failure state does not corrupt the other request's accumulators |
| Caller mutates a list after sending the request | Captured data for calculation does not change |
| Task A is cancelled while Task B runs | Cleaning up Task A does not delete or mutate Task B's data |
| Same job retried after timeout | No duplicate business writes or double counting |
| Two tasks update the same real record | Transactions/versioning/synchronization uphold business invariants |
| Thread reused for another request | No leftover `ThreadLocal` or stale context data |
| One request spawns multiple subtasks | Needed context forwards properly; results merge cleanly |

Scenarios involving databases, message brokers, or frameworks should be tested with proper integration tests, not solely with mocks. Reliability must be proven right at the risky boundaries.

## 10. Design Trade-offs

Isolating state by scope usually makes code safer and easier to test, yet has design costs:

| Approach | Benefits | Costs / risks | When to consider |
| --- | --- | --- | --- |
| Method-local variables | Easy to understand, clear lifetime, auto-isolated per call | Must pass data down through functions | Default for single-request computation |
| Immutable context object | Related data travels together; safe to pass across async | Can bloat into an object holding too many concerns | Multiple components need the same context |
| Per-request instance | Isolates mutable instance fields within a scope | Requires lifecycle management and instantiation overhead | Object genuinely owns single-request state |
| `ThreadLocal` | Integrates neatly with certain thread-bound mechanisms | Easy to miss cleanup; wrong context in async | When mandated by framework with controlled lifecycle |
| Shared state map by ID | Enables lookups from multiple places | Needs synchronization, bounds, cleanup, permissions, and locks | Genuine requirement to share state |
| Durable data store | Supports retries/restarts and multiple processes | Needs transactions, schemas, consistency, operations | State must outlive a single execution |

The right choice depends on **data lifetime, sharing extent, and failure consequences**. Using immutable objects does not magically make every concurrency bug vanish: if two tasks write to an external resource, the boundary needing protection is that resource.

## 11. Common Confusions

**"Each request runs on its own thread, so singleton fields are safe."** False. Fields on a shared instance remain visible to every thread. Only local variables are automatically isolated per call, provided no mutable references escape.

**"I used `volatile` or `AtomicReference`, so requests won't mix."** No. Those tools do not create per-request values; they govern access to a single shared value under specific guarantees.

**"Using `ThreadLocal` means I have request scope."** Inaccurate. Threads can be reused, and requests can hop across threads. Data lifecycle must be managed by the actual request or task.

**"Immutability just means marking fields `final`."** Not enough. `final List<...>` does not stop others from mutating list elements or the mutable list itself via aliases; check immutability across the whole relevant structure.

**"`ConcurrentHashMap` makes every object inside it safe."** No. The map protects map operations per its contract; mutable objects inside and business invariants still need dedicated synchronization design.

**"For retries, just create a new object."** Not enough. Request/task isolation covers in-flight execution state; persisting business data still needs idempotency, checkpoints, and transactions on retry.

**"Stateless means there is no state anywhere."** No. A stateless service can read durable storage, use caches, and call APIs; it simply does not keep **per-request state** inside a shared instance.

**"If I can't reproduce a race, there's no bug."** Race conditions depend on scheduling; passing test runs do not prove state ownership is right.

**"Spinning up new objects for everything is always better."** Not necessarily. Network clients, connection pools, metrics, and safely shared configs should normally be reused to save resources. Separate by **meaning and lifetime**, not out of habit.

## 12. Process for Reviewing Code That Handles Concurrent Requests

When reviewing a handler, service, or worker, go in order:

1. **Determine object lifecycle:** does the framework instantiate a singleton handler, one instance per request, or one per task? If unsure, check configuration instead of guessing from class names.
2. **Flag mutable fields:** which variables mutate during processing? Do they belong to a request, task, session, or intentionally shared state?
3. **Trace data flow:** where does one invocation's data travel from input to output and side effects? Is anything assigned to static fields, caches, or shared maps?
4. **Check immutability and ownership:** can lists, maps, or objects be mutated by another party after receipt? Is a snapshot or clearer contract needed?
5. **Check thread hops:** are there `CompletableFuture`s, executors, reactive pipelines, schedulers, or callbacks? Does context cross boundaries properly?
6. **Verify retry and cancellation handling:** what data needs persistence, what needs cleanup, and can side effects repeat?
7. **Design tests:** unit tests for single logic, concurrent call tests, interleaved failure tests, and integration tests when shared off-process state exists.
8. **Evaluate cost:** which resources are sensible to share, and which variables must stay isolated to avoid data mix-ups?

This method catches **cross-user data leaks**, **accounting errors**, **race conditions**, and **poor testability**, while avoiding unnecessary abstraction layers.

## 13. Practice Exercises

### Scenario A — Shared Handler Holding `currentUserId`

A web controller is instantiated once by the framework for the whole application. Before calling a service, the controller assigns `this.currentUserId = authenticatedUserId`. Another method reads that field to check permissions.

**Question:** What is the risk and how should it be fixed?

**Hint:** Two requests can mix identities, checking permissions against the wrong person. Pass the **authenticated** identity as a parameter or in a properly scoped request context, enforce authorization at business boundaries, and test interleaved requests. Adding `volatile` does not fix multiple requests sharing one memory slot.

### Scenario B — Using `ThreadLocal` for Request IDs

A filter sets a request ID into `ThreadLocal` and calls a service. After returning the response, the thread returns to the pool; the filter does not clear the value. A subsequent request reuses that thread without setting a new ID.

**Question:** What problem can show up in logs?

**Hint:** The later request can log the earlier request's correlation ID, corrupting traces and potentially leaking info. Use `finally` cleanup; for async work, verify how the framework propagates context instead of relying on thread identity.

### Scenario C — Import Job with Retries

A job processes one million rows; when it fails at row 700,000, the worker restarts and reruns from the start. The job uses an isolated counter variable so metrics do not mix with other jobs.

**Question:** Is this enough to guarantee correctness?

**Hint:** No. Rows written before the failure can be imported twice. You need checkpoints and idempotency or conditional updates. Isolated counters solve in-memory state isolation, not durable state correctness.

### Scenario D — Parallel Processing on a Shared List

A task splits an input list into four chunks, each subtask computing a subtotal. All four tasks call `totals.add(subtotal)` on a shared `ArrayList`.

**Question:** Is the data protected because each `subtotal` is a local variable?

**Hint:** No. Each `subtotal` is local to its task, yet `ArrayList` is shared mutable state; concurrent `add` calls are unsafe. Return `Future<Long>` per task, wait for completion, and aggregate in the parent—or use a proper synchronized structure if sharing is unavoidable.

## 14. Pre-Production Checklist

- **Ownership:** which state is dedicated to a request/task and which is deliberately shared?
- **Lifetime:** who creates, who cleans up, and what happens on timeout, exception, cancellation, or restart?
- **Immutability:** can data passed across layers be mutated after acceptance?
- **Concurrency:** can two threads write to the same object, and what is the synchronization contract?
- **Context:** do identity, permissions, and correlation IDs follow the right request across async boundaries?
- **Resources:** are thread pools, HTTP clients, and caches shared safely and with bounds?
- **Durability:** what data must survive retries/restarts, and how is duplicate processing prevented?
- **Verification:** have parallel calls, interleaved failures, and mutated-input cases been tested?
- **Maintainability:** can others determine where state lives and who may mutate it solely from code/contracts?

Isolating state per request or task **eliminates a subtle source of bugs**: data from independent executions accidentally interfering with one another. In **CODE_QUALITY_FUNDAMENTALS**, good design means not only avoiding race conditions, but also making data ownership clear, keeping tests isolatable, and limiting blast radius during changes. Sharing resources that should be shared while keeping **private data in its proper scope and lifetime** is a foundation for code that is reliable, understandable, and easy to change.

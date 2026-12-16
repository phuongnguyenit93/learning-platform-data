# Managing Resources in Multi-Branch Graphs

A graph composed of multiple `CompletableFuture` instances can execute multiple branches concurrently. Each branch may use threads, connections, response bodies, buffers, file handles, timers, or concurrency permits. As branch counts rise, total resource consumption increases; when one branch fails or times out, remaining branches may keep running and continue holding resources.

Therefore, graph design cannot describe only how data flows and depends on other data. It must also specify **who owns each resource, how long it lives, which branches share it, and where it is released**. Closing a resource too early can cause another branch to read from a closed response or stream. Releasing too late or forgetting to release gradually exhausts pools, queues, and memory.

This lesson belongs to the **CompletableFuture** chapter of the **DATAFLOW_PROGRAMMING** module. It focuses on resource ownership and lifetime, executor lifecycles, connection pools, branch-local resources, fan-out and resource budgets, bounded queues, cleanup across multi-branch completion or failure, cancellation/timeouts, semaphores, and admission control. The Java 17 example bounds in-flight orders, runs two independent branches, and releases the permit only after both branches genuinely finish.

## 1. Resources in a Completion Graph

A resource is anything finite that requires lifecycle management or must be released after use.

| Resource Category | Examples | Risks in multi-branch graphs |
| --- | --- | --- |
| Thread/executor | I/O pool, CPU pool, scheduler | Exhausted workers, growing queues, starvation |
| Connection | JDBC connection, HTTP connection | Pool exhaustion, blocked requests |
| Response/resource handle | HTTP response body, `ResultSet`, cursor | Socket leaks or reading after close |
| Memory/buffer | Batches, byte arrays, queues, aggregation state | Heap growth, GC pressure, OOM |
| File/storage | File handles, temp files, spill files | File descriptor leaks, full disks |
| Permit/quota | Semaphores, rate-limit tokens | Permit leaks or exceeding concurrency limits |
| Timer/task | Scheduled timeouts, retry tasks | Timers outliving the operation |
| Transaction/state | DB transactions, locks, state handles | Long-held locks, transaction timeouts |

A branch does not hold only resources it opens directly. It can also retain resources indirectly through objects, callbacks, or incomplete futures. For example, a callback closing over a response body can keep both the response and its connection alive until the callback completes.

### 1.1. Futures Do Not Manage Resources Automatically

`CompletableFuture` manages completion states and dependency relationships. It does not inherently know:
- Who created a connection pool.
- When a response body must close.
- Whether a stream can be read concurrently by multiple branches.
- Whether a timeout should abort a socket or merely end the future.
- Whether an executor belongs to the graph or the entire application.
- Whether a permit should be released when the future completes or when actual I/O stops.

Those responsibilities must live in the resource-owning component or in a resource scope with an explicit lifecycle.

## 2. Resource Ownership and Lifetime Scopes

Before building a graph, define the scope of every resource.

| Scope | Examples | Typical Owner |
| --- | --- | --- |
| Application | HTTP client pools, database pools, shared schedulers | Application/container |
| Graph/job | Job-dedicated executors, graph-level caches | Graph runtime or job manager |
| Request/flow | Semaphore permits, request contexts, deadlines | Request coordinator |
| Branch/stage | Response bodies, `ResultSet`s, temporary buffers | Branch that creates and consumes them |
| Operation | File handles, transactions, locks | Function executing the operation |

A crucial principle is that **the component creating a resource or granted ownership decides who closes it**. Components that merely borrow resources must never unilaterally close shared resources.

Examples:
- The application creates an HTTP client using a shared connection pool. Each branch borrows the client to send requests; branches do not close the client after each call.
- A request creates its own response body. The branch reading the body closes it once data is materialized.
- A graph runtime creates a dedicated executor. The runtime shuts down the executor when the graph stops.
- If an executor is injected by the application, the graph uses it without shutting it down.

### 2.1. Ownership Should Be Clear in APIs

A constructor accepting an `Executor` normally grants the component permission to submit tasks, not implicit authority to shut down the executor. Similarly, a method receiving a shared client does not implicitly own that client.

Clarify ownership via:
- Factory names such as `createOwnedExecutor()` and `useSharedExecutor()`.
- Separate interfaces for owners and borrowers.
- `AutoCloseable` for scopes that genuinely own resources.
- Constructor documentation stating who invokes `close()`.
- Dependency injection containers managing singletons and lifecycles.

Avoid ambiguous booleans like `closeOnShutdown` when ownership can be modeled explicitly.

## 3. Resource Lifetimes Must Cover Every Consumer

In multi-branch graphs, a resource's lifetime must extend at least until the last consumer finishes using it.

~~~mermaid
flowchart TD
    A["Acquire shared response"] --> B["Create immutable snapshot"]
    B --> C["Branch A"]
    B --> D["Branch B"]
    C --> E["All consumers finished"]
    D --> E
    E --> F["Release response"]
~~~

Two common approaches exist:

1. **Create an independent snapshot:** read the resource inside a short scope, convert required data into an immutable value, and close the resource. Branches use the snapshot without depending on the closed handle.
2. **Retain the resource across branches:** use an owner/coordinator that tracks all consumers and closes the resource only once all consumers finish, even if one branch fails.

The first approach is typically simpler and safer when data fits in memory. The second suits large streams or uncopyable resources, though reference/lifetime tracking requires strict care.

### 3.1. Premature-Close Bug

Incorrect example:

~~~java
InputStream stream = openResponse();
try (stream) {
    return CompletableFuture.supplyAsync(() -> parse(stream), ioExecutor);
}
~~~

The method closes `stream` as soon as it returns the future. The supplier may start executing later, by which time the stream is already closed.

A correct pattern places the resource scope inside the supplier:

~~~java
CompletableFuture<Document> document =
    CompletableFuture.supplyAsync(() -> {
        try (InputStream stream = openResponse()) {
            return parseAndMaterialize(stream);
        } catch (IOException error) {
            throw new CompletionException(error);
        }
    }, ioExecutor);
~~~

The future completes only after the supplier has parsed the data and closed the stream. Downstream branches receive a `Document` independent of the stream.

### 3.2. Never Return Already-Closed Handles

Avoid reading responses inside `try-with-resources` and returning `InputStream`, `ResultSet`, `Stream<T>`, or cursors outside that scope. When returning data asynchronously:
- Materialize into value objects or batches.
- Return an abstraction with explicit ownership, such as `AsyncCloseableResource`.
- Or keep the resource open until the final consumer finishes and close at the coordinator.

## 4. Fan-Out Increases Resource Consumption

One request can spawn multiple independent branches. If each request creates `b` branches and there are `n` concurrent requests, operations can reach:

\[
inFlightOperations \approx n \times b
\]

If each branch launches `k` additional parallel sub-operations, task counts grow further. A graph with fan-out 4, 100 concurrent requests, and 2 sub-requests per branch can generate up to 800 pending or active operations.

That is why bounding concurrency on individual branches alone is often insufficient. Budgets are needed at both request/graph and dependency levels.

### 4.1. Resource Budgets

A budget may specify:

| Resource | Example Budget | Scope |
| --- | --- | --- |
| In-flight orders | 64 | Entire pipeline |
| Concurrent HTTP requests | 32 | Single downstream service |
| JDBC connections | Matched to pool size | Entire application |
| I/O task queue | 256 tasks | I/O executor |
| CPU workers | Near core count | CPU executor |
| Buffer per request | 1 MiB | Request scope |
| Retries | Max 3 attempts | One logical operation |

Numbers must come from load testing, latency, and dependency capacity. Never copy example figures into production unmeasured.

### 4.2. Fan-Out and Tail Latency

When a result requires every branch to complete, completion time is dominated by the slowest branch. As branch counts increase, the probability that at least one branch stalls increases too. Hence, fan-out amplifies both resource usage and tail latency.

Evaluate:
- Do all branches genuinely need to be called?
- Can data be filtered or cached before fanning out?
- Can requests be batched?
- Can branches share a common deadline?
- Can optional branches use fallbacks?
- Should requests be throttled per tenant or key?

## 5. Executor Lifecycles and Ownership

Executors are long-lived resources. Never create a new thread pool per record or per callback.

### 5.1. Shared Executors vs. Graph-Owned Executors

**Application-shared executors**
- Created at application startup.
- May be used by multiple graphs.
- Graphs must not shut down the executor upon completion.
- The application/container handles shutdown on stop.

**Graph-owned executors**
- Created inside the graph runtime.
- Not shared outside the graph without an explicit contract.
- The graph runtime shuts down the executor on stop.
- Must drain or cancel running tasks per shutdown policy.

Never shut down `ForkJoinPool.commonPool()`, as it is a process/runtime-wide shared resource.

### 5.2. Ordered Shutdown

When stopping a graph:
1. Stop accepting new requests/inputs.
2. Stop launching new branches and new retries.
3. Allow in-flight operations to finish within a grace period.
4. Cancel remaining operations once the shutdown deadline expires.
5. Close graph-owned resource scopes, clients, and schedulers.
6. Shut down graph-owned executors.
7. Await termination and log any tasks that refused to stop.

Never close HTTP or database clients while operations using those clients have not yet stopped or been cancelled via client APIs.

### 5.3. Executor Shutdown Example

~~~java
static void shutdownExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException error) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

`shutdownNow()` merely requests termination and typically sends interrupts to running workers. It does not guarantee a JDBC driver, HTTP client, or interrupt-ignoring code stops immediately. Each dependency still needs its own timeout and cancellation mechanism.

## 6. Bounded Executors and Admission Control

A fixed thread pool created via `Executors.newFixedThreadPool()` uses an unbounded queue. If producers submit faster than workers process, the queue grows continuously despite fixed worker counts.

For bounded workloads, use a `ThreadPoolExecutor` with a bounded queue:

~~~java
ExecutorService ioExecutor = new ThreadPoolExecutor(
    8,
    16,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(256),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

When the queue fills, `AbortPolicy` rejects tasks with `RejectedExecutionException`. The completion graph must turn rejections into observable failures so callers retry or return overload responses per policy.

### 6.1. Do Not Hide Overload Behind Unbounded Queues

Huge queues merely postpone overload. They do not raise dependency throughput. Longer queues mean longer wait times and more objects pinned in memory.

Measure:
- Queue depth.
- Queue wait time.
- Active workers.
- Rejected task counts.
- In-flight operations.
- Completion latency.

### 6.2. Per-Dependency Bulkheads

If the customer service slows down, it must not consume all resources and starve inventory or payment operations. Use separate executors or semaphores per dependency.

Bulkheads isolate failures:
- Customer calls get their own quota.
- Inventory calls get their own quota.
- Payment calls get their own quota.
- Each pool has independent timeouts, queues, and metrics.

However, creating too many tiny pools increases thread counts and operational complexity. Split pools only when isolation or distinct capacity policies are needed.

## 7. Managing Connection Pools and Shared Clients

HTTP clients and database pools are designed to be long-lived and shared. Creating a new client inside every branch spawns excessive connections, TLS handshakes, and management threads.

Recommendations:
- Create clients/pools at application scope.
- Configure max connections and per-route limits.
- Configure connection timeouts, response timeouts, and idle eviction.
- Bound concurrent requests to downstream capacity.
- Close response bodies/statements/result sets within their branch scope.
- Close clients only when the client owner stops.

### 7.1. Connection Leases and Response Bodies

A response body can retain a leased connection from the pool until the body is fully consumed or closed. Reading only the status code and discarding the body can exhaust pool connections even though requests returned responses.

Branches should read or close response bodies within the same scope:

~~~java
Customer loadCustomer(String customerId) throws IOException {
    HttpResponse<InputStream> response = httpClient.send(
        buildRequest(customerId),
        HttpResponse.BodyHandlers.ofInputStream()
    );
    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new IOException("Customer lookup failed");
        }
        return decodeCustomer(body);
    }
}
~~~

This illustrates response ownership. Concrete implementations must ensure the body stream closes on all paths, including error status codes and decoding exceptions.

### 7.2. Database Transactions and Connections

Never keep a transaction open while waiting on external services. Long transactions hold connections, locks, and snapshots, causing contention.

A safer pattern:
1. Read needed data in a short transaction.
2. Commit/close the transaction.
3. Call independent services.
4. Open a new transaction to write results if needed.
5. Use optimistic versions, idempotency, or an outbox to handle races between the two phases.

Never pass `Connection`, `ResultSet`, or lazy ORM entities attached to a closed session across branch boundaries.

## 8. Per-Branch Resource Scopes

Each branch should own resources dedicated strictly to that branch:
- Open file/response/cursor.
- Read and convert data into an independent value.
- Close the resource in `finally` or `try-with-resources`.
- Complete the future after cleanup finishes.

When a resource must be shared, share materialized data or introduce an owner managing shared lifetime.

A `thenApply` callback is not an automatic resource scope. If a callback opens a file or response, it must still close that resource whether it succeeds or throws.

### 8.1. Cleanup in Completion Callbacks

`whenComplete` can release a resource tied to a future:

~~~java
CompletableFuture<Result> observed =
    operation.whenComplete((value, error) -> releasePermit());
~~~

Cleanup callbacks should be short, non-blocking, and never throw exceptions. If a `whenComplete` callback throws, dependent stages can become exceptional even if the preceding operation succeeded. For complex cleanup, record cleanup errors separately and preserve the primary failure—for instance by attaching cleanup exceptions as suppressed exceptions.

### 8.2. Never Close Resources in Branches That Do Not Own Them

If two branches read an immutable snapshot, neither branch should close anything the other still needs. If two branches share a resource handle, use reference counting or a coordinator. Avoid having multiple branches call `close()` on one handle unless the contract guarantees idempotent, thread-safe closing.

## 9. allOf as a Completion Barrier for Cleanup

In a multi-branch graph, `CompletableFuture.allOf()` serves as a barrier signaling that all branch futures have completed. This helps when a resource scope or permit may be released only after every branch ends.

~~~java
CompletableFuture<Void> branchesFinished =
    CompletableFuture.allOf(customerFuture, inventoryFuture);

branchesFinished.whenComplete((ignored, error) -> releaseRequestResources());
~~~

`allOf` does not return branch results. It completes after all input futures complete; if any branch is exceptional, the barrier also completes exceptionally. Use `whenComplete` to run cleanup regardless of whether the barrier succeeded or failed.

### 9.1. Barriers Do Not Automatically Cancel Remaining Branches

If the customer branch fails, the inventory branch is not automatically cancelled. `allOf` still waits for all input futures to settle before the barrier completes. This benefits cleanup because the coordinator does not close resources while another branch runs, though it also means a hung branch can hold permits and resources for a long time.

Combine:
- Per-dependency deadlines.
- Overall request timeout.
- Cancellation signals to actual operations.
- In-flight bounds.
- Metrics for branches continuing after request timeout.

### 9.2. Cleanup Must Run Even When the Graph Fails

Do not attach cleanup solely to `thenApply` on the success path. Use `whenComplete`, `handle`, or `try/finally` in the owner to clean up when:
- All branches succeed.
- One or more branches fail.
- Callers cancel the graph once cancellation reaches related operations.
- Deadlines expire.
- Executors reject tasks.

Ensure single cleanup through explicit ownership; avoid letting two branches release the same permit.

## 10. Failures, Fail-Fast, and Cleanup

When one branch fails, the graph can:
- Fail-fast and ask remaining branches to stop.
- Wait for all branches to collect errors and clean up.
- Apply fallbacks to optional branches.
- Emit partial results if allowed by contract.

No single policy fits every graph. For example, inventory checks may be mandatory while recommendations are optional.

### 10.1. Fail-Fast Does Not Mean All Operations Have Stopped

A dependent future can complete exceptionally early while an underlying HTTP request or JDBC call is still running. If callers observe the error and immediately close clients or release permits, remaining operations might access closed resources or breach concurrency budgets.

Separate two concepts:
- **Result completion:** callers have received the result or error.
- **Resource quiescence:** all actual operations have stopped and resources are safe to release.

These two moments can differ. Coordinators must wait for resource quiescence before closing pools or releasing permits safely.

### 10.2. Collecting Multiple Errors

When diagnosing all branch failures, map each branch into a result holding success/error and wait on `allOf`. That prevents losing the second branch's error information simply because the first branch failed.

Never turn errors into fake successes. Preserve error categories, branch names, and correlation IDs in the aggregated outcome.

## 11. Binding Cancellation and Timeouts to Real Resources

`CompletableFuture.cancel()` transitions the future to cancelled without guaranteeing external operations stop. An HTTP request may keep running on its socket; a JDBC query may keep running in the driver; a supplier may ignore interrupts.

To make cancellation effective:
- Retain request or statement handles.
- Use client cancel/abort APIs.
- Configure connect/read/query timeouts.
- Propagate cancellation tokens across layers.
- When operations end, close bodies/statements and return connections.
- Release permits only once operations actually stop.

### 11.1. Per-Dependency Timeouts vs. Overall Deadlines

A request may have a 2-second deadline. Avoid giving each independent branch a fresh 2-second timeout and letting branches keep running after the overall deadline expires.

Propagate one shared deadline:
- How much time remains for customer?
- How much time remains for inventory?
- How much time remains for combine and validation?
- Should payment even start if only 50 ms remain?

Stage timeouts control when futures complete. Client timeouts control how long sockets/connections stay held. Both are required for real I/O.

## 12. Semaphores and Permit Lifetimes

Semaphores commonly cap concurrent requests/operations. Every `acquire()` must pair with exactly one `release()`.

Common bugs:
- Releasing on the success path while forgetting the failure path.
- Releasing immediately when an outer future times out while real I/O is still running.
- Releasing twice when both a branch and coordinator claim permit ownership.
- Failing to release if task submission is rejected by an executor.
- Holding a permit while awaiting an operation no longer needed.

### 12.1. Choosing Permit Scope

If a permit limits a logical request spanning two branches, hold the permit until both branches genuinely end. If a permit limits a single HTTP call, acquire/release inside the HTTP adapter strictly for that call.

Do not use a request-level semaphore as a substitute for connection pool limits; those resources have different scopes.

### 12.2. tryAcquire and Overload Policies

`tryAcquire()` fails fast when quotas are exhausted, allowing systems to signal overload instead of queueing unboundedly. Callers can:
- Return an overload / retry-after error.
- Enqueue requests in a bounded queue.
- Retry upstream with exponential backoff.
- Shed fan-out or enter degraded mode.

Never retry immediately in a tight loop when a semaphore is out of permits; that worsens overload.

## 13. Schedulers, Timers, and Temporary Resources

Beyond executors running business callbacks, graphs may allocate:
- Timeout timers.
- Retry timers.
- Periodic refreshes.
- Delayed retries.
- Temporary or spill files.
- Metrics/tracing spans.

Cancel timers when an operation ends if they are no longer needed. A retry timer retaining a closure can pin large request payloads and object graphs in memory.

Temporary files require:
- Clear ownership.
- Unique names/namespaces.
- Cleanup across success, failure, cancellation, and shutdown.
- TTLs/quotas to sweep orphaned files after crashes.
- Never deleting files before the last consumer finishes reading.

Do not assume `whenComplete` callbacks always run if a process is killed or power fails. External resources like temp files need startup cleanup or TTLs.

## 14. Resource Graph vs. Dependency Graph

Data dependencies define which values are required before computing the next step. Resource dependencies define who holds resources and when they can be released.

~~~mermaid
flowchart LR
    subgraph Data["Data dependency"]
      A["Customer future"] --> C["Combine"]
      B["Inventory future"] --> C
    end
    subgraph Resources["Resource lifetime"]
      P["Shared I/O pool"] --> A
      P --> B
      Q["Request permit"] --> A
      Q --> B
      A --> R["All branches complete"]
      B --> R
      R --> X["Release permit"]
    end
~~~

A graph may have two data-independent branches that share one pool. If one branch holds a connection too long, the other branch can stall even with no edge between them in the data dependency graph.

Review both maps side by side:
- Data graph: nodes, edges, completion dependencies.
- Resource graph: owners, consumers, quotas, acquisition points, and release points.

## 15. Java 17 Example: Bounding Resources in a Two-Branch Graph

The example below bounds active orders with a semaphore. Customer and inventory load in parallel and merge on a CPU executor. Each client adapter closes its own response/cursor before returning an independent value. The permit is released only once both branches and the combine step finish, even if a branch fails.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class ResourceManagedGraph {
    public record Item(String sku, int quantity) {}

    public record Order(
        String orderId,
        String customerId,
        List<Item> items
    ) {
        public Order {
            items = List.copyOf(items);
        }
    }

    public record Customer(String id, boolean active) {}
    public record Inventory(boolean available) {}

    public record OrderContext(
        Order order,
        Customer customer,
        Inventory inventory
    ) {}

    public interface CustomerGateway {
        // Returns a materialized value; implementations must close response bodies.
        Customer load(String customerId);
    }

    public interface InventoryGateway {
        // Returns a materialized value; implementations must close cursors/responses.
        Inventory check(List<Item> items);
    }

    public static final class Pipeline {
        private final CustomerGateway customers;
        private final InventoryGateway inventory;
        private final Executor ioExecutor;
        private final Executor cpuExecutor;
        private final Semaphore inFlightOrders;
        private final Duration resultTimeout;

        public Pipeline(
                CustomerGateway customers,
                InventoryGateway inventory,
                Executor ioExecutor,
                Executor cpuExecutor,
                int maximumInFlightOrders,
                Duration resultTimeout) {
            this.customers = Objects.requireNonNull(customers);
            this.inventory = Objects.requireNonNull(inventory);
            this.ioExecutor = Objects.requireNonNull(ioExecutor);
            this.cpuExecutor = Objects.requireNonNull(cpuExecutor);
            this.resultTimeout = Objects.requireNonNull(resultTimeout);

            if (maximumInFlightOrders < 1 || resultTimeout.isNegative()
                    || resultTimeout.isZero() || resultTimeout.toMillis() < 1) {
                throw new IllegalArgumentException("Invalid resource limits");
            }

            this.inFlightOrders = new Semaphore(maximumInFlightOrders);
        }

        public CompletableFuture<OrderContext> process(Order order) {
            Objects.requireNonNull(order);

            if (!inFlightOrders.tryAcquire()) {
                return CompletableFuture.failedFuture(
                    new RejectedExecutionException(
                        "Order processing capacity is full"
                    )
                );
            }

            CompletableFuture<Customer> customer = submit(
                () -> customers.load(order.customerId()),
                ioExecutor
            );

            CompletableFuture<Inventory> stock = submit(
                () -> inventory.check(order.items()),
                ioExecutor
            );

            CompletableFuture<OrderContext> combined = customer.thenCombineAsync(
                stock,
                (customerValue, inventoryValue) ->
                    new OrderContext(order, customerValue, inventoryValue),
                cpuExecutor
            );

            // Wait for both I/O branches and the CPU combine stage before releasing.
            CompletableFuture.allOf(customer, stock, combined)
                .whenComplete((ignored, error) -> inFlightOrders.release());

            // Apply the caller deadline to a copy so timeout does not release the permit early.
            return combined.copy()
                .orTimeout(resultTimeout.toMillis(), TimeUnit.MILLISECONDS);
        }

        private static <T> CompletableFuture<T> submit(
                Supplier<T> operation,
                Executor executor) {
            try {
                return CompletableFuture.supplyAsync(operation, executor);
            } catch (RejectedExecutionException rejected) {
                return CompletableFuture.failedFuture(rejected);
            }
        }
    }

    public static ExecutorService newBoundedIoExecutor() {
        return new ThreadPoolExecutor(
            8,
            16,
            30,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    public static void main(String[] args) {
        ExecutorService ioPool = newBoundedIoExecutor();
        ExecutorService cpuPool = new ThreadPoolExecutor(
            Runtime.getRuntime().availableProcessors(),
            Runtime.getRuntime().availableProcessors(),
            0,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(128),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            CustomerGateway customers =
                customerId -> new Customer(customerId, true);

            InventoryGateway inventory =
                items -> new Inventory(true);

            Pipeline pipeline = new Pipeline(
                customers,
                inventory,
                ioPool,
                cpuPool,
                64,
                Duration.ofSeconds(2)
            );

            Order order = new Order(
                "order-42",
                "customer-7",
                List.of(new Item("sku-9", 2))
            );

            OrderContext context = pipeline.process(order).join();
            System.out.println(context);
        } finally {
            shutdown(ioPool);
            shutdown(cpuPool);
        }
    }

    private static void shutdown(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                executor.awaitTermination(10, TimeUnit.SECONDS);
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

### 15.1. Why Is the Permit Released at allOf?

An order spawns two branch operations and one CPU combine stage. The permit is held until both I/O branches and the combine stage complete. Attaching `release()` only to the caller-observed future would allow an outer timeout to release the permit before branch I/O genuinely stopped. Releasing immediately on timeout would let the pipeline admit new orders while old requests still hold connections and workers.

`allOf(customer, stock, combined)` serves as the lifecycle barrier across both branches and the combine step. `orTimeout` applies to `combined.copy()`, so callers can receive a timeout while the underlying futures and operations settle, and the permit stays held until every related stage finishes. If one branch fails early while the other keeps running, the barrier waits for the remaining branch.

### 15.2. Why Does submit Catch RejectedExecutionException?

Bounded executors reject tasks when queues are full or shut down. The helper turns submission failures into failed futures so the graph preserves a single completion path. `allOf` then observes the completion state of both branches and releases the permit.

If the executor rejects both branches immediately, two failed futures complete and the permit is released. If one branch starts while the other is rejected, the barrier waits for the running branch to finish.

### 15.3. Limitations of the Example

- `CustomerGateway` and `InventoryGateway` must close internal responses/cursors before returning values.
- Executors are created in `main`, so `main` owns and shuts them down. When injecting application-shared executors, the pipeline must not shut them down.
- Timeouts apply to the combined future; they do not cancel running operations automatically.
- If a branch hangs forever, `allOf` never completes and the permit stays held. Client-level timeouts/cancellation are mandatory in real implementations.
- The semaphore limits order concurrency, not per-dependency connection, queue, or request limits.
- Adding a payment branch requires expanding the permit/resource scope to cover payment or allocating a separate budget.

## 16. Testing Lifecycle and Cleanup

Resource management must be tested across success, failure, timeout, and cancellation paths.

| Scenario | What to Verify |
| --- | --- |
| Both branches succeed | Permit releases exactly once after both complete |
| Branch A fails, branch B running | Permit is not released before B finishes |
| Executor rejects one branch | Failure propagates and permit releases cleanly |
| Combined future times out | Result times out; branches remain tracked until stopped |
| Caller cancels result | Verify whether real operations receive cancellation |
| Response decoding fails | Response body still closes |
| DB query fails | `ResultSet`, statement, and connection are released |
| Graph shutdown | Rejects new inputs; running tasks drain/cancel |
| Application shutdown | Shared clients/executors close after dependent graphs |
| Temp file on crash | Startup cleanup or TTL sweeps orphaned files |
| Cleanup callback throws | Cleanup error recorded without masking primary error |
| Full queue | Rejection/overload observed and handled |

### 16.1. Checking for Permit Leaks

Inspect available permits before and after a test batch. Once all branches finish, available permits must return to the initial count. Tests should force supplier throws, executor rejections, and timeouts rather than covering only happy paths.

### 16.2. Fault Injection

Deliberately inject conditions:
- Delay one branch so the other finishes first.
- Throw an exception after acquiring a resource.
- Interrupt the network before finishing reading a response body.
- Exhaust connection pools.
- Fill executor queues.
- Cancel a request mid-query.
- Shut down runtime while multiple branches are in flight.

Verify resource and permit counts return to expected baselines once operations actually stop.

## 17. Observing Resource Pressure

Emit metrics tagged by graph, branch, and dependency:

| Metric | Meaning |
| --- | --- |
| `executor_active_threads` | Active running workers |
| `executor_queue_depth` | Queued tasks |
| `executor_rejected_total` | Rejected tasks |
| `in_flight_graphs` | Active graphs/requests |
| `branch_in_flight` | Running operations per branch |
| `semaphore_available_permits` | Remaining capacity |
| `http_pool_leased` | Connections currently leased |
| `http_pool_pending` | Requests waiting for a connection |
| `db_pool_active` | Active DB connections |
| `db_pool_pending` | Requests waiting for a DB connection |
| `buffer_bytes` | Retained memory buffers |
| `open_file_handles` | Open file handles |
| `cleanup_failures_total` | Errors releasing resources |
| `cancelled_but_running` | Operations still running after cancellation/timeout |

Also measure the duration between result timeout and actual branch completion. Large gaps show cancellation is not reaching dependencies or operations retain resources too long.

Never use high-cardinality labels like `eventId`, `orderId`, or branch instance IDs. Use structured logs and traces to inspect individual requests.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a new executor per request | Unbounded thread growth | Use executors with clear owners and lifecycles |
| Shutting down an injected application executor | Breaks other graphs | Only the owner shuts down |
| Using unbounded queues | Growing heap and latency | Bounded queues and admission control |
| Closing streams right after returning future | Callbacks read closed resources | Place `try-with-resources` inside the supplier |
| Passing `ResultSet`/lazy streams across branches | Resources escape their scope | Materialize values or transfer ownership explicitly |
| Closing shared clients in each branch | Other branches fail | Application owns shared clients |
| Releasing permits on outer future timeout | Operations keep running past quota | Release when operations actually stop |
| Cleaning up only in `thenApply` success path | Resource leaks on exceptional paths | Clean up in `finally`/`whenComplete` |
| Treating `allOf` as a cancellation manager | Remaining branches keep running | Coordinator invokes real cancellation APIs |
| Holding transactions during HTTP calls | Long-held locks and connections | Short per-phase transactions |
| Unbounded fan-out | Exponential request growth | Budgets at request and dependency scopes |
| Retrying immediately when pools are full | Worsens overload | Reject/backoff per policy |
| Ignoring close/cleanup errors | Silent leaks | Metrics/logs and suppressed exceptions |
| Assuming `cancel(true)` reliably stops I/O | Sockets/queries keep running | Client timeouts and cancellation handles |

## 19. Self-Practice Exercises

**Exercise 1 — Ownership.**

An application injects the same HTTP client into three graphs. Which graph may close the client when one request completes?

*Hint:* The application/container owns the shared client; graphs merely borrow it and must not close it per request.

**Exercise 2 — Resource Lifetime.**

A method opens an `InputStream`, launches `supplyAsync(() -> parse(stream))`, and exits `try-with-resources`. Why does this fail?

*Hint:* The stream may close before the supplier starts or finishes parsing. Move opening/reading/closing inside the supplier.

**Exercise 3 — Fan-Out Budget.**

One request spawns 5 branches, and each branch calls 3 sub-APIs. There are 40 concurrent requests. What is the maximum number of fan-out API operations if all submit concurrently?

*Hint:* 40 × 5 × 3 = 600 operations; budgets and admission control are required.

**Exercise 4 — allOf and Cleanup.**

The customer branch fails immediately while the inventory branch is still querying the DB. Can the semaphore permit be released as soon as the result future becomes exceptional?

*Hint:* No, if the permit bounds the entire logical request/branch work. Wait for the remaining operation to finish or genuinely cancel first.

**Exercise 5 — Timeout.**

`orTimeout` completed the future with `TimeoutException`. Does that mean the HTTP request stopped?

*Hint:* No. Future timeouts and HTTP client timeouts/cancellation are separate mechanisms.

**Exercise 6 — Executor Rejection.**

A bounded queue is full and the executor rejects one branch. What must the graph do?

*Hint:* Convert the rejection into a failed future, preserve the cleanup path, release the permit once, and apply caller overload/retry policy.

**Exercise 7 — Shared Transaction.**

Two branches share one JDBC `Connection` and one transaction. Can they run concurrently on the same connection?

*Hint:* Do not assume a JDBC `Connection`/transaction is safe for concurrent use. Use separate connections or serialize work under a single transaction owner.

**Exercise 8 — Shutdown.**

A graph has 20 in-flight requests when the application begins shutting down. Which sequence reduces the risk of closing resources still in use?

*Hint:* Stop accepting new requests, drain within a grace period, cancel remaining operations, wait for branches to stop, then close clients/pools/executors per ownership.

## Conclusion

Multi-branch graphs increase concurrency and consumption of threads, connections, buffers, file handles, timers, and other resources. To manage them safely, define owners and lifetimes for every resource, keep short-lived resources inside branch scopes, share clients/pools at application scope, and cap fan-out via bounded executors, semaphores, or admission control.

When multiple branches coexist, cleanup must wait until every related operation genuinely finishes. `allOf` provides a completion barrier without automatically cancelling still-running branches; `orTimeout` and `cancel` do not automatically free sockets, connections, or external queries. Combine client-level deadlines, real cancellation, cleanup across all success/failure paths, and resource-pressure metrics so graphs recover cleanly without leaks or capacity overruns.

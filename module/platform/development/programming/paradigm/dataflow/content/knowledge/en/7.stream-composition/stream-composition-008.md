# Fan-Out and Fan-In Aggregation

## 1. Why Fan Out and Then Aggregate Results?

In **Dataflow Programming**, a task receives data from upstream tasks and emits results to downstream tasks. Some workloads can be split into multiple independent branches: a single quote request needs to read product pricing, check inventory, assess risk, and estimate delivery time. We want these branches to run concurrently to reduce latency, and then aggregate their results into a single decision.

This pattern is commonly called **fan-out/fan-in**, **fork-join**, or **scatter-gather**:

- **Fan-out:** sending one request or dataset to multiple processing branches.
- **Branch processing:** each branch performs a computation or query with its own input/output contract.
- **Fan-in:** collecting and combining branch results into a unified output.

Fan-out and fan-in describe the graph's data dependency structure. They do not automatically ensure parallel execution, dictate failure handling when a branch errors, or cap pending work. Those behaviors must be defined through schedulers, executors, error policies, and backpressure.

This lesson belongs to the **Stream Composition** chapter of the **DATAFLOW_PROGRAMMING** module. We move from graph structure to aggregation strategies, correlation keys, error handling, and Java **CompletableFuture** implementations. Examples use an order-quoting system to clarify practical design decisions.

After this lesson, you should be able to:

1. Recognize when to broadcast, route, or partition data across branches.
2. Design fan-in points with all-of, any-of, first-success, quorum, or partial-result policies.
3. Correlate results belonging to the same request even when branches finish out of launch order.
4. Define timeouts, error handling, cancellation, and behavior when a branch returns no result.
5. Bound concurrency, queues, and aggregated result size.
6. Write a testable, observable Java pipeline with explicit error handling.

## 2. The Fan-Out / Fan-In Model

Suppose an API receives a quote request structured as:

```text
QuoteRequest(orderId, sku, quantity, destination)
```

To return a quote, the system needs four independent results after validation:

- Current price of the SKU.
- Available stock quantity.
- Order risk assessment result.
- Estimated delivery time.

Logical graph:

```mermaid
flowchart TD
    A[QuoteRequest] --> B[Validate request]
    B --> C[Fetch price]
    B --> D[Check inventory]
    B --> E[Assess risk]
    B --> F[Estimate delivery]
    C --> G[Aggregate results]
    D --> G
    E --> G
    F --> G
    G --> H[Quote decision]
```

The four branches depend only on the validated request. They do not need to wait on each other. Once sufficient results arrive under the chosen policy, the aggregation node produces a decision. If the request fails validation, downstream branches are not launched.

### 2.1. What Dependencies Does Fan-Out Create?

An input node can produce multiple outgoing edges:

```text
                  ┌──> Branch A
Input ── Validate ├──> Branch B
                  ├──> Branch C
                  └──> Branch D
```

This can express several distinct patterns:

- The same record is sent to **all branches** so each executes a different computation.
- A record is **routed to one matching branch** based on data type or condition.
- A batch is **split into partitions** so multiple workers process different slices.
- One request spawns independent sub-queries whose results are gathered at the fan-in node.

These patterns are not interchangeable. If a transaction requires both an inventory check and a risk check, routing to just one branch is wrong. Conversely, if each record belongs to a single processing path, broadcasting to all branches causes redundant work or duplicate side effects.

### 2.2. Fan-In Is a Contracted Operation

Each branch's result must identify itself and carry a clear structure so the aggregation node knows which request it belongs to:

```text
BranchResult(
    requestId,
    branchName,
    outcome,
    value,
    error,
    completedAt
)
```

A fan-in contract must answer:

- Are results required from **all** branches or only a subset?
- Does one branch failing fail the entire request?
- Can partial results be returned?
- When is a result considered expired?
- Will late results arriving after a decision is emitted be dropped, logged, or generate a new version?
- Must branch order be preserved in the result, or is a named map of branch results sufficient?

Without a contract, code easily mixes up results, waits forever, or decides based on incomplete data.

## 3. Distinguishing Broadcast, Routing, and Partitioning

| Strategy | How it works | Example | Questions to resolve |
|---|---|---|---|
| Broadcast / multicast | Sends the same input to multiple branches | Price, stock, and risk all read one order | Which branch is permitted to perform side effects? |
| Routing | Selects a branch based on condition | Domestic orders take domestic shipping branch | What happens if no branch matches? |
| Partitioning / sharding | Splits records into processing groups | Shard orders by **orderId** across workers | Is per-key ordering preserved? |
| Replication | Creates copies for availability or multiple consumers | Send events to audit and analytics | Are duplicates handled safely? |
| Speculative fan-out | Sends equivalent requests, picks best/first valid result | Query two replicas, use first valid response | How are remaining requests cancelled and side effects prevented? |

### 3.1. Broadcasting the Same Data Does Not Mean Safe Sharing

If multiple branches share the same mutable object, one branch mutating it affects others. For example:

```java
Map<String, Object> payload = new HashMap<>();
// Branch A and Branch B both hold references to payload.
```

If Branch A inserts **riskScore** while Branch B concurrently reads or modifies **customerTier**, behavior becomes thread-order dependent and non-deterministic.

Safer designs:

- Use immutable records / value objects.
- Give each branch a DTO containing only the fields it needs.
- Copy mutable structures at branch boundaries when necessary.
- Prevent branches from reading sensitive fields or performing unauthorized side effects.

Broadcast also multiplies total work. One request fanning out into four branches creates at least four units of work; if branches fan out further, task counts can grow exponentially unless capped.

### 3.2. Routing and Partitioning Must Use Meaningful Keys

Routing answers **which processing path a record belongs to**; partitioning answers **which worker/partition receives the record**. Keys like region, eventType, tenantId, or accountId work, provided:

- Key values are normalized consistently.
- Routing label sets are validated at ingress.
- Untrusted input cannot bypass access controls.
- Hot keys do not overload a single worker.
- Partition count changes include a state migration plan.

To correlate results for a single request, `requestId` or `correlationId` works well for pairing results, though it is not necessarily a good sharding key.

## 4. Common Fan-In Patterns

Fan-in has more than one waiting strategy. The aggregation policy must match business semantics.

### 4.1. All-Of: Waiting for All Mandatory Branches

All-of creates a decision only after all required branches finish. For example, a quote requires valid price, stock, and delivery estimate.

```mermaid
flowchart LR
    A[Price] --> J{All required?}
    B[Stock] --> J
    C[Delivery] --> J
    J -->|Yes| O[Build quote]
    J -->|One failed| E[Failure policy]
```

Advantage: complete, easy-to-interpret results. Drawback: latency is governed by the slowest branch; one hanging branch can stall the whole request until timeout. Enforce an overall deadline plus per-dependency timeouts.

In Java, **CompletableFuture.allOf(...)** completes once all component futures finish; if any future fails, the combined future completes exceptionally. It does not return a list of values; after the barrier finishes, read each component future or collect results explicitly.

### 4.2. Any-Of: Accepting the First Result

Any-of applies when branches are interchangeable alternatives, such as querying two identical replicas. However, "first to finish" and "first to succeed" are different policies.

**CompletableFuture.anyOf(a, b, c)** completes with **the first future to complete**, whether it succeeded or threw an exception. If the first branch fails, `anyOf` does not automatically wait for another branch to succeed. True first-success requires a custom coordinator that captures the first valid success, counts remaining branches, and fails only when no candidate remains.

### 4.3. First-Success: Taking the First Valid Result

Used when multiple replicas can return the same kind of answer and only one successful response is needed. Specify:

- What qualifies as success (not just HTTP 200; verify schema, version, signature, or business rules).
- Whether remaining branches are awaited if the first response is invalid.
- Whether losing branches are requested to cancel once a winner is picked.
- Whether discrepancies are detected if two valid responses differ.

First-success does not fit complementary branches like price and stock; they are not interchangeable replicas.

### 4.4. Quorum: Reaching Sufficient Valid Votes

Quorum is used when multiple branches/replicas evaluate the same input and at least `q` out of `n` valid agreements are required. For example, a risk engine may require consensus from at least 2 of 3 evaluators.

Define consensus rules, conflict resolution, failed-branch handling, and deadlines. Reaching quorum does not guarantee correctness if replicas share corrupt data or a common failing dependency.

### 4.5. Partial Result: Returning Incomplete Results

A dashboard API can return price and stock even if the delivery service is slow. The response must explicitly convey each branch's status:

| Branch | Status | Value | Meaning |
|---|---|---|---|
| Price | SUCCESS | 120.000 | Price can be displayed |
| Stock | SUCCESS | 5 | Stock can be displayed |
| Delivery | TIMEOUT | — | Delivery estimate unavailable |
| Risk | SUCCESS | LOW | Risk check completed |

Never replace a timeout with a silent default value without flagging it. Partial results must expose completeness, result timestamps, and per-branch status so clients know which actions are safe to proceed with.

### 4.6. Merge, Zip, and Aggregate Are Distinct

| Composition | How it combines | When it fits |
|---|---|---|
| Merge | Combines items from multiple sources into one stream | Merging logs from multiple sources |
| Zip | Pairs elements by position or matching index | Pairing two streams with aligned cadence/sequence |
| Join by key | Pairs elements sharing a key | Pairing price and stock by order/SKU |
| All-of barrier | Waits for a finite set of tasks to finish | Gathering multiple Futures for one request |
| Aggregate | Computes summaries/statistics from a result set | Totals, averages, grouped results |
| Combine-latest | Combines latest values per source once all have initialized | Dashboards showing most recent state |

**Do not use `zip` simply because two streams happen to emit the same number of elements.** If arrivals shift out of order or one stream drops a record, positional pairing produces wrong results. When records have business keys, keyed joins are far safer.

## 5. Correlating Results Across Multiple Branches

Branches can complete in any order. Even if Request A starts before Request B, B's results may return first; fan-in must still correlate each request accurately.

Example:

```text
Request A -> Price(A) ----------- 80 ms
          -> Stock(A) ------------------ 140 ms

Request B -> Price(B) -- 20 ms
          -> Stock(B) ------ 50 ms
```

Pairing "the first price result" with "the first stock result" mixes up requests under concurrency. Carry correlation keys across every branch:

```java
record BranchResult<T>(
    String requestId,
    String branchName,
    T value
) {}
```

The fan-in point verifies:

- Each result's `requestId` matches the request being aggregated.
- `branchName` is an expected branch without unintended duplicates.
- Result schema/version is valid.
- Result has not passed its deadline.
- Result comes from a trusted source authorized for the decision.

### 5.1. Correlation ID vs. Business Key

`correlationId` identifies a workflow execution or trace; `businessKey` identifies a business entity. One order may be processed across multiple separate requests, giving distinct correlation IDs for the same business key.

Likewise, avoid using `traceId` as an idempotency key by default: retrying the same logical action can generate a new trace/span. To prevent duplicate side effects, use a stable idempotency key derived from the business operation and appropriate version.

### 5.2. Preventing Late Results from Overwriting Newer Decisions

Suppose a dashboard already received delivery results for request version `v2`, and then a delayed `v1` response arrives. Updating strictly by callback arrival order would display stale data. Carry `requestVersion`, sequence number, or deadline and accept only results belonging to the active version.

In event-time streams, arrival timestamps do not guarantee business order; per-key sequences/versions or explicit late-event policies are required. Do not substitute `completedAt` for business version.

## 6. Designing the Aggregation Point

An aggregation node should define three parts:

1. **Input contract:** expected branches, result types, correlation key, version, and deadline.
2. **Completion policy:** all-of, first-success, quorum, or partial result; clear terminal conditions.
3. **Output contract:** overall outcome, per-branch statuses, aggregation timestamp, missing reasons, and lineage back to inputs.

Example quote decision output:

```json
{
  "requestId": "req-42",
  "requestVersion": 3,
  "status": "REVIEW",
  "branches": {
    "price": {"status": "SUCCESS", "value": 120000},
    "stock": {"status": "SUCCESS", "value": 5},
    "risk": {"status": "TIMEOUT"},
    "delivery": {"status": "SUCCESS", "value": "2 days"}
  },
  "completedAt": "2026-12-06T08:15:03Z",
  "missingRequired": ["risk"]
}
```

This is an illustrative envelope. If branch values contain sensitive fields, the API output must filter fields per access permissions. If an optional branch times out, overall status can remain `PARTIAL`; if a mandatory branch times out, business logic may transition to `REVIEW` or `FAILED`.

### 6.1. Defining Mandatory vs. Optional Branches

| Branch | Mandatory? | Error/timeout | Policy example |
|---|---|---|---|
| Price | Yes | Cannot finalize quote without price | FAILED |
| Stock | Yes | Cannot confirm quantity without stock | REVIEW |
| Risk | Yes for high-value orders | Needs human review if unassessed | REVIEW |
| Delivery estimate | Depends on product type | Can return quote without delivery schedule | PARTIAL |
| Recommendation | No | Ignore when recommendation service fails | SUCCESS_WITH_WARNINGS |

Do not let the label "optional" hide a real business dependency. If an optional branch actually determines whether a sale is permitted, treat it as mandatory for that decision.

## 7. Ordering and Determinism in Aggregation

An aggregation function may receive branch results as a list. Determine whether list order matters:

- For integer addition without overflow, order may not affect the sum.
- If aggregation picks the first item, concatenates strings, or logs an audit trail in order, input order changes the result.
- With floating-point numbers, addition results can differ due to rounding when grouping/order changes.
- When storing multiple branch statuses, key them by `branchName` rather than array position.

**Never use thread completion order as business order.** If deterministic output is required, sort by a fixed branch list or business sequence before aggregating.

### 7.1. Aggregation Must Define Behavior for Failed Branches

Suppose price succeeds, stock errors, and risk succeeds. Options include:

- **Fail-fast:** once a mandatory branch fails, fail the request early and request cancellation of remaining branches.
- **Wait-all then decide:** collect every branch status before deciding; useful when full diagnostics are needed.
- **Partial result:** emit results with per-branch statuses without pretending completeness.
- **Fallback:** call an alternate source or cached data if permitted by business rules, marking the origin.
- **Retry:** retry only likely-transient errors within deadline and attempt caps.

Pick one default policy per request type; prevent individual branches from silently converting errors into seemingly valid values.

## 8. Java 17 Example: Fan-Out and All-Of Aggregation

The following example uses `CompletableFuture` and standard JDK APIs. A request fans out into three independent tasks: fetching price, checking stock, and assessing risk. Each branch has a timeout and wraps outcomes into `BranchResult`, so the aggregator receives full success or error status instead of losing information to exceptional completion.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class FanOutFanInDemo {
    record Request(String requestId, String sku, int quantity) {}

    record BranchResult<T>(
        String branch,
        T value,
        Throwable error
    ) {
        boolean succeeded() {
            return error == null;
        }
    }

    record Decision(
        String requestId,
        String status,
        long total,
        List<String> details
    ) {}

    static Throwable rootCause(Throwable error) {
        while ((error instanceof CompletionException)
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    static <T> CompletableFuture<BranchResult<T>> capture(
        String branch,
        CompletableFuture<T> stage
    ) {
        return stage.handle((value, error) ->
            new BranchResult<>(branch, value,
                error == null ? null : rootCause(error)));
    }

    static long fetchPrice(String sku) {
        return 120_000L;
    }

    static boolean checkStock(String sku, int quantity) {
        return quantity <= 5;
    }

    static String assessRisk(String requestId) {
        return "LOW";
    }

    static Decision aggregate(
        Request request,
        BranchResult<Long> price,
        BranchResult<Boolean> stock,
        BranchResult<String> risk
    ) {
        List<String> details = new ArrayList<>();

        if (!price.succeeded()) {
            details.add("price: " + price.error().getClass().getSimpleName());
        }
        if (!stock.succeeded()) {
            details.add("stock: " + stock.error().getClass().getSimpleName());
        }
        if (!risk.succeeded()) {
            details.add("risk: " + risk.error().getClass().getSimpleName());
        }

        // Any mandatory branch failure -> cannot finalize quote.
        if (!price.succeeded() || !stock.succeeded() || !risk.succeeded()) {
            return new Decision(request.requestId(), "REVIEW", 0, details);
        }

        if (!stock.value()) {
            details.add("insufficient stock");
            return new Decision(request.requestId(), "REJECTED", 0, details);
        }

        if (!"LOW".equals(risk.value())) {
            details.add("risk requires manual review");
            return new Decision(request.requestId(), "REVIEW", 0, details);
        }

        long total = Math.multiplyExact(price.value(), request.quantity());
        return new Decision(request.requestId(), "APPROVED", total, details);
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(3);

        try {
            Request request = new Request("req-42", "SKU-7", 2);

            // Fan-out: launch three independent branches.
            CompletableFuture<Long> priceStage =
                CompletableFuture.supplyAsync(
                    () -> fetchPrice(request.sku()), pool)
                    .orTimeout(2, TimeUnit.SECONDS);

            CompletableFuture<Boolean> stockStage =
                CompletableFuture.supplyAsync(
                    () -> checkStock(request.sku(), request.quantity()), pool)
                    .orTimeout(2, TimeUnit.SECONDS);

            CompletableFuture<String> riskStage =
                CompletableFuture.supplyAsync(
                    () -> assessRisk(request.requestId()), pool)
                    .orTimeout(2, TimeUnit.SECONDS);

            // Turn each branch's error into structured data.
            CompletableFuture<BranchResult<Long>> price =
                capture("price", priceStage);
            CompletableFuture<BranchResult<Boolean>> stock =
                capture("stock", stockStage);
            CompletableFuture<BranchResult<String>> risk =
                capture("risk", riskStage);

            // All-of barrier: wait for every BranchResult to finish.
            CompletableFuture<Void> barrier =
                CompletableFuture.allOf(price, stock, risk);

            CompletableFuture<Decision> decision = barrier.thenApply(
                ignored -> aggregate(
                    request, price.join(), stock.join(), risk.join()));

            System.out.println(decision.join());
            // Decision[requestId=req-42, status=APPROVED,
            //          total=240000, details=[]]
        } finally {
            pool.shutdown();
        }
    }
}
```

Save as **FanOutFanInDemo.java**, compile with **javac FanOutFanInDemo.java**, and run **java FanOutFanInDemo** on Java 17+.

### 8.1. Reading the Program as a Graph

- **supplyAsync** launches three independent branches on the executor. Calling the three statements sequentially does not mean the second branch waits for the first to finish.
- **orTimeout** completes its future exceptionally upon timeout; it does not guarantee interrupting underlying I/O calls.
- **capture** uses **handle** to map both success and failure into `BranchResult`. This allows all three result futures to complete normally even when one business branch fails.
- **allOf** acts as a barrier awaiting all `BranchResult`s. Once the barrier completes, calling **join()** on each captured future returns immediately without waiting.
- **aggregate** enforces the policy: mandatory branch failure yields `REVIEW`; insufficient stock yields `REJECTED`; only when all branches validate does it emit `APPROVED`.

This example uses **wait-all then decide**, so total latency equals the slowest branch or timeout. For fail-fast, add an early-decision mechanism and manage remaining branches.

### 8.2. Testing Failure Cases

You can replace **assessRisk** with:

```java
static String assessRisk(String requestId) {
    throw new IllegalStateException("Risk provider unavailable");
}
```

The aggregated outcome becomes `REVIEW`, and `details` records the risk branch error. Price and stock branches can still finish normally.

Changing **checkStock** to return `false` yields `REJECTED`. Making **fetchPrice** sleep longer than 2 seconds triggers a price timeout and produces `REVIEW`.

**Key limitation:** **CompletableFuture.cancel()** or **orTimeout()** does not automatically interrupt running **supplyAsync** work; stopping HTTP/database requests requires client-level timeouts and cancellation. **pool.shutdown()** stops accepting new tasks while letting submitted tasks finish; if timed shutdown and forced termination are needed, write explicit executor-lifecycle logic.

## 9. Combining with Other CompletableFuture Patterns

| API | Relationship | Use when |
|---|---|---|
| thenCombine(other, fn) | Pairs two results into one | Exactly two branches need combining |
| thenAcceptBoth(other, action) | Pairs two results without producing a value | Side effects observing both results |
| thenCompose(fn) | Chains a subsequent async task | Next branch depends on previous branch's result |
| allOf(futures...) | Barrier waiting for all futures | Finite set of multiple branches |
| anyOf(futures...) | First future to complete | First completion wins, even if it is an error |
| handle(fn) | Converts success/error into a single result | Collecting per-branch status |
| exceptionally(fn) | Recovers from exceptional completion | Business-approved fallback |

### 9.1. Pairing Two Branches with thenCombine

```java
CompletableFuture<Long> price = fetchPriceAsync();
CompletableFuture<Integer> stock = fetchStockAsync();

CompletableFuture<QuoteInput> combined =
    price.thenCombine(stock, QuoteInput::new);
```

**thenCombine** suits two-input fan-in. If either future fails, the combiner does not run to build a valid `QuoteInput`. Clarify who observes errors and whether the remaining branch is cancelled.

### 9.2. allOf Does Not Return a Result Collection

**CompletableFuture.allOf(a, b, c)** has type **CompletableFuture<Void>**. It is a barrier, not a `List<Object>`. Keep references to the component futures and read them after the barrier, or map each future to a common result wrapper before waiting.

Notably, `allOf` does not turn errors into partial results. When per-branch status is needed, capture errors as shown above or use an explicit `Result<T>` type.

### 9.3. anyOf Is Not First-Success

Suppose there are three replicas:

```text
Replica A -> fails after 10 ms
Replica B -> succeeds after 30 ms
Replica C -> succeeds after 50 ms
```

**anyOf(A, B, C)** can finish with A's error because A completes first. If you need **first-success**, build a coordinator that:

- Accepts valid successful results and completes the output promise on the first success.
- Counts failures / unsuccessful completions.
- Completes with failure only when no branch remains capable of succeeding.
- Enforces an overall deadline and cancellation policy for losing branches.
- Handles races when multiple branches succeed nearly simultaneously.

Do not implement first-success by catching errors into `null` and calling `anyOf`; the first failing branch could still win the race.

## 10. Partial Result Aggregation and Business Policies

Not every branch is mandatory for every request type. An informational endpoint may return partial results, whereas an order confirmation must await all critical dependencies.

Separate three concepts:

- **Branch outcome:** SUCCESS, FAILED, TIMED_OUT, CANCELLED, SKIPPED.
- **Aggregation status:** COMPLETE, PARTIAL, REVIEW, FAILED.
- **Business decision:** APPROVED, REJECTED, PENDING_REVIEW.

An optional branch timing out can yield `PARTIAL` while the business decision stays `APPROVED` if policy allows. Conversely, all branches succeeding technically while stock equals 0 can yield `REJECTED`.

Never collapse technical failures and business outcomes into a single boolean.

### 10.1. Sample Decision Table

| Price | Stock | Risk | Delivery | Aggregation | Example decision |
|---|---|---|---|---|---|
| Success | Success | Low | Success | COMPLETE | APPROVED |
| Success | Out of stock | Low | Success | COMPLETE | REJECTED |
| Success | Success | High | Success | COMPLETE | REVIEW |
| Success | Success | Timeout | Success | PARTIAL | REVIEW |
| Success | Success | Low | Timeout | PARTIAL | APPROVED_WITHOUT_DELIVERY |
| Timeout | Success | Low | Success | PARTIAL | REVIEW |
| Error | Error | Error | Error | FAILED | FAILED |

This is a sample policy; real rules must be defined by the business. In particular, Timeout does not mean High risk, and Error does not mean Out of stock.

## 11. Backpressure and Bounding Fan-Out

Fan-out amplifies load. If each request spawns `B` branches and the system receives `R` requests/sec, generated tasks total roughly `R × B` tasks/sec—before counting retries or nested fan-outs.

For example, 500 requests/sec spawning 4 branches each generate ~2,000 tasks/sec. If one dependency handles only 300 requests/sec, its queue can grow unboundedly without in-flight caps and overload policies.

Mitigations:

- **Bounded concurrency:** cap concurrent calls per dependency.
- **Bounded queue:** cap waiting tasks; block/throttle, reject, or spill to durable queues per contract when full.
- **Bulkhead:** isolate executors/pools per dependency so one slow branch does not starve others of workers.
- **Timeouts and deadlines:** stop holding resources for expired requests.
- **Batching:** group records if the dependency supports batching and latency budgets allow.
- **Circuit breaker:** temporarily stop calling a failing dependency to avoid amplifying incidents.
- **Load shedding:** reject excess work early when exceeding resource budgets.

### 11.1. Bounding Nested Fan-Out

If one request spawns 4 branches and each spawns 5 sub-branches, a single request generates 20 subtasks. Additional levels multiply tasks rapidly. Place global and per-request in-flight caps, not merely per-executor limits.

A global semaphore can cap total dependency calls; a per-request semaphore prevents one request from monopolizing capacity. Enforce tenant/priority fairness in multi-user workloads.

### 11.2. Backpressure in Stream Fan-Out

In Reactive Streams, subscribers use `request(n)` to signal demand. When one source broadcasts to multiple subscribers running at different speeds, decide whether to:

- Wait for the slowest subscriber (which can reduce overall throughput).
- Maintain bounded per-subscriber buffers.
- Drop/sample for branches that tolerate loss.
- Decouple fast/slow branches using queues or brokers.
- Cancel subscribers unable to keep up if policy permits.

No single choice fits every pipeline. Audit or ledger paths usually forbid drops; dashboards may accept latest-value or sampling. One subscriber cancelling should not automatically halt a shared source while other branches still need data.

## 12. Deadlines, Errors, Retries, and Cancellation at Fan-In

A fan-in node must distinguish individual branch failures from overall request status.

| Event | Branch handling | Fan-in behavior |
|---|---|---|
| Branch succeeds | Store result by correlation key | Count as completed |
| Transient branch error | Bounded retry/backoff | Wait within deadline |
| Permanent branch error | Record reason | Fail, review, or partial per policy |
| Branch timeout | Mark `TIMED_OUT` | Decide based on required/optional |
| Request cancelled | Propagate cancel to active branches | Stop waiting per contract and clean up |
| Late result arrives | Check request version/deadline | Drop, audit, or process as new update |

### 12.1. Retry per Branch or Entire Request?

Retrying the entire request can re-run already-successful branches and repeat side effects. Even for read-only branches, re-running raises load and may read inconsistent newer snapshots. For branches writing data or sending notifications, use idempotency keys and commit boundaries.

Prefer retrying **only the failed branch** when data contracts and deadlines permit. However, if all branch results must reflect a single snapshot/version, retrying one branch alone may introduce inconsistency; use a snapshot token or rerun the group under a shared version.

### 12.2. Cancelling Remaining Branches Once Sufficient Results Arrive

With first-success or quorum, once the condition is met, you can ask unneeded branches to cancel. Yet cancellation is best-effort in many APIs; a branch may already have executed a side effect or reached an uninterruptible section. Read-only branches cancel much more cleanly than write branches. Design fan-out branches mainly as pure reads/computations whenever losing branches may be aborted.

## 13. Observability for Fan-Out/Fan-In Graphs

A log entry saying only "request failed" cannot identify which branch was slow or broken. Each branch should carry:

- `requestId`/`correlationId`.
- `branchName` and `branchAttempt`.
- Start time, end time, and timeout.
- Outcome: success/error/cancel/skip.
- Handling dependency or worker.
- Data/rule versions when relevant to decisions.

Suggested metrics:

| Metric | Meaning |
|---|---|
| `fanout_requests_total` | Requests fanned out |
| `fanout_branches_started_total{branch}` | Branches launched |
| `fanout_branch_duration_seconds{branch}` | Per-branch latency |
| `fanout_branch_failures_total{branch,reason}` | Failures by branch and reason group |
| `fanout_inflight{branch}` | Currently running tasks |
| `fanin_wait_seconds` | Fan-in wait duration |
| `fanin_partial_total` | Partial results emitted |
| `fanin_timeout_total` | Requests exhausting deadline waiting for branches |
| `fanin_late_results_total{branch}` | Results arriving after a decision was already emitted |

Never place `requestId`, `orderId`, or `traceId` in high-cardinality metric labels. Use controlled logs/tracing to inspect specific requests; keep metrics to bounded labels like branch name, status, and error category.

A helpful diagnostic is **fan-in delay relative to the slowest branch**. If aggregation takes noticeably longer than the last branch completion, there may be queueing, lock contention, serialization, or scheduler bottlenecks at the merge node.

## 14. Testing Fan-Out / Fan-In

| Scenario | How to simulate | What to prove |
|---|---|---|
| Independent branches | Run branches with varied delays | No accidental sequential dependencies |
| Out-of-order completion | Branch C finishes before A, B | Results pair with the right branch/request |
| One branch errors | One future throws an exception | Error policy executes properly |
| One branch times out | Branch misses deadline | Request does not hang indefinitely |
| Partial result | Optional branch times out | Output explicitly marks missing data |
| First-success | Replica A fails, B succeeds | First failure does not win the race |
| Quorum | Some branches fail or disagree | Quorum met/missed per rules |
| Stale late result | Newer request version already finished | Old result does not overwrite new state |
| Duplicate branch result | Branch sends two results with same ID | Aggregator does not double-count |
| Excessive fan-out | Many concurrent requests | In-flight and queue stay within caps |
| Cancel | Caller cancels request | Active branches handled per policy |
| Shutdown | Executor/publisher closes with pending work | Pending work drains or reports cleanly |

### 14.1. Testing Determinism

Given the same request, input snapshot, and branch outputs, the aggregated result should remain stable regardless of callback completion order. Test by varying per-branch delays across runs. If output shifts with completion order, the aggregator may unintentionally depend on arrival order.

## 15. Common Design Pitfalls

**Calling `allOf` and assuming you have a list of results.** `allOf` returns `Void`; retain component futures or wrap into a common result type.

**Using `anyOf` for first-success.** `anyOf` picks the first completion, which may be an error. First-success requires its own coordinator.

**Correlating results by completion order.** Callback order is neither request order nor business order. Carry correlation keys and branch identity.

**Broadcasting the same mutable object.** One branch can mutate state unexpectedly for another. Use immutable DTOs or explicit ownership.

**Omitting an overall request deadline.** Per-branch timeouts alone still allow total workflow latency to exceed budgets once retries and queueing accumulate.

**Unbounded fan-out.** A single request can spawn excessive tasks, exhausting threads, connection pools, or memory.

**Assuming cancelling a future stops side effects.** Cancellation does not guarantee halting I/O or rolling back committed actions.

**Conflating technical errors with business outcomes.** Timeout does not mean zero stock; provider error does not mean high risk.

**Letting late results overwrite.** Missing request versions/sequences allow stale data to replace newer state.

## 16. Practice Exercise: Building a Branched Quoting Service

### Requirements

Build a pipeline accepting `QuoteRequest`, validating input, and running four branches concurrently:

1. `PriceLookup`: fetch price by SKU.
2. `InventoryCheck`: verify available quantity.
3. `RiskAssessment`: evaluate risk.
4. `DeliveryEstimate`: estimate delivery time.

Then aggregate and return `QuoteDecision` with overall status, total price, per-branch statuses, and reason list.

### Implementation Steps

- Define request and branch-result records carrying `requestId`, `branchName`, `status`, `value`, and `error`.
- Use `CompletableFuture.supplyAsync` on a configured executor.
- Set per-dependency timeouts and an overall deadline.
- Apply policies: price and stock mandatory; risk mandatory above a threshold; delivery optional.
- Use `handle` to capture branch statuses and `allOf` as the wait-all barrier.
- Keep the `aggregate` function pure without I/O or DB writes inside.
- Add idempotency on persistence and test retries.
- Measure per-branch duration, in-flight task counts, and fan-in wait time.

### Acceptance Criteria

- Independent branches launch without waiting for one another.
- Results always carry the proper `requestId` and `branchName`.
- Errors/timeouts are distinguished from valid business values.
- Optional branches can time out while output accurately describes partial state.
- Mandatory branch failure never produces an approved decision.
- No unbounded queues or unbounded concurrency exist.
- Late results cannot overwrite newer request versions.
- Retries do not cause unintended duplicate side effects.
- Tests cover out-of-order completion, errors, timeouts, cancellation, and overload.

## 17. Pre-Production Checklist for Fan-Out / Fan-In

1. **Fan-out intent:** broadcast, routing, or partitioning? Does every branch have a clear purpose and side-effect permission?
2. **Inputs:** are payloads immutable or covered by copy/ownership rules? Does each branch receive only minimal required data?
3. **Correlation:** does every result carry request/correlation key, branch identity, and version?
4. **Completion policy:** all-of, first-success, quorum, or partial? Are terminal conditions explicit?
5. **Errors:** are mandatory vs. optional branch failures distinguished? Are fallbacks business-approved?
6. **Timeouts:** do both per-branch and overall deadlines exist? Do retries fit within the time budget?
7. **Cancellation:** do you know which branches actually support cancellation? How are already-committed side effects handled?
8. **Load:** are total fan-out, in-flight counts, queues, connections, and buffers bounded?
9. **Ordering:** does aggregation depend on arrival order? Are sequences/versions used to reject stale results?
10. **Observability:** can you identify slow/failing branches and trace a request without high-cardinality metrics?
11. **Durability:** do outputs and side effects use appropriate idempotency/transactions?
12. **Testing:** have concurrent failures, out-of-order completions, partial results, cancellations, and shutdowns been tested?

Fan-out and fan-in turn one request into multiple independent computations and gather them into a unified decision. Correct design specifies **how inputs are distributed, how outputs are correlated, when results are sufficient, and how failed or slow branches behave**. Once those contracts are explicit, fan-out/fan-in delivers latency and scalability gains without corrupting data or exceeding resource limits.

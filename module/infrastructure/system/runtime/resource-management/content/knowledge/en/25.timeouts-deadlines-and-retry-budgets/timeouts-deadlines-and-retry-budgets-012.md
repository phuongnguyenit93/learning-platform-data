# Hedged Requests, Speculative Work, and Excess-Task Cancellation Budgets

A hedged request is a technique that sends a duplicate copy of a request to another replica or worker when the initial execution takes longer than a configured delay. The system accepts the first valid result, then asks remaining copies to stop and release their resources. The goal is cutting tail latency caused by anomalous slowdowns on individual requests—such as a replica hitting a GC pause, a noisy neighbor, network jitter, or a partition temporarily losing capacity.

Hedging can reduce caller wait times, yet it creates extra work. Between the moment the duplicate is sent and cancellation actually takes effect, multiple replicas may execute the same business work concurrently. Requests may already reach servers, queries may run, and connections and buffers may remain held even after the caller received a result from another copy. Consequently, hedging must be designed together with deadlines, idempotency, admission control, concurrency limits, and controlled cancellation.

This lesson distinguishes retries from hedging, explains when work can safely be duplicated, how to pick a hedge delay, how to budget duplicate copies and cancellations, how to handle late responses, and how to verify that lower latency does not overload the system or cause duplicate side effects.

## Learning objectives

After this lesson, learners will be able to:

- Explain tail latency and the straggler phenomenon.
- Distinguish sequential retries, hedged requests, broadcasts, and speculative execution.
- Identify which operations can safely execute multiple concurrent copies.
- Design idempotency and deduplication for side-effecting operations.
- Select hedge delays from latency distributions and deadlines.
- Bound hedge counts per operation and across the service.
- Allocate concurrency, token, queue, and byte budgets for excess work.
- Define winner selection rules and handle earlier error responses.
- Cancel losers cooperatively with bounded timeouts.
- Distinguish cancellation requested, cancellation acknowledged, and task actually stopped.
- Release response bodies, connections, transactions, buffers, and permits.
- Design cancellation grace budgets and monitor cancellation debt.
- Prevent multi-layer retry/hedge amplification.
- Test race conditions, ambiguous outcomes, overload, and cancellation failures.

## 1. Tail latency and stragglers

Response times in distributed systems usually follow skewed distributions. Most requests finish quickly, while a small fraction take much longer due to GC pauses, container CPU throttling, queue waits, lock contention, disk stalls, network retransmissions, or an overloaded replica.

When a caller must wait for all replicas or for one specific replica, a single slow request dominates overall latency. That unusually slow request or task is commonly called a straggler.

Example service reading data from one of several replicas:

| Percentile | Latency |
|---|---:|
| p50 | 25 ms |
| p90 | 55 ms |
| p95 | 90 ms |
| p99 | 600 ms |
| p99.9 | 1.8 s |

If the SLO requires most requests to finish under 150 ms, requests in the tail push p99 past the SLO even though the median looks great.

### Common causes of stragglers

- GC pauses or allocation pressure.
- Container CPU throttling.
- A node sharing CPU or disk with noisy co-located workloads.
- Deep queues or executor starvation.
- Lock contention and blocked threads.
- Network jitter, packet loss, or connection resets.
- Replicas experiencing cache misses or cold pages.
- Slow storage partitions.
- Dependencies with uneven latency.
- Requests that are unusually expensive in CPU, memory, or I/O.

Not all tail latency can be cured with hedging. If all replicas slow down together due to a shared dependency or traffic exceeding capacity, duplicating requests only worsens overload.

## 2. What is a hedged request?

A hedged request dispatches the initial call immediately. If it does not complete after a delay interval, the coordinator sends a duplicate copy to another replica or execution path. Once the first valid result arrives, the coordinator returns it and requests cancellation of all remaining copies.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant H as Hedge coordinator
    participant A as Replica A
    participant B as Replica B
    C->>H: Operation + deadline
    H->>A: Initial attempt
    Note over H: Wait hedge delay
    alt A completes before delay
        A-->>H: Valid result
        H-->>C: Return result
    else A is still pending
        H->>B: Hedged copy
        B-->>H: First valid result
        H-->>C: Return winner
        H->>A: Request cancellation
        Note over A: May need time to stop and clean up
    end
~~~

Key points:

- Copies are not sent simultaneously by default; hedging triggers only after the initial attempt exceeds the hedge delay.
- Hedges dispatch only if enough deadline and budget remain.
- The winner is the first valid result per contract, not necessarily the first response to arrive if that response is an error.
- Once a winner is chosen, losers must be asked to stop.
- Cancellation does not guarantee the server stopped working.
- Loser resources count as freed only when their owners finish and clean up.

### Example

A caller reads a profile from replica A. If A responds within 40 ms, only one request is ever sent. If A has not replied after 100 ms, the coordinator sends a duplicate to replica B. B responds in 35 ms, so the caller receives the result roughly 135 ms after starting. A is asked to cancel; if A already ran the query, it may still consume CPU/DB capacity briefly.

Hedging does not make request A faster. It buys an independent chance for a faster response from B.

## 3. How retries, hedging, and speculative execution differ

| Technique | When extra calls are made | Concurrency | Primary goal |
|---|---|---|---|
| Sequential retry | After the prior attempt fails or times out | Usually non-concurrent | Recover from transient faults |
| Hedged request | When the prior attempt exceeds hedge delay | Concurrent | Reduce tail latency |
| Speculative execution | When a task appears slow, launch a copy on another worker | Concurrent | Finish distributed tasks sooner |
| Broadcast/fan-out | Send to multiple replicas from the start | Concurrent | Collect multiple results or satisfy quorums |
| Quorum read/write | Send to multiple nodes, wait for required responses | Concurrent | Meet consistency/availability contracts |

Hedging is a form of speculative execution for requests. Yet not all speculative execution is hedging: systems might relaunch lagging map tasks on spare workers or precompute likely branches.

### Hedging is not fast retries

Sequential retries wait for the previous attempt to finish or fail before trying again. Hedging intentionally lets two attempts run concurrently for a time to cut tail latency. Consequently, resource cost and duplicate side-effect risks are higher.

### Hedging is not a quorum

Quorums wait for multiple responses to satisfy consistency rules. Hedging usually needs only the first valid response. If domain rules require majority agreement, read repair, or version comparison, never blindly return the first arrival.

## 4. When is hedging beneficial?

Hedging fits when:

- Multiple independent replicas or workers can serve the same operation.
- Latency exhibits a heavy tail while most replicas remain healthy.
- Requests are read-only or have idempotent/deduplicated semantics.
- One slow replica does not imply the entire dependency is slow.
- Callers have enough deadline left for a duplicate copy to be useful.
- The system has capacity headroom to absorb a small hedge rate.
- Cancellation can propagate to servers/workers and release resources.
- Duplicates can target different failure domains to reduce correlation.

Good candidates:

- Read-only lookups across contractually consistent replicas.
- Object reads from one of several storage replicas.
- Pure deterministic computations on another worker.
- Cache or search replica queries with acceptable consistency semantics.
- Long map tasks runnable independently with single-commit output.

### When should you NOT hedge?

- A shared dependency is overloaded.
- All replicas share one slow primary database or partition.
- Operations create side effects without deduplication.
- The caller is nearly out of deadline.
- Duplicate copies contend on the same locks, hot keys, or pools.
- Trailing work cannot be cancelled or bounded after the caller gets its result.
- Per-request cost outweighs the tail latency benefit.
- Traffic already exceeds capacity or circuit breakers are Open.
- Replicas have diverging consistency without version validation.

Hedging is a tail-latency optimization when headroom exists. It is never an overload remedy.

## 5. Classifying operations safe to duplicate

Before enabling hedging, classify operations:

| Operation | Hedge suitability | Conditions |
|---|---|---|
| `GET`/read-only | Usually suitable | Clear replica consistency and freshness semantics |
| Pure computation | Suitable | Deterministic or single selectable output |
| Search query | Potentially suitable | No side effects, bounded cost |
| Cache lookup | Potentially suitable | Must not trigger stampedes or unbounded refreshes |
| State-setting `PUT` | Conditional | Idempotency/deduplication and concurrency semantics |
| Resource-creating `POST` | High risk | Idempotency key and server-side deduplication required |
| Payment/transfer | Never hedge blindly | Single side-effect owner, durable deduplication |
| Message consumption | Conditional | Idempotent consumer, lease/fencing, single commit |
| Multi-step transaction | Usually unsuitable | Needs end-to-end orchestration and deduplication |

### Read-only does not always mean zero side effects

A `GET` can update last-access timestamps, analytics, caches, or billing. A read query can trigger cache fills that slam the backend from multiple replicas simultaneously. Inspect the entire call path for hidden side effects.

### Replicas must be sufficiently independent

If both A and B query the same primary database, hedging sends two queries to that primary instead of one. If your tail comes from the primary database, only copies targeting separate read replicas or independent paths help. Map the dependency graph before choosing hedge targets.

## 6. Idempotency and deduplication

For side-effecting operations, duplicate copies can run simultaneously. Without deduplication, two requests can create two orders, send two emails, or charge twice.

### Idempotency keys

The caller generates one stable key per business operation and sends the exact same key on the initial attempt, every hedge, and every retry. The server stores the key with status/results in storage protected by unique constraints or atomic equivalents.

- Generate the key once at the operation boundary.
- Attach the exact same key to all copies.
- Reject mismatched payloads reusing the same key as conflicts.
- Handle concurrent arrivals carrying the same key safely.
- Return stored results or current status to duplicate copies.
- Keep records alive past retry, hedge, and redelivery windows.

Never generate distinct keys per hedge. Doing so turns duplicates into independent operations.

### Atomic claiming

A common pattern inserts a unique-keyed record before applying side effects. One attempt wins execution; other attempts observe in-progress state or the completed result.

Never check existence and insert in two separate non-atomic steps. Concurrent requests will both see the key absent and both execute side effects. Claiming must be atomic or enforced by a unique constraint/transaction.

### Fencing and leases

For long leased tasks, a stalled old worker can resume after its lease expires and a new worker took over. Use monotonically increasing fencing tokens or owner versions so only the latest owner can commit. Cancellation alone cannot replace fencing because old workers may ignore cancellation.

## 7. First response vs. first valid response

The coordinator requires an explicit winner rule.

Options:

- First successful response: accept the first non-error response.
- First response passing validation: accept the first passing schema, version, and authorization checks.
- Quorum/consistency rule: wait for required response count or version condition per contract.
- Highest version: requires waiting for or comparing multiple responses, no longer simple first-wins.

Never treat an early error response as the winner and cancel copies that might still succeed. If attempt A returns 503 after 30 ms while B is running, keep waiting for B within the deadline unless A's error is terminal for the entire operation.

### Validate before declaring a winner

Check:

- Response status per API contract.
- Schema and required fields.
- Version/epoch or freshness.
- Tenant and authorization context.
- Operation key/correlation.
- Payload size bounds.
- Integrity/checksum if required.

Never let a stale replica win merely because it replied faster. For versioned data, require a minimum version or consistency token from the caller.

### Terminal vs. retryable failures

Validation, permission, or malformed request errors are generally terminal. Transport errors or temporary unavailability usually permit waiting on remaining copies. Classify by contract rather than generic exception types alone.

## 8. Hedge delay: when to send a duplicate

Hedge delay dictates when the initial attempt is deemed slow enough to warrant a duplicate.

If the delay is too short:

- Normal requests frequently trigger hedges.
- Backend traffic nearly doubles.
- Cancellation rates surge.
- Connection pools and queues saturate.

If the delay is too long:

- Hedges fire right as deadlines run out.
- Copies lack time to finish.
- Tail latency barely improves.
- Resources are spent with zero caller benefit.

### Base delays on latency distributions

A common starting point is placing the delay near a high percentile of healthy latency—such as p95 or an SLO-derived threshold. Do not hardcode one value forever if workload characteristics shift substantially.

Process:

1. Measure end-to-end and per-replica latency.
2. Separate queue wait, connection acquire, network, and execution time.
3. Confirm tail stems from isolated stragglers rather than global overload.
4. Pick a delay so only a small fraction of initial attempts hedge.
5. Roll out at low traffic and monitor hedge rate and cancel rate.
6. Tune against deadlines and resource budgets.
7. Enforce bounds so adaptive delays never oscillate wildly.

### Example

Suppose healthy latency shows:

- p50 = 25 ms.
- p90 = 55 ms.
- p95 = 90 ms.
- p99 = 600 ms.

An initial hedge delay around 90–120 ms can be tested while evaluating p99 and hedge rate. This is purely illustrative. If the operation has a 150 ms deadline, a 120 ms delay may be too late because the copy gets too little time to finish.

### Deadline condition

\[
remainingDeadline > hedgeDelay + minAttemptBudget + cleanupReserve
\]

where `minAttemptBudget` is the minimum practical duration for the copy to return a result. If insufficient time remains, skip dispatching hedges and complete or fail per contract.

### Adaptive delays

Delays can adjust via rolling latency percentiles or service classes, provided you:

- Use sufficiently stable windows.
- Clamp between min/max delay bounds.
- Prevent short error bursts from swinging delays wildly.
- Apply consistent policies per dependency/workload class.
- Never shrink delays when the backend is overloaded.
- Measure policy versions before broad rollout.

Adaptive delays never replace hedge budgets.

## 9. Operation-level and service-wide hedge budgets

Every request must cap duplicate copies, and the service needs a global budget so rising tail latency cannot push every request into hedging.

Policy parameters:

| Budget | Meaning |
|---|---|
| `maxAttempts` | Total attempts, including the initial attempt |
| `maxHedgesPerOperation` | Maximum duplicate copies per operation |
| `hedgeDelay` | Wait before dispatching a duplicate |
| `maxInFlightHedges` | Maximum concurrently running hedges |
| `hedgeRateBudget` | Service-wide hedge rate or ratio cap |
| `perDependencyBudget` | Budget isolated per dependency |
| `perTenantBudget` | Quota per tenant/workload |
| `maxHedgeBytes` | Limit on duplicated payload/response bytes |
| `deadline` | Final operation expiration |
| `cancellationGrace` | Time allotted for losers to stop and clean up |

Initial attempts do not consume hedge tokens. Each admitted hedge must consume a token before dispatch or reserve one atomically so two schedulers never spend the same token.

### Token buckets for hedging

Suppose a service receives 10,000 initial requests/second with a 1% hedge budget:

\[
HedgeRateLimit = 10{,}000 \times 0.01 = 100\ hedges/second
\]

If 500 requests cross the hedge delay simultaneously, only hedges admitted by the token budget dispatch; the rest continue awaiting the initial attempt, fail at deadline, or follow fallback policy. Never funnel rejected hedges into a queue waiting for token refills.

1% is merely a starting point. Tune based on headroom, cost per attempt, dependency capacity, and p99 payoff.

### Per-dependency budgets

One dependency can lag while others are healthy. Isolated budgets prevent one lagging dependency from exhausting the service's entire hedge quota. Across multi-replica deployments, local buckets sum up by instance count; cluster-wide limits need distributed quotas or per-replica slicing.

### Per-tenant fairness

Prevent one slow tenant from consuming the entire hedge budget. Enforce bounded-cardinality quotas or fair scheduling by tenant or workload class.

## 10. What is a cancellation budget?

A cancellation budget is an application-defined policy bounding the effort and time spent stopping unneeded duplicate copies. It is not a built-in JVM or Java concurrency library API; the system must define its components explicitly.

A practical cancellation budget may include:

- **Fan-out limit:** maximum losers cancelled for a single operation.
- **In-flight cancellation limit:** maximum concurrent cancellations being processed.
- **Grace period:** time allowed for tasks to stop cooperatively after receiving cancellation.
- **Cleanup reserve:** remaining time reserved to close responses, roll back, and return permits.
- **Cancellation propagation budget:** hop/child depth receiving stop signals.
- **Outstanding loser cap:** excess tasks permitted to remain running after the caller received a winner.

With one extra hedge, at most one loser requires cancellation. With multiple speculative copies or fan-out, many losers may exist. Budgets keep cancellation storms from overwhelming schedulers and executors.

### Do not confuse cancellation requested with cancellation completed

Distinguish three milestones:

1. **Cancellation requested:** coordinator issued the stop signal.
2. **Cancellation acknowledged:** API or remote peer confirmed receipt.
3. **Task terminated and cleaned:** worker stopped using resources and cleanup finished.

A future transitioning to cancelled does not prove a remote query stopped. A client cancelling an HTTP request does not guarantee the server stopped work. Monitor task termination and resource reclamation separately.

### Budgets cannot force uncooperative systems to stop immediately

If a driver, native call, or remote server ignores cancellation, callers cannot guarantee immediate termination. Rely on server-side timeouts, database statement timeouts, query kills/leases/fencing, and concurrency limits to protect capacity. Never falsely release permits while tasks still run.

## 11. Winner and loser lifecycle

~~~mermaid
flowchart TD
    A[Start primary attempt] --> B{Primary finished before delay?}
    B -- Yes, valid --> W[Publish winner]
    B -- No --> C{Hedge budget and deadline available?}
    C -- No --> D[Continue primary]
    C -- Yes --> E[Dispatch hedge]
    E --> F{A valid result arrives?}
    F -- Yes --> W
    F -- No, retryable failure --> G[Wait for other attempt]
    G --> F
    W --> H[Request cancellation of losers]
    H --> I[Wait within cancellation grace]
    I --> J[Close bodies and release resources]
    J --> K[Record cancellation outcome]
    D --> F
~~~

Coordinators must handle these races:

- Primary completes right as the scheduler prepares to dispatch a hedge.
- Two valid responses arrive nearly simultaneously.
- An error response arrives before a valid response.
- Caller cancels right as a winner arrives.
- Deadline expires while cancellation is in progress.
- A loser ignores cancellation.
- Cleanup throws an exception.
- The hedge executor rejects tasks because its queue is full.

Use a state machine or atomic completion gate so only one winner publishes. Every attempt must still clean up inside its own `finally`/close scope.

### Caller cancellation or deadline expiry before a winner arrives

If the caller cancels or the deadline expires before any valid result arrives:

1. Transition the operation to a terminal state atomically.
2. Cancel the hedge timer so no new copies dispatch.
3. Send cancellation to every dispatched attempt.
4. Propagate cancellation to HTTP calls, statements, workers, and child tasks.
5. Each attempt closes its own resources and releases permits when it genuinely stops.
6. Record which attempts stopped and which kept running past the grace period.

Races between caller cancellation and winners need one deterministic rule. If cancellation wins the atomic transition first, late responses must not publish. If the winner already locked in first, the caller result may complete while trailing attempts still clean up. Never allow late callbacks to revert a terminal operation back to active.

### Never cancel attempts before a winner is locked in

If the coordinator sees a transient failure response, never treat it as a terminal winner and cancel remaining attempts if policy permits continuing. Cancel losers only after a valid result or terminal operation state is locked in.

### Late responses

Loser responses arriving after a winner must be ignored for results, yet their bodies/streams must still be closed. Avoid deserializing or retaining huge payloads once the operation completed and no longer needs them.

## 12. Cancellation must reach resource-consuming layers

An operation often spawns multiple child actions:

- Downstream HTTP requests.
- JDBC queries/transactions.
- Executor tasks.
- Streams or response bodies.
- Native computations.
- Message deliveries.
- Cache refreshes.

When cancelling losers, propagate the signal using each API's real cancellation mechanism. Cancelling only an outer wrapper `Future` may leave queries and sockets running.

### Cooperative cancellation

Tasks inspect cancellation tokens at safe checkpoints:

- Before starting a new phase.
- Before acquiring connections or semaphores.
- Inside chunk-based compute loops.
- Before writing side effects.
- Before enqueuing child tasks.
- After I/O returns and before continuing processing.

Avoid checking tokens on every instruction if overhead is high; place checkpoints sensibly relative to timing and semantics.

### Interruption in Java

Thread interruption is a cooperative signal. Some blocking methods throw `InterruptedException`; some I/O or drivers ignore it. Never swallow `InterruptedException` and keep running.

If a method cannot propagate interruption, restore the interrupt status with `Thread.currentThread().interrupt()` and exit per contract. Never treat interruption as an ordinary retryable error.

### Remote cancellation

Propagate RPC deadline/cancellation metadata when supported by the framework. Servers must:

- Honor incoming cancellation/deadlines.
- Stop cancellable child tasks.
- Cancel queries/statements via drivers.
- Close streams/responses.
- Refuse committing side effects after losing ownership.
- Record cancellation latency.

Never rely solely on closing a client TCP socket as proof the server stopped working.

## 13. Cancelling tasks in Java concurrency

### Future.cancel

`Future.cancel(true)` requests cancelling the task and may interrupt the executing thread. It cannot force code to stop if the task ignores interrupts or blocks in uninterruptible native calls.

`Future.cancel(false)` does not interrupt a running task; it may prevent an unstarted task from running depending on future state.

### CompletableFuture.cancel

`CompletableFuture.cancel()` transitions the future to cancelled per `CompletableFuture` semantics. It does not guarantee underlying computations or remote operations stopped. Retain direct handles to HTTP calls, database statements, or child tasks to issue real cancellation.

### Structured concurrency

Structured concurrency scopes group child tasks under clear lifecycles, propagate cancellation, and await completion per API/version contracts. Exact APIs vary across JDK preview/final versions and frameworks; verify your target version. Even with structured scopes, remote services still must support cancellation to stop server-side work.

## 14. Java: coordinator pseudocode

The following snippet illustrates the algorithm, not a drop-in implementation. Each `AttemptHandle` owns its future, cancellation hook, and cleanup; the coordinator picks one valid result and cancels losers.

~~~java
final class HedgeCoordinator<T> {
    private final AtomicBoolean winnerChosen = new AtomicBoolean();

    void onAttemptResult(
            AttemptHandle<T> completed,
            List<AttemptHandle<T>> allAttempts,
            CompletableFuture<T> callerResult) {

        completed.result().whenComplete((value, error) -> {
            if (error == null && isValid(value)) {
                if (winnerChosen.compareAndSet(false, true)) {
                    callerResult.complete(value);
                    cancelLosers(completed, allAttempts);
                } else {
                    completed.closeLateResult();
                }
            } else {
                completed.recordFailure(error);
                completeFailureIfAllAttemptsEnded(allAttempts, callerResult);
            }
        });
    }
}
~~~

Helpers like `cancelLosers`, `closeLateResult`, and `completeFailureIfAllAttemptsEnded` must follow real resource ownership. Never invoke `completeFailureIfAllAttemptsEnded` purely from callback counts while another attempt is still scheduled or cancellation has not settled.

### Dispatch sequence

1. Build an operation context with deadline, idempotency key, and cancellation token.
2. Acquire initial-attempt capacity.
3. Dispatch primary.
4. Schedule the hedge timer without holding a worker thread.
5. When the timer fires, check that primary is still pending, caller has not cancelled, and enough deadline remains.
6. Atomically reserve a hedge token and in-flight permit.
7. Pick a replica in another failure domain if available.
8. Dispatch hedge.
9. Pick winner using validation rules.
10. Send cancellation to losers and wait within grace period.
11. Each attempt cleans up and releases permits when genuinely finished.
12. Emit metrics for hedge/cancel outcomes.

## 15. Java: using CompletableFuture and a scheduler

Conceptual layout:

~~~java
CompletableFuture<Response> primary = callAsync(replicaA, request);

ScheduledFuture<?> hedgeTimer = scheduler.schedule(() -> {
    if (!primary.isDone()
            && !operationContext.isCancelled()
            && operationContext.hasRemainingForHedge()) {
        tryDispatchHedge(replicaB, request, operationContext);
    }
}, hedgeDelay.toNanos(), TimeUnit.NANOSECONDS);

primary.whenComplete((value, error) -> {
    if (isValid(value)) {
        hedgeTimer.cancel(false);
        publishWinner(value);
        cancelOtherAttempts();
    }
});
~~~

This snippet illustrates only the dispatch trigger. Production code must handle:

- Primary failing while the hedge can still succeed.
- Primary finishing between `isDone()` check and hedge dispatch.
- Caller cancellation and deadlines.
- Hedge executor rejections.
- Response body/stream cleanup.
- Multiple attempts succeeding simultaneously.
- Releasing permits only after attempts genuinely terminate.

Use atomic state or synchronized coordinators to prevent races. Never use `CompletableFuture.anyOf()` as a first-success rule if a failing future can complete ahead of a succeeding one; `anyOf` picks the first completion regardless of success semantics.

## 16. HTTP clients and response bodies

With HTTP clients, cancellation and resource cleanup depend on body handlers and client implementations.

### Fully buffered bodies

With body handlers returning byte arrays or decoded objects, the client normally drains the response body before completing the future. Large payloads across two hedges cause memory and network amplification.

Bound response byte counts and skip decoding duplicate payloads once a winner exists.

### Streaming bodies

When bodies are `InputStream` or stream publishers:

- Close streams on losing attempts.
- Cancel subscriptions when no more data is needed.
- Never retain streams inside the coordinator after delivering a winner.
- Confirm closing the body returns connections to pools per client contract.
- Never assume future cancellation automatically closes bodies across all clients.

### HTTP/2

HTTP/2 multiplexes streams over a single connection, yet cancelling one stream does not guarantee the server stopped computing immediately. The connection continues serving other streams. Servers must handle resets/cancellations and propagate them to backend work.

## 17. Hedging and database queries

Database hedging is trickier than HTTP reads because duplicate queries often compete for shared database capacity.

Consider it only when:

- Independent read replicas exist.
- Queries are read-only and deterministic relative to a consistency token.
- Replicas maintain independent capacity.
- Statement timeouts and query cancellation exist.
- Results enforce version/freshness checks.

Avoid hedging when both queries hit an already overloaded primary. Identical queries double CPU, buffer pool pressure, I/O, and connection usage.

### JDBC cancellation

`Statement.cancel()` requests cancellation from the driver/database; support and responsiveness depend on driver and server. Pair with query timeouts, transaction rollbacks, and closing `Statement`/`ResultSet`/`Connection`. Never return connections to pools while queries still actively use them per driver contract.

### Never hold transactions open across hedge waits

If an attempt opens a transaction and then waits for a hedge delay or another replica, it pins connections and locks. Each attempt needs its own short-lived transaction scope and must never hold connections idle waiting on rival attempts.

## 18. Speculative execution for task queues and workers

For task queues, speculative execution runs a duplicate copy on another worker when the original task exceeds an expected runtime.

Manage:

- Stable task ID.
- Unique attempt ID per worker.
- Lease/visibility timeout.
- Fencing token or owner version.
- Output staging.
- Atomic winner commit.
- Cancellation and cleanup.
- Retry/delivery count.
- Maximum task age.

### Never let two workers commit the same output

Each worker writes results to isolated staging. The coordinator or storage layer accepts only commits carrying a valid fencing token. Losing workers stop and clean up their staging resources.

If tasks send emails or charge payments, staging outputs alone cannot block side effects. Enforce idempotency keys/deduplication at the side-effecting service.

### Lease expiration does not prove the old worker is dead

An old worker may pause in GC or suffer a network partition and resume after its lease expired. A new worker picks up the task while the old worker still runs. Fencing tokens at commit time guarantee correctness; cancellation is solely a resource optimization.

## 19. Hedging can trigger overload cascades

One request adds one duplicate copy, yet when tail latency climbs under overload, hedge rates spike precisely when the backend is weakest.

~~~mermaid
flowchart TD
    A[Replica latency rises] --> B[More requests exceed hedge delay]
    B --> C[More hedge copies admitted]
    C --> D[Backend concurrency and queue rise]
    D --> E[Latency rises further]
    E --> B
~~~

### Signals to stop hedging

- Dependency CPU, queue depth, or pool pending exceeds thresholds.
- Error rates or 429/503 responses rise.
- Circuit breakers open.
- Shared hedge budgets run dry.
- In-flight hedges hit limits.
- Caller deadlines have insufficient remaining time.
- Cancellation debt climbs.
- Replicas no longer exhibit independent health.

During backend overload, throttle back or disable hedging. Continue serving initial attempts under admission policies without duplicating work.

### Hedging works only when latencies are independent

If replica A lags due to a host-local issue while B is healthy, hedging helps. If both A and B lag due to a shared database, hedging merely doubles queries hitting that database. Analyze failure domains and dependency graphs before enabling.

## 20. Bounding concurrency and resources for duplicate copies

Hedges must pass through dedicated admission control or a shared capacity controller.

Enforce bounds on:

- Max in-flight hedges per service.
- Max in-flight hedges per dependency.
- Max hedges per tenant.
- Max hedges per operation.
- Max request/response bytes.
- Max dispatch queue depth for hedges.
- Max concurrent cancellation work.
- Max age of speculative tasks.

### Never spend all core capacity on hedges

You can carve out a dedicated bulkhead or reserve a small fraction of capacity for speculative work. Remember that a separate hedge pool still draws against total backend capacity. A 20-slot hedge pool does not magically give the database 20 extra connections.

### Permit lifecycle

- Acquire a hedge permit before dispatching.
- If dispatch is rejected, return the permit immediately.
- Once the task runs, hold the permit until the task genuinely terminates.
- While cancellation is requested and the task keeps running, do not release the permit yet.
- Cleanup releases exactly once.
- Never hold permits while waiting out the hedge delay.

Use `tryAcquire` or non-blocking admission when deadlines are tight. Waiting long for a permit defeats hedging.

## 21. Deadlines and timeouts across all copies

All attempts share the operation's single deadline. Never reset timeouts per copy.

If a caller has a 500 ms deadline, the primary already consumed 300 ms, and hedge delay is 100 ms, the hedge gets at most 100 ms minus cleanup reserve. If insufficient time remains for a useful attempt, skip dispatching.

Each attempt has its own bounded timeout:

\[
attemptTimeout = \min(configuredAttemptTimeout,\ remainingDeadline - cleanupReserve)
\]

Hedge delay also spends the deadline. Cancellation grace periods must be budgeted in the lifecycle; even after the caller receives a winner, cleanup can finish asynchronously per policy, provided the service bounds outstanding losers and never abandons resources.

### Propagating deadlines downstream

Send remaining deadlines or timeout budgets to services, DBs, and clients per protocol. Never transmit `System.nanoTime()` across processes. Each process establishes a local monotonic deadline from remaining duration or protocol deadlines.

When a downstream service lacks deadline/cancellation support, treat attempts as potentially running past caller timeouts and cap concurrency accordingly.

## 22. Cancellation grace periods and cleanup reserves

Cancellation takes time. Once a winner is picked:

1. Issue cancellation to losers.
2. Wait for acknowledgement or termination within the grace period.
3. Let cleanup finish inside the cleanup reserve.
4. If the grace period expires, record a cancellation timeout/debt.
5. Keep permits and resource accounting attached to still-running tasks.
6. Trip circuit breakers or disable hedging if losers repeatedly fail to stop.

Do not block forever since the caller already has a result, yet never pretend resources were freed.

### Cancellation grace differs from operation deadline

Caller deadlines decide when results stop being useful to callers. Cancellation grace decides how long the system waits for losers to stop cooperatively and clean up. Callers may receive winners while cleanup finishes, provided loser counts and lifetimes stay bounded.

### Cleanup reserves

Reserve time and CPU for:

- Closing response bodies.
- Cancelling HTTP requests/subscriptions.
- Cancelling database statements.
- Rolling back transactions if required.
- Closing streams/files.
- Releasing semaphores/connection leases.
- Deleting temporary staged outputs.
- Emitting final metrics/traces.

Avoid running all cleanup on threads blocked inside losers if starvation could occur. Use a small, bounded cancellation executor with an explicit rejection policy.

## 23. Cancellation debt and resource accounting

Cancellation debt is excess work still running or awaiting cleanup after the coordinator requested cancellation. It is a practical operational concept rather than a standard Java API.

Track:

- Number of losers still running after a winner publishes.
- Age of the oldest loser.
- Cancellation requested, acknowledged, and terminated counts.
- Cancellation latency p50/p95/p99.
- Bytes, connections, and permits still held by losers.
- Cancellation timeouts and rejections.
- Remote cancellation propagation failures.

### Debt must reflect in capacity accounting

If a service allows 100 concurrent hedges and each loser still pins a DB connection for 1 second after cancellation, real resource demand remains high even though callers received responses.

Never return cancelled losers to free capacity the instant a future transitions to cancelled. Reclaim capacity only when owners genuinely complete.

### When debt crosses thresholds

- Lower hedge rates or disable hedging.
- Lower max in-flight hedges.
- Audit client/server cancellation support.
- Tighten downstream query timeouts where safe.
- Improve cancellation path observability.
- Isolate workloads unresponsive to cancellation.
- Fix leaks or uninterruptible blocking before re-enabling.

## 24. Multi-layer retries and hedging

If a gateway, service A, and service B all hedge the same request, copies multiply across maximum attempts per layer.

\[
MaxCalls = \prod_{i=1}^{k} MaxAttempts_i
\]

If three layers each allow up to two attempts, one incoming request can generate up to eight downstream calls when every layer duplicates independently.

### Designate a hedge owner

- Pick one layer with visibility into deadlines and replicas to coordinate hedging.
- Disable hedging at intermediate layers when outer layers already manage speculative work.
- If multiple layers must hedge, partition a shared budget and cap total fan-out.
- Propagate operation IDs, attempt metadata, and deadlines.
- Prevent each service from resetting `maxAttempts` or hedge delays independently.

Never trust arbitrary client-supplied attempt metadata for quotas or access control. Validate and clamp metadata using internal contexts.

## 25. Combining hedging with circuit breakers and retry budgets

| Mechanism | Role in hedging |
|---|---|
| Deadline | Bounds total operation duration |
| Retry budget | Caps sequential follow-up calls |
| Hedge budget | Caps concurrent duplicate copies |
| Cancellation budget | Caps effort/time stopping losers |
| Bulkhead | Caps concurrency/resources per dependency |
| Circuit breaker | Stops calls to unhealthy dependencies |
| Rate limiter | Caps request rates |
| Load shedding | Rejects work when out of capacity |

Never dispatch hedges to a dependency whose circuit breaker is Open. Half-Open allows only bounded probes; never let requests hedge into probes en masse. Keep retry tokens and hedge tokens accounted separately to distinguish traffic types.

## 26. Example policy configuration

~~~yaml
hedging:
  enabled: true
  maxHedgesPerOperation: 1
  hedgeDelay: 120ms
  minAttemptBudget: 100ms
  cleanupReserve: 50ms
  cancellationGrace: 200ms
  maxInFlightHedges: 40
  hedgeBudget:
    ratio: 0.01
    burst: 10
  cancellation:
    maxInFlight: 20
    maxOutstandingLosers: 10
  dependencies:
    profile-read:
      enabled: true
      maxHedgesPerOperation: 1
      targets: [replica-a, replica-b]
    payment-write:
      enabled: false
~~~

This configuration is illustrative, not a standardized schema. Validate:

- `maxHedgesPerOperation >= 0`.
- `hedgeDelay` and grace periods non-negative.
- Valid `minAttemptBudget` and `cleanupReserve`.
- Finite `maxInFlightHedges` and cancellation limits.
- Ratio within permitted bounds.
- Target replicas share the same consistency contract.
- Operations have idempotency/deduplication if side-effecting.
- Payment/write paths cannot inherit hedging from generic defaults.

Include a kill switch to disable hedging rapidly during incidents.

## 27. Example extra load calculation

Suppose a service receives 5,000 initial requests/second. 2% exceed the hedge delay, and the shared budget caps hedge traffic at 1%.

- Requests exceeding delay: 100/sec.
- Max hedge budget: 50/sec.
- Max admitted hedges: 50/sec.
- Initial traffic stays at 5,000/sec.
- Total dispatched attempts in that window are roughly 5,050/sec, excluding separate retries.

If each hedge pins a connection for 300 ms after cancellation, roughly 15 loser connection-equivalents remain active concurrently on average per Little's Law, assuming steady rates and durations. This is a load estimate, not a bound; tail cancellation delays can push concurrency much higher.

Measure elapsed time from cancel request to actual termination rather than relying solely on when the caller receives the winner.

## 28. Observability for hedged execution

Monitor per dependency and operation class:

### Requests/attempts

- Initial attempts.
- Hedge attempts launched.
- Hedge attempts admitted/rejected.
- Attempts per operation.
- Winner source (primary vs. hedge).
- First valid response latency.
- Primary latency when hedging triggers.
- End-to-end operation latency.
- Hedge delay distribution.

### Cancellation

- Cancellations requested.
- Cancellations acknowledged.
- Losers terminated.
- Cancellation timeouts.
- Cleanup failures.
- Outstanding loser count and age.
- Cancellation grace consumed.
- Resources held after winner.

### Resources

- In-flight initial and hedge attempts.
- Hedge executor active/queue/rejections.
- DB/HTTP pool active/pending counts.
- Bytes sent/received by duplicate attempts.
- CPU and allocations per operation.
- Socket and stream counts.
- Retry/hedge token balances.

### Outcomes

- p50/p95/p99 before and after hedging.
- Success/error rates.
- Prevented duplicate side effects count.
- Stale/version-rejected response count.
- Dependency saturation and circuit state.
- Caller deadline exhaustion.

### Metric ratios

\[
HedgeRatio = \frac{HedgeAttempts}{InitialAttempts}
\]

\[
WinnerFromHedgeRatio =
\frac{OperationsWonByHedge}{OperationsWithHedge}
\]

Hedge ratio measures traffic overhead. Winner-from-hedge ratio shows whether hedging actually delivers gains. A high hedge ratio with few hedge wins suggests the delay is too short or replicas correlate strongly.

Never use request IDs, user IDs, or idempotency keys as metric labels. Use sampled trace/span attributes and bounded-cardinality metric labels.

## 29. Tracing and logging

Every operation should have a parent span and child spans per attempt:

- Attempt number/type: primary or hedge.
- Normalized target replica/zone.
- Dispatch timestamp.
- Hedge delay trigger.
- Response status/outcome.
- Cancellation requested/acknowledged.
- Cleanup completion.
- Remaining deadline.
- Winner flag.

Never log raw payloads, credentials, or sensitive idempotency keys. Use hashes or short correlation tokens for investigations under appropriate cardinality and privacy controls.

Traces must reveal which attempt won, which attempts were cancelled, and how long losers took to stop. Logging only the winner hides duplicate-work costs.

## 30. Testing race conditions and cancellation

Tests should cover:

- Primary succeeds before hedge delay; zero copies dispatched.
- Primary lags; hedge succeeds first.
- Primary fails with retryable error; hedge succeeds.
- Primary fails terminally; operation stops per policy.
- Both succeed nearly simultaneously; only one winner publishes.
- Error response arrives before valid response.
- Caller cancels before hedge timer fires.
- Deadline expires before hedge dispatch.
- Hedge tokens exhausted.
- Hedge semaphore/queue full.
- Executor rejects hedge task.
- Loser receives cancellation and stops promptly.
- Loser ignores interrupts.
- Remote server receives cancel while query keeps running.
- Late loser response body still gets closed.
- Cleanup throws an exception.
- Permits release exactly once.
- Idempotency key blocks duplicate side effects.
- Replica returns a stale version.
- Circuit breaker Open/Half-Open transitions.
- Cancellation debt exceeds threshold.
- Multi-layer retries/hedging enabled together.
- Process shutdown with pending hedges.

### Assertions

- Attempt count never exceeds `maxHedgesPerOperation` plus the initial attempt.
- Zero dispatches past the deadline or after caller cancellation.
- Hedge budgets and concurrency stay within caps.
- Only one valid result publishes.
- Error responses never win under first-success policies.
- All losers receive cancellation after a winner locks in.
- Resources release only after attempts genuinely terminate.
- Queues, bodies, and connections are never held indefinitely.
- Side effects execute once per idempotency contract.
- Metrics distinguish requested, acknowledged, and terminated.

## 31. Load testing and fault injection

Use test environments to simulate:

- One replica running slower than peers.
- GC pauses or container CPU throttling on one instance.
- Network delay or packet loss on one route.
- One slow read replica while primary remains healthy.
- Shared database slowing down all replicas simultaneously.
- Delayed or ignored cancellations.
- Large response bodies arriving after the winner already returned.
- Simultaneous retries and hedging across multiple layers.
- Autoscaling expanding replica counts and aggregate hedge budgets.

Measure at minimum:

- p50/p95/p99 latency.
- Initial QPS and total attempt QPS.
- Hedge rate and winner-from-hedge ratio.
- CPU, heap, network, and connection pools.
- Outstanding loser count and cancellation latency.
- Error and deadline-exceeded rates.
- Backend throughput and saturation.

A successful test improves tail latency while total resource cost and backend SLOs stay within budget. If p99 improves while DB saturation, CPU, or error rates worsen, the policy is unsafe.

## 32. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Hedging every request immediately | Nearly doubles load | Wait for hedge delay and enforce budgets |
| Picking too short a delay | High hedge rate, minimal gain | Derive from latency distributions |
| Hedging overloaded dependencies | Amplifies outages | Disable on saturation or open breaker |
| Sending copies to the same bottleneck | Both attempts stall together | Pick independent failure domains |
| Using first-completion over first-valid-success | Fast errors beat good responses | Use an outcome-classifying coordinator |
| Hedging non-idempotent writes | Duplicate side effects | Deduplication / atomic claims |
| Fresh idempotency keys per copy | Copies become distinct operations | One key created at operation boundary |
| Cancelling futures and assuming server stopped | Remote work continues running | Propagate cancellation and measure termination |
| Releasing permits on cancel request | Capacity undercounted | Release only when task genuinely stops |
| Leaving loser response bodies open | Connection and buffer leaks | Close/cancel bodies by owner |
| Waiting forever on cancellation | Pins request/cleanup threads | Grace periods and bounded cancel executors |
| Ignoring still-running losers | Hidden resource debt | Track outstanding loser metrics |
| Resetting deadlines per hedge | Operations overrun SLOs | Share one overall deadline |
| Hedging independently at every layer | Multiplicative fan-out | Pick one hedge owner and share budgets |
| Skipping replica version checks | Returns stale data | Version/freshness validation |
| Treating virtual threads as capacity limits | Attempts pile onto pools | Bound dependency concurrency explicitly |
| Missing a kill switch | Unable to halt hedging during incidents | Dynamic policy or feature flag |
| Measuring only winner latency | Overhead stays hidden | Track all attempts and cancellations |

## 33. Design and review checklist

- [ ] Straggler-driven tail latency is confirmed for the operation.
- [ ] Sufficiently independent targets exist.
- [ ] Dependency graph and failure domains are mapped.
- [ ] Operations are read-only/pure or protected by idempotency/deduplication.
- [ ] All copies share one operation ID and idempotency key.
- [ ] Clear first-valid-success or consistency rules exist.
- [ ] Hedge delay derives from latency distributions and SLOs.
- [ ] All copies share a single deadline.
- [ ] `maxHedgesPerOperation` is configured.
- [ ] Shared hedge token budgets and per-dependency budgets exist.
- [ ] Max in-flight hedges and bounded dispatch queues are enforced.
- [ ] Per-tenant/workload fairness is configured.
- [ ] Hedging is disabled on dependency overload or open circuit breakers.
- [ ] Cancellation propagates to HTTP, DB, and worker child tasks.
- [ ] Cancel requested, acknowledged, and terminated states are distinguished.
- [ ] Cancellation grace periods and cleanup reserves are defined.
- [ ] Losers clean up responses, bodies, transactions, and buffers.
- [ ] Permits release only when attempts genuinely terminate.
- [ ] Outstanding loser and cancellation debt metrics are tracked.
- [ ] Kill switches and staged rollouts are ready.
- [ ] Multi-layer retry/hedge amplification is prevented.
- [ ] Races, timeouts, duplicate side effects, and cancellation failures are tested.
- [ ] Load tests prove p99 improves while backends stay within capacity.

## Conclusion

Hedged requests dispatch duplicate copies of lagging operations to improve odds of getting an early valid result from another replica or worker. They work when tail latency stems from independent stragglers and the system retains capacity headroom. When a shared dependency is overloaded, hedging adds extra work right when the backend is least able to handle it.

Safe hedging requires latency-derived hedge delays, shared deadlines, idempotency/deduplication, first-valid-result rules, shared hedge budgets, and concurrency caps. Once a winner emerges, coordinators must ask losers to stop, releasing capacity only after attempts genuinely terminate and cleanup completes.

Cancellation budgets must govern fan-out, grace periods, cleanup reserves, and outstanding losers. Monitor cancellation debt, hedge ratios, and hedge win rates to ensure benefits justify costs. When latency rises from overload, cancellation fails to stop work, or budgets drain, throttle or disable hedging to protect initial request capacity.

Hedging succeeds only when it reduces tail latency while keeping correctness, resource usage, and downstream SLOs within established bounds.

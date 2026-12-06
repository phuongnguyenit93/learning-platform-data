# Choosing Synchronous or Asynchronous Processing Based on Requirements

A pipeline can ingest the same type of data and execute the same **normalize → filter → transform → join → group → aggregate** steps, yet its execution architecture changes dramatically depending on whether the system must return an immediate answer to a caller, process millions of records in a batch, or continuously consume events from a queue. Choosing **synchronous** or **asynchronous** processing directly affects latency, throughput, resource footprint, execution ordering, error handling, and recovery.

This lesson belongs to the **Flow Design** chapter of the **DATA_PROCESSING** module. Learners use Java Collections and the Stream API to process data while learning when to organize pipelines as batch, streaming, or distributed execution—and how to manage state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish synchronous, asynchronous, parallel, blocking, and non-blocking execution.
2. Choose an execution model from output contracts, latency SLAs, workload traits, and inter-step dependencies.
3. Explain the effects of queues, bounded concurrency, backpressure, ordering, and per-key state.
4. Use Java 17+ to implement both a sequential step and a bounded asynchronous dispatch step.
5. Design status responses, retries, duplicate protection, observability, and result verification for asynchronous flows.

## 2. Understanding the Two Models Correctly

**Synchronous processing:** a call follows a single control flow where the caller waits for the operation to succeed (or fail) before receiving the outcome and continuing dependent work. Example: an API receives a pricing request, validates input, and immediately returns the final price to the user.

**Asynchronous processing:** the caller initiates work and receives a handle representing a future result or an acknowledgement that the job was accepted; the actual result is handled later via callbacks, futures, events, or a queue-consuming worker. Example: an API records a report export request, returns a `jobId`, and a worker generates the report afterward.

An asynchronous operation can **still use threads to perform blocking I/O**; being asynchronous alone does not guarantee non-blocking execution end to end. Conversely, synchronous handling can invoke non-blocking I/O libraries and wait for completion at the boundary where an answer is required.

| Concept | Question Answered | Illustration |
|---|---|---|
| Synchronous / asynchronous | Must the caller wait for the result now, or can it receive it later? | `result = process(e)` / `Future<Result>` |
| Blocking / non-blocking | Must a thread stall waiting on a resource, or can it do other work? | `HttpClient.send()` / `sendAsync()` |
| Sequential / parallel | How many tasks execute at the same time? | One worker / multiple workers |
| Batch / streaming | Is data processed as a bounded set or continuously over time? | End-of-day file / continuous events |
| Local / distributed | Does work run in one process or across multiple nodes? | Java Collections / distributed system |

**Core point:** these are orthogonal design axes. A batch job can run asynchronously after a user requests it; a streaming system can run normalization **synchronously inside each worker**; `parallelStream()` provides in-process parallelism in Java, not a distributed streaming system, durable queue, or asynchronous client response contract.

### 2.1. Synchronous Flow

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as Pipeline
    participant D as Lookup Service
    C->>P: process(event)
    P->>P: Validate and normalize
    P->>D: Look up reference data
    D-->>P: Enrichment data
    P->>P: Transform and aggregate
    P-->>C: Result or error
```

The caller gets the result directly in the call, yet total latency generally equals **the latency sum of every step on the critical wait path**. If a downstream service slows down, response times stretch accordingly; unhandled errors propagate straight back to the caller.

### 2.2. Asynchronous Flow

```mermaid
sequenceDiagram
    participant C as Caller
    participant A as Intake API
    participant Q as Durable Queue
    participant W as Worker
    participant S as Result Store
    C->>A: Submit(job)
    A->>Q: Persist request safely
    Q-->>A: Write acknowledged
    A-->>C: 202 Accepted + jobId
    Q-->>W: Deliver work
    W->>W: Validate, enrich, aggregate
    W->>S: Persist result or error status
    W-->>Q: Acknowledge completion
    C->>S: Poll status by jobId
    S-->>C: DONE / FAILED / PROCESSING
```

This is **one viable architecture** for long-running requests; not every async task requires a message broker. For short in-process tasks, `CompletableFuture` or `ExecutorService` may suffice. For requests that must survive process restarts, a **durable** queue or job store is appropriate. Returning `202 Accepted` is valid only once the request **has been durably accepted per contract**; acknowledging success before persisting risks losing the job if the process dies.

## 3. Start from Business Requirements

Neither model is universally superior. Before choosing, answer:

1. **What does the caller need immediately?** A complete answer to proceed, or simply an acknowledgement ID to track progress?
2. **What is the time budget?** For instance, an API may have a p95 latency budget under 300 ms, whereas generating a report may take minutes.
3. **Are steps truly independent?** A `join` requires both sides; tax calculation requires the summed subtotal; do not run steps independently when inputs are not ready.
4. **Is the workload mostly I/O-bound or CPU-bound?** Waiting on HTTP/DB benefits from bounded async I/O; CPU-bound processing must be bounded by core counts and memory cost.
5. **Are ordering, state, or transactions required?** Events for the same `accountId` may require strict ordering, whereas normalizing independent records can run concurrently.
6. **Can data or jobs be lost?** If not, durable persistence, completion acknowledgements, deduplication, retries, and recovery are mandatory.
7. **Does incoming load fluctuate?** When arrival rates spike past capacity, the system needs bounded queues, throttling, or controlled rejection.

### Quick Selection Matrix

| Requirement | Commonly Suitable Choice | Rationale and Checks |
|---|---|---|
| Format checks, light math before API response | Synchronous | Answer needed immediately, low cost, clear inline errors |
| Mandatory fast I/O lookup to finish API response | Synchronous at API edge; optional async I/O inside | Even with internal futures, the API still awaits final data |
| Exporting multi-million-row reports taking minutes | Asynchronous via `jobId` | Avoid holding HTTP connections open for minutes |
| Capturing events for downstream analytics | Asynchronous via durable queue | Decouples ingestion rate from processing rate |
| CPU-bound aggregation over an independent batch | Synchronous or bounded parallel execution | Parallelism depends on CPU/RAM; not necessarily async externally |
| HTTP enrichment across many independent records | Bounded-concurrency asynchronous | Overlaps I/O waits while protecting target services |
| Balance updates requiring transactions and firm confirmation | Explicit synchronous/transactional boundary | Avoid returning "accepted" when critical state is uncommitted |
| Event stream requiring windowed per-key aggregation | Async intake/orchestration, per-key state management | Requires ordering rules, event time, watermarks, and late-event handling |

A complete pipeline commonly **combines** both models: synchronously validate and normalize at ingestion; dispatch heavy enrichment or analytics to workers; run dependent steps in order inside workers; and finally persist durable results and update status.

## 4. Trade-Offs in Latency, Throughput, and Resources

**Latency** is the time from receiving a request until the consumer gets the required result. **Throughput** is completed records or requests per second. Async execution can boost throughput by overlapping I/O wait times, yet it does not automatically cut **single-record completion time**: each record still traverses mandatory steps and may additionally wait in queues.

Suppose each enrichment service call averages 200 ms and requests arrive at 100 records/sec:

- If processed strictly sequentially, one worker ideally completes only about `1 / 0.2 = 5` requests/sec. Queues grow when input holds at 100 req/sec.
- If calls are independent and I/O-bound, allowing concurrent calls improves completion rate. Sustaining ~100 req/sec at 200 ms average system time implies an **average in-flight count** near `100 × 0.2 = 20` by Little's Law (`L = λ × W`) under steady state.
- The number 20 is only a **steady-state average estimate**, ignoring tail latency, retries, external service limits, resource overhead, and queue lengths. Never treat it directly as an optimal fixed config.

When arrival rate `λ` exceeds sustainable completion rate `μ` over time, backlogs grow unboundedly unless controlled. An unbounded queue merely **shifts** the bottleneck into RAM, disk, or runaway latency. Define explicit limits for in-flight tasks, queue capacity, max wait time, and overflow behavior.

**Backpressure** lets slow receivers signal limited capacity to senders so senders slow down, pause, shed load, or reject requests cleanly. When sources cannot slow down, use realistically bounded durable queues, prioritization, contract-approved load shedding, or capacity scaling. Whether dropping data is acceptable must come from business requirements.

### Measure the Right Metrics

| Metric | Confirms |
|---|---|
| p50, p95, p99 end-to-end latency | How fast requests finish, including queue wait time |
| Per-stage processing duration | Whether normalize, join, enrichment, or sink is slow |
| In-flight count and queue depth | Whether concurrency caps are hit or backlogs are building |
| Oldest record age / consumer lag | How far behind real time work is falling |
| Input rate vs. completion rate | Whether incoming load exceeds sustainable capacity |
| Retries, timeouts, dead-letter, duplicates | Failure rates and operational overhead |
| CPU, heap, GC, HTTP/DB connection pools | Whether raising concurrency is exhausting resources |
| Checkpoint duration and state size | Impact on stateful streaming |

## 5. Java Example: Synchronous vs. Bounded Asynchronous Execution

The Java 17+ example below processes independent transaction events. `enrich()` simulates a **blocking** 40 ms I/O call via `Thread.sleep()`, while normalizing keys and assigning customer segments. Its purpose is illustrating **call orchestration**, not benchmarking or accurately modeling HTTP protocols.

The synchronous version iterates sequentially. The asynchronous version submits tasks to a thread pool, caps **in-flight** tasks to avoid dumping the entire input into a queue, and collects results as they finish. Because completions can arrive out of order, the batch example sorts by sequence number before comparing results.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class SyncAsyncDecisionDemo {
    record Event(int sequence, String customerId, long amount) {}
    record EnrichedEvent(
            int sequence, String customerId, long amount, String segment) {}

    // Simulates blocking I/O: in production this might be HTTP/DB.
    static EnrichedEvent enrich(Event event) {
        try {
            Thread.sleep(40);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Enrichment interrupted", ex);
        }
        String key = event.customerId()
                .strip()
                .toUpperCase(Locale.ROOT);
        String segment = event.amount() >= 1_000 ? "VIP" : "STANDARD";
        return new EnrichedEvent(
                event.sequence(), key, event.amount(), segment);
    }

    // Caller waits for each record to finish before starting the next.
    static List<EnrichedEvent> processSync(List<Event> events) {
        List<EnrichedEvent> result = new ArrayList<>();
        for (Event event : events) {
            result.add(enrich(event));
        }
        return result;
    }

    // Submits tasks to a pool, bounding how many are running/queued.
    static List<EnrichedEvent> processAsyncBounded(
            List<Event> events, int workers, int maxInFlight)
            throws InterruptedException, ExecutionException {
        if (workers < 1 || maxInFlight < workers) {
            throw new IllegalArgumentException("Invalid concurrency limits");
        }

        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CompletionService<EnrichedEvent> completed =
                new ExecutorCompletionService<>(pool);
        List<EnrichedEvent> result = new ArrayList<>();
        int inFlight = 0;

        try {
            for (Event event : events) {
                if (inFlight >= maxInFlight) {
                    // Wait for one task to finish before accepting another.
                    result.add(completed.take().get());
                    inFlight--;
                }
                completed.submit(() -> enrich(event));
                inFlight++;
            }
            while (inFlight > 0) {
                result.add(completed.take().get());
                inFlight--;
            }

            // Re-sort solely to compare against the synchronous version.
            result.sort(Comparator.comparingInt(EnrichedEvent::sequence));
            return result;
        } finally {
            // Ensure the pool does not stay alive after completion or failure.
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Event> events = List.of(
                new Event(1, " a ", 1_200),
                new Event(2, "b", 500),
                new Event(3, "a", 300),
                new Event(4, "c", 2_000),
                new Event(5, " B ", 1_600));

        List<EnrichedEvent> sync = processSync(events);
        List<EnrichedEvent> async =
                processAsyncBounded(events, 3, 4);

        if (!sync.equals(async)) {
            throw new IllegalStateException("Results differ");
        }
        System.out.println("Same results: " + async.size() + " events");
    }
}
```

When successful, the program prints:

```text
Same results: 5 events
```

**Code analysis:**

- `processSync()` is straightforward to read, propagates errors cleanly, and preserves input order, yet waits sequentially on every `enrich()` call.
- `processAsyncBounded()` keeps at most `maxInFlight` uncollected tasks active. Upon reaching the limit, `completed.take().get()` blocks the submitter until one finishes, creating **local backpressure**. The pool holds `workers` threads; excess submitted tasks wait in the pool queue within the bounded in-flight cap.
- `CompletionService` yields results in **completion order**, which can differ from input order. Sorting by `sequence` works for a **bounded batch**; an unbounded stream cannot buffer all results in RAM to globally re-sort.
- The example uses `Executors.newFixedThreadPool`, whose internal queue is structurally unbounded, while the submission loop caps uncollected tasks. If other callers submit directly to the pool or remove that cap, unbounded queuing returns.
- `processAsyncBounded()` still waits for **the entire batch to finish** before returning `List`, making it **internal concurrency within an overall synchronous call**. To make the external API asynchronous, return a `Future`/`jobId` or provide an async delivery mechanism.
- `result` retains all processed elements, so output memory remains `O(N)`. For large sets, flush results in batches or stream to a sink while addressing ordering requirements.

Do not label `Thread.sleep()` here as "non-blocking I/O". With genuine async I/O libraries like `HttpClient.sendAsync()`, you receive `CompletableFuture`s and chain stages via `thenApply`/`thenCompose`. You still must enforce request caps, timeouts, and error handling—never fire millions of futures expecting the system to self-balance.

### 5.1. Futures and Dependency Relationships

Distinguish two composition styles:

```java
// Transform an available result synchronously along the callback chain.
CompletableFuture<String> normalized =
        fetchAsync(customerId).thenApply(String::strip);

// When the next step also returns a Future, use thenCompose to chain sequentially.
CompletableFuture<CustomerData> enriched =
        normalized.thenCompose(this::loadCustomerAsync);

// When two tasks are independent, combine after both complete.
CompletableFuture<Report> report =
        leftAsync.thenCombine(rightAsync, this::joinResults);
```

This snippet is an **API illustration**: `fetchAsync`, `loadCustomerAsync`, `leftAsync`, `rightAsync`, and `joinResults` are hypothetical application methods/variables. `thenApply` fits synchronous value transforms; `thenCompose` avoids nested `Future<Future<T>>`. Steps depending on prior data still wait on **data dependencies**, even when using asynchronous APIs.

When running CPU-heavy work inside callbacks, supply a dedicated executor (e.g., `thenApplyAsync(..., cpuExecutor)`) and bound capacity. Never block on `get()`/`join()` inside the same small pool responsible for completing other futures: doing so causes thread starvation or deadlock.

## 6. Placing Synchronous and Asynchronous Boundaries in a Pipeline

Consider a problem: an API receives purchase events, must normalize `customerId`, reject bad data, look up customer segments via an external service, join product data, and aggregate revenue over 5-minute windows.

```mermaid
flowchart LR
    A[Receive event] --> B[Validate and normalize]
    B --> C{Immediate response needed?}
    C -->|Yes| D[Process within latency budget]
    C -->|No| E[Persist to durable queue]
    E --> F[Bounded-concurrency enrichment worker]
    F --> G[Join product data]
    G --> H[Aggregate by key and window]
    H --> I[Write sink, ack completion]
    D --> J[Final response to caller]
```

**Recommended boundaries:**

1. **At intake (short, synchronous):** minimal format checks, source auth, payload size limits, and normalizing routing keys. Return errors immediately for invalid records when required by the intake contract.
2. **At handoff (asynchronous when permitted):** persist events/requests durably or enqueue reliably; acknowledge acceptance only after persistence succeeds.
3. **In workers:** execute independent enrichment with bounded concurrency; run joins and aggregations sequentially after required inputs arrive.
4. **At pipeline tail:** write outputs with duplicate protection; update job status or emit completion events. Acknowledge queue messages only upon reaching the proper commit point.

When an API must return final pricing in the same response, mandatory enrichment and joins remain on the **request critical path**. Multiple independent lookups can run concurrently via async I/O and merge before responding, yet swapping `send()` for `sendAsync()` cannot turn an immediate-response requirement into background work.

When an API only confirms **report submission**, offload heavy work to workers. That keeps HTTP connections short while users poll `PENDING → PROCESSING → COMPLETED/FAILED` by `jobId`.

## 7. Event Ordering, State, and Time Windows

Concurrent execution often alters **completion order**. If three events for the same `accountId` are "create account", "update limit", and "lock account", finishing "lock" before "create" breaks business logic.

Three cases arise:

- **Independent events:** process concurrently per record, then merge by key or defined rules.
- **Per-key ordering required:** partition by `accountId` and enforce ordering within each partition/key, or serialize via per-key executors/actors. Different keys still run in parallel.
- **Global ordering dependencies:** require explicit sequencing rules, synchronization, or transactional boundaries; simply "pushing onto a queue" is not enough.

**Batch** typically processes a bounded set that can be grouped and sorted afterward. **Streaming** must adopt a model preserving event-time correctness. For aggregations by `(customerId, windowStart)`:

1. Distinguish **event time** from **processing time**; they diverge when data arrives late or replays.
2. Define windows (e.g., 5-minute tumbling), watermarks, and late-event policies.
3. Ensure per-key state updates are thread-safe across workers; unsynchronized `HashMap` updates across threads cause race conditions.
4. Manage TTLs, checkpoints, and state recovery to prevent unbounded memory growth and wrong post-restart totals.

A hot key can still overload a single partition regardless of async concurrency. Tuning concurrency requires combining **key-distribution monitoring**, partitioning, local pre-aggregation, or alternative designs aligned with calculation semantics.

## 8. Reliability: Submitting Successfully Differs from Processing Successfully

In synchronous flows, errors return directly in the call. In asynchronous flows, distinguish:

| Stage | Meaning | Example Behavior |
|---|---|---|
| **Accepted** | System durably recorded the job per contract | Return `202` and `jobId` after durable persistence |
| **Running** | Worker claimed and is processing | Persist state, track attempts, enforce timeouts |
| **Completed** | Results committed to sink | Expose outputs; acknowledge message at commit point |
| **Retryable failure** | Transient error, eligible for bounded retries | HTTP timeouts, flaky networks, overloaded service |
| **Permanent failure** | Bad data / unmeetable contract | Record reason, route to error stream or dead-letter |

### 8.1. Retries and Timeouts

- Set **timeouts** on every I/O call and overall unit of work; never let tasks wait indefinitely.
- Retry recoverable failures with max attempts, exponential backoff, and jitter. Never retry indefinitely when a target service is overloaded.
- Do not expect programming bugs, invalid data, or business conflicts to heal on retry.
- Once retries exhaust, transition to an explicit error state, dead-letter queue, or defined manual recovery process.
- Triggering a future timeout does not always abort underlying I/O; understand cancellation behavior of each API.

### 8.2. Duplicate Handling and Idempotency

Queue systems with **at-least-once** delivery can redeliver a message if a worker wrote outputs yet crashed before acknowledging. Design sinks to resist duplicates—such as using `eventId` as an idempotency key, upserting by business key, or storing processed markers in the same transaction as output updates where possible.

For instance, if `saleId=42` worth 100 is delivered twice, naive `sum(amount)` adds 200. Retries are safe only when duplicate applications are prevented or business contracts explicitly permit and handle them.

When writing to a database and emitting events, consider the **transactional outbox** pattern to avoid "database committed while event emission failed." Guarantees like exactly-once must be evaluated **from source through sink**, including external side effects, rather than inferred from a single consumer config flag.

### 8.3. Backpressure and Overload

| Situation | Controlled Response |
|---|---|
| In-flight count hits cap | Block further intake within limits; wait for completions |
| Queue full | Return transient error / `429` or `503` per contract, with `Retry-After` if appropriate |
| Enrichment service returns `429` | Reduce concurrency, respect rate limits and retry-after delays |
| Hot partition/key drives rising lag | Measure per-key load, adopt splitting strategies preserving correctness |
| CPU or heap near exhaustion | Throttle concurrency, cap batch/message sizes and buffer depth |

Never size a huge queue merely to mask a chronic performance bottleneck. Set explicit wait timeouts, load-shedding rules, consumption rates, and overflow policies.

## 9. Common Design Mistakes

1. **"Async is always faster."** Mistake: tasks still consume CPU, I/O, and queue wait time. Measure end-to-end latency and throughput.
2. **"Using `parallelStream()` gives me an async pipeline."** Mistake: the Stream API offers in-process transformations and parallelism, not durable queues or remote job completion protocols.
3. **Spawning unbounded futures.** Mistake: in-flight calls, connections, memory, and queues grow with input spikes. Enforce bounded concurrency and backpressure.
4. **Calling `join()` immediately after every `supplyAsync()`.** Mistake: accidentally serializes tasks; dispatch independent tasks before awaiting their results.
5. **Returning "success" right after pushing into an in-memory buffer.** Mistake: work vanishes on process crash. Define durable acceptance points and response semantics.
6. **Retrying without deduplication.** Mistake: aggregates or side effects apply multiple times.
7. **Ignoring per-key ordering.** Mistake: state updates, windows, and dependent calculations break under concurrency.
8. **Sharing one thread pool for everything.** Mistake: blocking I/O starves CPU tasks or vice versa; size and isolate pools by workload type.
9. **Monitoring processing time while ignoring queue wait time.** Mistake: real p95/p99 latency climbs while worker metrics look healthy.
10. **Splitting light, tightly coupled steps into separate services.** Mistake: adds network hops, intermediate state, and operational complexity without real gain.

## 10. A Decision Workflow You Can Apply Immediately

```mermaid
flowchart TD
    A[Define outputs and SLA] --> B{Immediate result needed?}
    B -->|Yes| C[Keep synchronous response boundary]
    B -->|No| D{Must survive restarts?}
    D -->|Yes| E[Durable job or queue]
    D -->|No| F[Local future or executor]
    C --> G{Independent tasks exist?}
    E --> G
    F --> G
    G -->|Yes| H[Bounded concurrency]
    G -->|No| I[Preserve dependency order]
    H --> J[Timeouts, retries, backpressure]
    I --> J
    J --> K[Verify correctness and measure SLA]
```

Apply step by step:

1. **Write the contract:** does the caller get immediate data or a `jobId`? When may success be acknowledged? What are deadlines, p95 targets, and durability needs?
2. **Map the dependency graph:** which steps run independently and which wait for predecessors? Is per-key ordering mandatory?
3. **Identify bottlenecks:** CPU, I/O, memory, hot keys, DB pools, or external APIs? Increase concurrency only where bottlenecks permit.
4. **Bound load:** cap in-flight tasks, queue depths, wait times, timeouts, and overload responses.
5. **Set failure rules:** retries, idempotency, dead-lettering, commit points, delivery guarantees, and result retrieval.
6. **Measure and verify:** reconcile record counts, joins, keyed/windowed aggregates, and outputs; compare p95/p99, throughput, lag, and resource usage under normal and peak loads.

## 11. Practice Exercises

**Scenario A — Shipping Fee API.** At checkout, an API must return shipping fees within 300 ms. The rate table sits in memory, while the system also logs analytics daily. Which model fits?

*Hint:* compute the fee synchronously from local rules to meet the response budget; emit analytics events via reliable asynchronous delivery with matching guarantees. Do not couple the API's critical wait path to daily reporting.

**Scenario B — Batch Enrichment.** A 50,000-record batch calls an external verification API capped at 80 concurrent requests and returning `429` when overloaded. What design works?

*Hint:* bound concurrency at or below the API's safe threshold, add rate limiting, per-request timeouts, backoff retries, idempotency, progress persistence for resume, and lag/error-rate metrics. Base the actual concurrency cap on measurements rather than blindly assuming 80 is optimal.

**Scenario C — Per-Account Streaming.** Status-change events per account must apply in exact order while different accounts run concurrently. Can this run asynchronously?

*Hint:* yes, provided per-`accountId` ordering is preserved via partition keys or per-key sequential workers while processing unrelated accounts concurrently. Define recovery and duplicate protection explicitly.

**Scenario D — Windowed Statistics.** A pipeline writes 5-minute revenue windows, receives late events, and occasionally replays inputs. What must you verify before scaling workers?

*Hint:* specify event time, watermarks, late-event policy, deduplication, aggregate math, and checkpoint/state recovery; reconcile revenue and counts per `(key, window)` before and after changing concurrency; monitor hot keys, lag, and state size.

## 12. Key Takeaways

Choosing synchronous vs. asynchronous starts with **when the consumer needs the result** and **when work may safely be acknowledged complete**. Synchronous fits short, directly dependent steps needing inline errors. Asynchronous fits independent, long-running, or bursty workloads backed by delayed retrieval and data guarantees.

In **DATA_PROCESSING**, strong designs blend both: **synchronous where answers or dependencies demand it, asynchronous where work can decouple**, always paired with bounded concurrency, backpressure, error handling, state management, ordering, and accuracy verification. Decide from SLAs and real measurements, not buzzwords.

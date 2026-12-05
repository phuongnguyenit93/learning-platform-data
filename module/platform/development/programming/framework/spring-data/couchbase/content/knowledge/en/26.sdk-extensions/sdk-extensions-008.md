# Bounded Concurrency for Multi-Document Operations

When building a **Spring Data Couchbase** access layer, Repository and `CouchbaseTemplate` work well for entity CRUD, document mapping, and SQL++ queries. However, some tasks must **read hundreds of documents by a list of keys**, **ingest thousands of profiles**, or **update batches of independent documents**. A sequential loop calling `collection.get(...)` or `upsert(...)` is easy to follow, yet can become dominated by cumulative network round-trip latency. Conversely, launching tens of thousands of async operations all at once can overwhelm the client, data nodes, and memory.

The Couchbase Java SDK provides three API surfaces—blocking, `CompletableFuture` via `async()`, and Project Reactor via `reactive()`. To cap **in-flight operations**, we commonly pair `Flux` with `flatMap(..., concurrency)` or `flatMapSequential(..., concurrency)`. This is an **application-side orchestration strategy**, not a Couchbase "bulk transaction."

> **Core Point:** Bounded concurrency balances throughput, latency, and resource usage. It **does not** guarantee that documents commit or roll back together, that writes to the same key execute in order, that retries never duplicate effects, or that results always arrive in input order.

This lesson belongs to the **Extending with the SDK** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer with document mapping, Repository, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish sequential execution, unbounded concurrent calls, **bounded concurrency**, and multi-document transactions.
2. Obtain `ReactiveCollection`/`AsyncCollection` from a Spring-managed `Collection`.
3. Bound in-flight KV operations with `Flux.flatMap(mapper, maxConcurrency)`.
4. Choose `flatMap`, `flatMapSequential`, or `concatMap` based on **output ordering** vs. **side-effect ordering**.
5. Model per-key outcomes; distinguish `FOUND`, `NOT_FOUND`, `APPLIED`, `CONFLICT`, `FAILED`, and `UNKNOWN`.
6. Prevent silent error loss caused by misplaced `onErrorResume`, `collectList`, and `retry`.
7. Understand `AmbiguousTimeoutException`, `DocumentExistsException`, `CasMismatchException`, and idempotency handling.
8. Apply CAS/`@Version` and sub-document operations within their true single-document atomicity scope.
9. Budget concurrency **per batch, per HTTP request, per pod, and system-wide**.
10. Use chunking, streaming, checkpoints, and backpressure when inputs grow large.
11. Compare bounded KV fan-out with SQL++ DML, Repository bulk methods, and Couchbase transactions.
12. Build meaningful tests for concurrency, partial failures, replay, tenant security, and benchmarks.

## 2. Problem Statement: Bulk Customer Profile Ingestion and Lookup

Suppose data lives at:

~~~text
Bucket     shop
Scope      crm
Collection customers

customer::tenant-01::1001
customer::tenant-01::1002
customer::tenant-01::1003
...
~~~

Sample document:

~~~json
{
  "tenantId": "tenant-01",
  "display_name": "Minh",
  "segment": "STANDARD",
  "emailVerified": true,
  "updatedAt": "2026-11-24T08:30:00Z"
}
~~~

Three use cases:

- An admin screen receives 100 IDs, returns found profiles, and flags missing IDs.
- A sync job creates 50,000 new Customers. Each key may succeed, already exist, or end in an unknown state after a timeout.
- A job updates `segment` on thousands of Customers without overwriting edits from active users.

**Different success contracts**:

| Task | Unit of Success | All-or-Nothing? | Ordering |
| --- | --- | --- | --- |
| Bulk GET | Single document key | Not necessarily | May need input order |
| Bulk INSERT | Single document key | No if best-effort import | Usually unnecessary |
| CAS REPLACE | Single document key with expected CAS | No across distinct keys | Critical if keys repeat |
| One command updating three documents under a shared invariant | Whole document set | **Yes**, if business rules require | Transaction context |
| Event replay on the same key | State sequence of that key | Depends on contract | **Crucial** |

Never pick concurrency settings before answering: **"If 20 items succeeded and the 21st failed, what must the system do?"**

## 3. Sequential Reads and Network Latency Limits

Blocking code:

~~~java
List<JsonObject> data = new ArrayList<>();

for (String id : ids) {
    GetResult result = customers.get(id);
    data.add(result.contentAsObject());
}
~~~

When each call waits for network and server turnaround, subsequent calls start only after the previous call completes:

~~~text
get(A): [send------wait------receive]
get(B):                          [send------wait------receive]
get(C):                                                    [send------wait------receive]
~~~

Reactive fan-out overlaps wait times:

~~~text
get(A): [send------wait------receive]
get(B): [send---------wait---------receive]
get(C): [send--wait--receive]
get(D):       [send------wait------receive]
~~~

Yet **not every use case needs reactive**: reading a handful of keys in a small batch via blocking code can be clear and fast enough. Measure real workloads; introduce bounded concurrency when latency or throughput shows substantial benefit.

## 4. Three API Surfaces of the Couchbase Java SDK

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.AsyncCollection;
import com.couchbase.client.java.ReactiveCollection;

Collection customers = cluster.bucket("shop")
        .scope("crm")
        .collection("customers");

AsyncCollection async = customers.async();
ReactiveCollection reactive = customers.reactive();
~~~

| API | GET Return Type | Strength |
| --- | --- | --- |
| `customers.get(id)` | `GetResult`, blocking | Simple, low call counts |
| `customers.async().get(id)` | `CompletableFuture<GetResult>` | Integrating with Java futures |
| `customers.reactive().get(id)` | `Mono<GetResult>` | Streams, operators, error/retry, backpressure |

All three surfaces share **the same SDK infrastructure**; never spin up a separate `Cluster` per call.

The Couchbase Java SDK does not expose a **universal bulk API** that automatically bundles arbitrary operations into a single atomic request. SDK docs recommend composing asynchronous/reactive primitives to coordinate calls per your requirements. <https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html>

## 5. Obtaining Spring-Managed `Cluster`/`Collection`

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import org.springframework.stereotype.Component;

@Component
public final class CustomerBatchSdkAdapter {

    private final Collection customers;

    public CustomerBatchSdkAdapter(Cluster cluster) {
        this.customers = cluster.bucket("shop")
                .scope("crm")
                .collection("customers");
    }
}
~~~

In production, read bucket/scope/collection from **trusted configuration** and keep them aligned with entity mappings (such as `@Scope("crm")`, `@Collection("customers")`).

Never call `Cluster.connect(...)` per batch, and never call `cluster.disconnect()` when a batch finishes. Spring owns the lifecycle of the shared `Cluster` bean alongside Repository/Template. With intentional multi-cluster setups, use `@Qualifier` and explicit routing.

Never allow user-supplied collection names to drive SDK calls directly. Sharing a `Cluster` does not prove you targeted the right keyspace.

## 6. What Does `flatMap(mapper, concurrency)` Bound?

~~~java
ReactiveCollection reactive = customers.reactive();

Flux<GetResult> results =
        Flux.fromIterable(ids)
                .flatMap(id -> reactive.get(id), 16);
~~~

At this operator level, Reactor caps **concurrently subscribed inner publishers at 16**. Since each inner is a `Mono` representing one GET, this typically corresponds to at most 16 in-flight KV operations at this pipeline stage.

Do not infer that:

- The cluster receives at most 16 requests across all users.
- The server dedicates 16 threads exclusively to this batch.
- A 16-document transaction is formed.
- Results emit in input order.
- Every GET is guaranteed to finish within budget.
- Multiple HTTP requests share the same limit of 16.

**The number 16 is illustrative**, not a universal constant. Tune it by benchmarking your deployment, payload sizes, latency, durability, and concurrent batch count.

## 7. Why `flatMap` Without Explicit Bounds Is Incomplete

~~~java
Flux.fromIterable(ids)
        .flatMap(reactive::get)
        .collectList();
~~~

Short snippet, missing essential policies:

1. Relies on Reactor's default concurrency rather than a limit tuned to system capacity.
2. If one GET fails, `Flux` can emit `onError` and abort the entire stream.
3. `collectList()` buffers every result on the JVM heap.
4. Results emit in completion order, not input order.
5. No distinct status for missing keys.
6. Carried over to writes, it provides neither rollback nor idempotency.

Always define **input caps, explicit concurrency, outcome policies, memory caps, retry policies, and aggregate load limits**.

## 8. Input/Output Model Preserving Document Keys

~~~java
public record LookupRequest(
        int position,
        String documentId) {}

public enum LookupStatus {
    FOUND, NOT_FOUND, FAILED
}

public record LookupOutcome(
        int position,
        String documentId,
        LookupStatus status,
        JsonObject body,
        String errorCategory) {}
~~~

`position` lets you restore input ordering if required. `documentId` correlates every outcome or failure back to the requested key. `status` prevents confusing **missing document** with **SDK read failure**.

Never leak raw `error.message`, `ErrorContext`, or PII-containing document bodies in public APIs without authorization. Return application-level error codes and log redacted details per policy.

## 9. Bulk GET with Bounded Concurrency and Per-Key Outcomes

~~~java
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<LookupOutcome> readMany(
        Collection customers,
        Flux<LookupRequest> input) {

    return input.flatMap(request ->
            customers.reactive()
                    .get(request.documentId())
                    .map(result -> new LookupOutcome(
                            request.position(),
                            request.documentId(),
                            LookupStatus.FOUND,
                            result.contentAsObject(),
                            null))
                    .onErrorResume(
                            DocumentNotFoundException.class,
                            error -> Mono.just(new LookupOutcome(
                                    request.position(),
                                    request.documentId(),
                                    LookupStatus.NOT_FOUND,
                                    null,
                                    "DOCUMENT_NOT_FOUND")))
                    .onErrorResume(
                            CouchbaseException.class,
                            error -> Mono.just(new LookupOutcome(
                                    request.position(),
                                    request.documentId(),
                                    LookupStatus.FAILED,
                                    null,
                                    error.getClass().getSimpleName()))),
            16);
}
~~~

Explanation:

- `readMany` does not subscribe yet; the `Flux` runs when the caller **subscribes**, binding lifecycle to the request or job.
- `DocumentNotFoundException` maps to `NOT_FOUND` when the contract permits partial responses.
- Other `CouchbaseException` subtypes map to `FAILED` instead of masquerading as 404.
- Programming or mapping bugs outside the handled hierarchy still terminate the stream—fail-fast on unexpected bugs.
- `flatMap` can emit outcomes **out of order**.
- SDK JSON bodies do not pass through Spring Data's `CouchbaseConverter`.
- Tenant authorization must still be enforced before returning data.

If the application requires **fail-closed on RBAC failures**, adjust the error branch so authorization exceptions are not downgraded into a "failed item" a caller might overlook. Policy must fit each use case.

## 10. Never Swallow Errors with Unchecked `Mono.empty()`

~~~java
Flux<JsonObject> bodies =
        Flux.fromIterable(ids)
                .flatMap(id -> customers.reactive()
                        .get(id)
                        .map(r -> r.contentAsObject())
                        .onErrorResume(e -> Mono.empty()),
                        16);
~~~

If 8 out of 100 GETs fail, the pipeline silently emits 92 bodies. Without per-key outcomes, 8 keys vanish with no explanation.

That might be acceptable for a best-effort UI widget showing "whichever items loaded," but **never** for:

- Ingestion reports requiring audit trails.
- User-requested data deletions.
- Price, inventory, or permission updates.
- Jobs that must replay failed items accurately.
- APIs returning positional outputs matching inputs.

Use per-key outcomes or fail-fast **intentionally**—never interpret a non-throwing stream as "the whole batch succeeded."

## 11. Output Ordering: `flatMap`, `flatMapSequential`, `concatMap`

Input:

~~~text
[A, B, C, D]
~~~

Because GET latencies vary, `flatMap` may emit:

~~~text
[C, A, D, B]
~~~

| Operator | Concurrent IO | Output Order | Cost |
| --- | --- | --- | --- |
| `flatMap(fn, N)` | N inner publishers | Unordered | Good throughput when order is unneeded |
| `flatMapSequential(fn, N)` | N inner publishers | Matches input | Buffers finished outputs waiting on earlier items |
| `concatMap(fn)` | One inner publisher at a time | Matches input | Minimal parallelism, potentially slower |

Example:

~~~java
Flux<LookupOutcome> ordered = input.flatMapSequential(
        request -> getOneOutcome(customers, request),
        16);
~~~

`getOneOutcome` is an **illustrative application helper** returning `Mono<LookupOutcome>` with error classification like the previous section.

When order does not matter, `flatMap` is simpler. When input order is required and speed still matters, `flatMapSequential` works well—just beware buffer buildup if early items stall.

## 12. Output Ordering Is Not Side-Effect Ordering

Two updates to the same key:

~~~java
Flux.fromIterable(List.of(
        new Change("customer::42", "STANDARD"),
        new Change("customer::42", "VIP")))
    .flatMapSequential(change -> updateReactive(change), 2);
~~~

`flatMapSequential` **does not promise** the server writes `STANDARD` before `VIP`; it merely emits outcomes in input order once inner operations complete.

When the domain requires per-key event ordering:

1. `concatMap` runs mutations sequentially within a small batch.
2. Use keyed queues/partitions so at most one writer processes a given key at a time.
3. Combine event sequence numbers with CAS to reject stale updates.
4. Use a durable key-partitioned event log when restarts/replays are required.
5. When invariants span multiple keys, use a transaction.

Avoid `groupBy(key)` over unbounded keys without cardinality limits; Reactor warns about backpressure/buffering stalls when group counts are high and downstream concurrency is low.

## 13. Duplicate Input Keys: Reads and Writes Have Different Semantics

Example:

~~~text
Input IDs: [customer::42, customer::99, customer::42]
~~~

For bulk GET, you can preserve three outcomes for the three input positions, or deduplicate into two KV gets and fan the result back out to all three positions.

For bulk mutations:

- Two `upsert` calls on the same key can overwrite each other.
- Two `insert` calls on the same key can trigger `DocumentExistsException`.
- Two `increment` calls on the same key will increment **twice**.
- Two `replace` calls carrying the same expected CAS will collide.
- Two distinct events on the same key may **both** need processing, not just one.

**Never call `distinct()` on a write stream merely to reduce load.** Deduplicate logical commands by `eventId`/idempotency policy, not solely by document key.

## 14. Input Limits Alongside Concurrency

An endpoint:

~~~http
POST /customers/bulk-get
Content-Type: application/json

{"ids": ["customer::1001", "customer::1002"]}
~~~

Enforce bounds on:

- Maximum IDs per request and total request body size.
- Key/UTF-8 byte length, tenant formatting, and duplicates.
- Response payload size, especially for large JSON bodies.
- Concurrent bulk HTTP requests.
- Total in-flight operations per pod.
- Rate limits per tenant/service account.
- Timeouts/deadlines per item and per batch.
- Explicit reporting of errors and partial outcomes.
- Never accept raw bucket/scope/collection names from users without an allowlist.

Example **application-policy** validation:

~~~java
public static void validateBatch(List<String> ids) {
    if (ids == null || ids.isEmpty() || ids.size() > 200) {
        throw new IllegalArgumentException(
                "Batch size must be 1..200");
    }

    for (String id : ids) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid ID");
        }
    }
}
~~~

Do not mistake this for a Couchbase Server ceiling; verify real document-key constraints and schemas for your version.

## 15. `collectList()` Makes Sense Only When the Batch Is Bounded

~~~java
Mono<List<LookupOutcome>> smallBatch =
        readMany(customers, Flux.fromIterable(requests))
                .collectList();
~~~

When an API validates a 200-key cap, enforces memory limits, and handles reasonable body sizes, `collectList` is fine.

Conversely:

~~~java
// Never collect millions of JSON bodies into a single list.
Mono<List<LookupOutcome>> all =
        readMany(customers, millionsOfRequests)
                .collectList();
~~~

`flatMap(..., 16)` caps concurrent I/O—it does **not** cap the size of the list accumulated once everything finishes.

For large jobs, stream or chunk, aggregate via `reduce`, or persist outcomes/checkpoints batch by batch.

## 16. Bulk INSERT: Recording Per-Key Outcomes

Use `insert` when business rules **forbid overwriting an existing key**.

~~~java
public record InsertRequest(
        String documentId,
        JsonObject body) {}

public enum WriteStatus {
    APPLIED, ALREADY_EXISTS, FAILED, UNKNOWN
}

public record WriteOutcome(
        String documentId,
        WriteStatus status,
        Long cas,
        String errorCategory) {}
~~~

Example:

~~~java
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<WriteOutcome> insertMany(
        Collection customers,
        Flux<InsertRequest> input) {

    return input.flatMap(request ->
            customers.reactive()
                    .insert(request.documentId(), request.body())
                    .map(result -> new WriteOutcome(
                            request.documentId(),
                            WriteStatus.APPLIED,
                            result.cas(),
                            null))
                    .onErrorResume(
                            DocumentExistsException.class,
                            ex -> Mono.just(new WriteOutcome(
                                    request.documentId(),
                                    WriteStatus.ALREADY_EXISTS,
                                    null,
                                    "DOCUMENT_EXISTS")))
                    .onErrorResume(
                            AmbiguousTimeoutException.class,
                            ex -> Mono.just(new WriteOutcome(
                                    request.documentId(),
                                    WriteStatus.UNKNOWN,
                                    null,
                                    "AMBIGUOUS_TIMEOUT")))
                    .onErrorResume(
                            CouchbaseException.class,
                            ex -> Mono.just(new WriteOutcome(
                                    request.documentId(),
                                    WriteStatus.FAILED,
                                    null,
                                    ex.getClass().getSimpleName()))),
            16);
}
~~~

`APPLIED` means the client received confirmation of success. `ALREADY_EXISTS` means the key already existed—**it does not prove** the existing document came from the same business event. `UNKNOWN` preserves uncertainty when the server may have applied the mutation. Configuration or permission failures need stop/alert policies rather than getting ignored just because the pipeline completed.

**Catching broad exceptions at the end is a deliberate choice for per-key status tracking**, not a universal fallback. Callers must inspect outcomes and handle each failure class appropriately.

## 17. Why `upsert` Is Not a Default Conflict Solution

~~~java
Mono<MutationResult> result =
        customers.reactive().upsert(documentId, fullBody);
~~~

`upsert` inserts or replaces the key's body. Yet inside batches:

- Input data may be older than the currently stored document.
- Another writer may update the document between retries.
- Raw `upsert` skips Spring Data `@Version` and auditing.
- Replacing a document with a body missing fields loses data.
- SDK operation TTL/expiry/durability may differ from Repository defaults.
- Duplicate commands can re-apply desired state after another writer modified the document.

When business logic allows overwriting with a versioned target state, `upsert` can fit. When concurrent writers must be protected, use `replace` with CAS/merge logic or transactions per your invariants.

Never label every `upsert` "idempotent" under concurrent writers simply because sending the exact same body twice looks harmless.

## 18. `replace` with CAS for a Single Document

~~~java
public record ReplaceRequest(
        String documentId,
        JsonObject newFullBody,
        long expectedCas) {}
~~~

Mutation:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

Mono<MutationResult> replaceOne(
        Collection customers,
        ReplaceRequest change) {

    return customers.reactive().replace(
            change.documentId(),
            change.newFullBody(),
            replaceOptions().cas(change.expectedCas()));
}
~~~

If another writer modified the document, the stale `expectedCas` is rejected with `CasMismatchException` instead of silently overwriting.

In batches, classify conflicts explicitly and resolve them:

1. Re-read the document from active.
2. Evaluate current version and business invariants.
3. Merge or reject per policy—never overwrite blindly.
4. If still valid, replace using the **new CAS**.
5. Cap retries and log conflicts/reconciliations.

One CAS check protects **one document**. It does not cause all `replace` operations in a batch to succeed or roll back together.

## 19. Sub-Document Mutations Remain Single-Document Atomic

When only updating the JSON field `segment`:

~~~java
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;
import java.util.List;

Mono<MutateInResult> mutation =
        customers.reactive().mutateIn(
                documentId,
                List.of(MutateInSpec.replace(
                        "segment", "LOYAL")));
~~~

`mutateIn` targets actual JSON paths and avoids replacing the whole body. Multiple specs in one `mutateIn` execute atomically on **a single document**.

If you run `mutateIn` for A, B, and C inside a `Flux`:

~~~text
A -> success
B -> error
C -> success
~~~

A and C **do not automatically roll back** when B fails. Raw SDK mutations also skip Spring Data converters/auditing and must match actual field names (`@Field`).

## 20. KV Batching Differs from Multi-Document Transactions

| Property | Reactive KV Fan-Out | Transaction |
| --- | --- | --- |
| Atomic unit | Each KV operation / document | Multiple operations within transaction context |
| Multiple documents commit/roll back together | **No** | Per transaction semantics |
| Failure on item 5 | Prior items may already be persisted | Supports rollback/commit protocol |
| Per-item CAS | Supported | Handled per transaction integration |
| Timeout / commit ambiguity | Can occur | Dedicated semantics and error contract |
| Overhead | Typically lower | Higher coordination cost |
| Best fit | Imports, batch reads, best-effort independent writes | Transfers, inventory + order sharing an invariant |

A workflow like:

~~~text
1. Deduct inventory document A
2. Create Order document B
3. Write Payment record document C
~~~

If all three must succeed or fail together, **never** fire three independent `Mono` calls through `flatMap`. Use Couchbase Transactions / Spring transaction integration for your version inside a unified transaction context.

## 21. Fail-Fast Does Not Roll Back Dispatched Writes

~~~java
Flux.fromIterable(changes)
        .flatMap(change -> applyWrite(change), 16);
~~~

If one inner operation emits an unhandled `onError`, `Flux` cancels remaining inner subscriptions. However:

- Writes that already succeeded remain persisted.
- Dispatched requests already in flight may still finish on the server.
- Some operations end up with unknown outcomes due to client cancellation.
- There is no batch-wide rollback.

**Fail-fast is stream flow control**, not a transaction mechanism. Long-running jobs generally need per-item outcomes and checkpoints rather than declaring "batch failed" and replaying everything.

## 22. Partial Success Is a Business Contract

Example with 100 inputs:

~~~text
APPLIED          87
ALREADY_EXISTS    5
FAILED            6
UNKNOWN           2
-------------------
TOTAL           100
~~~

A summary type:

~~~java
public record BatchSummary(
        long requested,
        long applied,
        long conflicts,
        long failed,
        long unknown) {}
~~~

Or illustrative response:

~~~json
{
  "batchId": "import-20261125-42",
  "requested": 3,
  "items": [
    {"id": "customer::1001", "status": "APPLIED"},
    {"id": "customer::1002", "status": "ALREADY_EXISTS"},
    {"id": "customer::1003", "status": "UNKNOWN"}
  ]
}
~~~

This is an **application-designed format**, not a built-in SDK bulk response. Never return `success: true` solely because the `Flux` completed without throwing when per-key `FAILED` or `UNKNOWN` items exist.

With millions of items, persist per-key outcomes in authorized storage and return a job ID and summary via the API rather than cramming millions of statuses into one massive JSON payload.

## 23. Ambiguous Timeouts: `UNKNOWN` Items Are Not `FAILED` Items

Typical scenario:

~~~text
Client sends insert(key-A).
Server writes key-A.
Response is lost on the network.
Client gets AmbiguousTimeoutException.
~~~

On the client side, **it is uncertain whether the mutation executed or not**. On retry:

- `insert` may throw `DocumentExistsException`, yet the existing key does not prove **the same business event** wrote it.
- `upsert` may overwrite a newer edit from another writer.
- `increment` may increment **a second time**.
- `mutateIn` may replay a non-idempotent mutation.
- CAS `replace` may hit a conflict because the first attempt actually succeeded.

The Java SDK distinguishes `AmbiguousTimeoutException` from `UnambiguousTimeoutException`. Inspect error types and `ErrorContext`—never treat every timeout as guaranteed "not written."

### Handling Policy

1. Record `UNKNOWN` or "needs reconciliation" when outcomes are ambiguous.
2. Assign stable `batchId` and `eventId`/`itemId` identifiers.
3. Re-read the key and compare against payload fingerprints, versions, or idempotency markers.
4. Retry only after confirming the action can safely repeat under contract.
5. Enforce deadlines, budgets, jitter, and retry caps.
6. Never blindly retry the whole batch when only a few keys are `UNKNOWN`.

**Individual atomic writes do not mean a logical command executes exactly once across timeouts and replays.**

## 24. Never Put `retry(3)` Around an Entire Write Batch

Dangerous:

~~~java
Flux.fromIterable(changes)
        .flatMap(change -> applyWrite(change), 16)
        .retry(3);
~~~

If a single item errors, outer `retry` **resubscribes from the beginning**, re-running items that already succeeded. This can cause:

- Duplicate events and double-incremented counters.
- Upserting stale payloads over newer concurrent writes.
- Spurious `DocumentExistsException` errors on replay.
- Out-of-order overwrites across retries.
- Exponential traffic amplification when the cluster is already degraded.

The right pattern is a per-item policy:

~~~java
Flux.fromIterable(changes)
        .flatMap(change ->
                applyOneWithExplicitRetryPolicy(change),
                16);
~~~

`applyOneWithExplicitRetryPolicy` is an **illustrative application function**; classify exceptions and idempotency per operation type.

### Retry Example for Idempotent GET

~~~java
import reactor.util.retry.Retry;
import java.time.Duration;

Mono<GetResult> read = customers.reactive()
        .get(documentId)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100))
                        .filter(error -> error instanceof
                                UnambiguousTimeoutException));
~~~

This illustrates **read-only GETs** only, not a universal default policy. The SDK already has internal retry strategies; any extra retry layer must respect the **total time budget** and avoid retry storms.

Never copy this `retryWhen` onto `increment` or `upsert` without genuine idempotency.

## 25. Idempotency Keys and Checkpoints for Long-Running Jobs

For a job ingesting one million events:

~~~text
batchId = import-20261125
  event-00001 -> customer::1001
  event-00002 -> customer::1002
  event-00003 -> customer::1003
  ...
~~~

You need:

- Stable event identities across runs.
- Applied/unapplied checkpoints per chunk or partition.
- Clear `PENDING`, `APPLIED`, `CONFLICT`, `UNKNOWN`, and `FAILED` states.
- Resumability targeting only unresolved items.
- Reconciliation for ambiguous outcomes.
- Deduplication keyed by **logical event ID**, not merely document key.
- Deadlines and backoff for transient failures.
- Bounded parallel workers and resource limits upon restart.

**Warning:** Writing a "processed-event marker" in one document and modifying a `Customer` in another **is not automatically atomic**. If marker and mutation must commit together, use a transaction or an idempotent design with verifiable invariants.

### `DocumentExistsException` Does Not Automatically Equal "Event Applied"

If `insert(customerId, body)` reports exists after a retry, re-read and verify `eventId`/payload digest/canonical version. The key might already exist from a different event. Never mark every exists error as `APPLIED` without verification.

## 26. Per-Batch Bounded Concurrency Differs from Service-Wide Limits

Suppose:

~~~text
One HTTP request: flatMap(...,16)
40 concurrent HTTP requests running
=> Roughly 40 × 16 = 640 in-flight inner operations
   at those operators alone, excluding background jobs and other pods.
~~~

You need **layered limits**:

1. `maxConcurrency` per batch.
2. `maxBatchSize` for keys per request.
3. Bulkhead/admission caps on concurrent batch requests.
4. Rate limiters per tenant/API operation.
5. Pod-wide in-flight KV operation limits if needed.
6. Distributed quotas/concurrency controls across pods.
7. Bounded queues with timeouts and backpressure.
8. Job schedulers and priorities for long-running background batches.
9. Fail-fast load shedding instead of unbounded queues.
10. Monitoring by operation and outcome.

**`flatMap(..., 16)` is neither a global semaphore nor a distributed rate limiter.**

When concurrent HTTP traffic spikes, enforce max concurrent executions or return `429`/`503` per API policy rather than assuming per-batch caps suffice.

## 27. Capping In-Flight Count Is Not a QPS Cap

- **Concurrency**: how many operations are simultaneously unfinished.
- **Rate**: how many operations start per second.

For instance, 16 in-flight operations at low latency yield very high QPS; at high latency they yield lower QPS. Thus:

| Goal | Suitable Mechanism |
| --- | --- |
| Prevent excessive pending KV requests | `flatMap(..., N)` / bulkhead |
| Cap at 500 new writes/s | Time-window rate limiter |
| Restrict each client to at most 200 IDs | API validation |
| Prevent unbounded queues | Bounded queue / admission control |
| Limit concurrent jobs | Job scheduler / concurrency gate |
| Relieve hot-key contention | Keyed serialization or key partitioning by design |

`delayElements(...)` slows a single stream, yet **is not** a distributed global rate limiter across hundreds of subscriptions and multiple pods.

## 28. Use Chunked `buffer` Instead of Collecting Everything

When the ID source is a streamable `Flux<String>`:

~~~java
Flux<BatchSummary> summaries =
        sourceIds
                .buffer(200)
                .concatMap(chunk -> processOneChunk(chunk, 16));
~~~

`processOneChunk(...)` is an application function returning `Mono<BatchSummary>`, running bounded KV fan-out inside the chunk and persisting a checkpoint before completing.

Breakdown:

- `buffer(200)` groups up to 200 elements in Reactor.
- `concatMap` processes chunks sequentially at this level.
- Inside each chunk, up to 16 operations run concurrently when using `flatMap(..., 16)`.
- Advances to the next chunk only after the prior chunk finishes and records outcomes/checkpoints per policy.

To process 4 chunks concurrently:

~~~java
sourceIds.buffer(200)
        .flatMap(
                chunk -> processOneChunk(chunk, 16),
                4);
~~~

Structurally, inner KV ops can reach **4 × 16 = 64** in that pipeline. Picking concurrency at **each tier** without multiplying totals causes oversubscription.

**`buffer(200)` does not turn 200 KV calls into one atomic network command or cut round trips like a wire-level bulk protocol.**

## 29. `reduce` Results Without Holding Every Document in Memory

When a job only needs summary counts:

~~~java
public record OutcomeCounts(
        long found,
        long missing,
        long failed) {

    public OutcomeCounts add(LookupOutcome outcome) {
        return switch (outcome.status()) {
            case FOUND ->
                new OutcomeCounts(found + 1, missing, failed);
            case NOT_FOUND ->
                new OutcomeCounts(found, missing + 1, failed);
            case FAILED ->
                new OutcomeCounts(found, missing, failed + 1);
        };
    }
}
~~~

Computing the summary:

~~~java
Mono<OutcomeCounts> counts = readMany(customers, requests)
        .reduce(
                new OutcomeCounts(0, 0, 0),
                OutcomeCounts::add);
~~~

`reduce` keeps a tiny accumulator without retaining every JSON body. Yet if failures must be resumable, **summary counts alone are insufficient**: persist per-key statuses or checkpoints to durable storage.

If consumers genuinely need each row's data, stream or batch them rather than calling `collectList()` on millions of bodies.

## 30. `CompletableFuture.allOf` Does Not Bound Concurrency

An overload-prone pattern:

~~~java
List<CompletableFuture<GetResult>> futures = ids.stream()
        .map(id -> customers.async().get(id))
        .toList();

CompletableFuture<Void> all = CompletableFuture.allOf(
        futures.toArray(new CompletableFuture[0]));
~~~

The stream launches **every GET immediately** while constructing the list. `allOf` only awaits completions—it **does not** cap in-flight requests.

If using the async API:

- Partition inputs into finite windows/chunks.
- Launch futures for the next window only as capacity frees up.
- Never call `join()` or `get()` on SDK I/O callback threads.
- Classify errors per future rather than relying solely on `allOf` failing as a whole.
- Manage cancellation, ambiguity, and memory.
- Reuse the shared `AsyncCollection` and `Cluster`.
- Never spin up one executor thread per document just to wrap blocking calls.

For flexible fan-out and error handling, Couchbase Java SDK docs suggest the **reactive API** is usually cleaner.

## 31. WebFlux: `Mono.just(blockingCall())` Still Blocks

Wrong:

~~~java
Mono<GetResult> bad = Mono.just(
        customers.get(documentId));
~~~

`customers.get(documentId)` executes **eagerly right before** `Mono.just` receives the argument, blocking the caller thread.

If forced to bridge a blocking library:

~~~java
Mono<GetResult> bridge =
        Mono.fromCallable(() -> customers.get(documentId))
                .subscribeOn(Schedulers.boundedElastic());
~~~

That is still **blocking I/O**, merely offloaded to another scheduler and consuming threads/queues. When the SDK offers reactive APIs, prefer:

~~~java
Mono<GetResult> nonBlocking =
        customers.reactive().get(documentId);
~~~

Never call `block()` on a WebFlux event-loop thread. Never call `subscribe()` inside a service and return "success" before writes finish; return the publisher tied to the request or job lifecycle.

### `Flux.parallel()` Is Not the Default Choice

The reactive SDK already performs non-blocking I/O. `parallel().runOn(Schedulers.parallel())` does not speed up the Data Service and makes concurrency/ordering harder to reason about. Start with `flatMap(..., N)`; if heavy CPU work exists downstream, profile first and offload only the **CPU stage** to an appropriate scheduler.

## 32. Cancellation and Overall Timeouts Do Not Roll Back Operations

Applying a batch-wide timeout:

~~~java
Flux<WriteOutcome> batch =
        insertMany(customers, input)
                .timeout(Duration.ofSeconds(5));
~~~

When Reactor times out or cancels the subscription:

- Already completed operations remain applied.
- Already dispatched requests may still execute on the server.
- Unreported keys cannot be assumed "not written."
- Lost responses leave `UNKNOWN` states.
- There is no transaction-style rollback.

**Set two-tier timeouts:** per-KV operation and overall batch/job budget. Batch deadlines must account for item count, concurrency, retries, and real SLAs rather than blindly multiplying `N × perItemTimeout`.

If a bulk write times out, recover via checkpoints and reconciliation—never unconditionally replay the whole input list.

## 33. Spring Data Mapping, `@Version`, and Raw SDK

Spring Data entity:

~~~java
@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Version
    private Long version;

    @Field("display_name")
    private String displayName;

    private String tenantId;
}
~~~

Repository `save(...)` runs configured mappings, converters, optimistic locking, and callbacks.

Raw SDK:

~~~java
customers.reactive().upsert(documentId, rawJson);
~~~

**Does not automatically run** Spring Data's:

- `@Field` and custom converters mapping Java properties to JSON fields.
- `@Version` CAS checks.
- Auditing and lifecycle callbacks.
- Entity expiry policies if the raw operation sets different TTL options.
- Tenant security and business invariants.

When the same documents are written by both Repository and SDK batches, enforce a unified **document contract** and cross-path integration tests. Use the direct SDK when per-key options/outcomes, reactive orchestration, or low-level KV operations are needed beyond Repository/Template convenience—do not migrate every entity mutation to raw SDK just because batching is used somewhere.

## 34. TTL and Durability Are Per-Mutation Options

Expiry example:

~~~java
import java.time.Duration;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

Mono<MutationResult> write = customers.reactive().insert(
        documentId,
        body,
        insertOptions().expiry(Duration.ofDays(30)));
~~~

Durability example:

~~~java
import com.couchbase.client.java.durability.DurabilityLevel;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

Mono<MutationResult> durable = customers.reactive().upsert(
        documentId,
        body,
        upsertOptions().durability(DurabilityLevel.MAJORITY));
~~~

- TTL semantics differ across insert/replace/upsert, `maxTTL`, and preserve-expiry options; verify for your version.
- Durability applies only to the configured operation—**it does not make a batch atomic**.
- Higher durability can increase latency, shifting the optimal `maxConcurrency`.
- Never infer from `UNKNOWN` that durability failed or the write did not occur.
- Sharing `Cluster` does not give Repository/Template and direct SDK calls identical mutation options.

## 35. When Is SQL++ DML Better Than KV Fan-Out?

When updating **every document matching a predicate**:

~~~sql
UPDATE `shop`.`crm`.`customers` AS c
SET c.segment = "LOYAL"
WHERE c.tenantId = $tenantId
  AND c.loyaltyPoints >= $minPoints;
~~~

SQL++ DML avoids "query thousands of IDs, then get/replace each document." Still evaluate:

1. Indexes and `EXPLAIN` for the predicate.
2. Risk of updating the wrong tenant or collection.
3. Whether `mutationCount` and timeouts suffice for reconciliation.
4. CAS, transaction, and business invariant requirements.
5. Whether per-key outcomes or only a total count is needed.
6. Whether pushing bulk load onto the Query Service hurts OLTP traffic.
7. Idempotency and rollback/recovery plans on failure.

**A SQL++ `UPDATE` statement is not a default replacement for a multi-document transaction.** When invariants demand all-or-nothing, use the appropriate transaction API.

With an **explicit list of keys** and independent mutations, bounded KV fan-out often offers cleaner per-key error control.

## 36. Measuring Both Throughput and Tail Latency

Monitor:

| Metric | What to Watch |
| --- | --- |
| In-flight KV operations | Is the concurrency budget respected? |
| Items/s and batch completion time | Overall throughput and latency |
| KV p50/p95/p99 | Per-operation tail latency |
| Batch p95/p99 | End-to-end wait per caller/job |
| `RequestCanceled`/timeouts | Are SDK or server overloaded? |
| Ambiguous/`UNKNOWN` outcomes | How much reconciliation is triggered? |
| CAS conflicts / `DocumentExists` | Contention or data-quality issues? |
| Retry attempts | Signs of a retry storm? |
| JVM heap/GC | Memory pressure from buffers/`collectList`? |
| Pending queue depth | Unbounded queue growth? |
| Data Service CPU/disk/vBuckets | Hot nodes or hot keys? |
| Per-tenant throughput | One tenant starving others? |
| Completed vs. unresolved items | Unreconciled job backlog? |

Benchmark a representative workload:

~~~text
Concurrency:   1, 4, 8, 16, 32, 64
Batch sizes:   100, 1000, 10000
Operations:    GET, INSERT, REPLACE(CAS)
Payloads:      small, medium, large
Durability:    default, MAJORITY
~~~

Never pick concurrency purely from the lowest p50. Evaluate **p99, error rates, memory, and impact on OLTP queries/transactions sharing the cluster**.

## 37. Choosing `maxConcurrency` Based on Evidence

Tuning questions:

- Is the workload read-only or mutating?
- Are payloads and serialization costs large?
- Are keys evenly distributed or hitting a hot key?
- Are high durability or replica counts required?
- How many HTTP requests and background jobs run concurrently?
- How many pods share the `Cluster`?
- What are network latency and timeout budgets?
- How much do p95/p99 climb when moving from 16 to 32?
- Do retry/timeout rates increase?
- Must other services retain priority?
- When queues fill up, return `429`/`503` or wait boundedly?
- Is there an SLO for reconciliation, not just request success?

**There is no universal ideal `maxConcurrency=16`.** Increase in benchmarked steps until throughput stops scaling proportionally or latency/errors/resources breach acceptable limits.

## 38. Per-Item Multi-Tenant Security

A bulk endpoint can touch data for many users or records in a single call. Therefore:

1. Obtain the tenant from the authenticated principal/context.
2. Validate **every key**, not just the first key in the batch.
3. Block arbitrary request-supplied bucket/scope/collection selection.
4. Prevent cross-tenant key prefixes from crossing boundaries; prefix checks alone never replace full authorization when key formats are untrusted.
5. Cap ID counts, write sizes, rates, and concurrency per tenant.
6. Re-verify authorization when reading/hydrating documents as needed.
7. Log outcomes with masked/hashed IDs per policy.
8. Never return raw `ErrorContext`, tokens, or PII in responses.
9. Audit authorization and origin of bulk mutations.
10. Restrict service-account RBAC to exact keyspaces and operations.

**A concurrency cap is not a security boundary.** Even a batch of `N=1` leaks data if tenant validation fails.

## 39. Integration Tests for Bounded Bulk Reads

Seed:

~~~text
customer::A -> body A
customer::B -> body B
customer::C -> body C

Input [A, missing, B, A]
~~~

Expectations:

- **4 outcomes** if the contract preserves duplicate positions.
- **3 `FOUND`**, **1 `NOT_FOUND`**.
- Every outcome carries its matching key and position.
- Do not assert `flatMap` emits in input order.
- With `flatMapSequential`, output matches input order.
- Zero cross-tenant bodies leak through.
- Concurrency 1, 4, and 16 yield the same result set (do not assert completion order).
- Never call `Cluster.connect(...)` per key.

### Testing Max Concurrency

Using an instrumented stub `Mono` source:

~~~text
active += 1 on inner subscribe
active -= 1 on inner terminate/cancel
maxActive = max(maxActive, active)
assert maxActive <= maxConcurrency
~~~

This operator-semantics test does not replace real Couchbase integration tests, yet verifies **the bound within one subscription**. Service-level tests must fire multiple concurrent subscriptions to verify global admission policies.

## 40. Integration Tests for Writes, CAS, and Idempotency

**A. Insert conflicts**

~~~text
Seed: A already exists, B is missing, C is missing
Batch: insert(A), insert(B), insert(C)
Expect: ALREADY_EXISTS, APPLIED, APPLIED
~~~

Verify A is not overwritten. If retried after a timeout and B now exists, mark "event B applied" only after verifying the current body/event ID matches.

**B. CAS**

1. Read A to obtain `CAS1`.
2. Another writer updates A, producing `CAS2`.
3. Batch sends `replace(A, expectedCas=CAS1)`.
4. Verify `CasMismatchException` / conflict outcome.
5. Verify the other writer's update is preserved.
6. Verify `CAS1` is not retried indefinitely.

**C. Same key**

Send two sequential changes on A, comparing `flatMapSequential` and `concatMap`. Demonstrate that the former **preserves output order only**, whereas the latter can preserve execution order because inner publishers subscribe sequentially.

**D. Replay**

Simulate a job restart and replay only pending/unknown items per policy; never blindly re-increment counters or re-upsert everything without checking.

**E. Data configuration**

Verify matching bucket/scope/collection, `@Field` JSON mapping, TTL, CAS, auditing, and tenant authorization when Repository and SDK share writes.

## 41. Fault Injection and Recovery Testing

| Scenario | What to Prove |
| --- | --- |
| `DocumentNotFound` on one item | Item is tracked, not silently dropped |
| `DocumentExists` during insert | Existing record is not overwritten by upsert |
| CAS mismatch | Concurrent update is not lost |
| Ambiguous timeout | Recorded as `UNKNOWN` and reconciled |
| `RequestCanceled` under load | Telemetry recorded; never disguised as 404 |
| Cluster failover/rebalance | Partial outcomes captured and safely resumable |
| Batch cancellation | Never claims in-flight writes rolled back |
| Process crash mid-chunk | Checkpoint resumes safely |
| 100 concurrent bulk HTTP requests | Global in-flight budget enforced |
| 100,000 IDs | Bodies never accumulated in a single list |
| Wrong scope/collection | Tests catch keyspace mismatch |
| Missing RBAC | Never falls back to high-privilege credentials |
| Non-default TTL/durability | Entity policies remain intact |
| Duplicate event/key | Idempotency and ordering rules hold |
| Slow network, high tail latency | Bounded concurrency keeps resources stable |

Use isolated test clusters—never inject faults in production to test behavior.

## 42. Common Mistakes

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| Blocking KV on WebFlux event loop | Blocks request threads | Reactive SDK |
| `flatMap` with no concurrency policy | Easy overload or unpredictable fan-out | `flatMap(..., N)` |
| Launching all futures then `allOf` | No in-flight cap | Windowing / reactive |
| Thinking `flatMap(..., N)` caps cluster-wide load | `N` applies per subscription only | Global bulkhead / rate limiting |
| `flatMapSequential` to enforce write order | Guarantees output order only | `concatMap` / keyed serialization |
| `collectList` on millions of bodies | OOM / GC pauses | Streaming / chunks |
| `onErrorResume(e -> Mono.empty())` on all errors | Hides partial failures | Per-key outcomes |
| Outer `retry(3)` around batch writes | Replays already succeeded items | Per-item policy + idempotency |
| `upsert` to resolve all conflicts | Overwrites newer updates | `insert` / CAS / merge |
| Treating ambiguous timeout as definite failure | Duplicate side effects | `UNKNOWN` + reconciliation |
| Treating `DocumentExists` as same event | Key may hold a different payload | Verify event/payload |
| Treating KV batching as a transaction | Partial commits | Transactions when required |
| Treating `buffer(200)` as an atomic wire bulk | Wrong semantics | Treat as client-side chunking |
| Mapping raw SDK like Spring entities | Breaks `@Field`, CAS, TTL | Explicit document contract |
| Per-batch cap without HTTP admission limits | Overload with many callers | Global admission control |
| Skipping per-key tenant validation | Bulk data leak | Trusted auth and routing |

## 43. Technique Selection Matrix

| Use Case | Starting Choice | Reason |
| --- | --- | --- |
| Read 50 independent keys | `flatMap(..., N)` | Concurrent KV within budget |
| Read 50 keys in input order | `flatMapSequential(..., N)` | Ordered output |
| Two mutations must execute sequentially on one key | `concatMap` / keyed queue | Ordered side effects |
| Ingest 10,000 new docs without overwriting | `insert` + chunks + per-key outcomes | Detects conflicts and supports replay |
| Sync desired state allowed to replace | `upsert` with version/idempotency policy | Intentional overwrite |
| Optimistically locked edit | `replace` with CAS | Prevents lost updates |
| Update a few fields in one document | `mutateIn` | Single-document atomicity |
| Three documents commit/roll back together | Transaction | Multi-document atomicity |
| Update all docs matching a predicate | SQL++ DML when appropriate | Avoids enumerating IDs |
| Stream millions of IDs | Bounded stream / chunks / checkpoints | Bounds memory and enables restart |
| Need batch progress/auditing | Per-key outcomes + job store | Visibility into partial successes |
| Logical event exactly-once across retries | Idempotency / transaction / event log | Concurrency caps alone are insufficient |
| Hot key | Keyed serialization / partitioning | Protects order and reduces contention |
| 100 concurrent HTTP bulk callers | Global bulkhead / rate limiter | Per-batch `N` is insufficient |

## 44. Code Review Checklist

### Semantics and Concurrency

- [ ] Partial-success vs. all-or-nothing contract is stated explicitly.
- [ ] `maxConcurrency` and input caps have concrete, benchmarked values.
- [ ] Global request/job admission controls exist for high traffic.
- [ ] Choice of `flatMap`/`flatMapSequential`/`concatMap` matches **actual ordering requirements**.
- [ ] Duplicate keys are not accidentally dropped by `distinct` or overwritten outside contract.
- [ ] Blocking SDK calls never run on WebFlux event-loop threads.
- [ ] No unbounded `collectList()` calls.
- [ ] Large jobs use chunking and checkpoints.

### Correctness

- [ ] `NOT_FOUND` is kept distinct from `FAILED` and `UNKNOWN`.
- [ ] Whole write batches are never blindly retried.
- [ ] Ambiguous timeouts go through reconciliation.
- [ ] `DocumentExists` verifies event identity before being treated as idempotent success.
- [ ] CAS is applied wherever lost updates must be prevented.
- [ ] Multi-document all-or-nothing invariants use transactions.
- [ ] Raw SDK paths honor `@Field`/`@Version`/TTL/durability contracts.
- [ ] Every item passes tenant authorization.

### Operations and Testing

- [ ] `Cluster`/`Collection` are Spring-managed, never reconnected per key.
- [ ] Metrics track throughput, p95/p99, in-flight count, retries, conflicts, and unknowns.
- [ ] Integration tests against real Couchbase cover insert conflicts, CAS, TTL, and tenants.
- [ ] Fault injection tests timeouts and cancellations in test environments.
- [ ] Queues/bulkheads and per-tenant/operation rate limits are in place.
- [ ] Bodies, tokens, and sensitive `ErrorContext` details are never logged publicly.
- [ ] Jobs resume safely after crashes without blind duplication.

## 45. Hands-On Exercise

**A. Bounded Bulk GET**

1. Seed 500 Customers in `shop.crm.customers`.
2. Inject the Spring-managed `Cluster` and hold `Collection` in the adapter.
3. Implement `readMany` with `flatMap(..., 16)` returning `LookupOutcome`.
4. Include 10 missing IDs and verify `NOT_FOUND`.
5. Include duplicate IDs and verify `position` tracking.
6. Compare behavior with `flatMapSequential`.
7. Benchmark concurrency levels 1, 4, 8, 16, and 32.
8. Cap API input at 200 IDs.
9. Verify cross-tenant data cannot be read.

**B. Bulk INSERT with Per-Key Outcomes**

1. Use `InsertRequest` with stable keys.
2. Implement `insertMany` over `customers.reactive().insert`.
3. Pre-seed 5 colliding keys to trigger `DocumentExistsException`.
4. Record per-key outcomes and summarize `APPLIED`/`CONFLICT`/`UNKNOWN`/`FAILED`.
5. Simulate an ambiguous timeout and design reconciliation.
6. Process in 200-item chunks, saving checkpoints after each chunk.
7. Test crash recovery without blindly replaying the whole batch.

**C. CAS and Same-Key Ordering**

1. Read a Customer to obtain `CAS1`.
2. Have another writer modify that Customer.
3. Attempt a replace with `CAS1` and verify conflict handling.
4. Send two mutations on the same key with `flatMap(..., 2)`.
5. Test `flatMapSequential` and observe it preserves output order only.
6. Fix execution order with `concatMap` or a keyed queue.
7. Verify Spring Data `@Version` and raw JSON field mappings match.

**D. Architecture and Operations**

1. Benchmark 1,000 KV writes vs. SQL++ `UPDATE WHERE` on an equivalent workload.
2. Describe a scenario requiring a 3-document transaction.
3. Design a global bulkhead for 50 concurrent bulk HTTP requests.
4. Test high latency, cancellation, and retries.
5. Diagram the timeline where the server commits yet the client misses the ack.
6. Write an ADR explaining chosen concurrency, rate caps, and partial-failure policy.

### Self-Check Questions

1. Does the Couchbase Java SDK provide a generic bulk API that automatically wraps multiple KV writes in a transaction?
2. How do `Collection.get`, `async().get`, and `reactive().get` differ?
3. What exactly does `flatMap(..., 16)` limit?
4. Why can 40 HTTP requests exceed 16 total in-flight KV operations?
5. Does `flatMapSequential` guarantee same-key write execution order?
6. When is `concatMap` preferable to `flatMap`?
7. Why can `onErrorResume(e -> Mono.empty())` be dangerous?
8. Can `collectList` defeat the memory benefits of bounded concurrency?
9. Does `buffer(200)` create an atomic network command?
10. Does `CompletableFuture.allOf` bound how many futures are created?
11. Does a failure on item 5 roll back mutations 1–4?
12. Is `DocumentExistsException` alone proof that an event already succeeded?
13. Does `AmbiguousTimeoutException` prove a write never occurred?
14. Why can retrying an entire write `Flux` cause duplicates?
15. What kind of conflict does CAS prevent, and does it span multiple documents?
16. Does raw SDK `upsert` automatically apply Spring Data `@Version`?
17. How do a concurrency cap and a rate limit differ?
18. When is SQL++ `UPDATE` better than KV fan-out?
19. When must a transaction be used?
20. Which test proves your per-subscription in-flight cap?
21. Which test verifies partial outcomes and safe replay?
22. Why does fail-fast not guarantee in-flight writes rolled back?
23. Why do long-running jobs need checkpoints and idempotency?
24. Which metrics warn that concurrency has been pushed too high?

## 46. Official Documentation and Version Verification

- [Couchbase Java SDK — Async and Reactive APIs](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html): `async()`, `reactive()`, Reactor batching, and per-key error handling.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `insert`, `upsert`, `replace`, CAS, expiry, and durability.
- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): ambiguous/unambiguous timeouts, `RequestCanceled`, `ErrorContext`, and idempotency.
- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): multi-document atomicity under transaction contexts.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): single-document `mutateIn`.
- [Java SDK API — ReactiveCollection](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/ReactiveCollection.html): `Mono` signatures for KV operations.
- [Java SDK API — AsyncCollection](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/AsyncCollection.html): `CompletableFuture` variants.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `flatMap`, `flatMapSequential`, `concatMap`, prefetch, and concurrency.
- [Project Reactor — Batching, Grouping, Windowing](https://projectreactor.io/docs/core/release/reference/advancedFeatures/advanced-three-sorts-batching.html): `buffer`/`groupBy` and caveats.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `onErrorResume`, `retryWhen`, and termination.
- [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): entity CRUD and mapping.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity operations and SDK extension options.
- [Couchbase Server — SQL++ UPDATE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): predicate-based DML.

**Version notes:** Examples reflect **Couchbase Java SDK 3.x** and **Project Reactor 3.x** APIs. Verify types/methods/options, exception hierarchies, TTL/durability behavior, Spring mapping, and retry policies against your actual pinned dependencies. `LookupOutcome`, `WriteOutcome`, batch summaries, bulkheads, and checkpoints are **application architecture types**, not a built-in SDK bulk transaction API. Technical/editorial Content QA and integration testing occur after authoring.

> **Key Takeaway:** Bounded concurrency **protects your system when processing many documents**—it does not create a transaction. Use `flatMap(..., N)` for independent I/O, `flatMapSequential` when ordered results are needed, and `concatMap`/keyed serialization when **side-effect** ordering matters. Enforce input and global limits, track per-key outcomes, reconcile ambiguous timeouts with idempotency, use CAS for single documents, and use transactions for multi-document invariants. A fast batch that cannot be reconciled is not a reliable batch.

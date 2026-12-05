# Subscription Cancellation and In-Flight Task Cancellation

In **SPRING_DATA_COUCHBASE**, a reactive query or write is typically represented by a `Mono` or `Flux`. When an HTTP client closes the connection, a stream only needs the first three results, or the application hits a timeout, **the subscriber can cancel the subscription**. This signal is valuable: it gives upstream a chance to stop emitting data and clean up unneeded resources. However, **cancelling a subscription does not guarantee cancelling an already-sent Couchbase task**, much less rolling back a mutation.

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_COUCHBASE** module. Within the module scope, we build a document access layer using Spring Data, repositories, `CouchbaseTemplate`/`ReactiveCouchbaseTemplate`, and SQL++, while understanding buckets/scopes/collections, secondary indexes, TTL, CAS, transactions, and reactive API choices to balance performance, consistency, and operability. This topic focuses on **the path of the cancel signal**, **actual impact at the SDK/Server boundary**, and **how to verify the outcome of operations already started**.

> **Most important principle:** `cancel()` states that *the subscriber no longer wants data from this subscription*. It **does not confirm** that Couchbase has not executed `save`/`delete`, does not guarantee the Query Service stops immediately, does not prove a transaction rolled back, and does not replace idempotency/CAS.

## 1. Learning Objectives

After this lesson, you can:

1. Explain `Subscription.cancel()` in Reactive Streams and distinguish it from `onComplete`, `onError`, and `Mono.empty()`.
2. Identify sources of cancellation: HTTP disconnects, `take`, `next`, `timeout`, branch switching, errors in `flatMap`, and job shutdown.
3. Distinguish **upstream subscription cancellation**, **stopping SDK row emission**, **stopping queries at the Query Service**, and **cancelling/rolling back mutations**.
4. Use `doOnCancel`/`doFinally` to observe and clean up state at the right point in the pipeline.
5. Avoid treating `doFinally(CANCEL)` as proof a write did not commit.
6. Design timeouts/short-circuiting for queries while placing `WHERE`, `ORDER BY`, `LIMIT`, and indexes properly on the server side.
7. Cap fan-out and release permits on cancel while recognizing the gap between **app-side in-flight** and **still-running server commands**.
8. Identify risks of retrying/re-subscribing after timeouts for inserts, updates, deletes, audits, and transactions.
9. Use deterministic IDs/idempotency keys, CAS/`@Version`, and final-state verification mechanisms.
10. Write `StepVerifier` cancellation tests, compare upstream/downstream signals, and build Couchbase integration tests for your actual version.

## 2. Cancellation Is a Control Signal, Not a Data Result

A Reactive Streams `Publisher` can emit `onNext` followed by a terminal signal:

```text
onSubscribe(subscription)
  -> request(n)
  -> onNext(value) ...
  -> onComplete() OR onError(error)
```

`cancel` flows in the opposite direction:

```text
subscriber
  -> subscription.cancel()
  -> upstream is notified data is no longer needed
```

`cancel` is **not** a special `onNext`, nor `onComplete` or `onError` emitted downstream by the publisher. It is a notification from downstream to upstream signaling loss of interest.

Pure Reactor example:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean();

Mono<String> source = Mono.<String>never()
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source)
    .thenCancel()
    .verify();

org.assertj.core.api.Assertions.assertThat(cancelled.get())
    .isTrue();
```

In this example there is no Couchbase, no SQL++, and no real I/O. The test only verifies that the Reactor source **invoked its cancellation hook**.

### 2.1. Do Not Confuse with Empty Completion

| Scenario | Interpretation | Signal |
| --- | --- | --- |
| `Mono.just(customer)` | Has one result and completes | `onNext` → `onComplete` |
| `Mono.empty()` | Completes normally with no item | `onComplete` |
| `Mono.error(error)` | Operation signals failure | `onError` |
| `Mono.never()` then subscriber cancels | Subscriber stops waiting | `cancel` sent to source |
| `Flux.take(3)` received three items | Downstream finishes its local goal; upstream may be cancelled | Downstream `onComplete`, upstream `cancel` |

If `findById(id)` returns empty, it does **not** mean "the SDK cancelled the query." And if a client cancels, never convert that event into a "document not found."

### 2.2. Cancellation Can Race with Results

Between a cancel call and an in-flight `onNext`/`onComplete`, a **race condition** can occur. Never write business logic relying on strict wall-clock ordering between "client disconnected" and "Couchbase wrote" without a dedicated verification protocol.

## 3. Path Across Layers of a Couchbase Request

```mermaid
flowchart TD
    A[HTTP client or job subscriber] --> B[WebFlux / Reactor]
    B --> C[Spring Data reactive repository or template]
    C --> D[Couchbase Java SDK reactive API]
    D --> E{Operation path}
    E --> F[KV Service: get / insert / replace / remove]
    E --> G[Query Service: SQL++]
    G --> H[Index Service / fetch / sort]
    A -. disconnects .-> I[Downstream may cancel subscription]
    I -. cancel .-> B
    B -. propagates cancel if supported .-> C
    C -. best effort .-> D
    D -. depends on API, version, and timing .-> E
```

Separate **opportunities to stop work** at each layer from **final data guarantees**.

| Boundary | What can be observed | What **must not be inferred** |
| --- | --- | --- |
| HTTP → WebFlux | Client disconnects or request aborted | That all side effects rolled back. |
| Reactor → repository | Subscription sees `CANCEL`, upstream notified | That the Query Server closed work instantly. |
| Repository → SDK | SDK may stop waiting/emitting results | That an already-sent operation was definitely recalled. |
| SDK → KV Service | May abort before sending or stop awaiting | That an already-sent mutation definitely did not commit. |
| SDK → Query Service | May end stream/attempt to stop query per API | That index scans/aggregates/sorts consumed no resources. |
| Transaction | Caller stopped waiting/outcome unknown | That the transaction definitely aborted/rolled back. |

**The SDK/Server boundary depends on the version** of Couchbase Java SDK, Spring Data Couchbase, and operation type. Never make blanket claims like "cancel always cancels SQL++ queries" or "cancel never saves anything"; check release docs and measure in practice.

## 4. Entity and Repository Context

Suppose we use bucket `app`, scope `crm`, collection `customers`. A document:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "display_name": "Lan Anh",
  "status": "ACTIVE",
  "loyalty_points": 100
}
```

Document ID `customer::tenant-a::C001` is a separate key-value key and does not need a JSON `id` field.

```java
package example.crm;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_code")
    private String customerCode;

    @Field("display_name")
    private String displayName;

    @Field
    private String status;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Version
    private Long version;

    protected Customer() {}

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Integer getLoyaltyPoints() { return loyaltyPoints; }

    public void setStatus(String status) {
        this.status = status;
    }

    public void setLoyaltyPoints(Integer points) {
        this.loyaltyPoints = points;
    }

    // Constructors and other getters/setters omitted.
}
```

`@Id` maps the document ID, `@Field` maps Java properties to JSON fields, and `@Version` can participate in optimistic locking/CAS on paths supported by your Spring Data Couchbase version.

Repository:

```java
package example.crm;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

`findById(id)` typically uses a **KV lookup**; `findByTenantIdAndStatus` typically uses **SQL++ via the Query Service/secondary index**. One returns at most one document, while the other can return thousands of rows. Resource savings upon cancellation therefore differ.

## 5. Assembly, Subscription, Execution, and Cancellation

```java
Mono<Customer> read = repository.findById(documentId);
```

Creating `read` does not yet prove the document was read. A valid subscriber triggers consumption:

```java
Mono<Customer> observed = repository.findById(documentId)
    .doOnSubscribe(sub ->
        logger.debug("subscribed to customer read")
    )
    .doOnCancel(() ->
        logger.debug("read subscription was cancelled")
    );
```

`logger` is an application-provided logger. These callbacks observe the reactive lifecycle; they are **not** direct measurements of requests received by the server.

### 5.1. Cancelling Before the SDK Sends Differs from Cancelling After

Consider a timeline of milestones:

```text
T0: Construct Mono (assembly)
T1: Subscriber subscribes
T2: SDK prepares operation
T3: Request sent to Couchbase
T4: Couchbase processes
T5: Response returns to SDK
T6: Mapper emits onNext/onComplete
```

If cancellation occurs **before T3**, an implementation may prevent sending the command and save I/O. If cancellation occurs **after T3**, you cannot assume the backend stopped processing or did not commit. Near T5–T6, results and cancellation can race.

None of these timestamps form an atomic boundary jointly controlled by Reactor and Couchbase.

### 5.2. Hot/Shared Publishers Have a Different Lifecycle Than Cold Sources

A repository operation publisher usually behaves as a cold source, but after applying `cache()`, `share()`, or building a hot source with `Sinks`, upstream lifecycle changes. One subscriber cancelling **does not necessarily cancel shared work for other subscribers**.

Example:

```java
Mono<Customer> shared = repository.findById(id)
    .cache();
```

With `Mono.cache()`, the source can keep running once the first subscription occurs, even if one downstream loses interest, depending on overload/version semantics. **Do not use cached publishers to assume cancellation stops operations.** Also set explicit cache TTLs when data has TTL or changing permissions, and never cache another tenant's data under a shared key.

## 6. Common Cancellation Sources in Applications

| Source | Example | Impact to analyze |
| --- | --- | --- |
| Client disconnect | Browser closes tab mid-query | WebFlux can cancel the response publisher. |
| `Flux.take(n)` | Need only 10 items from a large query | Upstream can be cancelled once 10 arrive. |
| `Flux.next()` | Take only the first row from `Flux` | Remaining rows are no longer needed by subscriber. |
| `Mono.timeout(...)` | KV read misses deadline | Upstream can be cancelled; downstream gets timeout error. |
| `Flux.timeout(...)` | Next item takes too long | Upstream can be cancelled after timeout. |
| `takeUntil`/`takeWhile` | Stop on sentinel/predicate | Can terminate early and stop requesting upstream. |
| Inner error in `flatMap` | One lookup fails | Sibling active inners may be cancelled. |
| `Mono.firstWithSignal` | Multiple sources race; first wins | Losing sources may be cancelled. |
| Job shutdown | Job owner disposes `Disposable`/scope | Clean up resources and handle job state. |
| `StepVerifier.thenCancel()` | Intentional test | Proves only the Reactor mechanism under test. |

Exact behavior varies by operator and Reactor version; key questions are **who owns the subscription**, **at what point cancellation occurs**, and **what stage the backend operation reached**.

## 7. `take(n)` and Two Different Termination Perspectives

Example:

```java
Flux<Customer> ten = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .take(10);
```

To the **final subscriber**, `ten` can emit 10 customers and `onComplete` normally. Yet to the **upstream repository/SDK**, `take` can send **`cancel`** once enough items arrive.

```text
Repository Flux  ->  take(10)  ->  HTTP subscriber
      CANCEL <---            ---> onComplete
```

There is no contradiction: **where you observe** determines whether you see `CANCEL` or `ON_COMPLETE`.

### 7.1. Placing `doFinally` Before and After `take`

```java
Flux<Customer> result = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .doFinally(signal ->
        metrics.recordRepositorySignal(signal)
    )
    .take(10)
    .doFinally(signal ->
        metrics.recordResponseSignal(signal)
    );
```

`metrics` is an illustrative application component. When the query has more data and downstream receives ten items:

- The hook **before `take`** can observe `SignalType.CANCEL` because `take` stops the source.
- The hook **after `take`** usually observes `SignalType.ON_COMPLETE` because downstream achieved its count.
- Neither hook proves the Query Service scanned only ten documents.

If the source finishes naturally with fewer than ten items, the upstream hook observes `ON_COMPLETE` instead of cancel. Conclusions must therefore account for the fixture and observation point.

### 7.2. `next()` Also Typically Short-Circuits

```java
Mono<Customer> firstObserved = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .next();
```

`next()` takes the first item from a `Flux`; it does not define "newest customer" or "highest points." If the query lacks `ORDER BY` and `LIMIT 1` on the server, the first item simply reflects source emission order without business guarantees.

## 8. `take(n)` Does Not Replace SQL++ `LIMIT n`

An operational mistake:

```java
Flux<Customer> preview = repository.findByTenantIdAndStatus(
    "tenant-a", "ACTIVE"
).take(20);
```

This only caps **items flowing downstream**. Couchbase Server may already have:

- Scanned many index entries before row one.
- Fetched many documents for filtering/projection.
- Sorted thousands of candidates.
- Buffered data across transport/SDK.
- Executed most of the query before seeing cancellation.

To cut Server cost, put predicates and limits in SQL++:

```sql
-- SQL++ illustrating intent; entity mapping needs appropriate metadata.
SELECT c.customer_code, c.display_name
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
  AND c.status = "ACTIVE"
ORDER BY c.customer_code ASC
LIMIT 20;
```

`LIMIT 20` caps returned rows yet **does not guarantee scanning only 20 documents** if sorting/filtering many candidates is required. Check indexes and `EXPLAIN` on the executed statement.

### 8.1. Reference Index

```sql
CREATE INDEX ix_customers_tenant_status_code
ON `app`.`crm`.`customers` (
    `tenant_id`,
    `status`,
    `customer_code`
);
```

This index is an example only. Spring Data Couchbase may add type discriminators/metadata; real indexes must fit the generated SQL++, data size, and query plan. Server-side optimization beats relying on late cancellation to save work.

## 9. `doOnCancel` and `doFinally`: Different Observations

`doOnCancel` fires when the subscription at that operator point is cancelled:

```java
Mono<Customer> read = repository.findById(id)
    .doOnCancel(() -> logger.info("read was cancelled"));
```

`doFinally` observes **normal completion, error, or cancellation**:

```java
import reactor.core.publisher.SignalType;

Mono<Customer> tracked = repository.findById(id)
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            metrics.incrementCancelledReads();
        } else if (signal == SignalType.ON_ERROR) {
            metrics.incrementFailedReads();
        } else if (signal == SignalType.ON_COMPLETE) {
            metrics.incrementCompletedReads();
        }
    });
```

`logger` and `metrics` are illustrative application objects, not Couchbase built-ins.

### 9.1. Do Not Lump Errors and Cancellations Together

If a `Mono` errors and the subscriber receives `onError`, that is a failure, not normal completion. If downstream cancels, do not log an HTTP 500 just because `CANCEL` occurred. Maintain distinct metrics:

| Signal | Meaning from operator view | Useful metric |
| --- | --- | --- |
| `ON_COMPLETE` | Publisher completed normally | completed |
| `ON_ERROR` | Publisher emitted an error | failed, error_type |
| `CANCEL` | Downstream no longer needs the source | cancelled, cancel_reason if known |

At the application layer, **never treat cancelled subscriptions as the count of queries successfully stopped on the server**.

### 9.2. Operator Position Shapes Observed Signals

```java
Flux<Customer> output = source
    .doFinally(sig -> record("source", sig))
    .take(5)
    .doFinally(sig -> record("consumer", sig));
```

`source` and `record` are illustrative variables/helpers. When `output` finishes with five items while `source` still has more, the two hooks observe **different signal types**. Tag logs/metrics with the "pipeline boundary" so that difference is not mistaken for a monitoring bug.

### 9.3. Never Place Business Mutations Inside `doFinally`

`doFinally` suits cleanup, counters, and metrics. It is **not** a safe place to call:

```java
// Anti-pattern: critical audit write detached from pipeline outcome.
.doFinally(sig -> auditRepository.save(audit).subscribe())
```

That audit runs as an unlinked side subscription, never reports errors back to the workflow subscriber, can re-run on resubscription, and sits outside any transaction. If auditing is mandatory, compose it via `flatMap`/`then` or an idempotent transaction/outbox.

## 10. Timeouts: Downstream Gets an Error, Upstream May Be Cancelled

Example:

```java
import java.time.Duration;

Mono<Customer> timed = repository.findById(id)
    .timeout(Duration.ofSeconds(2));
```

If no signal arrives in time:

1. `timeout` can cancel the upstream subscription.
2. `timeout` emits a timeout error downstream.
3. The SDK may receive cancellation and clean up per its API.
4. If already dispatched, Couchbase Server **may still be processing**.

### 10.1. Observing Both Sides

```java
Mono<Customer> traced = repository.findById(id)
    .doFinally(sig ->
        metrics.record("before-timeout", sig)
    )
    .timeout(Duration.ofSeconds(2))
    .doFinally(sig ->
        metrics.record("after-timeout", sig)
    );
```

When timeout fires before a response arrives, the upstream hook can see `CANCEL` while the downstream hook sees `ON_ERROR`. That is **operator semantics**, not proof the server stopped the query.

### 10.2. `Flux.timeout(Duration)` Is Typically a Gap Timeout

```java
Flux<Customer> streaming = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .timeout(Duration.ofSeconds(3));
```

For `Flux`'s `timeout(Duration)` overload, the check applies to the wait until item one and gaps between subsequent items. A stream steadily emitting data before each 3-second mark **can run far longer than three seconds**.

When an HTTP request or job requires an overall deadline, enforce a total deadline alongside gap timeouts, and configure SDK/Query Service timeouts where supported by your version.

### 10.3. Per-Attempt Timeouts Differ from Pipeline Deadlines

```java
Mono<Customer> perAttempt = repository.findById(id)
    .timeout(Duration.ofSeconds(1))
    .retryWhen(readRetrySpec);

Mono<Customer> totalPipeline = repository.findById(id)
    .retryWhen(readRetrySpec)
    .timeout(Duration.ofSeconds(3));
```

`readRetrySpec` is an application-defined policy. Putting `timeout` inside retry limits each attempt; putting it after retry caps the whole `Mono` at that point. **Neither** replaces SDK and Server timeouts/cleanup.

## 11. KV GET: Tasks Can Still Finish After Caller Stops Waiting

Given:

```java
Mono<Customer> customer = repository.findById(documentId);
```

If the caller cancels after the SDK sends a KV get, the cluster may still reply or may already have finished before cancel arrived. For read-only operations, data corruption risk is lower than for mutations, yet network/CPU cost and metric mismatches still occur.

**Never conclude** "since no response reached the HTTP client, the SDK never ran the KV request." Likewise, if `Mono.cache()` or another job shares a publisher, one caller cancelling may not stop upstream as expected.

### 11.1. KV Lookups Generally Do Not Need Secondary Indexes

`findById` reads by document key; queries by `tenant_id`/`status` use SQL++/secondary indexes. Therefore cancelling a single KV get `Mono` has very different resource impact than cancelling a multi-thousand-row SQL++ `Flux`.

### 11.2. Read-Only Retries Still Need Budgets

Reads can retry certain transient failures per policy, yet if HTTP clients cancel while background tasks keep retrying endlessly, the cluster wastes capacity on requests nobody cares about anymore. Keep retries inside a bounded lifecycle with a clear owner, deadline, and admission control.

## 12. SQL++ Query Service: Cancellation and Buffering

A `Flux<Customer>` from a derived query can wrap a SQL++ statement:

```java
Flux<Customer> active = repository.findByTenantIdAndStatus(
    tenantId, "ACTIVE"
);
```

The Query Service may run index scans, fetches, filters, sorts, or aggregates; the SDK may decode/buffer several rows. A downstream `cancel` **can save remaining work**, though how much depends on:

- Which execution stage the query reached.
- Whether SQL++ can stream immediately or must sort/aggregate first.
- Transport/SDK cancellation propagation capabilities in your version.
- How many rows were buffered before downstream stopped.
- Whether the cancel signal reaches the server in time.

Never claim every `doOnCancel` produces a matching "query cancelled" event in the Query Service.

### 12.1. A Query Returning Few Rows Can Still Be Expensive

```sql
SELECT c.status, COUNT(1) AS total
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
GROUP BY c.status;
```

This SQL++ returns very few rows after aggregating a huge document set. A subscriber cancelling after two rows cannot undo the aggregation cost already paid. Optimize indexes, predicates, and workloads before treating cancellation as cluster protection.

### 12.2. Distinguishing Resource Types

| Resource | Better way to reduce cost |
| --- | --- |
| Returned rows | SQL++ `LIMIT`, pagination, projections. |
| Index scans | Selective predicates, proper indexes, `EXPLAIN`. |
| Sort/aggregate | Indexed ordering, query design, bounded datasets. |
| Concurrent queries | Admission/bulkhead and concurrency budgets. |
| Large buffers/responses | Row size, projections, bounded buffers. |
| Client stops receiving | Proper lifecycle cancel, server timeouts where supported. |

Cancellation is one piece of resource management, **not a substitute** for query optimization.

## 13. Backpressure Does Not Promise Each `request(1)` Pauses/Resumes the Server

Reactor lets subscribers request items via `request(n)`. However:

```java
StepVerifier.create(Flux.just("C001", "C002"), 0)
    .thenRequest(1)
    .expectNext("C001")
    .thenRequest(1)
    .expectNext("C002")
    .verifyComplete();
```

This test shows demand on a **pure Reactor publisher**; it does not prove the SDK fires one KV request per `request(1)`, or that Query Service scans one row only when Java asks for one item.

The Couchbase SDK may already have sent the statement and buffered/decoded rows. To measure actual savings, inspect SQL++/SDK/Server metrics on your specific version.

### 13.1. Backpressure and Cancel Differ from Rate Limits

`limitRate(n)` regulates demand within one pipeline; `take(n)` caps downstream items; `flatMap(..., concurrency)` caps active inner publishers. None creates a cluster-wide quota of "at most n Couchbase queries/sec."

To protect the cluster across many HTTP requests, apply per-request/batch limits, shared bulkheads, and rate/admission controls at the proper scopes—never use cancel as a rate limiter.

## 14. Mutations: Cancelling a Request Does Not Cancel a Commit

Keep this in mind for create/update/delete:

```text
T0: HTTP PUT arrives at server
T1: Service creates repository.save(customer) publisher
T2: Subscriber/WebFlux triggers operation
T3: SDK sends mutation to Couchbase
T4: Client disconnects / times out -> cancel
T5: Couchbase may already have committed mutation
T6: Client receives no success response
```

From the client's view, **the outcome is unknown**. Stopping response delivery tells you nothing about the final database state.

### 14.1. Two Histories Can Produce the Same Timeout

**History A — not written:** Command was cancelled before dispatch or rejected by the server before commit.

**History B — already written:** Server committed successfully, but the response arrived too late or was lost and the subscriber cancelled.

Both look identical as a "client timeout." Therefore never write:

```java
// Anti-pattern: unknown outcome treated as guaranteed not written.
repository.save(customer)
    .timeout(Duration.ofSeconds(2))
    .onErrorResume(error -> createAgainWithAnotherId());
```

`createAgainWithAnotherId()` is an illustrative helper, yet doing this breaks uniqueness rules by potentially creating **two documents** for one request.

### 14.2. Model Unconfirmed Mutation Outcomes Explicitly

A business job state model can distinguish:

| State | Meaning |
| --- | --- |
| `NOT_STARTED` | No evidence the command started. |
| `IN_PROGRESS` | Work running, outcome unknown. |
| `SUCCEEDED` | Verified mutation reached target state. |
| `FAILED_FINAL` | Definitive failure; do not auto-retry. |
| `UNKNOWN_OUTCOME` | Caller lost confirmation; must reconcile with backend. |

This is an **application design pattern**, not a built-in Spring Data Couchbase enum. For critical operations, persist request IDs/idempotency tokens and verified outcomes so retries/reconciliation stay safe.

## 15. Create-Only, Upsert, and Idempotency When Callers Disconnect

Suppose a POST API creates a customer from the authenticated tenant and customer code.

Deterministic ID:

```text
customer::<authenticated-tenant>::<customer-code>
```

Keep the same ID/idempotency key when a client resends the same request. When business rules require **create only if absent**, use an insert-only API for your version rather than assuming `save` always means "insert if new ID, reject if duplicate."

Reference template pattern:

```java
// Illustrative API shape; verify exact signature for your release.
Mono<Customer> created = template
    .insertById(Customer.class)
    .one(customer);
```

If a retry hits duplicate ID, distinguish:

- Document already created successfully by **the previous attempt of this same request** whose response was lost.
- Document already existing from **a different request**.
- ID collision with different payload or tenant.

Never turn every duplicate automatically into HTTP 200. Reconcile idempotency tokens, document contents/versions, or saved outcome records while enforcing tenant authorization.

### 15.1. Upsert with the Same ID Is Not Automatically Exactly-Once

`repository.save(customer)` may use insert, replace, or upsert depending on ID/version and release. Even if two writes to the same ID leave one final document, side effects such as events, CAS changes, audits, and TTL can differ. **Exactly-once** does not emerge solely from reusing a document key.

## 16. Updates and CAS After Cancellation

A flow:

```java
Mono<Customer> rename = repository.findById(id)
    .flatMap(customer -> {
        customer.setStatus("ARCHIVED");
        return repository.save(customer);
    });
```

If the caller cancels after `save` is dispatched, final state is unknown. With `@Version`/CAS on the right API, concurrent updates can be rejected; yet **CAS conflict** and **unknown outcome from timeout** are separate issues.

### 16.1. What Does a CAS Conflict Mean?

Two requests read the same CAS V1. Request A saves and advances CAS to V2; B saving with V1 hits a conflict when optimistic locking is enforced. This signals concurrent modification, resolvable via 409 or a business-approved re-read.

### 16.2. Timeout Does Not Prove Conflict

If A saves and times out, A may **have succeeded**. Retrying by re-reading and modifying again can **duplicate** effects if the operation increments points or triggers state-transition side effects. Verify idempotency by request ID before retrying.

### 16.3. Never Infinitely Retry an Object Holding a Stale CAS

Once a CAS conflict occurs, re-sending the exact same stale entity in `retryWhen` will keep conflicting. Only retry a **re-read → authorize tenant/status → recompute → save** pipeline when business rules permit and within limits. Never infer from cancellation that contention disappeared.

## 17. Deleting Documents: Why Is Cancel Especially Risky?

```java
Mono<Void> removed = repository.deleteById(documentId);
```

`Mono<Void>` emits no entity. If an HTTP DELETE cancels before completion arrives, it could be that:

- No remove was ever sent.
- Remove was sent with unknown outcome.
- Remove committed and its response was lost.
- Document expired via TTL beforehand.
- Another mutation touched that ID/CAS concurrently.

A policy might treat "deleting an already absent document as success" **only** when IDs cannot be reused in a way that accidentally deletes a newly created document. For deletes conditioned on tenant/status/retention, use CAS, conditional mutations, or transactions.

### 17.1. Read → Authorize → Delete Is Not Atomic Just Because of `flatMap`

```java
Mono<Void> deletion = repository.findById(id)
    .filter(c -> authenticatedTenant.equals(c.getTenantId()))
    .switchIfEmpty(Mono.error(
        new CustomerNotFoundException(id)
    ))
    .flatMap(repository::delete);
```

`CustomerNotFoundException` is an illustrative application-defined class. This snippet checks tenant ownership, yet **does not** prove repository delete enforces CAS in every release. Another request can modify or delete the document between read and delete. Verify the actual mutation path and use CAS/transactions when preconditions matter.

## 18. Transactions: Cancelling a Subscription Does Not Replace Abort Protocols

A workflow saving customer A and audit B:

```java
Mono<Void> workflow = repository.save(customerA)
    .then(auditRepository.save(auditB))
    .then();
```

`then` orders subscriptions after normal completion, without creating a transaction. If the client cancels after saving A, A **may already be committed** while B was never written.

When multi-document all-or-nothing is required, use **the Couchbase SDK/Spring Data Couchbase transaction API actually supported by your version**, ensuring operations share the transaction context. When the caller cancels:

- Never assume the transaction aborted cleanly.
- Never assume callbacks outside the transaction did not run.
- Track transaction results/state per API and proper recovery procedures.
- Keep non-idempotent side effects like emails or payments out of callbacks that might retry.

Generic `@Transactional` or `Mono.when` must never be assumed to guarantee atomicity across reactive/SDK APIs without verification.

## 19. Retrying After Timeout/Cancel: Distinguish the Cases

Reactor retry triggers when upstream emits `onError`, **not** simply because downstream cancelled. However, `timeout` can emit `onError(TimeoutException)` downstream, triggering any `retryWhen` placed after it.

```java
Mono<Customer> read = repository.findById(id)
    .timeout(Duration.ofSeconds(2))
    .retryWhen(readRetrySpec);
```

`readRetrySpec` is application-configured to filter transient errors and bound attempts. For **read-only** operations within deadlines, retrying can be acceptable. For **mutations**, never add timeout retries without solving unknown outcomes first.

### 19.1. `timeout` Inside vs. Outside Retry Differs

```java
Mono<Customer> timeoutPerAttempt = repository.findById(id)
    .timeout(Duration.ofSeconds(1))
    .retryWhen(readRetrySpec);

Mono<Customer> timeoutTotal = repository.findById(id)
    .retryWhen(readRetrySpec)
    .timeout(Duration.ofSeconds(3));
```

The first pattern can span longer across attempts and backoff; the second caps total `Mono` time at that point. Both are Reactor wait limits, not guarantees the SDK/Server halts operations.

### 19.2. Cancellation Should Not Spawn Ad-Hoc Re-Subscriptions

If an HTTP client disconnects, never fire a background `subscribe()` to "rescue" the pending operation without a proper job owner responsible for persisting results, auditing, and durable retries. Conversely, if business rules **require completion even after disconnect**, turn it into a **durable job** with an ID, idempotency, checkpoints, and a status-polling API; an HTTP subscription is the wrong owner.

## 20. `flatMap`, Concurrency, and Cancelling Inner Publishers

A batch:

```java
Flux<Customer> results = Flux.fromIterable(customerIds)
    .flatMap(repository::findById, 8);
```

`8` caps concurrent inner publishers inside this operator. If one inner errors and `flatMap` propagates the error downstream, sibling inners can receive cancellation. Yet KV requests already dispatched **may still run**. For batch mutations, some writes may already have committed.

### 20.1. Cancellation Does Not Roll Back a Batch

```java
Flux<Customer> saves = Flux.fromIterable(customersToSave)
    .flatMap(repository::save, 8);
```

If the HTTP client cancels mid-flight, some `save` calls may succeed while others never started or have unknown outcomes. Never report "zero documents were modified" simply because the response Flux did not complete.

### 20.2. Per-Item Outcomes When Partial Success Is Allowed

An application outcome type:

```java
public record SaveOutcome(
    String documentId,
    boolean confirmed,
    String errorCode
) {
}
```

```java
Flux<SaveOutcome> outcomes = Flux.fromIterable(customersToSave)
    .flatMap(customer ->
        repository.save(customer)
            .map(saved ->
                new SaveOutcome(saved.getId(), true, null)
            )
            .onErrorResume(error ->
                Mono.just(new SaveOutcome(
                    customer.getId(),
                    false,
                    classifyForClient(error)
                ))
            ),
        8
    );
```

`classifyForClient` is an illustrative helper returning only approved error codes without exposing exceptions or stack traces. **Important refinement for real systems:** `confirmed=false` may mean **`UNKNOWN_OUTCOME`**, not necessarily "definitely not written." If the caller cancels the entire batch, some items may emit no outcome at all; for durable tracking, persist checkpoints/job outcomes outside the HTTP pipeline.

### 20.3. `concatMap` Does Not Provide All-or-Nothing

`concatMap(repo::save)` serializes execution inside the pipeline, yet earlier writes still commit if a later step cancels or errors. Choose operators for business ordering; use transactions or durable jobs when stronger guarantees are required.

## 21. Cleanup in Reactor: Avoid Leaking Resources

Cancellation bypasses normal completion paths. Therefore, if a pipeline **owns** temporary resources, clean them up on normal completion, error, and cancellation alike.

### 21.1. `doFinally` for Permits/Counters

Illustrative non-blocking **fail-fast** bulkhead:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;
import reactor.core.publisher.Mono;

public final class ReactiveBulkhead {

    private final Semaphore permits;

    public ReactiveBulkhead(int maxInFlight) {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException(
                "maxInFlight must be positive"
            );
        }
        this.permits = new Semaphore(maxInFlight);
    }

    public <T> Mono<T> protect(Supplier<Mono<T>> action) {
        return Mono.defer(() -> {
            if (!permits.tryAcquire()) {
                return Mono.error(new RejectedExecutionException(
                    "No Couchbase slot available"
                ));
            }

            return Mono.defer(action)
                .doFinally(signal -> permits.release());
        });
    }
}
```

Benefits:

- `tryAcquire()` never blocks the event loop.
- `Mono.defer` acquires a permit only upon subscription.
- `doFinally` releases the permit on completion, error, **or cancel**.
- The bulkhead must be a **shared** instance across requests sharing that budget.

**Measurement caveat:** releasing a permit on subscription cancel **does not prove the SDK/Server stopped immediately**. Thus held permits reflect app-perceived active publishers, not an exact count of server-side Couchbase tasks still running after cancellations.

### 21.2. Never Release a Permit Twice

An anti-pattern is combining `doOnCancel(release)` and `doFinally(release)` on the same permit:

```java
// Wrong: CANCEL can invoke both hooks and release twice.
publisher
    .doOnCancel(() -> permits.release())
    .doFinally(signal -> permits.release());
```

`publisher` and `permits` are illustrative variables. Double-releasing corrupts semaphore accounting and allows in-flight load above the cap. Pick **one** clear lifecycle cleanup hook or a verified resource manager.

### 21.3. Shared Resources Must Not Close per Request

The Couchbase `Cluster`/SDK connection and Spring Data repositories are **shared** resources managed by the application lifecycle. Never put `cluster.disconnect()`/close inside a per-request `doFinally`. Release only resources **owned by that subscription**.

## 22. `usingWhen` for Resources Needing Asynchronous Cleanup

For temporary resources with async `acquire` and `release`, Reactor offers `usingWhen`. Descriptive pattern:

```java
import reactor.core.publisher.Mono;

Mono<Customer> result = Mono.usingWhen(
    leaseService.acquire(),
    lease -> repository.findById(id),
    lease -> leaseService.release(lease),
    (lease, error) -> leaseService.release(lease),
    lease -> leaseService.release(lease)
);
```

`leaseService`/`lease` are **illustrative application-provided resources/leases**, not built-in Couchbase APIs. The callbacks handle cleanup on completion, error, or cancellation; check async semantics and cleanup errors in your Reactor version.

Use `usingWhen` when a subscription truly owns a temporary resource whose cleanup participates in the reactive lifecycle. Never use it to "roll back" a committed mutation, or assume remote cleanup always finishes if the JVM process is killed mid-flight.

### 22.1. Separate Local Cleanup from Business Rollback

- **Local cleanup:** releasing semaphore permits, closing temporary files/streams, releasing leases.
- **Data protection:** CAS, transactions, idempotency, audits/outbox, reconciling unknown outcomes.
- **Stopping server queries:** specific to SDK/Query Service/version capabilities, never inferred from local cleanup.

A pipeline with spotless cleanup can still leave behind a document written just before the caller cancelled.

## 23. Blocking I/O and Non-Instant Cancellation

When wrapping a blocking API in Reactor:

```java
Mono<Customer> legacy = Mono.fromCallable(
        () -> blockingClient.findById(id)
    )
    .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic());
```

`blockingClient` is an illustrative legacy library; with true reactive SDK calls you do not wrap every command in `boundedElastic`.

If downstream cancels, subscription cancellation **does not guarantee** an already-started blocking call is interrupted or stops safely; that depends on the blocking API and thread/scheduler. Blocking calls therefore need dedicated timeouts, concurrency caps, and resource management—not just `Mono.timeout`.

### 23.1. Never Block the Event Loop Waiting for Cancellation

`Thread.sleep`, `Semaphore.acquire()`, and `block()` on event-loop threads stall unrelated requests. Use non-blocking admission/cleanup, or isolate blocking APIs onto a bounded scheduler with load limits.

## 24. WebFlux: Who Owns the Subscription?

A WebFlux controller returns the publisher:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerService service;

    public CustomerController(CustomerService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<Customer>> get(
            @PathVariable String id) {

        return service.findForAuthenticatedTenant(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

`CustomerService.findForAuthenticatedTenant` is an application-implemented service extracting the tenant from a trusted security context and verifying permissions. Controllers must **not** call `subscribe()` themselves:

```java
// Anti-pattern: two owners, losing cancellation control.
Mono<Customer> pending = repository.findById(id);
pending.subscribe();
return pending;
```

The first subscription sits outside the HTTP lifecycle and can keep running after client disconnect; the second is managed by WebFlux. For mutations, writes can execute twice.

### 24.1. HTTP Disconnect Is Not a "Server-Side Rollback" Contract

Whether WebFlux detects disconnects and propagates cancel depends on response encoding/buffering, proxies, and disconnect timing. Never build financial or inventory policies assuming closing a browser tab rolls back transactions.

### 24.2. Jobs That Must Survive Disconnect Need Another Owner

If the requirement is "orders must still process even if the browser closes," accept the request, create a **job ID**, persist durable state, execute via a worker with retries/idempotency, and let clients poll status. Never just call `subscribe()` inside a controller as "fire-and-forget."

### 24.3. Streaming HTTP and Partially Sent Responses

With `Flux<Customer>` streaming JSON/SSE, some items may already have flushed before the client cancels. You cannot retroactively turn an already-open response after partial headers/body into an HTTP 500 cleanly across all clients. Define partial-delivery protocols, response metadata, and observability.

## 25. Tenant Authorization When Queries Stop Early

Cancellation **never** compensates for a missing tenant predicate.

Wrong:

```java
// Anti-pattern: can read cross-tenant data and filter in Java.
Flux<Customer> preview = repository.findAll()
    .filter(c -> tenantId.equals(c.getTenantId()))
    .take(10);
```

Architecturally sound: filter at the source using the authenticated tenant, backed by server-side indexes and limits:

```sql
SELECT c.customer_code, c.display_name
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $authenticatedTenant
  AND c.status = "ACTIVE"
ORDER BY c.customer_code
LIMIT 10;
```

The application must ensure `authenticatedTenant` comes from a server-controlled identity, never trusting client query parameters. For KV fan-outs on client-supplied document IDs, verify authorization on every document before returning data.

## 26. TTL and Scan Consistency Change Results Across Cancellations/Retries

### 26.1. TTL Can Expire Between Attempts

A first `findById` may locate a customer; a retry/re-subscription seconds later may return empty because the document expired via TTL. Never assume cancellation deleted the document: expiration is a separate storage policy.

If the app caches `Mono<Customer>`, cached entries can outlive Couchbase TTL; set cache TTLs and tenant scoping appropriately.

### 26.2. SQL++ Queries May Not Yet See Fresh Mutations

```java
Flux<Customer> visible = repository.save(customer)
    .flatMapMany(saved ->
        repository.findByTenantIdAndStatus(
            saved.getTenantId(),
            "ACTIVE"
        )
    );
```

`flatMapMany` sequences the query after save succeeds, yet the index may lag under default scan consistency. Never turn `Flux.empty()` into "cancel and retry forever" just because data has not appeared yet.

When read-your-own-write via SQL++ is required, evaluate scan consistency equivalent to `REQUEST_PLUS` or mutation-state options if supported by your release, accounting for latency and deadlines. Or read by ID via KV when appropriate.

### 26.3. Some Cancellations Occur Because Queries Time Out Before Row One

If the Query Service must sort/aggregate before emitting row one, the subscriber may wait until timeout and cancel. That proves neither an empty dataset nor that the server stopped the query; inspect `EXPLAIN`, indexes, timings, and server metrics.

## 27. Observability: Do Not Equate "Cancelled" with "Aborted"

Gather evidence across layers:

| Layer | Metrics/events | Question |
| --- | --- | --- |
| HTTP | Client disconnect, status, response bytes | How much data did the client receive? |
| Reactor | Subscription started, `doFinally` signal, retries | Where in the pipeline did cancellation occur? |
| Bulkhead | Permit acquire/release, in-flight, rejects | Did the app free slots properly? |
| SDK | Operation type, latency, error/timeout, trace/context ID | Was the request sent and what outcome did SDK see? |
| Query Service | Query request ID, latency, rows, status/metrics if supported | How far did the query progress? |
| Index Service | Index scan/fetch/plan | Was query cost high before disconnect? |
| KV Service | Mutation outcomes, CAS conflicts, timeouts | Did the write commit or stay unconfirmed? |
| Business job | Idempotency key, state, reconciliation | Can final state be verified? |

Exact metric names and queryable fields depend on SDK, Spring Boot/Micrometer, and Couchbase Server versions. Never assume every release exposes a `server_cancelled` metric mapping 1:1 to `doOnCancel`.

### 27.1. Correlation and Privacy

Log non-secret correlation IDs/idempotency keys, operation types, controlled keyspaces, and start/end timestamps. Never log full customer JSON, tokens, phone numbers/emails, or sensitive SQL++ parameters.

### 27.2. Three Separate Metrics to Track

- **Subscriber cancellations:** subscriptions cancelled.
- **Operation timeouts/errors:** per SDK/Server, including unknown outcomes.
- **Confirmed business mutations:** mutations verified successful.

These three counts do not have to match. A request can be cancelled while its mutation succeeds, or a query can finish after the client stopped reading.

## 28. Testing Cancellation with `StepVerifier`

### 28.1. Verifying `cancel` Reaches the Source

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class CancellationSignalsTest {

    @Test
    void cancellationReachesSource() {
        AtomicBoolean cancelled = new AtomicBoolean();

        Mono<String> source = Mono.<String>never()
            .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(source)
            .thenCancel()
            .verify();

        assertThat(cancelled.get()).isTrue();
    }
}
```

This test is **Reactor-only**, with no Couchbase involved. It verifies that a non-terminating source's cancel hook fires.

### 28.2. `take` Completes Downstream While Cancelling Upstream

An example where the source has more items than downstream wants:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

@Test
void takeCompletesDownstreamAndCancelsUpstream() {
    AtomicReference<SignalType> sourceSignal =
        new AtomicReference<>();
    AtomicReference<SignalType> consumerSignal =
        new AtomicReference<>();

    Flux<Integer> result = Flux.range(1, 100)
        .hide()
        .doFinally(sourceSignal::set)
        .take(3)
        .doFinally(consumerSignal::set);

    StepVerifier.create(result)
        .expectNext(1, 2, 3)
        .verifyComplete();

    assertThat(sourceSignal.get())
        .isEqualTo(SignalType.CANCEL);
    assertThat(consumerSignal.get())
        .isEqualTo(SignalType.ON_COMPLETE);
}
```

Place this test method **inside a suitable JUnit test class** with its imports. `hide()` suppresses operator fusion in the test so the observed signals stay clear. Do not assert the two signals always differ if the source has only two items and completes before `take`.

### 28.3. Timeout Emits Error Downstream and Can Cancel Upstream

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void timeoutCancelsNeverEndingSource() {
    AtomicBoolean cancelled = new AtomicBoolean();

    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .doOnCancel(() -> cancelled.set(true))
                .timeout(Duration.ofSeconds(2))
        )
        .thenAwait(Duration.ofSeconds(3))
        .expectError(TimeoutException.class)
        .verify();

    assertThat(cancelled.get()).isTrue();
}
```

`withVirtualTime` avoids waiting two wall-clock seconds by constructing the publisher inside the supplier once the virtual scheduler is active. This proves Reactor cancelled the simulated source, **not** that Couchbase Query Service stopped a request.

## 29. Testing Permit Cleanup After Cancellation

With `ReactiveBulkhead` from section 21, hold a permit using `Mono.never()`, then cancel to verify the permit is freed:

```java
import java.util.concurrent.RejectedExecutionException;
import org.junit.jupiter.api.Test;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void cancelledSubscriptionReleasesBulkheadSlot() {
    ReactiveBulkhead bulkhead = new ReactiveBulkhead(1);

    Disposable first = bulkhead
        .protect(() -> Mono.<String>never())
        .subscribe(value -> { }, error -> { });

    try {
        StepVerifier.create(
                bulkhead.protect(() -> Mono.just("second"))
            )
            .expectError(RejectedExecutionException.class)
            .verify();
    } finally {
        first.dispose();
    }

    StepVerifier.create(
            bulkhead.protect(() -> Mono.just("accepted"))
        )
        .expectNext("accepted")
        .verifyComplete();
}
```

This confirms **the JVM permit is freed after cancellation**. It does not verify that a server-side Couchbase operation stopped, so never cite it to claim server work is strictly capped after every timeout/cancel.

## 30. Couchbase Integration Tests: Verify Outcomes, Never Simulate Rollback

The `StepVerifier` unit tests above do not confirm real Couchbase behavior. Run integration tests on a **dedicated bucket/scope/collection** with credentials, mappings, indexes, TTL, seeded fixtures, and safe fault injection.

### 30.1. A Document Read Test

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveCustomerRepositoryIT {

    @Autowired
    ReactiveCustomerRepository repository;

    @Test
    void readSeededCustomer() {
        StepVerifier.create(
                repository.findById("customer::tenant-a::C001")
            )
            .assertNext(c ->
                assertThat(c.getTenantId()).isEqualTo("tenant-a")
            )
            .verifyComplete();
    }
}
```

This is an **integration skeleton** requiring fixture `C001` and test configuration; it only checks reading existing data. To verify that cancellation can leave ambiguous outcomes, write dedicated fault-injection tests and **never assume** cancelling a publisher rolls back a mutation and assert the document does not exist.

### 30.2. CAS Contention Test

1. Seed a document with known version/CAS.
2. Read two **independent** entity instances at the same version.
3. Save instance A and wait for completion.
4. Save instance B with the stale CAS, verifying your release's conflict behavior.
5. Re-read from KV to check final state.

This test does not directly test cancellation, yet provides a vital safeguard when clients retry after unknown outcomes.

### 30.3. Cancelling a Large-Data Query Test

Using a bounded query and representative test data, observe:

- How many rows did the client receive before cancel?
- What signals did Reactor hooks report before/after `take`?
- Did SDK metrics record completion, cancellation, or timeout?
- Did the server keep processing the query, and for how long?
- How did index scans/rows/latency compare to query-side `LIMIT`?
- Did any resource leaks or backlogs appear when many clients cancelled concurrently?

Never slow down or kill production queries just to test cancellation. Run controlled, load-bounded tests in a test environment.

### 30.4. Testing Mutations After Disconnect

The goal is not forcing every mutation to abort. The goal is verifying **final-state checks and idempotency** after a lost response:

1. Send an operation with a deterministic ID/idempotency key.
2. In the test environment, simulate a lost response or client disconnect.
3. Inspect actual state via KV/operation records.
4. Resend the same request ID and verify no duplicate side effects occur.
5. Test both the case where the first attempt failed to commit and where it committed.

Depending on implementation, disconnects are hard to time identically on every run; use controlled fault injection instead of random `Thread.sleep`.

## 31. Checklist by Operation Type

| Operation | What to remember on cancel | Safe design |
| --- | --- | --- |
| KV `findById` | Response may be dropped; server may already have read | Deadlines, tenant auth, metrics. |
| SQL++ SELECT | Scans/sorts may already have done heavy work | `LIMIT`, indexes, SDK/Server timeouts where supported. |
| SQL++ aggregate | Even returning few rows may scan many | Optimize queries, bound workloads. |
| Insert-only | Commit may happen before caller times out | Stable IDs/idempotency tokens, duplicate reconciliation. |
| `save`/upsert | May already have written; version/CAS may change | Check state, CAS, and side effects. |
| Point increment | Retrying after cancel can double-add | Atomic/conditional ops + idempotency. |
| Delete by ID | May already be deleted; IDs could be reused | ID rules, CAS, status, and authorization. |
| `flatMap` batch | Partial success/unknown outcomes | Per-item outcomes, checkpoints/job IDs. |
| Multi-document txn | Caller cancel does not prove rollback | Release-accurate txn protocol and recovery. |
| HTTP streaming | Partial body already sent | Partial-delivery protocol/observability. |
| Background job | Owner must manage cancellation/shutdown | Durable state, checkpoints, and resume. |

## 32. Common Misconceptions

| Misconception | Why it is wrong | How to handle |
| --- | --- | --- |
| "`cancel()` always stops the server query instantly." | SDK/Server may already be far along; varies by API/version. | Measure SDK/Query metrics; use query-side limits/timeouts. |
| "`take(10)` = `LIMIT 10`." | Reactor only caps downstream items. | SQL++ limit/order + indexes. |
| "`doFinally(CANCEL)` = rollback." | Signal reflects only the subscription. | Verify final state/idempotency. |
| "Client disconnected, so `save` did not commit." | Response could have been lost after commit. | Request IDs, reconciliation, KV reads. |
| "CANCEL is an `onError`." | Cancel flows from downstream to upstream. | Dedicated metrics/handlers. |
| "`Mono.empty()` means the query was cancelled." | Empty is normal completion with no item. | Separate not-found from cancel. |
| "Hook after `take` must see CANCEL." | Downstream normally completes; upstream cancels. | Instrument both sides and label boundaries. |
| "Cancelling one subscriber stops a shared publisher." | Hot/cached sources have independent lifecycles. | Check multicast/cache semantics. |
| "`doFinally` should close the Couchbase Cluster." | Cluster is a shared resource. | Clean up only per-subscription resources. |
| "Releasing permit means server load is gone." | Server command may still be running. | Measure in-flight on both app and Server. |
| "Retry after timeout with a new ID to be safe." | Can create duplicate documents. | Deterministic IDs + idempotency. |
| "`concatMap` guarantees batch rollback." | It only serializes inners inside the pipeline. | Transactions/partial-outcome policies. |
| "Cancel equals transaction abort." | Transactions have their own protocol. | Transaction APIs and recovery. |
| "Index lag is Reactor dropping items." | Query consistency differs from KV. | Check indexes/`REQUEST_PLUS` when needed. |
| "Dropping items under overload is always safe." | Mutations/audits can be lost. | Bounded queues/admission; never drop required data. |
| "Every cancel is a client error." | Timeouts/short-circuits/operators also cancel. | Record reason and location where available. |

## 33. Practice Exercises

### Exercise A — `take` and Two Signals

A query `Flux` emits 100 customers. The app applies `take(5)`, and the subscriber gets 5 customers and completes. What might a hook **before** `take` receive?

**Answer:** If upstream still has data, the upstream hook can receive `SignalType.CANCEL` as `take` stops the source, while the downstream hook receives `ON_COMPLETE`. Do not infer from this that the Query Service halted scanning instantly.

### Exercise B — Cancelling Before Response

A client times out 2 seconds after `repository.save(customer)` is subscribed. Can you conclude the customer was not written?

**Answer:** No. The server may have committed while the response was lost or delayed. Use stable IDs/idempotency keys and a way to verify final state.

### Exercise C — Actually Stopping Slow Queries

An endpoint uses `findByTenantIdAndStatus(...).take(20)`; SQL++ is still slow. What steps should you take?

**Answer:** Inspect executed SQL++, `WHERE`/`ORDER BY`/`LIMIT`, indexes/`EXPLAIN`, scan/sort costs, and server timeouts—not just swapping Reactor operators.

### Exercise D — Cancellation and Errors

Why should you avoid converting every `onError` into `Mono.empty()` just because an HTTP client might have disconnected?

**Answer:** Errors differ from cancellation and empty results. Swallowing errors reports outages/timeouts as not-found, blinds observability, and skews business decisions.

### Exercise E — Releasing Permits

A bulkhead uses both `doOnCancel(permits.release)` and `doFinally(...release)`. What is the bug?

**Answer:** Cancellation can trigger both hooks and release the permit twice, breaking the cap. Pick a single lifecycle cleanup hook.

### Exercise F — Aggregate Queries

A `COUNT(1)` query returns one row. Does cancelling right after receiving that row prove the server scanned only one document?

**Answer:** No. Aggregates may process a large dataset before emitting a single result.

### Exercise G — Batch Writes

A batch of 100 `save` calls uses `flatMap(..., 8)`. The client cancels after a few items emit. Can you report "0 documents updated"?

**Answer:** No. Some mutations committed, others never started or have unknown outcomes. Persist per-ID outcomes or run a checkpointed durable job.

### Exercise H — CAS

After a write timeout, you retry with the stale entity carrying CAS V1. What can happen?

**Answer:** If the first attempt succeeded and CAS changed, the retry can conflict. If the first attempt never wrote, the retry can succeed. Separate unknown outcomes from CAS conflicts and never retry endlessly.

### Exercise I — Transactions

A multi-document transaction is running when the subscriber cancels. Can you conclude the transaction fully rolled back?

**Answer:** No. Rely on the transaction API/protocol and verified state. Cancellation is not proof of abort/rollback.

### Exercise J — Shared Publishers

Two HTTP subscribers share a `Mono.cache()` for a query. Subscriber A cancels. Is the upstream Couchbase query guaranteed to stop?

**Answer:** No. Shared/cached publishers have independent lifecycles and can continue for B or cache semantics. Verify specific behavior, freshness, and tenant isolation.

### Exercise K — Deadlines

`Mono.timeout(2s)` signals an error and `doOnCancel` becomes true. Which statement is more accurate: "upstream received cancel" or "the server rolled back"?

**Answer:** You can only state that the upstream hook received cancellation. Server rollback cannot be inferred.

### Exercise L — SQL++ After Save

`save` completes, yet a `status` query does not return the document. Could cancellation be the cause?

**Answer:** Insufficient evidence. Check whether the query was actually subscribed, mapping, collection, type discriminator, and scan consistency/secondary-index lag. If no cancellation occurred, do not blame cancellation.

### Pre-Production Checklist

| Question | Required evidence |
| --- | --- |
| Are empty/error/cancel/complete distinguished? | Signal unit tests and error mappings. |
| Who owns the subscription? | Clear WebFlux/job lifecycle; no fire-and-forget. |
| Is `doFinally` placed before or after short-circuiting? | Tests on both sides of `take`/`timeout`. |
| Does cleanup run on complete/error/cancel? | Permit/resource tests without double releases. |
| Do resources belong to the subscription? | Never close shared SDK `Cluster` per request. |
| Are shared/hot/cached publishers used? | Verify cancellation and freshness semantics. |
| Does the query have server-side `WHERE`/`ORDER BY`/`LIMIT`? | Executed statement and `EXPLAIN`. |
| Do indexes fit the generated query? | Execution plan, scans/fetches/sorts/latency. |
| What timeout/cancel capabilities do SDK/Query have? | Release-specific docs and real metrics. |
| Can cancel arrive after a mutation is sent? | Clear unknown-outcome policy. |
| Does creation use stable IDs/idempotency keys? | Duplicate/replay response tests. |
| Do updates/deletes check CAS/business conditions? | Conflict and authorization tests. |
| Can timeout retries repeat mutations? | Per-operation policies and idempotency. |
| Can batch cancellation leave partial success? | Per-document outcomes and checkpoints. |
| Are transactions managed by a real transaction API? | Transaction result/recovery, not Reactor. |
| Are HTTP disconnects measured separately? | Response bytes, traces, and operator metrics. |
| Could other tenants' data be read/returned? | Auth context and cross-tenant fixtures. |
| Do TTL/scan consistency affect results? | Expiration and read-after-write tests. |
| Are Reactor and Couchbase tested separately? | `StepVerifier` + integration/fault tests. |
| Are versions and deadline configs documented? | Spring Data/SDK/Server/Query options. |

## 34. Summary

**Cancellation in Reactive Streams** is a downstream notification that a subscription no longer needs data. It can help upstream stop emitting results and free resources, yet **whether in-flight work stops** depends on the Reactor → Spring Data Couchbase → SDK → KV/Query Service path, versions, and whether the request was already dispatched. `take`/`next` can complete downstream while cancelling upstream; `timeout` can error downstream while cancelling upstream.

For large reads, **cut cost directly in SQL++** with predicates, `ORDER BY`, `LIMIT`, projections, and indexes, using cancellation as a secondary optimization. For writes, **never treat cancel/timeout as rollback**: use deterministic IDs/idempotency keys, version-appropriate CAS/transactions, outcome verification, and reconciliation procedures when responses are lost. Reliable design separates **subscription cancelled**, **app-side resources cleaned up**, and **whether Couchbase data actually changed**.

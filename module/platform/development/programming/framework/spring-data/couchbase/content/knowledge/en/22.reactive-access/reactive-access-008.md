# Error Recovery, Retries, and Timeouts in Reactive Chains

In **SPRING_DATA_COUCHBASE**, operations on `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate` return publishers such as `Mono<Customer>` or `Flux<Customer>`. Outcomes can be an entity, multiple entities, empty completion, or **an error signal**. When Couchbase is temporarily slow, an index lags behind a mutation, a network link glitches, or a document is updated concurrently, the system must decide **whether recovery is possible**, **whether to retry**, **how many times**, **how long to wait**, and **how to avoid duplicate writes**.

This lesson belongs to the **Reactive Access** chapter and focuses on three groups of techniques: **handling `onError`**, **conditional retries with backoff and budgets**, and **multi-layer timeouts/deadlines**. Examples use document mapping, repositories, SQL++, and refer to `ReactiveCouchbaseTemplate`/the Couchbase Java SDK where appropriate. We also examine buckets/scopes/collections, indexes, scan consistency, TTL, CAS, transactions, and concurrency limits to avoid turning a brief hiccup into a cluster-wide overload.

> **Principle:** Not every error should be retried; a timeout after a mutation **does not prove the mutation failed to commit**; and `onErrorResume(... -> Mono.empty())` can turn a database failure into a false "no data" answer. Classify errors, bound total duration, and verify final data state before deciding how to recover.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish `Mono.empty()`, `Flux.empty()`, `onError`, `onComplete`, `cancel`, and errors mapped into business outcomes.
2. Use `doOnError`, `onErrorMap`, `onErrorResume`, `onErrorReturn`, and `switchIfEmpty` for their intended purposes.
3. Build `retryWhen` policies with **bounded extra attempts**, **backoff**, **jitter**, and **error-type filtering**.
4. Understand that retries typically **re-subscribe upstream**, which can re-invoke repository/SDK calls and repeat side effects.
5. Distinguish **`Mono` timeouts**, inter-signal timeouts on **`Flux`**, HTTP/job deadlines, and SDK/Query Service timeouts.
6. Avoid inferring from timeouts/cancellations that `save`, `delete`, or transactions definitely rolled back.
7. Combine idempotency keys, deterministic IDs, CAS/`@Version`, and job state to handle unknown mutation outcomes.
8. Never retry validation, authorization, bad SQL++, missing-index, or logic errors merely because they are exceptions.
9. Distinguish secondary-index lag from query failures needing retries, and evaluate scan consistency appropriately.
10. Test retry/timeout/error signals with `StepVerifier` and virtual time, plus verify real behavior on a dedicated Couchbase test collection.

## 2. Three Outcomes of a Reactive Operation

A typical publisher terminates in one of these ways:

| Outcome | Signal | Couchbase example |
| --- | --- | --- |
| Has result | `onNext(customer)` then `onComplete` | `findById` reads a document. |
| Successful but empty | `onComplete` without `onNext` | `findById` finds no document for that ID. |
| Error | `onError(exception)` | Timeout, permission error, SQL++ error, or CAS conflict. |
| Cancelled | `cancel` from downstream, not a terminal event emitted to downstream | Client disconnects or `take` cancels upstream. |

Specifically, **having no result does not automatically mean an error**.

```java
Mono<Customer> found = repository.findById(documentId);

Mono<Customer> required = found.switchIfEmpty(
    Mono.error(new CustomerNotFoundException(documentId))
);
```

`CustomerNotFoundException` here is a **project-defined** domain exception, not a built-in Spring Data Couchbase class. `switchIfEmpty` triggers when the source completes empty; it does not run if the source emits `onError`.

### 2.1. JSON Null Is Not `Mono.empty()`

A document still exists if its `city` field is JSON `null` or missing. When a query returns an entity, `Mono<Customer>` can still emit that entity. Reactive Streams forbids `onNext(null)`, yet **a Java property on an entity** can be `null` after mapping.

In SQL++, `NULL` and `MISSING` are two distinct states; for some queries, a missing field can cause a predicate not to match. Never use a reactive fallback to "patch" a faulty SQL++ condition.

### 2.2. `onError` Is a Terminal Signal, Not an Item

Pure Reactor example:

```java
Mono<String> failure = Mono.error(
    new IllegalStateException("query failed")
);
```

Upon subscription, the publisher emits an error and terminates; it does not emit a `"query failed"` string as data. Downstream operators can **transform or recover from** the error, otherwise it reaches the subscriber/WebFlux.

## 3. Couchbase Context Used Throughout

Suppose the CRM stores customers in bucket `app`, scope `crm`, collection `customers`. Example document:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "display_name": "Lan Anh",
  "status": "ACTIVE",
  "loyalty_points": 100
}
```

Document ID is `customer::tenant-a::C001`, stored in key-value metadata rather than necessarily as JSON `id`.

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

    // Business constructors and other getters/setters omitted.
}
```

Repository:

```java
package example.crm;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface CustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

**Assumption:** the app already has reactive Spring Data Couchbase, Project Reactor, SDK connectivity, permissions, mappings, and the right namespaces configured. Specific exception classes, query option APIs, and underlying retry behavior must be verified against your **Spring Data Couchbase/Commons, Couchbase Java SDK, and Couchbase Server releases**. This lesson does not assume identical exception names or transaction capabilities across all versions.

## 4. Classify Errors Before Choosing Operators

Never adopt a blanket policy like "retry every exception three times."

| Incident category | Example | Policy to consider |
| --- | --- | --- |
| **Not found** | `findById` completes empty | Not-found/404 per business rules; do not retry by default. |
| **Validation** | Invalid `customerCode`, oversized page | Return 400 and fix input; retrying is pointless. |
| **Authorization** | Reading another tenant's data | 403/404 per policy; never retry. |
| **Bad query** | SQL++ syntax or bad bind parameter | Fix code/config; never retry the same statement. |
| **Missing/wrong index** | Query Service lacks an access path | Fix index/statement; continuous retries add load. |
| **Transient disconnect/congestion** | Recoverable transport error | Bounded retry only if operation is safe. |
| **Read timeout** | KV get/query misses deadline | Check deadline, operation type, load; conditional retry. |
| **Write timeout** | SDK receives no outcome before deadline | **Final state may be unknown**; verify before retrying. |
| **CAS conflict** | Entity modified after read | Handle business conflict; re-read if permitted. |
| **Expired TTL** | Subsequent read misses document | Check expiration and rules; do not treat as transient error by default. |
| **Index lag** | KV read sees doc, SQL++ misses it | Use scan consistency or KV path; do not retry empty blindly. |
| **Transaction error** | Abort/conflict/timeout in multi-doc txn | Use version-supported transaction API retry, not ad-hoc retries. |

This list is an **analysis framework**, not a 1:1 mapping to invariant Java exceptions. An error from the Couchbase SDK can be translated by Spring Data into another exception; inspect the real **type, cause, context, and operation**.

### 4.1. Never Retry "Any `RuntimeException`"

If a classifier reads:

```java
// Anti-pattern: programming/permission bugs also get retried.
.filter(error -> error instanceof RuntimeException)
```

then mapping, syntax, validation, and business-rule errors get re-executed pointlessly. Only allow retries when **there is evidence** that error class is transient **and** the operation is safe to repeat.

### 4.2. Empty State Should Not Be Converted into an Error for Endless Retries

```java
Mono<Customer> required = repository.findById(id)
    .switchIfEmpty(Mono.error(
        new CustomerNotFoundException(id)
    ));
```

Turning empty into a domain error suits APIs requiring the document to exist. Yet if `retryWhen` sits downstream with an overly broad filter, the app can keep re-reading a nonexistent ID. Classifiers must exclude **not-found** from retries.

## 5. `doOnError`: Observe Errors, Do Not Recover

`doOnError` is an operator for logging, metrics, and tracing on error:

```java
Mono<Customer> observed = repository.findById(id)
    .doOnError(error ->
        logger.warn("Couchbase read failed; operation=findById", error)
    );
```

`logger` is an application-provided logger. After `doOnError`, the error **still propagates downstream** unless another operator handles it.

| Goal | Appropriate operator |
| --- | --- |
| Record metrics on error | `doOnError` |
| Translate one exception into a domain exception | `onErrorMap` |
| Switch to a fallback publisher on error | `onErrorResume` |
| Supply a default value on error | `onErrorReturn`, if genuinely acceptable |
| Supply a fallback when no item emitted | `switchIfEmpty` |
| Re-subscribe on transient errors | `retryWhen` |
| Bound signal wait time | `timeout` |

Do not place critical business side effects inside `doOnError` assuming "exactly once" execution. Retries or multiple subscriptions can invoke hooks multiple times; high-integrity logging/auditing needs dedicated design.

### 5.1. Avoid Logging Sensitive Data

Useful log fields include operation type, collection/use case, correlation ID, elapsed time, and error category. Do not log full customer JSON, passwords/tokens, emails, sensitive SQL++ bind values, or cross-tenant data by default.

## 6. `onErrorMap`: Translating Errors into Application Contracts

A service layer may want to shield API callers from raw SDK exceptions:

```java
Mono<Customer> loaded = repository.findById(id)
    .onErrorMap(
        error -> isExpectedInfrastructureError(error),
        error -> new CustomerReadUnavailableException(
            "Customer storage temporarily unavailable", error
        )
    );
```

`isExpectedInfrastructureError` is an **application-implemented** classifier; `CustomerReadUnavailableException` is likewise an illustrative domain exception. Neither is a built-in Spring Data API.

`onErrorMap` **neither retries nor substitutes a value**. It only transforms the error signal, usually preserving the underlying cause for diagnostics.

### 6.1. Watch the Ordering of Error Mapping

If you wrap every exception into `CustomerReadUnavailableException` **before** retry classification, you can hide vital root-cause information. Order `onErrorMap` and `retryWhen` deliberately:

```java
Mono<Customer> result = repository.findById(id)
    .retryWhen(readRetrySpec)
    .onErrorMap(
        this::shouldMapReadError,
        error -> new CustomerReadUnavailableException(
            "Read failed after retry policy", error
        )
    );
```

`readRetrySpec` and the helper methods must be defined by the application. When retries exhaust, Reactor may emit a **retry-exhausted wrapper** containing the cause depending on the `Retry` implementation. When mapping or tracing, inspect the cause chain rather than matching only a single class.

## 7. `onErrorResume`: Switching to a Fallback Path

`onErrorResume` activates only when upstream **emits an error** and lets you switch to another publisher:

```java
Mono<Customer> customer = repository.findById(id)
    .onErrorResume(error -> {
        if (isTransientReadFailure(error)) {
            return cacheService.getCustomer(id);
        }
        return Mono.error(error);
    });
```

`cacheService.getCustomer` is a project-built API, not part of Spring Data Couchbase. A cache fallback is valid only if business rules **tolerate potentially stale data** and enforce the same tenant/authorization rules. For balances, permissions, pricing decisions, or operations requiring current state, stale fallbacks may be unacceptable.

### 7.1. Anti-Pattern: Turning a Database Outage into "No Data"

```java
// Wrong when Couchbase errors must be surfaced.
Flux<Customer> wrong = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .onErrorResume(error -> Flux.empty());
```

The UI may display "no customers" even though the Query Service timed out. This destroys observability and leads to wrong decisions.

### 7.2. Fallbacks Can Fail Too

`onErrorResume` does not guarantee fallback success; if the fallback publisher errors, that error propagates downstream normally. Enforce **deadlines and fallback budgets**, avoiding cascading calls across services that create query storms while Couchbase is already overloaded.

### 7.3. Fallbacks Must Be Labeled

If the API allows returning cached data, include metadata like `stale`, `source`, and `asOf` in the response when needed rather than silently passing old data off as fresh consistent state. Also ensure cache TTL never overrides Couchbase document TTL policy.

## 8. `onErrorReturn`, `onErrorComplete`, and `onErrorContinue`

`onErrorReturn` can return a default value:

```java
Mono<Boolean> serviceHealthy = healthProbe
    .onErrorReturn(false);
```

`healthProbe` is an illustrative publisher. Returning `false` when a health probe fails makes sense if the contract is "ready or not." Never use `onErrorReturn(new Customer(...))` to fabricate a real document when business logic needs accurate data.

`onErrorComplete` turns an error into completion:

```java
// Appropriate only if ignoring errors is an approved requirement.
Mono<Void> ignored = nonCriticalTelemetryWrite
    .onErrorComplete();
```

`nonCriticalTelemetryWrite` is an illustrative source. It can make sense for **optional** telemetry after recording the error, yet is dangerous for `save`, `delete`, audits, or payments.

### 8.1. Why Be Cautious with `onErrorContinue`?

`onErrorContinue` depends on whether upstream operators support continuation mode and where the error originated. It can drop elements or errors in ways that are hard to audit in multi-step pipelines. For batches needing **per-item results**, it is far clearer to handle `onErrorResume` **inside each inner publisher** and convert it into an outcome record.

Example capturing status outcomes instead of swallowing errors:

```java
public record ReadOutcome(
    String requestedId,
    Customer customer,
    String errorCode
) {
    public boolean found() {
        return customer != null;
    }
}
```

```java
Flux<ReadOutcome> outcomes = Flux.fromIterable(ids)
    .flatMap(id ->
        repository.findById(id)
            .map(c -> new ReadOutcome(id, c, null))
            .switchIfEmpty(Mono.just(
                new ReadOutcome(id, null, "NOT_FOUND")
            ))
            .onErrorResume(error ->
                Mono.just(new ReadOutcome(
                    id, null, classifyForClient(error)
                ))
            ),
        8
    );
```

`classifyForClient` is an application helper returning **only approved error codes**, never exposing raw exceptions, stack traces, or sensitive details to clients. This expresses partial failure cleanly; it does not create a transaction or make failed operations succeed.

## 9. What Does Retry Mean in a Reactive Chain?

With typical cold publishers, retry **re-subscribes upstream** after an eligible error.

```java
Mono<Customer> retried = repository.findById(id)
    .retry(2);
```

This syntax illustrates retrying at most **two additional times** after the initial attempt per the Reactor operator. It lacks error filtering, backoff, and deadlines, so **it is not a production-ready policy as written**.

Flow:

```mermaid
flowchart TD
    A[Initial subscribe] --> B[Couchbase operation]
    B --> C{Signal?}
    C -- Success --> D[onNext/complete]
    C -- Empty --> E[empty completion; no automatic retry]
    C -- onError --> F{Error eligible for retry?}
    F -- No --> G[Propagate error]
    F -- Yes --> H{Retry budget and deadline left?}
    H -- No --> G
    H -- Yes --> I[Backoff and jitter]
    I --> J[Re-subscribe upstream]
    J --> B
```

**Key point:** Retry reacts to **`onError` signals**; it does not retry empty completions unless code deliberately turns empty into an error. Never do that blindly for SQL++ queries waiting on index updates.

### 9.1. Re-Subscribing Can Trigger Real I/O Again

A repository `Mono<Customer>` typically represents an I/O operation on subscription. Retrying creates a new subscription and can invoke the SDK again. For ID reads, results can differ between attempts if the document is edited, deleted, or expires via TTL.

For mutations, retries can duplicate writes or repeat side steps inside the pipeline. There is no automatic guarantee of "two subscriptions, exactly one mutation."

## 10. `retryWhen` with Backoff, Jitter, and Filtering

Pattern expressing a conditional retry configuration:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Retry readRetrySpec = Retry.backoff(
        2,                       // At most 2 extra attempts.
        Duration.ofMillis(200)   // Base backoff.
    )
    .maxBackoff(Duration.ofSeconds(2))
    .jitter(0.5)
    .filter(this::isTransientReadFailure);

Mono<Customer> customer = repository.findById(id)
    .retryWhen(readRetrySpec);
```

`isTransientReadFailure` is a helper you implement by **classifying errors for your exact SDK/Spring Data version and read operation**. This example shows Reactor structure; it does not imply every socket error should retry or every Couchbase operation is automatically idempotent.

### 10.1. Distinguish Total Attempts from Retries

`Retry.backoff(2, ...)` allows up to **2 retries** after the initial call, meaning up to **3 attempts** if the first two fail and policy does not stop earlier. Observability metrics should track attempts, retries, and final request success/failure separately.

### 10.2. Why Are Backoff and Jitter Needed?

If thousands of requests time out together and retry immediately, the Query/KV Service gets slammed by a fresh wave of load right while saturated. Backoff spaces out attempts; jitter desynchronizes clients so they do not retry in lockstep.

However, backoff **adds no cluster capacity**; if incoming traffic still exceeds capacity, apply admission control, rate limits, bulkheads, and query/index optimization. Total elapsed time must still stay within the request deadline.

### 10.3. Exhausted Retries Can Emit a Wrapper Error

In Reactor, some `Retry` strategies emit a **retry-exhausted** exception wrapping the original cause when retries run out. Never write tests or error mappers assuming the exact original exception class always surfaces unchanged. Inspect the cause chain, configure `onRetryExhaustedThrow` if you need to preserve a specific error contract, and verify against your Reactor version.

### 10.4. Operator Placement Affects What Retry Observes

Consider:

```java
Mono<Customer> tracked = repository.findById(id)
    .doOnError(error -> metrics.recordReadAttemptFailure())
    .retryWhen(readRetrySpec)
    .doOnError(error -> metrics.recordFinalReadFailure());
```

`metrics` is an illustrative application-provided helper. `doOnError` **before** `retryWhen` observes each failing attempt; `doOnError` **after** retry observes the final failure if recovery fails. This separates **attempt-level** metrics from **request-level** metrics. Never count attempt metrics as independent HTTP requests.

## 11. Conditional Retries Depend on Operation Type, Not Just Exception

A sound classifier considers **what operation is running**:

| Operation | Retry suitability | Risk |
| --- | --- | --- |
| `findById(id)` | Consider for transient errors | Value can change via TTL/updates; extra attempts add load. |
| SQL++ SELECT read | Possible if idempotent and within deadline | Expensive scans can repeat in full, overloading cluster. |
| `existsById(id)` | Possible for transient errors | False/empty is not an error signal. |
| Insert-only with fixed ID | Only with idempotency strategy and outcome check | First write committed with lost response → next attempt hits duplicate. |
| Upsert/`save` | Must understand CAS and repeat-write risk | Can overwrite newer changes or mutate twice. |
| Point increment | Never retry blindly | Can double-add when first outcome is unknown. |
| Delete by ID | Needs policy on ID reuse/not-found/CAS | Re-deleting has different semantics; ID might be recreated. |
| Multi-document transaction | Use version-compatible txn retry protocol | Callbacks may re-run; non-txn side effects repeat. |

An operation **setting a fixed value** can be value-idempotent, yet if someone else updates the document concurrently, retrying can still overwrite newer intent. Value idempotency does not replace optimistic locking or business authorization.

## 12. Timeouts: Bound Wait Time Without Automatically Cancelling Server Work

In Reactor, `timeout` emits an error if upstream fails to signal within the configured window:

```java
import java.time.Duration;

Mono<Customer> limited = repository.findById(id)
    .timeout(Duration.ofSeconds(3));
```

For an ID read `Mono`, this times out if no item or terminal signal arrives on time per operator semantics. On timeout, downstream receives an error typically involving `TimeoutException`.

**Never infer:** that Couchbase Server definitely did not read the document, did not write the mutation, or immediately freed all resources. Reactor `timeout` acts on the subscription at that operator; the SDK and Query Service have separate timeout/cancellation mechanisms.

### 12.1. `Flux.timeout(Duration)` Is Not a Total Query Deadline

Example:

```java
Flux<Customer> stream = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .timeout(Duration.ofSeconds(2));
```

On `Flux`, the basic `timeout(Duration)` overload typically bounds **the wait until the first item and gaps between subsequent items**. If a query emits one row per second for minutes, it may **never time out** even though the overall request far exceeds two seconds.

Distinguish three goals:

| Limit type | Question |
| --- | --- |
| First-item timeout | How long to receive the first row? |
| Idle/gap timeout | Did too much time pass between two result signals? |
| Total deadline | How much total time remains for the entire request/job to finish? |

For streaming APIs, enforce an **end-to-end deadline** at HTTP/job scope plus version-appropriate Query Service/SDK timeouts, rather than relying solely on `Flux` gap timeouts.

### 12.2. `timeout` Can Accept a Fallback Publisher

```java
Mono<Customer> result = repository.findById(id)
    .timeout(
        Duration.ofSeconds(2),
        cacheService.getCustomer(id)
    );
```

This shows switching to a fallback publisher when signals miss the deadline. Remember the fallback may hold **stale data**, requiring tenant checks and business approval. Source timeout **does not prove** the server stopped the operation; fallbacks are neither transactions nor consistency substitutes.

## 13. End-to-End Deadlines Differ from Per-Step Timeouts

An HTTP request may pass through:

```text
Authentication
  -> validation
  -> bulkhead permit wait
  -> Couchbase KV get
  -> SQL++ query
  -> DTO mapping
  -> HTTP serialization
```

If **every step has a 5-second timeout**, total request latency can far exceed a 5-second SLA. Proper design tracks one **overall deadline** (from request arrival) and allocates sub-budgets from remaining time.

### 13.1. Illustrative Budget Allocation

Suppose the overall request SLA is 2 seconds. One initial breakdown:

| Step | Illustrative max budget |
| --- | ---: |
| Authentication/validation | 100 ms |
| Admission/bulkhead wait | 150 ms |
| KV/Query I/O including retries | 1,300 ms |
| Mapping/response | 200 ms |
| Reserve/jitter | 250 ms |

This is a **deadline-budgeting exercise**, not Spring Data or Couchbase defaults. Measure real workload latencies and leave margin in the sum.

### 13.2. Deadlines Must Govern Retries

A policy with 200 ms then 400 ms backoff when each attempt can take 1.5 seconds easily blows past a 2-second HTTP deadline. Retry budgets must account for **remaining time**, not just attempt counts.

One structural pattern:

```java
Mono<Customer> readWithBoundedRetry = Mono.defer(
        () -> repository.findById(id)
    )
    .retryWhen(readRetrySpec)
    .timeout(Duration.ofSeconds(2));
```

Placing `timeout` **outside** retry generally bounds the total pipeline duration within that `Mono` semantics window. Yet timeout/cancel remains a Reactor wait bound, not SDK/server cancellation. Any inner blocking work or side effects still need separate handling.

### 13.3. Order of `timeout` and `retryWhen` Changes Semantics

**Per-attempt timeout:**

```java
Mono<Customer> perAttemptTimeout = repository.findById(id)
    .timeout(Duration.ofSeconds(1))
    .retryWhen(readRetrySpec);
```

Each upstream re-subscription re-applies `timeout`; **total** duration across attempts plus backoff can exceed one second.

**Total timeout across the retry sequence:**

```java
Mono<Customer> totalTimeout = repository.findById(id)
    .retryWhen(readRetrySpec)
    .timeout(Duration.ofSeconds(2));
```

This caps total wait time of the **publisher at that point**, without replacing HTTP/job or SDK deadlines. For batches/`Flux`, take extra care because gap timeouts differ from total duration limits.

## 14. Timeouts in the SDK and Query Service

Beyond Reactor operators, the Couchbase Java SDK and Query Service have operation/version-specific timeouts. SQL++ supports query timeouts/options passed to the server; KV has operation timeouts and its own retry/cancellation semantics.

When using Spring Data repositories or `ReactiveCouchbaseTemplate`:

- Check which methods accept timeouts/query options in **your running release**.
- Never assume an SDK-level setting automatically applies to every repository query.
- For `@Query`, verify bindings, query context, projections, and metadata before tuning timeouts.
- Trace requests to correlate **Reactor timeouts**, **SDK timeouts**, and **server-side query timeouts**.
- Avoid setting SDK timeouts vastly longer than caller deadlines without reason; server work can linger long after the client gave up.

A Query Service timeout may look different from a KV disconnect. Classify errors using proper APIs rather than brittle English message strings.

## 15. A Mutation Timeout May Already Have Committed

This is the most critical scenario for `save` or `delete`.

```text
T0: Client sends POST to create customer
T1: Reactor subscribes to repository.save(customer)
T2: SDK sends mutation to Couchbase
T3: Couchbase writes document successfully
T4: Response is delayed or lost
T5: Reactor times out; caller sees an error
```

From the caller's perspective, the outcome is **unknown**; you cannot conclude "not written."

### 15.1. Why Retrying with a New ID Is Dangerous

If every retry generates a new document ID, the first attempt may already have committed. The second attempt creates a duplicate business record instead of recovering a failed request.

Use **deterministic IDs** or stable **idempotency keys** tied to the business request, paired with state checks before retrying.

### 15.2. Insert-Only Differs from Upsert

If the goal is "create the document only if the ID does not exist," an **insert-only** call with a deterministic ID is natural at the key-value layer. Verify the insert-only API on `ReactiveCouchbaseTemplate` or the SDK for your version:

```java
// Illustrative fluent API; verify exact signature for your Spring Data version.
Mono<Customer> inserted = template
    .insertById(Customer.class)
    .one(customer);
```

If a second attempt hits a duplicate ID, it may reflect an earlier attempt that succeeded or an unrelated pre-existing document; inspect **contents/idempotency tokens** and tenant authorization rather than blindly treating duplicate as success.

### 15.3. Upsert Does Not Guarantee Exactly-Once

`repository.save(customer)` or an upsert has semantics depending on entity ID/version and API. Writing the same document ID twice may not create two documents, yet can still refresh CAS/TTL, emit duplicate audits/events, or overwrite concurrent changes. Thus **ending up with one document** is not proof side effects happened only once.

## 16. CAS/`@Version` and Retrying Under Contention

Suppose two requests read the same version/CAS V1:

```text
A: read V1, set status = ARCHIVED
B: read V1, set status = SUSPENDED
A: save -> succeeds, CAS changes
B: save with V1 -> conflict (when CAS is enforced)
```

When an entity uses `@Version` and Spring Data Couchbase's save path supports optimistic locking properly, a CAS conflict indicates data changed during processing. This is **not merely a transient network error**.

### 16.1. When Can a CAS Conflict Be Retried?

An operation **setting an absolute state** can be designed to re-read and re-evaluate if business rules permit. Example:

```java
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<Customer> archiveWithRetry(String tenantId, String id) {
    return Mono.defer(() ->
        repository.findById(id)
            .filter(c -> tenantId.equals(c.getTenantId()))
            .switchIfEmpty(Mono.error(
                new CustomerNotFoundException(id)
            ))
            .flatMap(c -> {
                if (!"ACTIVE".equals(c.getStatus())) {
                    return Mono.error(new IllegalStateException(
                        "Invalid state transition"
                    ));
                }
                c.setStatus("ARCHIVED");
                return repository.save(c);
            })
    ).retryWhen(
        Retry.max(1)
            .filter(error ->
                error instanceof OptimisticLockingFailureException
            )
    );
}
```

This illustrates **re-reading and re-validating state on every attempt**, rather than retrying a stale modified object in memory. Verify the exact CAS exception type for your Spring Data/SDK version; never assume every conflict maps identically to `OptimisticLockingFailureException`.

**Caution:** Never use a CAS retry to overwrite another user's update if business rules require returning 409 to the caller. And never retry callbacks containing non-idempotent external side effects.

### 16.2. Incrementing Points Differs from Setting Points

`customer.setLoyaltyPoints(customer.getLoyaltyPoints() + 100)` can only be recomputed after a CAS conflict if **the entire point-grant operation is idempotent by request ID**. If the first write committed while its response timed out, re-reading and adding 100 again applies the bonus **a second time**.

Separate three situations:
- **Confirmed CAS conflict:** an attempt failed to write due to stale version.
- **Timeout/unknown outcome:** the mutation may already have written.
- **Idempotency:** the point-grant request is tracked so it never applies twice.

These three situations require distinct handling policies.

## 17. Document Deletion and Retries

```java
Mono<Void> removal = repository.deleteById(documentId);
```

`Mono<Void>` completion means the operation completed per repository/SDK contract; **it does not necessarily reveal whether the document existed beforehand or met business deletion rules**.

In a multi-tenant CRM, never delete by a client-supplied ID without authorization. When only ARCHIVED customers without a retention hold may be deleted, check tenant/status/hold and use CAS, transactions, or conditional mutations to close the race between read and delete.

### 17.1. Delete Retries Must Consider ID Reuse

If a document was deleted successfully while the caller timed out, retrying `deleteById(id)` may encounter not-found. Treating "already absent" as success is viable only **if** the system guarantees the ID cannot be reused to create a new document between attempts.

If IDs can be reused, retrying delete without CAS or idempotency risks deleting a newly created document by mistake. Good design checks lifecycle rules and permissions at mutation time.

### 17.2. SQL++ DELETE Differs from KV Remove

A SQL++ `DELETE ... WHERE ...` statement differs from `repository.delete(entity)` on the KV path in index consistency, CAS/callbacks, query metrics, and transactions. Never put DML inside repository `@Query` and treat it as equivalent to conditional delete without verifying version support and behavior.

## 18. Query and Index Errors: Never Retry Invalid SQL++

`findByTenantIdAndStatus(...)` typically runs SQL++ over JSON fields, whereas `findById(id)` typically uses KV. They take different backend paths.

```sql
-- Illustrative SQL++ intent.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = $status;
```

If an error stems from **SQL++ syntax, keyspace, bindings, missing indexes, or permissions**, retrying the exact same statement will not fix it. Diagnose:

1. Target bucket/scope/collection namespace.
2. JSON fields via `@Field`, discriminators, and Spring Data projections.
3. Parameter bindings and types.
4. Indexes matching `WHERE` and `ORDER BY`.
5. `EXPLAIN` plan and Query Service resources.

Reference index:

```sql
CREATE INDEX ix_customers_tenant_status
ON `app`.`crm`.`customers`(
    `tenant_id`,
    `status`
);
```

This is a directional example only; real indexes must fit the executed query and representative data, especially when Spring Data adds a discriminator or the query sorts/limits.

### 18.1. `EXPLAIN` Distinguishes Performance Errors from Network Errors

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = "tenant-a"
  AND c.`status` = "ACTIVE";
```

A query timeout can occur because the server is overloaded **or** because the query performs an expensive scan/sort. Retrying expensive queries repeatedly worsens cluster load; fix indexes, limits, and admission rather than bumping retry counts.

## 19. Read-After-Write: Index Lag Is Not Always an Error

After a successful `save`:

```java
Mono<Customer> byId = repository.save(customer)
    .flatMap(saved -> repository.findById(saved.getId()));
```

The ID read typically hits KV. However:

```java
Flux<Customer> byStatus = repository.save(customer)
    .flatMapMany(saved ->
        repository.findByTenantIdAndStatus(
            saved.getTenantId(),
            saved.getStatus()
        )
    );
```

The SQL++ query may not yet see the mutation at default scan consistency because secondary indexes update asynchronously.

**Avoid:**

```java
// Anti-pattern: turning empty results into errors to retry dozens of times.
Flux<Customer> wrong = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .switchIfEmpty(Flux.error(
        new IllegalStateException("Index not ready")
    ))
    .retry(20);
```

Besides adding load, empty can be the **correct** result of the query.

### 19.1. When Read-Your-Own-Write Is Required

Evaluate scan consistency equivalent to `REQUEST_PLUS` or mutation-state options when supported by your Spring Data/SDK version. That option can make queries wait for the index, raising latency; balance deadlines and throughput.

When you already know the freshly written document ID, a KV read by ID often fits better than a field query. Never use empty-result retries as a mandatory workaround for consistency options.

## 20. Bulkheads, Concurrency, and Retry Storms

A batch read:

```java
Flux<Customer> customers = Flux.fromIterable(ids)
    .flatMap(repository::findById, 8);
```

`8` caps concurrent inner publishers **in this pipeline**, not across the whole instance. With 100 concurrent fan-out HTTP requests, total KV operations can still surge.

If each inner tries three attempts, total I/O balloons just as the cluster slows down. Design for:

- Per-batch concurrency limits.
- **Shared bulkheads** per instance and workload class (KV/query/mutation).
- Per-tenant quotas or admission where needed.
- Rate limits and bounded queues to avoid holding unlimited waiting requests.
- Retry budgets based on **system-wide attempts and deadlines**.
- Backoff/jitter to break synchronized retry waves.
- Separate metrics for attempts, successful operations, and rejections.

**Never treat Reactor backpressure `request(n)` as a cluster-wide rate limiter.** It only regulates signals inside the Reactor pipeline; Couchbase still processes operations already dispatched.

### 20.1. Retry Placement Relative to Bulkhead Affects Slot Accounting

If the bulkhead wraps **the entire retry chain**, permits stay held during backoff. If the bulkhead wraps **each attempt**, permits are freed between retries while retries re-enter admission. The two policies differ in fairness and load; evaluate against SLOs.

### 20.2. Retrying Too Early Prolonged Outages

Vicious cycle:

```text
Cluster slows down
  -> timeouts rise
  -> immediate retries
  -> more queries/transactions
  -> queues and CPU climb
  -> timeouts rise further
```

Under overload, **rejecting early** is often better than letting requests queue and time out en masse. HTTP can return 429 for tenant quotas or 503 for overload per contract; provide client retry guidance and avoid having every client retry at the exact same one-second mark.

## 21. Cancellation Differs from Error and Success

A WebFlux request can be cancelled by the client while a Couchbase operation is in flight. In Reactor, `doFinally` observes the terminal signal at that operator position:

```java
Mono<Customer> tracked = repository.save(customer)
    .doFinally(signal -> metrics.recordTerminalSignal(signal));
```

`metrics` is an application helper. `doFinally` observes `ON_COMPLETE`, `ON_ERROR`, or `CANCEL` depending on pipeline position and operator behavior.

Never treat `CANCEL` as proof the server did not write; never treat `ON_COMPLETE` downstream of `take` as proof SQL++ scanned the whole dataset; and never treat an HTTP client missing its response as proof a mutation rolled back.

### 21.1. `timeout` Typically Triggers Upstream Cancellation

When `timeout` signals an error downstream, upstream may be cancelled per Reactor's contract. Yet commands already sent to the SDK/Server can keep executing. For mutations, verify final state as described in section 15.

### 21.2. Retry on Cancellation?

Retry operators react to `onError` per policy; `cancel` does not automatically become a retriable error. Do not attempt to retry work for a disconnected client unless a dedicated job owner owns completion, auditing, and outcome verification.

## 22. Transactions and Retries: Do Not Blur the Boundary

A pipeline:

```java
Mono<Void> workflow = repository.save(customerA)
    .then(repository.save(customerB))
    .then();
```

does not create a multi-document transaction. If A writes and B fails, A's change persists.

When business rules require all-or-nothing, use **the exact Couchbase SDK and Spring Data transaction API compatible with your version**; verify participating operations, transaction context, retry protocols, limits, and cancellation behavior.

### 22.1. Never Wrap Transactions Arbitrarily in `retryWhen`

Transaction APIs often include their own retry logic for conflicts and transient errors. Wrapping an external retry around them without understanding the contract can re-run the transaction callback multiple times, repeating external non-transactional side effects (emails, payment HTTP calls, non-idempotent events).

Keep non-rollbackable side effects outside the callback, or use outbox/saga/idempotency patterns per business rules. Reactor retries do not turn a distributed workflow into an atomic transaction.

## 23. TTL, Expiration, and Fallback Decisions

Documents with TTL can expire between subscriptions. If `findById` returns empty, never assume "Query Service timed out." If a fallback cache still holds an old copy, decide whether returning a TTL-expired customer violates retention or authorization rules.

Questions to ask:

- Is a TTL-expired document **nonexistent**, or may it be recreated?
- Should a pending update proceed if the document just expired?
- Could `save` after expiration accidentally resurrect the document?
- Does fallback cache TTL align with data policy and tenant permissions?
- Is there a retention hold that must never be bypassed?

Never retry empty results to "keep alive" a document meant to expire. TTL, CAS, and mutation expiration must be tested against your exact API/version.

## 24. WebFlux: Mapping Errors to Appropriate HTTP Responses

A WebFlux controller can return publishers without `block()`:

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

`CustomerService` and `findForAuthenticatedTenant` are components **the application must implement** with tenant authentication/authorization and lifecycle handling. This example only shows API shape, not a complete production endpoint.

### 24.1. Suggested Response Classification

| Scenario | Typical response to consider |
| --- | --- |
| Invalid input | 400 Bad Request. |
| Document missing for caller's permissions | 404 Not Found per policy. |
| Unauthorized caller | 403 or 404 per existence-hiding policy. |
| CAS/state transition conflict | 409 Conflict. |
| Quota/rate limit exceeded | 429 Too Many Requests. |
| Temporary unavailability/overload | 503 Service Unavailable. |
| Request deadline exceeded | 504 or architecture-appropriate gateway timeout code. |
| SQL++ bug/config error | System error with alert and correlation ID; never return raw query text to client. |

Define mappings via exception handlers/controller advice or service layers per your architecture. **Spring does not automatically translate every exception** into those HTTP statuses unless configured.

### 24.2. Avoid Data Leakage Through Errors

Never return raw exception messages containing SQL++, keyspaces, customer parameters, or stack traces. Error responses should carry stable error codes, correlation IDs, and retry hints only when genuinely appropriate. Tenants must come from authenticated context, never self-declared path/query parameters.

## 25. Observability and Error Diagnostics

To tell whether a timeout came from client or backend, collect signals per layer:

| Layer | Metrics/logs needed |
| --- | --- |
| HTTP/WebFlux | Request ID, deadline, status, cancel, p95/p99. |
| Service Reactor | Subscriptions, attempts, retries, delays, `onError`/`onComplete`/`cancel`. |
| Admission/bulkhead | In-flight count, queue depth, rejected/accepted, wait times. |
| Spring Data | Method/use case name, namespace, mapping errors. |
| Couchbase SDK | Operation type (KV/query), timeout, request context/trace per version. |
| Query Service | Redacted statement templates, duration, index/plan/rows where available. |
| Index Service | Index chosen, scan ranges, and load. |
| Mutation | CAS conflicts, unknown outcomes, idempotency tokens/results. |

Distinguish:

- **Attempt latency:** duration of one I/O attempt.
- **End-to-end latency:** includes admission, backoff, retries, mapping, and response.
- **Retry count:** extra attempts, not independent requests.
- **Final success:** ultimate outcome of the request or job.
- **Unknown write outcome:** cannot be inferred from a timeout error alone.

### 25.1. Log Just Enough to Investigate

Log error/operation codes, correlation IDs, controlled tenant IDs, timeout/retry flags, and total attempts. Never log passwords, tokens, full customer documents, phone numbers/emails, or sensitive query parameters.

### 25.2. When `onErrorResume` Hides Metrics

If a fallback turns errors into successes, emit a **`fallback_used`** metric so backend degradation stays visible; tracking only HTTP 200 masks outages. When returning stale data is permitted, indicate freshness in the response if business rules require it.

## 26. Testing Retries with `StepVerifier` and Virtual Time

### 26.1. Retrying a Read That Fails Transiently Twice

Use a pure Reactor source to test **subscription counts** and backoff without needing live Couchbase:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class RetryPolicyTest {

    static class SimulatedTransientFailure
            extends RuntimeException {}

    @Test
    void retriesTwiceThenSucceeds() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Mono.defer(() -> {
                    int attempt = attempts.incrementAndGet();
                    if (attempt < 3) {
                        return Mono.<String>error(
                            new SimulatedTransientFailure()
                        );
                    }
                    return Mono.just("C001");
                }).retryWhen(
                    Retry.backoff(2, Duration.ofSeconds(1))
                        .jitter(0d)
                        .filter(e ->
                            e instanceof SimulatedTransientFailure
                        )
                )
            )
            .thenAwait(Duration.ofSeconds(5))
            .expectNext("C001")
            .verifyComplete();

        assertThat(attempts).hasValue(3);
    }
}
```

This test verifies two retries before succeeding on attempt three. `withVirtualTime` runs backoff delays on a virtual scheduler instead of waiting in real time. Constructing the publisher **inside the supplier** ensures the virtual scheduler is active in time.

### 26.2. Non-Transient Errors Must Not Retry

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

@Test
void doesNotRetryValidationFailure() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        attempts.incrementAndGet();
        return Mono.error(
            new IllegalArgumentException("invalid input")
        );
    });

    StepVerifier.create(
            source.retryWhen(
                Retry.backoff(2, Duration.ofMillis(100))
                    .filter(error ->
                        error instanceof SimulatedTransientFailure
                    )
            )
        )
        .expectError(IllegalArgumentException.class)
        .verify();

    assertThat(attempts).hasValue(1);
}
```

This second test is an **illustrative method inside the same `RetryPolicyTest` class from section 26.1** so it can reference `SimulatedTransientFailure`; it is not a standalone Java file with all imports.

### 26.3. Testing `Mono` Timeout with Virtual Time

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(30))
            .timeout(Duration.ofSeconds(2))
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectError(TimeoutException.class)
    .verify();
```

This test only proves Reactor behavior. Do not deduce from a PASS that Couchbase Query Service stopped a SQL++ statement after two seconds.

## 27. Specific Tests for `Flux` Timeouts

With `Flux`, remember that **steady item emission avoids gap timeouts even when the overall stream is long**.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofMillis(500))
            .take(4)
            .timeout(Duration.ofSeconds(1))
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L, 3L)
    .verifyComplete();
```

This pure publisher emits every half second, so no gap exceeds one second; total stream duration still runs about two seconds. Hence `Flux.timeout(Duration)` alone cannot enforce a total deadline.

### 27.1. Fallback Tests Must Verify "Stale" State

For cache fallbacks, test that:
- It activates only for eligible error classes.
- It does not run on normal empty completion.
- It never returns another tenant's data.
- It attaches `stale`/`asOf` labels per contract.
- The fallback itself obeys deadlines.
- If the fallback errors, the caller still receives an error rather than a fabricated entity.

### 27.2. Retry Exhaustion Tests Must Inspect Wrappers/Causes

When retries run out, Reactor can emit an exception wrapping the root cause. Assert against your error contract or verified cause chain for your version rather than matching only the initial exception class and assuming it never changes.

## 28. Couchbase Integration Tests: Do Not Test Only Reactor

Tests in sections 26–27 are **unit tests of Reactor signals**. They do not replace integration tests against a dedicated Couchbase test cluster/collection.

### 28.1. Test Suite Coverage

| Scenario | Evidence to verify |
| --- | --- |
| `findById` with existing doc | Single entity with matching ID/tenant, then complete. |
| `findById` missing | Empty completion, no automatic retry. |
| Query matching nothing | Empty completion, no artificial error. |
| SQL++ syntax/binding error | Error signal; retry policy does not loop pointlessly. |
| Missing index | Clear error and config alert; no retry storm. |
| Controlled simulated transient KV/query error | Bounded retries and total timeout. |
| Insert-only with duplicate ID | Duplicate error detected and existing data preserved. |
| Timeout after mutation | Outcome verification/idempotency flow; no assumed rollback. |
| CAS conflict | Two reads at same version; second save handled properly. |
| Conditional delete | Never deletes other tenants or disallowed statuses. |
| Query right after save | Scan consistency meets business requirements. |
| TTL expiration | Do not confuse expiration with connectivity failures. |
| Multi-document transaction | Retry/rollback per supported API; external side effects safe. |
| Batch partial failure | Per-item success/failure tracked; no assumed full-batch rollback. |

Use a **test-only** namespace and fixtures with clear timeouts and teardown; never insert or delete in production to test retry behavior.

### 28.2. `StepVerifier` Integrated with Repository

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveCustomerRepositoryIT {

    @Autowired
    CustomerRepository repository;

    @Test
    void readsSeededCustomer() {
        StepVerifier.create(
                repository.findById("customer::tenant-a::C001")
            )
            .assertNext(customer -> {
                assertThat(customer.getId())
                    .isEqualTo("customer::tenant-a::C001");
                assertThat(customer.getTenantId())
                    .isEqualTo("tenant-a");
            })
            .verifyComplete();
    }
}
```

This is an **integration test skeleton** and will not run without a test cluster, credentials, fixtures, dependencies, and matching mappings. It proves readback of seeded data, not that retry policies or timeouts are safe. Add dedicated error, timing, and concurrency test cases.

## 29. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| `onErrorResume(e -> Mono.empty())` everywhere | Turns database errors into not-found. | Separate empty from error. |
| `retry()` for every exception | Repeats syntax/permission/validation bugs. | Filter by error type and operation. |
| Immediate retries without backoff | Triggers retry storms when cluster slows down. | Budgets, backoff/jitter, admission control. |
| Retrying mutation after timeout with a new ID | Business records can be duplicated. | Deterministic IDs/idempotency tokens. |
| Treating CAS conflicts as network errors | Overwrites newer updates or retries stale objects. | Check transitions; re-read only when allowed. |
| Using `Flux.timeout(2s)` as a total deadline | Steady streams can run indefinitely. | Separate end-to-end deadline. |
| Wrapping every step in a 5s timeout | Total request can exceed SLA severalfold. | Overall budget plus per-attempt caps. |
| Only raising timeouts on slow SQL++ | Unindexed queries burn even more resources. | `EXPLAIN`, indexes, limits, projections. |
| Retrying empty queries to wait for index | Adds load; empty may be valid. | Scan consistency or KV lookups. |
| Enabling `REQUEST_PLUS` on every query | Adds latency/load needlessly. | Apply only where read-your-own-write is required. |
| `onErrorComplete` on audits/mutations | Silently drops failed writes. | Propagate errors and record outcomes. |
| Non-transactional side effects in retried txn callbacks | Sends duplicate events/emails/payments. | Outbox/idempotency and proper transaction APIs. |
| Arbitrary `onErrorContinue` | Hard to trace dropped items and errors. | Explicit per-item outcomes. |
| Treating cancel as proof of rollback | Dispatched mutations may still commit. | Verify final state. |
| Calling `subscribe()` inside WebFlux services | Lost errors, duplicate execution, unclear lifecycle. | Return publishers. |
| Skipping tenant checks in fallback caches | Risks cross-tenant data leaks. | Security context and tenant-scoped cache keys/auth. |
| Logging raw exceptions + sensitive query params | Data exposure. | Redaction and correlation IDs. |

## 30. Practice Exercises

### Exercise A — Empty or Error?

`repository.findById(id)` completes without emitting a customer. Should you chain `retryWhen` three times to ensure it reads?

**Answer:** Not by default. Empty can be a valid result (missing document or expired TTL); retries are for classified transient failures. If business rules require the document to exist, map empty to not-found per contract.

### Exercise B — Effect of `doOnError`

Does `doOnError(logger::warn)` recover from or retry an operation?

**Answer:** No. It observes the error, which then keeps propagating. You need `retryWhen`, `onErrorResume`, or mapping per policy.

### Exercise C — How Many Attempts for Two Retries?

`Retry.backoff(2, Duration.ofMillis(100))` performs at most how many total calls if both retries run?

**Answer:** One initial attempt plus up to two retries, for a maximum of three total attempts.

### Exercise D — `Flux.timeout`

A `Flux` emits one customer every 500 ms for 60 seconds and then completes. Does `timeout(Duration.ofSeconds(1))` terminate the stream after exactly one second?

**Answer:** No; this overload monitors the wait for the first item and gaps between signals. With no gap exceeding one second, total duration can far exceed one second. Enforce a separate overall deadline.

### Exercise E — Create Timeout

A POST creating a customer times out, though the SDK may already have written it. Should you retry with a different random document ID?

**Answer:** No. That can create duplicate business records. Use deterministic IDs/idempotency tokens, check outcomes, and verify whether duplicates are valid.

### Exercise F — CAS Conflict

Two requests read the same version, and request B hits a CAS conflict. Should you retry saving the stale in-memory object endlessly?

**Answer:** No. Re-read and re-evaluate transitions if business rules permit, up to a limit. If users must know the data changed, return 409 instead of silently overwriting.

### Exercise G — Index Lag

Save completed, yet a SQL++ status query does not see the customer yet. Should you convert `Flux.empty()` to an error and retry 20 times?

**Answer:** Not by default. The index may be catching up, or the result may genuinely be empty. Use scan consistency for read-your-own-write or KV lookup by ID, and verify queries/indexes.

### Exercise H — Retry Storm

1,000 requests time out simultaneously and each immediately retries three times. What can happen?

**Answer:** I/O surges right while the cluster is degraded, prolonging the outage. Use backoff/jitter, retry budgets, limiters/admission control, reduced fan-out, deadlines, and query tuning.

### Exercise I — Syntax Error

A `@Query` SQL++ method names the wrong collection and fails on execution. Should you retry because "all DB errors are transient"?

**Answer:** No. Fix the statement/namespace; retrying the same broken query just wastes load. Classify errors based on error types and SDK version.

### Exercise J — Fallback Cache

When Couchbase hits a transient error, the API returns a 30-minute-old cache entry. When is this unacceptable?

**Answer:** When fresh data is required for authorization, payments, retention status, or critical business decisions. Even when acceptable, label responses as stale and enforce tenant-scoped cache keys/authorization.

### Exercise K — Overall Deadline

Three sequential steps each have a 5-second timeout. The request SLA is 5 seconds; is that configuration sufficient?

**Answer:** No. Total duration can exceed 15 seconds even before retries/backoff. Set one end-to-end deadline and sub-budgets.

### Exercise L — Transactions

Does wrapping `save(A).then(save(B))` in `retryWhen` ensure A and B roll back together if B fails?

**Answer:** No. Without a real transaction, these are two separate mutations. Retrying can re-invoke A and repeat side effects. Use the proper transaction API and design idempotency.

### Pre-Deployment Checklist for Reactive Error Recovery

| Question | Required evidence |
| --- | --- |
| Are empty and error separated? | `StepVerifier` tests for 0/1/error. |
| Are exceptions classified by operation? | Read vs. write, validation vs. transient vs. CAS. |
| Do retries target only genuinely recoverable errors? | SDK/version-specific classifier and tests. |
| Are backoff/jitter and finite attempts configured? | Retry policy and metrics. |
| Is there an overall deadline beyond per-attempt timeouts? | End-to-end SLA and traces. |
| Is `Flux.timeout` distinguished from a total deadline? | Tests for gap timeout vs. total duration. |
| Are SDK/Query timeouts set at the right layers? | Query options and runtime version checks. |
| Is mutation timeout treated as possibly committed? | Unknown-outcome states, idempotency, verification. |
| Does insert-only use deterministic IDs? | Duplicate handling and lookup records. |
| Do CAS retries re-read and re-check transitions? | Concurrent two-version tests. |
| Are retried transaction callbacks safe from side effects? | Outbox/idempotency or proper transaction protocol. |
| Do queries have indexes/`EXPLAIN` and limits? | Never retry overly expensive queries. |
| Do read-after-write queries set needed consistency? | Index lag checks and `REQUEST_PLUS` where appropriate. |
| Can TTL produce valid not-found outcomes? | Expiration/recreation tests. |
| Are concurrency and queues bounded? | Bulkheads, rates/admission, metrics. |
| Are cancel/timeout never treated as rollback? | API docs and outcome verification. |
| Can fallbacks return stale data safely? | Consistency policy, as-of labels, tenant auth. |
| Do logs/metrics separate attempts from final errors? | Correlation IDs and redaction. |
| Are virtual-time tests present? | Backoff, timeouts, no-retry-on-validation. |
| Are integration tests run on the real Couchbase version? | CAS, indexes, TTL, KV/SQL++, transactions. |

## 31. Summary

**Error recovery in reactive Spring Data Couchbase** starts with distinguishing empty results, system failures, concurrency conflicts, and data not yet visible in SQL++ indexes. Use `doOnError` for observation, `onErrorMap` for translation, `onErrorResume` for conditional fallbacks, `retryWhen` for safely retriable transient failures, and `timeout` to cap waits **at the right boundary**. On `Flux`, inter-signal gap timeouts do not bound total request duration.

A reliable policy **filters errors per operation**, **bounds attempts, backoff, jitter, and deadlines**, **never retries ambiguous mutation outcomes blindly**, **uses deterministic IDs, idempotency, CAS, and transactions when appropriate**, and **never hides outages behind empty lists**. Measure latency, retries, and cancellations simultaneously across Reactor, the SDK, Query/Index Services, and Couchbase data state; only when all layers provide corroborating evidence can you confirm a reactive pipeline recovers safely without overloading the cluster.

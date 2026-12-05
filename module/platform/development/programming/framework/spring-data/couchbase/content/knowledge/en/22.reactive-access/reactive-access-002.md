# Mono, Flux, and the Operation Execution Subscription Lifecycle

In **SPRING_DATA_COUCHBASE**, moving from a synchronous repository to a reactive API is not just replacing return type `Customer` with `Mono<Customer>` or `List<Customer>` with `Flux<Customer>`. The core shift is changing how an operation is **described, subscribed to for execution, emitted as results, handled on error, and terminated**. With Project Reactor, constructing a publisher does not mean data has already been read or written; who subscribes, when they subscribe, how many subscriptions occur, and when cancellation happens can directly affect Couchbase operations.

This lesson belongs to the **Reactive Access** chapter and focuses on **`Mono`, `Flux`, and the operation execution subscription lifecycle**. Examples use `ReactiveCouchbaseRepository` and mention `ReactiveCouchbaseTemplate` when flexible querying is needed. This knowledge underpins building the Couchbase access layer using document mapping, repositories, and SQL++ over buckets/scopes/collections, while helping avoid misconceptions about indexes, TTL, CAS, transactions, and consistency when the system runs asynchronously.

> **Core principle:** For a typical reactive publisher, **returning the publisher is how you hand off work; subscribing is how you request the work to run**. However, do not deduce from this principle that every publisher is cold, every server operation can be completely cancelled, or every subscription produces exactly one mutation in all situations.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish `Mono<T>`, `Flux<T>`, and the signals `onSubscribe`, `request`, `onNext`, `onComplete`, `onError`, and `cancel`.
2. Explain the difference between **assembly** (building the pipeline) and **subscription** (subscribing to consume).
3. Describe the lifecycle of reading, saving, and deleting documents via a reactive repository, and recognize when results are not yet confirmed.
4. Use `map`, `flatMap`, `switchIfEmpty`, `then`, and `doFinally` for their intended purposes.
5. Avoid arbitrary `subscribe()` or `block()` calls in services and WebFlux controllers.
6. Understand cold publishers, hot publishers, `Mono.defer`, `cache`, and the impact of **multiple subscriptions** on write operations.
7. Distinguish Reactor backpressure from SQL++ `LIMIT`/`ORDER BY` and Couchbase Query Service streaming behavior.
8. Handle errors, timeouts, retries, and cancellation without losing track of a mutation that may have already executed.
9. Test subscriptions, empty results, errors, and cancel signals with `StepVerifier`.
10. Distinguish reactive lifecycle issues from index lag, TTL, CAS, transactions, and Spring Data Couchbase mapping errors.

## 2. Reactive Streams: The Contract Between Publisher and Subscriber

A publisher is a source emitting signals; a subscriber is the consumer registering to receive signals and regulating demand. Project Reactor implements Reactive Streams concepts with `Mono` and `Flux`.

| Component | Role | Key point to remember |
| --- | --- | --- |
| `Publisher<T>` | Source representing a stream of data/signals | Does not necessarily hold data when the Java variable is created. |
| `Subscriber<T>` | Signal consumer | Controls element demand and can cancel the subscription. |
| `Subscription` | Link between publisher and subscriber | Provides `request(n)` and `cancel()`. |
| `Mono<T>` | Emits at most one element | Can complete empty or with an error. |
| `Flux<T>` | Emits zero to many elements | Can be short, finite, or unbounded depending on the source. |

Core signals:

```text
Publisher                           Subscriber
    |                                    |
    |<-------------- subscribe ----------|
    |------------- onSubscribe --------->|
    |<------------- request(n) -----------|
    |------------- onNext(item) -------->|   0..N
    |------------- onComplete ---------->|   success
    |                 or                 |
    |------------- onError(error) ------>|   failure
    |<-------------- cancel --------------|   stop consuming
```

`onComplete` and `onError` are **mutually exclusive** terminal signals for a normal subscription. `cancel` is an action by the consumer to stop requesting further signals; it is **not** a guarantee that a Couchbase command already sent will be undone.

### 2.1. `Mono` and `Flux` Cannot Emit `null` Values

```java
Mono<Customer> oneCustomer = Mono.just(customer);
Mono<Customer> noCustomer = Mono.empty();
Mono<Customer> failure = Mono.error(
    new IllegalStateException("Example failure")
);

Flux<Customer> manyCustomers = Flux.just(c1, c2, c3);
Flux<Customer> none = Flux.empty();
```

Variables `customer`, `c1`, `c2`, `c3` are assumed to be **non-null** Java objects. `Mono.just(null)` is not the way to represent missing data; use `Mono.empty()` or `Mono.justOrEmpty(value)` when a value might be null.

This differs from JSON:

```json
{
  "status": "ACTIVE",
  "phone": null
}
```

The document exists and has a `phone` field set to JSON `null`; a publisher returning the corresponding entity can still emit **one** `Customer`. Only when **there is no result entity** does `findById` typically complete empty.

### 2.2. Termination Types to Distinguish

| Scenario | Example signal | Meaning |
| --- | --- | --- |
| Document read | `onNext(customer)` then `onComplete` | Read succeeded with a result. |
| No matching ID | `onComplete` with no item emitted | Operation yielded no result, not necessarily an error. |
| Query failure | `onError(exception)` | Error must be propagated or handled per policy. |
| Client aborts request | `cancel` | Subscriber no longer wants further items; server-side mutation may still proceed. |
| Multi-row result | Multiple `onNext` then `onComplete` | Finite `Flux`, may require query-side limits. |

## 3. Assembly, Subscription, and Execution Are Three Distinct Milestones

Example:

```java
Mono<Customer> lookup = repository.findById(customerId);

Mono<String> code = lookup
    .map(Customer::getCustomerCode);
```

The first line obtains a publisher from the repository; the next builds a transformation pipeline. For typical reactive repository operations, I/O work runs when the publisher is subscribed to. However, **argument evaluation, input validation, or query object construction** can still execute when the method is invoked, depending on the implementation. Therefore, claiming "no code whatsoever runs before subscribe" is overly broad.

One way to divide the phases:

```mermaid
flowchart TD
  A[Assembly: build Mono/Flux] --> B[Return publisher to caller]
  B --> C{Is there a subscriber?}
  C -- No --> D[No result signals to consume]
  C -- Yes --> E[onSubscribe + demand]
  E --> F[Execute Couchbase I/O per implementation]
  F --> G{Outcome?}
  G -- Has data --> H[onNext]
  H --> I[onComplete]
  G -- No data --> I
  G -- Error --> J[onError]
  E --> K[Subscriber cancels]
```

**Business milestone:** `Mono<Customer> saveResult = repository.save(customer);` **is not proof that the document has been saved**. Only after the publisher is subscribed to and completes successfully do you have grounds to report the operation succeeded under the SDK/repository contract.

### 3.1. Pure Reactor Source Example Showing Execution Timing

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger counter = new AtomicInteger();

Mono<Integer> pipeline = Mono.fromSupplier(
    counter::incrementAndGet
);

// Assembly:
System.out.println(counter.get()); // 0

// When the pipeline is subscribed to:
Integer first = pipeline.block();   // In a demo/test, returns 1.
Integer second = pipeline.block();  // Another subscription, returns 2.
```

The snippet above illustrates a **pure Reactor cold publisher**, without calling Couchbase. `block()` is only for one-off demos or tests; do not use it like this inside WebFlux requests. Calling `block()` twice creates two separate subscriptions on this source.

## 4. Data Model and Repository Used in This Lesson

Suppose a CRM stores customers in bucket `app`, scope `crm`, collection `customers`:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "status": "ACTIVE",
  "city": "HANOI",
  "loyalty_points": 50
}
```

Couchbase manages the document ID separately, such as `customer::tenant-a::C001`. A reference entity:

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

    @Field
    private String status;

    @Field
    private String city;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Version
    private Long version;

    protected Customer() {}

    public String getId() { return id; }

    public String getTenantId() { return tenantId; }

    public String getCustomerCode() { return customerCode; }

    // Business constructors and other getters/setters omitted.
}
```

`@Id` maps the document key; `@Field` maps Java properties to JSON field names. `@Version` is used for optimistic locking/CAS as supported by the application's Spring Data Couchbase version, **not** as a standalone business version counter or ordinary JSON field.

Reactive repository:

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

The signature `findByTenantIdAndStatus` uses **Java property** names. When querying by fields, Spring Data Couchbase typically uses SQL++ with an index. Advanced keywords/query types and APIs must be verified on the exact version used by the application.

## 5. Lifecycle of a Read-by-ID Operation

Suppose a service needs to fetch a customer by ID and return a clear message if missing:

```java
import java.util.NoSuchElementException;
import reactor.core.publisher.Mono;

public Mono<Customer> getRequiredCustomer(String id) {
    return repository.findById(id)
        .switchIfEmpty(Mono.error(
            new NoSuchElementException("Customer does not exist")
        ));
}
```

Meaning:

1. The service **returns** `Mono<Customer>` without subscribing itself.
2. The caller subscribes to the publisher.
3. The repository performs a lookup by document ID using the appropriate SDK mechanism.
4. If the document exists, the subscriber receives one `Customer` and completes.
5. If it does not exist, `switchIfEmpty` activates the error publisher.
6. If Couchbase returns an I/O error, the error propagates via `onError`; `switchIfEmpty` **does not** turn that error into "customer does not exist."

`switchIfEmpty` handles an **empty source**, whereas `onErrorResume` handles an **error source**.

### 5.1. Distinguish Errors from Not Found

A document-reading service should not write:

```java
// Anti-pattern: connection or permission errors are masked as "not found".
return repository.findById(id)
    .onErrorResume(error -> Mono.empty());
```

This can cause the API to return HTTP 404 even when Couchbase is experiencing an outage. Classify errors by recoverability; never use "empty" as a blanket fallback for all errors.

### 5.2. Reading by ID and Querying by Field Differ

`findById(id)` typically goes through **key-value** by document key. `findByTenantIdAndStatus(...)` typically translates to a **SQL++** query over fields:

```sql
-- SQL++ illustrating intent, not the literal statement generated by the framework.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = $status;
```

The Query Service may require a secondary index, and the index may not yet reflect a recent write. `Mono`/`Flux` do not automatically give these two read paths the same consistency level.

## 6. Lifecycle of a `Flux` Query

A method:

```java
Flux<Customer> findByTenantIdAndStatus(
    String tenantId,
    String status
);
```

can emit 0, 1, or many customers. Because `Flux` is a stream, the subscriber can receive items incrementally according to emission timing and demand; do not assume all documents are already loaded when the `Flux` variable is created.

Example mapping each customer to its code:

```java
Flux<String> codes = repository
    .findByTenantIdAndStatus("tenant-a", "ACTIVE")
    .map(Customer::getCustomerCode);
```

`map` runs **for each `onNext`**, without issuing a new query per item. If the source emits nothing, the function inside `map` is never called.

### 6.1. Without `ORDER BY`, Ordering Is Not Guaranteed

A `Flux` of SQL++ results does not automatically emit in ID order, write order, or index order unless the statement has `ORDER BY`. If the UI needs customers sorted by code ascending, sort at the query layer using an API supported by your version and an appropriate index.

```text
WHERE tenant_id = ?
  AND status = ?
ORDER BY customer_code ASC
LIMIT 20
```

Calling Reactor's `sort(...)` may have to collect many elements before emitting, and is not an equivalent substitute for `ORDER BY` executed inside Couchbase with an index.

### 6.2. A Finite Stream Can Still Have Too Many Results

`Flux<Customer>` represents multiple documents; it **does not** enforce a safe upper bound automatically. If a query matches hundreds of thousands of documents, design backend pagination or limits to avoid network, memory, and query-time pressure.

## 7. Using Hooks to Observe the Publisher Lifecycle

Reactor provides operators to observe subscription, items, termination, and cancellation:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<Customer> observed = repository
    .findByTenantIdAndStatus("tenant-a", "ACTIVE")
    .doOnSubscribe(sub -> logger.debug("subscribed"))
    .doOnRequest(n -> logger.debug("requested {}", n))
    .doOnNext(c -> logger.debug("received customer"))
    .doOnComplete(() -> logger.debug("completed"))
    .doOnError(error -> logger.warn("query failed", error))
    .doFinally(signal -> logger.debug("final signal {}", signal));
```

`logger` is an application-provided logger; the snippet illustrates hook placement, not a standalone Java file. Do not log full customer contents or sensitive parameters by default.

| Hook | When does it run? | What not to infer |
| --- | --- | --- |
| `doOnSubscribe` | When a subscription reaches this pipeline segment | That the database operation has finished. |
| `doOnRequest` | Downstream sends demand | That the server scans only the exact requested count. |
| `doOnNext` | An item is emitted | That the pipeline has completed successfully. |
| `doOnComplete` | `Flux` completes normally | That at least one item was returned. |
| `doOnError` | An error occurs at the corresponding segment | That the error was handled or retried automatically. |
| `doFinally` | Pipeline terminates via complete/error/cancel | That Couchbase mutations committed or rolled back. |

### 7.1. `Mono.doOnSuccess` Can Receive `null`

For `Mono`, `doOnSuccess` is invoked upon **successful** completion, including empty completion. When empty, the consumer receives `null` as a notification of **no emitted value**, rather than an `onNext(null)`.

```java
Mono<Customer> lookedUp = repository.findById(id)
    .doOnSuccess(customer -> {
        if (customer == null) {
            logger.debug("lookup completed empty");
        } else {
            logger.debug("lookup completed with customer");
        }
    });
```

If you only want to observe an actually emitted entity, use `doOnNext`. If you want to observe every termination, use `doFinally` and inspect its signal type.

### 7.2. `doOnNext` and `doOnError` Should Not Hold Critical Business Side Effects

`doOn...` hooks are suited for observability, metrics, and controlled logging. Do not use them as the sole source of truth for payment transactions, mandatory audits, or other write operations requiring correctness guarantees.

Because a publisher can be re-subscribed, retried, or cancelled, side effects inside `doOnNext` may trigger multiple times or fewer times than business rules require. When you need to write data, use a composed operation via `flatMap`/`then` with idempotency and outcome verification.

## 8. Cold Publishers, Hot Publishers, and `defer`

### 8.1. Cold Publishers: Work Typically Starts per Subscription

With a pure Reactor source:

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger count = new AtomicInteger();

Mono<Integer> cold = Mono.fromSupplier(count::incrementAndGet);
```

Each subscription to `cold` invokes the supplier once (unless altered by cache/share operators or other mechanisms). With a typical reactive repository read/write publisher, multiple subscriptions **can** trigger multiple executions of the corresponding operation. Verify the exact semantics of the API and operator chain.

### 8.2. `Mono.just` Evaluates Its Argument Eagerly at Creation

Compare:

```java
Mono<Integer> eager = Mono.just(counter.incrementAndGet());

Mono<Integer> lazy = Mono.fromSupplier(counter::incrementAndGet);
```

In `eager`, `counter.incrementAndGet()` is **called immediately** when building the publisher. In `lazy`, the supplier runs on subscription. This contradicts claims like "every line creating a Mono only executes on subscribe."

An explicit way to defer **creating a publisher from another call** is `Mono.defer`:

```java
Mono<Customer> deferred = Mono.defer(
    () -> repository.findById(id)
);
```

`defer` invokes the supplier for each subscription, creating a fresh publisher each time. This is useful when you need to control when arguments are evaluated, read context, or build a query at subscription time; you do not always need to wrap every repository call in `defer`.

### 8.3. Hot Publishers and `cache`

A hot publisher can emit signals independently of individual subscribers, and late subscribers may miss earlier signals. Operators like `cache` can cause subsequent subscriptions to **reuse** signals already emitted by an upstream publisher instead of re-running the entire source:

```java
Mono<Customer> cached = repository.findById(id).cache();
```

`cache()` can also retain empty results or error signals depending on operator semantics. Do not use it as a distributed cache or a mechanism to guarantee exactly-once writes. In particular, never use `cache()` to "fix" a write flow that might repeat due to retries or multiple requests: a stale cached result may fail to reflect updated documents, TTL, or new CAS values.

## 9. Multiple Subscriptions and the Risk of Duplicate Writes

Consider a save-document publisher:

```java
Mono<Customer> saveOperation = repository.save(customer);
```

If the same publisher is subscribed to twice:

```java
saveOperation.subscribe();
saveOperation.subscribe();
```

then with a typical cold source, two subscriptions **can trigger two writes**. The exact effect depends on the repository implementation, insert vs. upsert mode, CAS, shared mutable objects, and document state at execution time. Never treat two subscriptions as a single write operation.

This is especially dangerous for:

- Insert-only operations or operations generating a new ID each time.
- Read-modify-write increments to points or balances.
- Sending notifications or audits inside a pipeline.
- Triggering a background job after a controller returns a publisher.
- Adding `retry` without idempotency.

### 9.1. A Common Anti-Pattern in Services

```java
// Do not do this in a WebFlux service.
public Mono<Customer> create(Customer customer) {
    Mono<Customer> operation = repository.save(customer);
    operation.subscribe();     // First subscription.
    return operation;          // Controller may subscribe a second time.
}
```

The issue is that the service both subscribes itself and hands the publisher back to the caller. This can cause duplicate writes, races, or diverging outcomes.

Proper approach:

```java
public Mono<Customer> create(Customer customer) {
    return repository.save(customer);
}
```

The HTTP orchestrator or managed job runner controls the subscription and tracks the outcome. If business logic must write once before returning a response, compose the steps in **a single pipeline** and confirm via the completion signal.

### 9.2. Background Tasks Also Need a Lifecycle Owner

This does not mean `subscribe()` is forbidden everywhere in an application. A component explicitly running background jobs can subscribe with:

- A clear owner (scheduler/job service).
- Managed `Disposable` tied to shutdown lifecycle.
- Error callbacks and metrics.
- Limits on retries, concurrency, and duration.
- Verification of mutation outcomes.

However, inside services called by WebFlux, "fire-and-forget via `subscribe()` and return immediately" usually loses error reporting and breaks correlation with the originating request.

## 10. When Does the Subscriber Actually Come from WebFlux?

A WebFlux controller can **return the publisher**:

```java
package example.crm;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerRepository repository;

    public CustomerController(CustomerRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<Customer>> findById(
            @PathVariable String id) {

        return repository.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

Here WebFlux takes responsibility for subscribing to the publisher during response handling; the controller does not need to call `block()` or `subscribe()`. If the document does not exist, the source `Mono` is empty and `defaultIfEmpty` supplies a 404 response.

**Security note:** The illustrative endpoint does not enforce tenant authorization. In a real application, extract the tenant from the authenticated context, verify the retrieved document, and avoid returning entities containing unnecessary internal fields.

### 10.1. Client Disconnects and Cancellation

When a client aborts a request or closes the connection, downstream may cancel the subscription. However:

- A Query Service read may already have been sent and consumed resources.
- A write command may already have completed in Couchbase before the subscriber disconnected.
- Cancellation **does not roll back by default** any mutation or transaction.
- Failure of an HTTP response to reach the client **does not prove the operation did not occur**.

For critical writes, design idempotency keys, job states, or business-level confirmation and retry mechanisms. Never rely solely on whether the HTTP client received a completion signal to deduce mutation state.

## 11. Composing Multiple Operations: `map`, `flatMap`, `then`

### 11.1. `map` Is for Synchronous Transformations

```java
Mono<String> code = repository.findById(id)
    .map(Customer::getCustomerCode);
```

`map` only runs when the source emits an item. If the source is empty, the `code` pipeline is also empty.

### 11.2. `flatMap` When the Next Step Returns a Publisher

```java
Mono<Customer> saved = repository.findById(id)
    .switchIfEmpty(Mono.error(
        new java.util.NoSuchElementException("Not found")
    ))
    .flatMap(customer -> repository.save(customer));
```

This illustrates **type composition**; when modifying a document, deliberately update properties and account for CAS before calling `save`. `flatMap` flattens the pipeline so the subscriber receives the result of `save`'s publisher rather than a `Mono<Mono<Customer>>`.

### 11.3. `then` Waits for Completion Without Keeping the Value

```java
Mono<Void> deleted = repository.deleteById(id).then();
```

`then()` turns the result into a publisher focused purely on completion; if the delete operation emits an error, that error still propagates. Do not use `then()` to assert that a nonexistent document was deleted if `deleteById`'s contract does not guarantee that behavior.

A two-step chain:

```java
Mono<Customer> savedThenRead = repository.save(customer)
    .flatMap(saved -> repository.findById(saved.getId()));
```

enforces the order **save completes before reading by ID** within the pipeline. It **does not** create a transaction or guarantee that a SQL++ field query sees that write if the index has not updated yet.

### 11.4. The `zip` Trap with Empty Publishers

`Mono.zip(a, b)` requires an item from every source to build a tuple. If one source completes empty, the zipped result can be empty; in some situations, not every inner source may be subscribed to or completed as the author expected.

Therefore, do not use `zip` to force **two payloadless mutations** to run to completion. When you need to "wait for both to finish," choose a completion-oriented operator and check ordering/concurrency, keeping in mind that Reactor operators still **do not** replace Couchbase transactions when multi-document atomicity is required.

## 12. Backpressure and `request(n)`

Reactive Streams allows a subscriber to signal demand via `request(n)`. A subscriber wanting only one item can request one first, then request more when ready. This helps with long pipelines and demand-aware sources.

`StepVerifier` example on a pure Reactor source:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.just(1, 2, 3), 0)
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(2)
    .expectNext(2, 3)
    .verifyComplete();
```

The test starts with zero demand, then requests 1 and 2 elements. This tests **Reactive Streams semantics**, not proof that Couchbase read only one or two documents from the corresponding index.

### 12.1. Backpressure Does Not Mean SQL++ `LIMIT`

```java
Flux<Customer> preview = repository
    .findByTenantIdAndStatus("tenant-a", "ACTIVE")
    .take(10);
```

`take(10)` caps downstream delivery at 10 items and can cancel upstream. However, the Query Service may already have planned or started executing a large query; Reactor backpressure **does not automatically append `LIMIT 10`** to SQL++.

If the requirement is "fetch the 10 newest documents," you need:

```text
WHERE tenant_id = ?
  AND status = "ACTIVE"
ORDER BY created_at DESC, customer_code ASC
LIMIT 10
```

and a suitable index; only then consume the results with `Flux`. Whether `Top10`/`Pageable` can be expressed in a reactive repository must be verified against your Spring Data Couchbase version.

### 12.2. Operators That Can Accumulate Memory

```java
Mono<java.util.List<Customer>> all = repository
    .findByTenantIdAndStatus("tenant-a", "ACTIVE")
    .collectList();
```

`collectList()` must buffer every item before emitting a single list. On large queries, it can create memory pressure similar to loading an unbounded `List` in synchronous code. Operators like `buffer`, `sort`, and `groupBy` must also be evaluated for buffering and concurrency behavior.

Do not repeat the slogan "Flux is always streaming, so memory is near zero" if the pipeline still contains large buffering operators.

## 13. Concurrency and Result Ordering

Given a stream of IDs:

```java
Flux<String> ids = Flux.just("c01", "c02", "c03");

Flux<Customer> customers = ids.flatMap(
    repository::findById,
    4
);
```

The argument `4` caps how many inner publishers `flatMap` may process concurrently per Reactor's API. Results **may not preserve input order** because the request for `c03` can finish before `c01`.

When input order must be preserved:

```java
Flux<Customer> sequential = ids.concatMap(repository::findById);
```

`concatMap` executes inner publishers sequentially one after another; `flatMapSequential` can subscribe to multiple inner publishers eagerly while keeping source emission order. In return, preserving order can increase wait time or buffering. Choose based on business requirements and Couchbase capacity.

### 13.1. Do Not Enable Unbounded High Concurrency

For a job processing thousands of documents, `flatMap(repo::save)` without concurrency control can cause heavy load, CAS conflicts, or network saturation. Set a reasoned concurrency limit, control retries, and monitor latency/indexes; reactive does not give the cluster infinite capacity.

### 13.2. Ordering Within a Pipeline Does Not Make Multi-Document Writes Atomic

`concatMap` ensures steps in a pipeline execute sequentially. It does not turn a group of writes into a transaction; if the third step fails, the first two may already have committed. If the business requires all-or-nothing semantics, use the transaction API supported by your exact Couchbase SDK/Spring Data version.

## 14. How Do Errors, Timeouts, and Retries Affect the Lifecycle?

### 14.1. Distinguish Missing Data from Query Errors

```java
Mono<Customer> result = repository.findById(id)
    .switchIfEmpty(Mono.error(
        new java.util.NoSuchElementException("Not found")
    ));
```

`switchIfEmpty` only runs when the source **completes empty**. On timeout, permission, index, CAS, or network errors, the signal is `onError` and must be handled according to error classification.

Anti-pattern:

```java
// Do not do this when database errors must be surfaced.
Flux<Customer> data = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .onErrorResume(error -> Flux.empty());
```

This turns a database outage into a "no data" response.

### 14.2. `timeout` May Not Stop an Already-Sent Mutation

```java
import java.time.Duration;

Mono<Customer> attempted = repository.save(customer)
    .timeout(Duration.ofSeconds(3));
```

If the pipeline receives no signal within the deadline, `timeout` emits a timeout error downstream and can cancel the upstream subscription. However, **the write may already have been processed by Couchbase**, even if the response to the client was delayed or lost. Never use a timeout error as proof that the document was not written.

### 14.3. Retries Are Typically New Subscriptions

```java
Mono<Customer> retried = repository.findById(id)
    .retry(2);
```

When an error matches the operator, retry re-subscribes upstream. With cold sources, that can restart the I/O work. The snippet above illustrates syntax, **not a production retry policy**: it lacks error classification, backoff, and may retry non-transient errors.

For mutations, blind retries risk:

- Sending a second write when the first write succeeded but its response timed out.
- Causing CAS conflicts or overwriting newer data.
- Triggering duplicate notifications/events if side-effect steps repeat.
- Skewing audit write counts.

Only retry genuinely transient errors per verified SDK/operation behavior and **with an idempotency strategy in place**. Re-read final state when needed instead of blindly re-sending stale objects endlessly.

### 14.4. `onErrorResume` Is Not a Catch-All Recovery Mechanism

You can use `onErrorResume` to map a known error type to a valid fallback response, but distinguish errors clearly and let unexpected failures propagate. Do not append `onErrorResume(e -> Mono.empty())` at the end of every pipeline just to "keep the system from throwing errors."

## 15. Cancellation: Subscriber Cancellation Does Not Mean Rollback

When a subscriber calls `cancel()`, upstream may stop emitting items or cancel a pending request. However, Couchbase may already have received the command or even committed the mutation.

Consider this timeline:

```text
T0: WebFlux subscribed to repository.save(customer)
T1: SDK sent mutation to Couchbase
T2: Client closed connection / downstream cancelled
T3: Server may already have written successfully
T4: Client receives no response
```

The accurate conclusion is: **the client does not know the final state for certain**, neither "write failed" nor "write definitely succeeded."

### 15.1. Distinguish Cancel from Error

`doFinally` can observe terminal signals such as `CANCEL`, `ON_ERROR`, or `ON_COMPLETE` at that pipeline location. However, `CANCEL` only reflects the publisher lifecycle at the observation point; it does not directly measure the Couchbase server outcome.

For high-impact operations, use idempotency mechanisms, deterministic document IDs, CAS/transactions when needed, and a final-state lookup API. A system cannot achieve exactly-once guarantees using a single Reactor operator.

### 15.2. Resources Must Be Managed by Lifecycle

Long-running pipelines, multi-item streams, and external sources can hold resources. For sources requiring explicit resource management, Reactor provides patterns like `usingWhen`; however, do not wrap every Spring Data repository call in manual connection management when the SDK already manages connection resources.

A job/scheduler layer that subscribes proactively should track its `Disposable` and stop cleanly on application shutdown. With WebFlux, the framework generally manages the HTTP response subscription.

## 16. Reactor Context and Per-Request Information

In reactive code, a pipeline can hop across multiple threads or schedulers, so **plain `ThreadLocal`** is not a reliable way to carry tenant IDs, trace IDs, or security context end to end.

Reactor provides **`Context`** attached to a subscription, allowing values to be read without threading them through every method parameter. Pure Reactor example:

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> tenantName = Mono.deferContextual(view ->
    Mono.just(view.get("tenantId"))
);

Mono<String> result = tenantName
    .contextWrite(Context.of("tenantId", "tenant-a"));
```

When `result` is subscribed to, `deferContextual` reads the value of key `tenantId` from the Context. This is not guidance to put arbitrary **access permissions** from user input into Context. The tenant must be authenticated/authorized at the security layer, and every query must enforce tenant constraints per server-side policy.

### 16.1. Context Is Not an Automatic Transaction

Context can carry correlation IDs and controlled authorization metadata. However, it does not automatically inject tenant filters into every query, manage sessions on its own, or turn two publishers into a transaction. When using reactive security or transaction integration, rely on official framework mechanisms supported by your version.

## 17. `subscribeOn`, `publishOn`, and Blocking Issues

Reactor provides scheduling operators:

- `subscribeOn` affects the subscription/upstream execution context based on pipeline structure.
- `publishOn` switches the downstream processing context after that operator.
- Schedulers do not determine whether a Couchbase query has an index or whether a mutation uses CAS.

**Do not wrap an already non-blocking reactive repository in `boundedElastic()` just to "make it more reactive."** The SDK and Spring Data already handle I/O asynchronously; changing schedulers does not inherently speed up queries.

If you must integrate a **blocking** library without a reactive API, you can isolate the blocking work like this:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> legacy = Mono.fromCallable(
        () -> legacyBlockingClient.readValue()
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`legacyBlockingClient` is an illustrative object; the example shows offloading a blocking call onto a scheduler designed for blocking work. You must still set load limits and consider migrating to a true non-blocking API if available.

### 17.1. Why Is `block()` a Trap in WebFlux?

`block()` waits for a result by blocking the calling thread. Used on request-handling event-loop threads, it can destroy concurrent connection throughput, trigger thread errors, or cause deadlocks depending on usage.

In controlled synchronous tests, `block()` can be useful. In reactive controllers and services, **return the publisher** and let the framework subscribe and write the response.

## 18. Read After Write: Distinguishing Lifecycle from Consistency

A pipeline:

```java
Mono<Customer> roundTrip = repository.save(customer)
    .flatMap(saved -> repository.findById(saved.getId()));
```

ensures the signal order **save succeeds before invoking findById** along the non-error path of the pipeline. However, that does not mean every field-based query sees the document immediately.

Example:

```text
save(customer)                          -> KV mutation succeeds
findById(saved.id)                      -> KV read by document ID
findByTenantIdAndStatus(...)            -> SQL++ via Query Service/index
```

The SQL++ query may not see the new document yet because the index has not updated under normal scan consistency. When immediate read-after-write by field is needed, evaluate a scan consistency such as the equivalent of `REQUEST_PLUS` if supported by your SDK/Spring Data version, or design the flow to read by ID.

**Do not confuse:** "The publisher was never subscribed to" and "the SQL++ index has not caught up yet" can both yield no results, yet their causes and fixes are completely different.

### 18.1. Indexes for Reactive Queries

Suppose the entity has discriminator `_class` and the query filters on tenant/status; an illustrative index is:

```sql
CREATE INDEX ix_customer_type_tenant_status
ON `app`.`crm`.`customers`(
    `_class`,
    `tenant_id`,
    `status`
);
```

This index is only a starting point. In practice, the query creator may generate a different discriminator/alias/projection or be configured without a discriminator; capture the actual SQL++ and run `EXPLAIN`:

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = "tenant-a"
  AND c.`status` = "ACTIVE";
```

Without a good index, a non-blocking pipeline can still wait while the Query Service scans a huge number of documents.

## 19. TTL, CAS, and Transactions in the Reactive Lifecycle

### 19.1. TTL: Empty Completion Is Not Necessarily a Subscription Bug

A document that expires by TTL may no longer be found on a later subscription. Two subscriptions to the same `findById` at different times can observe different outcomes if the document expires in between.

Conversely, if a publisher is wrapped with `cache()` and retains an old result, subscribers can receive a cached entity even after the document no longer exists. Always distinguish Reactor-layer caching from the actual state in Couchbase.

### 19.2. CAS: Optimistic Locking Does Not Disappear with `Mono`

Two pipelines can read the same document at an older version/CAS. On write, optimistic locking (for example `@Version` on the entity, depending on version support) can reject one operation due to a conflict.

```text
Request A: read customer with CAS V1
Request B: read customer with CAS V1
Request A: save -> success, CAS changes
Request B: save with stale CAS -> conflict
```

`flatMap` only enforces ordering within **one** pipeline; it does not lock the document across concurrent requests. When handling CAS conflicts, define business rules for controlled re-reads/recomputations and bounded retries; do not endlessly resend the stale object.

### 19.3. Transactions: Multiple Publishers Do Not Equal One Transaction

`Mono.when(saveA, saveB)` or `saveA.then(saveB)` only coordinates signals. There is no all-or-nothing guarantee if one operation succeeds and the other fails.

If business logic needs atomic changes across multiple documents, use the transaction API supported by your current Couchbase SDK and Spring Data Couchbase versions. Verify how transaction context attaches in a reactive pipeline, which operations are supported, and how errors/rollbacks behave in practice. Do not simply add `@Transactional` and assume every SDK/reactive path joins the same transaction.

## 20. Testing Lifecycle Behavior with `StepVerifier`

`reactor-test` provides `StepVerifier` to verify that a publisher emits the expected signals. Unlike a typical synchronous Java unit test, you assert **emission and termination events**, not just an immediate return value.

### 20.1. Testing `Mono` with Value, Empty, and Error

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class MonoSignalTest {

    @Test
    void emitsOneThenCompletes() {
        StepVerifier.create(Mono.just("C001"))
            .expectNext("C001")
            .verifyComplete();
    }

    @Test
    void completesEmpty() {
        StepVerifier.create(Mono.<String>empty())
            .verifyComplete();
    }

    @Test
    void signalsFailure() {
        StepVerifier.create(Mono.<String>error(
                new IllegalStateException("example")
            ))
            .expectError(IllegalStateException.class)
            .verify();
    }
}
```

These tests do not require Couchbase; they verify core Reactor semantics.

### 20.2. Testing Deferral and Subscription Count

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class SubscriptionLifecycleTest {

    @Test
    void coldSupplierRunsForEachSubscription() {
        AtomicInteger calls = new AtomicInteger();

        Mono<Integer> source = Mono.fromSupplier(
            calls::incrementAndGet
        );

        assertThat(calls).hasValue(0);

        StepVerifier.create(source)
            .expectNext(1)
            .verifyComplete();

        StepVerifier.create(source)
            .expectNext(2)
            .verifyComplete();

        assertThat(calls).hasValue(2);
    }
}
```

This test shows that **assembly does not run the supplier**, while two subscriptions execute the supplier twice. Do not copy that exact expectation blindly to hot/cached publishers or every Couchbase implementation; if a use case depends on exact mutation counts, run integration tests against the real repository version.

### 20.3. Testing Cancellation

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.<String>never())
    .thenCancel()
    .verify();
```

`Flux.never()` emits no items and never completes on its own. The test explicitly cancels and verifies signal control; it **does not** simulate Couchbase rolling back a mutation.

### 20.4. Integration Testing with Reactive Couchbase

Suppose a test collection contains document `customer::tenant-a::C001`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class CustomerRepositoryIT {

    @Autowired
    CustomerRepository repository;

    @Test
    void findByIdEmitsCorrectCustomer() {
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

    @Test
    void missingIdCompletesEmpty() {
        StepVerifier.create(
                repository.findById("customer::tenant-a::MISSING")
            )
            .verifyComplete();
    }
}
```

This is a **test skeleton**; it only runs once the application has test dependencies, a Couchbase test cluster, proper mappings, and fixtures. Use a dedicated test bucket/scope/collection; never create or delete real customer data.

### 20.5. Field Query Tests Must Account for Index Lag

If a test seeds a document via key-value and immediately invokes `findByTenantIdAndStatus(...)`, the SQL++ query may not see the mutation yet. Configure scan consistency or conditional waiting with a timeout supported by your version; do not use a fixed `Thread.sleep(1000)` and blame Reactor for every failure.

## 21. Operational Issues and Diagnostics Table

| Symptom | Causes to check | Remediation |
| --- | --- | --- |
| `save` called but document does not appear | Publisher not subscribed/consumed; or query index has not seen the write | Check subscription owner, mutation outcome, KV read, scan consistency. |
| A document is written twice | Two subscriptions, retry, repeated side effect | Return publisher once, manage jobs, enforce idempotency and CAS. |
| `findById` returns empty | Missing ID, expired TTL, wrong namespace | Distinguish empty from `onError`; check ID/TTL/collection. |
| HTTP 404 during database outage | `onErrorResume(... -> Mono.empty())` | Do not swallow system errors; classify errors properly. |
| Field query is empty while KV has data | Index lag, discriminator, mapping, namespace | Inspect actual SQL++, indexes, and consistency. |
| Flux consumes 10 items yet query is slow | `take(10)` is not SQL++ `LIMIT 10` | Limit server-side, add sorting/index. |
| Data emitted out of order | `flatMap` concurrent execution or SQL++ lacks `ORDER BY` | Use `concatMap` when processing order matters; sort at Query Service. |
| Job hangs or RAM spikes | Large `collectList`/`buffer`, slow upstream, blocked event loop | Bound data, monitor demand/concurrency, eliminate blocking. |
| Timeout yet document was created | Write completed after/beyond subscriber deadline | Check state/idempotency before retrying. |
| Client cancels yet data changed | Cancel does not roll back mutations | Design state machines/transactions/idempotency per business rules. |
| `Mono.zip` behaves unexpectedly | One source empty or wrong publisher coordination | Pick the right operator for values vs. completion. |
| CAS conflict on save | Two requests read the same document version | Define optimistic locking policy and controlled re-reads. |
| Flaky tests | Index lag, shared fixtures, TTL, multiple subscriptions | Isolate fixtures, wait conditionally, measure signals and query options. |

## 22. Practice Exercises

### Exercise A — Assembly or Execution?

```java
Mono<Customer> saved = repository.save(customer);
return saved;
```

Question: Upon returning, can you assert that the document has finished being written?

**Answer:** No. In a standard reactive flow, the operation must be subscribed to and complete successfully; returning only hands off the publisher. Rely on completion signals/outcomes, not on the fact that the `Mono` object was created.

### Exercise B — Two Subscriptions

A service calls `saveOperation.subscribe()` and also returns `saveOperation` to the controller. What is the risk?

**Answer:** There can be two subscriptions and two executions of the operation if the source is cold. Errors, cancellation, and lifecycle become hard to track; return the publisher without subscribing inside the service.

### Exercise C — Empty or Error?

A `Mono<Customer>` completes without emitting an item. Can you conclude that Couchbase lost connectivity?

**Answer:** No. Empty is a successful completion without a value; connectivity errors must be observed on `onError`. If application code converts all errors into empty, the code itself erased that distinction.

### Exercise D — Cancellation

A client closes the connection while a customer write request is in flight. Can you treat the document as definitely not created?

**Answer:** No. The mutation may already have reached or completed on the server. You need idempotency keys, CAS, or a business final-state check API; cancellation does not mean rollback.

### Exercise E — `Flux.take(20)`

A query returns many customers and downstream chains `.take(20)`. Does this replace `LIMIT 20` in SQL++?

**Answer:** No. `take` limits signals delivered to the subscriber; to reduce Query Service load, verify a query-side limit and index.

### Exercise F — Chaining Operations

`Mono<Customer>` has `.map(customer -> repository.save(customer))` applied; what type does it produce?

**Answer:** A `Mono<Mono<Customer>>` because the callback returns another publisher. Use `flatMap` if the goal is to flatten the save signals into the same pipeline.

### Exercise G — Reactive Context

Can you take a tenant from a query parameter, put it in `Context`, and treat the tenant as authenticated?

**Answer:** No. Context is a mechanism for propagating data along a subscription, not authentication or authorization. The tenant must come from a server-authenticated source, and every query must enforce tenant isolation.

### Exercise H — Write Then Query

`save` completes and `findById` sees the document, yet `findByTenantIdAndStatus` does not see it yet. Is the bug in Reactor?

**Answer:** Not enough evidence. KV and SQL++ paths use different indexing/consistency mechanisms. Check JSON fields, discriminator, namespace, and query scan consistency.

### Production Readiness Checklist for Reactive Pipelines

| Question | What to verify |
| --- | --- |
| Who owns the subscription? | WebFlux controller/job service with a clear lifecycle; no fire-and-forget in services. |
| Does anything run before subscribe? | Distinguish assembly from eager Java code or `Mono.just`. |
| Can it re-subscribe or retry? | Mutations have idempotency/CAS and proper outcome handling. |
| Are empty and error separated? | Do not swallow timeouts, index, or permission failures as empty results. |
| Is `block()` used in reactive requests? | Avoid blocking the event loop; isolate necessary blocking APIs. |
| Are `map` and `flatMap` typed properly? | No nested publishers or abandoned inner publishers. |
| Are `doOn...` used only for observation, not transactions? | Business side effects are composed with clear outcomes. |
| Is cancellation impact understood? | Do not assume client disconnects roll back mutations. |
| Are `take`/backpressure confused with SQL++ `LIMIT`? | Verify query-side limits, sorts, indexes, and `EXPLAIN`. |
| Does Flux use unbounded `collectList`/`buffer`? | Ensure bounded data and memory usage. |
| Does `flatMap` have appropriate concurrency? | Control load and preserve order when required. |
| Are tenant/context values authenticated? | Never rely on self-declared client context. |
| Do field queries have the right index and consistency? | Distinguish query lag from an unsubscribed publisher. |
| Are CAS/TTL/transactions tested? | Ensure conflicts, expirations, and multi-op flows behave properly. |
| Do tests verify signals? | `StepVerifier`, empty/error/cancel tests, Couchbase integration tests. |

## 23. Summary

**`Mono` represents at most one result, `Flux` represents many results; both emit signals according to the subscription lifecycle.** For typical reactive Couchbase access, building a pipeline does not mean the query has completed. Subscription ownership must be explicit: services should **return publishers**, while WebFlux or a managed job consumes them and tracks outcomes.

Critical pitfalls include **duplicate subscriptions re-running mutations**, **swallowing errors as empty**, **blocking threads with `block()`**, **treating `take(n)` as `LIMIT n`**, **assuming cancel rolls back writes**, and **confusing pipeline ordering with transactions or index consistency**. Sound design pairs Reactor signals with real Couchbase KV/SQL++ semantics, document mapping, scopes/collections, indexes, TTL, CAS, and transactions. The goal is data access that is **accurate, verifiable in outcome, resilient under load, and easy to diagnose**, rather than merely adopting reactive return types.

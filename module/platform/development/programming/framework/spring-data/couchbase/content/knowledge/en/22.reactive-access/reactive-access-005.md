# Coordinating Multiple Operations with flatMap or concatMap

In **SPRING_DATA_COUCHBASE**, a single read or write operation is typically represented by `Mono<Customer>`, while querying multiple documents returns `Flux<Customer>`. In the service layer, business logic rarely involves just one operation: you may need to **read customer → verify tenant → update points → save**, or **read a list of IDs → call Couchbase for each ID → aggregate results**, or **process events in strict sequence**. This is where Reactor operators such as **`flatMap`**, **`concatMap`**, and **`flatMapSequential`** become essential.

All three operators transform each input element into another publisher, yet they **differ in concurrency, output emission order, and resource characteristics**. Using `flatMap` on a sequence of events that must run serially can deliver out-of-order results and trigger CAS conflicts on the same document. Conversely, using `concatMap` for thousands of independent reads misses the ability to serve many concurrent I/O requests in a controlled way.

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer in Spring Data using document mapping, repositories, `CouchbaseTemplate`/`ReactiveCouchbaseTemplate`, and SQL++. Examples tie into buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to clearly separate **ordering inside a Reactor pipeline** from **Couchbase correctness and consistency guarantees**.

> **Core rule:** Use `Mono.flatMap` to chain an asynchronous step after a value-producing step; use `Flux.flatMap` for multiple **independent** operations that can run concurrently; use `Flux.concatMap` when operations must execute **in order without overlapping**. When you want concurrency while emitting results in input order, consider `flatMapSequential`. None of these operators automatically create a multi-document transaction.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish `map`, `Mono.flatMap`, `Mono.flatMapMany`, `Flux.flatMap`, `Flux.concatMap`, and `Flux.flatMapSequential`.
2. Identify differences between **subscription order**, **I/O completion order**, and **`onNext` emission order**.
3. Use `flatMap` to coordinate **read → validate → save** with `ReactiveCouchbaseRepository`.
4. Use `Flux.flatMap`'s concurrency parameter to bound simultaneous in-flight Couchbase operations.
5. Choose `concatMap` when events affecting the same document or business sequence must execute serially.
6. Understand the trade-off of `flatMapSequential`: inner publishers can run concurrently, while results may be buffered to emit in source order.
7. Handle missing documents, connection errors, CAS conflicts, timeouts, and per-item errors without converting failures into "no data."
8. Avoid confusing Reactor backpressure and `take(n)` with SQL++ `LIMIT` or query cost control.
9. Recognize when idempotency, optimistic locking/CAS, or transactions are needed rather than just swapping operators.
10. Write `StepVerifier` and integration tests verifying ordering, concurrency, mutation outcomes, index consistency, and real data.

## 2. Intuitive Model: One Input, One Inner Publisher

Suppose you have three document IDs:

```text
c01 → c02 → c03
```

For each ID, `repository.findById(id)` returns a `Mono<Customer>`. Thus the mapper does not return `Customer` immediately, but rather **a reactive unit of work** to fetch the customer.

```java
Flux<String> ids = Flux.just("c01", "c02", "c03");

Flux<Customer> customers = ids.flatMap(repository::findById);
```

If I/O for `c03` finishes before `c01`, `flatMap` can emit `c03` first. That is completely valid: **`flatMap` prioritizes emitting ready data and does not promise to preserve input order**.

```mermaid
flowchart LR
    A["ID c01"] --> B["findById(c01): Mono"]
    C["ID c02"] --> D["findById(c02): Mono"]
    E["ID c03"] --> F["findById(c03): Mono"]
    B --> G["Merge results"]
    D --> G
    F --> G
    G --> H["Flux<Customer>"]
```

How results are "merged" at the final step is what separates the three operators:

| Operator | Inner publishers | Output order | Best fit |
| --- | --- | --- | --- |
| `Flux.flatMap` | Can subscribe/run concurrently | May **differ from input order** | Independent reads, I/O fan-out, throughput. |
| `Flux.concatMap` | Processes inners sequentially, waiting for previous to finish | Preserves source order | Ordered event sequences. |
| `Flux.flatMapSequential` | Can subscribe multiple inners concurrently | **Emits results in input order** | Independent concurrent I/O when API requires ordered output. |
| `Mono.flatMap` | At most one value from source Mono; chains to another Mono | No multi-element reordering issue | Read → validate → save. |

**Note:** For `Flux` where each inner publisher can emit **multiple** items, ordering also applies across sub-streams. `concatMap` drains each inner completely before moving to the next; `flatMap` can interleave items from inners; `flatMapSequential` keeps inner sequence positions but may buffer items from inners that finish early.

## 3. Couchbase Data Model Used Throughout

Suppose the CRM app uses bucket `app`, scope `crm`, collection `customers`. A document:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "status": "ACTIVE",
  "loyalty_points": 120,
  "display_name": "Lan Anh"
}
```

Couchbase also has a separate **document ID**, such as `customer::tenant-a::C001`. Entity:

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

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Field("display_name")
    private String displayName;

    @Version
    private Long version;

    protected Customer() {
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Integer getLoyaltyPoints() { return loyaltyPoints; }

    public void setLoyaltyPoints(Integer points) {
        this.loyaltyPoints = points;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    // Business constructors and other accessors omitted.
}
```

`@Field` specifies mapped JSON names, whereas repository methods use **Java properties** such as `tenantId` and `loyaltyPoints`. `@Id` is the document key; `@Version` relates to optimistic locking/CAS per the running Spring Data Couchbase version, not automatically a JSON field named `version`.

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

Examples assume connectivity, credentials, bucket/scope/collection, and converters are configured. Most `findById`/`save`/`delete` operations by ID use the key-value path; field queries such as `findByTenantIdAndStatus` typically run via SQL++ through the Query Service and secondary indexes.

## 4. First: `map` Is Not `flatMap`

`map` transforms **a value synchronously**:

```java
Mono<String> idMono = repository.findById(id)
    .map(Customer::getId);
```

`Customer::getId` returns `String` immediately, so the result is `Mono<String>`.

However, if the mapper **returns another publisher**:

```java
Mono<Mono<Customer>> nested = repository.findById(id)
    .map(repository::save);
```

then `map` does not subscribe to the inner publisher. The result is `Mono<Mono<Customer>>`; the outer stream can complete by **emitting the inner publisher object**, leaving the save unconsumed.

Proper chaining of an asynchronous operation:

```java
Mono<Customer> saved = repository.findById(id)
    .flatMap(repository::save);
```

This snippet only shows the type difference; **it modifies no fields and performs no authorization check**. Do not use it as complete update code.

| Mapper return signature | Operator to consider | Result type |
| --- | --- | --- |
| `Customer → String` | `map` | `Mono<String>` |
| `Customer → Mono<Customer>` | `Mono.flatMap` | `Mono<Customer>` |
| `Customer → Flux<Order>` | `Mono.flatMapMany` | `Flux<Order>` |
| `String ID → Mono<Customer>` over `Flux<String>` | `Flux.flatMap`/`concatMap` | `Flux<Customer>` |
| `Customer → Mono<Void>` | `flatMap` combined with `then` if only completion matters | Depends on result contract |

**Question to ask before choosing:** "Does the next function return a Java value immediately or a `Publisher`?" If it returns a publisher, you need a publisher-flattening operator, not just `map`.

## 5. `Mono.flatMap`: Read → Validate → Write

Suppose staff may only update points for customers **belonging to the authenticated tenant**, and customers whose status is not `ACTIVE` cannot be updated.

```java
import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class CustomerPointService {

    private final CustomerRepository repository;

    public CustomerPointService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Mono<Customer> setPoints(
            String authenticatedTenant,
            String customerId,
            int newPoints) {

        if (newPoints < 0) {
            return Mono.error(
                new IllegalArgumentException("Points must not be negative")
            );
        }

        return repository.findById(customerId)
            .filter(c -> authenticatedTenant.equals(c.getTenantId()))
            .switchIfEmpty(Mono.error(
                new NoSuchElementException("Customer not found")
            ))
            .flatMap(customer -> {
                if (!"ACTIVE".equals(customer.getStatus())) {
                    return Mono.error(new IllegalStateException(
                        "Customer is not ACTIVE"
                    ));
                }

                customer.setLoyaltyPoints(newPoints);
                return repository.save(customer);
            });
    }
}
```

This flow **sets points to an absolute value** (*set*), rather than "adding points." Choosing set makes reasoning about retries simpler; incrementing points risks duplicate mutations upon timeout.

The pipeline runs in sequence:

1. `findById` returns `Mono<Customer>` for the ID.
2. `filter` keeps the entity when the tenant matches the server-authenticated context.
3. `switchIfEmpty` turns missing or cross-tenant cases into a domain error matching a unified 404 policy.
4. `flatMap` is invoked only when a `Customer` is emitted.
5. After checking status, `save` returns a `Mono<Customer>` composed into the stream.
6. The subscriber receives the saved customer on completion, or `onError` if any step fails.

### 5.1. Why Does `flatMap` Not Create a Transaction?

Suppose another request modifies the document between `findById` and `save`. The pipeline above **does not lock** the document. With `@Version`/CAS properly configured and used, Spring Data Couchbase can detect conflicts rather than overwriting newer changes; the application must handle the resulting error.

`flatMap` guarantees **step ordering within one subscription**, not atomicity across multiple requests or multiple documents.

### 5.2. Do Not Use `doOnNext` as a Substitute for the Write Step

```java
// Incorrect: critical mutation is detached from the pipeline.
Mono<Customer> wrong = repository.findById(id)
    .doOnNext(c -> repository.save(c).subscribe());
```

This creates an unmanaged side subscription, easily loses errors, re-runs if upstream is re-subscribed, and breaks transaction context propagation. The write step must live inside `flatMap` and be returned as part of the stream.

### 5.3. Conditional Updates via CAS Require Real Testing

`@Version` expresses an optimistic locking design intent, yet **the exact exception type, CAS mapping, new-vs-existing handling in `save`, and version behavior** depend on your Spring Data Couchbase release. Verify with integration tests: read two independent entities at the same version, save the first successfully, and confirm the second save hits a conflict rather than silently overwriting.

## 6. `Mono.flatMapMany`: One Read Leading to Many Results

`Mono.flatMap` takes a mapper returning `Mono<R>`. When the next step produces `Flux<R>`, use `flatMapMany`.

For example, reading one customer document first, then querying all customers with the same tenant and status:

```java
public Flux<Customer> findPeers(String sourceId) {
    return repository.findById(sourceId)
        .flatMapMany(customer ->
            repository.findByTenantIdAndStatus(
                customer.getTenantId(),
                customer.getStatus()
            )
        );
}
```

This merely illustrates a one-to-many step; a real endpoint must verify authorization on `sourceId` before using the document's tenant to query. If the ID does not exist, `flatMapMany` produces an empty `Flux` unless an earlier operator turned empty into an error.

This pattern does not create a transaction between the ID read and the SQL++ query; matching documents can change between the two operations.

## 7. `Flux.flatMap`: Fan-Out of Independent I/O Operations

When an ID list has many items, `flatMap` can subscribe to inner publishers concurrently, hiding I/O latency across independent calls.

```java
import reactor.core.publisher.Flux;

Flux<String> ids = Flux.just(
    "customer::tenant-a::C001",
    "customer::tenant-a::C002",
    "customer::tenant-a::C003"
);

Flux<Customer> customers = ids.flatMap(
    repository::findById,
    4
);
```

The argument `4` limits how many inner publishers `flatMap` processes concurrently in Reactor's API. It **does not** mean exactly four TCP connections, four Query Service nodes, or four threads. The Couchbase SDK still manages I/O resources independently.

### 7.1. Result Order Can Change

Suppose operations complete as follows:

| ID | Relative time when result is ready |
| --- | --- |
| `c01` | After 300 ms |
| `c02` | After 100 ms |
| `c03` | After 200 ms |

With `flatMap` and sufficient concurrency, the output can be:

```text
c02 → c03 → c01
```

Even though the input is `c01 → c02 → c03`, emitting in I/O completion order is valid behavior. Never assume `Flux.flatMap` preserves order just because the source stream is ordered.

### 7.2. When Is `flatMap` a Good Choice?

- Reading many **independent** documents by ID when return order does not matter.
- Calling several independent queries, enrichments, or I/O services.
- Batch jobs where **each item has its own idempotency and concurrency handling**.
- Throughput goals requiring a bounded number of concurrent in-flight requests.

`flatMap` is unsuitable when business rules require "process the first event before the next" on the same aggregate, or when output order must match input order and the client cannot re-sort it.

### 7.3. Concurrency Must Be Bounded and Measured

```java
Flux<Customer> selected = Flux.fromIterable(customerIds)
    .flatMap(repository::findById, 8);
```

`8` is only an example. Choose the value based on:

- Input count and fan-out per item.
- KV/query latency and timeouts in the Couchbase SDK.
- Cluster throughput, rate limits, and current load.
- Pipeline memory/buffering, document sizes, and downstream speed.
- Transient error rate, CAS conflicts, retry counts, and SLA targets.

Do not assume "higher concurrency is always faster." With too many simultaneous requests, overloading Couchbase can **increase** total completion time and timeouts.

## 8. `Flux.concatMap`: Sequential Execution in Source Order

With the same ID list:

```java
Flux<Customer> sequential = Flux.fromIterable(customerIds)
    .concatMap(repository::findById);
```

`concatMap` waits for each inner publisher to complete before subscribing to the next; results emit in input order (for inners that emit data). If an ID does not exist and `findById` completes empty, that ID emits **no customer**, while the order of the remaining customers is preserved.

### 8.1. Lifecycle Illustration

```text
Source: c01 → c02 → c03

concatMap:
  subscribe findById(c01)
  wait for result and completion of c01
  subscribe findById(c02)
  wait for result and completion of c02
  subscribe findById(c03)
  wait for result and completion of c03

Output: c01 → c02 → c03 (if all three exist)
```

What matters is **operation execution order**, not merely output order. This differs from `flatMapSequential`, which can start multiple operations at once and buffer results to emit in order.

### 8.2. Scenario: Processing Sequenced Events for One Customer

Suppose commands arrive for the same customer:

```text
1. Set status = ACTIVE
2. Set status = ARCHIVED
3. Set status = DELETED
```

If all ran concurrently via `flatMap`, read/modify/save steps could interleave; actual mutation order would not be guaranteed and CAS conflicts could occur. One way to express sequencing inside **a single pipeline** is:

```java
record StatusCommand(String customerId, String status) {
}

Flux<StatusCommand> commands = Flux.just(
    new StatusCommand(id, "ACTIVE"),
    new StatusCommand(id, "ARCHIVED"),
    new StatusCommand(id, "DELETED")
);

Flux<Customer> saved = commands.concatMap(command ->
    repository.findById(command.customerId())
        .switchIfEmpty(Mono.error(
            new IllegalStateException("Customer not found")
        ))
        .flatMap(customer -> {
            customer.setStatus(command.status());
            return repository.save(customer);
        })
);
```

This illustrates *serialization* within **one subscription**. It is not yet production-safe because you still need tenant checks, valid state transitions, delete authorization, and optimistic locking. More importantly, **two separate pipelines** targeting the same customer can still run concurrently; `concatMap` in pipeline A does not lock pipelines B/C or other application nodes.

### 8.3. When Can `concatMap` Slow Down the System?

If each ID takes 100 ms to read, reading thousands sequentially incurs high total latency. When tasks are independent, serialization adds no business value and can be a poor choice.

**Choose sequential execution for correctness/ordering needs**, not to avoid thinking about concurrency. If parallel execution is safe, compare bounded-concurrency `flatMap` against `concatMap` using representative benchmarks.

## 9. `Flux.flatMapSequential`: Concurrent Execution with Ordered Output

`flatMapSequential` balances two goals:

1. Allowing multiple inner publishers to be subscribed/executed concurrently up to a bound.
2. Emitting results in the order of the **source elements**.

Example:

```java
Flux<Customer> ordered = Flux.fromIterable(customerIds)
    .flatMapSequential(repository::findById, 8);
```

If `c03` finishes before `c01`, the operator can hold `c03` in a buffer until its turn. This keeps output order stable, but can increase **memory usage and head-of-line blocking** if the first publisher is very slow or hangs.

### 9.1. Do Not Treat `flatMapSequential` as a Mutation Serializer

Two mutations can run concurrently while only **emitting results** in input order. Example:

```java
Flux<Customer> results = Flux.fromIterable(commands)
    .flatMapSequential(this::applyCommand, 8);
```

`applyCommand` is an illustrative helper; it can call Couchbase and **commands still launch concurrently**. If command 1 and command 2 modify the same document, emitting result 1 before result 2 **does not** mean command 1 finished writing before command 2.

To guarantee execution order within one pipeline, look to `concatMap`; to guarantee atomicity or prevent cross-request conflicts, add CAS, transactions, or key-based coordination.

### 9.2. Quick Selection Table

| Requirement | Operator to consider |
| --- | --- |
| One customer, followed by another async operation | `Mono.flatMap` |
| One customer leading to multiple results | `Mono.flatMapMany` |
| Many independent IDs, output order does not matter | `Flux.flatMap(mapper, concurrency)` |
| Multiple events needing sequential execution in one stream | `Flux.concatMap(mapper)` |
| Independent I/O running concurrently, output must match source order | `Flux.flatMapSequential(mapper, maxConcurrency)` |
| Transforming Java fields only, no I/O | `map` |

## 10. Complete Example: Fetching Customers by an ID List

Suppose an endpoint receives a list of customer IDs and **must return results in the order requested by the client**. First cap the ID count, check tenant access, and then pick the right operator.

A read helper with tenant check:

```java
private Mono<Customer> readForTenant(
        String authenticatedTenant,
        String customerId) {

    return repository.findById(customerId)
        .filter(c -> authenticatedTenant.equals(c.getTenantId()));
}
```

This helper returns empty if missing or belonging to another tenant. When hiding the existence of other tenants' documents is required, this can be appropriate; if the API must report per-ID errors, handle empty in the outer layer under an agreed contract.

### 10.1. When Order Does Not Matter

```java
public Flux<Customer> fetchUnordered(
        String authenticatedTenant,
        java.util.List<String> ids) {

    return Flux.fromIterable(ids)
        .flatMap(
            id -> readForTenant(authenticatedTenant, id),
            8
        );
}
```

### 10.2. When Output Order Matters with Concurrent I/O

```java
public Flux<Customer> fetchOrdered(
        String authenticatedTenant,
        java.util.List<String> ids) {

    return Flux.fromIterable(ids)
        .flatMapSequential(
            id -> readForTenant(authenticatedTenant, id),
            8
        );
}
```

Output preserves the order of **found documents**. Missing or unauthorized IDs emit no items; therefore, if the API needs **a slot and status for every ID**, return a defined result type such as `Found`/`NotFound`/`Forbidden` rather than raw `Flux<Customer>`.

**Important:** These snippets do not yet cap the size of `ids` or validate ID lengths. In production, validate inputs and enforce max IDs, timeouts, and permission-based rate limits so clients cannot trigger tens of thousands of reads through an endpoint meant for small lists.

### 10.3. When Request Dispatch Order Also Matters

```java
public Flux<Customer> fetchSerial(
        String authenticatedTenant,
        java.util.List<String> ids) {

    return Flux.fromIterable(ids)
        .concatMap(
            id -> readForTenant(authenticatedTenant, id)
        );
}
```

This option generally yields lower throughput for independent IDs, but helps under strict API quotas or when access must occur serially.

## 11. Handling "Not Found" and Per-ID Results

`findById` typically returns `Mono.empty()` when a document does not exist. If you use `flatMap`/`concatMap` and only count outputs, you can lose track of which IDs were missing.

A simple per-ID lookup contract:

```java
public record LookupOutcome(
    String requestedId,
    boolean found,
    Customer customer
) {
}
```

When `customer` has no value for a not-found state, this record can hold Java `null` in its field, without **emitting null directly through Reactor**. The publisher emits a valid `LookupOutcome`.

```java
private Mono<LookupOutcome> lookupOne(
        String authenticatedTenant,
        String id) {

    return readForTenant(authenticatedTenant, id)
        .map(c -> new LookupOutcome(id, true, c))
        .switchIfEmpty(Mono.just(
            new LookupOutcome(id, false, null)
        ));
}
```

When used as:

```java
Flux<LookupOutcome> results = Flux.fromIterable(ids)
    .flatMapSequential(
        id -> lookupOne(authenticatedTenant, id),
        8
    );
```

there is one outcome per ID **as long as no error occurs**. `found=false` can also avoid revealing whether the document exists under another tenant. Never merge database errors into not-found: **`onError` must be handled separately**.

## 12. Error Handling: How Does One Failing Inner Affect Others?

By default, `Flux.flatMap`/`concatMap` propagate upstream/inner errors downstream. If one inner publisher errors, the pipeline can terminate with `onError` and cancel remaining active inners. However, **cancellation does not roll back Couchbase operations already sent**.

Batch read example:

```java
Flux<Customer> customers = Flux.fromIterable(ids)
    .flatMap(repository::findById, 8);
```

If `findById` for one ID fails due to a connection drop, earlier emitted items may already have been delivered; receiving an error downstream does not prove other requests never ran.

### 12.1. Do Not Use `onErrorResume(e -> Mono.empty())` for All Errors

```java
// Anti-pattern: Couchbase errors become missing IDs.
Flux<Customer> wrong = Flux.fromIterable(ids)
    .flatMap(id ->
        repository.findById(id)
            .onErrorResume(error -> Mono.empty()),
        8
    );
```

This makes the API report fewer documents without distinguishing query, permission, timeout, or index failures. For critical business reports, that produces incorrect results.

### 12.2. When Business Rules Allow Per-ID Error Reporting

You can represent each outcome with a record carrying success/failure state, provided you **record failures and never treat failures as successes**. Pattern:

```java
public record ReadResult(
    String requestedId,
    Customer customer,
    Throwable failure
) {
    public boolean successful() {
        return failure == null && customer != null;
    }
}
```

```java
Flux<ReadResult> outcomes = Flux.fromIterable(ids)
    .flatMap(id ->
        repository.findById(id)
            .map(c -> new ReadResult(id, c, null))
            .switchIfEmpty(Mono.just(
                new ReadResult(id, null, null)
            ))
            .onErrorResume(error ->
                Mono.just(new ReadResult(id, null, error))
            ),
        8
    );
```

This **converts per-inner `onError` into explicit outcome data**, rather than hiding errors as an empty set. The application decides how to respond: return per-ID errors, generate a batch report, or mark the entire batch failed. Never return raw `Throwable` objects to clients, as stack traces can expose internals; map to approved error codes and correlation IDs at the API layer.

Note that `ReadResult(id, null, null)` represents "not found"; if you must distinguish not-found from unauthorized, use an explicit status enum per security policy.

### 12.3. `flatMapDelayError`/`concatMapDelayError` Are Conditional Choices

Reactor offers error-delaying variants that let other inners finish in certain scenarios. They **do not** provide rollback or automatically retry failed operations; verify signatures, memory impact, and behavior on your Reactor version.

For mutations, delaying errors means **later mutations can continue succeeding after the first failure**. Use this only if business rules accept partial success and have auditing, checkpointing, and retry/idempotency mechanisms.

## 13. Batch Writes: Why Operators Are Not Enough for Data Safety

Suppose you need to save many independent customers:

```java
Flux<Customer> saved = Flux.fromIterable(customersToSave)
    .flatMap(repository::save, 8);
```

With `flatMap`, multiple mutations can be dispatched concurrently. If one write errors, **never** conclude "the whole batch failed and no documents changed." Some mutations may already have succeeded, while others are in flight or just processed by Couchbase.

Changing to:

```java
Flux<Customer> serialSaved = Flux.fromIterable(customersToSave)
    .concatMap(repository::save);
```

enforces sequential execution within **this pipeline**, yet still offers **no all-or-nothing guarantee**. When the third write fails, the first two may already have committed.

### 13.1. When to Prefer `concatMap` for Mutations?

- Updating **the same document** across ordered events in a single pipeline.
- Forwarding causally ordered messages sequentially to another system.
- Capping concurrent mutations at one to reduce contention or respect an operational constraint.
- Running a job where "each step runs only after the previous step completes successfully."

Even then, multi-instance deployments can still touch the same document concurrently; to guarantee **system-wide** ordering, use key-based partitioning/serialization at the message/job layer or appropriate transactions/CAS.

### 13.2. When Multi-Document Transactions Are Needed

Neither `flatMap`, `concatMap`, `flatMapSequential`, `Mono.when`, nor `then` **opens a transaction**. If the requirement is "save customer A and audit B together or roll both back," use the transaction API supported by your **actual Couchbase SDK/Spring Data Couchbase version** and ensure the operations genuinely participate in that transaction.

When the audit lives in a service outside Couchbase, consider outbox/saga/compensation patterns with idempotency rather than assuming one transaction spans all systems.

## 14. Different Retry Policies for Reads vs. Writes

Retry typically **re-subscribes upstream**. With cold publishers, this can re-execute the I/O operation. Example:

```java
Mono<Customer> retriedRead = repository.findById(id)
    .retry(2);
```

This is syntax illustration only; a production policy should classify transient errors, use backoff, and enforce bounds.

For mutations:

```java
Mono<Customer> possiblyRepeatedWrite = repository.save(customer)
    .retry(2);
```

can be risky if the first write succeeded while the response timed out, or if a retry uses an entity with a stale CAS. For point increments, retries can double-count without idempotency.

### 14.1. Setting a Fixed Value Differs from Incrementing

| Operation | What to watch when retrying |
| --- | --- |
| Read `findById` | Usually data-safe to retry, but bound failures and load. |
| Set `status = ARCHIVED` | Value may be idempotent, yet CAS and newer document state still matter. |
| Add `+100` points | Can double-apply if retried after a timeout. |
| Insert-only with fixed ID | May hit duplicate error when the first attempt actually succeeded; check final state. |
| Delete by ID | Define whether "already absent" counts as success, and avoid deleting reused IDs. |
| Emit external event | Risks duplicate delivery; requires event IDs/outbox and deduplication. |

**Choosing a Reactor operator does not change an operation's inherent idempotency.**

## 15. `then`, `zip`, and `when`: Not Every Coordination Uses `flatMap`

### 15.1. `then` When You Only Need the Previous Step to Finish

```java
Mono<Void> deleteThenAudit = repository.deleteById(id)
    .then(auditService.recordDeletion(id));
```

`auditService` is an illustrative service returning `Mono<Void>`. `then` waits for the preceding publisher to **complete normally** before subscribing to the audit step. If delete errors, the audit step does not run along this path.

However, delete can succeed and audit can fail; this pipeline is not a two-resource transaction. Design appropriate audit/idempotency/outbox handling.

### 15.2. `zip` Requires an Item from Each Source

```java
Mono<reactor.util.function.Tuple2<Customer, Customer>> pair =
    Mono.zip(
        repository.findById(firstId),
        repository.findById(secondId)
    );
```

If one `Mono<Customer>` completes empty, `Mono.zip` can complete empty without emitting a pair. Do not zip `Mono<Void>` publishers to verify they all emitted values; `Mono<Void>` has no payload.

### 15.3. `when` Waits for Publishers to Complete

```java
Mono<Void> both = Mono.when(
    repository.save(first),
    repository.save(second)
);
```

`Mono.when` coordinates completion without emitting the saved entities; it can subscribe to both sources and **does not create a transaction**. If ordering is required, use `then`/`concatMap` as needed. If atomicity is required, use a real transaction.

### 15.4. `delayUntil` Preserves the Preceding Result

Another pattern for "save, then record audit, still returning customer":

```java
Mono<Customer> savedAndAudited = repository.save(customer)
    .delayUntil(saved ->
        auditService.recordSaved(saved.getId())
    );
```

`delayUntil` waits for the helper publisher to complete before emitting the customer downstream. This is **completion coordination**; if audit errors, the pipeline errors even though the save mutation may already have completed. `auditService.recordSaved` must be an application method with clear error and idempotency policies.

## 16. Backpressure, Prefetch, and Head-of-Line Blocking

Reactor propagates `request(n)` demand signals between publishers and subscribers; however, **backpressure does not mean Couchbase reads only n documents**.

### 16.1. `flatMap` Can Buffer

`Flux.flatMap` manages inner publishers, demand, and internal buffering. Its concurrency parameter bounds active inners, not total data size fetched from the Query Service or total memory consumption.

If each inner emits many items, check buffering/prefetch settings for your Reactor version and scenario. Do not bump concurrency to 512 chasing speed: many concurrent inners over large documents can consume substantial resources.

### 16.2. `flatMapSequential` Can Wait on the First Inner

Suppose inner 1 takes 10 seconds while inners 2–100 finish quickly. `flatMapSequential` cannot emit later inners ahead of inner 1 while preserving source order. Early results accumulate, creating **head-of-line blocking** and buffering.

If output order does not matter, `flatMap` may fit better; if business rules require ordering, bound concurrency and item counts carefully.

### 16.3. `concatMap` Prevents Overlap but Does Not Fix Expensive Queries

`concatMap` only controls **when each inner is subscribed**, not SQL++ efficiency. An unindexed query or overly broad scan stays slow. If the first inner times out, later items wait or the pipeline errors per operator semantics.

### 16.4. `take(10)` Does Not Replace `LIMIT 10`

```java
Flux<Customer> preview = repository
    .findByTenantIdAndStatus("tenant-a", "ACTIVE")
    .take(10);
```

`take(10)` limits items emitted downstream and can cancel upstream, yet does not prove the Query Service had `LIMIT 10` or that the index scanned only 10 documents.

For "the 10 highest-point customers," you need a server-side query:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ACTIVE"
ORDER BY c.`loyalty_points` DESC,
         c.`customer_code` ASC
LIMIT 10;
```

This SQL++ **illustrates logic**, not the literal projection generated by Spring Data Couchbase; the mapper may need ID/CAS/discriminator metadata. Verify version support for limits in `@Query`/template/derived `Top` and inspect indexes with `EXPLAIN`.

## 17. SQL++/Indexes: Choosing a Reactor Operator Does Not Change the Access Path

Two distinct access paths exist:

```text
repository.findById(id)               -> key-value (document ID)
repository.findByTenantIdAndStatus()  -> SQL++ over JSON fields
```

`findById` generally needs no secondary index for the ID lookup. Tenant/status queries generally require an index and depend on Query Service scan consistency.

Reference index:

```sql
CREATE INDEX ix_customers_tenant_status_code
ON `app`.`crm`.`customers`(
    `tenant_id`,
    `status`,
    `customer_code`
);
```

This index is an example only. In a real application, Spring Data may add a type discriminator or use a different projection, so evaluate indexes against the observed SQL++.

### 17.1. Use `EXPLAIN` When Fan-Out Uses SQL++ Queries

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = "tenant-a"
  AND c.`status` = "ACTIVE"
ORDER BY c.`customer_code` ASC
LIMIT 20;
```

Inspect index scans, fetches, sorts, limits, null/missing data, and latency. If `Flux.flatMap` fires hundreds of SQL++ queries from an input list, total load can far exceed **a single set-based query** with an appropriate index. Never fan out N queries automatically when the backend can run a single `IN`, `JOIN`, or aggregate query that fits the business case.

### 17.2. Enforce Tenant Constraints in Every Flow

If IDs come from a client, verify access before returning data. `flatMap` does not inject tenant checks into KV lookups; an ID can point to another tenant's document. Likewise, SQL++ queries on a shared collection must include a tenant condition from a trusted context across all `OR` branches.

Never treat "running serially with `concatMap`" as an authorization measure.

## 18. Consistency, TTL, and CAS Across Multi-Step Coordination

### 18.1. Completed Save Does Not Force SQL++ Indexes to See It Immediately

Example:

```java
Flux<Customer> visible = repository.save(customer)
    .flatMapMany(saved ->
        repository.findByTenantIdAndStatus(
            saved.getTenantId(),
            "ACTIVE"
        )
    );
```

The publisher ensures **the query runs after save produces a result**, yet the Query Service may not see the new mutation if the secondary index is updating asynchronously under default scan consistency. When read-your-own-write via SQL++ is required, evaluate an appropriate scan consistency such as the equivalent of `REQUEST_PLUS` where supported by your SDK/Spring Data version, or use a KV read by ID.

`flatMapMany` controls **reactive ordering**, not index freshness.

### 18.2. TTL Can Cause Two Subscriptions to Return Different Results

A document with TTL can expire between a first read and a second read. A `concatMap` reading an ID a few seconds later can find the document gone even though it existed earlier. On update/save, check how expiration is preserved or reset in your actual API version, especially regarding retention holds.

### 18.3. CAS Protects Individual Documents, Not Whole Jobs

`@Version`/CAS helps detect update conflicts on **a single document** when mutations supply the proper version condition. `concatMap` reduces overlap between operations **within the same pipeline**, yet does not lock the document against:

- Other requests in the same application.
- Other workers or application instances.
- Scheduled update or delete jobs.
- TTL expiration.

If events must process in strict sequence across multiple workers, design key-based partitioning, consumer coordination, optimistic locking, and/or transactions—not merely a different operator.

### 18.4. Multi-Document Transactions Are a Separate Mechanism

`flatMap`, `concatMap`, and `then` pipelines are publisher coordination patterns, not a transaction manager. For multi-document all-or-nothing guarantees, use the Couchbase SDK/Spring Data Couchbase transaction API **actually supported by your version**, including context, retries, timeouts, and operation limits. Never assume generic `@Transactional` covers every reactive and SDK call.

## 19. Cancellation and Timeouts: Impact on In-Flight Operations

When an inner publisher errors, downstream cancels, or a timeout fires, upstream can be cancelled. **Cancelling a subscription does not roll back a Couchbase operation**:

```text
T0: flatMap subscribes to repository.save(c01)
T1: SDK sends mutation to Couchbase
T2: downstream times out / cancels
T3: Couchbase may already have written successfully
T4: client receives no result
```

In a `flatMap` batch, one error can cancel other inners, yet there is no guarantee earlier mutations did not commit.

Do not fix this with unbounded `retry()`; instead:

1. Log request/job ID, document ID, and operation type.
2. Design idempotency for operations that may be retried.
3. Classify transient errors, CAS conflicts, and business errors.
4. Use bounded retries with backoff where safe.
5. After an ambiguous timeout, read final state via an appropriate API before acting further.
6. Bound concurrency and persist batch checkpoints.

## 20. WebFlux: Let the Framework Own the Subscription

A controller can return the publisher directly:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerRepository repository;

    public CustomerController(CustomerRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/tenant/{tenant}/active")
    public Flux<Customer> active(@PathVariable String tenant) {
        return repository.findByTenantIdAndStatus(tenant, "ACTIVE");
    }
}
```

**Warning:** This shows a reactive controller shape, **not a secure production controller**. Never use a client-supplied path variable for tenant authorization. In real applications, read the tenant from the server-side authentication/security context, map to DTOs that hide internal metadata, and bound queries, sorts, and page sizes.

WebFlux controllers normally **return** publishers so the framework subscribes. Avoid:

```java
// Anti-pattern in a service/controller.
Flux<Customer> customers = repository.findByTenantIdAndStatus(
    tenantId, "ACTIVE"
);
customers.subscribe(); // Extra subscription with no clear owner.
return customers;       // Framework may subscribe a second time.
```

Multiple subscriptions can execute the query twice, break tracing, and increase Couchbase load. For mutations, duplicate writes cause even more severe damage.

## 21. `StepVerifier`: Verifying Ordering in a Controlled Way

Project Reactor provides `reactor-test` with `StepVerifier`. To demonstrate differences between `flatMap` and `concatMap`, use **pure Reactor sources** rather than a database subject to unpredictable latency.

### 21.1. Testing That `flatMap` Can Emit in Completion Order

Use virtual time to avoid real-time flakiness:

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class MergeOrderingTest {

    private Mono<Integer> delayed(int value) {
        long millis = (4L - value) * 100L;

        return Mono.delay(Duration.ofMillis(millis))
            .map(tick -> value);
    }

    @Test
    void flatMapMayEmitByCompletionOrder() {
        StepVerifier.withVirtualTime(() ->
                Flux.just(1, 2, 3)
                    .flatMap(this::delayed, 3)
            )
            .thenAwait(Duration.ofSeconds(1))
            .expectNext(3, 2, 1)
            .verifyComplete();
    }

    @Test
    void concatMapPreservesSourceOrder() {
        StepVerifier.withVirtualTime(() ->
                Flux.just(1, 2, 3)
                    .concatMap(this::delayed)
            )
            .thenAwait(Duration.ofSeconds(1))
            .expectNext(1, 2, 3)
            .verifyComplete();
    }

    @Test
    void flatMapSequentialPreservesEmissionOrder() {
        StepVerifier.withVirtualTime(() ->
                Flux.just(1, 2, 3)
                    .flatMapSequential(this::delayed, 3)
            )
            .thenAwait(Duration.ofSeconds(1))
            .expectNext(1, 2, 3)
            .verifyComplete();
    }
}
```

The delays differ deliberately to illustrate ordering in a **simulated test environment**. This is a Reactor unit test without Couchbase Server. `StepVerifier.withVirtualTime` requires constructing the publisher inside the supplier as shown so timers use the virtual scheduler.

### 21.2. Verifying Errors Are Not Lost

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.create(
        Flux.just("c01", "c02")
            .concatMap(id ->
                "c02".equals(id)
                    ? Mono.<String>error(
                        new IllegalStateException("simulated failure")
                      )
                    : Mono.just(id)
            )
    )
    .expectNext("c01")
    .expectError(IllegalStateException.class)
    .verify();
```

This test proves that after `c01`, the inner for `c02` emits an error so the pipeline terminates with that error. It does not prove that a KV mutation prior to the error rolls back.

### 21.3. Never Test `flatMap` Ordering Using Real Network Latency

A test assuming "`c02` always returns before `c01` on my local cluster" will flake as latencies vary. For `flatMap`, assert business correctness as **an unordered set of IDs** unless an explicit ordering contract applies.

For `concatMap`/`flatMapSequential`, use virtual time or `TestPublisher` to test Reactor ordering; use Couchbase integration tests to verify data, CAS, mapping, and consistency.

## 22. Integration Testing Against Real Couchbase

An end-to-end test should use a **dedicated test** bucket/scope/collection with deterministic fixture IDs, created indexes, and matching mapping/discriminators. Never test mutations or failure injections on production collections.

### 22.1. Testing Multi-ID Reads

Suppose three documents exist:

| ID | Tenant | Status | Points |
| --- | --- | --- | ---: |
| `customer::tenant-a::C001` | tenant-a | ACTIVE | 10 |
| `customer::tenant-a::C002` | tenant-a | ACTIVE | 20 |
| `customer::tenant-b::C003` | tenant-b | ACTIVE | 30 |

Example integration test for `fetchOrdered` from section 10.2:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void orderedFetchSkipsOtherTenant() {
    List<String> ids = List.of(
        "customer::tenant-a::C002",
        "customer::tenant-b::C003",
        "customer::tenant-a::C001"
    );

    StepVerifier.create(
            service.fetchOrdered("tenant-a", ids)
                .map(Customer::getId)
                .collectList()
        )
        .assertNext(result -> assertThat(result).containsExactly(
            "customer::tenant-a::C002",
            "customer::tenant-a::C001"
        ))
        .verifyComplete();
}
```

This assumes `service` is injected and fixtures are seeded; it is a **test skeleton**, not a standalone runnable test file. Omitting the `tenant-b` ID must come from **real authorization logic**, not lucky fixture data.

### 22.2. Testing Optimistic Locking

To test CAS:

1. Seed a document and read it into **two independent entity instances**.
2. Modify and save instance A, waiting for completion.
3. Modify and attempt to save instance B with the stale CAS.
4. Verify the version conflict behavior of your actual SDK/Spring Data Couchbase version.
5. Re-read by ID to confirm final state without silent lost updates.

Do not share one mutable Java object between A and B, as that can accidentally update the version on the shared instance and invalidate the test.

### 22.3. Testing Mutation Order in One Pipeline

To verify `concatMap` processes commands sequentially, use fixtures with valid state transitions and inspect the final result. Remember this test **does not prove system-wide ordering** when two workers edit the document simultaneously; test concurrent load/coordination separately for that requirement.

### 22.4. Testing SQL++ and Query Index Consistency

When using `findByTenantIdAndStatus`, fixtures seeded via KV may not yet appear in secondary indexes. If a test requires immediate visibility of freshly written mutations, configure query scan consistency or conditional waiting with an appropriate timeout for your version rather than adding an arbitrary `Thread.sleep(1000)` and blaming Reactor for failures.

Also inspect the actual SQL++, used indexes, `EXPLAIN`, and type discriminators in mapping. An unindexed query can fail or crawl even if the pipeline has only one `flatMap`.

## 23. Common Mistakes When Coordinating Publishers

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `map(repository::save)` | Creates nested publisher; inner may never be subscribed. | Use `flatMap`. |
| `flatMap` for commands that must run sequentially | Mutations can overlap or emit out of order. | Use `concatMap` in the stream; add CAS/coordination as needed. |
| `flatMapSequential` to "serialize writes" | Only preserves output order; inners can still run concurrently. | Use `concatMap` when execution order is required. |
| `concatMap` for 100,000 independent KV reads | Throughput can be too low. | Use bounded-concurrency `flatMap` when order does not matter. |
| Unbounded `flatMap` for large batches | Overloads SDK/cluster and causes buffering. | Set max concurrency and measure. |
| Treating `concatMap` as a transaction | A later item error does not roll back earlier items. | Use transactions/outbox/compensation when needed. |
| Using `onErrorResume(... -> Mono.empty())` everywhere | Masks timeouts/permissions/CAS as missing data. | Classify errors and preserve clear outcomes. |
| Blind `retry()` on mutations | Risks duplicate writes, double points, or duplicate events. | Add idempotency, CAS, and conditional retries. |
| Using `take(10)` instead of `LIMIT 10` | Query Service may still scan large sets. | Apply query-side limits + indexes. |
| Using `collectList` on a large `Flux` | Consumes RAM and waits for all results. | Paginate/limit on the server. |
| Switching schedulers to "speed up Couchbase" | Does not optimize SQL++ or indexes. | Measure I/O and query plans; avoid blocking the event loop. |
| Calling `subscribe()` inside a WebFlux service | Duplicate execution, lost errors, unclear lifecycle. | Return the publisher. |
| Assuming `flatMap` always sees fresh writes in SQL++ | Index lag can still happen. | Use scan consistency or KV reads by ID. |
| Skipping tenant checks during ID fan-out | Risks cross-tenant data reads. | Read tenant from auth context and validate before returning. |

## 24. Practice Exercises

### Exercise A — `map` or `flatMap`?

Given:

```java
Mono<Customer> customer = repository.findById(id);
```

You need to save the customer after adjusting its status. If the callback returns `repository.save(customer)`, use `map` or `flatMap`?

**Answer:** `flatMap`, because `save` returns `Mono<Customer>`. Using `map` produces `Mono<Mono<Customer>>` and does not flatten the inner publisher into the stream.

### Exercise B — Keeping Output Order While Needing Concurrency

The UI sends 20 IDs and requires results **in the requested ID order**, while the reads are independent. Pick `flatMap`, `concatMap`, or `flatMapSequential`?

**Hint:** `flatMapSequential` with bounded concurrency, because it lets independent I/O calls run concurrently while emitting results in source order. Decide explicitly how missing IDs are represented so positions are not silently lost.

### Exercise C — True Mutation Ordering

A document receives three status commands in sequence; the requirement is **the next command runs only after the previous finishes**. Is `flatMapSequential` enough?

**Answer:** No, because inners can run concurrently. `concatMap` serializes execution within **one pipeline**, though you still need CAS/cross-worker coordination if multiple producers update the document.

### Exercise D — Partial Batch Failure

A batch of 100 saves using `flatMap(repo::save, 8)` errors after several items emit successfully. Can you conclude all mutations rolled back?

**Answer:** No. Several mutations may have committed. Record per-ID outcomes, check state, and use idempotency or transactions if business rules truly require all-or-nothing within API limits.

### Exercise E — Error vs. Not Found

`findById(id)` emits nothing while `findById(otherId)` times out. Should both become `Mono.empty()`?

**Answer:** No. Not found and system errors are distinct states; swallowing timeouts causes business logic to misreport missing data.

### Exercise F — Backpressure and SQL++

A `Flux` querying 50,000 customers chains `.take(10)`. Does `flatMap` make Couchbase scan only 10 documents?

**Answer:** No. `flatMap` and `take` govern the Reactor pipeline; only proper SQL++ `LIMIT`, `ORDER BY`, filters, and indexes reduce server-side work as intended.

### Exercise G — Freshly Written Data

`save` finishes and `flatMapMany` calls `findByTenantIdAndStatus`, yet the query does not see the document. Is this definitely an operator ordering bug?

**Answer:** No. The Query Service may not see the mutation yet due to asynchronous secondary index updates under the current scan consistency. Check namespace, discriminator, index, and query consistency.

### Exercise H — Authorization

An endpoint accepts arbitrary client IDs and runs `Flux.fromIterable(ids).flatMap(repository::findById, 20)`. Why is this unsafe?

**Answer:** It neither verifies that IDs belong to the authenticated tenant nor bounds ID count/length, permissions, or load. Validate context and authorize each document before returning results.

### Exercise I — Timeout During Mutation

`repository.save(customer).timeout(...)` signals a timeout. Can you immediately retry by generating a new ID for the same business customer?

**Answer:** No. The earlier write may have succeeded with a lost response. Use deterministic IDs/idempotency keys and check final state before issuing new side effects.

### Production Readiness Checklist for Pipeline Coordination

| Question | Required evidence |
| --- | --- |
| Does the mapper return a value or a publisher? | `map` for values, `flatMap` for publishers. |
| Can each input produce multiple results? | `flatMapMany`/`Flux` with a clear contract. |
| Do you need execution order or just output order? | `concatMap` vs. `flatMapSequential`. |
| Are I/O operations truly independent? | Do not parallelize dependent mutations. |
| Is concurrency bounded and measured? | Tests/metrics aligned with Couchbase load. |
| How are missing IDs represented? | Separate empty from system errors. |
| Does every ID require an outcome? | Use a status record rather than dropping items. |
| Can an inner error allow a batch to continue? | Explicit partial-success and audit rules. |
| Could retries duplicate side effects? | Idempotency, CAS, and timeout policy. |
| Do multiple workers touch the same document? | Key-based coordination/CAS, not just `concatMap`. |
| Is multi-document atomicity required? | Transactions/outbox, not Reactor operators. |
| Is tenant verified from authentication? | No cross-tenant exposure via KV fan-out. |
| Does SQL++ have filters, sorting, limits, and indexes? | `EXPLAIN`/metrics; `take(n)` is not enough. |
| Do queries see fresh writes as required? | Scan consistency and read-after-write tests. |
| Do TTL and expiration affect outcomes? | Tested before/after expiration. |
| Do services return publishers instead of subscribing? | Clear WebFlux/job lifecycle. |
| Is ordering tested with `StepVerifier`? | Virtual-time/unit tests and integration tests. |
| Are cancellation/timeout/partial failures tested? | Never assume cancel rolls back mutations. |

## 25. Summary

**`Mono.flatMap`** chains an asynchronous operation after one result; **`Mono.flatMapMany`** expands one result into a multi-item stream. On `Flux`, **`flatMap`** runs inner publishers concurrently and can interleave results; **`concatMap`** runs inners sequentially to preserve execution order; **`flatMapSequential`** allows concurrency while emitting results in source order at the cost of potential buffering.

In Spring Data Couchbase, operator choice must align with business questions: whether operations are independent or dependent, whether **execution** order or only **display** order matters, whether partial failures are acceptable, and whether CAS, transactions, or idempotency are required. Reactive does not fix missing indexes, turn `take(n)` into SQL++ `LIMIT`, guarantee read-after-write via secondary indexes, or roll back mutations on cancel. A sound pipeline combines **strict tenant authorization, bounded concurrency, proper empty/error handling, outcome tracking, SQL++/index verification, and testing on real Couchbase**.

# Reading or Writing Multiple Documents and Limits of Atomicity

In the **SPRING_DATA_COUCHBASE** module, repositories handle a single document via `findById`, `save`, or `deleteById`, and also allow working with **multiple documents** via `findAllById`, `saveAll`, `deleteAllById`, and list-query methods. However, it is essential to understand accurately: **a method accepting a list does not mean the entire operation is an atomic transaction**.

This lesson belongs to the **Repository** chapter and focuses on how to read, write, and delete multiple documents, which guarantees belong to a **single document**, what can happen if a batch fails midway, and when to use **Couchbase transactions** or compensating designs. These concepts connect to document mapping, bucket/scope/collection, SQL++ indexes, CAS/optimistic locking, TTL, and reactive handling in Spring Data Couchbase.

## 1. Lesson Objectives

After this lesson, you can:

- Use repository methods to read multiple IDs, save multiple entities, and delete multiple IDs.
- Understand that `findAllById` may return **fewer elements than the number of requested keys**; never assume results preserve input order.
- Distinguish **a single API call**, **a group of operations**, and **a transaction**.
- Explain why `saveAll`, `deleteAllById`, and a sequence of regular `save` calls **do not carry an all-or-nothing contract**.
- Use `@Version`/CAS to protect **individual documents** without mistaking it for group-wide atomicity.
- Choose transactions, conditional retries, idempotency, or compensating workflows for multi-document business operations.
- Evaluate costs for reading by multiple keys, SQL++ queries with predicates, pagination, and reactive processing.

## 2. An End-to-End Example

Suppose a system manages customers per tenant in:

```text
Bucket:      appdata
Scope:       sales
Collection:  customers
```

Each document has a stable key:

```text
customer::tenant-a::C101
customer::tenant-a::C102
customer::tenant-a::C103
customer::tenant-b::C101
```

Content of `customer::tenant-a::C102`:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "displayName": "Lan Anh",
  "status": "ACTIVE",
  "points": 120
}
```

Couchbase stores the **document key** separately from the JSON body. Keys are unique **within a collection**; the same key may appear in another collection. Spring Data maps the key from the `@Id` property.

Two common requirements:

1. **Key list already known:** fetch exact customers C101, C102, and C103. This is an identifier-based read problem.
2. **Only criteria known:** fetch all ACTIVE customers of tenant A. This is an attribute-based set query, typically executed via SQL++ and requiring an appropriate index.

Both ways of reading multiple documents can yield similar outputs, yet their execution paths, costs, and consistency characteristics differ.

## 3. Baseline Entity and Repository

### 3.1. Entity Mapping

The example uses Spring Data Couchbase, assuming scope `sales` and collection `customers` are created and bucket `appdata` connection is configured.

```java
package com.example.customer;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String customerCode;

    @Field
    private String displayName;

    @Field
    private String status;

    @Field
    private int points;

    @Version
    private Long version;

    public Customer() {
    }

    public Customer(
            String id, String tenantId, String customerCode,
            String displayName, String status, int points) {
        this.id = id;
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.displayName = displayName;
        this.status = status;
        this.points = points;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getCustomerCode() { return customerCode; }
    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public int getPoints() { return points; }
    public void setPoints(int points) { this.points = points; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

Here:

- `@Id String id` is the **document key**.
- `@Version Long version` integrates **CAS** for optimistic locking when Spring Data performs supported write operations. Version serves concurrency checking, not as a key or business update counter.
- `@Scope`/`@Collection` select the target collection. Annotations do not automatically create collections or grant access permissions.

### 3.2. Repository

```java
package com.example.customer;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

`CouchbaseRepository<Customer, String>` provides CRUD methods inherited from the Spring Data repository hierarchy. For this lesson, focus especially on:

| Method | Meaning | Typical result shape |
| --- | --- | --- |
| `findAllById(Iterable<String> ids)` | Reads documents whose keys are in the supplied list | `Iterable<Customer>` |
| `saveAll(Iterable<Customer> entities)` | Saves the provided entities | `Iterable<Customer>` |
| `deleteAllById(Iterable<? extends String> ids)` | Deletes documents for the given keys | `void` |
| `deleteAll(Iterable<? extends Customer> entities)` | Deletes the provided entities | `void` |
| `findAll()` | Finds the document set belonging to the repository | `Iterable<Customer>` |
| `findByTenantIdAndStatus(...)` | Filters by JSON fields | `List<Customer>` |

The word **All** indicates multi-element scope, **not a transaction guarantee**. Details about batching, parallelism, execution order, network round trips, and exception types vary by version/implementation; do not deduce them from method names alone.

## 4. Reading Multiple Documents by a Key List

### 4.1. Using `findAllById`

```java
List<String> keys = List.of(
        "customer::tenant-a::C101",
        "customer::tenant-a::C102",
        "customer::tenant-a::C999");

Iterable<Customer> found = repository.findAllById(keys);

for (Customer customer : found) {
    System.out.println(customer.getId());
}
```

Suppose C101 and C102 exist while C999 does not. By the repository contract, the result may contain only **the two found entities**. Do not expect a `null` or `Optional.empty()` at the third position of `Iterable<Customer>`.

Specifically:

- **No guarantee of one output per input key.** Missing keys produce no entity.
- **No default guarantee of matching input key order.** If the UI must display results in selection order, sort or map them yourself.
- **Does not imply a multi-document snapshot.** If a document is modified or deleted while the batch is being read, items may reflect different points in time.
- **Does not imply pagination.** `findAllById` takes a known key list; it does not replace a filtered list query with `Pageable`.

### 4.2. Preserving Order and Reporting Missing Keys

If an API must return **exactly one row per requested key**, reconcile results through a map. Java 17+ example:

```java
package com.example.customer;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

public class CustomerLookupService {

    private final CustomerRepository repository;

    public CustomerLookupService(CustomerRepository repository) {
        this.repository = repository;
    }

    public record LookupResult(
            String requestedKey,
            Optional<Customer> customer) {
    }

    public List<LookupResult> lookupInRequestedOrder(
            List<String> keys) {

        Map<String, Customer> byId = new HashMap<>();

        for (Customer customer : repository.findAllById(keys)) {
            byId.put(customer.getId(), customer);
        }

        return keys.stream()
                .map(key -> new LookupResult(
                        key, Optional.ofNullable(byId.get(key))))
                .toList();
    }
}
```

If the input is `[C101, C999, C102]`, the output preserves requested positions, and each `LookupResult` indicates presence or absence of the corresponding entity. If callers pass **duplicate keys**, the output list still has a row per position, while the map keeps one entity per key.

This pattern solves **result representation**. It does not turn the reads into an atomic snapshot or guarantee that keys remain unchanged between reading and responding.

### 4.3. When to Use SQL++ Instead of a Key List?

If you only know `tenantId` and `status`, you cannot retrieve all matching documents by calling `findAllById` with a prefix like `customer::tenant-a::`. The key-value API requires **complete keys**.

With the query:

```java
List<Customer> active =
        repository.findByTenantIdAndStatus("tenant-a", "ACTIVE");
```

Spring Data typically executes SQL++ over JSON fields. A corresponding index is needed, for example:

```sql
CREATE INDEX ix_customers_tenant_status
ON `appdata`.`sales`.`customers`(
    tenantId,
    status
);
```

This is an illustrative index; inspect `EXPLAIN`, the actual SQL++ query generated by Spring Data, and your workload before choosing production indexes. SQL++ queries are also subject to **scan consistency** because indexes can update asynchronously.

## 5. Saving Multiple Entities with `saveAll`

### 5.1. Saving a Collection of Entities

```java
List<Customer> customers = List.of(
        new Customer(
                "customer::tenant-a::C201",
                "tenant-a", "C201", "Hà",
                "ACTIVE", 0),
        new Customer(
                "customer::tenant-a::C202",
                "tenant-a", "C202", "An",
                "ACTIVE", 0),
        new Customer(
                "customer::tenant-a::C203",
                "tenant-a", "C203", "Bình",
                "ACTIVE", 0));

Iterable<Customer> saved = repository.saveAll(customers);
```

A single `saveAll` call is shorter than calling `save` in multiple places and may be optimized by the implementation for multi-entity operations. However, what matters from a business standpoint is:

**`saveAll(customers)` does not promise that either all of C201–C203 are written or none are written.**

Suppose C201 and C202 have already been saved, and then saving C203 encounters a conflict, timeout, or infrastructure error. Do not assume the earlier two writes will automatically roll back. The actual committed scope must be verified via results, errors, and persisted state.

### 5.2. One Method, Multiple Mutations

```mermaid
flowchart TD
    A["saveAll: C201, C202, C203"] --> B["Write C201"]
    B --> C["Write C202"]
    C --> D["Write C203"]
    B --> E["C201 may have already committed"]
    C --> F["C202 may have already committed"]
    D --> G{"C203 succeeded?"}
    G -->|Yes| H["Batch completed"]
    G -->|Error| I["Batch failed at call level"]
    I --> J["Inspect saved documents"]
```

The diagram **illustrates the possibility of partial completion**, not a mandatory execution order or schedule of an implementation. Some methods may process sequentially, in parallel, or via another mechanism. Do not use the failing element's index to deduce precisely which elements committed.

Distinguish clearly:

- **Single-document mutation atomicity:** an individual write operation is executed atomically by Couchbase for that document according to the API and write conditions.
- **Batch atomicity:** all mutations commit as **a single unit**. Standard repository operations do not provide this guarantee.
- **Durability:** the level of write acknowledgment/persistence across node failures. Durability is distinct from atomicity and does not turn a batch into a transaction.
- **Isolation:** how concurrent operations observe each other's changes. Per-document CAS does not establish a unified snapshot across an entire batch.

### 5.3. `saveAll` Does Not Mean Insert-Only

An entity with a pre-assigned `@Id` does not prove the key does not exist yet. The write path of `save`/`saveAll` depends on new/existing state, `@Version`, mapping, and the Spring Data Couchbase version. When business rules require **adding only documents that do not already exist**, do not use `saveAll` assuming it will always reject every duplicate key.

Instead:

- If each customer can succeed independently, use **atomic insert-only per key** and report per-item results.
- If business logic requires **create all or create none**, use a transaction supported by Couchbase and your API version.
- If overwriting is permitted, explicitly define upsert semantics and enforce CAS/versioning where needed.

Also avoid calling `existsById(key)` before `saveAll` as a duplicate guard: state can change between check and write (*time-of-check to time-of-use*).

## 6. Updating Multiple Entities and Per-Document CAS

`@Version` enables Spring Data Couchbase to perform **optimistic locking** via CAS on supported write operations. For instance, when updating loyalty points of two customers:

```java
Customer first = repository.findById(
        "customer::tenant-a::C101").orElseThrow();

Customer second = repository.findById(
        "customer::tenant-a::C102").orElseThrow();

first.setPoints(first.getPoints() + 10);
second.setPoints(second.getPoints() + 20);

repository.saveAll(List.of(first, second));
```

Each entity carries the version/CAS from reading **that specific document**. If another thread modified C102 after the application read it, writing C102 can be rejected because CAS no longer matches. This prevents a *lost update* **on C102**, but does not automatically undo C101 if C101 already succeeded.

| Question | Does per-document `@Version`/CAS solve it? |
| --- | --- |
| Did someone edit C102 since we read C102? | **Yes**, checks the version condition at write time |
| If C102 conflicts, automatically roll back C101? | **No** |
| Must both documents update points together or change nothing? | **No**, requires transactions or another design |
| Are reading C101 and C102 from the same logical snapshot? | **No**, not provided by CAS alone |
| Can you safely retry the entire batch with stale versions? | **No**; assess what committed and re-read current state |

For workflows such as transferring points between two accounts—debiting and crediting two documents—per-document CAS alone is **not enough** to preserve an invariant like "total points before and after remain unchanged".

## 7. Deleting Multiple Documents

### 7.1. `deleteAllById`

```java
List<String> keysToDelete = List.of(
        "customer::tenant-a::C201",
        "customer::tenant-a::C202",
        "customer::tenant-a::C203");

repository.deleteAllById(keysToDelete);
```

This call requests deletion of documents by key. It does not create a group-wide transaction. If an error occurs, some documents may have been deleted while others remain. Behavior for non-existent keys and exception types can vary by version/implementation; if a business API must report exactly which keys were missing, build a dedicated reconciliation step.

### 7.2. `deleteAll(entities)` and `deleteAll()`

`deleteAll(entities)` accepts a supplied set of entities. Meanwhile, no-argument `deleteAll()` is a very broad request: it affects the document set managed by the repository according to its implementation and may issue a query to identify targets to delete.

Therefore:

- Avoid calling `deleteAll()` to purge production data without knowing the exact impact scope.
- For filtered deletions, verify keyspace, entity type, tenant, query predicates, record count, and the risk of data changing between selection and deletion.
- Deleting by a key list does not automatically clean up **business references** in other documents.
- If archiving before deletion is required, the two steps "write archive" and "delete primary" also form a multi-document workflow needing transactions or an explicit recovery process.

## 8. Which Guarantees Exist in Multi-Document Operations?

| Mechanism | Scope of protection | What it does **not** automatically guarantee |
| --- | --- | --- |
| Single KV insert/replace/remove | Mutation of **one document** by key | Other documents succeeding together |
| `@Version`/CAS | Prevents overwriting a **stale copy** of each document when applied properly | Rolling back other already-committed mutations |
| `saveAll`/`deleteAllById` | Convenient API for handling multiple entities/keys | All-or-nothing across the entire list |
| Multiple `findById` or `findAllById` calls | Returns data for the requested keys | A consistent snapshot across multiple documents |
| SQL++ with stronger scan consistency | Helps indexes catch up to a given write point | Creating a transaction for a read–modify–write sequence |
| Couchbase transactions | Atomic commit for supported operations **inside the transaction** | Covering external side effects or arbitrary non-transactional APIs |

### 8.1. Why Calling Multiple `save` Methods in a Service Is Not Enough

```java
public void movePointsWithoutTransaction(
        Customer a, Customer b, int points) {

    a.setPoints(a.getPoints() - points);
    repository.save(a);  // May have already committed.

    b.setPoints(b.getPoints() + points);
    repository.save(b);  // May fail.
}
```

If writing A succeeds and writing B fails, total points can decrease in persisted data. Throwing an exception at the end **does not undo** mutation A.

This is why you must not treat a Java method, an HTTP request, a `saveAll` call, or a `try/catch` block as a transaction boundary.

### 8.2. `@Transactional` Also Requires the Right Transaction Manager

If transactions are needed, verify the Spring Data Couchbase version, transaction manager configuration, and that participating APIs are actually supported. Merely annotating a method with `@Transactional` without an appropriate transaction manager, or calling SDK methods outside the transaction context, does not guarantee all Couchbase operations share a single transaction.

If the application also writes to external systems such as email, message brokers, or another database, a Couchbase transaction **does not implicitly** cover those systems.

## 9. When Business Rules Require All-or-Nothing: Couchbase Transactions

### 9.1. When to Use Them

Consider transactions when a **cross-document invariant** must be preserved, for example:

- Transferring points from customer A to customer B while keeping total points constant.
- Creating an order and its related inventory allocation record as one atomic unit.
- Moving a document from an active collection to an archive collection where committed state must neither lose nor duplicate it.
- Writing a primary document and an application-managed lookup index document together.

Couchbase supports multi-document transactions through appropriate transaction APIs. Operation scope, isolation, retries, keyspaces, and configuration depend on Couchbase/SDK/Spring Data versions, so use the **correct API inside the transaction context** and check documentation for your deployed version.

### 9.2. Conceptual Transaction Flow

```mermaid
flowchart TD
    A["Start transaction"] --> B["Read A and B in transaction context"]
    B --> C["Check points and invariant"]
    C --> D["Compute new points"]
    D --> E["Stage change for A"]
    E --> F["Stage change for B"]
    F --> G{"Commit succeeded?"}
    G -->|Yes| H["Both changes are committed"]
    G -->|Error/abort| I["None of the transaction changes are committed"]
```

**Pseudocode** illustrating structure, not direct repository calls:

```text
transaction.run(ctx -> {
    a = ctx.get(collection, keyA)
    b = ctx.get(collection, keyB)

    require(a.points >= amount)

    ctx.replace(a, points = a.points - amount)
    ctx.replace(b, points = b.points + amount)
})
```

In the real Java SDK, signatures for `ctx.get`, `ctx.replace`, and transaction document objects follow the SDK version; use the real transaction API rather than mixing non-transactional calls.

**Limitations to understand:**

1. Only operations executed **inside the transaction context** and supported by the API belong to that transaction.
2. Transactions incur coordination, latency, resource, conflict, and retry costs. Do not use transactions to replace every independent batch job.
3. Transactions may retry the lambda on conflict. Do not place external side effects like sending emails, publishing non-idempotent events, or calling billing services directly inside the lambda.
4. Verify server, SDK, timeout, and collection requirements before production use.
5. For updates spanning multiple systems, design **outbox**, saga, or idempotency patterns appropriately; a Couchbase transaction alone does not unify external systems into a single commit.

### 9.3. When Transactions Are Unnecessary

If you need to independently update the status of 1,000 customers and accept that 990 succeed while 10 need reprocessing, a batch reporting per-item results can fit better than one giant transaction. In that case, split into small batches, record error lists, and design safe retries and idempotency.

Choosing between transactions and per-item processing comes from **business invariants**, not merely the number of documents.

## 10. Handling Partial Completion and Retries

### 10.1. Do Not Assume an Exception Means Nothing Was Written

Suppose `saveAll` throws a timeout exception. You cannot be certain no documents were written. Some mutations may have succeeded with lost responses, or the batch may have stopped at another stage. Therefore:

- Do not "roll back" by deleting all requested keys without knowing whether documents existed beforehand.
- Do not blindly retry a batch that adds points, deducts balances, or increments stock: rerunning can apply the effect **twice**.
- Inspect state by key, version/CAS, and business operation IDs before deciding to rewrite.
- Record a stable **operation ID** for business operations when retry/idempotency support is needed.

### 10.2. Per-Item Independent Processing Pattern

When business logic allows partial success, you can process each key and collect results. **Illustrative example**:

```java
package com.example.customer;

import java.util.ArrayList;
import java.util.List;

public class CustomerBatchService {

    private final CustomerRepository repository;

    public CustomerBatchService(CustomerRepository repository) {
        this.repository = repository;
    }

    public record ItemResult(
            String id,
            boolean success,
            String errorCode) {
    }

    public List<ItemResult> saveIndependently(
            List<Customer> customers) {

        List<ItemResult> results = new ArrayList<>();

        for (Customer customer : customers) {
            try {
                repository.save(customer);
                results.add(new ItemResult(
                        customer.getId(), true, null));
            } catch (RuntimeException error) {
                // Minimal example: real systems need error classification.
                results.add(new ItemResult(
                        customer.getId(), false,
                        "WRITE_FAILED"));
            }
        }

        return results;
    }
}
```

This **records per-item outcomes**; it does not create a transaction. The example intentionally omits fine-grained exception classification; in production, distinguish CAS conflicts, duplicate keys, timeouts, permission errors, and configuration errors while preserving investigation context in safe logs/traces.

On a timeout, application-level `success=false` only means **not confirmed successful**, not proof that the document was not written. Therefore, do not treat a single `success` boolean as final truth for non-idempotent operations; add `UNKNOWN`/`RECONCILE_REQUIRED` states when the system must distinguish uncertain outcomes.

### 10.3. Three Outcome States to Track

| Processing state | Meaning | Action |
| --- | --- | --- |
| `SUCCESS` | Write confirmation received | Record outcome |
| `FAILED` | Operation known to be rejected, e.g., explicit conflict | Classify error and decide input data remediation |
| `UNKNOWN` | Timeout or lost response; commit status unknown | Read to reconcile; verify operation ID/state before retrying |

If business logic needs "exactly once" semantics, build explicit idempotency and concurrency control. A `saveAll` call does not automatically provide exactly-once business effects.

## 11. Multi-Document Reads and Writes Do Not Give a Cross-Document Snapshot

Imagine two keys:

```text
customer::tenant-a::C101 (points = 100)
customer::tenant-a::C102 (points = 200)
```

A process transfers 20 points from C101 to C102 using two separate writes:

```text
T0: C101 = 100, C102 = 200
T1: write C101 = 80
T2: read C101 = 80, C102 = 200  → temporary total 280
T3: write C102 = 220
T4: C101 = 80, C102 = 220       → total 300
```

If a reader calls `findAllById(List.of(keyA, keyB))` between T1 and T3, it can observe an intermediate state. Multiple independent KV reads have no shared snapshot contract. Even if both writes eventually succeed, readers can still see out-of-sync data while operations are in flight.

CAS protects **write version validity** per document, whereas transactions and isolation address cross-document consistency within supported bounds. Do not treat finishing within a single HTTP request as an atomic observation point.

## 12. SQL++, Indexes, and Consistency When Querying Large Sets

`findAll` and property-based derived queries typically rely on SQL++. SQL++ queries require indexes and can be affected by scan consistency.

Example:

```sql
SELECT META(c).id AS documentKey, c.customerCode, c.points
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = "tenant-a"
  AND c.status = "ACTIVE"
ORDER BY c.customerCode;
```

Index serving this query pattern:

```sql
CREATE INDEX ix_customers_tenant_status_code
ON `appdata`.`sales`.`customers`(
    tenantId,
    status,
    customerCode
);
```

Inspect `EXPLAIN` to confirm whether the optimizer picks the intended index. This index does not automatically serve other collections, and creating an index does not turn a query into a transaction.

### 12.1. SQL++ May Lag Behind Newly Written Data

KV mutations are normally fed into secondary indexes asynchronously. With `NOT_BOUNDED`, SQL++ may temporarily miss a document just saved via `save`. `REQUEST_PLUS` or mutation-state consistency makes queries wait for indexes to catch up under their respective semantics, at an added cost.

Therefore, when verifying individual keys immediately after a batch, prefer reading directly by key if the goal is document reconciliation. A query by `status` returning fewer rows right after a write is not sufficient to conclude a key does not exist.

### 12.2. Pagination Instead of Unbounded `findAll`

Loading an entire collection into memory to process millions of documents can exhaust memory, network, Query Service capacity, and widen the data-change window. Use:

- Queries with selective WHERE/ORDER BY and real indexes.
- `Pageable`, `Page<T>`, or `Slice<T>` when supported by the repository/version.
- Batch sizes bounded by resource and latency targets.
- Stable ordering, especially when paginating over frequently changing data.

**Pagination does not create a snapshot.** Documents inserted or deleted between pages can cause duplicates or skipped items with offset pagination. If exact per-record processing is required, consider keyset/cursor pagination, checkpoints, data versions, and business idempotency.

## 13. Limits Related to TTL, Collections, and Operational Configuration

### 13.1. TTL Can Cause Keys to Disappear from a Batch

If C102 expires via TTL right before or during `findAllById`, results may contain only the remaining live keys. Timeout errors or missing documents must be interpreted in the context of each document's expiration.

When writing a batch, each document can have a different TTL policy. Do not assume `saveAll` assigns a shared expiration time or automatically preserves previous TTLs; expiration behavior depends on the API and mapping/write configuration.

### 13.2. Same Key in Different Collections Means Different Documents

`customer::tenant-a::C102` in `sales.customers` and `sales.archived` are two independent documents. A repository bound to `customers` does not automatically look up or delete the matching key in `archived`.

Multi-collection data operations must specify keyspaces explicitly at every step. If moving a document across collections must be atomic, check transaction API support for those collections and use the same transaction context.

### 13.3. Durability Differs from Transactions

Couchbase lets you configure durability levels for supported mutations. Durability governs write acknowledgment and survivability during node failures; it **does not** guarantee that all documents in a batch succeed together. You can raise durability on individual mutations and still have a batch complete partially.

### 13.4. Limits, Timeouts, and System Load

For large batches, measure:

- Document count, JSON payload sizes, and total bytes transferred.
- Concurrency level and Couchbase cluster capacity.
- KV latency, Query Service latency, and index catch-up time.
- Per-API timeouts and retry policies.
- Index sizing, data partitioning, key skew, memory, and monitoring.
- Risk of holding too many entities in application memory.

There is no single optimal batch size across all workloads. Benchmark on representative data and topology, monitor error rates, and enforce limits at the application layer.

## 14. Reactive Repository: `Flux` Does Not Create a Transaction

With `ReactiveCouchbaseRepository`:

```java
package com.example.customer;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

Usage:

```java
Flux<Customer> selected =
        reactiveRepository.findAllById(
                List.of(
                        "customer::tenant-a::C101",
                        "customer::tenant-a::C102"));

Flux<Customer> saved =
        reactiveRepository.saveAll(customers);
```

`Flux<Customer>` allows emitting multiple entities and composing asynchronous pipelines. However:

- Subscription, backpressure, and operators control data flow; they **do not automatically provide all-or-nothing**.
- If the publisher emits `onError` after some mutations have already executed, do not assume earlier mutations roll back automatically.
- Retrying a `Flux` with write side effects can rerun some operations. Enforce idempotency/write preconditions before retrying.
- `collectList()` buffers all results in memory; for large datasets, process in bounded chunks and control concurrency.
- Avoid calling `block()` inside a reactive request pipeline; also verify your project version's transaction manager/reactive transaction API if real transactions are needed.

A non-blocking pipeline uses resources effectively in many contexts, yet does not eliminate risks around CAS, TTL, partial failures, or scan consistency.

## 15. Choosing an API by Business Requirement

| Requirement | Recommended option | Things to control |
| --- | --- | --- |
| Have a few keys and want to read their documents | `findAllById(keys)` | Missing keys, output order, concurrent state changes while reading |
| Find all ACTIVE customers of a tenant | Derived query/SQL++ with filter and index | Index, pagination, scan consistency, tenant authorization |
| Save multiple independent entities, partial success acceptable | `saveAll` or per-document writes with individual results | Retries, idempotency, CAS, post-error reconciliation |
| Create multiple new documents, forbid overwriting duplicate keys | Insert-only per key | Duplicate key handling and per-item failure reporting |
| Create multiple documents, all must succeed or none created | Appropriate Couchbase transaction | Supported scope, timeouts, conflicts, retries, and transaction boundaries |
| Update two balances preserving their sum | Multi-document transaction | Global invariant, reading/writing inside transaction context |
| Delete multiple independent keys | `deleteAllById(keys)` | Partial completion errors, safe retries, related data |
| Delete a large set based on filter | Query IDs + batch processing or appropriate operational strategy | Changing data, checkpoints, throttling, and recoverability |
| Process a continuous data stream | Reactive `Flux` with concurrency limits | Backpressure, mid-stream errors, avoiding repeated side effects |

## 16. Practice Exercise

Prepare a test Couchbase environment with bucket `appdata`, scope `sales`, and collection `customers`. Create at least these documents:

| Key | status | points |
| --- | --- | --- |
| `customer::tenant-a::C101` | ACTIVE | 100 |
| `customer::tenant-a::C102` | ACTIVE | 200 |
| `customer::tenant-a::C103` | INACTIVE | 300 |

Perform:

1. **Read with missing key:** call `findAllById` with C101, C102, C999. Confirm only found documents are returned and reconcile the missing key.
2. **Preserve order:** pass `[C102, C999, C101]` and use a map to return results in exact requested order.
3. **Save multiple:** create C201, C202, C203 using `saveAll`; read each key back to verify.
4. **Observe non-atomicity:** in an isolated environment, induce a controlled error on one item in a batch; observe already-completed documents rather than assuming rollback.
5. **Test CAS:** read C101 and C102, create a competing update on one document, then observe the conflict. Explain why CAS does not roll back the successful mutation on the other document.
6. **Delete multiple:** call `deleteAllById` on a test key group and verify which keys remain or were removed.
7. **SQL++ vs. KV:** query the ACTIVE list with an appropriate index; use `EXPLAIN` and compare index requirements with `findAllById`.
8. **Transaction:** implement a point transfer A → B using your version's transaction API; trigger an error before commit to verify the total-points invariant is protected.
9. **Reactive:** use `saveAll` from the reactive repository, observe `onNext`/`onError` signals, and reconcile persisted state when one element fails.

Because operations modify or delete data, use test keys and collections only. When analyzing failures, capture logs, versions/CAS, keys, and final state; never infer atomicity solely from a method's return value.

### Self-Check Questions

1. Why can `findAllById` return fewer entities than the number of input keys?
2. Can you rely on the iteration order of `Iterable<Customer>` to match input key order directly?
3. When `saveAll` throws an exception, do you know for certain that no document was saved?
4. Can `@Version` roll back another entity that was saved successfully earlier?
5. Why is `existsById` before `saveAll` insufficient to prevent duplicate keys under concurrent requests?
6. What guarantee does transferring points from A to B require that two regular `save` calls do not provide?
7. Does `REQUEST_PLUS` turn SQL++ into a multi-document transaction?
8. Why can retrying an entire batch that adds/deducts points after a timeout cause a business bug?
9. Does a reactive `Flux<Customer>` guarantee all mutations inside it commit together?
10. When should you use a transaction, and when should you accept independent per-item processing?

## 17. Key Takeaways

**Reading or writing multiple documents is a set-level operation, not implicitly a transaction.** `findAllById` fetches multiple keys but does not guarantee full counts, input order, or a single snapshot. `saveAll` and `deleteAllById` handle multiple entities/keys without automatically guaranteeing all mutations succeed or roll back together.

In Spring Data Couchbase, **CAS/`@Version` protects concurrent writes per document**; **SQL++ indexes and scan consistency** affect finding/observing document sets; and **TTL** can expire keys independently. If business rules have cross-document invariants, use transactions with the supported API and scope. If partial success is allowed, enforce explicit outcome states, reconciliation, safe retries, and idempotency. These same principles apply when using `CouchbaseTemplate` or `ReactiveCouchbaseRepository`.

# insertById, upsertById, and replaceById by Write Intent

## Learning Objectives

After completing this lesson, you will be able to:

1. Accurately distinguish the three ways to write a document using the Spring Data Couchbase fluent API: `insertById`, `upsertById`, and `replaceById`.
2. Choose an operation according to the business rule **create only**, **create or overwrite**, or **update only when the document already exists**.
3. Write a Couchbase data access service based on `CouchbaseOperations`, using document IDs, entity mapping, bucket/scope/collection, and TTL/durability options appropriately.
4. Recognize the risk of data-loss overwrites, distinguish the *document exists* condition from the *valid CAS* condition, and handle conflicts and controlled retries.
5. Explain why writing by key does not require a secondary index and why executing multiple consecutive write commands does not automatically form a transaction.

**Module scope:** `SPRING_DATA_COUCHBASE` builds the Couchbase data access layer with Spring Data through document mapping, repositories, `CouchbaseTemplate`, and SQL++. The **Template** chapter provides specific access commands to control data across buckets/scopes/collections, indexes, TTL, CAS, and durability; parts related to transactions and the reactive API are introduced where they directly affect write decisions.

## 1. Three Write Commands That Look Similar but Have Different Business Contracts

In Couchbase, a document is identified by a **document ID** within a **collection** of a **scope** and **bucket**. The three commands below all write the entire entity mapped to JSON by Spring Data using the key-value (KV) service:

```java
// Create a new document only; duplicate keys are not allowed.
operations.insertById(OrderDocument.class).one(order);

// Replace if the key exists; create new if it does not.
operations.upsertById(OrderDocument.class).one(order);

// Replace only an already existing document.
operations.replaceById(OrderDocument.class).one(order);
```

The outcome of the operation depends not only on the content of `order` but also on whether the document **already exists at the exact bucket/scope/collection location**. Therefore, choosing the wrong write type can cause data loss even though the Java code compiles and runs.

### Behavior Comparison Table by Key State

| When the command runs | `insertById` | `upsertById` | `replaceById` |
| --- | --- | --- | --- |
| ID **does not exist** in collection | Creates a new document | Creates a new document | Fails because there is no document to replace |
| ID **already exists** in collection | Fails due to duplicate key | Overwrites document content at ID | Replaces content of the existing document |
| Constraint: "create only once" | **Right choice** | Wrong: may overwrite | Wrong: does not create new |
| Constraint: "data must exist before modifying" | Wrong: does not modify | Wrong: may create accidentally | **Right choice** |
| Source data is a full snapshot, allowed to create or overwrite | Unsuitable if key already exists | **Right choice** | Unsuitable if key does not exist yet |
| Automatically prevents *lost updates* from two concurrent threads? | Prevents duplicate ID on creation | No, without additional concurrency control | **Not by existence condition alone**; requires CAS or appropriate mechanism |

The last row is the key point: **replace only checks that the document exists; that does not mean replace automatically protects against all update conflicts**. When business logic needs to check the version the caller previously read, CAS/`@Version` per the API contract, or an appropriate transaction mechanism, must be used.

### Quick Selection Rule

```mermaid
flowchart TD
    A["Need to write a document by ID"] --> B{"Only allow creating new?"}
    B -- "Yes" --> I["insertById"]
    B -- "No" --> C{"Must exist before updating?"}
    C -- "Yes" --> R["replaceById + evaluate CAS"]
    C -- "No" --> U["upsertById"]
    R --> D["Define requirement to prevent lost updates"]
    U --> E["Verify overwrite capability and sync rules"]
    I --> F["Handle already-existing key"]
```

## 2. Setting Up a Consistent Example: An Orders Collection

Suppose an e-commerce application uses:

- **Bucket:** `appdata`.
- **Scope:** `commerce`.
- **Collection:** `orders`.
- **ID:** `order::1001`, `order::1002`, ...
- **JSON Document:** includes `customerId`, `status`, `totalVnd`; document ID and CAS metadata are managed by Couchbase.

Sample document:

```json
{
  "_class": "com.example.orders.OrderDocument",
  "customerId": "customer::42",
  "status": "NEW",
  "totalVnd": 350000
}
```

The `_class` field is an example of type-mapping metadata that Spring Data may add; the actual value depends on the package and converter configuration. The document ID `order::1001` is **key metadata**, not necessarily stored as an `id` field inside the JSON. CAS is also metadata rather than a regular JSON attribute.

### Spring Data Entity

```java
package com.example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String status;

    @Field
    private long totalVnd;

    @Version
    private Long version;

    public OrderDocument() {}

    public OrderDocument(
            String id,
            String customerId,
            String status,
            long totalVnd) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.totalVnd = totalVnd;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }

    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) {
        this.totalVnd = totalVnd;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }
}
```

- `@Document` marks the entity as mapped to a Couchbase document.
- `@Scope` and `@Collection` select the default location; bucket `appdata` must be configured in connection settings, and the scope and collection must be created beforehand.
- `@Id` is the document identifier for performing KV operations.
- `@Version` holds **CAS**, enabling Spring Data's optimistic locking mechanism to detect conflicts when write operations use the version. Never manually assign, increment, or edit `version`.

**Note:** This entity is a simplified example. In a real application, validate non-empty IDs, valid status values, total amount integrity, and access permissions before writing. Whole VND integers are used for illustration; real monetary systems must standardize units and rounding rules.

### Injecting the Interface Instead of Tightly Coupling to Template

```java
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderWriter {

    private final CouchbaseOperations operations;

    public OrderWriter(CouchbaseOperations operations) {
        this.operations = operations;
    }

    // Write methods in the following sections.
}
```

`CouchbaseTemplate` is typically the bean implementing `CouchbaseOperations`, responsible for entity mapping and calling the Couchbase Java SDK. This allows the service to express data access operations through an interface, consistent with Spring Data's repository layer.

## 3. insertById: Creating New Documents and Protecting Key Uniqueness

### Contract

> **Create only if the ID does not yet exist.** If the ID is already in the collection, the operation fails.

Business example: a new order is assigned a unique ID. When a user re-submits a request due to double-clicking or a slow network, the system needs to detect that the key is already used rather than silently replacing the previous order.

```java
public OrderDocument createOrder(OrderDocument order) {
    // Validate business data before calling the write command.
    return operations
            .insertById(OrderDocument.class)
            .one(order);
}
```

Usage:

```java
OrderDocument order = new OrderDocument(
        "order::1001", "customer::42", "NEW", 350_000L);

OrderDocument created = writer.createOrder(order);
```

If run again with the same ID while the document still exists, Couchbase rejects the `insert`. The exact Java exception depends on Spring Data's exception translation and the Couchbase SDK; in the application layer, distinguish **document already exists** from timeouts, lost connections, and permission errors.

### Why Not Check exists First and Then Upsert?

A common mistake:

```java
// DO NOT use this pattern to guarantee "create only".
if (!operations.existsById(OrderDocument.class).one(order.getId())) {
    operations.upsertById(OrderDocument.class).one(order);
}
```

Two threads can simultaneously see the ID as "not existing", then both call `upsert`. The later thread can overwrite the earlier one. Checking beforehand also adds an extra network round-trip.

Instead, **a single `insertById` command** letting Couchbase decide existence at write time is the clearest way to enforce this constraint. If you need to prevent business-level duplicates beyond the document ID, design an idempotency key, unique mapping, or appropriate transaction; insert only protects *a single key within a specific collection*.

### "Create Once" Does Not Mean "Process Request Once"

Suppose a client times out after sending `insert`. The server may have created the document successfully, yet the client never received the response. Retrying with the same ID gets an "already exists" error, but that **does not prove** whether the first attempt or another task created the document.

For APIs requiring idempotency, store a stable request identifier and verify the data/origin before returning a "succeeded" result. Avoid automatically changing the ID on retry because that can create two orders for a single request.

### Batch Insert

The fluent API for insert also supports a terminal accepting a collection of entities:

```java
java.util.List<OrderDocument> batch = java.util.List.of(
        new OrderDocument("order::1002", "customer::42", "NEW", 100_000L),
        new OrderDocument("order::1003", "customer::43", "NEW", 200_000L));

java.util.Collection<? extends OrderDocument> saved =
        operations.insertById(OrderDocument.class).all(batch);
```

Do **not** infer that this is an atomic transaction for the whole list. If some keys already exist or the network fails mid-way, check the error/partial-success behavior of your API version and design a reconciliation step. When business logic requires atomicity across multiple documents, use Couchbase's transaction mechanism instead of relying on `all(batch)`.

## 4. upsertById: Accepting a Full Snapshot and Allowing Overwrites

### Contract

> **Replace if the document exists; create new if it does not.**

`upsert` is suitable when the write source is authoritative for the **entire content** of the document; for example, a process syncing product state snapshots from a primary system, or an application-managed cache refresh.

```java
public OrderDocument synchronizeOrderSnapshot(OrderDocument snapshot) {
    // Only use when the snapshot is allowed to replace the entire document by ID.
    return operations
            .upsertById(OrderDocument.class)
            .one(snapshot);
}
```

The first run can create `order::1001`; subsequent runs with the same ID can replace all JSON fields mapped from the entity. Therefore, **upsert is not a merge operation that only updates supplied fields**.

### Risk of Overwriting from an Incomplete Entity

Suppose the current document is:

```json
{
  "customerId": "customer::42",
  "status": "PAID",
  "totalVnd": 350000
}
```

A consumer receives an event containing only `status: "SHIPPED"`, constructs a new entity with `customerId == null` and `totalVnd == 0`, and calls `upsertById`. This command can overwrite the document content with the stripped-down version; customer/total amount data is lost or altered unintentionally, depending on serializer rules.

**Alternative:** If only updating a few JSON paths, consider `mutateInById` (sub-document operation) with the appropriate paths. If business validation across the full state is needed, read the full entity, validate the state transition, and write back with CAS.

### Is Upsert Automatically Safe on Retry?

With the same ID, same payload, and no concurrent writes, repeating `upsert` generally brings the document to the same target JSON state. However, that is **snapshot outcome repeatability**, not a guarantee of exactly-once business processing:

- If another task just updated the document, a late upsert can overwrite newer data.
- If the write carries TTL or changing metadata, repeating it can alter expiration time or CAS.
- If there are side effects outside Couchbase (sending email, charging payment), repeating upsert does not make those side effects idempotent.
- On timeout, the write command's outcome state may be uncertain.

Do not treat `upsertById` by default as an "update with CAS check". If the requirement is "write only if the old version is still valid", an explicit optimistic concurrency mechanism is needed.

## 5. replaceById: Updating an Existing Document

### Contract

> **Replace content only when the document already exists at the target key.** Do not create a new document.

Example: only allow changing the status of an existing order. If the ID is wrong or the order was deleted, creating a new order from the update payload is undesirable behavior.

```java
import java.util.NoSuchElementException;

public OrderDocument changeStatus(
        String orderId, String desiredStatus) {

    OrderDocument current = operations
            .findById(OrderDocument.class)
            .one(orderId);

    if (current == null) {
        throw new NoSuchElementException(
                "Order not found: " + orderId);
    }

    // Validate transition against business rules before writing.
    current.setStatus(desiredStatus);

    return operations
            .replaceById(OrderDocument.class)
            .one(current);
}
```

Advantages:

1. `findById` reads the real document, including its fields and mapped `@Version`.
2. The service has a place to enforce business rules such as `PAID → SHIPPED`, disallowing `CANCELLED → SHIPPED`.
3. `replaceById` will not silently create a document when the key does not exist at write time.

**Key point:** The *read–check–replace* pattern still consists of multiple operations. Another thread can modify the document after the read step. When lost updates must be prevented, verify the CAS behavior of the replace branch and `@Version` on the Spring Data version in use. If a project uses optimistic locking mapping via `save`, reading an entity with `@Version` and then calling `operations.save(current)` is the path explicitly documented by Spring Data to receive an optimistic locking error when CAS changes. Do not conclude from the name `replaceById` alone that every case performs compare-and-swap.

### Two Commonly Confused Conditions

- **Existence condition:** "This document ID must exist" — the essence of `replaceById`.
- **Version condition:** "This document ID still has the **CAS I read**" — requires CAS/`@Version` control matching the operation's contract.

For example, two workers A and B both read an order with CAS X. A writes `status=PAID`, changing CAS to Y. B tries to write `status=CANCELLED` based on version X.

If B's operation writes without a CAS check, A's change can be lost even though the document still exists. If the operation requires CAS X, Couchbase rejects it when the current CAS is Y; Spring Data can translate the conflict into `OptimisticLockingFailureException`.

### Update Pattern with Optimistic Locking via save

When you want an example following the `@Version` mechanism explicitly documented in the Spring Data reference guide, you can write:

```java
public OrderDocument changeStatusWithCas(
        String orderId, String desiredStatus) {

    OrderDocument current = operations
            .findById(OrderDocument.class)
            .one(orderId);

    if (current == null) {
        throw new NoSuchElementException(
                "Order not found: " + orderId);
    }

    // Assume valid status transition has been checked.
    current.setStatus(desiredStatus);

    // With @Version having non-zero CAS: save uses the CAS-checked replace branch.
    return operations.save(current);
}
```

For an entity with `@Version`, `save` normally picks `insert` when version is absent/zero, or `replace` when version is non-zero. **Therefore, do not use `save` on a new entity with a blank version to guarantee "replace only if already exists".** In the pattern above, the existence condition is protected by reading an existing entity, and the write branch uses CAS when the version is valid. If the document is deleted and recreated between the two steps, the old CAS is no longer valid.

In high-contention business flows, when catching `OptimisticLockingFailureException`, re-read, re-check state, and re-apply logic. **Do not retry indefinitely with the same stale entity**.

## 6. A Service Class Combining All Three Write Intents

Group the three write approaches into a clear service interface, avoiding a generic `write(order)` method with ambiguous behavior:

```java
package com.example.orders;

import java.util.NoSuchElementException;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderWriteService {

    private final CouchbaseOperations operations;

    public OrderWriteService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    // Use case A: command to create a new order from API.
    public OrderDocument create(OrderDocument newOrder) {
        return operations
                .insertById(OrderDocument.class)
                .one(newOrder);
    }

    // Use case B: import full snapshot from an authorized overwrite source.
    public OrderDocument overwriteFromTrustedSource(
            OrderDocument snapshot) {
        return operations
                .upsertById(OrderDocument.class)
                .one(snapshot);
    }

    // Use case C: modify only an existing order.
    public OrderDocument replaceExistingStatus(
            String id, String newStatus) {

        OrderDocument existing = operations
                .findById(OrderDocument.class)
                .one(id);

        if (existing == null) {
            throw new NoSuchElementException(
                    "Order does not exist: " + id);
        }

        existing.setStatus(newStatus);

        return operations
                .replaceById(OrderDocument.class)
                .one(existing);
    }
}
```

This is illustrative code for write commands and does not yet contain all business validation/authorization. For `replaceExistingStatus`, if update conflicts must be rejected, integrate appropriate CAS control as in section 5 and test concurrency on the dependency version in use.

### Interpreting Three Real-World Requirements

| Requirement | Choice | Why |
| --- | --- | --- |
| `POST /orders` creates a new order; if ID already exists, must return conflict error | `insertById` | Couchbase checks duplicate key directly on the write command |
| Job rebuilds cart snapshots from primary source, allowed to create or replace current record | `upsertById` | Authorized to write full state regardless of whether key already exists |
| `PATCH /orders/{id}/status` affects only an existing order, must not create a new one | `replaceById` after reading and validating | Fails if key does not exist; needs CAS if concurrent writes occur |
| Two users edit the same order and neither must silently lose changes | Read + optimistic locking with `@Version`; write using CAS-enforcing branch | Existence condition alone is insufficient to protect version |
| Only change one field of a large JSON document | Consider `mutateInById` | Avoids replacing entire body; check CAS if contention exists |

Note that `PATCH` in REST **does not require** using sub-document; that is an HTTP API contract. The implementation can be read–modify–replace to enforce validation; the choice depends on document size, business rules, and concurrency.

## 7. Scope, Collection, and ID: Avoiding Writing the Right Command to the Wrong Place

The fluent API allows controlling the target location of the operation:

```java
OrderDocument created = operations
        .insertById(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .one(new OrderDocument(
                "order::1004", "customer::10", "NEW", 410_000L));
```

When the entity is already configured with `@Scope("commerce")` and `@Collection("orders")`, you usually do not need to call overrides every time. If different names are used, the command affects **a different collection**, where key `order::1004` may exist or not exist independently.

Do **not** confuse these conditions:

- `order::1004` exists in `commerce.orders`.
- `order::1004` exists in `archive.orders`.

Two documents with the same key string belonging to two different collections are two independent records. An insert command into the second collection is not guarded by key existence in the first collection.

In multi-tenant environments, scope/collection names are sensitive data-partitioning details. Do not trust client-supplied scope/collection strings without authentication and mapping the tenant to an allowed list.

## 8. TTL and Durability Across All Three Write Types

The fluent API supports adding appropriate policies on the write branches. These options **do not change the fundamental existence-condition semantics** of insert/upsert/replace.

### 8.1. Writing a Temporary Document with TTL

```java
import java.time.Duration;

OrderDocument temporary = operations
        .insertById(OrderDocument.class)
        .withExpiry(Duration.ofMinutes(30))
        .one(new OrderDocument(
                "order::demo-01", "customer::demo", "NEW", 0L));
```

After expiring, the document may no longer exist. A `replaceById` executed afterwards will fail; an `upsertById` can recreate it. This is a significant business difference for data with TTL.

The `upsertById` and `replaceById` branches also have `withExpiry(Duration)`. TTL is represented via expiry metadata, not a regular JSON field. When modifying a document that has an expiration:

- Determine whether to preserve the old expiry or set a new expiry.
- Check default rules and how `@Document(expiry = …)`, bucket expiry, operation options, and the SDK apply.
- Do not assume replace/upsert always preserves the existing document's TTL. If you want to *preserve expiry*, evaluate the option supported by the Couchbase Java SDK and Spring Data version in use.

Real orders typically need a dedicated retention policy; the 30-minute TTL in the example is for test data.

### 8.2. Durability When Writing Critical Data

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

OrderDocument created = operations
        .insertById(OrderDocument.class)
        .withDurability(DurabilityLevel.MAJORITY)
        .one(new OrderDocument(
                "order::1005", "customer::43", "NEW", 850_000L));
```

Similarly, `withDurability` can be configured on upsert/replace branches. The `MAJORITY` level makes the operation wait for corresponding durability acknowledgment from the cluster. Write latency may increase; the choice depends on topology, data requirements, and SLA.

**Durability does not solve:**

- Duplicate keys on `insert`.
- Lost updates when `upsert` overwrites newer state.
- SQL++ queries run right after a write before the index updates.
- Atomicity across multiple document writes.

Those are separate concerns handled by write conditions, CAS, scan consistency, or transactions.

## 9. Concurrency and Retries: Two Essential Scenarios

### Scenario A — Duplicate ID on Creation

```text
T1: insert("order::700", payload A) ───────► succeeds
T2: insert("order::700", payload B) ───────► key-already-exists error
```

This protects the key from being overwritten during creation. There is no need to call `existsById` to determine the final outcome.

### Scenario B — Lost Update When Writing Snapshots

```text
Initial: order::700 = {status: "NEW"}

T1 reads: status = "NEW", CAS = X
T2 reads: status = "NEW", CAS = X

T1 upserts: status = "PAID"      -> succeeds, CAS = Y
T2 upserts: status = "CANCELLED" -> may succeed, CAS = Z

Result: T1's change is no longer in the document.
```

Both T1 and T2 operating on a valid document does not protect the value T1 just wrote. In situations requiring synchronization:

1. Read the document along with the latest CAS.
2. Validate state transition rules against the freshly read data.
3. Write using an operation that enforces the corresponding CAS.
4. If an optimistic-lock conflict occurs, re-read and recompute business logic; perform a bounded retry or return HTTP 409 depending on the contract.

Use `@Version` so Spring Data maps CAS. Do not assign fake CAS values, do not treat CAS as a sequential counter, and do not blindly retry with a stale payload.

### On Timeout Errors: Do Not Equate Timeout with "Did Not Write"

A timeout or connection loss can happen **after** the server has already written successfully. Therefore:

- An `insert` retry hitting "key already exists" is not enough to conclude the original request failed.
- An `upsert` retry can refresh state/TTL, or overwrite a newer update that just arrived.
- A `replace` retry with an old CAS can be rejected because the previous attempt succeeded, or because someone else modified the document.

The API layer needs a request identifier, state verification on ambiguous outcomes, and a retry policy based on recoverable errors. Do not retry indefinitely or treat all exceptions identically.

## 10. Relationship with Indexes, SQL++ Queries, and Transactions

The three commands in this lesson are **KV operations by document ID**:

- No secondary index is needed to locate the document. This differs from `findByQuery` which uses SQL++.
- A successful write does not guarantee a SQL++ query using a secondary index sees the mutation immediately because indexes may update asynchronously.
- If stronger read-after-write queries are needed, consider scan consistency such as `REQUEST_PLUS` via the query API and measure latency. When the ID is known, `findById` is usually more suitable.
- Each single-document write command has its own atomic boundary per Couchbase KV semantics. **Two consecutive write commands on two documents do not automatically become a transaction**.
- When multiple documents must be updated concurrently or multiple cross-document conditions must be checked, study Couchbase Transactions, retry requirements, and ambiguous commit handling. Using `insertById`/`replaceById` individually does not provide multi-document atomicity.

For WebFlux applications, the corresponding methods on `ReactiveCouchbaseOperations` can return `Mono<OrderDocument>` and require subscription to execute:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import reactor.core.publisher.Mono;

public class ReactiveOrderWriter {
    private final ReactiveCouchbaseOperations operations;

    public ReactiveOrderWriter(ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Mono<OrderDocument> create(OrderDocument order) {
        return operations.insertById(OrderDocument.class).one(order);
    }

    public Mono<OrderDocument> synchronize(OrderDocument snapshot) {
        return operations.upsertById(OrderDocument.class).one(snapshot);
    }

    public Mono<OrderDocument> replaceExisting(OrderDocument order) {
        return operations.replaceById(OrderDocument.class).one(order);
    }
}
```

Reactive changes the execution model and error propagation, **not** the existence conditions of the three write types. Do not call `block()` on a WebFlux event loop just to obtain a synchronous entity.

## 11. Error Handling at the Application Layer

| Situation | Data Layer Expectation | Suggested API Contract |
| --- | --- | --- |
| Creating an existing ID with `insertById` | Duplicate / document exists error | HTTP 409 Conflict if it is a business conflict |
| `replaceById` with a non-existent ID | Document not found error | HTTP 404 if the target resource does not exist |
| CAS changed during update | Optimistic locking or CAS mismatch error | HTTP 409, asking to reload or perform controlled retry |
| `upsertById` from a source not allowed to overwrite | Command may succeed even if business-invalid | Block at validation/authorization before the command |
| Timeout, missing permissions, cluster error | Infrastructure exception or ambiguous outcome error | Log with context, retry by policy, do not equate with 404/409 |
| TTL expired the document | `replace` finds nothing; `insert/upsert` may create | Check retention policy and operation timing |

Exact exception names may vary by Spring Data version and Couchbase SDK error translation. In the service/controller layer, rely on the error types supported by your library version; do not catch every `Exception` and return `null`. Convert to HTTP responses only after classifying business errors vs. infrastructure errors.

**Sensible logging:** log operation type, ID, scope/collection, latency, retry count, and exception type; never log passwords, sensitive identifiers, or full payment payloads.

## 12. Hands-On Practice: Proving the Three Write Contracts Yourself

Prepare Couchbase Server and bucket `appdata` with scope `commerce`, collection `orders`; use test data. Build the service from the `OrderDocument` entity and `CouchbaseOperations` introduced above.

| Step | Operation | What to Observe |
| --- | --- | --- |
| 1 | `insertById` with non-existent ID `order::lab-1` | Creation succeeds |
| 2 | `insertById` again with the same ID | Existence error; old document is not overwritten |
| 3 | `upsertById` with ID `order::lab-1` and new payload | Document is replaced according to payload |
| 4 | `upsertById` with non-existent ID `order::lab-2` | New document is created |
| 5 | `replaceById` with ID `order::lab-missing` | Fails because no document exists |
| 6 | Read `order::lab-1`, modify status, `replaceById` | Content is replaced because the document exists |
| 7 | Two tasks concurrently read a `@Version` entity, then write in parallel with CAS | Observe the conflict and handling |
| 8 | Use `withExpiry(Duration.ofSeconds(30))` when creating a test document | Verify difference between replace and upsert after key expires |
| 9 | Use `withDurability(DurabilityLevel.MAJORITY)` | Observe latency and write acknowledgment mechanism |

**Passing criteria:**

1. Be able to predict the outcome of each operation under both "key already exists / does not exist" conditions.
2. Explain why `insertById` fits creating unique resources, while `upsertById` fits syncing snapshots allowed to overwrite.
3. Distinguish ***document exists*** from ***valid CAS***; do not treat `replaceById` as protection against all lost updates.
4. Know to check TTL, timeouts, and permissions before designing retries.
5. Clearly state why these three KV operations do not require a secondary index and do not replace multi-document transactions.

## Official References

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — Modeling Entities and optimistic locking](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html).
- [Spring Data Couchbase Javadoc — CouchbaseOperations](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/CouchbaseOperations.html).
- [Spring Data Couchbase Javadoc — ExecutableInsertByIdOperation](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableInsertByIdOperation.html).
- [Spring Data Couchbase Javadoc — ExecutableUpsertByIdOperation](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableUpsertByIdOperation.html).
- [Spring Data Couchbase Javadoc — ExecutableReplaceByIdOperation](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableReplaceByIdOperation.html).

> **Version note:** This lesson uses the modern fluent API style common in Spring Data Couchbase. Always consult the Javadoc for your exact locked library version before applying options or drawing specific conclusions about CAS, expiry, and exceptions. The examples are written to teach semantics and do not replace integration testing on a real cluster.

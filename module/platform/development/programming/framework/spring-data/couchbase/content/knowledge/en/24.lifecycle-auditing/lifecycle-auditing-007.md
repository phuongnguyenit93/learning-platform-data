# Role of the @Version Field in Distinguishing Creation and Updates in Spring Data Couchbase

An `OrderDocument` entity with ID `order::1001` **is not necessarily an already-existing document** in Couchbase. The application may generate the key itself before calling `save()`. If Spring Data checks only `@Id` and sees a non-null value, it may classify the entity as “being updated” even though this is actually the very first write. The consequence is not merely unpredictable write behavior: auditing may populate `@LastModifiedDate` without populating `@CreatedDate` or `@CreatedBy` as expected.

In **Spring Data Couchbase**, the `@Version` field serves two related yet distinct needs:

1. **Distinguishing new entities from existing entities in the mapping context** to select the processing branch and populate auditing metadata.
2. **Optimistic locking via CAS (Compare-And-Swap)** to prevent overwriting changes from another thread/application.

This lesson belongs to the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module. It covers entity state detection, how `@Version` participates in create/update operations, effects on repositories and `CouchbaseTemplate`, CAS conflicts, SQL++, multiple buckets/scopes/collections, reactive flows, transactions, and concrete test suites. This also forms the foundation for operating Couchbase applications with consistent data without mistaking auditing timestamps for committed state.

## 1. First: “new” has three different meanings

When calling an entity “new,” you could be referring to three distinct things:

| Concept | Question | Where it is answered |
| --- | --- | --- |
| **Entity newness** | Does Spring Data *evaluate this object* as never having been persisted? | `EntityInformation.isNew(...)` and mapping metadata. |
| **Physical key existence** | Does key `order::1001` exist **in the selected collection**? | Couchbase KV Service, e.g., `collection.exists(id)`. |
| **Business creation** | Is this the first time a business order is created, per authorized rules? | Service/domain command and business rules. |

These three values **do not automatically equate to one another**.

Example:

```text
Java:
  id      = "order::1001"
  version = 0
  status  = "NEW"

Couchbase:
  shop.commerce.orders
    key "order::1001": does not exist yet

Conclusion:
  Object has a non-null ID, yet is still a new entity.
```

Conversely, if the key already exists yet the application constructs a new JVM object with `version=0`, Spring Data may still **treat that object as new**. Newness classification is a **decision made from the object's metadata**, not a DB call checking existence on every `isNew` check.

**Security implication:** `@Version` does not replace authorization. An entity carrying a valid version does not prove the user has permission to write to that tenant or collection.

## 2. Spring Data's new-entity detection rules

Spring Data Commons follows a general rule: when an entity has a field annotated with `@Version`, the framework prioritizes that version field to determine `isNew`; without a version field, it defaults to checking the ID. If the entity implements `Persistable`, `isNew()` can provide custom logic.

### 2.1. Primitive long @Version

```java
@Version
private long version;
```

With primitive `long`:

- Default initial value `0L` → treated as **new**.
- Any value other than `0L` → treated as **not new** by the version check.

### 2.2. Wrapper Long @Version

```java
@Version
private Long version;
```

With wrapper `Long`:

- `null` → treated as **new**.
- Non-`null` value → treated as **not new** by the version check.

Therefore, you cannot mechanically apply “version equals 0 means new” to every type. If you use the wrapper type and initialize `version=0L`, new-state detection may differ from `null`.

### 2.3. No @Version

By default, the framework checks `@Id`:

- ID is `null` → entity is treated as **new**.
- ID is non-`null` → entity is treated as **not new**, unless another newness strategy is used.

This frequently causes confusion in Couchbase systems that pre-assign document IDs in the service. Spring Data Couchbase documentation emphasizes: **for auditing to detect creation accurately, the entity needs `@Version`**.

### 2.4. Quick classification table

| `id` | `version` | Declaration | Default newness evaluation |
| --- | --- | --- | --- |
| `null` | None | `@Id` only | New. |
| `"order::1"` | None | `@Id` only | Not new. |
| `"order::1"` | `0L` | `@Version long` | **New**. |
| `"order::1"` | Non-zero CAS | `@Version long` | Not new. |
| `"order::1"` | `null` | `@Version Long` | **New**. |
| `"order::1"` | Non-null CAS | `@Version Long` | Not new. |
| Any | Any | Custom `Persistable.isNew()` | Follows custom rule; must be tested. |

This table describes Spring Data **state detection**, not a guarantee that `save()` will succeed if the key physically exists, permissions are insufficient, or a write conflict occurs.

## 3. @Version in Couchbase is not a 1, 2, 3 counter

Couchbase assigns a **CAS** to every document. Whenever document content or metadata mutates, CAS can change. Reading a document with the Java SDK returns a `cas()` value. When replacing a document conditionally, the client sends the CAS it read; Couchbase rejects the mutation if the server currently holds a different CAS.

Spring Data Couchbase maps CAS onto the entity's `@Version` field when using supported read/write paths. Thus:

```java
@Version
private long version;
```

does **not** mean version becomes `1` after insert and `2` after update. CAS is an **opaque token**; it must not be interpreted as a counter or timestamp, nor manually modified to “mark an incremented version.”

### Visual comparison

```text
Counter-version system:
  v1 -> v2 -> v3

Couchbase:
  CAS=A -> CAS=B -> CAS=C

Valid conclusion:
  A, B, C represent distinct document states.
Invalid inferences:
  B == A + 1
  C indicates update count
  CAS increments monotonically like a wall clock
```

The SDK treats CAS as metadata. In a Spring Data entity, `@Version` preserves and applies that metadata for optimistic locking.

## 4. Declaring a sample entity with pre-assigned ID and @Version

Suppose the application has bucket `shop`, scope `commerce`, and collection `orders`:

```text
shop.commerce.orders
```

Entity:

```java
package example.shop.order;

import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String status;

    @Version
    private long version;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    public OrderDocument() {}

    public OrderDocument(String id, String status) {
        this.id = id;
        this.status = status;
    }

    public String getId() { return id; }
    public String getStatus() { return status; }
    public void setStatus(String value) { this.status = value; }

    public long getVersion() { return version; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
    public String getCreatedBy() { return createdBy; }
    public String getLastModifiedBy() { return lastModifiedBy; }
}
```

Couchbase annotations `@Scope` and `@Collection` in this example belong to `org.springframework.data.couchbase.repository`, not Spring bean scope. The document key can be set in the constructor, while `version` defaults to `0L`. A public setter for version is unnecessary: **application code should generally not modify CAS arbitrarily**.

Repository:

```java
package example.shop.order;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

An entity using nullable `Long version` can also fit depending on mapping/version support in your release; this lesson uses `long` because Spring Data Couchbase documentation uses it to illustrate optimistic locking.

## 5. Creation: having an ID does not mean updating

In Couchbase, keys are often chosen by the application:

```java
String id = "order::" + java.util.UUID.randomUUID();
OrderDocument order = new OrderDocument(id, "NEW");

OrderDocument saved = orderRepository.save(order);
```

Before save:

```text
id             = "order::<uuid>"
version        = 0
createdAt      = null
lastModifiedAt = null
```

When `@Version` holds the valid new-entity sentinel, Spring Data detects a new entity, auditing follows the creation branch, and save behavior follows the API semantics. After saving successfully through a supported pipeline, the returned entity carries the new CAS and populated creation fields.

### Distinguishing “does not exist” from “detected as new”

If the key **already exists** before calling save, merely having `version == 0` does not guarantee an overwrite will succeed. Exact behavior depends on the save API and Spring Data version; an insert fails when the key exists, while an unconditional upsert has different semantics.

Therefore, never treat this rule in code as a check for “this key has never existed in the DB.” When business rules forbid overwriting existing documents, use **insert semantics** or an appropriate transaction/guard, and handle duplicate keys explicitly.

## 6. Updates: @Version carries the CAS read from the server

Standard update flow:

```java
OrderDocument loaded = orderRepository
    .findById("order::1001")
    .orElseThrow();

long originalCas = loaded.getVersion();

loaded.setStatus("CONFIRMED");

OrderDocument saved = orderRepository.save(loaded);
```

For an entity loaded via a supported repository/Template:

- ID identifies the document in the **selected collection**.
- `@Version` is populated with the CAS observed on read.
- Save can pass that CAS as a precondition verifying the document **has not been modified by another party**.
- If the mutation succeeds, the new CAS is returned/updated via mapping.
- If another writer altered the document in the meantime, you may encounter `OptimisticLockingFailureException` or a corresponding translated exception.

**You do not need and should not** call `loaded.setVersion(originalCas + 1)`.

### Two-writer model

```mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant C as Couchbase

    A->>C: GET id -> CAS=X, status=NEW
    B->>C: GET id -> CAS=X, status=NEW
    A->>C: REPLACE id, CAS=X, status=CONFIRMED
    C-->>A: Success, CAS=Y
    B->>C: REPLACE id, CAS=X, status=CANCELLED
    C-->>B: CAS conflict
```

CAS prevents Writer B from **blindly overwriting** A's new state. It does not decide whether B is permitted to cancel the order; that is a domain rule to re-check after reloading the latest state.

## 7. How does @Version participate in auditing?

Spring Data auditing provides the annotations:

- `@CreatedDate`: timestamp when the entity was created.
- `@CreatedBy`: actor that created the entity.
- `@LastModifiedDate`: timestamp of the latest update/save via auditing.
- `@LastModifiedBy`: actor of the latest update.

The framework must know whether an entity is taking the **create or update branch** to populate the right fields. For Couchbase, store-specific docs emphasize that `@Version` prevents creations from being mistaken for updates.

### Scenario without @Version

```java
@Document
public class IncompleteOrder {

    @Id
    private String id;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;
}
```

If `id` is assigned before calling save, Spring Data may treat the entity as **not new** because ID is non-null. Auditing then may not populate `createdAt` via the creation branch as expected.

**Note:** the example above illustrates a **state detection** risk, not a claim that every version/API combination throws the same exception or executes the same mutation.

### Scenario with @Version

```java
@Version
private long version;
```

When a new entity has `version=0`, auditing has the signal needed to recognize creation even with a pre-assigned ID. Once reloaded after persistence, version/CAS differs from the new sentinel, allowing auditing to follow the update branch.

Expected outcomes:

| Field | On create | On update |
| --- | --- | --- |
| `createdAt` | Populated from `DateTimeProvider`. | Preserves creation timestamp. |
| `createdBy` | Populated from `AuditorAware`. | Preserves creating actor. |
| `lastModifiedAt` | Populated if `modifyOnCreate=true`. | Populated with update timestamp. |
| `lastModifiedBy` | Populated if `modifyOnCreate=true`. | Populated with updating actor. |
| `version` | Transitions from `0` to post-save CAS. | Transitions from read CAS to post-mutation CAS. |

Do not treat `createdAt` or `lastModifiedAt` as proof the mutation committed if a callback modified the JVM object and the subsequent KV command failed.

## 8. Enabling auditing and actor source

Minimal example for an imperative application:

```java
package example.shop.config;

import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing(auditorAwareRef = "orderAuditor")
public class OrderAuditConfiguration {

    @Bean("orderAuditor")
    AuditorAware<String> orderAuditor() {
        // Illustration only: in production, read actor from security context.
        return () -> Optional.of("service:order-api");
    }
}
```

In production, the actor source must reflect an authenticated principal or trusted job identity; never hardcode a real user for every operation. If only the two date fields are needed, Spring Data Commons allows omitting `AuditorAware`; `DateTimeProvider` still supplies timestamps.

### @Version and auditing are complementary, not interchangeable

- `@Version` supports **state detection + optimistic locking**.
- `@EnableCouchbaseAuditing` activates **metadata population**.
- `AuditorAware<T>` supplies the **actor**, not permissions.
- `DateTimeProvider` supplies **timestamps**, not TTL.

Adding `@Version` without enabling auditing **will not auto-populate the four audit fields**. Enabling auditing without a version field when pre-assigning IDs **will not reliably solve newness detection**.

## 9. Primitive long or wrapper Long?

Both declarations are common in Spring Data codebases, but you must understand the sentinel:

```java
// Common pattern in Couchbase:
@Version
private long version; // 0 when entity is new

// Nullable variant:
@Version
private Long version; // null when entity is new
```

### Trade-offs

| Option | Newness sentinel | Points to watch |
| --- | --- | --- |
| Primitive `long` | `0L` | Cannot represent null; aligns with official Couchbase examples. |
| Wrapper `Long` | `null` | Clearly expresses “no CAS yet,” but DTOs/mappers must not default it to `0L`. |
| No `@Version` | Evaluates `@Id` (default) | Easily confused with pre-assigned keys; lacks automatic optimistic locking. |

If your project uses custom mapping, constructor binding, or copies entities from JSON, inspect how the version field is restored. When using `Long`, never accept `0L` from a request as a “valid CAS” without understanding newness semantics.

### Do not arbitrarily change the type during schema migration

If an entity runs in production with `long version`, switching to `Long` requires testing create, read, update, CAS conflicts, auditing, and serialization. Even though CAS is metadata, changing the Java type affects mapping/null handling. Do not change it merely to make an API response look “cleaner.”

## 10. Version is not an ordinary business JSON property

Couchbase separates:

- **Document key**: ID in the collection.
- **Document content**: JSON payload.
- **Document metadata**: CAS and expiry.

Example:

```text
key:
  order::1001

content:
  { "_class": "example.shop.order.OrderDocument",
    "status": "CONFIRMED",
    "createdBy": "user:alice" }

metadata:
  CAS = opaque token
  expiry = per TTL policy
```

Under standard Spring Data mapping, `@Version` binds to CAS, not a JSON `version` field that clients write and increment themselves.

If you genuinely need a business revision like `invoiceRevision=4` or `schemaVersion=2`, create a **separate field**, define who increments it and why, and do not substitute `@Version`.

### When inspecting directly with the Java SDK

```java
var result = cluster.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .get("order::1001");

long cas = result.cas();
var body = result.contentAsObject();
```

Here `cas` comes from `GetResult`'s metadata; reading `body.getLong("version")` is not the standard way to inspect Spring Data's `@Version` when the JSON has no such field.

## 11. Distinguishing save, insert, replace, and upsert behavior

For creation vs. update decisions, API semantics also matter.

| API/intent | When key does not exist | When key already exists | Note |
| --- | --- | --- | --- |
| **Insert** | Creates document. | Rejected due to duplicate key. | Use when business rules allow creation only. |
| **Replace** | Rejected if key does not exist. | Replaces document, optionally checking CAS. | Use when business rules require an existing document. |
| **Upsert** | Creates. | Replaces. | Without a CAS guard, risks unintended overwrites. |
| **Repository `save(entity)`** | Follows state/version/framework strategy. | Follows state/version/framework strategy. | Do not naively equate with unconditional SDK upsert. |

**Do not infer from the name `save()` that every case is an unconditional upsert.** Spring Data Couchbase has its own mapping/version logic; test exact behavior on your dependency version.

Fluent Template example:

```java
// Explicit create-only intent.
OrderDocument created = couchbaseTemplate
    .insertById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one(order);

// Another API: upsert has create-or-replace semantics.
OrderDocument upserted = couchbaseTemplate
    .upsertById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one(otherOrder);
```

Both operations belong to Spring Data's entity API, yet CAS/metadata logic can differ. If business logic requires “update only if CAS matches,” use an API/semantics guaranteeing that and test with two concurrent writers.

### When to use repository.save?

Convenient for normal entity lifecycles with an ID and `@Version`. When you need explicit insert-only or replace-only control, the fluent Template or Java SDK can express intent more clearly, keeping in mind that direct SDK calls **do not execute Spring Data auditing callbacks**.

## 12. Risks of reconstructing an entity from an update DTO

Dangerous code pattern:

```java
// Client sends {"status": "CONFIRMED"}
// Server constructs a fresh object with only ID and status:
OrderDocument order =
    new OrderDocument(pathId, request.status());

// version is 0!
orderRepository.save(order);
```

Per state detection, this entity can be treated as **new**, even though the actual command is an update. Consequences can include:

- Taking the wrong newness/auditing branch, corrupting created fields.
- Executing a mutation inconsistent with business intent.
- Failing with a duplicate-document error if an insert-only operation is chosen.
- Failing to enforce optimistic locking because the previously read CAS was lost.

### Safer pattern: load → check → modify → save

```java
public OrderDocument confirmOrder(String id) {
    OrderDocument existing = orderRepository
        .findById(id)
        .orElseThrow(() ->
            new IllegalArgumentException("Order not found")
        );

    if (!"NEW".equals(existing.getStatus())) {
        throw new IllegalStateException(
            "Only NEW order can be confirmed"
        );
    }

    existing.setStatus("CONFIRMED");
    return orderRepository.save(existing);
}
```

This is a method inside a service with an injected repository; class boilerplate is omitted to focus on the idea. Before reading and writing, the service must perform appropriate authentication/authorization and tenant routing. CAS is preserved from the loaded entity, so another writer updating in between is detected.

### If the client sends If-Match/ETag

Some REST APIs use `If-Match` to guard UI updates:

- The token must bind to the **exact resource, tenant, and keyspace**.
- Never let clients pick an arbitrary CAS and inject it blindly into the entity.
- Compare the client's token against the current version per your API contract.
- After loading and checking ownership, permit mutation only if optimistic locking preconditions hold.

Design and test the protocol explicitly; never treat a client-supplied `version` field as proof of access permission.

## 13. Why must retries after a CAS conflict reload?

Suppose A and B both read an order in `NEW` state. A confirms it; B wants to cancel it.

If B hits a CAS conflict, repeating `save(staleEntity)` does not refresh CAS. Even if the conflict were somehow bypassed, cancellation may no longer be valid once confirmed.

Correct cycle:

```mermaid
flowchart TD
    A["Load entity + current CAS"] --> B["Authorize + domain validation"]
    B --> C["Apply command"]
    C --> D["Save with CAS"]
    D --> E{"Outcome?"}
    E -->|Success| F["Return committed result"]
    E -->|CAS conflict| G{"Retries left?"}
    G -->|Yes| H["Short backoff / record metric"]
    H --> A
    G -->|No| I["409 Conflict or domain handling"]
    E -->|Other error| J["Classify timeout/RBAC/resource"]
```

A well-behaved retry should:

1. Cap attempt count and total duration.
2. Reload the document rather than manually incrementing CAS.
3. Re-check business rules and permissions.
4. Keep mutations deterministic/idempotent by command ID if needed.
5. Never send emails/payments/broker messages inside callbacks prior to commit.
6. Distinguish CAS conflicts from ambiguous timeouts or infrastructure failures.

**Auditing side effect:** a callback may already have set `lastModifiedBy` on the stale object before the mutation failed. That does not prove the server document was updated by Bob.

## 14. Same ID across multiple collections: CAS and isNew belong to the keyspace

Couchbase keyspace is:

```text
bucket.scope.collection
```

Example:

```text
shop.commerce.orders        id=order::1001  CAS=A
shop.archive.orders_history id=order::1001  CAS=B
```

The two documents are **independent**, even with identical IDs. The CAS in the active collection **is not** the CAS in the archive.

### Common bug when copying entities

```java
OrderDocument loaded = orderRepository
    .findById("order::1001")
    .orElseThrow();

// Suppose we want to save to archive: DO NOT blindly copy current's CAS.
```

If you carry the entity with `version=A` into archive and call save, the framework may classify it as **not new** and pass a CAS unrelated to the archive document. The result can be a conflict, not-found error, or unintended semantics depending on the API path.

**Better design:**

- Separate the command that creates an archive document explicitly.
- Decide which metadata to preserve (original order creator) and which belongs to the archival action itself (archiving actor).
- Use a dedicated entity/archive DTO if schemas differ.
- Never reset CAS on a loaded live entity and treat it as a “safe copy”; construct a fresh object for the target document following your chosen insert strategy and test it.
- Verify independently using the SDK at the **exact `bucket.scope.collection`**.

If a multi-bucket app uses multiple `CouchbaseClientFactory`/Templates, calling `inScope` does not change a Template's bucket. That is a routing risk **outside** `@Version`'s scope.

## 15. Version in SQL++ and query projections

Two common read paths:

```java
// KV by ID:
OrderDocument order = orderRepository
    .findById("order::1001")
    .orElseThrow();

// SQL++ finder by property:
java.util.List<OrderDocument> confirmed =
    orderRepository.findByStatus("CONFIRMED");
```

The `findByStatus` finder is illustrative: your application repository interface must declare the method and have an appropriate index/query.

With KV by ID, Spring Data retrieves CAS from the get-result metadata. With SQL++, **to materialize a full entity and restore `@Version`**, the generated or custom query must return all info Spring Data expects, including ID/CAS or projections adhering to the version's mapping contract.

### Do not write a partial SELECT and assume version is valid

Reporting SQL++ example:

```sql
SELECT o.status, o.customerId
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "CONFIRMED";
```

Trying to map a result selecting only a couple of fields into a full `OrderDocument` can leave out required ID/CAS/auditing fields. Never `save()` a partial entity back as if it were a full loaded document for updates.

When only reporting is needed, use a **read-only DTO/projection**. When read-modify-write is needed, prefer loading the full entity via repository/Template by ID with valid CAS.

### Custom queries and mapping metadata

Spring Data Couchbase provides SpEL expressions for entity queries such as `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` in certain `@Query` forms, generating query clauses aligned with mapping requirements.

Illustrative example:

```java
import java.util.List;

import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderQueryRepository
        extends CouchbaseRepository<OrderDocument, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND status = $1")
    List<OrderDocument> findByStatusCustom(String status);
}
```

For queries with hardcoded `FROM` clauses or manual projections, verify the final SQL++ contains the right keyspace, type filter, and ID/CAS metadata rather than checking row count alone.

### CAS in SQL++

Couchbase SQL++ can return metadata via `META(alias).cas`:

```sql
SELECT META(o).id AS documentId,
       META(o).cas AS cas,
       o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE META(o).id = $documentId;
```

This is an illustrative query for **observing metadata**. It does not imply a field aliased `cas` automatically maps to `@Version` in every Spring Data release. For entity mapping, use framework-generated queries or the exact aliases/projections required by your converter.

## 16. Ensuring SQL++ queries see newly created records

KV `findById` and SQL++ finders do not share the same default consistency. A newly created document may be visible via KV while SQL++ does not see it yet because the secondary index is still catching up.

Do not conclude “`@Version` detected newness wrong” simply because a SQL++ finder returns an empty list immediately after insert.

Diagnostic steps:

1. Read the key directly in the collection using Java SDK KV.
2. Inspect the JSON and CAS metadata.
3. Read via repository `findById` on the exact keyspace.
4. Check the SQL++ query, indexes, type discriminator, and scan consistency.
5. For tests requiring read-after-write via Query Service, consider `REQUEST_PLUS` while accounting for index-wait latency.

### Indexes are not version constraints

SQL++ indexes speed up lookups by `status`/`customerId`, but do not turn `@Version` into a unique constraint on a JSON field. CAS applies to mutations on a **specific document**, not table-wide locking.

## 17. @Version does not replace transactions

CAS protects **a single document** from lost updates when writers supply the right CAS. A business operation may need to update multiple documents:

```text
shop.commerce.orders
shop.inventory.stock
shop.operations.outbox_events
```

Even if each entity has `@Version`, three independent `save()` calls **do not form an atomic transaction**. When all-or-nothing atomicity is required, use the transaction API supported by Couchbase and your Spring Data/SDK version, or an appropriate workflow/outbox design.

### Transaction callbacks can re-execute

With Java SDK transactions:

- Transaction lambdas can re-run upon contention.
- Never call payment APIs, send emails, or publish to brokers inside the lambda if side effects are non-idempotent.
- When using the SDK directly to write documents, **Spring Data entity callbacks/auditing do not run automatically**.
- If the command needs audit metadata, supply trusted actor/timestamps within that transaction path.

Do not take `version=0`, call `upsert` from the SDK, and expect Spring Data to populate `createdBy`; those are two separate pipelines.

## 18. TTL and metadata also affect CAS

TTL/expiry is document lifetime metadata on Couchbase Server. Mutating either content or metadata of a document can change its CAS.

Example:

- A reads document with CAS=X.
- B updates expiry or modifies content.
- A attempts replace with CAS=X.
- Server can detect a version mismatch.

That is the intended behavior of optimistic locking: metadata changes affect the validity of a previously read CAS. However, **`@CreatedDate` is not TTL**, and server-side document expiration **does not invoke** JVM auditing callbacks.

If a document expires between read and save, the outcome may be not-found/insert semantics rather than a CAS conflict. Classify errors accurately instead of treating every save failure as “someone else edited the order.”

## 19. When should you consider Persistable?

Spring Data Commons allows entities to implement `Persistable<ID>` to customize `isNew()`:

```java
import org.springframework.data.domain.Persistable;

public class CustomEntity implements Persistable<String> {

    @Id
    private String id;

    @org.springframework.data.annotation.Transient
    private boolean newEntity = true;

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    // Constructor / persistence lifecycle must manage newEntity.
}
```

This only **illustrates the Spring Data Commons mechanism**, not a complete production Couchbase entity. If using `Persistable`:

- Define how `newEntity` switches to `false` after successful load/save.
- Understand how auditing uses state detection.
- Keep `@Version`/CAS or equivalent concurrency control if preventing lost updates.
- Avoid persisting `isNew` as unwanted JSON data; consider `@Transient` and field/property access.
- Never let clients control `isNew` through request DTOs.
- Write dedicated integration tests for insert, update, CAS, and auditing.

For most Couchbase entities with pre-assigned IDs and optimistic locking, **using `@Version long` properly is simpler and easier to control** than managing a manual newness flag.

## 20. Reactive repositories: same rules, different execution

Reactive entities use `@Version` identically to imperative ones. However, `ReactiveCouchbaseRepository.save(entity)` builds a publisher; execution happens only upon subscription.

Example:

```java
import reactor.core.publisher.Mono;

Mono<OrderDocument> result =
    reactiveOrderRepository.save(
        new OrderDocument("order::" + java.util.UUID.randomUUID(), "NEW")
    );
```

Do not simply create the `Mono` and assert the original entity has non-zero version; an unsubscribed publisher proves nothing about write completion.

### Using StepVerifier

```java
import reactor.test.StepVerifier;

StepVerifier.create(
        reactiveOrderRepository.save(
            new OrderDocument(
                "order::" + java.util.UUID.randomUUID(),
                "NEW"
            )
        )
    )
    .assertNext(saved -> {
        org.junit.jupiter.api.Assertions.assertNotEquals(
            0L, saved.getVersion()
        );
    })
    .verifyComplete();
```

This is a **test snippet inside a class with the reactive repository bean**, not a standalone runnable example; it needs Testcontainers/test cluster and configured bucket/scope/collection. Follow up by reading CAS metadata with the SDK to verify server state.

### Reactive retry

```java
reactiveOrderRepository.save(entity)
    .retry(2);
```

`retry(2)` is only Reactor error retry; it **does not reload the entity or refresh CAS**. If the server reports a conflict, re-running `save(entity)` with the stale version will keep failing. Structure the pipeline as **load → domain check → mutate → save** with bounded attempts, while guarding against duplicate side effects on resubscription.

Reactive auditing requires `@EnableReactiveCouchbaseAuditing` and a matching `ReactiveAuditorAware<T>` when tracking created/modified actors. Never use mutable `ThreadLocal` as the user source across concurrent reactive pipelines.

## 21. Quick test with Spring Data: create → update

A minimal integration test should verify both state detection and metadata.

Setup:

- `OrderDocument` with `@Version long` and the four auditing annotations.
- `@EnableCouchbaseAuditing` enabled.
- `AuditorAware<String>` returning an intentional actor.
- Bucket `shop`, scope `commerce`, collection `orders` exist.
- Spring-managed repository, not mocked.

JUnit example:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class OrderVersionIT {

    @Autowired
    OrderRepository orderRepository;

    @Test
    void assignedIdWithZeroVersionIsCreatedThenUpdated() {
        String id = "it::order::" + UUID.randomUUID();

        OrderDocument fresh = new OrderDocument(id, "NEW");

        // Default primitive value signals a new entity.
        assertEquals(0L, fresh.getVersion());

        OrderDocument created = orderRepository.save(fresh);

        assertNotEquals(0L, created.getVersion());
        assertNotNull(created.getCreatedAt());

        long firstCas = created.getVersion();

        OrderDocument loaded = orderRepository
            .findById(id)
            .orElseThrow();

        assertEquals(firstCas, loaded.getVersion());

        loaded.setStatus("CONFIRMED");
        OrderDocument updated = orderRepository.save(loaded);

        assertNotEquals(firstCas, updated.getVersion());
        assertEquals(
            created.getCreatedAt(),
            updated.getCreatedAt()
        );
    }
}
```

**This is a test skeleton:** it requires `@SpringBootTest`/appropriate context, Testcontainers or a test cluster, and provisioned data. If auditing uses a custom `DateTimeProvider`, time assertions must match its configuration. Tests may need key cleanup afterward when sharing a cluster.

## 22. Testing CAS conflicts with two independent reads

This test verifies version actually prevents lost updates:

```java
@Test
void staleCopyMustNotOverwriteAnotherWriter() {
    String id = "it::stale::" + UUID.randomUUID();

    orderRepository.save(new OrderDocument(id, "NEW"));

    OrderDocument writerA =
        orderRepository.findById(id).orElseThrow();

    OrderDocument writerB =
        orderRepository.findById(id).orElseThrow();

    long initialCas = writerB.getVersion();

    writerA.setStatus("CONFIRMED");
    orderRepository.save(writerA);

    writerB.setStatus("CANCELLED");

    org.junit.jupiter.api.Assertions.assertThrows(
        org.springframework.dao.OptimisticLockingFailureException.class,
        () -> orderRepository.save(writerB)
    );

    OrderDocument stored =
        orderRepository.findById(id).orElseThrow();

    assertEquals("CONFIRMED", stored.getStatus());
    assertNotEquals(initialCas, stored.getVersion());
}
```

This example belongs in the same test class with the repository and JUnit imports; across versions, exact exception translation may vary. If supporting multiple versions, inspect the cause chain rather than **catching every exception and passing the test**.

Add a negative test: save a fresh instance with the same ID and `version=0` and verify the application **does not silently overwrite** the existing order per your designed policy.

## 23. Independent oracle using the Couchbase Java SDK

Tests that only save and find through the same repository can miss keyspace mapping or data conversion bugs. Read directly via the SDK:

```java
import com.couchbase.client.java.kv.GetResult;

var collection = sdk.bucket("shop")
    .scope("commerce")
    .collection("orders");

GetResult result = collection.get(id);

long actualCas = result.cas();
var json = result.contentAsObject();

assertEquals("CONFIRMED", json.getString("status"));
assertEquals(actualCas, stored.getVersion());
```

**Import note:** Couchbase Java SDK's `GetResult` lives in `com.couchbase.client.java.kv`. Use the matching SDK version and compare `result.cas()` with the `@Version` field materialized by Spring Data from **the same document in the same keyspace**.

### Testing multiple collections

Seed the same ID in two collections:

```text
shop.commerce.orders        -> status=CURRENT, CAS=A
shop.archive.orders_history -> status=ARCHIVED, CAS=B
```

Use repositories/Templates to read each collection and the SDK to cross-check CAS. Never assert only matching IDs; assert both **status and keyspace** to catch misrouting.

### Testing mapping when using SQL++

If code uses a SQL++ finder to load entities and then save them, add a test asserting `loaded.getVersion()` equals the CAS read by the SDK. For projections/DTOs lacking metadata, never treat them as complete instances safe for updates.

## 24. Testing wrong auditing branch when @Version is omitted

This is a valuable experiment demonstrating `@Version`'s role.

Create a test entity:

```java
@Document
public class OrderWithoutVersion {

    @Id
    private String id;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant modifiedAt;

    // Constructor/getters/setters per mapping convention.
}
```

Give this entity a pre-assigned ID; compare against the `@Version` entity when saving in a test. Couchbase documentation warns **creation auditing** can take the wrong branch when version is absent.

However, do not force a test to assert one specific insert/update DB behavior across every release. A unit test demonstrating newness from entity metadata combined with integration tests on the proper versioned entity suffices; for exact exception expectations, check your specific version.

**Never run this test against a production bucket**, as it can leave documents missing created audit metadata.

## 25. Testing robustness across multiple write entrypoints

In real systems, entities may be written by:

| Write path | Automatic Spring Data newness/auditing? | Testing |
| --- | --- | --- |
| `CouchbaseRepository.save(entity)` | Follows configured mapping/lifecycle. | Create/update/CAS/audit. |
| `CouchbaseTemplate.insertById/upsertById(entity)` | Uses entity mapping, though API semantics differ. | Separate insert/upsert; metadata. |
| `ReactiveCouchbaseRepository.save(entity)` | Uses reactive pipeline. | `StepVerifier` + SDK CAS. |
| Java SDK `collection.upsert(id, json)` | **Does not** run Spring Data callbacks/auditing. | SDK oracle and dedicated policy. |
| SQL++ `UPDATE ... SET ...` | **Does not** invoke `EntityCallback` per entity. | Post-DML metadata/CAS, query consistency. |
| Import/ETL/XDCR | Does not run JVM auditing. | Data quality/migration tests. |
| Server TTL expiry | Not a Spring Data save/delete. | Test expiry policy. |

Crucially, `@Version` **does not force other clients** to respect the Java entity's CAS. If an SDK client runs an unconditional upsert, it can replace the document without Spring Data's optimistic locking; CAS still changes, so a subsequent repository save can detect the conflict.

## 26. Common errors and how to diagnose them

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Entity has ID but creation audit is null | Missing `@Version`; Spring Data treats non-null ID as not new. | Add/test `@Version long`, inspect auditing config. |
| `version=0` on new entity | Primitive newness sentinel, not server CAS. | Save through supported pipeline and inspect returned CAS. |
| `Long version=0L` yet expected `isNew=true` | Wrapper uses `null` as newness sentinel per Commons. | Initialize as `null` and test. |
| Version does not increment 1, 2, 3 | CAS is opaque metadata. | Compare with equality/inequality, never add 1. |
| Stale save throws `OptimisticLockingFailureException` | Another writer mutated the document. | Reload → validate → bounded retry. |
| Save from partial DTO fails or corrupts auditing | Built new entity with ID but lost CAS/version. | Load full entity before modifying/saving. |
| `@CreatedBy` changes on update | Wrong newness, DTO overwrites created fields, or custom callback. | Check version/auditor/mapper and lifecycle. |
| Saving to archive fails with CAS error | Copied version from live collection to archive. | Create archive entity with insert semantics, never reuse CAS. |
| SQL++ finder returns `version=0` | Incomplete projection/metadata. | Check query mapping/type discriminator/`META` cas; use full entity select. |
| SDK upsert omits `createdAt` | SDK bypasses auditing. | Add audit policy for SDK path or use Spring Data. |
| CAS conflict after TTL change | CAS changes when metadata changes. | Classify expiry/mutation, reload fresh CAS. |
| SQL++ finder misses newly written document | Index/scan consistency lag. | Check KV, index readiness, `REQUEST_PLUS` if needed. |
| Save/find test passes yet targets wrong collection | Both operations target the same wrong keyspace. | SDK oracle reads the exact `bucket.scope.collection`. |
| Event callback modified entity yet DB unchanged | Mutation failed after callback. | Verify commit outcome, not just JVM state. |
| Retries send duplicate emails on CAS conflict | Side effect placed in pre-save callback. | Move to outbox/worker with idempotency. |
| Multi-document transactions not atomic | Multiple independent `save()` calls do not form a transaction. | Use appropriate transaction API or workflow/outbox. |

### Practical debugging order

1. Identify the **exact `bucket.scope.collection`** and document ID.
2. Check whether the entity has `@Version` (`long` vs. `Long`).
3. Log version/ID state **before save**, without logging sensitive data.
4. Check whether the entity is newly instantiated or loaded from repository/Template.
5. Verify auditing is enabled and actor/time providers are correct.
6. On failure, classify DocumentExists/NotFound/CAS/permissions/timeout.
7. Read directly with the SDK: does the key exist, what is the body, and what is the CAS?
8. If using SQL++, inspect query projection, keyspace, indexes, and consistency.
9. Under concurrent writers, check load-update-write flow and retry policy.
10. When fixing code, add two-writer tests and audited create/update tests.

## 27. Applied questions

**Question 1.** A new entity has ID `"order::1001"` and `@Version long version=0`. Can Spring Data treat it as new?

**Answer:** Yes. With a primitive version, `0` is the newness sentinel per Spring Data Commons, regardless of the non-null ID.

**Question 2.** An entity has `@Version Long version=0L`. Can you assume it is treated as new like primitive `long=0`?

**Answer:** You should not. With wrapper versions, `null` is the newness sentinel per Commons rules; verify exact behavior on your version and API.

**Question 3.** How does `@Version` help auditing?

**Answer:** It gives the framework the signal to distinguish create vs. update when IDs are pre-assigned; omitting version often causes creation to be treated as an update and skips creation audit metadata.

**Question 4.** Is CAS being 12 after insert and 13 after update a Couchbase rule?

**Answer:** No. CAS is an opaque token; values should only be compared for version equality/state mismatch, not arithmetic progression.

**Question 5.** Two entities in two collections share the same ID. Can CAS be copied from live to archive?

**Answer:** No. CAS belongs to the document in its specific keyspace. Copying to another collection requires an explicit create/insert strategy and metadata verification.

**Question 6.** A service handles a PATCH request by creating a new entity with only ID and status. Why is that error-prone?

**Answer:** The new entity loses CAS and may be treated as new even though the operation is an update; load the existing document, merge, validate, and save with CAS.

**Question 7.** A stale save hits a CAS conflict—should you immediately retry that same object three times?

**Answer:** No. Reload fresh state, re-check the command and domain rules, and only then retry within bounds.

**Question 8.** Can a SQL++ query doing only `SELECT status` safely produce an entity for updates?

**Answer:** Never assume so. It may omit document ID, CAS, and metadata needed for full entity mapping; use a DTO or load the full entity.

**Question 9.** When the SDK upserts JSON directly, do `@Version` and `@CreatedDate` on the Java entity operate automatically?

**Answer:** No. CAS is still managed by Couchbase on the server, but Spring Data callbacks/auditing do not run for direct SDK writes.

**Question 10.** A callback sets `lastModifiedBy=bob` and then the save fails. Should Bob be considered the last modifier?

**Answer:** No. In-memory JVM metadata before commit does not prove the DB accepted the mutation.

**Question 11.** Does adding `@Version` alone create a multi-document transaction?

**Answer:** No. It provides optimistic concurrency for that single document; multi-document atomicity requires dedicated transactions/workflows.

**Question 12.** Why should tests compare the Java SDK's CAS against the Spring Data entity?

**Answer:** It provides an independent oracle confirming version mapping works and targets the right collection, avoiding tests where save and find both silently target the wrong route.

## 28. Code review and operations checklist

- [ ] Couchbase entities with pre-assigned IDs using auditing include `@Version`.
- [ ] Explicitly chose `long` vs. `Long`, understanding `0`/`null` newness sentinels.
- [ ] `id != null` is not treated as proof a document exists.
- [ ] `@Version` is never incremented manually or exposed as a business revision.
- [ ] Auditing `@CreatedDate/@CreatedBy` and `@LastModifiedDate/@LastModifiedBy` tested separately for create vs. update.
- [ ] `@EnableCouchbaseAuditing`/reactive auditing enabled with a trusted actor provider.
- [ ] ID, created fields, and version are never bound arbitrarily from request DTOs.
- [ ] Updates follow load → authorize → domain validate → modify → save.
- [ ] PATCH merges into a full loaded entity rather than overwriting the document from a partial DTO.
- [ ] CAS conflicts classified and handled with bounded reload/retry.
- [ ] No messages/emails/payments sent inside callbacks that can re-run.
- [ ] Negative test covers two writers reading the same CAS.
- [ ] Test covers duplicate-key rejection on create-only.
- [ ] Migration tests cover legacy data/nullable versions.
- [ ] SQL++ finder/projection tests exist if entities are loaded via queries instead of KV.
- [ ] Java SDK oracle tests verify CAS metadata in the exact keyspace.
- [ ] Multi-bucket/scope/collection code never copies CAS across distinct target documents.
- [ ] Reactive paths use subscribers/`StepVerifier` and never blindly retry stale versions.
- [ ] Direct Java SDK writes and SQL++ DML have dedicated concurrency/audit policies.
- [ ] TTL/expiry, transactions, and outbox are not confused with `@Version`.
- [ ] Logs/metrics separate duplicate key, not-found, CAS conflict, and infrastructure errors.
- [ ] QA does not rely solely on mocked repository unit tests; integration tests run against real Couchbase.
- [ ] Exact behavior verified against resolved Spring Data Couchbase and Spring Data Commons versions.

## 29. Summary

**`@Version` in Spring Data Couchbase acts as both a newness signal and a CAS carrier.** When an entity has a pre-assigned document ID, `long version=0` lets the framework recognize a new object and populate `@CreatedDate/@CreatedBy`. Once persisted and loaded via Spring Data, `version` carries the server CAS, enabling stale-write detection and preventing lost updates.

The key takeaway is that **entity newness is not identical to physical key existence**. Never use version to infer permissions, never reuse CAS across collections, never increment CAS like a counter, and never reconstruct update entities from partial DTOs in a way that drops version. Test create → update → stale-writer scenarios and cross-check CAS and JSON via the Java SDK in the exact `bucket.scope.collection`. Direct SDK/SQL++ paths require separate auditing and concurrency rules, and external non-DB side effects must be orchestrated with workflows/outboxes when reliability matters.

## References

1. [Spring Data Couchbase — Entity Modeling: Optimistic Locking & Auditing](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version long` CAS mapping and version requirement for creation auditing.
2. [Spring Data Commons — Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html): precedence of `@Version`, `@Id`, and `Persistable.isNew()`; primitive `0` vs. wrapper `null`.
3. [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): `CreatedDate/CreatedBy/LastModifiedDate/LastModifiedBy`, auditor and date providers.
4. [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `insertById`, `upsertById`, queries, and CAS across operations.
5. [Spring Data Couchbase — Repository Reference](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository CRUD and SQL++ finders.
6. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `GetResult.cas()`, replace with CAS, conflict retries, and expiry.
7. [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): optimistic locking and CAS lifecycle.
8. [Spring Data Commons — Persistable Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Persistable.html): custom `isNew()` and `getId()`.
9. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): keyspace routing and template/repository scope selection.

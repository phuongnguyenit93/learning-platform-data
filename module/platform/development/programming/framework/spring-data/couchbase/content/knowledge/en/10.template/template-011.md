# Accessing the Java SDK via Client Factory When Low-Level Features Are Needed

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the responsibilities of `CouchbaseRepository`, `CouchbaseOperations`/`CouchbaseTemplate`, and the **Couchbase Java SDK**.
2. Obtain `Cluster`, `Bucket`, `Scope`, and `Collection` managed by Spring Data through `CouchbaseClientFactory`, without opening a second connection per request.
3. Select the exact bucket/scope/collection when calling lower-level APIs, recognizing the boundaries affected by `CouchbaseClientFactory.withScope(…)` and `getCollection(…)`.
4. Use SDK APIs when there is a clear need: sub-document reads/writes, CAS, preserving TTL, durability, custom timeouts, parameterized raw SQL++, or async/reactive access.
5. Understand the consequences of bypassing entity converters: JSON field names, ID/CAS metadata, `@Version`, lifecycle callbacks, type control, and exception translation.
6. Define boundaries for transactions, idempotency, access permissions, and resource cleanup responsibility when mixing high-level APIs with the SDK.

**Scope:** The `SPRING_DATA_COUCHBASE` module focuses on building the Couchbase data access layer via document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries—covering bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive API choices to ensure performance, consistency, and operability. This lesson in the **Template** chapter clarifies how to drop down to the SDK **intentionally** while keeping Spring Data infrastructure as the primary connection and mapping manager.

> **Core takeaway:** Accessing the SDK through the client factory expands your toolkit; it is **not** a shortcut to replace all of Spring Data. Before each SDK usage, answer: "Which feature do Template/repository lack?", "Who holds the connection?", "Who maps JSON and metadata?", and "Does this command participate in the intended transaction?".

## 1. Three Access Layers and API Selection Criteria

In a Spring Data Couchbase application, you typically encounter three layers:

| Layer | Commonly Used Objects | Best Suited When | What You Must Manage Yourself |
| --- | --- | --- | --- |
| Repository | `CouchbaseRepository<T, ID>`, reactive repositories | Stable CRUD/queries, paging, projections | Business rules and transaction boundaries |
| Template | `CouchbaseOperations`, `CouchbaseTemplate` | Fluent CRUD, dynamic queries, mutation/query options, entity mapping | Queries, scope/collection overrides, error handling |
| Couchbase Java SDK | `Cluster`, `Collection`, `GetOptions`, `MutateInOptions`, `QueryOptions` | Specialized KV/sub-document features or low-level options | JSON/metadata, SDK errors, CAS, TTL, timeouts, transaction context |

Examples of corresponding tasks:

```java
// Repository: find entity when ID is known.
OrderDocument order = repository.findById(id).orElseThrow();

// Template: explicitly control KV operation and entity mapping.
OrderDocument mapped = operations.findById(OrderDocument.class)
        .one(id);

// SDK: fetch only a single path inside JSON and CAS metadata.
LookupInResult partial = sdkCollection.lookupIn(
        id, java.util.List.of(LookupInSpec.get("status")));
String state = partial.contentAs(0, String.class);
long cas = partial.cas();
```

The variables `repository`, `operations`, and `sdkCollection` merely illustrate the three layers; full code retrieving the SDK collection from the factory follows in the next section.

**Selection rule:** If you need to read/modify a full entity with `@Field`, `@Version`, and callbacks, start with Repository/Template. If you only need to modify one JSON field with `MutateInOptions.preserveExpiry(true)` or set a non-default `GetOptions.timeout(…)`, the SDK can express it more directly.

```mermaid
flowchart TD
    A["Use case needs Couchbase access"] --> B{"Does Repository suffice?"}
    B -- "Yes" --> C["Repository"]
    B -- "No" --> D{"Does Template suffice?"}
    D -- "Yes" --> E["CouchbaseOperations / Template"]
    D -- "No" --> F["CouchbaseClientFactory"]
    F --> G["Obtain managed Cluster / Scope / Collection"]
    G --> H["Use only the needed SDK API"]
    H --> I["Manage JSON, metadata, errors, and lifecycle"]
```

## 2. What Is CouchbaseClientFactory and What Does It Manage?

`CouchbaseClientFactory` resides in package `org.springframework.data.couchbase`. It is the access path to **framework-managed SDK instances and resources**; you do not need to call `Cluster.connect(…)` whenever low-level operations are needed.

### 2.1. Core Factory API

According to Spring Data Couchbase Javadoc, the interface provides:

| API | Result | Meaning |
| --- | --- | --- |
| `getCluster()` | `com.couchbase.client.java.Cluster` | Cluster-level SDK client |
| `getBucket()` | `Bucket` | Bucket bound to the factory |
| `getScope()` | `Scope` | Scope bound to the factory |
| `getCollection(String name)` | `Collection` | Collection named `name` inside **the factory's scope** |
| `getDefaultCollection()` | `Collection` | Default collection within the factory's scope |
| `withScope(String scopeName)` | `CouchbaseClientFactory` | Factory view switched to another scope, **still in the same bucket** |
| `getExceptionTranslator()` | `PersistenceExceptionTranslator` | Helper for translating persistence-layer exceptions |
| `close()` | `void` | Closes resources owned by the factory: **never call from shared services** |

**Key point to remember:** One `CouchbaseClientFactory` is bound to **one bucket**. `withScope` does not change the bucket, and `getCollection("orders")` only selects a collection inside the active factory's scope. If an application genuinely uses multiple buckets, configure dedicated client factories/templates per bucket; do not append `.withBucket(…)` because the interface has no such method.

### 2.2. Obtaining the Factory from CouchbaseOperations

This ensures SDK access shares the same configuration source as the existing Template:

```java
import org.springframework.data.couchbase.CouchbaseClientFactory;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Component;

@Component
public class CouchbaseSdkAccess {

    private final CouchbaseClientFactory factory;

    public CouchbaseSdkAccess(CouchbaseOperations operations) {
        this.factory = operations.getCouchbaseClientFactory();
    }

    public com.couchbase.client.java.Cluster cluster() {
        return factory.getCluster();
    }

    public com.couchbase.client.java.Collection orders() {
        return factory.withScope("commerce")
                .getCollection("orders");
    }
}
```

`CouchbaseOperations.getCouchbaseClientFactory()` returns the Template's underlying factory. When an application uses multiple Templates/buckets, inject the **exact** `CouchbaseOperations` for the business context. Do not rely implicitly on bean naming or a default bucket in multi-source systems.

### 2.3. Two Equivalent Ways to Select a Collection

```java
CouchbaseClientFactory factory =
        operations.getCouchbaseClientFactory();

// Use scope-bound factory.
com.couchbase.client.java.Collection a =
        factory.withScope("commerce").getCollection("orders");

// Navigate from the managed SDK Bucket.
com.couchbase.client.java.Collection b =
        factory.getBucket().scope("commerce").collection("orders");
```

Both resolve to `appdata.commerce.orders` if the factory is bound to bucket `appdata`. Never assume `factory.getCollection("orders")` always selects `commerce.orders`: that is only true when the **factory's current scope** is `commerce`.

### 2.4. Lifecycle: Borrow the Handle, Never Close It Yourself

The factory and SDK clients normally belong to the Spring container lifecycle. Services or adapters only **reuse** them:

- **Do not** create a new `Cluster.connect(…)` on every request unless an explicit independent client architecture is intentionally managed.
- **Do not** call `factory.close()`, `factory.getCluster().disconnect()`, or shut down the environment from a request-handling method; doing so breaks other requests sharing the client.
- `withScope("commerce")` returns a factory view; do not close that view yourself when it shares framework-managed SDK instances. Let Spring manage resource shutdown.
- You can retain a shared `Collection` handle inside an adapter when scope/collection are fixed; the handle is not a separate TCP connection requiring closing after every command.

If bootstrapping a client yourself outside Spring, **the exact code** that created it must manage shutdown at the application level; never mix these two ownership models arbitrarily.

## 3. Entity Mapping and Sample Data

Suppose an inventory system uses bucket `appdata`, scope `commerce`, collection `inventory`. Document ID: `sku::P1001`.

Illustrative JSON document:

```json
{
  "_class": "com.example.stock.InventoryDocument",
  "tenantId": "tenant-42",
  "sku": "P1001",
  "available_qty": 18,
  "state": "ACTIVE",
  "updatedBy": "inventory-sync"
}
```

`_class` is an example of type metadata that Spring Data may add depending on converters and configuration. Document ID `sku::P1001` and CAS live in Couchbase metadata; they are not necessarily JSON fields.

Entity:

```java
package com.example.stock;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("inventory")
public class InventoryDocument {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String sku;

    @Field("available_qty")
    private long availableQty;

    @Field
    private String state;

    @Field
    private String updatedBy;

    @Version
    private Long version;

    public InventoryDocument() {}

    public String getId() { return id; }
    public void setId(String value) { id = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }

    public long getAvailableQty() { return availableQty; }
    public void setAvailableQty(long value) { availableQty = value; }

    public String getState() { return state; }
    public void setState(String value) { state = value; }

    public String getUpdatedBy() { return updatedBy; }
    public void setUpdatedBy(String value) { updatedBy = value; }

    public Long getVersion() { return version; }
}
```

With Template, Spring Data maps JSON `available_qty` to Java `availableQty`. When using SDK `lookupIn` or `mutateIn`, pass the **actual field path inside JSON**, i.e., `"available_qty"`, not `"availableQty"`.

`@Version` maps CAS to protect optimistic locking when using supported Spring Data operations. The raw SDK does **not** automatically invoke Spring Data converters to populate or update the entity's `version` field. If an adapter modified the document via the SDK, any previously read entity holding the old CAS becomes stale and must be re-read before the next write.

## 4. Start with Template: Do Not Drop Down to the SDK Unnecessarily

Suppose you just need to check inventory by ID and update the entire entity with CAS:

```java
import java.util.NoSuchElementException;

import org.springframework.data.couchbase.core.CouchbaseOperations;

public InventoryDocument changeStateWithTemplate(
        CouchbaseOperations operations,
        String id,
        String newState) {

    InventoryDocument current = operations
            .findById(InventoryDocument.class)
            .one(id);

    if (current == null) {
        throw new NoSuchElementException("SKU does not exist: " + id);
    }

    current.setState(newState);
    return operations.save(current);
}
```

Advantage: Spring Data manages `@Field` mapping, `@Id`/`@Version` metadata, and `save`'s optimistic locking. There is no need for raw `JsonObject` just to change a simple status when the full entity and domain rules are already in place.

However, when a document is large and only **one path** needs updating, or you want to combine `preserveExpiry`, per-operation timeouts, and KV-level CAS, the SDK sub-document API is worth considering.

## 5. Reading Partial JSON with lookupIn

The sub-document API lets you fetch only needed JSON paths instead of requesting the entire document. It is a key-value operation by ID and **does not require a secondary index**.

### 5.1. Example Retrieving Quantity and Status

```java
package com.example.stock;

import java.util.List;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import org.springframework.data.couchbase.CouchbaseClientFactory;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Repository;

@Repository
public class InventorySubdocReader {

    private final Collection inventory;

    public InventorySubdocReader(CouchbaseOperations operations) {
        CouchbaseClientFactory factory =
                operations.getCouchbaseClientFactory();

        this.inventory = factory
                .withScope("commerce")
                .getCollection("inventory");
    }

    public InventorySnapshot load(String documentId) {
        LookupInResult result = inventory.lookupIn(
                documentId,
                List.of(
                        LookupInSpec.get("available_qty"),
                        LookupInSpec.get("state")));

        Number quantity = result.contentAs(0, Number.class);
        String state = result.contentAs(1, String.class);

        return new InventorySnapshot(
                documentId,
                quantity.longValue(),
                state,
                result.cas());
    }

    public record InventorySnapshot(
            String id, long availableQty,
            String state, long cas) {}
}
```

Keep in mind:

- Paths `available_qty` and `state` are **JSON field names**. They are not automatically renamed by `@Field` converters when using the SDK.
- `result.contentAs(0, Number.class)` reads the value of spec index 0; spec index 1 corresponds to `state`.
- `result.cas()` is the document's CAS at read time; this is metadata, not a JSON property.
- If the document or path is missing, the SDK may throw corresponding exceptions; never turn them into quantity `0` because `0` is a valid stock level.
- `InventorySnapshot` is an adapter read model, not an entity to pass to `operations.save(snapshot)`.

### 5.2. When Only Checking Whether a Field Exists

```java
import com.couchbase.client.java.kv.LookupInSpec;

boolean hasInventoryField = inventory.lookupIn(
        "sku::P1001",
        java.util.List.of(LookupInSpec.exists("available_qty")))
        .exists(0);
```

`LookupInSpec.exists("available_qty")` checks only whether the path exists; it does not read the numeric value. This differs from Template's `existsById`, which checks **the entire document ID**. With `LookupInSpec.get` on a missing path, handle path-not-found errors appropriately.

## 6. Updating Only Part of a Document with mutateIn + CAS

Consider an inventory reservation operation: read `available_qty` and `state`, check the item is active with enough stock, then decrement the remaining quantity.

### 6.1. A Conditional Sub-Document Mutation

```java
package com.example.stock;

import java.time.Duration;
import java.util.List;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;

public class InventoryReservationAdapter {

    private final Collection inventory;

    public InventoryReservationAdapter(Collection inventory) {
        this.inventory = inventory;
    }

    // Single attempt; CAS conflicts are handled by the use-case layer.
    public long reserveOnce(String documentId, long requested) {
        if (requested <= 0) {
            throw new IllegalArgumentException(
                    "requested must be greater than 0");
        }

        LookupInResult snapshot = inventory.lookupIn(
                documentId,
                List.of(
                        LookupInSpec.get("available_qty"),
                        LookupInSpec.get("state")));

        long available =
                snapshot.contentAs(0, Number.class).longValue();
        String state = snapshot.contentAs(1, String.class);

        if (!"ACTIVE".equals(state)) {
            throw new IllegalStateException(
                    "SKU is not ready for ordering");
        }
        if (available < requested) {
            throw new IllegalStateException("Insufficient inventory");
        }

        long remaining = available - requested;

        MutateInResult result = inventory.mutateIn(
                documentId,
                List.of(MutateInSpec.replace(
                        "available_qty", remaining)),
                MutateInOptions.mutateInOptions()
                        .cas(snapshot.cas())
                        .preserveExpiry(true)
                        .durability(DurabilityLevel.MAJORITY)
                        .timeout(Duration.ofSeconds(3)));

        long newCas = result.cas();
        // Record new CAS metric if needed; do not treat as a sequential counter.
        return remaining;
    }
}
```

The example combines multiple low-level requirements in one mutation:

1. `cas(snapshot.cas())`: if another worker updated the document after the read step, the command is rejected; prevents writing based on stale stock.
2. `preserveExpiry(true)`: preserves the existing expiration deadline instead of accidentally clearing or extending expiry.
3. `durability(MAJORITY)`: waits for cluster acknowledgment at the appropriate majority level.
4. `timeout(Duration.ofSeconds(3))`: SDK timeout specific to this mutation, not the overall use-case deadline.
5. `MutateInSpec.replace("available_qty", remaining)`: edits only an existing path, **without replacing the whole JSON**, preserving `_class`, tenant, and unknown new fields.

**Boundary of the example:** The `available - requested` calculation and state check are protected by CAS for one document. It does **not yet** guarantee each order request deducts stock exactly once if a client retries after a timeout or if external side effects exist outside Couchbase. Production needs deterministic command/reservation IDs, idempotency, and possibly transactions with the order document.

### 6.2. Handling CAS Conflicts Differently from Timeouts

```java
import com.couchbase.client.core.error.CasMismatchException;

public long reserveWithLimitedCasRetry(
        InventoryReservationAdapter adapter,
        String id,
        long qty) {

    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            return adapter.reserveOnce(id, qty);
        } catch (CasMismatchException conflict) {
            if (attempt == 3) {
                throw conflict;
            }
            // Next iteration must RE-READ state and CAS.
        }
    }
    throw new IllegalStateException("Unreachable");
}
```

The example catches only `CasMismatchException` for CAS retries. **Never** catch all exceptions and retry: a write timeout can occur after the server already applied the mutation, causing the retry to deduct stock a second time. If business rules cannot tolerate uncertain outcomes, design an idempotency and reconciliation mechanism using a reservation ID.

### 6.3. What Happens to Spring Data's Optimistic Locking?

Suppose service A uses `operations.findById(InventoryDocument.class).one(id)` and gets an entity with CAS A. Service B uses SDK `mutateIn` to update `available_qty`, advancing CAS to B. If A proceeds to call `operations.save(entityA)` with `@Version` A, optimistic locking must detect the stale CAS and reject it (on CAS-checked write paths).

This is the **correct behavior**. Never arbitrarily copy CAS B onto entity A to bypass the check: A still hasn't re-read the stock field or re-evaluated business rules.

## 7. TTL, Expiry, and Low-Level Options

Certain metadata details cannot be inferred from the JSON body alone. The SDK allows retrieving expiry on read:

```java
import java.time.Instant;
import java.util.Optional;

import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.GetOptions;

GetResult loaded = inventory.get(
        "sku::P1001",
        GetOptions.getOptions().withExpiry(true));

Optional<Instant> expiry = loaded.expiryTime();
long cas = loaded.cas();
```

- `withExpiry(true)` asks the SDK to fetch expiry metadata if present.
- `expiryTime()` returns `Optional<Instant>` for the expiration instant; it may be empty if there is no expiry.
- `cas()` provides the document's current CAS.
- Never confuse TTL with timeout: expiry is **document lifecycle**, whereas `GetOptions.timeout` is how long the client waits for the command.

When replacing content of a document with a fixed TTL, `preserveExpiry(true)` fits if business rules require **not extending** lifetime. If sliding expiration is desired, explicitly set a new expiry using the corresponding option or a `touch` call; the two policies differ significantly.

Example creating a temporary token using the SDK:

```java
import java.time.Duration;

import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.InsertOptions;

com.couchbase.client.java.Collection tokens =
        factory.withScope("commerce").getCollection("checkout_tokens");

tokens.insert(
        "checkout::request-77",
        JsonObject.create()
                .put("state", "PENDING")
                .put("orderId", "order::1001"),
        InsertOptions.insertOptions()
                .expiry(Duration.ofMinutes(15)));
```

`tokens` in the example comes from the existing factory without opening another cluster. Use `insert` to avoid overwriting a duplicate-ID token. If a timeout occurs after sending, the outcome may be ambiguous; use the request ID to reconcile instead of swapping the ID and creating a second token.

If the same document is also managed by Template via `@Document(expiry=...)` or the Couchbase bucket/collection has `maxExpiry`, cross-check config precedence and update behavior. The raw SDK does not automatically apply Spring Data annotations on writes.

## 8. Raw SQL++ and QueryOptions When Fluent Query Is Insufficient

Template `findByQuery` usually fits when returning entities and using `QueryCriteria`. Occasionally you need specialized aggregate queries, hints, profiling, or custom timeouts not conveniently expressed in the fluent builder. In those cases, `factory.getCluster().query(…)` is the SDK path.

### 8.1. Example Aggregating Inventory Quantities by Tenant

```java
package com.example.stock;

import java.time.Duration;
import java.util.List;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.CouchbaseClientFactory;

public class InventoryReportGateway {

    private final Cluster cluster;

    public InventoryReportGateway(CouchbaseClientFactory factory) {
        this.cluster = factory.getCluster();
    }

    public List<InventoryGroup> summarizeByState(String tenantId) {
        String statement = """
            SELECT i.state AS state,
                   SUM(i.available_qty) AS totalQty
            FROM `appdata`.`commerce`.`inventory` AS i
            WHERE i.tenantId = $tenantId
            GROUP BY i.state
            """;

        QueryResult result = cluster.query(
                statement,
                QueryOptions.queryOptions()
                        .parameters(JsonObject.create()
                                .put("tenantId", tenantId))
                        .scanConsistency(
                                QueryScanConsistency.REQUEST_PLUS)
                        .timeout(Duration.ofSeconds(5)));

        return result.rowsAsObject().stream()
                .map(row -> new InventoryGroup(
                        row.getString("state"),
                        row.getLong("totalQty")))
                .toList();
    }

    public record InventoryGroup(
            String state, long totalQty) {}
}
```

This is Java 17+ illustrative code using text blocks and `Stream.toList()`. The SQL++ query uses the **full bucket.scope.collection** path, so it does not depend on the factory's current scope. Named parameter `$tenantId` is passed via `QueryOptions.parameters(…)`; never concatenate user values directly into SQL++.

Validate `tenantId` from the security context rather than trusting arbitrary input. Indexes for filters and GROUP BY depend on workload; initial example:

```sql
CREATE INDEX `idx_inventory_tenant_state_qty`
ON `appdata`.`commerce`.`inventory`
    (tenantId, state, available_qty);
```

When tuning, run `EXPLAIN` on the actual query and measure index scan, sort/aggregate, and returned payload costs. `REQUEST_PLUS` makes the query wait for indexes to catch up with mutations to the requested level, which can increase latency; it does **not** replace CAS or transactions.

### 8.2. Differences Between SDK Results and Spring Data

`QueryResult.rowsAsObject()` returns `List<JsonObject>`. It does **not** automatically map to `InventoryDocument`, does not populate `@Id` or `@Version`, and does not invoke Spring Data lifecycle callbacks.

Furthermore, aggregate results like `SUM(available_qty)` do **not** represent a complete document. The proper mapping is usually a DTO such as `InventoryGroup`, not an entity meant for `save`.

If you still need a Spring Data entity from raw JSON, manage mapping metadata and converters properly instead of merely casting `JsonObject` to a Java object. In most cases, using Template to read full entities or mapping raw aggregates to dedicated DTOs is much clearer.

## 9. Low-Level Operations Can Be Synchronous, Async, or Reactive

From `com.couchbase.client.java.Collection`, the Couchbase Java SDK lets you use synchronous, asynchronous, or reactive APIs on **the same managed collection handle**:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import reactor.core.publisher.Mono;

// Synchronous: direct result.
LookupInResult blockingResult = inventory.lookupIn(
        "sku::P1001",
        List.of(LookupInSpec.get("available_qty")));

// Async: CompletableFuture from the SDK.
CompletableFuture<LookupInResult> future = inventory.async()
        .lookupIn("sku::P1001",
                List.of(LookupInSpec.get("available_qty")));

// Reactive: Reactor publisher from the SDK.
Mono<LookupInResult> publisher = inventory.reactive()
        .lookupIn("sku::P1001",
                List.of(LookupInSpec.get("available_qty")));
```

`inventory` in the snippet is an SDK collection obtained from the factory. With Spring WebFlux, prefer **returning the publisher** from services and avoid calling `.block()` on the event loop. A publisher can re-execute if subscribed multiple times; mutations need idempotency, especially when callers retry.

If the data is a Spring Data entity and no special SDK feature is needed, `ReactiveCouchbaseOperations` remains convenient because it preserves converters, repository integration, and mapping conventions. Never rewrite the entire application on the raw SDK just because one command uses `lookupIn`.

### 9.1. Do Not Mix Reactive and Async Ownership

- `CompletableFuture`: caller receives SDK operation completion/error; manage timeouts and callbacks, avoiding unobserved fire-and-forget.
- `Mono`: caller/subscriber manages subscription, cancellation, and errors inside the Reactor pipeline.
- `Flux`: emits multiple results; cap concurrency and avoid unbounded buffering.
- Client-level timeouts/cancellations do not guarantee a mutation already sent is **rolled back** on Couchbase Server.

Inside an adapter, choose one primary model (imperative/async/reactive) matching the calling layer, and keep error-handling conventions consistent.

## 10. Spring Data Mapping, Callbacks, and Exceptions Do Not Automatically Follow the Raw SDK

This difference can cause serious bugs:

| Aspect | Template / Repository | Direct Java SDK |
| --- | --- | --- |
| `@Document` / `@Field` mapping | Handled by Spring Data converters | SDK reads/writes JSON by paths/bodies supplied in code |
| ID from document key | Follows `@Id` mapping rules | Caller knows ID or retrieves metadata/query alias |
| CAS into `@Version` | Mapped by Spring Data on read | Read `GetResult.cas()`/`LookupInResult.cas()` and pass to options manually |
| Entity callbacks/auditing | Follows Spring Data entity lifecycle | Callbacks do not run automatically |
| Custom conversions | Uses converters registered in Spring Data | SDK serializer/transcoder has its own mechanism |
| Exception translation | Translated via Spring Data/Spring DAO where applicable | Couchbase SDK exceptions, e.g., `CasMismatchException` |
| Spring transactions | Participates when operation/framework supports it | Does not implicitly join Spring transaction context |
| TTL annotations | Can be applied by Spring Data | Must pass expiry/preserveExpiry directly or rely on server policy |

### 10.1. Wrong Field Name from Confusing Java Property with JSON

Entity has:

```java
@Field("available_qty")
private long availableQty;
```

The correct SDK path is `"available_qty"`. If code calls `MutateInSpec.upsert("availableQty", 9)`, it can create a **separate** field in the JSON. Later Spring Data still reads `available_qty`, causing SDK code and Template code to see two different quantities.

**Protection strategy:** centralize JSON field names and keyspaces in one tested adapter rather than scattering raw strings across services. When schemas change, update converters, SDK paths, and data migrations together.

### 10.2. Bypassing Callbacks/Auditing

Suppose the application has a Spring Data callback populating `updatedAt` or validating before save. An SDK `mutateIn` call updating only `available_qty` will not invoke that callback. If auditing requires the latest update timestamp, include `updatedAt` in the same sub-document operation or define another tracking mechanism.

Never assume less code with the low-level SDK means all Spring Data invariants remain enforced.

### 10.3. Exception Translation

The factory provides `getExceptionTranslator()` to help translate persistence exceptions into `DataAccessException` types. When writing a raw SDK adapter, you can explicitly translate errors through Spring to unify contracts, while respecting the translator's contract and preserving error semantics:

- CAS mismatch differs from document not found.
- Path not found differs from an existing document whose value is 0.
- Timeout differs from duplicate key or permission error.
- Ambiguous mutation/commit outcomes must not default to definite failure.

Never catch all `Exception` types and return `null`/empty lists. That destroys data reconciliation and operational observability.

## 11. Transactions: Special Boundaries When Mixing Template and SDK

An easy mistake is calling raw SDK **inside** Spring `@Transactional` and assuming it automatically joins any open transaction:

```java
@Transactional
public void updateTwoDocuments() {
    // Template operation can join the Spring transaction.
    operations.save(order);

    // The following raw SDK call does NOT implicitly follow the same context:
    factory.withScope("commerce").getCollection("inventory")
            .upsert("sku::P1001", rawInventoryJson);
}
```

**Do not use the pattern above** to guarantee atomicity across orders and inventory. An active Spring transaction manager does not mean every `Collection.upsert` on the same cluster enters the transaction.

When a use case needs a multi-document transaction, there are two paths:

1. **Spring Data Couchbase transaction:** use configured `@Transactional`/transaction manager, calling only operations supported by the framework to join the context. Test rollbacks/conflicts on your exact version.
2. **SDK transaction:** call `factory.getCluster().transactions().run(ctx -> …)` and use ***ctx.get/ctx.insert/ctx.replace/ctx.remove*** inside the callback; never mix plain SDK calls outside `ctx`.

Minimal SDK transaction example on raw JSON:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public void confirmOrderAndAudit(
        Cluster cluster,
        Collection orders,
        Collection events,
        String id,
        String commandId) {

    cluster.transactions().run(ctx -> {
        TransactionGetResult order = ctx.get(orders, id);
        JsonObject body = order.contentAs(JsonObject.class);

        if (!"NEW".equals(body.getString("status"))) {
            throw new IllegalStateException(
                    "Invalid order status");
        }

        body.put("status", "CONFIRMED");
        ctx.replace(order, body);

        ctx.insert(
                events,
                "event::" + commandId,
                JsonObject.create()
                        .put("orderId", id)
                        .put("type", "CONFIRMED")
                        .put("commandId", commandId));
    });
}
```

`orders` and `events` must be collection handles for the exact bucket/scope obtained via the factory; the example does not call `Cluster.connect(…)`. Transaction callbacks can re-run due to retries; **never** send emails, call payment gateways, or generate new IDs inside the callback.

Transactions manage atomicity for properly participating Couchbase data; they do **not** transact across email services, message brokers, or external databases. For side effects required after commit, consider a transactional outbox and idempotency.

## 12. Security, Multi-Tenancy, and Permission Boundaries

The client factory grants SDK access to the cluster/bucket authorized for the application account. Therefore, using it directly requires stricter boundary enforcement in the adapter:

- Never accept raw scope/collection strings from HTTP requests and pass them to `factory.withScope(input).getCollection(input)` without validation.
- Derive tenant from the security context and map through an allowlist of permitted keyspaces; enforce least-privilege RBAC in Couchbase.
- For raw SQL++, use named parameters for **values**. Bucket/scope/collection names are identifiers and cannot treat raw user input as ordinary value parameters; select them from config/allowlists.
- Never log raw bodies containing addresses, tokens, payment data, connection strings with passwords, or credentials.
- Cap query/result sizes; raw SQL++ reports can leak cross-tenant data if filters are missing.
- Isolate SDK adapters carrying admin or sensitive permissions from regular APIs; never grant cluster admin roles just to perform KV reads/writes.

**Multi-bucket:** Because `CouchbaseClientFactory` is bound to a single bucket, configure per-bucket client factories/templates when truly needed; using `getCluster()` to query another keyspace still requires independent permissions and application-enforced boundaries. Never route a tenant to an out-of-contract bucket.

## 13. Performance and Observability When Using the Low-Level SDK

Drop down to the SDK only when there is a measurable benefit or required API feature:

| Task | Default Choice | When to Consider the SDK |
| --- | --- | --- |
| Full entity CRUD | Repository / Template | Custom KV options needed |
| Reading a few fields by ID | Template projection or sub-document | `lookupIn` reads only required paths |
| Updating one field of a large JSON | Read + save with CAS when business rules are complex | `mutateIn` with CAS when logic is narrow and other fields must remain untouched |
| Attribute filtering query | `findByQuery` and index | Raw SQL++, custom query options, or specialized aggregates |
| TTL | `@Document(expiry)`/`withExpiry` | Need explicit `preserveExpiry`/`touch` and metadata inspection |
| Durable writes | `withDurability` where supported | Low-level mutation options needed |
| Multi-document transactions | Spring Data transaction if supported | SDK transaction when entire flow uses `ctx` |
| WebFlux | `ReactiveCouchbaseOperations` | SDK `collection.reactive()` for unwrapped features |

Metrics to monitor: operation type (KV get/lookupIn/mutateIn/query), scope/collection, p50/p95/p99 latencies, timeouts, CAS mismatches, retries, document/field counts read, query plans/index backlogs, and durability levels. For raw SQL++ queries, run `EXPLAIN` and monitor which indexes are actually chosen.

Per-operation timeouts do not replace whole-request deadlines. A 2-second `get`, a 3-second `mutateIn`, and one retry can push an API past its SLA. When encountering high latency, inspect query plans, node load, and network health before blindly raising timeouts.

## 14. Common Mistakes When Using the Client Factory

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `Cluster.connect` per request | Wastes resources and connections | Obtain managed SDK from `CouchbaseClientFactory` |
| Closing `factory`/`Cluster` inside a service | Breaks other in-flight requests | Let Spring manage shutdown |
| Thinking `withScope` changes bucket | Accesses wrong keyspace | Factory binds one bucket; switch scopes within that bucket |
| Calling `getCollection("inventory")` when current scope is not `commerce` | Reads/writes wrong collection or hits not found | `factory.withScope("commerce").getCollection("inventory")` |
| Using Java field name `availableQty` as SDK JSON path | Writes/reads wrong schema field | Use persisted field name `available_qty` |
| Returning raw `JsonObject` directly from API | Leaks metadata/sensitive contents | Map to DTO and enforce authorization |
| Using `mutateIn` without CAS on contended data | Risk of lost updates | Read CAS and execute conditional mutation, or use transaction |
| Retrying mutation after timeout as if unapplied | Can deduct inventory twice | Idempotency keys, state reconciliation |
| Using plain SDK inside Spring `@Transactional` | Mutation does not reliably join transaction | Choose Spring transaction operations or SDK `ctx` consistently |
| Assuming raw SDK triggers entity callbacks | Audit/schema fields go missing | Enforce invariants manually or use Template |
| Using `REQUEST_PLUS` to prevent lost updates | CAS conflicts can still occur | Use CAS for version conditions |
| Missing index for SQL++ reports | Slow or infeasible queries | Create secondary index and inspect `EXPLAIN` |
| Calling `.block()` in WebFlux | Can stall the event loop | Return `Mono`/`Flux` from reactive SDK |
| Multi-tenancy built on raw keyspace input | Risk of cross-tenant breach | Resolver + allowlist + RBAC |

## 15. Verified Hands-On Lab

Prepare a test Couchbase environment with bucket `appdata`, scope `commerce`, and collections `inventory`, `checkout_tokens`, `orders`, and `order_events`; grant least-privilege permissions to the application account. Never use production data.

1. **Factory:** Inject `CouchbaseOperations`, obtain `getCouchbaseClientFactory()`, and log the active bucket/scope. Confirm `getCluster()`/`getBucket()` use managed resources.
2. **Collection:** Obtain `inventory` via `factory.withScope("commerce").getCollection("inventory")` and via `factory.getBucket().scope("commerce").collection("inventory")`; verify reading the same key.
3. **Mapping:** Create `InventoryDocument` with `@Field("available_qty")` and `@Version`, and save via Template. Read JSON with the SDK, comparing actual field names and CAS metadata.
4. **lookupIn:** Fetch only `available_qty`/`state` via sub-document and return an `InventorySnapshot` DTO. Compare payload size against full `get`/Spring Data entity.
5. **CAS:** Have two workers read one CAS and mutate the same field. Confirm one mutation with the stale CAS is rejected, and retry by re-reading state.
6. **Expiry:** Create a test token document with a short TTL; perform a sub-document write with `preserveExpiry(true)` and verify expiration is not extended.
7. **Durability/timeout:** Apply `durability(MAJORITY)` and a custom timeout on a test mutation. Record latency and handle ambiguous outcomes on timeout.
8. **SQL++:** Create an index on `tenantId, state, available_qty`. Run an aggregate with named parameters and `QueryOptions.timeout/scanConsistency`; read `rowsAsObject()`.
9. **Reactive:** Use `inventory.reactive().lookupIn(…)` returning `Mono<LookupInResult>`. Do not call `block()` on the event loop; verify error handling and subscription.
10. **Transaction:** Test a `@Transactional` method using Template alongside a raw SDK call outside context to see the design hazard; then build an SDK transaction flow using only `ctx.get/replace/insert` and test rollback. Run only in an isolated environment.
11. **Security:** Simulate two tenants; verify the adapter rejects collection/scope names bypassing the resolver and prevents cross-tenant filtering mistakes.
12. **Operations:** Safely log operation, collection, latency, error class, and request/command ID; explain why raw tokens/payloads must never be logged.

### Self-Check Questions

- Where does `CouchbaseClientFactory` come from when a service already injects `CouchbaseOperations`?
- Does `factory.withScope("archive")` switch buckets? Which scope does `getCollection("orders")` use?
- Why should you never call `cluster.disconnect()` inside every HTTP request?
- How does `lookupIn` differ from `findByQuery` in access path and secondary index needs?
- When an entity has `@Field("available_qty")`, which name must the SDK path use?
- Does `mutateIn` editing a single field automatically check CAS if no option is passed?
- How does `preserveExpiry(true)` differ from `expiry(Duration)` in retention policy?
- Why can a timeout after an SDK mutation cause a retry to deduct inventory twice?
- When using Spring `@Transactional`, does a raw SDK `Collection.upsert` automatically participate in that transaction?
- When should you use `ReactiveCouchbaseOperations` instead of `Collection.reactive()`?
- Why does raw SQL++ require named parameters and query plans/indexes, while KV by ID needs no secondary index?
- Who is responsible for converting `JsonObject` to DTOs and enforcing access control?

## Official References

- [Spring Data Couchbase — Template and direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase Javadoc — CouchbaseClientFactory](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/CouchbaseClientFactory.html).
- [Spring Data Couchbase Javadoc — CouchbaseOperations.getCouchbaseClientFactory](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/CouchbaseOperations.html).
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html).
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html).
- [Couchbase Java SDK — Key/Value operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Couchbase Java SDK — Sub-Document operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html).
- [Couchbase Java SDK — SQL++ queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).
- [Couchbase Java SDK — Managing connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).
- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html).
- [Couchbase Java SDK — Client settings / timeouts](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html).

> **Version boundary:** Examples are based on modern Spring Data Couchbase and Couchbase Java SDK APIs; check the Javadoc for your actual dependency version before integrating. Specifically, sub-document options, preserveExpiry, transaction participation, exception translation, and multi-bucket configuration may vary by version. This lesson was authored at STEP 4; it does not replace integration testing and academic Content QA in STEP 6.

# Direct SDK or Query Write Paths Requiring Auditing Verification in Spring Data Couchbase

When an application saves an entity via `CouchbaseRepository.save(entity)` or `CouchbaseTemplate` entity operations, Spring Data Couchbase gets a chance to run **entity callbacks** and populate auditing metadata. However, if another service uses the **Java SDK** to call `collection.upsert(...)`, a worker calls `collection.mutateIn(...)`, or a script runs **SQL++ UPDATE**, Couchbase writes the data **without automatically executing Spring Data auditing**.

This is a real risk in multi-writer systems: an order is updated to `CONFIRMED` yet `lastModifiedBy` still shows the original creator; an import creates documents lacking `createdAt`; a script updates `status` and wipes out `_class`, causing repository queries to stop finding the document. **Metadata being right on the HTTP path does not prove other write paths behave the same way.**

This lesson belongs to the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module. The focus is inventorying write paths that bypass the lifecycle, designing actor and timestamp sources for KV/SQL++, preserving creation metadata, protecting CAS and tenants, distinguishing transactions from sub-document atomicity, and writing tests that inspect raw JSON in the exact bucket/scope/collection.

**Key message:** *Spring Data auditing is an application-pipeline mechanism, not a global trigger on Couchbase Server.*

## 1. Map of write paths in the system

```mermaid
flowchart TD
    A["HTTP / Job / Consumer"] --> B["Authentication + Authorization"]
    B --> C["Domain service"]
    C --> D["Spring Data Repository / Entity Template"]
    D --> E["AuditingEntityCallback / ReactiveAuditingEntityCallback"]
    E --> F["MappingCouchbaseConverter"]
    F --> G["Couchbase Server: document + CAS"]

    H["Java SDK insert / upsert / replace"] --> G
    I["Java SDK mutateIn"] --> G
    J["SDK Query / SQL++ UPDATE MERGE"] --> G
    K["SDK transactions"] --> G
    L["ETL / cbimport / migration / XDCR"] --> G
```

Branches H–L **do not automatically pass through E**. Even inside the same JVM and Spring `ApplicationContext`, a direct SDK `Cluster.query(...)` or `Collection.replace(...)` **still does not invoke** callbacks on Java entities.

### Responsibility matrix

| Write path | Spring Data entity mapping? | Auditing annotations run automatically? | Owner of audit metadata |
| --- | --- | --- | --- |
| `CouchbaseRepository.save(entity)` | Yes | Yes if auditing is enabled and callback path matches | Framework + `AuditorAware`. |
| `CouchbaseTemplate.insertById/upsertById(...).one(entity)` | Yes | Can run via entity lifecycle; test actual Template | Spring Data/Template configuration. |
| `ReactiveCouchbaseRepository.save(entity)` | Yes | Yes if reactive auditing is enabled and subscribed | `ReactiveAuditorAware`. |
| Java SDK `collection.insert/upsert/replace` | No | **No** | SDK adapter/service. |
| Java SDK `collection.mutateIn` | No | **No** | SDK adapter/service. |
| SDK `cluster.query("UPDATE...")` | No | **No** | SQL++ command handler. |
| SQL++ via Query Workbench/CLI | No | **No** | Operator/script. |
| SDK `cluster.transactions().run(...)` | No | **No** | Transaction handler. |
| SDK `collection.reactive().upsert(...)` | No | **No** | Reactive SDK command. |
| ETL/import/XDCR/restore | Bypasses Spring mapping | **No** | Data pipeline and migration policy. |
| TTL expiry | Not a Spring save | **No** | Retention policy; does not auto-update audit fields. |

Distinguish two query categories: **SQL++ SELECT** can return rows for Spring Data to map into entities, whereas **SQL++ UPDATE/INSERT/DELETE/MERGE** executes mutations directly in the Query Service. Running the statement through a Spring-managed `Cluster` bean does not turn it into an entity lifecycle operation.

## 2. How auditing metadata differs from CAS and TTL

| Information | Source | Meaning |
| --- | --- | --- |
| `@CreatedDate` → `createdAt` | `DateTimeProvider`/Spring auditing or manual writer | When the entity was created per contract. |
| `@CreatedBy` → `createdBy` | `AuditorAware` or authenticated actor | Who is recorded as the creator. |
| `@LastModifiedDate` → `lastModifiedAt` | `DateTimeProvider` or manual writer | Most recent save/modification via the corresponding path. |
| `@LastModifiedBy` → `lastModifiedBy` | Actor from security/job context | Who is recorded as the last modifier. |
| `@Version` in Couchbase | Server-returned **CAS metadata** | Optimistic locking, not a counter. |
| Expiry/TTL | Server metadata/policy | How long the document remains alive. |

**CAS still changes when an SDK mutation succeeds even if the JSON lacks `lastModifiedAt`.** Conversely, a callback may have set `lastModifiedBy` on the JVM entity before a CAS failure: that metadata is **uncommitted**.

The four audit fields form a **current snapshot**, not an immutable log of every change. For complete history, use dedicated events/outbox/CDC.

## 3. Sample entity and keyspace

Suppose data is stored at:

```text
bucket: shop
scope: commerce
collection: orders

shop.commerce.orders
```

Spring Data entity:

```java
package example.shop.order;

import java.time.Instant;
import org.springframework.data.annotation.*;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String tenantId;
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

    public OrderDocument(
            String id, String tenantId, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }

    public long getVersion() { return version; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getLastModifiedAt() {
        return lastModifiedAt;
    }
    public String getCreatedBy() { return createdBy; }
    public String getLastModifiedBy() {
        return lastModifiedBy;
    }
}
```

Repository:

```java
package example.shop.order;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

Why `@Version`? Spring Data Couchbase docs note entities with pre-assigned IDs need `@Version` so **creation auditing** detects initial creation properly. Once persisted, version ties to Couchbase CAS. Never manually increment version like `version++`.

`@Scope`/`@Collection` use imports from `org.springframework.data.couchbase.repository`, not Spring bean scope. These annotations only take effect when writers use the matching Spring Data mapping; **direct SDK writers select scope/collection via SDK APIs**.

## 4. Standard Spring Data path as a reference baseline

Imperative auditing:

```java
package example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing(
    auditorAwareRef = "trustedAuditor"
)
public class OrderAuditingConfiguration {
}
```

Provide an `AuditorAware<String> trustedAuditor` bean returning the actor from a trusted principal/service identity, and a `DateTimeProvider` when customizing the clock. For reactive flows, use `@EnableReactiveCouchbaseAuditing` and `ReactiveAuditorAware<String>`.

When saving:

```java
OrderDocument order =
    new OrderDocument("order::1001", "tenant-a", "NEW");

OrderDocument created = orderRepository.save(order);
```

Inspect the persisted data using the Java SDK to **read raw JSON directly**, noting timestamp format, type discriminator, and CAS metadata. This serves as the **schema baseline** every other writer must honor in the same collection.

**Do not assume `Instant` always serializes as an ISO-8601 string**. Custom conversions or different Spring Data versions may pick another format. If an SDK writer writes the wrong format, repositories may misread or fail to materialize entities as expected.

## 5. Why does Java SDK upsert not trigger callbacks?

The Java SDK call:

```java
import com.couchbase.client.java.json.JsonObject;

var collection = cluster.bucket("shop")
    .scope("commerce")
    .collection("orders");

collection.upsert(
    "order::1001",
    JsonObject.create().put("status", "CONFIRMED")
);
```

only sends key and payload to the Data Service. The server has **no** knowledge of:

- Spring JVM entity classes and annotations.
- `AuditorAware` or `DateTimeProvider` beans.
- The HTTP user's principal.
- Application custom normalizers or Bean Validation.
- Rules requiring `createdBy` to be preserved.
- Which tenant the caller is actually authorized to access.

Couchbase still issues a CAS for the mutation. Thus **write success does not mean auditing was handled properly**.

### Specific risks of upsert

`upsert` has **create if absent, replace if present** semantics. Calling upsert with a payload containing only `status` can wipe out `createdAt/createdBy/tenantId/_class` on the existing document. When business semantics are **create-only**, use `insert`; for CAS-checked updates, use `get → replace(...)` or an appropriate transaction.

## 6. Creating via SDK insert: populating audit fields explicitly

Java 17 / Couchbase Java SDK 3.x example:

```java
package example.shop.sdk;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;

public final class DirectOrderCreator {

    private final Collection orders;
    private final Clock clock;

    public DirectOrderCreator(
            Collection orders, Clock clock) {
        this.orders = Objects.requireNonNull(orders);
        this.clock = Objects.requireNonNull(clock);
    }

    public long create(
            String documentId,
            String authorizedTenantId,
            String trustedActorId) {

        if (documentId == null || documentId.isBlank()) {
            throw new IllegalArgumentException("id required");
        }
        if (authorizedTenantId == null ||
            authorizedTenantId.isBlank()) {
            throw new IllegalArgumentException("tenant required");
        }
        if (trustedActorId == null ||
            trustedActorId.isBlank()) {
            throw new IllegalArgumentException("actor required");
        }

        String now = Instant.now(clock).toString();

        JsonObject json = JsonObject.create()
            .put("_class", "example.shop.order.OrderDocument")
            .put("tenantId", authorizedTenantId)
            .put("status", "NEW")
            .put("createdAt", now)
            .put("createdBy", trustedActorId)
            .put("lastModifiedAt", now)
            .put("lastModifiedBy", trustedActorId);

        MutationResult result =
            orders.insert(documentId, json);

        return result.cas();
    }
}
```

**Important:** `authorizedTenantId` and `trustedActorId` are values supplied by a service that has already **authenticated and authorized** the caller, never raw inputs from a request body. This class only validates strings and **does not perform authorization itself**.

The example uses an ISO-8601 string and class-name `_class` as an **assumed schema**. Before production use, check the exact schema persisted by Spring Data, including `@Field`, custom conversions, type aliases, and timestamps. Never hardcode `_class` constants across multiple writers if converter/type metadata changes.

### Why is insert helpful?

`insert` rejects duplicate keys at the KV layer, preventing overwriting existing orders and destroying creation metadata. Still, a timeout after insert can leave an **ambiguous outcome**: the command may have committed without the client knowing. Use command IDs/idempotency and read-backs to distinguish valid retries from duplicate business requests.

## 7. Direct updates: preserve created fields, update lastModified with CAS

A safe update to an existing entity typically follows:

1. Load the document from the right collection; obtain body and CAS.
2. Check owner/tenant against trusted context.
3. Verify current state matches command preconditions.
4. Preserve `createdAt/createdBy`.
5. Update `status` and both last-modified fields in the **same payload**.
6. Replace using the read CAS.
7. On CAS mismatch, reload and revalidate; never retry infinitely.

Example:

```java
package example.shop.sdk;

import java.time.Clock;
import java.time.Instant;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class DirectOrderUpdater {

    private final Collection orders;
    private final Clock clock;

    public DirectOrderUpdater(Collection orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    public long confirm(
            String id,
            String authorizedTenant,
            String trustedActorId) {

        GetResult current = orders.get(id);
        JsonObject json = current.contentAsObject();

        if (!authorizedTenant.equals(
                json.getString("tenantId"))) {
            throw new SecurityException("Tenant mismatch");
        }

        if (!"NEW".equals(json.getString("status"))) {
            throw new IllegalStateException(
                "Order must be NEW"
            );
        }

        json.put("status", "CONFIRMED");
        json.put("lastModifiedAt",
            Instant.now(clock).toString());
        json.put("lastModifiedBy", trustedActorId);

        MutationResult result = orders.replace(
            id, json, replaceOptions().cas(current.cas())
        );

        return result.cas();
    }
}
```

This example demonstrates only **KV+CAS+metadata**; production apps must check permissions before calling, validate nulls/formats, handle security exceptions, isolate tenants in shared collections, cap retries, and manage expiry.

**Never set `createdAt=Instant.now()` on every update.** Creation fields must remain unchanged except during an intentional migration backed by provenance evidence.

### TTL during replace

If the document has an expiry, verify whether replace preserves it. The Java SDK supports `replaceOptions().preserveExpiry(true)` on supported environments (Couchbase Server 7+), or set expiry explicitly per policy. Never let an auditing update accidentally clear TTL or extend data lifetime.

## 8. CAS conflicts: auditing is not committed if the mutation fails

Two writers:

```mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant C as Couchbase
    A->>C: GET order, CAS=X
    B->>C: GET order, CAS=X
    A->>C: REPLACE status=CONFIRMED, actor=alice, CAS=X
    C-->>A: Success, CAS=Y
    B->>C: REPLACE status=CANCELLED, actor=bob, CAS=X
    C-->>B: CasMismatchException
    Note over B: Reload, reauthorize, revalidate state
```

Writer B may have set `lastModifiedBy=bob` in its JVM `JsonObject`, yet the server **never committed** that change. Therefore:

- Never emit “Bob cancelled the order” before the save succeeds.
- Never add 1 to CAS and retry.
- Never loop `replace` with the stale CAS.
- After a conflict, reload and re-check business rules.
- On ambiguous timeouts, reconcile via `commandId`/read-back before triggering external side effects.

`@Version` on a Spring Data Java entity **does not force other SDK clients to use CAS**. Every writer must enforce its own concurrency policy.

## 9. Sub-document mutateIn: updating status and metadata atomically

When only a few paths need updating, the Java SDK provides `mutateIn`:

```java
import java.time.Instant;
import java.util.List;

import com.couchbase.client.java.kv.MutateInSpec;
import static com.couchbase.client.java.kv.MutateInOptions.mutateInOptions;

var result = orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.upsert("status", "CONFIRMED"),
        MutateInSpec.upsert(
            "lastModifiedAt", Instant.now().toString()
        ),
        MutateInSpec.upsert(
            "lastModifiedBy", "service:order-worker"
        )
    ),
    mutateInOptions().cas(expectedCas)
);
```

This snippet assumes a service already holding `orders`, `expectedCas`, and an authenticated actor; it does not authorize on its own. In production, use an injectable `Clock`, a trusted actor, and consistent JSON schemas.

**What you can rely on:**

- Specs within **a single `mutateIn`** apply atomically to **one document**; if one spec fails, the entire command is not applied.
- `mutateInOptions().cas(...)` enforces CAS when required.
- Does not invoke Spring Data's `BeforeConvertCallback` or `AuditorAware`.
- **Does not** create a transaction across two documents/collections.
- Updating specific fields does not waive state-transition or ownership checks.
- Must decide `preserveExpiry`/expiry behavior for your server and SDK version.

Do not include `createdBy` in routine update specs; doing so risks altering the original creator.

## 10. Do not try to intercept SDK calls with a Spring EntityCallback

A callback:

```java
@Component
public class NormalizeOrderCallback
        implements BeforeConvertCallback<OrderDocument> {

    @Override
    public OrderDocument onBeforeConvert(
            OrderDocument entity, String collection) {

        // Normalizes entity inside Spring Data pipeline.
        return entity;
    }
}
```

does not see every mutation on Couchbase Server. Registering listeners/callbacks **does not cause SDK upserts or SQL++ UPDATEs to call into the Spring application**.

When multiple writers exist, you should:

- Route **business commands** through a controlled service/adapter whenever feasible.
- Share policies for audit fields, schemas, and normalization.
- Write **contract tests** for each writer.
- Restrict direct write paths via RBAC and code reviews.
- Alert on reconciliation checks detecting documents missing audit metadata.

## 11. AuditStamp: separating actor and timestamp from write operations

A small value object helps govern actor/time sources:

```java
package example.shop.audit;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public record AuditStamp(
        String actorId,
        Instant timestamp
) {

    public AuditStamp {
        if (actorId == null || actorId.isBlank()) {
            throw new IllegalArgumentException(
                "Audit actor required"
            );
        }
        Objects.requireNonNull(
            timestamp, "Audit timestamp required"
        );
    }

    public static AuditStamp create(
            String trustedActorId, Clock clock) {
        return new AuditStamp(
            trustedActorId, Instant.now(clock)
        );
    }
}
```

`AuditStamp` is an application-defined type and **does not prove the actor is authenticated**. Callers must derive the ID from a verified principal or trusted job context before constructing the stamp.

Mapping helper:

```java
public static JsonObject withModificationAudit(
        JsonObject json, AuditStamp stamp) {

    json.put("lastModifiedAt",
        stamp.timestamp().toString());
    json.put("lastModifiedBy",
        stamp.actorId());

    return json;
}
```

This helper needs `JsonObject` and `AuditStamp` imports; it populates metadata per the sample schema. When `MappingCouchbaseConverter` uses another format for `Instant`, provide a compatible serialization adapter.

**Never put email/payment/queue publishing inside `AuditStamp` or normalizers**: retrying mutations must not repeat external side effects.

## 12. Direct SQL++ UPDATE is another write path

The SQL++ statement:

```sql
UPDATE `shop`.`commerce`.`orders` AS o
USE KEYS "order::1001"
SET o.status = "CONFIRMED";
```

is executed by the **Query Service**. It does not run Spring Data's lifecycle on Java entities. If the document previously had `lastModifiedAt`, that field **does not update automatically** just because `status` changed.

### UPDATE with audit fields

```sql
UPDATE `shop`.`commerce`.`orders` AS o
USE KEYS $documentId
SET o.status = $newStatus,
    o.lastModifiedAt = $auditTimestamp,
    o.lastModifiedBy = $auditActorId
WHERE o.tenantId = $authorizedTenantId
  AND o.status = "NEW"
RETURNING META(o).id AS documentId,
          META(o).cas AS cas,
          o.status,
          o.lastModifiedAt,
          o.lastModifiedBy;
```

Semantics:

- `$...` values must be bound via SDK `QueryOptions`, never concatenated from user input.
- Actor and tenant must be verified in the service layer before querying.
- `WHERE` includes tenant and state to guard the command, without replacing overall authorization.
- `RETURNING` reveals which documents changed; **0 rows** can mean missing key, tenant mismatch, or changed state.
- `META(o).cas` is server metadata, not `@Version` populated by a Java auditor.
- Query Service requires matching privileges; `RETURNING` may additionally require Query Select privilege under RBAC.
- Do not assume SQL++ performs compare-and-swap identically to SDK `replaceOptions().cas(...)`; when strict CAS is needed, use conditional KV replace or supported transactions.

## 13. SQL++ from Java SDK: named parameters instead of string concatenation

Java 17 example with text blocks:

```java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

String statement = """
    UPDATE `shop`.`commerce`.`orders` AS o
    USE KEYS $documentId
    SET o.status = $newStatus,
        o.lastModifiedAt = $auditTimestamp,
        o.lastModifiedBy = $auditActorId
    WHERE o.tenantId = $authorizedTenantId
      AND o.status = "NEW"
    RETURNING META(o).id AS documentId,
              o.lastModifiedBy
    """;

JsonObject params = JsonObject.create()
    .put("documentId", orderId)
    .put("newStatus", "CONFIRMED")
    .put("auditTimestamp", stamp.timestamp().toString())
    .put("auditActorId", stamp.actorId())
    .put("authorizedTenantId", authorizedTenantId);

QueryResult result = cluster.query(
    statement,
    queryOptions().parameters(params)
);

if (result.rowsAsObject().isEmpty()) {
    throw new IllegalStateException(
        "No order satisfied the guarded update"
    );
}
```

Variables `orderId`, `stamp`, `authorizedTenantId`, and `cluster` come from a trusted service/context. This illustrative snippet omits cluster configuration, retries, and error mapping.

**Important:** `cluster.query(...)` is still direct SDK SQL++ DML; it does not invoke Spring Data's `AuditingEntityCallback` even when `cluster` is Spring-injected. `SELECT` queries via repositories differ from DML via the SDK.

### Never use query parameters to substitute arbitrary identifiers

Named parameters bind **values**. Bucket/scope/collection identifiers in SQL++ statements must be resolved through a trusted registry/allowlist. Never interpolate user-supplied scope names into SQL++ strings assuming parameter binding protects the keyspace.

## 14. INSERT, UPSERT, and MERGE must distinguish create from update

SQL++ examples:

```sql
-- Insert only if key does not exist:
INSERT INTO `shop`.`commerce`.`orders` (KEY, VALUE)
VALUES ($documentId, $validatedDocument);

-- Insert or replace if key exists:
UPSERT INTO `shop`.`commerce`.`orders` (KEY, VALUE)
VALUES ($documentId, $validatedDocument);
```

These DML statements do not run auditing automatically. `$validatedDocument` must already carry valid schema, actor/time, and tenant.

| Case | Policy |
| --- | --- |
| INSERT new entity | Set `createdAt/By` and, if `modifyOnCreate=true`, modified fields as well. |
| UPDATE existing entity | Preserve created fields; update modified fields alongside business data. |
| UPSERT existing entity | Avoid full-JSON overwrites missing created/schema/tenant fields. |
| MERGE matched | Update branch must preserve created metadata. |
| MERGE not matched | Insert branch must initialize creation metadata. |
| DELETE | JSON is removed; if deletion traceability is needed, use tombstones/events or soft deletes. |

Never apply “current actor + current time” to **both created and modified** across all MERGE branches; that erases the original creator/timestamp of existing documents.

## 15. Bulk UPDATE: especially dangerous in shared collections

Example job archiving multiple orders:

```sql
UPDATE `shop`.`commerce`.`orders` AS o
SET o.status = "ARCHIVED",
    o.lastModifiedBy = $jobActor,
    o.lastModifiedAt = $jobTimestamp
WHERE o.tenantId = $authorizedTenant
  AND o.status = "CLOSED";
```

Without `USE KEYS`, Query Service may need appropriate indexes; review query plans, RBAC, and consistency. Before running in production:

1. Verify service identity and authorized tenant.
2. Constrain `WHERE` by tenant and business predicates.
3. Check expected document count and preview with `SELECT` in an appropriate environment.
4. Have a backup/rollback strategy and cap batch sizes.
5. Attach `jobId`/`commandId`, actor, and contract-compliant timestamp.
6. Reconcile modified row counts and inspect KV samples.
7. Never alter `createdBy/createdAt` on existing documents.
8. Monitor impacts on TTL, indexes, and cluster traffic.

A shared timestamp across a batch can be an intentional policy (“batch start time”), but **do not claim it as the individual commit time of every document**.

## 16. SELECT, QueryScanConsistency, and verifying audits

After a KV insert, `collection.get(id)` reads the latest state on the active KV Service; a SQL++ finder over a secondary index may not see the document yet due to asynchronous index updates.

Query to find missing metadata:

```sql
SELECT META(o).id AS documentId,
       o.createdBy,
       o.lastModifiedBy
FROM `shop`.`commerce`.`orders` AS o
WHERE o.lastModifiedBy IS MISSING
LIMIT 100;
```

If Query Service returns empty right after a write, two very different possibilities exist:

- The document actually has complete audit metadata.
- Index/scan consistency has not yet exposed the document to the query.

To diagnose: **read via KV directly first**, verify keyspace and JSON, and then inspect index/query consistency. When business needs require SQL++ read-your-writes, consider `REQUEST_PLUS` or mutation-state consistency while accepting higher latency.

**Stronger query consistency never adds missing audit fields.**

## 17. DELETE paths, TTL, and audit trails cannot rely on four fields alone

If a worker calls:

```java
orders.remove("order::1001");
```

or SQL++:

```sql
DELETE FROM `shop`.`commerce`.`orders` AS o
USE KEYS $documentId;
```

the document is gone, along with its `lastModifiedBy` metadata. A Spring callback recording only the “last modifier” does not create an immutable deletion history.

If deletion auditing is needed, consider:

- **Soft delete:** `deletedAt/deletedBy` with status, authorization, and CAS.
- **Tombstone or audit event:** stores reason, actor, command ID, key, and timestamp.
- **Transactional outbox:** reliably emits events after commit when transactions are supported.
- **CDC/DCP:** observes mutations, though actor/business context and retention must still be added.

When a document expires via **server-side TTL**, no Spring `AuditorAware` is called to set `deletedBy="system"` or a new `lastModifiedAt`. Never confuse TTL with an actor-driven business deletion.

## 18. SDK transactions and auditing boundaries

A transaction executed through the Couchbase Java SDK is an **SDK transaction**, not `repository.save(...)`. Example:

```java
cluster.transactions().run(ctx -> {
    // ctx.get(collection, id)
    // ctx.replace(existingTransactionResult, newJson)
    // ctx.insert(collection, newId, json)
});
```

Even though `ctx.replace(...)` saves the document in Couchbase, it **does not trigger** Spring Data's `@CreatedDate` or `AuditorAware`. The handler must populate metadata in the JSON sent.

### Transaction lambdas can re-execute

Couchbase may retry transaction attempts on contention or transient errors. Therefore:

1. Create/accept a stable **command ID** in the service, rather than generating a fresh ID every time the lambda runs.
2. Resolve the actor from an authenticated principal or service identity.
3. Define timestamp semantics: command receipt time, attempt time, or commit time; **never pretend `Instant.now()` is exact commit time**.
4. Read the current document inside the transaction.
5. Re-check domain rules and ownership on the read state.
6. Set modified fields together with business changes.
7. Use `ctx.replace/insert/remove` inside the transaction; never mix non-transactional SDK KV writes assuming they commit together.
8. Never call email/payment/broker APIs directly inside a lambda that can retry.

**Note:** concurrent transactional SDK mutations and non-transactional writes on the same document must follow Couchbase's transaction guidelines; never rely on Spring Data callbacks for coordination.

## 19. SDK transaction example: updating an order and writing an outbox event

A recoverable pattern is saving order state and the **intent to publish an event** in one transaction, with a worker dispatching the message afterward. Java SDK example:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

import java.time.Clock;
import java.time.Instant;

Collection orders = cluster.bucket("shop")
    .scope("commerce")
    .collection("orders");

Collection outbox = cluster.bucket("shop")
    .scope("operations")
    .collection("outbox_events");

String orderId = "order::1001";
String commandId = "cmd::confirm::73ab";

// Actor must be authenticated by the service before the transaction.
String actorId = "service:order-command";
String requestedAt =
    Instant.now(Clock.systemUTC()).toString();

cluster.transactions().run(ctx -> {
    TransactionGetResult current =
        ctx.get(orders, orderId);

    JsonObject order =
        current.contentAs(JsonObject.class);

    if (!"NEW".equals(order.getString("status"))) {
        throw new IllegalStateException(
            "Order is not NEW"
        );
    }

    order.put("status", "CONFIRMED");
    order.put("lastModifiedBy", actorId);
    order.put("lastModifiedAt", requestedAt);

    ctx.replace(current, order);

    JsonObject event = JsonObject.create()
        .put("eventId", "event::" + commandId)
        .put("orderId", orderId)
        .put("eventType", "ORDER_CONFIRMED")
        .put("actorId", actorId)
        .put("occurredAt", requestedAt)
        .put("deliveryState", "PENDING");

    ctx.insert(
        outbox,
        "outbox::" + commandId,
        event
    );
});
```

This snippet illustrates **transaction boundaries**, requiring SDK transaction setup, matching permissions and collections, domain authorization, duplicate-command handling, and rollback handling. It does **not** guarantee exactly-once delivery to a broker; a worker can publish and crash before marking `SENT`, so consumers need deduplication/idempotency by event ID.

### Why not call auditRepository.save inside a callback?

If a Spring Data callback calls `auditRepository.save(...)` whenever an order is saved, you introduce a **hidden** mutation that is not automatically atomic with the order mutation. It can also re-run on retries or migrations. When durable audit events are required, **explicitly** write the event/outbox inside an appropriate transaction or reliable workflow.

### createdBy/createdAt when moving collections

If also saving an archive document to `shop.archive.orders_history`, never copy CAS from the live order and treat it as the archive's CAS: the two documents have independent metadata. Also decide whether the archive document preserves the original creator or adds dedicated `archivedBy/archivedAt` fields.

## 20. Reactive SDK also bypasses ReactiveAuditorAware

Inside the same WebFlux app, two completely different paths exist:

```java
// Spring Data reactive path:
Mono<OrderDocument> a =
    reactiveOrderRepository.save(entity);

// Direct Couchbase reactive SDK path:
Mono<MutationResult> b =
    sdkCollection.reactive().upsert(
        entity.getId(),
        JsonObject.create().put("status", "CONFIRMED")
    );
```

The second path **does not automatically invoke** `ReactiveAuditingEntityCallback`/`ReactiveAuditorAware`, even though both use Reactor `Mono`.

A `ReactiveAuditorAware<String>` can read:

```java
return ReactiveSecurityContextHolder.getContext()
    .flatMap(ctx ->
        Mono.justOrEmpty(ctx.getAuthentication())
    )
    .filter(Authentication::isAuthenticated)
    .map(Authentication::getName);
```

Yet this bean only participates in Spring Data's auditing infrastructure when invoked; **SDK `reactive().upsert(...)` has no awareness that the bean exists**.

If you must use the reactive SDK, the service should:

- Resolve the actor at a **trusted WebFlux/job boundary**.
- Verify permissions and tenant inside a managed reactive publisher.
- Populate JSON audit metadata per unified contract.
- Use reactive KV CAS/transactions as required.
- Return the publisher to the caller rather than calling `subscribe()` and ignoring errors.
- Never call `block()` on the event loop just to retrieve an actor or metadata.

### Retries/resubscription

A `retry(2)` can resubscribe upstream, re-evaluating actor/time and retrying the mutation. It **does not** reload CAS, cannot tell whether an earlier timeout committed, and does not provide exactly-once side effects. On CAS conflicts, use load → revalidate → save with bounded retries.

## 21. Import, ETL, backup restore, and XDCR

A system may update Couchbase via `cbimport`, ETL pipelines, migration scripts, restores, or XDCR. These paths do not invoke Spring Data callbacks in another JVM.

### Metadata policy by data source

| Source data | How to handle audit fields |
| --- | --- |
| Has trustworthy historical `createdAt/By` | Preserve both original fields; optionally record `importedAt/By`. |
| Unknown creator/creation time | Mark `unknown` or import source metadata per policy; never fabricate users. |
| Job alters business status | Set modified fields to an authenticated **service/job actor**. |
| Schema-only migration | Consider dedicated `migratedAt/migrationId`, preserving creation history. |
| XDCR replicates JSON and metadata | Verify replication semantics; never treat the “receiving actor” as creator. |
| Snapshot restore | Do not overwrite `createdAt` with restore time if semantics mean original creation. |

Never infer the creator from the technical Couchbase account used by an importer. One service credential can write on behalf of millions of users.

**DCP/CDC** can supply a mutation stream to help build audit trails, yet a raw mutation stream lacks full **business actor** context unless writers record actors or command correlations. A durable audit log needs its own retention, schema, deduplication, recovery, and security controls.

## 22. Minimum contract between Spring Data writers and direct writers

When multiple clients write to `shop.commerce.orders`, maintain shared documentation and contract tests:

| Field | Definition | Direct writer rule |
| --- | --- | --- |
| `createdAt` | Initial creation timestamp | Set on insert; immutable on update. |
| `createdBy` | Creator's stable actor ID | Obtained from trusted source; preserved on update. |
| `lastModifiedAt` | Policy-defined modification time | Updated alongside business mutations. |
| `lastModifiedBy` | Most recent writer's stable actor ID | Never taken from unauthenticated public payloads. |
| `tenantId` | Owner/tenant | Resolved via registry and verified for ownership. |
| `_class` or discriminator | Converter type metadata | Preserved or emitted matching actual mapping value. |
| `schemaVersion` if used | Application schema version | Separate from CAS. |
| CAS | Server metadata | From SDK get-result/mutation-result; never incremented manually. |
| Expiry/TTL | Server metadata/policy | Preserved or updated per explicit business rules. |
| `commandId` if used | Idempotency/correlation | Stable across retries of one business command. |

Watch field names and types carefully: `@Field`, custom conversions, or `@TypeAlias` can make real JSON **differ from Java entity fields**. If an SDK writer writes ISO-string `createdAt` while Spring Data expects epoch numbers, the two can produce incompatible data. Capture a **raw JSON baseline** from repository saves in integration tests.

## 23. Tenant routing, security, and query identifiers

Suppose you have:

```text
shop.tenant_acme.orders
shop.tenant_globex.orders
```

Actor `user:alice` might hold write access to Acme but read-only access to Globex. Auditing actor **does not** prove membership.

Direct SDK/query workflow:

1. Authenticate principal or service identity.
2. Authorize tenant and action on the target resource.
3. Resolve bucket/scope/collection from an **allowlisted tenant registry**.
4. Select the right SDK `Collection` or query context.
5. Verify `tenantId` inside the document when using shared collections.
6. Apply the domain command with metadata from trusted actor/clock.
7. Use CAS/transactions when required.
8. Emit metrics/correlation for traceability without leaking tokens or PII.

Never take raw scope/collection names from unchecked user input and concatenate them into SQL++; bind parameters apply to **values** and do not prevent identifier injection.

With multiple buckets, calling `inScope("...")` on a Template **does not switch the bucket** managed by that Template/ClientFactory. Likewise, SDK `bucket("shop").scope("...")` must target a registry-approved bucket.

## 24. Observability: detecting missing or invalid metadata

A data-quality audit query:

```sql
SELECT META(o).id AS documentId,
       o.tenantId,
       o.createdBy,
       o.lastModifiedBy
FROM `shop`.`commerce`.`orders` AS o
WHERE o.createdAt IS MISSING
   OR o.createdBy IS MISSING
   OR o.lastModifiedAt IS MISSING
   OR o.lastModifiedBy IS MISSING
LIMIT 100;
```

This predicate assumes a policy where **all four fields are present from creation**, e.g., `modifyOnCreate=true` and mandatory actor. If `modifyOnCreate=false` or unknown actors are permitted, adjust the check accordingly.

Metrics to track:

- Count/rate of documents missing audit fields by tenant and writer source.
- CAS conflicts, duplicate keys, timeouts/ambiguous outcomes.
- Counts of direct SDK mutations, SQL++ DMLs, and migrations.
- Clock skew and timestamp anomalies.
- Unbackfilled legacy document counts.
- Pending or duplicate outbox dispatches (if used).

**Note:** SQL++ queries can experience index lag/scan consistency delays. When inspecting a specific document, use a **KV get on the exact collection** to avoid mistaking query lag for “auditing was skipped.”

## 25. Unit testing actor/time policies without Couchbase

Assuming the `AuditStamp` record from earlier (actor ID + `Instant`). Test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AuditStampTest {

    @Test
    void producesStableStampFromFixedClock() {
        Instant at =
            Instant.parse("2026-11-25T03:00:00Z");

        Clock clock = Clock.fixed(at, ZoneOffset.UTC);

        AuditStamp stamp =
            AuditStamp.create("service:order-api", clock);

        assertEquals("service:order-api", stamp.actorId());
        assertEquals(at, stamp.timestamp());
    }

    @Test
    void rejectsMissingActor() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new AuditStamp(
                "", Instant.parse("2026-11-25T03:00:00Z")
            )
        );
    }
}
```

This DB-free test proves stamp policy; it **does not** prove JSON mapping, tenant/CAS handling, or callbacks. Integration tests are needed per write path.

## 26. Baseline integration test: repository.save with auditing

Prepare a test cluster and Spring context:

- Bucket `shop`, scope `commerce`, collection `orders`.
- Entity with `@Version` and the four audit annotations.
- `@EnableCouchbaseAuditing`, controllable auditor/time providers.
- Real repository, not mocked.
- Java SDK `Cluster` as an independent oracle.

Test flow:

1. Actor Alice, clock t1 → save new entity with ID.
2. Assert `createdAt/By` are populated; if `modifyOnCreate=true`, modified fields too.
3. Read raw JSON via SDK to record the **actual schema**.
4. Actor Bob, clock t2 → load entity and update.
5. Assert created fields remain intact; modified fields change.
6. Read raw SDK JSON and CAS.
7. Use baseline JSON/fixture for direct SDK writer tests.

Test snippet:

```java
String id = "it::spring::" + java.util.UUID.randomUUID();

OrderDocument created = orderRepository.save(
    new OrderDocument(id, "tenant-acme", "NEW")
);

assertNotNull(created.getCreatedAt());
assertNotNull(created.getCreatedBy());

var raw = sdkCluster.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .get(id)
    .contentAsObject();

assertEquals(created.getCreatedBy(),
    raw.getString("createdBy"));
```

This is a test body needing an app context, JUnit static imports, fixtures, configuration, and cleanup. Do not hardcode `raw.getString("createdAt")` across converters if the real schema differs.

## 27. Negative test: SDK insert missing audit fields

An important regression test is **intentionally bypassing** Spring Data:

```java
String id =
    "it::sdk-no-audit::" + java.util.UUID.randomUUID();

var orders = sdkCluster.bucket("shop")
    .scope("commerce")
    .collection("orders");

orders.insert(
    id,
    JsonObject.create()
        .put("status", "NEW")
        .put("tenantId", "tenant-acme")
);

var raw = orders.get(id).contentAsObject();

assertFalse(raw.containsKey("createdBy"));
assertFalse(raw.containsKey("lastModifiedAt"));
```

This test **proves direct SDK calls do not run auditing automatically**; it is not a production implementation. Use unique keys, a dedicated test cluster, and cleanup.

Next, run `DirectOrderCreator.create(...)` with a trusted actor/time; assert the inserted document carries complete metadata matching Spring Data's baseline JSON schema.

**Do not test solely via `repository.findById`**: an SDK document missing `_class` or discriminator may fail mapping/queries in subtle ways. SDK KV raw reads serve as the oracle.

## 28. Testing direct replace/mutateIn with CAS

### Testing stale replace

1. Seed a document with `createdBy=alice` and an initial modified actor.
2. Writers A and B both read `CAS=X`.
3. Writer A replaces `status` + `lastModified` = `CONFIRMED`/A → succeeds.
4. Writer B replaces with `CAS=X` → `CasMismatchException`.
5. Raw KV still reflects A; created fields remain untouched by B.

Assertion example:

```java
assertThrows(
    com.couchbase.client.core.error.CasMismatchException.class,
    () -> orders.replace(
        id, staleBody,
        replaceOptions().cas(staleCas)
    )
);
```

This requires `staleBody/staleCas` from a read **before** A's update. Confirm the exact exception for your SDK version; never catch all exceptions and pass.

### Testing atomic mutateIn

A `mutateIn` call contains three specs: `status`, `lastModifiedAt`, `lastModifiedBy`. Assert after success that all three changed. If one invalid spec errors, assert **no partial document mutation** occurred. Test with a stale CAS to ensure failed writers change no metadata.

**Atomic sub-document mutations are not multi-document transactions.** Test separately when updating an order and an audit/outbox event together.

## 29. Testing SQL++ DML: metadata does not update automatically

A test comparing both paths:

1. Seed a document via Spring Data with Alice/t1.
2. Run SQL++ `UPDATE ... SET status = "CONFIRMED"` without metadata fields.
3. Read raw KV: status updated, `lastModified` still Alice/t1.
4. Run guarded `UPDATE` binding `lastModifiedAt/By` from Bob/t2.
5. Read KV: modified became Bob/t2, created remained Alice/t1.
6. If `RETURNING` is empty, classify key/tenant/state rather than assuming “not found.”
7. Verify bulk SQL++ updates do not touch another tenant's documents.

Tests like this catch regressions when a developer swaps `repository.save` for raw SQL++ to “optimize speed” and forgets audit fields.

## 30. Testing SDK transactions and outbox

Seed a `NEW` order and run a transaction:

- Update order to `CONFIRMED` and modified metadata.
- Insert outbox event with a stable event ID.
- Commit → both order and event exist.
- Throw inside the lambda before commit → assert neither mutation committed.
- Retry with duplicate `commandId` after commit → service distinguishes valid duplicate requests from conflicts.
- Worker dispatching events can retry; consumer must dedupe by event ID.

Sequential `orders.save(order); outbox.save(event);` calls **do not form a transaction** when run independently. Use the supported transaction API covering both documents or an appropriate recovery workflow.

## 31. Reactive testing: Spring Data vs. reactive SDK

| Path | Testing |
| --- | --- |
| `ReactiveCouchbaseRepository.save(entity)` | Enable `@EnableReactiveCouchbaseAuditing`, actor from Reactor context; use `StepVerifier`. |
| `ReactiveCouchbaseTemplate.upsertById(...).one(entity)` | Verify callback wiring on the actual Template. |
| `collection.reactive().upsert(id, JsonObject)` | Negative test showing missing audit fields without an adapter. |
| `cluster.reactive().query("UPDATE ...")` | DML does not trigger Spring Data callbacks. |

Use two publishers with two principals to test isolation; never store current actor in mutable static/singletons. Never call `subscribe()` inside services and discard results/errors.

## 32. QA matrix by writer

| Code | Writer | Expectation |
| --- | --- | --- |
| W01 | Repository save/create | Created + modified populated per auditing config. |
| W02 | Entity Template save | Auditing works on the Template used. |
| W03 | SDK insert with `AuditStamp` | Complete JSON; insert-only rejects duplicate keys. |
| W04 | SDK upsert without audit | Negative test proving bypass. |
| W05 | SDK replace with CAS | Created preserved, modified updated. |
| W06 | SDK stale replace | Failed writer does not commit modified metadata. |
| W07 | SDK `mutateIn` | Business fields and audit fields atomic **within one document**. |
| W08 | SQL++ UPDATE without audit | Business field changes, audit does not auto-update. |
| W09 | Parameterized SQL++ UPDATE | Metadata matches schema and actor. |
| W10 | SQL++ bulk UPDATE | Never touches unauthorized tenants/keyspaces. |
| W11 | SQL++ INSERT/UPSERT/MERGE | Create/update branches enforce right semantics. |
| W12 | DELETE / TTL | Never assume Spring auditing records deletion actor automatically. |
| W13 | SDK transaction/outbox | Transaction atomicity and retry logic. |
| W14 | Reactive repository | Actor resolved from the right subscriber. |
| W15 | Direct reactive SDK | Does not auto-run `ReactiveAuditorAware`. |
| W16 | Import/ETL/restore | Never fakes creator/time; follows backfill policy. |
| W17 | SQL++ finder/index lag | Distinguishes index consistency from missing raw JSON. |
| W18 | Multi-bucket/scope | SDK oracle reads the exact target collection. |
| W19 | Custom converter/`_class` | SDK-created JSON compatible with Spring Data. |
| W20 | Unauthenticated actor | Service rejects or applies trusted job policy. |

## 33. Operational issues and remedies

| Symptom | Common cause | Remedy |
| --- | --- | --- |
| Order status changes while `lastModifiedBy` stays old | Raw SDK/SQL++ DML omitted audit fields. | Use an adapter setting actor/time alongside mutations. |
| Spring Data save has audits, job does not | Job uses direct SDK. | Standardize writer adapters and test separately. |
| `createdAt` disappears after SDK upsert | Full-JSON upsert sent a partial payload. | Use insert/CAS replace and preserve created fields. |
| `_class` disappears and repository queries miss doc | Direct JSON omitted discriminator. | Align schemas/converters and verify mapping. |
| Date parse error after SQL++ update | Timestamp format mismatches converter. | Align JSON/time format contract and test round-trips. |
| CAS conflict occurs yet notification already went out | Side effect ran before commit or during retry. | Use outbox/idempotency and commit-based workflows. |
| SDK code has CAS yet writes wrong tenant | CAS is not authorization. | Check principal/ownership/keyspace. |
| Batch UPDATE alters another tenant's data | `WHERE` lacked tenant filter or wrong keyspace chosen. | Allowlist keyspaces, require tenant predicates, add negative tests. |
| SQL++ `RETURNING` is empty | Missing key, tenant/state mismatch, or wrong condition. | Classify cause rather than assuming not-found. |
| SQL++ finder misses newly written document | Index lag/scan consistency. | Check KV oracle, indexes, and `REQUEST_PLUS` if needed. |
| `mutateIn` updates only status | Forgot metadata specs. | Update business and audit paths in the same `mutateIn`. |
| SDK replace wipes TTL | Expiry options/preserve policy unclear. | Configure `preserveExpiry` and test. |
| Transaction sends email twice | Lambda retried with external side effect. | Write outbox inside transaction, dispatch after commit. |
| `lastModifiedAt` earlier than prior write | Clock skew across writers. | Sync/monitor clocks; use CAS for concurrency. |
| DCP event lacks last actor | Writer omitted identity/business context. | Include actor/`commandId` and schema-defined event logs. |
| Import metadata stamps current user as creator | Confused import actor/time with original creation. | Use separate `importedBy/importedAt`; preserve history. |
| Reactive SDK lacks audit actor | `ReactiveAuditorAware` only runs in Spring Data pipeline. | Resolve identity in service and write JSON manually. |
| SDK saves and repository reads disagree | Different type aliases/schemas/date converters. | Cross-path integration tests and JSON baselines. |

## 34. Applied questions

**Question 1.** A job calls `collection.upsert(id, json)`. Spring Data has `@EnableCouchbaseAuditing` enabled—does `lastModifiedAt` update automatically?

**Answer:** No. Direct SDK KV calls bypass Spring Data callbacks.

**Question 2.** Why can an SDK upsert wipe out `createdBy`?

**Answer:** Upsert can replace the entire JSON document with a new payload lacking original fields; use insert-only for create, and read–CAS replace preserving created fields for updates.

**Question 3.** Does CAS changing mean the Java auditor ran?

**Answer:** No. CAS is mutation metadata issued by Couchbase, independent of the four application-populated audit fields.

**Question 4.** Is `mutateIn` updating status and metadata together atomic?

**Answer:** Yes, within **a single document** when specs belong to the same command; not automatically atomic across multiple documents.

**Question 5.** Does SQL++ `UPDATE ... SET status=...` invoke `BeforeConvertCallback`?

**Answer:** No. Query Service executes DML on the server without invoking Spring JVM callbacks.

**Question 6.** If SQL++ `RETURNING` yields zero rows, does that mean the document does not exist?

**Answer:** Not necessarily. A `WHERE` tenant/state mismatch or missing key can both yield zero rows.

**Question 7.** Why not bind a scope name with `$scope` as a SQL++ value?

**Answer:** Named parameters bind expressions/values; keyspace identifiers must be resolved and allowlisted separately.

**Question 8.** Can SDK transactions write both an order and an outbox event?

**Answer:** Yes, with a supported transaction API where the handler sets audit fields itself; Spring Data annotations do not run automatically inside SDK transactions.

**Question 9.** Transaction callbacks can retry. Should you send emails inside them?

**Answer:** No if side effects are non-idempotent; use an outbox and dispatch after commit.

**Question 10.** Does a TTL-expired document automatically set `lastModifiedBy="system"`?

**Answer:** No. Server-side expiry is not a Spring Data save callback.

**Question 11.** Does a reactive SDK call returning `Mono` run `ReactiveAuditorAware`?

**Answer:** Not automatically. Only Spring Data reactive mapping paths with reactive auditing configured invoke that SPI.

**Question 12.** Why should tests use raw SDK KV reads rather than only `repository.findById`?

**Answer:** To get an independent oracle verifying JSON/CAS in the exact keyspace without masking shared routing/converter bugs between save and find.

## 35. Code review checklist

- [ ] Inventoried all writers: repositories, Templates, blocking/reactive SDK, SQL++, imports, ETL, XDCR, and scripts.
- [ ] Assigned an explicit **audit policy owner** for every writer.
- [ ] Direct SDK calls are never confused with Spring Data entity callbacks.
- [ ] Unified schema exists for created/modified fields and timestamp formats.
- [ ] `createdAt/By` set only on creation; updates preserve original values.
- [ ] `lastModifiedAt/By` updated alongside business mutations.
- [ ] Actors authenticated and authorized; never read from arbitrary bodies/headers.
- [ ] Explicit job/service identities exist when no HTTP user is present.
- [ ] Injectable `Clock` configured with clock-skew monitoring.
- [ ] `@Version` treated strictly as CAS, never a revision counter.
- [ ] SDK replace/`mutateIn` enforce CAS where lost updates must be prevented.
- [ ] CAS conflicts handled with bounded reload/revalidate/retry.
- [ ] Create-only operations are not replaced with unconditional upserts.
- [ ] SQL++ DML binds values and allowlists keyspace identifiers.
- [ ] Bulk SQL++ UPDATE enforces tenant predicates and scope limits.
- [ ] Zero `RETURNING` rows are not blindly treated as not-found.
- [ ] SDK transactions use `ctx` APIs properly with no external side effects inside lambdas.
- [ ] Outbox/deduplication used when durable audit events or notifications are required.
- [ ] Reactive SDK paths have dedicated audit adapters if bypassing Spring Data.
- [ ] Type discriminators, custom converters, and `schemaVersion` preserved.
- [ ] TTL/expiry preserved or updated according to policy.
- [ ] Migrations preserve creation history rather than fabricating creators.
- [ ] Negative tests prove SDK/SQL++ writes bypass auditing.
- [ ] Spring Data saves serve as JSON schema baselines.
- [ ] SQL++ query/index consistency tested alongside SDK oracles.
- [ ] Multi-tenant/multi-bucket integration tests verify exact keyspaces.
- [ ] Logs/metrics never leak credentials or sensitive data.

## 36. Conclusion

Direct write paths—**Java SDK KV**, **`mutateIn`**, **SQL++ DML**, **SDK transactions**, **reactive SDK**, **import/ETL/XDCR**, and **TTL**—can mutate Couchbase data **without triggering Spring Data auditing**. That differs fundamentally from saving entities via audited repositories or entity Templates.

For trustworthy metadata, every writer needs explicit **actor/time, schema, and permission policies**: preserve creation metadata, update modification metadata alongside business mutations, use CAS/transactions when needed, enforce tenant isolation, and account for TTL. For SQL++, bind parameters, restrict keyspaces, and inspect results; for SDK transactions, keep side effects out of retryable lambdas. When immutable history or reliable messaging is required, build a dedicated outbox/event/CDC pipeline.

**How to verify decisions:** test every write path—including **negative tests proving callbacks do not run automatically**—and use the Java SDK to inspect raw JSON and CAS independently in the exact `bucket.scope.collection`.

## References

1. [Spring Data Couchbase — Entity Modeling & Auditing](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version` and the four entity auditing annotations.
2. [Spring Data Couchbase — AuditingEntityCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/AuditingEntityCallback.html): Spring Data pre-/post-convert callbacks.
3. [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity Templates and direct SDK paths.
4. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository CRUD, KV, and SQL++ queries.
5. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): insert/upsert/replace, CAS, and expiry.
6. [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `mutateIn`, atomic multiple specs, and CAS.
7. [Couchbase SQL++ — UPDATE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): `USE KEYS`, `SET`, `WHERE`, `RETURNING`, RBAC.
8. [Couchbase SQL++ — INSERT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/insert.html): `INSERT INTO ... (KEY, VALUE)`.
9. [Couchbase SQL++ — UPSERT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/upsert.html): creating or replacing documents.
10. [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction API, retries, and side effects.
11. [Couchbase Java SDK — Transaction Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html): attempt, rollback, commit.
12. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): limits of callbacks and events.
13. [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): `AuditorAware`, `ReactiveAuditorAware`, and principal sources.

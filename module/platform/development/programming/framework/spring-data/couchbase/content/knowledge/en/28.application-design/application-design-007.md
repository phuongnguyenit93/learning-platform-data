# Soft Delete, Effective-Data Filtering, and TTL Interactions

## 1. The Problem: "No Longer Displayed" Differs from "Deleted from Couchbase"

In an e-commerce application, buyers cancel orders, support staff hide records, stock reservations expire, and background jobs clean up old data after a retention window. All four scenarios make a record **disappear from active listings**, yet they do not mean the same thing:

```text
10:00  Order #A is created                      -> ACTIVE
10:15  User requests deletion from the UI      -> DELETED (soft)
10:16  GET active orders omits #A
30 days later: retention period elapses        -> purge eligible
When purge worker runs: document is physically removed
```

Calling `repository.deleteById(id)` immediately at 10:15 can destroy transaction history, dispute-resolution records, retry deduplication data, or mistake-recovery capabilities. Conversely, merely setting `deleted=true` while forgetting to filter in other queries leaks deleted records.

This lesson belongs to the **Application Design** chapter of **SPRING_DATA_COUCHBASE**. The module covers document access via Spring Data, repositories, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. Here we focus on designing data lifecycles to handle **soft deletes, effective-record filtering, and TTL without violating business invariants**.

**After this lesson, you will be able to:**

1. Distinguish soft deletes, business cancellations, business expiration, Couchbase expiry, and hard deletes.
2. Design documents with `lifecycleState`, `deletedAt`, `purgeAfter`, `legalHold`, and `@Version`.
3. Place effective-record predicates across every query path, including tenants, pagination, and counts.
4. Handle `MISSING`, `NULL`, legacy documents, and KV key-lookup paths.
5. Implement safe soft-delete and restore operations with CAS, preventing duplicate side effects and concurrency races.
6. Apply `@Document(expiry=...)`, KV `expiry`, and `preserveExpiry` accurately per version and retention policy.
7. Design purge workers with CAS rechecks, legal holds, audit/outbox handling, and failure tests.

> **Technical scope:** Java 17+, Spring Data Couchbase 5.x/6.x with a compatible Spring Boot BOM, and Couchbase Java SDK 3.x. Code snippets are layer-specific fragments across API/application/persistence rather than a single-file runnable project. Converter and expiry interactions depend on SDK/Server versions, bucket/collection policies, and mutation types; run integration tests before production.

## 2. Five Concepts to Keep Separate

| Concept | Condition | Document still in KV? | Mechanism |
| --- | --- | --- | --- |
| **Soft delete** | `lifecycle_state="DELETED"` | Yes, until purged | Application updates document |
| **Business cancellation** | `business_status="CANCELLED"` | Usually yes | Domain state machine |
| **Business expiration** | `valid_until_ms <= now` | Usually yes | Service/Query evaluates against Clock |
| **Couchbase TTL/expiry** | Expiry metadata reached deadline | Unreadable as live record; physical cleanup may lag | Server handles expiration |
| **Hard delete / purge** | Remove call or retention cleanup | Gone as a regular document | KV/SQL++/maintenance |

**Soft delete is not TTL.** A `DELETED` document may still need to be kept for months for auditing; an `ACTIVE` document whose TTL expires may vanish from read paths before the Service ever transitions it to `DELETED`.

**Order cancellation is not necessarily soft deletion.** A `CANCELLED` order should still be visible in the buyer's history, whereas a soft-deleted order is usually excluded from default listings. Never collapse business status and visibility/storage lifecycle into one flag.

### 2.1. Lifecycle Diagram

```mermaid
flowchart LR
  ACTIVE["ACTIVE"]
  DELETED["DELETED"]
  HELD["DELETED + LEGAL_HOLD"]
  PURGE["Purge eligible"]
  GONE["PURGED"]
  ACTIVE -->|"SoftDelete + CAS"| DELETED
  DELETED -->|"Restore per policy"| ACTIVE
  DELETED -->|"Place legal hold"| HELD
  HELD -->|"Release hold"| DELETED
  DELETED -->|"Retention elapsed, no hold"| PURGE
  PURGE -->|"Purge worker recheck"| GONE
```

`PURGE` is a **derived state**, not necessarily stored in the document. `deletedAt`, `purgeAfter`, and Couchbase `expiryTime` are three distinct timestamps that must never be conflated:

```text
createdAt:   creation timestamp
validUntil:  business expiration (not necessarily a soft delete)
deletedAt:   when the soft-delete command committed
purgeAfter:  earliest physical deletion time per retention policy
expiryTime:  TTL metadata managed by Couchbase
```

## 3. Choosing a Soft-Delete Model and Invariants

Three common patterns:

| Pattern | Data shape | Strengths | Risks |
| --- | --- | --- | --- |
| Boolean flag | `deleted=true/false` | Simple | Lacks audit/retention metadata |
| Timestamp | nullable `deleted_at_ms` | Records deletion time | `NULL`/`MISSING` differences |
| **State + audit** | `lifecycle_state`, `deleted_at_ms`, `deleted_by`, `purge_after_ms` | Easy to enforce policies and test | Must keep fields consistent |

Example document before deletion:

```json
{
  "tenant_id": "store-01",
  "customer_id": "C-42",
  "business_status": "PAID",
  "lifecycle_state": "ACTIVE",
  "created_at_ms": 1795595400000,
  "valid_until_ms": null,
  "deleted_at_ms": null,
  "deleted_by": null,
  "delete_command_id": null,
  "purge_after_ms": null,
  "legal_hold": false,
  "total_minor": 250000
}
```

After soft deletion:

```json
{
  "tenant_id": "store-01",
  "customer_id": "C-42",
  "business_status": "PAID",
  "lifecycle_state": "DELETED",
  "created_at_ms": 1795595400000,
  "valid_until_ms": null,
  "deleted_at_ms": 1795597200000,
  "deleted_by": "actor-17",
  "delete_command_id": "delete-K-17",
  "purge_after_ms": 1798189200000,
  "legal_hold": false,
  "total_minor": 250000
}
```

Timestamps are illustrative; tests should use `Clock.fixed`. `total_minor` stores currency in minor units. `business_status` belongs to the Order domain; never let a delete command alter payment or refund state outside business workflows.

**Required invariants:**

1. `ACTIVE`: no `deletedAt`/`deletedBy` under the new schema.
2. `DELETED`: populated `deletedAt`, valid actor, `deleteCommandId`, and purge deadline.
3. `legalHold=true`: never purge even past `purgeAfter`.
4. Repeated DELETE with same `commandId`: replay/no-op, never emit notifications/outbox twice.
5. Restore must be allowed by the state machine, authorization, and retention/unique-key policies.
6. CAS protects single-document writes only—it is not a business revision or idempotency key.

### 3.1. `MISSING`, `NULL`, and `false` Are Not Equivalent

Legacy records might omit `lifecycle_state` or `deleted_at_ms`; newer records might hold JSON `null`. SQL++ distinguishes **MISSING** (field absent), **NULL**, and Boolean `false`. Therefore:

```sql
-- Do not assume legacy MISSING means ACTIVE:
WHERE o.deleted = FALSE

-- Nor automatically return TRUE when state is MISSING:
WHERE o.lifecycle_state != "DELETED"
```

Write `lifecycle_state="ACTIVE"` explicitly on creation and migrate legacy data. If temporary legacy support is needed, use conditional fallbacks keyed by a **trusted schema version**, rather than treating every missing field as effective.

## 4. Entity Mapping in Spring Data Couchbase

```java
package com.example.shop.orders.persistence;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_id")
    private String customerId;

    @Field("business_status")
    private String businessStatus;

    @Field("lifecycle_state")
    private String lifecycleState;

    @Field("created_at_ms")
    private Long createdAtMillis;

    @Field("valid_until_ms")
    private Long validUntilMillis;

    @Field("deleted_at_ms")
    private Long deletedAtMillis;

    @Field("deleted_by")
    private String deletedBy;

    @Field("delete_command_id")
    private String deleteCommandId;

    @Field("purge_after_ms")
    private Long purgeAfterMillis;

    @Field("legal_hold")
    private Boolean legalHold;

    @Field("total_minor")
    private Long totalMinor;

    @Version
    private Long version;

    public OrderDocument() {}
    // Add getters/setters or real mapping constructors.
}
```

`@Id` is the document key; `@Version` maps CAS metadata, **not** `deleteCommandId`. `@Scope`/`@Collection` designate the configured keyspace. This example intentionally attaches no expiry to Order because the document must remain until retention workflows permit purging.

```java
package com.example.shop.orders.persistence;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

**Warning:** `repository.findAll()`, `repository.findById()`, and derived queries **do not automatically hide soft-deleted documents**. If a Controller returns entities directly or a service forgets lifecycle predicates, deleted data reappears. Repositories are just the access layer; the "show only effective records" policy must be enforced consistently by application/read adapters.

### 4.1. When Is `@Document(expiry=...)` Appropriate?

```java
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document(expiry = 900) // 15 minutes, for temporary data.
@Scope("sales")
@Collection("temporary_views")
public class TemporaryViewDocument {
    // @Id and required fields...
}
```

Spring Data Couchbase supports `@Document(expiry=...)`, `expiryUnit`, and `expiryExpression`; expiry values can be applied/recomputed on save operations per mapper contract. **Never** copy `@Document(expiry=900)` onto Order expecting "soft delete after 15 minutes": that is TTL data expiration, not soft deletion.

Similarly, `touchOnRead=true` with document expiry can trigger **sliding expiration** on KV reads depending on version/configuration. Never rely on read-triggered extensions to govern fixed retention for deleted records.

## 5. Define "Effective" Before Writing Any Query

An explicit definition for **active orders**:

```text
isEffective(order, now, caller) =
    caller is authorized for tenant/order
    AND order.lifecycleState == ACTIVE
    AND order.deletedAt == null
    AND (order.validUntil == null OR order.validUntil > now)
```

`legalHold` **never makes a deleted order effective again**; legal hold only blocks purging. `businessStatus=CANCELLED` may still count as effective for viewing order history depending on endpoint requirements; never mix payment status filters with lifecycle state.

The contract should state explicitly that `validUntil == now` counts as **expired** because the condition is `validUntil > now`. Capture one `Clock` timestamp **once per request/query** rather than calling `System.currentTimeMillis()` per row and shifting the boundary mid-filter.

### 5.1. Define Read Paths by Purpose

| Read path | Visibility scope | Security requirements |
| --- | --- | --- |
| `GET /orders` | `ACTIVE` + within validity window only | Tenant, customer permissions, filters, and paging |
| `GET /orders/{id}` | Effective documents only unless endpoint has history mode | KV read **must still check** lifecycle |
| `GET /orders/history` | May include `CANCELLED` but never soft-deleted | Caller permissions on the order |
| `GET /admin/deleted-orders` | `DELETED` only per policy | Admin/auditor role, audit logging, pagination |
| `GET /admin/retention-candidates` | `DELETED`, `purgeAfter <= now`, no hold | Purge worker service identity |
| Analytics / ETL | Per goal, possibly including deleted | Data governance, sensitive data controls, dedicated policy |

**Do not expose a generic `findAll()` repository method for arbitrary Controller use.** Use descriptive methods such as `findEffectiveForTenant`, `findDeletedForAudit`, and `findPurgeCandidates` in separate adapters/ports; admin read paths must never be accidentally reused by public APIs.

### 5.2. SQL++ Querying the Effective Set

```sql
SELECT META(o).id AS documentId,
       o.customer_id AS customerId,
       o.business_status AS businessStatus,
       o.created_at_ms AS createdAtMillis,
       o.total_minor AS totalMinor
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.lifecycle_state = "ACTIVE"
  AND (o.deleted_at_ms IS MISSING OR o.deleted_at_ms IS NULL)
  AND (o.valid_until_ms IS MISSING
       OR o.valid_until_ms IS NULL
       OR o.valid_until_ms > $nowMillis)
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT $limit OFFSET $offset;
```

**Parenthesis placement is critical.** Writing:

```sql
WHERE o.tenant_id = $tenantId
  AND o.lifecycle_state = "ACTIVE"
  AND o.valid_until_ms IS MISSING
   OR o.valid_until_ms > $nowMillis
```

allows the `OR` branch to return **documents from other tenants or deleted documents** when ungrouped from mandatory predicates. Multi-tenant API queries need tests with tenant B data matching the right-hand side of `OR`.

### 5.3. Bind Parameters; Never Concatenate SQL++ from Query Parameters

SDK adapter:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import java.time.Clock;

public java.util.List<JsonObject> findEffective(
        Cluster cluster,
        String trustedTenantId,
        int limit,
        int offset,
        Clock clock) {

    if (trustedTenantId == null || trustedTenantId.isBlank()
            || limit < 1 || limit > 100
            || offset < 0 || offset > 10_000) {
        throw new IllegalArgumentException("Invalid filter");
    }

    String sql = """
        SELECT META(o).id AS documentId,
               o.customer_id AS customerId,
               o.business_status AS businessStatus,
               o.created_at_ms AS createdAtMillis,
               o.total_minor AS totalMinor
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.tenant_id = $tenantId
          AND o.lifecycle_state = "ACTIVE"
          AND (o.deleted_at_ms IS MISSING
               OR o.deleted_at_ms IS NULL)
          AND (o.valid_until_ms IS MISSING
               OR o.valid_until_ms IS NULL
               OR o.valid_until_ms > $nowMillis)
        ORDER BY o.created_at_ms DESC, META(o).id DESC
        LIMIT $limit OFFSET $offset
        """;

    JsonObject params = JsonObject.create()
            .put("tenantId", trustedTenantId)
            .put("nowMillis", clock.millis())
            .put("limit", limit)
            .put("offset", offset);

    return cluster.query(sql,
            queryOptions().parameters(params).readonly(true))
            .rowsAsObject();
}
```

This method returns `JsonObject` to a **persistence adapter**; real APIs map rows to `OrderSummary` and `OrderSummaryResponse` rather than leaking raw SDK rows to Controllers. `trustedTenantId` must come from an authenticated context, never an arbitrary HTTP query parameter. If per-`customerId` access rules apply within a tenant, push that predicate into the query **before `LIMIT`/`OFFSET`/count**, not after pagination.

### 5.4. `Page` and `count` Must Share Identical Predicates

```sql
SELECT RAW COUNT(1)
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.lifecycle_state = "ACTIVE"
  AND (o.deleted_at_ms IS MISSING OR o.deleted_at_ms IS NULL)
  AND (o.valid_until_ms IS MISSING
       OR o.valid_until_ms IS NULL
       OR o.valid_until_ms > $nowMillis);
```

Counting by `tenant_id` alone while omitting state/expiry **leaks deleted record counts** and skews pagination. Abstract **the same filter logic** for both page and count queries, while constructing **separate** `Query`/query requests so count never inherits `LIMIT/OFFSET`.

Two SQL++ calls do not automatically share an instant snapshot: if deletes, restores, or expirations occur in between, total and page contents can drift. For "Load more" UIs, consider `Slice` fetching `size + 1` to avoid counting.

### 5.5. Derived Repositories and `CouchbaseTemplate`

When filtering only by lifecycle flag and tenant, a derived query works:

```java
java.util.List<OrderDocument> findByTenantIdAndLifecycleState(
        String trustedTenantId, String lifecycleState);
```

Yet that method **is insufficient** for `validUntil` and `deletedAt` policies, and does not enforce per-customer permissions. For richer predicates, use a repository fragment with `CouchbaseTemplate`/`QueryCriteria` (verifying field alias and OR grouping in your version) or parameterized SQL++ inside a dedicated adapter.

Template example **filtering only simple supported predicates**:

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query query = Query.query(
        QueryCriteria.where("tenantId").is(trustedTenantId));
query.addCriteria(
        QueryCriteria.where("lifecycleState").is("ACTIVE"));

var activeCandidates = template
        .findByQuery(OrderDocument.class)
        .matching(query)
        .all();
```

**Do not treat `activeCandidates` as a complete effective-records API** when use cases also enforce `validUntil`/`deletedAt`/paging: it is only an initial filter. A complete implementation builds predicates matching section 5.2's SQL++ **before** pagination and counting. Construct fresh `Query` instances per request rather than holding mutable `QueryCriteria` in singletons.

### 5.6. Reads by Document Key Still Require Lifecycle Checks

```java
public OrderDocument getEffectiveById(
        OrderRepository repository,
        String trustedTenantId, String documentId, long nowMillis) {

    OrderDocument doc = repository.findById(documentId)
            .orElseThrow(OrderNotFoundException::new);

    if (!trustedTenantId.equals(doc.getTenantId())
            || !"ACTIVE".equals(doc.getLifecycleState())
            || doc.getDeletedAtMillis() != null
            || (doc.getValidUntilMillis() != null
                && doc.getValidUntilMillis() <= nowMillis)) {
        throw new OrderNotFoundException();
    }
    return doc;
}
```

`OrderNotFoundException` is a project-defined domain exception; production code also checks **order/customer permissions**, not just tenant. Keys can be guessed, and KV `findById` **knows nothing** about soft-delete rules. Returning `404` for deleted or unauthorized records avoids leaking existence; audit endpoints can follow a separate contract with dedicated authorization.

## 6. Secondary Indexes and Effective-Data Filtering

Multi-document SQL++ queries require secondary indexes. A starting index:

```sql
CREATE INDEX ix_orders_tenant_state_created
ON `shop`.`sales`.`orders`(
    tenant_id, lifecycle_state, created_at_ms DESC
);
```

A **partial index** restricted to ACTIVE documents can also be considered:

```sql
CREATE INDEX ix_orders_active_tenant_created
ON `shop`.`sales`.`orders`(
    tenant_id, created_at_ms DESC
)
WHERE lifecycle_state = "ACTIVE";
```

These are **alternative or complementary options**, not a requirement to deploy both. The query planner must recognize that `WHERE lifecycle_state = "ACTIVE"` satisfies the partial index predicate; run `EXPLAIN` on the final SQL++, including any type discriminator added by Spring Data.

### 6.1. Why Do Indexes Not Replace Soft-Delete Predicates?

An ACTIVE index speeds up searches, yet **does not stop** another query from reading `DELETED` documents if it omits the predicate. `repository.findAll` or a raw SDK query still has physical RBAC access to those records.

**Indexes are accelerators; access control and visibility live in application/query contracts.** Sensitive records need proper RBAC and separated audit endpoints, not just partial indexes.

### 6.2. `valid_until_ms` Predicates Can Make Queries Expensive

This predicate:

```sql
AND (o.valid_until_ms IS MISSING
     OR o.valid_until_ms IS NULL
     OR o.valid_until_ms > $nowMillis)
```

has multiple `OR` branches that can limit optimal index usage. You can lower query cost in a newer schema by storing a sentinel far-future timestamp, maintaining `is_effective` via workflows, or separating collections/read models. However, **any precomputed flag must be refreshed as time advances**—never rely on a static `isEffective=true` once `validUntil` has passed.

For high-throughput use cases, compare `EXPLAIN` plans, index-entry/fetch counts, sorts, and p95/p99 latency rather than guessing composite indexes without data statistics.

### 6.3. Index Lag Is No Excuse to Drop State Filters

A recent soft-delete KV mutation may not appear in secondary indexes instantaneously. A `NOT_BOUNDED` query can return stale results briefly depending on consistency and index load. If **deleted records must vanish immediately**, pick an appropriate **scan consistency** such as `REQUEST_PLUS` or supported read-your-writes mechanisms and test empirically.

`REQUEST_PLUS` waits for indexes to catch up to mutations committed up to query start per Query Service contracts, at the cost of higher latency. It **does not** turn two page/count queries into a single snapshot or force asynchronous projections outside the Query Service to catch up.

For event-driven read models, track event revisions/lag metrics and fall back to KV source-of-truth reads where security or immediate visibility is required.

## 7. Implementing Soft Deletes with Spring Data and CAS

A soft-delete command should carry **actor**, trusted tenant, ID, and an idempotency/command ID. Never let a Controller accept a full `OrderDocument` from `@RequestBody` and toggle `deleted=true`.

```java
package com.example.shop.orders.application;

public record SoftDeleteOrderCommand(
        String trustedTenantId,
        String orderId,
        String actorId,
        String commandId
) {}
```

The Service verifies the actor is allowed to delete **that specific order**, checks the state machine, determines retention timestamps by policy, and executes a CAS-guarded mutation. Minimal example (place each public class/record in its own Java file):

```java
package com.example.shop.orders.application;

import com.example.shop.orders.persistence.OrderDocument;
import com.example.shop.orders.persistence.OrderRepository;
import java.time.Clock;
import java.time.Duration;
import org.springframework.stereotype.Service;

@Service
public class OrderDeletionService {
    private final OrderRepository repository;
    private final OrderAccessPolicy accessPolicy;
    private final Clock clock;

    public OrderDeletionService(
            OrderRepository repository,
            OrderAccessPolicy accessPolicy,
            Clock clock) {
        this.repository = repository;
        this.accessPolicy = accessPolicy;
        this.clock = clock;
    }

    public DeleteOutcome softDelete(SoftDeleteOrderCommand command) {
        validate(command);

        OrderDocument doc = repository.findById(command.orderId())
                .orElseThrow(OrderNotFoundException::new);

        if (!command.trustedTenantId().equals(doc.getTenantId())) {
            throw new OrderNotFoundException();
        }
        accessPolicy.assertCanDelete(
                command.trustedTenantId(), command.actorId(), doc);

        if ("DELETED".equals(doc.getLifecycleState())) {
            // Do not emit extra events or overwrite deletedAt on retry.
            if (command.commandId().equals(doc.getDeleteCommandId())) {
                return new DeleteOutcome(false, doc.getDeletedAtMillis());
            }
            // Repeated DELETEs can return no-op per contract; if exact command
            // matching is required, use a separate receipt and return conflict.
            throw new AlreadyDeletedException();
        }
        if (!"ACTIVE".equals(doc.getLifecycleState())) {
            throw new IllegalStateException("State does not allow deletion");
        }

        long deletedAt = clock.millis();
        long purgeAfter = Math.addExact(
                deletedAt, Duration.ofDays(30).toMillis());

        doc.setLifecycleState("DELETED");
        doc.setDeletedAtMillis(deletedAt);
        doc.setDeletedBy(command.actorId());
        doc.setDeleteCommandId(command.commandId());
        doc.setPurgeAfterMillis(purgeAfter);

        // @Version Long on OrderDocument maps CAS metadata.
        // If another writer edited the document concurrently, save conflicts.
        repository.save(doc);
        return new DeleteOutcome(true, deletedAt);
    }

    private static void validate(SoftDeleteOrderCommand c) {
        if (c == null || c.trustedTenantId() == null
                || c.trustedTenantId().isBlank()
                || c.orderId() == null || c.orderId().isBlank()
                || c.actorId() == null || c.actorId().isBlank()
                || c.commandId() == null || c.commandId().isBlank()) {
            throw new IllegalArgumentException("Invalid delete command");
        }
    }
}

public record DeleteOutcome(boolean changed, Long deletedAtMillis) {}
```

`OrderAccessPolicy`, `OrderNotFoundException`, and `AlreadyDeletedException` are project-defined types. `OrderAccessPolicy` must verify the **actor from authenticated identity**, never trusting a raw client-supplied `actorId`. Beyond permissions, real Services enforce domain invariants: whether an order undergoing payment or dispute can be soft-deleted or requires a separate cancellation workflow.

**The snippet above omits retries and outbox**, covered below. Spring Data's `@Version` protects writes when the entity was loaded with matching CAS; integration-test actual mapping behavior. Even if the HTTP DELETE endpoint returns `204`, the Service must never silently overwrite concurrent updates.

### 7.1. Handling CAS Conflicts Without Blind Retries

Two requests A and B both read an `ACTIVE` record:

```text
A: reads CAS=V1; sets state=DELETED
B: reads CAS=V1; updates shipping address
A: saves CAS V1 -> succeeds, CAS becomes V2
B: saves CAS V1 -> OptimisticLockingFailureException
```

If B catches the error and saves without CAS, it can accidentally resurrect `ACTIVE`. Proper handling: **re-read the latest document**, re-check lifecycle and edit rules, then decide between conflict or bounded retry. A soft-delete retry after timeout must similarly re-read and check `deleteCommandId`.

Illustrative bounded retry loop:

```java
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        return service.softDelete(command);  // Re-reads entity each attempt.
    } catch (OptimisticLockingFailureException conflict) {
        if (attempt == 2) {
            throw conflict;
        }
        // Bounded backoff per policy. Next attempt must
        // re-evaluate state, tenant, and business permissions.
    }
}
throw new IllegalStateException("Unable to complete delete command");
```

This retry loop belongs in an orchestration layer using `org.springframework.dao.OptimisticLockingFailureException`. Never catch **all** exceptions to retry: authorization errors, corrupted schemas, and forbidden state transitions are not transient CAS conflicts.

### 7.2. Repeated DELETE: Final State vs. Command Outcome

HTTP `DELETE` is idempotent in **intended effect**: resending the same request does not "delete the resource more." Still, response codes may differ between first and subsequent calls. Valid contracts include:

| Scenario | Contract A | Contract B |
| --- | --- | --- |
| First DELETE | `204 No Content` | `204 No Content` |
| Repeated DELETE after soft delete | `204`, no-op | `404`/`409` per policy |
| Different command ID on already-deleted resource | `204` per state goal | Conflict / receipt policy |
| Unauthorized or wrong tenant | `404` / `403` per security policy | Same, without leaking existence |

Crucially, **never change `deletedAt` or emit `OrderDeleted` a second time** on retries of the same command. When exact replay of the initial response across multi-step workflows is needed, use a `CommandReceipt` keyed by `(tenant, actor, operation, idempotencyKey)`, fingerprint, and committed outcome.

### 7.3. Outbox Must Commit With the Mutation, Never Publish Before Commit

Anti-pattern:

```java
repository.save(order); // soft delete
eventPublisher.publish(new OrderDeleted(order.getId()));
```

The process can crash between both calls. Conversely, publishing before `save` emits events for mutations that fail with CAS conflicts. When downstream consumers need notifications (search index removal, delivery cancellation, audits), pick one:

1. Embed a **pending event** in the Order document saved via **one CAS mutation**, then publish asynchronously via worker.
2. Or write **Order + Outbox document** inside **one Couchbase transaction** using APIs that actually enlist in the transaction.

Publishers may redeliver events after timeouts; consumers must deduplicate using a stable `eventId`. When deleting an order also requires releasing reservations/inventory in another system, Couchbase transactions **do not** span external services: use sagas/compensation and idempotency.

### 7.4. Never Use Soft Delete to Replace Compensating Cancellations

Hiding a `PAID` order from the UI does not issue a **refund**, and an expired reservation does not automatically restore inventory. Those actions require **dedicated commands and business state machines**, safely recording effects/outbox entries before source data becomes purge-eligible.

## 8. Restore: Conditional State Reversal and Races with Purge

Restoring is not just `deleted=false`. Before restoring:

- Caller must be authorized to restore.
- Document must still exist and remain within any grace period.
- Domain rules must permit `DELETED -> ACTIVE` rather than requiring a new record.
- Previously held unique keys (username/SKU) must not have been claimed by someone else.
- No legal hold, retention rule, or compliance check forbids restoration.
- A purge worker must not simultaneously delete the record.

Service method example with `@Version`:

```java
public OrderDocument restore(
        String trustedTenantId, String documentId,
        String actorId, long nowMillis) {

    OrderDocument doc = repository.findById(documentId)
            .orElseThrow(OrderNotFoundException::new);

    if (!trustedTenantId.equals(doc.getTenantId())) {
        throw new OrderNotFoundException();
    }
    accessPolicy.assertCanRestore(
            trustedTenantId, actorId, doc);

    if (!"DELETED".equals(doc.getLifecycleState())
            || doc.getPurgeAfterMillis() == null
            || doc.getPurgeAfterMillis() <= nowMillis) {
        throw new RestoreNotAllowedException();
    }

    // Domain must verify restorability, including unique keys and
    // business status. Across multiple documents: use a transaction.
    doc.setLifecycleState("ACTIVE");
    doc.setDeletedAtMillis(null);
    doc.setDeletedBy(null);
    doc.setDeleteCommandId(null);
    doc.setPurgeAfterMillis(null);
    return repository.save(doc);  // CAS protects against concurrent purge/update.
}
```

This is an illustrative method in a Service injected with `repository`/`accessPolicy`; `RestoreNotAllowedException` is project-defined. Tenant checks run **before** order-level permissions; real authorization verifies principal, resource ownership, and action rather than trusting a self-asserted actor ID.

If a purge worker reads CAS V1 on a `DELETED` document while restore writes `ACTIVE` and advances CAS to V2, `remove(cas=V1)` must conflict. If the worker removes first, restore finds the document absent and cannot "undelete" by flipping a flag. Post-purge recovery requires valid archives/backups and a dedicated **recreation workflow**.

**Audit history:** clearing `deletedAt` on restore should not erase past deletion records if legal or operational audits require them. Store history in an event/outbox/audit collection with controlled retention rather than growing an unbounded audit array inside Order.

## 9. Couchbase TTL: Storage Metadata, Not a Domain Command Scheduler

Couchbase can **automatically expire documents** based on expiry metadata. This works nicely for sessions, caches, temporary tokens, and rebuildable data, yet requires great care with orders, payments, reservations, or records that must persist until a business decision occurs.

### 9.1. How Does TTL Work at the Application Level?

At creation time, you can specify an expiration duration:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import java.time.Duration;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

collection.insert(
        "tmp::cart::abc",
        JsonObject.create()
                .put("tenant_id", "store-01")
                .put("status", "PENDING"),
        insertOptions().expiry(Duration.ofMinutes(15)));
```

Or specify an **absolute instant** once the deadline is calculated:

```java
import java.time.Instant;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

Instant deadline = Instant.parse("2026-11-26T08:30:00Z");
collection.insert(
        "tmp::view::xyz",
        JsonObject.create().put("kind", "TEMP_VIEW"),
        insertOptions().expiry(deadline));
```

Java SDK 3.x provides `expiry(Duration)` and `expiry(Instant)` overloads; verify limits and interpretation for your SDK/server version. `Duration` computes relative expiry; `Instant` passes an absolute deadline. Never embed epoch seconds into JSON and assume it acts as **TTL metadata**.

Once expired, a document is no longer visible as a live resource via normal KV/Query reads; physical cleanup across replicas, backups, or sync pipelines follows its own schedule. **Never build business logic expecting a callback to fire at the exact instant the clock hits the deadline.**

### 9.2. Reading Expiry Metadata via SDK

```java
import java.time.Instant;
import java.util.Optional;
import static com.couchbase.client.java.kv.GetOptions.getOptions;

var found = collection.get(
        documentId, getOptions().withExpiry(true));
Optional<Instant> currentExpiry = found.expiryTime();
```

`expiryTime()` returns `Optional<Instant>`; empty means no expiry is set on that document. Never call `found.contentAsObject().getLong("expiryTime")` unless you also store a separate **business field**: expiry metadata does not automatically appear inside the JSON body.

You can inspect metadata in SQL++:

```sql
SELECT META(o).id AS documentId,
       META(o).expiration AS expiryEpochSeconds
FROM `shop`.`sales`.`orders` AS o
USE KEYS "order::store-01::A";
```

`META(o).expiration` expresses expiration in **Unix epoch seconds**; `0` means no expiry in metadata. That **differs in units** from `valid_until_ms` or `purge_after_ms`, which our examples store in **epoch milliseconds**. Convert by 1000 explicitly; never compare `META(o).expiration < $nowMillis` directly. Being indexable does not make metadata a lifecycle constraint: a soft-deleted document can have expiration 0, while a business-effective record may carry its own retention TTL.

### 9.3. Updates Can Wipe Out TTL If Unhandled

Default `replace`/`upsert` mutations can reset expiry instead of keeping the prior deadline. If a `PENDING` document with 10 minutes left has a note updated and loses its TTL, it outlives policy limits.

When business rules require **preserving the existing expiry**:

```java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

var found = collection.get(documentId);
JsonObject body = found.contentAsObject();
body.put("note", "Early delivery");

collection.replace(
        documentId,
        body,
        replaceOptions()
                .cas(found.cas())
                .preserveExpiry(true));
```

`preserveExpiry(true)` on KV mutations requires **Couchbase Server 7.0+**. On older servers, read the current expiry and pass it back using supported options while handling conflicts; never assume `replace` keeps TTL automatically.

**Why include CAS?** If another writer concurrently changed note, status, or expiry, a non-CAS `replace` can overwrite changes or carry over a forbidden deadline. `preserveExpiry` handles **retaining lifetime**, while CAS handles **concurrent writes**—neither replaces the other.

### 9.4. Sometimes "Preserve Expiry" Is Business-Wrong

Suppose a stock reservation initially has a 15-minute TTL, then moves to `PAYMENT_DISPUTE`, which must be retained for 7 days for reconciliation. Transitioning state while **preserving the 15-minute TTL** will delete the record mid-dispute.

Decisions:

| Action | Appropriate expiry policy |
| --- | --- |
| Editing a note on a temporary view | Preserve existing TTL if no extension is desired |
| Explicitly extending a session | Set a fresh TTL per sliding-session policy |
| Logged-out session | Delete/revoke immediately; never wait for TTL to cut access |
| Soft-deleted Order kept 30 days | **Never set TTL shorter than retention**; usually keep until purge job |
| Reservation needing stock release on deadline | Track `expiresAt` with worker/saga, not TTL alone |
| Placing a legal hold on a record | Ensure storage policy prevents expiry before hold resolves |
| Purging rebuildable read-model snapshots | Set explicit TTL aligned with cache/projection SLA |

**Retention policy overrides SDK convenience options.** `preserveExpiry=true` is not a universal default; explicitly choose preserve, extend, shorten, or clear per lifecycle transition.

### 9.5. Bucket and Collection `maxExpiry`

Besides per-document expiry, Couchbase supports expiry limits at bucket/collection level. A collection can inherit bucket settings; **never-expire** collection flags and `maxExpiry` precedence vary across server/SDK versions.

Before storing audit or legal-hold records, verify:

1. Does bucket/collection `maxExpiry` cause documents to expire automatically?
2. Does `@Document(expiry=...)` inject TTL on insert/save/update?
3. Do SDK adapters accidentally pass `expiry(Duration.ZERO)` or misapply `preserveExpiry`?
4. Do documents entering `LEGAL_HOLD` still carry an old TTL that will delete them early?
5. Do restores or migrations reset deadlines?

Never assume passing `expiry = 0` in a mutation always overrides collection/bucket `maxExpiry`. Verify effective rules against your **running cluster configuration**. When records must never expire independently of application decisions, choose an appropriate keyspace/collection rather than relying solely on a local annotation.

### 9.6. Spring Data Annotations and "Does Saving Reset TTL?"

`@Document(expiry = 900)` sets relative expiry via Spring Data mapping. `@Document(expiryExpression = "...")` uses Spring property resolution—not an arbitrary formula reading `deletedAt` to compute `purgeAfter`. Per Spring Data documentation, the expression value can be re-evaluated during Template save/insert/update calls.

That means a `repository.save` round-trip may not preserve expiry the way a developer expects. For data with strict retention, **test expiry metadata directly** after insert, update, soft-delete, restore, and backfill rather than checking only JSON fields.

### 9.7. SQL++ UPDATE and Preserving Expiry

SQL++ mutations also have specific expiry rules. Java SDK `QueryOptions.preserveExpiry(true)` for document-modifying queries requires **Couchbase Server 7.1+**. It is **not** the same flag as `ReplaceOptions.preserveExpiry(true)` (Server 7.0+) and should not be treated as a global toggle.

If a job uses SQL++ `UPDATE` to mark `DELETED` in bulk, you must:

- Verify expiry behavior for that SQL++ statement on your target server version.
- Check how `QueryOptions.preserveExpiry` applies, plus durability/transactions if needed.
- Avoid CAS-less, authorization-less `UPDATE` statements on documents subject to concurrent state changes.
- Track updated records using batched jobs and idempotent retries.

For aggregates with complex invariants, **read + validate + KV CAS replace** is usually clearer and safer than a sweeping `UPDATE` bypassing the state machine.

## 10. TTL Cannot Replace Business Expiration Workflows

Suppose `InventoryReservation` holds `quantity=2` with `expiresAt=12:00`. If Couchbase TTL deletes the reservation document at 12:00, **inventory does not automatically increment**. Nor do payment or reconciliation systems automatically know the hold was cancelled.

Proper workflow:

```mermaid
flowchart TD
    NEW["RESERVED, expiresAt = T"]
    CONFIRM["CONFIRMED"]
    EXPIRE["EXPIRING"]
    RELEASE["RELEASED"]
    CLEAN["Cleanup after retention"]
    NEW -->|"Payment succeeds before T"| CONFIRM
    NEW -->|"Worker detects now >= T"| EXPIRE
    EXPIRE -->|"Idempotent ReleaseStock"| RELEASE
    RELEASE -->|"TTL or purge"| CLEAN
```

Suppose a reservation has `status=RESERVED` and `expires_at_ms`. A scheduled worker queries due reservations:

```sql
SELECT META(r).id AS documentId, r.tenant_id, r.expires_at_ms
FROM `shop`.`sales`.`reservations` AS r
WHERE r.status = "RESERVED"
  AND r.expires_at_ms <= $nowMillis
ORDER BY r.expires_at_ms ASC
LIMIT $batchSize;
```

Each item must be **rechecked via KV/CAS or transaction** before transitioning `RESERVED` → `EXPIRED/RELEASING`. If payment just confirmed, the worker must never release stock based on a stale SQL++ snapshot. Record a `ReleaseStock` receipt/outbox entry with a stable command ID for crash recovery, and use TTL only afterward to clean auxiliary records.

**Do not rely solely on "expiry events" or DCP change streams as a millisecond-accurate, exactly-once scheduler.** Streaming/CDC can drive SLA-bounded pipelines, yet you still need lag budgets, deduplication, and reconciliation when watchers pause. TTL is document storage lifecycle, not a dependable millisecond domain timer.

## 11. Designing Purge Workers: Find Candidates via SQL++, Delete via CAS

Once retention ends, a background job can physically delete `DELETED` documents. This is a **destructive, hard-to-reverse operation**, so never run an unchecked `DELETE WHERE deleted_at_ms < now` in production.

Sufficient conditions to purge an Order in our example:

```text
state == DELETED
AND legalHold == false
AND purgeAfter != null
AND purgeAfter <= now
AND required audit/archive record is written and confirmed
AND no active operation/transaction requires retaining the resource
```

### 11.1. Use SQL++ to Find Candidates, Not to Make Final Decisions

```sql
SELECT META(o).id AS documentId,
       o.tenant_id AS tenantId,
       o.purge_after_ms AS purgeAfterMillis
FROM `shop`.`sales`.`orders` AS o
WHERE o.lifecycle_state = "DELETED"
  AND o.legal_hold = FALSE
  AND o.purge_after_ms <= $nowMillis
ORDER BY o.purge_after_ms ASC, META(o).id ASC
LIMIT $batchSize;
```

Supporting index:

```sql
CREATE INDEX ix_orders_purge_candidates
ON `shop`.`sales`.`orders`(
    lifecycle_state, legal_hold, purge_after_ms
);
```

**Why avoid advancing `OFFSET`?** As the worker deletes documents from the result set, increasing `OFFSET` skips over records shifting forward. Repeatedly fetch the **first batch** in sorted order after processing, or use proper keyset/cursor pagination aligned with sort keys and starvation guards. Every batch needs checkpointing, rate limiting, retries, and error observability.

Indexes can lag: a query selecting a candidate based on prior state does not mean that state **still holds at purge time**. Treat SQL++ purely as candidate discovery, and let KV/CAS perform final verification.

### 11.2. Purging a Document with Invariants and CAS

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import java.time.Clock;
import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

public boolean purgeIfEligible(
        Collection orders,
        String documentId,
        String expectedTenantId,
        Clock clock) {
    try {
        var found = orders.get(documentId);
        JsonObject body = found.contentAsObject();

        Long purgeAfter = body.getLong("purge_after_ms");
        Boolean legalHold = body.getBoolean("legal_hold");

        if (!expectedTenantId.equals(body.getString("tenant_id"))
                || !"DELETED".equals(
                        body.getString("lifecycle_state"))
                || !Boolean.FALSE.equals(legalHold)
                || purgeAfter == null
                || purgeAfter > clock.millis()) {
            return false;
        }

        // Assumes retention workflow already confirmed audit/archive
        // (if mandatory); that check/commit must be trustworthy.
        orders.remove(documentId, removeOptions().cas(found.cas()));
        return true;
    } catch (DocumentNotFoundException alreadyGone) {
        return false; // Repeated purge: document is already gone.
    } catch (CasMismatchException changed) {
        return false; // Restore/hold/update just happened: recheck next pass.
    }
}
```

This is a **single-document pattern** and does not prove archives/outbox committed. It must be invoked by a worker holding a **privileged purge service identity**, never an HTTP endpoint accepting arbitrary keys. `expectedTenantId` comes from a trusted query/service context, not an unverified claim.

**Races prevented by CAS:** if worker A reads an eligible document with CAS V1 while B concurrently sets `legal_hold=true` and writes CAS V2, `remove(cas=V1)` fails. Same if B restores to `ACTIVE` before removal. If `remove` commits first, restore detects the document is missing.

**Never retry a CAS mismatch using a CAS-less `remove`.** Re-read, inspect state/hold/deadline, and decide. Another worker may already have deleted it; `DocumentNotFoundException` can be a valid no-op per policy.

### 11.3. Confirm Archives and Outbox Before Purging

Suppose an audit snapshot must be retained before deletion:

```text
Purge candidate
   → archive state = PENDING
   → write archive + checksum + evidence per policy
   → archive state = COMMITTED
   → recheck legal hold + retention + CAS
   → purge Order
   → record/audit outcome
```

If the archive resides in **the same cluster and transaction boundary**, you can write archive/receipt/outbox and `ctx.remove(order)` in one Couchbase transaction where appropriate. If archives reside in external object storage, **never** expect `@Transactional` on the Service to roll back object storage; use sagas/reconciliation, manifests/checksums, idempotency, and confirmed durable archive writes prior to purging.

If purging must emit `OrderPurged`, never `remove` and directly `publish` without crash recovery. Write a replayable outbox/tombstone/receipt per design with stable event IDs and idempotent consumers. Post-purge, decide whether to retain a **minimal receipt** preventing same-ID recreation during retry windows.

### 11.4. Legal Holds Can Originate in Another System

The examples above assume `legal_hold` lives **inside the Order document**, so CAS guards races against purge. If legal holds live in a separate case-management service, reading an external hold and calling KV `remove` **is not atomic**. Coordinate through a shared owner/gate/state transition or store a consistent representation inside the transaction boundary so a valid hold cannot be ignored mid-purge.

Never assume "query saw no legal hold, so none exists" when hold state syncs asynchronously. That is a legal and operational hazard, not just a SQL++ tuning detail.

### 11.5. Purging Does Not Erase Every Copy Across the System

Removing a document from a collection does not instantly erase backups, logs, search indexes, caches, exports, downstream analytics, or cross-datacenter replicas. Personal-data erasure requests require an **end-to-end deletion/retention policy**:

- Inventory all data stores, caches, projections, backups/restores, and outboxes.
- Define erasure deadlines and conditions per system.
- Record execution trails and outcomes without leaking PII in audits.
- Never present a soft-delete flag as proof of permanent data erasure.

For batch-retained backups, deletion and restore workflows must satisfy organizational compliance obligations; never claim KV purge alone fulfills every legal erasure requirement.

## 12. Soft Delete, Hard Delete, and IDs/Tombstones

A soft-deleted Order usually retains its document key until purged. Once purged, a writer allowing `insert` with that ID could reuse the key—creating an **ABA / recreate hazard**:

```text
T0: document key X belongs to Order A
T1: A is soft-deleted and purged at X
T2: a new command creates Order B using the same key X
T3: a stale DELETE retry for A arrives and deletes B's key X
```

Solutions:

1. Never reuse resource IDs within promised windows; use UUIDs or stable command IDs.
2. For `If-Match` delete APIs, bind preconditions to the **resource generation** rather than deleting any document at that ID.
3. Retain tombstones/receipts keyed by `deleteCommandId` long enough to recognize stale retries.
4. For long-term recreation blocks, maintain a registry/unique guard keyed by business identity with its own lifecycle.
5. Cleanup workers must recheck owner/generation and CAS, not just the key.

### 12.1. Tombstones and Soft-Deleted Entities Do Not Have to Be Identical

| Representation | Contents | When to use |
| --- | --- | --- |
| Soft-deleted Order | Business fields + deletion metadata | Needed for restore, investigation, or retention period |
| Separate tombstone | ID, generation, deletion timestamp, minimal receipt | Prevent ID reuse after Order is purged |
| Command receipt | Operation + idempotency key/fingerprint + outcome | Replay exact command outcomes |
| Outbox event | `OrderDeleted`/`OrderPurged` + eventId | Downstream sync and idempotent processing |

Avoid keeping full PII inside tombstones when an irreversible identifier suffices under policy. Conversely, a tombstone whose TTL expires too early fails to guard against late retries arriving after that window.

### 12.2. Restores Must Re-Check Uniqueness

Suppose a deleted user's email or SKU was released and **claimed by someone else**. Restoring the old document with the same email/SKU without reclaiming unique guards breaks uniqueness. In guard-based systems, the restore transaction must reclaim required guards or reject the restore—never just flip `lifecycle_state="ACTIVE"`.

### 12.3. Key-Based Deletes Need No Secondary Index, Yet Still Need Authorization

`repository.findById` / SDK `collection.get` look up exact keys without needing GSIs. Knowing a key, however, never grants delete permission: the application must verify tenant, ownership, and business state **before** mutating. Never expose a `DELETE /admin/orders/{rawKey}` endpoint skipping actor/policy checks simply because keys embed tenant IDs.

## 13. Migrating Legacy Data and Interpreting `NULL`/`MISSING`

A legacy system might contain:

```json
{"tenant_id":"store-01","business_status":"PAID"}
```

while the new schema always populates `lifecycle_state`. Deploying queries filtering strictly for `ACTIVE` can make old records **vanish from the UI**; blindly treating every `MISSING` field as `ACTIVE` can make **legacy deleted records reappear**.

### 13.1. Expand → Migrate → Contract

| Step | Action | Verification |
| --- | --- | --- |
| **1. Audit** | Classify documents by schema, legacy flags, statuses, and expiry | Know all missing/conflicting sources |
| **2. Expand reader** | Add decoder handling both legacy and new schemas per verified policy | Zero previously deleted records reappear |
| **3. New writer** | Always populate lifecycle/audit fields on new writes | Zero new ambiguous documents produced |
| **4. Backfill** | Migrate states with CAS/transactions without clobbering concurrent updates | Error/unknown rates tracked via metrics |
| **5. Index cutover** | Create indexes/`EXPLAIN` for new predicates; switch APIs/workers | Accurate content/counts and latency |
| **6. Cleanup** | Remove fallbacks and legacy branches once all writers upgrade | Zero legacy documents left unread |

Never backfill blindly via `UPDATE ... SET lifecycle_state="ACTIVE"` for **all** documents missing state if old records carry `deleted=true` or `deleted_at`. Build version-verified mappings and quarantine corrupted records.

### 13.2. CAS During Backfill

Suppose a job reads a legacy document at 01:00, a user soft-deletes it at 01:01, and the job writes its stale copy at 01:02. An unconditional `upsert` **resurrects the deleted record**. Use CAS/transactions:

```text
GET document (CAS V1)
derive lifecycle from verified legacy fields
REPLACE document IF CAS == V1
  CAS mismatch -> reload, inspect current state, bounded retry
```

If documents carry TTLs, migrations must also specify **preserving vs. resetting expiry** per policy. Do not compare only JSON bodies before/after—inspect expiry metadata via the SDK.

### 13.3. Never Use Arbitrary `COALESCE` Instead of Explicit Policy

A compatibility SQL++ expression might read:

```sql
CASE
  WHEN o.schema_version = 1
       AND o.legacy_deleted = FALSE THEN "ACTIVE"
  WHEN o.schema_version = 1
       AND o.legacy_deleted = TRUE THEN "DELETED"
  ELSE o.lifecycle_state
END
```

This is **only an example when schema v1 genuinely has a verified legacy flag**, not a universal snippet for every document. Absent/null `legacy_deleted` needs its own policy; never turn unknown into `ACTIVE`. Post-migration, favor simple `lifecycle_state` predicates for maintainable indexes and code.

## 14. Reactive: Lifecycle Stays the Same; Publishers and Retries Change

In WebFlux apps, you can use `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, or `cluster.reactive()`. Switching from `OrderRepository` to a reactive repository **does not make soft-delete filtering or CAS automatically safe**; every predicate, authorization check, and state transition still applies.

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {
}
```

### 14.1. Reactive Soft Delete with `Mono.defer`

```java
import java.time.Clock;
import java.time.Duration;
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<DeleteOutcome> deleteReactive(
        ReactiveOrderRepository repository,
        SoftDeleteOrderCommand command,
        Clock clock) {

    // Identity and command were already validated/authorized upstream.
    final long requestedAt = clock.millis();
    final long deadline = Math.addExact(
            requestedAt, Duration.ofDays(30).toMillis());

    return Mono.defer(() ->
        repository.findById(command.orderId())
            .switchIfEmpty(Mono.error(new OrderNotFoundException()))
            .flatMap(doc -> {
                if (!command.trustedTenantId().equals(
                        doc.getTenantId())) {
                    return Mono.error(new OrderNotFoundException());
                }

                if ("DELETED".equals(doc.getLifecycleState())
                        && command.commandId().equals(
                                doc.getDeleteCommandId())) {
                    return Mono.just(new DeleteOutcome(
                            false, doc.getDeletedAtMillis()));
                }
                if (!"ACTIVE".equals(doc.getLifecycleState())) {
                    return Mono.error(
                            new IllegalStateException("Invalid command"));
                }

                doc.setLifecycleState("DELETED");
                doc.setDeletedAtMillis(requestedAt);
                doc.setDeletedBy(command.actorId());
                doc.setDeleteCommandId(command.commandId());
                doc.setPurgeAfterMillis(deadline);
                return repository.save(doc)
                        .map(saved -> new DeleteOutcome(
                                true, saved.getDeletedAtMillis()));
            })
    ).retryWhen(Retry.backoff(
            2, Duration.ofMillis(25))
        .filter(error ->
                error instanceof OptimisticLockingFailureException));
}
```

This is a **structural pattern**: principal/order authorization and domain invariants **must execute before mutation** (a reactive policy check can compose into `Mono`). Never treat `command.actorId()` as authorization proof merely because the DTO carries a string. `Mono.defer` ensures **fresh document reads on re-subscription/CAS retry**; `requestedAt` is fixed once per command invocation rather than recomputed on retries and shifting deadlines.

**Limitations:** this snippet emits no events; for audit/outbox needs, use a single-document embedded intent or a reactive transaction supported by your SDK/Spring Data version—never call brokers or email from retryable `flatMap` steps. `Retry.backoff` retries only `OptimisticLockingFailureException` a bounded number of times; authorization errors, invalid statuses, and missing documents must not retry.

### 14.2. Reactive Effective-Set Queries

A reactive search path should build **fresh `Query`/parameters per subscription**, accept a trusted tenant and snapshotted timestamp, and emit explicitly mapped `Flux<OrderSummary>` / `Mono<PageModel>`.

```text
Reactive HTTP Controller
  -> validated search command + authorized tenant + nowMillis
  -> ReactiveOrderSearchAdapter
  -> ReactiveCouchbaseTemplate / reactive SDK SQL++
  -> WHERE tenant AND ACTIVE AND validUntil policy
  -> map OrderSummaryResponse
```

Never write `Mono.just(blockingTemplate.findByQuery(...).all())`: the blocking call runs before the publisher is even created. Never call `.block()` on request paths. With `StepVerifier`, verify emissions, errors, and deferred subscriptions, while relying on **Couchbase integration tests** to verify actual queries, indexes, and expiry.

### 14.3. Timeout Retries Differ from CAS Conflict Retries

Retrying a `Mono` after transport errors or ambiguous transactions can re-run an already-committed command. When a command writes only `DELETED` with CAS and `deleteCommandId`, retries can recognize the prior write; when multi-document side effects exist, add receipts/outbox and reconciliation.

**Never write unbounded `publisher.retry()`** on delete paths with external side effects. Define retryable error classes, idempotency keys, attempt limits, backoff, and explicit `UNKNOWN` handling.

## 15. Testing: Effective Policy, CAS, TTL, and Purge Must Each Be Proven

A unit test checking `deleted=true` does not prove other queries omit deleted records or that server expiry metadata stayed intact. Multiple independent test layers are needed.

### 15.1. Fixture Matrix for "Effective" Queries

Assume `nowMillis=10000`, all records have distinct totals and share the same tenant unless noted:

| ID | Tenant | Lifecycle | deletedAt | validUntil | Expected GET effective |
| --- | --- | --- | --- | --- | --- |
| A | store-IT | ACTIVE | null | null | **Yes** |
| B | store-IT | ACTIVE | null | 12000 | **Yes** |
| C | store-IT | ACTIVE | null | 10000 | No (exact boundary) |
| D | store-IT | ACTIVE | null | 9000 | No |
| E | store-IT | DELETED | 8000 | null | No |
| F | other-IT | ACTIVE | null | null | No |
| G | store-IT | ACTIVE | **8000** | null | No, broken invariant |
| H | store-IT | **MISSING** | MISSING | null | No for new schema; separate legacy policy |
| I | store-IT | ACTIVE | **MISSING** | **MISSING** | Yes if current mapping permits |
| J | store-IT | ACTIVE | null | **0** | No |

Assertions must check **the exact set of IDs**, ordering, `totalElements`, and tenant isolation. Asserting count alone lets a query drop one valid Order while leaking one deleted Order and still report the same total.

### 15.2. Time-Boundary Unit Test

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

@Test
void boundaryAtValidUntilIsAlreadyExpired() {
    long nowMillis = 10_000L;
    assertThat(isEffective("ACTIVE", null, null, nowMillis))
            .isTrue();
    assertThat(isEffective("ACTIVE", null, 10_001L, nowMillis))
            .isTrue();
    assertThat(isEffective("ACTIVE", null, 10_000L, nowMillis))
            .isFalse();
    assertThat(isEffective("DELETED", 9_000L, null, nowMillis))
            .isFalse();
}
```

`isEffective(state, deletedAt, validUntil, now)` is a **pure helper function suggested by this exercise** following section 5's definition; a possible implementation:

```java
static boolean isEffective(
        String state, Long deletedAt, Long validUntil, long now) {
    return "ACTIVE".equals(state)
            && deletedAt == null
            && (validUntil == null || validUntil > now);
}
```

Place the test method inside a JUnit class using `Clock.fixed` for deletion and purge-deadline use cases. Unit tests do not distinguish `MISSING` from `NULL` because both may map to Java `null`; run raw JSON/SQL++ integration tests to verify those semantics.

### 15.3. CAS Integration Test on Two Copies

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.dao.OptimisticLockingFailureException;

OrderDocument first = repository.findById(documentId).orElseThrow();
OrderDocument second = repository.findById(documentId).orElseThrow();

first.setLifecycleState("DELETED");
first.setDeletedAtMillis(10_000L);
repository.save(first);

second.setBusinessStatus("SHIPPED");
assertThatThrownBy(() -> repository.save(second))
        .isInstanceOf(OptimisticLockingFailureException.class);
```

This snippet belongs **inside an integration test with real fixtures and repository**. It proves CAS/optimistic locking guards concurrent writes. Full soft-delete tests must also verify actor/tenant and command IDs, preventing another workflow from updating `businessStatus` once the lifecycle locks.

### 15.4. Testing TTL Metadata, Not Just JSON Bodies

```java
import static org.assertj.core.api.Assertions.assertThat;
import static com.couchbase.client.java.kv.GetOptions.getOptions;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

var before = collection.get(
        documentId, getOptions().withExpiry(true));
var savedExpiry = before.expiryTime();

var body = before.contentAsObject();
body.put("note", "updated");

collection.replace(
        documentId, body,
        replaceOptions().cas(before.cas()).preserveExpiry(true));

var after = collection.get(
        documentId, getOptions().withExpiry(true));
assertThat(after.expiryTime()).isEqualTo(savedExpiry);
```

Run this test on a **server supporting `preserveExpiry` (7.0+)** with a TTL long enough not to expire mid-test; expiry precision can round to seconds, so assert per API contract. On older servers, test the read-and-reapply expiry fallback. Also test a **non-preserving** mutation to observe real behavior on your bucket/collection.

### 15.5. Testing Purge and Legal Hold Under Races

Key test cases:

1. `DELETED`, `purgeAfter < now`, `legalHold=false` → worker removes document.
2. `DELETED`, `purgeAfter > now` → worker leaves document untouched.
3. `DELETED`, `legalHold=true` → never removed even past deadline.
4. `legalHold=null` or `MISSING` → **fail closed**, do not purge.
5. Worker reads CAS V1, then Service restores or sets hold at V2 → `remove(CAS V1)` conflicts.
6. Two workers pick the same key → one purge succeeds; the other is a no-op or conflict.
7. Already purged → DELETE retry per policy never accidentally deletes a new resource generation.
8. Archive unconfirmed → do not purge if policy requires archival.
9. Outbox publish fails post-commit → event stays queued for retry without loss.
10. Lagging SQL++ index → KV recheck still prevents erroneous deletion.

### 15.6. Time-Based Expiry Tests Should Not Expect "Exact Second" Precision

For **purely business `validUntil`**, inject `Clock` for sleep-free deterministic tests. For real Couchbase TTLs, use bounded polling with a sensible timeout to confirm KV returns not-found after expiry and check metadata beforehand; never assert that physical cleanup and every downstream index/replica update within the exact same millisecond.

In shared test suites, isolate test tenants/ID prefixes and delete exact document IDs in `@AfterEach`. Never run unfiltered `DELETE FROM orders` on a shared collection.

### 15.7. Testing Legacy Migration

Seed raw JSON:

```json
{"tenant_id":"store-IT","legacy_deleted":false,"schema_version":1}
```

```json
{"tenant_id":"store-IT","legacy_deleted":true,"schema_version":1}
```

```json
{"tenant_id":"store-IT","lifecycle_state":"ACTIVE","schema_version":2}
```

Verify compatibility readers/decoders per policy, confirm CAS backfills never overwrite concurrent soft deletes, and ensure post-migration queries return only effective records. When SDK-seeded documents omit `_class` while Spring Data queries expect a type discriminator, test with **matching entity-mapping configuration** so type-filter issues aren't mistaken for lifecycle bugs.

## 16. Anti-Patterns That Leak Deleted Data Back Into the System

### 16.1. Calling `deleteById` When Soft Delete Is Required

```java
// INCORRECT if the domain requires retaining state, audits, or restore.
repository.deleteById(documentId);
```

`deleteById` performs a physical delete per repository contract. It does not set `deletedAt`, `purgeAfter`, emit outbox events, or support restoration. Define an explicit `softDelete` method/application command with state transitions, authorization, CAS, and retention metadata.

### 16.2. Returning `findAll()` or Raw Entities from Controllers

```java
// DO NOT DO THIS: soft-deleted records can leak out.
@GetMapping("/orders")
public Iterable<OrderDocument> list() {
    return repository.findAll();
}
```

Replace with a read adapter exposing `findEffective`, returning allowlisted DTOs and enforcing tenant/permissions. Define **clearly named read paths**: `listCurrentOrders` and `listDeletedOrdersForAudit` with separate authorization.

### 16.3. Querying `WHERE deleted != TRUE` on Legacy Data

SQL++ evaluates `NULL`/`MISSING` using three-valued logic. `field != TRUE` does not automatically treat missing fields as `false`. Introduce an explicit v2 `lifecycle_state`, migrate data, and test both raw JSON `MISSING` and `NULL`. Never assume "missing field = active" without auditing legacy records.

### 16.4. Writing `OR` Clauses That Bypass Tenant Filters

```sql
-- WRONG:
WHERE tenant_id = $tenantId AND lifecycle_state = "ACTIVE"
   OR valid_until_ms > $nowMillis
```

The `OR` branch can leak cross-tenant or soft-deleted records. Always group predicates:

```sql
WHERE tenant_id = $tenantId
  AND lifecycle_state = "ACTIVE"
  AND (valid_until_ms IS MISSING
       OR valid_until_ms IS NULL
       OR valid_until_ms > $nowMillis)
```

If the schema also tracks `deleted_at_ms` as an invariant, include that predicate as shown in section 5.2.

### 16.5. Putting `@Document(expiry=900)` on Data Needing 30-Day Audit Retention

Documents can expire before retention workflows, outboxes, or legal holds finish. Keep temporary entities separate from core entities, verify bucket/collection `maxExpiry`, and never assume a TTL annotation equals "call softDelete at deadline."

### 16.6. Setting `preserveExpiry=true` on Every Update

Preserving a 15-minute TTL makes sense when editing a note on a temporary view, yet it is **wrong** when business rules require extending a payment dispute to 7 days. Decide whether to preserve, extend, shorten, or clear expiry per state transition instead of applying one flag everywhere.

### 16.7. Soft-Deleting and Expecting Stock to Restore in a Mythical TTL Callback

TTL governs storage lifetime, not guaranteed once-and-on-time domain event execution. Build an explicit `RESERVED -> RELEASING -> RELEASED` reservation workflow with idempotent commands/outbox and reconciliation.

### 16.8. Bulk-Deleting via SQL++ From a Stale Index Snapshot

```sql
-- Risky if executed in bulk without rechecking current lifecycle/holds.
DELETE FROM `shop`.`sales`.`orders`
WHERE purge_after_ms <= $nowMillis;
```

This omits `DELETED` status, `legal_hold=false`, archive checks, and race protection. Use SQL++ to fetch candidate batches, then **recheck via KV/CAS** per document; use transactions where multi-document atomicity is required.

### 16.9. Advancing `OFFSET` While the Worker Deletes Records

As the matching set shrinks, advancing `OFFSET` skips unprocessed records. Re-query the first batch repeatedly or use properly ordered keyset/cursor pagination with checkpoints and stuck-item handling.

### 16.10. Restoring Simply by Setting `deleted=false`

Restores can violate unique constraints, payment state, and audits—or race with purges. Enforce authorization, CAS, business invariants, unique-key reclamation if released, and archive restoration workflows when documents are already gone from KV.

### 16.11. Believing `REQUEST_PLUS` Solves Every Soft-Delete Side Effect

`REQUEST_PLUS` synchronizes Query Service secondary indexes; it **does not** guarantee emails were sent, external caches invalidated, Elasticsearch processed events, or archives completed. Those systems require outboxes, revisions, lag metrics, and reconciliation.

### 16.12. Skipping Deletion History Because "`deletedAt` Already Exists"

`deletedAt` reflects only the latest state in the current document. If a record is restored and deleted again, earlier deletion history is lost when fields are overwritten. When audits require it, record event history/receipts separately with proper retention and permissions rather than relying on one mutable timestamp.

## 17. Design and Operations Checklist

### 17.1. Domain and Data

1. Are **cancellation**, soft delete, business expiry, purge, and retention clearly distinguished?
2. Is a canonical lifecycle state defined alongside `deletedAt`/`purgeAfter` invariants?
3. Does `validUntil` use half-open `[..., validUntil)` (`now < validUntil`), with boundary tests?
4. Is `legalHold` verified prior to purge, with missing/null holds **failing closed**?
5. Are IDs and unique guards/tombstones retained long enough to prevent ABA on retries?
6. Does restore validate business state, permissions, unique constraints, and grace windows?

### 17.2. API and Access Control

1. Do key-based GETs enforce **tenant + resource ownership + lifecycle + validUntil**?
2. Do list, count, and `Page` share identical predicates, with security filters **before** pagination?
3. Are admin `DELETED` endpoints separated from user APIs and audited?
4. Do request DTOs prevent callers from setting `deletedBy`, `purgeAfter`, `@Version`, or legal holds?
5. Do DELETE retries carry command IDs/receipts without triggering duplicate side effects?
6. Are HTTP responses for deleted/not-found/forbidden consistent with anti-enumeration policies?

### 17.3. Couchbase Mapping, Queries, and Consistency

1. Are `@Field` aliases, `@Scope`, `@Collection`, and `@Version` integration-tested?
2. Are raw JSON fixtures for `MISSING`, `NULL`, `false`, and legacy `schema_version` tested?
3. Do SQL++ queries parenthesize `OR` branches, with `EXPLAIN` confirming index and sort usage?
4. Do `Page` and `count` exclude the same `DELETED` and expired records?
5. Does scan consistency match "deleted items disappear immediately" requirements?
6. Are index lag and uncommitted CAS/transaction mutations kept distinct during debugging?

### 17.4. TTL and Retention

1. Have `@Document(expiry...)`, bucket/collection `maxExpiry`, and default TTLs been verified?
2. Do update mutations explicitly choose **preserve vs. reset expiry** instead of relying on defaults?
3. Is `GetResult.expiryTime()` tested across insert, update, migration, and soft-delete?
4. Are Server 7.0+ for KV `preserveExpiry` and 7.1+ for SQL++ `QueryOptions.preserveExpiry` verified?
5. Are Orders and legal-hold records protected from short TTLs expiring before retention ends?
6. Do dedicated business workers handle Reservation/Payment expiration rather than TTL alone?
7. Is there an end-to-end erasure plan for caches, projections, backups, and external systems?

### 17.5. Purge and Observability

1. Does purge run under a dedicated service identity with dry-run, rate limits, and checkpoints?
2. Do candidate queries filter strictly `DELETED + no hold + purgeAfter <= now` without `OFFSET` skips?
3. Does the worker recheck body/hold/deadline and **remove with CAS**?
4. When archives/outbox are mandatory, is commit evidence verified before purging?
5. Are metrics emitted for `soft_delete.success`, `soft_delete.noop`, `restore.conflict`, `purge.candidate`, `purge.skipped_hold`, `purge.cas_conflict`, `archive.pending_age`, and `ttl.unexpected_expiry`?
6. Are alerts set for growing purge backlogs, premature expirations, legacy leaks, and stalled event workers?
7. Are runbooks ready for accidental-purge rollback/reconciliation and privacy-compliant backup restores?

## 18. Practice Exercises

### Exercise 1 — Distinguishing Concepts

Given these cases: (a) an order is cancelled, (b) a user asks to hide an order, (c) a 15-minute session expires, (d) an invoice completes its 7-year retention, and (e) a reservation passes its deadline without releasing stock. Assign each to **domain transition**, soft delete, TTL, purge, or saga.

**Suggested answer:** (a) domain `CANCELLED`, kept in history; (b) soft delete + filtering; (c) TTL fits sessions with no extra business effects; (d) retention-controlled purge after legal checks; (e) idempotent stock-release worker/saga, with TTL only cleaning up afterward.

### Exercise 2 — Writing an Effective Predicate

Write a SQL++ query using `tenant_id`, `lifecycle_state`, `deleted_at_ms`, `valid_until_ms`, and `nowMillis`. Explain why parentheses around `MISSING/NULL/>now` are mandatory; add two cross-tenant fixtures to test against leaks.

### Exercise 3 — Time Boundaries

With `now=10000`, determine effective status for `validUntil=9999, 10000, 10001, null, MISSING`. Why should business tests inject `Clock.fixed` instead of calling `Thread.sleep`?

**Answer:** `9999` and `10000` are expired; `10001` is effective; `null`/MISSING are unbounded per policy. `Clock.fixed` keeps tests deterministic and independent of OS scheduling.

### Exercise 4 — Idempotent DELETE

A client sends `deleteCommandId=K` twice after the first request times out. Design the second response, keeping original `deletedAt` intact and preventing a second `OrderDeleted` event. If a different command tries deleting afterward, what should the API return?

**Hint:** check command ID/receipt; same K replays/no-ops, different K follows policy (`204` by state or conflict); never overwrite `deletedAt` once `DELETED`.

### Exercise 5 — CAS Against Restore–Purge Races

A worker reads a `DELETED` document at CAS V1; an Admin restores it, advancing CAS to V2; the worker calls `remove`. What is the right outcome? If the worker deletes first, how must restore behave?

**Answer:** `remove(cas=V1)` must fail; re-read and do not delete the `ACTIVE` document. If purge commits first, normal restore finds no resource and requires an archive-restore workflow if policy permits.

### Exercise 6 — Choosing `preserveExpiry`

Two documents carry a 15-minute TTL: (a) a preview cache updating its title, (b) a payment dispute requiring 30-day retention. For each, choose `preserveExpiry`, resetting expiry, or clearing TTL? Explain the impact of bucket/collection `maxExpiry`.

### Exercise 7 — Legal Hold

Design tests with `legalHold=true`, `false`, `null`, and `MISSING`. Why must purge **fail closed** on unknown values? If legal holds live in another microservice, is CAS on Order alone enough to guard against races?

**Answer:** only `false` confirms eligibility—skip all others; if holds live in another service, use a consistent authority/coordination mechanism instead of an out-of-transaction check.

### Exercise 8 — Broken Page Counts

A list API filters `state=ACTIVE`, while the count query filters only `tenantId`. Explain the impact on page totals and privacy, then create a shared filter builder for page/count or switch to `Slice`.

### Exercise 9 — Batched Purging

A worker fetches page 0, page 1, page 2 via `OFFSET` and deletes items after each page. Why can records be skipped? Design a repeated-first-page or ordered keyset/cursor loop with retries, checkpoints, and CAS rechecks.

### Exercise 10 — Migrating Legacy Data

V1 has only `legacy_deleted`, while V2 has `lifecycle_state`. Build a mapping table for `true`/`false`/`null`/`MISSING`, outline expand/migrate/contract phases, and test that a concurrent DELETE is never overwritten back to `ACTIVE` by the backfill.

### Exercise 11 — Reactive CAS Retries

Write `Mono<DeleteOutcome>` with `Mono.defer`, reloading the entity per subscription and applying `retryWhen` **only on optimistic locking conflicts**. Keep command timestamps and IDs stable, never publishing to brokers inside retryable callbacks. Use `StepVerifier` to test no-ops and conflicts.

### Exercise 12 — Personal Data Erasure Requests

An API reports "account deleted" after setting `deleted=true`, while backups, search indexes, and CRMs still hold copies. Outline the compliance/data-governance steps needed and why Couchbase KV absence alone does not prove permanent erasure.

### Exercise 13 — Indexes for Both Read Paths

User queries filter `tenant + ACTIVE`, while background jobs filter `DELETED + legalHold=false + purgeAfter<=now`. Propose separate indexes, inspect `EXPLAIN`, and explain the trade-offs of index maintenance, partial indexes, and `OR NULL`.

### Exercise 14 — TTL and Spring Data Updates

A `@Document(expiry=900)` entity is saved several times with `repository.save`. Use SDK `getOptions().withExpiry(true)` to inspect expiry across writes compared to an SDK update with `preserveExpiry(true)`. Which behaviors depend on Server, SDK, Spring Data, and bucket policy?

## 19. Summary

In Spring Data Couchbase, **soft deletion** is an **intentional application state change**, whereas **TTL** is a Couchbase-managed expiration mechanism. They can complement each other but never substitute for one another: soft deletes require consistent read filtering, CAS, and audits; TTL suits only data that can safely vanish without skipping mandatory business steps.

A reliable implementation should:

- Define explicit lifecycle state and retention metadata, separating `businessStatus` from `DELETED` and business expiration.
- Enforce effective predicates **alongside tenant and permissions**, handle `NULL/MISSING`, and keep list, count, and KV reads consistent.
- Use `@Version`/CAS to guard soft deletes, restores, and purges against concurrent writes.
- Deliberately choose **preserve vs. replace expiry** on every mutation, verifying bucket/collection policies and versions.
- Use workers/sagas/outbox for refunds, stock releases, audits, projections, and side effects—never expect TTL to trigger them.
- Purge in batches with **KV/CAS rechecks**, honoring legal holds, archives, and retention without advancing `OFFSET` while deleting.
- Test multi-tenant fixtures, legacy schemas, time boundaries, SQL++ index lag, TTL metadata, retries, and crash points.

## 20. Reference Documentation

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): mapping `@Document`, `@Field`, `@Version`, expiry.
- [Spring Data Couchbase — `Document` Annotation API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/Document.html): `expiry`, `expiryExpression`, `expiryUnit`, `touchOnRead`.
- [Spring Data Couchbase — Repository Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD and query methods.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate`, Query/QueryCriteria.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `insert`, `replace`, `remove`, CAS, TTL, `withExpiry`, and `preserveExpiry`.
- [Couchbase Java SDK — `ReplaceOptions` API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/ReplaceOptions.html): preserving expiry on Couchbase Server 7.0+.
- [Couchbase Java SDK — `QueryOptions` API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryOptions.html): `preserveExpiry` option for SQL++ mutations on Server 7.1+.
- [Couchbase Java SDK — Data Modelling, Durability and Consistency](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): bucket/collection `maxExpiry`, durability, and consistency.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): named parameters, scan consistency.
- [Couchbase Java SDK — Distributed Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transactions when multiple atomic mutations are needed.
- [Couchbase Server — Indexing Overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html): secondary indexes, partial indexes, and `EXPLAIN`.
- [RFC 9110 — DELETE and Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-idempotent-methods): HTTP idempotency semantics.

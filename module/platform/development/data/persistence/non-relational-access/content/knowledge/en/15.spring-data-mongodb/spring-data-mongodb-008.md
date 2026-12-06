# Auditing and the Real Meaning of Creation and Modification Timestamps

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — Java applications accessing NoSQL document, key-value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j; designing read/write operations, evaluating indexes, consistency, transactions, scalability, and error handling.  
> **Chapter:** Spring Data MongoDB. This lesson clarifies **Spring Data auditing** and the true meaning of `createdAt`/`updatedAt` timestamps, creator/modifier actors, callback limitations, concurrency rules, and data-change traceability.

An order document has `createdAt = 2026-11-29T02:00:00Z` and `updatedAt = 2026-11-29T02:10:00Z`. From those two values, you can infer **when Java code recorded creation/modification via the configured auditing mechanism**; however, you **cannot automatically deduce** when the customer placed the order on their device, when payment actually settled, how many edits occurred, who changed which field, or whether changes reached every replica.

Another common misconception: an entity has `@LastModifiedDate`, so a developer assumes every `MongoTemplate.updateFirst` or MongoDB bulk update automatically updates `updatedAt`. In reality, direct updates via `Update` do not pass through full entity conversion lifecycle callbacks like `save`; audit fields must be designed explicitly for those write paths.

**Guiding question:** "Which **event** does this timestamp record, on which **clock**, on which **write path**, and does it stay accurate under retries, migrations, failovers, or asynchronous processing?"

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish **creation time**, **last-modified time**, **business event time**, **ingestion time**, **processing time**, and **deletion/expiration time**, and understand why they must not be conflated.
2. Configure Spring Data MongoDB auditing with `@EnableMongoAuditing`, `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, `AuditorAware`, and `DateTimeProvider`.
3. Explain when entity callbacks run in repositories/`MongoTemplate.save` and when timestamps must be set manually for updates/bulk/raw-driver operations.
4. Design `Instant`/BSON Date usage, UTC, millisecond precision, display timezones, and clock synchronization across Java instances.
5. Use `@Version` and conditional updates to guard concurrency; never mistake `updatedAt` for a version or idempotency key.
6. Specify auditing policies for background jobs, unauthenticated requests, reactive flows, backfills/migrations, and soft deletes.
7. Write tests proving timestamps are accurate, not unexpectedly mutated, and traceable across retries or direct updates.
8. Distinguish **current-state metadata** from a **full audit trail** requiring history/outbox collections or dedicated events.

## 2. Which Time Is Being Recorded?

In a NoSQL system, multiple timestamps can relate to a single order:

| Field | Question It Answers | Who/Which Component Should Set It? | Equivalent to `createdAt`/`updatedAt`? |
| --- | --- | --- | --- |
| `createdAt` | When was this document/aggregate first created in the app store? | Persistence auditing or authoritative source service per contract | **Yes**, if that is the system definition |
| `updatedAt` | When was the last recorded change to the aggregate per policy? | Source-of-truth write path | **Yes**, provided "change" is defined |
| `orderedAt` | When did the customer place the order as a business timestamp? | Order service/source event, validated | No |
| `paidAt` | When was payment confirmed? | Payment domain from verified event | No |
| `sourceOccurredAt` | When did the event occur in an upstream external system? | Upstream system or producer | No |
| `ingestedAt` | When did the current system receive the record? | Ingestion service | No |
| `processedAt` | When did a worker process the record? | Consumer/worker | No |
| `deletedAt` | When did a soft-delete request take effect? | Business delete command | No |
| `expiresAt` | When is the data scheduled to expire? | Retention/TTL policy | No |

A well-designed schema might hold both kinds of timestamps:

```json
{
  "_id": "ord-104",
  "status": "PAID",
  "orderedAt": "2026-11-29T01:59:52Z",
  "paidAt": "2026-11-29T02:04:18Z",
  "createdAt": "2026-11-29T02:00:00Z",
  "updatedAt": "2026-11-29T02:05:01Z"
}
```

This is **illustrative API JSON**; in MongoDB, timestamps should be persisted as **BSON Date**, not assumed to be Dates just because ISO strings appear. `createdAt` marks when the system persisted the aggregate, while `paidAt` marks the payment event: never replace `paidAt` with `updatedAt` simply because they happened close together.

### 2.1. Clarifying What "Created" Means

"Creation" could refer to:

- Instantiating the Java entity via a constructor.
- Receiving the `POST` request.
- First successfully inserting the document in MongoDB.
- When the record was synced from a legacy system.
- When the order originally occurred in an upstream system.

These moments need not match. **Spring Data `@CreatedDate` is primarily tied to the persistence lifecycle recognized by the framework as a new creation**, not constructor invocation or button click time. When backfilling legacy records, separate `originalCreatedAt` from `importedAt`; avoid erasing provenance by setting `createdAt = now` on every old record without documenting the convention.

### 2.2. Clarifying What "Modified" Means

One policy treats every `save` as an update, even if no business field changed. Another updates `updatedAt` only when **business state** actually changes. Pick one policy and enforce it consistently.

In particular, these actions may not represent the same kind of "modification":

- Changing `status` from PENDING to PAID.
- Reading a document and saving the exact same snapshot back.
- A worker syncing a projection or incrementing a view counter.
- Backfilling a technical `schemaVersion` field.
- Rebuilding indexes or modifying unrelated metadata.
- Retrying an identical request that was already processed.

If `updatedAt` means "last time business state changed", no-ops and retries must follow that policy; annotations cannot infer business intent.

## 3. What Does Spring Data MongoDB Auditing Actually Provide?

Spring Data MongoDB offers **auditing metadata** for entities managed through the mapping layer. Common annotations:

| Annotation / Mechanism | Effect | Conditions to Remember |
| --- | --- | --- |
| `@CreatedDate` | Populates timestamp when entity is detected as new with auditing enabled | Does not determine past business event times |
| `@LastModifiedDate` | Populates timestamp when entity is saved through audited path | Under typical config, also populated on initial creation |
| `@CreatedBy` | Populates creator identity | Requires `AuditorAware<T>` or equivalent actor provider |
| `@LastModifiedBy` | Populates last modifier identity | Actor must follow the active request/job context |
| `@EnableMongoAuditing` | Enables auditing in Spring Data MongoDB configuration | Not a flag auditing every raw MongoDB command |
| `AuditorAware<T>` | Supplies current actor for synchronous auditing | Does not automatically carry actors into background threads |
| `DateTimeProvider` | Supplies current time for auditing, testable/controllable clock | Defaults to framework provider if unconfigured |
| `@Version` | Version-based optimistic locking | **Does not** replace an audit trail; blocks stale writes on supported paths |

**Entity auditing metadata is not an immutable change history.** A document retains only the latest `createdBy` and `updatedBy`; it does not show earlier edits or prior values. To investigate "who changed amount from 100 to 900?", you need structured, durable audit events or history records.

### 3.1. Typical Lifecycle

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Java service
    participant R as Spring Data Repository
    participant A as Auditing callback
    participant M as MongoDB
    C->>S: Create order with business ID
    S->>R: save(new entity)
    R->>A: Before-convert lifecycle
    A->>A: CreatedDate, LastModifiedDate, actor
    R->>M: Insert with mapping and version
    M-->>R: Acknowledgement
    R-->>S: Saved entity
    S-->>C: Response per contract
```

This is a **conceptual flow for entity save/insert passing through enabled mapping and auditing**; exact internal ordering/callbacks can vary by Spring Data version. Timestamps are typically assigned **inside the JVM before the write completes**, so `createdAt`/`updatedAt` are not MongoDB commit timestamps and do not prove the write was ACKed or survived a failover. Never assume `MongoTemplate.updateFirst` or the raw driver invokes the same callback chain.

## 4. Application Configuration: Enabling Auditing Intentionally

In Spring Boot, the baseline dependency is `spring-boot-starter-data-mongodb`. Configure URIs, TLS, database, credentials, and pools per environment; never hardcode secrets in the repository. Spring Boot and Spring Data MongoDB versions must be compatible.

Synchronous auditing setup with Spring Security users:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.mongodb.config.EnableMongoAuditing;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

@Configuration(proxyBeanMethods = false)
@EnableMongoAuditing(
    auditorAwareRef = "currentAuditor",
    dateTimeProviderRef = "auditDateTimeProvider"
)
public class MongoAuditConfig {

    @Bean
    Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean
    DateTimeProvider auditDateTimeProvider(Clock auditClock) {
        return () -> Optional.of(Instant.now(auditClock));
    }

    @Bean
    AuditorAware<String> currentAuditor() {
        return () -> Optional.ofNullable(
                SecurityContextHolder.getContext().getAuthentication()
            )
            .filter(Authentication::isAuthenticated)
            .filter(auth -> !(auth instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName);
    }
}
```

Explanation:

1. `@EnableMongoAuditing` activates auditing support in Spring Data MongoDB configuration.
2. `AuditorAware<String>` returns the actor when the request holds valid authentication; anonymous sessions are not recorded as real users.
3. `DateTimeProvider` reads time from `Clock` so tests can substitute a fixed/controllable clock.
4. `auditorAwareRef` and `dateTimeProviderRef` explicitly name beans, avoiding ambiguity if multiple providers exist.
5. This configuration uses **synchronous `AuditorAware`**, matching synchronous repositories/`MongoTemplate`; reactive stacks have separate actor/context mechanisms.

This snippet omits HTTP authorization rules. **An actor name is not verified forensic proof merely because it comes from a string**: rely on trusted authentication sources and enforce permissions before writing data.

### 4.1. What If Actor Info Is Not Needed?

You can declare only `@CreatedDate`/`@LastModifiedDate` and enable auditing with an appropriate config. Actor fields stay unset if no provider exists. Never fill in a fake default like `"admin"` to mask missing context: that turns audit metadata into false evidence.

### 4.2. What About Background Jobs or Consumers?

Threads processing messages do not automatically inherit `SecurityContext` from an HTTP request. Define **clear meaningful actors** like `system:expiry-job`, `service:billing-consumer`, or a delegated principal, and pass/resolve them explicitly in the execution context. Record `operationId`/`jobId` and data sources when traceability is needed.

Never blindly propagate an old security context into an async worker and misattribute a batch job to an end user. For multi-tenant data, derive audit actors alongside trusted tenant context and avoid leaking cross-tenant details.

## 5. Annotating Entities with `@CreatedDate`, `@LastModifiedDate`, and `@Version`

An order entity with timestamps, actors, and version:

```java
import java.time.Instant;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "orders")
public class OrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String status;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String updatedBy;

    @Version
    private Long version;

    protected OrderDocument() {
        // For mapping framework.
    }

    public OrderDocument(String id, String tenantId, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public Long getVersion() { return version; }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

`@Id` marks the ID mapped to `_id` in MongoDB. `@Version` is a dedicated version field, **not** a timestamp. Using nullable `Long` helps Spring Data evaluate entity newness properly when version is uninitialized; understand this behavior when importing documents with fixed `_id`s.

### 5.1. Repository and Create/Update Operations

```java
import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderRepository
        extends MongoRepository<OrderDocument, String> {

    Optional<OrderDocument> findByIdAndTenantId(
        String id,
        String tenantId
    );
}
```

Illustrative service code:

```java
OrderDocument created = repository.save(
    new OrderDocument("ord-104", "tenant-a", "PENDING")
);

// Auditing is enabled and runs through the entity lifecycle.
// created.getCreatedAt() holds the creation timestamp from provider.
// created.getUpdatedAt() may also be populated on first creation
// per default auditing modifyOnCreate policy.

OrderDocument current = repository
    .findByIdAndTenantId("ord-104", "tenant-a")
    .orElseThrow();

current.setStatus("PAID");
OrderDocument saved = repository.save(current);

// saved.getCreatedAt() still reflects the creation time.
// saved.getUpdatedAt() reflects the save time per policy.
// saved.getVersion() reflects optimistic locking.
```

The `repository` and Spring connections are injected by the application. This code must run with an appropriate actor context so `createdBy`/`updatedBy` populate.

**Never rely on `updatedAt > createdAt`:** two back-to-back operations can land in the same millisecond once stored as BSON Date, or clocks may adjust. To determine commit order or conflicts, use `version` or transactions/sequences—not timestamps alone.

### 5.2. `@LastModifiedDate` on Initial Creation

Default auditing setups commonly **populate last-modified metadata on initial creation as well**, controlled by the `modifyOnCreate` setting depending on version/configuration. An API must not assume `updatedAt = null` on an unedited document unless explicitly specified, configured, and tested.

Either contract can be reasonable:

- **Contract A:** both `createdAt` and `updatedAt` are set on create, showing the latest write.
- **Contract B:** `updatedAt` is set only on edits subsequent to creation, requiring explicit configuration/customization.

Choose one contract, test it, and ensure all writers adhere to it.

## 6. When Does Auditing Run Automatically, and When Does It Not?

This is the top source of inconsistent audit data.

| Write Path | Automatic Entity Auditing? | What Must Be Designed |
| --- | --- | --- |
| `MongoRepository.save(entity)` | **Yes**, when auditing is enabled and entity is supported | Is-new detection, actor provider, timestamp, version |
| `MongoRepository.insert(entity)` | **Yes**, via appropriate mapping lifecycle | Insert only, no upsert; ID/unique constraints |
| `MongoTemplate.save(entity)` | **Yes**, via template entity callbacks | Save may replace data; optimistic locking |
| `MongoTemplate.insert(entity)` | **Yes**, via appropriate entity lifecycle | Audit creation |
| `MongoTemplate.updateFirst(query, update, type)` | **Do not rely on entity auditing callbacks to update audit fields automatically** | Explicitly set `updatedAt`/`updatedBy`, protect version |
| `MongoTemplate.updateMulti(...)` | Does not automatically populate modified date per record like entity save | Explicit audit and bounded scope |
| `MongoTemplate.findAndModify(query, update, ...)` | Not treated as an auto-audited entity save | Verify update definition and outcome |
| Bulk operations | Do not by default invoke entity callbacks per mutation | Explicit audit, matched counts, and recovery |
| Direct MongoDB Java Sync Driver | **No**, bypasses Spring Data auditing | Application/DB command sets metadata manually |
| `mongosh` scripts/migrations | **No**, outside JVM Spring callbacks | Choose migration timestamps, preserve history |
| Writes by another service | Only if that service obeys the same contract | Cross-service schema/audit contract |

The accurate mental model: **annotations represent entity metadata for framework-managed operations**, not server-side triggers in MongoDB. If an admin script runs `db.orders.updateMany(...)`, Spring Data is never notified to fill in `updatedAt`.

### 6.1. The "One API, Two Write Paths" Problem

For example:

```text
A: repository.save(order)        -> audited updatedAt
B: template.updateFirst(...)     -> updatedAt may retain stale value
C: mongosh updateMany(...)       -> updatedAt unchanged unless script sets it
```

When a dashboard filters "documents modified in the last 24 hours", records edited by B or C can **be missed**. For `updatedAt` to reflect every write, rules must cover **every writer**, not just entity annotations.

## 7. Partial Updates: Setting Audit Fields Explicitly and Conditionally

Suppose an API transitions an order from PENDING to PAID. To avoid replacing the whole document, use `MongoTemplate.updateFirst` naming modified fields explicitly.

```java
import java.time.Clock;
import java.time.Instant;

import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

// template, clock, tenantId, orderId, actor, expectedVersion
// are passed/injected from the service.
Instant now = Instant.now(clock);

Query query = Query.query(
    Criteria.where("_id").is(orderId)
        .and("tenantId").is(tenantId)
        .and("status").is("PENDING")
        .and("version").is(expectedVersion)
);

Update update = new Update()
    .set("status", "PAID")
    .set("paidAt", now)
    .set("updatedAt", now)
    .set("updatedBy", actor)
    .inc("version", 1);

UpdateResult outcome = mongoTemplate.updateFirst(
    query, update, OrderDocument.class
);

if (outcome.getMatchedCount() != 1) {
    // Missing order, status not PENDING, or version changed.
    throw new IllegalStateException("Not found or conflict");
}
```

Mandatory points:

1. `tenantId` comes from a trusted access context, never blindly from the request body.
2. `status = PENDING` and `version = expectedVersion` are checked **inside a single atomic update on the document**.
3. Only `status`, `paidAt`, `updatedAt`, `updatedBy`, and `version` are updated; unrelated fields remain untouched.
4. `createdAt`/`createdBy` **are never altered**. Every writer must obey the same rule.
5. With version incremented explicitly in `Update`, avoid relying on automatic version increments when `@Version` exists. **Never increment version twice.**
6. If the updated document is needed immediately, consider `findAndModify` with `ReturnDocument.AFTER` or a conditional readback; still set audit fields explicitly.
7. If the operation must execute at most once per `operationId`, add an idempotency ledger/unique key; `updatedAt` does not stop retries from reapplying state changes.

### 7.1. Using Application Time vs. Server Time

With `Instant.now(clock)`, timestamps come from the **Java instance clock**. Alternatively, MongoDB's `$currentDate` operator records timestamps from the **MongoDB server clock** during updates:

```java
Update update = new Update()
    .set("status", "PAID")
    .currentDate("updatedAt")
    .inc("version", 1);
```

In the second approach, still handle `updatedBy` and `paidAt` per business rules. **Do not treat server time as an absolute global ordering clock** across nodes, shards, or regions. Pick one clock policy consistently; if some writers use the Java clock and others use the DB server clock, `updatedAt` meanings can skew within the same collection.

### 7.2. When You Need "Update Only If Actually Changed"

Calling `save` can update `updatedAt` even when business content is unchanged. With direct updates, you can add a state predicate to skip no-ops:

```java
Query query = Query.query(
    Criteria.where("_id").is(orderId)
        .and("tenantId").is(tenantId)
        .and("status").ne("PAID")
);

Update update = new Update()
    .set("status", "PAID")
    .set("updatedAt", Instant.now(clock));
```

This **illustrates a no-op guard**, not a sufficient state transition if only certain prior statuses may transition to PAID. For payment flows, `status=PENDING`, version, operationId, and confirmed payment status are normally far more important.

## 8. `@Version` Prevents Lost Updates; Do Not Use `updatedAt` as the Sole CAS

Two clients can read version 7 concurrently:

```text
T0: name=Lan, status=PENDING, version=7, updatedAt=T0
A reads version 7
B reads version 7
B sets status=PAID, saves -> version=8
A still holds stale snapshot, edits name=Mai, saves
```

If the repository uses `@Version` via a supported save path, A's stale operation will not silently overwrite the new version; the application receives an optimistic locking error per framework semantics and must handle the conflict. Avoid building replacement documents from partial DTOs and calling `save`, which wipes unrelated values.

**Why not use `updatedAt` as a version?**

- BSON Date stores **millisecond** resolution while Java `Instant` has nanosecond resolution; two updates can store identical timestamps.
- Clocks across Java instances can skew or jump.
- Backfills/migrations may preserve `updatedAt` despite structural data changes.
- Direct update writers might omit updating timestamps if contracts aren't followed.
- Timestamps are **temporal metadata**, not database-controlled atomic concurrency counters.

Use `@Version` or explicit business/CAS conditions. If requirements ask "who edited last?", `updatedBy`/audit events answer that; version detects concurrent modifications.

### 8.1. Do Not Use Timestamps as Idempotency Keys

Retrying a request after a timeout can generate a new `updatedAt` even if the business effect ran on the first attempt. For operations incrementing points, adjusting balances, or appending to arrays, retrying based solely on `updatedAt` is unsafe.

Use a stable `operationId` and unique constraint/ledger aligned with the transaction boundary. If a transaction callback can retry, **never invoke external payments/emails inside the callback**. Auditing and idempotency solve two distinct problems.

## 9. UTC Timestamps, Timezones, and BSON Date Precision

### 9.1. Prefer `Instant` for Absolute Points in Time

Java's `Instant` represents a point on the UTC timeline. MongoDB's BSON Date represents milliseconds since the Unix epoch. Thus:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;

Instant persistedInstant = Instant.parse("2026-11-29T02:00:00Z");

String localText = DateTimeFormatter
    .ofPattern("dd/MM/yyyy HH:mm:ss")
    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .format(persistedInstant);

// Convert to a timezone only for display.
// Persist the instant value, not a locale-formatted string.
```

`LocalDateTime` carries no timezone or offset. Storing `2026-11-29 09:00` without timezone makes systems in other regions unable to tell whether it equals `2026-11-29T02:00:00Z`. When APIs accept timestamp strings, require explicit offsets/UTC and validate formats.

### 9.2. MongoDB BSON Date Has Millisecond Precision

Example:

```java
Instant original = Instant.parse("2026-11-29T02:00:00.123456789Z");
Instant atMillis = original.truncatedTo(
    java.time.temporal.ChronoUnit.MILLIS
);

// Original has 123456789 nanoseconds; BSON Date only stores milliseconds.
System.out.println(atMillis); // 2026-11-29T02:00:00.123Z
```

In real systems, how Java temporal types map to BSON depends on mapping/converters/driver configuration; still, **the BSON Date type only holds milliseconds**. Never write unit tests asserting nanosecond round-trips. If high-resolution event timing matters for analytics, add a sequence number or separate representation; never turn `updatedAt` into an absolute ordering clock.

### 9.3. Clock Synchronization Across Multiple Instances

Suppose instance A runs 500 ms fast and instance B runs 700 ms slow:

```text
A creates document at 10:00:00.500 per clock A
B updates 100 ms later in real time, writing 09:59:59.300 per clock B
=> updatedAt < createdAt even though the update happened later.
```

NTP/chrony and clock-skew monitoring reduce drift, yet clock synchronization never establishes global commit ordering. When ordering mutations causally, use `version`, sequences/event logs, or properly designed tokens. For list queries sorting by `updatedAt`, add `_id` as a tie-breaker and define semantics under concurrent updates.

## 10. Keeping `createdAt` and `createdBy` Immutable

In business terms, `createdAt` and `createdBy` should typically be **assigned once** when creating an aggregate and never editable by users via PATCH. Yet Spring Data annotations **do not automatically stop** other writers from mutating them.

Wrong example:

```java
// Never accept "createdAt" from a client's JSON patch.
Update patch = new Update()
    .set("createdAt", clientSuppliedValue);
```

Safe practices:

- Request DTOs exclude `createdAt`, `createdBy`, `updatedAt`, and `updatedBy` as client-controlled fields.
- Allow GET responses to expose metadata per authorization rules, while ignoring or rejecting audit metadata sent in updates.
- Set created fields only on insert. For upserts, use `$setOnInsert` for created fields and `$set` for last-modified fields; define clear schemas/unique keys.
- For historical imports, use a dedicated migration flow with restricted privileges, provenance fields, and reconciliation.
- Define policies when a creator account is deleted: actor IDs may be anonymized per compliance without fabricating false identities.

### 10.1. Upserts Must Separate Creation and Modification Times

Example using `MongoTemplate.upsert` when the business genuinely allows "update if present, insert if absent":

```java
Instant now = Instant.now(clock);

Query key = Query.query(
    Criteria.where("tenantId").is(tenantId)
        .and("externalId").is(externalId)
);

Update change = new Update()
    .set("status", newStatus)
    .set("updatedAt", now)
    .set("updatedBy", actor)
    .setOnInsert("createdAt", now)
    .setOnInsert("createdBy", actor);

var result = mongoTemplate.upsert(
    key, change, OrderDocument.class
);
```

An appropriate unique compound index on `tenantId + externalId` is needed so concurrent requests do not create two logical orders. `setOnInsert` applies only on insert; never assume calling `upsert` runs entity callbacks like `repository.save`. If `@Version` or schema defaults exist, explicitly handle version initialization/incrementing for upsert paths consistent with the framework.

**Warning:** `upsert(true)` is a business decision; an API meant to "edit an existing order" must never enable upsert just to avoid `matchedCount=0` on version mismatches or wrong tenants.

## 11. Auditing in Partial Updates, Bulk Updates, and Migrations

### 11.1. Bulk Updates Are Not Thousands of `repository.save` Calls

To expire 100,000 overdue orders, `updateMulti` or bulk operations reduce round trips; however, do not expect the framework to run entity auditing per record automatically.

```java
Instant now = Instant.now(clock);

Query expired = Query.query(
    Criteria.where("status").is("PENDING")
        .and("expiresAt").lt(now)
);

Update patch = new Update()
    .set("status", "EXPIRED")
    .set("updatedAt", now)
    .set("updatedBy", "system:expiry-job");

var result = mongoTemplate.updateMulti(
    expired, patch, OrderDocument.class
);

long matched = result.getMatchedCount();
long modified = result.getModifiedCount();
```

`updateMulti` does not create a collection-wide transaction; atomicity is per document. If the job crashes mid-run, only part may be updated. On rerun, the `status=PENDING` predicate prevents re-modifying finished records; still consider races against a concurrent payment job transitioning status. Assigning a single `now` to the batch intentionally records **batch processing time**, not millisecond-exact update time per record.

### 11.2. Migrations Should Not Erase Original Temporal History

Suppose renaming `buyerName` to `displayName`. For purely technical schema updates, two policy options exist:

- **Preserve `updatedAt`:** reserve it strictly for business changes; record `migratedAt`/`schemaVersion` separately.
- **Update `updatedAt`:** treat every storage mutation as a modification; note that "recently updated" feeds could suddenly show millions of records untouched by users.

Neither is universally right for every product. **Document the choice in the contract**, record migration ID, version, run timestamp, affected fields, backfill plan, and verify `createdAt`/`createdBy` remain untouched.

For data imported from legacy systems:

```json
{
  "_id": "legacy-4242",
  "originalCreatedAt": "2024-04-01T10:00:00Z",
  "importedAt": "2026-11-29T02:00:00Z",
  "sourceSystem": "legacy-crm"
}
```

If MongoDB's `createdAt` is defined as **import time**, it does not reflect when the customer was created in 2024. If the business expects `createdAt` to represent original creation time, import verified timestamps from the source or mark them unknown instead of fabricating dates.

### 11.3. Write Paths Outside Spring

Some components use the MongoDB Java Sync Driver directly, `mongosh` scripts, ETL pipelines, or consumers outside Spring Data. They will not trigger `@CreatedDate`/`@LastModifiedDate` declared in another application's Java classes. Establish a shared **schema and writer audit contract** across data boundaries rather than relying solely on annotations in the primary service.

## 12. Reactive MongoDB Auditing and Actor Propagation

When using Spring Data MongoDB Reactive, choose the matching **reactive** auditing setup—such as `@EnableReactiveMongoAuditing` with `ReactiveAuditorAware<T>` and reactive context. Never assume ThreadLocal-based `SecurityContextHolder` works reliably across reactive operators.

Conceptual flow:

```text
Reactive HTTP request
    -> Reactor Context / authenticated principal
    -> ReactiveAuditorAware
    -> ReactiveMongoRepository.save(entity)
    -> auditing callback
    -> MongoDB reactive driver
```

If context is dropped across thread hops or when jobs execute outside requests, `createdBy`/`updatedBy` may be missing or wrong. Test authenticated user flows, anonymous flows, background jobs, and queue consumers. Never resolve actors by calling blocking security APIs inside a reactive chain hoping every scheduler shares the same ThreadLocal.

**Never treat synchronous and reactive auditing as interchangeable magic annotations:** both express metadata, while context propagation and callbacks must match the actual repository/template stack.

## 13. Timestamps Are Not an Immutable Change History

Consider a document after three edits:

```json
{
  "_id": "ord-104",
  "status": "CANCELLED",
  "createdAt": "2026-11-29T02:00:00Z",
  "updatedAt": "2026-11-29T02:16:00Z",
  "createdBy": "user-42",
  "updatedBy": "service:order-cancel"
}
```

You cannot deduce:

- Whether the previous status was `PAID` or `PENDING`.
- Who edited `shipping.city` and when.
- How many times a callback re-ran and wrote a newer `updatedAt`.
- Which payment or notification events were successfully emitted.
- Whether someone edited the document directly outside Spring Data.

### 13.1. When a Real Audit Trail Is Needed

The system may need a dedicated `order_audit_events` collection:

```json
{
  "_id": "audit-event-998",
  "operationId": "req-104",
  "aggregateId": "ord-104",
  "tenantId": "tenant-a",
  "eventType": "ORDER_STATUS_CHANGED",
  "fromStatus": "PAID",
  "toStatus": "CANCELLED",
  "actorId": "service:order-cancel",
  "occurredAt": "2026-11-29T02:15:58Z",
  "recordedAt": "2026-11-29T02:16:00Z",
  "aggregateVersion": 9
}
```

History design must answer: who can read it, how long it is retained, whether it holds personal data, whether edits/deletes are forbidden, whether `operationId` prevents duplicates, and whether events are persisted **in the same transaction as the aggregate** or emitted asynchronously. If persisting entity + audit event inside **one MongoDB transaction** for multi-document atomicity, evaluate topology and overhead; if publishing externally, use an outbox and idempotent consumers.

MongoDB Change Streams can also observe changes in supported topologies/conditions, yet **do not automatically replace** an immutable retention-compliant audit trail: consider resume tokens, pre/post images, oplog retention windows, consumer lag, and backfills when event history expires. `@LastModifiedDate` alone is still insufficient.

### 13.2. Auditing Does Not Equal Durability, Authenticity, or Immutability

- The database can store `updatedAt` even when write concern has not met durability/replication targets.
- Actor strings can be self-assigned or spoofed by applications if authorization is weak.
- Admins with MongoDB write privileges can alter `createdAt`/`updatedAt` unless access controls restrict them.
- Backups/replicas can replicate erroneous timestamps.
- If legal/compliance mandates tamper-evident logs, design access controls, separation of duties, append-only/immutable storage, and independent reconciliation.

## 14. Soft Delete, TTL, and Data Lifecycle

An order can simultaneously carry `createdAt`, `updatedAt`, `deletedAt`, and `expiresAt`:

| Field | Role | Should Update When |
| --- | --- | --- |
| `createdAt` | Initial aggregate creation | Valid initial insert only |
| `updatedAt` | Last change per policy | Business update or defined write operation |
| `deletedAt` | Soft delete requested/confirmed | Transitioning into soft-deleted state |
| `expiresAt` | Scheduled cleanup time | Independent retention rules |
| `purgedAt` in audit log/operation ledger | Hard delete completed across managed stores | Purge workflow confirms full scope |

Soft delete via direct update:

```java
Instant now = Instant.now(clock);
Query q = Query.query(
    Criteria.where("_id").is(orderId)
        .and("tenantId").is(tenantId)
        .and("deletedAt").is(null)
        .and("version").is(expectedVersion)
);

Update u = new Update()
    .set("deletedAt", now)
    .set("updatedAt", now)
    .set("updatedBy", actor)
    .inc("version", 1);

var result = mongoTemplate.updateFirst(q, u, OrderDocument.class);
```

In MongoDB, predicate `{deletedAt: null}` matches both **missing fields** and **explicit null fields**; this example is valid only if both mean "not soft-deleted" in your schema. To distinguish them, use `$exists`/`$type`.

A **TTL index** can automatically purge documents by date, yet the TTL monitor runs asynchronously; never treat physical purge timing as business `deletedAt` and never assume documents vanish at the exact millisecond of `expiresAt`. Upon purge, document auditing metadata vanishes too; audit logs and backups with separate retention periods must satisfy legal and security policies.

## 15. Idempotency, Retries, and Timestamps After Timeouts

If an API updates order status and then loses the response:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant M as MongoDB
    C->>A: POST confirm, operationId=R42
    A->>M: Conditional update + audit fields
    M->>M: Commit per write concern
    M--xA: ACK lost
    A-->>C: Timeout or unknown status
    C->>A: Retry with same operationId=R42
    A->>M: Lookup state/ledger by R42
    M-->>A: Committed result if reconciled
    A-->>C: Return original result without gratuitously altering timestamps
```

**You cannot infer from `updatedAt` changing to `now` which request caused the mutation.** Two different operations can occur in the same millisecond; a retry might needlessly bump `updatedAt` or append another audit event.

Solid design:

1. Application receives `operationId` from the client or generates a stable ID prior to the first attempt.
2. Authoritative store maintains an operation ledger/unique constraint alongside a payload fingerprint.
3. Business state change and operation outcome commit atomically within MongoDB when required.
4. Retries with the same `operationId` inspect the committed result and never reapply the business side effect.
5. On timeout when outcome cannot be verified, return `UNKNOWN/PENDING` plus a reconciliation endpoint instead of falsely reporting "not written".
6. `createdAt` and `updatedAt` describe timestamps per policy; they **never** replace operation identity.

Across MongoDB + Redis + Cassandra + Neo4j, timestamps on each projection can differ due to replication/consumer lag. No shared `updatedAt` creates an atomic transaction across four systems; use a source of truth, outbox/sagas, and idempotent synchronization.

## 16. Testing Auditing: Do Not Just Check That Annotations Exist

Tests should run with Spring Data auditing actually enabled against an approved MongoDB test instance/embedded setup. Unit testing `@CreatedDate` getters alone does not prove callbacks execute.

### 16.1. Create-Then-Update Integration Test Scenario

```java
// Integration test pseudocode; repository and audit test config injected.
Instant t1 = Instant.parse("2026-11-29T02:00:00Z");
testClock.setInstant(t1);

OrderDocument created = repository.save(
    new OrderDocument("ord-test-1", "tenant-a", "PENDING")
);

assertNotNull(created.getCreatedAt());
assertEquals(t1, created.getCreatedAt());
Long versionAfterInsert = created.getVersion();

Instant t2 = Instant.parse("2026-11-29T02:01:00Z");
testClock.setInstant(t2);

created.setStatus("PAID");
OrderDocument updated = repository.save(created);

assertEquals(t1, updated.getCreatedAt());
assertEquals(t2, updated.getUpdatedAt());
assertTrue(updated.getVersion() > versionAfterInsert);
```

`testClock` is a **controllable test clock fixture** wired into the `DateTimeProvider` bean; this pseudocode highlights assertions and cannot run standalone without repository/test setup. Use millisecond-aligned timestamps when comparing against BSON Dates. To test `@CreatedBy`/`@LastModifiedBy`, configure test auditors as `user:A` then `user:B`, verifying `createdBy` stays unchanged while `updatedBy` becomes `user:B`.

### 16.2. Minimum Test Matrix

| Test | Setup | Expectation |
| --- | --- | --- |
| New create via repository | Auditing on, clock T1, actor A | `createdAt=T1`, `createdBy=A`, valid version |
| Initial creation | Check `updatedAt` per `modifyOnCreate` setting | Matches contract, never assume null |
| Second save | Clock T2, actor B, update status | `createdAt` stays T1; `updatedAt=T2`; `updatedBy=B` |
| Partial update via template | `updateFirst` editing status only, omitting audit fields | Test proves framework **does not auto-populate** update audit |
| Proper partial update | Explicitly set `updatedAt` and `updatedBy` | New timestamp and actor accurate; created fields preserved |
| Raw driver/bulk | Update script lacking audit policy | Exposes records missed when filtering by updatedAt |
| Time precision | `Instant` with nanoseconds | Round-trips as millisecond BSON Date |
| Multi-instance clock skew | Clock A fast, B slow | Never rely on timestamps as optimistic version |
| No-op or retry | Same command sent twice | `updatedAt` updates or remains unchanged per **declared policy** |
| Stale version | Two callers read version 7 | Stale save rejected per optimistic locking |
| Upsert new vs. existing | Same key with unique index | `createdAt` set only on insert, `updatedAt` per policy |
| Anonymous/background job | No HTTP security context | Actor clearly attributed or intentionally unhandled |
| Reactive context | Save in Reactor chain | Auditor comes from reactive context, not ThreadLocal |
| Historical backfill | Import legacy record with original creation time | Does not overwrite source creation time or mislabel meaning |
| Soft delete and TTL | Update `deletedAt`/`expiresAt` | Separates business deletion time from physical cleanup |
| Post-commit timeout | Drop ACK, retry same operationId | No duplicate event or spurious version bump once applied |
| Multi-tenant | User A attempts to read/edit tenant B's record | Cannot access or alter another tenant's metadata |

Always read documents back from MongoDB after writes to verify **persisted values**, not just Java fields set in memory by callbacks. Across replicas, read concern/preference affects visibility; read-after-write tests must choose compatible policies.

## 17. Observability, Security, and Retention of Audit Metadata

Actor and timestamp fields aid write-path observability, yet introduce data governance needs:

- `createdBy`/`updatedBy` can contain personal identifiers; enforce access control, masking, and retention policies.
- Never allow clients to supply created/updated metadata; derive strictly from authenticated sources and actor contexts.
- For background jobs, attach explicit system actors, `operationId`, version, and outcome logs.
- Catch write paths omitting `updatedAt` via tests or code review; optionally add repository/service instrumentation.
- When using `updatedAt` for incremental sync filters, handle tied timestamps, clock skew, backward timestamps, paging/CDC, and checkpoints; never rely solely on "`updatedAt > lastSeen`" claiming zero missed records.
- Use `createdAt`/`updatedAt` for retention only when aligned with policy; TTL deletions purge embedded audit fields alongside documents.
- Indexing `updatedAt` speeds up "recently modified" queries while increasing write overhead since it mutates frequently. Evaluate `explain`, selectivity, and p95/p99.
- Auditing does not replace backups; backups can capture erroneous replicated timestamps. Test restores for critical historical data.

### 17.1. Example Query for Incremental Sync by Recent Updates

If batch-scanning by timestamp:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  updatedAt: { $gte: ISODate("2026-11-29T00:00:00Z") }
})
.sort({ updatedAt: 1, _id: 1 })
.limit(200);
```

Candidate index:

```javascript
db.orders.createIndex(
  { tenantId: 1, updatedAt: 1, _id: 1 },
  { name: "ix_orders_tenant_updated" }
);
```

This query reads audit metadata and **does not guarantee lossless CDC**: if `updatedAt` jumps backward, late commits carry older timestamps, or concurrent writes occur across pages, records can be missed or re-read. For exact feeds, consider Change Streams with resume tokens or an outbox. For approximate polling, use overlap windows, ID/version deduplication, and tests for late-arriving data.

## 18. Common Issues and Diagnostics

| Symptom | Causes to Check | Fix / Verification |
| --- | --- | --- |
| `createdAt`/`updatedAt` always null | Auditing not enabled; entity bypassed mapping callbacks; misconfigured beans | Verify `@EnableMongoAuditing` and repository integration tests |
| `createdBy` null while dates populate | `AuditorAware` lacks authentication/job context | Wire right provider, verify auth; never invent fake users |
| `updatedAt` unchanged after `updateFirst` | Update definition doesn't run entity auditing | Set `updatedAt` and `updatedBy` explicitly |
| Updates via mongosh lack timestamps | Script bypasses Spring Data | Standardize audit contracts for migrations/admin scripts |
| `updatedAt < createdAt` | Clock skew, migration, or differing source time logic | Sync clocks, track provenance; use version for ordering |
| Java timestamp loses nanoseconds on readback | BSON Date has millisecond precision | Truncate test expectations to milliseconds |
| `updatedAt` changes though status didn't | `save`/callbacks ran on no-op or retry | Define no-op policy; avoid unnecessary saves |
| Imported `createdAt` all equal today | Import stamped ingestion time as origin | Separate `originalCreatedAt` and `importedAt` |
| Two saves erase fields | Detached entity/DTO missing fields, no optimistic lock | Use field updates, `@Version`, and CAS |
| Wrong user recorded as actor | Stale ThreadLocal, background job missing context | Propagate explicit actor/job identity and test async paths |
| `updatedAt` query misses documents | Writer omitted update, clock skew, paging bug | Check all write paths, overlap/dedupe, or CDC |
| History lacks prior values | Only last-modified metadata exists | Add audit event/history/outbox collection |
| TTL wiped audit metadata | Hard delete/expiration removed the document | Separate retention and audit log storage |
| Mixed String and Date in MongoDB for same field | Inconsistent schema migration | Normalize BSON types, validate, and backfill |
| Retried POST creates multiple audit entries | Missing operationId or non-idempotent side effects | Idempotency ledger, outbox, and result replay |

## 19. Practical Exercises

**Context:** A Java system uses Spring Data MongoDB to persist orders. Some requests go through `MongoRepository.save`, some update status via `MongoTemplate.updateFirst`, an expiry job runs bulk updates, and a legacy service writes via the MongoDB Java Driver directly. Additionally, Redis caches, Cassandra event logs, and Neo4j graphs update asynchronously.

### Exercise A — Defining Timestamps

Assign precise semantics for these fields:

```text
createdAt
updatedAt
orderedAt
paidAt
importedAt
deletedAt
expiresAt
createdBy
updatedBy
aggregateVersion
operationId
```

For each field, state who may write it, when it is first assigned, whether it is mutable, its Java/BSON types, and which fields are technical metadata vs. **business events**. Give at least two scenarios where `paidAt` differs from `updatedAt`.

### Exercise B — Configuration and Mapping

1. Configure `@EnableMongoAuditing`, `AuditorAware<String>`, and `DateTimeProvider` backed by `Clock`.
2. Create `OrderDocument` with `@Id`, `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, and `@Version`.
3. Write repository code creating and updating status, tested with clocks T1/T2.
4. Test anonymous requests and background jobs to verify actors aren't misattributed.
5. Have two clients concurrently update a version-7 entity, verifying stale saves do not overwrite.

### Exercise C — Finding Auditing Gaps

Implement two write paths:

```text
A: repository.save(entity)
B: mongoTemplate.updateFirst(query, update, OrderDocument.class)
```

Compare `createdAt`, `updatedAt`, and `updatedBy` after each path. Next, fix B to set audit metadata and increment version atomically alongside `tenantId`/ID/status/version filters. Verify `createdAt` and `createdBy` remain unchanged.

### Exercise D — Migrations, Time Precision, and History

1. Import 10,000 historical orders keeping `originalCreatedAt` distinct from `importedAt`.
2. Explain why creation time must not be inferred from `ObjectId` or import timestamps when an authoritative source exists.
3. Test round-tripping `Instant` with nanoseconds vs. millisecond BSON Date.
4. Design an audit-event collection capturing status transitions, actor, operationId, before/after versions, and time source.
5. Simulate a post-commit timeout and retry with the same operationId; avoid writing duplicate audit events for the same business effect.

### Exercise E — Querying by `updatedAt`

Design a query fetching the 200 most recently updated orders for a tenant, sorted by `updatedAt ASC, _id ASC`, with a matching index and cursor pagination. Discuss cases where polling solely on `updatedAt` can miss records; if lossless delivery is needed, propose outbox or Change Streams and state their deployment prerequisites.

**Grading criteria:** learners must distinguish persistence timestamps from business events, prove auditing works **accurately across real write paths**, preserve original creation metadata, and handle concurrency/retries without relying blindly on clocks.

## 20. Pre-Production Auditing Checklist

- [ ] Every timestamp has a clear **event meaning**, clock source, and write policy.
- [ ] `createdAt`, `updatedAt`, `orderedAt`, `paidAt`, `ingestedAt`, `deletedAt`, and `expiresAt` are clearly separated.
- [ ] Spring Data Mongo auditing is enabled and integration tests verify persistence callbacks.
- [ ] `AuditorAware`/`ReactiveAuditorAware` fits the application model; actor context is never lost in background or reactive flows.
- [ ] `createdAt`/`createdBy` are immutable creation metadata; never accepted from PATCH bodies or overwritten on update.
- [ ] `@LastModifiedDate` policy on create and no-op saves is chosen and tested.
- [ ] Every non-`save` write path (`updateFirst`, `updateMulti`, bulk, raw driver, migration) enforces audit rules explicitly.
- [ ] `Instant`/BSON Date, UTC, millisecond precision, and display timezone rules are standardized.
- [ ] Multi-instance clocks are monitored; timestamps are never used as versions or absolute commit order.
- [ ] `@Version`/CAS and idempotency protect race-prone and retryable operations.
- [ ] Upserts separate `$setOnInsert` for created fields from update fields where appropriate.
- [ ] Historical migrations preserve provenance rather than mislabeling import time as origin creation time.
- [ ] Soft delete, TTL, hard delete, backups, and retention each have explicit timestamps.
- [ ] When change history is needed, durable, reconciled audit events/outbox exist—not just `updatedBy`.
- [ ] Actor data/PII, logs, audit history, and APIs enforce tenant authorization.
- [ ] Tests cover no-ops, clock skew, replica lag, bulk writes, anonymous actors, concurrent saves, and post-commit timeouts.
- [ ] `updatedAt` indexes/queries are tested on realistic data; polling prevents missed rows or uses CDC.
- [ ] Audit metadata write overhead is evaluated against index cost, storage, SLOs, and operational monitoring.

**Completion criterion:** looking at `createdAt`, `updatedAt`, `createdBy`, and `updatedBy` on a MongoDB document, the designer can explain **which write path set them**, **where the clock and actor came from**, **whether they mark technical or business events**, **whether direct updates can miss them**, and **why they do not replace versions, idempotency, or audit history**. Only when defined and verified this way does Spring Data MongoDB auditing become trustworthy metadata rather than misleading timestamps.

# Identifying and Recognizing a Record Across Multiple Processing Passes

A record may be read, written, re-imported, transmitted across multiple services, re-sent after network errors, and rebuilt in query-serving tables. Each processing pass may create a new Java object or receive a new message, yet the business still needs to know **whether it refers to the same existing entity**. Misidentification easily causes duplicate customers, double-recorded payments, updating the wrong order, or dropping valid events.

This lesson belongs to the **Data Lifecycle** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. Within the scope of Java persistence design, the goal is to establish stable identity from data intake, durable persistence, querying, and synchronization through archival, deletion, and schema evolution. Accurate identification directly ties into data keys, unique constraints, transactions, concurrency control, connection-failure handling, security, and recoverability.

## 1. The Problem: The Same Order Appears Multiple Times

Suppose a sales application receives order data from a partner system via API and message queues:

- Initially, the partner sends order `SO-2026-0831`. The application creates an internal record with `order_id` as a UUID.
- The network drops after the application commits but before the partner receives the HTTP response. The partner resends the request.
- The queue redelivers the same message because the consumer finished processing but had not yet acknowledged (*ack*) it.
- Later, the partner sends a **different message** notifying that this order has shipped.
- The reporting system builds an aggregated row to display to staff.

These occurrences may carry the same partner order code, yet they differ in meaning. The first two requests may represent **the same order-creation intent**; the two queue deliveries may be **the same message**; the shipping event is a **new mutation of the same order**; and the reporting row is a **projection of the order**, not a new order.

Merely comparing JSON payloads or counting occurrences of an order code cannot accurately distinguish these cases.

> **Principle:** Before asking "are two records the same?", determine **the same what**: the same entity, the same business request, the same message, the same state version, or the same content.

## 2. Layers of Identity and What Each Layer Means

| Layer | Question Answered | Example | How It Is Used |
| --- | --- | --- | --- |
| **Internal entity ID** | Is this the same order inside our system? | `order_id = 8a7e...` | Primary key and joins across business tables. |
| **Business key** | What value does the business use to recognize the record? | System-issued order code | Lookup/reconciliation; can also be a natural key if truly stable. |
| **External system key** | Which partner record corresponds to which internal entity? | `(partner_A, SO-2026-0831)` | Mapping across system boundaries. |
| **Request idempotency key** | Is the client retrying the same operation? | `(tenant, client, request-key)` | Prevent repeating command effects on client retry. |
| **Message/event ID** | Is this the same unit of message being redelivered? | `event_id = evt-907` | Prevent duplicate processing of one message within a consumer scope. |
| **Correlation ID / trace ID** | Which technical steps belong to the same processing flow? | `trace_id = 39fe...` | Log correlation and tracing; does not decide whether to create a new record. |
| **Version or sequence** | Which state is newer than which? | `source_version = 7` | Prevent backward updates on out-of-order events; supports optimistic locking. |
| **Content fingerprint / hash** | Do two payloads have identical content under canonicalization rules? | SHA-256 of canonicalized payload | Detect duplicate or changed content; does not prove entity identity. |

These IDs can coexist within a single processing flow. **Do not reuse one field for every job.** For example, an entity's `order_id` cannot be used to ignore all events carrying that `order_id`: a single order must be allowed to receive `CREATED`, `PAID`, `SHIPPED`, and `DELIVERED` events in turn.

### Identity Differs from Value Equality

Two records sharing the same name and address may belong to two different customers. One customer changing their name or address remains the same customer. Likewise, two order lines with the same SKU and quantity are not necessarily the same line item.

Three relationships must be distinguished:

1. **Same entity over time:** a stable ID links the evolving states of the same business object.
2. **Same state/value:** current attributes happen to match; this does not establish identity.
3. **Same processed event or request:** the same unit of technical work or already-confirmed business intent.

In Java, `equals()` on a DTO or `record` usually compares component values. That is useful for data comparison, but cannot replace a well-designed business identity rule.

## 3. Designing Stable Keys for Business Data

### 3.1. Natural Keys and Surrogate Keys

A **natural key** derives from an attribute meaningful in the business domain, such as a code issued under rules guaranteed to avoid collisions. A **surrogate key** is a technical identifier such as a UUID or sequence-generated integer.

| Criterion | Natural Key | Surrogate Key |
| --- | --- | --- |
| Meaning | Meaningful to the business or external system. | Primarily for stable identification in persistence. |
| Change risk | May change due to business rules, partners, or data-entry mistakes. | Should remain immutable over the entity's lifecycle. |
| Uniqueness | Must precisely define the scope and issuing authority. | DB guarantees uniqueness via primary key constraint. |
| Join stability | Useful when reconciling with the issuing system. | Well suited as a stable foreign key across tables. |
| Caveats | Do not pick email/phone as primary key if changeable or reusable. | A UUID does not automatically provide security policy or idempotency. |

A common approach uses an **immutable internal primary key** alongside separate `UNIQUE` constraints for business keys or external system keys. That way, changing a display label or correcting an external code does not force bulk updates to foreign keys.

No single key type is optimal for every system. Sequence-backed `BIGINT` is typically compact and offers favorable index locality within a single database; UUIDs fit scenarios where multiple nodes must issue IDs independently. Random UUIDs lack chronological ordering and carry different storage/index costs than integers; if sortable IDs are needed, evaluate availability, generation standards, and the consequences of leaking timestamp information. Whichever you choose, **database uniqueness constraints remain essential**.

### 3.2. Uniqueness Scope Is Part of Identity

The same string `SO-2026-0831` can appear across two different partners or two different tenants. A valid external key must include the **namespace** of its issuer:

```text
Semantically wrong:  "SO-2026-0831"

Correct in example:
  tenant_id       = Tenant-17
  source_system   = Partner-A
  external_order  = SO-2026-0831

Mapping key = (tenant_id, source_system, external_order)
```

If an external system guarantees uniqueness only per store or account, include that scope as well. Never assume every partner issues globally unique codes.

**Intentional normalization:** trimming whitespace, case folding, removing separators, or stripping leading zeros can collapse two distinct codes into one. Apply normalization only when the issuer's data contract states those variants are equivalent. Keep raw values for reconciliation when needed and store the normalization rule version if rules may evolve.

### 3.3. Example Schema: Internal Keys and Mapping Table

The PostgreSQL example below models an order with an internal ID that can be known by multiple external system codes:

```sql
CREATE TABLE orders (
    tenant_id       UUID NOT NULL,
    order_id        UUID NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    status          VARCHAR(32) NOT NULL,
    row_version     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE external_order_identity (
    tenant_id         UUID NOT NULL,
    source_system     VARCHAR(64) NOT NULL,
    external_order_id VARCHAR(160) NOT NULL,
    order_id          UUID NOT NULL,
    first_seen_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, source_system, external_order_id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, order_id)
);

CREATE INDEX ix_external_order_identity_target
    ON external_order_identity (tenant_id, order_id);
```

Key invariants:

- A tuple `(tenant_id, source_system, external_order_id)` can map to only **one** internal order at a time.
- One internal order may have multiple external codes when integrating multiple sources. If the domain forbids this, add a corresponding constraint.
- `tenant_id` appears in the foreign key to prevent mapping an order from one tenant to another.
- `row_version` tracks changes written by the **internal application**; do not automatically equate it with the version emitted by the partner.
- The secondary index supports reverse lookups from an internal order to its external codes. Balance index count against write load and actual query patterns.

If you store only `external_order_id` without `source_system`, you will have to migrate data when integrating another partner with overlapping code formats. Making the external code the primary key everywhere makes partner code corrections much harder to manage.

### 3.4. Handling Entities Without IDs Yet and JPA

In Java, you can define explicit identifier types:

```java
import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "value");
    }
}

public record ExternalOrderKey(
        UUID tenantId,
        String sourceSystem,
        String externalOrderId
) {
    public ExternalOrderKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(sourceSystem);
        Objects.requireNonNull(externalOrderId);
        if (sourceSystem.isBlank() || externalOrderId.isBlank()) {
            throw new IllegalArgumentException("External key is required");
        }
    }
}
```

A `record` automatically provides value equality over its components, so two `OrderId` instances wrapping the same UUID are equal. However, **JPA entities** have their own lifecycle: new objects without IDs yet, managed objects, detached objects, and objects loaded in another session. If you implement `equals()/hashCode()` using an ID generated after persist, avoid mutating the hash code while the object resides in a `HashSet`. Do not include frequently changing business fields in entity equality just to "recognize the record."

The implementation principle is to choose a stable ID-assignment strategy, align entity equality definitions with the ORM's lifecycle, and separate **content comparison** from **same-record identification**.

## 4. Recognizing Records Across Imports, Syncs, and Updates

A processing flow may cross multiple layers:

```mermaid
flowchart TD
    A["Receive API / file / event"] --> B["Authenticate source and syntax"]
    B --> C["Extract identifier + namespace"]
    C --> D{"External ID mapping exists?"}
    D -->|Yes| E["Look up internal entity"]
    D -->|No| F["Create ID and mapping in transaction"]
    F --> E
    E --> G{"Version / update rule valid?"}
    G -->|Yes| H["Persist business change"]
    G -->|No| I["Discard stale update / reconcile"]
    H --> J["Write outbox event in same transaction"]
    J --> K["Publish event and refresh projection"]
```

**Step one — authenticate source:** `external_order_id` is meaningful only after authenticating the sending partner/account and checking permissions. Do not trust a `tenant_id` taken directly from a payload if the sender could spoof it.

**Step two — resolve identity:** look up by namespaced external key; if absent, allocate an internal ID and write the mapping. Two concurrent workers can both see "absent": checking with `SELECT` followed by `INSERT` is **insufficient** to prevent duplicates.

**Step three — database constraints:** primary key/`UNIQUE` constraints are the final arbiter. When two transactions race to create the same key, one may have to roll back and read the committed mapping. Never turn every constraint error into "already processed successfully": distinguish expected duplicate-key conflicts from other data violations.

**Step four — check version:** if a partner sends a state for version 4 after version 5 has already been applied, do not regress state. If the partner does not supply a reliable version, use transition rules, source-provided ordering, or active reconciliation with the source system.

**Step five — update projections:** read tables, caches, and search indexes can reuse the source's `order_id` as their key. That updates an existing document instead of appending a new reporting record on every event emission.

### The Same Record Across Multiple Batches

For daily imports, do not use file line numbers, record positions, or batch sequence numbers as entity IDs. The next day's file may be sorted differently, yet the same customer or order must still update accurately.

Example:

| Batch | File Line | Partner Code | Status | Result |
| --- | ---: | --- | --- | --- |
| Day 1 | 10 | `Partner-A / SO-0831` | CREATED | Create order `order_id = U1`. |
| Day 2 | 47 | `Partner-A / SO-0831` | PAID | Find U1 and apply valid update. |
| Day 3 | 4 | `Partner-A / SO-0831` | PAID | Recognize U1; skip duplicate or no-op update. |
| Day 3 | 5 | `Partner-B / SO-0831` | CREATED | Create/resolve a separate order under partner namespace. |

If source data **lacks sufficiently reliable keys**, the problem becomes *record linkage* or probabilistic matching: combining attributes, checking conflicts, and possibly requiring human confirmation. Never automatically merge two customers just because they share a name or phone number; a bad merge can expose private data and corrupt business history.

## 5. Distinguishing Deduplication and Idempotency

**Deduplication** detects or eliminates duplicate inputs/processing units according to a criterion. **Idempotency** is the property where repeating an operation causes no unintended additional business effects beyond the original intent. Deduplication can help implement idempotency, but the two terms are not synonymous.

| Case | Which Key to Use? | Desired Behavior |
| --- | --- | --- |
| HTTP client retries order creation after timeout | `(tenant, actor, idempotency_key)` paired with request fingerprint | Return the recorded operation result; do not create a second order. |
| Broker redelivers the exact same event | `(consumer, message_id)` | Do not apply the effects of the same event a second time. |
| Partner sends `PAID` then `SHIPPED` events for the same order | Different `event_id`, same `order_id` | Must process **both** valid events. |
| Re-import the same entity with updated data | External entity key and version | Update the corresponding entity; do not create another entity. |
| User intentionally clicks "buy again" | **New** idempotency key | Allowed to create a new business transaction. |

### 5.1. Idempotency for Order Creation Over HTTP

An order-creation API may require clients to pass an `Idempotency-Key`. The server scopes the key by tenant, client identity, or defined request scope, storing a **fingerprint of the command payload** and the processing status/result. When the same key is reused:

- **Same fingerprint and completed:** return the recorded result per the API contract.
- **Same key but different payload:** return a conflict error; do not silently run a different request.
- **Original request still in flight:** wait on the key or return an "in progress" status for the client to retry later, per API protocol.
- **Key retention expired:** behavior must be specified in the contract, since after purging deduplication records, the same key may no longer be recognized.

Fingerprints should be computed over a **canonicalized payload per contract**, rather than arbitrarily hashing raw JSON: changing field order, whitespace, or numeric formatting can alter the hash despite equivalent intent. At the same time, never omit business fields that affect the outcome.

Example PostgreSQL table storing request identity:

```sql
CREATE TABLE order_requests (
    tenant_id         UUID NOT NULL,
    client_id         UUID NOT NULL,
    idempotency_key   VARCHAR(128) NOT NULL,
    request_hash      BYTEA NOT NULL,
    state             VARCHAR(20) NOT NULL
        CHECK (state IN ('PROCESSING', 'COMPLETED', 'FAILED')),
    order_id          UUID,
    response_code     INTEGER,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, client_id, idempotency_key),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, order_id)
);
```

This table only illustrates the schema; correct operation requires a **transactional protocol**. For instance, the server can hold a lock for the same key inside a transaction, then persist the order and completed outcome in one commit. If persisting `PROCESSING` across multiple transactions or involving external payment calls, you need lease/timeout handling, recovery, and protection against two workers continuing the same work concurrently.

Do not hold a DB transaction open across an HTTP call to a payment gateway. For external systems, pass provider-supported idempotency keys, persist durable state, and combine outbox/saga patterns with reconciliation when network outcomes are indeterminate. Idempotency keys also need retention aligned with real retry windows.

### 5.2. Handling Redelivered Events in a Consumer

A message carries at least two distinct identifiers: `message_id` identifying the **logical event emission**, and `entity_id` identifying the mutated entity.

For a consumer writing to the same database, you can use a table like:

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id    VARCHAR(160) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, message_id)
);
```

Then, inside the **same transaction** as the business mutation:

```sql
-- PostgreSQL: RETURNING yields one row if claimed successfully.
INSERT INTO processed_messages (consumer_name, message_id)
VALUES ('order-projection-v1', :message_id)
ON CONFLICT DO NOTHING
RETURNING message_id;

-- If zero rows returned: this message was already claimed/committed previously.
-- If one row returned: perform DB updates and COMMIT in the SAME transaction.
-- If any step fails: roll back both the claim and the changes.
```

When two workers process concurrently, the primary key constraint forces them to contend on `(consumer_name, message_id)`; the losing transaction will not duplicate effects once the winning transaction commits. When a consumer spans multiple databases or calls external systems, a standalone `processed_messages` table cannot guarantee atomicity across all resources. In that case, coordinate target-side idempotency, outboxes, or compensating protocols.

**Warning:** never mark an event as processed and commit, then perform the required business changes in a separate transaction without recovery mechanisms. If the process crashes between the two steps, the event will be skipped forever even though the business effect never occurred.

### 5.3. Source-Specific Deduplication Policies

Before choosing a deduplication key, clarify what the broker or provider guarantees:

- Does a redelivery preserve the same `message_id`?
- Does manually replaying the same business event generate a new ID?
- Is there a stable sequence per aggregate, or only timestamps?
- Are any ID fields arbitrarily controlled by the sender and potentially spoofable?
- Is the ID globally unique, or only unique per topic, partition, tenant, or producer?

When `event_id` is unique only within a topic, the processing key may need `(consumer, topic, event_id)`. When the emitter can mint new IDs for the same business intent, add business constraints or source versions to achieve true idempotency.

## 6. Versioning, Concurrency, and Update Ordering

**Knowing it is the "same record" is not enough to know "whether to overwrite."** Two flows may update an order concurrently. An older message may arrive after a newer message. You must control both identity and ordering.

### 6.1. Optimistic Locking for Internal Updates

Suppose an order has `row_version = 7`. Two requests both read version 7 and try to edit. To prevent the second request from silently overwriting, use a conditional update:

```sql
UPDATE orders
SET status = :new_status,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND row_version = :expected_version;
```

If affected rows equals 0, it could be a version conflict, a deleted record, or wrong tenant. The application must distinguish these cases and reload/retry/report conflict per business rules rather than retrying endlessly.

In JPA, `@Version` supports optimistic locking when entities are managed by the ORM. Native SQL or bulk updates can bypass default version checks; define clearly how every write path upholds the same invariant.

### 6.2. Source Version Differs from DB Version

Suppose a partner sends:

```text
order SO-0831, source_version=5, status=SHIPPED
order SO-0831, source_version=4, status=PAID    <- arrived late
```

If version 5 has already been applied, version 4 must not revert the status to `PAID`. Store `last_applied_source_version` **scoped by namespace and source entity**, and apply only newer events according to the source contract.

Timestamps are not always reliable for ordering. Clocks across machines can drift, multiple operations can share the same timestamp, and send time differs from when an event actually occurred. Without a trustworthy monotonically increasing version, use a state machine with valid transitions, source-confirmed ordering, or active re-fetching of current state.

### 6.3. Locks for Updates Affecting Money and Inventory

Accurate identification only selects the right row to modify. It **does not by itself guarantee transaction correctness**:

- Deducting inventory requires sufficient stock checks and contention control across orders.
- A payment requires business constraints, provider transaction IDs, and reconciliation.
- Two distinct events for the same order should not automatically both be accepted: state transition rules must decide.

Apply isolation levels, row locks, optimistic locking, or uniqueness/conditional update constraints matched to the invariant being protected. Do not raise isolation mechanically; verify with realistic contention cases.

## 7. Identity Across Multiple Services and Derived Data

In a multi-service architecture, each bounded context can maintain its own internal ID—for instance, customer in CRM and account in billing. Not every system must share a single primary key. However, every mapping between two identities must have an **owner, issuer, and consistency rules**.

```mermaid
flowchart LR
    A[("Order DB<br/>order_id=U1")] --> B["Outbox<br/>event_id=E9"]
    B --> C["Message broker"]
    C --> D[("Search index<br/>document_id=U1")]
    C --> E[("Reporting projection<br/>order_id=U1")]
    C --> F[("Processed IDs<br/>(consumer,E9)")]
```

For a one-row-per-order projection, reusing the source's `order_id` as `document_id` or upsert key allows receiving events multiple times without duplicating documents. However, a report with **multiple rows per order** needs the proper row-level key, such as `(order_id, line_no)`, and a daily summary table might need `(report_date, currency, dimension)`. Projection keys must reflect the **unit of data the projection represents**, not always the source aggregate's key.

If a reporting table keys off customer name or email, renaming or changing email can accidentally create a new row and leave an orphaned old row behind. Prefer stable source IDs, or maintain history-aware mapping tables when combining multiple sources.

### Tracing Does Not Replace Business Identification

A `trace_id` connects spans as a request traverses gateways, services, and databases. It can change on consumer retries or background jobs; a single trace can also encompass multiple orders. Therefore, log `trace_id` alongside `entity_id`, `message_id`, and `idempotency_key` (when permitted), respecting sensitivity levels and log retention policies.

Do not place raw tokens, secrets, or full personal data in logs merely for lookup convenience. When logging sensitive identifiers is necessary, apply masking/encryption or keyed hashing according to the threat model.

## 8. The Lifecycle of an Identifier

An identifier often outlives a single request and sometimes outlives the active record itself:

| Stage | Questions to Solve |
| --- | --- |
| **Creation** | Who issues the ID? In what scope must it be unique? Is an ID needed before persisting? |
| **Write and linking** | Primary keys, foreign keys, external system mappings, transactions, and constraints. |
| **Read/re-import** | Resolve to the same entity; do not use row position, memory address, or full-content hash as identity. |
| **Update** | Preserve ID; enforce versions, states, and concurrent writes. |
| **External code change** | Maintain mapping history or time-bounded aliases; do not lose old references while late data may still arrive. |
| **Merge/split entities** | Record audited business decisions; migrate references properly and clarify which ID remains active. |
| **Delete, archive, restore** | Specify whether IDs may be reused; handle late-arriving events and references to deleted records. |

### 8.1. When Two Records Must Be Merged

Suppose the system has `customer_id=A` and `customer_id=B`, and reconciliation confirms they belong to the same customer. Merging is not simply deleting one row:

1. Decide the surviving primary ID and store a reconciliation record.
2. Inspect foreign keys, orders, transactions, audits, access permissions, and downstream systems.
3. Re-point links where valid, or keep historical IDs via alias mappings.
4. Emit mapping-change events and update projections/indexes.
5. Prevent older import files from accidentally recreating two separate entities.

Some domains forbid rewriting historical IDs due to legal or accounting rules; in those cases, use a "related to" link or reconciliation dossier instead of directly altering IDs.

### 8.2. Soft Deletion, Tombstones, and Preventing Accidental Recreation

When a record is deleted, old messages may continue arriving from queues or external systems. If the application naively does "not found, so INSERT," deleted data can be resurrected.

You may need a **tombstone** storing the identifier and deleted status, or a record of processed events/source versions for an appropriate window. This policy must balance consistency with privacy: a tombstone can retain minimal hashes/technical keys and an expiration period per regulations. Never assume all personal identifiers can be kept indefinitely.

Also examine whether the source system reuses IDs. An old order code reissued by a partner years later may no longer uniquely identify history. In that case, add scope, issue date, version, or another agreed-upon disambiguator.

### 8.3. Schema Migration and Changing Identifiers

When migrating from a natural key to a surrogate key, design a path that avoids breaking links:

1. Add the new internal key, assign stable IDs to existing records, and create uniqueness constraints.
2. Build mappings from old keys to new IDs, resolving duplicates/conflicts.
3. Populate new references across read/write paths and gradually migrate related data.
4. Maintain dual lookup paths during the compatibility window, then retire the old path in a controlled manner.
5. Verify backups/restores, foreign keys, consumers, and late-arriving data before dropping old mappings.

This is part of **schema evolution**: changing keys affects historical data, integration services, indexes, caches, and audits—not just columns in a single table.

## 9. Performance, Security, and Recoverability

### Indexes Must Follow Identification Queries

Critical queries typically include:

- `SELECT ... WHERE tenant_id = ? AND order_id = ?` to fetch an entity.
- `SELECT ... WHERE tenant_id = ? AND source_system = ? AND external_order_id = ?` to resolve from an external source.
- `SELECT ... WHERE consumer_name = ? AND message_id = ?` to check duplicate processing.
- Lookup of mapping history by internal ID or effective timestamp.

Primary keys/unique constraints usually create corresponding indexes in PostgreSQL; avoid creating duplicate identical indexes. Check execution plans against realistic data volumes and query patterns. Overly wide composite keys increase write/index overhead, yet may be necessary to express the exact uniqueness scope.

### An Identifier Is Not Authorization

That a UUID is harder to guess than a sequential ID does not mean anyone possessing the UUID may view the record. Every query must still authenticate the actor, tenant, and resource permissions. Querying by `order_id` without a tenant filter can leak data across organizational customers.

IDs exposed in URLs, logs, and events can leak or carry sensitive information; avoid embedding personal data directly into IDs unnecessarily.

### Recovery Must Restore Identity Relationships

A system that backs up the `orders` table while losing `external_order_identity` can misidentify partner messages upon restart. Likewise, losing idempotency state within a retry window can cause duplicate operations. Classify mapping tables, processed IDs, and idempotency stores by **actual recovery requirements**, not merely by "helper table" labels.

Verify RPO/RTO across mapping keys, processing state, outboxes, and tables required for safe replay. When restoring from an older snapshot, you may need to reconcile with external systems to cover the gap since the last backup.

## 10. Common Design Mistakes

**Using email or phone number as customer ID.** Both can change, be recycled, or be missing/unverified. If they are all you have, use reconciliation and identity verification; do not treat them as immutable identifiers.

**Hashing the entire record to identify an entity.** When an address or status changes, the hash changes even though the entity is the same. Hashing detects content modification; it is not an entity key by default.

**Checking "does not exist" then inserting without `UNIQUE`.** Two concurrent requests both pass the check and insert two rows. Database constraints plus controlled retries are what enforce uniqueness.

**Using `order_id` alone to skip all events for that order.** `PAID` and `SHIPPED` events differ; skipping the second event loses order progress.

**Marking a message complete before applying business effects.** A crash between the two steps drops processing. Claiming the ID and applying DB updates must share a transaction or use a suitable recovery protocol.

**Relying solely on timestamps to pick the latest event.** Event order is not guaranteed by system clocks alone. Use source versions or state-machine rules.

**Treating all external IDs as globally unique.** Two partners can issue identical codes; include proper namespaces and tenants.

**Changing the primary key when a name or external code changes.** This breaks links and disrupts consumers. Maintain a stable internal ID and update mappings in a controlled way.

**Assuming UUIDs guarantee security and duplicate prevention.** UUIDs only provide collision-resistant ID assignment; they do not replace authorization, transactions, `UNIQUE` constraints, or idempotency.

## 11. Applied Scenario: Designing an Order Intake Flow from Partners

Requirement: a Java system receives orders from three partners, each with its own order codes; APIs may retry, queues may redeliver events, and update events may arrive out of order.

A sound design needs these components:

| Component | Responsibility |
| --- | --- |
| `orders` | Stores business entity and internal state with immutable `order_id`. |
| `external_order_identity` | Maps `(tenant, partner, external_order_id)` to `order_id`. |
| `order_requests` | Records API call intent by idempotency key and result during the retry window. |
| `processed_messages` | Prevents the same consumer from re-applying an already-committed event. |
| `source_version` or state machine | Prevents older events from overwriting newer state. |
| `outbox_events` | Persists event emission requests in the same transaction as source changes. |
| Projection/cache | Serves read workloads, updatable via stable keys and rebuildable. |

**First-time processing steps:** authenticate partner; extract external key and idempotency key; check previously processed commands; look up or insert mapping inside a uniquely constrained transaction; persist order and outbox; commit; return result with `order_id`.

**On retry:** the same idempotency key and payload return the recorded result. If the client generates a new key while the external key refers to the same source order, the mapping constraint blocks creating two entities for one source code; the application must decide whether this is a valid update or a business conflict.

**On receiving an event:** deduplicate by `(consumer, message_id)`; resolve `order_id`; check version/state; apply update once in a transaction; refresh projections via outbox. On transient errors, retry safely rather than creating a new record.

### Self-Assessment Questions

1. Why can two different JSON payloads still describe the same business record?
2. When should you use a composite key `(tenant, source, external_id)`, and when is additional scoping required?
3. Why can `message_id` not replace `order_id` in the system?
4. If a client retries after a timeout using a different idempotency key, what mechanism can still prevent creating a duplicate partner order?
5. Why should message claiming and database mutations live in the same transaction?
6. When event version 9 arrives before version 8, how do you protect the newer state?
7. When changing external codes or merging two customers, which tables, services, and projections need adjustment?
8. After restoring a database from an older backup, how do you avoid creating duplicate orders from replayed messages?

For a reliable persistence system, identity must express **which record is the same entity**, while idempotency keys, message IDs, and versions clarify **which operation already happened and which change is permitted to apply**. When these layers are cleanly separated, constrained in the schema, and protected by transactions, a Java application can handle retries, re-imports, multi-service synchronization, incident recovery, and data evolution while keeping business history consistent.

# Synchronizing Data with Caches, Search, and External Systems

## 1. One Update Command, Multiple Places That Must Observe the Result

The Orders API lets staff transition an order from **CREATED** to **PAID**. Primary data lives in PostgreSQL; Redis speeds up GETs; a search index powers queries; an external invoicing system must know the order was paid. If the API writes to the DB successfully yet updating search fails, a user might run **GET /orders/{id} and see PAID** while **GET /orders?status=PAID** still misses the order. If a notification is delivered twice, the partner may create two invoices if deduplication is missing.

This is a **cross-system consistency** problem, not merely "the cache needs refreshing." Each store has its own lifecycle and failure modes. A single DB transaction **does not automatically cover** Redis, a search engine, a message broker, or a partner HTTP API.

This lesson belongs to the **Business Consistency** chapter of the **INTEGRATION_API_REST** module: designing REST APIs around resources/URIs, HTTP methods and statuses, clear data contracts, pagination, caching, idempotency, OpenAPI, authn/authz, error handling, and testing in Java/Spring. Focus here: **propagating committed changes to read models and external systems in a recoverable way**.

**Objective:** pick a source of truth, define acceptable lag, implement transactional outbox/CDC, build idempotent consumers resilient to duplicates and out-of-order delivery, design cache invalidation and search indexing, reconcile with partners, and write HTTP contracts and failure tests.

## 2. Separating Authoritative Data, Projections, and Freshness Expectations

~~~mermaid
flowchart LR
    C["REST client"] --> API["Orders REST API"]
    API --> DB[("Orders DB: source of truth")]
    DB --> OUT[("Outbox in same transaction")]
    OUT --> PUB["Publisher / CDC"]
    PUB --> BUS[("Broker: at-least-once")]
    BUS --> CACHE["Cache invalidator"]
    BUS --> SEARCH["Search indexer"]
    BUS --> INT["External integration worker"]
    CACHE --> REDIS[("Redis cache")]
    SEARCH --> IDX[("Search index")]
    INT --> EXT["Partner system"]
~~~

The **source of truth** determines accepted business state. Here, **Orders DB** is authoritative; caches, search indices, and partner copies are **projections** or downstream replicas serving specific needs. An external integration also has its own state in the partner's database; do not confuse "partner received the request" with "partner finished processing."

| Store / Read Path | Typical Expectation | Can It Lag? | Impact When Lagging |
| --- | --- | --- | --- |
| **Primary Orders DB** | Transactional commits, explicit versioning/concurrency | Should not claim success before commit, unless an async API contract applies | Wrong business decisions |
| **Redis cache** | Lower latency, accelerates common GETs | Yes, if documented freshness permits | GET may return stale data |
| **Search index** | Fast search, filtering, full-text queries | Usually eventually consistent | Missing matches or lingering deleted records |
| **External system** | Receives updates, runs its own workflow | Usually asynchronous / network-dependent | Delayed invoices, notifications, fulfillment |

**No single consistency level fits every API.** Derive requirements from use cases:

- **Strong / read-your-writes on core APIs:** after a successful POST/PATCH, direct GETs for that resource observe the committed state or use an explicit read-consistency mechanism. Reads backed by replicas or caches must not violate this promise.
- **Eventual consistency for search:** a few seconds of lag is fine if UX communicates it appropriately; critical decisions must re-check the authoritative resource.
- **External workflows:** tolerate prolonged execution and retries; maintain integration state, deadlines, and reconciliation.

Defining a **projection lag SLO** (e.g., "99% of events appear in search within 10 seconds") differs from guaranteeing "always immediately consistent." An SLO is an operational target, **not an automatic guarantee of Kafka or Redis**.

### 2.1. Distinguishing Three Moments in Time

| Moment | Event | Meaning |
| --- | --- | --- |
| **T1** | Orders DB transaction commits | Command accepted by the authoritative system |
| **T2** | Publisher delivers event to broker and consumer starts | Secondary systems have a chance to see the change; not yet applied |
| **T3** | Search/cache/partner confirms update | That specific projection or integration is updated |

**T1 ≠ T2 ≠ T3.** Returning HTTP **200/201** for a synchronous DB command can be accurate at T1 even though search has not reached T3 yet. **202 Accepted** applies only when the business command itself **is still incomplete** with a tracking contract—not merely because downstream projections update asynchronously.

## 3. Why "Write DB Then Send Message" Loses Consistency

Consider naive code:

~~~java
ordersRepository.save(order);
messageBroker.publish(new OrderPaid(order.id()));
~~~

The two operations do not share a transaction:

1. **DB commits, publish fails** (process crashes, broker unreachable): no event emitted; search and partner never learn the order is `PAID`.
2. **Publish succeeds, DB rolls back**: consumers act on a state that was never committed.
3. **Publish succeeds, ACK is lost**: publisher retries; consumers may receive **duplicate messages**.
4. **State order flips**: version 9 arrives before version 8; secondary stores regress if they apply updates blindly.

You cannot fix this simply by wrapping both calls in **@Transactional**: PostgreSQL's transaction manager does not fold brokers, HTTP, or Redis into an atomic commit. Distributed transactions / 2PC suit only environments with full protocol support and acceptable operational cost—rarely the default for REST APIs integrating external systems.

### 3.1. Do Not Confuse Execution Order with Atomicity

| Pattern | Remaining Flaw |
| --- | --- |
| Write DB → publish directly | Lost event if process dies right after DB commit |
| Publish → write DB | "Phantom" event if DB rolls back |
| Write DB → delete cache | Missed invalidation, or stale refill by concurrent reader |
| Write DB → call partner HTTP inside transaction | Transaction holds locks across network wait; partner may succeed while DB rolls back |
| Retry publish without idempotency | Duplicate side effects and out-of-order state |

**Rule:** commit both the source change and **the intent to emit an event** durably in the **same DB transaction**. Then let a worker or CDC pipeline deliver events to destinations with retries and idempotency.

## 4. Transactional Outbox: Committing Data Alongside Change Signals

A **transactional outbox** stores an event table in the same database as the aggregate. Inside one transaction:

1. Lock/check the order's version and business rules.
2. Update the order row and increment **aggregate version**.
3. Insert an **outbox event** row carrying a stable identifier, `aggregateId`, version, type, and required payload.
4. Commit both. If the transaction rolls back, **neither the order update nor the event exists**.

~~~sql
-- PostgreSQL: simplified for clarity.
CREATE TABLE orders (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  status text NOT NULL,
  version bigint NOT NULL DEFAULT 0,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE order_outbox (
  event_id uuid PRIMARY KEY,
  aggregate_id uuid NOT NULL,
  tenant_id uuid NOT NULL,
  aggregate_version bigint NOT NULL,
  event_type text NOT NULL,
  payload jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz,
  attempts integer NOT NULL DEFAULT 0,
  UNIQUE (aggregate_id, aggregate_version)
);
~~~

**`UNIQUE (aggregate_id, aggregate_version)`** illustrates the rule **one event per version change** when a design emits one event per transition. If a transaction emits multiple domain events for one version, include **sequence/event type** in the key rather than copying the sample constraint blindly. **`event_id`** enables deduplication, while **`aggregate_version`** enables ordering checks.

### 4.1. Java/Spring: Updating Version and Writing Outbox in One Transaction

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record StatusChangeResult(UUID id, String status, long version) {}
class VersionConflictException extends RuntimeException {}

@Service
class OrderStatusService {
    private final NamedParameterJdbcTemplate jdbc;
    private final OutboxRepository outbox;

    OrderStatusService(
            NamedParameterJdbcTemplate jdbc, OutboxRepository outbox) {
        this.jdbc = jdbc;
        this.outbox = outbox;
    }

    @Transactional
    public StatusChangeResult changeStatus(
            UUID tenant, UUID id, long expectedVersion, String newStatus) {
        // Earlier logic verified business transition and tenant authorization.
        var params = new MapSqlParameterSource()
                .addValue("tenant", tenant)
                .addValue("id", id)
                .addValue("expected", expectedVersion)
                .addValue("status", newStatus);

        int changed = jdbc.update("""
                UPDATE orders
                   SET status = :status,
                       version = version + 1,
                       updated_at = now()
                 WHERE id = :id
                   AND tenant_id = :tenant
                   AND version = :expected
                """, params);
        if (changed != 1) {
            throw new VersionConflictException();
        }

        long nextVersion = expectedVersion + 1;
        outbox.insert(new OrderStatusChanged(
                UUID.randomUUID(), id, tenant, nextVersion, newStatus));
        return new StatusChangeResult(id, newStatus, nextVersion);
    }
}

record OrderStatusChanged(
        UUID eventId, UUID orderId, UUID tenantId,
        long version, String status) {}

interface OutboxRepository {
    void insert(OrderStatusChanged event);
}
~~~

**Assumptions:** `OutboxRepository.insert` executes a **SQL INSERT using the same datasource and transaction manager**, doing no network publishing here; the update is complete only once the DB commits. `@Transactional` works only when invoked through the proper Spring proxy. **`newStatus`** must pass enum/business validation—never let callers assign arbitrary states; derive `tenant` from a trusted identity and authorize each order.

The version-predicated `UPDATE` implements **optimistic concurrency control**: if two requests both read version 7, at most one succeeds. Zero updated rows can mean **not found, wrong tenant, or version conflict**; distinguish 404 vs 412 per security policy rather than returning 500. If using JPA `@Version`, verify equivalent transactional behavior with tests.

### 4.2. Self-Contained Event Envelope for Replay

~~~json
{
  "eventId": "c9c158a0-52b5-4e7b-9d17-4dfa8e80c644",
  "type": "OrderStatusChanged",
  "schemaVersion": 1,
  "aggregateId": "11111111-1111-4111-8111-111111111111",
  "tenantId": "22222222-2222-4222-8222-222222222222",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-18T09:00:00Z",
  "data": { "status": "PAID" }
}
~~~

The envelope includes identity, version, tenant, and schema version so consumers can **deduplicate**, discard stale events, trace requests, and evolve schemas. **`occurredAt`** measures lag—**never use timestamps to determine ordering** across nodes with drifting clocks. Keep unnecessary PII, tokens, and payment details out of events, brokers, and logs.

## 5. Outbox Publisher/CDC: Guaranteed Delivery Attempt, Not Global Exactly-Once

An outbox **solves atomicity between primary data and recording the event**; it **does not deliver messages to the broker by itself**. Two common patterns exist:

- **Polling publisher:** a worker reads unpublished rows, leases them briefly, sends to the broker, awaits broker ACK, and marks them published.
- **Change Data Capture (CDC):** a connector streams committed outbox rows from the DB commit log to the broker; you still must handle offsets, schemas, and duplicate deliveries.

Never hold a **DB transaction and row lock** open across network calls. With polling, use **`SELECT ... FOR UPDATE SKIP LOCKED`** in a short transaction to claim a batch and set **`lease/claimed_until`**, committing before publishing. Add lease columns to the sample table if using this design; expired leases allow another worker to reclaim stuck events.

### 5.1. Java/Spring Dispatcher Pseudocode

~~~java
import java.util.List;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

record OutboxEvent(
        java.util.UUID eventId, java.util.UUID aggregateId,
        long version, String payload) {}

interface OutboxDispatchStore {
    // Claim via lease inside a short transaction.
    List<OutboxEvent> claimBatch(int limit);
    void markPublished(java.util.UUID eventId);
    void scheduleRetry(java.util.UUID eventId, String safeReason);
}

interface BrokerPublisher {
    // Returns only after durable ACK per delivery policy.
    void publishAndAwaitAck(OutboxEvent event);
}

@Component
class OutboxDispatcher {
    private final OutboxDispatchStore store;
    private final BrokerPublisher broker;

    OutboxDispatcher(OutboxDispatchStore store, BrokerPublisher broker) {
        this.store = store;
        this.broker = broker;
    }

    @Scheduled(fixedDelay = 500)
    void dispatch() {
        for (OutboxEvent event : store.claimBatch(100)) {
            try {
                broker.publishAndAwaitAck(event);
                store.markPublished(event.eventId());
            } catch (Exception ex) {
                store.scheduleRetry(event.eventId(), "PUBLISH_FAILED");
            }
        }
    }
}
~~~

This skeleton **leaves claim/retry unimplemented** and requires enabling scheduling. With async broker clients, **wait for the real ACK** rather than calling `markPublished` right after `send()`. If the broker ACKs and the worker crashes before recording `published`, the event will be **redelivered**. Consumers must be idempotent regardless of broker-level dedup or scoped exactly-once features. Design lease timeouts, retry/backoff/jitter, attempt limits, DLQs, retention, replay, and cleanup without holding transactions across network I/O.

### 5.2. Ordering by Aggregate, Not Receipt Time

~~~text
Source: v7 CREATED -> v8 PAID -> v9 FULFILLED
Consumer receives: v9, v8, v8, v7
~~~

Applying whichever message arrived last would regress search **FULFILLED → PAID → CREATED**. Instead:

1. Partition by **`aggregateId`** when supported by the broker to minimize reordering; retries and replays can still produce duplicates.
2. Store **`lastAppliedVersion`** on the projection and apply only **strictly newer** versions atomically.
3. For events carrying **full state snapshots**, intermediate versions can be skipped when jumping v7 → v9; for **deltas requiring every step**, detect gaps and replay in order.
4. Never use **`occurredAt`** or wall clocks as proof of commit order across nodes.

### 5.3. Idempotent Consumer on a DB Projection

~~~sql
CREATE TABLE order_projection (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    status text NOT NULL,
    source_version bigint NOT NULL,
    deleted boolean NOT NULL DEFAULT false
);

INSERT INTO order_projection
        (id, tenant_id, status, source_version, deleted)
VALUES (:id, :tenant, :status, :version, false)
ON CONFLICT (id) DO UPDATE
   SET status = EXCLUDED.status,
       tenant_id = EXCLUDED.tenant_id,
       source_version = EXCLUDED.source_version,
       deleted = EXCLUDED.deleted
 WHERE order_projection.source_version < EXCLUDED.source_version;
~~~

PostgreSQL applies only newer versions inside a single atomic statement. Receiving v9 before v8 **never regresses state**, and receiving v9 twice causes no duplicate side effect. This illustrative SQL uses client-bound named parameters, assumes **globally unique order IDs**, and assumes events carry **full snapshots of projection fields**. Deltas such as balance deductions or counter increments must detect gaps and never skip steps.

**Deletion/tombstones:** if a consumer hard-deletes the row on `Deleted` version 10, a late `Update` version 9 can **recreate the record**. Retain tombstones/high-watermarks at least past any replay window before purging per policy. External search indices need equivalent versioning/tombstones.

### 5.4. Inbox Deduplication and the Limits of ACKs

For side effects inside **the same local DB**, create a unique **`consumer_inbox(consumer_name, event_id)`** and **INSERT into inbox + update projection in the same transaction**. If the event already exists, skip and ACK; if the transaction rolls back, the inbox insert rolls back too so it can retry.

When the side effect is a **partner HTTP call or separate search engine**, writing inbox before the call risks **dropping work** on crash, while writing after the call risks **running twice**. Enforce idempotency keys/versions at the destination, durable workflow state, and reconciliation. **End-to-end exactly-once across independent systems does not come from flipping one broker flag.**

## 6. Caches: Invalidation Is Part of the Consistency Contract

### 6.1. Cache-Aside and Stale Windows

~~~text
GET /api/orders/123
  1. Check actor authentication/authorization.
  2. Read tenant-scoped cache key.
  3. On miss: read source DB and populate cache with TTL.

PATCH /api/orders/123
  1. DB commits new state + outbox.
  2. Consumer receives event and invalidates/refreshes cache.
~~~

Example Redis key: **`orders:{tenantId}:{orderId}`**. Derive `tenantId` from a trusted identity and check membership; if responses vary by **role, hidden fields, or locale**, separate keys per representation. A cache hit **does not bypass authorization**: permissions can change independently of order data.

Between DB commit and invalidation, Redis may serve v7 while DB has v8. If invalidation drops, TTL eventually forces a miss, yet **TTL does not replace outboxes, replay, or monitoring**, and you must not claim strong consistency while stale cache hits are possible.

### 6.2. Race: Stale Refill After Invalidation

~~~text
R1: GET miss -> reads DB v7 (has not written cache yet)
W : PATCH DB commits v8
W : invalidates key
R1: writes v7 into cache
R2: GET hits v7 even though invalidation already ran
~~~

**Deleting the key after commit is not enough.** Pick a strategy based on requirements:

- **Values with `sourceVersion` + compare-and-set**: a v7 write cannot overwrite v8 data.
- **Versioned keys / generations**: look up against a verified version rather than a stale pointer.
- **Short TTL / revalidation**, tolerating bounded staleness per contract.
- **Bypass cache or read primary DB** for endpoints/operations requiring read-your-writes.

"Delete twice after a sleep" only lowers probability under certain workloads; **it does not prove correctness**. List and search-result caches are even harder to invalidate than per-order keys, requiring tags/generations or dedicated TTLs per projection type.

### 6.3. Redis Cache Differs from HTTP Caching

**ETag/`If-None-Match`** and **`Cache-Control`** are client/proxy contracts, distinct from internal Redis caches. For personal responses, use **`private`/`no-store` or revalidation** per threat model. **`304 Not Modified`** must evaluate validators against the authoritative representation—never serve 304 from stale Redis when the source record changed. Cache keys must never omit tenant or authorization scope just to boost hit rates.

## 7. Search Index: A Query Projection, Not the Final Authorization Gate

A document in Elasticsearch/OpenSearch or an equivalent engine may look like:

~~~json
{
  "orderId": "11111111-1111-4111-8111-111111111111",
  "tenantId": "22222222-2222-4222-8222-222222222222",
  "status": "PAID",
  "totalMinorUnit": 125000,
  "sourceVersion": 8,
  "updatedAt": "2026-11-18T09:00:00Z"
}
~~~

Indexing policy:

1. **Index only committed changes** via outbox/CDC or an equivalent mechanism.
2. Use a **stable document ID** derived from the aggregate ID; if IDs are unique only within a tenant, include `tenantId` in the key.
3. Enforce **version ordering / external versioning / CAS** in the search engine so v8 events never overwrite v9 documents.
4. Handle **deletes/tombstones**, including late events arriving after deletion.
5. Retry 429/5xx with backoff, monitor **indexing lag**, handle mapping/schema errors, and support index rebuilds.

**Search is not the final authorization layer.** The index may lag behind permission revocations or deletions; filter by trusted tenant identity and re-verify permissions when reading details from the authoritative DB. If search results themselves display sensitive fields, apply stricter privacy rules (e.g., DB re-verification before returning) instead of relying solely on a lagging index. Search results can temporarily omit a newly updated order; **`GET /api/orders/{id}`** from the primary remains the authoritative lookup for critical actions.

### 7.1. Rebuilding Indices Must Not Drop Updates During Backfill

~~~text
1. Create new index with vN+1 schema/mapping, not yet serving traffic.
2. Record source/CDC/outbox checkpoint.
3. Backfill DB snapshot into new index, including sourceVersion.
4. Replay changes occurring during backfill using version/tombstone checks.
5. Verify document counts, freshness, tenant scoping, mappings, and search quality.
6. Switch search alias using engine atomic alias swap.
7. Retain catch-up/rollback capability before deleting the old index.
~~~

If you simply scan the DB and swap the alias, an order updated mid-scan can **vanish from the index or revert to an older version**. Record snapshot/CDC offsets and maintain sufficient log retention for replay. **Matching document counts do not prove field values or authorization flags match.**

### 7.2. REST Contracts for Eventual Search

Do not implicitly promise that **`GET /api/orders?status=PAID`** always matches **`GET /api/orders/{id}`**. When UX needs read-your-writes, navigate directly to the committed resource, wait boundedly for a projection watermark/version, or query the DB directly for that view. Metadata like **`asOf`** or a watermark helps the UI display "syncing" when accurately defined and free of cross-tenant leakage.

Cursor pagination over a mutating index can return duplicate or skipped documents; when stable snapshot pagination is required, use snapshots/PIT/`search_after` or equivalent contracts rather than raw `OFFSET` over shifting results.

## 8. External Systems: Sending a Request and Business Completion Are Two States

An invoicing partner receives **`POST /invoices`** when an order becomes `PAID`. Distinguish:

| Scenario | What May Have Happened | Handling |
| --- | --- | --- |
| HTTP timeout, no response received | Partner **may already have created the invoice** | Keep idempotency key, query status; never blindly retry with a new key |
| Partner returns **202 Accepted** | Request accepted, not yet finished | Track via job/monitor, callback, or polling per contract |
| Partner returns **201**, ACK lost | Remote side effect already occurred | Stable partner deduplication and reconciliation |

An outbox preserves **the intent to send**, not proof of remote business completion. Integration workers should persist durable states like **`PENDING`, `IN_FLIGHT`, `ACKNOWLEDGED`, `SUCCEEDED`, `FAILED_RETRYABLE`, `NEEDS_REVIEW`**. A partner `202` maps to `ACKNOWLEDGED`, **never directly to `SUCCEEDED`**.

### 8.1. Outbound POST with a Stable Idempotency Key

~~~http
POST /invoices HTTP/1.1
Host: billing.partner.example
Authorization: Bearer <partner-access-token>
Content-Type: application/json
Accept: application/json, application/problem+json
Idempotency-Key: order-11111111-paid-v8
X-Request-ID: c9c158a0-52b5-4e7b-9d17-4dfa8e80c644

{
  "orderId": "11111111-1111-4111-8111-111111111111",
  "amountMinorUnit": 125000
}
~~~

**Keep the key stable for the same logical command** across retries, namespaced by provider/tenant/operation as needed. The partner must enforce key contracts, retention, and payload-mismatch rejection; merely sending **`Idempotency-Key` guarantees nothing** if they ignore it. Never mint a new key per retry. Never forward end-user access tokens to partner services with a different audience.

### 8.2. Inbound Webhooks: Authenticate Before Enqueuing to Inbox

Result webhooks require:

1. **TLS and signature/HMAC** using an agreed algorithm and secret over **raw body bytes**, timestamp, and nonce. Never compute signatures after parsing and re-serializing JSON.
2. Replay protection via **time windows** and unique provider/event IDs; old event signatures remain valid without timestamp checks. Use constant-time comparison when verifying signatures manually.
3. **Durably persist to inbox/event store before ACKing 2xx** when processing asynchronously; a separate worker updates integration and order state via state-machine transactions.
4. Cross-check tenant, order, and amount against stored integration requests—**never blindly trust** payload IDs even with a valid signature.

**Webhook 2xx normally acknowledges receipt only**, not downstream processing success. Invalid signatures → 401/403; malformed payloads → 400; transient infrastructure failures → 5xx so the provider retries per policy. Verify which status codes the provider actually retries, their signing format, and event-ID retention.

### 8.3. Credential Boundaries and SSRF

Call **allowlisted base URLs only**, validate HTTPS/TLS, restrict redirects, and never forward user bearer tokens. Use dedicated service credentials with narrow audience/scope, timeouts/circuit breakers, rate limits, and secret rotation. Keep payment details, tokens, and sensitive raw webhook bodies out of logs and uncontrolled DLQs.

## 9. HTTP Contract: API Commit vs Projection Freshness

A client reads order version 7 and updates it to `PAID`, using preconditions to prevent overwriting concurrent updates:

~~~http
PATCH /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json, application/problem+json
If-Match: "order-v7"

{"status":"PAID"}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v8"
Cache-Control: private, no-store

{
  "id":"11111111-1111-4111-8111-111111111111",
  "status":"PAID",
  "version":8
}
~~~

This shows an **illustrative request/response pair sequentially**, not a single HTTP message. The API returns **200 after the DB + outbox transaction commits**, without waiting for search or the partner. The ETag is a **server-controlled strong validator**; in production it must represent actual representation/variant state rather than an arbitrary column if representations can vary independently. The controller parses `If-Match` per contract and maps it to **`expectedVersion`** before calling the service.

| Situation | Status / Behavior |
| --- | --- |
| Valid PATCH, DB + outbox committed | **200** with new representation/ETag or **204** without body per contract |
| `If-Match` mismatches current version | **412 Precondition Failed**; no DB/outbox changes |
| Mandatory `If-Match` omitted | **428 Precondition Required** may be used |
| Order missing or hidden | **404** per authorization policy; never leak another tenant's order via 412 |
| Unauthenticated / unauthorized | **401/403**; check authorization before returning private details |
| Invalid business state transition | **409 Conflict** or **422** per business contract |
| DB commit failed | Appropriate **5xx**; never return 200 after sending a prior message |
| Only search or partner lagging after DB commit | Order remains **committed**; track projection separately |

**202 Accepted** applies when **the command itself** was queued and has not yet executed. If using that model, return a monitor resource:

~~~http
HTTP/1.1 202 Accepted
Location: /api/operations/op-7f3d
Retry-After: 3
Content-Type: application/json

{"operationId":"op-7f3d","status":"PENDING"}
~~~

Do not confuse an **uncommitted operation** with a **committed order whose search index hasn't updated yet**. A status endpoint can surface partner integration state without altering the authoritative result of `GET /orders/{id}`. When read-your-writes is required, route post-PATCH GETs to the primary or a source meeting the required version watermark rather than reading lagging caches or replicas by default.

## 10. Reconciliation and Replay: Planning for Lost Events and Projection Drift

Outboxes, retries, and idempotent consumers reduce failures, yet **schema mismatches, manual DB edits, consumer bugs, short retention, or unexpected partner behavior** still occur. Implement **reconciliation** independently of message ACKs.

### 10.1. Internal Reconciliation

A periodic job:

1. Scope by tenant, aggregate/time window, or checkpoint; read **authoritative DB version and state**.
2. Compare against **`lastAppliedVersion`** in search/projections or publish/integration status records.
3. If the projection lags while events still exist, **replay idempotently** from the checkpoint; if events expired or schemas changed, **rebuild snapshots + catch up**.
4. For deleted resources, check **tombstones**; never let old replays resurrect deleted data.
5. Record reconciliation outcomes, retry schedules, operators, and repair evidence. Rate-limit jobs to avoid overloading primary systems.

**Do not compare row counts alone.** Both sides can have 1,000 orders yet disagree on statuses, versions, or tenants. Compare controlled checksums/schema hashes, spot-check details, and verify `aggregateVersion` as budget allows. For eventual search, trigger drift alerts only after a defined **grace window** so normal indexing lag does not cause false alarms.

### 10.2. Partner Reconciliation

When an invoice POST times out, the worker does not know whether the partner created it. Look it up by **external request ID / idempotency key** or partner query API, update local integration state from verifiable evidence, and only then decide between retry and compensation. If the partner lacks lookup or deduplication, escalate to manual handling, cap attempts, and avoid blindly creating a duplicate charge or invoice.

**Compensation** is not necessarily a technical rollback: an issued invoice may require a **credit note** or reversing business entry rather than deleting a DB row. That belongs to domain rules and partner contracts; an outbox does not implement a Saga automatically.

### 10.3. DLQs Are Not "Safe Trash Bins"

An event failing due to schema mismatch or invalid input must not hot-retry forever. Move it to **quarantine/DLQ** with redacted errors, correlation ID, tenant scope, and failure reason. Maintain a workflow to triage, fix the schema/bug, **replay**, and confirm projections afterward. Restrict read access to DLQs since payloads may be sensitive, enforce retention, and never log secrets.

## 11. SLOs, Telemetry, and Operational Safety

| Metric | Measurement / Question |
| --- | --- |
| **Outbox oldest unprocessed age** | How long has the oldest unpublished event been waiting? |
| **Broker/consumer lag** | How many events / how much time behind the checkpoint is the consumer? |
| **Projection apply latency p95/p99** | How long from DB commit until search/cache reflects the update? |
| **Stale read rate** | What share of reconciliation samples return older versions than source? |
| **Duplicate/stale event count** | Are unusual retries or out-of-order deliveries occurring? |
| **DLQ depth / retry exhaustion** | Which events require human intervention? |
| **External pending age / success rate** | How long have partner-ACKed integrations remained short of `SUCCEEDED`? |
| **Reconciliation drift** | How many orders show mismatched version/state past the grace window? |

Connect logs and traces across **`request ID → transaction/orderId → outbox eventId → broker messageId → consumer action → partner request ID`**. Never put **`orderId`, `eventId`, tokens, or emails** into high-cardinality metric labels; keep them in access-controlled traces/logs with proper retention. Alert on SLO breaches and backlog age, not just error counts: 0 failures can still accompany a stalled consumer whose lag grows unboundedly.

**Recommended incident response sequence:** pause the buggy consumer causing bad side effects, preserve outbox/offsets, identify the authoritative commit point and versions, fix root cause, replay with idempotency and version guards, reconcile, and record outcomes. Never reset offsets and replay blindly to partners before verifying idempotency.

## 12. Testing Failure Windows, Not Just Happy Paths

| ID | Scenario | What to Prove |
| --- | --- | --- |
| T01 | Order update succeeds | **Order + outbox commit in same transaction**; version increments once |
| T02 | Outbox INSERT fails after UPDATE | **Full transaction rollback**; no updated order without outbox |
| T03 | DB commits, publisher dies before broker send | Outbox stays pending; replacement worker publishes it |
| T04 | Broker ACKs, worker dies before `markPublished` | Event redelivered, consumer **never applies side effect twice** |
| T05 | Consumer receives v9, v8, v8, v7 | Projection never regresses below v9 |
| T06 | Deleted v10, then late Update v9 arrives | Tombstone/high-watermark prevents resurrection |
| T07 | Cache miss v7, commit v8 + invalidate, v7 refill | CAS/version/TTL policy prevents or bounds staleness per contract |
| T08 | Search index down/429 while broker accepts | Retry/backoff, DLQ, backfill; core API unaffected by search |
| T09 | Reindex runs alongside concurrent updates | Snapshot + replay neither drops nor overwrites newer versions |
| T10 | Partner times out after committing invoice | Retry with same key or reconcile; never creates two invoices |
| T11 | Forged/replayed/cross-tenant webhook | Rejected/deduplicated; order untouched |
| T12 | Client sends stale `If-Match` | **412** and no outbox event emitted |
| T13 | Same order, two tenants/actors with different roles | Cache/search/GET never leaks unauthorized data or status |

### 12.1. Integration Test for Atomic Update + Outbox

Using **Spring Boot**, **`JdbcTemplate`**, and an isolated test DB (e.g., PostgreSQL via Testcontainers) with real repositories configured:

~~~java
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class OrderOutboxIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired OrderStatusService service;

    @Test
    void updateAndOutboxArePersistedTogether() {
        UUID id = UUID.randomUUID();
        UUID tenant = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO orders(id, tenant_id, status, version)
            VALUES (?, ?, 'CREATED', 7)
            """, id, tenant);

        var result = service.changeStatus(tenant, id, 7, "PAID");
        Long version = jdbc.queryForObject(
                "SELECT version FROM orders WHERE id = ?",
                Long.class, id);
        Integer events = jdbc.queryForObject("""
                SELECT COUNT(*) FROM order_outbox
                 WHERE aggregate_id = ? AND aggregate_version = 8
                """, Integer.class, id);

        assertEquals(8L, result.version());
        assertEquals(8L, version.longValue());
        assertEquals(1, events.intValue());
    }
}
~~~

This is a **sample test**: configure the datasource/transaction manager, an `OutboxRepository` writing inside the same transaction, isolated DB fixtures, and suite cleanup. This checks the success path; **T02 must actively force an outbox INSERT failure and assert the UPDATE rolled back**, T04/T05 must inject duplicates and out-of-order events, and partner tests need a controllable fake server simulating ACKs and timeouts. Do not wrap the whole test in a test-level rollback transaction when proving **real commits and post-commit publishing**.

### 12.2. HTTP and Security Contract Tests

With **MockMvc or WebTestClient**, test **PATCH + `If-Match` → 200/412**, response ETag, JSON/Problem Details, tenant authorization, and that the service runs only when permitted. In end-to-end integration tests, test **direct GET** separately from **search GET** to verify freshness contracts. Use fake brokers/partners capable of duplicates, reordering, delays, and timeouts; unit-testing a mapper alone **never proves eventual consistency**.

## 13. Exercise: Order Is PAID Yet Search Still Shows CREATED

**Scenario:** The DB committed order v8 `PAID` at 10:00; outbox holds event e8. Redis still holds v7; the search index shows v7. The broker delivers e8 twice and then delivers e7 late. A partner invoice creation call timed out, though the partner dashboard shows an invoice already exists for `externalRequestId` e8.

**Tasks:** (1) When should PATCH return 200 vs 202? (2) How do you ensure DB commit never loses e8? (3) How do consumers/search handle the sequence e8, e8, e7? (4) Name one race that reverts the cache to v7 after invalidation and how to prevent it. (5) Should you POST the invoice again with a new key? (6) Propose five monitoring metrics and four failure tests. (7) When should you fix the index with reindex + CDC replay instead of patching one document manually?

**Solution Outline:** PATCH returns **200/204 once DB+outbox commit**; 202 only when merely queuing an async command. Write the outbox in the same transaction and retry publishing post-commit. Search applies **v8**, ignores duplicate e8 and stale e7, and tracks tombstones/versions for deletes. Cache-aside can refill v7 after invalidation; prevent with version/CAS, verified read-through, or contract-aligned TTLs. **Never create a second invoice with a new key**; reconcile using the original `externalRequestId`/idempotency key and update status. Monitor outbox age, consumer lag, search apply latency, cache stale rate, and integration pending age/DLQ. Reindex + replay on widespread drift or mapping changes rather than ad-hoc manual patches lacking history.

## 14. Release Checklist

- [ ] Defined **source of truth** and distinct freshness contracts for direct GETs, caches, search, and external systems.
- [ ] DB + outbox commit **in the same transaction**; zero broker or HTTP calls inside DB transactions.
- [ ] Publisher enforces leases, ACKs, retries, backoff, DLQs, and retention; consumers tolerate duplicates.
- [ ] Events include **`eventId`, `aggregateId`, `tenantId`, `aggregateVersion`, `schemaVersion`** and minimal necessary payload.
- [ ] Consumers enforce monotonic versions, handle snapshots vs deltas, and respect **tombstones/deletions**.
- [ ] Cache keys, TTLs, and permissions are safe, handling stale refills and HTTP validators properly.
- [ ] Search indices use stable IDs, version ordering, snapshot + CDC-replay rebuilds, and tenant scoping.
- [ ] Partner integrations use stable idempotency keys, integration states, webhook verification, and reconciliation.
- [ ] PATCH/POST return statuses reflecting **business commits**, not conflated with projection lag.
- [ ] Measure outbox age, projection lag, external pending age, and drift; drill crash/replay recovery.
- [ ] Test duplicates, out-of-order events, stale caches, deletes, partner timeouts, rollbacks, and cross-tenant isolation.

**Conclusion:** Business consistency across caches, search, and external systems does not come from "calling update in all four places." Resilient design starts with a clear **source of truth and transaction boundary**, records an outbox on commit, emits retryable events, builds **idempotent consumers with version guards**, applies appropriate freshness rules to caches and search, uses idempotency and reconciliation with partners, and tests every failure window. REST APIs must state accurately **what has committed** and **what is still converging**.

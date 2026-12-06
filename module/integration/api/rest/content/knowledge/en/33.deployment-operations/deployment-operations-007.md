# State That Must Be Persisted When Scaling Across Multiple Processes

A REST API that runs smoothly on one Java process can break when scaling from one to multiple replicas. The first request hits replica A, creates an order, and responds. The next request lands on replica B and cannot find data stored in A's `ConcurrentHashMap`. If A restarts right after accepting an in-memory job, that work vanishes. If a client retries a `POST` after a dropped connection, two replicas may create two separate orders.

This is not simply "the load balancer picked the wrong server". The deeper question is **which state must survive restarts, be shared across replicas, and maintain strong enough consistency to protect business invariants**.

In the **INTEGRATION_API_REST** module, contracts for resources, URIs, methods, HTTP status codes, idempotency, caching, authentication, and authorization let clients interact reliably with the API. This lesson belongs to the **Deployment and Operations** chapter and connects those contracts to multi-process reality using Java/Spring Boot, databases, Redis, durable queues, and rollout strategies.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **ephemeral local state**, **shared regenerable state**, **mandatory durable state**, and **time-bounded coordination state**.
2. Explain why HTTP-level "stateless" REST still requires databases, outboxes, idempotency stores, or shared session stores.
3. Design order creation, post-timeout retries, sessions, and async jobs to behave accurately across different replicas.
4. Use transactions, unique constraints, atomic updates, and outboxes to protect data under concurrent writes across processes.
5. Select appropriate storage—relational databases, Redis, object storage, brokers—specifying durability, TTL, consistency, and recovery.
6. Build multi-replica tests with mid-flight kills/restarts; prepare rollouts, backup/restore, observability, and shared-data security.

**Rule:** if a process is killed immediately after reporting a point of success, every piece of state required to honor that promise must survive and remain accessible to replacement processes.

## 2. Two Replicas, One API, One Contract

Suppose two Spring Boot instances sit behind a gateway:

~~~mermaid
flowchart TB
    C["Java client / Browser"] --> G["Gateway / Load balancer"]
    G --> A["Orders API · Replica A"]
    G --> B["Orders API · Replica B"]
    A --> DB[("Shared relational database")]
    B --> DB
    A --> R[("Shared Redis if needed")]
    B --> R
    DB --> O[("Outbox / durable jobs")]
    O --> W["Worker replicas"]
    W --> X["Payment / Email provider"]
~~~

Common failure sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Replica A
    participant B as Replica B
    participant D as Shared DB
    C->>G: POST /orders + Idempotency-Key: req-42
    G->>A: First request
    A->>D: BEGIN; write order + key; COMMIT
    D-->>A: COMMIT succeeds
    A--xC: 201 response lost / client timeout
    Note over A: Replica A may restart
    C->>G: Retry with same key and payload
    G->>B: Select replica B
    B->>D: Read committed key/order
    D-->>B: First request outcome
    B-->>C: Replay matching outcome, no second order
~~~

If A wrote the idempotency key only to a local `HashMap`, B has no way to know the transaction completed. When the business operation and idempotency record commit **in the same transaction** to a shared database, B sees the committed outcome even if A disappears.

A shared database lets both replicas **see committed state**, yet does not automatically prevent race conditions. If both read inventory and then update without locking or an atomic condition, the shared database can still oversell stock. **Shared storage**, **durability**, and **consistency under contention** are three distinct requirements.

## 3. Four Questions to Classify State

For every variable, record, file, or message, ask:

1. **Can it be lost?** If the process dies, can it be rebuilt from another source without violating the contract?
2. **Who needs to see it?** Only the current request, one replica, every replica, background workers, or an external system?
3. **How fresh/strict must it be?** Is a few seconds of stale reads acceptable, or are immediate uniqueness/atomicity required?
4. **How long does it live?** Milliseconds, a user session, until job completion, or per retention rules?

| State | Usually droppable? | Must be shared? | Suitable store | Design requirements |
| --- | --- | --- | --- | --- |
| Per-request temporary variables | Yes if request retries safely | No | Request stack/heap | Discard after response |
| Jackson metadata, connection pools | Regenerable | No | Per-replica memory | Resource caps, warm-up |
| Public product catalog cache | Yes if primary source remains | Optional | Local cache or Redis | TTL, invalidation, stale bounds |
| Orders, balances, stock, ownership | **No** | **Yes** | Transactional database | Constraints, transactions, backups |
| Write operation idempotency records | No within promised retry window | Yes | Database/durable atomic store | Unique key, fingerprint, outcome, TTL |
| Stateful auth sessions | Depends on session policy | Yes across replicas | Shared session store | TTL, revocation, HA, cookies |
| Self-contained JWT access tokens | No per-token store needed to verify | All replicas share trust config | Client token; managed keys/JWKS | Issuer, audience, expiry, rotation |
| Refresh tokens/revocation state | Usually persisted for lifetime | Yes | Durable database/store | Atomic rotation, replay detection |
| Accepted promised jobs | **No** | Any worker may pick up | DB job table / durable broker | Claim/lease, retries, idempotency |
| Post-commit events to publish | **No** | Yes | Outbox inside DB transaction | Publish retries, consumer dedup |
| Active WebSocket/TCP sockets | Cannot survive restart as live socket | Not as a live socket | Connection-owning replica memory | Reconnect, resubscribe, shared pub/sub |
| Progress readable after restart | Must not be lost if promised durable | Yes | Database/object storage | Versioning, status, access control |
| Ephemeral rate-limit counters | Depends on risk/policy | Typically | Atomic Redis + TTL / gateway quota | Precision bounds, clock, TTL |
| Coordination locks/leases | Can expire and be reissued | Yes | DB/Redis/coordinator | Fencing, renewal, failover |
| Metric gauges, log buffers | Regenerable or exported | No | Per-replica collector | Never act as business source of truth |

There is no blanket answer like "put everything in Redis" or "put everything in SQL". Every system needs a clear **source of truth** per state type matching its guarantees.

## 4. Stateless REST Does Not Mean Zero State

**Stateless requests** in REST mean each request carries enough context for the server to understand and process it, rather than relying on untransmitted conversational state between requests. It does **not** forbid storing resources in databases or maintaining intentionally designed security state.

~~~http
GET /api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Any replica verifies the token, checks permissions, and reads the `order` from the database. The order is **durable resource state**, while authentication travels with every request. Replica B needs no local `CurrentConversation` object from A to know what the user is doing.

In session-cookie applications, the HTTP request carries a session ID while session data lives in a **shared server-side session store**. This is a valid architecture provided session TTLs, cookie security, and multi-replica access are in place. Never assume calling something a "REST API" makes disabling CSRF safe when browsers automatically attach auth cookies.

### 4.1. Sticky Sessions Are Not Durability

A load balancer may attempt to route a client consistently to replica A (session affinity). That merely **reduces how often** requests switch replicas; it does not protect against A crashing/restarting, rolling deployments, autoscaling scale-in, multi-zone failovers, or clients changing network paths. Sticky sessions can improve cache locality, but **never turn Java fields, local disks, or in-memory sessions into durable shared state**.

## 5. Business State That Must Be Durably Persisted

### 5.1. Resources and Constraints in a Database

For `POST /api/v1/orders`, long-lived state typically covers orders, line items, tenants, customers, stock reservations, idempotency records over the retry window, outbox events where needed, and business audits. Records need stable identifiers, constraints, and migrations. `synchronized` in one JVM cannot replace database unique constraints.

PostgreSQL example:

~~~sql
CREATE TABLE inventory (
    tenant_id VARCHAR(64) NOT NULL,
    sku_id UUID NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, sku_id)
);

CREATE TABLE purchase_order (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    customer_id VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL,
    sku_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE api_idempotency (
    tenant_id VARCHAR(64) NOT NULL,
    caller_id VARCHAR(128) NOT NULL,
    operation VARCHAR(128) NOT NULL,
    idem_key VARCHAR(200) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    state VARCHAR(32) NOT NULL,
    order_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, caller_id, operation, idem_key)
);
~~~

This is a simplified schema; production needs foreign keys, indexes for lookup/cleanup, status constraints, and retention policies. `expires_at` **does not auto-delete rows** in PostgreSQL; add a safe cleanup job. `request_hash` should represent a canonicalized payload per contract (do not hash raw JSON ignoring key order/formatting); avoid storing sensitive request bodies just for dedup when a hash suffices.

### 5.2. Concurrent Writers Across Replicas Need Atomic Updates

Suppose one unit of stock remains; A and B concurrently try to reserve one unit. This Java code has a race condition:

~~~java
Inventory stock = repository.findBySkuId(skuId).orElseThrow();
if (stock.getAvailable() > 0) {
    stock.setAvailable(stock.getAvailable() - 1);
    repository.save(stock);
}
~~~

Both transactions can read `available=1` before either writes. Replace with an atomic conditional database update:

~~~sql
UPDATE inventory
   SET available = available - :quantity
 WHERE tenant_id = :tenantId
   AND sku_id = :skuId
   AND available >= :quantity;
~~~

Check the **updated row count**: one row means reservation succeeded; zero rows means not found, wrong tenant, or insufficient stock. With positive quantities, constraints and atomic predicates prevent negative stock even across competing processes. Pick isolation/locking suited to your real database; multi-row invariants may need `@Version`, row locks, or stricter isolation levels.

### 5.3. @Transactional Does Not Span Across Services

In Spring Boot, `@Transactional` covers operations enlisted with the same transaction manager/database. It does not automatically roll back emails, HTTP charges, or external message brokers:

~~~java
@Transactional
public OrderReceipt placeOrder(CreateOrder command) {
    // Atomic inventory update in database.
    // INSERT order in same transaction.
    // INSERT outbox event in same transaction.
    // Return so Spring proxy commits before controller emits HTTP.
}
~~~

Invoke transactional methods through the Spring proxy rather than self-invocation; `save/flush` differs from `commit`. Keep transactions short, never waiting on slow providers while holding connections/locks. When workflows span services, define durable workflows with intermediate states and compensating/idempotent actions.

## 6. Idempotency Must Work Across Replicas

A classic mistake:

~~~java
// WRONG: exists only in one JVM and disappears on restart.
private final Set<String> seenKeys =
    ConcurrentHashMap.newKeySet();

boolean firstTime(String key) {
    return seenKeys.add(key);
}
~~~

Two replicas maintain two independent sets. Even inside one JVM, `seenKeys.add` and order persistence are not atomic. If the key is added and the process crashes before commit, retries get falsely rejected; if the DB commits and the response drops, retrying against B creates a second order.

A sound design specifies:

1. **Namespace:** `tenantId + callerId + operation + Idempotency-Key`, preventing callers from hijacking another's keys.
2. **Fingerprint:** same key with different payload/action is rejected (typically `409 Conflict` per contract).
3. **Atomic commit:** business resource and idempotency record commit atomically, or via a durable state machine with recovery.
4. **Concurrent duplicates:** only one request executes the business work; concurrent peers wait/read outcome/fail cleanly.
5. **Result replay:** replay the corresponding outcome without confusing "key seen" with "succeeded".
6. **TTL/retention:** retain at least for the promised retry window; define behavior after key expiry.

### 6.1. Idempotent Transaction Example with PostgreSQL

Assume `tenantId` and `callerId` are authenticated, `quantity > 0` is validated, and writes target **one PostgreSQL database**. Helper `fingerprints.sha256Canonical(command)` produces a stable hex hash of the canonical payload.

~~~java
@Service
public class CreateOrderService {
    private final JdbcTemplate jdbc;
    private final Fingerprints fingerprints;

    public CreateOrderService(JdbcTemplate jdbc, Fingerprints fingerprints) {
        this.jdbc = jdbc;
        this.fingerprints = fingerprints;
    }

    @Transactional
    public OrderResult create(
            String tenantId, String callerId, String key,
            CreateOrder command) {
        String operation = "POST:/api/v1/orders";
        String hash = fingerprints.sha256Canonical(command);

        int acquired = jdbc.update("""
            INSERT INTO api_idempotency
              (tenant_id, caller_id, operation, idem_key,
               request_hash, state, expires_at)
            VALUES (?, ?, ?, ?, ?, 'PROCESSING',
                    now() + interval '24 hours')
            ON CONFLICT
              (tenant_id, caller_id, operation, idem_key)
            DO NOTHING
            """,
            tenantId, callerId, operation, key, hash);

        if (acquired == 0) {
            ExistingResult old = jdbc.queryForObject("""
                SELECT request_hash, state, order_id
                  FROM api_idempotency
                 WHERE tenant_id = ? AND caller_id = ?
                   AND operation = ? AND idem_key = ?
                 FOR UPDATE
                """,
                (rs, row) -> new ExistingResult(
                    rs.getString("request_hash"),
                    rs.getString("state"),
                    (UUID) rs.getObject("order_id")),
                tenantId, callerId, operation, key);

            if (old == null || !old.requestHash().equals(hash)) {
                throw new IdempotencyConflictException();
            }
            if (!"SUCCEEDED".equals(old.state())) {
                throw new RequestStillProcessingException();
            }
            return new OrderResult(old.orderId(), true);
        }

        int reserved = jdbc.update("""
            UPDATE inventory
               SET available = available - ?
             WHERE tenant_id = ? AND sku_id = ?
               AND available >= ?
            """,
            command.quantity(), tenantId,
            command.skuId(), command.quantity());
        if (reserved != 1) {
            throw new InsufficientStockException();
        }

        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO purchase_order
              (id, tenant_id, customer_id, status, sku_id, quantity)
            VALUES (?, ?, ?, 'PENDING', ?, ?)
            """,
            id, tenantId, callerId,
            command.skuId(), command.quantity());
        jdbc.update("""
            UPDATE api_idempotency
               SET state = 'SUCCEEDED', order_id = ?
             WHERE tenant_id = ? AND caller_id = ?
               AND operation = ? AND idem_key = ?
            """,
            id, tenantId, callerId, operation, key);
        return new OrderResult(id, false);
    }
}

public record CreateOrder(UUID skuId, int quantity) {}
public record OrderResult(UUID orderId, boolean replayed) {}
public record ExistingResult(String requestHash,
                             String state, UUID orderId) {}
~~~

`Fingerprints` and the exceptions are illustrative placeholders. Imports (`JdbcTemplate`, `@Transactional`, `UUID`) and Spring configuration are required. The SQL is **PostgreSQL-specific**, not portable verbatim to every database. One transaction inserts `PROCESSING` and updates to `SUCCEEDED` **before commit**, so if the process crashes mid-flight, reservation, order, and idempotency row all roll back. Concurrent requests with the same unique key wait on the unique index until the first commits or rolls back; add DB/HTTP timeouts and concurrency integration tests.

After commit, retries read `SUCCEEDED` and return the existing ID. If the contract requires replaying the **exact HTTP status/headers/body**, store or reconstruct versioned responses. If the first request committed and response serialization failed, the client can still retry safely.

**Example limitations:** omits exhaustive error/constraint handling, TTL cleanup, response snapshots, payments, and outboxes. For workflows spanning **multiple transactions**, a committed `PROCESSING` row can linger: add leases/heartbeats/recovery and a job state machine rather than relying solely on the transaction above.

### 6.2. Can Redis Be Used for Idempotency?

Redis provides atomic primitives like `SET key value NX EX ...`, scripts, and TTLs, suitable for short locks or expiring result caches. Yet if Redis evicts keys or loses data **while the order already committed in SQL**, retries can duplicate side effects. Whenever an API promises deduplication over a window, **the idempotency store's durability and consistency must match that guarantee**.

Redis with AOF/RDB, replicas, and failover still carries data-loss windows depending on configuration, eviction, and write acknowledgments. A Redis cluster **does not participate automatically in atomic transactions with PostgreSQL**. If using Redis as a fast write-aside cache, maintain business uniqueness/dedup at the primary data source or a tested recovery workflow.

## 7. Sessions, JWTs, and Authentication State

### 7.1. Server-Side Sessions Must Be Shared Across Replicas

If a `JSESSIONID` cookie points to a session held in A's memory, requests hitting B appear unauthenticated. Options:

- **Spring Session** backed by Redis lets multiple replicas read the same session, though TTL, HA/persistence, networking, and data protection must be evaluated.
- JDBC-backed sessions when different durability/consistency guarantees are desired and query cost is acceptable.
- Self-contained JWT access tokens when appropriate; any replica verifies signature/issuer/audience/expiry, though refresh/revocation may still need shared state.

Conceptual example:

~~~yaml
# Exact properties/auto-configuration depend on Spring Boot/Spring Session versions.
spring:
  data:
    redis:
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
  session:
    timeout: 30m
~~~

Declare the corresponding Spring Session Data Redis dependency and run **two-process integration tests** against the shared store. Configuring Redis connection settings alone does not prove Spring Session is active. Protect connections/ACLs/namespaces, enforce session TTLs, rotation, and proper `Secure`, `HttpOnly`, and `SameSite` cookie flags; cookie-authenticated write APIs still require CSRF protection.

### 7.2. JWTs Do Not Eliminate All State

Any replica can verify JWTs when instances share issuer/JWKS and trust policies. Immediate logout, refresh-token rotation, token reuse detection, or account revocation still often require shared state. Use short-lived access tokens with revocation at the refresh layer or a shared revocation store. Never generate a fresh random JWT signing secret on each replica expecting tokens to validate across instances. Key rotation requires an overlap window, `kid`, JWKS, and old/new rollback plans.

## 8. Asynchronous Jobs, Outboxes, and HTTP 202

Code prone to losing work:

~~~java
@PostMapping("/api/v1/reports")
ResponseEntity<Void> generateReport(@RequestBody ReportRequest request) {
    executor.execute(() -> reportService.generate(request));
    return ResponseEntity.accepted().build();
}
~~~

This merely submits a task to a local executor. If A terminates after returning `202 Accepted` before the task runs, the job disappears; if the process dies mid-task, partial output remains. B has no record to report status.

### 8.1. 202 Requires Durably Persisted Job State

Better design:

~~~http
POST /api/v1/reports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: "report-req-42"
Content-Type: application/json

{"period":"2026-10","format":"csv"}

HTTP/1.1 202 Accepted
Location: /api/v1/report-jobs/52a1e9d0-4397-4885-912f-6604c9ce01b2
Cache-Control: no-store

{"jobId":"52a1e9d0-4397-4885-912f-6604c9ce01b2","status":"QUEUED"}
~~~

Once the job/transaction commits, any replica can serve:

~~~http
GET /api/v1/report-jobs/52a1e9d0-4397-4885-912f-6604c9ce01b2 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json

{"jobId":"52a1e9d0-4397-4885-912f-6604c9ce01b2","status":"RUNNING"}
~~~

Verify principal/tenant on both the job and any downloadable artifact. `202` means **accepted for processing**, not completed. If the durable job fails to commit, return an error—never return a false `202`.

### 8.2. Claim/Lease When Multiple Workers Poll a Queue

Two workers must never concurrently `SELECT` the same `READY` job before either updates it. Use PostgreSQL `FOR UPDATE SKIP LOCKED` in a short transaction to claim a job, set `lease_until`/`owner`, and commit. Execute long work outside the claim transaction. If a worker dies, its lease expires and the job is reclaimed.

**Leases do not equal exactly-once.** Worker A pauses, its lease expires, B claims and runs the job, and then A resumes: both can mutate the output. Side-effecting jobs need job-ID idempotency/deduplication or monotonically increasing **fencing tokens** verified by the target resource. Checking a Redis lock only at the start is insufficient for long-running work.

### 8.3. Transactional Outbox Protects Post-Commit Events

Avoid:

~~~java
orderRepository.save(order);
messageBroker.publish(new OrderCreated(order.id()));
// One side can succeed while the other fails.
~~~

Replace with:

~~~mermaid
flowchart LR
    H["POST /orders"] --> T["Single DB transaction"]
    T --> A["INSERT order"]
    T --> B["INSERT outbox event"]
    A --> C["COMMIT"]
    B --> C
    C --> W["Publisher worker"]
    W --> Q[("Durable broker")]
    Q --> U["Idempotent consumer"]
~~~

Business row and outbox row commit together. A worker then publishes and marks the row sent. If the worker crashes **after the broker receives the event but before marking sent**, it may republish; consumers must deduplicate. An outbox prevents losing **publish intent** once the DB commits, though it does not magically deliver exactly-once effects end-to-end.

With Kafka/RabbitMQ, understand broker acks, replication, retention, consumer offsets, and redelivery. A "durable queue" does not guarantee every message survives if publishers skip acks or failover settings allow data loss.

## 9. Uploads, Exports, and Object Storage

Never write customer files to container `/tmp`, return `/files/123`, and expect other replicas to read them. Local Pod disk is rarely shared durable storage; restarts, rescheduling, or node swaps erase files.

Upload design:

1. Receive `POST /api/v1/uploads` with authentication, authorization, validation, and size caps.
2. Stream blob to object storage or an appropriate durable store, verifying completion and checksums as needed.
3. Persist DB metadata (owner, tenant, object key, hash, size, scan status, retention).
4. Mark `READY` only after the object is written and passes required checks.
5. When clients download via any replica, enforce permissions and stream/proxy or issue short-lived signed URLs.
6. Run orphan-object cleanup and metadata reconciliation because DB and object stores typically **lack cross-store atomic transactions**.

Use the DB for metadata/workflow state and object storage for blobs. Avoid predictable or sensitive data in object keys; signed URLs act as time-limited credentials requiring HTTPS and redaction from logs and `Referer` headers.

## 10. Caches, Rate Limits, and Ephemeral Shared Locks

Not all state needs order-level durability. Cache example:

~~~java
@Cacheable(cacheNames = "catalog", key = "#skuId")
public CatalogItem findCatalogItem(UUID skuId) {
    return repository.findPublished(skuId);
}
~~~

Local caches on A and B can hold slightly different versions; when bounded staleness is acceptable, that is fine. For synchronized price updates, use versioning/TTLs/invalidation or properly designed shared caches. Redis alone does not clear all stale caches because CDNs, browsers, and HTTP clients can also cache responses.

### 10.1. Cache Keys Must Include Security Context

If `GET /api/v1/orders` varies by tenant, principal, scope, locale, or field permissions, keying solely on `"/api/v1/orders"` leaks data across tenants. Keys must include **every input affecting the representation**, paired with TTLs/invalidation. Never cache `Authorization`-bearing private responses as public assets unless contractually permitted; align `Cache-Control` and `Vary`.

### 10.2. Shared Rate Limits Are Not Business Ledgers

If each replica caps at 100 requests/min locally, 3 replicas allow roughly 300 requests/min. For cluster-wide quotas, use **shared atomic** token buckets/counters at the gateway, Redis, or quota service, with window TTLs and store-failure policies.

Abuse-prevention quotas may tolerate slight inaccuracy during failovers; **billed quotas or contractual limits** require durable records and reconciliation. Never treat an evictable Redis counter with a TTL as a billing ledger.

### 10.3. Locks Are Coordination Only

`synchronized`, `ReentrantLock`, and `Semaphore` coordinate within a single JVM. DB row locks, Redis leases, or coordinators coordinate across replicas, requiring namespaces, TTLs, renewals, network-partition recovery, and **fencing/idempotency/constraints** in case a paused holder resumes after losing its lease. When an atomic `UPDATE ... WHERE status='PENDING'` suffices, avoid building a separate distributed lock.

## 11. WebSocket/SSE: Live Connections Cannot Be Copied

A WebSocket connects to a specific replica; TCP sockets and in-memory subscriptions cannot simply be "moved" to B when A dies. Systems need:

1. Clients reconnecting with backoff, re-authenticating, and resubscribing.
2. Durable **event history/cursors** and resume support if events must not be missed.
3. Event fan-out to the connection-owning replica via shared pub/sub or an event bus rather than A's local session map.
4. Separation between ephemeral pub/sub and durable message logs; offline clients can miss ephemeral broadcasts.

SSE is similar: client `Last-Event-ID` does not magically give servers event history. Reliable resume requires an event log, cursors, and retention. Enforce tenant/room authorization on every subscription and event, even across a shared bus.

## 12. Safe Rolling Updates and Scale-In

As replica counts change, state must tolerate:

- **Rolling updates:** versions N and N+1 concurrently read/write schemas, sessions, and job/event payloads during transition.
- **Crashes/restarts:** local caches, threads/tasks, and sockets vanish; durable records remain processable.
- **Scale-in:** stop accepting new requests, finish active ones within budget, release or allow job leases to retry.
- **Zone failures:** shared DBs, brokers, and session stores also need HA/failover, not just the API tier.
- **Network partitions:** prevent split-brain multiple workers believing they are leader; protect invariants at the source of truth.

### 12.1. Readiness, Liveness, Startup, and Graceful Shutdown

- **Readiness:** can this Pod accept new requests? Endpoint/proxy updates take time, never instant.
- **Liveness:** does the app need restarting? Never fail liveness on transient DB blips causing mass restarts.
- **Startup:** allow sufficient boot/warm-up time before liveness intervenes.
- **Graceful shutdown:** stop accepting new work and let in-flight requests finish while handling job leases deliberately.

Spring Boot example:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health
~~~

30 seconds is illustrative; align with Kubernetes `terminationGracePeriodSeconds`, gateway timeouts, request durations, and worker leases. **Graceful shutdown does not make in-RAM tasks durable.** Protect management endpoints via network/auth; readiness UP does not guarantee zero queue backlog.

### 12.2. Compatible Schema Migrations While Two Versions Coexist

If N+1 changes `status`'s type and drops the old column before N stops, N breaks. Use **expand-and-contract**:

1. Expand schema while older code can still read/write.
2. Deploy code compatible with old/new shapes; if dual-writing, define one source of truth.
3. Run resumable, idempotent, measurable backfills.
4. Drop old columns only after zero old replicas/consumers remain and data is verified.

Apply the same discipline to **Redis session serialization**, outbox payloads, and broker message schemas. Avoid storing fragile Java-serialized objects sensitive to class versions when small versioned schemas/DTOs work better. Test rollbacks too, not just forward upgrades.

## 13. Security, Backups, and Retention for Shared State

| Concern | Operational question |
| --- | --- |
| Confidentiality | Do DB/Redis/blobs hold sessions, tokens, PII, financial data, or secrets? Encrypted at rest and in transit? |
| Access control | Which APIs/workers can read/write? Least privilege and per-service credentials? |
| Tenant isolation | Do keys, queries, and object/job lookups filter strictly by tenant/principal? |
| Retention/TTL | How long do idempotency records, sessions, files, and audits live, and who cleans them? |
| Backup/restore | Are RPO/RTO explicit? Have restores and encryption key recovery been tested? |
| Cross-store restore | Do DB, object store, outbox, and broker align post-restore? Is reconciliation needed? |
| Data minimization | Store raw sensitive requests/responses, or only hashes and resource pointers? |
| Incident response | Can sessions/refresh tokens be revoked or secrets rotated cluster-wide? |

**Backups do not replace HA.** Backups recover from data loss; HA keeps serving through node failures. **Replication does not replace backups**: accidental deletes or bad writes replicate immediately. Multi-replica Redis without adequate persistence/eviction guarantees is not a durable substitute for a transactional DB on mandatory financial/idempotency data.

For critical write state, **fail closed** when the invariant-protecting store is unavailable rather than accepting requests with unrecoverable outcomes. Degraded modes apply only where clear, safe guarantees hold.

## 14. Multi-Replica Observability

The goal is not merely knowing replica A is up, but verifying business promises remain intact when A vanishes:

| Signal | Meaning |
| --- | --- |
| HTTP request rate, p95/p99, 4xx/5xx per route | Anomalies after deploy/scale? |
| Idempotency new/replay/conflict/in-progress/DB lock timeouts | Retries duplicating or lock contention rising? |
| New orders, negative stock, unique violations | Business invariants broken? |
| Session lookup hits/misses/expiries/store errors | Logins/sessions dropping across replicas? |
| Jobs ready/in-flight/retried/dead/oldest age | Accepted 202s stalling or dropping? |
| Outbox unpublished count/age/publish retries | DB commits missing downstream events? |
| Broker lag/redeliveries/dedups | Side effects duplicated or delayed? |
| DB pool pending, SQL latency, transaction rollbacks | Shared storage bottlenecking scale? |
| Redis evictions/failovers/latency | Sessions/caches/quotas degraded? |
| Pod restarts/terminations/readiness | Incidents tied to rollouts/scale-in? |

Use route templates, bounded operations, status classes, and region/instance as metric labels; **never use idempotency keys, session IDs, user IDs, job IDs, or order IDs as metric labels**. IDs belong in governed, masked, access-controlled logs/traces; traces link HTTP/outbox/workers without turning them into a single distributed transaction.

### 14.1. SLOs for Jobs and Durability

With `202`, an SLO of "99.9% of requests accepted within 100 ms" does not measure **job completion**. Track time-to-completion, percentage of jobs succeeding before deadline, backlog age, post-restart recovery time, and cross-replica queryability. Periodically audit idempotency invariants via database checks rather than pushing every key into Prometheus.

## 15. Testing Two Replicas, Crashes, and Retries

Unit testing a `ConcurrentHashMap` proves nothing about scale-out. Run **at least two independent app processes/instances** against the same shared store and execute fault tests in an isolated environment.

| Scenario | How to execute | Expected evidence |
| --- | --- | --- |
| Create on A, read on B | POST A, GET B | Same resource, tenant/permissions enforced |
| Same key on A and B | Concurrent POSTs with same key/payload | One order, one stock reservation, proper replay |
| Same key, different payload | Existing key, changed quantity | Rejected, no new order written |
| A dies before commit | Kill A while transaction open | No partial order/inventory/key; retry on B safe |
| A commits, response lost | Drop response post-commit, retry on B | Original ID returned, zero second side effect |
| Different keys race for last unit | Two concurrent POSTs | Stock never negative, only one succeeds |
| A returns 202 then dies | Stop A after job commits | B/workers query and complete the job |
| Worker dies mid-job | Kill after claim, before ack | Lease/retry and idempotent side effect |
| Session across replicas | Log in on A, call B, log out | Session behaves per design |
| Session store/broker drops | Cut test store | Defined fail-closed/degraded policy triggers |
| Rolling N/N+1 | Two versions share storage | Schema/session/message compatible |
| Backup restore | Restore in isolated environment | RPO/RTO and reconciliation verified |

### 15.1. HTTP Smoke Test

Assuming two replica-specific URLs:

~~~bash
curl -i -X POST "https://replica-a.test.example/api/v1/orders" \
  -H "Authorization: Bearer <test-token>" \
  -H 'Idempotency-Key: "order-retry-42"' \
  -H "Content-Type: application/json" \
  --data '{"skuId":"11111111-1111-4111-8111-111111111111","quantity":1}'

curl -i -X POST "https://replica-b.test.example/api/v1/orders" \
  -H "Authorization: Bearer <test-token>" \
  -H 'Idempotency-Key: "order-retry-42"' \
  -H "Content-Type: application/json" \
  --data '{"skuId":"11111111-1111-4111-8111-111111111111","quantity":1}'
~~~

Hostnames are illustrative. Key assertions beyond status: identical order ID, exactly one business action, stock decremented once, and zero unintended side effects. When testing "commit then lost response", use **post-commit pre-body fault injection** (such as a test proxy dropping the response) instead of killing processes randomly and guessing whether the transaction committed.

### 15.2. Java/Spring Test with a Real Database

Integration test using PostgreSQL Testcontainers invoking the application service via a Spring bean:

~~~java
@SpringBootTest
class DurableOrderStateIT {
    @Autowired CreateOrderService service;
    @Autowired JdbcTemplate jdbc;

    @Test
    void replayReturnsExistingOrderWithoutReservingAgain() {
        CreateOrder payload = new CreateOrder(
            UUID.fromString("11111111-1111-4111-8111-111111111111"), 1);
        // Fixture: tenant-a, alice, SKU with at least 2 units.
        OrderResult first =
            service.create("tenant-a", "alice", "key-test-001", payload);
        OrderResult second =
            service.create("tenant-a", "alice", "key-test-001", payload);

        assertThat(first.replayed()).isFalse();
        assertThat(second.replayed()).isTrue();
        assertThat(second.orderId()).isEqualTo(first.orderId());
        // Assert DB: one order, stock decreased by exactly 1 unit.
    }
}
~~~

This is a **test skeleton**, relying on fixtures/schemas and JUnit/AssertJ/Spring imports. Do not annotate the test `@Transactional` or end-of-test rollback will mask commit bugs; verify committed rows from an independent transaction. To prove **cross-process behavior**, launch two distinct instances against the same DB rather than two service beans inside one JVM.

### 15.3. Risk-Based Test Distribution

- **Unit:** canonical fingerprinting, TTL/retry rules, and job state machines.
- **Controller:** HTTP `201`/`202`/`409`, `Location`, validation, and Problem Details.
- **Integration:** DB transactions, unique constraints, concurrent row updates, Redis sessions, worker leases.
- **Controlled E2E/chaos:** two replicas behind a gateway, rolling deploys, scale-in, response drops, security, and observability.

Validate against final invariants: zero duplicate orders, non-negative stock, zero lost accepted jobs, zero cross-tenant leaks, and consistent state reads from any replica.

## 16. Runbook When State "Disappears" After Scaling

When users report "logged out after deploy", "job vanished", or "retry created two orders":

1. **Classify:** local state, cache, session, database resource, durable job, or outbox?
2. **Trace across replicas:** where did initial/subsequent requests land, on which route, trace ID, and deployment version?
3. **Check source of truth:** did the transaction actually commit, or did logs merely say "processing"?
4. **Check uniqueness/leases:** idempotency namespace, DB lock waits, job claims, stale workers?
5. **Check rollout:** are N/N+1 schemas, JWKS, and session payloads compatible?
6. **Check stores:** Redis evictions/TTLs/persistence, broker acks, DB replica lag, object permissions?
7. **Mitigate impact:** block unsafe writes if invariants are at risk, curb retry storms, restore workers, or roll back safely.
8. **Recover and audit:** replay outboxes/jobs with deduplication, reconcile orders/charges, verify tenant isolation and SLOs.

Never conclude "the load balancer lost an order" just because a request hit B. If the order committed to the shared DB, B must see it per the consistency contract. If B reads from a lagging read replica, implement read-your-writes or primary reads immediately after writes: that is **read consistency**, not data loss.

## 17. Hands-On Exercises

**Exercise 1 — Classify State.** Spring Boot stores sessions in local `HttpSession`, idempotency keys in `ConcurrentHashMap`, orders in PostgreSQL, catalog caches in Caffeine, and exports in `/tmp`. Scaling 1→4 replicas then scaling in, classify which state risks loss/invisibility, proper storage locations, and regenerable data.

**Exercise 2 — Multi-Replica Idempotency.** Design `POST /api/v1/orders` behind a load balancer when clients can time out post-commit. Define unique tenant/caller/operation keys, fingerprinting, outcomes, TTL/cleanup, and same-key/different-payload conflicts. Write a test firing two concurrent POSTs to two instances asserting stock is reserved once.

**Exercise 3 — 202 and Durable Jobs.** `POST /api/v1/reports` submits tasks to `ThreadPoolTaskExecutor` and returns `202`. Refactor to a DB job table/durable broker, adding `GET /report-jobs/{id}`, ownership, claim/lease, retries/deadlines, and `QUEUED`/`RUNNING`/`SUCCEEDED`/`FAILED` states. Prove jobs survive killing the receiving replica.

**Exercise 4 — Sessions and Security.** A frontend uses cookie sessions across A/B. Design Spring Session with a shared store or appropriate JWT + refresh tokens. Test logging in on A, calling B, logging out on B, then calling A. Explain SameSite/CSRF, key rotation, TTLs, and Redis failover.

**Exercise 5 — Lease Failure.** Two workers use a 30-second Redis lock TTL for a 60-second report. A pauses, the lease expires, B picks up the job, then A wakes up and writes results. Propose renewal/fencing/idempotent output and a test preventing the stale writer from overwriting.

**Exercise 6 — Rolling Update.** Version N serializes a session field as a Java enum; N+1 renames the enum during a rolling deploy. Design compatible schemas/versions, expand-and-contract, rollback, and tests where N and N+1 share sessions/outboxes/jobs.

**Exercise 7 — Multi-Store Recovery.** Create an order, upload an attachment to object storage, save DB metadata, and publish an event. Analyze mid-step crash points, outbox selection, orphan object cleanup, reconciliation, backup/restore, and preconditions before emitting `201`/`202`.

### Completion Criteria

Solutions meet expectations when they (1) distinguish local/shared/durable/lease state; (2) specify source of truth, retention, and consistency; (3) enforce cluster-wide transactions/constraints against races; (4) never rely on sticky sessions or local `@Async` for durability; (5) verify restart/scale-in/retry/job recovery via tests; and (6) cover security, backups, rollouts, and monitoring.

## 18. Multi-Process Scaling Checklist

- [ ] State required to survive commits/restarts has a shared source of truth, explicit schema, and defined durability.
- [ ] Resource/unique constraints, atomic updates, and concurrency controls operate cluster-wide, never relying on local `synchronized`.
- [ ] Idempotency keys carry namespace, fingerprint, outcome/TTL; post-commit lost responses retry safely on another replica.
- [ ] Sessions/tokens/refresh/revocation share state properly by design; sticky sessions are not required for correctness.
- [ ] `202` APIs return only after durable job persistence; workers use leases/retries/dedup and clients can poll status.
- [ ] Post-commit events use an outbox or equivalent protocol; consumers are idempotent.
- [ ] Files/blobs do not reside solely on container filesystems; metadata/permissions/lifecycles are durably stored.
- [ ] Caches/rate limits carry matching scope/TTL/consistency; ephemeral stores are never treated as ledgers.
- [ ] WebSockets/SSE implement reconnects, shared pub/sub, and durable history/resume where needed.
- [ ] Rolling updates preserve N/N+1 compatibility across DB schemas, session payloads, JWT keys, and message formats.
- [ ] Readiness, graceful shutdown, scale-in handling, store failover, backup/restore, and reconciliation are in place.
- [ ] Tested across two real processes: concurrent requests, pre/post-commit crashes, retries, outbox/job recovery, and cross-tenant checks.
- [ ] Logs/traces/metrics exclude session IDs, tokens, idempotency keys, and sensitive PII from public/broad outputs.

**Conclusion:** scaling a REST API across multiple processes is more than multiplying instance counts. Correctness comes from **giving every kind of state the right storage and lifecycle**: business data and published promises must be durable; contended updates need atomic constraints; sessions and jobs must traverse shared stores where needed; caches and local connections must be regenerable. Even as replicas come and go continuously, the system must uphold its HTTP contract and business invariants.

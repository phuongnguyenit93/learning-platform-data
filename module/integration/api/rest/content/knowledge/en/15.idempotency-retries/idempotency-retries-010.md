# Handling Two Concurrent Requests With the Same Key

## 1. The Problem: Duplicate Request Arrives Before the First Finishes

A retail app calls **POST /api/orders** with `Idempotency-Key: K-913`. Due to a slow network, the user taps the button again; the SDK may also retry, and the load balancer routes both requests to **two different instances**. Both requests arrive before the server **returns a response to the first**.

~~~text
                Same tenant, same operation, same key K-913
Client ──────── POST A ────────> API instance A ──┐
       └──────── POST B ────────> API instance B ──┼──> Database
                                                  └──> Downstream
~~~

The goal is not "making both HTTP responses identical". The goal is ensuring **two requests representing one business intent create only one order intent**, never deduct inventory or charge twice, and give the client a way to learn that intent's status.

In the **Idempotency and Retries** chapter of **INTEGRATION_API_REST**, this lesson focuses on **race conditions**, atomic ownership claims, HTTP contracts for in-flight requests, transactions, and concurrency testing in Java/Spring. Concepts covering resources, URIs, HTTP methods/statuses, idempotency, OpenAPI, authorization, and API errors all converge on this scenario.

**After this lesson, you must clearly distinguish three truths:**

1. **Same key** does not guarantee **same request**; always compare scope and fingerprint.
2. **A request winning the key claim** does not guarantee **the business work has finished**.
3. **An API-level deduplication row** does not automatically prevent duplicates at payment providers or message consumers.

## 2. The Race Condition in "Check-Then-Act"

An error-prone implementation:

~~~text
if not idempotencyStore.exists(key):
    result = createOrderAndChargePayment()
    idempotencyStore.save(key, result)
return result
~~~

When two requests arrive concurrently, **`exists` and `save` are non-atomic**:

| Time | Instance A | Instance B |
|---|---|---|
| t1 | Check K: absent | |
| t2 | | Check K: absent |
| t3 | Create order O1, send charge P1 | |
| t4 | | Create order O2, send charge P2 |
| t5 | Save K → O1 | |
| t6 | | Save K → O2 or hit unique conflict |

If a **unique constraint triggers only at t6**, charge P2 has already occurred. A late unique constraint **cannot undo** side effects outside the database.

### Invariants to Preserve

Within an active `(tenant, operation, key)` scope:

- At most **one claim record** is created successfully.
- At most **one business operation** is accepted for execution.
- Duplicate requests with a **matching fingerprint** receive **that operation's** status rather than creating a new operation.
- Duplicate requests with a **mismatched fingerprint** are rejected without altering the original intent.
- When the business outcome is unknown, the system **queries/reconciles** rather than spawning a fresh effect.

The **linearization point** at ingestion is when the claim is atomically recorded and durably committed—not when the client receives 202 or when a cache entry appears.

## 3. HTTP Contract When a Key Is Currently In Use

An API must define at least four cases: **fresh key**, **duplicate in-progress**, **duplicate completed**, and **duplicate with altered data**.

Example request:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: K-913
Content-Type: application/json

{"cartId":"cart-91","shippingAddressId":"addr-9"}
~~~

### Illustrative Policy: Asynchronous Operation Creation

**First arrival:** server durably persists an operation:

~~~http
HTTP/1.1 202 Accepted
Location: /api/operations/7e1a2f9b-654f-4e19-8b2c-c3e865b3fc14
Content-Type: application/json
Cache-Control: no-store

{"operationId":"7e1a2f9b-654f-4e19-8b2c-c3e865b3fc14","state":"PENDING"}
~~~

**Second arrival while running**, same key and fingerprint:

~~~http
HTTP/1.1 202 Accepted
Location: /api/operations/7e1a2f9b-654f-4e19-8b2c-c3e865b3fc14
Content-Type: application/json
Cache-Control: no-store

{"operationId":"7e1a2f9b-654f-4e19-8b2c-c3e865b3fc14","state":"PROCESSING"}
~~~

Both responses may carry **different `state` values**, yet **`operationId` must identify the exact same operation**. Request B never creates a second order.

**After completion**, the client can read `GET /api/operations/7e1a2f9b-654f-4e19-8b2c-c3e865b3fc14`; a duplicate POST may receive **200 OK with final status** or **the initial stored response**, per contract. No universal HTTP rule forces two same-key requests to share identical statuses or byte-for-byte bodies.

**Same key with different payload** must be rejected:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Idempotency key reused with different request",
  "status": 422,
  "code": "IDEMPOTENCY_KEY_MISMATCH",
  "detail": "This key was already used for a different request."
}
~~~

**422 is this sample contract's choice**, not an HTTP mandate for all idempotency APIs. For an in-flight duplicate, a synchronous API might instead return **409 Conflict** with `IDEMPOTENCY_IN_PROGRESS` and lookup/retry guidance. What matters is **never re-executing the operation** and documenting behavior clearly in OpenAPI.

| Key State in Scope | Fingerprint | Recommended Response | Permitted Effect |
|---|---|---|---|
| Absent | Fresh | **202** + Location, create operation | **One** claim and operation |
| `PENDING/PROCESSING` | Matches | **202** + same Location; or **409** per policy | **None** added |
| `SUCCEEDED/FAILED_FINAL` | Matches | Stored outcome or operation status per policy | **No** re-execution |
| Any active state | Mismatches | **422** or **409** per policy | **No** change to prior request |
| Missing key on required endpoint | — | **400 Bad Request** | Rejected before acceptance |

**202 means only accepted for processing**, not that the order or charge succeeded. If the server replays an old stored response, that snapshot reflects the **initial operation moment**, not necessarily the resource's latest representation.

## 4. Key Scope and Fingerprinting: Preventing Cross-Intent Collisions

Never use `Idempotency-Key` as a global Redis/DB key if multiple tenants could pick the same string. Use a composite key:

~~~text
(authenticatedTenantId, operationKind, idempotencyKey)
~~~

- **Tenant/user/service identity** must come from the authenticated security context—never trust an unverified client `X-Tenant-ID`.
- **Operation kind** separates `CREATE_ORDER`, `REFUND_PAYMENT`, etc.; prevents colliding keys across endpoints from returning mismatched results.
- **Fingerprint** blocks reusing one key for altered payloads. Compute SHA-256 over `method + operationKind + canonical payload` per published rules.
- **A new intent** requires a new key, even when its payload matches an earlier intent. Never deduplicate solely by payload hash, since users may intentionally buy the same item twice.

For instance, two requests sharing a key with different `shippingAddressId` values constitute a **mismatch**, not "update the pending payload". Valid retries **keep the intent unchanged**.

### Canonicalization and Secrets

JSON documents can share meaning while differing in field order or whitespace. The server must choose:

- Hash **raw bytes** and require byte-identical retry bodies; or
- Hash **controlled normalized data**, specifying number types, nulls, defaults, Unicode, and participating fields.

Never hash arbitrary strings like `Map.toString()`. Never log raw access tokens, keys holding sensitive data, or payment payloads; restrict returning outcomes to another principal even if they guess the key.

## 5. Atomic Claims Using Databases and Unique Constraints

Across multiple instances, a relational database with transactions and unique constraints provides a clear foundation for **claiming operation admission**. PostgreSQL example:

~~~sql
CREATE TABLE idempotency_claims (
    tenant_id       text        NOT NULL,
    operation_kind  text        NOT NULL,
    idem_key        varchar(200) NOT NULL,
    request_hash    char(64)    NOT NULL,
    operation_id    uuid        NOT NULL UNIQUE,
    created_at      timestamptz NOT NULL DEFAULT now(),
    expires_at      timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, operation_kind, idem_key)
);

CREATE TABLE order_operations (
    operation_id uuid PRIMARY KEY,
    tenant_id    text NOT NULL,
    state        text NOT NULL,
    request_json jsonb NOT NULL
);

CREATE TABLE outbox_events (
    event_id      uuid PRIMARY KEY,
    operation_id  uuid NOT NULL,
    event_type    text NOT NULL,
    payload       jsonb NOT NULL,
    published     boolean NOT NULL DEFAULT false
);
~~~

The **admission transaction** performs three brief steps:

1. **Atomic insert claim** on the unique key; on conflict, generate no new operation.
2. If newly claimed: insert **order operation** and **outbox event** in the **same database transaction**.
3. **Commit**; return **202 Accepted** only after commit succeeds.

~~~sql
-- Runs inside the request transaction; never make network calls here.
INSERT INTO idempotency_claims
    (tenant_id, operation_kind, idem_key, request_hash,
     operation_id, expires_at)
VALUES
    (:tenant, 'CREATE_ORDER', :key, :hash,
     :operationId, now() + interval '48 hours')
ON CONFLICT (tenant_id, operation_kind, idem_key)
DO NOTHING;
~~~

**One inserted row** means this request won the claim. **Zero inserted rows** means the key already existed; read the prior record, check fingerprint, and return the **existing `operationId`**.

Under **PostgreSQL READ COMMITTED**, if Request A has not yet committed its claim, Request B **blocks waiting on the unique constraint**. Once `INSERT ... ON CONFLICT DO NOTHING` finishes, a **fresh `SELECT`** inside B's transaction observes A's committed row. Never `SELECT` first and treat "not found" as execution permission; only the **atomic insert / unique constraint** decides the winner.

### Why Avoid Long Database Transactions Calling a PSP?

Holding a transaction open while a payment provider call takes seconds locks rows, ties up connection pools, and stalls Request B needlessly. More importantly, **DB transactions do not wrap external provider side effects**. The safer pipeline is:

**Claim + persist intent + outbox (short transaction) → worker executes → update state + reconcile**.

When Request B arrives while A runs, it gets the **same `operationId`** immediately without waiting on the PSP.

## 6. Java/Spring Boot 3: Implementing Concurrent Claiming

This example focuses on **claiming keys and recording intents**. It uses `JdbcTemplate` with PostgreSQL and omits authentication, JSON canonicalization, workers, error handlers, and migrations—which real apps must provide.

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

record ClaimResult(UUID operationId, String state, boolean created) {}
record ExistingClaim(UUID operationId, String hash, String state) {}

class IdempotencyKeyMismatch extends RuntimeException {}

@Service
public class OrderClaimService {
    private final JdbcTemplate jdbc;

    public OrderClaimService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public ClaimResult claim(
            String tenantId, String key,
            String requestHash, String canonicalJson) {

        UUID operationId = UUID.randomUUID();
        int inserted = jdbc.update("""
            INSERT INTO idempotency_claims
                (tenant_id, operation_kind, idem_key, request_hash,
                 operation_id, expires_at)
            VALUES (?, 'CREATE_ORDER', ?, ?, ?,
                    now() + interval '48 hours')
            ON CONFLICT (tenant_id, operation_kind, idem_key)
            DO NOTHING
            """, tenantId, key, requestHash, operationId);

        if (inserted == 1) {
            jdbc.update("""
                INSERT INTO order_operations
                    (operation_id, tenant_id, state, request_json)
                VALUES (?, ?, 'PENDING', CAST(? AS jsonb))
                """, operationId, tenantId, canonicalJson);

            jdbc.update("""
                INSERT INTO outbox_events
                    (event_id, operation_id, event_type, payload)
                VALUES (?, ?, 'OrderRequested', CAST(? AS jsonb))
                """, UUID.randomUUID(), operationId, canonicalJson);

            return new ClaimResult(operationId, "PENDING", true);
        }

        ExistingClaim old = jdbc.queryForObject("""
            SELECT c.operation_id, c.request_hash, o.state
            FROM idempotency_claims c
            JOIN order_operations o
              ON o.operation_id = c.operation_id
            WHERE c.tenant_id = ?
              AND c.operation_kind = 'CREATE_ORDER'
              AND c.idem_key = ?
            """, (rs, row) -> new ExistingClaim(
                    rs.getObject("operation_id", UUID.class),
                    rs.getString("request_hash"),
                    rs.getString("state")), tenantId, key);

        if (!old.hash().equals(requestHash)) {
            throw new IdempotencyKeyMismatch();
        }
        return new ClaimResult(
                old.operationId(), old.state(), false);
    }
}
~~~

### What This Code Actually Guarantees

- The **unique constraint** on `(tenant_id, operation_kind, idem_key)` arbitrates the winner across **all instances sharing the database**.
- The transaction commits **claim, operation, and outbox** atomically; if any fails, everything rolls back.
- Losing requests create no new operation/outbox and return the **previously claimed `operationId`** if fingerprints match.
- Current state comes from **`order_operations.state`** (single source of truth) without needing a duplicate `state` column in the claim table.
- `READ_COMMITTED` with `INSERT` then `SELECT` suits this PostgreSQL example; verify visibility rules before changing databases or isolation levels.

**What this code does not yet guarantee:** single worker invocation downstream, recovery from ambiguous provider outcomes, unstuck `PROCESSING` records, expired-key cleanup, resource-level authorization, or final HTTP responses. Those boundaries need separate contracts and tests.

### Thin HTTP Controller

~~~java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record CreateOrderRequest(String cartId, String shippingAddressId) {}
record OperationView(UUID operationId, String state) {}

@RestController
class OrderController {
    private final OrderClaimService claims;
    private final RequestFingerprint fingerprints; // app service
    private final TenantIdentity identity;           // from security context

    OrderController(OrderClaimService claims,
                    RequestFingerprint fingerprints,
                    TenantIdentity identity) {
        this.claims = claims;
        this.fingerprints = fingerprints;
        this.identity = identity;
    }

    @PostMapping("/api/orders")
    ResponseEntity<OperationView> create(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody CreateOrderRequest request) {

        String tenant = identity.authenticatedTenant();
        String canonicalJson = fingerprints.canonicalJson(request);
        String hash = fingerprints.hash("CREATE_ORDER", canonicalJson);
        ClaimResult result = claims.claim(
                tenant, key, hash, canonicalJson);
        URI statusUrl = URI.create(
                "/api/operations/" + result.operationId());

        if ("SUCCEEDED".equals(result.state())
                || "FAILED_FINAL".equals(result.state())) {
            return ResponseEntity.ok()
                    .location(statusUrl)
                    .body(new OperationView(
                            result.operationId(), result.state()));
        }
        return ResponseEntity.accepted()
                .location(statusUrl)
                .body(new OperationView(
                        result.operationId(), result.state()));
    }
}
~~~

`RequestFingerprint` and `TenantIdentity` are **application contracts**, not built-in Spring classes. HTTP 202 here means **the operation committed for async execution**; the worker and `GET /api/operations/{id}` endpoint must be built separately. A synchronous API may instead replay responses or return **409 in-progress**, documenting that choice explicitly.

**Never deploy demo code as a production payment system without full design:** beyond claiming, add validation, authorization, downstream guards, transaction isolation handling, TTLs, outbox relays, worker ownership, and recovery.

## 7. Duplicate Message Delivery, Worker Races, and Provider Timeouts

Winning the API key claim only stops **duplicate admission**. If a broker redelivers an event or a worker lease expires, **two workers can still attempt the same operation**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API instance A
    participant B as API instance B
    participant D as DB + unique claim + outbox
    participant W as Worker
    participant P as Downstream
    par Two requests with same key
        C->>A: POST K + payload X
        C->>B: POST K + payload X
    end
    A->>D: Atomic claim K
    B->>D: Atomic claim K
    D-->>A: One claim committed
    D-->>B: Claim already exists, same operationId
    A-->>C: 202 Location /operations/7e1a2f9b-654f-4e19-8b2c-c3e865b3fc14
    B-->>C: 202 Location /operations/7e1a2f9b-654f-4e19-8b2c-c3e865b3fc14
    D->>W: Outbox event (may redeliver)
    W->>P: Call with stable operation reference
    P-->>W: Outcome or unknown timeout
    W->>D: Save/reconcile final state
~~~

### Three Distinct Deduplication Layers

| Layer | Protected By | Gap If Only This Layer Exists |
|---|---|---|
| **API admission** | Atomic claim + unique key + fingerprint | Consumers/providers can still execute repeatedly |
| **Worker processing** | Consumer dedupe by `operationId`, leases/fencing, atomic state transitions | Provider may charge before worker writes result |
| **External business effect** | Provider idempotency reference, unique business reference, reconciliation | Without provider support, local locks cannot promise exactly-once |

**Lease expiry does not prove the old worker stopped.** If Worker A pauses briefly, Worker B may take over; Worker A then wakes up and calls the provider too. Fencing/version guards stop the stale worker from **writing internal DB state**, yet **cannot recall an outbound charge call**. Pass the exact same **downstream idempotency reference**, or query/reconcile before initiating new side effects.

When a payment provider lacks idempotency or reliable lookup, route to **UNKNOWN / REQUIRES_RECONCILIATION** rather than daring another charge simply because the previous HTTP call timed out.

### Crashes at Four Positions

| Crash Point | Requirement for Correct Recovery |
|---|---|
| Before committing claim/operation/outbox | Transaction rolls back; another request can claim |
| After commit, before 202 reaches client | Retrying same key retrieves the original **`operationId`** |
| After publishing event, before relay ACK | Event may redeliver; consumer tolerates duplicates |
| After provider succeeds, before saving outcome | Use stable reference to query/reconcile; never create a new effect |

At these exact crash points, tests comparing only HTTP 202 statuses across two calls **fail to prove business safety**.

## 8. TTL, Timeouts, and Retry Policy While Running

### Never Purge Active Records Merely Because TTL Elapsed

If an order operation remains `PROCESSING` after 48 hours and cleanup deletes its idempotency claim, retrying with the same key can create a **second operation**. Claim TTL must fit **operation lifecycle, client retry windows, and side-effect risk**.

Policies should specify:

1. Retention starts **after the operation reaches a terminal state**; never casually delete expired `PENDING/PROCESSING` rows.
2. If a worker dies, use **recovery/leases** to handle stalled operations.
3. Retain **unique business references** long enough for payments, ticketing, or refunds even after short-lived HTTP idempotency caches expire.
4. Never allow **silent reuse** of an expired key without a safe verification mechanism.
5. Provide `operationId` lookup after client retry deadlines expire.

### What Clients Should Do While the Same Key Is Processing

Under this lesson's **202 + Location** contract:

~~~text
POST same K → 202 PENDING/PROCESSING + /api/operations/7e1a2f9b-654f-4e19-8b2c-c3e865b3fc14
            → GET /api/operations/7e1a2f9b-654f-4e19-8b2c-c3e865b3fc14 at reasonable cadence
            → SUCCEEDED | FAILED_FINAL | REQUIRES_RECONCILIATION
~~~

Clients need not spam POST with the same key every 100 ms. If an API uses **409 in-progress**, its body/headers should indicate how to poll, a reasonable wait interval, or an operation link. On **429/503**, honor `Retry-After` if present alongside **backoff + jitter + retry budgets**; those manage load, while atomic claiming prevents duplication.

**Never change keys when retrying the same intent.** A fresh key tells the server it is a **different intent** and can trigger separate operations/side effects.

## 9. OpenAPI Covering In-Flight States

Minimal **OpenAPI 3.1** contract using **202** for both fresh and duplicate in-flight requests:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders:
    post:
      summary: Accept an order creation intent
      description: >
        Key scope comprises authenticated tenant, CREATE_ORDER, and Idempotency-Key.
        Same key + same payload reuse one operationId.
        Same key + different payload are rejected with 422.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 200
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [cartId, shippingAddressId]
              properties:
                cartId:
                  type: string
                shippingAddressId:
                  type: string
      responses:
        '202':
          description: >
            Operation accepted or still processing.
            Duplicate requests with matching key/payload reuse the existing operationId.
          headers:
            Location:
              description: Operation status URI
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '200':
          description: Terminal state of an existing operation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '400':
          description: Missing key or invalid request
        '422':
          description: Key reused with a different request fingerprint
          content:
            application/problem+json:
              schema:
                type: object
        '429':
          description: Rate limit exceeded; does not replace deduplication
  /api/operations/{id}:
    get:
      summary: Query operation status
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Current state of an authorized operation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
components:
  schemas:
    Operation:
      type: object
      required: [operationId, state]
      properties:
        operationId:
          type: string
          format: uuid
        state:
          type: string
          enum: [PENDING, PROCESSING, SUCCEEDED, FAILED_FINAL]
~~~

**In practice, also add** error schemas, authentication/security schemes, key retention, retry limits, custom error codes, CORS, and reconciliation states if used. OpenAPI only describes the contract; **it does not create unique constraints or enforce concurrency**.

## 10. Concurrent Testing: Must Count Business Effects

### The "Two Requests Launched Together" Test

Run two threads invoking the service across **two independent transactions**. JUnit 5 + Spring example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class ConcurrentIdempotencyTest {
    @Autowired OrderClaimService service;
    @Autowired JdbcTemplate jdbc;

    @Test
    void concurrentSameKeyCreatesOnlyOneOperation() throws Exception {
        String key = UUID.randomUUID().toString();
        String json = """
            {"cartId":"cart-91","shippingAddressId":"addr-9"}
            """;
        String hash = "a".repeat(64); // Fixture: matching valid fingerprint

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        Callable<ClaimResult> call = () -> {
            start.await();
            return service.claim("tenant-27", key, hash, json);
        };

        try {
            Future<ClaimResult> a = pool.submit(call);
            Future<ClaimResult> b = pool.submit(call);
            start.countDown();

            ClaimResult r1 = a.get(10, TimeUnit.SECONDS);
            ClaimResult r2 = b.get(10, TimeUnit.SECONDS);
            assertEquals(r1.operationId(), r2.operationId());
            assertNotEquals(r1.created(), r2.created());

            Integer claims = jdbc.queryForObject("""
                SELECT COUNT(*) FROM idempotency_claims
                WHERE tenant_id = ? AND operation_kind = 'CREATE_ORDER'
                  AND idem_key = ?
                """, Integer.class, "tenant-27", key);
            assertEquals(1, claims);

            Integer outboxCount = jdbc.queryForObject("""
                SELECT COUNT(*) FROM outbox_events
                WHERE operation_id = ?
                """, Integer.class, r1.operationId());
            assertEquals(1, outboxCount);
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

This test assumes the PostgreSQL schema exists and `@SpringBootTest` provides a real `DataSource`; **never** wrap the entire test in a single uncommitted transaction. `"a".repeat(64)` is a test fixture string, not an actual SHA-256 hash. This proves claim/operation/outbox uniqueness **in the DB**, not that a payment provider won't double-charge.

### Additional Hard-Case Tests

| Scenario | What to Assert |
|---|---|
| **Two requests, same key/body, two pods** | Identical `operationId`, exactly one claim/operation/outbox |
| **Two requests, same key, different bodies** | One rejected as mismatch; no second operation |
| **Two tenants, same key** | No cross-tenant leaks; isolated scopes |
| **Losing claim while winner hasn't committed** | Request B waits/resolves cleanly without claiming anew |
| **Winner rolls back pre-commit** | Request B can claim; only one committed operation |
| **Crash post-commit, pre-HTTP 202** | Retry recovers the original operation |
| **Duplicate outbox publish** | Consumer deduplicates; zero double side effects |
| **Two workers contend over lease** | Stale state never overwrites; downstream idempotency/reconcile holds |
| **Provider succeeds, response times out** | Never recharges under a new reference |
| **`PROCESSING` record outlives TTL** | Never purged to create a second operation |
| **Completed same key and payload** | Replays outcome/status per contract; never re-runs |
| **100 concurrent requests** | Only one intent; measure lock contention, latency, and timeouts |

**Asserting HTTP status alone is insufficient.** Assert **database row counts, `eventId`, `operationId`, provider call counts, ledger entries, or inventory balances** depending on the domain. For network faults, use a mock provider that **executes the charge and intentionally drops the response** to prove reconciliation.

### Metrics to Monitor

- **Claim-winner / duplicate-hit / fingerprint-mismatch rates** by operation type.
- **p95/p99 latency** of claim inserts and unique-constraint lock waits.
- **Operation stuck age** in `PENDING/PROCESSING`; recovery/takeover counts.
- **Outbox lag, redeliveries, and DLQ depth**.
- **Duplicate business effects** (target 0) and PSP reconciliation lag.
- **Retry attempts per intent**, 409/422/429 rates, and failures by tenant/tier; exclude raw keys from metric labels.

## 11. Short Exercise: Three Simultaneous Requests

A refund API has scope `(tenant, REFUND, key)`. At the exact same instant:

- **A:** tenant T1, key K7, payload `{"paymentId":"P1","amount":100000}`.
- **B:** tenant T1, key K7, **same payload as A**.
- **C:** tenant T1, key K7, payload `{"paymentId":"P1","amount":200000}`.

Assume all three are authenticated, and the API returns **202 + Location** for in-progress duplicates and **422** on fingerprint mismatch.

**Task:** determine the number of claims, refund intents, possible returned statuses, risks of locking solely in RAM, and what to test when the payment provider times out.

### Suggested Solution

Because the **unique constraint selects exactly one winner** and C's fingerprint differs from A/B, two outcomes are possible:

1. **A or B wins:** One refund intent with `amount=100000`; the other matching-payload request receives **202 with the same `operationId`**; **C receives 422**.
2. **C wins:** One refund intent with `amount=200000`; **both A and B receive 422** for reusing the key with a different fingerprint.

**Never claim A definitely wins** merely because it appears first in the problem statement: under concurrent execution, the winner depends on transaction lock acquisition order. Either way, if deduplication works properly, **exactly one claim and one refund intent are accepted**—never two or three.

`synchronized` inside one JVM **does not protect two pods**. Redis `SETNX` with a TTL can assist coordination, yet if the TTL expires while a worker still runs, a new owner can re-execute; you still need business uniqueness, fencing/recovery, and provider idempotency. When the PSP times out, **query outcome by stable reference**—never issue a fresh refund with a new ID just because a response is missing.

## 12. Implementation Checklist

- [ ] `Idempotency-Key` is bound to **tenant/principal, operation kind, and normalized fingerprint**.
- [ ] **Atomic claims** and unique constraints run **before side effects**.
- [ ] **Claim, business intent, and outbox** share one short transaction; never hold DB transactions open across PSP calls.
- [ ] Concurrent in-flight duplicates return the **same `operationId`** or contracted in-progress error without running extra work.
- [ ] Same key with altered payload is rejected **before producing side effects**.
- [ ] Never confuse **202 Accepted** with completed business execution.
- [ ] Expose `GET /operations/{id}` or a lookup path for lost-response recovery.
- [ ] Workers/brokers tolerate redelivery, lease takeovers, and out-of-order events.
- [ ] Downstream calls carry stable idempotency references or reliable reconciliation.
- [ ] Never purge `PROCESSING` claims purely on TTL; size retention to operation lifecycle and business risk.
- [ ] Concurrency tests span **multiple transactions/instances**, pre/post-commit crashes, and post-provider-success timeouts.
- [ ] Telemetry tracks **duplicate business effects**, not merely 202 counts or cache hits.

**Conclusion:** Two concurrent requests sharing a key are an **atomic execution-ownership problem**, not a "compare whether two responses look alike" problem. Effective design uses **unique-constraint claiming**, writes one **durable business intent**, returns the same **`operationId`** to duplicates, and guards worker/downstream side effects with deduplication and reconciliation. Whenever a final outcome cannot be verified, keep its state **unknown and queryable** rather than spawning another transaction.

### References

- **RFC 9110 — HTTP Semantics:** idempotent methods, `202 Accepted`, `409 Conflict`, and retry semantics.
- **RFC 9457 — Problem Details for HTTP APIs:** structured error bodies for fingerprint mismatches.
- **OpenAPI Specification 3.1:** headers, responses, operation states, and error codes.
- **PostgreSQL Documentation — `INSERT ... ON CONFLICT` and Transaction Isolation:** atomic conflict resolution, `READ COMMITTED`.
- **Spring Framework — Transaction Management:** `@Transactional`, transaction boundaries, and database isolation.

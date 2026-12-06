# Verifying Business Invariants Under Concurrency and Retries

## 1. Why Can an API Return Valid HTTP Codes Yet Corrupt Data?

`Inventory API` has 3 sellable units remaining. Two clients concurrently send:

```http
POST /api/reservations HTTP/1.1
Authorization: Bearer <synthetic-token>
Idempotency-Key: intent-a
Content-Type: application/json

{"sku":"sku-7","quantity":2}
```

A second client uses key `intent-b`, also requesting 2 units. If both threads read `available=3` before writing, both can return `201 Created` and reserve 4 units in total when only 3 actually exist. **Each response looks valid on its own; the system state is broken.**

Another failure mode: a client sends `POST` to reserve 2 units; the server commits, yet a proxy drops the response. The client retries **the same intent**. If the API creates a new reservation, one user reserved stock twice despite clicking once. Sending `Idempotency-Key` in a header does not guarantee the server deduplicated anything.

Two related but distinct failure classes:

- **Race / concurrency:** multiple *distinct* intents contend on a shared resource; **business invariants** must hold at the shared update point.
- **Retry / replay:** *the exact same intent* arrives multiple times, possibly concurrently; the API must return a consistent outcome without executing side effects twice.

This lesson belongs to the **Business Consistency** chapter, **INTEGRATION_API_REST** module: designing REST APIs around resources/URIs, HTTP methods/statuses, and data contracts; practicing pagination, caching, idempotency, OpenAPI, authn/authz, error handling, and testing in Java/Spring. Focus: **proving correctness after concurrency and retries**, not merely request syntax.

**Objective:** translate invariants into DB constraints and transactions; apply CAS, optimistic locking, and idempotency records; handle retries under uncertain outcomes; test concurrency against a real DB, outbox, and external side effects; design HTTP contracts, security, and operational checks.

## 2. Defining Invariants Precisely Enough to Verify

In our example, the system maintains `inventory(tenant, sku, available)`, `reservations`, and an intent record keyed by `Idempotency-Key`. For tests to prove correctness, state invariants as queryable assertions:

| Invariant | Assertion to Maintain | How to Verify |
| --- | --- | --- |
| **I1 – No overselling** | `available >= 0` for every `(tenant, sku)` | DB `CHECK`, concurrency tests, post-commit queries |
| **I2 – Quantity conservation** | Without restocks/cancellations: `available + SUM(active reservation quantities) = initial stock` | Aggregate sum query at quiescence |
| **I3 – One intent, one outcome** | Same `(tenant, actor, endpoint, idempotencyKey)` and canonical payload yields **at most one** reservation and one final outcome | Unique constraint; replay test after lost response |
| **I4 – No payload swapping** | Same key with different payload is rejected without further execution | Fingerprint comparison; HTTP `409` |
| **I5 – Valid state transitions** | `PENDING → APPROVED/REJECTED`, never approved twice or reverted illegally | Conditional updates on state and version |
| **I6 – Consistent side effects** | Committed reservation has a matching outbox event; rolled-back attempt has none | Transaction rollback test and outbox query |
| **I7 – Tenant/permission isolation** | Tenant A caller never modifies Tenant B resources, even under contention | Multi-tenant tests with realistic principals |

**Always state the scope of I2:** assuming no concurrent restocks, cancellations/expirations, adjustments, or shipments. Production systems with those flows need an equation incorporating all movement types; you cannot demand `available + active = initial` after goods ship. Add a **ledger movement** table and verify the expanded conservation equation when testing full lifecycles.

### 2.1. Invariant vs Precondition vs Metric

- An **invariant** must hold after every committed transaction, e.g., `available >= 0`.
- A **precondition** is required before executing an operation, e.g., `quantity > 0`, matching `If-Match`, order in `PENDING`.
- A **metric/SLO** measures service quality (p99 latency, retry rate), not stock correctness.

Never assert only that all responses were `201`: 100 requests can return 201 while inventory goes negative. Nor is checking `available >= 0` sufficient: if two threads both read 3 and both write `available=1`, you end up with **two reservations of 2 each while `available` is 1**—I1 passes, I2 fails. Define and verify a **full set of invariants**, not a single number.

## 3. Concurrent Interleavings That Expose Read–Modify–Write Bugs

### 3.1. Lost Updates and Overselling

Suppose initial stock is 3:

| Time | Transaction T1 – reserve 2 | Transaction T2 – reserve 2 |
| --- | --- | --- |
| t1 | `SELECT available` → 3 | |
| t2 | | `SELECT available` → 3 |
| t3 | Insert reservation A | |
| t4 | | Insert reservation B |
| t5 | `UPDATE inventory SET available=1` | |
| t6 | | `UPDATE inventory SET available=1` |
| t7 | Commit | Commit |

Result: `available=1`, yet two reservations succeeded totaling `4`, violating **quantity conservation**. Simply wrapping two `SELECT`/`UPDATE` statements in `@Transactional` under default isolation does not prevent this interleaving; transactions define commit/rollback scope, whereas **atomic conditional updates** stop the race.

### 3.2. Atomic Compare-and-Swap (CAS) in the Database

In PostgreSQL, deduct stock with **a single conditional statement**:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenant
  AND sku = :sku
  AND available >= :quantity
RETURNING available;
```

If this returns a row, the database evaluated the predicate and decremented atomically under its concurrency control. If zero rows return, stock was insufficient or the SKU/tenant did not match; map the response per policy without computing deltas in memory. The reservation insert and stock update must share **the same transaction**; if inserting the reservation fails, the stock deduction must roll back.

```mermaid
sequenceDiagram
    participant C1 as Client A
    participant C2 as Client B
    participant A as REST API
    participant DB as Database
    par Two distinct intents
        C1->>A: POST qty=2, key=A
        C2->>A: POST qty=2, key=B
    end
    A->>DB: TX A: conditional UPDATE available >= 2
    DB-->>A: A wins, 1 remaining
    A->>DB: TX B: conditional UPDATE available >= 2
    DB-->>A: B updates 0 rows
    A-->>C1: 201 Reservation A
    A-->>C2: 409 Insufficient stock
```

The diagram shows **one valid schedule**, not a promise that A always wins; B could win first, **but no valid schedule lets both reserve 2 when stock is 3**.

### 3.3. Version Checks for Order States

In an approval workflow, include `version` and `state` in the atomic update:

```sql
UPDATE orders
SET state = 'APPROVED', version = version + 1
WHERE id = :id
  AND tenant_id = :tenant
  AND version = :expectedVersion
  AND state = 'PENDING'
RETURNING version;
```

Zero updated rows does not automatically mean `412`: the resource might not exist, belong to another tenant, have a stale version, or be in a non-pending state. After verifying tenant/permissions, distinguish outcomes per policy: `412 Precondition Failed` for mismatched `If-Match`, `409 Conflict` for state-transition conflicts, `404` for hidden/missing resources. If `If-Match` is required and omitted, return `428 Precondition Required`. JPA `@Version` provides optimistic locking, provided exceptions, rollbacks, and HTTP mapping are handled cleanly.

### 3.4. Never Read First and Check Authorization Afterward

SQL predicates must include the **verified tenant**; never take an arbitrary `tenant_id` from query strings or request bodies. Loading an object and checking ownership afterward can still leak data through side effects, logs, or caches. For complex object authorization, evaluate policy before mutating and re-assert conditions at the atomic write to eliminate **time-of-check/time-of-use (TOCTOU)** races.

## 4. Designing Persistence So the Database Blocks Violations

Sound designs never rely solely on `synchronized`, JVM mutexes, or session-local locks. With multiple replicas, a JVM lock on instance A does nothing on instance B. Let the database provide the **linearization point** for mutations, backed by constraints as the final guard.

### 4.1. PostgreSQL Example: Stock, Reservations, Idempotency, and Outbox

```sql
CREATE TABLE inventory (
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    available BIGINT NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, sku)
);

-- Dedicated to POST /api/reservations.
CREATE TABLE reservation_intents (
    tenant_id TEXT NOT NULL,
    actor_subject TEXT NOT NULL,
    idem_key VARCHAR(128) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    http_status INTEGER,
    response_body TEXT,
    location TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, actor_subject, idem_key),
    CHECK (
        (http_status IS NULL AND response_body IS NULL)
        OR (http_status IS NOT NULL AND response_body IS NOT NULL)
    )
);

CREATE TABLE reservations (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    actor_subject TEXT NOT NULL,
    idem_key VARCHAR(128) NOT NULL,
    sku TEXT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL CHECK (
        status IN ('ACTIVE', 'CONFIRMED', 'RELEASED', 'EXPIRED')
    ),
    UNIQUE (tenant_id, actor_subject, idem_key),
    FOREIGN KEY (tenant_id, sku) REFERENCES inventory(tenant_id, sku)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL REFERENCES reservations(id),
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (reservation_id, event_type)
);
```

All SQL here targets **PostgreSQL**; `RETURNING`, `ON CONFLICT`, `JSONB`, and uniqueness locking semantics do not port identically to every database. This is an **illustrative schema**, omitting extra query indexes, partitioning, retention, and audit fields. If one idempotency store covers multiple operations, add `operation_name` to the key and contract; here the table is dedicated to POST reservations.

Defense in depth:

- `CHECK (available >= 0)` blocks negative inventory on any row; **alone, it cannot enforce sum-of-reservations conservation**.
- `UPDATE ... WHERE available >= quantity` performs the **atomic** stock deduction.
- `PRIMARY KEY (tenant, actor, key)` forces competing replicas for the **same intent** through a single key.
- `UNIQUE` on `reservations` adds a second guard against duplicate reservations per key rather than trusting an in-memory map.
- `outbox_events` inserts **in the same transaction** as the reservation; outbox failures roll back stock and reservations too.

### 4.2. One Transaction Wrapping the Entire Mutation

```text
BEGIN
  Claim (tenant, actor, Idempotency-Key) via UNIQUE constraint
  If key already exists:
    verify fingerprint; replay saved outcome or report key reuse conflict
  If new owner:
    UPDATE inventory ... available >= quantity RETURNING ...
    If out of stock: persist 409 outcome for this intent
    If reserved:
      INSERT reservation
      INSERT outbox event
      Persist 201 + Location outcome for idempotency key
COMMIT
```

When 201 reaches the client, the transaction has committed **stock + reservation + outbox + idempotency outcome**. If the JVM dies before `COMMIT`, the DB rolls back (on connection close/recovery) so a retry can re-claim the key. If the JVM dies **after `COMMIT` before sending the response**, retries read the committed outcome instead of creating a second reservation.

Never return `201` and write idempotency records or outbox rows asynchronously afterward: a crash in between breaks I3 or I6. For side effects **outside the database**, this single transaction cannot span external systems; see Section 9.

### 4.3. One Transaction Does Not Guarantee Invariants Automatically

Check these points during code reviews:

1. Every stock write path (APIs, batch jobs, admin tools, expiration workers) must obey the same rules—no direct backdoor updates.
2. Reserve/release/ship flows require conditional state transitions and accurate ledgers; a worker releasing the same reservation twice inflates stock falsely.
3. `SERIALIZABLE` or row locks are valid alternatives when paired with bounded full-transaction retries on serialization failures/deadlocks—never swallow exceptions and claim success.
4. For **multi-row** invariants, choose explicit lock ordering, isolation levels, DB constraints, or serialization strategies. A single-row `CHECK` cannot enforce cross-table totals.

## 5. HTTP Contracts for Both Types of Contention

### 5.1. Two Different Intents: One Can Win

When stock is 3 and two POSTs each request 2 with **distinct idempotency keys**, the contract yields:

```http
HTTP/1.1 201 Created
Location: /api/reservations/8c943060-2c19-42a5-a0c2-7dd0368bd931
Content-Type: application/json

{"id":"8c943060-2c19-42a5-a0c2-7dd0368bd931",
 "sku":"sku-7","quantity":2,"status":"ACTIVE"}
```

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/insufficient-stock",
 "title":"Insufficient stock","status":409,"code":"INSUFFICIENT_STOCK"}
```

The system picks which transaction wins, **but must never confirm both** when stock is insufficient. `409` here is a **business contract choice**, not mandatory for all inventory APIs; invalid inputs such as `quantity=0` should return validation errors (`400`) before hitting the DB.

### 5.2. Same Intent Retried: Replay the Prior Outcome

```http
POST /api/reservations HTTP/1.1
Idempotency-Key: intent-a
Content-Type: application/json

{"sku":"sku-7","quantity":2}
```

If key + fingerprint already recorded 201, replay returns **201 + the same `Location` and body** per contract (some APIs use another status on replay, provided it is **consistent and triggers zero new side effects**). An optional `Idempotency-Replayed: true` header aids diagnostics without being required by HTTP.

**A replayed response is a snapshot from when the original command committed**, not an assertion that the resource remains unchanged today. If the reservation later became `EXPIRED` or `CONFIRMED`, replay may still return the original 201; clients should `GET` the current resource/operation when latest state is needed. Enforce read authorization on both replays and GETs.

If the caller sends the **same key with `quantity=3`**, that is not a valid retry: return `409` (key reused with different payload) and **leave the existing reservation untouched**. Using a different key creates a **new intent** that competes for stock normally.

### 5.3. Uncertain Outcomes and Key Lifecycles

Socket errors, timeouts, or `502`/`504` after POST do not prove the server failed to commit. Clients keep the same key/payload, check resource/operation status if available, or retry within limits **per the API's published idempotency policy**. The server must specify:

- How keys are scoped by tenant, actor, and operation, and who may replay stored results.
- Which method/path, **canonical** body fields, and parameters enter the fingerprint.
- Which successes and business errors are recorded vs `5xx` infrastructure failures that roll back and may be retried.
- How concurrent in-flight duplicates behave: bounded wait, `409`/`425` per contract, or `202` backed by a durable operation.
- How long keys are retained, how expired keys behave, and how stale replays are prevented.

In the code below, a single PostgreSQL transaction **claims the key → processes → persists outcome**; a concurrent duplicate arriving mid-flight **blocks on the unique conflict** and then reads the committed outcome. This relies on `READ COMMITTED` and PostgreSQL uniqueness semantics—do not assume identical behavior across all DBs/drivers or when lock timeouts are shorter than processing time.

## 6. Spring JDBC: A Verifiable Implementation

Uses **Java 17+, Spring Boot 3.x / Spring Framework 6, Spring JDBC `NamedParameterJdbcTemplate`, Jackson, and PostgreSQL**. JDBC makes atomic SQL explicit here; JPA `@Version` or jOOQ work just as well with equivalent transactions, predicates, and constraints.

### 6.1. Service: Claim → Stock CAS → Reservation + Outbox → Persist Outcome

```java
package example.inventory;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

record ReserveCommand(String sku, int quantity) {}
record SavedOutcome(
    int httpStatus, String body, String location, boolean replayed) {}

@Service
public class ReservationService {
    private final NamedParameterJdbcTemplate db;
    private final ObjectMapper mapper;

    public ReservationService(
            NamedParameterJdbcTemplate db, ObjectMapper mapper) {
        this.db = db;
        this.mapper = mapper;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public SavedOutcome reserve(
            String tenant, String actor, String key, ReserveCommand cmd) {
        if (tenant == null || actor == null
                || tenant.isBlank() || actor.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Missing identity");
        }
        if (cmd == null || cmd.sku() == null
                || cmd.quantity() < 1 || cmd.quantity() > 100
                || !cmd.sku().matches("[A-Za-z0-9_-]{1,64}")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid reservation request");
        }

        String hash = fingerprint(cmd);
        var args = new MapSqlParameterSource()
            .addValue("tenant", tenant)
            .addValue("actor", actor)
            .addValue("key", key)
            .addValue("hash", hash)
            .addValue("sku", cmd.sku())
            .addValue("qty", cmd.quantity());

        // PostgreSQL UNIQUE index arbitrates concurrent retries with the same key.
        List<Integer> claimed = db.query("""
            INSERT INTO reservation_intents
                (tenant_id, actor_subject, idem_key, request_hash)
            VALUES (:tenant, :actor, :key, :hash)
            ON CONFLICT (tenant_id, actor_subject, idem_key)
                DO NOTHING
            RETURNING 1
            """, args, (rs, row) -> rs.getInt(1));

        if (claimed.isEmpty()) {
            // Under READ COMMITTED, once the owning transaction commits,
            // this SELECT observes the final outcome for the duplicate key.
            return Objects.requireNonNull(db.queryForObject("""
                SELECT request_hash, http_status, response_body, location
                FROM reservation_intents
                WHERE tenant_id = :tenant AND actor_subject = :actor
                  AND idem_key = :key
                """, args, (rs, row) -> {
                    if (!hash.equals(rs.getString("request_hash"))) {
                        throw new ResponseStatusException(HttpStatus.CONFLICT,
                            "Idempotency-Key reused with different request");
                    }
                    String body = rs.getString("response_body");
                    if (body == null) {
                        throw new IllegalStateException(
                            "Incomplete idempotency outcome");
                    }
                    return new SavedOutcome(
                        rs.getInt("http_status"), body,
                        rs.getString("location"), true);
                }));
        }

        // Statement locks row and re-evaluates WHERE under contention.
        List<Long> remaining = db.query("""
            UPDATE inventory
            SET available = available - :qty
            WHERE tenant_id = :tenant AND sku = :sku
              AND available >= :qty
            RETURNING available
            """, args, (rs, row) -> rs.getLong(1));

        if (remaining.isEmpty()) {
            // Contract choice here: persist insufficient-stock business error.
            String problem = json(Map.of(
                "type", "https://api.example.test/problems/insufficient-stock",
                "title", "Insufficient stock",
                "status", 409,
                "code", "INSUFFICIENT_STOCK"));
            return finish(args, 409, problem, null, false);
        }

        UUID reservationId = UUID.randomUUID();
        args.addValue("rid", reservationId);
        db.update("""
            INSERT INTO reservations
                (id, tenant_id, actor_subject, idem_key,
                 sku, quantity, status)
            VALUES (:rid, :tenant, :actor, :key,
                    :sku, :qty, 'ACTIVE')
            """, args);

        args.addValue("eventId", UUID.randomUUID())
            .addValue("event", json(Map.of(
                "reservationId", reservationId.toString(),
                "sku", cmd.sku(),
                "quantity", cmd.quantity())));
        db.update("""
            INSERT INTO outbox_events
                (id, reservation_id, event_type, payload_json)
            VALUES (:eventId, :rid, 'ReservationCreated',
                    CAST(:event AS jsonb))
            """, args);

        String location = "/api/reservations/" + reservationId;
        String body = json(Map.of(
            "id", reservationId.toString(),
            "sku", cmd.sku(),
            "quantity", cmd.quantity(),
            "status", "ACTIVE"));
        return finish(args, 201, body, location, false);
    }

    private SavedOutcome finish(MapSqlParameterSource args, int status,
            String body, String location, boolean replayed) {
        args.addValue("code", status)
            .addValue("body", body)
            .addValue("location", location);
        int updated = db.update("""
            UPDATE reservation_intents
            SET http_status = :code,
                response_body = :body,
                location = :location
            WHERE tenant_id = :tenant AND actor_subject = :actor
              AND idem_key = :key
            """, args);
        if (updated != 1) throw new IllegalStateException(
            "Idempotency outcome not persisted");
        return new SavedOutcome(status, body, location, replayed);
    }

    private String json(Object value) {
        try {
            return mapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize outcome", ex);
        }
    }

    private static String fingerprint(ReserveCommand cmd) {
        // SKU is validated not to contain newlines; method + path fixed here.
        String canonical = "POST\n/api/reservations\n"
            + cmd.sku() + "\n" + cmd.quantity();
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
}
```

Crucially, `finish`, reservation insert, and outbox insert all run inside **one Spring-managed transaction** invoked via an external bean proxy. Spring commits before the controller receives the return value and writes the HTTP response. Never instantiate `new ReservationService(...)` manually in a controller or call a `@Transactional` method internally expecting proxy interception.

**Specific idempotency design choice here:** `409 INSUFFICIENT_STOCK` is persisted and replayed. Thus, even if stock is later replenished, retrying the **same key** still returns the prior `409`; submitting a **new intent** requires a fresh key. Infrastructure failures—DB timeouts, serialization errors, crashes, or outbox insert exceptions—**roll back** and store no uncommitted 201 or 409. Other systems may cache different error classes, provided the policy is documented and tested.

**Scope limitation:** uniqueness in `reservation_intents` protects concurrency within one PostgreSQL database. With sharded databases or active-active multi-region setups, ensure a key scope routes to **one sufficiently consistent authority**; separate unique constraints across two independent DBs do not stop cross-region double commits.

### 6.2. Controller: Authentication, Validation, and Status Replay

```java
package example.inventory;

import java.util.regex.Pattern;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/reservations")
class ReservationController {
    private static final Pattern KEY =
        Pattern.compile("[A-Za-z0-9._:-]{1,128}");
    private final ReservationService service;

    ReservationController(ReservationService service) {
        this.service = service;
    }

    @PostMapping(consumes = "application/json")
    ResponseEntity<String> reserve(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody ReserveCommand body,
            @AuthenticationPrincipal Jwt jwt) {
        if (jwt == null || jwt.getSubject() == null) {
            throw new org.springframework.web.server.ResponseStatusException(
                HttpStatus.UNAUTHORIZED);
        }
        if (!KEY.matcher(key).matches()) {
            throw new org.springframework.web.server.ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid Idempotency-Key");
        }
        String tenant = jwt.getClaimAsString("tenant_id");
        SavedOutcome result =
            service.reserve(tenant, jwt.getSubject(), key, body);

        var response = ResponseEntity.status(result.httpStatus())
            .contentType(result.httpStatus() >= 400
                ? MediaType.valueOf("application/problem+json")
                : MediaType.APPLICATION_JSON)
            .header("Idempotency-Replayed",
                Boolean.toString(result.replayed()))
            .header(HttpHeaders.CACHE_CONTROL, "no-store");
        if (result.location() != null) {
            response.header(HttpHeaders.LOCATION, result.location());
        }
        return response.body(result.body());
    }
}
```

In production, the security filter chain must require a JWT access token with the **right audience** and reservation scope; extract `tenant_id`/`sub` from the **verified** token, never from request bodies or custom headers. Returning raw `String` JSON replays the exact stored bytes; alternatively, serialize DTOs with equivalent semantics.

Missing/null `@RequestBody` and malformed schemas must fail cleanly before mutation; the service checks `sku` and `quantity`, while production also configures Bean Validation, max body bytes, and charset enforcement. Unsupported `Content-Type` returns `415`, and oversized bodies return `413` per config. Keys should have high entropy without sensitive data; **a key is not an access token**, and caller permissions on the resource must still be checked.

## 7. Concurrency Testing: Proving State, Not Just Status Codes

Meaningful concurrency tests run **competing calls against the same real database**, each in its own service transaction, and inspect **committed final state**. `MockMvc` with mocked repositories hides SQL races; annotating the test method itself with `@Transactional` leaves fixture rows uncommitted so worker threads cannot see them, producing misleading results.

### 7.1. Real PostgreSQL with Testcontainers and JUnit 5

Uses Spring Boot Test, Spring JDBC, `org.testcontainers:postgresql`, and `org.testcontainers:junit-jupiter`. Assumes Section 4 DDL is applied via **test migrations / Flyway** before `@BeforeEach`. Never run against H2 and assume identical `ON CONFLICT` and row-locking behavior.

```java
package example.inventory;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.containers.PostgreSQLContainer;

@SpringBootTest
@Testcontainers
class ReservationConsistencyIT {
    @Container
    static final PostgreSQLContainer<?> PG =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", PG::getJdbcUrl);
        properties.add("spring.datasource.username", PG::getUsername);
        properties.add("spring.datasource.password", PG::getPassword);
    }

    @Autowired ReservationService service;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void resetStock() {
        // Test is NOT @Transactional: fixture must commit
        // before worker threads start.
        jdbc.execute("""
            TRUNCATE TABLE outbox_events, reservations,
              reservation_intents, inventory
            """);
        jdbc.update("""
            INSERT INTO inventory(tenant_id, sku, available)
            VALUES ('tenant-A', 'sku-7', 3)
            """);
    }

    @Test
    void tenDifferentIntentsCannotOversellThreeUnits() throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(10);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<SavedOutcome>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < 10; i++) {
                final int n = i;
                futures.add(pool.submit(() -> {
                    start.await();
                    return service.reserve(
                        "tenant-A", "alice", "intent-" + n,
                        new ReserveCommand("sku-7", 1));
                }));
            }
            start.countDown();

            int created = 0;
            int conflicts = 0;
            for (Future<SavedOutcome> future : futures) {
                int status = future.get(15, TimeUnit.SECONDS).httpStatus();
                if (status == 201) created++;
                if (status == 409) conflicts++;
            }
            assertEquals(3, created);
            assertEquals(7, conflicts);
            assertEquals(0L, stock());
            assertEquals(3L, activeReserved());
            assertEquals(3L, count("reservations"));
            assertEquals(3L, count("outbox_events"));
            assertEquals(10L, count("reservation_intents"));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    private long stock() {
        return jdbc.queryForObject("""
            SELECT available FROM inventory
            WHERE tenant_id='tenant-A' AND sku='sku-7'
            """, Long.class);
    }

    private long activeReserved() {
        Number sum = jdbc.queryForObject("""
            SELECT COALESCE(SUM(quantity), 0) FROM reservations
            WHERE tenant_id='tenant-A' AND sku='sku-7'
              AND status='ACTIVE'
            """, Number.class);
        return sum.longValue();
    }

    private long count(String table) {
        // Call only with fixed internal table names, never HTTP input.
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM " + table, Long.class);
    }
}
```

`CountDownLatch` starts threads **closely together**, though it does not force transactions to pause at identical SQL statements. Treat this as a valuable **concurrent invariant test**, not exhaustive proof of all interleavings. Run repeatedly in CI/stress suites, pair with repository-level barriers/fault hooks to force critical schedules, and keep **DB constraints** as the ultimate safety net.

DB fixture note: `TRUNCATE` and `COUNT(*)` here must not run concurrently with other tests sharing the same container; configure test isolation appropriately. Never build dynamic SQL from user input as in `count(table)`.

### 7.2. Same Key Submitted Concurrently: One Logical Reservation

With starting stock 3, send 8 concurrent requests sharing **the same tenant/actor/key/payload**. Expected outcome per Section 5:

- All 8 responses represent **one** reservation with identical ID/body/`Location` (here all return `201`: one original and seven replays).
- `COUNT(reservations)=1`, `COUNT(outbox_events)=1`, `COUNT(reservation_intents)=1`, `available=1`, total active reserved `2`.
- No transaction left stuck in an incomplete `PENDING` claim after all calls finish.

Test snippet inside `ReservationConsistencyIT` using `start` and an executor as in Section 7.1:

```java
List<SavedOutcome> results = runConcurrently(8,
    () -> service.reserve("tenant-A", "alice", "same-key",
        new ReserveCommand("sku-7", 2)));

assertTrue(results.stream().allMatch(r -> r.httpStatus() == 201));
assertEquals(1,
    results.stream().map(SavedOutcome::body).distinct().count());
assertEquals(1L, count("reservations"));
assertEquals(1L, count("outbox_events"));
assertEquals(1L, count("reservation_intents"));
assertEquals(1L, stock());
assertEquals(2L, activeReserved());
```

`runConcurrently` is not a JUnit built-in; add this helper to `ReservationConsistencyIT` to make the snippet runnable:

```java
private static List<SavedOutcome> runConcurrently(
        int n, Callable<SavedOutcome> work) throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(n);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<SavedOutcome>> futures = new ArrayList<>();
    try {
        for (int i = 0; i < n; i++) {
            futures.add(pool.submit(() -> {
                start.await();
                return work.call();
            }));
        }
        start.countDown();
        List<SavedOutcome> results = new ArrayList<>();
        for (Future<SavedOutcome> f : futures) {
            results.add(f.get(15, TimeUnit.SECONDS));
        }
        return results;
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
```

Never use `Thread.sleep` to "prove" race handling. If an implementation commits a separate `IN_PROGRESS` status, concurrent duplicates may receive `409` or `202` per contract, yet must still prove **at most one side effect**.

### 7.3. Testing Across Multiple Replicas and Partitions

A JVM-local `synchronized` lock passes single-process tests while failing across two replicas sharing a DB. Run integration tests against **two separate service instances** hitting the authoritative DB/partition, verifying both key uniqueness and stock deduction. For multi-region **active-active multi-writer** deployments, specify global anti-double-claim coordination or home-region affinity for keys/stock; single-PostgreSQL tests do not validate multi-region designs.

## 8. Verifying Retries: Replaying Outcomes After Lost Responses

### 8.1. Lost Response After Commit Is Not a Business Failure

Actual sequence:

```text
Client POST (key=intent-42)
  └─ API claims key, deducts stock, writes reservation/outbox, saves 201, COMMITS
       └─ proxy drops the 201 response
Client sees unknown outcome: UNKNOWN
Client retries POST with same key + payload
  └─ API returns saved body/Location; DOES NOT deduct stock a second time
```

This differs fundamentally from "server failed to reach DB and rolled back." Even though the client sees an identical timeout, committed state **may differ**. Idempotency records turn valid retries into **observations of one logical operation**, never relying on `Thread.sleep` or in-memory flags to guess.

Additional tests for `ReservationConsistencyIT` (real DB, starting stock 3):

```java
@Test
void retryAfterLostResponseReplaysSameResult() {
    ReserveCommand body = new ReserveCommand("sku-7", 2);

    // Simulate lost HTTP response: server committed, client discards result.
    SavedOutcome committed = service.reserve(
        "tenant-A", "alice", "intent-42", body);
    SavedOutcome replay = service.reserve(
        "tenant-A", "alice", "intent-42", body);

    assertEquals(201, committed.httpStatus());
    assertEquals(201, replay.httpStatus());
    assertFalse(committed.replayed());
    assertTrue(replay.replayed());
    assertEquals(committed.body(), replay.body());
    assertEquals(committed.location(), replay.location());
    assertEquals(1L, stock());
    assertEquals(2L, activeReserved());
    assertEquals(1L, count("reservations"));
    assertEquals(1L, count("outbox_events"));
}

@Test
void sameKeyWithDifferentPayloadIsNotAnotherOperation() {
    service.reserve("tenant-A", "alice", "intent-42",
        new ReserveCommand("sku-7", 2));

    var error = assertThrows(
        org.springframework.web.server.ResponseStatusException.class,
        () -> service.reserve("tenant-A", "alice", "intent-42",
            new ReserveCommand("sku-7", 1)));

    assertEquals(409, error.getStatusCode().value());
    assertEquals(1L, stock());
    assertEquals(1L, count("reservations"));
    assertEquals(1L, count("outbox_events"));
}
```

The first test **simulates HTTP loss** after service commit; to exercise real socket drops, route through a mock HTTP proxy/WireMock or test gateway configured to sever the response **after the server finishes**, then retry with the same key. The second proves fingerprints block **repurposing** an existing key. Document exactly which fields, schema versions, and canonicalizations enter the fingerprint—never hash raw JSON bytes where whitespace or key order alters equivalence when the domain treats them as identical.

### 8.2. Crash Before Commit Must Roll Back *Everything*

Fault-injection sequence inside the transaction:

```text
Claim idempotency key
UPDATE inventory (available: 3 -> 1)
INSERT reservation
<fault: exception before writing outbox>
ROLLBACK
```

After rollback, tests must observe `available=3`, `reservations=0`, `outbox_events=0`, and `reservation_intents=0`. Retrying with the **same key** once infrastructure recovers must be able to claim the key and create the reservation cleanly. If any table still retains partial rows after rollback, your transaction boundary or propagation is broken.

Inject a **test-only failpoint** interface (e.g., `afterReservationPersisted()` throwing `RuntimeException`) or trigger a constraint violation on outbox insert in tests—never ship random-fault switches into production. Avoid `@Transactional(propagation = REQUIRES_NEW)` for persisting idempotency state without dedicated recovery: an idempotency row committed outside the rolled-back business transaction can get stranded in `PENDING`.

### 8.3. Same Key While the Initial Request Is Still In Flight

In PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING` on a unique index **blocks waiting for the owning transaction to finish**. If processing is slow, duplicate requests tie up threads and connections waiting on locks. Enforce lock/query timeouts and concurrency caps; if waiting is unacceptable, switch to an explicit **durable `PENDING` operation resource**, process via workers, and return `202 + Location`.

Never return `202` for a temporary `PENDING` idempotency row sitting inside an *uncommitted* transaction: clients cannot look it up yet. Nor return `201` before the mutation + response snapshot commits. Long-running operations need a dedicated **state machine** (`RECEIVED → PROCESSING → SUCCEEDED/FAILED`), lease/recovery sweepers, and a status GET endpoint.

### 8.4. Verifying from the HTTP Layer

`MockMvc` tests against `POST /api/reservations` with valid token fixtures verify `201`, `Location`, and replay headers, though `MockMvc` tests races accurately only when **real services, repositories, and DB transactions** run underneath. `MockMvc.with(jwt())` does not verify real JWT signatures or audiences; pair it with end-to-end HTTP integration tests using a test issuer/keys and real resource-server decoding.

```http
POST /api/reservations HTTP/1.1
Authorization: Bearer <synthetic-valid-token>
Idempotency-Key: intent-42
Content-Type: application/json

{"sku":"sku-7","quantity":2}
```

Second response under this example's policy:

```http
HTTP/1.1 201 Created
Location: /api/reservations/8c943060-2c19-42a5-a0c2-7dd0368bd931
Idempotency-Replayed: true
Content-Type: application/json
Cache-Control: no-store

{"id":"8c943060-2c19-42a5-a0c2-7dd0368bd931",
 "sku":"sku-7","quantity":2,"status":"ACTIVE"}
```

Do not rely on formatting or JSON field order to validate replay. Assert **matching ID, status, `Location`, database row counts, and stock levels**.

## 9. Side Effects: Transactional Outbox Does Not Mean Exactly-Once Delivery

With Section 4's schema, inserting reservation + outbox **in the same transaction** prevents "stock deducted with no event emitted." Still, delivering from the outbox to Kafka, RabbitMQ, or webhooks has a failure window:

1. Worker reads an unpublished outbox event.
2. Worker publishes the message successfully.
3. Worker crashes **before recording `published_at`**.
4. Worker restarts and publishes **the exact same event again**.

Thus, outboxes typically deliver **at-least-once**, not end-to-end exactly-once. Assign a stable `eventId` per outbox row and enforce consumer idempotency:

```sql
CREATE TABLE inbox_consumed_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    consumed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Consumers claim `(consumer_name, event_id)` and apply state mutations **in the same consumer DB transaction**, ignoring duplicates safely. If the consumer calls an external provider, the DB inbox and external call **do not share a transaction**, so you still need provider idempotency keys or reconciliation workflows. Never confuse "consumer received two identical messages" with "business operation must run twice."

### 9.1. Expiring/Releasing Reservations Also Needs CAS

Suppose a reservation is `ACTIVE` while an expiration worker tries to expire it and a checkout request tries to confirm it concurrently. Never do:

```text
Worker A: SELECT status=ACTIVE
Worker B: SELECT status=ACTIVE
Worker A: UPDATE status=EXPIRED; add stock back
Worker B: UPDATE status=CONFIRMED
```

That both restores stock and confirms the sale. Instead, use a **conditional transition**:

```sql
UPDATE reservations
SET status = 'EXPIRED'
WHERE id = :reservationId
  AND tenant_id = :tenant
  AND status = 'ACTIVE'
RETURNING sku, quantity;
```

Only the transaction that updates one row adds stock back **in the same transaction**:

```sql
UPDATE inventory
SET available = available + :quantity
WHERE tenant_id = :tenant AND sku = :sku;
```

`ACTIVE → CONFIRMED` must likewise CAS on `status='ACTIVE'`. Across concurrent expirers, only one wins and restores stock **once**. Where event ordering matters, add monotonic versions, event sequences, and state checks before applying. Test **confirm vs expire** under a concurrency barrier and assert valid final state plus stock-conservation accounting for sold vs released units.

## 10. When Invariants Depend on State and ETags, Retries Must Respect Preconditions

Updating an existing resource can use **strong ETags** and `If-Match` to prevent lost updates:

```http
GET /api/orders/ord-42 HTTP/1.1
Authorization: Bearer <synthetic-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{"id":"ord-42","state":"PENDING","version":7}
```

Client sends PATCH:

```http
PATCH /api/orders/ord-42 HTTP/1.1
Authorization: Bearer <synthetic-token>
If-Match: "order-v7"
Idempotency-Key: approve-intent-42
Content-Type: application/json

{"state":"APPROVED"}
```

A new `PATCH` carrying a stale version receives `412` per contract—or `428` if preconditions are mandatory and `If-Match` is omitted. **Never** accept weak ETags (`W/"..."`) for `If-Match`, since `If-Match` mandates strong comparison. ETags validate the **client-observed representation**, so APIs supporting multiple representations must construct validators matching their contract rather than assuming one internal version covers all media types.

### 10.1. Same HTTP Precondition, Two Competing Intents

Two clients both read `"order-v7"`:

```text
T1: PATCH If-Match="order-v7" -> atomically UPDATE version 7 -> 8
T2: PATCH If-Match="order-v7" -> affected rows = 0
```

Under an invariant of "at most one approval decision from `PENDING`," T2 must never overwrite the freshly committed state. A DB CAS on `(tenant, id, expectedVersion, expectedState)` guards the write; after both PATCHes finish, tests must confirm **only one transition/event** and a single version increment.

### 10.2. Retrying an Already-Committed Intent Is Not a New PATCH

Suppose T1 commits and the client loses the response; the client retries with the **same `Idempotency-Key` and a fingerprint including the original `If-Match`**. If the server stored the outcome, it can replay the stored success after verifying it matches the prior request and that the caller still holds read authorization. Never **re-execute PATCH** and return `412` merely because the ETag is now `"order-v8"` if the idempotency contract promises replay. HTTP semantics also allow returning 2xx when a precondition fails **only when verifying the exact user-agent change already succeeded earlier**—never guess based on similar-looking state.

If the client uses a **new key**, that is a new request carrying a stale `If-Match` and must follow `412` policy. Same key with altered body or validator triggers a key conflict; never merge two intents just because both targeted `APPROVED`.

### 10.3. Multi-Row Races and Isolation Levels

Not every invariant fits inside `UPDATE ... WHERE available >= qty`. For instance, "each tenant has **at most one** active primary approver" can suffer **write skew** when two transactions both observe "no primary approver" and insert two separate rows. Mitigations include:

```sql
CREATE UNIQUE INDEX one_active_primary_approver_per_tenant
ON approvers (tenant_id)
WHERE role = 'PRIMARY' AND active = true;
```

Alternatively, lock an aggregate root row, or use `SERIALIZABLE` isolation with proper retries on serialization failures. Never treat `@Transactional` or `READ_COMMITTED` as sufficient for arbitrary cross-row predicates. On deadlocks or serialization exceptions, retry the **entire transaction** within budget while keeping the same business intent and idempotency key—never retry individual SQL statements piecemeal.

## 11. Cross-Service Invariants: No Single Shared COMMIT

Because Order API, Inventory API, and Payment Provider are **three independent transaction authorities**, `@Transactional` in Order Service alone cannot ensure cross-system atomicity.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant I as Inventory API
    participant P as Payment provider
    C->>O: POST order (Idempotency-Key)
    O->>O: COMMIT order intent + outbox
    O->>I: Reserve stock (stable operation key)
    I-->>O: 201 reservation
    O->>P: Charge (stable provider key)
    P--xO: Response lost
    Note over O,P: Charge may have committed at provider
    O->>P: GET payment status / replay same key
    P-->>O: Processed result
    O->>O: State transition + outbox in local transaction
    O-->>C: Order status resource
```

When a charge call times out, **never** give up or re-charge using a fresh key. A Saga transitions through `PENDING → RESERVING → PAYMENT_PENDING → CONFIRMED` or `FAILED/COMPENSATING`, with explicit retries, compensations, and reconciliation jobs. *Compensation* (such as releasing a reservation) is a **new business action** that can itself fail, not a multi-DB rollback.

### 11.1. Transaction Invariants vs Convergence Invariants

Distinguish:

- **Safety invariants that must always hold**: never double-charge one logical payment intent; never let an unowned tenant create a reservation; never allow negative stock in the authoritative DB.
- **Eventual invariants**: once systems recover and finish processing, order/payment/reservation must converge to a valid combined state. Do not demand replicas match instantaneously mid-flight; instead verify workflows eventually settle cleanly or enter reconciliation.

An order sitting temporarily in `PAYMENT_PENDING` is normal, not an immediate error. Yet if past a committed deadline a captured charge still lacks a matching order or refund, that is a **convergence violation** requiring alerts and reconciliation—never mask it behind `202` forever.

### 11.2. Verify Side Effects at the Authoritative System

Seeing one local row in Order API **does not prove** the payment provider did not double-charge. Test against:

1. A provider sandbox/contract with real idempotency keys; induce post-commit timeouts, same-key retries, and status queries.
2. Killing the outbox publisher after publish before ACK; verify consumers deduplicate repeated events.
3. Out-of-order event delivery; verify state machines never step backward from `CONFIRMED` to `PENDING`.
4. Failed and retried compensations; verify stock is never restored twice and refunds never double-issue.
5. Repeatedly running reconciliation jobs; verify they remain **idempotent** by business key.

**Exactly-once** inside one component never implies an exactly-once **business side effect** spanning DBs, brokers, and providers. Enforce keys, constraints, transaction boundaries, and reconciliation at every authority.

## 12. Security and Operations Are Part of Consistency

### 12.1. Idempotency Is Not Access Control

Knowing an `Idempotency-Key` **must never** grant access to another user's outcome. The example scopes keys by `(tenant_id, actor_subject, idem_key)` because sharing raw keys globally across tenants risks both collisions and cross-user response leaks. If a workflow allows multiple services in a group to replay an operation, design an explicit **service principal / authorization policy** instead of dropping `actor_subject` casually.

Order security checks properly:

1. Validate token: signature, issuer, expiry, **audience**, and required scopes.
2. Check tenant/actor, creation permission, and resource read access **even before replaying a stored response**.
3. Validate quantity, SKU, content type, and key length/format; apply rate limits and per-principal quotas.
4. Claim/replay keys and run mutations at the **authoritative transaction**.
5. Return only permitted DTOs/Problem Details; never expose DB rows, outbox payloads, SQL, tokens, or raw keys in logs.

If an actor's permissions are revoked between the original request and a retry, an idempotency record **must not override current authorization decisions**. On sensitive APIs, deny replay rather than returning cached bodies; document and test this policy. Never cache responses under global keys lacking tenant/actor isolation; use `Cache-Control: no-store` or matching cache policies.

### 12.2. Key-Exhaustion Attacks, Retention, and Expiration

An authenticated attacker can flood millions of random keys to bloat `reservation_intents`, hold locks, or spam `409`s. Limit request bytes, in-flight concurrency per actor, rate/quotas, lock wait times, and pool saturation; define retention, partitioning/archival, and alerts on long-pending records.

**Deleting keys after TTL is a business decision**, not mere housekeeping. If a client retries an expired key after TTL, the unique index no longer blocks duplicates. Contracts must define the replay window and how late retries behave (e.g., authoritative lookup or rejecting stale keys) based on side-effect risk. Never keep keys solely in RAM expecting them to survive restarts or deploys.

### 12.3. Audit Invariants and Sensitive Data

Useful audit events capture `reservationId`, normalized actor/tenant, state transitions, `eventId`, outcome (`CREATED/CONFLICT/REPLAYED`), trace/transaction correlation, and timestamps. Never log raw JWTs, payment request bodies, PII, or full idempotency keys; use keyed hashes or controlled internal IDs for correlation. Logs and metrics are **never authoritative sources** of stock state.

When serving GETs from shadow reads or replicas, accept that replicas **may lag behind the latest commit** per your consistency model. All primary writes must target the authoritative database, and clients need a defined read path for post-POST status—never inspect a lagging replica and conclude a transaction was lost.

## 13. Verification Matrix and Release Gates

| Case | Fault / Concurrent Schedule | Mandatory Evidence After Transactions Finish |
| --- | --- | --- |
| **C1** | 10 distinct keys compete for stock 3, qty 1 each | Exactly 3 reservations / 3 outbox rows, 7 conflicts, stock 0 |
| **C2** | 8 concurrent POSTs with identical key/body | 1 reservation, 1 intent, 1 outbox, identical logical result |
| **C3** | Same key with changed quantity/SKU/`If-Match` | Key conflict; no further stock mutation |
| **C4** | COMMIT succeeds, proxy drops response | Retry with same key replays prior outcome; no duplicate side effects |
| **C5** | Exception between stock update and outbox insert | **All** stock/reservation/intent/outbox changes rolled back |
| **C6** | 2 expirers race to release 1 reservation | One transition and one stock restoration |
| **C7** | Confirm and expire race on 1 reservation | Exactly one transition wins; stock/ledger consistent |
| **C8** | Two PATCHes share the same strong ETag | One update commits; the newer contender gets `412`/conflict |
| **C9** | Tenant A user tries to replay Tenant B's key/resource | Blocked from reading/mutating B's data, including cached outcomes |
| **C10** | Outbox publishes, worker crashes before ACK | Redelivery occurs; consumer deduplicates to one logical side effect |
| **C11** | Provider charges successfully, socket times out | Reconciles/retries with same provider key; zero double charges |
| **C12** | Idempotency key expires / replica restarts | Side effects never replay outside published policy |

### 13.1. Post-Commit Data Assertions

Tests can check conservation in one query (on fixtures **with no restocks/shipments/expirations**):

```sql
SELECT i.available,
       COALESCE(SUM(r.quantity)
           FILTER (WHERE r.status = 'ACTIVE'), 0) AS reserved
FROM inventory i
LEFT JOIN reservations r
  ON r.tenant_id = i.tenant_id AND r.sku = i.sku
WHERE i.tenant_id = 'tenant-A' AND i.sku = 'sku-7'
GROUP BY i.available;
```

With `initial stock = 3`, assert both `available >= 0` **and** `available + reserved = 3`. While work is still running, wait for all futures/transactions to complete or pin a clean snapshot; never query mid-flight and assume final state. Likewise, check **row/outbox/unique event counts** to catch duplicate side effects invisible to HTTP status assertions.

### 13.2. False-Positive Test Pitfalls Easily Missed

- Mocking `ReservationRepository.reserve(...)` to return 201 for all threads: tests zero SQL locks, unique constraints, or isolation semantics.
- Single-threaded sequential calls: verifies basic replay, not concurrent duplicate key claims.
- Running on H2 and extrapolating to PostgreSQL, or failing to commit fixture data before launching worker threads.
- Asserting only `available >= 0`: misses lost-update over-reservations.
- Asserting only `COUNT(reservations)=1`: outbox events might still duplicate or idempotency rows fail to store responses.
- Trying to induce races with `Thread.sleep(50)`: can pass thousands of runs without hitting the failing schedule.
- Ignoring mutation paths from background expirers, support tools, compensation jobs, and message consumers.
- Testing only `MockMvc.with(jwt())` and assuming issuer/audience/signature validation is covered.

**Release gate:** if tests C1/C2/C4/C5/C6/C7/C9/C11 lack authoritative verification or fail, do not ship high-risk write flows simply because happy-path API contract tests pass. Any remaining exceptions need an owner and explicit residual-risk sign-off—never disable failing tests to turn CI green.

### 13.3. Consistency Metrics and Alerts

Track `idempotency_claim_created`/`replayed`/`key_conflict`, DB unique conflicts, serialization/deadlock retries, zero-row stock CAS updates, side-effect deduplications, outbox backlogs, event redeliveries, and reconciliation lag. Use bounded-cardinality labels (operation/route template, outcome, tenant tier)—never raw keys or bodies. Alert whenever periodic invariant checks detect an **invariant violation**, an outbox stalls, or one logical payment maps to multiple provider charges.

On a production invariant breach, **halt further corrupt writes**, preserve audit logs, reconcile, and repair data carefully. Never paper over symptoms with `UPDATE inventory SET available=0 WHERE available<0`; that fails to restore ledger and reservation accuracy.

## 14. Case-Study Exercise: How Do You Prove Double Reservation Never Happens?

**Prompt:** `tenant-A` has 5 units of `sku-7`. Alice submits key `K-A` for 3 units; Bob submits key `K-B` for 3 units nearly simultaneously. Suppose Alice's transaction wins and **COMMITS**, then her 201 response drops. Next, Alice retries `K-A` with the same payload, and then sends the **same key** with quantity 1. An expiration worker receives **two duplicate events** to expire Alice's reservation at the exact moment another worker tries to confirm it.

Design and verify:

1. HTTP status codes and resulting stock/reservation state after the two competing intents.
2. Retry outcomes after the lost response and after changing payload on the same key.
3. CAS SQL so only one of expire vs confirm wins, and valid stock restoration counts.
4. Multi-threaded tests against a real DB, including expected DB/outbox/inbox rows.
5. When Payment Provider charged yet timed out, what rule prevents double charging?
6. A scenario where two requests both return `200/201` yet violate invariants—which assertion catches it?

**Solution Hints:** Once Alice commits, `available=2`, one `ACTIVE` reservation of 3, and one outbox event exist; Bob cannot reserve 3 and receives a conflict per contract. Retrying `K-A` with the same body replays **the original 201 outcome** with the same ID/Location and no further stock reduction; changing quantity to 1 on `K-A` is rejected with key-conflict `409`. Expire vs confirm both CAS on `status='ACTIVE'` so one wins: if expire wins, add 3 back (`available=5`); if confirm wins, do not release stock and account for the 3 confirmed units in conservation equations. Duplicate expiry events must never add 6; consumer inbox or conditional transitions block it. For payments, use a **stable provider idempotency key** and status lookups/reconciliation—never mint a new charge on timeout.

**Self-check:** Can you explain why unique keys only deduplicate **the same intent**, whereas stock CAS arbitrates **different intents** competing for quantity? Confusing those two produces endpoints that look "idempotent" on paper yet still oversell.

## 15. Conclusion and References

**Verifying business invariants** means proving state assertions **hold after every committed transaction**, even under concurrent requests, client retries, dropped responses, worker crashes, or redelivered events. Correct HTTP codes are necessary but insufficient: inspect the **authoritative database, outboxes, external side effects, and authorization policies**.

Core principles:

- **CAS, unique constraints, and transactions** preserve correctness at the source database.
- **Idempotency keys, fingerprints, and durable outcomes** collapse valid retries onto one logical operation.
- **Outboxes, consumer deduplication, and reconciliation** control side effects beyond local transactions.
- **Concurrency and fault-injection tests** verify state and side-effect counts, not only status codes.
- **Authorization and tenant scoping** apply identically to initial writes and subsequent replays.

References: [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (preconditions, HTTP statuses, and idempotent methods); [RFC 9457 – Problem Details](https://www.rfc-editor.org/rfc/rfc9457); [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html); [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) and [Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

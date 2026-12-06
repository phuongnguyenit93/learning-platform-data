# Testing Duplicate Prevention on Retry After Timeout

## 1. A Timeout Does Not Answer “Did the Server Write?”

A customer sends `POST /v1/orders` to place an order. The primary database commits order `o-42`, but the network connection drops **before the client receives `201 Created`**. The client observes only a timeout and retries the request. If the server executes INSERT again, the customer gets two orders despite intending only one.

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant A as REST API
    participant D as Primary DB
    C->>A: POST /v1/orders + Idempotency-Key K
    A->>D: INSERT order + ledger K (single transaction)
    D-->>A: COMMIT succeeded
    Note over A,C: Response lost / client timeout
    C--xA: Never receives 201
    C->>A: Retry POST with same key K and payload
    A->>D: Look up ledger K by actor/tenant/operation
    D-->>A: COMPLETED + stored outcome
    A-->>C: Replay 201 + same Location/body
    Note over C,D: Only one order created
~~~

**A timeout is a caller-side observation, not a transaction outcome.** It can occur before the request reaches the server, during processing, after commit, or on the response return path. Never assume “timeout means rollback”, and never retry with a new key for the same business intent.

This lesson belongs to the **Testing** chapter of the **INTEGRATION_API_REST** module: covering REST resources, URIs, HTTP methods/statuses, data contracts, pagination/caching, idempotency, OpenAPI, authentication, authorization, error handling, and Java/Spring testing. The focus here is **proving duplicate prevention under fault injection and concurrency**, rather than merely attaching a header and calling an endpoint twice.

After this lesson, you will know how to design side-effect test oracles, build persistent ledger/transaction schemas, simulate pre-commit and post-commit faults, test retries with same key / different payloads, race conditions, downstream failures, and incorporate these scenarios into Spring Boot/JUnit/HTTP integration tests.

## 2. Precisely Defining Invariants and Retry Contracts

A meaningful test begins with **what must always hold true**:

> Within a `(tenant, actor, operation, idempotency key)` scope and a single business intent, at most **one** order-creation side effect commits; all valid retries yield a consistent outcome, even if the first response is lost.

Here “once” refers to the **business effect**; the server may receive and process multiple HTTP requests, perform multiple ledger reads, or return multiple responses. Never claim “exactly-once delivery” over distributed networks simply because `Idempotency-Key` is used.

### 2.1. A Concrete HTTP Contract to Test

Suppose the API specifies `Idempotency-Key` as a client-generated **opaque key** per order-creation intent, optionally using Structured Field String syntax if adopted by the corresponding specification:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: "bc2197a0-10bd-40a7-9fe5-dc38c5692a03"

{"productId":"sku-7","quantity":2}

HTTP/1.1 201 Created
Location: /v1/orders/o-42
Content-Type: application/json
Cache-Control: no-store

{"id":"o-42","productId":"sku-7","quantity":2,"status":"CREATED"}
~~~

When a request with identical intent is retried with the **same key**, the server in this example returns **201 with the same `Location` and stored body**. Extra headers like `Idempotency-Replayed: true` may be added **if defined by the API**; do not assume this header is standardized or required by every server.

| Scenario | Sample Contract Outcome | What Tests Must Prove |
|---|---|---|
| First request, commit succeeds | `201` + `Location`/JSON | Exactly one order and one completed ledger entry created |
| Retry same key, same-intent payload after commit | Replay `201` + prior response | Zero additional orders/events/payments |
| Same key, different payload | `422 Unprocessable Content` | Zero extra side effects, original outcome intact |
| Same key while first request still in flight | `409 Conflict` + `Retry-After` **or** brief wait per policy | Never two transactions creating orders |
| New key for **new intent** | Fresh `201` if business rules allow | Do not accidentally merge two legitimate orders |
| Missing key on required operation | `400` per contract | Rejected before any write |
| Key retention expired | Per published TTL/dedupe window | Do not promise infinite replay |

**201/409/422 are contract choices for this example**, not universal mandates for every service; an API may return 200 on replay, 202 while processing, or async responses. Tests must match **published OpenAPI and policies**. `Retry-After` may be seconds or HTTP-date; clients must bound retries and deadlines.

### 2.2. Scope: Keys Are Not Global Identifiers

Storing only key `K` with a global unique check invites **cross-tenant collisions/denial of service**: user A could claim keys user B intends to use. A common scope:

~~~text
tenantId  = derived from verified principal/tenant membership
actorId   = intent owner (subject or trusted service client identity)
operation = "POST /v1/orders" (route template/canonical operation ID)
key       = client-supplied opaque string, validated for length/charset
hash      = fingerprint of method + operation + canonical body per contract
~~~

Never use raw `Authorization`, email, username, or `jti` as the primary scope key: token refreshes change values, and storage/log keys can leak PII. Never trust client-supplied `tenantId` or `actorId` in bodies/headers; **scope derives from the verified security context**.

### 2.3. Fingerprints Must Bind to Intent, Not Just JSON Text

Two payloads expressing the same intent can differ in whitespace or property ordering; conversely, identical bodies on different operations or tenants **do not share intent**. The server needs an explicit policy:

- For fixed-schema DTOs, compute fingerprints from **validated, normalized fields** like `productId, quantity, currency, destination` in a fixed order.
- If hashing raw bytes, document that differing whitespace or field order counts as a different payload.
- Never silently omit business-significant fields (such as delivery address), otherwise a retry with the same key and altered address falsely receives the old outcome.
- Use an appropriate cryptographic hash; never store raw PII bodies solely for comparison, and never use log hashes as long-term user identifiers.

**Retrying the same key with a different payload** must fail clearly without creating another order or returning the old outcome as if the new request succeeded.

## 3. Ledgers and Transactions Are the Foundation of Duplicate-Prevention Tests

A `ConcurrentHashMap` in a Spring singleton prevents duplicates within **one JVM**, yet fails across multiple Pods, restarts, or failovers. To test retries after timeouts meaningfully, deduplication state must be **durable with uniqueness enforced** where business invariants live.

### 3.1. PostgreSQL: Unique Constraints and Durable Outcomes

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    product_id TEXT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL
);

CREATE TABLE api_idempotency (
    id BIGSERIAL PRIMARY KEY,
    tenant_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    operation TEXT NOT NULL,
    idem_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('IN_PROGRESS','COMPLETED')),
    order_id UUID NULL,
    http_status INT NULL,
    location TEXT NULL,
    response_json TEXT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_idempotency_scope
      UNIQUE (tenant_id, actor_id, operation, idem_key)
);

CREATE INDEX idx_idempotency_expiry
    ON api_idempotency (expires_at);
~~~

In the **order and ledger in one database** pattern, one transaction performs:

~~~text
BEGIN;
  INSERT ledger (K, requestHash, IN_PROGRESS)
    ON CONFLICT DO NOTHING
    -- unique constraint contention serializes competing inserts
  if claim succeeded:
      INSERT orders
      UPDATE ledger -> COMPLETED + orderId + 201 + Location + body snapshot
  if claim failed:
      SELECT ledger after winner commits
      check requestHash, replay outcome or return mismatch
COMMIT;
~~~

**Commit invariant:** no state like “ledger COMPLETED without committed order” or “order committed without ledger record” can exist when both tables share one transaction and no adapter opens a separate transaction. Ordering inside the transaction may vary, yet **atomic commit** must wrap both. In PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING` **blocks on the transaction holding the unique key** to determine the winner; a subsequent `SELECT` under `READ COMMITTED` sees the newly committed row. If tests use different isolation/snapshots, verify that DB's actual behavior rather than inferring from mocks.

**Intentional outcome snapshots:** if retries read directly from `orders` after its status changed from `CREATED` to `PAID`, replayed responses no longer match the original request. Persist `http_status, location, response_json` (or a versioned reconstructible outcome) for stable replays. Never store secrets/JWTs/sensitive headers in the ledger. Never immutably cache responses containing short-TTL signed URLs without designing replay/renewal.

### 3.2. Why a “2 POSTs, 1 Row” Test Can Still Be Wrong

A flawed flow might run:

~~~text
T1: SELECT ledger(K) -> absent
T2: SELECT ledger(K) -> absent
T1: INSERT order o1
T2: INSERT order o2
T1: INSERT ledger K
T2: INSERT ledger K -> unique violation
~~~

If T2 already committed order o2 **before** writing the ledger in a separate transaction, the ledger's unique constraint cannot undo the side effect. Tests must **count actual orders or business rows**, not just ledger rows. If side effects include sending emails, charging payment providers, or emitting events, verify those effects individually.

### 3.3. Two Styles of IN_PROGRESS State

| Design | Behavior When Second Request Arrives | How to Test |
|---|---|---|
| **Atomic synchronous transaction**: IN_PROGRESS ledger uncommitted, completed in same transaction | Competing insert waits on unique lock until commit/rollback, then replays/claims | Two concurrent HTTP requests, DB row count, and DB timeouts |
| **Durable operation state**: IN_PROGRESS ledger committed, processed later by worker | Server sees state and may return `409` or `202`, then retry/poll | Lease tests, crash/recovery, outbox events, completion, duplicate workers |

Do not mix both styles and assume `IN_PROGRESS` always yields HTTP 409: in the synchronous style, concurrent transactions **cannot see** uncommitted rows; 409 appears only under explicit durable-state handling. Holding a DB transaction open across multi-second payment-gateway calls causes long locks and saturation; that is why external side effects use **durable operations + outbox + provider idempotency**.

## 4. Fault Matrix by Cut Point: Tests Must Control Timing

The single most critical factor is whether **the fault occurs before or after primary commit**:

| Cut Point | Write Committed? | What Retry May Do | Test Oracle |
|---|---|---|---|
| F1: client failed to finish sending request | Unknown if server received | May resend with same K | ≤1 order, never assume “server never received it” |
| F2: server validated then crashed before DB transaction | No | Retry may create order once | 1 order, completed ledger |
| F3: claimed ledger **uncommitted**, crash/rollback | No | Retry claims K and creates once | Zero orphan orders/ledgers after rollback |
| F4: order + ledger committed, **response lost** | **Yes** | Replay outcome, do not recreate | **1 order**, identical Location/body |
| F5: two concurrent K requests before commit | One winner commits | Loser waits/replays/409 per contract | No duplicates, no prolonged deadlocks |
| F6: committed then process restarts/fails over | Yes if storage durable | Replay after restart | Ledger persists, business count stays 1 |
| F7: same K, changed quantity/product/address | K may already exist | Reject payload mismatch | `422`, original order/outcome untouched |
| F8: new key for identical body | Two intents per API contract | May create new order (barring business unique rule) | Never claim dedupe across POSTs lacking K |
| F9: tenant B reuses tenant A's key | Two independent scopes | Never expose A's outcome or block B | Zero cross-tenant replays |
| F10: key past retention, late retry | Dedupe record purged | May recreate per contract | Test expiry, client deadlines, duplicate risk |
| F11: payment provider times out after charging | External outcome unknown | Query/reconcile or retry with **old provider key** | Never double-charge |
| F12: rate limiter/proxy rejects before app | Zero business side effects | `429`/`503` per policy | Ledger not written needlessly |

Tests that “call `Thread.sleep(1000)` hoping to hit a race” are flaky. Use **`CountDownLatch`/barriers, controlled test hooks, transaction blocking, and network proxies/fault injection**, always with hard timeouts. Fault injection must target the **observed cut point**: closing a socket before the server receives the request does not prove **post-commit response loss**.

### 4.1. Three Distinct Testing Levels

~~~mermaid
flowchart TB
    U["Unit: decisions/fingerprints/state machine"]
    I["Integration: Spring + Postgres + unique constraint"]
    E["End-to-end: HTTP client + proxy/drop response + server restart"]
    U --> I --> E
~~~

- **Unit:** tests canonical fingerprints, route scopes, request mismatches, state transitions, and backoff/deadlines; fast, yet proves nothing about DB atomicity.
- **HTTP/DB integration:** invokes Spring MVC via `MockMvc` or an HTTP test server with real PostgreSQL/Testcontainers; verifies row counts, stored outcomes, rollbacks, and concurrency.
- **Network/failure end-to-end:** triggers client read timeouts, proxy response drops after server commit, app kill/restart, DB/network errors, and downstream faults; distinguishes server-side commit success from client-observed failures.

Never assert HTTP status alone: verify **committed side effects**. At the same time, avoid turning every test into a slow E2E test; keep deterministic suites at lower layers and targeted real fault tests at higher layers.

## 5. Java/Spring: Service Sample Clear Enough to Test Transactions

The example below uses **Java 17+, Spring Boot 3.x, Spring MVC, Spring JDBC, PostgreSQL**, and Spring Security Resource Server. The goal is exposing **transaction boundaries**, not shipping a full idempotency framework. `Actor`, `PayloadMismatchException`, `KeyParser`, and DTOs are application types.

### 5.1. DTOs and Persisted Outcomes

~~~java
record Actor(UUID tenantId, UUID subjectId) {}

record CreateOrderRequest(String productId, int quantity) {}

record CreatedOrder(UUID id, String productId,
                    int quantity, String status) {}

record CreationOutcome(int httpStatus, String location,
                       String responseJson, boolean replay) {}

record StoredOutcome(String requestHash, String state,
                     int httpStatus, String location, String responseJson) {}
~~~

The HTTP contract defines **business intent** via product/quantity (production systems also include shipping, currency, vouchers, etc.). `Actor` comes from a **verified** JWT and membership check; never trust tenant values from JSON. Fingerprint hashes must cover the **exact canonical representation processed by the server**, never dropping side-effect-bearing fields.

### 5.2. One Transaction Claims K, Creates Order, and Closes Ledger

~~~java
@Service
class OrderCreationService {
    private final JdbcTemplate jdbc;     // Primary datasource
    private final ObjectMapper json;

    OrderCreationService(JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public CreationOutcome create(
            Actor actor, String key, CreateOrderRequest body) {
        if (body.productId() == null || body.productId().isBlank()
                || body.quantity() < 1 || body.quantity() > 100) {
            throw new IllegalArgumentException("Invalid order data");
        }
        if (key == null || key.length() < 8 || key.length() > 128) {
            throw new IllegalArgumentException("Invalid idempotency key");
        }
        // Application must parse/normalize the header per contract before calling.
        String hash = fingerprint(body);

        List<Long> claimed = jdbc.query("""
            INSERT INTO api_idempotency (
              tenant_id, actor_id, operation, idem_key,
              request_hash, state, expires_at)
            VALUES (?, ?, 'orders.create', ?, ?, 'IN_PROGRESS',
                    now() + interval '24 hours')
            ON CONFLICT (tenant_id, actor_id, operation, idem_key)
            DO NOTHING RETURNING id
            """,
            (rs, i) -> rs.getLong("id"),
            actor.tenantId(), actor.subjectId(), key, hash);

        if (claimed.isEmpty()) {
            List<StoredOutcome> prior = jdbc.query("""
                SELECT request_hash, state, http_status, location,
                       response_json
                FROM api_idempotency
                WHERE tenant_id = ? AND actor_id = ?
                  AND operation = 'orders.create' AND idem_key = ?
                """,
                (rs, i) -> new StoredOutcome(
                    rs.getString(1), rs.getString(2), rs.getInt(3),
                    rs.getString(4), rs.getString(5)),
                actor.tenantId(), actor.subjectId(), key);

            if (prior.isEmpty()) {
                // E.g., cleanup/failover race;
                // requires bounded retry/reconciliation policy.
                throw new RetryableLedgerRaceException();
            }
            StoredOutcome old = prior.get(0);
            if (!old.requestHash().equals(hash)) {
                throw new PayloadMismatchException();
            }
            if (!old.state().equals("COMPLETED")) {
                throw new RequestStillProcessingException();
            }
            return new CreationOutcome(
                old.httpStatus(), old.location(),
                old.responseJson(), true);
        }

        UUID orderId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO orders
              (id, tenant_id, customer_id, product_id, quantity, status)
            VALUES (?, ?, ?, ?, ?, 'CREATED')
            """,
            orderId, actor.tenantId(), actor.subjectId(),
            body.productId(), body.quantity());

        String location = "/v1/orders/" + orderId;
        String responseJson = serialize(new CreatedOrder(
            orderId, body.productId(), body.quantity(), "CREATED"));

        jdbc.update("""
            UPDATE api_idempotency SET state = 'COMPLETED',
              order_id = ?, http_status = 201,
              location = ?, response_json = ?
            WHERE id = ?
            """,
            orderId, location, responseJson, claimed.get(0));

        return new CreationOutcome(201, location, responseJson, false);
    }

    private String fingerprint(CreateOrderRequest input) {
        // Canonical example: validate first, never omit business fields.
        String canonical = "POST|/v1/orders|"
            + input.productId() + "|" + input.quantity();
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    private String serialize(CreatedOrder order) {
        try {
            return json.writeValueAsString(order);
        } catch (JsonProcessingException invalid) {
            // RuntimeException rolls back both order and K.
            throw new IllegalStateException("Cannot encode response", invalid);
        }
    }
}
~~~

Undefined exceptions are **domain/test placeholders** requiring `@RestControllerAdvice` mapping per HTTP contract. This is a **single-database transaction** path: `@Transactional` must execute through a Spring proxy using the **primary `JdbcTemplate` sharing the same transaction manager**; opening a separate connection for the ledger breaks atomicity. Never wrap external provider calls inside this transaction.

**Race note:** when two transactions insert the same unique key simultaneously, PostgreSQL waits for the winner. After the winner commits, the loser enters the “not claimed” branch and reads the stored outcome under `READ COMMITTED`. A `REPEATABLE READ` transaction with an earlier snapshot would not see the newly committed row, requiring consistent serialization/retry handling. Test against **real PostgreSQL**, never inferring correctness from H2 or mocked repositories.

### 5.3. HTTP Controller and Error Mapping

~~~java
@RestController
@RequestMapping("/v1/orders")
class OrderCreationController {
    private final OrderCreationService orders;
    private final ActorFactory actors;

    @PostMapping
    ResponseEntity<String> create(
            @AuthenticationPrincipal Jwt jwt,
            @RequestHeader("Idempotency-Key") String rawKey,
            @RequestBody CreateOrderRequest body) {
        Actor actor = actors.fromVerifiedJwt(jwt);
        String key = KeyParser.parseAndValidate(rawKey);
        CreationOutcome result = orders.create(actor, key, body);
        return ResponseEntity.status(result.httpStatus())
            .location(URI.create(result.location()))
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .header("Idempotency-Replayed",
                    Boolean.toString(result.replay()))
            .body(result.responseJson());
    }
}
~~~

Spring `ResponseEntity<String>` with `application/json` here writes a **pre-serialized JSON string** into the response rather than double-encoding a String as a JSON string; verify exact runtime/message-converter behavior in integration tests. `KeyParser` is an **illustrative** adapter that must enforce length/charset limits, parse Structured Field Strings if published, and reject malformed headers. `ActorFactory` accepts only verified tokens, with `orders.write`/tenant permissions enforced separately.

~~~java
@RestControllerAdvice
class OrderApiErrors {
    @ExceptionHandler(PayloadMismatchException.class)
    ResponseEntity<ProblemDetail> mismatch() {
        ProblemDetail problem = ProblemDetail.forStatus(422);
        problem.setTitle("Idempotency key reused with another request");
        problem.setProperty("code", "IDEMPOTENCY_PAYLOAD_MISMATCH");
        return ResponseEntity.unprocessableEntity()
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .body(problem);
    }
}
~~~

Depending on policy, `RequestStillProcessingException` returns `409` + `Retry-After` or `202` with an operation URI. Never expose SQL, tokens, tenant IDs, or request bodies inside `ProblemDetail.detail`. `401/403` emitted by Spring Security filters before MVC need dedicated entry points/access denied handlers for uniform Problem Details.

**Explicit scope of this sample:** TTL cleanup, write failover, optimistic versioning, distributed tracing, duplicate provider calls, and complex payloads are omitted here and require corresponding mechanisms and tests in later sections. The code's purpose is **making order and ledger counts observable inside one transaction**, not pretending “exactly once” for all side effects.

## 6. HTTP Integration Tests with PostgreSQL: Replay and Payload Mismatch

Tests require a **database with the same uniqueness/transaction semantics as production**. PostgreSQL Testcontainers fits testing `ON CONFLICT`, locks, rollbacks, and isolation; H2 or mocks cannot verify database race behavior.

### 6.1. Spring Boot + Testcontainers

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class IdempotencyHttpIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    static final UUID TENANT =
        UUID.fromString("13ec77f6-efc6-43c9-9522-d7a3e35b7d88");
    static final UUID ACTOR =
        UUID.fromString("3ab6c1bc-587c-4292-9928-0564f964dc2b");

    @BeforeEach
    void cleanup() {
        jdbc.update("DELETE FROM api_idempotency");
        jdbc.update("DELETE FROM orders");
    }

    MvcResult submit(String key, String body) throws Exception {
        return mvc.perform(post("/v1/orders")
            .with(jwt()
                .jwt(j -> j.subject(ACTOR.toString())
                    .claim("tenant_id", TENANT.toString()))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.write")))
            .header("Idempotency-Key", "\"" + key + "\"")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .content(body))
            .andReturn();
    }

    long orderCount() {
        return jdbc.queryForObject("""
            SELECT count(*) FROM orders
            WHERE tenant_id = ? AND customer_id = ?
            """, Long.class, TENANT, ACTOR);
    }

    long completedLedgerCount() {
        return jdbc.queryForObject("""
            SELECT count(*) FROM api_idempotency
            WHERE tenant_id = ? AND actor_id = ?
              AND operation = 'orders.create'
              AND state = 'COMPLETED'
            """, Long.class, TENANT, ACTOR);
    }
}
~~~

This is an **implementable test skeleton**: it requires Spring Boot Test, Security Test, Testcontainers PostgreSQL/JUnit Jupiter dependencies, and Flyway/Liquibase or Section 3's SQL migration; standard JUnit/Mockito/Spring imports are omitted. The project's real `ActorFactory` must map the test principal to tenant/actor, and the resource server must protect `orders.write`. `jwt()` **simulates an authenticated principal** without proving JWT signature/issuer/audience checks; test those separately in security integration tests.

**Do not annotate the test class with `@Transactional`** when verifying HTTP/concurrency atomicity; wrapping the test in an outer transaction can roll back data or expose states differing from production. Clean up fixtures explicitly and avoid parallel execution on the same DB/schema when running full-table `DELETE`s.

### 6.2. Retry After Server Commit When “Client Missed Response”

~~~java
@Test
void replayAfterLostResponseCreatesOnlyOneOrder() throws Exception {
    String key = UUID.randomUUID().toString();
    String payload = """
        {"productId":"sku-7","quantity":2}
        """;

    MvcResult first = submit(key, payload);
    // Simulates client NOT using the first response.
    // Server has already completed/committed when MockMvc returns.
    assertEquals(1L, orderCount());
    assertEquals(1L, completedLedgerCount());

    MvcResult retry = submit(key, payload);
    assertEquals(201, first.getResponse().getStatus());
    assertEquals(201, retry.getResponse().getStatus());
    assertEquals(first.getResponse().getHeader("Location"),
                 retry.getResponse().getHeader("Location"));
    assertEquals(first.getResponse().getContentAsString(),
                 retry.getResponse().getContentAsString());
    assertEquals("true",
                 retry.getResponse().getHeader("Idempotency-Replayed"));

    assertEquals(1L, orderCount());          // Business invariant
    assertEquals(1L, completedLedgerCount()); // Durable outcome
}
~~~

This test **proves replay after a completed, committed request**, equivalent to a client discarding the response. It **does not create a real TCP timeout or dropped response** because `MockMvc` opens no socket. Document that limitation accurately, then add the E2E fault test in Section 8 to verify “committed yet response dropped”.

### 6.3. Same Key with Different Request Must Be Rejected

~~~java
@Test
void sameKeyDifferentPayloadIsRejectedWithoutSideEffect()
        throws Exception {
    String key = UUID.randomUUID().toString();
    submit(key, """
        {"productId":"sku-7","quantity":2}
        """);

    MvcResult mismatch = submit(key, """
        {"productId":"sku-7","quantity":99}
        """);

    assertEquals(422, mismatch.getResponse().getStatus());
    assertTrue(mismatch.getResponse().getContentAsString()
        .contains("IDEMPOTENCY_PAYLOAD_MISMATCH"));
    assertEquals(1L, orderCount());
    assertEquals(1L, completedLedgerCount());

    // Retrying the original after mismatch still retrieves the original outcome.
    MvcResult original = submit(key, """
        {"productId":"sku-7","quantity":2}
        """);
    assertEquals(201, original.getResponse().getStatus());
    assertEquals(1L, orderCount());
}
~~~

Never assert `422` alone: verify the prior outcome stays intact and quantity/order did not change. Add test variants for **JSON property ordering and whitespace** per your canonicalization policy; if the server canonicalizes payloads, identical business data should yield matching fingerprints. For nullable/default fields, test omission vs explicit null per published API semantics.

### 6.4. Cross-Tenant and Cross-Actor Must Never Replay Incorrectly

Replaying tenant A's key using tenant B's principal must never read A's `Location`/body, even if keys are guessable. When two tenants place valid orders with the same key, each scope keeps its own outcome. Also test users A1 and A2 in the same tenant if policy scopes to actor; if the service scopes by tenant for shared org intents, tests must verify that policy and enforce replay authorization properly.

**Never simulate another tenant merely by changing `tenant_id` in the request body**: send a different authenticated principal. Data-isolation tests must inspect the DB directly or via scoped adapters rather than assuming distinct random-ID `Location`s mean isolation.

### 6.5. Testing Missing or Invalid Idempotency-Key Responses

If the endpoint requires the key, test missing headers, empty keys, oversized keys, invalid syntax, and duplicate headers. All must be rejected **before side effects**, never collapsing onto a default `null` key shared across users. Cap key length to prevent high-cardinality/memory/DB row attacks; errors should be safe Problem Details without echoing raw keys.

## 7. Testing Concurrency, Rollbacks, and Restarts

### 7.1. N Requests with Same Key, One Side Effect

~~~java
@Test
void concurrentSameKeyRequestsCommitAtMostOneOrder()
        throws Exception {
    String key = UUID.randomUUID().toString();
    String payload = """
        {"productId":"sku-7","quantity":2}
        """;
    int workers = 12;
    ExecutorService pool = Executors.newFixedThreadPool(workers);
    CountDownLatch start = new CountDownLatch(1);

    try {
        List<Future<MvcResult>> results = new ArrayList<>();
        for (int i = 0; i < workers; i++) {
            results.add(pool.submit(() -> {
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new AssertionError("Barrier timeout");
                }
                return submit(key, payload);
            }));
        }
        start.countDown();

        for (Future<MvcResult> future : results) {
            int status = future.get(20, TimeUnit.SECONDS)
                .getResponse().getStatus();
            // Synchronous-transaction strategy may replay 201;
            // explicit in-progress policy may respond 409.
            assertTrue(status == 201 || status == 409);
        }
    } finally {
        pool.shutdownNow();
    }

    assertEquals(1L, orderCount());
    assertEquals(1L, completedLedgerCount());
    assertEquals(201, submit(key, payload).getResponse().getStatus());
}
~~~

This places a **barrier at request start**, creating contention and checking invariants. However, CPU scheduling might let the first request finish before others reach the unique index; therefore, to **precisely prove “concurrent while IN_PROGRESS”**, add a test hook **after claiming the key and before commit**:

~~~text
Winner T1: claim K -> signal claimedLatch -> WAIT releaseLatch
Loser  T2: sends same K while T1 holds unique lock
Assert    : no two orders commit, T2 cannot break lock
Release   : let T1 insert order, complete ledger, and commit
T2        : waits then replays or returns 409 per policy
Assert    : exactly one order/outbox event, zero deadlocks/500s
~~~

Hooks belong strictly in a **test profile**, with bounded deadlines and disabled in production. On PostgreSQL, observe locks/transactions using proper instrumentation rather than forcing `Thread.sleep` and assuming a race occurred.

### 7.2. Pre-Commit Crash and Rollback Must Leave Key Usable

If the first transaction inserts the ledger, inserts the order, and then throws an exception **before commit**, both inserts must roll back. A test can trigger a fault hook right after inserting the order:

~~~text
Given: neither key K nor order exists
When : POST(K) -> server intentionally throws RuntimeException before commit
Then : count(orders)=0, count(api_idempotency for K)=0
When : retry POST(K) without fault
Then : 201 + count(orders)=1, ledger COMPLETED=1
~~~

If the app created the order in a separate transaction, the order row would linger after ledger rollback: this test catches that bug. With an outbox, outbox rows must also roll back alongside the order transaction. If emails/pushes were already sent externally before commit, they cannot roll back; move dispatch to an outbox or design downstream deduplication.

### 7.3. Restarts or Failovers Must Not Lose Deduplication

With multiple Spring Boot instances, send POST(K) to instance A, verify commit, **kill/restart A**, retry via instance B, and assert only one order exists. This matters far more than mocked caches: an in-memory JVM `Map` loses state on restart. Confirm the unique DB ledger survives and was not prematurely purged by cleanup jobs.

For DB failovers, also test when the primary ACKs commit before the failover target **receives the WAL**, as outcomes depend on **durability/RPO/replication mode**. Never promise exactly-once side effects across lost commits unless the architecture guarantees synchronous durability; design business-reference reconciliation and test against real RPO.

## 8. Real TCP Timeouts: Losing Responses After Commit

`MockMvc` proves retry/replay logic, yet cannot produce socket timeouts. To reproduce the failure accurately:

1. Start the API on a real port via `@SpringBootTest(webEnvironment = RANDOM_PORT)` with database integration; route an HTTP client through a controllable proxy (e.g., Toxiproxy or a test-harness fault proxy).
2. Insert a **barrier after transaction commit and before response flush** in a test-only adapter/filter. Wait on `committedSignal` from the server instead of guessing commit after N milliseconds.
3. Have the client send POST(K), observe the server committed, then make the proxy **drop/cut the response path** or stall past the client read deadline.
4. Client receives `HttpTimeoutException`/connection reset; **never assume server rollback**. Query the DB independently: one order, ledger K completed.
5. Client retries the same key/payload over a healthy HTTP path. Assert replayed Location/body and zero additional orders/charges/outbox rows.

~~~text
POST K ─────▶ HTTP proxy ─────▶ Spring API ─────▶ Primary COMMIT
Client waiting...        server wrote order + ledger
       ╳  proxy DROPS RESPONSE after commit
Client timeout
POST K ─────▶ proxy (healthy) ─────▶ ledger replays 201
COUNT(order)=1; COUNT(completed ledger K)=1
~~~

**The “post-commit” hook point must be real:** a callback inside a `@Transactional` method **before the proxy commits** does not prove commit finished. Place the test hook at a layer **outside the transaction proxy** after the service returns cleanly, or use `TransactionSynchronization.afterCommit()` while holding response flush until the fault fires. Use signals/barriers rather than `sleep(200)`.

Network fault tests can be heavier and prone to flakiness; keep a small, reliable set with bounded timeouts and proxy/session cleanup. Use a real HTTP client because `MockMvc.perform(...)` does not simulate TCP faults. Dropping a response **before commit** tests a different branch and does not substitute for F4.

### 8.1. Java HttpClient: Retry Same Key, Never Mint a New Key

~~~java
String key = UUID.randomUUID().toString(); // Created once per intent
String body = """
    {"productId":"sku-7","quantity":2}
    """;
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

for (int attempt = 1; attempt <= 3; attempt++) {
    HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://api.example.com/v1/orders"))
        .timeout(Duration.ofSeconds(5))
        .header("Authorization", "Bearer " + credentialProvider.token())
        .header("Idempotency-Key", "\"" + key + "\"")
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(body))
        .build();

    try {
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() == 201) {
            // Parse/validate Location, body and finish.
            break;
        }
        if (response.statusCode() == 422) {
            throw new IllegalStateException("Key/payload mismatch");
        }
        // 409 in-progress/429/503 retry only if contract and
        // Retry-After + budget allow; branch implementation omitted.
        break;
    } catch (HttpTimeoutException timeout) {
        if (attempt == 3) throw timeout;
        // Schedule retry with jitter/deadline; keep key and payload intact.
    }
}
~~~

This is a **conceptual skeleton**: `credentialProvider` needs real implementation, and the client must handle `InterruptedException` (restoring interrupt status as needed), other network exceptions, HTTP 409/429/503, and bounded retry delays. In Spring WebFlux, configure conditional retry policies on `WebClient`—never `block()` on the event loop or retry all `onError` unconditionally. Tokens may refresh between attempts, yet the **idempotency key for the same intent remains unchanged**; the server scopes by stable actor identity rather than token strings.

**Never retry `401/403` like timeouts**: those indicate credential/permission failures. Retry `409` only if the API signals request K is in progress; never blindly retry other business-state conflicts. On `429/503`, `Retry-After` is advisory; clients must still respect retry budgets, jitter, and cancellation when users abort.

## 9. External Side Effects: Cannot Roll Back a Completed Charge

Suppose checkout writes to the DB and calls a payment provider. If payment is charged and the provider response times out, the server **does not know whether payment succeeded or failed**. A PostgreSQL transaction cannot roll back a transaction the provider already settled.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Checkout API
    participant D as Database
    participant W as Outbox worker
    participant P as Payment provider
    C->>A: POST checkout + key K
    A->>D: TX: order + ledger + outbox event
    D-->>A: COMMIT
    A-->>C: 202 Accepted + operation URI
    W->>D: Poll outbox event, may redeliver
    W->>P: Charge + provider idempotency key P-K
    P-->>W: Response timeout even though charge happened
    W->>P: Reconcile or retry with same P-K
    P-->>W: Return prior outcome
    W->>D: Mark payment/order done
~~~

Here **API key K** protects intake of one checkout request, whereas **provider key P-K** protects the external side effect at the provider. Typically it derives deterministically from the logical payment attempt ID or is persisted with the operation; **never generate a fresh P-K on each outbox worker retry**. Never log raw keys if they act as credentials/secrets.

### 9.1. Testing Repeated Outbox Delivery

1. Submit checkout K; assert **one order, one logical payment instruction, and one outbox event** committed.
2. Worker picks up the event the first time; mock provider records the charge yet intentionally times out.
3. Redeliver **the exact same event** to the worker; verify it sends the **same provider key** or reconciles payment by business reference.
4. Mock provider's idempotency ledger returns the prior outcome; assert **one real charge** and proper operation state transition.
5. If provider callbacks/webhooks arrive multiple times, verify the handler uses an inbox/dedup event ID or idempotent state transitions without emitting `ORDER_PAID` twice.

**Never rely solely on `verify(providerClient, times(1)).charge(...)`** if the design permits multiple HTTP retries deduplicated by the provider. What matters is **business charge count**, not strictly one HTTP attempt. Conversely, if a provider **lacks idempotency/reconciliation**, never promise at-most-once charging from an API ledger alone; add business-specific safeguards or operational handling for unresolvable cases.

### 9.2. Durable IN_PROGRESS State Requires Recovery

When an operation worker commits `IN_PROGRESS`, a worker may crash before reaching COMPLETED. Tests must verify:

- **Lease expiry:** a new worker claims the work after lease timeout; two workers never own an operation concurrently for long.
- **Fencing/versioning:** an old worker waking up after a pause cannot overwrite the newer worker's outcome with stale state.
- **Outbox at-least-once:** redelivering the same event never duplicates charges, orders, or emails.
- **Ambiguous downstream outcomes:** timeouts never auto-transition to FAILED and recharge under a new key; they must query/reconcile.
- **Client replay:** GET operation or POST(K) while processing returns `202`/`409` per contract without creating a second operation.

Recovery tests can use fake clocks for leases, real DB locks, and controlled fake providers. Never assume **exactly-once event delivery** is guaranteed; design for **at-least-once delivery + idempotent consumers**.

## 10. TTL, Caching, Key Reuse, and Boundary Conditions

### 10.1. Key Expiration Does Not Erase the Business Action

Ledger `expires_at` controls **dedupe-record retention**, not the lifetime of the order. After cleanup deletes K, a request reusing old K can create a new order unless separate business unique constraints block it. Publish retention windows and ensure **client retry horizons are shorter than key retention**, factoring in offline retries, queue delays, and operations.

Test using an **injected Clock or controllable cleanup job**, never `Thread.sleep(24h)`:

~~~text
T0       : POST K -> order o1, ledger K COMPLETED
T0 + 1h  : retry K -> replays o1; count=1
T0 + TTL : cleanup deletes only expired COMPLETED rows
T0 + TTL+: retry K -> behavior per contract (may create o2)
Assert   : never promise "same K forever = same order"
~~~

Never delete **genuinely active IN_PROGRESS** entries based solely on wall-clock TTL; hung workers require explicit leases/recovery. Use consistent DB/clock timestamps so clock skew across instances does not expire keys early. Cleanup running concurrently with live requests needs locking/transaction guards to prevent dedupe gaps while an attempt is still active.

### 10.2. Reverse Proxies/Caches Can Mislead Tests

Ordinary caches do not normally replay HTTP POSTs, yet gateways, app-layer caches, or SDK retry middleware can interfere. Observing the same response body on retry does not prove the ledger worked: the response may come from a fake client, in-memory cache, or reverse proxy. In tests:

- Confirm **a second HTTP request actually reached the server** (without logging tokens/payloads).
- Disable or control caching on test paths; test server restarts to rule out RAM caches.
- Verify database/outbox/provider effects via **independent data sources**, not response bodies alone.
- With multiple app instances, route retries to a different instance to verify shared storage.

### 10.3. Business Uniqueness Is Separate from Request Deduplication

If business rules forbid checking out the same cart twice, add `UNIQUE(tenant_id, cart_id, logical_checkout_id)` or conditional state transitions **even if a buggy client mints a new key**. Conversely, do not place uniqueness on `productId+quantity` that blocks customers intentionally buying two identical orders. Explicitly test “same intent” vs “two valid intents with identical bodies”.

## 11. Security, Observability, and Quality-Gate Criteria

**Idempotency-Key is not a bearer token and grants zero read access to orders.** Even if an attacker guesses tenant A's key K, they must never replay or receive A's `Location`/body. Authenticate actors and verify tenant/operation scope before querying the ledger or returning outcomes. Store only **digests/fingerprints** of requests with sensitive fields; consider HMAC or tokenization if low-entropy payload hashes could be brute-forced offline.

| Signal to Measure | What It Proves / Alerts | Avoid |
|---|---|---|
| `idempotency_claimed_total` | Rate of new intents accepted | Never use raw keys/actors as labels |
| `idempotency_replayed_total` | Successful retries served from ledger | Never log PII-containing responses |
| `idempotency_mismatch_total` | Key reused with altered payload | Never log raw bodies “for debugging” |
| `idempotency_in_progress_total` | Clients hitting in-flight requests | Never treat all 409s as abuse |
| `idempotency_lock_wait_duration` | Lock contention/long DB waits | Bound p99 tail and deadlines |
| `order_duplicate_business_violation_total` | Invariant breached, page on-call | Never substitute 201 status for row counts |
| `outbox_retries_total`/`provider_reconcile_total` | External effects needing retry/reconciliation | Never equate HTTP retries with duplicate charges |

On mismatches or unknown errors, public responses emit neutral RFC 9457 `type/title/code/status`; omit JWTs, emails, shipping addresses, SQL, storage keys, or payload hashes. Use server-generated correlation IDs and access-controlled log retention. Rate limiting may count retries, provided policies avoid locking out recovering clients; never exempt all `Idempotency-Key` requests from quotas (attackers can spam fresh keys).

**Passing criteria for duplicate-prevention tests:**

1. Invariants over **business rows, outbox records, and provider side effects** are directly counted.
2. Tests include **commit-then-lost-response** (real or simulated with explicit commit signaling), not just pre-request timeouts.
3. Concurrency, rollback, restart, cross-tenant, and mismatch tests all exist with bounded timeouts.
4. Clients **keep keys and payloads fixed per intent**, never masking HTTP 401/403/422 as infinite retries.
5. TTL, in-progress, ambiguous downstream, and recovery policies are clearly defined and tested.

## 12. Exercise: Checkout Timeout and Grading Rubric

**Context:** `POST /v1/checkouts` accepts `cartId` and idempotency key K. The API commits an order and outbox event, returning `202 Location: /v1/operations/p-19`. The payment provider supports idempotency keys. The client times out right after server commit, then retries twice: attempt 1 with K, attempt 2 with K2 due to a bug.

**Task:** design automated tests and state invariants for orders, operations, events, and charges; specify how 202/409/422/429/503 must be handled; explain how to verify post-commit faults are not confused with pre-commit failures.

**Guidance solution:**

- For **two POSTs with K**, only one order/operation/outbox event is created; retry returns the stored outcome or in-progress status per contract, never treating timeout as rollback.
- For **K2 on the same cart**, request-level idempotency cannot protect it; add a business constraint/state transition allowing one checkout per logical cart intent, or define explicitly whether a cart allows multiple checkouts. Test that K2 creates zero extra charges when forbidden.
- Workers may retry the provider after timeout **reusing the same provider payment key**, asserting at most one provider charge; handle duplicate webhooks and reconciliation.
- `422` is key/payload mismatch—do not retry; `409` retries only for **in-progress** subtypes per contract; `429/503` follow `Retry-After` and deadlines; `202` means job pending—poll the operation URI. Never blindly retry `401/403`.
- E2E tests use a barrier **after DB commit and before response flush**, proxy response drops, and client timeouts, inspecting DB rows before retrying; service unit tests alone cannot prove this fault timing.

**Pre-merge checklist:**

- [ ] Keys scoped by **trusted tenant/actor/operation**; fingerprints cover all business-significant fields.
- [ ] Schema enforces **unique constraints**, and ledger + order commit atomically; replayed responses preserve semantics.
- [ ] Tests cover `201` replay, `422` mismatch, `409/202` in-progress per contract, and missing/invalid keys rejected before writes.
- [ ] Tests cover **lost response after commit**, pre-commit rollback, concurrency, restarts, TTL expiry, and cross-actor/tenant isolation.
- [ ] Assertions count **orders, outbox records, and provider charges**, not just HTTP/ledger rows.
- [ ] Clients preserve keys on retries for the same intent with timeouts/deadlines/jitter/budgets; no infinite retries.
- [ ] External providers support idempotency/reconciliation; workers handle at-least-once delivery and lease/fencing.
- [ ] Security, Problem Details, and logs never echo tokens/keys/PII or leak other tenants' outcomes.
- [ ] Tested on PostgreSQL or production-equivalent engine, with at least one fault test over a real HTTP socket.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [Spring Testing MVC](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html), [Spring Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html), [PostgreSQL — Unique Indexes](https://www.postgresql.org/docs/current/indexes-unique.html), [Testcontainers Java](https://java.testcontainers.org/).

**Conclusion:** Good duplicate-prevention tests do not stop at resending POST with the same header. They **inject faults at exact cut points**—especially **post-commit lost responses**—and prove **zero duplicate business side effects** in both the database and downstream systems. Unique constraints, transactions, ledger outcomes, intent-preserving retries, barrier-driven fault injection, and multi-tenant/concurrency tests together provide trustworthy evidence for Java/Spring REST APIs.

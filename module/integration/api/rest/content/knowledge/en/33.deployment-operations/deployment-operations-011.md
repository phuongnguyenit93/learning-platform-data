# Incident Recovery and Verification of Contracts, Data, and Dependencies

## 1. Recovering a REST API Is More Than Getting Pods to Running

After a bad deployment, the orders API goes down for 20 minutes. Operators roll back the app, Kubernetes reports pods Ready, and **/actuator/health** returns HTTP 200. Yet some orders committed in the database never reached payments, Redis still serves stale data, clients get 409s retrying certain requests, and newly issued JWTs fail verification on one instance. Declaring the incident "recovered" at this point is premature.

Within **INTEGRATION_API_REST**, successful recovery requires simultaneously verifying every boundary clients depend on:

1. **HTTP/API contract:** URIs, methods, statuses, headers, payloads, versioning, and OpenAPI still operate accurately.
2. **Data correctness:** durable records intact, zero lost or duplicated side effects, tenant relationships and workflow states consistent.
3. **Dependencies:** gateways, identity providers, databases, caches, message brokers, payment/inventory services, and DNS/TLS operating cleanly in recovery mode.
4. **Security and observability:** authentication, authorization, rate limits, audits, and metrics/traces/logs intact; never apply dangerous bypasses just to "get 200s back".
5. **User experience:** critical business operations actually complete, not merely health endpoints responding.

**Learning objectives:** classify incidents; distinguish **RTO/RPO** from SLA/SLO; design gated recovery runbooks; execute safe rollbacks/rollforwards across schemas and data; verify HTTP contracts alongside downstreams; write smoke/contract/reconciliation tests in Java/Spring; and base traffic-reopening decisions on evidence.

> **Principle:** Transition to **RECOVERED** only with evidence that the system meets all published serving criteria. **Liveness, readiness, HTTP 200, and green dashboards do not replace verifying data, permissions, and business outcomes.**

### 1.1. Running Scenario: OmniOrder

The API exposes three primary operations:

~~~http
GET /api/orders/ord-741 HTTP/1.1
Authorization: Bearer <access-token>

POST /api/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: checkout-741

{"customerId":"cus-17","items":[{"sku":"BOOK-01","quantity":1}]}
~~~

~~~http
GET /api/operations/op-741 HTTP/1.1
Authorization: Bearer <access-token>
~~~

Sample contract: order creation POST returns **201 Created** if completed synchronously, or **202 Accepted + Location to an operation** if asynchronous. GET order enforces tenant/owner authorization. `Idempotency-Key` is stored per **logical intent** so post-timeout retries never create duplicate orders. During recovery, verify both **HTTP responses** and **terminal operation outcomes**.

## 2. RTO, RPO, SLO, and Blast Radius: Pick Targets Before Fixing

| Concept | Question | Illustrative example |
|---|---|---|
| **RTO (Recovery Time Objective)** | Maximum target time to restore service capability | Checkout operational again within 30 minutes |
| **RPO (Recovery Point Objective)** | Acceptable time window of data loss | RPO 0 for committed payment ledger; catalog may differ |
| **SLO** | Target fraction of experiences succeeding over measurement window | 99.9% of eligible POSTs served properly |
| **Error budget** | Permissible bad events under the SLO | 0.1% of eligible requests over 28 days |
| **Blast radius** | Scope of affected resources, tenants, regions, operations | Region A only or entire checkout |
| **MTTD / MTTR** | Measured time to detect / time to recover | Operational metrics, not targets replacing RTO |

**RTO/RPO are design objectives**, not automatic proof the system meets them. RPO=0 for cross-region transactions requires corresponding durability/replication/quorum mechanisms; seeing a DB replica come up does not prove it. RPO can vary by **dataset**: a product catalog is regenerable, whereas payment/authorization ledgers demand strict guarantees.

Before choosing remediation actions, document:

- **Impact:** which resources/methods fail, which users/tenants/regions, 5xx/429/timeouts vs. corrupt data.
- **Last known good:** deployment artifact/config/schema/policy and the last timestamp with verified good evidence.
- **Write safety:** could in-flight writes, outgoing events, or committed provider payments exist despite client timeouts?
- **Recovery options:** binary rollback, traffic rollback, rollforward patch, DB restore, message replay, controlled cache bypass.
- **Owner/decision:** who is authorized to halt writes, shift traffic, restore data, and accept residual risk?

If you do not know which records committed, **never truncate tables or purge queues just to clear errors**. First preserve evidence, contain impact, and assess safe reprocessing.

### 2.1. Four Incident Types Easily Confused

| Type | Symptoms | First verification |
|---|---|---|
| **Availability** | 502/503/504, timeouts, connection refused | Edge and application request metrics, readiness, dependencies |
| **Contract regression** | Returns 200 instead of 201, missing Location, changed JSON schema | Contract tests at API boundary, OpenAPI diff |
| **Data correctness** | Duplicate orders, stuck statuses, dropped events, stale reads | DB reconciliation, ledgers, outbox/queue offsets |
| **Security regression** | Valid tokens get 401, cross-tenant order reads succeed, missing audits | JWT/ACL negative tests, security events/audits |

A single incident can span multiple categories. **Fixing the loudest symptom does not automatically heal the rest.**

## 3. Gated Recovery Workflow

~~~mermaid
flowchart TD
    D[Detect & verify impact] --> S[Stabilize, bound blast radius]
    S --> E[Preserve evidence & capture state]
    E --> C{Choose rollback / rollforward / restore}
    C --> R[Execute controlled change]
    R --> H{HTTP contract passes?}
    H -->|No| S
    H -->|Yes| B{Data & workflows pass?}
    B -->|No| Q[Reconcile / replay / repair data safely]
    Q --> B
    B -->|Yes| P{Dependencies & security pass?}
    P -->|No| S
    P -->|Yes| T[Canary & ramp traffic in stages]
    T --> V{SLIs, synthetics, outcomes stable?}
    V -->|No| S
    V -->|Yes| F[Declare recovered & monitor post-incident]
~~~

Steps may run in parallel, yet **the gate to reopen traffic requires all mandatory criteria simultaneously**. Decision table:

| Stage | Actions | Exit evidence |
|---|---|---|
| **Detect** | Cross-check edge errors, business outcomes, customer reports | Incident timeline, scope, severity |
| **Contain** | Halt rollouts, shift traffic away from broken zones, disable side-effecting feature | Impact stops expanding |
| **Preserve** | Capture release/config digests, metrics, audits, DB/queue snapshots/offsets | Sufficient evidence for root cause and reconciliation |
| **Recover** | Runbook-driven rollback/rollforward, failover, or restore | Known deployment and authoritative data source |
| **Verify** | HTTP, data, dependencies, security, canary | PASS/FAIL report per criterion |
| **Reopen** | Stage traffic ramp with auto-stop guards | SLIs and business outcomes steady under live load |
| **Review** | Postmortem and action items | Root-cause hypotheses, regression tests |

### 3.1. Roles and Communication

Assign an **incident commander** coordinating timing/priorities, **technical leads** executing system recovery, a **data reconciliation** lead, someone verifying **security/tenant boundaries**, and stakeholder communications. Never let multiple responders run conflicting schema rollbacks/purges/replays without agreeing on one source of truth.

Log every key decision with **UTC timestamp, approver, command/change ID, stop conditions, expectations, and outcomes**. Never paste tokens, customer data, or secrets into public incident chats. Before full evidence arrives, communicate status accurately as **degraded / partial recovery**, never claiming "all transactions succeeded".

## 4. Stabilize and Choose Rollback vs. Rollforward

**Stopping the bleeding** often matters more than finding the root cause immediately. Depending on the failure, halt rollouts, pin the good version, cap concurrency, reduce traffic weights, pause side-effecting jobs, or put endpoints into controlled rejection mode.

### 4.1. Recovery Strategies

| Action | When appropriate | Risk to guard against |
|---|---|---|
| **Binary rollback** | App regression while schema/data remain compatible | Old binary breaks on new schema/migrations |
| **Rollforward hotfix** | Small bug with fast verifiable patch | Shipping extra changes into an unstable system |
| **Traffic rollback/failover** | Region/instance failing while sibling region healthy | Session/state loss, replica lag, quotas, DNS TTL |
| **Feature flag/kill switch** | New feature misbehaving with safe fallback | Flag hides UI only while background jobs keep running |
| **Selective write disable** | Uncertain commit state, double-charge risk | Temporary unavailability; must uphold error contracts |
| **Restore/point-in-time recovery** | Data corruption with verified backups | Lost post-restore-point writes, split-brain, duplicate replays |
| **Reconcile / replay** | Workflows missing messages/side effects | At-least-once delivery, ordering, dedup, external providers |

**Never equate code rollback with schema/data rollback.** If migrations altered columns, new data was written in new formats, or event shapes changed, old binaries may fail or misread. **Expand → migrate → contract** preserves compatibility: add compatible columns/fields first; deploy code reading/writing the intermediate shape; backfill; drop old parts only after observation windows close.

### 4.2. HTTP Example of Controlled Degraded Mode

When intentionally pausing checkout writes instead of accepting and losing orders:

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: checkout-741
Content-Type: application/json

{"customerId":"cus-17","items":[{"sku":"BOOK-01","quantity":1}]}

HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{"type":"https://api.example.test/problems/checkout-unavailable",
 "title":"Checkout temporarily unavailable","status":503,
 "code":"CHECKOUT_UNAVAILABLE"}
~~~

This depicts **two consecutive HTTP messages**, not a combined single message. **Retry-After: 30** is a hint in seconds, not a guarantee that retrying POST is safe. Clients should retry with the same intent/payload only when endpoints support durable **Idempotency-Key** or operation inquiry per policy. If the gateway rejected **before forwarding to the app**, evidence confirms no commit; if the connection dropped **after the app could have committed**, the outcome is uncertain.

**Never** return 200 for order creation and silently drop queues just to turn availability dashboards green. If switching an endpoint to 202, provide a **durable operation resource**, status polling, and dedicated completion SLA/SLOs.

## 5. Data Recovery: Backups, Transactions, Events, and Idempotency

Data usually dictates when an API can truly reopen. A rolled-back app may still face orders committed before the outage, payments already captured at providers, or queued messages replaying once connectivity returns.

### 5.1. Verify Sources of Truth and Real RPO

| Component | What to reconcile | Common hazards |
|---|---|---|
| **Primary database** | Latest committed revision, schema, constraints, transaction logs | Restoring wrong point in time, dropped writes |
| **Read replicas** | Replication lag, promotion/fencing, consistency modes | Stale reads or split-brain |
| **Redis/caches** | TTL, versioning, key scoping, invalidation lag | Serving stale data; cache is not backup |
| **Outbox/message broker** | Event IDs, offsets, acks, DLQs, consumer lag | Missed publishes, duplicate replays, ordering errors |
| **Idempotency ledger** | Tenant + operation + key, fingerprint, state, outcome, TTL | Retries causing extra side effects |
| **External payment/inventory** | Provider receipts/references, terminal statuses, callbacks | App records FAILED while provider succeeded |
| **Object storage** | Object versions, checksums, permissions, metadata | DB pointing to missing/inaccessible files |

**RPO is not measured by how fast a restore finishes.** Restoring a 10:00 DB snapshot at 10:30 might hit a 30-minute RTO while losing writes after 10:00. If business requires RPO=0 on payments, implement corresponding transactional durability/replication/reconciliation rather than **relying on stale snapshots**.

Restores must run in **approved environments or maintenance windows**, backed by backup inventories, decryption capability, checksums, recovery timelines, replication topologies, and rollback plans for the restore itself. **Never run destructive production restores automatically** merely because 5xx spiked.

### 5.2. Point-in-Time Recovery and Recently Written Data

Controlled workflow:

1. Block or coordinate new writes; establish a **fencing point** to prevent competing writers post-failover.
2. Select target recovery timestamp/LSN and verify backup + WAL/binlog replay reaches it cleanly.
3. Restore **into an isolated environment** first, verifying integrity, schemas, counts, constraints, data samples, and app compatibility.
4. Inventory transactions in the **potentially lost window**; cross-check outboxes, audits, external receipts, and request logs.
5. Choose **idempotent replay, reconciliation, or compensating actions**; never blindly copy rows from old systems into new DBs.
6. Verify ledgers and side effects before reopening write paths; preserve before/after evidence for postmortem.

If an incompatible schema migration ran, DB backups may **conflict with older binaries**. Treat code artifacts, configs, DB schema versions, and event schemas as one coupled recovery bundle rather than upgrading/downgrading pieces independently.

### 5.3. Reconciling Transactions Instead of Counting HTTP 201s

A reconciliation table must link at least:

~~~text
logical_intent_id  -> idempotency key + verified tenant + request fingerprint
order_id           -> DB committed order + current revision/state
outbox_event_id    -> event for order creation + published/acked state
provider_ref       -> payment/inventory external reference + outcome
operation_id       -> 202 workflow public status, terminal result
~~~

Example **read-only** PostgreSQL query detecting orders lacking an outbox event (adapt to real schema):

~~~sql
SELECT o.id, o.tenant_id, o.created_at
FROM orders AS o
WHERE o.created_at >= :incident_start
  AND o.created_at < :incident_end
  AND NOT EXISTS (
    SELECT 1
    FROM order_outbox AS e
    WHERE e.aggregate_id = o.id
      AND e.event_type = 'OrderCreated'
  );
~~~

**Do not conclude every returned row lost an event:** outbox rows might be archived, belong to a different flow, represent rolled-back transactions, or reflect schema differences. Cross-check audits/CDC and business rules. Execute queries with least-privilege accounts without dumping sensitive data into logs or chat.

Crucially, if a payment provider already charged, **resending POST with a new idempotency key** can double-charge. Look up provider receipts by merchant reference and provider key before initiating compensation or retries. **Exactly-once delivery** does not happen automatically just because a broker supports transactions; build **idempotent consumers** and unique constraints on intent/business keys.

### 5.4. Outbox, Retries, and Message Redrive

Safe rules when restarting consumers:

- **At-least-once**: an event may arrive twice. Consumers must check **event IDs or business intent keys** inside tight transactions.
- **Ordering**: event v19 arriving before v18 must not regress state, permissions, or cache pointers back to v18.
- **DLQ/redrive**: replay only after investigating poison causes, schema versions, and event scope; apply attempt limits and backoff.
- **Transactional outbox**: events commit with the source DB transaction; after crashes, relays may republish. Never equate broker acks with DB commits.
- **External actions**: require provider idempotency/inquiry and reconciliation because local DB transactions never cover external payment providers.

For caches post-restore, **invalidate or version namespaces** by data generation so Redis/CDNs from a "future" timeline or old schema never serve incompatible bodies. **Flushing all caches at once** risks a DB stampede when traffic opens; apply warm-up, rate limits, and origin concurrency guards.

## 6. Verifying the REST Contract After Recovery

Contracts cover more than green status codes. Verify **methods/URIs, media types, schemas, response headers, security, idempotency, and error codes** at the exact boundary clients use (ideally through the gateway/edge).

### 6.1. Smoke/Contract Test Matrix

| Action | Expected outcome | Post-incident rationale |
|---|---|---|
| Owner GET /api/orders/{id} | 200 JSON matching schema, tenant, ETag/cache per contract | Verifies routing, auth, and DB |
| GET non-existent order | 404 Problem Details | Confirms mapping and zero stack leaks |
| GET another tenant's order | 403/404 per policy, **never 200/304** | Blocks BOLA post-rollback |
| POST valid order | 201 + Location or 202 + operation URI | Confirms create contract restored |
| POST same key + payload | Replays outcome per contract, **1 side effect** | Prevents duplicate orders |
| POST old key + different payload | 409 with stable error code | Confirms ledger/fingerprint intact |
| POST invalid body | 400/422 per contract with field errors | Ensures validation is active |
| GET with latest If-None-Match | 304 without body while still authorized | Confirms validators and cache |
| PATCH with stale If-Match | 412, DB untouched | Verifies concurrency post-schema changes |
| GET collection with cursor | Items, next link/cursor, accurate sort | No duplicated/skipped records |
| Quota exhausted/overload | 429/503 + Retry-After where applicable | Prevents retry storms |
| Missing/bad/expired token | 401 + proper WWW-Authenticate | Verifies identity integration |
| Valid scope, wrong resource owner | 403/404; zero data leaked | Verifies ACL/tenant checks |
| CORS preflight from allowed origin | OPTIONS returns proper headers, skips JWT requirement | Browser APIs work again |

Smoke tests need not run **every side-effecting flow with real money**. Use dedicated test accounts/tenants, sandbox providers, test-scoped idempotency keys, rate limits, and approved cleanup/compensation. A 201 in sandbox **does not prove** production providers reconciled transactions from the outage window.

### 6.2. Examples of 201/202 and RFC 9457 Errors

~~~http
HTTP/1.1 201 Created
Location: /api/orders/ord-741
Content-Type: application/json
Cache-Control: no-store

{"id":"ord-741","status":"CREATED"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /api/operations/op-741
Content-Type: application/json

{"operationId":"op-741","state":"PENDING"}
~~~

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/idempotency-conflict",
 "title":"Conflicting idempotency intent","status":409,
 "code":"IDEMPOTENCY_KEY_REUSED"}
~~~

**201** means the resource was created; **202** means accepted for incomplete processing requiring outcome polling. **Problem Details (RFC 9457)** provides type/title/status/detail/instance plus example extension `code`. Post-recovery, error schemas must stay compatible with OpenAPI and older clients—never letting gateways silently replace contracted JSON with default HTML error pages.

### 6.3. Conditional GETs, Caching, and Authority

After restores or rollbacks, **Cache-Control/ETag/Last-Modified** may fall out of sync with underlying data versions. Check:

1. Source of truth holds the expected revision.
2. Redis/local caches do not retain representations from rolled-back releases/schemas.
3. CDNs/browsers might still serve fresh TTL entries; verify practical staleness bounds.
4. **Stale `If-None-Match`** returns **200 with fresh body** once origin updates past allowed staleness.
5. **304** is evaluated **only after authentication and authorization**, never letting ETags confirm an order's existence to a principal whose access was revoked.

Returning a cached 200 within TTL fits **bounded staleness** occasionally, yet **breaks** checkout price locking or read-your-writes contracts post-commit. Never treat **random cache-busting query strings** as proof of cache invalidation: they merely hit a different cache key.

### 6.4. OpenAPI and Consumer Compatibility

Diff the **published OpenAPI artifact** against the recovered release's OpenAPI: paths, HTTP methods, required fields, enums, nullability, error codes, response headers, and security schemes. **Backward-compatible schemas** do not guarantee runtime correctness, so send real requests to canary routes—especially with gateway rewrites, WAFs, auth policies, or custom CORS configs.

If the recovered version does not understand a field sent by newer clients, **never silently discard business-meaningful fields** just to keep 2xx responses flowing. Keep a compatible release, roll forward, or route versions explicitly per contract. **Never roll back authorization** to looser rules simply to make contract tests pass.

## 7. Verifying Dependencies and Cascading Failures

An API can report Ready while dependencies are **slow, serving stale data, or misauthorizing**. Checking "TCP connect succeeds" does not prove semantics.

| Dependency | Verify during recovery | Common failure |
|---|---|---|
| **DNS/TLS/ingress** | Cert/hostname, chain, routing, HTTP version, timeouts | Expired/old cert, misrouting, edge 502s |
| **API gateway/WAF** | Rewrites, auth, rate limits, body caps, caching, CORS | External 401/403/429s, altered responses |
| **OIDC/JWT issuer/JWKS** | Issuer/audience/key rotation, clock skew, refresh | Sudden 401 waves, stale key caches |
| **Database leader/replicas** | Writable leader, transaction commits, lag, migration state | Split-brain, stale reads, deadlocks |
| **Redis** | Connectivity, key namespaces/TTLs, versions, evictions | Cache poisoning, restart stampedes |
| **Message broker/outbox** | Lag, DLQ, publish/consume, event versions | HTTP 202 works while jobs stall |
| **Payment/inventory** | Sandbox/live provider health, inquiry, idempotency contract | Unknown outcomes after timeouts |
| **Object store/search** | Access, checksums/versions, projection lag | Broken links, stale search results |
| **Observability** | Scrape/trace/log coverage, timestamps, dashboard alerts | "Zero errors" because telemetry dropped |

Verify along **real user traffic paths**, not just internal hostnames. When dependencies lag, circuit breakers, retries, and timeouts need an end-to-end budget; uncoordinated multi-layer retries multiply post-failover load.

### 7.1. Readiness, Liveness, and Startup Are Distinct

- **Liveness** answers: does the process need restarting because it stopped making progress? Never tie every downstream outage to liveness, or the whole cluster restart-loops when the DB fails.
- **Readiness** answers: is this instance ready **to receive this class of traffic**? Reflect essential readiness without expensive checks that hammer failing dependencies.
- **Startup** grants reasonable initialization/warmup time before other probes evaluate.

Spring Boot Actuator exposes health probe groups in supported setups, yet **readiness=UP does not verify business workflows or data integrity**. On multi-capability APIs, overly broad readiness can block healthy read endpoints because the payment API is down. Consider endpoint-level **degraded modes** with clear 503 responses instead of forcing every pod NotReady.

## 8. Java/Spring Boot: Verifying Recovery with Meaningful Signals

A Spring Boot API can expose health probes for orchestrators and separate operational checks for **operators**, yet probes must never create orders, charge cards, or scan huge tables every second.

### 8.1. Actuator and Probes

Spring Boot configuration example with **spring-boot-starter-actuator**:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Liveness/readiness are exposed at **/actuator/health/liveness** and **/actuator/health/readiness** when supported by the environment and version. **/actuator/prometheus** requires the matching metrics registry and must be locked down by network/identity policies. **Never expose DB URLs, secrets, or topology details** to public callers; separate management ports or enforce auth/mTLS.

Never put **all dependencies** in liveness. During DB failover, restarting all pods concurrently slows recovery. Readiness should indicate **inability to serve traffic**, not serve as a full functional suite. For multi-capability APIs where only checkout fails while read-only routes stay healthy, favor route-level policies or degraded responses over a single global UP/DOWN flag.

### 8.2. Bounded HealthIndicators

A lightweight dependency check can report DOWN/UNKNOWN for internal dashboards:

~~~java
import java.time.Duration;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

interface DependencyProbe {
    // Bounded check with timeout and zero side effects.
    boolean isReachableWithin(Duration timeout);
}

@Component("orderDatabase")
class OrderDatabaseHealthIndicator implements HealthIndicator {
    private final DependencyProbe probe;

    OrderDatabaseHealthIndicator(DependencyProbe probe) {
        this.probe = probe;
    }

    @Override
    public Health health() {
        try {
            boolean ok = probe.isReachableWithin(
                Duration.ofMillis(250));
            return ok ? Health.up().build()
                      : Health.down().build();
        } catch (Exception failure) {
            // Never attach sensitive exceptions/messages.
            return Health.down().build();
        }
    }
}
~~~

This is a **fragment**: `DependencyProbe` and group inclusion must be implemented separately; readiness groups do not include this bean automatically. Configure group inclusion explicitly per Boot version. Never let probes generate heavy traffic against a struggling DB, leak exceptions to the Internet, or place high-latency external payment checks inside liveness.

### 8.3. HTTP-Testable Degraded Mode

Example temporarily closing checkout cleanly during reconciliation:

~~~java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;

interface RecoveryGate {
    boolean acceptingNewOrders();
}

@RestController
@RequestMapping("/api/orders")
class OrdersRecoveryController {
    private final RecoveryGate gate;
    private final OrdersCommandService orders;

    OrdersRecoveryController(RecoveryGate gate,
                             OrdersCommandService orders) {
        this.gate = gate;
        this.orders = orders;
    }

    @PostMapping(consumes = "application/json")
    ResponseEntity<?> create(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody CreateOrderRequest input,
            @AuthenticationPrincipal Jwt jwt) {
        // Must pass SecurityFilterChain (JWT, scopes) first.
        if (!gate.acceptingNewOrders()) {
            ProblemDetail p = ProblemDetail.forStatus(
                HttpStatus.SERVICE_UNAVAILABLE);
            p.setTitle("Checkout temporarily unavailable");
            p.setProperty("code", "CHECKOUT_UNAVAILABLE");
            return ResponseEntity.status(
                    HttpStatus.SERVICE_UNAVAILABLE)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .header("Retry-After", "30")
                .cacheControl(CacheControl.noStore())
                .body(p);
        }
        return orders.createAuthorized(jwt, key, input);
    }
}
~~~

**This illustrates only the gate**, not a complete controller: `CreateOrderRequest`, `OrdersCommandService`, authorization, validation, and idempotency must be implemented. **Never deploy duplicate parallel routes** alongside the real `OrdersController`; place the gate inside the existing handler/service/filter. Apply **@Valid** and strict validation in production; distribute the gate's source of truth consistently across pods with change audits.

When the gate closes, verify **zero new business side effects**, not merely 503 status codes. Requests already inside the app when the gate closes need explicit handling for in-flight transactions/ledgers; never kill transactions mid-way and assume they rolled back. A feature flag alone does not stop external side effects.

## 9. Security and Cache Recovery After Configuration Changes

During auth incidents, "disabling the JWT validator" might bring back HTTP 200s while leaving the system **insecurely broken**. After failovers, verify:

- **JWT verification:** signatures, issuer, audience, exp/nbf, JWKS rotation/caching, key availability. Never trust client-sent X-User/X-Tenant headers.
- **Authorization:** action scopes/roles, per-object tenant/owner/membership; user A GET must never read order B.
- **Service-to-service:** mTLS/credential rotation, audiences, delegated identities; never fall back to global admin credentials.
- **CORS/CSRF:** frontend OPTIONS preflights succeed; cookie-based POSTs keep CSRF defenses. CORS is not authentication.
- **Audit:** log config changes, gate toggles, data repairs, replays, and privilege changes; never log raw tokens, payment details, or PII.
- **Cache isolation:** key caches by verified tenant/representation; revoked/expired tokens must never receive private bodies or 304s via stale ETags.

### 9.1. DB Restored While CDN/Redis Still Serves Newer/Old Versions

Suppose the DB restored/migrated to generation **g42** while Redis still holds JSON serialized by old release **g41**. Key prefixes like **catalog:g42:...** or bumping cache namespaces, paired with provider TTL/purges and bounded warm-up, resolve conflicts cleanly. Never wipe all of Redis and immediately open 100% traffic, causing a DB stampede.

When **write paths** require authoritative prices/stock, read the primary source inside the transaction or check version policies rather than trusting cached catalog GETs. When a user loses access, `no-store` on new responses does not purge copies cached under earlier policies: evaluate explicit cache purges and security incident response.

## 10. Automated Tests Using MockMvc, HTTP Clients, and DBs

### 10.1. MockMvc Verifying 503 When Gate Is Closed

Spring MVC test with SecurityFilterChain, gate, and command service wired/mocked cleanly:

~~~java
@Test
void closedGateReturns503WithoutCreatingOrder() throws Exception {
    given(gate.acceptingNewOrders()).willReturn(false);

    mvc.perform(post("/api/orders")
            .with(jwt()
                .jwt(j -> j.subject("buyer-17")
                    .claim("tenant_id", "tenant-A"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.create")))
            .header("Idempotency-Key", "recovery-test-741")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"customerId":"cus-17",
                 "items":[{"sku":"BOOK-01","quantity":1}]}
                """))
        .andExpect(status().isServiceUnavailable())
        .andExpect(header().string("Retry-After", "30"))
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
        .andExpect(jsonPath("$.code")
            .value("CHECKOUT_UNAVAILABLE"));

    verifyNoInteractions(orders);
}
~~~

This is a **test fragment** needing JUnit 5, Mockito, MockMvc, Spring Security Test, JSON fixtures, and imports. **`jwt()` simulates an authenticated principal** without testing rejection of invalid signatures/issuers/audiences; verify the real decoder in security integration tests. **`verifyNoInteractions` on mocks** does not prove zero background consumer side effects: still test DB/outbox/providers and in-flight handling.

### 10.2. Reconciliation Tests Against a Real Database

Valuable post-restore assertions:

~~~text
Given: 2 POST attempts, SAME tenant, key, payload
When:  first attempt commits order and outbox, HTTP response drops
       second attempt retries with same key
Then:  1 order, 1 logical intent, 1 payment effect
       ledger fingerprint and outcome replay accurately

Given: consumer receives 2 copies of event OrderCreated(eventId=E)
When:  redriven via broker
Then:  downstream side effect applied once

Given: tenants A and B own distinct fixture orders
When:  user A GETs order B
Then:  403/404 per policy, zero JSON/cache/ETag leak
~~~

Use **Testcontainers** or a production-like DB/broker/provider sandbox; assert **unique constraints, transaction commits, event offsets, and provider receipts**, not just JSON responses. Testing **post-commit response loss** is vital because clients often assume failure and issue new intents. Inquiry/reconciliation against real providers requires dedicated permissions and guards; never fire arbitrary test charges.

### 10.3. WebTestClient or Java HttpClient Against a Live Server

**WebTestClient.bindToServer** tests REST APIs identically regardless of Spring MVC or WebFlux internals:

~~~java
WebTestClient remote = WebTestClient.bindToServer()
    .baseUrl(recoveredBaseUrl)   // canary/test environment URL
    .responseTimeout(Duration.ofSeconds(5))
    .build();

remote.get()
    .uri("/api/orders/{id}", knownSafeOrderId)
    .headers(h -> h.setBearerAuth(validTestAccessToken))
    .exchange()
    .expectStatus().isOk()
    .expectHeader().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON)
    .expectBody()
    .jsonPath("$.id").isEqualTo(knownSafeOrderId);
~~~

This fragment requires URL/identity fixtures and test dependencies; **`validTestAccessToken` must be a real token from a test identity provider** when calling over real HTTP sockets. `mockJwt()` in mock-bound tests never mints real server tokens. Also test cross-tenant 403/404, missing-token 401, and required frontend CORS headers.

To test **downstream timeouts/503s**, use **WireMock/MockWebServer** for inventory/payment or fault injection in authorized environments; confirm clients apply deadlines, backoff/jitter, `Retry-After`, and **never retry non-idempotent POSTs**. Test schema rollbacks with older release binaries in staging rather than discovering breakage in production.

## 11. Acceptance Gates and Staged Traffic Reopening

Traffic reopening needs **canaries**, observation windows, and stop criteria. Percentages below are illustrative, not universal formulas:

~~~text
0% write traffic: restore + verify data/ledgers/dependencies
1% canary:        safe reads + synthetic creates in approved sandbox/scope
5% -> 25%:        verify JWT, HTTP contract, DB/queue lag, 5xx/p99
50% -> 100%:      confirm real outcome SLIs, zero new duplicate/lost intents
post-reopen:      watch longer workflow deadlines and reconciliation
~~~

Especially during **region failover**, never open writes in two regions concurrently if both could consider themselves leader. Enforce **fencing/leader election/quorums** and data consistency rules. Canaries can **read** from a recovering region while writes remain paused; reopen POSTs only after ledger/payment reconciliation is trustworthy.

### 11.1. Sign-Off Release Gates

| Gate | Pass criteria | Fail/rollback trigger |
|---|---|---|
| **G1 – Runtime** | Pods/probes steady, edge routing/TLS valid | Restart loops, rising 502/503 |
| **G2 – HTTP contract** | CRUD/202/errors/headers/OpenAPI accurate | 201→200, missing Location, broken JSON |
| **G3 – Security** | JWT issuer/audience, tenant ACLs, CORS/CSRF pass | BOLA, invalid tokens accepted |
| **G4 – Data** | Zero lost/duplicated intents past RPO; ledger/outbox reconciled | Missing payment receipts, double charges |
| **G5 – Dependencies** | DB lag/Redis/cache/broker/provider within bounds | Continuously growing queue lag, staleness past bounds |
| **G6 – SLI** | Availability, latency, terminal outcomes steady | Error-budget burn exceeds guardrails |
| **G7 – Observation** | Metrics, logs, traces, audits cover all hops | Insufficient telemetry to detect regressions |

When a gate fails yet emergency service is required, you may **open a low-risk read-only subset** if security/data constraints allow. Approve and communicate this explicitly as **partial service**, never full recovery.

### 11.2. SLIs and Error Budgets During Recovery

Do not look solely at application 5xx: the gateway might emit 504s or the CDN might serve stale cached 200s, making app dashboards look falsely healthy. Track:

- **Request availability:** eligible requests across the edge, status/error breakdown, 5xx/429 per policy.
- **Latency:** fraction under threshold and p95/p99; separate edge queueing from app/downstream time.
- **Business completion:** unique accepted intents reaching terminal state within deadlines; not just 201/202.
- **Correctness:** duplicate orders/charges, reconciliation backlogs, DB vs. provider mismatches, cache staleness past bounds.
- **Saturation:** DB connections, CPU/memory, queue lag, Redis misses, cache stampedes, thread/event-loop backlogs.
- **Telemetry coverage:** metric scrape gaps, clock skew, stale dashboards, sampling configs, audit event streams.

**Burn rate** compares observed error rate to the SLO's error-budget fraction. For example, 99.9% availability gives a 0.1% error budget; a short window with 1% errors burns budget at roughly **10×**, evaluated alongside traffic volume, incident severity, and alert policies. Never treat biased sampled traces as the denominator for SLO rates.

### 11.3. Conditions to Pause Canary

Pause or dial back traffic if **any hard condition** fires: tenant isolation breach, double charges, schema corruption making data unreadable, split-brain, lost idempotency ledger, or runaway downstream load shedding failures. **Non-corrupting** issues like elevated p95 can follow agreed canary thresholds and error budgets.

**Never track only overall 200 ratios post-canary**: high-volume GET endpoints mask rare yet vital checkout POST failures. Stratify by operation, tenant tier, and region enough to catch regressions without exploding label cardinality or leaking customer PII.

## 12. Executable Short Runbook Template

Runbooks must embed **environment parameters**, approvers, metric sources, and real dashboard links. This template shows **non-destructive** steps:

~~~text
INCIDENT ID:                 INC-2026-XYZ
SERVICE:                     orders-api
REGION / RELEASE:            <region> / <build-digest>
IMPACTED METHODS:            POST /api/orders, GET /api/operations/{id}
RECOVERY LEAD:               <on-call>
DATA RECONCILIATION OWNER:   <data-owner>
LAST KNOWN GOOD:             <build + schema + config + policy revision>
TARGET:                      RTO <agreed>; RPO per dataset <agreed>

1. Freeze further rollout, limit new side effects.
2. Capture edge/app metrics, config digest, DB/queue/outbox offsets.
3. Choose rollback/rollforward/restore; record approval and risk.
4. Verify DB and provider reconciliation; no new duplicate charges.
5. Verify security + HTTP/OpenAPI contract with safe fixtures.
6. Verify dependent services and caching/queue convergence.
7. Canary 1% -> 5% -> 25% -> full per approved thresholds.
8. Mark recovered only after G1-G7 PASS; monitor delayed outcomes.
9. Publish timeline, customer impact and follow-up owners.
~~~

**Never paste destructive database commands** into general runbooks anyone can copy-paste. Actions like replica promotion, point-in-time restores, offset resets, or DLQ redrives require separate procedures with preflights, dry-runs where supported, controlled execution, and rollback/compensation plans.

### 12.1. Rules for Customer Communications

Messaging should distinguish **failed requests**, **requests with unknown outcomes**, and **reconciled transactions**. If a user hits a timeout placing an order, never tell them to "click again to be sure" without verified idempotency. Provide **operation status / order lookup** or reference-based support reconciliation rather than letting customers trigger extra payments when the outcome is unknown.

## 13. Periodic Drills and Design Improvements

Safe recovery requires testing **before incidents occur**. Approved drill scenarios:

| Drill | Simulated fault | What must be proven |
|---|---|---|
| **Schema-compatible rollback** | Deploy broken release then roll back binary | Old version reads intermediate schema/data cleanly |
| **DB failover** | Isolate test leader | Zero split-brain, writes fenced, read lag bounded |
| **Redis outage** | Slow/kill cache | Zero DB stampede, accurate data, degraded response |
| **JWKS rotation** | Swap signing key in test issuer | New key verifies, old key expires per policy |
| **Broker/consumer lag** | Pause consumer, redrive events | Zero lost/duplicated business effects, lag drains |
| **Gateway fault** | Inject 503/504 or alter CORS headers | HTTP contract tests detect, clients retry safely |
| **Unknown payment outcome** | Provider commits then drops response | Inquiry + stable key prevent double charge |
| **Stale CDN** | Delay purge after update | Bounded staleness upheld, zero ACL leaks |
| **Observability loss** | Cut metrics scraping briefly | No-data alert fires, never falsely claims 100% availability |

Record **actual RTO, observed RPO, lost data/side effects, time-to-detection, manual steps, and runbook defects**. Drills testing only "pod came back Running" fail to measure contract, data, or dependency recovery.

## 14. Hands-On Exercises and Answer Guides

**Exercise 1 — Pods green, checkout still stuck.** After rollback, liveness/readiness are UP and POST returns 202, yet 30% of operations stay PENDING past 10 minutes. Is it recovered? **Answer:** No. Check business completion SLIs, queue/outbox lag, workers, and provider reconciliation; 202 only means accepted.

**Exercise 2 — RTO and RPO.** API was down 20 minutes; DB restored from a snapshot 45 minutes old while orders had committed in the gap. Did you meet a 30-minute RTO and RPO 0? **Answer:** RTO may be met if service fully resumed within 20 minutes, yet **RPO 0 failed** if committed writes were lost. Reconcile/replay safely from logs/providers/outboxes.

**Exercise 3 — Token after failover.** Valid JWTs signed by a newly rotated issuer key return 401 on one pod yet succeed on another. **Answer:** Inspect JWKS cache/rotation, issuer/audience/clock skew, and per-pod decoder configs; never disable signature validation to silence 401s.

**Exercise 4 — Timeout after commit.** A Java client loses a POST response while the DB holds the order and the provider charged. The client wants to resend POST with a new Idempotency-Key. **Answer:** No. Reuse the same key/intent per contract, query operation/provider receipts, and reconcile; a new key risks duplicate side effects.

**Exercise 5 — Event replay.** A consumer receives the same `OrderCreated` event three times after the broker recovers. **Answer:** Consumers require idempotent processing, unique event/business keys, and transactions; verify ledger/outbox/payment effects ran once.

**Exercise 6 — 304 after permission revocation.** A user previously viewed an order, then lost membership; `GET` with `If-None-Match` still gets 304 from cache. **Answer:** Security bug. Check auth/tenant ACLs before conditional responses; invalidate or bypass private caches, using `no-store` where appropriate.

**Exercise 7 — Code rollback after DB migration.** The older binary misreads a column whose type changed. **Answer:** Stop blind rollback; use expand-contract, compatibility matrices, or an approved rollforward patch/restore tested against real datasets.

**Exercise 8 — Falsely green canary metrics.** The app reports 99.99% HTTP 200s, yet edge 504s spike and customers lose orders. **Answer:** The app never sees requests dying at the gateway; measure at the edge and by logical intent completion, checking telemetry coverage and reconciliation.

**Exercise 9 — Cache stampede.** To clear stale data, all Redis keys are flushed and 100% traffic opens at once; the DB connection pool exhausts. **Answer:** Use namespace versioning/targeted purges, warm-up, bounded loads, staged traffic, and DB concurrency limiters; never flush wholesale without a plan.

**Exercise 10 — Gate priority.** Smoke GET returns 200, contracts and JWTs pass, yet 17 payment receipts remain unmatched to orders. Do you open checkout to 100%? **Answer:** No if reconciliation is a mandatory gate. Scope traffic, resolve unknown outcomes, and guard against double charges before opening writes.

## 15. Incident Closure Checklist

- [ ] Documented incident scope, impact, per-dataset RTO/RPO, and last-known-good timestamp?
- [ ] Approved rollback/rollforward/restore decision with owner, milestones, and stop conditions?
- [ ] Code, schemas, configs, auth policies, and event schemas verified mutually compatible?
- [ ] Source of truth integrity checked; DB replica lag, fencing, and transaction states safe?
- [ ] Idempotency ledger, outbox, broker offsets, DLQs, and provider receipts reconciled?
- [ ] Zero duplicate side effects, missing committed orders, or jobs stuck past thresholds?
- [ ] HTTP URIs/methods/statuses/content/schemas, OpenAPI, ETag/304, 409/412, and 429/503 verified?
- [ ] JWT issuer/audience/JWKS, scopes/tenant/owner ACLs, CORS/CSRF, and audits match policy?
- [ ] Redis/CDN/browser caches, negative caching, and data generations serving zero stale/wrong data?
- [ ] Probes, gateways, databases, message brokers, and key downstreams steady?
- [ ] Smoke/contract, database integration, and synthetic tests passing—not just controller mocks?
- [ ] Canary tracking 5xx/p95/p99/business outcomes, load caps, and auto-stop rules?
- [ ] Metrics/logs/traces/audits maintain coverage with zero tokens/PII leaked in reports?
- [ ] Customer updates distinguish failed requests from uncertain transaction outcomes?
- [ ] Timeline report, root-cause hypotheses, drill items, and owned action items recorded?

**Conclusion:** Recovering a REST API after an incident means **restoring a system of contracts and state**, not merely restarting processes or rolling back images. HTTP/OpenAPI contracts must remain true for clients; data, idempotency, and workflows must reconcile against durable sources; auth, caches, and dependencies must be verified. Only when **runtime, contract, security, data, dependencies, SLIs, and observability** gates all pass is reopening traffic justified.

# 429, Exhausted Pools, and Inconsistent Configuration Limits

## 1. Incident Scenario: Seeing 429 Does Not Mean the Client Called Too Fast

A REST API named **Orders API** accepts order placements, calls Inventory API, and uses PostgreSQL. The stack includes an API gateway, multiple Spring Boot pods, Redis for distributed quotas, and HikariCP managing JDBC connections.

One morning, a partner receives responses like:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 20

{"type":"https://api.example.test/problems/rate-limit",
 "title":"Too Many Requests","status":429}
~~~

Support immediately concludes: "The partner is calling too fast; tell them to slow down." Yet dashboards show total requests/s flat, p99 latency climbing from 150 ms to 4 seconds, and `hikaricp.connections.pending` spiking across pods. After a config tweak, some clients receive `503` while others still receive `429`.

Several hypotheses can be true at once:

- **Genuine quota exceeded:** the partner's API key exhausted 100 requests/minute, and the gateway returned `429` per contract.
- **Database pool exhausted:** HikariCP has 12 connections, all held by transactions waiting on downstream HTTP calls; incoming requests queue and time out. That is not proof the client exceeded quota.
- **HTTP pool to Inventory exhausted:** 30 connections per route are all leased; requests queue to acquire slots. An adapter or gateway may be mis-mapping this failure to `429`.
- **Inconsistent limits:** the gateway allows 100 requests/minute per client, the service limits 50/10 seconds per tenant, Redis uses a bad key, and downstream limits 200 requests/minute across **one shared credential**.
- **Multiple replicas:** each pod tracks an independent in-memory quota; autoscaling or sticky routing changes effective quota with pod count and traffic paths.
- **Retry storm:** clients get `503`/timeouts and retry without jitter; retries quickly blow past quotas, generating secondary `429`s even though a dependency outage started it.

**Never "fix" the incident by raising every limit.** Growing pools can overwhelm the database; raising rate limits can overload downstream services; extending timeouts holds connections longer and builds deeper queues.

This lesson belongs to the **Troubleshooting** chapter of module **INTEGRATION_API_REST**. We use HTTP statuses, REST resources, Java/Spring, quotas, authorization, connection pools, tracing, load tests, and verification to answer three questions: **Who rejected the request? Why was it rejected? Which limit was actually hit?**

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `429 Too Many Requests` from `503 Service Unavailable`, `502/504`, and transport errors.
2. Interpret HikariCP, HTTP client pool, upstream connection limit, and distributed limiter signals accurately.
3. Spot mismatches in **key, scope, time unit, configuration, pod count, and deadlines** across gateway, application, and downstream services.
4. Execute an ordered runbook: verify user impact → locate response-origin layer → measure pools/quotas → isolate root cause → mitigate safely → verify.
5. Implement Java/Spring Boot, Micrometer, SQL, HTTP responses, and integration/concurrency fault tests.
6. Design quotas, concurrency caps, and bounded timeouts that avoid retry storms or duplicate side effects.

## 2. Read the HTTP Status Correctly Before Opening Dashboards

### 2.1. 429 Is a Consumer Quota Decision

**RFC 6585** defines `429 Too Many Requests` when a user/client sends too many requests within a time window. The server defines counting rules, keys, and limits per policy, and may include `Retry-After`.

~~~http
GET /api/orders?page=0 HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token

HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 18
Cache-Control: no-store
X-Request-Id: req-4d92

{
  "type": "https://api.example.test/problems/client-rate-limit",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Allowed API call quota has been exceeded.",
  "code": "CLIENT_RATE_LIMITED",
  "requestId": "req-4d92"
}
~~~

Here `Retry-After: 18` means **seconds**, not milliseconds. `Retry-After` may also be an HTTP-date per RFC 9110. The header may be omitted if the server cannot predict the next valid window. `429` **must not be stored by HTTP caches** per RFC 6585; `Cache-Control: no-store` reinforces intent and guards against misconfigured custom caches.

**What to verify:** is `quota_subject` an authenticated valid consumer, which `policy_id` triggered rejection, did current usage truly exceed the threshold/window, and was the request blocked **before** executing side effects? `429` does not mean CPU or database connections are exhausted.

### 2.2. 503 Means the Service Cannot Serve a Valid Request

If Orders API cannot acquire a DB connection because the pool is full or a dependency prevents processing, it can return **`503 Service Unavailable`** per contract instead of blaming the consumer.

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-79c2

{
  "type": "https://api.example.test/problems/service-busy",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "The service is temporarily unable to process the request.",
  "code": "DATABASE_CONNECTION_CAPACITY",
  "requestId": "req-79c2"
}
~~~

Never invent `Retry-After: 5` without a reliable estimate of recovery. Returning `503` **does not prove** every node or every route is broken: only endpoints using Inventory or the database may be impacted. Under severe overload, the server may lack resources to emit any HTTP response, leaving clients with timeouts or resets.

### 2.3. Other Related Codes

| Signal | Distinguishing cause | Initial action |
|---|---|---|
| **429** | Caller/quota key exceeded usage policy | Verify key, limit, window, `Retry-After`; throttle |
| **503** | Service temporarily unable to handle due to overload/maintenance/dependency | Inspect saturation, load shedding, retry budgets |
| **502** | Gateway/proxy received an invalid upstream response | Inspect protocol, resets, proxy/upstream logs |
| **504** | Gateway/proxy did not receive a timely response from upstream | Inspect timeout budgets, p99, queues, and traces |
| **500** | Unclassified internal server error | Inspect redacted stack traces, exceptions, and deploys |
| **408** | Server did not receive the complete client request in time | Check client/network and request completion |
| **401/403** | Unauthenticated or unauthorized | Check tokens/scopes/policies; never raise quotas to fix |
| **Transport timeout/reset** | No reliable HTTP response reached caller | Determine how far request traveled; side effects may be `UNKNOWN` |

**Common trap:** Inventory returns `429` because Orders exhausted its shared provider quota. You should not necessarily **pass `429` straight through** to Orders' end user, because that user may not have exceeded any Orders quota. When a **service-wide** limit or shared credential is hit, Orders may need to return `503` or a documented degraded state with a code like `INVENTORY_PROVIDER_THROTTLED`. Only if the API is a transparent proxy and the quota belongs to the calling consumer itself does `429` fit. Choose status based on **who owns the quota**, not by blindly copying upstream status codes.

### 2.4. "Valid HTTP" Errors Can Still Impact Reliability

A burst of `429`s is **expected behavior** if the client genuinely exceeded its published quota. Yet `429`s for well-behaved traffic due to misconfiguration remain a quality incident even though they are 4xx. Likewise, post-deploy routing `404`s or broken scope `403`s are incidents. When measuring SLOs, separate expected client rejections from valid requests failing rather than excluding **all 4xx** automatically.

## 3. Request Path and Enforcement Points

~~~mermaid
flowchart TD
    C[Browser / Partner / Batch client] --> E[CDN / WAF / API Gateway]
    E -->|quota key, IP, clientId| Q{Gateway quota}
    Q -->|exceeded| R429[429 from gateway]
    Q -->|allowed| A[Spring Orders API - multiple pods]
    A -->|identity + tenant| R{App limiter / bulkhead}
    R -->|user/tenant quota| APP429[429 from application]
    R -->|global workload full| APP503[503 load shedding]
    R --> S[Service / @Transactional / repositories]
    S --> H[HikariCP / JDBC]
    H --> DB[(PostgreSQL)]
    S --> P[Apache HTTP Pool / RestClient]
    P --> I[Inventory API]
    I --> UPQ{Provider quota}
    UPQ -->|shared key exhausted| U429[429 from provider]
~~~

**A single request can hit multiple limiters**: WAF IP throttle, gateway client quota, application tenant quota, concurrency bulkhead, Hikari `maximumPoolSize`, HTTP max connections per route, database `max_connections`, and Inventory per-account quota. They differ in **units, keys, responsible subjects, and exceedance semantics**.

### 3.1. Matrix of Limits to Inspect

| Layer | Key / unit | Limit type | Signal when exceeded | Owner |
|---|---|---|---|---|
| WAF / edge | IP/network, req/s, bot policy | Abuse protection | `429`/`403` or connection drop per config | Security / edge |
| API gateway | Verified client ID / API key, req/min | Rate / quota | Typically `429` | API platform |
| Service limiter | Tenant/user/route, tokens/s or req/window | Business quota | `429` if caller itself exceeded | API team |
| App bulkhead | In-flight jobs/route/service | Concurrency | `503` when shared capacity is full | API team |
| HikariCP | Physical JDBC connections/pod | Pool capacity | Acquire timeout/exception; typically mapped to `503` | API team / DBA |
| PostgreSQL | DB connections/cluster, locks, CPU/IO | Real DB capacity | Connection rejection, SQL errors/slow queries | DBA / platform |
| HTTP connection manager | Connections/route/pod, pending acquire | Transport capacity | Acquire timeout; not caller quota | API team |
| Inventory provider | Credential/account/merchant, req/min or concurrency | Downstream quota | `429` at **Inventory**; outbound caller status may differ | Integration / provider |

No single "API rate limit" figure captures all of these. If a legitimate client is rejected by an app bulkhead while gateway quota has plenty of headroom, labeling it `CLIENT_RATE_LIMITED` is wrong. Diagnosis must trace the **source layer**.

### 3.2. Beware Conflating IP, User, Client, and Tenant

- **IP:** many users behind NAT or a corporate proxy share one IP. Low IP quotas penalize legitimate users sharing a network.
- **Client/app ID:** must come from a verified access token, mTLS principal, or validated API key—never trust a browser-set `X-Client-Id` header.
- **User ID:** one user can use multiple apps; identical `sub` values from different issuers must never be merged. Combine `issuer + subject` and verified dimensions as needed.
- **Tenant:** one tenant has many users; per-tenant and per-user quotas serve different purposes. A `tenantId` in the URL must match verified membership/permissions rather than granting usage rights just because the client passed it.
- **Provider account:** all pods may share **one credential**; provider quota is a **cluster-wide total**, not per-tenant unless the provider explicitly partitions it.

With reverse proxies, trust `X-Forwarded-For`/`Forwarded` only from **configured trusted proxies**, never accepting raw client IPs spoofed from the Internet. This protects both rate limiting and access control.

## 4. Three Symptom Patterns: Real Quota, Exhausted Pool, and Drifted Config

| Observation | Caller truly exceeded quota | Hikari/HTTP pool exhausted | Inconsistent limits |
|---|---|---|---|
| HTTP seen by client | `429` with clear policy | `503`/`504`/timeout; occasionally `429` **from wrong mapping** | Mix of `429`/`503`/`504` across pods/routes |
| Service-wide req/s | May be normal | Normal or elevated | Often unchanged |
| Traffic for one key | Exceeds policy | May be well under quota | Below published quota yet hits another policy |
| Hikari active/idle/pending | Usually normal | `active≈max`, `idle≈0`, `pending` climbing | Varies across pods |
| HTTP pool leased/pending | Usually normal | `leased=max`, `pending` climbing | Config varies per pod/route |
| Retry attempts | Elevated if client misbehaves | Spikes after timeouts/`503` | Spikes when one layer's retries hit another's `429` |
| Scope/tenant/IP | One or a few quota keys | Many callers impacted together | Only one region/version/pod/tier |
| Time to respond | `429` usually fast | Timeouts, rising p99, backed-up queues | Bimodal: some pods fast-reject, others process |
| First remediation | Slow caller, fix client/budget, or review quota | Cut connection hold time, add backpressure, check DB/downstream | Sync manifests and runtime configs; fix keys/units |

These are **heuristics**, not a rigid deductive formula. A gateway might return `429` before traffic reaches the app while backend Hikari pools are *also* saturating concurrently without directly causing that specific `429`. Correlate traces to avoid turning two independent faults into a false causal chain.

## 5. Investigation Runbook: Trace One Request Before Changing Config

### Step 0 — Scope Impact and Protect the System

Confirm start time, regions, routes, methods, API versions, affected consumer cohorts, and blast radius. If checkout is failing broadly, prioritize load shedding or rolling back suspect releases per runbook rather than waiting for full root-cause analysis. Set strict stop conditions on any diagnostic load tests, and never fire synthetic payment/order writes into production.

Collect **non-sensitive** evidence: `requestId`/`traceId`, route template, status, error code, release, source layer, latency, policy ID, and aggregate quota counters. Never paste raw JWTs, API keys, cookies, or PII into tickets.

### Step 1 — Identify **Who** Emitted 429

For a specific failing request, cross-check:

1. Edge/gateway access logs: rejected pre-forward or forwarded to the service?
2. Spring ingress logs/traces: did the request reach Orders? Did `@ControllerAdvice`/limiter log a rejection?
3. Outbound logs: did Orders receive `429` from Inventory? Did an adapter **relay** `429` externally?
4. Headers/body markers indicating origin: `code`, `requestId`, `Via`/gateway annotations if published. Never rely on the `Server` header alone, as proxies rewrite it.
5. Telemetry: `429` counts at edge, app, and outbound across the **same time window and route**. Avoid double-counting across three hops as three separate requests.

**Decisive question:** Where did the request stop? If the gateway emitted `429`, tuning Hikari will not let that request pass. If the provider returned `429`, inspect **provider quota keys** instead of blaming external callers.

### Step 2 — Check Quota Keys and Effective Runtime Configuration

Inspect policy ID, verified key, limit, refill/window, route cost, remaining/reset values, and timestamp. Compare **effective runtime** configs across every pod, gateway, and region—not just Git source files.

- Is the 60-second window **sliding** or **fixed**? Is bursting allowed via token bucket?
- `100/min` per tenant differs from `100/min` per user; overlapping policies need clear ordering and error messages.
- Are configs overridden by environment variables, feature flags, Helm values, config servers, or emergency rules?
- Are Redis keys namespaced by environment, policy version, account, tenant, and client?
- Were time units confused (`ms` vs. `s`, `req/min` vs. `req/s`, seconds-until-reset vs. Unix epoch)?
- Do newly deployed pods run a different policy version; does clock skew distort fixed windows and `Retry-After`?
- Does the gateway count per route while the service counts across shared route groups, or does the backend share one provider API key?
- On limiter store disconnect, does it **fail-open** or **fail-closed**? Never emit `429` for Redis errors unless the caller actually exceeded quota.

If a rule is misconfigured, roll back or align it through change control—never "loosen all quotas" and lose noisy-neighbor protection.

### Step 3 — Inspect Hikari/JDBC Pools

Check concurrently:

- `active`: connections currently borrowed;
- `idle`: connections currently available;
- `pending`: threads waiting to borrow;
- `max`: actual `maximumPoolSize`;
- acquisition wait/timeout, transaction duration, query latency, and DB locks;
- PostgreSQL `max_connections`, open connections, active sessions, blocking queries, and CPU/IO.

**Red flags:** `active=max`, `idle=0`, rising `pending`, JDBC acquisition timeouts. However, this can stem from **connection leaks, long transactions, SQL locks, or holding transactions open during slow downstream HTTP calls**, not merely an undersized max pool.

### Step 4 — Inspect Outbound HTTP Connection Pools

Check `leased`/`active`, `available`/`idle`, `pending`, max per-route, acquire duration, response timeouts, connection resets, and HTTP/2 active streams. Distinguish:

- **Acquire timeout:** failed to borrow a connection; request likely never left for Inventory.
- **Connect timeout:** failed to open TCP/TLS; target or network may be down.
- **Response timeout:** request likely reached target and may have caused side effects; outcome is **`UNKNOWN`**.
- **HTTP 429 from Inventory:** provider rejected due to credential/account quota, not local pool exhaustion.

Failing to consume or close response bodies/streams prevents returning leases to the pool. When upstream slows down, connections stay leased longer even if pooling code is bug-free.

### Step 5 — Analyze Retries and Deadlines

Count attempts across **every layer**: SDK → gateway → Orders → Inventory. A single client action can generate many outbound requests through layered retries. Inspect `Retry-After`, jitter, backoff, total deadlines, circuit breakers/bulkheads, and concurrency.

If an adapter retries 3 times and the SDK retries 3 times, one operation can trigger up to **9 downstream calls**; under timeouts, quotas saturate even while inbound RPS stays flat. Never retry side-effecting `POST`/`PATCH` without an idempotency contract and stable key.

### Step 6 — Isolate Changes and Roll Out with Guardrails

Before expanding pools or quotas, apply lower-risk fixes:

- Fix quota keys or units to match published policy.
- Shrink transactions, moving external HTTP calls outside transactions while preserving business invariants.
- Add bounded acquisition queues, bulkheads, and load shedding; stop retry storms before adding capacity.
- Size JDBC max pool against the **cluster-wide DB connection budget**, not per-pod in isolation.
- Size HTTP max-per-route against **upstream capacity**, not Orders RPS alone.
- Roll back or align drifted config/versions across replicas while keeping security checks intact.

Post-change, verify **consumer HTTP responses**, Hikari/HTTP pools, p95/p99, goodput, retries, and business side effects. Never declare victory just because `429` dropped if `503`/timeouts rose or duplicate orders appeared.

## 6. Diagnosing HikariCP via Metrics and PostgreSQL

### 6.1. Illustrative Spring Boot Configuration

~~~yaml
spring:
  datasource:
    hikari:
      pool-name: orders-db
      maximum-pool-size: 10
      minimum-idle: 3
      connection-timeout: 600
      validation-timeout: 400
      max-lifetime: 1500000
      idle-timeout: 600000
      keepalive-time: 300000

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Hikari durations here are in **milliseconds**. `connection-timeout: 600` means waiting up to ~600 ms to borrow a JDBC connection—**not** a SQL query or HTTP socket timeout. Tune these values to your latency budget, DB capacity, and environment. `validation-timeout` must be shorter than `connection-timeout`, and exact Hikari bounds depend on version and must be verified at runtime.

Spring Boot Actuator + Micrometer with a compatible registry normally exposes Hikari metrics like active, idle, pending, and timeouts; exact Prometheus series names depend on version. Setting `management.endpoints.web.exposure.include` does not replace restricting metrics access via network/auth. Never expose `/actuator/prometheus` to the public Internet.

### 6.2. Authorized PostgreSQL Diagnostic Queries

~~~sql
-- Total connections by state (role needs appropriate view rights).
SELECT state, count(*)
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY count(*) DESC;

-- Waiting or idle-in-transaction sessions (hide sensitive query text in shared dashboards).
SELECT pid,
       usename,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age,
       now() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND (wait_event IS NOT NULL
       OR state = 'idle in transaction')
ORDER BY transaction_age DESC NULLS LAST
LIMIT 25;

-- Cluster-wide PostgreSQL connection limit (not the same as Hikari max).
SHOW max_connections;
~~~

`pg_stat_activity` visibility depends on role privileges; never grant superuser just for monitoring. Long `idle in transaction` sessions hold locks and connections; SQL lock waits differ from "not enough `max_connections`". Check total running pods and all other services sharing the database, not just one Orders instance.

### 6.3. Multiply JDBC Connections by Replica Count

Suppose there are 8 pods, each with Hikari `maximumPoolSize=10`, and PostgreSQL `max_connections=70`, reserving 20 for admin, jobs, and other services.

Quick math:

\[
C_{\text{potential}}=8 \times 10 =80,\qquad
C_{\text{app budget}}=70-20=50
\]

Orders alone has **80 potential connections**, exceeding the remaining **50** budget. Setting max 6/pod across 8 pods gives **48**, a reasonable starting cap—still needing margin for autoscaling surges, background workers, multiple pools per pod, and real demand. DB won't necessarily open all 80 immediately since Hikari creates on demand/config; this is a **peak-load risk** to measure.

A smaller pool will not fix holding a connection for 10 seconds inside a transaction; fix transaction boundaries, query plans, lock contention, or downstream dependencies instead. Before raising `maximumPoolSize`, check DB CPU/IO, query durations, locks, and total active connections.

### 6.4. Code Pattern That Starves the Pool

~~~java
@Transactional
public OrderView updateAndFetchStock(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();
    order.setStatus("PROCESSING");

    // A network call can take 2 seconds; the borrowed JDBC connection/lock
    // may remain held until @Transactional finishes.
    Stock stock = inventoryClient.getStock(order.getSku());

    return mapper.toView(order, stock);
}
~~~

If 10 concurrent requests hit that Inventory wait, Hikari can exhaust all slots even when the DB itself is idle. A common alternative runs a short transaction to record intent/state and commit, performs the downstream HTTP call with its own timeout, then runs a short second transaction checking optimistic version/state to persist results. For payments or stock reservations, add outbox/idempotency/reconciliation so splitting transactions preserves consistency.

**Never fix this by removing `@Transactional` without addressing lost updates.** Splitting transactions requires proper business states and conditional updates—not just prettier pool metrics.

## 7. Exhausted HTTP Connection Pools: Distinct from HikariCP and Quotas

HTTP clients maintain their own connection pools per target. For example, Orders using Spring `RestClient` backed by Apache HttpClient 5 enforces `maxTotal` and `maxPerRoute`, with threads waiting up to `connectionRequestTimeout` for a lease.

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryHttpConfig {
    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        var manager = new PoolingHttpClientConnectionManager();
        manager.setMaxTotal(40);
        manager.setDefaultMaxPerRoute(20);
        manager.setDefaultConnectionConfig(ConnectionConfig.custom()
            .setConnectTimeout(Timeout.ofSeconds(1))
            .setTimeToLive(TimeValue.ofMinutes(5))
            .build());

        var request = RequestConfig.custom()
            .setConnectionRequestTimeout(Timeout.ofMilliseconds(250))
            .setResponseTimeout(Timeout.ofSeconds(2))
            .build();

        return HttpClients.custom()
            .setConnectionManager(manager)
            .setDefaultRequestConfig(request)
            .evictExpiredConnections()
            .evictIdleConnections(TimeValue.ofSeconds(30))
            .build();
    }

    @Bean
    RestClient inventoryRestClient(
            CloseableHttpClient inventoryApacheClient) {
        return RestClient.builder()
            .baseUrl("https://inventory.example.test")
            .requestFactory(new HttpComponentsClientHttpRequestFactory(
                inventoryApacheClient))
            .build();
    }
}
~~~

These limits are **per instance**, not cluster-wide. `connectionRequestTimeout` caps **pool wait time**, not network I/O. `responseTimeout` follows Apache HttpClient semantics and does not replace overall business deadlines. API signatures vary by client version; verify against your project's BOM before applying.

With Java's `java.net.http.HttpClient`, reuse a shared instance; note its public API does not expose identical per-route/pending-pool knobs to Apache's. With HTTP/2, multiple streams multiplex over one connection: inspect negotiated protocol and **stream concurrency** instead of assuming one request per socket.

### 7.1. Read and Close Response Bodies to Prevent Pool Leaks

~~~java
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Parse/stream with size bounds.
    // Closes body even if the parser throws an exception.
}
~~~

Never return a raw `InputStream` from a service without explicit ownership and closing rules. Unconsumed or unclosed responses keep connections leased indefinitely. Similarly, `Connection.close()` on a Hikari pooled JDBC connection returns it to the pool—always use `try-with-resources` or transaction managers.

### 7.2. Bottleneck Isolation Decision Tree

~~~text
HTTP outbound request pending:
  - No pool lease yet?
      -> acquire timeout; check leased/max, body leaks, and per-route caps
  - Establishing TCP/TLS?
      -> DNS, connect timeout, TLS handshake, stale connections
  - Sent, awaiting response?
      -> upstream latency, overload, quota, timeouts, and side effects
  - Received 429 from upstream?
      -> check quota per provider account/key, Retry-After, SDK retries
  - Received response yet leased count stays high?
      -> body streaming/closing, connection manager lifecycle
~~~

**Crucial distinction:** an acquisition timeout occurs **before the request reaches the provider**, whereas a post-send response timeout leaves business state **`UNKNOWN`**. Never retry non-idempotent commands with a new key simply because code caught an `IOException`.

## 8. Inconsistent Configuration: One "Limit", Many Counters

### 8.1. Case Study: Same Customer, Different Threshold at Every Layer

Suppose the system enforces:

| Layer | Current configuration | Accurate interpretation |
|---|---|---|
| Gateway | 120 req/min **per API key**, fixed window | One API key gets 120 requests per gateway window |
| Orders app | 50 req/10s **per tenant**, token bucket | One tenant refills at ~5 tokens/s, burst capped by capacity |
| Orders bulkhead | 15 in-flight requests **per pod** | Concurrent work cap, not 15 req/s |
| HikariCP | 10 JDBC connections **per pod** | Active connection cap in each pod's DB pool |
| HTTP Inventory | 20 connections **per route per pod** | Transport concurrency, not caller quota |
| Inventory provider | 200 req/min **per shared merchant account** | All pods and clients share one provider budget |
| PostgreSQL | 70 total connections **per cluster** | Shared across services/jobs, minus reserves |

A request from Tenant A might:

1. Exceed gateway 120/min and get `429` at the gateway.
2. Stay under gateway limits yet exceed 50/10s in a burst, getting `429` from Orders.
3. Pass both quotas yet hit Orders' 15 in-flight bulkhead, getting `503`.
4. Enter the app yet hit a Hikari acquisition timeout, returning `503`.
5. Pass DB yet hit Inventory provider's **merchant-wide quota**, forcing Orders to degrade or return `503`/`429` per contract semantics.

A dashboard showing one `rate_limit=120` line is misleading. Maintain a **limit boundary manifest** per limit: `policyId`, layer, scope, key, units/window, burst, mode, config version, source, owner, effective timestamp, metrics, and status mapping.

### 8.2. Illustrative Policy Manifest

~~~yaml
policies:
  - id: gateway-partner-requests-v3
    layer: gateway
    scope: verified-client-id
    limit: 120
    window: PT1M
    algorithm: fixed-window
    statusOnExceeded: 429
    owner: api-platform
  - id: tenant-order-burst-v2
    layer: orders-api
    scope: verified-tenant-id
    capacity: 50
    refillPerSecond: 5
    algorithm: token-bucket
    statusOnExceeded: 429
    owner: orders-team

resources:
  - id: orders-hikari
    scope: pod
    maximumConnections: 10
    acquisitionTimeoutMillis: 600
    statusWhenCapacityUnavailable: 503
  - id: inventory-http-route
    scope: pod-route
    maximumConnections: 20
    acquisitionTimeoutMillis: 250
    statusWhenCapacityUnavailable: 503
  - id: inventory-provider-budget
    scope: shared-merchant-account
    limit: 200
    window: PT1M
    providerResponse: 429
    owner: integration-team
~~~

This is a **policy documentation/CI schema**, not runnable Spring or gateway config. Units like ISO-8601 `PT1M`, `Millis`, and `PerSecond` must be parsed and documented explicitly. Never conflate `requests/minute`, `tokens/second`, and `connections` into a single number; keep distinct unit types per resource.

### 8.3. In-Memory Limiters Multiply by Pod Count

Suppose each pod limits `100 req/min per client` **in its own JVM memory**. With 6 pods, a client hitting multiple pods can push **well above 100** requests/minute. There is no fixed cluster sum: it depends on load balancing, stickiness, arrival timing, and bucket state.

- If the API gateway enforces **centralized** quota per verified key, the app need not duplicate the same rate limit, though it still needs concurrency limits for self-protection.
- If multiple pods enforce a **shared quota**, back it with a distributed store/gateway using **atomic operations**—e.g., a Redis Lua script performing check-refill-decrement in one step.
- If a per-pod limit is intentional, document it as **per-instance capacity**, not a guaranteed 100/min service-wide limit.
- Autoscaling and canary deploys alter replica counts and configs; single-pod tests do not prove cluster-wide quotas.

Even with Redis, separate `GET tokens` and `SET tokens-1` operations have races. Test concurrently and ensure key namespaces isolate environments, issuers, tenants, principals, and policy versions.

### 8.4. Clocks, TTLs, and Window Semantics

A **fixed window** of 100/min allows boundary bursts: 100 requests at 12:00:59 plus 100 at 12:01:00 equals 200 calls in two seconds. **Sliding windows** and **token buckets** behave differently. Never infer exact reset behavior solely from `limit=100/min`.

In a token bucket with capacity `B`, refill rate `r` tokens/second, and request cost `cost`:

\[
tokens_{\mathrm{new}}=\min(B,tokens_{\mathrm{old}}+r \Delta t)
\]

If `tokens_new < cost`, approximate wait time is:

\[
wait \approx \frac{cost-tokens_{\mathrm{new}}}{r}.
\]

This is only an **estimate without competing requests**; `Retry-After` does not guarantee immediate admission on the next attempt. Distributed limiters require synchronized clocks so skew does not make windows erratic.

Common configuration bugs:

- Two layers both specify `50`, where layer A means `per second` and layer B means `per minute`.
- Redis TTL is shorter than the quota window, dropping keys early and resetting counters prematurely.
- `X-RateLimit-Reset` emits Unix epoch seconds while the client interprets it as remaining seconds. Custom headers must be defined in the API contract—never guess units from header names.
- Changing quota policy while reusing the same Redis key mixes incompatible state across versions/algorithms.
- One rule keys by API key + route group while another lumps all routes into one bucket.
- Sharing one merchant credential across tenants turns the provider limit into a shared pool while the catalog promises "per-tenant quotas".

### 8.5. Order of Quota, Permission, and Side-Effect Checks

Design an intentional pipeline. For instance, authenticated tenant quotas should run only after verifying principal and tenant membership. A pre-auth WAF IP limiter serves a separate abuse-prevention role.

~~~text
Inbound:
  network/edge protection -> authentication -> authorization/membership
  -> consumer quota -> concurrency admission -> business operation
  -> DB/downstream -> HTTP response
~~~

This is a **conceptual order**, not a claim that every proxy enforces this exact sequence. A request rejected with `429` **before writes** must not create orders or payments. If quota is decremented upon acceptance while work runs asynchronously, specify whether idempotent replays consume extra quota. Whenever a `POST` times out **after dispatch**, never assume "zero side effects" from client status alone.

## 9. Timeout Budgets and Retry Storms Tripping Multiple Limits

### 9.1. Name Every Wait Phase

| Phase | Example threshold | What it tells you |
|---|---|---|
| Hikari JDBC acquire | 600 ms | Failed to get a JDBC connection in time; doesn't prove DB queries are slow |
| HTTP pool acquire | 250 ms | No Inventory connection/stream slot available; request likely unsent |
| HTTP connect | 1 s | Failed to open new connection in time; distinct from read timeout |
| HTTP response | 2 s | HTTP request sent; provider may have partially processed it |
| Gateway upstream timeout | 2.7 s | Gateway timed out waiting on backend; client may see `504` |
| Client operation deadline | 3 s | Total end-to-end budget for the user action |

These numbers **do not simply add sequentially**: phases can overlap or apply only to specific branches. Track **remaining budget** before each downstream call. If acquiring a DB connection already took 1.5 seconds, never launch a 2-second HTTP call when only 1 second remains in the client deadline.

Design rule: downstream attempt deadlines must fit inside remaining service and gateway budgets, while client deadlines must leave room to receive responses/notifications per contract. With async `202 Accepted`, the **command acceptance** deadline differs from workflow completion time—never treat `202` as "payment completed".

### 9.2. How Timeouts Generate Secondary 429s

~~~mermaid
sequenceDiagram
    actor C as Client
    participant G as Gateway
    participant O as Orders
    participant I as Inventory
    C->>G: POST /orders (K)
    G->>O: Forward
    O->>I: Reserve(K-stock)
    Note over I: Inventory slows down
    G-->>C: 504 timeout
    C->>G: Immediate retry POST /orders (K)
    G->>O: Retry
    O->>I: Retry reserve if un-deduped
    Note over G: Retries inflate request count
    G-->>C: 429 from gateway quota
~~~

The root cause was latency, yet the final symptom seen by clients is `429`. Investigating only the final `429` misses Inventory latency. Clients must keep the **same `Idempotency-Key`** across a logical operation and avoid retrying `POST`/`PATCH` unless the API guarantees deduplication; every layer needs backoff + jitter and bounded total attempts.

### 9.3. Retrying with `Retry-After`

- On `429`: throttle per quota key. If a valid `Retry-After` is present, wait **at least** that duration; if it exceeds the overall deadline, abort and surface/reschedule.
- On `503`: retry only if transient and operation-safe, using exponential backoff + jitter within budget.
- On `504` or transport timeouts: upstream **may already have executed**, especially on payment `POST`s; check idempotency/reconciliation before re-sending.
- On `400`/`401`/`403`/`409` due to input/permissions/contract: blind retries will not fix the failure.
- Avoid cascading retries across gateway, service, and SDK simultaneously. Give one layer ownership of retries where possible, or partition retry budgets explicitly to stop amplification.

If a provider returns `Retry-After: 30` for a shared credential, Orders must not fire all queued requests simultaneously at second 30. Schedule retries with concurrency caps and jitter **no earlier than** the minimum delay, persisting accepted commands cleanly before returning `202`.

## 10. Java/Spring: Mapping Errors to Their True Cause

### 10.1. Never Convert All Technical Errors into 429

Avoid this anti-pattern:

~~~java
try {
    return orderService.create(request);
} catch (Exception ex) {
    // WRONG: Hikari timeouts, JSON bugs, downstream 503s, and all errors
    // get mislabeled as "client exceeded quota".
    throw new ResponseStatusException(
        HttpStatus.TOO_MANY_REQUESTS, "Too many requests");
}
~~~

This falsely blames clients, triggers broken retries, and hides backend overload from dashboards. Classify failures by **verified domain/technical cause**, never by raw exception message text.

### 10.2. Problem Details for Quotas vs. Capacity

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

final class ConsumerQuotaExceeded extends RuntimeException {
    private final long retryAfterSeconds;
    ConsumerQuotaExceeded(long retryAfterSeconds) {
        this.retryAfterSeconds = Math.max(1L, retryAfterSeconds);
    }
    long retryAfterSeconds() { return retryAfterSeconds; }
}

final class ServiceCapacityUnavailable extends RuntimeException {
    ServiceCapacityUnavailable(String causeCode) {
        super(causeCode); // Internal only; never exposed in caller body.
    }
}

@RestControllerAdvice
class ApiCapacityProblemHandler {
    @ExceptionHandler(ConsumerQuotaExceeded.class)
    ResponseEntity<ProblemDetail> rateLimited(
            ConsumerQuotaExceeded ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.TOO_MANY_REQUESTS,
            "API call quota exceeded.");
        p.setTitle("Too Many Requests");
        p.setProperty("code", "CLIENT_RATE_LIMITED");

        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .header(HttpHeaders.RETRY_AFTER,
                Long.toString(ex.retryAfterSeconds()))
            .cacheControl(CacheControl.noStore())
            .body(p);
    }

    @ExceptionHandler(ServiceCapacityUnavailable.class)
    ResponseEntity<ProblemDetail> capacityUnavailable(
            ServiceCapacityUnavailable ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Service is temporarily unable to accept requests.");
        p.setTitle("Service Unavailable");
        p.setProperty("code", "SERVICE_CAPACITY_UNAVAILABLE");

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            // Do not invent Retry-After without a reliable estimate.
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
~~~

Spring Framework's `ProblemDetail` emits bodies matching `application/problem+json`. `code` is a stable API extension; a safe `requestId` may also be attached. Never leak passwords, SQL, stack traces, API keys, internal hostnames, or other tenants' data. Test handlers and exception mappings with real exceptions.

**Important:** Hikari acquisition timeouts are wrapped by Spring Data/JDBC into various exceptions (such as `CannotGetJdbcConnectionException` or specific `DataAccessException` subtypes). Never map **every** `DataAccessException` to `503` blindly: unique-constraint conflicts, SQL bugs, and authorization failures have different semantics. Classify accurately at adapter/service boundaries using cause chains and telemetry, throwing meaningful domain/technical exceptions. `401`/`403` errors inside the Spring Security filter chain use their own handlers and bypass `@RestControllerAdvice`.

### 10.3. Derive Quota Keys from Verified Identities

In Spring Security Resource Server, verify signatures (JWKS or introspection), issuer, audience, expiry, and scopes. Per-user/tenant quotas must derive solely from verified principals and membership checks:

~~~java
import java.util.UUID;
import org.springframework.security.oauth2.jwt.Jwt;

final class VerifiedQuotaKeys {
    static String forUserTenant(Jwt jwt, UUID tenantId) {
        // Must verify tenant membership/access FIRST.
        // This only constructs the key from an already-verified principal.
        return jwt.getIssuer().toString()
            + "|" + jwt.getSubject() + "|" + tenantId;
    }
}
~~~

Use this string strictly as an **internal quota key**—never log it publicly or use it as a Prometheus label. Add corresponding identity dimensions for API keys or provider clients. Never let clients swap `tenantId` in URLs to evade quotas without permission checks. At gateways, trust `X-Forwarded-For`/`X-Client-Id` only when set by a trusted boundary.

### 10.4. Bulkheads: Exhausted Shared Resources Are Not User Quotas

Example limiting concurrent tasks **shared on one pod**:

~~~java
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
class OrderProcessingBulkhead {
    private final Semaphore slots = new Semaphore(12, true);

    <T> T execute(Supplier<T> work) {
        if (!slots.tryAcquire()) {
            throw new ServiceCapacityUnavailable(
                "ORDER_PROCESSING_BULKHEAD_FULL");
        }
        try {
            return work.get();
        } finally {
            slots.release();
        }
    }
}
~~~

If 12 shared slots fill up, valid requests from many tenants get `503`—do not blame one tenant for exceeding quota. Only when a concurrency cap is **published per client** as an entitlement might `429` apply, with explicit scope and reason. A pod-local `Semaphore` is not a cluster-wide concurrency cap. For async work, keep permits held across the full task or use proper queue admission rather than releasing too early.

## 11. Observability: Separate 429 by Layer and Pools by Resource

### 11.1. Metrics to Correlate Together

| Group | What to measure | Why |
|---|---|---|
| HTTP edge | Request counts by status, route template, source layer | Did `429` fire before or after the app? Are gateways emitting `504`? |
| HTTP app | `http.server.requests` latency/status/outcome | Did the request reach the app? |
| HTTP outbound | Upstream status, attempts, p95/p99, connection errors | Is Inventory returning `429`/`503`? |
| Quota | Allow/deny decisions, policy ID/version, aggregate bucket occupancy | Real quota hit vs. bad key/config? |
| Redis | Latency, timeouts, key evictions, script errors | Is limiter state consistent? |
| Hikari | `active`, `idle`, `pending`, `total`, acquisition timeouts | Is the DB pool starved? |
| PostgreSQL | `max_connections`, active sessions, locks, CPU/IO | Out of DB connections vs. slow queries? |
| HTTP pool | `leased`, `available`, `pending`, acquire wait, max per route | Is the outbound socket pool congested? |
| Retries | Attempts per logical operation, budget exhausted, backoff | Is retry amplification happening? |
| Business | Orders accepted/completed/unknown, duplicate effects | Is the system returning `2xx` with wrong outcomes? |
| Deployment | Config revision, pod count, canary/version/region | Do replicas have drifted limits? |

Hikari Prometheus series typically use names like `hikaricp_connections_active`, `hikaricp_connections_pending`, `hikaricp_connections_timeout_total`; verify **actual metric names and labels** in your Micrometer/exporter version. Apache HttpClient 5 exposes `PoolingHttpClientConnectionManager.getTotalStats()` for leased/available/pending, though not every HTTP client auto-exports these to Micrometer. For HTTP/2, add stream-level telemetry when supported.

**Never use** `userId`, `orderId`, raw API keys, tenant UUIDs, or raw paths with IDs as metric labels. Stick to bounded labels like `policy_id`, route template, `tier`, `status`, `source_layer`, and `outcome`. Access-controlled traces/logs can carry investigation IDs without tokens or PII.

### 11.2. Sample Investigation PromQL (Verify Against Your Metric Names)

Application `429`s by route:

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="orders-api",
    status="429"
  }[5m])
)
~~~

Hikari pending connections across all pods:

~~~promql
sum by (pool) (
  hikaricp_connections_pending{
    application="orders-api"
  }
)
~~~

Hikari acquisition timeout rate:

~~~promql
sum by (pool) (
  rate(hikaricp_connections_timeout_total{
    application="orders-api"
  }[5m])
)
~~~

If your app lacks the `application` tag or uses different exporter names, adjust queries to **actual metadata** instead of staring at empty charts. Do not treat summed pending counts across pods as "total waiting user requests" if one request acquires multiple times. For edge-generated `429`s before traffic reaches Spring, `http_server_requests_seconds_count` will **not** increment—pull matching gateway metrics for the same traffic window.

### 11.3. Structured Logs and Per-Request Traces

~~~json
{
  "timestamp": "2026-11-18T10:15:00Z",
  "service": "orders-api",
  "route": "POST /api/orders",
  "status": 503,
  "error_code": "SERVICE_CAPACITY_UNAVAILABLE",
  "source_layer": "application",
  "reason": "HIKARI_ACQUIRE_TIMEOUT",
  "hikari_pool": "orders-db",
  "acquire_wait_ms": 600,
  "request_id": "req-79c2",
  "trace_id": "8c47a316e5684a36b37f6d9bfad10e21",
  "deployment_revision": "orders-2026-11-18-3"
}
~~~

Note this is a **sample log**. `hikari_pool`, `reason`, and `deployment_revision` are **explicitly instrumented fields**, not emitted by Spring automatically. Set `error_code` from classified reason enums rather than full exception messages. Traces should capture durations for quota checks, JDBC acquire, SQL queries, outbound HTTP acquire, connect, and response where libraries support instrumentation.

Compare two traces with identical 2-second latency yet different root causes:

~~~text
Trace A (exhausted DB pool):
  Orders POST /orders               2,000 ms
    Hikari acquire wait             1,600 ms
    PostgreSQL INSERT                  30 ms
    Inventory HTTP                     90 ms

Trace B (slow Inventory):
  Orders POST /orders               2,000 ms
    Hikari acquire wait                 4 ms
    PostgreSQL INSERT                  25 ms
    HTTP acquire wait                   2 ms
    Inventory response wait         1,850 ms
~~~

Trace A directs attention to connection holding and DB pools; Trace B points to upstream latency, circuit breakers, and HTTP response timeouts. Never diagnose from total latency or `429` counts alone.

## 12. Guardrailed Decision Table for Config Changes

| Verified evidence | Priority action | What **NOT** to do |
|---|---|---|
| Client truly exceeded quota, all layers aligned | Throttle client, honor `Retry-After`, review quota plan | Enlarge Hikari pool to "fix 429" |
| Redis key merges wrong tenants/clients | Fix key namespace/identity, migrate state, test concurrency | Disable auth or wipe all state recklessly |
| Gateway 100/min vs. app 20/min off-contract | Align policies, ownership, and rollout | Raise one layer without checking the rest |
| Hikari `active=max`, high pending due to HTTP inside tx | Shrink transactions, use outbox/idempotency, timeouts | Raise `maximumPoolSize` without limits |
| Hikari max exceeds cluster DB budget | Lower per-pod max, tune autoscaling, or add pooler | Raise PostgreSQL `max_connections` without measuring RAM/locks |
| HTTP pool `leased=max`, high pending from body leaks | Close response streams, verify lifecycle and load tests | Raise `maxPerRoute` to mask leaks |
| Upstream `429` on shared provider account | Apply global credential budget, throttle/schedule, circuit breaker | Blame `429` on end users who are under quota |
| Retry storm after `503`/`504` | Trim retry layers, add jitter, deadlines, idempotency | Retry infinitely or rotate `POST` keys |
| One pod has drifted config/version | Roll back/sync config, verify effective runtime values | Trust Git YAML alone |
| `429` drops yet `503` rises | Re-evaluate end-to-end user impact and capacity | Declare fixed merely because `429` fell |

Mitigations may require rollbacks, temporary concurrency caps, or contract-compliant degraded modes. Every production change needs an owner, timestamp marker, guardrail metrics, and rollback path. **Never bypass authorization** to cut `403`/`429` or disable TLS verification to fix connect failures.

### 12.1. Layer-by-Layer Configuration Audit

- **Gateway / platform:** check key derivation, namespaces, windows/refills, policy versions, Redis atomicity, regions, and quota docs; ensure no stray canary rules remain.
- **Application:** check tenant/user limiters, bulkheads, exception mappings, transaction duration, request deadlines, and release versions.
- **Database:** check cluster budgets, app roles, sessions/locks, query plans, Hikari pools; avoid over-provisioning connections beyond DB capacity.
- **Outbound HTTP:** check max per route, pending counts, body closing, shared credentials/quotas, response timeouts, and retries.
- **Client / SDK:** cap concurrency, apply exponential backoff + jitter, parse `Retry-After`, enforce idempotency, retry budgets, and logging.
- **Security:** validate issuer/audience/scopes, tenant memberships, and trusted proxy headers; never trust client-supplied strings as quota keys.

When aligning limits, separate **publicly contracted limits** from **internal resource caps**, and clarify who can adjust each. For example, a published 100/min per-tenant quota differs from internal Hikari max 10/pod: internal knobs need not be published, yet must sustain the published contract.

## 13. Reproducible Testing: Quotas, Pools, and Drifted Configs

### 13.1. Test Pyramid

| Test type | Dependencies | What it must prove |
|---|---|---|
| Policy unit tests | Fake clock, controlled in-memory state | Token bucket/window math, `Retry-After`, right subject |
| Spring MockMvc | Mocked controller/advice/security | `429` distinct from `503`; Problem Details; stable codes |
| PostgreSQL Testcontainers | Real PostgreSQL + Hikari | Pool cap, acquire timeout, recovery after release |
| HTTP client integration | Fake Inventory server + Apache manager | Max per route, pending, timeouts, body-stream lifecycle |
| Redis integration | Redis container, multiple workers/instances | Atomic quota check-decrement; doesn't multiply by pod count |
| Component / contract | Gateway → App → fake DB/downstream | Origin layer of statuses, `Retry-After`, tenant, idempotency |
| Staging load / fault injection | Multiple pods, controlled real limits | Behavior under bursts, deploys, and retry storms |

Never use production data or real payment providers in tests. Testcontainers supplies real PostgreSQL/Redis with synthetic fixtures; quota mocks alone cannot prove multi-JVM atomicity. Conversely, unit-testing backoff math needs no containers.

### 13.2. JUnit 5 with HikariCP + PostgreSQL Testcontainers

This test intentionally holds two JDBC connections and proves borrowing a third times out. It is a **pool test**, not a rate-limiter test:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.SQLTransientConnectionException;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class HikariAcquireTimeoutIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_test")
            .withUsername("orders_test")
            .withPassword("test-only");

    @Test
    void thirdBorrowTimesOutAndPoolRecovers() throws Exception {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(postgres.getJdbcUrl());
        config.setUsername(postgres.getUsername());
        config.setPassword(postgres.getPassword());
        config.setMaximumPoolSize(2);
        config.setMinimumIdle(0);
        config.setConnectionTimeout(300); // ms; Hikari requires >= 250.
        config.setPoolName("orders-it");

        try (HikariDataSource pool = new HikariDataSource(config)) {
            try (Connection first = pool.getConnection();
                 Connection second = pool.getConnection()) {

                assertThrows(SQLTransientConnectionException.class, () -> {
                    try (Connection third = pool.getConnection()) {
                        // No third slot available right now.
                    }
                });
            }

            // Both connections returned on exiting try.
            try (Connection recovered = pool.getConnection()) {
                assertTrue(recovered.isValid(1));
            }
        }
    }
}
~~~

Test dependencies include `org.testcontainers:postgresql`, `org.testcontainers:junit-jupiter`, JUnit Jupiter, PostgreSQL JDBC driver, and HikariCP managed by the project BOM. CI runners need a Testcontainers-supported container runtime. Asserting `SQLTransientConnectionException` matches typical Hikari acquire timeouts; when wrapped by a framework, inspect the **cause chain** per stack/version instead of asserting the wrong controller exception class.

To test a **complete REST API**, call endpoints backed by the real `DataSource` and assert HTTP contract statuses. Never annotate a test method `@Transactional` expecting it to roll back requests sent over `RANDOM_PORT`; server and async threads use separate transactions. Clean fixtures or isolate DBs/schemas per test.

### 13.3. MockMvc Verifying 429 and 503 Stay Separate

This uses the two exceptions and handler from Section 10 without a database:

~~~java
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

class CapacityErrorHttpTest {
    private MockMvc mvc;

    @RestController
    static class DemoController {
        @GetMapping("/demo/quota")
        String quota() {
            throw new ConsumerQuotaExceeded(8);
        }

        @GetMapping("/demo/pool")
        String pool() {
            throw new ServiceCapacityUnavailable("HIKARI_ACQUIRE_TIMEOUT");
        }
    }

    @BeforeEach
    void setup() {
        mvc = MockMvcBuilders.standaloneSetup(new DemoController())
            .setControllerAdvice(new ApiCapacityProblemHandler())
            .build();
    }

    @Test
    void quotaIs429WithRetryAfter() throws Exception {
        mvc.perform(get("/demo/quota"))
            .andExpect(status().isTooManyRequests())
            .andExpect(header().string("Retry-After", "8"))
            .andExpect(jsonPath("$.code")
                .value("CLIENT_RATE_LIMITED"));
    }

    @Test
    void capacityIs503WithoutInventedRetryAfter() throws Exception {
        mvc.perform(get("/demo/pool"))
            .andExpect(status().isServiceUnavailable())
            .andExpect(header().doesNotExist("Retry-After"))
            .andExpect(jsonPath("$.code")
                .value("SERVICE_CAPACITY_UNAVAILABLE"));
    }
}
~~~

This standalone test checks **HTTP mapping only**; it does not prove quota keys were authenticated, real Hikari timed out, Redis is atomic, or gateways preserve headers. Complement with full Spring context + auth + DB/Redis integration tests. Spring Security's `jwt()` mocks principals for authorization checks without verifying signatures/issuer/audience; add real Resource Server tests with test JWKS/tokens when security is part of the contract.

### 13.4. Error Matrix for Gateway and Service Testing

| Scenario | Input | Expected HTTP / invariant |
|---|---|---|
| API key A hits quota, B is under | Burst A while calling B | A: `429`; B: `2xx`; B does not consume A's quota |
| Tenant A has 2 apps sharing tenant quota | Bursts from both apps | Counts share tenant bucket, not two separate buckets |
| Two pods enforce same quota key | Concurrent calls via Redis | Total admitted never exceeds published shared policy |
| Redis limiter temporarily disconnects | Mock store/network outage | Fails open/closed per policy; never falsely blames "quota exceeded" |
| Gateway 100/min vs. app 20/min off-contract | 30 valid req/min | Test catches policy mismatch rather than just asserting `429` |
| Hikari max=2, 2 connections held long | Third request | Acquire timeout; API does not map to `429` |
| Connection released after failure | Exception inside transaction | Connection returns cleanly; subsequent requests succeed |
| HTTP pool per route max=2 | Fake target stalls 2 responses | Third request hits acquire timeout without reaching target |
| Unclosed response stream | Repeated calls | Tests/metrics catch connection leak; fixed code drops leased to 0 |
| Shared merchant provider quota | Multiple tenants under local quota | Orders gets upstream `429`; doesn't blame individual tenants |
| Gateway misses upstream deadline | Fake delay exceeding deadline | Client gets `504`; trace shows edge timeout |
| Missing/bad JWT or missing scope | Protected request | `401`/`403` per contract, never `429`/`503` |
| POST times out after provider commits | Fake provider writes effect then drops connection | Retry with same key (if supported) causes zero duplicates |
| Retry storm after `503` | Multiple concurrent clients | Jitter/budgets stop retry bursts and extra side effects |
| Rolling two policy versions | One pod old config, one new | Canary/drift alerts detect divergence |
| CDN cache ahead of gateway | GET quota status | Never caches `429`/`503` wrongly or leaks tenants/tokens |

### 13.5. Controlled Load Testing to Isolate Root Causes

In an isolated staging environment, vary one factor at a time:

1. **Baseline:** single pod, high quotas, ample pools under light load. Record p95/p99, Hikari active/pending, HTTP leased/pending, retry attempts, and goodput.
2. **Quota test:** one client exceeds threshold while another stays under. Verify `429` hits **only** the over-quota client with zero side effects on rejection.
3. **Hikari test:** hold JDBC connections with controlled latches/SQL waits; verify pending/timeouts and `503` per contract without ambiguous `429`s.
4. **HTTP pool test:** slow fake target with capped max-per-route; measure acquire wait and confirm timed-out calls never leave for target.
5. **Distributed limiter test:** scale from 1 to 3 pods with one verified client/tenant key; confirm total allowed calls stay constant for shared policies.
6. **Config drift test:** alter one replica's policy to prove config audits and drift alerts catch the discrepancy.
7. **Recovery:** release latches, restore dependencies, verify available pools recover and no stale requests hang forever.
8. **Retry storm test:** inject `503`/`504` from fake upstream; compare outbound attempts with immediate retries vs. backoff + jitter/deadlines.
9. **Business correctness:** one operation ID/idempotency key never duplicates orders/payments across timeouts and retries.

Never load-test by firing `POST /payments` bursts into production. Enforce stop thresholds on p99, CPU, DB connections, and error rates; report **rejected and timed-out requests too**, not just percentiles of successful calls.

## 14. Three Mini-Incidents and Root-Cause Tracing

### Incident A — 429 After Deploy with Flat Traffic

**Symptom:** `429` jumps from near 0 to 25% across many tenants; backend remains fast and Hikari looks normal.

**Evidence:** Gateway logs show `source_layer=gateway`, `policy_id=partner-default-v4`. Release config switched from `100 req/min per API key` to `100 req/min per source IP`. Partners behind shared NAT fell into one bucket, exhausting the IP limit despite each API key being under quota.

**Conclusion:** Neither Hikari nor faster clients—it is an **incompatible quota key/scope change**.

**Fix:** Roll back or restore verified client-ID keying, tune any separate WAF/IP abuse rule for NAT, add A/B tests for distinct keys sharing one IP, and add a config-drift gate. Confirm `429` drops without `503` rising or permissions loosening.

### Incident B — Exhausted DB Pool Causes 503, Triggering 429 Retries

**Symptom:** `503` and `504` appear first, followed minutes later by `429` spikes; Hikari `active=max`, `pending` high, DB CPU low.

**Evidence:** Traces show `@Transactional` holding a JDBC connection while waiting 2.5 seconds on Inventory. Client SDKs hit `504` and immediately retry 3 times, pushing inbound traffic past gateway quotas. The `429`s came from **retries**, not the primary failure.

**Conclusion:** Chain is **slow Inventory → transaction holds JDBC connection → pool exhausted → latency/503/504 → retry burst → gateway 429**.

**Fix:** Break the cascade with bounded concurrency and circuit breakers, shorten transactions using intent/outbox/idempotency, and add SDK retry budgets + jitter. Avoid simply raising Hikari max, which pushes overload onto PostgreSQL.

### Incident C — Per-Pod Quotas Shift Policy Under Scaling

**Symptom:** Client C stays under limit on 1 pod, gets mixed `429`/`200` when scaled to 4 pods, and sometimes gets `200` even above limit.

**Evidence:** One pod runs a Redis sliding window; three pods run local fixed windows with an old policy version. Non-sticky routing sends calls across limiters with different state and algorithms. Gateway telemetry confirms total volume is below the published shared cap.

**Conclusion:** **Config/state drift across replicas**—a single pod's behavior cannot predict cluster quota.

**Fix:** Align source-of-truth policies, enforce atomic/shared Redis limiters or centralized gateway quotas per verified subject, check canary policy versions, and load-test multi-pod deployments. Verify store failure policies, TTL/clock/windows, and migrations before enabling wider autoscaling.

## 15. Practice Exercises

### Exercise 1 — Classify HTTP Statuses and Source Layers

Given 7 events: (a) API key A exceeds 100/min, (b) Hikari fails to yield a connection within 600 ms, (c) HTTP pool has no per-route slot, (d) gateway times out waiting on Orders, (e) Inventory returns `429` for merchant-wide quota, (f) JWT lacks scope, (g) Spring returns `500` on a JSON mapping bug.

Select the external HTTP status to return to the **outer caller**, the source layer, and telemetry to inspect. Explain why (e) should not automatically relay `429`.

**Hint:** (a) `429`; (b)/(c) likely `503` per contract; (d) `504` from gateway; (e) depends on proxy/ownership—typically service-level unavailable/degraded if quota is shared; (f) `403`; (g) `500` when no more specific status applies. Never return a single status for all faults.

### Exercise 2 — Cluster Pool Sizing

Orders API runs 10 pods with Hikari max 12/pod. PostgreSQL `max_connections=100`, reserving 25 connections for admin/jobs/other services. Compute potential connections and remaining Orders budget. With 10 pods, what max Hikari setting stays within 75 potential connections before surge?

**Check:** `10 × 12 = 120 > 75`. Across 10 pods, at most 7/pod → 70 potential connections, leaving 5 margin in the app budget; lower further for rolling-deploy surges, background pools, or proxy connections. This is an **upper bound**, not an absolute optimal size.

### Exercise 3 — Per-User vs. Per-Tenant Quotas

Three users in one tenant each send 30 req/min. Gateway allows 50 req/min **per user**; Orders app caps 60 req/min **per tenant**. How many requests can get `429`, at which layer, and why does tracking per-user alone miss the tenant cap? Assume ideal aligned windows and no other traffic.

**Hint:** Tenant total `90/min > 60/min`, so the app can reject 30 requests at tenant scope, while each user's 30/min passes the 50/min gateway limit. Arrival order decides **which** requests fail—never assume all 30 hit one user. Differing windows/algorithms alter burst behavior.

### Exercise 4 — Fixing `Retry-After` Units

A limiter returns `Retry-After: 1500` intending 1.5 seconds; the client waits 1,500 seconds. Another client receives `Retry-After: Wed, 18 Nov 2026 15:00:00 GMT` and parses it as a Unix epoch integer. Fix the contract, parser, and tests.

**Criteria:** numeric `Retry-After` is a **non-negative integer number of seconds**; the alternate format is an HTTP-date; waiting ~1.5 seconds requires rounding per policy (e.g., minimum 2 seconds) rather than sending `1500` and documenting "ms". Account for clock skew and overall deadlines without retrying earlier than advised.

### Exercise 5 — Reproducing a Connection Leak

Using Apache HttpClient with max 2 per route, an adapter streams responses yet forgets to close `InputStream` when JSON parsing throws. After a few calls, `leased` stays at 2 and `pending` climbs.

Task: write an integration test with a fake target throwing parser exceptions, verify resources close in `finally`/`try-with-resources`, and verify subsequent requests succeed. Contrast stale socket resets with leaked response streams.

**Criteria:** both success and error paths close resources; raising pool max alone is not an acceptable fix.

### Exercise 6 — Protecting Orders on Retry After 504

A `POST /orders` client with `Idempotency-Key=K` receives `504`. The provider may have reserved stock and captured payment while Orders DB has no commit evidence. The client retries 5 times with new keys.

Redesign using stable keys, an operation resource, outbox/inbox, `UNKNOWN` state, provider reconciliation, deadlines, and compensation where needed. Specify the HTTP status when the command is durably persisted and processing asynchronously.

**Criteria:** never issue multiple captures/stock reservations for one logical operation. `202 Accepted` only means accepted for processing; business outcomes must be tracked separately.

### Exercise 7 — Write a One-Page Runbook

On `GET /api/orders`, edge `429` spikes, some requests get `503`, p99 climbs, Hikari `pending=20`, Redis quota key cardinality explodes, and a canary pod runs an old release.

Outline a **first-10-minute check sequence**, 5 metrics, 3 log/trace queries, source-layer breakdown, and a guardrailed rollback/mitigation. Never call `429` "user fault" before checking keys and policies.

**Criteria:** includes owner, request ID, policy version, DB/HTTP pool signals, stop conditions, total retries, and post-remediation checks.

### Exercise 8 — Multi-Replica Integration Test Design

A system advertises 100 req/min per verified API key across 3 pods, a shared Redis limiter, a gateway, and per-pod Hikari pools.

Task: fire 200 concurrent requests with key A through the load balancer alongside 20 requests from key B. Write **contract-level** assertions and verify Redis atomicity; also inject Redis timeouts, mixed rolling-deploy policies, and an exhausted HTTP pool.

**Criteria:** A never exceeds 100 per defined window/burst rules, B is not merged into A, zero tenant leaks, `429` vs. `503` stay distinct, and quota-rejected requests trigger zero side effects. If the algorithm permits bursts, base assertions on the **exact algorithm** rather than claiming every run yields exactly 100 successes regardless of send pattern.

### Exercise 9 — Analyzing Retry Amplification

An SDK retries up to 3 attempts, and the Orders adapter retries up to 4 attempts to Inventory on timeouts. Up to how many outbound attempts can one logical request generate if both layers exhaust retries? Propose a better budget and a plan to measure actual attempts.

**Check:** Up to `3 × 4 = 12` outbound attempts per logical operation in the worst case. Combine deadlines, jitter, single-layer retry ownership where feasible, and idempotency for side-effecting calls; measure `attempt_count` per logical operation instead of inferring from inbound RPS.

## 16. Self-Check Questions

1. **Does `429` mean the database ran out of connections?** No. `429` reflects caller quota/rate limits; pool exhaustion is a separate resource capacity failure.
2. **Does `Hikari active=max` prove a connection leak?** No. It can result from long transactions, locks, or heavy load; inspect pending, acquire wait, and traces.
3. **Why does Redis fail cluster-wide quotas if check and decrement are two separate commands?** It introduces races; operations must be atomic under the chosen algorithm.
4. **Is `100/min per pod` equal to `100/min cluster-wide`?** No, if pods maintain independent state and traffic spans multiple pods.
5. **Can you compute total `429`s by summing gateway, app, and provider counts?** No; one logical request can be counted at multiple hops.
6. **Does an HTTP pool acquire timeout prove Inventory received the request?** No; the request likely never left the client.
7. **Does a response timeout prove payment was not captured?** No; outcome may be `UNKNOWN`.
8. **If PostgreSQL `max_connections=100`, are 10 pods with Hikari max=12 safe?** No; 120 potential connections already exceed 100 before reserves and other services.
9. **Should you raise all timeouts when p99 rises?** No; that can hold connections longer and worsen queue congestion.
10. **Should a merchant-wide provider `429` always relay as `429` to end users?** No; consider quota ownership and proxy/app contracts.
11. **Does `Retry-After: 30` mean 30 ms?** No, 30 seconds.
12. **Why is IP-based quota keying error-prone?** NAT/proxies share IPs; untrusted forwarded headers are also easily spoofed.
13. **How do you detect config drift across pods?** Compare effective runtime configs/revisions, canary checks, policy metrics, and per-replica values.
14. **Why can `429`s spike after `503`/`504` incidents?** Retry storms push traffic over quotas; correlate timestamps and attempt counts.
15. **Can a `POST` be retried unconditionally on `504`?** No; require idempotency or side-effect reconciliation.

## 17. Investigation Checklist and References

### Pre-Fix Checklist

- Confirmed whether the client actually saw `429`, `503`, `504`, or just a transport timeout?
- Located the **source layer** using gateway/app/outbound logs and a shared request ID?
- Inspected quota subject/key, policy ID/version, units/window, algorithm, `Retry-After`, and state store?
- Compared **effective** runtime configs across all pods/regions, including canaries, feature flags, and gateways?
- Checked Hikari active/idle/pending/acquire timeouts, total DB connections, locks, and transaction durations?
- Checked HTTP pool leased/idle/pending/max per route, response-body closing, and HTTP/2 stream concurrency?
- Checked Redis atomicity, store failure policy, TTL/key namespaces, and clock sync?
- Computed total connection budget across **max pod count**, schedulers, and sibling services?
- Measured attempts/retries per logical request, deadlines, jitter, and idempotency for `POST`/`PATCH`?
- Verified auth/scope/tenant isolation and trusted forwarded headers without weakening security to lower errors?
- Picked mitigations matching **verified root causes** with canary/rollback plans?
- Post-remediation, verified p99, `429`/`503`/`504`, goodput, pool metrics, and business side effects?

### References

- **RFC 6585 — 429 Too Many Requests:** https://www.rfc-editor.org/rfc/rfc6585#section-4
- **RFC 9110 — HTTP Semantics and Retry-After:** https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** https://www.rfc-editor.org/rfc/rfc9457
- **RFC 9111 — HTTP Caching:** https://www.rfc-editor.org/rfc/rfc9111
- **Spring Boot Actuator Metrics:** https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- **Spring Security — OAuth 2.0 Resource Server:** https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- **HikariCP — Configuration:** https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby
- **Apache HttpComponents Client 5:** https://hc.apache.org/httpcomponents-client-5.4.x/
- **PostgreSQL — Monitoring statistics:** https://www.postgresql.org/docs/current/monitoring-stats.html
- **Testcontainers — PostgreSQL:** https://java.testcontainers.org/modules/databases/postgres/
- **OWASP API4: Unrestricted Resource Consumption:** https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/

**Key takeaway:** a `429` response only makes sense once you know the **policy, quota subject, and originating layer**. Exhausted JDBC/HTTP pools are **resource capacity** problems, while inconsistent limits make identical requests behave differently across replicas or downstream calls. Proper diagnosis walks from **HTTP status → source layer → quota key/config → pool/connection metrics → retries/deadlines → business impact**, fixes the exact boundary, and verifies under controlled tests.

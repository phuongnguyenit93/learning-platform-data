# Managing Connection Pools, Sessions, and State When Scaling Across Multiple Pods

Running a Java/Spring Boot application on a single machine often creates the assumption that **one JVM has one connection pool, one session memory space, and one cache**. Once deployed to Kubernetes and scaled from 1 to 10 Pods, that assumption breaks: each Pod typically runs its own JVM, and each JVM initializes its own pools, in-RAM sessions, internal schedulers, and caches. A Kubernetes Service distributes requests across Pods, yet it does not synchronize Java objects, preserve old TCP sockets across Pod replacements, or automatically scale the database or Redis.

For example, suppose `orders-api` uses HikariCP to connect to PostgreSQL and stores shopping carts in `HttpSession`. If each Pod holds up to 10 connections, 12 Pods plus extra surge Pods during a rollout can exhaust the database connection limit. A user logging in via Pod A whose next request lands on Pod B loses their session if it lives only in RAM. When HPA scales replicas down, an `@Scheduled` task or in-flight request can be terminated mid-execution. **Adding replicas for availability can actually reduce stability if state and resource limits are not redesigned.**

This lesson belongs to the **Java Applications** chapter of the Kubernetes module, bridging Deployments, Services, networking, autoscaling, readiness, and safe operations with **database/HTTP connection pools, sessions, caches, and business state** across multiple JVMs. After this lesson, you can size connection budgets for peak Pod counts, design sessions that survive Pod replacement, protect downstream dependencies during scale-out, verify graceful shutdown, and run a cluster verification runbook.

> **Scope and safety:** examples use PostgreSQL, HikariCP, Spring Boot, and Redis to illustrate common principles; exact settings depend on Spring Boot, Java, driver, and infrastructure versions. DNS names, images, and namespaces are placeholders. Never generate load, restart, or delete production Pods/PVCs without authorization and a data-safety assessment.

## 1. Where Does a Request Go When Multiple Pods Exist?

### 1.1. Services Do Not Share Heap, Pools, or Sessions

```mermaid
flowchart LR
    C["Browser / API client"] --> I["Ingress / Gateway"]
    I --> S["Service: orders-api"]
    S --> A["Pod A: JVM + Hikari pool + local cache"]
    S --> B["Pod B: JVM + Hikari pool + local cache"]
    S --> D["Pod C: JVM + Hikari pool + local cache"]
    A --> DB[("PostgreSQL")]
    B --> DB
    D --> DB
    A --> R[("Redis: HTTP session / cache if used")]
    B --> R
    D --> R
    H["HPA / Deployment rollout"] -.-> A
    H -.-> B
    H -.-> D
```

Pods can receive different requests depending on Service/Ingress/mesh routing and connection reuse. With HTTP keep-alive or WebSockets, one socket may stick to the same backend for a while; **never assume** requests always spread randomly or always hit the same Pod. When a Pod is replaced, sockets to the old Pod drop; a stable Service DNS name cannot keep a dead Java process alive.

| Component inside one JVM | When scaled to multiple Pods | Typical risk |
| --- | --- | --- |
| HikariCP pool | **Each Pod creates its own pool**, unless architected otherwise | Aggregate DB connections exceed `max_connections` |
| HTTP client connection pool | Each Pod holds connections to external APIs | Connection explosion, rate limits, stale sockets |
| In-RAM `HttpSession` | Only the Pod handling the request sees the state | Lost logins/carts when requests switch Pods |
| `ConcurrentHashMap`/local cache | Each JVM holds a divergent copy | Stale/inconsistent cache reads and wrong business decisions |
| `synchronized`/`ReentrantLock` | Locks only inside **one JVM** | Two Pods mutate the same resource concurrently |
| In-app `@Scheduled` | Each Pod runs its own scheduler | Duplicate job runs |
| Thread pool/Executor | Each Pod spawns its own workers | Aggregate concurrency spikes against DB/Redis/brokers |
| Request logs/context | Local to one process unless centralized | Hard to trace requests across Pods |
| Data in writable layer/`emptyDir` | Tied to container/Pod lifecycle | Lost when Pod is replaced or deleted |

**Core architectural question:** is this state **ephemeral and recomputable**, a **shared session**, or **durable business state with side effects**? Neither shoving everything into Redis nor leaving everything in Pod RAM is right.

### 1.2. Scale-Out Differs from Scale-Up

- **Scaling up one Pod:** giving a single JVM more CPU/memory can lower contention or raise single-process throughput, yet leaves a single point of failure.
- **Scaling out multiple Pods:** increases JVMs, workers, and intake capacity, yet multiplies backend connections and downstream concurrency.
- **HPA:** adjusts Pod count from metrics/policies; it does not increase database `max_connections`.
- **Node autoscaler:** adds nodes so Pending Pods can schedule; it does not expand Redis, DB, or partner API limits.

Once a backend dependency is saturated, adding Pods often increases timeouts. Size **end-to-end system budgets**, not just clean single-Pod settings.

## 2. Understanding Java Connection Pools Before Sizing Pods

### 2.1. What Does HikariCP Manage?

With Spring Boot + JDBC/JPA, a HikariCP `DataSource` maintains a pool of JDBC connections borrowed and returned by threads. Logical flow:

```mermaid
sequenceDiagram
    participant U as HTTP request
    participant T as Java thread
    participant P as HikariCP pool
    participant DB as PostgreSQL
    U->>T: GET /orders/42
    T->>P: getConnection() / start transaction
    alt Connection available
        P-->>T: Lends connection
    else Pool exhausted
        P-->>T: Waits up to connectionTimeout
    end
    T->>DB: SQL query / transaction
    DB-->>T: Result
    T->>P: close() returns connection to pool
    T-->>U: Response
```

Calling `Connection.close()` on a pooled connection **returns it to the pool** rather than closing the underlying TCP socket immediately. The pool retains idle connections, retires aged ones, and opens new ones as configured.

Key settings:

| HikariCP setting | Purpose | Common misinterpretation |
| --- | --- | --- |
| `maximumPoolSize` | Max simultaneous connections maintained in the pool (idle + in-use) | Thinking all Pods share one cluster-wide pool of this size |
| `minimumIdle` | Target idle connections per pool policy | Setting too high causes connection storms when many Pods boot |
| `connectionTimeout` | Max wait to **borrow** a connection when the pool is full | Thinking it caps total SQL query execution time |
| `idleTimeout` | Idle duration before excess connections may retire | Has little effect if pool size stays fixed (`minimumIdle == maximumPoolSize`) |
| `maxLifetime` | Target max lifetime of a pooled connection | Does not kill active queries abruptly; does not replace DB/network timeouts |
| `keepaliveTime` | Periodic keepalive check on idle connections | Cannot rescue sockets dropped mid-query by the network |
| `validationTimeout` | Budget for validating connection liveness | Not a business request deadline |
| `leakDetectionThreshold` | Logs warning when a connection is held past threshold | Legitimate long transactions also trigger it; does not auto-close leaks |

These pool settings do not replace database statement timeouts, JDBC driver socket timeouts, or HTTP request deadlines. Measure whether requests are **waiting on the pool**, **executing SQL**, or **waiting on another dependency**.

### 2.2. Why Not Increase Pool Sizes Indefinitely?

Databases typically achieve peak throughput at moderate SQL concurrency. If every Pod opens dozens of connections sending heavy queries, the DB faces CPU context switching, lock contention, memory pressure, I/O wait, and rising p99 latency. Oversized pools simply move queues from the app into the database engine.

A pool is a **concurrency limiter**, not "bigger is faster". When the pool is exhausted, requests wait up to `connectionTimeout` and fail—signaling that you should investigate slow SQL, long transactions, concurrency, or backend limits. Raising pool size only helps when the database genuinely has spare capacity and measurements prove it.

If an app has **multiple DataSources** (read/write, multi-tenant, batch, dedicated health checks), each DataSource maintains its own pool. Budget **the sum of all pools** targeting the same DB, not just the default `spring.datasource.hikari.maximum-pool-size`.

### 2.3. Transaction Scope Dictates Connection Hold Time

A transaction opened before an external HTTP call and committed 20 seconds later holds a DB connection the entire time—exhausting the pool even if SQL itself took 5 milliseconds. With JPA/Hibernate:

- Avoid wrapping external HTTP calls, email sends, or queue waits inside database transactions.
- Audit `@Transactional` boundaries at the service layer and propagation rules; never assume exceptions always release connections early.
- Set transaction and SQL timeouts per app standards; separate rollbacks, retries, and external side effects.
- Disable or carefully audit **Open Session in View** if it keeps persistence contexts open through the web layer and triggers unexpected lazy queries.
- Watch out for streaming results, cursors, batches, and unclosed `ResultSet`/`Statement`/`Connection` handles; Hikari leak detection only emits investigation signals.
- Ensure DB connections return cleanly even when HTTP requests cancel due to client disconnects/timeouts; test cancellation behavior.

A small pool paired with fast queries and tight transactions usually outperforms a massive pool with long-held connections.

## 3. Calculating a PostgreSQL Connection Budget for Peak Pods

### 3.1. Estimation Formula

Never size using only today's `replicas: 3`. Account for HPA max replicas, rolling update surge (`maxSurge`), terminating Pods still holding connections, overlapping release versions, and other DB clients.

Let:

- `C_db`: total DB connection slots usable under real configuration and conditions.
- `C_reserved`: slots reserved for admin, monitoring, failover, and DB internal buffers.
- `C_other`: slots used by other apps, workers, Jobs, migrations, schedulers, or secondary pools.
- `N_peak`: peak number of **JVMs/Pods capable of holding connections concurrently**.
- `P_per_pod`: pool cap per JVM to that DB.

Minimum budget constraint:

\[
N_{\text{peak}} \times P_{\text{perPod}} + C_{\text{other}} + C_{\text{reserved}} \le C_{\text{db}}
\]

With multiple DataSources per Pod, substitute `P_perPod` with the **sum of pool limits targeting that DB**. This formula is an **upper-bound budget**—it does not capture query load, backend CPU/IO, networking, or anomalies. Keep headroom because practical capacity may be lower than nominal `max_connections`.

### 3.2. Worked Budget Example

Suppose:

- PostgreSQL is configured for **150 max connections** (illustrative limit; verify real DB quotas/reserved slots).
- **25 connections** are reserved for admin, monitoring, and failover overhead.
- Other services use up to **25 connections**.
- `orders-api` HPA sets `maxReplicas: 12`.
- Deployment uses `maxSurge: 25%`; at 12 replicas, surge can add **3** extra Pods.
- Allow **1 temporary JVM** for overlap while an old Pod finishes closing connections during replacement. This is an operational margin, not a universal Deployment controller constant.

Thus `N_peak = 12 + 3 + 1 = 16`, leaving `150 - 25 - 25 = 100` connections for `orders-api`. Leaving a default `maximumPoolSize=10` yields `16 x 10 = 160` potential connections—**exceeding the 100 budget** even before secondary pools.

Choosing **5 connections/Pod** caps the upper bound at `16 x 5 = 80`, leaving **20 slots** of margin inside the 100-connection budget. However, 5 is not automatically optimal for throughput: benchmark SQL timing, concurrency, p95/p99, and Hikari pending counts. If pool size 5 causes excessive queuing, fix slow SQL, separate read/write traffic, or tune HPA/DB capacity rather than raising every limit simultaneously.

| Budget Component | Assumed Connections |
| --- | ---: |
| PostgreSQL max configured connections | 150 |
| Reserved for admin/monitoring/failover | 25 |
| Other services and workers | 25 |
| Available for `orders-api` | 100 |
| Peak estimate: 16 Pods x pool 10 | **160 — exceeds budget** |
| Peak estimate: 16 Pods x pool 5 | **80 — within budget** |
| Remaining headroom within 100 allocation | 20 |

Note that `maxSurge` and terminating Pod overlap vary with Deployment/cluster behavior; **measure actual concurrent JVMs** during rollouts/scale-ups and retain margin. If two Deployments share the same DB, budget each independently. During DB failover, read-replica loss, or traffic consolidation onto primary, effective `C_db` can shift.

### 3.3. Verifying from the Database Side

On PostgreSQL, an appropriately privileged account can run **read-only** queries:

```sql
SHOW max_connections;

SELECT
    application_name,
    state,
    COUNT(*) AS connections
FROM pg_stat_activity
GROUP BY application_name, state
ORDER BY connections DESC;
```

`application_name` helps group clients, though it is not sole proof of ownership. Watch active/idle/`idle in transaction` counts, query durations, lock waits, connection errors, CPU/IO, and managed PostgreSQL limits. Some `pg_stat_activity` columns may be masked by permissions; never grant superuser just to inspect connections.

To tag applications cleanly, configure the JDBC driver's `ApplicationName` property with deployment/env/pool labels without creating high-cardinality unique Pod IDs if your monitoring aggregates by `application_name`.

### 3.4. Connection Storms When Many Pods Start Together

A rollout starts multiple JVMs simultaneously; each opens `minimumIdle` connections or ramps up rapidly as traffic hits. The DB must handle concurrent TCP/TLS handshakes and auth storms. If Pods turn Ready before DB connections stabilize, client retries amplify the storm.

Mitigations:

1. Keep `minimumIdle` conservative to avoid pre-warming unneeded connections.
2. Pace rollouts via `maxSurge`, `maxUnavailable`, and startup/readiness gates matched to DB capacity.
3. Use jitter and exponential backoff for reconnects; prevent all Pods from retrying in lockstep.
4. Enforce concurrency limits and backpressure on incoming requests instead of letting all web threads block indefinitely on DB connections.
5. Monitor booting Pod counts, connections/sec, DB auth latency, Hikari pending counts, and error rates.
6. If using a pooling proxy like PgBouncer, account for **both pool tiers** and proxy limits.

### 3.5. PgBouncer and Connection Proxies Are Not Magic

PgBouncer or similar proxies reduce **server-side connections** across many clients, provided you understand pooling modes:

- **Session pooling:** client holds a server connection for its whole session; lowest multiplexing.
- **Transaction pooling:** server connection returns after each transaction; high multiplexing, yet apps cannot assume session-scoped DB state persists across transactions.
- **Statement pooling:** strictest mode, usable only when verified compatible.

Under transaction pooling, session-scoped `SET` commands, temporary tables, session advisory locks, and certain prepared statement flows may require specific driver/proxy configuration. Never switch to PgBouncer transaction pooling merely by changing a JDBC URL without testing Hibernate/JPA, transaction semantics, and driver behavior. Proxies also require HA, metrics, timeouts, and budgets—they cannot make a database execute infinite concurrent SQL.

## 4. Configuring HikariCP and Spring Boot Within Budget

### 4.1. Example `application.yaml`

Illustrative configuration for a budgeted workload; tune values for real performance, network latency, and DB settings. Supply URLs and passwords via env vars/Secrets—never commit credentials to Git.

```yaml
spring:
  datasource:
    hikari:
      pool-name: orders-db
      maximum-pool-size: 5
      minimum-idle: 1
      connection-timeout: 2000       # ms: wait to acquire connection
      validation-timeout: 1000       # ms: validate connection liveness
      idle-timeout: 600000           # ms: 10 minutes
      max-lifetime: 1500000          # ms: 25 minutes
      keepalive-time: 300000         # ms: 5 minutes, if environment requires
  lifecycle:
    timeout-per-shutdown-phase: 30s

server:
  shutdown: graceful
```

If databases, proxies, or firewalls drop idle TCP sockets after a short interval, set `maxLifetime` safely below that infrastructure timeout and enable `keepaliveTime` where appropriate. `keepaliveTime` must satisfy HikariCP constraints for your version (typically less than `maxLifetime`); it refreshes idle connections and does **not** protect an in-use socket from network drops mid-query.

Hikari's `2000 ms` `connectionTimeout` does not cap SQL query execution or HTTP response duration; set **connect/query/socket/transaction/request deadlines** independently.

### 4.2. Passing Database Credentials via Secret

Spring Boot binds datasource settings from environment variables. Example container snippet inside a Deployment:

```yaml
containers:
  - name: api
    image: registry.example.com/orders-api:1.2.3
    env:
      - name: SPRING_DATASOURCE_URL
        value: jdbc:postgresql://postgres.platform.svc.cluster.local:5432/orders
      - name: SPRING_DATASOURCE_USERNAME
        valueFrom:
          secretKeyRef:
            name: orders-db-credentials
            key: username
      - name: SPRING_DATASOURCE_PASSWORD
        valueFrom:
          secretKeyRef:
            name: orders-db-credentials
            key: password
```

This is **only a `containers` snippet**, not a complete Deployment manifest; DNS and Secret are assumed to exist without real credentials here. For managed cloud DBs, align URL, TLS trust, and authentication with provider requirements. Kubernetes Secrets require RBAC and encryption/backups per policy; env-injected Secrets do not auto-update inside running processes on rotation—plan rollouts or secret-refresh integrations accordingly.

### 4.3. Monitor Pool Metrics Before Resizing

With Spring Boot Actuator, Micrometer, and a Prometheus exporter, typical signals include:

- Active, idle, total, and pending/waiting connection counts.
- Acquire time, creation time, usage duration, and connection timeout counts.
- JDBC query duration/errors, transaction duration, DB CPU/locks, and backend sessions.
- HTTP p95/p99 latency, connection refusals, and thread pool queues.

Exact metric names vary by Actuator/Micrometer/exporter versions. Names like `hikaricp_connections_active` or `hikaricp_connections_pending` are **illustrative examples**, not guarantees of what your cluster exposes.

**Diagnostic patterns:**

| Observation | What to inspect | What NOT to do immediately |
| --- | --- | --- |
| `active ≈ maximumPoolSize`, pending rising, slow DB SQL | Slow queries, locks, long transactions, DB saturation | Raising `maxPoolSize` on every Pod |
| High pending, DB has spare headroom, fast queries | Pool too small for allowed concurrency | Scaling indefinitely without checking total budget |
| Low active connections yet many 5xx errors | Outbound HTTP pools, Redis, DNS, thread starvation, app bugs | Blaming the DB for everything |
| High DB `idle in transaction` | Unclosed transactions or holding connections during external calls | Only raising `connectionTimeout` |
| Connection timeouts right after scale-out | Budget exceeded, connection storm, network/auth delays | Retrying aggressively at every tier |
| Hikari active normal yet p99 spikes | DB I/O, JVM GC, outbound HTTP, cache misses, node saturation | Looking only at Hikari dashboards |

A **per-Pod** graph may look healthy even while **the sum of active + idle connections across all Pods** exceeds the DB quota; dashboards must show aggregate totals too.

## 5. Outbound HTTP Client Pools and Non-Database Dependencies

### 5.1. Java HTTP Clients Also Own Connection Resources

Services routinely call payment gateways, inventory APIs, Redis, Kafka, search engines, object storage, or peer microservices. Creating a new HTTP client/pool per request causes:

- Repeated DNS lookups and TCP/TLS handshakes.
- Higher latency, file descriptor usage, and ephemeral port exhaustion.
- Unreclaimed idle sockets.
- Partner concurrency/rate-limit breaches.
- Retry storms during Pod replacements or slowdowns.

**Reuse long-lived configured clients**, typically as thread-safe Beans/singletons per library contract. Distinguish HTTP/1.1 keep-alive from HTTP/2 multiplexing and stream/connection caps. Size client limits **per remote host/route**, not just JVM-wide.

### 5.2. Spring Bean Pattern for an HTTP Client

Minimal example using standard Java `java.net.http.HttpClient` without extra pool-library APIs:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OutboundHttpConfig {
    @Bean
    HttpClient outboundHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
```

This Bean is reused across requests within **one Pod**. It does not share connections with JVMs in other Pods. `connectTimeout` covers only TCP/handshake connection establishment; also configure **per-request** timeouts, overall caller deadlines, cancellation, and response body handling. Pool tuning controls in `java.net.http.HttpClient` differ from Apache HttpClient, Reactor Netty, or OkHttp; when you need explicit `maxConnections` or per-route caps, choose and configure the matching library version.

Example HTTP request with deadline:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example.net/health"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
```

This targets a **read-only endpoint**. For side-effecting POST requests, retries require an operation ID/idempotency key and clear policy; a timeout never proves the downstream didn't commit.

### 5.3. Aggregate Downstream Connections Must Also Be Budgeted

Suppose each Pod allows up to 20 HTTP connections to `inventory`; 12 Pods can open 240 client-side connections before rollout surge, other callers, or HTTP/2 streams. If `inventory` supports only 100 concurrent requests, you need:

- Sensible per-Pod and aggregate concurrency caps.
- Connect/read/request timeouts, overall deadlines, and bounded retries.
- Exponential backoff with jitter, honoring `429`/`503` and `Retry-After` headers.
- Circuit breakers, bulkheads, and bounded queues to protect threads and heap.
- Retries restricted to safe operations or guarded by idempotency keys.
- Per-downstream monitoring of success/error rates, p99 latency, pending connections, and rate limits.

CPU-driven HPA can scale Pods up while a dependency is slow; if each new Pod generates more requests, the downstream collapses faster. Pair autoscaling with **backpressure** and true downstream capacity.

### 5.4. DNS, Services, and Stale Connections

Stable Service DNS does not "migrate" an open socket when a backend Pod terminates. An HTTP keep-alive client may hit EOF, `Connection reset`, `Broken pipe`, or timeouts even though DNS still resolves the Service IP normally. Long-lived gRPC/WebSocket streams require heartbeats, reconnects, resume tokens, or sequence offsets to recover cleanly without losing events.

Layers involved include Java DNS caching, HTTP client pooling, Ingress, service meshes, kube-proxy/eBPF dataplanes, and EndpointSlices. During incidents, distinguish **DNS resolution failures**, **connect failures**, **read timeouts**, **server overload**, and **business errors** instead of applying one blind retry policy to all.

## 6. Managing HTTP Sessions Across Multiple Pods

### 6.1. What Happens to In-RAM Sessions?

Java servlet pattern:

```java
// Illustrative snippet when an app uses HTTP servlet sessions.
var session = request.getSession(true);
session.setAttribute("cartId", "cart-123");
```

With the default in-memory servlet container store, only the local JVM holds `cartId`. Flow:

1. Browser posts login to Pod A.
2. Pod A stores the session in RAM and sets a session cookie.
3. Next request routes through the gateway to Pod B.
4. Pod B cannot find that session ID in its RAM and treats the user as unauthenticated or creates an empty session.

Even if sticky routing initially kept the user on Pod A, deleting Pod A during a rollout or scale-down wipes that session.

### 6.2. Comparing Session Strategies

| Strategy | How it works | Pros | Cons |
| --- | --- | --- | --- |
| **Pod-local HTTP session** | Each servlet container stores state in heap | Simple, zero external store | Fails across Pod replacements; scale-out drops sessions |
| **Sticky/affinity session** | LB tries to pin a client to one backend Pod | Reduces transient session hops | Pod crash/rollout still loses state; skews load; no durable state |
| **Distributed session store** | Session ID keys into shared Redis/datastore | All Pods read shared state; survives Pod failover | Redis HA, TTL, serialization, network, and security become dependencies |
| **Stateless token/session** | Client sends signed token verified per Pod without central session lookup | Removes session store from hot path | Revocation, refresh, TTL, permission updates, and stolen tokens need dedicated design |

No single strategy fits every app. For web apps using Spring Security session logins, a distributed store is often the clearest path. For machine-to-machine APIs, short-lived tokens or server-stateless designs fit better. Even with stateless authentication, **shopping carts, payments, and business workflows still require durable state** in a proper database/service.

### 6.3. Sticky Sessions Are Not High Availability

Kubernetes Services offer `sessionAffinity: ClientIP` for basic cases, yet that does not reliably pin **users** behind shared NATs/proxies, nor do Ingresses/Gateways automatically follow Service `ClientIP` affinity. Many ingresses use cookie-based affinity with distinct lifetimes and backend lifecycles.

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: app
spec:
  selector:
    app: orders-api
  sessionAffinity: ClientIP
  ports:
    - name: http
      port: 80
      targetPort: http
```

This shows how **Service** affinity is declared; never use it merely to hide broken local session handling. Even with affinity enabled, Pod replacements, node outages, and rerouted traffic move users to other Pods. Affinity also creates hot spots that skew HPA load distribution.

### 6.4. Spring Session with Redis: Principles and Scope

Spring Session replaces local servlet session storage with Redis. All Pods share a Redis cluster/namespace and consistent serializer/TTL settings; browser cookies carry only a session identifier rather than full state.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Orders Pod A
    participant R as Redis session store
    participant C as Orders Pod C
    B->>A: POST /login
    A->>R: Save session SID-7 + user identity
    A-->>B: Set-Cookie session ID
    Note over A: Pod A replaced or stops taking traffic
    B->>C: GET /cart + cookie SID-7
    C->>R: Fetch session SID-7
    R-->>C: Valid session data
    C-->>B: Returns cart/next state
```

To use Spring Session Redis with Spring Boot, include Spring Session Data Redis and Spring Data Redis aligned with your project BOM. Example `build.gradle` snippet:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
    implementation 'org.springframework.session:spring-session-data-redis'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

In compatible Spring Boot versions, auto-configuration wires the Redis session store once dependencies and properties are present; other setups may require `@EnableRedisHttpSession` / `SessionRepository` and explicit serializer beans. **Verify docs for your exact version** instead of copying legacy annotations that accidentally instantiate duplicate session mechanisms or incompatible serializers.

Example common application properties:

```yaml
spring:
  data:
    redis:
      host: redis-session.platform.svc.cluster.local
      port: 6379
      ssl:
        enabled: true
  session:
    redis:
      namespace: "session:orders"
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        secure: true
        http-only: true
        same-site: lax
```

DNS, TLS, CA trust, auth, and namespaces are illustrative; real clusters need credentials provisioned via Secrets/workload identity, Redis HA/failover, and NetworkPolicies. `Secure` cookies fit HTTPS clients; when TLS terminates at an ingress, configure trusted forwarded headers per security policy so the app detects scheme accurately. Select `SameSite` to match your login/SSO flow—`lax` does not fit every cross-site SSO flow.

### 6.5. Do Not Treat Sessions as an In-Redis Database

Key guidelines:

- Store only **compact IDs/essential attributes**, never huge JPA entities or object graphs.
- Set TTL/idle timeouts, renewal rules, logout/invalidation, and session-fixation protections.
- Avoid unsafe Java serialization; choose controlled, version-compatible serializers with a schema evolution plan.
- During rolling upgrades, v1 and v2 Pods read the same sessions simultaneously. Abruptly renaming classes/fields can break deserialization on new or old Pods.
- Redis can fail over or disconnect; define explicit behavior (reject cleanly, prompt re-login, fail-closed on auth) instead of silently authorizing requests without valid state.
- Session TTLs do not automatically stay aligned with refresh tokens, CSRF tokens, or browser cookies; synchronize them per security design.
- Keep session IDs/tokens out of logs, query strings, URLs, and public traces.

**Distributed sessions survive Pod replacement, yet make Redis a critical dependency requiring its own availability, capacity, and monitoring.** A single Redis instance on one Node still leaves your multi-Pod Java architecture with a single point of failure.

### 6.6. Stateless Tokens Still Have State to Manage

Signed JWTs or access tokens let any Pod verify identity without checking a shared session store, yet still raise design questions:

- How are tokens revoked before expiry?
- How are refresh tokens stored, rotated, and protected against replay?
- How do role/permission changes take effect while a token is still valid?
- How do signing-key rotations synchronize across Pods and rolling versions?
- How does the system respond to stolen devices or leaked tokens?
- Where is business state (carts, orders, payments) persisted?

Avoid calling a system "completely stateless" just because servlet sessions are gone. **Authentication state**, **business state**, and **transport connection state** are separate concerns.

## 7. Caches and Business State: What May Live Inside a Pod?

### 7.1. Separating Recomputable Caches from Sources of Truth

| State Type | Safe to keep solely inside one JVM? | Rules to enforce |
| --- | --- | --- |
| Recomputable metadata cache | Yes, if brief misses/staleness are acceptable | TTL, size caps, eviction, metrics, warm-up |
| Important HTTP sessions | No in RAM if multi-Pod/failover required | Redis/session store or proper tokens |
| Carts, orders, payments, inventory | No | DB/transactions and idempotency |
| Connection pools | Yes, process-scoped | Aggregate budgets, timeouts, clean startup/shutdown |
| Pending/in-flight requests | Temporarily, never as sole durable record | Retries/queues/checkpoints/idempotency |
| Distributed locks/leader identity | Never use `synchronized` cluster-wide | DB locks/leases/fencing and consistent rules |
| Scheduled jobs | Never assume only one Pod runs | CronJobs/leader election/queues with idempotency |
| Uploaded files, in-progress reports | Not solely in writable layer/`emptyDir` | Object storage/PVC and checkpoints |

### 7.2. Local Caches and Two Pods Returning Different Values

Suppose a product price changes from 100 to 120:

- Pod A updates its in-RAM cache.
- Pod B retains 100 until its TTL expires.
- Clients routed through the Service see two different prices across consecutive requests.

If caches are strictly for display and eventual consistency is acceptable, use short TTLs, versioned keys, and invalidation. If price determines **checkout payment amounts**, read and validate authoritative state inside the business transaction rather than trusting per-Pod caches.

Common patterns:

- **Cache-aside:** read DB on cache miss, apply TTL, invalidate on updates.
- **Distributed cache:** share cached entries via Redis, while keeping Redis distinct from the database of record.
- **Event-driven invalidation:** emit versioned invalidation events to Pods; handle dropped/duplicate events and replays.
- **Immutable/versioned cache keys:** include data version in keys to prevent mixing old and new entries.

JPA/Hibernate first-level cache belongs to an `EntityManager`/persistence context and **is never shared across Pods**. Second-level cache may be local or distributed depending on provider; enabling Hibernate never auto-synchronizes distributed consistency safely on its own.

### 7.3. Java Locks Do Not Lock Across Pods

`synchronized`, `ReentrantLock`, and `AtomicInteger` synchronize threads inside one JVM only. Across 5 Pods, you can end up with 5 self-appointed "leaders" or 5 threads decrementing inventory simultaneously.

For shared-resource mutations, rely on:

- Database transactions with unique constraints, optimistic locking/versions, or serializable isolation where warranted.
- Idempotency keys tied to **one logical operation** backed by a unique index to block duplicates.
- Leases/leader election for singleton workers, paired with idempotent execution on failover.
- Fencing tokens or versioned conditional writes if a paused old holder might write after losing its lease.
- Broker queues with consumer groups, ACKs, and checkpoints.

A TTL-based distributed lock **without fencing** cannot protect data if a paused lock holder wakes up after lease expiry and writes stale mutations.

### 7.4. `@Scheduled` Across Multiple Pods: How Duplicates Happen

Suppose:

```java
@Scheduled(cron = "0 0 * * * *")
public void sendHourlyReport() {
    // Generate hourly report
}
```

Scaling from 1 to 6 Pods runs the method **six times** near the same timestamp unless coordinated. Options:

1. Extract schedules out of web Pods into Kubernetes `CronJob`s with concurrency policies, noting CronJobs can miss runs, retry, or occasionally double-schedule; they **do not guarantee exactly-once**.
2. Use proper leader election or a distributed scheduler designed for multi-Pod clusters.
3. Enforce DB transactions/idempotency keys keyed by `report-period + report-type` so only one logical report is stored.
4. For queues, route messages through consumer groups and deduplicate by message ID.
5. Track execution starts, completions, and failures rather than running Pod counts.

Illustrative CronJob:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: hourly-report
  namespace: app
spec:
  schedule: "0 * * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
            - name: report
              image: registry.example.com/reporter:1.2.3
              args: ["--report=hourly"]
```

`concurrencyPolicy: Forbid` prevents two Jobs owned by **this same CronJob** from overlapping per controller policy; it does not block another CronJob or an in-app `@Scheduled` method from sending the same report. Idempotency and failed-Job handling remain essential.

## 8. Retries, Idempotency, and Transactions During Pod Replacement

### 8.1. A Timeout Does Not Prove Failure

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant A as Java Pod A
    participant DB as Database
    participant B as Java Pod B
    C->>S: POST /orders Idempotency-Key=K7
    S->>A: Forward request
    A->>DB: Write order and operation K7
    DB-->>A: Commit OK
    Note over A: Pod terminated before returning response
    C--xA: Timeout / connection reset
    C->>S: Retry with same key K7
    S->>B: Forward request
    B->>DB: Lookup operation K7
    DB-->>B: Already succeeded, orderId=42
    B-->>C: Return existing result
```

If the client generates a **new idempotency key on each retry**, Pod B creates a second order. If the server stores keys inside Pod A's `ConcurrentHashMap`, Pod B cannot see them. Deduplication keys must map to logical operations and reside in **durable/shared storage** protected by unique constraints or atomic semantics.

### 8.2. Safe Operation Tracking Pattern

Minimal table schema:

```sql
CREATE TABLE idempotent_operations (
    tenant_id       TEXT NOT NULL,
    operation_key   TEXT NOT NULL,
    request_hash    TEXT NOT NULL,
    state           TEXT NOT NULL,
    result_id       TEXT,
    created_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_key)
);
```

Within the same database, persist business state and operation result inside **one transaction**. Concurrent requests using the same key must be serialized via unique constraints/locking and explicit `PROCESSING` state handling—never a non-atomic "check if exists, then insert".

When calling external systems (payments, email, brokers), local DB transactions cannot wrap external side effects. Combine partner idempotency keys, transactional outboxes, reconciliation jobs, and explicit `UNKNOWN/PENDING` states per contract. Never claim "exactly once" merely because you use a queue or Redis lock.

### 8.3. Bounded Retries

An HTTP/client retry policy should define:

- Per-attempt connect/read/request timeouts.
- Total deadline across the operation.
- Max attempts or a retry budget.
- Exponential backoff with jitter—never tight spin retries.
- Retries restricted to side-effect-safe or idempotent operations.
- Respect for `429`, `503`, and `Retry-After` signals.
- Coordination across SDKs, gateways, service meshes, and backends so 3 x 3 x 3 retries do not amplify into 27 calls.

Hikari `connectionTimeout` failures mean the local pool ran out of connections, **not necessarily** a DB network drop—do not retry blindly inside web threads. Apply backpressure or load shedding when pools saturate.

## 9. Startup, Readiness, and Graceful Shutdown for Multi-Pod JVMs

### 9.1. Java Lifecycle During Deployment Rolling Updates

```mermaid
sequenceDiagram
    participant D as Deployment controller
    participant K as Kubelet
    participant P as Old Java Pod
    participant E as EndpointSlice / Gateway
    participant N as New Java Pod
    D->>N: Create replacement Pod
    N->>N: JVM starts, initializes pools/caches
    N-->>E: Readiness turns true when ready
    D->>P: Request termination
    D-->>E: Old endpoint marked terminating
    K->>P: Run preStop if set, then stop signal (usually SIGTERM)
    P->>P: Stop new intake, drain in-flight work
    P->>P: Commit/rollback, flush, close connections
    P-->>K: Process exits within grace period
    Note over E,P: Traffic updates and shutdown run asynchronously
```

Kubernetes does not verify whether a new Pod warmed its caches or DB pools, and EndpointSlice/dataplane updates are not atomic with SIGTERM. Applications must safely drain in-flight work and handle dropped connections.

### 9.2. Three Probes for Three Goals

| Probe | Meaning | What NOT to do |
| --- | --- | --- |
| `startupProbe` | Gives JVM time for class loading, Spring context, JIT/warm-up | Setting it too short, causing restart loops |
| `readinessProbe` | Should this Pod receive new Service traffic? | Returning 200 unconditionally when critical backends fail |
| `livenessProbe` | Is the process wedged and requiring restart? | Hardwiring DB/Redis into liveness so all Pods restart when dependencies slow |

Spring Boot Actuator provides `/actuator/health/liveness` and `/actuator/health/readiness` when configured for your version. Inspect exactly which health indicators belong to the readiness group; **never assume readiness checks the database merely because Actuator is enabled**.

If a shared DB slows down globally, marking every Pod NotReady drops all backends from the Service; whether that is right depends on whether the app supports degraded/read-only modes. Base probe design on real SLOs rather than generic templates.

### 9.3. Graceful Shutdown and Time Budgets

With Spring Boot graceful shutdown enabled, the HTTP server stops taking new requests and waits for active ones within server/framework limits. Kubernetes gives the Pod `terminationGracePeriodSeconds`. Coordinate:

- Spring request/transaction drain duration.
- Any `preStop` delay.
- Worker/consumer shutdown and flush/checkpointing.
- Endpoint propagation lag in gateways and dataplanes.
- Kubelet SIGKILL at grace expiry; abrupt node failures send no signal at all.

Measure p99 request/transaction durations and size grace with margin; never raise grace indefinitely to mask hung transactions. For multi-minute tasks, use queues, operation IDs, checkpoints, and idempotent restarts instead of holding HTTP sockets open across Pod replacements.

### 9.4. Example Deployment with HPA, Probes, and Shutdown

This illustrative manifest assumes `orders-api` exposes Actuator endpoints and reads datasource/Redis config from Secrets/env in namespace `app`. Image and Secret names **do not pre-exist** on every cluster.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: app
spec:
  replicas: 3
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.3
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "300m"
              memory: "512Mi"
            limits:
              memory: "1024Mi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          env:
            - name: SPRING_DATASOURCE_URL
              value: jdbc:postgresql://postgres.platform.svc.cluster.local:5432/orders
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: app
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: app
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
```

Notes:

- `maxReplicas=12` does not mean live JVMs never exceed 12 during rollouts; surge and terminating Pods were included in the connection budget.
- CPU-based HPA requires CPU requests and a working Metrics API. If a DB bottleneck slows traffic while CPU stays low, CPU HPA **will not fix it**—scaling up may overload the DB further.
- `minReadySeconds: 5` requires Ready stability before the Deployment counts the Pod Available; it does not test business logic.
- `terminationGracePeriodSeconds: 60` must exceed the time needed by `preStop` plus app draining.
- Probe endpoints must listen on the right port and respond without external auth rejecting kubelet. If Actuator runs on a separate management port, update path/port and secure endpoints.
- This Deployment omits PDB, topology spread, and Redis credentials; production setups must evaluate them alongside zone/node capacity and Secret management.

### 9.5. Rolling Updates Can Spike DB Load Mid-Rollout

When new Pods open connection pools before old Pods close theirs, aggregate connections spike temporarily. If the DB already nears `max_connections`, new Pods fail startup/readiness, stalling the Deployment while old Pods remain running. Mitigate by lowering `maxSurge`, expanding DB headroom, trimming `minimumIdle`, or scheduling rollouts deliberately—never force-delete old Pods holding active requests or data.

## 10. Observing the System from Pods to Backends

### 10.1. Kubernetes Evidence

```bash
kubectl config current-context
kubectl -n app get deployments,hpa,pods,services -o wide
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl -n app describe hpa orders-api
kubectl -n app rollout status deployment/orders-api --timeout=120s
```

Run only where resources exist and you hold permissions. Check Pod placement per Node, `Ready`/`Terminating` states, replica counts, `HPA.status.desiredReplicas`, scheduling Events, resource limits, and `OOMKilled`. Never assume `kubectl top` works if Metrics Server is absent.

### 10.2. Collecting Metrics on Both Sides

| Viewpoint | Useful Metrics / Events |
| --- | --- |
| **Per Java Pod** | Hikari active/idle/pending/timeouts, JVM GC, threads, heap, HTTP latency, outbound pools |
| **Across all Pods** | Summed Hikari connections, Pods x max pool, start/stop rates, HPA desired/current |
| **PostgreSQL** | Usable `max_connections`, active/idle sessions, locks, slow SQL, CPU, IOPS, replication lag |
| **Redis / session store** | Connected clients, memory, evictions, hit/miss, latency, replication/failover, key TTL |
| **Ingress / Service** | RPS, 4xx/5xx, connection resets, upstream timeouts, endpoint readiness |
| **Jobs / queues** | Queue depth/age, unacked messages, suppressed duplicates, processing time, redelivery |
| **User experience** | Session continuity, login failures, cart consistency, p95/p99, business error rates |

When backends error and clients retry, **requests hitting DB/Redis can greatly exceed initial user traffic**. Never size purely from ingress request rates.

### 10.3. Sample Failure Investigation Timeline

```text
10:00:00 HPA desired replicas: 6 -> 12
10:00:08 Deployment creates new Pods; Hikari minimumIdle opens connections
10:00:11 PostgreSQL connections cross warning threshold
10:00:12 Java Pods log SQLTransientConnectionException:
         HikariPool - Connection is not available (request timed out)
10:00:13 HTTP 503s spike; gateway retries amplify load
10:00:20 Pod readiness flaps; HPA still sees elevated CPU
```

This is a **hypothetical scenario**, not real cluster logs. Correlate correlation IDs, Pod UIDs, namespaces, deployment revisions, DB pool names, downstream names, and timestamps to prove causality. Logs must never contain session cookies, tokens, passwords, or raw SQL carrying PII.

## 11. Common Multi-Pod Scaling Incidents

### Scenario A: Scaling from 2 to 12 Pods Exhausts PostgreSQL Connections

**Symptoms:** HPA adds replicas; new Pods turn Ready slowly; requests fail with Hikari connection timeouts; DB logs `too many clients`.

**Hypothesis:** Each Pod holds a 10-20 connection pool; total pools plus rollout surge and other services exceed DB budget.

**Investigation:** Check HPA, actual Pod counts, per-DataSource pool sizes, Hikari active/idle/pending, `pg_stat_activity`, `max_connections`, other workers, and Node/DB metrics.

**Resolution:** Compute total DB budget, tune `maximumPoolSize`/`minimumIdle`, curb connection storms and concurrency, optimize SQL/transactions, and adjust HPA/rollout/DB capacity. Never simply raise `max_connections` if DB CPU/IO is already saturated.

### Scenario B: Users Forced to Log In Again After a Rolling Update

**Symptoms:** Users lose logins/carts when old Pods enter `Terminating` despite multiple replicas running.

**Hypothesis:** `HttpSession` lived in Pod RAM, sticky routing lost the old Pod, or new versions failed to deserialize old session payloads.

**Investigation:** Verify active session store, cookies/session IDs, handling Pod IDs, Redis hits/misses, TTLs, serializer/schema compatibility, Redis failover, and security settings.

**Resolution:** Use Spring Session Redis/shared store or compatible tokens; test session continuity across Pod rollouts, serializer version compatibility, and Redis HA. Never turn on `sessionAffinity: ClientIP` and call it HA.

### Scenario C: Shopping Cart Inconsistent Across Pods

**Symptoms:** Refreshing a page shows fluctuating item counts, especially right after HPA adds Pods.

**Hypothesis:** Mutable carts or local caches acted as source of truth without invalidation or versioning.

**Investigation:** Trace where state lives (`HttpSession`, Redis, DB, or `ConcurrentHashMap`), check routing and cache TTLs, and compare the same cart ID on two Pods.

**Resolution:** Persist business carts in DB/shared storage, apply TTL/version/invalidation to caches, and make mutations atomic/idempotent. Never expect Kubernetes to sync JVM heaps.

### Scenario D: Hourly Report Sent Six Times

**Symptoms:** Six replicas running; six identical report emails fire every hour.

**Hypothesis:** `@Scheduled` executes independently per Pod; `synchronized` only locks within one JVM.

**Investigation:** Check Pod/instance counts, schedules, job ownership, operation IDs, and report history tables.

**Resolution:** Move to a CronJob/worker or true distributed scheduler/leader lease backed by unique operation keys and idempotency. If duplicate emails already went out, reconcile downstream rather than just deleting duplicate logs.

### Scenario E: Pool Timeouts While PostgreSQL Still Has Free Connections

**Symptoms:** `Hikari.pending` climbs and apps time out acquiring connections while DB total connections sit far below max and DB CPU is low.

**Hypothesis:** Per-Pod pool is undersized for concurrency, transactions hold connections across slow outbound HTTP calls, or JPA queries/cursors remain unclosed.

**Investigation:** Inspect active/idle/pending, Hikari usage histograms, thread dumps, transaction durations, slow queries, `idle in transaction`, CPU, and outbound HTTP latency.

**Resolution:** Tighten transaction scopes, close handles, tune queries, cap concurrency, and only then tune pool size within DB budget. Never judge solely from `max_connections`.

### Scenario F: New Pods Ready Yet Requests Immediately Overload Redis

**Symptoms:** During rollouts or spikes, Redis latency climbs and logins/carts time out while Pods still pass local health checks.

**Hypothesis:** Every Pod opens Redis pools, writes bloated session payloads, or struggles with heavy serialization, insufficient Redis capacity/HA, or failover retry storms.

**Investigation:** Check Redis connected clients, memory/evictions/latency, session payload sizes, TTLs, pool metrics, timeouts, P99 Redis latency, and readiness contracts.

**Resolution:** Cap connections, shrink payloads/TTLs, trim session writes, ensure Redis HA and backoff. Never stuff entire domain graphs into sessions; fail-closed on authentication if the store is unreachable.

### Scenario G: WebSockets Drop During HPA Scale-Down

**Symptoms:** Long-lived streams break when Pods terminate; clients reconnect elsewhere and miss or duplicate events.

**Hypothesis:** Stream state/sequence numbers stayed only in old Pod RAM without resume tokens, event retention, or deduplication.

**Investigation:** Align HPA scale-down times, SIGTERM logs, terminating EndpointSlices, close codes, and last received/committed sequences.

**Resolution:** Implement heartbeats, jittered reconnect backoff, durable sequence offsets, replay/snapshot resync, and bounded graceful drains. Redis pub/sub does not retain replayable history on its own; pick brokers/event stores fit for replay.

### Scenario H: Adding Replicas Does Not Increase Throughput

**Symptoms:** Scaling from 3 to 9 Pods yields minimal RPS gain while p99 and DB lock waits rise.

**Hypothesis:** DB/backend bottleneck, lock/hot-row contention, or downstream HTTP rate limits. More Pods simply push higher concurrency into the same bottleneck.

**Investigation:** Inspect Pod and DB CPU, SQL p95, lock contention, pool pending, GC, external rate limits, and Node/network saturation.

**Resolution:** Optimize queries, reduce lock contention, apply pooling/backpressure, add proper caching, or split workloads. CPU HPA cannot detect DB bottlenecks; adopt metrics and backpressure intentionally.

### Scenario I: Duplicate Orders Created After Client Timeout

**Symptoms:** Pod A committed before terminating; client retried POST to Pod B with a new request ID, creating a duplicate DB order.

**Hypothesis:** Idempotency was not bound to logical operations, or keys lived only in RAM.

**Investigation:** Trace correlation IDs, operation IDs, DB transactions, client retry policies, queue redelivery, and Pod deletion times.

**Resolution:** Enforce consistent idempotency keys, unique constraints/transactions, operation status lookups, and outboxes for external side effects. Never retry payments/orders blindly.

## 12. Lab Practice: Scaling Replicas Without Losing Sessions or Overloading the DB

Intended for **staging/sandbox** clusters with a Java app and test DB/Redis where you hold metric permissions. Never run synthetic load or mutate Deployments in production without approval.

### 12.1. Establish Baseline

```bash
kubectl config current-context
kubectl -n app get deployment orders-api -o wide
kubectl -n app get hpa orders-api -o yaml
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get service orders-api
kubectl -n app get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Record running Pods, `maxReplicas`, `maxSurge`, DB connection budget, Redis endpoint, session store, and probes. If ownership or DB limits are unknown, **do not scale replicas yet**.

### 12.2. Measure Connection Budget

Record:

1. DB `max_connections` and reserved/admin/quota slots.
2. Connections used by other services.
3. HPA maximum, rollout surge, and terminating overlap margin.
4. DataSources and pools per JVM.
5. Total upper bound and headroom.
6. Baseline query latency and Hikari active/idle/pending.

For the Section 3 scenario, prove `16 x 5 = 80` fits inside the **100**-connection app budget while the DB sustains target throughput at that concurrency.

### 12.3. Verify Multi-Pod Session Continuity

In an environment with safe test endpoints:

1. Log in using a test account and capture the session cookie; keep cookies out of logs and tickets.
2. Hit a test endpoint storing a small session attribute or sandbox cart.
3. Call through the **real Service/Ingress** with the same cookie on fresh connections repeatedly; verify via protected debug headers/logs that requests hit different Pods.
4. Confirm sessions survive and deserialize cleanly while mixed Pod revisions run during rollout.
5. In lab, perform a controlled Pod replacement and confirm the cookie/session stays valid after the original Pod disappears.
6. In an approved isolated failure test interrupting Redis, verify auth/session failure handling never grants access when the store is down.

**Never rely solely on `kubectl port-forward service/...` to prove multi-Pod session sharing:** port-forward to a Service pins to a single backend Pod for that tunnel, so requests may hit the same Pod every time. Route through a real load-balanced path with Pod ID evidence or a controlled in-cluster test client instead of assuming round-robin.

### 12.4. Scale and Load Test Within Budget

On the **lab** Deployment:

```bash
# Mutating command: run only with permission and verified DB/Node headroom.
kubectl -n app scale deployment/orders-api --replicas=6

# Observe:
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get deployment orders-api -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

If HPA manages the Deployment, HPA may revert `kubectl scale`; prefer generating realistic traffic to test HPA policy or use a non-HPA lab Deployment. Never fight HPA or GitOps controllers in production.

Apply synthetic load in incremental steps within approved limits instead of jumping straight to peak load. Watch Hikari pending/timeouts, DB connections, API p95/p99, Redis latency, and HPA behavior. When hitting stop thresholds, **halt load generation** and collect evidence.

### 12.5. Test Rolling Replacement and Graceful Shutdown

In an approved lab:

```bash
# Updates Pod template to trigger rollout restart (lab only).
kubectl -n app rollout restart deployment/orders-api

# Monitor progress.
kubectl -n app rollout status deployment/orders-api --timeout=180s
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Track DB connections before/during/after rollout, session survival across Pods, HTTP 5xx/connection resets, in-flight transactions, queue lag, and duplicate operations. Isolate any simulated network/Redis/DB faults inside sandbox and keep rollback steps ready—never delete data to inject faults.

### 12.6. Practice Results Table

| Item | Baseline | Post-Scale/Rollout | Passing Criterion |
| --- | --- | --- | --- |
| Pods Ready/available | Pod and Node counts | Pod and Node counts | Meets spec and SLOs |
| Total DB connections | App active/idle total | Peak during rollout | Stays inside reserved budget |
| Hikari pending/timeouts | Rate and latency | Rate and latency | Within service thresholds |
| Redis/sessions | Latency, TTL, serializer errors | Sessions across Pods | No unexpected session drops |
| HTTP requests | Error rate, p95/p99 | Error rate, p95/p99 | Meets SLO targets |
| Outbound APIs | Connections, 429/503 | Connections, 429/503 | No retry storms or quota breaches |
| Jobs/queues | Dedup and backlog | Dedup and backlog | No lost or duplicate side effects |
| Shutdown | SIGTERM, drain time | SIGTERM, drain time | Exits cleanly within grace |

Never mark `Pass` without measurements. If a check cannot run due to permissions or missing test traffic, mark it "unverified" with an owner rather than assuming from Pod `Ready`.

## 13. Production Checklist and Common Misconceptions

### 13.1. Pre-Scale Checklist

- **Connection budget:** peak Pods (HPA + surge + terminate overlap), all DataSources, reserved DB slots, and co-located apps accounted for?
- **Pool lifecycle:** `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime`, keepalive, and retries tuned for real network/DB conditions?
- **Transactions:** SQL/locks and transaction scopes tight, avoiding holding DB connections across slow HTTP calls?
- **Outbound:** HTTP clients reused with per-route caps, deadlines, jitter, rate limits, and circuit breakers?
- **Sessions:** login/cart state in a shared store or proper tokens; serializer, TTL, cookie flags, and rollback compatibility verified?
- **Caches:** local caches clearly separated from sources of truth; TTL/invalidation/versioning in place, never trusting Pod cache for payments?
- **Concurrency:** `@Scheduled`/workers/queues protected against multi-Pod duplication via idempotency, leader leases, or fencing?
- **Resilience:** requests carry idempotency keys and durable side effects; dropped responses cannot trigger duplicates?
- **Lifecycle:** startup/readiness/liveness contracts sound; graceful SIGTERM and drain windows tested?
- **Autoscaling:** HPA metrics track real bottlenecks; backend/Node/Redis headroom, PDBs, and topology spread sufficient?
- **Observability:** per-Pod and aggregate metrics, DB/Redis/HTTP downstreams, session continuity, queue lag, and rollback triggers in place?
- **Security:** Secrets, Redis TLS, DB auth, NetworkPolicies, Secure/HttpOnly/SameSite cookies, RBAC, and rotations verified?

### 13.2. Dangerous Misconceptions

| Misconception | Reality |
| --- | --- |
| "HikariCP pool 10 means the cluster opens at most 10 connections." | **Each JVM/Pod** runs its own pool; multiply by Pods and DataSources |
| "HPA `maxReplicas: 12` guarantees never exceeding 12 JVMs." | Rollout surge and terminating Pods create temporary connection overlap |
| "DB still has free slots, so raising the pool always helps." | Queries, locks, CPU, or IO can saturate well before connection slots fill |
| "`connectionTimeout` caps SQL query duration." | It mainly bounds how long threads wait to borrow a connection from Hikari |
| "Services route traffic, so `HttpSession` is shared automatically." | Services route network traffic; they never share heap across JVMs |
| "Enabling sticky sessions solves HA." | Crashes and rollouts still wipe local sessions; affinity also skews load |
| "JWT means the application is stateless." | Refresh, revocation, permission changes, and business data still carry state |
| "Serializing JPA entities into Redis sessions is convenient and harmless." | Causes bloated payloads, serializer/version breakage, leaks, and stale data |
| "`synchronized` ensures only one Pod runs a Job." | It only locks threads inside a single JVM |
| "CronJob `Forbid` guarantees exactly-once execution." | Does not block duplicate triggers or retry side effects; idempotency is still required |
| "Readiness True means the DB is always healthy." | Readiness checks only what you actually implement and wire into it |
| "Retrying a timed-out POST is always safe." | Server may have committed before losing the response; requires operation IDs/idempotency |
| "A Redis session store is automatically HA." | Must design replication, failover, capacity, backups, and security explicitly |
| "Scaling more Java Pods fixes an overloaded DB." | Extra Pods multiply connections and concurrent queries, worsening DB load |

## 14. Self-Check Questions

1. Why does each Java Pod hold its own HikariCP pool, and how can HPA scale-out exhaust PostgreSQL connections?
2. Given a DB limit of 150 connections, 25 reserved slots, 25 used by other apps, and 16 peak Pods, calculate the per-Pod pool ceiling. Why must throughput still be benchmarked?
3. Distinguish HikariCP `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, and `maxLifetime`.
4. Why can a transaction holding a JDBC connection during a slow outbound HTTP call exhaust the pool even when SQL runs fast?
5. An HTTP keep-alive client holds a socket to an old replaced Pod. Why does Service DNS stay valid while requests fail with `Connection reset`?
6. Compare in-RAM sessions, sticky sessions, Spring Session Redis, and stateless tokens across Pod replacements.
7. With Spring Session Redis, what breaks if v1 and v2 Pods serialize sessions differently during a rolling update?
8. Why should local caches across two Pods never serve as the authoritative price source during concurrent updates at checkout?
9. An app uses `@Scheduled` every minute; what happens when scaling from 1 to 5 replicas, and how do you prevent duplicate side effects?
10. When a DB briefly fails, why can a DB-dependent liveness probe plunge the cluster into a restart storm?
11. A client order POST times out after the server committed. What must be designed so retrying against another Pod does not create a second order?
12. Why is `kubectl port-forward service/...` insufficient to prove sessions share across all Pods?
13. CPU-based HPA scales up replicas while DB connections near max. Which metrics and actions stop the cascade?
14. During Pod shutdown, how should the app handle in-flight requests, transactions, jobs/consumers, and connection pools?
15. Which measurements prove a scale-out improved availability rather than merely increasing Pod count?

**Expected outcome:** learners design Java on Kubernetes recognizing that **each Pod is an independent process with private pools and memory**. Safe scaling requires cluster-wide and backend connection budgets, bounded timeouts and concurrency, shared/durable storage for sessions and business state, recomputable local caches, idempotency on interrupted requests, and verified graceful startup/shutdown alongside HPA. Kubernetes maintains Pod counts per desired state, while **data consistency and reliability across concurrent JVMs must be engineered explicitly into the application**.

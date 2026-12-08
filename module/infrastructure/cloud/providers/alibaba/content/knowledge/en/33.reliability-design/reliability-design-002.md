# Stateless Design and Decoupling State From Compute

## 1. The Problem: When a Pod Is Replaced, Does Business Data Survive?

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning accounts, RAM, VPC, ECS, OSS, RDS/PolarDB, ACK, containers, serverless, event integration, and observability. In the **Reliability Design** chapter, a core principle is **never tying business correctness or continuity to a specific process, Pod, or ECS instance**.

Suppose `orders-api` is written in Java/Spring Boot and deployed with three replicas on **Container Service for Kubernetes (ACK)**. Fronted by an **Application Load Balancer (ALB)**, the application handles shopping carts, creates orders via **ApsaraDB RDS/PolarDB**, stores invoices in **Object Storage Service (OSS)**, and publishes events to **ApsaraMQ**. When ACK automatically replaces a Pod, or HPA scales from 3 to 8 Pods, what happens to login sessions, shopping carts, files mid-upload, unacknowledged messages, and in-flight transactions?

A **stateless** service does not mean *data-free*. It means **any replica can serve any valid request without reading exclusive state held in the RAM or filesystem of a previous replica**. State that must persist or be shared is managed by systems with dedicated contracts for consistency, availability, and lifecycle: databases, distributed caches/session stores, object storage, message brokers, or appropriate persistent storage.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **stateless compute**, request-local transient state, and state that must outlive an instance lifecycle.
2. Classify **sessions, carts, orders, uploads, job progress, events, and caches** to choose the right storage on Alibaba Cloud.
3. Explain why **ALB sticky sessions** only solve temporary routing, not external session storage.
4. Use **Spring Session + Redis/Tair** to share `HttpSession` across replicas, and understand stateless token options and security trade-offs.
5. Design **idempotency, concurrency control, database transactions, transactional outbox, and consumer deduplication** across retries and failovers.
6. Offload files from Pod disks using **OSS** or use **NAS/PVC** appropriately, while managing incomplete uploads.
7. Configure **ACK Deployments, readiness, graceful shutdown, rolling updates, and HPA** so Pods can be safely replaced.
8. Evaluate HA, backup/restore, failure domains, SLI/SLO, cost, and test abrupt Pod loss scenarios.

Examples use **Java 17/21, Spring Boot 3.x, ACK, ALB, Tair (Redis OSS-compatible), RDS/PolarDB, and OSS**. Specific features, billing, networking, and quotas must be verified for your exact region, edition, and runtime version; resource names, SLO values, and replica counts here are illustrative for practice.

## 2. Truly Stateless: Where Does State Live and for How Long?

**Instance state** is data meaningful only while a single process exists; **shared/authoritative state** is data every replica must see and/or is responsible for persisting durably.

| State type | Examples | Durability level | Recommended location | Can it be lost if a Pod dies? |
| --- | --- | --- | --- | --- |
| **Request-local** | Local Java variables, trace spans, request validation | Single invocation | Current stack/heap | **Yes**, provided the request fails cleanly and clients can retry safely. |
| **Reusable cache** | Product catalog snapshots, DB metadata | Regenerable | Local cache or Tair/Redis | Yes, if cache misses are handled and the source of truth remains intact. |
| **User session** | Session ID → login state, CSRF context | Session lifetime | Tair/Redis-backed Spring Session, or controlled tokens | **Should not** be lost merely because a replica dies. |
| **Shopping cart** | Items and quantities prior to checkout | Per business contract | RDS/PolarDB as durable source; Tair can cache or stage temporarily per requirements | Depends on contract; typically **should not** vanish on Pod replacement. |
| **Domain transaction** | Order ID, payment status, inventory reservation | Durable, transaction-controlled | RDS/PolarDB (source of truth) | **No** once the transaction has committed. |
| **File/object** | Invoice PDFs, product images, attachments | Durable per retention | OSS; NAS if POSIX/shared filesystem is required | **No** once upload has been confirmed successful. |
| **Job/workflow progress** | Job ID, ETL/fulfillment state | Durable across retries/restarts | RDS/PolarDB + ApsaraMQ/queue | **No**, once work has been accepted. |
| **Processing lease/lock** | Active job processing right, leader election | Short-lived, with expiry/fencing | Queue lease, DB lock, or suitable distributed coordinator | Can be lost; must have recovery, fencing, and timeouts. |
| **Logs/traces/metrics** | Request logs, exception stacks, spans | Per retention/audit policy | SLS, ARMS, Managed Prometheus | Must not live solely on local disk. |
| **Secrets/config** | DB credentials, RAM roles, feature flags | Per security policy | KMS Secrets Manager, RAM/STS, ConfigMaps holding **non-secrets** | Must not depend on a single Pod's fixed disk/ENV. |

**Local storage is not inherently wrong.** In-memory buffers, connection pools, L1 caches, and temporary scratch files are fine as long as losing them **does not violate business contracts** and the system can reconstruct them. What must be avoided is keeping the **sole copy** of a shopping cart or committed order inside a `static Map`, default Tomcat `HttpSession`, or a Pod's `/tmp`.

### 2.1. Distinguishing Three Commonly Confused Terms

- **Stateless service:** requests can land on any healthy replica. A replica never needs access to the RAM or local disk of whichever replica handled the prior request.
- **Stateless protocol/authentication:** the client sends sufficient authentication data per request, such as a signed bearer token. This does **not** mean the **entire application** has no business state.
- **Stateful storage/service:** RDS, Tair, OSS, brokers, etc. own data management. **Decoupling state from compute does not eliminate state**; it moves state into systems built with appropriate HA, consistency, retention, and backup capabilities.

A valid signed JWT can reduce the need for a session store at the **request authentication** layer, yet immediate session revocation, disabled-account checks, key rotation, or device limits still require supplementary backend state or short token lifetimes. Never claim "using JWT means no backend state is needed" across all security policies.

### 2.2. Invariant Checks to Guide Placement

Before placing a variable in Redis or a database, ask:

1. If the Pod dies **immediately after this operation**, will users tolerate losing the data?
2. Do concurrent requests hitting **two different replicas** need to see the same value?
3. How long must the state survive: milliseconds, 30 minutes, 7 days, or 7 years?
4. Are atomic updates, optimistic locking, or unique constraints required?
5. Are backup/restore, auditing, retention, and encryption required?
6. What are the storage/read costs and the impact if the store becomes unavailable?

If the answers involve **money, inventory, access permissions, or transactional commitments**, it is usually inappropriate to use a Redis cache or in-memory map as the **sole source of truth**, unless the specific Redis/Tair product and its persistence/consistency configuration have been explicitly engineered and the risks accepted.

## 3. Reference Architecture on Alibaba Cloud

```mermaid
flowchart TB
    C["Web / mobile / external clients"] --> A["ALB / API Gateway<br/>health-aware routing"]
    A --> S["ACK Service / Ingress"]
    S --> P1["orders-api Pod A<br/>stateless compute"]
    S --> P2["orders-api Pod B<br/>stateless compute"]
    S --> P3["orders-api Pod C<br/>stateless compute"]
    P1 --> T["Tair Redis-compatible<br/>session / cache / short TTL"]
    P2 --> T
    P3 --> T
    P1 --> R["RDS / PolarDB<br/>orders, carts, outbox"]
    P2 --> R
    P3 --> R
    P1 --> O["OSS private bucket<br/>documents / images"]
    P2 --> O
    P3 --> O
    P1 --> Q["ApsaraMQ<br/>durable async delivery"]
    P2 --> Q
    P3 --> Q
    Q --> W["worker replicas<br/>idempotent consumers"]
    W --> R
    P1 -. "telemetry" .-> L["ARMS / Prometheus / SLS"]
    P2 -. "telemetry" .-> L
    P3 -. "telemetry" .-> L
    W -. "telemetry" .-> L
```

In this architecture:

- **ALB** distributes requests across healthy Pods; session data does not pin requests back to an old Pod.
- **ACK Deployment** can scale, restart, or reschedule Pods across nodes/zones without losing orders or shared sessions.
- **Tair** fits time-bounded sessions/caches, though it still exhibits failure modes, eviction, timeouts, and failovers; select appropriate HA.
- **RDS/PolarDB** acts as the durable transactional store with database-configured atomicity/isolation; since each replica maintains its own pool, total connection counts must be sized.
- **OSS** retains durable objects accessed via key-based APIs rather than a disk attached to a single container.
- **ApsaraMQ** decouples asynchronous work from requests and handles retries; consumers must safely handle duplicates.
- **SLS/ARMS/Prometheus** centralize telemetry so Pod loss does not erase forensic evidence needed for investigation.

A **stateless API tier** can still depend on a single Tair instance or RDS cluster: that becomes a **new shared dependency**. Designing HA/backups and connection/retry/backpressure handling for state stores is a mandatory part of reliability, never something to skip just because Pods are stateless.

## 4. Sticky Sessions: A Transitional Routing Workaround, Not a State Layer

**ALB session persistence** (sticky sessions) routes requests from the same client to the same backend using a cookie rather than letting the load balancer pick freely. Current ALB documentation offers **insert cookie** or **rewrite cookie** options, subject to edition and server group constraints. This minimizes code changes for legacy apps storing `HttpSession` in Pod memory, yet **does not protect state when a Pod dies, drains, or scales in**.

### 4.1. What Happens With Sticky Sessions?

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as ALB sticky routing
    participant P1 as Pod A (local session)
    participant P2 as Pod B (local session)
    U->>A: Login + cookie
    A->>P1: Route session to Pod A
    P1-->>U: Logged in
    Note over P1: Pod A terminated / replaced
    U->>A: Next request with cookie
    A->>P2: Route to healthy Pod B
    P2-->>U: Local HttpSession missing
    Note over U,P2: User appears logged out / cart disappears
```

| Mechanism | While Pod A is healthy | When Pod A is lost | During scale-out |
| --- | --- | --- | --- |
| Local Tomcat `HttpSession` + ALB sticky | Appears fine | Session may be lost or require re-login | Existing clients stay pinned to Pod A, skewing load. |
| Shared session store via Tair | Every Pod reads the same session | Pod B keeps reading the session (while Tair is up) | New Pods immediately serve existing clients. |
| Short-lived signed bearer token | Pods verify with shared trust keys | Pod B verifies the token | Scales evenly; still must handle revocation/refresh/authorization. |

**Stickiness is not always useless.** It can be helpful as a routing/cache-locality optimization or migration bridge for legacy apps, including long-lived upgraded connections. However, **never rely on stickiness for correctness**, and always test the impact of backend replacement. Per ALB documentation updated in 2026, session persistence **is not supported on ALB Extensible Edition**, alongside other server group/zone constraints; check your actual edition rather than assuming availability. [ALB Session Persistence](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-session-persistence-1).

### 4.2. Test to Detect Sticky Dependencies

1. Run two Pods A and B on the same version emitting distinct trace IDs.
2. Have a client log in or add items to a cart and retain the session cookie.
3. Disable session persistence on the ALB **in a test environment**, then alternate requests across A and B.
4. If the user is logged out, loses the cart, or sees inconsistent data, the service holds **replica-local state**.
5. Kill or drain the Pod that last served the client to verify seamless continuation on the surviving replica.

Never test this by turning off stickiness in production without a change plan; doing so can trigger widespread user logouts.

## 5. Choosing the Right Store for Each Type of State

| Technology | Suitable data | Consistency/availability considerations | What not to misuse it for |
| --- | --- | --- | --- |
| **Tair (Redis OSS-compatible)** | Shared sessions, TTL caches, temporary counters/rate limiting, conditional ephemeral coordination | Master-replica HA, failover/reconnects, TTL/eviction, Redis transactions/atomic commands | Sole source of truth for paid orders without a proven durability design. |
| **RDS / PolarDB** | Orders, payments, inventory reservations, user profiles, persistent carts, outbox/idempotency records | ACID transactions, constraints, locks/replication/failover, backup/PITR | Unnecessarily storing tens of MB per session or large binary blobs. |
| **OSS** | Images, invoice PDFs, uploads, reports, model artifacts | Atomic object operations, strong read-after-write after successful PUT, versioning/retention | Replacing a multi-record transactional DB or doing partial byte updates like a shared POSIX file. |
| **File Storage NAS/PVC** | Legacy apps requiring shared POSIX filesystems, file locks, directories shared by multiple Pods | RWX support per storage class/CSI, NFS semantics and coordination | Storing all state just to keep `/data` paths; shared files do not solve transaction races. |
| **ApsaraMQ** | Queued work, integration events, deferred processing | At-least-once delivery, consumer retries/DLQs, mode-specific ordering, duplicate handling | Treating the message broker as a database queried for order status. |
| **Local memory/EmptyDir** | Buffers, temporarily extracted files, regenerable caches, scratch data | Lost when the Pod is deleted (`EmptyDir`); memory can vanish on container restart | Committed sessions/carts/orders or uploads already confirmed successful. |
| **KMS + RAM/STS** | Secrets and workload identities | Secret rotation/refresh, permissions, and auditing | Storing plaintext secrets inside container images or every replica's env. |

### 5.1. Tair/Redis Does Not Mean "Zero Data Loss"

Tair offers **high availability** master-replica instances as well as standalone options. **Failover introduces latency, drops connections, and forces clients to retry or hit timeouts.** Replication can be asynchronous depending on edition, so examine actual RPO and persistence settings. TTLs, `maxmemory`/eviction, key expiration, and accidental deletes can all drop sessions or cached data.

Per Tair documentation, connect using the **instance endpoint** (DNS) instead of pinning a VIP/IP, as VIPs can change during maintenance or resizing. [Tair endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/view-endpoints), [Tair high availability](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances).

Never assume a cache hit is always accurate: for product prices, carts, or inventory, define **source of truth, TTL, invalidation, and versioning**. Cache-aside designs must also account for thundering herds, stale reads, and transaction commits.

### 5.2. RDS/PolarDB Still Has Capacity Limits

Every Pod maintains its own `maximumPoolSize`. If HPA scales from 4 → 20 Pods with Hikari `maximumPoolSize=20`, potential connections from the **API tier** jump from 80 to **400**, excluding workers and admin tasks. RDS does not automatically raise its connection limit just because ACK scales quickly. Size pools, backpressure, HPA max replicas, DB connection limits, and timeouts carefully.

With RDS High-availability Edition, primary/secondary supports failover, yet clients still experience **brief disconnections**, transactions must retry safely, and HA edition does not equal read scaling. Per official documentation, the RDS HA secondary acts primarily as a **standby**, not automatically as a client-facing read replica. See [RDS High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition).

## 6. Spring Boot: Moving `HttpSession` to Tair/Redis

When an application uses servlet `HttpSession`, sessions default to servlet container memory. **Spring Session** replaces that store with a Redis repository: after one Pod creates a session, another Pod can read the exact same session from Tair (Redis OSS-compatible) given matching namespace, serialization, and credentials.

### 6.1. Maven Dependencies With Spring Boot BOM

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-session-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

In Spring Boot 3.x, the Spring Session Redis starter and auto-configuration replace `HttpSession` with a Redis-backed repository. Do **not** simultaneously add `@EnableRedisHttpSession` if relying on default auto-configuration; adding the annotation can alter configuration behavior and requires verification. [Spring Boot: Spring Session](https://docs.spring.io/spring-boot/reference/web/spring-session.html).

### 6.2. `application.yml`: Keeping Secrets Out of Artifacts

```yaml
spring:
  application:
    name: orders-api
  data:
    redis:
      host: ${TAIR_HOST}
      port: 6379
      username: ${TAIR_USERNAME:default}
      password: ${TAIR_PASSWORD}
      timeout: 2s
      ssl:
        enabled: true
  session:
    timeout: 30m
    data:
      redis:
        namespace: orders:session:prod
        flush-mode: on_save

server:
  servlet:
    session:
      cookie:
        name: ORDERS_SESSION
        http-only: true
        secure: true
        same-site: lax
        path: /
```

**This is an illustrative configuration:** substitute the real Tair endpoint from the console and verify port/username/TLS settings per instance, proxy, and edition. `TAIR_PASSWORD` here is a runtime env placeholder illustrating wiring; storing plaintext in ConfigMaps/manifests or CI logs is **not** recommended—production should use **KMS Secrets Manager + RAM roles/ACK RRSA** via approved injection/reload mechanisms. `server.servlet.session.cookie.secure=true` requires client-side HTTPS; since ALB may terminate TLS, configure and trust forwarded headers/proxy chains appropriately.

If the Tair instance endpoint does not support TLS or SSL parameters vary by driver version, switch to an approved private VPC connection—**never** disable TLS verification while sending sensitive data over public networks.

Spring Session Redis may default to **Java serialization** for attributes, causing compatibility breakage during class upgrades or dual-version canaries. Restrict session attributes to **versioned IDs/primitives/DTOs**, or configure a compatible JSON serializer with an explicit type allowlist and test deserialization carefully. Never store full JPA entities, large object graphs, security secrets, or binary files inside sessions.

### 6.3. Demo Controller: Same Session Across Pods

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
public class SessionDemoController {

    @PostMapping("/demo/cart")
    public ResponseEntity<Void> rememberCart(
            @RequestParam String cartId,
            HttpSession session) {
        // Store only the ID; durable cart data belongs in RDS/PolarDB.
        session.setAttribute("cartId", cartId);
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/demo/cart")
    public Map<String, String> currentCart(HttpSession session) {
        Object value = session.getAttribute("cartId");
        return Map.of(
                "cartId", value == null ? "" : value.toString()
        );
    }
}
```

**This demo illustrates session behavior only**—it lacks authentication/authorization and must not be exposed publicly as-is. In a real application, `cartId` must be verified **to belong to the logged-in user** in the database before reading or modifying the cart. Trusting a `cartId` in a cookie/session without ownership checks introduces IDOR vulnerabilities.

Manual staging test using an HTTPS endpoint and a cookie jar:

```bash
curl --fail-with-body -c cookies.txt -b cookies.txt \
  -X POST "https://staging.example.invalid/demo/cart?cartId=test-123"
curl --fail-with-body -c cookies.txt -b cookies.txt \
  "https://staging.example.invalid/demo/cart"
```

Ensure the staging endpoint has a **valid TLS certificate** before testing; do not use `curl -k` to bypass certificate verification. `cookies.txt` holds sensitive session cookies; avoid committing or uploading it, keep it in a temporary directory, and delete it afterward. Depending on cookie policies, HTTP clients, and SameSite/Secure settings, the endpoint requires HTTPS and proper forwarded headers.

Expected outcome: the second request reads back `cartId=test-123` **even when routed to a different backend Pod**. A thorough test verifies that the serving Pod actually changed (via traces or service metadata) rather than accidentally hitting the same Pod twice. **Disable sticky sessions** on the test ALB so bugs aren't masked, and delete a Pod after the POST to confirm the session persists in Tair.

### 6.4. Session Auth and Cookie Security

- A session cookie ID is a bearer credential; apply `HttpOnly`, `Secure`, appropriate `SameSite`, TLS, CSRF protection for cookie-based auth, and session ID rotation upon login.
- Never place passwords, third-party access tokens, or unnecessary sensitive data inside session attributes.
- Use reasonable TTLs and explicit **logout/invalidation** policies; when an account is disabled or roles change, enforce revocation across all replicas.
- A Tair outage can disrupt all session-based logins. Choose **fail-closed** behavior for sensitive actions; never silently fall back to anonymous or local sessions that create inconsistent permissions.
- If using JWTs, consider short lifetimes paired with server-side refresh tokens or revocation lists; JWTs do not automatically invalidate on logout unless verifiers check corresponding state.

## 7. Decoupling Domain State: Orders, Carts, Idempotency, and Transactions

A session store preserves session continuity, **but never replaces the business database**. For orders, committed state after order creation must survive API Pod crashes, database failovers, and worker restarts.

### 7.1. Source of Truth Principles

- `orders`, `order_items`, and `inventory_reservations` live in RDS/PolarDB, backed by transactions and constraints.
- `cart` can reside in RDS so it is not evicted via TTL; Tair can cache versioned snapshots with a TTL if throughput demands it.
- `idempotency_keys` bind user/operation/request fingerprint/status/result so retries never create duplicate orders.
- `outbox_events` sit in the same database alongside order changes, enabling recovery of interrupted MQ publishes.
- `session` holds short-lived web IDs and UI context in Tair—never transactional records.

### 7.2. Retries Will Happen, So Operations Must Be Idempotent

Suppose a client sends `POST /api/orders`, the API commits the order to RDS, and the response is lost due to an ALB timeout. The client retries to **another Pod**. If the service only tracked `processedRequests` in memory on Pod A, Pod B has no knowledge of the completed request and may create **a duplicate order or double charge**.

Solution: clients pass an **Idempotency-Key** scoped to the business operation, and the server persists it in the database with a **unique constraint** keyed by tenant/user and operation. Requests sharing the key and payload return **the same result** or appropriate status; requests reusing the key with a different payload must be rejected.

```sql
CREATE TABLE order_requests (
    tenant_id        VARCHAR(64) NOT NULL,
    idempotency_key  VARCHAR(128) NOT NULL,
    request_hash     CHAR(64) NOT NULL,
    status           VARCHAR(20) NOT NULL,
    order_id         BIGINT NULL,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, idempotency_key)
);

CREATE TABLE orders (
    id             BIGINT PRIMARY KEY,
    tenant_id      VARCHAR(64) NOT NULL,
    user_id        VARCHAR(64) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    total_cents    BIGINT NOT NULL,
    version        BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE outbox_events (
    event_id       VARCHAR(64) PRIMARY KEY,
    aggregate_id   BIGINT NOT NULL,
    event_type     VARCHAR(64) NOT NULL,
    payload_json   TEXT NOT NULL,
    published_at   TIMESTAMP NULL,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

This schema is **illustrative and MySQL-compatible**; real deployments need migration tooling, indexes, payload validation, timestamp precision, partitioning/retention, and primary-key generation. `request_hash` must never contain secrets or PII, and must be computed over a canonical request representation and scope to avoid false matches.

**A unique constraint alone does not complete an idempotency protocol.** Concurrent transactions require:

1. Claiming the key **atomically** via an insert protected by a unique constraint; if two Pods race, one wins and the other gets a duplicate-key error.
2. Committing the idempotency record, order, and outbox in the same transaction so an order never commits without its result record.
3. Having duplicate requests return the committed status/result; if the original request is still in flight, return `409`/`202` or wait within a bounded deadline without executing business side effects a second time.
4. Rejecting requests that reuse the same key with a different `request_hash` as a contract violation rather than treating them as equivalent retries.
5. Enforcing a retention policy; purging idempotency records too early allows stale retries to create extra orders.

Never serve idempotent responses solely from a Redis cache that can evict keys between requests. Caching can accelerate lookups, but database constraints provide the ultimate safeguard for financial transactions.

### 7.3. Concurrency: Local Locks Only Lock One Pod

Java `synchronized` blocks or `ReentrantLock` only synchronize threads **within the same JVM**. Two Pods run two separate JVMs, allowing both to decrement inventory or invoke a payment provider concurrently.

Options:

| Purpose | Suitable technique | Notes |
| --- | --- | --- |
| Prevent lost updates on a record | SQL transaction + `SELECT ... FOR UPDATE` or optimistic locking/`@Version` | Pick proper isolation and safely retry deadlocks/optimistic conflicts. |
| Prevent duplicate records | Unique index/constraint + transaction | App-level locks do not replace unique indexes. |
| Ensure one worker handles a job | MQ consumer protocol/lease + idempotent handler | ACK after side effects commit; tune retry/visibility timeouts. |
| Batch leader election | TTL lease + **fencing token** or DB coordination | Distributed locks can expire while a worker stalls; fencing stops stale holders. |
| Rate limiting counters | Appropriate Redis atomic counter/Lua or rate-limiter service | Account for TTL, clock skew, shard/tenant isolation, consistency, and outage policy. |

**Do not** default to distributed locks for every operation: network partitions, GC pauses, and lease expirations can leave two holders believing they hold the lock. For transactional data, DB constraints and version checks verify correctness far more cleanly.

## 8. Transactional Outbox: Avoiding Dual Writes Between Database and MQ

Suppose a request must **create an order in RDS** and **publish an OrderCreated event to ApsaraMQ**. Writing:

```text
save(order) to RDS
publish(OrderCreated) to ApsaraMQ
```

leaves a failure window between the two calls: if the DB commits and the Pod crashes before publishing → the order lacks an event. If it publishes before committing and the DB rolls back → consumers receive an event for a non-existent order. By default, these two systems do **not** share a single RDS transaction.

### 8.1. Writing Order + Outbox Atomically

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Any orders-api Pod
    participant D as RDS/PolarDB
    participant P as Outbox publisher
    participant Q as ApsaraMQ
    participant W as Worker
    C->>A: POST /orders with Idempotency-Key
    A->>D: BEGIN
    A->>D: INSERT order + outbox event + idempotency result
    A->>D: COMMIT
    A-->>C: orderId / accepted result
    P->>D: Poll unpublished outbox rows
    D-->>P: event IDs and payloads
    P->>Q: Publish OrderCreated
    Q-->>P: ACK
    P->>D: Mark published
    Q->>W: Deliver event (may repeat)
    W->>D: Idempotently apply fulfillment
    W-->>Q: ACK after commit
```

If the Pod crashes right after the DB commit, the outbox record persists and the publisher processes it later. If the publisher sends the event but crashes before marking it `published`, it may **re-send**, so consumers must still be idempotent.

### 8.2. Java Service Pattern With Local Transaction

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public long createOrder(CreateOrderCommand command) {
        // Idempotency key claim/lookup must happen inside this same DB transaction
        // backed by a UNIQUE constraint as shown in section 7.2.
        Order order = orders.save(Order.from(command));
        outbox.save(OutboxEvent.orderCreated(order));
        // Do not publish directly to MQ inside this transaction.
        return order.getId();
    }
}
```

`OrderRepository`, `OutboxRepository`, `CreateOrderCommand`, `Order`, and `OutboxEvent` are **hypothetical domain interfaces/classes**. This is an **architectural skeleton**, not drop-in runnable code. Production implementations must add idempotency contention handling, transaction isolation, event schema/versioning, outbox batch claiming, retries, DLQs, deduplication, and cleanup.

Alibaba Cloud **ApsaraMQ for RocketMQ** provides **at-least-once** semantics, meaning messages can be redelivered if ACKs are lost or consumers restart. Never promise "exactly once" solely because a broker is present; **business-level effectively-once behavior** must be engineered using idempotency, transactions, and constraints. [ApsaraMQ duplicate delivery](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/getting-started/can-apsaramq-for-rocketmq-ensure-that-no-duplicate-messages-are-sent-to-consumers).

## 9. Files and Uploads: Moving Off `/tmp` to OSS or Shared Storage

A common anti-pattern occurs when an API receives a file, writes it to the Pod's `/tmp/uploads`, returns `201 Created`, and stores only the local file path in RDS. Once the Pod is rescheduled onto another node, the file vanishes; even though creation succeeded, users can no longer download it.

### 9.1. Choosing OSS, NAS, or Ephemeral Disk

| Need | Choice | Why |
| --- | --- | --- |
| Storing completed invoice PDFs, product images, attachments | **OSS private bucket** | Durable objects keyed independently of compute; tailored upload/download APIs. |
| Requiring POSIX directories, file locks, or legacy shared workspace | **File Storage NAS**, via proper CSI/PVC on ACK | Multiple Pods mount the same filesystem, though concurrent writes and permissions require coordination. |
| Temporary image unpacking, PDF conversion, chunk encryption | `emptyDir` or local temporary disk | Regenerable; deleted when the Pod is deleted, bounded by capacity/quotas. |
| Large browser uploads | OSS **presigned PUT URL**, form upload policy, or multipart upload | Browser uploads directly without tying up Java Pod memory/connections for long payloads. |
| File metadata and status | **RDS/PolarDB** | Stores object key, owner, checksum, upload status, size, and order link. |

OSS documentation confirms object operations provide **atomicity** and **strong consistency**: once OSS returns success on a PUT, the object is immediately readable. However, **an OSS PUT and an RDS INSERT do not automatically form a single distributed transaction**. If RDS commits before OSS upload succeeds or vice versa, a state machine and reconciliation are needed. [OSS consistency](https://www.alibabacloud.com/help/en/oss/terms-2).

### 9.2. Direct-From-Client Upload Flow

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Any Java API Pod
    participant D as RDS
    participant O as OSS private bucket
    U->>A: Request upload slot (name,size,type)
    A->>D: Create PENDING upload (owner, generated object key)
    A-->>U: Short-lived presigned PUT URL + uploadId
    U->>O: PUT object directly with signed constraints
    O-->>U: Success / object ETag
    U->>A: Complete uploadId
    A->>O: HEAD object and validate size/checksum/ownership
    A->>D: Mark COMPLETED with object key
    A-->>U: File available
```

Key considerations:

1. **Backend generates an unpredictable object key** bound to tenant/user/record. Never trust raw client `filename` inputs to construct OSS keys.
2. Presigned URLs must have **short TTLs**, restricted methods/paths/policies, and minimal permissions; keep signed URLs out of logs, browser analytics, and public notifications.
3. A PUT URL can be **reused within its validity window** and can overwrite objects unless guarded; use unique keys, enforce `x-oss-forbid-overwrite` where appropriate, and verify signed constraints.
4. After upload, run `HEAD`/metadata/checksum verification to confirm the object actually exists and matches the **user's upload record**. Never allow a client to submit an arbitrary object key and claim ownership.
5. Clean up expired `PENDING` records and **incomplete multipart uploads**; orphan objects left after DB rollbacks need reconciliation.
6. Keep buckets private, protected by RAM roles/STS, OSS bucket policies, TLS, and SSE/KMS; never embed long-lived AccessKeys in frontends.

When designing callbacks, evaluate concurrency and upload sizes; a 4 GB upload should not hold a JVM/ALB connection open for tens of minutes when OSS direct upload handles it cleanly. For multipart uploads, track upload IDs, part numbers, completion/abort, and checksummed retries. [OSS presigned upload](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls).

### 9.3. Why NAS Alone Does Not Make an Application Stateless

NAS allows multiple Pods to read/write a shared directory, yet **a shared filesystem does not provide RDS-style transaction or locking semantics**. If two Pods concurrently append to a cart JSON file, data can race or corrupt without explicit locking or atomic operations. NAS suits workloads genuinely needing POSIX filesystems, whereas **transactional business state** belongs in RDS/PolarDB.

On ACK, select the appropriate StorageClass/CSI and `ReadWriteMany` access mode when needed; verify edition, zone, VPC, mount targets, and real NFS behavior. Some storage types support only `ReadWriteOnce` on a single node, so never assume every PVC mounts across all Pods. [ACK NAS volume overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/nas-volume-overview-2/).

## 10. ACK Deployments: Replacing Pods Without Dropping Requests

Alibaba Cloud ACK describes **Deployment** as the standard Kubernetes workload for **stateless** applications, maintaining desired replica counts and replacing Pods as needed. **Stateless compute** makes Deployments effective, though high availability also requires probes, placement, graceful shutdown, quotas, and HA state stores. [ACK stateless Deployment](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-stateless-application-by-using-a-deployment).

### 10.1. Illustrative Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: orders-api
      containers:
        - name: orders-api
          image: registry.example.invalid/team/orders-api@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
```

This is a **template** and cannot be applied verbatim: replace the image digest, namespace, ServiceAccount, KMS secret integration, probe paths/ports, requests/limits, and storage. `registry.example.invalid` is a placeholder. `preStop` assumes the image contains `/bin/sh` and `sleep`; distroless images may lack a shell, requiring an application-level/sidecar drain mechanism or another supported hook.

`topologySpreadConstraints` with `ScheduleAnyway` only **prefers** cross-zone distribution and does not guarantee one Pod per zone. Verify that node pools span multiple zones, check actual topology keys, capacity/quotas, PDBs, and scheduling events. A cluster whose nodes sit in a single zone still has a single-zone failure domain even with 3 Deployment replicas.

### 10.2. Spring Boot Graceful Shutdown

```yaml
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
        include: health,info,prometheus
```

How this works:

- **Startup probe** gives the process sufficient startup time (JVM class loading, readiness setup) before the liveness probe begins checking.
- **Liveness** answers whether the process needs a restart; never fail all Pods solely because Tair/RDS blips, or you risk triggering a **restart storm**.
- **Readiness** determines if a Pod is ready for traffic; if it checks dependencies, use bounded timeouts and avoid marking all Pods `NotReady` simultaneously, which causes a full outage.
- **Termination grace** allows in-flight requests to finish and connections/tasks to close cleanly before `SIGKILL`.
- **preStop sleep** in the example gives endpoint propagation/draining a brief buffer, **but does not guarantee zero downtime**; measure alongside ALB target deregistration and ACK readiness gates.

ACK documentation updated November 2026 guides using **readiness probes, readinessGates, preStop, and SLB connection draining** to reduce rollout disruption. Because this involves multiple asynchronous steps, `maxUnavailable: 0` alone **does not guarantee** in-flight requests won't be dropped if the grace period is too short. [ACK zero-downtime rolling updates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments).

### 10.3. In-Flight Requests When a Pod Crashes

Even with well-tuned graceful shutdown, a Pod can die suddenly from node failure, OOM, or power loss. Therefore:

- For idempotent **GET**s, clients can retry within deadlines, rate limits, and circuit breakers.
- For **POST**s with side effects, clients pass `Idempotency-Key` and the server deduplicates in the DB.
- If the DB transaction **has not committed**, it rolls back; if it committed but the response was lost, retries return the prior transaction's outcome.
- If an event is mid-processing, the broker may redeliver; workers must be idempotent and ACK only after side effects commit.
- If a file is mid-upload, OSS multipart/checkpoints/aborts and upload state enable safe resume or cleanup.

You cannot rely solely on `SIGTERM` to save a process killed abruptly: **idempotency and persistence** are what deliver reliability when the graceful path fails.

### 10.4. PodDisruptionBudget and Zone Placement

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api
  namespace: orders
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

With 3 replicas, `minAvailable: 2` **bounds voluntary disruptions** (such as node drains via the Eviction API), **but cannot prevent** sudden node crashes, `OOMKilled`, liveness restarts, or all Deployment changes. You must maintain sufficient node capacity to reschedule surviving Pods and **test zone outages** rather than assuming PDB prevents every outage.

### 10.5. Verification Commands in ACK Test Environments

```bash
kubectl -n orders get deploy orders-api -o wide
kubectl -n orders get pods -l app=orders-api -o wide
kubectl -n orders get pdb
kubectl -n orders rollout status deployment/orders-api --timeout=5m
kubectl -n orders get events --sort-by=.lastTimestamp

# Inspect actual image digests, not just tags in the Deployment.
kubectl -n orders get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

These commands are **read-only**; run them only after verifying kubeconfig points to the right cluster and namespace. When a Pod is replaced, verify sessions, carts, and orders at the business layer rather than just checking `Ready=3/3`. Never run `kubectl delete pod` in production as a test without change approval.

## 11. Horizontal Scaling: Compute Scales Without Fragmenting State

As traffic rises, HPA increases Pod counts. If each Pod holds an isolated shopping cart in local memory, **adding Pods fragments state further**, degrading user experience instead of improving it. Once state is externalized, HPA scales **compute capacity** cleanly, shifting connection and throughput load onto the state stores.

### 11.1. Example HPA

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: orders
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
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

This YAML requires Pods to specify CPU `requests` and a functioning metrics-server/monitoring stack. CPU utilization alone cannot predict saturation in RDS/Redis/MQ: monitor **RED/USE** metrics alongside queue age, pending Hikari threads, `Tair used_memory`, network RTT/timeouts, Redis evictions, and DB connection counts.

### 11.2. Calculating Dependency Limits Before Raising Replicas

Example:

```text
max replicas = 12
Hikari maximumPoolSize per Pod = 15
Worker pool RDS connections = 30
Other systems and headroom = 40

Potential connections = 12 × 15 + 30 + 40 = 250
```

If the RDS instance permits fewer than 250 connections, **HPA `max=12` can cause a database outage** even while Java Pod CPU stays low. Measure actual RDS `max_connections`, connection leaks, query duration, and auth/failover behavior. These numbers are illustrative, not Alibaba Cloud quotas.

With Tair, each Pod also opens a connection pool, potentially introducing hot keys, network saturation, or memory pressure; if **sticky sessions** are enabled, existing client load stays skewed on older Pods, reducing scale-out gains. Scale the **state tier**/sharding or optimize data access when needed rather than only scaling compute.

### 11.3. Preliminary Replica Count Sizing

If load testing shows one Pod sustains **35 QPS at target p95**, and the team targets operating at **70% of measured capacity**:

```text
Safe QPS per Pod = 35 × 0.70 = 24.5 QPS
Peak = 140 QPS
Theoretical minimum replicas = ceil(140 / 24.5) = 6
```

This is an initial estimate **excluding** uneven load, zone outages, retry storms, cluster/node quotas, CPU throttling, startup latency, and DB saturation. Set min/max replicas only after **load testing the entire dependency path** under burst conditions, rather than benchmarking an endpoint returning static JSON.

## 12. Shared State Failures: HA Does Not Mean Zero Downtime

Moving state out of Pods ties reliability to Tair, the database, OSS, and the broker. Accept a fundamental reality: **you can scale the API logically as far as you want, yet if Redis/RDS goes down, stateful requests can fail**. The goal is to minimize blast radius, build sensible fallbacks, define RPO/RTO, and prevent data corruption.

| Scenario | What a stateless app should do | What not to do |
| --- | --- | --- |
| An API Pod is OOMKilled | Route new requests to healthy Pods; retry with key if needed | Assume Pod loss means carts/orders must vanish. |
| ALB drains a backend | Finish in-flight requests within deadline; route new requests elsewhere | Bind clients to the old Pod IP inside the database/session. |
| Tair failover/timeout | Reconnect with bounded retries, check session expiry, alert; fail closed for auth | Silently create a fresh local session marking the user still authenticated. |
| Tair cache evicts product price | Fall back to RDS/source, recompute cache with TTL/invalidation | Return price 0 because the cache key disappeared. |
| RDS failover | Recreate DB connections, retry **only** safe transactions, preserve idempotency | Unboundedly retry payment POSTs and double-charge users. |
| OSS PUT succeeds, DB commit fails | Mark orphan and clean up/reconcile | Ignore the written file or leak existing objects. |
| MQ redelivery after lost ACK | Deduplicate by event ID/business invariant, then ACK | Send duplicate emails/payments on duplicate messages. |
| Region outage | Execute DR plan per RPO/RTO; coordinate cutover and state consistency | Merely redeploy Pods to another region assuming data exists there automatically. |

### 12.1. Multi-Zone and Multi-Region Are Different

With an ACK Deployment spanning multiple **availability zones**, losing one zone can be absorbed by Pods/nodes in surviving zones **provided** ALB, networking, quotas, and dependencies remain operational. However:

- An RDS HA instance may place primary/secondary across zones depending on edition and settings; failover still incurs latency and connection resets.
- Multi-zone/HA Tair improves availability, yet applications still need hostname connections, reconnect logic, bounded retries, and cache-loss handling.
- OSS has its own durability model, but data residency/bucket region and cross-region replication must be explicitly configured for DR targets.
- MQ replication/retention/recovery depends on edition/instance; clients must preserve offsets, deduplication, and replay semantics.

**Multi-region failover requires designing data before compute:** designate the authoritative writer, measure replication lag, plan conflict resolution, DNS/ALB cutover, secrets/roles, and observability. Sessions may reasonably require users to re-authenticate during DR, whereas **orders and payments must never be lost or duplicated**.

### 12.2. RPO/RTO by State Category

| State | Illustrative RPO | Illustrative RTO | Must test |
| --- | --- | --- | --- |
| Orders/payment ledger | Near 0 per business needs | Under 60 minutes | DB PITR/failover, reconciliation, payment idempotency. |
| Login session | Re-login acceptable during DR | Under a few minutes | Re-auth flow without leaking sessions or breaking CSRF logic. |
| Product catalog cache | Full cache loss tolerable | Refill time per SLO | Cache miss fallback, thundering herd, rate limits. |
| PENDING uploads | Re-upload acceptable within window | Per retry/resume | Reconcile DB/objects/multipart parts. |
| MQ job progress | Zero loss of accepted jobs | Per backlog recovery objective | Redelivery, deduplication, and DLQ replay. |

These figures are **not Alibaba Cloud SLAs**. Near-zero RPO for financial data demands synchronous/durable transaction mechanisms and end-to-end verification—never just checking an "High Availability" box. Backups/PITR and restore drills must align with edition, retention, and region.

## 13. Distributed Consistency: Avoiding Concurrency Bugs Across Replicas

Decoupling state from compute makes replicas interchangeable, but introduces **shared concurrency** and **distributed partial failures**. Key pitfalls:

### 13.1. Lost Updates and Optimistic Concurrency

Two Pods both read `inventory.available=10`. Pod A subtracts 4, Pod B subtracts 7. If both write blindly without concurrency control, lost updates or negative stock can occur. Use transactions/constraints or optimistic version checks:

```sql
UPDATE inventory
SET available = available - :qty,
    version = version + 1
WHERE sku = :sku
  AND available >= :qty
  AND version = :observed_version;
```

If affected rows equal 0, contention or insufficient stock occurred; the application must reload or return a clean error—**never** treat it as a success. In JPA, `@Version` enables optimistic locking when entities are properly managed, requiring handling `OptimisticLockException` with bounded retries. Unique constraints remain mandatory for other invariants.

### 13.2. Cache Invalidation After Transactions

Never update a `product:price` cache **before** the DB commits only for the commit to fail: users would read prices that never existed in the source of truth. A standard pattern:

1. Write and commit to the DB first.
2. Invalidate the cache post-commit or publish a cache-update event via an outbox.
3. On cache miss, readers query the DB and populate with a TTL and version metadata.
4. Monitor stale caches and invalidate/refill races; for sensitive fields, use versioning/locking or query the authoritative store.

For data requiring strong consistency (checkout pricing, inventory, access permissions), **validate inside the DB transaction** rather than making final decisions off a cache snapshot.

### 13.3. Rate Limiting and Distributed Counters

A local `AtomicInteger` inside a Pod enforces rate limits **for that Pod alone**; if HPA scales from 2 to 10 Pods, clients get multiples of the intended total quota. Use gateway rate limiting or atomic shared counters/coordination in Tair/Redis partitioned by tenant and TTL/window. Evaluate **server time, key skew, fail-open/fail-closed behavior**, and impact when Redis is unavailable.

Note: Redis atomic increments resolve contention on **a single key**; they do not provide multi-system transactions or absolute accuracy across asynchronous replication/failover. Fraud prevention or payment quotas require stricter consistency guarantees.

### 13.4. WebSockets/SSE and Long-Running Jobs Still Hold Connection-Local State

A WebSocket TCP connection stays bound to a specific backend for its lifetime. Here, "stateless service" means **application-level recovery upon reconnect**, not live-migrating a TCP socket from Pod A to Pod B byte-for-byte.

- Persist **user presence, room membership, and last event offset/cursor** in a shared store with TTLs/leases when required.
- When a Pod dies, the client reconnects through ALB, re-authenticates, and sends its resume cursor; the server replays events or serves a snapshot from a durable source.
- For SSE, use event IDs/resume protocols when missed events are unacceptable.
- For long-running jobs, persist job IDs/progress/checkpoints in RDS/OSS/queues instead of holding a thread indefinitely on an API Pod; return a job ID for polling or webhooks.

Never use a local `Map<sessionId, WebSocketSession>` as the sole source of truth for room state across Pods; keep it strictly as the map of sockets attached to the **current Pod**, paired with pub/sub or a broker for fan-out.

## 14. Security and Authorization When Externalizing State

Centralizing state in managed services improves availability but also concentrates sensitive data. Mandatory controls:

| Layer | Control | Risk if missing |
| --- | --- | --- |
| **RAM/STS** | Use ECS RAM roles or ACK RRSA per Pod with resource-scoped policies | A compromised Pod can read unrelated OSS buckets or secrets. |
| **Tair** | VPC-only access, allowlists, TLS/auth per instance, key namespaces, and TTLs | Exposed session IDs, cache poisoning, or cross-tenant data access. |
| **RDS/PolarDB** | Least-privilege DB users, TLS, parameterized SQL, transaction isolation | Unauthorized writes, race bugs, SQL injection, or credential reuse. |
| **OSS** | Private buckets, short-TTL presigned URLs, scoped object keys, policies, versioning | Accessing other users' objects or unintended file overwrites. |
| **MQ** | Producer/consumer roles, topic/queue policies, mTLS/TLS per provider | Spoofed publishes, wrong-topic replays, unauthorized consumption. |
| **KMS** | Secrets Manager for DB/Redis passwords, rotation, auditing | Hardcoded passwords in images, CI logs, or Pod env vars. |
| **Kubernetes** | ServiceAccounts, non-root, NetworkPolicies, RBAC, image scanning, signed digests | Pod lateral movement and unauthorized access to state tiers. |
| **Observability** | Log redaction, trace sampling, and SLS/ARMS access controls | Session tokens/PII/authorization headers leaking into logs. |

### 14.1. Multi-Tenant Data Isolation

A Redis key `cart:123` can accidentally collide across tenants. Enforce **tenant scoping** in key prefixes and verify authorization on every request; key names are not an authorization mechanism. In RDS, include `tenant_id` and enforce filters/constraints in business logic—never let clients pass an arbitrary tenant ID to read another customer's data.

For OSS, object keys should be backend-generated with ownership recorded in the DB; signed URLs must lock down bucket/prefix/object, never allowing clients to supply paths to read other users' files. Download APIs must verify user permissions before issuing a presigned GET URL.

### 14.2. Private Networking and Secrets

Access to Tair/RDS/OSS from ACK should prefer private VPC endpoints or approved links, blocking unnecessary Internet ingress. Enforce security groups, NetworkPolicies, and scoped RAM permissions; private VPC networking **does not replace authentication**. Use KMS Secrets Manager or short-lived roles rather than embedding AccessKeys in Docker images, Helm values, or Kubernetes ConfigMaps.

## 15. Observability, Cost, and SLOs for Stateless Architectures

A stateless system must be evaluated by **user experience across scaling and failover**, not just replica counts.

### 15.1. Key Dashboards

| Category | Metrics | Question answered |
| --- | --- | --- |
| **API RED** | QPS, 5xx, p95/p99 latency, retry count | Does Pod replacement cause user-visible errors? |
| **Session store** | Tair latency, hits/misses, used memory, evictions, reconnects, key expiry | Are users logged out due to cache misses or outages? |
| **Domain storage** | RDS/PolarDB QPS, connection count, slow SQL, locks, transaction errors | Does scaling Pods bottleneck the DB? |
| **MQ async** | Producer publish failures, consumer lag, DLQ, duplicate/dedup ratio | Are events backing up or being reprocessed? |
| **OSS** | PUT/GET 4xx/5xx, upload finalize failures, orphan count | Are files uploaded while DB metadata is missing? |
| **ACK lifecycle** | Ready/desired Pods, restarts/OOM, HPA desired replicas, CPU throttling | Are new Pods becoming ready and old Pods draining cleanly? |
| **Business SLI** | Successful order rate, order-to-fulfillment time, duplicate order incidents | Are business rules breaking despite HTTP 200s? |
| **Cost** | Tair memory/requests, DB tier/connection headroom, OSS storage/egress, ACK nodes | How does shared-storage cost scale with traffic? |

Track **trace IDs** in SLS/ARMS to correlate HTTP requests with DB/MQ/OSS calls, **but never use unbounded trace IDs, session IDs, user IDs, or object keys as Prometheus labels** due to cardinality explosion and data-leak risks. Partition Tair cache/session metrics with low-cardinality service/environment labels, and strip secrets from telemetry.

### 15.2. Concrete SLOs

Example contract for `POST /api/orders`:

- **Availability SLI:** proportion of valid requests handled successfully, excluding client errors as defined by the contract.
- **Latency SLI:** 99% of valid requests complete within 800 ms under target load (an SLO on the proportion ≤800 ms, distinct from a percentile).
- **Correctness SLI:** zero duplicate orders per idempotency key; DB and MQ states reconcile consistently.
- **Recovery target:** when an API Pod is killed, p99 and error budget remain within bounds; no mass logouts while the session store is healthy.

A 99.9% availability target over 1 million requests permits roughly **1,000 bad requests** in the measurement window. This is a **request-based** error budget, which does not translate linearly to downtime minutes when traffic varies over time.

### 15.3. Cost and Efficiency

Decoupling state allows **independent compute scaling**, while introducing fixed and variable costs in shared stores:

- Tair: memory size, HA architecture, sharding, bandwidth/QPS; long session TTLs increase memory footprint.
- RDS/PolarDB: instance tier, storage/backups, connection limits, slow queries; adding API Pods cannot fix slow SQL.
- OSS: object storage, versions, requests, egress/cross-region transfer; lifecycle/retention.
- MQ: message volume, storage/retention, DLQs, and consumer compute.
- ACK/ALB: node capacity, idle replicas, data transfer, monitoring, log volume.

Evaluate **cost per successful order** or cost per 1,000 requests rather than CPU utilization alone. Do not cut costs by slashing session TTLs so low that users keep getting logged out, or dropping DB constraints to reduce I/O.

## 16. Migration Path: Moving an In-Memory Stateful App to Stateless

Changes must proceed incrementally; disabling stickiness or dropping local sessions in production unprepared can break users at scale.

### Step 1 — Inventory State

Locate:

- `static Map`, mutable singleton fields, local `ConcurrentHashMap` holding user/cart/operation data.
- Tomcat `HttpSession`, Spring Security context, CSRF tokens, temporary upload files.
- Local disk paths `/tmp`, `/app/uploads`, mounted PVCs/NAS, local caches.
- Scheduled tasks / in-process queues / `@Scheduled` running independently on every Pod.
- `synchronized`, `ReentrantLock`, and file locks.
- Secrets/certificates/log files inside containers, PID-dependent state, and startup migration scripts.

Classify every item per Section 2: **ephemeral** vs. **shared/persistent**, lifetime, owner, backup/restore, and loss behavior.

### Step 2 — Choose Authoritative Stores and SLAs

Move carts/orders to RDS, servlet sessions to Tair, objects to OSS, and jobs to durable MQ/DB. Select region/zone, HA edition, TTL/retention, encryption, RAM permissions, and backups. Document the **source of truth** and store-unavailability behavior for each type.

### Step 3 — Data Compatibility and Migration

- Moving local `HttpSession` to Redis usually requires accepting **session re-authentication** for active sessions unless migrated explicitly; never assume new Pods can read legacy local sessions.
- Maintain v1/v2 compatibility across session schemas, event schemas, and DB schemas during canary rollouts. Version DTOs/session attributes where needed.
- Migrate carts to the DB via a background process with reconciliation and unique keys rather than naive copy-and-delete.
- Migrate local uploads to OSS using a controlled **dual-read** transition window, update old path records, verify checksums, and purge orphans post-acceptance.

### Step 4 — Test Multi-Replica Without Stickiness

In staging:

1. Run ≥2 Pods across distinct nodes/zones where available.
2. Disable ALB sticky sessions; alternate requests carrying the same cookie across Pods.
3. Kill a Pod mid-**session/cart/order creation**; verify SLOs and correctness.
4. Send two concurrent requests with the same idempotency key; verify **exactly one** order is persisted.
5. Retry/duplicate MQ events; business side effects must not double.
6. Upload directly to OSS, kill the API Pod before finalization, and verify orphan/recovery handling.

### Step 5 — Rolling Deploy and Observe

Enable startup/readiness/liveness probes, graceful shutdown, rolling updates, and properly bounded HPA. Canary a slice of traffic while monitoring Redis latency/evictions, DB pools, outbox backlog, and OSS orphan counts. Verify new rollouts do not break session deserialization due to changed session classes.

### Step 6 — Remove Local State Dependencies

Once telemetry confirms requests succeed on any Pod:

- Remove sticky sessions if no longer technically required and supported by your edition.
- Delete local-only state and duplicate scheduled jobs.
- Tighten filesystem permissions and retire legacy upload paths post-migration.
- Update runbooks/ADRs, backup/DR plans, and rollback criteria; never purge legacy data until proving zero clients depend on it.

## 17. Case Study: A Pod Dies Mid-Order Creation

### Initial Design

- `orders-api` runs two replicas, A and B.
- Carts live in each Pod's local `ConcurrentHashMap`, with ALB stickiness enabled.
- After committing an order to RDS, the app calls MQ directly.
- A cart-cleanup `@Scheduled` cron runs inside **both** Pods.

**Incident:** Pod A commits an order but crashes before publishing the event. ALB routes the client to B; B lacks the cart, the client retries, and a second order is created because idempotency keys were only kept in local memory. Meanwhile, the first order has no `OrderCreated` event, so workers never fulfill it.

### Remediation

1. Session IDs are shared via Spring Session/Tair, while carts persist durably in RDS.
2. Order and idempotency records commit together in one transaction with a unique constraint.
3. The `OrderCreated` event writes to the outbox inside the same DB transaction; a separate publisher sends it with retries.
4. ApsaraMQ consumers deduplicate by event ID and update fulfillment state transactionally.
5. The cart-cleanup cron becomes **a single** scheduled/leased job or idempotent operation, rather than assuming `@Scheduled` runs once across Pods.
6. Runbooks cover RDS/Tair/MQ outages, with monitoring on duplicate counts and queue lag.

### Post-Change Evidence

| Test | Expected | PASS indicator |
| --- | --- | --- |
| Kill Pod holding session | Client keeps session while Tair is healthy | Another Pod reads the exact same `cartId` and auth state. |
| Send 20 concurrent POSTs with same idempotency key | One order | DB holds exactly one order; responses remain consistent per contract. |
| Kill API right after DB commit | Outbox intact | Order exists and publisher delivers the event afterward. |
| Kill publisher after MQ ACK before marking sent | Event may redeliver | Consumer deduplicates; no double fulfillment/charge. |
| Scale 2→8→2 Pods | Zero lost carts/orders | No unexpected logouts; HPA and DB pools remain within SLO. |
| Tair failover test | Bounded timeouts/reconnects | Session behaves per fallback policy; auth never fails open. |

**Conclusion:** stateless design succeeds only when **clients continue operating accurately** after any compute replica is replaced. Counting `Ready` Pods is necessary, never sufficient.

## 18. Lab Exercises

Run only in test **ACK, Tair, RDS/PolarDB, OSS, and MQ** environments inside authorized accounts; never kill Pods, induce DB outages, or inject duplicate messages in production. Check billing/quotas and tear down lab resources afterward.

### Lab A — Detecting Local Session Dependencies

1. Build a simple Spring Boot app using default `HttpSession` and `/demo/cart`.
2. Run two Pods on ACK with no external session store; alternate requests using the same cookie.
3. Record results with stickiness enabled/disabled on the **test** ALB; if sessions vanish, explain why.
4. Enable Spring Session/Tair per Section 6; repeat and kill the Pod that served the first request.
5. Measure session retrieval p95, Tair errors, and SLO across the Pod kill.

### Lab B — Moving Local Uploads to OSS

1. Implement two flows: saving to the Pod's `/tmp/uploads` and uploading directly to a private OSS bucket.
2. For local storage, upload a file then replace the Pod; confirm the file is missing on the new Pod.
3. For OSS, create a `PENDING` upload record, issue a short-TTL presigned URL, upload a sample file, and finalize after validating `HEAD`/checksum.
4. Simulate the API Pod crashing after OSS PUT before RDS finalization; verify orphan cleanup/retry.
5. Enforce object ownership, never log signed URLs, and confirm completed objects download cleanly from a different Pod.

### Lab C — Idempotency and Outbox

1. Create `orders`, `order_requests`, and `outbox_events` tables with unique constraints.
2. Build the transactional flow writing order + idempotency result + outbox.
3. Load test 20 concurrent requests sharing the same key and payload; expect one order.
4. Reuse the key with a modified payload; expect contract rejection with no new side effects.
5. Simulate killing the publisher after sending an event; redeliver and verify consumer deduplication.
6. Record DB row counts, event IDs, and final business state as evidence—never rely solely on HTTP 200 responses.

### Lab D — Graceful Shutdown, HPA, and Pod Disruption

1. Deploy 3 replicas with startup/readiness/liveness probes and `terminationGracePeriodSeconds` per Section 10.
2. Send test requests taking 2–5 seconds to process and measure success rates across a rolling update.
3. Compare rollouts with and without `server.shutdown=graceful`, inspecting ALB/Service endpoints.
4. Trigger HPA via CPU load in a test namespace and monitor replica counts alongside RDS pool connections, not just CPU.
5. Test a voluntary Pod drain within PDB limits, then simulate an abrupt Pod kill and compare behaviors.

### Lab E — Tair Outage and Failover Contract

1. Define expected behavior during Tair unavailability for **session-based login**, cached product metadata, and rate limiters.
2. Inject short timeouts via a test proxy/fault injector; measure retries/backoff, cache misses, and 5xx rates.
3. Prove authenticated endpoints **do not fail open** as unauthenticated or elevated users when the session store drops.
4. Verify application reconnection when the Tair endpoint changes VIP during an authorized failover drill.
5. Document a triage runbook for Tair/TLS/VPC/eviction/DB fallback with SLO escalation thresholds.

### Lab F — Multi-Zone and Recovery Design

1. Diagram ACK node pools across zones, ALB, Tair, RDS/PolarDB, OSS, and MQ by failure domains.
2. Identify any **single-zone or single-instance** components and SPOFs.
3. Define separate RPO/RTO targets for orders, sessions, caches, and uploads, explaining why they differ.
4. Run an isolated RDS restore/PITR and OSS object version restore without touching production data.
5. Rehearse full user journeys post-recovery (login, create/read order, upload invoice, fulfill event) and measure actual RTO/RPO.

### Acceptance Checklist

- [ ] Identified request-local, cache, session, domain state, file, event, and secret data with an assigned source of truth for each.
- [ ] Zero sole copies of business state inside Pod-local `Map`s, local `HttpSession`, `/tmp`, or mutable tags.
- [ ] Sessions work seamlessly across distinct Pods with sticky sessions disabled; Pod kills do not break sessions outside policy.
- [ ] Carts/orders enforce DB constraints and idempotency; retries on another Pod never create duplicates.
- [ ] Outbox and consumer deduplication survive kills/retries across commits, publishes, and ACKs.
- [ ] Completed uploads reside in OSS; incomplete uploads have tracked state and cleanup without relying on Pod disks.
- [ ] ACK runs tested startup/readiness/liveness probes, graceful termination, rolling updates, zone spread, and PDBs.
- [ ] HPA accounts for Tair, DB connection pool, MQ, OSS, and node quota headroom rather than CPU alone.
- [ ] SLOs/metrics track API, stores, MQ, session errors, consistency, and cost.
- [ ] RAM/RBAC/KMS/TLS/tenant isolation enforced; no hardcoded secrets or logged session tokens.
- [ ] Chaos/game-day tests executed in staging for Pod replacement, Tair outage, and DB failover with runbooks and measured RPO/RTO.
- [ ] Lab resources cleaned up; artifacts/evidence contain only synthetic data and zero plaintext credentials.

## 19. Self-Check Questions

1. Does "stateless" mean the system has no database? Why or why not?
2. If carts live solely in a `static ConcurrentHashMap` per Pod, what breaks when ALB routes a request to a new Pod?
3. Why do ALB sticky sessions fail to preserve a session when the pinned Pod is deleted?
4. When using Spring Session Redis/Tair, what belongs in session vs. what belongs in RDS?
5. During a Tair failover, how must clients handle connection errors, and can absolute zero downtime be guaranteed?
6. Why should a checked-out cart never reside solely in a Redis cache with an uncontrolled eviction policy?
7. If HPA scales from 4 to 20 Pods with max 20 DB connections each, how does potential DB connection demand change?
8. Why can a request that committed an order to RDS with a lost response create a duplicate on client retry?
9. Do JVM `synchronized` and `ReentrantLock` prevent two Pods from creating duplicate orders? What protects business invariants?
10. Which failure gap does the transactional outbox close, and why must consumers still deduplicate?
11. If a Pod dies between a successful OSS PUT and the DB update, what reconciliation is required?
12. Why does OSS strong consistency not imply RDS and OSS share one atomic transaction?
13. With presigned URLs, can a user upload repeatedly to the same URL, and how do you mitigate overwrite risks?
14. Kubernetes `emptyDir` survives container restarts within the same Pod, yet when is it lost, and how does that affect temp files?
15. Do `maxUnavailable: 0` and a PDB automatically guarantee zero interrupted requests during a node failure?
16. Why should a liveness probe not restart Pods whenever RDS times out for a few seconds?
17. For WebSockets, what part is inherently connection-stateful and what state must be externalized for client resume?
18. Does using JWTs automatically enable instant revocation when an account is locked?
19. In multi-region DR, why is copying Docker images to region B insufficient for an order service?
20. How do you prove a stateless architecture works: checking `Ready` status or running chaos tests and checking business invariants?

## 20. References

The sources below were checked against official documentation as of **November 2026**; verify exact editions, regions, and SDK versions in practice:

1. [Alibaba Cloud ACK — Create a stateless Deployment](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-stateless-application-by-using-a-deployment) — replicas, stateless workloads, and deployment lifecycle.
2. [Alibaba Cloud ACK — Zero-downtime rolling deployments](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments) — readiness probes, graceful termination, and connection draining.
3. [Alibaba Cloud ALB — Configure session persistence](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-session-persistence-1) — stickiness, cookies, edition limits, and risks.
4. [Alibaba Cloud ALB — Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — balancing, target health, and sticky traffic distribution.
5. [Spring Session — Spring Boot with Redis](https://docs.spring.io/spring-session/reference/guides/boot-redis.html) — externalizing `HttpSession`, Redis repository, and cookies.
6. [Spring Boot — Spring Session](https://docs.spring.io/spring-boot/reference/web/spring-session.html) — starter and servlet session auto-configuration.
7. [Spring Session — Redis configurations](https://docs.spring.io/spring-session/reference/configuration/redis.html) — serialization, namespaces, and session expiration.
8. [Alibaba Cloud Tair — Standard master-replica architecture](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances) — HA, failover, and deployment modes.
9. [Alibaba Cloud Tair — View endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/view-endpoints) — connecting via DNS endpoint rather than IP/VIP.
10. [Alibaba Cloud RDS — High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition) — primary/secondary, failover, and connection impact.
11. [Alibaba Cloud RDS — HA and disaster recovery](https://www.alibabacloud.com/help/en/rds/product-overview/high-availability-and-disaster-recovery) — multi-zone, backup, PITR, and cross-region recovery.
12. [Alibaba Cloud OSS — Terms, atomicity and strong consistency](https://www.alibabacloud.com/help/en/oss/terms-2) — object consistency after PUT.
13. [Alibaba Cloud OSS — Upload using presigned URLs](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls) — direct uploads, signatures, and expiry.
14. [Alibaba Cloud OSS — Recover overwritten/deleted objects](https://www.alibabacloud.com/help/en/oss/can-i-recover-an-oss-object-after-the-object-is-deleted-or-overwritten) — versioning, lifecycle, and protection.
15. [Alibaba Cloud ACK — NAS volume overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/nas-volume-overview-2/) — shared filesystems, PVCs, and file access.
16. [Alibaba Cloud ApsaraMQ — Message duplicate delivery](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/getting-started/can-apsaramq-for-rocketmq-ensure-that-no-duplicate-messages-are-sent-to-consumers) — at-least-once delivery and idempotent consumption.
17. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling updates, Pod replacement, and rollouts.
18. [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — termination grace and container lifecycle.
19. [Kubernetes — Disruptions and PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — voluntary vs. involuntary disruptions.
20. [Kubernetes — EmptyDir volumes](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir) — temporary files and lifecycle.

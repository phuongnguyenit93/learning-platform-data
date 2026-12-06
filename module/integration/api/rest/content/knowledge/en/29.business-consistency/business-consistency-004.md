# Read-After-Write and Replica Lag

## 1. Write Succeeded, Yet an Immediate Read Returns Stale Data

A user creates an order, and the REST API returns **201 Created** with `Location: /v1/orders/o-42`. The browser immediately calls `GET /v1/orders/o-42` to display the details, only to receive **404 Not Found**. A few hundred milliseconds later, retrying the GET succeeds and shows the order. There is not necessarily any bug in the write transaction: the application may be **writing to the primary while reading from a read replica that has not yet applied the change**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as REST API
    participant P as Primary DB
    participant R as Read replica
    C->>A: POST /v1/orders
    A->>P: INSERT order o-42
    P-->>A: COMMIT succeeded
    A-->>C: 201 Created + Location
    Note over P,R: Asynchronous replication is lagging
    C->>A: GET /v1/orders/o-42
    A->>R: SELECT order o-42
    R-->>A: Row not present yet
    A-->>C: 404 (appears nonexistent)
    P-->>R: WAL/changes applied
    C->>A: GET /v1/orders/o-42
    A->>R: SELECT order o-42
    R-->>A: Order o-42 found
    A-->>C: 200 + fresh JSON
~~~

This lesson belongs to the **Business Consistency** chapter of the **INTEGRATION_API_REST** module: designing REST APIs around resources, URIs, HTTP methods/statuses, and data contracts; covering pagination, caching, idempotency, OpenAPI, authentication/authorization, error handling, and testing in Java/Spring or equivalent stacks. Here, the core problem is the **post-write visibility contract**, not merely query optimization.

By the end of this lesson, you will be able to explain why read replicas lag, distinguish read-your-writes from strong and eventual consistency, decide appropriately between reading the primary or waiting on a replica, design explicit HTTP contracts, implement safe Java/Spring routing, monitor replica lag, and test write-then-lagging-replica scenarios.

## 2. Three Concepts to Distinguish

### 2.1. Commit, Replication, and Visibility

In a primary–replica architecture using asynchronous replication:

1. **Primary commit:** changes have committed under the primary's durability and transaction guarantees.
2. **Replication delivery:** logs or changes are transmitted to the replica.
3. **Replica apply/visibility:** the replica applies the changes, making the new version visible to subsequent queries.

These three milestones do not necessarily happen together. Returning HTTP `201` after **primary commit** does not guarantee that **all replicas** have applied the change. If a failover or outage occurs, changes acknowledged by the primary but not yet replicated may also face loss or rollback risk depending on durability and failover configuration; never equate "primary acknowledged commit" with "durably replicated everywhere."

~~~text
t0 primary: order.status = CREATED, version = 1
t1 primary COMMIT UPDATE status = PAID, version = 2
t2 API returns 200 for PATCH
t3 replica SELECT -> CREATED, version = 1  (stale)
t4 replica replays commit -> PAID, version = 2
t5 replica SELECT -> PAID, version = 2
~~~

Lag depends on write load, network, disk I/O, replay speed, long transactions, topology, cross-region distance, and replica pauses. **Never design around an assumption like "replicas always lag by exactly 100 ms"**; latency distributions have long tails and shift drastically during incidents.

### 2.2. Relevant Consistency Models

| Model | Visibility Guarantee | Example |
|---|---|---|
| **Eventual consistency** | If writes stop and the system keeps running, replicas converge to the latest version | A GET right after PATCH may see old state |
| **Read-your-writes (RYW)** | Within a defined session/actor scope, an actor's reads after writing observe that write or a newer version | A user who just updated their address sees the new address |
| **Monotonic reads** | Within the same session, reads never step backward to an older version than already seen | After observing v7, never observe v6 again |
| **Causal consistency** | Operations are observed in causal dependency order; broader than RYW | User B sees replies to message A only after seeing A |
| **Linearizability** | Each operation appears to occur atomically at a single point between invocation and response, respecting real-time order | A read after a completed write on an object sees that write's effect, even across different clients |

**RYW is not linearizability:** reading from the primary in a single-primary setup covers many cases, yet leader switches/failovers, caches, other transactions, and external data stores determine end-to-end guarantees. **Nor does RYW mean "every client sees it immediately"**: it is normally a guarantee scoped to the session that performed the write.

### 2.3. "Read Latest" Can Mean Different Things

For order `o-42`, clients might need one of three contracts:

- **Right after POST:** observe *at least* the newly created order, avoiding false 404s from replica lag.
- **Right after PATCH:** observe *at least version 8* that the actor just wrote; if another user already updated to version 9, v9 is also acceptable.
- **Summary dashboard:** tolerate a few seconds of staleness to offload the primary, while clearly labeling freshness and avoiding real-time financial decisions on stale data.

Defining "latest" solely by server wall clock or `updatedAt` can fail: clocks drift across nodes, multiple updates happen within the same millisecond, and a read may inspect an old snapshot. **Monotonic versions, commit positions, or primary reads** are far more reliable when enforcing freshness.

## 3. Why Do Systems Use Read Replicas?

Replicas help **offload read traffic**, improve regional locality, serve reporting queries, and isolate heavy analytics from the primary. The trade-offs:

| Benefit | Cost |
|---|---|
| Scale high GET volumes | Introduces stale-read windows |
| Low-latency reads near users | Unpredictable cross-region replication lag |
| Reporting/search offloaded from primary | Freshness depends on apply pipeline |
| Failover capability depending on architecture | Requires verifying RPO/RTO, fencing, and risk of losing unreplicated commits |

A replica can **have received logs without applying them yet**; checking network latency or bytes received does not prove a `SELECT` will observe the new version. In PostgreSQL, signals like WAL receive/replay positions and `pg_last_xact_replay_timestamp()` provide visibility, yet a reported "lag = 0" does not guarantee every request sees a given commit or runs under a fresh snapshot. MySQL/GTID follows similar principles, with wait/applied semantics depending on engine and configuration.

Crucially, **replica lag differs from cache staleness**. A GET may still return old data due to a CDN, application cache, or client cache **even after the replica has caught up with the primary**. Account for every read tier, not only DB dashboards.

## 4. HTTP Contracts After POST, PUT, and PATCH

HTTP does not specify that `201 Created` or `204 No Content` forces every read replica to synchronize immediately. A REST API must **state its post-write read visibility** and give clients an appropriate way to retrieve fresh data.

### 4.1. Synchronous POST: Returning the Newly Written Representation

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: "6f0f4f80-8ac7-4aa7-b403-92aa914edce2"

{"productId":"sku-7","quantity":2}

HTTP/1.1 201 Created
Location: /v1/orders/o-42
Content-Type: application/json
ETag: "order-v1"
Cache-Control: no-store

{"id":"o-42","status":"CREATED","version":1}
~~~

The response body can be **assembled from data committed on the primary**, allowing the UI to render the new order without **issuing another GET immediately**. `Location` remains the canonical URI for later requests, though routing a GET on that URI to an arbitrary replica **still opens a false-404 window**. Returning the body saves a round-trip, **but does not automatically establish RYW** for subsequent GETs.

`Idempotency-Key` here is a server-enforced contract: if POST times out and retries with the same intent, the service prevents duplicate creation via ledger/transaction/unique constraints. RYW does not replace idempotency; they address two distinct risks: **writing twice** vs **reading a stale version**.

### 4.2. Successful PUT/PATCH: Body or Minimum Version

~~~http
PATCH /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <redacted>
If-Match: "order-v6"
Content-Type: application/merge-patch+json

{"deliveryNote":"Call before delivery"}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"
Cache-Control: no-store

{"id":"o-42","status":"CREATED","version":7,
 "deliveryNote":"Call before delivery"}
~~~

Alternatively, the API can return `204 No Content` with a contract-compliant validator and no body. **`If-Match`/`412 Precondition Failed` prevents lost updates**, yet **does not guarantee** the next GET via a replica sees v7. These are two independent axes: *write safety* and *read freshness*.

If the client receives `ETag: "order-v7"` from PATCH and then sends `If-None-Match: "order-v7"` to a replica still at v6, the replica may return **200 with v6**, causing the UI to regress. Conversely, if the client holds v6 and sends `If-None-Match: "order-v6"`, a v6 replica may return **304** even though the primary is at v7. **Conditional GETs must also route through a path satisfying the freshness contract**; `ETag` does not fix replica lag on its own.

### 4.3. 202 Accepted Is a Different Case

~~~http
POST /v1/reports HTTP/1.1
Content-Type: application/json

{"period":"2026-10"}

HTTP/1.1 202 Accepted
Location: /v1/operations/op-71
Retry-After: 3
Content-Type: application/json

{"id":"op-71","status":"QUEUED"}
~~~

With `202`, the server has only **accepted the request**, not promised completion. The client tracks the operation resource; do not interpret a 404 on the eventual result resource as replica lag while the job is still `QUEUED`. `SUCCEEDED` should only be exposed once the corresponding business effect has committed and has a suitable read path; if operation status lives in a separate store, design state transitions and reconciliation so you do not prematurely report "done."

### 4.4. When Is 404 "Does Not Exist" vs Merely "Not Yet Visible"?

A replica returning zero rows cannot distinguish **resource never created**, **resource deleted**, or **created but not yet replicated**. If an endpoint promises RYW, returning 404 from a replica to the caller that just created the resource is a **contract violation**, not a "valid" 404 caused by lag.

The API can:

- read from the primary for GETs requiring RYW;
- accept a consistency token or minimum version and wait or fall back;
- explicitly document eventual consistency on the endpoint, paired with a "syncing" UX state where needed.

Never turn every 404 into 202 or 503 arbitrarily: when **there is no reason to expect pending replication**, 404 still means the resource does not exist or is invisible per policy. In particular, a **neutral authorization 404** must never be distinguished with a "replica still syncing" message that leaks the existence of another tenant's order.

## 5. Five Read-After-Write Strategies

| Strategy | Advantage | Trade-off / When to Use |
|---|---|---|
| **Return DTO in write response** | No extra GET needed to render UI immediately | Subsequent GETs may still be stale; larger response payload |
| **Read primary for critical GETs** | Simple; read path aligns directly with primary commits | Adds load to primary; still requires failover/cache handling |
| **Short-lived session read affinity** | RYW for the writing user while keeping other reads on replicas | Must manage cross-instance session state, TTL, and identity |
| **Version/commit-position gating** | Waits until replica reaches required version | Adds latency/timeouts; requires secure tokens and accurate versioning |
| **Bounded wait + primary fallback** | Balances replica offload and freshness | Complexity/cost; fallback can spike primary load during lag incidents |

### 5.1. Primary Reads as the Safe Default for Sensitive Operations

Endpoints such as payment confirmation, fund transfers, inventory adjustments, or immediate post-checkout order status usually need **strong freshness**. Reading the primary under the right transaction/snapshot is easier to operate than a complex version-token system.

Do not assume that because GET is HTTP-"safe," every GET can read from a replica. **HTTP safe/idempotent describes method semantics**, not backend consistency. Likewise, do not confuse Spring's `@Transactional(readOnly=true)` with "routes to replica": that annotation **does not automatically select datasources**.

### 5.2. Sticky Reads After Write per Actor/Session

After actor A writes an order, the system can set a **"read primary until"** timestamp in server-side session state or a signed, TTL-bounded context. Actor A's GETs to related resources route to the primary for that window; actor B can still read replicas if the contract allows.

**Never treat a fixed duration as an absolute guarantee**: a replica can lag longer than the TTL. To guarantee RYW beyond a heuristic window, store and check the **observed version** rather than merely waiting 2 seconds. Load-balancer sticky sessions bind to an **application instance**, not automatically to the primary database; routing logic must be explicitly implemented.

### 5.3. Consistency Token or Minimum Version

The server can return a **signed opaque token** bound to `actor/tenant/resource/version/expiry`, which the client sends back on GET. The service serves from a replica only if the replica holds a version **greater than or equal to** the minimum version. Validate the token before trusting it—never let clients pass raw `version=999999` to force unlimited primary load.

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/o-42
Content-Type: application/json
X-Read-After-Write: <opaque-signed-consistency-token>

{"id":"o-42","status":"CREATED","version":1}

GET /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <redacted>
X-Read-After-Write: <same-opaque-token>
~~~

**`X-Read-After-Write` is an illustrative custom header, not a standard HTTP header.** If implemented, document it in OpenAPI, cap its length, account for strong-read quotas/costs, and verify the token matches the current actor and resource. A read token **is not an access credential**: object-level authorization remains mandatory. For caches, consider `no-store` or safe cache keys/`Vary` by consistency mode; proxies will not understand this header automatically.

Per-resource monotonic version tokens work only if **every write increments version properly** and reads can inspect it. On **DELETE**, the row disappears so version cannot be read from the row: use tombstones/high-watermarks or route deletes/checks to the primary so a lagging replica does not resurrect deleted rows. Across multiple related resources, a single order's version **does not prove** aggregates or search indices are updated; use dataset/pipeline checkpoints or document stale views explicitly.

### 5.4. Bounded Wait on Replica Then Fallback

~~~text
GET resource with minimumVersion=7
  -> authenticate + authorize actor/tenant
  -> read replica (scoped query)
  -> if version >= 7: return DTO
  -> if version < 7 or absent: brief bounded wait/re-read
  -> if deadline expires: read primary to guarantee RYW, or return clear error
  -> if primary also cannot guarantee: do not return stale data as "fresh"
~~~

**Never wait unbounded on an HTTP worker or event loop**: enforce deadlines, poll caps, jitter, concurrency limits on waiting requests, and protection against retry storms. If every request immediately falls back to the primary during peak hours, replicas stop offloading traffic; track fallback rates and tune policy. For expensive queries, returning 503 + `Retry-After` is valid **when permitted by contract and freshness cannot be met**, instead of falsely returning 200 with stale data.

### 5.5. Waiting on Database Commit Position

Instead of business versions, infrastructure can use **committed log positions** (such as PostgreSQL WAL LSN or MySQL GTID) to prove a replica has replayed far enough. Capture the position **bound directly to commit**: reading an LSN *inside* an open transaction and treating it as a commit token is wrong because the transaction has not committed yet. Reading an LSN on the primary **after commit returns** can serve as a *conservative upper bound* (potentially waiting longer than necessary), rather than the order's exact LSN.

Database wait mechanisms vary with replication mode, timelines/failovers, topology, and timeouts. If a replica is promoted after an incident, **old position tokens may no longer compare cleanly on the new timeline**. Do not build log-position gating solely from `pg_last_wal_replay_lsn()` strings while ignoring transaction boundaries and failovers.

## 6. Choosing Freshness Contracts by Business Need, Not "GET Is Lightweight"

| Use Case | Minimum Appropriate Contract | Recommended Read Path |
|---|---|---|
| Showing order details to the creating user right after POST | **RYW**: sees committed order | DTO directly in 201; detail GET via primary or version gate |
| After updating shipping address | **RYW/monotonic** for actor | PATCH returns DTO/version; GET never returns below that version |
| Checking state before charging or shipping | **Strong/current authoritative state** at execution transaction | Check on primary/state owner with proper locking/versioning |
| Multi-year history listing | Can be **eventual** with documented lag | Read replica + consistent pagination |
| Analytics dashboard | Typically accepts bounded staleness | Replica/read model, expose `dataAsOf` or watermark |
| Checking permissions or revoked tokens | Requires **strict** freshness policy | Never rely solely on lagging replicas or stale auth caches |
| Search index / eventual projection | May lag independently of DB replicas | Dedicated checkpoint + "updating" UX |

**How to decide:** first ask what goes wrong if stale data is read. For a low-stakes dashboard, lower latency may be worth the trade-off. If stale reads cause double charges, duplicate shipments, or allow revoked users to view data, choose the authoritative path and enforce transaction boundaries. Do not turn a **write-safety problem** into "poll reads a few times until it looks fresh."

### 6.1. Freshness Is a Property of the Response, Not Just the DB

A system may declare an SLO like "99.9% of list GETs observe commits within 2 seconds," yet **a statistical SLO is not an absolute RYW guarantee**. When publishing bounded staleness, specify how it is measured, the time window, behavior when exceeded, and failover exceptions. Never claim "strongly consistent" in OpenAPI merely because replicas usually lag very little.

A `dataAsOf` or `replicaCheckpoint` field helps for reporting, but **last replay timestamp does not prove a snapshot contains all changes for a resource** when reading across multiple sources or caches. When the requirement is specifically "I just wrote v8," enforce a v8 floor or read the primary.

### 6.2. UI and Clients Need Clear Behavior

After `201`, clients should consume the returned representation when present and navigate to `Location` as needed, rather than immediately treating a 404 from an eventual read path as "creation failed." On documented eventual-consistency endpoints, display a **syncing** indicator and refresh with bounded backoff; never poll every 10 ms or retry forever. If the server promises RYW and returns a false 404, that is a server/API contract bug to fix **in the read path**, not paper over with a client spinner.

If a POST times out with an unknown commit outcome, clients reconcile via **Idempotency-Key** or operation ID—never by retrying with a fresh key. A read replica not yet showing the record **is not proof that the write transaction failed**.

## 7. Spring Boot: Explicitly Separating the Command Path and Two Read Paths

Example using **Java 17+, Spring Boot 3.x, Spring MVC, and Spring Data/JDBC or JPA behind adapters**. The application configures two datasources externally: `primary` and `readReplica`. Never rely on guessing routing from annotations.

### 7.1. Explicitly Named Ports

~~~java
record CreateOrderRequest(
    @NotBlank String productId,
    @Min(1) @Max(100) int quantity) {}
record OrderView(UUID id, String status, long version) {}
record Actor(UUID tenantId, UUID customerId) {}

interface OrderCommandPort {
    // Writes to primary inside the proper transaction.
    OrderView insert(Actor actor, CreateOrderRequest request);
}

interface OrderReadPort {
    // All queries are scoped to tenant/customer from a trusted Actor.
    Optional<OrderView> findVisible(Actor actor, UUID id);
    List<OrderView> listVisible(Actor actor, int limit);
}
~~~

To avoid injecting the same bean into both roles, adapter classes can use `@Qualifier("primaryOrderReader")` and `@Qualifier("replicaOrderReader")` or distinct interface types. Both adapters must **genuinely target their respective datasources**; `@Transactional(readOnly=true)` does not split primary/replica traffic on its own. With JPA, configure matching EntityManagers and transaction managers per datasource; with JDBC, explicit `JdbcTemplate` instances per datasource are even clearer.

### 7.2. Write to Primary, Return Committed DTO

~~~java
@Service
class OrderCommandService {
    private final OrderCommandPort primaryWriter;

    OrderCommandService(OrderCommandPort primaryWriter) {
        this.primaryWriter = primaryWriter;
    }

    @Transactional(transactionManager = "primaryTransactionManager")
    public OrderView create(Actor actor, CreateOrderRequest body) {
        if (body.quantity() < 1 || body.quantity() > 100) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        return primaryWriter.insert(actor, body);
    }
}
~~~

When the controller calls the service through the Spring transactional proxy, the transaction **commits before the service call returns to the controller** (if commit succeeds). If commit fails, `201` must not be sent. `OrderCommandPort.insert` must participate in the **same primary transaction manager/connection**; writing through a separate connection breaks atomicity. Build the response DTO from data persisted in that transaction rather than issuing a new GET to a replica before returning.

### 7.3. Detail GET via Primary, List GET via Replica

~~~java
@Service
class OrderQueryService {
    private final OrderReadPort primaryReader;
    private final OrderReadPort replicaReader;

    OrderQueryService(
            @Qualifier("primaryOrderReader") OrderReadPort primaryReader,
            @Qualifier("replicaOrderReader") OrderReadPort replicaReader) {
        this.primaryReader = primaryReader;
        this.replicaReader = replicaReader;
    }

    public OrderView getFresh(Actor actor, UUID id) {
        return primaryReader.findVisible(actor, id)
            .orElseThrow(ResourceNotVisibleException::new);
    }

    public List<OrderView> listEventually(Actor actor, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }
        return replicaReader.listVisible(actor, limit);
    }
}
~~~

In this example, detail `GET` is **authoritative** so a user who just created an order sees it; collection `GET` is **eventual** for high read throughput. That is a **contract choice specific to the sample API**; if the UI requires newly created orders to **appear immediately in the collection**, route the list query through the primary as well, apply a collection-level consistency floor, or surface a syncing state. Never promise RYW on a collection while unconditionally reading a replica.

### 7.4. HTTP Controller Does Not "Sync" via Sleep

~~~java
@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderCommandService commands;
    private final OrderQueryService queries;
    private final ActorFactory actors;

    OrderController(OrderCommandService commands,
                    OrderQueryService queries, ActorFactory actors) {
        this.commands = commands;
        this.queries = queries;
        this.actors = actors;
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @AuthenticationPrincipal Jwt jwt,
            @Valid @RequestBody CreateOrderRequest input) {
        Actor actor = actors.fromVerifiedJwt(jwt);
        OrderView created = commands.create(actor, input);
        URI uri = URI.create("/v1/orders/" + created.id());
        return ResponseEntity.created(uri)
            .cacheControl(CacheControl.noStore())
            .body(created);
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @AuthenticationPrincipal Jwt jwt, @PathVariable UUID id) {
        Actor actor = actors.fromVerifiedJwt(jwt);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(queries.getFresh(actor, id));
    }
}
~~~

This snippet is an **integration skeleton**, requiring Spring Web/Security/Jakarta Validation imports and implementations of `ActorFactory`, `ResourceNotVisibleException`, and adapters. `@Valid` validates constraints only if DTO fields carry annotations and Bean Validation is active; the demo also validates quantity in the service. `ActorFactory` must extract tenant/customer only after JWT signature, issuer, audience, expiry, and membership are verified; **never trust `tenantId` from query parameters or bodies**. The `POST` route needs scope authorization, idempotency if supported by contract, and business checks inside the transaction.

**Never call `Thread.sleep(500)` after POST to "wait for the replica"**: it gives no guarantee, blocks worker threads, and inflates latency. This code does not rely on auto-routing read-only transactions to replicas; choosing a reader is explicit via dependency injection. Strong GETs increase primary load, so plan capacity and rate limits accordingly.

## 8. When Replicas Are Needed Without Serving Older Versions

High-scale applications can avoid sending **every GET** to the primary by carrying a server-verified *minimum version*. The service below focuses on **read-source selection logic**, omitting token signing/verification details:

~~~java
// Created only after verifying token signature, expiry, and scope.
record VerifiedReadFloor(
    UUID tenantId, UUID orderId, long minVersion) {}

class VersionAwareOrderReader {
    private final OrderReadPort primary;
    private final OrderReadPort replica;

    VersionAwareOrderReader(OrderReadPort primary, OrderReadPort replica) {
        this.primary = primary;
        this.replica = replica;
    }

    OrderView readAtLeast(Actor actor, UUID id, VerifiedReadFloor floor) {
        if (!floor.tenantId().equals(actor.tenantId())
                || !floor.orderId().equals(id)
                || floor.minVersion() < 1) {
            throw new AccessDeniedException("Invalid consistency scope");
        }

        Optional<OrderView> candidate = replica.findVisible(actor, id);
        if (candidate.isPresent()
                && candidate.get().version() >= floor.minVersion()) {
            return candidate.get();
        }

        // Replica absent/stale; primary query remains scoped.
        OrderView fresh = primary.findVisible(actor, id)
            .orElseThrow(ResourceNotVisibleException::new);
        if (fresh.version() < floor.minVersion()) {
            throw new ConsistencyUnavailableException();
        }
        return fresh;
    }
}
~~~

`AccessDeniedException`, `ConsistencyUnavailableException`, and `ResourceNotVisibleException` must map to appropriate HTTP statuses. `floor` must come from a **server-key-verified**, expiring token—never allow clients to supply huge arbitrary versions as a DoS vector against the primary. If scope also depends on customer/subject, check **actor identity and read permissions** as well; checking only `tenantId` as shown is insufficient when multiple customers share a tenant. `OrderReadPort.findVisible` always enforces authorization predicates on both primary and replica.

**Limitations of this approach:**

- It guarantees **never returning older than the minimum version** provided versions increase monotonically and the current primary preserves commits.
- It **does not guarantee** fresh replica reads for requests **without a floor**, nor does it make `/orders/search` projections strongly consistent.
- If an order was deleted, tombstones, deletion versions, or primary reads are required so a replica does not resurrect stale rows.
- If the primary after a failover has a version lower than the floor, **never silently return the older version**; trigger an error/reconciliation policy rather than pretending RYW was satisfied.

### 8.1. Bounded Wait on Replicas Needs Resource Caps

Instead of immediate fallback, you can poll the replica up to a short deadline. However, every waiting request holds resources; 1,000 requests waiting 2 seconds can self-inflict an outage during replica lag. Enforce **concurrency caps, end-to-end timeouts, jittered retries, metrics**, and an expiration policy. With Spring MVC/JDBC, synchronous waits occupy servlet threads; WebFlux/R2DBC can use non-blocking delays, yet still require subscription limits.

## 9. Transaction Isolation, Caches, and Multi-Region: Bypass Paths That Break RYW

### 9.1. An Older Read Transaction Can Keep Seeing an Old Snapshot

Even after a replica applies a commit, a read transaction running under a **previously opened repeatable-read snapshot** can still observe stale state depending on the database engine. "Waiting for WAL replay to catch up" does not refresh an already-open transaction's snapshot. Start a **fresh query/transaction** after reaching the checkpoint; do not hold long-lived transactions or EntityManagers expecting them to refresh automatically.

In Spring, `@Transactional(readOnly=true)` is mainly a **hint/transaction mode**, not a freshness guarantee; a read transaction bound to a replica can pin all subsequent repository calls inside it to that same datasource/snapshot. Any routing based on `TransactionSynchronizationManager.isCurrentTransactionReadOnly()` must carefully audit connection acquisition ordering and proxy/self-invocation; the examples above inject explicit adapters to eliminate ambiguity.

### 9.2. CDNs and Application Caches Can Break the Contract

~~~http
GET /v1/orders/o-42 HTTP/1.1
If-None-Match: "order-v6"
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
ETag: "order-v7"
Cache-Control: private, no-store
Content-Type: application/json

{"id":"o-42","status":"PAID","version":7}
~~~

Even a GET routed to the primary can return stale data if a gateway, Redis cache, application cache, or browser serves a stale entry. Sensitive order data typically uses `Cache-Control: no-store`. If caching is needed for scale, keys must include tenant/actor or visibility policy, representation version, and appropriate `Vary` headers; invalidate on write and test RYW on both **cache hits and misses**.

A `304 Not Modified` returned by a cache or stale replica against ETag v6 causes false "no change" observations when the primary is already at v7; evaluate freshness before honoring conditional requests. **Never use `ETag` as an authentication token or leak sensitive internal versions** when disallowed by policy.

### 9.3. Authorization Can Lag Behind the Record Itself

A user's access was just revoked, yet a read replica still holds stale ACL or tenant-membership rows: a query scoped against **stale permissions** can still return data. Thus, "tenant-scoped queries" are necessary but insufficient when the **authorization source** is also eventual. For sensitive actions, check authorization against a sufficiently fresh source with appropriate token TTL/revocation policies, and re-verify permissions at execution time. Never accept a caller-supplied `X-Tenant-Id` to select the primary or widen scope.

### 9.4. Failover and Cross-Region Topologies Redefine Guarantees

If primary A acknowledged a write, then failed over to replica B before B received the commit, applications can see commits "disappear" depending on replication and failover settings. Never use an old RYW token to pretend data is guaranteed present on B: publish an explicit RPO, enforce promotion fencing, use events/reconciliation, and detect divergence. **Synchronous replication reduces one class of data loss**, at the cost of latency and availability, while still requiring careful query and cache design.

If an actor writes in region X and reads in region Y, session affinity to an **application region** does not guarantee region Y's data replica has caught up. Policies can route RYW reads back to the leader region, wait for checkpoints, or enforce signed minimum versions. Set timeouts and circuit breakers to prevent cascading failures when the leader region is unreachable.

## 10. Observing Replica Lag and Contract Violation Rates

Measuring DB replication lag alone is not enough to prove API RYW. An **operational dashboard** should combine:

| Signal | Meaning | Caution |
|---|---|---|
| WAL/GTID receive/replay position, apply delay | Where the replica stands relative to the primary | Does not always measure per-resource freshness directly |
| `replica_read_stale_total` | Replica reads returning a version below the floor | Requires observable floors/versions |
| `ryw_fallback_primary_total` | Fallbacks from replica to primary | Spikes indicate replica lag or overly strict policies |
| `ryw_wait_duration` p50/p95/p99 | Wait time for replica to reach checkpoint | Watch tail latency, timeouts, and concurrency |
| `read_source` primary/replica/cache | Load distribution and where staleness originates | Label by route template, never user IDs or tokens |
| `post_then_get_not_found` | Rate of correlated 404s right after successful creation | Distinguish genuine visibility 404s from lag-induced false 404s |
| Primary CPU/I/O/connections, replica replay lag | Fallback cost and query load | Prevent fallback storms from overloading the primary |

Metrics and logs must never contain JWTs, raw consistency tokens, customer addresses, or Redis keys with PII. Use **route templates**, outcome categories, allowed region/replica IDs, and correlation IDs. In distributed traces, record spans such as `write_commit` → `read_source` → `freshness_floor_met` without serializing whole orders into span attributes.

Alert on **user-facing SLOs**: e.g., strong GETs missing minimum versions after deadlines, fallback ratios, or false 404 rates within a session; DB lag metrics are **leading indicators**, not substitutes for external API testing. When lag spikes, temporarily route critical endpoints to the primary and shed export/reporting load per capacity plans.

## 11. Testing: Simulating Lagging Replicas and Verifying Real Responses

### 11.1. Scenario Matrix

| Case | Condition | Expected Behavior |
|---|---|---|
| C01 | POST creates order, primary commits | **201 + Location + DTO** accurate; response path does not read replica |
| C02 | Replica lacks order, critical GET detail | **200 from primary**, no false 404 |
| C03 | Replica at v6, primary at v7, floor v7 | Must not return v6; primary fallback or wait until v7 |
| C04 | Replica at v8, floor v7 | May return v8 if visibility/policy allows |
| C05 | No floor, eventual list GET | New order may be absent if contract allows |
| C06 | `If-None-Match: "order-v6"`, primary v7 | Must not return false 304 from v6 replica on RYW path |
| C07 | Tenant B floor/token sent for Tenant A order | Rejected / 404 per policy; Tenant A row never exposed |
| C08 | User permissions revoked, replica ACL stale | Must not return data when contract requires revocation freshness |
| C09 | Replica fails to catch up before deadline | Proper fallback or error; worker never hangs indefinitely |
| C10 | Failover leaves new primary below floor | Must not claim RYW succeeded; alert/reconcile |
| C11 | Order DELETEd, replica still holds old row | Must not "resurrect" on strong read path |
| C12 | Cache holds v6 ETag/DTO after v7 PATCH | Cache bypassed/invalidated/validated per contract |
| C13 | POST loses response and retries | Idempotency prevents duplicate order; does not infer failure from 404 replica |
| C14 | Surge of strong reads during replica lag | Bounded fallback; primary protected from storm |

### 11.2. JUnit/Mockito: Proving Correct Read Source Selection

~~~java
@ExtendWith(MockitoExtension.class)
class OrderConsistencyTest {
    @Mock OrderReadPort primary;
    @Mock OrderReadPort replica;

    @Test
    void getFreshUsesPrimaryEvenWhenReplicaIsBehind() {
        var actor = new Actor(UUID.randomUUID(), UUID.randomUUID());
        UUID id = UUID.randomUUID();
        var expected = new OrderView(id, "PAID", 7);
        when(primary.findVisible(actor, id))
            .thenReturn(Optional.of(expected));

        var queries = new OrderQueryService(primary, replica);
        assertEquals(expected, queries.getFresh(actor, id));
        verify(primary).findVisible(actor, id);
        verifyNoInteractions(replica);
    }

    @Test
    void versionFloorRejectsStaleReplicaAndFallsBack() {
        var actor = new Actor(UUID.randomUUID(), UUID.randomUUID());
        UUID id = UUID.randomUUID();
        var old = new OrderView(id, "CREATED", 6);
        var current = new OrderView(id, "PAID", 7);
        when(replica.findVisible(actor, id)).thenReturn(Optional.of(old));
        when(primary.findVisible(actor, id)).thenReturn(Optional.of(current));

        var reader = new VersionAwareOrderReader(primary, replica);
        var floor = new VerifiedReadFloor(actor.tenantId(), id, 7);
        assertEquals(current, reader.readAtLeast(actor, id, floor));
        verify(replica).findVisible(actor, id);
        verify(primary).findVisible(actor, id);
    }
}
~~~

This requires JUnit 5/Mockito imports and the illustrative types from Sections 7–8. `VerifiedReadFloor` in the unit test is an **assumed pre-verified value**; test signature, expiry, and actor-scope verification separately in token-verifier tests. Never accept raw client-supplied floors in production.

### 11.3. HTTP Integration Tests Matter More Than Routing Unit Tests

With Spring MVC, `MockMvc` tests should assert that POST returns `201`/`Location`/DTO and a detail GET **by the same actor** returns the committed version even when a stubbed replica returns empty. Combine `@SpringBootTest`, `@AutoConfigureMockMvc`, `@MockitoBean` at the proper boundary, and Spring Security Test `jwt()` for contract tests. **`jwt()` only mocks the principal**—it does not verify signature, issuer, or audience checks in resource-server integration tests.

With a real database, use a primary–replica setup capable of **controlled replay pauses** (e.g., container infrastructure or engine-appropriate network fault injection), commit a write, execute the HTTP read immediately, and then let the replica catch up. Test failover, replica outages, stale snapshots, cache hits, and DELETE operations as well. Never simulate replica lag with `Thread.sleep(200)` and treat the test as deterministic: use synchronization/checkpoints with timeouts and assert **observed versions**.

### 11.4. Proving Consistency Never Masks Security Violations

Create an order for Tenant A; have Tenant B request the same ID while the primary has the order and the replica does not. Tenant B **must not** receive "replica waiting for order A" or `409` revealing A's state. Assert a neutral `404` with no body, header, or ETag differences usable for probing. Simultaneously verify User A can read the newly written order. Primary queries **must stay scoped**; never allow a consistency token to substitute for authorization.

## 12. Applied Exercise and Checklist

**Scenario:** A checkout system runs its primary in region A and a replica in region B. `POST /v1/orders` commits successfully and returns `201 Location`; a mobile app in region B then calls `GET /v1/orders/{id}` and sees 404 for 800 ms. Some users retry POST assuming the order was not created, producing duplicates.

**Tasks:** Identify possible causes, choose an RYW contract for detail GETs, handle POST retries, and design tests and metrics to verify the fix.

**Reference Solution:**

1. Separate primary commit, replica replay, and caching; measure lag and correlation rather than blaming the replica before checking routers, transactions, and caches.
2. Return DTO/id/version in `201`; route **critical detail GETs to the primary** or use version gating with signed tokens, bounded wait, and primary fallback. If collection GETs remain eventual, document that explicitly and show a pending UX state.
3. Have POST enforce scoped `Idempotency-Key` with durable outcomes; retry with the **same key** for the same intent rather than relying on replica GETs to decide whether to re-create.
4. Test with an intentionally delayed replica: the creating actor's detail GET returns 200 with the committed version while other tenants receive a neutral 404; test duplicate POSTs, v6/v7 ETags, and timeouts/failover.
5. Track p95/p99 lag, fallback ratio, 404-after-201 rates, primary load, and RYW compliance; protect against fallback storms.

**Advanced Question:** PATCH returns `204` with ETag v8; the client immediately runs GET against a replica and receives body v7. If `If-Match` was used properly, did the system solve lost updates? **It may have prevented lost updates on write**, yet **it still violates RYW** if the client was promised visibility of v8. Fix read routing/freshness; adding `If-None-Match` alone is not enough.

**Pre-Production Checklist:**

- [ ] Specify explicitly which endpoints are **eventual** and which promise RYW/strong reads; never equate HTTP 201 with replica catch-up.
- [ ] Return DTO/`Location`/version after writes, paired with a matching subsequent GET contract.
- [ ] Never infer datasource routing from `@Transactional(readOnly=true)`; explicitly configure and test primary vs replica readers.
- [ ] If using floor tokens: sign them, set TTLs, scope to actor/tenant/resource, enforce minimum version, and handle DELETE/failover.
- [ ] Replica waits enforce deadlines, concurrency caps, and fallback/error policies—no fixed sleeps.
- [ ] ETags/304s, application caches, CDNs, sessions, and permission sources never break RYW or tenant isolation.
- [ ] Writes execute in proper transactions with idempotency/reconciliation for POST timeouts; preconditions guard against lost updates.
- [ ] Test real lag, stale 404/200/304 responses, authorization, caches, failover, and cross-region flows; expose SLO metrics.

**Further Reading:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), [PostgreSQL — Monitoring Streaming Replication](https://www.postgresql.org/docs/current/monitoring-stats.html), [PostgreSQL — Warm Standby](https://www.postgresql.org/docs/current/warm-standby.html), [Spring — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html), [Spring — Testing](https://docs.spring.io/spring-framework/reference/testing.html).

**Conclusion:** Read replicas help scale reads, yet **primary commit time and replica visibility time are two distinct milestones**. A trustworthy REST API declares its freshness contract, routes to the primary or uses version-aware reads when RYW is required, keeps HTTP/ETag/cache behavior aligned with that promise, and tests both replica lag and multi-tenant security. Stale reads cannot be fixed merely by "retrying a couple of times" while ignoring the data path and business invariants.

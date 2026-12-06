# Readiness Checks, Reconnection, and Recovery After Outages

A Java application connecting successfully to MongoDB, Redis, Cassandra, or Neo4j at startup **does not guarantee** it can always serve requests. Networks can drop for seconds, serving nodes can change roles, pooled connections can expire, credentials can rotate, or a write can execute while its response is lost. Checking connectivity once and assuming it lasts forever leads to cascading errors, duplicate processing, or inability to recover after brief outages.

Within the **Connection and Configuration** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, this lesson builds a practical approach for Java services accessing document, key-value, wide-column, and graph databases: separating **readiness** from **liveness**, selecting **reconnection** mechanics, and restoring **business state correctness** after disruptions. Techniques are illustrated across MongoDB, Redis, Cassandra, and Neo4j, noting pooling, timeouts, consistency, transactions, indexing, scaling, and error handling.

## 1. Three Questions That Must Stay Separate

| Question | Concept | Meaning for a Java Service |
| --- | --- | --- |
| Is the process still alive and capable of self-recovery? | **Liveness** | Decides whether to restart the process because the process itself is deadlocked or unrecoverably broken. |
| Is the application currently eligible to receive **new requests**? | **Readiness** | Decides whether to place the instance into the traffic pool; based on **critical** dependencies and internal state. |
| Has the application passed a slow startup phase to begin normal liveness/readiness checks? | **Startup** | Gives initial configuration and connections time to finish without premature restarts. |

For example, a learning service must read progress from MongoDB to serve `GET /progress`. If MongoDB is completely unavailable, that API's **readiness** may fail. Yet the Java process is still alive and able to reconnect automatically; turning a MongoDB outage into a **liveness failure** forces the orchestrator into restart loops without fixing the network issue.

Conversely, if Redis is strictly a cache and the service can still query the authoritative store, losing Redis is typically a **degraded** state rather than blocking the entire app from taking traffic. If an API fetching recommendations from Neo4j is optional, it can return empty results or a "recommendations temporarily unavailable" status per product contract while login and lesson study keep working normally.

### 1.1. Explicitly Define Which Dependencies Are Critical

| Dependency | Example Role | During an Outage |
| --- | --- | --- |
| MongoDB storing confirmed progress | **Authoritative source of truth** for lesson completion | If business correctness cannot be guaranteed, reject corresponding writes or return a recoverable error. |
| Redis profile cache | Accelerates reads; data can be rebuilt from source of truth | Cache miss/fallback while rate-limiting load pushed to the source of truth. |
| Cassandra storing activity logs | Partitioned time-series read/write path | Evaluate whether activity logging must finish before returning success; with a durable queue, it may be deferred briefly. |
| Neo4j serving connection suggestions | Isolated graph queries | Recommendations can degrade gracefully, yet never rely on stale recommendation data for authorization checks. |

**Readiness is not a uniform constant across all services.** A single process hosting multiple APIs can evaluate readiness by required capabilities; if the orchestrator supports only one readiness endpoint per process, define deployment boundaries and a unified degradation policy.

## 2. What Should a Readiness Check Actually Test?

A good check must be **lightweight, strictly time-bounded, free of side effects**, and close to the capability the app requires. It must also distinguish what a signal proves from what **remains unproven**.

| Level | Example | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| Client object exists | `client != null` or `connection.isOpen()` | Java-side object was constructed or not yet closed | Server actually accepts commands, network path is healthy |
| Network/driver probe | `ping` command, lightweight read query, `verifyConnectivity()` | At least one eligible connection path handled the probe right then | Every shard/replica is healthy, or writes will succeed |
| Business-scoped probe | Read one sample record or small query using active permissions | The specific access path works | Absence of contention, load capacity, or consistency for all requests |
| Composite check | Critical dependencies + process overload status | The instance can accept the defined request class | No fault will happen immediately after the probe |

Never run a real mutating write transaction inside a health endpoint every few seconds: the probe can leave stray data, add load, emit events, or require cleanup on partial failures. When verifying **write capability** is necessary, use a separate low-cost, controlled strategy (e.g., synthetic checks with fixed keys in appropriate environments) rather than claiming `ping` guarantees writes.

### 2.1. Probe Examples Across the Java Drivers

The snippets below assume clients and connections are already initialized with authentication, TLS, timeouts, and lifecycle management elsewhere. They illustrate **probe commands**, not a complete health endpoint:

```java
// MongoDB Java Sync Driver: lightweight command via selected driver/topology.
MongoDatabase mongoDatabase = mongoClient.getDatabase("learning");
mongoDatabase.runCommand(new org.bson.Document("ping", 1));

// Redis Lettuce: verify command responsiveness over current connection.
String pong = redisConnection.sync().ping();
boolean redisResponded = "PONG".equals(pong);

// Apache Cassandra Java Driver 4.x: lightweight query on system.local.
Row row = cqlSession.execute(
    SimpleStatement.newInstance("SELECT release_version FROM system.local")
).one();
boolean cassandraResponded = row != null;

// Neo4j Java Driver: verify connectivity via driver.
neo4jDriver.verifyConnectivity();
```

**Usage prerequisites:** `mongoClient` is `com.mongodb.client.MongoClient`, `redisConnection` is an appropriate Lettuce connection, `cqlSession` is `com.datastax.oss.driver.api.core.CqlSession`, `SimpleStatement` is the 4.x driver CQL class, and `neo4jDriver` is `org.neo4j.driver.Driver`. Any call can throw exceptions; the health layer translates exceptions into `DOWN` status with safe metadata rather than letting exceptions crash the health request.

Technology-specific caveats:

- **MongoDB:** `ping` proves one server-selected path responded; it does not guarantee connectivity to a primary for writes or durability under a specific `writeConcern`.
- **Redis:** `isOpen()` reflects only client-side object/socket state; `PING` is more practical, yet still does not prove replicas are synced, cached entries still exist, or multi-key Redis Cluster operations work.
- **Cassandra:** succeeding on `system.local` only proves one request was served. It does not guarantee enough replicas exist for the business consistency level. Never run this query on every HTTP request.
- **Neo4j:** `verifyConnectivity()` shows the driver could reach an eligible endpoint at that instant. It does not replace checking access permissions or specific Cypher patterns on the active database.

If a service runs hundreds of instances, probing every second per instance can generate significant self-inflicted load. Set sensible check intervals, timeouts, and transition thresholds; avoid heavy probes, supplement with driver metrics, and ensure probes do not contend heavily with live traffic.

### 2.2. Health Endpoints and Traffic Orchestration

A common convention in orchestrated systems is:

```text
GET /health/live   -> UP when the process is healthy and capable of self-recovery
GET /health/ready  -> UP when the instance is eligible to serve critical flows
GET /health/start  -> UP once initial startup phase completes
```

With Spring Boot Actuator, liveness/readiness can map to health groups; including each database indicator in the **readiness group** is an explicit configuration decision, rather than assuming everything belongs there automatically. Applications outside Kubernetes can still follow this same classification model.

During brief dependency blips, readiness can flap continuously. Configure appropriate check intervals and failure/success thresholds in the orchestrator; avoid restart loops simply because a database is failing over. However, **never fake readiness as `UP`** when critical requests are guaranteed to fail.

## 3. Managing Client Lifecycles, Connection Pools, and Timeouts

Modern NoSQL drivers manage connections, topology, and internal retries. The application layer should **reuse long-lived client objects**, letting drivers manage pooling and closing resources cleanly at process exit.

| Technology | Object Typically Reused | Things to Watch Out For |
| --- | --- | --- |
| MongoDB | `MongoClient` | Includes pools and topology monitoring; never create a new client per request. |
| Redis with Lettuce | `RedisClient`/`RedisClusterClient` and managed connections | Stateful connections vary in concurrency rules by command type; avoid blindly sharing connections carrying transactions or custom state. |
| Cassandra | `CqlSession` | Driver manages per-node connections and topology discovery; reuse the session instead of creating one per query. |
| Neo4j | `Driver` | Driver manages the pool; open short-lived `Session` per task and close afterward; never share sessions across threads. |

Timeouts serve distinct purposes:

| Timeout / Limit Category | When It Takes Effect | When Misconfigured |
| --- | --- | --- |
| **Connect / handshake timeout** | Establishing initial TCP/TLS/auth | Too long stalls startup or reconnects; too short triggers false failures on slow networks. |
| **Server selection / routing timeout** | Waiting to locate an eligible server/node matching role, topology, and policy | Replicas may be up while no writer exists, stalling writes too long. |
| **Pool acquisition timeout** | Waiting for a free connection when the pool is exhausted | Infinite waits block threads and cascade failures to other APIs. |
| **Request/read/socket timeout** | Waiting for command execution and response | Too high stretches requests; too low triggers excessive timeouts and retries. |
| **Operation deadline** | Bounds the entire request across all attempts/retries | Missing an overall budget lets stacked retries breach SLAs. |
| **Idle/lifetime and pool size** | Reusing, refreshing, and capping connections | Pool too small causes waits; too large overloads servers or exhausts resources. |

Configuration keys, defaults, and timeout semantics **differ across drivers and versions**. A client-side timeout never guarantees the server canceled an in-progress write command. Always verify against the exact version in use and tune per workload type rather than picking arbitrary uniform numbers.

### 3.1. Layered Time Budget Example

Suppose an API has a maximum budget of **1,200 ms** (illustrative). A rough allocation could be:

```text
HTTP request budget:            1,200 ms
  |-- validation + mapping:       100 ms
  |-- DB operation (incl. retry): 900 ms
  |-- response reserve:           200 ms
```

If one datastore call consumes 850 ms, leaving 50 ms in the operation budget, automatically running three 500 ms retries would violate the API's latency commitment. Alongside per-attempt timeouts, enforce an **overall deadline** and stop retrying when insufficient time remains.

### 3.2. Separate Configuration from Source Code

The following is a **custom business configuration example**; these keys are not automatically parsed driver options:

```yaml
datastore-policy:
  critical-read:
    deadline-ms: 900
    max-attempts: 2
  retry:
    initial-backoff-ms: 80
    max-backoff-ms: 400
    jitter: true
  health:
    check-interval-seconds: 10
    probe-timeout-ms: 500
```

The application must map this configuration to real libraries, apply per-driver limits, and validate via measurements. URIs, passwords, access keys, and certificates must come from trusted secret stores/environment variables; never place credentials in Markdown, logs, or operational status URLs.

## 4. Connection Recovery: Driver and Application Own Different Responsibilities

After a disconnect, two separate problems must be handled:

1. **Transport recovery:** refreshing topology, re-establishing TCP/TLS connections, locating primaries/leaders, refilling pools, re-authenticating.
2. **Business correctness recovery:** determining whether an operation wrote or not, whether to retry, where event processing stands, and whether caches or read replicas are out of sync.

Most drivers include reconnection and endpoint management. Destroying and recreating the entire client on every exception can worsen outages: triggering connection storms, discarding warm pools, repeating auth handshakes, and causing concurrent request stampedes on initialization.

```mermaid
flowchart TD
    A[STARTING: initialize clients and topology] --> B{Critical probe succeeds?}
    B -->|Yes| C[READY: accept requests]
    B -->|No| D[NOT_READY: continue bounded checks]
    C --> E{Dependency errors?}
    E -->|No| C
    E -->|Yes| F[DEGRADED: shed load or fallback]
    F --> G{Still able to serve critical flows?}
    G -->|Yes| C
    G -->|No| D
    D --> H[Driver reconnects / rediscovers topology]
    H --> I{Probe and critical access path recovered?}
    I -->|Yes| C
    I -->|No| D
```

This is a logical service state model; drivers can continue reconnecting while requests are rejected, queued, or fallen back. Never run an unbounded self-retry loop directly inside an HTTP request. Transitioning back to `READY` should happen only when critical serving capability recovers, not merely because a new client object was instantiated.

### 4.1. Backoff, Jitter, and Retry Limits

When many instances disconnect together, synchronized retries can **re-overload a recovering database**. A common bounded strategy is exponential backoff with jitter:

```text
attempt 1: call immediately
attempt 2: wait a small randomized interval
attempt 3: increase wait interval, capped at a ceiling
stop: deadline expired, max attempts reached, or non-retryable error
```

Cap attempts within **a single request**, concurrent waiting requests, and instance-wide retry rates. **Circuit breakers** avoid hammering failing dependencies; **bulkheads** isolate resources across flows so Neo4j recommendation failures cannot exhaust connections/threads needed for MongoDB progress writes. When a circuit breaker half-opens, permit only a small probe volume to avoid traffic spikes.

Failures due to invalid TLS certificates, insufficient permissions, wrong passwords, or bad URIs **cannot self-heal through rapid retries**. Diagnose and fix configuration; support credential rotation and controlled client refreshes where needed.

## 5. Retrying a Command Is Not Automatically Safe to Re-Execute

When Java hits a timeout, three possibilities exist: the command never reached the server, the server processed it yet the response was lost, or processing is still underway. **A timeout does not prove a write failed.** This is the central challenge when designing outage recovery.

| Operation Type | Example | Safe to Blindly Retry After Timeout? | Better Approach |
| --- | --- | --- | --- |
| Side-effect-free read | Read profile by `_id` | Usually yes, within deadline and consistency policy | Cap attempts, monitor load, ensure freshness meets business requirements. |
| Idempotent fixed-value set | `SET` a specific value on a cache key | Only if repeated writes cannot break ordering or overwrite newer values | Use versions, appropriate TTLs, and guard against overwriting newer data. |
| Increment/decrement write | Redis `INCR`, add points, deduct balance | **No** | Use operation IDs and deduplication in durable storage if exactness is required. |
| Conditional write | MongoDB `updateOne` with `version`; Cassandra LWT | Prevents duplicate mutation, yet the second response may be `NOT_APPLIED` after the first succeeded | Re-read state/operation ID to determine the business outcome. |
| Create with idempotency key | Insert with uniqueness constraint, `IF NOT EXISTS` | Safer when the key is stable and payload is validated | Persist outcomes keyed by operation ID; retries return the original result or flag payload conflicts. |
| Neo4j managed retry transaction | `executeWrite`/`executeRead` | Driver may re-run callback on transient errors | Never put emails, HTTP calls, or external event publishing inside callbacks. |

Specifically, distinguish **storage-state idempotency** from **business-response idempotency**. Suppose transitioning `PENDING -> COMPLETED` with `version = 5` succeeds and loses the response. A retry seeing `version != 5` does not tell you whether the first attempt succeeded or someone else modified the record. To return a deterministic answer, store `operationId` alongside state inside the same atomic boundary and look it up during reconciliation.

### 5.1. MongoDB Example: Avoiding Overwrites During Recovery

```java
MongoCollection<Document> progress = mongoDatabase.getCollection("progress");

UpdateResult result = progress.updateOne(
    Filters.and(
        Filters.eq("_id", "u42:lesson17"),
        Filters.eq("state", "IN_PROGRESS"),
        Filters.eq("version", 5)
    ),
    Updates.combine(
        Updates.set("state", "COMPLETED"),
        Updates.set("lastOperationId", "op-99"),
        Updates.inc("version", 1)
    )
);

if (result.getMatchedCount() == 0) {
    // Condition did not match; either another operation won or the prior attempt already wrote.
    // Re-read state/lastOperationId to classify per business contract.
}
```

This example relies on an **atomic single-document write in MongoDB**. `op-99` must be a stable business request ID saved on successful update, never regenerated on each retry. In multi-step workflows, also consider return payloads, operation uniqueness, and related side effects.

The MongoDB Java Driver supports retryable reads/writes when deployment and configuration conditions allow; these capabilities must not be interpreted as "every write is exactly-once." Applications still need explicit business semantics for uncertain outcomes.

### 5.2. Separating Business Errors from Infrastructure Errors

A conditional-write API should distinguish outcomes clearly:

```text
APPLIED           condition satisfied, success confirmation received
NOT_APPLIED       server processed it, condition no longer holds
UNAVAILABLE       cannot serve within current budget
UNKNOWN_OUTCOME   may have written, yet client could not verify
```

This is an **application-layer outcome model**, not four built-in return codes across all drivers. `NOT_APPLIED` may map to `409 Conflict` depending on the API; `UNKNOWN_OUTCOME` requires lookup by operation ID or state, returning a status/message guiding the client to verify rather than submit a brand-new request. Never catch a generic exception and turn everything into "not written."

## 6. Reconnect and Failover Behavior Across the Four Systems

### 6.1. MongoDB: Topology Discovery, Server Selection, and Write Durability

In a replica set, the primary can change after failover. The MongoDB Java Driver monitors topology and picks the right server per operation. During role transitions, writes may temporarily fail or block until server selection timeout; continuously creating new `MongoClient` instances does not make primary elections finish faster.

When designing recovery:

- Configure **server selection timeout**, **connect timeout**, pool, and request timeout aligned with business deadlines.
- Choose **write concern** and **read concern** matching durability/freshness needs; acknowledgment at one level does not guarantee durability at a higher level during failover.
- Align driver and application retry policies so they do not stack unexpected retry layers.
- When recovering event streams using **change streams**, persist and manage resume tokens at the exact point of safe processing; a token can become invalid if the required oplog/history window expires, requiring a resync procedure.

A successful `ping` after failover is insufficient to confirm full write readiness. Verify that real requests select the right node, satisfy conditional writes, and receive the required acknowledgment level.

### 6.2. Redis: Auto-Reconnect, Command Queues, and Cache Role

With Lettuce, connections can auto-reconnect on network drops per configuration; during disconnects, operations may fail or queue depending on client settings. **Never treat a command queue as a durable buffer**: process crashes or connection state transitions can lose unacknowledged commands. Bound queue lengths and wait times so stale commands do not accumulate and flood Redis upon recovery.

Additional items to verify:

- If using **Redis Sentinel** or **Redis Cluster**, configure the client with matching discovery/topology mechanics; a URI pinned to one old node cannot recover when the primary changes.
- In Redis Cluster, account for **hash slots**, `MOVED`/`ASK` redirects, and topology refreshes; multi-key commands or scripts require compatible slot scoping.
- Cached entries can be **lost or stale** after reconnects, evictions, TTL expiry, or failovers. Applications must tolerate cache misses and reload from the authoritative source with load limits.
- Redis Pub/Sub provides **at-most-once** delivery semantics: disconnected subscribers lose messages sent during the gap. If durable processing is required, consider Redis Streams with consumer groups, checkpoints/ACKs, and pending-entry claiming.

Never blindly retry `INCR` or non-idempotent commands after a timeout. Redis replication is typically asynchronous, so failovers can have a window of lost recent writes; evaluate persistence/replication settings against data requirements.

### 6.3. Cassandra: Multi-Node, Consistency Levels, and Unknown Write Outcomes

Apache Cassandra Java Driver tracks node status and handles reconnection/routing. When a node drops, the driver can select other replicas/paths if topology and consistency requirements allow; this **does not guarantee** every statement succeeds when too few replicas remain available.

Critical configuration factors:

- Accurate **contact points** and local datacenter so the driver discovers the cluster and routes properly; topology updates must propagate to the driver.
- Per-operation **consistency level**: too weak violates freshness requirements; higher than available replicas returns `Unavailable` or times out.
- **Statement idempotency** and retry/speculative-execution policies. The driver must know or be configured accurately when deciding to resend operations. `UPDATE counter` must not be marked idempotent.
- **Lightweight transactions** (`IF NOT EXISTS`, `IF column = ...`) require proper conditions and serial consistency; after a timeout, reading/reconciling may be necessary to see if the condition applied.
- **Partition keys and load distribution**: reconnecting never fixes hot partitions; one partition receiving most traffic can keep timing out even after all nodes recover.

For long-running event processing, a query's **paging state** is not a permanent business checkpoint. Define resumption by key, time bucket, and event ID, alongside deduplication rules when rescanning.

### 6.4. Neo4j: Driver, Routing, and Managed Transaction Retries

Neo4j Java Driver manages connections and supports cluster routing. In clustered deployments, URIs and routing settings must match infrastructure; pointing directly to a single node can break redirection when node roles shift. `verifyConnectivity()` checks basic reachability; per-database access rights still require real operation checks.

Example handling writes via **managed transactions**:

```java
try (org.neo4j.driver.Session session = neo4jDriver.session()) {
    session.executeWrite(tx -> {
        tx.run("""
            MATCH (u:User {id: $userId}), (l:Lesson {id: $lessonId})
            MERGE (u)-[:COMPLETED]->(l)
            """,
            java.util.Map.of("userId", "u42", "lessonId", "lesson17")
        ).consume();
        return null;
    });
}
```

`executeWrite` can re-run the callback on driver-handled transient errors. Therefore, callbacks must contain only retry-safe database operations; never send emails, call payment services, or emit external events inside the callback. `MERGE` creates or matches graph patterns, yet requires **uniqueness constraints on node IDs** and concurrency consideration when global invariants apply; never treat a single `MERGE` as an exactly-once guarantee for external side effects.

When subsequent sessions must immediately read data written in a cluster, **bookmarks/causal chaining** may need to be passed per the read session's consistency requirement. Never assume a fresh session without causal context immediately observes every write just committed via another node.

## 7. Recovering Event Streams and In-Progress Tasks

Connectivity returning **does not automatically finish interrupted work**. Consumers, batches, and multi-store updaters must define processed checkpoints and resumption logic.

```mermaid
sequenceDiagram
    participant P as Producer / API
    participant S as Source of Truth
    participant W as Worker
    participant D as Read model / cache
    P->>S: Write business state and durable event
    S-->>P: Confirm per contract
    W->>S: Poll unprocessed event
    W->>D: Apply by eventId / version
    Note over W,D: Disconnect after D wrote, before ACK
    W--xS: ACK failed
    Note over W,S: Reconnect and redeliver same event
    W->>D: Retry, detect eventId already processed
    D-->>W: Skip duplicate application
    W->>S: Persist checkpoint / ACK
```

This diagram illustrates **at-least-once delivery** with a deduplicating consumer. Persist checkpoints/event IDs durably and **ACK only after** the outcome is secured per contract; ACKing early before a worker crash drops the event. If updating the read model and recording processed markers are two separate operations, a failure window remains; design atomic boundaries or idempotent re-application.

| Mechanism | What Enables Resumption | Recovery Risks |
| --- | --- | --- |
| MongoDB change stream | Resume token persisted after safe processing | Token expired/oplog rolled past history; requires rebuild or reconciliation. |
| Redis Pub/Sub | Subscriber reconnects and re-subscribes | Messages published while disconnected are not automatically replayed. |
| Redis Streams | Stream ID, consumer group, pending entries, and ACK | Failing to reclaim pending entries or ACKing at the wrong time stalls or drops processing. |
| Time-series Cassandra | Partition/bucket, clustering order, and event ID | Rescanning creates duplicates; requires markers and idempotency. |
| Neo4j projection | Event ID/version from source of truth to update graph | Graph path may lag; must prevent older events from overwriting newer state. |

When multiple NoSQL datastores participate, applications typically need **one authoritative source of truth** per business event. For example, MongoDB stores learning progress, and a worker updates Redis cache and Neo4j graph. Calling all three sequentially inside one HTTP request leaves partial state if step two fails. A durable **outbox** (or equivalent event mechanism with clear atomic boundaries) plus idempotent consumers enables replay and completion after outages.

## 8. Observing Outages and Deciding When Recovery Is Complete

Operations needs to know **when serving degraded**, **how long recovery took**, and **whether data was missed or duplicated during the window**. Checking that `ping` succeeds is insufficient.

| Metric / Signal | Meaning |
| --- | --- |
| Readiness/liveness/startup over time | Is readiness flapping or are pods in restart loops? |
| Failed requests, timeouts, unknown outcomes per operation | Which business flows are affected and at risk of duplicate writes? |
| Retry rates, attempt counts, backoff, circuit breaker state | Is there a retry storm or slow recovery due to load? |
| Connection pool wait time, active connections | Are pools exhausting or sessions/connections leaking? |
| Primary/topology shifts, node/replica status, replication lag | Did failover happen or did part of the cluster lose quorum/consistency? |
| Consumer/outbox lag and backlog, event-to-read-model delay | After reconnect, has data truly caught up or is connectivity merely back? |
| Reconciliation runs, mismatches, and repairs | Are unresolved uncertain business outcomes still pending? |

Logs should include `operationId`, `requestId`, dependency name, error category, timestamp, attempt count, and remaining deadline; never log passwords, tokens, credentialed URIs, or sensitive payloads. In tracing, tag spans with dependency/operation while avoiding exposing personal data. High-cardinality metric labels like per-user `userId` can overwhelm metric backends.

### 8.1. Incident Response Workflow for a Datastore Outage

1. **Identify scope:** which APIs fail, which dependency is unresponsive, and is the issue isolated to one node or cluster-wide? Separate bad credentials from network timeouts and missing quorum/consistency.
2. **Preserve core availability:** keep liveness decoupled from readiness; degrade optional features to permitted fallbacks and cap load hitting the source of truth.
3. **Control retries:** verify backoff/jitter, never blindly retry uncertain writes, and never create new clients per request.
4. **Restore connectivity paths:** check discovery/topology, DNS, TLS, credentials, node roles, pools, and routes. Run a lightweight check representative of critical read/write paths.
5. **Restore processing progress:** resume consumers and replay from durable checkpoints; deduplicate via event ID/version and reconcile unknown outcomes.
6. **Verify end-to-end health:** confirm critical APIs, latency, backlogs, and data correctness before declaring the incident closed.

Not every failure should mark an instance `NOT_READY`: a failing Redis cache while authoritative MongoDB is healthy fits a degraded state. Yet if payment confirmation or progress tracking cannot uphold business invariants, APIs must return appropriate errors rather than false success.

## 9. Scenario-Based Outage Testing

Tests should inject **disconnects before, during, and after operations**, since outcomes differ and directly drive retry and recovery behavior.

| Scenario | Required Verification |
| --- | --- |
| DB unavailable at app startup | Client avoids tight spin loops; startup/readiness reflect true state; liveness does not trigger useless restarts. |
| Network drops mid-read | Request finishes within deadline; bounded retries; no pool leaks; API recovers once network returns. |
| Lost response **after server wrote** | Retries do not duplicate `INCR`, payments, or events; operation-ID verification path exists. |
| MongoDB primary failover | Driver discovers topology, writes resume once a writer exists; write concern and retry semantics hold. |
| Redis node/cluster role switch | Client refreshes topology; command queue stays bounded; cache miss/fallback works; Pub/Sub loss follows contract. |
| Cassandra loses some replicas | Consistency level produces expected outcomes without silently weakening consistency guarantees. |
| Neo4j cluster switches writer | Managed transactions retry eligible errors; callbacks emit no external side effects; queries resume once topology settles. |
| Worker dies after updating read model but before ACK | Event replays and applies idempotently; lag returns to normal. |
| Credentials expire or TLS certs rotate | Errors classify clearly; rotation or config refresh recovers without retry storms. |
| Dependency recovers with huge backlog | Circuit breaker/pools prevent burst overload; catch-up is rate-bounded and backlog shrinks. |

You do not need a full chaos platform for an initial exercise. Start with integration tests using containerized databases, sever network connections or pause containers at targeted points, and measure **business outcomes** and recovery times. Unit tests with mocks can validate retry policies, yet never prove real driver failover behavior.

## 10. Applied Problem: Learner Completes a Lesson During MongoDB Failover

An application exposes `POST /users/u42/lessons/l17/complete`, storing authoritative progress in MongoDB; Redis caches completed lesson lists; Cassandra records activity history; Neo4j serves study-peer suggestions. Trace this sequence:

1. Java sends a conditional update `IN_PROGRESS -> COMPLETED` with `operationId=op-99` to MongoDB.
2. MongoDB completes it, yet the primary steps down before Java receives the response.
3. Java hits a timeout. The client retries the same request a few seconds later.
4. Redis and Cassandra are temporarily unavailable during recovery.

To design the flow correctly, answer:

- **Readiness/liveness:** When MongoDB temporarily lacks an eligible writer, which endpoints should change status? Should Redis/Neo4j outages halt the entire service?
- **Unknown write outcome:** How do you look up `operationId=op-99` to confirm the prior attempt already applied, rather than falsely returning conflict or double-counting completions?
- **Retries:** Which operations are safe to resend and within what time budget? Why must Redis `INCR completedCount` never be blindly retried?
- **Events:** How do you ensure that once MongoDB commits, Redis/Cassandra updates still eventually run after recovery? Where does ACK occur?
- **Operations:** Which metrics prove caches and activity logs caught up with authoritative state?

**Reference guidance:** Use a conditional update with a stable `operationId` in the source of truth; persist a durable event/outbox record inside the guaranteed write boundary and publish via workers afterward. Consumers update Redis and Cassandra keyed by ID/version and handle redelivery idempotently. On lost MongoDB responses, re-read state/operation ID at the required consistency level before concluding. Enforce overall deadlines, conditional retries, readiness tied to critical paths, and liveness independent of transient outages. Close incidents only after backlogs and read-model drift are resolved.

## 11. Takeaways for Java NoSQL Deployments

**Reconnection only fixes the transport pipe; recovery after outages must also preserve data correctness and business progress.** Separate liveness, startup, and readiness; reuse clients/pools; set timeouts and retry budgets; choose idempotent primitives or conditional writes; and implement replay/reconciliation for unknown outcomes.

MongoDB, Redis, Cassandra, and Neo4j manage topology, consistency, and retries differently. Java applications should leverage driver capabilities while **owning clear business-guarantee boundaries**. A system has truly recovered only when critical APIs work again **and** interrupted tasks, duplicate events, or lagging read models have been reconciled per the design contract.

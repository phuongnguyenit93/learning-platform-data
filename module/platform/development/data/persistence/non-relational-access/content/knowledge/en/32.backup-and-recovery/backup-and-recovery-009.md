# Preventing Applications from Reading Stale Data or Writing to the Wrong Recovery Environment

## 1. Post-Recovery Problem: A Running Service Is Not Automatically Safe

A Java application may connect to MongoDB for orders, Redis for caching, Cassandra for event history, and Neo4j for relationship queries. Upon losing a data cluster, operations can restore backups to a new cluster, update DNS or application configs, and reopen traffic. Yet **some application instances, connection pools, workers, caches, or background jobs might still be using old data**.

Typical hazards:

- A Java pod keeps holding open connections to the **old primary** after the service switched to the restored cluster.
- A consumer keeps reading queue messages and writing to the old environment's database while new HTTP requests write to the new environment.
- Redis cache holds values newer or older than MongoDB's restored recovery point, causing APIs to return state contradicting the primary datastore.
- Client drivers discover nodes from stale topology, or DNS updates while **already-established sockets do not automatically switch targets**.
- Operations runs a restore drill in DR, yet environment variables or credentials allow writes to production; a smoke test accidentally mutates live data.
- During failback from standby to primary, some services switch early, creating two independent write branches.

These failures fall under **stale reads**, **misdirected writes**, **split-brain**, and **accessing the wrong recovery generation**. They can cause lost updates, duplicate orders, inaccurate inventory, skewed caches, and painful post-incident reconciliation.

This lesson belongs to the **Backup and Recovery** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The goal is to design and verify mechanisms ensuring Java applications **read only data matching the confirmed recovery point** and **write solely to the authorized serving target**, even across failover, restore, replay, and failback.

## 2. Terminology: Stale in Time, Divergent in Branch, Wrong in Environment

| Phenomenon | Description | Example |
| --- | --- | --- |
| **Stale read** | Reading data older than the freshness/consistency level required by business logic. | API reads pre-restore Redis cache while MongoDB restored to a different point. |
| **Stale write** | Writing based on outdated state, risking overwriting newer valid mutations. | Worker read version 6 pre-incident, then post-recovery updates a document already at version 8. |
| **Misdirected write** | Write reaching a **target no longer authorized to accept writes**, even if the statement is valid. | Old instance writes to cluster A while cluster B is authoritative. |
| **Split-brain** | Two sides both believe they hold independent write authority; creates two competing histories. | Old primary not network-isolated while restored primary also accepts writes. |
| **Recovery epoch / generation** | Controlled monotonic version denoting an ownership transition or recovery data cut. | Generation 41 served pre-incident; generation 42 serves after promoting DR. |
| **Fencing** | Preventing old actors/clusters/workers from causing effects after authority transfers. | Revoking credentials/network paths of old writers and rejecting stale epoch tokens at write gates. |
| **Failover** | Transferring serving authority from a failed primary to a standby target. | Promoting standby region to serve traffic after checks. |
| **Failback** | Transferring serving authority back to the original environment after sync/verification. | Repaired primary region returns as active writer. |

**Key distinction:** older data is not automatically wrong for every use case. Analytics dashboards may tolerate minutes of lag; payment confirmations or permission checks usually demand tighter bounds. Tolerance thresholds must live in **read/write contracts**, rather than banning all sync lag indiscriminately.

## 3. Setting Recovery Invariants Before Writing Code

A system can enforce these testable invariants:

1. **Single write owner at a time:** per logical dataset or ownership scope, at most one environment may accept writes at any given moment. If running true multi-writer active-active, define dedicated conflict-resolution protocols and invariants; never assume single-writer while operating active-active.
2. **Old writers cannot bypass the fence:** once authority transfers to a new generation, writes from old generations are blocked at an **authoritative boundary** (database/proxy/credentials/network or a fencing mechanism actually enforced by the receiving resource).
3. **Right target:** every application write connection routes to the published cluster/database/keyspace/namespace matching its active role and environment.
4. **Verified data point:** before opening read traffic, the restored source meets the selected recovery point, passing schema, permission, and critical business checks.
5. **No cross-generation mixing:** caches, event checkpoints, and read models never silently serve results from a history incompatible with the current recovery cut.
6. **Reconcilable writes:** operations acknowledged by APIs pre-incident yet absent from restored data have defined detection, replay, or business exception workflows.
7. **Fail-safe rejection:** when active owner, recovery generation, or required consistency cannot be determined, sensitive writes are rejected or queued rather than guessing targets.

Invariants can span multiple layers. An `active=true` flag stored inside the **old cluster itself** is insufficient: if partitioned from the control plane, it keeps returning stale `active=true`. Revocation/fencing must be something the old side **cannot bypass locally**.

## 4. Incident Progression Creating Two Divergent Branches

```mermaid
sequenceDiagram
    participant U as User
    participant A as New API instance
    participant W as Old worker
    participant P as Primary cluster A
    participant D as DR cluster B
    U->>P: Write order pre-incident
    Note over P,D: A unreachable; B restored
    Note over A,D: B designated as new target
    A->>D: Write new order
    W->>P: Retry write from old queue
    Note over P,D: Two divergent data branches
    U->>A: Read order
    A->>D: Sees only B's branch
```

Allowing writes into A after promoting B creates two conflicting change sets that are hard to merge. Even when networking heals, **never automatically sync A back into B** without a reconciliation plan: records and update orders may conflict.

Safe recovery requires a crisp boundary: **revoke old writer → verify B's data → open new writer**. If A cannot be proven isolated, keep writes closed or apply stronger fencing rather than running two write targets concurrently.

## 5. Separating Three Concepts: Endpoint, Identity, and Write Authority

| Component | Function | Frequent Misunderstanding |
| --- | --- | --- |
| **Connection endpoint** | DNS, SRV, load balancer, or host/port routing clients to services. | Updating DNS does not migrate already-open sockets to a new cluster. |
| **Target identity** | Verified cluster/dataset/role identifier from operational configs or trusted identity systems. | Matching hostnames do not prove data belongs to the right generation. |
| **Write authority** | Policy governing who may write, to which target, under which generation. | `health=UP` or passing `ping` does not mean writes are permitted. |

Define a **recovery manifest** managed by a trusted control plane, e.g.:

```yaml
service: order-api
logicalDataset: orders
activeTargetId: dr-b
activeGeneration: 42
recoveryPoint: "2026-11-29T09:56:00Z"
writeMode: ENABLED
allowedOperations:
  - orders.read
  - orders.write
```

This is a **logical descriptive template**, not a native MongoDB schema or built-in API. Manifests must be issued with authentication, versioned/audited, and protected from ad-hoc app tampering. `activeTargetId` must bind to verified endpoint/credential/environment identities rather than an arbitrary config string from a request.

Recovery generation metadata aids cache invalidation, routing, and rejecting stale commands; **however, generations prevent split-brain only if the write receiver or an independent fence enforces them**. Two partitioned clusters can both hold the pre-incident generation. Having each cluster inspect only its local metadata copy does not guarantee a single writer.

## 6. A Safe Write-Transfer Procedure

```mermaid
flowchart TD
    A[Detect incident and verify scope] --> B[Quiesce: block write requests, consumers, jobs, retries]
    B --> C[Fence old source: credentials, network, proxy, or enforced token]
    C --> D{Old source lost write capability?}
    D -- Unproven --> E[Keep write mode closed; investigate or apply stronger fencing]
    D -- Yes --> F[Restore and verify new source data]
    F --> G[Reconcile checkpoints / caches / read models]
    G --> H[Promote and publish new generation]
    H --> I[Reinitialize drivers, pools, routes, and credentials]
    I --> J[Smoke test reads and writes in isolated namespace]
    J --> K{Invariants met?}
    K -- No --> E
    K -- Yes --> L[Ramp traffic gradually and monitor]
```

**Quiesce** stops generating new writable work: request handlers, schedulers, batch jobs, consumers, retry workers, CDC/outbox relays, and admin tasks. Do not shut down HTTP write APIs while forgetting consumers holding independent database credentials.

**Fencing** must block old writers/clusters even if partitioned from the coordinator. Architecture-appropriate measures include revoking IAM/database privileges on old credentials, blocking egress to the old target from all workers, disabling write routes/proxies, or enforcing fencing tokens at the write-processing resource. Under network partitions, a time-limited lease checked solely by workers without resource-side enforcement **is insufficient against old writers**.

**Promote** the new target only once backups/replicas meet the chosen recovery point, schemas/indexes/roles match, and business tests pass. Steps can be automated, provided explicit verification gates and audit logs record who/what authorized decisions.

## 7. Write Gates in Java Applications: Early Guard, Not Final Fencing

Alongside database/proxy permissions, a Java service can use a **write gate** to reject writes during restores or against unverified targets.

Example contract reading active state from a trusted coordination source:

```java
import java.time.Clock;
import java.time.Instant;

record RecoveryRoute(
    String activeTargetId,
    long generation,
    boolean writesEnabled,
    Instant validUntil
) {}

interface RecoveryControlPlane {
    RecoveryRoute currentRoute(); // Errors/unreachable: fail closed
}

final class RecoveryWriteGate {
    private final RecoveryControlPlane controlPlane;
    private final Clock clock;

    RecoveryWriteGate(RecoveryControlPlane controlPlane, Clock clock) {
        this.controlPlane = controlPlane;
        this.clock = clock;
    }

    void requireWritable(String expectedTargetId) {
        RecoveryRoute route = controlPlane.currentRoute();

        if (route == null
                || !route.writesEnabled()
                || route.validUntil() == null
                || !clock.instant().isBefore(route.validUntil())
                || !expectedTargetId.equals(route.activeTargetId())) {
            throw new RecoveryWriteBlockedException(
                "Recovery route is not writable");
        }
    }
}
```

`RecoveryWriteBlockedException` is an application-defined exception. `expectedTargetId` must come from verified endpoint mappings, **never client query parameters**. Prior to writes, adapters can call `gate.requireWritable(connectedTargetIdentity)` before dispatching commands.

**Critical limitation:** between checking the gate and sending the command, a **time-of-check/time-of-use race** can occur; control-plane updates or route caches can lag. Thus this code only reduces accidental writes and surfaces observable errors. To stop old writers completely during split-brain, enforce write authority **at the actual write-handling boundary** or sever old connections via provable independent controls.

Where databases lack per-command fencing tokens, strong defenses typically combine **network isolation of the old target, credential revocation, and routing transitions through a single authoritative proxy/owner**. When exclusivity cannot be proven, keep write mode closed.

### 7.1. Never Use Client-Provided Generations for Authorization

Wrong:

```java
// Never trust generation or target from HTTP requests.
String target = request.getParameter("target");
long epoch = Long.parseLong(request.getParameter("epoch"));
databaseRouter.writeTo(target, epoch, requestBody);
```

Right in principle: the server authenticates callers, determines the logical dataset and business action; routes, generations, and write authority come from an authenticated control plane; drivers connect solely to deployment-allowlisted targets with properly scoped credentials. User access tokens are not data-infrastructure fencing tokens.

## 8. Preventing Stale Reads When Data Restores to an Older Point

When restoring to `09:56` after a `10:00` incident, records newer than `09:56` inside caches/graphs/projections can make reads **ahead of the canonical source**. Conversely, older caches can serve outdated state.

Set policies by read type:

| Read Type | Required Freshness | Action When Unmet |
| --- | --- | --- |
| Confirmed order payment check | Read canonical source with required consistency and reconciliation. | Reject/wait or return `PENDING_RECONCILIATION` if business permits. |
| Displayed order history | At least reach published checkpoint. | Allow read-only with a banner noting ongoing recovery. |
| Analytics dashboard | Lag permitted within published budget. | Include `asOf` timestamp and matching source/lag metadata. |
| Recommendation graph | Can disable feature or serve older restored copy temporarily. | Never let stale recommendations drive authorization or critical decisions. |
| Catalog cache | Rebuildable from canonical data source. | Invalidate prior-generation cache and rate-limit refills. |

**Do not enforce identical "strong consistency" across every store and feature.** Specify concrete contracts: minimum checkpoints, deadlines, fallbacks, allowed staleness, and indicators for unreconciled data.

### 8.1. Never Share Cache Keys Across Generations

One defense embeds the recovery generation in cache namespaces:

```text
Before restore:
  order-view:g41:tenant-a:order-123

After restore:
  order-view:g42:tenant-a:order-123
```

Services on generation 42 will not directly read generation 41 keys. Old keys expire via TTL or bounded cleanup rather than running `FLUSHALL` across Redis.

Application example:

```java
String cacheKey(
        long trustedGeneration, String trustedTenantId, String orderId) {
    return "order-view:g" + trustedGeneration
        + ":tenant:" + canonicalId(trustedTenantId)
        + ":order:" + canonicalId(orderId);
}
```

`canonicalId` is an application-implemented ID normalizer/validator. Generation and tenant must originate from trusted sources; never let requests pick older generations to view out-of-policy data.

**Limitation:** generation namespaces protect against **stale cache entries sharing one Redis backend**, yet do not stop a Java instance still configured for generation 41 from reading stale caches or hitting the old database. Concurrently refresh control-plane routes, drain old instances, bound config TTLs, and apply read gates where required.

### 8.2. Blocking Reads That Are Ahead of or Too Far Behind Source

For event-driven read models, store source metadata like `sourceCheckpoint`, `sourceGeneration`, and `rebuiltAt`. On reads, compare projection checkpoints against the published cut and generation validity. For instance, a graph projection from generation 41 events must not automatically drive decisions in generation 42 if post-restore history diverged.

When a data source lacks trustworthy timestamps/sequences, avoid inferring true order from `updatedAt` written across machines. Use pipeline-defined checkpoints or commit sequences.

## 9. MongoDB: Client Topology, Primary Selection, and Recovery Points

The MongoDB Java Driver handles topology discovery, server selection, and connection pooling. In a standard replica set, the driver routes writes to the primary. If recovering onto a **different replica set/cluster**, changing DNS alone does not guarantee every instance stopped talking to the old target.

### 9.1. Practical Steps

1. Identify the authorized write replica set/sharded cluster, including seed list, replica set name, credentials, and control-plane metadata.
2. When switching clusters, block API/consumer writes first; revoke or restrict write connections to the old cluster via infrastructure controls.
3. Construct a new `MongoClient` from the **promoted cluster's connection string**; stop dispatching new requests to the old client, wait/cancel in-flight ops within a deadline, and close the old pool.
4. Verify topology, primary, TLS, credentials, schemas/indexes, and restored data checkpoints before opening writes.
5. For retryable writes, distinguish pre-commit vs. post-commit timeouts; use idempotency keys/unique constraints and reconciliation to prevent duplicate orders.
6. If using Change Streams, verify resume tokens and oplog history: post-PITR or cluster switches, old-timeline tokens may fail. Reinitialize checkpoints/replay per actual data workflow.

Example MongoDB Java Driver configuration **once the new endpoint is verified**, using standard options like `replicaSet`, `readPreference`, `w`, and `retryWrites` per driver support:

```java
ConnectionString uri = new ConnectionString(
    "mongodb://mongo-dr-1.internal:27017,mongo-dr-2.internal:27017/"
  + "?replicaSet=ordersDr&readPreference=primary&w=majority&retryWrites=true"
);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(uri)
    .build();

MongoClient newClient = MongoClients.create(settings);
// Verify data/identity against the validated endpoint.
// Expose newClient to the write path only after promotion.
```

**Note:** `readPreference=primary` and `w=majority` govern node selection and write acks **within the current cluster**; they neither prove this cluster is the right recovery target nor confirm it holds all historical writes. To read majority-committed consistent state within a cluster, pair with appropriate read concerns/causal consistency; across restores/cluster switches, verify recovery points at the business level.

Never store an old-target `MongoClient` in an irreplaceable singleton during failovers; build a client factory/router with explicit lifecycle tied to generations and clean pool shutdowns. Never force `directConnection=true` onto an arbitrary host to "make it primary" in a replica set without understanding topology.

## 10. Redis: Stale Caches, Stale Primaries, and Session Data

Redis presents three common pitfalls:

- **Stale cache:** after restoring the primary database, Redis still holds pre-incident keys.
- **Replica/failover lag:** a promoted Redis replica may lack recent writes; clients may remain connected to the old master.
- **Non-regenerable data:** sessions, idempotency keys, quotas, queues, or Redis Streams may be business data requiring dedicated recovery policies.

### 10.1. Blocking Clients from Writing to the Wrong Redis

With Redis Cluster or Sentinel, Java clients (Lettuce/Jedis) follow topology shifts. When moving to a separate DR environment:

1. Halt old writers/workers and restrict access to the old Redis.
2. Verify service discovery and new topology; instantiate fresh client connections/pools with matching endpoints and credentials.
3. Confirm restored Redis data matches the right generation and recovery point; if purely cache, switch namespaces or invalidate cleanly.
4. Monitor any critical `SET`, `INCR`, `XADD`, or `EVAL` commands arriving from stale instances post-promotion.
5. Assess business impact of lost idempotency/session keys (replays, forced re-logins, etc.).

Redis replication in standard setups is asynchronous. Commands like `WAIT` wait for replica propagation within command scope, **yet do not strongly guarantee writes survive all failovers or storage failures**. Treat Redis as an authoritative business decision store only when durability and recovery designs genuinely match the risk.

### 10.2. Never Blindly Flush by Environment Name

A `redis-cli FLUSHALL` script can wipe sessions, queues, or unrelated apps' data on shared Redis instances. For caches, favor generation namespaces, TTLs, and prefix-scoped deletes. For Redis Streams, never adjust consumer group offsets blindly: determine which messages were processed, acked, pending, or need replay, then apply idempotency to avoid duplicates.

After invalidating caches, rate-limit refills so incoming requests do not stampede MongoDB/Cassandra. If fallback capacity is insufficient, ramp traffic gradually or enter degraded mode.

## 11. Cassandra: Multi-Datacenter, Consistency, and Avoiding Data Resurrection

Cassandra partitions data and replicates across nodes/datacenters. When switching serving DCs, a Java app can keep writing via stale contact points/DCs unless driver topology, networking, or credentials update.

### 11.1. Consistency Levels Do Not Enforce Ownership

- `LOCAL_QUORUM` confirms writes across a replica quorum in the request's local datacenter; it does not prove writes reached a separate DR DC durably.
- `QUORUM` or other consistency levels trade latency/availability depending on replication setup, yet **consistency levels are not fencing mechanisms between two independent recovery environments**.
- Driver token-aware routing and local-DC settings pick coordinators/nodes; they do not stop callers using an old session holding valid write rights to a decommissioned target.

When switching datacenters, verify contact points, local DC, credentials, and routing per your Java Driver version. Close old `CqlSession`s after draining, build new sessions targeting the promoted DC, and check schema agreement, replication, keyspaces, consistency, and business checkpoints.

### 11.2. Resurrection Risks and Timestamp Conflicts

Cassandra resolves many conflicts by **cell timestamp**, interacting with tombstones/TTLs and reconciliation rules. Reconnecting old nodes or restoring older SSTables interacts subtly with existing timestamps/tombstones. Client-supplied overly high timestamps or skewed clocks can let stale records beat valid newer updates.

Never arbitrarily load old SSTables/nodes into an active cluster or replay all post-recovery-point writes simply because they carry higher timestamps. Follow version-specific Cassandra repair/rebuild, mutation ordering, and tombstone/TTL evaluation plans. If the old source forked an independent write branch, reconcile business state before merging.

### 11.3. Targeted Verification Tests

A Cassandra recovery test should generate events in generation 41, switch to generation 42, confirm old producers fail to write further, read timelines in the new generation free of forked-branch events, and verify consumer replay checkpoints and idempotency. Also test coordinator timeouts, retries/speculative executions, multi-DC lag, and expiring TTL records.

## 12. Neo4j: Routing, Bookmarks, and Version-Skewed Graphs

The Neo4j Java Driver supports sessions, transactions, routing, and bookmarks per version capabilities. Bookmarks can preserve **causal consistency** across transactions within supported contexts. However, bookmarks from pre-restore cluster history **do not prove** consistency of an independently restored older database.

### 12.1. Verifying Writers and Routing

With routed Neo4j clusters, `neo4j://` or TLS variants help the driver pick servers per operation. Under secure connection config, e.g.:

```java
try (Driver driver = GraphDatabase.driver(
        "neo4j+s://graph-dr.example.internal:7687",
        AuthTokens.basic(dbUser, dbPassword))) {

    driver.verifyConnectivity();

    try (Session session = driver.session(
            SessionConfig.builder()
                .withDefaultAccessMode(AccessMode.READ)
                .build())) {

        long count = session.executeRead(tx ->
            tx.run("""
                MATCH (o:Order {tenantId: $tenantId})
                RETURN count(o) AS n
                """, Map.of("tenantId", trustedTenantId))
              .single().get("n").asLong()
        );
    }
}
```

This illustrates **reads** through a driver targeting the new destination, not write fencing. `AccessMode.READ`/`WRITE` is a driver routing/access hint, not a substitute for database permissions and recovery write gates. Enable write transactions only post-promotion after revoking credentials/write paths into the old graph.

If the graph is a read model from Cassandra/MongoDB, prioritize verifying source checkpoints and rebuilding the graph under the new generation. Never read an old graph to authorize actions if relationships reflect mixed pre/post-restore timelines.

### 12.2. Checking Graph Integrity

Post-restore, beyond driver connectivity, query reconciled nodes/relationships, constraints/indexes, and transaction health. If a generation 41 graph still contains relationships for orders rolled back in MongoDB generation 42, remove or rebuild those links before exposing dependent features.

## 13. Multi-Store Write Paths: Outbox, Event Replay, and Idempotency

A workflow might write MongoDB, then emit events to Cassandra, update Redis, and populate a Neo4j projection. Across recovery generation switches, each component may stand at a different checkpoint.

```mermaid
flowchart LR
    A[MongoDB source of truth + outbox] --> B[Relay / event publisher]
    B --> C[Cassandra event history]
    B --> D[Neo4j graph projection]
    B --> E[Redis cache invalidation]
    F[Recovery control plane] -. Gate / generation .-> B
    F -. Active target .-> A
    F -. Source checkpoint .-> C
    F -. Source checkpoint .-> D
    F -. Cache namespace .-> E
```

Note: this is a **reference architecture**, not an automatic distributed transaction across four stores. When using an outbox, commit business records and outbox entries within a truly supported database transaction; replaying to downstream stores may deliver duplicate events.

Critical safeguards:

1. **Halt old producers/relays** pre-promotion, not just HTTP writes.
2. **Pick source checkpoints** reconcilable against MongoDB's recovery point.
3. **Attach stable idempotency keys/event IDs** so consumers handle at-least-once delivery without duplicating effects.
4. **Tag processing state with generation** so consumers do not silently resume stale checkpoints from another timeline.
5. **Never ingest events from forked branches** as authoritative without explicit reconciliation.
6. **Rebuild projections/caches** from the restored source, or mark them unready and disable dependent features.
7. **Never rely solely on wall-clock timestamps** to resolve winners: use well-defined sequences/versions/commit checkpoints and business rules.

When pre-incident write outcomes are ambiguous (client timed out yet server may have committed), retrying into the new cluster can duplicate transactions. Look up status/idempotency in the authoritative source; if the recovery point lacks an acknowledged transaction, reconcile with external systems or execute compensating business steps.

## 14. Avoiding Misrouted Connections: DNS, Pools, Rollouts, and Credentials

### 14.1. DNS Is Not a Fencing Mechanism

Short DNS TTLs steer **new connections**; they do not close open sockets, force every runtime/JVM/driver to flush DNS caches immediately, or guarantee uniform TTL compliance. An instance can hold onto an old `MongoClient` or `CqlSession` for hours unless drained.

During cutover:

1. Stop issuing new write requests to the old generation.
2. From the control plane, disable write permissions to the old target.
3. Drain in-flight requests within a deadline, handling ambiguous outcomes via idempotency.
4. Close or replace old `MongoClient`, Redis clients, Cassandra `CqlSession`, and Neo4j `Driver`/`Session`.
5. Build fresh clients/pools from verified routes; check TLS and endpoint identities.
6. Add instances back into traffic pools only after smoke tests pass.

For partial zero-downtime, you can permit **read-only mode** during transition when read data meets business rules. Never equate a green HTTP health check with safe write readiness.

### 14.2. Environment-Scoped Credentials

A vital defense is giving **each environment distinct service identities and credentials** scoped solely to their database/keyspace/graph/cache namespaces. DR test credentials must not be able to write to production; old-generation credentials can be revoked or blocked at network/proxy layers upon transfer.

Never put production superuser secrets into test restores. Manage role grants/revocations from a trusted audited source. In full-region-loss architectures, verify that credential/network revocation still works under the assumed failure mode; otherwise do not claim solid fencing.

## 15. Readiness: Exposing Services Safely, Not Just by `ping`

Adding a service to a load balancer the instant DB pings pass is premature. A recovery readiness policy should verify:

| Condition | Verification Method | Action on Failure |
| --- | --- | --- |
| Verified route matches current generation | Check recovery manifest + target identity via trusted channel. | Reject write traffic. |
| Old-target write fencing active | Confirm via control plane/network/DB + negative probes. | Keep write gate closed. |
| Restored data point verified | Check canaries/sequences/checkpoints and critical business data. | Allow limited reads or close route entirely. |
| Caches/projections match generation | Verify namespace, source checkpoint, replay/rebuild progress. | Bypass cache, disable feature, or delay. |
| Java drivers use new endpoints | Inspect connection/pool targets, reconnects, and topology. | Drain/restart stale instances. |
| Valid permissions and TLS | Check credentials, hostnames, CAs, and scoped read/write probes. | Keep out of traffic. |
| Baseline health and performance | p95/p99, error rates, queues, replication lag, replay backlog. | Shed load or maintain degraded mode. |

Readiness can separate **readReady**, **writeReady**, and **projectionReady**. In Kubernetes or load balancers, avoid letting one `200 OK` health endpoint imply readiness for both reads and writes. Non-HTTP components like workers and cron jobs must obey the same recovery policy.

While writes are paused, APIs should respond consistently per contract—such as `503 Service Unavailable` with business error code `RECOVERY_WRITE_PAUSED` and `Retry-After` when a reasonable estimate exists. Never auto-retry infinitely; clients need idempotency keys and bounded retries/backoff.

## 16. Failback Flow: Do Not Switch Back Just Because the Old Source Revived

Failback also requires fencing because a recovered primary cluster **no longer automatically holds the most accurate data**. A failback runbook can proceed as:

1. Designate the current DR cluster as **source of truth** for generation 42.
2. Keep the old primary cluster isolated/read-only so stale workers cannot resume writing.
3. Rebuild or sync primary cluster data **from the verified source** using datastore-appropriate restore/sync tooling.
4. Reconcile versions/checkpoints, meaningful record counts, indexes, constraints, tenants/scopes, and business payloads.
5. Quiesce writes on DR, lock a recovery checkpoint, and fence the target being demoted.
6. Issue a **new generation** (e.g., 43), publish the new target, and rotate routes/credentials/client pools sequentially.
7. Smoke test and reopen traffic; monitor for instances still targeting the demoted endpoint.
8. Never auto-merge writes from recovered cluster A into cluster B if A forked during the outage; apply explicit conflict resolution.

**Never reuse generation 41** merely because traffic returns to the original host/region. Generation tracks **ownership history and recovery cuts**, not hostnames. Writers from stale epochs must always remain distinguishable across repeated transitions.

## 17. Detecting Misdirected Writes and Stale Data via Telemetry

A recovery dashboard should highlight actionable signals:

| Signal Group | Example Metrics | Significance |
| --- | --- | --- |
| Route & write authority | `active_generation`, `active_target_id`, `write_gate_rejections_total` | Detects instances stuck on old routes or rejected writes. |
| Actual endpoints | Connections per cluster/role, writes hitting decommissioned targets. | Spots undrained pools or workers. |
| Recovery checkpoints | `source_recovery_point_lag_seconds`, `projection_checkpoint_lag_seconds` | Shows whether data/read models align with the recovery point. |
| Cache | Cache namespace generation, hit/miss, stale-generation rejects, refill load. | Reveals stale cache usage or cache stampedes. |
| Consumers & retries | Pending events, replay counts, detected duplicates, retry queue age. | Flags replayed or backlogged events. |
| Readiness | `read_ready`, `write_ready`, `projection_ready` per service/cluster. | Tracks gating per capability. |
| Service quality | p95/p99 latency, error rate, connection timeouts, saturation. | Shows cutover stability. |

Metric names are **illustrative**; avoid high-cardinality labels like order IDs, tenant IDs, or endpoints embedding secrets. Routing decision logs should capture generation, logical dataset, normalized target identity, operation, outcome, and correlation ID—never tokens, passwords, payloads, or PII.

Critical alerts to configure:

- Any **successful write** to a revoked environment after promotion time.
- Any instance still reporting an old generation past the drain deadline.
- Two independent targets concurrently receiving writes for the same single-writer logical dataset.
- Read models serving wrong generations or checkpoints mismatched with the recovery point.
- Source-of-truth mutations from workers/consumers not transitioned to the new generation.

Do not count only rejected stale writes: **wrongly accepted writes** prove fencing failed and must trigger an inconsistency incident.

## 18. Testing Negative Conditions Before Declaring Complete

Build a lab with two clusters A/B or two isolated data namespaces, a simulated control plane with explicit policies, and caches/workers capable of holding stale connections. Use synthetic data and reversible actions.

| Test Scenario | Outcome to Prove |
| --- | --- |
| Old client keeps socket to A after B promoted | Writes from old client fail at A; error logged. |
| DNS flips to B while connection pool stays open | Old instance drained/blocked by gate; zero out-of-scope writes. |
| Control plane temporarily unreachable | Write gate fails closed per policy; never falls back to last-seen target. |
| Two operators concurrently request promotion | Only one valid generation/owner confirmed; never opens two writers. |
| Worker holds pre-incident message, retries post-promotion | Stops or re-evaluates generation/target; processes idempotently on B. |
| Redis still holds generation 41 keys when 42 active | API never serves stale g41 data; controlled refill. |
| Old Cassandra node/DC reconnects | Never injects forked writes; reconciles without letting stale data win. |
| Stale Neo4j bookmark/graph projection | Never used to assert g42 state; projection verified/rebuilt. |
| Write request sent and timed out at cutover | Outcome verified without blind retry creating duplicates. |
| Restore test accidentally configures production credentials | Permission/network guards block production writes; clear failure raised. |
| Failback to primary region with new generation | Still single owner; writers from both prior generations rejected. |
| An index/projection still rebuilding | Feature-scoped readiness remains closed or compliant degraded mode active. |

### 18.1. Illustrative JUnit 5 Write-Gate Test

```java
@Test
void blocksWriteWhenRouteIsOldOrDisabled() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-11-29T10:00:00Z"), ZoneOffset.UTC);

    RecoveryControlPlane cp = () -> new RecoveryRoute(
        "dr-b", 42, true, Instant.parse("2026-11-29T10:01:00Z"));

    RecoveryWriteGate gate = new RecoveryWriteGate(cp, clock);

    assertDoesNotThrow(() -> gate.requireWritable("dr-b"));
    assertThrows(RecoveryWriteBlockedException.class,
        () -> gate.requireWritable("primary-a"));
}

@Test
void blocksWriteWhenRouteLeaseExpired() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-11-29T10:02:00Z"), ZoneOffset.UTC);

    RecoveryControlPlane cp = () -> new RecoveryRoute(
        "dr-b", 42, true, Instant.parse("2026-11-29T10:01:00Z"));

    assertThrows(RecoveryWriteBlockedException.class,
        () -> new RecoveryWriteGate(cp, clock)
            .requireWritable("dr-b"));
}
```

Imports/definitions outside `RecoveryWriteGate` are omitted. Unit tests verify only the **application guard**; integration tests must prove credential/network/proxy or resource fencing genuinely causes **writes at the old cluster to fail**, even when old processes ignore control-plane updates.

### 18.2. Controlled Split-Brain and Failback Drills

In the lab, simulate A losing contact with the coordinator while still alive as B is restored. Keep a writer attempting to write into A via an existing connection. Once B opens for writes, prove writer A is **blocked at the write-processing layer**. If unproven, the architecture violates the single-owner invariant; never mark PASS merely because restarted Java instances see B.

Proceed to failback from B to A (rebuilding A from B's verified data). Assign generation 43, verify all clients/workers switch cleanly to A, and ensure generation 42 transactions cannot silently write into demoted B.

## 19. Recovery Transition Control Runbook

An actionable runbook covers:

1. **Start incident:** record logical dataset, affected services/workers, failure scenario, RPO/RTO targets, and coordinator.
2. **Block write sources:** pause write routes, scheduled jobs, outbox relays, message consumers; bound in-flight requests.
3. **Establish fencing:** revoke or block write rights to old target, verify via policies/infra and negative probes; keep write mode closed while uncertain.
4. **Select recovery point:** pick clean, consistent snapshot/logs/checkpoints and estimate potential data loss.
5. **Restore data and dependencies:** provision databases/clusters, schemas/indexes, permissions, KMS, TLS, networking, app runtime, and endpoints.
6. **Cross-store reconciliation:** align MongoDB source of truth, Cassandra events, Neo4j read models, and Redis caches per design; never mix forked branches.
7. **Promote generation:** publish new route and generation from authenticated control plane, issue fresh credentials and client pools.
8. **Smoke test:** read known records, write to permitted test namespace, verify stale-target write rejection, check idempotency and checkpoints.
9. **Phased traffic opening:** prioritize verified capabilities, monitor metrics, retries, and any instances still contacting the old target.
10. **Post-cutover watch:** monitor stale reads, consumer backlogs, projection lag, cache refills, write-gate rejections, and misdirected writes.
11. **Failback only after reconciliation:** never merge or auto-route back to the old cluster without proving accurate data and ownership.
12. **Close incident:** record actual milestones, generations, disabled targets, lost/recovered records, RPO/RTO compliance, and test evidence.

Runbooks must specify **who can authorize promotion**, fallback behavior if the control plane or secrets manager is also degraded, and where evidence is stored. A technically valid admin command run against the wrong namespace can be devastating; verify environment identity before any destructive or permission-changing step.

## 20. Plausible-Sounding Approaches That Are Not Safe Enough

1. **"Just update DNS and we're done."** Open sockets/pools and client topology discovery can stick to the old cluster.
2. **"Primary-only reads eliminate stale data."** A restored primary can still be behind client expectations or from a different history branch.
3. **"Old replicas reviving will auto-reconcile with the new cluster."** Forked histories or conflicts require DB-aware handling and reconciliation, never blind auto-merging.
4. **"Checking epoch at request start suffices."** Authority can shift between check and write; without resource-level fencing, races persist.
5. **"Lease timeouts guarantee split-brain prevention."** Old writers can keep acting on resources that ignore lease tokens or during partitions.
6. **"Everything in Redis is cache."** Idempotency keys, sessions, and queues may be non-regenerable; classify before deleting.
7. **"Closing the HTTP API stops all writers."** Consumers, batches, retries, schedulers, admin scripts, and CDC can keep writing.
8. **"If the new DB answers `ping`, we are `writeReady`."** Recovery point, fencing, origin integrity, permissions, and projection state remain unverified.
9. **"Dual-write to both clusters to be safe."** Dual writes without explicit consistency/conflict protocols create messy divergence.
10. **"Putting generation in the key solves it."** Old instances can keep using the old generation unless drained and fenced.
11. **"Failback just switches back to the pre-incident endpoint."** Old endpoints may hold forked branches; resync from source of truth and bump the epoch.
12. **"Testing restores with production credentials is handier."** Separate credentials and networks so recovery ops can never write to live production accidentally.

## 21. Practical Exercise

**Context:** a Java service stores orders in MongoDB (source of truth), events in Cassandra, relationship graphs in Neo4j, and caches in Redis. After a region A outage, data is restored to region B at `09:56` under generation 42. One stale pod, one consumer, and a generation 41 Redis namespace remain around.

Design a solution guaranteeing safe data and routing:

1. **Map read/write paths** before and after cutover. List every writer: HTTP services, workers, schedulers, CDC/outbox relays, migrations/scripts, and ops tools.
2. **Define a recovery manifest** with logical dataset, target identity, generation, read/write permissions, recovery point, and readiness states. Identify the trusted control plane and service refresh mechanism.
3. **Specify three invariants** for single-writer, stale reads, and replay. Pinpoint where real fencing is enforced, explaining why `if (epoch == currentEpoch)` in service code fails under partitions.
4. **Implement the Java write gate** from the lesson's interfaces; write tests for stale routes, expired routes, unreachable control plane, and non-allowlisted endpoints.
5. **Switch MongoDB clients**, Redis clients, Cassandra `CqlSession`, and Neo4j `Driver` to route B; detail draining/closing old pools and verifying live connectivity.
6. **Clean caches by generation** and verify event checkpoints/graph projections align with restored MongoDB without wiping keys outside the app's namespace.
7. **Rehearse split-brain** in an isolated lab: keep an old writer at A, promote B, and prove A writes fail even with open sockets.
8. **Test replay** of an event emitted pre-cutover arriving at B post-cutover; prove zero duplicate effects and zero use of forked-branch checkpoints.
9. **Simulate failback**: restore A from B's accurate source, assign generation 43, verify A takes ownership while B is fenced without mixing histories.
10. **Produce a report** covering recovery point, cutover duration, rejected stale writes, stale-cache rejections, readiness states, and data reconciliation evidence.

**Completion criteria:** the Java application never reads caches or projections from the wrong recovery history, never writes outside the promoted target, old writers/workers are fenced independently of in-memory state, all clients/drivers rebind to the right routes, multi-store data reconciles by checkpoint, and failover/failback procedures pass negative tests in an isolated environment.

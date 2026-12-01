# Looking Up Routing Metadata and Handling Stale Location Maps

In a **sharded** NoSQL system, data no longer lives on one machine. Before reading or writing an Order, User, or Inventory item, the application, driver, proxy, or coordinator must determine **which shard owns that data** and **which replica may serve the request**. The information guiding this decision is collectively called **routing metadata**: the map from shard key, hash slot, token range, or bucket to current shard, node, and ownership.

Difficulty arises when that map **changes while the system is live**. A range moves from Node A to Node B, a shard splits, a new leader is elected, or replica-group membership shifts after a network fault. A router that has not yet received the update can hold a **stale routing map** and send requests to an endpoint no longer holding authority. For reads, this may add latency or errors; for writes, without proper ownership controls, a routing mistake can cause **dual active writers** or **retries duplicating business side effects**.

This lesson focuses on **looking up routing metadata, detecting stale maps, refreshing, redirecting, safe retries, and protecting write authority during shard transitions**. Examples cover MongoDB, Cassandra/ScyllaDB, Redis Cluster, Elasticsearch/OpenSearch, and DynamoDB, along with timelines, diagrams, pseudocode, and exercises.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **logical shard**, **physical node**, **replica**, **router**, and **metadata authority**.
2. Explain shard lookups via range maps, hash slots, token rings, or tenant directories.
3. Identify causes of stale metadata caches: migrations, rebalancing, splits, failovers, topology changes, and delayed invalidation events.
4. Distinguish **placement epoch**, **leader term**, **metadata revision**, and **document version**.
5. Design a **`NOT_OWNER` → refresh → bounded retry** flow without creating double writes.
6. Understand why **timeout after commit** differs fundamentally from **server rejection prior to mutation**.
7. Use request IDs/idempotency ledgers, ownership fencing, and checkpoints during resharding.
8. Distinguish Redis Cluster `MOVED` and `ASK` redirects.
9. Analyze the differing routing layers across MongoDB, Cassandra, Elasticsearch/OpenSearch, and DynamoDB.
10. Design fault-injection tests verifying route freshness, latency, write outcomes, and business invariants.

## 2. Running Scenario: Tenant Moving from Shard A to Shard B

Suppose an Order:

~~~json
{
  "tenantId": "merchant-a",
  "orderId": "O900",
  "status": "PAID",
  "version": 17
}
~~~

Initially, the router caches:

~~~text
tenantId = merchant-a
  -> logicalShard = orders-7
  -> currentOwner = Node A
  -> placementEpoch = 41
~~~

Because Node A is overloaded, the system moves `orders-7` to Node B. After copying data, catching up writes, and performing a safe cutover, the authoritative metadata source updates to:

~~~text
tenantId = merchant-a
  -> logicalShard = orders-7
  -> currentOwner = Node B
  -> placementEpoch = 42
~~~

Yet one API instance still holds cached epoch 41:

~~~text
              Router R1                      Metadata authority
           cached epoch 41                       epoch 42
                  |                                 |
                  v                                 v
              owner A                           owner B
                  |
                  v
            Request arrives at A
                  |
          A no longer holds write authority
~~~

A sound router must **detect the stale location, fetch the fresh map, and resend to the right owner**. More importantly, Node A must **never continue committing** once write authority moves to B.

### 2.1. Three States That Must Not Be Equated

| Result at Old Owner | What We Know | Safe Action |
| --- | --- | --- |
| `NOT_OWNER_BEFORE_APPLY` | Server guarantees mutation was **not applied** | Refresh map and reroute within retry policy |
| Timeout / connection reset | Mutation **may have committed** | Look up outcome by ID or return PENDING; no blind retry |
| Old owner still commits post-cutover | Two owners can write concurrently | Safety bug; requires fencing and reconciliation |

**Stale routing should only add a refresh hop or yield a recoverable error—never silently lose data or double-write.**

## 3. What Does Routing Metadata Contain?

A conceptual record:

~~~json
{
  "logicalShardId": "orders-7",
  "keyRange": {
    "startInclusive": "tenant-a",
    "endExclusive": "tenant-g"
  },
  "replicaGroupId": "rg-7",
  "members": ["node-b", "node-c", "node-d"],
  "writeAuthority": "node-b",
  "placementEpoch": 42,
  "directoryRevision": 1084,
  "migrationState": "ACTIVE"
}
~~~

This is an **illustrative model**, not a vendor-mandated format.

| Field | Role |
| --- | --- |
| `keyRange` / hash slot / token | Defines which keys belong to this data unit |
| `logicalShardId` | Shard identity; can stay constant across physical-owner moves |
| `replicaGroupId` | Set of nodes holding copies of the shard |
| `members` | Current replica list per topology |
| `writeAuthority` | Write owner if protocol uses a leader/single owner |
| `placementEpoch` | Generation of placement/ownership |
| `directoryRevision` | Snapshot/routing-table version |
| `migrationState` | Moving vs. steady state |

### 3.1. Three Decision Layers

~~~mermaid
flowchart TD
    A["Routing key: tenantId + orderId"] --> B["Find logical shard"]
    B --> C["Resolve placement: shard -> replica group"]
    C --> D["Select leader/quorum/replica per operation"]
    D --> E["Node verifies authority and business condition"]
    E --> F["Read or mutation"]
~~~

Layer 1: `key → logical shard`.

Layer 2: `logical shard → replica group/physical nodes`.

Layer 3: `replica group → node permitted to serve the read/write`.

On a **range split**, Layer 1 changes. On a **shard move**, Layer 2 changes. On a **leader failover**, Layer 3 changes. A request can misroute at one or multiple layers.

### 3.2. Logical Shards Differ from Physical Nodes

Node A can host multiple shards; one shard can have replicas on A, B, and C. Therefore:

~~~text
logicalShardId != nodeId
replicaCount    != shardCount
~~~

Never build a static directory `orderId → hostname` assuming shards never relocate.

### 3.3. Versions With Different Meanings

**Document version:** `O900: 17 → 18`, tracking Order state changes.

**Placement epoch:** `orders-7: A/41 → B/42`, tracking ownership generation.

**Metadata revision:** `1083 → 1084`, tracking updates to the directory or cluster state.

**Leader term:** Election generation of a replica group under consensus.

Never infer:

~~~text
Order.version == placementEpoch == directoryRevision == leaderTerm
~~~

Each token has its own **scope and increment rules**. Comparing epochs is only meaningful within the exact scope defined by the protocol.

## 4. Control Plane and Data Plane

The **control plane** manages topology, shard placement, metadata versions, rebalancing, and ownership.

The **data plane** receives and executes reads/writes against shards.

~~~mermaid
flowchart LR
    Client["Application"] --> Router["Driver / Router cache"]
    Router --> DataA["Shard group A"]
    Router --> DataB["Shard group B"]
    Meta["Metadata authority"] -.->|"Placement updates"| Router
    Meta -.->|"Ownership / term"| DataA
    Meta -.->|"Ownership / term"| DataB
~~~

### 4.1. Why Not Query the Control Plane on Every Request?

Suppose an application handles 40,000 reads/s. If every request ran:

~~~text
read metadata -> resolve shard -> read data
~~~

the metadata authority would become a bottleneck and add a round trip to every call. That is why systems rely on **client/driver/router caches**.

### 4.2. Caches Are Fast, Never Eternal Authority

~~~text
cache["orders-7"] = {owner:"A", epoch:41, fetchedAt:T0}
~~~

The cache reflects only what the router knew at T0. If the control plane commits epoch 42 at T1, the cache goes stale immediately even before TTL expires.

**Server-side owner validation and fencing** are what protect write safety while routers catch up.

### 4.3. Metadata Authority Must Also Be Consistent

If two independent metadata servers can confirm two conflicting owners simultaneously, clients receive contradictory routes. Critical shard ownership normally needs **a quorum/consensus commit protocol or equivalent coordinator**, not two unsynchronized copies of a config file.

## 5. Ways to Look Up a Shard from a Key

### 5.1. Range-Based Routing

~~~text
[-inf, tenant-g)      -> Shard 0
[tenant-g, tenant-p)  -> Shard 1
[tenant-p, +inf)      -> Shard 2
~~~

The router finds the range holding `tenantId`. After a split:

~~~text
OLD:
[tenant-g, tenant-p) -> Shard 1

NEW:
[tenant-g, tenant-m) -> Shard 1
[tenant-m, tenant-p) -> Shard 3
~~~

A router with the old map sends `tenant-n` to Shard 1. Sometimes the **logical shard mapping** itself changes, not merely physical hosts.

### 5.2. Hash Slots

~~~text
key -> hash slot -> owner node/group
~~~

A key's hash stays **constant** even when its slot moves from A to B. The change lives in `slot → owner`—clearly illustrated in Redis Cluster.

### 5.3. Token Ring

Partition keys hash to tokens, and token ranges map to replica sets per topology and replication strategy. Token-aware drivers consult topology metadata to pick an optimal coordinator/replica. Node joins/leaves can leave **ring metadata stale**.

### 5.4. Tenant/Bucket Directory

~~~text
tenant-a / bucket-0 -> Shard 3
tenant-a / bucket-1 -> Shard 5
tenant-b / bucket-0 -> Shard 1
~~~

A directory enables flexible tenant or bucket relocation. Metadata still requires versioning, caching, consistent snapshots, and migration safety.

### 5.5. Multi-Layer Mapping

~~~text
tenantId, orderId
   |
bucket = stableHash(orderId) % 16
   |
directory[tenantId,bucket]
   |
logicalShardId
   |
placement[logicalShardId]
   |
replicaGroup / write authority
~~~

**Picking the right shard is not the same as picking the right replica.** A lagging replica inside that shard may violate read-after-write; a reachable node may no longer hold commit authority.

## 6. Why Does Metadata Go Stale?

| Cause | Which Map Changes? | Impact on Stale Router |
| --- | --- | --- |
| Node add / rebalance | Shard → node | Extra hop, redirect |
| Range split / merge | Key range → shard | Hits wrong logical shard |
| Move tenant / bucket | Directory mapping | Targets old owner |
| Leader failover | Replica group → leader | Sends writes to follower / deposed leader |
| Node join / leave | Replica membership | Suboptimal coordinator/replica choice |
| Network partition | Authority / reachability | Timeouts, lost quorum |
| Cache TTL | Refresh has not fired yet | Continues using old snapshot |
| Delayed push notifications | Out-of-order revision | Cache risks applying stale updates |
| Router restarts from stale snapshot | Stale bootstrap metadata | Needs refresh before trusting map |
| Schema / config rollout | Routing algorithm version | Old client hashes differently from new client |

### 6.1. Short TTLs Do Not Eliminate the Stale Window

~~~text
t=0 ms: Router fetches epoch 41, TTL 100 ms.
t=1 ms: Control plane commits epoch 42.
t=2 ms: Router sends request using epoch 41.
~~~

No TTL prevents the race at t=2. Safe designs still rely on **old-owner rejection/redirects and authority checks**.

### 6.2. Reachability Is Not Ownership

Node A replying to ping does not prove A is still owner. Node B suffering a transient disconnect does not license routers to send writes arbitrarily to Node C.

**Reachable ≠ allowed to commit.**

## 7. Timeline: Stale Epoch-41 Map Routing to Node A

Timestamps below are illustrative lab figures on a shared timeline:

| UTC | Component | Event | Outcome |
| --- | --- | --- | --- |
| 09:00:00.000 | Router R1 | Caches map | `orders-7 → A, epoch=41` |
| 09:00:01.000 | Migrator | Finishes catch-up to B | B holds confirmed data |
| 09:00:01.050 | Authority | Commits cutover | `orders-7 → B, epoch=42` |
| 09:00:01.060 | Node A | Write authority revoked | Fenced |
| 09:00:01.080 | Client | Sends mutation `op-810` | Update O900 |
| 09:00:01.085 | R1 | Sends to A with epoch 41 | Stale cache |
| 09:00:01.090 | A | Returns `NOT_OWNER` | **Mutation not applied** |
| 09:00:01.095 | R1 | Refreshes metadata | Receives epoch 42 |
| 09:00:01.100 | R1 | Sends to B | Keeps `op-810` |
| 09:00:01.110 | B | Applies update | Order v17 → v18 |
| 09:00:01.115 | Client | Receives SUCCESS | Owner B |

### 7.1. Why Is This Execution Safe?

- A genuinely rejected **before mutation**.
- B held authority at commit time.
- Data/deltas had reached B up to the cutover boundary.
- The router preserved the same logical operation ID across retry.
- B checked business conditions/document version independently of placement epoch.

### 7.2. Epochs Must Be Enforced Where Writes Commit

Illustrative request:

~~~json
{
  "shardId": "orders-7",
  "expectedPlacementEpoch": 41,
  "logicalOperationId": "op-810",
  "orderId": "O900",
  "expectedOrderVersion": 17,
  "newStatus": "SHIPPED"
}
~~~

An epoch token helps only if the server/protocol **verifies ownership at commit time**. A client merely attaching `41` in JSON will not stop Node A from writing wrongly if A accepts writes unconditionally.

### 7.3. Business Conflicts Differ from Routing Conflicts

B may be the rightful owner yet return `ORDER_VERSION_CONFLICT` because another worker already moved O900 from v17 to v18.

Never handle a business conflict by switching routes or forcing a write with a bumped version. Re-read the entity and re-evaluate business intent.

## 8. Timeout After Commit: A Completely Different Timeline

| UTC | Event |
| --- | --- |
| 09:02:00.000 | Router sends `reserve(op-900)` to A while epoch 41 is still valid |
| 09:02:00.010 | A commits stock 10 → 9 |
| 09:02:00.012 | Response is lost on the network |
| 09:02:00.020 | Cutover to B with caught-up state |
| 09:02:00.050 | Router sees timeout |
| 09:02:00.060 | Router refreshes map to epoch 42 |

At this moment, you **cannot assume A did not apply the write**. Blindly resending the decrement to B could drop stock 9 → 8 even though only one `op-900` intent existed.

### 8.1. Handling Matrix

| Attempt Result | Can We Know It Applied? | How to Retry? |
| --- | --- | --- |
| `NOT_OWNER_BEFORE_APPLY` with clear guarantee | Not applied on that server | Refresh and retry per contract |
| `CONDITIONAL_CHECK_FAILED` | Precondition failed | Handle business conflict; no blind retry |
| `TIMEOUT` / connection reset | **Unknown** | Check idempotency/tx status; return PENDING if unresolved |
| `SUCCESS` with proper ack | Applied per promised durability | Return result; do not re-execute |

### 8.2. Migrate Deduplication State Too

If you copy Orders and Inventory yet forget the **idempotency ledger**, B will not know `op-900` already ran before cutover.

~~~json
{
  "logicalOperationId": "op-900",
  "payloadHash": "hash-of-reservation-intent",
  "state": "SUCCEEDED",
  "reservationId": "R900",
  "appliedOrderVersion": 18
}
~~~

Ledgers and mutations must coordinate within a transaction boundary **or recoverable workflow**. Deduplication records must outlive retry/replay windows and migrate intact alongside shards.

### 8.3. Logical Request vs. Attempt

~~~text
logicalOperationId = op-900
  attempt-1 -> sent to A -> TIMEOUT (unknown outcome)
  attempt-2 -> sent to B -> must inspect dedup/status
~~~

Never count two retry attempts as two separate inventory reservations.

## 9. Ownership Fencing and Preventing Split Ownership

Suppose metadata already transferred epoch 42 to B, while A is partitioned from the authority and still believes epoch 41 holds:

~~~text
A: accepts write X, stores on old copy.
B: accepts write Y, stores on new copy.
~~~

Forked mutations cause lost updates or break invariants like “at most one passenger booked per seat”.

### 9.1. Fencing Tokens / Ownership Generations

Core idea:

~~~text
Shard orders-7:
  epoch 41 -> Owner A
  epoch 42 -> Owner B

Once epoch 42 is committed:
  writes from old owner / epoch 41 cannot commit.
~~~

**Fencing must be enforced at the commit boundary.** Merely sending a “please stop” notice to A fails if a partition drops that notification.

### 9.2. Health Checks Do Not Prove Write Authority

`isLeader=true` in memory or `/health=200` does not mean a process still holds quorum or authority. Leader election, terms, leases, and consensus protocols must enforce safety under your fault model.

### 9.3. Never Hand-Roll Dual-Write During Migration

Application-level parallel writes:

~~~text
UPDATE A
UPDATE B
~~~

do not turn two writes into one transaction. A crash between calls, concurrent update reordering, or dropped responses causes divergence. Where engines offer online migration, rely on **supported protocols/primitives** rather than blind dual-writes.

## 10. Typical Shard Movement Phases

~~~mermaid
flowchart TD
    A["PLANNED: choose range and target owner"] --> B["COPYING: copy snapshot"]
    B --> C["CATCHING_UP: apply post-snapshot writes"]
    C --> D["CUTOVER_READY: verify data watermark"]
    D --> E["FENCE old owner and transfer authority safely"]
    E --> F["PUBLISH new epoch mapping"]
    F --> G["New owner ACTIVE"]
    G --> H["Old owner REDIRECT/DRAIN"]
    H --> I["CLEANUP after safe retention window"]
~~~

This diagram is a **conceptual model**, not a universal vendor algorithm. Authority handoff and metadata updates must follow strict protocol ordering so two active owners never overlap.

### 10.1. Snapshots Alone Are Not Enough

~~~text
T1: Snapshot O900 v17 copied from A to B.
T2: A commits O900 v18.
T3: B takes over as owner.
~~~

If B holds only v17, update v18 is lost. You need **change-log/CDC catch-up or an equivalent mechanism**, plus a well-defined cutover watermark.

### 10.2. In-Flight Requests

A request might reach A while A still holds authority yet deliver its response **after** cutover. Never infer which epoch a mutation ran under solely from response arrival time; inspect commit logs or authority records.

### 10.3. Old Owners May Redirect, Never Independently Write

During a grace window, A may still retain metadata to redirect or safely forward per protocol; that is **never permission to accept independent writes** once B holds authority.

## 11. Ways to Detect Stale Maps

| Mechanism | Pros | Limitations |
| --- | --- | --- |
| TTL | Simple to implement | Stale throughout TTL window |
| Periodic polling | Recovers from missed notifications | Extra lookups and lag |
| Watch/push invalidation | Fast propagation | Events can lag, drop, or disconnect |
| Epoch/revision | Detects newer vs. older maps | Must compare within same scope |
| `NOT_OWNER`/redirect | Refreshes right when needed | First post-move request pays extra hop |
| Trusted metadata lookup | Checks live authority | Bottleneck if invoked on every request |
| Intermediate router/coordinator | Simpler clients | Adds network hop and router dependency |

### 11.1. Combining Multiple Strategies

A robust client/router may:

1. Load a metadata snapshot at startup.
2. Cache it in driver/router memory.
3. Subscribe to topology-change watches.
4. Poll periodically to heal missed events.
5. Refresh immediately upon stale-route responses.
6. Regardless, rely on the server to validate ownership at commit.

### 11.2. Negative Caches Can Go Stale Too

A router once cached `tenant-x NOT_FOUND`; moments later the tenant was provisioned. If negative entries linger too long, valid requests fail. Apply TTL/invalidation/versioning policies to **missing-route entries** as well.

### 11.3. Mixed Metadata Snapshots

Revision 10:

~~~text
[a,m) -> A
[m,z) -> B
~~~

Revision 11:

~~~text
[a,g) -> A
[g,z) -> C
~~~

If a router combines the first entry from revision 10 with the second from revision 11, `[g,m)` ends up overlapping or gapped depending on order. Apply **consistent snapshots or sequenced/revisioned deltas**—never stitch uncoordinated entries purely by network arrival order.

## 12. Redirects, Refreshes, and Bounded Retries

~~~mermaid
flowchart TD
    A["Operation with routing key"] --> B["Resolve cached route"]
    B --> C["Send to endpoint"]
    C --> D{"Response?"}
    D -->|SUCCESS| E["Return result"]
    D -->|NOT_OWNER before mutation| F["Invalidate/refresh metadata"]
    F --> G{"Fresh map and retry budget left?"}
    G -->|Yes| B
    G -->|No| H["Routing unavailable"]
    D -->|Timeout / unknown outcome| I["Look up logical operationId"]
    I --> J{"Applied?"}
    J -->|Yes| E
    J -->|Proven unapplied| F
    J -->|Unknown| K["PENDING / reconciliation"]
    D -->|Business conflict| L["Return conflict, do not force write"]
~~~

### 12.1. When Is Rerouting Safe?

Rerouting is appropriate when the server gives a trustworthy guarantee **that no mutation was applied**, and retry budget remains. Never treat a generic connection drop as proof nothing committed.

### 12.2. Prevent Infinite Loops

~~~text
maxRouteRetries = 3       (example)
deadline = 800 ms         (example)
backoff = exponential with jitter
refresh on newer epoch
detect repeated endpoint+epoch
~~~

Exact numbers depend on SLOs and database mechanics. If A points to B while B points back to A, the router must **detect the loop and abort**, avoiding hammering the control plane.

### 12.3. Hints Are Not Unverified Gospel

Redirects may carry suggested endpoints/revisions. Clients must accept endpoints only inside **trusted cluster/namespace boundaries** with verifiable metadata. Never connect blindly to arbitrary hosts returned in untrusted responses.

## 13. Java Pseudocode for Routing Retries

The snippet below uses hypothetical interfaces to show **branching logic**, not an official client for any specific NoSQL store:

~~~java
WriteResult routeWrite(WriteRequest request, Deadline deadline) {
    if (request.logicalOperationId() == null) {
        throw new IllegalArgumentException("Missing operation ID");
    }

    Set<String> visited = new HashSet<>();

    for (int attempt = 0; attempt < 4; attempt++) {
        deadline.throwIfExpired();
        Route route = directory.resolveCached(request.routingKey());
        String hop = route.owner() + "@" + route.epoch();

        if (!visited.add(hop)) {
            directory.forceRefresh(request.routingKey());
            continue;
        }

        try {
            return rpc.write(
                route.owner(),
                request.withPlacementEpoch(route.epoch()),
                deadline
            );
        } catch (NotOwnerBeforeApplyException ex) {
            // Server guarantees the mutation was not applied.
            directory.invalidateIfEpochNotNewer(
                request.routingKey(), route.epoch()
            );
            directory.forceRefresh(request.routingKey());
        } catch (UnknownWriteOutcomeException ex) {
            // Never automatically resend a mutation that may have committed.
            return operationTracker.resolveOrPending(
                request.logicalOperationId(),
                request.payloadHash(),
                deadline
            );
        }
    }

    throw new RoutingUnavailableException("Too many redirects");
}
~~~

Mandatory assumptions:

- `NotOwnerBeforeApplyException` proves **zero mutation occurred in this attempt**.
- `logicalOperationId` stays constant across retries; per-attempt IDs trace individual hops.
- Servers enforce **ownership fencing**; routers alone never guarantee write safety.
- `operationTracker` queries a reliable dedup ledger or transaction authority.
- `directory.forceRefresh` fetches consistent metadata without overwriting a newer epoch with an older one.
- The deadline covers lookups, RPCs, and retries combined.

## 14. Singleflight to Prevent Thundering Herds

Right after a shard moves, 5,000 requests hold stale epoch 41. If all 5,000 call the control plane independently:

~~~text
5,000 NOT_OWNER responses
  -> 5,000 metadata lookups
  -> control plane overload
  -> slower refreshes
  -> escalating stale errors
~~~

**Singleflight** coalesces concurrent refreshes for the same shard/range:

~~~text
First request: initiates the refresh future.
Subsequent requests: await the same future.
Metadata lookup: runs once per coalescing window.
On completion: all waiting requests share the new snapshot.
~~~

In Java, you can use `ConcurrentHashMap<ShardId, CompletableFuture<Route>>` or similar patterns. Include timeouts, failure handling, and map cleanup upon completion—never cache a failed future permanently.

### 14.1. Never Downgrade Epochs

If the cache already holds epoch 43 and a delayed epoch-42 notification arrives:

~~~text
cached epoch = 43
incoming hint = 42
=> do not downgrade
~~~

Only compare versions within the protocol's defined scope and from trusted sources. With delta streams, detect **skipped/gapped revisions** and fall back to a full snapshot.

### 14.2. TTLs Too Long vs. Too Short

- Too long: more requests hit old owners after moves.
- Too short: higher metadata QPS, cache misses, and elevated p95 latency.
- Zero TTL: fails to eliminate lookup-to-commit races while putting the control plane directly on every hot path.

Combining TTLs, watches, error-driven refreshes, and server-side fencing usually outperforms shrinking TTLs aggressively.

## 15. Redis Cluster: `MOVED` and `ASK`

Redis Cluster illustrates clearly how clients cache a **hash-slot map** and refresh on layout shifts. Keyspace splits into **16,384 hash slots**, each assigned to a cluster node.

### 15.1. `MOVED` — Slot Owner Differs from Client's Target

Illustrative exchange:

~~~text
Client -> Node A:
  GET user:42

Node A -> Client:
  -MOVED 12182 10.0.0.2:6379
~~~

Meaning: the command touches slot `12182`, and Node A directs the client to current owner `10.0.0.2:6379`. A cluster-aware client **resends the command and updates/refreshes its slot map** so future calls route directly.

The slot number and IP above are illustrative—not a claim that `user:42` hashes to 12182 in all configs.

### 15.2. `ASK` — Temporary Redirect Mid-Slot-Migration

During live slot migration, Redis may reply:

~~~text
-ASK 12182 10.0.0.2:6379
~~~

The client must send:

~~~text
Client -> Target:
  ASKING
  GET user:42
~~~

`ASKING` lets the target process that specific command while migration completes. **`ASK` does not indicate a permanent ownership change**, so clients must not overwrite their cached slot table from `ASK` alone.

| Redirect | Meaning | Client Action |
| --- | --- | --- |
| **`MOVED`** | Permanent slot-owner map updated | Reroute and update/refresh slot mapping |
| **`ASK`** | Temporary migration redirect | Send `ASKING` then command to target; do not permanently update owner map from `ASK` alone |

### 15.3. Safe Retries in Redis

- Cap redirect hops and detect loops.
- Connect only to endpoints belonging to the authorized cluster.
- Never confuse `MOVED`/`ASK` with a post-commit timeout.
- Business mutations require idempotency/retry semantics instead of blind replays after unknown outcomes.
- Prefer official Redis Cluster clients or protocol-compliant drivers.

### 15.4. Hash Tags and Multi-Key Operations

Many multi-key commands in Redis Cluster require all keys to sit in the **same hash slot**. Hash tags enable colocation:

~~~text
cart:{tenant-a:user-42}:items
cart:{tenant-a:user-42}:metadata
~~~

Colocation enables multi-key atomicity yet concentrates traffic on one slot. **Multi-key locality and throughput dispersion** remain competing goals to balance.

## 16. MongoDB: `mongos` and Chunk/Range Metadata

In a MongoDB sharded cluster, apps typically connect via drivers to **`mongos`**, which uses shard-key definitions and config-server metadata to route queries.

~~~text
Application / MongoDB driver
          |
        mongos
          |
          +---- Shard A replica set
          +---- Shard B replica set
          +---- Shard C replica set
          |
     Config server metadata
~~~

### 16.1. When Chunks/Ranges Move

A shard-key range moves from Shard A to B while multiple `mongos` routers operate. A `mongos` holding stale metadata may hit A and receive MongoDB's **stale routing / shard version** signals.

Routers and drivers refresh metadata and retry per **official protocol**. Apps should never maintain a custom `orderId → physical mongod host` table bypassing `mongos`.

### 16.2. Do Not Confuse Missing Shard Keys with Stale Maps

If a collection shards on tenant/order, querying:

~~~javascript
db.orders.find({ status: "PAID" });
~~~

must **scatter–gather** across shards because routing predicates are absent. Even the freshest metadata cannot turn this query into a targeted single-shard lookup.

Queries carrying sufficient shard-key predicates:

~~~javascript
db.orders.find({
  tenantId: "merchant-a",
  orderId: "O900"
});
~~~

allow targeted routing depending on exact shard keys and indexes.

### 16.3. Right Routing Does Not Replace `writeConcern`

A write can route to the exact right shard yet still time out with an ambiguous outcome. `writeConcern`, retryable writes, read concerns, and transactions carry their own guarantees. Never react to topology shifts by **manually duplicating writes to both shards A and B**.

### 16.4. Useful Metrics

- Shards touched per query.
- Stale routing events, chunk migrations, and resharding progress.
- Per-shard replica set health.
- Write conflicts, transaction retries, and unknown outcomes.
- p95/p99 latency while the balancer moves data.

## 17. Cassandra and ScyllaDB: Token-Aware Routing

Partition keys hash to tokens. Token ranges plus replication strategies identify replica nodes. **Token-aware drivers** consult topology maps to pick a coordinator close to the replicas.

~~~text
(tenantId, shopId, dayUtc)
           |
       partition key
           |
         token
           |
      token ring map
           |
    coordinator selected
           |
     replicas contacted
~~~

### 17.1. Driver Token Maps Can Go Stale

As nodes join or leave, token ranges and membership shift. Drivers with outdated maps pick suboptimal coordinators.

Unlike Redis Cluster, Cassandra permits **any coordinator to accept the query and forward to replicas**. Thus stale token-aware routing rarely throws a single `NOT_OWNER` error; instead it manifests as extra network hops, timeouts, or tail latency.

### 17.2. Operational Checks

- Did drivers refresh host/topology metadata after bootstrap or decommission?
- Do token-aware and load-balancing policies respect the local data center?
- Is consistency `ONE`, `QUORUM`, or `LOCAL_QUORUM`?
- Which node acts as coordinator and which replicas participate?
- Are nodes streaming, repairing, or under compaction pressure?

### 17.3. Coordinators Differ from Single Owners

With RF=3, multiple replicas hold the partition per replication strategy. The coordinator is not necessarily a single “primary owner”. Consistency levels govern read/write coordination, so never apply Redis's “get `MOVED` then update single owner” model directly to Cassandra.

### 17.4. Timeouts Still Mean Unknown Outcomes

On coordinator or network timeouts, a write may already have persisted on some replicas. Retry policies must respect operation semantics—never swap coordinators and blindly replay non-idempotent side effects.

## 18. Elasticsearch/OpenSearch: Cluster State and Shard Routing

A search index has **primary shards** and **replica shards**. Coordinating nodes inspect shard allocation in cluster state to route operations appropriately.

~~~text
Index + document routing key
            |
       shard number
            |
     cluster state / allocation
            |
    primary / replica location
~~~

### 18.1. Shard Relocation and Topology Caches

Rebalancing and failovers relocate shards across nodes. Cluster-manager protocols propagate updated cluster state so coordinating nodes locate active copies.

Requests can encounter transient routing/recovery errors during relocation. Apps must never build bespoke `documentId → physical host` tables replacing engine routing.

### 18.2. Custom Routing Mistakes Differ from Stale Cluster State

If you index a document with a custom `_routing` value yet omit or alter it on GET/UPDATE, requests look in the wrong shard. That is a **missing/mismatched routing key bug**, not stale cluster state.

### 18.3. Concurrency Tokens Differ from Directory Revisions

Sequence numbers and primary terms (`_seq_no`, `_primary_term`) track optimistic concurrency for document mutations and primary lifecycles. Never conflate them loosely with app-defined directory revisions or placement epochs.

Monitor cluster-state propagation, ongoing relocations, initializing/unassigned shards, retries, and per-shard latency.

## 19. DynamoDB: Physical Routing Is Mostly Service-Managed

DynamoDB manages physical partitions and internal routing transparently. Apps specify partition/sort keys through the SDK and rarely download a `physical partition → server` table or handle manual redirects like Redis Cluster.

### 19.1. Hot Partitions Differ from Stale Routes

A partition key absorbing excessive write QPS triggers throttling. That is a **workload distribution and capacity bottleneck**, not evidence of an outdated SDK partition map.

### 19.2. Application Directories Can Still Go Stale

A SaaS platform might map:

~~~text
tenant-a -> region-1 / orders-table-a
tenant-b -> region-2 / orders-table-b
~~~

When moving a tenant across regions or tables, your application's own directory still needs **versioning, refresh, cutover, and fencing/idempotency**. Keep that distinct from DynamoDB's internal partitioning.

### 19.3. Read Consistency and Global Tables

Hitting the right region/endpoint does not automatically guarantee strong reads or cross-region transactions. Conditional writes, transactions, and global tables carry specific semantics per API, table/index, and configuration.

## 20. Stale Routing vs. Stale Data

**Stale routing:**

~~~text
Router cache: orders-7 -> A / epoch 41
Actual owner: orders-7 -> B / epoch 42
~~~

**Stale data:**

~~~text
Router right: replica group RG-7
Primary B: Order O900 version 18
Follower C: Order O900 version 17
~~~

The second issue is **replication lag / read consistency**, not an outdated shard map. Refreshing placement metadata will not magically advance follower C to version 18.

| Symptom | Where to Investigate |
| --- | --- |
| Request hits old owner | Placement epoch / owner state |
| Replica read sees old value | Replica lag / read consistency mode |
| App cache returns old status | Cache invalidation / versioning |
| Driver uses outdated schema | Schema metadata refresh |
| Revoked permissions still accepted | Authorization / token revocation |

### 20.1. Read-Your-Writes

After a successful write, an application needing fresh reads can:

- Return the updated payload/version directly from the write result.
- Read from the authoritative source under strong consistency.
- Propagate session/causal tokens where supported.
- Wait until read models reach at least the known source version.

Merely routing to the **right shard** does not make every replica serve read-your-writes.

## 21. Security and Tenant Routing

If an authenticated caller belongs to `merchant-a` yet submits `tenantId=merchant-b` in the body, never use that input to read or mutate B's Orders.

Layers to separate:

1. **Authentication:** Who is the caller?
2. **Authorization:** Which tenants/entities may they access?
3. **Routing:** Which shard holds the entity?
4. **Ownership check:** Does this node still hold authority?
5. **Business condition:** Do state and version permit the mutation?

### 21.1. Never Turn Redirects into SSRF

Clients must connect only to endpoints inside trusted clusters/namespaces. Never allow an unverified host from a redirect hint to make an internal client open arbitrary connections.

### 21.2. Restrict Access to Metadata

Routing directories can leak tenant placement, internal hostnames, and region topologies. Never expose full metadata dumps on public debug endpoints, and scrub sensitive fields from metrics and traces.

### 21.3. Data Residency

If contracts pin a tenant to a single region, the control plane must validate placement policies on every shard move. Reaching a healthy node can still violate **data residency obligations** if it sits in a disallowed region.

## 22. When the Metadata Authority Is Unreachable

A router caches owner B at epoch 42 while the control plane becomes temporarily unreachable. Can traffic continue?

**Depends on operation and protocol:**

- If B can still prove valid authority/quorum, operations can continue without consulting the control plane on every request.
- If ownership might have moved and B lacks proof, strong writes may have to wait or fail closed.
- Eventual reads or immutable data may follow looser policies.
- Calling metadata on every single request turns the control plane into a hot-path availability risk.

### 22.1. Dropped Notifications Never Replace Fencing

Old owner A misses the “B is now owner” notice due to a partition. If A can still commit without authority verification, split ownership occurs.

Thus **sending a notification never suffices to revoke write rights**; use quorums, leases, and fencing matched to your fault model.

### 22.2. Even a Metadata Authority Can Split-Brain

Two config servers must never independently publish conflicting active owners for the same shard. Ownership updates require a consistent consensus/commit protocol.

## 23. Observability for Stale Routing

| Metric | Meaning |
| --- | --- |
| `route_lookup_total` | Mapping resolution count |
| `route_cache_hit_ratio` | Whether cache reduces lookups |
| `route_cache_age_ms` | Age of cached routing entries |
| `metadata_revision_seen` | Latest metadata revision observed by routers |
| `stale_route_rejection_total` | Requests rejected by old owners |
| `route_redirect_total` | Redirect count |
| `routing_retry_attempts_total` | Extra load driven by routing retries |
| `routing_retry_exhausted_total` | Requests exhausting retry budgets |
| `metadata_refresh_duration_ms` | Refresh latency cost |
| `metadata_refresh_inflight` | Singleflight / herd-control effectiveness |
| `redirect_loop_total` | Detected redirect loops |
| `ownership_epoch_mismatch_total` | Requests carrying invalid epochs |
| `unknown_write_outcome_total` | Timeouts needing reconciliation |
| `migration_catchup_lag` | Source writes pending on new owner |
| `migration_cutover_duration_ms` | Duration of authority handoff |
| `replica_read_staleness` | Replication data lag (distinct from routing lag) |

### 23.1. RPC Amplification

Suppose in one minute:

~~~text
Logical operations:   100,000
Shard RPC attempts:   112,000
~~~

Under consistent counting:

\[
\text{RPC amplification}=\frac{112000}{100000}=1.12
\]

meaning an average of 1.12 shard RPCs per logical operation. Break down retry reasons before blaming stale routes alone.

### 23.2. Tail Latency

A misrouted request pays:

~~~text
RPC to old owner
+ NOT_OWNER response
+ metadata refresh
+ RPC to new owner
~~~

Even a low stale rate can push p99 upward significantly. Track per shard and operation, not only cluster averages.

### 23.3. Metric Label Cardinality

Never attach raw `orderId`, `requestId`, or every `tenantId` as high-cardinality time-series metric labels. Aggregate by shard and error reason, paired with sanitized sampled traces.

## 24. Python Simulation: Stale Routes and Epochs

This standard-library Python script simulates **one shard, one metadata authority, and a router cache**. It omits real consensus and networking—serving purely to demonstrate reject–refresh–retry flow.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    shard: str
    owner: str
    epoch: int


class NotOwnerBeforeApply(Exception):
    pass


class Authority:
    def __init__(self):
        self.route = Route("orders-7", "A", 41)

    def resolve(self):
        return self.route

    def cutover(self, new_owner):
        old = self.route
        self.route = Route(old.shard, new_owner, old.epoch + 1)


class Node:
    def __init__(self, name, authority):
        self.name = name
        self.authority = authority
        self.order_status = "PAID"
        self.applied = {}

    def write(self, epoch, operation_id, new_status):
        route = self.authority.resolve()

        # Purely an in-memory check against a shared object.
        # Real systems require strict fencing/commit protocols.
        if route.owner != self.name or route.epoch != epoch:
            raise NotOwnerBeforeApply(
                f"owner={route.owner}, epoch={route.epoch}"
            )

        if operation_id in self.applied:
            return self.applied[operation_id]

        self.order_status = new_status
        result = {"status": "SUCCESS", "owner": self.name}
        self.applied[operation_id] = result
        return result


class Router:
    def __init__(self, authority, nodes):
        self.authority = authority
        self.nodes = nodes
        self.cached = authority.resolve()

    def refresh(self):
        self.cached = self.authority.resolve()

    def write(self, operation_id, new_status):
        for _ in range(3):
            route = self.cached
            try:
                return self.nodes[route.owner].write(
                    route.epoch, operation_id, new_status
                )
            except NotOwnerBeforeApply:
                self.refresh()
        raise RuntimeError("routing retry limit reached")


authority = Authority()
nodes = {
    "A": Node("A", authority),
    "B": Node("B", authority),
}
router = Router(authority, nodes)

print("old cache:", router.cached)

# Demo assumes data copied and caught up prior to cutover.
nodes["B"].order_status = nodes["A"].order_status
authority.cutover("B")

print("new authority:", authority.resolve())
print("result:", router.write("op-810", "SHIPPED"))
print("updated cache:", router.cached)
print("A:", nodes["A"].order_status)
print("B:", nodes["B"].order_status)
~~~

Expected output:

~~~text
old cache: Route(shard='orders-7', owner='A', epoch=41)
new authority: Route(shard='orders-7', owner='B', epoch=42)
result: {'status': 'SUCCESS', 'owner': 'B'}
updated cache: Route(shard='orders-7', owner='B', epoch=42)
A: PAID
B: SHIPPED
~~~

### 24.1. Crucial Limitations

- No network partitions, separate processes, quorums, or WALs.
- No in-flight writes crossing cutover.
- No real state/dedup migration across storage boundaries.
- No post-commit timeouts.
- Nodes share an in-RAM authority object, hiding failure detection and consensus.

The script illustrates **refreshing the router cache after old-owner rejection**—not a production-safe distributed algorithm.

## 25. Multi-Client Migration Testing

Run fault injection strictly in isolated lab environments—never drop live production networks casually.

### 25.1. Case A — Redirect Before Mutation

1. Initialize O900 v17 on Shard A, epoch 41.
2. Load epoch-41 map into R1.
3. Copy data to B, catch up logs, and cut over safely.
4. Authority publishes epoch 42; A loses write authority.
5. R1 sends PATCH to A and gets `NOT_OWNER_BEFORE_APPLY`.
6. R1 refreshes and resends the same `logicalOperationId` to B.
7. B applies exactly one mutation and returns v18.
8. Verify via read under proper consistency.

### 25.2. Case B — Timeout After Commit

1. A still holds authority and commits `op-900`.
2. Drop the response.
3. Transfer data plus idempotency state to B and cut over.
4. Router times out, refreshes, and queries `op-900` on the authority.
5. Return prior result or PENDING; **never deduct stock a second time**.

### 25.3. Case C — Redirect Loop

A redirects to B/epoch 42 while B redirects back to A/epoch 41. The router must detect the loop, consult authority, and **fail within retry budget** instead of looping forever.

### 25.4. Case D — Mixed Metadata Revisions

Feed the router range entries from two distinct revisions. Verify it rejects gapped/overlapping snapshots (or catches issues via owner validation) while refreshing a consistent snapshot.

### 25.5. Case E — Herd of Stale Routers

Run 100 routers at epoch 41 and one at epoch 42. Fire load right across cutover; measure redirects, metadata refresh QPS, singleflight coalescing, p95/p99, and invariants.

## 26. Essential Assertions

For Orders:

~~~text
One logicalOperationId -> at most one business effect.
No two independent owners commit conflicting writes after cutover.
Acknowledged pre-cutover mutation must not disappear.
Order document version must not regress.
Strong read contract (if any) must remain valid.
~~~

For Inventory:

~~~text
available >= 0
successfulIndependentReservations
  <= initialAvailable + replenishments
retry same requestId does not reserve again
~~~

**Checking `available >= 0` alone is insufficient**: two orders can confirm against the same last unit while final stock sits at 0 due to a lost update.

### 26.1. Structured Trace

~~~json
{
  "logicalOperationId": "op-810",
  "attemptId": "op-810-attempt-1",
  "routingKey": "merchant-a/O900",
  "logicalShardId": "orders-7",
  "routerCachedEpoch": 41,
  "serverCurrentEpoch": 42,
  "routedTo": "node-a",
  "serverOutcome": "NOT_OWNER_BEFORE_APPLY",
  "clientOutcome": "RETRY",
  "invokedAt": "2026-11-14T09:00:01.085Z",
  "completedAt": "2026-11-14T09:00:01.090Z"
}
~~~

Link the refresh step and attempt on B using the shared `logicalOperationId`.

### 26.2. Clock Skew

Never sort wall-clock timestamps across nodes and treat that as commit order. Record operation IDs, per-shard commit positions/terms, causal traces, monotonic durations, and clock uncertainty bounds.

## 27. Diagnostic Matrix

| Symptom | Likely Cause | What to Inspect |
| --- | --- | --- |
| First post-move request slow, subsequent fast | Stale route cache | Redirects, refreshes, cache age |
| A ↔ B redirect ping-pong | Divergent metadata | Epochs, authority, loop guards |
| Hits right shard yet reads stale state | Replica lag | Read consistency / source version |
| p99 spikes when adding nodes | Rebalancing / extra hops | Ongoing migrations, refreshes |
| One tenant frequently times out | Hot partition or stale directory | Per-tenant load, route map |
| Divergent Order versions post-cutover | Split ownership | Fencing, commit logs |
| Stock drops twice after timeout | Blind retry / missing dedup | Idempotency ledger state |
| Sudden metadata service overload | Thundering herd | Singleflight / jitter |
| Search index misses recent writes | CDC/index lag | Source version, lag |
| Queries lacking shard key run slow | Scatter–gather | Query predicates |
| `NOT_OWNER` despite fresh cache | Control/data plane skew | Owner term, authority health |

## 28. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Caching routes forever | Writes keep hitting deposed owners | Watch / TTL / error refresh |
| Relying solely on TTL | Stale race remains open | Server-side fencing |
| Using hostnames as shard IDs | Breaks relocation | Decouple logical shard IDs |
| Mixing doc version with placement epoch | Confuses state with location | Keep tokens/scopes distinct |
| Merging metadata across revisions | Range gaps or overlaps | Apply consistent snapshots |
| Treating `ASK` like `MOVED` | Wrong persistent Redis map | `ASKING` once; update only on `MOVED` |
| Retrying every timeout blindly | Double business effects | Reconcile unknown outcomes/idempotency |
| Moving data without dedup state | Replays apply twice | Migrate/reconcile dedup ledger |
| Allowing old owners to commit post-cutover | Split ownership | Quorum/leases/fencing |
| Unconditional application dual-writes | Diverging copies | Supported migration protocol |
| Unbounded redirects | Infinite loops | Bounded hops and deadlines |
| Every thread refreshes independently | Control-plane overload | Singleflight and backoff |
| Blindly trusting redirect hostnames | SSRF / untrusted connections | Whitelist cluster endpoints |
| Trusting body `tenantId` | Cross-tenant breach | Auth + authorization |
| Confusing stale replicas with stale routes | Fixing wrong layer | Measure replication lag |
| Assuming secondary index always targets | Filter lacking shard key scatters | Inspect access paths/routing |
| Querying metadata on every read | Hot-path bottleneck | Caching + owner validation |
| Relying solely on `/health` | Misses revoked write authority | Shard-level authority checks |
| Checking only final post-heal state | Misses broken intermediate acks | Verify operation histories |

## 29. Applied Exercises

### Exercise 1 — Routing Metadata

A cluster has 8 logical shards and RF=3.

1. What inputs are needed to route an Order by `tenantId`/`orderId`?
2. Why does picking a shard differ from picking a replica?
3. How does `placementEpoch` differ from `Order.version`?
4. Do 8 shards at RF=3 mean 24 logical shards?

### Exercise 2 — Router Holding Stale Epoch

Router holds `orders-7 → A/41`; authority has published `orders-7 → B/42`.

- If A returns `NOT_OWNER_BEFORE_APPLY`, what should the router do?
- If A times out, why cannot we assume the write failed?
- Why does B still verify business preconditions separately?
- Are retry budgets and deadlines still necessary?

### Exercise 3 — Mixed Revisions

Rev10: `[a,m)→A` and `[m,z)→B`.

Rev11: `[a,g)→A` and `[g,z)→C`.

If a router merges rev10's first entry with rev11's second, which range overlaps? Design a safe snapshot or delta-revision protocol.

### Exercise 4 — TTL Race

Router caches epoch 41 at t=0; authority commits epoch 42 at t=1 ms; TTL=100 ms.

1. Where can a request at t=2 ms route?
2. Does TTL=5 ms eliminate all races?
3. What do watches and redirects improve?
4. Which invariant does fencing protect?

### Exercise 5 — Redis Redirects

Explain:

~~~text
-MOVED 12182 10.0.0.2:6379
-ASK 12182 10.0.0.2:6379
~~~

When do you update the slot map persistently? When do you send `ASKING`? How do you prevent redirect loops?

### Exercise 6 — MongoDB

A chunk moves Shard A→B while multiple `mongos` instances run. Explain:

- Which routers can become stale?
- Which metadata refreshes?
- Can queries missing the shard key still scatter despite fresh maps?
- Should applications manage `orderId→hostname` tables themselves?

### Exercise 7 — Cassandra

A node joins the ring before a driver updates its token map.

- Can this add extra hops?
- How does a coordinator differ from a single replica owner?
- Which consistency levels need attention?
- On timeout, can a write simply resend arbitrarily?

### Exercise 8 — Elasticsearch/OpenSearch

A primary shard relocates between nodes.

- How does cluster state help?
- Why must custom routing match across index and get/update calls?
- Are primary term and `seq_no` identical to directory revisions?
- How do you monitor p99 and shard recovery?

### Exercise 9 — DynamoDB

One partition key runs hot in DynamoDB.

1. Should applications download an internal physical-partition map?
2. Why is throttling not proof of stale routing?
3. If the app keeps a `tenant→region` directory, which concerns must it still solve?
4. How do conditional writes and idempotency differ from route refreshes?

### Exercise 10 — Timeout Right at Cutover

~~~text
T1: A receives op-10.
T2: A commits, response drops.
T3: B becomes owner after catch-up.
T4: Router times out and retries op-10 on B.
~~~

1. What must B know to avoid applying op-10 twice?
2. How must the dedup ledger move with data?
3. Why does epoch 42 alone fail to block duplicate retries?
4. If the outcome remains unclear, what should the API return?

### Exercise 11 — Redirect Loop

A points to B/42 while B points back to A/41.

- How do you compare epochs within the same scope?
- Can unverified endpoint hints be trusted?
- How do you detect and break the loop?
- During metadata authority outages, how might strong vs. weak policies differ?

### Exercise 12 — Singleflight

10,000 requests/s encounter a stale route simultaneously.

- If each refreshes independently, how does metadata load explode?
- How does singleflight shrink lookup volume?
- How should failed refresh futures be cleaned up?
- How do backoff and jitter curb retry storms?

### Exercise 13 — Tenant Isolation

Authenticated tenant=`merchant-a` submits `tenantId=merchant-b` in the body.

- Should the body field grant access?
- How do routing and authorization differ?
- What risk do arbitrary redirect hostnames introduce?
- How does data residency constrain shard moves?

### Exercise 14 — Concurrent Migration Test

100 routers cache epoch 41, one router holds epoch 42, old owner A stays alive yet fenced, and B is the new owner.

Describe a test running 1,000 logical operations including 100 duplicate retries. Specify assertions on **applied mutations, non-regressing versions, zero split ownership**, p99 latency, and metadata refresh QPS.

### Exercise 15 — Designing a SaaS Directory

A platform holds 1,000 small tenants, 3 huge tenants, 16 shards, and RF=3.

1. Choose routing keys and directory granularity.
2. Design TTL, watches, and error-driven refreshes.
3. Design epoch/fencing for tenant/bucket moves.
4. Protect in-flight writes and idempotency.
5. Define authority behavior under network partitions.
6. Choose metrics distinguishing stale routes, hot shards, and stale replicas.

## 30. Implementation and Operations Checklist

~~~mermaid
flowchart TD
    A["Lock down routing key"] --> B["Metadata authority and epoch scope"]
    B --> C["Cache/watch/refresh"]
    C --> D["Server-side ownership validation"]
    D --> E["Bounded redirects"]
    E --> F["Unknown outcomes and idempotency"]
    F --> G["Migration/failover tests"]
    G --> H["Metrics and invariant checks"]
~~~

1. Does the routing key uniquely narrow down the target shard?
2. Where is the metadata authority, and who can mutate placement?
3. Are logical shards decoupled from physical hostnames?
4. Do epochs, revisions, and leader terms have crisp scopes?
5. Are metadata snapshots applied at consistent revisions?
6. Does caching combine TTLs, watches, polling, or error-driven refreshes?
7. Are singleflight coalescing and lookup rate limits active?
8. Are old owners truly fenced from committing after cutover?
9. Do snapshots, catch-up, and cutover preserve acknowledged writes?
10. Are temporary vs. permanent redirects handled distinctly?
11. Do retries enforce deadlines, budgets, and loop detection?
12. Are timeouts tracked as UNKNOWN rather than assumed FAILED?
13. Do dedup ledgers and request IDs survive migrations?
14. Do routers reject epoch downgrades from late events?
15. Are redirect endpoints constrained to trusted clusters?
16. Is authorization enforced independently of tenant routing?
17. Does read consistency match the selected replica?
18. Do fault tests cover metadata outages, stale caches, and in-flight writes?
19. Are p95/p99 latency, stale-route rates, refresh load, and business invariants monitored?

## Conclusion

**Routing metadata** enables a sharded NoSQL system to locate the right **shard, replica group, and authority** for every piece of data. Because topologies evolve live, clients or routers holding stale maps are expected scenarios to design for—not rare anomalies confined to catastrophic crashes.

Key principles:

- **Separate logical shards from physical nodes**, scoping metadata revisions and placement epochs clearly.
- **Cache for low latency** while ensuring clean refresh/redirect paths when locations shift.
- **Short TTLs never close stale windows completely**; write safety demands server-side ownership fencing.
- **`NOT_OWNER` before mutation differs fundamentally from timeouts that may have committed**. Base retries on outcome semantics.
- **Carry logical operation IDs across attempts**, migrate dedup state alongside data, and support reconciliation.
- **Never let old and new owners commit concurrently**; cutovers require snapshots, catch-up, and safe authority handoff.
- **Singleflight, backoff, and retry budgets** stop thundering herds when many clients spot stale maps at once.
- **`MOVED` differs from `ASK` in Redis Cluster**; never force one engine's redirect rules onto all databases.
- **Stale routing differs from stale replica data**: reaching the right shard can still return lagging state under weak reads.
- **Verify with traces, epochs, commit outcomes, and business invariants**, never health checks or final state alone.

A solid routing layer does not guarantee no router ever holds a stale map—that is nearly impossible while shards relocate under live traffic. Its true goal is ensuring **stale maps merely cost an extra redirect/refresh or produce a recoverable error, never losing acknowledged writes, duplicating user intent, or allowing unbridled dual writers**.

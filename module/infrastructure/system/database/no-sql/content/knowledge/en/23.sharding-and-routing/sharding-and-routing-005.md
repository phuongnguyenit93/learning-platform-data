# Routing at the Client, Proxy, or Coordinator Node

A NoSQL system may start on a single server. The application sends a request to read an order, the server finds the data, and responds. As data grows, the system must **shard (partition)**: one group of orders lives on Shard A, another on Shard B, and shards may sit across different nodes and regions. From that point on, a seemingly simple request like **`GET order-1001`** must also answer: **Who knows which shard owns `order-1001`, and who is responsible for delivering the request to the right place?**

There are three common ways to organize this responsibility:

1. **Client-side routing:** the application's driver or library knows the sharding map and sends the request to the appropriate node.
2. **Proxy/router-side routing:** the application sends the request to an intermediary layer; the proxy locates the shard or backend and forwards it.
3. **Coordinator-side routing:** the application connects to any node in the cluster; that node becomes the request's coordinator, locates the relevant replicas/shards, and coordinates the response.

These three approaches are **not mutually exclusive**. A driver can pick a node with good locality, send the request to a proxy, while an internal node still coordinates querying multiple shards. Redis Cluster, MongoDB sharded clusters, Cassandra, distributed search engines, and managed NoSQL services illustrate these different organizational models.

This lesson focuses on **request paths, routing metadata, topology changes, distinguishing targeted queries from scatter–gather, retry/failover handling, consistency implications, and operations**. The goal is not to rewrite each database's driver from scratch, but to know how to choose an architecture and pinpoint root causes when data exists yet requests are slow, redirected, or reading the wrong copy.

## 1. Shard First, Route Second

Suppose order data lives across three shards:

~~~text
Application
  |
  +-- order-1001 -> Shard S1
  +-- order-1002 -> Shard S3
  +-- order-1003 -> Shard S2
~~~

Routing must solve at least two problems:

- **Logical routing:** given a key/query, determine which **logical partition or shard** must be accessed.
- **Physical routing:** given a logical shard, determine which **node/endpoint/replica** is currently responsible and eligible to answer at the required consistency level.

These two layers differ. For example:

~~~text
orderId
  -> hash/order partition
  -> shard S2
  -> replica set [node-3, node-7, node-9]
  -> select primary or replica per read/write policy
~~~

If `node-3` fails, `order-1003` **does not necessarily** change logical shards: only the serving node or leader for `S2` may change. Conversely, during a **shard split or reshard**, the `key → shard` mapping itself can change.

## 2. From Partition Key to Where Data Lives

A typical request requires these components:

| Component | Role | Example |
|---|---|---|
| **Routing key / partition key** | Value used to determine the partition | `tenantId`, `orderId`, `customerId` |
| **Partitioning function** | Transforms key into token/slot/range | `hash(key)`, range lookup |
| **Shard map** | Maps token/range/slot to a shard | slots `0–5000 → S1` |
| **Placement metadata** | Maps shard to nodes/replicas | `S1 → node A, B, C` |
| **Replica selection** | Picks an eligible node for read/write | primary, local replica, quorum |
| **Topology version/epoch** | Identifies stale vs. current mappings | `version 42` |
| **Transport endpoint** | Actual network destination | DNS, host, port, TLS identity |

Do not equate a **partition key** with an **IP address**. The partition key belongs to the data model; placement can change due to adding nodes, rebalancing, failovers, or maintenance.

### Conceptual Shard Map Model

~~~yaml
# Conceptual example, not a working config for any specific product
topologyVersion: 42
partitions:
  - range: "slot 0..4095"
    shard: S1
  - range: "slot 4096..8191"
    shard: S2
  - range: "slot 8192..12287"
    shard: S3
  - range: "slot 12288..16383"
    shard: S4
placement:
  S1:
    primary: node-a
    replicas: [node-b, node-c]
~~~

A valid route must consider both the **mapping** and **current serving authority**, rather than blindly picking the first node in a replica list.

## 3. Hash, Range, and Variant Partitioning

### Hash Partitioning

Logical illustration:

\[
\mathrm{partition}(key)=H(key)\bmod P
\]

where `P` is the number of logical buckets. Keys with well-distributed hashes generally spread across many buckets.

Notes:

- The hash must be **stable**, consistent across data types, encoding, and canonicalization.
- Changing `P` directly inside modulo can **relocate a vast number of keys**.
- Hashing does not guarantee balanced shards if key sizes or traffic vary.
- One ultra-hot key remains a bottleneck even if overall key counts are evenly distributed.

### Range Partitioning

~~~text
orderId from 000000 to 099999 -> S1
orderId from 100000 to 199999 -> S2
orderId from 200000 upwards   -> S3
~~~

Ranges are convenient for certain range queries, yet monotonically increasing keys can pile writes onto the trailing shard. When ranges split, the router must learn the new boundaries.

### Consistent Hashing and Virtual Nodes

A family of designs places tokens/nodes on a hash ring; keys resolve to nodes/replicas by token position. **Virtual nodes (vnodes)** assign many small token ranges to a single physical node, aiding distribution and load handoff during cluster changes.

Consistent hashing **reduces data movement in appropriate models**; it does not mean zero migration, zero imbalance, or that every product uses the exact same algorithm.

**Important:** the actual routing function is part of the database protocol. Never invent arbitrary Java `String.hashCode` or SHA-256 calls expecting them to match a Redis slot or Cassandra token.

## 4. The Shard Key Dictates Routing Efficiency

Suppose the `orders` collection is sharded by **`tenantId`**:

~~~json
{
  "tenantId": "shop-a",
  "orderId": "order-1001",
  "status": "PAID",
  "total": 240000
}
~~~

If a query has:

~~~text
WHERE tenantId = 'shop-a' AND orderId = 'order-1001'
~~~

the router can use the shard key to narrow down the shards contacted.

If a query has only:

~~~text
WHERE status = 'PAID'
~~~

with no supporting index/routing metadata, the query may have to visit **many shards**. Actual behavior also depends on schema, indexes, predicates, and engine optimizer capabilities.

A good shard key does not merely distribute storage; it makes **primary query paths targeted**.

### Shard Key and Identifier Key Do Not Always Match

For example, the shard key is **`tenantId`**, while the document ID is **`orderId`**. If an API accepts only `orderId` without knowing `tenantId`, the router may lack enough info to route accurately. The application can:

1. Require `tenantId` in the request and authenticate it.
2. Maintain an `orderId → tenantId` mapping in a trustworthy store.
3. Redesign the shard key to fit query paths.
4. Accept an extra lookup or controlled scatter–gather if truly necessary.

**Never accept an unverified client-supplied `tenantId` just to make a query faster**: tenant scope must derive from authenticated authorization context.

## 5. Three Places Where Routing Decisions Can Happen

~~~mermaid
flowchart TD
    REQ["Client requests key K"] --> CHOICE{"Who knows K's location?"}
    CHOICE -->|"SDK/driver"| A["Client computes token / checks shard map"]
    CHOICE -->|"Proxy/router"| B["Proxy checks metadata and forwards"]
    CHOICE -->|"Database node"| C["Coordinator checks internal placement"]
    A --> D["Appropriate shard/replica"]
    B --> D
    C --> D
    D --> RESULT["Execute and return response"]
~~~

Where routing happens impacts:

- **Network hops** and latency.
- **Connection counts** the application must maintain.
- **Topology update mechanics** during resharding/failover.
- **Security surface** between app hosts and database nodes.
- **Bottlenecks and failure points** at proxies or coordinators.
- **Observability** into where a request traveled.
- **Multi-shard query execution**.

No single option fits all workloads. Evaluate **topology, drivers, network, operations team, and business invariants** together.

## 6. Client-Side Routing: Driver Knows the Shard Map

In the **smart client** model, the application uses a driver holding enough metadata to reach the right shard/replica directly:

~~~mermaid
sequenceDiagram
    participant APP as Application
    participant SDK as Smart Driver
    participant META as Metadata/Discovery
    participant S1 as Node S1
    participant S2 as Node S2
    APP->>SDK: Get(order-1001)
    SDK->>META: Fetch/refresh topology as needed
    META-->>SDK: Key range -> S2
    SDK->>S2: Direct request
    S2-->>SDK: Order
    SDK-->>APP: Result
~~~

In practice, metadata is **cached**, not fetched from a central server on every request. The driver may use:

- Seed node lists.
- Cluster membership gossip or endpoint discovery.
- Shard-map/slot-map versions.
- Token maps and routing keys provided by the protocol.
- Events/redirects when topology changes.
- Read preferences, region/DC locality, and replica health.

### Pros

- Avoids an extra proxy hop on every request.
- Driver can pick the nearest node or an eligible replica.
- Distributes request load directly across many nodes.
- Can pair metadata caching with per-node connection pooling.

### Trade-Offs

- Applications/drivers must stay accurately updated on topology.
- May require direct network connectivity to many database nodes.
- Each driver version must stay compatible with protocol, auth, and routing rules.
- Connections can grow as `application instances × nodes`.
- Metadata reloads can cause a **thundering herd** if all clients refresh simultaneously.

**Client-side routing does not mean hand-rolling routing in business code.** When a database ships an official topology-aware driver, let the driver manage metadata, retries, and node selection per its capabilities.

## 7. Redis Cluster Example: Slot-Aware Clients and Redirects

Redis Cluster is a classic example where clients understand **hash-slot** routing. It uses **16,384 logical slots** for key sharding. Each slot is assigned to a primary/shard, and slot ownership can move during rebalancing.

Conceptual example:

~~~text
Key:
  order:1001

Redis Cluster slot:
  slot = CRC16(key or hash tag per Redis rules) mod 16384

Slot ownership:
  slot 9123 -> node B

Client:
  sends GET order:1001 to node B
~~~

**Hash tags** in Redis Cluster let multiple keys use a curly-braced substring to compute the slot:

~~~redis
SET order:{order-1001}:status PENDING
SET order:{order-1001}:owner shop-a
~~~

In Redis Cluster, these keys share hash tag **`order-1001`**, so they map to the same slot per product rules. This helps multi-key operations requiring one slot, yet **sharing a slot does not automatically give a multi-step business workflow full ACID transactions and rollback**.

### `MOVED`

If a client sends a request to a node that no longer owns the slot, the node can return **`MOVED`** with the target endpoint. The client updates its slot map and retries per driver mechanics.

### `ASK`

During **slot migration/importing**, Redis Cluster can return **`ASK`** to redirect an operation while the transfer is in progress. This is a temporary per-request redirect and does not mean the client should treat the destination node as the permanent slot owner.

**Never treat `MOVED` and `ASK` identically by permanently rewriting the slot map in every case.** Use a cluster-aware client adhering to the current protocol.

~~~text
Client cache: slot 9123 -> node A
Actual cluster: slot 9123 -> node B

Client -> A: GET key
A -> Client: MOVED 9123 B
Client refreshes/retries -> B
~~~

For non-idempotent writes, redirecting/retrying must depend on **whether the error guarantees the command has not executed**. A socket timeout after sending differs fundamentally from an explicit redirect returned before execution.

## 8. Why Modulo Node Count in App Code Is an Anti-Pattern

A tempting snippet:

~~~java
// Illustrates an error-prone pattern; DO NOT use to route a real DB cluster.
int nodeIndex = Math.floorMod(orderId.hashCode(), servers.size());
String node = servers.get(nodeIndex);
~~~

Problems:

1. Growing from 3 to 4 servers moves many keys without any data-migration process.
2. Differently ordered server lists across app instances cause **routing inconsistency**.
3. Java hashes do not match official database hashing/encoding.
4. One node can host **many shards**; the physical node is not a durable sharding unit.
5. One shard has multiple replicas requiring primary/quorum selection per operation.
6. Lacks metadata versions, redirects, migration, or failover logic.

If an application truly manages sharding itself, build a **`logical partition ID → versioned placement metadata`** layer alongside a data-movement and route-update plan. Never use an index into an address list as data identity.

## 9. Proxy-Side Routing: One Logical Address for the Application

Instead of teaching every app about shards, place a proxy/router in front of the nodes:

~~~mermaid
flowchart LR
    A["App instance A"] --> P["Routing Proxy"]
    B["App instance B"] --> P
    C["Worker / Batch"] --> P
    P --> S1["Shard S1"]
    P --> S2["Shard S2"]
    P --> S3["Shard S3"]
~~~

The application only needs the **proxy endpoint**, while the proxy:

- Authenticates and manages backend connections per supported mechanisms.
- Extracts the shard key from the request or protocol.
- Looks up the shard map and placement.
- Picks a replica matching read/write policies.
- Forwards requests and responses.
- Handles part of redirects, retries, and topology changes.
- Collects centralized metrics and tracing.

### Pros

- Exposes less topology detail to application hosts.
- Easier to swap backend nodes, add shards, or upgrade drivers in some architectures.
- Centralizes network policies, rate limits, and traffic inspection.
- Handy in environments where apps cannot connect directly to every data node.

### Trade-Offs

- Adds a **network hop** plus CPU/memory/protocol overhead.
- Proxy becomes a bottleneck or failure domain if not properly replicated.
- Proxy connection pooling can induce queuing / head-of-line blocking.
- Harder to trace root paths if the proxy obscures backend metadata and errors.
- A generic TCP proxy does not understand shard keys or route correctly by itself.

**A routing proxy must understand the database protocol or receive trustworthy routing hints.** A load balancer doing blind TCP round-robin does not solve key-to-shard placement.

## 10. MongoDB `mongos`: Dedicated Router in a Sharded Cluster

In a MongoDB sharded cluster, **`mongos`** is the query router process; applications typically connect to `mongos` rather than finding document-hosting nodes themselves. Sharding metadata is managed via the cluster's config servers.

High-level flow:

~~~text
Application
    |
    v
  mongos
    |
    +-- metadata/chunk ranges
    |
    +-- targeted query -> appropriate shard
    |
    +-- query missing shard key -> may broadcast to many shards
~~~

Example document:

~~~javascript
{
  tenantId: "shop-a",
  orderId: "order-1001",
  status: "PAID",
  createdAt: ISODate("2026-11-14T09:00:00Z")
}
~~~

Suppose the collection is sharded on a shard key containing **`tenantId`**. Query:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  orderId: "order-1001"
});
~~~

may provide enough information for `mongos` to **target a shard** via the mapping. Conversely:

~~~javascript
db.orders.find({ status: "PAID" });
~~~

may have to scatter to many shards if the planner cannot narrow the scope using the shard key and metadata.

### Key Points to Remember

- **`mongos` is not a shard holding all data**; it routes and coordinates requests.
- Deploy multiple `mongos` instances to avoid a single router SPOF.
- **Shard key**, indexes, query shape, and metadata determine targeted vs. scatter–gather.
- Each shard can be a **replica set** with primary/secondaries; routing logic and replica selection are distinct layers.
- When chunks/ranges move, `mongos` refreshes metadata or handles stale routing states.
- Multi-shard transactions and aggregations use dedicated coordination mechanisms and must not be treated like a simple targeted `find`.

This describes the conceptual logic; exact targeting depends on the actual shard key, predicates, indexes, version, and planner.

## 11. Custom Proxy Gateways vs. Native Database Routers

A microservices stack might build a **Data Access Gateway**:

~~~text
Order API
  -> Data Gateway
      -> Database Router/Driver
          -> Shard
~~~

Such a gateway can add:

- Canonicalization of tenant/order IDs and permissions.
- Blocking queries that omit the shard key.
- Per-tenant rate limiting.
- Latency and error tracking by logical shard.
- Caching selected lookups or mappings.
- Routing to data regions per data residency policies.

However, the gateway **must not pretend to be the placement source of truth** when the database already has its own routing authority. It can cache home-region mappings while drivers/`mongos` still handle intra-region shard locations and failovers.

Two routing tiers are valid when **responsibilities are cleanly separated**. For instance, the gateway picks which regional cluster owns a tenant; `mongos` picks which shard holds a collection chunk.

## 12. Coordinator at a Data Node

In **coordinator-side routing**, requests go to a cluster node, which coordinates replicas/shards:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Co as Coordinator Node
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C
    App->>Co: Read/Write partition K
    par Contact replicas
        Co->>A: Request
        Co->>B: Request
        Co->>C: Request
    end
    A-->>Co: Response/version
    B-->>Co: Response/version
    C-->>Co: Response/version
    Note over Co: Select result per consistency policy
    Co-->>App: Result
~~~

The coordinator can be whichever node the client connected to; it need not hold the partition locally and **need not hold long-lived leader authority**. It knows or looks up replica placement from cluster metadata/membership.

Coordinator routing simplifies clients, yet adds an inter-node hop between coordinator and replicas if the client picks a node far from the data.

## 13. Cassandra: Coordinators and Token-Aware Drivers

In Cassandra, any node can act as coordinator for a request. Using the partition key, token map, and replication strategy, the coordinator identifies responsible replicas. Modern drivers can also be **token-aware**, preferring a node holding a matching replica when partition key and topology metadata are available.

Table example:

~~~sql
CREATE TABLE orders_by_id (
  tenant_id text,
  order_id text,
  status text,
  total_minor bigint,
  PRIMARY KEY ((tenant_id, order_id))
);
~~~

With composite partition key **`(tenant_id, order_id)`**, the request:

~~~sql
SELECT status, total_minor
FROM orders_by_id
WHERE tenant_id = 'shop-a'
  AND order_id = 'order-1001';
~~~

gives the driver/coordinator full partition-key values to locate replicas per protocol.

### What Token-Aware Routing Does

- The driver computes the partition token when **all partition-key columns are bound and metadata is valid**.
- It can prefer replicas in the **local datacenter**, reducing hops and supporting locality.
- If the chosen node cannot serve, retry/failover policies select another eligible node.

### What Must Not Be Inferred

- Token-aware **does not make the client a leader**.
- Picking a matching replica does not downgrade the consistency level to **`ONE`**; the coordinator still satisfies the requested threshold.
- The driver **does not have the full partition key** for every query; statements and schemas govern routing capability.
- **`LOCAL_QUORUM`** is a policy on how many/which replicas participate, not the name of a client routing algorithm.
- Regular CQL reads/writes and **LWT** have different semantics; routing alone does not protect read–modify–write invariants.

With Java drivers, use **prepared statements and typed bound values** so the driver can infer routing keys where supported. Never compute Murmur3 tokens manually by hashing display strings unless replicating Cassandra's exact wire encoding.

## 14. A Cassandra Read Can Span Two Routing Layers

~~~text
Java Driver
  |
  | knows token map and local DC
  v
Node A (chosen as coordinator)
  |
  | consistency level QUORUM
  +----> Replica A
  +----> Replica B
  +----> Replica C (may be contacted if required)
  |
  v
Aggregate sufficient responses per protocol
  |
  v
Return to application
~~~

The driver performs **location-aware routing** while the server still acts as **coordinator**. Thus “client-side or coordinator-side?” sometimes answers **both, at two distinct layers**.

Performance analysis must ask:

- Which coordinator did the driver pick?
- Is the coordinator in the local DC?
- Which replicas own the token range?
- How many responses does the consistency level require?
- Must the coordinator forward across a WAN?
- Are hot partitions, compaction, or repairs impacting a replica?

## 15. Coordinators in Distributed Search Systems

A search query often must access **multiple shards**. Distributed search engines typically have a coordinating node receiving the query, fanning out to relevant shards, and merging results.

~~~mermaid
flowchart TD
    Q["Search query"] --> CO["Coordinating node"]
    CO --> A["Shard A: find top results"]
    CO --> B["Shard B: find top results"]
    CO --> C["Shard C: find top results"]
    A --> M["Merge/rank/fetch"]
    B --> M
    C --> M
    M --> R["Final Top K"]
~~~

In the Elasticsearch/OpenSearch family, a search can proceed in a **query** phase across shards and a **fetch** phase for matching documents, distributing work across shard copies and coordinators. Details vary by API/version.

**Routing a query to all needed shards differs from replication:** Shard A and Shard B hold **two different data slices**; Replicas A1/A2 hold copies of the **same Shard A**.

Filtering with a routing key narrows touched shards; otherwise the system fans out. Never overuse custom routing in ways that break queries when a client forgets to supply the same routing key.

## 16. Direct Comparison of the Three Models

| Criterion | Client-Side Routing | Proxy/Router | Coordinator-Side Routing |
|---|---|---|---|
| Who picks destination? | Driver/SDK | Intermediary layer | Receiving data node |
| Client knows topology? | Usually partially | Often no | May know only seed/contact nodes |
| Extra hop | Minimal | Has proxy hop | May have coordinator-to-replica hop |
| App connection count | Can connect to many nodes | Usually fewer endpoints | Depends on driver/contact nodes |
| Shard map cache | Usually in driver | In proxy | Inside cluster nodes/coordinator |
| Topology changes | Driver refreshes/redirects | Proxy refreshes and forwards | Coordinator refreshes membership/metadata |
| Auth/policy centralization | In SDK/service | Easy to centralize | Per database protocol |
| Bottleneck | App connections/metadata | Proxy CPU/queues | Hot coordinator nodes |
| Conceptual examples | Redis Cluster-aware SDK | `mongos`/router gateway | Cassandra coordinator, search nodes |

These are **roles**, not mutually exclusive boxes. MongoDB `mongos` is a dedicated router that also coordinates multi-shard queries; Cassandra token-aware drivers and coordinators collaborate on routing.

## 17. Single-Shard vs. Multi-Shard Queries

### Targeted Query

~~~text
GET order-1001 with full shard key
  -> one logical shard
  -> eligible replica
  -> response
~~~

Approximate cost covers routing lookup, network to the shard, query execution, and response.

### Scatter–Gather

~~~text
GET all orders with status=PAID
  -> shard S1
  -> shard S2
  -> shard S3
  -> merge/filter/sort
  -> response
~~~

A proxy or coordinator can fan out in parallel; completion time is governed by the slowest required shard while consuming resources across many shards.

With **`P` shards**, if every query fans out to all `P`, aggregate cost grows significantly as `P` grows. Never assume a query is cheap merely because the app issues one HTTP call.

### Count Touched Shards Accurately

Under real workloads, record:

~~~text
queryName = searchPaidOrders
targetedShards = 12
totalShards = 12
scatterGather = true
latencyP99 = ...
~~~

If an ID-lookup endpoint still fans out, the shard key, index, or routing hint may be missing.

## 18. Scatter–Gather and Sorting/Pagination

A query:

~~~text
SELECT orders
WHERE status = PAID
ORDER BY createdAt DESC
LIMIT 20
~~~

across multiple shards cannot simply grab an arbitrary 20 rows from each shard and concatenate them. The coordinator must perform a **top-k merge** preserving global sort order.

Issues intensify with deep pagination:

- Each shard may need to scan many candidates.
- The coordinator maintains merge heaps/buffers.
- Without a deterministic tie-breaker on sort fields, the same record can repeat or disappear across pages.
- If data mutates between page requests, offset pagination causes duplicates/skips.
- Cursors/search-after/continuation tokens or snapshot/PIT semantics may be needed depending on the engine.

A routing layer can deliver requests to the right shards, yet **it does not automatically guarantee consistent cross-shard pagination**. Specify snapshot, freshness, and stable-sort contracts.

## 19. Tenant-Based Routing and Access Rights

In multi-tenant SaaS, `tenantId` is often a core shard-key component:

~~~text
tenantId=shop-a -> cluster-east / shard S2
tenantId=shop-b -> cluster-west / shard S7
~~~

This supports data locality, load isolation, and data residency. However:

1. **`tenantId` must be authenticated**, never trusted directly from external client query parameters.
2. If a proxy caches `tenant→cluster` mappings, isolate caches strictly by tenant and policy.
3. Never leak sensitive data into routing logs/metrics unchecked.
4. When a tenant moves regions, mapping updates must coordinate with authorization and cutover.
5. Large tenants can become hotspots if all their data sticks to one partition; plan subpartitioning.

**Routing to the right shard does not prove the caller is authorized to read that data.** Authorization checks remain required at authoritative security boundaries.

## 20. Missing, NULL, or Mistyped Shard Keys

A request:

~~~json
{
  "orderId": "order-1001"
}
~~~

hits a collection sharded by **`tenantId + orderId`**. If `tenantId` is missing, the system might:

- Reject the request per contract.
- Consult an auxiliary mapping.
- Fan out if the database allows.
- Route into a default/null partition if schema permits—risking hotspots and cross-tenant leaks.

For permission-sensitive APIs, **fail-fast validation** when routing identity is incomplete is usually best. Never silently default `tenantId='default'` for missing fields.

### Canonicalization

Representations that look identical may hash differently:

~~~text
tenantId "Shop-A" vs "shop-a"
orderId numeric 1001 vs string "1001"
Different Unicode normalization forms
Different byte encodings
~~~

For shard keys, enforce unified canonicalization/schema rules across clients, proxies, and databases; otherwise the same logical object routes to two places in self-managed schemes.

## 21. Topology Changes: Stale Shard Maps Are Normal

A live cluster experiences:

- Node additions or removals.
- New replica creations.
- Leader/primary changes from failover.
- Shard splits/merges.
- Chunk/slot/partition-range moves.
- Tenant migrations from an old cluster to a new cluster.

A router might cache:

~~~text
Topology version 41:
  key K -> shard S1 / node A
~~~

While the authoritative source already shifted:

~~~text
Topology version 42:
  key K -> shard S2 / node B
~~~

A sound router must:

1. Detect stale mappings.
2. Refresh metadata or honor valid redirects.
3. Retry the right target within a **retry budget**.
4. Prevent infinite redirect loops or stuck stale topology.
5. Separate errors known not to have executed from timeouts with **unknown outcome**.

Changes do not need to be pushed instantaneously to every client; caching + invalidation/redirects is valid if the protocol handles staleness safely.

## 22. How Do Shard-Map Epochs/Versions Help?

Assign each mapping revision a monotonically increasing number:

~~~text
epoch 41: range R -> S1
epoch 42: range R -> S2
~~~

A router sending a request tagged with `epoch 41` can be rejected or redirected per protocol, helping prevent accidental writes to a former owner.

However, **client-supplied versions alone do not guard every write**. Target nodes must verify current ownership, route via authoritative metadata, or enforce proper fencing.

### Migration Race Example

~~~text
T1: Router A caches R -> S1.
T2: Cluster begins moving R to S2.
T3: Router B refreshes and writes to S2.
T4: Router A writes using old mapping to S1.
~~~

If both `S1` and `S2` accept arbitrary writes without migration/ownership rules, data diverges. A proper resharding protocol defines:

- Which node currently owns writes.
- Which writes must forward, reject, or dual-write under control.
- When reads hit source vs. target.
- When the official mapping switches.
- How in-flight writes and migration rollbacks are handled.

## 23. Resharding Moves Both Data and Ownership

A plan to move range `R` from `S1` to `S2` typically includes:

~~~mermaid
flowchart TD
    A["Mark range to move"] --> B["Seed initial data at destination"]
    B --> C["Catch up delta/change log"]
    C --> D["Fence or coordinate in-flight writes"]
    D --> E["Transfer ownership + bump epoch"]
    E --> F["Refresh routes / redirect"]
    F --> G["Verify data and retire old copy when safe"]
~~~

This is a conceptual flow; engines implement distinct migration protocols that may not match these boxes one-to-one.

Questions to answer:

- How long does **backfill** take?
- How are writes occurring during copy captured?
- Are source snapshots and change-stream/log positions needed?
- Is the cutover boundary atomic per key/range?
- How are stale routers handled?
- If the destination fails mid-migration, what is the rollback path?
- If the source is deleted too early, can data loss occur?

**Editing router config does not move bytes.** **Moving bytes does not transfer write authority.** Both must be coordinated by protocol.

## 24. Never Improvise Dual-Writes Instead of a Migration Protocol

A seemingly convenient tactic:

~~~text
During migration:
  client writes simultaneously to S1 and S2.
~~~

Risks:

- `S1` succeeds, `S2` times out; client outcome is ambiguous.
- Concurrent writes arrive at `S1` and `S2` in different orders.
- Retries double-apply increments or list appends.
- One copy deletes a record while the other re-writes it.
- Reads from either side return mismatched versions.

If dual-writing is used, it must belong to a **designed migration protocol** with log/sequence ordering, idempotency keys, target versioning, reconciliation, and rollback. Often change-stream/backfill + fenced cutover or the database's native resharding is far safer.

Never deploy a DIY proxy writing to two shards just because “writing twice feels safer”.

## 25. Failover Differs from Resharding

**Failover** usually changes the **node/leader serving an existing shard**:

~~~text
Logical shard S1:
  before: primary node A
  after:  primary node B
~~~

**Resharding** changes **key/partition boundaries or logical shard ownership**:

~~~text
Range R:
  before: shard S1
  after:  shard S2
~~~

Routers must distinguish them:

- On failover, the key still belongs to `S1`, while replica selection updates.
- On reshard, the key-to-shard mapping changes; shard-map caches go stale.
- Both can happen concurrently, complicating routing errors.

Never assume **DNS IP updates** solve every routing problem; both logical partition ownership and replica roles must be accurate.

## 26. Retries, Redirects, and Unknown Outcomes

A request can fail in several ways:

| Signal | Is Mutation Application Known? | Handling |
|---|---|---|
| Router returns explicit `shard-moved` before execution | Usually non-execution semantics per protocol | Refresh route and retry per rules |
| Node reports no longer leader/owner | Depends on error code and protocol | Refresh epoch/leader, bounded retry |
| Connection refused before sending bytes | May know unsent, depending on transport | Reconnect / pick another node |
| Timeout after request was sent | **UNKNOWN** | Verify via logical ID, idempotent retry |
| Conditional conflict | Operation not applied per conditional guard | Re-read state; do not blindly retry |
| Duplicate ID, identical payload | Likely retry of an earlier success | Return/query existing result |
| Duplicate ID, different payload | Conflicting intent | Reject or investigate |

**`MOVED`/`ASK` is not a socket timeout.** On a timeout after a write reached the server, clients must never assume no side effect occurred.

Order example:

~~~text
operationId = "checkout-req-9001"
orderId = "order-9001"

Client sends CreateOrder.
Shard leader commits.
Response is lost.
Client refreshes route and resends.
~~~

If the operation is **create-only with a unique logical key** and proper idempotency, the retry retrieves the existing result. If the client generates a fresh `orderId` or runs a non-deduplicated increment, routing to the right shard **will not prevent duplicate orders**.

## 27. Routing Alone Does Not Set the Consistency Level

Suppose the driver locates Shard `S1` accurately and sends a read to the nearest replica. The remaining question is whether that replica qualifies under the contract:

- **Leader/primary read:** check protocol, leader lease, and read concern.
- **Follower/secondary read:** may be stale; check session tokens or snapshot constraints.
- **Quorum read:** coordinator must gather enough replicas and reconcile per policy.
- **Linearizable read:** requires engine-specific real-time ordering mechanisms.
- **Transaction snapshot:** multiple operations may need a shared snapshot.

**Routing to the right location** is necessary but insufficient to prove **reading the latest value**. A targeted read to the right shard hitting a lagging follower can still be stale.

## 28. Cross-Shard Transactions and Write Coordination

An order contains two products on two shards:

~~~text
Inventory BOOK-01 -> Shard S1
Inventory PEN-02  -> Shard S3
Order order-9001  -> Shard S2
~~~

Checkout wants to reserve both SKUs and create the order. Even when the router sends each write to the right shard, the system must handle:

~~~text
Reserve BOOK-01 succeeds.
Reserve PEN-02 fails.
Create order not yet executed.
~~~

Options include:

- **Multi-shard transactions** if supported by the database within acceptable limits.
- **Reservations/Sagas** with conditional compensating steps.
- **Adjusting aggregate/shard keys** so items needing atomicity share a boundary.
- **Outbox/inbox** patterns to sync read models across service side effects.

The transaction coordinator may differ from the query router. **Knowing where each key lives does not create an atomic commit across shards.**

If the database supports distributed transactions, weigh locks, contention, coordinator failures, timeouts, recovery, and multi-hop network overhead; never treat multi-shard transactions as free.

## 29. Multi-Key Operations and Same Slot/Shard

In some engines, multi-key operations require keys to share the **same partition/slot** to execute in one scope.

Redis Cluster example with hash tags:

~~~redis
SET balance:{wallet-9001}:available 100
SET balance:{wallet-9001}:reserved 0
~~~

Both keys share the hash tag, so they share a slot. This satisfies routing constraints for multi-key Redis Cluster commands/scripts.

However:

- **Same slot** is merely a routing prerequisite; it does not create a business transaction across separate commands.
- Sharing a slot can cause **hotspots** if too much data/traffic packs under one hash tag.
- Keys of the same tenant do not need the same slot if access patterns never run multi-key operations across them.
- In other databases, colocation and transaction scopes may depend on partition keys or different schemas.

Never use hash-tag tricks as a substitute for defining invariants.

## 30. Scatter–Gather and Transactions Are Different Problems

**Scatter–gather read**:

~~~text
Query status=PAID
  -> shard S1: results
  -> shard S2: results
  -> shard S3: results
  -> merge
~~~

May return results read at different points in time without matching snapshot semantics.

**Distributed transaction**:

~~~text
Update order in S1
Update inventory in S2
Commit all-or-nothing per transaction protocol
~~~

This is a different requirement. A coordinator may excel at fan-out reads without offering cross-shard transactions; conversely, a database with multi-shard transactions can still suffer expensive broadcast queries.

Always classify operations explicitly: **single-shard targeted**, **multi-shard read**, **multi-shard write**, or **cross-shard transaction**. Each has its own performance and correctness contract.

## 31. Connections and Connection Pooling

Client-side routing may open pools to many nodes:

~~~text
100 application instances
x 20 data nodes
x max 10 connections/node
= potentially thousands of connections
~~~

These numbers illustrate configuration sizing, not an exact prediction of active open sockets.

With a proxy:

~~~text
Applications -> a few proxy endpoints
Proxy -> many pooled backend connections
~~~

Proxies reduce duplicate backend connections from hundreds of app instances, yet can cause **queue congestion** if pooling or concurrency limits are mis-sized.

Key metrics:

- Active/idle connections per node.
- Connection establishment and TLS handshake rates.
- Pool wait time.
- In-flight requests / queue depth.
- Retries after timeouts.
- Per-shard p95/p99 latency.
- Proxy CPU, memory, and saturation.

Never blindly raise pool sizes to fix queries slowed by a missing shard key.

## 32. Load Balancing Across Routing Layers

Distinguish:

1. **L7 HTTP load balancing** across API instances.
2. **Routing proxies** understanding shard keys and database protocols.
3. **Replica selection** among copies of one shard.
4. **Coordinator distribution** so nodes are not skewed with coordinator work.

If a TCP load balancer forwards connections to random nodes, it does not know which shard owns a key. That still works **if the receiving server acts as a forwarding coordinator**, but fails if endpoints only serve local data.

Thus an L4 load balancer in front of Cassandra nodes can make sense in some setups, yet loses token-aware driver locality or adds hops. For Redis Cluster, a proxy must speak the cluster protocol or cluster-aware clients must follow redirects—generic round-robin cannot replace it.

## 33. Proxy and Coordinator Fault Domains

A single proxy:

~~~text
All apps -> proxy-1 -> all shards
~~~

is a **single point of failure**, even when every shard has three replicas.

Designs usually need:

- Multiple proxy instances.
- Health checks and proper rerouting.
- Sufficiently durable metadata caching/lookup.
- Request limits and backpressure.
- Graceful draining during deployments.
- Circuit breakers/retry budgets to avoid error amplification.
- End-to-end monitoring across the proxy-to-shard path.

For coordinators:

- Any single node might receive skewed traffic.
- An overloaded coordinator makes healthy shards look broken.
- Cross-shard queries burn coordinator CPU/memory merging.
- Poor connection locality adds inter-node traffic.

**Having many data nodes does not mean the routing layer is bottleneck-free.**

## 34. Retry Storms and Thundering Herds on Topology Changes

When Node A leaves the cluster:

~~~text
10,000 client connections fail together.
All refresh metadata simultaneously.
All retry onto the new leader together.
The new leader overloads too.
~~~

Mitigations:

1. **Exponential backoff and jitter** for deferrable retries.
2. **Retry budgets** capping total retry volume.
3. **Rate-limited / coalesced topology refreshes**, avoiding metadata reloads per request.
4. **Connection pooling and circuit breakers** to stop hammering failed nodes.
5. **Deadline propagation** from API through proxy to database.
6. **Idempotency** for writes that may be re-sent.
7. **Load shedding / backpressure** when the cluster cannot meet SLOs.

Unchecked retries can turn a brief failover into a prolonged outage. Never equate “more retries” with “higher resilience”.

## 35. Deadlines and Cancellation Across Hops

Suppose an API has a 300 ms timeout:

~~~text
API -> Proxy -> Coordinator -> Replica
~~~

If every layer waits 300 ms independently, total latency and resource hold times blow past budget. Propagate **deadlines / remaining budgets** or tighter per-layer timeouts.

When a client cancels a read:

- The proxy should cancel downstream work when the protocol supports it.
- The coordinator may still have internal RPCs running; enforce resource controls.
- A committed write **does not automatically roll back just because the HTTP request was canceled**.

This is why **transport cancellation** must be distinguished from **business-operation cancellation**. A `CreateOrder` call timing out at the proxy may already be committed on the shard.

## 36. Routing and Network Security

**Client-side routing** may require app hosts to reach many data nodes directly. In zero-trust or multi-zone networks, managing firewall rules and certificates is non-trivial.

**Proxy-side routing** can restrict data nodes to accept connections only from proxies. Because proxies hold high privilege, enforce:

- TLS/mTLS and backend identity verification.
- User/tenant authn/authz rather than trusting internal network callers.
- Rejecting routing hints that could bypass tenant isolation.
- Restricting secret logging and sensitive SQL/CQL/query payloads.
- Credential, certificate, and endpoint rotation.
- Auditing administrative/migration operations.

**Routing isolation is not authorization.** A request routed accurately to someone else's shard must still be denied.

## 37. Tenant Migration Between Clusters

Suppose tenant `shop-a` moves from Cluster East to Cluster West:

~~~text
Before:
  tenant shop-a -> east / shard E3

After:
  tenant shop-a -> west / shard W2
~~~

A plan must specify:

1. Who is the source of truth for **`tenant→cluster` mapping**?
2. Are snapshot backfills and change-log catch-ups used?
3. During migration, do **writes** go to one place or coordinate?
4. What data is reconciled: counts, checksums, versions, invariants?
5. At cutover, how does the mapping version increment and how do routers refresh?
6. How are in-flight requests to the old cluster rejected, forwarded, or deduplicated?
7. Can we roll back to the old cluster, and under what conditions?
8. Do data residency, encryption keys, or access rights change?

If routing proxies cache the old mapping, they will keep hitting East after cutover. **Pointing DNS to West alone** does not update mappings cached in SDKs, workers, or other caches.

## 38. Hot Shards and Hot Keys

A shard key balanced by storage size can still create hotspots:

~~~text
tenantId = very-large-tenant
  drives 60% of cluster requests
~~~

Or:

~~~text
counter:global-views
  a single key with massive increments
~~~

When p99 spikes, distinguish:

- Did the router skew requests?
- Does one shard hold too many keys?
- Is one key under heavy contention?
- Are queries missing the shard key causing fan-out?
- Does one replica/leader have slow CPU or disk?
- Is cross-region routing inflating RTT?
- Is a coordinator hot from aggregations?

Remedies include **splitting tenants/buckets, appropriate salted partition keys, sharded counters, caches/read models, or changing access patterns**. Yet salting keys forces queries to fan out across buckets; design aggregation, idempotency, and consistency carefully.

## 39. Routing Keys and Rules Cannot Be Changed Arbitrarily

A shard key is not merely an index for speed. It governs:

- Physical placement.
- Query targeting.
- Uniqueness scope.
- Ability to colocate related records.
- Cross-shard transaction cost.
- Scalability when a tenant or partition runs hot.
- How resharding/tenant migrations execute.

For example, choosing **`createdAt`** for monotonically arriving orders piles new writes onto the trailing range. Choosing **`hash(orderId)`** spreads writes better, yet time-range queries may touch many shards.

A balanced strategy:

~~~text
Primary access: GET order by tenantId + orderId
Secondary access: list orders by customer + time

Source:
  sharded by key serving primary writes/lookups

Read model:
  orders_by_customer and time buckets serving listings
~~~

Denormalization/read models add sync work; include version/event IDs and reconciliation. Never change the base shard key solely for one slow dashboard query if the dominant workload requires otherwise.

## 40. Query Planning and Routing Hints

Some engines/drivers let applications supply a **routing hint** or shard key to avoid broadcasts. Hints speed up routing, yet must:

1. Match schema and protocol.
2. Be verified against access rights.
3. Never contradict actual query filters.
4. Survive topology changes.
5. Never replace conditional write checks at the source.

If a search index uses custom routing by `customerId`, the app must pass the exact same routing on **inserts, updates, deletes, and targeted queries**. If a delete routes to a different shard from where the document was indexed, the document may fail to delete as expected.

When in doubt, inspect query plans/profiles and actual shard IDs hit, rather than trusting code that “looks like” it passes a routing key.

## 41. Observability: See Which Hop and Which Shard Is Slow

A useful trace:

~~~text
HTTP GET /orders/order-1001
  traceId: t-001
  tenantId: shop-a

  DataAccessGateway  3 ms
    shardMap v42
    targetShard S2

  DatabaseRouter  2 ms
    route S2 -> node-b

  Node-b           8 ms
    query execution 5 ms

  Total response  17 ms
~~~

Numbers are illustrative only.

Track separately:

| Metric/Field | Meaning |
|---|---|
| `logicalShard` / partition token | Selected data scope |
| `topologyVersion` / epoch | Which mapping the router used |
| `targetNode` / `replicaRole` | Which node actually served |
| `routingDecisionLatency` | Time spent resolving destination |
| `redirectCount` / `MOVED` / `ASK` | Stale mappings or active migrations |
| `scatterGatherFanout` | How many shards a query touched |
| `coordinatorQueueTime` | Whether requests queued at the coordinator |
| `poolWaitTime` | Connection starvation vs. slow backend |
| `backendLatency` | Execution time on the shard |
| `crossRegionHopCount` | Whether requests crossed a WAN |
| `retryCount` / `outcomeUnknown` | Retries or ambiguous responses |
| `slowestShardLatency` | Which shard governed query p99 |
| `authTenantScope` | Whether filters/routing matched the authenticated tenant |

Never put ultra-high-cardinality `tenantId`s or PII into metric labels unchecked. Traces can carry controlled IDs with appropriate sampling.

## 42. Troubleshooting: “Data Exists, Yet Query Returns Not Found”

Given the symptom:

~~~text
GET order-1001 returns NOT_FOUND
while another job just wrote order-1001 successfully.
~~~

Investigate in order:

1. Does **logical identity** (`tenantId`/`orderId`) match?
2. Did the write truly **ACK commit**, or merely accept/time out?
3. Did the query pass the **full shard key**?
4. Which **shard-map version** did the router/driver use?
5. Is a **tenant migration/reshard** underway?
6. Which primary/replica served the read, and is there **replica lag**?
7. Did the read hit an eventual **cache/GSI/search index**?
8. Was there a TTL, delete, compensation, or overwriting write?
9. Did pagination, filters, or serialization drop the record?
10. Does an authoritative read by exact key find the record?

Do not immediately rebuild the cluster or disable consistency checks. Start by **separating misrouting, stale reads, data loss, and access permissions**.

## 43. Troubleshooting: A Simple Query with Very High p99

Possible causes:

- Query lacks the shard key and **broadcasts across all `P` shards**.
- One shard or replica is a **straggler**.
- Proxy queues backed up or connection pools exhausted.
- Client bounced through multiple redirects from a stale slot map.
- Request routed across a distant region.
- Coordinator performed heavy sorting/aggregation.
- Retry storm triggered by topology change.
- One hot partition suffered compaction/GC/lock contention.

Diagnosis:

~~~text
1. Determine targeted vs. scatter–gather.
2. Count shards actually contacted.
3. Compare latency distributions across nodes/shards.
4. Measure pool wait, queues, redirects, and retries.
5. Check replication lag and role changes.
6. Inspect query plans, indexes, and filters.
7. Re-measure with the same workload after controlled changes.
~~~

**Switching from a proxy to client-side routing will not fix a query broadcasting to 200 shards.** Fix the shard key/query pattern or build an appropriate read model.

## 44. Common Misconceptions

| Misconception | Why It Is Wrong | Sound Reasoning |
|---|---|---|
| “Shard keys only affect storage distribution.” | They govern query targeting | Design around access patterns |
| “Direct modulo node count is enough.” | Rebalances relocate keys en masse | Use proper routing metadata/protocols |
| “Client-side routing means picking hosts in app code.” | Official drivers already know topology | Use cluster-aware drivers |
| “A TCP round-robin proxy knows which shard owns a key.” | Lacks shard-key/protocol awareness | Use partition-aware routers/proxies |
| “Using a proxy means the DB needs no coordinator.” | Proxy may pick a node that still coordinates replicas | Inspect per-layer responsibilities |
| “Coordinators always hold the data.” | They may forward to other replicas | Separate coordinator from owner |
| “Token-aware drivers give strong consistency.” | Node selection does not define read/write level | Consistency is a separate contract |
| “`MOVED` and `ASK` are the same.” | One reflects new ownership, one can be temporary | Let drivers handle the protocol |
| “Same Redis hash slot equals a business transaction.” | Colocation does not add multi-step rollback | Pick proper atomic commands/scripts/txns |
| “A query with one network request is cheap.” | Router may fan out across many shards | Measure fan-out and slowest shard |
| “Reading from the right shard is always fresh.” | Replicas can be stale | Pick the right read mode and role |
| “Shard-map caches must never be stale.” | Staleness is handled via redirects/versions | Design safe refresh flows |
| “Changing routing config also moves data.” | Mappings and bytes differ | Coordinate migration/backfill/cutover |
| “Dual-writing two shards is always safer.” | Partial success, reordering, double effects | Use migration protocols with IDs and reconciliation |
| “Timeout means the write never ran.” | Response can drop after commit | Treat as `UNKNOWN` + verify/idempotency |
| “Replication prevents proxies from being SPOFs.” | A lone proxy can break the whole path | Deploy HA proxies/coordinators |
| “More retries mean better recovery.” | Retry storms overload clusters | Use budgets, backoff, jitter |
| “Tenant routing is enough for security.” | Tenant scope still needs authz | Authenticate and enforce at source |
| “Adding more shards always lowers latency.” | Fan-out, metadata, and network costs rise | Size shard count to workload |
| “Cross-shard queries are distributed transactions.” | Merged reads differ from atomic commits | Distinguish reads, writes, and transactions |

## 45. Decision Process for Choosing Where Routing Happens

~~~mermaid
flowchart TD
    A["List workloads and shard keys"] --> B["Targeted or fan-out reads/writes?"]
    B --> C{"Does app have a suitable cluster-aware driver?"}
    C -->|"Yes"| D["Evaluate client-side token/slot awareness"]
    C -->|"No or network-restricted"| E["Evaluate proxy/router"]
    D --> F{"Does DB node still act as coordinator?"}
    E --> F
    F --> G["Define authoritative metadata/epoch"]
    G --> H["Design failover, reshard, refresh, redirects"]
    H --> I["Lock down consistency/read/write/txn contracts"]
    I --> J["Idempotent retries and UNKNOWN handling"]
    J --> K["Benchmark p99, fan-out, connections, queues"]
    K --> L["Runbooks and fault injection"]
~~~

Step-by-step sequence:

1. **Map three main request types:** single-key lookups, list/range queries, cross-shard transactions.
2. **Lock down keys and identity scope:** tenant, user, order, time bucket; validate completely.
3. **Define shard-map authority:** driver cache, router, config service, or database metadata.
4. **Define physical routing:** primary/replica, local DC, read/write consistency.
5. **Select architecture:** smart client, proxy, coordinator, or layered hybrid.
6. **Specify stale-metadata behavior:** `MOVED`/`ASK`, invalidation, refresh, bounded retries.
7. **Design resharding/failover:** ownership authority, epochs, cutover, in-flight writes.
8. **Protect retries:** operation IDs, idempotency, conditional writes, verifying unknown outcomes.
9. **Control performance:** pools, proxy saturation, coordinator fan-out, p99, WAN hops.
10. **Enforce security:** tenant scope, mTLS/credentials, routing hints, auditing.
11. **Instrument the path:** route, shard, node, redirects, pool wait, query plans.
12. **Test failures:** stale maps, node down, topology changes, timeouts, migration rollbacks.

## 46. Practice Exercises

### Exercise 1 — From Key to Replica

For `orderId=order-1001`, trace **`routing key → partition token/slot → logical shard → replica set → selected node`**, noting which layers change during failover vs. resharding.

### Exercise 2 — Missing Shard Key

A collection is sharded by `tenantId`, yet an API only receives `orderId`. Propose three solutions and analyze query counts, access control, and scatter–gather risk.

### Exercise 3 — Modulo Server Count

A team uses Java `String.hashCode()` mod server count. Scaling from 4 to 5 servers causes `NOT_FOUND` errors. Explain the flaw and propose a versioned shard map with a migration plan.

### Exercise 4 — Redis Cluster Slots

How do `order:{order-1001}:status` and `order:{order-1001}:owner` relate by slot? Why does that aid certain multi-key operations without creating an ACID workflow across all side effects?

### Exercise 5 — `MOVED` and `ASK`

During a slot migration, a client receives `ASK`; post-cutover, it receives `MOVED`. Explain how slot-map refreshing differs and why drivers distinguish temporary vs. permanent redirects.

### Exercise 6 — Smart Client

Design a driver caching topology version 42, routing by key, and receiving invalidations/redirects when version 43 appears. Specify retry budgets, refresh coalescing, and handling timeouts on sent writes.

### Exercise 7 — Proxy or Client Routing?

500 apps sit in a private network, backend has 30 nodes, and security policy forbids direct app-to-data-node connections. Pick a candidate architecture and justify proxy HA, pool sizing, latency, and backend auth.

### Exercise 8 — MongoDB `mongos`

For an `orders` collection sharded by `tenantId`, compare `find` with `tenantId` vs. `find` with only `status`. How do you verify targeted vs. broadcast in practice? Why is `mongos` not a shard storing all orders?

### Exercise 9 — Cassandra Coordinator

A table has partition key `(tenant_id, order_id)`. Describe a token-aware Java driver picking a local coordinator, which queries replicas at `QUORUM`. Why does picking a replica not remove the `QUORUM` requirement?

### Exercise 10 — Search Scatter–Gather

A search query requests the 20 newest orders across 12 shards. Design fan-out, local top-k, global merge, and sort tie-breakers. Explain offset-pagination risks while data mutates.

### Exercise 11 — Missing Shard Key in API

`GET /orders/{id}` currently hits 40 shards. Outline optimizations: adding `tenantId`, lookup mappings, changing the shard key, or read models. Analyze consistency and storage trade-offs.

### Exercise 12 — Stale Shard Map

Router A uses epoch 8 (`range R → S1`) while the new owner is `S2` at epoch 9. If A sends a write to `S1`, what source-side checks prevent split ownership?

### Exercise 13 — Resharding

Write a plan to move range `R` from `S1` to `S2`: backfill, catch-up, ownership authority, cutover, redirects, verification, and cleanup. Clarify when rollback remains safe.

### Exercise 14 — Dual-Write

A proxy during migration sends all updates to both old and new shards. Old succeeds, new times out. Detail partial-success, lost-update, and duplicate-increment scenarios; design a recoverable mechanism.

### Exercise 15 — Failover vs. Reshard

`S1` switches primary `node A → B`, then range `R` moves `S1 → S2`. Which caches/maps/metadata in drivers and proxies update in each scenario?

### Exercise 16 — Unknown Write

`CreateOrder` commits on Shard `S2`, then the response is lost. The client refreshes its route and retries. Design the idempotency key, unique constraint, and verification to prevent duplicate orders.

### Exercise 17 — Two-SKU Checkout

An order uses two SKUs on `S1` and `S3`, with the order record on `S2`. Why is routing each key accurately insufficient to guarantee all-or-nothing across all three changes? Propose transactions or a Saga with reservations/compensation.

### Exercise 18 — Proxy SPOF

The database has three replicas/shard but only one routing proxy. When the proxy dies, all APIs fail. Design proxy HA, health checks, backpressure, failover, and metrics.

### Exercise 19 — Token-Aware Locality

Cassandra spans two datacenters; the driver runs in `DC-A`, and replicas sit across regions. Explain local-DC coordinator selection and questions to ask when requesting `LOCAL_QUORUM`.

### Exercise 20 — Tenant Security

A client sends `tenantId=shop-b` while its auth token belongs to `shop-a`. The router accurately targets `S7` for `shop-b`. Explain why accurate routing is still a security flaw, and propose how to enforce tenant scope.

### Exercise 21 — Hot Tenant

One tenant drives 70% of traffic while all of its keys share one shard. Propose subpartitioning, bucketing, or read models, noting impacts on targeted queries and cross-bucket aggregations.

### Exercise 22 — Retry Storm

When a shard primary switches leaders, 2,000 app instances refresh topology and retry simultaneously. Propose backoff/jitter, budgets, pool controls, and metrics to protect the new leader.

### Exercise 23 — Routing Trace

Design a trace from `HTTP → gateway → mongos/coordinator → shard` with `topologyVersion`, shard IDs, replica role, redirects, pool wait, and latency. Distinguish slow routers from slow backends.

### Exercise 24 — Controlled Chaos Testing

Create a test plan for four scenarios: stale slot map, proxy down, shard moving, network timeout after commit. For each, list **initial state, fault event, allowed outcomes, preserved invariants, and observability**.

### Exercise 25 — Architecture Decision

A NoSQL service has Java apps, 50 data nodes, 10,000 requests/sec, 95% ID reads, 5% multi-shard searches, requiring tenant isolation and low p99. Propose client-side, proxy, or coordinator routing (or a hybrid), detailing **routing authority, connection topology, sharding-aware queries, failover behavior, consistency contract, performance budget, and runbook**. Do not decide from node count alone.

---

**Conclusion:** In sharded NoSQL systems, a correct request needs more than the right **key**—it must traverse the right **`partition → shard → node/replica` mapping** at the right moment. **Client-side routing** lets drivers go straight to targets and exploit locality, yet must manage topology caches and many connections. **Proxy/router** layers centralize entry, policies, and routing, yet add a hop and need HA/backpressure. **Coordinator-side routing** lets database nodes coordinate replicas/shards per protocol and often pairs with token-aware clients. Whichever model you choose, separate **targeted queries from scatter–gather, routing from consistency, failover from resharding, and redirects from timeouts with unknown outcomes**. Sound design starts with **access patterns and shard keys**, backed by **authoritative metadata/versioning**, idempotent retries, safe migrations, access enforcement, and hop-by-hop observability—so your application scales shards while always knowing **where requests went, why, and what actually committed**.

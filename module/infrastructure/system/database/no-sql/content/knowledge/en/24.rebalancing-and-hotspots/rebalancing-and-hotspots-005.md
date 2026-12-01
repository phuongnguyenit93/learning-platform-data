# Isolating Large Tenants and Limiting Blast Radius Across Tenants

A SaaS platform running on NoSQL serves 50,000 tenants. Most tenants generate only a few dozen operations per second, yet one enterprise customer suddenly runs a bulk import at 30,000 records/second. Total cluster CPU stays under 50%, yet p99 latency for **unrelated small tenants** jumps from 80 ms to several seconds. Once the large tenant's import job pauses, service returns to normal.

This is a form of the **noisy-neighbor problem**: one tenant's workload consumes shared resources to the point of degrading other tenants. In a distributed system, the cause may lie in a **hot shard/partition**, or in thread pools, connection pools, caches, WALs, compaction, network, query coordinators, or indexing pipelines. Simply adding nodes may not fix it, especially if a **logical partition key** still funnels all traffic into the same load-bearing unit.

This lesson in **Database NoSQL → Rebalancing and Hotspots** focuses on two related yet distinct tasks:

1. **Isolating large tenants:** moving, splitting, or dispersing an oversized tenant's data and operations so no single key/shard/node becomes a bottleneck.
2. **Limiting cross-tenant impact (blast-radius isolation):** ensuring bursts, failures, expensive queries, or background tasks from tenant A do not push tenant B past its SLO beyond acceptable bounds.

We will cover shared/dedicated tenancy, detecting elephant tenants, tenant-aware routing, bucketing and rebalancing, quotas/admission control, worker/cache isolation, data-safe migration, consistency levels, security, per-tenant observability, and Java exercises.

> **Principle:** "Separating data" does not automatically mean "isolating resources." A tenant with its own shard that still shares API gateways, thread pools, metadata services, or networks can continue impacting other tenants. Conversely, a shard-sharing system can achieve strong fairness when resource allocation, admission control, and key design are done properly.

> **Scope:** Partition/shard placement, throughput limits, indexing mechanics, and transactions depend on product/version/configuration. Illustrative numbers are assumptions for reasoning practice, not benchmarks of MongoDB, DynamoDB, Cassandra, Redis, or any specific vendor.

## 1. Defining Tenant, Elephant Tenant, and Noisy Neighbor

A **tenant** is a customer/organization/business scope requiring separate data and resource management under the application contract. A tenant can contain many users, projects, devices, orders, or event streams.

An **elephant tenant** is a tenant whose **data scale or load** dramatically exceeds the norm. A tenant can be an elephant along multiple dimensions:

- Huge document counts.
- Large index footprint.
- Massive write QPS or bytes/second.
- Heavy aggregation/scan queries.
- High concurrent requests.
- Heavy update/delete rates driving compaction/GC.
- Many connections, change-stream consumers, or background jobs.
- Long retention and huge backups/restores.

A **noisy neighbor** is a tenant whose behavior **degrades the experience or availability** of other tenants by competing for one or more shared resources. An elephant tenant is not necessarily a noisy neighbor if properly provisioned and isolated.

### 1.1. Example: Two Tenants Sharing a Hot Shard

~~~~text
Shard S1
  - Tenant A: 1,000 writes/s
  - Tenant B: 35,000 writes/s
  - Tenant C: 900 writes/s

Shard S2
  - 5,000 writes/s across many small tenants

Shard S3
  - 4,500 writes/s across many small tenants
~~~~

If S1 has a steady workload capacity of only ~18,000 writes/s:
- Tenant B builds queues on S1.
- Requests from A and C **on the same shard** get delayed.
- S2/S3 have spare capacity yet cannot absorb load for a logical key assigned to S1.
- Looking at cluster-wide average CPU hides the bottleneck.

### 1.2. Example: Tenant Has a Dedicated Shard Yet Still Causes Interference

~~~~text
Tenant BIG -> Shard BIG
Tenant S1  -> Shard SMALL-1
Tenant S2  -> Shard SMALL-2
                   |
            Shared API gateway
            Shared connection pool
            Shared background worker
            Shared monitoring/log pipeline
~~~~

Tenant BIG sends high-volume queries, exhausting:
- The connection pool.
- Thread pool slots.
- Egress bandwidth.
- Worker queues.
- Query router CPU.

S1/S2 still slow down even though their shards are completely healthy. **Isolating storage without isolating the end-to-end request path is insufficient.**

### 1.3. Isolation Dimensions to Define Separately

| Dimension | Invariant or goal | Example |
| --- | --- | --- |
| **Data isolation** | No tenant reads/writes another tenant's data | Every key and auth check binds tenant |
| **Security isolation** | Per-tenant permissions, secrets, encryption, and audit | Tenant A cannot invoke B's APIs |
| **Performance isolation** | A's bursts do not push B's p99 over budget | Per-tenant concurrency/quotas |
| **Availability isolation** | An outage in A does not take down all tenants | Dedicated pools, cells, shards, or clusters |
| **Failure-domain isolation** | Node/zone faults affect only expected scope | Cell assignment and placement |
| **Operational isolation** | A's backup, restore, migration, or import does not break B | Quota-governed job schedulers |
| **Cost isolation** | Measure and cap resources consumed per tenant | Workload-based chargeback/showback |
| **Compliance isolation** | Data resides in compliant locations, retention, and replication paths | Home region, backup locality |

Do not treat a single **`tenantId`** field in JSON as sufficient proof of all eight goals.

## 2. Signals That a Large Tenant Needs Isolation

Common signals:
- A large tenant accounts for a high share of **write/read QPS**.
- One partition/range carries most of the write load.
- p99 spikes for co-located tenants whenever the large tenant runs imports.
- Adding nodes fails to improve p99/throughput proportionally.
- The large tenant's partition size, tombstones, or index footprint exceeds safe thresholds.
- The large tenant's backups/restores or reports starve other tenants into timeouts.
- The query router touches many shards for one tenant, driving up coordinator CPU.
- The large tenant requires different RPO, data residency, maintenance windows, or SLOs.

However, **do not blame a tenant merely for having many rows**. Find the actual contended resource.

### 2.1. Classifying by Size/Load Dimensions

| Elephant type | Characteristics | Commonly evaluated remedies |
| --- | --- | --- |
| **Storage elephant** | Many bytes, long history, heavy scans/backups | Time buckets, archiving, splitting, storage tiers, job isolation |
| **Write elephant** | Continuous ingest/updates into few keys or partitions | Hash/salt buckets, admission control, proper batching |
| **Read elephant** | Read bursts or heavy queries, cache churn | Read replicas/projections, query budgets, cache partitioning, dedicated compute |
| **Concurrency elephant** | Many connections and in-flight requests | Per-tenant concurrency caps, pool/cell isolation |
| **Maintenance elephant** | Index rebuilds, massive deletes, repairs, heavy compaction | Background I/O budgets, scheduling, dedicated maintenance cells |

One tenant can span multiple categories; splitting data alone may not cure read/cache issues.

### 2.2. "Large Tenant" Is Relative

Thresholds depend on actual workload and capacity:
- 5,000 writes/s may be routine in Design A yet overload keys in Design B.
- A tenant with 100 GiB of cold data may cause less impact than a 1 GiB tenant driving 20,000 updates/s.
- A tenant running reports 10 times/hour may scan terabytes.
- A premium tenant may be permitted larger peaks than a trial tenant.

Thus, **tiering must evaluate multiple dimensions**, not just row counts or revenue.

## 3. Locate the Actual Bottleneck Before Changing the Shard Key

A request pipeline traverses many resources:

~~~~mermaid
flowchart LR
    USER["Tenant request"] --> EDGE["Gateway / auth"]
    EDGE --> API["API workers"]
    API --> ROUTER["NoSQL router"]
    ROUTER --> S1["Shard / partition"]
    ROUTER --> S2["Other shards"]
    S1 --> REPL["Replica / WAL"]
    S1 --> BG["Compaction / index"]
    API --> CACHE["Shared cache"]
~~~~

High-level latency view:

\[
T_{\text{request}}=
T_{\text{queue}}+
T_{\text{gateway}}+
T_{\text{app}}+
T_{\text{routing}}+
T_{\text{storage}}+
T_{\text{merge}}+
T_{\text{network}}
\]

This is an additive conceptual breakdown, not an exact measurement formula for every pipeline since stages can overlap or run in parallel. The key is seeing **where wait/queue time is growing**.

### 3.1. Hot Key vs. Hot Shard vs. Hot Node

- **Hot key:** one partition key value or record hammered by requests.
- **Hot logical partition:** a set of rows under the same logical key that is too big or too busy.
- **Hot physical shard:** a physical unit hosting too many hot logical partitions.
- **Hot node:** a server hosting multiple shards or heavy compaction/replication/CPU load.
- **Hot coordinator:** a router forced to merge too many fan-out queries.
- **Hot shared service:** auth/metadata/cache/connection pool/queue bottlenecking despite healthy storage.

If a physical shard hosts many hot keys, **rebalancing placement** can help. If **a single key** absorbs all writes and cannot be split inside the atomic boundary, rebalancing only moves the hotspot to another node; you must change the data model or admission policy.

### 3.2. Low Aggregate Load Can Still Miss SLOs

Suppose:
- 12 shards, each handling ~8,000 writes/s in a test setup.
- Total offered load is 48,000 writes/s, averaging 4,000/shard.
- Tenant BIG sends 24,000 writes/s routed to one logical key.

Theoretical cluster capacity is 96,000 writes/s, yet the partition holding BIG exceeds capacity; queues and timeouts climb. **Average capacity cannot substitute for capacity on the hottest key/shard.**

### 3.3. Measuring Skew

Let:
- $R$: total requests/s.
- $S$: number of shards.
- $R_{\max}$: requests/s on the hottest shard.

\[
R_{\text{avg}}=\frac{R}{S}
\]

\[
SkewRatio=\frac{R_{\max}}{R_{\text{avg}}}
\]

If $R=48,000$/s, $S=12$, and the hottest shard receives 26,000/s:

\[
SkewRatio=\frac{26,000}{4,000}=6.5
\]

One shard carries **6.5x** the average. Still measure **bytes, IOPS, CPU, and processing time**, because one heavy query is not equivalent to one point lookup.

## 4. Three Fundamental Multi-Tenancy Models

### 4.1. Shared Pool: Shared Cluster, Shared Collection/Table

~~~~text
Cluster SHARED
  Shard 1: Tenant A,B,C,...
  Shard 2: Tenant D,E,F,...
  Shard 3: Tenant G,H,I,...
~~~~

Pros:
- High capacity utilization.
- Easy to scale to many small tenants.
- Minimal per-tenant infrastructure and admin overhead.
- Easy to roll out one shared schema/version.

Risks:
- Shared hotspots and noisy neighbors.
- One schema/index/compaction incident can affect many tenants.
- Shared backup/migration/retention costs.
- Requires strict authorization and quotas.
- Hard to customize RPO/residency/maintenance for special tenants.

### 4.2. Silo: Dedicated Cluster or Cell per Tenant

~~~~text
Tenant BIG -> Dedicated cluster / cell BIG
Tenant A,B,C -> Shared cell SMALL
~~~~

Pros:
- Stronger isolation of compute, memory, cache, and storage.
- Easier per-tenant quotas/SLOs and independent maintenance.
- Easier per-contract index/retention tuning.
- A shard/node/cluster failure is less likely to spill across tenants if control planes are also appropriately isolated.

Trade-offs:
- Higher infrastructure and operational overhead.
- Idle stranded capacity.
- Backup, upgrade, and monitoring multiplied across units.
- Complex routing metadata and automation.
- Shared gateways/auth/control planes can still remain common blast points.

**A dedicated cluster does not mean absolute isolation** if auxiliary services remain shared without budgets.

### 4.3. Bridge/Hybrid: Shared for the Majority, Isolated for Elephants

A practical strategy:

~~~~mermaid
flowchart TD
    ROUTER["Tenant-aware router"] --> LOOKUP["Placement catalog"]
    LOOKUP --> S1["Shared cell 1: small tenants"]
    LOOKUP --> S2["Shared cell 2: small tenants"]
    LOOKUP --> BIG["Dedicated cell: elephant tenant"]
    LOOKUP --> B2["Bucketed tenant on multi-shard cell"]
~~~~

Each tenant has a placement policy:
- Shared single partition.
- Shared yet split across multiple buckets.
- Dedicated shard inside a shared cluster.
- Dedicated compute cell or cluster.
- Dedicated home region per contract.

This is a **spectrum of choices**, not a binary "all shared" vs. "all isolated."

## 5. Choosing Isolation Tier per Tenant

An operational tiering example:

| Illustrative tier | Workload | Possible placement | Guardrails |
| --- | --- | --- | --- |
| **Tiny** | Low data, low QPS | Shared pool | Basic quotas, max query cost |
| **Standard** | Steady load | Shared multi-shard | Tenant concurrency, per-key metrics |
| **Growing** | Occasional large peaks | Dedicated buckets or placement group | Adaptive limits, read projections |
| **Elephant** | Heavy load, tight SLO | Dedicated shard/cell | Reserved capacity, isolation tests |
| **Critical regulated** | Custom RPO/residency/security | Dedicated cluster/region if appropriate | Audited routing, dedicated controls |

This is an illustrative model only. Never use commercial plan names as the sole technical metric: a small customer can trigger massive bursts due to a bug; a huge customer with cold data may not need dedicated compute.

### 5.1. When Should a Tenant Be Promoted Out of the Shared Pool?

A policy might use:
- Sustained high QPS or bytes/s across multiple windows.
- Peak p99 impacting other tenants.
- Hot partition exceeding capacity thresholds.
- Storage or index footprint exceeding safe limits.
- Long scan/backup jobs causing I/O contention.
- Custom SLO/RPO/residency contract requirements.
- Verified growth forecasts.

**Do not automatically migrate data on a 30-second burst**: migration carries risk and cost. Use admission control for immediate stability, then evaluate long-term placement.

### 5.2. When Should a Tenant Be Demoted Back to the Shared Pool?

When a tenant's load drops:
- Do not tear down the dedicated cell immediately if data/backups must be retained.
- Re-check SLO/residency/maintenance terms.
- Factor in two-way migration costs.
- Avoid oscillating back and forth around a threshold.

Use **hysteresis**: separate promote and demote thresholds with sufficiently long observation windows.

## 6. `tenantId` as Shard Key: Easy Access Yet Prone to Elephant Partitions

In SaaS apps, many queries start with `tenantId`:

~~~~text
GET /tenants/T-42/orders
GET /tenants/T-42/users/U-77
GET /tenants/T-42/events
~~~~

Using `tenantId` as the partition/shard key can:
- Route cleanly per tenant.
- Simplify certain intra-tenant transactions/aggregates.
- Support per-tenant exports/backups.
- Align with per-tenant cost tracking/limits.

Yet if tenant BIG drives **35% of total writes**, `hash(tenantId)` does not split that 35% write stream into multiple logical keys. Hashing only distributes **distinct `tenantId` values**.

### 6.1. Common Fallacy

> "We have tens of thousands of tenants, so `tenantId` has high cardinality and data will naturally balance."

Distinct value count **says nothing about request/byte proportions per value**. One customer can generate a third of all traffic; summing many small tenants may not balance it out.

### 6.2. Adding Physical Nodes Does Not Cure a Single Hot Logical Key

If the engine holds one `tenantId` in a single logical partition/record with a throughput ceiling:
- Adding nodes raises total cluster capacity.
- A single key still hits its partition/protocol ceiling.
- Moving the key to a stronger node adds only bounded headroom.
- You must **split the tenant across multiple keys** if invariants and queries allow.

### 6.3. When the Engine Auto-Splits Physical Storage

Some managed NoSQL engines auto-split/move/scale physical partitions. This helps with **large datasets** or wide ranges, yet never assume it can infinitely divide **single-key hot writes** or transaction contention.

Verify:
- Measured throughput on **a single partition key value**.
- Whether APIs enforce per-item/per-partition limits.
- How far adaptive capacity and split policies actually help this workload.
- Whether secondary indexes/GSIs have their own hot keys.
- Which queries/conditional writes must share an atomic boundary.

## 7. Splitting a Large Tenant Into Buckets

A common pattern is **`tenantId + bucketId`**.

~~~~text
Before:
  PK = TENANT#BIG

After:
  PK = TENANT#BIG#BUCKET#00
  PK = TENANT#BIG#BUCKET#01
  ...
  PK = TENANT#BIG#BUCKET#15
~~~~

If records have independent IDs and buckets are chosen deterministically, writes can spread across multiple logical partitions.

### 7.1. Choosing Buckets from a Stable Entity ID

Example:

~~~~text
bucketId = stableHash(orderId) mod 16
partitionKey = tenantId + ":" + bucketId
~~~~

Benefits:
- The same `orderId` always maps to the same bucket if the algorithm and `bucketCount` stay fixed.
- Point lookups can route directly given `tenantId` and `orderId`.
- Writes across independent orders distribute well with a sound hash.

Limitations:
- Tenant-wide queries must read multiple buckets.
- If the client generates a new `orderId` on every retry, duplicates can occur.
- Changing 16 → 32 buckets alters the mapping; requires versioned routing/migration.
- One **ultra-hot order** still sits in one bucket; adding buckets does not split writes to that single order.

### 7.2. Bucketing by `userId`

If a large tenant has many users:

~~~~text
bucketId = stableHash(userId) mod 16
~~~~

This keeps all orders of one user in one logical bucket, aiding user-local queries.

However, if **one user** generates 80% of the tenant's traffic, that bucket remains hot. Choosing `hash(orderId)` vs. `hash(userId)` depends on **which operations require locality and per-user skew**.

### 7.3. Time Buckets

An event-log design:

~~~~text
PK = (tenantId, dayBucket)
SK = (eventTime, eventId)
~~~~

Bounds partition size over time and aids retention, yet all of BIG's writes today still pile into **the current `dayBucket`**.

To spread active writes:

~~~~text
PK = (tenantId, dayBucket, hashBucket)
SK = (eventTime, eventId)
~~~~

Then querying a day must fan out across `hashBucket`s and merge by `(eventTime, eventId)`.

**Time buckets mainly bound size/history; hash buckets enable parallel write dispersal.** Do not conflate the two goals.

### 7.4. Calculating Bucket Count from Capacity and Headroom

Suppose:
- Tenant BIG peaks at **21,000 writes/s**.
- One logical partition sustainably handles **4,000 writes/s** per specific benchmark.
- You want at most **65%** utilization to preserve headroom.

Target capacity per bucket:

\[
R_{\text{bucket,target}}=4,000\times0.65=2,600\text{ writes/s}
\]

Ideal bucket count:

\[
B_{\min}=\left\lceil\frac{21,000}{2,600}\right\rceil=9
\]

At least **9 buckets** are needed under perfectly uniform distribution, before accounting for skew, read traffic, replication, compaction, and unexpected peaks. A deployment might test 12 or 16 buckets after measuring read fan-out trade-offs.

**Never take a whole node's advertised capacity as a single partition's capacity.** The 4,000/s figure above is a benchmark assumption, not a universal NoSQL limit.

### 7.5. More Buckets Are Not Always Better

If 16 buckets serve tenant-wide queries:
- Querying one order targets 1 bucket if ID is known.
- Querying "20 newest orders" fans out to 16 buckets.
- Querying "12-month total revenue" can touch massive numbers of time × hash buckets.

The coordinator must merge, sort, and paginate; p99 tracks the slowest bucket. Size bucket counts using **both read and write costs**, not write throughput alone.

## 8. Moving a Large Tenant to a Dedicated Shard/Cell

Another path is **moving tenant BIG out of the shared pool**.

~~~~text
               Tenant routing catalog
                 /             \
          Shared cells       BIG cell
       T1,T2,T3,...          T-BIG
~~~~

Isolation levels:

| Level | What gets better isolated | What often remains shared |
| --- | --- | --- |
| **Dedicated logical partition** | Data/key path | Node/CPU/disk/cache usually still shared |
| **Dedicated physical shard** | Load of specific partitions/storage | Router, cluster metadata, API, network |
| **Dedicated compute pool/cell** | Workers, connection pools, cache, storage at cell level | Global gateway, identity, billing |
| **Dedicated cluster** | More isolated data control plane and cluster resources | Gateway/auth/control plane/ops may still be shared |
| **Dedicated region/environment** | Stronger failure domain/compliance by design | Cross-region dependencies, remaining shared services |

**A cell** is typically an operational unit bundling service/data capacity with tenant-based routing. It is an application architecture term, not a built-in primitive of every database.

### 8.1. When a Dedicated Cell Works Well

- A tenant requires dedicated reserved capacity.
- The workload involves heavy scan/aggregation queries or indexes that are hard to split.
- SLOs and maintenance windows differ from smaller tenants.
- Custom replica placement, backup, or encryption policies are required.
- Repeated incidents prove the shared pool cannot meet isolation budgets.

### 8.2. When a Dedicated Shard Is Still Not Enough

A job for tenant BIG fires 10,000 requests/second, and each request:
- Hits the shared auth service.
- Holds 1 connection in the API pool.
- Occupies 1 worker thread.
- Emits 100 KiB of logs.

Even with a dedicated DB shard, BIG can still overwhelm auth/API/log pipelines. You need **quotas and bulkheads from edge to storage**, not just database placement.

### 8.3. Never Split a Tenant by Copying Data to Two Clusters and Allowing Free Dual Writes

When moving BIG from shared to dedicated, letting **both clusters act as write authorities** without strict transaction/conflict rules causes split brain:
- Two bookings sharing the same logical ID.
- Divergent updates.
- The same `operationId` executing in two places.
- Deletes on one side "resurrecting" after replay from the other.

Migration requires **a single clear authority or explicit multi-region protocol**, not just a DNS flip.

## 9. Routing Large Tenants via a Versioned "Routing Catalog"

A hybrid system must know where each tenant resides. Illustrative routing metadata:

~~~~json
{
  "tenantId": "T-BIG",
  "placement": "DEDICATED_CELL",
  "cellId": "CELL-17",
  "homeRegion": "VN",
  "routingVersion": 12,
  "bucketScheme": "HASH_ORDER_ID_V1",
  "bucketCount": 16,
  "state": "ACTIVE"
}
~~~~

A small tenant:

~~~~json
{
  "tenantId": "T-42",
  "placement": "SHARED",
  "cellId": "CELL-02",
  "homeRegion": "VN",
  "routingVersion": 4,
  "bucketScheme": "SINGLE_BUCKET",
  "bucketCount": 1,
  "state": "ACTIVE"
}
~~~~

### 9.1. What Guarantees Does the Router Need?

- **Stable routing:** the same tenant/operation does not hop locations arbitrarily.
- **Versioning:** routers know which mapping is currently active.
- **Auth isolation:** `tenantId` comes from a trusted identity context, never just a client header.
- **Resilience:** the catalog must not live solely in one service instance's RAM.
- **Metadata freshness:** routing caches need proper invalidation/epoch/fencing.
- **Fallback:** catalog outages must not halt all tenants if safe fallback strategies exist.
- **Observability:** logs/traces carry tenant/cell/`routingVersion` without exploding metric cardinality.

### 9.2. Stale Routers During Cutover

~~~~text
T0 Tenant BIG belongs to CELL-A, routingVersion=11.
T1 Cutover to CELL-B, routingVersion=12.
T2 Old API instance still caches version=11.
T3 Old instance sends WRITE to CELL-A.
~~~~

If CELL-A still accepts writes without checking the epoch, **two locations** can mutate the same tenant concurrently.

An effective guard:
- CELL-A switches to read-only/redirect after losing ownership.
- Writes must carry **`routingVersion`/epoch** validated at the source.
- The new owner activates only after a valid cutover barrier.
- Stale writers are rejected or redirected to the new authority—never committed in parallel.

**Router cache TTL is not a complete fencing mechanism.** Stale metadata can linger in workers, retry queues, or paused processes beyond the TTL.

## 10. Java 21: Stable Tenant Routing and Bucketing

Example Java API separating routing logic from the repository. These types illustrate architecture, not a specific NoSQL SDK.

~~~~java
public enum Placement {
    SHARED,
    DEDICATED_CELL
}

public record TenantRoute(
        String tenantId,
        String cellId,
        String homeRegion,
        long routingVersion,
        Placement placement,
        int bucketCount
) {
    public TenantRoute {
        if (bucketCount <= 0) {
            throw new IllegalArgumentException(
                    "bucketCount must be positive");
        }
    }
}

public interface TenantRouteCatalog {
    TenantRoute routeFor(String authenticatedTenantId);
}
~~~~

### 10.1. Computing Buckets With a Stable Hash

~~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class TenantBucket {
    private TenantBucket() {}

    public static int forEntity(String stableEntityId, int bucketCount) {
        if (stableEntityId == null || stableEntityId.isBlank()) {
            throw new IllegalArgumentException("stableEntityId is required");
        }
        if (bucketCount <= 0) {
            throw new IllegalArgumentException("bucketCount must be positive");
        }

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(stableEntityId.getBytes(StandardCharsets.UTF_8));
            long bits = ByteBuffer.wrap(digest).getLong();
            return (int) Long.remainderUnsigned(bits, bucketCount);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
~~~~

Usage:

~~~~java
TenantRoute route = catalog.routeFor(authenticatedTenantId);

int bucket = TenantBucket.forEntity(
        stableOrderId,
        route.bucketCount()
);

String partitionKey =
        route.tenantId() + "#BUCKET#" + bucket;

// Send the operation to route.cellId(), including routingVersion.
// Storage must validate ownership/version at the write boundary.
~~~~

**Notes:**
- SHA-256 + modulo is an **application bucketing** example, not internal mandatory routing for DynamoDB/MongoDB/Cassandra/Redis.
- Version the **hash algorithm, UTF-8 normalization, input identity, and bucket count**.
- Changing `bucketCount` shifts modulo placement; older data needs routing versions/migration.
- **`stableOrderId`** must stay identical across retries; if clients generate new IDs, stable hashing still cannot prevent business duplicates.
- An authoritative store with conditional/transaction guards is still needed to protect order uniqueness/invariants.

### 10.2. `tenantId` Must Come from Auth Context

Broken flow:

~~~~text
Client sends X-Tenant-ID: T-VICTIM
Router trusts header -> accesses T-VICTIM's shard
~~~~

Correct flow requires:
- Authenticated identity.
- Membership/role check for the requested tenant.
- `tenantId` verified at the authorization layer.
- Data-level tenant guards where applicable.
- Auditing that never leaks another tenant's data.

**Routing isolation does not replace authorization isolation.**

## 11. Isolation Also Requires Admission Control

Splitting data without capping how much resource a tenant can consume still risks noisy neighbors.

**Admission control** decides **whether to admit a request at that moment** before it consumes expensive resources.

Controls can target:
- Requests/second.
- Writes/second or bytes/second.
- Concurrent queries.
- Running batch jobs.
- Bytes scanned.
- Estimated CPU cost.
- Connections or worker slots.
- Memory/IO budgets for aggregations.
- Search result size and pagination depth.

### 11.1. Token Buckets for Controlled Bursts

A token bucket has:
- **Rate $r$:** tokens added per second.
- **Capacity $B$:** max accumulated tokens, allowing short bursts.
- **Cost $c$:** each request consumes $c$ tokens.

If a tenant has $r=1,000$ tokens/s, $B=5,000$, and each write costs 1 token:
- Maximum burst from a full bucket spends up to 5,000 tokens.
- Sustained average load should stay within the 1,000 tokens/s refill rate.
- If requests vary sharply in cost, $c$ should exceed 1 or use a separate cost budget.

Conceptual formula:

\[
tokens(t)=\min(B, tokens(t_0)+r\cdot(t-t_0))
\]

Admit requests only when `tokens >= c`.

A token bucket **does not protect every resource** if per-request costs vary by 1–10,000x while all charge $c=1$. You may need **cost-estimated limiting adjusted by observed usage**.

### 11.2. Concurrency Limits Differ from Rate Limits

100 requests/s each taking 20 ms use few worker slots; 100 requests/s each taking 20 seconds can fill the entire pool.

By Little's Law intuition:

\[
L \approx \lambda W
\]

With $\lambda=100$ requests/s and $W=20$ seconds:

\[
L\approx2,000\text{ requests in flight}
\]

A tenant can stay under its QPS quota yet occupy 2,000 connections/worker slots. Therefore, enforce **per-tenant in-flight caps, timeouts, and cancellation semantics** alongside rate limiters.

### 11.3. Budgets for Heavy Queries

A query:

~~~~text
Find all events for tenant BIG
WHERE createdAt >= 2020
ORDER BY score DESC
~~~~

can touch hundreds of partitions. Capping at 100 queries/s alone is insufficient.

Enforce:
- Max time range.
- Max rows/bytes scanned.
- Max shards touched.
- Mandatory pagination/cursors.
- Query timeouts and memory caps.
- Offloading analytical queries to batch systems.
- Pre-aggregation and materialized views.
- Cost-based admission.

If aborting a query with side effects, design **cancellation and retries** carefully; never assume a client timeout automatically cancels server-side execution.

## 12. Java: Illustrative Per-Tenant Concurrency Guard

An application can cap concurrent heavy operations per tenant. The code below illustrates a **local process guard**, not a complete distributed quota.

~~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public final class LocalTenantBulkhead {
    private final Map<String, Semaphore> permits =
            new ConcurrentHashMap<>();
    private final int maxConcurrentPerTenant;

    public LocalTenantBulkhead(int maxConcurrentPerTenant) {
        if (maxConcurrentPerTenant <= 0) {
            throw new IllegalArgumentException("positive limit required");
        }
        this.maxConcurrentPerTenant = maxConcurrentPerTenant;
    }

    public <T> T execute(String tenantId, Supplier<T> work) {
        Semaphore semaphore = permits.computeIfAbsent(
                tenantId,
                ignored -> new Semaphore(maxConcurrentPerTenant)
        );

        if (!semaphore.tryAcquire()) {
            throw new TenantBusyException(
                    "tenant concurrency limit reached");
        }

        try {
            return work.get();
        } finally {
            semaphore.release();
        }
    }

    public static final class TenantBusyException
            extends RuntimeException {
        public TenantBusyException(String message) {
            super(message);
        }
    }
}
~~~~

Usage:

~~~~java
Order order = bulkhead.execute(tenantId, () ->
        orderRepository.findExpensiveOrder(tenantId, orderId)
);
~~~~

**Limitations of this example:**
- Protects only **one JVM**; 20 API instances allow 20x this quota.
- `ConcurrentHashMap` grows with tenant count; production needs eviction/lifecycle cleanup to avoid unbounded memory growth.
- No queue fairness, priorities, or timeouts by tenant tier.
- Does not directly bound I/O bytes, DB threads, or query CPU.
- Does not control external jobs/SDK retries.
- Does not replace source-side quotas/conditional guards.

Real implementations coordinate **per-instance caps with global quota/lease/admission policies**, avoiding un-fenced homegrown distributed locks for critical invariants.

## 13. Fair Scheduling: Heavy Requesters Must Not Monopolize Workers

If a shared worker queue is a single global FIFO:

~~~~text
Queue:
  BIG, BIG, BIG, BIG, BIG, ... 50,000 jobs ...
  SMALL-A
  SMALL-B
~~~~

Small tenants' jobs wait behind a massive backlog even for a single operation.

Design patterns:
- **Per-tenant queues** with round-robin/weighted fair scheduling.
- **Weighted fair queuing** for tenants with different tiers/capacities.
- **Reserved worker slots** for latency-sensitive workloads.
- **Queue caps** so one tenant cannot exhaust RAM/broker partitions.
- **Deadline-aware scheduling** or separating interactive vs. batch lanes.
- **Per-tenant retry budgets**.
- **Backpressure from storage** propagated back to the API.
- **Dead-letter/recovery queues** so poison jobs do not block the line.

### 13.1. What Does Weighted Fairness Guarantee?

Suppose a worker pool has 100 slots:
- BIG gets weight 5.
- SMALL-A and SMALL-B each get weight 1.

A balanced scheduler allocates capacity proportional to weights **when all queues have backlog**, yet real policies must clearly define **minimum reserved capacity, caps, and work-conserving behavior**.

Key points:
- When SMALL-A has no requests, BIG can use idle capacity if allowed.
- When SMALL-A resumes, BIG must yield within a defined interval/SLO.
- If BIG runs an un-preemptable 30-minute job, enqueue-level fairness is insufficient; enforce **job duration/resource** limits.

### 13.2. Separate Queues Do Not Help if Downstream Still Bottlenecks Together

If the scheduler is perfectly fair yet every tenant writes into **one hot partition**, queues simply reform at the database. Fairness is needed across:
- API gateways.
- Worker pools.
- DB connection pools.
- Shard routing.
- Background compaction/index jobs.
- Other shared downstreams.

**Isolation is an end-to-end property of the request path, not a single middleware.**

## 14. Bulkhead Pattern: Establishing Fault Boundaries

**Bulkheads** borrow from ship compartments: flooding one compartment does not sink the whole ship.

In SaaS NoSQL, bulkheads can be:
- Dedicated connection pools for BIG.
- Separate thread pools for reports/imports.
- Dedicated query coordinators.
- Tenant-aware queue partitioning.
- Dedicated cache namespaces and memory budgets.
- Dedicated background job schedulers.
- Dedicated cells/clusters.
- Circuit breakers or rate limits per tenant/operation class.

### 14.1. A Shared Circuit Breaker Can Cause Collateral Damage

If a single global breaker trips because tenant BIG keeps timing out, all tenants fail even while other shards are healthy.

Consider:
- Breakers scoped by **cell/shard/downstream**.
- Distinguishing failures by operation type.
- Never lumping every tenant under one semaphore/breaker purely for convenience.
- Capping breaker labels/objects when tenant count is huge.
- Fallbacks only when allowed by the data contract.

### 14.2. Shared Connection Pools

Suppose the API uses a pool of 200 DB connections. Tenant BIG runs 180 long queries, leaving 20 connections for all other tenants.

Moving BIG to another shard **does not fix this** if the API still shares that 200-connection pool. You may need:
- Pools per workload class/cell.
- Per-tenant concurrent query limits.
- Query timeouts/cancellation.
- Routing bulk scans to a batch pool.
- Admission control before acquiring a connection.

Creating **one pool per tenant across 50,000 tenants** is impractical either; use tiered pooling: shared pooled classes, dedicated pools for elephants, and logical per-tenant quotas.

## 15. Caches Are Shared Resources Vulnerable to Noisy Neighbors

A tenant with a huge dataset can scan millions of keys and evict smaller tenants' working sets from cache.

~~~~text
Tenant SMALL:
  10,000 hot keys, 95% hit rate

Tenant BIG:
  scans 5,000,000 distinct keys
  -> cache churn

After scan:
  SMALL hit rate plunges
  -> more storage reads
  -> p99 spikes
~~~~

Remedies to evaluate:
- Cache quotas/partitions for heavy workloads.
- Dedicated caches or cache tiers.
- Admission policies excluding one-off scan results from hot caches.
- Per-tenant key prefixes and instrumentation.
- Appropriate TTL/eviction policies.
- Query scan limits.
- Cache warmup and working-set estimation.

### 15.1. Key Namespaces Are Not Memory Isolation

~~~~text
cache:T-SMALL:...
cache:T-BIG:...
~~~~

Prefixes aid key lookup/control and prevent collisions, yet if all keys share one eviction pool, BIG still evicts SMALL's data.

### 15.2. Cache Stampede After Isolating a Large Tenant

When changing placement/cell:
- BIG's cache in the new cell starts cold.
- Thousands of concurrent requests miss the cache.
- The new database receives a read burst.
- Routers may retry against both old and new cells if mappings are unsettled.

Needed:
- Rate-limited warmup.
- Request coalescing on hot keys.
- Gradual traffic shifting.
- Concurrency caps while caches are cold.
- Monitoring miss rates and backend saturation post-cutover.

**A "zero-downtime" migration can still wreck p99 if cache warmup is ignored.**

## 16. Storage Maintenance and Background Load

NoSQL engines do more than handle foreground requests. Storage engines run:
- WAL flushes and checkpoints.
- Compaction/garbage collection.
- Index builds/rebuilds.
- TTL expirations/tombstone cleanup.
- Backups/snapshots.
- Anti-entropy/repairs.
- Replica bootstrapping.
- CDC/log shipping.
- Search refreshes/segment merges.

A large tenant with heavy updates/deletes/TTLs generates high **write amplification** and background I/O even after API QPS drops.

### 16.1. Why Does p99 Stay High After Pausing Tenant BIG?

Suppose BIG just finished a massive write/delete batch:
- Frontend write QPS drops to 0.
- Compaction backlog remains huge.
- Tombstones linger in SSTables.
- Index merges continue burning CPU/disk.
- Replicas are still replaying logs.

Other tenants sharing the same disk/node stay slow.

**Never judge isolation solely during active requests; measure the backlog recovery period too.**

### 16.2. Bounding Background I/O

Engine-dependent strategies:
- Configure compaction/repair I/O budgets where supported.
- Schedule backups/imports outside peak hours.
- Reserve storage headroom.
- Move BIG to a dedicated cell for independent maintenance.
- Pace bulk deletes/updates in controlled batches.
- Monitor backlog, file counts, and read/write amplification.
- Avoid running resharding + index rebuilds + backups concurrently on the same cell.

Never disable compaction/repair indefinitely: it worsens read amplification, disk pressure, and consistency/recoverability.

## 17. Indexes, Search, and Cross-Tenant Query Fan-Out

A shared dataset might index:

~~~~text
(tenantId, status, createdAt)
(tenantId, userId, createdAt)
(tenantId, roomId, day)
~~~~

If tenant BIG has 100 million records, a `tenantId`-prefixed index still scopes ranges, yet querying "all pending items over 5 years" remains heavy and contends with small tenants.

Distinguish:
- Targeted queries reading huge volumes of data.
- Queries fanning out across many shards reading little per shard.
- Queries hitting global secondary indexes with separate cost/lag.
- Aggregation queries needing heavy merges and RAM.
- Mandatory cross-tenant/report queries with dedicated budgets.

### 17.1. A Tenant Split Into 16 Buckets

With:

~~~~text
PK = (tenantId, bucketId)
~~~~

Queries knowing `tenantId` without `bucketId` must fan out to relevant buckets or use a projection.

~~~~text
Tenant BIG:
  Bucket 00 -> newest 20 candidates
  Bucket 01 -> newest 20 candidates
  ...
  Bucket 15 -> newest 20 candidates
                  |
                  v
           merge global top 20
~~~~

This is one simple top-k approach when local queries and sort semantics allow; pre-merge cost can reach 16 × 20 candidates. Subsequent pagination needs stable cursors/tie-breakers.

### 17.2. Read Projections for Tenant-Wide Lists

You can separate:
- **Source** partitioned by `(tenantId, bucketId)` for distributed writes.
- **BookingsByUser** by `(tenantId, userId, month)`.
- **PendingByTenant** by `(tenantId, status, timeBucket, bucket)`.
- **RevenueDaily** aggregated by `(tenantId, day)`.

~~~~mermaid
flowchart LR
    SRC[("Authoritative source")] --> OUT["Outbox / CDC"]
    OUT --> USER[("BookingsByUser")]
    OUT --> PEND[("PendingByTenant")]
    OUT --> REV[("RevenueDaily")]
~~~~

However, read projections:
- Increase write amplification and storage.
- Introduce replication/index lag.
- Can receive duplicate/out-of-order events.
- Need `eventId`/versions, idempotent consumers, and reconciliation.
- Must never serve stale data as the **sole authority** for inventory/quotas/payments.

### 17.3. Batch Analytics Must Use a Separate Path When Needed

A report scanning billions of records can:
- Run against a suitable replica/warehouse/lake.
- Use time-window exports or CDC.
- Carry strict time, byte, and concurrency caps.
- Have its own freshness and consistency contract.
- Never starve DB connections from interactive checkout.

**Separating interactive and analytical workloads** often matters far more than adding another index.

## 18. Isolation and Transactions: Do Not Weaken Invariants for Throughput

When splitting tenant BIG from one partition into multiple buckets, transactional operations can become cross-partition.

For instance, an order must:
- Reserve inventory across two SKUs.
- Write `Order`.
- Write `OperationResult`.
- Write `OutboxEvent`.

If records scatter across buckets, ask:
- Does the engine support multi-item/cross-shard transactions at this scope?
- Are conditional updates available per SKU?
- Which isolation guarantees prevent oversells/lost updates?
- How are unknown commit outcomes handled?
- Can aggregates be restructured or replaced with reservation workflows?

**Never let two buckets independently confirm selling the same last item just to spread load.**

### 18.1. Co-Location by Business Invariant

One way to guard a slot:

~~~~text
SlotKey = TENANT#T-BIG#ROOM#R-08#DAY#2026-12-01
~~~~

A conditional write:

~~~~text
IF slot.status == FREE
THEN slot.status = RESERVED
     slot.bookingId = B-901
~~~~

Even if the tenant's Orders are sharded by `orderId`, **`SlotKey`** serves as a dedicated arbiter for the non-overlapping booking invariant.

If a single room/day runs ultra-hot:
- You may accept contention at the decision point.
- Or model slot rights at finer granularity if business rules permit.
- Never create multiple independent "slot available" records without preventing double bookings.

### 18.2. Cross-Shard Transactions Have Costs, Yet Are Not Forbidden by Default

Some NoSQL databases support distributed transactions; costs may include:
- Cross-shard coordination.
- Two-phase commit or equivalent protocols.
- Locks/conflicts/aborts.
- Timeouts and unknown commit outcomes.
- Multi-shard quorum dependencies.
- Elevated p99 whenever one shard lags.

Never assume **same shard automatically grants transactions**, nor assume **cross-shard transactions are impossible**. Check your engine's exact contract.

### 18.3. Idempotency When a Tenant Moves Between Cells

If `OP-101` committed on CELL-A yet its ACK was lost, and the tenant immediately moves to CELL-B:
- Retrying `OP-101` against CELL-B can look like a brand-new operation if the ledger has not migrated.
- If B accepts without checking A's outcome, duplicates happen.
- If A keeps accepting writes, history forks.

Migrate **operation ledgers, unique guards, and commit history** in proper order; cutover requires **fencing** and lookup of prior operations.

## 19. Migrating a Large Tenant: More Than Copying Rows

Moving BIG from shared cell A to dedicated cell B can follow:

~~~~mermaid
flowchart TD
    S["ACTIVE on A"] --> P["PREPARING B"]
    P --> C["COPY SNAPSHOT"]
    C --> F["CATCH UP via CDC"]
    F --> Q["VERIFY parity"]
    Q --> X["FENCE A writes / CUTOVER"]
    X --> V["ACTIVE on B"]
    V --> R["RETIRE A after retention"]
~~~~

This is a conceptual stage diagram. Exact cutover mechanics depend on database capabilities, replication protocols, transaction boundaries, and product downtime tolerances.

### 19.1. Preparation Phase

- Provision cell B with suitable capacity and backup/replica policies.
- Verify schemas/indexes, TTLs, and data residency.
- Allocate a new `routingVersion`/ownership epoch.
- Configure auth, encryption, and tenant observability.
- Define the snapshot/CDC strategy.
- Provision network/storage headroom for copying and temporary files.

### 19.2. Snapshot and CDC

One model:
1. Record a trusted snapshot watermark.
2. Copy data to B.
3. Capture ongoing changes on A in parallel.
4. Apply CDC in proper order/version.
5. Handle duplicates/out-of-order events/deletes/tombstones.
6. Wait for B to catch up to the required checkpoint.

**Snapshot + CDC does not guarantee consistency if a gap exists between the snapshot point and CDC start.** Use a checkpoint/snapshot mechanism provably free of missed changes.

### 19.3. Maintain a Single Write Authority During Cutover

One strategy:
- A remains authoritative until cutover.
- B receives snapshot/CDC yet does not accept independent writes.
- Once B passes parity checks, **fence A** on the old epoch.
- Routers switch to B on the new epoch.
- B accepts writes as the source of truth.
- A stays read-only/redirect/retention per policy.

If using dual-write to shorten cutover, build explicit synchronization and recovery when one side succeeds and the other fails. **Never assume two separate PUTs are atomic.**

### 19.4. Data Not to Forget

Beyond business rows, migrate:
- `operationId`/idempotency ledgers.
- Unique constraint registries.
- Transaction/outbox records.
- Tombstones and deletion history.
- User/tenant metadata.
- Indexes, aggregates, and materialized views.
- TTL/retention state.
- Sequence/version/epoch metadata.
- CDC checkpoints.
- Audit records and legal-hold flags where applicable.

If you copy bookings while omitting the operation ledger, a post-cutover retry can create a second booking.

### 19.5. Verify Parity via Invariants, Not Just Row Counts

Matching row counts do not prove:
- Amounts/quantities are right.
- No updates were lost.
- No duplicates exist.
- Versions/tombstones are current.
- Unique constraints hold.
- Index read paths are query-visible.
- CDC has zero gaps.

Reconcile:
- Counts and checksums by bucket/time.
- Sums/aggregates against authoritative totals.
- `operationId` uniqueness.
- Sampled or full key-value comparisons where feasible.
- Last-applied CDC checkpoint.
- Business invariants.
- Read/query behavior and p99 on B.

### 19.6. Rollback Is Not Simple Once B Accepts Writes

Once B becomes authoritative and accepts new writes, "pointing routers back to A" risks losing those new writes.

Rollback requires:
- Explicit ownership/epoch resolution.
- Replaying new writes from B back to A where supported.
- Fencing B before A resumes writes.
- Verifying parity and transaction states.
- Preserving ACKed writes and idempotency history.
- A **forward-fix** plan if rollback is no longer safe.

After a certain point, a migration may have **no fast rollback**; state this explicitly before cutover.

## 20. Avoid Promoting/Demoting Too Frequently

A tenant with daily bursts:
- Today exceeds quota for 10 minutes.
- Tomorrow is quiet.
- The next day bursts again.

Migrating cells on every spike causes:
- Huge copy costs.
- Constantly cold caches.
- Routing churn.
- Higher split-brain/duplicate risk.
- Wasted temporary resources.

Maintain a stable policy:
- Protect bursts with quotas/admission first.
- Promote on sustained pressure or grounded forecasts.
- Apply hysteresis to avoid flapping.
- Reserve sufficient capacity for forecasted peaks.
- Demote only when retention/SLO policies and migration costs make sense.

### 20.1. An Illustrative Policy

~~~~text
PROMOTE candidate:
  - >65% safe write capacity for 7 consecutive days
  or
  - p99 impact on other tenants >SLO 3 times in 30 days
  or
  - custom residency/contract requirement.

DEMOTE candidate:
  - <25% safe capacity for 60 days
  and
  - no contractual dedicated requirement
  and
  - migration savings > migration/risk budget.
~~~~

**Illustrative thresholds only**, not universal best practices. Adjust days and ratios to your product's data, cost, and risk profile.

## 21. Per-Tenant SLOs and Error Budgets

Measuring only service-wide p99 masks small tenants whenever BIG dominates request volume.

Example:
- BIG sends 100,000 requests, p99=80 ms.
- 100 small tenants send 100 requests each, p99=2 s due to a shared secondary shard.
- Service-wide latency still looks great because BIG dominates the sample count.

An isolation SLO must answer:
- **Who is the protected unit?** Tenant, tier, cell, request class?
- **Which requests are measured?** Interactive reads, writes, background batches?
- **Against what baseline?** When noisy tenants are quiet vs. bursting.
- **What degradation is acceptable?** p99 increase, error rate, queue wait?
- **Over what window?** 1 minute, 1 hour, 30 days?
- **Do tiny tenants have enough samples to compute p99?**

### 21.1. Blast-Radius SLIs

An illustrative SLI:

\[
AffectedTenants =
\left|\left\{t : p99_t>SLO_t
\text{ during incident}\right\}\right|
\]

Also track:
- Count of tenants hitting errors from a hot shard.
- Tenant-weighted success rate.
- Share of tenants whose p99 stays within threshold.
- Max tenants sharing an overloaded cell.
- Time from burst onset until admission control engages.
- Recovery time after BIG stops bursting.

**Never use one metric for both performance and correctness.** A fast response returning another tenant's data is a severe security incident, not an SLO pass.

### 21.2. Metric Cardinality

With 200,000 tenants, attaching:

~~~~text
tenantId
endpoint
status
shardId
operationType
region
~~~~

to every metric explodes time-series counts and pressures the TSDB.

A sound strategy:
- Aggregate metrics by cell/tier/operation class.
- Detailed per-tenant metrics only for top-N/elephant tenants.
- On-demand tracing or sampled logs with controlled `tenantId`.
- Heavy-hitter sketches/top-K to detect hot tenants.
- Separate audit logs with PII and retention controls.
- Never attach unbounded `tenantId` as a label on every event metric.

**Maintain tenant-level visibility without turning monitoring into a new noisy neighbor.**

## 22. Cost Isolation and Showback

In a shared system, a tenant consumes:
- Storage bytes and replica copies.
- Read/write capacity.
- Index write amplification.
- Cross-region transfers.
- Cache memory.
- Query CPU and memory.
- Backup/snapshot bytes.
- Compaction/repair/CDC.
- Search/analytics resources.

If billing considers only document count, a tenant with 1 million small rows and 50,000 updates/s can cost far more than a tenant with 100 million cold rows.

### 22.1. A Preliminary Cost Model

\[
Cost_t \approx
c_rR_t+
c_wW_t+
c_sS_t+
c_nN_t+
c_bB_t+
c_qQ_t
\]

Where:
- $R_t, W_t$: read/write work in appropriate units.
- $S_t$: replicated/indexed storage.
- $N_t$: network/egress.
- $B_t$: backup/maintenance work.
- $Q_t$: scan/query CPU or equivalent.

Coefficients $c_i$ are internal cost weights, not fixed across vendors. Allocate shared overhead—metadata, standby capacity, compaction, backups—so efficiency is not misjudged.

### 22.2. Dedicated Tenancy Can Be Costlier Yet Justified

Moving BIG to a dedicated cell:
- Can raise dedicated infrastructure cost.
- Cuts tail latency and errors for 10,000 other tenants.
- Simplifies capacity forecasting.
- Shrinks blast radius when BIG runs heavy jobs.
- Supports high-value compliance/SLOs.

Weigh **incremental isolation cost** against **SLO, revenue, support, and operational risks** of staying shared.

## 23. Security and Data Isolation Must Hold During Tenant Separation

Tenant migration is a high-risk security moment:
- Copying the wrong `tenantId`.
- Routing to another tenant's namespace.
- API accepting an unauthenticated client header.
- New backups missing encryption/retention policies.
- Metrics/logs leaking data or tenant identifiers.
- Permissions in the new cell not matching parity.
- Temporary migration credentials left unrevoked.
- Data in the new region violating residency.

### 23.1. Tenant Authorization on Every Path

Correct flow in principle:
1. Authenticate the caller.
2. Determine tenant membership/role.
3. Extract trusted `tenantId` from auth context.
4. Query the routing catalog.
5. Execute queries with tenant guards/namespaces.
6. Enforce authorization at the storage/data-access layer where possible.
7. Audit sensitive actions and migrations.

**Shard location is not a credential.** Knowing a `cellId` or partition key must never grant unauthorized access.

### 23.2. Data Residency

Moving BIG to a dedicated cluster in another region must account for:
- Source data.
- Read replicas and backups.
- WAL/CDC/change streams.
- Search indexes.
- Object storage exports.
- Observability logs and support tools.
- Disaster recovery.

Merely setting **`homeRegion=VN`** in the catalog while copying backups to disallowed locations fails compliance.

### 23.3. Deleting Tenant Data After Migration

When retiring the old cell:
- Confirm the new cell holds policy-ACKed data.
- Retain required idempotency history within its retention window.
- Protect in-flight retries and lagging CDC consumers.
- Delete/re-scope backups, snapshots, and caches per procedure.
- Check legal holds and audit requirements.
- Never purge too early before running a restore drill.

**Data migration completed** and **data erasure completed** are two distinct operational states.

## 24. Engine-Specific Considerations Across NoSQL Systems

Never apply one formula blindly across engines because **partitioning and sharding semantics differ**.

### 24.1. MongoDB

In a MongoDB sharded cluster:
- Collections use a shard key/routing, distributing chunks/ranges across shards per version mechanics.
- Compound/hashed/ranged keys shape targeted queries, data distribution, and hotspot risk.
- A bare `tenantId` shard key may fail for mega-tenants.
- Changing shard keys/resharding requires reviewing unique indexes, migrations, transaction semantics, and `operationId`.
- A tenant-wide query may target a subset of shards/ranges depending on key and query shape, not automatically one shard.

Designs often pair `tenantId` with a dispersal component. Never assume **all documents of one tenant stay on one shard** when using compound keys and chunk splits.

Measure:
- Per-shard bytes/QPS.
- Hot chunks/ranges.
- Query targeting/`explain`.
- Index effectiveness.
- Migration/rebalance load.
- Transaction p99 and retry/abort rates.

### 24.2. DynamoDB

In DynamoDB:
- The table's partition key largely governs data distribution.
- An overly hot partition key value can hit workload/service bottlenecks.
- Sort keys enable range queries **within a partition-key value**, without splitting one logical key into multiple values.
- Application write sharding can use synthetic bucket suffixes.
- GSIs have their own keys and load distribution; a hot GSI partition key can also bottleneck.
- Managed adaptive capacity helps in some cases, yet never assume an infinitely scalable single hot key or strict atomic item.
- Conditional `UpdateItem`/`TransactWriteItems` and idempotency windows are separate concerns, unsolved by random key suffixes.

An example logical key:

~~~~text
PK = TENANT#T-BIG#BUCKET#07
SK = ORDER#2026-11-14T09:00:00Z#O-901
~~~~

Tenant-wide queries must know the bucket list or use appropriate read models/indexes.

### 24.3. Cassandra

In Cassandra:
- The partition key hashes to a token determining placement.
- Clustering columns order records **within a partition**, without spreading a hot partition across multiple tokens.
- One giant `tenantId` partition creates read/write/tombstone pressure.
- A common pattern is partition key `(tenantId, timeBucket, hashBucket)` with clustering `(eventTime, eventId)`.
- Multiple denormalized tables serving query-first access patterns may be needed for user/room/status views.
- Consistency levels and LWT/conditional semantics differ from general multi-partition ACID transactions.

Measure partition sizes, SSTables/tombstones, compaction/repair load, per-node skew, and read p99.

### 24.4. HBase

In HBase:
- Row keys sort within region ranges; sequential keys create tail hotspots.
- Salt/hash prefixes and pre-splitting help spread writes.
- An unsalted `tenantId` prefix can concentrate data onto specific regions.
- Splitting a tenant via prefix+bucket can break scan locality; design read/query strategies accordingly.
- WALs, RegionServers, region transitions, and HDFS/cross-cluster replication affect operational isolation.

A separate tenant can use table/namespace/cluster policies, yet **namespaces alone do not provide dedicated CPU/IO**.

### 24.5. Redis Cluster

Redis Cluster distributes keys across hash slots. Hash tags force keys into the same slot for co-located operations:

~~~~text
order:{T-BIG}:O-901
stock:{T-BIG}:SKU-9
~~~~

Yet if every key shares `{T-BIG}`, the big tenant packs onto one slot/node.

Using bucketed tags:

~~~~text
order:{T-BIG#07}:O-901
~~~~

spreads across slots, yet keys in different buckets **do not share a slot** for cluster multi-key atomic scripts/transactions. Verify invariants and consistency before changing tags.

Redis key prefixes also do not partition memory eviction budgets per tenant.

### 24.6. OpenSearch/Elasticsearch

Custom routing by tenant cuts shard fan-out for small tenants, yet an elephant tenant can overheat or bloat one search shard. Some versions/features offer partitioned routing or index designs; check your product's contract.

Options:
- Tiered or grouped routing/indices.
- Dedicated indices for elephant tenants where justified.
- Shard sizing and replica counts.
- Query/indexing backpressure.
- Separating analytical queries from interactive search.
- Refresh/merge/backfill budgets.

**Do not default to one dedicated index per tenant across hundreds of thousands of tenants**: shard/metadata/cluster-state overhead can become massive.

## 25. Reference Architecture: Shared Cells and Elephant Routing

A multi-layered architecture:

~~~~mermaid
flowchart TD
    CLIENT["Clients"] --> EDGE["API gateway + auth"]
    EDGE --> Q["Tenant quota / admission"]
    Q --> ROUTER["Placement router"]
    ROUTER --> CAT["Routing catalog"]
    ROUTER --> SMALL["Shared cells: many small tenants"]
    ROUTER --> BIG["Dedicated / bucketed big-tenant cell"]
    SMALL --> O1["Outbox / CDC"]
    BIG --> O2["Outbox / CDC"]
    O1 --> READ["Read projections"]
    O2 --> READ
    ROUTER --> STATUS["Operation status / reconciliation"]
~~~~

Principles:
- Use **authenticated `tenantId`** to fetch policy.
- Enforce **quotas/admission** before requests consume expensive resources.
- Route by **placement and `routingVersion`**.
- Source data maintains **a single authority or explicit multi-region contract**.
- Transactions/conditional guards preserve invariants.
- Outbox/CDC builds read models with separate freshness SLOs.
- `operationId` stays stable across retries and migrations.
- Shared services enforce **bulkheads and budgets**.
- Monitoring separates per-cell/per-tier and top heavy tenants.

### 25.1. The Control Plane Must Not Be a Global Single Point of Failure

If every request hits the routing catalog over the network:
- Catalog slowness slows every tenant.
- Catalog outages fail every request.
- Migrating BIG can spike metadata traffic.

Use:
- Cached catalog entries with suitable versions/TTLs.
- Push invalidations/change notifications.
- Preloaded route maps for cells.
- Fail-safe handling for stale ownership.
- Replicated, recoverable control planes.
- Explicit redirects from old cells when mappings change.

**Caching routes for availability must pair with data-plane fencing**, or stale caches can write to the old authority.

### 25.2. Handling a Cell Outage

If BIG's `CELL-17` fails:
- Never trip a global circuit breaker blocking SMALL tenants.
- Routers cap retries to `CELL-17`.
- BIG's jobs queue/reject per contract.
- SMALL cells keep serving normally.
- Alerts/reports accurately identify the affected tenant and blast radius.
- BIG's recovery may consume shared network; enforce repair/backfill budgets.

If a shared cell holding 10,000 tenants fails, blast radius is larger. Size **cells** for operational manageability and SLOs, not purely for utilization.

## 26. Fault Injection to Verify Blast Radius

You cannot prove isolation by benchmarking a single tenant or only on a healthy cluster.

### 26.1. Scenario Matrix

| Incident | Test-environment injection | What to observe |
| --- | --- | --- |
| Elephant write burst | BIG jumps 10x write QPS | SMALL p99 and errors stay within budget |
| Heavy read scan | BIG runs long queries | Query limiters, CPU/IO, SMALL cache hit rate |
| Single hot partition | Funnel writes into one key | Distinguish key-level vs. node-level bottlenecks |
| Heavy deletes/TTL | BIG deletes large volumes | Compaction backlog and lingering tail impact |
| Index rebuild | Pause/rebuild BIG projection | Does not stall other tenants' interactive queries |
| Cache churn | BIG scans millions of keys | SMALL hit rate and source read spikes |
| Pool exhaustion | BIG holds many long queries | Bulkheads cap concurrency |
| Shared queue flood | BIG enqueues hundreds of thousands of jobs | SMALL wait time/fairness |
| Tenant promotion | Migrate BIG shared → dedicated | Zero duplicates/gaps, SMALL p99 improves |
| Stale router | Keep instance on old `routingVersion` | Old authority fences/redirects |
| Lost write ACK | Commit then drop response | Same `operationId` creates no duplicate effect |
| Cell failure | Kill BIG cell | SMALL cells keep meeting contract |
| Network partition | Isolate BIG cell from catalog/source | Never pretend commit without authority |
| CDC lag | Pause CDC for 15 minutes | Projection staleness alerts, checkout stays safe |
| Replica recovery | Bootstrap BIG cell from snapshot | ACKed writes and retention preserved |
| Noisy observability | Turn on excessive per-tenant labels | Monitoring does not OOM |

### 26.2. Measure More Than Whether BIG Succeeds

An isolation benchmark needs **control tenants**:
- SMALL-A in the same shared cell.
- SMALL-B in a different cell.
- MEDIUM-C with a comparable workload.
- BIG tenant generating load.

Record:
- p50/p95/p99 and error/timeout rates per group.
- Shard QPS/CPU/IO/network.
- Queue wait and admission rejections.
- Cache hit/miss ratios.
- Compaction/repair backlogs.
- Index/search freshness.
- Business invariant violations.
- Recovery latency after BIG stops bursting.

The goal is measuring **collateral impact**, not just BIG's peak throughput.

### 26.3. Measure Baseline and Delta

Illustrative example:

| Metric | Before burst | During burst without isolation | During burst with guardrails |
| --- | ---: | ---: | ---: |
| SMALL p99 read | 70 ms | 2,100 ms | 110 ms |
| SMALL timeout rate | 0.1% | 8.0% | 0.4% |
| BIG accepted writes/s | 8,000 | 30,000 offered, heavy timeouts | 12,000 accepted, rest throttled |
| Shard max/avg load | 1.4x | 6.8x | 2.1x |
| Oldest shared queue age | 0.2 s | 45 s | 1.3 s |

**All numbers are illustrative.** Throttling BIG can be a **deliberate outcome to protect SLOs**; return clear error codes/retry hints and never claim rejected requests committed.

### 26.4. Verify Correctness When Retrying Throttled Requests

A request receiving 429/503 prior to execution can retry per contract. A request timing out **after sending a write to the DB** may have an UNKNOWN outcome.

Distinguish:
- **Rejected before execution**.
- **Condition failed**.
- **Accepted but queued**.
- **Committed**.
- **Timeout/UNKNOWN**.

Never apply one blind retry strategy across all five states—especially for increments, debits, or booking creation.

## 27. Runbook When a Large Tenant Slows Other Tenants

### Step 1 — Determine Blast Radius

- Which tenants/tiers/cells are impacted?
- Which APIs: reads, writes, reports, imports, or search?
- When did p99, timeouts, and queue waits climb?
- Did one tenant/workload change abruptly?
- Are tenants in other cells healthy?

### Step 2 — Find the Bottlenecked Shared Resource

- Shard/node CPU, disk IO, compaction?
- A single hot partition key?
- Router fan-out/merge memory?
- Connection pool/thread pool?
- Cache churn?
- Shared job queue?
- Auth/control plane/metadata service?
- Cross-region network/replication?

### Step 3 — Protect Remaining Tenants Immediately

Depending on contract:
- Cap concurrent BIG queries.
- Throttle write/read bursts at the edge.
- Pause/throttle batch imports, backups, and reports.
- Prioritize interactive requests.
- Separate connection pools/worker lanes.
- Dampen retry storms.
- Use per-cell circuit breakers instead of global ones.

**Never kill a committed transaction and report business failure if the outcome is UNKNOWN.** When shedding load, separate requests before vs. after reaching storage.

### Step 4 — Structural Remedies

- If one key is hot: consider bucketing/salting or redesigning aggregates.
- If a physical shard is hot with small keys: rebalance/adjust placement.
- If a tenant scans heavily: add query projections and isolate jobs.
- If dedication is needed: promote the tenant to a dedicated cell.
- If background compaction I/O dominates: tune budgets, retention, and capacity.
- If index/GSI hotspots occur: change access paths or index keys.
- If shared gateways bottleneck: add edge bulkheads and quotas.

### Step 5 — Verified Migration

- Snapshot + CDC checkpoints.
- Ownership epochs/fencing.
- Operation ledgers/unique guards.
- Auth and residency parity.
- Verify data/checksums/invariants.
- Gradual cutover/cache warmup.
- Rollback/forward-fix decision.
- Monitor old and new cells simultaneously.

### Step 6 — Close the Incident

- How many tenants were impacted and for how long?
- Were correctness or security violated?
- Was BIG throttled per contract?
- Did queues/compaction backlogs return to normal?
- Is headroom sufficient for peaks and recovery?
- Were per-tenant SLOs, tracing, and load tests added?

## 28. Common Misconceptions Leading to Incidents

1. **"A tenant with many rows is a noisy neighbor."** Not necessarily; measure the actual contended resource.
2. **"`tenantId` has high cardinality so writes are even."** An elephant tenant can dominate traffic.
3. **"Hashing `tenantId` splits one tenant's load."** One `tenantId` still maps to one logical key.
4. **"Adding nodes always splits a hot key."** Not if atomic/partition boundaries cannot be decomposed.
5. **"Adding buckets makes every query faster."** Tenant-wide queries can fan out more.
6. **"Time bucketing eliminates current write hotspots."** The current time window still receives all writes.
7. **"Picking a random bucket per retry is fine."** It can create duplicate effects.
8. **"Changing 16 → 32 buckets is just a config edit."** Requires versioned routing and migration.
9. **"A dedicated shard eliminates noisy neighbors."** APIs, caches, workers, and networks may still be shared.
10. **"A separate namespace means dedicated compute."** Not necessarily.
11. **"Tenant cache prefixes guarantee memory isolation."** A shared eviction pool still suffers churn.
12. **"QPS rate limits are enough for heavy queries."** You also need scanned bytes, CPU, and in-flight caps.
13. **"One JVM's semaphore is a system-wide quota."** Multiple instances multiply the global limit.
14. **"Putting all jobs in one FIFO queue is fair."** Large bursts block small tenants.
15. **"A global circuit breaker is safest."** It can spread an outage from one cell to everyone.
16. **"Increasing cache size always stops slowdowns."** Continuous scans still churn caches.
17. **"Once a tenant is isolated, quotas aren't needed."** Dedicated cells still have finite capacity and shared dependencies.
18. **"One physical shard per tenant makes multi-item transactions atomic."** Scope depends on the engine.
19. **"Multiple buckets automatically keep global inventory non-negative."** You need conditionals/transactions/escrow.
20. **"GSIs/read projections reflect source commits immediately."** Eventual lag exists.
21. **"Missing record in the new cell means the old write never committed."** CDC may simply be lagging.
22. **"Dual-writing two clusters is a transaction."** Partial failures cause divergence.
23. **"Router cache TTL is fencing."** Stale workers can outlive TTL after cutover.
24. **"Copying business rows is enough."** Ledgers, tombstones, outboxes, versions, and metadata matter too.
25. **"Equal row counts prove migration correctness."** Check versions/consistency/invariants.
26. **"Rollback is just pointing routing back to the old cell."** New writes in the new cell can be lost.
27. **"Putting `tenantId` in routing keys prevents data leaks."** Authorization must be enforced separately.
28. **"`homeRegion` in the catalog guarantees residency."** Backups/logs/replicas must also comply.
29. **"Dedicated indexes for every tenant are ideal."** Shard/metadata overhead can explode.
30. **"Measuring system-wide p99 is enough."** Small tenants get drowned out by large ones.
31. **"Attaching `tenantId` to every metric label is great."** It can explode monitoring cardinality.
32. **"Throttling is an error to avoid at all costs."** It can be a deliberate contractual isolation safeguard.
33. **"Timeout means the database did not execute."** Commit ACKs can be lost.
34. **"Auto-rebalancing always cures hotspots."** Check granularity, split speed, and live load.
35. **"One uniform benchmark suffices for placement decisions."** Real workloads have skew, bursts, and recovery.
36. **"Stopping tenant BIG ends impact immediately."** Compaction/repair/index backlogs linger.

## 29. Practice Exercise: Isolating an Elephant Tenant in SaaS

An order management platform using Java 21 and NoSQL has:
- 50,000 tenants, 200 million orders.
- **40,000 reads/s** and **25,000 writes/s** during normal hours.
- Tenant BIG accounts for **30% of writes**, only 3% of reads, and 45% of hot data bytes.
- 12 logical shards, each replicated per engine contract.
- Shared gateway/API workers, shared DB connection pools, and shared Redis cache.
- Tenant BIG runs a 2-hour import job daily.
- Small tenants require read p99 under 150 ms; BIG has a separate write SLO.
- Source stores `Order` and `OperationResult`, while search/read models update asynchronously.
- Order placement transactions must preserve inventory invariants and prevent duplicates by `operationId`.
- Options include splitting BIG into 16 buckets or moving to a dedicated cell.

### Part A — Identify the Problem

Suppose 30% of 25,000 writes/s come from BIG:

\[
25,000\times0.30=7,500\text{ writes/s}
\]

1. If `key=tenantId`, why can 7,500 writes/s pile onto a single logical partition?
2. If total cluster CPU is only 55%, why can p99 of co-located tenants still breach SLO?
3. Which metrics distinguish **hot key, hot physical shard, cache churn, and connection pool exhaustion**?

### Part B — Sizing Buckets

Suppose benchmarks give one logical partition a sustainable limit of 3,000 writes/s and you require 30% headroom.

Target capacity:

\[
3,000\times0.70=2,100\text{ writes/s}
\]

Ideal minimum bucket count:

\[
\lceil7,500/2,100\rceil=4
\]

Explain why **4 is only a theoretical lower bound**, why 8 or 16 buckets might be tested in benchmarks, and why too many buckets increase tenant-wide list/search costs.

### Part C — Choose an Approach

Compare:
1. Plain `tenantId`.
2. `(tenantId, hash(orderId)%16)`.
3. Dedicated physical shard.
4. Dedicated cell/cluster.
5. Source keyed by `orderId` with tenant/time read projections.

Build a table comparing write distribution, read fan-out, transaction locality, query latency, migration cost, operational isolation, and expected blast radius.

### Part D — Design Per-Tenant Admission

Tenant BIG launches a 30,000 writes/s import for 10 minutes, yet the service wants to admit only 10,000 writes/s with explicit burst allowance.

Design:
- Token bucket rate/capacity.
- Concurrency cap.
- Queue deadline and max backlog.
- Priority between checkout and import.
- Semantic differences between 429/503/202 responses.
- Preserving `operationId` across retries without duplicate effects.

### Part E — Migrating BIG to a Dedicated Cell

Describe the state machine:

~~~~text
ACTIVE_A
-> PREPARE_B
-> SNAPSHOT_COPY
-> CDC_CATCHUP
-> VERIFY
-> FENCE_A
-> CUTOVER_B
-> ACTIVE_B
-> RETIRE_A
~~~~

For each step, specify:
- Current source of truth.
- `routingVersion`/ownership epoch.
- CDC checkpoint.
- Abort/rollback criteria.
- Handling old workers/stale caches.
- Data besides `Order` that must migrate.
- Metrics required before advancing.

### Part F — Query Paths After Bucketing

If tenant BIG has 16 buckets:
- Compute how many buckets must be queried to list the 20 newest orders for the tenant without a secondary index.
- Design a top-k merge and stable cursor.
- Propose `BookingsByUser`/`OrdersByStatus`/`RevenueDaily` projections.
- State freshness SLOs and why checkout cannot trust stale projections.

### Part G — Java and Deterministic Routing

Write a helper deriving a bucket from `stableOrderId` with `routingVersion`. Explain:
- Retries with the same `operationId` after ACK loss.
- A service using `routingVersion=11` after the system cut over to 12.
- Scaling from 16 → 32 buckets.
- How stale writers are fenced.
- Risks if the idempotency ledger has not caught up.

### Part H — Data Isolation and Cost

Tenant BIG gets a dedicated cluster in another region. Check:
- Authorization and tenant-scoped queries.
- Encryption and migration credentials.
- Replicas/backups/logs/CDC residency compliance.
- Cost allocation across storage, write I/O, indexes, backups, and network.
- Old-data retirement plan and audit retention.
- Why `tenantId` in keys does not guarantee security isolation.

### Part I — Fault Injection

Design at least eight tests:
1. BIG bursts 10x traffic.
2. BIG runs a full-tenant scan.
3. BIG causes cache churn.
4. Worker queue flooded by BIG.
5. Compaction/index backlog after import.
6. Tenant promotion mid-writes.
7. Stale router keeps using old mapping.
8. ACK lost after commit.
9. CELL-B dies after cutover.
10. BIG runs reports during SMALL checkout peak.

For each test, define **small-tenant SLO, blast-radius target, source of truth, invariants, and pass/fail criteria**.

### Solution Direction

A sound design keeps **most tenants in shared cells** with quotas/admission and fair scheduling, while BIG is **bucketed or promoted to a dedicated cell** when justified by evidence. Authoritative inventory/order stores preserve **unique/conditional guards and operation ledgers**; user/status/time read projections may be eventual. Routers version placement, old cells are fenced on cutover, and migrations use snapshot+CDC+verification. Every API/cache/worker/background lane enforces resource budgets to contain noisy neighbors. Observability splits per-cell, per-tier, and top elephant tenants, measuring **affected tenants and recovery time**.

## 30. Checklist Before Deploying Tenant Isolation to Production

1. **Is `tenantId` authenticated rather than trusted from client headers?**
2. **Are storage/read/write/concurrency elephants distinguished?**
3. **Do per-key and per-shard QPS/bytes/IO metrics exist?**
4. **Is p99 tracked by tier/cell and control tenants?**
5. **Can the logical hot key actually split under the engine?**
6. **Is the bucket key deterministic and idempotent across retries?**
7. **Are bucket count, hash, and routing version kept stable?**
8. **Do tenant-wide queries have clear fan-out/cursor budgets?**
9. **Are read projections/indexes present for conflicting access patterns?**
10. **Is the source of truth separated from eventual indexes/caches?**
11. **Do transactions/invariants still hold across buckets?**
12. **Are double charges/orders prevented when commit ACKs drop?**
13. **Are per-tenant admission, concurrency, and query cost limits enforced?**
14. **Are worker fairness, queue caps, and retry budgets in place?**
15. **Do caches have quotas/admission or dedicated policies for elephants?**
16. **Are connection pools/thread pools bulkheaded by workload class?**
17. **Do background repair/compaction/index/backup tasks have capacity budgets?**
18. **Does dedicating a tenant genuinely shrink end-to-end blast radius?**
19. **Does the routing catalog have replication/caching and ownership fencing?**
20. **Does migration have gap-free snapshot+CDC checkpoints?**
21. **Are operation ledgers, outboxes, tombstones, and indexes verified?**
22. **Is there a rollback/forward-fix plan after B accepts writes?**
23. **Do auth/encryption/residency match parity in the new cell?**
24. **Are tenant counts observable without exploding metric cardinality?**
25. **Is there a runbook when one tenant slows others down?**
26. **Does fault injection cover bursts, cache churn, cutover, and cell failure?**
27. **Does cost/showback evaluate dedicated vs. shared efficiency?**
28. **Does hysteresis prevent constant promote/demote flapping?**
29. **Is headroom reserved for peaks, failover, repair, and cache warmup?**
30. **Is isolation verified by SLOs and correctness, not CPU alone?**

**Conclusion:** Isolating large tenants in NoSQL is a challenge of **both data routing and resource governance**, not merely changing shard keys or adding nodes. An elephant tenant may require **hash/time buckets, dedicated shards/cells, or read projections**, while limiting cross-tenant impact also demands **admission control, per-tenant quotas, fair scheduling, connection/cache bulkheads, maintenance budgets, and per-tenant SLOs**. Migrations must preserve **a single write authority, `routingVersion`/fencing, `operationId`/idempotency, gap-free CDC data, and transactional invariants**. Choose isolation tiers from **real skew and p99 data**, verify against **bursts, crashes, cutovers, and recovery**, and always measure **how many other tenants are affected**—not just how fast the large tenant runs.

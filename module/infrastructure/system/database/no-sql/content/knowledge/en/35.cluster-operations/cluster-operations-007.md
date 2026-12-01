# Setting Per-Tenant Query Limits, Concurrency Limits, and Resource Quotas

## 1. The Problem: One Tenant Can Slow Down the Entire Cluster Without Touching Anyone Else's Data

A SaaS platform hosts 300 businesses sharing one NoSQL cluster. Each business is a **tenant**. A Java API serves order lookups, report exports, and inventory updates.

During normal hours:

```text
Tenant A:      80 requests/s, mostly point lookups
Tenant B:     120 requests/s, many small updates
Tenant C:      30 requests/s, summary reports
Other tenants: 1,500 requests/s
```

Suddenly, Tenant C launches 50 full-year reports simultaneously. Each report scans millions of documents, hits multiple shards, consumes heavy RAM for sorting, and holds connections open for long stretches. One data node hits 100% CPU; Tenant A's `GET /orders/{id}` p99 climbs from 40 ms to 2 seconds.

There is zero cross-tenant data access bug: C is only reading C's own records. Yet this is the **noisy-neighbor problem**—one tenant monopolizes shared resources, causing other tenants to miss their SLOs.

The fix is never as simple as "add a cache" or "scale up the whole cluster." You must govern several dimensions together:

- How many requests may a tenant submit within a time window?
- How many operations may run concurrently and wait in queues?
- How much data and time may each query scan, return, or run?
- How much CPU, I/O, throughput, memory, connections, and cost may a tenant consume?
- When the cluster is overloaded, who gets priority, who waits, and who gets rejected?
- How do you measure **fairness**, not just aggregate throughput?

This lesson—**Database No SQL → Cluster Operations → Setting Per-Tenant Query Limits, Concurrency Limits, and Resource Quotas**—builds the solution from policy design through Java implementation, product configuration, testing, and operations.

---

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **rate limits**, **concurrency limits**, **queue limits**, **query timeouts**, and **resource quotas**.
2. Build limit policies anchored on authenticated tenants and service tiers.
3. Understand token buckets, fixed/sliding windows, weighted admission, and fair queueing.
4. Design **bulkheads** isolated by tenant, task class, and backend resource.
5. Enforce limits on record counts, page counts, scan bounds, returned bytes, execution time, and total query cost.
6. Separate enforcement across the HTTP gateway, Java worker pools, NoSQL client, and database server.
7. Protect `Query`, aggregation, scan, bulk-write, export, CDC, and background-job paths alike.
8. Handle deadlines, cancellation, retries, throttle errors, and unknown write outcomes properly.
9. Design controls for MongoDB, Cassandra, DynamoDB, Redis, and Elasticsearch/OpenSearch without assuming every product provides native per-tenant quotas.
10. Evaluate trade-offs among fairness, throughput, latency, cost, and data correctness.
11. Test with hot tenants, skewed distributions, node failures, backfills, and backups.
12. Build dashboards, runbooks, and controlled quota-adjustment workflows.

## 3. Three Boundaries to Preserve: Security, Performance, and Cost

A multi-tenant system requires at least three forms of isolation:

| Boundary | Question | Common controls |
| --- | --- | --- |
| **Security** | Can Tenant A read or mutate Tenant B's data? | Tenant-scoped keys, AuthZ, least privilege |
| **Performance** | Does Tenant A's load push Tenant B's p99 past SLO? | Rate/concurrency budgets, fairness, bulkheads |
| **Cost** | Who pays for scans, exports, indexes, and storage? | Metering, quotas, chargeback, tier policies |

Proper authorization **does not guarantee** resource fairness. Conversely, a solid rate limiter does not guarantee queries carry a tenant predicate. You must maintain all three boundaries.

### 3.1. Tenant Context Must Come from a Trusted Source

Example request:

```http
GET /reports?tenantId=tenant-big
Authorization: Bearer token-of-tenant-small
```

Never take an unverified `tenantId` from the URL to pick a larger quota. Enforce:

```text
Verified subject/session
  -> Validate membership and active tenant
  -> Resolve plan/tier and policy revision
  -> Apply tenant ID to authorization and quota
  -> Create a scoped query
```

A user belonging to multiple tenants still gets the quota of the **verified active tenant**.

## 4. Distinguishing Limiting Mechanisms

| Mechanism | What does it cap? | What does it protect? | What does it miss on its own? |
| --- | --- | --- | --- |
| Rate limit | Requests / tokens / time | Request rate bursts | 1 query holding resources for 1 hour |
| Concurrency limit | In-flight operations | Pool, worker, and backend saturation | Total daily calls |
| Queue limit | Waiters and wait budget | Memory leaks and infinite waits | Overly expensive CPU queries |
| Query timeout | Execution / wait duration | Runaway queries | Bursts of thousands of short queries |
| Result limit | Returned items / bytes | Network and serialization | Huge scans before the limit |
| Scan/cost limit | Data read or estimated resource cost | Expensive queries | Hot partitions if estimator errs |
| Storage quota | Tenant storage footprint | Cost and disk pressure | Peak read/write QPS |
| Per-tenant reserved share | Minimum serving capacity | Fairness | Waste if static and non-work-conserving |
| Global admission | Total cluster load | Overall system safety | One tenant hogging everything without local caps |
| Background-job budget | Backfills, exports, indexes, repairs | Protects foreground traffic | Unbounded foreground traffic |

**A sound operational policy combines multiple mechanisms**, never relying on just one.

## 5. Thinking in Resource Budgets

Every logical operation consumes a resource vector:

\[
\mathbf{c} =
(c_{\text{request}},
c_{\text{CPU}},
c_{\text{read}},
c_{\text{write}},
c_{\text{memory}},
c_{\text{network}},
c_{\text{duration}})
\]

Example:

```text
GET order by PK:
  1 operation
  low read cost
  small response

Export 100,000 orders:
  1 HTTP request
  very high read + network + memory/streaming cost
```

Counting only HTTP requests prices both operations at "1 request" even though their true cost is orders of magnitude apart.

### 5.1. From Request Quotas to Cost-Aware Quotas

A tiered policy might assign:

```text
1 point read          = 1 credit
1 bounded range page  = 3 credits
1 aggregation report  = 20 credits
1 export task         = 100 credits + byte metering
```

These weights are **illustrative only**. Calibrate them against measured metrics and per-query-shape risk. Never equate 20 credits to 20 DynamoDB RCUs or 20 ms of CPU without verified calibration.

### 5.2. Never Treat Estimates as Exact Proof

Actual cost shifts with selectivity, indexes, partition sizes, and cache warmth. Combine **pre-admission estimation** with **post-execution actual metering**, plus hard caps to abort queries that vastly overshoot estimates.

## 6. Rate Limits Govern Arrival Rate, Not Concurrent In-Flight Work

Suppose Tenant A is allowed:

```text
100 requests/second
```

If each request takes 10 seconds, 100 RPS still produces roughly 1,000 in-flight operations at steady state under typical arrivals.

By Little's Law in steady state:

\[
L \approx \lambda W
\]

Where:

- \(\lambda\): average throughput.
- \(W\): average end-to-end latency.
- \(L\): average concurrent in-flight operations.

**Capping RPS does not bound safe concurrency** when request duration stretches or queueing builds.

### 6.1. Combined Example

```text
tenant A:
  rate <= 100 requests/s
  concurrency <= 20 in-flight queries
  max queue wait <= 50 ms
  max page size <= 100 items
  max read deadline <= 2 seconds
```

Pick real numbers only after measuring backend capacity and SLOs.

## 7. Fixed Windows: Easy to Implement, Prone to Boundary Bursts

With a quota of 100 requests/minute:

```text
12:00:00–12:00:59 -> 100 requests allowed
12:01:00–12:01:59 -> quota resets
```

A client can send 100 requests at 12:00:59 and 100 requests at 12:01:00—delivering **200 requests in 2 seconds across the boundary**.

### 7.1. Never Advertise Fixed Windows as "100 Requests in Any 60 Seconds"

That is a stronger guarantee. Fixed calendar windows do not cap arbitrary sliding 60-second intervals at 100 requests.

### 7.2. Pros and Cons

- Easy to count and manage.
- Can use atomic counters with TTL.
- Suffers boundary bursts.
- Requires defining clock anchoring and failover behavior.
- Does not bound concurrent long-running queries.

## 8. Sliding Windows

Sliding windows track requests over a **rolling time interval** ending at "now," dampening fixed-window boundary bursts.

Implementation choices:

- Sliding logs store timestamps—more accurate, yet heavier on memory and CPU.
- Sliding counters approximate using weighted sub-buckets.
- Smaller sub-buckets improve precision when high resolution is needed.

### 8.1. State Storage Cost

Writing a timestamp entry to Redis on every request across millions of tenants can turn the limiter itself into a bottleneck. Pick data structures and cleanup suited to your workload.

### 8.2. No Absolute Guarantees Across Every Failure Mode

Distributed replicas, clock skew, network partitions, and retries can cause oversubscription or fail-closed blocks depending on implementation. Document accuracy bounds explicitly.

## 9. Token Buckets: Allowing Bounded Bursts

A token bucket defines:

- **Capacity \(B\):** maximum accumulated tokens.
- **Refill rate \(r\):** tokens added per second.
- **Operation cost \(c\):** tokens consumed per call.

Conceptual rule:

\[
T_{\text{new}} =
\min(B,T_{\text{old}}+r\Delta t)
\]

Admit an operation when \(T_{\text{new}}\ge c\), then subtract \(c\).

### 9.1. Example

```text
Capacity B = 200 credits
Refill r  = 50 credits/s

Initial state: 200
A burst of 150 point reads: allowed if each read=1
Remaining state: 50
After 2 idle seconds: refills to 150
```

Token buckets permit bursts up to \(B\) while keeping long-term averages near \(r\), assuming accurate clocks and atomic updates.

### 9.2. Beware Operations Costing More Than Bucket Capacity

If an export costs 300 credits while bucket capacity is 200, it can **never be admitted** unless you provide a reservation workflow or a dedicated bucket. Define explicit policies for large operations rather than silently making them free.

## 10. Leaky Buckets and Execution Pacing

A leaky-bucket-style scheduler dispatches tasks from a queue at a roughly steady pace, smoothing bursts before they hit the backend.

```text
Incoming bursts -> bounded queue -> controlled dispatch rate -> DB
```

However, if the queue is unbounded, one tenant can pile up millions of waiting tasks, exhausting RAM and inflating latency. Enforce:

```text
max queue length
max queue wait
request deadline
cancellation handling
per-tenant queue allowance
```

### 10.1. Rate Limiter Before or After the Queue?

- Admit before queueing: avoids invalid backlogs; fails fast.
- Queue before limiting: risks queue bloat.
- A fair-queue scheduler can hold tasks by policy, yet still needs admission and hard caps.

Clearly define whether "accepted" means **execution started** or **queued for later execution**.

## 11. Concurrent In-Flight Limits: Controlling Saturation

A tenant might be capped at 8 concurrent backend queries:

```text
Tenant A: 8 active DB calls
Tenant B: 8 active DB calls
Tenant C: 8 active DB calls
Global:   100 active DB calls across service
```

Track concurrency across **multiple layers**:

- Active HTTP requests.
- Executor workers.
- Database client pool checkouts.
- Commands actively in flight at the driver.
- Queries still running on the server even after client timeout.

### 11.1. Never Confuse HTTP Concurrency with DB Concurrency

One HTTP request can fan out to 20 shard queries. Even with HTTP concurrency at 10, DB concurrency can be vastly higher.

### 11.2. Criteria for Choosing Limits

Balance:

- Query mix and cost.
- Backend CPU, I/O, and network.
- SLOs and timeouts.
- Queue size.
- Replica and partition placement.
- SDK max connections / in-flight caps.
- Headroom during single-node loss.

## 12. Global Bulkheads and Per-Tenant Bulkheads Must Coexist

With only a global semaphore of 100 slots:

```text
Tenant A arrives first: 100 active requests
Tenant B arrives next:    0 slots
```

The global pool stays within 100, yet **Tenant B starves**.

With only a per-tenant cap of 20 across 100 tenants:

```text
100 tenants × 20 = 2,000 potential queries
```

which still overloads the database.

Better model:

```text
Per-tenant concurrency cap
         AND
Global concurrency cap
         AND
Per-operation/source capacity cap
```

### 12.1. Two Allocation Styles

- **Hard partitions:** fixed slots per tenant; easy isolation, yet wastes idle capacity.
- **Shared pool with fair admission:** idle tenants yield spare capacity within bounds, requiring min/max shares and anti-starvation rules.

Choose based on tenant count, tiers, and SLOs.

## 13. Java: Per-Tenant and Service-Wide Bulkheads

Java pattern using `Semaphore` and registered tenants:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

public final class QueryAdmissionGate {
    private final Semaphore global;
    private final Map<String, Semaphore> tenantSlots;

    public QueryAdmissionGate(
            int globalMax,
            Map<String, Integer> tenantLimits) {
        if (globalMax <= 0) {
            throw new IllegalArgumentException("globalMax");
        }

        this.global = new Semaphore(globalMax, true);

        Map<String, Semaphore> local = new HashMap<>();

        tenantLimits.forEach((tenantId, max) -> {
            if (max == null || max <= 0) {
                throw new IllegalArgumentException("tenant max");
            }
            local.put(tenantId, new Semaphore(max, true));
        });

        this.tenantSlots = Map.copyOf(local);
    }

    public <T> T execute(
            TenantContext context,
            Callable<T> databaseWork) throws Exception {

        Semaphore tenant = tenantSlots.get(context.tenantId());
        if (tenant == null) {
            throw new SecurityException("Unknown tenant");
        }

        if (!tenant.tryAcquire()) {
            throw new TenantBusyException();
        }

        boolean acquiredGlobal = false;
        try {
            acquiredGlobal = global.tryAcquire();
            if (!acquiredGlobal) {
                throw new SharedCapacityBusyException();
            }
            return databaseWork.call();
        } finally {
            if (acquiredGlobal) {
                global.release();
            }
            tenant.release();
        }
    }

    public static final class TenantBusyException
            extends RuntimeException {}

    public static final class SharedCapacityBusyException
            extends RuntimeException {}
}
```

`TenantContext` must come from a trusted authentication layer. This example assumes a record/context exposing a verified `tenantId()`.

### 13.1. What Does It Protect?

- No tenant exceeds its registered concurrent calls **within one JVM**.
- Total concurrent `databaseWork` in the JVM never exceeds the global cap.
- Zero unbounded waiting queue in this example (fails fast).
- `finally` releases permits even when an operation throws.

### 13.2. What Does It Not Guarantee?

- Does not enforce a **cluster-wide** quota across 20 Java instances.
- Does not guarantee arrival-order fairness across all tenants.
- Does not limit CPU, bytes, or scan volume of a single call.
- Does not cancel server-side queries after HTTP timeout.
- Does not auto-update quotas when a tenant upgrades plans.
- Does not scale to millions of tenant IDs without map lifecycle management or a tenant registry.

### 13.3. A Fair Semaphore Is Not a Multi-Tenant Fair Scheduler

`fair=true` applies Java thread-queue fairness only to threads **waiting on that semaphore**. Since this code uses nonblocking `tryAcquire()`, it provides no cross-tenant scheduling fairness. For weighted fairness, use a scheduler with per-tenant queues and work-selection policies.

## 14. Distinguishing Timeouts, Deadlines, and Queue Waits

An API with an 800 ms total budget:

```text
Ingress/authz:              50 ms
Admission/queue wait:       60 ms
DB client pool wait:        40 ms
Network + server execution: 500 ms
Serialization:              40 ms
Safety margin:             110 ms
```

Setting only a 800 ms server query timeout lets total request latency run far past 800 ms across the other stages.

### 14.1. End-to-End Deadlines

Propagate a **deadline** timestamp; each layer uses remaining time:

```text
remaining = deadline - monotonic_now
```

If `remaining` drops below the minimum time required, reject early instead of queueing useless work.

### 14.2. Timeouts Do Not Automatically Kill Server Work

When an HTTP client disconnects, the NoSQL engine may keep executing the query or write. Use explicit cancellation/kill APIs where supported, backed by hard server limits.

### 14.3. Write Timeouts Can Have Unknown Outcomes

If the server commits a write and the ACK is lost, a timeout does not prove failure. Never retry with a fresh idempotency key; use stable operation IDs, conditional writes, and authoritative outcome lookups.

## 15. Query Budgets Are More Than `LIMIT 100`

A query:

```text
SELECT-like:
  Scan 10,000,000 records
  Filter status = PAID
  Return first 100
```

can **return 100 records after scanning 10 million** if indexes or partitions do not support the predicate.

Separate these limits:

| Budget | Bounds |
| --- | --- |
| Max returned rows | Response size |
| Max scanned documents/items | Backend work |
| Max shards/partitions touched | Fan-out and routing |
| Max execution duration | Time |
| Max result bytes | Network and serialization |
| Max intermediate group cardinality | Memory and aggregation |
| Max sort/aggregation memory | Spill and heap pressure |
| Max read/write capacity units | Cost and throttling |
| Max pages per logical request | Pagination amplification |
| Max retries and attempts | Amplified workload |

**`LIMIT` is one guardrail, not the total resource budget.**

## 16. Use a Query Catalog Instead of Raw NoSQL DSLs

An API letting clients send arbitrary queries:

```json
{
  "collection": "orders",
  "filter": {"$or": [{"status": "PAID"}, {}]},
  "sort": {"anyField": 1},
  "limit": 1000000
}
```

creates severe risks:

- Injection or tenant-scope bypass.
- Unbounded scans and aggregations.
- Unauthorized data exposure.
- CPU, I/O, and heap spikes.
- Uncontrolled index plans.

### 16.1. Query Templates / Allowlists

A safer API exposes named operations:

```text
orders.getById
orders.listRecentByStatus
orders.listByCustomer
orders.aggregateDailyRevenue
```

Each template specifies:

- Tenant predicate / partition key.
- Allowed filters.
- Allowed sorts.
- Maximum page size.
- Required indexes.
- Maximum duration and cost.
- Required permissions.
- Result projection.
- Rate/concurrency cost weight.

### 16.2. Advanced Search DSLs Need Parsers and Cost Guards

If the product genuinely requires ad-hoc queries, parse into an AST capping depth, operators, and fields; inject tenant scope server-side; inspect plans; and **reject over-budget queries before execution** wherever possible.

Never allow clients to pass raw `$where`, arbitrary scripts, wildcard regexes, or unbounded traversals on public paths by default.

## 17. Pagination to Prevent Huge Queries and Responses

An endpoint:

```http
GET /orders?limit=100000
```

must not return 100,000 items just because a tenant owns many records.

Suggested bounds:

```text
default page size: 50
maximum page size: 200
cursor TTL: 15 minutes
maximum pages per exported interactive session: policy-defined
```

Numbers are illustrative only.

### 17.1. Keyset / Cursor Pagination Instead of Deep `OFFSET`

In MongoDB:

```text
tenantId = trustedTenant
AND (createdAt, _id) < cursor
SORT createdAt DESC, _id DESC
LIMIT 50
```

Requires matching indexes, a stable tie-breaker, tenant/filter scope verification on the cursor, and handling updates between pages. Keyset pagination does not provide a frozen consistent snapshot over mutating data.

### 17.2. Cursors Consume Resources Too

Server-side cursors hold state, snapshots, or connections. Set idle timeouts, batch sizes, lifecycle cleanup, and concurrent cursor caps per tenant where supported.

## 18. Bounding Aggregation and Group Cardinality

A query:

```text
Group by userId + minute + productId
across a year of event logs
```

can generate millions of groups, spiking memory and spilling to disk.

Enforce guards on:

- Allowed grouping dimensions.
- Maximum date range.
- Maximum buckets/groups.
- Pre-aggregation/rollups for heavy reports.
- Execution time and memory bounds.
- Maximum source documents or read bytes.
- Async jobs for large reports.
- Per-tenant concurrent report limits.

### 18.1. `allowDiskUse` Is Not a Free Pass for Memory

Allowing disk spills lets an aggregation finish while pushing heavy load onto disk I/O and slowing down other tenants. Never enable it unbounded as a substitute for query design and cost budgets.

### 18.2. Cross-Shard Queries

Scatter–gather hits multiple shards; one tenant's report can consume cluster-wide resources. Measure shard-key targeting and query shape, not just returned document counts.

## 19. MongoDB: Practical Guardrails

In MongoDB, use:

- `maxTimeMS` for operations that support it.
- `limit` and `batchSize` on cursors.
- Query-shape/index design and `explain` in authorized environments.
- Bounded aggregation pipelines and memory/spill policies.
- Connection pool sizing and wait-queue bounds.
- Shard targeting.
- Business-aligned read preference/concern and write concern.
- Rate/concurrency limits at the application or gateway.

### 19.1. `maxTimeMS` Does Not Replace End-to-End Deadlines

`maxTimeMS` bounds server-side execution time for supported operations, yet **excludes pool wait time, DNS/TLS, retries, and serialization**. Server interruptions occur at check points; never promise sub-millisecond cutoff accuracy.

### 19.2. Java MongoDB Point and List Queries

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.FindIterable;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;

public final class TenantOrderQueries {
    private final MongoCollection<Document> orders;

    public TenantOrderQueries(
            MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public FindIterable<Document> recentOrders(
            String trustedTenantId,
            String status,
            int requestedLimit) {

        int pageSize = Math.min(
            Math.max(requestedLimit, 1), 100);

        return orders.find(and(
                eq("tenantId", trustedTenantId),
                eq("status", status)))
            .sort(descending("createdAt", "_id"))
            .limit(pageSize)
            .batchSize(50)
            .maxTime(500, TimeUnit.MILLISECONDS);
    }
}
```

**This is illustrative code**, not complete AuthZ: the service must verify membership, permissions, and valid `status`; wrappers must manage cursor lifecycles and results per contract.

### 19.3. Never Use Timeouts to "Cure" Missing Indexes

If `maxTimeMS` trips constantly, fix query plans, indexes, scan volumes, shard routing, and workloads. Timeouts only cap blast radius; they never turn a 5-second scan into a 50 ms lookup.

## 20. Multi-Tenant MongoDB: Quotas Do Not Emerge Automatically from `tenantId`

One shared MongoDB collection can hold records for thousands of tenants. Indexing `tenantId` helps targeting, yet **does not cap Tenant A at 200 queries/second**.

Enforcement usually belongs in:

```text
API gateway
Java admission layer
Query service
Dedicated tenant resource deployment
```

paired with source-level query cost observability.

### 20.1. Query Planner and `explain`

`explain`/profiling distinguishes:

```text
COLLSCAN vs IXSCAN
docsExamined vs returned
sort stage / spill
shards targeted
```

Diagnostic queries carry cost and require restricted privileges. Never allow arbitrary users to invoke `explain` on production clusters.

### 20.2. Test Indexes Across Tenant Tiers

A query fast for a tiny tenant can scan millions of rows for a large enterprise tenant. Benchmark with realistic skewed datasets, not tiny sample tenants.

## 21. Cassandra: Partition Budgets and Paging Limits

Cassandra requires table design driven by access patterns and partition keys. Queries hitting a proper partition key are fast, yet **oversized or hot partitions** still drive tail latency.

Guard:

- Partition size and rows per partition via data modeling.
- Mandatory full key predicates in queries.
- Page size.
- Max pages, duration, and bytes per API call.
- Client request timeouts and driver in-flight/pool limits.
- Tenant-aware admission before CQL execution.
- Compaction, tombstone, and repair overhead.
- Required consistency levels.

### 21.1. CQL Paging Is Not a Total Data Cap

Page size sets rows per network page; an application can still iterate across millions of rows. Cap total pages, total bytes, and logical query deadlines.

### 21.2. `LIMIT` Does Not Bound All I/O

Tombstones, wide partitions, and filtering can force far more disk work than the rows returned. Fix schemas and partitioning instead of just raising timeouts.

### 21.3. Role Permissions Differ from Resource Quotas

Cassandra permissions target keyspaces, tables, and resources. A shared-table role does not impose per-tenant RPS/CPU quotas; enforce quotas at the app, proxy, or dedicated topology layer.

## 22. DynamoDB: RCU, WCU, and Token/Credit Budgets

DynamoDB models read/write capacity based on API type, item size, consistency, and capacity mode.

Key concepts:

- **RCU / read request units:** read capacity shaped by item size, consistency, and service semantics.
- **WCU / write request units:** write capacity shaped by item size and service semantics.
- **Provisioned vs on-demand capacity:** distinct scaling and throttling behaviors.
- **Throttling:** requests rejected or delayed past table/partition capacity limits.
- **GSI:** secondary index operations carry their own capacity costs and throttle bounds.

**Never assume every `GetItem` costs exactly one unit**, or that `Scan` is a cheap way to filter by tenant.

### 22.1. Application-Side Cost Quotas

Example:

```text
tenant A:
  5,000 read credits/minute
  1,000 write credits/minute

tenant B:
  50,000 read credits/minute
  10,000 write credits/minute
```

Credits are internal policy units. You can reconcile them against reported `ConsumedCapacity`, handling reporting latency, missing fields, and retries. Never treat these numbers as official AWS RCU/WCU figures.

## 23. DynamoDB: `Limit`, `Query`, `Scan`, and Filters

In DynamoDB, `Query` should target an explicit partition key. `FilterExpression` runs *after* items are read under the key condition, so **returning few items does not mean low read capacity cost**.

Each `Query` evaluates up to service page limits and returns `LastEvaluatedKey` when more data exists. The Java API should enforce:

- Target partition key tied to the verified tenant.
- Max page size and max page count.
- Total read credit budget.
- Deadlines and retry budgets.
- Minimal attribute projections.
- Appropriate table/index permissions.

### 23.1. Per-Tenant Quotas Do Not Automatically Equal Account-Wide Capacity

Native DynamoDB throttling operates at table, index, and partition levels. A shared multi-tenant table does not give each tenant an isolated budget. The Java service must perform **per-tenant accounting and admission** for product-tier quotas.

### 23.2. Hot Partitions

One tenant can concentrate traffic onto one partition key. Raising table-wide capacity may not clear a hot-partition ceiling. Key distribution, query models, batching, and client backoff often matter more.

## 24. IAM `LeadingKeys` and Capacity Limits Are Two Separate Problems

IAM policies can use `dynamodb:LeadingKeys` to constrain accessible partition keys depending on operation and schema.

This addresses **security scoping**—not per-tenant CPU or throughput scheduling.

Moreover, IAM conditions may not cover every `Scan`, GSI, multi-key, or admin operation identically; verify policies against actual APIs and key schemas.

**Never relax IAM to fix throttling, and never rely on throttling to enforce authorization.**

## 25. Redis: Separating Memory Quotas, ACLs, and Workload Limiters

Redis commonly serves as:

1. A cache or read model.
2. A shared counter store for rate limiting.
3. A queue or session store.
4. A primary store with explicit durability policies.

Redis limits such as `maxmemory`, eviction, and client connections usually apply at the instance or cluster level—**not per tenant** when tenants share a namespace and user.

### 25.1. ACLs Are Security, Not Quotas

Redis ACLs restrict commands and key patterns. A user restricted to `GET tenant:A:*` can still fire massive `GET` floods unless the application enforces rate limits.

### 25.2. Watch Heavy Commands and Scripts

Multi-key scans or long-running Lua scripts block Redis responsiveness. Never expose raw Redis commands or arbitrary scripts to tenants through public APIs.

### 25.3. Redis `SCAN` Is Not "Free"

`SCAN` iterates incrementally with `COUNT` as a hint, yet repeatedly scanning the whole keyspace still burns CPU and network. Bound total iterations, duration, and tenant key namespaces.

## 26. Redis Lua: Example Atomic Fixed-Window Limiter

This example **caps operations per tenant within a window anchored on the first request**—it is not distributed concurrency control.

```lua
-- KEYS[1] = scoped quota key from trusted tenant
-- ARGV[1] = max allowed operations
-- ARGV[2] = window duration (milliseconds)
local limit = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])

if not limit or limit < 1 or not windowMs or windowMs < 1 then
    return redis.error_reply("invalid limiter arguments")
end

local count = tonumber(redis.call("GET", KEYS[1]) or "0")

if count >= limit then
    return 0
end

local newCount = redis.call("INCR", KEYS[1])

if newCount == 1 then
    redis.call("PEXPIRE", KEYS[1], windowMs)
end

return 1
```

### 26.1. Advantages

- Check and increment execute atomically inside one Lua script on the Redis node owning the key.
- State auto-expires via TTL.
- Multiple Java service instances share one quota through the same key.
- Simple logic to demonstrate and test.

### 26.2. Limitations

- Anchored fixed windows do not bound arbitrary sliding intervals.
- Async Redis failover/replication can lose recent counter increments depending on deployment.
- Cache outages require explicit fail-open vs fail-closed decisions.
- An admitted operation can still run for a long time; this does not bound concurrency.
- The limiter itself takes load and can become a hot key.
- Quota keys must derive from trusted tenant identities, never raw request tenant IDs or limits.
- Redis Cluster multi-key extensions must respect hash-slot rules.

An absolutely exact limiter across arbitrary network partitions cannot be inferred from one small Lua snippet alone.

## 27. Multi-Instance Rate Limiting: Where Is Cluster-Wide Accounting Needed?

Suppose the quota is:

```text
Tenant A = 100 req/s service-wide
```

With 10 Java instances, if each enforces a local 100 req/s cap, Tenant A can reach roughly **1,000 req/s** across balanced traffic.

Options:

- **Centralized/distributed limiter** for cluster-wide quotas.
- **Hierarchical quotas:** global shared budget plus local safety caps.
- **Sharded quota counters** with aggregation/estimation, accepting bounded overshoot.
- **Gateway limiter** at a controlled ingress layer.
- **Batched lease/credit allocation** to instances to avoid a central hot key.

### 27.1. Consistency vs Availability Trade-Off

When the quota store is unreachable:

- Fail-closed protects the backend while rejecting legitimate traffic.
- Fail-open preserves availability while permitting bursts past quota.
- Local emergency limits mitigate overload without guaranteeing strict global caps.

Pick policies by operation class: public reads, ultra-expensive queries, and admin writes have very different needs.

## 28. Distributed Concurrency Is Not Just a Counter with a TTL

A naive design:

```text
INCR inFlight
if inFlight > limit: reject
decrement when done
```

breaks when:

- A process crashes before `DECR`.
- Retries double-count.
- The lease TTL expires while the query is still running.
- Slow Worker A keeps querying the DB while Worker B claims a fresh slot.
- A network partition splits views of active slot counts.
- Reading then incrementing in two non-atomic steps races.

### 28.1. Viable Patterns

- Per-instance hard caps paired with backend connection limits.
- Distributed leases with owner tokens, renewal/expiry, and cleanup.
- Fencing/version mechanisms if leases protect side effects.
- Centralized schedulers with bounded work queues.
- Explicitly tolerating bounded oversubscription where the workload allows.

Never claim "hard cap of 50 concurrent cluster-wide, strictly never 51" unless your algorithm and failure model mathematically guarantee it.

## 29. Fairness: Equal Splits Are Not Always Fair

A tenant paying for a higher tier expects proportionally more capacity.

Example weights:

```text
Free:       weight 1
Business:   weight 3
Enterprise: weight 8
```

Use weighted fair queueing, deficit round robin, or similar schedulers to allocate capacity when backlogs form.

### 29.1. Three Goals to Balance

- **Isolation:** Tenant A cannot starve Tenant B.
- **Work conservation:** when B is idle, A can borrow spare capacity within bounds.
- **Tier commitments:** higher-tier contracts receive matching priority/budgets.

### 29.2. Weighted Fairness Does Not Mean Equal Query Cost

If one export holds 8 slots for minutes while 8 point reads take 5 ms, scheduling by request count alone is deeply unfair. Use cost weights, job classes, or preemption/cooperative yielding where supported.

## 30. Workload Classes and Priority Queues

A multi-tenant NoSQL SaaS typically has distinct traffic classes:

```text
P0: authorization / order-critical checks
P1: interactive reads
P2: normal interactive writes
P3: reports/exports
P4: backfills/reindexes/background maintenance
```

These are example classes; real priorities must reflect business criticality and correctness.

### 30.1. Separate Budgets

```text
interactive-read pool: 100 max concurrent
critical-write pool:   40 max concurrent
background-report:      5 max concurrent
```

Never dump every class into one unbounded executor and shared DB pool budget.

### 30.2. Priority Inversion

If heavy reports already grabbed all DB connections before a critical write arrives, labeling `P0` in a Java queue **cannot reclaim** slots already held on the DB. Enforce hard reserved capacity and admission at the proper layer.

### 30.3. Starvation

If `P0` traffic never stops, `P3` reports can starve forever. Add deadlines, aging, reserved maintenance windows, or minimum guaranteed shares so background tasks still finish without breaking SLOs.

## 31. Adjusting Rate Limits When Capacity Drops Due to Node Loss

A healthy 4-node cluster loses one node. Keeping all tenant quotas unchanged can push the remaining three nodes into overload.

An adaptive admission controller can scale down the global budget:

```text
Normal mode:
  Global read capacity budget = 100%

Degraded one-node-down mode:
  Global admitted work budget = 70%
  Background jobs temporarily limited further
```

Percentages are illustrative only—never extrapolate linearly from node counts alone.

### 31.1. Avoid Overly Twitchy Feedback

Adjusting quotas every second from instantaneous CPU creates oscillation. Add smoothing, hysteresis, minimum hold times, safety floors, and operator overrides.

### 31.2. Never Silently Lower Consistency

When capacity shrinks, never downgrade read/write quorum or skip inventory checks just to squeeze in more requests. Keep correctness contracts intact and shed excess load cleanly via admission control.

## 32. Concurrency Limits When Tenant Counts Are Huge

Allocating a dedicated semaphore, queue, histogram, and thread pool for **every tenant ever seen** causes unbounded memory growth.

Practical approaches:

- Maintain active state only for currently active tenants.
- Expire/evict idle entries with a concurrency-safe lifecycle.
- Use bounded state registries or hashed buckets where approximation fits.
- Reserve dedicated state for top/enterprise tiers.
- Partition tenant scheduler state across instances.
- Cap active tenant entries and per-tenant pending requests.
- Never evict state while operations are still in flight.

### 32.1. Eviction Races

If Tenant A's semaphore is evicted while requests remain in flight and a fresh semaphore is created, total concurrency exceeds the limit. Tie eviction to reference counts, idle checks, or an atomic lifecycle protocol.

### 32.2. Limiter Hot Keys

One massive tenant can bottleneck a single Redis quota key. Capacity-test quota infrastructure too, and shard keys or allocate batched leases where needed.

## 33. Budgeting Multi-Layer Operations

A single report request may hit:

```text
GET report
  -> Redis cache
  -> MongoDB read
  -> Elasticsearch search
  -> Object storage export
```

Allowing 100 requests independently at each layer lets one logical request stress multiple backends concurrently.

Consider **resource-specific budgets**:

```text
Tenant A:
  sourceReadCredits
  searchCostCredits
  exportConcurrentJobs
  objectStorageBytesPerDay
  outboundBandwidth
```

A single global credit bucket is too coarse: 10,000 cheap Redis `GET`s are nothing like 10,000 MongoDB aggregations.

### 33.1. Do Not Double-Count Arbitrarily

If one logical operation hits MongoDB twice due to a retry, metering sees:

- Logical request count = 1.
- Backend attempts = 2.
- Actual source work = 2 attempts.

Billing and quota policies must state explicitly whether they track **user intents** or **actual resource consumption**. Never overload one metric for both reliability and billing if semantics clash.

## 34. Hedging, Fan-Out, and Retries Amplify Backend Load

One API request can fire 10 parallel subqueries:

```text
1 logical HTTP request
    -> 10 shard/search subrequests
```

Retrying the whole request twice produces:

```text
up to 20+ backend attempts
```

An HTTP-entry limiter alone cannot bound **backend amplification**.

### 34.1. Bounded Retry Budgets

- Cap max attempts.
- Use exponential backoff + jitter.
- Respect remaining request deadlines.
- Retry only retryable error classes.
- Apply admission control to retry traffic.
- Track attempts per logical operation.
- Never retry non-idempotent writes on unknown outcomes.

### 34.2. Hedged Reads

Hedging trims tail latency by sending backup reads, yet **multiplies backend load**. Enable only for safe read paths under strict budgets—never as a default band-aid for an overloaded DB.

## 35. When Requests Are Rejected: `429`, `503`, `504`, and `Retry-After`

At the HTTP boundary:

| Situation | Typical response | Notes |
| --- | --- | --- |
| Exceeded tenant quota per policy | `429 Too Many Requests` | May include `Retry-After` |
| Overall service overloaded/unavailable | `503 Service Unavailable` | Advise backoff |
| Upstream exceeded deadline | `504 Gateway Timeout` or contract error | Does not prove write failed |
| Caller lacks permissions | `403 Forbidden` or opaque `404` | Never mask AuthZ behind quota errors |
| Unauthenticated | `401 Unauthorized` | Per HTTP auth contract |
| Job queued for async execution | `202 Accepted` | Return job ID, status, and retention |

**No single status map fits every deployment.** Gateways, gRPC, and SDKs use their own error mappings.

### 35.1. `Retry-After` Is Not an Absolute Guarantee

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

Clients should add backoff and jitter; the server may still be overloaded 2 seconds later. Prevent all clients from retrying in lockstep at that exact timestamp.

### 35.2. Never Leak Internal Secrets in Quota Responses

An API may return `remaining` per contract, yet should never leak global cluster capacity, other tenants' usage, or internal queue topology unnecessarily.

## 36. Admission Decision Pipeline

```mermaid
flowchart TD
    A["HTTP request"] --> B["AuthN + trusted tenant + role"]
    B --> C{"Action permitted?"}
    C -->|No| X["Deny"]
    C -->|Yes| D["Resolve query template + cost estimate"]
    D --> E{"Tenant rate/credit budget?"}
    E -->|No| L["429 / request rejected"]
    E -->|Yes| F{"Per-tenant concurrency?"}
    F -->|No| L
    F -->|Yes| G{"Global/source capacity?"}
    G -->|No| O["503 / bounded queue"]
    G -->|Yes| H["Run bounded NoSQL operation"]
    H --> I["Measure actual work, outcome, release budget"]
    I --> J["Response or async job status"]
```

Exact stage ordering varies by architecture, yet every step needs:

- Tenant scope.
- Quota owner.
- Policy revision.
- Timeout/deadline.
- Resource release/cleanup.
- Metrics and auditing.

### 36.1. Never Charge Unauthenticated Requests to a Real Tenant

Rate-limit unauthenticated traffic at ingress, IP, or global levels—never let unauthenticated callers pass someone else's `tenantId` to drain that tenant's quota.

## 37. Async Exports: Turning Massive Queries into Budgeted Jobs

Exporting 10 million records should never hold an unbounded HTTP request or DB cursor.

Pattern:

```text
POST /exports
  -> AuthZ + tenant-scoped export criteria
  -> estimate cost and reserve job budget
  -> enqueue a bounded job
  -> return 202 + jobId

Worker:
  -> per-tenant job semaphore
  -> bounded pages/bytes
  -> checkpoint and progress
  -> upload file under tenant-scoped storage
  -> mark complete/fail
```

### 37.1. Required Quotas

- Maximum concurrent export jobs.
- Maximum queued exports.
- Maximum date range and query shape.
- Total result bytes per export and per day.
- Source read budget per worker.
- Object storage and network budgets.
- Job deadline and expiry.
- Retention and download authorization.

### 37.2. Never Buffer Massive Result Sets in RAM

Stream in bounded chunks with backpressure, capping in-flight pages and serializer buffers. Since full-table streaming still taxes the source, enforce read budgets and sound query plans.

### 37.3. Job IDs Must Be Tenant-Scoped

Tenant A must never view or download Tenant B's export by guessing a job ID. Enforce both AuthZ and quotas on `GET /exports/{jobId}`.

## 38. Backfills, Reindexes, and Migrations Are Tenant Workloads Too

A migration running under admin credentials can bypass API rate limits and scan the entire source.

Operational rules require:

- Data-movement rate caps (bytes/s).
- Max batch size and max active workers.
- Per-tenant scheduling.
- Checkpoints and resumability.
- Idempotent writes and version guards.
- Protection against hot partitions.
- A kill switch.
- Lower priority than critical foreground traffic.
- Monitoring replication lag, compaction, and backup schedules.

### 38.1. Never Strip All Limits from Internal Jobs

Admin jobs need distinct quotas—never "unlimited by default." Define an explicit **maintenance budget** that throttles down immediately if the cluster degrades.

## 39. Backups, Compaction, Repair, and Shared Resources

NoSQL clusters run background tasks not tied to any single tenant:

- Snapshots and backups.
- LSM compaction.
- Shard relocation and rebalancing.
- Index rebuilds and segment merges.
- Replica catch-up and repair.
- TTL/tombstone cleanup.
- CDC log retention.
- Security re-encryption.

All contend for CPU, disk, network, and memory with tenant APIs.

### 39.1. Tenant Limits Alone Do Not Protect the Cluster

If backups consume 60% of disk bandwidth, global query budgets must adapt to **remaining capacity**; tenant rate limits alone cannot stop a backup from spiking p99.

### 39.2. Resource Reservation

Reserve headroom for:

```text
failover/re-replication
backup maintenance
peak writes
CDC backlog drain
GC/compaction variability
```

Never benchmark solely on an idle cluster and treat that number as safe production capacity.

## 40. Elasticsearch / OpenSearch: Limiting Search by Query Cost

Distributed search engines commonly expose:

- Search query timeouts and coordinator controls.
- Max result window for deep pagination.
- `search_after` / Point-in-Time (PIT) for deep scrolling.
- Index-level and shard-level query constraints.
- Request circuit breakers, memory limits, and thread pools.
- Aggregation bucket limits.
- Product/version-specific workload management, task cancellation, and resource controls.

### 40.1. Dangerous Query Patterns

```text
Wildcards on high-cardinality fields
Broad regular expressions
Aggregations with massive bucket counts
Sorts lacking matching fields/indexes
Queries fanning out across thousands of shards
Vector nearest-neighbor searches lacking tenant filters
Deep pagination via huge from + size
```

### 40.2. Enforce Policy at the Application Layer

A tenant search request:

```json
{
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenantId": "T-A"}},
        {"term": {"status": "PAID"}}
      ]
    }
  },
  "size": 50
}
```

Even with `size=50`, heavy aggregations or vector searches can still consume massive resources. Enforce allowlists, max time/range/buckets, and per-tenant search credits.

### 40.3. Timeouts and Partial Results

Search timeouts or early termination can return **partial results** depending on API and config. Check shard/task status against the business contract—never treat truncated reports as full success.

## 41. Measuring Query Cost: Estimated vs Actual

A query catalog model:

| Template | Estimated cost | Permitted mode |
| --- | ---: | --- |
| `orders.byId` | 1 | Interactive |
| `orders.recent` | 3 | Interactive |
| `orders.byCustomer` | 5 | Interactive |
| `orders.dailySummary` | 20 | Bounded interactive |
| `orders.fullYearExport` | 200+ | Async only |
| Raw arbitrary scan | Undefined | Reject |

After execution, record:

```text
recordsExamined
recordsReturned
bytesRead
bytesReturned
duration
shardsVisited
backendAttempts
RU/RCU/WCU (if exposed by service)
spills / throttling
```

### 41.1. Calibrate Weights Against Actual Cost

As a tenant's dataset grows, a report originally weighted at `cost=20` may become far heavier. Track rolling cost estimates and enforce hard caps.

### 41.2. Avoid Overreacting to One Outlier

A single GC pause during one report should not permanently slash a tenant's quota. Tune from cost percentiles and business contracts.

## 42. Memory Limits and Backpressure in Java

If a report returns 500 MB of JSON, naive code might:

```text
Load all results into List
Serialize to one giant String
Buffer all bytes before response
```

spiking heap/GC and hurting every tenant sharing that JVM.

### 42.1. Alternatives

- Cursor/streaming with bounded buffers.
- Max page/result bytes.
- Bounded executor queues.
- Reactive backpressure where supported and implemented end-to-end.
- Output cancellation and cleanup.
- Spooling to object storage under quotas where needed.
- Capping total concurrent streaming responses.

### 42.2. Backpressure Must Reach the Source

If a downstream consumer slows while the upstream worker keeps fetching indefinitely, queues just pile up in memory. Flow control must slow or pause source cursors.

### 42.3. Java Heap Quotas Are Not Strictly Isolated Per Tenant

One JVM shares heap, thread pools, and GC. Where hard resource isolation is mandatory, separate tenant tiers into dedicated processes, containers, or clusters; in-process counters enforce application-level policies only.

## 43. Connection Pools and Backend Partitioning: Finite Resources

A Java service often shares one connection pool to NoSQL.

If:

```text
Pool capacity = 100 connections
Tenant A holds 100 connections
Tenant B arrives -> waits until timeout
```

that is another noisy-neighbor failure mode.

Controls:

- Per-tenant in-flight caps before pool checkout.
- Max pool wait time aligned with request deadlines.
- Bounded driver request queues.
- Fair/prioritized shared pools or separate pools by criticality.
- Capped fan-out and batch concurrency.
- Per-node and per-region monitoring.

### 43.1. Separate Pools Do Not Equal Database Fairness

Two isolated client pools can still hammer the exact same shard/partition at 100% CPU. Pair pool isolation with source-level capacity budgets and, where necessary, physical topology isolation.

## 44. Retries and Quotas: Count Logical Requests or Each Attempt?

When the database throttles:

```text
Logical request: 1
Attempt 1: throttled
Attempt 2: throttled
Attempt 3: success
```

If the limiter deducts only one HTTP token while the backend executes three attempts, the service can overrun backend capacity.

### 44.1. Two Accounting Layers

- **Business quota:** one user intent may count as one operation per contract.
- **Resource-protection quota:** retry attempts still consume CPU, network, and DB capacity and must be bounded.

Separate metrics:

```text
logical_requests_total
backend_attempts_total
```

Never conflate the two.

### 44.2. Backoff Within Remaining Deadline

A 5-second retry delay is pointless when only 200 ms of API deadline remain. Check remaining deadline before retrying, and avoid retry storms during node failover.

### 44.3. Never Unfairly Penalize Tenants for System Outages

If a DB outage drives service retries up, billing the tenant extra may violate contracts. Keep resource protection active while keeping commercial metering fair and transparent.

## 45. Monitoring: Multi-Dimensional Dashboards

Minimum dashboard panels:

```text
A. User-visible success/error/timeout and p50/p95/p99
B. Offered/sent/completed throughput
C. Total DB in-flight / connection pool pending
D. Tenant rate-limit accepted/rejected by tier
E. Query-cost credits estimated and actual
F. Per-class queue length and oldest pending age
G. Backend per-node/shard CPU/IO/network/GC
H. Scan/aggregation spill, rows examined/returned
I. Retry/throttle/unknown-write outcomes
J. Top resource-consuming tenants (secure, bounded view)
K. Node failure/rebalance/backup markers
L. Quota configuration and policy rollout versions
```

### 45.1. Never Put Raw `tenantId` in Prometheus Labels for Every Tenant

With millions of tenants:

```text
query_latency{tenantId="..."}
```

explodes time-series cardinality. Use:

- Bounded labels: `tenant_tier`, `workload_class`, `region`, `operation`, `outcome`.
- Access-controlled, bounded Top-N diagnostics.
- A dedicated auditable per-tenant metering ledger for billing/troubleshooting.
- Sampled traces with protected identity references.

### 45.2. Even Successfully Throttled Tenants Need Monitoring

A rising tenant rejection rate may mean the tenant outgrew its plan—or a misconfigured policy is breaking normal traffic. Track quota depletion, user impact, and support tickets together.

## 46. Fairness Must Be Measured Through Other Tenants' SLOs

A healthy global p99 can mask a small tenant starving while one large tenant dominates traffic.

Measure:

- Good-event SLO per tier.
- Worst-affected tenant across an authorized monitored cohort.
- Queue wait distributions.
- Rejection/timeout ratios by tier and workload class.
- Achieved throughput vs offered load and entitlement.
- Cost per completed operation.
- Recovery time after a heavy-tenant burst.

### 46.1. Jain's Fairness Index

A reference metric for allocated throughput fairness:

\[
J=\frac{(\sum_{i=1}^{n}x_i)^2}
{n\sum_{i=1}^{n}x_i^2}
\]

where \(x_i\ge0\) is allocation **normalized by entitlement or demand** across tiers. When all \(x_i\) are equal, \(J=1\); severe skew drives \(J\) lower.

**Never rely on Jain's index alone:** tenants have unequal demand, and forcing equal shares onto idle tenants produces "fairness" that wastes capacity. Pair it with SLOs and work conservation.

## 47. Quotas Must Align with Service Contracts, Not Just Engineering Estimates

Sample policy tiers:

| Tier | Read rate | Burst | Concurrent reports | Storage | Max export |
| --- | --- | --- | --- | --- | --- |
| Starter | Low | Small | 1 | Per plan | Small async |
| Business | Medium | Moderate | 3 | Per plan | Larger async |
| Enterprise | Per contract | Per SLA | Capacity-aligned | Per contract | Dedicated/priority |

This table illustrates tier structure only; no product-specific numbers are implied.

### 47.1. Soft Limits and Hard Limits

- **Soft limit:** warn, pace, or permit brief bursts.
- **Hard limit:** reject further requests/jobs.
- **Grace period:** controlled transition after plan upgrades/renewals.
- **Emergency override:** audited, time-bounded (TTL), and approved.

### 47.2. Never Sell Unlimited Quota Upgrades Without Real Capacity

Upgrades must match **real backend capacity**. If the backend sustains 5,000 RU/s, selling 50,000 RU/s of aggregate quotas without an explicit oversubscription policy and capacity plan breaks SLOs.

## 48. Adjusting Quotas as Tenants Grow

A new tenant starts with 100 orders and grows to 50 million six months later. The query template stayed constant, yet scan cost may jump dramatically.

Track:

```text
tenant data size / record count (within authorized metering)
hot key distribution
query plan shifts
source cost per operation
long-running job backlogs
p99 and quota rejections
```

### 48.1. Periodic Reviews

- Recalibrate per-query cost weights.
- Upgrade indexes or read models.
- Refine partitioning.
- Consider dedicated resources for massive tenants.
- Update entitlements per contract.
- Load-test before rolling out large quota increases.

### 48.2. Never Raise Quotas to Hide Bad Query Design

If an unindexed query consumes 500× more resources than a point lookup, raising the tenant's quota just shifts the bottleneck onto the entire cluster. Fix the access pattern first.

## 49. Multi-Region Quotas and Failover

A tenant sends traffic to Regions A and B. If each region independently allows 100 RPS, combined normal traffic reaches 200 RPS.

Decide:

- Is the quota **global** or **per-region**?
- If global, how do limiters sync within acceptable latency and cost?
- During a network partition, do you prioritize availability or strict global caps?
- During regional failover, does the tenant temporarily get double burst?
- Are quota policy versions rolled out consistently across regions?

### 49.1. Strict Global Caps Have a Cost

Enforcing a tight global cap requires distributed coordination, which adds latency or lowers availability when the coordinator is unreachable.

### 49.2. Emergency Failover Budgets

A policy can grant temporary failover headroom in the standby region with TTL, auditing, and capacity guards. Never assume two regions sum quotas accurately using independent local counters alone.

## 50. Protecting Quota Config from Spoofing

If a client sends:

```http
X-Tenant-Tier: enterprise
X-Quota-Limit: 1000000
```

and the service trusts those headers, all limits are bypassed.

### 50.1. Policy Sources

Load quotas from:

- Verified tenant accounts/plans.
- Server-side policy registries.
- Signed/versioned controlled configuration.
- Approved admin overrides with TTL and audit trails.

### 50.2. Deny by Default for Unknown Tenants

An unauthenticated tenant must never default to "unlimited." Define strict admission rules for invalid/unknown contexts; never auto-provision privileged policies.

### 50.3. Prevent Cross-Tenant Quota Exhaustion

Never let User A drain User B's budget by passing B's tenant ID. Derive limiter keys strictly from trusted context, and run authorization before quota checks.

## 51. Workload Testing: One Hot Tenant and Many Normal Tenants

A benchmark mix:

```text
100 tenants
  95 tenants: 20 RPS, point reads
   4 tenants: 100 RPS, mixed operations
   1 tenant: 3,000 RPS, 20% heavy reports
```

Measure with and without admission guards:

- p99 of the 95 normal tenants.
- HTTP error and rejection rates.
- Total source QPS.
- Max shard CPU and I/O.
- Queue wait times.
- Backend attempts.
- Query cost distribution.
- Post-burst recovery time.

### 51.1. Passing Is More Than Just Protecting the Cluster

If the limiter rejects *every* request from the hot tenant, the cluster stays healthy yet that tenant's contract is violated. Separate **over-quota traffic** from **within-entitlement traffic**.

### 51.2. Test Identical Keys Across Multiple Tenants

IDs may collide across tenants; verify quota keys, cache keys, and metric scopes stay isolated while AuthZ blocks cross-tenant reads.

## 52. Step-Load Tests and Finding the Saturation Point

Ramp offered load:

```text
500 -> 1,000 -> 2,000 -> 3,000 -> 4,000 RPS
```

At every step, record:

```text
target arrivals
actual sent
completed success
rejected due to tenant quota
rejected due to global capacity
timeouts and unknown outcomes
p50/p95/p99
source in-flight and throttles
```

### 52.1. Do Not Look Only at Successful Throughput

If the system completes 3,000 RPS while queues grow continuously, that is not sustainable steady-state capacity.

### 52.2. Isolate Load-Generator Saturation

If the generator sends only 2,000 RPS when targeting 4,000, never claim the system handled 4,000. Watch dropped iterations, scheduling stalls, and generator CPU/network.

## 53. Tail Latency Testing and Coordinated Omission

When the backend stalls for 2 seconds, a closed-loop generator waiting for responses before sending the next request slows down during the stall, hiding true open-loop tail latency.

When production arrivals behave open-loop, use a load generator with **scheduled arrival rates** and compare offered vs achieved load alongside queue waits.

### 53.1. Quantiles Are Not the Only Metric

Track:

```text
p50/p95/p99
count > SLO threshold
timeout/error rate
rejections
queue length and max wait
oldest active query age
```

Great p99 on successful requests while 20% of traffic is rejected still violates availability SLOs.

## 54. Testing Quota-Store Disconnection

Redis or the distributed limiter becomes unreachable:

```text
API -> quota store timeout
```

Test behaviors:

- Fail-open on all requests: does the backend overload?
- Fail-closed: does it cause a total service outage?
- Local fallback limiters: how much can global quotas overshoot?
- Redis reconnection: does a hot-key retry storm hit?
- State reset: do tenants receive unexpected fresh bursts?
- Delayed policy updates: does a newly upgraded tenant get the wrong quota?

### 54.1. Policies by Workload Class

A heavy report burning thousands of CPU-ms can fail-closed when budgets cannot be verified; critical point reads may fall back to an approved emergency local budget.

There is no one-size-fits-all answer.

## 55. Testing During Node Loss or Rebalancing

When a node drops:

- Remaining capacity shrinks.
- Partition placement and leader/replica routing shift.
- Retries rise.
- Safe backend concurrency drops.
- Replication catch-up consumes I/O once the node returns.

Static quotas tuned for healthy peak load may become unsafe.

### 55.1. Test Scenario

1. Run baseline with hot and cold tenants.
2. Record metrics.
3. Make one node unavailable in an authorized test environment.
4. Maintain offered load.
5. Trigger degraded admission policies per contract.
6. Measure impact across tiers and critical writes.
7. Restore the node.
8. Monitor re-replication, catch-up, and recovery.
9. Reconcile correctness and unknown writes.
10. Restore normal quotas with hysteresis.

**Never run chaos tests in production** without approvals, a kill switch, and strict blast-radius guards.

## 56. Testing Backups and Background Overload

A tenant runs a large export concurrently with a full cluster backup.

Measure:

- Disk IOPS and latency.
- Network egress.
- CPU compression/serialization.
- Search/aggregation spills.
- Replica lag.
- Foreground p99.
- Background job progress.
- Backup validity and RPO.
- Quota rejections and queue waits.

Hitting p99 without backups running does not guarantee SLO compliance during maintenance. Lowering background budgets may be required, without causing backups to miss business RPO/RTO targets.

## 57. Testing Quota Bypasses via Secondary Paths

| Path | Common bypass | What to test |
| --- | --- | --- |
| HTTP GET | Calling multiple endpoints sharing a pool | Consistent quota accounting |
| GraphQL | One HTTP call triggers many nested fetches | Complexity and depth budgets |
| gRPC | Long-lived streaming RPCs | Concurrency, bytes, and duration |
| WebSocket | One socket pushes thousands of messages | Per-message admission |
| Export | 1 POST launches a massive scan | Async job budgets |
| BatchWrite | 1 call bundles hundreds of items | Item and byte credits |
| Search | Query fans out across many shards | Search cost and duration |
| Vector search | Large `topK` / missing tenant filter | Candidate and budget guards |
| CDC consumer | Bypasses the HTTP gateway | Worker quotas |
| Scheduler | Admin identity bypasses all limiters | Maintenance budget |
| Retries | Uncounted retry attempts | Backend attempt budgets |
| Cache MISS | Sudden origin read storm | Single-flight / fallback budgets |

An HTTP gateway rate limit **does not automatically cover** background consumers or workers.

## 58. Incident Runbook: Tenant A Slows Down Tenant B

1. Confirm noisy-neighbor symptoms: B's p99 climbs alongside backend saturation.
2. Classify the hotspot: query shape, shard, pool, CPU/I/O, network, or cache misses.
3. Determine whether Tenant A exceeded its quota or stayed within entitlement.
4. Inspect per-tenant active queries and credits with proper authorization.
5. Check global admission/bulkheads and queue waits.
6. Throttle background or heavy query classes per runbook.
7. Prioritize business-critical traffic without weakening consistency.
8. Avoid banning a whole tenant without policy justification.
9. If a query lacks an index, enforce query guards and fix the access path.
10. Monitor p99 and errors across all tenants post-mitigation.
11. Audit deadlines, cancellations, and unknown writes.
12. Adjust quotas or capacity with auditing and TTL rollbacks.
13. Reproduce the workload in staging and add a regression test.

### 58.1. Never Assume a CPU Spike Is the Root Cause

High CPU can be a symptom of retries or compaction; inspect query plans, pool waits, disk latency, shard placement, and timelines before concluding.

## 59. Incident Runbook: Mass `429` Rejections

1. Identify active policy, tier, and revision.
2. Verify trusted tenant identity (rule out spoofed headers).
3. Compare actual usage against contract entitlement.
4. Separate legitimate bursts, retry storms, and abuse.
5. Inspect token refills, counter TTLs, and limiter windows.
6. If multi-region, inspect global vs regional quotas.
7. Check quota-store health and failovers.
8. Check whether background jobs are eating interactive budgets.
9. If misconfigured, roll back via change control.
10. If legitimate demand grew, consider queueing, async exports, capacity scaling, or plan upgrades.
11. Verify `Retry-After`, SDK backoff, and customer communication.

## 60. Incident Runbook: Queries Keep Exceeding Budgets

1. Verify operations pass through the admission layer.
2. Check bypass paths via schedulers, brokers, admin tools, or internal APIs.
3. Confirm timers measure true end-to-end execution.
4. Check server-side query timeouts and cancellation support.
5. Measure docs/bytes examined vs returned.
6. Inspect query plans, indexes, and partition targeting.
7. Check whether `LIMIT` was mistaken for a scan cap.
8. Check fan-out concurrency and retries.
9. Check memory spills and huge responses.
10. Add query allowlists, cost guards, and hard caps.
11. Test with large tenants, hot keys, and failure modes.
12. Monitor p99, backend saturation, and correctness after fixes.

## 61. Common Anti-Patterns

| Anti-pattern | Why it fails | Better approach |
| --- | --- | --- |
| One shared RPS quota across all tenants | Big tenants starve small ones | Per-tenant rate and concurrency |
| Per-tenant limits only | Combined tenants overload the DB | Add global/source caps |
| Global pool only | Tenant A grabs every slot | Fair admission and bulkheads |
| Assuming low RPS means cheap queries | One full scan is massive | Cost/query-shape budgets |
| Assuming `LIMIT 100` reads at most 100 rows | Engine may scan millions first | Index and scan budgets |
| Tracking only p99 of successes | Hides rejections and timeouts | Good-event SLOs |
| Pod cap of 100 equals cluster cap of 100 | 10 pods yield 1,000 | Distributed/global policies |
| Treating Redis counters as strict global locks across outages | Replication/failover limits | Explicit failure contracts / emergency caps |
| Using a TTL counter as a distributed concurrency lock | Crashes and lease expiry break it | Lease protocols + local caps |
| Deleting semaphores while requests remain in flight | Creates duplicate permits | Safe lifecycle management |
| Assuming `Semaphore(true)` is fair across tenants | Only orders local waiting threads | Weighted schedulers |
| Unbounded per-tenant state allocation | Memory leaks | Active-state lifecycle management |
| Letting client headers dictate tenant tier/quota | Spoofing and quota drain | Trusted server-side identity |
| Treating IAM/ACL as a throughput quota | Security controls only | Resource admission |
| Counting only HTTP calls in quotas | Ignores fan-out, batches, and retries | Cost and attempt accounting |
| Disabling all retries | Hurts transient resilience | Bounded, classified retries |
| Retrying `429` infinitely | Amplifies load | Backoff, jitter, `Retry-After` |
| Raising timeouts to cure slow queries | Holds slots open longer | Fix query plans and admission |
| Dropping tenant filters for faster queries | Cross-tenant data leaks | Proper indexes and partitions |
| Unbounded queues | RAM and latency explode | Bounded queues |
| Limiting only foreground traffic | Backfills and backups overload DB | Maintenance budgets |
| Assuming adding nodes always cures hot keys | Hot partition stays hot | Data modeling and partitioning |
| Hard quotas rejecting within-plan tenants | Violates entitlements and SLOs | Capacity planning and fairness |
| Infinite fail-open when quota store fails | Can crash the backend | Emergency local budgets |
| Putting raw `tenantId` in every metric label | High cardinality and PII risks | Bounded tier labels + ledgers |
| Claiming fairness from one cluster-wide p99 | Hides starved small tenants | Per-tier and worst-tenant checks |
| Billing tenants for system-induced retries | Unfair contract violation | Separate protection from billing |
| Static unversioned configs without rollback | Hard to recover from mistakes | Policy revisions and canaries |
| Optimizing queries by dropping consistency | Breaks data correctness | Preserve invariants |
| Running background jobs `unlimited` as admin | Breaks all SLOs | Dedicated maintenance quotas |

## 62. Pre-Release Checklist for Quota Policies

- [ ] Tenant context and plan verified from a server-side source.
- [ ] AuthZ and tenant predicates enforced on every query.
- [ ] Rate, burst, concurrency, queue, and timeout each have explicit targets.
- [ ] Query catalog restricts allowed filters, sorts, projections, and indexes.
- [ ] Max page size, bytes, and page counts are capped.
- [ ] Scan and aggregation costs are measured and guarded.
- [ ] Global capacity budgets and per-tenant budgets coexist.
- [ ] Critical operations have reserved capacity.
- [ ] Background, export, reindex, and backup jobs have separate budgets.
- [ ] Driver pool waits and backend in-flight counts are monitored.
- [ ] Timeout, deadline, and cancellation behaviors are defined.
- [ ] Retries are bounded and writes are idempotent.
- [ ] Distributed limits have explicit failure/consistency contracts.
- [ ] Quota state does not leak memory as tenant counts grow.
- [ ] Multi-region failover policies are tested.
- [ ] Raw `tenantId`/PII excluded from high-cardinality metrics.
- [ ] Secure per-tenant metering exists for billing and support.
- [ ] `429/503/504`, `Retry-After`, and async `202` semantics are clear.
- [ ] Global capacity and other tenants' data are never leaked.
- [ ] Load tests cover hot tenants, hot keys, and skewed workloads.
- [ ] Offered/sent/completed rates, timeouts, rejections, and p95/p99 are measured.
- [ ] N-1, backup, and rebalance capacity are tested per risk model.
- [ ] Correctness, AuthZ, and data freshness are verified.
- [ ] Policy configs carry versions, owners, approvals, and rollbacks.
- [ ] Dashboards, alerts, runbooks, and emergency controls are ready.

## 63. Practice Exercises

### Exercise 1 — RPS and Concurrency

Tenant A is allowed 100 RPS. Each query takes 5 seconds at steady state.

**Question:** Roughly how many in-flight queries can exist without a concurrency cap?

**Hint:** Near 500 via \(\lambda W\) in steady state.

### Exercise 2 — Global vs Per-Tenant

100 tenants, max 20 in-flight per tenant; global max 100.

**Question:** Why are both limits needed?

**Hint:** Per-tenant prevents monopolization; global prevents aggregate backend overload.

### Exercise 3 — Fixed Windows

Quota is 100 req/min; a client sends 100 at 12:00:59 and 100 at 12:01:00.

**Question:** Why can 200 succeed within 2 seconds?

**Hint:** Reset at fixed-window boundaries.

### Exercise 4 — Token Buckets

Bucket max is 200 tokens, refill 50/s, 40 tokens remain. After 3 idle seconds, how many tokens are available?

**Hint:** \(\min(200,40+50\times3)=190\).

### Exercise 5 — Query Weighting

A GET by ID costs 1 credit; a full-year report costs 100 credits.

**Question:** Should both cost the same "1 request"?

**Hint:** No, if the goal is protecting backend cost.

### Exercise 6 — `LIMIT`

A query returns 10 records after scanning 1 million documents.

**Question:** Did `limit(10)` protect the backend?

**Hint:** No; you need index, scan, and cost guards.

### Exercise 7 — MongoDB `maxTimeMS`

A query has `maxTimeMS=500`, yet the HTTP call takes 2 seconds.

**Question:** Is that contradictory?

**Hint:** No; pool wait, network, retries, and server check timing add to end-to-end latency.

### Exercise 8 — Cassandra Paging

A client with `pageSize=100` fetches 10,000 pages.

**Question:** Was total row work capped at 100?

**Hint:** No; cap total pages, bytes, and query deadlines.

### Exercise 9 — DynamoDB `FilterExpression`

A GSI query reads many items and filters down to 3 results.

**Question:** Do RCUs match just the 3 returned items?

**Hint:** No; post-read filtering does not lower read capacity consumed.

### Exercise 10 — IAM vs Quotas

IAM restricts `LeadingKeys` per tenant.

**Question:** Does that stop a tenant from sending 100,000 QPS?

**Hint:** No; security scoping differs from resource quotas.

### Exercise 11 — Redis ACLs

A Redis user is restricted to `GET tenant:A:*`.

**Question:** Is the user automatically capped at 100 GET/s?

**Hint:** No; you need separate rate limiting and admission control.

### Exercise 12 — Redis Limiter Outage

The quota Redis store becomes unreachable.

**Question:** Should you fail-open without bounds?

**Hint:** Depends on workload/risk; emergency local caps protect the backend.

### Exercise 13 — Ten API Instances

Each instance enforces 50 RPS/tenant locally.

**Question:** How much total RPS can one tenant reach across the cluster?

**Hint:** Roughly up to 500 RPS across balanced traffic without a global cap.

### Exercise 14 — Concurrency Leases

A worker acquires a distributed slot with a 10s TTL, and the query runs for 20s.

**Question:** What is the risk?

**Hint:** The slot expires mid-query, enabling oversubscription.

### Exercise 15 — Fair Semaphores

A `Semaphore` uses `fair=true` with `tryAcquire` and no per-tenant queues.

**Question:** Is that weighted fair scheduling?

**Hint:** No.

### Exercise 16 — Unknown Tenants

A client sends `X-Tenant-Tier: enterprise`.

**Question:** Should the server trust it?

**Hint:** No; resolve tiers from a verified policy registry.

### Exercise 17 — Priority Inversion

Background exports hold all 100 DB connections when a payment write arrives.

**Question:** What design change is needed?

**Hint:** Reserve critical write budgets/bulkheads ahead of the connection pool.

### Exercise 18 — Hard vs Soft Quotas

A tenant slightly exceeds a soft warning without hitting its hard limit.

**Question:** Must it immediately get `429`?

**Hint:** Policy-dependent; soft limits can warn or pace differently.

### Exercise 19 — `429` and `Retry-After`

Clients see `429` with `Retry-After: 2`, and 10,000 clients retry at exactly 2 seconds.

**Question:** What is the risk?

**Hint:** Synchronized retry bursts; add jitter and backoff budgets.

### Exercise 20 — Query Fan-Out

One HTTP request runs 15 shard subqueries.

**Question:** Does deducting one HTTP token bound backend requests?

**Hint:** No; add fan-out and cost budgets.

### Exercise 21 — Multi-Region Quota Overlap

Regions A and B each grant a tenant 100 local RPS.

**Question:** Can combined traffic exceed a 100 RPS global target?

**Hint:** Yes; coordinate policy globally or accept bounded overshoot.

### Exercise 22 — Tenant A Impacts Tenant B

B's p99 jumps 20× while A runs heavy reports.

**Question:** Is watching cluster-wide p99 enough?

**Hint:** No; inspect per-tier/per-tenant diagnostics and backend hotspots.

### Exercise 23 — Hot Partitions

Adding 2 data nodes does not improve p99 while one tenant hammers a hot partition.

**Question:** Why did p99 stay flat?

**Hint:** The logical hotspot remains concentrated; remodel keys and distribution.

### Exercise 24 — Unbounded Queues

Each tenant is capped at 10 active queries, yet 1 million jobs wait in queue.

**Question:** Is the system safe?

**Hint:** No; enforce bounded queues, wait limits, and deadlines.

### Exercise 25 — Async Reports

Large reports are created via `POST /exports`.

**Question:** Which quotas are needed beyond RPS?

**Hint:** Concurrent/queued jobs, read/byte budgets, retention, deadlines, and storage.

### Exercise 26 — Retries

A request is throttled twice and succeeds on the third attempt.

**Question:** What are the business request count and backend attempt count?

**Hint:** One logical request, three attempts.

### Exercise 27 — Policy Scaling

Normal quotas overload the cluster when one data node fails.

**Question:** What should change?

**Hint:** Adaptive global admission / degraded mode with hysteresis, preserving correctness.

### Exercise 28 — Backups

A backup saturates disks and spikes interactive p99.

**Question:** Can tenant rate limiters alone fix this?

**Hint:** No; coordinate maintenance budgets with global headroom.

### Exercise 29 — Metrics

Prometheus attaches a `tenantId` label across two million tenants.

**Question:** What is the risk?

**Hint:** Cardinality explosion; use bounded tags and a separate metering ledger.

### Exercise 30 — Comprehensive Design

A Java SaaS uses a shared MongoDB source, Redis L2, Elasticsearch Search, DynamoDB idempotency ledger, and 1,000 tenants. The top 5 tenants drive 60% of reads; nightly backups and heavy weekend exports run. The cluster must survive one node loss while preserving correctness.

**Requirements:**

1. Define trusted tenant context and tenant-tier policies.
2. Create global/per-tenant rate, concurrency, queue, and query-cost limits.
3. Separate budgets for critical writes, reads, reports, and maintenance.
4. Bound MongoDB scans/aggregations, Search buckets/fan-out, and DynamoDB read credits.
5. Design caches and distributed rate limiters with explicit failure policies.
6. Design retry budgets, deadlines, partial-result handling, and unknown-write handling.
7. Design load tests for hot tenants, multi-region, quota-store outage, backups, and node loss.
8. Define PASS/FAIL criteria for SLOs, fairness, backend cost, error rates, and correctness.
9. Define quota-change workflows with auditing, canaries, and rollbacks.

**Hint:** Layer defenses—never just throw hardware at the problem or weaken consistency. Combine workload-aware cost models, bounded per-tenant admission, global source headroom, secure metering, and negative/failure testing.

## 64. References and Implementation Guidance

When working with real systems, consult documentation for your **exact version, SDK, and deployment mode**:

- MongoDB query operations: https://www.mongodb.com/docs/manual/tutorial/query-documents/
- MongoDB cursor methods: https://www.mongodb.com/docs/manual/reference/method/db.collection.find/
- MongoDB Java Sync Driver: https://www.mongodb.com/docs/drivers/java/sync/current/
- Apache Cassandra documentation: https://cassandra.apache.org/doc/latest/
- DynamoDB read/write capacity mode: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadWriteCapacityMode.html
- DynamoDB Query API: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.html
- DynamoDB IAM fine-grained access: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/specifying-conditions.html
- Redis scripting: https://redis.io/docs/latest/develop/programmability/eval-intro/
- Redis ACL: https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/
- Elasticsearch query DSL: https://www.elastic.co/docs/
- OpenSearch documentation: https://docs.opensearch.org/
- Micrometer metrics: https://docs.micrometer.io/micrometer/reference/
- Prometheus histogram guidance: https://prometheus.io/docs/practices/histograms/
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- OWASP API security: https://owasp.org/API-Security/

Links support further reference. Never assume setting names, server limits, or native quota features match across versions or managed services.

## 65. Conclusion

**Setting per-tenant query, concurrency, and resource limits is a problem of controlling serving capacity and fairness—not just picking one RPS number.** A tenant can overrun the system with one huge scan, a high-cardinality aggregation, thousands of pages, retries, export jobs, or cache misses—even at very low HTTP RPS. A global pool alone lets hot tenants starve others; per-tenant limits alone still let combined tenants overload the cluster.

A solid design combines **trusted tenant identities, rate/credit admission control, per-tenant and global concurrency caps, bounded queues, end-to-end deadlines, query-shape/cost guards, per-workload reserved capacity, and background maintenance limits**. MongoDB, Cassandra, DynamoDB, Redis, and Elasticsearch/OpenSearch provide different building blocks without enforcing native per-tenant quotas over shared data; applications, gateways, and schedulers must supply the missing controls.

Finally, **quotas only prove effective when tested under skew and failure**: one hot tenant, many small tenants, a downed node, active backups, an unreachable Redis limiter, and retry storms. Watch p95/p99 alongside error/rejection rates, achieved throughput, backend cost, per-node resources, and data isolation—while preserving idempotency, consistency, and tenant boundaries. The goal is not rejecting as much traffic as possible, but **giving every tenant contracted service quality, sharing idle capacity responsibly, and protecting the cluster from abnormal bursts without compromising data correctness**.

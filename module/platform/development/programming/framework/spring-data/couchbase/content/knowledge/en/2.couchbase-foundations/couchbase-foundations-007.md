# Asynchronously Updated Indexes and Query Result Freshness in Couchbase

> **Chapter:** Couchbase Foundations  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; applying knowledge of buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to balance performance with consistency requirements.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Explain why a **successful KV document write** does not always mean **SQL++ immediately sees the change via a Global Secondary Index (GSI)**.
2. Describe the path from the Data Service to the Index Service and the roles of the Query Service, vBuckets, mutation streams, and index scans.
3. Distinguish the three query freshness modes: **`not_bounded`**, **`request_plus`**, and **`at_plus` / `consistentWith`**.
4. Use **MutationResult/MutationState** from the Couchbase Java SDK to implement read-your-own-writes for attribute-based queries.
5. Choose **KV reads** over SQL++ when the document ID is already known, avoiding unnecessary index overhead and lag.
6. Analyze the relationship between freshness, index wait cost, GSI design, covering indexes, durability, CAS, and transactions.
7. Apply these concepts in **Spring Data Couchbase** (repositories, templates, or reactive APIs) and design consistency tests, logging, and monitoring.

## 2. Opening Scenario: Write Succeeded, Yet the List Page Misses It

An e-commerce application uses the `commerce.sales.orders` collection. The API writes a new order:

~~~json
{
  "tenantId": "tenant-42",
  "status": "PAID",
  "createdAt": "2026-11-25T02:10:00Z",
  "total": 1490000
}
~~~

The document ID is `order::1001`. Right after `insert` or `save` returns success, the "Paid Orders" page runs:

~~~sql
SELECT META(o).id AS orderId, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-42"
  AND o.status = "PAID";
~~~

Sometimes the newly created order **does not appear in the query results** right away, even though `get("order::1001")` reads the document cleanly. This can be normal behavior in a system with **asynchronously updated indexes**.

Distinguish clearly:

- **KV write acknowledgement:** the Data Service accepted the mutation per operation semantics and requested durability level.
- **Index maintenance:** the Index Service consumes the mutation stream and updates GSIs separately.
- **SQL++ query:** the Query Service may scan an index that has not yet caught up with the recent write, depending on scan consistency.
- **Actual bugs:** wrong keyspace, permissions, filter predicates, missing index, or mapping errors can also omit documents. Never blame every missing result on index lag.

This lesson focuses on **SQL++ query freshness over GSIs**; do not conflate it with document lifetime, write durability, or transaction atomicity.

## 3. Data, Query, and Index Architecture

Couchbase separates responsibilities across services:

| Service | Responsibility | Impact on This Problem |
|---|---|---|
| **Data Service** | Manages documents and ID-based KV operations | Handles `get`, `insert`, `upsert`, `replace`, `remove` |
| **Query Service** | Parses and executes SQL++, chooses execution plans | Coordinates index scans, filters, fetches, sorts, joins |
| **Index Service** | Maintains and serves GSIs | Provides lookup paths by JSON fields; updates can lag behind KV |

An overview of the paths:

~~~mermaid
flowchart LR
    A["Spring Data / Couchbase Java SDK"]
    D["Data Service<br/>Document + active vBucket"]
    S["Mutation stream / DCP"]
    I["Index Service<br/>GSI"]
    Q["Query Service<br/>SQL++"]
    A -->|"Insert/replace by ID"| D
    D -->|"Write acknowledged"| A
    D -->|"Data mutations"| S
    S -->|"Async index update"| I
    A -->|"Field query"| Q
    Q -->|"IndexScan"| I
    I -->|"Keys/index entries"| Q
    Q -->|"Fetch document when needed"| D
    Q -->|"Query results"| A
~~~

Couchbase partitions bucket documents into **vBuckets**, and the Data Service manages active/replica vBuckets across nodes. The Index Service receives changes via the mutation stream (commonly **Database Change Protocol – DCP**) and updates GSIs. KV writes do not block waiting for every secondary index to update before acknowledging to the client.

The advantage: KV mutations avoid synchronous coupling to all secondary indexes, isolating document writes from query load. The trade-off: applications must **select the appropriate freshness level** when reading via SQL++.

**Scope note:** Search Indexes, Analytics, and other services have their own semantics and APIs. The specific scan consistency concepts covered here apply to the **SQL++ + GSI** path and do not apply verbatim to Full Text Search.

## 4. What Does a GSI Contain and Why Can Indexes Lag?

A **Global Secondary Index** allows SQL++ to locate documents by expressions/fields instead of IDs. For example:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    tenantId,
    status,
    createdAt DESC
);
~~~

When a new order is written, the Data Service stores the document in its target partition. The Index Service must ingest the change, compute the relevant index entries, and update the index structures. This happens **asynchronously** relative to the KV write acknowledgment.

A GSI can fall behind (**lag**) due to:

- A burst of mutations in a short time window.
- Index node saturation on CPU, RAM, disk, or network.
- Ongoing index builds/rebuilds, cluster rebalance, or post-failure recovery.
- Queries spanning multiple indexes, partitions, or index replicas at different catch-up points.
- Operational issues causing backlog or insufficient capacity.

There is no fixed constant for index lag across all workloads. Sometimes indexes catch up almost immediately; under heavy load, wait times can become significant.

### 4.1. An Index May Miss Entries or Reflect Stale Values

Suppose a document changes:

~~~text
T0: order::1001.status = NEW
T1: KV replace → status = PAID, returns success
T2: Index Service has not processed T1 mutation yet
T3: Index Service updates entry NEW → PAID
~~~

A SQL++ query filtering `status = "PAID"` at T2 may **not find** the order yet because the index entry has not updated. Queries reading stale index entries can also see discrepancies between scanned index values and current document bodies; exact behavior depends on the execution plan, Fetch/re-filtering steps, and query settings.

**Do not assume SQL++ always returns a consistent "old JSON snapshot."** Stale indexes primarily affect **result set membership and document selection**; the document body itself may be fetched from the Data Service at a different moment. To understand exact behavior for a query, inspect `EXPLAIN` and test with realistic data.

### 4.2. Covering Indexes Do Not Guarantee Fresh Data

A **covering index** contains all fields required by a query plan so it can avoid Fetching document bodies from the Data Service. It improves read efficiency, but **does not eliminate index lag**.

A well-designed covering index reduces read cost; it does not make GSI updates synchronous with mutations. Evaluate two criteria independently:

- **Plan efficiency:** entries scanned, Fetch, sort, network, CPU.
- **Plan freshness:** whether the Query Service waits for the index to reach the required watermark before scanning.

## 5. Read-After-Write Timeline

Suppose an application updates `order::1001` from `NEW` to `PAID`:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant D as Data Service
    participant I as Index Service
    participant Q as Query Service
    App->>D: KV replace(status=PAID)
    D-->>App: Mutation success + CAS + mutation token (if available)
    D-->>I: Asynchronous mutation stream
    App->>Q: SQL++ WHERE status=PAID
    Q->>I: IndexScan
    I-->>Q: May not yet include recent write
    Q-->>App: Results per scan consistency
    Note over I: Index finishes processing mutation
    App->>Q: SQL++ with required consistency
    Q->>I: Wait for index to catch up to required watermark
    I-->>Q: Index at required state
    Q-->>App: Results meeting freshness requirement
~~~

Notice how the diagram separates when a mutation is **acknowledged via KV** from when the **GSI catches up**. The same application may observe:

| Action | Expected Outcome |
|---|---|
| `collection.get("order::1001")` after write success | Reads by key via Data Service, bypassing GSI scan |
| Default SQL++ filtering `status = "PAID"` | May miss the change momentarily |
| SQL++ with consistency waiting for index | Waits for GSI watermark before scanning; may add latency |
| SQL++ with wrong keyspace or wrong `tenantId` predicate | Still omits the document even with the freshest index |
| SQL++ with no valid index | May fail planning or use a suboptimal plan; consistency does not create indexes |

Therefore, **not-found in a query is not proof that the mutation failed**. Checking KV by ID and inspecting errors isolates the cause.

## 6. SQL++ Scan Consistency Options

Scan consistency specifies **index freshness at query time**. It is independent of transaction isolation and KV write durability.

| Option | Meaning | When to Use | Cost / Risk |
|---|---|---|---|
| **`not_bounded`** | Does not require GSIs to wait for a specific mutation watermark before scanning | Lists/reports tolerating brief update delay | Results may not reflect just-acknowledged mutations |
| **`request_plus`** | Waits for indexes to catch up to mutations preceding query start per server semantics | Needs index state current as of request time without explicit tokens | Can increase wait time and timeouts during backlog |
| **`at_plus` / `consistentWith`** | Waits for indexes to reach at least the provided mutation tokens | Read-your-own-writes after token-returning mutations | Requires collecting and passing valid `MutationState` |

These levels define **the watermark an index must reach**, not a cluster-wide multi-document transactional snapshot or strict linearizability across all reads.

### 6.1. `not_bounded`: Fast Response, Bounded Staleness Acceptable

In suitable flows, queries scan the currently available index state without waiting on the latest backlog. For example, a revenue dashboard tolerating a brief delay per its SLA.

Pros: avoids index-wait overhead for queries that do not need immediate visibility. Cons: users may need to refresh lists or see data slightly behind an immediately preceding KV write.

**Do not describe `not_bounded` as "returning wrong data."** It is an explicit consistency trade-off; choose it based on business expectations.

### 6.2. `request_plus`: Waiting for Updates Preceding the Query

When `request_plus` is selected, the Query Service requires indexes to catch up to mutations that occurred before the query started per Couchbase semantics. This suits queries that must observe mutations completed prior to the request.

In return, queries may block longer when the Index Service has a backlog or overloaded nodes. Under high write rates, `request_plus` can end up waiting for mutations **unrelated** to the current workflow.

Do not enable this on every endpoint "just to be safe." Weigh **latency SLOs, concurrent query load, and genuine freshness needs**.

### 6.3. `at_plus` / `consistentWith`: Waiting for Known Mutations

When the SDK returns **mutation tokens** after KV writes, you can feed them into a `MutationState` so the index catches up specifically to the changes you care about.

Typical scope:

~~~text
Write order A → mutation token A
Write order B → mutation token B
Build MutationState from valid tokens
SQL++ consistentWith(MutationState)
→ Index must reach watermarks A and B before executing the scan
~~~

This targets **read-your-own-writes** more efficiently than waiting for every concurrent mutation before query start. However, it requires SDK-supported mutation metadata and does not provide multi-document atomicity.

## 7. Mutation Tokens and `MutationState`

A **mutation token** is partition-scoped metadata provided by the SDK/server for supported mutation operations. Conceptually, it captures:

- Partition/vBucket ID.
- Partition UUID/generation identifying vBucket history.
- Sequence number tracking progress in the mutation stream.

Tokens are designed for observing partition-level mutation progress. **They are distinct from CAS**:

| Property | CAS | Mutation Token |
|---|---|---|
| Used for | Checking a document is still the version read | Identifying the mutation watermark an index must reach |
| Scope | Single document version | Mutation stream of a vBucket |
| Typical access | `GetResult.cas()`, `MutationResult.cas()` | Mutation result/token from supported APIs |
| Usable as business ID? | No | No |
| Guarantees multi-doc transaction? | No | No |

Never compare token sequence numbers from different vBuckets as a global clock, and never manually assemble token strings to pass into SQL++.

### 7.1. Java SDK: Writing and Using `MutationState`

Java SDK 3.x example:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryResult;

// cluster and orders are objects already configured for the bucket/scope.
MutationResult write = orders.upsert(
    "order::1001",
    JsonObject.create()
        .put("tenantId", "tenant-42")
        .put("status", "PAID")
        .put("createdAt", "2026-11-25T02:10:00Z")
        .put("total", 1490000)
);

QueryResult result = cluster.query(
    "SELECT META(o).id AS id, o.status, o.total " +
    "FROM `commerce`.`sales`.`orders` AS o " +
    "WHERE o.tenantId = $tenantId AND o.status = $status",
    queryOptions()
        .parameters(JsonObject.create()
            .put("tenantId", "tenant-42")
            .put("status", "PAID"))
        .consistentWith(MutationState.from(write))
);

System.out.println(result.rowsAsObject());
~~~

This snippet assumes the bucket/collection exist, permissions are granted, a supporting index is ready, and the mutation result includes tokens per SDK/server configuration. **Verify exact methods and packages against your Couchbase Java SDK version.**

A request that writes one document and immediately returns that same document to the caller may **not need a second SQL++ query at all**: returning the write payload or performing a KV read by ID is enough.

### 7.2. Aggregating Multiple Mutation States

If a workflow writes multiple documents across different vBuckets, include all relevant mutation watermarks in `MutationState` per the SDK API. Never assume one document's token covers other documents.

Nothing in `MutationState` makes two mutations transactional. If write A succeeds and write B fails, waiting on an index does not roll back A.

### 7.3. What If You Don't Have a Token from a Spring Data Repository?

`repository.save(entity)` typically returns the entity rather than exposing the SDK's `MutationResult`. Thus, application code may not have direct access to mutation tokens from repository calls.

Options:

1. If you know the ID and only need that document, use `findById`/KV.
2. If a query must observe mutations prior to query start, consider `request_plus` via the API/configuration supported by your Spring Data version.
3. When exact mutation watermarks must be propagated, use SDK or template APIs that expose metadata/`MutationResult` and design explicit data flow.
4. Never synthesize fake tokens from CAS, timestamps, or document IDs.

## 8. Java SDK: Configuring `request_plus` and `not_bounded`

When the Query Service needs to wait for indexes, the Java SDK provides the corresponding query option:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.query.QueryScanConsistency;
import com.couchbase.client.java.json.JsonObject;

var rows = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `commerce`.`sales`.`orders` AS o " +
    "WHERE o.tenantId = $tenantId",
    queryOptions()
        .parameters(JsonObject.create().put("tenantId", "tenant-42"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
).rowsAsObject();
~~~

If the query does not need to wait for the latest mutations, you can use the default or set it explicitly where supported:

~~~java
var rows = cluster.query(
    "SELECT META(o).id AS id FROM `commerce`.`sales`.`orders` AS o",
    queryOptions()
        .scanConsistency(QueryScanConsistency.NOT_BOUNDED)
).rowsAsObject();
~~~

Never insert `sleep(100)` into business logic hoping "the index has probably updated by now." Index lag varies with load and topology; fixed sleeps neither guarantee freshness nor avoid wasting time when indexes are already caught up.

### 8.1. Query Timeouts Must Include Index Wait Time

When `request_plus` or `consistentWith` is enabled, total query duration includes **waiting for the index to catch up** plus query execution cost. A query that is normally fast can time out if the Index Service has a large backlog.

Recommendations:

- Set timeouts/deadlines aligned with realistic SLOs rather than extending them indefinitely.
- Measure query execution latency and index lag; separate consistency-wait timeouts from heavy scan queries in telemetry.
- Bound concurrency on endpoints heavy with `request_plus` during write spikes.
- Prefer KV paths or returning write results directly when only confirming a single document.

## 9. KV `get`, SQL++ `USE KEYS`, and Attribute-Based SQL++

### 9.1. ID Known: Prefer KV

~~~java
var result = orders.get("order::1001");
var body = result.contentAsObject();
~~~

KV goes straight to the Data Service using the document ID and active vBucket. GSIs are not in this read path, so **index lag never causes KV `get` by ID to miss a document just because a GSI has not updated yet**.

However, KV `get` is still subject to network failures, timeouts, expiry, failover, durability, and replica-read API choices. Do not claim KV reads are "stronger than SQL++ in every possible sense."

### 9.2. SQL++ `USE KEYS`

If you have a specific reason to use SQL++ with a known key, you can use `USE KEYS`:

~~~sql
SELECT META(o).id AS id, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
USE KEYS "order::1001";
~~~

This accesses keys through SQL++, generally avoiding GSIs for locating the ID. Still, it incurs Query Service overhead and is not a simpler default than `collection.get(id)` for a single document.

### 9.3. Finding Multiple Documents by Field: GSI

~~~sql
SELECT META(o).id AS id, o.tenantId, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID";
~~~

Field-based queries normally require a matching GSI, making **scan consistency** an explicit design decision. For repository methods like `findByTenantIdAndStatus`, inspect the generated SQL++ and selected index.

## 10. Designing Indexes for Accurate, Fast Queries

Index lag and index design are independent concerns that compound each other under load.

Suppose a business requirement asks for the 20 newest `PAID` orders of a tenant:

~~~sql
SELECT META(o).id AS id, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

An initial index to evaluate:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    tenantId,
    status,
    createdAt DESC
);
~~~

Rationale:

1. `tenantId` and `status` are equality predicates that narrow candidates.
2. `createdAt DESC` aligns with result ordering and can help eliminate a separate sort step depending on the query plan.
3. `total` is not covered by this index, so the Query Service may need to `Fetch` from the Data Service.
4. Creating unnecessary GSIs consumes extra resources and increases index maintenance overhead after mutations.

Inspect the execution plan:

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

In `EXPLAIN` output, check the chosen index, `IndexScan`, `Fetch`, `Filter`, and `Sort`/`Order`. This describes **the plan**—it does not by itself prove how fresh the index is or that latency SLOs are met.

### 10.1. Primary Indexes Do Not Solve Consistency

Creating a primary index just so every query "has an index" can slow down the cluster due to broad scans. Primary indexes are also maintained by the Index Service; they **do not make queries instantaneously consistent**.

When an appropriate index is missing, design a GSI for the actual query rather than adding a primary index to fix read-after-write misses.

### 10.2. Partial Indexes and Spring Data-Generated Predicates

If a collection holds multiple entity types and you only want to index paid orders, consider a partial index:

~~~sql
CREATE INDEX ix_paid_orders_tenant_created
ON `commerce`.`sales`.`orders`(tenantId, createdAt DESC)
WHERE status = "PAID";
~~~

This is only an example; effectiveness depends on workload and **queries must contain enough predicates for the optimizer to select the partial index**. If the app queries many statuses, an index filtering only `PAID` will not serve those other queries.

Spring Data Couchbase may add an entity discriminator predicate (such as `_class`) to repository-generated SQL++. Consequently, an index designed for handwritten SQL++ **may not match** the actual derived query. Log/trace the generated SQL++ and verify with `EXPLAIN`.

### 10.3. More Indexes Mean Higher Update Cost

A mutation modifying `tenantId`, `status`, or `createdAt` can touch multiple indexes. The Index Service must update all of them from the mutation stream.

Therefore:

- Do not create redundant indexes whenever a single query looks slow.
- Evaluate read/write ratio, cardinality, index footprint, and mutation rate.
- Monitor index backlogs during peak traffic and post-rebalance.
- Consider covering indexes when eliminating `Fetch` justifies the larger index update cost.
- Periodically review rarely used indexes using your environment's observability tools.

Do not assume adding an index **always** increases index lag by a fixed percentage; impact depends on index design, hardware resources, and mutation patterns.

## 11. Index Lifecycle: BUILDING, ONLINE, and Unavailable States

A newly created index may need to **build** before the Query Service can use it. In environments using deferred index builds, explicitly trigger and monitor build status per your API/version.

Distinguish these states:

| State / Situation | Impact on Queries |
|---|---|
| **Index building** | Not yet eligible for all query plans; not merely a "few-millisecond delay" |
| **Index ONLINE with backlog** | Index is scannable, but trails mutations; scan consistency controls wait behavior |
| **Index failed / unavailable** | Queries may fail or lack a valid plan |
| **Index replica missing or unavailable** | SQL++ path is exposed if an Index node fails; data replicas do not replace index replicas |

`request_plus` cannot fix a misconfigured index, wrong keyspace, or offline index. Check index health and accessibility before raising query timeouts.

### 11.1. Rebalance, Failover, and Index Replicas

The Index Service can run on different nodes than the Data Service. When an Index node fails or the cluster rebalances, update rates and index availability can change. **Index replicas** improve availability when configured properly with sufficient resources.

Monitor these separately:

- Data replicas / active vBuckets to assess data fault tolerance.
- Query nodes to ensure available SQL++ endpoints.
- Index nodes and GSI replicas to ensure scan paths remain available.
- GSI backlog / catch-up progress to see whether `request_plus` queries are waiting long.

Do not mistake an **index replica** for a switch that makes results automatically "fresher"; index replicas primarily provide HA and scan capacity per configuration.

## 12. Spring Data Couchbase: Repositories and Query Freshness

### 12.1. Document Mapping

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String status;
    private String createdAt;
    private Long total;

    // Constructors/getters/setters omitted.
}
~~~

- `@Id` maps the document ID and drives key-based KV operations.
- `@Scope`/`@Collection` specify the keyspace in supported Spring Data versions.
- `@Version` typically binds to CAS for optimistic concurrency **on a single document**; it does not force synchronous GSI updates.

### 12.2. Repository Methods and Execution Paths

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

Usage pattern:

~~~java
OrderDocument stored = orderRepository.save(order);

// If ID is known and only verifying that single order:
OrderDocument justSaved = orderRepository.findById(stored.getId())
        .orElseThrow();

// If a list filtered by tenant and status is needed:
List<OrderDocument> paidOrders =
        orderRepository.findByTenantIdAndStatus("tenant-42", "PAID");
~~~

**Key takeaway:** `findById` typically uses KV, whereas `findByTenantIdAndStatus` typically runs SQL++ against a GSI. `save` succeeding does not guarantee an immediate derived query will see the document under a scan consistency mode that does not wait for indexes.

### 12.3. How to Request Consistency in Spring Data?

Scan consistency APIs and configuration vary across Spring Data Couchbase, Spring Boot, and Couchbase Java SDK versions. Follow these principles:

1. Identify whether the query executes through a repository, `CouchbaseTemplate`, or raw SDK.
2. Check how your specific framework version configures scan consistency per query, annotation, template call, or global setting.
3. Choose freshness per **use case**, avoiding accidentally enabling high wait modes on all queries.
4. If `MutationState` is needed, check which APIs actually expose `MutationResult` to forward tokens.
5. Inspect executed SQL++ and `EXPLAIN` in your environment, including any `_class` predicate.

Never copy a version-specific Spring Data annotation or method into every project without verifying compatibility. The Java SDK examples above show Couchbase's underlying mechanism; map them to the corresponding framework APIs in your project.

### 12.4. `CouchbaseTemplate` Does Not Eliminate Index Lag

`CouchbaseTemplate` exposes lower-level entity operations and custom queries. When the template performs KV operations by ID, it bypasses GSIs. When it runs SQL++ by fields, it follows the exact same index update and scan consistency rules as the Query Service.

Switching from repositories to `CouchbaseTemplate` **does not make indexes update faster**; it simply gives finer control over queries, options, or explicit read/write paths.

## 13. SQL++ Freshness vs. CAS, TTL, Durability, and Transactions

### 13.1. CAS Solves a Different Problem

**CAS** detects whether a document changed since a prior read before applying an update. It prevents lost updates; it does not force the Index Service to finish processing mutations.

Example of two concurrent requests updating the same order:

~~~text
A reads CAS V1
B reads CAS V1
A replaces with CAS V1 → succeeds, CAS V2
B replaces with CAS V1 → conflict
~~~

This enforces optimistic locking properly, yet a `not_bounded` SQL++ query may still miss A's update momentarily.

### 13.2. TTL/Expiry Effects on Results

A document with expiry metadata is considered expired once its TTL elapses. Ordinary KV operations treat it as non-existent. Related SQL++ queries and GSIs may experience cleanup/update lag.

Do not use index entry counts as an exact clock for physical deletion. If business logic must emit an event at an exact time, use a proper scheduler/event workflow; TTL alone does not guarantee timely callbacks.

### 13.3. Durability Concerns Write Acknowledgment

When supported, synchronous durability requires a mutation to meet replication/persistence guarantees such as `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, or `PERSIST_TO_MAJORITY`.

**Meeting durability does not mean GSIs have caught up.** Durability protects write state within the Data Service; scan consistency governs index watermarks for queries.

### 13.4. Transactions and Queries

When multi-document atomicity is required, use **Couchbase Transactions** where deployment conditions permit. In-transaction queries and outside queries have distinct semantics; never treat `request_plus` as a replacement for transaction isolation.

`MutationState` can make SQL++ wait for known mutations, but **does not guarantee** two mutations occurred atomically. If the order write succeeds and the payment write fails, waiting on the index does not restore business integrity.

## 14. Choosing Consistency per API Type

Design from the **user-facing data contract**, not a single global consistency setting across all features.

| Use Case | Freshness Requirement | Implementation Direction |
|---|---|---|
| Confirmation page right after creating an order | Must confirm the exact written document | Return result from write or read KV by ID |
| Order list right after payment | Must include the just-updated order in the filtered set | `consistentWith` if tokens are available; otherwise `request_plus` |
| Periodic revenue dashboard | Tolerates a few seconds of delay per SLA | `not_bounded`, with UI staleness indicator if needed |
| Checking document existence by ID | Exact key lookup, no field search needed | KV `get` |
| Report requiring global cut-off at request time | Index must catch up to mutations before request | `request_plus`; add transactional design if full snapshot required |
| Batch reading multiple docs written by the same workflow | Must observe specific workflow mutations | Aggregate `MutationState` per SDK where supported |
| Multi-entity inventory/workflow needing atomicity | Intermediate states unacceptable | Transactions / domain design, CAS, idempotency |

Rule of thumb: if an API knows the exact document to verify, **reading by ID** is often simpler and cheaper than waiting on a GSI for a list query.

## 15. Reactive APIs and Retry Risks

`ReactiveCouchbaseRepository` and reactive templates share the exact same Data/Query/Index Services. Switching from synchronous to reactive APIs **does not make indexes update synchronously**.

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    Flux<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

~~~java
Mono<OrderDocument> justSaved =
    reactiveOrderRepository.findById("order::1001");
~~~

In reactive flows:

- A KV operation can complete on the server before the reactive subscriber receives a response.
- `retryWhen` can **resubscribe** and re-run a side-effecting mutation.
- `request_plus` causes queries to wait on indexes, keeping concurrent operations active longer; enforce concurrency limits and deadlines.
- To forward mutation tokens, establish an **explicit context propagation path** from write result to query; Reactor context alone does not convert CAS into `MutationState`.
- Backpressure manages flow control; it **does not** replace consistency, durability, CAS, or idempotency.

For payment-writing APIs, safe retries require explicit IDs/idempotency keys; an ambiguous timeout never proves a mutation did not happen.

## 16. Observing Index Lag and Troubleshooting

When a query misses new data, verify **right keyspace**, **right data**, and **right consistency** before scaling hardware.

| Symptom | Likely Cause | Diagnostic Steps |
|---|---|---|
| KV `get` sees doc; `not_bounded` query misses it | Index lag or unexpected query filter | Verify document, GSI, `EXPLAIN`, and query predicates |
| `request_plus` slows down or times out under heavy writes | Queries waiting for Index Service catch-up | Monitor index lag, CPU/disk, and query latency |
| Query fails after deploying an index | Index still building, offline, or missing permissions | Check GSI status, keyspace, and RBAC permissions |
| Field query is slow even when index is ONLINE | Broad index scan, heavy Fetch/Sort | Inspect `EXPLAIN`, query profiling, and resource metrics |
| Only specific collections are slow | Collection-specific GSI/workload or overloaded Index node | Compare index size and write rate by keyspace |
| Queries fail when an Index node drops | Insufficient index replicas or Query capacity | Check index availability and topology |
| Unexpected query results after failover | Recovering index/topology, consistency, or failed mutations | Cross-check KV state, mutation status, and cluster health |
| Spring Data query misses doc even though JSON is valid | `_class`/type predicate or collection mapping | Log generated SQL++, compare `META().id` and JSON body |

### 16.1. Useful Metrics

In your available dashboards/telemetry, monitor:

1. **KV mutation latency and success/error rates**, especially for mutations requiring durability.
2. **Query latency p50/p95/p99**, timeouts, and consistency mode used.
3. **Index mutation backlog/lag**, index status, and Index node CPU/RAM/disk/network.
4. **Index scan/Fetch/sort costs**, scanned entry counts, and returned row counts.
5. **Node health**, rebalance, failover, and index replica availability.
6. **Business read-after-write miss rate**, if safely measurable from real behavior.

Exact metric names depend on Couchbase Server/Capella, SDK, and observability stack; understand each metric's definition before setting alert thresholds. Seeing "index lag = 0" on one chart does not prove every query has the right plan or permissions.

### 16.2. Troubleshooting Sequence

1. Read via KV by ID to confirm the document exists and its JSON fields are accurate.
2. Confirm SQL++ `FROM` targets the exact `bucket.scope.collection`, permissions hold, and filters do not exclude the document.
3. Verify the supporting index is **ONLINE** and matches the query.
4. Run `EXPLAIN` and inspect the query plan.
5. Test with `request_plus` in an appropriate environment to separate freshness lag from bad filters/plans.
6. Check index lag, Index/Query node resources, and active rebalance/failover events.
7. Tune consistency architecture, indexes, or capacity, then re-benchmark under representative load.

Never work around this by adding a fixed `Thread.sleep(...)` or raising timeouts infinitely; doing so hides bottlenecks and provides zero freshness guarantees.

## 17. Designing Tests for Asynchronous Behavior

Avoid tests like "write, sleep 200 ms, then query—the document must always appear." When GSIs are idle, the test passes; on busy CI runners or loaded nodes, it becomes flaky.

### 17.1. Testing by Consistency Contract

| Case | How to Test | What to Verify |
|---|---|---|
| **KV read-after-write** | `upsert` followed by `get` by ID | Correct document, barring concurrency/expiry issues |
| **Request-plus** | KV write followed by `REQUEST_PLUS` query with online index | Query reaches consistency watermark or times out cleanly |
| **MutationState** | Write returning `MutationResult` then query `consistentWith` | Query observes the specified mutation |
| **Not-bounded** | Write then default query under load | Do not assert immediate visibility; measure convergence delay |
| **Index build** | Create index and monitor status | Do not run dependent business queries before index is ready |
| **Index node loss** | Controlled drill in staging | Evaluate index replicas, query availability, and timeouts |
| **Spring Data mapping** | Compare generated SQL++ against schema and index | Correct keyspace, `_class` predicate, filters, and plan |
| **Reactive retry** | Simulate ambiguous response after mutation | No duplicate writes; bounded deadlines and retries |

### 17.2. Measuring Index Convergence Delay

You can run a small load probe in a test environment:

1. Generate documents with unique IDs, `tenantId`, and operation timestamps in payload.
2. Perform KV writes and record server/client success times.
3. Periodically run `not_bounded` field queries at reasonable intervals with a deadline.
4. Once each document appears, record the observed convergence latency distribution.
5. Repeat across different write rates and index workloads to estimate p50/p95/p99.

This probe helps **measure** convergence lag, but does not establish a hard upper bound. For read-after-write SLOs, rely on API-level scan consistency rather than average lag figures.

## 18. Scenario Exercises

### Exercise A — Distinguishing Three Outcomes

An app calls `save(order)` successfully. Immediately afterward:

1. `findById(orderId)` returns the newly written order.
2. `findByTenantIdAndStatus(tenantId, "PAID")` omits the order.
3. A `REQUEST_PLUS` query with the same predicates returns the order.

Explain why this pattern matches index lag. Can you conclude `save` failed or that CAS is missing?

**Hint:** KV and GSI are separate access paths; CAS does not force synchronous GSI updates.

### Exercise B — Choosing a Consistency Mechanism

One endpoint renders a payment confirmation by `orderId`; another lists all `PAID` orders for a tenant. Recommend the read path and consistency level for each endpoint. Explain the cost of turning on `request_plus` for both.

### Exercise C — `MutationState` from Two Writes

A workflow updates two different orders, potentially in different vBuckets. A subsequent SQL++ query must see both updated states. Describe how to collect mutation tokens, combine state via the SDK API, and explain why this **does not guarantee atomicity**.

### Exercise D — Optimizing Slow Fetch/Sort Queries

A query has an index on `tenantId`, yet scans hundreds of thousands of documents, Fetches bodies, and sorts. Should you simply switch `not_bounded` to `request_plus` to make the query faster? Use `EXPLAIN` to design an index aligned with `tenantId`, `status`, and `createdAt`.

### Exercise E — Isolating Mapping Bugs

A newly written document is readable via KV, yet even a `REQUEST_PLUS` query misses it. Propose an ordered checklist covering keyspace, `_class`/type, filter predicates, GSI status, permissions, and query plan.

### Exercise F — Reactive Retries

A reactive pipeline writes an order and immediately runs a SQL++ query. A developer adds `retryWhen` for all errors along with `Thread.sleep(100)` after `save`. Explain the two risks and propose a pipeline with explicit idempotency, timeouts, and consistency.

## 19. Application Design Checklist

- [ ] Distinguish **KV write acknowledgment** from **GSI catch-up timing**.
- [ ] Ensure matching SQL++ indexes exist on the right bucket/scope/collection and are ONLINE.
- [ ] Use KV by ID whenever the target document ID is known.
- [ ] Define the freshness SLA per endpoint: is slight lag acceptable?
- [ ] Use `not_bounded` when index lag is acceptable.
- [ ] Use `request_plus` when GSIs must reflect writes prior to the query and no explicit mutation tokens are held.
- [ ] Use `consistentWith(MutationState)` when waiting for known mutations via supporting APIs.
- [ ] Never use CAS, TTL, durability, or transactions as direct substitutes for scan consistency.
- [ ] Never assume a covering index guarantees up-to-the-millisecond freshness.
- [ ] Inspect SQL++ generated by Spring Data, including keyspace and entity discriminator predicates.
- [ ] Measure index lag, query p95/p99, and Query/Index Service bottlenecks.
- [ ] Enforce explicit timeouts, retries, and idempotency, especially for reactive mutations.
- [ ] Test asynchronous behavior using consistency contracts rather than fixed sleeps.
- [ ] Have recovery plans for Query/Index Services and index replicas matching SLAs.
- [ ] Verify SDK/framework/server versions before relying on specific `QueryOptions`, `MutationState`, or Spring Data settings.

## 20. Conclusion

**Couchbase GSIs are updated asynchronously from Data Service mutations.** Consequently, `save` or `insert` succeeding over KV does not automatically mean an immediate SQL++ query filtering on JSON fields will see the new document. Depending on scan consistency, the Query Service may scan an index that has not yet caught up.

The three core choices are **`not_bounded`** to optimize latency when minor staleness is acceptable; **`request_plus`** to wait for indexes to catch up to mutations preceding the request; and **`consistentWith(MutationState)`** to wait for specific known mutations. For APIs that simply read a single document by ID, **KV `get`** is usually simpler.

In **Spring Data Couchbase**, repositories, `CouchbaseTemplate`, and reactive APIs all operate under these Data/Query/Index rules. Sound architecture combines the right **read path, indexes, consistency level, timeouts, CAS, durability, transactions, and idempotency** per business requirements while benchmarking under realistic load.

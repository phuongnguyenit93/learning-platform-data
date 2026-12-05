# Distinguishing Write Durability from Query Index Freshness in Couchbase

> **Chapter:** Write Durability  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices to ensure performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **a successful KV mutation with strong durability may still not be visible to SQL++** when querying via a Global Secondary Index (GSI).
2. Distinguish **write durability**, **index freshness**, **query consistency**, **CAS/optimistic locking**, and **transaction atomicity**.
3. Describe the roles of the **Data Service**, **Database Change Protocol (DCP)**, **Index Service**, and **Query Service** across the write–read path.
4. Use `NOT_BOUNDED`, `REQUEST_PLUS`, and `consistentWith(MutationState)` appropriately; understand how `at_plus` relates to mutation tokens.
5. Choose **KV get by document ID** instead of SQL++ when the requirement is reading back the exact record just written.
6. Configure durability on entities or per mutation, and scan consistency on repositories/queries in Spring Data Couchbase without conflating the two settings.
7. Assess impacts on p95/p99 latency, throughput, index backlog, timeouts, and availability.
8. Handle **write timeouts where commit status is uncertain** without treating stale SQL++ results as proof of "not written."
9. Build integration tests, failure tests, and runbooks to distinguish durability failures, index lag, wrong queries, missing indexes, and TTL-expired data.

## 2. Opening Scenario: Write Succeeds, Yet List Page Misses the Order

The application creates an order in keyspace:

~~~text
Bucket: commerce
Scope: sales
Collection: orders
Document ID: tenant::42::order::1001
~~~

Document contents:

~~~json
{
  "docType": "ORDER",
  "tenantId": "42",
  "status": "PAID",
  "total": 1490000,
  "createdAt": "2026-11-25T09:00:00Z"
}
~~~

Java SDK write path:

~~~java
orders.insert(
    "tenant::42::order::1001",
    body,
    insertOptions()
        .durability(DurabilityLevel.PERSIST_TO_MAJORITY)
);
~~~

The application receives a successful `MutationResult`, yet right afterward the "Paid Orders" page runs:

~~~sql
SELECT META(o).id AS id, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "ORDER"
  AND o.tenantId = "42"
  AND o.status = "PAID";
~~~

and **does not return the new order yet**.

A common wrong reflex is:

> "Maybe `PERSIST_TO_MAJORITY` isn't strong enough; let's add replicas or sleep before querying."

In this case, the cause likely lies in **Global Secondary Index freshness**, not write durability. The KV mutation completed per the Data Service contract, while the Index Service updates GSI **asynchronously**.

If the document ID is already known, `orders.get(id)` via KV can see the committed document while a query by `status` does not see it yet. Those are two access paths with two different consistency milestones.

## 3. Two Independent Clocks: Write Commit and Index Catch-Up

Imagine two clocks:

- **Clock A — Mutation/Durability:** the mutation arrives at the Data Service, commits, and returns success once required replication/persistence levels are satisfied.
- **Clock B — Index Freshness:** the Index Service receives mutations via DCP, updates the index, and produces an index state fresh enough for queries to rely on.

~~~mermaid
sequenceDiagram
    participant App as Spring Data / Java SDK
    participant Data as Data Service
    participant Rep as Data Replica
    participant Index as Index Service / GSI
    participant Query as Query Service
    App->>Data: INSERT order, PERSIST_TO_MAJORITY
    Data->>Rep: Replication/persistence per level
    Rep-->>Data: Durability conditions satisfied
    Data-->>App: MutationResult SUCCESS
    Note over App,Data: Write confirmed durable
    Data-->>Index: Asynchronous DCP update stream
    App->>Query: SQL++ WHERE status = PAID (NOT_BOUNDED)
    Query->>Index: Scan current index state
    Index-->>Query: New entry not present yet
    Query-->>App: List does not include order yet
    Note over Data,Index: Index Service catches up to mutation later
~~~

**The arrows in the diagram represent logical progression**, not a claim that DCP only starts after the client receives success. Replication, persistence, and DCP indexing can progress concurrently. What matters is that **durability success does not force GSI to have caught up prior to the response**.

### 3.1. Illustrative milestones

| Milestone | Event | What is known for sure |
|---|---|---|
| T0 | Client sends `insert` with `MAJORITY` | In flight |
| T1 | Data Service commits, SDK receives success | Mutation satisfies **effective** durability |
| T2 | KV `get(id)` sees new document | Document committed and readable by ID |
| T3 | SQL++ `NOT_BOUNDED` filtering `status=PAID` misses it | Index may not have caught up yet |
| T4 | DCP update applied by Index Service | GSI holds newer state |
| T5 | SQL++ with same predicate sees document | Query served from sufficiently fresh index |

T2 and T3 **can both be true simultaneously**. There is no contradiction between "document committed" and "query index doesn't see it yet."

### 3.2. "Durable" and "visible" do not imply each other

- A mutation reaching `PERSIST_TO_MAJORITY` **does not** mean all GSIs have updated.
- A `REQUEST_PLUS` query seeing a document **does not** prove the earlier mutation persisted on majority if it only requested `NONE`.
- An updated GSI on an Index node **is not** a Data replica that can prove quorum.
- A SQL++ request returning fresh results **does not** replace backups, transactions, or CAS.

## 4. What Do Data Service, DCP, Index Service, and Query Service Do?

### 4.1. Data Service — where KV mutations are handled

A document ID maps to a vBucket. The Data node holding the **active vBucket** accepts the mutation; other Data nodes may hold replicas depending on the bucket.

`insert`, `get`, `replace`, and `remove` by ID use the Data Service. They do not need SQL++ secondary indexes to locate the document.

### 4.2. DCP — the data change stream

**Database Change Protocol (DCP)** streams document change events from the Data Service to consumers such as the Index Service. The indexer/projector consumes the stream and updates relevant GSI entries.

DCP is an **update propagation** mechanism, not a per-operation durability level. A mutation acknowledged by the Data Service does not have to wait for all DCP consumers to finish processing.

### 4.3. Index Service — state of Global Secondary Indexes

GSIs store lookup structures by field, such as `tenantId`, `status`, and `createdAt`. The Index Service maintains GSIs **asynchronously** to avoid forcing every KV mutation to update every index synchronously on the write path.

In return, a query using current index state may miss a newly written document or not yet reflect a newly updated field.

### 4.4. Query Service — planning and executing SQL++

The SQL++ Query Service uses indexes as predicate access paths; it may then fetch documents or use covering indexes depending on the query plan.

If the index does not yet have an entry for a new document, the Query Service cannot always find that document merely because the KV mutation committed. Depending on the query plan, index update lag can omit rows or scan stale search data.

~~~mermaid
flowchart LR
    Client["Spring Boot application"]
    KV["Data Service<br/>active/replica vBuckets"]
    DCP["DCP / projector"]
    IDX["Index Service<br/>GSI"]
    Q["Query Service<br/>SQL++"]
    Client -->|"KV get / insert / replace"| KV
    KV -->|"Async mutation events"| DCP
    DCP --> IDX
    Client -->|"SELECT WHERE status..."| Q
    Q -->|"Index scan"| IDX
    Q -.->|"Fetch documents if query plan requires"| KV
~~~

### 4.5. Index replicas are not Data replicas

The Index Service can place **GSI replicas** to increase query availability. The Data Service has **vBucket replicas** to support write availability and durability.

Both kinds of replicas may be called "replicas" in dashboards, yet GSI replicas **do not count toward Data durability majority**. Conversely, adding a Data replica to a bucket does not automatically give queries better indexes.

## 5. What Does DurabilityLevel Guarantee?

Couchbase Java SDK 3.x uses:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
~~~

| Durability level | When mutation returns success | Does NOT automatically guarantee |
|---|---|---|
| **`NONE`** | No extra synchronous durability requested by mutation, subject to bucket minimum | Data replicas acknowledged, GSI caught up |
| **`MAJORITY`** | Majority acknowledgment met per SyncWrite protocol | GSI updated, active persisted if level doesn't require it |
| **`MAJORITY_AND_PERSIST_TO_ACTIVE`** | Majority plus persistence on active | GSI updated, every replica persisted |
| **`PERSIST_TO_MAJORITY`** | Mutation persisted on majority per this level's semantics | GSI updated, backup/DR, or business logic correctness |

Server-side durability can be constrained by **bucket minimum durability**. For requests to succeed, the environment must support synchronous durability: compatible bucket type/storage engine, replica count, node health, and version.

### 5.1. An easy phrase to remember

**Durability answers:** "Which data copies acknowledged the mutation before success?"

**Index freshness answers:** "Which mutations are already reflected by the index SQL++ uses at query time?"

These are two distinct questions even when both affect what the user sees.

### 5.2. Strong durability does not make Query Service synchronous

Even when choosing `PERSIST_TO_MAJORITY`, a `NOT_BOUNDED` SQL++ query can still run against an index that has not caught up. Making the index catch up to a milestone requires **scan consistency**, not changing the durability level.

### 5.3. Choose levels by RPO, not UI freshness

Choose `MAJORITY` or `PERSIST_TO_MAJORITY` based on Data-node fault tolerance, disk/persistence, RPO, and latency cost. If the UI needs to see an order in a list right after creating it, design **read-after-write/query scan consistency** separately.

## 6. Fast or Fresh SQL++ Queries: Scan Consistency Modes

Couchbase SQL++ provides modes to control the freshness milestone of an index scan.

| Mode in SQL++ | Meaning | Common consequence |
|---|---|---|
| **`not_bounded`** / SDK `NOT_BOUNDED` | Scans current index state without waiting for updates up to a specific milestone | Lower latency; may return stale data |
| **`request_plus`** / SDK `REQUEST_PLUS` | Waits for relevant indexes to catch up to mutations at query request time per Query Service semantics | Sees mutations committed before request timestamp, yet may wait longer or time out |
| **`at_plus`** | Waits for index to reach a specific **mutation vector/token** supplied by caller | Fits read-your-own-writes; waits only for known mutations |
| **`statement_plus`** | Stronger per-SQL++-statement mode on supported servers/APIs | Not all Java SDK enums/abstractions expose the same option |

The SQL++/Java SDK default is typically **`not_bounded`**. Spring Data repository queries also have defaults/query-level settings; inspect your active annotations/configuration instead of assuming every query in every project uses one single level.

### 6.1. `NOT_BOUNDED` — prioritize latency

`NOT_BOUNDED` does not force the index to wait for updates. Use it for list views, near-real-time analytics, or screens that tolerate brief lag.

~~~java
QueryResult result = cluster.query(sql,
    queryOptions()
        .scanConsistency(QueryScanConsistency.NOT_BOUNDED));
~~~

A query returning rows missing recent writes can be **valid behavior under this contract**. If product requires immediate visibility right after writing, this may be an unsuitable configuration rather than Couchbase losing the mutation.

### 6.2. `REQUEST_PLUS` — wait for the request's index timestamp

`REQUEST_PLUS` instructs the Query Service to wait for relevant indexes to catch up to a vector timestamp at request time. It does not set durability for mutations; it only **waits for index freshness**.

~~~java
QueryResult result = cluster.query(sql,
    queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS));
~~~

If the Index Service is lagging, this query can be slower than `NOT_BOUNDED` or time out. When you need "all mutations committed before this query reflected," weigh it against SLAs and Index Service capacity.

### 6.3. `AT_PLUS` — specific milestone from known mutations

At the SQL++ wire protocol level, `at_plus` uses a caller-supplied mutation scan vector. In the Java SDK, the convenient option is `queryOptions().consistentWith(MutationState)`.

Idea: the application just wrote an order and has a mutation token; wait for the index to include **at least that mutation** instead of waiting for every new mutation cluster-wide.

**Note:** `consistentWith` and `scanConsistency(REQUEST_PLUS)` are **mutually exclusive options** in Java SDK QueryOptions. Do not chain both on the same query expecting them to combine.

### 6.4. "Waiting to a milestone" does not mean "never stale"

Both `REQUEST_PLUS` and `AT_PLUS` relate to **a specific point in time**. They cannot promise visibility of mutations **occurring after the query timestamp** or create a transactional snapshot across external systems outside Couchbase.

To read a newly written document ID, KV get is usually simpler and more direct; when SQL++ by newly written fields is needed, evaluate index scan consistency.

## 7. 2 × 2 Matrix: Durability and Query Consistency Are Independent

Suppose we examine just two write choices and two query choices:

| Write | SQL++ Query | What can happen | Meaning |
|---|---|---|---|
| `NONE` | `NOT_BOUNDED` | Query misses new row | Write didn't wait for majority; index didn't wait for freshness |
| `NONE` | `REQUEST_PLUS` | Query sees row, yet active later fails and mutation may lack expected protection | Index freshness **does not upgrade** write durability |
| `PERSIST_TO_MAJORITY` | `NOT_BOUNDED` | Write is durable, yet query temporarily misses row | Lesson's opening scenario |
| `PERSIST_TO_MAJORITY` | `REQUEST_PLUS` | Write strongly acknowledged and query waits for index catch-up | Satisfies **two distinct goals**, trading off write and query latency |

This table is a reasoning model; real failure behavior depends on topology, policy, query plans, and failure timing. Do not infer `NONE` definitely loses data or `REQUEST_PLUS` can never time out.

### 7.1. Why must both axes be reviewed separately?

A Product Owner might require:

- Zero loss of confirmed orders under a single Data node failure scenario.
- Right after checkout, the UI immediately shows the right order.
- A 30-day reporting page does not need to wait on every sub-second change.
- Payment transactions never double-charge.

That calls for at least **four measures**, not a single enum: durability, KV/scan consistency, idempotency, and business transactions/workflows.

## 8. KV Get by ID: The Simple Option for Read-After-Write

If `documentId` is known:

~~~java
var saved = orders.insert(
    orderId,
    body,
    insertOptions().durability(DurabilityLevel.MAJORITY)
);

var readBack = orders.get(orderId);
~~~

`get` by ID hits the Data Service and **needs no GSI** to find the record. Once the mutation is committed by the server and the SDK returns success, a KV read from the active owner is the direct path to view the new body.

Conditions/limits:

- Ensure the exact same bucket/scope/collection and ID.
- If using separate **replica reads**, freshness semantics can differ from KV get on active.
- If the previous mutation was **ambiguous**, KV get seeing or not seeing it at one instant does not replace full reconciliation.
- If the document has a very short TTL or another writer modifies/deletes it, results can legitimately change.
- `get` does not automatically verify business transitions or payload fingerprints.

### 8.1. Optimal UX example

After creating an order successfully:

1. API returns `201 Created` with `orderId` and the written order data.
2. Detail page displays the returned payload or calls `GET /orders/{id}` (KV).
3. List view by `status` can use SQL++ `NOT_BOUNDED` per an eventual-update SLA, or `REQUEST_PLUS` when immediate strong consistency is required.
4. UI should distinguish "created order details" from "indexed list view."

Do not force a list page onto `REQUEST_PLUS` unconditionally if users only need to see the new order on a detail screen.

## 9. SQL++ Example: Index for an Order List

Suppose a common query is:

~~~sql
SELECT META(o).id AS id, o.status, o.total, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "ORDER"
  AND o.tenantId = "42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

A candidate index:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`
   (tenantId, status, createdAt DESC)
WHERE docType = "ORDER";
~~~

The `docType = "ORDER"` predicate helps match a partial index. Depending on the plan, the index may need extra fields to avoid fetches or optimize sorting; inspect `EXPLAIN` and real workloads.

**Before blaming index lag, verify a matching index exists and is online.** `REQUEST_PLUS` cannot create a missing index. An index is only logically helpful if the query planner uses it.

### 9.1. SQL++ query with tolerable lag

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

String sql = """
    SELECT META(o).id AS id, o.status, o.total
    FROM `commerce`.`sales`.`orders` AS o
    WHERE o.docType = "ORDER"
      AND o.tenantId = $tenantId
      AND o.status = $status
    """;

var opts = queryOptions()
        .parameters(
            JsonObject.create()
                .put("tenantId", "42")
                .put("status", "PAID")
        )
        .scanConsistency(QueryScanConsistency.NOT_BOUNDED);

var rows = cluster.query(sql, opts).rowsAsObject();
~~~

This example uses Java text blocks (Java 15+) and assumes `cluster` and `JsonObject` are properly imported/configured. Named parameters avoid concatenating user data directly into SQL++.

### 9.2. Query needing writes committed before the request

~~~java
var opts = queryOptions()
        .parameters(
            JsonObject.create()
                .put("tenantId", "42")
                .put("status", "PAID")
        )
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);

var rows = cluster.query(sql, opts).rowsAsObject();
~~~

Only the **query option** changes. The prior mutation's durability does not change and the mutation need not be re-executed.

### 9.3. Query timeouts can occur while waiting for the index

If the Query Service must wait for the index to catch up while the Index Service is slow, a `REQUEST_PLUS` query can exhaust `queryTimeout` or `scanWait` depending on configuration. In that case, diagnose the **Index/Query Service**, rather than just raising `kvDurableTimeout` which belongs to the KV write path.

## 10. Java SDK: MutationResult, MutationToken, and MutationState

When writing through the Couchbase Java SDK, `MutationResult` may contain a `MutationToken`. The token identifies the mutation's position in the per-vBucket change stream; the Java SDK uses it to construct a `MutationState` for query consistency.

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.kv.MutationState;
import com.couchbase.client.java.json.JsonObject;

MutationResult mutation = orders.insert(
    orderId,
    body,
    insertOptions().durability(DurabilityLevel.MAJORITY)
);

var token = mutation.mutationToken()
        .orElseThrow(() ->
            new IllegalStateException(
                "Mutation token unavailable; choose another query strategy"
            )
        );

MutationState state = MutationState.from(token);

var queryResult = cluster.query(
    sql,
    queryOptions()
        .parameters(JsonObject.create()
            .put("tenantId", "42")
            .put("status", "PAID"))
        .consistentWith(state)
);
~~~

**Exact import:** in Java SDK 3.x, `MutationState` lives in `com.couchbase.client.java.kv`, not the `query` package.

### 10.1. Meaning of `consistentWith`

The Query Service must wait for relevant index state to catch up to **the mutation tokens in `state`**. This fits when you only need your own known writes reflected.

### 10.2. Tokens may be absent

`MutationResult.mutationToken()` returns an `Optional`. Applications must handle missing tokens caused by API/version/configuration characteristics. Never call `.get()` blindly and turn that error into "database lost data."

Options when no token is present:

- If the ID is known, use KV get.
- If field-based SQL++ is needed and waiting for the full query timestamp is acceptable, use `REQUEST_PLUS`.
- Evaluate SDK/server version and mutation token capabilities for the environment.
- If the previous write was ambiguous so **no clear MutationResult exists**, use the reconciliation flow instead of fabricating a token.

### 10.3. Do not chain `REQUEST_PLUS` and `consistentWith`

~~~java
// Incorrect API usage: these two modes are mutually exclusive.
queryOptions()
    .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
    .consistentWith(state);
~~~

Choose **one**:

- `REQUEST_PLUS` if you need the query's global timestamp.
- `consistentWith(state)` if you only need the milestone of one or a few known mutations.

### 10.4. Multiple mutations and a single query

If a workflow performs several KV mutations returning tokens, the application can accumulate them into one `MutationState` so the query waits for all of them.

~~~java
MutationState state = MutationState.from(tokenOrder);
state.add(tokenOther);

var rows = cluster.query(
    sql,
    queryOptions().consistentWith(state)
).rowsAsObject();
~~~

Ensure tokens correspond to supported keyspaces/partitions and queries, and remember that a group of independent mutations **does not automatically become a transaction** just by sharing a `MutationState`.

## 11. Visualizing Latency Differences Across Read Strategies

~~~mermaid
flowchart TD
    A["KV mutation acked per durability level"]
    B{"What does the read need?"}
    KV["Read exact ID<br/>KV get"]
    Q1["SQL++ NOT_BOUNDED<br/>No wait for fresh milestone"]
    Q2["SQL++ REQUEST_PLUS<br/>Wait for index at query timestamp"]
    Q3["SQL++ consistentWith(state)<br/>Wait for known tokens"]
    A --> B
    B -->|"Detail by ID"| KV
    B -->|"List tolerating lag"| Q1
    B -->|"List must be fresh per request"| Q2
    B -->|"List must include known writes"| Q3
~~~

| Option | Primary goal | Typical latency/cost |
|---|---|---|
| **KV get** | Read one document by ID | No GSI needed; typically low if Data Service is healthy |
| **SQL++ `NOT_BOUNDED`** | Fast query on existing index | May miss recent mutations |
| **SQL++ `REQUEST_PLUS`** | Index freshness per query timestamp | May wait on DCP/index, increasing p95/p99 |
| **SQL++ `consistentWith`** | Wait for known mutations | Can wait less than `REQUEST_PLUS` under heavy cluster-wide writes |
| **SQL++ without proper index** | Cannot be solved with consistency options | Must fix query/index, not just wait |

Actual latency depends on cluster load, number of indexes, vBucket changes, indexer backlog, and query plans. Never claim `consistentWith` is always faster than `REQUEST_PLUS` without benchmarking.

## 12. Spring Data Couchbase: Mapping and Durability on Entities

Example entity defaulting writes to `MAJORITY`:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(durabilityLevel = DurabilityLevel.MAJORITY)
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String docType;
    private String tenantId;
    private String status;
    private Long total;
    private String createdAt;

    // Constructors and accessors omitted.
}
~~~

`@Document(durabilityLevel = ...)` sets the **default durability level for mutations via Spring Data mapping** on supported versions. It **does not** set query scan consistency.

`@Version` is CAS/optimistic locking, not durability. `@Scope` and `@Collection` identify the keyspace, not index freshness.

### 12.1. Repository `save` and `findById`

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

~~~java
OrderDocument stored = orderRepository.save(order);

OrderDocument again = orderRepository.findById(stored.getId())
        .orElseThrow();
~~~

`findById` takes the KV path by document ID; it needs no GSI to locate the record. When you only need details of the order just saved, this avoids depending on index freshness.

**Precondition:** `OrderDocument` must have suitable getters/constructors; the example omits boilerplate. And production requires the right bucket, scope, collection, and conversion configuration.

### 12.2. Field-derived repository queries take a different path from KV

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
        String tenantId, String status
    );
}
~~~

Derived queries by `tenantId` and `status` typically use SQL++/GSI and are subject to index lag. Do not observe `findById` being fast and fresh and assume `findByTenantIdAndStatus` sees writes immediately too.

### 12.3. Document metadata separates both options

In supported Spring Data Couchbase versions, `@Document` also has `queryScanConsistency`:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.mapping.Document;

@Document(
    durabilityLevel = DurabilityLevel.MAJORITY,
    queryScanConsistency = QueryScanConsistency.NOT_BOUNDED
)
public class OrderDocument {
    // @Id and other fields...
}
~~~

The same annotation holds **two independent attributes**:

- `durabilityLevel`: do writes wait for majority/persistence?
- `queryScanConsistency`: which scan consistency do SQL++ queries generated via Spring Data use?

Do not confuse `@Document.queryScanConsistency` with a bucket-wide SQL++ index consistency; it is metadata for the framework path.

## 13. Spring Data Couchbase: `@ScanConsistency` on Repository Queries

When a derived query needs to wait for indexes to catch up, Spring Data Couchbase provides the annotation:

~~~java
import java.util.List;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<OrderDocument> findByTenantIdAndStatus(
        String tenantId, String status
    );
}
~~~

On this method, the query requests `REQUEST_PLUS` per supported Spring Data version APIs. Other methods can use entity/framework defaults.

**Do not put `@ScanConsistency` on a mutation assuming it raises durability**: it configures the GSI query path, not `@Document.durabilityLevel`.

### 13.1. When should consistency be set at the method level?

Putting a stronger level on one "must see right after write" endpoint is usually far better than forcing **every report/list** in the app to wait on fresh indexes.

Examples:

- `GET /orders?status=PAID` on the post-checkout confirmation screen: may request `REQUEST_PLUS`.
- Admin page listing thousands of historical orders: `NOT_BOUNDED` usually fits if the SLA permits delayed updates.
- `GET /orders/{id}`: KV by ID does not need GSI scan consistency.

### 13.2. Differences with custom SQL++ queries

If a repository uses `@Query` with custom SQL++, check how the framework generates keyspace/type filters, projection mapping, and scan consistency options for your version. A query with the wrong scope or missing predicates cannot be fixed merely with `REQUEST_PLUS`.

### 13.3. Fluent template/query API

In supported Spring Data Couchbase versions, fluent `findByQuery` has `withConsistency(QueryScanConsistency.REQUEST_PLUS)`. Verify the method chain against your actual dependency; illustrative snippet:

~~~java
var found = template.findByQuery(OrderDocument.class)
    .withConsistency(QueryScanConsistency.REQUEST_PLUS)
    .matching(query(where("status").is("PAID")))
    .all();
~~~

This snippet demonstrates **where scan consistency is chosen**, assuming `Query.query`, `Criteria.where`, and a compatible template version are imported. In a real codebase, verify the generated SQL++/mapping and matching index.

## 14. `@ScanConsistency` Does Not Force KV Get to Wait on Index Service

Even if a Spring Data entity or repository is marked `REQUEST_PLUS`:

- **KV `findById`** still fetches documents by ID via the Data Service.
- **SQL++/GSI** methods apply query scan consistency on their respective query paths.
- **`save`** still needs separate durability if business logic requires majority/persistence.

A query annotation cannot turn an entire repository into a durable, globally consistent transactional engine across every API style.

## 15. Spring Data `CouchbaseTemplate.withDurability` Differs from `withConsistency`

Side by side to clarify intent:

~~~java
// MUTATION: write acknowledgment condition.
OrderDocument saved = template
    .upsertById(OrderDocument.class)
    .withDurability(DurabilityLevel.PERSIST_TO_MAJORITY)
    .one(order);
~~~

~~~java
// QUERY: freshness level of the secondary index used for scanning.
var list = template.findByQuery(OrderDocument.class)
    .withConsistency(QueryScanConsistency.REQUEST_PLUS)
    .matching(query(where("status").is("PAID")))
    .all();
~~~

Summary:

| Method | Affects | Does NOT solve |
|---|---|---|
| `upsertById(...).withDurability(...)` | KV mutation going to Data Service | GSI freshness, lost updates if upsert used blindly |
| `findByQuery(...).withConsistency(...)` | SQL++ query and GSI scan | Persistence of prior mutations, duplicate requests |
| `repository.findById(id)` | KV read by ID | Full-text/secondary-index search |
| `repository.findByStatus(status)` | SQL++/index path | Does not automatically wait on index if policy is `NOT_BOUNDED` |

## 16. Query Consistency and Performance: Where Does the Cost Go?

~~~mermaid
flowchart TD
    R["SQL++ SELECT"]
    Mode{"Scan consistency?"}
    Fast["NOT_BOUNDED<br/>Use existing index"]
    Wait["REQUEST_PLUS / AT_PLUS<br/>Wait for DCP/index milestone"]
    Index["Index scan + fetch/aggregate"]
    Reply["Return result or timeout/error"]
    R --> Mode
    Mode --> Fast
    Mode --> Wait
    Fast --> Index
    Wait --> Index
    Index --> Reply
~~~

With `NOT_BOUNDED`, the Query Service uses the existing index snapshot without waiting for DCP to catch up to a new milestone.

With `REQUEST_PLUS`, the query incurs extra cost fetching a vector timestamp and waiting for required indexes to catch up. If an Index Service node is slow, indexes are building/rebalancing, or write bursts occur, wait times can grow and drive tail latency.

With `consistentWith(MutationState)`, the query only requires the milestone of the supplied tokens (per supported semantics), sometimes reducing unnecessary waiting compared to `REQUEST_PLUS`. Still, a matching index and healthy service remain essential.

### 16.1. Raising write durability does not alter query latency predictably

If a `PERSIST_TO_MAJORITY` mutation waited long for storage, the Index Service **might** have caught up by the time the app queries, yet that is merely coincidence due to elapsed time. Never rely on that timing correlation to drop `REQUEST_PLUS` when product requires queries to always catch up.

### 16.2. Set SLAs per endpoint

- KV write p99: measures mutation duration and durability level.
- SQL++ `NOT_BOUNDED` p99: measures current execution, tolerating staleness.
- SQL++ `REQUEST_PLUS` p99: also measures **index catch-up wait time**.
- HTTP p99: measures service + DB + network end-to-end.

Do not track only a single "Couchbase latency" and blame every bottleneck on Data nodes.

## 17. Updates and Deletes: Index Lag Doesn't Just Miss New Records

Suppose a document is currently in `NEW` status:

~~~json
{
  "docType": "ORDER",
  "tenantId": "42",
  "status": "NEW",
  "total": 1490000
}
~~~

The API changes `status` to `PAID` via KV `replace` successfully. Because the `(tenantId, status, createdAt)` index updates asynchronously, during the lag window:

- A `NOT_BOUNDED` query `WHERE status = "PAID"` **may not find** the order yet.
- A query `WHERE status = "NEW"` may still use the stale index entry as a candidate, though actual returned contents depend on query plan/fetch/re-filtering.
- `get(orderId)` from the Data Service already sees the committed body, assuming no other writer modified it.

Never promise that stale GSI always returns the entire old body, since a query might fetch the newer body and re-filter. What is certain is that **index-based query paths may not immediately reflect new mutation states**.

### 17.1. Document deletion and GSI

If `orders.remove(orderId)` returns success at the chosen durability level, the deletion change must also flow over DCP for the index to remove its corresponding entry.

During lag, the index may still hold a candidate entry. The query may need to fetch from the Data Service and handle the missing record; final row behavior depends on covering indexes, query plans, and server version. Never treat "index still holds an entry" as proof that the deletion did not commit.

### 17.2. TTL/expiry and index freshness

When TTL expires, lifecycle eviction invalidates the document. Removal from GSI can experience similar lag, while expiry also follows engine query/fetch semantics.

Three different things:

1. `expiry`: how long the document lives per policy.
2. `DurabilityLevel`: how the prior mutation was acknowledged.
3. `scanConsistency`: how fresh GSI must be when querying.

Do not enable `PERSIST_TO_MAJORITY` to "prevent orders from expiring" or substitute `REQUEST_PLUS` for TTL.

### 17.3. CAS does not make GSI fresh

Spring Data Couchbase's `@Version` and `ReplaceOptions.cas(...)` use CAS to prevent updates based on stale documents.

A `replace` that succeeded after a CAS check still may not be reflected immediately in field-based SQL++ queries. CAS protects **concurrency**, not GSI freshness.

## 18. SQL++ Scan Consistency Is Not Transaction Isolation

Suppose a workflow creates an order and decrements inventory:

~~~text
Mutation 1: insert order::1001
Mutation 2: replace inventory::sku-A1
~~~

If both mutations execute separately, even if both use `PERSIST_TO_MAJORITY` and subsequent queries use `REQUEST_PLUS`, they **do not automatically form a multi-document transaction**. One mutation can succeed while the other fails.

### 18.1. Multi-document atomicity requires a different mechanism

Couchbase Transactions provide atomicity/commit semantics for a group of mutations depending on version and API. Query scan consistency only controls **index update milestones** prior to scanning—it never rolls back a group of writes if one step fails.

### 18.2. After a transaction commits

Once a transaction completes, an index-based query may need scan consistency to ensure committed changes are visible at the desired milestone. Check specific **transaction query APIs and consistency options** when querying inside a transaction, rather than blindly reusing external `QueryOptions`.

### 18.3. Querying with `REQUEST_PLUS` does not create a system-wide snapshot

Across multiple systems such as Couchbase, Kafka, and payment gateways, `REQUEST_PLUS` does not synchronize cross-system state or make all HTTP callers read the same business snapshot. Use saga/outbox patterns, idempotency, and reconciliation when workflows cross database boundaries.

## 19. Ambiguous Write Outcomes: SQL++ Is Not the Primary Decision Tool

A mutation may commit while the client loses the response due to network failure or timeout:

~~~mermaid
sequenceDiagram
    participant App as Order API
    participant Data as Active Data node
    participant Rep as Replica
    participant IDX as Index Service
    App->>Data: INSERT order + MAJORITY
    Data->>Rep: Replicate/confirm
    Rep-->>Data: Conditions met
    Note over Data,Rep: May have committed
    Data--xApp: Response lost
    App->>IDX: SQL++ NOT_BOUNDED search for order
    IDX-->>App: No entry at scan time
    Note over App: Must NOT conclude mutation never happened
~~~

With an ambiguous outcome:

- Without a clear successful `MutationResult`, you may **have no mutation token** to pass to `consistentWith`.
- A `NOT_BOUNDED` query missing a row **does not prove the write failed to commit**.
- Even `REQUEST_PLUS` at a single instant does not replace **pending/late-commit checks, business idempotency, and failure states**.
- Prefer **KV get by stable ID** and compare business fields/fingerprints; if still unclear, keep the request in reconciliation.
- Never generate a new document ID merely because SQL++ returned no rows.

### 19.1. KV readbacks still must be interpreted properly

A `get(id)` not finding a record can happen when a mutation has not committed yet, is pending, aborted, or the document was deleted/expired by another flow. Combined with an ambiguous timeout, a single not-found does not let you conclude "the server definitely did not write and never will."

### 19.2. Stable ID/idempotency key

~~~text
Request: POST /checkout
Idempotency-Key: checkout-abc

Document ID:
tenant::42::checkout::checkout-abc

All HTTP retries still use this ID.
~~~

With `insert`, a retry throwing `DocumentExistsException` may mean the first mutation succeeded. Read the record and cross-check tenant, checkout ID, request fingerprint, and status before returning the existing result.

### 19.3. Tokens are not proof of out-of-database business steps

A mutation token lets a query wait on the index at a known mutation's milestone. It **does not prove** a payment gateway charged exactly once, an email was sent, or multiple documents committed in the same transaction.

## 20. Request-Plus Can Be Slow, Time Out, or Error

With `REQUEST_PLUS`, the Query Service waits for indexes to catch up. Therefore:

- If DCP already caught up before the query, added latency may be small.
- If the Index Service has a backlog, the query may **wait a long time**.
- If the index is offline, the query may **fail**; `request_plus` does not create indexes.
- If the query has a tight deadline, it may **time out while waiting for the index**, even though the prior KV mutation succeeded.
- After failover, indexes may need to roll back/rebuild or await consistent snapshots, altering latency.

### 20.1. Query timeout differs from KV durable timeout

| Timeout/setting | What does it control? |
|---|---|
| `kvTimeout` | Wait time for regular KV operations |
| `kvDurableTimeout` | Wait time for KV mutations with synchronous durability |
| `queryTimeout` | Deadline of SQL++ queries |
| `scanWait` | Wait limit for consistent index scans when supported |
| HTTP/gateway timeout | When caller stops waiting for API response |

**Increasing `kvDurableTimeout` will not fix DCP/GSI backlogs**. Conversely, increasing `queryTimeout` does not turn a prior mutation into `PERSIST_TO_MAJORITY`.

### 20.2. `scanWait` in the Java SDK

~~~java
import java.time.Duration;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

var result = cluster.query(
    sql,
    queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .scanWait(Duration.ofSeconds(2))
        .timeout(Duration.ofSeconds(5))
);
~~~

This illustrates **two query-related deadlines**. Specific numbers are illustrative; tune against real SLAs, SDK/server versions, and Index Service cost. `scanWait` is not a fixed 2-second sleep before querying.

### 20.3. Do not enable `REQUEST_PLUS` on every report

Screens aggregating many document types can run numerous queries and indexes. If all wait on index catch-up under continuous write workloads, latency/throughput and availability can suffer.

A sensible SLA is **"list data may lag by a few seconds"** paired with monitoring, rather than demanding the strongest query mode everywhere without capacity.

## 21. Check the Query Plan Before Blaming Index Lag

Reasons a SQL++ query fails to return expected rows go beyond stale GSIs:

| Cause | Symptom | How to verify |
|---|---|---|
| Wrong bucket/scope/collection | KV ID in keyspace A, SQL++ scans B | Compare full keyspace and SDK Collection |
| Wrong `tenantId`/`status` predicate | Document exists yet does not match | Read body via KV and compare conditions |
| Wrong field type | `"42"` differs from `42`; date string differs from timestamp | Inspect schema/converters |
| Partial index unused | Query missing index's `docType` condition | `EXPLAIN`, align index/query |
| Index not built/online | Query error / no matching index | Inspect Index Service and index state |
| GSI lag | KV is fresh yet `NOT_BOUNDED` query misses it | Compare `REQUEST_PLUS`, query latency, and DCP backlog |
| Spring Data type discriminator | Query adds `_class` mapping condition | Inspect generated SQL++/mapping |
| Different RBAC | KV user has access, query user lacks access | Verify Query/Index and collection permissions |
| TTL/deletion | Document gone on read, index cleanup lagging | Check expiry/tombstones and deletion events |
| Query timeout | `REQUEST_PLUS` waits on index and hits deadline | Inspect error context, query plan, and Index health |

**Never use `REQUEST_PLUS` as a fix for schema bugs or missing indexes.** It only requires indexes to be fresh enough before scanning.

### 21.1. `EXPLAIN` helps identify which index a query uses

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "ORDER"
  AND o.tenantId = "42"
  AND o.status = "PAID";
~~~

Read the plan to see which index is used, whether there is a fetch or covering scan, and whether expensive sorts/filters exist. If a query lacks a valid execution plan, query consistency cannot help it find data.

### 21.2. Index key design affects wait cost

If a collection has many indexes updated by the same write workload, the Index Service must process many updates. Create indexes only for real queries; avoid indexing every field "just in case."

Still, dropping indexes carelessly can break queries or push them onto slower indexes. Use `EXPLAIN` and benchmarks to decide.

## 22. DCP Backlog and Failover: When Is Freshness Hit Hardest?

The Index Service relies on change streams from the Data Service. Conditions that can widen the gap between mutations and index catch-up include:

1. **Write bursts:** sudden spikes creating documents or updating indexed fields.
2. **Index Service short on RAM/CPU/disk:** index update rate falls behind the Data Service.
3. **Slow network between Data and Index nodes:** impacts DCP/projector.
4. **Index builds/rebalance:** moving or rebuilding indexes shifts query serving times.
5. **Node failover/rollback:** Index Service may need to roll back to a consistent snapshot or rebuild, depending on engine/version.
6. **Heavy query workload:** Index Service also serves scans, causing resource contention.
7. **Too many or overly wide indexes:** increases Index Service write amplification.

### 22.1. Watch for index rollbacks after Data node failover

If a Data node fails and a replica is promoted, a GSI may need to recover state consistent with the new Data Service owner. Couchbase provides index snapshot/rollback mechanisms.

In certain post-failover states:

- `NOT_BOUNDED` may briefly read an older index snapshot per documented semantics.
- `REQUEST_PLUS` waits for a consistent snapshot before scanning, at the cost of slower queries or timeouts.

That is why **post-failover data durability** and **immediate post-failover SQL++ freshness** must be tested separately.

### 22.2. Do not add Data replicas to fix an overloaded Index node

Adding Data replicas helps protect mutations in the cluster, yet if the Index Service lacks capacity, GSIs can still lag. Address Index Service resources/index design/query workloads for the real bottleneck.

## 23. Designing APIs to Avoid Immediate GSI Dependency After Writes

A REST example:

~~~text
POST /orders
  - KV insert with RPO-appropriate durability.
  - Return 201 Created with order ID and core details.

GET /orders/{id}
  - KV read by ID (fits confirmation screen).

GET /orders?status=PAID
  - SQL++ backed by GSI.
  - Scan consistency per list page SLA.
~~~

### 23.1. Return newly written data immediately

Right after `POST /orders`, the API can return the validated/written body along with `orderId`. The UI uses that payload to render the receipt without needing to query the full order list.

Benefits:

- Avoids a SQL++ round trip just to re-prove the same record.
- Avoids forcing a large list page to wait on the Index Service.
- Clearly separates **written** from **indexed for search**.

### 23.2. When a list must be more strongly consistent

An admin system that just changed `status` and must see the updated row immediately in a list can use `REQUEST_PLUS` for that follow-up query. Apply it only where needed; measure latency, timeouts, and Index Service load.

### 23.3. CQRS or materialized views are not exempt from consistency trade-offs

If you add a separate read model/queue for lists, that read model's freshness is also **asynchronous** unless backed by a stronger protocol. Never adopt CQRS and assume the read model is always synchronous without proof.

## 24. Reactive API: Two Kinds of Waiting Still Differ

The reactive Java SDK has publishers for KV mutations and SQL++ queries.

Illustrative example:

~~~java
import reactor.core.publisher.Mono;

Mono<?> workflow = orders.reactive()
    .insert(
        orderId,
        orderBody,
        insertOptions().durability(DurabilityLevel.MAJORITY)
    )
    .flatMap(mutation -> cluster.reactive().query(
        sql,
        queryOptions().scanConsistency(
            QueryScanConsistency.REQUEST_PLUS
        )
    ));
~~~

Assumes `orders`, `cluster`, `sql`, and query options are configured. A publisher does not execute automatically without a subscription. The snippet highlights the difference between **waiting on a durable write** and **waiting on GSI catch-up**.

### 24.1. Reactive backpressure does not make indexes catch up automatically

Reactive helps reduce thread blocking and manage concurrency, yet:

- The server still needs time to satisfy the mutation's durability level.
- The Index Service still needs to process DCP to reach the query milestone.
- `Mono.timeout` can cause the caller to stop waiting even if the DB operation committed or the query is still running.
- `retryWhen` on a mutation publisher can re-send side effects if uncontrolled.

### 24.2. Query retries differ from mutation retries

A timed-out read-only `SELECT` may be retried under a safer side-effect policy, though it still incurs cluster cost and possible result shifts as data changes. An `insert/replace` with an ambiguous timeout must **not** be retried blindly.

If retrying SQL++ `REQUEST_PLUS` when an index is not ready yet, use backoff/jitter and a total deadline rather than creating a query storm against the Index Service.

## 25. Measuring Two Different SLOs: Write Durability and Query Freshness

A service may achieve great write p99 while users still see lists update slowly. You need at least two SLI groups:

| SLI | Measurement layer | Explanation |
|---|---|---|
| **KV write p95/p99** | Java SDK/Data Service | Latency until mutation completes per durability |
| **Durability error/ambiguous rate** | SDK/application | Replica state, timeouts, unclear outcomes |
| **Query p95/p99 by scan consistency** | Query Service/application | Cost of SQL++ scan and index wait |
| **Index freshness lag** | Index Service/telemetry | Delay between Data mutation and index catch-up |
| **DCP/indexer backlog** | Data→Index pipeline | Ability to keep up with write rate |
| **Query timeout/`request_plus` wait** | Application/Query metrics | Are index waits breaching SLAs? |
| **Business read-after-write success** | End-to-end API tests | After a successful write, does the right screen show data per contract? |

### 25.1. Define clear start/end markers

Examples:

- `writeLatencyMs`: from SDK mutation start until SDK returns success/exception.
- `indexVisibleLatencyMs`: from KV mutation ack until a field query reflects the mutation; measured in tests with a clear protocol.
- `queryLatencyMs`: duration of SQL++ query per mode.
- `businessConfirmationLatencyMs`: time until user receives accurate order info.

Do not derive `indexVisibleLatencyMs` from a single `sleep(500 ms)` and assume the SLA always holds.

### 25.2. Separate dashboards

To avoid misdiagnosis, split dashboards into:

1. **Mutation/Data:** durability levels, failovers, KV errors, CAS conflicts, latency.
2. **Index/DCP:** queues/backlogs, builds/rebalances, CPU/disk, index availability.
3. **Query:** SQL++ p95/p99, mode, timeouts, query plans.
4. **Business/API:** HTTP latency, orders missing from lists after write, reconciliation, and duplicates.

Exact metric names depend on Couchbase Server/Capella and SDK versions. Never invent an "index lag" metric if your deployment lacks that telemetry; define the measurement method and data source first.

## 26. Runbook for "Write Succeeded, Yet SQL++ Doesn't See It"

A practical procedure:

1. **Collect write evidence:** keyspace, document ID, operation, timestamp, requested durability, and response/exception.
2. **KV read by ID:** verify the document committed along with body/`status`/tenant; if outcome was ambiguous, treat readback as only one reconciliation step.
3. **Compare SQL++ predicates:** bucket/scope/collection, field types, case sensitivity, `docType`, tenant filter, TTL.
4. **Check indexes:** which index can serve the query, online status, does `EXPLAIN` use it?
5. **Cross-check scan consistency:** is the query `NOT_BOUNDED` or `REQUEST_PLUS`? If `REQUEST_PLUS` is tested, what is its wait time/failure?
6. **Inspect Data→Index pipeline:** backlog, health, failover/rebalance, index builds, CPU/disk/network.
7. **Classify the incident:** index freshness, query logic/missing index, KV mutation failure, TTL, permissions, or mapping bug.
8. **Fix at the right layer:** choose KV/get, improve query/index, set appropriate consistency, or increase Index capacity; never arbitrarily alter write durability.
9. **Add tests/alerts:** document the scenario and prevent recurrence.

### 26.1. Quick decision table

| KV get result | SQL++ `NOT_BOUNDED` result | `REQUEST_PLUS` result | Priority direction |
|---|---|---|---|
| Sees right body | Row missing | Sees row | GSI lag under current scan consistency |
| Sees right body | Row missing | Query error missing index | Index/query design, not write durability |
| Sees right body | Row missing | Still missing yet query succeeds | Check predicates, keyspace, mapping, TTL, query plan |
| Not found | Row missing | Row missing | Check mutation response, keyspace, pending/expiry, reconciliation |
| Sees new body | Stale/missing row | Query slow or times out | Index backlog, query timeout, cluster health |

These are triage hints, not an algorithm proving every cause. Concurrent changes can cause results to differ across checks.

## 27. Lab: Observing GSI Freshness Under Control

Practice exercises should run on an **authorized test cluster**—never overload or alter DCP/failover in production.

### 27.1. Preparation

1. Create a bucket/scope/collection or use an existing test keyspace.
2. Configure appropriate replicas and durability; never use persistence levels on unsupported buckets.
3. Create the index needed for the SQL++ query.
4. Ensure the Index Service finished building the index and it is online.
5. Measure KV insert and SQL++ query durations separately.

Index example:

~~~sql
CREATE INDEX ix_orders_status_test
ON `commerce`.`sales`.`orders`
   (tenantId, status, createdAt)
WHERE docType = "ORDER";
~~~

### 27.2. Execute one write–read cycle

~~~text
T0: orders.insert(id, body, durability=MAJORITY)
T1: receive successful MutationResult, save mutation token if present
T2: KV get(id)
T3: SQL++ NOT_BOUNDED WHERE tenantId/status
T4: SQL++ REQUEST_PLUS same predicate
T5: SQL++ consistentWith(MutationState) if token available
T6: record latencies of T2/T3/T4/T5 separately
~~~

`NOT_BOUNDED` **may see the document immediately** if the Index Service caught up quickly. Never treat "could not reproduce lag" as proof that GSI updates synchronously. To test failure modes, generate controlled Index backlog load on a test cluster with a runbook, rather than faking index lag with sleeps.

### 27.3. Observe update states

Test sequentially:

- `insert` a new document; read by ID and by index.
- `replace` status from `NEW` to `PAID`; compare both lists.
- `remove` a document; observe index reflection.
- Set a short TTL on a test document and evaluate lifecycle.
- Stress Query/Index Services under controlled load; measure `REQUEST_PLUS` p99 and timeouts.

### 27.4. Key takeaways

- Higher mutation levels **do not guarantee** index freshness.
- `REQUEST_PLUS`/`consistentWith` control index milestones, not durability.
- KV get fits best when the ID is known.
- Query latency rises when the Index Service must catch up.
- When replicas are insufficient, durability errors are a write-path issue distinct from slow Index Services.

## 28. Case Study A — "New Order Vanished from List"

**Context:** `POST /orders` returns `201` after a `MAJORITY` KV insert. `GET /orders/{id}` sees the right record. `GET /orders?status=NEW` via SQL++ does not see the row immediately.

**Wrong inference:** newly written data was lost because replicas weren't durable.

**Proper investigation:**

1. KV by ID sees the new body, proving the Data Service holds the committed document.
2. `NOT_BOUNDED` SQL++ queries via GSI may not have caught up yet.
3. If the page must show the row immediately, use `REQUEST_PLUS` or `consistentWith` if mutation tokens are available and APIs support it.
4. If the UI only needs confirmation of the newly created order, display a receipt from the `POST` response or KV detail.

**Lesson:** read-your-own-writes UX must not be engineered by cranking up write durability.

## 29. Case Study B — Enabling REQUEST_PLUS Slows Down Lists

**Context:** to fix rare missing-row reports, the app team turns on `REQUEST_PLUS` for **all** order history screens. During peak hours, the Index Service handles heavy mutation volume; query p99 and timeouts spike.

**Remediation:**

1. Identify which endpoints truly require a fresh milestone.
2. Keep `REQUEST_PLUS` for critical read-after-write paths; use `NOT_BOUNDED` on lag-tolerant reports.
3. When only needing mutations from the current request, use `consistentWith(MutationState)` if tokens are retained.
4. Optimize Index Service/index design and queries with `EXPLAIN`.
5. Measure query waits and observed latency instead of setting every query to the strongest mode.

**Lesson:** query freshness also trades off between latency and query availability.

## 30. Case Study C — Strongly Durable Write, Yet SQL++ Still Misses Due to Predicate

**Context:** backend uses `PERSIST_TO_MAJORITY` for orders and `REQUEST_PLUS` when listing, yet SQL++ still returns no records.

**Cause:** entity was saved with `tenantId = "42"` (string) while query passed number `42`, or queried the wrong collection, or partial index predicates mismatched, or Spring Data generated queries added a different discriminator condition.

**Resolution:**

1. Read via KV to inspect exact values and field types.
2. Safely inspect/capture generated SQL++ without logging PII.
3. Run `EXPLAIN` to check keyspace and index plan.
4. Fix mapping/schema/predicates/indexes rather than raising durability or scan wait.

**Lesson:** scan consistency cannot make a wrong predicate return matches.

## 31. Case Study D — Ambiguous Timeout and SQL++ Misses the Row

**Context:** a `MAJORITY` `insert` throws `AmbiguousTimeoutException`. The developer checks using `NOT_BOUNDED` SQL++, sees an empty list, and inserts under a different ID.

**Risk:** the first write may have committed while the index didn't see it yet; the second attempt creates a duplicate. If tied to payment, it can cause double charges.

**Redesign:**

1. Use one stable ID for the same checkout.
2. On ambiguous outcomes, read KV by ID and check fingerprint.
3. If unclear, perform bounded retries with the old ID or route to reconciliation.
4. Never trigger external side effects while state is unconfirmed.
5. When needing SQL++ after a token-bearing commit, pick appropriate consistency without substituting for reconciliation.

**Lesson:** low GSI freshness can amplify the damage of bad retry logic after ambiguous write outcomes.

## 32. Practice Exercises

### Exercise A — Two timelines

Describe the `Data Service → DCP → Index Service → Query Service` path. Why does `insert(..., PERSIST_TO_MAJORITY)` succeeding not prove `WHERE status='PAID'` sees the row?

### Exercise B — Two-axis matrix

Fill in the 2 × 2 table for `NONE`/`MAJORITY` mutations with `NOT_BOUNDED`/`REQUEST_PLUS` queries. State what each mechanism guarantees and does not guarantee.

### Exercise C — Choosing KV or SQL++

After `POST /orders`, the frontend wants to view details by ID. Should it call `repository.findById` or derived query `findByStatus`? Why?

### Exercise D — Java SDK options

Write `cluster.query(...)` with `QueryScanConsistency.REQUEST_PLUS` and explain how `queryTimeout`/`scanWait` differ from `kvDurableTimeout`.

### Exercise E — MutationState

After `MutationResult result = orders.insert(...)`, retrieve `mutationToken()`, build a `MutationState`, and pass `consistentWith`. How should missing tokens be handled?

### Exercise F — Mutually exclusive options

Why must you not set both `scanConsistency(REQUEST_PLUS)` and `consistentWith(state)` on the same Java SDK `QueryOptions`?

### Exercise G — Spring Data entity

Declare `@Document(durabilityLevel=MAJORITY, queryScanConsistency=NOT_BOUNDED)`. Explain which two paths these two fields control.

### Exercise H — Repository

Add `@ScanConsistency(query=REQUEST_PLUS)` to a method listing recently paid orders. Explain why this annotation does not make `repository.save` write more durably.

### Exercise I — Updates and deletes

After a successful `replace(status=PAID)`, `get(id)` sees PAID yet field-based SQL++ does not see it yet. After `remove`, the Index Service may temporarily still hold an entry. Distinguish mutation commit from index cleanup.

### Exercise J — Index errors

`REQUEST_PLUS` repeatedly returns errors or timeouts. Outline an inspection plan: index online, `EXPLAIN`, DCP lag, Index node CPU/disk, query deadlines.

### Exercise K — Ambiguous retries

An insert hits an ambiguous timeout, and a `NOT_BOUNDED` query misses the order. May you insert with a new ID? Draft a reconciliation state machine.

### Exercise L — Performance

In a write-heavy workload, `REQUEST_PLUS` p99 rises while KV write p99 stays steady. Why might adding Data replicas fail to solve this? Which Index Service metrics should be inspected?

### Exercise M — Transactions

Two separate mutations both use `PERSIST_TO_MAJORITY`, followed by a `REQUEST_PLUS` query. Is atomicity between the two records guaranteed? When are Couchbase Transactions required?

### Exercise N — Designing UX

Design a post-checkout receipt API and a status list API with different consistencies so the user experience is accurate without forcing every query to wait on GSI.

## 33. Implementation Checklist

- [ ] Distinguish **KV mutation durability** from **SQL++ GSI freshness**.
- [ ] Understand the Data Service → DCP → Index Service → Query Service pipeline.
- [ ] Never infer that `PERSIST_TO_MAJORITY` makes `NOT_BOUNDED` SQL++ see rows immediately.
- [ ] Never use `REQUEST_PLUS` to replace durability or backup/DR.
- [ ] When document ID is known, prefer KV `get`/`findById` for read-after-write.
- [ ] When querying by fields, ensure a matching online GSI and sound `EXPLAIN` plan.
- [ ] Choose `NOT_BOUNDED` for lag-tolerant screens, `REQUEST_PLUS` for screens needing query timestamps.
- [ ] When suitable tokens exist, use `consistentWith(MutationState)` for read-your-own-writes.
- [ ] Never chain `consistentWith` with `scanConsistency(REQUEST_PLUS)` on the same `QueryOptions`.
- [ ] Handle absent `mutationToken()` without fabricating tokens.
- [ ] In Spring Data, separate `@Document.durabilityLevel` from `@Document.queryScanConsistency`.
- [ ] Scope `@ScanConsistency`/template query options carefully rather than strengthening every query indiscriminately.
- [ ] Distinguish `kvDurableTimeout` from `queryTimeout` and `scanWait`.
- [ ] On ambiguous mutations, never use stale SQL++ as proof a write failed.
- [ ] Use stable IDs, fingerprints, CAS/idempotency, and reconciliation for critical writes.
- [ ] Do not confuse GSI replicas with Data replicas.
- [ ] Measure KV write p95/p99 and SQL++ query p95/p99 per consistency mode separately.
- [ ] Monitor Index Service backlogs, DCP, index builds/rebalance, and failover/rollbacks.
- [ ] Check TTL, schema, RBAC, keyspace, and query predicates before blaming lag.
- [ ] Run integration/failure tests in authorized environments; never hard-failover production to learn.
- [ ] Maintain backup/DR and business workflows outside index freshness scope.

## 34. Summary

**Durable writes and fresh indexes are two different guarantees.** The Couchbase Data Service processes KV mutations and returns success per `DurabilityLevel` once effective active/replica/persistence conditions are met. The Index Service ingests changes via DCP to update GSIs asynchronously; hence a `NOT_BOUNDED` SQL++ query may not yet reflect a committed mutation, even if that mutation used `PERSIST_TO_MAJORITY`.

When the ID is known, use **KV get / repository `findById`** for read-after-write. When field-based SQL++ is needed, choose `REQUEST_PLUS` to wait for indexes at the query timestamp or `consistentWith(MutationState)` to wait for known mutation tokens. Those aid **query freshness**, without raising write replication/persistence levels.

In **Spring Data Couchbase**, `@Document(durabilityLevel = ...)` and `@ScanConsistency` or `queryScanConsistency` govern **two separate code paths**. Proper design considers durability, GSI index design, query SLOs, timeouts, CAS, idempotency, transactions, and recoverability together. If a mutation times out ambiguously, never use the temporary absence of a SQL++ row to create a new order; use stable IDs and reconcile.

## Official References

1. [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): Sync Writes, majority/persistence, and write outcomes.
2. [Couchbase Server — Index Lifecycle](https://docs.couchbase.com/server/current/indexes/index-lifecycle.html): DCP/projector, asynchronous GSI updates, and index scans.
3. [Couchbase Server — Index Availability and Performance](https://docs.couchbase.com/server/current/indexes/index-replication.html): `not_bounded`, `request_plus`, `at_plus`, and index rollbacks after failover.
4. [Couchbase Java SDK — SQL++ Query](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryOptions`, scan consistency, `consistentWith`, and `scanWait`.
5. [Couchbase Java SDK — QueryOptions API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryOptions.html): mutual exclusivity between `scanConsistency` and `consistentWith`.
6. [Couchbase Java SDK — MutationState API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutationState.html): collecting `MutationToken`s.
7. [Spring Data Couchbase — @Document API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/Document.html): `durabilityLevel` and `queryScanConsistency`.
8. [Spring Data Couchbase — @ScanConsistency API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/ScanConsistency.html): repository query scan consistency.
9. [Spring Data Couchbase — Fluent FindByQueryWithConsistency API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ExecutableFindByQueryOperation.FindByQueryWithConsistency.html): `withConsistency` for query templates.

Examples rely on current APIs/documentation; before applying, cross-check against your project's **Spring Data Couchbase, Couchbase Java SDK, Couchbase Server/Capella versions, and bucket/index topology**. This lesson teaches implementation and testing concepts; it does not replace dedicated Content QA or performance testing.

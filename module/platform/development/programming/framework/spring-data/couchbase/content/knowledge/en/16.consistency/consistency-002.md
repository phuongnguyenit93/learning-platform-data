# NOT_BOUNDED and REQUEST_PLUS in Spring Data Couchbase SQL++ Queries

## 1. The Problem to Solve

In a **Spring Data Couchbase** application, after successfully writing a document, two read calls can deliver different experiences:

~~~java
// Read by known document ID.
orders.findById("order::o-1001");

// Find orders by a field in JSON.
orders.findByCustomerId("customer-42");
~~~

The first call typically uses **Key–Value (KV)** by ID. The second call typically generates a **SQL++** query and uses a secondary index. Because the index is updated from data mutations, it can lag behind the source document content. Thus the application must decide: **is it acceptable to query an index that has not yet caught up with recent changes, or must it wait for the index to update?**

Two key scan consistency levels address this choice:

- **`NOT_BOUNDED`:** does not force the query to wait for the index to update to the latest mutation watermark before scanning.
- **`REQUEST_PLUS`:** forces the query to wait for relevant indexes to catch up to a watermark of mutations that occurred before the query started per Couchbase semantics, and then scan.

This lesson belongs to the **Consistency** chapter in the **SPRING_DATA_COUCHBASE** module. The focus is on properly understanding **the mechanics, trade-offs, and how to choose between these two levels** when using SQL++, Repository, CouchbaseTemplate, or the Java SDK.

### Learning outcomes

After this lesson, you can:

1. Explain why a `NOT_BOUNDED` query can temporarily miss a newly written document.
2. State accurately what `REQUEST_PLUS` guarantees regarding **index freshness**, and what it **does not** guarantee.
3. Write parameterized SQL++ queries and call the Couchbase Java SDK with `QueryScanConsistency.NOT_BOUNDED` or `REQUEST_PLUS`.
4. Choose consistency for confirmation screens, order history, reports, and sensitive state-check operations.
5. Design non-flaky integration tests and measure index wait cost.
6. Distinguish scan consistency from CAS, TTL, durability, transactions, and reactive APIs.

## 2. Running Scenario: An Order Disappears from the List Right After Creation

Suppose we store Orders in:

~~~text
Bucket:      shop
Scope:       sales
Collection:  orders
Document ID: order::o-1001
~~~

JSON body:

~~~json
{
  "customerId": "customer-42",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 259000
}
~~~

The application performs:

1. `OrderRepository.save(order)` returns success.
2. The controller redirects the user to the **Order History** page.
3. The page calls `findByCustomerId("customer-42")`.
4. For a short time, the list may not yet contain `order::o-1001`.
5. Moments later, a query with the same condition sees the Order.

This can be **secondary index update lag**, not necessarily that the `save` operation was lost. What needs checking is the **read path** and the query's **scan consistency**.

~~~mermaid
sequenceDiagram
    participant A as Spring API
    participant D as Data Service
    participant I as Index Service
    participant Q as Query Service
    A->>D: Save order::o-1001
    D-->>A: Write succeeded
    A->>D: KV get(order::o-1001)
    D-->>A: Order already exists
    Note over D,I: Index may be catching up with the mutation
    A->>Q: SQL++ WHERE customerId = ...
    Q->>I: Scan secondary index
    I-->>Q: Index result at scan time
    Q-->>A: May miss newly created Order
    D-->>I: Mutation is reflected in the index
~~~

The diagram above shows a **possibility**. On an idle cluster, the index may update fast enough that the default query also sees the Order right away; there is no rule saying a `NOT_BOUNDED` query *must* return stale results.

## 3. Understanding Three Data Layers Before Choosing Consistency

### 3.1. Source document

A document is identified by **bucket + scope + collection + metadata ID**. A KV `get` reads by a specific key without needing a secondary index to locate that exact document.

### 3.2. Secondary index

SQL++ can filter `customerId`, `status`, or `createdAt` even without knowing document IDs beforehand. A secondary index helps the Query Service locate matching keys/documents without unnecessary broad scans. An index maintains its own update state separate from writes to the source document.

### 3.3. Query Service

The Query Service plans and executes SQL++. When scan consistency is requested, it must check the progress of the relevant indexes before scanning. It is not the Java Repository itself that decides whether a new document is already in the index.

| Access path | What is known upfront? | Secondary index needed? | Primary consistency question |
| --- | --- | --- | --- |
| KV `get(id)` | Exact document ID | No | Which KV data path is being read? |
| SQL++ `WHERE customerId = ...` | JSON field value | Usually has a suitable index | Up to what point has the index reflected mutations? |
| SQL++ `WHERE status = ...` | Business status | Usually needs a secondary index | Could the filter be affected by stale index state? |
| Search/FTS | Keywords and search query | Separate Search index | Search indexes have their own consistency mechanisms |

**The scope of this lesson is SQL++ using an index**, not every type of read in Couchbase. Some SQL++ plans may use other access mechanisms; inspect `EXPLAIN` to see the actual execution path.

## 4. NOT_BOUNDED: Query Does Not Wait for the Index to Catch Up with Latest Writes

`NOT_BOUNDED` is a common SQL++ scan consistency mode when no requirement is set to wait for a fresher index. Accurate understanding:

> The query can use the current state of the index without waiting for the index to finish processing recent mutations that occurred before the query started.

It is **not**:

- A request to "only return stale data".
- A guarantee that "results will always be stale".
- A command disabling all other consistency guarantees in Couchbase.
- A way to force the database to ignore changes already present in the index.

### 4.1. Advantages

- Avoids the time spent waiting for the index to catch up to a new bound at the start of the query.
- Suits workloads that tolerate an observable amount of delay.
- Can reduce end-to-end latency when the Index Service is busy processing mutations.

### 4.2. Limitations

- A newly inserted Order may **not yet appear** in queries by `customerId`.
- An Order whose `status` was just changed may still match the old index condition or not yet match the new condition.
- A deleted document may leave traces in the index for a period of time; final results also depend on whether the engine must fetch the source document.

Whether a query uses a covering index or fetches the current document can produce different specific manifestations. Therefore, do not claim that every `NOT_BOUNDED` query will return the full old JSON body; what matters is that **the set of IDs/rows and filter conditions depend on index freshness**.

### 4.3. Suitable examples

- Reports or dashboards that do not need to reflect mutations occurring every millisecond.
- Suggestion lists or statistics refreshed periodically.
- Order history pages that tolerate refreshing, while the confirmation page displays the saved Order by ID.
- Queries serving exploratory experiences whose results are not used as the sole basis for competitive write decisions.

## 5. REQUEST_PLUS: Waiting for the Index to Reach a Suitable Data Bound Before Scanning

`REQUEST_PLUS` instructs the Query Service to wait for relevant indexes to catch up with mutations up to a bound determined when the query starts, and only then scan. As a result, the query can see mutations **acknowledged before the request's consistency bound** within the scope guaranteed by Couchbase.

~~~mermaid
sequenceDiagram
    participant A as Spring API
    participant D as Data Service
    participant I as Index Service
    participant Q as Query Service
    A->>D: Write new Order
    D-->>A: Mutation acknowledged
    A->>Q: SQL++ with REQUEST_PLUS
    Q->>I: Wait for index to catch up to request bound
    Note over Q,I: May have to wait if index lags
    D-->>I: Update from mutation
    I-->>Q: Required bound reached
    Q-->>A: SQL++ query result
~~~

### 5.1. Advantages

- Simple way to request higher query freshness than default, even when the application does not hold mutation tokens.
- Useful for "write then immediately find by field" flows if product requirements cannot accept temporarily missing results.
- Applied directly on queries with specific needs, without having to switch the entire system to one global policy.

### 5.2. Trade-offs

- The query may **wait on the Index Service**, increasing response time.
- If the index is under heavy load, catching up, errored, or not ready, the query can become slow or **time out**.
- Enabling it for every request can add unnecessary index-waiting pressure.
- Does not substitute for a good query plan, suitable secondary indexes, and capacity planning.

### 5.3. What REQUEST_PLUS does not promise

- Does not lock the database or prevent other mutations from happening concurrently.
- Does not create an immutable snapshot at the exact time the Order was written.
- Does not turn a series of `save` calls into a **multi-document transaction**.
- Does not protect against **lost updates** when two requests read the same state and overwrite — that is a CAS/conditional-write problem.
- Does not automatically create missing indexes.
- Does not turn a SQL++ query into a Search/FTS query with identical consistency.
- Does not guarantee the user is authorized to view the document; authorization must still be enforced by the system.

## 6. Direct Comparison Table

| Question | NOT_BOUNDED | REQUEST_PLUS |
| --- | --- | --- |
| Actively waits for index to catch up with new mutations before scanning? | No | Yes, up to the appropriate request bound |
| Can miss a newly acknowledged insert? | Possibly | For mutations within the guaranteed bound and a valid query, the index must catch up before scanning |
| Can return state from a mutation **after** the query started? | Possibly | Also possible; does not create a single-point-in-time snapshot |
| Reduces likelihood of encountering index lag in results? | Not its goal | Yes, by waiting for the index |
| Index waiting overhead | Usually lower | Can increase significantly |
| When index backlog is large | May return faster, with less fresh results | May wait a long time or time out |
| Suitable for delay-tolerant reports | Usually yes | Only needed when freshness SLA is high |
| Suitable for list query right after write that must see that write | Risky | Usually a suitable choice |
| Resolves concurrent overwrite bugs? | No | No |
| Replaces transactions/durability? | No | No |

### 6.1. A timeline illustrating both choices

~~~text
T0  New Order written successfully via KV
T1  Active KV already has the Order
T2  Secondary index still lacks an entry for the Order
T3  Query A: NOT_BOUNDED -> may return a list missing the Order
T4  Query B: REQUEST_PLUS -> waits for index to be fresh enough
T5  Index processes the Order mutation
T6  Query B scans -> can return the Order in the matching list
~~~

T3/T4/T5/T6 **illustrate ordering**, not real-world latency bounds. If a subsequent mutation changes `customerId` or deletes the Order, a query after the index catches up may reflect the newer state rather than a historical snapshot at T0.

## 7. Data Structure and Secondary Index for Examples

Suppose we store multiple Orders in collection `shop.sales.orders`; each body has:

~~~json
{
  "customerId": "customer-42",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 259000
}
~~~

A recent-list query:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt, o.totalVnd
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

A starter secondary index:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

The query uses a **named parameter** `$customerId` to avoid concatenating inputs directly into the SQL++ string.

**Important notes:**

1. The collection, Query/Index permissions, and an actually ready index must exist before testing.
2. The index in the example is a starting option; SQL++ generated by Spring Data may add type/discriminator conditions and different projections.
3. Use `EXPLAIN` to inspect the query plan. Do not assume an index will be used merely because it exists.
4. `createdAt` in the example is a field written by the application in a consistent format (such as UTC ISO 8601); it is not automatically present in every JSON document.
5. `REQUEST_PLUS` only addresses the index update bound; it does not fix logically wrong queries or inefficient index designs.

### 7.1. Checking the plan

~~~sql
EXPLAIN
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = "customer-42"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

When analyzing, check whether the index scan follows the expected path, whether there are unnecessary data fetches, heavy sorts, or wide scans. Consistency mode does not replace optimizing `WHERE`/`ORDER BY`.

## 8. Setting Scan Consistency with the Couchbase Java SDK

In Java SDK 3.x, you can configure per-query consistency using `QueryOptions.scanConsistency(...)` with `QueryScanConsistency`.

The following example assumes `Cluster` is already configured and lifecycle-managed in Spring Boot; do not create a `Cluster.connect(...)` per request.

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public class OrderQueryGateway {
    private static final String SQL = """
        SELECT META(o).id AS documentId,
               o.customerId, o.status, o.createdAt
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.customerId = $customerId
        ORDER BY o.createdAt DESC
        LIMIT 20
        """;

    private final Cluster cluster;

    public OrderQueryGateway(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult listNotBounded(String customerId) {
        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(
                        QueryScanConsistency.NOT_BOUNDED);

        return cluster.query(SQL, options);
    }

    public QueryResult listRequestPlus(String customerId) {
        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(
                        QueryScanConsistency.REQUEST_PLUS);

        return cluster.query(SQL, options);
    }
}
~~~

Key points:

- Both methods execute **the same SQL++ statement**, differing only in scan consistency.
- `NOT_BOUNDED` can be used to state the default choice explicitly; in many cases, omitting scan consistency corresponds to this same default level.
- `REQUEST_PLUS` only changes the index freshness requirement; it does not change `WHERE`, `LIMIT`, access permissions, or transactions.
- The SDK returns `QueryResult` and rows can be read via `rowsAsObject()`. It does not automatically apply all Spring Data entity converters.
- Java text blocks require a supporting JDK. Verify version compatibility across Spring Boot, Spring Data, Java SDK, and Couchbase Server when applying this code.

### 8.1. Varying policy by use case

You should not apply a global setting "every query is REQUEST_PLUS" without understanding the workload. The persistence layer can express intent via method names or an internal policy parameter:

~~~java
public enum OrderListFreshness {
    ACCEPT_INDEX_LAG,
    WAIT_FOR_REQUEST_BOUNDARY
}
~~~

A service can select the policy from **business requirements**, not from arbitrary user input:

~~~java
public QueryResult listOrders(
        String customerId, OrderListFreshness freshness) {

    if (freshness == OrderListFreshness.WAIT_FOR_REQUEST_BOUNDARY) {
        return gateway.listRequestPlus(customerId);
    }
    return gateway.listNotBounded(customerId);
}
~~~

The code above illustrates service logic; it assumes `gateway` is injected and authorization checks are always enforced before returning data. Do not allow arbitrary clients to toggle resource-intensive policies without load controls.

## 9. How Do Spring Data Repository and CouchbaseTemplate Relate?

At the Spring Data Couchbase level, a Repository may define:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerId(String customerId);
}
~~~

- `findById("order::o-1001")` usually goes via KV.
- `findByCustomerId("customer-42")` usually generates SQL++ by field and requires an index.
- `save(order)` performs a mutation based on mapping/entity state and supported options.

**Being in the same Repository does not mean every method has the same consistency.** The KV path and index queries differ right at the Couchbase layer.

`CouchbaseTemplate` supports flexible entity/query operations but still relies on the Couchbase SDK and Query Service when SQL++ is needed. APIs for configuring scan consistency at the Spring Data layer **can vary by version**; consult the exact documentation instead of assuming an annotation or method name matches the SDK.

A clear implementation option when `REQUEST_PLUS` is needed for one specific feature is:

1. Use Repository for CRUD and common derived queries.
2. Add a **query gateway** using the SDK as shown in section 8 to serve use cases requiring a fresher index.
3. Use appropriate DTOs/projections; if full entities are needed, apply mapping consistent with Spring Data or read by ID.
4. Write integration tests against a real Couchbase instance to confirm queries return the right data and mapping.

If your stack allows setting query scan consistency in Template or Repository configuration, you can use it directly, but you must **verify the version and scope of application**. Do not claim an SDK option exists verbatim by the same name in every Spring Data API.

## 10. Index Freshness Is Not the Same as Read-After-Write via KV

A simple flow:

~~~java
OrderDocument saved = orders.save(newOrder);

// Need to show details of one exact order: already have the document ID.
OrderDocument confirmed = orders.findById(saved.getId())
        .orElseThrow();

// Need history of multiple orders by customerId:
List<OrderDocument> history =
        orders.findByCustomerId(saved.getCustomerId());
~~~

The first case can use the **saved entity** or KV read by ID; there is no need to route through a secondary index query to "confirm" the existence of a specific document.

The second case requires a field query and must ask: "Must the list include every mutation that was just acknowledged?" If yes, consider `REQUEST_PLUS` or a compatible mutation-based consistency mechanism; if no, `NOT_BOUNDED` may be reasonable.

### 10.1. A UX design that avoids unnecessary index waits

~~~mermaid
flowchart TD
    A["POST /orders"] --> B["Save Order via KV"]
    B --> C["Return order ID + saved representation"]
    C --> D["Confirmation page immediately shows Order"]
    D --> E["Order history loads separately via SQL++"]
    E --> F{"Must history sync instantaneously?"}
    F -->|Yes| G["REQUEST_PLUS / appropriate policy"]
    F -->|No| H["NOT_BOUNDED + clear refresh/UX"]
~~~

Only use high index consistency when it genuinely guarantees a product requirement. Returning the saved representation immediately also avoids a round trip re-reading a document the service just wrote, if the returned data is already sufficient and authoritative.

## 11. Where Does REQUEST_PLUS Performance Cost Come From?

SQL++ response time can be viewed as the sum of several components:

~~~text
Query time
   = connection and request transmission time
   + wait for index to reach required consistency
   + scan/fetch/sort/project results time
   + result transfer time back to client
~~~

**`REQUEST_PLUS` can increase the index-waiting portion**. If mutation rates are high, the Index Service is building/recovering indexes, or the machine lacks CPU/RAM, this wait can grow long and hit timeouts. A `NOT_BOUNDED` query can complete sooner, at the risk of less fresh data.

### 11.1. Factors that increase latency

| Factor | Possible impact | How to observe |
| --- | --- | --- |
| High mutation rate | Index develops a backlog | Monitor index mutation backlog/lag |
| Many indexes on the same collection | Index update cost rises | Audit redundant indexes, Index Service resources |
| Poor query plan | Heavy scan/sort/fetch even after consistency is met | `EXPLAIN`, query metrics |
| Large documents, wide projections | Increased data transfer and decoding | Row size, network, application |
| Index not ready or errored | Query waits/errors/times out | Index state and logs |
| Low timeout/query budget | REQUEST_PLUS fails easily when waiting | P95/P99, timeout/error rate |
| Funneling all requests to REQUEST_PLUS | System pays unnecessary consistency overhead | Categorize traffic by endpoint |

Do not compare only a single dev call. Measure **p50/p95/p99**, throughput, and error rates under representative background writes.

### 11.2. REQUEST_PLUS is not a way to optimize a query slow from a missing index

If `WHERE customerId = ...` lacks a reasonable index, or the query has to sort millions of rows, turning on `REQUEST_PLUS` does not solve the bottleneck. A sensible optimization order:

1. Verify keyspace/query/result business correctness.
2. Check indexes, `EXPLAIN`, and projection/pagination.
3. Measure latency with zero/low contention.
4. Choose consistency according to the freshness SLA.
5. Re-measure under write load and evaluate timeouts.

## 12. Time-Boundary Details: REQUEST_PLUS Does Not Lock Subsequent Writes

Suppose changes happen as follows:

~~~text
T0: Write Order A (status = CREATED) succeeds
T1: Query Q starts with REQUEST_PLUS
T2: Another request updates Order A to CONFIRMED
T3: Query Q completes
~~~

`REQUEST_PLUS` requires the index to be fresh up to **the bound of request Q** per Couchbase semantics. It does not block the operation at T2 and does not force the query to return the exact state at T0 or T1. Results can reflect newer mutations depending on index scan timing and query plan.

Do not confuse three concepts:

- **Index freshness:** up to what point has the index caught up?
- **Snapshot/transaction isolation:** what set of states does a group of reads see inside a transaction?
- **Optimistic concurrency:** was my write conflicted by a concurrent modification?

`REQUEST_PLUS` addresses the first issue; it does not automatically solve the other two.

## 13. REQUEST_PLUS Can Still Not Return the Row You Expect

A query with `REQUEST_PLUS` does not mean "the row business expects is guaranteed to appear". Check these causes:

1. **Wrong `WHERE` condition:** the Order actually changed `customerId` or `status` so it no longer matches.
2. **Wrong keyspace:** the repository points to `shop.sales.orders` while SQL++ queries `shop._default._default`.
3. **Wrong field format:** stored `createdAt` has a different type/syntax for comparison.
4. **`LIMIT`/`ORDER BY`:** the matching document exists but falls outside the 20 newest rows.
5. **Type discriminator:** a Spring Data query adds an entity type condition that raw SDK documents lack.
6. **Authorization/tenant filter:** the request is not allowed to view the document or the filter intentionally excludes it.
7. **Index not ready/timeout:** the query did not execute successfully; errors must not be interpreted as an empty list.
8. **Mutation after query bound:** the document was deleted or changed status before the query returned results.
9. **Results from application-layer cache:** the cache returned stale data even though the underlying query has different consistency.

Proper debugging does not stop at "tried REQUEST_PLUS and still missing". Log correlation ID, document key (if policy permits), keyspace, query plan, consistency mode, row count, and errors to pinpoint the cause.

## 14. NOT_BOUNDED Does Not Solve Uniqueness Under Contention

A dangerous example:

~~~text
Request A: SQL++ WHERE email = "user@example.com" -> no rows
Request B: SQL++ WHERE email = "user@example.com" -> no rows
Request A: insert Customer with ID customer::A
Request B: insert Customer with ID customer::B
~~~

If email must be unique, even if both queries execute with `REQUEST_PLUS` and are completely fresh at each query's time, **the two requests can still race between the check step and the insert step**. Scan consistency does not turn "check then write" into an atomic operation.

The solution must be designed on the **write path**:

- Use a unique normalized email identifier/mapping key and a conditional insert operation.
- Or a transaction/write logic with suitable boundaries if multiple documents must change.
- Define clear idempotency and conflict-handling policies.
- Do not use a lagging index query as the sole authority deciding "no record exists yet".

**For the same reason, do not use `REQUEST_PLUS` in place of CAS** when updating Order status or deducting inventory.

## 15. Relationship to CAS, Durability, TTL, and Transactions

| Mechanism | Question it solves | Relationship to NOT_BOUNDED / REQUEST_PLUS |
| --- | --- | --- |
| **CAS / `@Version`** | Has anyone modified the document since I read it? | Independent of secondary index freshness |
| **Durability** | At what level is the mutation durably acknowledged? | Durable writes do not force default queries to see them immediately |
| **TTL / expiry** | Under what lifecycle is the document considered expired? | Query indexes lag in reflecting expiry; session validation should rely on the primary source |
| **Transaction** | Within what boundaries do multiple data operations commit/rollback? | Commit does not by default make all queries/indexes instantaneously synchronized |
| **Replica reads** | Which replica is read and how fresh is it? | Different from SQL++ index scan consistency |
| **Search/FTS** | With what freshness does the Search index return hits? | Has its own consistency API/semantics; do not apply SQL++'s REQUEST_PLUS verbatim |

### 15.1. CAS does not improve index freshness

If two requests read an Order at CAS `C1`, one writes successfully changing CAS to `C2`, and the other may be rejected when writing with CAS `C1`. That mechanism protects against lost updates; it **does not** substitute for the `status` index catching up with the written mutation.

### 15.2. Durability does not replace scan consistency

Increasing durability may require durable persistence or replication confirmation per policy. It **does not** mean the secondary index has already scanned the mutation at the exact moment the mutation is ACKed. If business logic requires querying right after writing, you still need to consider the read pattern and consistency.

### 15.3. TTL and sessions

A session document has expiry metadata. Once expired, KV reads by key must obey expiry semantics; do not validate sessions solely with field-based SQL++ queries when indexes may lag. A JSON field `expiresAt` added by the application **does not automatically activate** Couchbase TTL.

### 15.4. Multi-document transactions

Suppose creating an Order and deducting Inventory must succeed together. Enabling `REQUEST_PLUS` for list queries does not turn two write operations into a transaction. You need Couchbase transactions compatible with your stack or a custom compensating workflow. Understand transaction boundaries, retries, and behavior when commit outcomes are ambiguous.

## 16. When to Consider Mutation-Token Consistency?

Alongside `NOT_BOUNDED` and `REQUEST_PLUS`, the SDK may support instructing a query to wait for **specific mutations** expressed via a token/state, typically corresponding to the `at_plus` mechanism.

Conceptual example:

~~~text
KV upsert(Order A) -> token A
KV upsert(Order B) -> token B
           |
           v
      MutationState(A, B)
           |
           v
SQL++ query consistentWith(state)
           |
           v
Wait for index up to at least the known mutations
~~~

Mental distinction:

- **`REQUEST_PLUS`:** wait for the index to catch up to a general request bound (no need to retain tokens in the application).
- **Mutation-based consistency:** require the index to already include **specific mutations** known to the application.

When writing with the Java SDK, check how to create `MutationState`, obtain tokens from mutation results, and call `consistentWith(...)` in your exact version. When only using `repository.save(...)`, the abstraction might not directly return the token needed for this use case. Do not invent Spring Data APIs without verifying.

This lesson focuses on the two choices `NOT_BOUNDED` and `REQUEST_PLUS`; mutation-based consistency is a related option when requirements only need to see known writes without waiting on all other mutations.

## 17. Integration Testing Both Consistency Modes

A valuable test must run against **a real Couchbase instance or equivalent environment** with ready secondary indexes. Mocking the Repository cannot verify index freshness.

### 17.1. Designing a non-flaky test

Steps:

1. Create a new Order document via KV with a random customerId.
2. Read it back by ID via KV, confirming the mutation succeeded.
3. Query by customerId with `NOT_BOUNDED`; **record the result**, but do not assert it must lack the Order.
4. Query the same condition with `REQUEST_PLUS`; verify the newly created Order appears when the query succeeds and no other mutation removes it.
5. Measure the timing of both queries across multiple runs and under controlled write load.
6. Clean up test data in `finally` or teardown.
7. Verify indexes/query plans are properly prepared.

Because the Index Service can process mutations very quickly, the test below has a **flawed mindset**:

~~~text
Write Order
Query NOT_BOUNDED
assert Order DOES NOT appear  // Flaky: the index may have caught up in time
~~~

`NOT_BOUNDED` **allows** an unrefreshed index; it does not **require** stale results.

### 17.2. Integration test example with Spring Boot and the SDK

Assume Spring Test has configured a `Cluster` bean, the `shop.sales.orders` collection, and a secondary index satisfying the customerId predicate:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderConsistencyIT {
    @Autowired
    private Cluster cluster;

    @Test
    void requestPlusSeesAcknowledgedInsert() {
        Collection orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");

        String id = "order::it-" + UUID.randomUUID();
        String customerId = "customer-it-" + UUID.randomUUID();

        String sql = """
            SELECT META(o).id AS documentId
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            """;

        boolean inserted = false;
        try {
            orders.insert(id, JsonObject.create()
                    .put("customerId", customerId)
                    .put("status", "CREATED"));
            inserted = true;

            // KV path: no need to wait for secondary index.
            orders.get(id);

            // SQL++ path: require index to catch up to query's bound.
            QueryResult result = cluster.query(
                    sql,
                    queryOptions()
                            .parameters(JsonObject.create()
                                    .put("customerId", customerId))
                            .scanConsistency(
                                    QueryScanConsistency.REQUEST_PLUS)
            );

            assertTrue(result.rowsAsObject().stream()
                    .anyMatch(row ->
                            id.equals(row.getString("documentId"))));
        } finally {
            if (inserted) {
                orders.remove(id);
            }
        }
    }
}
~~~

This is a **structural template** to expand into a complete test; before copying and running, prepare fixtures, indexes, Query permissions, handling of uncertain insert/delete outcomes on timeout, and JUnit/Spring Test dependencies. The `finally` block deletes only when the application received insert acknowledgment; a real test suite should have an independent fixture cleanup mechanism to handle documents that may have been written when the client did not receive an ACK. For production, tests must run in an isolated environment.

### 17.3. Measuring latency properly

You can measure timing directly around each `cluster.query(...)` on the SDK, along with:

- Consistency mode.
- Query ID/correlation ID via tracing.
- Query plan/index used.
- Total duration, query metrics when available, and Index Service status.
- Mutation rate during measurement.
- Number of timeouts, retries, and row count.

From a single short measurement alone, you cannot conclude "REQUEST_PLUS is always slower by X milliseconds"; index lag depends on load and conditions.

## 18. Troubleshooting: Seen by ID Read, Not Yet Seen by SQL++

| Symptom | Check first | Direction to resolve |
| --- | --- | --- |
| `findById` sees new Order, `findByCustomerId` does not | Query mode, keyspace, index freshness | Choose REQUEST_PLUS when needed, or display saved Order |
| REQUEST_PLUS is slow | Mutation backlog, Index Service, timeout | Measure wait time, add capacity/adjust policy |
| REQUEST_PLUS errors with missing index | Query plan, index build/state, permissions | Create/verify index on the right collection |
| REQUEST_PLUS succeeds yet misses Order | `WHERE`, `LIMIT`, `ORDER BY`, discriminator, concurrent mutation | Check body/ID, query logic, and source state |
| Deleted Order still returns a hit on query | Index has not reflected deletion, query plan | Do not use stale index query for write/authorization decisions |
| Logged-out session still found by field search | Improper session access path | Validate by key/expiry and revoke state |
| Duplicate Order created after retry | Ambiguous timeout, missing idempotency | Generate idempotency key, check by key before reprocessing |
| SQL++ slow even with NOT_BOUNDED | Missing index, large sort, network | `EXPLAIN`, projection/pagination, capacity |
| WebFlux using REQUEST_PLUS blocks threads | Using sync API or calling `block()` on event loop | Use reactive API or isolate blocking in a controlled manner |

**Do not turn every query error into an empty list.** Returning empty on timeouts or missing indexes causes business logic to mistake system errors for "data does not exist", which is especially dangerous if used to decide whether to create a unique resource.

## 19. Exercises and Self-Check Questions

### Exercise A — Order confirmation immediately after POST

After `POST /orders` succeeds, the response already includes the Order ID. The next page only needs to show the status and total amount of **that exact Order**.

**Question:** Should you query SQL++ with `REQUEST_PLUS` or read KV by ID?

**Hint:** Use the saved representation or KV by ID. A secondary index is not needed to confirm a document whose key is already known.

### Exercise B — History needs to see the new order immediately

The `GET /customers/{id}/orders` page must display the newly created order in SQL++ results if it belongs in the 20 most recent orders in exact order.

**Question:** Is `NOT_BOUNDED` or `REQUEST_PLUS` more suitable?

**Hint:** `REQUEST_PLUS` is more suitable if the index must catch up to mutations at the query bound, though you still must inspect `WHERE`, `ORDER BY`, `LIMIT`, and concurrent mutations. Another UX approach is merging the newly created Order on the confirmation screen and loading history separately.

### Exercise C — Summary report

An end-of-day report refreshes every 30 seconds and does not require a write that just happened to appear in the first refresh.

**Question:** Is it necessary to turn on `REQUEST_PLUS` for all queries?

**Hint:** No. `NOT_BOUNDED` can fit an SLA that tolerates delay; you still need to measure actual freshness.

### Exercise D — Duplicate email

Two concurrent requests query to see that an email does not yet exist, and then both insert two Customers with two different IDs.

**Question:** Is switching both queries to `REQUEST_PLUS` sufficient to guarantee email uniqueness?

**Hint:** No. That is a "check then insert" race condition; you need a write-path constraint such as a conditionally created mapping key/record or a transaction.

### Exercise E — Distinguishing CAS and scan consistency

Two staff members update an order's status simultaneously. The second enables `REQUEST_PLUS` for queries by status.

**Question:** Does that prevent lost updates?

**Hint:** No. Use `@Version`/CAS or conditional writes, and handle conflicts.

### Quick Questions

1. **Does NOT_BOUNDED always return stale data?** No; it merely does not require waiting for a fresher index.
2. **Does REQUEST_PLUS require an existing index?** Yes, the query must have a valid access plan; consistency does not create indexes automatically.
3. **Can REQUEST_PLUS time out?** Yes, if waiting for the index/completing the query exceeds the timeout.
4. **Is REQUEST_PLUS mandatory when you only have an Order ID?** No; KV by key is usually more suitable.
5. **Does REQUEST_PLUS guarantee a snapshot at the exact moment of insert?** No; newer mutations can still be reflected.
6. **Is NOT_BOUNDED related to mutation durability?** Not the same issue.
7. **When the default query sees the Order immediately, is the test wrong?** No; the index may have updated in time.
8. **Does Reactive Repository automatically change scan consistency to REQUEST_PLUS?** You should not assume so; configure it per API and version.

## 20. Checklist for Choosing Consistency in Production

- [ ] Identified whether the API needs **one document by ID** or **a list by field**?
- [ ] Do SQL++ queries have appropriate indexes and have query plans been checked with `EXPLAIN`?
- [ ] For each endpoint, defined the **freshness SLA** (delay-tolerant vs. must see written mutations)?
- [ ] Clearly distinguished `NOT_BOUNDED` and `REQUEST_PLUS` in code/configuration?
- [ ] Enabled REQUEST_PLUS selectively, rather than by default because it sounds "safer"?
- [ ] Do timeouts account for index wait cost; are p95/p99 latency and query timeouts tracked?
- [ ] Avoided using potentially lagging queries as uniqueness constraints for emails, IDs, or transaction states?
- [ ] Defined handling for CAS conflicts, idempotency, transactions, and durability independently of scan consistency?
- [ ] Do WebFlux routes use non-blocking APIs or isolate blocking properly?
- [ ] Do tests verify REQUEST_PLUS sees mutations prior to the query bound, without asserting NOT_BOUNDED must be stale?
- [ ] Properly handled errors for missing indexes, timeouts, permissions, and index states instead of returning empty?
- [ ] Monitored Index Service, mutation backlog, Query Service latency, and retry load?

## 21. Conclusion

**`NOT_BOUNDED` and `REQUEST_PLUS` are two choices regarding *secondary index freshness* when executing SQL++.** `NOT_BOUNDED` avoids waiting for the index to catch up with recent mutations before scanning, suiting workloads that tolerate data lag. `REQUEST_PLUS` waits for the index to advance to the request's bound, suiting field queries that must see mutations acknowledged prior to that bound, at the potential cost of higher latency and timeout risk.

In **Spring Data Couchbase**, always distinguish **KV by document ID** from **SQL++ via index**. For a document just written whose ID is already known, usually return the saved entity or read via KV. For field-filtered lists, select scan consistency by freshness SLA, use effective indexes/query plans, and measure under realistic load. Never conflate scan consistency with **CAS, TTL, durability, transactions, replica reads, or Search freshness**: each concept solves a distinct aspect of correctness and operability.

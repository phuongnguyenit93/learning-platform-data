# Read-After-Write and When the Index Sees Changes

## 1. From Practical Scenario to Lesson Objectives

A user creates an order in a Spring Boot application. The API returns `201 Created` and a valid `orderId`. The user immediately navigates to the "My Orders" page, yet the list does not contain the newly placed order; a few seconds or refreshes later, the order appears. When viewing directly by ID, the backend reads the order immediately.

This is a classic **read-after-write** scenario when two Couchbase access paths have different mechanics:

- **Key–Value (KV) read by document ID:** typically sees acknowledged mutations on the active KV path without waiting for a secondary index.
- **SQL++ query by JSON field:** typically requires a **Global Secondary Index (GSI)**, and the index may not yet reflect the mutation at the moment the query scans.

This lesson belongs to the **Consistency** chapter of the **SPRING_DATA_COUCHBASE** module. To build a Couchbase data access layer with Spring Data, learners must understand document mapping, Repository, `CouchbaseTemplate`, and SQL++, while knowing how to choose query consistency, CAS, TTL, transactions, reactive APIs, and operational practices.

**After this lesson, you will be able to:**

1. Explain accurately that "write succeeded", "KV read sees data", and "index has seen data" are three **distinct** milestones.
2. Describe the path of insert/update/delete from the Data Service to a secondary index and SQL++ queries.
3. Distinguish **index freshness** from **freshness of the fetched document**, especially when the index lags.
4. Choose among **immediately returning the write result**, **re-reading by ID**, `NOT_BOUNDED`, `REQUEST_PLUS`, and mutation-token consistency when supported.
5. Write Repository, Template, and SDK queries for a concrete case study.
6. Avoid using a potentially lagging query to decide uniqueness, payment, access permissions, or lost-update protection.
7. Build read-after-write tests that do not rely on luck around index update speed, and measure latency impact.

> **Guiding question:** When a user asks "why don't I see what I just saved?", first determine whether they are reading a **document by key**, **querying via an index**, reading a **replica**, a **Search index**, or an **application cache**.

## 2. System Model: One Write Path and Two Read Paths

Assume the application has bucket `shop`, scope `sales`, collection `orders`. The Repository operates on `OrderDocument` mapped to this collection.

~~~mermaid
flowchart LR
    APP["Spring OrderService"] --> WR["Repository / Template / SDK write"]
    WR --> DATA[("Data Service: active document")]
    DATA --> KV["KV get by ID"]
    KV --> DETAIL["Order details"]

    DATA --> STREAM["Mutation stream / index update"]
    STREAM --> INDEX[("Index Service: secondary index")]
    INDEX --> QUERY["Query Service: SQL++"]
    QUERY --> LIST["Order list by customerId"]
~~~

This diagram is conceptual and does not show all partitions, vBuckets, replicas, networking, or every Query Service execution path. What matters is that **the mutation on source data** and **updating the index's search structure** may not finish at the same time.

| Task | Typical mechanism | Secondary index needed? |
| --- | --- | --- |
| Save Order by document ID | KV mutation | No |
| Retrieve Order via `findById(id)` | KV get | No |
| Find Orders by `customerId` | SQL++ via index | Usually yes |
| Sort Orders by date | SQL++ + index/query plan | Usually yes |
| Search product descriptions by keyword | Search Service and Search index | Different index mechanism from GSI |

Using the same Java entity or the same `CouchbaseRepository` **does not make all methods travel the same read path**.

## 3. Document ID, JSON Body, and a Sample Order

A Couchbase document has a **logical address** consisting of bucket, scope, collection, and key metadata:

~~~text
Bucket:       shop
Scope:        sales
Collection:   orders
Document ID:  order::o-20261125-1001
~~~

JSON body:

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "currency": "VND",
  "totalVnd": 350000
}
~~~

Fields `customerId`, `status`, and `createdAt` serve business queries. `order::o-20261125-1001` is **key metadata**, not required to exist under the name `id` in the JSON body. Spring Data may add a type discriminator depending on the converter/mapping of the version in use.

These three commands differ in purpose:

~~~text
KV get key "order::o-20261125-1001"
  -> needs exact key upfront

SQL++ WHERE customerId = "c-1001"
  -> needs to find multiple documents by field

SQL++ WHERE status = "CREATED"
  -> needs to find multiple documents by another field
~~~

An index suited for querying by customerId and date might be:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

This is a starter index for illustration. A production index should be chosen based on query plans, selectivity, sorting, projections, and the data's type discriminator.

## 4. Timeline: Three Moments Not to Merge into One

Consider a new Order written via KV:

~~~text
Increasing time
   |
   | T0: Application sends KV insert/upsert Order
   | T1: Data Service acknowledges mutation per current durability option
   | T2: Application receives write success result
   | T3: KV get by key on active path sees Order
   | T4: Index Service receives/processes related mutation
   | T5: Secondary index reflects Order
   | T6: SQL++ query scans index and can select the new Order
   v
~~~

**T3, T4, T5, and T6 are illustrative milestones**, not a fixed universal order for all real-world requests. On an idle cluster, the index may catch up before the application even sends a query. On a cluster under heavy write load, a SQL++ request may start before the index receives the new mutation.

What can happen:

~~~text
T0  Write Order succeeds
T1  GET /orders/o-20261125-1001       -> Order present
T2  GET /customers/c-1001/orders      -> Order not yet in history
T3  Index receives enough mutations
T4  GET /customers/c-1001/orders      -> Order present if WHERE/LIMIT match
~~~

What **not to infer**:

- There is no "fixed default lag of 100 ms" or a single number for every cluster.
- `NOT_BOUNDED` does not force queries to return stale data.
- A KV read seeing the new Order does not prove the secondary index has updated.
- A secondary index catching up does not prove every Search index, cache, or external data replica has updated.
- A query returning zero rows is not enough to prove index lag: also inspect `WHERE`, `ORDER BY`, `LIMIT`, permissions, and mapping.

## 5. Read-After-Write via KV: What Is Expected?

### 5.1. Read-your-writes on the active KV path

After a KV mutation returns success, reading back by **the same document ID and the same collection on the active KV path** typically reflects the acknowledged mutation. This is the natural option when a service needs to inspect **the exact document just saved**.

Example:

~~~java
OrderDocument saved = orders.save(newOrder);

OrderDocument detail = orders.findById(saved.getId())
        .orElseThrow();
~~~

The `findById` call has the full key; it does not need a secondary index for `customerId` queries to locate this exact Order.

In fact, if the data returned from `save` already suffices to respond to the user, a follow-up GET can be a **redundant round trip**:

~~~java
OrderDocument saved = orders.save(newOrder);
return saved; // Use the representation returned by the write layer.
~~~

### 5.2. Scope of this expectation

Do not stretch the statement above into "every Couchbase read is always as strong as an active KV read":

- **Replica reads:** replicas may lag behind active; semantics of replica-reading APIs must be checked separately.
- **Cross-cluster/region:** replication across environments has its own latency.
- **Application or gateway caches:** a cache may still hold an old version even though the KV source is newer.
- **Write timeout/ambiguous result:** not receiving an ACK does not necessarily mean the mutation did not happen.
- **Uncommitted transaction:** reads must follow transaction context/visibility; do not assume an uncommitted change appears to every reader.
- **TTL/expiry:** a document may have expired before the reader calls.

Therefore, state explicitly in API contracts: **re-reading an acknowledged document through the same data source and active KV path**, rather than making unlimited promises about every replica.

## 6. Why Can the Index Arrive After the Document?

A **Global Secondary Index** can store information extracted from JSON fields to support searching, filtering, and sorting. The index needs updating whenever a document is added, changes an indexed field's value, or is deleted/expired.

SQL++ example:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt, o.totalVnd
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Instead of knowing IDs upfront, the Query Service must find Orders matching `customerId`. It typically uses an index on `customerId` to find candidate IDs and then executes scan/fetch/filter/sort/project steps per the plan.

### 6.1. Writing and updating the index are two separate streams of work

~~~mermaid
sequenceDiagram
    participant API as Spring Service
    participant DATA as Data Service
    participant IDX as Index Service
    participant QUERY as Query Service
    API->>DATA: insert Order id=order::1001
    DATA-->>API: Mutation acknowledged
    API->>QUERY: SELECT ... WHERE customerId=...
    QUERY->>IDX: IndexScan by customerId
    Note over IDX: Index may not have the mutation yet
    IDX-->>QUERY: Set of IDs at current index bound
    QUERY-->>API: May miss the new Order
    DATA-->>IDX: Mutation is reflected in the index
~~~

Do not interpret this diagram as a rigid step-by-step protocol. The goal is to distinguish **write ACK** from **index bound fresh enough to scan**.

### 6.2. What influences index lag?

- Insert/update/delete rates and data sizes.
- Number of indexes maintained, index design, and partitioning.
- CPU, memory, and disk resources of the Index Service.
- Index build/rebalance/recovery activities and overall load.
- Query consistency mode, query timeout, and query type.
- Cluster networking and resources.

In production, measure index progress/backlog and query latency; do not replace measurement with a hardcoded millisecond assumption.

## 7. Three Mutation Types and Their Impact on Queries

### 7.1. Insert: new document has not appeared yet

~~~text
T0: INSERT order::1001, customerId=c-1001
T1: KV get(order::1001) -> succeeds
T2: GSI does not have order::1001 yet
T3: Query WHERE customerId=c-1001 -> may miss order::1001
~~~

This is the most intuitive example of a read-after-write gap.

### 7.2. Update: index membership or ordering changes

Suppose initially:

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z"
}
~~~

After updating:

~~~json
{
  "customerId": "c-1001",
  "status": "CONFIRMED",
  "createdAt": "2026-11-25T08:00:00Z"
}
~~~

An index on `status` may still reflect the old condition while catching up with the mutation. Queries `WHERE status = "CREATED"` or `WHERE status = "CONFIRMED"` can be affected by lag. If the index determines membership while the engine fetches the source body at query time, results can differ from when a covering index handles everything — so do not claim every query will display the full old JSON.

### 7.3. Delete: index briefly retains the key

~~~text
T0: DELETE order::1001 acknowledged
T1: Active KV get(order::1001) -> not found
T2: GSI may not have processed the removal yet
T3: Field query -> may be affected by stale index
~~~

The final output also depends on the index scan and whether the Query Service needs to fetch the source document. If fetch fails because the document was deleted, the row might not be returned; a covering plan might reflect stale index data differently. **Never use a lagging index query as a definitive deletion check** for security or critical business workflows.

### 7.4. TTL/expiry also affects the document lifecycle

When a document expires, validity on the KV path and progress reflecting expiry in indexes must be considered independently. A JSON field named `expiresAt` is **not** Couchbase TTL unless the application implements expiration logic itself; real TTL is database metadata/options.

For login sessions, verify by appropriate key/expiry/revocation rather than deciding "still logged in" via a potentially lagging index query listing sessions.

## 8. How Fresh to Read: NOT_BOUNDED, REQUEST_PLUS, and Mutation State

To ask SQL++ to wait for the index when needed, clients have scan consistency levels. They only apply on the appropriate **query/index** path and do not alter KV gets themselves.

| Level | What the Query Service must do | When to consider? |
| --- | --- | --- |
| `NOT_BOUNDED` | Does not force index to wait to catch up to latest mutations at request bound before scanning | Dashboards, reports, lag-tolerant lists |
| `REQUEST_PLUS` | Waits for relevant indexes up to the request's consistency bound before scanning | SQL++ right after write requiring fresh data |
| `AT_PLUS`/mutation-based | Waits for index up to specific mutations identified by token/state if API supports | Read-your-writes for specific writes, needing finer control |

### 8.1. NOT_BOUNDED does not mean "intentionally return stale data"

If the index caught up before the query arrived, `NOT_BOUNDED` can still return the new Order immediately. It simply means **do not force the index to wait** for a newly requested mutation bound.

It is typically the default mode when higher scan consistency is not specified. Verify the exact default of your API layer/version instead of assuming one rule across all connections and query types.

### 8.2. REQUEST_PLUS waits for the index at the request bound

Suppose a write is ACKed, and then the application sends SQL++ with `REQUEST_PLUS`. The Query Service waits for the index to catch up to mutations belonging to the consistency bound determined when the query starts per Couchbase semantics, then scans.

What it **does not do**:

- Does not stop other requests from writing after the query starts.
- Does not retrieve a historical snapshot identical to the JSON at `save` time.
- Does not replace locks/serializable transactions.
- Does not create missing indexes or fix a broken `WHERE`.
- Does not turn two `save` calls into an atomic transaction.
- Does not make the Query Service bypass `ORDER BY`, `LIMIT`, or authorization.

If the index has a backlog, `REQUEST_PLUS` can become **slow or time out**; fresher index results cost wait time.

### 8.3. Mutation-based consistency focuses on known writes

In flows using the Couchbase Java SDK, mutation results can supply tokens; the application can collect tokens into a `MutationState` so the query waits for those mutations. This is a "consistent with specific writes" option rather than waiting for a cluster-wide request bound.

~~~text
KV upsert(Order A) -> mutation token A
KV upsert(Order B) -> mutation token B
                       |
                       v
                MutationState(A,B)
                       |
                       v
         SQL++ consistentWith(state)
                       |
                       v
          Index has passed bounds A,B
~~~

Tokens are not arbitrary client machine timestamps. `@Version`/CAS is not a mutation token for scan consistency either. Verify SDK/Server versions, token keyspaces, and APIs actually able to extract/pass state, especially when writes pass through Spring Data Repository which does not expose tokens directly.

## 9. Read-After-Write Is a Flow Guarantee, Not a Global Option

Even a single screen can require different read contracts.

| Use case | Data visibility requirement | Appropriate solution |
| --- | --- | --- |
| Confirmation page right after Order creation | The exact Order just created | Return saved representation or KV by ID |
| Order history right after creation | Query by customerId contains new Order if matching page/filter | SQL++ `REQUEST_PLUS` or mutation-based when supported |
| Order history viewed at any time | Tolerates a brief delay | SQL++ `NOT_BOUNDED` and UX refresh |
| End-of-day report list | Latency per reporting SLA | Choose policy by SLA, not habit |
| Confirm Order only if status is valid | No lost updates and no invalid double confirmation | KV + CAS/conditional write |
| Email must be unique on signup | Must not create two Customers with same email | Proper identifier/conditional insert/transaction |
| Validate session | Must know session is still valid at request time | KV by session key + expiry/revocation |

**Pragmatic principle:** If you have the exact key of the document just written, try solving the problem with **the saved result or KV** before raising scan consistency on a field query.

## 10. Spring Data Couchbase Repository: Two Ways to Read the Same Entity

An illustrative mapped Java entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String status;

    @Field
    private String createdAt;

    @Field
    private long totalVnd;

    @Version
    private Long version;

    public OrderDocument() {}

    public OrderDocument(String id, String customerId,
                         String status, String createdAt,
                         long totalVnd) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.createdAt = createdAt;
        this.totalVnd = totalVnd;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }
    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }
    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String createdAt) {
        this.createdAt = createdAt;
    }
    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) {
        this.totalVnd = totalVnd;
    }
    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }
}
~~~

In supporting Spring Data versions, `@Scope` and `@Collection` on the entity select the keyspace. If your stack uses a different version, verify the corresponding configuration method. `@Version` stores CAS metadata for optimistic locking; it **does not force secondary indexes to be fresh**.

Repository:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    // Query by JSON field; default usually does not force index wait.
    List<OrderDocument> findByCustomerId(String customerId);

    // Apply stronger consistency only to queries that need it.
    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

Service layer:

~~~java
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {
    private final OrderRepository orders;

    public OrderReadService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderDocument create(OrderDocument newOrder) {
        return orders.save(newOrder);
    }

    public OrderDocument detail(String fullDocumentId) {
        return orders.findById(fullDocumentId).orElseThrow();
    }

    public List<OrderDocument> createdHistory(String customerId) {
        return orders.findByCustomerIdAndStatus(
                customerId, "CREATED");
    }
}
~~~

The read policy **is not determined by the Java return type**. `findById` uses KV by key; derived queries on fields usually generate SQL++. `@ScanConsistency` on a query method controls scan consistency when supported by your running Spring Data version, and does not convert KV paths into SQL++.

### 10.1. Do not ask "why do methods in the same Repository give different results?"

Ask specifically:

1. Which method was called?
2. Is the document ID known?
3. What is the generated SQL++?
4. Which index and query plan are used?
5. Were `@ScanConsistency`/query options configured?
6. Did a newer mutation change fields or delete the document?

This diagnostic sequence is far more likely to explain the issue than simply adding retries to a controller.

## 11. CouchbaseTemplate: Selecting Freshness on the Exact Query

When an application has dynamic multi-condition queries, `CouchbaseTemplate` lets you keep Spring Data mapping while controlling the query at call time.

~~~java
import static org.springframework.data.couchbase.core.query.Query.query;
import static org.springframework.data.couchbase.core.query.QueryCriteria.where;

import java.util.List;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Repository;

@Repository
public class OrderHistoryDao {
    private final CouchbaseTemplate template;

    public OrderHistoryDao(CouchbaseTemplate template) {
        this.template = template;
    }

    public List<OrderDocument> history(
            String customerId, QueryScanConsistency consistency) {

        Query orderQuery = query(where("customerId").is(customerId))
                .with(Sort.by(Sort.Direction.DESC, "createdAt"))
                .limit(20);

        return template.findByQuery(OrderDocument.class)
                .withConsistency(consistency)
                .matching(orderQuery)
                .all();
    }
}
~~~

Calling with different policies:

~~~java
import static com.couchbase.client.java.query.QueryScanConsistency.NOT_BOUNDED;
import static com.couchbase.client.java.query.QueryScanConsistency.REQUEST_PLUS;

List<OrderDocument> ordinaryHistory =
        historyDao.history("c-1001", NOT_BOUNDED);

List<OrderDocument> freshHistory =
        historyDao.history("c-1001", REQUEST_PLUS);
~~~

Same Template and index, yet two **query requests** with different requirements on when the index must catch up.

In supporting Spring Data Couchbase API lines, it can also be set directly on the Query object:

~~~java
Query q = query(where("customerId").is("c-1001"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .limit(20);

List<OrderDocument> rows =
        template.findByQuery(OrderDocument.class)
                .matching(q)
                .all();
~~~

**Do not mix two conflicting policies** between `withConsistency(...)` and `Query.scanConsistency(...)` without a clear precedence convention and integration test. Create a new Query object per operation; do not share a mutable Query across requests while toggling consistency.

## 12. Java SDK: Expressing request_plus Explicitly in QueryOptions

For SQL++ queries outside Repository, Java SDK 3.x provides direct configuration via `QueryOptions.scanConsistency`.

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public class OrderSqlppGateway {
    private final Cluster cluster;

    public OrderSqlppGateway(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult byCustomer(
            String customerId, boolean requireFreshIndex) {

        String sql = """
            SELECT META(o).id AS documentId,
                   o.customerId, o.status, o.createdAt
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            ORDER BY o.createdAt DESC
            LIMIT 20
            """;

        QueryScanConsistency consistency = requireFreshIndex
                ? QueryScanConsistency.REQUEST_PLUS
                : QueryScanConsistency.NOT_BOUNDED;

        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(consistency);

        return cluster.query(sql, options);
    }
}
~~~

Key distinctions:

- `QueryScanConsistency` only controls **SQL++ queries**; it does not replace KV gets.
- Named parameter `$customerId` avoids concatenating user input directly into SQL++ syntax.
- The SDK returns raw SQL++ results/rows and does not automatically run all Spring Data entity converters.
- SDK queries require access permissions on the exact bucket/scope/collection and an active index.
- Do not call `Cluster.connect(...)` per request; let Spring manage and reuse the client/connection.

**If a query returns rows missing the new Order even after `REQUEST_PLUS` completes**, verify `WHERE`, `LIMIT`, concurrent mutations, keyspace, type discriminator, and permissions before concluding consistency "does nothing".

## 13. When Mutation Tokens Are Needed: Store the Right Watermark Instead of Counting Milliseconds

Sometimes the question is not "has the index caught up to all writes before the query?" but "has the index seen **write A and write B performed by my own request**?".

In the SDK, mutation results can supply information to construct a `MutationState` per API/version. The snippet below illustrates the idea and **is not complete standalone Java code**:

~~~java
// Pseudocode: variables orders, id, body, cluster, and sql are already declared.

var result = orders.upsert(id, body);

// MutationState.from(...) represents state from the mutation result
// per the corresponding SDK API; verify the actual signature before use.
var state = MutationState.from(result);

var rows = cluster.query(
        sql,
        QueryOptions.queryOptions()
                .consistentWith(state));
~~~

### 13.1. Tokens and CAS are not synonymous

- **CAS** identifies document state for conditional writes / optimistic locking.
- **Mutation tokens/state** describe the mutation watermark the index must catch up to.
- **Request timestamps** from a client clock do not substitute for mutation state.
- **Transaction IDs** are not synonymous with mutation tokens either.

If writes go through Spring Data Repository and the abstraction does not yield tokens, you can use `REQUEST_PLUS` on queries needing freshness or an SDK gateway for flows that must preserve tokens. When using the SDK directly, ensure keyspace, schema, mapping, CAS, and security match your other Spring Data paths.

### 13.2. Tokens do not demand returning a specific historical version

If Order A was written with status `CREATED` and another request updates it to `CONFIRMED`, a query consistent-with token A may see `CONFIRMED`. It requires the index **not to lag behind mutation A's bound**, not that the query return a frozen snapshot of A.

## 14. An End-to-End Flow with a Clear Read-After-Write Contract

Rather than having a service save and immediately re-query history via an index, you can design API boundaries cleanly:

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant C as Spring Controller
    participant S as Order Service
    participant DB as Couchbase KV
    participant Q as SQL++ Query
    U->>C: POST /orders
    C->>S: createOrder(...)
    S->>DB: Save Order
    DB-->>S: ACK + Order metadata
    S-->>C: Saved Order representation
    C-->>U: 201 Created + orderId
    U->>C: GET /orders/{orderId}
    C->>DB: KV get by ID
    DB-->>C: Order
    C-->>U: 200 Order
    U->>C: GET /customers/{id}/orders
    C->>Q: SQL++ with list's freshness policy
    Q-->>C: Rows
    C-->>U: Paginated order history
~~~

Separating the detail API from the list API provides two benefits:

1. The confirmation page does not need to depend on secondary indexes.
2. The history page can define its own freshness SLA, apply suitable retry/refresh policies, and be measured independently.

### 14.1. When the same HTTP request writes then queries

A synchronous service can do:

~~~java
OrderDocument saved = orders.save(order);

// If returning one specific document is needed:
return orders.findById(saved.getId()).orElseThrow();
~~~

If business genuinely needs the list right after writing:

~~~java
OrderDocument saved = orders.save(order);

return historyDao.history(
        saved.getCustomerId(),
        QueryScanConsistency.REQUEST_PLUS);
~~~

In the second snippet, waiting for the index is a deliberate decision. It is unnecessary if you only want to confirm `save` succeeded and `saved` already holds full data.

### 14.2. Across two HTTP requests

`POST` finishes and the browser issues a `GET` list query. The query service does not necessarily possess the `POST` request's mutation token. `REQUEST_PLUS` is useful when tokens are not passed across requests, though it incurs index wait cost. If the application merges the newly created Order into the UI from the earlier response, avoid displaying "paid" status if the payment workflow has not yet completed.

## 15. When a Query Still Misses an Order Even Though the Index Is Fresh

"Read-after-write" only holds when the data still **satisfies the query**. A `REQUEST_PLUS` query can be completely valid in consistency yet still exclude the expected row.

| Cause | Illustration |
| --- | --- |
| Wrong `WHERE` | Order stores `customerId = "c-1001"` yet query checks `"customer::c-1001"` |
| Wrong keyspace | Wrote to `shop.sales.orders`, queried `shop._default._default` |
| Mismatched field type | `createdAt` stored as numeric epoch, query compares strings |
| `ORDER BY / LIMIT` | Matching Order exists but falls outside the 20-item page |
| Type discriminator | Raw SDK document lacks mapping metadata expected by Spring Data |
| Concurrent write | Order reassigned to another customer, changed status, or deleted after initial write |
| Tenant/authorization | Authorization filter excludes the document from results |
| Index/query failure | Query timed out or index not online; this is an error, not "0 rows" |
| External cache | Application/CDN cache returns stale data instead of a fresh query |
| Different replica/region | Reader is not hitting the same active data path/cluster |

**Verification procedure:** retrieve the document by ID from the authoritative source, inspect the latest body, review generated SQL++ and `EXPLAIN`, check index/query consistency, and only then tune timeouts or retries.

## 16. Index Lag Differs from Write Contention and Atomicity

### 16.1. CAS solves lost updates, not index lag

~~~text
A reads Order, CAS=C1
B reads Order, CAS=C1
A edits status and write succeeds, CAS=C2
B writes old object with CAS=C1 -> conflict if optimistic locking is proper
~~~

`@Version` in an entity lets Spring Data use CAS for optimistic locking. Switching a query from `NOT_BOUNDED` to `REQUEST_PLUS` **does not prevent B from overwriting** if the write path does not check CAS.

### 16.2. Transactions solve grouped changes, not automatic freshness for all indexes

A new order may need to create an Order and deduct Inventory simultaneously. If both documents must succeed or fail together, evaluate Couchbase transactions compatible with your SDK/Spring Data version or a compensating workflow. `REQUEST_PLUS` on a history query does **not** turn two `save` calls into a transaction.

After a transaction commits, an external SQL++ query still follows the corresponding Query Service/index semantics. Do not assume every Search index or cache updates instantaneously merely because a transaction committed.

### 16.3. Durability and index freshness are independent axes

A mutation with higher durability may require replica/persistence acknowledgments depending on options. That does not mean GSI finishes updating within the same ACK. Conversely, a `REQUEST_PLUS` query waits for the index without altering the durability of prior mutations.

### 16.4. TTL is document lifecycle

TTL determines when a document expires. It is not a query consistency option and cannot be replaced by `expiresAt` in the body without enforcement logic. For sessions, always validate against authoritative sources and security state rather than treating an index query as the single source of truth.

## 17. Reactive Pipelines: Subscription Order and Index Freshness

In WebFlux, a repository may return `Mono<OrderDocument>` or `Flux<OrderDocument>`; delivering data via Publishers **does not change** when the Index Service updates.

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;
import reactor.core.publisher.Flux;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    Flux<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

Service example wanting to **save first and query afterward**:

~~~java
import reactor.core.publisher.Flux;

public Flux<OrderDocument> saveThenLoadCreated(
        OrderDocument newOrder) {

    return reactiveOrders.save(newOrder)
            .flatMapMany(saved ->
                    reactiveOrders.findByCustomerIdAndStatus(
                            saved.getCustomerId(), "CREATED"));
}
~~~

The example assumes `reactiveOrders` is injected. `flatMapMany` chains the query subscription after `save` emits the saved entity successfully. The query carries `REQUEST_PLUS` to increase the chance of seeing the mutation via SQL++ when required by business logic.

Common mistakes:

~~~java
// Wrong: calls blocking Repository before the Mono is created.
Mono.just(syncRepository.findById(id));

// Wrong: blocks WebFlux event loop to extract value.
reactiveRepository.findById(id).block();

// Easily drops errors and request lifecycle:
reactiveRepository.save(order).subscribe();
~~~

If using `ReactiveCouchbaseTemplate`, choose `withConsistency(...)` on the fluent reactive query per supported versions. `Flux`, backpressure, and concurrency operators coordinate I/O, yet **do not fix missing indexes**, do not create transactions, and do not remove the waiting cost of `REQUEST_PLUS` queries.

## 18. Handling Timeouts and Ambiguous Write Outcomes

A harder problem than index lag is an **ambiguous write result**. Suppose a client sends an insert and loses connection before receiving a response; the database may have succeeded, or it may not have.

~~~text
T0: Client sends create Order
T1: Data Service may have executed the mutation
T2: Network timeout before client receives ACK
T3: Client does not know final outcome
T4: Client generates a new ID and retries -> risk of creating two Orders
~~~

Do not use SQL++ `NOT_BOUNDED` to check whether it was "already created" and assert no record exists if no row is returned. Even `REQUEST_PLUS` does not eliminate duplicate-creation race conditions under concurrent requests.

### 18.1. Designing idempotency

- Each business request carries an **idempotency key** stable across retries.
- Maintain a mapping from that key to the Order outcome or conditional document creation rules.
- If a response times out, check business status via the **authoritative key**, not via a potentially lagging index list.
- When the mutation already completed, retrying with the same key returns the existing outcome or contract error rather than duplicating payments/orders.
- Configure bounded retries, backoff, and explicit conflict handling.

If a timeout occurs on a **`REQUEST_PLUS` query**, distinguish an incomplete read-only query from a previously executed mutation; never re-invoke Order creation just because a list query timed out.

## 19. Measuring When the Index Sees Mutations in Practice

Index lag itself is an **observable property**, not a constant to hardcode. Measure in a test environment with representative write rates, index counts, and hardware.

### 19.1. A safe experiment

1. Create an Order with a random ID and a test-specific customerId.
2. Send the mutation via KV and record when the client receives the ACK.
3. Read back by ID via KV to confirm the document exists.
4. Run SQL++ `NOT_BOUNDED` by customerId and record whether the result already includes the Order. **Do not force it to be missing.**
5. If you want to estimate when the default query sees the Order, you can observe using bounded spaced queries, keeping in mind that detection time is only **a sample measurement** influenced by polling intervals.
6. Run SQL++ `REQUEST_PLUS` and verify the Order appears when the query succeeds, with no competing mutations and matching filters/pages.
7. Record latency, error rate, Query Service/Index Service metrics, and clean up fixtures.
8. Repeat across varying mutation rates, index states, and concurrency levels.

### 19.2. Avoid misleading measurements

If the first `NOT_BOUNDED` query already sees the Order, you **cannot conclude index lag = 0**; you only know the index was fresh enough at that scan time. If a subsequent query sees the Order at 20 ms, you cannot conclude the mutation was actually indexed at exactly 20 ms — it may have occurred earlier.

`REQUEST_PLUS` waits for the index and validates the **read contract**; it is not a direct stopwatch for internal mutation indexing latency.

### 19.3. Metrics to monitor

| Metric | Operational question |
| --- | --- |
| KV write ACK latency p95/p99 | How fast are mutations acknowledged? |
| KV get latency | Are reads by key slow? |
| SQL++ query latency p50/p95/p99 | How long do users wait for lists? |
| Scan consistency mode per endpoint | How many requests are forcing index waits? |
| Index mutation backlog / index lag | Is the Index Service keeping up with write rates? |
| Query timeout/error rate | Are queries frequently exceeding budgets? |
| Index/Query/Data Service CPU, memory, disk | Which service holds the bottleneck? |
| CAS conflict count | Are there many competing writes to the same document? |
| Retry count and idempotency conflicts | Are retries amplifying load or duplicate orders? |

Do not log credentials, session tokens, or full personal data. Use correlation IDs/request IDs and mask/hash IDs per your system's data protection policy.

## 20. Integration Tests: Verifying Read-After-Write Without Flakiness

Mocking `OrderRepository` does not test the Index Service. Integration tests require a real Couchbase instance or equivalent environment, online collections and indexes, and proper application configuration.

### 20.1. Illustrative test with Spring Boot and the SDK

This test creates an Order **via KV**, then runs a SQL++ `REQUEST_PLUS` query to verify that an insert ACKed prior to the query bound is reflected by the index.

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import static org.junit.jupiter.api.Assertions.assertEquals;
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
class ReadAfterWriteConsistencyIT {
    @Autowired
    private Cluster cluster;

    @Test
    void requestPlusSeesAcknowledgedKvInsert() {
        Collection collection = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");

        String id = "order::it-" + UUID.randomUUID();
        String customerId = "it-customer-" + UUID.randomUUID();

        boolean confirmedInserted = false;
        try {
            collection.insert(id, JsonObject.create()
                    .put("customerId", customerId)
                    .put("status", "CREATED"));
            confirmedInserted = true;

            // KV: read by ID, no secondary index needed.
            assertEquals(customerId,
                    collection.get(id)
                            .contentAsObject()
                            .getString("customerId"));

            String sql = """
                SELECT META(o).id AS documentId
                FROM `shop`.`sales`.`orders` AS o
                WHERE o.customerId = $customerId
                """;

            QueryResult result = cluster.query(
                    sql,
                    queryOptions()
                            .parameters(JsonObject.create()
                                    .put("customerId", customerId))
                            .scanConsistency(
                                    QueryScanConsistency.REQUEST_PLUS));

            assertTrue(result.rowsAsObject().stream()
                    .anyMatch(row ->
                            id.equals(row.getString("documentId"))));
        } finally {
            if (confirmedInserted) {
                collection.remove(id);
            }
        }
    }
}
~~~

This is an **environment-dependent integration test structure**:

- Bucket/scope/collection, permissions, and appropriate indexes must be prepared beforehand.
- A raw SDK test **does not automatically add Spring Data's type discriminator**; that is intentional to test SQL++ and the index. When testing Repository mapping, use entities/JSON matching the converter.
- If an insert actually committed while the client did not receive an ACK, `confirmedInserted` will stay false. Real suites need dedicated fixture cleanup to handle ambiguous writes.
- If cleanup fails, leftover test fixtures must not break subsequent tests; random customerIds reduce collisions, though they do not replace cleanup.
- If the cluster runs other updates on the document between write and query, adjust expected-row assertions accordingly.
- Never run tests that create/delete data like this in production.

### 20.2. Flawed test to avoid

~~~text
Insert Order
Immediately query NOT_BOUNDED
assert query DOES NOT contain Order
~~~

This test is flaky: the index may already have processed the mutation. `NOT_BOUNDED` allows reading results before the index catches up; it **does not force the index to stay behind**.

### 20.3. Good tests verify what is promised

- `REQUEST_PLUS` query succeeds with matching filters after insert ACK → gives grounds that the index caught up to the query bound.
- `NOT_BOUNDED` → record results/latency without forcing lag.
- `findById` → verifies the document via the active KV path once the mutation is acknowledged.
- CAS → tests conflicts on concurrent writes **in an independent test**.
- Transactions → tests commit/rollback boundaries independently.
- Reactive → tests subscription, timeouts, and non-blocking behavior separately.

## 21. Diagnosing "Just Wrote, Not Yet Seen" Incidents

~~~mermaid
flowchart TD
    A["Bug report: just wrote yet not seen"] --> B{"Did write receive success ACK?"}
    B -->|No or timeout| C["Check ambiguous write / idempotency"]
    B -->|Yes| D{"Reading by exact document ID?"}
    D -->|Yes| E["Verify active/replica, cache, right keyspace"]
    D -->|No| F["Check generated SQL++ or Search query"]
    F --> G{"Index/query plan and filter correct?"}
    G -->|No| H["Fix index, WHERE, LIMIT, tenant, mapping"]
    G -->|Yes| I["Review NOT_BOUNDED / REQUEST_PLUS / token policy"]
    I --> J["Measure index lag, query latency, and timeouts"]
    E --> J
    C --> J
~~~

Symptom table:

| Symptom | First diagnosis | Potentially suitable solution |
| --- | --- | --- |
| KV reads Order, SQL++ list misses it | Index freshness, query policy | REQUEST_PLUS if needed or use saved Order |
| SQL++ REQUEST_PLUS is very slow | Index backlog, high Index Service load | Measure, optimize index/capacity, and choose policy |
| REQUEST_PLUS also misses Order | WHERE, LIMIT, keyspace, mapping, concurrent mutation | Fix query/logic, do not retry blindly |
| SQL++ reports missing index | Index online status, query plan, permissions | Create/adjust index, EXPLAIN |
| Updated status yet list by status behaves oddly | Index membership lag or fetch/covering plan | Check KV source, scan consistency |
| KV reads stale value in another region | Replica/cross-cluster path or cache | Verify topology and read-source semantics |
| Deleted session yet Search still shows hit | Search index lag | Do not validate sessions via Search |
| Order creation timed out and produced two orders | Retry missing idempotency | Use stable key and conditional creation |
| Two people edit Order concurrently, one overwrites | Missing CAS/optimistic locking | Use `@Version`, handle conflicts |

## 22. Practical Exercises

### Exercise A — Order confirmation screen

The Order creation API just returned `201` and `orderId`. The confirmation page only needs details of that exact order.

**Question:** Do you need to call SQL++ `REQUEST_PLUS` by `customerId`?

**Suggested solution:** No. Use the saved entity/response or KV by document ID. Only query an index if you genuinely need a multi-Order list.

### Exercise B — List must include the newly created Order

Product requires that after `POST /orders`, `GET /customers/{id}/orders` includes the new order if it matches the filters and the 20 newest orders.

**Question:** Which configuration is appropriate?

**Suggested solution:** SQL++ with `REQUEST_PLUS` or mutation state/token when supported by the API; check `WHERE`, `ORDER BY`, `LIMIT`, and timeout budgets. You can also consider UX that immediately renders the new Order from the response while the list loads separately.

### Exercise C — Updating status

A updates `CREATED → CONFIRMED`. B still holds an old Order object and calls `save`. B just ran a `REQUEST_PLUS` query by status before writing.

**Question:** What prevents B from overwriting A?

**Suggested solution:** CAS/`@Version` or conditional writes; REQUEST_PLUS only requires a fresh index scan and does not protect the write path.

### Exercise D — Unique email

Two requests both query an email, see zero results, and then create two Customers with different keys.

**Question:** Is switching the query from NOT_BOUNDED to REQUEST_PLUS enough?

**Suggested solution:** No. Check-then-insert still has a race condition. You need a write-path uniqueness mechanism: mapping key/record, conditional insert, and/or appropriate transaction.

### Exercise E — Testing index lag

You write a test requiring a NOT_BOUNDED query to miss a new document at least once.

**Question:** Is the test reliable?

**Suggested solution:** No; when the index catches up is non-deterministic. Test REQUEST_PLUS on ACKed mutations and observe latency/index lag with separate measurements.

### Exercise F — WebFlux read-after-write

A developer calls `reactiveOrders.save(order).subscribe()` and immediately runs another query in the method returning the HTTP response.

**Question:** Does this guarantee save finishes before the query?

**Suggested solution:** No, if the two pipelines are independent and manually subscribed without coordination. Use `flatMap`/`thenMany` to sequence completion and set scan consistency separately when the query relies on an index.

## 23. Pre-Implementation Design Review Checklist

- [ ] Identified whether the post-write read path is KV, SQL++, Search, replica, or cache?
- [ ] Do document ID, bucket, scope, and collection match exactly between write and read?
- [ ] Distinguished write ACK from secondary index visibility?
- [ ] Do field queries have suitable indexes and have query plans been inspected with `EXPLAIN`?
- [ ] Do APIs that already know the ID avoid unnecessary index queries?
- [ ] For SQL++, is the freshness SLA per endpoint clearly expressed?
- [ ] Is `NOT_BOUNDED` used only when the application tolerates index lag?
- [ ] Is `REQUEST_PLUS` used only when needed, with suitable timeouts and latency monitoring?
- [ ] If specific mutations must be seen, are token/state APIs supported and passed safely?
- [ ] Verified `WHERE`, `ORDER BY`, `LIMIT`, projections, tenant filters, and type discriminators?
- [ ] Does KV read-after-write avoid stale replicas/caches?
- [ ] Treated CAS, transactions, durability, TTL, and Search consistency as independent concerns?
- [ ] Do timed-out writes have idempotency and status checks to prevent duplicate orders?
- [ ] Do reactive pipelines coordinate save/query ordering without improper blocking/subscribing?
- [ ] Do integration tests avoid forcing NOT_BOUNDED to stay stale and include fixture cleanup?
- [ ] Tracked KV latency, index backlog, query latency, and timeouts per endpoint?
- [ ] Does logging/tracing include sufficient correlation IDs without exposing secrets?

## 24. Conclusion

**Read-after-write in Couchbase must be reasoned about per access path.** A successful KV mutation can be read back by document ID on the active KV path **without waiting for a secondary index**. Meanwhile, field-based SQL++ queries typically use indexes updated from mutations, so a `NOT_BOUNDED` query may not yet see the latest change at scan time.

The answer is not turning on `REQUEST_PLUS` for every query. **Return the saved entity or use KV when the key is known**, require index catch-up only on SQL++ queries with genuine freshness SLAs, consider mutation tokens when supported by the API, and measure wait costs in production. At the same time, maintain clear boundaries among **index freshness, CAS, TTL, durability, transactions, replica reads, reactive scheduling, and idempotency**. Doing so makes the **Spring Data Couchbase** access layer both business-accurate and well-controlled in latency and operations.

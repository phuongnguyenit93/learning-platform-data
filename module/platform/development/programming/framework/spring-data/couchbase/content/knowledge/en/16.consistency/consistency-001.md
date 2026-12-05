# Data Freshness When Reading by Key vs. Querying via Index

## 1. The Core Problem: Write Succeeded, Yet the Query Does Not See It

In **Spring Data Couchbase**, two seemingly equivalent reads can return different results immediately after a write operation:

1. `repository.findById("order::o-1001")` reads **a document by exact key**.
2. `repository.findByCustomerId("c-1001")` searches for **documents having a JSON field value**.

The first path typically uses **Key–Value (KV)** on the Data Service. The second path is typically executed via **SQL++ and a secondary index**. The index is updated from data changes and may not have caught up with the mutation that just completed; therefore **field-based queries may temporarily return stale results**, even though reading by key already sees the new document.

This lesson belongs to the **Consistency** chapter of the **SPRING_DATA_COUCHBASE** module. You will learn to:

- Distinguish *write acknowledged*, *KV read-after-write*, *index freshness*, *query consistency*, and *durability*.
- Explain why SQL++ sometimes does not yet see a newly created document, still sees a recently deleted document, or returns a field value from before an update.
- Choose between index scan policies `not_bounded`, `request_plus`, and consistent reads using a **mutation token** (`at_plus`) when supported by the API.
- Use Spring Data Repository together with the Couchbase Java SDK to illustrate read paths and query consistency configuration.
- Design UX and business operations that do not improperly depend on index freshness.
- Examine the impact of CAS, TTL, transactions, replica reads, and the Search Service, while measuring latency/performance trade-offs.

**The most important takeaway:** "Write succeeded" and "every kind of query immediately sees that record" **are not equivalent statements**.

## 2. Running Scenario: Creating an Order and Opening History

An e-commerce application stores orders in bucket `shop`, scope `sales`, collection `orders`. A document has:

~~~text
Address:
  bucket: shop
  scope: sales
  collection: orders
  document ID (metadata): order::o-1001
~~~

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T03:00:00Z",
  "currency": "VND",
  "totalVnd": 350000
}
~~~

A user places an order, the backend saves it successfully, and then opens the "My Orders" page. Compare these two calls:

~~~java
// Read by known document ID:
Optional<OrderDocument> detail =
        orders.findById("order::o-1001");

// Find by customerId field in JSON:
List<OrderDocument> history =
        orders.findByCustomerId("c-1001");
~~~

Both methods reside in Spring Data Repository, yet they can route to **two different services and two different data mechanisms**:

~~~mermaid
flowchart TD
    W["OrderRepository.save(order)"] --> D[("Couchbase Data Service")]
    D --> K["KV get by ID"]
    D --> S["Data mutation stream"]
    S --> I["Secondary index / Index Service"]
    I --> Q["SQL++ / Query Service"]
    K --> A["findById: may see new order"]
    Q --> B["findByCustomerId: may temporarily miss it"]
~~~

The diagram focuses on the underlying principles and does not depict the entire cluster topology or internal processes. Index freshness also depends on service state, load, partitions, consistency policy, and when the query starts.

## 3. Concepts to Distinguish

| Concept | Question it answers | Do not misunderstand as |
| --- | --- | --- |
| **Mutation** | How was the data inserted/upserted/replaced/removed? | Does not mean all indexes have already updated |
| **Write acknowledged** | Has the write operation been acknowledged by the system under the current options? | Does not imply SQL++ queries see it immediately |
| **KV read-after-write** | When the exact ID is known, does reading via the KV path see the mutation just written? | Not guaranteed for replica paths or other systems |
| **Secondary index freshness** | How far has the SQL++ index caught up with data changes? | Not the same as CAS or durability |
| **Query scan consistency** | To what state must the query wait for the index to advance before scanning? | Not a cluster-wide lock command |
| **CAS / optimistic locking** | Has someone else modified the document since the previous read? | Does not make the index update faster |
| **Durability** | Has the mutation reached the required persistence/replication level? | Not equal to index query consistency |
| **Transaction** | Does a group of mutations have commit/rollback boundaries under the corresponding API? | Does not mean every Search index updates synchronously |

Within the scope of this lesson, **"freshness"** primarily describes *the point at which changes in the source data are reflected in index-based query results*. This is one dimension of consistency, not a complete definition of all isolation, durability, or replication guarantees.

### 3.1. "Already seen" does not mean "seeing the exact version I want"

Suppose a record is updated twice very quickly: status changes from `CREATED` to `CONFIRMED`, and then to `CANCELLED`. A query requiring the index to catch up to the first mutation is **not required** to return the exact `CONFIRMED` version: it may see a newer version, or return no document if the document was deleted and the index caught up with the deletion. Mutation-token consistency is a constraint on **index progress**, not a request to retrieve a fixed-version historical snapshot.

## 4. Reading by Key: The KV Path and Conditions on Conclusions

### 4.1. Why is `findById` different from SQL++?

With `CouchbaseRepository<OrderDocument, String>`, looking up by exact ID is typically performed via KV on the document key. The Data Service can locate the document directly through the keyspace **without needing a secondary index**.

~~~text
Write order::o-1001 succeeded
       |
       v
KV get("order::o-1001")
       |
       +--> reads document state directly via the KV path
       |
       +--> does not have to wait for index (customerId, createdAt) to update
~~~

For a mutation that has been acknowledged as successful, a normal KV read by the same key from the **active data path of the same cluster** is the natural choice to get read-your-writes for that document. Even so, when the system experiences timeouts, failover, replication, or reads from another source, you must verify actual semantics rather than interpreting "KV is always the newest" as an unconditional promise.

### 4.2. Three easily overlooked exceptions

1. **Reading from replicas:** some SDK APIs can read from a replica for availability or read-path optimization goals. A replica may lag behind active; do not apply the exact same freshness guarantee to every replica read mode.
2. **Reading from another cluster/data copy:** if reading from another region or cluster via a separate data synchronization mechanism, you must account for the replication lag of that mechanism.
3. **Uncertain write outcome due to timeout:** a timeout **does not always mean the write definitely failed**. If the server may have received the mutation while the client did not receive the response, you need an idempotency key, status checks, and a proper business retry strategy.

In addition, an application cache sitting in front of the Repository may return stale values if cache invalidation is incorrect; that issue is separate from Couchbase GSI index freshness.

### 4.3. KV reads do not require a secondary index

Suppose the Java service knows `orderId = o-1001`:

~~~java
import java.util.Optional;

public Optional<OrderDocument> getDetail(String orderId) {
    return orderRepository.findById("order::" + orderId);
}
~~~

There is no need to create an index on `customerId` or `status` for this call to work. Conversely, if the service only knows `customerId` and does not know the Order ID, a single KV get cannot return the entire order history. You must have a query/index or an auxiliary mapping structure maintained by business logic.

## 5. SQL++ Queries via Secondary Index: Why Is There Latency?

Couchbase allows querying fields inside JSON using **SQL++**, for example:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

A starter secondary index:

~~~sql
CREATE INDEX ix_orders_customer_date
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

When a client writes a document, the KV operation and the **Global Secondary Index (GSI)** update do not necessarily complete at the same instant. The system streams data changes to the Index Service so the index reflects the new state. The Query Service uses an appropriate index according to the query plan.

### 5.1. Timeline example

~~~text
T0   SDK/Repository writes new Order, receives success result
T1   KV get(order::o-1001) sees the Order
T2   Index ix_orders_customer_date has not yet processed the new mutation
T3   SQL++ WHERE customerId = "c-1001" may not see the Order yet
T4   Index catches up with the mutation
T5   The same SQL++ query sees the Order (if data state has not changed)
~~~

The interval between T0 and T4 is **index lag**; there is no fixed number that applies to every cluster. Under load or while an index is building/recovering, latency can fluctuate. Stable numbers in a dev environment do not guarantee production will always behave the same way.

### 5.2. Three common types of discrepancies

| Mutation just occurred | KV by exact key | Query via index may temporarily |
| --- | --- | --- |
| **Insert** new document | Sees the document after write succeeds | **Miss** the new document |
| **Update** `status=CREATED` → `CONFIRMED` | Sees the new value via the active KV path | Still match the old condition, or not yet match the new condition |
| **Remove** document | Returns not-found once deletion takes effect | Still have stale ID/hits until the index reflects the deletion |

If the index already returned the ID of a deleted document but the engine needs to fetch the source document, the actual row behavior depends on the query plan: the row might not appear rather than showing the "old version". Therefore, describe the issue as **result freshness and index scanning**, rather than assuming every SQL++ query will return the full old JSON.

### 5.3. An index is not where you enforce business invariants

Do not use a query with a potentially lagging index to uniquely decide that "no one has registered this email yet" or "this order does not exist yet" and then create a new record with a different ID. Two concurrent requests can also pass the check before writing. If uniqueness is required, choose a strategy of **conditional creation by key, transactions, or controlled mapping data** suited to the business domain.

## 6. Three Important SQL++ Index Scan Consistency Levels

The purpose of *scan consistency* is to determine how up-to-date the **index used by the query** must be before performing the scan. This is not a lock across all of Couchbase or a transaction isolation level.

| Mode | General meaning | Strengths | Trade-offs |
| --- | --- | --- | --- |
| **`not_bounded`** | Does not require the index to wait to catch up with the latest mutations before scanning | Reduces index wait time; usually suitable for lists that tolerate delay | May miss recently changed data |
| **`request_plus`** | Waits for the index to advance to reflect mutations before the start of the request/query per server semantics | Useful when a query needs high freshness without a dedicated token | Can increase latency or time out if the index is slow |
| **`at_plus` / consistent-with** | Waits for the index to reflect at least the mutations specified by a mutation state/token | Focuses on "already seeing my specific writes" | Must obtain/retain mutation tokens and manage appropriate scope and APIs |

Naming in the SDK/Server can vary by version and API type. In particular, `consistentWith(MutationState)` in the SDK is one way to request mutation-state consistency; do not copy the same method name into Spring Data Repository if the current version does not support it.

### 6.1. `not_bounded`: prioritizing query latency

This is typically the default choice for SQL++ queries when higher scan consistency is not requested.

Suitable examples:
- Aggregate report pages that do not need to reflect every mutation that just happened.
- Product lists where updating after a short delay is acceptable.
- Read tasks used only for UI suggestions, while the final decisive operation re-verifies the source state.

**Not suitable** if immediately after creating an order, the business requirement insists that the history query must contain the newly created order to confirm success. In that case, accessing the Order ID directly or raising query consistency is more appropriate.

### 6.2. `request_plus`: waiting for the index to update before scanning

`request_plus` instructs the Query Service to wait for relevant indexes to catch up with changes up to a bound determined when the query starts, before scanning according to server semantics.

~~~mermaid
sequenceDiagram
    participant A as App
    participant D as Data Service
    participant I as Index Service
    participant Q as Query Service
    A->>D: Write order::o-1001
    D-->>A: Write succeeded
    A->>Q: SQL++ with request_plus
    Q->>I: Wait for index to catch up to consistency bound
    D-->>I: Mutation is reflected in the index
    I-->>Q: Index is fresh enough to scan
    Q-->>A: Query result
~~~

Key points to remember:

- This is **waiting for the index**, not upgrading every read into a serializable transaction.
- Mutations occurring **after the query starts** are not automatically included within that request's boundary.
- If index lag is too high, the query can become slow or time out. Waiting time is not free.
- The query also depends on the index **chosen in the plan** and keyspace scope; check `EXPLAIN` and verify the index ready state.

### 6.3. `at_plus`: waiting for the mutations you observed

After a KV mutation command, the SDK can provide a **mutation token** containing information to identify a progress point of the data/partition. A **MutationState** can aggregate the relevant tokens. A query using consistency based on this state waits for the index to update to at least the required bounds.

Flow mindset:

~~~text
KV upsert(Order A) --> mutation token A
KV upsert(Order B) --> mutation token B
                          |
                          v
                  MutationState(A, B)
                          |
                          v
             SQL++ consistentWith(state)
                          |
                          v
            Wait for index to catch up to A and B
~~~

This is a useful option when the application needs to guarantee that a post-write query **sees at least the mutations just performed**, without necessarily waiting for all other mutations happening across the cluster as `request_plus` does.

**Note:** A token/state is a consistency watermark, not a transaction ID, and does not allow reading an exact historical snapshot of an old version. If a document has subsequently been updated or deleted, the query may reflect the newer state. When writes go through `repository.save`, the application may not directly receive a mutation token at that abstraction; if you want to use tokens, look up the appropriate API/configuration in your exact Spring Data/SDK version, or design an SDK gateway for the flow that needs this capability.

## 7. Java SDK Code: Comparing KV and SQL++ request_plus

The following example illustrates the SDK path separately to make options explicit. Assume `Cluster` is already configured in Spring Boot, collection `shop.sales.orders` exists, and there is a secondary index supporting the `customerId` condition.

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public class OrderReadGateway {
    private final Cluster cluster;
    private final Collection orders;

    public OrderReadGateway(Cluster cluster) {
        this.cluster = cluster;
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    public JsonObject findByExactKey(String orderId) {
        GetResult result = orders.get(orderId);
        return result.contentAsObject();
    }

    public QueryResult findByCustomerWithFreshIndex(
            String customerId) {

        String sql = """
                SELECT META(o).id AS documentId,
                       o.customerId, o.status, o.createdAt
                FROM `shop`.`sales`.`orders` AS o
                WHERE o.customerId = $customerId
                ORDER BY o.createdAt DESC
                LIMIT 20
                """;

        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS);

        return cluster.query(sql, options);
    }
}
~~~

Important takeaways in the example:

1. `findByExactKey` uses KV. The input must be the **full metadata ID**, for example `order::o-1001`, not `customerId`.
2. `findByCustomerWithFreshIndex` queries by a JSON field using SQL++ and requests `request_plus`.
3. The `customerId` input is passed via a **named parameter** instead of concatenating SQL++ strings; this both clarifies the contract and prevents injection.
4. Appropriate Query/Index permissions and an active index are required; `request_plus` does not create an index automatically.
5. Java text blocks require a supporting Java version; the actual SDK version and Spring Boot configuration must be compatible. If the keyspace differs, update both mapping annotations and the query.
6. The SDK returns `JsonObject`/`QueryResult`; it **does not automatically run all Spring Data converters/annotations** like Repository or Template does.

### 7.1. Choosing when `request_plus` is needed

You should not turn on `request_plus` mechanically for every request. For example:

- API `GET /orders/{id}`: ID is known → using KV is sufficient for accessing that document.
- API `GET /customers/{id}/orders`: multiple IDs need filtering → SQL++/index; use `request_plus` if business/UX requires newly written data to appear immediately.
- Daily revenue report: if short delay is acceptable, you can use default consistency and avoid waiting on the index every time.
- Payment processing: **do not** rely on a potentially stale query index to decide the final state; read/write the authoritative source with appropriate business synchronization.

## 8. Mutation Tokens in the SDK: Flow-Based Pattern

This section explains the **code concept** for choosing freshness based on a known mutation. Exact `MutationState` API names and how tokens are obtained must be checked against the documentation of the Couchbase Java SDK version in use.

~~~java
// Pseudocode: illustrates the flow, not a standalone compilable snippet.

// 1. Write document via SDK KV; obtain result containing mutation metadata.
var mutationResult = orders.upsert(documentId, jsonBody);

// 2. Build mutation state from the result/token of the write just performed.
var state = MutationState.from(mutationResult);

// 3. Query by field; require the index to catch up to the obtained state.
var result = cluster.query(
    sql,
    queryOptions()
        .parameters(params)
        .consistentWith(state)
);
~~~

To use this pattern, import `MutationState`, `queryOptions`, and declare `orders`, `sql`, and `params` according to the actual API. This is not a complete copy-paste Java snippet; the goal is to understand the **mutation → token/state → query relationship**.

### 8.1. Why not just track the client machine's clock?

You cannot derive a safe consistency token simply from `Instant.now()` on the client. Clocks between client and cluster are not index sequence metadata. A mutation token is data provided by the API/database to express the observed mutation bound; if no suitable token is available, use another consistency mechanism such as `request_plus` or adjust UX to read by key.

### 8.2. When do you need to aggregate multiple tokens?

A workflow may create several documents and then need a query to see those mutations. The state may need to aggregate tokens across the right scopes/partitions to ensure the query is fresh enough. Do not take an arbitrary single token and assume it represents all changes across every collection and transaction.

At the same time, you must verify **compatibility among the token, keyspace, Query Service, and API**. If a write operation cannot supply the required mutation metadata, the application must choose an explicit fallback rather than silently assuming the query has the desired freshness.

## 9. How Do Spring Data Repository and CouchbaseTemplate View This Issue?

Spring Data Couchbase helps developers work with entities:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerId(String customerId);
}
~~~

Illustrative service:

~~~java
public OrderDocument placeAndOpenDetail(OrderDocument order) {
    OrderDocument saved = orders.save(order);
    return orders.findById(saved.getId())
            .orElseThrow();
}
~~~

Here, after `save`, the service reads directly by the known ID. It does **not** depend on a secondary index to see the new document in normal circumstances.

If the service instead does:

~~~java
public List<OrderDocument> placeAndListHistory(
        OrderDocument order) {

    OrderDocument saved = orders.save(order);
    return orders.findByCustomerId(saved.getCustomerId());
}
~~~

then the second call is a field query; if the default scan consistency does not require the newest index, the list may not yet contain the newly created Order.

**Do not equate "Repository for the same entity" with "same consistency".** Repository handles mapping and operation selection; the Data Service and Query/Index Service still follow the semantics of their respective access paths.

### 9.1. Configuring query consistency at the Spring Data layer

Mechanisms may exist to configure consistency through `CouchbaseTemplate`/query options, repository configuration, or SDK integration depending on the version. However, do not invent annotations or method names for `findByCustomerId`.

A safe workflow:

1. Identify your Spring Boot, Spring Data Couchbase, and SDK versions.
2. Check the corresponding API to configure scan consistency for the specific query/operation.
3. If the abstraction does not expose all needed options, create a gateway using the SDK Query API in the persistence layer for specialized queries.
4. Write integration tests for read-after-write; do not only mock the Repository.
5. Monitor latency and timeouts after enabling higher consistency.

**CouchbaseTemplate** does not replace the meaning of `request_plus`, and a `@Query` method does not guarantee the index is fresh unless configured properly. Verify using real results and the options passed to the SDK.

## 10. Limitations of request_plus and at_plus

### 10.1. They do not turn a query into a fixed historical snapshot

With index-waiting modes, what is primarily guaranteed is **the data bound to which the index has caught up before the query scans**. You should not expect the query to return the exact document state from the time the application previously read it, because other mutations can still happen.

Example:

~~~text
T0: A saves Order with status=CREATED
T1: A obtains mutation token
T2: B updates Order to CONFIRMED
T3: A queries consistentWith(token T0)
~~~

Query T3 is not required to return `CREATED`. It may see `CONFIRMED` if the index has already updated with B's mutation. What the token confirms is **not using an index state older than the requested bound**, within the scope and conditions supported by the API.

### 10.2. They do not guarantee business ordering between two requests

Two independent requests can execute and write data in different orders. If an order can transition `CREATED → CONFIRMED` only once, you need **CAS, conditional state checks, or transactions** to protect the operation. Query consistency does not turn a check-then-write into an atomic operation.

### 10.3. They do not solve missing or wrong index issues

If SQL++ needs to query by `customerId` but the collection lacks an appropriate index, `request_plus` does not create the index. The query may fail or be slow due to an unsuitable scan plan. Prepare indexes, inspect `EXPLAIN`, and monitor the Index Service.

### 10.4. They do not replace durability

A write with stronger durability may wait for durable persistence/replication conditions. It **does not force GSI indexes to reflect the mutation immediately** under the default query policy. Conversely, `request_plus` waits for the index to update but does not alter the durability of the preceding mutation.

## 11. TTL, Deletions, Updates, and Search Indexes

### 11.1. How does TTL affect freshness?

A session document has a 30-minute expiry. At expiration time, Couchbase has mechanisms to treat the document as expired on read, although physical data cleanup and index cleanup may run on separate schedules.

What to distinguish:

- **KV get for an expired session:** under expiry semantics, do not consider an expired document valid merely because it may not have been physically purged yet.
- **SQL++ query on an index:** index freshness and reflection of expiry must be considered as a data change; do not use a lagging query index to validate a token/session.
- **JSON field `expiresAt`:** this is not automatic TTL; if you only add this field without setting expiry metadata, Couchbase will not auto-expire the document.
- **Login business logic:** besides KV expiry, still verify token state, revoke/logout status, and access permissions per security design.

Orders and customer data generally should not have short TTLs merely because the system supports expiry features.

### 11.2. Search/FTS is a different index path

Full-Text Search (FTS) has a **separate Search index** for text analysis, relevance, and ranking. It does not use the same SQL++ secondary index created to filter `customerId`.

After a write, the Search index may also not reflect the mutation immediately. If Search returns a deleted product ID or stale inventory status, fetch authoritative data again before making a purchase decision.

**Do not copy SQL++'s `QueryScanConsistency.REQUEST_PLUS` call verbatim to the Search API**. Search has different consistency capabilities/semantics depending on SDK/Server version. Verify them separately.

### 11.3. SQL++ operations do not necessarily use the same secondary index path

Couchbase has multiple query execution methods and index types; a query using a specialized key lookup or a different plan can have different performance semantics. This lesson focuses on the scenario of **SQL++ filtering JSON fields based on a secondary index** — the common path for Spring Data derived queries. Do not conclude "every SQL++ statement must wait on GSI" without checking the actual plan.

## 12. CAS, Transactions, and Multiple Documents: Three Different Questions

Suppose a business flow creates an order and deducts inventory:

~~~text
A. Write Order document
B. Deduct Stock document
C. Query Order history by customerId
~~~

We must separate three questions:

| Question | Related tool |
| --- | --- |
| If two employees edit the same Order concurrently, how do we avoid lost updates? | CAS / `@Version` / optimistic locking |
| If A succeeds while B fails, how do we preserve business invariants? | Multi-document transaction or compensating workflow, depending on requirements |
| After A commits, why doesn't C see the Order yet? | Secondary index freshness / SQL++ scan consistency |

Even after a transaction commits, queries outside the transaction via an index must still obey the read/consistency semantics of that query. Do not assume that transaction commit guarantees all different indexes and search systems update instantaneously.

Conversely, enabling `request_plus` for C **does not turn A and B into an atomic transaction**.

### 12.1. Protecting the invariant "only one order per idempotency key"

If an Order creation request times out, the client may retry. Reading the Order list via SQL++ to check whether the order "already exists" can lag and is not the sole way to prevent duplicates. Use a unique **idempotency key**, conditional creation by key/record, and store processing results per business rules. After a timeout, checking state by key can determine whether the change occurred without relying on index lag.

### 12.2. Updating status and immediately viewing details

A route updating Order status using `@Version` receives the result of `save` and immediately returns the saved entity or re-reads KV by ID if needed. There is no need to query by `status` just to prove a single Order's change took place. This reduces dependence on index freshness and is easier to reason about.

## 13. Choosing Freshness by API Requirement

| API / use case | The real question | Usually suitable strategy |
| --- | --- | --- |
| `GET /orders/{id}` | Order ID already known | KV `findById`; enforce authorization |
| Confirmation page right after `POST /orders` | Newly created order has a specific ID | Return saved entity/ID or KV read |
| `GET /customers/{id}/orders` | History of multiple Orders | SQL++ + index; choose consistency by UX |
| Internal report for the previous day | Short delay is acceptable | Default SQL++ if SLA allows, or separate aggregated data |
| Listing newly created Order that must appear immediately | List query must be up-to-date | `request_plus` or mutation-based consistency if supported; weigh cost |
| Confirm order only if current status is valid | Write decision on one Order | KV + CAS/conditional write; do not rely on lagging index |
| Search products by natural keywords | Search index/FTS query | Design Search freshness separately; verify source state |
| Validate session ID | Is the session still valid at access time? | KV by token key + expiry/revocation policy |
| Check whether email is not yet registered | Uniqueness under contention | Appropriate conditional write/transaction; query only for UX assistance |

**A valuable design rule:** If a request already knows the **document key**, do not force it through a secondary index query just to "read it back". If a request genuinely needs to find multiple documents by field, define a **freshness SLA** instead of unconditionally enabling `request_plus`.

## 14. Performance Trade-offs When Requesting Fresher Indexes

### 14.1. What makes up query latency?

For a SQL++ query:

~~~text
Total response time
  = network wait
  + wait for index to reach required consistency
  + query planning/execution
  + fetch/projection/sort
  + transfer results back to application
~~~

When using `not_bounded`, the query skips an active step waiting for the index to catch up to a high watermark like `request_plus`. When `request_plus` is enabled, query latency can stretch if mutation rates are high or the Index Service is busy. If timeouts are set too short, errors and retries can spike, amplifying load.

**Do not conclude** increased latency is caused by Spring Data being slow without measuring Query/Index Service. Separate index wait time from the query plan's scan/sort time.

### 14.2. Trade-off selection table

| Priority | Option worth trying | What to measure |
| --- | --- | --- |
| Low latency, slightly stale data acceptable | `not_bounded` | Rate of queries missing new mutations, p95/p99 |
| Need query "fresh up to when request started" | `request_plus` | Index wait time, timeouts, throughput |
| Need query to see mutations just made by the app flow | `consistentWith(MutationState)` when suitable tokens exist | Token management overhead, latency, fallback |
| Need to view one exact document just written | KV by ID | KV latency, document/connection errors |
| Need to protect update decisions under concurrency | CAS or transactions | Conflict rate, idempotency, retries |

Also consider **UX mechanisms**: after placing an order, immediately display the newly saved order from the response while the history list refreshes afterward. This satisfies the user experience without forcing every query to wait on the index.

## 15. Integration Testing: Demonstrating Freshness Levels

Do not merely mock the Repository and conclude consistency is correct. You need a real or equivalent Couchbase environment with bucket/scope/collection and secondary indexes properly created.

### 15.1. Recommended test suite

1. Create a new Order, receive success from the KV write, read back by key, and verify the body.
2. Query `WHERE customerId = ...` at the default level. Record the result; **do not assert it must fail or must be delayed**: an index on an idle cluster can catch up very quickly.
3. Run the same query with `request_plus`. Verify the newly created document appears when index, permissions, and configuration are proper.
4. Update the `status` field, verify KV after write, and query by `status` at chosen consistency levels.
5. Delete the document and confirm KV returns not-found; observe query/index behavior per policy.
6. Increase mutation load in a controlled way to measure p95/p99 and timeouts of `request_plus` queries versus `not_bounded`.
7. If using mutation tokens, build state from the write and query with `consistentWith`; record results and latency.
8. Test CAS conflicts independently, avoiding confusion with index lag.
9. If sessions use TTL, test behavior after expiry and distinguish it from index-based queries.

### 15.2. Java integration test example for request_plus

The following test directly illustrates the SDK, assuming `Cluster` is injected and a valid collection and index are created before the test runs:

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

public class IndexFreshnessIT {
    private final Cluster cluster;
    private final Collection orders;

    public IndexFreshnessIT(Cluster cluster) {
        this.cluster = cluster;
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    @Test
    void queryWithRequestPlusSeesAcknowledgedOrder() {
        String id = "order::test-" + UUID.randomUUID();
        String customerId = "customer-test-" + UUID.randomUUID();

        orders.upsert(id, JsonObject.create()
                .put("customerId", customerId)
                .put("status", "CREATED"));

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

        // Cleanup according to your actual fixture/teardown mechanism.
    }
}
~~~

This is a **test structure illustration**, not a complete JUnit fixture: to use it directly, integrate `Cluster` creation via Spring Test or Testcontainers, configure injection/lifecycle, prepare indexes, and clean up documents. The query returning results does not prove all transaction or FTS semantics; it checks specifically one SQL++ read-after-write contract with `request_plus`.

### 15.3. Avoid a flawed test asserting "index lag must occur"

Do not write:

~~~text
Write Order
Immediately run default query
assert result DOES NOT contain Order
~~~

That test can be **flaky**, because the index may have updated in time. Instead of demanding that lag always appears, use tracing/measurements to observe behavior and verify higher consistency modes when real SLAs require them.

## 16. Production Observability and Troubleshooting

| Symptom | Check first | Suggested action |
| --- | --- | --- |
| Detail API sees Order, history does not | KV path vs. SQL++, scan consistency, and index status | Define freshness SLA; `request_plus` query or UX immediately showing saved order |
| `request_plus` query slow after heavy write burst | Index lag, Index Service CPU/memory, mutation rate, timeout | Measure indexer and query wait; tune capacity/consistency |
| SQL++ reports missing index | Keyspace, permissions, index existence, and query plan | Create/adjust appropriate index, run `EXPLAIN` |
| Query by status returns different result right after update | Index not yet caught up with mutation or query plan | Confirm source via KV, review scan consistency |
| Session deleted yet a search screen still shows it | Search/secondary index freshness | Do not validate sessions using search; check KV and security state |
| Duplicate Order created after timeout | Non-idempotent retry, inferring from lagging index query | Identify operation/idempotency key, check state by key |
| An update is lost | Missing CAS/conditional write | Use `@Version`/CAS, review conflict handling |
| KV get in another region sees stale value | Replica/cross-region replication semantics | Identify active/replica/cluster read path |

Metrics to collect: **KV read/write latency**, **SQL++ query latency**, **index update lag**, **scan consistency mode**, **query timeout/error rate**, **mutation throughput**, **CAS conflict rate**, and **Data/Query/Index Service CPU/memory**. Combine with tracing carrying correlation IDs to know which request wrote and which query ran afterward.

When debugging, do not log credentials, session tokens, or full customer personal information. If IDs must be logged for correlation, consider masking or partially hashing them according to the application's data policy.

## 17. Common Misconceptions

| Misconception | Accurate distinction |
| --- | --- |
| "If `save` succeeds, every query sees it immediately" | KV by key and SQL++ via index have different update paths |
| "Both are in Repository so consistency is identical" | Identical Java API style does not change Data and Query/Index Service semantics |
| "Not appearing in SQL++ means the insert failed" | It may just be index lag; verify via key and write status |
| "`request_plus` ensures all parallel requests are serialized" | It only sets an index scan bound; it is not a replacement for transaction isolation |
| "`at_plus` returns the document version from exactly when I wrote" | The index may see later mutations; tokens do not specify a historical snapshot |
| "Enabling `request_plus` makes index queries faster" | It may increase wait time; it does not improve the query plan |
| "Strong durability means `request_plus` is unnecessary" | Durability and query freshness are two independent properties |
| "CAS makes secondary indexes update immediately" | CAS only governs concurrency conditions on mutations |
| "TTL is the `expiresAt` field in JSON" | Expiry is document metadata, not automatically inferred from a field |
| "Search FTS reuses SQL++'s `request_plus`" | Search API has its own consistency model; verify by version |
| "Timeout means the operation definitely did not run" | The outcome may be ambiguous; retries require idempotency and verification |

## 18. Exercises and Self-Check Questions

### Exercise A — Order confirmation page

A user just created an Order and the backend returned `orderId`. The next page only needs to display the order number, status, and total amount of **that exact Order**.

**Question:** Should you use `findById` or query `WHERE customerId = ...`?

**Suggested answer:** Use the saved entity or `findById(orderId)` via KV. There is no need to depend on a secondary index to display a document whose ID is already known.

### Exercise B — Newly created order history

Immediately after placing an order, the history screen must include the new order in the list of the 20 most recent orders.

**Question:** What options are available?

**Suggested answer:** SQL++ with appropriate consistency such as `request_plus`, or mutation state/token if the API provides it; or update the UI from the newly created Order while the list refreshes. Consider p95 latency and concurrent mutations.

### Exercise C — Two requests updating status concurrently

A and B both read Order `CREATED`. A confirms it successfully, and B resubmits the stale version. B enables `request_plus` when querying history.

**Question:** Does enabling high consistency prevent B from overwriting?

**Answer:** No. You need CAS/`@Version` or conditional write operations. `request_plus` only relates to index freshness during queries.

### Exercise D — Unique email

Two customers register with the same email simultaneously. Both run SQL++ `WHERE email = ...`, see no results, and then create Customers with two different UUIDs.

**Question:** Is `request_plus` the sole sufficient guarantee against duplicates?

**Answer:** No. Even if the query is fresh at scan time, two requests can still race between check and insert. You need conditional write/transaction invariants or an appropriate ID/email mapping design.

### Exercise E — Expired session

A session has a 15-minute TTL, and the application looks up sessions by querying `WHERE customerId = ...` to decide whether the user is still logged in.

**Question:** Is this a safe design?

**Suggested answer:** Do not use potentially lagging index results as the source for authentication decisions. Use the session key/expiry path and revocation/permission checks per security design.

### Quick Questions

1. **Does KV by key require a secondary index?** No, when the key is exact and the normal KV path is used.
2. **Can `not_bounded` miss a mutation that just completed?** Yes.
3. **What does `request_plus` wait for?** Relevant indexes to catch up to the request bound before scanning.
4. **What does `consistentWith(MutationState)` aim for?** The query sees that the index has advanced at least past the mutations described by the state when supported by the API.
5. **Does `request_plus` turn a series of save calls into a transaction?** No.
6. **Is a KV read from a replica necessarily as fresh as active?** You should not assume so.
7. **Must a default integration test observe index lag to be considered valid?** No; the index may update very quickly.
8. **When should you measure index lag and p95/p99 query latency?** When designing freshness SLAs/UX, changing consistency policies, or observing symptoms under load.

## 19. Data Freshness Design Checklist

- [ ] Which APIs know the exact document ID and can read KV instead of querying by field?
- [ ] Which SQL++ queries rely on secondary indexes, and with which query plans/indexes?
- [ ] Is the freshness requirement *delay-tolerant*, *fresh up to query time*, or *must see specific mutations*?
- [ ] Is there a clear choice among `not_bounded`, `request_plus`, and version-appropriate mutation-based consistency?
- [ ] Which mutations need tokens; can the Spring Data flow obtain/pass tokens?
- [ ] Do query timeouts account for index wait time? Are there bounded retries and idempotency?
- [ ] Are any business decisions improperly relying on lagging index queries?
- [ ] Does CAS/`@Version` protect concurrent writes; do transactions protect multi-document workflows where needed?
- [ ] Are sessions/TTL and Search indexes handled under their own semantics?
- [ ] Are integration tests, query plans, and index lag metrics in place under representative load?

## 20. Conclusion

**Reading by key and querying via index differ in both access path and data freshness.** `findById` usually reads KV directly by document ID without waiting for a secondary index. In contrast, SQL++ queries on JSON fields usually use indexes updated from mutations, so under default consistency they may temporarily not see the newest data.

In the **Spring Data Couchbase** access layer, choose the read path based on real requirements: **when the ID is known, prefer KV; when searching sets of documents by condition, use SQL++ with an appropriate index and scan consistency**. Use `request_plus` when you must wait for the index to catch up to the query bound, and mutation state/tokens when you need to see observed writes and the API supports it; balance freshness against latency. At the same time, separate index freshness from **CAS, TTL, durability, transactions, replica reads, and Search consistency** so the system is both business-correct and stable in performance and operations.

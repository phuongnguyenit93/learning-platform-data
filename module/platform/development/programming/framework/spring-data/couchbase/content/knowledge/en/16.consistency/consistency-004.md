# Choosing Consistency Level per Template Query in Spring Data Couchbase

## 1. Objectives and Questions to Answer

In **Spring Data Couchbase**, `CouchbaseTemplate` is an API for working with documents and queries directly at a more flexible level than Repository. When writing a method using `findByQuery(...)`, developers can decide **scan consistency for that individual query**, instead of forcing every query in the application to share the same data freshness level.

The central question of the **Consistency** chapter:

> When a SQL++ query via a secondary index needs to see newly acknowledged mutations, how do you instruct the Index Service to catch up with the data without forcing other queries to wait unnecessarily?

Spring Data Couchbase provides two key approaches in modern version lines:

~~~java
// Option 1: option on the fluent query operation.
template.findByQuery(OrderDocument.class)
        .withConsistency(QueryScanConsistency.REQUEST_PLUS)
        .matching(query)
        .all();

// Option 2: option placed in the Query object.
Query query = Query.query(QueryCriteria.where("customerId").is(customerId))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
~~~

Both approaches target **the scan consistency of the SQL++ query**. Do not set two conflicting levels on the same query and expect the framework to guess your intent; in this lesson, each example will choose **one** place to declare consistency.

After this lesson, you will be able to:

1. Distinguish `NOT_BOUNDED` and `REQUEST_PLUS` for queries executed via an index.
2. Write a DAO using `CouchbaseTemplate.findByQuery(...).withConsistency(...).matching(...).all()`.
3. Set `Query.scanConsistency(...)` on an individual Query when appropriate for the API.
4. Use `ReactiveCouchbaseTemplate` without accidentally blocking WebFlux.
5. Design freshness policies according to use case, SLO, pagination, and timeout budgets.
6. Distinguish scan consistency from KV, CAS, TTL, durability, and transactions.
7. Write integration tests and observability to verify both behavior and configuration choices.

The scope of the **SPRING_DATA_COUCHBASE** module is broader than queries alone: building a data layer with document mapping, Repository, Template, and SQL++, along with designing bucket/scope/collection, indexes, TTL, CAS, transactions, reactive APIs, performance, and operations. This lesson focuses on **setting consistency per Template call**.

## 2. A Practical Scenario: Creating an Order While Loading History

A sales system has collection `shop.sales.orders`. An order has metadata key `order::o-1001` and JSON body:

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 259000
}
~~~

A user places an order and the application saves the document successfully. Afterward, the application has two needs:

- **View the exact order just saved:** it already has ID `order::o-1001`, so KV by key can be used.
- **View the customer's 20 newest orders:** filter by `customerId`, sort by `createdAt`, which must use a field query and an appropriate index.

These two needs do not necessarily require the same read policy.

~~~mermaid
flowchart TD
    A["App saves Order successfully"] --> D[("Couchbase Data Service")]
    D --> E["KV get by document ID"]
    D --> M["Mutation stream updates index"]
    M --> I[("Index Service")]
    I --> Q["SQL++ query via Template"]
    E --> K["Details of one Order"]
    Q --> L{"How fresh must the list be?"}
    L -->|Brief delay allowed| N["NOT_BOUNDED"]
    L -->|Need index to catch up to request bound| R["REQUEST_PLUS"]
~~~

After writing, the KV path usually reads the document via the active data path by the known key, while the secondary index may update more slowly. `NOT_BOUNDED` does not wait for the index to be fresh before scanning; `REQUEST_PLUS` requires waiting for the appropriate index bound at query time. Both are still queries **over live data**, not a way to create a new transaction.

## 3. Framing Concepts Correctly: Query Consistency Is Not Consistency for All Operations

| Mechanism | Question answered | Controlled by `withConsistency(REQUEST_PLUS)`? |
| --- | --- | --- |
| KV read by ID | What is the current document at this key? | No, this is not a SQL++ index scan |
| Secondary index scan | How far has the index used by the query caught up with mutations? | **Yes**, if the query goes through the corresponding mechanism |
| CAS / optimistic locking | Has the document been edited since I read it? | No |
| Durability | What level of durable acknowledgment did the write reach? | No |
| TTL/expiry | When does the document expire? | No |
| Multi-document transaction | Do multiple mutations share commit boundaries? | No |
| Replica or cross-cluster read | How far has the copy caught up with the source? | No |
| Search/FTS freshness | What changes has the Search index reflected? | No; Search has its own consistency API |

Suppose you update `status` from `CREATED` to `CONFIRMED` and save successfully. A SQL++ query `WHERE status = "CREATED"` using an unrefreshed index may still be affected by the stale index state. A `REQUEST_PLUS` query may need to wait for the index to reflect mutations up to the requested bound.

However, `REQUEST_PLUS` **does not create a fixed snapshot** at the time of that update; another request can continue changing the order to `CANCELLED`. Seeing a newer value in a query is not a consistency bug.

## 4. Two Modes Chosen per Query

### 4.1. NOT_BOUNDED

`QueryScanConsistency.NOT_BOUNDED` means: the query **does not require waiting** for the index to update to the bound of all recent mutations before scanning.

Characteristics:

- Can return results faster when the index is still catching up with data.
- May temporarily miss new documents or retain information regarding modified/deleted documents, depending on the query plan.
- Does **not** mean "must return stale data": the index may already be fresh enough.
- Suitable for lists or reports that tolerate observable lag.

### 4.2. REQUEST_PLUS

`QueryScanConsistency.REQUEST_PLUS` requires relevant indexes to **reach the query's consistency bound** before scanning. This is the choice when the application requires field queries to include changes acknowledged prior to the query bound, provided the data still matches `WHERE` and is not excluded by `ORDER BY/LIMIT`.

Characteristics:

- Enables read-after-write via field-based SQL++ queries without holding mutation tokens.
- Can cause the query to **wait on the Index Service**, increasing latency or timing out if the index lags.
- Does not automatically create indexes, fix broken queries, guarantee uniqueness, or synchronize all services.
- Mutations **after the query bound** can still occur; do not assume all rows reflect a single unchanging point in time.

### 4.3. Decision table

| Need | Suggested policy | Reason |
| --- | --- | --- |
| Periodically refreshed report, tolerates lag | `NOT_BOUNDED` | No need to pay index wait cost |
| Order history required to reflect just-completed write | `REQUEST_PLUS` | Query waits for index to reach appropriate bound |
| Read one Order just written whose ID is already known | KV `findById` | No secondary index needed |
| Check email uniqueness under concurrent requests | Appropriate conditional write/transaction | Scan consistency does **not** make check-then-insert atomic |
| Confirm Order only if status is valid | KV + CAS/conditional write | Resolve contention on the write path |
| Natural-text search | Search API + Search index | Do not use SQL++ scan consistency in place of Search |
| Query must see specific known mutations via token | Mutation-state-based consistency if stack supports | Different mechanism, typically requiring tokens and matching API |

The right mindset is **freshness SLO per use case**, rather than "higher is always better".

## 5. Preparing Entity, Keyspace, and Index

Assume the application has bucket `shop`, scope `sales`, and collection `orders` already created. Illustrative entity:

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

    public OrderDocument() { }

    public OrderDocument(
            String id, String customerId,
            String status, String createdAt, long totalVnd) {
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
    public void setStatus(String status) { this.status = status; }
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

- `@Id` maps the document key metadata, not necessarily a JSON body field that always exists.
- `@Version` binds to CAS to support optimistic locking on writes, **different** from index freshness.
- `@Scope` and `@Collection` specify the keyspace per your Spring Data version's capabilities. Configuring only the bucket does not automatically move entities into the desired collection.
- `createdAt` in the example is a UTC ISO-8601 string with consistent formatting. If using `Instant`, check the converter and the actual data type stored in the index.

Starter Spring Boot configuration:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: YOUR_COUCHBASE_USERNAME
    password: YOUR_COUCHBASE_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

Real credentials must come from secrets/environment variables; do not put real passwords into source control. The cluster and account must have proper Data/Query permissions. `findByQuery` requires a secondary index for filtering and sorting predicates.

Illustrative SQL++:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

Example query serving the history page:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt, o.totalVnd
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

This is an illustrative query, not necessarily identical verbatim to SQL++ generated by Spring Data. Generated SQL++ may add type discriminator conditions and metadata to reconstruct entities. Check `EXPLAIN`, the index used, query permissions, and actual row counts.

## 6. Preferred Approach: Choosing Consistency Directly on the Fluent Template Operation

A readable approach in a DAO is calling **`withConsistency(...)`** on the result of `findByQuery(Entity.class)`. This method accepts the Java SDK `QueryScanConsistency` enum and applies it to **that query execution**.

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
public class OrderQueryDao {

    private final CouchbaseTemplate template;

    public OrderQueryDao(CouchbaseTemplate template) {
        this.template = template;
    }

    public List<OrderDocument> listByCustomer(
            String customerId, QueryScanConsistency consistency) {

        Query query = query(where("customerId").is(customerId))
                .with(Sort.by(Sort.Direction.DESC, "createdAt"))
                .limit(20);

        return template.findByQuery(OrderDocument.class)
                .withConsistency(consistency)
                .matching(query)
                .all();
    }
}
~~~

Note on the name `query`: the static method `Query.query(...)` and the local variable `Query query` coexist validly when declared; once the variable is built, the call on the fluent Template receives the right object.

Usage from an application service:

~~~java
import static com.couchbase.client.java.query.QueryScanConsistency.NOT_BOUNDED;
import static com.couchbase.client.java.query.QueryScanConsistency.REQUEST_PLUS;

List<OrderDocument> ordinary =
        dao.listByCustomer("c-1001", NOT_BOUNDED);

List<OrderDocument> mustIncludeAcknowledgedWrites =
        dao.listByCustomer("c-1001", REQUEST_PLUS);
~~~

These are **two calls to the same DAO** requesting different consistencies. No need to create two Template beans, change global configuration, or attach `@ScanConsistency` to an entire Repository.

### 6.1. Why use QueryCriteria instead of concatenating SQL++ manually?

`QueryCriteria.where("customerId").is(customerId)` expresses the condition in a structured way so Spring Data translates it into the appropriate query and bindings. Do not concatenate user input strings into SQL++ like this:

~~~java
// Avoid: user data becomes part of the SQL++ syntax.
String sql = "SELECT * FROM orders WHERE customerId = '"
        + customerId + "'";
~~~

For complex queries, mapping and binding may need additions or SDK `QueryOptions` with parameters. Regardless of the API chosen, control injection, tenant permissions, and data projections.

### 6.2. Why limit to 20 rows?

`REQUEST_PLUS` does not keep a query lacking `LIMIT` from returning hundreds of thousands of documents. For order history, limit on the server and design pagination. When using `Sort`, ensure `createdAt` has a consistent type/format and an index supporting the filter/sort.

### 6.3. When should you use `one()` instead of `all()`?

`all()` returns the query's result set. If a domain invariant guarantees at most one document matches the condition and the API uses `one()`, handle the zero-result or multiple-result cases. For customer email, if uniqueness is not protected on the write path, do not assume `one()` enforces uniqueness by itself. When the document's metadata ID is already known, prefer KV `findById(...).one(id)`.

## 7. Second Approach: Attaching Consistency to the Query Object

The `org.springframework.data.couchbase.core.query.Query` class supports `scanConsistency(QueryScanConsistency)`. You can create a **new Query object per call**, set the appropriate level, and pass it to `matching(query)`.

~~~java
import static org.springframework.data.couchbase.core.query.Query.query;
import static org.springframework.data.couchbase.core.query.QueryCriteria.where;

import java.util.List;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;

public class OrderQueryObjectDao {
    private final CouchbaseTemplate template;

    public OrderQueryObjectDao(CouchbaseTemplate template) {
        this.template = template;
    }

    public List<OrderDocument> byStatus(
            String status, QueryScanConsistency consistency) {

        Query criteriaQuery = query(where("status").is(status))
                .scanConsistency(consistency)
                .limit(50);

        return template.findByQuery(OrderDocument.class)
                .matching(criteriaQuery)
                .all();
    }
}
~~~

In this approach, **the Query object carries the consistency**, while the fluent operation does not call `withConsistency(...)` separately. Both options are part of modern Spring Data Couchbase APIs; verify the corresponding behavior in the version managed by your project's Spring Boot BOM.

### 7.1. Do not hold a mutable Query as a shared variable

Dangerous pattern:

~~~java
// DO NOT share a Query and mutate policy across requests.
private static final Query SHARED =
        query(where("status").is("CREATED"));

// Request A: SHARED.scanConsistency(REQUEST_PLUS)
// Request B: SHARED.scanConsistency(NOT_BOUNDED)
~~~

`Query.scanConsistency(...)` mutates the instance configuration. If the same object is reused and modified concurrently, two requests can interfere with each other's settings. **Reuse the `CouchbaseTemplate` bean**, but construct a new `Query` per method/request or use immutable structures managed by the application.

### 7.2. Do not create two conflicting configuration sources

Avoid:

~~~java
Query query = query(where("status").is("CREATED"))
        .scanConsistency(QueryScanConsistency.NOT_BOUNDED);

template.findByQuery(OrderDocument.class)
        .withConsistency(QueryScanConsistency.REQUEST_PLUS)
        .matching(query)
        .all();
~~~

Even if the version defines a clear precedence, this snippet forces readers to guess the intent. Good practice is **choosing policy in only one place per query**; if an organization needs layer overrides, establish explicit precedence contracts and tests.

## 8. Choosing Policy Based on Each Use Case's SLO

Do not accept `REQUEST_PLUS` directly from public query parameters without limits because clients could force expensive index waits across the system. One solution is defining your own domain policy:

~~~java
public enum OrderReadFreshness {
    ALLOW_INDEX_LAG,
    REQUIRE_CURRENT_INDEX
}
~~~

Map the policy to the SDK enum at the persistence boundary:

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;

public final class QueryFreshnessPolicy {
    private QueryFreshnessPolicy() { }

    public static QueryScanConsistency forOrderList(
            OrderReadFreshness freshness) {

        return switch (freshness) {
            case ALLOW_INDEX_LAG ->
                    QueryScanConsistency.NOT_BOUNDED;
            case REQUIRE_CURRENT_INDEX ->
                    QueryScanConsistency.REQUEST_PLUS;
        };
    }
}
~~~

Service:

~~~java
public List<OrderDocument> recentOrdersForCustomer(
        String customerId, boolean justPlacedOrder) {

    OrderReadFreshness freshness = justPlacedOrder
            ? OrderReadFreshness.REQUIRE_CURRENT_INDEX
            : OrderReadFreshness.ALLOW_INDEX_LAG;

    return orderQueryDao.listByCustomer(
            customerId,
            QueryFreshnessPolicy.forOrderList(freshness));
}
~~~

The snippet above expresses a **simple example policy**, not a security signal. In practice, the service must know whether the prior write flow completed in the same keyspace, enforce load limits, and may choose to **return the just-saved Order** instead of re-running a history query.

### 8.1. Benefits of decoupling policy from SDK APIs

- The service speaks in domain language: "the post-checkout list must be fresh".
- The persistence layer is responsible for translating into a consistency option.
- Testing the policy does not require connecting to Couchbase; testing **query correctness** still requires a real database.
- You can swap strategies when adopting mutation tokens, caches, or dedicated read models without rewriting every controller.

### 8.2. When should the DAO accept the enum directly?

If the DAO is strictly for internal application code, accepting `QueryScanConsistency` directly is also reasonable. Too many low-value abstraction layers make code harder to read. Choose the simplest approach that still protects intent and SLOs.

## 9. Configuration Scope: One Query vs. Template-Wide Default

`CouchbaseTemplate` may have a default scan consistency configured via bean/configuration depending on version. Entity `@Document` or Repository may also carry consistency metadata. However, the goal of this lesson is **per-query selection**.

| Where consistency is chosen | Expected impact scope | Pros | Risks |
| --- | --- | --- | --- |
| `withConsistency(...)` on fluent operation | Single query call | Clear, localized, easy to test | Code duplication if many queries share a policy |
| `Query.scanConsistency(...)` | Query instance passed to Template | Lives alongside filter/sort/limit | Mutable Query if reused |
| Entity/repository metadata | Multiple operations related to type | Less configuration repetition | May unintentionally wait on index |
| Template default | Multiple queries through same bean | Consistent default policy | Harder to differentiate fast endpoints |
| SDK `QueryOptions.scanConsistency(...)` | One SQL++ SDK query | Direct control | Bypasses some Spring Data mapping/converters |

**Recommendation for Query DAOs:** start with `withConsistency(...)` or `Query.scanConsistency(...)` per call. Only promote to a broader default if **all** related queries share the exact same SLO and you have measured the impact.

### 9.1. Repository `@ScanConsistency` does not replace Template Query settings

`@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)` belongs to `org.springframework.data.couchbase.repository` and typically configures **repository queries**. It is not a required annotation for Template-based DAOs and should not be viewed as a way to change every SQL++ query in the application.

Example:

~~~java
@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
List<OrderDocument> findByCustomerId(String customerId);
~~~

This is how you declare it on a Repository method. For custom Template queries, use `withConsistency(...)` right at execution time, which works well when different business requests require different freshness. Pay attention to precedence among configurations if your project combines multiple layers; verify via integration tests on your exact version stack.

## 10. Distinguishing findById and findByQuery in Template

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public class OrderDetailDao {
    private final CouchbaseTemplate template;

    public OrderDetailDao(CouchbaseTemplate template) {
        this.template = template;
    }

    public OrderDocument load(String documentId) {
        return template.findById(OrderDocument.class)
                .one(documentId);
    }
}
~~~

Here `documentId` must have the full form used by the application, such as `order::o-1001`. The `findById` operation is the **KV** path, not a SQL++ secondary-index scan. Setting `REQUEST_PLUS` on a list query will not affect this KV command.

Classification diagram:

~~~mermaid
flowchart TD
    A{"Is the document ID known?"}
    A -->|Yes| K["template.findById(...).one(id)"]
    A -->|No, need to filter by field| Q["template.findByQuery(Entity.class)"]
    K --> G["KV, no secondary index needed"]
    Q --> P{"Must query reflect recent mutations up to request bound?"}
    P -->|Yes| R["withConsistency(REQUEST_PLUS)"]
    P -->|No| N["withConsistency(NOT_BOUNDED)"]
    R --> IDX["SQL++ / Index Service"]
    N --> IDX
~~~

This can cut latency substantially in flows that **just wrote a document and know its key**: immediately return the `save/upsert` result or re-read via KV instead of forcing a field query to wait on the index.

## 11. ReactiveCouchbaseTemplate: Per-Flux/Mono Consistency

A Spring WebFlux application can use `ReactiveCouchbaseTemplate`. The reactive fluent query interface also supports `withConsistency(QueryScanConsistency)` in compatible versions.

~~~java
import static org.springframework.data.couchbase.core.query.Query.query;
import static org.springframework.data.couchbase.core.query.QueryCriteria.where;

import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.domain.Sort;
import reactor.core.publisher.Flux;

public class ReactiveOrderQueryDao {

    private final ReactiveCouchbaseTemplate template;

    public ReactiveOrderQueryDao(
            ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    public Flux<OrderDocument> recentForCustomer(
            String customerId, QueryScanConsistency consistency) {

        Query query = query(where("customerId").is(customerId))
                .with(Sort.by(Sort.Direction.DESC, "createdAt"))
                .limit(20);

        return template.findByQuery(OrderDocument.class)
                .withConsistency(consistency)
                .matching(query)
                .all();
    }
}
~~~

`Flux<OrderDocument>` is a 0..n stream of results. It **does not make SQL++ queries faster**, does not make indexes instantaneously consistent, and does not eliminate the wait cost when using `REQUEST_PLUS`.

### 11.1. Chaining write-before-query

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import com.couchbase.client.java.query.QueryScanConsistency;

public Flux<OrderDocument> saveThenLoadRecent(
        Mono<OrderDocument> savePublisher,
        String customerId) {

    return savePublisher.thenMany(
            reactiveOrderQueryDao.recentForCustomer(
                    customerId,
                    QueryScanConsistency.REQUEST_PLUS));
}
~~~

The example assumes `savePublisher` holds an actual write operation and `reactiveOrderQueryDao` is injected. `thenMany` ensures the query publisher is subscribed **after** the save publisher completes successfully, though it does not create a transaction. If the write fails, the query does not proceed along the success path.

**Do not use:**

~~~java
// Wrong on WebFlux event-loop:
List<OrderDocument> rows = blockingTemplate
        .findByQuery(OrderDocument.class)
        .all();
return Mono.just(rows);
~~~

The snippet above executes blocking I/O before constructing the `Mono`. Use `ReactiveCouchbaseTemplate` directly when a non-blocking pipeline is needed. If a blocking client must be integrated temporarily, isolate it on a bounded blocking scheduler, though that does not make the underlying access non-blocking.

### 11.2. Backpressure does not bypass indexes or query row counts

Reactive `Flux` helps coordinate results, but do not query the entire history and apply `take(20)` in Java to replace server-side `LIMIT 20`. Paginate in the `Query` object and control downstream concurrency; index freshness is a separate concern from backpressure.

## 12. Pagination, Sorting, Projection, and Data Freshness

A `REQUEST_PLUS` query that waited for the index to catch up can still **not return the document you expected** due to query logic:

- `WHERE` does not match.
- Wrong customerId/tenantId parameter.
- `ORDER BY` and `LIMIT` push the document off the page.
- Document changed after the consistency bound.
- Generated query has a mismatched type discriminator.
- Entity maps to the wrong scope/collection.
- Query plan does not use the expected index.
- Timeout/permission errors are masked into an empty list by the application layer.

Therefore, separate:

1. **Query semantics:** filters, sorting, projections, tenant, and page.
2. **Query index freshness:** the mutation bound the index must catch up to.
3. **Domain consistency:** whether CAS/transactions are needed to protect invariants.

### 12.1. Query object with limit and sort

~~~java
Query query = Query.query(
        QueryCriteria.where("customerId").is("c-1001"))
        .with(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")))
        .limit(20);
~~~

The snippet above illustrates the intent of **stable sorting**. Note: the Java entity's `id` field typically maps to document ID metadata, **not necessarily a JSON body field**. Which SQL++ expression `Sort.by("id")` translates to depends on mapping; do not treat this illustration as a guaranteed `META().id` tie-breaker in every version. If pagination requires a metadata ID tie-breaker, inspect the generated SQL++ and choose explicit queries/projections or SDK queries.

### 12.2. Do not confuse LIMIT with a read-your-writes guarantee

A newly created Order missing from the 20 newest orders may happen because there are newer Orders per sort order; the index may be completely fresh. Before raising consistency, verify ID, conditions, sort order, pagination, and the source document.

### 12.3. Count and other Template operations

Template has operations like `count(Query, Class<?>)`, `exists`, or `removeByQuery` depending on version capabilities. For index-based aggregate/count queries, set the policy on the **specific Query/operation**; do not assume a setting on `findByQuery` carries over to other methods in the application. For conditional SQL++ deletions, also evaluate concurrency, atomicity, and business safety; do not choose consistency as a substitute for transactions.

## 13. When You Need Mutation-Token Consistency

Alongside `NOT_BOUNDED` and `REQUEST_PLUS`, the Couchbase Java SDK supports asking a query to wait for the index to reflect **specific observed mutations** via a mutation token/state, commonly called `at_plus` or consistent-with.

Concept:

~~~text
SDK KV upsert Order A  -> mutation token A
SDK KV upsert Order B  -> mutation token B
                           |
                           v
                    MutationState(A,B)
                           |
                           v
          Query requests consistent-with(state)
                           |
                           v
             Index catches up to specified bounds
~~~

### 13.1. How does it differ from REQUEST_PLUS?

- `REQUEST_PLUS` waits for the index up to the appropriate data bound of the new request.
- Mutation-state-based consistency waits for the specific mutations listed in the state, when supported by the API.
- A token/state does **not** represent a fixed historical snapshot or a transaction ID.

### 13.2. How is it used with Template?

Template fluent interfaces may have `consistentWith(...)` methods in some versions, though you must distinguish overloads or deprecated methods from `withConsistency(QueryScanConsistency)`. When passing a `MutationState`, consult the exact Java API version and verify signatures; do not pass an invented token or client-machine timestamp.

If the Spring Data layer does not return the token needed from `save` for a specific flow, an **SDK gateway** can capture mutation results and pass the mutation state to an SDK query. When doing so, maintain matching keyspace, permissions, JSON mapping, and CAS logic with other code paths.

**Recommendation:** Introduce mutation tokens into the application only when you need to distinguish one request's writes from other mutations. For most typical Template queries, first decide cleanly between `NOT_BOUNDED` and `REQUEST_PLUS`.

## 14. When to Drop Down to the Couchbase Java SDK?

If Template does not expose a specific option in the version in use, you can call the Java SDK Query API directly with `QueryOptions`.

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public class RawOrderQueryGateway {
    private final Cluster cluster;

    public RawOrderQueryGateway(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult listForCustomer(
            String customerId, boolean fresh) {

        String sql = """
            SELECT META(o).id AS documentId,
                   o.customerId, o.createdAt, o.status
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            ORDER BY o.createdAt DESC
            LIMIT 20
            """;

        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(fresh
                        ? QueryScanConsistency.REQUEST_PLUS
                        : QueryScanConsistency.NOT_BOUNDED);

        return cluster.query(sql, options);
    }
}
~~~

The SDK returns `QueryResult`/raw rows; it **does not automatically apply all Spring Data annotations and converters**. An SDK SQL++ query may not automatically add `_class` filters and mapping metadata like Template does. Even slight differences in JSON shape, discriminator, or projection can cause the two API layers to return different results despite identical consistency.

The SDK fits specialized operations such as sub-document, KV mutation options, or token-based consistency if your Template version lacks them, but do not overuse it just because `withConsistency(...)` syntax was unclear.

## 15. CAS, TTL, Transactions, and Durability: Boundaries Not to Mix

### 15.1. CAS: preventing lost updates on one document

~~~text
A reads Order, CAS = C1
B reads Order, CAS = C1
A edits status, write succeeds -> CAS = C2
B tries to write old object with CAS = C1 -> conflict
~~~

`@Version` in Spring Data Couchbase can enforce optimistic locking via CAS. Enabling `REQUEST_PLUS` on a Template query does **not** stop B from overwriting A if the write path lacks proper CAS/conditional checks.

### 15.2. TTL: documents auto-expire via metadata

A session with a 30-minute TTL must set expiry metadata via a supported API, not merely add an `expiresAt` JSON field. Search/index queries can lag in reflecting expiry. Therefore, do not validate a session solely with a field-based Template query at default consistency; check by session key and revocation/expiry rules.

### 15.3. Transactions: multiple documents must succeed together

If creating an Order also deducts Inventory in two documents, you need an appropriate Couchbase transaction or compensating/idempotent workflow. `REQUEST_PLUS` does not turn `order.save` and `inventory.save` into a single transaction and does not replace handling ambiguous commits.

### 15.4. Durability: durable write guarantees differ from fresh index guarantees

Durability controls the required level of mutation persistence acknowledgment. SQL++ consistency controls the index bound before scanning. A high-durability write does **not** automatically make `NOT_BOUNDED` queries see it immediately, nor does a `REQUEST_PLUS` query change the write's durability.

### 15.5. Prefer authoritative sources

Do not use a field-based Template query against a potentially lagging index to decide email uniqueness, inventory availability, or payment state. For business invariants, design IDs/conditional writes/CAS/transactions/idempotency on the **write path**.

## 16. Performance Analysis and Timeout Budgets

When a query runs with `REQUEST_PLUS`, total latency can include:

~~~text
Request -> Query Service
   + plan the query
   + wait for Index Service to reach consistency bound
   + scan/fetch/filter/sort/project
   + transfer rows back to application
   + map into Java entities
~~~

With `NOT_BOUNDED`, the query does not need to wait for the index to reach a bound like `REQUEST_PLUS`, though scan/fetch/sort costs can still be high if the index/SQL++ design is poor.

| Signal | What to measure | Suggested action |
| --- | --- | --- |
| p95/p99 spikes only with REQUEST_PLUS | Index wait and mutation backlog | Size Index Service or apply policy selectively |
| Both modes are slow | Query plan, sort/fetch, network | `EXPLAIN`, indexes, projections, pagination |
| REQUEST_PLUS times out during bulk writes | Index catching up | Set reasonable query timeouts, shed load, review SLO |
| Many requests wait concurrently | Concurrency, scheduler/thread pools | Bound load and monitor queues |
| Missing results even when REQUEST_PLUS succeeds | Filters/limits/mapping/tenant/type metadata | Debug query instead of raising consistency |
| WebFlux query blocks event loop | Using blocking Template in reactive handler | Switch to Reactive Template or isolate blocking |

### 16.1. Consistency can become a shared endpoint cost

If a service invokes three `REQUEST_PLUS` queries sequentially, total latency can add multiple wait intervals. For time-budgeted requests, optimize the **workflow** rather than just individual queries. When an Order ID is already available, a KV get can avoid SQL++ queries and index waits altogether.

### 16.2. Do not auto-retry every timeout error

A query timeout is not necessarily a data error; distinguish query/cluster failures, index lag, permissions, and request budgets. For writes, timeouts can leave commit outcomes ambiguous; require idempotency and status checks before retrying. For read queries, bounded retries with backoff can make sense, though hammering an overloaded Index Service with retries can amplify an outage.

## 17. Integration Tests: Proving Per-Query Policies Work

Mocking `CouchbaseTemplate` can verify that the DAO **picks the right enum**, yet cannot verify that the Index Service caught up with mutations. You need both **unit tests for policy** and **integration tests against a real Couchbase instance**.

### 17.1. Designing a non-flaky test

1. Prepare a dedicated test bucket/scope/collection and appropriate secondary indexes.
2. Generate random Order IDs and customerIds to avoid colliding with other data.
3. Write the Order via Template/Repository and confirm the result.
4. Read `findById` by key to verify the source document.
5. Run a `NOT_BOUNDED` query and record the result; **do not assert it must miss the Order**.
6. Run a `REQUEST_PLUS` query without concurrent mutations/deletions; verify the Order appears when `WHERE` and `LIMIT` allow.
7. Clean up fixtures and measure p95/p99 timings under representative background write load.
8. Verify the Query Service receives the expected consistency policy via traces/query request diagnostics if checking configuration, since returning rows alone does not prove `REQUEST_PLUS` was used.

### 17.2. Spring Boot integration test example

This example assumes `OrderDocument` from section 5, a `CouchbaseTemplate` bean, and an online `customerId` index:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.data.couchbase.core.query.Query.query;
import static org.springframework.data.couchbase.core.query.QueryCriteria.where;

import java.time.Instant;
import java.util.UUID;

import com.couchbase.client.java.query.QueryScanConsistency;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;

@SpringBootTest
class TemplateConsistencyIT {

    @Autowired
    private CouchbaseTemplate template;

    @Test
    void requestPlusFindsPreviouslyInsertedOrder() {
        String id = "order::test-" + UUID.randomUUID();
        String customerId = "customer-test-" + UUID.randomUUID();

        OrderDocument order = new OrderDocument(
                id, customerId, "CREATED",
                Instant.now().toString(), 250000L);

        boolean saved = false;
        try {
            template.insertById(OrderDocument.class).one(order);
            saved = true;

            Query requestQuery = query(
                    where("customerId").is(customerId))
                    .limit(50);

            boolean found = template.findByQuery(OrderDocument.class)
                    .withConsistency(QueryScanConsistency.REQUEST_PLUS)
                    .matching(requestQuery)
                    .all()
                    .stream()
                    .anyMatch(o -> id.equals(o.getId()));

            assertTrue(found);
        } finally {
            if (saved) {
                template.removeById(OrderDocument.class).one(id);
            }
        }
    }
}
~~~

This is a **fixture-dependent test example**: you must prepare a test cluster and indexes, configure permissions, handle test isolation, cleanup, and timeouts/ambiguous mutations. If an insert actually wrote data yet the client did not receive an ACK, the `saved` flag might not flip; real suites need a prefix-based cleanup mechanism to avoid accumulating stray data. Never run data-deleting tests against production.

### 17.3. Do not write tests forcing NOT_BOUNDED to be stale

~~~text
Insert Order
Query NOT_BOUNDED
assert result DOES NOT contain Order   // Wrong: the index may catch up very quickly.
~~~

`NOT_BOUNDED` merely does not **demand** the index be fresh up to the request bound; it does not force the engine to ignore existing mutations. A stable test verifies what is promised, not the chance of random delay.

### 17.4. Verifying precedence between the two ways of setting it

If a project supports both `Query.scanConsistency(...)` and `withConsistency(...)`, maintain a test or check for the internal convention: **do not pass two conflicting policies on the same query**. Data-only tests might happen to yield identical results; if you must confirm the policy actually sent to the SDK, use metrics/traces or query configuration logs in the test environment.

## 18. Error Handling and Troubleshooting

| Symptom | Likely cause | Approach |
| --- | --- | --- |
| `findById` sees Order, `findByQuery` does not | Index lag under NOT_BOUNDED | Choose REQUEST_PLUS where needed, or return saved Order |
| REQUEST_PLUS makes API slow | Index backlog, waiting for query bound | Measure Index Service, timeouts, and load |
| REQUEST_PLUS query returns missing rows | `WHERE`, `LIMIT`, mapping, tenant filter, post-query mutation | Check KV source and generated SQL++ |
| Query fails due to missing index | Index not created or not online | Prepare index; run `EXPLAIN` |
| Field query searches wrong collection | Wrong scope/collection mapping | Check `@Scope`/`@Collection` and configuration |
| Java does not resolve `withConsistency` | Wrong library/version or different fluent interface call | Consult Java API for your exact Spring Data version |
| Legacy code uses `consistentWith(QueryScanConsistency)` | Older API or changed signature | Prefer `withConsistency` if version supports; check overloads |
| Using a shared Query object and policy drifts | Mutable query state | Construct a fresh Query per request |
| WebFlux gets blocked | Calling `CouchbaseTemplate` instead of Reactive Template | Use reactive API end-to-end |
| Session just deleted yet query still sees ID | Index lag, TTL/cache | Validate session by key and security state |
| Frequent CAS conflicts | Hot document/concurrent writes | Handle optimistic locking, review aggregate boundaries |
| Duplicate Order created after timeout | Missing idempotency | Check by key and guard the write path |

**Do not swallow all exceptions into an empty list.** Returning empty on timeouts/index errors can mislead domain logic into thinking "no order exists" or "email is unregistered", causing wrong decisions. Distinguish genuinely empty results from connection/query failures.

## 19. Practical Exercises

### Exercise A — Separate policies for two endpoints

A system has:

- `GET /orders/report`: periodically refreshed report, tolerates a few seconds of lag.
- `GET /customers/{id}/orders` right after `POST /orders`: must include the newly created order if it is among the 20 most recent.

**Requirement:** Write two methods calling the same `OrderQueryDao` with different policies.

*Suggested solution:* `NOT_BOUNDED` for the report; `REQUEST_PLUS` for the list requiring freshness. Ensure query, index, sort, and limit are accurate.

### Exercise B — Query object

A DAO builds a Query with `status = "CONFIRMED"`, limit 50.

**Requirement:** Set `REQUEST_PLUS` on the **Query instance** rather than on the fluent operation.

~~~java
Query q = Query.query(QueryCriteria.where("status").is("CONFIRMED"))
        .limit(50)
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);

return template.findByQuery(OrderDocument.class)
        .matching(q)
        .all();
~~~

Assume the code resides in a method with the proper return type and the `template` bean is injected.

### Exercise C — An Order already has a key

A service just saved an order and has `saved.getId()`. It uses `findByQuery` by `customerId` with REQUEST_PLUS just to retrieve that exact order again.

**Question:** Which path is better?

*Suggested solution:* Return the saved entity or `template.findById(OrderDocument.class).one(saved.getId())`. There is no need to wait for an index to read a document whose key is clear.

### Exercise D — Lost update

A and B both read an Order in CREATED state. A confirms it, and B attempts to update the stale version. B enables REQUEST_PLUS on a Template query.

**Question:** Does REQUEST_PLUS prevent overwrites?

*Suggested solution:* No. Use `@Version`/CAS or conditional mutations on the write path and handle conflicts.

### Exercise E — Reactive

Migrating `listByCustomer(...)` to WebFlux; a developer writes `Mono.just(blockingTemplate.findByQuery(...).all())`.

**Question:** Is it non-blocking?

*Suggested solution:* No, because the blocking query executes before the Mono is created. Use `ReactiveCouchbaseTemplate` and return `Flux` in the pipeline.

### Exercise F — Testing freshness

A team writes a test requiring a NOT_BOUNDED query to miss a new Order at least once.

**Question:** Is the test valid?

*Suggested solution:* No. Index lag is non-deterministic. Verify REQUEST_PLUS through its promised behavior; measure index lag via separate metrics.

## 20. Self-Check Questions

1. **What does `withConsistency(REQUEST_PLUS)` control?** The freshness bound required for scanning the index of a SQL++ query.
2. **Does it make `findById` faster or fresher?** Not that mechanism; `findById` is KV by key.
3. **Key characteristic of NOT_BOUNDED?** Does not actively wait for the index to reach the request's mutation bound; may return unrefreshed data.
4. **Can REQUEST_PLUS increase latency?** Yes, if it must wait on the index.
5. **How is it declared on a Query object?** `query.scanConsistency(QueryScanConsistency.REQUEST_PLUS)`.
6. **Why avoid sharing a mutable Query?** Concurrent requests can interfere with one another when changing sort/limit/consistency.
7. **Is Repository `@ScanConsistency` mandatory for Template?** No; fluent Template can choose policy directly per query call.
8. **If REQUEST_PLUS misses an Order, what should you inspect?** Keyspace, fields/filters, type discriminator, sort/limit, index state, errors, and concurrent mutations.
9. **How does CAS differ from scan consistency?** CAS checks mutation concurrency; scan consistency requires index freshness for queries.
10. **If you want mutation-token consistency, should you use the client machine's timestamp?** No; you need tokens/state provided by the database/SDK.
11. **Does Reactive Template make indexes update instantaneously?** No; it changes the I/O orchestration model.
12. **Does a request right after writing need to re-query via index to display the saved Order?** Usually no; the saved entity or KV by ID suffices for that purpose.

## 21. Implementation Checklist

- [ ] Identified which use cases need **one document by key** and which genuinely need SQL++?
- [ ] Checked SQL++ indexes/filters/sorts/projections with `EXPLAIN`?
- [ ] Selected freshness policy per **individual Query/operation**, avoiding unintentional index waits across all endpoints?
- [ ] Used `withConsistency(...)` **or** `Query.scanConsistency(...)` cleanly without conflicting policies?
- [ ] Constructed fresh Query instances per request while reusing the Template bean?
- [ ] Distinguished `NOT_BOUNDED`/`REQUEST_PLUS` and accepted latency trade-offs?
- [ ] Verified `ORDER BY`, `LIMIT`/pagination, and tenant filters?
- [ ] Matched scope/collection declarations with the cluster and granted required account permissions?
- [ ] Defined freshness SLAs; measured p50/p95/p99 query latency under background mutation load?
- [ ] Controlled timeouts/retries without treating query errors as empty lists?
- [ ] Designed CAS, TTL, transactions, durability, and idempotency separately?
- [ ] Used Reactive Template on reactive paths if WebFlux requires non-blocking I/O?
- [ ] Built read-after-write integration tests, verifying configuration via traces when needed?
- [ ] Avoided tests demanding NOT_BOUNDED always return stale data?
- [ ] Set up secret-safe logging/tracing and Index/Query Service metrics for slow-system diagnostics?

## 22. Technical Documentation for Version Reference

Related APIs can be checked in the official Spring Data Couchbase documentation; consult the exact version line your project uses:

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Couchbase `Query` API: `scanConsistency(QueryScanConsistency)`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/Query.html).
- [Couchbase `QueryCriteria`: `where`, `is` and conditions](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/QueryCriteria.html).
- [Fluent find-by-query `withConsistency(QueryScanConsistency)`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableFindByQueryOperation.FindByQueryWithConsistency.html).
- [Reactive find-by-query `withConsistency(QueryScanConsistency)`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ReactiveFindByQueryOperation.FindByQueryWithConsistency.html).

Reference docs verify **API signatures and usage** and do not replace testing on your actual Java, Spring Boot, Spring Data Couchbase, Couchbase Java SDK, and Couchbase Server versions.

## 23. Conclusion

**`CouchbaseTemplate` lets you choose consistency per individual SQL++ query**: use `findByQuery(Entity.class).withConsistency(QueryScanConsistency.REQUEST_PLUS).matching(query).all()` when a query must wait for the index to reach the request bound; use `NOT_BOUNDED` when SLAs allow index lag and unnecessary waiting should be avoided. An equivalent approach at the Query class level is `Query.scanConsistency(...)`; choose one clear configuration site per call.

In the **Spring Data Couchbase** access layer, the right choice goes beyond picking an enum. Know whether a query uses KV or an index, target the right bucket/scope/collection, ensure suitable secondary indexes, bound queries, and enforce access control; while keeping CAS, TTL, transactions, durability, token-based consistency, and reactive execution distinct. Setting policy per use case and measuring with integration tests and real metrics lets your system balance **data freshness, latency, and operability**.

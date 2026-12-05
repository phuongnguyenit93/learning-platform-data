# Trade-offs Among Freshness, Latency, and Index Service Load

## 1. The Problem: Three Goals That Cannot Be Optimized in Isolation

In **Spring Data Couchbase**, a user just created an order and received HTTP `201 Created`. When opening the detail page by Order ID, the order already appears; when opening order history by customer ID, the list may not be updated yet. A developer might enable SQL++ `REQUEST_PLUS` so the query waits for the index to catch up, yet afterward p95/p99 latency may rise when the Index Service is busy.

This is a trade-off among three factors:

1. **Data freshness:** how close to recently acknowledged mutations does a query see data?
2. **Latency:** how long does it take to return results per the API contract?
3. **Index Service load:** how many indexes must the Index Service maintain, how many mutations must it process, how large is its backlog, and how many high-consistency queries must it coordinate with?

This lesson belongs to the **Consistency** chapter of the **SPRING_DATA_COUCHBASE** module — building a Couchbase access layer with document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, SQL++, the Java SDK, and reactive APIs. The content connects to bucket/scope/collection design, indexes, CAS, TTL, durability, transactions, and operational readiness.

**Learning objectives:** After this lesson, you can articulate freshness SLOs per API, choose SQL++ `NOT_BOUNDED`, `REQUEST_PLUS`, or mutation-token consistency, optimize indexes/query plans, measure p95/p99 alongside index backlog, detect retry storms, and protect critical business operations without misusing index freshness.

> Effective optimization is not always choosing the freshest data at any cost, but **meeting the exact freshness requirement at a measurable and acceptable cost**.

## 2. Running Scenario: An Order Management System

Suppose the cluster has bucket `shop`, scope `sales`, collection `orders`. One Order:

~~~text
Keyspace: shop.sales.orders
Metadata document ID: order::o-1001
~~~

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "currency": "VND",
  "totalVnd": 420000
}
~~~

The application has four access paths:

| Feature | Example API | Access path | Data expectation |
| --- | --- | --- | --- |
| View newly created Order | `GET /orders/o-1001` | KV by document key | Sees the just-acknowledged operation |
| Order history | `GET /customers/c-1001/orders` | SQL++ by `customerId` | May sometimes require seeing new Order |
| Revenue dashboard | `GET /reports/orders` | SQL++ aggregate / read model | Accepts periodic updates if product permits |
| Confirm order | `POST /orders/o-1001/confirm` | KV mutation + CAS | No lost updates or invalid state transitions |

Reading the same document type does not mean every API needs the same scan consistency. The confirmation page already has the Order ID, whereas a dashboard usually does not need to wait for an index to catch up with every new mutation within milliseconds.

## 3. Why Do Write ACK and Index Visibility Differ?

Couchbase provides a **Key–Value** path via the Data Service to read/write documents by metadata ID. **SQL++** queries filtering multiple documents by JSON fields are typically served by the Query Service with **Global Secondary Indexes (GSI)** maintained by the Index Service.

~~~mermaid
flowchart LR
    APP["Spring Service"] --> WR["Repository/Template/SDK write"]
    WR --> DATA[("Data Service")]
    DATA --> KV["KV get by key"]
    DATA --> STREAM["Mutation update stream"]
    STREAM --> IDX[("Index Service: GSI")]
    IDX --> SQL["Query Service: SQL++"]
    KV --> DETAIL["Details of one Order"]
    SQL --> LIST["List by customerId"]
~~~

Once a KV operation is ACKed, the index may not yet reflect the new mutation. Thus:

~~~text
T0: KV insert Order A succeeds
T1: findById(A) via active KV reads A
T2: Index on customerId is still catching up
T3: SQL++ WHERE customerId = ... in non-waiting mode
    -> may not return A yet
T4: Index has reflected A's mutation
T5: SQL++ with valid filters can return A
~~~

This timeline is **illustrative**, not a guarantee that the index always arrives later by a fixed delay. On a lightly loaded cluster, GSI may have already updated before the first query runs.

### 3.1. A query returning zero rows is not necessarily index lag

Also inspect `WHERE`, `ORDER BY`, `LIMIT`, scope/collection, Spring Data's type discriminator, tenant filters, permissions, query plan, caches, and concurrent mutations. If the query timed out, that is an execution error, **not** proof the document does not exist.

## 4. Three Metrics to Define Before Tuning

### 4.1. Mutation visibility latency

For a mutation `m`, let `t_ack(m)` be the time the client receives acknowledgment and `t_seen(m)` be the earliest time a given query/index path can observe its effect.

Visibility latency is conceptually expressed as:

\[
L_{\mathrm{visible}}(m)=t_{\mathrm{seen}}(m)-t_{\mathrm{ack}}(m)
\]

Do not treat this as a built-in metric measured identically across every Couchbase version. If an application polls every 50 ms looking for a row, the time of first detection is only an **observation sample**, not proof of the exact server index update timestamp.

### 4.2. End-to-end query latency

One breakdown:

\[
T_{\mathrm{query}}\approx T_{\mathrm{network}}+
T_{\mathrm{plan}}+T_{\mathrm{wait-index}}+
T_{\mathrm{scan/fetch/sort}}+T_{\mathrm{transfer/map}}
\]

Components can overlap; this is a **reasoning model**, not the Query Service's exact internal equation. High scan consistency can increase `T_wait-index`; poor indexes/query plans can make `T_scan/fetch/sort` large even when the index is completely fresh.

### 4.3. Index Service load

Do not look at CPU alone. Monitor:

- Mutation rate and GSI update backlog/lag.
- Number of indexes, sizes, partition counts, memory, and disk I/O.
- Ongoing index builds/rebalances/recoveries.
- Number of queries needing index scans and queries waiting on consistency.
- Timeout/retry rates capable of amplifying load.
- Resource contention among Index, Query, and Data Services per topology.

**An important distinction:** `REQUEST_PLUS` does not by default re-index every mutation an extra time. GSI already has to be maintained from source changes. High consistency primarily adds a constraint that **the query must wait for the index to reach a bound**, bringing waiting time, concurrency, and resource pressure; actual load increases must be measured rather than guessed from the option name.

## 5. Comparing NOT_BOUNDED, REQUEST_PLUS, and AT_PLUS

| Mode | Index bound required | Needs mutation token? | Trade-off |
| --- | --- | --- | --- |
| `NOT_BOUNDED` | Does not require waiting for index to catch up to new write bound before scanning | No | Can be stale; usually avoids extra consistency wait time |
| `REQUEST_PLUS` | Waits for relevant indexes to reach the query's bound per server semantics | No | Can raise latency/timeouts during index backlog |
| `AT_PLUS` / `consistentWith(state)` | Waits for index to reflect supplied mutation tokens | Yes | Can target specific writes; requires managing tokens and fallbacks |

### 5.1. NOT_BOUNDED does not mean mandatory staleness

`NOT_BOUNDED` allows the Query Service to scan the current index without waiting for a latest update bound. If the Index Service already updated in time, the query can still return fresh data. Therefore never write integration tests asserting that **every `NOT_BOUNDED` query must miss a newly inserted Order**.

### 5.2. REQUEST_PLUS does not create a fixed snapshot

`REQUEST_PLUS` waits for the index to advance to the request's consistency bound before scanning. It does not block mutations occurring after the query starts; it does not freeze a historical snapshot at the exact moment of `save`. An Order can be updated or deleted afterward and the query result can reflect the newer state.

### 5.3. AT_PLUS is not always faster than REQUEST_PLUS

`MutationState` can help wait specifically for mutations the application observed instead of a broader request bound. However, if the partition holding the mutation token has a large lag, the query will still be slow. Furthermore, scan/sort/fetch time does not vanish. **Measure on your real workload** before claiming latency benefits.

## 6. A Hypothetical Timeline Showing the Trade-off

The timestamps below are **simulated examples**, not benchmarks or Couchbase timing rules:

| Event | Illustrative timestamp | Interpretation |
| --- | --- | --- |
| KV write ACKed | 10:00:00.000 | Write result received |
| KV get by Order ID | 10:00:00.010 | Sees Order |
| NOT_BOUNDED starts | 10:00:00.015 | Does not wait for new consistency bound |
| NOT_BOUNDED returns | 10:00:00.029 | May not contain Order yet |
| REQUEST_PLUS starts | 10:00:00.030 | Requires index to reach bound |
| GSI processes mutation | 10:00:00.105 | Index is fresh enough for Order |
| REQUEST_PLUS returns | 10:00:00.125 | Can include Order if query is valid |

When backlog is low, both queries can be similarly fast. When backlog is high, `REQUEST_PLUS` can slow down noticeably or hit timeouts. Enabling `REQUEST_PLUS` does not turn a wrong `WHERE` into a right one or turn `LIMIT 20` into an unbounded query.

## 7. How Does Index Lag Affect Latency?

~~~mermaid
flowchart TD
    W["Mutation rate increases"] --> B["Index update backlog"]
    I["Too many indexes / insufficient resources"] --> B
    B --> WAIT["REQUEST_PLUS / AT_PLUS queries wait longer"]
    WAIT --> CON["More concurrent in-flight HTTP requests"]
    CON --> TMO["Timeouts / retries"]
    TMO --> LOAD["Query load and concurrency rise"]
    LOAD --> WAIT
    Q["Resource-heavy SQL++ scan/sort"] --> LOAD
~~~

This is a **possible amplification loop**, not a mandatory behavior of every deployment.

For a stable system, Little's Law offers an intuitive view:

\[
N\approx\lambda W
\]

Here `N` is the average number of requests in the system, `\lambda` is throughput, and `W` is the time a request spends inside. If waiting for the index increases `W` while incoming request rate does not drop, concurrent requests can climb, bringing memory/connection pressure and timeout risks.

**Do not conclude the Index Service is the bottleneck before measuring.** A query can be slow due to network, a poor query plan, sorting many rows, or blocking application I/O, even when the index is completely caught up.

## 8. Distinguishing Index Update Load from Query Load

The Index Service must maintain relevant GSI structures whenever documents change. Index count, indexed fields, data size, and write rate affect overall maintenance cost.

A Query Service using GSI to scan and fetch rows can consume significant CPU/memory/network; SQL++ needing heavy sorting/fetching also affects throughput. However:

- Creating **one more index** can increase ongoing maintenance work.
- Enabling **`REQUEST_PLUS` on a query** does not automatically create an extra index copy or rewrite every mutation; it tells the query to wait for a bound.
- Many queries waiting concurrently can increase pressure on the system when combined with timeouts and retries.
- A covering index can avoid fetching document bodies yet makes the index larger and more expensive to update.
- The KV path by key skips the secondary-index scan step for a single document.

When tuning, inspect both **index update metrics** and the **query plan**, instead of just flipping consistency enums and comparing latencies.

## 9. First Optimization Step: If You Know the Key, Use KV

If a controller just saved an Order:

~~~java
OrderDocument saved = repository.save(newOrder);

// Can return the saved representation to the confirmation page.
return saved;
~~~

When you want to check that exact document again:

~~~java
OrderDocument detail = repository.findById(saved.getId())
        .orElseThrow();
~~~

You do not need SQL++ `WHERE customerId = ...` just to look up an Order whose ID is already known.

Illustrative SDK KV:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public class OrderKvGateway {
    private final Collection orders;

    public OrderKvGateway(Cluster cluster) {
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    public JsonObject getById(String documentId) {
        return orders.get(documentId).contentAsObject();
    }
}
~~~

Note: `documentId` must be the full metadata key, such as `order::o-1001`. Reads from replicas, another cluster, or caches do not necessarily share the same freshness as the active KV path. A write timeout does not mean the write definitely failed — idempotency and verification by key are needed.

## 10. Designing Secondary Indexes Around Access Patterns

Suppose SQL++ lists the customer's 20 newest orders:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt, o.totalVnd
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Starter index:

~~~sql
CREATE INDEX ix_orders_customer_date
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

This is an **illustrative option**. Production indexes must be evaluated with `EXPLAIN`, data distribution, projections, and Spring Data's generated SQL++ (which may add a type discriminator).

| Index option | Potential benefit | Cost |
| --- | --- | --- |
| Single key `customerId` | Relatively compact | May require heavy sorting |
| Composite `(customerId, createdAt DESC)` | Can support both filter and sort | Maintenance cost on mutations |
| Covering index containing SELECT fields | Can avoid document fetches | Larger index, extra RAM/disk/update cost |
| Multiple near-duplicate indexes | Can serve various specific queries | Total maintenance and governance cost rises |

There is no rule saying "more indexes means faster". On write-heavy workloads, redundant indexes can worsen GSI backlog and force `REQUEST_PLUS` queries to wait longer.

### 10.1. Query plan inspection remains mandatory

Check:

~~~sql
EXPLAIN
SELECT META(o).id AS documentId,
       o.customerId, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = "c-1001"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Look for the appropriate index scan, sort/fetch cost, and projected rows. `REQUEST_PLUS` does not create missing indexes or fix inefficient SQL++.

### 10.2. Pagination reduces scans and traffic

Do not fetch the entire history and call `subList(0, 20)` in Java. Apply `LIMIT`/pagination at the database with stable ordering. Deep offset pagination can be expensive and duplicate/skip rows when data changes; consider appropriate keyset/cursor pagination.

## 11. Selecting Scan Consistency per Query from the Java SDK

Example using Couchbase Java SDK 3.x and an application-managed `Cluster` bean.

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public class OrderHistoryGateway {
    private static final String SQL = """
        SELECT META(o).id AS documentId,
               o.customerId, o.status, o.createdAt
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.customerId = $customerId
        ORDER BY o.createdAt DESC
        LIMIT 20
        """;

    private final Cluster cluster;

    public OrderHistoryGateway(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult history(
            String customerId, QueryScanConsistency consistency) {

        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(consistency)
                .timeout(Duration.ofSeconds(5));

        return cluster.query(SQL, options);
    }
}
~~~

A service can call:

~~~java
import static com.couchbase.client.java.query.QueryScanConsistency.NOT_BOUNDED;
import static com.couchbase.client.java.query.QueryScanConsistency.REQUEST_PLUS;

QueryResult dashboard = gateway.history("c-1001", NOT_BOUNDED);
QueryResult afterCreate = gateway.history("c-1001", REQUEST_PLUS);
~~~

The `5s` timeout is just a placeholder to illustrate the option, **not a standard number**. Choose timeouts from SLOs/HTTP budgets and verify exact SDK/Server version behavior.

SDK queries return raw rows/JSON; they **do not automatically apply all Spring Data converters and entity mappings**. Use named parameters instead of concatenating user input directly into SQL++ to prevent injection.

## 12. Spring Data Repository: Consistency Only on Methods That Need It

~~~java
import java.util.List;

import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerId(String customerId);

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

`findById` normally goes via KV; `findByCustomerId`/`findByCustomerIdAndStatus` typically generate field-based SQL++. For queries with `REQUEST_PLUS`, the Index Service may have to catch up to the request's mutation bound.

### 12.1. Entity mapping

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Field;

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

    @Version
    private Long version;

    public OrderDocument() {}

    // Add constructors/getters/setters for a real application.
}
~~~

`@Id` is the metadata document key, not a JSON field guaranteed to exist. `@Version` supports CAS/optimistic locking, **not** a mutation token for index-waiting queries. Scope/collection annotations and SQL++ generation must be verified on your project's Spring Data Couchbase version stack.

### 12.2. Do not attach a broad policy when only one use case needs freshness

If a dashboard does not need `REQUEST_PLUS` while a post-POST history screen does, keep separate methods or a dedicated custom DAO. Placing `REQUEST_PLUS` on the entire repository type can force ordinary queries to wait on the index unnecessarily.

## 13. CouchbaseTemplate: Configuring at the Exact Operation

~~~java
import static org.springframework.data.couchbase.core.query.Query.query;
import static org.springframework.data.couchbase.core.query.QueryCriteria.where;

import java.util.List;

import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.domain.Sort;

public class OrderQueryDao {
    private final CouchbaseTemplate template;

    public OrderQueryDao(CouchbaseTemplate template) {
        this.template = template;
    }

    public List<OrderDocument> recentForCustomer(
            String customerId, QueryScanConsistency mode) {

        Query q = query(where("customerId").is(customerId))
                .with(Sort.by(Sort.Direction.DESC, "createdAt"))
                .limit(20);

        return template.findByQuery(OrderDocument.class)
                .withConsistency(mode)
                .matching(q)
                .all();
    }
}
~~~

In supporting Spring Data versions, you can set it on `Query`:

~~~java
Query q = query(where("customerId").is(customerId))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .limit(20);

return template.findByQuery(OrderDocument.class)
        .matching(q)
        .all();
~~~

The two snippets illustrate **two places to configure the same kind of policy**. Do not build a query with `NOT_BOUNDED` and then override with `REQUEST_PLUS` at the fluent call if the team has not verified precedence. Query objects can be mutable: create a fresh instance per request and avoid sharing an instance across threads while mutating `scanConsistency`.

## 14. MutationState-Based Consistency When Tokens Exist

With the Java SDK, `MutationResult` can provide a token. The application can combine relevant tokens into a `MutationState` and use SQL++ `consistentWith(state)`.

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryResult;

public class OrderConsistentGateway {
    private final Cluster cluster;
    private final Collection orders;

    public OrderConsistentGateway(Cluster cluster) {
        this.cluster = cluster;
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    public QueryResult createAndQuery(String id, String customerId) {
        MutationResult write = orders.insert(id, JsonObject.create()
                .put("customerId", customerId)
                .put("status", "CREATED"));

        // Check mutationToken() availability and define
        // explicit fallback in production code.
        MutationState state = MutationState.from(write);

        String sql = """
            SELECT META(o).id AS documentId
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            """;

        return cluster.query(
                sql,
                queryOptions()
                        .parameters(JsonObject.create()
                                .put("customerId", customerId))
                        .consistentWith(state));
    }
}
~~~

API signatures and token availability must be verified against your Java SDK/Server version. If no token is present, do not fabricate one from CAS, ID, or client timestamps. When an SLA requires the query to see writes prior to the request, `REQUEST_PLUS` can be a suitable fallback. For a single Order whose ID is known, a KV get may be better.

A state carrying only Order A's token **does not automatically guarantee** the query also sees Order B if two mutations reside on different partitions. Use the proper state aggregation API and test against the real keyspace.

## 15. Reactive: Reduces Thread Blocking, Not Index Wait

In WebFlux, use Reactive Repository or `ReactiveCouchbaseTemplate` to avoid blocking the event loop while waiting on I/O. However, **`REQUEST_PLUS` can still wait on the Index Service**, so response latency, timeouts, and server-side load do not disappear on their own.

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;
import reactor.core.publisher.Flux;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    Flux<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

Example chaining write then query:

~~~java
import reactor.core.publisher.Flux;

public Flux<OrderDocument> saveThenList(OrderDocument order) {
    return reactiveOrders.save(order)
            .flatMapMany(saved ->
                    reactiveOrders.findByCustomerIdAndStatus(
                            saved.getCustomerId(), "CREATED"));
}
~~~

`flatMapMany` ensures the query follows the save success signal in the pipeline. It does not create a transaction. If business only needs to return the new Order, return the save result without querying a list.

Common mistakes:

~~~java
// Not non-blocking because the sync call happens immediately:
Mono.just(syncRepository.findById(id));

// Do not block the WebFlux event loop:
reactiveRepository.findById(id).block();

// Do not fire-and-forget a mutation and immediately run another query:
reactiveRepository.save(order).subscribe();
~~~

Backpressure and concurrency limits in the application help prevent pipeline overload, yet do not fix index plans or make GSI update instantaneously.

## 16. Setting Separate SLOs by Criticality

A requirement saying "data must be realtime" is too vague. Turn it into a contract:

| Use case | Freshness contract | Strategy |
| --- | --- | --- |
| Confirmation page after POST | Show the operation just ACKed | Saved entity/KV |
| History right after POST | Query must include new Order if matching filter/page | REQUEST_PLUS or mutation state when supported |
| Normal history browsing | Can lag per product SLO | NOT_BOUNDED if acceptable |
| Aggregate dashboard | Data updated on a specific cadence | NOT_BOUNDED/read model |
| Confirm Order status | No lost updates | KV + CAS/conditional write |
| Create Order and deduct Inventory | Multiple mutations must succeed together | Transaction/compensation |
| Session authentication | Reject expired/revoked tokens | KV key + expiry/revocation |

Specific latency targets (e.g., p95 under how many ms, how much data lag is allowed) must be **measured and agreed upon with product**. Do not treat an assumed number as a universal guarantee across every cluster.

### 16.1. Degradation strategy

If the Index Service lags, reporting endpoints may be allowed to show delayed data with a last-updated label; conversely, a business flow that forbids stale data should return a meaningful error/timeout or read from the authoritative source. **Do not silently downgrade every `REQUEST_PLUS` query to `NOT_BOUNDED`** just to hide latency if doing so violates correctness.

## 17. Reducing Index Service Pressure Through Architectural Changes

These measures are often more effective than swapping enums:

1. **Return saved results:** Avoid re-querying an Order by field when the key is already known.
2. **Use KV for details:** Separate detail APIs from list APIs.
3. **Prune redundant indexes:** Audit rarely used, duplicate, or access-pattern-mismatched indexes.
4. **Composite indexes matching filters/sorts:** Reduce unnecessary scans, sorts, and fetches.
5. **Projections and pagination:** Fetch only required fields and rows.
6. **Isolate heavy dashboards:** Consider read models or periodic aggregation if freshness permits.
7. **Bound concurrency:** Rate-limit or load-shed expensive queries.
8. **Controlled timeouts and retries:** Prevent request storms during index lag.
9. **Topology-aware capacity:** Measure CPU, memory, disk, and partition/index placement before changing hardware.
10. **Test under write-heavy and read-heavy load:** Do not optimize from a single dev call.

Note: Optimizing one axis can raise costs on another. For example, a covering index reduces fetches while increasing index size and maintenance cost.

## 18. Benchmarks Must Measure Freshness, Latency, and Throughput Together

### 18.1. Preparation

- Isolated cluster/test environment separate from production.
- Bucket/scope/collection and indexes already online.
- Sufficiently large dataset and representative field distributions.
- Document exact Java, Spring Boot, Spring Data Couchbase, Java SDK, and Server versions.
- Mutation workload: insert/update/delete ratios, body sizes, index counts.
- Query workload: KV reads, SQL++ lists, dashboards, ratio of each consistency mode.
- Explicit concurrency, timeout, retry, and network configurations.

### 18.2. Test run matrix

| Run | Write load | Query load | Purpose |
| --- | --- | --- | --- |
| Baseline | Low | NOT_BOUNDED | Query cost without waiting for a high bound |
| Fresh baseline | Low | REQUEST_PLUS | Overhead when index is nearly caught up |
| Write-heavy | Increasing | Both modes | Observe index backlog and tail latency |
| Read-heavy | Moderate | Increasing concurrency | Measure scan/fetch and Query Service |
| Recovery | Drop write load after spike | Queries continue | Measure backlog recovery time |
| Token-targeted | Valid tokens present | consistentWith | Compare against REQUEST_PLUS for same use case |

### 18.3. Results to record

| Measurement | Why needed? |
| --- | --- |
| p50/p95/p99 query latency | See bad tail cases, not just averages |
| Successful throughput | Capacity to serve traffic |
| Timeout, error, retry rate | Impact of backlog and retry storms |
| KV write ACK latency | Separate write bottlenecks from index/query bottlenecks |
| Index update backlog/lag | Evidence of GSI progress |
| Query plan and scan/fetch/sort metrics | Spot slow queries unrelated to consistency |
| Index/Query/Data CPU, memory, disk I/O | Locate where the bottleneck sits |
| Ratio of each consistency mode | Is REQUEST_PLUS enabled too broadly? |

Never invent benchmark numbers. A result recording template:

| Workload | Consistency | p95 (ms) | p99 (ms) | Timeout | Index lag |
| --- | --- | --- | --- | --- | --- |
| Baseline | NOT_BOUNDED | Measured in practice | Measured in practice | Measured in practice | Measured in practice |
| Baseline | REQUEST_PLUS | Measured in practice | Measured in practice | Measured in practice | Measured in practice |
| Write-heavy | NOT_BOUNDED | Measured in practice | Measured in practice | Measured in practice | Measured in practice |
| Write-heavy | REQUEST_PLUS | Measured in practice | Measured in practice | Measured in practice | Measured in practice |

### 18.4. Do not infer exact index lag from client polling

If the first polling query sees an Order at 40 ms after ACK, that does not mean the index updated at **exactly 40 ms**. It could have updated earlier, between two polls. Describe measurement methodology and error bounds before publishing freshness SLOs.

## 19. Integration Tests: Verifying Correctness Separately from Benchmarks

Mocking the Repository cannot verify GSI freshness. Use a real or equivalent Couchbase instance with online indexes and an isolated test namespace.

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
class OrderIndexFreshnessIT {
    @Autowired
    private Cluster cluster;

    @Test
    void requestPlusSeesAcknowledgedOrder() {
        Collection orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");

        String id = "order::it-" + UUID.randomUUID();
        String customerId = "it-customer-" + UUID.randomUUID();
        boolean acknowledged = false;

        try {
            orders.insert(id, JsonObject.create()
                    .put("customerId", customerId)
                    .put("status", "CREATED"));
            acknowledged = true;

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
            if (acknowledged) {
                orders.remove(id);
            }
        }
    }
}
~~~

This is a **fixture-dependent test template**; it does not run standalone unless Cluster, collection, permissions, and indexes are configured. If the insert executed yet the client missed the ACK, `acknowledged` may stay false; production-grade test suites need independent cleanup to remove potentially written data. Never run against production.

**A flawed test:**

~~~text
Insert Order
Immediately query NOT_BOUNDED
assert Order is absent   // Flaky: the index may have updated in time.
~~~

`NOT_BOUNDED` permits unrefreshed results; it does not require them to be stale. Measure performance via dedicated load tests rather than hard latency assertions in noisy CI.

## 20. Runbook When p99 Spikes or Users Report Missing Orders

~~~mermaid
flowchart TD
    A["p99 spikes or history misses Order"] --> B{"Does KV by ID see document?"}
    B -->|No| C["Check ACK, keyspace, replica/cache, timeout"]
    B -->|Yes| D["Check generated SQL++ and EXPLAIN"]
    D --> E{"Query/index/filter correct?"}
    E -->|No| F["Fix index, query, mapping, LIMIT, tenant"]
    E -->|Yes| G["Measure index backlog and scan consistency"]
    G --> H{"Many requests waiting on REQUEST_PLUS?"}
    H -->|Yes| I["Limit load, reduce redundant queries, capacity planning"]
    H -->|No| J["Measure scan/fetch/sort, network, Query Service"]
    I --> K["Compare against freshness and latency SLOs"]
    J --> K
~~~

Handling sequence:

1. Identify the endpoint, query, and timestamp when failures started.
2. Read the source document by key to separate write/keyspace issues from index queries.
3. Check `EXPLAIN`, online index status, filters, type discriminators, and results.
4. Confirm which consistency mode is actually sent to the SDK.
5. Measure index mutation backlog, Query Service latency, and timeouts.
6. Bound retries/concurrency before amplifying the incident.
7. Pick the right change: policy, query/index, workflow, or capacity.
8. Re-measure SLOs; do not conclude data is fresh enough merely because CPU dropped.

**Do not downgrade freshness silently:** If a transactional endpoint requires newly written data to appear, changing `REQUEST_PLUS` to `NOT_BOUNDED` may cut latency while breaking the business contract.

## 21. CAS, TTL, Durability, and Transactions Do Not Replace Scan Consistency

| Mechanism | Problem solved | Do not infer |
| --- | --- | --- |
| CAS / `@Version` | Prevents lost updates on conditional document writes | GSI updates instantaneously |
| Durability | Level of durable/replicated write acknowledgment | Default SQL++ sees it immediately |
| TTL/expiry | Document reaches end of lifetime | JSON field `expiresAt` turns into TTL metadata automatically |
| Multi-document transaction | Multiple mutations commit/rollback together via proper API | All Search/GSI indexes are immediately fresh without policy |
| Query scan consistency | Index bound before SQL++ scan | Atomicity, locks, uniqueness, or authorization |
| Mutation token/state | Query sees specified mutations | CAS, transaction ID, or historical snapshot |
| Search index consistency | Freshness of full-text search | `QueryScanConsistency.REQUEST_PLUS` applies automatically to Search |

A flow that "checks email via SQL++ then inserts Customer" still races even with `REQUEST_PLUS`; protect uniqueness on the **write path** with appropriate keys/conditional inserts or transactions.

A flow creating an Order and deducting Inventory needs transactions or compensating workflows. Scan consistency does not make two `save` calls atomic. For expired sessions, login decisions must rely on authoritative session keys/expiry/revocation, never on a lagging GSI query.

## 22. Reactive Execution and Retries Under High Load

With WebFlux, Reactive Repository/Template prevents blocking threads while waiting on I/O; it **does not** eliminate index wait time. When many `REQUEST_PLUS` query Publishers run concurrently, still:

- Limit concurrency on `flatMap` or at the API gateway.
- Set sensible timeouts matching query/HTTP budgets.
- Avoid calling `subscribe()` and discarding errors.
- Never call `block()` on the event loop.
- Never pull tens of thousands of rows and call `take(20)` instead of SQL++ `LIMIT`.
- Only retry queries on recoverable errors without amplifying backlog.
- On timed-out mutations, preserve the idempotency key; never generate a new ID and retry blindly.

A `REQUEST_PLUS` query failing with timeout **does not** prove the preceding Order creation failed. Separate write outcomes from read-query outcomes to avoid duplicating business actions.

## 23. Applied Exercises

### Exercise A — Confirmation page

After POST, the backend has the Order ID and saved representation. A developer plans to call SQL++ `REQUEST_PLUS` by `customerId` just to fetch that exact saved Order.

**Suggested answer:** Unnecessary. Return the saved entity or read KV by ID, saving query/index waits.

### Exercise B — Slow dashboard

A dashboard tolerates stale figures matching its refresh cadence, yet all queries have `REQUEST_PLUS` enabled. After a write burst, p99 spikes.

**Suggested answer:** Measure index lag, query plans, and SLOs. If product permits, use `NOT_BOUNDED` or a dedicated read model for the dashboard. Do not downgrade endpoints that genuinely need read-after-write.

### Exercise C — Fresh query yet missing Order

SQL++ `REQUEST_PLUS` completes, yet the Order is absent from `LIMIT 20` results.

**Suggested answer:** Inspect `WHERE`, `ORDER BY`, current page, customerId, tenant, type discriminator, keyspace, and newer mutations. Do not blame everything on index lag.

### Exercise D — Creating many more indexes

A team adds five near-similar indexes to speed up Order lists; under write load, index backlog climbs.

**Suggested answer:** Audit access patterns and `EXPLAIN`, remove/consolidate duplicate or unused indexes, and measure both maintenance cost and queries after changes.

### Exercise E — REQUEST_PLUS timeout after POST

Save succeeds, history query times out. The service generates a new UUID Order and retries.

**Suggested answer:** Wrong. A query timeout does not mean the prior write failed; this risks creating duplicates. Use an idempotency key and verify state against the authoritative source.

### Exercise F — Is AT_PLUS always faster?

A developer claims consistent-with `MutationState` is always faster than `REQUEST_PLUS`.

**Suggested answer:** No. Narrower watermarks can reduce waiting, yet the index on that partition can still lag; scan/sort/fetch work also matters.

### Exercise G — Reactive alone

Migrating Spring MVC to WebFlux while keeping the exact same `REQUEST_PLUS` SQL++ and the same indexes.

**Suggested answer:** Thread utilization may improve, yet server index waits and query p99 do not vanish automatically. Optimize data paths, indexes, and concurrency.

### Exercise H — NOT_BOUNDED test

A test asserts that a `NOT_BOUNDED` query right after insert must not see the Order.

**Suggested answer:** Flaky. The index may catch up in time. `NOT_BOUNDED` permits lag; it does not force stale results.

## 24. Production Selection Checklist

- [ ] Is the exact document ID known so KV can be used?
- [ ] Defined separate freshness SLOs per endpoint?
- [ ] Set p95/p99 latency targets and timeout/error budgets?
- [ ] Do SQL++ queries have online indexes and proper `EXPLAIN` plans?
- [ ] Are `WHERE`, `ORDER BY`, `LIMIT`, projections, and tenant filters accurate?
- [ ] Is `NOT_BOUNDED` used only where lag is acceptable?
- [ ] Is `REQUEST_PLUS` attached only where the index must catch up to the request bound?
- [ ] If using mutation state, are valid tokens and explicit fallbacks present?
- [ ] Are index count/size/update backlog monitored?
- [ ] Separated index wait cost from scan/fetch/sort/network latency?
- [ ] Prevented query errors/timeouts from being converted into empty lists?
- [ ] Bounded retries/concurrency so Index Service lag is not amplified?
- [ ] Can the saved entity/KV be returned instead of re-querying after POST?
- [ ] Handled CAS, transactions, TTL, durability, Search freshness, and idempotency independently?
- [ ] Reactive paths non-blocking and free of misplaced manual subscribes?
- [ ] Integration tests verify behavior without forcing `NOT_BOUNDED` to stay stale?
- [ ] Benchmarks include realistic read/write mix, p95/p99, timeouts, and freshness metrics?
- [ ] Runbook checks KV, SQL++, index plans, modes, and capacity in order?
- [ ] Logging/tracing carries enough correlation IDs without exposing secrets/session tokens?

## 25. Conclusion

Balancing **freshness, latency, and Index Service load** starts by picking the right **read path**. When the document ID is known, prefer the saved representation or KV. When querying sets of documents by field, use SQL++ and GSI with `NOT_BOUNDED` when SLOs permit index lag, `REQUEST_PLUS` when waiting for the request's index bound is required, or `MutationState/consistentWith` when targeting specific mutations and supported by the SDK.

Do not treat an enum as the sole optimization lever. Design indexes to match access patterns, bound results, measure tail latency and backlog, keep timeouts/retries/concurrency under control, and enforce invariants with CAS/transactions/idempotency on the write path. A sound choice is one that **meets the exact freshness contract at the lowest verifiable latency and operational cost** on real workloads.

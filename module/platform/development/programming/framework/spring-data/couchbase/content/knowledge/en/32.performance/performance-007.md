# Optimizing Parameterized Queries and Prepared Plans Where Supported by the API

## 1. The Same SQL++ Query Called Thousands of Times: What Can Be Optimized?

In a Spring Data Couchbase system, an order history API typically receives a different `customerId` and `status` on each request. The query logic remains constant:

~~~sql
SELECT META(o).id AS id,
       o.customerId,
       o.status,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "order"
  AND o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

If the application builds a new SQL++ string by interpolating `customerId`/`status` values on every request, it creates an injection risk and produces statements with varying text shapes. That hampers observability, maintainability, and reduces opportunities for query plan reuse.

Two techniques are often discussed together yet are **not the same**:

- **Parameterization:** keeps the SQL++ statement stable and passes values separately from syntax via named or positional parameters.
- **Prepared statements / plan reuse:** instructs the system to prepare and potentially reuse execution plans for matching statement shapes; in the Couchbase Java SDK 3.x, a key API is `QueryOptions.adhoc(false)`.

The lesson **"Optimizing Parameterized Queries and Prepared Plans Where Supported by the API"** belongs to the **Performance** chapter of the **SPRING_DATA_COUCHBASE** module. The module builds a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++; and designs buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices to ensure performance, consistency, and operability.

After this lesson, you will be able to:

1. Write SQL++ with **named** or **positional parameters**, never concatenating user values into statements.
2. Distinguish binding **values** from selecting fields, collections, operators, or sort directions.
3. Use Couchbase Java SDK `cluster.query`/`scope.query` with `QueryOptions.adhoc(false)` when supported by your version.
4. Understand the difference between the initial preparation call and subsequent plan-reusing calls.
5. Recognize prepared-plan limitations around index/schema changes, parameter skew, and dynamic query shapes.
6. Verify generated SQL++ from Spring Data derived queries, `@Query`, and repository projections before optimizing.
7. Preserve query consistency, indexes, authorization, pagination, and response contracts.
8. Measure p50/p95/p99, throughput, query plan/caching behavior, bytes, and errors in fair benchmarks.

Examples target Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, Couchbase Java SDK 3.x, and Couchbase Server with the SQL++ Query service. Exact API names, cache behaviors, and optimizer features depend on version; never infer from one example that every release or every Spring Data abstraction exposes the exact same preparation options.

## 2. Before Optimizing, Pick the Right Access Path

If you already have the **exact document ID** and know the bucket/scope/collection, `CouchbaseRepository.findById` or SDK `Collection.get` usually fits better than writing SQL++ just to read one key.

~~~mermaid
flowchart TD
    A["Data request"] --> B{"Exact document ID known?"}
    B -- "Yes" --> C["KV get / findById / lookupIn"]
    B -- "No, has predicates" --> D["Parameterized SQL++"]
    D --> E{"Query shape repeated often?"}
    E -- "Yes" --> F["Evaluate prepared plan via supported API"]
    E -- "No" --> G["Ad hoc query and measure"]
    F --> H["EXPLAIN + benchmark + consistency"]
    G --> H
    C --> I["No Query service/GSI needed for KV lookup"]
~~~

Examples:

| Requirement | Starting Choice |
| --- | --- |
| Fetch a session by token/key | KV GET, not SQL++ |
| Fetch an order by document ID | Repository `findById` or SDK GET |
| 20 newest orders by customer/status | Parameterized SQL++ + index |
| Top 10 orders by total | SQL++ + index/sort |
| Statistics by status | SQL++ aggregation |
| Full-text search | Search service where appropriate |
| Identical query run thousands of times with different values | Parameterized SQL++, test prepared plans |
| One-off maintenance query | Parameterized query, preparation rarely needed |

**Prepared statements do not make a full scan selective** when indexes and predicates are poor. The right access path and index are always foundational.

## 3. Running Data Model and Query

Collection:

~~~text
Bucket: commerce
Scope: sales
Collection: orders
Document key: order::O-2026-001
~~~

JSON example:

~~~json
{
  "docType": "order",
  "tenantId": "tenant-a",
  "customerId": "u-42",
  "status": "PAID",
  "createdAtEpochMs": 1795582800000,
  "orderSequence": 10051,
  "total": 150000,
  "currency": "VND"
}
~~~

Endpoint:

~~~text
GET /tenants/tenant-a/customers/u-42/orders?status=PAID
~~~

A query with full tenant-isolation predicates:

~~~sql
SELECT META(o).id AS id,
       o.status,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "order"
  AND o.tenantId = $tenantId
  AND o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC, o.orderSequence DESC
LIMIT 20;
~~~

`tenantId`, `customerId`, and `status` in SQL++ are **field names**; the `$` prefix marks **parameter values** sent alongside the query. Bucket/scope/collection are **syntax identifiers**, not values to bind like a customer ID.

### 3.1. Separate Schema, Query Shape, and Values

~~~text
Schema/keyspace:
  commerce.sales.orders

Query shape:
  WHERE tenantId = $tenantId
    AND customerId = $customerId
    AND status = $status
  ORDER BY createdAtEpochMs DESC
  LIMIT 20

Request A values:
  tenantId = tenant-a; customerId = u-42; status = PAID

Request B values:
  tenantId = tenant-a; customerId = u-99; status = SHIPPED
~~~

Both requests share identical statement text and differ only in parameter values. This forms the basis for avoiding unbounded distinct query strings and evaluating prepared plan reuse.

## 4. Anti-Pattern: Concatenating Input into SQL++ Strings

~~~java
// Do not use: user input is injected into query syntax.
String sql =
        "SELECT META(o).id FROM `commerce`.`sales`.`orders` o " +
        "WHERE o.customerId = '" + customerId + "' " +
        "AND o.status = '" + status + "'";
~~~

Problems:

1. Values containing quotes can cause syntax errors.
2. Input can turn into SQL++ syntax if not safely separated.
3. Statement text mutates for every customer/status combination.
4. Metrics and logs can capture sensitive values.
5. Harder to test and govern query shapes.
6. Misses opportunities for prepared plan reuse on repeated shapes.

Do not patch this by manually escaping quotes: **bind values via the API**.

## 5. Named Parameters with Java SDK 3.x

This is the clearest approach to read and maintain when queries have multiple inputs:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;

public final class OrderQueryGateway {

    private final Cluster cluster;

    public OrderQueryGateway(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult findRecent(
            String tenantId, String customerId, String status) {

        String sql = """
                SELECT META(o).id AS id,
                       o.status,
                       o.createdAtEpochMs,
                       o.total
                FROM `commerce`.`sales`.`orders` AS o
                WHERE o.docType = "order"
                  AND o.tenantId = $tenantId
                  AND o.customerId = $customerId
                  AND o.status = $status
                ORDER BY o.createdAtEpochMs DESC,
                         o.orderSequence DESC
                LIMIT 20
                """;

        JsonObject params = JsonObject.create()
                .put("tenantId", tenantId)
                .put("customerId", customerId)
                .put("status", status);

        return cluster.query(
                sql,
                QueryOptions.queryOptions()
                        .parameters(params)
        );
    }
}
~~~

**Note:** the key name inside `JsonObject` is `tenantId` without `$`; `$tenantId` is only in the SQL++ statement.

Binding prevents values in valid parameter slots from being parsed as query syntax. It does not automatically verify whether the user has access to the bound tenant; authorization remains the application's responsibility.

### 5.1. Named Parameters Are Order-Independent

~~~java
JsonObject params = JsonObject.create()
        .put("status", status)
        .put("tenantId", tenantId)
        .put("customerId", customerId);
~~~

With named parameters, key names determine binding. The order of `.put(...)` calls does not change `WHERE` or `ORDER BY` execution.

### 5.2. Do Not Wrap Parameters in Quotes

Wrong:

~~~sql
WHERE o.customerId = '$customerId'
~~~

Inside a string literal, `$customerId` is treated as literal characters, **not a placeholder**. Correct:

~~~sql
WHERE o.customerId = $customerId
~~~

Do not pass a quote-wrapped value or try to escape it into a SQL string literal; bind the plain Java string directly.

## 6. Positional Parameters

SQL++ supports positional placeholders like `$1`, `$2`. The Java SDK accepts `JsonArray` where supported:

~~~java
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.query.QueryOptions;

String sql = """
        SELECT META(o).id AS id, o.status
        FROM `commerce`.`sales`.`orders` AS o
        WHERE o.customerId = $1
          AND o.status = $2
        LIMIT 20
        """;

var result = cluster.query(
        sql,
        QueryOptions.queryOptions()
                .parameters(JsonArray.from("u-42", "PAID"))
);
~~~

In this example, the first element binds to `$1` and the second to `$2`. **Never use index 0 in SQL++ just because Java arrays are 0-based.**

### 6.1. Choosing Named vs. Positional

| Scenario | Guidance |
| --- | --- |
| Long query, many predicates | Named parameters are easier to review |
| Short query, few values | Positional may suffice |
| Refactoring to add a predicate | Named reduces ordering-mismatch risk |
| Framework-generated query | Use the binding syntax supported by the framework |
| Debugging parameter mismatches | Named is clearer semantically |
| Injection protection | Both are safe when properly bound |

Do not arbitrarily mix both styles in one statement if your SDK/server release forbids it or obscures the contract. Stay consistent across the codebase.

## 7. Bind the Right Data Type—Do Not Stringify Everything

SQL++ distinguishes strings, numbers, booleans, nulls, objects, and arrays. Example:

~~~java
JsonObject params = JsonObject.create()
        .put("customerId", "u-42")
        .put("minTotal", 100000L)
        .put("active", true);
~~~

Query:

~~~sql
SELECT META(o).id AS id, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.total >= $minTotal
  AND o.active = $active;
~~~

Passing an amount as string `"100000"` instead of a number alters comparison behavior or fails to match index types. Similarly, timestamps need an explicit contract: numeric epoch milliseconds or a uniform timestamp format matching the schema, never varying arbitrarily per request.

### 7.1. Define a Typed Request Before Binding

~~~java
public record OrderSearch(
        String tenantId,
        String customerId,
        String status,
        long minTotal) {

    public OrderSearch {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Missing customer");
        }
        if (minTotal < 0) {
            throw new IllegalArgumentException("Negative total");
        }
    }
}
~~~

When types and bounds are validated in Java, parameter binding accurately reflects business rules; database parameters do not replace input validation.

## 8. Bind a List Using an Array Parameter

To match multiple statuses, never concatenate raw input into `IN (...)`:

~~~sql
SELECT META(o).id AS id, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status IN $statuses;
~~~

Couchbase SDK:

~~~java
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;

var parameters = JsonObject.create()
        .put("customerId", "u-42")
        .put("statuses",
                JsonArray.from("PAID", "SHIPPED", "PACKED"));
~~~

`IN $statuses` consumes the bound array directly rather than a parenthesized string. Validate list size limits, allowlisted status values, and empty-array behavior.

### 8.1. Is `IN` Always Optimal?

No. On index `(customerId, status, createdAtEpochMs DESC)`, an `IN` with many statuses can produce multiple spans requiring merging/sorting. A prepared plan does not change the scan cost of a poorly aligned predicate. Run `EXPLAIN` for typical array cardinalities.

### 8.2. Never Pass Millions of IDs into One Query Parameter

If you already know many document IDs, consider bounded-concurrency KV batches or scoped SQL++ `USE KEYS`. A massive array parameter incurs network, parsing, and memory costs and is no substitute for proper data access design.

## 9. Bind Objects or Nested Values Only When Needed

Parameters can be JSON objects:

~~~java
JsonObject filters = JsonObject.create()
        .put("minTotal", 100000)
        .put("maxTotal", 500000);

JsonObject params = JsonObject.create()
        .put("customerId", "u-42")
        .put("filter", filters);
~~~

Query:

~~~sql
SELECT META(o).id AS id, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.total >= $filter.minTotal
  AND o.total <= $filter.maxTotal;
~~~

Verify property access on bound JSON objects against your SQL++ server release; when complex objects are unnecessary, **named scalars** are usually easier to read, debug, and analyze against indexes.

Avoid letting clients supply arbitrary object structures to drive operators or field names. Parameters represent **data**, not the query's AST.

## 10. NULL, MISSING, and Optional Filters

SQL++ distinguishes `NULL`, `MISSING`, and absent fields. Binding Java `null` is not equivalent to omitting a predicate.

Example:

~~~sql
WHERE o.customerId = $customerId
  AND o.status = $status
~~~

If `$status = NULL`, do not assume the condition means "any status." Comparisons with `NULL` follow three-valued logic and will not match rows as the author might expect.

Two intentional approaches:

1. Use a **separate query template** when the status filter is absent.
2. Use an explicit optional predicate with exact logic, then **inspect the query plan**.

Example with two templates:

~~~sql
-- With status:
SELECT META(o).id AS id
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status;

-- Without status:
SELECT META(o).id AS id
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId;
~~~

Two query shapes may need two different indexes/plans; forcing them into one statement at any cost is unnecessary.

## 11. Values Are Bound; Identifiers Are Not

A parameter placeholder is **not** a mechanism for substituting bucket, scope, collection, field names, or `ASC/DESC` directions.

Conceptually wrong:

~~~sql
SELECT *
FROM $collection
ORDER BY $field $direction;
~~~

`$collection`, `$field`, and `$direction` are invalid targets for value binding in SQL grammar. Never expect the SDK to quote or validate identifiers there.

The safe solution is to **allowlist query structures**:

~~~java
public enum OrderSort {
    NEWEST,
    HIGHEST_TOTAL
}
~~~

~~~java
static String orderBy(OrderSort sort) {
    return switch (sort) {
        case NEWEST ->
                "o.createdAtEpochMs DESC, o.orderSequence DESC";
        case HIGHEST_TOTAL ->
                "o.total DESC, o.orderSequence DESC";
    };
}
~~~

Use only predefined code fragments—never splice raw `sortBy` or `direction` strings from an HTTP request.

### 11.1. Dynamic Keyspaces Require Allowlists and Identifier Quoting

If a multi-tenant architecture uses separate collections, switching collections changes **query structure**; validate the namespace against an allowed configuration list and apply proper identifier quoting. When feasible, prefer a shared collection with a bound `tenantId` and contract-enforced tenant authorization.

**Value binding stops value-level injection**, it does not absolve you from validating identifiers and access permissions.

## 12. Parameterization Does Not Replace Authorization

A caller who knows `tenantId = tenant-b` can still send that value. Therefore, the tenant value passed into the query must come from the **authenticated/authorized security context**, never blindly from the client's query string.

Example:

~~~sql
WHERE o.tenantId = $authorizedTenantId
  AND o.customerId = $customerId
~~~

`$authorizedTenantId` must be resolved by the service from the identity/authorization context. Parameter binding makes queries syntactically safe; **it does not enforce row-level security**.

Never log raw customer identifiers, session IDs, or sensitive values just to debug prepared plan cache hits.

## 13. What Is a Prepared Statement Conceptually?

A SQL++ statement typically goes through parsing, semantic checks, access-path/index selection, and execution-plan construction before running.

~~~mermaid
sequenceDiagram
    participant App as Spring service
    participant SDK as Couchbase SDK
    participant QS as Query service
    participant IS as Index/Data services
    App->>SDK: Statement + named parameters
    SDK->>QS: Query request
    alt Ad hoc / no matching prepared plan
        QS->>QS: Parse / optimize / plan
    else Reusable prepared plan exists
        QS->>QS: Look up matching prepared plan
    end
    QS->>IS: Scan / fetch / execute
    IS-->>QS: Rows
    QS-->>SDK: Result
    SDK-->>App: Rows/metadata
~~~

Prepared plans aim to reduce repeated preparation work for the same statement shape. They **do not cache query results**. Request A and Request B sharing a plan still read data matching their distinct parameters.

### 13.1. Plan Reuse Differs from Result Caching

| Concept | What Can Be Reused | What Is Not Guaranteed |
| --- | --- | --- |
| Parameterized statement | Stable syntax/structure | Faster query if index is poor |
| Prepared plan | A prepared execution plan | Eternal reuse; misses/invalidations happen |
| Application data cache | Results/DTOs by cache key | Fresh reads or automatic access control |
| KV read by key | Direct document lookup path | Serving predicate-based query searches |

If an app caches query results, latency drops may come from cache hits rather than prepared plans. Isolate these optimization sources in benchmarks.

## 14. Couchbase Java SDK: `QueryOptions.adhoc(false)`

In Couchbase Java SDK 3.x, setting:

~~~java
import com.couchbase.client.java.query.QueryOptions;

var options = QueryOptions.queryOptions()
        .parameters(params)
        .adhoc(false);
~~~

requests **prepared statement behavior** as supported by the SDK and Query service. The SDK and server handle preparing, caching, and reusing matching plans; exact cache mechanics depend on version and topology.

Usage:

~~~java
var result = cluster.query(
        ORDER_LIST_SQL,
        QueryOptions.queryOptions()
                .parameters(params)
                .adhoc(false)
);
~~~

Where `ORDER_LIST_SQL` is a **constant** SQL++ string declared once:

~~~java
private static final String ORDER_LIST_SQL = """
        SELECT META(o).id AS id,
               o.status,
               o.createdAtEpochMs,
               o.total
        FROM `commerce`.`sales`.`orders` AS o
        WHERE o.docType = "order"
          AND o.tenantId = $tenantId
          AND o.customerId = $customerId
          AND o.status = $status
        ORDER BY o.createdAtEpochMs DESC,
                 o.orderSequence DESC
        LIMIT 20
        """;
~~~

No values are concatenated into the constant SQL. Each request creates a fresh `JsonObject` of validated parameter values.

### 14.1. `adhoc(false)` Does Not Mean "Query Results Are Cached"

After a mutation, queries still read data at the freshness dictated by scan consistency. A plan can be reused while underlying rows change—that is normal.

### 14.2. `adhoc(true)` Does Not Mean "Unsafe"

Ad hoc only controls prepared statement behavior. An ad hoc query can—and should—still be **safely parameterized** via `QueryOptions.parameters`.

**Parameterization and prepared plans are two independent decisions.** Every query accepting user values must bind parameters safely, whether ad hoc or prepared.

## 15. When Is Preparing a Plan Worth Considering?

| Query Pattern | What to Benchmark |
| --- | --- |
| Same SQL++ shape, thousands of calls/min | `adhoc(false)` may help |
| Critical query running continuously with varying params | Prepared plan worth testing |
| One-off migration query | Ad hoc is usually simpler |
| Every request builds a distinct SQL++ string | Fix dynamic shapes before preparing |
| Huge number of distinct plan variants | Avoid cache bloat; consolidate templates |
| Poor predicates or missing indexes | Fix indexes and predicates first |
| Query spends most time scanning millions of rows | Plan prep is likely a minor fraction |
| Very short, low-row, high-frequency query | Plan overhead can be noticeable |

Do not claim a fixed threshold like "after 2 executions prepared is always faster." Actual gains depend on planning time, hit ratios, topology, index changes, and execution frequency.

## 16. First-Call Overhead vs. Repeated Warm Plan Executions

An experiment should separate:

~~~text
Cold run:
  Statement lacks a matching prepared plan yet
  Incurs initial preparation overhead

Warm runs:
  Same statement text and query context
  Different bound values
  Can reuse prepared plan

Invalidation / change:
  Index, schema, or topology changes
  Plan may need refresh/reprepare
~~~

Illustrative comparison:

| Phase | Ad Hoc | Prepared |
| --- | --- | --- |
| First call | Plan + execute | Prepare + execute |
| Subsequent calls | May replan depending on behavior | Opportunity for plan reuse |
| After index change | Optimizer uses updated metadata | May require reprepare |
| One-off statement | No cache lifecycle concern | Setup overhead may not pay off |

This is a mental model, not a packet-level specification of every SDK version. Benchmarks must account for cold runs, warm steady state, and repreparation events.

## 17. Where Do Plan Caches Live and When Can They Be Lost?

Depending on Couchbase Server and SDK releases, prepared statements and related caches may be managed on the Query service and/or through SDK behavior. With multiple Query nodes, failovers, rolling upgrades, or cache eviction, you cannot assume every request always hits the exact same prepared plan.

Events to monitor:

- Server/SDK restarts or Query service node changes.
- Indexes created, dropped, rebuilt, or changing state.
- Schema, keyspace, or query context changes.
- Statement text or template changes.
- Excessive query shape diversity causing cache thrashing.
- Planner selecting a new plan per version capabilities.

**Never build application architecture around an assumption of 100% cache hits.** Test and handle plan misses, repreparation, and real infrastructure errors resiliently.

### 17.1. A Prepared Plan Does Not Protect Against Missing Indexes

If an active index is dropped or the Query service can no longer select a valid index, a stale prepared plan does not substitute for missing data or indexes. Handle errors properly, deploy index changes before dependent code, and re-benchmark when plans change.

## 18. Should You Send Manual `PREPARE`/`EXECUTE` SQL++ Statements?

Couchbase SQL++ provides explicit prepare/execute commands depending on server version. However, when using Java SDK 3.x, it is generally best to **start with the supported `adhoc(false)` API** rather than building custom naming, storage, distribution, and invalidation logic for plans.

Explicit `PREPARE`/`EXECUTE` control can suit SQL++ tooling or specialized cases, though syntax and caching semantics must be verified against your **exact server version**. Do not mix manual plan names with automatic SDK preparation without understanding lifecycle ownership.

### 18.1. Do Not Invent a "Plan Cache" in Java with a String Map

A `Map<String, String>` caching SQL statement strings in Java does not create prepared execution plans in the Query service—it only reuses text. Real prepared statement handling must happen via the SDK and server.

## 19. Stable Query Shapes Make Reuse Easier

Keep statements constant:

~~~java
private static final String RECENT_PAID_SQL = """
        SELECT META(o).id AS id,
               o.createdAtEpochMs,
               o.total
        FROM `commerce`.`sales`.`orders` AS o
        WHERE o.tenantId = $tenantId
          AND o.customerId = $customerId
          AND o.status = "PAID"
        ORDER BY o.createdAtEpochMs DESC
        LIMIT 20
        """;
~~~

With a fixed query shape, requests vary only in parameter values:

~~~java
JsonObject params = JsonObject.create()
        .put("tenantId", "tenant-a")
        .put("customerId", "u-42");
~~~

Avoid generating gratuitous text variations via dynamic whitespace, aliases, or unnecessary fragments. Even small statement text differences can create separate plan entries depending on implementation.

**Never enforce "one constant string at all costs" if doing so harms index selection.** When distinct filters genuinely need different plans, maintaining a controlled set of templates is the right choice.

## 20. Optional Predicates: Do Not Force One Plan to Serve Every Case

Two endpoints:

~~~text
/orders?customerId=u-42
/orders?customerId=u-42&status=PAID
~~~

Two query shapes may need different indexes:

~~~sql
-- Template 1: customer only, sorted by time
SELECT META(o).id AS id, o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

~~~sql
-- Template 2: customer + status, sorted by time
SELECT META(o).id AS id, o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Easy to write, yet not guaranteed optimal:

~~~sql
WHERE o.customerId = $customerId
  AND ($status IS NULL OR o.status = $status)
~~~

Predicates combining `OR` and optional parameters can be hard to push down into index spans or produce less selective plans. Measure instead of forcing everything into one template.

### 20.1. Safe Query Selection Across a Small Set of Templates

~~~java
static String selectSql(boolean hasStatus) {
    return hasStatus
            ? SQL_BY_CUSTOMER_AND_STATUS
            : SQL_BY_CUSTOMER;
}
~~~

Two audited SQL++ constants backed by matching indexes are simple, safe, and give the optimizer clear predicates.

## 21. Skewed Value Distributions Can Make One Shared Plan Suboptimal

Suppose:

~~~text
status = PAID      → 80% of documents
status = CANCELLED → 0.5% of documents
~~~

A single plan reused across every `$status` may not be equally optimal when selectivity varies dramatically. Prepared plans save planning work, while value-specific optimization and cost modeling depend on server version and execution engine.

Do not declare "prepared is always better" after testing only a rare status. Benchmark across:

- Very common values.
- Very rare values.
- High-volume / hot-key customers.
- Low-volume customers.
- Short and long `IN` arrays.
- Zero-match cases.

When distinct segments genuinely need different plans, consider separate queries, indexes, or templates rather than inlining parameters as uncontrolled SQL literals.

## 22. Indexes Remain Central to Query Performance

Query:

~~~sql
SELECT META(o).id AS id,
       o.status,
       o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_orders_tenant_customer_status_recent
ON `commerce`.`sales`.`orders` (
    tenantId,
    customerId,
    status,
    createdAtEpochMs DESC
);
~~~

Equality prefixes narrow index spans while the timestamp key supports ordering if the plan aligns. Still verify:

1. Exact index name chosen by the optimizer.
2. Whether index spans are selective.
3. Whether many documents are `Fetch`ed or the index covers the query.
4. Whether an explicit `Order` sort still runs.
5. Whether `Limit` stops scanning early.
6. How query p95/p99 behaves across different parameter values.

Prepared plan reuse will not rescue a query executing a huge primary scan; a proper index almost always outweighs parse/plan savings.

### 22.1. Covering Indexes and Projections

To avoid `Fetch`, projection, predicate, and sort fields must be satisfied by the index as supported by your server version. With `SELECT o.*`, a four-field index will not cover the query. Prepared plans do not expand what an index covers.

## 23. Using `EXPLAIN` with Parameterized Queries

During analysis, use an equivalent query shape with representative values and inspect the plan via your version's Query Workbench/API.

~~~sql
EXPLAIN
SELECT META(o).id AS id,
       o.status,
       o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-a"
  AND o.customerId = "u-42"
  AND o.status = "PAID"
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Using fixed literals here is a **plan-analysis example** in a trusted environment—not an invitation to inline user input in production queries. To inspect a prepared plan with bound parameters, use supported tooling/APIs and confirm matching statement shape and bindings.

Do not assume a prepared plan is always identical to an ad hoc literal plan if your optimizer/version applies different rules. Use runtime profiling and query metrics on **real production-like paths**.

### 23.1. Check Cost, Not Just the Index Name

A plan using the right index yet scanning hundreds of thousands of entries will still be slow. Inspect estimated cardinality, runtime scanned entries, fetch/sort work, and request latencies for your server version.

## 24. Spring Data Couchbase Derived Queries

Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;
    private String tenantId;
    private String customerId;
    private String status;
    private Long createdAtEpochMs;

    protected OrderDocument() { }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Long getCreatedAtEpochMs() { return createdAtEpochMs; }
}
~~~

Repository:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndCustomerIdAndStatus(
            String tenantId, String customerId, String status);
}
~~~

Spring Data constructs and binds SQL++ for derived methods per framework version. Avoiding manual string concatenation in Java does not automatically mean the Query service uses a prepared plan with your desired options.

**Important:** inspect the actual emitted SQL++, field mappings, type filters, sorts, projections, and which APIs expose `adhoc(false)` in your resolved version. Never assume `CouchbaseRepository` prepares every query by default.

## 25. Spring Data `@Query` with Controlled Binding

Spring Data Couchbase generally supports `@Query` with SpEL placeholders for entity queries in compatible releases:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface OrderSearchRepository
        extends CouchbaseRepository<OrderDocument, String> {

    @Query(
        "#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
        "AND tenantId = $1 " +
        "AND customerId = $2 " +
        "AND status = $3"
    )
    List<OrderDocument> search(
            String tenantId, String customerId, String status);
}
~~~

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` are Spring Data SpEL placeholders (distinct from `$1`/`$2`/`$3` SQL++ value bindings). They preserve entity selection and type discriminators per framework contract.

Verify the actual query generated on your resolved version. Derived/annotated queries selecting full entities may miss covering indexes; DTO projections have different shapes. Never strip type filters just for faster benchmarks and risk returning the wrong entity type.

### 25.1. Avoid Java String Interpolation in `@Query`

Never construct dynamic `@Query` strings by interpolating user values as literals. Use parameter binding supported by the repository/framework and test strings containing quotes and special characters.

## 26. `CouchbaseTemplate` and Prepared Plan Options

`CouchbaseTemplate` provides ID-based and entity-query APIs in Spring Data Couchbase. However, **not every template or repository abstraction directly exposes an SDK-style `QueryOptions.adhoc(false)` argument**.

Practical approach:

1. When the document key is known, use `findById`/KV appropriately.
2. When repository derived queries fit, keep framework binding/mapping and **measure query behavior**.
3. When a hot query needs explicit `QueryOptions` control—such as `adhoc(false)`, scan consistency, or diagnostics—consider a **custom gateway** backed by SDK `Cluster.query`/`Scope.query`.
4. Separate result mapping and DTO projections cleanly.
5. Integration test to verify keyspace, type filters, tenant isolation, JSON fields, and consistency match the original path.

Do not try to force unsupported options onto a template abstraction through guesswork or unsupported reflection.

## 27. Integrating an SDK Gateway in a Spring Data Application

A dedicated gateway for a hot SQL++ query can inject the Spring-managed `Cluster` or an equivalent configuration bean:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;

public final class RecentOrdersGateway {

    private static final String SQL = """
            SELECT META(o).id AS id,
                   o.status,
                   o.createdAtEpochMs,
                   o.total
            FROM `commerce`.`sales`.`orders` AS o
            WHERE o.docType = "order"
              AND o.tenantId = $tenantId
              AND o.customerId = $customerId
              AND o.status = $status
            ORDER BY o.createdAtEpochMs DESC,
                     o.orderSequence DESC
            LIMIT 20
            """;

    private final Cluster cluster;

    public RecentOrdersGateway(Cluster cluster) {
        this.cluster = cluster;
    }

    public java.util.List<JsonObject> execute(
            String tenantId, String customerId, String status) {

        JsonObject values = JsonObject.create()
                .put("tenantId", tenantId)
                .put("customerId", customerId)
                .put("status", status);

        return cluster.query(
                SQL,
                QueryOptions.queryOptions()
                        .parameters(values)
                        .adhoc(false)
        ).rowsAsObject();
    }
}
~~~

This is a **purpose-built gateway**, not a mandate to abandon repositories across the entire app. Production code still requires service-layer authorization checks, timeouts/error handling, DTO mapping, and bounded list sizes.

### 27.1. Never Create a New `Cluster` Per Request

The SDK `Cluster` and connection environment are long-lived; let Spring Boot manage and share them. Calling `Cluster.connect`/`disconnect` per query adds heavy overhead and invalidates prepared-plan reuse measurements.

### 27.2. Scope `QueryOptions` to Each Request

To avoid mixing parameters across concurrent requests, construct fresh options and value objects or follow SDK-guaranteed immutable patterns. Never share a mutable options builder holding user values across threads.

## 28. `Cluster.query` and `Scope.query`

Java SDK 3.x exposes query entrypoints at multiple levels depending on version:

~~~java
var result = cluster.query(
        SQL,
        QueryOptions.queryOptions()
                .parameters(values)
                .adhoc(false)
);
~~~

With a `Scope` handle, you can write queries with relative keyspaces and the appropriate query context:

~~~java
var scope = cluster.bucket("commerce").scope("sales");

String relativeSql = """
        SELECT META(o).id AS id, o.status
        FROM `orders` AS o
        WHERE o.customerId = $customerId
        LIMIT 20
        """;

var result = scope.query(
        relativeSql,
        QueryOptions.queryOptions()
                .parameters(
                        JsonObject.create()
                                .put("customerId", "u-42"))
                .adhoc(false)
);
~~~

Query context is a critical part of statement resolution and caching. Never run identical relative SQL text across multiple scopes assuming results or prepared plans are shared interchangeably. Verify `Scope.query` and query-context behavior on your actual SDK and server version.

## 29. Async SDK Calls Must Still Set Query Options

Applications can call `cluster.async().query(...)` to obtain a `CompletableFuture` on supported SDK versions:

~~~java
import java.util.concurrent.CompletableFuture;
import com.couchbase.client.java.query.QueryResult;

CompletableFuture<QueryResult> future =
        cluster.async().query(
                SQL,
                QueryOptions.queryOptions()
                        .parameters(values)
                        .adhoc(false)
        );
~~~

Choose async for concurrency and I/O architecture—**not because prepared statements only work with async**. Blocking and async paths must preserve identical query semantics when benchmarked.

Never spawn unbounded numbers of futures; total in-flight operations and Query service queueing can drive up p99 and timeouts.

## 30. Reactive SDK with Parameters and Prepared Options

In WebFlux/Reactor, compose a reactive SQL++ query:

~~~java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import reactor.core.publisher.Flux;

Flux<JsonObject> ordersFlux =
        cluster.reactive()
                .query(
                        SQL,
                        QueryOptions.queryOptions()
                                .parameters(values)
                                .adhoc(false)
                )
                .flatMapMany(result -> result.rowsAsObject());
~~~

Keep in mind:

- Publishers execute on subscription, not when variables are constructed.
- Each request needs its own `values` and `QueryOptions`; wrap with `Mono.defer` if parameters are built at subscription time.
- Reactive backpressure manages Java stream flow—it does not truncate Query service index scans when SQL++ lacks `LIMIT` or predicates.
- `collectList()` materializes all rows in memory; use it only when result counts are strictly bounded.
- Never call `block()` on the WebFlux event loop.
- Setting `adhoc(false)` will not make a query scanning millions of rows fast.

### 30.1. Bound Concurrent Queries

In `Flux.fromIterable(customers).flatMap(id -> query(...), 64)`, `64` bounds a single pipeline, not the entire system. Measure total Query requests, queueing, retries, and server CPU when tuning concurrency.

## 31. Prepared Plans, Timeouts, and Retries

Setting a query timeout or client-side timeout neither alters document TTL nor makes arbitrary queries safe to retry.

For read-only `SELECT`s, retrying after transient errors may be valid per contract, provided you include:

- An overall timeout budget.
- Bounded retries with backoff and jitter by design.
- Cancellation and in-flight control.
- Protection against retry storms overloading the Query service.
- Consistency verification to avoid serving unacceptably stale data.

For SQL++ `UPDATE`/`DELETE`/`INSERT` statements with side effects, **never blind-retry after an ambiguous timeout** just because the query is parameterized/prepared. Account for idempotency, transactions, and partially mutated server state.

## 32. Scan Consistency Must Not Be Weakened Just to Boost Cache Hits

Query modes like `NOT_BOUNDED`, `REQUEST_PLUS`, or token-based consistency carry distinct costs and freshness guarantees:

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;

var options = QueryOptions.queryOptions()
        .parameters(values)
        .adhoc(false)
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
~~~

`REQUEST_PLUS` waits for the Index service to catch up per contract. It is **not a flag to force plan cache hits** and does not inherently lower latency.

To benchmark prepared vs. ad hoc fairly, hold **scan consistency constant**. Never switch the candidate to `NOT_BOUNDED` when the baseline requires `REQUEST_PLUS` and report that as a pure performance win.

### 32.1. KV Read-After-Write Differs from SQL++ Index Visibility

With an exact document ID right after an upsert, KV GET avoids secondary index lag. When a service writes an order and immediately queries by customer/status, the Index service and scan consistency become key measurement factors. Prepared plans only handle query planning—they do not alter index freshness rules.

## 33. Prepared Plans Do Not Automatically Shrink Response Bytes

Two logically identical queries—one with `adhoc(false)` and one ad hoc—return the exact same fields and row count. Response byte size depends on `SELECT` projections, pagination, data, and compression; preparing a plan does not shrink the payload.

To reduce bytes, look at:

- Selecting specific fields instead of `SELECT o.*`.
- Covering indexes where beneficial to avoid `Fetch`.
- `LIMIT` and keyset pagination.
- KV `lookupIn` when the exact document key is known and only a few paths are needed.
- Avoiding row-multiplying `JOIN`/`UNNEST` patterns.

Do not change projection and `adhoc(false)` simultaneously when benchmarking prepared-plan overhead in isolation, unless running a factorial matrix that separates each variable.

## 34. Metrics to Collect When Evaluating Prepared Plans

| Layer | Metric | Why Needed |
| --- | --- | --- |
| HTTP | p50/p95/p99 | User-facing impact |
| SDK query | p50/p95/p99 | Data-access cost |
| Query service | Request latency, service/queue time | Pinpoint bottlenecks |
| Query prepare | Prepare count / cache hits (if exposed) | Confirm real reuse |
| Index | Entries scanned, fetch count | Check if query cost dwarfs plan cost |
| Application | CPU/GC/allocations | Mapping/serialization |
| Network | Request/result bytes | Check parameter payload sizes |
| Throughput | Completed goodput/s | Confirm business capacity gain |
| Errors | Timeouts, retries, stale-plan errors | Detect operational regressions |

**Metric names and plan-cache hit visibility depend on server and SDK versions.** Without a reliable counter, explicitly state you observed latency/plan behavior—never invent claims like "99% cache hit rate."

### 34.1. Separate Warm and Cold Measurements

If benchmark A runs first and warms caches that benefit benchmark B running afterward, the comparison is biased. Reset or control cache lifecycles consistently, measure cold and warm steady states separately, and run alternating A/B trials where appropriate.

## 35. Designing an `adhoc(true)` vs. `adhoc(false)` Benchmark

A sound experiment:

~~~text
Use case: recent order summaries
Statement shape: identical
Parameters: vary customerId/status/tenantId per realistic distribution
Dataset: sufficiently large, indexes online
Query consistency: identical
Result projection: identical
Load: 100 / 300 / 600 req/s
Phases:
  A: parameterized, ad hoc execution
  B: parameterized, prepared via adhoc(false)
Controls:
  warm-up, connection reuse, JVM, cluster, network, GC
Measurements:
  query p50/p95/p99, goodput, retry/error rates,
  Query CPU/queue, prepare behavior, scan/fetch, bytes
~~~

Distinguish:

1. **Cold preparation cost:** first execution before a plan exists.
2. **Warm repeated cost:** repeated calls sharing the same shape.
3. **Plan invalidation behavior:** after index/schema changes in a test environment.
4. **Parameter skew:** uneven customer/status distributions.
5. **Concurrent load:** query throughput and queueing under multi-user concurrency.

Never run a query three times locally and declare prepared plans "save X%" across production.

### 35.1. Illustrative Values, Not Real Benchmarks

| Metric | Parameterized Ad Hoc | Parameterized Prepared |
| --- | ---: | ---: |
| p50 query | 17 ms | 15 ms |
| p95 query | 48 ms | 43 ms |
| p99 query | 115 ms | 109 ms |
| Goodput | 295 req/s | 298 req/s |
| Unexpected errors | 0.3% | 0.3% |
| Scan entries/query | 60 | 60 |
| Logical response bytes | 6 KiB | 6 KiB |

These are **hypothetical numbers for learning how to interpret results**. They illustrate how preparation can shave some planning latency while scan work and bytes stay unchanged. If a query spends hundreds of milliseconds scanning, saving a few milliseconds of plan compilation may be negligible.

## 36. Index Rollouts That Require Prepared Plan Refresh

A release adds a new index:

~~~sql
CREATE INDEX ix_orders_customer_recent
ON `commerce`.`sales`.`orders` (
    customerId,
    createdAtEpochMs DESC
);
~~~

The application keeps executing its existing prepared query. Depending on version, caches/plans may require invalidation or repreparation to adopt the new index. Never assume a long-running Java process instantly switches to a new index at the exact moment you expect.

Safe rollout workflow:

1. Provision the index in staging and confirm it is online.
2. Run `EXPLAIN`/profiling on the real query.
3. Verify output and consistency.
4. Load test before and after.
5. Roll out application changes with monitoring.
6. Monitor plan/not-found/index errors and latency post-rollout.
7. Maintain an environment- and version-appropriate rollback plan.

**Never drop the old index before confirming no queries still depend on it.**

## 37. When `adhoc(false)` Should Not Be Your First Priority

Warning signs:

- One-off query run inside an admin tool.
- Statement shape changes every request due to dynamic fragments.
- Query full-scans millions of entries due to missing indexes.
- Query fetches huge full JSON via `SELECT *`.
- Query returns hundreds of thousands of rows without `LIMIT`.
- App creates a new `Cluster.connect()` per request.
- Too many query variants destabilize the plan cache.
- Workload is bottlenecked on HTTP serialization, downstream calls, or hot keys.

In those cases, fix query shapes, indexes, projections, pagination, connection reuse, or data modeling first. Prepared plans are **a targeted lever**, not a substitute for foundational tuning.

## 38. Troubleshooting

| Symptom | Possible Cause | Diagnosis |
| --- | --- | --- |
| Syntax error when ID has quotes | Interpolated string literal | Switch to named/positional binding |
| Query ignores passed value | Wrote `'$id'` instead of `$id` | Remove quotes around parameter |
| Filter behaves oddly on null | NULL differs from omitting predicate | Use separate templates or explicit logic |
| Bound parameter unrecognized | `JsonObject` key includes `$` or missing | Use key names without `$` |
| `$1`/`$2` values swapped | Wrong positional order | Check `JsonArray` argument order |
| Query fails to resolve collection | Tried binding identifier | Allowlist and quote keyspace |
| Prepared is no faster | Scan/fetch/index bottleneck | Inspect `EXPLAIN` and Query metrics |
| Cold query is slower | Initial plan preparation | Separate cold vs. warm benchmarks |
| Errors after index rollout | Stale cached plan/index invalidation | Check repreparation and version behavior |
| Too many plan shapes | Dynamic SQL string construction | Consolidate to fixed templates |
| Poor plan for popular status | Parameter skew / selectivity | Benchmark across varied parameter values |
| DTO projection still fetches full entity | Wide generated `SELECT`/mapping | Log actual statement and run `EXPLAIN` |
| Repo lacks `adhoc` option | Abstraction does not expose SDK flag | Use custom SDK gateway when needed |
| `REQUEST_PLUS` query is slow | Waiting for index visibility | Keep required consistency; check index lag |
| p99 spikes at high concurrency | Query queue / client overload | Bound in-flight concurrency |
| Timeouts treated as empty list | Catch-all exception handler | Separate errors from empty results |
| Cached results leaked across tenants | Flawed auth / cache key | Derive tenant from auth context |
| Query returns too many rows | Missing `LIMIT`/pagination | Enforce bounded queries/paging |

## 39. Testing Parameter Binding Safety

Write integration tests covering:

- Normal customer IDs.
- Strings with single and double quotes.
- Strings with special characters and Unicode.
- Invalid status values.
- `null`, empty, and blank inputs per validation contract.
- Properly typed numbers, including upper/lower bounds.
- Status arrays: empty, 1, 3, and many elements.
- Unauthorized tenant IDs.
- Zero-row cases.
- High-row-count cases requiring `LIMIT`.

Verify outcomes by **business correctness**, not merely "the query did not throw." Safe binding alone does not cap result sizes or enforce access permissions.

### 39.1. Testing Injection Without Injecting Raw SQL in Production

Pass adversarial strings as **bound parameter values** and assert they are treated strictly as literal data, never as operators. Never craft malicious queries against production; test strictly inside isolated test collections and credentials.

## 40. Testing Prepared Behavior and Correctness

A useful integration test structure:

~~~text
Arrange
  - Provision isolated test bucket/scope/collection.
  - Provision required indexes and wait until online.
  - Seed orders for customers A, B across two tenants.

Act
  - Execute the same statement with adhoc(false).
  - Vary named parameters per request.
  - Run repeatedly and under bounded concurrency.

Assert
  - Zero row leakage across tenants or customers.
  - Status filters and ORDER BY are accurate.
  - Response fields and LIMIT match contract.
  - Query exceptions are classified accurately.
  - Request A data never bleeds into Request B.

Observe
  - Query latency/throughput and prepare metrics if available.
  - EXPLAIN/profile where needed and confirm expected index plan.
~~~

Also test JSON projection and DTO mapping: SDK queries return rows without Spring Data `@Id`/type metadata expected by repositories. Never treat raw rows as full Spring entities when converters or `@Version` depend on that metadata.

### 40.1. Never Use a Hardcoded Elapsed-Time Assertion Alone

~~~java
// Anti-pattern: flaky across CI speed and cache states.
assertThat(elapsedMillis).isLessThan(10);
~~~

Performance regression tests belong in benchmark harnesses with proper context, warm-up, and sample sizes—never turn a single CI query into a brittle latency assertion.

## 41. Testing Prepared Plans After Index Changes Within Scope

To test repreparation:

1. Use an isolated test environment, never production.
2. Create the initial index and run queries.
3. Perform controlled index changes.
4. Wait for the expected index state.
5. Continue querying and verify results and correctness.
6. Observe errors, latency, and plan behavior for your server version.
7. Clean up test resources within scope.

Never drop indexes shared with other tests. If the server automatically reprepares plans, do not assert exact prepare counts unless backed by an explicit API contract or telemetry metric.

## 42. API Decision Matrix

| Need | Tool |
| --- | --- |
| Single document by key | `repository.findById` or SDK KV GET |
| Predicate query, low call volume | SDK SQL++ with parameters |
| Predicate query, high volume same shape | SDK parameters + evaluate `adhoc(false)` |
| Repository derived search | Spring Data binding/mapping; inspect real SQL++ |
| Fine-grained `adhoc`/consistency control | Custom SDK gateway if Spring Data does not expose |
| Async query pipeline | `cluster.async().query` with `QueryOptions` |
| WebFlux non-blocking | `cluster.reactive().query` with `QueryOptions` |
| Dynamic `WHERE` across a few cases | Small set of allowlisted templates + bound values |
| Dynamic sort fields/direction | Enum / allowlisted SQL fragments |
| Query returning 1M rows | Filter/index/LIMIT/pagination/streaming before preparing |
| Expensive query due to poor index | Fix index and inspect `EXPLAIN` first |

**"Where supported by the API"** means never attempting to call nonexistent methods on a public abstraction. Pick an API that genuinely offers the capability, preserve mappings, and verify against your exact version.

## 43. Practice Scenario: Multi-Tenant Order History

An application manages:

~~~text
commerce.sales.orders
commerce.sales.invoices
commerce.checkout.carts
~~~

APIs:

~~~text
GET /tenants/{tenantId}/customers/{customerId}/orders?status=PAID
GET /tenants/{tenantId}/customers/{customerId}/orders
GET /tenants/{tenantId}/orders?sort=total
GET /orders/{documentId}
~~~

**Tasks:**

1. Write parameterized SQL++ with named parameters for `customerId`, `status`, and `tenantId`.
2. Convert it to positional parameters and explain `$1` and `$2`.
3. Add a status list filter using `IN $statuses`; clarify empty-array behavior.
4. Why is `FROM $collection` not a valid way to bind collection names?
5. Design a `sort` enum and allowlisted fragments to prevent injection.
6. When `status` is omitted, should you use two templates or one `OR` predicate? What should you measure?
7. Why should lookups by `documentId` use KV rather than preparing a SQL++ statement?
8. Create an index serving tenant/customer/status/recent sort.
9. Enable `QueryOptions.adhoc(false)` in an SDK gateway and keep options scoped per request.
10. Explain the difference between parameterization and plan reuse.
11. Why does `adhoc(false)` not cache Request A's results for Request B?
12. If `PAID` is very common and `FAILED` is very rare, how should you benchmark the plan?
13. If Spring Data repositories do not expose `adhoc`, what should you do?
14. When changing indexes, what issues can cached prepared plans encounter?
15. How will you measure p50/p95/p99, goodput, preparation behavior, scan counts, and error rates?
16. Why must you not downgrade `REQUEST_PLUS` just to make prepared queries look faster?
17. When filtering by tenant from a URL path, where must authorization be enforced?
18. Should a timed-out non-idempotent `UPDATE` be blind-retried just because it is prepared?
19. How can you estimate prepared-plan benefit when the server does not expose a direct cache-hit metric?
20. Outline a zero-disruption rollout for query and index changes in production.

**Guidance:** bind values safely, control query structures, index predicates/sorts, evaluate prepared plans on hot stable shapes, and benchmark under consistent correctness and error contracts. Never treat prepared statements as result caches or authorization mechanisms.

## 44. Production Pre-Flight Checklist

- [ ] Verified each query genuinely needs SQL++ rather than key-based KV access.
- [ ] All user-supplied values bound via named or positional parameters.
- [ ] No string values concatenated directly into SQL++ literals.
- [ ] No placeholders accidentally enclosed in single quotes.
- [ ] Named parameter keys exclude the `$` prefix.
- [ ] Positional parameter ordering tested.
- [ ] Numbers, booleans, arrays, and nulls bound with accurate JSON types.
- [ ] Optional filters have explicit semantics; `null` is not assumed to omit predicates.
- [ ] Bucket/scope/collection, field names, and `ORDER BY` directions allowlisted.
- [ ] Tenant ID sourced from trusted auth context, not solely client input.
- [ ] Query shapes kept stable via constants/templates.
- [ ] Avoided cramming all cases into one `OR` template if index plans degrade.
- [ ] Benchmarked across parameter skew and varying array sizes.
- [ ] `adhoc(false)` used per SDK/API version where beneficial.
- [ ] Did not assume Spring Data repositories/templates expose `adhoc` settings.
- [ ] Never confused prepared plan reuse with result caching.
- [ ] Cold and warm plan scenarios measured separately.
- [ ] Prepared plan invalidation/repreparation tracked during rollouts.
- [ ] `EXPLAIN` and query metrics inspected for scan/fetch/order.
- [ ] Composite indexes aligned with real `WHERE`/`ORDER BY` clauses.
- [ ] Projections and `LIMIT` matched to API contract.
- [ ] Scan consistency held identical before and after optimization.
- [ ] Async/reactive queries bound concurrency and never block event loops.
- [ ] Mutable parameter objects holding user values never shared across requests.
- [ ] Retry/timeout policies distinguish read-only queries from side-effecting mutations.
- [ ] Never create/close `Cluster` per request.
- [ ] Baseline captured for p50/p95/p99 latency, throughput/goodput, and errors.
- [ ] Byte transfer, Query/Index CPU, and plan-cache metrics recorded where supported.
- [ ] Never log raw PII, secrets, or sensitive bound values.
- [ ] Tested SQL++ injection, nulls, Unicode, arrays, and tenant isolation.
- [ ] Tested queries across index/schema changes in isolated environments.
- [ ] Release and rollback plans ready for index and query-template changes.
- [ ] Conclusions backed by real data—no universal speedup ratios promised.

## 45. Summary

In **Spring Data Couchbase**, **SQL++ parameterization** separates **values** from query syntax to prevent injection, keep query shapes clean, and simplify testing. Couchbase Java SDK 3.x provides named and positional binding via `QueryOptions.parameters`. When the same statement repeats frequently, `QueryOptions.adhoc(false)` is the primary API to evaluate **prepared plan reuse** per your current SDK and Query service behavior.

Prepared plans save planning overhead, **yet they do not cache rows**, do not fix poor indexes, do not replace tenant authorization or scan consistency, and do not guarantee optimal plans across skewed parameter distributions. For Spring Data repositories, `@Query`, and `CouchbaseTemplate`, always verify generated SQL++ and public APIs before assuming identical flags exist.

Sustainable optimization combines **choosing KV vs. SQL++ properly**, **safe parameter binding**, **controlled query templates**, **indexes matching predicates and sorts**, **prepared plans for hot stable shapes**, and **cold/warm benchmarks tracking p95/p99, throughput, errors, scans/fetches, and bytes**. Only when correctness, CAS/TTL, access control, and freshness requirements remain intact is lower latency a genuine improvement.

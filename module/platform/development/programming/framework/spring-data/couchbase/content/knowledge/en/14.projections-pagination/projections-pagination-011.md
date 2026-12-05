# Aggregate Results and Non-Entity Representations

In **Spring Data Couchbase**, an entity usually represents a single document with an identifier, body data, and sometimes CAS version metadata. However, not every SQL++ query returns a document. Queries using `COUNT(1)`, `SUM(...)`, `AVG(...)`, `GROUP BY`, `DISTINCT`, or `SELECT RAW` can return **a number, an aggregate object, a statistical group, or a custom JSON structure**. Those results do not become entities merely because they were read from Couchbase.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_COUCHBASE** module, focusing on choosing the **result shape**, mapping non-entity results to read models, and paginating by the right business unit. We combine SQL++, Spring Data repositories, `CouchbaseTemplate`, the Couchbase Java SDK, and reactive APIs, while examining indexes, performance, consistency, TTL, and CAS.

The running example is a **revenue by sales channel** report page: each result row corresponds to one channel, not one order.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish document entities, entity projections, aggregate DTOs, scalars, and custom JSON rows.
2. Predict the JSON shape produced by `SELECT`, `SELECT RAW`, and `GROUP BY` in SQL++.
3. Write `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `COUNT(DISTINCT ...)`, and `HAVING` queries with accurate semantics.
4. Map non-entity SQL++ results with the Couchbase Java SDK into Java records/DTOs.
5. Avoid requiring `@Id`, CAS, `@Version`, or `save(...)` for an aggregate row that has no backing document.
6. Paginate over **aggregated groups**, using `LIMIT`/`OFFSET` or `pageSize + 1` and counting **groups** accurately when totals are needed.
7. Spot discrepancies caused by `MISSING`/`NULL`, wrongly typed fields, row-multiplying `JOIN`s, and data changing between data and count queries.
8. Evaluate `EXPLAIN` plans, indexes, reactive flows, and memory limits of aggregations.

## 2. Three data shapes in the same module

Suppose the application uses bucket `shop`, scope `sales`, collection `orders`. An order document:

~~~json
{
  "tenantId": "tenant-01",
  "type": "order",
  "status": "PAID",
  "channel": "WEB",
  "totalCents": 125000,
  "createdAt": "2026-11-20T08:15:00.000Z"
}
~~~

The document key may be `order::1001`, stored in Couchbase metadata.

Different result types carry different meanings:

| Shape | Example | Corresponds to a single document? |
| --- | --- | --- |
| **Entity** | An `Order` with `@Id` equal to `order::1001` | Yes |
| **Document projection** | `OrderCard(id, status, totalCents)` from one order | Typically has one source document |
| **Aggregate result** | `ChannelTotals("WEB", 350, 42800000)` | No; computed across many documents |
| **Scalar** | Total order count `350L` | No |
| **Custom JSON** | `{"channel":"WEB","stats":{"count":350}}` | Not necessarily |

An aggregate row is a computed **read model**. To persist changes, you cannot call `save(channelTotals)` and expect Spring Data to update 350 orders automatically. If durable statistics must be stored, **design a dedicated statistics document**, its own update mechanism, identifier, and consistency policy.

### Entities typically carry metadata

An order entity might be defined as:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("sales")
@Collection("orders")
public class Order {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String type;
    private String status;
    private String channel;
    private Long totalCents;
    private String createdAt;

    // Constructor and getters/setters per project.
}
~~~

`@Id` maps the document key; `@Version` ties into CAS/optimistic locking per Spring Data Couchbase's mechanism. Yet a `WEB` revenue group has no single document key or CAS representing every order contributing to that group.

## 3. `SELECT` returns objects; `SELECT RAW` can return scalars

Before writing a Java mapper, know the exact shape of each SQL++ row.

### An object with an alias

~~~sql
SELECT COUNT(1) AS totalOrders
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID";
~~~

Typical row in the result:

~~~json
{
  "totalOrders": 350
}
~~~

Here `rowsAsObject()` fits because each row is a JSON object with key `totalOrders`.

### A scalar with `SELECT RAW`

~~~sql
SELECT RAW COUNT(1)
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID";
~~~

The row is a **numeric value**:

~~~json
350
~~~

Do not call `rowsAsObject()` on a scalar and then try `getLong("totalOrders")`: a scalar has no object fields. In the Java SDK, pick a scalar-compatible decoder such as `rowsAs(Long.class)` after verifying the numeric type returned on your version.

### An object with multiple expressions

~~~sql
SELECT COUNT(1) AS totalOrders,
       SUM(o.totalCents) AS revenueCents,
       MAX(o.createdAt) AS latestOrderAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID";
~~~

Row:

~~~json
{
  "totalOrders": 350,
  "revenueCents": 42800000,
  "latestOrderAt": "2026-11-20T08:15:00.000Z"
}
~~~

These three values describe the **entire set of filtered orders**. They are not three properties of some random order document.

## 4. `GROUP BY`: one row represents one group

The report page needs metrics across channels `WEB`, `APP`, and `STORE`:

~~~sql
SELECT o.channel AS channel,
       COUNT(1) AS orderCount,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID"
GROUP BY o.channel
ORDER BY orderCount DESC, channel ASC;
~~~

Sample result:

~~~json
[
  {
    "channel": "WEB",
    "orderCount": 350,
    "revenueCents": 42800000
  },
  {
    "channel": "APP",
    "orderCount": 245,
    "revenueCents": 25900000
  },
  {
    "channel": "STORE",
    "orderCount": 68,
    "revenueCents": 11900000
  }
]
~~~

663 documents were counted, yet only **3 result rows** exist. When paginating a channel report, `LIMIT 2` means **two groups**, not two orders.

A query can return both aggregate fields and group-key fields:

~~~sql
SELECT o.channel AS channel,
       COUNT(1) AS orderCount,
       SUM(o.totalCents) AS revenueCents,
       MIN(o.createdAt) AS firstOrderAt,
       MAX(o.createdAt) AS latestOrderAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID"
GROUP BY o.channel
ORDER BY orderCount DESC, channel ASC;
~~~

`MIN`/`MAX` over timestamp strings reflects earliest/latest time only if the format is **normalized to the same timezone and precision**. Do not assume chronological ordering if documents mix string formats or JSON types.

## 5. What do `WHERE`, `GROUP BY`, `HAVING`, and `ORDER BY` process?

An aggregate SQL++ query has multiple logical layers:

~~~sql
SELECT o.channel AS channel,
       COUNT(1) AS orderCount,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID"
GROUP BY o.channel
HAVING COUNT(1) >= $minOrders
ORDER BY orderCount DESC, channel ASC
LIMIT $limit OFFSET $offset;
~~~

Semantics:

1. `FROM` selects the keyspace.
2. `WHERE` filters **source documents** before forming groups.
3. `GROUP BY` partitions remaining documents into groups by `channel`.
4. `HAVING` filters **aggregated groups**, e.g. keeping only groups with at least 10 orders.
5. `SELECT` builds one summary row per qualifying group.
6. `ORDER BY` sorts the **group rows**.
7. `LIMIT`/`OFFSET` slices pages over **post-aggregation groups**, not the raw documents.

Never move `HAVING COUNT(1) >= 10` into `WHERE` just because both "filter": `WHERE` operates before aggregation and cannot test group counts equivalently.

### Wrong logical order: limiting documents before aggregating

Broken pattern:

~~~sql
-- Business-logic error if you want revenue for the entire reporting period.
SELECT COUNT(1) AS orderCount,
       SUM(x.totalCents) AS revenueCents
FROM (
    SELECT o.totalCents
    FROM `shop`.`sales`.`orders` AS o
    WHERE o.status = "PAID"
    LIMIT 20
) AS x;
~~~

This query aggregates **at most 20 orders from the subquery**, not all paid orders. `LIMIT` inside the subquery produces heavily skewed sample statistics.

If the goal is *top 20 groups*, run `GROUP BY`/`HAVING` first and then `ORDER BY`/`LIMIT` on the **grouped results**. Never apply entity paging to the source before aggregating unless business rules specifically ask to summarize that subset.

## 6. `COUNT`: easily confused metrics

With the same predicate, different count expressions carry different meanings:

~~~sql
SELECT COUNT(1) AS allOrders,
       COUNT(o.totalCents) AS ordersWithAmount,
       COUNT(DISTINCT o.channel) AS distinctChannels
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID";
~~~

| Expression | What does it count? | Notes |
| --- | --- | --- |
| `COUNT(1)` | Input rows passing the filter | Independent of whether any specific field exists |
| `COUNT(o.totalCents)` | Rows whose field is not `NULL`/`MISSING` | Can be smaller than `COUNT(1)` |
| `COUNT(DISTINCT o.channel)` | Distinct `channel` values under distinct semantics | Does not count documents; watch null/missing |
| `COUNT(1)` over a `GROUP BY` subquery | Number of **group rows** returned by the subquery | Right way to count `totalGroups` |

`COUNT(DISTINCT o.channel)` cannot always substitute for a group-counting query: if grouping uses `IFMISSINGORNULL`, multiple dimensions, `HAVING`, `JOIN`, or other business rules, the actual group count can differ from a simple `COUNT(DISTINCT field)`.

### How `SUM` and `AVG` handle missing data

~~~sql
SELECT COUNT(1) AS orders,
       COUNT(o.totalCents) AS ordersWithAmount,
       SUM(o.totalCents) AS revenueCents,
       AVG(o.totalCents) AS averageCents
FROM `shop`.`sales`.`orders` AS o
WHERE o.status = "PAID";
~~~

If documents lack `totalCents` or store `NULL`, do not implicitly assume `AVG` divides by all orders. Aggregate functions generally ignore non-applicable values per SQL++ semantics; the actual count of contributing items may differ from total order count.

You can intentionally default missing/null to 0:

~~~sql
SUM(IFMISSINGORNULL(o.totalCents, 0)) AS revenueCents
~~~

Yet "treat an order missing an amount as 0" is a **business decision**, not an always-valid technical trick. Documents with string `totalCents`, invalid negatives, or overflows must be validated/normalized rather than masked with fallbacks.

## 7. Currency and numeric types: aggregates need exact semantics

Monetary amounts should generally be stored in the **smallest currency unit**, e.g. integer `totalCents`, to avoid floating-point rounding risks.

DTO definition:

~~~java
public record ChannelTotals(
        String channel,
        long orderCount,
        long revenueCents,
        String latestOrderAt) {}
~~~

Rules:

- `COUNT` normally returns an integer; in Java, prefer `long` for large counts.
- `SUM` over integer money must verify actual numeric types in result JSON, overflow bounds, and rounding rules if sources are heterogeneous.
- Never use `double` to sum money and present it as exact.
- With multiple currencies, `SUM(totalCents)` makes sense only after **grouping/filtering by currency** or converting via explicit exchange rates and policies.
- For accounting reports, data provenance, timing, idempotency, and numeric invariants matter far more than a neat DTO.

For example, a JSON row might omit `latestOrderAt` if the expression evaluates to `MISSING`, or contain `null` when no qualifying value exists. The DTO and mapper must decide whether the field is required or nullable.

## 8. Normalizing group keys before aggregating

Some orders omit `channel` or have `channel: null`. If the UI wants them grouped under `UNKNOWN`, use the same expression in both `SELECT` and `GROUP BY`:

~~~sql
SELECT IFMISSINGORNULL(o.channel, "UNKNOWN") AS channel,
       COUNT(1) AS orderCount,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID"
GROUP BY IFMISSINGORNULL(o.channel, "UNKNOWN")
ORDER BY orderCount DESC, channel ASC;
~~~

This is a **grouping policy**: rows lacking a channel land in `UNKNOWN`. If the system also has a real channel literally named `UNKNOWN`, they will **merge together**. To distinguish "unset" from a real channel name, pick a distinct sentinel or include a `hasChannel` flag in the group key.

For channel strings, casing normalization should also be considered. `WEB` and `web` will split into two groups if unnormalized.

### Multi-dimensional `GROUP BY`

Statistics by channel and UTC day:

~~~sql
SELECT o.channel AS channel,
       SUBSTR(o.createdAt, 0, 10) AS dayUtc,
       COUNT(1) AS orderCount
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID"
  AND o.createdAt IS NOT MISSING
  AND o.createdAt IS NOT NULL
GROUP BY o.channel, SUBSTR(o.createdAt, 0, 10)
ORDER BY dayUtc DESC, channel ASC;
~~~

This query assumes `createdAt` is a uniform ISO-8601 UTC string: the first ten characters give the UTC date. If the product reports dates in Vietnam time, convert timezones before grouping; slicing the UTC string and labeling it "Vietnam day" is a business-logic bug.

Each **pair** (`dayUtc`, `channel`) is one group row. When paginating these groups, the sort must have enough tiebreakers to order every pair deterministically.

## 9. Do not use entity mapping for aggregate rows

An entity query typically returns the document body plus metadata needed for `@Id`, `@Version`, and converters. An aggregate query has no single backing document:

~~~sql
SELECT o.channel AS channel,
       COUNT(1) AS orderCount
FROM `shop`.`sales`.`orders` AS o
GROUP BY o.channel;
~~~

The row `{"channel":"WEB","orderCount":350}` **has no**:

- Document key of a "WEB stats document"—because the row is computed from many documents.
- Single CAS for the whole group—each source order has its own CAS.
- Required `Order` entity fields such as `status` or `tenantId`.
- Meaningful mutation for "saving this row" to update all underlying orders.

Do not force it into `Order` and call `repository.save(...)`. Aggregate results should be **records/DTOs/read models** without `@Document` or `@Id`, unless you are intentionally managing a **separate materialized statistics document**.

### Distinguishing entity projections from aggregate read models

| Aspect | Entity projection | Aggregate read model |
| --- | --- | --- |
| Source | Typically one document | Potentially thousands of documents |
| Query | `SELECT` subset of entity fields | `COUNT`/`SUM`/`GROUP BY` and expressions |
| ID/CAS | May need source document's ID/CAS | Usually no unique ID/CAS |
| Java type | Interface projection, DTO, or full entity | DTO/record/scalar/JSON |
| Writing back | Operation- and metadata-dependent; avoid saving partials | No natural mutation on an aggregate row |
| Pagination | Pages of documents | Pages of **groups/result rows** |

Repository projections sometimes still materialize the entity before constructing the DTO, depending on the query path and module support. Do not assume declaring a small Java type automatically restricts the SQL++ `SELECT` fields.

## 10. Reading aggregate rows with the Couchbase Java SDK

When you need guaranteed result shapes, write explicit SQL++ in a custom repository/service and map rows directly.

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;

import java.util.List;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public record ChannelTotals(
        String channel,
        long orderCount,
        long revenueCents) {}

// Illustrative method inside a class with a configured Cluster.
public List<ChannelTotals> summarizeChannels(
        Cluster cluster, String tenantId) {

    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalArgumentException("tenantId is required");
    }

    String statement = """
        SELECT IFMISSINGORNULL(o.channel, "UNKNOWN") AS channel,
               COUNT(1) AS orderCount,
               SUM(IFMISSINGORNULL(o.totalCents, 0)) AS revenueCents
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.tenantId = $tenantId
          AND o.type = "order"
          AND o.status = "PAID"
        GROUP BY IFMISSINGORNULL(o.channel, "UNKNOWN")
        ORDER BY orderCount DESC, channel ASC
        """;

    JsonObject parameters = JsonObject.create()
            .put("tenantId", tenantId);

    QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(parameters));

    return result.rowsAsObject().stream()
            .map(row -> new ChannelTotals(
                    row.getString("channel"),
                    row.getLong("orderCount"),
                    row.getLong("revenueCents")))
            .toList();
}
~~~

This example relies on a **strict data contract**: `totalCents` values are well-typed integers without overflow, and business policy permits defaulting missing/null to 0. On unvalidated data, add mapper checks for value types, nulls, numeric bounds, and malformed rows instead of calling `getLong` blindly.

Key points:

1. `QueryResult.rowsAsObject()` fits because `SELECT ... AS ...` returns objects.
2. Keys `channel`, `orderCount`, and `revenueCents` are the exact SQL++ aliases.
3. The DTO is a computed result with no `@Id` or `@Version`.
4. `tenantId` is bound as a parameter, never concatenated from HTTP input.
5. The query returns at most one row per channel after normalization.
6. `GROUP BY` can still process many documents even though only a few rows come back.
7. `ORDER BY` sorts by the aggregate metric and then `channel` for deterministic ordering on tied counts.

If you need only a **single number**, SQL++ `SELECT RAW COUNT(1)` with a matching scalar decoder is simpler; do not confuse scalar results with `rowsAsObject()` in this example.

## 11. Result shapes can also be nested objects

SQL++ supports constructing JSON objects directly from expressions:

~~~sql
SELECT o.channel AS channel,
       {
         "orders": COUNT(1),
         "revenueCents": SUM(o.totalCents)
       } AS statistics
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID"
GROUP BY o.channel
ORDER BY channel ASC;
~~~

Sample row:

~~~json
{
  "channel": "WEB",
  "statistics": {
    "orders": 350,
    "revenueCents": 42800000
  }
}
~~~

Java read models can be:

~~~java
public record Statistics(long orders, long revenueCents) {}

public record ChannelStatistics(
        String channel, Statistics statistics) {}
~~~

Reading SDK JSON:

~~~java
JsonObject stats = row.getObject("statistics");

ChannelStatistics dto = new ChannelStatistics(
        row.getString("channel"),
        new Statistics(
                stats.getLong("orders"),
                stats.getLong("revenueCents")));
~~~

Distinguish `{"statistics":null}`, missing `statistics`, and mistyped nested fields; the mapper snippet above assumes the result schema is verified. This is why **SQL++ aliases are part of the internal API contract**.

### `SELECT RAW` object vs. `SELECT` object differ

~~~sql
-- Each row is the object {"channel":"WEB","orders":350}.
SELECT RAW {
    "channel": o.channel,
    "orders": COUNT(1)
}
FROM `shop`.`sales`.`orders` AS o
GROUP BY o.channel;
~~~

Versus:

~~~sql
-- Each row has the wrapper {"summary":{"channel":"WEB","orders":350}}.
SELECT {
    "channel": o.channel,
    "orders": COUNT(1)
} AS summary
FROM `shop`.`sales`.`orders` AS o
GROUP BY o.channel;
~~~

The first emits the object at row root; the second emits an object containing field `summary`. Both decode via `rowsAsObject()`, yet traversal differs. This is a **data contract difference**, not a harmless formatting variation.

## 12. `ARRAY_AGG`: aggregating lists also has limits

SQL++ can collect values into an array:

~~~sql
SELECT o.channel AS channel,
       ARRAY_AGG(META(o).id) AS orderIds
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID"
GROUP BY o.channel;
~~~

If one channel has 200,000 orders, a single row can hold a 200,000-ID array—nothing like a tiny row with `COUNT` and `SUM`. Risks:

- The Query Service buffers a huge aggregate structure.
- Large JSON response despite returning only one group row.
- High memory consumption in the SDK/application while decoding.
- Increased timeouts, resource pressure, and latency.
- No pagination **inside the array** from putting `LIMIT 1` on the group count.

If the UI needs the order list for a channel, **drill down** with a separate paginated entity/projection query using `WHERE channel = ... ORDER BY ... LIMIT ...`. Use summary statistics for metrics and navigation, rather than stuffing all IDs into one aggregate row.

`DISTINCT` inside `ARRAY_AGG(DISTINCT ...)` removes data-level duplicates, yet is neither memory-free nor a substitute for pagination.

## 13. Paginating aggregate results: the unit is the group

Suppose there are 80 channels and the UI wants 10 channels per page, sorted by order count descending:

~~~sql
SELECT IFMISSINGORNULL(o.channel, "UNKNOWN") AS channel,
       COUNT(1) AS orderCount,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID"
GROUP BY IFMISSINGORNULL(o.channel, "UNKNOWN")
ORDER BY orderCount DESC, channel ASC
LIMIT 10 OFFSET 20;
~~~

With stationary data, this returns **groups** 21–30, not orders 21–30.

The sort `ORDER BY orderCount DESC, channel ASC` has two parts:

- `orderCount` puts channels with more orders first.
- `channel` breaks ties when multiple groups have identical order counts.

When grouping across multiple dimensions, the tiebreaker must cover the full group-key combination or another key truly unique at the **result-row level**.

**Important note:** a channel's order count can change continuously. Because `orderCount` is a mutable sort value, even with a tiebreaker key and valid SQL++, groups can shift positions between paginated requests. Reports requiring fixed results need periodic snapshots/materialization, not just `ORDER BY`.

## 14. A `Page` of groups must count groups, not documents

Suppose the data query returns 10 groups while 100,000 source documents match the filter. If the UI displays "Page 1/8" for 80 channels, the page total must be **80 groups**, not 100,000 orders.

Two queries with different purposes:

~~~sql
-- Counts source documents: NOT the number of groups.
SELECT COUNT(1) AS totalOrders
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID";
~~~

~~~sql
-- Counts the groups actually appearing in the result after GROUP BY.
SELECT COUNT(1) AS totalGroups
FROM (
    SELECT IFMISSINGORNULL(o.channel, "UNKNOWN") AS channel
    FROM `shop`.`sales`.`orders` AS o
    WHERE o.tenantId = $tenantId
      AND o.type = "order"
      AND o.status = "PAID"
    GROUP BY IFMISSINGORNULL(o.channel, "UNKNOWN")
) AS grouped;
~~~

If the data query has `HAVING COUNT(1) >= 10`, the group-counting subquery **must also include that `HAVING`**:

~~~sql
SELECT COUNT(1) AS totalGroups
FROM (
    SELECT IFMISSINGORNULL(o.channel, "UNKNOWN") AS channel
    FROM `shop`.`sales`.`orders` AS o
    WHERE o.tenantId = $tenantId
      AND o.type = "order"
      AND o.status = "PAID"
    GROUP BY IFMISSINGORNULL(o.channel, "UNKNOWN")
    HAVING COUNT(1) >= $minOrders
) AS grouped;
~~~

Never put the page's `LIMIT`/`OFFSET` inside the total-counting subquery, as that would count only the current page's groups instead of all qualifying groups.

### When can `COUNT(DISTINCT)` replace a group query?

If the business requirement is literally "distinct non-null/non-missing channel values," `COUNT(DISTINCT o.channel)` can fit. However, when normalizing missing values to `UNKNOWN`, grouping on multiple dimensions, using `HAVING`, `JOIN`, or complex filters, `totalGroups` **does not necessarily** match the distinct count of one raw field. Count the exact **rows of the grouped query** instead of prematurely optimizing into wrong business numbers.

## 15. Returning a group `Slice`/window without counting totals

If the UI only has a "Load more groups" button, avoid counting totals by fetching one extra group:

~~~sql
SELECT IFMISSINGORNULL(o.channel, "UNKNOWN") AS channel,
       COUNT(1) AS orderCount,
       SUM(IFMISSINGORNULL(o.totalCents, 0)) AS revenueCents
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.type = "order"
  AND o.status = "PAID"
GROUP BY IFMISSINGORNULL(o.channel, "UNKNOWN")
ORDER BY orderCount DESC, channel ASC
LIMIT 11 OFFSET 20;
~~~

With `pageSize = 10`:

1. If the query returns 11 groups, display the first 10 groups and set `hasNext = true`.
2. If it returns up to 10 groups, display all of them and set `hasNext = false`.
3. No `COUNT` query is needed just to determine `hasNext`.
4. Still, the server may have to **aggregate all matching documents** before picking the top groups; `LIMIT 11` does not make aggregation free.

You can use Spring Data's `SliceImpl<ChannelTotals>` as a **manually constructed metadata wrapper**, or define a custom DTO. `Slice` makes no promise of total group counts; `Page` requires the corresponding total. If a custom query already manages SQL++ `LIMIT`/`OFFSET` directly, avoid also adding `Pageable` to a `@Query` method where the framework might append duplicate clauses.

### Warning about `PageRequest.of(page, size + 1)`

If requesting page 3 with size 10, the offset must be 30. `PageRequest.of(3, 11)` produces offset 33 instead. Therefore, look-ahead must raise **`LIMIT` to 11 while keeping `OFFSET` at 30** in custom SQL++, rather than bumping `pageSize` on `PageRequest` and reusing the page number.

## 16. A clear aggregate-page DTO

Define the endpoint contract around the exact information the user needs:

~~~java
import java.util.List;

public record ChannelTotals(
        String channel,
        long orderCount,
        long revenueCents) {}

public record ChannelWindow(
        List<ChannelTotals> items,
        int page,
        int size,
        boolean hasNext) {}
~~~

Java SDK query path:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// Method inside a custom repository/service with a configured Cluster.
public ChannelWindow loadChannelWindow(
        Cluster cluster,
        String tenantId,
        int page,
        int size) {

    if (page < 0 || size < 1 || size > 100) {
        throw new IllegalArgumentException("Invalid page/size");
    }
    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalArgumentException("tenantId required");
    }

    long offset = Math.multiplyExact((long) page, (long) size);
    if (offset > 10_000) {
        throw new IllegalArgumentException("Page too deep");
    }

    String sql = """
        SELECT IFMISSINGORNULL(o.channel, "UNKNOWN") AS channel,
               COUNT(1) AS orderCount,
               SUM(IFMISSINGORNULL(o.totalCents, 0)) AS revenueCents
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.tenantId = $tenantId
          AND o.type = "order"
          AND o.status = "PAID"
        GROUP BY IFMISSINGORNULL(o.channel, "UNKNOWN")
        ORDER BY orderCount DESC, channel ASC
        LIMIT $limit OFFSET $offset
        """;

    JsonObject params = JsonObject.create()
            .put("tenantId", tenantId)
            .put("limit", size + 1)
            .put("offset", offset);

    QueryResult queryResult = cluster.query(
            sql, queryOptions().parameters(params));

    List<ChannelTotals> fetched = queryResult.rowsAsObject()
            .stream()
            .map(row -> new ChannelTotals(
                    row.getString("channel"),
                    row.getLong("orderCount"),
                    row.getLong("revenueCents")))
            .toList();

    boolean hasNext = fetched.size() > size;
    List<ChannelTotals> visible = hasNext
            ? fetched.subList(0, size)
            : fetched;

    return new ChannelWindow(
            List.copyOf(visible), page, size, hasNext);
}
~~~

Points to keep in mind:

- The `ChannelTotals` DTO **is not an entity** and carries no CAS.
- The query returns at most `size + 1` **groups**, not `size+1` source documents.
- `tenantId` is bound as a parameter and must come from authenticated context in multi-tenant apps.
- `size <= 100` and the max offset are **illustrative API policies**, not fixed Couchbase limits.
- Monetary/numeric computations require data-quality validation as discussed earlier.
- Inspect `EXPLAIN` and query profiles: `GROUP BY` can still process many documents even when output is tiny.

## 17. When the API needs an exact group total

Provide a different response contract:

~~~java
public record ChannelPage(
        List<ChannelTotals> items,
        int page,
        int size,
        long totalGroups,
        long totalPages) {}
~~~

Execution flow:

1. Data query with `GROUP BY`, `HAVING` (if any), `ORDER BY`, and `LIMIT`/`OFFSET` retrieves the content.
2. Count query using an equivalent `GROUP BY`/`HAVING` subquery **without pagination** obtains `totalGroups`.
3. Compute `totalPages` via ceiling integer division:

~~~java
long totalPages = totalGroups / size
        + (totalGroups % size == 0 ? 0 : 1);
~~~

4. Build `ChannelPage` or `PageImpl<ChannelTotals>` if interfacing with Spring Data APIs. Constructing `PageImpl` manually **does not make counting free**; the total must still be computed beforehand.

**Consistency note:** the data query and count query are two separate SQL++ reads. If orders are added, deleted, or change `status`/`channel` between them, `totalGroups` can differ from the groups that formed the page. Neither `PageImpl`, `Mono.zip`, nor `REQUEST_PLUS` automatically merges them into one snapshot.

## 18. Why `@Query`/repositories are not always the best fit

Spring Data Couchbase excels at entity mapping and repository methods. For instance, entity queries can use SpEL expressions like `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` to select documents along with needed metadata.

An aggregate query:

~~~sql
SELECT o.channel AS channel,
       COUNT(1) AS orderCount
FROM `shop`.`sales`.`orders` AS o
GROUP BY o.channel;
~~~

is not "an entity query missing a few fields"—it has a **fundamentally different result shape**.

Options available:

| Execution path | When to use | What to verify |
| --- | --- | --- |
| Derived repository query | Finding entities/projections from documents | Query derivation, mapping, sorting, metadata |
| Custom repository `@Query` | Queries fitting repository/converter capabilities | DTO return support, aliases, count/pagination support |
| `CouchbaseTemplate` | Queries/mapping via Spring Data APIs | Version-specific API, aggregate result mapping |
| Couchbase Java SDK `Cluster.query` | Full control of SQL++ and result shapes | JSON/DTO mapping, indexes, consistency, error handling |
| Reactive SDK / reactive template | Non-blocking execution in WebFlux | Server limits, backpressure, buffering |

Do not assume a `@Query` repository method returning `Page<ChannelTotals>` automatically derives a semantically right group count query; source document counts differ from group counts. For complex `GROUP BY`/`HAVING`/`JOIN`, **extracting a custom repository** is usually easier to control.

If using `@Query` with `Pageable`, Spring Data Couchbase may append `ORDER BY/LIMIT/OFFSET` automatically; avoid duplicating them inside the inline query while also passing `Pageable` if that module/version appends clauses automatically. A custom SDK query managing all SQL++ directly is cleaner for this aggregation example.

### Do not annotate a summary DTO with `@Document` just to appease converters

A `ChannelTotals` read model needs no bucket/scope/collection, `@Id`, or `@Version`. When you genuinely want to persist materialized metrics, create **a separate statistics entity** with its own ID (e.g. keyed by tenant, period, channel) and update mechanism; that is a write-model design problem distinct from live aggregate queries.

## 19. Reactive: aggregations do not turn into entities

Reactive execution does not change SQL++ result shapes. The Java SDK path can decode object rows like this:

~~~java
import com.couchbase.client.java.ReactiveCluster;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// Example method in a custom repository with ReactiveCluster.
public Flux<ChannelTotals> streamChannelTotals(
        ReactiveCluster cluster,
        String tenantId) {

    String sql = """
        SELECT IFMISSINGORNULL(o.channel, "UNKNOWN") AS channel,
               COUNT(1) AS orderCount,
               SUM(IFMISSINGORNULL(o.totalCents, 0)) AS revenueCents
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.tenantId = $tenantId
          AND o.type = "order"
          AND o.status = "PAID"
        GROUP BY IFMISSINGORNULL(o.channel, "UNKNOWN")
        ORDER BY orderCount DESC, channel ASC
        """;

    JsonObject params = JsonObject.create().put("tenantId", tenantId);

    return cluster.query(sql, queryOptions().parameters(params))
            .flatMapMany(result -> result.rowsAsObject())
            .map(row -> new ChannelTotals(
                    row.getString("channel"),
                    row.getLong("orderCount"),
                    row.getLong("revenueCents")));
}
~~~

This example **has no `LIMIT` yet**, so do not call `collectList()` unconditionally if group cardinality can be large. In paginated APIs, put `LIMIT`/`OFFSET` or cursor predicates **inside the SQL++**, and only then collect up to `pageSize + 1` rows into `Mono<ChannelWindow>`.

`Flux.take(10)` and `Flux.limitRate(10)` do not guarantee Couchbase Server computes only 10 groups. The server may still have to scan, join, sort, or aggregate many documents before emitting rows. Backpressure manages item flow, **not automatic `GROUP BY` optimization**.

When running the data query and count query concurrently:

~~~java
Mono<ChannelWindow> window = loadWindowReactive(...);
Mono<Long> totalGroups = countGroupsReactive(...);

Mono<ChannelPage> page = Mono.zip(window, totalGroups)
        .map(tuple -> buildPage(tuple.getT1(), tuple.getT2()));
~~~

`loadWindowReactive`, `countGroupsReactive`, and `buildPage` are **illustrative application helpers**. Two concurrent queries can still observe different data states; align consistency expectations with report requirements.

## 20. Reading `EXPLAIN` for aggregate queries

An aggregate query behaves very differently from fetching 20 entities.

~~~sql
EXPLAIN
SELECT IFMISSINGORNULL(o.channel, "UNKNOWN") AS channel,
       COUNT(1) AS orderCount,
       SUM(o.totalCents) AS revenueCents
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-01"
  AND o.type = "order"
  AND o.status = "PAID"
GROUP BY IFMISSINGORNULL(o.channel, "UNKNOWN")
ORDER BY orderCount DESC, channel ASC
LIMIT 10;
~~~

Candidate index supporting predicates/grouping:

~~~sql
CREATE INDEX ix_orders_tenant_status_channel
ON `shop`.`sales`.`orders` (
    tenantId,
    type,
    status,
    channel
);
~~~

This index **does not automatically** cover `totalCents` or the normalized `IFMISSINGORNULL` expression. The optimizer may have to `Fetch` document bodies or aggregate outside the Index Service. Index entries scanned and output group counts are two completely different quantities.

When checking `EXPLAIN`/profiling, examine:

1. **IndexScan:** does it match tenant/type/status accurately? Is selectivity high or low?
2. **Fetch:** does the index contain every field and expression needed to compute aggregates?
3. **Group/Aggregate:** is grouping performed in the Query Service or pushed down to the indexer?
4. **Order:** does sorting by `orderCount` require computing all groups before sorting?
5. **LIMIT:** at which stage does it apply? `LIMIT 10` on groups is not equivalent to reading only 10 documents.
6. **Group COUNT:** does the `totalGroups` count query repeat expensive grouping work?
7. **Memory/CPU/latency:** how do group cardinality, array aggregations, `DISTINCT`, and joins affect resources?
8. **Version:** index group/aggregate pushdown optimizations depend on the query plan and specific Couchbase Server capabilities.

Couchbase provides index group/aggregate pushdown optimizations under certain conditions, yet **never assume they always apply**. Compare real plans and measure p50/p95 latency, scanned rows, `Fetch` counts, and accuracy at scale.

### Do not add an index for every reporting dimension

Wide multi-field indexes help some queries while inflating storage and index update cost. Across reports by day, region, product type, and channel, design indexes for common workloads; heavy reports may need **materialized statistics** or dedicated pipelines rather than re-scanning every document on every HTTP request.

## 21. `JOIN`, `UNNEST`, and data-multiplication bugs

Suppose every order has an `items` array. Consider:

~~~sql
SELECT COUNT(1) AS linesCount
FROM `shop`.`sales`.`orders` AS o
UNNEST o.items AS item
WHERE o.status = "PAID";
~~~

`COUNT(1)` here counts **post-UNNEST item rows**, not orders. One order with 5 items produces 5 intermediate rows.

To count distinct orders, you may need `COUNT(DISTINCT META(o).id)` with appropriate predicates and join shapes, or rewrite to **avoid multiplying documents before counting**. To count line items, `COUNT(1)` after `UNNEST` is right.

Another bug: summing order-level revenue after `UNNEST`:

~~~sql
-- Caution: the same order totalCents can be summed repeatedly per item.
SELECT SUM(o.totalCents) AS wrongRevenue
FROM `shop`.`sales`.`orders` AS o
UNNEST o.items AS item
WHERE o.status = "PAID";
~~~

For example, a 100,000-cent order with 4 line items would be summed 4 times. The fix depends on business semantics: sum once at the order level, or sum `item.lineTotalCents` at the line-item level (with data validation)—never rely on `SUM(DISTINCT o.totalCents)` as a general trick because two distinct orders can have identical totals.

**Always define the unit of analysis before writing an aggregation:** order document, order line, unique customer, or channel/day group. When the unit of analysis is wrong, the query still runs and returns "pretty" yet business-wrong numbers.

## 22. Computation timing and report consistency

Aggregations often power dashboards where users assume figures are "exact as of right now." In Couchbase, however:

- Documents can be inserted, deleted, or modified while two queries run.
- Secondary indexes reflect updates with lag depending on scan consistency.
- `REQUEST_PLUS` waits for indexes to catch up to request time per Query Service semantics, yet **does not create a shared snapshot across multiple HTTP requests**.
- TTL removes expired documents from query results.
- Changing `status` or `channel` moves a document between groups.
- `totalGroups`, `orderCount`, and `revenueCents` evolve over time.

### Can CAS solve this?

No. CAS is a **single-document** version token useful for optimistic locking when editing that document. A `ChannelTotals("WEB", ...)` row summed across many orders has no unified CAS. Never use CAS as a group ID or claim aggregates were computed over one multi-request snapshot.

### When are materialized results needed?

If a periodic revenue report must be finalized as of T0:

1. Define the order set and business rules belonging to the period.
2. Run a snapshot/aggregation job under a designed consistency strategy.
3. Write results into a **dedicated report document** with a deterministic ID by tenant/period/channel/report-version.
4. You can use CAS/`@Version` for concurrent updates on that **materialized report document**, not on ephemeral SQL++ aggregates.
5. Record computation timestamp, data source, and completion status so users know report freshness.
6. Implement retry/idempotency, reconciliation, and resource cleanup.

A short transaction can protect a fitting set of mutations, yet will not magically "freeze" a report scanning millions of documents by keeping a transaction open across multiple HTTP requests. Design within Couchbase's actual transaction limits and semantics.

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning `Order` entity from `SELECT COUNT/SUM` | Missing ID/CAS/fields, broken mapping | Use DTO/record/scalar matching result shape |
| Calling `save` on a summary row | Unclear which document to update | Separate read models; design dedicated stats entity if persisting |
| Using `rowsAsObject()` for `SELECT RAW COUNT(1)` | Scalar has no object fields | Use a fitting scalar decoder |
| Query returns `AS orderCount`, mapper reads `count` | Null/missing or mapping failure | Lock aliases with contracts and tests |
| `COUNT(o.field)` instead of `COUNT(1)` | Skips rows with null/missing | Pick the semantically right count expression |
| `SUM(totalCents)` on mistyped data | Wrong sum, null, or runtime error | Validate/migrate schema, handle money/numbers explicitly |
| `GROUP BY channel` but total counts documents | Inflated `totalPages` | Count **groups** using matching `GROUP BY`/`HAVING` subquery |
| Counting groups while forgetting `HAVING` | Total disagrees with group list | Match group filter conditions in count query |
| Putting `LIMIT` on source before `GROUP BY` | Aggregates only an arbitrary subset | Aggregate first, paginate over group rows |
| `ORDER BY orderCount` with no tiebreaker | Tied groups lack total order | Append unique group key as tiebreaker |
| Aggregating after `UNNEST` ignoring row multiplication | Inflated counts/sums | Establish unit of analysis, count distinct appropriately |
| `ARRAY_AGG` of all IDs in a group | Huge memory and payload | Use a separate paginated drilldown query |
| Using `Slice` thinking `COUNT` is gone so aggregation is cheap | `GROUP BY` can still scan many documents | Check `EXPLAIN`, indexes, and measure latency |
| Using entity projections to auto-map arbitrary aggregate JSON | Converter may not support as assumed | Test on exact version or use SDK/custom repository |
| Independent count and data queries claiming one snapshot | Mismatched totals under live writes | Accept live semantics or materialize snapshots |
| Omitting tenant filter in aggregate queries | Multi-tenant data leakage | Enforce auth/tenant filters on every query |
| Treating `Mono.zip` as a transaction | Two queries can see different states | Design consistency independently |

## 24. Integration testing checklist

### Result shapes

1. `SELECT COUNT(1) AS totalOrders` returns an object with the exact alias.
2. `SELECT RAW COUNT(1)` returns a scalar; never decoded via `rowsAsObject()`.
3. `GROUP BY` returns one row per group under normalized keys.
4. Nested `AS statistics` object maps cleanly at the expected JSON level.
5. Every numeric field has appropriate type, range, and nullability.
6. No fabricated `@Id` or CAS exists on aggregate DTOs.

### Aggregation semantics

7. Test 0, 1, and multiple documents matching predicates.
8. Documents with missing fields, `null` fields, or wrong types do not silently corrupt results.
9. `COUNT(1)` differs from `COUNT(field)` when fields are absent.
10. `AVG` uses the right denominator; `SUM`/money never suffers floating-point rounding errors.
11. `GROUP BY IFMISSINGORNULL` handles sentinels properly, including literal sentinel collisions.
12. `HAVING` excludes non-qualifying groups accurately.
13. `JOIN`/`UNNEST` never accidentally multiplies business units.
14. Daily queries use consistent timezones and timestamp formats.

### Pagination and security

15. Page size 2 with 5 groups: page 0 gets 2, page 1 gets 2, page 2 gets 1.
16. `LIMIT size+1` returns one extra **group** to compute `hasNext`.
17. `totalGroups` counts rows after `GROUP BY`/`HAVING`, never `totalOrders`.
18. `ORDER BY` has a unique tiebreaker per group row.
19. Inserts/deletes can shift group order: API never promises a nonexistent snapshot.
20. Tenant, status, type discriminator, and permissions match across all queries including counts.
21. `Pageable` paired with `@Query` never emits duplicate `ORDER BY`/`LIMIT`/`OFFSET`.
22. Page size and offset are sensibly bounded; no unbounded result collection.

### Performance and reactive flows

23. `EXPLAIN` inspected separately for grouped data query and grouped count query.
24. Measure scanned index entries, `Fetch`, sorting, p95 latency, and group counts at scale.
25. Reactive pipelines never call `block()` on an event loop.
26. `collectList()` runs only after bounding result rows in the query.
27. Request cancellations, timeouts, and query errors never turn into fake "empty reports."
28. If using result materialization, test retries/idempotency and report timestamps.

### Sample test table

Suppose stationary data:

| Channel | PAID orders | Revenue cents |
| --- | ---: | ---: |
| WEB | 5 | 5000 |
| APP | 3 | 3600 |
| STORE | 1 | 700 |

With `size = 2` and `ORDER BY orderCount DESC, channel ASC`:

- Page 0 returns `WEB` and `APP`, `hasNext=true`.
- Page 1 returns `STORE`, `hasNext=false`.
- `totalGroups = 3` and `totalOrders = 9` — **two different numbers**.
- Adding another PAID document in `STORE` raises `totalOrders` to 10 while `totalGroups` stays 3.
- Adding a new channel `PARTNER` can raise `totalGroups` to 4 and alter group order.

## 25. Hands-on exercise

Build the report API:

~~~http
GET /reports/orders/by-channel?page=0&size=20
~~~

Requirements:

1. Data resides in collection `orders` with `tenant`, `status`, `channel`, `totalCents`, and `createdAt`.
2. Write SQL++ computing `orderCount` and `revenueCents` for `PAID` orders per channel.
3. Normalize missing/`null` channels into an explicit group per business policy.
4. Define `ChannelTotals` as a **record DTO**, without `@Document`.
5. Execute the query via a custom repository/SDK, mapping aliases explicitly.
6. Order by `orderCount DESC, channel ASC` with `LIMIT size+1` for `hasNext`.
7. When the UI requests a total, write the **group count** query matching `GROUP BY`/`HAVING`.
8. Seed at least three groups, including tied `orderCount` values and a document missing `totalCents`.
9. Test `SELECT RAW COUNT(1)` and compare result shape differences against `SELECT COUNT(1) AS total`.
10. Add a join or unnest to observe revenue-multiplication risk; fix it per unit of analysis.
11. Use `EXPLAIN` to inspect index/filter fit, aggregation, and `Fetch`.
12. Mutate data between page and total queries; document consistency limits.
13. Write a reactive variant using `ReactiveCluster.query` without relying on automatic `Mono<Page<...>>`.
14. Extend the report by UTC day and then by business timezone; explain the difference.

### Self-check questions

1. Why is a row `{"channel":"WEB","orderCount":350}` not an `Order` entity?
2. Can `META(o).id` serve as the unique ID for a `GROUP BY channel` row? Why or why not?
3. How does the result shape of `SELECT RAW COUNT(1)` differ from `SELECT COUNT(1) AS total`?
4. Under what circumstances do `COUNT(o.totalCents)` and `COUNT(1)` differ?
5. Why might `AVG(totalCents)` not divide by the total number of orders?
6. Distinguish `WHERE` and `HAVING` when filtering channels with at least 10 orders.
7. Why can `LIMIT 10` after `GROUP BY` still scan a huge number of documents?
8. With 100,000 orders across 15 groups, what must the total of `Page<ChannelTotals>` be?
9. Why might `COUNT(DISTINCT channel)` differ from the group count after normalization and `HAVING`?
10. What should the tiebreaker key be in group sorting when multiple groups share the same order count?
11. Why can `ARRAY_AGG` be memory-intensive even when returning only one row per group?
12. How can `SUM(order.totalCents)` after `UNNEST items` produce wrong numbers?
13. Why do an entity's `@Version`/CAS not apply directly to multi-entity aggregations?
14. When should reports be materialized instead of running live aggregate queries per request?
15. Why does `Mono.zip(dataQuery, countQuery)` not automatically create a snapshot?

## 26. Official documentation and version notes

- [Couchbase SQL++ — SELECT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectclause.html): `SELECT`, aliases, and result row shapes.
- [Couchbase SQL++ — GROUP BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/groupby.html): grouping, aggregation, and `HAVING`.
- [Couchbase SQL++ — Aggregate Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/aggregatefun.html): `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, and aggregate functions.
- [Couchbase SQL++ — ORDER BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html), [LIMIT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/limit.html), and [OFFSET](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/offset.html): ordering and limiting result rows.
- [Couchbase SQL++ — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): inspecting query plans.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): result shapes, `QueryResult`, query parameters, and SDK access.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository queries, `@Query`, mapping, and `Pageable` notes.
- [Spring Data — Projections](https://docs.spring.io/spring-data/couchbase/reference/repositories/projections.html): projections and module-specific limits.
- [Spring Data — Query Return Types](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-return-types-reference.html): `Page`, `Slice`, `List`, and publishers.

Depending on your **Couchbase Server, Java SDK, and Spring Data Couchbase** versions, scalar/DTO mapping details, index aggregate pushdown optimizations, repository `@Query` behavior, and reactive return types may differ. Therefore verify the **actual executed SQL++, returned JSON shapes, and integration tests** before treating examples as operational guarantees.

> **Remember:** Do not try to force every SQL++ result into an entity. `COUNT` can be a single number; `GROUP BY` returns **group** rows, not documents; `SELECT RAW` can return scalars or objects depending on the expression. Choose the right DTO/read model, count **groups** when paginating statistics, and use CAS/`@Version` only when there is a real document whose updates need concurrency control.

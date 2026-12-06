# Comparing Nested Select vs. JOIN by Query Count and Memory

Nested selects can generate multiple database round trips; JOINs can repeat root object data across many rows. Both approaches can build the exact same Java object graph, yet carry different network, mapping, and memory costs. This hands-on exercise designs a comparison to observe those costs rather than assuming one approach is always superior.

This exercise belongs to the **Integrated Practice** chapter of the **MYBATIS** module. The goal is to build two mappers that fetch a page of orders with their line items, keep the results equivalent, and measure executed SQL count, rows read, latency, and memory. The example uses Java/MyBatis with PostgreSQL; `LIMIT` syntax and execution plans need adjustment for other databases.

## 1. Experimental Questions

For the same page of `P` orders, each having `K` line items, answer:

- How many SQL statements does nested select execute?
- How many rows does JOIN return, and what data does it repeat?
- What is the total time to obtain the complete object graph?
- Do total allocation, peak memory, and retained graph differ?
- How do results change when relationships grow large, many orders have zero lines, or connection latency increases?

The scope of this exercise is a single `lines` collection. If a JOIN adds a second collection, row multiplication can change significantly and requires a separate experiment.

Do not compare an unloaded lazy nested list against an eagerly loaded JOIN. Those are two different workloads.

## 2. Schema and Test Dataset

Illustrative PostgreSQL schema:

```sql
CREATE TABLE purchase_order (
    tenant_id    bigint NOT NULL,
    id           bigint NOT NULL,
    order_number varchar(100) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE order_line (
    tenant_id    bigint NOT NULL,
    id           bigint NOT NULL,
    order_id     bigint NOT NULL,
    product_name varchar(200) NOT NULL,
    quantity     integer NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, id)
);

CREATE INDEX idx_order_line_parent
ON order_line (tenant_id, order_id, id);
```

Use synthetic data with a recorded seed and generator/version. Real identities or real orders are not needed to construct relationship distributions.

Input matrix:

| Variable | Cases worth testing |
| --- | --- |
| Orders per page | 0, 10, 50, 200 |
| Lines per order | 0, 1, 5, 50 |
| Skew | Most orders have few lines, some orders have very many |
| Root row width | Short and long strings within schema limits |
| Connection path | The actual network environment of the test |

If simulating network latency, use a controlled test environment. Never inject artificial slowdowns into a serving database just to produce measurements.

## 3. Shared Java Graph for Both Approaches

Both approaches must return the same structure:

```text
OrderView
  tenantId: Long
  id: Long
  orderNumber: String
  lines: List<OrderLineView>

OrderLineView
  id: Long
  productName: String
  quantity: Integer
```

Create two JavaBeans in package `com.example.compare`, with no-arg constructors and appropriate getters/setters. `OrderView.lines` can be initialized with `new ArrayList<>()`; verify that mapping still keeps an empty collection for orders with no lines.

Do not add database access logic, heavy parsing, or other lazy relations inside the DTOs. If present, those become extra factors that must be accounted for in the experiment design.

Mapper interface:

```java
package com.example.compare;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ComparisonMapper {
    List<OrderView> findPageNested(
        @Param("tenantId") long tenantId,
        @Param("limit") int limit
    );

    List<OrderView> findPageJoined(
        @Param("tenantId") long tenantId,
        @Param("limit") int limit
    );

    List<OrderLineView> findLines(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );
}
```

Bound `limit` in the calling layer according to the experiment scope. Every run uses the same tenant and the same stable dataset.

## 4. Approach A: Eager Nested Select

Place the following declarations in a mapper with namespace `com.example.compare.ComparisonMapper`:

```xml
<resultMap id="lineResult"
           type="com.example.compare.OrderLineView"
           autoMapping="false">
  <id property="id" column="line_id"/>
  <result property="productName" column="product_name"/>
  <result property="quantity" column="quantity"/>
</resultMap>

<resultMap id="nestedOrderResult"
           type="com.example.compare.OrderView"
           autoMapping="false">
  <id property="tenantId" column="tenant_id"/>
  <id property="id" column="order_id"/>
  <result property="orderNumber" column="order_number"/>
  <collection property="lines"
              ofType="com.example.compare.OrderLineView"
              column="{tenantId=tenant_id,orderId=order_id}"
              select="com.example.compare.ComparisonMapper.findLines"
              fetchType="eager"/>
</resultMap>

<select id="findPageNested"
        resultMap="nestedOrderResult"
        useCache="false">
  SELECT tenant_id, id AS order_id, order_number
  FROM purchase_order
  WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
  ORDER BY id
  LIMIT #{limit,jdbcType=INTEGER}
</select>

<select id="findLines"
        resultMap="lineResult"
        useCache="false">
  SELECT id AS line_id, product_name, quantity
  FROM order_line
  WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
    AND order_id = #{orderId,jdbcType=BIGINT}
  ORDER BY id
</select>
```

`column="{tenantId=tenant_id,orderId=order_id}"` creates a composite parameter for the nested query. Names on the left are properties of the parameter object; names on the right are columns from the root query result.

`fetchType="eager"` forces the comparison to load the collection per this mapping rather than pushing that work outside the timer. It does not turn a nested select into a JOIN.

With `P` orders having distinct keys, a fresh session per iteration, and no cache reusing results across runs, the typical expectation is:

```text
1 root-page SQL + P line-item SQLs
```

Even an order with 0 lines may still require a query to discover its collection is empty. When `P = 0`, only the root-page SQL runs.

## 5. Approach B: JOIN After Fetching the Root Page

```xml
<resultMap id="joinedOrderResult"
           type="com.example.compare.OrderView"
           autoMapping="false">
  <id property="tenantId" column="tenant_id"/>
  <id property="id" column="order_id"/>
  <result property="orderNumber" column="order_number"/>
  <collection property="lines"
              ofType="com.example.compare.OrderLineView"
              notNullColumn="line_id">
    <id property="id" column="line_id"/>
    <result property="productName" column="product_name"/>
    <result property="quantity" column="quantity"/>
  </collection>
</resultMap>

<select id="findPageJoined"
        resultMap="joinedOrderResult"
        useCache="false"
        resultOrdered="true">
  SELECT o.tenant_id,
         o.id AS order_id,
         o.order_number,
         l.id AS line_id,
         l.product_name,
         l.quantity
  FROM (
    SELECT tenant_id, id, order_number
    FROM purchase_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  ) o
  LEFT JOIN order_line l
    ON l.tenant_id = o.tenant_id
   AND l.order_id = o.id
  ORDER BY o.id, l.id
</select>
```

The root page is selected in the subquery before the JOIN. Placing LIMIT directly on the JOIN rows could fetch only part of a collection or fewer root objects than desired.

The two `<id>` elements on the root describe identity by tenant/id. `<id>` inside the collection identifies line items during mapping. `notNullColumn="line_id"` prevents creating a line item object from the null side of a LEFT JOIN when an order has no lines.

`resultOrdered="true"` promises MyBatis that rows for each root object are grouped contiguously. `ORDER BY o.id, l.id` within a single tenant satisfies this exercise's grouping. Do not keep this guarantee if you later alter ordering in a way that interleaves rows of the same order.

The expectation is one SQL statement for the whole page. However, the SQL row count is not the final `OrderView` count.

## 6. Predicting Row Counts Before Measuring

Let `k_i` be the line count of the `i`-th order on the page.

With nested select:

```text
Total rows read ≈ P + sum(k_i)
Typical SQL count = 1 + P
```

With LEFT JOIN:

```text
Rows read = sum(max(1, k_i))
SQL count = 1
```

These formulas describe the result sets of the two approaches in this exercise, excluding verification queries or other layers.

Example with 50 orders, 5 lines each:

| Approach | SQL | Result rows read |
| --- | ---: | ---: |
| Nested select | 51 | 50 + 250 = 300 |
| JOIN | 1 | 250 |

JOIN has fewer rows in the example, but repeats `tenant_id`, `order_id`, and `order_number` on every row. Byte volume can differ noticeably even when row count is modest.

If an order has 0 lines, LEFT JOIN still produces one row for that order. If every order has only one line, root-data repetition is lower than when each order has many lines.

Do not use the prediction table as benchmark results. It is a hypothesis to compare against actual counters and data.

## 7. Verifying Result Equivalence Before Measuring Speed

For each dataset configuration, assert:

- Both approaches return the same list of order ids in exact order.
- Each order has the same tenant and order number.
- Collections have the same ids, product names, and quantities in the specified order.
- Orders with zero lines still appear with an empty collection.
- No orders or lines belong to another tenant.
- Last page and empty page behave properly.

You can compare a field-by-field normalized representation of the graph. Do not rely on default POJO `equals()`, as that usually performs reference comparison.

A stable checksum helps verify data quickly across many iterations, but initial correctness tests still need to check structure and key fields so an under-specified checksum does not hide a mapping bug.

An approach that is faster because it drops a collection or truncates rows is not a valid optimization result.

## 8. Setting Measurement Boundaries Covering Full Data

A measurement iteration must end once the required graph has been fully constructed, with identical resource scope.

Java pseudo-code:

```java
long started = System.nanoTime();
List<OrderView> orders;

try (SqlSession session = sqlSessionFactory.openSession(ExecutorType.SIMPLE)) {
    ComparisonMapper mapper = session.getMapper(ComparisonMapper.class);
    orders = joined
        ? mapper.findPageJoined(tenantId, pageSize)
        : mapper.findPageNested(tenantId, pageSize);
}

long elapsedNanos = System.nanoTime() - started;
verifyAndConsume(orders);
```

`verifyAndConsume` is harness code to verify/consume the result. It must not trigger additional queries; both mappings above already chose eager loading. If you want to include DTO conversion or downstream processing, put that exact same work inside the timer for both approaches.

The example measures session open/close as well, though connection acquisition timing also depends on the datasource/transaction setup. You can measure pure query time additionally, provided both use the same definition and report boundaries explicitly.

Do not accumulate every `orders` list across all iterations into a benchmark results collection. Doing so retains all graphs and skews memory measurements. Store only the needed metrics/checksums and release references identically across runs.

## 9. Counting SQL Where Nested Queries Cannot Be Missed

Counting mapper method calls at the service layer will only see one root call per approach, because nested selects do not go through a Java service method.

Nor should you assume an interceptor intercepting a single `Executor.query` overload will see all internal queries. Internal invocations and proxy/cache layers can make an interception point miss the true JDBC SQL count.

To count actual executions, choose an observation point at the JDBC/datasource level or a database tool suited to the test environment. Verify it counts execute events rather than counting separate log lines for prepare, parameters, and totals as distinct queries.

In this workload, distinguish:

```text
mapper call count
MyBatis query invocation count
JDBC statement execution count
network exchange count
```

They are not always equal. A single SQL statement may require multiple fetch round trips, so "one-query JOIN" does not automatically mean exactly one network exchange.

## 10. Measuring Memory: Allocation, Peak, and Retained

Three quantities have different meanings:

| Metric | Indicates |
| --- | --- |
| Total allocation | How much data/objects were allocated during execution |
| Peak memory | Highest usage during the observed phase |
| Retained graph after completion | Data still alive because results remain referenced |

If both approaches construct the exact same DTO graph, the retained result data can be close. Do not conclude that JOIN certainly retains more objects just because SQL rows repeat; MyBatis collapses rows according to the result map.

However, temporary structures, driver buffers, mapping metadata, and object-aggregation overhead can differ. Nested selects also have their own statements/result sets, parameters, and intermediate data.

Use a profiler or JVM tool like JFR in a suitable configuration to observe allocation/GC and major object types. A single `heapUsedAfter - heapUsedBefore` subtraction is easily distorted by GC and allocations from other tasks.

Do not call `System.gc()` between blocks inside the timer and treat it as production behavior. If a dedicated retained-heap measurement is needed, design a separate run and describe the methodology clearly.

Process RSS is not synonymous with Java heap. It can also include native memory, thread stacks, code cache, and other regions; do not rename RSS as "resultMap memory".

## 11. Keeping Cache and Environment Consistent

In the exercise mapper, `useCache="false"` avoids reading the second-level cache for those statements. Opening a fresh session per run avoids reusing local cache from the previous run.

This does not disable database data/plan caches or driver/pool caches. Document warm-up and environment state clearly rather than stating broadly that "all caches were disabled".

Keep the following identical:

- Executor type, driver, and datasource/pool.
- Schema, indexes, and statistics.
- Unchanging data during correctness/performance comparisons.
- Concurrency level and network configuration.
- Logging: do not enable row-by-row TRACE on one approach while disabling it on the other.

You can alternate A/B runs to reduce ordering bias after appropriate warm-up. Do not run A cold and B hot and attribute the entire difference to mapper strategy.

For mutating data, a single JOIN SQL and multiple nested SQLs can also observe different data views depending on isolation level. Initial performance benchmarks should use stable data; if a use case requires evaluating consistency, create a dedicated concurrency scenario.

## 12. Result Recording Template

Do not fill fabricated numbers into conclusions. Use the following table for experimental results:

| Dataset | P | Line distribution | Approach | JDBC SQL | Rows read | p50/p95 | Allocation | Peak memory |
| --- | ---: | --- | --- | ---: | ---: | --- | --- | --- |
| Set A | 50 | 5/order | Nested | measure | measure | measure | measure | measure |
| Set A | 50 | 5/order | JOIN | measure | measure | measure | measure | measure |
| Set B | 50 | Skewed | Nested | measure | measure | measure | measure | measure |
| Set B | 50 | Skewed | JOIN | measure | measure | measure | measure | measure |

Also record sample count, duration, throughput, error rate, concurrency, and environment. If bytes transferred or JDBC rows cannot be measured reliably, leave blank and note the limitation instead of deriving from `orders.size()`.

Do not sum the p95 of individual nested queries to compute whole-turn p95. Compute the distribution directly over the completed iterations.

## 13. How to Interpret Result Patterns

### JOIN Clearly Faster on Small Relationships

A reasonable hypothesis is that eliminating round trips and statement overhead outweighs row-aggregation cost. Verify SQL counts, data volume, and database time to confirm.

### JOIN Reduces SQL but Increases Peak Memory or CPU

Inspect driver buffers, repeated data volume, resultMap structure, and object-deduplication/aggregation cost. Do not draw conclusions from query count alone.

### Nested Select Slows Significantly as Page Size Grows

Compare query count against `P`; if it scales with page size and individual queries are lightweight, round trips and overhead are likely major contributors. Lazy loading does not help if the use case still requires all collections.

### Both Approaches Close on Small Data

Fixed overhead, caches, and noise may dominate. Conclusions apply only to the tested workload region; do not extrapolate to large pages or different networks.

### JOIN Returns Fewer Objects or Missing Lines

Prioritize correctness bugs first: misplaced LIMIT, missing `<id>`, wrong aliases, or broken LEFT JOIN mapping. Do not use those measurements to select a strategy.

## 14. Next Step: Using Results to Choose a Design

If nested select shows clear N+1 overhead while JOIN duplicates too much data, the next option can be:

```text
1 query to fetch the order page
1 or a few queries to fetch lines by the page's set of ids
assemble collections in Java
```

This is a separate strategy to benchmark, not a variant to mix into ongoing A/B numbers. It adds requirements around empty collections, parameter chunking, and cross-query consistency.

If the screen only needs line counts or total amounts, you can choose a projection/set aggregation instead of loading collections. Any change in data contract must be stated explicitly when comparing.

Do not expand a single JOIN across multiple collections just to keep SQL count at one. Many-to-many multiplication across branches can multiply rows far more severely than this single-collection exercise.

## 15. Completion Criteria

1. Both approaches return identical graphs, ordering, and tenant scope.
2. The root page is bounded properly before joining the collection.
3. Actual SQL count is measured at an observation point that does not miss nested selects.
4. Row count and repeated data are distinguished from Java object count.
5. Allocation, peak memory, and retained graph are described methodologically.
6. Warm-up, caching, logging, and environment are kept equivalent.
7. Conclusions apply only to the verified distributions and load levels.

A good outcome from this exercise is not necessarily one approach winning everywhere. It is the ability to explain why query counts, data volume, and memory change, and then choose the data-fetching strategy suited to a specific MyBatis use case.

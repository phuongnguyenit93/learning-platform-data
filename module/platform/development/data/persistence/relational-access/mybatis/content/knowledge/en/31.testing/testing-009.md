# Testing Query Counts to Detect N+1 and Unintended Lazy Loading

A mapper returning the right data does not necessarily access the database in the intended way. A list of 20 orders might run one query, two controlled queries, or one list query followed by 20 customer queries. When assertions check only result contents, all three implementations can pass.

Query-count testing adds a contract on data-access behavior: which operations may load relationships, when they may do so, and how query count scales as data grows. The goal is catching N+1 and unintended lazy loading—not minimizing queries at all costs while ignoring result correctness.

## 1. How does N+1 manifest in MyBatis?

Suppose one query fetches N orders, and each order uses a nested select to fetch its customer:

```text
SELECT order list                     -> 1 query
SELECT customer for order 1           -> 1 query
SELECT customer for order 2           -> 1 query
...
SELECT customer for order N           -> 1 query
```

If every order points to a distinct customer with no cache hits:

```text
Q(N) = 1 + N
```

If multiple orders share a customer, caching or result reuse can bring secondary queries closer to the number of distinct uncached customer keys. Hence, a dataset with only one shared customer can hide the issue.

Lazy loading does not eliminate secondary queries. It may only shift when they run—from when the mapper returns the list to when code calls a getter, a serializer walks the object, or another step triggers loading.

## 2. Define "one query" before counting

Different observation layers report different numbers:

| Counting point | What is observed | Limitations to remember |
|---|---|---|
| Mapper method call | Java API invocation | Hides internal nested selects |
| `Executor.query` | Executor-level activity | Can include cache hits; overloads and internal calls affect observed counts |
| `StatementHandler.prepare` | Statement preparation | Reuse can make prepare counts differ from execution counts |
| `StatementHandler.query`/`queryCursor` | Handler-level query invocation | Fits standard MyBatis flows, still requires awareness of other plugins |
| JDBC statement execution | Calls through instrumented JDBC layer | Requires wrapping the right methods and datasource scope |
| Database-side observation | Activity seen by database | Can include noise from connections, health checks, or other clients |

This article uses a counter at `StatementHandler` for MyBatis tests. For normal SELECT queries where the plugin chain neither skips nor repeats execution, it reflects query execution path invocations after cache checks.

When exact JDBC-level proof is needed, use a verified datasource/JDBC recorder. Note that MyBatis may invoke `PreparedStatement.execute()`, not only `executeQuery()`. A recorder counting only `executeQuery` can miss real queries.

## 3. Place the measurement window around the exact action

Exclude migrations, fixture seeding, and cleanup statements from the use case's budget:

```text
Initialize database
Seed data
Create session and prepare test
        |
        v
   Start measuring
        |
        v
Calls and data access under test
        |
        v
   Stop measuring
        |
        v
Assert query count and results
Clean up fixture
```

The measurement window must also enclose whatever operation you want to guard. If the goal is "serializing the response must trigger zero extra queries", measuring only the mapper call is not enough.

Never use a global static counter across parallel tests. Queries from other tests can pollute measurements or reset the counter mid-use.

## 4. A counting interceptor for testing

The example below uses Java 17 to represent measurements with a record. The counter is thread-scoped, rejects nested measurement windows, and always cleans up on exceptions.

```java
package com.example.mybatis.testing;

import java.sql.Statement;
import java.util.Properties;

import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;

@Intercepts({
    @Signature(
        type = StatementHandler.class,
        method = "query",
        args = {Statement.class, ResultHandler.class}
    ),
    @Signature(
        type = StatementHandler.class,
        method = "queryCursor",
        args = {Statement.class}
    )
})
public final class QueryCounterInterceptor implements Interceptor {

    private final ThreadLocal<Counter> active = new ThreadLocal<>();

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        Counter counter = active.get();
        if (counter != null) {
            counter.count++;
        }
        return invocation.proceed();
    }

    public <T> Measured<T> measure(CheckedSupplier<T> action)
            throws Exception {
        if (active.get() != null) {
            throw new IllegalStateException("nested measurement");
        }

        Counter counter = new Counter();
        active.set(counter);
        try {
            T value = action.get();
            return new Measured<>(value, counter.count);
        } finally {
            active.remove();
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
    }

    @FunctionalInterface
    public interface CheckedSupplier<T> {
        T get() throws Exception;
    }

    public record Measured<T>(T value, int queryCount) {
    }

    private static final class Counter {
        private int count;
    }
}
```

Register this exact instance on the configuration of the factory under test before creating relevant sessions/executors:

```java
QueryCounterInterceptor counter = new QueryCounterInterceptor();
configuration.addInterceptor(counter);
```

The counter records attempted handler-level queries even if execution later errors. It does not count inserts/updates/deletes and does not measure driver network round-trips.

Do not use this example to count work dispatched to another thread: `ThreadLocal` does not follow async executors automatically. Multi-threaded use cases require proper correlation and a thread-safe recorder, not an unattributed shared counter.

## 5. Datasets must be rich enough to expose extra queries

Create at least three orders pointing to three distinct customers in the same tenant:

```text
Order 101 -> Customer 201
Order 102 -> Customer 202
Order 103 -> Customer 203
```

Give each customer a distinct name so the test confirms related data was actually read. Fixtures are test-owned and seeded prior to the measurement window.

Do not use:

```text
Order 101 -> Customer 201
Order 102 -> Customer 201
Order 103 -> Customer 201
```

as the only dataset for N+1, because repeated keys can be cached. A repeated-key dataset is still helpful as a supplementary caching test, not a substitute for distinct keys.

Always assert order counts and expected identities. A test returning an empty list can achieve a very low query count while failing to execute the use case.

## 6. Example of a lazy-loaded nested select

Assume `OrderRow` has properties `id`, `tenantId`, `orderCode`, and `customer`; `CustomerRow` has `id`, `displayName`. Both classes have matching getters/setters or mapping setup.

```xml
<resultMap id="customerMap"
           type="com.example.order.persistence.CustomerRow">
    <id column="id" property="id"/>
    <result column="display_name" property="displayName"/>
</resultMap>

<resultMap id="orderWithLazyCustomerMap"
           type="com.example.order.persistence.OrderRow">
    <id column="order_id" property="id"/>
    <result column="tenant_id" property="tenantId"/>
    <result column="order_code" property="orderCode"/>
    <association property="customer"
                 column="{tenantId=tenant_id,id=customer_id}"
                 select="findCustomerById"
                 fetchType="lazy"/>
</resultMap>

<select id="findOrders" resultMap="orderWithLazyCustomerMap">
    SELECT id AS order_id,
           tenant_id,
           order_code,
           customer_id
    FROM purchase_order
    WHERE tenant_id = #{tenantId}
    ORDER BY id
</select>

<select id="findCustomerById"
        parameterType="map"
        resultMap="customerMap">
    SELECT id, display_name
    FROM customer
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</select>
```

The composite column passes both tenant and ID to the nested select. Statements sit in the matching mapper namespace; method `findOrders` declares `@Param("tenantId")`.

The fixture must use the project's lazy-loading settings and proxy factory. When testing per-property loading, explicitly pin `aggressiveLazyLoading` and `lazyLoadTriggerMethods`. Never assume every getter or `toString()` has identical effects under every configuration.

## 7. Measure list loading separately from relationship access

With lazy loading configured as intended, a fresh session, and three distinct customers:

```java
try (SqlSession session = factory.openSession(false)) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);

    var roots = counter.measure(() -> mapper.findOrders(10L));

    assertEquals(1, roots.queryCount());
    assertEquals(3, roots.value().size());

    var names = counter.measure(() -> roots.value().stream()
        .map(order -> order.getCustomer().getDisplayName())
        .toList());

    assertEquals(3, names.queryCount());
    assertEquals(
        List.of("Customer A", "Customer B", "Customer C"),
        names.value()
    );

    var repeated = counter.measure(() -> roots.value().stream()
        .map(order -> order.getCustomer().getDisplayName())
        .toList());

    assertEquals(0, repeated.queryCount());
    session.rollback();
}
```

The example uses JUnit assertions, MyBatis `SqlSession`, and Java `List`. Ordered names follow the fixture and explicit `ORDER BY id`.

Results show one root query and three relationship-loading queries. Repeated access triggers zero queries once loaded. Never use the 0 count from repeated access to claim the design has no N+1.

With `fetchType="eager"`, extra queries may execute inside the first window. Switching from lazy to eager does not turn the strategy into a single join query.

## 8. Test serializers and access outside the persistence layer

A use case may return objects from a mapper and only hit `getCustomer()` during serialization. To guard that boundary, measure the exact serialization step using the application's configured serializer:

```java
var serialized = counter.measure(
    () -> objectMapper.writeValueAsString(orders)
);

assertEquals(0, serialized.queryCount());
```

Expecting 0 makes sense only when the design requires data to be preloaded or already mapped to a complete DTO. If testing to expose uninitialized lazy objects, the count can exceed 0 and indicates response preparation needs fixing.

With MyBatis, do not assume closing a session always causes every lazy getter to throw an exception like some other ORMs. Depending on settings and loader state, MyBatis may attempt to obtain an executor to load later. Therefore, observe query counts, data, and actual connection lifecycles rather than expecting one exception type.

Building an explicit DTO in the service decides what data must load before leaving the boundary. Then serializing that DTO inside the measurement window proves zero extra queries occur.

## 9. Joining is one fix; assert both counts and data

You can replace the nested select with a join:

```sql
SELECT o.id AS order_id,
       o.tenant_id AS tenant_id,
       o.order_code AS order_code,
       c.id AS customer_id,
       c.display_name AS customer_display_name
FROM purchase_order o
JOIN customer c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
WHERE o.tenant_id = ?
ORDER BY o.id
```

The association reuses `customerMap` via a prefix:

```xml
<resultMap id="orderWithCustomerJoinMap"
           type="com.example.order.persistence.OrderRow">
    <id column="order_id" property="id"/>
    <result column="tenant_id" property="tenantId"/>
    <result column="order_code" property="orderCode"/>
    <association property="customer"
                 resultMap="customerMap"
                 columnPrefix="customer_"/>
</resultMap>
```

`customerMap` uses base columns `id`, `display_name`; the prefix maps them to `customer_id`, `customer_display_name` in the join result.

Tests should measure both reading and traversing the relationship:

```java
var measured = counter.measure(() -> {
    List<OrderRow> orders = mapper.findOrdersWithCustomer(10L);
    return orders.stream()
        .map(order -> order.getCustomer().getDisplayName())
        .toList();
});

assertEquals(1, measured.queryCount());
assertEquals(
    List.of("Customer A", "Customer B", "Customer C"),
    measured.value()
);
```

Do not reduce the query assertion to 1 while dropping data assertions. A missing relationship mapping also lowers query count while returning wrong results.

For one-to-many collections, joins can multiply rows and affect pagination or row width. Pick a strategy suited to the use case rather than treating joins as the only solution.

## 10. Batch/set loading is another fix

A common pattern:

1. Read a page of orders.
2. Collect distinct customer IDs from the page.
3. Load all customers in one set query scoped by tenant.
4. Stitch them together in memory and build DTOs.

For a non-empty set fitting within one statement limit:

```text
Q(N) = 2
```

If the set requires chunking, the budget is one root query plus the number of chunks actually needed. Account for collection and parameter limits rather than turning N+1 into unbounded SQL.

Tests should verify:

- IDs are deduplicated as designed.
- An empty root list executes no useless secondary query.
- Every order receives the right customer.
- Other-tenant data is never stitched in.
- Original root ordering is preserved per contract.

A two-query budget can be cleaner than a very wide join. Query count is a behavioral indicator, not the sole metric of performance.

## 11. Test scaling across data sizes

A fixture with a single order cannot easily tell a good design apart from N+1. Run small but distinct sizes, such as N equals 1, 3, and 10, with distinct foreign keys.

| Strategy within example scope | Expected query-count formula |
|---|---|
| Nested select per distinct customer | `1 + N` |
| Single join | `1` |
| Load roots then load one customer set | `2` when non-empty and unchunked |
| Chunked set loading | `1 + chunks` |

You do not need tens of thousands of rows to spot linear growth. Pick small, meaningful data and contract edge cases.

Exact counts fit when query strategy is an explicit design contract. An upper bound can also help for use cases with valid branches, but never set a huge ceiling just so tests always pass.

## 12. Caching can mask or alter measurements

Before the measurement window, determine cache state:

- Is the session fresh?
- Has the query already run in this session?
- Does the mapper enable second-level cache?
- Could fixture seeding or prior tests have warmed the cache?
- Does local-cache scope match the scope under verification?

An initial N+1 test should usually run with deterministic data and cache state so secondary queries show up clearly. You can then add separate caching tests if caching is part of the contract.

Do not disable caching arbitrarily and claim the result represents full application behavior. Conversely, never let an accidentally warm cache make a row-by-row loading design appear query-free.

Clearing local cache does not automatically clear second-level caches. Pick the right mechanism or fixture setup for your scope and document measurement assumptions.

## 13. Small operations can trigger loading

When lazy loading is enabled, the following can access or trigger unloaded data:

- Relationship getters.
- JSON serializers traversing properties.
- `toString()` or logging whole objects.
- `equals()`/`hashCode()` depending on proxy and trigger-method settings.
- Debuggers inspecting properties.
- Assertions or deep-comparison libraries walking the full object graph.

Accordingly, recorder code must never call `toString()` on results or serialize objects for logging events. Keep count assertions separate from assertions that accidentally traverse relationships.

When testing a serializer, include it explicitly inside the measurement window. When testing only that a mapper returns root objects, avoid deep-comparison assertions that load all relationships before the next measurement phase.

## 14. Cursors and streams must be consumed inside the measured scope

A method returning a cursor may not have read all rows when it returns. If a use case iterates the cursor and touches relationships, the measurement window must cover consumption and keep the session/connection open through the proper lifecycle.

```text
Open session
    |
Start measuring
    |
Open cursor -> iterate rows under test -> access related data
    |
Stop measuring
    |
Close cursor and session
```

Do not return a cursor or stream outside a block that already closed the session and treat later queries as out of test scope. If production code actually does that, that lifecycle itself needs testing and redesign when broken.

The counter in this article includes `queryCursor`, yet still does not replace verifying proper resource closing.

## 15. Spring Boot integration and multiple datasources

When mappers are injected by Spring, the interceptor must belong to the exact `SqlSessionFactory` used by that mapper. With multiple datasources/factories, adding a recorder to the wrong factory yields meaningless zeros.

Also check whether test transactions keep sessions or caches alive longer than the real use case. An outer framework transaction can alter the observation boundary.

For async or multi-threaded flows, a simple `ThreadLocal` pattern misses work running off the measured thread. Use a recorder with explicit use-case correlation or test threads within scopes the counter covers. Never switch to a global counter and tolerate cross-test noise.

## 16. Practical test matrix

| Scenario | Key assertions |
|---|---|
| Root query before traversing relationships | Exact root query count and root count |
| First traversal of relationships | Secondary queries match chosen strategy |
| Re-reading already loaded data | No unexpected re-querying |
| Serializing complete DTO | Zero queries triggered |
| Serializing uninitialized lazy object | Exposes unintended queries per test design |
| Multiple distinct relation keys | Repeated-key cache cannot mask N+1 |
| One shared relation key | Reuse/caching behaves within scope |
| Empty root list | No wasted set-loading query runs |
| Increasing N | Query count does not grow linearly when constant count is designed |
| Cursor/stream | Measures full consumption and proper resource close |
| Multiple factories | Recorder attached to the right access path |

## 17. Measurement mistakes that produce false greens

- Counting only root mapper calls while ignoring nested selects.
- Counting only `prepare`, missing reused statements.
- Counting only JDBC `executeQuery` when execution uses `execute`.
- Using an empty fixture and asserting a low query count.
- Assigning one customer to all orders and skipping distinct keys.
- Starting measurement after an assertion already triggered lazy loading.
- Closing the measurement window before serialization or cursor consumption runs.
- Letting warm cache from a prior test skew results randomly.
- Attaching the counter to a different factory from the mapper's.
- Using `ThreadLocal` while ignoring work executed on another thread.

When counts look odd, inspect the measurement layer and window first. Never raise the query budget just to ignore an unexplained discrepancy.

## 18. Define a query contract for the use case

A useful contract looks like:

```text
Use case: read one page of orders with customer names

Correctness:
- All tenant orders in defined order.
- Each order carries the exact customer name.

Query behavior:
- At most two queries when customer set fits in one chunk.
- Zero queries during DTO serialization.
- Empty list case runs only the root query.

Measurement assumptions:
- Deterministic session/cache state.
- Entire use case executes on threads observed by the recorder.
```

Query-count testing is valuable when paired with data assertions and clear execution boundaries. With MyBatis, observe both when the mapper runs and when relationships are consumed—that is how you distinguish an intentional loading strategy from N+1 or lazy loading pushed into an unintended point in the application.
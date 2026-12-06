# Choosing localCacheScope SESSION or STATEMENT

`localCacheScope` determines how long MyBatis retains results in the local cache of a `SqlSession`. The two valid values are `SESSION` and `STATEMENT`; the default value is `SESSION`.

This decision directly affects the number of SQL executions, how long objects remain in memory, and the likelihood of re-reading a previously fetched result. In a Java application that actively writes SQL with MyBatis, choose the scope based on the actual unit of work and data-reading requirements, rather than assuming one value is optimal for every system.

## 1. The Question This Setting Answers

Consider two calls to the same statement with the same parameters in the same session:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(7L);
    Product second = mapper.findById(7L);
}
```

Assuming no second-level cache is enabled, no interceptor alters behavior, and no cache-clearing operation occurs in between:

- With `SESSION`, the second read can retrieve the result from the local cache, so only one `SELECT` executes.
- With `STATEMENT`, the cache from the first top-level query has been cleared before the next call begins, so the two calls produce two `SELECT` executions.

That is the primary difference to weigh. `localCacheScope` does not select a database, alter SQL, change transaction isolation levels, or govern the second-level cache lifecycle.

The Mapper and SQL used throughout the examples:

```java
public interface ProductMapper {
    Product findById(@Param("id") long id);
}
```

```xml
<mapper namespace="example.ProductMapper">
    <select id="findById" resultType="example.Product">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

The code snippets assume `Product` is a JavaBean with matching properties, the Mapper is registered, and `SqlSessionFactory` has been successfully initialized.

## 2. SESSION: Retaining Results for Reuse Within the Session

With `SESSION`, query results can continue to be reused within the same `SqlSession` after the Mapper method returns.

```text
SqlSession S
    |
    +-- findById(7) --> execute SQL --> store result A
    |
    +-- business logic in Java
    |
    +-- findById(7) --> can return A again
    |
    +-- clear cache or close session --> drop held entries
```

A cache hit requires an equivalent query key. The key is built from details such as the mapped statement, actual SQL, parameter values, and `RowBounds`. Reading the same record using two different statements does not mean sharing an entry.

`SESSION` does not mean results live immutably until the session closes. Writes through the session, commit, rollback, `clearCache()`, or appropriate flush requests still clear the local cache. After a clear, subsequent reads can repopulate the cache.

### 2.1. Benefits When a Transaction Intentionally Reads Repeatedly

For example, a quote-generation flow calls different business components. Both need to read the same product information:

```java
Product productForPricing = mapper.findById(productId);
PriceQuote quote = calculateQuote(productForPricing, quantity);

Product productForDisplay = mapper.findById(productId);
QuoteView view = buildView(productForDisplay, quote);
```

If the reads occur in the same session, share the same key, and the data has not been cleared from cache, `SESSION` can save a round trip to the database.

This benefit depends on how the code is structured. If the two calls use two different sessions, the local cache does not help share results. If the two components use two different statements, do not expect a cache hit merely because `productId` is the same.

### 2.2. Cost of Retaining Results

A session processing many different keys can retain many results in the local cache. For example, a loop reading tens of thousands of IDs in the same session can hold those objects until the next clear milestone.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    for (long id : manyProductIds) {
        Product product = mapper.findById(id);
        process(product);
    }
}
```

If the IDs do not repeat, the reuse benefit is low while the volume of retained data can grow. Review the unit-of-work size, pagination, or processing flow instead of keeping a session open just for caching.

## 3. STATEMENT: Clearing After a Top-Level Query

With `STATEMENT`, the local cache still exists to support MyBatis's internal processing, but it is cleared once a top-level query completes.

```text
SqlSession S
    |
    +-- findById(7) --> execute SQL --> finish query --> clear local cache
    |
    +-- business logic in Java
    |
    +-- findById(7) --> execute SQL again --> finish --> clear local cache
```

A useful consequence is that a subsequent Mapper call does not reuse the first-level entry from the previous call merely because they are in the same session. On the flip side, repeated reads may generate more queries.

### 3.1. “Statement” Does Not Mean Every Single SQL Line in Isolation in All Contexts

A top-level query can trigger multiple nested selects while building the object graph. MyBatis still needs the local cache during that process to support result reuse and handle relationships loaded via nested queries.

For example, reading a list of orders where each order maps its customer using a nested select:

```xml
<resultMap id="orderMap" type="example.Order">
    <id property="id" column="id"/>
    <association property="customer"
                 column="customer_id"
                 javaType="example.Customer"
                 select="example.CustomerMapper.findById"
                 fetchType="eager"/>
</resultMap>
```

During a single list query, multiple orders may point to the same customer. The local cache can still assist this processing even when configured as `STATEMENT`. It is not unconditionally wiped immediately after each nested select as if every sub-query were a completely independent unit.

When the top-level processing chain completes, `STATEMENT` clears the cache before subsequent top-level calls. If lazy loading is involved, when queries fire also depends on when properties are accessed; do not deduce SQL counts solely from the number of properties in `resultMap`.

### 3.2. `STATEMENT` Can Still Use Significant Memory for One Large Query

A shorter scope helps limit holding entries across multiple queries, but it does not shrink a single result of one million rows. If the application receives and holds a large list, that list still occupies memory after the local cache has been cleared.

Likewise, if application code stores results in a long-lived collection, switching `localCacheScope` does not free that collection. Distinguish references held by MyBatis from references held by the application.

## 4. Comparing What Actually Changes

| Criterion | `SESSION` | `STATEMENT` |
|---|---|---|
| Default value | Yes | No |
| Reuse results between two top-level queries with the same key in one session | Possible | Not via first-level cache |
| Entry retention after a top-level query ends | Can be retained until a session clear milestone | Cleared when the query processing chain completes |
| Impact on repeated reads | Can reduce SQL | Can increase SQL |
| Role of local cache in nested selects | Still exists | Still exists |
| Automatically makes a transaction see new commits from other sessions | No | No |
| Disables second-level cache or caches outside MyBatis | No | No |
| Automatically makes returned results immutable | No | No |
| Replaces closing `SqlSession` | No | No |

Do not judge the two values by a single criterion like “newer” or “faster.” One setting can reduce round trips while retaining more objects; the other can reduce unintended reuse while increasing query load.

## 5. Choosing by Business Scenario

### 5.1. Short Transaction Reading the Same Data Multiple Times

A short-lived service that performs multiple reads of the same statement with the same parameters and accepts reusing received objects is a good fit for `SESSION`.

Before relying on the cache, check whether write statements occur in between. An `insert`, `update`, or `delete` through the session can clear the local cache, so a “read, write, read” flow does not behave like a read-only repeated flow.

### 5.2. Wanting Each Top-Level Call Evaluated Again Through the Data Access Layer

A workflow with a longer session that needs to avoid having later calls receive a first-level object created by an earlier call can consider `STATEMENT`.

This condition alone is not enough to guarantee SQL always reaches the database or always sees the latest value. If the second-level cache is involved, results may still come from that cache. If the database maintains a snapshot for the transaction, the new SQL may still return stale data according to that snapshot.

### 5.3. Processing Many Different Keys with Little Reuse

When a task reads many distinct IDs and rarely re-reads the same key, `SESSION` can hold many entries while delivering few cache hits. `STATEMENT` is an option worth measuring, alongside splitting sessions and optimizing query patterns.

If the code is causing an N+1 problem, look into reading with `JOIN`, querying by a set of IDs, or redesigning `resultMap`. The local cache does not replace proper SQL design: when every key is different, both scopes can still generate many queries.

### 5.4. Code Frequently Modifies Objects Returned by the Mapper Directly

With `SESSION`, reading the same key again can return the exact object modified in Java. For example:

```java
Product first = mapper.findById(7L);
first.setName("Temporary display name");
Product second = mapper.findById(7L);
```

On a cache hit, `second` may contain the temporary name even though no `UPDATE` occurred. `STATEMENT` eliminates first-level entry reuse between these two calls, but it is not a general object-protection mechanism.

A better design is usually separating read data from DTOs mutated for presentation or calculation. Regardless of the chosen scope, MyBatis does not track changes on JavaBeans and automatically write them back to the database.

### 5.5. Needing to Fix One Read Point Without Changing the Whole Application

If only one specific flow needs to discard local entries before re-reading, consider `session.clearCache()` at the appropriate orchestration point when using MyBatis directly. If a statement has an explicit flush requirement, `flushCache="true"` is also a tool to understand separately.

Changing `localCacheScope` is a policy change on the MyBatis configuration that can affect many Mappers. Avoid making a global change to fix a phenomenon whose root cause is not yet understood.

## 6. How to Configure

### 6.1. MyBatis XML

```xml
<configuration>
    <settings>
        <setting name="localCacheScope" value="STATEMENT"/>
    </settings>

    <!-- Application environments and mapper registrations go here. -->
</configuration>
```

To keep the default policy, set `value="SESSION"` or omit this setting.

### 6.2. Java Configuration

If the application builds configuration in Java, you can set it directly:

```java
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.LocalCacheScope;

Configuration configuration = new Configuration();
configuration.setLocalCacheScope(LocalCacheScope.STATEMENT);
```

This `Configuration` object must be the one actually used to build `SqlSessionFactory`. The snippet only illustrates the setting; a complete configuration also requires environments, Mappers, and application components.

Do not toggle the setting back and forth on a live factory serving multiple requests to simulate per-request selection. Treat it as a stable infrastructure setting determined at startup.

### 6.3. Spring Boot with MyBatis Starter

When using the corresponding configuration mechanism of the MyBatis Spring Boot starter:

```yaml
mybatis:
  configuration:
    local-cache-scope: STATEMENT
```

If the application uses XML via `config-location`, a custom-built factory, or multiple `SqlSessionFactory` instances, identify which configuration source actually applies. Do not declare conflicting configuration sources simultaneously and assume the YAML value always takes effect.

You can check the value on the factory the Mapper actually uses:

```java
LocalCacheScope actualScope = sqlSessionFactory
        .getConfiguration()
        .getLocalCacheScope();

System.out.println(actualScope);
```

In a project with multiple datasources, each factory has its own configuration. Checking the value on factory A does not prove factory B uses the same scope.

## 7. How Spring Changes What “Same Session” Means

In MyBatis-Spring integration, Mappers usually go through `SqlSessionTemplate`. A properly configured Spring transaction can bind calls to the same session for the corresponding resource.

```java
@Service
public class ProductService {
    private final ProductMapper mapper;

    public ProductService(ProductMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public void compareReads(long id) {
        Product first = mapper.findById(id);
        Product second = mapper.findById(id);
    }
}
```

If the method is called through a Spring proxy and both reads participate in the same transaction with the same factory, `SESSION` can reuse the first-level result; `STATEMENT` does not retain the first-level entry across those two top-level queries.

Without an enclosing transaction, two independent Mapper calls generally do not have a persistent session to share the local cache. In that case, switching `SESSION` to `STATEMENT` alone may not produce the SQL count difference the author expects.

Therefore, before changing the setting, answer three questions: where does the transaction start and end, do the calls use the same `SqlSessionFactory`, and are they actually on the same Spring-managed execution path?

Do not store a `SqlSession` directly in a singleton or share a session across threads to increase cache hit rates. Choosing a cache scope does not change session resource-management and thread-safety requirements.

## 8. STATEMENT Does Not Guarantee “Reading the Latest”

Consider a product row with an initial price of 100:

```text
Transaction A: reads price 100
Transaction B: updates price to 120 and commits
Transaction A: reads price again
```

With `SESSION`, A may receive 100 because the first-level entry still exists. With `STATEMENT`, A does not reuse the first-level entry from the previous top-level read, yet it may still receive 100 if the database provides a stable snapshot for transaction A.

Even without snapshot behavior, the second-level cache or a service-layer cache may be involved. The local cache scope does not control those layers.

If the business requirement is checking a condition before updating, do not merely change `localCacheScope` and consider the concurrency issue solved. Correctness also depends on conditional update SQL, locking mechanisms, record versioning, and transaction design suited to the database.

## 9. Verifying the Choice with Small Scenarios

To evaluate the two scopes, isolate what is being measured:

1. Use a fixed existing record and a fixed mapped statement.
2. Temporarily test with a Mapper that has second-level cache disabled; exclude caches outside MyBatis from the measurement.
3. Open a new session for each scenario or set up an explicit equivalent Spring transaction.
4. Observe executed SQL or count JDBC calls rather than only measuring runtime.
5. Check `getLocalCacheScope()` on the actual factory.

Expected table when no other cache layers are involved:

| Scenario | `SESSION` | `STATEMENT` |
|---|---:|---:|
| Two top-level calls with the same key in one session | 1 SELECT | 2 SELECT |
| Two top-level calls with two different IDs | 2 SELECT | 2 SELECT |
| Two calls with the same key with `clearCache()` in between | 2 SELECT | 2 SELECT |
| Two calls with the same key, each opening a session | 2 SELECT | 2 SELECT |
| Two calls with the same key, with a cache-clearing write in between | 2 SELECT | 2 SELECT |

These counts are expectations for normal read queries in the described scenarios; they are not a SQL-counting rule for every `resultMap` with nested selects or lazy loading.

### 9.1. Measuring Real Flows Too

A test calling the same ID twice only proves the mechanism works, not that a setting is better for the application. When evaluating a real flow, record:

- Number of SQL executions and number of distinct query keys within a transaction.
- Overall execution time and database wait time.
- Memory footprint and object retention time in large sessions.
- Places where code mutates returned entities or lists and then continues reading in the same session.
- Repeated calls stemming from Mapper or service design that could be simplified.

If switching to `STATEMENT` causes query counts to spike, check whether the repeated reads are actually necessary. You can pass already-read results between business steps or optimize the SQL, instead of using the local cache to mask a hard-to-control access flow.

## 10. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| `STATEMENT` disables all MyBatis caching | It limits how long the local cache is retained; second-level cache is a separate setting |
| `SESSION` is a shared cache for all application requests | It belongs to an actual session; request boundaries do not automatically define session boundaries |
| `useCache="false"` is equivalent to `STATEMENT` | `useCache` relates to the statement's second-level cache |
| `cacheEnabled=false` makes every SELECT bypass the local cache | Local cache still needs to be considered separately |
| Auto-commit turns `SESSION` into `STATEMENT` | Auto-commit and local cache scope are two different choices |
| `STATEMENT` automatically fixes stale data in every transaction | Isolation levels and other cache layers can still keep read results unchanged |
| `SESSION` guarantees a single unique entity per primary key | Cache keys are based on query context; two different statements can return two different objects |
| `STATEMENT` lets you keep a SqlSession alive forever | Sessions must still have a clear lifecycle and be released properly |

## 11. A Practical Decision Process

Start by identifying the sessions and transactions in the flow to be optimized. If the calls do not share a session, changing the scope will not create local cache sharing between them.

Next, measure repeated reads of the same key and the need for result reuse. Keep `SESSION` when that benefit fits a short session, object mutations are controlled, and the flow's data requirements allow it. Consider `STATEMENT` when you want to limit retaining results across top-level queries or when the volume of entries held in the session costs more than it saves.

Finally, verify against the configuration actually used by the application, including second-level caching and transaction boundaries. A good choice is one with correct read behavior for the business and acceptable query cost; the setting name alone is not enough to draw a conclusion.
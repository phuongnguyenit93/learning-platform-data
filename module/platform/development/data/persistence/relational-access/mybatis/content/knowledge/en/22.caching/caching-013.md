# Data Changes Outside the Namespace and Stale Cache Risks

MyBatis's second-level cache is organized by namespace or by cache region shared via `cache-ref`. It does not automatically track every table and every write source that can affect a `SELECT` statement. Therefore, a successfully committed write can still leave stale results in another mapper's cache.

This risk does not arise only when two mappers touch the same table. Joined queries, views, aggregations, data imported by background jobs, and multi-instance deployments can all create change paths unknown to the cache region. To use caching effectively, design both the relationship between read queries and all write sources that alter their results.

## 1. Namespace Is a Configuration Boundary, Not a Data Dependency Graph

Suppose there are two mappers:

```text
example.product.ProductQueryMapper
    findById(id)
    findByCategory(categoryId)

example.admin.ProductAdminMapper
    updateName(id, name)
```

`ProductQueryMapper` has `<cache/>`. `ProductAdminMapper` updates the same `product` table, yet does not reference that cache.

MyBatis knows which namespace an executing statement belongs to and which cache is bound to that statement. It does not parse `UPDATE product` to find every namespace containing a `SELECT` that reads this table.

```text
ProductQueryMapper  -> cache Q -> SELECT from product

ProductAdminMapper -----------> UPDATE product
                                  |
                                  v
                            data changed

Without a matching cache link:
cache Q can still hold pre-UPDATE results.
```

`flushCache=true` on a write statement does not mean “clear all caches in the system.” It acts on the cache bound to the statement, while the executor write path handles the executing session's local cache. Other second-level regions are not automatically discovered by table name.

## 2. A Timeline That Produces Stale Data

Use independent sessions to isolate the issue from the local cache:

| Time | Action | State |
|---|---|---|
| T1 | Session A reads product via query mapper | Price from database is 350,000 |
| T2 | A completes cache publication | Region Q holds result with price 350,000 |
| T3 | Session B updates price to 390,000 via admin mapper | Real write command runs |
| T4 | B commits | Database holds price 390,000 |
| T5 | New session C reads via query mapper | Can receive price 350,000 from region Q |

C being a new session does not eliminate this risk. A new session lacks A's old local cache, yet it can still hit the shared second-level cache.

Do not conclude “commit failed” merely because C read the old price again. First inspect the data directly in the database and check which cache path served the query.

## 3. Join Queries Widen the Dependency Scope

A query may carry the name `ProductQueryMapper` yet depend on both product and category data:

```sql
SELECT p.id,
       p.name,
       c.name AS category_name
FROM product p
JOIN category c ON c.id = p.category_id
WHERE p.id = #{productId}
```

The result changes when:

- The product's name or category foreign key changes.
- The category's name changes.
- The product or category is deleted per the corresponding constraints and join type.

If only `ProductMapper` writes clear the cache, a rename statement in `CategoryMapper` can leave a stale `category_name`.

Similarly, the following queries each have multiple impact sources:

| Cached Query | Changes That Can Alter the Result |
|---|---|
| List of in-stock products | Inventory, product status, warehouse data |
| Order total | Line items, prices, promotions, and order status depending on SQL |
| Customer list by group | Customer profile and group membership |
| Revenue report | Orders, refunds, and related sources |
| Query against a view | Source tables used by the view |

The namespace name alone is not enough to infer those dependencies. Read the SQL and understand the data the business logic computes.

## 4. Reproducing with a Category Update Example

The example below uses a string result to focus on invalidation without adding complex result beans.

### 4.1. Sample Data

```sql
CREATE TABLE category (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    category_id BIGINT NOT NULL,
    FOREIGN KEY (category_id) REFERENCES category(id)
);

INSERT INTO category(id, name)
VALUES (1, 'Thiet bi van phong');

INSERT INTO product(id, name, category_id)
VALUES (10, 'Ban phim', 1);
```

### 4.2. Read Mapper with Cache

```java
package example.product;

import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    String findCategoryNameOfProduct(@Param("productId") long productId);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductQueryMapper">
    <cache/>

    <select id="findCategoryNameOfProduct"
            resultType="java.lang.String"
            useCache="true">
        SELECT c.name
        FROM product p
        JOIN category c ON c.id = p.category_id
        WHERE p.id = #{productId}
    </select>
</mapper>
```

### 4.3. Write Mapper Without Cache Link

```java
package example.category;

import org.apache.ibatis.annotations.Param;

public interface CategoryWriteMapper {
    int rename(@Param("id") long id, @Param("name") String name);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.category.CategoryWriteMapper">
    <update id="rename" flushCache="true">
        UPDATE category
        SET name = #{name}
        WHERE id = #{id}
    </update>
</mapper>
```

Register both mappers in the same MyBatis configuration and enable the second-level cache. `flushCache=true` is written explicitly to show that this attribute alone is insufficient when the statement is not linked to the region holding the read result.

### 4.4. Read, Write, Then Read with Three Sessions

The code assumes `sqlSessionFactory` is properly configured. Start with the data above and a clean cache, with no other process modifying the data:

```java
try (SqlSession readerA = sqlSessionFactory.openSession()) {
    String name = readerA.getMapper(ProductQueryMapper.class)
            .findCategoryNameOfProduct(10L);

    System.out.println(name); // Thiet bi van phong
    readerA.commit();         // Publishes pending cache entry.
}

try (SqlSession writer = sqlSessionFactory.openSession()) {
    writer.getMapper(CategoryWriteMapper.class)
            .rename(1L, "Phu kien may tinh");
    writer.commit();
}

try (SqlSession readerB = sqlSessionFactory.openSession()) {
    String name = readerB.getMapper(ProductQueryMapper.class)
            .findCategoryNameOfProduct(10L);

    System.out.println(name); // May still be Thiet bi van phong.
}
```

In this situation, the `category` table changed, yet `ProductQueryMapper`'s cache received no corresponding invalidation request. Inspecting JDBC logs may show the final read issued no `SELECT`.

## 5. Using cache-ref When Mappers Can Share One Region

One fix in the example is linking the write mapper to the read mapper's cache:

```xml
<mapper namespace="example.category.CategoryWriteMapper">
    <cache-ref namespace="example.product.ProductQueryMapper"/>

    <update id="rename" flushCache="true">
        UPDATE category
        SET name = #{name}
        WHERE id = #{id}
    </update>
</mapper>
```

Now the `rename` statement belongs to the shared cache region. When the write transaction path completes properly, the flush request affects the region holding the product's category name result.

```text
ProductQueryMapper ---- owns ----> Region Q
                                       ^
                                       |
CategoryWriteMapper ---- cache-ref ----+
```

After the write commits, a new reader session no longer uses that old entry if the region was invalidated and no other concurrent interaction altered the expected state.

### 5.1. Trade-Off of a Shared Region

The cache is flushed by region, not by locating the exact products whose category just changed. A single category rename can force many queries in the region to reload, even those not reading that category.

If categories are written often while product queries are heavy, hit rates can drop. That is a cost to measure, not a reason to skip invalidation and accept stale results beyond business tolerance.

### 5.2. One Statement Does Not Clear Multiple Independent Regions

Suppose there is also a `CategoryQueryMapper` with its own cache. If `CategoryWriteMapper` only references the product query region Q, that does not also clear the separate category query region.

`cache-ref` is not a list registering every affected region. One option is having genuinely related mappers share one region; another is disabling second-level caching on certain queries or designing an application-level invalidation mechanism.

As dependencies grow, review the entire read/write group's design rather than patching mapper pairs together piecemeal.

## 6. When Not to Second-Level Cache That Query

If a query has many hard-to-control write sources or strict freshness requirements, you can opt that statement itself out of the second-level cache:

```xml
<select id="findCategoryNameOfProduct"
        resultType="java.lang.String"
        useCache="false">
    SELECT c.name
    FROM product p
    JOIN category c ON c.id = p.category_id
    WHERE p.id = #{productId}
</select>
```

This is a clean choice when reliable invalidation cannot be designed at reasonable cost. Not every query in an application has to use the second-level cache.

However, `useCache=false` only skips the second level. Repeated reads within the same session can still receive data from the local cache when `localCacheScope=SESSION`.

If you need to avoid local reuse across independent calls, evaluate:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

And even when SQL actually runs again, transaction isolation level can still yield an old snapshot. Cache configuration does not override database transaction semantics.

## 7. Change Paths Outside MyBatis

### 7.1. Direct JDBC or Admin Tools

SQL executed via an admin tool does not go through a cached mapped statement. MyBatis is not automatically notified that a table changed.

The same happens when a write branch inside the same application uses direct JDBC while the read branch uses MyBatis caching. Sharing a datasource does not automatically provide cross-access-method invalidation.

### 7.2. Background Jobs and Other Applications

A nightly import job, event consumer, or another service may perform bulk updates. If the reading application's cache stays populated, users can see pre-import results.

Include those jobs in the data update contract: do they emit invalidation signals, wait for the reading application to process them, and how much lag does the business tolerate?

### 7.3. Triggers and SQL Side Effects

A mapped statement might update table A while a database trigger simultaneously modifies table B. If queries in another region depend on B, the cache can go stale even though Java code only sees an operation on A.

Dependency analysis must include database side effects, functions used by queries, and summary tables updated indirectly.

## 8. Application-Layer Invalidation Mechanisms

When multiple independent write sources must flush a cache together, a mechanism outside namespace configuration may be needed. Options include post-commit events, change-data-pipeline notifications, or an application cache with business-designed keys and regions.

Before picking a technology, define the contract:

1. Which source confirms a change has committed?
2. Which results does that change affect?
3. If a notification is delayed or lost, how long can stale data persist?
4. How does every instance receive and process the notification?
5. Could a concurrent read transaction reload data simultaneously with invalidation?

### 8.1. Invalidating Before Commit Creates a Gap

```text
T1: Writer clears cache.
T2: Reader misses cache, reads old price because writer has not committed.
T3: Reader stores old price back into cache.
T4: Writer commits with no post-commit invalidation left.
```

Stale data has been reloaded. Thus, an event meaning “data changed” usually needs to be tied to committed changes, not merely when a write starts.

### 8.2. Post-Commit Still Requires Addressing Reliability and Concurrency

If the application commits to the database and crashes before sending a notification, the cache may never be invalidated. The outbox pattern can record the event in the same data transaction so later publishing can recover; consumers must handle duplicates appropriately.

However, post-commit notifications do not eliminate all read/write races. A query started earlier can publish stale results after a flush. If business logic demands stronger consistency, you may need version checks, event ordering, or a cache mechanism fulfilling that contract.

Do not treat an isolated cache clear call as atomic with the database. In particular, calling `clear()` directly on a cache does not automatically participate in the transactional cache lifecycle of all other active sessions.

### 8.3. Eventual Consistency Can Be Chosen, If Made Explicit

Some data like catalog descriptions can tolerate brief delays. Event-driven invalidation paired with bounded retention can fit there.

For permissions, balances, or change-sensitive business validation steps, define read paths and check at decision time. Do not apply freshness tolerances meant for descriptive text to every data type.

## 9. Cache Expiration Is Only Part of the Solution

Example:

```xml
<cache eviction="LRU"
       size="512"
       flushInterval="30000"
       readOnly="false"/>
```

The configured interval is 30,000 milliseconds. With the default mechanism, `flushInterval` is interval-based region flushing triggered upon cache access; it is not a per-entry TTL guaranteeing every entry is always fresher than 30 seconds.

A short interval can shorten stale-data windows in typical flows, yet other factors remain:

- A read transaction may have started earlier.
- Local caches may continue retaining results.
- Pending-publication results may enter the second level afterward.
- Multiple instances have different flush timestamps and contents.

Moreover, flushing entire regions frequently can cause simultaneous cache misses and spike database load. Measure freshness and query load instead of just shrinking the interval until symptoms become rare in manual tests.

## 10. Pay Special Attention to Not-Found Results

Not only results with rows risk becoming stale. MyBatis can also retain query results with no matching rows in the query cache.

Example:

1. `findById(99)` finds no row; the mapper returns `null`.
2. A task outside the namespace creates product 99.
3. Calling the same query again can still return not-found if the old entry remains used.

Internally, the query cache works with query results as lists; an empty list is still a meaningful result. Do not assume “returning `null` is definitely not cached.”

Creation, data import, and existence-check flows must be tested alongside invalidation strategies just like update flows.

## 11. When the Application Runs Multiple Instances

With MyBatis's default in-memory cache, each configuration/factory has its own region. A write on instance A does not automatically clear the matching region in instance B merely because they share the same namespace and database.

```text
Instance A: mapper -> cache A -> same database
Instance B: mapper -> cache B -> same database

Clearing cache A does not automatically clear cache B.
```

`cache-ref` shares caches across namespaces within a given configuration; it does not create a distributed protocol.

When scaling instance counts, re-evaluate assumptions that held when running a single process. If using a distributed cache or custom implementation, verify invalidation, key scoping, transactions, and connection failure behavior rather than just verifying nodes can reach the same cache server.

## 12. Testing to Uncover Missed Update Paths

A good test should start from a specific read/write relationship and use fresh sessions to separate cache layers.

### 12.1. Testing Updates via Another Mapper

1. Prepare data and a clean cache.
2. Read via the cached mapper and complete the publication step.
3. Write via another namespace and commit.
4. Read with a new session.
5. Check database contents, mapper return values, and JDBC execution counts.

Running the test before and after fixing the cache relationship shows whether the configuration change truly resolved the bug.

### 12.2. Write-Source Matrix

| Change Source | What to Verify |
|---|---|
| Same namespace | `flushCache` and commit boundary work properly |
| Different namespace with `cache-ref` | Shared region is invalidated |
| Different namespace outside region | Alternative strategy exists or dependent query disables caching |
| Update to joined table | Do not check only the main table in the mapper's name |
| Direct JDBC | Invalidation notice or explicit freshness policy exists |
| Other application/job | Change signal reaches the right applications and instances |
| Creation after not-found result | Does not keep serving empty result beyond tolerance |
| Rollback | Results from uncommitted changes are not published |
| Two instances | Non-writing instance also handles freshness as required |

### 12.3. Testing Concurrent Cases

For critical data, simulate at least one slow reader and one writer:

```text
Reader starts old query
       |
Writer writes, commits, and requests invalidation
       |
Reader finishes and goes through cache publication step
```

The goal is evaluating the actual consistency contract, not assuming a sequential read-then-write test covers all conditions.

In Spring tests, watch transaction boundaries. A test that always rolls back at the end may skip the commit step you need to observe; two mapper calls inside the same test can also share a session. Design separate transactions for each phase when testing second-level caching.

## 13. Diagnostic Workflow When Users See Stale Data

### Step 1: Verify the Data Source

Check the exact database, schema, and read source. If the system has replicas, replication lag can make a real JDBC query still see stale data. Do not blame everything on MyBatis caching.

### Step 2: Verify Write SQL and Commit

Check which statement ran, affected row counts, and whether the transaction actually committed. An update matching zero rows or rolling back looks different from an un-flushed cache.

### Step 3: Determine Whether the Read Issued SQL

If no JDBC execution occurred, inspect second-level and local caches. If SQL ran, check parameters, datasource, isolation level, joins, and result mapping.

### Step 4: Connect Read Paths to Write Paths

Identify the read namespace, cache region, referencing mappers, and all sources updating dependent tables. Focus on the specific incident before expanding across the whole system.

### Step 5: Fix Relationships or Selectively Disable Caching

Choose shared regions, alternative invalidation mechanisms, or `useCache=false` as needed. Then re-test behavior and query counts to see the cost of the change.

Do not use application restarts as a regular invalidation mechanism. It temporarily empties in-memory caches without fixing missed dependencies.

## 14. Design Criteria to Limit Stale Caching

- Document the set of tables and data each cached query group depends on, especially for joins and reports.
- Control write paths or establish notification contracts for external write sources.
- Use `cache-ref` when namespaces need a shared region and the shared flush cost is acceptable.
- Avoid second-level caching for queries whose freshness needs exceed existing invalidation capabilities.
- Separate second-level cache tests from local cache and transaction isolation checks.
- Test across mappers, creation flows, rollbacks, and multiple instances when the architecture includes them.

Stale caches usually appear because the scope of data changes is broader than the configured invalidation scope. When both scopes are designed to align, MyBatis can reduce queries while keeping read/write behavior clear and verifiable.
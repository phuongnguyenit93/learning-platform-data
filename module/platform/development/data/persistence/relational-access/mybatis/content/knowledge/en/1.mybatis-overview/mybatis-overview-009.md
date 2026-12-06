# Suitable Use Cases and Limitations to Consider

## 1. Lesson Objectives

In the **Overview** chapter of the **MYBATIS** module, the question to answer is not only "What can MyBatis do?", but also "When does active control over writing SQL bring enough benefit to offset the effort of managing SQL?"

MyBatis handles mapping Java parameters into SQL statements and mapping query results back to objects. Developers actively design the statements, while MyBatis provides mechanisms such as Mappers, `SqlSession`, `resultMap`, dynamic SQL, and `TypeHandler` to organize data access. When moving to production, the team still needs to decide transaction boundaries, cache usage, batch modes, Spring Boot integration, testing, and query optimization.

After this lesson, you will be able to:

- Identify types of problems where MyBatis offers clear advantages.
- Distinguish SQL control from automated object lifecycle management.
- Estimate maintenance, testing, and operational costs before making a choice.
- Explain why a project may fit MyBatis in some parts while needing a different approach in the rest.

## 2. Essence of the Choice: SQL at the Center

Suppose an application needs a list of orders containing order code, customer name, total amount, and latest status. The data lives across multiple tables, yet the screen only needs a flat result model.

With MyBatis, you can write SQL tailored to that exact need, select the exact columns, and map them straight into a DTO. You are not forced to build an entire object graph mirroring the tables just to fetch data for a screen.

The typical thought flow is:

```text
Business data requirement
    -> Design SQL and parameters
    -> Define result structure
    -> Map to Java objects
    -> Test correctness and performance
```

This choice makes sense when SQL is a critical asset that needs to be read, reviewed, and tuned directly. It carries a commitment: the team must own and maintain SQL as production source code.

MyBatis is commonly called a SQL mapper. It does not provide a mechanism that tracks every change on objects and automatically turns those changes into update commands like the persistence context and dirty checking commonly seen when working with JPA. After modifying a property on a Java object you read, you still have to invoke an appropriate update statement if you want to change data in the database.

## 3. Cases Where MyBatis Usually Fits Well

### 3.1. Systems with Complex Read Queries

Lookup screens, internal dashboards, operational reports, or reconciliation features often require:

- Joining multiple tables with specific conditions.
- Aggregating, grouping, and computing over datasets.
- CTEs or window functions when supported by the DBMS.
- Selecting only a subset of columns rather than whole records.
- Varying result shapes according to usage needs.

Here, seeing the entire SQL statement lets developers and database specialists discuss on one shared representation. DTOs can be designed around query results rather than being constrained to individual table structures.

However, MyBatis does not turn a report scanning hundreds of millions of rows into a cheap query. You may still need pre-aggregation, partitioning, a data warehouse, or asynchronous processing. Control over writing SQL helps implement the optimal plan; it does not replace data design.

### 3.2. Existing Databases That Are Hard to Change

A legacy system may have inconsistent column names, composite keys, numerous status codes, views, or stored procedures. Table designs may reflect integration history rather than an idealized object model.

MyBatis fits when the team wants an understandable Java model while still working against that data structure:

- `resultMap` describes explicit mappings between columns and properties.
- SQL can apply column aliases to clarify result semantics.
- `TypeHandler` can convert specialized data types or conventions.
- Calling stored procedures can be configured when needed, with behavior depending on the database and JDBC driver.

This is adaptability, not an ability to fix a flawed data design automatically. If table relationships lack constraints or input data is inconsistent, the application still has to address those issues.

### 3.3. Need for Precise Control Over Statements and Round Trips

An API may require a single SELECT returning a few columns, or an UPDATE carrying a version condition to avoid overwriting someone else's changes.

With MyBatis, the SQL stays within the team's direct management scope. This helps when reviewing:

- Which columns are read and updated.
- Whether filter conditions sufficiently bound the data.
- Whether row locking or version checking is needed.
- How many statements a business flow executes.
- Whether the query can leverage an appropriate index.

Even so, mappings using nested queries or calling Mappers inside loops can still cause N+1. "Writing SQL yourself" only makes behavior easier to observe when well organized; it does not automatically stop query counts from growing excessively.

### 3.4. Teams with SQL Proficiency and Matching Review Practices

MyBatis tends to shine when the team can read execution plans, understand indexes, distinguish row-by-row processing from set-based operations, and test on the target DBMS.

If a team already has critical tuned SQL, MyBatis helps bring those statements into the Java application with clear mappings and data access boundaries.

Conversely, if every SQL query must wait on a single person, choosing MyBatis can enlarge that bottleneck. Operational capability and knowledge distribution within the team are part of the technical decision.

### 3.5. Applications with Many Optional Search Filters

Search screens may filter by status, date range, assignee, or list of organizational units. MyBatis dynamic SQL helps conditionally include or omit parts of a statement.

Benefits appear when conditions are organized clearly and parameters are used properly. If a Mapper packs too many unrelated business branches, the statement remains hard to test and optimize. Dynamic SQL needs complexity limits, just like any heavily branched code.

### 3.6. Need for Controlled Batch Writes

Data imports or bulk updates can benefit from batch mode and set-oriented SQL. MyBatis lets you implement those approaches, yet the application must manage batch sizes, flush timing, and transactions.

Three things must be distinguished:

- Calling multiple statements and grouping execution with JDBC batching.
- Writing a single SQL statement operating on multiple rows.
- Splitting work into multiple smaller transactions.

The three approaches affect memory, lock hold duration, recoverability, and atomicity differently. Choosing MyBatis does not decide these factors for you.

## 4. Example: Order Statistics API

Suppose a service needs revenue statistics per customer over a time period. Results include customer ID, order count, and total amount. This is a natural case for writing aggregation SQL and mapping it to a DTO.

Java result object:

```java
package example.orders;

import java.math.BigDecimal;

public class CustomerRevenue {
    private Long customerId;
    private Long orderCount;
    private BigDecimal revenue;

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public Long getOrderCount() {
        return orderCount;
    }

    public void setOrderCount(Long orderCount) {
        this.orderCount = orderCount;
    }

    public BigDecimal getRevenue() {
        return revenue;
    }

    public void setRevenue(BigDecimal revenue) {
        this.revenue = revenue;
    }
}
```

Mapper interface:

```java
package example.orders;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderReportMapper {
    List<CustomerRevenue> findRevenue(
        @Param("from") LocalDateTime from,
        @Param("to") LocalDateTime to,
        @Param("status") String status
    );
}
```

Corresponding Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.OrderReportMapper">
    <resultMap id="customerRevenueMap"
               type="example.orders.CustomerRevenue">
        <id property="customerId" column="customer_id" />
        <result property="orderCount" column="order_count" />
        <result property="revenue" column="revenue" />
    </resultMap>

    <select id="findRevenue" resultMap="customerRevenueMap">
        SELECT customer_id,
               COUNT(*) AS order_count,
               SUM(total_amount) AS revenue
        FROM purchase_order
        WHERE created_at &gt;= #{from}
          AND created_at &lt; #{to}
        <if test="status != null and status != ''">
          AND status = #{status}
        </if>
        GROUP BY customer_id
        ORDER BY customer_id
    </select>
</mapper>
```

The example illustrates mapping structure, not a standalone runnable application. To execute, the `purchase_order` table, data source configuration, Mapper registration, and compatible MyBatis/JDBC dependencies are required. Time mapping must match the column type and the application's time-zone conventions.

Several assumptions must be clarified before production use:

- `from` and `to` must be non-null, and `from` must be earlier than `to`.
- The time interval uses an inclusive start and exclusive end to align consecutive intervals cleanly.
- `total_amount` is non-null and summed values share the same currency; if multiple currencies exist, filter or group by currency as well.
- Time range and customer count must be bounded appropriately; returning a `List` can consume significant memory if results are huge.

What fits MyBatis is that the SQL directly expresses the read requirement. The team sees the aggregation clearly and can measure the execution plan on real data.

What you must take responsibility for is interval correctness, revenue calculation rules, indexes, result limits, and conditional branches. MyBatis does not know whether a cancelled order counts toward revenue.

## 5. Limitations to Consider

### 5.1. SQL and Mapping Volume Can Grow Quickly

With many tables and simple CRUD features, the team may have to repeat fairly similar INSERT, SELECT, UPDATE, and DELETE statements. When adding or renaming a column, related SQL statements and mappings must be checked.

Code generators or companion libraries can cut down this work, though that is an additional decision. Do not assume core MyBatis supplies all features of extension tools out of the box.

Maintenance cost also covers naming conventions, Mapper organization, controlling duplicate SQL, and compatibility checks when schemas change.

### 5.2. Object Relationship Management Is Not Fully Automatic

MyBatis supports mapping relationships via `association`, `collection`, JOIN results, or nested queries. However, the team must choose the loading strategy and write the corresponding SQL.

For instance, returning a list of customers and then querying orders per customer can create one initial query plus one per customer. Using a JOIN can cut round trips yet increase returned row counts due to parent-row duplication.

If business logic frequently manipulates large object graphs and expects automatic change tracking, cascading, and multi-relationship synchronization, evaluate a suitable ORM solution. An ORM also requires controlling queries and fetch strategies; this is a difference in working model, not a guarantee that one tool is always simpler.

### 5.3. Cross-Database Portability Depends on SQL

Basic SQL statements can be relatively easy to port. Parts such as pagination, upserts, key generation, JSON types, row locking, and date/time functions can vary across DBMSs.

MyBatis provides mechanisms to select statements by database vendor, yet that does not automatically translate all syntax or semantics. The team still needs to maintain and test SQL variants.

If a product requirement is supporting multiple DBMSs concurrently, factor this cost into estimates from the beginning. Being able to write DBMS-specific SQL is a support feature, not free portability.

### 5.4. Faulty SQL Often Surfaces Only When That Execution Path Runs

Java can compile cleanly while a column name in SQL is wrong. A dynamic SQL branch that only triggers under specific input conditions may never run in simple tests.

Therefore, tests that only mock Mappers are insufficient to prove SQL correctness. Integration tests running critical queries against the target DBMS with representative schemas and data are needed.

Mocked or in-memory databases can help for certain purposes, yet do not guarantee reproducing full syntax, data types, locking, and execution plans of the deployment environment.

### 5.5. Parameter Safety Must Be Protected by Design

In MyBatis, `#{value}` binds parameter values via prepared statements. `${value}` substitutes content directly into SQL and must never receive arbitrary user input.

For example, a sort column name is part of SQL structure, not a value bindable the normal way. Map user choices to an allowlist of column names, or use SQL branches containing fixed column names.

Similarly, using parameters does not automatically solve data authorization requirements. If every query must be scoped by `tenant_id`, that condition must appear in the design and be tested. Syntactically valid SQL can still return data the caller is not permitted to see.

### 5.6. Transactions and Concurrent Updates Remain Application Responsibilities

MyBatis can participate in transaction management via `SqlSession` or Spring integration. Transaction boundaries must still be placed per business rules.

In a Spring Boot app using MyBatis-Spring, Mappers must participate in the same configured data source and transaction mechanism. Do not open an independent `SqlSession` mid-flow and assume all operations belong to the same transaction.

Requirements such as atomic updates, version checks, deadlock handling, or conditional retries require explicit design. For example, if using optimistic locking via a `version` column, the team must include the version condition in the UPDATE and check the affected row count. Core MyBatis does not infer that rule from a Java property named `version`.

### 5.7. Caching Does Not Replace a Data Consistency Strategy

MyBatis has a local cache tied to `SqlSession` and configurable second-level caching. These mechanisms have their own scopes, usage conditions, and invalidation rules.

Do not assume a cache automatically knows about changes from other services, external jobs, or SQL executed through other paths. In particular, multiple Mappers reading or writing the same table may require careful review of cache scopes and invalidation mechanisms.

Before enabling caching, define how stale data is allowed to be, who can update it, and how consistency issues are observed. In the overview phase, the key rule is choosing caching based on business requirements, not on a gut feeling that caching makes every query better.

### 5.8. Controlling SQL Does Not Guarantee Performance

A query missing an index, joining with wrong conditions, returning too many columns, or doing deep offset pagination can still be slow when written with MyBatis.

Likewise, batching does not guarantee errors surface immediately on the offending Mapper call; errors may appear at flush or commit time. Checking affected row counts and generated key handling must also be tested against the actual JDBC driver and configuration.

Performance must be evaluated with data: SQL count, data read volume, latency, connection hold time, execution plans, and behavior under concurrent requests.

## 6. Comparison by Selection Criteria

| Criterion | MyBatis | JPA with an ORM like Hibernate | Raw JDBC or JdbcTemplate |
| --- | --- | --- | --- |
| Common starting point | SQL and result structure | Entity model and object lifecycle | SQL and JDBC operations |
| SQL control | Directly in Mapper | Queries and native SQL available; many statements generated by ORM | Direct |
| Result mapping | Built-in resultMap and TypeHandler | Entity mapping; DTO query options | Manual or via RowMapper/helpers |
| Object change tracking | No persistence-context dirty checking | Present under matching lifecycle and transaction conditions | None |
| Simple CRUD tasks | Usually need to write or generate statements | Extensive entity-based automation | Usually need to write statements and related handling code |
| DBMS-specific SQL | Easy to express directly; team maintains differences | Provider features or native SQL available | Easy to express directly; team maintains differences |
| Testing focus | SQL, mapping, dynamic branches, transactions | Entity mapping, generated queries, relationship loading, transactions | SQL, manual mapping, JDBC handling, transactions |

The table reflects typical tendencies, not absolute boundaries. For example, JPA can still serve reporting queries via native SQL; JdbcTemplate can still be organized into a clean data access layer. The choice should stem from the portion of work consuming the most time and carrying the most risk in the application.

## 7. When Should You Consider Another Option?

### 7.1. CRUD Dominates and the Entity Model Is Fairly Stable

If most features merely save, find, and update entities with familiar relationships, an ORM's automation can substantially reduce the SQL and mappings to maintain.

Evaluate based on actual operation counts. A few complex reports do not automatically force the entire system onto MyBatis.

### 7.2. The Data Access Layer Is Very Small

An internal utility with only a handful of simple SQL statements can be served well by JDBC or JdbcTemplate. Adding MyBatis may not provide enough benefit to offset new configuration and conventions.

Conversely, as the number of mappings and statements grows, the organizational benefits of Mappers can become clear. The scale of code to maintain matters more than the tool's user count.

### 7.3. End-to-End Reactive Processing Is Required

MyBatis normally operates over JDBC, which uses a blocking I/O model. Putting Mapper calls inside a reactive pipeline does not turn database access into non-blocking I/O.

If non-blocking is a mandatory architectural requirement, evaluate a data access solution suited to that requirement. If blocking JDBC is acceptable, design execution resources and concurrency limits accordingly.

### 7.4. Unable to Test SQL on a Suitable Environment Yet

If the team lacks representative data, cannot observe SQL statements, and cannot test dynamic branches, adopting a SQL-centric tool carries hard-to-control risks.

That may be a reason to invest in processes first, narrow adoption scope, or pick a tool better aligned with current capabilities. No library completely replaces testing data access.

## 8. Three Decision-Making Scenarios

### Scenario A: Transaction Lookup Portal on an Existing Database

Characteristics: many filters, tables shared by multiple systems, results returned as DTOs, and specific query tuning requirements.

**Assessment:** MyBatis is a strong candidate. The team needs to standardize parameters, bound lookup ranges, enforce data authorization, and test execution plans on sufficiently large datasets. If other systems update the same tables, be especially cautious when designing caches.

### Scenario B: New Catalog Management App with Many Similar CRUD Operations

Characteristics: simple data model, few specialized queries, and initial development speed matters.

**Assessment:** Compare the cost of writing Mappers against the automation of an ORM or another data access solution. MyBatis still works, yet SQL control might not be the decisive advantage here.

### Scenario C: Bulk Record Import and Related Status Updates

Characteristics: heavy write volume, data constraints, and mid-process failure recovery requirements.

**Assessment:** MyBatis supports SQL and batch implementations, yet the core decisions lie in transaction unit size, idempotency, batch size, and error-handling strategy. If splitting batches means splitting transactions, explicitly accept the possibility that earlier chunks already committed when a later chunk fails.

## 9. Combining Multiple Data Access Approaches

An application can use an ORM for entity management and MyBatis for specific read queries. This combination can be helpful when responsibility boundaries are clear.

Before adopting it, answer:

1. Do both mechanisms properly participate in the same transaction when business logic requires it?
2. If the ORM holds unflushed changes, will a MyBatis query see the data at the right time?
3. If MyBatis updates data, do objects or caches managed by the ORM become stale?
4. Can the team trace total SQL counts and audit data write paths?

Using two tools increases the number of states to understand. Combine them only when benefits from each side are clear enough and the team has tests for the intersection points, especially when both write to the same table.

## 10. How to Evaluate Before Committing to a Technology

Instead of trying just a simple SELECT, pick a representative vertical slice of the system:

1. **A hard read query:** with JOINs, filters, and realistic pagination or aggregation.
2. **A transactional write flow:** containing at least operations that must succeed or fail together.
3. **A schema change:** adding or renaming a column to observe how many places must be updated.
4. **An error scenario:** data violating constraints, concurrent updates, or a failing write batch.

Evaluate the following outcomes:

| Question | Evidence to collect |
| --- | --- |
| Is it easy to understand and review? | SQL, Mapper, and result model can be accurately explained by someone else |
| Does it meet performance goals? | SQL counts, latency, and execution plans on representative datasets |
| Are changes costly? | Number of mappings, queries, and tests updated when the schema changes |
| Are transactions right? | Rollback tests and concurrent update behavior |
| Is it operable? | Observability of SQL errors, query duration, and connection resources |
| Can the team own it? | Multiple members can modify and test the same kind of Mapper |

No single universal scorecard fits every project. Define mandatory criteria first, then compare tools against those criteria. A slightly faster solution that fails transaction requirements or is too hard to maintain may not be the right choice.

## 11. Misconceptions to Avoid

**"MyBatis is always faster than ORM."** Performance depends on executed SQL, round trips, data, and configuration. The tool only affects how those operations are constructed and organized.

**"Using MyBatis means no need to understand JDBC."** Connections, prepared statements, transactions, batching, and drivers still directly affect application behavior.

**"Writing SQL yourself avoids N+1."** Nested queries, relationship loading, and loops calling Mappers can still generate many unnecessary round trips.

**"Spring Boot handles all transaction issues automatically."** Integration helps configure and coordinate resources, while business boundaries, data source configuration, and rollback conditions must still be designed properly.

**"Enabling cache is a default optimization step."** Caching is appropriate only when scope and data consistency requirements are well understood.

**"Dynamic SQL solves all query variants."** Too many branches can make statements hard to read, hard to test, and produce different execution plans. Sometimes splitting into focused queries with clear purposes is easier to maintain.

## 12. Self-Check on Decision-Making Ability

1. An API needs only five columns from six tables, while the entity model has extensive relationships. Why might MyBatis fit?
2. If the team wants to mutate Java objects and have the system auto-detect changed properties to write to the database, what must be considered before choosing MyBatis?
3. Why is a SQL statement running fine on an in-memory test database insufficient to guarantee it runs properly in production?
4. When an external job updates a table read by a Mapper, what questions must be asked before enabling second-level cache?
5. Why must batch processing be evaluated alongside transaction size and error recovery?

**Answer Hints:**

1. You can design SQL matching the exact need and map directly to a DTO while controlling columns and round trips. Row counts and execution plans still need verification.
2. MyBatis lacks persistence-context dirty checking; the application must call explicit write commands or choose a suitable object-lifecycle management solution.
3. Syntax, data types, locking, and optimizers can differ. Integration tests against the target DBMS are needed for critical behaviors.
4. Who invalidates stale data, how much staleness is acceptable, and are all update paths within the cache's management scope?
5. Batching affects how statements are sent and executed; transactions define atomicity. If flush or commit fails, you need to know which data was accepted and how to rerun safely.

Choosing MyBatis is well grounded when the team needs active SQL control, has the ability to test and optimize queries, and accepts explicitly managing statements and mappings. The next step is learning Mapper, `SqlSession`, and `resultMap` mechanics in relation to those responsibilities.

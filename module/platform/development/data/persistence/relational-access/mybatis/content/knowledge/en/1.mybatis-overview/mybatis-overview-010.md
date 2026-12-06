# Learning Roadmap from Simple Queries to Integration and Operations

## 1. Roadmap Objectives

MyBatis helps Java applications execute SQL actively written by developers while mapping input parameters and query results back to objects. Consequently, learning MyBatis requires building three capabilities together: understanding the SQL being executed, properly managing the data access lifecycle, and observing application behavior under errors or heavy load.

This lesson belongs to the **Overview** chapter of the **MYBATIS** module. The roadmap below progresses from a single read query to Mapper, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, batching, Spring Boot integration, testing, and query optimization. Each stage produces a runnable or verifiable artifact; the criterion for advancing is observable behavior, not merely finishing reading documentation.

After completing the roadmap, you should be able to:

- Write and read SQL for a concrete business feature.
- Explain how data flows from Java parameters to SQL, and from each result row back to Java objects.
- Identify who opens, manages, and closes `SqlSession` or transactions in each runtime environment.
- Test mappings, boundary data, rollbacks, and critical concurrency scenarios.
- Use measurements to choose pagination methods, data loading strategies, caching, or batching.
- Deploy data access changes with error detection and operational recovery capabilities.

You do not need to learn every MyBatis feature before writing your first query. However, before using a feature in real functionality, understand its exact scope of effect and how to verify it.

## 2. End-to-End Problem: Order Management

Use a small order management application to connect the learning stages. The conceptual schema includes:

| Table | Sample columns | Role |
| --- | --- | --- |
| `customers` | `id`, `name`, `email` | Customer information |
| `products` | `id`, `name`, `price`, `stock` | Products, prices, and inventory |
| `orders` | `id`, `customer_id`, `status`, `total_amount`, `created_at` | General order information |
| `order_items` | `id`, `order_id`, `product_id`, `quantity`, `unit_price` | Line items in an order |

Data types, key generation, and pagination syntax must be chosen according to the database management system you use. Examples in this lesson emphasize learning sequence and data contracts; do not assume one SQL dialect works across every database.

Start with a dedicated development database and purposeful test data: customers with no orders, orders with multiple line items, out-of-stock products, accented names, nullable fields, and search queries returning no results. Such data exposes issues that a single "happy-path" record often hides.

The final product of the roadmap is an order creation and lookup feature with transactions, search queries, integration tests, and SQL observability in operations.

## 3. Preparing Foundations and Environment

### Required Knowledge

| Foundation | What you need to be able to do before going deeper |
| --- | --- |
| Java | Write classes, interfaces, basic generics; understand exceptions and `try-with-resources` |
| SQL | Write `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `JOIN`, filter predicates, and sorting |
| Relational databases | Understand primary keys, foreign keys, `NULL`, constraints, and indexes |
| JDBC | Recognize the roles of Connection, PreparedStatement, ResultSet, and commit/rollback |
| Testing | Set up input data, invoke target behavior, and assert outcomes |

You do not need mastery of JDBC down to implementing every detail, yet you must understand what MyBatis is doing on your behalf. MyBatis assists with execution and mapping; it does not decide table design, transaction semantics, or SQL efficiency.

### What to Prepare

- A Java project with a dependency management tool suited to your learning environment.
- A test database and an account with appropriate permissions for the exercises.
- Repeatable scripts to create the schema and sample data.
- Connection configuration separated from source code; never put real passwords in examples or repositories.
- A way to inspect SQL, execution time, and errors in the development environment.

Early on, you can use MyBatis directly in a small Java program. Once you grasp resource lifecycles, bring the same feature into Spring Boot to understand what the framework takes over.

## 4. Map of Learning Stages

| Stage | Core question | Practical deliverable |
| --- | --- | --- |
| 1. First query | How does a Java call become SQL? | Read customer by ID |
| 2. Parameters and writes | How do you pass data and check affected rows? | Customer CRUD |
| 3. Result mapping | How do SQL columns become Java properties? | Order details and reporting DTO |
| 4. Dynamic SQL | How do you assemble search conditions safely? | Search orders with multiple filters |
| 5. TypeHandler | How are domain types represented in the database? | Stable status code mapping |
| 6. Transactions | How do multiple operations succeed or fail together? | Create order and deduct stock |
| 7. Spring Boot | How are Mappers, services, and transactions structured? | Integrated business feature |
| 8. Testing | How do you know queries and transactions truly work? | Integration test suite |
| 9. Performance, cache, batch | Where are bottlenecks and how to improve them? | Measurement report and one verified optimization |
| 10. Operations | How do you detect, diagnose, and recover from failures? | Short operational runbook |

This is an order of priority, not isolated knowledge silos. Testing and SQL observation start in Stage 1; Stage 8 systematizes them. Caching and batching are learned after transactions because both can make reads, writes, and error detection harder to reason about.

## 5. Stage 1 — Executing a Simple Read Query

### Objective

Understand the roles of the core components:

- **SqlSessionFactory**: built from configuration and used to create `SqlSession`; typically long-lived in the application.
- **SqlSession**: represents a working session with MyBatis and provides operations to execute statements, obtain Mappers, commit, or roll back in direct usage.
- **Mapper interface**: declares data operations as Java methods.
- **Mapped statement**: defines the SQL and mapping metadata for an operation.

Regular `SqlSession` instances are not shared across threads. A Mapper obtained from a direct `SqlSession` is tied to that session's lifecycle; do not retain that Mapper for use after the session closes.

### Practice

Start with a query looking up a customer by primary key. Annotations can be used for a short query to minimize the number of moving parts observed at once:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerMapper {
    @Select("SELECT name FROM customers WHERE id = #{id}")
    String findNameById(@Param("id") long id);
}
```

Given a `SqlSessionFactory` configured with connection settings and the registered Mapper, direct usage looks like:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);
    String name = mapper.findNameById(101L);
    System.out.println(name);
}
```

The `SqlSession` types in the example belong to package `org.apache.ibatis.session`. The snippet illustrates usage lifecycle; factory setup and test data must be completed in the practice project.

`#{id}` represents a parameter bound through prepared statement mechanics. It is not SQL string concatenation. When querying a single value and no matching row is found, `null` must be handled; choosing a reference return type such as `String` represents that case.

### Completion Criteria

- Execute the query with both an existing ID and a nonexistent ID.
- Point out where SQL is declared and where the Java call executes.
- Observe parameter values and SQL statements in the learning environment.
- Verify the session closes even when an exception occurs.

## 6. Stage 2 — Parameters, CRUD, and Method Contracts

### Objective

Learn how to pass multiple parameters, use objects as inputs, and define return-value semantics clearly. From here on, each Mapper method needs a contract: what valid inputs look like, what happens when data is missing, and how many rows are expected.

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface CustomerWriteMapper {
    @Update("UPDATE customers SET email = #{email} WHERE id = #{id}")
    int updateEmail(@Param("id") long id,
                    @Param("email") String email);
}
```

The `int` value is the row count reported as affected by the driver. The service must interpret the result per the business contract and database/driver behavior; do not assume every value other than `1` carries the same meaning across all DBMSs.

### Practice

1. Insert a customer, read it back, update, and delete test data.
2. Compare passing multiple parameters with `@Param` against passing a single request object.
3. Learn how to retrieve database-generated keys for your chosen DBMS.
4. Handle constraint violations, such as duplicate email when the schema enforces unique emails.
5. When writing data via direct `SqlSession`, verify auto-commit mode and execute commit or rollback per the processing flow.

### What to Avoid

Do not use `${...}` to put user input directly into SQL conditions. `${...}` performs text substitution and can create SQL injection. Unbindable syntax elements such as sort column names must be chosen from a fixed allowlist controlled by the application.

### Completion Criteria

Be able to explain whether a write operation has been committed, what conditions cause it to fail, and how the caller recognizes missing data.

## 7. Stage 3 — Result Mapping and Designing Read Models

### Objective

Move from a single scalar value to objects with multiple properties. Understand column name mapping, aliases, and `resultMap`; only then expand to one-to-one and one-to-many relationships.

The following example is part of a Mapper XML, assuming `OrderSummary` has matching JavaBean properties:

```xml
<resultMap id="orderSummaryMap" type="com.example.order.OrderSummary">
    <id property="id" column="order_id"/>
    <result property="customerName" column="customer_name"/>
    <result property="totalAmount" column="total_amount"/>
</resultMap>

<select id="findSummaryById" resultMap="orderSummaryMap">
    SELECT o.id AS order_id,
           c.name AS customer_name,
           o.total_amount
    FROM orders o
    JOIN customers c ON c.id = o.customer_id
    WHERE o.id = #{id}
</select>
```

Place these elements inside `<mapper>` with a namespace matching the fully qualified name of the Mapper interface. Declare the matching `findSummaryById` method and annotate its input parameter with `@Param("id")`. Do not simultaneously redeclare that same statement using SQL annotations.

### Practice

- Create a DTO serving an order list screen containing only the columns needed for display.
- Map monetary amounts using an appropriate type like `BigDecimal`, taking column precision and scale into account.
- Test `NULL` fields, column names differing from property names, and colliding column names in JOINs.
- Load an order with multiple line items via collection mapping; specify identifier keys for parent and child objects.
- Compare JOIN loading against nested-query loading while counting executed SQL statements.

### Completion Criteria

Be able to read a `resultMap` and explain which column feeds each property. Ensure no unintended duplicate parent objects, no dropped child rows, and no extra hidden queries you are unaware of.

In particular, paginating directly over rows after a one-to-many JOIN can slice across a single parent object's data. Design pagination around orders—for instance, selecting the page of order IDs first and then loading details for that set of IDs.

## 8. Stage 4 — Dynamic SQL and Paginated Search

### Objective

Build a query with optional filters while maintaining control over SQL structure. Elements to learn include `if`, `choose`, `where`, `set`, `trim`, and `foreach`.

Example snippet from a Mapper XML searching order IDs:

```xml
<select id="searchIds" resultType="long">
    SELECT id
    FROM orders
    <where>
        <if test="customerId != null">
            customer_id = #{customerId}
        </if>
        <if test="status != null and status != ''">
            AND status = #{status}
        </if>
    </where>
    ORDER BY created_at DESC, id DESC
</select>
```

The example omits pagination because row-limiting syntax depends on the database. When adding it, bound page size and use deterministic ordering; the primary key in `ORDER BY` breaks ties among rows sharing the same creation timestamp.

### Practice

1. Search orders by customer, status, time range, and list of IDs.
2. Explicitly define the semantics of an absent filter: omit filter, match `NULL`, or reject the request.
3. For an empty list used with `IN`, explicitly specify returning empty results or omitting the condition; do not accidentally broaden the query into reading all data.
4. For dynamic updates, handle the case where no fields need updating to avoid invalid SQL.
5. Select sort fields via an allowlist; never accept raw SQL fragments from clients.
6. Test both the data query and the count query if the UI requires total record counts.

### Completion Criteria

Representative test data covers filter combinations. No stray `WHERE` or `SET` keywords, no empty `IN ()`, and no path for arbitrary input to become SQL syntax.

## 9. Stage 5 — TypeHandler and Data Representation Contracts

### Objective

Understand `TypeHandler` as the bridge converting values between Java types and JDBC types. Use it when storage contracts are not cleanly handled by built-in mappings.

For instance, a Java enum may contain `NEW`, `PAID`, and `CANCELLED`, while the database stores stable codes `N`, `P`, and `C`. A `TypeHandler` can convert bidirectionally using an explicit lookup table. Before writing a custom handler, inspect built-in handlers and the project's configuration.

### Practice

- Build status code mapping with symmetrical write and read paths.
- Define handling for `NULL` and unknown codes in the database.
- Register the handler at the right scope, avoiding unintentionally changing every property sharing the same Java type.
- Test writing then reading back, and test reading intentionally prepared invalid data.

Do not use enum ordinals as a long-term storage contract if constant order may change. For timestamps, align time-zone semantics across column types and Java types; a `TypeHandler` does not resolve all temporal semantic mismatches on its own.

### Completion Criteria

Be able to describe accurately what a business value is stored as and what it reads back as, including unexpected data cases.

## 10. Stage 6 — Transactions and Business Consistency

### Objective

Group multiple SQL statements into a single business unit. Order creation must remain consistent across order info, line items, and inventory.

A typical processing flow:

1. Validate the request and compute data to store.
2. Deduct inventory using a statement conditioned on sufficient stock.
3. Check the updated row count for each product.
4. Insert the order and its line items.
5. Commit when all operations succeed; roll back when a mandatory step fails.

Example conditional stock deduction:

```sql
UPDATE products
SET stock = stock - #{quantity}
WHERE id = #{productId}
  AND stock >= #{quantity}
```

`quantity` must be validated as positive before calling the Mapper. If zero rows are updated, the service must handle nonexistent products or insufficient stock per the business contract. When creating a multi-product order, failing on one product must roll back earlier updates within the same transaction.

### Practice

- Create an order successfully and verify data across all involved tables.
- Intentionally fail the line-item write step after updating stock; verify data reverts to pre-transaction state.
- Send two concurrent requests for a product with only one unit remaining.
- Study isolation levels, locks, deadlocks, and timeouts in the database in use.
- For operations that may be resubmitted, design duplicate prevention before applying retries.

MyBatis does not pick the right business transaction boundary for you. A check-then-write sequence can still suffer race conditions without proper concurrency design. Retries can also create duplicate orders if operations lack idempotency or guarding business keys.

### Completion Criteria

Prove both commit and rollback via actual database state. Have a concurrency test or experiment demonstrating the rule against overselling stock.

## 11. Stage 7 — Spring Boot Integration and Application Structure

### Objective

After understanding direct usage, integrate MyBatis into Spring Boot to manage `DataSource`, Mappers, and transactions through Spring and MyBatis-Spring mechanics.

Responsibility structure should be clear:

| Component | Responsibility |
| --- | --- |
| Controller or request handler | Accept input, transform data, return responses |
| Service | Enforce business rules and define transaction boundaries |
| Mapper | Describe SQL operations and parameter/result contracts |
| Database | Execute SQL, constraints, and concurrency control |

### Practice

- Pick compatible versions of Java, Spring Boot, and integration libraries for the practice project.
- Configure `DataSource`, XML locations, and Mapper scanning explicitly.
- Inject Spring-managed Mappers into services.
- Place `@Transactional` on appropriate business boundaries and verify conditions so the transaction proxy actually takes effect.
- Verify rollback rules for the exception types the feature throws; do not assume all exceptions share identical rollback behavior.

When using Mappers managed by MyBatis-Spring, session lifecycle and transactions are coordinated by the integration layer. Do not manually call commit, rollback, or close on managed sessions as when using `SqlSession` directly.

Distinguish regular `SqlSession` from `SqlSessionTemplate` in Spring environments. The warning against sharing a direct `SqlSession` across threads does not mean creating a new Mapper for every service call in a Spring application.

### Completion Criteria

Be able to trace a request from the intake layer to SQL and explain why all Mappers in order creation join the right transaction. Triggering a mid-flow error still rolls back as in the previous stage.

## 12. Stage 8 — Systematic Data Access Testing

### Objective

Verify SQL, mappings, and transactions against a database capable of executing those statements. Mocking Mappers suits some service logic tests, yet does not prove SQL or `resultMap` correctness.

Prefer a test environment close to the target DBMS. A different embedded database engine can miss differences in syntax, data types, locking, string collation, or isolation.

### Minimum Test Matrix

| Category | Representative scenario | What to verify |
| --- | --- | --- |
| Single query | With and without matching data | Correct object or empty result per contract |
| Parameters | `NULL`, accented strings, special characters | Bound properly without turning input into SQL syntax |
| Mapping | Multi-row JOIN, colliding column names | No dropped or unintended duplicate objects |
| Dynamic SQL | Missing filters, multiple filters, empty list | Valid SQL and accurate data scope |
| Writes | Foreign key or unique constraint violated | Error handled and data remains consistent |
| Transactions | Error after first write step | All mandatory changes rolled back |
| Concurrency | Two requests contending for same stock | Business rule holds |
| TypeHandler | Valid values, `NULL`, unknown code | Conversion contract honored |

Test data must be independent, repeatable, and order-insensitive. For transactions, tests that always run inside a transaction that rolls back at the end can hide commit behavior, deferred constraints, or errors at real boundaries. Include cases checking state after the business transaction has ended.

### Completion Criteria

An intentional bug in SQL, mapping, or transaction boundaries causes the corresponding test to fail. The test suite does not merely assert "no exception thrown" but checks actual values and data state.

## 13. Stage 9 — Measuring Performance, Understanding Caching, and Practicing Batching

### Step 1: Measure Before Changing

Prepare a dataset that reflects the feature: order count, line items per order, and filter selectivity. Record SQL count per request, rows returned, execution time, and total request latency.

If a screen showing 50 orders triggers 50 extra queries to fetch customers or line items, analyze the N+1 risk. If there is only one SQL query yet it scans massive amounts of data, reducing SQL count will not fix the bottleneck.

Use the database's execution plan to inspect access paths and indexes. Do not blindly add indexes to every filter column; indexes increase write overhead and must be evaluated against actual queries.

### Step 2: Cache After Understanding Scope

Distinguish clearly:

- **Local cache** tied to `SqlSession`, with scope and clearing rules driven by configuration and executed operations.
- **Second-level cache** configured per namespace, requiring attention to how Mappers share caches and invalidate data.
- **Business-level caching outside MyBatis** is a separate design with its own consistency contract.

Practice running repeated queries within the same session, across new sessions, after an update, and after an update from another write path. Observe the SQL actually sent to the database. Do not assume data is always fresh just because an update in one Mapper invalidated that namespace's own cache.

Enable caching only after defining which data may be stale, for how long, and how all related write paths are handled. For inventory decisions inside a transaction, rely on appropriate database consistency mechanisms.

### Step 3: Batching for Multi-Record Workloads

Practice importing a batch of products using batching with a bounded chunk size. Distinguish:

- Submitting multiple operations through the batch executor.
- Flushing to execute accumulated statements.
- Committing to finalize the transaction.

Flushing does not equal committing. With batching, errors may surface at flush or commit time rather than immediately on the initial Mapper call. Row counts and generated keys must also be verified according to the driver and configuration, rather than interpreted identically to single-row updates.

If committing per chunk, earlier chunks may already persist when a later chunk fails. If using one transaction for the entire dataset, lock scope and rollback cost can grow. Choose based on the data-import contract while designing rerun handling.

### Completion Criteria

Have a before/after report for at least one improvement, along with verification that business results remain unchanged. Be able to explain why caching or batching was chosen or rejected for the feature being built.

## 14. Stage 10 — Operational Readiness and Safe Changes

### Objective

Turn a feature running in a learning environment into one that can be monitored and diagnosed. A query working fine on a few records can still hit timeouts, lock waits, or connection exhaustion under higher load.

### Practice

- Monitor request latency, error counts, slow queries, and connection pool status.
- Distinguish connection acquisition timeouts, statement timeouts, and lock-wait errors from environment telemetry.
- Attach trace identifiers to correlate business requests with data access errors.
- Choose appropriate log levels and mask sensitive data in parameters; avoid logging full customer details in production.
- Manage schema changes via the project's migration process; check compatibility between application code and schema during rollout.
- Simulate an incident in a test environment: connection failure, slow query, or deadlock; document observable symptoms and remediation steps.

For changes affecting large data volumes, test on representative data beforehand and prepare an appropriate recovery plan. Business transaction rollback, application version rollback, and data restoration are distinct operations and should be documented separately in operational guides.

### Completion Criteria

Another person can use your guide to identify which layer failed, locate the relevant SQL, and inspect data after an incident without guessing transaction mechanics.

## 15. Organizing Learning Around Deliverables

Instead of assigning the same fixed day count to everyone, divide into four handover milestones. Each milestone has concrete outputs:

| Milestone | Scope | Completion evidence |
| --- | --- | --- |
| A. Basic access | Stages 1–3 | CRUD and order DTOs accurate against sample data |
| B. Consistent business logic | Stages 4–6 | Dynamic search, TypeHandler, and order creation with rollback |
| C. Verified integration | Stages 7–8 | Spring Boot service and meaningful pass/fail integration tests |
| D. Operationally ready | Stages 9–10 | Performance metrics, cache/batch decisions, and troubleshooting guide |

For each practice exercise, keep a brief note covering: requirement, expected SQL, boundary data, observed results, and open questions. When errors occur, shrink the reproduction case rather than changing multiple settings at once.

Even if your project context requires Spring Boot from day one, still complete one small exercise using `SqlSession` directly to understand resource lifecycles. Then return to the project's integration setup and identify which parts the framework manages.

## 16. Common Learning Pitfalls

| Symptom | Consequence | Adjustment |
| --- | --- | --- |
| Only reading configuration without running SQL | Hard to connect errors to real behavior | Start with one query and observe parameters |
| Testing only always-valid data | Misses `NULL`, constraints, empty lists | Prepare boundary data from the start |
| Learning XML as isolated syntax snippets | Dynamic SQL runs yet data scope is wrong | Write filter contracts and test key combinations |
| Enabling cache immediately when slow | Hard to separate performance from stale data | Measure SQL and execution plans first |
| Only mocking Mappers | Fails to catch broken SQL or mappings | Add database-backed tests |
| Adding transactions without testing mid-flow errors | Assumed rollback works yet data still drifts | Intentionally trigger failures after the first write |
| Tuning batch solely for speed | Partial failures and unclear reruns | Define commit boundaries and recovery mechanisms |

## 17. Self-Assessment Before Completing the Roadmap

You should be able to answer these questions using your own practice project:

1. Which SQL is linked to a given Mapper method, and which parameters bind to each slot?
2. When a query yields no results, what does the caller receive and how does it handle it?
3. Why can a one-to-many JOIN affect both mapping and pagination?
4. For each absent filter or empty list, what does the query mean?
5. Who manages `SqlSession` and transactions in a direct Java program, and in Spring Boot?
6. What happens if inserting the order succeeds yet inserting one line item fails?
7. How are two concurrent requests buying the last remaining product unit arbitrated?
8. How many SQL statements does one request generate, and are there signs of N+1?
9. After an update via another write path, where could caches still return stale data?
10. When does a batch fail, which portion of data might already be committed, and would rerunning create duplicates?
11. Which measurements prove an optimization improved the feature?
12. When a slow query occurs in production, which signal starts the investigation?

When you can answer with code, tests, database state, and measurements, you have the foundation to dive deep into every MyBatis topic. The next lesson should start with a small query producing clearly observable output, then grow step by step along the roadmap milestones.

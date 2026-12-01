# Scope of SQL and Its Relationship with Data Design, Performance, and Operations

SQL (Structured Query Language) is a language for working with structured data, especially common in relational database management systems (RDBMS). A SQL statement can query data, yet SQL's scope goes much further: defining logical storage structures, constraining data validity, modifying data, managing permissions, and coordinating transactions.

In a real system, **data design, SQL statements, performance, and operations are interconnected decisions**. A well-designed table queried poorly can return incomplete or slow results; a query that is fast in a test environment can still cause prolonged locking under concurrency; an index optimized for reads can increase write costs, storage usage, and maintenance time.

This document explains the scope of SQL, how SQL expresses data models, its impact on performance, and operational responsibilities from an application developer's perspective.

## 1. Distinguishing SQL, a Database, and a Database Management System

Three related yet distinct concepts:

| Concept | Role | Examples |
| --- | --- | --- |
| **Database** | An organized and managed collection of data | Customer, order, and product data |
| **Database Management System (DBMS/RDBMS)** | Software that stores data, processes queries, and manages transactions, access control, and recovery | PostgreSQL, MySQL, SQL Server, Oracle Database |
| **SQL** | A language for describing operations and requests to a DBMS | CREATE TABLE, SELECT, UPDATE, COMMIT |

SQL is **declarative**: the author describes what data to retrieve or change and which conditions must hold; the DBMS decides the concrete execution plan, such as scanning tables, using indexes, or choosing join order. Therefore, **a logically correct SQL statement does not automatically guarantee efficient execution**.

SQL has a shared standard, yet DBMS products have their own *dialects* and capabilities. For instance, declaring auto-incrementing columns, pagination, date/time functions, JSON types, indexes, or concurrency handling can differ. The practical examples below use **PostgreSQL**; when moving to another DBMS, verify that system's syntax and behavior.

SQL also appears in data analytics systems and data warehouses. However, each system has different storage, transaction, and optimization characteristics; you cannot blindly apply assumptions from a transactional RDBMS to every tool that accepts SQL syntax.

## 2. What Work Does SQL Actually Cover?

Command categories commonly used to guide learning:

| Category | Purpose | Common Commands | Question Being Solved |
| --- | --- | --- | --- |
| **DDL — Data Definition Language** | Define and modify data objects | CREATE, ALTER, DROP | What structure, keys, and constraints does the data have? |
| **DML — Data Manipulation Language** | Insert, update, delete data | INSERT, UPDATE, DELETE, MERGE | How does data state change? |
| **DQL — Data Query Language** | Read and combine data | SELECT, JOIN, GROUP BY, HAVING, ORDER BY | Which records and calculations should be returned? |
| **DCL — Data Control Language** | Grant or revoke privileges | GRANT, REVOKE | Who is allowed to do what? |
| **TCL — Transaction Control Language** | Define transaction boundaries | BEGIN/START TRANSACTION, COMMIT, ROLLBACK, SAVEPOINT | Are multiple operations confirmed or canceled together? |

**Terminology note:** DQL is a pedagogical classification; some references group SELECT under DML. Grouping labels matter less than understanding the effect and transactional behavior of each command. Not every DBMS supports every command or identical syntax.

Beyond basic commands, SQL also supports aggregate queries, subqueries, CTEs (WITH), window functions, views, data constraints, and procedural constructs or triggers depending on the DBMS. Each tool should be used with a clear purpose:

- **Queries** express what data to read and how to combine, filter, group, and sort it.
- **Schemas and constraints** express the portion of data rules that the DBMS can enforce.
- **Transactions** group multiple changes into a single consistent unit.
- **Privileges and administrative objects** restrict access and organize how data is consumed.

SQL does not replace gathering business requirements, designing application architecture, server administration, backups, monitoring, or defining security policy. It is a key interface for realizing those decisions inside the DBMS.

## 3. From Business Requirements to Data Design

Before writing SELECT or CREATE TABLE, answer: which entities does the system manage, how do they relate, what data is mandatory, what data can change, and which invariants must always hold?

One way to layer design:

1. **Conceptual model:** identify customers, orders, products; one customer has many orders; each order has many order items.
2. **Logical model:** specify tables, columns, data types, primary keys, foreign keys, uniqueness, optionality, and data dependencies.
3. **Physical model:** decide indexes, partitioning, storage organization, and deployment characteristics suited to the DBMS's actual workload.

~~~mermaid
flowchart TD
    A["Business requirements and data rules"] --> B["Conceptual and logical models"]
    B --> C["SQL schema: tables, keys, constraints"]
    C --> D["Read/write SQL queries and transactions"]
    D --> E["Execution plans, indexes, locks, I/O"]
    E --> F["Monitoring, backups, migrations, security"]
    F -->|"Metrics and requirement changes"| B
~~~

### 3.1. Keys and Constraints Are Not Just for Diagrams

- **PRIMARY KEY:** identifies each record; primary key columns do not accept NULL.
- **FOREIGN KEY:** maintains referential integrity across tables, preventing references to nonexistent records per declared rules.
- **NOT NULL:** disallows missing values in a mandatory column.
- **UNIQUE:** prevents duplicates according to the DBMS's comparison semantics; NULL handling and case sensitivity must be verified on the specific system.
- **CHECK:** requires a validation expression to hold, such as quantity greater than 0. In PostgreSQL, a CHECK expression violates the constraint only when it evaluates to FALSE; an UNKNOWN result due to NULL is not rejected by CHECK, so combine it with NOT NULL when a value is required.

Constraints inside the database are especially valuable when multiple services, import jobs, or scripts write data concurrently: every writer is bound by the same rule. Application-side validation is still needed for clear user feedback and complex workflows, yet it cannot replace core constraints at the storage layer.

### 3.2. Normalization and Denormalization Are Decisions with Costs

**Normalization** reduces duplicate data and anomalies during inserts, updates, and deletes. For instance, customer information should be managed in the customers table rather than copying the customer's current name and email into every order row without a business reason.

However, certain data must be stored as a **historical snapshot**. A product's current price may change, yet the unit price at the time of ordering usually must stay fixed so past order totals recalculate accurately. Storing unit price on order lines is an intentional business decision, not merely a duplication bug.

Denormalization, summary tables, or derived data can accelerate reads in some scenarios, at the cost of handling data synchronization, updates, consistency checks, and recovery. Introduce them only after identifying query patterns and having appropriate workload metrics.

## 4. End-to-End Example: An Order Management System

Suppose we need to manage customers, products, orders, and order items. Minimum requirements:

- A customer can have many orders.
- An order can contain many products, with one line per product in the same order.
- Ordered quantity must be positive; unit price at order time must be non-negative.
- The system can retrieve order history even if current selling prices change.
- The example tracks available quantity at the single-product level, without yet covering multiple warehouses, inventory reservations, or returns.

Reference PostgreSQL schema:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0),
    available_quantity INTEGER NOT NULL DEFAULT 0
        CHECK (available_quantity >= 0)
);

CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'PAID', 'CANCELED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
~~~

Design decisions to recognize:

| Decision | Rationale and Consequences |
| --- | --- |
| Separate orders and order_items | An order has many items; no need to add columns like product_1, product_2... |
| order_items has composite key (order_id, product_id) | Prevents the same product from appearing on two lines in one order per the assumed requirement; if multiple lines per product are needed, the model must change |
| order_items.unit_price | Preserves price at transaction time, independent of products.current_price |
| NUMERIC(12, 2) for money | Avoids binary representation errors of floating-point types; rounding, tax, and currency rules still must be defined |
| TIMESTAMPTZ for instants | Stores an absolute point in time; formatted in business time zones at application boundaries |
| CHECK, NOT NULL, and FOREIGN KEY | Pushes simple invariants down to the data layer |
| No cascading delete declared on orders | Does not automatically erase transaction history when related data is deleted; retention/deletion rules must be designed explicitly |

The schema does not solve every rule. For example, CHECK on status only restricts the set of allowed values; it does not forbid transitioning directly from CANCELED to PAID. State-transition rules must be enforced by business workflows and appropriate transactions. Email uniqueness also depends on whether comparisons are case-sensitive or case-insensitive; if case-insensitive, add a normalization policy or matching comparison mechanism.

## 5. From Table Structure to Queries

Requirement: **retrieve a customer's 20 most recent orders, along with each order's total amount**. PostgreSQL query:

~~~sql
WITH recent_orders AS (
    SELECT id, created_at
    FROM orders
    WHERE customer_id = :customer_id
    ORDER BY created_at DESC, id DESC
    LIMIT 20
)
SELECT
    ro.id,
    ro.created_at,
    COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total_amount
FROM recent_orders AS ro
LEFT JOIN order_items AS oi ON oi.order_id = ro.id
GROUP BY ro.id, ro.created_at
ORDER BY ro.created_at DESC, ro.id DESC;
~~~

Here **:customer_id** is a named parameter notation at the application or data-access library layer; statements sent directly to PostgreSQL must use the parameter syntax actually supported by the driver/tool. Pass values via *parameter binding*, never by concatenating user input strings into SQL.

Breakdown of the parts:

1. The CTE identifies the 20 newest orders for the right customer before computing totals, avoiding aggregating the entire history just to display one short page.
2. ORDER BY includes id so results stay deterministic when multiple orders share the same created_at.
3. LEFT JOIN preserves even orders without line items; SUM totals quantity × unit_price, and COALESCE turns NULL results into 0.
4. GROUP BY aggregates line items by order; the final ORDER BY defines return order. Never assume ordering inside a CTE automatically determines the outermost result's order.

An application can write syntactically valid SQL that violates requirements when a JOIN multiplies rows, forgets a customer filter, uses current price instead of locked-in price, or places LIMIT before/after grouping contrary to intent. **Verifying result correctness is a separate step from measuring speed**.

## 6. How Does SQL Connect Directly to Performance?

### 6.1. Execution Cost Depends on Data and the DBMS Plan

When receiving a query, the DBMS parses syntax, resolves names and types, optimizes a plan, and executes it. A plan may involve sequential scans, index scans, sorts, hashes, nested-loop joins, or aggregations. The optimizer uses data statistics to estimate row counts and costs.

Performance depends simultaneously on:

- **Row count and data distribution:** small tables or low-selectivity filters may favor a full table scan.
- **Access patterns:** which columns are filtered, which keys are joined, how many rows are fetched, and whether sorting/grouping is needed.
- **Indexes:** structures supporting lookups, JOINs, and sorts; not every index helps every query.
- **Timing and concurrency:** locks, long-running transactions, and many concurrent queries can slow down the system even when an isolated query is fast.
- **Infrastructure and memory:** CPU, buffer cache, I/O, disk space, network connections, and DBMS configuration.

For the order history query above, a suitable index might be:

~~~sql
CREATE INDEX idx_orders_customer_created_id
ON orders (customer_id, created_at DESC, id DESC);
~~~

The column order starts with customer_id to serve the equality filter, followed by created_at and id to match the sort for newest orders. The primary key of order_items is (order_id, product_id), which in PostgreSQL automatically creates an index prefixed by order_id, assisting the JOIN on order_id. Conversely, **a foreign key in PostgreSQL does not automatically create an index on the referencing child column**; add secondary indexes only when queries and write/delete workloads genuinely benefit.

Indexes are not free: they consume storage, add write and maintenance overhead, and can degrade when data changes rapidly. There is no rule like "one index per column" or "add an index for every slow query".

### 6.2. Writing Index-Friendly Predicates

Suppose you need to filter orders in November 2026 according to a business-defined time zone. When possible, prefer half-open range conditions on the timestamp column:

~~~sql
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
~~~

Compared to applying a function to every column value, such as DATE(created_at) = ..., range filtering usually leverages a B-tree index on created_at much more easily. Expressions on columns may require dedicated expression indexes; DATE on TIMESTAMPTZ is also affected by the session time zone. Additionally, an index on (customer_id, created_at) can only exploit the created_at portion effectively depending on the condition on customer_id and the actual plan.

Other common traps include SELECT * when only a few columns are needed, overly deep OFFSET pagination, N+1 queries when applications fetch child records one by one, wrong JOIN conditions, or missing output limits. For long lists, keyset pagination is often worth considering when stable sort criteria exist.

### 6.3. Measure the Plan, Do Not Guess

In PostgreSQL:

~~~sql
EXPLAIN
SELECT id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

EXPLAIN shows the estimated plan. **EXPLAIN (ANALYZE, BUFFERS)** actually executes the query and reports real timing and execution metrics (such as buffers accessed); run it only in safe environments and conditions, and be especially careful with write statements because ANALYZE executes data changes.

When reading a plan, compare **estimated rows vs. actual rows**, time-consuming steps, table/index scans, loop counts, sort operations, volume of data read, and lock waits. Numbers also shift with table size, data distribution, cache state, query parameters, and concurrency. Optimize based on real conditions, then measure again.

## 7. Transactions and Concurrency: The Bridge Between Accurate Data and a Reliable System

A business request often spans multiple SQL statements. For example, placing an order needs to check available stock, deduct inventory, create the order, and insert order items. If deducting stock succeeds while creating the order fails without a transaction, the data becomes inconsistent.

The **ACID** properties describe transaction goals:

| Property | Practical Meaning |
| --- | --- |
| Atomicity | Changes in a transaction are confirmed together or rolled back together |
| Consistency | A transaction moves the database from one valid state to another valid state according to declared constraints and executed logic |
| Isolation | Defines the degree to which concurrent transactions can observe/affect one another |
| Durability | `COMMIT`ted changes are protected according to the DBMS's durability mechanisms and infrastructure configuration |

### 7.1. Example: Preventing Overselling Available Inventory

An unsafe approach is letting two requests both SELECT available stock, both see 1 remaining, and each compute and write back a new value. Two reads do not guarantee the data still holds at UPDATE time.

With a single inventory row on products, you can use a conditional UPDATE:

~~~sql
BEGIN;

UPDATE products
SET available_quantity = available_quantity - :quantity
WHERE id = :product_id
  AND available_quantity >= :quantity
RETURNING id, available_quantity;

-- Application checks returned row count.
-- 0 rows: ROLLBACK and report insufficient stock or missing product.
-- 1 row: proceed to create the order in the same transaction.

INSERT INTO orders (customer_id)
VALUES (:customer_id)
RETURNING id;

-- Application retrieves the newly created id, then inserts the corresponding line item.
INSERT INTO order_items (order_id, product_id, quantity, unit_price)
VALUES (:new_order_id, :product_id, :quantity, :trusted_unit_price);

COMMIT;
~~~

This is an **illustrative command sequence orchestrated by an application**, not a standalone SQL script that can run as-is: named parameters and row-count branching must be handled by the driver/application. COMMIT only if all steps succeed; if any step fails, ROLLBACK. Unit price must come from a trusted source and the system's pricing policy, never accepted blindly from the client.

The conditional UPDATE resolves contention directly on the updated record. However, the example does not yet handle multi-item orders, multiple warehouses, reservations, cancellations, external payments, or duplicate request retries; each problem requires additional rules and design.

### 7.2. Isolation, Locks, and Transaction Duration

Common isolation levels include READ COMMITTED, REPEATABLE READ, and SERIALIZABLE. Exact guarantees and implementations vary across DBMSs. Higher isolation levels can reduce certain anomalies yet also increase contention or force the application to retry transactions.

Points to remember:

- **Locks and contention:** updates to the same record may have to wait; multiple transactions acquiring locks in opposite orders can cause deadlocks.
- **Long transactions:** hold locks, resources, or data versions open longer, impacting other queries and maintenance work.
- **Retries:** the DBMS may require retrying after a deadlock or serialization conflict; retry logic must be safe when executed multiple times.
- **Side effects outside the DB:** sending emails or calling payment gateways is not automatically undone on SQL ROLLBACK. Design idempotency or reliable coordination patterns like the outbox pattern when the problem requires it.

Therefore, performance is not only optimizing SELECT; you must also control transaction length, update ordering, isolation levels, connections, and write paths.

## 8. SQL and Database Operations

A schema and query suite only deliver lasting value when they can be deployed, monitored, secured, evolved, and recovered. Operations connect directly to SQL because SQL generates the read/write workload and alters database structures.

### 8.1. Safe Schema Changes

Once a system holds data and serves users, ALTER TABLE or CREATE INDEX may require locks, data scans, extra I/O, and affect live queries. The impact depends on the DBMS, version, table size, and type of change.

For example, suppose a mandatory field must be added to orders. An **expand → migrate → contract** rollout typically consists of:

1. **Expand:** add the new field or structure in a state compatible with the currently running application version.
2. **Migrate:** deploy application code that reads/writes appropriately, backfill or migrate old data in controlled batches, and verify state before tightening constraints.
3. **Contract:** once all application versions use the new structure, enforce final constraints and remove old structures if safe.

Migrations should be version-controlled, tested beforehand on representative data volumes, and paired with error-handling plans. Some DBMSs offer reduced-lock index creation; PostgreSQL provides CREATE INDEX CONCURRENTLY, though it has its own operational restrictions, including not running inside a standard transaction block.

Never assume that an **application ROLLBACK** can always undo every DDL operation identically across every DBMS. When schemas evolve, clearly establish recovery procedures or forward-fix migrations.

### 8.2. Security and Access Control

Database permissions should follow the **least privilege** principle:

- Application accounts receive read/write access only on the objects they need; migration accounts may need separate DDL privileges.
- Use parameters for input values to defend against SQL injection; never concatenate user input directly into WHERE conditions, ORDER BY clauses, or table names. Dynamic identifiers typically require explicit allowlists and cannot be treated as ordinary bind values.
- Never log passwords, access tokens, or sensitive data in query logs; protect network connections, configuration secrets, and backups.
- Design deletion and data retention policies aligned with business purposes and legal requirements, including backups and analytical replicas.

Commands like GRANT/REVOKE modify privileges inside the DBMS, yet SQL commands alone are not enough: account management, authentication, network security, encryption, auditing, and provisioning/revocation workflows also matter.

### 8.3. Observability and Incident Response

Metrics to track over time:

| Symptom | What to Inspect | Connection to Design or SQL |
| --- | --- | --- |
| Rising query latency, degraded p95/p99 | Sample queries, EXPLAIN, row counts, statistics, CPU/I/O load | Poor JOINs, missing or excessive indexes, data growth |
| Long transaction waits, deadlocks | Transaction duration, lock-holding queries, update ordering | Overly broad write scope or inconsistent update order |
| Connection exhaustion | Application pool, open connections, slow queries, abandoned transactions | Requests holding connections too long or misconfigured pool |
| Rapid storage growth | Table/index sizes, historical data, retention policies | Table bloat, redundant indexes, unarchived/unpurged records |
| Read/write degradation over time | Optimizer statistics, maintenance tasks, I/O and memory | Statistics need updating, maintenance, or query/schema tuning |
| Recovery fails to meet targets | Backups, restore drills, transaction logs | Missing or broken backup/restore strategy |

In PostgreSQL, maintenance and statistics involve VACUUM/ANALYZE and their automated counterparts; other management systems use different tools. Measure on the specific system rather than treating a maintenance command as a universal cure for every slow query.

### 8.4. Backups, Recovery, and Availability

**Backups** provide the ability to recover data; **restore** is the process of bringing data back into an operational state. Policies must define:

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time.
- **RTO (Recovery Time Objective):** maximum acceptable duration to restore service.
- How backups are verified, restore drills are practiced, and, when needed, point-in-time recovery (PITR) is performed.

Replication and failover improve availability, yet **a synchronous replica does not replace backups**: accidental deletes or logic bugs replicate too. Recoverability is only proven once a restore has been tested and the recovered data verified usable.

## 9. Viewing One Requirement Through All Four Perspectives

Suppose a product requirement states: "A customer's order history page must load fast, show accurate amounts, and cause no downtime during new releases."

| Perspective | Question to Answer | Sample Decision |
| --- | --- | --- |
| **Data design** | How many rows per order? Where is historical price stored? | Separate orders/order_items; store locked-in unit_price |
| **SQL and correctness** | Which lines are summed? Are empty orders shown? Is ordering stable? | LEFT JOIN, SUM, GROUP BY; ORDER BY created_at and id |
| **Performance** | Will filtering by customer stay fast when tables grow? | Fetch 20 orders first; consider index (customer_id, created_at, id); measure EXPLAIN |
| **Operations** | As data grows or columns are added, how do we deploy and monitor? | Backward-compatible migrations, monitor latency/locks/I/O, backup and restore tests |

Changing only one layer can expose issues in another. For instance, adding indexes to speed up order history can slow down order creation under heavy write load. Adding summary tables speeds up reporting pages yet introduces synchronization responsibilities and reconciling stale data. Thus, solutions must be evaluated on **correctness, real workload, and operability**, not just SQL brevity.

## 10. Practical Workflow When Building Features Using SQL

1. **Write down business rules clearly:** entities, relationships, invalid cases, historical semantics, concurrency level, and latency expectations.
2. **Design the logical model:** tables, keys, data types, nullability, constraints; distinguish source data from derived data.
3. **Write and test SQL on edge cases:** zero rows, many rows, NULL values, duplicate records, identical timestamps, paginated results.
4. **Set transaction boundaries:** which operations must succeed atomically, how write conflicts are handled, when retries/idempotency are needed.
5. **Measure on representative data and load:** inspect plans, statistics, timings, and concurrency; create indexes based on real access paths.
6. **Prepare operations:** versioned migrations, permissions, connection limits, monitoring, alerts, backups, and restore drills.
7. **Monitor after release:** compare against baseline numbers, verify correctness, and adjust as data/access patterns evolve.

### Misconceptions to Avoid

| Misconception | What to Understand |
| --- | --- |
| "Knowing SELECT means knowing all of SQL" | SQL also manages structures, constraints, transactions, and privileges |
| "A normalized model guarantees fast queries" | Normalization protects logical consistency; speed also depends on queries, indexes, and load |
| "Indexing every column is always better" | Indexes incur write/storage costs and must match access patterns |
| "COMMITting multiple statements eliminates race conditions" | You must still choose atomic operations, isolation levels, and proper conflict handling |
| "A query fast on a few hundred rows will be fast in production" | Data volume, distribution, and concurrent users can change both plans and execution times |
| "Having a replica means backups are unnecessary" | Replicas also replicate errors and accidental deletes; verified backups and restores are essential |
| "Adding a column or index has zero service impact" | DDL can take locks, consume heavy resources, or require coordinating multiple app versions |

## 11. Scenario-Based Thinking Exercises

**Scenario A — Changing selling prices:** A product costs 120,000 today; last week a customer ordered it at 100,000. A revenue report takes the price from products.current_price and multiplies by quantity. Where is the report wrong? Identify which data column is the right source for historical revenue, and what issues arise if the system introduces discounts, taxes, or multiple currencies.

**Scenario B — Slow history query:** The orders table grows from 1,000 to 20 million rows. A screen needs the 20 newest orders by customer_id, yet the application loads all orders before sorting. Describe how to fix the SQL query, how to choose a candidate index, what measurement data to gather, and possible effects on INSERT operations.

**Scenario C — Two simultaneous order requests:** Only one unit remains in stock. Two transactions both check and then update inventory. Explain why separating SELECT and UPDATE without concurrency coordination can fail; propose a conditional UPDATE or an equivalent locking/transactional mechanism, and state how to handle updating zero rows.

**Scenario D — Rolling out a schema change:** The orders table has millions of rows and the current application is live. Plan how to add a new mandatory field while still supporting the old application version during the transition window. Identify the data migration step, when to tighten the constraint, monitoring metrics, and a recovery plan if rollout fails.

These scenarios demonstrate that SQL's scope does not stop at individual statements: SQL practitioners need to understand **the data model their statements operate on, the plan the DBMS executes, and the operational conditions needed to keep data accurate, fast enough to access, and recoverable**.

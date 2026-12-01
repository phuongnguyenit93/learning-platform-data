# Impact of Data Types, Expressions, and Index Usability

In transactional databases, an index can help a query locate matching rows faster and reduce the amount of data scanned. However, whether an index can be created and whether the DBMS actually uses it depend on data types, comparison operators, expressions in the WHERE clause, index column order, collation, and the execution plan.

These factors directly affect concurrency control. When an UPDATE, DELETE, or locking read must scan many rows or a wide index range, it can hold more locks and make other transactions wait. With range-protection mechanisms such as InnoDB next-key locks, SQL Server key-range locks, or PostgreSQL SSI predicate locks, the access path also affects the scope of data protected or tracked.

Therefore, optimizing queries for concurrency is not solely about reducing runtime. You must understand whether data types and expressions disable index usage, which access path the DBMS actually selects, and what lock scope or conflict tracking that access path produces.

## 1. What Do Indexes Affect in Transactions?

Consider an orders table with an index on customer_id:

~~~sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);
~~~

A transaction updates a customer's orders:

~~~sql
UPDATE orders
SET status = 'PROCESSING'
WHERE customer_id = 42;
~~~

If the DBMS can use the index, it can locate customer_id = 42 entries directly. If it cannot use the index, it may have to scan most or all of the table.

The final number of updated rows may be identical, yet the work to find them differs significantly. In a DBMS that locks scanned index records, a wide scan scope can increase the number of resources locked or examined. When a transaction holds locks until COMMIT, a long scan also extends how long other transactions wait.

Distinguish three concepts:

- **The index exists:** the index structure is created and valid in the database.
- **The index is usable:** query predicates, data types, expressions, and comparison rules are compatible with the index.
- **The optimizer chooses the index:** the optimizer evaluates the index as a lower-cost access path than alternatives.

An index can exist yet be incompatible with a query expression. It can also be usable yet skipped by the optimizer if the table is small, the predicate returns many rows, or statistics indicate a table scan is cheaper.

## 2. Query Predicates Capable of Using Indexes

### 2.1. What Is Sargability?

A condition is called *sargable* when the DBMS can use it to search efficiently via an index, typically by identifying a key value or range.

For example, with a B-tree index on created_at:

~~~sql
SELECT id, created_at
FROM orders
WHERE created_at >= '2026-11-01 00:00:00'
  AND created_at <  '2026-12-01 00:00:00';
~~~

The predicate creates a contiguous range on the created_at key. The optimizer can use an index range scan or index seek depending on the DBMS.

Conversely:

~~~sql
SELECT id, created_at
FROM orders
WHERE EXTRACT(MONTH FROM created_at) = 11;
~~~

The expression applies a function to each created_at value. A standard B-tree index on created_at does not necessarily help the DBMS identify a simple key range. The DBMS may have to evaluate the function over many rows and then filter results.

Sargability does not depend only on whether a function is written. It depends on whether the optimizer can transform the expression into a condition on the indexed key or whether a matching expression index exists.

### 2.2. Comparing Directly Against Indexed Columns

With the index:

~~~sql
CREATE INDEX idx_orders_created_at
ON orders (created_at);
~~~

Prefer a range predicate on the column:

~~~sql
WHERE created_at >= :start_time
  AND created_at < :end_time
~~~

Instead of:

~~~sql
WHERE DATE(created_at) = :target_date
~~~

The range form is usually friendlier to B-tree indexes. It also expresses exact time boundaries and avoids applying a function to every column value.

However, do not conclude every function renders an index useless. Some DBMSs can optimize or rewrite certain expressions; expression indexes can also support them directly. Verify using the execution plan.

### 2.3. Avoid Transforming Columns in WHERE Unnecessarily

Several patterns tend to reduce index usability:

~~~sql
WHERE LOWER(email) = 'linh@example.com'
~~~

~~~sql
WHERE amount + 10 = 100
~~~

~~~sql
WHERE CAST(customer_code AS INTEGER) = 42
~~~

Rewrite when an equivalent transformation preserves semantics and business rules:

~~~sql
WHERE amount = 90
~~~

For case-insensitive email lookups, normalize data on write, use a suitable collation, or create an expression index on LOWER(email). Do not arbitrarily change comparison semantics if existing data relies on special Unicode, locale, or collation rules.

### 2.4. LIKE and Wildcard Position

With a B-tree index on name, a condition starting with a fixed prefix can usually use an index range scan:

~~~sql
WHERE name LIKE 'Nguyen%'
~~~

A substring search usually cannot use a standard B-tree index effectively:

~~~sql
WHERE name LIKE '%nguyen%'
~~~

A leading wildcard prevents the DBMS from knowing where to start scanning in B-tree order. Some DBMSs offer specialized indexes such as trigram, full-text, or n-gram to support substring search.

B-tree usability for LIKE also depends on collation, operator class, data type, and configuration. For instance, PostgreSQL may require an appropriate operator class for pattern matching under certain locales.

## 3. Data Types and Implicit Conversions

Column data types and parameter data types should match. When two sides have different types, the DBMS may perform an implicit conversion. Where that conversion happens affects both index usability and comparison semantics.

### 3.1. Bind Parameters with the Column's Exact Type

Suppose a column is declared as:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    external_code VARCHAR(30) NOT NULL
);

CREATE INDEX idx_customer_external_code
ON customer (external_code);
~~~

When searching, the parameter should be bound with the matching string type:

~~~sql
SELECT *
FROM customer
WHERE external_code = ?;
~~~

In JDBC, if the column is VARCHAR, use setString for the parameter:

~~~java
preparedStatement.setString(1, externalCode);
~~~

Do not pass a numeric value and let the driver or DBMS auto-convert if the column actually stores string codes. Codes such as "00042", "42A", or "0042" have string semantics, not numeric semantics.

### 3.2. Conversions May Be Applied to the Column

Some DBMSs have data-type precedence rules. If the parameter's type has higher precedence than the column's type, the optimizer may need to convert the column before comparing. The effective expression can then look like:

~~~sql
CONVERT_IMPLICIT(NVARCHAR(...), external_code) = @code
~~~

If the conversion sits on the indexed column and cannot be mapped into a seek, the plan may fall back to a scan or become less efficient.

SQL Server surfaces many implicit conversions in execution plans as CONVERT_IMPLICIT. However, not every implicit conversion breaks an index seek; the optimizer can handle some cases. Inspect the plan and conversion warnings rather than deducing from declared types alone.

### 3.3. Comparing Strings with Numbers in MySQL

MySQL applies type conversion rules during comparisons. Comparing a string column with a numeric parameter can lead to numeric comparison and unexpected results.

For example, string values '1', '01', and '1x' do not mean the same thing when coerced to numbers. The query:

~~~sql
SELECT *
FROM customer
WHERE external_code = 1;
~~~

should not be used to look up string codes. Pass a string:

~~~sql
SELECT *
FROM customer
WHERE external_code = '1';
~~~

Proper typing preserves semantics and generally helps the optimizer use the appropriate index.

### 3.4. PostgreSQL and Explicit Casts

PostgreSQL resolves operators based on data types and allowed casts. If a parameter type does not match, the query may need a cast:

~~~sql
SELECT *
FROM customer
WHERE external_code = $1::varchar;
~~~

If the indexed column is an integer but the query casts the column to text:

~~~sql
WHERE CAST(customer_id AS TEXT) = '42'
~~~

a standard B-tree index on customer_id cannot necessarily serve that expression. Bind the parameter with the right numeric type:

~~~sql
WHERE customer_id = $1::bigint
~~~

Or create an expression index if that cast is a frequent access pattern with a clear business reason.

### 3.5. Arithmetic, Precision, and Scale

Comparing DECIMAL/NUMERIC against FLOAT/DOUBLE can introduce conversions or differing comparison rules. For monetary values, use an appropriate decimal type and bind parameters with matching type/precision.

For example:

~~~sql
WHERE total_amount >= CAST(? AS DECIMAL(12, 2))
~~~

Exact cast syntax and binding vary by driver. The aim is to avoid forcing the DBMS to convert every column value and to avoid floating-point inaccuracies.

If a column is indexed as DECIMAL while the application passes a double, inspect the actual plan and comparison. Do not assume conversion always happens on the parameter side.

### 3.6. Dates, Times, and Time Zones

Date/time conditions require suitable types and boundaries. For instance, if created_at stores a timestamp, querying a single day should use a half-open interval:

~~~sql
WHERE created_at >= :start_of_day
  AND created_at < :start_of_next_day
~~~

Avoid:

~~~sql
WHERE CAST(created_at AS DATE) = :day
~~~

A half-open interval is advantageous because:

- You do not have to guess the smallest timestamp precision.
- You do not miss values at the end of the day.
- It readily uses a B-tree index on created_at.
- It avoids applying CAST to each column value.

If business logic defines days in a local time zone, compute the start and end of the day in that exact time zone and bind those two instants. Days with daylight saving transitions can be longer or shorter than 24 hours; do not always add 24 hours across all time zones.

### 3.7. String Data Types and Collations

Collation governs string comparison and sort rules, such as case sensitivity, accents, or locale rules. A query using a different collation from the index's collation may fail to use the index as expected or require a different access path.

For example, if the application wants a case-insensitive search:

~~~sql
WHERE email COLLATE some_case_insensitive_collation = :email
~~~

Collation syntax depends on the DBMS. If the expression's collation differs from the index's collation, the optimizer may be unable to use the existing key order. Choose collation directly in the column/index design or create a suitable expression index.

## 4. Expressions and Expression Indexes

### 4.1. What Is an Expression Index?

An expression index stores the result of an expression rather than only raw column values. It enables queries to search directly by that expression.

PostgreSQL example:

~~~sql
CREATE INDEX idx_customer_lower_email
ON customer (LOWER(email));
~~~

The query:

~~~sql
SELECT *
FROM customer
WHERE LOWER(email) = LOWER($1);
~~~

can use the expression index because the predicate expression matches the index expression.

With only a standard index on email, the DBMS cannot necessarily use it to search by LOWER(email).

### 4.2. The Expression Must Match the Index Definition

An expression index is only useful when the query uses an expression compatible with the index definition and matching data types, collations, and operator classes.

For example, an index on LOWER(email) does not automatically serve every lookup form:

~~~sql
WHERE TRIM(LOWER(email)) = 'linh@example.com'
~~~

The expression TRIM(LOWER(email)) differs from LOWER(email). The optimizer cannot assume TRIM is safe to ignore because whitespace can affect results.

You can index the exact expression:

~~~sql
CREATE INDEX idx_customer_trim_lower_email
ON customer (TRIM(LOWER(email)));
~~~

Or normalize data on write to keep queries simpler. Weigh the overhead of maintaining an expression index on every INSERT/UPDATE and the stability of the function used.

### 4.3. Generated Columns

Another option is creating a generated/computed column storing the normalized expression:

~~~sql
ALTER TABLE customer
ADD email_normalized VARCHAR(255)
GENERATED ALWAYS AS (LOWER(TRIM(email))) STORED;
~~~

Then create an index:

~~~sql
CREATE INDEX idx_customer_email_normalized
ON customer (email_normalized);
~~~

Syntax and support for generated columns differ across PostgreSQL, MySQL, and SQL Server. Some DBMSs use computed columns with specific requirements for indexing.

Generated columns let the application query an explicit column name, while still incurring storage or computation and index maintenance costs when source data changes.

### 4.4. Functions Must Meet DBMS Requirements

Some DBMSs require functions in expression indexes to be deterministic or immutable. If a function's result varies with current time, locale, time zone, session settings, or external data, the index cannot reliably reflect the key order/values to search.

For example, do not build an index on a function whose output depends on current time and expect it to auto-update as time passes. Indexes are only maintained when row data changes, not every second.

Before indexing an expression, check DBMS requirements for volatility/determinism, collation, and update rules.

### 4.5. JSON Indexes and Nested Attributes

Querying a JSON attribute may require an expression index or a specialized index type.

PostgreSQL example:

~~~sql
CREATE INDEX idx_event_type
ON event ((payload ->> 'type'));
~~~

Corresponding query:

~~~sql
SELECT *
FROM event
WHERE payload ->> 'type' = 'PAYMENT';
~~~

If the query uses a different expression, cast, or JSON operator, the index may not match. PostgreSQL also offers GIN indexes for suitable JSONB operations, though GIN has different semantics and trade-offs from B-tree.

In MySQL, a generated column can extract the JSON attribute and be indexed. Check the extracted value's data type and any required casts.

## 5. Column Order in Composite Indexes

### 5.1. Leftmost Prefix

Suppose there is a composite index:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON orders (customer_id, status, created_at);
~~~

Key order is customer_id first, then status, and finally created_at.

The following queries can typically leverage this index:

~~~sql
WHERE customer_id = 42
~~~

~~~sql
WHERE customer_id = 42
  AND status = 'OPEN'
~~~

~~~sql
WHERE customer_id = 42
  AND status = 'OPEN'
  AND created_at >= :start_time
  AND created_at < :end_time
~~~

However, a query filtering only on status:

~~~sql
WHERE status = 'OPEN'
~~~

has no condition on the leading column customer_id. This B-tree index is usually not an efficient search path for that predicate.

MySQL commonly describes this rule as leftmost prefix. PostgreSQL B-trees also benefit most when leading columns have equality conditions and the next column has a range condition. SQL Server likewise depends on key column ordering in the index.

### 5.2. Equality Before Range

A generally useful design is placing equality-filtered columns before range-filtered columns:

~~~sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at);
~~~

Query:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 42
  AND created_at >= :start_time
  AND created_at < :end_time;
~~~

The DBMS can locate the customer_id = 42 region and scan the created_at range within that region.

If created_at were placed before customer_id, the time range could span orders across many customers; the customer_id condition would filter afterward during the scan.

This is a common design guideline, not a rigid rule for every workload. Consider other queries, ORDER BY, selectivity, data distribution, and index-only/covering opportunities.

### 5.3. Columns After a Range Predicate

With index (customer_id, created_at, status), a query with equality on customer_id and a range on created_at can use the first two columns to bound the range. The status condition can still filter further, but typically does not narrow the range scan the way a column placed before the range does.

If many queries filter by status = 'OPEN' and a time range, index (customer_id, status, created_at) may fit better. Design around real query patterns rather than table layout alone.

### 5.4. Index-Only and Covering Indexes

An index can include enough queried columns to reduce accesses to the base table.

SQL Server example:

~~~sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at)
INCLUDE (status, total_amount);
~~~

Or PostgreSQL with INCLUDE:

~~~sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at)
INCLUDE (status, total_amount);
~~~

Covering indexes can reduce row-data I/O. However, they do not mean every locking read locks only the index or skips row locks. Locking behavior depends on the DBMS, statement, and isolation level. InnoDB may still need to access clustered index records; SQL Server may take locks on index keys or rows depending on plan and hints; PostgreSQL has its own row-locking mechanism for locking reads.

Covering indexes enlarge index size and write overhead when INCLUDE columns change. Do not add too many columns merely to avoid a single table lookup.

## 6. Partial Indexes and Filtered Indexes

### 6.1. Indexing a Subset of Data

Some DBMSs support conditional indexes that only store rows matching a predicate.

PostgreSQL example:

~~~sql
CREATE INDEX idx_orders_open_customer
ON orders (customer_id, created_at)
WHERE status = 'OPEN';
~~~

This index is smaller than a full-table index if only a fraction of orders are OPEN. The query:

~~~sql
SELECT *
FROM orders
WHERE status = 'OPEN'
  AND customer_id = 42
  AND created_at >= :start_time;
~~~

can use the index if the optimizer proves the query condition implies the index predicate.

SQL Server supports filtered indexes:

~~~sql
CREATE INDEX idx_orders_open_customer
ON orders (customer_id, created_at)
WHERE status = 'OPEN';
~~~

Syntax and predicate limitations vary by product.

### 6.2. The Predicate Must Be Provable

If an index only contains status = 'OPEN', a query searching for both OPEN and CLOSED cannot use that index to return complete results.

~~~sql
WHERE customer_id = 42
~~~

is not enough to prove all required rows reside in the partial index.

For parameterized queries:

~~~sql
WHERE status = :status
  AND customer_id = :customer_id
~~~

a generic plan may not know :status always equals 'OPEN'. Therefore, the optimizer may skip the partial index even if on a particular execution the actual parameter is OPEN.

Predicate-inference capability depends on the optimizer and plan type. When needed, inspect plans for prepared statements/generic plans and consider a more general index design.

### 6.3. Benefits and Costs

Partial/filtered indexes can:

- Reduce index size.
- Reduce entries requiring maintenance when data falls outside the predicate.
- Speed up queries frequently accessing the subset.
- Reduce entries scanned for matching queries.

However, they impose explicit requirements on query predicates. If status changes from OPEN to CLOSED, the row must be removed from the index; if from CLOSED to OPEN, it must be added to the index. These transitions are still write work and can cause contention/locks on the index.

## 7. Collation, Operator Classes, and Comparison Types

### 7.1. Collation Changes String Ordering

A B-tree index stores keys in a specific sort order. If a query uses comparison rules different from those used to build the index, the index may not directly satisfy the condition or requested order.

For example, case-insensitive email lookup can use:

- A column with a case-insensitive collation.
- An expression index on LOWER(email).
- A separate normalized column.
- A product-specific index feature.

Standardize normalization across INSERT, UPDATE, and SELECT. If only queries apply LOWER while writes do not normalize, business-level duplicates can still exist without an appropriate UNIQUE constraint.

### 7.2. Operator Classes in PostgreSQL

PostgreSQL uses operator classes to define which operators can exploit an index type's ordering or structure.

B-tree fits standard comparison operators such as equality, less-than, and greater-than. Other index types have their own supported operator sets. For instance, GIN fits certain operations on arrays, JSONB, and full-text; GiST supports specific geometric and range types and operators.

An existing index that does not support the operator used in WHERE cannot automatically serve that condition. Choose index types and operator classes matching your query operators.

### 7.3. Prefix, Pattern, and Full-Text Search

Do not use one index type for every search style:

| Search type | Potentially suitable structure |
|---|---|
| Equality or range on ordered numbers/dates/strings | B-tree |
| String prefix search | B-tree with matching collation/operator class |
| Substring search | Trigram/n-gram or full-text depending on semantics |
| Word and relevance search | Full-text index |
| JSON attributes and containment operators | JSON/GIN index or generated column depending on DB |
| Spatial data | Spatial index such as R-tree/GiST |

Choosing the wrong index can force the optimizer to scan many entries, increasing duration and the scope of touched resources.

## 8. Index Usability in the Optimizer

Even when a predicate appears compatible, the optimizer considers several factors before choosing an index.

### 8.1. Selectivity and Statistics

If a predicate returns 80% of rows, a sequential table scan can be cheaper than traversing an index and fetching the base table for each row.

The optimizer uses statistics such as:

- Row counts.
- Distinct value counts.
- Data distribution and histograms.
- Correlation between index order and physical order.
- Multi-column or extended statistics if available.
- Table and index sizes.

If statistics are stale or data is skewed, the optimizer can misestimate and pick an unsuitable access path.

### 8.2. Small Tables

A very small table may be scanned in full faster than traversing an index. This is not necessarily a bug. An index incurs traversal, row lookup, and page switching overhead.

As the table grows or data distribution changes, the optimizer may pick the index at another time. The same SQL statement is not guaranteed to keep the same plan forever.

### 8.3. Prepared Statements and Parameter Sensitivity

A prepared statement may be optimized assuming particular parameter values. In some DBMSs, plans are reused or switch between custom plans and generic plans.

If customer_id = 42 has millions of orders while customer_id = 99 has only a few rows, a single plan may not be optimal for both.

PostgreSQL can choose a generic plan or custom plan for prepared statements. SQL Server exhibits parameter sniffing/parameter sensitivity. MySQL also has its own optimizer choices and histograms.

If performance and lock footprints vary sharply with parameter values, compare execution plans across multiple representative values. Do not test only one parameter with a favorable distribution.

### 8.4. Invalid or Unavailable Indexes

Depending on the DBMS, an index may be invalid, not ready, disabled, or invisible. Such an index may not be used by the optimizer for regular queries.

For example, PostgreSQL shows validity flags in pg_index; MySQL has invisible indexes; SQL Server can have disabled indexes. Check index status rather than merely confirming the index name exists in metadata.

### 8.5. Hints and Forcing Indexes

Some DBMSs allow index hints or optimizer hints. They can be helpful when the optimizer picks a poor plan, yet carry risks:

- Data changes so the index is no longer selective.
- Statistics change.
- Index structures are renamed or replaced.
- A hint forces an old plan even after a better access path emerges.
- The lock footprint no longer fits new load patterns.

Use hints only after measuring and with a concrete justification. Fix parameter types, expressions, index design, or statistics first.

## 9. Access Paths Affect Lock Scope

This is the key link between indexes and concurrency control. The query logically specifies which rows must change, while the access path determines which data entries the DBMS must traverse to find them.

### 9.1. InnoDB: Record Locks, Gap Locks, and Next-Key Locks

InnoDB uses indexes to carry out many locking operations. When an UPDATE, DELETE, or locking read scans an index range, scanned records may be locked according to the isolation level's rules.

Key concepts:

- **Record lock:** locks a specific index record.
- **Gap lock:** locks the interval between index records to prevent inserts into that interval where applicable.
- **Next-key lock:** combines an index record lock and the gap immediately preceding the record.

Example with an index:

~~~sql
CREATE INDEX idx_payment_amount
ON payment (amount);
~~~

Range locking query:

~~~sql
START TRANSACTION;

SELECT *
FROM payment
WHERE amount >= 20
  AND amount < 40
FOR UPDATE;
~~~

In InnoDB under REPEATABLE READ, a locking range scan can use next-key locks on the relevant index entries. Another transaction trying to insert a value into a locked gap may have to wait even though it is not modifying an existing row.

If the optimizer cannot use the amount index and must scan another access path, the set of scanned index records and the lock scope can differ significantly. Thus, data types and expressions that break index usage can expand the lock scope.

Do not deduce exact locked gaps from SQL text alone. Inspect the chosen index, execution plan, isolation level, and InnoDB diagnostics.

### 9.2. InnoDB: Exact Lookup via Unique Index

An equality query on all columns of a unique key can usually lock a single record instead of a range:

~~~sql
SELECT *
FROM account
WHERE id = 42
FOR UPDATE;
~~~

If id is a PRIMARY KEY or UNIQUE index and the condition matches exactly, the lock scope is usually narrower than a range query or a predicate that cannot use the index.

If the condition uses only part of a composite unique key or uses an expression/cast preventing index usage, the lock scope can be wider.

### 9.3. SQL Server: Key-Range Locks Under SERIALIZABLE

SQL Server can use key-range locks to protect key intervals under SERIALIZABLE isolation or with appropriate hints such as HOLDLOCK.

For example:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

BEGIN TRANSACTION;

SELECT *
FROM reservation
WHERE room_id = 10
  AND start_time >= '2026-12-01 10:00:00'
  AND start_time <  '2026-12-01 11:00:00';

COMMIT;
~~~

With a suitable index on room_id and start_time, SQL Server can protect the corresponding key ranges. If the query must scan a wider index or base table, the lock scope can expand and lock counts rise.

Key-range lock modes such as RangeS-S, RangeS-U, RangeI-N, and RangeX-X have their own compatibility rules. You do not need to memorize every mode name to optimize, but you must recognize that the plan and index determine the protected key-range scope.

### 9.4. PostgreSQL: Predicate Locks in SSI

PostgreSQL does not use gap locks the way InnoDB typically does. At SERIALIZABLE, SSI tracks read/write dependencies with predicate locks, commonly shown as SIReadLock.

These predicate locks are not conventional blocking locks. They record read regions so the DBMS can detect execution schedules risking non-serializability.

Tracking granularity can depend on the access path and data structures:

- Index scans can allow tracking at appropriate index entry or page granularity.
- Sequential scans can cause the system to track at a coarser relation level.
- Predicate locks can be combined/promoted from finer to coarser levels to cap metadata overhead.

When tracking granularity is coarser, transactions that do not genuinely conflict may be treated as having a dependency and one transaction is aborted with a serialization failure. This is a false positive of the detection mechanism, not a wait caused by a predicate lock blocking another transaction.

### 9.5. Regular Reads vs. Locking Reads

Distinguish ordinary SELECT queries from locking reads.

- PostgreSQL and InnoDB use MVCC so ordinary SELECTs read snapshot-consistent versions in many situations.
- SELECT ... FOR UPDATE intends to lock rows and may wait on other transactions.
- SQL Server may use shared locks for reads under default isolation, or row versioning if READ_COMMITTED_SNAPSHOT/SNAPSHOT is enabled.

The access path affects which rows are located and locked, while statement type and isolation level determine which locking/versioning mechanism applies.

## 10. Example: Date Expressions Increase Scan and Lock Scope

Suppose the orders table has an index:

~~~sql
CREATE INDEX idx_orders_created_at
ON orders (created_at);
~~~

A job processes orders for a day:

~~~sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE DATE(created_at) = '2026-11-14';
~~~

If the optimizer cannot use the created_at index for the DATE(created_at) expression, it may scan more rows than needed. In InnoDB, that can increase the records examined and locked during the UPDATE. In SQL Server under SERIALIZABLE, a broad scan path can lead to a wider key-range lock scope. In PostgreSQL SSI, a broad scan can coarsen predicate tracking.

Rewrite as a half-open interval:

~~~sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE created_at >= '2026-11-14 00:00:00'
  AND created_at <  '2026-11-15 00:00:00';
~~~

This statement usually leverages the B-tree index more readily. The DBMS can locate the target date region and reduce rows scanned.

If created_at is a timezone-aware timestamp, construct both bounds in the business time zone. Do not assume a local calendar day always equals exactly 24 UTC hours.

## 11. Example: Implicit Conversion Changes the Access Path

Suppose customer codes are stored as strings:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(20) NOT NULL
);

CREATE INDEX idx_customer_code
ON customer (customer_code);
~~~

Properly typed query:

~~~sql
SELECT *
FROM customer
WHERE customer_code = '00042';
~~~

Query passing a number:

~~~sql
SELECT *
FROM customer
WHERE customer_code = 42;
~~~

In the second query, the DBMS may convert types to compare. Results can diverge from intent because '00042' and '42' may be different codes. Index usability also depends on where conversion occurs and conversion rules.

The right fix is binding a string-typed parameter. Do not change the column type to numeric merely for query convenience if codes can contain leading zeros, letters, or identifier characters.

## 12. Example: Composite Indexes and Lock Scope Order

Suppose the reservation table has an index:

~~~sql
CREATE INDEX idx_reservation_room_start
ON reservation (room_id, start_time);
~~~

Querying by room and time:

~~~sql
SELECT *
FROM reservation
WHERE room_id = 10
  AND start_time >= :start_time
  AND start_time < :end_time;
~~~

The index has equality on leading column room_id followed by range on start_time, so it usually fits well.

If a query filters only on start_time:

~~~sql
SELECT *
FROM reservation
WHERE start_time >= :start_time
  AND start_time < :end_time;
~~~

A composite index on (room_id, start_time) may be less effective than a dedicated index on start_time, because there is no condition on the leading column. The optimizer may pick a scan or a different index.

In range-locking workloads, index choice also affects the protected data scope. If a query locks a time interval while only a composite index starting with room_id exists, the plan and scan scope depend on the room_id predicate. Without that predicate, the DBMS may scan many more regions.

## 13. Diagnosing via Execution Plans

You cannot tell for sure whether an index is used just by looking at the SQL or index list. Inspect the actual execution plan.

### 13.1. PostgreSQL

Use:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM orders
WHERE created_at >= TIMESTAMP '2026-11-14 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-15 00:00:00';
~~~

Common nodes:

- Seq Scan: sequential table scan.
- Index Scan: reads the index then accesses rows.
- Index Only Scan: can return results from the index if visibility map conditions permit.
- Bitmap Index Scan/Bitmap Heap Scan: combines index lookup with bitmap-ordered heap access.

Compare estimated rows and actual rows. Large discrepancies can point to stale statistics or inaccurate selectivity estimates.

Under SERIALIZABLE, view predicate locks in pg_locks:

~~~sql
SELECT
    locktype,
    mode,
    granted,
    relation::regclass AS relation,
    page,
    tuple,
    pid
FROM pg_locks
WHERE mode = 'SIReadLock';
~~~

SIReadLock is not a blocking lock. Use serialization failure logs and transaction details to understand tracked dependencies.

### 13.2. MySQL InnoDB

Use EXPLAIN:

~~~sql
EXPLAIN
SELECT *
FROM orders
WHERE created_at >= '2026-11-14 00:00:00'
  AND created_at <  '2026-11-15 00:00:00';
~~~

On versions that support it, EXPLAIN ANALYZE reports actual timing and row counts for each iterator.

Pay attention to columns/fields:

- type: access type such as const, ref, range, index, or ALL.
- possible_keys: indexes the optimizer can consider.
- key: actual index selected.
- rows: estimated rows to read.
- filtered: percentage of rows remaining after filtering.
- Extra: extra details such as Using where or Using index.

To observe held/waiting locks:

~~~sql
SELECT *
FROM performance_schema.data_locks;
~~~

~~~sql
SELECT *
FROM performance_schema.data_lock_waits;
~~~

Combine lock information with EXPLAIN to identify which index the statement scans and which range may cause waits.

### 13.3. SQL Server

Use the actual execution plan in SSMS or equivalent tools. Inspect:

- Index Seek vs. Index Scan or Table Scan.
- Seek predicates and residual predicates.
- CONVERT_IMPLICIT on columns.
- Estimated Rows vs. Actual Rows.
- Key Lookups and execution counts.
- Memory grants, spills, and parameter sensitivity.

To observe locks, use sys.dm_tran_locks alongside session/request views and the execution plan. Under SERIALIZABLE, identify which index carries key-range locks.

Do not see the label Index Seek and immediately conclude the lock footprint is small. A seek can return many keys or lock multiple ranges; check row counts, lock modes, and isolation level.

## 14. Statistics and Plans Can Shift

### 14.1. Stale Statistics

If data distribution shifts sharply, stale statistics can cause the optimizer to misestimate row counts. It may pick a table scan despite a suitable index, or pick an index with excessive lookups.

Update statistics via the DBMS's mechanism and re-inspect the plan. Do not add hints to mask statistics problems when the root cause can be fixed.

### 14.2. Data Skew

One value may be very common while others are rare.

For example:

- customer_id = 1 has 40% of orders.
- customer_id = 9999 has only a few orders.

An index seek may work well for 9999 yet poorly for 1. A plan reused for both may be suboptimal.

In transactional workloads, a poor plan does not only slow queries down. It also extends lock hold duration, increases scanned rows, and raises blocking risk.

### 14.3. Plan Changes After Deployments

A statistics update, index creation, schema change, parameter change, or DB version upgrade can make the optimizer choose a different plan.

If a transaction previously used a narrow seek and switches after a deploy to a broad scan, lock waits or serialization failures can climb even though SQL text did not change.

When investigating concurrency incidents, compare execution plans before and after the incident began, along with statistics and input parameters.

## 15. Designing Indexes for Concurrent Write Workloads

### 15.1. Indexes Narrow Scans but Increase Write Overhead

Every additional index must be maintained on INSERT, UPDATE, or DELETE. If a table has many indexes, a single UPDATE may have to modify multiple structures.

This increases:

- CPU and I/O per write.
- Number of index pages accessed.
- Contention risk on hot index pages.
- WAL/redo/transaction log volume.
- Transaction completion time.

An index can narrow one statement's scan while adding write work to every other operation. Evaluate the entire workload rather than tuning one query in isolation.

### 15.2. Unique Indexes and Hotspots

A UNIQUE index enforces uniqueness. When multiple transactions insert the same value, they may have to coordinate on that index entry. Adding an index does not eliminate conflicts; it lets the DBMS detect and enforce the constraint.

A very hot key value—such as a single unique code contended by many requests—can become a contention point. Handle duplicate errors and design business flows accordingly.

### 15.3. Choosing Indexes by Access Pattern

A good index should serve frequent filter conditions, sort orders, and update ranges.

For each index, ask:

- Which queries use it?
- Are leading columns used in WHERE?
- Are conditions equality, range, or expressions?
- Are parameter types and collations compatible?
- Is the index constrained by a partial predicate?
- Does the index reduce rows scanned or merely add write cost?
- Is the index too wide or carrying too many INCLUDE columns?

Do not create an index solely because a column appears in WHERE. Examine the full predicate and access plan.

### 15.4. Indexes on Foreign Keys

An index on the child table side usually helps find referencing rows when deleting or updating a parent row.

For example:

~~~sql
CREATE INDEX idx_orders_customer_id
ON orders (customer_id);
~~~

Without this index, referential-integrity checks may have to scan many child rows. In InnoDB, that can widen the scanned/locked record scope. In other DBMSs, search cost and locking behavior may differ.

Some DBMSs automatically create required child-side indexes; PostgreSQL does not automatically create indexes on foreign-key columns. Verify the exact behavior of your DBMS.

## 16. Common Confusions

**"If a column has an index, every query filtering that column uses the index."**

False. Functions, casts, collations, parameter types, composite column order, partial-index predicates, and cost estimates all affect index usability.

**"An index scan is always better than a table scan."**

False. If a condition matches most of the table or the table is very small, a scan can be cheaper. Consider actual row counts and I/O.

**"Indexes only affect read speed."**

False. Indexes are maintained during INSERT/UPDATE/DELETE and affect scan scopes, locking, or conflict tracking.

**"An UPDATE only locks the rows that ultimately get updated."**

Never assume this. In certain DBMSs and isolation levels, records scanned along the access path may also be locked or tracked. Check the specific plan and lock behavior.

**"Adding an index will always reduce deadlocks."**

False. An index can narrow scans, yet also adds structures to maintain and contention points. Deadlocks also depend on lock acquisition order across rows, indexes, and other resources.

**"Explicit casts always slow queries down."**

False. Casting a parameter to match the column type is often helpful. The problem is usually casting the column itself or using an expression incompatible with the index. Still inspect the plan.

**"If a query returns few rows, the lock scope is small too."**

Not necessarily. A query can scan a great many entries before filtering down to a few rows. The lock footprint can depend on the scan path, not only the returned row count.

**"PostgreSQL predicate locks are the same as InnoDB gap locks."**

False. InnoDB gap/next-key locks can block inserts into protected intervals. Predicate locks in PostgreSQL SSI primarily track dependencies to detect serialization anomaly risks and do not behave like conventional blocking locks.

## 17. Workflow for Diagnosing Overly Broad Locking Queries

When an UPDATE, DELETE, or locking read causes heavy lock waits, follow these steps:

1. **Record the actual SQL and parameters.** Do not inspect only the template; know the data types and bound values.
2. **Check column and parameter types.** Look for implicit conversions, casts, collation mismatches, or semantically wrong string–number comparisons.
3. **Inspect expressions in WHERE.** Identify whether functions, arithmetic, casts, JSON extractions, or LIKE patterns prevent seeking.
4. **Inspect composite indexes.** Check whether predicates use leading columns, equality/range order, and partial-index predicates.
5. **Read the actual execution plan.** Identify the selected index/scan, estimated vs. actual rows, residual predicates, and lookups.
6. **Identify the locking mechanism.** In InnoDB inspect record/gap/next-key locks; in SQL Server inspect key-range locks and lock escalation; in PostgreSQL distinguish row/table locks from SIReadLock.
7. **Compare scan scope against result set.** If the query returns few rows yet scans heavily, find the access-path cause.
8. **Make targeted query or index fixes.** Bind proper types, write range conditions, and create expression/composite/partial indexes when appropriate.
9. **Re-measure under concurrent load.** Compare latency, rows scanned, lock waits, deadlocks/serialization failures, and index maintenance overhead.

Do not stop just because an index appears in the execution plan. Verify how many scanned rows that index actually eliminated and how real locking behavior changed.

## 18. Symptom-to-Action Reference Table

| Symptom | Possible cause | What to check |
|---|---|---|
| Index exists but plan uses scan | Function on column, cast, collation, low selectivity | Inspect predicate and plan |
| String-filtering query is slow | Wrong parameter type bound, implicit conversion | Compare column and parameter types |
| Date filter scans many rows | CAST/DATE on timestamp | Rewrite as half-open interval |
| Filter on second column skips composite index | Missing leading-column predicate | Check key column order |
| Partial index is not chosen | Optimizer cannot prove predicate | Check predicate and prepared plan |
| Lock waits jump after deploy | Execution plan changed | Compare plans and statistics |
| PostgreSQL SSI aborts rise after plan switches to Seq Scan | Predicate tracking may be coarser | Inspect SIReadLock and serialization logs |
| InnoDB inserts blocked even without editing same row | Gap/next-key lock on scanned range | Inspect data_locks and index access |
| SQL Server SERIALIZABLE locks many keys | Range scan or unsuitable index | Inspect actual plan and sys.dm_tran_locks |

## 19. Questions to Answer When Designing Queries and Indexes

Before concluding an index will solve a concurrency issue, answer:

- Do column and parameter data types match?
- Is any implicit conversion applied to the column?
- Does WHERE call functions, casts, or arithmetic on the column?
- Is there a suitable expression index or generated column?
- Do collation and operator class support the comparison?
- For composite indexes, do predicates constrain leading columns?
- If using a partial/filtered index, can the optimizer prove the predicate?
- Which index does the optimizer actually pick for representative parameter values?
- How many rows are actually scanned compared to rows returned?
- At the current isolation level, what locks or predicate tracking does that access path produce?
- Is the extra index maintenance cost acceptable for the write workload?

Data types, expressions, and index usability determine how the DBMS finds data. The chosen access path in turn influences scan duration, the scope of locked records, and the data regions tracked for serializability. Therefore, when investigating lock waits or serialization failures, inspect the SQL text, parameter types, index definitions, and actual execution plan together; looking only at the final count of updated rows will not explain the full conflict scope.

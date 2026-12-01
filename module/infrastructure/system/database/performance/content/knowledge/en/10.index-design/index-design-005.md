# Unique Indexes: Data Integrity Constraints and Execution Impact

Systems frequently need to ensure certain values appear only once: account codes, login emails, invoice numbers, or external transaction IDs. Checking for duplicates at the application layer can improve user experience, but it is not enough to protect data when multiple requests run concurrently or when multiple applications write to the same database. The database must enforce uniqueness right where data is stored.

A **unique index** is an index structure that simultaneously guarantees keys defined by the index do not duplicate. A **unique constraint** is a data integrity rule declared in the schema; many DBMSs implement this constraint via a unique index. Beyond preventing duplicate data, a unique index also informs the optimizer that a matching lookup predicate can return at most one row, influencing row-count estimates, join choices, and execution plans.

In the **DATABASE_PERFORMANCE** module, you need to understand how to design unique indexes that match business rules, how databases handle concurrent writes, and how the index affects both reads and writes. A well-designed unique index safeguards data and accelerates queries; an index with the wrong scope or built without understanding `NULL`, collations, and composite keys can cause business bugs or elevate operational costs.

## 1. Distinguishing Unique Constraints and Unique Indexes

The two concepts are closely related, yet their declarative intent differs:

| Component | Primary Purpose | Usage Example |
|---|---|---|
| `UNIQUE` constraint | Declares an integrity rule: column values or combinations must not duplicate under DBMS semantics | Each account has a unique login email |
| Unique index | Creates an access structure while rejecting duplicate keys | Accelerates lookups by customer code and guarantees no duplicate codes |

When a `UNIQUE` constraint is defined, the DBMS typically creates or uses a unique index to enforce it. On some platforms, a unique index can be created directly without declaring a constraint; capabilities such as filtered or expression-based unique indexes may not have an exact equivalent as a standard constraint.

Choose the declaration according to data semantics. If it is a mandatory business rule on the table, a constraint usually communicates intent clearly in the schema. If a conditional or expression-based unique index is required, a unique index may be necessary depending on DBMS features.

### Unique Email Constraint Example

```sql
CREATE TABLE customer_account (
    account_id   BIGINT PRIMARY KEY,
    email        VARCHAR(320) NOT NULL,
    display_name VARCHAR(200),
    CONSTRAINT uq_customer_account_email UNIQUE (email)
);
```

This constraint guarantees no two rows share the same `email` value under the comparison rules of the data type, collation, and DBMS. `NOT NULL` specifies that an email is mandatory; `UNIQUE` by itself does not always imply `NOT NULL`.

If the table already exists, you can add the constraint after cleaning existing data:

```sql
ALTER TABLE customer_account
ADD CONSTRAINT uq_customer_account_email UNIQUE (email);
```

The command can fail if existing data contains duplicates or violates DBMS rules. Before deploying, check existing data, index build time, locks acquired, and workload impact.

## 2. How Does the Database Enforce Uniqueness?

A B-tree index typically stores keys in sorted order and maps each key to row locations. For a unique index, the DBMS verifies that a new key does not conflict with any existing key under the index's comparison semantics.

When inserting or updating rows, the database must check uniqueness as part of the write operation. That check must remain correct even when concurrent transactions attempt to write the same key. Performing an application-side `SELECT` before `INSERT` cannot guarantee this: two transactions can both observe no existing row and then both attempt to insert.

Example race condition scenario:

1. Transaction A checks email `a@example.test` and finds no row.
2. Transaction B checks the same email and also finds no row.
3. A inserts an account with this email.
4. B attempts to insert the same email.
5. The database must allow at most one operation to succeed; the other waits, receives a unique violation error, or is handled by the DBMS's conflict resolution mechanism.

Therefore, application-level checks serve only for early validation feedback. The database constraint or unique index is the final line of defense. The application must still catch and handle duplicate errors that occur between the check and the write.

### Locking and Concurrency

To prevent two transactions from creating the same key simultaneously, the DBMS may use index locks, conflict-checking mechanisms, internal synchronization, or a combination thereof. Exact mechanics depend on the storage engine, isolation level, index type, and platform.

When multiple transactions write the same value or adjacent key ranges, they may wait on one another. Consequently, a unique index can create hotspots if the workload frequently contends on the same key, such as poorly designed counters or generated codes. Even so, the cost of uniqueness checks is required to guarantee data integrity; design key distribution and retry logic appropriately instead of removing uniqueness rules.

## 3. Single-Column and Composite Unique Indexes

### Single-Column Unique Index

A single-column unique index fits an attribute that must be unique across the entire table, such as a login identifier or system-assigned external ID:

```sql
CREATE UNIQUE INDEX ux_customer_external_id
ON customer_account (external_id);
```

If `external_id` must always have a value, declare `NOT NULL` explicitly. If the business allows missing values, verify exactly how your DBMS handles multiple `NULL`s in a unique index.

### Composite Unique Index

Many uniqueness rules apply only within a scope. For instance, a product SKU may only need to be unique within each store:

```sql
CREATE TABLE store_product (
    store_id   BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    sku        VARCHAR(80) NOT NULL,
    name       VARCHAR(200),
    CONSTRAINT uq_store_product_sku UNIQUE (store_id, sku)
);
```

The unique key is the combination `(store_id, sku)`. Two different stores can share the same SKU, while the same store cannot have two rows with the same SKU.

Column order in a composite unique index matters for query access. An index `(store_id, sku)` typically supports lookups by `store_id` or by both `store_id` and `sku`; it is generally not optimal for predicates filtering solely on `sku` without `store_id`, depending on the DBMS and execution plan. Uniqueness still applies across the entire key combination, not just the first column.

Design column order according to both business rules and query workload. If you need global SKU lookups, that is a separate query or rule and may require another index or a separate constraint.

### Expression-Based Uniqueness

Sometimes business rules require comparison after normalization—for example, case-insensitive emails or codes with leading/trailing whitespace. You can use a case-insensitive collation, a normalized column, or an expression-based unique index if supported by the DBMS.

Conceptual example on a platform supporting expression indexes:

```sql
CREATE UNIQUE INDEX ux_customer_email_normalized
ON customer_account (LOWER(TRIM(email)));
```

This syntax is supported in some DBMSs such as PostgreSQL; do not assume every DBMS accepts the same syntax. On other platforms, you may need a generated column, an application-managed normalized column, or an appropriate collation.

Critically, the normalization definition must be consistent across writes, searches, and legacy data checks. If the index uses `LOWER(email)` while a query applies a different normalization rule, results may not match expectations. Also clarify Unicode, diacritic, whitespace, and locale collation rules.

## 4. `NULL`, Collations, and Comparison Rules

`NULL` represents an unknown or missing value; it is not equivalent to an empty string. How `NULL` is handled in unique constraints/indexes differs across DBMSs, and some platforms offer options to alter this behavior.

| DBMS | Common Unique Constraint/Index Behavior with `NULL` |
|---|---|
| PostgreSQL | By default `NULL`s are treated as distinct for uniqueness, allowing multiple `NULL` rows; versions supporting `NULLS NOT DISTINCT` allow treating them as duplicates |
| SQL Server | Standard unique indexes treat `NULL` as a key value; on a single column typically only one `NULL` is allowed. Filtered unique indexes can restrict uniqueness to non-null rows |
| MySQL | Unique indexes allow multiple `NULL`s, because `NULL` values are not considered equal in this check |
| Oracle Database | Standard unique constraints allow multiple `NULL`s in a single column; for composite keys, behavior depends on the combination of null values and Oracle's rules |

These are common behaviors; verify against your specific version and index type. Do not migrate schemas across DBMSs without testing `NULL` data.

If the business requires at most one row to lack a value, you may need `NOT NULL`, a partial/filtered index, or a different representation. For example, in PostgreSQL, a unique partial index can apply only to rows that have an email:

```sql
CREATE UNIQUE INDEX ux_customer_email_present
ON customer_account (email)
WHERE email IS NOT NULL;
```

In SQL Server, a filtered unique index serves a similar purpose:

```sql
CREATE UNIQUE INDEX ux_customer_email_present
ON dbo.CustomerAccount (email)
WHERE email IS NOT NULL;
```

Partial/filtered unique indexes are useful when the rule applies only to a subset of rows, such as only one active subscription per user. Capabilities and syntax vary by DBMS. MySQL does not offer `WHERE`-based partial indexes like PostgreSQL or SQL Server; you typically need a generated column or a different data model.

### Collations and Uniqueness

A unique index compares keys according to the rules of the data type and collation. Under a case-insensitive collation, `User@example.test` and `user@example.test` may be treated as the same value. Some collations also define rules for accents, Unicode characters, or whitespace.

Before creating a unique index, define which two strings are considered equal by the business. Do not rely on default development string comparisons, as production may use a different collation. Changing collations or normalization rules later can also trigger conflicts among previously accepted values.

## 5. How Unique Indexes Affect Execution Plans

A unique index serves both as an access structure and as uniqueness metadata for the optimizer. When a query filters on the entire unique key, the optimizer can infer that at most one row will be returned. This affects cardinality estimates and algorithm selection.

Example:

```sql
SELECT account_id, display_name
FROM customer_account
WHERE email = ?;
```

If `email` has a unique index and matching data types/predicates, the DBMS can perform an index seek or index lookup to locate at most one row. Access cost is typically low and more predictable than scanning a large table.

### Impact on Joins

Suppose `customer_account.account_id` is a unique key and `orders` stores `customer_id` referencing the account:

```sql
SELECT o.order_id, c.display_name
FROM orders AS o
JOIN customer_account AS c
  ON c.account_id = o.customer_id
WHERE o.order_id = ?;
```

Uniqueness of `account_id` tells the optimizer that each order row can match at most one account. This helps estimate join cardinality and choose an appropriate join order or algorithm. If the join predicate does not cover the entire composite key, uniqueness of the full key does not guarantee at most one match per row.

Some DBMSs can use constraint metadata to simplify or eliminate redundant joins when all preconditions are met. This capability depends on the DBMS, constraint validity, nullability, join type, and query predicates; do not assume every unique constraint eliminates joins.

### Unique Indexes Do Not Replace Workload-Driven Indexes

A unique index serves only queries whose predicates align with its key and column order. If a query filters by `created_at`, `status`, or another column outside the index, the optimizer may still need to scan data or use another index.

Additionally, a unique index may go unused if a query wraps the column in a function or type cast, uses incompatible parameter types, differs in collation, or fails to match an expression index. Inspect actual execution plans rather than assuming that having a unique index makes all related queries fast.

## 6. Write and Maintenance Costs of Unique Indexes

Every `INSERT`, `UPDATE`, or `DELETE` affecting indexed key columns may need to update the index structure and verify uniqueness. Thus, a unique index carries costs:

- **CPU:** computing keys, traversing the index structure, and checking for conflicts.
- **I/O:** reading index pages, writing modified pages, and writing transaction log records.
- **Memory:** index pages occupy buffer cache or engine memory.
- **Concurrency:** transactions may wait when contending on the same key or index page region.
- **Storage:** every index increases database and backup storage footprint.
- **Maintenance:** rebuilds, reorganizations, statistics updates, and fragmentation management depending on the platform.

When updating a column participating in a unique index, the DBMS must check the new key and ensure no conflict arises. If keys change frequently, write overhead can be substantial. For wide composite keys or long strings, index size and page counts also increase.

### Choosing an Appropriate Unique Key

A unique key should be stable, governed by clear business rules, and reasonably sized. Monotonically increasing keys can concentrate writes at the trailing edge of certain B-tree structures, whereas random keys scatter inserts and increase page splits or fragmentation. This is a design trade-off with no single key pattern optimal for every workload.

If you need an internal identifier, you can use a surrogate key as the primary key and add a unique constraint for business keys like email or external codes. This separates a stable internal identity from mutable business attributes, though you must still weigh the number of indexes and write costs.

## 7. Handling Duplicate Data Before Creating a Unique Index

You cannot successfully add a unique constraint if existing data violates the rule. Before deploying, precisely identify duplicate scope, normalization rules, and how conflicting rows will be resolved.

### Finding Duplicate Groups

Example finding duplicate emails:

```sql
SELECT email, COUNT(*) AS duplicate_count
FROM customer_account
WHERE email IS NOT NULL
GROUP BY email
HAVING COUNT(*) > 1;
```

If business rules are case-insensitive or ignore whitespace, group by the corresponding normalized expression. Syntax and comparison semantics must match the collation/expression that the index will use.

### Determining Which Record to Keep

Never automatically delete duplicate rows without determining the canonical record. You may need to:

1. Define the business key and normalization rules.
2. Group conflicting rows and inspect their data origin.
3. Select the canonical record by business rule, such as valid status or creation timestamp.
4. Merge references and dependent child records onto the canonical record.
5. Retain an audit trail per data governance policy.
6. Re-run the duplicate-detection query and confirm zero violations remain.

Data cleanup should run inside controlled transactions or migration batches appropriate for table scale. On large tables, bulk updates/deletes can generate heavy transaction logs, locks, and replication lag.

### Avoiding Race Conditions During Migration

If the application continues writing while duplicates are being cleaned, a new duplicate value can appear before the unique index is created. Coordinate a write window, temporarily enforce checks at the database layer, or use a platform-appropriate migration strategy. A clean data check earlier does not guarantee data remains clean at the exact moment of index creation.

## 8. Designing Conditional Unique Indexes

Some business rules do not require uniqueness across all rows. For example, each user may have only one active subscription, while closed records are allowed to repeat historically.

On platforms supporting partial or filtered indexes, you can express this rule with a predicate:

```sql
-- PostgreSQL example
CREATE UNIQUE INDEX ux_active_subscription_per_user
ON subscription (user_id)
WHERE status = 'ACTIVE';
```

```sql
-- SQL Server example
CREATE UNIQUE INDEX ux_active_subscription_per_user
ON dbo.Subscription (user_id)
WHERE status = 'ACTIVE';
```

Only rows matching the predicate participate in the index and uniqueness enforcement. When a row transitions from `ACTIVE` to another status, its key leaves the indexed set; when another row transitions to `ACTIVE`, the database checks for conflicts.

The filter predicate must accurately reflect business rules and must be tested across status transitions. If a query needs to use this index, its predicates must be provably compatible with the index predicate according to the optimizer. Not every DBMS supports filtered/partial unique indexes directly.

## 9. Deployment and Operations Across Different DBMSs

All major DBMSs provide mechanisms to enforce uniqueness, yet they differ in syntax, `NULL` behavior, online index creation capabilities, and error reporting.

| DBMS | Common Capabilities | Points to Verify |
|---|---|---|
| PostgreSQL | `UNIQUE` constraint, unique index, partial unique index, expression index; `NULLS NOT DISTINCT` option in supported versions | Null behavior, concurrent index builds, constraint validation, and predicate limitations |
| SQL Server | `UNIQUE` constraint, unique index, filtered unique index | Single-`NULL` rule in standard unique indexes, online index operations by edition/version, and filtered index limits |
| MySQL/InnoDB | `UNIQUE` constraint/index, indexes on generated columns to model certain rules | Multiple `NULL`s, expression/functional index limits by version, and DDL algorithms |
| Oracle Database | Unique constraint/index, function-based unique index, index create/rebuild options | Null semantics, constraint states, online operations, and behavior when invalid data exists |

Example creating a unique index online in PostgreSQL:

```sql
CREATE UNIQUE INDEX CONCURRENTLY ux_customer_external_id
ON customer_account (external_id);
```

`CONCURRENTLY` allows building the index while preserving normal writes per PostgreSQL mechanics, though it incurs extra work and can leave an invalid index if it fails. It has restrictions, such as not running inside an ordinary transaction block. Verify index validity after the operation.

In SQL Server, online options can be used when supported by the version, edition, and operation type. Online does not mean lock-free or zero-impact; still monitor transactions, `tempdb`, transaction logs, and overall load.

In MySQL and Oracle, DDL algorithm choice, online operations, and lock levels depend on version, storage engine, column types, and schema conditions. Never copy syntax from another DBMS or assume an operation never blocks writes.

### Handling Unique Violation Errors

When two operations insert the same key, one may fail with a duplicate/unique violation error. The application should recognize the specific error code per driver and DBMS and translate it into an appropriate business response, such as "email is already in use." Do not catch every SQL error and treat it as a duplicate, because connection errors, deadlocks, timeouts, or schema errors require different handling.

For retryable operations, distinguish unique conflicts from transient errors. Retrying an insert that failed because the key already exists rarely resolves the root cause; retries are better suited to deadlocks or transient connection failures according to the application's idempotency and transaction policies.

## 10. Measuring Performance Impact

Before and after adding a unique index, measure both read queries and write workloads. A new index can accelerate lookups while reducing write throughput or increasing commit latency.

Metrics to monitor:

- **Reads:** elapsed time, p95/p99, logical reads, physical reads, estimated/actual row counts, and execution plans.
- **Writes:** insert/update/delete duration, commit latency, transaction throughput, and uniqueness error rate.
- **Resources:** CPU, I/O, buffer/cache hits, index storage size, transaction logs, and replication lag.
- **Concurrency:** lock waits, deadlocks, index lock wait times, and transactions contending on the same key.
- **Maintenance:** build/rebuild time, log volume generated, temporary storage, and workload impact.

Use data volumes and concurrency close to production. Test new keys, existing keys, key updates, row deletes, and boundary values. For composite unique indexes, test different column combinations and queries filtering on only a subset of keys.

Example before/after evaluation table:

| Metric | Before Unique Index | After Unique Index | Interpretation |
|---|---:|---:|---|
| Lookup by email p95 | 45 ms | 4 ms | Likely using unique seek |
| Inserts per second | 8,000 | 7,500 | Evaluate index maintenance overhead |
| Logical reads per lookup | 120 | 3 | Verify actual plan and cache |
| Duplicate detection | Unprotected by database | Rejected at database | Data integrity enforced |

These numbers are illustrative only. Actual outcomes depend on table size, cache, hardware, index type, key distribution, and workload.

## 11. Common Mistakes

1. **Checking duplicates only in the application:** two concurrent transactions can still insert the same key.
2. **Assuming `UNIQUE` implies `NOT NULL`:** null handling differs across DBMSs; declare nullability explicitly.
3. **Ignoring collations:** strings differing in case or accents may be treated as equal.
4. **Misunderstanding composite unique index scope:** uniqueness applies to the entire key combination.
5. **Assuming a composite unique index serves every query on those columns:** key order governs search capability.
6. **Creating the index before cleaning data:** the operation may fail or the migration may cause downtime.
7. **Overlooking write overhead:** every key modification can increase CPU, I/O, logging, and contention.
8. **Creating redundant unique indexes:** adds unnecessary storage and maintenance overhead.
9. **Assuming online index builds have zero impact:** they still generate locks, logs, I/O, and extra load.
10. **Failing to handle duplicate errors specifically:** the application may mask real failures or retry the wrong error type.

## 12. Pre-Deployment Checklist

- [ ] Clearly defined the business rule and scope of data requiring uniqueness.
- [ ] Chosen constraint vs. unique index according to intent and DBMS capabilities.
- [ ] Specified single vs. composite key, column order, and supported queries.
- [ ] Defined handling for `NULL`, empty strings, collations, and data normalization.
- [ ] Audited existing data and resolved duplicate groups per business rules.
- [ ] Prevented new duplicates from appearing during the migration window.
- [ ] Evaluated build time, locking, I/O, transaction log impact, and replication lag.
- [ ] Tested two concurrent transactions attempting to insert the same key.
- [ ] Verified actual execution plans and cardinality estimates for critical queries.
- [ ] Measured impact on read/write throughput, latency, storage, and maintenance.
- [ ] Implemented dedicated handling for unique violation errors in the application.

Unique indexes are an essential mechanism for enforcing data integrity rules and supplying uniqueness metadata to the query optimizer. Proper design requires specifying key scope, `NULL` behavior, collations, filter predicates, and column order, while accounting for concurrency checks, write costs, and safe migration procedures. Always validate with real data, execution plans, and read/write benchmarks before deploying to achieve both correctness and stable performance.

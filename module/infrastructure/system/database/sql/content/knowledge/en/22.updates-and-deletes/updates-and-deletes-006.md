# DELETE with EXISTS or JOIN by SQL Dialect

`DELETE` removes stored rows from a table. For simple conditions, you only need `WHERE` on the target table itself:

```sql
DELETE FROM messages
WHERE message_status = 'DRAFT';
```

In many real-world problems, however, deleting a row depends on **data in another table**. For example:

- Delete old drafts **belonging to inactive accounts**.
- Delete rows in a junction table when their key appears in a revocation list.
- Delete inactive accounts **only when no related records remain**.
- Delete rows flagged as violations by another audit table.
- Clean up history in batches with predicates spanning the main table and related tables.

Two formulations are widely used:

1. **`DELETE ... WHERE EXISTS (...)`**: deletes a target row if at least one related row satisfies the condition; this pattern is fairly portable across DBMSs.
2. **DELETE with JOIN**: joins the target table with a filter table. Syntax differs substantially: PostgreSQL uses `DELETE ... USING`; MySQL/MariaDB use `DELETE alias FROM target JOIN ...`; SQL Server also has `DELETE alias FROM target JOIN ...`; while Oracle and SQLite commonly use `EXISTS`/subqueries when filtering by another table.

To delete accurately, you must understand **which table gets deleted**, **which relationship determines matching target rows**, the effect of **one-to-many JOINs**, **`NULL`**, **foreign key** constraints, transactions, and production safety.

> All table creation and general hands-on examples below are written for **PostgreSQL**. MySQL, SQL Server, Oracle, and SQLite examples are clearly labeled, use equivalent illustrative table names, and are not meant to run verbatim in a PostgreSQL session. `DELETE` destroys data: use test tables, transactions/rollback, and verified predicates before touching live systems.

## 1. DELETE Modifies Data, Unlike SELECT

Basic structure:

```sql
DELETE FROM target_table
WHERE condition;
```

Where:

- `target_table` is the **table whose rows will be deleted**.
- `WHERE condition` selects qualifying rows.
- Omitting `WHERE` targets **all rows in the target table**, subject to constraints and permissions.
- `DELETE` removes rows; it does not drop the table definition or its indexes.

Compared with:

```sql
SELECT *
FROM target_table
WHERE condition;
```

`SELECT` only reads rows at a point in time. `DELETE` mutates data and can fire triggers, check FKs, write logs, or impact transactions.

**Safety rule:** never start with `DELETE` on important data without confirming the expected row set and recovery plan. Always distinguish between "a query returns the right rows to view" and "a query deletes the right rows inside a transaction."

## 2. Self-Contained Sample Data

Create three PostgreSQL temporary tables:

- `demo_accounts`: accounts with status `ACTIVE` or `INACTIVE`.
- `demo_messages`: account message history.
- `demo_message_flags`: multiple moderation flags that can be attached to the same message.

```sql
CREATE TEMP TABLE demo_accounts (
    account_id INTEGER PRIMARY KEY,
    account_name TEXT NOT NULL,
    account_status TEXT NOT NULL
        CHECK (account_status IN ('ACTIVE', 'INACTIVE'))
);

CREATE TEMP TABLE demo_messages (
    message_id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL
        REFERENCES demo_accounts(account_id),
    message_status TEXT NOT NULL
        CHECK (message_status IN ('DRAFT', 'SENT')),
    created_on DATE NOT NULL,
    body TEXT NOT NULL
);

CREATE TEMP TABLE demo_message_flags (
    flag_id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL
        REFERENCES demo_messages(message_id)
        ON DELETE CASCADE,
    flag_type TEXT NOT NULL
);

INSERT INTO demo_accounts
    (account_id, account_name, account_status)
VALUES
    (1, 'An',   'ACTIVE'),
    (2, 'Bình', 'INACTIVE'),
    (3, 'Chi',  'INACTIVE'),
    (4, 'Dũng', 'ACTIVE'),
    (5, 'Hà',   'INACTIVE');

INSERT INTO demo_messages
    (message_id, account_id, message_status, created_on, body)
VALUES
    (501, 1, 'DRAFT', DATE '2026-08-10', 'Draft by An'),
    (502, 2, 'DRAFT', DATE '2026-08-15', 'Old draft by Binh'),
    (503, 2, 'SENT',  DATE '2026-08-16', 'Sent by Binh'),
    (504, 3, 'DRAFT', DATE '2026-09-15', 'Old draft by Chi'),
    (505, 3, 'DRAFT', DATE '2026-10-15', 'Recent draft by Chi'),
    (506, 4, 'DRAFT', DATE '2026-07-04', 'Old draft by Dung'),
    (507, 2, 'DRAFT', DATE '2026-07-12', 'Another old draft'),
    (508, 3, 'SENT',  DATE '2026-09-01', 'Sent by Chi'),
    (509, 1, 'SENT',  DATE '2026-09-12', 'Sent by An');

INSERT INTO demo_message_flags (flag_id, message_id, flag_type)
VALUES
    (1001, 502, 'SPAM'),
    (1002, 502, 'REVIEW'),
    (1003, 504, 'SPAM'),
    (1004, 505, 'ARCHIVE'),
    (1005, 506, 'SPAM'),
    (1006, 503, 'REVIEW');
```

Accounts table:

| account_id | account_name | account_status |
|---:|---|---|
| 1 | An | ACTIVE |
| 2 | Bình | INACTIVE |
| 3 | Chi | INACTIVE |
| 4 | Dũng | ACTIVE |
| 5 | Hà | INACTIVE |

Messages table:

| message_id | account_id | message_status | created_on |
|---:|---:|---|---|
| 501 | 1 | DRAFT | 2026-08-10 |
| 502 | 2 | DRAFT | 2026-08-15 |
| 503 | 2 | SENT | 2026-08-16 |
| 504 | 3 | DRAFT | 2026-09-15 |
| 505 | 3 | DRAFT | 2026-10-15 |
| 506 | 4 | DRAFT | 2026-07-04 |
| 507 | 2 | DRAFT | 2026-07-12 |
| 508 | 3 | SENT | 2026-09-01 |
| 509 | 1 | SENT | 2026-09-12 |

Message 502 has **two flags** (`SPAM` and `REVIEW`); this lets us observe how a `JOIN` produces **two intermediate result rows**, while a single target row is deleted only once.

Running problem:

> **Delete messages that are still `DRAFT`, created before 2026-10-01, and belong to an `INACTIVE` account.**

From the sample data, the rows to delete are **502, 504, and 507**.

- 502: account 2 is inactive, DRAFT, dated Aug 15.
- 504: account 3 is inactive, DRAFT, dated Sep 15.
- 507: account 2 is inactive, DRAFT, dated Jul 12.
- 505 is kept because, although it's a DRAFT of an inactive account, it was created after the cutoff.
- 501 and 506 are old DRAFTs, but their accounts are still `ACTIVE`.
- 503, 508, 509 are `SENT` and are not deleted under this rule.
- Account 5 has no messages; this illustrates `NOT EXISTS`.

The `DELETE` statements below are **alternative solutions to the same requirement**. When re-running and comparing approaches on the original data, wrap each in a transaction with `ROLLBACK` or recreate the sample tables; do not run deletes sequentially expecting each one to delete the same three rows again.

## 3. Starting with SELECT to Verify the Target Row Set

Before deleting, write a `SELECT` expressing the exact same filter:

```sql
SELECT
    m.message_id,
    m.account_id,
    m.message_status,
    m.created_on,
    a.account_status
FROM demo_messages AS m
JOIN demo_accounts AS a
  ON a.account_id = m.account_id
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND a.account_status = 'INACTIVE'
ORDER BY m.message_id;
```

Result:

| message_id | account_id | message_status | created_on | account_status |
|---:|---:|---|---|---|
| 502 | 2 | DRAFT | 2026-08-15 | INACTIVE |
| 504 | 3 | DRAFT | 2026-09-15 | INACTIVE |
| 507 | 2 | DRAFT | 2026-07-12 | INACTIVE |

A count query helps detect abnormal scope:

```sql
SELECT COUNT(*) AS expected_delete_count
FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM demo_accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  );
-- expected_delete_count = 3
```

If you see more or fewer rows than expected, clarify the predicates before executing.

**Limitation of pre-checks:** a `SELECT` and a `DELETE` run at different instants can see different data if another transaction changes an account's or message's status. Previewing catches logic errors, but **does not automatically create a fixed snapshot**. When strict consistency is required, use transactions, appropriate isolation/locking, and check actually deleted row counts.

## 4. The Most Portable Pattern: DELETE ... WHERE EXISTS

`EXISTS (subquery)` evaluates to **TRUE if the subquery returns at least one row**. It does not require the subquery to return exactly one row, nor does it care about the value of `SELECT 1`. General pattern:

```sql
DELETE FROM target_table AS t
WHERE other_target_conditions
  AND EXISTS (
      SELECT 1
      FROM related_table AS r
      WHERE r.foreign_key = t.primary_key
        AND related_conditions
  );
```

### 4.1. Deleting Old Drafts of Inactive Accounts

PostgreSQL:

```sql
DELETE FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM demo_accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  )
RETURNING
    m.message_id, m.account_id, m.message_status, m.created_on;
```

Run against the untouched sample data, three rows are deleted: **502, 504, 507**.

Reading the semantics part by part:

1. `DELETE FROM demo_messages AS m`: **only rows of `demo_messages` are direct targets**.
2. `m.message_status = 'DRAFT'`: leaves sent messages untouched.
3. `m.created_on < DATE '2026-10-01'`: picks drafts strictly before Oct 1; excludes Oct 1 itself.
4. `EXISTS (...)`: deletes only when a linked account `a` exists.
5. `a.account_id = m.account_id`: the **correlation predicate** tying the subquery to the current message.
6. `a.account_status = 'INACTIVE'`: the linked account must be inactive.
7. `RETURNING`: PostgreSQL returns deleted row fields for verification; do not rely on returned order without explicit sorting.

For syntax easier to adapt across DBMSs, omit `AS` on the target alias and omit `RETURNING`:

```sql
DELETE FROM demo_messages
WHERE message_status = 'DRAFT'
  AND created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM demo_accounts a
      WHERE a.account_id = demo_messages.account_id
        AND a.account_status = 'INACTIVE'
  );
```

**Note:** `DATE 'yyyy-mm-dd'` literals, target-table aliasing rules, and returning-row support still vary by DBMS; SQL Server/MySQL/SQLite may require adjusting date literals or detailed syntax. What is broadly portable is the **`WHERE EXISTS` structure**, not a guarantee that one exact statement runs verbatim everywhere.

### 4.2. Why Does EXISTS Fit One-to-Many Relationships?

Suppose a message has two flags in `demo_message_flags`. Requirement: "Delete all DRAFT messages flagged as `SPAM` or `REVIEW`."

```sql
DELETE FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND EXISTS (
      SELECT 1
      FROM demo_message_flags AS f
      WHERE f.message_id = m.message_id
        AND f.flag_type IN ('SPAM', 'REVIEW')
  )
RETURNING m.message_id;
```

On the sample data: **502, 504, 506**. The two flags on 502 do not make it get "deleted twice"; `EXISTS` simply answers **whether or not** a matching related row exists.

With an `EXISTS` subquery:

- `SELECT 1` does not mean "must return only one row." It is an arbitrary dummy expression; `EXISTS` only tests row presence.
- `EXISTS` does not count flags, does not need `DISTINCT`, and does not depend on how many flag rows match.
- The optimizer can execute it as a **semi-join** or another plan rather than literally running the subquery from scratch row by row.

### 4.3. The Correlation Predicate Is the Most Critical Piece

Dangerous mistake:

```sql
-- WRONG: fails to link account a to message m.
DELETE FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND EXISTS (
      SELECT 1
      FROM demo_accounts AS a
      WHERE a.account_status = 'INACTIVE'
  );
```

Because **at least one `INACTIVE` account exists anywhere in the table**, `EXISTS` evaluates to true for **every DRAFT message**, even those of `ACTIVE` accounts. It would delete 501 and 506 unintentionally.

The fix is adding the **mandatory correlation predicate**:

```sql
WHERE a.account_id = m.account_id
  AND a.account_status = 'INACTIVE'
```

In multi-tenant systems, the link may require **both `tenant_id` and `account_id`**. Omitting the tenant key lets the delete inspect account status from another tenant, creating data and authorization bugs.

### 4.4. Multiple Related Conditions

You can require both an inactive account **and** a flag on the message using two `EXISTS` clauses:

```sql
SELECT m.message_id
FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM demo_accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  )
  AND EXISTS (
      SELECT 1
      FROM demo_message_flags AS f
      WHERE f.message_id = m.message_id
        AND f.flag_type = 'SPAM'
  )
ORDER BY m.message_id;
-- 502, 504.
```

This is a **verification SELECT**. Once the conditions match business rules, swap `SELECT ... FROM demo_messages m` for `DELETE FROM demo_messages m` (with `RETURNING` in PostgreSQL). Splitting into two `EXISTS` clauses clearly expresses the requirement: there must be both an inactive account and at least one SPAM flag.

## 5. DELETE ... WHERE NOT EXISTS: Deleting When No Related Rows Exist

`NOT EXISTS` is true when the subquery **returns zero rows**.

Example: "Delete `INACTIVE` accounts that have no messages at all."

```sql
DELETE FROM demo_accounts AS a
WHERE a.account_status = 'INACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM demo_messages AS m
      WHERE m.account_id = a.account_id
  )
RETURNING a.account_id, a.account_name;
```

On the initial sample data, only **account 5 (Hà)** is deleted.

Why is this pattern safer than checking status alone?

- Accounts 2 and 3 are `INACTIVE`, yet **still have messages**.
- `NOT EXISTS` preserves those accounts.
- Account 5 is `INACTIVE` and **has no messages**, so it is selected.
- Accounts 1 and 4 are `ACTIVE`, so they are not deleted.

### 5.1. NOT EXISTS and NULL

Compare with:

```sql
DELETE FROM demo_accounts
WHERE account_id NOT IN (
    SELECT account_id
    FROM demo_messages
);
```

This snippet is **missing the `INACTIVE` condition**, so it does not match the requirement. Moreover, if the `NOT IN` subquery returns any SQL `NULL`, comparisons yield `UNKNOWN` and unexpectedly skip rows.

In the **sample table**, `demo_messages.account_id` is declared `NOT NULL` so no `NULL` appears there; however, in staging or un-constrained history tables, the `NULL` hazard is very real.

For "has no related rows," `NOT EXISTS` expresses the relationship directly:

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM child AS c
    WHERE c.parent_id = parent.id
)
```

### 5.2. Having No Child Rows in a Snapshot Is Not a Permanent Guarantee

In concurrent environments, after `NOT EXISTS` inspects the current set, another transaction can insert a related record. Foreign keys, locks, and isolation levels govern what is permitted. Never run `SELECT NOT EXISTS` and then delete seconds later in a separate statement without accounting for concurrent writes.

Keeping the condition inside **the same `DELETE` statement** lets the DBMS enforce statement-level semantics, though it does not replace a full concurrency strategy across workflows.

## 6. PostgreSQL: DELETE ... USING

PostgreSQL provides a syntax to bring related tables into a delete via `USING`:

```sql
DELETE FROM target_table AS t
USING related_table AS r
WHERE t.key = r.key
  AND other_conditions;
```

`USING` brings related tables into `DELETE`'s filtering scope. It resembles a JOIN in `SELECT` queries, yet **only the table named after `DELETE FROM` is the direct deletion target**.

### 6.1. Same Problem Written with USING

```sql
DELETE FROM demo_messages AS m
USING demo_accounts AS a
WHERE a.account_id = m.account_id
  AND a.account_status = 'INACTIVE'
  AND m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
RETURNING m.message_id, m.account_id;
```

Run on the initial data, this deletes **502, 504, 507**, identical to `WHERE EXISTS`.

How to read it:

- `DELETE FROM demo_messages AS m`: target table is `demo_messages`.
- `USING demo_accounts AS a`: auxiliary table for filter predicates.
- `a.account_id = m.account_id`: join predicate linking target and auxiliary table.
- The remaining three predicates restrict the rows deleted.

PostgreSQL's `USING` **does not mean** "also delete from `demo_accounts`." Unless an FK cascade applies, account rows stay intact after messages are deleted. Indirect changes to other tables happen only from declared FKs or triggers, never merely because a table appears in `USING`.

### 6.2. Multi-Table USING

Example deleting old drafts belonging to inactive accounts **and** flagged as SPAM:

```sql
DELETE FROM demo_messages AS m
USING demo_accounts AS a,
      demo_message_flags AS f
WHERE a.account_id = m.account_id
  AND f.message_id = m.message_id
  AND a.account_status = 'INACTIVE'
  AND f.flag_type = 'SPAM'
  AND m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
RETURNING m.message_id;
```

Result on sample data: **502, 504**.

An equivalent query can be written with one `EXISTS` joining `a` and `f`, or two separate `EXISTS` clauses. Use whichever expresses the business rule most clearly.

### 6.3. Risk of Missing Join Conditions in USING

The snippet below is dangerous:

```sql
-- WRONG: missing a.account_id = m.account_id relationship.
DELETE FROM demo_messages AS m
USING demo_accounts AS a
WHERE a.account_status = 'INACTIVE'
  AND m.message_status = 'DRAFT';
```

If any inactive account exists anywhere, the cross-combination matches every `DRAFT` message **regardless of owner**. Missing a JOIN predicate in `DELETE` is far worse than in `SELECT`: the consequence is data deletion.

When listing multiple tables in `USING`, verify every table is linked on the **right keys** and test the exact row set with an equivalent `SELECT`.

## 7. What If One Target Row Matches Multiple Joined Rows?

In the sample data, message 502 has two rows in `demo_message_flags`:

```sql
SELECT m.message_id, f.flag_id, f.flag_type
FROM demo_messages AS m
JOIN demo_message_flags AS f
  ON f.message_id = m.message_id
WHERE m.message_id = 502
ORDER BY f.flag_id;
```

Result:

| message_id | flag_id | flag_type |
|---:|---:|---|
| 502 | 1001 | SPAM |
| 502 | 1002 | REVIEW |

The `SELECT JOIN` produces **two rows**. Yet a `DELETE` on `demo_messages` matching multiple auxiliary rows **does not delete the same target row twice**.

PostgreSQL:

```sql
DELETE FROM demo_messages AS m
USING demo_message_flags AS f
WHERE f.message_id = m.message_id
  AND f.flag_type IN ('SPAM', 'REVIEW')
  AND m.message_status = 'DRAFT'
RETURNING m.message_id;
```

Target row 502 appears only once among **deleted rows**, despite having two matching flags. Deleted IDs on the sample data are **502, 504, 506**.

**Important:** if a `JOIN` is used to compute or update values from auxiliary rows, multiple matches cause ambiguity or multiply intermediate results. For `DELETE`, "one target row deleted once" still does not excuse skipping cardinality checks, especially when counting rows via a `SELECT JOIN`.

To preview the true **count of messages to be deleted**, avoid:

```sql
SELECT COUNT(*)
FROM demo_messages AS m
JOIN demo_message_flags AS f
  ON f.message_id = m.message_id
WHERE f.flag_type IN ('SPAM', 'REVIEW')
  AND m.message_status = 'DRAFT';
```

Because message 502 has two flags, `COUNT(*)` **double-counts**. Use `COUNT(DISTINCT m.message_id)` or `COUNT(*)` filtered with `EXISTS`:

```sql
SELECT COUNT(*) AS target_rows
FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND EXISTS (
      SELECT 1
      FROM demo_message_flags AS f
      WHERE f.message_id = m.message_id
        AND f.flag_type IN ('SPAM', 'REVIEW')
  );
-- 3
```

**Section takeaway:** `JOIN` can produce multiple matching pairs, whereas `EXISTS` directly expresses "at least one match suffices" and prevents inflated preview counts.

## 8. Comparing EXISTS and JOIN for DELETE Operations

| Aspect | `DELETE ... WHERE EXISTS` | `DELETE` with JOIN/`USING` |
|---|---|---|
| Intent | Delete if a related row **exists** | Delete rows matching join conditions |
| DBMS portability | Relatively high; minor dialect details still vary | Varies sharply across PostgreSQL/MySQL/SQL Server |
| One-to-many relationships | No extra rows created during existence check | Intermediate join can produce multiple rows per target |
| Risk of forgetting correlation | Yes; can broaden deletion excessively | Yes; missing `ON`/`WHERE` join creates a cross join |
| Multiple auxiliary tables | Yes, via multiple `EXISTS` or JOIN inside subquery | Yes, where dialect supports it |
| Readability for "at least one" rules | Usually very clear | Can be verbose or produce unnecessary combinations |
| Performance | Depends on optimizer, indexes, statistics, and data | Also depends on optimizer; not automatically faster |
| Which table gets deleted? | Table after `DELETE FROM` | Depends on target syntax; notably MySQL supports multi-table delete |

There is no universal law that `EXISTS` is always faster than `JOIN` or vice versa. Optimizers frequently transform `EXISTS` into a semi-join or produce equivalent plans. Because `DELETE` is a high-impact write operation, **clarity of target and row set matters far more than saving a few characters of SQL**.

## 9. MySQL/MariaDB: DELETE with JOIN

MySQL and MariaDB support **multi-table DELETE** syntax. To delete rows from **one target table** based on a JOIN, the typical form is:

```sql
DELETE target_alias
FROM target_table AS target_alias
JOIN related_table AS related_alias
  ON related_alias.key = target_alias.key
WHERE conditions;
```

### 9.1. Equivalent Example in MySQL/MariaDB

Assuming tables `messages` and `accounts` with matching columns:

```sql
-- MySQL / MariaDB
DELETE m
FROM messages AS m
INNER JOIN accounts AS a
  ON a.account_id = m.account_id
WHERE a.account_status = 'INACTIVE'
  AND m.message_status = 'DRAFT'
  AND m.created_on < '2026-10-01';
```

`DELETE m` specifies the **target table alias to delete from**. `FROM messages AS m INNER JOIN accounts AS a` forms the matching relation. `accounts` is not deleted merely for appearing after `JOIN`.

A common MySQL syntax variant looks like:

```sql
DELETE FROM m
USING messages AS m
INNER JOIN accounts AS a
  ON a.account_id = m.account_id
WHERE a.account_status = 'INACTIVE'
  AND m.message_status = 'DRAFT'
  AND m.created_on < '2026-10-01';
```

**Do not confuse the two dialects**:

- PostgreSQL: `DELETE FROM messages AS m USING accounts AS a WHERE ...`.
- MySQL/MariaDB: `DELETE m FROM messages AS m JOIN accounts AS a ON ... WHERE ...` or `DELETE FROM m USING ...`.

Both use the keyword `USING`, yet their grammars differ and cannot be swapped mechanically. MySQL's `DELETE FROM m USING ...` lists **target table/alias names** first, rather than placing an auxiliary table directly after `USING` like PostgreSQL.

### 9.2. MySQL Can Delete from Multiple Tables in One Statement

MySQL/MariaDB also allow listing **multiple target aliases**:

```sql
-- MySQL/MariaDB: syntax illustration; DO NOT run on live data.
DELETE m, f
FROM messages AS m
JOIN message_flags AS f ON f.message_id = m.message_id
WHERE m.message_status = 'DRAFT'
  AND f.flag_type = 'SPAM';
```

Unlike the previous example, this requests deleting rows from both `messages` **and** `message_flags`, subject to matches and constraints. It can run into foreign-key check-order issues when two tables have a parent–child link, and you especially shouldn't delete both arbitrarily when `ON DELETE CASCADE` is already designed in.

This lesson focuses primarily on **deleting one target table based on conditions in another table**. When cleaning up related data, analyze FKs and safe deletion plans rather than listing every alias after `DELETE`.

### 9.3. ORDER BY / LIMIT Restrictions on Multi-Table DELETE

In MySQL, **single-table DELETE** syntax can support `ORDER BY` and `LIMIT`:

```sql
-- MySQL: example deleting a limited number of rows from one table.
DELETE FROM messages
WHERE message_status = 'DRAFT'
ORDER BY message_id
LIMIT 100;
```

However, **multi-table DELETE** forms like `DELETE m FROM ... JOIN ...` do not support `ORDER BY`/`LIMIT` in the same way. For batch deletes with JOIN predicates, select target keys via an appropriate step/query (accounting for MySQL's restriction on reading and modifying the same table) or use transactions and orchestration. Never append `LIMIT 100` to a multi-table DELETE assuming it is portable.

Even when MySQL deletes in order in single-table form, `ORDER BY` is not a harmless way to grab "any 100 rows." Choose a meaningful sort key, record results, and manage concurrent writers.

### 9.4. MySQL and MariaDB Differ on Several Features

Both share substantial syntax, yet have diverged independently. `RETURNING` support, lock handling, privileges, optimizers, transaction/storage engine defaults, and `ORDER BY/LIMIT` behavior can vary by version. When using MariaDB, consult MariaDB documentation for your exact version rather than assuming modern MySQL behavior.

## 10. SQL Server: DELETE alias FROM ... JOIN ...

T-SQL has a form visually similar to MySQL, yet it is **SQL Server syntax**:

```sql
-- SQL Server, assuming dbo.messages and dbo.accounts exist.
DELETE m
FROM dbo.messages AS m
INNER JOIN dbo.accounts AS a
  ON a.account_id = m.account_id
WHERE a.account_status = 'INACTIVE'
  AND m.message_status = 'DRAFT'
  AND m.created_on < CONVERT(date, '2026-10-01', 23);
```

In this example:

- `DELETE m`: selects alias `m` as the target.
- `FROM dbo.messages AS m INNER JOIN ...`: defines the joined source.
- `WHERE`: filters across both target and auxiliary tables.

This is a standard SQL Server pattern, though you must not assume MySQL and SQL Server share identical semantics across all deletion constructs.

### 10.1. OUTPUT DELETED: Retrieving Deleted Data in T-SQL

In SQL Server, use `OUTPUT DELETED...` to return columns of deleted rows:

```sql
-- SQL Server
DELETE m
OUTPUT DELETED.message_id,
       DELETED.account_id
FROM dbo.messages AS m
INNER JOIN dbo.accounts AS a
  ON a.account_id = m.account_id
WHERE a.account_status = 'INACTIVE'
  AND m.message_status = 'DRAFT'
  AND m.created_on < CONVERT(date, '2026-10-01', 23);
```

`DELETED` is SQL Server's logical pseudo-table capturing deleted target rows at the relevant stage of execution. `OUTPUT` syntax differs from PostgreSQL's `RETURNING` and has its own restrictions regarding triggers and output targets.

Do not treat `OUTPUT DELETED` as a long-term backup mechanism; when reliable delete history is required, design an audit table or logging mechanism inside the same transaction.

### 10.2. DELETE TOP (N) Does Not Guarantee Order

SQL Server supports `TOP` in `DELETE`:

```sql
-- SQL Server: does not specify which 100 rows using TOP alone.
DELETE TOP (100)
FROM dbo.messages
WHERE message_status = 'DRAFT';
```

`TOP (100)` bounds the row count, yet **does not order which 100 rows are picked**. To delete the lowest `message_id` or oldest dates, select keys with `ORDER BY` inside a CTE or subquery first, then delete matching those keys.

In SQL Server, a common pattern uses a CTE selecting `TOP (100) ... ORDER BY ...` and then `DELETE` by key, or stages batch keys in a table variable/temp table. Check plans and write contention before running on large tables.

### 10.3. When the Condition Is Purely Existence, EXISTS Is Still Great

```sql
-- SQL Server, without needing DELETE JOIN.
DELETE FROM dbo.messages
WHERE message_status = 'DRAFT'
  AND created_on < CONVERT(date, '2026-10-01', 23)
  AND EXISTS (
      SELECT 1
      FROM dbo.accounts AS a
      WHERE a.account_id = dbo.messages.account_id
        AND a.account_status = 'INACTIVE'
  );
```

This is why `WHERE EXISTS` is often the best starting point for cross-DBMS SQL: it focuses on **existence semantics** rather than engine-specific `DELETE JOIN` syntax.

## 11. Oracle Database: Prefer EXISTS or Subqueries

Across mainstream Oracle Database versions, the portable pattern is `DELETE FROM ... WHERE EXISTS (...)`. Never copy PostgreSQL's `DELETE FROM ... USING` or MySQL/SQL Server's `DELETE alias FROM ... JOIN ...` verbatim into Oracle.

```sql
-- Oracle Database: MESSAGES and ACCOUNTS have matching columns.
DELETE FROM messages m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM accounts a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  );
```

`DELETE FROM messages m` aliases the target table in Oracle style (no `AS` keyword needed). The correlation predicate remains `a.account_id = m.account_id`.

### 11.1. When Deletion Depends on Multiple Tables

Oracle supports subqueries containing `JOIN`:

```sql
-- Oracle: delete DRAFT messages flagged as SPAM.
DELETE FROM messages m
WHERE m.message_status = 'DRAFT'
  AND EXISTS (
      SELECT 1
      FROM message_flags f
      WHERE f.message_id = m.message_id
        AND f.flag_type = 'SPAM'
  );
```

Oracle supports deleting through certain **key-preserved** views or inline views subject to view-updatability rules. However, for "delete target rows by existence in an auxiliary table," `EXISTS` is clearer and less sensitive to updatable-view constraints.

### 11.2. RETURNING Differs from PostgreSQL

Oracle supports `DELETE ... RETURNING ... INTO` in appropriate bind contexts, usually via PL/SQL or client drivers. It is **not** PostgreSQL's `RETURNING message_id` result-set style.

When an Oracle program needs the deleted row count, use the driver's affected-rows API or `SQL%ROWCOUNT`, plus Oracle-appropriate audit/returning mechanisms. Never rely on PostgreSQL syntax when writing JDBC for Oracle.

## 12. SQLite: DELETE with EXISTS, No Common DELETE JOIN Form

SQLite supports `DELETE` with `WHERE` and `EXISTS`:

```sql
-- SQLite: assumes messages and accounts share the same column names.
DELETE FROM messages
WHERE message_status = 'DRAFT'
  AND created_on < '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM accounts AS a
      WHERE a.account_id = messages.account_id
        AND a.account_status = 'INACTIVE'
  );
```

There is no multi-table `DELETE m FROM messages m JOIN accounts ...` as in MySQL/T-SQL, nor `DELETE FROM messages USING accounts ...` as in PostgreSQL.

### 12.1. Dates in SQLite Must Be Formatted Consistently

SQLite typically stores dates and timestamps as **TEXT, INTEGER, or REAL**, lacking native standalone `DATE`/`TIMESTAMPTZ` types like PostgreSQL. The example above assumes `created_on` uses consistent ISO-8601 `YYYY-MM-DD` strings so lexicographical ordering matches chronological order.

If data contains `DD/MM/YYYY` or mixed offsets, text comparisons will be wrong; normalize formats and use appropriate date/time functions before deleting.

### 12.2. RETURNING and LIMIT Depend on Version and Build Flags

Starting in **3.35.0**, SQLite supports `RETURNING` on `DELETE`:

```sql
-- SQLite 3.35.0+, assuming matching tables and data.
DELETE FROM messages
WHERE message_status = 'DRAFT'
RETURNING message_id, account_id;
```

SQLite supports direct `ORDER BY`/`LIMIT` in `DELETE` only when compiled with `SQLITE_ENABLE_UPDATE_DELETE_LIMIT`. Never assume that syntax works on every embedded SQLite build.

Even when `DELETE ... ORDER BY ... LIMIT` is enabled, `RETURNING` output order does not necessarily mirror the `DELETE` `ORDER BY`. For deterministic batches, select keys in an ordered subquery and delete by key, verifying behavior on your target version.

### 12.3. Enable Foreign Key Enforcement When Needed

In SQLite, foreign key enforcement must be configured on **each connection** according to version and application policy. Do not rely on `REFERENCES` in the schema to assume every connection enforces cascade or restrict automatically. Check `PRAGMA foreign_keys` and the application environment before running data cleanup.

## 13. Dialect Syntax Summary Table

For the same rule—"delete old DRAFT messages of INACTIVE accounts"—common patterns are:

| DBMS | Syntax Pattern | Notes |
|---|---|---|
| **PostgreSQL** | `DELETE FROM messages m USING accounts a WHERE ...` | `USING` brings auxiliary tables into scope; deletes target table |
| **MySQL / MariaDB** | `DELETE m FROM messages m JOIN accounts a ON ... WHERE ...` | Supports multi-table DELETE; list target alias explicitly |
| **SQL Server** | `DELETE m FROM dbo.messages m JOIN dbo.accounts a ON ... WHERE ...` | Supports `OUTPUT DELETED` |
| **Oracle Database** | `DELETE FROM messages m WHERE EXISTS (SELECT 1 FROM accounts a WHERE ...)` | Common correlated pattern; separate RETURNING syntax |
| **SQLite** | `DELETE FROM messages WHERE EXISTS (SELECT 1 FROM accounts a WHERE ...)` | No MySQL-style DELETE JOIN; RETURNING depends on version |

The **`EXISTS` pattern** works across all five systems once aliases, literals, types, and result-returning clauses are adapted to the DBMS. It is usually the strongest choice for expressing business logic cleanly before optimizing.

## 14. FOREIGN KEY and ON DELETE: Deleting the Target Can Affect Other Tables

`DELETE` cannot be separated from relational schema design.

In the sample data:

```text
demo_accounts (parent)
      |
      | demo_messages.account_id REFERENCES demo_accounts.account_id
      v
demo_messages (child)
      |
      | demo_message_flags.message_id REFERENCES demo_messages.message_id
      |                         ON DELETE CASCADE
      v
demo_message_flags (child of messages)
```

We defined:

```sql
message_id INTEGER NOT NULL
    REFERENCES demo_messages(message_id)
    ON DELETE CASCADE
```

so deleting message 502 **also deletes flag rows 1001 and 1002 via FK cascade**. Deleting message 504 deletes flag 1003. This is an **indirect FK side effect**, not because `DELETE` targeted `demo_message_flags`.

### 14.1. What If the FK Has No CASCADE?

If `message_flags` references `messages` with `RESTRICT`/`NO ACTION` per DBMS rules, attempting to delete a flagged message will be **rejected**.

Business options:

- Do not delete messages that still have flags.
- Delete eligible child rows first, then delete the parent inside one transaction.
- Use `ON DELETE CASCADE` if deleting children alongside the parent is an accepted rule.
- Use **soft delete** if history/audit must be retained.

Never change an FK to `CASCADE` merely because `DELETE` threw an error; assess data consequences and retention policy first.

### 14.2. Deleting a Parent Account Can Be Blocked

`demo_messages` references `demo_accounts` **without `ON DELETE CASCADE`**. Therefore, deleting account 2 while messages still exist is blocked by default FK checks rather than wiping all its messages.

The `NOT EXISTS` pattern in section 5 picks account 5 because it **has no messages**, aligning with this constraint. In production systems, even if an earlier `SELECT NOT EXISTS` shows an empty account, the DBMS foreign key remains essential protection against another transaction inserting a child row concurrently.

### 14.3. Triggers and Delete History

A `BEFORE DELETE`/`AFTER DELETE` trigger can enforce extra checks or write logs. `DELETE` may remove fewer rows or be rejected depending on triggers and DBMS. Thus preview `SELECT` counts may not match actual affected counts in every schema.

If tables have auditing, soft deletion, temporal/history tables, or replication, evaluate downstream impacts; valid syntax alone does not prove compliance with data retention rules.

## 15. Pre-Check, Transactional Delete, and Reconciliation

In PostgreSQL, a safe test workflow starts a transaction, inspects via `DELETE ... RETURNING`, and runs **`ROLLBACK`** while verifying.

```sql
BEGIN;

-- Step 1: preview expected set.
SELECT
    m.message_id, m.account_id, m.created_on
FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1 FROM demo_accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  )
ORDER BY m.message_id;

-- Step 2: execute with the exact same condition.
DELETE FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1 FROM demo_accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  )
RETURNING m.message_id, m.account_id;

-- Step 3: use ROLLBACK only for practice tests.
ROLLBACK;
```

This is a test example. To persist **real** changes, operational workflows must verify permissions, snapshots, row counts, and FK impacts, and replace `ROLLBACK` with `COMMIT` under proper approval.

**Never run `COMMIT` after `ROLLBACK` expecting the earlier operation to be saved.** Deletes inside a rolled-back transaction no longer exist once rolled back.

### 15.1. Beware of the SELECT-Then-DELETE Cycle

An application might:

1. `SELECT` the list of IDs to delete.
2. Ask the user for confirmation.
3. Run `DELETE WHERE id IN (...)` minutes later.

During that wait, some IDs may change status or become referenced elsewhere. If deletion depends on current state, `DELETE` must **re-verify predicates** on source tables or use proper locking/versioning—never rely solely on a stale ID list.

### 15.2. Counting Actually Deleted Rows

PostgreSQL uses `RETURNING` for IDs; SQL Server uses `OUTPUT DELETED`; MySQL/SQLite/Oracle have affected-row APIs and version-specific result mechanisms.

Reconcile:

- Expected row count.
- Target rows actually deleted.
- Child row impact from cascades/triggers.
- Remaining row count after the operation, if needed.
- Audit/correlation ID of the delete request.

A non-error SQL execution **does not prove** the expected number of rows were deleted: overly strict predicates or prior deletion can leave 0 rows deleted.

## 16. Batch Deletes to Avoid Oversized Transactions

Deleting millions of records in a single statement increases pressure on WAL/redo/undo logs, locks, replication lag, VACUUM/garbage collection, temp resources, and transaction duration. One remedy is **small batches** with deterministic ordering.

PostgreSQL **has no direct `DELETE ... LIMIT 100` clause** like MySQL's single-table delete. Instead, pick keys in a CTE and delete by key.

### 16.1. PostgreSQL: Batching via a Key-Selecting CTE

```sql
WITH victims AS (
    SELECT m.message_id
    FROM demo_messages AS m
    WHERE m.message_status = 'DRAFT'
      AND m.created_on < DATE '2026-10-01'
      AND EXISTS (
          SELECT 1
          FROM demo_accounts AS a
          WHERE a.account_id = m.account_id
            AND a.account_status = 'INACTIVE'
      )
    ORDER BY m.message_id
    LIMIT 2
)
DELETE FROM demo_messages AS m
USING victims AS v
WHERE m.message_id = v.message_id
RETURNING m.message_id;
```

On the untouched sample data, the first batch selects **502 and 504** in ascending ID order and deletes those two messages. Running a subsequent batch against the committed state continues with ID 507.

Note:

- `ORDER BY` sits inside the **key-selection query**, not the output order of `DELETE ... RETURNING`.
- Never run an unbounded loop without a stop condition and resource limits.
- To track progress, use actual deleted row counts and commit per policy.
- Source-table state changes between batches can shift eligible keys; define a policy for newly qualifying rows.

### 16.2. Multi-Worker Cleanup: SKIP LOCKED

In PostgreSQL, you can consider locking selected rows:

```sql
WITH victims AS (
    SELECT m.message_id
    FROM demo_messages AS m
    WHERE m.message_status = 'DRAFT'
      AND m.created_on < DATE '2026-10-01'
    ORDER BY m.message_id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
DELETE FROM demo_messages AS m
USING victims AS v
WHERE m.message_id = v.message_id
RETURNING m.message_id;
```

`SKIP LOCKED` helps multiple workers avoid waiting on the same target rows, yet it **does not provide a globally consistent snapshot** and skips locked rows. The shortened example omits the account check; if real requirements depend on accounts, keep `EXISTS` inside key selection or re-verify conditions in the DELETE step.

When guaranteeing a consistent delete policy while related data changes, analyze isolation levels, row locking, lock ordering, and retries. This is concurrency design, not just adding `SKIP LOCKED` for speed.

### 16.3. Batching Limits by Dialect

| DBMS | Common Approach |
|---|---|
| PostgreSQL | CTE/subquery selecting keys with `LIMIT`, then `DELETE ... USING` or `WHERE ... IN` |
| MySQL | `DELETE FROM t WHERE ... ORDER BY ... LIMIT n` for single-table form; multi-table JOIN needs another strategy |
| SQL Server | `TOP (n)` limits rows, but does not guarantee order without selecting keys via subquery/CTE |
| Oracle | Select keys in a subquery with `FETCH FIRST`/`ROWNUM` by version, then delete by key |
| SQLite | Direct `ORDER BY/LIMIT` in DELETE depends on compile options; select keys in a subquery for portability |

Batching controls resources but introduces trade-offs: transaction loop overhead, shifting data between batches, and replication lag if deleting too fast. Tune batch size and pacing from real metrics.

## 17. Indexes and Performance with EXISTS/JOIN

To locate target rows efficiently, the DBMS evaluates both sides:

- **Target table**: which rows satisfy status/date filters?
- **Related table**: do matching account/flag rows exist?

For the example:

```sql
DELETE FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM demo_accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  );
```

useful indexes on large tables might include:

```sql
-- PostgreSQL: examples to evaluate against real workloads.
CREATE INDEX idx_demo_messages_status_date_account
ON demo_messages (message_status, created_on, account_id);

CREATE INDEX idx_demo_flags_message
ON demo_message_flags (message_id);
```

- `demo_accounts` already has PK `account_id`, providing ID lookup.
- `demo_messages(message_status, created_on, account_id)` can help filter by status and date cutoff depending on selectivity.
- `demo_message_flags(message_id)` supports `EXISTS` checks per message and FK cascade lookups when deleting messages.
- If queries frequently ask "does this account have any messages?", an index on `demo_messages(account_id)` or one leading with `account_id` may be better than the column order in the first example.

Do not add every index above blindly. Every index consumes storage and slows writes/deletes, and the optimizer may ignore it on small tables or low-selectivity predicates.

### 17.1. Foreign Keys Do Not Always Auto-Create Child Indexes

PostgreSQL indexes PK/UNIQUE constraints on the referenced side, yet **does not automatically index FK columns on child tables**. When deleting a parent row, checking or cascading to child rows needs to locate referencing rows; child-side FK indexes are often worth considering.

With millions of `message_flags`, lacking an index on `message_id` can make cascading message deletes very slow.

### 17.2. Never Claim EXISTS Is Always Faster Than JOIN

`EXISTS` can be planned as a semi-join; `DELETE ... USING` can also be planned efficiently. Which runs faster depends on:

- Target and related table sizes.
- Match ratio and multiplicity of related rows.
- Indexes, statistics, and data distribution.
- How the engine executes DELETE, triggers, and FKs.
- Locking, logging, and transaction overhead.

Measure with `EXPLAIN` in a representative environment. Never treat a faster `SELECT` join as proof that `DELETE` join will be faster, since deletion also mutates data and checks constraints.

### 17.3. EXPLAIN in PostgreSQL

```sql
EXPLAIN
DELETE FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM demo_accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  );
```

`EXPLAIN` without `ANALYZE` only shows the **estimated plan**. With `EXPLAIN ANALYZE`, PostgreSQL **actually executes** the `DELETE`. To measure on recoverable data, wrap in a controlled transaction with `ROLLBACK`, keeping in mind triggers, sequences, and external side effects may not roll back like row changes.

Never run `EXPLAIN ANALYZE DELETE` directly on production tables without a safety plan.

## 18. Permissions and Tenant Scope

A `DELETE` can have technically valid join predicates yet violate authorization scope if it omits the tenant key.

Suppose tables use composite keys:

```text
messages(tenant_id, message_id, account_id, ...)
accounts(tenant_id, account_id, account_status, ...)
```

If the same `account_id = 2` exists in two tenants, this predicate is **insufficient**:

```sql
-- Wrong if account_id is only unique WITHIN each tenant.
a.account_id = m.account_id
```

Include the full composite key:

```sql
a.tenant_id = m.tenant_id
AND a.account_id = m.account_id
```

And if executing on behalf of a specific tenant, restrict the target table to the **authenticated/authorized** tenant:

```sql
-- PostgreSQL, structural example assuming tenant_id exists.
DELETE FROM messages AS m
WHERE m.tenant_id = :authorized_tenant_id
  AND m.message_status = 'DRAFT'
  AND EXISTS (
      SELECT 1
      FROM accounts AS a
      WHERE a.tenant_id = m.tenant_id
        AND a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  );
```

`:authorized_tenant_id` is an application parameter placeholder, **not a built-in SQL variable syntax across all tools**. Its value must come from server-side authorization context, never blindly trusting a client-supplied tenant ID.

Tenant isolation should be backed by composite keys/constraints and authorization policies or row-level security where used. `EXISTS` or `JOIN` does not replace access control.

## 19. Hard DELETE or Soft Delete?

`DELETE` physically removes rows according to DBMS behavior. Applications required to keep activity logs, invoices, disputes, or audit evidence often cannot allow hard deletes.

An alternative strategy is **soft delete**:

```sql
-- Hypothetical example assuming messages has a deleted_at column.
UPDATE messages AS m
SET deleted_at = CURRENT_TIMESTAMP
WHERE m.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  );
```

This does not remove rows; it marks them deleted per application rules. However, soft deletes bring their own requirements:

- Do default queries filter `deleted_at IS NULL`?
- Should `UNIQUE` constraints still apply to soft-deleted records?
- How are FKs and historical reports handled?
- Who may restore or hard-delete after retention expires?
- Is data actually purged when retention periods end?

Never pick soft delete merely to dodge FK errors. Follow data governance, security, and business policies.

## 20. Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Forgetting `WHERE` | Can delete every row in target table | Always specify target scope and preview first |
| Forgetting `a.id = m.account_id` in `EXISTS` | Existence of any auxiliary row deletes wide target sets | Write explicit correlation predicate |
| Missing a `JOIN` predicate in `USING` | Cartesian match, unintended broad deletion | Verify all join keys |
| Using `COUNT(*)` on a 1-to-many JOIN to estimate target count | Double-counts multi-flagged messages | Use `COUNT(DISTINCT target.pk)` or `EXISTS` |
| Confusing PostgreSQL `USING` with MySQL | Syntax errors, wrong target table | Write for the exact dialect |
| Assuming tables in `USING`/`JOIN` are all deleted | Misunderstands mutated scope | Identify alias after `DELETE`; check FKs/triggers separately |
| Trying MySQL `DELETE ... JOIN` on Oracle/SQLite | Syntax error | Use `WHERE EXISTS` |
| Deleting parent with children while ignoring FKs | DELETE fails or triggers unexpected cascade | Check `ON DELETE`, constraints, and retention rules |
| Assuming deleting 502 won't affect flags table | Overlooks `ON DELETE CASCADE` | Inspect indirect FK effects |
| Using `NOT IN` with a set containing `NULL` for non-existence | UNKNOWN logic skips valid targets | Use `NOT EXISTS` with explicit key correlation |
| Preview `SELECT` returned 3 rows so assuming DELETE always removes 3 | Data can change between statements | Use proper transactions/locks and check affected rows |
| PostgreSQL `DELETE ... LIMIT` | Invalid direct syntax | Select keys in a CTE/subquery first, then delete |
| SQL Server `DELETE TOP (100)` expecting oldest 100 | TOP has no inherent order | Select keys with `ORDER BY` first |
| Running `EXPLAIN ANALYZE DELETE` in production as a plan check | Actually executes the deletion | Use plain `EXPLAIN`, test in safe environments/transactions |
| Using `DELETE` where soft retention is required | Loss of auditable data | Clarify hard vs. soft delete policy |
| Omitting tenant in join keys | Cross-tenant data exposure/deletion | Join on complete composite key and enforce authorization |
| Missing child-side FK index during large deletes/cascades | Slow constraint checks or cascades | Evaluate indexes on referencing keys and measure |

## 21. Practice Exercises

Exercises use the **untouched** sample data. When running each solution, recreate the data or wrap `DELETE` in a transaction with `ROLLBACK` so the next exercise starts from the initial state.

### Exercise 1. Delete Old DRAFTs of INACTIVE Accounts with EXISTS

**Requirement:** delete `DRAFT` messages before `2026-10-01` only when their account is `INACTIVE`. Return deleted IDs in PostgreSQL.

**Answer:**

```sql
DELETE FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM demo_accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  )
RETURNING m.message_id;
```

Target IDs are **502, 504, 507**.

### Exercise 2. Rewrite Using PostgreSQL USING

**Answer:**

```sql
DELETE FROM demo_messages AS m
USING demo_accounts AS a
WHERE a.account_id = m.account_id
  AND a.account_status = 'INACTIVE'
  AND m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
RETURNING m.message_id;
```

Only `demo_messages` rows are directly deleted. Related accounts are not deleted merely for appearing in `USING`.

### Exercise 3. Rewrite for MySQL/MariaDB

**Answer:**

```sql
DELETE m
FROM messages AS m
INNER JOIN accounts AS a
  ON a.account_id = m.account_id
WHERE a.account_status = 'INACTIVE'
  AND m.message_status = 'DRAFT'
  AND m.created_on < '2026-10-01';
```

Do not blindly copy `RETURNING` from PostgreSQL into MySQL without checking version support. Table names here illustrate an equivalent schema with `messages` and `accounts`.

### Exercise 4. Rewrite for SQL Server

**Answer:**

```sql
DELETE m
OUTPUT DELETED.message_id
FROM dbo.messages AS m
JOIN dbo.accounts AS a
  ON a.account_id = m.account_id
WHERE a.account_status = 'INACTIVE'
  AND m.message_status = 'DRAFT'
  AND m.created_on < CONVERT(date, '2026-10-01', 23);
```

`OUTPUT DELETED.message_id` lets you observe deleted IDs via T-SQL's mechanism.

### Exercise 5. Why Is Forgetting Correlation Dangerous?

```sql
DELETE FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND EXISTS (
      SELECT 1 FROM demo_accounts a
      WHERE a.account_status = 'INACTIVE'
  );
```

**Answer:** because the inner query does not correlate with `m.account_id`, it evaluates true for **every** DRAFT row whenever any INACTIVE account exists anywhere in the system. Add `a.account_id = m.account_id` along with the target date/status predicates.

### Exercise 6. Why Does COUNT(*) on JOIN Return 4 Instead of 3?

**Question:** when finding `DRAFT` messages flagged `SPAM` or `REVIEW` via a JOIN, why can `COUNT(*)` equal 4 when only three messages should be deleted?

**Answer:** message 502 has two matching flags, so the JOIN produces two rows for 502 plus one for 504 and one for 506: **four JOIN rows total, yet only three distinct message_ids**. Use `COUNT(DISTINCT m.message_id)` or `EXISTS`.

### Exercise 7. Delete Empty Accounts

**Requirement:** delete `INACTIVE` accounts that have zero messages.

**Answer:**

```sql
DELETE FROM demo_accounts AS a
WHERE a.account_status = 'INACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM demo_messages AS m
      WHERE m.account_id = a.account_id
  )
RETURNING a.account_id;
```

On the initial data, only ID **5** qualifies.

### Exercise 8. Explain Cascading Impact

**Question:** if message 502 is deleted, what happens to flags 1001 and 1002 in the sample schema?

**Answer:** they are deleted by the constraint `demo_message_flags.message_id REFERENCES demo_messages(message_id) ON DELETE CASCADE`. This is an FK action; you do not need to list `demo_message_flags` as a delete target in PostgreSQL `DELETE ... USING`.

### Exercise 9. Select a Two-Row Batch with a CTE

**Requirement:** in PostgreSQL, delete at most two qualifying messages from Exercise 1 in ascending `message_id` order.

**Answer:**

```sql
WITH victims AS (
    SELECT m.message_id
    FROM demo_messages m
    WHERE m.message_status = 'DRAFT'
      AND m.created_on < DATE '2026-10-01'
      AND EXISTS (
          SELECT 1
          FROM demo_accounts a
          WHERE a.account_id = m.account_id
            AND a.account_status = 'INACTIVE'
      )
    ORDER BY m.message_id
    LIMIT 2
)
DELETE FROM demo_messages AS m
USING victims AS v
WHERE v.message_id = m.message_id
RETURNING m.message_id;
```

On the initial data, the first batch selects **502 and 504**. `RETURNING` does not guarantee display order, even though the CTE picked the first two keys in order.

### Exercise 10. Full Predicate in a Multi-Tenant System

**Scenario:** `messages` and `accounts` both have `tenant_id`; the same `account_id` may exist in different tenants. What join predicate is required?

**Answer:**

```sql
a.tenant_id = m.tenant_id
AND a.account_id = m.account_id
```

When deleting for an authorized tenant, the target table must also enforce the tenant scope from server context. Joining only on `account_id` leaks scope across tenants.

### Exercise 11. Choosing EXISTS or JOIN?

**Scenario A:** "Delete only if at least one SPAM flag exists."  
**Scenario B:** "Delete by account table conditions, with a clear PK and needing PostgreSQL tuning."

**Hint:** A is usually expressed cleanly with `EXISTS` because of the one-to-many relationship and irrelevance of flag count. B can validly use either `EXISTS` or `USING`; pick whichever is clearer, then inspect the plan and FK impact on real workloads.

### Exercise 12. Preview Before Deleting

**Requirement:** without running DELETE yet, count old DRAFT messages belonging to INACTIVE accounts.

**Answer:**

```sql
SELECT COUNT(*) AS targets
FROM demo_messages AS m
WHERE m.message_status = 'DRAFT'
  AND m.created_on < DATE '2026-10-01'
  AND EXISTS (
      SELECT 1
      FROM demo_accounts AS a
      WHERE a.account_id = m.account_id
        AND a.account_status = 'INACTIVE'
  );
-- targets = 3
```

After running DELETE, verify affected rows / `RETURNING`; never assume a preview taken at a different instant always matches identically.

## 22. Summary of Application Principles

When a requirement asks to **delete rows from table A depending on data in table B**, `DELETE ... WHERE EXISTS` is the first pattern to master: it directly expresses "row A is deleted only when at least one matching B exists," avoids counting related rows, and adapts smoothly across dialects.

When dialect-specific JOIN syntax is needed, remember:

- **PostgreSQL:** `DELETE FROM target AS t USING related AS r WHERE ...`.
- **MySQL/MariaDB:** `DELETE t FROM target AS t JOIN related AS r ON ... WHERE ...`; also supports multi-table deletes, which require extreme care.
- **SQL Server:** `DELETE t FROM dbo.target AS t JOIN dbo.related AS r ON ... WHERE ...`; supports `OUTPUT DELETED`.
- **Oracle/SQLite:** the standard pattern for deleting via related tables is `DELETE FROM target WHERE EXISTS (...)`, using engine-specific date and `RETURNING` syntax.

**Before deleting**, confirm the exact target table, complete join predicates, tenant scope, expected row count, and FK constraints. **During deletion**, use appropriate transactions/batch limits and monitor actually affected rows. **After deletion**, verify related rows, cascades, audit records, and business state. `EXISTS` and `JOIN` are merely row-selection tools; true safety comes from well-defined semantics and disciplined write controls.

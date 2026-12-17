# INSERT, UPDATE, and DELETE: Modifying Data Conditionally

A support agent needs to **insert a new ticket**, **move the exact in-progress ticket to resolved status**, and then **delete a test draft ticket**. Those three operations correspond to `INSERT`, `UPDATE`, and `DELETE` in SQL. The challenge is not just remembering syntax: a single `UPDATE` or `DELETE` missing `WHERE` can affect **every row** in the table; an overly broad condition can modify data belonging to multiple customers; an overly strict condition might modify zero rows.

This lesson belongs to the **SQL Foundations** chapter in the **DATABASE_FUNDAMENTALS** module, where learners build understanding of the relational model, table structure, keys and integrity constraints, querying, transactions, and concurrent access. You will learn how to **accurately express the target set of rows to modify**, combine conditions with identifying keys, inspect statement impact, and understand the limits of data protection mechanisms.

**Objectives after this lesson:**

1. Use `INSERT` to add one or multiple rows, including conditional insertion via `INSERT ... SELECT`.
2. Use `UPDATE ... WHERE` to modify exact matching rows and `DELETE ... WHERE` to delete selectively.
3. Explain the impact of `NULL`, `AND`, `OR`, primary keys, foreign keys, and constraints when modifying data.
4. Apply pre/post checks, transactions, affected row counts, and record versioning to reduce risk.
5. Distinguish common syntax from DBMS-specific conveniences such as `RETURNING` or `ON CONFLICT`.

Main examples use **PostgreSQL-style SQL**; foundational knowledge of `INSERT`, `UPDATE`, and `DELETE` is shared across many DBMSs, though detailed syntax for returning rows, upserts, parameterization, locking, and transactions may vary. Code snippets are **illustrations for learning**, not commands already executed against the learner's database.

## 1. What Do the Three Data-Modifying Commands Do?

| Statement | Effect | Questions to Answer Before Running |
| --- | --- | --- |
| `INSERT` | Adds new rows into a table. | Which rows are added, where do values come from, could keys duplicate or constraints fail? |
| `UPDATE` | Modifies column values of **selected rows**. | Which rows satisfy `WHERE`, which columns change, are new values valid? |
| `DELETE` | Removes **selected rows** from a table. | Which rows will be lost, do other tables reference them, must history be kept? |

`INSERT`, `UPDATE`, and `DELETE` are commonly grouped as **DML — Data Manipulation Language** commands. They alter **data rows**, unlike `CREATE TABLE` or `ALTER TABLE`, which define or modify **structure**.

Every data-modifying statement interacts with:

- **Primary key (PK):** identifies rows and forbids duplicate keys.
- **Foreign key (FK):** maintains valid referential links between tables.
- **`NOT NULL`, `UNIQUE`, `CHECK`:** block invalid values or combinations.
- **Transactions:** allow grouping changes that must happen together.
- **Filter condition `WHERE`:** defines the set of rows affected by `UPDATE` and `DELETE`.

**Note:** `INSERT` does not have a direct `WHERE` clause in the `INSERT ... VALUES` form. To insert rows **based on query conditions**, use `INSERT ... SELECT ... WHERE`; see section 3.

## 2. Preparing a Self-Contained Sample Dataset

We model a **customer support ticket** system. One customer can have many tickets; one support agent can handle many tickets; each ticket has a status and priority level.

### 2.1. Schema and Rules

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE agents (
    agent_id BIGINT PRIMARY KEY,
    agent_name VARCHAR(100) NOT NULL
);

CREATE TABLE tickets (
    ticket_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    subject VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN
            ('open', 'in_progress', 'resolved', 'cancelled')),
    priority SMALLINT NOT NULL
        CHECK (priority BETWEEN 1 AND 3),
    assigned_agent_id BIGINT REFERENCES agents(agent_id),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    resolved_at TIMESTAMP,
    version INTEGER NOT NULL DEFAULT 1
        CHECK (version >= 1),
    CHECK (
        (status = 'resolved' AND resolved_at IS NOT NULL)
        OR
        (status <> 'resolved' AND resolved_at IS NULL)
    )
);
```

Lesson assumptions:

- `ticket_id` is a ticket's stable identifier. **Never use displayed row index** for updating or deleting.
- `customer_id` must point to a real customer. `assigned_agent_id` allows `NULL` if unassigned.
- `priority` takes values 1 (low), 2 (normal), 3 (high).
- Status `resolved` must have `resolved_at`; other statuses must have `resolved_at IS NULL`.
- `version` increments when performing version-controlled updates. `DEFAULT 1` only applies when an `INSERT` omits this column or requests the default.
- All timestamps are illustrative values without time-zone handling in this lesson. Real systems must explicitly specify UTC/time zones and appropriate data types.

Relationship diagram:

```mermaid
erDiagram
    CUSTOMERS ||--o{ TICKETS : submits
    AGENTS |o--o{ TICKETS : handles
    CUSTOMERS {
        bigint customer_id PK
        string customer_name
    }
    AGENTS {
        bigint agent_id PK
        string agent_name
    }
    TICKETS {
        bigint ticket_id PK
        bigint customer_id FK
        bigint assigned_agent_id FK
        string status
        int priority
        int version
    }
```

### 2.2. Loading Initial Data

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES
    (10, 'Lan'),
    (20, 'Minh'),
    (30, 'Huy');

INSERT INTO agents (agent_id, agent_name)
VALUES
    (7, 'An'),
    (8, 'Vy');

INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at, version
)
VALUES
    (101, 10, 'Không đăng nhập', 'open', 3, NULL,
     '2026-12-10 09:00:00', '2026-12-10 09:00:00', NULL, 1),
    (102, 20, 'Yêu cầu hóa đơn', 'in_progress', 2, 7,
     '2026-12-10 10:00:00', '2026-12-10 10:15:00', NULL, 1),
    (103, 10, 'Cập nhật tài khoản', 'resolved', 1, 7,
     '2026-12-09 15:00:00', '2026-12-10 11:00:00',
     '2026-12-10 11:00:00', 2),
    (104, 30, 'Giao hàng chậm', 'open', 2, NULL,
     '2026-12-12 08:15:00', '2026-12-12 08:15:00', NULL, 1),
    (105, 20, 'Hủy yêu cầu', 'cancelled', 1, NULL,
     '2026-12-08 13:00:00', '2026-12-08 13:00:00', NULL, 1),
    (106, 30, 'Lỗi tải dữ liệu', 'in_progress', 3, 8,
     '2026-12-12 10:30:00', '2026-12-12 10:45:00', NULL, 1);
```

The `tickets` table starts with:

| ticket_id | customer_id | status | priority | assigned_agent_id | version |
| ---: | ---: | --- | ---: | ---: | ---: |
| 101 | 10 | open | 3 | NULL | 1 |
| 102 | 20 | in_progress | 2 | 7 | 1 |
| 103 | 10 | resolved | 1 | 7 | 2 |
| 104 | 30 | open | 2 | NULL | 1 |
| 105 | 20 | cancelled | 1 | NULL | 1 |
| 106 | 30 | in_progress | 3 | 8 | 1 |

**Important convention:** examples in subsequent sections **are evaluated independently against the initial data**, unless explicitly noted as running sequentially inside a transaction. If you copy and run every statement one after another on the same database without resetting the sample data, results will differ.

## 3. INSERT: Adding Rows and Conditional Insertion

### 3.1. Adding One Row with an Explicit Column List

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
VALUES (
    107, 10, 'Cần hỗ trợ đổi mật khẩu', 'open', 2,
    NULL, '2026-12-13 09:30:00', '2026-12-13 09:30:00', NULL
);
```

This adds **one new ticket** with `ticket_id = 107`. Because `version` is omitted, the DBMS uses `DEFAULT 1` per DDL. Foreign key `customer_id = 10` is valid because customer 10 exists; `assigned_agent_id IS NULL` is valid because the ticket is unassigned.

**Recommendation:** specify column names explicitly in `INSERT` instead of writing `INSERT INTO tickets VALUES (...)`. Explicit column lists prevent column-order mistakes when the schema evolves and make default-value usage clear.

### 3.2. Adding Multiple Rows in One Statement

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
VALUES
    (107, 10, 'Đổi mật khẩu', 'open', 2, NULL,
     '2026-12-13 09:30:00', '2026-12-13 09:30:00', NULL),
    (108, 30, 'Kiểm tra đơn hàng', 'open', 1, NULL,
     '2026-12-13 09:35:00', '2026-12-13 09:35:00', NULL);
```

This example **replaces** the single-row insert above and should not run immediately after 107 was already created, as that would duplicate `PRIMARY KEY(ticket_id)`. In this scenario, a successful `INSERT` adds two rows.

### 3.3. INSERT ... SELECT: Using a Query as the Data Source

`INSERT ... SELECT` takes rows from a `SELECT` result and inserts them into the target table. Since `SELECT` can have `WHERE`, this expresses **the condition for inserting a row**.

Example: only create ticket 108 for customer 30 **if that customer exists and ticket 108 does not yet exist**:

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
SELECT
    108, c.customer_id, 'Kiểm tra đơn hàng', 'open', 1,
    NULL, TIMESTAMP '2026-12-13 09:35:00',
    TIMESTAMP '2026-12-13 09:35:00', NULL
FROM customers AS c
WHERE c.customer_id = 30
  AND NOT EXISTS (
      SELECT 1
      FROM tickets AS t
      WHERE t.ticket_id = 108
  );
```

On the initial data, `customers` has customer 30 and no ticket 108 exists yet, so `SELECT` returns **one row** to insert. If customer 30 were missing or ticket 108 already existed, `SELECT` would return no matching rows, so nothing would be inserted.

**Concurrency warning:** `NOT EXISTS` only checks data visible to the query. Two concurrent transactions can both observe “108 does not exist” and both try to insert; the **primary key** is the final barrier preventing duplicate IDs, causing one transaction to error. If the goal is handling repeated creation requests safely, you need a conflict-handling strategy suited to the DBMS and business rules, not `NOT EXISTS` alone.

### 3.4. INSERT Does Not Mean UPDATE When a Key Already Exists

Running:

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (10, 'Lan mới');
```

on the sample data will **violate the primary key**, rather than automatically updating customer 10's name. To modify an existing record, use `UPDATE`, or an **upsert** mechanism with explicit rules (section 12).

### 3.5. INSERT Errors to Recognize

| Situation | Expected Outcome from Constraints |
| --- | --- |
| Insert `ticket_id = 101` again | `PRIMARY KEY` violation. |
| Insert non-existent `customer_id = 999` | `FOREIGN KEY` violation. |
| Insert `subject = NULL` | `NOT NULL` violation. |
| Insert `priority = 5` | `CHECK(priority BETWEEN 1 AND 3)` violation. |
| Insert `status = 'resolved'` with `resolved_at = NULL` | Status–timestamp cross-column `CHECK` violation. |
| Omit `version` | Uses `DEFAULT 1`. |

Constraints operate at the DBMS level, but **do not replace** user authorization checks, duplicate-submission protection in the application, or business validity of permitted values.

## 4. UPDATE: Modifying Rows Conditionally

Foundational syntax:

```sql
UPDATE table_name
SET column_1 = expression_1,
    column_2 = expression_2
WHERE condition;
```

`UPDATE` applies to **every row satisfying `WHERE`**, not just one row by default. Each expression in `SET` determines the column's new value; it can reference current values, operators, functions, and conditional expressions depending on the DBMS.

### 4.1. Updating Exactly One Ticket by Primary Key

Requirement: assign ticket 101 (currently open and unassigned) to agent 7:

```sql
UPDATE tickets
SET assigned_agent_id = 7,
    status = 'in_progress',
    updated_at = TIMESTAMP '2026-12-13 10:00:00',
    version = version + 1
WHERE ticket_id = 101
  AND status = 'open'
  AND assigned_agent_id IS NULL
  AND version = 1;
```

On the initial data:

- `ticket_id = 101` locates the specific ticket.
- `status = 'open'` prevents moving a closed or already-resolved ticket to in-progress with this statement.
- `assigned_agent_id IS NULL` only assigns when no one is currently assigned.
- `version = 1` requires the data version to match what the actor expects.
- `version = version + 1` increments the version upon a successful update.

Expected result: **one row updated**; ticket 101 has `status = 'in_progress'`, `assigned_agent_id = 7`, `version = 2`.

### 4.2. A WHERE Condition Can Select Multiple Rows

Requirement: raise priority by one level for **all open tickets with priority below 3**:

```sql
UPDATE tickets
SET priority = priority + 1,
    updated_at = TIMESTAMP '2026-12-13 10:10:00',
    version = version + 1
WHERE status = 'open'
  AND priority < 3;
```

On the initial data, **only ticket 104** has `status = 'open'` and `priority = 2`. Ticket 101 already has priority 3 so it is not raised past the allowed maximum.

This is an **intentional batch update**. Not every `UPDATE` affecting multiple rows is wrong: what matters is whether the condition matches **the exact scope permitted by business rules**.

### 4.3. Forgetting WHERE Is a Major Hazard

```sql
-- DO NOT RUN ON DATA TO KEEP:
UPDATE tickets
SET status = 'cancelled',
    resolved_at = NULL;
```

Because there is no `WHERE`, this statement **attempts to affect every row**. If a value or constraint fails, the DBMS reports an error and handles it per transaction rules; if all updates are valid, many rows can be altered unintentionally.

In the sample DDL, `status = 'cancelled'` and `resolved_at = NULL` form a valid state for every row, so the dangerous statement above would update **all six tickets**.

**Do not treat a missing `WHERE` as a syntax error** — SQL permits full-table updates. It is an **operation-scope error** when the author meant to modify only part of the data.

### 4.4. Updating Multiple Columns Together for Consistency

Status `resolved` requires `resolved_at IS NOT NULL`. Thus, to resolve ticket 102:

```sql
UPDATE tickets
SET status = 'resolved',
    resolved_at = TIMESTAMP '2026-12-13 11:00:00',
    updated_at = TIMESTAMP '2026-12-13 11:00:00',
    version = version + 1
WHERE ticket_id = 102
  AND status = 'in_progress'
  AND version = 1;
```

If you only update `status = 'resolved'` without setting `resolved_at`, the `CHECK` constraint rejects the resulting invalid state.

Conversely, if reopening a resolved ticket back to `open` under allowed policy, you must simultaneously set `resolved_at = NULL`. Valid state-transition rules must be confirmed with business requirements, not guessed solely from the list of status codes.

### 4.5. UPDATE Does Not Guarantee a Row Is Modified Just Because an ID Was Provided

A statement `UPDATE ... WHERE ticket_id = 102 AND version = 1` can update zero rows if:

- Ticket 102 does not exist.
- The ticket is already at `version = 2` due to another user's update.
- The status condition no longer holds.
- Access policies or privileges prevent updating that row.

Therefore, the application must **check the affected row count**; never report “saved” merely because the statement raised no error.

## 5. DELETE: Deleting Rows Conditionally

Common syntax:

```sql
DELETE FROM table_name
WHERE condition;
```

`DELETE` removes **rows matching the condition** from the table. Omitting `WHERE` means attempting to delete **every row in the table**; constraints, triggers, authorization policies, and transactions can affect whether the statement completes.

### 5.1. Deleting by ID and Status

For example, ticket 105 has status `cancelled`. If business policy **permits physically deleting** such a ticket:

```sql
DELETE FROM tickets
WHERE ticket_id = 105
  AND status = 'cancelled';
```

On the initial data, this deletes **one row**. The status condition guards against the case where ticket 105 was reopened or changed status before deletion.

### 5.2. Deleting by Multiple Conditions

Suppose a test policy permits deleting tickets that are **cancelled and created before 2026-12-10**:

```sql
DELETE FROM tickets
WHERE status = 'cancelled'
  AND created_at < TIMESTAMP '2026-12-10 00:00:00';
```

On the initial data, only ticket **105** satisfies the condition. In production systems, do not turn this into a default retention rule: deleting records/tickets can affect auditing, recovery, personal data protection, and retention policies.

### 5.3. DELETE Missing WHERE

```sql
-- DANGEROUS: attempts to delete every row in tickets.
DELETE FROM tickets;
```

Semantically, this deletes all rows, **not “the ticket the user currently selected”**. Always use the real primary key, not a displayed list index in the UI.

### 5.4. DELETE and TRUNCATE Are Different

`DELETE FROM tickets WHERE ...` allows row-by-row filtering. `TRUNCATE TABLE tickets` (in DBMSs supporting it) empties the table via its own mechanism; it **has no `WHERE` clause** and can differ from `DELETE` in privileges, triggers, logging, locking, transactional behavior, and foreign-key handling.

**Do not replace `DELETE` with `TRUNCATE` just for speed**, especially when data must be retained or row-level controls are required.

### 5.5. Soft Delete When History Must Be Preserved

If you do not want physical deletion, the application can add a `deleted_at` column or an appropriate business status. For example, **after adding that column**:

```sql
-- Assume the table already has a deleted_at TIMESTAMP column.
UPDATE tickets
SET deleted_at = TIMESTAMP '2026-12-13 12:00:00',
    updated_at = TIMESTAMP '2026-12-13 12:00:00',
    version = version + 1
WHERE ticket_id = 105
  AND status = 'cancelled'
  AND deleted_at IS NULL;
```

This is an **additional design**, and will not run on the initial schema unless `deleted_at` is added. Soft delete does not automatically guarantee safety: every related query must decide whether to exclude soft-deleted rows, and how to handle `UNIQUE` constraints, foreign keys, retention periods, and access control.

## 6. WHERE Conditions: Avoiding Missing or Extra Rows

`WHERE` determines which rows are affected by `UPDATE`/`DELETE`. Understanding filter predicates is therefore a **data-safety skill**, not merely a data-reading skill.

### 6.1. AND and OR Need Proper Parentheses

Requirement: find tickets of customer 20 whose status is `open` **or** `in_progress`:

```sql
SELECT ticket_id
FROM tickets
WHERE customer_id = 20
  AND (status = 'open' OR status = 'in_progress');
```

On the initial data, this returns only ticket **102**.

Written incorrectly:

```sql
SELECT ticket_id
FROM tickets
WHERE customer_id = 20
  AND status = 'open'
   OR status = 'in_progress';
```

Because `AND` has higher precedence than `OR`, the query is interpreted as:

```text
(customer_id = 20 AND status = 'open')
OR status = 'in_progress'
```

Hence it selects **102 and 106**: customer 30's ticket 106 also has `status = 'in_progress'`.

If you replaced `SELECT` with `DELETE` or `UPDATE`, a **parenthesis mistake** could edit or delete another customer's data out of scope.

### 6.2. NULL Is Not Compared with =

Find unassigned tickets:

```sql
SELECT ticket_id
FROM tickets
WHERE assigned_agent_id IS NULL
ORDER BY ticket_id;
```

Result: **101, 104, 105**.

Wrong:

```sql
SELECT ticket_id
FROM tickets
WHERE assigned_agent_id = NULL;
```

Because `col = NULL` evaluates to **UNKNOWN** in SQL logic, `WHERE` selects no rows. Negating `NOT (assigned_agent_id = 7)` also **does not select** `NULL` rows; to include them you must write `OR assigned_agent_id IS NULL` if that matches business intent.

**Rule to remember:** `WHERE` keeps rows whose condition evaluates to **TRUE**, rejecting both FALSE and UNKNOWN.

### 6.3. IN, EXISTS, and Set Conditions

To find tickets for customer 10 or 30:

```sql
SELECT ticket_id
FROM tickets
WHERE customer_id IN (10, 30)
ORDER BY ticket_id;
```

Result: **101, 103, 104, 106**.

When the condition depends on another table, `EXISTS` is often suitable:

```sql
SELECT t.ticket_id
FROM tickets AS t
WHERE EXISTS (
    SELECT 1
    FROM customers AS c
    WHERE c.customer_id = t.customer_id
      AND c.customer_name = 'Lan'
)
ORDER BY t.ticket_id;
```

Result: **101, 103**. `EXISTS` checks whether matching rows exist; the customer's name is used as a **search criterion**, not a substitute for the customer ID in the foreign key.

When using `NOT IN` with a subquery that could return `NULL`, beware of three-valued logic; for relational exclusion problems, `NOT EXISTS` is often easier to express reliably when the matching condition is properly defined.

### 6.4. There Is No Stable “Third Row” Without Ordering

Do not write application logic like “delete the row currently at line 3”. A result set can shift positions due to sorting, filtering, pagination, or new data. Operations must use **the `ticket_id` of the chosen row**.

`ORDER BY` in a `SELECT` query orders display output; it **does not define row identity** for `UPDATE`/`DELETE`. Update/delete syntax with `ORDER BY`/`LIMIT`, where available, is **DBMS-specific** and should not substitute for identifying keys.

## 7. Safe Workflow Before UPDATE or DELETE

A practical workflow for important data modifications:

```mermaid
flowchart TD
    A["Identify requirement and record key"] --> B["Write WHERE with business conditions"]
    B --> C["SELECT first: inspect IDs and expected row count"]
    C --> D{"Is the scope accurate?"}
    D -->|No| B
    D -->|Yes| E["BEGIN: start transaction if appropriate"]
    E --> F["UPDATE or DELETE with the exact same condition"]
    F --> G["Check RETURNING / row count / constraints"]
    G --> H{"Result correct?"}
    H -->|No| I["ROLLBACK and investigate"]
    H -->|Yes| J["COMMIT and verify afterward"]
```

### 7.1. Preview the Exact Rows That Will Be Affected

Before deleting cancelled tickets created before the cutoff date:

```sql
SELECT ticket_id, customer_id, status, created_at
FROM tickets
WHERE status = 'cancelled'
  AND created_at < TIMESTAMP '2026-12-10 00:00:00'
ORDER BY ticket_id;
```

With the initial data, the result contains only **105**. After confirming policy permits deletion, write `DELETE` with the **same condition**.

**Important limitation:** the pre-check `SELECT` and the subsequent `DELETE` can observe **two different states** if data changes concurrently. Previewing catches scoping bugs but does not guarantee the target set cannot change. For critical operations, use transactions, status/version conditions, appropriate isolation levels, or locks per DBMS.

### 7.2. Testing Inside a Transaction and Intentionally Rolling Back

In PostgreSQL, suppose you want to **test** raising ticket 104 to high priority and then undo the change:

```sql
BEGIN;

UPDATE tickets
SET priority = 3,
    updated_at = TIMESTAMP '2026-12-13 13:00:00',
    version = version + 1
WHERE ticket_id = 104
  AND status = 'open'
  AND priority = 2
  AND version = 1
RETURNING ticket_id, status, priority, version;

ROLLBACK;
```

`RETURNING` in PostgreSQL shows the row just modified inside the transaction. `ROLLBACK` cancels uncommitted changes belonging to the transaction. To apply it for real, run **a new transaction** with verified conditions, check the row count, and then `COMMIT` under controlled procedures.

**Never assume** that typing `BEGIN ... COMMIT` automatically handles all application errors. The application must catch errors, decide on rollbacks, avoid long-running transactions, and understand the management system's isolation and locking behavior.

### 7.3. RETURNING and Affected Row Counts

In PostgreSQL:

```sql
UPDATE tickets
SET priority = 3
WHERE ticket_id = 104
  AND status = 'open'
RETURNING ticket_id, priority;
```

If the condition matches on the initial data, the result has **one row**:

| ticket_id | priority |
| ---: | ---: |
| 104 | 3 |

In application code, inspect the **row count/affected rows** returned by the driver. Some DBMSs/drivers distinguish between rows **matched by the condition** and rows **whose values actually changed**; know how your driver defines that number. When operating on a single unique ID, **0 rows** must be handled as a possible business outcome, never reported as a success.

`RETURNING` is not supported identically across all DBMSs. SQL Server typically uses `OUTPUT`; other versions/systems have different capabilities and restrictions.

## 8. Keys and Constraints: Preventing Invalid Data States

`WHERE` selects rows; **database constraints** decide whether the post-modification values are accepted.

| Constraint | Example in This Lesson | What It Protects |
| --- | --- | --- |
| `PRIMARY KEY` | `tickets.ticket_id` | No two tickets share an ID and ID cannot be `NULL`. |
| `FOREIGN KEY` | `tickets.customer_id` | No ticket points to a non-existent customer. |
| Optional FK | `assigned_agent_id` | If non-`NULL`, must point to an existing support agent. |
| `NOT NULL` | `subject`, `status` | Required columns cannot lack a value. |
| `CHECK` | `priority BETWEEN 1 AND 3` | Rejects priority values outside 1–3. |
| Multi-column `CHECK` | `status` and `resolved_at` | Resolved status must have a resolution timestamp; other statuses cannot. |
| `DEFAULT` | `version DEFAULT 1` | Supplies default value when requested/column omitted. |

### 8.1. Foreign Keys and Deleting Parent Data

Example:

```sql
DELETE FROM customers
WHERE customer_id = 10;
```

Customer 10 still has tickets 101 and 103. With foreign key `tickets.customer_id REFERENCES customers(customer_id)` **without `ON DELETE CASCADE`**, the DBMS blocks deleting the parent if it would leave child rows with invalid references, per constraint checking rules.

If a design declares `ON DELETE CASCADE`, deleting a parent can cascade to deleting child rows; that is dangerous when tickets are historical data that must be retained. Never enable cascade just “to make delete statements run”.

### 8.2. CHECK Does Not Replace Permissions and State-Transition Rules

The constraints in the sample table guarantee `status` belongs to the allowed code set and `resolved_at` is consistent, yet do not know:

- Who is authorized to close a ticket?
- Is transitioning directly from `open` to `resolved` allowed?
- Can a resolved ticket be reopened?
- Which team owns manipulation rights?

These must be enforced through **business conditions**, access control, transactions, or appropriate additional constraints. An SQL statement that is syntactically valid and passes `CHECK` can still violate the **workflow**.

## 9. Concurrent Access: Version Conditions and Valid Failed Updates

Two users both view ticket 102 at `version = 1`. Person A closes the ticket first. If Person B later updates using the previously read values without checking the version, A's changes can be overwritten.

### 9.1. Optimistic Concurrency Control

Person A runs:

```sql
UPDATE tickets
SET status = 'resolved',
    resolved_at = TIMESTAMP '2026-12-13 14:00:00',
    updated_at = TIMESTAMP '2026-12-13 14:00:00',
    version = version + 1
WHERE ticket_id = 102
  AND status = 'in_progress'
  AND version = 1;
```

If successful, ticket 102 becomes `version = 2`. Person B submits an update based on the stale version:

```sql
UPDATE tickets
SET priority = 3,
    updated_at = TIMESTAMP '2026-12-13 14:01:00',
    version = version + 1
WHERE ticket_id = 102
  AND version = 1;
```

The second update affects **0 rows** because `version` is no longer 1. The application must report a conflict or reload the latest version rather than silently overwriting.

**The correctness of this technique depends on every relevant update path obeying the `version` check-and-increment policy.** If another job updates rows without incrementing `version`, conflicts can go undetected.

### 9.2. WHERE Conditions Are Evaluated at Write Time

The predicate `WHERE ticket_id = 102 AND version = 1` is not merely a UI check. It sits **inside the update statement itself**, allowing the DBMS to coordinate the check with its concurrency/locking mechanism.

A flow that runs “`SELECT` to inspect version, then `UPDATE` without checking version” opens a *check-then-act* race window. Placing the condition inside `UPDATE` reduces that risk.

### 9.3. Zero Rows Has More Than One Possible Cause

When row count equals 0, it could mean:

- The ID does not exist.
- The status is no longer eligible.
- The version has changed.
- Tenant scope or authorization does not match.

Do not assume definitively “the ticket was deleted” solely from an affected row count of 0. The software must choose an appropriate response without inadvertently leaking records the user lacks permission to see.

## 10. Multi-Table Modifications: Transactions and Event Logs

Suppose the system wants to both **close ticket 102** and **record an event in the ticket history**. Both actions must stay consistent: if the ticket is not closed due to a version conflict, no false “resolved” event may be written.

### 10.1. Adding a Dedicated History Table

```sql
CREATE TABLE ticket_events (
    event_id BIGINT PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES tickets(ticket_id),
    event_type VARCHAR(30) NOT NULL,
    event_at TIMESTAMP NOT NULL
);
```

`ticket_events` is an **additional table** for this example, created after `tickets`. Ticket-deletion exercises from earlier sections assume no referencing events exist yet; once `ticket_events` exists, FKs must be considered before physical deletion.

### 10.2. Conditional Update and Event Recording in the Same Transaction

PostgreSQL-specific approach using a **CTE with `UPDATE ... RETURNING`**:

```sql
BEGIN;

WITH changed AS (
    UPDATE tickets
    SET status = 'resolved',
        resolved_at = TIMESTAMP '2026-12-13 14:30:00',
        updated_at = TIMESTAMP '2026-12-13 14:30:00',
        version = version + 1
    WHERE ticket_id = 102
      AND status = 'in_progress'
      AND version = 1
    RETURNING ticket_id
)
INSERT INTO ticket_events (
    event_id, ticket_id, event_type, event_at
)
SELECT
    9001, ticket_id, 'resolved',
    TIMESTAMP '2026-12-13 14:30:00'
FROM changed
RETURNING event_id, ticket_id, event_type;

COMMIT;
```

**How it works:**

1. CTE `changed` returns `ticket_id` only if the ticket update actually matched the conditions.
2. `INSERT ... SELECT FROM changed` only inserts an event when `changed` has rows.
3. Both operations live in **the same transaction**. If part fails and the transaction rolls back, uncommitted changes are undone per transactional guarantees.
4. On the initial data, assuming no interference and event ID 9001 does not yet exist, one ticket update and one event are recorded.

**Limitation:** the statement itself does not turn a row count of 0 into an error; the transaction could `COMMIT` without creating an event if conditions didn't match. The application must verify that the modified row count is **exactly 1**, and announce success only when that condition holds.

### 10.3. Transactions Do Not Replace Design Verification

Even if every statement commits atomically, they can still perform a **business-wise wrong action** together if selection conditions are wrong or the user lacks permission. Transactions solve a specific class of consistency problems; they do not infer user intent.

Complex workflows also require idempotency keys, retry policies, deadlock handling, isolation choices, authorization checks, audit history, and reconciliation strategies. That is the step from basic SQL to operating concurrent systems.

## 11. Modifying Data Based on Related Tables

Sometimes the row-selection condition does not reside entirely in the table being modified. For example, “mark open tickets belonging to customer Minh as high priority”.

### 11.1. Using EXISTS: Clear Correlated Conditions

```sql
UPDATE tickets AS t
SET priority = 3,
    updated_at = TIMESTAMP '2026-12-13 15:00:00',
    version = version + 1
WHERE t.status = 'open'
  AND EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_id = t.customer_id
        AND c.customer_name = 'Minh'
  );
```

With the initial data, **Minh has no `open` tickets** (ticket 102 is `in_progress`, 105 is `cancelled`), so this updates **0 rows**.

That can be the **correct** outcome of the condition. If business rules want to raise priority on all **unresolved** tickets of Minh, the status condition must be redefined. **Never delete conditions just because zero rows were updated.**

### 11.2. Do Not Use Names as Identifiers

In the example above, `customer_name = 'Minh'` is only a search criterion. If two customers are named Minh, both would be selected. For “a customer already selected in the UI”, the application should pass the **real `customer_id`** and authorization scope, such as:

```sql
UPDATE tickets
SET priority = 3
WHERE customer_id = 20
  AND status = 'in_progress';
```

On the initial data, this selects ticket **102**. In multi-tenant applications, backend logic must also enforce tenant/organization scope and authorization rather than trusting client-supplied IDs alone.

### 11.3. UPDATE ... FROM and DELETE ... USING: Portability Notes

PostgreSQL supports convenient forms such as:

```sql
-- PostgreSQL: related-table condition using FROM.
UPDATE tickets AS t
SET priority = 3
FROM customers AS c
WHERE c.customer_id = t.customer_id
  AND c.customer_id = 20
  AND t.status = 'in_progress';
```

With sample data, ticket 102 is selected. However, `UPDATE ... FROM` **does not share identical syntax across all DBMSs**; note that if the join produces **multiple source rows** for one target row, using source values in `SET` can become non-deterministic or DBMS-dependent. Ensure join conditions align with keys and uniqueness.

Similarly, in PostgreSQL:

```sql
-- PostgreSQL: conditional delete via another table.
DELETE FROM tickets AS t
USING customers AS c
WHERE c.customer_id = t.customer_id
  AND c.customer_id = 20
  AND t.status = 'cancelled';
```

This example deletes ticket **105** on the initial data. Other DBMSs may require `WHERE EXISTS` or their own multi-table delete join syntax.

**Principle:** conditions involving related tables must accurately identify **the target row set**, without accidentally broadening scope due to an under-constrained join.

## 12. UPSERT and Handling Repeated Requests

Real operations may receive the same request multiple times due to retries, network glitches, or concurrent clients. If you want “insert if absent, or intentionally update if present”, that is the **upsert** problem.

### 12.1. PostgreSQL ON CONFLICT Example

Suppose business owners permit updating customer 20's name by customer ID:

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (20, 'Minh Nguyễn')
ON CONFLICT (customer_id)
DO UPDATE
SET customer_name = EXCLUDED.customer_name;
```

In PostgreSQL, `ON CONFLICT (customer_id)` relies on an appropriate unique/primary-key constraint. If ID 20 exists, the name updates; if not, a new row is inserted.

**Business note:** “if ID exists, overwrite everything” is not automatically good practice. You may need to check versions, permissions, authoritative data source priority, current status, or update only specifically permitted columns.

### 12.2. DO NOTHING Differs from Business Success

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (20, 'Một tên gửi lặp')
ON CONFLICT (customer_id) DO NOTHING;
```

Since ID 20 already exists, the statement inserts no new row. That **does not confirm** existing data matches the current request; it only means the key conflict was handled by choosing “do nothing”.

Other DBMSs have `MERGE`, `INSERT ... ON DUPLICATE KEY UPDATE`, or equivalent features with different syntax/semantics. **Never copy an UPSERT statement across DBMSs without verifying concurrency and conflict behavior.**

### 12.3. Distinguish Preventing Duplicate Records from Preventing Repeated Execution

`PRIMARY KEY(ticket_id)` guarantees two tickets won't share an ID, yet **does not by itself solve** “two submissions of the same payment operation must only be recorded once”. If each retry generates a fresh ID, two business transactions can still be created.

For operations requiring exactly-once effect per request, you may need a **unique request idempotency key**, appropriate transactions, and retry response policies. That is service design, not just `INSERT` syntax.

## 13. Security and Differences Across Management Systems

### 13.1. Use Parameterization to Prevent SQL Injection

Never concatenate user data directly into SQL statements:

```text
-- UNSAFE pseudocode:
sql = "DELETE FROM tickets WHERE ticket_id = " + user_input
```

Instead, use driver-bound parameters:

```sql
-- Syntax :ticket_id is illustrative; placeholder depends on driver.
DELETE FROM tickets
WHERE ticket_id = :ticket_id
  AND customer_id = :authorized_customer_id
  AND status = 'cancelled';
```

`:ticket_id` and `:authorized_customer_id` represent **application parameters**, not literal syntax runnable verbatim in every SQL console. `authorized_customer_id` must come from an **authenticated and authorized context**, not raw client-claimed input.

Parameterization protects how **values** enter SQL; dynamic table/column names must be handled separately with allowlists, never arbitrary string concatenation.

### 13.2. Least Privilege for DML Operations

Not every application account should have `DELETE` privileges on every table. Consider granting minimal `SELECT`, `INSERT`, `UPDATE`, and `DELETE` privileges on the right objects to the right roles. Some DBMSs support row-level security (*RLS*), though specific cases and configurations must still be tested.

**A primary key is not an access privilege.** Knowing `ticket_id = 101` does not mean the user is authorized to modify ticket 101.

### 13.3. Where SQL Differs by DBMS

| Need | What to Verify |
| --- | --- |
| Returning inserted/updated/deleted rows | PostgreSQL has `RETURNING`; SQL Server commonly uses `OUTPUT`; others have different support. |
| Upsert | `ON CONFLICT`, `MERGE`, `ON DUPLICATE KEY UPDATE` differ in syntax/behavior. |
| Updates with source tables | `UPDATE ... FROM`, `UPDATE ... JOIN`, subqueries, or `EXISTS` depend on DBMS. |
| Deletes with table joins | `DELETE ... USING`, multi-table DELETE, or `EXISTS` depend on DBMS. |
| Time and default values | `TIMESTAMP` types, current-time functions, time zones, and `IDENTITY`/sequences differ. |
| Affected row counts | Drivers may report matched rows vs. changed rows under their own rules. |
| Transactions and locks | Depend on engine, isolation level, autocommit mode, triggers, and constraints. |

You do not need to memorize every dialect at once. Master **the semantics of which rows get inserted/updated/deleted** first, then check exact syntax for your target management system.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “`UPDATE` without `WHERE` updates one random row.” | It attempts to update **every row** in the table. |
| “`DELETE FROM` without `WHERE` is a syntax error.” | It is valid syntax to delete the entire table—very dangerous if unintended. |
| “`INSERT` hitting an existing ID automatically updates.” | Normally raises a key violation; upsert is a distinct choice with specific syntax/rules. |
| “`WHERE id = 5` guarantees updating one row.” | At most one if `id` is unique; can be **0 rows** due to non-existence or other conditions. |
| “Adding `OR` needs no parentheses.” | `AND` binds tighter than `OR`; omitting parentheses can widen scope unintentionally. |
| “`col = NULL` finds rows missing data.” | Use `col IS NULL`; equality comparison with `NULL` gives UNKNOWN. |
| “If `SELECT` previewed it, `DELETE` definitely removes those exact rows.” | Data can change between the two statements; consider concurrency/transactions. |
| “Row count of 0 means an SQL error.” | The statement may be valid with zero matching rows. |
| “Having an FK automatically deletes children when deleting parent.” | Parent deletion behavior depends on `ON DELETE` and other constraints. |
| “`CASCADE` is a quick way to delete a customer and all history.” | Can wipe data meant to be retained; lifecycle policies must be defined. |
| “Using a transaction makes invalid data edits impossible.” | Transactions protect atomicity, not correctness of business predicates. |
| “If two people edit, the last one wins rightly.” | Lost updates can happen; use version checks or locking when needed. |
| “Having an ID lets anyone operate on it.” | Must authenticate, authorize, and enforce scope. |
| “With UNIQUE, all retries are safe.” | UNIQUE forbids duplicate keys; it does not solve idempotency and duplicate business side effects. |

## 15. Practice Exercises with Solutions

Exercises below use the **initial data from section 2**, unless the prompt states sequential steps. Practice on a test database and wrap data-modifying commands in transactions so you can explicitly `ROLLBACK`.

### Exercise 1 — Valid Ticket Insertion

Write SQL to insert ticket 109 for customer 10, status `open`, priority 2, unassigned, created/updated at `2026-12-13 16:00:00`. Use the default `version`.

**Answer:**

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
VALUES (
    109, 10, 'Hỏi về đơn hàng', 'open', 2,
    NULL, TIMESTAMP '2026-12-13 16:00:00',
    TIMESTAMP '2026-12-13 16:00:00', NULL
);
```

`version` is omitted so it receives `DEFAULT 1`.

### Exercise 2 — Conditional INSERT

How do you insert ticket 110 only if customer 30 exists? Retry handling is not needed in this exercise.

**Answer:**

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
SELECT
    110, c.customer_id, 'Xác nhận thông tin',
    'open', 1, NULL,
    TIMESTAMP '2026-12-13 16:05:00',
    TIMESTAMP '2026-12-13 16:05:00', NULL
FROM customers AS c
WHERE c.customer_id = 30;
```

If customer 30 does not exist, `SELECT` returns no rows so nothing is inserted. If ticket 110 already exists, PK violation can still occur; dedicated duplicate handling is needed if required by business rules.

### Exercise 3 — Keyed UPDATE Condition

Write SQL to move ticket 104 from `open` to `in_progress`, assign to agent 8, only if unassigned and `version` is 1.

**Answer:**

```sql
UPDATE tickets
SET status = 'in_progress',
    assigned_agent_id = 8,
    updated_at = TIMESTAMP '2026-12-13 16:10:00',
    version = version + 1
WHERE ticket_id = 104
  AND status = 'open'
  AND assigned_agent_id IS NULL
  AND version = 1;
```

On the initial data, **one row** is expected to be modified.

### Exercise 4 — Finding an AND/OR Bug

Can the following `WHERE` clause select tickets of customers other than 20?

```sql
WHERE customer_id = 20 AND status = 'open'
   OR status = 'in_progress'
```

**Answer:** Yes. Ticket 106 belongs to customer 30 yet is `in_progress`, so it gets selected. Fix:

```sql
WHERE customer_id = 20
  AND (status = 'open' OR status = 'in_progress')
```

### Exercise 5 — Finding Rows with NULL

Write a query to inspect the IDs of unassigned tickets.

**Answer:**

```sql
SELECT ticket_id
FROM tickets
WHERE assigned_agent_id IS NULL
ORDER BY ticket_id;
```

Result: **101, 104, 105**.

### Exercise 6 — Conditional Deletion

Test policy permits deleting `cancelled` ticket ID 105 only. Write the SQL and state the risk of omitting `WHERE`.

**Answer:**

```sql
DELETE FROM tickets
WHERE ticket_id = 105
  AND status = 'cancelled';
```

If `WHERE` is omitted, the statement attempts to delete the entire `tickets` table, not just ticket 105.

### Exercise 7 — CHECK and Multi-Column Updates

Why is `UPDATE tickets SET status = 'resolved' WHERE ticket_id = 102` invalid on the initial data? Fix it.

**Answer:** `resolved_at` stays `NULL`, violating the cross-column constraint. Fix:

```sql
UPDATE tickets
SET status = 'resolved',
    resolved_at = TIMESTAMP '2026-12-13 16:20:00',
    updated_at = TIMESTAMP '2026-12-13 16:20:00',
    version = version + 1
WHERE ticket_id = 102
  AND status = 'in_progress'
  AND version = 1;
```

### Exercise 8 — Zero Row Count

An `UPDATE` has `WHERE ticket_id = 999 AND version = 1` and the driver reports 0 rows. Is the SQL syntax wrong?

**Answer:** No. Ticket 999 may not exist or another condition didn't match. 0 rows is a valid result; the application must distinguish business failure from execution error.

### Exercise 9 — Version Conflict

Person A updates ticket 102 from version 1 to 2. Person B still sends `WHERE ticket_id = 102 AND version = 1`. What happens?

**Answer:** Assuming A's change was persisted and no abnormal version rollback occurred, B's statement affects **0 rows**. The application should report a conflict / reload fresh state rather than dropping the version check to force a write.

### Exercise 10 — Foreign Key When Deleting a Customer

Customer 10 has two tickets. With the initial DDL, can you delete customer 10 while leaving tickets 101 and 103 pointing to `customer_id = 10`?

**Answer:** No. The FK forbids remaining tickets from referencing a missing customer. You need an appropriate delete/retention policy; never delete a customer and leave orphan references behind.

### Exercise 11 — EXISTS with Related Data

Write SQL retrieving ticket IDs belonging to customer ID 20 using an `EXISTS` subquery.

**Answer:**

```sql
SELECT t.ticket_id
FROM tickets AS t
WHERE EXISTS (
    SELECT 1
    FROM customers AS c
    WHERE c.customer_id = t.customer_id
      AND c.customer_id = 20
)
ORDER BY t.ticket_id;
```

Result: **102, 105**.

### Exercise 12 — RETURNING and ROLLBACK

Why is testing `UPDATE ... RETURNING` inside `BEGIN; ... ROLLBACK;` useful? Does it guarantee absolute safety?

**Answer:** `RETURNING` lets you inspect which rows actually changed, and `ROLLBACK` cancels uncommitted changes. However, you must still know DBMS transaction/trigger mechanics, check permissions, row counts, concurrency, and business rules; it cannot be treated as absolute protection.

### Exercise 13 — Choosing INSERT or UPDATE

Ticket 101 already exists. To change that ticket's `priority` to 2, do you use `INSERT` or `UPDATE`?

**Answer:** `UPDATE`:

```sql
UPDATE tickets
SET priority = 2,
    updated_at = TIMESTAMP '2026-12-13 16:30:00',
    version = version + 1
WHERE ticket_id = 101
  AND version = 1;
```

`INSERT` with the same `ticket_id` would violate the primary key unless an intentional upsert is used.

### Exercise 14 — Designing Safe Operations

A UI sends “delete row number 3 of the displayed table” and the backend runs `DELETE FROM tickets WHERE ticket_id = 3`. What is wrong?

**Answer:** Displayed row index is not `ticket_id`. The backend must receive the real identifier of the selected row, verify permissions and business conditions, and then delete. Row positions shift under filtering, sorting, or pagination.

### Exercise 15 — Updating and Logging an Event

If resolving ticket 102 is rejected because `version` is no longer 1, should you still insert the `'resolved'` history event?

**Answer:** No. Events must reflect actual state transitions. Use a transaction and `INSERT ... SELECT` from the rows returned by `UPDATE ... RETURNING` in PostgreSQL, or an equivalent mechanism in the application/DBMS. Verify exactly one row before reporting success.

## 16. Checklist Before Shipping DML to an Application

- **Scope:** which rows am I inserting, updating, or deleting? Does `WHERE` match the requirement accurately?
- **Identity:** am I using real keys rather than displayed row numbers or potentially duplicate names?
- **Filters:** did I parenthesize `AND`/`OR`, use `IS NULL` for missing values, and watch out for `NOT IN` with nullable subqueries?
- **Constraints:** do new values satisfy PK, FK, `NOT NULL`, `UNIQUE`, `CHECK`, and business state rules?
- **Related data:** does deleting a parent row impact child rows or history? Could `CASCADE` delete unexpectedly?
- **Security:** are values parameterized, callers authenticated, and permissions/tenant scope enforced in the backend?
- **Concurrency:** are version/status checks, locks, or transaction isolation levels needed?
- **Transactions:** do multi-table changes need to succeed or fail together?
- **Verification:** did I preview with `SELECT`, check row count/`RETURNING`, and handle 0 or unexpected row counts?
- **Recovery and auditing:** are backups, audit trails, retention, soft deletes, or undo mechanisms aligned with critical data?
- **Portability:** do `RETURNING`, `ON CONFLICT`, `UPDATE ... FROM`, and `DELETE ... USING` match the target DBMS?

## Key Takeaways

**`INSERT` adds rows, `UPDATE` modifies rows matching conditions, and `DELETE` removes rows matching conditions.** SQL does not infer “the record currently visible to the user”: you must specify the **exact keys and business conditions**. An `UPDATE` or `DELETE` missing `WHERE` can affect the whole table; an unparenthesized `OR` or faulty `NULL` comparison can likewise cause unintended results.

**DML safety combines multiple layers of defense:** precise `WHERE` conditions, DBMS integrity constraints, parameterization and authorization, affected row-count checks, transactions, and concurrency control. Check before writing, and **confirm success only when the outcome actually matches expectations**—not simply because the SQL ran without throwing an error.

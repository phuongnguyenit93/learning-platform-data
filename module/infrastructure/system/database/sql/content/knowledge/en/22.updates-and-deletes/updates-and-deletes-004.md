# Multi-Row Source Relationships and the Risk of Nondeterministic Updates

In SQL, an `UPDATE` statement does not always assign a constant to a column. Many systems update a target table using data from another table: applying new credit limits from a proposals list, updating selling prices from a price sheet, synchronizing order details from an import source, or flagging customers based on recent events.

A common query in PostgreSQL looks like:

```sql
UPDATE target_table AS t
SET target_column = s.source_value
FROM source_table AS s
WHERE s.business_key = t.business_key;
```

This statement is straightforward only when **each target row matches at most one source row**. If one target row matches two source rows with different values, SQL faces a question: **which row's value should be used?**

With PostgreSQL's `UPDATE ... FROM`, if a target row matches multiple source rows, the target row is still updated only once, yet **which source row gets used cannot be reliably predicted**. The query may succeed without error while producing results dependent on how the DBMS executes it. This is the **nondeterministic update** hazard—very different from an intentional update following a "latest record" rule.

This lesson belongs to **Database SQL → Updates and Deletes → Multi-Row Source Relationships and the Risk of Nondeterministic Updates**. Key topics include:

- Understanding join row counts between the **target table** and **source table**.
- Detecting one-to-many relationships before updating.
- Distinguishing `UPDATE ... FROM`, scalar subqueries, `MERGE`, and `DELETE ... USING`.
- Selecting **exactly one source row** via unique keys, constraints, `ROW_NUMBER`, `DISTINCT ON`, or meaningful aggregation rules.
- Handling ties, `NULL`, concurrent updates, transactions, and result verification.
- Comparing differences across PostgreSQL, SQL Server, MySQL, and Oracle.

Primary hands-on examples use **PostgreSQL**. Write queries are clearly separated from diagnostic queries so learners never accidentally turn dangerous examples into operations on live data.

## 1. A Join Condition Does Not Automatically Guarantee One Source per Target

Consider two tables:

```text
accounts (target)                  proposals (source)

account_id | credit_limit          proposal_id | account_id | proposed_limit
-----------+-------------          ------------+------------+---------------
101        | 1000                  1            | 101        | 1200
102        | 1500                  2            | 101        | 1800
                                   3            | 102        | 1600
```

When joining on `account_id`:

```sql
SELECT a.account_id,
       a.credit_limit,
       p.proposal_id,
       p.proposed_limit
FROM accounts AS a
JOIN proposals AS p
  ON p.account_id = a.account_id;
```

we receive:

| account_id | Current credit_limit | proposal_id | proposed_limit |
| ---: | ---: | ---: | ---: |
| 101 | 1000 | 1 | 1200 |
| 101 | 1000 | 2 | 1800 |
| 102 | 1500 | 3 | 1600 |

There are **three joined result rows**, even though there are only **two target rows**. For account 101, both proposal 1 and proposal 2 satisfy the condition. Writing `SET credit_limit = p.proposed_limit` leaves it unspecified whether to use **1200 or 1800**.

### Three Quantities to Distinguish

| Quantity | Meaning |
| --- | --- |
| **Target row count** | Number of records in the target table eligible to change |
| **JOIN match pair count** | Number of `(target, source)` pairs satisfying the condition |
| **Source rows per target** | Number of candidate values available to supply a single target row |

If a target matches multiple sources, the number of joined pairs can exceed the number of target rows. A `JOIN` does not automatically pick the single best source, even when the target query only has one row per primary key.

### Three Common Relationship Cardinalities

- **One-to-one:** each target has one source. Usually the simplest form to update when the source has an appropriate unique key.
- **One-to-many:** one target has multiple sources, such as multiple proposal versions. Requires a selection or aggregation rule.
- **Many-to-many:** both sides can have multiple rows for a join key. If an update relies on this relationship without clear grain, the risk of data corruption is even higher.

Never assume `WHERE s.key = t.key` "guarantees key uniqueness": that is only an **equality predicate**, not a **uniqueness constraint**.

## 2. PostgreSQL Practice Data

The examples below use two temporary tables. Create them in **a dedicated PostgreSQL practice session**, never against active production tables.

- `credit_accounts_275`: **target** table, one row per account.
- `credit_proposals_275`: **source** table, where each account may have multiple limit-adjustment proposals.

### 2.1. Target Table

```sql
CREATE TEMP TABLE credit_accounts_275 (
    account_id             INTEGER PRIMARY KEY,
    customer_name          TEXT NOT NULL,
    tier                   TEXT NOT NULL,
    credit_limit           NUMERIC(12, 2) NOT NULL,
    last_proposal_id       INTEGER
);

INSERT INTO credit_accounts_275
    (account_id, customer_name, tier, credit_limit, last_proposal_id)
VALUES
    (101, 'An',   'BASIC',    1000.00, NULL),
    (102, 'Bình', 'BASIC',    1500.00, NULL),
    (103, 'Chi',  'STANDARD', 2000.00, NULL),
    (104, 'Dũng', 'BASIC',     900.00, NULL),
    (105, 'Hà',   'BASIC',    1100.00, NULL);
```

`account_id` is the primary key. Each account has only **one target record**, and `credit_limit` does not allow `NULL`.

### 2.2. Source Table Containing Conflict Cases

```sql
CREATE TEMP TABLE credit_proposals_275 (
    proposal_id    INTEGER PRIMARY KEY,
    account_id     INTEGER NOT NULL,
    approved_at    TIMESTAMP NOT NULL,
    proposed_limit NUMERIC(12, 2),
    proposed_tier  TEXT NOT NULL,
    proposal_status TEXT NOT NULL,
    note           TEXT
);

INSERT INTO credit_proposals_275
    (proposal_id, account_id, approved_at,
     proposed_limit, proposed_tier, proposal_status, note)
VALUES
    (1, 101, TIMESTAMP '2026-06-01 09:00:00',
     1200.00, 'SILVER', 'APPROVED', 'Old proposal'),

    (2, 101, TIMESTAMP '2026-06-10 09:00:00',
     1800.00, 'GOLD', 'APPROVED', 'New proposal'),

    (3, 102, TIMESTAMP '2026-06-04 10:00:00',
     1600.00, 'SILVER', 'APPROVED', 'Single approved proposal'),

    (4, 103, TIMESTAMP '2026-06-05 08:00:00',
     2100.00, 'GOLD', 'APPROVED', 'Same timestamp A'),

    (5, 103, TIMESTAMP '2026-06-05 08:00:00',
     2200.00, 'PLATINUM', 'APPROVED', 'Same timestamp B'),

    (6, 104, TIMESTAMP '2026-06-06 10:00:00',
     NULL, 'SILVER', 'APPROVED', 'Missing limit'),

    (7, 106, TIMESTAMP '2026-06-12 10:00:00',
     2500.00, 'GOLD', 'APPROVED', 'No target account'),

    (8, 102, TIMESTAMP '2026-06-11 08:00:00',
     1750.00, 'GOLD', 'REJECTED', 'Rejected proposal');
```

Inspect the source data:

```sql
SELECT proposal_id,
       account_id,
       approved_at,
       proposed_limit,
       proposed_tier,
       proposal_status
FROM credit_proposals_275
ORDER BY account_id, approved_at, proposal_id;
```

Cases to distinguish:

| Account | Corresponding Source | Issue |
| --- | --- | --- |
| 101 | Approved proposals 1 and 2 | Has **two source rows** with different limits |
| 102 | Approved proposal 3, rejected proposal 8 | Must filter **approved status**, not blindly pick the latest record |
| 103 | Approved proposals 4 and 5, identical `approved_at` | Has a **tie** when sorting by time |
| 104 | Approved proposal 6, but `proposed_limit = NULL` | Needs a policy for missing values |
| 105 | No proposals | Must not assign `NULL` if only updating accounts with valid data |
| 106 | Has proposal 7, no matching account | Source **with no target**; a plain `UPDATE` must not invent a target row |

Business definition in this lesson: use only proposals with `proposal_status = 'APPROVED'` and `proposed_limit IS NOT NULL`; if an account has multiple valid proposals, choose the **latest `approved_at`**, then use the **larger `proposal_id` as tie-breaker**.

This is an **illustrative rule**, not a universal requirement for every credit system. Production systems may require effective-status flags and stricter tie-resolution rules.

## 3. Previewing JOIN Results Before UPDATE

Before running an update driven by another source, turn its join logic into a `SELECT` to inspect the candidate set.

```sql
SELECT
    a.account_id,
    a.credit_limit AS old_limit,
    p.proposal_id,
    p.proposed_limit,
    p.approved_at
FROM credit_accounts_275 AS a
JOIN credit_proposals_275 AS p
  ON p.account_id = a.account_id
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL
ORDER BY a.account_id, p.approved_at, p.proposal_id;
```

Result:

| account_id | old_limit | proposal_id | proposed_limit |
| ---: | ---: | ---: | ---: |
| 101 | 1000 | 1 | 1200 |
| 101 | 1000 | 2 | 1800 |
| 102 | 1500 | 3 | 1600 |
| 103 | 2000 | 4 | 2100 |
| 103 | 2000 | 5 | 2200 |

There are only **3 target accounts** (101, 102, 103), yet **5 matching pairs**. Updating directly from `p.proposed_limit` leaves accounts 101 and 103 without a single source.

### Counting Source Rows per Target Row

```sql
SELECT
    a.account_id,
    COUNT(*) AS candidate_rows,
    COUNT(DISTINCT p.proposed_limit) AS distinct_limits
FROM credit_accounts_275 AS a
JOIN credit_proposals_275 AS p
  ON p.account_id = a.account_id
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL
GROUP BY a.account_id
ORDER BY a.account_id;
```

| account_id | candidate_rows | distinct_limits |
| ---: | ---: | ---: |
| 101 | 2 | 2 |
| 102 | 1 | 1 |
| 103 | 2 | 2 |

`COUNT(*)` measures actual candidate rows, while `COUNT(DISTINCT proposed_limit)` measures distinct **limit values**. Both are useful; however, **even if two sources happen to have the same value**, the relationship still has multiple rows and can cause problems later when updating additional columns or using `MERGE`.

### Finding Targets with Duplicate Sources

```sql
SELECT p.account_id,
       COUNT(*) AS matching_proposals
FROM credit_proposals_275 AS p
JOIN credit_accounts_275 AS a
  ON a.account_id = p.account_id
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL
GROUP BY p.account_id
HAVING COUNT(*) > 1
ORDER BY p.account_id;
```

Result is **101 and 103**, each having two valid proposals.

Note: `GROUP BY` must follow the **identifying key of the target row**. If the key is `(tenant_id, account_id)`, grouping only by `account_id` conflates accounts belonging to different tenants.

## 4. PostgreSQL UPDATE ... FROM and Nondeterministic Source Selection

The statement below looks reasonable on the surface, yet **violates the stated business rule**:

```sql
-- INTENTIONALLY UNSAFE example: do not execute.
-- When a.account_id matches multiple p rows, which source value is chosen
-- is not guaranteed by approved_at or proposal_id.
--
-- UPDATE credit_accounts_275 AS a
-- SET credit_limit = p.proposed_limit,
--     tier         = p.proposed_tier,
--     last_proposal_id = p.proposal_id
-- FROM credit_proposals_275 AS p
-- WHERE p.account_id = a.account_id
--   AND p.proposal_status = 'APPROVED'
--   AND p.proposed_limit IS NOT NULL;
```

In PostgreSQL, `UPDATE ... FROM` joins the target table with source relations. If the join produces **multiple rows for the same target row**, **one** source row will be used to update that target, with no guarantee of which one.

Accordingly:

- For account **101**, `credit_limit` might receive 1200 or 1800 depending on which source row is used.
- For account **103**, `credit_limit` might receive 2100 or 2200.
- For account **102**, considering only `APPROVED` proposals, there is one candidate: 1600.
- For account **104**, `proposed_limit IS NOT NULL` prevents writing a missing value into `credit_limit NOT NULL`.
- For account **105**, there is no source, so it is not updated by this statement.

**Do not try to infer results from "which row was inserted first," "larger proposal ID," "table has an index," or "SELECT appeared sorted."** No `ORDER BY` governs source selection inside an ambiguous `UPDATE ... FROM`.

### Why Can Results Look Consistent Repeatedly Yet Still Be Wrong?

An execution plan may repeatedly pick the same source on a small dataset. That never becomes a contract on **selection order**:

- Changing table statistics can make the planner choose a different plan.
- Adding or dropping an index can alter row encounter order.
- Growing row counts or shifting distributions can change the join strategy.
- Upgrading DBMS versions or changing settings can alter execution behavior.

**"It always returned 1800 on my machine" does not prove the SQL query specified 1800.**

### Nondeterministic Selection, Not Sequential Double Updates

Do not imagine PostgreSQL runs:

```text
UPDATE account 101 SET limit = 1200;
UPDATE account 101 SET limit = 1800;
```

and keeps "the last value." Under PostgreSQL's `UPDATE ... FROM` semantics, each target row is updated once per statement, and **which joined source row is used is unspecified**. That is a source-selection hazard, not merely assignment ordering.

## 5. Root Solution: Guarantee At Most One Source Row per Target

There are two core design approaches:

1. **Data constraint:** if the relationship is inherently one-to-one, enforce uniqueness on the source along the relationship key.
2. **Select or aggregate:** if the relationship is inherently one-to-many, write a rule reducing candidates to **one deterministic result** before updating.

### 5.1. Unique Constraint When Data Must Truly Be One-to-One

For example, a profile table `account_profiles` requiring at most one row per `account_id`:

```sql
-- Illustrative separate schema; not for multi-version proposal tables.
CREATE TEMP TABLE account_profiles_275 (
    account_id INTEGER PRIMARY KEY,
    new_tier TEXT NOT NULL
);
```

The primary key makes it impossible for an `account_id` to have two profiles in the table. An `UPDATE ... FROM account_profiles_275` joined on `account_id` will match at most one profile per account, **provided the join uses the right key**.

However, `credit_proposals_275` is designed to retain **a history of multiple proposals**, so you cannot put `UNIQUE(account_id)` on it while keeping all versions. Wrong constraints can break historical business requirements.

### 5.2. Conditional Unique Constraint

If the application has a concept of "each account may have only one currently active proposal," PostgreSQL supports a **partial unique index** where appropriate:

```sql
-- Example in another schema having an is_current column:
-- CREATE UNIQUE INDEX one_current_proposal_per_account
-- ON account_proposals (account_id)
-- WHERE is_current = TRUE;
```

This is only a sketch and does not apply directly to the practice table because `credit_proposals_275` lacks an `is_current` column.

Conditional uniqueness also requires write-path control: who may set `is_current`, how transitions occur in a transaction, and what happens under concurrent edits.

### 5.3. Constraints Do Not Replace Exact JOIN Conditions

Even if the source has `UNIQUE(tenant_id, account_id)`, a join using only `account_id` can still match the wrong tenant or multiple rows across tenants. Ensure **the entire business key** is included in the `JOIN` condition.

## 6. Selecting a Deterministic Source with ROW_NUMBER

This is a readable and relatively portable pattern for the **"latest approved record"** problem.

Idea:

1. Filter valid proposals.
2. Number rows within each `account_id`.
3. Sort `approved_at DESC` to prioritize the most recent timestamp.
4. Add `proposal_id DESC` as a **tie-breaker key**.
5. Keep only `rn = 1`.
6. Update from the selected set, where each `account_id` has at most one row.

### Step 1: Preview the Selected Source

```sql
WITH ranked_proposals AS (
    SELECT
        p.proposal_id,
        p.account_id,
        p.approved_at,
        p.proposed_limit,
        p.proposed_tier,
        ROW_NUMBER() OVER (
            PARTITION BY p.account_id
            ORDER BY p.approved_at DESC,
                     p.proposal_id DESC
        ) AS rn
    FROM credit_proposals_275 AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
SELECT proposal_id,
       account_id,
       approved_at,
       proposed_limit,
       proposed_tier
FROM ranked_proposals
WHERE rn = 1
ORDER BY account_id;
```

Result:

| account_id | proposal_id | proposed_limit | proposed_tier |
| ---: | ---: | ---: | --- |
| 101 | 2 | 1800 | GOLD |
| 102 | 3 | 1600 | SILVER |
| 103 | 5 | 2200 | PLATINUM |
| 106 | 7 | 2500 | GOLD |

`106` appears in the **selected source** but has no corresponding target row; when running `UPDATE` joined with accounts, it does not create a new account.

Account `104` has no candidate because `proposed_limit` is missing. Account `105` has no proposals.

### Why Is proposal_id DESC Needed?

For account 103, proposals 4 and 5 share the **same `approved_at`**. If you only write:

```sql
ROW_NUMBER() OVER (
    PARTITION BY account_id
    ORDER BY approved_at DESC
)
```

assigning `rn = 1` between rows 4 and 5 is unstable because they tie on the sole criterion.

Adding `proposal_id DESC` deterministically selects proposal 5. Because `proposal_id` is a unique primary key, all candidates for the same account have a total order on `(approved_at, proposal_id)`.

**Tie-breaking is not syntactic decoration.** If business rules forbid using a larger ID as priority, provide a justified criterion: status precedence, approval level, unique version, or system-ingestion timestamp. Never pick a row arbitrarily just to make a query run.

### Step 2: Safe UPDATE Inside a Transaction

The example below mutates the temporary table, then **runs ROLLBACK at the end**. Execute only on the practice dataset.

```sql
BEGIN;

WITH ranked_proposals AS (
    SELECT
        p.proposal_id,
        p.account_id,
        p.proposed_limit,
        p.proposed_tier,
        ROW_NUMBER() OVER (
            PARTITION BY p.account_id
            ORDER BY p.approved_at DESC,
                     p.proposal_id DESC
        ) AS rn
    FROM credit_proposals_275 AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
),
chosen_proposals AS (
    SELECT proposal_id,
           account_id,
           proposed_limit,
           proposed_tier
    FROM ranked_proposals
    WHERE rn = 1
)
UPDATE credit_accounts_275 AS a
SET credit_limit     = c.proposed_limit,
    tier             = c.proposed_tier,
    last_proposal_id = c.proposal_id
FROM chosen_proposals AS c
WHERE a.account_id = c.account_id
RETURNING
    a.account_id,
    a.credit_limit,
    a.tier,
    a.last_proposal_id;

SELECT account_id,
       credit_limit,
       tier,
       last_proposal_id
FROM credit_accounts_275
ORDER BY account_id;

ROLLBACK;
```

Expected state inside the transaction:

| account_id | credit_limit | tier | last_proposal_id |
| ---: | ---: | --- | ---: |
| 101 | 1800 | GOLD | 2 |
| 102 | 1600 | SILVER | 3 |
| 103 | 2200 | PLATINUM | 5 |
| 104 | 900 | BASIC | `NULL` |
| 105 | 1100 | BASIC | `NULL` |

`UPDATE ... RETURNING` returns only the updated rows (101, 102, 103); row order from `RETURNING` is not guaranteed without an outer sorting query. The subsequent `SELECT` inspects the full target table state inside the transaction.

`ROLLBACK` restores the temporary table to its pre-example state. Replacing `ROLLBACK` with `COMMIT` keeps changes in the practice session until the temporary table is dropped or the session ends.

### Why Is Selecting Exactly One Row Essential?

The `chosen_proposals` CTE has **at most one row per `account_id`**, so the update join no longer has to choose between proposal 1 or 2, or between proposal 4 or 5.

The chosen source also keeps **the full set of columns from that same proposal**: limit, tier, and proposal ID all come from one exact row.

## 7. PostgreSQL DISTINCT ON: Compact Option for One Row per Key

PostgreSQL offers `DISTINCT ON`, handy when you need **the first row per key group**:

```sql
SELECT DISTINCT ON (p.account_id)
       p.account_id,
       p.proposal_id,
       p.proposed_limit,
       p.proposed_tier,
       p.approved_at
FROM credit_proposals_275 AS p
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL
ORDER BY p.account_id,
         p.approved_at DESC,
         p.proposal_id DESC;
```

The selected source matches `ROW_NUMBER() ... WHERE rn = 1`.

### Reading the Rule

- `DISTINCT ON (account_id)`: keeps **one row** per account.
- `ORDER BY account_id`: groups rows by account and satisfies PostgreSQL's syntax requirement.
- `approved_at DESC`: prioritizes newer proposals.
- `proposal_id DESC`: breaks ties on matching timestamps.

This is **PostgreSQL-specific syntax** and cannot be copied verbatim to SQL Server or MySQL.

### UPDATE from DISTINCT ON

```sql
BEGIN;

WITH chosen AS (
    SELECT DISTINCT ON (p.account_id)
           p.account_id,
           p.proposal_id,
           p.proposed_limit,
           p.proposed_tier
    FROM credit_proposals_275 AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
    ORDER BY p.account_id,
             p.approved_at DESC,
             p.proposal_id DESC
)
UPDATE credit_accounts_275 AS a
SET credit_limit     = c.proposed_limit,
    tier             = c.proposed_tier,
    last_proposal_id = c.proposal_id
FROM chosen AS c
WHERE c.account_id = a.account_id;

ROLLBACK;
```

`DISTINCT ON` is concise, yet **`ORDER BY` expressing proper priority and tie-breaking** remains mandatory. Writing `DISTINCT ON (account_id)` without a reliable ordering makes "first row" nondeterministic.

## 8. LATERAL and Subqueries Selecting TOP 1 / LIMIT 1

Another approach performs **source selection per target row**, useful when each account needs its latest matching record based on correlated criteria.

### PostgreSQL LEFT JOIN LATERAL to Inspect First

```sql
SELECT
    a.account_id,
    a.credit_limit AS old_limit,
    p.proposal_id,
    p.proposed_limit,
    p.proposed_tier
FROM credit_accounts_275 AS a
LEFT JOIN LATERAL (
    SELECT
        p.proposal_id,
        p.proposed_limit,
        p.proposed_tier
    FROM credit_proposals_275 AS p
    WHERE p.account_id = a.account_id
      AND p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
    ORDER BY p.approved_at DESC,
             p.proposal_id DESC
    LIMIT 1
) AS p ON TRUE
ORDER BY a.account_id;
```

Result:

| account_id | old_limit | proposal_id | proposed_limit |
| ---: | ---: | ---: | ---: |
| 101 | 1000 | 2 | 1800 |
| 102 | 1500 | 3 | 1600 |
| 103 | 2000 | 5 | 2200 |
| 104 | 900 | `NULL` | `NULL` |
| 105 | 1100 | `NULL` | `NULL` |

`LATERAL` lets the subquery reference `a.account_id` from the current target row. `LIMIT 1` is valid only because of the **complete `ORDER BY`**.

If you drop `ORDER BY`:

```sql
-- Unsafe when multiple candidates exist:
-- SELECT ...
-- FROM credit_proposals_275 AS p
-- WHERE p.account_id = a.account_id
-- LIMIT 1;
```

then "an arbitrary row" does not become the business-correct source merely because of `LIMIT 1`.

In SQL Server, similar patterns are typically expressed with `OUTER APPLY` and `TOP (1) ... ORDER BY ...`; exact syntax differs from PostgreSQL.

### Why Not Always Choose LATERAL?

Per-row selection can work well for certain index patterns and target counts, but performance must be measured on real data. With millions of accounts and a large history table, the optimizer has multiple planning choices; you cannot claim `LATERAL` is always faster than `ROW_NUMBER` or vice versa.

## 9. When Multiple Sources Exist, Aggregation Is Another Option

Not every one-to-many relationship requires **picking one row**. Sometimes business logic wants to **aggregate all sources**.

For example, if an account has multiple incremental adjustment lines and the goal is the total approved adjustment amount:

```sql
WITH totals AS (
    SELECT
        account_id,
        SUM(proposed_limit) AS combined_amount
    FROM credit_proposals_275
    WHERE proposal_status = 'APPROVED'
      AND proposed_limit IS NOT NULL
    GROUP BY account_id
)
SELECT account_id, combined_amount
FROM totals
ORDER BY account_id;
```

The query produces **at most one row per account** because of `GROUP BY account_id`. Yet note carefully: in this lesson's dataset, `proposed_limit` is a **replacement limit**, not "an incremental adjustment to sum." Thus **summing proposed limits is wrong in business terms** even though the SQL runs.

### Picking the Right Function for the Right Meaning

| Source Table Semantics | Typically Appropriate Handling |
| --- | --- |
| Multiple charges/credits to sum | `SUM(amount)` grouped by target key |
| Multiple events to count | `COUNT(*)` or `COUNT(event_id)` |
| Multiple test scores, needing highest | `MAX(score)` when policy genuinely specifies maximum |
| Multiple config versions, needing latest | Pick **one complete row** by timestamp and tie-breaker key |
| Multiple proposals, only one active approved version | Data constraint or filter by active effective status |
| Multiple source rows due to missing join key | **Fix the JOIN condition**, never aggregate to hide the bug |

**`GROUP BY` produces one row per target, but does not prove the aggregated value is semantically right.**

## 10. Do Not Take MAX of Individual Columns and Stitch a Fake Record Together

A deceptively simple attempt:

```sql
-- Intentionally semantically wrong if you need one complete proposal.
SELECT
    account_id,
    MAX(proposed_limit) AS chosen_limit,
    MAX(proposed_tier) AS chosen_tier
FROM credit_proposals_275
WHERE proposal_status = 'APPROVED'
  AND proposed_limit IS NOT NULL
GROUP BY account_id;
```

This produces one row per account, yet `MAX(proposed_limit)` and `MAX(proposed_tier)` are computed **independently**:

- For account 101, the largest limit is **1800** (proposal 2, tier GOLD).
- The largest tier name in alphabetical order is **SILVER** (proposal 1), because `'SILVER'` sorts after `'GOLD'`.

The result fabricates the pair **(1800, SILVER)**, which **does not exist on any proposal**.

This is the *mixing attributes across rows* bug: taking attributes from different source rows and combining them into a nonexistent "record."

If business logic wants the latest record, **rank rows** with `ROW_NUMBER`/`DISTINCT ON`, then read **every column from the single chosen row**.

### MAX on Timestamp Followed by Self-Join Still Has a Tie Trap

```sql
WITH max_dates AS (
    SELECT account_id,
           MAX(approved_at) AS latest_approved_at
    FROM credit_proposals_275
    WHERE proposal_status = 'APPROVED'
      AND proposed_limit IS NOT NULL
    GROUP BY account_id
)
SELECT p.*
FROM credit_proposals_275 AS p
JOIN max_dates AS m
  ON p.account_id = m.account_id
 AND p.approved_at = m.latest_approved_at
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL;
```

Account **103** still yields **two rows**, because proposals 4 and 5 share `approved_at`. The "take `MAX(timestamp)` and join back" pattern fails to eliminate ties when timestamps are not unique.

You still need a **tie-breaker rule** or a constraint ensuring two versions cannot share the same timestamp per business key.

## 11. SELECT DISTINCT Does Not Solve Every Case

Some try fixing source multiplicity with:

```sql
SELECT DISTINCT
       account_id,
       proposed_limit,
       proposed_tier
FROM credit_proposals_275
WHERE proposal_status = 'APPROVED';
```

`DISTINCT` only eliminates rows that are **identical across all selected columns**. It does not merge account 101's limits 1200 and 1800, nor account 103's limits 2100 and 2200.

If you select only:

```sql
SELECT DISTINCT account_id
FROM credit_proposals_275;
```

you get one row per account, **but you threw away the values to update**. A set containing only `account_id` cannot tell you which proposal's limit and tier to assign.

### When DISTINCT Makes Sense

`DISTINCT` is useful when the source has **exact duplicate rows** and you only need the set of existing keys. For multi-column updates requiring **one deterministic source version**, you must use a row-selection rule rather than deduplicating selected fields.

## 12. Scalar Subquery: Explicit Error When Multiple Rows Exist

PostgreSQL allows updating a column using a **scalar subquery**:

```sql
-- Illustration only: DO NOT run this UPDATE on sample data.
--
-- UPDATE credit_accounts_275 AS a
-- SET credit_limit = (
--     SELECT p.proposed_limit
--     FROM credit_proposals_275 AS p
--     WHERE p.account_id = a.account_id
--       AND p.proposal_status = 'APPROVED'
--       AND p.proposed_limit IS NOT NULL
-- );
```

A subquery used as a **scalar value** is expected to return **at most one row and one column**:

- One row → uses that column value.
- Zero rows → scalar result is `NULL`.
- **More than one row** → PostgreSQL throws an error like "more than one row returned by a subquery used as an expression."

For account 101, the subquery returns two limits. Unlike `UPDATE ... FROM`, PostgreSQL will **not silently pick one** of the two results in a scalar subquery.

### Using SELECT to Observe the Error Without Updating

```sql
-- PostgreSQL: diagnostic query intentionally causing >1 row error.
-- Run separately to observe the DBMS error without modifying data.
SELECT (
    SELECT p.proposed_limit
    FROM credit_proposals_275 AS p
    WHERE p.account_id = 101
      AND p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
) AS ambiguous_value;
```

Because account 101 has two valid proposals, PostgreSQL raises an error instead of picking 1200 or 1800.

### Another Trap: No Source Row

If the scalar subquery returns zero rows for account 105, it evaluates to `NULL`. Since `credit_limit` in the practice table is `NOT NULL`, an unfiltered update across all accounts will fail trying to assign `NULL`.

When sources can be missing, decide explicitly:

- **Leave unchanged** target rows without proposals.
- **Raise an error** for operator review.
- **Assign a default** if business policy permits.

Never default blindly to `COALESCE(NULL,0)` for a credit limit.

### When Is a Scalar Subquery Reasonable?

When the schema or query already **guarantees at most one row**, a scalar subquery expresses the relationship clearly. Failing fast on multiple rows can be an advantage for catching dirty data. Still, it does not pick the latest version on its own; to pick one, write an explicit rule such as `ORDER BY ... LIMIT 1` where supported, or prepare a unique source set.

## 13. MERGE: Do Not Expect It to Pick One Source Automatically

`MERGE` reconciles a source against a target to `UPDATE`, `INSERT`, or `DELETE` conditionally. It is **not** a magic cure for multi-row source relationships.

PostgreSQL 15+ example:

```sql
-- Syntax illustration; DO NOT run before making source unique.
--
-- MERGE INTO credit_accounts_275 AS a
-- USING credit_proposals_275 AS p
-- ON a.account_id = p.account_id
-- WHEN MATCHED
--      AND p.proposal_status = 'APPROVED'
--      AND p.proposed_limit IS NOT NULL
-- THEN UPDATE
--      SET credit_limit = p.proposed_limit,
--          tier = p.proposed_tier;
```

If multiple source rows match the same target row and attempt to update it multiple times, PostgreSQL `MERGE` can **throw a cardinality error** instead of picking arbitrarily. Exact behavior depends on conditions, actions, and version, so verify your specific query.

Oracle can also raise an error such as `ORA-30926` when a source set is unstable for `MERGE`; exact conditions and handling depend on version, data, and actions. Avoid oversimplifying to "every MERGE with duplicate sources throws the exact same error" across all DBMSs.

### Preparing the Source Before MERGE

A clean approach is selecting the source first:

```sql
WITH ranked AS (
    SELECT
        p.*,
        ROW_NUMBER() OVER (
            PARTITION BY account_id
            ORDER BY approved_at DESC, proposal_id DESC
        ) AS rn
    FROM credit_proposals_275 AS p
    WHERE proposal_status = 'APPROVED'
      AND proposed_limit IS NOT NULL
),
chosen AS (
    SELECT account_id,
           proposal_id,
           proposed_limit,
           proposed_tier
    FROM ranked
    WHERE rn = 1
)
SELECT *
FROM chosen
ORDER BY account_id;
```

Only once `chosen` satisfies "at most one source per target key" should it feed `MERGE` or `UPDATE ... FROM`.

### MERGE Also Carries Responsibility for Unmatched Rows

With proposal 106, the source exists while the target account does not. In a pure `UPDATE`, this source creates no new row. With `MERGE ... WHEN NOT MATCHED THEN INSERT`, it **can insert a new target row** if conditions and data are valid.

That is completely different behavior; before choosing `MERGE`, confirm whether creating new target records is allowed.

## 14. DELETE ... USING and Multi-Row Source Relationships

The issue in **DELETE** is related to **UPDATE**, though not identical.

PostgreSQL allows:

```sql
DELETE FROM target_table AS t
USING source_table AS s
WHERE s.business_key = t.business_key
  AND s.some_condition;
```

If a target row matches **multiple source rows**, the target row itself is only deleted **once**. There is no "which source row supplies the column value" ambiguity as in `UPDATE ... FROM`.

However, multiple source rows can still cause:

- **Unintended** deletion of target rows if the join condition lacks key columns.
- Translating "delete only if all proposals are invalid" mistakenly into "delete if one invalid proposal exists."
- Using a `JOIN` result count to predict deleted rows and getting a larger number than the actual target rows.
- Misplaced `OR`/`AND` conditions widening the delete scope.

### Business Bug Example: Having One Rejected Proposal

```sql
-- DANGEROUS: syntax example only; do not execute.
--
-- DELETE FROM credit_accounts_275 AS a
-- USING credit_proposals_275 AS p
-- WHERE p.account_id = a.account_id
--   AND p.proposal_status = 'REJECTED';
```

This targets **account 102** because it has rejected proposal 8, even though **account 102 also has approved proposal 3**. If the intent is "delete accounts only when no valid proposal exists," matching `EXISTS` on a rejected proposal implements the **wrong rule**.

### Using NOT EXISTS for Negative Conditions

Another business example: find accounts **that have never had any proposals**.

```sql
SELECT a.account_id,
       a.customer_name
FROM credit_accounts_275 AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM credit_proposals_275 AS p
    WHERE p.account_id = a.account_id
)
ORDER BY a.account_id;
```

The result is **account 105**.

When deleting by this exact rule in a practice environment, wrap it in a transaction:

```sql
-- Run only on temp tables and ROLLBACK after checking.
BEGIN;

DELETE FROM credit_accounts_275 AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM credit_proposals_275 AS p
    WHERE p.account_id = a.account_id
)
RETURNING a.account_id, a.customer_name;

ROLLBACK;
```

`NOT EXISTS` expresses: "there is **no** proposal row at all matching this account." It does not care how many proposals other accounts have; when properly correlated, source multiplicity causes no ambiguity.

### Difference Among Three Delete Requirements

| Business Requirement | Logic to Reason About |
| --- | --- |
| Delete accounts with **at least one** rejected proposal | `EXISTS` with `status = 'REJECTED'` |
| Delete accounts with **no proposals at all** | `NOT EXISTS` on account key |
| Delete accounts with **no valid proposals** | `NOT EXISTS` with `APPROVED` and valid-value predicates inside |

The last two `NOT EXISTS` cases differ. Account 104 has a proposal with `NULL` limit: it **is not missing all proposals**, yet it **lacks a valid proposal** per this lesson's convention.

Do not swap these conditions just because both contain the word "no."

## 15. Finding Duplicate Sources and Clarifying "All" vs. "Exists"

Many update/delete requirements contain phrases like "at least one," "none," "all," "latest," or "highest priority." Each maps to a distinct structure.

### "Has at Least One Valid Record"

```sql
SELECT a.account_id
FROM credit_accounts_275 AS a
WHERE EXISTS (
    SELECT 1
    FROM credit_proposals_275 AS p
    WHERE p.account_id = a.account_id
      AND p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
ORDER BY a.account_id;
```

Result: **101, 102, 103**.

### "Has No Valid Records"

```sql
SELECT a.account_id
FROM credit_accounts_275 AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM credit_proposals_275 AS p
    WHERE p.account_id = a.account_id
      AND p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
ORDER BY a.account_id;
```

Result: **104 and 105**.

### "Has Exactly One Valid Record"

```sql
SELECT a.account_id,
       COUNT(*) AS valid_proposal_count
FROM credit_accounts_275 AS a
JOIN credit_proposals_275 AS p
  ON p.account_id = a.account_id
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL
GROUP BY a.account_id
HAVING COUNT(*) = 1
ORDER BY a.account_id;
```

Result: **102**.

### "Pick the Latest Valid Record"

Requires `ROW_NUMBER`, `DISTINCT ON`, or another deterministic single-row selection with a tie-breaking `ORDER BY`. `EXISTS` only confirms existence; it **does not supply the limit value to assign**.

## 16. NULL in Sources and Join Conditions

`NULL` is not 0, nor does it default to "keep the old value."

In the sample table, proposal 6 for account 104 has `proposed_limit = NULL`. If you drop the filter and update:

```sql
-- DO NOT RUN: assigning NULL to credit_limit NOT NULL
-- will trigger a PostgreSQL constraint error.
--
-- UPDATE credit_accounts_275 AS a
-- SET credit_limit = p.proposed_limit
-- FROM credit_proposals_275 AS p
-- WHERE p.account_id = a.account_id
--   AND p.proposal_status = 'APPROVED';
```

assigning `NULL` to `credit_limit` is rejected by the constraint. If the target column were nullable, the operation could overwrite a known value with missing data—which is not automatically right either.

### COALESCE Does Not Solve Multi-Row Source Data

```sql
-- Example only; DOES NOT fix one-target-many-sources:
SET credit_limit = COALESCE(p.proposed_limit, a.credit_limit)
```

This preserves the old limit when **the chosen source** has a `NULL` limit, but it **does not determine which source gets chosen** when an account has multiple proposals.

Resolve two independent questions separately:

1. **Which source row is valid and prioritized?**
2. **If the chosen source's column is NULL, what should happen?**

Do not use `COALESCE` to sweep dirty data under the rug or skip source disambiguation.

### NULL in Join Keys

The condition:

```sql
p.account_id = a.account_id
```

does not match if either side is `NULL` because the comparison evaluates to UNKNOWN. In the sample tables, both keys are non-`NULL`. With optional keys, establish the data contract before using `IS NOT DISTINCT FROM` to treat two `NULL`s as equal.

Two "unknown" values do not automatically prove they belong to the same entity.

## 17. Composite Keys and Cross-Tenant Update Risk

In multi-tenant systems, an ID may only be unique **within a single tenant**.

```text
tenant_id | account_id
----------+-----------
T1        | 101
T2        | 101
```

If the target table has key `(tenant_id, account_id)`, an update joining only on `account_id`:

```sql
-- Wrong if the same account_id exists across multiple tenants:
-- ON s.account_id = t.account_id
```

can match T2's source onto T1's account, or create multiple sources for a single target.

The proper predicate needs all key components:

```sql
-- Correct composite key pattern:
-- ON s.tenant_id  = t.tenant_id
-- AND s.account_id = t.account_id
```

And if using `ROW_NUMBER` to pick one source per target:

```sql
ROW_NUMBER() OVER (
    PARTITION BY tenant_id, account_id
    ORDER BY approved_at DESC, proposal_id DESC
)
```

Partitioning only by `account_id` pits one tenant's proposal against another tenant's proposal even if the subsequent `UPDATE` uses both key columns.

**The JOIN condition, ROW_NUMBER partition key, and UNIQUE constraint must all reflect the exact same business identity.**

## 18. ORDER BY Inside a Source Query Does Not Guarantee UPDATE Picks Properly

A common failed fix:

```sql
-- INSUFFICIENT to resolve duplicate sources:
-- UPDATE credit_accounts_275 AS a
-- SET credit_limit = p.proposed_limit
-- FROM (
--     SELECT account_id, proposed_limit
--     FROM credit_proposals_275
--     WHERE proposal_status = 'APPROVED'
--     ORDER BY approved_at DESC
-- ) AS p
-- WHERE p.account_id = a.account_id;
```

Even though subquery `p` has `ORDER BY approved_at DESC`, it **still returns multiple rows for accounts 101 and 103**. Sorting does not turn a one-to-many relationship into one-to-one.

Similarly:

```sql
-- LIMIT 1 applies to the ENTIRE source set,
-- not one record PER account.
-- SELECT ...
-- FROM credit_proposals_275
-- ORDER BY approved_at DESC
-- LIMIT 1;
```

Using that query as the update source selects only **one proposal across the whole table**, not one proposal per account.

To get one source per account, use **partitioned ranking** (`ROW_NUMBER PARTITION BY account_id`), PostgreSQL's `DISTINCT ON`, or a correlated subquery `ORDER BY ... LIMIT 1` per account.

## 19. Determinism Does Not Mean Business Correctness

A SQL query can be **100% technically deterministic** and still **violate business requirements**.

Example:

```sql
SELECT DISTINCT ON (account_id)
       account_id, proposal_id, proposed_limit
FROM credit_proposals_275
ORDER BY account_id, proposal_id ASC;
```

This picks the **lowest-ID proposal** per account. The result is deterministic since `proposal_id` is unique, yet account 101 gets the **old proposal** (ID 1, 1200) instead of the latest approved proposal (ID 2, 1800).

True correctness requires all five:

1. **Explicit selection rule:** complete priority and tie-breaker criteria.
2. **Business-aligned rule:** selects the right record by status and effective time.
3. **Technical cardinality guard:** at most one source per target.
4. **Missing-data policy:** handles absent sources, `NULL` values, and rejected records.
5. **Concurrency rules:** data does not shift uncontrollably between selection and write.

Do not equate `ORDER BY proposal_id DESC` with "latest record" unless ID generation guarantees that as a data contract.

## 20. Concurrent Updates and Transactions: A Separate Problem from Multi-Row Sources

**Nondeterministic UPDATE** from one target matching multiple sources is a **query semantics** issue. **Concurrent updates** occur when two transactions or processes modify data simultaneously.

Even when each query selects one unambiguous source, consider:

- Another transaction may insert a new proposal after you read candidates.
- Another transaction may modify the target account before or during the update.
- Reading to select and writing in **two separate SQL statements** allows state to change in between.
- Transaction isolation levels govern what snapshot each statement sees.
- Locks and constraints may be needed when business rules require stronger guarantees.

### How Does a Single UPDATE with a CTE Help?

The form:

```sql
WITH ranked AS (...),
chosen AS (...)
UPDATE ...
FROM chosen ...
```

lets the optimizer and DBMS perform source selection and updating within **one statement**, reducing inconsistency windows caused by splitting `SELECT` and `UPDATE` in application code.

However, it **does not** automatically guarantee "nobody inserts a new proposal mid-execution" across all isolation levels and schedules. Systems need clear consistency specs, appropriate constraints, and potentially locks, higher isolation, or versioning.

### Using Transactions to Inspect Without Persisting

In a learning environment, the pattern:

```sql
BEGIN;

-- UPDATE ... RETURNING ...;

-- SELECT to inspect modified target rows;

ROLLBACK;
```

lets you observe impact and revert. Still, **never treat ROLLBACK as an absolute safety net** for every operation on every system: external side effects, triggers calling external services, sequences that don't roll back as beginners expect, or environments disallowing transactions can all break that assumption.

In this lesson, run examples only on the **temporary tables created**, never to experiment on live systems.

## 21. Verifying the Source Set Before Execution

A vital practical discipline is separating **diagnostics** from **writes**.

### 21.1. Checking Candidate Counts per Target

```sql
SELECT a.account_id,
       COUNT(p.proposal_id) AS candidate_count
FROM credit_accounts_275 AS a
LEFT JOIN credit_proposals_275 AS p
  ON p.account_id = a.account_id
 AND p.proposal_status = 'APPROVED'
 AND p.proposed_limit IS NOT NULL
GROUP BY a.account_id
ORDER BY a.account_id;
```

Result:

| account_id | candidate_count |
| ---: | ---: |
| 101 | 2 |
| 102 | 1 |
| 103 | 2 |
| 104 | 0 |
| 105 | 0 |

`COUNT(p.proposal_id)` counts **actual matching source rows**. Using `COUNT(*)` after a `LEFT JOIN` would return 1 for accounts 104 and 105 due to the preserved left row—not a real proposal.

### 21.2. Verifying the Selected Source Is Unique

```sql
WITH ranked AS (
    SELECT p.account_id,
           p.proposal_id,
           ROW_NUMBER() OVER (
               PARTITION BY p.account_id
               ORDER BY p.approved_at DESC, p.proposal_id DESC
           ) AS rn
    FROM credit_proposals_275 AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
),
chosen AS (
    SELECT account_id, proposal_id
    FROM ranked
    WHERE rn = 1
)
SELECT account_id,
       COUNT(*) AS chosen_rows
FROM chosen
GROUP BY account_id
HAVING COUNT(*) > 1;
```

No rows are returned when `chosen` follows the pattern above. `ROW_NUMBER ... rn=1` generates at most one row per partition key; this check primarily illustrates **how to assert the uniqueness contract**, and is handy if source-preparation logic changes later.

### 21.3. Previewing "Before and After" on Target Records

```sql
WITH ranked AS (
    SELECT
        p.account_id,
        p.proposal_id,
        p.proposed_limit,
        p.proposed_tier,
        ROW_NUMBER() OVER (
            PARTITION BY p.account_id
            ORDER BY p.approved_at DESC, p.proposal_id DESC
        ) AS rn
    FROM credit_proposals_275 AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
),
chosen AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
)
SELECT
    a.account_id,
    a.credit_limit AS before_limit,
    c.proposed_limit AS after_limit,
    a.tier AS before_tier,
    c.proposed_tier AS after_tier,
    c.proposal_id AS from_proposal_id
FROM credit_accounts_275 AS a
JOIN chosen AS c
  ON c.account_id = a.account_id
ORDER BY a.account_id;
```

This `SELECT` mutates nothing; it lets you review the update plan before running `UPDATE`.

### 21.4. Recording Update Provenance

`last_proposal_id` in the target table is an example of **provenance**: showing which source record supplied the data.

If an update sets the limit without recording the proposal ID, tracing "why does account 103 have limit 2200?" is much harder. Production systems may also store change history, timestamps, actors, and before/after values for auditing.

Saving the source ID must record **the ID of the exact chosen row**, never computing `MAX(proposal_id)` independently of the limit and tier.

## 22. Safety in DELETE: Predict Target Count, Not JOIN Pair Count

A `DELETE ... USING` statement can match multiple sources for one target, yet **deletes each target row once**. If you estimate deleted rows using:

```sql
SELECT COUNT(*)
FROM credit_accounts_275 AS a
JOIN credit_proposals_275 AS p
  ON p.account_id = a.account_id
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL;
```

the result is **5**, whereas the number of **distinct target accounts** matching the condition is **3**.

To count actually affected accounts, use:

```sql
SELECT COUNT(DISTINCT a.account_id) AS affected_accounts
FROM credit_accounts_275 AS a
JOIN credit_proposals_275 AS p
  ON p.account_id = a.account_id
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL;
```

The result is **3**.

Or use `EXISTS` to express existence cleanly without producing redundant joined pairs:

```sql
SELECT COUNT(*) AS affected_accounts
FROM credit_accounts_275 AS a
WHERE EXISTS (
    SELECT 1
    FROM credit_proposals_275 AS p
    WHERE p.account_id = a.account_id
      AND p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
);
```

This is very useful for verifying deletion scope before running `DELETE`.

**Warning:** a `SELECT` preview does not lock data or guarantee the exact same count if another transaction modifies data before the delete runs. For strict consistency, design appropriate transactions and locking.

## 23. SQL Server: UPDATE ... FROM Also Carries Nondeterminism Warnings

SQL Server supports `UPDATE ... FROM` with its own syntax:

```sql
-- SQL Server, using illustrative table names suitable for SQL Server:
UPDATE a
SET a.credit_limit = p.proposed_limit,
    a.tier = p.proposed_tier
FROM dbo.credit_accounts AS a
JOIN dbo.credit_proposals AS p
  ON p.account_id = a.account_id
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL;
```

If row `a` matches multiple `p` rows and the query **does not uniquely specify** values for each updated column, the result is **not guaranteed**. SQL Server documentation explicitly warns that `UPDATE ... FROM` is nondeterministic when a single unique update value is not assured.

Never assume SQL Server consistently picks "the first row" or "the last row" in a `JOIN`.

### Pre-Selecting with ROW_NUMBER in SQL Server

```sql
-- SQL Server: one-row-per-account source pattern
WITH ranked AS (
    SELECT
        p.account_id,
        p.proposal_id,
        p.proposed_limit,
        p.proposed_tier,
        ROW_NUMBER() OVER (
            PARTITION BY p.account_id
            ORDER BY p.approved_at DESC, p.proposal_id DESC
        ) AS rn
    FROM dbo.credit_proposals AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
UPDATE a
SET a.credit_limit = r.proposed_limit,
    a.tier = r.proposed_tier
FROM dbo.credit_accounts AS a
JOIN ranked AS r
  ON r.account_id = a.account_id
 AND r.rn = 1;
```

The `ROW_NUMBER` pattern is a standard way to keep one source by timestamp and tie-breaker. Still, verify `proposal_id` is truly unique and priority criteria match business rules.

SQL Server also provides `OUTPUT` to return changed data, though syntax and usage differ from PostgreSQL's `RETURNING`.

## 24. MySQL: UPDATE JOIN and One-to-Many Sources

MySQL supports `UPDATE ... JOIN`, for example:

```sql
-- MySQL: assumes tables already exist in MySQL
UPDATE credit_accounts AS a
JOIN credit_proposals AS p
  ON p.account_id = a.account_id
SET a.credit_limit = p.proposed_limit,
    a.tier = p.proposed_tier
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL;
```

If a target matches multiple sources, do not assume a stable priority rule like "uses the largest proposal_id." In multi-table updates, MySQL has its own rules when a row matches multiple times; however, those rules **do not constitute a business-meaningful source selection criterion**.

### Preparing an Explicit Source First

In MySQL versions supporting window functions, you can use:

```sql
-- MySQL 8+: preview selected source
WITH ranked AS (
    SELECT
        p.account_id,
        p.proposal_id,
        p.proposed_limit,
        p.proposed_tier,
        ROW_NUMBER() OVER (
            PARTITION BY p.account_id
            ORDER BY p.approved_at DESC, p.proposal_id DESC
        ) AS rn
    FROM credit_proposals AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
SELECT account_id,
       proposal_id,
       proposed_limit,
       proposed_tier
FROM ranked
WHERE rn = 1;
```

When moving to an actual `UPDATE JOIN`, pass the chosen source into the `JOIN` clause in a form **supported by your target MySQL version**, mindful of derived-table/CTE rules and restrictions on re-reading the target table.

Never copy PostgreSQL's `UPDATE ... FROM` syntax verbatim into MySQL.

## 25. Oracle: MERGE, Multi-Row Sources, and Stability Conditions

In Oracle, updating from a multi-row source is often written using `MERGE`:

```sql
-- Oracle: structural example; do not run on data with duplicate sources
MERGE INTO credit_accounts a
USING credit_proposals p
ON (a.account_id = p.account_id)
WHEN MATCHED THEN
    UPDATE SET
        a.credit_limit = p.proposed_limit,
        a.tier = p.proposed_tier;
```

If multiple source rows attempt to update the same target row in a single `MERGE`, Oracle may reject it for failing to get a stable set of source rows, commonly seen as `ORA-30926`. Details depend on conditions and row behavior; never treat it as an implicit chronological selection algorithm.

### Preparing the Source with ROW_NUMBER

```sql
-- Oracle: preview deterministic source set
SELECT account_id,
       proposal_id,
       proposed_limit,
       proposed_tier
FROM (
    SELECT
        p.account_id,
        p.proposal_id,
        p.proposed_limit,
        p.proposed_tier,
        ROW_NUMBER() OVER (
            PARTITION BY p.account_id
            ORDER BY p.approved_at DESC, p.proposal_id DESC
        ) AS rn
    FROM credit_proposals p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
WHERE rn = 1;
```

Pass this one-row-per-account set into `USING (...)` of `MERGE` in Oracle syntax when actually updating.

Oracle has specific restrictions on which columns may be modified in `MERGE` and how keys in `ON` behave; check version-specific documentation rather than extrapolating from PostgreSQL.

## 26. Dialect Comparison

| Topic | PostgreSQL | SQL Server | MySQL | Oracle |
| --- | --- | --- | --- | --- |
| Update from source table | `UPDATE ... FROM ... WHERE ...` | `UPDATE ... FROM ... JOIN ...` | `UPDATE ... JOIN ... SET ...` | Often `MERGE`, subquery, or supported `UPDATE` form |
| One target matching many sources | `UPDATE ... FROM` uses an unspecified source row | `UPDATE ... FROM` warns of nondeterminism if update value is non-unique | No automatic business rule to "pick latest source" | `MERGE` may error when one target is updated multiple times |
| Selecting source by order | `ROW_NUMBER`, `DISTINCT ON`, `LATERAL ... LIMIT 1` | `ROW_NUMBER`, `APPLY`/`TOP (1)` | `ROW_NUMBER` and suitable derived table/CTE | `ROW_NUMBER`, inline view |
| Multi-row scalar subquery | Cardinality error | Error when scalar expression returns multiple rows | Error when scalar subquery returns multiple rows | Error, commonly `ORA-01427` |
| Delete with source table | `DELETE ... USING` | `DELETE ... FROM ... JOIN` | `DELETE ... JOIN` or multi-table syntax | `DELETE` with `EXISTS`/subquery per Oracle rules |
| Return updated data | `RETURNING` | `OUTPUT` | Product/version and execution dependent | Has `RETURNING` with its own rules |
| Preventing duplicate sources | Unique keys, ranking, intentional aggregation | Similar | Similar | Similar, especially critical for `MERGE` |

Syntax differs, but the principle is identical: **before writing, define "where each target row is allowed to get its value."** Never depend on whichever row a DBMS happens to pick in an ambiguous join.

## 27. Common Mistakes

| Symptom | Cause | Mitigation |
| --- | --- | --- |
| Account 101 limit sometimes becomes 1200, sometimes 1800 | One target matches two approved sources | Explicitly pick latest by `approved_at` with tie-breaker |
| Target has multiple sources yet UPDATE throws no error | PostgreSQL `UPDATE ... FROM` picks an unspecified source | Check cardinality first; never treat success as proof |
| `ORDER BY` inside subquery still leaves ambiguous results | Subquery still returns multiple rows per target | Use `ROW_NUMBER rn=1` or proper `DISTINCT ON` |
| `LIMIT 1` updates only one account | Limits the entire set, not per account | Select per key group |
| `ROW_NUMBER` picks proposal 4 or 5 arbitrarily | `approved_at` ties | Add unique, meaningful tie-breaker key |
| Limit and tier columns come from different proposals | Independent `MAX` per column | Select one full source row, then read its attributes |
| Joining back on `MAX(approved_at)` still yields two rows | Two records share the same approval timestamp | Add tie-breaker rule or unique timestamp constraint |
| `DISTINCT` fails to reduce to one source | Multiple sources have differing values | Deduplication differs from priority selection |
| Updates account with latest rejected proposal | Picked latest before filtering `APPROVED` | Apply validity filters at the proper stage |
| Updates to NULL or fails NOT NULL | Chosen source has missing value | Define NULL policy; filter valid sources |
| Account without source gets updated to NULL | Empty scalar subquery returns NULL | Use existence check or update only matching rows |
| MERGE errors due to one target matching many sources | Multiple source rows attempt to modify same target | Prepare unique source set before MERGE |
| Accidentally deletes account with one rejected proposal | Used `EXISTS rejected` instead of `NOT EXISTS valid` | Match quantifiers ("all", "none") accurately |
| JOIN count shows 5, yet only 3 accounts are affected | Counting join pairs instead of target keys | Use `COUNT(DISTINCT target_id)` or `EXISTS` |
| Updates wrong tenant | Missing composite key column in JOIN/ranking | Include full business key at every step |
| Test runs succeed repeatedly so assumed safe | Result accidentally stable under one plan | Enforce a deterministic row-selection contract |
| CTE picks right source, but data shifts by write time | Another transaction altered data | Design proper isolation/locking |
| One source per target, yet values are still wrong | Selection rule violates business logic | Verify priority criteria, effective time, status |

## 28. Practice Exercises

Use temporary tables `credit_accounts_275` and `credit_proposals_275` from section 2. Run only `SELECT` queries for diagnostics, unless an exercise calls for updating **inside a transaction with `ROLLBACK`**. Predict outcomes before checking solutions.

### Exercise 1. Observing Source–Target Relationships

Write a `SELECT JOIN` between the two tables, taking only `APPROVED` sources with `proposed_limit IS NOT NULL`. Compute the number of join pairs and distinct target accounts.

### Exercise 2. Finding Targets with Multiple Sources

Use `GROUP BY account_id HAVING COUNT(*) > 1` to list accounts with multiple valid proposals. Which accounts need a selection rule?

### Exercise 3. Detecting Timestamp Ties

Find accounts that have **multiple valid proposals sharing the same `approved_at`**. Which case remains unresolved if using only `ORDER BY approved_at DESC`?

### Exercise 4. Selecting the Latest Record with ROW_NUMBER

Pick just one valid proposal per account, ordered by `approved_at DESC, proposal_id DESC`. Return `account_id`, `proposal_id`, `proposed_limit`, and `proposed_tier`.

### Exercise 5. UPDATE with ROLLBACK

Use Exercise 4's source set in `UPDATE ... FROM` to update `credit_limit`, `tier`, and `last_proposal_id`. Execute on the temporary tables inside `BEGIN/ROLLBACK`. How many accounts change?

### Exercise 6. DISTINCT ON

Write a source selection equivalent to Exercise 4 using `DISTINCT ON (account_id)` in PostgreSQL.

### Exercise 7. Semantically Wrong MAX

Compute `MAX(proposed_limit)` and `MAX(proposed_tier)` per account. Explain why account 101 can produce a pair of attributes that never existed on a single proposal.

### Exercise 8. MAX Timestamp Joined Back

Find `MAX(approved_at)` per account and join back to the proposals table to fetch data. How many rows does account 103 produce without a tie-breaker key?

### Exercise 9. Multi-Row Scalar Subquery

Why is `(SELECT proposed_limit FROM credit_proposals_275 WHERE account_id=101 AND ...)` invalid as a scalar value when two proposals exist? If account 105 has no source, what does a similar expression return?

### Exercise 10. Checking Sources Without Targets

Find valid proposals whose `account_id` does not exist in the accounts table. Does a plain `UPDATE` create a new account from this source?

### Exercise 11. Deleting by "Has No Proposals at All"

Write `SELECT ... WHERE NOT EXISTS` to find accounts with no proposals regardless of status. Predict the ID.

### Exercise 12. Deleting by "Has No Valid Proposals"

Write `SELECT ... WHERE NOT EXISTS` to find accounts lacking an `APPROVED` source with `proposed_limit IS NOT NULL`. Which account makes the result differ from Exercise 11?

### Exercise 13. Latest Source Is Not Latest Approved

Account 102 has a `REJECTED` proposal newer than its `APPROVED` proposal. Write a proper ranking selecting only among valid proposals. Explain why filtering status **after** picking the overall latest record is wrong.

### Exercise 14. Pre-Update Preview

Create CTE `chosen` and write a `SELECT` with columns `account_id`, `before_limit`, `after_limit`, `before_tier`, `after_tier`, `from_proposal_id`. Do not use `UPDATE`.

### Exercise 15. Multi-Tenant Composite Key

Suppose target and source tables have `tenant_id` alongside `account_id`. Write the join condition and `ROW_NUMBER` `PARTITION BY` to prevent picking proposals from another tenant.

## 29. Suggested Solutions

### Exercise 1

```sql
SELECT
    COUNT(*) AS join_pairs,
    COUNT(DISTINCT a.account_id) AS target_accounts
FROM credit_accounts_275 AS a
JOIN credit_proposals_275 AS p
  ON p.account_id = a.account_id
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL;
```

Result: **join_pairs = 5**, **target_accounts = 3**.

### Exercise 2

```sql
SELECT p.account_id,
       COUNT(*) AS candidate_rows
FROM credit_accounts_275 AS a
JOIN credit_proposals_275 AS p
  ON a.account_id = p.account_id
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL
GROUP BY p.account_id
HAVING COUNT(*) > 1
ORDER BY p.account_id;
```

Result: **101 and 103**, each with two sources.

### Exercise 3

```sql
SELECT p.account_id,
       p.approved_at,
       COUNT(*) AS proposals_at_same_time
FROM credit_proposals_275 AS p
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL
GROUP BY p.account_id, p.approved_at
HAVING COUNT(*) > 1
ORDER BY p.account_id, p.approved_at;
```

Result: **account 103**, at `2026-06-05 08:00:00` has both proposals 4 and 5. `ORDER BY approved_at DESC` cannot distinguish them.

### Exercise 4

```sql
WITH ranked AS (
    SELECT p.*,
           ROW_NUMBER() OVER (
               PARTITION BY p.account_id
               ORDER BY p.approved_at DESC,
                        p.proposal_id DESC
           ) AS rn
    FROM credit_proposals_275 AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
SELECT account_id, proposal_id,
       proposed_limit, proposed_tier
FROM ranked
WHERE rn = 1
ORDER BY account_id;
```

`account_id → proposal_id` pairs: **101→2, 102→3, 103→5, 106→7**.

### Exercise 5

```sql
BEGIN;

WITH ranked AS (
    SELECT p.*,
           ROW_NUMBER() OVER (
               PARTITION BY p.account_id
               ORDER BY p.approved_at DESC,
                        p.proposal_id DESC
           ) AS rn
    FROM credit_proposals_275 AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
UPDATE credit_accounts_275 AS a
SET credit_limit = r.proposed_limit,
    tier = r.proposed_tier,
    last_proposal_id = r.proposal_id
FROM ranked AS r
WHERE a.account_id = r.account_id
  AND r.rn = 1
RETURNING a.account_id, a.credit_limit,
          a.tier, a.last_proposal_id;

ROLLBACK;
```

**3 target rows** are updated: 101, 102, 103. The proposal for 106 finds no target. After `ROLLBACK`, data returns to its pre-example state.

### Exercise 6

```sql
SELECT DISTINCT ON (account_id)
       account_id,
       proposal_id,
       proposed_limit,
       proposed_tier
FROM credit_proposals_275
WHERE proposal_status = 'APPROVED'
  AND proposed_limit IS NOT NULL
ORDER BY account_id,
         approved_at DESC,
         proposal_id DESC;
```

Same selection result as Exercise 4, using PostgreSQL-specific syntax.

### Exercise 7

```sql
SELECT account_id,
       MAX(proposed_limit) AS chosen_limit,
       MAX(proposed_tier) AS chosen_tier
FROM credit_proposals_275
WHERE proposal_status = 'APPROVED'
  AND proposed_limit IS NOT NULL
GROUP BY account_id
ORDER BY account_id;
```

For account 101, the largest limit **1800** belongs to tier GOLD, while the alphabetically largest tier is **SILVER** from proposal 1. This combines two attributes from two separate rows.

### Exercise 8

```sql
WITH last_times AS (
    SELECT account_id,
           MAX(approved_at) AS last_time
    FROM credit_proposals_275
    WHERE proposal_status = 'APPROVED'
      AND proposed_limit IS NOT NULL
    GROUP BY account_id
)
SELECT p.account_id, p.proposal_id, p.proposed_limit
FROM credit_proposals_275 AS p
JOIN last_times AS m
  ON m.account_id = p.account_id
 AND m.last_time = p.approved_at
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL
ORDER BY p.account_id, p.proposal_id;
```

Account 103 yields **2 rows**: proposals 4 and 5 at the same timestamp.

### Exercise 9

A scalar subquery must return at most one row. For account 101, it returns two values (1200 and 1800), so PostgreSQL raises a cardinality error. For account 105, the subquery returns zero rows, evaluating to `NULL`; updating `credit_limit NOT NULL` can cause a constraint error unless target rows are restricted.

### Exercise 10

```sql
SELECT p.account_id, p.proposal_id
FROM credit_proposals_275 AS p
WHERE p.proposal_status = 'APPROVED'
  AND p.proposed_limit IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM credit_accounts_275 AS a
      WHERE a.account_id = p.account_id
  )
ORDER BY p.account_id, p.proposal_id;
```

Result: **account 106 / proposal 7**. `UPDATE` does not automatically create new accounts; adding rows requires `INSERT` or a `MERGE` with an insert branch.

### Exercise 11

```sql
SELECT a.account_id
FROM credit_accounts_275 AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM credit_proposals_275 AS p
    WHERE p.account_id = a.account_id
)
ORDER BY a.account_id;
```

Result: **105**.

### Exercise 12

```sql
SELECT a.account_id
FROM credit_accounts_275 AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM credit_proposals_275 AS p
    WHERE p.account_id = a.account_id
      AND p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
ORDER BY a.account_id;
```

Result: **104 and 105**. Account 104 has a proposal, but its limit is missing, so it does not qualify as having a valid proposal.

### Exercise 13

```sql
WITH approved_ranked AS (
    SELECT p.account_id,
           p.proposal_id,
           p.proposed_limit,
           ROW_NUMBER() OVER (
               PARTITION BY p.account_id
               ORDER BY p.approved_at DESC,
                        p.proposal_id DESC
           ) AS rn
    FROM credit_proposals_275 AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
)
SELECT account_id, proposal_id, proposed_limit
FROM approved_ranked
WHERE rn = 1
ORDER BY account_id;
```

Account 102 picks proposal **3** (1600), ignoring rejected proposal 8. Ranking **all** proposals and only filtering `APPROVED` after `rn=1` would mistakenly drop account 102 despite having a valid approved record.

### Exercise 14

```sql
WITH ranked AS (
    SELECT p.*,
           ROW_NUMBER() OVER (
               PARTITION BY p.account_id
               ORDER BY p.approved_at DESC,
                        p.proposal_id DESC
           ) AS rn
    FROM credit_proposals_275 AS p
    WHERE p.proposal_status = 'APPROVED'
      AND p.proposed_limit IS NOT NULL
),
chosen AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
)
SELECT a.account_id,
       a.credit_limit AS before_limit,
       c.proposed_limit AS after_limit,
       a.tier AS before_tier,
       c.proposed_tier AS after_tier,
       c.proposal_id AS from_proposal_id
FROM credit_accounts_275 AS a
JOIN chosen AS c
  ON c.account_id = a.account_id
ORDER BY a.account_id;
```

This is a non-mutating `SELECT` suitable for reviewing the update plan.

### Exercise 15

Join condition:

```sql
-- Composite key:
-- ON c.tenant_id = a.tenant_id
-- AND c.account_id = a.account_id
```

Source-selection partition:

```sql
ROW_NUMBER() OVER (
    PARTITION BY tenant_id, account_id
    ORDER BY approved_at DESC, proposal_id DESC
)
```

Use the full key pair in both the ranking step and the update step.

## 30. Workflow for Implementing a Source-Driven UPDATE/DELETE

When preparing to modify real data, proceed step by step:

1. **Identify target rows:** which primary or composite key uniquely identifies the entity to modify?
2. **Determine source grain:** one record per target, multiple versions, multiple transaction lines, or multiple events?
3. **Write a diagnostic SELECT checking the JOIN:** display target keys, source keys, and all values intended for use.
4. **Count sources per target:** use `GROUP BY ... HAVING COUNT(*) > 1` to spot multi-candidate cases.
5. **Filter valid sources:** status, effective time, `NULL` state, and data permissions.
6. **Decide between aggregating or picking one record:** if picking the latest, specify complete priority and tie-breakers; if summing, define business-accurate aggregation.
7. **Verify the selected source is unique:** at most one row per **complete target key**, including tenant if applicable.
8. **Preview before/after values:** build a `SELECT` including provenance columns like `proposal_id`.
9. **Define the missing-source case:** leave untouched, warn, or block; never silently assign `NULL`.
10. **Run the write inside an appropriate transaction and concurrency policy:** use `RETURNING`/`OUTPUT`, verify target row count, log audits, and limit blast radius when needed.
11. **For DELETE, read quantifiers carefully:** "at least one" uses `EXISTS`; "none at all" uses `NOT EXISTS`; "latest record" requires deterministic row selection.
12. **Optimize performance only after semantic correctness:** indexes, `EXPLAIN` plans, table sizes, and isolation levels.

### Conclusion

**One target row matching multiple source rows is a signal to stop and specify data rules—not a problem to leave to the luck of JOIN order.** In PostgreSQL, `UPDATE ... FROM` can succeed while drawing values from an unguaranteed source row. With `MERGE` or a scalar subquery, the same situation can trigger an error instead of an implicit choice. And while `DELETE ... USING` deletes each target row only once, a one-to-many source condition can still delete the wrong targets if the requirement is mistranslated.

For reliable updates, guarantee **at most one valid source per target**, via a unique constraint or an explicit selection/aggregation step. Only then execute `UPDATE`, `MERGE`, or `DELETE` under a data contract you can explain, verify, and trace.

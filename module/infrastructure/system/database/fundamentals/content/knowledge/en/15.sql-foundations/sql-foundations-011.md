# Set Operations and Handling Duplicate Records

A company collects lists of interested prospects via its **website** and **in-person events**. Both data sources contain email and marketing campaign columns. When reporting, the team wants to answer different questions:

- How many **total registrations** came from both sources, even if one person signed up multiple times?
- How many **distinct email–campaign pairs** exist?
- Which pairs **appear in both sources**?
- Which pairs appear **only on the website**, not yet in the event data?

These questions rely on **result-combining set operations**: `UNION`, `UNION ALL`, `INTERSECT`, `EXCEPT`, alongside duplicate-handling techniques such as `DISTINCT`, `GROUP BY`, and `UNIQUE` constraints.

The focus is not merely memorizing syntax. Learners must understand when two rows count as **duplicates**, why `UNION` can erase occurrence counts, and why deduplicating **query outputs** differs from preventing duplicates in **source data**.

This lesson belongs to the **SQL Foundations** chapter of **DATABASE_FUNDAMENTALS**. It connects with the relational model, keys and integrity constraints, normalization, data aggregation, indexing, concurrency, and multi-source data integration.

## 1. Learning Objectives

Upon completion, learners will be able to:

1. Distinguish **set semantics** in relational algebra from **bag/multiset semantics** commonly encountered in SQL.
2. State the differences between `UNION` and `UNION ALL`, `INTERSECT` and `INTERSECT ALL`, and `EXCEPT` and `EXCEPT ALL`.
3. Accurately predict outputs, including **multiplicity (occurrence counts)** of each row, when two queries contain duplicates.
4. Apply `DISTINCT`, `GROUP BY`, `HAVING`, and where appropriate `ROW_NUMBER()` to find, count, or pick one representative record under clear rules.
5. Explain how row comparison works in set operations, including `NULL` handling, column count, data types, and column names.
6. Distinguish **stacking results vertically** with set operations from **combining tables horizontally with JOIN**.
7. Write queries with `ORDER BY`, `LIMIT`, and properly scoped parentheses; understand operator precedence.
8. Recognize when `DISTINCT` masks a bad JOIN, missing key, or data-quality defect, and when duplicates should instead be prevented by write-time constraints.

## 2. Foundations: Sets and Multisets (Bags) in SQL

### 2.1. Difference from Classical Relational Algebra

In **classical relational algebra**, a relation is a **set** of tuples: the same tuple cannot appear twice. In SQL, a regular `SELECT` result can contain **multiple identical rows**; that is, SQL normally operates on **multisets (*bags*)**.

Example:

~~~sql
SELECT campaign
FROM web_leads;
~~~

If five source rows have campaign values `sql, sql, sql, sql, db`, the query returns all **five rows**, without automatically collapsing them into `sql` and `db`.

To get each value only once, you must request:

~~~sql
SELECT DISTINCT campaign
FROM web_leads;
~~~

In this example, only two distinct values remain. `DISTINCT` **alters the query's output**, without deleting rows from the source table.

### 2.2. Duplicate Across the Whole Row or Across One Attribute?

These two rows are **different** when considering both columns:

| email | campaign |
|---|---|
| binh@example.test | sql |
| binh@example.test | data |

They share the same email yet have different campaigns. Thus:

~~~sql
SELECT DISTINCT email, campaign
FROM event_leads;
~~~

keeps both rows, whereas:

~~~sql
SELECT DISTINCT email
FROM event_leads;
~~~

returns `binh@example.test` only once.

**Principle:** two rows count as duplicates for a deduplication operation when **every column present in the compared result is equivalent under that operation's rules**. Do not assume “same email” automatically means same person or same signup event.

### 2.3. Five Keywords to Distinguish

| Syntax | Core Meaning | Keeps Duplicates by Default? |
|---|---|---|
| `UNION` | Union of rows from two results. | **No**; returns distinct rows. |
| `UNION ALL` | Appends rows from two results, keeping multiplicities. | **Yes**. |
| `INTERSECT` | Rows appearing in **both** results. | **No**; each distinct row at most once. |
| `EXCEPT` | Rows from the **left** result absent from the **right** result. | **No**; each distinct row at most once. |
| `SELECT DISTINCT` | Deduplicates results of **a single query**. | **No**. |

PostgreSQL also supports `INTERSECT ALL` and `EXCEPT ALL` with specific **multiplicity** rules, explained in the sections below.

## 3. Preparing Sample Data in PostgreSQL

All commands in the practice sections below use **PostgreSQL**. Create the tables and insert sample data **once** in a clean test schema, then run each query independently. Support and syntax for `INTERSECT ALL`/`EXCEPT ALL` may vary in other management systems.

### 3.1. Designing Two Data Sources

~~~sql
CREATE TABLE web_leads (
    lead_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    campaign TEXT NOT NULL
);

CREATE TABLE event_leads (
    lead_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    campaign TEXT NOT NULL
);
~~~

`lead_id` identifies **each recorded submission**. To illustrate repeated submissions, neither table places `UNIQUE(email, campaign)`. In this lesson, identical email–campaign pairs appearing multiple times are deliberately created to study set operations.

If a real business requires each person to register only once per campaign, add an appropriate constraint after defining scope and email normalization policies. Do not mechanically apply unique keys to event-log tables when one user can legitimately trigger multiple events.

### 3.2. Inserting Data with Duplicates

~~~sql
INSERT INTO web_leads (email, campaign)
VALUES
    ('an@example.test',   'sql'),
    ('an@example.test',   'sql'),
    ('an@example.test',   'sql'),
    ('binh@example.test', 'sql'),
    ('chi@example.test',  'db');

INSERT INTO event_leads (email, campaign)
VALUES
    ('an@example.test',   'sql'),
    ('an@example.test',   'sql'),
    ('binh@example.test', 'sql'),
    ('binh@example.test', 'sql'),
    ('dung@example.test', 'sql'),
    ('binh@example.test', 'data');
~~~

There are **5 website rows** and **6 event rows**, totaling **11 recorded entries**.

| Source | email | campaign | Occurrences |
|---|---|---|---:|
| Website | an@example.test | sql | 3 |
| Website | binh@example.test | sql | 1 |
| Website | chi@example.test | db | 1 |
| Event | an@example.test | sql | 2 |
| Event | binh@example.test | sql | 2 |
| Event | dung@example.test | sql | 1 |
| Event | binh@example.test | data | 1 |

Across both sources, there are only **5 distinct `(email, campaign)` pairs**:

~~~text
(an@example.test,   sql)
(binh@example.test, sql)
(binh@example.test, data)
(chi@example.test,  db)
(dung@example.test, sql)
~~~

This dataset serves as our reference across all operations.

### 3.3. Do Not Merge Technical Keys from Two Sources Unqualified

Because `lead_id` is generated independently per table, both website and event tables can have `lead_id = 1` representing **two completely different entries**. When merging event logs at raw-record grain, carry **the source label**:

~~~sql
SELECT 'web'::TEXT AS source_name, lead_id, email, campaign
FROM web_leads

UNION ALL

SELECT 'event'::TEXT AS source_name, lead_id, email, campaign
FROM event_leads;
~~~

The pair `(source_name, lead_id)` distinguishes source records here. Selecting only `email, campaign` checks duplication by **chosen business attributes**, no longer distinguishing individual submission records.

## 4. UNION and UNION ALL: Vertically Stacking Two Results

### 4.1. UNION Eliminates Duplicate Rows

~~~sql
SELECT email, campaign
FROM web_leads

UNION

SELECT email, campaign
FROM event_leads

ORDER BY email, campaign;
~~~

Result:

| email | campaign |
|---|---|
| an@example.test | sql |
| binh@example.test | data |
| binh@example.test | sql |
| chi@example.test | db |
| dung@example.test | sql |

There are only **5 rows** because `UNION` defaults to a **distinct set across both result columns**. It does not know “website signup” differs semantically from “event signup”; because only `email, campaign` were projected, rows matching on both columns collapse.

Think of `UNION` as stacking two results and removing duplicates:

~~~text
UNION ≈ stack two results + remove duplicate rows
~~~

This explains semantics; the DBMS may execute any equivalent algorithm without literally building an intermediate list as described.

### 4.2. UNION ALL Preserves All Occurrences

~~~sql
SELECT email, campaign
FROM web_leads

UNION ALL

SELECT email, campaign
FROM event_leads

ORDER BY email, campaign;
~~~

The result has **11 rows**: five website rows plus six event rows. Specifically, `(an@example.test, sql)` appears **5 times** (3 from website, 2 from event).

`UNION ALL` does not judge whether two records represent the same person or event; it simply preserves all rows emitted by both queries.

### 4.3. Checking with COUNT

~~~sql
SELECT COUNT(*) AS union_all_rows
FROM (
    SELECT email, campaign FROM web_leads
    UNION ALL
    SELECT email, campaign FROM event_leads
) AS combined;

SELECT COUNT(*) AS union_distinct_rows
FROM (
    SELECT email, campaign FROM web_leads
    UNION
    SELECT email, campaign FROM event_leads
) AS combined;
~~~

| Operation | Row Count |
|---|---:|
| `UNION ALL` | **11** |
| `UNION` | **5** |

**When to use which?**

- **`UNION ALL`:** signup-event reports, combining multi-source logs, staging ingestion, statistics where every occurrence matters.
- **`UNION`:** needing a list of **distinct rows** across multiple queries with all deduplication columns explicitly chosen.

In event-logging systems, using `UNION` when every occurrence must be preserved is a **semantic bug**, because occurrence counts are lost.

### 4.4. Changing the Column List Changes the Definition of Duplicate

Compare two queries:

~~~sql
-- Deduplicate by email + campaign pair.
SELECT email, campaign FROM web_leads
UNION
SELECT email, campaign FROM event_leads;

-- Deduplicate by email only.
SELECT email FROM web_leads
UNION
SELECT email FROM event_leads;
~~~

The first returns **5 pairs**; the second returns **4 emails**: An, Bình, Chi, and Dũng. Bình's two rows for `sql` and `data` are distinct when keeping `campaign`, yet merge into one when selecting only `email`.

**Note:** `DISTINCT email` yielding four values **does not prove** exactly four people exist. Emails can be missing, changed, shared, or formatted differently by source. Entity-resolution rules must be defined by business logic.

## 5. INTERSECT: Taking the Intersection of Two Results

### 5.1. INTERSECT Deduplicates by Default

`INTERSECT` returns rows appearing **in both the left query and the right query**:

~~~sql
SELECT email, campaign
FROM web_leads

INTERSECT

SELECT email, campaign
FROM event_leads

ORDER BY email, campaign;
~~~

Result:

| email | campaign |
|---|---|
| an@example.test | sql |
| binh@example.test | sql |

Only **2 distinct rows**. `chi@example.test` is absent from events; `dung@example.test` is absent from website. `(binh@example.test, data)` is also excluded because website only recorded Bình for `sql`.

### 5.2. INTERSECT ALL: Preserving Multiplicity of Intersection

PostgreSQL supports:

~~~sql
SELECT email, campaign FROM web_leads
INTERSECT ALL
SELECT email, campaign FROM event_leads
ORDER BY email, campaign;
~~~

For each distinct row `t`, let `m_web(t)` and `m_event(t)` be its occurrence counts in the two sources. Its count in `INTERSECT ALL` is:

\[
m_{\text{INTERSECT ALL}}(t)
=\min(m_{\text{web}}(t),m_{\text{event}}(t)).
\]

Applying this:

| Row | Website | Event | `INTERSECT ALL` Result |
|---|---:|---:|---:|
| (An, sql) | 3 | 2 | **2** |
| (Bình, sql) | 1 | 2 | **1** |
| (Chi, db) | 1 | 0 | 0 |
| (Dũng, sql) | 0 | 1 | 0 |
| (Bình, data) | 0 | 1 | 0 |

Result has **3 rows**: An/sql twice; Bình/sql once. Meanwhile `INTERSECT` without `ALL` returns only **2 rows**.

**When to use?** `INTERSECT ALL` suits cases where **multiplicity is meaningful** and you measure multiset overlap. If merely asking “which pairs appear in both sources?”, regular `INTERSECT` is clearer and simpler to interpret.

### 5.3. Intersection Does Not Mean Matching the Same Physical Event

An email–campaign row in both tables can represent **two separate registrations**. `INTERSECT` only compares **output column values**; it cannot detect that one real event was synced twice.

To verify identical events, you need a source event ID, external partner code, or reconciliation rule. **Value equality does not prove entity or event identity.**

## 6. EXCEPT: Taking Rows Only Present on the Left

### 6.1. EXCEPT Is a Directional Difference

~~~sql
SELECT email, campaign
FROM web_leads

EXCEPT

SELECT email, campaign
FROM event_leads

ORDER BY email, campaign;
~~~

Result contains only:

| email | campaign |
|---|---|
| chi@example.test | db |

Because `(An,sql)` and `(Bình,sql)` exist in both sources, they are **completely excluded** from `EXCEPT`, regardless of occurrence count.

Set difference is **non-commutative**:

~~~sql
SELECT email, campaign FROM event_leads
EXCEPT
SELECT email, campaign FROM web_leads
ORDER BY email, campaign;
~~~

Result in the reverse direction:

| email | campaign |
|---|---|
| binh@example.test | data |
| dung@example.test | sql |

`web EXCEPT event` and `event EXCEPT web` answer **two different questions**. Always state clearly which side is the base set and which is the exclusion set.

### 6.2. EXCEPT ALL: Subtracting Multiplicity

~~~sql
SELECT email, campaign FROM web_leads
EXCEPT ALL
SELECT email, campaign FROM event_leads
ORDER BY email, campaign;
~~~

For row `t`, remaining count is:

\[
m_{\text{EXCEPT ALL}}(t)
=\max(m_{\text{web}}(t)-m_{\text{event}}(t),0).
\]

Applying this:

| Row | Website | Event | `web EXCEPT ALL event` Result |
|---|---:|---:|---:|
| (An, sql) | 3 | 2 | **1** |
| (Bình, sql) | 1 | 2 | 0 |
| (Chi, db) | 1 | 0 | **1** |
| (Dũng, sql) | 0 | 1 | 0 |
| (Bình, data) | 0 | 1 | 0 |

Result has **2 rows**: An/sql once and Chi/db once. Compare with `EXCEPT` without `ALL`: the default version returns only Chi/db.

In reverse, `event EXCEPT ALL web` leaves **3 rows**: Bình/sql once, Bình/data once, and Dũng/sql once.

### 6.3. EXCEPT and Source Reconciliation

`EXCEPT` is especially useful for finding:

- Product codes in catalog A missing from catalog B.
- Keys issued in one list but missing from a reconciliation list.
- Code–version pairs present in staging data but absent from the target table.

However, if you need to inspect **record-count discrepancies**, consider `EXCEPT ALL` or grouped count comparisons rather than plain `EXCEPT`. And if business keys vary in letter case, whitespace, or formatting, define comparison normalization rules **before** concluding data is “missing”.

## 7. Multiplicity Rules Table for Each Row

Suppose row `t` appears `a` times in the left query and `b` times in the right query. Let `m(t)` be the count of row `t` in the output.

| Operation | Output Count of Row `t` |
|---|---|
| `UNION ALL` | `a + b` |
| `UNION` | `1` if `a + b > 0`, else `0` |
| `INTERSECT ALL` | `min(a, b)` |
| `INTERSECT` | `1` if `a > 0` and `b > 0`, else `0` |
| `EXCEPT ALL` | `max(a − b, 0)` |
| `EXCEPT` | `1` if `a > 0` and `b = 0`, else `0` |

Specific example for `(An,sql)` with `a = 3` and `b = 2`:

| Operation | Occurrences of An/sql |
|---|---:|
| `UNION ALL` | 5 |
| `UNION` | 1 |
| `INTERSECT ALL` | 2 |
| `INTERSECT` | 1 |
| `web EXCEPT ALL event` | 1 |
| `web EXCEPT event` | 0 |

**Remember:** without `ALL`, standard set operations return **distinct** tuples. With `ALL`, tuple multiplicity becomes part of the semantics.

## 8. DISTINCT, GROUP BY, and Detecting Duplicate Records

### 8.1. DISTINCT Deduplicates Query Output Without Altering Source Data

To get distinct emails from one source:

~~~sql
SELECT DISTINCT email
FROM web_leads
ORDER BY email;
~~~

Website result: An, Bình, and Chi. To get distinct email–campaign pairs:

~~~sql
SELECT DISTINCT email, campaign
FROM web_leads
ORDER BY email, campaign;
~~~

Website also yields three rows here, yet the **duplication rule differs**: email is evaluated together with campaign, not email alone.

`DISTINCT` applies to **the entire SELECT expression list**, not just the first expression after the keyword. Writing `SELECT DISTINCT email, campaign` does not mean “DISTINCT on email only”.

### 8.2. GROUP BY Exposes Duplicate Counts

If the requirement is to **detect** duplicates rather than hide them, use `GROUP BY` and `HAVING`:

~~~sql
SELECT
    email,
    campaign,
    COUNT(*) AS occurrence_count
FROM (
    SELECT email, campaign FROM web_leads
    UNION ALL
    SELECT email, campaign FROM event_leads
) AS all_leads
GROUP BY email, campaign
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC, email, campaign;
~~~

Result:

| email | campaign | occurrence_count |
|---|---|---:|
| an@example.test | sql | 5 |
| binh@example.test | sql | 3 |

The remaining rows appear only once. This query uses **`UNION ALL` before `GROUP BY`** because it needs counts from both sources; using `UNION` beforehand would collapse copies and lose frequency information.

### 8.3. Are DISTINCT and GROUP BY Identical?

When selecting only grouping columns with no aggregates, these two queries usually return the same distinct rows:

~~~sql
SELECT DISTINCT email, campaign
FROM web_leads;

SELECT email, campaign
FROM web_leads
GROUP BY email, campaign;
~~~

However, **their expressive intent differs**:

- `DISTINCT`: “I want distinct result rows.”
- `GROUP BY`: “I want to form groups to compute `COUNT`, `SUM`, `MIN`, `MAX`, or apply `HAVING`.”

Do not use `GROUP BY` just to avoid understanding `DISTINCT`; nor can every aggregation be replaced by `DISTINCT`.

### 8.4. COUNT(*), COUNT(column), and COUNT(DISTINCT column)

| Expression | What Does It Count? |
|---|---|
| `COUNT(*)` | Rows in the group, **including** rows with NULL. |
| `COUNT(email)` | Rows where `email` is **non-NULL**. |
| `COUNT(DISTINCT email)` | **Distinct non-NULL email values** in the group. |

In our sample dataset, both email columns are `NOT NULL`. Therefore:

~~~sql
SELECT
    COUNT(*) AS total_events,
    COUNT(DISTINCT email) AS distinct_emails
FROM (
    SELECT email FROM web_leads
    UNION ALL
    SELECT email FROM event_leads
) AS combined;
~~~

returns **11** recorded entries and **4** distinct email values.

To count **distinct `(email,campaign)` pairs**, a clear, portable cross-DBMS query is:

~~~sql
SELECT COUNT(*) AS distinct_pairs
FROM (
    SELECT email, campaign FROM web_leads
    UNION
    SELECT email, campaign FROM event_leads
) AS unique_pairs;
~~~

The result is **5 pairs**. Different DBMSs vary in multi-column `COUNT(DISTINCT ...)` support; deduplicating inside a subquery first is clear and portable.

### 8.5. When You Want One Representative Row per Group

Sometimes the requirement is not removing identical rows, but **picking one representative row by priority**: e.g., for each email, prefer website records and pick the newest entry within that source.

Do not use `SELECT DISTINCT email, campaign` because an email with multiple campaigns would still have multiple rows. Nor should you `GROUP BY email` and pick an ungrouped/unaggregated `campaign` arbitrarily.

PostgreSQL example with window function `ROW_NUMBER()`:

~~~sql
WITH all_leads AS (
    SELECT
        'web'::TEXT AS source_name,
        1 AS source_priority,
        lead_id,
        email,
        campaign
    FROM web_leads

    UNION ALL

    SELECT
        'event'::TEXT AS source_name,
        2 AS source_priority,
        lead_id,
        email,
        campaign
    FROM event_leads
),
ranked AS (
    SELECT
        source_name,
        lead_id,
        email,
        campaign,
        ROW_NUMBER() OVER (
            PARTITION BY email
            ORDER BY source_priority ASC, lead_id DESC
        ) AS rn
    FROM all_leads
)
SELECT source_name, lead_id, email, campaign
FROM ranked
WHERE rn = 1
ORDER BY email;
~~~

This selects **exactly one record per email** per the stated rules. `lead_id` here is only the issuance sequence **within each source**, not guaranteed to reflect real event timestamps. If you need “the most recently updated record”, store a reliable timestamp and define tie-breaking rules for concurrent updates.

PostgreSQL also offers proprietary syntax `DISTINCT ON (email)`, though it is not universal SQL. When portability matters, `ROW_NUMBER()` with explicit ordering is easy to express.

## 9. NULL and Comparison Rules When Deduplicating Rows

### 9.1. How Are Two NULLs Handled in UNION?

In SQL, `NULL = NULL` evaluates to **UNKNOWN**, not TRUE. However, in deduplicating set operations like `UNION`, `INTERSECT`, and `EXCEPT`, `NULL` values in **the same column position** are treated as **not distinct** when identifying duplicate rows.

PostgreSQL example:

~~~sql
SELECT NULL::TEXT AS note
UNION
SELECT NULL::TEXT AS note;
~~~

The result has **one `NULL` row**.

~~~sql
SELECT NULL::TEXT AS note
UNION ALL
SELECT NULL::TEXT AS note;
~~~

The result has **two `NULL` rows** because `UNION ALL` preserves both occurrences.

Other operations:

~~~sql
-- Result: one NULL row.
SELECT NULL::TEXT AS note
INTERSECT
SELECT NULL::TEXT AS note;

-- Result: zero rows.
SELECT NULL::TEXT AS note
EXCEPT
SELECT NULL::TEXT AS note;
~~~

These outcomes do not mean regular SQL treats `NULL = NULL` as TRUE. This is the **duplicate-determination rule of set operations**, distinct from equality comparison semantics in `WHERE`.

### 9.2. DISTINCT and GROUP BY with NULL

Example:

~~~sql
WITH samples(tag) AS (
    VALUES
        (NULL::TEXT),
        (NULL::TEXT),
        ('A'::TEXT)
)
SELECT DISTINCT tag
FROM samples;
~~~

Result has **two distinct values**: one `NULL` and one `'A'`.

With `GROUP BY tag`, rows with `tag = NULL` likewise land in **the same group**, letting us count the two NULL rows:

~~~sql
WITH samples(tag) AS (
    VALUES
        (NULL::TEXT),
        (NULL::TEXT),
        ('A'::TEXT)
)
SELECT tag, COUNT(*) AS row_count
FROM samples
GROUP BY tag;
~~~

Here `COUNT(*)` for the NULL group is **2**; yet `COUNT(tag)` for that group equals **0**, because `COUNT(column)` skips NULL values.

### 9.3. Why Rewriting INTERSECT as JOIN May Not Be Equivalent

In PostgreSQL:

~~~sql
SELECT NULL::TEXT AS value
INTERSECT
SELECT NULL::TEXT AS value;
~~~

returns one NULL row. However:

~~~sql
SELECT a.value
FROM (SELECT NULL::TEXT AS value) AS a
JOIN (SELECT NULL::TEXT AS value) AS b
  ON a.value = b.value;
~~~

returns zero rows, because `NULL = NULL` is UNKNOWN so the JOIN condition fails to match.

Beyond NULLs, JOIN can also **multiply row counts** by matching pairs. Hence `INTERSECT` is not always equivalent to a plain `INNER JOIN` in either comparison semantics or row multiplicity.

If you need a comparison treating two NULLs as equivalent in PostgreSQL, investigate `IS NOT DISTINCT FROM`; you must still handle **duplicate copies** to emulate a set operation accurately.

### 9.4. Duplicate Matching Depends on Data Types and Comparison Rules

Whether `'SQL'` and `'sql'` count as the same value depends on data type, collation, and DBMS comparison settings. On ordinary `TEXT` in a case-sensitive PostgreSQL setup, they are two distinct strings; never generalize that across all collations or specialized text types.

Similarly, `'an@example.test'` and `' an@example.test '` can differ due to spaces. To merge values under a business **normalization rule**, normalize **before** deduplicating:

~~~sql
-- Example normalizing lowercase and whitespace
-- per an assumed ingestion rule.
SELECT DISTINCT LOWER(BTRIM(email)) AS normalized_email
FROM web_leads;
~~~

**Caution:** normalizing identifiers—especially emails and multilingual text—must follow business contracts. Do not assume every email address can arbitrarily be lowercased or stripped of characters while preserving identical identity.

## 10. Requirements on Column Count, Data Types, and Output Names

### 10.1. Both Sides Must Have the Same Number of Columns

`UNION`, `INTERSECT`, and `EXCEPT` combine **structurally compatible results**. Valid example:

~~~sql
SELECT email, campaign
FROM web_leads
UNION ALL
SELECT email, campaign
FROM event_leads;
~~~

This statement is **invalid** because column counts differ:

~~~sql
-- ERROR ILLUSTRATION: left side has 2 columns, right side has 1.
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email FROM event_leads;
~~~

Each column position must have data types for which the DBMS can determine a **compatible common type**. Otherwise, cast explicitly and intentionally:

~~~sql
-- INTEGER and NUMERIC can resolve to a common numeric type in PostgreSQL.
SELECT 1::INTEGER AS amount
UNION ALL
SELECT 2.50::NUMERIC AS amount;
~~~

Never blindly cast arbitrary text to numeric just to make a `UNION` run. Casts must align with **data semantics** and invalid-value handling policies.

### 10.2. Columns Match by Position, Not by Name

Valid SQL, yet **semantically wrong**:

~~~sql
-- SEMANTICALLY WRONG: right-side columns have swapped order.
SELECT email, campaign FROM web_leads
UNION ALL
SELECT campaign, email FROM event_leads;
~~~

Because both columns are `TEXT`, the DBMS runs it, yet campaign values from events land in the `email` output column, and vice versa.

Set operations align **column 1 with column 1** and **column 2 with column 2**; they do not match by column name or alias. This is a dangerous bug when integrating two sources with different column orderings.

### 10.3. Output Column Names Normally Come from the Left Side

~~~sql
SELECT
    email AS contact_email,
    campaign AS marketing_campaign
FROM web_leads

UNION ALL

SELECT
    email AS address,
    campaign AS campaign_code
FROM event_leads

ORDER BY contact_email, marketing_campaign;
~~~

The column names for the entire result here are `contact_email` and `marketing_campaign`—set by the **first query**. Aliases in later branches do not change output column names.

Give consistent aliases and keep identical column ordering across all branches so queries stay easy to inspect.

### 10.4. Avoid SELECT * When Source Schemas Can Change

~~~sql
-- Fragile or semantically wrong if either table changes columns.
SELECT * FROM web_leads
UNION ALL
SELECT * FROM event_leads;
~~~

In the sample tables, both have `lead_id, email, campaign`, so this happens to run. Semantically, however, it mixes **local IDs** across sources. If one table adds a column or reorders columns, the query can break or misalign data.

Prefer **explicit column lists**, add a source label, and cast explicitly as needed:

~~~sql
SELECT
    'web'::TEXT AS source_name,
    lead_id,
    email,
    campaign
FROM web_leads
UNION ALL
SELECT
    'event'::TEXT AS source_name,
    lead_id,
    email,
    campaign
FROM event_leads;
~~~

## 11. Operator Precedence, Parentheses, ORDER BY, and LIMIT

### 11.1. Precedence Rules in PostgreSQL

In PostgreSQL, without parentheses:

- `INTERSECT` has **higher precedence** than `UNION` and `EXCEPT`.
- `UNION` and `EXCEPT` share the same precedence and associate **left to right**.

Table-independent illustration:

~~~sql
-- By precedence: {1} UNION ({2} INTERSECT {2})
-- Result: 1, 2.
SELECT 1 AS n
UNION
SELECT 2 AS n
INTERSECT
SELECT 2 AS n;
~~~

Contrast with intentional parentheses:

~~~sql
-- ({1} UNION {2}) INTERSECT {2}
-- Result: only 2.
(SELECT 1 AS n
 UNION
 SELECT 2 AS n)
INTERSECT
SELECT 2 AS n;
~~~

Never force readers to memorize precedence across multiple set operators. **Use parentheses** to express exact intent, especially when mixing `INTERSECT` with `UNION` or `EXCEPT`.

### 11.2. ORDER BY Applies to the Final Result

~~~sql
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email, campaign FROM event_leads
ORDER BY email, campaign;
~~~

`ORDER BY email, campaign` at the end sorts **the entire combined output**. Never assume the DBMS preserves insertion order of individual tables or branch listing order in `UNION ALL` without a trailing sort clause.

To limit the **overall result**:

~~~sql
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email, campaign FROM event_leads
ORDER BY email, campaign
LIMIT 3;
~~~

`LIMIT 3` applies **after combining and sorting**; it does not take three rows from each source. Without a deterministic `ORDER BY`, `LIMIT` does not guarantee which three rows are chosen.

### 11.3. When You Need Separate LIMITs per Source

In PostgreSQL, wrap branches in parenthesized subqueries to limit **each branch**:

~~~sql
-- Take the two rows with highest lead_id from each source,
-- then combine into at most four rows.
(SELECT 'web'::TEXT AS source_name, lead_id, email
 FROM web_leads
 ORDER BY lead_id DESC
 LIMIT 2)
UNION ALL
(SELECT 'event'::TEXT AS source_name, lead_id, email
 FROM event_leads
 ORDER BY lead_id DESC
 LIMIT 2)
ORDER BY source_name, lead_id DESC;
~~~

These are two separate rules:

- `LIMIT 2` **inside each branch** decides which rows that source contributes.
- Outermost `ORDER BY` decides how the combined rows are displayed.

Increasing `lead_id` in this example does not necessarily equal **actual event timestamp**. If “two newest submissions” is required, store reliable timestamps and define tie-breaking rules.

### 11.4. DISTINCT Does Not Guarantee Order

Even if outputs from `UNION` or `SELECT DISTINCT` happen to look sorted on a few runs, **order is never guaranteed** without an `ORDER BY` on the returned result level.

Treat **deduplication** and **sorting** as two separate concerns:

~~~sql
SELECT email
FROM web_leads
UNION
SELECT email
FROM event_leads
ORDER BY email;
~~~

This statement both retrieves distinct emails and requests sorting by `email`. One behavior never implies the other automatically.

## 12. How Do Set Operations Differ from JOIN?

### 12.1. Vertical Stacking vs. Horizontal Combining

~~~text
UNION ALL / UNION / INTERSECT / EXCEPT
    Compares or stacks ROWS sharing the same column structure.

JOIN
    Combines data from tables along a LINKING CONDITION,
    usually producing rows containing columns from multiple sources.
~~~

Example:

~~~sql
-- Vertically stack submissions: 11 rows.
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email, campaign FROM event_leads;
~~~

Compare with:

~~~sql
-- Pair up submissions sharing email and campaign.
SELECT
    w.lead_id AS web_lead_id,
    e.lead_id AS event_lead_id,
    w.email,
    w.campaign
FROM web_leads AS w
JOIN event_leads AS e
  ON e.email = w.email
 AND e.campaign = w.campaign;
~~~

On sample data, `JOIN` returns **8 row pairs**, not the two rows of `INTERSECT`:

- `(An,sql)`: 3 website rows × 2 event rows = **6 pairs**.
- `(Bình,sql)`: 1 × 2 = **2 pairs**.

This row multiplication is **not inherently an error**: `JOIN` describes every matching record pair. Yet if a developer wants “which email–campaign pairs appear in both sources”, `INTERSECT` expresses that intent directly.

### 12.2. DISTINCT Is Not Medicine for a Broken JOIN

Suppose a customer–order–line-item query accidentally multiplies rows due to a flawed join or missing key. Adding `DISTINCT` can make output **look** right while hiding the root flaw:

- A broken JOIN may pair rows across **different customers** or **different tenants**.
- `DISTINCT` may hide duplicate rows yet leave earlier `SUM` or `COUNT` calculations wrong.
- Two identical-looking rows may represent **two valid events** that ought to be preserved.

The right workflow is verifying **primary keys, foreign keys, relationship multiplicities, and JOIN conditions**, using `DISTINCT` only when **distinct output rows** are genuinely the business requirement.

### 12.3. When Does UNION Substitute for OR or JOIN?

Some queries can be written either with `WHERE cond1 OR cond2` or by combining two filtered branches with `UNION`. They are equivalent only when:

- Both sides read **the exact same record source or matching defined sets**;
- Column lists and duplicate-handling semantics align;
- No differences exist in `NULL`s, JOINs, `LIMIT`, or branch-specific filters.

For instance, `UNION ALL` of two filters on the same table emits rows matching both conditions **twice**, whereas `WHERE cond1 OR cond2` reads each source row once (prior to any other row-multiplying operations). Never swap them without checking multiset semantics.

## 13. Deduplicating Query Results vs. Preventing Duplicates in Data

### 13.1. DISTINCT Does Not Create an Integrity Constraint

Example:

~~~sql
SELECT DISTINCT email
FROM web_leads;
~~~

returns An's email once, even though the table still stores **three entries** for An. `DISTINCT` **does not delete** source rows and does not block duplicate entries from being inserted later.

If business rules require each **verified contact** to appear at most once in a directory table, create a dedicated table with an appropriate key:

~~~sql
CREATE TABLE verified_contacts (
    email TEXT PRIMARY KEY,
    verified_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO verified_contacts (email)
VALUES ('an@example.test');

-- In PostgreSQL: if email already exists, do not create a second row.
INSERT INTO verified_contacts (email)
VALUES ('an@example.test')
ON CONFLICT (email) DO NOTHING;
~~~

`PRIMARY KEY(email)` requires email to be **unique and non-NULL** in this table. `ON CONFLICT` here handles existing entries under that constraint, without shrinking `web_leads`. In real models, email should only be a primary key when the business confirms it is a valid, stable identifier compliant with personal data policies.

### 13.2. Picking Which Record to Keep Requires Business Rules

Suppose two rows share the same email, yet:

- One row is verified and the other is not.
- One row updated its address more recently while the other is stale.
- One row belongs to tenant A and the other to tenant B.
- Two rows share an email because two legitimate accounts use a shared contact address.

`DISTINCT email` alone cannot decide **which record to keep**. Clarify:

1. Which **key** identifies the entity, and within what **scope**?
2. Are duplicate records truly **copies of the same event** or distinct events?
3. When choosing one representative record, do we pick by **timestamp, verification state, status, or source priority**?
4. Must we preserve **history, provenance, and merge reason** for auditing?
5. Under concurrent writes, do `UNIQUE` constraints and transactions enforce the right rules?

Without answers to these, never physically delete stored data simply because a query shows matching values.

### 13.3. Distinguishing Three Actions

| Action | Typical Mechanism | Alters Source Data? |
|---|---|---|
| Display only distinct values | `SELECT DISTINCT` or `UNION` | **No** |
| Detect and summarize duplicates | `GROUP BY ... HAVING COUNT(*) > 1` | **No** |
| Prevent duplicate keys on write | `PRIMARY KEY`, `UNIQUE`, transaction checks | **Affects write operations** |
| Merge or clean up stored duplicates | Controlled data-fix pipeline, key reconciliation, audit trail | **Yes**, requires design and testing |

In many DBMSs, `UNIQUE` and `NULL` follow specific rules; e.g., PostgreSQL by default allows multiple NULLs in a UNIQUE column, whereas primary keys forbid NULL. Never treat a nullable `UNIQUE` column as a strict candidate key without checking.

## 14. Performance and Choosing the Right Operation

### 14.1. UNION ALL Generally Avoids Deduplication Work

Logically, `UNION ALL` simply **retains rows from both queries**, whereas `UNION` must identify equivalent rows to reduce output to distinct tuples.

In PostgreSQL, depending on the plan, deduplication may use **sort/Unique** or **hashing/aggregation**. This can consume significant memory, CPU, and I/O on large datasets.

Therefore, **when business semantics need all occurrences**, `UNION ALL` is natural in both meaning and cost. Yet never claim every `UNION ALL` is faster in every system; it still depends on filters, data types, indexes, parallelism, and the actual plan.

### 14.2. Select Only Needed Columns

Compare:

~~~sql
-- Only email and campaign needed for deduplication.
SELECT email, campaign FROM web_leads
UNION
SELECT email, campaign FROM event_leads;
~~~

against pulling dozens of wide columns from both tables. More columns widen every intermediate row and also alter uniqueness. Including a source-specific `lead_id` causes rows that matched on email–campaign to **no longer be duplicates**.

Define **what constitutes a distinct row** before picking columns; avoid `SELECT *` out of convenience.

### 14.3. Filter as Early as Appropriate

If analyzing only the `sql` campaign:

~~~sql
SELECT email, campaign
FROM web_leads
WHERE campaign = 'sql'

UNION ALL

SELECT email, campaign
FROM event_leads
WHERE campaign = 'sql';
~~~

Each branch returns only needed rows, giving the optimizer a chance to reduce intermediate volume. Verify that the filter **holds on both sources** and drops no facts needed to answer the question.

### 14.4. Inspect Execution Plans with EXPLAIN

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT email, campaign FROM web_leads
UNION
SELECT email, campaign FROM event_leads;

EXPLAIN (ANALYZE, BUFFERS)
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email, campaign FROM event_leads;
~~~

In PostgreSQL, `ANALYZE` **executes the query** to gather metrics; `BUFFERS` reports buffer cache hits/reads. With these illustrative `SELECT`s no data is written, though large datasets can still consume substantial resources.

Inspect actual row counts, deduplication algorithms, sort/hash steps, memory, timing, and I/O instead of guessing from operator names. For `INTERSECT`/`EXCEPT`, also check overlap ratios and data types to gauge real efficiency.

### 14.5. Indexes Do Not Replace Deduplication Operations

An index on `(campaign, email)` can help queries filtering or sorting those two columns on some workloads, yet:

- Does not turn `UNION ALL` into `UNION`.
- Does not ensure two separate sources never hold the same email.
- Does not always make `UNION` optimal; the DBMS still processes results from **both sources**.
- Adds write overhead and storage cost, so justify indexes from real workloads.

Before creating new indexes, check existing keys/indexes and read/write application demands.

## 15. Common Errors When Combining Results

| Error | Consequence | Fix |
|---|---|---|
| Using `UNION` to merge event logs needing every entry. | Drops duplicate occurrences. | Use `UNION ALL` and carry ID/source if events must stay identifiable. |
| Using `UNION ALL` for a list requiring distinct items. | Output contains unwanted duplicate rows. | Choose `UNION` or `DISTINCT` on the right columns. |
| Thinking `UNION` deduplicates by just one arbitrary column. | Keeps rows differing in other columns despite same email. | Choose the exact set of **output columns** participating in deduplication. |
| Using `INTERSECT` to count overlapping occurrences. | Keeps each distinct row at most once. | Use `INTERSECT ALL` or grouped counts when multiset overlap matters. |
| Swapping operands of `EXCEPT`. | Returns rows missing in the opposite direction. | State “A minus B” clearly; check both directions during reconciliation. |
| Using `EXCEPT` when occurrence-count differences matter. | Misses a row appearing twice extra in one source. | Use `EXCEPT ALL` or frequency-comparison tables. |
| Mismatching column counts on two sides. | Syntax/set-compatibility error. | Align column lists before combining. |
| Selecting compatible types in swapped column order. | SQL runs yet values land in wrong semantic columns. | Check column order on every branch by name and type. |
| Relying on a branch's ORDER BY for whole-result order. | Final output order is unguaranteed. | Use outermost `ORDER BY`. |
| Placing trailing `LIMIT` thinking it limits each branch. | Takes wrong row counts from each source. | Use parenthesized subqueries if per-branch limits are needed. |
| Omitting parentheses when mixing `INTERSECT` with `UNION`/`EXCEPT`. | Output changes due to operator precedence. | Add parentheses to express intended grouping. |
| Rewriting `INTERSECT` as `JOIN` on `=` forgetting NULLs. | Fails to match NULL rows while set ops treat them as matching. | Account for NULL semantics and row multiplication. |
| Using `DISTINCT` to hide a broken JOIN. | Report may “look right” while totals are wrong. | Fix relationships, keys, and JOIN conditions. |
| Calling `COUNT(*)` “distinct customers”. | Counts event rows instead of identities. | Clarify business key and use proper distinct counting. |
| Putting `UNIQUE` on a multi-event log table. | Rejects legitimate repeated events per email/campaign. | Separate event log tables from unique directory tables if needed. |

## 16. Practice Exercises and Self-Check Questions

### Exercise 1. UNION vs. UNION ALL

From `web_leads` (5 rows) and `event_leads` (6 rows), selecting `email, campaign` on both sides: how many rows does `UNION ALL` return? How many does `UNION` return?

**Answer:** `UNION ALL` has **11** rows. `UNION` has **5** distinct pairs.

### Exercise 2. Distinct Emails Only

On the same dataset, if you select only `email` and use `UNION`, how many rows remain? Why does this differ from Exercise 1?

**Answer:** **4 emails**: An, Bình, Chi, and Dũng. Bình's two pairs differ by campaign yet share the same email, so they collapse when `campaign` is omitted.

### Exercise 3. Computing INTERSECT and INTERSECT ALL

`(An,sql)` appears 3 times on website and 2 times at events. How many times does it appear in `INTERSECT` and `INTERSECT ALL`?

**Answer:** Once in `INTERSECT`; **2 times** in `INTERSECT ALL` because `min(3,2) = 2`.

### Exercise 4. Computing EXCEPT and EXCEPT ALL

Still with `(An,sql)` appearing 3 times on website and 2 times at events: how many An/sql rows appear in `web EXCEPT event` and `web EXCEPT ALL event`?

**Answer:** `EXCEPT` has **0** An/sql rows because it appears in both sources; `EXCEPT ALL` has **1** row because `max(3−2,0)=1`.

### Exercise 5. Direction of EXCEPT

Write a query finding email–campaign pairs present in events but absent from the website.

**Suggested answer:**

~~~sql
SELECT email, campaign FROM event_leads
EXCEPT
SELECT email, campaign FROM web_leads
ORDER BY email, campaign;
~~~

Result contains `(Bình,data)` and `(Dũng,sql)`.

### Exercise 6. Detecting Duplicate Records

Write a query returning `email, campaign`, and **occurrence count** across both sources, keeping only pairs appearing two or more times.

**Suggested answer:**

~~~sql
SELECT email, campaign, COUNT(*) AS occurrences
FROM (
    SELECT email, campaign FROM web_leads
    UNION ALL
    SELECT email, campaign FROM event_leads
) AS all_leads
GROUP BY email, campaign
HAVING COUNT(*) >= 2
ORDER BY occurrences DESC, email;
~~~

Result: An/sql appears **5 times**, Bình/sql **3 times**.

### Exercise 7. Are NULLs Collapsed in UNION?

Two queries each return one `NULL::TEXT` row. How many rows do `UNION` and `UNION ALL` return respectively? Does this contradict `NULL = NULL` returning UNKNOWN?

**Answer:** `UNION` returns one NULL row; `UNION ALL` returns two NULL rows. No contradiction: set operations have their own **duplicate-identification rules** distinct from `=` comparisons in `WHERE`.

### Exercise 8. Swapped Column Order

Why can this statement run in PostgreSQL yet be semantically wrong?

~~~sql
SELECT email, campaign FROM web_leads
UNION ALL
SELECT campaign, email FROM event_leads;
~~~

**Answer:** both sides have two `TEXT` columns, yet the first column from events is campaign rather than email. Set operations align by **position**, not by column name.

### Exercise 9. Operator Precedence

Are `A UNION (B INTERSECT C)` and `(A UNION B) INTERSECT C` always equivalent? Prove using `A={1}, B={2}, C={2}`.

**Answer:** no. The first yields `{1,2}`; the second yields only `{2}`. In PostgreSQL, `INTERSECT` has higher precedence than `UNION` when unparenthesized.

### Exercise 10. Are UNION/INTERSECT and JOIN the Same?

Why does JOINing both sources on `email, campaign` yield **8 pairs**, while `INTERSECT` returns only **2 distinct pairs**?

**Answer:** JOIN produces **all matching row pairs**: An/sql yields `3 × 2 = 6` pairs; Bình/sql yields `1 × 2 = 2` pairs. `INTERSECT` returns **each distinct pair at most once**.

### Exercise 11. Keeping the Latest Record

To pick the latest record per email, can you just use `DISTINCT email, campaign`? What information is needed?

**Suggested answer:** no. `DISTINCT` does not select by time. You need a **reliable occurrence/update timestamp**, tie-breaking rules for identical timestamps, and can use `ROW_NUMBER() OVER (PARTITION BY email ORDER BY occurred_at DESC, event_id DESC)` selecting rank 1.

### Exercise 12. Does DISTINCT Fix Duplicates in the Table?

`web_leads` has three rows for An/sql. Running `SELECT DISTINCT email, campaign` returns one An/sql row. What happens if another An/sql entry arrives right after?

**Answer:** the underlying table receives an additional row; the DISTINCT query still returns one An/sql pair if values match. It **does not block INSERTs** or alter stored data.

### Exercise 13. Choosing Syntax for System Logs

An application merges logs from three servers to count total events. Should it use `UNION` by default?

**Answer:** usually **no**. If every event must be counted, use `UNION ALL` and carry an appropriate ID/source/timestamp. If **truly duplicated retry deliveries** exist, deduplicate by **event identifier and idempotency contract**, not merely matching a few log columns.

### Exercise 14. Counting Distinct Customers

A statistician says “There are 11 interested people” because `UNION ALL` returns 11 rows. Is that conclusion right? If counting by email, what is the count, and does that prove the number of people?

**Answer:** 11 is **the count of recorded entries** in the sample, not proof of 11 people. There are **4 distinct emails**, yet email count alone does not prove headcount because one person can use multiple emails or multiple people can share one email.

### Exercise 15. Choosing the Right Operation

Combine the sources to build three reports:

1. All customer entries, including duplicates.
2. List of `(email,campaign)` pairs appearing in at least one source, without duplicates.
3. List of `(email,campaign)` pairs appearing in both sources, without duplicates.

**Answer:** use **`UNION ALL`**, **`UNION`**, and **`INTERSECT`** respectively on the same column list.

## 17. Key Takeaways

1. **SQL SELECTs typically produce multisets**, so rows can repeat. **`DISTINCT`** returns distinct rows in **output** without deleting source data.
2. **`UNION ALL`** preserves multiplicities, whereas **`UNION`** deduplicates across **all output columns**.
3. **`INTERSECT`** returns rows common to both results; **`EXCEPT`** returns left-side rows absent from the right side. Both return distinct rows by default.
4. For **`ALL`** variants: union multiplicity is `a+b`, intersection is `min(a,b)`, and left-minus-right difference is `max(a−b,0)`.
5. Set operations require **equal column counts, compatible types, and aligned column order**. Output column names come from the first branch; rows compare by **position**, not name.
6. During deduplication, **NULLs in the same position are treated as equivalent**, unlike `NULL = NULL` returning UNKNOWN; `COUNT(*)`, `COUNT(column)`, and `COUNT(DISTINCT column)` also serve distinct purposes.
7. Only an **outermost `ORDER BY`** guarantees output ordering; **parentheses** control `LIMIT` scope and operator precedence. In PostgreSQL, `INTERSECT` binds tighter than `UNION`/`EXCEPT`.
8. **Set operations stack/compare rows vertically; JOIN forms row combinations along link conditions**. Never use DISTINCT to paper over a broken JOIN.
9. Use `UNIQUE`, keys, and reconciliation workflows when **protecting data at write time**. When only a distinct report list is needed, `DISTINCT` or set operations suffice.
10. Before optimizing, define **what “duplicate” means in business terms**, measure data and execution plans, and use `UNION` over `UNION ALL` only when deduplication is genuinely required.

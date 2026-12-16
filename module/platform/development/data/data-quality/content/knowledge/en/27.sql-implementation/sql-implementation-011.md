# Verifying Differences in NULL, String Comparison, and Time Across Database Management Systems

**Chapter:** SQL Implementation  
**Module:** `DATA_QUALITY`  
**Language:** English

A data quality check may run successfully on PostgreSQL, then be ported to MySQL, SQL Server, Oracle, or BigQuery and still return a **different** row count, error rate, or set of records. The root cause does not necessarily lie in the source data: how a database management system interprets `NULL`, empty strings, the `CHAR` type, collation, case-insensitive comparison, Unicode, `DATE`, `TIMESTAMP`, and time zones can differ. For systems checking payments, customer identities, or operational data, a tiny difference in semantics can cause thousands of records to be wrongly accepted, falsely flagged as errors, falsely duplicated, or omitted from reconciliation.

For example, the clause `WHERE email <> 'a@example.test'` **does not** select rows where `email IS NULL`; Oracle typically treats the empty character string `''` as `NULL` in traditional character-type columns; a case-insensitive collation may treat `'ABC' = 'abc'` while another collation distinguishes them; and a local day starting/ending at midnight can correspond to **23, 24, or 25** actual hours when a time zone transitions for DST. If you only check row counts after migration without comparing individual keys and error categories, the `DATA_QUALITY` dashboard can easily show a false green.

`DATA_QUALITY` evaluates six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; learners practice profiling, rules, metrics, anomaly detection, defective-record handling, and pipeline monitoring using **SQL/Java**. Therefore, the goal of this lesson is not to memorize a table of "dialect A differs from dialect B" and swap a few functions. The goal is to build a **semantic contract**, verify it with **golden cases**, run **cross-DBMS differential tests**, and accept SQL changes only when critical findings/decisions remain equivalent or any differences have been approved.

> **Technical scope:** The illustrative examples target PostgreSQL 14+, MySQL 8.0+, SQL Server 2019+/2022+, Oracle Database with traditional character and timestamp types, GoogleSQL for BigQuery, and modern SQLite. Differences may depend on the exact version, data types, connection/session settings, collation, locale, timezone database, and even the client/driver. When behavior is not uniform across all versions, this lesson shows how to **verify directly** rather than drawing absolute conclusions. Illustrative queries belong to the explicitly noted dialect; do not assume the syntax can be copied verbatim to every engine.

**All example data is synthetic**, not real customer information. Do not run collation, schema, timezone, unique constraint, or bulk update changes in production just to test the lesson. Do not write raw identifiers/tokens to shared logs or export files during quality checks.

## Learning Objectives

After this lesson, learners can:

1. Explain **SQL three-valued logic**: `TRUE`, `FALSE`, `UNKNOWN`; interpret `IS NULL`, `= NULL`, `<>`, `NOT IN`, `NOT EXISTS`, `JOIN`, `CHECK`, and `COUNT`.
2. Distinguish **missing**, `NULL`, empty string, whitespace-only string, a Unicode whitespace character, not-applicable value, and unmeasurable checker state.
3. Design dialect-specific **null-safe equality** comparisons without using collision-prone sentinels to replace `NULL`.
4. Identify differences in `UNIQUE`/`GROUP BY`/`DISTINCT`/`ORDER BY` when columns contain `NULL`, trailing spaces, or different collations.
5. Separate **byte identity**, Unicode code points, NFC/NFKC normalization, case folding, accent folding, and **business canonical identity**; detect collisions during migration.
6. Compare string equality, case sensitivity, padding, and collation in PostgreSQL, MySQL, SQL Server, Oracle, BigQuery, and SQLite in a verifiable way.
7. Distinguish **instant**, local date-time, local date, offset, timezone ID, business date, event time, ingestion time, and deadline.
8. Write **half-open** time intervals and accurately convert local-day boundaries to instants, including DST transitions and ambiguous/nonexistent local times.
9. Identify differences among PostgreSQL `timestamptz`, MySQL `TIMESTAMP/DATETIME`, SQL Server `datetime2/datetimeoffset`, Oracle timestamp variants, BigQuery `TIMESTAMP/DATETIME`, and SQLite storage conventions.
10. Write engine-specific verification SQL and create a **golden semantic test matrix** before and after environment changes.
11. Use Java 17+ `java.time`, `Normalizer`, and JDBC typed parameters to avoid inadvertently changing semantics via the client.
12. Preserve exact denominators, grain, and **measurement state**; never treat `CHECK_ERROR`, absent sources, or `NULL` records dropped from `WHERE` as PASS data.
13. Build a migration verification plan with source/reference snapshots, keyset reconciliation, outcome comparison, checker coverage, and rollout/rollback.

## 1. First, Lock Down What "Correct" Means

### 1.1. A Business Rule Cannot Be Just a SQL Query

Take the rule `CUSTOMER_EMAIL_REQUIRED`. The clause `WHERE email IS NULL` finds `NULL`, but does it find `''`, `' '`, or `U+00A0` (non-breaking space)? If an Oracle column stores empty strings as `NULL` while PostgreSQL keeps empty distinct from `NULL`, the two engines will produce different results unless we define **which inputs count as missing**.

Minimum rule contract:

~~~text
rule_id / rule_version
asset / source / tenant / business identity grain
required/optional applicability
input schema and type
nullability and missing semantics
normalization/canonicalization policy
collation and comparison contract
timestamp/timezone/business calendar contract
reference snapshot / data snapshot
expected source/manifest / window finality
reason codes / severity / decision
measurement state and evidence
~~~

Example of an approved policy:

~~~text
Rule: CUSTOMER_EMAIL_REQUIRED v2
Applicability: current customer record; email mandatory
missing:
  NULL -> MISSING
  empty STRING -> MISSING
  ASCII spaces only -> MISSING
  U+00A0 -> INVALID_WHITESPACE (not auto-trimmed)
  other non-empty values -> evaluate format
Normalization:
  no implicit email casefold in raw evidence
  field-specific canonicalization for dedup only
Metric grain:
  distinct (tenant_id, source_system, customer_id)
Outcome:
  missing/invalid count; denominator all eligible IDs
~~~

This policy intentionally distinguishes **missing** from **invalid whitespace**; another organization may choose a different policy, but it must be versioned and checked consistently. Do not use an arbitrary `TRIM` chain as a substitute for a business decision.

### 1.2. Three Kinds of "Absence" Are Not the Same

| Phenomenon | Example | Semantics to Preserve |
| --- | --- | --- |
| **Missing field value** | SQL `NULL` | Unknown/absent at the column; requires applicability check. |
| **Present but empty value** | `''` | May be missing or valid value per contract; Oracle differs. |
| **Missing expected record** | Source did not send customer ID | Cannot be detected with `WHERE` on actual rows; requires an expected registry. |
| **Not applicable** | Optional `middle_name` | `NOT_APPLICABLE` differs from `PASS`; does not automatically enter the denominator. |
| **Unmeasurable** | DB timeout, parse/checker error | `CHECK_ERROR/UNKNOWN`; do not convert to "zero errors." |
| **Not yet final** | Late source or pending manifest | `PENDING/UNKNOWN` until window finality is reached. |

### 1.3. Defining Equivalence When Switching Engines

Switching from engine A to engine B can only be called **business-equivalent** when, given the same authoritative source/reference snapshots and policy:

\[
E_A=E_B,\quad
V_A=V_B,\quad
F_A=F_B,\quad
D_A=D_B.
\]

Where \(E\) is **expected keys**, \(V\) is **eligible keys**, \(F\) is the **set of findings with reason/version**, and \(D\) is **release/quarantine decisions**. If two SQL queries return the same `COUNT(*)` but select different customer IDs, the measurements are **not equivalent**.

## 2. SQL Has Three-Valued Logic: TRUE, FALSE, UNKNOWN

### 2.1. Why NULL Cannot Be Replaced by a Dummy Value

SQL `NULL` generally represents a **missing or unknown value**, not the string `'NULL'` or the number 0. According to standard semantics:

~~~sql
-- PostgreSQL syntax; 3VL conditions share the same foundational semantics.
SELECT
    (NULL = NULL)              AS null_equals_null,
    (NULL <> 10)               AS null_not_ten,
    (10 = 10)                  AS ten_equals_ten,
    (10 IS NULL)               AS ten_is_null,
    (NULL IS NULL)             AS null_is_null;
~~~

Expected in PostgreSQL: `null_equals_null` and `null_not_ten` return `NULL` (logically equivalent to `UNKNOWN`), `ten_equals_ten=TRUE`, `ten_is_null=FALSE`, `null_is_null=TRUE`. Clients may render `NULL` as blank; inspect the type and use an explicit `CASE` in tests to avoid confusion.

### 2.2. SQL 3VL Truth Table

| A | B | A AND B | A OR B |
| --- | --- | --- | --- |
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

And:

| A | NOT A |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

`WHERE` keeps only rows where the predicate evaluates to **TRUE**; **both FALSE and UNKNOWN are filtered out**. Therefore:

~~~sql
-- Does not find records with value=NULL.
SELECT *
FROM some_table
WHERE value <> 'OK';

-- Finds values different from OK, plus NULL according to the business rule.
SELECT *
FROM some_table
WHERE value <> 'OK' OR value IS NULL;
~~~

**Do not infer** that "WHERE returns no records" means the rule is PASS when `NULL` is a case that should be reported as an error or when measurement did not run.

### 2.3. Explicit CASE Classification Instead of Implicit Comparison

~~~sql
-- PostgreSQL example, using synthetic data.
SELECT
  CASE
    WHEN CAST(NULL AS TEXT) IS NULL
      THEN 'MISSING_SQL_NULL'
    WHEN CAST(NULL AS TEXT) = 'OK'
      THEN 'MATCHED'
    ELSE 'OTHER_VALUE'
  END AS classification;
~~~

Expected `MISSING_SQL_NULL`. Placing the `IS NULL` branch before `=` prevents falling into the `ELSE` branch due to `UNKNOWN`. A `UNKNOWN_SOURCE/CHECK_ERROR` status should be tracked at the **run-level**, not stuffed into a field value if the check did not execute.

### 2.4. CHECK Constraints Must Also Account for UNKNOWN

In SQL, a `CHECK (price >= 0)` constraint only rejects expressions that evaluate to **FALSE**; for `price=NULL`, the condition is `UNKNOWN` and is usually **not rejected by CHECK**. To require a value, add `NOT NULL` or an explicit check.

~~~sql
-- PostgreSQL.
CREATE TEMP TABLE demo_price (
    price_minor BIGINT CHECK (price_minor >= 0)
);
INSERT INTO demo_price VALUES (100), (NULL);
-- Both 100 and NULL can be accepted.

CREATE TEMP TABLE demo_price_required (
    price_minor BIGINT NOT NULL CHECK (price_minor >= 0)
);
-- Inserting NULL into the second table must be rejected.
~~~

A migration that only copies `CHECK (amount >= 0)` while forgetting `NOT NULL` can silently degrade completeness even though the schema appears to have a validity rule.

### 2.5. AND/OR with UNKNOWN Can Let Conditions "Slip Through"

~~~text
email=NULL

email = 'a@example.test'        -> UNKNOWN
email <> 'a@example.test'       -> UNKNOWN
email IS NULL                  -> TRUE
email='a@example.test' OR TRUE -> TRUE
email='a@example.test' AND FALSE -> FALSE
NOT (email='a@example.test')  -> UNKNOWN
~~~

In a test harness, distinguish `TRUE/FALSE/UNKNOWN` using `CASE WHEN ... THEN 'TRUE' WHEN NOT (...) THEN 'FALSE' ELSE 'UNKNOWN' END`, but **never inject arbitrary SQL predicates from user input** into production queries.

## 3. NULL in IN, NOT IN, and Anti-Joins

### 3.1. "NULL Poisoning" in NOT IN

~~~sql
-- PostgreSQL; runs directly on the inline fixture.
WITH expected(id) AS (
  VALUES (1),(2),(3)
),
observed(id) AS (
  VALUES (1),(NULL)
)
SELECT id
FROM expected
WHERE id NOT IN (SELECT id FROM observed);
~~~

Some people expect 2 and 3, but the result is typically **0 rows**: for `id=2`, the condition is equivalent to `2<>1 AND 2<>NULL` = `TRUE AND UNKNOWN = UNKNOWN`. `WHERE` filters out `UNKNOWN`.

### 3.2. NOT EXISTS Makes Anti-Joins Unambiguous

~~~sql
WITH expected(id) AS (
  VALUES (1),(2),(3)
),
observed(id) AS (
  VALUES (1),(NULL)
)
SELECT e.id
FROM expected AS e
WHERE NOT EXISTS (
  SELECT 1 FROM observed AS o
  WHERE o.id=e.id
);
~~~

Expected `2,3`. If **NULL itself were a meaningful business key** (usually disallowed), custom null-safe matching would be required. If keys must be `NOT NULL`, it is best to validate the key contract and report `INVALID_NULL_KEY` rather than treating NULL as a valid key.

### 3.3. Anti-Joins and Three Finding Categories

In `DATA_QUALITY`, separate:

- `MISSING_EXPECTED_KEY`: expected key has no corresponding actual key.
- `EXTRA_OBSERVED_KEY`: actual key does not belong to the expected set.
- `INVALID_NULL_KEY`: actual receipt has a null key and cannot be reconciled.

Merely filtering out null keys before an anti-join without counting `INVALID_NULL_KEY` can hide a validity/completeness gap. For large datasets, apply the full tenant/source/date scope on both sides and use composite indexes where appropriate; **exact keyset correctness takes priority over performance**.

### 3.4. Generic SQL Checks Using COALESCE NULL Sentinels Can Be Wrong

~~~sql
-- Counterexample: the sentinel may be real data.
SELECT COALESCE(value, 'UNKNOWN') AS join_key
FROM some_table;
~~~

If real data contains `value='UNKNOWN'`, both NULL and the real value merge into a single key. This can create false duplicates, false parent matches, and inaccurate uniqueness/accuracy metrics. Use the dialect's null-safe equality or classify NULL separately; do not turn a sentinel into a "canonical key" unless proven outside the domain.

## 4. Null-Safe Equality: Same Intent, Different Syntax

### 4.1. Contract for Comparing Two Nullable Values

Suppose we need to reconcile `source.email` and `reference.email`. A **null-safe equal** policy expects:

| Source | Reference | Equal Under "NULL = NULL"? | Notes |
| --- | --- | --- | --- |
| `'A'` | `'A'` | TRUE | Collation/case not yet considered. |
| `'A'` | `'B'` | FALSE | Different values. |
| NULL | `'A'` | FALSE | One side missing. |
| `'A'` | NULL | FALSE | One side missing. |
| NULL | NULL | TRUE | **Only** when the rule treats both missing as equivalent. |

The last rule is not necessarily "NULL equals NULL": for a **mandatory** field such as `customer_email`, both source and reference being NULL is still a **completeness FAIL**, even if the equality comparator returns TRUE. Separate **presence validation** from **accuracy reconciliation**.

### 4.2. Dialect-Specific Tools

| DBMS / Version | Null-Safe Equal | Null-Safe Different | Things to Remember |
| --- | --- | --- | --- |
| **PostgreSQL** | `a IS NOT DISTINCT FROM b` | `a IS DISTINCT FROM b` | Returns TRUE/FALSE even with NULL. |
| **MySQL** | `a <=> b` | `NOT (a <=> b)` | MySQL operator; string comparison still obeys collation. |
| **SQL Server 2022+** | `a IS NOT DISTINCT FROM b` | `a IS DISTINCT FROM b` | Do not use this syntax on SQL Server 2019 without verifying support. |
| **SQL Server pre-2022** | `a=b OR (a IS NULL AND b IS NULL)` in `ON` | `a<>b OR (a IS NULL AND b IS NOT NULL) OR (a IS NOT NULL AND b IS NULL)` | OR-based equality expressions can yield UNKNOWN when one side is NULL; still non-matching in JOIN/WHERE, but use CASE if a 2-valued boolean is needed. |
| **BigQuery GoogleSQL** | `a IS NOT DISTINCT FROM b` | `a IS DISTINCT FROM b` | Must align type, collation, and timezone in addition to NULL. |
| **SQLite** | `a IS b` or DISTINCT syntax depending on version | `a IS NOT b` | `IS`/`IS NOT` has null-safe behavior in SQLite, **not** portable SQL. |
| **Oracle** | Explicit CASE/OR for null pairs | Explicit CASE | Do not assume every Oracle version supports identical DISTINCT FROM syntax; check release version. |

Two values **both being NULL** and testing null-safe equal does not automatically make the record "complete" or "accurate." It is only one predicate serving a specific rule.

### 4.3. PostgreSQL and BigQuery: IS DISTINCT FROM

~~~sql
-- PostgreSQL (supports this operator), illustrating both directions.
SELECT
  (NULL::TEXT IS NOT DISTINCT FROM NULL::TEXT)
      AS both_missing_equal,
  (NULL::TEXT IS DISTINCT FROM 'A'::TEXT)
      AS one_side_missing,
  ('A'::TEXT IS DISTINCT FROM 'B'::TEXT)
      AS different_values;
~~~

All three expressions are expected to be TRUE. Use `IS DISTINCT FROM` for nullable columns during reconciliation **after** confirming source/reference snapshots and eligibility.

### 4.4. MySQL: The `<=>` Operator

~~~sql
-- MySQL 8.0+.
SELECT
  (NULL <=> NULL) AS both_null_equal,
  (NULL <=> 'A') AS one_null_not_equal,
  ('A' <=> 'A') AS same_value,
  NOT ('A' <=> 'B') AS different_values;
~~~

Expected `1,0,1,1`. However, `'A'<=>'a'` can be TRUE under a case-insensitive collation; null-safe **does not mean binary-string-safe**.

### 4.5. SQL Server: Distinguishing 2019 and 2022+

~~~sql
-- SQL Server 2022+.
SELECT
  CASE WHEN CAST(NULL AS varchar(10))
                IS NOT DISTINCT FROM
                CAST(NULL AS varchar(10))
       THEN 'EQUAL' ELSE 'NOT_EQUAL' END AS verdict;
~~~

For SQL Server 2019 or when uncertain of the version:

~~~sql
-- SQL Server 2019+ compatible pattern in WHERE/JOIN.
-- When a 2-valued outcome is needed, prefer CASE for each case.
SELECT
  CASE
    WHEN a IS NULL AND b IS NULL THEN 'EQUAL'
    WHEN a IS NULL OR b IS NULL THEN 'NOT_EQUAL'
    WHEN a = b THEN 'EQUAL'
    ELSE 'NOT_EQUAL'
  END AS verdict
FROM (
  SELECT CAST(NULL AS varchar(10)) AS a,
         CAST('A' AS varchar(10)) AS b
) AS x;
~~~

Check the collations of `a` and `b` separately. In SQL Server, `a=b` with one side NULL could depend on syntax/legacy mode in very old environments, but modern systems should require `ANSI_NULLS ON` and avoid legacy settings to "fix" logic.

### 4.6. Oracle: Explicit CASE for Both NULL and Values

~~~sql
-- Oracle Database: SELECT from DUAL.
SELECT
  CASE
    WHEN a IS NULL AND b IS NULL THEN 'EQUAL'
    WHEN a IS NULL OR b IS NULL THEN 'NOT_EQUAL'
    WHEN a = b THEN 'EQUAL'
    ELSE 'NOT_EQUAL'
  END AS verdict
FROM (
  SELECT CAST(NULL AS VARCHAR2(10)) AS a,
         CAST('A' AS VARCHAR2(10)) AS b
  FROM dual
);
~~~

Because Oracle commonly converts `VARCHAR2 ''` to `NULL`, the empty-vs-NULL distinction must be **evaluated from ingestion/source metadata** before data coercion occurs; once both inputs have been stored as NULL, queries on the column cannot reconstruct whether an entry was originally an "empty string" or "absent value."

### 4.7. Do Not Use COALESCE to Dodge NULL Predicates

~~~sql
-- WRONG when the sentinel can actually appear in real data.
WHERE COALESCE(a,'NOT_SET') = COALESCE(b,'NOT_SET')
~~~

If the business domain includes `'NOT_SET'`, `a=NULL,b='NOT_SET'` are treated as equal. `COALESCE` can also trigger implicit type conversions and alter index usage in query plans. Replace it with null-safe equality or explicit `CASE`, and verify indexes per dialect.

## 5. Aggregation, Grouping, Distinct, and Nullable Uniqueness

### 5.1. COUNT(*) Differs from COUNT(column)

~~~sql
-- PostgreSQL.
WITH demo(value) AS (
  VALUES ('A'::TEXT),('A'),('B'),(NULL),('')
)
SELECT
  COUNT(*) AS physical_rows,
  COUNT(value) AS non_null_values,
  COUNT(DISTINCT value) AS distinct_non_null_values,
  COUNT(*) FILTER (WHERE value IS NULL)
    AS null_rows
FROM demo;
~~~

PostgreSQL expects `physical_rows=5`, `non_null_values=4`, `distinct_non_null_values=3` (A, B, empty string), and `null_rows=1`. In Oracle `VARCHAR2`, `''` typically becomes NULL, so the same conceptual data fixture yields a **different distribution**; furthermore, constructing the fixture in Oracle requires its own syntax.

`COUNT(column)` ignores NULL; `COUNT(DISTINCT column)` typically ignores NULL. `COUNT(*)` counts rows including NULL. Do not use `COUNT(non_nullable_key)` if the contract/engine could allow a null key due to a faulty migration; count invalid-null keys in a separate check.

### 5.2. GROUP BY Typically Groups NULLs Together

~~~sql
-- PostgreSQL.
WITH demo(value) AS (
  VALUES ('A'::TEXT),(NULL),(NULL),('')
)
SELECT value,COUNT(*) AS n
FROM demo
GROUP BY value
ORDER BY value NULLS FIRST;
~~~

Expected groups: `NULL→2`, `''→1`, `'A'→1`. Even though `NULL = NULL` is UNKNOWN, `GROUP BY` and `DISTINCT` have dedicated grouping rules for NULL. Do not extrapolate equality `=` intuition to all SQL operators.
### 5.3. UNIQUE and NULL Differ Across Engines

| DBMS | Nullable UNIQUE Key (Single Column) | Notes |
| --- | --- | --- |
| PostgreSQL default | Allows multiple NULLs. | PostgreSQL 15+ supports `UNIQUE NULLS NOT DISTINCT` if duplicate NULLs should be rejected. |
| MySQL | Usually allows multiple NULLs with a UNIQUE index. | Collation affects non-NULL string duplicates. |
| SQL Server | Standard unique index/constraint typically allows only one NULL on a single-column unique key. | A **filtered unique index** `WHERE col IS NOT NULL` can allow multiple NULLs when policy requires. |
| Oracle | Single-column UNIQUE typically allows multiple NULLs; `''` on a character column becomes NULL. | For composite unique keys containing NULL parts, test actual semantics; do not extrapolate from single-column behavior. |
| SQLite | UNIQUE allows multiple NULLs. | Type affinity/collation affects non-NULL equality. |
| BigQuery | Primary/foreign-key declarations, where supported, are **NOT ENFORCED**. | Do not treat key declarations as duplicate prevention; run DQ uniqueness rules. |

For composite nullable unique keys, execute the **actual fixture** on each engine; do not assume "because a single column allows multiple NULLs, every multi-column combination behaves the same." Constraints serve storage integrity, whereas duplicate business events may depend on source revision, tenant, business date, and external side effects.

### 5.4. PostgreSQL 15+: NULLS NOT DISTINCT

~~~sql
-- For PostgreSQL 15+ only and in a test environment.
CREATE TEMP TABLE demo_nullable_business_key (
    tenant_id TEXT NOT NULL,
    external_ref TEXT,
    UNIQUE NULLS NOT DISTINCT (tenant_id,external_ref)
);

INSERT INTO demo_nullable_business_key VALUES
 ('A',NULL);

-- Another row ('A',NULL) must trigger a unique violation
-- if NULLS NOT DISTINCT behaves as contracted.
~~~

`NULLS NOT DISTINCT` may suit certain business keys, but it **does not replace** `NOT NULL` when `external_ref` is mandatory: allowing even 1 NULL value is still a completeness gap. On raw tables that legitimately receive retries/revisions, do not use a UNIQUE business key to block incoming evidence without understanding the source contract.

### 5.5. SQL Server Filtered Unique Index

~~~sql
-- SQL Server, illustrating DDL on an existing table only.
CREATE UNIQUE INDEX UX_TestExternalRefNonNull
ON dbo.DemoCustomer (tenant_id,external_ref)
WHERE external_ref IS NOT NULL;
~~~

This index enforces uniqueness **within the non-NULL external_ref set**, but does not require `external_ref` to have a value. The `external_ref IS NULL` rule must remain a separate completeness check.

### 5.6. Inconsistent Default NULL Sorting

Some engines sort NULL first on `ASC` by default, while others sort it last; results also depend on dialect, collation, and whether `NULLS FIRST/NULLS LAST` is supported. Do not rely on `ORDER BY nullable_timestamp DESC LIMIT 1` to pick the latest revision without checking NULL ordering.

In cross-dialect SQL, an explicit priority can be used:

~~~sql
ORDER BY
  CASE WHEN updated_at IS NULL THEN 1 ELSE 0 END ASC,
  updated_at DESC,
  stable_tie_breaker ASC
~~~

However, verify that the engines are comparing the **same timestamp/instant type** and that the tie-breaker is genuinely stable. If `updated_at=NULL` is a data error, log a separate finding instead of merely pushing the row to the end and forgetting it.

## 6. Golden Fixtures: Differences Must Be Visible Before Migrating

A set of golden cases must cover **all value classes**:

| Case ID | Conceptual Raw Value | Purpose |
| --- | --- | --- |
| N01 | SQL NULL | Missing. |
| N02 | `''` (zero-length string) | Empty distinct from NULL? |
| N03 | `' '` (ASCII space) | Blank-only. |
| N04 | `'  A  '` | Leading/trailing whitespace. |
| N05 | `'A'` | Uppercase. |
| N06 | `'a'` | Lowercase. |
| N07 | `'Á'` / `'A'` | Accent-insensitive collation? |
| N08 | `'é'` (composed) | Unicode NFC form. |
| N09 | `'e' + U+0301` (decomposed) | Canonical equivalence, byte difference. |
| N10 | `U+00A0` (NBSP) | Unicode whitespace vs regular trim. |
| N11 | `U+200B` (zero-width space) | Invisible but non-empty. |
| N12 | `'A' + trailing spaces` in CHAR/VARCHAR | Padding/collation. |
| N13 | `'NULL'` literal string | Sentinel-collision test. |
| N14 | `'İ'`, `'I'`, `'ı'`, `'i'` | Locale-sensitive case mapping. |
| N15 | `'ß'` / `'ss'` | Full case fold differs from simple lowercase. |

Do not create all Unicode fixtures by blind copy/paste without checking code points: editors can silently normalize or change encoding. Store **expected bytes/code point sequences** in fixtures and test outputs; data governance permissions still apply if golden tests are ever adapted from real data.

### 6.1. Standardizing Test Measurements by Result Columns

~~~text
case_id
input_logical_type
input_codepoints_or_instant
expected_presence_class
expected_binary_equality
expected_business_canonical_equality
expected_collation_equality
expected_order/group behavior
expected_outcome_and_reason
engine/version/collation/session_timezone
observed_output
comparison_status (MATCH / INTENDED_DIFF / REGRESSION / CHECK_ERROR)
~~~

An engine returning `INTENDED_DIFF` is not necessarily an error. For example, Oracle character empty-string semantics differing from PostgreSQL is a **known difference**; when the contract needs to distinguish NULL from empty, design a separate provenance/ingestion representation rather than "patching" it with a query that only looks similar.

### 6.2. Reproducible PostgreSQL Fixture

~~~sql
CREATE TEMP TABLE dq_string_cases (
  case_id TEXT PRIMARY KEY,
  raw_value TEXT
);

INSERT INTO dq_string_cases(case_id,raw_value) VALUES
 ('N01',NULL),
 ('N02',''),
 ('N03',' '),
 ('N04','  A  '),
 ('N05','A'),
 ('N06','a'),
 ('N07','Á'),
 ('N08',U&'\00E9'),
 ('N09',U&'e\0301'),
 ('N10',U&'\00A0'),
 ('N11',U&'\200B'),
 ('N12','A   '),
 ('N13','NULL');

SELECT case_id,
  raw_value IS NULL AS is_null,
  COALESCE(char_length(raw_value),-1) AS codepoint_count,
  COALESCE(octet_length(raw_value),-1) AS byte_count,
  (raw_value='A') AS equals_a_by_default_collation,
  (raw_value='a') AS equals_a_lowercase
FROM dq_string_cases
ORDER BY case_id;
~~~

In PostgreSQL, string `N02` has length 0 but is **not NULL**; `N01` is NULL (length mapped to -1 for display clarity), and `N10`/`N11` contain invisible code points. `U&'\00E9'` and `U&'e\0301'` create two distinct Unicode sequences (precomposed vs decomposed). Equality results depend on collation; never assume two sequences are byte-equal.

### 6.3. Do Not Confuse Byte Count with Character Count

In UTF-8, `octet_length('Á')` can be larger than `char_length('Á')`. When a rule requires "at most 40 characters," lock down the exact meaning:

- 40 **bytes** in the wire format?
- 40 Unicode **code points**?
- 40 **grapheme clusters** (user-perceived characters)?
- 40 units as defined by the storage engine/driver?

These concepts are not equivalent for emoji, combining characters, or surrogate pairs; migrating `VARCHAR(40)` from one engine to another does not automatically preserve the same business limit.

## 7. Empty Strings, Whitespace, CHAR, and VARCHAR

### 7.1. Engine Comparison Matrix

| Engine | `''` and NULL | Whitespace / Length | Notes |
| --- | --- | --- | --- |
| **PostgreSQL** | Empty string is distinct from NULL on TEXT/VARCHAR. | `btrim` does not automatically remove all Unicode whitespace. | `CHAR(n)` padding differs from TEXT/VARCHAR in certain comparisons; test with fixtures. |
| **MySQL** | Empty string is distinct from NULL. | Has PAD SPACE and NO PAD collations. | Collation/SQL mode/type affect comparisons. |
| **SQL Server** | Empty string is distinct from NULL. | Equality typically treats trailing ASCII spaces as equivalent; `LEN` excludes trailing blanks. | `LIKE` has exceptions; test each pattern/type. |
| **Oracle** | `VARCHAR2 ''` typically becomes NULL. | A single space `' '` remains non-NULL. | `CHAR` blank-padding and mixed VARCHAR2 require testing. |
| **BigQuery** | Empty STRING is distinct from NULL. | `LENGTH` and `BYTE_LENGTH` differ for Unicode. | Does not automatically normalize all strings. |
| **SQLite** | Empty TEXT is distinct from NULL. | Type affinity and collations affect comparisons. | `CHAR(30)` declarations typically do not enforce length like strict RDBMS engines. |

You cannot write `TRIM(col)=''` and treat it as a portable check for all missing types. Classify `NULL`, empty, ASCII blank, Unicode whitespace, and invalid encoding per contract.

### 7.2. Two Layers of Value Evaluation

**Data layer:** classify the input:

~~~text
SQL_NULL
EMPTY_STRING
ASCII_SPACE_ONLY
UNICODE_WHITESPACE_ONLY
NONEMPTY_VALUE
INVALID_ENCODING
TYPE_MISMATCH
~~~

**Business policy layer:** map those classes into `MISSING`, `INVALID`, `ACCEPT`, and rule applicability. If an engine already collapses empty to NULL, provenance must be captured at ingestion if the contract requires distinguishing them.

### 7.3. PostgreSQL: Explicit Presence CASE

~~~sql
SELECT case_id,
  CASE
    WHEN raw_value IS NULL THEN 'SQL_NULL'
    WHEN raw_value = '' THEN 'EMPTY_STRING'
    WHEN btrim(raw_value,' ') = '' THEN 'ASCII_SPACE_ONLY'
    ELSE 'NONEMPTY_VALUE'
  END AS presence_class
FROM dq_string_cases
ORDER BY case_id;
~~~

`N01→SQL_NULL`, `N02→EMPTY_STRING`, `N03→ASCII_SPACE_ONLY`; NBSP `N10` and zero-width space `N11` are not automatically treated as ASCII blanks. `btrim(...,' ')` targets only U+0020.

### 7.4. Oracle: Empty Has Already Been Converted to NULL

~~~sql
-- Oracle Database.
SELECT
  CASE WHEN CAST('' AS VARCHAR2(10)) IS NULL
       THEN 'NULL' ELSE 'NON_NULL' END AS empty_class,
  CASE WHEN CAST(' ' AS VARCHAR2(10)) IS NULL
       THEN 'NULL' ELSE 'NON_NULL' END AS space_class
FROM dual;
~~~

In common Oracle character semantics, `''→NULL` and `' '→NON_NULL`. If a product must distinguish source-absent from empty, store `source_value_kind` at ingest **before** type conversion; do not invent a sentinel that collides with the business domain.

### 7.5. SQL Server: Trailing Spaces and Length

~~~sql
-- SQL Server.
SELECT
  CASE WHEN 'abc' = 'abc ' THEN 1 ELSE 0 END
    AS equals_trailing_space,
  DATALENGTH(CAST('abc ' AS varchar(10)))
    AS stored_bytes,
  LEN(CAST('abc ' AS varchar(10)))
    AS length_without_trailing_spaces;
~~~

In typical configurations, `equals_trailing_space=1`; `DATALENGTH` counts stored bytes of the value, whereas `LEN` strips trailing blanks. Do not use `LEN` to prove there are no trailing spaces. `LIKE` must be checked separately.

### 7.6. MySQL PAD SPACE and NO PAD

~~~sql
-- MySQL 8.0+: verify collation attributes.
SELECT COLLATION_NAME,CHARACTER_SET_NAME,PAD_ATTRIBUTE
FROM information_schema.COLLATIONS
WHERE COLLATION_NAME IN (
  'utf8mb4_0900_ai_ci','utf8mb4_unicode_ci'
);
~~~

Modern `utf8mb4_0900_*` collations are typically NO PAD, while older collations may be PAD SPACE; rely on metadata/version results rather than guessing from the name. Padding attributes affect equality, `UNIQUE`, and `GROUP BY` for `'abc'` and `'abc '`.

~~~sql
-- MySQL, inside a lab schema with a known collation.
SELECT
  @@collation_connection AS connection_collation,
  ('abc' = 'abc ') AS default_equal,
  (BINARY 'abc' = BINARY 'abc ') AS byte_equal;
~~~

Connection collation is not necessarily column collation; literal coercion and collation precedence can alter results. Byte-equality is useful for diagnostics, but is not automatically business canonical equality.

### 7.7. SQLite Collation and Type Affinity

~~~sql
-- SQLite.
SELECT
  ('ABC' = 'abc') AS default_equal,
  ('ABC' COLLATE NOCASE = 'abc') AS ascii_nocase_equal,
  ('abc ' COLLATE RTRIM = 'abc') AS rtrim_equal,
  length('abc ') AS length_with_space;
~~~

SQLite's built-in `NOCASE` primarily supports ASCII; it is not general Unicode case folding. Declaring `VARCHAR(30)` typically does not enforce a 30-character maximum: use `CHECK` constraints or ingest validation.

### 7.8. BigQuery STRING and Bytes

~~~sql
-- BigQuery GoogleSQL.
SELECT
  '' IS NULL AS empty_is_null,
  LENGTH(' ') AS one_space_length,
  BYTE_LENGTH('Á') AS utf8_bytes,
  LENGTH('Á') AS unicode_character_count,
  'ABC' = 'abc' AS default_case_equal;
~~~

BigQuery distinguishes empty `STRING` from `NULL`; `LENGTH(STRING)` and `BYTE_LENGTH` measure different quantities when Unicode is present. Do not treat a bytes-vs-code-points difference as a bug when the contract defines character limits differently.

## 8. Case, Accent, Unicode Normalization, and Collation

### 8.1. Four Levels of Equality to Keep Separate

1. **Byte equality:** identical sequence of bytes.
2. **Unicode code-point equality:** identical sequence of code points; different encodings can still yield identical code points.
3. **Normalized/casefold equality:** applies Unicode/locale rules before comparing; multiple input values may map to one.
4. **Collation equality/order:** the DBMS uses locale, collation, and version to compare/sort.

The character `é` can be encoded as **U+00E9** or **U+0065 U+0301**. Under one collation the two strings may compare equal, while under byte comparison they do not. Turkish `İ` and German `ß` are counterexamples to the assumption that ASCII lowercase handles every case.

### 8.2. PostgreSQL: ILIKE Is Not Portable

~~~sql
-- PostgreSQL.
SELECT
  ('ABC' = 'abc') AS default_equal,
  ('ABC' ILIKE 'abc') AS ilike_match,
  lower('ABC') = lower('abc') AS lowercase_equal;
~~~

`ILIKE` is PostgreSQL-specific syntax. `LOWER` can depend on collation/locale. PostgreSQL supports deterministic and nondeterministic collations, where ICU nondeterministic collations can change equality/unique semantics; record the exact collation provider/version. **Do not** conclude PostgreSQL is always case-sensitive across every deployment.

### 8.3. MySQL: Inspect Column Collations

Common collation suffixes use:

~~~text
_ci = case-insensitive
_cs = case-sensitive
_ai = accent-insensitive
_as = accent-sensitive
_bin = binary-oriented
~~~

However, suffixes are no substitute for testing: replacing `utf8mb4_0900_ai_ci` with a case/accent-sensitive collation can change grouping and unique counts. Check the actual column collation, not just `@@collation_connection`.

~~~sql
-- MySQL 8.0+, choose a collation available in the environment.
SELECT
  (_utf8mb4'ABC' COLLATE utf8mb4_0900_ai_ci =
   _utf8mb4'abc' COLLATE utf8mb4_0900_ai_ci)
     AS case_insensitive_equal;
~~~

For Unicode combining marks and locale-specific special casing, run golden fixtures rather than inferring all outputs from the `_ci` suffix.

### 8.4. SQL Server: Same SQL, Two Collations

~~~sql
-- SQL Server: collation name supported on the target system.
SELECT
  CASE WHEN 'ABC' COLLATE Latin1_General_100_CI_AS
        = 'abc' COLLATE Latin1_General_100_CI_AS
       THEN 1 ELSE 0 END AS ci_equal,
  CASE WHEN 'ABC' COLLATE Latin1_General_100_CS_AS
        = 'abc' COLLATE Latin1_General_100_CS_AS
       THEN 1 ELSE 0 END AS cs_equal;
~~~

Typically `ci_equal=1`, `cs_equal=0`. Systems can have different collations at the database, column, expression, and linked-database levels. When migrating, verify all **join keys, unique indexes, and GROUP BY fields**; do not check only how `ORDER BY` looks.

### 8.5. Oracle: NLS Settings and Declarative Collations

Oracle performs comparisons based on collation/linguistic configuration depending on version, using `NLS_SORT`, `NLS_COMP`, or declarative collations. You cannot assume every Oracle session has identical case/accent behavior.

~~~sql
-- Oracle: retrieve session configuration for test evidence.
SELECT parameter,value
FROM nls_session_parameters
WHERE parameter IN (
  'NLS_COMP','NLS_SORT','NLS_DATE_FORMAT',
  'NLS_TIMESTAMP_FORMAT','NLS_TIMESTAMP_TZ_FORMAT'
)
ORDER BY parameter;
~~~

If the DQ executor lacks permission to inspect settings, obtain them from approved deployment metadata; missing environment details should report `UNKNOWN_ENVIRONMENT/CHECK_ERROR`, not assume verification succeeded.

### 8.6. BigQuery and SQLite Do Not Copy SQL Server Defaults

BigQuery GoogleSQL provides normalization/casefold functions and context-supported collations; default `STRING` is not automatically equivalent to SQL Server `CI_AI`. SQLite built-in `NOCASE` is primarily ASCII. For business identifiers used across engines, it is best to perform **versioned canonicalization** at a controlled boundary, then re-verify database equality on the canonical result.

### 8.7. Canonicalization Is a Potentially Lossy Decision

~~~text
raw identifiers:
  "ABC"
  "abc"
  "ÁBC"
  "A" + U+0301 + "BC"

candidate canonicalizer:
  Unicode NFC + lowercase

risks:
  formerly distinct keys can collide,
  formerly collation-equal keys can diverge,
  uniqueness and reference joins may change.
~~~

Do not blindly apply `LOWER(TRIM(NORMALIZE(x)))` to every identifier: case can carry meaning for external IDs, some email local parts, passwords, and product codes. Obtain owner approval on domain, input type, normalization form, Unicode/collation version, collisions, and rollback.

### 8.8. Unicode Whitespace Spans Multiple Categories

~~~text
U+0020 SPACE
U+0009 TAB
U+000A LF
U+00A0 NBSP
U+2009 THIN SPACE
U+200B ZERO WIDTH SPACE
U+FEFF ZERO WIDTH NO-BREAK SPACE / BOM context
~~~

`TRIM` and `strip` differ across SQL dialects and Java APIs. An invisible character does not necessarily have the Unicode `White_Space` property. When a rule requires "printable characters only," define an explicit Unicode policy rather than checking only `TRIM(x)=''`.

### 8.9. Canonical Collision Audit Before Creating UNIQUE

~~~text
1. Determine exact business identity grain and purpose.
2. Compute candidate canonical key with recorded version.
3. Group canonical keys, count distinct raw representations.
4. Review collisions under protected evidence access.
5. Decide merge/reject/quarantine/tenant scoping with owner.
6. Recheck referential integrity, duplicate business effects.
7. Version index/constraint rollout and rollback.
~~~

Do not put raw PII/customer identifiers onto shared dashboards to debug collation issues; use synthetic canaries and opaque evidence references.

## 9. Temporal Types: Instant Differs from Local Date-Time and Business Date

### 9.1. Non-Interchangeable Kinds of "Time"

| Kind | Meaning | Example |
| --- | --- | --- |
| **Instant** | Unique point on the timeline. | `2026-12-09T02:00:00Z`. |
| **Offset date-time** | Date/time with a specific UTC offset. | `2026-12-09T09:00:00+07:00`. |
| **Zoned date-time** | Local time tied to a timezone region/rules. | `2026-12-09T09:00 Asia/Ho_Chi_Minh`. |
| **Local date-time** | Local wall-clock fields without a timezone. | `2026-12-09 09:00:00`. |
| **Local date** | A calendar date without time of day. | `2026-12-09`. |
| **Business date** | Business day per contract/cutoff. | Settlement day may differ from local event date. |
| **Event time** | Time when the event occurred. | `occurred_at`. |
| **Ingestion time** | Time when the system received it. | `ingested_at`. |
| **Usable-ready time** | When data passes checks and can be served. | `ready_at`. |
A payment system may receive an event at 00:10 on Dec 10 while the business date is still Dec 09. Do not rewrite the filter `business_date=09` to `DATE(ingested_at)=09` just to leverage an index and still call it the same rule.

### 9.2. Temporal Type Matrix by Engine

| Engine | Instant / Offset | Local Date-Time and Date | Risks |
| --- | --- | --- | --- |
| **PostgreSQL** | `timestamptz` is an instant, displayed per session TZ. | `timestamp without time zone`, `date`. | Casting a literal with an offset to `timestamp without TZ` can silently drop the offset. |
| **MySQL** | `TIMESTAMP` converts per session TZ on write/read. | `DATETIME` holds local fields, `DATE` holds a date. | Connection `time_zone` and `TIMESTAMP` range depend on version. |
| **SQL Server** | `datetimeoffset` preserves offset, `AT TIME ZONE`. | `datetime2`, `date`; legacy `datetime` has different precision. | An offset is not a timezone ID; `DATEDIFF` counts boundaries. |
| **Oracle** | `TIMESTAMP WITH TIME ZONE` and `WITH LOCAL TIME ZONE`. | `TIMESTAMP`, `DATE` (Oracle `DATE` includes time of day). | Session TZ and database normalization alter display. |
| **BigQuery** | `TIMESTAMP` is a UTC instant. | `DATETIME` holds local fields, `DATE`. | `DATE(timestamp)` may use the UTC day if no zone is passed. |
| **SQLite** | Commonly uses TEXT ISO, INTEGER epoch, REAL Julian day. | No single fixed storage timestamp equivalent. | Date modifiers, `localtime`, and string formats follow contract. |

The type name **TIMESTAMP** does not guarantee identical semantics across engines. A migration must specify logical type, actual SQL type, precision, offset/zone policy, storage representation, and connection timezone.

### 9.3. Contract for Storing and Checking Time

~~~text
occurred_instant_utc
ingested_instant_utc
business_date
business_timezone_id
calendar_policy_version
input_timezone_provenance
timestamp_precision
source_snapshot_id
~~~

Retain the raw representation/provenance in protected evidence per retention policy. If a source sends only local time without a timezone or offset, it is **AMBIGUOUS_TIME** until resolved by policy; do not assume UTC.

## 10. Half-Open Time Intervals and DST

### 10.1. Do Not Use BETWEEN with End-of-Day 23:59:59

~~~sql
-- PostgreSQL, illustrating the flawed condition when fractional seconds exist.
SELECT COUNT(*)
FROM events
WHERE occurred_at BETWEEN
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND TIMESTAMPTZ '2026-12-09 23:59:59+07';
~~~

An event at `23:59:59.500` still belongs to Dec 09 but is excluded. Use a half-open interval:

~~~sql
-- PostgreSQL, example day in Asia/Ho_Chi_Minh.
SELECT COUNT(*)
FROM events
WHERE occurred_at >=
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND occurred_at <
      TIMESTAMPTZ '2026-12-10 00:00:00+07';
~~~

The interval `[start,nextStart)` covers all fractional instants within the day and does not overlap the next day. In time zones with DST, **do not** blindly add 24 hours to a UTC instant to find the local next-day boundary.

### 10.2. A Local Day Is Not Always 24 Hours

Example in timezone `America/New_York` for 2026:

**DST starts 2026-03-08: the local day is 23 hours long.**

~~~text
2026-03-08 00:00:00 -05:00
    = 2026-03-08 05:00:00Z
2026-03-09 00:00:00 -04:00
    = 2026-03-09 04:00:00Z
elapsed = 23 hours
~~~

**DST ends 2026-11-01: the local day is 25 hours long.**

~~~text
2026-11-01 00:00:00 -04:00
    = 2026-11-01 04:00:00Z
2026-11-02 00:00:00 -05:00
    = 2026-11-02 05:00:00Z
elapsed = 25 hours
~~~

These timestamps reflect example timezone rules; tzdb/OS rules may update. Record the exact timezone rules version when testing, especially for historical deadlines.

### 10.3. Nonexistent or Repeated Local Times

In `America/New_York`:

- `2026-03-08 02:30` is a **nonexistent local time** because the clock jumps from 02:00 to 03:00.
- `2026-11-01 01:30` is an **ambiguous local time**, occurring twice with different offsets.

If a source sends local time without an offset, a `CAST` to timestamp cannot determine a unique instant on its own. Business policy must decide whether to reject/quarantine, require an explicit offset, or apply an evidence-backed selection rule; do not rely on the engine/driver's default timezone resolution.

### 10.4. Calendar Deadlines Differ from Elapsed Lag

Two distinct rules:

- "Usable before 08:00 on the next business day": based on calendar + timezone.
- "Ingested at most 10 minutes after the event instant": based on actual elapsed seconds.

On a DST transition day, "same time tomorrow" differs from "after 24 actual hours." `DATEDIFF(day,...)`, `DATE_ADD(INTERVAL 1 DAY)`, and `+INTERVAL '24 hours'` can yield different semantics across engines/types. Document whether a rule is **calendar-based** or **elapsed-based** before comparing SQL.

### 10.5. Metadata Required for Temporal Check Results

~~~text
engine/version
session_timezone / server_timezone where applicable
time zone ID (IANA or Windows)
tzdb/OS rules version
input SQL type / precision
local date and calculated UTC bounds
expected included/excluded instant keys
source/reference snapshot IDs
outcome/measurement state
~~~

If two environments disagree on timezone rules, differing outputs may be an expected semantic difference or a configuration regression; classify using evidence rather than automatically treating it as a data failure.

## 11. PostgreSQL: Timestamp Without Time Zone vs. timestamptz

### 11.1. Same Literal, Two Logical Types

~~~sql
-- PostgreSQL. Without an offset in the input, the semantics
-- of timestamp without time zone are purely local fields.
SELECT
  TIMESTAMP '2026-12-09 09:00:00'
      AS local_fields,
  TIMESTAMPTZ '2026-12-09 09:00:00+07'
      AS instant_with_explicit_offset;
~~~

`TIMESTAMP WITHOUT TIME ZONE` stores no offset or timezone, whereas `TIMESTAMPTZ` represents an instant. When rendering `timestamptz`, PostgreSQL uses the session `TimeZone` to display local fields, **without changing the stored instant**.

### 11.2. Testing Instant-to-Local-Date Conversion

~~~sql
-- PostgreSQL: result does not depend on session
-- when using an explicit IANA zone in the expression.
SELECT
  TIMESTAMPTZ '2026-12-09 23:30:00+00'
      AS event_instant,
  (TIMESTAMPTZ '2026-12-09 23:30:00+00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh')
      AS local_datetime,
  (TIMESTAMPTZ '2026-12-09 23:30:00+00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
      AS local_date;
~~~

Expected `local_date=2026-12-10`: 23:30 UTC +07 = 06:30 the next day. If `occurred_at::date` runs under a UTC session, the result is Dec 09; under a +07 session it can be Dec 10. **The business calendar must be explicit.**

### 11.3. Two Directions of AT TIME ZONE Are Asymmetric in Input/Output Type

~~~sql
-- PostgreSQL:
-- timestamp without TZ AT TIME ZONE zone -> timestamptz instant
SELECT
  TIMESTAMP '2026-12-09 09:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
      AS local_interpreted_as_instant;

-- timestamptz AT TIME ZONE zone -> timestamp without TZ
SELECT
  TIMESTAMPTZ '2026-12-09 02:00:00+00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
      AS instant_rendered_as_local;
~~~

Both queries can represent the same event yet have **different return types**; if Java/JDBC mistakenly reads a `LocalDateTime` when expecting an `Instant`, it can introduce a 7-hour offset error.

### 11.4. Testing Current Session Timezone

~~~sql
SHOW TIME ZONE;

-- Run in an isolated test session; do not change the TZ
-- of a production connection pool for debugging.
SET TIME ZONE 'UTC';
SELECT TIMESTAMPTZ '2026-12-09 02:00:00+00';

SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT TIMESTAMPTZ '2026-12-09 02:00:00+00';
~~~

The displayed time changes; the instant does not. When using a connection pool, never leave session timezone modifications unreset between jobs.

### 11.5. PostgreSQL: Checking Local Day via Half-Open Instants

~~~sql
-- Find all occurred_at values on local day Dec 09 in HCM.
-- AT TIME ZONE expressions on local midnight
-- produce exact UTC instants according to zone rules.
SELECT *
FROM dq_events_with_timestamptz
WHERE occurred_at >= (
    TIMESTAMP '2026-12-09 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh')
  AND occurred_at < (
    TIMESTAMP '2026-12-10 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh');
~~~

This is an example query pattern on a **hypothetical table** `dq_events_with_timestamptz`, not a created fixture table. If the data or partition key uses a `business_date` from a settlement calendar that differs from the local timestamp, do not add `business_date=09` without proving equivalence.

## 12. MySQL: TIMESTAMP Differs from DATETIME by Session Timezone

### 12.1. Controlled Session Timezone Lab

~~~sql
-- MySQL 8.0+ in an isolated lab connection.
CREATE TEMPORARY TABLE mysql_time_demo (
  id INT PRIMARY KEY,
  instant_ts TIMESTAMP NULL,
  local_dt DATETIME NULL
);

SET time_zone = '+07:00';
INSERT INTO mysql_time_demo VALUES
  (1,'2026-12-09 09:00:00','2026-12-09 09:00:00');

SET time_zone = '+00:00';
SELECT id,instant_ts,local_dt
FROM mysql_time_demo;
~~~

Under these conditions: `instant_ts` can display `02:00:00` under a UTC session, while `local_dt` remains `09:00:00`. `DATETIME` stores wall-clock fields with no offset; `TIMESTAMP` stores/converts instants relative to session timezone. Do not indiscriminately use `CAST(DATETIME AS TIMESTAMP)` to "fix" an instant.

### 12.2. Session Timezone, Named Zones, and Environment

~~~sql
-- MySQL: record settings in test evidence.
SELECT
  @@session.time_zone AS session_time_zone,
  @@global.time_zone AS global_time_zone,
  @@system_time_zone AS system_time_zone,
  @@sql_mode AS sql_mode;
~~~

Named timezone support depends on loaded timezone tables/installation. A session `'+07:00'` has a fixed offset and does not reflect DST in regions such as New York; named zones require populated/updated timezone rules. Do not conclude MySQL handles DST properly from a fixed-offset test alone.

### 12.3. DATE and Zero Dates

MySQL historically allowed or adjusted handling of zero dates such as `'0000-00-00'` depending on version, SQL mode, and strictness; modern applications should classify them as **INVALID_DATE** if they appear in a source and never treat them as NULL or a real date. Some environments error immediately on insert/cast; preserve a typed `PARSE_ERROR` without collapsing it into 0 records.

### 12.4. Do Not Mix DATETIME and UTC Instants in Comparisons

If `occurred_at_local` is `DATETIME` and `ingested_at` is `TIMESTAMP`, direct subtraction without a source timezone contract can be off by hours. Convert local time to an instant at a trusted ingestion boundary with a timezone ID and DST policy; then measure elapsed lag between the two instants. Do not use the current session timezone as an implicit default for multi-country historical data.

## 13. SQL Server: datetime2, datetimeoffset, and DATEDIFF

### 13.1. Offset-Aware Values

~~~sql
-- SQL Server 2019+.
SELECT
  CAST('2026-12-09T09:00:00+07:00'
       AS datetimeoffset(6)) AS event_with_offset,
  SWITCHOFFSET(
    CAST('2026-12-09T09:00:00+07:00'
         AS datetimeoffset(6)),
    '+00:00') AS same_instant_utc;
~~~

Expected: the instant is represented as `2026-12-09T02:00:00+00:00` after `SWITCHOFFSET`. A corresponding `datetime2` of `09:00:00` holds only local fields and has no knowledge of +07. `datetimeoffset` preserves the offset, **not the original IANA/Windows timezone region** for future DST decisions.

### 13.2. AT TIME ZONE and Windows Timezone IDs

~~~sql
-- SQL Server, local naive timestamp + Windows time zone.
SELECT
  CAST('2026-12-09T09:00:00' AS datetime2(6))
    AT TIME ZONE 'SE Asia Standard Time'
      AS interpreted_offset_datetime;
~~~

Windows timezone IDs are not identical to IANA `Asia/Ho_Chi_Minh` in naming and occasionally in mapping/rules; test platform/OS timezone updates. For ambiguous/nonexistent local times, SQL Server has its own resolution behavior; ambiguous source data should be handled by business policy first rather than treating default resolution as proof of event-time validity.

### 13.3. DATEDIFF Counts Boundaries, Not Exact Elapsed Duration

~~~sql
-- SQL Server: two instants 0.2 seconds apart
-- that can cross a second boundary.
SELECT
  DATEDIFF(
    second,
    CAST('2026-12-09T09:00:00.900' AS datetime2(3)),
    CAST('2026-12-09T09:00:01.100' AS datetime2(3))
  ) AS second_boundaries;
~~~

Expected `1` under boundary-count semantics, even though actual elapsed time is only `0.2 seconds`. For DQ timeliness thresholds in milliseconds, perform calculations on instants with appropriate precision and do not assume `DATEDIFF(second)` yields true elapsed seconds with fractional precision. `DATEDIFF_BIG` widens the integer range, not boundary semantics.

### 13.4. DATE vs. datetime2

SQL Server `date` is a calendar date; `datetime2` stores time fields with fractional precision; legacy `datetime` has rounding behavior. If a source uses `datetime` and migrates to `datetime2`, records near end-of-day cutoffs may land in different buckets than in the legacy pipeline—verify boundary fixtures and business-date derivation.

## 14. Oracle: DATE Has Time; Timestamp Variants Differ

### 14.1. Oracle DATE Is Not Like Date-Only DATE in Other Engines

Oracle `DATE` stores **year/month/day/hour/minute/second** components. Therefore:

~~~sql
-- Oracle Database.
SELECT
  TO_CHAR(
    TO_DATE('2026-12-09 09:30:45',
            'YYYY-MM-DD HH24:MI:SS'),
    'YYYY-MM-DD HH24:MI:SS'
  ) AS oracle_date_with_time,
  TO_CHAR(DATE '2026-12-09',
          'YYYY-MM-DD HH24:MI:SS')
    AS date_literal_midnight
FROM dual;
~~~

Expected: the first value retains `09:30:45` and the `DATE` literal has `00:00:00`. Migrating Oracle `DATE` to PostgreSQL `DATE` can **lose the time-of-day** if the wrong target logical type is chosen.

### 14.2. TIMESTAMP WITH TIME ZONE

~~~sql
-- Oracle Database.
SELECT
  FROM_TZ(
    TIMESTAMP '2026-12-09 09:00:00',
    '+07:00'
  ) AS event_with_offset,
  FROM_TZ(
    TIMESTAMP '2026-12-09 09:00:00',
    '+07:00'
  ) AT TIME ZONE 'UTC' AS event_as_utc
FROM dual;
~~~

Both representations denote the same instant, but carry different display offsets. `TIMESTAMP WITH LOCAL TIME ZONE` normalizes and displays according to session timezone; it does not preserve the original source timezone region as raw input evidence. Record the raw source offset/zone before converting so reconciliation remains possible.

### 14.3. TRUNC(date) Can Obscure Time-of-Day Scope

~~~sql
-- Oracle: convenient for grouping by day.
SELECT TRUNC(
  TO_DATE('2026-12-09 23:59:59',
          'YYYY-MM-DD HH24:MI:SS')
) AS day_bucket
FROM dual;
~~~

However, `WHERE TRUNC(occurred_at)=DATE '2026-12-09'` applies a function to the column and may prevent using an ordinary index on the timestamp/date column unless a function-based index or optimizer rewrite exists. Write half-open filters on the **same logical time contract** when appropriate:

~~~sql
-- Oracle: good for DATE holding local date-time fields.
SELECT *
FROM oracle_local_events
WHERE local_occurred_at >= DATE '2026-12-09'
  AND local_occurred_at < DATE '2026-12-10';
~~~

This is a query pattern on a hypothetical table. **Do not** directly compare local date-times from multiple time zones as UTC instants; local time semantics require the source timezone first.

### 14.4. FORMAT Is Not Data Semantics

`NLS_DATE_FORMAT` and `NLS_TIMESTAMP_FORMAT` control display and implicit parsing; they do not turn Oracle `DATE` into a date-only type. Use typed bind parameters and explicit format masks, and avoid implicit string-to-date conversions in joins and filters.

## 15. BigQuery GoogleSQL: TIMESTAMP Is Instant, DATETIME Is Local

### 15.1. Same Local Time, Explicit Timezone Produces Instant

~~~sql
-- BigQuery GoogleSQL.
SELECT
  DATETIME '2026-12-09 09:00:00' AS local_fields,
  TIMESTAMP(
    DATETIME '2026-12-09 09:00:00',
    'Asia/Ho_Chi_Minh'
  ) AS event_instant_utc,
  DATE(
    TIMESTAMP '2026-12-09 23:30:00+00',
    'Asia/Ho_Chi_Minh'
  ) AS hcm_local_date;
~~~

Expected `event_instant_utc=2026-12-09 02:00:00 UTC` and `hcm_local_date=2026-12-10`. Calling `DATE(timestamp)` without specifying a zone uses UTC, which can differ from the intended business calendar.

### 15.2. Half-Open Filter with Local Date Boundaries

~~~sql
-- BigQuery GoogleSQL, hypothetical table project.dataset.events.
SELECT COUNT(*) AS local_day_events
FROM `project.dataset.events`
WHERE occurred_at >= TIMESTAMP(
    DATETIME '2026-12-09 00:00:00',
    'Asia/Ho_Chi_Minh')
  AND occurred_at < TIMESTAMP(
    DATETIME '2026-12-10 00:00:00',
    'Asia/Ho_Chi_Minh');
~~~

Note for production: BigQuery table names in SQL need proper identifier quoting and dataset permissions; **never** interpolate user-supplied table or project names as arbitrary SQL strings. If `occurred_at` uses a partitioned `TIMESTAMP`, an explicit time-range filter supports partition pruning and reduces bytes scanned, though business correctness must always be verified alongside expected source scopes.

### 15.3. SAFE_CAST Is Not PASS

~~~sql
-- BigQuery GoogleSQL.
WITH raw AS (
  SELECT '2026-12-09' AS date_text UNION ALL
  SELECT 'not-a-date' AS date_text UNION ALL
  SELECT CAST(NULL AS STRING) AS date_text
)
SELECT date_text,
       SAFE_CAST(date_text AS DATE) AS parsed_date,
       CASE
         WHEN date_text IS NULL THEN 'MISSING'
         WHEN SAFE_CAST(date_text AS DATE) IS NULL
           THEN 'INVALID_DATE_TEXT'
         ELSE 'VALID'
       END AS date_rule
FROM raw;
~~~

Expected: 1 VALID, 1 INVALID_DATE_TEXT, and 1 MISSING. Using only `WHERE SAFE_CAST(date_text AS DATE) IS NOT NULL` followed by `COUNT(*)` causes parse errors and NULLs to **disappear from the denominator**. Safe parsing keeps the query running and classifies failures; it does not prove valid formatting on its own.

### 15.4. TIMESTAMP_DIFF and Precision

`TIMESTAMP_DIFF(end,start,SECOND)` returns an integer number of units according to the function's rules, which cannot substitute for a subsecond elapsed threshold. For a 500ms deadline, use `MICROSECOND` appropriate to the range/precision and check overflow/rounding rather than getting integer `0` seconds and concluding there was no delay.

### 15.5. Clustering/Partitioning Affects Cost, Not Meaning

A BigQuery query made faster/cheaper by partition pruning or cluster pruning must still produce the exact same eligible keyset and findings. If adding an ingestion-date filter to an event-time/business-date rule drops late arrivals, that is a **semantic bug** even if bytes scanned drop by 99%.

## 16. SQLite: Explicitly Define Time Storage Representation

### 16.1. Three Ways to Represent Date and Time

SQLite typically stores time as:

~~~text
TEXT    "2026-12-09T02:00:00Z"
INTEGER 1796781600  (Unix seconds, example only)
REAL    Julian day number
~~~

The number `1796781600` above is purely illustrative of the `INTEGER` style; when performing checks, **do not trust hand-typed epoch numbers**—compute from a canonical instant and verify. SQLite has no timezone-aware `DATETIME` storage class like PostgreSQL `timestamptz`; you need a schema contract specifying ISO format, UTC offset, precision, and unit.

### 16.2. Datetime Functions and Offsets

~~~sql
-- SQLite: input has +07 offset; output is typically normalized to UTC.
SELECT
  datetime('2026-12-09 09:00:00+07:00')
      AS converted_utc,
  strftime('%s','2026-12-09 09:00:00+07:00')
      AS unix_epoch_seconds,
  date('2026-12-09T23:30:00Z')
      AS utc_calendar_date;
~~~

Expected `converted_utc='2026-12-09 02:00:00'`. However, `TEXT` function outputs do not carry timezone region/provenance on their own. For multi-region local-day reporting, it is recommended that the application pin a `ZoneId`, compute half-open UTC bounds, and bind them as instants per the storage policy rather than relying on the host's `localtime` modifier.

### 16.3. Lexicographic ISO String Sorting Is Valid Only When Canonical

ISO-8601 timestamps sharing the same UTC timezone, fixed precision, and fixed width sort lexicographically in chronological order. However:

~~~text
"2026-12-09 09:00:00+07:00"
"2026-12-09 02:00:00Z"
~~~

represent the same instant with different text, so string sorting can break chronological order. When mixed formats/offsets exist, you must parse and normalize to the same instant/epoch unit **per contract** before comparing; log invalid parses as findings rather than ignoring them.

### 16.4. Unix Seconds, Milliseconds, and Microseconds

An `INTEGER` value may be Unix **seconds**, **milliseconds**, or **microseconds**; the same numeric value with the wrong unit skews data timeliness by three or six orders of magnitude. Each field requires an `epoch_unit` in the schema/contract; before migrating, verify plausible ranges and cross-check raw ISO timestamps. Do not use "number of digits" as a formal rule when historical or future dates exist.

## 17. Timezone Discrepancies Can Skew All Six DQ Dimensions

| DQ Dimension | What Can Skew Due to Time Semantics | Correct Verification |
| --- | --- | --- |
| **Completeness** | A local-day filter drops records near midnight. | Authoritative day-specific expected IDs and half-open instant bounds. |
| **Validity** | Invalid local gap/ambiguous wall-clock times are silently coerced to instants. | Parse/type + timezone consistency + explicit resolution policy. |
| **Accuracy** | Comparing `settlement_amount` on the wrong business date or FX as-of time. | Same business calendar, currency, and reference as-of snapshot. |
| **Consistency** | A child event at 23:30 UTC joins the wrong local-date SCD parent. | Temporal referential join using the same zone/instant contract. |
| **Uniqueness** | One operation splits across two partitions during a TZ migration. | Stable business key and cross-partition deduplication per contract. |
| **Timeliness** | `DATE_DIFF`/`DATEDIFF` uses calendar boundaries instead of elapsed seconds. | Instant-based lag and separate calendar-based deadline checks. |

A SQL migration is considered successful only when **source keysets, applicability, discrepancies, and deadlines** are preserved accurately—not merely when data "converts without syntax errors."

## 18. A DATA_QUALITY Fixture for Key-by-Key Reconciliation

### 18.1. Expected Source Snapshot and Golden Labels

Suppose the expected source manifest confirms **9 logical IDs** for source snapshot `S1` and policy `DQ-STRING-TIME-v3`:

| ID | Raw Identifier | Raw Local Date-Time | Intended Finding |
| --- | --- | --- | --- |
| K01 | SQL NULL | `2026-12-09 09:00:00` | MISSING_IDENTIFIER. |
| K02 | `''` | `2026-12-09 09:00:00` | MISSING_IDENTIFIER per policy. |
| K03 | `' '` | `2026-12-09 09:00:00` | MISSING_IDENTIFIER per policy. |
| K04 | `ABC` | `2026-12-09 09:00:00` | Present. |
| K05 | `abc` | `2026-12-09 09:00:00` | Collision with K04 if case-insensitive. |
| K06 | `ÁBC` | `2026-12-09 09:00:00` | Distinct/collision per policy. |
| K07 | `'NULL'` literal | `2026-12-09 09:00:00` | Present; not SQL NULL. |
| K08 | NBSP U+00A0 | `2026-12-09 09:00:00` | INVALID_UNICODE_WHITESPACE. |
| K09 | `XYZ` | `2026-03-08 02:30:00`, New York | NONEXISTENT_LOCAL_TIME. |

**K02 in Oracle:** if the empty string becomes NULL when stored in `VARCHAR2`, `source_value_kind=EMPTY_STRING` provenance must be retained from ingest to distinguish K01/K02. You cannot trace empty-string history from a column that has already collapsed it.

### 18.2. Reproducible PostgreSQL Fixture

~~~sql
CREATE TEMP TABLE dq_crossdb_raw (
  logical_id TEXT PRIMARY KEY,
  identifier_value TEXT,
  source_kind TEXT NOT NULL,
  local_time_text TEXT NOT NULL,
  event_zone_id TEXT NOT NULL
);

INSERT INTO dq_crossdb_raw VALUES
 ('K01',NULL,'SQL_NULL',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K02','','EMPTY_STRING',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K03',' ','ASCII_SPACE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K04','ABC','VALUE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K05','abc','VALUE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K06','ÁBC','VALUE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K07','NULL','VALUE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K08',U&'\00A0','UNICODE_SPACE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K09','XYZ','VALUE',
  '2026-03-08 02:30:00','America/New_York');
~~~

`source_kind` is fixture provenance; production must verify source authenticity. This dataset preserves input intent even when a target engine stores empty strings differently.

### 18.3. Presence Rule Whose Outcome Is Independent of SQL Default Collation

~~~sql
-- PostgreSQL, applying the same policy to 9 eligible IDs.
SELECT logical_id,
  CASE
    WHEN source_kind='SQL_NULL' OR identifier_value IS NULL
      THEN 'MISSING_SQL_NULL'
    WHEN source_kind='EMPTY_STRING' OR identifier_value=''
      THEN 'MISSING_EMPTY_STRING'
    WHEN source_kind='ASCII_SPACE'
         OR btrim(identifier_value,' ')=''
      THEN 'MISSING_ASCII_SPACE'
    WHEN source_kind='UNICODE_SPACE'
      THEN 'INVALID_UNICODE_WHITESPACE'
    ELSE 'PRESENT_FOR_NEXT_RULE'
  END AS presence_result
FROM dq_crossdb_raw
ORDER BY logical_id;
~~~

Expected: **3 missing IDs K01–K03**, **1 invalid whitespace K08**, **5 present K04–K07,K09**. Among the 5 present, K04/K05 may canonical-collide and K09 has an invalid local time. Do not treat `PRESENT` as PASS for overall validity/accuracy.

### 18.4. Metrics with Full Denominator Separation

~~~sql
WITH classified AS (
  SELECT logical_id,
    CASE
      WHEN source_kind IN (
        'SQL_NULL','EMPTY_STRING','ASCII_SPACE'
      ) THEN 'MISSING'
      WHEN source_kind='UNICODE_SPACE' THEN 'INVALID'
      ELSE 'PRESENT'
    END AS presence_class
  FROM dq_crossdb_raw
)
SELECT COUNT(*) AS eligible_ids,
       COUNT(*) FILTER (WHERE presence_class='MISSING')
         AS missing_ids,
       COUNT(*) FILTER (WHERE presence_class='INVALID')
         AS invalid_ids,
       COUNT(*) FILTER (WHERE presence_class='PRESENT')
         AS present_ids
FROM classified;
~~~

Expected `9/3/1/5`. `COUNT(identifier_value)` does not have the same meaning as a contract-driven presence count, especially when target import has changed empty-string representation. If target import drops K02 or inserts a duplicate ID, expected-keyset/multiplicity checks must FAIL.

## 19. Impact on Each Dimension of DATA_QUALITY

### 19.1. Completeness

Using only `IS NULL`:

- PostgreSQL, MySQL, BigQuery, and SQLite may classify only K01 as NULL.
- Oracle may make both K01 and K02 NULL after storing into `VARCHAR2`.
- Per policy, blank K03 is also missing regardless of engine.

The correct contracted measurement is **3 missing / 9 eligible IDs**, not picking whichever engine yields a higher `COUNT(identifier)` and concluding the data is "more complete." Missing expected records absent from the actual table must rely on an **independent source registry/keyset**.

### 19.2. Validity

A regex checker or safe cast that filters only successful rows makes invalid dates disappear. Classify:

~~~text
input SQL NULL        -> MISSING
empty date_text       -> MISSING or INVALID per contract
date_text 2026-02-30 -> INVALID_DATE (calendar impossible)
local DST gap         -> INVALID_LOCAL_TIME
parse library crashed -> CHECK_ERROR / UNKNOWN
~~~

`2026-02-30` matches `YYYY-MM-DD` yet is a nonexistent calendar date. Parse calendar values with validation; regular expressions alone cannot prove a date exists.

### 19.3. Accuracy

Two amount fields that are both NULL may be null-safe equal, yet if amount is mandatory, **completeness FAILs**; accuracy does not automatically PASS:

~~~text
source_amount=NULL
ledger_amount=NULL
null_safe_equal=TRUE
completeness=FAIL
accuracy=NOT_EVALUABLE or FAIL by policy
~~~

When comparing amounts, currency, units, effective reference time, and snapshots must align. Differing session time zones must not change the source/reference as-of business date.

### 19.4. Consistency

A nullable foreign key must separate:

~~~text
INVALID_NULL_REFERENCE_KEY
MISSING_PARENT_AFTER_FINALITY
REFERENCE_PENDING
AMBIGUOUS_PARENT_MULTI_MATCH
~~~

Do not place a parent filter incorrectly in the outer `WHERE` of a `LEFT JOIN`, which drops missing records. If child and parent use different collations/canonicalizers, joins can create false orphans or false matches; use the same contract and inspect evidence.

### 19.5. Uniqueness

A `UNIQUE` constraint may allow multiple NULLs (PostgreSQL/MySQL/SQLite) or only one NULL (SQL Server single nullable unique key), while collation may merge `ABC/abc`. DQ uniqueness must check **business identity + tenant/source/revision policy**, not merely count database constraint violations. Duplicate receipts alone do not automatically imply a double business side effect.

### 19.6. Timeliness

If an event's local time falls in a DST gap/overlap or lacks a timezone, the instant is unresolved:

~~~text
event_instant = UNKNOWN / AMBIGUOUS
ingested_instant = known UTC instant
elapsed_lag = UNKNOWN until event time is resolved
~~~

Do not subtract two local date-time fields and report timeliness PASS. For calendar deadlines, convert the business local deadline to an instant according to zone/rules and compare with the usable-ready instant; preserve both the historical deadline and current result.

### 19.7. Critical Regressions Cannot Be Offset by Weighted Scores

A migration that matches 99.9% of legacy records yet merges one account/customer ID or drops one expected event can cause severe consequences. Critical key collisions, missing sources, wrong timestamp cutoffs, and mandatory checker gaps are **hard gates**; they cannot be offset by an aggregate DQ score.

## 20. Query Patterns for Portability and Exact Reconciliation

### 20.1. Two-Way Keyset Comparison

~~~text
source key = tenant/source/business_date/logical_id
target key = tenant/source/business_date/logical_id

compare:
  source_minus_target
  target_minus_source
  multiplicity per full business key
  null/blank/invalid keys
  canonicalization collisions
  per-rule outcomes and reason codes
  source/reference snapshot IDs
~~~

Two tables with identical `COUNT` can have one missing key and one extra key canceling each other out. Set operators vary by dialect/version (`EXCEPT`, `MINUS`, `EXCEPT ALL`); **do not** assume every engine supports identical syntax or identical NULL/collation behavior.

### 20.2. PostgreSQL: Two-Way EXCEPT

~~~sql
WITH old_keys(id) AS (
  VALUES ('K01'),('K02'),('K03')
),
new_keys(id) AS (
  VALUES ('K01'),('K03'),('K99')
),
missing AS (
  SELECT id FROM old_keys
  EXCEPT SELECT id FROM new_keys
),
extra AS (
  SELECT id FROM new_keys
  EXCEPT SELECT id FROM old_keys
)
SELECT 'MISSING' AS finding,id FROM missing
UNION ALL
SELECT 'EXTRA',id FROM extra
ORDER BY finding,id;
~~~

Expected `MISSING K02` and `EXTRA K99` even though both sides have 3 records. Set-based `EXCEPT` does not preserve duplicate-key multiplicity; check `COUNT(*) GROUP BY full key` or `EXCEPT ALL` in engines that support it when needed.

### 20.3. NOT EXISTS Is Usually Safer Than NOT IN

~~~sql
-- Conceptual query pattern; :tenant/:day are illustrative bind
-- placeholders, not universal syntax across every driver.
SELECT e.logical_id
FROM expected_keys AS e
WHERE e.tenant_id=:tenant
  AND e.business_date=:day
  AND NOT EXISTS (
    SELECT 1 FROM observed_keys AS o
    WHERE o.tenant_id=e.tenant_id
      AND o.source_system=e.source_system
      AND o.business_date=e.business_date
      AND o.logical_id=e.logical_id
  );
~~~

JDBC typically uses `?` placeholders, BigQuery uses named parameters, and SQL Server tooling uses other forms. Bind types properly and verify the expected source. Null business keys must be classified separately before equality checks; do not use a null-safe JOIN to match two invalid missing keys.

### 20.4. The Denominator Must Be the Business Population, Not a SQL Convenience

\[
\text{missing rate}=
\frac{\text{distinct eligible business IDs marked missing}}
     {\text{distinct eligible business IDs}}.
\]

A pipeline taking its denominator from `COUNT(non_null_column)` on the target can shift merely because Oracle handles empty strings differently from PostgreSQL. Expected eligible business IDs must be determined from an independent contract/source snapshot, then checked for key-by-key coverage.

### 20.5. Null-Safe Compare on a JOIN Is Not Automatically a Solution

Replacing `child.key=parent.key` with a null-safe comparison allows **two NULL keys to join with each other**, creating a false parent. For foreign-key DQ, NULL keys must first be classified as invalid or not-applicable per policy; null-safe comparisons are generally suited to **value reconciliation** when the rule explicitly specifies NULL-pair semantics. Join-key equality, missing fields, and missing parents are three separate questions.

## 21. Java 17+: Classifying Null and Unicode by Contract

### 21.1. A SQL Dialect Adapter Does Not Replace the Business Contract

Some teams try to solve this problem by swapping `LOWER` for `ILIKE`, `NVL` for `COALESCE`, or `timestamp` for `datetime`. Those renames are **not enough**: data already altered by target casts, collation, or time zone before the query runs can still cause discrepancies. Java can serve as a shared **trusted canonicalization/classification boundary**, provided policy/version is defined and Java runtime Unicode/tzdb consistency across environments is verified.

### 21.2. Java Presence Classification Without Conflating All Whitespace

~~~java
import java.util.Objects;

public final class DqPresenceRules {
    private DqPresenceRules() {}

    public enum ValueKind {
        SQL_NULL,
        EMPTY_STRING,
        ASCII_SPACES_ONLY,
        UNICODE_SPACE_ONLY,
        NONEMPTY_VALUE
    }

    public static ValueKind classify(String value) {
        if (value == null) {
            return ValueKind.SQL_NULL;
        }
        if (value.isEmpty()) {
            return ValueKind.EMPTY_STRING;
        }
        if (value.codePoints().allMatch(cp -> cp == 0x20)) {
            return ValueKind.ASCII_SPACES_ONLY;
        }
        if (value.codePoints().allMatch(cp ->
                Character.isWhitespace(cp)
                || Character.isSpaceChar(cp))) {
            return ValueKind.UNICODE_SPACE_ONLY;
        }
        return ValueKind.NONEMPTY_VALUE;
    }

    public static boolean isMissingByPolicy(ValueKind kind) {
        Objects.requireNonNull(kind);
        return switch (kind) {
            case SQL_NULL, EMPTY_STRING, ASCII_SPACES_ONLY
                -> true;
            case UNICODE_SPACE_ONLY, NONEMPTY_VALUE
                -> false;
        };
    }
}
~~~

The goal is **having explicit classification categories**, not claiming `Character.isWhitespace` covers every invisible code point. `U+00A0` belongs to `isSpaceChar`, whereas `U+200B` typically belongs to neither; if business policy requires rejecting `U+200B`, add a dedicated forbidden-code-points rule. Java `String.isBlank()` is not a complete Unicode policy on its own.

### 21.3. If Oracle Converted Empty to NULL, Java Cannot Recover It Alone

`rs.getString()` over JDBC from an Oracle character column containing NULL cannot tell whether the original input was `''` or SQL NULL once the engine collapsed it. To preserve provenance:

~~~text
ingestion payload.kind = SQL_NULL / EMPTY / VALUE
trusted importer classifies before database coercion
database stores kind in separate protected metadata column
DQ engine uses kind + value according to policy version
~~~

If metadata is absent, flag `UNKNOWN_SOURCE_REPRESENTATION` or `NOT_RECONSTRUCTABLE` per policy; do not guess empty from NULL using an unverified heuristic.

### 21.4. NFC Normalization and Lowercase Have Limits

~~~java
import java.text.Normalizer;
import java.util.Locale;

public final class DqCanonicalizer {
    private DqCanonicalizer() {}

    public static String nfcAndLowerForApprovedDomain(
            String raw) {
        if (raw == null) {
            return null;
        }
        return Normalizer.normalize(
            raw, Normalizer.Form.NFC
        ).toLowerCase(Locale.ROOT);
    }
}
~~~

For example, **do not** automatically apply this to email, account, or customer IDs. `toLowerCase(Locale.ROOT)` does not perform **full Unicode case folding** (such as `ß` specifics and locale-sensitive mappings), and normalization does not strip accents. If a contract requires full Unicode case folding or locale-specific collation, use an approved library/standard with golden cases. Store raw, canonical value, algorithm/version, provenance, and collision decisions separately where permitted.

### 21.5. Objects.equals on NULL Does Not Mean Data PASS

~~~java
import java.util.Objects;

public final class DqNullableComparison {
    private DqNullableComparison() {}

    public enum FieldResult {
        MISSING_REQUIRED,
        EQUAL,
        DIFFERENT
    }

    public static FieldResult compareRequired(
            String source, String reference) {
        if (source == null || reference == null) {
            return FieldResult.MISSING_REQUIRED;
        }
        return Objects.equals(source, reference)
            ? FieldResult.EQUAL
            : FieldResult.DIFFERENT;
    }
}
~~~

If both are NULL, `Objects.equals(null,null)` is TRUE, yet a **business-required field** is still `MISSING_REQUIRED`; therefore the code checks presence before equality. For optional fields, both being NULL may be `NOT_APPLICABLE` and excluded from the denominator, depending on the rule.

### 21.6. Preserve Typed Values When Recording DQ Metrics

~~~text
record:
  rule_id
  rule_version
  dimension
  eligible_key_count
  measured_key_count
  invalid_key_count
  null_key_count
  source_snapshot_id
  reference_snapshot_id
  normalization_policy_version
  measurement_state
  outcome
~~~

Do not convert `UNKNOWN` into 0 for a nullable count column merely because Java's primitive `long` cannot hold null; distinguish **measured 0** from **not measured**. This is a very common bug when mapping SQL NULL via `ResultSet.getLong()`.

## 22. Java JDBC: Preserving NULL and Time Types Accurately

### 22.1. ResultSet.getLong Returns 0 for SQL NULL Unless wasNull() Is Checked

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class DqJdbcNullableNumbers {
    private DqJdbcNullableNumbers() {}

    // Intentionally returns nullable Long. In DQ measurement
    // NULL means unknown/unmeasurable, NOT 0.
    public static Long readNullableLong(
            ResultSet rs, String column) throws SQLException {
        long value = rs.getLong(column);
        return rs.wasNull() ? null : value;
    }
}
~~~

JDBC `getLong()` returns primitive `0` for SQL NULL; omitting `wasNull()` can produce a false zero-invalid count, false expected=0, or misclassify `0/0`. When a checker query errors and produces no result, **do not** emit a default metric row with `invalid_count=0`: record `CHECK_ERROR` or `MISSING_RESULT` separately.

### 22.2. java.time with Local-Day Windows

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Objects;

public final class DqTimeWindows {
    private DqTimeWindows() {}

    public record InstantWindow(
            Instant startInclusive,
            Instant endExclusive) {
        public InstantWindow {
            Objects.requireNonNull(startInclusive);
            Objects.requireNonNull(endExclusive);
            if (!startInclusive.isBefore(endExclusive)) {
                throw new IllegalArgumentException(
                    "Invalid half-open time window");
            }
        }
    }

    public static InstantWindow calendarDay(
            LocalDate date, ZoneId zone) {
        Objects.requireNonNull(date);
        Objects.requireNonNull(zone);

        // Derive two local-midnight boundaries from ZoneRules,
        // rather than adding 86400 seconds to the start instant.
        Instant start = date.atStartOfDay(zone).toInstant();
        Instant end = date.plusDays(1)
            .atStartOfDay(zone).toInstant();
        return new InstantWindow(start,end);
    }

    public static long elapsedSeconds(InstantWindow w) {
        return Duration.between(
            w.startInclusive(),w.endExclusive()).getSeconds();
    }
}
~~~

`atStartOfDay(zone)` chooses a valid start of day per `ZoneRules`; when local midnight falls inside a gap, the API applies adjustment logic. **That is an implicit policy choice**, not a universal solution for every ambiguous local timestamp. If a system requires rejecting midnight gaps or verifying original local fields, inspect `getValidOffsets` and enforce a dedicated rule.

### 22.3. Testing DST Days Using Java 17

~~~java
import java.time.LocalDate;
import java.time.ZoneId;

public final class DqDstDemo {
    public static void main(String[] args) {
        ZoneId ny = ZoneId.of("America/New_York");
        long spring =
            DqTimeWindows.elapsedSeconds(
                DqTimeWindows.calendarDay(
                    LocalDate.of(2026,3,8),ny));
        long fall =
            DqTimeWindows.elapsedSeconds(
                DqTimeWindows.calendarDay(
                    LocalDate.of(2026,11,1),ny));

        if (spring != 23L*3600L
                || fall != 25L*3600L) {
            throw new AssertionError(
                "Timezone database or conversion changed");
        }
    }
}
~~~

Under expected timezone rules, the spring day is 23h long and the fall day is 25h long. If a test outcome changes due to a tzdb update, evaluate the rule change rather than "fixing" it with a hard-coded 24 hours. Keep the local calendar policy and timezone rules version in evidence.

### 22.4. Strict Validation When Local Time Falls in a Gap or Overlap

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public final class DqLocalInstantResolver {
    private DqLocalInstantResolver() {}

    public static ZoneOffset requireUnambiguousOffset(
            LocalDateTime local, ZoneId zone) {
        List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);

        if (offsets.size() != 1) {
            throw new IllegalArgumentException(
                offsets.isEmpty()
                   ? "NONEXISTENT_LOCAL_TIME"
                   : "AMBIGUOUS_LOCAL_TIME");
        }
        return offsets.get(0);
    }
}
~~~

This example *intentionally rejects* gaps/overlaps when the source lacks an explicit offset. Another domain may allow picking the earlier or later occurrence if confirmed by the source contract; document the decision and version instead of silently taking a default.

### 22.5. Binding UTC Instants Properly per JDBC Driver/Dialect

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

public final class DqPgInstantQuery {
    private DqPgInstantQuery() {}

    // Example specifically for a PostgreSQL TIMESTAMPTZ column;
    // JDBC 4.2 driver supports OffsetDateTime binding.
    public static long countWindow(
            Connection connection,
            DqTimeWindows.InstantWindow w)
            throws SQLException {
        final String sql = """
            SELECT COUNT(*)
            FROM protected_events
            WHERE occurred_at >= ?
              AND occurred_at < ?
            """;

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {
            ps.setObject(1,
                OffsetDateTime.ofInstant(
                    w.startInclusive(),ZoneOffset.UTC));
            ps.setObject(2,
                OffsetDateTime.ofInstant(
                    w.endExclusive(),ZoneOffset.UTC));
            ps.setQueryTimeout(30);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                        "Missing count result");
                }
                return rs.getLong(1);
            }
        }
    }
}
~~~

This example is a **PostgreSQL-specific query pattern** on a hypothetical table `protected_events`. JDBC `setObject(OffsetDateTime)` mapping depends on the driver/engine and target SQL type; do not copy it verbatim for MySQL `DATETIME`, SQL Server `datetime2`, or Oracle `DATE` and assume UTC semantics are preserved. Use a verified dialect adapter, bind `DATE`/`LocalDateTime`/`OffsetDateTime` according to logical type, and pin the session timezone where required.

If a query times out, fails permissions, or hits a replica missing the source snapshot, **return CHECK_ERROR/PENDING**; do not catch the exception and return 0.

## 23. Similarly Named Functions with Different NULL Semantics

### 23.1. CONCAT and String Concatenation Operators

A rule combining `tenant_id` and `customer_id` into a key can diverge:

| Engine / Function | When an Argument Is NULL | Risk |
| --- | --- | --- |
| PostgreSQL `a \|\| b` | Returns NULL. | Loses the entire composite key. |
| PostgreSQL `CONCAT(a,b)` | Typically ignores NULL. | Null and empty may be conflated. |
| MySQL `CONCAT(a,b)` | Returns NULL if any argument is NULL. | Differs from PostgreSQL `CONCAT`. |
| MySQL `CONCAT_WS` | Typically skips NULL arguments. | Loses field positions. |
| SQL Server `CONCAT` | Converts NULL to empty. | Collision-prone. |
| Oracle `a \|\| b` | Empty string/NULL has specific semantics. | Null keys can disappear. |

Do not construct business identity by unescaped string concatenation:

~~~text
("A","BC") -> "ABC"
("AB","C") -> "ABC"
~~~

Two distinct keys collide. Use composite columns, or a canonical encoder with field tags, length prefixes, and explicit null markers with versioning and approval.

### 23.2. GREATEST/LEAST and NULL

PostgreSQL typically ignores NULL arguments in `GREATEST`/`LEAST` as long as a non-NULL argument remains; MySQL, Oracle, and BigQuery can return NULL if any argument is NULL; SQL Server, where supported, has its own rules. Do not use `GREATEST(event_at,ingested_at)` to pick the "latest instant" across engines when a required timestamp may be missing.

~~~sql
-- PostgreSQL.
SELECT GREATEST(NULL::INTEGER,5) AS result;
~~~

If a required field is missing, record `MISSING_TIMESTAMP` instead of treating the remaining value as complete.

### 23.3. LIKE and Regular Expressions

| Topic | Example | Control |
| --- | --- | --- |
| `LIKE` and collation | `'ABC' LIKE 'abc'` | Case/accent rules. |
| PostgreSQL `ILIKE` | `col ILIKE 'a%'` | Not portable. |
| Pattern escaping | Literal `%`, `_`, `[` | Escape syntax, bound pattern. |
| REGEXP | Unicode classes, anchors | Engine/version semantics. |
| Trailing blanks | `'abc ' LIKE 'abc'` | CHAR/VARCHAR/collation. |
| Numeric-to-text cast | Numeric pattern check | Do not turn an invalid type into valid. |

Regex checks only shape; it does not verify a real email address or source reference.

### 23.4. TRY_CAST, SAFE_CAST, and Conversion Warnings

| Engine | Commonly Available Tool | Caveats |
| --- | --- | --- |
| BigQuery | `SAFE_CAST` | Invalid and NULL inputs can both become NULL. |
| SQL Server | `TRY_CAST`, `TRY_CONVERT` | Style/locale/precision. |
| PostgreSQL | Reviewed validated parsing/function | No portable `TRY_CAST` by default. |
| Oracle | Version-dependent conversion functions | Explicit format masks/NLS. |
| MySQL | `CAST`/`STR_TO_DATE` per SQL mode | Warnings, truncation, strictness. |
| SQLite | `CAST` with type affinity | Invalid numeric text can become 0. |

When `SAFE_CAST(date_text AS DATE) IS NULL`, distinguish missing input from malformed text and checker failure. Do not filter only successful rows and drop invalid rows from the denominator.

### 23.5. Collation Affects Indexes and JOINs

Changing a collation can introduce unique collisions, alter parent/child join cardinality, change `DISTINCT` counts, change which current revision `ORDER BY LIMIT 1` selects, and cause the planner to stop using an existing index. Compare exact business keys, findings, and snapshots before tuning performance; do not inspect only UI sort order.

## 24. Differential Testing Across SQL Engines

### 24.1. One Fixture, Multiple Dialects, One Business Policy

~~~text
Canonical synthetic fixtures
    -> engine-specific fixture loader
    -> engine-specific SQL adapter
    -> typed observations with provenance
    -> rule policy evaluator
    -> compare case_id + outcome/reason/metric
    -> MATCH / INTENDED_DIFF / REGRESSION / CHECK_ERROR
~~~

Normalized observations **must not erase the information being tested**. For instance, when testing Oracle empty-string collapse, retain `source_kind` before loading so the difference remains observable; erasing provenance before comparison lets the checker hide the discrepancy.

### 24.2. Metadata for Each Test

~~~text
test_case_id / engine_name / engine_version
connection driver version
database/column/session collation
character set / normalization policy version
SQL data types / precision
session timezone / timezone rules version
raw fixture kind / input encoding (synthetic)
source/reference snapshot IDs
rule ID / version / expected result / actual result
execution status / error code
test run ID / checked at / evidence reference
~~~

SQL timeouts, permission errors, missing required tables, or unexecuted tests → `CHECK_ERROR/MISSING_RESULT`, never "zero mismatches."

### 24.3. Separating Engine Behavior Tests from Business Semantic Tests

**Engine behavior:**

~~~text
Oracle VARCHAR2 empty input -> stored NULL?
MySQL selected collation PAD SPACE / NO PAD?
SQL Server trailing-space comparison for VARCHAR?
PostgreSQL timestamptz display under session timezone?
BigQuery DATE(timestamp,explicit timezone) output?
SQLite epoch / offset conversion?
~~~

**Business semantic:**

~~~text
K01,K02,K03 -> MISSING
K08 -> INVALID_UNICODE_WHITESPACE
K09 -> INVALID_LOCAL_TIME
expected distinct IDs=9
all mandatory cases executed
critical semantic divergence count=0
~~~

Engine behavior differences can be expected. What matters is that adapters preserve the **business-policy outcome** given sufficient source provenance.

### 24.4. Explicitly Categorized Outputs

| Result | Meaning |
| --- | --- |
| `MATCH` | Outcome/reason matches contract. |
| `INTENDED_ENGINE_DIFF` | Known dialect difference that is handled. |
| `SEMANTIC_REGRESSION` | Business output differs from expected. |
| `INCOMPLETE_FIXTURE` | Failed to build/read all cases. |
| `CHECK_ERROR` | SQL, driver, permission, or parser error. |
| `PENDING_REFERENCE` | Manifest/timezone reference not yet final. |
| `NOT_APPLICABLE` | Not applicable per policy, with reason. |

`INTENDED_ENGINE_DIFF` is acceptable only if DQ outcomes are correct or the owner has explicitly approved the changed semantics. Never ignore a critical key collision.

### 24.5. Completely Synthetic Golden Report

~~~text
case_count_expected=9
cases_executed=9
missing_input_classes_verified=3
unicode_whitespace_invalid=1
DST_nonexistent_local_time=1
documented_engine_differences=2
unresolved_semantic_regressions=0
missing_mandatory_results=0
checker_errors=0
result=READY_FOR_REVIEW
~~~

`READY_FOR_REVIEW` does not mean ready for release. Production-like volume, source manifests, privacy/access controls, scale/performance, and owner approval/rollback are still required.

## 25. SQL Assertions Must Actually Fail the Quality Gate

### 25.1. PostgreSQL: Expected vs. Observed Semantic Cases

~~~sql
CREATE TEMP TABLE dq_semantic_expected (
  case_id TEXT PRIMARY KEY,
  expected_reason TEXT NOT NULL
);

CREATE TEMP TABLE dq_semantic_observed (
  case_id TEXT PRIMARY KEY,
  actual_reason TEXT,
  execution_state TEXT NOT NULL
);

INSERT INTO dq_semantic_expected VALUES
 ('K01','MISSING_SQL_NULL'),
 ('K02','MISSING_EMPTY_STRING'),
 ('K03','MISSING_ASCII_SPACE'),
 ('K08','INVALID_UNICODE_WHITESPACE'),
 ('K09','INVALID_LOCAL_TIME');

INSERT INTO dq_semantic_observed VALUES
 ('K01','MISSING_SQL_NULL','COMPLETE'),
 ('K02','MISSING_EMPTY_STRING','COMPLETE'),
 ('K03','MISSING_ASCII_SPACE','COMPLETE'),
 ('K08','INVALID_UNICODE_WHITESPACE','COMPLETE'),
 ('K09','VALID_LOCAL_TIME','COMPLETE');

SELECT e.case_id,e.expected_reason,
       o.actual_reason,o.execution_state
FROM dq_semantic_expected AS e
LEFT JOIN dq_semantic_observed AS o
  ON o.case_id=e.case_id
WHERE o.case_id IS NULL
   OR o.execution_state <> 'COMPLETE'
   OR o.actual_reason IS DISTINCT FROM e.expected_reason
ORDER BY e.case_id;
~~~

Expected **one mismatch K09**: the target classified the DST-gap local time as valid. Under the illustrative policy, this is a `SEMANTIC_REGRESSION` that cannot be offset by the 4 matching cases. This example simulates an adapter that collected outputs from another engine into a PostgreSQL comparison table; it does not assume another engine accesses the same temp table.

### 25.2. SELECT Mismatches Do Not Automatically Turn CI Red

~~~sql
-- PostgreSQL: block intentionally FAILs in the lab.
DO $$
DECLARE
  unresolved BIGINT;
BEGIN
  SELECT COUNT(*) INTO unresolved
  FROM dq_semantic_expected AS e
  LEFT JOIN dq_semantic_observed AS o
    ON o.case_id=e.case_id
  WHERE o.case_id IS NULL
     OR o.execution_state <> 'COMPLETE'
     OR o.actual_reason IS DISTINCT FROM e.expected_reason;

  IF unresolved > 0 THEN
    RAISE EXCEPTION
      'Cross-dialect DQ regression: % mismatches',
      unresolved;
  END IF;
END
$$;
~~~

Expected `RAISE EXCEPTION`. CI must propagate SQL errors into process failure, e.g., `psql -X -v ON_ERROR_STOP=1`, with no `continue-on-error` on mandatory DQ gates. This is an **intentionally failing test**; not every command in the lesson is meant to exit 0.

### 25.3. Catching Missing Cases and Extra Cases

A checker returning results for 8/9 cases must not report "0 regressions" and PASS:

~~~text
expected_cases=9
executed_cases=8
coverage=8/9=88.89%
missing_result_count=1
measurement_state=MISSING_RESULT/UNKNOWN
release=HOLD
~~~

Compare **both expected-minus-observed and observed-minus-expected**, as well as multiplicity when duplicate outputs matter. Do not use only a one-way left join and ignore extra cases.

### 25.4. "No Mismatches" Differs from "Not Executed"

The runner must record:

~~~text
expected_test_manifest
started_at / completed_at
SQL execution success/error
source and target snapshot IDs
row comparison count and evidence hash
expected vs actual case count
zero tests executed -> FAIL
~~~

If a test times out or lacks permissions, do not return `invalid_count=0`; record `CHECK_ERROR`/`MISSING_RESULT`. Only declare a pass after execution evidence confirms **full scope and all mandatory cases**.

## 26. Sixty Cross-DBMS Boundary Test Cases

Each test records **input-kind, engine/version/config, expected policy outcome, actual typed result, source/reference snapshot, executed count, and measurement state**. Run on **synthetic** data; never use real emails, accounts, or tokens. Cases are grouped to test query correctness, engine behaviors, pipelines, and migration regressions.

### 26.1. Group A — NULL and Three-Valued Logic (T01–T15)

| Test | Scenario | Expected |
| --- | --- | --- |
| **T01** | `NULL = NULL`. | UNKNOWN, not TRUE; use `IS NULL` when checking presence. |
| **T02** | `NULL <> 'OK'` in WHERE. | UNKNOWN is filtered out; add `IS NULL` if NULL is a violation. |
| **T03** | `NOT (NULL='OK')`. | UNKNOWN, not TRUE. |
| **T04** | `FALSE AND UNKNOWN`. | FALSE per 3VL. |
| **T05** | `TRUE OR UNKNOWN`. | TRUE per 3VL. |
| **T06** | `NOT IN` with a subquery containing NULL. | Do not assume anti-join is correct; `NOT EXISTS` has the needed behavior. |
| **T07** | `NOT EXISTS` expected IDs 1,2,3 vs. observed 1,NULL. | Missing keys 2,3. |
| **T08** | `CHECK(price>=0)` with `price=NULL`. | UNKNOWN may be accepted by CHECK; `NOT NULL` is needed for required fields. |
| **T09** | `COUNT(*)` vs. `COUNT(nullable_col)`. | Physical and non-NULL counts differ; explicit denominator required. |
| **T10** | `COUNT(DISTINCT col)` containing NULL. | NULL is typically not counted as a distinct non-NULL value. |
| **T11** | `GROUP BY col` containing two NULLs. | NULLs share the same group per grouping semantics. |
| **T12** | `COALESCE(NULL,'UNKNOWN')` and raw `'UNKNOWN'`. | Sentinel collision detected; do not use as a canonical ID. |
| **T13** | Null-safe equal on two NULL required amounts. | Comparator is TRUE, yet completeness FAILs / accuracy does not auto-PASS. |
| **T14** | Null-safe JOIN on two NULL business keys. | Not automatically accepted; invalid NULL keys are classified separately. |
| **T15** | Java `ResultSet.getLong()` reading SQL NULL. | `wasNull()` confirms unknown; do not convert to 0. |

### 26.2. Group B — Strings, Collation, and Nullable Uniqueness (T16–T30)

| Test | Scenario | Expected |
| --- | --- | --- |
| **T16** | Oracle `VARCHAR2` empty literal `''`. | Typically becomes NULL; provenance needed to distinguish. |
| **T17** | PostgreSQL `TEXT` empty literal. | Non-NULL, character length 0. |
| **T18** | SQL Server `'abc'='abc '`. | Verify padding equality under the exact type/collation. |
| **T19** | SQL Server `LEN` vs. `DATALENGTH`. | Trailing blanks do not automatically disappear from stored bytes. |
| **T20** | MySQL `PAD SPACE` vs. `NO PAD` collation. | Metadata/fixtures detect changes in equality. |
| **T21** | MySQL null-safe operator `<=>`. | NULL-pairs match; collation still affects text. |
| **T22** | PostgreSQL `IS DISTINCT FROM`. | Correct boolean for NULL vs. non-NULL. |
| **T23** | Pre-2022 SQL Server running SQL Server 2022 syntax. | Version capability fails; compatible adapter required. |
| **T24** | SQLite `NOCASE` comparing `ABC` and `abc`. | Built-in ASCII case-insensitivity; do not assume full Unicode folding. |
| **T25** | String NFC `é` vs. NFD `e+U+0301`. | Bytes differ; canonical test is versioned. |
| **T26** | NBSP `U+00A0` making a value look blank. | Classified per Unicode policy, not just ASCII TRIM. |
| **T27** | Zero-width `U+200B` in a string. | Not assumed missing; dedicated invisible-codepoint rule. |
| **T28** | `'ABC'` vs. `'abc'` under CI/CS collations. | Comparison changes with collation; test business identity. |
| **T29** | Unique nullable key in PostgreSQL/MySQL/SQL Server. | Verify per engine/version; do not assume portable uniqueness. |
| **T30** | Composite business key `('A','BC')` vs. `('AB','C')`. | Do not concatenate raw strings without tags/length delimiters. |

### 26.3. Group C — Date-Time, DST, Types, and Parsing (T31–T45)

| Test | Scenario | Expected |
| --- | --- | --- |
| **T31** | PostgreSQL `timestamptz` displayed under UTC and `Asia/Ho_Chi_Minh`. | Instant remains unchanged; local fields change. |
| **T32** | PostgreSQL `timestamp without time zone` literal with offset. | Cannot infer true instant once offset is dropped/lost. |
| **T33** | MySQL `TIMESTAMP` inserted in +07 and read in UTC. | Local display changes; instant obeys session TZ conversion. |
| **T34** | MySQL `DATETIME` inserted in +07 and read in UTC. | Wall-clock fields do not automatically convert like `TIMESTAMP`. |
| **T35** | SQL Server `datetimeoffset` `SWITCHOFFSET` +07→UTC. | Instant is invariant; displayed hour changes. |
| **T36** | SQL Server `datetime2` vs. `datetimeoffset`. | Do not infer timezone from `datetime2`. |
| **T37** | SQL Server `DATEDIFF` `SECOND` across a 0.2s boundary. | Returns boundary count; do not treat as exact elapsed fraction. |
| **T38** | Oracle `DATE` with time `09:30`. | Time-of-day exists; migrating to date-only `DATE` can lose it. |
| **T39** | Oracle `TIMESTAMP WITH LOCAL TIME ZONE` in two sessions. | Displayed per session; retain source zone provenance separately. |
| **T40** | BigQuery `TIMESTAMP` UTC vs. `DATETIME` local. | Explicit zone required when converting local fields to an instant. |
| **T41** | BigQuery `DATE(timestamp)` UTC vs. `DATE(timestamp,zone)`. | A midnight event can land on a different date. |
| **T42** | SQLite mixed-offset timestamp `TEXT` sort. | Lexical order can violate chronology; normalize to instant. |
| **T43** | Epoch seconds misinterpreted as milliseconds. | Timeliness/date plausibility FAILs; do not parse as valid. |
| **T44** | New York spring 2026 `02:30` local. | `INVALID_LOCAL_TIME` if contract rejects nonexistent times. |
| **T45** | New York fall 2026 `01:30` local without offset. | `AMBIGUOUS_LOCAL_TIME`; source offset/policy required. |

### 26.4. Group D — DQ Correctness, Pipeline, and Migration (T46–T60)

| Test | Scenario | Expected |
| --- | --- | --- |
| **T46** | `BETWEEN 00:00 AND 23:59:59` with row `23:59:59.500`. | Exposes omission; use half-open next-day bound. |
| **T47** | DST spring calendar day `2026-03-08`. | Instant window is 23 hours per chosen tzdb. |
| **T48** | DST fall calendar day `2026-11-01`. | Instant window is 25 hours per chosen tzdb. |
| **T49** | Required source sends zero rows. | Expected source registry reports MISSING/PENDING, not PASS. |
| **T50** | Old/new migration has equal counts, but K02 missing and K99 extra. | Exact keyset difference detects both. |
| **T51** | Old engine treats K04/K05 as distinct; new collation merges them. | Collision review; do not auto-merge business IDs. |
| **T52** | Source and reference amounts both NULL. | Presence failure; null-safe equal does not compensate. |
| **T53** | `SAFE_CAST` invalid date returns NULL. | `INVALID_DATE`, distinct from SQL NULL source. |
| **T54** | Mandatory checker SQL timeout. | `CHECK_ERROR/UNKNOWN`; never zero violations. |
| **T55** | Only 8/9 golden cases executed. | `MISSING_RESULT`, 88.89% coverage, release HOLD. |
| **T56** | SQL mismatch query returns 1 row, yet client exits 0. | Assertion/runner must propagate nonzero exit. |
| **T57** | Collation change causes referential JOIN fanout. | `COUNT` parents/multiplicity test FAILs. |
| **T58** | Read replica at snapshot S1, candidate target at S2. | Snapshot mismatch; S1 PASS does not verify S2. |
| **T59** | Test runner executes zero tests and reports success. | Fail-on-zero-tests; unknown coverage. |
| **T60** | DQ score 99.9% yet one critical key collision. | Independent hard gate BLOCKs. |

### 26.5. Five Composite Mutation Drills

**Drill A — NULL/empty collapse**

~~~text
mutation:
  migrate K02 empty string into Oracle VARCHAR2
expected:
  original input-kind provenance is retained
  missing reason still policy-correct
  no false difference with K01
~~~

**Drill B — Collation collision**

~~~text
mutation:
  switch unique business-key comparator from CS to CI
  inject K04=ABC and K05=abc
expected:
  detect canonical collision and impacted joins
  owner resolves before release
~~~

**Drill C — New York DST gap**

~~~text
mutation:
  event local=2026-03-08 02:30,
  zone=America/New_York, source offset missing
expected:
  INVALID_LOCAL_TIME / AMBIGUOUS_INPUT policy,
  not a silently adjusted valid instant
~~~

**Drill D — NOT IN poisoning**

~~~text
expected IDs: 1,2,3
observed IDs: 1,NULL
mutation: use NOT IN instead of NOT EXISTS
expected:
  incorrect missing count detected by golden test
  invalid NULL key also reported
~~~

**Drill E — Checker outage**

~~~text
mutation:
  target DB session cannot access collation metadata
  or SQL verification query times out
expected:
  CHECK_ERROR / UNKNOWN_ENVIRONMENT
  mandatory coverage incomplete
  no PASS based on empty results
~~~

Do not run chaos/mutation drills on production or with real PII. Verify that **every test actually executed and observed all sinks**; zero-executed-tests is a control failure, not a PASS.

## 27. Practice Exercises

### Exercise A — NULL, Three-Valued Logic, and Anti-Join

Given:

~~~text
expected IDs = [1,2,3]
observed IDs = [1,NULL]
source required_amount = NULL
reference required_amount = NULL
raw status values = ['OK',NULL,'FAIL']
~~~

**Requirements:**

1. What do `NULL=NULL` and `NULL<>'OK'` return with standard operators?
2. Why does `WHERE status <> 'OK'` fail to select `status=NULL`?
3. Which expected IDs can `id NOT IN (1,NULL)` miss?
4. Write a `NOT EXISTS` query to find missing IDs.
5. How many invalid NULL business keys are in `observed`?
6. Both required amounts are NULL and null-safe equality is TRUE; what is the DQ outcome?
7. Compare null-safe equality syntax in PostgreSQL, MySQL, and SQL Server 2019.
8. Why is `COALESCE(id,'UNKNOWN')` dangerous in a JOIN?
9. How does nullable `UNIQUE` differ between SQL Server and PostgreSQL?
10. If a SQL checker errors out yet reports `COUNT(*)=0`, is that a PASS?

### Exercise B — String Equality and Collation

Given raw strings:

~~~text
K01: NULL
K02: empty string
K03: SPACE U+0020
K04: ABC
K05: abc
K06: ÁBC
K07: literal NULL
K08: U+00A0 NBSP
K09: U+200B zero-width space
~~~

**Requirements:**

1. How do PostgreSQL and Oracle differ when storing K02?
2. Does `TRIM(value)=''` catch all of K02, K03, K08, and K09?
3. What does SQL Server `'abc'='abc '` typically evaluate to?
4. How do MySQL `PAD SPACE`/`NO PAD` affect migrating `UNIQUE`?
5. Compare SQL Server CI/CS and MySQL AI/CI; should business identity be inferred from collation?
6. Explain NFC vs. NFD for `é`.
7. Why is Java `toLowerCase(Locale.ROOT)` not full Unicode case folding?
8. Why can SQL Server `LEN` mask trailing spaces?
9. Design a canonicalization policy with versioning and collision review.
10. Propose three golden cases for Unicode/locale.

### Exercise C — Temporal Types and DST

An event instant is `2026-12-09T23:30:00Z` with business timezone `Asia/Ho_Chi_Minh`; another source sends local `2026-11-01 01:30` in `America/New_York` without an offset.

**Requirements:**

1. What is the HCM local date of the first instant?
2. Why can `DATE(ts)` without an explicit zone differ on the target?
3. What are the local-day lengths on 2026-03-08 and 2026-11-01 in New York?
4. Why is 01:30 on Nov 01 ambiguous?
5. Write half-open bounds for Dec 09 in HCM.
6. How does PostgreSQL `timestamptz` differ from `timestamp`?
7. How does MySQL `TIMESTAMP` differ from `DATETIME`?
8. Does Oracle `DATE` contain time-of-day?
9. Does SQL Server `DATEDIFF(second)` measure exact milliseconds?
10. What additional metadata does a SQLite epoch require?

### Exercise D — Exact Migration Regression

Old source keys are `K01,K02,K03`, new target keys are `K01,K03,K99`; `COUNT(*)` is 3 on both sides. The target uses a case-insensitive collation that treats `ABC` and `abc` as equal, whereas the business contract distinguishes them.

**Requirements:**

1. Why do equal counts not prove completeness?
2. Write source-minus-target and target-minus-source queries.
3. Which keys are missing or extra?
4. How do you check multiplicity when `EXCEPT` uses set semantics only?
5. How should the `ABC/abc` collision be handled under business policy?
6. When a required manifest is `PENDING`, what is the measurement state?
7. With a 99.9% DQ score yet one critical ID merged incorrectly: should it release?
8. Design a SQL assertion that truly fails CI on mismatch.
9. Which session settings must be pinned?
10. How do you roll back if the new collation causes `UNIQUE` conflicts?

### Exercise E — JDBC, Nullable Metrics, and Unicode

A Java 17 service contains:

~~~java
long invalid = rs.getLong("invalid_count");
if (invalid == 0) {
    release();
}
~~~

The `invalid_count` column is SQL NULL because the checker has not completed.

**Requirements:**

1. What does `getLong` return, and what additional method must be used?
2. How does SQL NULL in a metric differ from a true 0?
3. Write Java logic classifying null, empty, and ASCII spaces.
4. Is `U+00A0` an ASCII space?
5. Does `String.isBlank()` detect all invisible characters?
6. Why must `source_kind` be preserved before Oracle import?
7. What risk arises when binding `OffsetDateTime` to a MySQL `DATETIME`?
8. What checker state does a `SQLException` produce?
9. What cases is `ZoneRules.getValidOffsets` used to inspect?
10. How do you prevent raw customer IDs from appearing in logs?

### Exercise F — A Verifiable Test Matrix

CI plans to run PostgreSQL, MySQL, SQL Server, Oracle, BigQuery, and SQLite against 9 golden cases.

**Requirements:**

1. List 12 test metadata fields.
2. Distinguish expected engine behavior vs. expected business outcome.
3. Name two intended dialect differences.
4. If 8/9 cases run, what is the coverage?
5. K09 is treated as `VALID_LOCAL_TIME`: what is the classification?
6. Why is a mismatch query returning one row while the shell exits 0 dangerous?
7. Design fail-on-zero-tests and missing-expected-results checks.
8. When changing collation, what must be compared besides string equality?
9. How are historical business deadlines verified separately from current readiness?
10. When raw input provenance cannot be reconstructed, what should be reported?

### Exercise G — DATA_QUALITY Production Scenario

An organization is migrating from engine A to B:

~~~text
expected business source/day scopes=100
verified source manifests=96
mandatory rule instances=2000
completed instances=1920
checker errors=50
missing rule results=30
synthetic golden semantic cases=60
executed golden cases=57
unresolved critical differences=2

old raw distinct IDs=1000000
new raw distinct IDs=999999
source had one empty string and one SQL NULL
source and target sessions use different timezones
~~~

**Requirements:**

1. Compute source manifest coverage and mandatory rule coverage.
2. Compute golden case coverage.
3. Can the migration be declared PASS yet? Why or why not?
4. What hypotheses could explain losing one business key?
5. Design a pipeline checking exact source/target keysets when collation and NULL handling differ.
6. Choose four hard gates before release.
7. Which metrics and scopes verify all six DQ dimensions?
8. Propose a safe rollback plan.
9. What is the runbook when the target cannot read timezone/collation metadata?
10. Write an honest executive summary on coverage and risk.

## 28. Solutions and Verification Guide

### Solution A — NULL / Anti-Join

1. Both `NULL=NULL` and `NULL<>'OK'` return `UNKNOWN` (typically displayed as SQL NULL).
2. `WHERE` keeps only `TRUE`; `UNKNOWN` is dropped, so `status=NULL` records require `OR status IS NULL` if policy considers that an error.
3. `NOT IN` with a NULL in the set makes the predicate `UNKNOWN` for every expected value not matching the non-null set; therefore 2 and 3 are omitted from the missing results.
4. Example:

   ~~~sql
   WITH e(id) AS (VALUES (1),(2),(3)),
        o(id) AS (VALUES (1),(NULL))
   SELECT e.id
   FROM e
   WHERE NOT EXISTS (
     SELECT 1 FROM o WHERE o.id=e.id
   );
   ~~~

   Result: 2 and 3.
5. There is **1 observed record with a NULL key**, which must be reported as `INVALID_NULL_KEY` or handled per policy; do not silently drop it when comparing against expected keys.
6. `NULL-safe equality=TRUE` does not substitute for required completeness: `MISSING_REQUIRED`; accuracy is `NOT_EVALUABLE` or `FAIL` per policy, never auto-PASS.
7. PostgreSQL `a IS NOT DISTINCT FROM b`; MySQL `a <=> b`; SQL Server 2019 uses `CASE`/OR covering both NULLs, handling `UNKNOWN` properly if a 2-valued boolean is needed.
8. If a real raw key is `'UNKNOWN'`, NULL and the real key merge, causing false duplicates/joins.
9. PostgreSQL's default `UNIQUE` allows multiple NULLs (with PostgreSQL 15+ offering `NULLS NOT DISTINCT`); SQL Server single-column unique constraints typically allow only one NULL. Business DQ must test the exact engine/schema/version.
10. No. A checker error is `CHECK_ERROR/UNKNOWN`, with no evidence of zero errors.

### Solution B — Strings / Collation

1. PostgreSQL `''` differs from NULL on `TEXT`/`VARCHAR`; Oracle `VARCHAR2` empty typically becomes NULL. To preserve the distinction, store provenance prior to Oracle import.
2. No. Default `TRIM` typically targets ASCII spaces while Unicode NBSP/zero-width behavior differs; Oracle empty has already become NULL, so `TRIM(NULL)=''` yields `UNKNOWN`.
3. In common SQL Server setups, `'abc'='abc '` evaluates to `TRUE` under padding comparison; test the exact type/collation and test `LIKE` separately.
4. `PAD SPACE` can treat trailing spaces as equivalent in comparisons; `NO PAD` distinguishes them. Changing collations alters `UNIQUE` collisions/duplicates, requiring a preflight collision scan.
5. `CI` is case-insensitive, `CS` is case-sensitive, and `AI` is accent-insensitive; however, business identity must be governed by contract rather than treating default collation as a business rule.
6. `é` can be `U+00E9` (NFC) or `e` + `U+0301` (NFD); the graphemes look alike while bytes differ. NFC normalizes canonical forms without stripping accents.
7. Java `toLowerCase(Locale.ROOT)` performs case conversion, not full Unicode case folding with all `ß` and Turkish I specifics; an explicit algorithm/version and golden cases are required.
8. SQL Server `LEN` excludes trailing blanks whereas `DATALENGTH` counts actual bytes, so `LEN` does not prove a column is free of trailing whitespace.
9. Lock down the raw domain, canonicalization/Unicode version, allowed transformations, tenant scope, collision policy, audit, and migration rollback; never auto-merge customer IDs.
10. Examples: NFC/NFD `é`, Turkish dotted/dotless I, NBSP vs. ordinary SPACE, zero-width `U+200B`, `ß` vs. `ss`.

### Solution C — Time / DST

1. Instant `2026-12-09 23:30Z` in HCM UTC+07 is **06:30 on Dec 10**.
2. Without an explicit zone, many engines use UTC/session zone or different date fields; the local calendar day can shift.
3. New York on 2026-03-08 is **23 hours** long (DST forward), and on 2026-11-01 is **25 hours** long (DST backward), per expected rules.
4. 01:30 on Nov 01 occurs twice with offsets −04 and −05, so without an offset no unique instant can be determined.
5. Dec 09 in HCM: `>=2026-12-08 17:00:00Z` and `<2026-12-09 17:00:00Z`. Use local midnight on Dec 09 and Dec 10 in `Asia/Ho_Chi_Minh` and convert the zone first.
6. PostgreSQL `timestamptz` stores an instant and renders per session TZ; `timestamp without TZ` holds local fields and carries no instant.
7. MySQL `TIMESTAMP` involves session timezone conversion; `DATETIME` holds local wall-clock fields.
8. Yes. Oracle `DATE` stores hour/minute/second.
9. No; `DATEDIFF(second)` counts boundaries and can return `1` for an elapsed duration of `0.2s`. Use appropriate instant/precision elapsed logic.
10. Storage type (`TEXT`/`INTEGER`/`REAL`), epoch unit (seconds/millis/micros), timezone/offset, ISO format, precision, canonicalization, and source provenance.

### Solution D — Migration Exactness

1. One missing key and one extra key offset each other, keeping `COUNT=3`.
2. `old EXCEPT new` and `new EXCEPT old` (PostgreSQL); or two-way `NOT EXISTS` anti-joins scoped by full business key.
3. `MISSING K02` and `EXTRA K99`.
4. Compare `COUNT(*) GROUP BY full business key`, use `EXCEPT ALL` where supported, or reconcile count-per-key; ordinary set `EXCEPT` does not detect multiplicity.
5. If business IDs are case-sensitive, `ABC` and `abc` are two distinct IDs; merging them via target CI collation is a `SEMANTIC_REGRESSION`, requiring an adjusted comparison/column/index contract or migration rejection.
6. `PENDING/UNKNOWN`, not PASS, because authoritative expected finality has not been reached.
7. `BLOCK` per hard gate; a weighted 99.9% cannot offset a critical uniqueness/identity error.
8. Mismatch query + `DO $$ ... IF mismatch>0 THEN RAISE EXCEPTION END IF` in PostgreSQL, propagating nonzero exit; other engines use compatible assertions/testing frameworks.
9. Engine/version, collation/type/charset, timezone/NLS/SQL mode, driver, precision, source/reference snapshots, Unicode/tzdb version, and policy.
10. Do not enforce the new unique index/collation on live data before collision inventory and owner review; keep the old source snapshot, index migration/rollback DDL, separate traffic and versioned normalized data, and check dependency references.

### Solution E — JDBC and Unknown Counts

1. `getLong("invalid_count")` returns primitive `0` on SQL NULL; check `rs.wasNull()` immediately after reading or use driver-supported/verified nullable typed mapping.
2. A true zero means the checker ran completely and found no invalid records; SQL NULL can mean a pending/unavailable metric, providing no evidence to PASS.
3. See `DqPresenceRules.classify` in Section 21: check null, `isEmpty`, `U+0020`-only, and Unicode spaces/invisibles separately, then apply policy mapping.
4. `U+00A0` is NBSP, **not** `U+0020` ASCII space; a dedicated Unicode policy is required.
5. No. `String.isBlank()` uses limited Unicode whitespace criteria; zero-width spaces are not automatically considered blank.
6. Because Oracle `VARCHAR2` can collapse empty strings to SQL NULL, Java reading it back cannot tell the original input kind; `source_kind`/pre-coercion provenance is needed.
7. `OffsetDateTime` carries an instant+offset while MySQL `DATETIME` carries no zone. Uncontrolled driver/session conversion can store wall-clock fields with the wrong instant; use a dialect adapter and typed semantic contract.
8. `SQLException` → `CHECK_ERROR/UNKNOWN` for mandatory checks; never default to returning `0`.
9. Checks whether a local time has 0 valid offsets (gap), 1 (unambiguous), or 2 (overlap); you must decide to reject or choose an offset with evidence.
10. Log only structured diagnostics with case ID, rule ID, typed reason, and snapshot reference—no raw rows, identifiers, or tokens; use a protected evidence vault when needed.

### Solution F — Differential Test Matrix

1. Metadata: test ID, engine/version, driver, data type, collation, charset, input-kind, source snapshot, reference snapshot, timezone, tzdb version, rule/policy version, expected result, actual result, execution state, evidence ref.
2. Engine behavior = Oracle empty string becomes NULL, MySQL `NO PAD`, SQLite `NOCASE`, etc.; business outcome = K02 must be `MISSING`, K09 invalid local time per policy. Adapters can produce the right outcome despite different engine behaviors.
3. Examples: Oracle empty vs. PostgreSQL empty, SQL Server trailing-space equality vs. a `NO PAD` collation, PostgreSQL `timestamptz` session display, MySQL `TIMESTAMP`/`DATETIME` semantics.
4. `8/9≈88.89%`; one missing mandatory case ⇒ `MISSING_RESULT`/HOLD, not 100% PASS.
5. `SEMANTIC_REGRESSION` because K09 falls in a DST gap and the rule requires `INVALID_LOCAL_TIME`.
6. A `SELECT` returning one mismatch still succeeds at the SQL level, so the client exits 0; assertions, nonzero exit propagation, and CI failure are required.
7. Expected test registry, executed counters, result hashes, SQL execution statuses, missing/extras/multiplicity. `tests_executed=0` is a `FAIL` and must be reported.
8. Unique collisions, exact keysets, parent/child join cardinality, `GROUP BY`/`DISTINCT`, current revision chosen by `ORDER BY`, identifier canonicalization, and indexes.
9. Store the historical deadline independently of corrected ready time; verify calendar zone and as-of snapshots. A current correctness PASS does not rewrite a historical on-time FAIL.
10. Report `NOT_RECONSTRUCTABLE/UNKNOWN_SOURCE_REPRESENTATION`, describe engine coercion, impacted rule/scope, and remediation/request source provenance; never fabricate an empty string from NULL.

### Solution G — Data Quality Migration Governance

1. Source manifest coverage `96/100=96%`. Mandatory evaluation coverage `1920/2000=96%`; 80 mandatory instances incomplete: 50 errors, 30 missing results.
2. Golden case coverage `57/60=95%`; 3 cases unverified.
3. **No**: 4 manifests are missing scopes, 80 mandatory checks are incomplete, 3 golden cases are missing, and there are 2 unresolved critical differences. Migration must HOLD per hard gates.
4. Hypotheses: Oracle empty→NULL collapse, NULL/empty source key dropped, collation collision K04/K05, wrong JOIN from casefold/padding, timezone/day cutoff excluding an event, target UNIQUE/constraint rejecting a row, SQL `NOT IN` poisoning, filter reading only observed/complete source scopes, source snapshot mismatch.
5. Read the expected input manifest independently; preserve raw input kind/tenant/source/business date/full logical ID; compute versioned canonical keys with a collision audit; reconcile source-minus-target, target-minus-source, multiplicity, eligibility, and outcomes/decisions on identical snapshots, not just counts.
6. Hard gates: all required manifests final/verified; mandatory rule coverage complete; no critical semantic/keyset/identity differences; source/reference snapshot attestation; timezone/collation/config known; privacy/tenant access approved.
7. Completeness: exact expected keys/null required fields. Validity: parse/type/format/Unicode/time gap. Accuracy: per-key fields vs. authoritative reference. Consistency: referential/temporal joins. Uniqueness: canonical collisions/operation grain. Timeliness: event→ingest lag and business deadline/calendar. Every metric carries a denominator, rule version, and measurement state.
8. Keep the old serving snapshot and old engine adapter, run dual-run/shadow comparisons, and roll back routing/DDL per change plan when the target fails; never overwrite historical data or delete source evidence before verified cutover.
9. Halt semantic attestation for impacted rules, record `CHECK_ERROR/UNKNOWN_ENVIRONMENT`; check auth/metadata permissions, collect configuration from trusted deployment/source, run synthetic probes, and roll back/HOLD if critical.
10. Sample executive summary:

   > The migration trial verified 96/100 expected source manifests (96%), completed 1,920/2,000 mandatory rules (96%), and produced results for 57/60 golden semantic cases (95%). Two critical semantic differences remain unresolved, one business key is missing after migration, and session time zones/collations are inconsistent. We do not yet have sufficient evidence to attest data equivalence and are keeping the release on HOLD. Next actions include completing source/rule/test coverage, tracing the missing key, resolving empty/NULL handling and canonicalization collisions, pinning timezone/configuration settings, running exact keyset/outcome differential tests, and conducting owner review prior to cutover.

Declare a migration complete only when **source scope, checks, keysets, findings, decisions, timing, and privacy evidence** all pass together; a nice-looking quality score alone is insufficient.

## 29. Runbook for Migrating SQL Engines Without Compromising Quality

### 29.1. Build a Semantic Inventory Before Changing Queries

For each data product/rule:

~~~text
asset / source / consumer
source and target engine/version
column logical type / SQL type / nullability
character encoding, collation, padding, normalization
DATE/TIMESTAMP/offset/zone semantics
business calendar and source timezone
null/empty/whitespace applicability
comparison and reference join policy
unique business identity grain
expected source registry/manifest
source/reference snapshot IDs and finality
rule/severity/decision policy version
~~~

SQL DDL is **not** a business contract by itself: `VARCHAR(20)` does not specify bytes/codepoints/graphemes, `datetime` does not specify timezone, and `NULL` does not explain why a value is absent. Data owners must confirm the semantic contract.

### 29.2. Pin Engine Capabilities and Session Settings

Record engine/build/version, JDBC driver, column/database/session collation, charset, Unicode/normalization, SQL mode/MySQL strictness, Oracle NLS, session/server timezone, timezone rules, implicit casts, NULL `UNIQUE`, padding/`LIKE`/`CONCAT` behaviors, time precision, epoch units, and export null encoding.

Unsupported syntax such as `IS NOT DISTINCT FROM` on pre-2022 SQL Server produces a **CHECK_ERROR**, never an excuse to drop a required rule. Choose an adapter verified for the target engine/version.

### 29.3. Golden Cases Before Loading Large Datasets

~~~text
NULL / empty / ASCII blank / Unicode whitespace
case, accent, NFC/NFD, locale-sensitive casefold
trailing blanks, CHAR/VARCHAR and PAD attributes
nullable UNIQUE / JOIN / NOT IN
DATE / TIMESTAMP / offset / local timezone
DST gap and overlap, local-day boundaries
epoch units, malformed date and parse errors
expected source absent and checker errors
~~~

Test **engine behavior** and **business outcome** separately; do not mask coercion with normalized outputs that strip provenance. Synthetic fixtures must include source/input-kind metadata and be reviewed.

### 29.4. Shadow Evaluation on Identical Snapshots

~~~mermaid
flowchart TD
    A[Expected source registry and manifest] --> B[Pin source/reference snapshots]
    B --> C[Old SQL engine and DQ rules]
    B --> D[New SQL dialect adapter and DQ rules]
    P[Business semantic contract] --> C
    P --> D
    C --> E[Old findings and metrics]
    D --> F[New findings and metrics]
    E --> G[Exact two-way key/outcome comparison]
    F --> G
    G --> H{Critical equivalence gates pass?}
    H -->|No| I[HOLD, root-cause, rollback]
    H -->|Yes| J[Approved canary rollout]
    J --> K[Monitor coverage, latency and privacy]
    K --> L[Promote or rollback by evidence]
~~~

Compare **expected keysets and mandatory rule coverage before comparing findings**. Both engines can return 0 errors simply because both skipped a missing source; that is not equivalence.

### 29.5. Classifying Differences

| Scenario | Status | Action |
| --- | --- | --- |
| Oracle empty becomes NULL, `input_kind` preserved | `INTENDED_ENGINE_DIFF` | Adapter applies the same policy; verify exact outcome. |
| MySQL `PAD` collation merges two business IDs | `SEMANTIC_REGRESSION` | HOLD and run collision review. |
| SQL Server display timezone changes while instant holds | `INTENDED_DISPLAY_DIFF` | Normalize observation to instant. |
| Target drops K02 due to implicit NULL conversion | `SEMANTIC_REGRESSION` | Reconcile/repair/replay. |
| Target lacks permission to read NLS/zone metadata | `CHECK_ERROR` | Fix attestation; do not PASS. |
| New query is fast due to `LIMIT 100` | `INCOMPLETE_MEASUREMENT` | Reject full PASS; measure completely. |

### 29.6. Canaries, Permissions, and Rollback

Run golden CI, shadow-read across representative tenant cohorts, compare full business keysets in each canary, and expand only upon owner approval. **A successful canary proves only the canary scope**, never the entire module.

If a critical regression occurs:

~~~text
HOLD target data product promotion
keep old verified serving snapshot available
record affected source/reference scope and history
restore approved SQL adapter/collation behavior
preserve restricted evidence with access/retention controls
reconcile target-side writes and downstream consumers
rerun complete keysets/findings/snapshot attestation
keep historical deadline and rollback audit evidence
~~~

Rolling back a data table **does not automatically reverse external payment side effects**; an operation ledger, idempotency, and independent reconciliation are required where applicable.

## 30. Verification Checklist Before Approving Migration

### 30.1. NULL, Empty, and Aggregates

- [ ] Golden cases cover SQL NULL, empty, ASCII blank, Unicode whitespace, and literal `'NULL'`.
- [ ] Oracle empty-to-NULL is verified; input kind is preserved at source if required by contract.
- [ ] `=`, `<>`, `NOT`, `IN`, and `NOT IN` preserve exact 3VL semantics.
- [ ] NULL keys are classified separately rather than disappearing from anti-joins/metrics.
- [ ] Null-safe equality is applied to the right fields and rules; required NULLs do not auto-PASS.
- [ ] `COUNT(*)`, `COUNT(col)`, distinct business IDs, and invalid-null counts use accurate denominators.
- [ ] `GROUP BY`/`DISTINCT` behavior on NULL has golden tests.
- [ ] Nullable `UNIQUE` keys are verified per engine/version/constraint.
- [ ] `COALESCE` does not introduce sentinel collisions or silent type conversions.
- [ ] Java `ResultSet.getLong` checks `wasNull()`, never turning a NULL metric into 0.

### 30.2. Strings, Unicode, and Collation

- [ ] Evidence exists for database/column/session collation, charset, and encoding.
- [ ] Case/accent sensitivity has golden strings matching the contract.
- [ ] `PAD SPACE`/`NO PAD`, `CHAR`/`VARCHAR`, and trailing spaces are tested.
- [ ] Byte, codepoint, and grapheme/visual-length requirements are distinguished.
- [ ] NFC/NFD, combining marks, Turkish I, and `ß` are reviewed where applicable.
- [ ] NBSP/zero-width characters are not arbitrarily stripped by `TRIM` or treated as missing.
- [ ] Canonicalization algorithm and Unicode version have an owner and version.
- [ ] Canonical collision inventory/decisions are approved.
- [ ] Unique indexes, foreign-key joins, and group-by/distinct counts are compared.
- [ ] SQL/Java code does not log raw identifiers/secrets to shared sinks.

### 30.3. Time, Timezone, and Precision

- [ ] Instant, offset, local date-time, date, and business date are distinguished.
- [ ] Source event timezone/offset provenance is sufficient to determine the instant.
- [ ] PostgreSQL `timestamptz`/session TZ is tested.
- [ ] MySQL `TIMESTAMP`/`DATETIME` and session `time_zone` are tested.
- [ ] SQL Server `datetimeoffset`/`datetime2`/`DATEDIFF` are tested.
- [ ] Oracle `DATE` time fields and timestamp variants are tested.
- [ ] BigQuery `TIMESTAMP`/`DATETIME`/`DATE(zone)` are tested.
- [ ] SQLite epoch unit/ISO format/time functions are tested.
- [ ] UTC bounds are computed from local midnight in the right zone/calendar.
- [ ] Half-open windows are used without dropping end-of-day fractional seconds.
- [ ] DST gaps/overlaps have an explicit reject/resolution policy.
- [ ] Time precision, rounding, and epoch seconds/millis are verified.
- [ ] Historical SLAs are not rewritten to on-time by current backfill/replay.

### 30.4. DQ Coverage and Rollout

- [ ] Expected source/tenant/day scopes are independent of observed rows.
- [ ] Source manifests and reference snapshots are final/pinned.
- [ ] Exact source→target keysets in both directions, multiplicity, and collision checks pass.
- [ ] Rules across all six dimensions run over all eligible business IDs at exact grain.
- [ ] Outcomes/reasons/severity/decisions and policy versions are compared.
- [ ] `PENDING`/`CHECK_ERROR`/`MISSING_RESULT` are never turned into PASS.
- [ ] All golden cases run; zero-test success is blocked.
- [ ] Critical SQL assertions produce nonzero CI exit status on divergence.
- [ ] Tenant/role/purpose permissions and privacy rules remain intact after migration.
- [ ] Query plans, indexes, and performance are benchmarked after correctness.
- [ ] Canaries have defined scope, owner approval, rollback, and last-known-good.
- [ ] Downstream consumers, exports/caches, and source-to-usable SLAs are monitored.

## 31. Mini-Project: Preserving DQ Semantics When Migrating from PostgreSQL to Another Engine

### 31.1. Prompt

A platform needs to re-implement a `DATA_QUALITY` rule suite running on PostgreSQL onto one of MySQL, SQL Server, Oracle, BigQuery, or SQLite. Do not use real data; build **an isolated lab environment** with golden fixtures and a synthetic source snapshot. Each team only needs to choose **one** target engine for direct implementation, but must build a comparison matrix covering all six dialects to know which parts require adaptation.

**Practice steps:**

1. Build a semantic contract for `customer_alias`, `external_ref`, `amount_minor`, `occurred_at`, `ingested_at`, and `business_date`; document nullability/empty handling, collation/canonicalization, timezone, and business grain.
2. Create an expected source manifest confirming 9 business IDs K01–K09; retain input kind/provenance for NULL and empty.
3. Create the PostgreSQL fixture from Section 18, run the presence classifier, and verify `eligible=9,missing=3,invalid_whitespace=1,present=5`.
4. Build the target fixture/loader with appropriate types/collations rather than copying PostgreSQL DDL verbatim to another engine.
5. Record the target's version, column collation, charset, timezone, and date-parsing rules.
6. Test NULL logic, `NOT IN` poisoning, null-safe equality, nullable `UNIQUE`, `COUNT`, `GROUP BY`, and presence.
7. Test raw identifiers `ABC`/`abc`, `ÁBC`, NBSP, NFC/NFD, trailing spaces, and literal `NULL`.
8. Test `DATE/TIMESTAMP` semantics: event `2026-12-09T23:30Z` belongs to local date Dec 10 in HCM; test DST gap `2026-03-08 02:30` and overlap `2026-11-01 01:30` in New York.
9. Design a Java 17+ typed classifier following `DqPresenceRules`, normalization version, and `DqLocalInstantResolver`; compare Java outcomes with target SQL outcomes.
10. Build exact source-minus-target/target-minus-source checks by full business key. Inject missing K02 and extra K99, and verify that counts may still match while the keyset check FAILs.
11. Inject `K09→VALID_LOCAL_TIME` in the target semantic outputs and run the `RAISE EXCEPTION` assertion in the PostgreSQL coordinator or an equivalent test framework.
12. Inject one checker SQL timeout, one missing expected golden test, and one run with zero executed tests. None of them may PASS.
13. Build a synthetic DQ dashboard showing completeness/validity/accuracy/consistency/uniqueness/timeliness, expected rule counts, source coverage, measurement states, and historical SLAs.
14. Benchmark source/target SQL after exact semantic tests PASS; record query latency, plans, bytes scanned, index/partition effects, and connection costs.
15. Write a release review covering mismatch cases, intended engine differences, critical blockers, owner decisions, and a rollback plan.

### 31.2. Minimum Expected Output

~~~text
source expected IDs:                  9
source input NULL/empty/blank IDs:    K01,K02,K03
semantic missing count:              3
invalid Unicode whitespace:         K08
DST gap invalid local time:          K09
presence valid for further rules:    K04,K05,K06,K07,K09

source-minus-target after mutation:  K02
target-minus-source after mutation:  K99
counts before/after mutation:        may be equal
critical keyset equivalence:         FAIL
semantic K09 VALID mutation:         FAIL
checker SQL timeout:                 CHECK_ERROR / UNKNOWN
missing mandatory test:              MISSING_RESULT / UNKNOWN
zero tests executed:                 FAIL
required source manifest pending:    PENDING / UNKNOWN
release with critical divergence:    BLOCKED
~~~

Being `presence valid` does not mean the entire K09 record is valid; it merely passed the **presence rule**. `K09` still violates the **local-time validity rule**. This helps learners practice combining **multiple DQ dimensions** without conflating their verdicts.

### 31.3. Deliverables

~~~text
semantic-contract.md (described in the lab report, not a
  requirement for a Worker to create a file in the repository)
golden-case matrix and typed input-kind fixture
engine-specific SQL and Java snippets
expected vs observed results table
source/target exact-key diff evidence
mandatory test/run coverage report
collation/Unicode/timezone version attestation
performance comparison and privacy considerations
release decision, owner and rollback notes
~~~

The list above describes deliverables for **learners completing the mini-project**, not commands to run or instructions to modify files in the current learning-platform repository.

### 31.4. Suggested Rubric

| Criterion | Points |
| --- | ---: |
| Clear semantic contract for nullable/empty/Unicode/timezone | 20 |
| Dialect-specific golden SQL/Java fixtures with evidence | 15 |
| 3VL, null-safe compare, string collation, and key collisions | 15 |
| Date-time/instant/DST and accurate business calendar | 15 |
| Exact keyset/outcome reconciliation and mandatory coverage | 20 |
| CI assertions, fail-closed rollout/rollback | 10 |
| Privacy and performance assessment | 5 |
| **Total** | **100** |

The score is for learning purposes only; never use a 95/100 score to offset **a critical customer/account key collision**, a missing required source, or an unresolved SQL checker outage.

## 32. Conclusion

When implementing `DATA_QUALITY` in SQL across multiple database engines, similar syntax does not guarantee identical results. The crucial differences lie in the **meaning of data and comparison operators**:

- **NULL obeys three-valued logic**: `= NULL` and `<> NULL` do not behave like ordinary value comparisons; `NOT IN` can be poisoned by NULL in a subquery and drop missing keys. Use `IS NULL`, `NOT EXISTS`, and null-safe comparisons appropriately.
- **Null-safe equality does not replace completeness.** Two required fields both being missing is still a violation even when the comparator returns "equal."
- **`COUNT(*)` differs from `COUNT(column)`**; `GROUP BY`/`DISTINCT`/`UNIQUE` have their own rules and can vary across engines. The denominator must come from eligible business keys/an expected registry, not from aggregate convenience.
- **Empty strings differ from NULL in many engines, whereas Oracle `VARCHAR2` typically collapses them.** When the two inputs must be separated, retain provenance before DB conversion occurs.
- **Collation, padding, and Unicode can alter business identity.** `ABC/abc`, NFC/NFD `é`, NBSP, trailing spaces, and locale case folding cannot be solved by an unversioned, unapproved `LOWER(TRIM(...))`.
- **Timestamp has no single universal meaning.** PostgreSQL `timestamptz`, MySQL `TIMESTAMP/DATETIME`, SQL Server `datetimeoffset/datetime2`, Oracle `DATE`/TZ variants, BigQuery `TIMESTAMP/DATETIME`, and SQLite TEXT/epoch have distinct contracts.
- **Temporal calculations must distinguish calendar from instant**: half-open intervals at local midnight, 23/25-hour DST days, nonexistent/repeated local times, original business deadlines, and source finality all require testing.
- **SQL/Java must preserve true measurement state.** `ResultSet.getLong()` on SQL NULL must never turn "unknown" into 0; invalid parses, SQL timeouts, and missing mandatory checks are not PASS.
- **Engine migration is an equivalence-proof problem.** Run identical golden fixtures and source/reference snapshots, compare exact keysets in both directions, multiplicity, findings/reasons, and decisions; separate intended dialect differences from semantic regressions.
- **Release gates must have teeth**: zero executed tests, silent sources, SQL query errors, unknown timezone metadata, or critical identity collisions must trigger HOLD/FAIL per policy—never let CI go green merely because SQL returned 0 rows.

In `DATA_QUALITY`, the six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—are trustworthy only when SQL queries, data types, collations, NULL logic, time zones, JDBC drivers, and business rules all refer to the **same population and the same measurement semantics**. The best way to achieve that is a **versioned semantic contract + golden test matrix + independent expected data + exact comparisons + execution evidence**, not a collection of SQL syntax tricks.

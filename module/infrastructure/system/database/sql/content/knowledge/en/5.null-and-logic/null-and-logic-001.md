# What NULL Represents and How It Differs from Zero or an Empty String

In SQL, **`NULL` represents the absence of a defined value** at the position of a column or expression. Depending on the business context, this can mean information that is unknown, not provided, not applicable, or not yet occurred. `NULL` is **not** the number `0`, the empty string `''`, the string `'NULL'`, nor a regular value to be compared with the `=` operator.

This difference directly affects comparison operations, `WHERE` conditions, aggregations, `JOIN`s, constraints, and data design. If `NULL` is treated as `0` or `''`, a system might group un-surveyed users into the "confirmed zero" group, miscount valid records, or omit data when filtering.

The examples use **PostgreSQL** to provide concrete, runnable SQL statements. Most `NULL` semantics are standard across SQL; DBMS-specific differences, especially regarding empty strings in Oracle, will be pointed out explicitly.

## 1. Distinguishing Four Easily Confused Values

| SQL Notation | Nature | Business Example |
| --- | --- | --- |
| `NULL` | No defined value | Unknown number of dependents; no delivery date yet |
| `0` | A known numeric value | Customer **has 0** dependents; balance is exactly 0 |
| `''` | Text string of length 0 in PostgreSQL | A note field containing an empty string |
| `'NULL'` | Text consisting of four characters N-U-L-L | User literally typed the word "NULL" |
| `'0'` | Text consisting of the digit character 0 | A classification code stored as text |

Test directly:

```sql
SELECT
    NULL IS NULL       AS null_is_missing,       -- true
    0 IS NULL          AS zero_is_missing,       -- false
    '' IS NULL         AS empty_is_missing,      -- false
    LENGTH('')         AS empty_length,          -- 0
    LENGTH('NULL')     AS text_null_length;      -- 4
```

The value `0` can be used in arithmetic calculations; the value `''` has a text type and can be compared with other strings. `NULL` indicates the state of *having no defined value* within the context of an expression or column. A NULL marker typically takes the type of its column or cast expression and should not be imagined as a special stored string.

### 1.1. "Unknown" vs. "Known to Have None"

In a profile table:

- `dependents_count = 0`: confirmed to have **no** dependents.
- `dependents_count = 2`: confirmed to have **two** dependents.
- `dependents_count IS NULL`: currently **no** defined number of dependents.

If data entry turns every blank value into `0`, it becomes impossible to distinguish someone who was never asked from someone who answered "0". This distorts statistical denominators, service recommendations, and profile completion reports.

Similarly:

- `note IS NULL` differs from `note = ''`.
- `note = ''` differs from `note = ' '` (a single space).
- `note = 'NULL'` is a string with actual text content, not SQL NULL.

An empty string **can be defined by the product** as "user intentionally left blank", or simply unnormalized data. SQL only provides the representations; **the business meaning must be explicitly specified**.

### 1.2. NULL Can Mask Multiple Causes

A NULL secondary phone number could mean not yet asked, declined to provide, or has no secondary number. A NULL delivery date could mean the order has not been delivered yet, was canceled, or has not been synced. If the product needs to distinguish these reasons, a single nullable column is not enough. You may need to add a status, timestamp, or relational structure to record events and causes accurately.

## 2. Sample Dataset in PostgreSQL

Create temporary tables to run queries without modifying application data:

```sql
CREATE TEMP TABLE demo_customer_profiles (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    nickname TEXT NULL,
    dependents_count INTEGER NULL
        CHECK (dependents_count >= 0),
    note TEXT NULL
);

INSERT INTO demo_customer_profiles
    (customer_id, customer_name, nickname, dependents_count, note)
VALUES
    (1, 'An',   NULL,  NULL, NULL),
    (2, 'Binh', '',    0,    ''),
    (3, 'Chi',  'Chi', 2,    'Confirmed'),
    (4, 'Dung', NULL,  0,    'NULL'),
    (5, 'Em',   '',    NULL, '0');
```

| ID | Customer | nickname | dependents_count | note |
| ---: | --- | --- | ---: | --- |
| 1 | An | NULL | NULL | NULL |
| 2 | Binh | Empty string | 0 | Empty string |
| 3 | Chi | Chi | 2 | Confirmed |
| 4 | Dung | NULL | 0 | String `'NULL'` |
| 5 | Em | Empty string | NULL | String `'0'` |

In the illustration table, unquoted **NULL** indicates SQL NULL; entries labeled "Empty string" or "String ..." are actual text values.

Compare the results:

```sql
-- An, Em: no defined number of dependents yet.
SELECT customer_name
FROM demo_customer_profiles
WHERE dependents_count IS NULL
ORDER BY customer_id;

-- Binh, Dung: known to have 0 dependents.
SELECT customer_name
FROM demo_customer_profiles
WHERE dependents_count = 0
ORDER BY customer_id;

-- Binh, Em: nickname is an empty string.
SELECT customer_name
FROM demo_customer_profiles
WHERE nickname = ''
ORDER BY customer_id;

-- An, Dung: nickname has no defined value yet.
SELECT customer_name
FROM demo_customer_profiles
WHERE nickname IS NULL
ORDER BY customer_id;
```

The two queries about the number of dependents return two non-overlapping groups. The two queries about nickname also return two different groups. These distinctions are lost if the application treats all blank fields as a single default value.

## 3. NULL and SQL Three-Valued Logic

In SQL conditions, besides `TRUE` and `FALSE`, there is **`UNKNOWN`**, which represents that truth or falsehood cannot yet be determined due to missing data. In boolean expression results, the UNKNOWN state is typically displayed as **NULL**.

```sql
SELECT
    0 = 0       AS is_true,        -- TRUE
    0 = 1       AS is_false,       -- FALSE
    NULL = 0    AS is_unknown_1,   -- NULL / UNKNOWN
    NULL = NULL AS is_unknown_2;   -- NULL / UNKNOWN
```

**`NULL = NULL` does not return `TRUE`.** The fact that two positions are both unknown does not prove that the two actual values, if known, would be equal.

### 3.1. Truth Tables

| p | `NOT p` |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

| p | q | `p AND q` | `p OR q` |
| --- | --- | --- | --- |
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Key points to remember:

- `FALSE AND UNKNOWN` is FALSE, because one false operand is enough to decide.
- `TRUE OR UNKNOWN` is TRUE, because one true operand is enough to decide.
- `NOT UNKNOWN` remains UNKNOWN.
- `TRUE AND UNKNOWN` and `FALSE OR UNKNOWN` are both UNKNOWN.

For `WHERE` and `HAVING`, only conditions that evaluate to **TRUE** are kept. Both FALSE and UNKNOWN conditions prevent a row or group from appearing in the result, even though they differ in logical meaning.

### 3.2. Why Not Use the Equals Sign with NULL?

```sql
-- Fails to retrieve rows where dependents_count is NULL:
SELECT customer_name
FROM demo_customer_profiles
WHERE dependents_count = NULL;

-- Also fails to retrieve rows where dependents_count is not NULL:
SELECT customer_name
FROM demo_customer_profiles
WHERE dependents_count <> NULL;
```

Those comparisons produce UNKNOWN for every row. Absence must be checked using the dedicated predicates:

```sql
WHERE dependents_count IS NULL

-- Or check that a value is present:
WHERE dependents_count IS NOT NULL
```

`IS NULL`/`IS NOT NULL` returns boolean TRUE or FALSE based on absence state, never UNKNOWN.

### 3.3. Different from Zero Does Not Mean "Including NULL"

```sql
SELECT customer_name
FROM demo_customer_profiles
WHERE dependents_count <> 0;
-- Only Chi.
```

Chi's value of 2 is not equal to 0. Binh's and Dung's values of 0 do not match; An's and Em's NULLs lead to UNKNOWN, which is also not selected by WHERE.

If the business requirement wants "different from 0 **or unknown**", you must state it explicitly:

```sql
WHERE dependents_count <> 0
   OR dependents_count IS NULL
```

PostgreSQL supports **null-safe** comparison operators:

```sql
-- NULL is treated as distinct from 0:
WHERE dependents_count IS DISTINCT FROM 0

-- Both are NULL -> TRUE:
SELECT NULL IS NOT DISTINCT FROM NULL;
```

`IS DISTINCT FROM` and `IS NOT DISTINCT FROM` do not return UNKNOWN. This is also a SQL standard feature, though not every DBMS supports this exact syntax. When migrating between DBMSs, verify the equivalent comparison syntax.

## 4. Zero in Calculations; NULL When an Operand Is Missing

With standard arithmetic operations, a NULL operand typically makes the result NULL because there is not enough information to determine the number:

```sql
SELECT
    0 + 5                 AS five,          -- 5
    NULL::INTEGER + 5     AS unknown_sum,   -- NULL
    0 * 100               AS zero_result,   -- 0
    NULL::INTEGER * 100   AS unknown_result;-- NULL
```

SQL does not automatically convert adding NULL into adding 0. If the missing value is an undetermined fee, keeping the result NULL can be an honest way to indicate that the total currently lacks sufficient data.

### 4.1. COUNT(*) vs. COUNT(column)

```sql
SELECT
    COUNT(*) AS all_profiles,
    COUNT(dependents_count) AS known_profiles,
    COUNT(*) - COUNT(dependents_count) AS unknown_profiles,
    COUNT(DISTINCT dependents_count) AS distinct_known_values
FROM demo_customer_profiles;
```

| Expression | What Is Counted | Result |
| --- | --- | ---: |
| `COUNT(*)` | All rows | 5 |
| `COUNT(dependents_count)` | Rows with non-NULL numeric values, **including 0** | 3 |
| Difference of the two COUNTs above | Rows with NULL dependents_count | 2 |
| `COUNT(DISTINCT dependents_count)` | Two distinct values: 0 and 2 | 2 |

**COUNT(column) ignores NULL but does not ignore 0.** Choose COUNT(*) when you want to know how many rows exist; choose COUNT(column) when you want to know how many rows have data in that column.

### 4.2. SUM/AVG Ignore NULL, Still Include 0

```sql
SELECT
    SUM(dependents_count) AS total_known,
    AVG(dependents_count) AS mean_among_known,
    COUNT(dependents_count) AS how_many_known
FROM demo_customer_profiles;
```

The three defined numeric values are 0, 2, and 0. Therefore SUM is **2**, COUNT is **3**, and AVG is **2/3 ≈ 0.667**. The two NULL rows are ignored in SUM/AVG.

Compare with a query that converts NULL to 0:

```sql
SELECT AVG(COALESCE(dependents_count, 0))
FROM demo_customer_profiles;
-- 0.4, because the two unknown profiles were assumed = 0.
```

AVG here computes **2/5**, which is completely different from the average of declared values. Replacing NULL with 0 just to "make reports look nicer" can distort statistical meaning and business conclusions.

### 4.3. SUM/AVG over All-NULL Inputs Do Not Yield 0

```sql
WITH amounts(amount) AS (
    VALUES (NULL::NUMERIC), (NULL::NUMERIC)
)
SELECT
    COUNT(*) AS row_count,
    COUNT(amount) AS known_count,
    SUM(amount) AS sum_amount,
    AVG(amount) AS avg_amount
FROM amounts;
```

The result is `row_count = 2`, `known_count = 0`, while SUM/AVG are NULL. On an empty set with zero rows, COUNT returns 0, whereas SUM/AVG also generally return NULL. You can use `COALESCE(SUM(amount), 0)` **if** the business logic intends to present the sum over an empty set as 0. Understand that this is an additional convention.

Common functions like SUM, AVG, MIN, and MAX ignore NULL values. COUNT(*) is an exception because it counts rows; other specialized aggregate functions may have their own rules.

## 5. Empty String `''`: Is It SQL NULL?

**No, in PostgreSQL.** An empty string is a text value of length 0 characters:

```sql
SELECT
    LENGTH('') AS empty_length,             -- 0
    '' = '' AS empty_equals_empty,           -- TRUE
    '' IS NULL AS empty_is_null,            -- FALSE
    NULL::TEXT IS NULL AS null_is_null;     -- TRUE
```

Therefore, a `TEXT NOT NULL` column still accepts `''`, because NOT NULL only forbids SQL NULL:

```sql
CREATE TEMP TABLE demo_labels (
    label_id INTEGER PRIMARY KEY,
    label TEXT NOT NULL
);

INSERT INTO demo_labels (label_id, label)
VALUES (1, ''); -- Valid in PostgreSQL.
```

If a text field must contain at least one character other than standard spaces, you must add a separate constraint:

```sql
ALTER TABLE demo_labels
ADD CONSTRAINT label_not_blank CHECK (BTRIM(label) <> '');
```

`BTRIM` in PostgreSQL removes leading and trailing spaces by default. For Unicode whitespace or more complex normalization rules, design the corresponding check; do not assume BTRIM handles every kind of whitespace character.

### 5.1. Empty String, Spaces, and NULL

```sql
SELECT
    LENGTH('') AS len_empty,          -- 0
    LENGTH(' ') AS len_one_space,     -- 1
    LENGTH('  ') AS len_two_spaces,   -- 2
    LENGTH(TRIM('  ')) AS trimmed;     -- 0
```

A cell that looks "blank" in the UI could be an empty string, a string of spaces, or a NULL value. They are not automatically equivalent in PostgreSQL for the TEXT type. The CHAR(n) type has its own space-padding and comparison rules, so it should also be distinguished.

### 5.2. Empty String Differences Across DBMSs

| DBMS | Common Handling of Empty Strings for Character Types |
| --- | --- |
| PostgreSQL | `''` differs from NULL |
| MySQL | `''` differs from NULL |
| SQL Server | `''` differs from NULL |
| Oracle Database, for types like VARCHAR2 | `''` is currently treated as NULL |

For example, an application relying on `WHERE nickname = ''` in PostgreSQL may not behave the same way if migrated to Oracle. During migration, you must review data type characteristics, NOT NULL/UNIQUE constraints, input data, and reporting logic.

### 5.3. String Concatenation with NULL

```sql
SELECT
    'Hello' || ''          AS text_with_empty, -- 'Hello'
    'Hello' || NULL::TEXT  AS text_with_null;  -- NULL
```

In PostgreSQL, the `||` operator with NULL generally produces NULL. However, PostgreSQL's `CONCAT('Hello', NULL)` function ignores NULL arguments and returns `'Hello'`. Do not assume all string concatenation functions share the same rule; check the behavior of each function in your DBMS.

## 6. COALESCE, NULLIF, and CASE: Clarifying Interpretation

These expressions produce new values in a query; they **do not modify stored data** when used only inside SELECT.

### 6.1. COALESCE Selects the First Non-NULL Value

```sql
SELECT
    customer_name,
    nickname,
    COALESCE(nickname, '(not provided)') AS display_nickname
FROM demo_customer_profiles
ORDER BY customer_id;
```

An and Dung have NULL nicknames, so they receive the label `(not provided)`. Binh and Em have `''` as their nickname, so they **still receive the empty string**: COALESCE does not treat an empty string as NULL in PostgreSQL.

```sql
SELECT
    COALESCE(NULL::INTEGER, 0) AS default_number, -- 0
    COALESCE(0, 99) AS keep_zero,                 -- 0
    COALESCE(NULL::TEXT, 'N/A') AS display_text,  -- 'N/A'
    COALESCE('', 'N/A') AS keep_empty;             -- ''
```

COALESCE requires compatible argument types. Only use COALESCE to replace NULL with 0 when you have confirmed that doing so fits the calculation or UI requirement without altering the meaning of an unknown fact.

### 6.2. NULLIF Converts a Specific Value to NULL

`NULLIF(a, b)` returns NULL when `a` equals `b`; otherwise, it returns `a`:

```sql
SELECT
    NULLIF('', '') AS empty_to_null,  -- NULL
    NULLIF('Chi', '') AS keep_text,   -- 'Chi'
    NULLIF(0, 0) AS zero_to_null,    -- NULL
    NULLIF(2, 0) AS keep_two;        -- 2
```

Do not arbitrarily apply `NULLIF(number, 0)` to counts, monetary amounts, or quantities, because 0 can be a valid value.

If policy dictates that a whitespace-only nickname counts as not provided:

```sql
SELECT
    customer_name,
    COALESCE(
        NULLIF(BTRIM(nickname), ''),
        '(not provided)'
    ) AS normalized_nickname
FROM demo_customer_profiles
ORDER BY customer_id;
```

For a NULL nickname, BTRIM returns NULL; for `''`, NULLIF converts it to NULL; COALESCE then applies the fallback label. The original values in the table are untouched.

### 6.3. CASE Distinguishes All Three States

```sql
SELECT
    customer_name,
    CASE
        WHEN dependents_count IS NULL THEN 'Unknown'
        WHEN dependents_count = 0 THEN 'None'
        ELSE 'Has dependents'
    END AS dependents_status
FROM demo_customer_profiles
ORDER BY customer_id;
```

An and Em are classified as "Unknown"; Binh and Dung as "None"; Chi as "Has dependents". A WHEN branch is chosen only when its condition evaluates to TRUE, not when it evaluates to UNKNOWN.

## 7. The NOT IN Trap with NULL

Consider the query:

```sql
SELECT id
FROM (VALUES (1), (2), (3)) AS candidate(id)
WHERE id NOT IN (1, NULL);
```

**No rows are returned.** You can think of `x NOT IN (1, NULL)` as `x <> 1 AND x <> NULL`:

- For x = 1: the first operand is FALSE, so the result is FALSE.
- For x = 2 or 3: the first operand is TRUE, the second is UNKNOWN, so the result is UNKNOWN.

WHERE keeps neither FALSE nor UNKNOWN, so nothing is returned. This is a common bug when `NOT IN (SELECT ...)` pulls data from a nullable column unnoticed.

If the requirement is "no matching forbidden record by id key", you can use NOT EXISTS:

```sql
SELECT c.id
FROM (VALUES (1), (2), (3)) AS c(id)
WHERE NOT EXISTS (
    SELECT 1
    FROM (VALUES (1), (NULL)) AS forbidden(id)
    WHERE forbidden.id = c.id
)
ORDER BY c.id;
-- Result: 2, 3.
```

NOT EXISTS only checks whether there is a **subquery row satisfying a TRUE condition**. A NULL value in `forbidden.id` does not match any `id` under regular `=`. If both sides being NULL should be considered a match, express that explicitly, for example using `IS NOT DISTINCT FROM`. Do not automatically assume "ignoring NULL" is right for every case.

## 8. NULL Can Appear Due to OUTER JOIN

Seeing NULL in a SELECT result does not necessarily mean the source record stored NULL. With **LEFT JOIN**, rows on the left without a matching row on the right are still preserved; the right-side columns receive NULL generated by the JOIN.

Create a messages table:

```sql
CREATE TEMP TABLE demo_customer_messages (
    message_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_customer_profiles(customer_id),
    body TEXT NOT NULL
);

INSERT INTO demo_customer_messages (message_id, customer_id, body)
VALUES
    (101, 1, 'Hello An'),
    (102, 1, 'Second message'),
    (103, 3, 'Hello Chi');
```

Count messages for every customer:

```sql
SELECT
    p.customer_id,
    p.customer_name,
    COUNT(m.message_id) AS message_count
FROM demo_customer_profiles AS p
LEFT JOIN demo_customer_messages AS m
    ON m.customer_id = p.customer_id
GROUP BY p.customer_id, p.customer_name
ORDER BY p.customer_id;
```

| Customer | message_count |
| --- | ---: |
| An | 2 |
| Binh | 0 |
| Chi | 1 |
| Dung | 0 |
| Em | 0 |

For Binh, Dung, and Em, LEFT JOIN produces a **null-padded row** with `m.message_id = NULL`. Therefore `COUNT(m.message_id)` returns 0; however, `COUNT(*)` returns **1** for those groups because a padded result row exists.

To find customers **with no messages**:

```sql
SELECT p.customer_name
FROM demo_customer_profiles AS p
LEFT JOIN demo_customer_messages AS m
    ON m.customer_id = p.customer_id
WHERE m.message_id IS NULL
ORDER BY p.customer_id;
-- Binh, Dung, Em.
```

When checking for NULL in this pattern, use the primary key or a column guaranteed to be NOT NULL on the right table. Checking a nullable column even when a row exists can confuse "an actual record with a missing column" with "no matching record".

### 8.1. ON and WHERE Are Not Always Interchangeable

To keep every customer while counting only messages whose exact content is `'Hello An'`:

```sql
SELECT p.customer_name, COUNT(m.message_id) AS matching_count
FROM demo_customer_profiles AS p
LEFT JOIN demo_customer_messages AS m
    ON m.customer_id = p.customer_id
   AND m.body = 'Hello An'
GROUP BY p.customer_id, p.customer_name
ORDER BY p.customer_id;
```

Putting the `m.body` condition in **ON** allows all customers to appear with a count of 0 if they have no matching messages. Moving `m.body = 'Hello An'` down to **WHERE** causes null-padded rows to be eliminated due to an UNKNOWN condition, making unmatched customers disappear. This is a **semantic** difference, not just a performance difference.

## 9. NULL in GROUP BY, DISTINCT, and ORDER BY

### 9.1. GROUP BY Groups Multiple NULLs Together

```sql
SELECT nickname, COUNT(*) AS profile_count
FROM demo_customer_profiles
GROUP BY nickname
ORDER BY nickname NULLS LAST;
```

With the five records:

| nickname | profile_count |
| --- | ---: |
| `''` | 2 |
| `'Chi'` | 1 |
| NULL | 2 |

NULL values are grouped into **a single group** for GROUP BY, even though the expression `NULL = NULL` remains UNKNOWN. Equality comparison in WHERE and grouping rules in GROUP BY are two distinct semantic mechanisms. `SELECT DISTINCT nickname` likewise returns one representative record for NULL when multiple NULLs exist.

### 9.2. NULL Placement in ORDER BY

```sql
SELECT customer_name, dependents_count
FROM demo_customer_profiles
ORDER BY dependents_count ASC NULLS LAST, customer_id ASC;
```

PostgreSQL supports `NULLS FIRST` / `NULLS LAST` to specify where NULL rows appear. Other DBMSs may have different default ordering and syntax. For pagination, add a unique tie-breaker key to prevent rows with identical values from changing order across runs.

## 10. NULL in Table Constraints and Defaults

### 10.1. NULL and NOT NULL Are Business Data Type Decisions

```sql
CREATE TEMP TABLE demo_forms (
    form_id INTEGER PRIMARY KEY,
    answer_count INTEGER NULL,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    comment TEXT NOT NULL DEFAULT ''
);
```

- `answer_count INTEGER NULL`: allows the answer count to be not yet determined.
- `status TEXT NOT NULL DEFAULT 'DRAFT'`: if status is not provided, it defaults to draft rather than NULL.
- `comment TEXT NOT NULL DEFAULT ''`: the comment column always holds a string value, which may be empty.

In the model where `comment` defaults to `''`, the application **can no longer distinguish** between "never collected a note" and "user chose to leave it blank", unless an extra status or event is stored.

### 10.2. DEFAULT Does Not Automatically Replace Every NULL

```sql
-- Omit comment: receives DEFAULT ''.
INSERT INTO demo_forms (form_id)
VALUES (1);

-- Specify DEFAULT: receives ''.
INSERT INTO demo_forms (form_id, comment)
VALUES (2, DEFAULT);

-- Explicitly pass NULL: fails because column is NOT NULL.
-- INSERT INTO demo_forms (form_id, comment)
-- VALUES (3, NULL);
```

For a nullable column with no DEFAULT declared, omitting the column during INSERT typically produces SQL NULL. However, **omitting a column**, **specifying DEFAULT**, and **explicitly passing NULL** can behave differently when the schema defines a default.

### 10.3. CHECK Does Not Forbid NULL If It Only Checks >= 0

In the `demo_customer_profiles` table, the column:

```sql
dependents_count INTEGER NULL
    CHECK (dependents_count >= 0)
```

CHECK in PostgreSQL only rejects a row when the check expression evaluates to FALSE. For NULL, `dependents_count >= 0` is UNKNOWN and is not rejected by CHECK. If a value must be present and non-negative, **both constraints** are needed:

```sql
dependents_count INTEGER NOT NULL
    CHECK (dependents_count >= 0)
```

Now 0 remains valid, while NULL is invalid.

### 10.4. UNIQUE and Multiple NULL Values

PostgreSQL by default allows **multiple NULLs** in a UNIQUE column, because NULLs are treated as distinct by default for uniqueness checks:

```sql
CREATE TEMP TABLE demo_optional_codes (
    id INTEGER PRIMARY KEY,
    external_code TEXT UNIQUE
);

INSERT INTO demo_optional_codes (id, external_code)
VALUES
    (1, NULL),
    (2, NULL),  -- Valid under PostgreSQL default UNIQUE.
    (3, '');

-- (4, '') violates UNIQUE because empty string is a defined value.
```

Starting in version 15, PostgreSQL supports `UNIQUE NULLS NOT DISTINCT` when NULLs should be treated as duplicates in a UNIQUE check. Other DBMSs have different rules and syntax; do not assume NULL behavior in UNIQUE is uniform across systems. If the code is mandatory, **NOT NULL + UNIQUE** expresses the requirement more clearly.

## 11. NULL at the Boundary of APIs, Applications, and SQL

Data entering an application via JSON, HTML forms, CSV, or external systems can arrive in several states:

1. Property **absent** from the request.
2. Property has value **JSON null**.
3. Property has **string `""`**.
4. Property has **number 0**.
5. Property has **whitespace-only string**.
6. Property has an **actual value**.

These API-layer states **do not automatically map to SQL NULL**. For partial updates, omitting a field might mean "keep unchanged"; sending JSON null might mean "clear value"; sending an empty string might mean "store empty string". Mapping rules must be defined in the API contract.

In PostgreSQL, SQL NULL in a JSON/JSONB column, a JSON literal `null` inside a JSON value, and a missing key in a JSON object are also distinct situations. When working with JSON, do not implicitly treat all missing states as the same.

### 11.1. Questions to Answer Before Deciding Between NULL and Default Values

| Question | Decision Guidance |
| --- | --- |
| Does the number 0 have a defined meaning? | Keep 0; use NULL when the figure is unknown |
| Does an empty string have a distinct meaning? | If not, intentionally normalize to NULL |
| Must "unknown", "not applicable", and "declined" be distinguished? | Model an additional status or event |
| Must the column always have a value? | Use `NOT NULL` and `CHECK` if needed |
| What should omitting the field on INSERT produce? | `DEFAULT` or NULL according to policy |
| Should reports count rows or entered values? | `COUNT(*)` or `COUNT(column)` accordingly |
| Is the fallback value only for display? | Use `COALESCE` at display time while preserving raw data |

### 11.2. Normalizing Input According to the Data Domain

For example, defining whitespace-only nicknames as not provided:

```sql
INSERT INTO demo_customer_profiles
    (customer_id, customer_name, nickname, dependents_count, note)
VALUES
    (6, 'Giang', NULLIF(BTRIM('   '), ''), NULL, NULL);
-- nickname is stored as NULL.
```

Do not apply `NULLIF(number, 0)` to a numeric column where 0 is valid. Approaches that treat "all falsy values as missing" risk losing **0**, **FALSE**, and **empty strings**, each of which carries a distinct meaning.

In **Java/JDBC**, `ResultSet.getInt()` returns integer 0 when reading SQL NULL, so you must check `ResultSet.wasNull()` or use an appropriate object-reading mechanism to avoid equating NULL with 0. When writing SQL NULL, bind a NULL parameter according to the driver and column type—never pass the text `'NULL'`.

## 12. Common Misconceptions

| Misconception | Consequence | Proper Understanding / Syntax |
| --- | --- | --- |
| `column = NULL` finds missing rows | Condition evaluates to UNKNOWN | `column IS NULL` |
| `column <> NULL` finds populated rows | Condition still evaluates to UNKNOWN | `column IS NOT NULL` |
| `column <> 0` includes NULL | NULL rows are filtered out by WHERE | Add `OR column IS NULL` if needed |
| `COALESCE(value, 0)` is always harmless | Loses distinction between "unknown" and 0 | Only use when 0 is the exact convention |
| `COUNT(column)` counts all rows | Skips rows where column is NULL | Use `COUNT(*)` to count rows |
| `COUNT(*)` after LEFT JOIN counts child rows | Counts null-padded rows too | `COUNT(child.primary_key)` |
| `NOT IN` always works when list contains NULL | UNKNOWN can eliminate every row | Use NOT EXISTS / filter NULLs per business rules |
| `TEXT NOT NULL` forbids empty strings | PostgreSQL still allows `''` | Add an appropriate CHECK constraint |
| `NULL = NULL` is TRUE | Result is UNKNOWN | Use IS NULL / IS NOT DISTINCT FROM per requirement |
| `'NULL'` and SQL NULL are the same | Accidentally stores text data | Bind actual NULL, do not pass a string |
| UNIQUE allows only one NULL in every DBMS | PostgreSQL defaults to allowing multiple NULLs | Check rules for your DBMS |
| Every DBMS distinguishes `''` and NULL | Oracle follows different rules | Check how your DBMS handles empty strings |

## 13. Practice Exercises

Predict the results by reasoning before running them, then use the `demo_customer_profiles` table from Section 2 to observe the actual output.

### Exercise 1 — Three States of a Count

Write a query returning customer names and a label:

- `dependents_count IS NULL` → "Unknown".
- `dependents_count = 0` → "None".
- Positive value → "Has dependents".

Hint: `CASE WHEN ... IS NULL THEN ... WHEN ... = 0 THEN ... ELSE ... END`. Why should you not use `COALESCE(dependents_count, 0)` before classifying?

### Exercise 2 — Counting Confirmed Profiles

Count total profiles, profiles with known dependent counts, profiles missing the figure, and profiles confirmed to have 0 dependents:

```sql
SELECT
    COUNT(*) AS total_profiles,
    COUNT(dependents_count) AS known_profiles,
    COUNT(*) - COUNT(dependents_count) AS unknown_profiles,
    COUNT(*) FILTER (WHERE dependents_count = 0) AS zero_profiles
FROM demo_customer_profiles;
```

With the initial five rows, the result is **5, 3, 2, 2**. PostgreSQL supports `FILTER (WHERE ...)` on aggregate functions for conditional counting.

### Exercise 3 — Two Kinds of Blank Nicknames

Write two separate queries retrieving customers with `nickname IS NULL` and `nickname = ''`. Then write a query retrieving both states under a unified policy:

```sql
WHERE nickname IS NULL OR nickname = ''
```

If the policy also groups whitespace-only strings into blank, test `NULLIF(BTRIM(nickname), '') IS NULL` and explain why this is a business decision rather than a SQL default rule.

### Exercise 4 — NOT IN Containing NULL

```sql
SELECT id
FROM (VALUES (10), (20), (30)) AS candidate(id)
WHERE id NOT IN (10, NULL);
```

Why does it not return 20 and 30? Rewrite it using NOT EXISTS to exclude only 10.

### Exercise 5 — LEFT JOIN and Counting Padded Rows

Combine `demo_customer_profiles` and `demo_customer_messages` to list every customer and their message count. Compare `COUNT(*)` and `COUNT(m.message_id)` for Binh, Dung, and Em; explain where the NULL comes from in the JOIN result.

### Exercise 6 — Schema Design Reflecting Exact Meaning

A system needs to store: (1) a failed login counter, initially known to be 0; (2) an account verification timestamp, where unverified accounts have no timestamp yet.

```sql
failed_login_count INTEGER NOT NULL DEFAULT 0
    CHECK (failed_login_count >= 0),
verified_at TIMESTAMPTZ NULL
```

Explain why the counter uses 0 while the timestamp uses NULL; when is an extra status needed to distinguish reasons for not being verified?

## 14. Key Takeaways to Preserve Data Meaning

```text
Information state
├── No defined value
│   └── SQL NULL
└── Value present
    ├── Numeric value: 0, 1, 2, ...
    ├── String value: '', 'Chi', 'NULL', ...
    ├── Boolean value: TRUE, FALSE
    └── Date/time, identifier, or other data type
```

`NULL` represents **no defined value** and introduces the `UNKNOWN` state into SQL conditional logic. `0` and `''` are **real values** in PostgreSQL's numeric and text contexts. This explains why `IS NULL` is necessary, why `COUNT(column)` and `AVG` ignore NULL, why `NOT IN` can produce surprises, and why `LEFT JOIN` creates null-padded rows.

**Core principle: never turn "unknown" into "known to be none" on your own.** Choose NULL, zero, empty strings, and defaults based on business meaning, while accounting for how your specific DBMS handles empty strings and constraints.

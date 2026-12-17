# Using NULL and Fake Values in Ways That Lose Data Meaning

A customer has not provided a phone number. An order has not yet been assigned a handler. A product has no expiration date because expiration does not apply to that product. If the database stores all three cases using `0`, the string `"UNKNOWN"`, or the date `1900-01-01`, the application will struggle to distinguish real data from values used to mark missingness.

A common design mistake is using a **sentinel value** to stand in for unknown or non-existent data, or using `NULL` without clearly defining its meaning. Both practices can corrupt queries, aggregations, constraints, reports, and business decisions. `NULL` has specific semantics in SQL; it is not zero, an empty string, or a default value.

Good design must answer three questions: is the field required, if a value is absent then why, and how must the system handle each of those states? From those answers, we choose `NULL`, an explicit business status, an appropriate relational table, or a default value with genuine business meaning.

This lesson belongs to the **Common Design Mistakes** chapter of the **DATABASE_FUNDAMENTALS** module. Examples use SQL and PostgreSQL, though the principles apply broadly to relational DBMSs and applications handling potentially missing data.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the meaning of `NULL` and distinguish it from `0`, `''`, whitespace-only strings, and default values.
2. Understand SQL's three-valued logic: `TRUE`, `FALSE`, and `UNKNOWN`.
3. Write accurate conditions when checking for `NULL`, comparing two nullable values, and filtering data.
4. Explain the impact of `NULL` on `JOIN`, `COUNT`, aggregates, `ORDER BY`, and expressions.
5. Understand how `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` interact with `NULL`.
6. Recognize sentinel values and the bugs caused by fake values.
7. Design clear representations for `unknown`, `not applicable`, `pending`, `withheld`, and `empty`.
8. Migrate legacy sentinel data into an appropriate model without losing information.
9. Test and monitor missing data to prevent regressions.

## 2. What Does `NULL` Mean?

In SQL, `NULL` represents the absence of a stored value for an expression or column at that position. Depending on business context, this can mean unknown, not yet provided, absent, or undetermined. Because these states are not always identical, never assume every `NULL` in a system carries the exact same business meaning.

Example customers table:

| customer_id | full_name | phone | birth_date |
|---:|---|---|---|
| 101 | An | 0900000001 | 1995-03-10 |
| 102 | Bình | NULL | 1990-07-21 |
| 103 | Chi | 0900000003 | NULL |

Here:

- `phone = NULL` may mean the customer has not provided a phone number.
- `birth_date = NULL` may mean the birth date is unknown or was not collected.

Both columns contain `NULL`, yet the reasons for missingness differ. If business logic needs to distinguish the reasons, `NULL` alone is insufficient.

### 2.1. `NULL` Is Not an Ordinary Value

`NULL` is not a value that can be compared with the `=` operator like numbers or strings. The expression:

```sql
SELECT NULL = NULL;
```

does not return `TRUE`; the result is `UNKNOWN` (displayed as `NULL` in PostgreSQL). Two unknown values cannot be concluded to be equal under standard SQL logic.

To check whether a column is `NULL`, use:

```sql
SELECT *
FROM customers
WHERE phone IS NULL;
```

To fetch rows that have a phone number:

```sql
SELECT *
FROM customers
WHERE phone IS NOT NULL;
```

Do not write `phone = NULL` or `phone <> NULL` to filter missing data.

### 2.2. `NULL` Differs from `0`, Empty Strings, and Spaces

| Representation | Meaning |
|---|---|
| `NULL` | No value stored; specific reason depends on business rules |
| `0` | Numeric value zero |
| `''` | Zero-length string |
| `' '` | String containing one or more whitespace characters |
| `'0'` | Text string containing the character `0` |
| `'UNKNOWN'` | Text string whose literal content is `UNKNOWN` |
| `-1` | Numeric value negative one |
| `1900-01-01` | A specific calendar date |

If inventory quantity is `0`, the product is out of stock. If inventory quantity is `NULL`, the system may not have counted or synced inventory yet. Both cases must be handled differently.

If a middle name is an empty string, the customer may have explicitly confirmed having no middle name. If `NULL`, the information may simply not have been supplied yet. Do not automatically treat them identically if business rules need to tell them apart.

## 3. Three-Valued Logic in SQL

Many programming languages use two-valued logic: `TRUE` or `FALSE`. SQL uses three-valued logic whenever expressions can involve `NULL`:

- **`TRUE`:** condition is confirmed true.
- **`FALSE`:** condition is confirmed false.
- **`UNKNOWN`:** insufficient information to determine true or false.

### 3.1. Comparing Against `NULL`

Suppose `discount_rate` can be `NULL`:

```sql
SELECT
    10 > 5 AS known_true,
    10 < 5 AS known_false,
    NULL > 5 AS unknown_result;
```

In PostgreSQL, `unknown_result` displays as `NULL`. Conditions involving `NULL` typically yield `UNKNOWN`.

### 3.2. `AND` and `OR` with `UNKNOWN`

Key truth-table rules:

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| TRUE | FALSE | FALSE | TRUE |

Example:

```sql
SELECT
    TRUE AND NULL AS true_and_unknown,
    FALSE AND NULL AS false_and_unknown,
    TRUE OR NULL AS true_or_unknown,
    FALSE OR NULL AS false_or_unknown;
```

This explains why conditions combining multiple nullable columns may omit rows an author expected to see.

### 3.3. `WHERE` Keeps Only Rows Evaluating to `TRUE`

In a `WHERE` clause, rows are kept only when the condition evaluates to `TRUE`. Rows evaluating to `FALSE` or `UNKNOWN` are filtered out.

Example:

```sql
SELECT customer_id, credit_limit
FROM customers
WHERE credit_limit > 100000;
```

If `credit_limit` is `NULL`, the comparison produces `UNKNOWN` and the row is excluded. This does not mean the limit is `0` or less than `100000`; it only means there is no value to evaluate the condition.

If business logic wants to include rows without a limit yet, state it explicitly:

```sql
SELECT customer_id, credit_limit
FROM customers
WHERE credit_limit > 100000
   OR credit_limit IS NULL;
```

### 3.4. `NOT` Does Not Turn `UNKNOWN` Into `TRUE`

```sql
SELECT
    NOT TRUE AS not_true,
    NOT FALSE AS not_false,
    NOT NULL AS not_unknown;
```

`NOT UNKNOWN` remains `UNKNOWN`. Therefore:

```sql
SELECT *
FROM customers
WHERE NOT (credit_limit > 100000);
```

does not retrieve rows where `credit_limit IS NULL`. If you want values not exceeding the threshold along with missing data, write the condition explicitly:

```sql
SELECT *
FROM customers
WHERE credit_limit <= 100000
   OR credit_limit IS NULL;
```

### 3.5. `NOT IN` and `NULL`

A subtle bug occurs when using `NOT IN` with a subset containing `NULL`:

```sql
SELECT 10 NOT IN (1, 2, NULL);
```

The result is `UNKNOWN`, not `TRUE`. Consequently, an exclusion query may return zero rows unexpectedly if the subquery yields a `NULL`.

Example:

```sql
SELECT c.customer_id
FROM customers c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers b
);
```

If `blocked_customers.customer_id` contains `NULL`, the condition can evaluate to `UNKNOWN` for non-matching IDs. Use `NOT EXISTS` instead:

```sql
SELECT c.customer_id
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers b
    WHERE b.customer_id = c.customer_id
);
```

Clarify intended semantics and ensure join keys are handled properly. If keys are nullable on both sides, matching conditions may require extra business logic.

## 4. `NULL` in Expressions and Aggregations

### 4.1. Arithmetic Operations

Standard arithmetic with `NULL` generally produces `NULL`:

```sql
SELECT
    100 + NULL AS addition,
    100 * NULL AS multiplication,
    NULL / 2 AS division;
```

If tax is unknown, `subtotal + tax` cannot be concluded as the complete total. Substituting `0` for tax may make a report look complete while misstating its meaning.

### 4.2. `COUNT(*)` vs. `COUNT(column)`

`COUNT(*)` counts every row. `COUNT(column)` counts only rows where the column expression is non-`NULL`.

```sql
SELECT
    COUNT(*) AS all_customers,
    COUNT(phone) AS customers_with_phone,
    COUNT(*) FILTER (WHERE phone IS NULL) AS customers_without_phone
FROM customers;
```

If `NULL` were replaced with the string `'UNKNOWN'`, `COUNT(phone)` would count those rows as having a value. Reports on the percentage of customers with phone numbers would be wrong.

### 4.3. `SUM`, `AVG`, `MIN`, and `MAX`

Standard aggregate functions like `SUM`, `AVG`, `MIN`, and `MAX` ignore `NULL` inputs. If no non-`NULL` inputs exist, the result is usually `NULL`; `COUNT` returns `0`.

```sql
SELECT
    COUNT(discount_rate) AS known_discount_count,
    SUM(discount_rate) AS total_discount_rate,
    AVG(discount_rate) AS average_discount_rate
FROM promotions;
```

`AVG` averages over non-`NULL` values. If `NULL` genuinely means "not yet surveyed", this may be right. If business rules treat missing data as `0`, make that decision explicitly rather than substituting accidentally.

### 4.4. `COALESCE` Is Useful, Not a Universal Cure for `NULL`

`COALESCE` returns the first non-`NULL` argument:

```sql
SELECT
    customer_id,
    COALESCE(display_name, full_name) AS name_to_display
FROM customers;
```

This fits when the UI has an explicit fallback rule. However:

```sql
SELECT AVG(COALESCE(discount_rate, 0))
FROM promotions;
```

differs from:

```sql
SELECT AVG(discount_rate)
FROM promotions;
```

The first query treats every unknown discount as `0` and includes it in the denominator. The second averages only known discounts. Choosing between them is a business decision, not just a syntax choice.

## 5. `NULL` in `JOIN`s and Matching Conditions

### 5.1. Equality `JOIN` Does Not Match `NULL` to `NULL`

```sql
SELECT *
FROM customers c
JOIN customer_preferences p
    ON c.customer_id = p.customer_id;
```

If the join key on one side is `NULL`, `=` evaluates to `UNKNOWN` and the rows do not match. Two `NULL` values do not match each other in a standard equality join either.

Primary keys normally disallow `NULL`, so primary join keys should be clearly defined. When a referencing column is nullable because a relationship is optional, having no child row is distinct from having a child row with a nullable field.

### 5.2. `LEFT JOIN` and `NULL`s Generated from Missing Matches

```sql
SELECT
    c.customer_id,
    p.preference_id,
    p.language
FROM customers c
LEFT JOIN customer_preferences p
    ON p.customer_id = c.customer_id;
```

If a customer has no `preferences` row, columns from `p` come back as `NULL`. This does not prove a `preferences` record exists with `language = NULL`; it may mean no matching row was found.

To distinguish the two cases, check a right-table key declared `NOT NULL`, such as `p.preference_id IS NULL`, to identify the absence of a matching row.

### 5.3. `WHERE` Conditions Can Turn a `LEFT JOIN` Into an `INNER JOIN`

```sql
SELECT c.customer_id, p.language
FROM customers c
LEFT JOIN customer_preferences p
    ON p.customer_id = c.customer_id
WHERE p.language = 'vi';
```

The `WHERE` clause filters out rows lacking preferences because `p.language = 'vi'` evaluates to `UNKNOWN` when `p` has no row. To keep all customers while joining only Vietnamese preferences, place the condition in `ON`:

```sql
SELECT c.customer_id, p.language
FROM customers c
LEFT JOIN customer_preferences p
    ON p.customer_id = c.customer_id
   AND p.language = 'vi';
```

Condition placement changes query semantics.

## 6. `NULL` in Constraints and Indexes

### 6.1. `NOT NULL`

If a field is mandatory, use `NOT NULL`:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0)
);
```

Do not rely solely on the UI to require user input. Database constraints protect data from all clients, batch imports, and background tasks.

### 6.2. `CHECK` and `UNKNOWN`

In PostgreSQL, a `CHECK` constraint passes if the expression evaluates to `TRUE` or `NULL`/`UNKNOWN`. Therefore:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    age INTEGER CHECK (age >= 18)
);
```

permits `age = NULL`, because `NULL >= 18` is `UNKNOWN` and `CHECK` does not reject it. If age is mandatory, specify:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    age INTEGER NOT NULL CHECK (age >= 18)
);
```

`CHECK` validates the value domain; `NOT NULL` enforces presence. The two constraints serve different purposes.

### 6.3. `UNIQUE` and `NULL`

By default in PostgreSQL, `UNIQUE` permits multiple rows with `NULL` in the constrained column because `NULL` is not considered equal to another `NULL` under default unique constraint semantics.

```sql
CREATE TABLE contacts (
    contact_id BIGINT PRIMARY KEY,
    external_reference TEXT UNIQUE
);
```

Multiple rows with `external_reference IS NULL` are allowed, while duplicate non-`NULL` references are rejected.

Starting in PostgreSQL 15, you can declare `UNIQUE NULLS NOT DISTINCT` to treat `NULL`s as equal for uniqueness purposes:

```sql
CREATE TABLE optional_codes (
    row_id BIGINT PRIMARY KEY,
    external_code TEXT UNIQUE NULLS NOT DISTINCT
);
```

In that case, at most one row with `external_code IS NULL` is permitted. Use this only when business rules truly demand it; check your running PostgreSQL version. Other DBMSs may have different `UNIQUE` semantics with `NULL`.

### 6.4. Multi-Column `UNIQUE`

Example:

```sql
CREATE TABLE user_contacts (
    user_id BIGINT NOT NULL,
    contact_type TEXT NOT NULL,
    contact_value TEXT,
    UNIQUE (user_id, contact_type, contact_value)
);
```

Under PostgreSQL's default semantics, rows with `contact_value IS NULL` will not be treated as duplicates merely because the other two columns match. If each user may have only one unknown contact per type, design an appropriate constraint such as a partial unique index:

```sql
CREATE UNIQUE INDEX one_missing_contact_per_type
ON user_contacts (user_id, contact_type)
WHERE contact_value IS NULL;
```

Meanwhile, actual values are protected by a corresponding unique constraint or index. Do not use a fake string `'UNKNOWN'` to bypass uniqueness rules.

### 6.5. `FOREIGN KEY` and `NULL`

A nullable foreign key can represent an optional relationship:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    assigned_employee_id BIGINT REFERENCES employees(employee_id)
);
```

When `assigned_employee_id` is `NULL`, default `MATCH SIMPLE` does not require matching an employee row. If mandatory, add `NOT NULL`. To distinguish "unassigned" from "no employee needed", add an explicit business status.

Do not use `0` as a fake employee ID to represent unassigned. That often requires inserting a dummy employee row, skews reports, and creates bogus joins.

## 7. What Is a Sentinel Value?

A sentinel value is a special reserved value used to indicate a state outside normal domain values. Examples:

| Data Type | Common Sentinel | Designer's Intent |
|---|---|---|
| Quantity | `-1` | Unknown quantity |
| Price | `0` | Price not set yet |
| ID | `0` or `-1` | Unassigned object |
| Text | `'UNKNOWN'`, `'N/A'`, `'?'` | Unknown or not applicable |
| Date | `1900-01-01`, `1970-01-01` | No date yet |
| Boolean | `false` | Status not yet determined |
| Coordinates | `0, 0` | No location |

Sentinels are not always wrong. A protocol may reserve a special out-of-band code outside valid domain values. However, in business data models, using sentinels without an explicit contract creates ambiguity and forces every client to remember hidden conventions.

### 7.1. Sentinels Erase a Valid Value

If `0` means both "free" and "price unknown", the system cannot distinguish the two cases.

Example:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    price NUMERIC(12, 2) NOT NULL DEFAULT 0
);
```

If `0` means "not yet entered", free products will be reported as unpriced. If `0` is a real price, the system cannot tell which products remain unpriced.

A better design might be:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    price NUMERIC(12, 2),
    price_status TEXT NOT NULL
        CHECK (price_status IN ('PENDING', 'SET', 'NOT_APPLICABLE')),
    CHECK (
        (price_status = 'SET' AND price IS NOT NULL AND price >= 0)
        OR
        (price_status IN ('PENDING', 'NOT_APPLICABLE') AND price IS NULL)
    )
);
```

Here `0` is a valid price when `price_status = 'SET'`; unpriced or not-applicable cases have dedicated statuses. Use this pattern when business logic genuinely needs to distinguish these three states.

### 7.2. Sentinels Corrupt Statistics

Suppose an employees table uses `salary = -1` to indicate salary not yet entered. Query:

```sql
SELECT AVG(salary)
FROM employees;
```

includes `-1` in the average. Replacing with `NULL` lets `AVG` ignore unknown values:

```sql
SELECT AVG(NULLIF(salary, -1))
FROM employees;
```

`NULLIF` can help translate sentinels when reading legacy data, yet this is only a temporary compatibility step. Verify that `-1` can never be a valid domain value before applying it.

### 7.3. Sentinels Corrupt Filter Conditions

If `1900-01-01` is used for "unknown termination date", the query:

```sql
SELECT *
FROM employees
WHERE termination_date < DATE '2020-01-01';
```

treats every employee with an unknown termination date as having left in 1900. HR reports, tenure metrics, and historical analytics will all be wrong.

If the column is nullable, `termination_date < DATE '2020-01-01'` naturally excludes `NULL` because it evaluates to `UNKNOWN`. When active employees should be included, write the business condition explicitly.

### 7.4. Sentinels Create Fake Links and Break Constraints

If `assigned_employee_id = 0` represents unassigned, issues occur:

- Creating a fake employee ID `0` just to satisfy a `FOREIGN KEY`.
- Reports counting employee ID `0` as a real person.
- `JOIN`s producing a fake employee row.
- Every application having to remember ID `0` is not a normal identifier.

If a relationship is optional, `NULL` is usually cleaner. If multiple states exist, use an explicit status.

### 7.5. Sentinels Force Every Client to Know Hidden Conventions

One application treats `'N/A'` as missing while another treats it as a real customer name. One report filters `price > 0` and accidentally excludes free items. An ETL job treats `-1` as a valid quantity.

Conventions omitted from schemas or contracts are easily forgotten. Sentinels therefore create cross-system bugs that are hard to detect.

## 8. Distinguishing Different Missing-Data States

`NULL` can be a reasonable storage choice, yet a nullable column does not explain why the value is missing.

Common states:

| Business State | Meaning | Potentially Suitable Representation |
|---|---|---|
| Unknown | True value is unknown | Nullable column; add reason if needed |
| Not provided | User has not provided it | `NULL` + source status |
| Not collected | System has not collected it | `NULL` + `collection_status` |
| Pending | Waiting on a determination process | Explicit workflow status |
| Not applicable | Attribute does not apply | Explicit status or appropriate modeling |
| Withheld | Value exists but is not disclosed | Explicit status/permission, do not pretend data does not exist |
| No related record | No relationship or child line | No related row; nullable FK if optional relationship |
| Empty by choice | User intentionally left it blank | Empty string only when empty is a meaningful value |

Not every system needs to distinguish all these states. Only add extra statuses when workflows or business decisions rely on them.

### 8.1. Using Status/Reason When Reasons Must Be Distinguished

Example birth date information:

```sql
CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY,
    birth_date DATE,
    birth_date_status TEXT NOT NULL
        CHECK (
            birth_date_status IN (
                'KNOWN',
                'NOT_PROVIDED',
                'WITHHELD',
                'NOT_APPLICABLE'
            )
        ),
    CHECK (
        (birth_date_status = 'KNOWN' AND birth_date IS NOT NULL)
        OR
        (birth_date_status <> 'KNOWN' AND birth_date IS NULL)
    )
);
```

Constraints guarantee:

- If status is `KNOWN`, `birth_date` must have a value.
- If status is anything other than `KNOWN`, `birth_date` must be `NULL`.

Evaluate whether `WITHHELD` should be stored in a table broadly readable by many consumers. If a status leaks sensitive facts, enforce proper access control. Statuses never replace authorization.

### 8.2. Using a Child Table When an Attribute Has Its Own Workflow

If a customer can have multiple phone numbers, each with a type, verification status, and effective timestamps, do not create `phone1`, `phone2`, `phone3` and fill empty slots with fake strings.

You can model:

```sql
CREATE TABLE customer_phones (
    phone_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    phone_number TEXT NOT NULL,
    phone_type TEXT NOT NULL,
    verified_at TIMESTAMPTZ,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE
);
```

If a customer has no phone number yet, there is simply no row in the child table. `verified_at IS NULL` can denote an unverified number, while zero rows means no number recorded. Both concepts stay cleanly separated.

### 8.3. When Should `DEFAULT` Be Used?

`DEFAULT` fits when a default value carries real business meaning, such as a new import job starting in `PENDING` or initial retry count `0`.

```sql
CREATE TABLE import_jobs (
    job_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'PENDING',
    retry_count INTEGER NOT NULL DEFAULT 0
        CHECK (retry_count >= 0)
);
```

Here `PENDING` and `0` are genuine workflow states/values. `DEFAULT` should not be used to turn unknown data into a fake value merely to avoid `NULL`.

## 9. Common SQL Mistakes with `NULL`

### 9.1. Using `= NULL`

Wrong:

```sql
SELECT *
FROM customers
WHERE phone = NULL;
```

Correct:

```sql
SELECT *
FROM customers
WHERE phone IS NULL;
```

### 9.2. Using `COALESCE` to Turn All Missing Values Into `0`

Can distort reports:

```sql
SELECT SUM(COALESCE(discount_amount, 0))
FROM order_items;
```

If `NULL` means discount has not been calculated yet, the calculation may report it as zero discount. Decide whether missing data counts as `0` by business rules or must be reported separately.

### 9.3. Using `NOT IN` with a Subquery Containing `NULL`

Unsafe if the subset can contain `NULL`:

```sql
SELECT *
FROM products p
WHERE p.product_id NOT IN (
    SELECT product_id
    FROM discontinued_products
);
```

Write using `NOT EXISTS` to avoid the effect of `NULL` in the subset:

```sql
SELECT *
FROM products p
WHERE NOT EXISTS (
    SELECT 1
    FROM discontinued_products d
    WHERE d.product_id = p.product_id
);
```

### 9.4. Comparing Two Nullable Values

To compare two values under the rule "equal even if both are `NULL`", PostgreSQL provides:

```sql
SELECT
    NULL IS NOT DISTINCT FROM NULL AS both_missing_equal,
    10 IS NOT DISTINCT FROM NULL AS one_missing;
```

`IS NOT DISTINCT FROM` returns `TRUE` if both values are equal or both are `NULL`; it yields `TRUE`/`FALSE` instead of `UNKNOWN`. Its inverse is `IS DISTINCT FROM`.

Use it when business semantics truly consider two missing values equivalent in comparison. Do not blindly replace `=` everywhere.

### 9.5. Ordering `NULL` in `ORDER BY`

In PostgreSQL, `NULL` sorts last under `ASC` and first under `DESC` by default. You can specify explicitly:

```sql
SELECT customer_id, birth_date
FROM customers
ORDER BY birth_date ASC NULLS LAST;
```

This rule affects pagination and sort results. If a sort column can contain `NULL` and keyset pagination is used, the cursor predicate must handle `NULL` explicitly; do not apply simple `<` or `>` comparisons without accounting for `NULL`.

## 10. Migrating Legacy Sentinels to the Right Model

Many legacy systems have stored `-1`, `0`, `'N/A'`, or fake dates for years. Never run bulk replacement `UPDATE`s in production before verifying meaning and impact.

### 10.1. Inspect Value Distributions

Example finding sentinels in a date column:

```sql
SELECT
    termination_date,
    COUNT(*) AS row_count
FROM employees
GROUP BY termination_date
ORDER BY row_count DESC;
```

Check suspected sentinel rows:

```sql
SELECT COUNT(*) AS suspected_sentinel_rows
FROM employees
WHERE termination_date = DATE '1900-01-01';
```

Before concluding, inspect source contracts, data history, writing applications, and reports using that value. `1900-01-01` might be real data in certain domains.

### 10.2. Audit All Consumers

Locate and review:

- SQL queries and views.
- Stored procedures/functions.
- ORM mappings and validation.
- API contracts and clients.
- Reports, BI tools, and exports.
- Import/ETL jobs.
- Triggers and constraints.
- Dashboards or alerting rules.

If you change only the database without updating consumers, legacy applications may keep writing sentinels or mishandle `NULL`.

### 10.3. Prepare a Controlled Migration

A safe process:

1. Back up and verify restore capability.
2. Record row counts currently using sentinels.
3. Confirm the sentinel value is definitely invalid in the data domain.
4. Update applications to read and write the new model.
5. Add status/reason columns if business logic needs differentiation.
6. Migrate data in appropriate batches or transactions.
7. Verify constraints, indexes, and reports.
8. Reconcile before/after row counts.
9. Monitor consumers and errors post-deployment.
10. Remove legacy compatibility logic only when no clients remain.

### 10.4. Example Migrating a Sentinel to `NULL`

Suppose `-1` is confirmed never to be a valid quantity and means "not yet inventoried":

```sql
BEGIN;

UPDATE inventory
SET quantity = NULL
WHERE quantity = -1;

COMMIT;
```

Then, if `quantity` is optional, keep it nullable and add a constraint for known values:

```sql
ALTER TABLE inventory
ADD CONSTRAINT inventory_quantity_nonnegative
CHECK (quantity >= 0);
```

Because `CHECK` permits `UNKNOWN`, `quantity = NULL` still satisfies the constraint. If `quantity` must be present before selling, adding `CHECK` alone is insufficient; define the inventory state and completion workflow before setting `NOT NULL`.

### 10.5. Avoid Migrations That Erase Distinctions

If a sentinel carries multiple meanings, do not convert all occurrences to `NULL` immediately. For instance, `'N/A'` might stand for:

- Not yet collected.
- User declined to provide.
- Not applicable.
- Source data not found.

Use other sources or business rules to classify them. If evidence is insufficient, preserve the original value in a migration/audit area and mark the status as undetermined; do not invent meanings.

## 11. Testing and Monitoring Missing Data

### 11.1. Test Each State

For every nullable column, write tests for:

- Normal valid values.
- `NULL`.
- `0` or boundary values if permitted by the domain.
- Empty strings and whitespace-only strings if text.
- Legacy sentinels during migration.
- Invalid values.
- Business statuses incompatible with values.

For instance, with `birth_date_status`, test `KNOWN` + `NULL` and `NOT_PROVIDED` + a populated date; both must be rejected by constraints.

### 11.2. Monitor `NULL` Rates

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(phone) AS rows_with_phone,
    COUNT(*) FILTER (WHERE phone IS NULL) AS rows_without_phone,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE phone IS NULL)
        / NULLIF(COUNT(*), 0),
        2
    ) AS missing_phone_percent
FROM customers;
```

A sudden spike in `NULL` rates may indicate an import bug, a form omitting a field, or a broken integration. Yet a high rate does not automatically mean bad data; compare against collection targets and business expectations.

### 11.3. Monitor Sentinels and Fake Strings

You can check:

```sql
SELECT COUNT(*) AS suspicious_phone_rows
FROM customers
WHERE phone IN ('UNKNOWN', 'N/A', '?', '0');
```

Sentinel lists must be built from actual data contracts. Do not blindly search and replace every string containing "unknown"; users may have valid names or content containing that word.

### 11.4. Data Quality Rules

Add quality checks to pipelines:

- Mandatory fields must not be `NULL`.
- Optional fields must follow exact semantics.
- No sentinels outside defined domains.
- Statuses and values must stay consistent.
- Missing rates must not exceed business thresholds.
- Reports must distinguish unknown from `0`.
- Imports must log missing, mistyped, or quarantined row counts.

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `= NULL` | Condition yields `UNKNOWN`, fails to filter rows | Use `IS NULL`/`IS NOT NULL` |
| Treating `NULL` as `0` | Loses distinction between unknown and real zero | Keep `NULL` or add explicit status |
| Using `-1` for missing data | Corrupts `AVG`, `MIN`, ranges, and domains | Use `NULL` and status/reason if needed |
| Using `'UNKNOWN'` in text columns | Fake string can be treated as real data | Standardize missing states |
| Using year 1900 for unknown | Corrupts date filters and statistics | Use `NULL` or explicit status |
| Using `DEFAULT` to hide missing data | Fake value recorded as real value | Set defaults only with business meaning |
| Using `CHECK` without `NOT NULL` | `NULL` can still pass `CHECK` | Combine with `NOT NULL` when mandatory |
| Misunderstanding `UNIQUE` with `NULL` | Permits or rejects duplicates unexpectedly | Choose appropriate semantics and index |
| Using `NOT IN` when subquery has `NULL` | May return zero expected rows | Use `NOT EXISTS` or filter `NULL` deliberately |
| `COALESCE` all `NULL`s to `0` | Skewed averages and reports | Replace only when defined by business rules |
| Collapsing all missing reasons into `NULL` | Cannot tell `pending`, `withheld`, or `not applicable` apart | Add status/reason if needed |
| Migrating sentinels without auditing | May turn real data into missing | Analyze sources and consumers before migration |

## 13. Design Process for a Potentially Missing Column

### Step 1. Define the Valid Value Domain

For example, `quantity` can be `0` or greater. `0` is a valid value and must not be used as a sentinel.

### Step 2. Determine Whether the Field Is Mandatory

If every valid record must have `quantity`, use `NOT NULL` and validate inputs. If an uninventoried stage exists, model that state explicitly.

### Step 3. Define the Meaning of Missingness

Ask business stakeholders whether `unknown`, `not provided`, `not applicable`, `withheld`, or `pending` must be distinguished.

### Step 4. Choose the Model

- Nullable column when only representing absence of a value.
- Nullable + status/reason when missingness reasons matter.
- Child table when the attribute has multiple values or its own lifecycle.
- `DEFAULT` when the default is a real state.
- Never use sentinels inside the valid data domain.

### Step 5. Add Database Constraints

Use `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, and appropriate policies to protect invariants.

### Step 6. Design Queries and Reports

Use `IS NULL`, `COUNT(column)`, `COALESCE`, and semantically accurate `JOIN` conditions. Clarify whether missing data is included, excluded, or reported separately.

### Step 7. Test and Monitor

Test states, migrations, and missing rates; alert on anomalous data shifts.

## 14. Self-Check Exercises

### Exercise 1. `NULL` and `0`

An inventory table has `quantity = 0` and `quantity = NULL`.

**Question:** How do the two rows differ in meaning?

**Answer:** `0` is a known quantity of zero; `NULL` means no value is stored—perhaps not yet counted or synced. Do not assume `NULL` means out of stock.

### Exercise 2. Comparing `NULL`

What is the result of `SELECT NULL = NULL`?

**Answer:** `UNKNOWN` (PostgreSQL displays `NULL`), not `TRUE`. Use `IS NULL` to check for missing data.

### Exercise 3. `WHERE` and `UNKNOWN`

A row has `credit_limit = NULL`. Does `WHERE credit_limit > 100000` return that row?

**Answer:** No. The condition evaluates to `UNKNOWN`, and `WHERE` keeps only rows where the condition is `TRUE`.

### Exercise 4. `NOT IN`

A `NOT IN` subquery returns IDs `1`, `2`, and `NULL`.

**Question:** Why can the result be unexpectedly empty?

**Answer:** Comparing with `NULL` yields `UNKNOWN`; `NOT IN` can become `UNKNOWN` for non-matching values. Use `NOT EXISTS` with an appropriate join condition.

### Exercise 5. `COUNT`

A table has 100 customers, of whom 80 have a `phone` and 20 have `NULL`.

**Question:** What do `COUNT(*)` and `COUNT(phone)` return?

**Answer:** `COUNT(*) = 100`; `COUNT(phone) = 80`. `COUNT(column)` ignores `NULL`.

### Exercise 6. `CHECK`

Does `age INTEGER CHECK (age >= 18)` allow `NULL` in PostgreSQL?

**Answer:** Yes. The `CHECK` expression returns `UNKNOWN` when `age` is `NULL` and is treated as passing. Add `NOT NULL` if age is mandatory.

### Exercise 7. `UNIQUE`

Can a `UNIQUE` column in PostgreSQL contain multiple `NULL`s by default?

**Answer:** Yes. By default, `NULL`s are not considered duplicates for unique constraints. From PostgreSQL 15 onward, `UNIQUE NULLS NOT DISTINCT` can be used if `NULL`s should be treated as non-distinct.

### Exercise 8. Date Sentinels

A system uses `1900-01-01` for unknown termination dates.

**Question:** How does a query for employees who left before 2020 break?

**Answer:** The fake date is treated as a real date and satisfies `< 2020`. Use `NULL` or an explicit status after verifying and migrating legacy data.

### Exercise 9. `COALESCE`

A report uses `AVG(COALESCE(discount_rate, 0))`.

**Question:** How does the result differ from `AVG(discount_rate)`?

**Answer:** The first includes rows missing a discount in the average as `0`; the second ignores `NULL`. Choose according to business definition.

### Exercise 10. `LEFT JOIN`

A customer has no row in `customer_preferences`.

**Question:** Why are preference columns `NULL` in the `LEFT JOIN` result?

**Answer:** Because no right-side row matched, the database produces `NULL` for right-side columns. Inspect a `NOT NULL` key of the right table to distinguish "no row" from "row exists with a `NULL` field".

### Exercise 11. Missing-Data States

A birth date can be known, not provided, or withheld by the user.

**Question:** Is a single nullable `birth_date` column sufficient?

**Answer:** Only if the application does not need to distinguish reasons. If workflows need the reason, add a status/reason column and a constraint ensuring status matches the value.

### Exercise 12. Multiple Choice

Which design is best when `0` is a valid value yet data can also be unknown?

A. Use `0` for both cases.

B. Use `-1` for unknown even though the domain may expand.

C. Use `NULL` for unknown, keep `0` as a real value; add an explicit status if reasons for missingness must be distinguished.

D. Use the string `'UNKNOWN'` in a numeric column.

**Answer:** **C**. This design preserves the valid domain and semantics; extra statuses are added only when business rules need them.

## 15. Summary

`NULL` and sentinel values are not interchangeable ways to write "no data". `NULL` has specific semantics in SQL; a sentinel is a specific value assigned an out-of-band meaning different from its literal value.

- **`NULL` differs from `0`, empty strings, spaces, and defaults.** Preserve the distinction when business rules require it.
- **SQL uses three-valued logic.** Comparisons with `NULL` yield `UNKNOWN`; use `IS NULL`/`IS NOT NULL`.
- **`NULL` affects queries and statistics.** `WHERE`, `JOIN`, `NOT IN`, `COUNT`, `AVG`, and arithmetic expressions can yield unexpected results.
- **Constraints must be designed together.** `CHECK` can allow `UNKNOWN`; use `NOT NULL` for mandatory fields. Understand `UNIQUE` and `FOREIGN KEY` semantics with `NULL`.
- **Sentinels can corrupt data.** Fake values may overlap valid domains and skew statistics, filters, `JOIN`s, and reports.
- **Not all missing states are equal.** Add status/reason columns only when distinguishing `unknown`, `pending`, `not applicable`, `withheld`, or `not provided`.
- **Migrations require auditing and reconciliation.** Verify sentinels, audit all consumers, migrate in a controlled way, and verify post-deployment.

A sound data model preserves both the meaning of real values and the meaning of absent states. When designed cleanly from the start, queries and reports become clear, constraints protect business rules, and integrating systems never have to guess hidden conventions.

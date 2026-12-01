# Data Classification and Code-to-Label Mapping in SQL

In databases, many attributes are stored as **short codes** or **numeric values** so the system can store, validate, and process them easily. For instance, an order might have status codes `P`, `D`, `S`, `C`; total amounts might be 150,000, 650,000, or 2,400,000 VND. Report readers, however, want to see **“Pending”**, **“Paid”**, **“Shipping”**, **“Completed”**, or tiers like **“Small”**, **“Medium”**, **“Large”** instead of raw values.

Those are two familiar operations in SQL:

- **Code-to-label mapping**: converting a code with an agreed meaning into human-readable text, e.g., `'C'` → `'Completed'`.
- **Data classification / bucketing**: assigning a row to a group based on one or more conditions, e.g., total amount of 1,500,000 VND or more → `'Large'`.

The core branching construct is the **`CASE`** expression. It lets you return **a different value depending on conditions**, and because it is a SQL expression, it can appear in `SELECT`, `ORDER BY`, `GROUP BY`, conditional aggregations, and other valid places. However, as the number of codes or rules grows, **a lookup table with `JOIN`** is often more suitable than a long `CASE` expression.

This lesson belongs to the **Conditional Branching in SQL** chapter of the **Database SQL** module. Primary examples run on **PostgreSQL 15 or later**, using standalone sample data. Basic `CASE` syntax exists in many other DBMSs; certain features such as `FILTER`, casting syntax, or string concatenation may vary by dialect.

## 1. Objectives

After practicing, you will be able to:

1. Explain the difference between **source codes**, **display labels**, and **classification groups**.
2. Write both forms of `CASE`: **simple CASE** and **searched CASE**.
3. Map status codes to readable labels while still handling **NULL** and **unknown codes**.
4. Split numeric amounts into **non-overlapping** intervals, controlling boundary values accurately.
5. Prioritize certain business rules when multiple conditions can be true simultaneously.
6. Use labels/groups for filtering, sorting, counting, and aggregation.
7. Choose between `CASE`, a reference table with `JOIN`, and handling at the application layer.
8. Recognize risks such as losing source codes, overlooking NULL, untranslated labels, incomplete classification rules, and changing meaning when editing labels.

## 2. Codes, labels, and classifications are not the same data

Suppose orders have statuses stored in column `status_code`:

| Stored code | Display label | Meaning |
| --- | --- | --- |
| `P` | Pending | New order, initial processing step not yet complete |
| `D` | Paid | Payment has been recorded |
| `S` | Shipping | Order is currently in transit |
| `C` | Completed | Order is finished |
| `X` | Cancelled | Order was cancelled |
| `R` | Returned | Order return has been recorded |

A **code** is the value the system uses for logic and data relationships; a **label** expresses that code for users. For example, you can keep the code `C` unchanged while changing the label from “Completed” to “Finished”. Changing the wording does not necessarily mean changing the business status.

Conversely, saying an order belongs to the **“Medium”** or **“Large”** group is usually a **derived classification** from a rule:

| `amount_vnd` range | Group |
| --- | --- |
| From 0 to under 500,000 | Small |
| From 500,000 to under 1,500,000 | Medium |
| From 1,500,000 and above | Large |

Here, the “Medium” group is not an original code entered with the order: it is **computed from the total amount** according to agreed thresholds. If business thresholds change, the classification can change even though the order's total amount stays the same.

**Design principle:** keep the **source values** (`status_code`, `amount_vnd`) and generate **labels/groups** when needed for presentation or analysis. This lets you verify results, change display languages, and avoid losing original information.

## 3. Creating the practice dataset

Run the following SQL in a PostgreSQL session. The two temporary tables exist only within the current connection session; they do not affect data in other lessons.

~~~sql
CREATE TEMP TABLE demo_case_orders (
    order_id       INTEGER PRIMARY KEY,
    customer_id    INTEGER NOT NULL,
    ordered_on     DATE NOT NULL,
    status_code    TEXT,
    amount_vnd     NUMERIC(12, 2) NOT NULL CHECK (amount_vnd >= 0),
    region_code    TEXT,
    is_priority    BOOLEAN
);

INSERT INTO demo_case_orders
    (order_id, customer_id, ordered_on, status_code,
     amount_vnd, region_code, is_priority)
VALUES
    (1,  10, '2026-04-01', 'P',  150000,  'HN',  FALSE),
    (2,  10, '2026-04-01', 'D',  650000,  'HN',  TRUE),
    (3,  11, '2026-04-02', 'S', 1250000,  'HCM', FALSE),
    (4,  12, '2026-04-02', 'C', 2400000,  'DN',  TRUE),
    (5,  13, '2026-04-03', 'X',   85000,  NULL,  FALSE),
    (6,  11, '2026-04-04', 'C',  480000,  'HCM', FALSE),
    (7,  14, '2026-04-05', 'R',  760000,  'HN',  TRUE),
    (8,  15, '2026-04-05', NULL, 320000, 'DN',  NULL),
    (9,  16, '2026-04-06', 'Z', 1200000,  'HCM', FALSE),
    (10, 16, '2026-04-06', 'D',       0,  'HCM', FALSE),
    (11, 10, '2026-04-07', 'C',  180000,  'HN',  FALSE),
    (12, 17, '2026-04-08', 'P', 1000000,  NULL,  TRUE),
    (13, 18, '2026-04-08', 'S',  500000,  'HN',  FALSE),
    (14, 19, '2026-04-09', 'C', 1500000,  'HCM', NULL);
~~~

Inspect the data:

~~~sql
SELECT order_id, customer_id, ordered_on, status_code,
       amount_vnd, region_code, is_priority
FROM demo_case_orders
ORDER BY order_id;
~~~

The dataset has **14 orders**. Two cases are intentionally included to test error-handling in mappings:

- **Order 8:** `status_code IS NULL`, meaning the status code is missing.
- **Order 9:** `status_code = 'Z'`, a code not in the documented status list.

The `amount_vnd` values include the exact thresholds **500,000** and **1,500,000**, helping you observe classification boundary conditions. The value **0** is valid in this illustrative table, though in a real sales system you must define when an order is allowed to have a total of 0.

> If re-running in the same session, the temporary table already exists. Open a new session or drop **only the temporary table `demo_case_orders`** and recreate it. Never drop active business tables.

## 4. First form: simple CASE for code mapping

**Simple CASE** compares one expression against each listed value:

~~~sql
CASE expression
    WHEN value_1 THEN result_1
    WHEN value_2 THEN result_2
    ELSE default_result
END
~~~

Example converting `status_code` into labels:

~~~sql
SELECT
    order_id,
    status_code,
    CASE status_code
        WHEN 'P' THEN 'Pending'
        WHEN 'D' THEN 'Paid'
        WHEN 'S' THEN 'Shipping'
        WHEN 'C' THEN 'Completed'
        WHEN 'X' THEN 'Cancelled'
        WHEN 'R' THEN 'Returned'
        ELSE 'Unknown'
    END AS status_label
FROM demo_case_orders
ORDER BY order_id;
~~~

**How to read it:** SQL takes each row's `status_code` value, compares it against `'P'`, `'D'`, ..., and returns the label of the matching branch. If no branch matches, the expression takes the `ELSE` value.

| order_id | status_code | status_label |
| ---: | --- | --- |
| 1 | P | Pending |
| 2 | D | Paid |
| 3 | S | Shipping |
| 4 | C | Completed |
| 5 | X | Cancelled |
| 7 | R | Returned |
| 8 | NULL | Unknown |
| 9 | Z | Unknown |

**Strength:** concise and readable when mapping **one code** to **one label**, especially when the code set is small and stable.

**Limitation:** order 8 (**missing code**) and order 9 (**unrecognized code**) both receive “Unknown”. To distinguish those two issues, use **searched CASE** in the next section.

### What is ELSE? What happens without ELSE?

`ELSE` provides the default result when no `WHEN` branch matches. If you **omit `ELSE`**, SQL returns **NULL** for unmatched rows:

~~~sql
SELECT
    order_id,
    CASE status_code
        WHEN 'D' THEN 'Paid'
        WHEN 'C' THEN 'Completed'
    END AS selected_label
FROM demo_case_orders
ORDER BY order_id;
~~~

Orders other than `D` and `C` receive `selected_label = NULL`. SQL does not raise an error, but leaving NULL can make labels disappear in reports or get skipped by `COUNT(selected_label)`.

### Why doesn't `WHEN NULL` in simple CASE catch NULL?

Example **not to use**:

~~~sql
CASE status_code
    WHEN NULL THEN 'Missing status'
    ELSE 'Has code'
END
~~~

Simple CASE relies on equality comparison. In SQL, **`NULL = NULL` evaluates to UNKNOWN**, not TRUE, so `WHEN NULL` will not match a NULL code. To check for NULL, use **`IS NULL` in searched CASE**.

## 5. Second form: searched CASE for evaluating conditions

**Searched CASE** lets each `WHEN` branch specify a full condition:

~~~sql
CASE
    WHEN condition_1 THEN result_1
    WHEN condition_2 THEN result_2
    ELSE default_result
END
~~~

Conditions can use `=`, `<`, `>=`, `IN`, `IS NULL`, `AND`, `OR`, `EXISTS`, and other valid SQL logical expressions.

### 5.1. Distinguishing NULL from unsupported codes

~~~sql
SELECT
    order_id,
    status_code,
    CASE
        WHEN status_code IS NULL THEN 'Missing status'
        WHEN status_code = 'P' THEN 'Pending'
        WHEN status_code = 'D' THEN 'Paid'
        WHEN status_code = 'S' THEN 'Shipping'
        WHEN status_code = 'C' THEN 'Completed'
        WHEN status_code = 'X' THEN 'Cancelled'
        WHEN status_code = 'R' THEN 'Returned'
        ELSE 'Unsupported status code'
    END AS status_label
FROM demo_case_orders
ORDER BY order_id;
~~~

Now:

- **Order 8:** “Missing status”.
- **Order 9:** “Unsupported status code”.
- Orders with recognized codes: their corresponding labels.

Clearly separating **missing codes** from **out-of-catalog codes** makes data cleanup and system maintenance much more effective. A generic “Other” label may suit high-level charts, but it should not hide your ability to find anomalous data.

### 5.2. Combining multiple conditions in one branch

For example, an order is labeled **“Needs attention”** if it is **priority** or has an **amount of at least 1,500,000 VND**:

~~~sql
SELECT
    order_id,
    is_priority,
    amount_vnd,
    CASE
        WHEN is_priority IS TRUE OR amount_vnd >= 1500000
            THEN 'Needs attention'
        ELSE 'Normal'
    END AS attention_label
FROM demo_case_orders
ORDER BY order_id;
~~~

Here `is_priority` can be NULL. Writing **`IS TRUE`** makes explicit that only rows confirmed as priority satisfy the first clause. If `is_priority` is NULL while `amount_vnd >= 1500000` is TRUE, the `OR` result is still TRUE.

### CASE is an expression, not a program control-flow statement

In the examples above, `CASE ... END` **returns a single value** for each row. It differs from `IF/ELSE` control-flow statements in procedural programming languages. In a SQL query, you can place `CASE` directly in the column list:

~~~sql
SELECT
    order_id,
    CASE WHEN amount_vnd > 0 THEN 'Has amount' ELSE 'Zero amount' END
        AS amount_state
FROM demo_case_orders;
~~~

Each output row gains a derived value, while the underlying table **does not gain an `amount_state` column**.

## 6. Classifying amounts into non-overlapping intervals

Requirement:

- **Small:** from 0 to under **500,000**.
- **Medium:** from **500,000** to under **1,500,000**.
- **Large:** **1,500,000** and above.

Written with searched CASE:

~~~sql
SELECT
    order_id,
    amount_vnd,
    CASE
        WHEN amount_vnd < 500000 THEN 'Small'
        WHEN amount_vnd < 1500000 THEN 'Medium'
        ELSE 'Large'
    END AS amount_band
FROM demo_case_orders
ORDER BY amount_vnd, order_id;
~~~

**Why doesn't the second branch need `amount_vnd >= 500000` repeated?** Because branches are evaluated **in order**. Rows below 500,000 already matched the first branch; by the second branch, all remaining rows have amounts of 500,000 or more, since `amount_vnd` is declared `NOT NULL`.

If written out in full, you could use:

~~~sql
CASE
    WHEN amount_vnd >= 0 AND amount_vnd < 500000 THEN 'Small'
    WHEN amount_vnd >= 500000 AND amount_vnd < 1500000 THEN 'Medium'
    WHEN amount_vnd >= 1500000 THEN 'Large'
    ELSE 'Out of range'
END
~~~

Both approaches produce the same classification on the sample data, while the second explicitly states the **lower and upper bounds** of each interval—especially helpful when inspecting invalid data or nullable columns.

### 6.1. Values right on the boundary

| amount_vnd | First comparison that evaluates true? | Group |
| ---: | --- | --- |
| 0 | `amount_vnd < 500000` | Small |
| 499999 | `amount_vnd < 500000` | Small |
| **500000** | `< 1500000` branch | **Medium** |
| 1499999 | `< 1500000` branch | Medium |
| **1500000** | `ELSE` branch | **Large** |
| 2400000 | `ELSE` branch | Large |

Choosing `<` vs. `<=` defines the **group boundaries**. Using the wrong operator puts boundary values into the wrong bucket.

### 6.2. Overlapping rules: the first true branch is selected

Suppose you write:

~~~sql
CASE
    WHEN amount_vnd >= 500000 THEN '500k and above'
    WHEN amount_vnd >= 1500000 THEN '1.5M and above'
    ELSE 'Under 500k'
END
~~~

The second branch **can never be selected** for non-NULL data: any amount of 1,500,000 or more also satisfies the first branch. `CASE` chooses **the result of the first `WHEN` branch whose condition is TRUE**.

When rules all rely on **minimum thresholds**, you usually need to put the **highest threshold first**:

~~~sql
CASE
    WHEN amount_vnd >= 1500000 THEN 'Large'
    WHEN amount_vnd >= 500000 THEN 'Medium'
    ELSE 'Small'
END
~~~

Or keep the **ascending upper-bound** structure from the main example. What matters is that together the branches produce a **correct and complete** classification for all valid values.

## 7. Classifying when the source column contains NULL

The sample table declares `amount_vnd NOT NULL`, yet many real tables allow unknown amounts. In that case:

~~~sql
CASE
    WHEN amount_vnd < 500000 THEN 'Small'
    WHEN amount_vnd < 1500000 THEN 'Medium'
    ELSE 'Large'
END
~~~

would place **NULL into the “Large” group**: both comparisons with NULL return **UNKNOWN**, neither branch has a TRUE condition, so `ELSE` runs.

This is a very easy classification bug to miss. If a column is nullable, write:

~~~sql
CASE
    WHEN amount_vnd IS NULL THEN 'No amount'
    WHEN amount_vnd < 500000 THEN 'Small'
    WHEN amount_vnd < 1500000 THEN 'Medium'
    ELSE 'Large'
END
~~~

In searched CASE, a `WHEN` branch is selected only when it returns **TRUE**. Both **FALSE** and **UNKNOWN** move on to check the next branch. Handling NULL early prevents missing data from falling into a default bucket with the wrong business meaning.

**Do not automatically apply `COALESCE(amount_vnd, 0)`** if NULL means “amount unknown”: replacing NULL with 0 silently puts missing data into the “Small” group. Only do so when business rules explicitly define NULL as 0.

## 8. Combining multiple rules and priority order

An order can satisfy multiple criteria at once. For instance, a cancelled order worth 2 million VND would receive “Large” if only amount were checked, but an operations screen may want to prioritize **“No processing due to cancelled/returned”**.

~~~sql
SELECT
    order_id,
    status_code,
    amount_vnd,
    CASE
        WHEN status_code IN ('X', 'R')
            THEN 'Cancelled or returned'
        WHEN status_code IS NULL
            THEN 'Status unclear'
        WHEN status_code NOT IN ('P', 'D', 'S', 'C', 'X', 'R')
            THEN 'Anomalous status code'
        WHEN amount_vnd >= 1500000
            THEN 'High-value order'
        WHEN amount_vnd >= 500000
            THEN 'Medium-value order'
        ELSE 'Low-value order'
    END AS review_group
FROM demo_case_orders
ORDER BY order_id;
~~~

In this example:

- Orders **5** (`X`) and **7** (`R`) are classified by status **before** checking value.
- Order **8** with a NULL status is flagged as unclear.
- Order **9** with code `Z` is flagged as an anomalous code.
- Only orders with recognized statuses outside cancelled/returned are classified by amount.

Branch order is **business priority order**. Changing the order can put the same row into a different bucket. Document clearly why one rule precedes another, especially when a `CASE` has conditions that can be true simultaneously.

### 8.1. Do not use ELSE to mask unknown codes

Example:

~~~sql
CASE
    WHEN status_code = 'C' THEN 'Completed'
    ELSE 'Not completed'
END
~~~

Here everything other than `C`, including `NULL` and `Z`, becomes “Not completed”. That may be fine if you strictly want a **binary grouping** of “confirmed completed” vs. “not confirmed completed”. However, it is **misleading** if readers need to spot invalid codes, missing data, or distinguish “Cancelled” from “Shipping”.

A concise report label must not be mistaken for proof that source data is valid. You can display a grouped label alongside a dedicated column for data-quality issues.

## 9. Classifying with CASE differs from filtering with WHERE

`CASE` **returns a value for each row**; `WHERE` **decides which rows are kept**.

This example assigns a bucket to **every order**:

~~~sql
SELECT
    order_id,
    amount_vnd,
    CASE
        WHEN amount_vnd >= 1500000 THEN 'Large'
        WHEN amount_vnd >= 500000 THEN 'Medium'
        ELSE 'Small'
    END AS amount_band
FROM demo_case_orders
ORDER BY order_id;
~~~

The next example keeps only **orders of 500,000 VND or more**, while still generating labels:

~~~sql
SELECT
    order_id,
    amount_vnd,
    CASE
        WHEN amount_vnd >= 1500000 THEN 'Large'
        ELSE 'Medium'
    END AS amount_band
FROM demo_case_orders
WHERE amount_vnd >= 500000
ORDER BY order_id;
~~~

The `WHERE` predicate already excluded small orders, so among the remaining rows the `ELSE` branch only means “Medium”.

### 9.1. Filtering by computed labels using a CTE

In PostgreSQL and many SQL dialects, **a `SELECT` expression alias** like `amount_band` generally **cannot be referenced directly in `WHERE` at the same `SELECT` level**, because `WHERE` is logically evaluated before the `SELECT` list creates aliases. You can place the classification expression in a **CTE**:

~~~sql
WITH classified AS (
    SELECT
        order_id,
        customer_id,
        amount_vnd,
        CASE
            WHEN amount_vnd < 500000 THEN 'Small'
            WHEN amount_vnd < 1500000 THEN 'Medium'
            ELSE 'Large'
        END AS amount_band
    FROM demo_case_orders
)
SELECT order_id, customer_id, amount_vnd, amount_band
FROM classified
WHERE amount_band = 'Large'
ORDER BY amount_vnd DESC, order_id;
~~~

A CTE defines the classification **once**, allowing the outer query to reference the output column name. When only a simple threshold filter is needed, `WHERE amount_vnd >= 1500000` directly is usually simpler and clearer.

## 10. Counting and aggregating by classified groups

To see how many orders belong to each value bucket, create the buckets in a CTE and then apply `GROUP BY`:

~~~sql
WITH classified AS (
    SELECT
        order_id,
        amount_vnd,
        CASE
            WHEN amount_vnd < 500000 THEN 'Small'
            WHEN amount_vnd < 1500000 THEN 'Medium'
            ELSE 'Large'
        END AS amount_band
    FROM demo_case_orders
)
SELECT
    amount_band,
    COUNT(*) AS order_count,
    SUM(amount_vnd) AS total_amount_vnd
FROM classified
GROUP BY amount_band
ORDER BY CASE amount_band
    WHEN 'Small' THEN 1
    WHEN 'Medium' THEN 2
    WHEN 'Large' THEN 3
    ELSE 99
END;
~~~

This pattern has two steps:

1. **Classify each row** using the `CASE` formula.
2. **Aggregate rows in the same group** with `COUNT(*)` and `SUM(amount_vnd)`.

`COUNT(*)` counts rows in each group. `SUM(amount_vnd)` sums the amounts in each group. The two metrics mean different things: a group can have fewer orders yet a larger total amount.

### 10.1. Using CASE inside conditional aggregates

Not every report wants one row per status. Sometimes you want **a single row with multiple count columns**:

~~~sql
SELECT
    COUNT(*) AS all_orders,
    SUM(CASE WHEN status_code = 'C' THEN 1 ELSE 0 END)
        AS completed_orders,
    SUM(CASE WHEN status_code IN ('X', 'R') THEN 1 ELSE 0 END)
        AS cancelled_or_returned_orders,
    SUM(CASE WHEN status_code IS NULL THEN 1 ELSE 0 END)
        AS missing_status_orders,
    SUM(CASE WHEN status_code = 'Z' THEN 1 ELSE 0 END)
        AS unknown_code_orders
FROM demo_case_orders;
~~~

With the sample data:

| all_orders | completed_orders | cancelled_or_returned_orders | missing_status_orders | unknown_code_orders |
| ---: | ---: | ---: | ---: | ---: |
| 14 | 4 | 2 | 1 | 1 |

**`SUM(CASE WHEN ... THEN 1 ELSE 0 END)`** turns a condition into 1 or 0 for each row, then sums them.

Distinguish this from:

~~~sql
COUNT(CASE WHEN status_code = 'C' THEN 1 END)
~~~

This expression also counts `C` rows because unmatched rows return NULL, and `COUNT(expression)` skips NULL. However, the following is **incorrect if your goal is counting completed orders**:

~~~sql
-- Wrong intent: COUNT also counts 0, because 0 is not NULL.
COUNT(CASE WHEN status_code = 'C' THEN 1 ELSE 0 END)
~~~

`COUNT(...)` will count every row if the expression always returns 1 or 0.

### 10.2. FILTER is another PostgreSQL option

PostgreSQL also supports:

~~~sql
SELECT
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status_code = 'C')
        AS completed_orders,
    COUNT(*) FILTER (WHERE status_code IN ('X', 'R'))
        AS cancelled_or_returned_orders
FROM demo_case_orders;
~~~

The results match the conditional counts above. `FILTER` is very readable across multiple metrics, though support varies across DBMSs. `SUM(CASE ...)` is a portable pattern when writing cross-dialect SQL.

### 10.3. Filtering status before computing a monetary metric

If a reporting convention counts only `D`, `S`, and `C` orders as **eligible for sales value analysis**, filter on the source code:

~~~sql
SELECT
    SUM(CASE
        WHEN status_code IN ('D', 'S', 'C') THEN amount_vnd
        ELSE 0
    END) AS eligible_amount_vnd
FROM demo_case_orders;
~~~

The result on the sample data is **6,960,000 VND**. This is an **illustrative analytical convention**, not a rule for accounting revenue recognition. Status `R` may involve refunds; real systems must also consider payments, returns, taxes, and fees.

Aggregating on **`status_code`** avoids risks when display labels are translated or edited.

## 11. Segmenting customers from aggregated data

Sometimes classification requires **aggregating first**, rather than inspecting a single row. Example:

- **VIP:** total value of orders in statuses `D`, `S`, `C` of **2,000,000 VND** or more.
- **Loyal:** total value from **500,000 VND** to under 2,000,000 VND.
- **Basic:** at least one eligible order, with total under 500,000 VND.
- **No eligible orders:** zero orders in the counted statuses.

You cannot directly use `SUM(amount_vnd)` as a per-row attribute before grouping. Aggregate by `customer_id` in a CTE, then apply `CASE` to the result:

~~~sql
WITH customer_totals AS (
    SELECT
        customer_id,
        COUNT(*) FILTER (
            WHERE status_code IN ('D', 'S', 'C')
        ) AS eligible_order_count,
        SUM(CASE
            WHEN status_code IN ('D', 'S', 'C') THEN amount_vnd
            ELSE 0
        END) AS eligible_amount_vnd
    FROM demo_case_orders
    GROUP BY customer_id
)
SELECT
    customer_id,
    eligible_order_count,
    eligible_amount_vnd,
    CASE
        WHEN eligible_order_count = 0
            THEN 'No eligible orders'
        WHEN eligible_amount_vnd >= 2000000
            THEN 'VIP'
        WHEN eligible_amount_vnd >= 500000
            THEN 'Loyal'
        ELSE 'Basic'
    END AS customer_segment
FROM customer_totals
ORDER BY customer_id;
~~~

Examples:

- Customer **12** has completed order 4 worth **2,400,000**, so they belong to **VIP**.
- Customer **10** has orders 2 and 11 in eligible statuses totaling **830,000**, so they belong to **Loyal**.
- Customer **13** has only a cancelled order, so they belong to **No eligible orders**.
- Customer **16** has one `D` order worth **0** and one unknown-code `Z` order; under the illustrative rules, this customer is **Basic** because they have one eligible order with a total of 0.

This demonstrates an important principle: **classification is the outcome of chosen rules**, not an independent fact universal across every report. Changing the status list or amount thresholds changes customer segments.

## 12. Sorting by business order

Sorting by label name using `ORDER BY status_label` sorts alphabetically by collation, which rarely matches the desired order-processing workflow.

Suppose the required order is:

1. Pending (`P`).
2. Paid (`D`).
3. Shipping (`S`).
4. Completed (`C`).
5. Cancelled (`X`).
6. Returned (`R`).
7. Missing or unknown codes.

Map codes to a dedicated **sort rank**:

~~~sql
SELECT
    order_id,
    status_code,
    CASE status_code
        WHEN 'P' THEN 1
        WHEN 'D' THEN 2
        WHEN 'S' THEN 3
        WHEN 'C' THEN 4
        WHEN 'X' THEN 5
        WHEN 'R' THEN 6
        ELSE 99
    END AS status_sort_rank
FROM demo_case_orders
ORDER BY status_sort_rank, order_id;
~~~

Because `status_sort_rank` is a `SELECT` expression, PostgreSQL lets you reference its **alias** in `ORDER BY` at the same level. `order_id` acts as a tie-breaker so ordering within the same status stays deterministic.

**Do not use natural-language labels as business sort keys** when order must be controlled. When a lookup table exists, store the sort rank as a dedicated `sort_order` attribute.

## 13. Mapping codes with a lookup table instead of a long CASE

`CASE` works well when there are **few codes, rare changes, and only a handful of queries**. When you have many statuses, multiple languages, display ordering, validity rules, or many reports sharing them, a **lookup/reference table** is usually easier to maintain.

Create a temporary table:

~~~sql
CREATE TEMP TABLE demo_status_catalog (
    status_code TEXT PRIMARY KEY,
    label_vi    TEXT NOT NULL,
    label_en    TEXT NOT NULL,
    sort_order  INTEGER NOT NULL UNIQUE,
    eligible_for_sales BOOLEAN NOT NULL
);

INSERT INTO demo_status_catalog
    (status_code, label_vi, label_en, sort_order, eligible_for_sales)
VALUES
    ('P', 'Chờ xử lý',      'Pending',   1, FALSE),
    ('D', 'Đã thanh toán',  'Paid',      2, TRUE),
    ('S', 'Đang giao',      'Shipping',  3, TRUE),
    ('C', 'Hoàn tất',       'Completed', 4, TRUE),
    ('X', 'Đã hủy',         'Cancelled', 5, FALSE),
    ('R', 'Đã hoàn trả',    'Returned',  6, FALSE);
~~~

In the lookup table, **each code appears only once** thanks to the `PRIMARY KEY`. Column `label_vi` holds the Vietnamese label; `label_en` holds the English label; `sort_order` defines business order; `eligible_for_sales` represents the **illustrative analytical rule**.

### 13.1. JOIN to retrieve labels

~~~sql
SELECT
    o.order_id,
    o.status_code,
    s.label_vi,
    s.label_en,
    s.sort_order
FROM demo_case_orders AS o
LEFT JOIN demo_status_catalog AS s
    ON s.status_code = o.status_code
ORDER BY o.order_id;
~~~

`LEFT JOIN` preserves **all orders**. Orders whose statuses do not match the catalog still appear in the result:

- Order **8** (NULL code) matches no catalog row.
- Order **9** (code `Z`) also has no match because the catalog does not define `Z`.

When unmatched, `s.label_vi`, `s.label_en`, and `s.sort_order` are all NULL.

If you use `INNER JOIN`, those two orders **disappear from the result**, which can undercount data in reports. When the goal is **displaying and diagnosing unknown codes**, `LEFT JOIN` is usually better.

### 13.2. Using CASE to distinguish issues after JOIN

~~~sql
SELECT
    o.order_id,
    o.status_code,
    CASE
        WHEN o.status_code IS NULL THEN 'Missing status'
        WHEN s.status_code IS NULL THEN 'Unconfigured code'
        ELSE s.label_vi
    END AS status_label
FROM demo_case_orders AS o
LEFT JOIN demo_status_catalog AS s
    ON s.status_code = o.status_code
ORDER BY o.order_id;
~~~

Here `CASE` remains very useful, handling only the **exceptions**. The primary labels are maintained in the **lookup table** rather than duplicated in every query.

### 13.3. Finding invalid codes for data cleanup

~~~sql
SELECT o.order_id, o.status_code
FROM demo_case_orders AS o
LEFT JOIN demo_status_catalog AS s
    ON s.status_code = o.status_code
WHERE o.status_code IS NOT NULL
  AND s.status_code IS NULL
ORDER BY o.order_id;
~~~

The result is **order 9 with code `Z`**. The first predicate intentionally excludes missing codes; to find **both missing and unknown codes**, omit `o.status_code IS NOT NULL`.

### 13.4. When should you add a FOREIGN KEY?

In a production design, `orders.status_code` can reference `status_catalog.status_code` with a **FOREIGN KEY**, so codes absent from the catalog are rejected on write.

~~~sql
-- Illustrates the idea for a table whose data has been cleaned:
ALTER TABLE orders
ADD CONSTRAINT fk_orders_status
FOREIGN KEY (status_code)
REFERENCES status_catalog(status_code);
~~~

This snippet **only illustrates the idea using hypothetical production table names**—do not run it directly on the practice temp tables: the temp data intentionally contains code `Z`, so adding an FK would fail until bad codes are fixed or removed. A standard FOREIGN KEY also **does not forbid NULL**; if a status code is mandatory, add **NOT NULL**.

**A lookup table with an FK enforces the allowed code domain**, while `CASE` only defines how values are read. `CASE` in `SELECT` does not stop someone from inserting `'Z'` into the table.

## 14. CASE vs. lookup table: which to choose?

| Criterion | CASE in query | Lookup table + JOIN |
| --- | --- | --- |
| Small code set, rarely changes | Concise and direct | May add extra structure |
| Shared across many screens/reports | Easy to duplicate formulas | Maintains a single source of labels |
| Vietnamese/English or multiple languages | Long, hard-to-maintain CASE | Can use label columns or a translation table |
| Custom display ordering | Add CASE to produce rank | Store `sort_order` |
| Enforcing valid codes on INSERT/UPDATE | Cannot be enforced by SELECT CASE alone | Can use FOREIGN KEY |
| Frequently changing amount thresholds | Must edit SQL or application code | Can use a range configuration table with non-overlapping rules |
| Complex multi-attribute rules | Intuitive searched CASE | May need a rules table or extra logic |
| Surfacing unknown codes / NULL | ELSE and IS NULL | LEFT JOIN + check predicates |

**There is no one-size-fits-all choice.** An application might use **a lookup table for standard codes** while using **CASE for dynamic classifications**. For labels needing translation into many languages, a translation table keyed by `(status_code, language_code)` usually scales better than adding a new column per language indefinitely.

### Value-band classification table

If classification thresholds are adjusted frequently by administrators, ranges can also be stored in a table:

~~~sql
CREATE TEMP TABLE demo_amount_bands (
    band_code  TEXT PRIMARY KEY,
    label_vi   TEXT NOT NULL,
    min_value  NUMERIC(12, 2) NOT NULL,
    max_value  NUMERIC(12, 2),
    sort_order INTEGER NOT NULL UNIQUE,
    CHECK (max_value IS NULL OR min_value < max_value)
);

INSERT INTO demo_amount_bands
    (band_code, label_vi, min_value, max_value, sort_order)
VALUES
    ('SMALL',  'Nhỏ', 0,       500000,  1),
    ('MEDIUM', 'Vừa', 500000,  1500000, 2),
    ('LARGE',  'Lớn', 1500000, NULL,    3);
~~~

Convention **inclusive lower bound, exclusive upper bound**:

~~~sql
SELECT
    o.order_id,
    o.amount_vnd,
    b.band_code,
    b.label_vi
FROM demo_case_orders AS o
JOIN demo_amount_bands AS b
    ON o.amount_vnd >= b.min_value
   AND (b.max_value IS NULL OR o.amount_vnd < b.max_value)
ORDER BY o.order_id;
~~~

A range table requires governance controls so **overlapping bands or gaps are never created**. A row-level `CHECK (min_value < max_value)` alone is **not enough** to guarantee two different rows do not overlap. If two bands overlap, a single order can JOIN into **two rows**, corrupting counts or totals. Thus, a rules table gives flexibility but also demands a **rule validation process**.

## 15. Data types of CASE results

The `THEN` and `ELSE` branches of `CASE` together form **a single result column**, so the DBMS must determine a **common data type** across branches.

Reasonable example:

~~~sql
SELECT
    order_id,
    CASE
        WHEN amount_vnd >= 1500000 THEN 'Large'
        ELSE 'Not large'
    END AS amount_label
FROM demo_case_orders;
~~~

All branches return text. Example creating a rank:

~~~sql
SELECT
    order_id,
    CASE
        WHEN status_code = 'P' THEN 1
        WHEN status_code = 'D' THEN 2
        ELSE 99
    END AS sort_rank
FROM demo_case_orders;
~~~

All branches return integers. Mixing incompatible integer and text branches, such as `THEN 1 ELSE 'Unknown'`, can cause a type error or unexpected cast in PostgreSQL. Pick **one clear result type**; if you need both a numeric code and a label, return them as **two separate columns**.

### CASE does not have to return TEXT

~~~sql
SELECT
    order_id,
    CASE
        WHEN status_code IN ('D', 'S', 'C') THEN amount_vnd
        ELSE 0::NUMERIC
    END AS eligible_amount_vnd
FROM demo_case_orders;
~~~

The expression above returns **numeric values**, suitable for `SUM`/`AVG`. `CASE` can also return `BOOLEAN`, `DATE`, or other types when branches are compatible and supported by the dialect. Avoid converting results to text prematurely while calculations are still needed.

### CASE does not guarantee eliminating all expression evaluation errors

In PostgreSQL, `CASE` semantically returns the result of the first matching branch. However, **do not treat CASE as an absolute guarantee of evaluation order for all expressions**: the optimizer may pre-evaluate constant expressions or transform expressions during planning.

When you need to prevent errors like division by zero inside an expression, use safe data transformations:

~~~sql
SELECT
    order_id,
    amount_vnd / NULLIF(customer_id - 10, 0) AS ratio_demo
FROM demo_case_orders;
~~~

`NULLIF(..., 0)` turns a zero denominator into NULL, so division returns NULL instead of raising division by zero. This is purely a safe-expression example; dividing by `customer_id - 10` has no business meaning.

## 16. Performance and maintainability

`CASE` is a standard expression and usually fits inline classification in `SELECT` well. Still, how you write it can affect index usage and maintainability.

### 16.1. Filter on the source column when conditions are simple

If you only need orders of 1,500,000 VND or more:

~~~sql
SELECT order_id, amount_vnd
FROM demo_case_orders
WHERE amount_vnd >= 1500000;
~~~

is clearer than creating a label first and then filtering:

~~~sql
WITH x AS (
    SELECT
        order_id,
        amount_vnd,
        CASE WHEN amount_vnd >= 1500000
             THEN 'Large' ELSE 'Other' END AS band
    FROM demo_case_orders
)
SELECT order_id, amount_vnd
FROM x
WHERE band = 'Large';
~~~

Querying directly on `amount_vnd` can also use a standard B-tree index on the numeric column. A complex `CASE` expression in a filter predicate can make direct index exploitation harder; actual execution depends on the optimizer and data distribution.

### 16.2. Avoid duplicating a long CASE in multiple places

If the same conditional logic is repeated across `SELECT`, `GROUP BY`, `ORDER BY`, and multiple reports, the risk of **thresholds changing in one place but not another** increases. You can:

- Define the classification in a **CTE or VIEW** and reuse it.
- Move code → label mappings into a **lookup table** when codes are shared.
- Centralize thresholds in a **controlled rules table** if they change often.
- Document the business definition of each group explicitly, especially regarding NULL and boundary intervals.

For classifications used in historical reporting, decide whether reports must use **current thresholds** or **thresholds at transaction time**. A `CASE` querying with new thresholds can reclassify historical rows even though the underlying data did not change. If historical immutability is required, you may need to store **rule versions** or snapshot results under an approved policy.

### 16.3. Do not judge performance solely by SQL length

A `CASE` shorter than a `JOIN` is not guaranteed to be faster, and a `JOIN` against a lookup table is not guaranteed to be slower. Base optimization decisions on data size, indexes, reuse, query shape, and execution plans (e.g., `EXPLAIN` in PostgreSQL) on real systems.

## 17. Dialect differences

Both **simple** and **searched** `CASE` are standard SQL and supported in **PostgreSQL, MySQL, SQL Server, and SQLite**. Still, keep these points in mind:

| Topic | What to check when switching DBMSs |
| --- | --- |
| `CASE ... WHEN ... THEN ... ELSE ... END` | Core syntax is relatively portable |
| Result types | Type inference and cross-branch casting rules can differ |
| `BOOLEAN` in examples | SQL Server uses `BIT`; MySQL/SQLite represent booleans differently; `IS TRUE` is not uniform everywhere |
| `FILTER (WHERE ...)` | Supported in PostgreSQL; several other systems lack this syntax |
| Joining labels and codes with `CONCAT` | NULL handling and concatenation syntax vary by system |
| Text comparison | Collation and case sensitivity can differ |
| `LIMIT` vs. `TOP` | Row-limiting syntax differs |
| Temporary tables | Syntax, lifetime, and scope of temp tables vary |

Example replacing `FILTER` counts with `CASE` for portability:

~~~sql
SELECT
    SUM(CASE WHEN status_code = 'C' THEN 1 ELSE 0 END)
        AS completed_orders
FROM demo_case_orders;
~~~

This expression works across many RDBMSs. When writing cross-platform SQL, check the target version and data-type rules, especially for `CASE` expressions whose branches return dissimilar types.

## 18. Common mistakes

| Misconception or pattern | Consequence | How to fix |
| --- | --- | --- |
| Using `CASE status_code WHEN NULL` | Fails to detect NULL codes | Use searched CASE with `status_code IS NULL` |
| Omitting `ELSE` while expecting a default label | Unmatched codes receive NULL | Add a meaningful `ELSE`, or keep NULL intentionally and document it |
| Lumping NULL and unknown codes under “Other” | Hides source data problems | Split “Missing code” and “Unsupported code” branches |
| Putting lower threshold before higher threshold | Higher-threshold branch may never be reached | Order properly or write non-overlapping intervals |
| Using `<=` and `<` inconsistently | Exact boundary values fall into the wrong group | Define lower/upper bounds explicitly |
| Nullable column falling into ELSE “Large” | NULL is misclassified as a large number | Put an `IS NULL` branch first |
| Counting with `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)` | Counts unmatched rows too | Use `SUM(CASE ... 1 ELSE 0 END)` or `COUNT(CASE WHEN ... THEN 1 END)` |
| Sorting display labels alphabetically | Violates business processing order | Use CASE to return rank or the catalog's `sort_order` |
| Using `INNER JOIN` with lookup table for labels | Unknown/NULL codes vanish from results | Use `LEFT JOIN` when you need to retain and diagnose every row |
| Using CASE to “enforce valid codes” | CASE does not block bad codes on INSERT | Use appropriate FOREIGN KEY / CHECK constraints |
| Overlapping ranges in a value-band table | JOIN can return multiple rows for one order | Enforce non-overlapping, gap-free intervals |
| Changing labels while filtering business logic by label | Rewording a label can silently alter report meaning | Use source codes or stable business rules |
| Mixing arbitrary numeric and string branches in CASE | Type error or unintended casting | Choose a clear result type and CAST when needed |
| Duplicating rules across multiple reports | Thresholds and labels easily drift out of sync | Centralize expressions in a VIEW/CTE or rules table |

## 19. Practice exercises

Use `demo_case_orders` and `demo_status_catalog` in PostgreSQL.

1. Write a **simple CASE** mapping codes `P, D, S, C, X, R` to display labels. Determine the results for orders 8 and 9 when `ELSE = 'Unknown'`.
2. Write a **searched CASE** to separately distinguish `status_code IS NULL` and the unsupported code `Z`.
3. Classify `amount_vnd` into **Small** (under 500,000), **Medium** (500,000 to under 1,500,000), and **Large** (1,500,000 and above). Specifically verify orders whose `amount_vnd` sits right on the two boundaries.
4. Swap the order of `WHEN amount_vnd >= 500000` and `WHEN amount_vnd >= 1500000`; explain why the “Large” label can disappear.
5. Create a `review_group` label prioritizing cancelled/returned orders, then missing codes, unknown codes, and finally value buckets.
6. Use a CTE to classify each order, then **GROUP BY amount_band** to count orders and sum total amounts per group.
7. Use `SUM(CASE ...)` to separately count `C` orders, `X/R` orders, missing-status orders, and `Z`-code orders.
8. Explain why `COUNT(CASE WHEN status_code='C' THEN 1 ELSE 0 END)` does not accurately count completed orders.
9. Use `demo_status_catalog` and **LEFT JOIN** to display Vietnamese labels, English labels, and sort order; explain why orders 8 and 9 still appear.
10. Use **INNER JOIN** instead of LEFT JOIN and observe which rows disappear. Explain when INNER JOIN might be acceptable.
11. Write a query finding only orders with **codes missing from the catalog that are not NULL**.
12. Sort orders by business sequence `P → D → S → C → X → R → other`, then by `order_id`.
13. Use `SUM(CASE WHEN status_code IN ('D','S','C') THEN amount_vnd ELSE 0 END)` to compute order value under the illustrative convention, excluding `X`, `R`, `P`, NULL, and `Z`.
14. Aggregate per customer and classify into **VIP / Loyal / Basic / No eligible orders** as in section 11.
15. Create a nullable `amount_vnd` test case in a CTE or new temporary table. Compare CASE outputs **with** and **without** a `WHEN amount_vnd IS NULL` branch.
16. Add two **overlapping** value bands in a separate practice table and explain why joining to a band table can multiply rows.
17. Rewrite the completed-order count using PostgreSQL's **FILTER** and then **`SUM(CASE ...)`** to compare portability to other SQL engines.
18. Propose a status-code table design with a **PRIMARY KEY**, Vietnamese/English labels, display sort order, and a FOREIGN KEY rule from the orders table after legacy data is cleaned.

## 20. Self-check questions

**Question 1:** Can simple CASE catch `status_code IS NULL` with `WHEN NULL`?

**Answer:** **No.** Simple CASE uses equality comparison, so with NULL the result is not TRUE. Use searched CASE with `WHEN status_code IS NULL`.

**Question 2:** Does a 1,500,000 VND order fall into “Medium” or “Large” under the stated rules?

**Answer:** **Large**, because the Medium tier ends **below** 1,500,000; the Large tier includes that threshold.

**Question 3:** If there is no ELSE and no WHEN branch matches, what does CASE return?

**Answer:** **NULL**.

**Question 4:** Why must threshold-based CASE expressions pay attention to WHEN order?

**Answer:** SQL takes the result of **the first branch whose condition is TRUE**. If an earlier branch already covers later branches, those later branches are never selected.

**Question 5:** When using a lookup table, why is LEFT JOIN usually appropriate for displaying and auditing codes?

**Answer:** LEFT JOIN preserves every source row, including NULL codes or codes missing from the catalog. INNER JOIN drops unmatched rows.

**Question 6:** Does a CASE converting `'C'` to “Completed” prevent inserting code `'Z'`?

**Answer:** **No.** CASE only produces query output values. To enforce valid codes on write, use constraints or proper validation workflows.

**Question 7:** To count completed orders, is `SUM(CASE WHEN status_code='C' THEN 1 ELSE 0 END)` correct?

**Answer:** **Yes.** Each `C` order contributes 1, and every other order contributes 0.

**Question 8:** Should a localized display label be used as the join key between an orders table and a lookup table?

**Answer:** **No.** Labels are display text that can be edited or translated. Join on a stable code instead.

## 21. Core takeaways

**Data classification** applies rules to turn raw values into buckets; **code-to-label mapping** turns agreed codes into readable text. **`CASE` is the primary branching expression in SQL**: simple CASE suits fixed code-to-label mappings, while searched CASE suits general conditions, ranges, and multi-rule prioritization.

Always define **boundary thresholds**, **WHEN ordering**, **the ELSE branch**, and **handling for NULL/unknown codes** explicitly. For shared code lists, multiple languages, or frequent changes, consider **a lookup table + LEFT JOIN**; for straightforward derived rules, **CASE** is usually direct and clear. **Display labels do not replace source codes**, and generating labels in `SELECT` does not replace database constraints.

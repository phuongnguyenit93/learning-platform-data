# What NULL Represents and When Missing Values Should Be Allowed

In a sales application, a customer may not have entered a **phone number** yet, an order may **not have been delivered** yet, and a support agent may **not have verified** an address yet. If an empty phone number is stored as `0`, an unavailable delivery date as `1970-01-01`, or an unknown status as `false`, the system will fabricate assertions that are not true.

SQL provides a special marker, **`NULL`**, to represent the case where **no SQL value is known or provided for an attribute**. However, using `NULL` in the wrong place can also cause reports, comparisons, JOINs, and integrity constraints to produce unexpected results.

This lesson belongs to the **NULL and Comparisons** chapter in the **DATABASE_FUNDAMENTALS** module. This concept connects directly to the relational model, data types, keys and constraints, SQL queries, normalization, transactions, and data quality across database management systems.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the meaning of `NULL`, and distinguish it from `0`, an empty string, `FALSE`, and custom sentinel values.
2. Identify three business scenarios: **unknown**, **not yet available**, and **not applicable**.
3. Explain why ordinary comparisons with `NULL` yield **UNKNOWN** in SQL's three-valued logic.
4. Write `IS NULL`, `IS NOT NULL`, `IS DISTINCT FROM` conditions and `COALESCE`, `NULLIF`, `CASE` expressions properly.
5. Predict the effect of `NULL` on `WHERE`, `JOIN`, aggregations, and database constraints.
6. Decide which attributes should allow `NULL`, which require `NOT NULL`, and when missing-data states must be modeled as separate information.

## 2. What Does NULL Represent?

### 2.1. NULL Is a Marker for a Missing Value, Not an Ordinary Data Value

Consider a customer row:

| customer_id | full_name | phone |
|---:|---|---|
| 101 | Nguyễn An | 0901234567 |
| 102 | Trần Bình | `NULL` |

The second row states that in the `phone` column, the database **has no phone number to use**. It does **not** assert that the customer has the number `0`, has a number consisting of an empty string, or definitely does not own a phone.

`NULL` is a marker handled specially by the SQL language. It can appear in columns of many different types, but is not interpreted as a specific number, date, or string. A common term for it is *NULL marker*.

To interpret data correctly, ask: **“Missing in what sense?”** The same `NULL` can hide very different situations:

| Situation | Example | Business Meaning |
|---|---|---|
| **Unknown** | The customer's phone number is not known yet. | May be added later upon verification. |
| **Not yet available** | `delivered_at` of an order in transit. | The delivery event has not occurred yet. |
| **Not applicable** | `company_tax_code` for an individual customer when the model only stores corporate tax codes. | The attribute has no meaning for this entity type. |
| **Not provided** | The customer chose to skip an optional phone number field. | The user did not enter it; it cannot yet be concluded whether they have a number or not. |
| **Missing data due to collection error** | The event source failed to send `amount` even though the contract requires it. | This may be a data quality error, not a valid missing case. |

SQL only has **one general `NULL` marker**, so it cannot store these reasons on its own. When the reason for missing data affects workflows, decisions, or statistics, an additional status/reason field or an appropriate model design must be stored.

### 2.2. NULL Is Different from 0, Empty String, FALSE, and “N/A”

| Representation | Possible Meaning | Equivalent to `NULL`? |
|---|---|---|
| `0` | Quantity of zero, score of zero, balance of zero. | **No**; this is a specific number. |
| `''` | A string of length 0. | **No** in PostgreSQL and many DBMSs; Oracle handles empty strings in certain character types in its own way. |
| `FALSE` | Asserts that a condition is false. | **No**; lack of confirmation does not mean confirmed false. |
| `'N/A'` | A character string agreed upon by the application to mean “not applicable”. | **No**; the DBMS treats this as text unless there is a custom rule. |
| `'UNKNOWN'` | A status string defined by business logic. | **No**; it can be a valid status code. |
| `'1900-01-01'` | A specific date used as a placeholder value. | **No**; easily causes inaccurate time-based reports. |
| `NULL` | No defined SQL value at that column/expression. | Missing-value marker. |

For example, **quantity 0** is a valid and meaningful quantity: the warehouse is out of stock. **Quantity `NULL`** means there is no defined quantity in the record yet; depending on business rules, this may be an allowed case or erroneous data.

Do not replace `NULL` with `0` just because it is easier for the application to handle. When aggregating revenue or quantity, that decision turns “unknown” data into “known with certainty to be zero”.

### 2.3. Why Do the Relational Model and SQL Differ?

In the classical relational model, a tuple is described by values belonging to the domain of each attribute. SQL extends how tables work to support **`NULL`**, while introducing **three-valued logic**.

Familiar rules of two-valued logic cannot be applied mechanically. With missing data, a predicate can be **true**, **false**, or **UNKNOWN**. That is why `NULL` must be studied alongside comparisons, rather than merely as a “special value” in a table.

## 3. Three-Valued Logic: TRUE, FALSE, and UNKNOWN

### 3.1. Ordinary Comparisons with NULL

Ordinary comparison operators include `=`, `<>`, `!=` (if supported by the DBMS), `<`, `>`, `<=`, and `>=`. When one operand is `NULL`, the result of an ordinary comparison is **UNKNOWN**, even when both operands are `NULL`.

| Expression | Result in SQL |
|---|---|
| `5 = 5` | TRUE |
| `5 = 7` | FALSE |
| `5 = NULL` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL <> NULL` | UNKNOWN |
| `NULL > 0` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `5 IS NULL` | FALSE |

**Why does `NULL = NULL` not yield TRUE?** Two missing fields do not prove that they contain the same known value. SQL keeps the comparison result as UNKNOWN; when you need to check whether two expressions share the same missing-value state, use a dedicated **NULL test**.

Example in PostgreSQL:

~~~sql
SELECT
    NULL = NULL AS ordinary_equality,
    NULL IS NULL AS null_test,
    5 IS NULL AS number_is_null;
~~~

The column results are **NULL (UNKNOWN)**, **TRUE**, and **FALSE**, respectively. In comparison results, UNKNOWN is represented in SQL by the boolean `NULL` value.

### 3.2. Truth Tables for AND, OR, and NOT

Notation: **T = TRUE**, **F = FALSE**, **U = UNKNOWN**:

| A | B | A AND B | A OR B |
|---|---|---|---|
| T | T | T | T |
| T | F | F | T |
| T | U | U | T |
| F | T | F | T |
| F | F | F | F |
| F | U | F | U |
| U | T | U | T |
| U | F | F | U |
| U | U | U | U |

For negation:

| A | NOT A |
|---|---|
| T | F |
| F | T |
| U | U |

For instance:

- `FALSE AND UNKNOWN` is `FALSE` because one false condition is enough to make the entire AND false.
- `TRUE OR UNKNOWN` is `TRUE` because one true condition is enough to make the OR true.
- `NOT UNKNOWN` remains `UNKNOWN`.

In particular, the expression `x = 1 OR x <> 1` is **not always TRUE**: if `x` is `NULL`, both sides are UNKNOWN, so the result is UNKNOWN. When writing filter conditions, consider the `NULL` case separately if it is meaningful.

### 3.3. WHERE Keeps Only Rows Where the Condition Is TRUE

`WHERE` keeps a row when the condition expression evaluates to **TRUE**. Rows whose condition evaluates to **FALSE or UNKNOWN** are excluded from the result.

Suppose the `customers` table has three rows:

| customer_id | phone |
|---:|---|
| 101 | `'0901234567'` |
| 102 | `NULL` |
| 103 | `'0912345678'` |

The following statement does **not** return customer 102:

~~~sql
SELECT customer_id
FROM customers
WHERE phone <> '0901234567';
~~~

For customer 102, `NULL <> '0901234567'` is UNKNOWN and is therefore filtered out. To also include customers **without a phone number**:

~~~sql
SELECT customer_id
FROM customers
WHERE phone <> '0901234567'
   OR phone IS NULL;
~~~

When the question is *“a known phone number different from this number”*, the original condition is right; when the question is *“all customers except those with this exact number, including customers who have not declared one”*, the additional condition is needed. **Choose conditions based on business meaning**, not just syntax.

## 4. Tests and Functions for Working with NULL

The examples below use **PostgreSQL** syntax; most basic constructs also appear in many SQL DBMSs, though some operators or rules may differ.

### 4.1. IS NULL and IS NOT NULL

To check whether a column is missing a value:

~~~sql
SELECT customer_id, full_name
FROM customers
WHERE phone IS NULL;

SELECT customer_id, full_name
FROM customers
WHERE phone IS NOT NULL;
~~~

Do not use:

~~~sql
-- Semantically wrong: does not find NULL rows.
SELECT customer_id
FROM customers
WHERE phone = NULL;
~~~

The predicate `phone = NULL` yields UNKNOWN when evaluated, so it does not select the intended rows. Similarly, `phone <> NULL` is not the way to find rows that have values.

### 4.2. IS DISTINCT FROM and IS NOT DISTINCT FROM

In PostgreSQL and DBMSs that support these standard operators, two expressions can be compared in a way that **determines a TRUE or FALSE result even when NULL is present**:

| a | b | `a IS DISTINCT FROM b` | `a IS NOT DISTINCT FROM b` |
|---|---|---|---|
| 5 | 5 | FALSE | TRUE |
| 5 | 7 | TRUE | FALSE |
| 5 | NULL | TRUE | FALSE |
| NULL | NULL | FALSE | TRUE |

Example:

~~~sql
SELECT
    NULL IS NOT DISTINCT FROM NULL AS both_missing,
    5 IS DISTINCT FROM NULL AS one_missing,
    5 IS DISTINCT FROM 5 AS equal_values;
~~~

The results are **TRUE**, **TRUE**, and **FALSE**, respectively.

This operator is useful when checking **whether a value has changed** between two records, or when checking whether two missing states are treated as equivalent under a business rule. It should not be interpreted as proof that two missing values are actually equal in the outside world.

### 4.3. COALESCE: Return the First Non-NULL Value

`COALESCE(x1, x2, ...)` returns the **first non-NULL** expression in argument order. Example using fallback text for display:

~~~sql
SELECT
    customer_id,
    COALESCE(phone, 'Chưa cung cấp') AS phone_display
FROM customers;
~~~

If `phone` is `NULL`, the `phone_display` column displays `Chưa cung cấp`; the original record is **not modified**.

Depending on reporting requirements, you can also write:

~~~sql
WITH order_discounts(discount_amount) AS (
    VALUES (NULL::NUMERIC), (10::NUMERIC)
)
SELECT
    COALESCE(discount_amount, 0::NUMERIC) AS effective_discount
FROM order_discounts;
~~~

Use this example only if the business rule states that **no recorded discount is equivalent to a zero discount**. If `discount_amount` is `NULL` because **the discount has not been calculated yet**, replacing it with 0 will cause the result to be misinterpreted.

### 4.4. NULLIF: Return NULL When Two Expressions Are Equal

`NULLIF(a, b)` returns `NULL` if `a = b` is TRUE; otherwise, it returns `a`. Example:

~~~sql
SELECT
    NULLIF('', '') AS empty_to_null,
    NULLIF('0901234567', '') AS kept_phone;
~~~

This expression is appropriate when an input source treats an empty string as **not provided**, provided you confirm that this is indeed the data rule. During data ingestion:

~~~sql
-- PostgreSQL example: normalize a whitespace-only string.
SELECT NULLIF(BTRIM('   '), '') AS normalized_phone;
~~~

The result is `NULL`. However, do not automatically convert every empty string to `NULL` for fields where **an empty string has a valid meaning**.

### 4.5. CASE: Express Missing States Explicitly

`CASE` is useful for assigning labels based on business status:

~~~sql
SELECT order_id,
       CASE
           WHEN status = 'DELIVERED' THEN 'Đã giao'
           WHEN delivered_at IS NULL THEN 'Chưa có thời điểm giao'
           ELSE 'Cần kiểm tra trạng thái'
       END AS delivery_description
FROM orders;
~~~

This approach allows expressing conditions in order of priority. However, if the application already has an explicit delivery status, **do not infer business status solely from whether a column is NULL** when multiple possibilities exist such as “cancelled”, “not applicable”, or “missing data”.

## 5. How Does NULL Affect Statistics and Aggregations?

### 5.1. COUNT(*) Differs from COUNT(column)

Suppose the `survey_scores` table contains:

| respondent_id | score |
|---:|---:|
| 1 | 4 |
| 2 | 5 |
| 3 | NULL |
| 4 | 0 |

In PostgreSQL:

~~~sql
WITH survey_scores(respondent_id, score) AS (
    VALUES (1, 4), (2, 5), (3, NULL::INTEGER), (4, 0)
)
SELECT
    COUNT(*) AS total_rows,
    COUNT(score) AS answered_rows,
    COUNT(*) - COUNT(score) AS missing_scores,
    SUM(score) AS total_score,
    AVG(score::NUMERIC) AS average_answered
FROM survey_scores;
~~~

Result:

| total_rows | answered_rows | missing_scores | total_score | average_answered |
|---:|---:|---:|---:|---:|
| 4 | 3 | 1 | 9 | 3.000000… |

Reason:

- `COUNT(*)` counts **every row**, including rows where `score` is NULL.
- `COUNT(score)` counts only rows where `score IS NOT NULL`. A score of **0** is still counted.
- `SUM(score)` and `AVG(score)` ignore NULL values, while still including the value 0.
- The average here is **9 / 3 = 3**, not 9 / 4 = 2.25.

If `NULL` denotes “not answered yet”, averaging over **respondents who answered** may be correct. If a report needs the **completion rate**, it must also clearly state how an unanswered respondent is being handled.

### 5.2. SUM and AVG Over a Set Containing Only NULL

In SQL, for a set of rows where the aggregated expression contains only NULL, functions such as `SUM` and `AVG` return **NULL**, whereas `COUNT(column)` returns **0**. For a set with zero rows, `COUNT(*)` also returns 0, while `SUM` typically returns NULL.

~~~sql
WITH survey_scores(respondent_id, score) AS (
    VALUES (1, 4), (2, 5), (3, NULL::INTEGER), (4, 0)
)
SELECT
    COUNT(*) AS rows_found,
    SUM(score) AS sum_score,
    AVG(score) AS avg_score
FROM survey_scores
WHERE respondent_id = -1;
~~~

If no records satisfy the condition, `rows_found = 0`, while `sum_score` and `avg_score` are `NULL`. When a report needs to display a total of 0 if there are no rows, `COALESCE(SUM(score), 0)` can be used **if** statistical rules allow it.

### 5.3. GROUP BY, DISTINCT, and ORDER BY

When using `GROUP BY`, multiple rows with the same NULL grouping value are typically grouped into **a single NULL group**; this **differs from the comparison `NULL = NULL`** in `WHERE`.

~~~sql
SELECT region, COUNT(*) AS customers_count
FROM customers
GROUP BY region;
~~~

The result may include a `region = NULL` group representing customers **without a region**, alongside known regions. `COUNT(DISTINCT region)` in SQL does not count NULL values, whereas `SELECT DISTINCT region` can return **one NULL row** if any row is missing a region.

The sort order of NULLs can vary between DBMSs and collations. PostgreSQL allows specifying it explicitly:

~~~sql
SELECT customer_id, region
FROM customers
ORDER BY region ASC NULLS LAST;
~~~

Explicit ordering rules should be used if the placement of rows with missing data affects reports or user experience.

## 6. NULL in JOIN, IN, and NOT IN

### 6.1. INNER JOIN on Keys with NULL

With the condition `a.customer_id = b.customer_id`, rows with a `NULL` join key produce UNKNOWN and **do not match** as an equality pair in an `INNER JOIN`. If the key must be required, declare `NOT NULL` and an appropriate foreign key.

`LEFT JOIN` preserves rows from the left table even when there is no matching row on the right. Columns from the right side are returned as `NULL` when unmatched:

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id;
~~~

A right-side column being NULL after a `LEFT JOIN` may be due to **no matching row**, or because **that column is actually NULL in a matched row**. If you need to detect the absence of a row, check a right-side column guaranteed to be `NOT NULL`, usually the primary key:

~~~sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
~~~

This is an example of listing customers with no orders. Another approach that is often clearer in intent is `NOT EXISTS`.

### 6.2. WHERE on the Right Table Can Defeat a LEFT JOIN

The example below keeps only rows that matched an order with status `DELIVERED`:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'DELIVERED';
~~~

Customers without orders will be excluded because `NULL = 'DELIVERED'` is UNKNOWN. If the goal is to **keep all customers** and join only delivered orders, put the filter condition in `ON`:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'DELIVERED';
~~~

The two queries answer **two different questions**. Check the requirements before choosing where to place the condition.

### 6.3. The NOT IN Trap When the Comparison Set Contains NULL

`NOT IN` can easily produce surprises if the list or subquery contains `NULL`:

~~~sql
SELECT
    1 NOT IN (2, NULL) AS one_not_in_list,
    2 NOT IN (2, NULL) AS two_not_in_list;
~~~

In PostgreSQL, the results are `NULL` (UNKNOWN) and `FALSE`, respectively. The value 1 differs from 2, but it cannot be determined whether it differs from the unknown element.

Therefore, when finding customers **with no orders**, using `NOT EXISTS` is usually easier to reason about:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

If choosing `NOT IN (SELECT ...)`, you must clearly understand whether the subquery column **can contain NULL**. Do not arbitrarily filter out NULLs if removing them changes the meaning of the requirement.

## 7. NULL and Integrity Constraints

### 7.1. NOT NULL and PRIMARY KEY

`NOT NULL` specifies that every row must have a SQL value for the attribute:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL,
    phone       TEXT
);
~~~

In the example:

- `customer_id` is the primary key: **unique and non-NULL**.
- `full_name` and `email` are designed as required information.
- `phone` does not have `NOT NULL`, so it may be missing if business rules allow.

A `NOT NULL` column can still contain an empty string `''` in PostgreSQL. If you want to forbid empty or whitespace-only strings, an additional constraint or application-level check is required:

~~~sql
ALTER TABLE customers
ADD CONSTRAINT full_name_not_blank
CHECK (BTRIM(full_name) <> '');
~~~

`NOT NULL` only enforces **the presence of a value**; it does not by itself prove that the value is properly formatted or valid for the business domain.

### 7.2. UNIQUE and NULL

In PostgreSQL by default, a `UNIQUE` constraint allows multiple rows to have `NULL` in the same column, because missing-value markers are not treated as equal values when checking for duplicates:

~~~sql
ALTER TABLE customers
ADD CONSTRAINT unique_customer_phone UNIQUE (phone);
~~~

With this default constraint, multiple customers **who have not declared a phone number** can coexist, while two identical **non-NULL** phone numbers will be rejected as duplicates. This fits if the business rule requires “**any phone number provided must be unique**”.

`UNIQUE` behavior regarding NULL varies across DBMSs. Newer PostgreSQL versions also provide `UNIQUE NULLS NOT DISTINCT` syntax to change how NULLs are checked; use it only when it matches the business need and is supported by the version. Do not assume a DBMS's NULL rules from a generic constraint name.

### 7.3. FOREIGN KEY and NULL

If a foreign key column allows NULL, many DBMSs allow that record to **reference no** record:

~~~sql
CREATE TABLE support_tickets (
    ticket_id   BIGINT PRIMARY KEY,
    customer_id BIGINT REFERENCES customers(customer_id),
    subject     TEXT NOT NULL
);
~~~

This is useful when a support ticket can be created **before the customer is identified**. If every ticket must be linked to a customer, use:

~~~sql
customer_id BIGINT NOT NULL REFERENCES customers(customer_id)
~~~

With **composite foreign keys**, NULL handling also depends on `MATCH SIMPLE` or `MATCH FULL` options and DBMS support. Do not assume every combination containing NULL is treated the same as a single-column foreign key.

### 7.4. CHECK and UNKNOWN

In SQL, `CHECK` typically rejects a record when the condition is **FALSE**; **TRUE or UNKNOWN** conditions are accepted. Example:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    stock      INTEGER CHECK (stock >= 0)
);
~~~

If `stock` is NULL, the expression `stock >= 0` is UNKNOWN, so the `CHECK` constraint **does not by itself forbid NULL**. To require stock to always have a non-negative value:

~~~sql
CREATE TABLE products_strict (
    product_id BIGINT PRIMARY KEY,
    stock      INTEGER NOT NULL CHECK (stock >= 0)
);
~~~

This is an important example when designing **value domains and data integrity**: range constraints and non-missing constraints are two distinct requirements.

### 7.5. DEFAULT Does Not Automatically Replace Every NULL with the Default Value

In PostgreSQL, `DEFAULT` is applied when an `INSERT` statement **omits the column** or uses the `DEFAULT` keyword. If the application **explicitly sends `NULL`**, the DBMS does not automatically convert NULL into the default value:

~~~sql
CREATE TABLE jobs (
    job_id BIGINT PRIMARY KEY,
    retry_count INTEGER NOT NULL DEFAULT 0
);

-- Valid: retry_count receives the default value 0.
INSERT INTO jobs(job_id) VALUES (1);

-- Rejected: explicitly passing NULL to a NOT NULL column.
INSERT INTO jobs(job_id, retry_count) VALUES (2, NULL);
~~~

If an API can send missing values, it is necessary to clearly specify the distinction between **omitting the attribute**, **sending NULL**, and **sending the value 0**.

## 8. When Should Missing Values Be Allowed?

The `NULL` decision should stem from **business rules**, not merely from a developer wanting to simplify `INSERT` statements.

### 8.1. Cases Where Allowing NULL Should Be Considered

| Situation | Example | Reason |
|---|---|---|
| **Truly optional information** | Secondary phone number, middle name, order notes. | The record remains meaningful without this information. |
| **Value does not yet exist at the current stage** | `delivered_at` before the order is delivered. | You cannot record the timestamp of an event that has not occurred. |
| **Optional relationship** | `assigned_agent_id` on an unassigned ticket. | There may not yet be a target record to reference. |
| **Unknown yet, but record ingestion is allowed** | Customer's birth year not yet verified. | Business rules accept saving the customer first and filling it in later. |
| **Some fields do not apply to all entities** | `company_tax_code` for individual customers. | NULL can be used if the cause of absence does not need distinction; sometimes the model should be split. |

For **not applicable** fields, `NULL` is only an option when the application does not need to distinguish it from “unknown”. If this difference determines processing flows, a dedicated representation structure should exist.

### 8.2. Cases Where NOT NULL Should Usually Be Used

- **Primary identifier** of a record: the primary key must be present and unique.
- **Required foreign keys** to ensure a record belongs to an owning entity, such as an order belonging to a specific customer.
- **Core information** without which the system cannot process correctly: currency when storing multi-currency amounts, creation timestamp if it is mandatory event data, processing status with clear rules.
- **Known counts or totals** where 0 is a valid and meaningful value, such as `stock` for stocked inventory or `retry_count`.
- **Fields for integrity control** or reconciliation that business rules require to be verified before acceptance.

Not every monetary column must automatically be `NOT NULL`: a row in an **incomplete quote proposal** table might not have a price yet. However, a **finalized payment** row usually requires a valid amount and currency. Describe the **business stage and state** to define the right constraint.

### 8.3. When Multiple Reasons for Absence Must Be Distinguished, Model Them

Suppose a form asks for a tax code. If `tax_code` is NULL, operators do not know whether:

1. The customer is an individual, so it is **not applicable**;
2. The customer is a company, but **has not provided it yet**;
3. The customer provided it, and it is **pending verification**.

If workflows and reports need to distinguish these, you can add `customer_type`, `tax_code_status`, and corresponding constraints:

~~~sql
CREATE TABLE customer_tax_profiles (
    customer_id BIGINT PRIMARY KEY REFERENCES customers(customer_id),
    customer_type VARCHAR(12) NOT NULL
        CHECK (customer_type IN ('PERSON', 'COMPANY')),
    tax_code TEXT,
    tax_code_status VARCHAR(16) NOT NULL
        CHECK (tax_code_status IN ('NOT_APPLICABLE',
                                  'MISSING', 'PENDING', 'VERIFIED')),
    CHECK (
        (customer_type = 'PERSON'
          AND tax_code IS NULL
          AND tax_code_status = 'NOT_APPLICABLE')
        OR
        (customer_type = 'COMPANY'
          AND tax_code_status IN ('MISSING', 'PENDING', 'VERIFIED'))
    ),
    CHECK (tax_code_status <> 'VERIFIED' OR tax_code IS NOT NULL)
);
~~~

This is only an illustrative design. A real system needs to define rules for each status, validate tax code format, and determine whether a company is allowed to be in the “missing code” status. The takeaway is that **NULL cannot explain why a value is missing by itself**; business-significant information must be modeled.

### 8.4. Complete Example: Delivery Date Exists Only After Successful Delivery

Let us design an orders table in PostgreSQL with three statuses: `NEW`, `IN_TRANSIT`, `DELIVERED`:

~~~sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL REFERENCES customers(customer_id),
    status       VARCHAR(16) NOT NULL
                 CHECK (status IN ('NEW', 'IN_TRANSIT', 'DELIVERED')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    delivered_at TIMESTAMPTZ,
    promo_code   TEXT,
    CHECK (
        (status = 'DELIVERED' AND delivered_at IS NOT NULL)
        OR
        (status IN ('NEW', 'IN_TRANSIT') AND delivered_at IS NULL)
    ),
    CHECK (promo_code IS NULL OR BTRIM(promo_code) <> '')
);
~~~

Meaning:

- `status` and `created_at` are required to have values.
- `delivered_at` is allowed to be NULL **when the order is not yet delivered** and required to be non-NULL **when the order is delivered**; the constraint enforces both directions in this three-state model.
- `promo_code` is optional; empty/whitespace-only strings must not be used instead of NULL.
- `customer_id` must point to an existing customer.

Insert and query example:

~~~sql
INSERT INTO orders(order_id, customer_id, status, delivered_at)
VALUES
    (1001, 101, 'NEW', NULL),
    (1002, 101, 'DELIVERED', '2026-12-02 10:00:00+07');

SELECT order_id
FROM orders
WHERE delivered_at IS NULL;
~~~

The query returns `1001`, because this order does not have a delivery time yet. Storing `NULL` differs from inserting a placeholder date. When transitioning an order to `DELIVERED`, the application must update **both status and delivery timestamp** in a consistent operation:

~~~sql
-- Order 1001 first transitions to in-transit status.
UPDATE orders
SET status = 'IN_TRANSIT'
WHERE order_id = 1001
  AND status = 'NEW';

-- Only an in-transit order can be marked delivered.
UPDATE orders
SET status = 'DELIVERED',
    delivered_at = CURRENT_TIMESTAMP
WHERE order_id = 1001
  AND status = 'IN_TRANSIT';
~~~

The second `UPDATE` demonstrates the transition condition from `IN_TRANSIT` to `DELIVERED`; if order 1001 is still `NEW`, it **updates zero rows**. In the example, the first statement moves order 1001 from `NEW` to `IN_TRANSIT` so the next statement can complete. The application must check the affected row count and follow the valid business state transitions. When multiple related changes are involved, coordinate them using an appropriate **transaction**.

### 8.5. When an Optional Field Is Actually a Separate Entity

Not every attribute that allows NULL is best designed as a nullable column. If each customer can have **multiple phone numbers**, storing `phone1`, `phone2`, `phone3` with many NULLs makes the schema hard to extend. It can be split into:

~~~sql
CREATE TABLE customer_phones (
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    phone       TEXT NOT NULL,
    phone_type  VARCHAR(20) NOT NULL,
    PRIMARY KEY (customer_id, phone)
);
~~~

A customer without a phone number simply has **no rows** in `customer_phones`. This is generally better suited for **repeating** attributes. However, splitting tables does not solve every “unknown” or “not applicable” issue; statuses must still be defined according to business requirements.

## 9. Data Ingestion, Schema Changes, and Quality Control

### 9.1. Distinguishing Missing Input, NULL, and Empty String

An API sending JSON can have three forms:

~~~json
{ "customer_id": 101 }
~~~

~~~json
{ "customer_id": 101, "phone": null }
~~~

~~~json
{ "customer_id": 101, "phone": "" }
~~~

They can carry three different meanings in the API contract:

- **Missing `phone` key:** the sender did not supply the field; in partial-update APIs, this usually means **keep** the old value.
- **`phone` key with JSON `null` value:** the sender intends to represent a missing value; in an update API, this may mean **clear** the existing phone number.
- **`phone` key with string `""`:** the sender provided an empty string, which may be invalid or require normalization per the data contract.

These are **API conventions**, not automatic SQL behavior. The application must define and validate them explicitly, especially for PATCH operations.

In PostgreSQL, JSONB also distinguishes **key present** from **key absent**:

~~~sql
SELECT
    '{"phone":null}'::JSONB ? 'phone' AS key_with_json_null,
    '{}'::JSONB ? 'phone' AS key_missing;
~~~

The results are `TRUE` and `FALSE`, respectively. When extracting using certain PostgreSQL JSON operators, **a JSON null value** and **an absent key** can both become **SQL NULL**, so check key existence before deciding the meaning.

### 9.2. Converting a Nullable Column to NOT NULL

When business rules decide a piece of information must be required, do not change the schema without checking existing records. For example, to ensure the `email` column of `customers` always has a value:

~~~sql
SELECT COUNT(*) AS missing_email_rows
FROM customers
WHERE email IS NULL;
~~~

After verifying data sources and **backfilling real, business-valid values** for missing rows, only then consider:

~~~sql
ALTER TABLE customers
ALTER COLUMN email SET NOT NULL;
~~~

Setting `NOT NULL` will fail if any NULL rows remain. You also need to prepare API updates, incoming data validation, `INSERT` statements, and ingestion jobs. **Do not insert fake emails** just to bypass the constraint.

For large tables, the migration operation can affect lock duration and availability; test and choose a deployment procedure appropriate for the DBMS and system scale.

### 9.3. Measuring Data Completeness

A data quality report can calculate the missing rate:

~~~sql
SELECT
    COUNT(*) AS total_customers,
    COUNT(phone) AS customers_with_phone,
    COUNT(*) - COUNT(phone) AS customers_without_phone,
    ROUND(
        100.0 * (COUNT(*) - COUNT(phone)) / NULLIF(COUNT(*), 0),
        2
    ) AS missing_phone_percent
FROM customers;
~~~

`NULLIF(COUNT(*), 0)` avoids division by zero when the table has no rows. When there are no customers, the missing rate is **NULL**, because a percentage with a denominator of 0 is undefined; the display layer should explain this as **no data to compute rate**, rather than defaulting the rate to 0%.

The “without phone number” metric also requires context: if this field is **optional**, a high NULL count is not necessarily an error. If the field is **required for a specific customer segment**, measure the missing rate within that segment.

## 10. Common Mistakes

| Misconception | Correct Principle to Remember |
|---|---|
| “`NULL = NULL` is TRUE.” | Ordinary equality comparison yields UNKNOWN; use `IS NULL` or `IS NOT DISTINCT FROM` as needed. |
| “`phone <> '090...'` also includes rows with NULL phone.” | NULL rows yield UNKNOWN and are excluded by `WHERE`. |
| “`NULL` is the same as 0, empty string, or FALSE.” | They have different meanings; do not substitute them interchangeably. |
| “`COUNT(column)` counts all rows.” | It counts only rows where the expression is non-NULL; `COUNT(*)` counts all rows. |
| “`SUM` returns 0 when the table has no rows.” | It typically returns NULL; replace with 0 only when reporting rules allow. |
| “`CHECK(stock >= 0)` automatically forbids NULL.” | UNKNOWN is accepted in CHECK; `NOT NULL` must be added if the column is required. |
| “`DEFAULT 0` automatically turns every NULL into 0.” | PostgreSQL only applies default when the column is omitted or `DEFAULT` is used; passing NULL explicitly behaves differently. |
| “All reasons for missing data are fully represented by a single NULL.” | If you need to know why it is missing, an additional status or model structure is required. |
| “`NOT IN` is always equivalent to `NOT EXISTS`.” | When the list/subquery contains NULL, results can differ significantly. |
| “Adding `WHERE right.col = ...` after a LEFT JOIN still preserves all left rows.” | Conditions in WHERE can eliminate unmatched right-side rows. |

## 11. Self-Check Questions

**Question 1.** A survey table has `score` values: `5`, `0`, `NULL`, `3`. What are the values of `COUNT(*)`, `COUNT(score)`, and `AVG(score)`?

**Answer:** `COUNT(*) = 4`, `COUNT(score) = 3`, `AVG(score) = (5 + 0 + 3) / 3 = 8/3`. The value 0 still participates in aggregations; NULL does not participate in AVG.

**Question 2.** Why does `WHERE phone = NULL` fail to filter customers who have not entered a phone number? How do you fix it?

**Answer:** The comparison `= NULL` produces UNKNOWN and is filtered out by `WHERE`. Use `WHERE phone IS NULL`.

**Question 3.** When should the `delivered_at` column be nullable, and when must it have a value?

**Hint:** Before delivery, there is no delivery timestamp yet. When the order status is delivered, a valid timestamp is required; combine checking `status` with `delivered_at`.

**Question 4.** A company uses `tax_code = NULL` for both “no code yet” and “not a business”. If staff need to handle the two groups differently, how should the design change?

**Hint:** Add customer classification and missing-code status/reason; place appropriate constraints rather than relying solely on NULL.

**Question 5.** With `x = 1` and `y = NULL`, what do `x NOT IN (1, NULL)` and `2 NOT IN (1, NULL)` evaluate to?

**Answer:** The first expression is FALSE because 1 is found in the list; the second expression is UNKNOWN because the NULL value cannot be ruled out. In `WHERE`, neither retains the row.

**Question 6.** Why can a `phone TEXT UNIQUE` column still accept multiple NULL rows by default in PostgreSQL?

**Answer:** NULLs are treated as missing-value markers and by default are not considered duplicates under a UNIQUE constraint. Only identical known phone numbers are blocked by this constraint.

**Question 7.** You need to calculate the percentage of customers missing an email in an empty table. Why should the report display “no data” instead of 0%?

**Hint:** There is no denominator to calculate the rate; 0% implies a set of customers was observed and none lacked an email, which is a different conclusion.

## 12. Key Takeaways

1. **NULL is a SQL missing-value marker**, not the number 0, an empty string, FALSE, or a custom business code.
2. Ordinary comparisons with NULL yield **UNKNOWN**; `WHERE` keeps only TRUE conditions. Use `IS NULL`, `IS NOT NULL`, and appropriate NULL-handling comparison operators.
3. `COUNT(*)` counts every row; `COUNT(column)`, `SUM(column)`, and `AVG(column)` ignore NULL values in different ways.
4. `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, and `DEFAULT` have **different semantics** regarding NULL; you must understand the behavior of the DBMS in use.
5. **Allow NULL only when a missing value is a valid state** for the record. If the reason for absence affects business logic, model that state as structured data with explicit constraints.

# Array Types, Element Access, and Unnesting Arrays into Rows

SQL is usually taught around a **one-value-per-cell** model, placing repeating items in child table rows. However, several DBMSs support **array types** so a single column can hold multiple ordered elements: product tags, review scores, measurement series, related codes, or processing steps.

For example, product 101 has three tags:

```text
product_id = 101
tags       = ['clothing', 'blue', 'sale']
```

When working with this column, we must answer very different questions:

- **Element access:** What is the first tag? What is the last tag? Is there an element at index 0?
- **Slicing:** How do we extract the first two tags or read the array length?
- **Searching:** Does the product have the `sale` tag? Does it have at least one tag in `{blue, sport}`?
- **Unnesting into rows:** How do we turn three tags into three result rows for `JOIN`, `GROUP BY`, `COUNT`, or analytics?
- **Re-aggregating:** How do we collect multiple rows back into an array in a deterministic order?
- **Edge cases:** Are empty arrays, `NULL` arrays, `NULL` elements, and duplicate elements the same?

This lesson belongs to the **Extended Data Types** chapter of **Database SQL**. The main section uses **PostgreSQL** with true array types such as `text[]` and `integer[]`, `ARRAY[...]` constructors, element subscripting, `UNNEST`, `WITH ORDINALITY`, and `LATERAL`. Later sections compare **BigQuery, Snowflake, MySQL, SQL Server, SQLite, and Oracle**, because these engines **do not share one syntax or one indexing convention**.

> **Key takeaway:** PostgreSQL usually starts array indexes at **1**; BigQuery, Snowflake, and common JSON paths usually start at **0**. Furthermore, an array-expanding query can **drop parent rows with empty or NULL arrays** if the wrong join type is used. Never port array SQL between DBMSs by simply renaming functions.

## 1. Distinguishing SQL arrays from character strings and child tables

### 1.1. Arrays hold distinct elements

A PostgreSQL column:

```sql
tags TEXT[]
```

can hold:

```text
{'clothing','blue','sale'}
```

This is **one array value** containing three `TEXT` values, not a single comma-separated string. The database understands **elements**, **element types**, **dimensions**, and **positions**, and provides dedicated functions and operators.

Compared to storing a string:

```text
clothing,blue,sale
```

arrays avoid manually splitting strings by commas in simple cases. Whenever tags contain commas, quotes, or escape characters, string-encoded lists become error-prone.

### 1.2. SQL arrays and JSON arrays are not automatically the same

Two representations:

```sql
ARRAY['blue', 'sale']::TEXT[]
```

and:

```json
["blue", "sale"]
```

look similar in content, yet **have different data types**:

- `TEXT[]` is a PostgreSQL SQL array with `TEXT` elements.
- `JSON`/`JSONB` holds JSON structures that can mix value types, nested objects, JSON null, etc.
- Element access syntax, comparison, membership checks, indexing, and unnesting **do not fully overlap**.

Never assume `UNNEST(jsonb_column)` behaves identically to `UNNEST(text_array_column)`. PostgreSQL provides JSON functions like `jsonb_array_elements` or `jsonb_array_elements_text` for JSONB.

### 1.3. Arrays vs. child tables: choose by data relationships

A product tag list can also be stored in a normalized table:

```text
products
---------
product_id | product_name
101        | Blue Shirt

product_tags
------------
product_id | position | tag
101        | 1        | clothing
101        | 2        | blue
101        | 3        | sale
```

Arrays are convenient when lists are small, usually read alongside the parent record, and need few per-element constraints. Child tables fit better when you need foreign keys per tag, complex search and analytics, frequent per-element updates, or relational uniqueness/permissions.

**Being able to use arrays does not mean every one-to-many relationship belongs inside one column.**

## 2. PostgreSQL sample dataset

Let's create a product table with two array columns:

- `tags TEXT[]`: product tags.
- `scores INTEGER[]`: sample review scores.

Both columns allow `NULL` so we can practice distinguishing missing values from empty arrays.

### 2.1. Creating the table

```sql
CREATE TABLE product_array_lab (
    product_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    product_name TEXT NOT NULL,
    tags TEXT[],
    scores INTEGER[]
);
```

### 2.2. Loading eight products

```sql
INSERT INTO product_array_lab
    (product_id, tenant_id, product_name, tags, scores)
VALUES
    (101, 1, 'Blue Shirt',
     ARRAY['clothing', 'blue', 'sale'],
     ARRAY[5, 4, 5]),

    (102, 1, 'White Shirt',
     ARRAY['clothing', 'white'],
     ARRAY[4, 4]),

    (103, 1, 'Running Shoes',
     ARRAY['shoes', 'sport', 'sale'],
     ARRAY[5, 3, 5, 4]),

    (104, 1, 'Hat',
     '{}'::TEXT[],
     '{}'::INTEGER[]),

    (105, 2, 'Blue Bag',
     ARRAY['bag', 'blue'],
     ARRAY[NULL, 5]::INTEGER[]),

    (106, 2, 'Water Bottle',
     NULL::TEXT[],
     NULL::INTEGER[]),

    (107, 2, 'Sports Shirt',
     ARRAY['clothing', 'sport', 'sport'],
     ARRAY[4, 5]),

    (108, 2, 'Orange Shirt',
     ARRAY['clothing', 'orange'],
     ARRAY[3]);
```

### 2.3. Identifying each case

| product_id | tenant | tags | scores | Key observation |
|---:|---:|---|---|---|
| 101 | 1 | clothing, blue, sale | 5, 4, 5 | Three tags and three scores |
| 102 | 1 | clothing, white | 4, 4 | Two tags |
| 103 | 1 | shoes, sport, sale | 5, 3, 5, 4 | Four scores |
| 104 | 1 | **empty array** | **empty array** | Zero elements |
| 105 | 2 | bag, blue | **NULL**, 5 | Array contains a NULL element |
| 106 | 2 | **NULL** | **NULL** | Array column itself has no value |
| 107 | 2 | clothing, sport, sport | 4, 5 | Tag `sport` repeated twice |
| 108 | 2 | clothing, orange | 3 | Single-element score array |

The table has **8 product rows**. Expanding all `tags` by element count:

```text
101: 3
102: 2
103: 3
104: 0
105: 2
106: no array -> 0 rows on UNNEST
107: 3
108: 2
--------------------------
Total: 15 tag elements
```

Two critical cases to remember:

- `product_id = 104` has `'{}'::TEXT[]`: **an array exists with 0 elements**.
- `product_id = 106` has `tags IS NULL`: **the array value does not exist / is unknown**, which does not necessarily mean "zero tags."

## 3. Creating arrays with ARRAY[...] and element types

### 3.1. Array constructor

In PostgreSQL:

```sql
SELECT ARRAY[10, 20, 30] AS numbers;
```

Returns a three-element integer array value.

```sql
SELECT ARRAY['red', 'blue', 'green']::TEXT[] AS colors;
```

Returns a `TEXT[]` array. Casting `::TEXT[]` clarifies column type when the expression could be inferred differently by context.

### 3.2. Empty arrays need explicit types

An empty array:

```sql
SELECT '{}'::TEXT[] AS empty_tags;
```

differs from:

```sql
SELECT NULL::TEXT[] AS missing_tags;
```

When using an empty constructor `ARRAY[]`, PostgreSQL needs to know **the element type**:

```sql
SELECT ARRAY[]::INTEGER[] AS empty_scores;
```

PostgreSQL cannot always infer the exact element type of an empty constructor across all contexts.

### 3.3. Elements usually share one type

`INTEGER[]` holds integers or typed `NULL`s; `TEXT[]` holds text values. Do not assume a typed SQL array can freely mix JSON objects, numbers, strings, and heterogeneous structures the way a JSON array can.

For example, a score array:

```sql
SELECT ARRAY[5, NULL, 4]::INTEGER[] AS scores;
```

is allowed if array elements permit `NULL` in that context. Omitting `NOT NULL` on `scores INTEGER[]` applies to **the entire array column**, and `NOT NULL` on the column does not automatically forbid `NULL` elements inside the array.

### 3.4. Curly-brace literal syntax

PostgreSQL accepts array literal input:

```sql
SELECT '{blue,sale}'::TEXT[] AS tags;
```

When elements contain commas, spaces, quotes, or escapes, string literal syntax has specific quoting rules and is easy to get wrong. When writing SQL or passing values from applications, prefer **parameter binding** and `ARRAY[...]` / driver array APIs over manually building complex literal strings.

### 3.5. Building an array from a subquery

PostgreSQL allows:

```sql
SELECT ARRAY(
    SELECT p.product_id
    FROM product_array_lab AS p
    WHERE p.tenant_id = 1
    ORDER BY p.product_id
) AS tenant_1_product_ids;
```

The result is:

```text
{101,102,103,104}
```

**Element order** is guaranteed by `ORDER BY` inside the subquery. Without `ORDER BY`, never rely on incidental scan order from tables or indexes.

## 4. Element access: 1-based indexing in standard PostgreSQL arrays

With:

```sql
SELECT tags
FROM product_array_lab
WHERE product_id = 101;
```

the `tags` array is:

```text
position: 1            2       3
element:  clothing     blue    sale
```

### 4.1. Accessing elements with square brackets

```sql
SELECT
    product_id,
    tags[1] AS first_tag,
    tags[2] AS second_tag,
    tags[3] AS third_tag
FROM product_array_lab
WHERE product_id = 101;
```

Result:

| product_id | first_tag | second_tag | third_tag |
|---:|---|---|---|
| 101 | clothing | blue | sale |

For standard arrays created with `ARRAY[...]`, **the first element has index 1**, not 0.

### 4.2. Index 0 is not the first element

```sql
SELECT
    product_id,
    tags[0] AS index_zero,
    tags[1] AS index_one
FROM product_array_lab
WHERE product_id = 101;
```

On the sample array with lower bound 1:

| index_zero | index_one |
|---|---|
| `NULL` | clothing |

In PostgreSQL, out-of-bounds subscript reads on standard arrays return `NULL` rather than wrapping `tags[0]` to the first element.

### 4.3. Subscripts beyond array length

```sql
SELECT tags[99] AS tag_99
FROM product_array_lab
WHERE product_id = 101;
```

On a three-element array, this returns `NULL`. However:

> **`tags[99] IS NULL` does not prove the array contains a NULL element at position 99.**

It may simply mean **no element exists at that index**. To inspect size and bounds, use `cardinality`, `array_lower`, and `array_upper`, not value reads alone.

### 4.4. PostgreSQL does not use Python-style -1 for the last element

Many languages use `array[-1]` for the last element. For standard PostgreSQL arrays starting at 1, `tags[-1]` **does not** mean "last element."

Instead:

```sql
SELECT
    product_id,
    tags[array_upper(tags, 1)] AS last_tag
FROM product_array_lab
WHERE product_id = 101;
```

Result: `sale`.

`array_upper(tags, 1)` returns the upper bound of the first dimension when defined. For empty or `NULL` arrays, handle the fact that no bound exists.

### 4.5. Lower bounds do not always start at 1

PostgreSQL also supports arrays with custom lower bounds other than 1. For example:

```sql
WITH x AS (
    SELECT array_fill(
        7,
        ARRAY[4],
        ARRAY[-2]
    ) AS numbers
)
SELECT
    array_lower(numbers, 1) AS lower_bound,
    array_upper(numbers, 1) AS upper_bound,
    numbers[-2] AS first_actual_element,
    numbers[1] AS last_actual_element
FROM x;
```

This array holds four `7`s, yet its actual subscripts run from **-2 to 1**. Therefore:

- "First element of the array" means the element at the **actual lower bound**.
- "First position" when unnesting with ordinality does not necessarily match the **actual subscript** if the array uses a custom lower bound.
- In most applications using `ARRAY[...]`, the lower bound is 1, but never treat that as an immutable law for every PostgreSQL array.

## 5. Slicing arrays

PostgreSQL supports extracting **slices** with a colon:

```sql
SELECT
    product_id,
    tags[1:2] AS first_two_tags,
    tags[2:3] AS second_to_third
FROM product_array_lab
WHERE product_id = 101;
```

Result:

```text
first_two_tags = {clothing,blue}
second_to_third = {blue,sale}
```

### 5.1. Slicing returns an array, not a scalar

Compare:

```sql
tags[2]   -- TEXT: a single element
tags[1:2] -- TEXT[]: a subarray
```

The data type difference directly affects downstream operators and functions. Never use `tags[1:2]` as a single string when a query expects one element.

### 5.2. Out-of-bounds slices

On a three-element array, `tags[2:99]` returns the intersection between the requested slice and actual array bounds per PostgreSQL rules, rather than padding 98 `NULL` entries like a fixed vector.

Remember that arrays have **explicit bounds** and do not fabricate new elements on slice reads. When you need exact element counts, use `cardinality` or bound functions and validate data.

### 5.3. Two-dimensional arrays use similar slicing syntax

With `INTEGER[][]`, `matrix[1][2]` reads a single cell, and `matrix[1:2][1:2]` reads a submatrix. Section 14 covers accessing and expanding multidimensional arrays in detail.

## 6. NULL arrays, empty arrays, and NULL elements

These are three states **that must never be conflated**.

| Column value | Meaning | `cardinality` in PostgreSQL |
|---|---|---:|
| `NULL::TEXT[]` | No array value / list unknown | `NULL` |
| `'{}'::TEXT[]` | Array exists, with **0 elements** | 0 |
| `ARRAY[NULL]::TEXT[]` | Array has **1 element**, which is NULL | 1 |
| `ARRAY['a',NULL,'b']::TEXT[]` | Array has 3 positions, one missing value | 3 |

### 6.1. Measuring with cardinality

```sql
SELECT
    cardinality(NULL::TEXT[]) AS null_array_size,
    cardinality('{}'::TEXT[]) AS empty_array_size,
    cardinality(ARRAY[NULL]::TEXT[]) AS one_null_element_size,
    cardinality(ARRAY['a', NULL, 'b']::TEXT[]) AS mixed_array_size;
```

Result:

| null_array_size | empty_array_size | one_null_element_size | mixed_array_size |
|---|---:|---:|---:|
| `NULL` | 0 | 1 | 3 |

### 6.2. array_length is not synonymous with cardinality

```sql
SELECT
    cardinality('{}'::TEXT[]) AS num_elements,
    array_length('{}'::TEXT[], 1) AS dimension_length;
```

In PostgreSQL, for an empty array:

```text
num_elements     = 0
dimension_length = NULL
```

Therefore, never write:

```sql
WHERE array_length(tags, 1) = 0
```

expecting it to find empty arrays. `NULL = 0` never evaluates to `TRUE`.

To filter empty arrays properly:

```sql
SELECT product_id
FROM product_array_lab
WHERE cardinality(tags) = 0;
```

Result: **104**.

To filter rows where the array column itself is missing:

```sql
SELECT product_id
FROM product_array_lab
WHERE tags IS NULL;
```

Result: **106**.

### 6.3. Checking both NULL and empty when business rules equate them

Some reports treat both `NULL` and `{}` as "no tags available." Write:

```sql
SELECT product_id
FROM product_array_lab
WHERE tags IS NULL
   OR cardinality(tags) = 0
ORDER BY product_id;
```

Result: **104, 106**.

This is an **intentional business rule**. It erases the distinction between "list unknown" and "confirmed zero tags"; in ingestion systems, that distinction can be vital.

### 6.4. A NULL element does not make the whole array NULL

Product 105's `scores` is:

```text
{NULL,5}
```

```sql
SELECT
    product_id,
    scores IS NULL AS array_missing,
    cardinality(scores) AS total_positions,
    scores[1] AS first_score,
    scores[2] AS second_score
FROM product_array_lab
WHERE product_id = 105;
```

Result:

| product_id | array_missing | total_positions | first_score | second_score |
|---:|---|---:|---|---:|
| 105 | false | 2 | `NULL` | 5 |

If business rules state "review scores are always 1–5 and never NULL," a **column-level `NOT NULL` constraint** is insufficient to forbid `NULL` elements inside the array. You need write-time validation or normalization into a child table with `score NOT NULL CHECK (score BETWEEN 1 AND 5)`.

## 7. Useful functions for accessing and manipulating arrays

### 7.1. array_lower, array_upper, and array_dims

```sql
SELECT
    product_id,
    array_lower(tags, 1) AS first_subscript,
    array_upper(tags, 1) AS last_subscript,
    array_dims(tags) AS dimensions
FROM product_array_lab
WHERE product_id IN (101, 104, 106)
ORDER BY product_id;
```

For 101, standard bounds are `1` and `3`, and `array_dims(tags)` reports dimensions and bounds such as `[1:3]`. For empty arrays and `NULL`, there is no usable subscript range.

### 7.2. array_position and array_positions

```sql
SELECT
    product_id,
    array_position(tags, 'sport') AS first_sport_position,
    array_positions(tags, 'sport') AS all_sport_positions
FROM product_array_lab
WHERE product_id IN (103, 107)
ORDER BY product_id;
```

Result:

| product_id | first_sport_position | all_sport_positions |
|---:|---:|---|
| 103 | 2 | `{2}` |
| 107 | 2 | `{2,3}` |

`array_position` returns the **first matching position** or `NULL` if not found. `array_positions` returns an array of all matching positions, clearly revealing the duplicate tag in product 107.

Note that these functions have specific PostgreSQL rules for matching `NULL`; do not infer their `NULL` behavior directly from `= NULL` in `WHERE`.

### 7.3. array_append and array_prepend

```sql
SELECT
    array_append(ARRAY['blue']::TEXT[], 'sale') AS append_result,
    array_prepend('new', ARRAY['blue']::TEXT[]) AS prepend_result;
```

Results respectively:

```text
{blue,sale}
{new,blue}
```

### 7.4. Concatenating two arrays with ||

```sql
SELECT
    ARRAY['blue','sale']::TEXT[]
    || ARRAY['sport']::TEXT[] AS combined_tags;
```

Result:

```text
{blue,sale,sport}
```

Array concatenation **does not deduplicate elements**. Concatenating `{sport}` with `{sport}` produces two `sport` elements.

### 7.5. array_remove and duplicate elements

```sql
SELECT
    product_id,
    tags AS original_tags,
    array_remove(tags, 'sport') AS without_sport
FROM product_array_lab
WHERE product_id = 107;
```

Result:

```text
original_tags = {clothing,sport,sport}
without_sport = {clothing}
```

`array_remove` deletes **all elements equal to the target value**, not just the first `sport`. If you need "delete only the second position while keeping the third," transform by position rather than calling `array_remove`.

### 7.6. string_to_array and array_to_string

```sql
SELECT
    string_to_array('blue,sale,sport', ',') AS parsed,
    array_to_string(
        ARRAY['blue','sale','sport']::TEXT[],
        ','
    ) AS joined;
```

Equivalent results:

```text
parsed = {blue,sale,sport}
joined = blue,sale,sport
```

This illustrates **simple data without delimiters inside elements**. For user-entered text containing commas, quotes, or escapes, never rely on naive delimiter splitting as a lossless interchange format; use standard JSON/CSV parsers or array parameters.

## 8. Filtering products by element using ANY

PostgreSQL supports:

```sql
expression = ANY(array_expression)
```

It tests the expression against **at least one element of the array**.

### 8.1. Finding products tagged sale

```sql
SELECT product_id, product_name, tags
FROM product_array_lab
WHERE 'sale' = ANY(tags)
ORDER BY product_id;
```

Result:

| product_id | product_name |
|---:|---|
| 101 | Blue Shirt |
| 103 | Running Shoes |

You do not need to know which position `sale` occupies in the array.

### 8.2. ANY differs from checking the first element

```sql
WHERE tags[1] = 'sale'
```

checks only the **first** tag. In the sample data, 101 and 103 both have `sale` at position 3, so that expression misses them. Meanwhile:

```sql
WHERE 'sale' = ANY(tags)
```

checks **all elements** under membership semantics.

### 8.3. ANY on NULL arrays, empty arrays, and arrays containing NULL

SQL uses three-valued logic: `TRUE`, `FALSE`, and `UNKNOWN/NULL`.

For arrays:

- `'sale' = ANY('{}'::TEXT[])` is **FALSE**: no elements match.
- `'sale' = ANY(NULL::TEXT[])` yields **NULL**.
- `'sale' = ANY(ARRAY['sale', NULL]::TEXT[])` is **TRUE**, because a matching element was found.
- `'sale' = ANY(ARRAY['blue', NULL]::TEXT[])` evaluates to **NULL**: no match was found, yet comparing against the `NULL` element is unknown.

In `WHERE`, only rows evaluating to **TRUE** are kept; both `FALSE` and `NULL` are excluded.

**Never write `NOT ('sale' = ANY(tags))` assuming it selects every row without `sale`**, because `NULL` arrays or `NULL` elements evaluate to `UNKNOWN`.

### 8.4. ALL: condition must hold for every element

```sql
SELECT
    4 = ALL(ARRAY[4,4]::INTEGER[]) AS all_fours,
    4 = ALL(ARRAY[4,5]::INTEGER[]) AS one_differs,
    4 = ALL('{}'::INTEGER[]) AS empty_all;
```

Logically:

| Expression | Result |
|---|---|
| `4 = ALL(ARRAY[4,4])` | TRUE |
| `4 = ALL(ARRAY[4,5])` | FALSE |
| `4 = ALL('{}'::INTEGER[])` | TRUE by *vacuous truth* |

On an empty array, no element provides a counterexample to `ALL`, so it evaluates to true. By contrast, `ANY` on an empty array is false.

If elements include `NULL`, `ALL` can also return `UNKNOWN` when no element definitively falsifies the predicate.

### 8.5. ANY/ALL are not identical to EXISTS/NOT EXISTS

`EXISTS (SELECT 1 FROM ... )` checks **rows from a subquery**. `= ANY(tags)` checks **elements of an array value**. You can rewrite it using `UNNEST` and `EXISTS`, but keep structural and `NULL` differences clear.

Example:

```sql
SELECT p.product_id
FROM product_array_lab AS p
WHERE EXISTS (
    SELECT 1
    FROM unnest(p.tags) AS u(tag)
    WHERE u.tag = 'sale'
)
ORDER BY p.product_id;
```

Returns 101 and 103 in the sample. This helps when complex per-element predicates are needed, though it is not automatically faster than indexed array operators.

## 9. PostgreSQL array containment, subset, and overlap operators

PostgreSQL offers common array operators:

| Operator | General meaning |
|---|---|
| `a @> b` | Array `a` **contains** the elements of `b` |
| `a <@ b` | Elements of `a` are **contained in** `b` |
| `a && b` | Two arrays share **at least one common element** |
| `a = b` | Compares two arrays per PostgreSQL type/dimension/order rules |

### 9.1. Containing one tag

```sql
SELECT product_id, product_name
FROM product_array_lab
WHERE tags @> ARRAY['sale']::TEXT[]
ORDER BY product_id;
```

Result: **101 and 103**.

### 9.2. Containing two tags simultaneously

```sql
SELECT product_id
FROM product_array_lab
WHERE tags @> ARRAY['clothing', 'blue']::TEXT[]
ORDER BY product_id;
```

Result: **101**. Product 105 has `blue` but lacks `clothing`.

### 9.3. Containing at least one of two tags

```sql
SELECT product_id
FROM product_array_lab
WHERE tags && ARRAY['blue', 'sport']::TEXT[]
ORDER BY product_id;
```

Result: **101, 103, 105, 107**.

`&&` tests **non-empty overlap** between the two element sets; neither tag needs to be present exclusively or simultaneously.

### 9.4. The @> operator does not count multiplicity

Product 107 has:

```text
{clothing,sport,sport}
```

A common misconception:

```sql
SELECT
    ARRAY['sport']::TEXT[]
        @> ARRAY['sport','sport']::TEXT[] AS contains_duplicates;
```

In PostgreSQL, array **containment** does not treat duplicates as multiset counts; duplicate elements on the right **are not enforced as required multiplicity**. It is unsuitable for asking "does the array contain `sport` **at least twice**?"

To count occurrences, unnest the array:

```sql
SELECT p.product_id, COUNT(*) AS sport_count
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.tags) AS u(tag)
WHERE u.tag = 'sport'
GROUP BY p.product_id
HAVING COUNT(*) >= 2;
```

Result: **107** with `sport_count = 2`.

### 9.5. Choosing the right operator for the business question

| Question | Typical expression |
|---|---|
| Has tag `sale`? | `'sale' = ANY(tags)` or `tags @> ARRAY['sale']` |
| Has both `sale` and `blue`? | `tags @> ARRAY['sale','blue']` |
| Has `blue` or `sport`? | `tags && ARRAY['blue','sport']` |
| Has at least two `sport` elements? | `UNNEST` + `COUNT(*)`/`HAVING` |
| Tag sequence exactly equals a sample array? | Array equality `=` with matching type/dimension rules |

## 10. UNNEST: turning one array into multiple rows

### 10.1. One array, three rows

```sql
SELECT tag
FROM unnest(
    ARRAY['clothing', 'blue', 'sale']::TEXT[]
) AS x(tag);
```

Output:

| tag |
|---|
| clothing |
| blue |
| sale |

A three-element array becomes a **three-row** relation. Now standard SQL operations apply: `WHERE`, `JOIN`, `GROUP BY`, `COUNT`, `DISTINCT`, `ORDER BY`.

### 10.2. UNNEST does not guarantee final display order on its own

Arrays have element order. PostgreSQL `unnest` emits elements in array storage order; however, **a SQL result without a final `ORDER BY` must never be relied upon for guaranteed output order** once combined with joins, groupings, or optimizer rewrites.

To preserve positional order explicitly, use **`WITH ORDINALITY`** and `ORDER BY` on the ordinal column, as shown in section 11.

### 10.3. UNNEST on an empty array

```sql
SELECT tag
FROM unnest('{}'::TEXT[]) AS x(tag);
```

Returns **0 rows**.

### 10.4. UNNEST on a NULL array

```sql
SELECT tag
FROM unnest(NULL::TEXT[]) AS x(tag);
```

Also returns **0 rows** here. Note that seeing 0 rows from `UNNEST` alone cannot tell whether the source was an empty array or a `NULL` array.

### 10.5. UNNEST on an array containing NULL elements

```sql
SELECT score
FROM unnest(ARRAY[NULL, 5]::INTEGER[]) AS x(score);
```

Returns **two rows**, the first with `score = NULL` and the second with `score = 5`.

**Distinguish:**

- `UNNEST(NULL::INTEGER[])`: **0 rows**.
- `UNNEST('{}'::INTEGER[])`: **0 rows**.
- `UNNEST(ARRAY[NULL]::INTEGER[])`: **1 row holding NULL**.

If you run `COUNT(*)` after unnesting, the `NULL` element row is counted. `COUNT(score)` counts only non-NULL `score` values.

## 11. WITH ORDINALITY: preserving element position when unnesting

### 11.1. Adding a position column

```sql
SELECT
    u.tag,
    u.position
FROM unnest(
    ARRAY['clothing','blue','sale']::TEXT[]
) WITH ORDINALITY AS u(tag, position)
ORDER BY u.position;
```

Result:

| tag | position |
|---|---:|
| clothing | 1 |
| blue | 2 |
| sale | 3 |

`WITH ORDINALITY` appends a **1, 2, 3, ...** counter per expanded element in PostgreSQL.

### 11.2. Ordinality is not always the actual subscript

For standard arrays indexed `1..N`, `position` matches those subscripts. Yet PostgreSQL allows **lower bounds other than 1**, as seen in the `array_fill` example in section 4.

`WITH ORDINALITY` counts **emitted element order**, starting at 1. It does not match the actual subscript of an array starting at `-2` or `0`.

When you need actual subscripts of a 1D array, use `generate_subscripts` per section 14.

### 11.3. When is WITH ORDINALITY needed?

- Displaying tags in their original order.
- Maintaining element-to-position correspondence.
- Joining against another table keyed by position.
- Computing order-dependent analytics (e.g., previous/next element).
- Rebuilding arrays via `array_agg(... ORDER BY position)`.

**Never use `ROW_NUMBER() OVER ()` without an explicit order to fake original positions.** When order matters, capture position directly at unnest time.

## 12. UNNESTing array columns across multiple rows: CROSS JOIN LATERAL

In `product_array_lab`, each product row has its own array. We want one result row per **tag per product**.

### 12.1. CROSS JOIN LATERAL

```sql
SELECT
    p.product_id,
    p.product_name,
    u.tag,
    u.position
FROM product_array_lab AS p
CROSS JOIN LATERAL
    unnest(p.tags) WITH ORDINALITY AS u(tag, position)
ORDER BY p.product_id, u.position;
```

`LATERAL` allows the right-hand function to reference `p.tags` from **the left-hand row**. For each product, PostgreSQL expands its `tags` array.

Sample output:

| product_id | product_name | tag | position |
|---:|---|---|---:|
| 101 | Blue Shirt | clothing | 1 |
| 101 | Blue Shirt | blue | 2 |
| 101 | Blue Shirt | sale | 3 |
| 102 | White Shirt | clothing | 1 |
| 102 | White Shirt | white | 2 |
| 103 | Running Shoes | shoes | 1 |
| 103 | Running Shoes | sport | 2 |
| 103 | Running Shoes | sale | 3 |
| 105 | Blue Bag | bag | 1 |
| 105 | Blue Bag | blue | 2 |
| 107 | Sports Shirt | clothing | 1 |
| 107 | Sports Shirt | sport | 2 |
| 107 | Sports Shirt | sport | 3 |
| 108 | Orange Shirt | clothing | 1 |
| 108 | Orange Shirt | orange | 2 |

Total **15 result rows**. Products 104 and 106 are absent:

- 104 has an empty array so `unnest` emits 0 rows.
- 106 has a `NULL` array so `unnest` also emits 0 rows.
- `CROSS JOIN` against 0 right-hand rows excludes those products from the final output.

### 12.2. LATERAL expresses row-by-row correlation

Writing:

```sql
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.tags) AS u(tag)
```

means conceptually:

```text
product 101 -> unnest(tags101) -> 3 rows
product 102 -> unnest(tags102) -> 2 rows
product 103 -> unnest(tags103) -> 3 rows
product 104 -> unnest({})      -> 0 rows
product 105 -> unnest(tags105) -> 2 rows
product 106 -> unnest(NULL)    -> 0 rows
product 107 -> unnest(tags107) -> 3 rows
product 108 -> unnest(tags108) -> 2 rows
```

All emitted sets are then combined into the SQL resultset.

In PostgreSQL, a **table function** in `FROM` can reference preceding table columns even without writing `LATERAL` explicitly. Still, writing `CROSS JOIN LATERAL` explicitly clarifies the dependency and distinguishes it from unnesting a constant array.

### 12.3. When to use CROSS JOIN LATERAL?

When the goal is **only actual existing elements**, such as:

- Counting total actual tags.
- Filtering products with specific tags.
- Analyzing tag frequency.
- Expanding arrays to join against a tag catalog.

If you need to **keep all products even without tags**, use a different join type.

## 13. LEFT JOIN LATERAL: keeping products with empty or NULL arrays

### 13.1. Retaining all eight products

```sql
SELECT
    p.product_id,
    p.product_name,
    u.tag,
    u.position
FROM product_array_lab AS p
LEFT JOIN LATERAL
    unnest(p.tags) WITH ORDINALITY AS u(tag, position)
    ON TRUE
ORDER BY p.product_id, u.position;
```

When a product emits zero elements from `unnest`, `LEFT JOIN` retains **one left-hand row** with `NULL` in `u.tag` and `u.position`.

Result row count:

```text
15 real tag rows
+ 1 placeholder row for product 104 (empty array)
+ 1 placeholder row for product 106 (NULL array)
= 17 result rows
```

Excerpt:

| product_id | tag | position |
|---:|---|---:|
| 103 | shoes | 1 |
| 103 | sport | 2 |
| 103 | sale | 3 |
| 104 | `NULL` | `NULL` |
| 105 | bag | 1 |
| 105 | blue | 2 |
| 106 | `NULL` | `NULL` |
| 107 | clothing | 1 |
| 107 | sport | 2 |
| 107 | sport | 3 |

### 13.2. COUNT(*) vs. COUNT(u.tag)

```sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(u.tag) AS non_null_tags,
    COUNT(u.position) AS actual_array_positions,
    COUNT(DISTINCT p.product_id) AS distinct_products
FROM product_array_lab AS p
LEFT JOIN LATERAL
    unnest(p.tags) WITH ORDINALITY AS u(tag, position)
    ON TRUE;
```

On the sample data:

| joined_rows | non_null_tags | actual_array_positions | distinct_products |
|---:|---:|---:|---:|
| 17 | 15 | 15 | 8 |

Explanation:

- `COUNT(*)` counts **outer-join placeholder rows too**, yielding 17.
- `COUNT(u.tag)` counts only non-NULL tags, yielding 15.
- `COUNT(u.position)` counts rows that **genuinely came from an array element**, because ordinality is non-NULL for every real element—even **`NULL` elements**.
- `COUNT(DISTINCT p.product_id)` yields 8 products.

**If an array contains NULL elements**, `COUNT(u.tag)` is **less** than the true element count. When counting all array positions including NULL elements, `COUNT(u.position)` with `WITH ORDINALITY` is the accurate choice.

### 13.3. Distinguishing placeholders from real NULL elements

Two situations both produce `u.tag = NULL`:

1. A product has an **empty/NULL array**, so outer join adds a placeholder row.
2. An array has **a real element whose value is NULL**.

`u.position` separates them:

- Placeholder: `u.position IS NULL`.
- Real NULL element: `u.position IS NOT NULL`, while `u.tag IS NULL`.

This is why `WITH ORDINALITY` does more than preserve order: it separates **outer-join rows** from **array-element rows**.

### 13.4. WHERE after LEFT JOIN can drop retained rows

Example:

```sql
SELECT p.product_id, u.tag
FROM product_array_lab AS p
LEFT JOIN LATERAL unnest(p.tags) AS u(tag) ON TRUE
WHERE u.tag = 'sale';
```

`WHERE u.tag = 'sale'` rejects rows where `u.tag IS NULL`, leaving only 101 and 103. **`LEFT JOIN` does not preserve all products once `WHERE` filters on right-hand columns.**

To keep all products and attach `sale` tags only when present:

```sql
SELECT p.product_id, u.tag
FROM product_array_lab AS p
LEFT JOIN LATERAL unnest(p.tags) AS u(tag)
    ON u.tag = 'sale'
ORDER BY p.product_id;
```

This keeps every non-sale product as one row with `u.tag = NULL`. Placing predicates in `ON` vs. `WHERE` **is not equivalent** on outer joins.

## 14. Actual subscripts with generate_subscripts

When an array has a custom lower bound, `WITH ORDINALITY` counts output order rather than source subscripts.

PostgreSQL provides:

```sql
generate_subscripts(array_expression, dimension)
```

### 14.1. Listing subscripts of a 1D array

```sql
SELECT
    s.i AS actual_subscript,
    p.tags[s.i] AS tag
FROM product_array_lab AS p
CROSS JOIN LATERAL
    generate_subscripts(p.tags, 1) AS s(i)
WHERE p.product_id = 101
ORDER BY s.i;
```

Result:

| actual_subscript | tag |
|---:|---|
| 1 | clothing |
| 2 | blue |
| 3 | sale |

For standard arrays, subscripts match ordinality 1, 2, 3.

### 14.2. Array with negative lower bound

```sql
WITH x AS (
    SELECT array_fill(
        7,
        ARRAY[4],
        ARRAY[-2]
    ) AS a
)
SELECT
    s.i,
    x.a[s.i] AS value
FROM x
CROSS JOIN LATERAL
    generate_subscripts(x.a, 1) AS s(i)
ORDER BY s.i;
```

Resulting subscripts:

```text
-2, -1, 0, 1
```

Running `unnest(a) WITH ORDINALITY` on the same array produces ordinality values:

```text
1, 2, 3, 4
```

**These two sequences describe different things:** actual subscripts vs. unnesting order.

### 14.3. Multidimensional matrices

```sql
WITH x AS (
    SELECT ARRAY[
        [10, 20],
        [30, 40]
    ]::INTEGER[] AS matrix
)
SELECT
    matrix[1][1] AS row1_col1,
    matrix[1][2] AS row1_col2,
    matrix[2][1] AS row2_col1,
    matrix[2][2] AS row2_col2,
    cardinality(matrix) AS total_elements,
    array_ndims(matrix) AS number_of_dimensions
FROM x;
```

Result:

```text
row1_col1 = 10
row1_col2 = 20
row2_col1 = 30
row2_col2 = 40
total_elements = 4
number_of_dimensions = 2
```

`cardinality` counts **total elements across all dimensions**, not just matrix rows.

### 14.4. UNNEST flattens 2D arrays

```sql
SELECT element
FROM unnest(
    ARRAY[[10,20],[30,40]]::INTEGER[]
) AS u(element);
```

Elements are emitted in PostgreSQL multidimensional array storage order (`10, 20, 30, 40`). However, `unnest` **flattens** the result without returning `row_index` and `column_index`.

To preserve coordinates:

```sql
WITH x AS (
    SELECT ARRAY[[10,20],[30,40]]::INTEGER[] AS a
)
SELECT
    r.i AS row_index,
    c.j AS column_index,
    x.a[r.i][c.j] AS element
FROM x
CROSS JOIN LATERAL
    generate_subscripts(x.a, 1) AS r(i)
CROSS JOIN LATERAL
    generate_subscripts(x.a, 2) AS c(j)
ORDER BY r.i, c.j;
```

Result:

| row_index | column_index | element |
|---:|---:|---:|
| 1 | 1 | 10 |
| 1 | 2 | 20 |
| 2 | 1 | 30 |
| 2 | 2 | 40 |

PostgreSQL multidimensional arrays are not identical to "jagged lists of lists" in Python/JSON. Multidimensional arrays follow rectangular dimension constraints. When nested lists can vary arbitrarily in length per branch, JSON or child tables fit better.

## 15. Unnesting multiple arrays simultaneously: positional zipping and NULL padding

PostgreSQL supports in `FROM`:

```sql
SELECT
    x.tag,
    x.weight,
    x.position
FROM unnest(
    ARRAY['blue','sale']::TEXT[],
    ARRAY[10]::INTEGER[]
) WITH ORDINALITY AS x(tag, weight, position)
ORDER BY x.position;
```

Result:

| tag | weight | position |
|---|---:|---:|
| blue | 10 | 1 |
| sale | `NULL` | 2 |

In `unnest(array1, array2, ...)` **inside `FROM`**, arrays are expanded **in parallel by position**. Shorter arrays are **padded with `NULL`**.

### 15.1. Do not confuse with CROSS JOIN of two UNNESTs

Two different constructs:

**Positional zipping:**

```sql
SELECT *
FROM unnest(
    ARRAY['a','b']::TEXT[],
    ARRAY[10,20]::INTEGER[]
) AS u(letter, number);
```

Produces **2 rows**:

```text
a 10
b 20
```

**Cartesian product:**

```sql
SELECT a.letter, b.number
FROM unnest(ARRAY['a','b']::TEXT[]) AS a(letter)
CROSS JOIN unnest(ARRAY[10,20]::INTEGER[]) AS b(number);
```

Produces **4 rows**:

```text
a 10
a 20
b 10
b 20
```

These solve different problems. When pairing "element i of array A with element i of array B," never use two independent `CROSS JOIN`s.

### 15.2. Unequal array lengths

Automatic `NULL` padding can mask data quality bugs if business rules state "every tag must have exactly one weight."

Before expanding:

```sql
SELECT
    cardinality(ARRAY['blue','sale']::TEXT[]) AS tag_count,
    cardinality(ARRAY[10]::INTEGER[]) AS weight_count;
```

gives `tag_count=2` and `weight_count=1`. If lengths must match, enforce checks or validation rather than silently accepting `NULL` padding.

## 16. Aggregating after unnesting arrays

Once arrays become rows, SQL aggregations work just like on any table.

### 16.1. Counting frequency per tag

```sql
SELECT
    u.tag,
    COUNT(*) AS occurrences
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.tags) AS u(tag)
GROUP BY u.tag
ORDER BY occurrences DESC, u.tag;
```

Result:

| tag | occurrences |
|---|---:|
| clothing | 4 |
| sport | 3 |
| blue | 2 |
| sale | 2 |
| bag | 1 |
| orange | 1 |
| shoes | 1 |
| white | 1 |

Total occurrences: **15**.

`sport` has **3 occurrences** because:

- Product 103 has one `sport`.
- Product 107 has **two `sport`** entries.

### 16.2. Counting distinct products per tag

If the question is "how many **products** are tagged sport?", eliminate duplicate tags within a single product:

```sql
SELECT
    u.tag,
    COUNT(DISTINCT p.product_id) AS product_count
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.tags) AS u(tag)
GROUP BY u.tag
ORDER BY product_count DESC, u.tag;
```

For `sport`, the result is **2 products** (103 and 107), not 3.

**This is the difference between counting elements and counting entities carrying those elements.** Whenever duplicates are possible, never pick `COUNT(*)` just because it looks simpler.

### 16.3. Counting tags per product

If you only need element count:

```sql
SELECT
    product_id,
    cardinality(tags) AS tag_count
FROM product_array_lab
ORDER BY product_id;
```

Result:

| product_id | tag_count |
|---:|---:|
| 101 | 3 |
| 102 | 2 |
| 103 | 3 |
| 104 | 0 |
| 105 | 2 |
| 106 | `NULL` |
| 107 | 3 |
| 108 | 2 |

No `UNNEST` is needed just for array length. Conversely, if you need **distinct tag count**, `cardinality` is insufficient because 107 has duplicate tags.

### 16.4. Counting distinct tags

```sql
SELECT
    p.product_id,
    COUNT(DISTINCT u.tag) AS distinct_tag_count
FROM product_array_lab AS p
LEFT JOIN LATERAL unnest(p.tags) AS u(tag) ON TRUE
GROUP BY p.product_id
ORDER BY p.product_id;
```

Result:

| product_id | distinct_tag_count |
|---:|---:|
| 101 | 3 |
| 102 | 2 |
| 103 | 3 |
| 104 | 0 |
| 105 | 2 |
| 106 | 0 |
| 107 | **2** |
| 108 | 2 |

With `LEFT JOIN`, `COUNT(DISTINCT u.tag)` ignores placeholder `NULL`s, yielding 0 for both 104 and 106. If you still need to separate "array unknown" (106) from "empty array" (104), include `p.tags IS NULL` or inspect the source column directly.

## 17. Rebuilding arrays from elements using ARRAY_AGG

The conceptual inverse of `UNNEST` is **aggregating multiple rows into an array**.

### 17.1. Basic ARRAY_AGG

```sql
SELECT array_agg(product_id ORDER BY product_id) AS tenant_1_ids
FROM product_array_lab
WHERE tenant_id = 1;
```

Result:

```text
{101,102,103,104}
```

`ORDER BY` **inside `array_agg`** controls output element order. Never rely on incidental input row order.

### 17.2. Reconstructing an array after UNNEST

```sql
SELECT
    p.product_id,
    array_agg(u.tag ORDER BY u.position) AS rebuilt_tags
FROM product_array_lab AS p
CROSS JOIN LATERAL
    unnest(p.tags) WITH ORDINALITY AS u(tag, position)
WHERE p.product_id = 107
GROUP BY p.product_id;
```

Result:

```text
product_id = 107
rebuilt_tags = {clothing,sport,sport}
```

Because of `ORDER BY u.position`, the duplicate `sport` stays intact in order. Never add `DISTINCT` when restoring original arrays that allow duplicates.

### 17.3. ARRAY_AGG on zero input rows

```sql
SELECT array_agg(p.product_id ORDER BY p.product_id)
FROM product_array_lab AS p
WHERE p.tenant_id = 999;
```

In PostgreSQL, `array_agg` over **zero input rows** returns `NULL`, **not `{}`**.

If business rules require an empty array:

```sql
SELECT COALESCE(
    array_agg(p.product_id ORDER BY p.product_id),
    '{}'::INTEGER[]
) AS product_ids
FROM product_array_lab AS p
WHERE p.tenant_id = 999;
```

This produces an empty integer array.

### 17.4. The ARRAY_AGG trap with LEFT JOIN

```sql
SELECT
    p.product_id,
    array_agg(u.tag ORDER BY u.position) AS tags_rebuilt
FROM product_array_lab AS p
LEFT JOIN LATERAL
    unnest(p.tags) WITH ORDINALITY AS u(tag, position)
    ON TRUE
GROUP BY p.product_id
ORDER BY p.product_id;
```

For products 104 and 106, outer join **emits a placeholder row with `u.tag = NULL`**. Consequently `array_agg` builds a **one-element `{NULL}` array**, not an empty array.

To exclude placeholders:

```sql
SELECT
    p.product_id,
    COALESCE(
        array_agg(u.tag ORDER BY u.position)
            FILTER (WHERE u.position IS NOT NULL),
        '{}'::TEXT[]
    ) AS tags_rebuilt
FROM product_array_lab AS p
LEFT JOIN LATERAL
    unnest(p.tags) WITH ORDINALITY AS u(tag, position)
    ON TRUE
GROUP BY p.product_id
ORDER BY p.product_id;
```

This preserves **real `NULL` elements** inside an array (because their ordinality is non-NULL) while excluding outer-join placeholder rows.

**However**, for 106 where `tags IS NULL`, `COALESCE` turns it into `{}`. If your business logic must **distinguish `NULL` from empty**, do not normalize both to `{}`; check `p.tags IS NULL` and return `NULL` explicitly when appropriate.

### 17.5. ARRAY_AGG DISTINCT can discard data

```sql
SELECT
    array_agg(DISTINCT u.tag ORDER BY u.tag) AS unique_tags
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.tags) AS u(tag)
WHERE p.product_id = 107;
```

Result:

```text
{clothing,sport}
```

This **does not match** the original `{clothing,sport,sport}` because duplicates were removed. Use `DISTINCT` only when you want a **set of unique values**, not when restoring ordered sequences that may contain duplicates.

## 18. Score arrays: an example of NULL in aggregations

Product 105's `scores` array is `{NULL,5}`.

### 18.1. Unnesting scores with position

```sql
SELECT
    p.product_id,
    s.score,
    s.position
FROM product_array_lab AS p
CROSS JOIN LATERAL
    unnest(p.scores) WITH ORDINALITY AS s(score, position)
WHERE p.product_id = 105
ORDER BY s.position;
```

Result:

| product_id | score | position |
|---:|---:|---:|
| 105 | `NULL` | 1 |
| 105 | 5 | 2 |

### 18.2. COUNT(*) vs. COUNT(score)

```sql
SELECT
    p.product_id,
    COUNT(*) AS positions_count,
    COUNT(s.score) AS non_null_score_count,
    AVG(s.score) AS avg_score
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.scores) AS s(score)
WHERE p.product_id = 105
GROUP BY p.product_id;
```

Result:

```text
positions_count      = 2
non_null_score_count = 1
avg_score            = 5
```

`AVG` ignores `NULL` values. It does not divide 5 across two positions to give 2.5; with one non-NULL score, the average is 5.

### 18.3. Average score across all products

```sql
SELECT
    p.product_id,
    COUNT(s.position) AS score_positions,
    COUNT(s.score) AS known_scores,
    AVG(s.score) AS avg_score
FROM product_array_lab AS p
LEFT JOIN LATERAL
    unnest(p.scores) WITH ORDINALITY AS s(score, position)
    ON TRUE
GROUP BY p.product_id
ORDER BY p.product_id;
```

For 104 (empty array) and 106 (NULL array), `score_positions = 0`, `known_scores = 0`, and `avg_score = NULL`. As explained earlier, check the source array column to distinguish the two cases.

For 105, there are two positions yet only one known score—a great reason to report both **position count** and **valid value count**, rather than showing only an average.

## 19. Updating arrays in SQL

Arrays can be updated along with their containing row. In practice, wrap edits in transactions with `ROLLBACK` to keep sample data intact.

### 19.1. Appending a tag to the end

```sql
BEGIN;

UPDATE product_array_lab
SET tags = array_append(tags, 'new')
WHERE product_id = 101
RETURNING product_id, tags;

ROLLBACK;
```

Inside the transaction, 101's tags become:

```text
{clothing,blue,sale,new}
```

After `ROLLBACK`, the original three tags are restored.

### 19.2. Do not append blindly to a NULL array

For product 106, `tags` is `NULL`. Never assume every array function treats a `NULL` array identically. If business rules treat a missing array as empty before appending:

```sql
BEGIN;

UPDATE product_array_lab
SET tags = array_append(
    COALESCE(tags, '{}'::TEXT[]),
    'new'
)
WHERE product_id = 106
RETURNING product_id, tags;

ROLLBACK;
```

`COALESCE` here is a **business decision**: converting `NULL` to `{}` before appending, rather than automatically preserving the distinction between unknown and empty.

### 19.3. Removing all duplicate matching tags

```sql
BEGIN;

UPDATE product_array_lab
SET tags = array_remove(tags, 'sport')
WHERE product_id = 107
RETURNING product_id, tags;

ROLLBACK;
```

The temporary result is `{clothing}`, since both `sport` entries are removed.

### 19.4. Replacing one element by subscript

PostgreSQL supports assigning to an array subscript in `UPDATE`:

```sql
BEGIN;

UPDATE product_array_lab
SET tags[2] = 'navy'
WHERE product_id = 101
RETURNING product_id, tags;

ROLLBACK;
```

Inside the transaction, the array becomes `{clothing,navy,sale}`. When assigning out-of-range subscripts or multidimensional arrays, PostgreSQL follows specific expansion/boundary rules; avoid assigning arbitrarily huge indexes that can produce unexpected padding or errors.

### 19.5. Avoiding application read–modify–write race conditions

An application pattern:

```text
SELECT tags FROM products WHERE product_id=101
-> append 'new' in Java/Python
-> UPDATE products SET tags=<new array>
```

can suffer **lost updates** if two sessions read the old array, modify independently, and overwrite the whole column. Where suitable, use database-side expression updates like `SET tags = array_append(tags,'new')` inside a transaction, or protect edits with locking/optimistic versioning.

If business rules forbid duplicate tags, add validation or child-table constraints; `array_append` **does not enforce uniqueness** of array elements.

## 20. Data modeling: when to use arrays vs. child tables?

Suppose product tags grow more complex:

- Each tag has an ID, name, category, and display color.
- Tags must reference a master catalog table via foreign keys.
- You must audit who applied each tag and when.
- You need tag-level authorization.
- You run tag usage reports across tens of millions of products.

A `tags TEXT[]` column becomes hard to govern. Normalize into a child table:

```sql
CREATE TABLE product_tags_lab (
    product_id INTEGER NOT NULL
        REFERENCES product_array_lab(product_id),
    position INTEGER NOT NULL CHECK (position >= 1),
    tag TEXT NOT NULL,
    PRIMARY KEY (product_id, position)
);
```

### 20.1. Migrating existing arrays into child table rows

```sql
INSERT INTO product_tags_lab (product_id, position, tag)
SELECT
    p.product_id,
    u.position::INTEGER,
    u.tag
FROM product_array_lab AS p
CROSS JOIN LATERAL
    unnest(p.tags) WITH ORDINALITY AS u(tag, position);
```

On the sample data, this inserts **15 rows** into `product_tags_lab`.

Columns:

- `product_id` links to the product.
- `position` preserves original element order.
- `tag` holds the tag value.

The sample dataset contains no `NULL` tags, so `tag NOT NULL` succeeds. If real data has `NULL` elements, decide whether to filter, transform, or allow nulls before migrating.

### 20.2. Enforcing unique tags per product

If business rules allow each tag only once per product, consider:

```sql
ALTER TABLE product_tags_lab
ADD CONSTRAINT uq_product_tag_lab
UNIQUE (product_id, tag);
```

**However, this fails on the migrated sample data**, because product 107 has two `(107, 'sport')` rows. Decide whether:

- Duplicates are dirty data to clean up.
- Duplicates carry business meaning (e.g., frequency/weight) and must be retained.
- Positional ordering matters more than uniqueness.

Never delete duplicates automatically without understanding their meaning.

### 20.3. Child tables enable relational constraints and indexing

With a child table, you can create:

```sql
CREATE INDEX idx_product_tags_tag_lab
ON product_tags_lab (tag, product_id);
```

and write standard SQL:

```sql
SELECT DISTINCT p.product_id, p.product_name
FROM product_array_lab AS p
JOIN product_tags_lab AS pt
    ON pt.product_id = p.product_id
WHERE pt.tag = 'sale'
ORDER BY p.product_id;
```

Still returns 101 and 103. At scale, a child table optimizes relational lookups well and enables foreign keys to a tag catalog.

### 20.4. Arrays remain useful in many scenarios

Arrays are a sound choice when:

- Lists are short and bounded.
- Elements are usually read and written together with the parent row.
- Element ordering must be preserved.
- Elements do not require foreign keys or rich per-element attributes.
- The DBMS supports array querying/indexing suited to the workload.

The choice is a **modeling, query, and maintenance trade-off**, not a dogma that "arrays always violate normalization."

## 21. GIN indexes and PostgreSQL array query performance

On large tables, scanning every array for a tag is costly. PostgreSQL supports **GIN** indexes for several array operators.

### 21.1. Creating a GIN index

```sql
CREATE INDEX idx_product_array_tags_gin_lab
ON product_array_lab
USING GIN (tags);
```

On suitable workloads, the index can accelerate:

```sql
SELECT product_id
FROM product_array_lab
WHERE tags @> ARRAY['sale']::TEXT[];
```

and:

```sql
SELECT product_id
FROM product_array_lab
WHERE tags && ARRAY['blue','sport']::TEXT[];
```

### 21.2. GIN is not a sorted B-tree over elements

GIN indexes **multi-element values** via operator classes to locate rows containing matching elements/tokens. It **does not** maintain sort order by `product_id` or element position like a composite B-tree key.

When a query requires:

```sql
ORDER BY product_id DESC
LIMIT 10
```

the optimizer still combines appropriate scan/sort strategies. Never assume a single GIN index accelerates every `ORDER BY` and `UNNEST`.

### 21.3. ANY does not necessarily use the same index as @>

Two predicates:

```sql
WHERE 'sale' = ANY(tags)
```

and:

```sql
WHERE tags @> ARRAY['sale']::TEXT[]
```

have similar membership intent on non-NULL tag data, yet **are not guaranteed to produce the same execution plan or GIN index usage**. PostgreSQL GIN array operator classes specifically support operators such as `@>` and `&&`. Always test actual queries and inspect plans rather than assuming intuitive equivalence.

### 21.4. EXPLAIN and small tables

```sql
EXPLAIN
SELECT product_id
FROM product_array_lab
WHERE tags @> ARRAY['sale']::TEXT[];
```

With **8 products**, PostgreSQL chooses `Seq Scan` even with a GIN index because scanning 8 rows is cheaper. That is not proof the GIN index is broken.

`EXPLAIN (ANALYZE, BUFFERS)` executes `SELECT` queries to measure reality; for DML (`UPDATE`/`DELETE`), `ANALYZE` executes the mutation too, so use transactions and a test environment.

### 21.5. Write overhead and data size

GIN indexes carry storage and maintenance costs. Frequent array edits force index updates for changed elements; long arrays with many elements incur higher update cost than a short B-tree key.

At large scale:

- Index only frequent, beneficial queries.
- Cap array lengths reasonably when business rules allow.
- Monitor statistics, element counts, selectivity, and real queries.
- Consider a child table if individual elements change independently.
- Measure `INSERT`/`UPDATE`/`DELETE` cost, not just `SELECT` speed.

## 22. BigQuery: ARRAY, UNNEST, and 0/1 indexing functions

**Google BigQuery (GoogleSQL)** supports `ARRAY<T>` and `UNNEST`, though positional access **differs from PostgreSQL**.

### 22.1. Creating an array in BigQuery

```sql
-- BigQuery GoogleSQL
SELECT ['clothing', 'blue', 'sale'] AS tags;
```

You can also specify the type explicitly:

```sql
SELECT ARRAY<STRING>['clothing', 'blue', 'sale'] AS tags;
```

Never use PostgreSQL's `::TEXT[]` cast in BigQuery.

### 22.2. OFFSET starts at 0

```sql
-- BigQuery
WITH x AS (
    SELECT ['clothing','blue','sale'] AS tags
)
SELECT
    tags[OFFSET(0)] AS first_tag,
    tags[OFFSET(1)] AS second_tag,
    tags[OFFSET(2)] AS third_tag
FROM x;
```

Result: `clothing`, `blue`, `sale`.

### 22.3. ORDINAL starts at 1

```sql
-- BigQuery
WITH x AS (
    SELECT ['clothing','blue','sale'] AS tags
)
SELECT
    tags[ORDINAL(1)] AS first_tag,
    tags[ORDINAL(2)] AS second_tag
FROM x;
```

BigQuery provides both:

- `OFFSET(0)` is the first element (**0-based**).
- `ORDINAL(1)` is the first element (**1-based**).

**Never translate PostgreSQL `tags[1]` directly into BigQuery.** Pick `OFFSET` or `ORDINAL` explicitly.

### 22.4. SAFE_OFFSET and SAFE_ORDINAL

In BigQuery, out-of-bounds access with standard `OFFSET`/`ORDINAL` raises an error. Use:

```sql
-- BigQuery
WITH x AS (
    SELECT ['clothing','blue','sale'] AS tags
)
SELECT
    tags[SAFE_OFFSET(99)] AS no_such_element,
    tags[SAFE_ORDINAL(99)] AS no_such_ordinal
FROM x;
```

to return `NULL` when an index is out of bounds.

This is a major difference from PostgreSQL's out-of-bounds `NULL` default. Never assume every DBMS returns `NULL` or every DBMS raises an error on the same index.

### 22.5. UNNEST and WITH OFFSET

```sql
-- BigQuery
WITH products AS (
    SELECT 101 AS product_id,
           ['clothing','blue','sale'] AS tags
)
SELECT
    p.product_id,
    tag,
    pos
FROM products AS p
CROSS JOIN UNNEST(p.tags) AS tag WITH OFFSET AS pos
ORDER BY p.product_id, pos;
```

Result:

| product_id | tag | pos |
|---:|---|---:|
| 101 | clothing | **0** |
| 101 | blue | 1 |
| 101 | sale | 2 |

Unlike PostgreSQL's **1-based** `WITH ORDINALITY`, BigQuery `WITH OFFSET` returns **0-based** positions. If an app expects 1-based positions, compute `pos + 1` intentionally.

### 22.6. CROSS JOIN and LEFT JOIN in BigQuery

BigQuery uses `CROSS JOIN UNNEST` to expand arrays, and `LEFT JOIN UNNEST` to retain left rows when arrays are empty under GoogleSQL rules.

Example:

```sql
-- BigQuery
WITH products AS (
    SELECT 101 AS product_id, ['sale','blue'] AS tags
    UNION ALL
    SELECT 104, ARRAY<STRING>[]
    UNION ALL
    SELECT 106, CAST(NULL AS ARRAY<STRING>)
)
SELECT
    p.product_id,
    tag
FROM products AS p
LEFT JOIN UNNEST(p.tags) AS tag
ORDER BY p.product_id, tag;
```

This mirrors outer expansion: keeping products 104 and 106 with `NULL` on the right.

### 22.7. BigQuery ARRAY_AGG

```sql
-- BigQuery
SELECT ARRAY_AGG(tag ORDER BY pos) AS tags_rebuilt
FROM (
    SELECT tag, pos
    FROM UNNEST(['sale','blue']) AS tag WITH OFFSET AS pos
);
```

Rebuilds the array in order. BigQuery has distinct rules for `NULL` elements inside arrays and options like `IGNORE NULLS` in `ARRAY_AGG`; never port PostgreSQL `NULL`-element array logic without checking BigQuery behavior.

## 23. Snowflake: ARRAY_CONSTRUCT and LATERAL FLATTEN

**Snowflake** supports semi-structured types such as `VARIANT`, `ARRAY`, and structured arrays depending on release. Element access and flattening differ from PostgreSQL `TEXT[]`.

### 23.1. Creating and accessing elements

```sql
-- Snowflake
SELECT ARRAY_CONSTRUCT('clothing', 'blue', 'sale') AS tags;
```

Accessing elements:

```sql
-- Snowflake
SELECT
    GET(ARRAY_CONSTRUCT('clothing','blue','sale'), 0) AS first_tag,
    GET(ARRAY_CONSTRUCT('clothing','blue','sale'), 2) AS third_tag;
```

In standard Snowflake array access, indexes **start at 0**. Values carry semi-structured types, so casting to `VARCHAR`/`STRING` is often necessary.

### 23.2. LATERAL FLATTEN

Suppose a Snowflake table `product_events` has a `tags` array column:

```sql
-- Snowflake, assuming product_events.tags holds ARRAY data.
SELECT
    p.product_id,
    f.value::STRING AS tag,
    f.index AS zero_based_index
FROM product_events AS p,
     LATERAL FLATTEN(INPUT => p.tags) AS f
ORDER BY p.product_id, f.index;
```

`FLATTEN` outputs columns such as `VALUE` and `INDEX`. `INDEX` gives the **0-based** element position in Snowflake.

**Note:** `product_events` here is a **hypothetical Snowflake table**, not PostgreSQL's `product_array_lab`. This illustrates dialect syntax and will not run on PostgreSQL.

### 23.3. OUTER => TRUE

```sql
-- Snowflake
SELECT
    p.product_id,
    f.value,
    f.index
FROM product_events AS p,
     LATERAL FLATTEN(
         INPUT => p.tags,
         OUTER => TRUE
     ) AS f;
```

`OUTER => TRUE` preserves rows when expansion emits zero elements under `FLATTEN` semantics. However, distinguishing **empty compound**, **NULL**, **missing path**, and semi-structured variants requires checking Snowflake's output columns and rules, not just `f.value IS NULL`.

### 23.4. Snowflake is not PostgreSQL typed arrays

Element filtering, casting, nested arrays, and type enforcement in Snowflake have their own semantics. Never port:

```sql
WHERE tags @> ARRAY['sale']::TEXT[]
```

verbatim from PostgreSQL. Use array/VARIANT functions supported by your Snowflake version and verify casting, `FLATTEN` cost, and filters.

## 24. SQL Server: OPENJSON and 0-based JSON array indexing

Across widely used versions, SQL Server handles lists via **JSON stored in strings** and JSON functions. This is **not a PostgreSQL-style native `TEXT[]` column**.

### 24.1. Reading one element from a JSON array

```sql
-- SQL Server
DECLARE @tags NVARCHAR(MAX) = N'["clothing","blue","sale"]';

SELECT
    JSON_VALUE(@tags, '$[0]') AS first_tag,
    JSON_VALUE(@tags, '$[2]') AS third_tag;
```

Result: `clothing` and `sale`.

JSON path `$[0]` starts at **0**.

### 24.2. OPENJSON turns an array into rows

```sql
-- SQL Server
DECLARE @tags NVARCHAR(MAX) = N'["clothing","blue","sale"]';

SELECT
    j.[key] AS zero_based_index,
    j.[value] AS tag,
    j.[type] AS json_type
FROM OPENJSON(@tags) AS j
ORDER BY TRY_CONVERT(INT, j.[key]);
```

Default `OPENJSON` returns `key`, `value`, and `type`. For JSON arrays, `key` holds the **element position** as numeric text (`'0'`, `'1'`, `'2'`). To sort numerically across more than nine elements, convert `key` to an integer instead of sorting lexicographically.

**Version requirement:** `OPENJSON` requires a supported SQL Server version and database compatibility level (typically **130+**). Verify database settings on older servers.

### 24.3. CROSS APPLY and OUTER APPLY

Suppose SQL Server table `dbo.products_json` has a `tags_json` column storing JSON arrays:

```sql
-- SQL Server: keeps only expanded elements.
SELECT
    p.product_id,
    j.[value] AS tag
FROM dbo.products_json AS p
CROSS APPLY OPENJSON(p.tags_json) AS j;
```

`CROSS APPLY` allows the right-hand function to reference columns from `p`, similar to `CROSS JOIN LATERAL`.

To retain products without elements:

```sql
-- SQL Server
SELECT
    p.product_id,
    j.[value] AS tag
FROM dbo.products_json AS p
OUTER APPLY OPENJSON(p.tags_json) AS j;
```

`OUTER APPLY` provides outer expansion: retaining the product row when the right side produces zero rows.

### 24.4. Do not confuse JSON NULL with SQL NULL

A JSON array containing `null` differs from a SQL column containing `NULL` or a JSON string `'[]'`. When expanding via `OPENJSON`, inspect `type` and source data rather than relying solely on `[value] IS NULL`.

In newer SQL Server releases, native JSON storage options evolve; the `NVARCHAR(MAX)` examples still illustrate how traditional JSON functions operate.

## 25. MySQL 8.0+: JSON_ARRAY, JSON_EXTRACT, and JSON_TABLE

MySQL has no PostgreSQL-style `TEXT[]` column type in standard relational design. Array needs are typically met using the **`JSON`** type.

### 25.1. Creating a JSON array

```sql
-- MySQL
SELECT JSON_ARRAY('clothing', 'blue', 'sale') AS tags;
```

### 25.2. Accessing via 0-based JSON paths

```sql
-- MySQL
SELECT
    JSON_EXTRACT(
        JSON_ARRAY('clothing','blue','sale'),
        '$[0]'
    ) AS first_tag_json,
    JSON_UNQUOTE(
        JSON_EXTRACT(
            JSON_ARRAY('clothing','blue','sale'),
            '$[2]'
        )
    ) AS third_tag_text;
```

`$[0]` is the first element. `JSON_EXTRACT` returns JSON values per MySQL rules, while `JSON_UNQUOTE` strips JSON string quotes.

### 25.3. JSON_TABLE turns elements into rows

MySQL 8.0+ supports `JSON_TABLE` in supported releases:

```sql
-- MySQL 8.0+
SELECT
    jt.position,
    jt.tag
FROM JSON_TABLE(
    JSON_ARRAY('clothing', 'blue', 'sale'),
    '$[*]'
    COLUMNS (
        position FOR ORDINALITY,
        tag VARCHAR(100) PATH '$'
    )
) AS jt
ORDER BY jt.position;
```

Result:

| position | tag |
|---:|---|
| **1** | clothing |
| 2 | blue |
| 3 | sale |

**Watch out:** MySQL JSON paths use `$[0]` for the first element, whereas `JSON_TABLE`'s `FOR ORDINALITY` column numbers **1, 2, 3**. Both conventions coexist in the same DBMS because they serve different mechanisms.

### 25.4. Expanding a table's JSON array

Suppose table `products_json` has a `tags_json JSON` column:

```sql
-- MySQL 8.0+
SELECT
    p.product_id,
    jt.position,
    jt.tag
FROM products_json AS p
CROSS JOIN JSON_TABLE(
    p.tags_json,
    '$[*]'
    COLUMNS (
        position FOR ORDINALITY,
        tag VARCHAR(100) PATH '$'
    )
) AS jt
ORDER BY p.product_id, jt.position;
```

`JSON_TABLE` references columns from preceding tables in `FROM` per MySQL version support. For empty arrays or JSON null, verify row emission behavior and use `LEFT JOIN ... ON TRUE` if you need to keep parent product rows.

### 25.5. Do not equate JSON_TABLE with UNNEST on typed SQL arrays

`JSON_TABLE` uses `COLUMNS` to define extraction paths, output types, JSON null handling, casting, and `ON EMPTY`/`ON ERROR` behavior in MySQL. PostgreSQL `unnest(text[])` directly emits typed array elements.

Both share the goal "one row per element," yet normalization, typing, and error handling differ.

## 26. SQLite: json_each and json_extract

SQLite provides JSON functions (availability depends on version and build/extensions), without PostgreSQL-style typed `TEXT[]` columns.

### 26.1. Getting the first element

```sql
-- SQLite
SELECT
    json_extract('["clothing","blue","sale"]', '$[0]') AS first_tag,
    json_extract('["clothing","blue","sale"]', '$[2]') AS third_tag;
```

Result: `clothing` and `sale`.

### 26.2. json_each flattens a JSON array

```sql
-- SQLite
SELECT
    CAST(j.key AS INTEGER) AS position_zero_based,
    j.value AS tag,
    j.type AS json_type
FROM json_each('["clothing","blue","sale"]') AS j
ORDER BY CAST(j.key AS INTEGER);
```

Result:

| position_zero_based | tag |
|---:|---|
| 0 | clothing |
| 1 | blue |
| 2 | sale |

`json_each` returns `key`, `value`, `type`, etc. For arrays, `key` is the 0-based index. For JSON objects, `key` is the **property name**, so never assume `json_each` always emits numeric keys.

### 26.3. Joining with a products table

Suppose SQLite table `products_json` has a `tags_json` column holding valid JSON strings:

```sql
-- SQLite: expanded elements.
SELECT p.product_id, j.value AS tag
FROM products_json AS p,
     json_each(p.tags_json) AS j;
```

To keep products without elements, use an outer join:

```sql
-- SQLite: retains left product rows.
SELECT p.product_id, j.value AS tag
FROM products_json AS p
LEFT JOIN json_each(p.tags_json) AS j ON TRUE;
```

Distinguish JSON `[]`, JSON `null`, and SQL `NULL` in reports; emitting zero rows on expansion does not mean all three share the same source meaning.

## 27. Oracle: collections and TABLE(), distinct from JSON arrays

Oracle has **collection types** (nested tables / varrays) and SQL/PLSQL list functions alongside separate JSON support.

### 27.1. Turning a collection into rows

Example using a built-in collection type:

```sql
-- Oracle
SELECT x.COLUMN_VALUE AS tag
FROM TABLE(
    SYS.ODCIVARCHAR2LIST('clothing', 'blue', 'sale')
) x;
```

`TABLE(collection_expression)` turns a collection into a queryable SQL relation. Scalar collection elements appear under `COLUMN_VALUE`.

### 27.2. Accessing elements in PL/SQL

In Oracle PL/SQL, collection element access uses **parentheses**:

```sql
DECLARE
    v_tags SYS.ODCIVARCHAR2LIST :=
        SYS.ODCIVARCHAR2LIST('clothing', 'blue', 'sale');
BEGIN
    DBMS_OUTPUT.PUT_LINE(v_tags(1));
END;
/
```

This prints `clothing`. For dense sample collections, the first element starts at **1**; other collection kinds have distinct bounds and methods. Never copy PostgreSQL `tags[1]` or BigQuery `tags[OFFSET(0)]` directly into Oracle PL/SQL.

### 27.3. Nested tables, varrays, and JSON are not identical

Oracle collection types differ in maximum size, sparsity/indexing, and storage. `TABLE(...)` in SQL does not guarantee final display order on its own; capture position and use `ORDER BY` when order matters.

For **JSON arrays**, Oracle provides SQL/JSON functions like `JSON_TABLE` with dedicated path and column declarations. Do not confuse `TABLE(collection)` on typed Oracle collections with `JSON_TABLE` on JSON documents.

## 28. Dialect comparison table

| Aspect | PostgreSQL typed array | BigQuery ARRAY | Snowflake ARRAY/VARIANT | MySQL JSON | SQL Server JSON | SQLite JSON | Oracle collection |
|---|---|---|---|---|---|---|---|
| Create array/list | `ARRAY['a','b']::TEXT[]` | `['a','b']` | `ARRAY_CONSTRUCT(...)` | `JSON_ARRAY(...)` | JSON string / functions | JSON string / functions | Collection constructor |
| First element access | `a[1]` (standard array) | `a[OFFSET(0)]` or `a[ORDINAL(1)]` | `GET(a,0)` | `$[0]` | `$[0]` | `$[0]` | `a(1)` in PL/SQL |
| Unnest into rows | `unnest(a)` | `UNNEST(a)` | `LATERAL FLATTEN` | `JSON_TABLE` | `OPENJSON` | `json_each` | `TABLE(collection)` |
| Expansion position | `WITH ORDINALITY` from 1 | `WITH OFFSET` from 0 | `FLATTEN.INDEX` from 0 | `FOR ORDINALITY` from 1 | `OPENJSON.[key]` from 0 | `json_each.key` from 0 | Requires position logic per collection/context |
| Keep empty parents | `LEFT JOIN LATERAL ... ON TRUE` | `LEFT JOIN UNNEST` | `OUTER=>TRUE` per FLATTEN semantics | Appropriate outer join | `OUTER APPLY` | `LEFT JOIN json_each` | Appropriate outer join/collection logic |
| Element membership filter | `ANY`, `@>`, `&&` | `EXISTS`/`UNNEST` and array functions | Matching array/VARIANT functions | JSON search/functions | `OPENJSON`/JSON functions | `json_each`/JSON functions | Collection/JSON functions |
| Key gotchas | Lower bound can differ from 1; `NULL` vs `{}` | OFFSET/ORDINAL and SAFE variants | VARIANT type and OUTER FLATTEN | 0-based JSON path vs. 1-based ordinality | `OPENJSON` depends on compatibility level | JSON functions depend on build/version | Multiple collection types with distinct rules |

This table summarizes **common approaches**, not identical capabilities across engines. Support for typed arrays, JSON, semi-structured types, indexing, and element manipulation varies by DBMS and version. Always use **syntax verified for your target engine**.

## 29. Common mistakes

### Mistake 1 — Using index 0 for standard PostgreSQL arrays

`tags[0]` is not the first element when an array starts at 1. Use `tags[1]` or `array_lower(tags,1)` according to actual bounds.

### Mistake 2 — Using Python-style -1 to read the last element

`tags[-1]` does not mean "last element." Use `tags[array_upper(tags,1)]` on suitable 1D arrays.

### Mistake 3 — Assuming every PostgreSQL array has lower bound 1

PostgreSQL allows arrays with lower bounds other than 1. `WITH ORDINALITY` counts output order, not necessarily source subscripts.

### Mistake 4 — Confusing empty arrays with NULL arrays

`'{}'::TEXT[]` has 0 elements; `NULL::TEXT[]` means no array value exists. `cardinality` returns 0 and `NULL` respectively.

### Mistake 5 — Using array_length(...,1)=0 to find empty arrays

`array_length` on an empty array's dimension returns `NULL`. Use `cardinality(tags)=0` for empty arrays in PostgreSQL.

### Mistake 6 — Treating an array containing one NULL element as empty

`ARRAY[NULL]::TEXT[]` has **one element**, and `UNNEST` emits one row containing `NULL`. `COUNT(*)` and `COUNT(value)` give different results.

### Mistake 7 — Reading out of bounds and concluding the element is genuinely NULL

Reading `tags[99]` as `NULL` does not prove position 99 exists. Check bounds/length or use `WITH ORDINALITY`.

### Mistake 8 — Assuming UNNEST preserves final order in all queries

In SQL, guarantee output order using `WITH ORDINALITY` plus `ORDER BY`. Especially after joins or groupings, incidental order is not a contract.

### Mistake 9 — Using CROSS JOIN LATERAL when all products must be retained

`UNNEST` on empty/`NULL` arrays emits 0 rows, so `CROSS JOIN` drops products 104 and 106. Use `LEFT JOIN LATERAL ... ON TRUE` to keep parent rows.

### Mistake 10 — Thinking LEFT JOIN LATERAL always returns one row per product

A product with three tags emits three rows, while an empty array emits one placeholder; total rows can **exceed product count**.

### Mistake 11 — Using COUNT(*) on outer expansion to count real elements

`COUNT(*)` counts placeholders too. Use `COUNT(position)` when counting real elements including `NULL` elements without counting outer-join placeholders.

### Mistake 12 — Filtering right-side columns in WHERE and expecting LEFT JOIN retention

`WHERE u.tag='sale'` drops placeholder rows. To retain products without `sale`, place the filter in `ON u.tag='sale'`.

### Mistake 13 — Joining two UNNESTs with CROSS JOIN when intending positional zipping

Two length-2 arrays produce **4 pairs** via Cartesian product. Use multi-argument `unnest(a, b)` in `FROM` or join by ordinality.

### Mistake 14 — Ignoring NULL-padded elements from uneven arrays

`unnest(array1, array2)` in `FROM` pads shorter arrays with `NULL`. If lengths must match, verify `cardinality` first.

### Mistake 15 — Assuming ARRAY_AGG on an empty set returns an empty array

PostgreSQL `array_agg` returns `NULL` when zero rows match. Returning `{}` requires an intentional `COALESCE`.

### Mistake 16 — ARRAY_AGG after LEFT JOIN producing a {NULL} array

Outer-join placeholder rows enter `array_agg`. Use `FILTER (WHERE ordinality IS NOT NULL)` to skip placeholders.

### Mistake 17 — Using DISTINCT and expecting the original array back

`ARRAY_AGG(DISTINCT tag)` removes duplicates. On product 107, `sport` appeared twice; the rebuilt array no longer matches the original.

### Mistake 18 — Using COUNT(*) to count tagged products

Product 107 has two `sport` entries; `COUNT(*)` after unnest counts elements, not products. Use `COUNT(DISTINCT product_id)` when reporting product counts.

### Mistake 19 — Thinking ANY with NULL is always FALSE

`= ANY` can return `UNKNOWN` when arrays or elements contain `NULL`. `WHERE` keeps only `TRUE`; be careful when negating logic under three-valued truth.

### Mistake 20 — Thinking @> checks duplicate counts

PostgreSQL array containment is not a multiset check counting duplicates. Use `UNNEST` + `COUNT` for "at least two occurrences of `sport`."

### Mistake 21 — Assuming one GIN index accelerates all filters and sorts

GIN helps operators like `@>` and `&&`, not arbitrary `ORDER BY`/`LIMIT` plans. Inspect `EXPLAIN` and workload.

### Mistake 22 — Cramming complex relations into arrays when per-element FKs are needed

Arrays are convenient yet awkward for per-element attributes and relational constraints. Normalize into a child table with keys, FKs, and indexes when complexity grows.

### Mistake 23 — Using arrays as "unique sets" without duplicate checks

`array_append` does not prevent inserting the same tag twice. Uniqueness requires explicit validation or a child table constraint.

### Mistake 24 — Porting PostgreSQL square brackets directly to BigQuery

BigQuery uses `[OFFSET(0)]` or `[ORDINAL(1)]` explicitly, with `SAFE_OFFSET`/`SAFE_ORDINAL` to return `NULL` when out of bounds.

### Mistake 25 — Confusing BigQuery WITH OFFSET with PostgreSQL WITH ORDINALITY

BigQuery offset starts at 0; PostgreSQL ordinality starts at 1. Translate positions explicitly.

### Mistake 26 — Confusing 0-based JSON paths with MySQL JSON_TABLE FOR ORDINALITY

`$[0]` is the first element in MySQL JSON paths, while `JSON_TABLE`'s `FOR ORDINALITY` starts at 1.

### Mistake 27 — Using UNNEST(TEXT[]) on PostgreSQL JSONB

JSONB is a distinct type from typed SQL arrays. Use `jsonb_array_elements`/`jsonb_array_elements_text` for JSONB arrays.

### Mistake 28 — Treating Snowflake FLATTEN, SQL Server OPENJSON, and SQLite json_each as identical

Their goals overlap, yet types, output columns, indexing, `NULL`/missing behavior, and outer expansion rules differ.

### Mistake 29 — Failing to check SQL Server or SQLite JSON support

`OPENJSON` requires a compatible SQL Server version and compatibility level; SQLite requires JSON-enabled builds/versions. Never assume universal support without checking.

### Mistake 30 — Updating arrays via read-modify-write without concurrency protection

Two sessions reading the same array and writing back full arrays cause lost updates. Use SQL-level array updates, transactions, and versioning/locking.

## 30. Practice exercises with solutions

Exercises 1–26 use PostgreSQL and `product_array_lab` from section 2. Remaining exercises compare dialects. Except where DML is explicitly specified, queries are read-only. For `UPDATE` practice, use `BEGIN ... ROLLBACK` to preserve original data.

### Exercise 1 — Creating an integer array

Write an expression creating an array of three integers: 10, 20, 30.

```sql
SELECT ARRAY[10,20,30]::INTEGER[] AS numbers;
```

**Answer:** a single three-element integer array, not three rows.

### Exercise 2 — Accessing the second element

```sql
SELECT tags[2] AS second_tag
FROM product_array_lab
WHERE product_id = 101;
```

**Answer:** `blue`. Standard PostgreSQL arrays are 1-indexed.

### Exercise 3 — Reading first and last elements

```sql
SELECT
    tags[array_lower(tags,1)] AS first_tag,
    tags[array_upper(tags,1)] AS last_tag
FROM product_array_lab
WHERE product_id = 103;
```

**Answer:** `shoes` and `sale`.

### Exercise 4 — Is index 0 the start of the array?

```sql
SELECT tags[0], tags[1]
FROM product_array_lab
WHERE product_id = 102;
```

**Answer:** for the sample array with lower bound 1, `tags[0] = NULL` and `tags[1] = clothing`. Do not use 0 out of Java/Python habit.

### Exercise 5 — Slicing the first two elements

```sql
SELECT tags[1:2]
FROM product_array_lab
WHERE product_id = 101;
```

**Answer:** subarray `{clothing,blue}`.

### Exercise 6 — Empty arrays

```sql
SELECT product_id
FROM product_array_lab
WHERE cardinality(tags) = 0;
```

**Answer:** **104**. `cardinality('{}'::TEXT[]) = 0`.

### Exercise 7 — NULL array column

```sql
SELECT product_id
FROM product_array_lab
WHERE tags IS NULL;
```

**Answer:** **106**. This is not an empty array `{}`.

### Exercise 8 — Array with one NULL element

```sql
SELECT cardinality(ARRAY[NULL]::INTEGER[]);
```

**Answer:** **1**, because the array holds one position whose value is `NULL`.

### Exercise 9 — array_length vs. cardinality

For `'{}'::TEXT[]`, how do `cardinality` and `array_length(...,1)` differ?

**Answer:** `cardinality = 0`, whereas `array_length(...,1) = NULL` in PostgreSQL.

### Exercise 10 — Finding sale tag with ANY

```sql
SELECT product_id
FROM product_array_lab
WHERE 'sale' = ANY(tags)
ORDER BY product_id;
```

**Answer:** **101, 103**.

### Exercise 11 — Containing both blue and clothing

```sql
SELECT product_id
FROM product_array_lab
WHERE tags @> ARRAY['blue','clothing']::TEXT[];
```

**Answer:** **101**.

### Exercise 12 — Containing blue or sport

```sql
SELECT product_id
FROM product_array_lab
WHERE tags && ARRAY['blue','sport']::TEXT[]
ORDER BY product_id;
```

**Answer:** **101, 103, 105, 107**.

### Exercise 13 — Counting duplicate sport entries

```sql
SELECT p.product_id, COUNT(*) AS sport_count
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.tags) AS u(tag)
WHERE u.tag = 'sport'
GROUP BY p.product_id
ORDER BY p.product_id;
```

**Answer:** 103 has `1`, 107 has `2`.

### Exercise 14 — Unnesting product 101's array

```sql
SELECT tag
FROM unnest(
    (SELECT tags
     FROM product_array_lab
     WHERE product_id = 101)
) AS u(tag);
```

**Answer:** three rows with `clothing`, `blue`, `sale`. For guaranteed output ordering, add `WITH ORDINALITY` and `ORDER BY`.

### Exercise 15 — Keeping tag positions

```sql
SELECT u.position, u.tag
FROM product_array_lab AS p
CROSS JOIN LATERAL
    unnest(p.tags) WITH ORDINALITY AS u(tag, position)
WHERE p.product_id = 101
ORDER BY u.position;
```

**Answer:** `(1,clothing)`, `(2,blue)`, `(3,sale)`.

### Exercise 16 — CROSS JOIN LATERAL across the whole table

```sql
SELECT COUNT(*) AS emitted_tags
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.tags) AS u(tag);
```

**Answer:** **15 rows**, because 104 and 106 emit no elements.

### Exercise 17 — LEFT JOIN LATERAL

```sql
SELECT
    COUNT(*) AS rows_after_join,
    COUNT(u.tag) AS known_tags
FROM product_array_lab AS p
LEFT JOIN LATERAL unnest(p.tags) AS u(tag)
    ON TRUE;
```

**Answer:** `rows_after_join = 17`, `known_tags = 15`.

### Exercise 18 — Real NULL elements vs. placeholders

Suppose you expand `ARRAY[NULL,5]::INTEGER[]` with `WITH ORDINALITY` and outer-join a row holding an empty array. How do you distinguish the real `NULL` element from the placeholder?

**Answer:** check **ordinality**. The real element has a non-NULL `position` even though its value is `NULL`; the placeholder has both value and `position` as `NULL`.

### Exercise 19 — Counting distinct tags on product 107

```sql
SELECT COUNT(DISTINCT u.tag)
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.tags) AS u(tag)
WHERE p.product_id = 107;
```

**Answer:** **2 tags** (`clothing` and `sport`), despite three elements.

### Exercise 20 — Counting products tagged sport

```sql
SELECT COUNT(DISTINCT p.product_id)
FROM product_array_lab AS p
CROSS JOIN LATERAL unnest(p.tags) AS u(tag)
WHERE u.tag = 'sport';
```

**Answer:** **2 products** (103, 107), not 3 occurrences.

### Exercise 21 — Rebuilding an array in order

```sql
SELECT array_agg(u.tag ORDER BY u.position)
FROM product_array_lab AS p
CROSS JOIN LATERAL
    unnest(p.tags) WITH ORDINALITY AS u(tag, position)
WHERE p.product_id = 107;
```

**Answer:** `{clothing,sport,sport}`. Do not add `DISTINCT` if preserving duplicate occurrences.

### Exercise 22 — ARRAY_AGG with no matching rows

```sql
SELECT array_agg(product_id)
FROM product_array_lab
WHERE tenant_id = 999;
```

**Answer:** returns `NULL` in PostgreSQL, not `{}`. Wrap with `COALESCE(...,'{}'::INTEGER[])` when an empty array is desired.

### Exercise 23 — Preserving empty arrays after LEFT JOIN

How do you keep `ARRAY_AGG` from turning placeholders into `{NULL}`?

**Answer:**

```sql
COALESCE(
    array_agg(u.tag ORDER BY u.position)
        FILTER (WHERE u.position IS NOT NULL),
    '{}'::TEXT[]
)
```

To preserve the distinction between source `NULL` and `{}`, inspect `p.tags IS NULL` separately.

### Exercise 24 — Average score of product 105

```sql
SELECT
    COUNT(*) AS positions,
    COUNT(score) AS known_scores,
    AVG(score) AS avg_score
FROM unnest(
    ARRAY[NULL,5]::INTEGER[]
) AS u(score);
```

**Answer:** `positions=2`, `known_scores=1`, `avg_score=5`.

### Exercise 25 — Two parallel UNNESTs

```sql
SELECT *
FROM unnest(
    ARRAY['a','b']::TEXT[],
    ARRAY[10]::INTEGER[]
) AS u(letter, number);
```

**Answer:** two rows `(a,10)` and `(b,NULL)`. The shorter array is padded with `NULL` in this `FROM` form.

### Exercise 26 — CROSS JOIN of two UNNESTs

How many rows result from expanding two length-2 arrays with two separate `CROSS JOIN`s?

**Answer:** `2 × 2 = 4` rows, not two positionally zipped rows.

### Exercise 27 — Two-dimensional array

```sql
WITH x AS (
    SELECT ARRAY[[10,20],[30,40]]::INTEGER[] AS a
)
SELECT a[2][1], cardinality(a)
FROM x;
```

**Answer:** `a[2][1]=30`, total elements = **4**.

### Exercise 28 — generate_subscripts

Why does `generate_subscripts` differ from `WITH ORDINALITY` when an array starts at -2?

**Answer:** `generate_subscripts` emits **original subscripts** `-2,-1,0,1`; ordinality emits **expansion order** `1,2,3,4`.

### Exercise 29 — Appending a tag inside a transaction

```sql
BEGIN;

UPDATE product_array_lab
SET tags = array_append(tags, 'new')
WHERE product_id = 101
RETURNING tags;

ROLLBACK;
```

**Answer:** inside the transaction, it returns `{clothing,blue,sale,new}`; rollback restores the original array.

### Exercise 30 — Deleting duplicate tags

```sql
SELECT array_remove(
    ARRAY['clothing','sport','sport']::TEXT[],
    'sport'
);
```

**Answer:** `{clothing}`. `array_remove` removes all matching occurrences, not just the first.

### Exercise 31 — BigQuery OFFSET/ORDINAL

Given `['clothing','blue','sale']` in BigQuery, which two expressions return `blue`?

**Answer:** `tags[OFFSET(1)]` or `tags[ORDINAL(2)]`.

### Exercise 32 — BigQuery WITH OFFSET

What positions does `UNNEST(['a','b']) WITH OFFSET AS pos` return?

**Answer:** **0 and 1**. Do not confuse with PostgreSQL `WITH ORDINALITY` (**1 and 2**).

### Exercise 33 — Snowflake FLATTEN

In Snowflake, which columns of `LATERAL FLATTEN(INPUT => p.tags)` hold the element value and index?

**Answer:** `VALUE` holds the element value; `INDEX` holds the **0-based** array position.

### Exercise 34 — SQL Server OPENJSON

What `key` values does `OPENJSON(N'["a","b"]')` return on its two rows?

**Answer:** keys `'0'` and `'1'` as text; `value` holds `'a'` and `'b'`. Use `CROSS APPLY` or `OUTER APPLY` to expand across table rows.

### Exercise 35 — MySQL JSON_TABLE

MySQL uses `JSON_EXTRACT(tags,'$[0]')` for the first element; why does `JSON_TABLE`'s `FOR ORDINALITY` return 1 for the first element?

**Answer:** JSON paths use **0-based** indexing, whereas `FOR ORDINALITY` generates a **1-based** row counter.

### Exercise 36 — SQLite json_each

In SQLite, how many rows does `json_each('["a","b"]')` emit, and where do keys start?

**Answer:** **2 rows**, with array keys at **0 and 1**.

### Exercise 37 — Oracle collections

Oracle PL/SQL has a collection `v_tags` of type `SYS.ODCIVARCHAR2LIST('a','b')`. How do you access the first element in this example?

**Answer:** `v_tags(1)` in PL/SQL, not PostgreSQL `v_tags[1]` or BigQuery `[OFFSET(0)]`.

### Exercise 38 — Array or child table?

A system requires every tag to have a foreign key to a catalog, forbids duplicate tags per product, and records who applied each tag. Should you use `TEXT[]` or a child table?

**Suggested answer:** a child table such as `product_tags(product_id,tag,position,assigned_by,assigned_at)` fits far better because it supports FKs, `UNIQUE`, indexes, and per-relationship attributes. If duplicates carry business meaning, adjust keys/ordinals rather than adding `UNIQUE` blindly.

## 31. Quick reference sheet

| Goal | PostgreSQL | Remember |
|---|---|---|
| Create array | `ARRAY['a','b']::TEXT[]` | Explicit element type |
| Empty array | `'{}'::TEXT[]` | 0 elements |
| NULL array | `NULL::TEXT[]` | No array value |
| NULL element | `ARRAY[NULL]::TEXT[]` | One element whose value is NULL |
| First element | `tags[1]` | Standard arrays start at 1 |
| Last element | `tags[array_upper(tags,1)]` | Do not use Python-style `-1` |
| Slice | `tags[1:2]` | Returns a subarray |
| Total elements | `cardinality(tags)` | Empty → 0; NULL → NULL |
| Specific dimension length | `array_length(tags,1)` | Empty can return NULL |
| Actual subscript bounds | `array_lower`, `array_upper` | May differ from 1 |
| Element position | `array_position`/`array_positions` | Finds matching indexes |
| Has tag `sale` | `'sale'=ANY(tags)` | Watch three-valued NULL logic |
| Contains both tags | `tags @> ARRAY['a','b']` | Does not count duplicates |
| Overlaps at least one tag | `tags && ARRAY['a','b']` | Array intersection |
| Expand array to rows | `unnest(tags)` | Empty/NULL → 0 rows |
| Preserve emitted order | `WITH ORDINALITY` | 1-based numbering |
| Expand per product row | `CROSS JOIN LATERAL unnest(p.tags)` | Drops products with 0 elements |
| Keep products without tags | `LEFT JOIN LATERAL ... ON TRUE` | Adds NULL placeholder |
| Keep actual subscripts | `generate_subscripts(a,1)` | Differs from ordinality on custom bounds |
| Zip arrays by position | `unnest(a,b)` in FROM | Pads shorter arrays with NULL |
| Aggregate rows to array | `array_agg(x ORDER BY pos)` | Explicit ordering |
| Exclude placeholders in `ARRAY_AGG` | `FILTER (WHERE pos IS NOT NULL)` | Separates outer join from NULL elements |
| Append element | `array_append(tags,'x')` | Does not prevent duplicates |
| Index element search | `GIN(tags)` + matching operators | Does not optimize all queries |
| BigQuery | `UNNEST` + `WITH OFFSET` | Offset 0-based; ORDINAL 1-based |
| Snowflake | `LATERAL FLATTEN` | INDEX 0-based |
| MySQL | `JSON_TABLE` | JSON path 0-based; ordinality 1-based |
| SQL Server | `OPENJSON` + `APPLY` | Array key 0-based |
| SQLite | `json_each` | Array key 0-based |
| Oracle | `TABLE(collection)` | Dedicated collection rules |

## Conclusion

**Array types** expand how SQL models data: a single column can hold **multiple ordered elements**, yet accessing and transforming them requires understanding types, indexing, and cardinality.

Key principles:

1. **Standard PostgreSQL arrays start at index 1**, not 0. Use `array_lower`/`array_upper` when handling custom lower bounds; never assume `[-1]` means the last element.
2. **`NULL`, `{}`, and `{NULL}` are three distinct cases.** `cardinality`, `array_length`, and `UNNEST` behave differently under each case's semantics.
3. **`ANY`, `ALL`, `@>`, `&&`** search and compare elements, yet require accounting for three-valued logic and the difference between **existence** and **occurrence counting**.
4. **`UNNEST` turns elements into rows**; `WITH ORDINALITY` captures emitted positions. When expanding per-row arrays, use `LATERAL` to express row correlation.
5. **`CROSS JOIN LATERAL` and `LEFT JOIN LATERAL` yield different rowsets.** The first keeps only rows with elements; the second retains empty/`NULL` parent rows.
6. **`COUNT(*)`, `COUNT(value)`, `COUNT(position)`, and `COUNT(DISTINCT ...)` answer different questions** after unnesting. Likewise, `ARRAY_AGG` needs `ORDER BY` and usually `FILTER` when rebuilding after outer joins.
7. **Typed SQL arrays and JSON arrays differ.** BigQuery, Snowflake, MySQL, SQL Server, SQLite, and Oracle each have their own expansion syntax and index numbering; never port array SQL verbatim.
8. **Arrays do not replace all child tables.** When foreign keys, per-element attributes, uniqueness, or large-scale analytics are needed, a normalized relational model is clearer. In PostgreSQL, GIN indexes can speed up element queries where workloads fit.

Always remember: **an array is a single column value, whereas `UNNEST` produces a multi-row relation**. Every time you convert between the two representations, control **element counts, ordering, NULL semantics, duplicates, and parent row retention**. With those details explicit, you can query list-shaped data in SQL without losing rows, miscounting, or mixing up dialect indexes.

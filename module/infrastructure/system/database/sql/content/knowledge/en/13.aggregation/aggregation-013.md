# String, Array, and JSON Aggregation Across SQL DBMSs

Familiar aggregate functions such as `COUNT`, `SUM`, and `AVG` collapse multiple rows into a single numeric value. Yet when building reports, APIs, or data exports, we often want to **collect multiple values into a single list**:

- A product-name string: `Mouse, Keyboard, Gift wrap`.
- A typed array: `{Mouse,Keyboard,Gift wrap}` in PostgreSQL array notation.
- A JSON array: `[{"product":"Mouse","quantity":2}, ...]`.
- A JSON object mapping line number to details: `{"1":{"product":"Mouse","quantity":2}, ...}`.

SQL and database engines provide many functions for this: `STRING_AGG`, `LISTAGG`, `GROUP_CONCAT`, `ARRAY_AGG`, `JSON_AGG`, `JSONB_AGG`, `JSON_ARRAYAGG`, `JSON_OBJECTAGG`, and their variants. **Function names, element ordering, `NULL` handling, size limits, and return types differ across DBMSs**.

This lesson explains the principles of *collection aggregation*, how to use it with `GROUP BY`, sorting and deduplicating elements, choosing between strings, arrays, and JSON, and porting the same requirement across PostgreSQL, MySQL/MariaDB, SQL Server, Oracle, and SQLite.

> Complete runnable examples mainly use **PostgreSQL**. Other-dialect examples illustrate equivalent SQL concepts; adjust DDL, table names, and syntax to match your exact version and edition. Never assume functions sharing a name behave identically.

## 1. From Multiple Rows to One Value: What Collection Aggregation Means

Consider an order line-items table:

| sale_id | line_no | product_name | quantity |
|---:|---:|---|---:|
| 1001 | 1 | Mouse | 2 |
| 1001 | 2 | Keyboard | 1 |
| 1001 | 3 | Gift wrap | 1 |
| 1002 | 1 | SQL Book | 1 |
| 1002 | 2 | Mouse | 1 |
| 1002 | 3 | Mouse | 1 |

A single result row per `sale_id` could return one of these types:

| Aggregation type | Sample value for order 1002 | When to use |
|---|---|---|
| String | `SQL Book, Mouse, Mouse` | Titles, text reports, simple CSV display |
| SQL array | `ARRAY['SQL Book','Mouse','Mouse']` | Typed list processing in engines supporting arrays |
| JSON array | `["SQL Book","Mouse","Mouse"]` | APIs, list exchange between systems |
| JSON array of objects | `[{"line":1,"product":"SQL Book"}, ...]` | Exporting multi-field details per item |
| JSON object | `{"1":"SQL Book","2":"Mouse","3":"Mouse"}` | Lookup by unique key where element order is not semantic |

**Collection aggregation does not replace normalization.** The base relational table still stores one row per product line; the list is strictly a **query output representation**. Do not replace child tables with a JSON/string column just because a downstream API expects JSON.

### Questions to Clarify Upfront

Before picking a function, answer:

1. **What are we grouping by?** Per order, per customer, per category, or whole table?
2. **How should elements be ordered?** By line number, name, creation timestamp, or unordered?
3. **Keep or remove duplicates?** Two "Mouse" lines may be two valid distinct sales lines.
4. **How should `NULL` be handled?** Ignore it, emit a `null` element, or replace with a label?
5. **Do we need typed data or just display text?** Delimited strings do not preserve structure like JSON.
6. **What should return when there are zero child rows?** `NULL`, empty string, empty array, or `[]`?
7. **How large can each group grow?** Huge strings/JSON payloads increase memory and network costs.

## 2. Reproducible Sample Dataset

Use two tables so we can see the difference between orders **with line items** and orders **without line items**. PostgreSQL example:

```sql
CREATE TEMP TABLE demo_sales (
    sale_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TEMP TABLE demo_sale_lines (
    sale_id INTEGER NOT NULL
        REFERENCES demo_sales(sale_id),
    line_no INTEGER NOT NULL,
    product_name TEXT NOT NULL,
    category TEXT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (sale_id, line_no)
);

INSERT INTO demo_sales (sale_id, customer_name)
VALUES
    (1001, 'An'),
    (1002, 'Bình'),
    (1003, 'Chi');

INSERT INTO demo_sale_lines
    (sale_id, line_no, product_name, category, quantity, unit_price)
VALUES
    (1001, 1, 'Mouse',     'electronics', 2, 350),
    (1001, 2, 'Keyboard',  'electronics', 1, 900),
    (1001, 3, 'Gift wrap', NULL,          1,  20),
    (1002, 1, 'SQL Book',  'books',       1, 250),
    (1002, 2, 'Mouse',     'electronics', 1, 350),
    (1002, 3, 'Mouse',     'electronics', 1, 350);
```

`demo_sales` includes order **1003 with no line items**. The two `Mouse` lines on order 1002 are two **separate lines** (`line_no` = 2 and 3), despite sharing the same name. One line on order 1001 has `category IS NULL` to demonstrate how functions handle missing values.

Standard numeric query as a baseline:

```sql
SELECT
    sale_id,
    COUNT(*) AS line_count,
    SUM(quantity * unit_price) AS total_amount
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

Result:

| sale_id | line_count | total_amount |
|---:|---:|---:|
| 1001 | 3 | 1620 |
| 1002 | 3 | 950 |

There is no row for 1003 because it has no child rows in `demo_sale_lines`. To return 1003 as well, start from the parent table with `LEFT JOIN` or use a correlated subquery.

## 3. String Aggregation: `STRING_AGG`, `LISTAGG`, `GROUP_CONCAT`

String aggregation joins multiple text values into **one string**, usually separated by a delimiter.

### 3.1. PostgreSQL: `STRING_AGG`

Common syntax:

```sql
STRING_AGG(value_expression, delimiter ORDER BY sort_expression)
```

Example listing product names for each order, **in line-number order**:

```sql
SELECT
    sale_id,
    STRING_AGG(product_name, ', ' ORDER BY line_no)
        AS product_list
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

Result:

| sale_id | product_list |
|---:|---|
| 1001 | Mouse, Keyboard, Gift wrap |
| 1002 | SQL Book, Mouse, Mouse |

`ORDER BY line_no` **sits inside the aggregate call**. It controls the order of **the concatenated elements**. Adding only `ORDER BY sale_id` at the end sorts **the grouped rows** in the result, without guaranteeing element order inside `product_list`.

This is an important distinction:

```sql
-- Sorts elements inside the string: ORDER BY inside STRING_AGG.
STRING_AGG(product_name, ', ' ORDER BY line_no)

-- Sorts groups after aggregation: SELECT's ORDER BY.
ORDER BY sale_id
```

Both can appear in the same query, as shown in the full example above.

### 3.2. The Delimiter Is Part of Your Export Contract

```sql
SELECT sale_id,
       STRING_AGG(product_name, ' | ' ORDER BY line_no)
           AS product_list
FROM demo_sale_lines
GROUP BY sale_id;
```

Order 1001 produces `Mouse | Keyboard | Gift wrap`. A delimiter does not create a typed list structure; if a product name itself contains `|` or a comma, splitting the string back into elements becomes **ambiguous**.

For instance, if an actual product name is `"Tea, Green"`, joining with a comma creates a misleading string:

```text
Tea, Green, Mouse
```

A consumer cannot reliably tell whether that represents two products or three without escaping/quoting rules. When exchanging structured data between systems, prefer a **JSON array** or a serialization format with explicit escaping rather than treating delimited strings as safely parseable data.

### 3.3. Handling `NULL` in STRING_AGG

PostgreSQL's `STRING_AGG` skips **`NULL` input values**. Example:

```sql
SELECT
    sale_id,
    STRING_AGG(category, ', ' ORDER BY line_no)
        AS category_list
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

Order 1001 yields `electronics, electronics`; the `Gift wrap` row with `NULL` category is skipped. That row **does not emit an extra trailing delimiter**.

To show a label for missing values:

```sql
SELECT
    sale_id,
    STRING_AGG(
        COALESCE(category, '(unclassified)'),
        ', ' ORDER BY line_no
    ) AS category_list
FROM demo_sale_lines
GROUP BY sale_id;
```

Order 1001 then becomes `electronics, electronics, (unclassified)`. The `(unclassified)` label is a presentation choice; it **does not turn a source `NULL` into a real category**.

**Distinguish `NULL` from an empty string:** `''` is a valid zero-length string in PostgreSQL. `STRING_AGG` concatenates it and inserts delimiters around it; only SQL `NULL` is skipped. Oracle treats empty strings differently, so never copy this assumption blindly across all engines.

### 3.4. Deduplicating Values with DISTINCT

If you want **distinct categories** instead of every line item, use:

```sql
SELECT
    sale_id,
    STRING_AGG(DISTINCT category, ', ' ORDER BY category)
        AS unique_categories
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

Result:

| sale_id | unique_categories |
|---:|---|
| 1001 | electronics |
| 1002 | books, electronics |

On order 1001, `NULL` category is skipped and the two `electronics` occurrences collapse into one. On order 1002, `Mouse` repeats, yet `electronics` appears only once in the string.

**Do not apply `DISTINCT` mechanically.** If an order report must show two separate "Mouse" lines, deduplicating by product name loses information. When each item represents a distinct record with its own ID, aggregate **objects containing the ID/line number** instead of bare names.

In PostgreSQL, combining `DISTINCT` and `ORDER BY` in the same aggregate call has syntax constraints: sort expressions must match the expressions covered by `DISTINCT`. If you need to deduplicate by one key yet sort by another, handle row selection in a subquery first before aggregating.

## 4. SQL Array Aggregation with ARRAY_AGG

SQL arrays have an explicit **element type**, such as `TEXT[]`, `INTEGER[]`, or `UUID[]` in PostgreSQL. `ARRAY_AGG` collects values into an array, preserving list structure instead of flattening to a string.

```sql
SELECT
    sale_id,
    ARRAY_AGG(product_name ORDER BY line_no)
        AS products
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

Logical result:

```text
sale_id=1001 → ['Mouse', 'Keyboard', 'Gift wrap']
sale_id=1002 → ['SQL Book', 'Mouse', 'Mouse']
```

PostgreSQL displays `TEXT[]` arrays using curly-brace syntax; exact text formatting depends on element characters. In application code, it remains a **typed array value**, not a CSV string.

### 4.1. ARRAY_AGG Handles NULL Differently from STRING_AGG

In PostgreSQL, `ARRAY_AGG` **retains SQL `NULL` as a `NULL` element** whenever an input value is `NULL`.

```sql
SELECT
    sale_id,
    ARRAY_AGG(category ORDER BY line_no) AS categories
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

For order 1001, the array has three positions:

```text
['electronics', 'electronics', NULL]
```

Thus:

| Input | `STRING_AGG(category, ', ')` | `ARRAY_AGG(category)` |
|---|---|---|
| electronics, electronics, `NULL` | `electronics, electronics` | `['electronics','electronics',NULL]` |
| all `NULL` | SQL `NULL` | Array containing corresponding `NULL` elements |
| zero rows to aggregate | SQL `NULL` | SQL `NULL` |

To exclude `NULL` elements in `ARRAY_AGG`, use `FILTER` where supported, or filter beforehand in a subquery:

```sql
SELECT
    sale_id,
    ARRAY_AGG(category ORDER BY line_no)
        FILTER (WHERE category IS NOT NULL) AS categories
FROM demo_sale_lines
GROUP BY sale_id;
```

When a group has rows yet every `category` is `NULL`, no elements remain after filtering; PostgreSQL's `ARRAY_AGG` returns SQL `NULL`, **not an empty array**. Wrap in `COALESCE` if the output contract requires an empty array.

### 4.2. DISTINCT Inside ARRAY_AGG

```sql
SELECT
    sale_id,
    ARRAY_AGG(DISTINCT category ORDER BY category)
        FILTER (WHERE category IS NOT NULL) AS category_set
FROM demo_sale_lines
GROUP BY sale_id;
```

Logical result: order 1001 produces `['electronics']`; order 1002 produces `['books','electronics']`. This is "an array of distinct categories," not a line-ordered detail array.

SQL arrays are convenient only when both DBMS and driver support them well. MySQL, SQL Server, and SQLite in typical usage **have no `TEXT[]` column type equivalent to PostgreSQL**. When an API consumes a list, a JSON array is usually far more portable than passing engine-specific SQL arrays across systems.

## 5. JSON Aggregation: Turning Child Rows into Structured Elements

Delimited strings work for simple display; SQL arrays work for homogeneous elements; **JSON** fits when each element has multiple fields and results go to an API.

### 5.1. PostgreSQL: `JSON_AGG` and `JSONB_AGG`

`JSON_AGG` and `JSONB_AGG` collect expressions into a **JSON array**. `JSONB_AGG` returns `JSONB`, PostgreSQL's binary-parsed and indexable JSON representation.

Aggregating product names:

```sql
SELECT
    sale_id,
    JSONB_AGG(product_name ORDER BY line_no)
        AS product_names
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

Logical result:

```json
["Mouse", "Keyboard", "Gift wrap"]
```

for order 1001, and:

```json
["SQL Book", "Mouse", "Mouse"]
```

for order 1002.

However, an array of names alone cannot distinguish duplicate lines. For an order API, you usually need an **array of objects**.

### 5.2. Combining `JSONB_BUILD_OBJECT` and `JSONB_AGG`

```sql
SELECT
    sale_id,
    JSONB_AGG(
        JSONB_BUILD_OBJECT(
            'lineNo', line_no,
            'product', product_name,
            'category', category,
            'quantity', quantity,
            'unitPrice', unit_price
        )
        ORDER BY line_no
    ) AS items
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

Order 1001 produces a structure equivalent to:

```json
[
  {
    "lineNo": 1,
    "product": "Mouse",
    "category": "electronics",
    "quantity": 2,
    "unitPrice": 350
  },
  {
    "lineNo": 2,
    "product": "Keyboard",
    "category": "electronics",
    "quantity": 1,
    "unitPrice": 900
  },
  {
    "lineNo": 3,
    "product": "Gift wrap",
    "category": null,
    "quantity": 1,
    "unitPrice": 20
  }
]
```

Here, `category` holds JSON `null` because SQL `NULL` was passed into the object builder. A JSON element can carry strings, numbers, booleans, nested objects, or `null`; delimited strings preserve none of those types.

**Note on JSONB:** `JSONB` does not preserve key order inside a **JSON object**, whereas the order of **elements in the JSON array** built via `ORDER BY line_no` is preserved. Applications should never rely on key order like `"lineNo", "product", ...` inside an object.

### 5.3. `JSON_AGG`, `JSONB_AGG`, and Return Types

In PostgreSQL:

| Function | Result | Characteristics |
|---|---|---|
| `JSON_AGG(expr)` | JSON array of type `JSON` | Suited for standard text-preserving JSON output |
| `JSONB_AGG(expr)` | JSON array of type `JSONB` | Provides `JSONB` semantics and operators |
| `JSON_BUILD_OBJECT(k,v,...)` | JSON object of type `JSON` | Builds an object from key–value pairs |
| `JSONB_BUILD_OBJECT(k,v,...)` | JSON object of type `JSONB` | Builds a `JSONB` object |
| `JSON_OBJECT_AGG(key,value)` | JSON object of type `JSON` | Collapses rows into properties of one object |
| `JSONB_OBJECT_AGG(key,value)` | JSON object of type `JSONB` | Collapses rows into properties of one `JSONB` object |

Do not pick `JSONB` solely because its name sounds faster. If you are only streaming JSON out to a client without querying/indexing it as `JSONB` in the DB, performance depends on row count, payload size, and workload. Building JSON inside the DB also consumes CPU and memory, which must be evaluated under realistic load.

## 6. JSON_OBJECT_AGG: Aggregating into an Object Instead of an Array

A JSON array is an **ordered list**, whereas a JSON object holds **properties keyed by strings**. When callers look up items by a unique key, `JSON_OBJECT_AGG` or `JSONB_OBJECT_AGG` can fit.

For example, within each order, `line_no` is unique:

```sql
SELECT
    sale_id,
    JSONB_OBJECT_AGG(
        line_no::TEXT,
        JSONB_BUILD_OBJECT(
            'product', product_name,
            'quantity', quantity
        )
        ORDER BY line_no
    ) AS lines_by_number
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

For order 1002, the logical object is:

```json
{
  "1": {"product": "SQL Book", "quantity": 1},
  "2": {"product": "Mouse", "quantity": 1},
  "3": {"product": "Mouse", "quantity": 1}
}
```

Design notes:

- **JSON object keys are strings**. `line_no::TEXT` performs the cast explicitly in PostgreSQL.
- Keys inside a JSON object have no guaranteed business order. To preserve line order for display, an **array of objects** with `ORDER BY line_no` is usually better.
- **Avoid duplicate keys** if every record must remain distinct. With duplicate keys, DBMSs and `JSON`/`JSONB` types differ (picking last value, erroring, or keeping duplicate text keys). Never rely on arbitrary order to decide which value survives.
- PostgreSQL `JSONB_OBJECT_AGG` rejects SQL `NULL` keys. Filter out `NULL` keys or enforce `NOT NULL`.
- JSON objects suit lookups by **unique** keys, not storing multiple entries that share a key and must both be preserved. If keys can repeat, use an array and put the key inside each object.

### 6.1. Should You Use Product Name as the Key?

The following query is valid in form, yet **unsuitable for our sample data**:

```sql
SELECT sale_id,
       JSONB_OBJECT_AGG(product_name, quantity) AS quantity_by_product
FROM demo_sale_lines
GROUP BY sale_id;
```

Order 1002 has **two lines named `Mouse`**. A JSON object cannot reliably represent two properties with the same name across systems. In `JSONB`, duplicate keys are not kept as two independent entries. If you want total quantity per product, **sum the quantities first**, then build the JSON object:

```sql
WITH by_product AS (
    SELECT sale_id, product_name, SUM(quantity) AS total_quantity
    FROM demo_sale_lines
    GROUP BY sale_id, product_name
)
SELECT
    sale_id,
    JSONB_OBJECT_AGG(product_name, total_quantity)
        AS quantity_by_product
FROM by_product
GROUP BY sale_id
ORDER BY sale_id;
```

Order 1002 then gets `"Mouse": 2` alongside `"SQL Book": 1`. If two genuinely different products can share a name, a **unique product identifier such as `product_id`/`sku`** is the right key.

## 7. Element Ordering: ORDER BY Inside the Aggregate Function

In SQL, **without `ORDER BY`, row order is generally not guaranteed**. This directly affects list-building aggregate functions.

### 7.1. Sorting Elements

In PostgreSQL:

```sql
SELECT
    sale_id,
    STRING_AGG(product_name, ', ' ORDER BY line_no) AS names,
    ARRAY_AGG(product_name ORDER BY line_no) AS name_array,
    JSONB_AGG(product_name ORDER BY line_no) AS json_names
FROM demo_sale_lines
GROUP BY sale_id;
```

All three expressions explicitly order elements by `line_no`.

Without `ORDER BY` inside the aggregate call, element order can change depending on execution plans, indexes, or prior joins/sorts. Observing "insertion order" in a quick test is **not a SQL guarantee**.

### 7.2. Outer ORDER BY Does Not Replace In-Aggregate ORDER BY

```sql
SELECT
    sale_id,
    JSONB_AGG(product_name) AS names
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id DESC;
```

This query only guarantees order 1002 appears before 1001. It does not guarantee elements inside `names` follow `line_no`. When you need both:

```sql
SELECT
    sale_id,
    JSONB_AGG(product_name ORDER BY line_no) AS names
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id DESC;
```

### 7.3. Add a Tie-Breaker When the Sort Key Is Not Unique

If sorting elements by `product_name` when there are two `Mouse` lines, the relative order between those two lines is undefined. When the JSON holds `quantity` or other attributes, add a tie-breaker key:

```sql
SELECT
    sale_id,
    JSONB_AGG(
        JSONB_BUILD_OBJECT('line', line_no, 'product', product_name)
        ORDER BY product_name, line_no
    ) AS items_by_product_name
FROM demo_sale_lines
GROUP BY sale_id;
```

Using `ORDER BY product_name, line_no` yields predictable ordering within each order. For paginated APIs or diffing JSON responses, this prevents unnecessary order jitter.

### 7.4. String Ordering Depends on Collation

Sorting `product_name` performs text comparison. Case sensitivity, accented characters, and sorting rules vary by collation and DBMS. If consistent display order across environments matters, specify an explicit collation or normalize the sort key at an appropriate layer. **"Natural alphabetical order"** is not necessarily identical across two databases.

## 8. NULLs, Empty Sets, and Default Values

An API typically expects:

```json
{"saleId": 1003, "items": []}
```

instead of:

```json
{"saleId": 1003, "items": null}
```

However, PostgreSQL's `ARRAY_AGG` and `JSONB_AGG` **return SQL `NULL` when there are zero input rows**. You must handle orders with no line items explicitly.

### 8.1. The LEFT JOIN Trap: One "Empty" Row Is Still a Row

Example:

```sql
SELECT
    s.sale_id,
    JSONB_AGG(
        JSONB_BUILD_OBJECT(
            'product', l.product_name,
            'quantity', l.quantity
        )
    ) AS items
FROM demo_sales AS s
LEFT JOIN demo_sale_lines AS l ON l.sale_id = s.sale_id
GROUP BY s.sale_id
ORDER BY s.sale_id;
```

For order 1003 (which has no line items), `LEFT JOIN` still emits **one row with `l` columns set to `NULL`**. `JSONB_BUILD_OBJECT(...)` builds an object full of JSON `null` values, so `JSONB_AGG` produces an array **containing one empty-data object**, rather than `[]`.

Similarly, `JSONB_AGG(l.product_name)` would produce `[null]` for an empty order, not `[]`. Therefore, **wrapping in an outer `COALESCE` without filtering out placeholder `LEFT JOIN` rows is not enough**.

### 8.2. FILTER + COALESCE to Produce an Empty Array

PostgreSQL supports `FILTER (WHERE ...)` so only real child rows enter the aggregate:

```sql
SELECT
    s.sale_id,
    s.customer_name,
    COALESCE(
        JSONB_AGG(
            JSONB_BUILD_OBJECT(
                'lineNo', l.line_no,
                'product', l.product_name,
                'quantity', l.quantity
            )
            ORDER BY l.line_no
        ) FILTER (WHERE l.line_no IS NOT NULL),
        '[]'::JSONB
    ) AS items
FROM demo_sales AS s
LEFT JOIN demo_sale_lines AS l ON l.sale_id = s.sale_id
GROUP BY s.sale_id, s.customer_name
ORDER BY s.sale_id;
```

Logical result:

| sale_id | items |
|---:|---|
| 1001 | Array of 3 line-item objects |
| 1002 | Array of 3 line-item objects |
| 1003 | `[]` |

Explanation:

1. `LEFT JOIN` keeps order 1003 even without line items.
2. `FILTER (WHERE l.line_no IS NOT NULL)` keeps the `NULL` placeholder row out of `JSONB_AGG`.
3. With zero elements, `JSONB_AGG` returns SQL `NULL`.
4. `COALESCE(..., '[]'::JSONB)` turns that into an empty JSON array per the API contract.

Same pattern for SQL arrays:

```sql
SELECT
    s.sale_id,
    COALESCE(
        ARRAY_AGG(l.product_name ORDER BY l.line_no)
            FILTER (WHERE l.line_no IS NOT NULL),
        ARRAY[]::TEXT[]
    ) AS product_array
FROM demo_sales AS s
LEFT JOIN demo_sale_lines AS l ON l.sale_id = s.sale_id
GROUP BY s.sale_id
ORDER BY s.sale_id;
```

For `STRING_AGG`, `COALESCE(STRING_AGG(...), '')` is usually sufficient if the application intentionally wants an empty string; note that it does not distinguish "no rows" from "a row whose value was an empty string." Choose defaults from your data contract, not habit.

### 8.3. An Alternative: Correlated Subquery

You do not always need `LEFT JOIN` to attach one child array per parent:

```sql
SELECT
    s.sale_id,
    s.customer_name,
    COALESCE(
        (
            SELECT JSONB_AGG(
                JSONB_BUILD_OBJECT(
                    'lineNo', l.line_no,
                    'product', l.product_name,
                    'quantity', l.quantity
                )
                ORDER BY l.line_no
            )
            FROM demo_sale_lines AS l
            WHERE l.sale_id = s.sale_id
        ),
        '[]'::JSONB
    ) AS items
FROM demo_sales AS s
ORDER BY s.sale_id;
```

For order 1003, the subquery finds zero rows, so the aggregate returns `NULL` and `COALESCE` produces `[]`. This also avoids joining multiple child tables and multiplying rows before aggregation.

Performance across correlated subqueries, `LEFT JOIN`/`GROUP BY`, or `LATERAL` depends on DBMS, indexes, data volume, and execution plans. Pick a readable form and measure on representative data.

## 9. DISTINCT, Subset Filtering, and Multi-Expression Aggregation

### 9.1. Do Not Deduplicate When Repeated Records Carry Meaning

In order 1002, two `Mouse` lines could represent two separate line entries, two promotions, or two independently entered rows. `JSONB_AGG(product_name ORDER BY line_no)` keeps both. Using `DISTINCT` collapses them into a single `Mouse`, losing information.

Instead of:

```sql
JSONB_AGG(DISTINCT product_name)
```

when the API must represent **individual lines**, aggregate objects containing `line_no`:

```sql
JSONB_AGG(
    JSONB_BUILD_OBJECT('lineNo', line_no, 'product', product_name)
    ORDER BY line_no
)
```

"Duplicate" must be defined by **business or row keys**, not merely by display name.

### 9.2. Aggregating Different Subsets in One Query

Suppose you need all product names, a separate list of `electronics` items, and the line count:

```sql
SELECT
    sale_id,
    COUNT(*) AS line_count,
    STRING_AGG(product_name, ', ' ORDER BY line_no) AS all_names,
    JSONB_AGG(product_name ORDER BY line_no)
        FILTER (WHERE category = 'electronics')
        AS electronics_names
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

Order 1001 has three lines, two in electronics; order 1002 has three lines, two of which are Mouse. If a group has no `electronics` items, the filtered JSON column evaluates to SQL `NULL`, which can be wrapped in `COALESCE` to `[]` for an API.

`FILTER` is cleanly supported in PostgreSQL and several other DBMSs, though you should not assume every MySQL/SQL Server version supports it. In dialects without `FILTER`, you can use `CASE` inside the aggregate or aggregate inside a pre-filtered subquery, paying close attention to how each aggregate handles `NULL`.

Example:

```sql
-- With STRING_AGG, NULL is skipped so CASE can filter values.
STRING_AGG(
    CASE WHEN category = 'electronics' THEN product_name END,
    ', ' ORDER BY line_no
)
```

With PostgreSQL's `ARRAY_AGG`/`JSONB_AGG`, **you cannot rely on `CASE ELSE NULL`** to drop elements because those aggregates emit `NULL` elements into the collection. Use `FILTER` or filter inputs **before** aggregating instead.

## 10. Aggregating Multiple Child Tables: Avoiding "JOIN Explosion"

Suppose an order has 3 line items and 2 notes. Directly joining both `sale_lines` and `sale_notes` to the orders table produces **3 × 2 = 6 intermediate rows** for that order, duplicating contents before aggregation.

Data structure example:

```text
demo_sales
  ├── demo_sale_lines (1 order → many lines)
  └── demo_sale_notes (1 order → many notes)
```

A query like:

```sql
-- Illustrates the JOIN TRAP; demo_sale_notes is a hypothetical table.
SELECT
    s.sale_id,
    JSONB_AGG(l.product_name) AS products,
    JSONB_AGG(n.note_text) AS notes
FROM demo_sales AS s
LEFT JOIN demo_sale_lines AS l ON l.sale_id = s.sale_id
LEFT JOIN demo_sale_notes AS n ON n.sale_id = s.sale_id
GROUP BY s.sale_id;
```

risks repeating products twice and notes three times. `DISTINCT` sometimes masks duplicates, yet **it can erase distinct records that happen to share identical display values**. Never treat `DISTINCT` as the default fix for "JOIN explosion."

A much better design is to **aggregate each child table first**, then join the "one-row-per-parent" results:

```sql
-- PostgreSQL; assumes demo_sale_notes(sale_id, note_id, note_text) exists.
WITH products_per_sale AS (
    SELECT
        sale_id,
        JSONB_AGG(
            JSONB_BUILD_OBJECT(
                'line', line_no,
                'product', product_name
            ) ORDER BY line_no
        ) AS products
    FROM demo_sale_lines
    GROUP BY sale_id
),
notes_per_sale AS (
    SELECT
        sale_id,
        JSONB_AGG(
            JSONB_BUILD_OBJECT(
                'id', note_id,
                'text', note_text
            ) ORDER BY note_id
        ) AS notes
    FROM demo_sale_notes
    GROUP BY sale_id
)
SELECT
    s.sale_id,
    COALESCE(p.products, '[]'::JSONB) AS products,
    COALESCE(n.notes, '[]'::JSONB) AS notes
FROM demo_sales AS s
LEFT JOIN products_per_sale AS p ON p.sale_id = s.sale_id
LEFT JOIN notes_per_sale AS n ON n.sale_id = s.sale_id
ORDER BY s.sale_id;
```

Each CTE emits at most **one row per `sale_id`**, so the two child sets never cross-multiply. If either array needs filtering, apply the filter inside its own CTE or subquery.

## 11. Comparing Functions Across DBMSs

| DBMS | String aggregation | SQL array aggregation | Common JSON aggregation |
|---|---|---|---|
| **PostgreSQL** | `STRING_AGG(value, delimiter ORDER BY ...)` | `ARRAY_AGG(value ORDER BY ...)` | `JSON_AGG`, `JSONB_AGG`, `JSON_OBJECT_AGG`, `JSONB_OBJECT_AGG`, version-dependent variants |
| **MySQL** | `GROUP_CONCAT(... ORDER BY ... SEPARATOR ...)` | No `TEXT[]`-style `ARRAY_AGG` like PostgreSQL | `JSON_ARRAYAGG`, `JSON_OBJECTAGG` |
| **MariaDB** | `GROUP_CONCAT` | No native SQL array like PostgreSQL | `JSON_ARRAYAGG`, `JSON_OBJECTAGG` in supporting versions |
| **SQL Server** | `STRING_AGG` with `WITHIN GROUP` for ordering | No native SQL array equivalent to `TEXT[]` | `FOR JSON PATH` for JSON output; dedicated JSON aggregates depend on version/edition |
| **Oracle Database** | `LISTAGG(...) WITHIN GROUP (ORDER BY ...)` | Collection types (`VARRAY`/nested table) with separate mechanisms, not PostgreSQL `TEXT[]` | `JSON_ARRAYAGG`, `JSON_OBJECTAGG` in supporting versions |
| **SQLite** | `GROUP_CONCAT`; `STRING_AGG` alias in modern versions | No native SQL array column | `JSON_GROUP_ARRAY`, `JSON_GROUP_OBJECT` via JSON extension/built-in |

This table lists **common function families**, not a guarantee that every feature exists in every version. SQL/JSON and aggregates have evolved significantly across releases. SQL Server in particular added newer JSON aggregates in recent versions/editions; always check documentation for your exact target environment before choosing an implementation.

### 11.1. PostgreSQL: In-Aggregate ORDER BY Syntax

```sql
SELECT
    sale_id,
    STRING_AGG(product_name, ', ' ORDER BY line_no) AS names,
    ARRAY_AGG(product_name ORDER BY line_no) AS name_array,
    JSONB_AGG(
        JSONB_BUILD_OBJECT('product', product_name, 'qty', quantity)
        ORDER BY line_no
    ) AS items_json
FROM demo_sale_lines
GROUP BY sale_id;
```

PostgreSQL lets you put `ORDER BY` directly inside many aggregate functions. To drop `NULL`s, `FILTER` narrows the input set per function. When `JSONB` is needed, use `JSONB_*` functions rather than manually concatenating JSON strings.

### 11.2. MySQL: `GROUP_CONCAT`

MySQL uses this classic syntax:

```sql
-- MySQL; assumes sale_lines has the same columns as our example table.
SELECT
    sale_id,
    GROUP_CONCAT(
        product_name
        ORDER BY line_no
        SEPARATOR ', '
    ) AS product_names
FROM sale_lines
GROUP BY sale_id;
```

To deduplicate names:

```sql
SELECT sale_id,
       GROUP_CONCAT(
           DISTINCT product_name
           ORDER BY product_name
           SEPARATOR ', '
       ) AS distinct_names
FROM sale_lines
GROUP BY sale_id;
```

**Length warning:** `GROUP_CONCAT` output is capped by `group_concat_max_len` and related limits. Long lists may be **silently truncated** with a warning under MySQL's settings. Never use `GROUP_CONCAT` to export complete payloads for critical transactions without checking limits and warnings.

For JSON:

```sql
-- MySQL supports these functions in appropriate versions.
SELECT
    sale_id,
    JSON_ARRAYAGG(product_name) AS product_names_json
FROM sale_lines
GROUP BY sale_id;
```

**Do not assume elements in MySQL's `JSON_ARRAYAGG` have a deterministic order** simply because the table has `line_no` or the outer `SELECT` has `ORDER BY sale_id`. Direct sorting inside JSON aggregates varies by product and version. When element order matters, use syntax/strategies guaranteed by your running DBMS, or build the ordered list in a controlled layer.

### 11.3. MariaDB: Distinguish from MySQL Despite Shared Function Names

MariaDB provides `GROUP_CONCAT` and, in supporting versions, `JSON_ARRAYAGG` and `JSON_OBJECTAGG`. Features like `ORDER BY` and `LIMIT` inside JSON aggregation and length limits can differ from MySQL:

```sql
-- MariaDB in versions supporting ORDER BY inside JSON_ARRAYAGG.
SELECT
    sale_id,
    JSON_ARRAYAGG(product_name ORDER BY line_no)
        AS names_json
FROM sale_lines
GROUP BY sale_id;
```

**Do not copy this query to MySQL without verifying support.** Even though MySQL and MariaDB share roots, the two products have diverged in features and versions.

For both engines, when exporting many elements, check length limits, warning/error behavior, and `NULL` handling policies.

### 11.4. SQL Server: `STRING_AGG` and `WITHIN GROUP` Ordering

```sql
-- SQL Server; assumes dbo.sale_lines has corresponding columns.
SELECT
    sale_id,
    STRING_AGG(
        CAST(product_name AS NVARCHAR(MAX)),
        N', '
    ) WITHIN GROUP (ORDER BY line_no) AS product_names
FROM dbo.sale_lines
GROUP BY sale_id;
```

SQL Server uses `WITHIN GROUP (ORDER BY ...)` to specify concatenation order; ordered-set aggregate syntax requires appropriate version and compatibility level support. `CAST(... AS NVARCHAR(MAX))` prevents the return type from being constrained by a short fixed-length input text type.

SQL Server's `STRING_AGG` skips `NULL` values during concatenation. If a fallback label is needed, use `ISNULL(expression, replacement)` or `COALESCE` with matching types.

To output nested JSON cleanly across common SQL Server versions, use `FOR JSON PATH`:

```sql
-- SQL Server; dbo.sales and dbo.sale_lines are hypothetical.
SELECT
    s.sale_id,
    s.customer_name,
    JSON_QUERY(
        (
            SELECT
                l.line_no AS lineNo,
                l.product_name AS product,
                l.quantity AS quantity
            FROM dbo.sale_lines AS l
            WHERE l.sale_id = s.sale_id
            ORDER BY l.line_no
            FOR JSON PATH
        )
    ) AS items
FROM dbo.sales AS s
ORDER BY s.sale_id;
```

`FOR JSON PATH` returns a JSON representation; in nested JSON output, `JSON_QUERY` tells the DBMS to treat it as raw JSON rather than an escaped string. When an API expects a single unified JSON document, design the outer query and `FOR JSON PATH` together consistently. `JSON_ARRAYAGG`/`JSON_OBJECTAGG` exist in newer SQL Server versions/editions; verify your exact version/edition before relying on them.

### 11.5. Oracle Database: `LISTAGG` and `JSON_ARRAYAGG`

Oracle typically uses `LISTAGG` for strings:

```sql
-- Oracle; assumes SALE_LINES has corresponding columns.
SELECT
    sale_id,
    LISTAGG(product_name, ', ')
        WITHIN GROUP (ORDER BY line_no) AS product_names
FROM sale_lines
GROUP BY sale_id;
```

`WITHIN GROUP` sets concatenation order. For groups yielding very long strings, Oracle enforces return-type and configuration size limits; `LISTAGG` in supporting versions includes **overflow** clauses (error or truncate by choice). Never ignore overflow handling on large datasets.

Oracle supports JSON aggregates in appropriate versions:

```sql
-- Oracle: illustrates JSON array aggregation from string values.
SELECT
    sale_id,
    JSON_ARRAYAGG(product_name ORDER BY line_no)
        AS product_names_json
FROM sale_lines
GROUP BY sale_id;
```

Oracle's `JSON_ARRAYAGG` has its own clauses for `NULL` handling, formatting, and return types. When JSON payloads can be large, specify `RETURNING` with an appropriate large type for your version rather than relying on a short default string size. Oracle also has its own collection types; do not treat them as 1-to-1 equivalents of PostgreSQL arrays.

### 11.6. SQLite: `GROUP_CONCAT`, `JSON_GROUP_ARRAY`, `JSON_GROUP_OBJECT`

```sql
-- SQLite: function illustration only; sale_lines must be created first.
SELECT
    sale_id,
    GROUP_CONCAT(product_name, ', ') AS product_names,
    JSON_GROUP_ARRAY(product_name) AS product_names_json
FROM sale_lines
GROUP BY sale_id;
```

SQLite provides JSON aggregates such as `json_group_array` and `json_group_object` in builds with JSON support. `string_agg(X,Y)` is also supported as an alias for `group_concat(X,Y)` in modern releases.

**Element ordering must use syntax supported by your version.** SQLite 3.44.0+ supports `ORDER BY` inside many aggregate calls; for example:

```sql
-- SQLite 3.44.0 and newer.
SELECT
    sale_id,
    GROUP_CONCAT(product_name, ', ' ORDER BY line_no)
        AS names
FROM sale_lines
GROUP BY sale_id;
```

On older SQLite versions, ordering inputs via a subquery requires careful query design and checking the execution plan; never assume an outer `ORDER BY` sorts elements inside an aggregate. When an API depends on guaranteed array order, use a supported SQLite version/pattern and test in your target runtime.

## 12. JSON Object Aggregation Across Dialects

Key–value `(key,value)` rows can be aggregated into a JSON object, though function names and parameter syntax differ:

| DBMS | Typical function/syntax | Notes |
|---|---|---|
| PostgreSQL | `JSONB_OBJECT_AGG(key, value)`, `JSON_OBJECT_AGG(key, value)` | Keys must be non-`NULL`; watch duplicate keys |
| MySQL | `JSON_OBJECTAGG(key, value)` | `NULL` keys are invalid; duplicate keys and execution order can affect results |
| MariaDB | `JSON_OBJECTAGG(key, value)` | Check version/JSON representation and duplicate-key behavior |
| Oracle | `JSON_OBJECTAGG(KEY key_expr VALUE value_expr)` | Options for `NULL` handling, duplicate keys, and return type |
| SQLite | `JSON_GROUP_OBJECT(key, value)` | Output formatting and duplicate-key behavior depend on function/version |
| SQL Server | `FOR JSON PATH` or newer version-specific JSON aggregates | Do not assume every edition has identically named JSON object aggregates |

A MySQL example:

```sql
SELECT
    sale_id,
    JSON_OBJECTAGG(CAST(line_no AS CHAR), product_name)
        AS product_by_line
FROM sale_lines
GROUP BY sale_id;
```

Here `line_no` is cast to a string. Since `(sale_id, line_no)` is the line-items primary key, `line_no` never duplicates within a single order. If you used `product_name` as the key instead, order 1002 has two `Mouse` lines, causing overwrite/ambiguity.

**JSON objects are not ordered arrays.** Even when some DBMSs accept `ORDER BY` to resolve duplicate-key precedence, never assume build order translates into display order of JSON object properties. When order is a primary requirement, use a JSON array with an explicit sort field.

## 13. SQL Standard vs. Dialect Differences

Standard SQL defines concepts such as `ARRAY_AGG`, `LISTAGG`, and SQL/JSON aggregates, yet **real-world implementations vary widely**. Relying on function names alone is never enough to call a query "portable SQL."

### 13.1. Closest Standard Form for Strings: LISTAGG

`LISTAGG(value, delimiter) WITHIN GROUP (ORDER BY key)` is used in Oracle and several other products:

```sql
SELECT
    sale_id,
    LISTAGG(product_name, ', ')
        WITHIN GROUP (ORDER BY line_no) AS names
FROM sale_lines
GROUP BY sale_id;
```

In PostgreSQL, the idiomatic form remains `STRING_AGG(product_name, ', ' ORDER BY line_no)`; in MySQL/MariaDB, `GROUP_CONCAT(... ORDER BY ... SEPARATOR ...)`; and SQL Server uses `STRING_AGG(...) WITHIN GROUP (ORDER BY ...)`. Thus, multi-DBMS applications typically need a **dialect-specific SQL layer** or list assembly in the application tier.

### 13.2. JSON_ARRAYAGG Is Not Necessarily JSON_AGG

Some engines provide `JSON_ARRAYAGG`; PostgreSQL offers `JSON_AGG`/`JSONB_AGG` plus newer SQL/JSON features by version. Never swap function names blindly without verifying:

- What JSON data type is returned?
- Does it keep SQL `NULL` as JSON `null`?
- Is there an option to omit `NULL` values?
- Can elements be sorted inside the aggregate with `ORDER BY`?
- Are there default size limits or return-type truncation?
- On empty input, does it return `NULL` or an empty array per the function's contract?

JSON object aggregates also differ on **duplicate keys and `NULL` keys**. When consistent behavior across multiple engines is mandatory, consider fetching normalized rows from the database and serializing JSON in application code, especially when dialect rules diverge.

## 14. Length, Memory, and Performance

Aggregating many values into one string or JSON payload can turn a small report group into **a massive single value**. Account for:

- **Elements per group**: an order with 5 lines is completely different from a user with millions of events.
- **Element size**: long text descriptions or wide JSON objects add up fast.
- **In-aggregate sorting**: `ORDER BY` may need to sort many elements within every group.
- **Deduplication**: `DISTINCT` adds comparison/hashing/sorting overhead depending on the plan.
- **Payload size**: DBMS, database driver, and API server must all buffer a large value.
- **Transfer time**: huge JSON arrays can dominate API response bandwidth.
- **Function limits**: e.g., MySQL `group_concat_max_len` and Oracle `LISTAGG` overflow limits.
- **Indexes and JOINs**: fetching child rows by parent key and sorting by `line_no` quickly; an index like `(sale_id, line_no)` often helps if aligned with the query.

In our example, `demo_sale_lines` has primary key `(sale_id, line_no)`, which provides an index structure helpful for reading an order's lines in `line_no` order in PostgreSQL. Still, whether the aggregate leverages index order or performs a separate sort depends on the optimizer and plan. Verify with `EXPLAIN`/`EXPLAIN ANALYZE` on representative data rather than drawing conclusions from a six-row sample table.

### 14.1. Do Not Stuff an Entire History into One Value

Suppose a customer has 2 million events. Running `JSON_AGG` over all customer events in one row strains memory, I/O, and response size. Alternatives:

1. Return a **paginated list** from the events table rather than one array holding the entire history.
2. Aggregate **by time window** or bounded batch.
3. Include only strictly required fields in each JSON object.
4. Stream or serialize in the application tier when APIs transfer large datasets.
5. If the goal is search or analytics, return summary metrics instead of full detail payloads.

Collection aggregation is most valuable when group sizes are bounded and the output contract genuinely requires a nested collection.

### 14.2. JSON Output Does Not Automatically Enforce Security

SQL JSON builders do not filter out sensitive fields on their own. If a query selects every column from a child table into a JSON object, the API can accidentally leak internal columns. Project only approved attributes, enforce access-control filters before aggregating, and never treat JSON packaging as a substitute for authorization checks.

## 15. Choosing String, Array, or JSON by Use Case

| Requirement | Usually best aggregation | Reason |
|---|---|---|
| Show a simple "product names" column on a report | String via `STRING_AGG`/`LISTAGG`/`GROUP_CONCAT` | Compact, human-readable directly |
| API needs a list of product names | JSON array | Preserves element boundaries and proper escaping |
| PostgreSQL needs SQL array operators/functions | `ARRAY_AGG` | Homogeneous typed elements, native array operations |
| API needs multi-field line items | JSON array of objects | Each element holds ID/line number, price, quantity |
| Look up an item by unique code | JSON object aggregation | Keyed access, no reliance on ordering |
| Child data needs frequent JOINs, filters, and foreign keys | Keep relational tables; aggregate at query time | Preserves integrity and queryability |
| High element count needing pagination | Do not aggregate everything; return paged rows | Reduces memory and response size |
| Portable output across multiple DBMSs | Dialect-specific SQL or application serialization | Avoids function and return-type mismatches |

### Five Questions to Pick the Right Function

**Step 1 — Is the output for display or for downstream parsing?** If it is just a UI label, a delimited string may suffice. If a client parses it, a JSON array is far safer.

**Step 2 — Does element order matter?** If yes, pick a meaningful sort key (`line_no`, `created_at` plus tie-breaker), then use your DBMS's ordered aggregate syntax.

**Step 3 — How should `NULL` items behave?** Decide whether missing values are dropped, and whether empty parents should return `[]` or `null`.

**Step 4 — Are object keys truly unique?** If not, use an array and store the key inside each object, or pre-aggregate to ensure unique keys.

**Step 5 — How large can groups get?** If results risk growing huge, paginate or return detail rows instead of packing everything into one column.

## 16. Complete Example: Sales Record with Detailed JSON Array

This query combines the parent table, total order amount, and a JSON array of line items; orders with no line items still appear with `total_amount = 0` and `items = []`. PostgreSQL:

```sql
SELECT
    s.sale_id,
    s.customer_name,
    COALESCE(SUM(l.quantity * l.unit_price), 0)
        AS total_amount,
    COALESCE(
        JSONB_AGG(
            JSONB_BUILD_OBJECT(
                'lineNo', l.line_no,
                'product', l.product_name,
                'quantity', l.quantity,
                'unitPrice', l.unit_price
            )
            ORDER BY l.line_no
        ) FILTER (WHERE l.line_no IS NOT NULL),
        '[]'::JSONB
    ) AS items
FROM demo_sales AS s
LEFT JOIN demo_sale_lines AS l
  ON l.sale_id = s.sale_id
GROUP BY s.sale_id, s.customer_name
ORDER BY s.sale_id;
```

Semantic result:

| sale_id | customer_name | total_amount | items |
|---:|---|---:|---|
| 1001 | An | 1620 | Three line-item objects, ordered 1–3 |
| 1002 | Bình | 950 | Three objects, including two separate Mouse lines |
| 1003 | Chi | 0 | `[]` |

This is a clean pattern for a "get order details" API. Benefits:

- **One row per order** via `GROUP BY` on the parent table.
- **Deterministic item order** via `ORDER BY l.line_no` inside `JSONB_AGG`.
- **No fake items on empty orders** via `FILTER`.
- **Clean empty-array semantics** via `COALESCE(..., '[]'::JSONB)`.
- **Numeric values stay numeric** in JSON rather than formatted strings.

When extending the query to include additional child sets such as payments, notes, or shipments, remember the row-multiplication hazard of multiple `LEFT JOIN`s. Pre-aggregate each child table separately before joining them at the order level.

## 17. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Better approach |
|---|---|---|
| Using outer `ORDER BY` to control element order | Sorts only groups; element order stays unguaranteed | Put `ORDER BY` inside the aggregate or use DBMS-appropriate syntax |
| Concatenating strings and treating them as parseable CSV/JSON | Delimiters inside data break parsing | Use JSON arrays / serializers with proper escaping |
| Using `DISTINCT` to fix JOIN row multiplication | Can drop legitimate repeated items | Pre-aggregate each child table before joining |
| Using `ARRAY_AGG` assuming it skips `NULL` like `STRING_AGG` | Produces arrays containing unexpected `NULL` elements | Use `FILTER` or filter inputs beforehand |
| Parent–child `LEFT JOIN` with `JSON_AGG` without filtering placeholder rows | Empty parents become `[null]` or an array with an all-null object | `FILTER (WHERE child_pk IS NOT NULL)` paired with `COALESCE` |
| Expecting aggregates with no rows to return `[]` on every DBMS | API alternates between `NULL` and `[]` | Handle explicitly with `COALESCE` / dialect rules |
| Using product name as a JSON object key | Duplicate names overwrite/lose entries | Use a unique key or pre-aggregate first |
| Assuming SQL arrays and JSON arrays are identical | Confusion over types, operators, and drivers | Pick data type based on use case and DBMS |
| Using `GROUP_CONCAT` for unbounded lists | Risk of silent truncation or oversized values | Enforce limits, paginate, or redesign |
| Copying PostgreSQL `STRING_AGG` verbatim to MySQL | Syntax error | Use `GROUP_CONCAT` or a dialect SQL layer |
| Copying `JSON_ARRAYAGG(... ORDER BY ...)` between MySQL and MariaDB | Version and syntax support differ | Verify exact version documentation |
| Aggregating multiple child sets after joining them together | Cross-multiplying rows before aggregation | CTEs/subqueries aggregating each child set independently |
| Using a JSON object when display order matters | Object property order is unreliable | Use a JSON array with `ORDER BY` |
| Returning sensitive columns inside JSON objects | API may leak unintended fields | Enforce permissions and project only approved attributes |

## 18. Self-Practice Exercises

### Exercise 1. Ordered Product Name List

**Requirement:** in PostgreSQL, return one row per `sale_id` with product names joined by `' | '`, strictly ordered by `line_no`.

**Answer:**

```sql
SELECT
    sale_id,
    STRING_AGG(product_name, ' | ' ORDER BY line_no) AS names
FROM demo_sale_lines
GROUP BY sale_id
ORDER BY sale_id;
```

Order 1001: `Mouse | Keyboard | Gift wrap`. Order 1002: `SQL Book | Mouse | Mouse`.

### Exercise 2. Deduplicated Category Array Without NULLs

**Requirement:** PostgreSQL, return an array of **distinct** categories, excluding `NULL` and sorted by category name.

**Answer:**

```sql
SELECT
    sale_id,
    ARRAY_AGG(DISTINCT category ORDER BY category)
        FILTER (WHERE category IS NOT NULL) AS categories
FROM demo_sale_lines
GROUP BY sale_id;
```

Order 1001: `['electronics']`. Order 1002: `['books','electronics']`.

### Exercise 3. JSON for Empty Orders

**Requirement:** include order `1003` even without line items, returning `items = []` rather than an array containing an object of `null` fields.

**Answer:**

```sql
SELECT
    s.sale_id,
    COALESCE(
        JSONB_AGG(
            JSONB_BUILD_OBJECT(
                'lineNo', l.line_no,
                'product', l.product_name
            )
            ORDER BY l.line_no
        ) FILTER (WHERE l.line_no IS NOT NULL),
        '[]'::JSONB
    ) AS items
FROM demo_sales s
LEFT JOIN demo_sale_lines l ON l.sale_id = s.sale_id
GROUP BY s.sale_id
ORDER BY s.sale_id;
```

`FILTER` excludes the `LEFT JOIN` placeholder row, and `COALESCE` supplies the empty array.

### Exercise 4. Pick the Right Aggregate

**Scenario:** an API must return a list of product codes for the client to iterate over, and codes may contain commas.

**Answer:** use a JSON array (or a SQL array if both client and DBMS explicitly support it), **never an unescaped comma-delimited string**. JSON preserves element boundaries and handles escaping special characters.

### Exercise 5. Port STRING_AGG to MySQL

**Requirement:** write the MySQL equivalent of `STRING_AGG(product_name, ', ' ORDER BY line_no)`.

**Answer:**

```sql
SELECT
    sale_id,
    GROUP_CONCAT(product_name ORDER BY line_no SEPARATOR ', ') AS names
FROM sale_lines
GROUP BY sale_id;
```

Check `group_concat_max_len` if lists can grow long, and never assume `GROUP_CONCAT` returns unbounded text.

### Exercise 6. Count Elements in a JSON Array Accurately

**Scenario:** an order has three line items, one of which has `category = NULL`. If you run `JSONB_AGG(category ORDER BY line_no)` in PostgreSQL, how many elements are in the array?

**Answer:** **three elements**, one of which is JSON `null`. By contrast, `STRING_AGG(category, ', ' ORDER BY line_no)` skips the `NULL` input. To include only known categories in the JSON array, filter beforehand or use `FILTER`.

### Exercise 7. Why Does JSON_OBJECT_AGG Lose Information?

**Scenario:** order 1002 has two `Mouse` lines. Build a JSON object using `product_name` as key and `quantity` as value.

**Answer:** key `Mouse` collides; depending on the DBMS and JSON type, one value overwrites the other or behaves inconsistently, so the object no longer represents **two separate lines**. Use a JSON array of objects with `line_no`, or group by product ID and sum quantities first if you want per-product totals.

### Exercise 8. Joining Two One-to-Many Relationships

**Scenario:** an order has 3 line items and 2 notes. A query left-joins both child tables and runs `JSONB_AGG` on each side—how many intermediate rows does it feed in without separate pre-aggregation?

**Answer:** up to **6 intermediate rows** for that order in this example, duplicating both line items and notes. The fix is aggregating each child table by `sale_id` in its own subquery/CTE before joining to the parent table.

## Conclusion

String, array, and JSON aggregation all solve the task of **collecting multiple values into one grouped output**, yet they are not interchangeable:

- **Strings** (`STRING_AGG`, `LISTAGG`, `GROUP_CONCAT`) are convenient for display, but delimiters do not preserve structure on their own.
- **SQL arrays** (`ARRAY_AGG`) keep typed elements and support native array operations in supporting DBMSs.
- **JSON arrays/objects** (`JSON_AGG`, `JSONB_AGG`, `JSON_ARRAYAGG`, `JSON_OBJECTAGG`, and variants) fit structured data exports, provided you manage duplicate keys, `NULL`s, element order, and return types.

When writing these queries, explicitly specify **grouping, element ordering, missing-value handling, duplicate policy, and empty-set behavior**. When porting across DBMSs, verify exact function names, `ORDER BY`/`DISTINCT` syntax, length limits, and return types. And if the result combines multiple one-to-many child sets, **aggregate each child set before joining** to prevent row multiplication. Following these principles keeps your collection aggregations accurate and reliable for reports, applications, and APIs.

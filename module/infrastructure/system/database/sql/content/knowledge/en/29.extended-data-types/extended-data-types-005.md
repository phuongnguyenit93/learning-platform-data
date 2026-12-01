# Expanding JSON Arrays into Rows Across SQL Dialects

In JSON data, an order can hold multiple products in an `items` field:

```json
{
  "orderId": 101,
  "customer": "C1",
  "items": [
    {"sku": "BK-01", "qty": 2, "unitPrice": 50.00},
    {"sku": "PEN-02", "qty": 3, "unitPrice": 5.00}
  ]
}
```

One row in the orders table holds **a JSON array with two elements**. When you need to join against a product catalog, check inventory, calculate total revenue, or export tabular output, you usually want to **expand the array** (*expand/unnest/shred/flatten*) into **two SQL rows**:

| order_id | position | sku | qty | unit_price |
| ---: | ---: | --- | ---: | ---: |
| 101 | 1 | BK-01 | 2 | 50.00 |
| 101 | 2 | PEN-02 | 3 | 5.00 |

This is the transformation:

```text
One parent row
   │
   ├── JSON array element #1 ──> one child row
   │
   └── JSON array element #2 ──> one child row

1 parent row + 2-element array
           ↓
2 result rows sharing the same order_id
```

**SQL does not have one identical JSON expansion syntax across all DBMSs.** Common dialect approaches include:

- **PostgreSQL:** `jsonb_array_elements`, `jsonb_array_elements_text`, `jsonb_to_recordset`, `LATERAL`, and `WITH ORDINALITY`.
- **MySQL 8.0:** `JSON_TABLE` with paths `'$[*]'` or `'$.items[*]'`, `PATH` columns, and `FOR ORDINALITY`.
- **SQL Server:** `OPENJSON` combined with `CROSS APPLY` or `OUTER APPLY`, optionally using `WITH` to map columns.
- **Oracle Database:** `JSON_TABLE` with `PATH` columns and `FOR ORDINALITY`.
- **SQLite:** table-valued functions `json_each` for one level and `json_tree` for nested structures.
- **Analytical engines:** BigQuery uses `UNNEST` with JSON functions; Snowflake uses `LATERAL FLATTEN`.

This lesson belongs to **Database SQL → Extended Data Types → Expanding JSON Arrays into Rows Across SQL Dialects**. The focus is **preserving exact row counts, values, ordering, and parent keys**, while handling missing arrays, empty arrays, `null`, mistyped data, nested arrays, and writing expanded rows into relational tables.

---

## 1. Distinguishing JSON objects, JSON arrays, and JSON scalars

JSON has several value kinds:

| JSON | Kind | Can be expanded directly into multiple elements? |
| --- | --- | --- |
| `[1, 2, 3]` | Array | Yes: three elements |
| `[{"sku":"A"},{"sku":"B"}]` | Array of objects | Yes: two elements |
| `[]` | Empty array | Yes, producing **0 element rows** |
| `{"sku":"A"}` | Object | Not an array; must define how to handle |
| `"A"` | Scalar string | Not an array |
| `42` | Scalar number | Not an array |
| `null` | JSON null | Not an array |
| SQL `NULL` | Missing SQL value | Neither JSON string `"null"` nor JSON null |

For the document:

```json
{"items":[{"sku":"A"},{"sku":"B"}]}
```

you must provide the path to the `items` array. When the root document itself is:

```json
[{"sku":"A"},{"sku":"B"}]
```

the path is the root array, typically written as `'$[*]'` in SQL/JSON path or passed directly to PostgreSQL's expansion function.

### A JSON element is not necessarily an object

Two valid arrays:

```json
["SQL", "Java", "Python"]
```

```json
[null, {"sku":"BK-01","qty":2}, 7]
```

The first array holds strings. The second holds **mixed element types**. If you assume every element is an object and try to project `sku`/`qty` into typed columns, you must choose whether to **skip, retain for error reporting, or reject** elements violating the schema.

**Array expansion is only a structural transformation. It does not automatically validate business correctness of input data.**

## 2. Relational model: parent rows, child rows, and row multiplicity

Suppose an `orders` table has the rows:

| order_id | items |
| ---: | --- |
| 101 | `[{"sku":"A"},{"sku":"B"}]` |
| 102 | `[]` |
| 103 | `items` property does not exist |

If using a `CROSS JOIN`-style join to the expansion function:

- Order 101 produces **2 rows**.
- Order 102 produces **0 rows**.
- Order 103 has a missing path; default behavior typically produces **0 rows**.

Only order 101 remains in the result. That is right when the requirement is: **"get items that actually exist in the array."**

If the requirement is **"keep all orders, even orders with no items,"** you must use an appropriate **LEFT JOIN / OUTER APPLY** form. Orders 102 and 103 then appear as **one parent row with SQL NULL element columns**, which is **not an actual item**.

### Row count rules

For an inner expansion:

```text
Result rows = sum of array element counts across selected parent rows
```

For a left-outer expansion retaining parent rows, when each parent expands one array:

```text
Result rows = sum of MAX(1, array element count) per parent row
```

The second formula produces **null-extended** rows when an array has 0 elements; never count those rows as real items.

### Watch out when joining additional tables

If each item joins to multiple promotions, the output **multiplies further** by the number of matching promotions. That is a property of one-to-many JOINs, not a JSON duplication bug. Always track the *grain* of the result before aggregating.

## 3. Three things to decide before writing SQL

1. **Where is the JSON source?** Table column, JSON literal, JSON string, or native JSON/JSONB type?
2. **Where is the array path?** Root `'$[*]'`, `'$.items[*]'`, or nested like `'$.shipments[*].items[*]'`?
3. **What result grain do you want?** One row per item, one row per order even without items, or aggregated per SKU?

Also determine:

- Is each item a scalar or an object?
- Is the **array position** needed to preserve order?
- How should empty arrays, missing keys, `null`, and wrong types be handled?
- When a column like `qty` has the wrong type, should it **skip the row, return NULL, or raise an error**?
- Are you writing into a relational table or only reading?
- What is the target DBMS and version?

These answers determine both syntax and semantics.

---

## 4. PostgreSQL: creating a test dataset

The primary hands-on section uses **PostgreSQL**, because `jsonb` and `LATERAL` make each step explicit. Use a **separate test database/schema**, never production tables.

Create the table:

```sql
CREATE TABLE lab_json_orders_364 (
    order_id INTEGER PRIMARY KEY,
    payload  JSONB NOT NULL
);
```

Load intentional test cases:

```sql
INSERT INTO lab_json_orders_364 (order_id, payload)
VALUES
(
    101,
    '{
      "customer":"C1",
      "items":[
        {"sku":"BK-01","qty":2,"unitPrice":50.00},
        {"sku":"PEN-02","qty":3,"unitPrice":5.00}
      ]
    }'::jsonb
),
(
    102,
    '{"customer":"C2","items":[]}'::jsonb
),
(
    103,
    '{"customer":"C3"}'::jsonb
),
(
    104,
    '{"customer":"C4","items":null}'::jsonb
),
(
    105,
    '{
      "customer":"C5",
      "items":[{"sku":"BAG-03","qty":null,"unitPrice":120.00}]
    }'::jsonb
),
(
    106,
    '{"customer":"C6","items":"not-an-array"}'::jsonb
),
(
    107,
    '{
      "customer":"C7",
      "items":[null,{"sku":"PEN-02","qty":1,"unitPrice":5.00}]
    }'::jsonb
);
```

The data covers seven cases:

| order_id | Status of `items` | Array element count |
| ---: | --- | ---: |
| 101 | Two valid objects | 2 |
| 102 | Empty array `[]` | 0 |
| 103 | Missing `items` property | Undefined; treat as 0 |
| 104 | `items` property holds JSON `null` | Not an array |
| 105 | Array with one object where `qty: null` | 1 |
| 106 | `items` is a string, not an array | Invalid for the desired operation |
| 107 | Array containing JSON `null` and one object | 2 |

Separating **empty array**, **missing array**, **JSON null**, and **an element that is JSON null** is essential to avoid miscounting.

## 5. PostgreSQL: jsonb_array_elements

The function:

```sql
jsonb_array_elements(jsonb_array)
```

returns a set of rows, each containing **one JSONB element** of the input array.

Standalone example:

```sql
SELECT elem
FROM jsonb_array_elements(
    '[{"sku":"A","qty":2},{"sku":"B","qty":3}]'::jsonb
) AS x(elem);
```

Logical output:

| elem |
| --- |
| `{"qty":2,"sku":"A"}` |
| `{"qty":3,"sku":"B"}` |

PostgreSQL `jsonb` normalizes object representations and **does not guarantee preserving object key order**. That differs from **array element order**, which is meaningful and preserved by position.

### Extracting columns from each item

```sql
SELECT
    elem ->> 'sku' AS sku,
    (elem ->> 'qty')::INTEGER AS qty
FROM jsonb_array_elements(
    '[{"sku":"A","qty":2},{"sku":"B","qty":3}]'::jsonb
) AS x(elem);
```

- `elem -> 'sku'` gets the key's JSONB value.
- `elem ->> 'sku'` gets the value as **SQL text**.
- `::INTEGER` casts text to integer; fails if a value like `"abc"` cannot parse.
- `->>` on a missing property or JSON null returns SQL NULL without raising a business error.

This example is only safe when the input is verified to be an array of objects with valid integer `qty`.

## 6. PostgreSQL: from an array column to rows with LATERAL

To expand `payload.items` for each order:

```sql
SELECT
    o.order_id,
    e.elem ->> 'sku' AS sku,
    e.elem ->> 'qty' AS qty_text
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL
    jsonb_array_elements(o.payload -> 'items') AS e(elem)
WHERE o.order_id = 101;
```

Two result rows:

| order_id | sku | qty_text |
| ---: | --- | --- |
| 101 | BK-01 | 2 |
| 101 | PEN-02 | 3 |

### Why is LATERAL needed?

The expansion function for the **current row** must reference `o.payload`. `LATERAL` allows a later `FROM` item to reference columns from an earlier `FROM` item:

```text
for each order o:
    evaluate jsonb_array_elements(o.payload -> 'items')
    emit one result row for each array element
```

PostgreSQL allows table functions to reference preceding table columns even without an explicit `LATERAL` keyword. However, writing `CROSS JOIN LATERAL` explicitly clarifies the **per-row correlation**.

### Beware of non-array data

The query above filtered to order 101, where `items` is known to be an array. If run across all seven rows, order 104 (JSON null) or 106 (string) causes the function to **error because the input is not an array**.

Do not assume "empty arrays return 0 rows" applies safely to **all JSON types**.

## 7. PostgreSQL: safely normalizing input to an array

A pattern when the schema allows rows with missing or mistyped arrays:

```sql
SELECT
    o.order_id,
    e.elem
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(o.payload -> 'items') = 'array'
        THEN o.payload -> 'items'
        ELSE '[]'::jsonb
    END
) AS e(elem)
ORDER BY o.order_id;
```

The condition:

```sql
jsonb_typeof(o.payload -> 'items') = 'array'
```

is true only when `items` is actually a JSON array.

| Value of `items` | `jsonb_typeof` | Array passed to function |
| --- | --- | --- |
| `[{"sku":"A"}]` | `array` | Original array |
| `[]` | `array` | `[]` |
| Missing property | SQL NULL | `[]` |
| JSON `null` | `null` | `[]` |
| `"not-an-array"` | `string` | `[]` |

This pattern **chooses to treat mistyped arrays** as having no items. That is a **business decision**, not universally right for every app. In an ingestion pipeline, you should usually **log an error or reject order 106** rather than silently treating it as 0 products.

### Detecting malformed rows before expansion

```sql
SELECT
    order_id,
    jsonb_typeof(payload -> 'items') AS items_type
FROM lab_json_orders_364
WHERE jsonb_typeof(payload -> 'items') IS DISTINCT FROM 'array'
ORDER BY order_id;
```

In the sample, this catches orders 103, 104, and 106 because `items` is missing, JSON null, or a string. Applications can distinguish them further using `payload ? 'items'`.

---

## 8. PostgreSQL: WITH ORDINALITY preserves array position

SQL query row order is **never guaranteed** without `ORDER BY`, even though expansion functions typically emit elements in array order. To reconstruct item ordering, capture **position**.

```sql
SELECT
    o.order_id,
    e.ordinal,
    e.elem ->> 'sku' AS sku,
    e.elem ->> 'qty' AS qty_text
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(o.payload -> 'items') = 'array'
        THEN o.payload -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(elem, ordinal)
WHERE o.order_id = 101
ORDER BY o.order_id, e.ordinal;
```

Result:

| order_id | ordinal | sku | qty_text |
| ---: | ---: | --- | --- |
| 101 | 1 | BK-01 | 2 |
| 101 | 2 | PEN-02 | 3 |

### Ordinality starts at 1 in PostgreSQL

`WITH ORDINALITY` generates a 1-based sequence column starting at **1** for the rows returned by the function.

Do not confuse this with JSON path syntaxes that use **0-based array indexes**:

```sql
SELECT
    payload #>> '{items,0,sku}' AS first_sku,
    payload #>> '{items,1,sku}' AS second_sku
FROM lab_json_orders_364
WHERE order_id = 101;
```

Here:

- `items,0` is the **first** element.
- `items,1` is the **second** element.
- `WITH ORDINALITY` assigns them **1** and **2**, respectively.

When storing positions in a relational table, decide on **1-based ordinal** vs. **0-based offset** and convert consistently.

### Filtering can leave gaps in ordinal values

If you filter out the first item:

```sql
WHERE e.ordinal > 1
```

the result retains `ordinal = 2`, rather than renumbering to 1. Ordinal is the **original position**, not a post-filter row number.

## 9. PostgreSQL: CROSS JOIN LATERAL vs. LEFT JOIN LATERAL

The two most common forms:

```sql
-- Keep only orders with actual items:
CROSS JOIN LATERAL jsonb_array_elements(...) AS e(elem)
```

and:

```sql
-- Keep orders even when expansion returns 0 rows:
LEFT JOIN LATERAL jsonb_array_elements(...) AS e(elem)
    ON TRUE
```

Full example runnable across all seven orders:

```sql
SELECT
    o.order_id,
    e.ordinal,
    e.elem ->> 'sku' AS sku,
    e.elem ->> 'qty' AS qty_text
FROM lab_json_orders_364 AS o
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(o.payload -> 'items') = 'array'
        THEN o.payload -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(elem, ordinal)
    ON TRUE
ORDER BY o.order_id, e.ordinal;
```

Logical output:

| order_id | ordinal | sku | qty_text | Meaning |
| ---: | ---: | --- | --- | --- |
| 101 | 1 | BK-01 | 2 | First item |
| 101 | 2 | PEN-02 | 3 | Second item |
| 102 | SQL NULL | SQL NULL | SQL NULL | No items; parent row retained |
| 103 | SQL NULL | SQL NULL | SQL NULL | Missing items; parent row retained |
| 104 | SQL NULL | SQL NULL | SQL NULL | items is JSON null |
| 105 | 1 | BAG-03 | SQL NULL | Object exists, qty is JSON null |
| 106 | SQL NULL | SQL NULL | SQL NULL | Wrong array type, coerced to empty |
| 107 | 1 | SQL NULL | SQL NULL | **A real JSON null element** |
| 107 | 2 | PEN-02 | 1 | A valid object |

Critical distinction:

- Order **102** has `ordinal IS NULL` → no elements expanded.
- Order **107, ordinal=1** has `ordinal=1` → **a real array element exists**, even though it holds JSON null.
- Item **105, ordinal=1** has `qty_text IS NULL` → an item exists; only `qty` is null.

Never use `sku IS NULL` alone to conclude an order has no items.

## 10. PostgreSQL: COUNT(*) miscounts easily with LEFT JOIN

To **count elements in each array**, count the ordinal column from the expansion:

```sql
SELECT
    o.order_id,
    COUNT(e.ordinal) AS array_element_count
FROM lab_json_orders_364 AS o
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(o.payload -> 'items') = 'array'
        THEN o.payload -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(elem, ordinal)
    ON TRUE
GROUP BY o.order_id
ORDER BY o.order_id;
```

Result:

| order_id | array_element_count |
| ---: | ---: |
| 101 | 2 |
| 102 | 0 |
| 103 | 0 |
| 104 | 0 |
| 105 | 1 |
| 106 | 0 |
| 107 | 2 |

Why not use `COUNT(*)`?

Because `LEFT JOIN` retains **one SQL null-extended row** for orders 102/103/104/106; `COUNT(*)` would count each of them as **1**, even though their arrays contain no items.

Why use `COUNT(e.ordinal)` instead of `COUNT(e.elem)`?

`ordinal` is non-NULL for **every real element**, including JSON null elements. The JSONB `elem` column holding JSON `null` differs from SQL NULL on left-extended rows. Counting `ordinal` clearly expresses **counting element positions**.

---

## 11. JSON null, SQL NULL, and non-existent properties

Distinguish three cases:

```json
{"qty":null}
```

```json
{}
```

```text
No element row (due to LEFT JOIN expanding an empty array)
```

All three cause `qty_text` to become SQL NULL after `->>`, yet they mean different things.

### 11.1. JSON null is a JSON value

```sql
SELECT
    jsonb_typeof('null'::jsonb) AS type_of_json_null,
    jsonb_typeof(NULL::jsonb) AS type_of_sql_null;
```

Result:

| type_of_json_null | type_of_sql_null |
| --- | --- |
| `null` (data type string) | SQL NULL |

`jsonb_typeof('null'::jsonb)` returns text `'null'`; this is **not** SQL NULL.

### 11.2. Distinguishing missing keys from keys with JSON null

```sql
SELECT
    order_id,
    payload ? 'items' AS has_items_key,
    jsonb_typeof(payload -> 'items') AS items_type
FROM lab_json_orders_364
WHERE order_id IN (102, 103, 104, 106)
ORDER BY order_id;
```

Expected:

| order_id | has_items_key | items_type |
| ---: | --- | --- |
| 102 | true | array |
| 103 | false | SQL NULL |
| 104 | true | null |
| 106 | true | string |

This information is essential if the API distinguishes:

- Field **omitted**.
- Field sent with JSON `null` (e.g., intending to clear the value).
- Field sent with `[]` (e.g., intending to remove all items).
- Field sent violating schema.

### 11.3. Distinguishing missing qty, JSON null, and valid number

For an item object in PostgreSQL:

```sql
SELECT
    e.elem ? 'qty' AS has_qty_key,
    jsonb_typeof(e.elem -> 'qty') AS qty_type,
    e.elem ->> 'qty' AS qty_text
FROM jsonb_array_elements(
    '[{"qty":2},{"qty":null},{}]'::jsonb
) AS e(elem);
```

Three cases:

1. `{"qty":2}` → key exists; type `number`; text `'2'`.
2. `{"qty":null}` → key exists; type `null`; text SQL NULL.
3. `{}` → key missing; type SQL NULL; text SQL NULL.

`COALESCE(elem->>'qty','0')` **collapses** missing and JSON null into `'0'`. Only do this if business rules treat both identically.

## 12. jsonb_array_elements_text for scalar arrays

If an array contains only strings:

```json
["SQL","Java","Python"]
```

use:

```sql
SELECT
    e.ordinal,
    e.value
FROM jsonb_array_elements_text(
    '["SQL","Java","Python"]'::jsonb
) WITH ORDINALITY AS e(value, ordinal)
ORDER BY e.ordinal;
```

| ordinal | value |
| ---: | --- |
| 1 | SQL |
| 2 | Java |
| 3 | Python |

### Numeric array

```sql
SELECT
    e.ordinal,
    e.value_text::INTEGER AS quantity
FROM jsonb_array_elements_text(
    '[2,3,5]'::jsonb
) WITH ORDINALITY AS e(value_text, ordinal);
```

Returns three numbers `2, 3, 5`.

### Array containing JSON null

```sql
SELECT
    e.ordinal,
    e.value_text
FROM jsonb_array_elements_text(
    '["A",null,"B"]'::jsonb
) WITH ORDINALITY AS e(value_text, ordinal);
```

The `null` element has **ordinal=2**, while `value_text` is SQL NULL. To distinguish JSON null from a left-join placeholder row, keep `ordinal` or use `jsonb_array_elements` to preserve JSONB values.

### Do not cast arbitrarily

`"abc"::INTEGER` fails with a cast error. When data can be mistyped, inspect the JSON type first or use a staging step and safe conversion mechanisms per DBMS.

---

## 13. PostgreSQL: mapping item objects to typed columns

For uniform arrays of objects with a stable schema, PostgreSQL offers:

```sql
jsonb_to_recordset(...)
```

Standalone example:

```sql
SELECT
    x.sku,
    x.qty,
    x."unitPrice"
FROM jsonb_to_recordset(
    '[
      {"sku":"BK-01","qty":2,"unitPrice":50.00},
      {"sku":"PEN-02","qty":3,"unitPrice":5.00}
    ]'::jsonb
) AS x(
    sku TEXT,
    qty INTEGER,
    "unitPrice" NUMERIC(12, 2)
);
```

The output has typed SQL columns:

| sku | qty | unitPrice |
| --- | ---: | ---: |
| BK-01 | 2 | 50.00 |
| PEN-02 | 3 | 5.00 |

### Why are there double quotes around unitPrice?

The JSON key `unitPrice` uses camelCase. PostgreSQL folds unquoted SQL identifiers to lowercase. Declaring:

```sql
"unitPrice" NUMERIC(12,2)
```

matches the exact JSON property name `unitPrice`. In real queries, you can use `elem ->> 'unitPrice' AS unit_price` to expose a clean snake_case column name.

### Limitations of jsonb_to_recordset

This function expects an **array of objects**. If the array contains scalars or JSON null like order 107, do not assume every element turns into an empty object. Mistyped values when casting to `INTEGER`/`NUMERIC` raise errors.

With mixed data or when position is needed, the reliable pattern is:

1. `jsonb_array_elements ... WITH ORDINALITY`.
2. Inspect `jsonb_typeof(elem)`.
3. Extract fields per schema.
4. Validate and cast according to application policy.

## 14. PostgreSQL: handling non-objects and mistyped data safely

If data contains JSON null or scalar elements, use a `SELECT` to classify them:

```sql
SELECT
    o.order_id,
    e.ordinal,
    jsonb_typeof(e.elem) AS element_type,
    CASE
        WHEN jsonb_typeof(e.elem) = 'object'
        THEN e.elem ->> 'sku'
        ELSE NULL
    END AS sku,
    CASE
        WHEN jsonb_typeof(e.elem -> 'qty') = 'number'
        THEN (e.elem ->> 'qty')::NUMERIC
        ELSE NULL
    END AS qty_number
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(o.payload -> 'items') = 'array'
        THEN o.payload -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(elem, ordinal)
ORDER BY o.order_id, e.ordinal;
```

In the sample:

- Object items with numeric `qty` convert to `NUMERIC`.
- Item `{"qty":null}` gets `qty_number IS NULL`.
- Order 107's JSON null element gets `element_type='null'` with other fields NULL.
- Orders 102/103/104/106 emit no element rows because of `CROSS JOIN` and empty fallback arrays.

### Detecting schema-violating items

Example filtering elements that are not objects or lack a string SKU / numeric qty:

```sql
WITH expanded AS (
    SELECT
        o.order_id,
        e.ordinal,
        e.elem
    FROM lab_json_orders_364 AS o
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(o.payload -> 'items') = 'array'
            THEN o.payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS e(elem, ordinal)
)
SELECT
    order_id,
    ordinal,
    elem,
    jsonb_typeof(elem) AS element_type
FROM expanded
WHERE jsonb_typeof(elem) IS DISTINCT FROM 'object'
   OR jsonb_typeof(elem -> 'sku') IS DISTINCT FROM 'string'
   OR jsonb_typeof(elem -> 'qty') IS DISTINCT FROM 'number'
ORDER BY order_id, ordinal;
```

This catches order 105 (`qty=null`) and order 107's first element (JSON null).

**A JSON type filter does not replace full business validation.** `-2` is still a JSON number; an empty string SKU is still a JSON string. Add range checks, foreign key checks, and record rules.

---

## 15. PostgreSQL: nested JSON arrays

JSON can have a structure like:

```json
{
  "shipments": [
    {
      "shipmentId": "S1",
      "items": [
        {"sku":"A","qty":2},
        {"sku":"B","qty":1}
      ]
    },
    {
      "shipmentId": "S2",
      "items": [
        {"sku":"C","qty":4}
      ]
    }
  ]
}
```

To produce one row per item in each shipment, expand **two levels**:

```sql
WITH doc AS (
    SELECT
        '{
          "shipments":[
            {"shipmentId":"S1",
             "items":[{"sku":"A","qty":2},{"sku":"B","qty":1}]},
            {"shipmentId":"S2",
             "items":[{"sku":"C","qty":4}]}
          ]
        }'::jsonb AS payload
)
SELECT
    s.shipment_pos,
    s.shipment ->> 'shipmentId' AS shipment_id,
    i.item_pos,
    i.item ->> 'sku' AS sku,
    (i.item ->> 'qty')::INTEGER AS qty
FROM doc AS d
CROSS JOIN LATERAL
    jsonb_array_elements(d.payload -> 'shipments')
    WITH ORDINALITY AS s(shipment, shipment_pos)
CROSS JOIN LATERAL
    jsonb_array_elements(s.shipment -> 'items')
    WITH ORDINALITY AS i(item, item_pos)
ORDER BY s.shipment_pos, i.item_pos;
```

Result:

| shipment_pos | shipment_id | item_pos | sku | qty |
| ---: | --- | ---: | --- | ---: |
| 1 | S1 | 1 | A | 2 |
| 1 | S1 | 2 | B | 1 |
| 2 | S2 | 1 | C | 4 |

### Why keep both positions?

`item_pos=1` can appear inside **every shipment**. The relative position identifier in the document is the pair:

```text
(shipment_pos, item_pos)
```

not `item_pos` alone.

In real data, either level may be missing, empty, or mistyped; apply the **array guard** pattern from section 7 at each level if input schemas are not strictly guaranteed.

## 16. PostgreSQL: filtering arrays and post-expansion filters

To keep only items with `qty >= 2`:

```sql
WITH expanded AS (
    SELECT
        o.order_id,
        e.ordinal,
        e.elem
    FROM lab_json_orders_364 AS o
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(o.payload -> 'items') = 'array'
            THEN o.payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS e(elem, ordinal)
)
SELECT
    order_id,
    ordinal,
    elem ->> 'sku' AS sku,
    (elem ->> 'qty')::NUMERIC AS qty
FROM expanded
WHERE jsonb_typeof(elem -> 'qty') = 'number'
  AND (elem ->> 'qty')::NUMERIC >= 2
ORDER BY order_id, ordinal;
```

The goal is keeping elements with quantity 2 or greater. When data has unconvertible values, relying on one `WHERE` predicate to guard a cast in another predicate **is not a universally safe validation mechanism** because the optimizer can reorder expression evaluation.

A safer pattern is using `CASE` directly in the conversion expression so casting only executes when the JSON type matches:

```sql
WITH expanded AS (
    SELECT
        o.order_id,
        e.ordinal,
        e.elem,
        CASE
            WHEN jsonb_typeof(e.elem -> 'qty') = 'number'
            THEN (e.elem ->> 'qty')::NUMERIC
            ELSE NULL
        END AS qty_num
    FROM lab_json_orders_364 AS o
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(o.payload -> 'items') = 'array'
            THEN o.payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS e(elem, ordinal)
)
SELECT order_id, ordinal, elem ->> 'sku' AS sku, qty_num
FROM expanded
WHERE qty_num >= 2
ORDER BY order_id, ordinal;
```

If the schema requires **positive integers**, additionally verify integrality, value bounds, and overflow handling rather than relying on `NUMERIC >= 2` alone.

### Preserving original position

Suppose the first item fails the filter while the second passes. `ordinal` remains **2** in the result because it reflects the array position before filtering.

---

## 17. PostgreSQL: aggregating after expansion

A primary reason to expand items is calculating revenue per SKU. On validated data:

```sql
SELECT
    e.elem ->> 'sku' AS sku,
    SUM(
        (e.elem ->> 'qty')::NUMERIC
        *
        (e.elem ->> 'unitPrice')::NUMERIC
    ) AS amount
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL jsonb_array_elements(
    o.payload -> 'items'
) AS e(elem)
WHERE o.order_id = 101
GROUP BY e.elem ->> 'sku'
ORDER BY sku;
```

For order 101:

| sku | amount |
| --- | ---: |
| BK-01 | 100.00 |
| PEN-02 | 15.00 |

Total is **115.00**.

### Why select only order 101?

Because section 17 uses direct casts, and order 101's `items` is known to contain two valid objects. Across a table with order 106 (string items) or 107 (JSON null item), aggregating system-wide requires **normalizing and validating** as shown in earlier sections.

### Calculation grain

After expansion, the input grain is:

```text
(order_id, item_position)
```

After `GROUP BY sku`, the grain becomes:

```text
(sku)
```

If a SKU appears multiple times within or across orders, `SUM` adds matching lines. If you join with a one-to-many promotions table before summing without controlling relationships, totals get **multiplied**.

### Unit prices represent money

When `unitPrice` represents currency, cast to exact `NUMERIC/DECIMAL` scaled for your currency rather than `FLOAT` expecting exact decimal math.

---

## 18. PostgreSQL: filtering orders by JSON content without expanding

Not every query requires expanding the whole array. If you only want to **find orders containing SKU BK-01**, consider the `jsonb` containment operator:

```sql
SELECT order_id
FROM lab_json_orders_364
WHERE payload @> '{"items":[{"sku":"BK-01"}]}'::jsonb;
```

The `@>` operator tests containment under `jsonb` semantics. On the sample data, order 101 matches.

### When to expand vs. query inside JSON?

| Goal | Suitable option |
| --- | --- |
| Return **one row per item** | Expand with `jsonb_array_elements` |
| Count/stat items per order | Expand or use array length if validated |
| Find **orders with at least one matching item** | Containment/path predicate or `EXISTS`, per requirement |
| Retrieve items with array positions | Expand with `WITH ORDINALITY` |
| JOIN each SKU to catalog tables | Expand items into rows |
| Search a key across millions of documents | Consider JSONB indexing and benchmark |

A GIN index on `jsonb` can accelerate **certain JSON search operators**, yet it does not automatically make `jsonb_array_elements` or arbitrary aggregations fast.

**Do not expand entire JSON arrays just to check whether an element exists** when a well-indexed predicate solves it more cleanly.

---

## 19. MySQL 8.0: JSON_TABLE to turn arrays into relations

In modern MySQL, `JSON_TABLE` is the primary mechanism for projecting a JSON document along a path into typed relational columns.

Standalone pattern:

```sql
SELECT
    jt.ordinal,
    jt.sku,
    jt.qty
FROM JSON_TABLE(
    '[
      {"sku":"BK-01","qty":2},
      {"sku":"PEN-02","qty":3}
    ]',
    '$[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        sku VARCHAR(40) PATH '$.sku',
        qty INT PATH '$.qty'
    )
) AS jt
ORDER BY jt.ordinal;
```

Result:

| ordinal | sku | qty |
| ---: | --- | ---: |
| 1 | BK-01 | 2 |
| 2 | PEN-02 | 3 |

### Components

- First argument is the source JSON expression.
- `'$[*]'` selects **each element of the root array** to generate a row.
- `COLUMNS(...)` defines SQL columns extracted from each element.
- `FOR ORDINALITY` assigns a **1-based** position.
- `PATH '$.sku'` reads `sku` inside the **current item**, not the whole document.

MySQL `JSON_TABLE` is available in MySQL 8.0 (from early 8.0 releases); verify your server version. Never copy this syntax to MySQL 5.7.

## 20. MySQL: JSON_TABLE from each order's column

Suppose MySQL has a table:

```sql
CREATE TABLE lab_json_orders_mysql_364 (
    order_id INT PRIMARY KEY,
    payload JSON NOT NULL
);
```

Load data:

```sql
INSERT INTO lab_json_orders_mysql_364 (order_id, payload)
VALUES
    (101, '{
       "customer":"C1",
       "items":[
         {"sku":"BK-01","qty":2},
         {"sku":"PEN-02","qty":3}
       ]
    }'),
    (102, '{"customer":"C2","items":[]}'),
    (103, '{"customer":"C3"}');
```

Expand into rows:

```sql
SELECT
    o.order_id,
    jt.ordinal,
    jt.sku,
    jt.qty
FROM lab_json_orders_mysql_364 AS o
JOIN JSON_TABLE(
    o.payload,
    '$.items[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        sku VARCHAR(40) PATH '$.sku',
        qty INT PATH '$.qty'
    )
) AS jt ON TRUE
ORDER BY o.order_id, jt.ordinal;
```

Inner result: only order 101 yields two rows. Orders 102 and 103 have no elements at `$.items[*]` and emit no item rows.

### MySQL JSON_TABLE has lateral semantics

`JSON_TABLE` can reference columns from preceding tables in the `FROM` clause natively; you do not need—and MySQL does not use—PostgreSQL's `LATERAL JSON_TABLE(...)` syntax.

### Retaining orders without items using LEFT JOIN

```sql
SELECT
    o.order_id,
    jt.ordinal,
    jt.sku,
    jt.qty
FROM lab_json_orders_mysql_364 AS o
LEFT JOIN JSON_TABLE(
    o.payload,
    '$.items[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        sku VARCHAR(40) PATH '$.sku',
        qty INT PATH '$.qty'
    )
) AS jt ON TRUE
ORDER BY o.order_id, jt.ordinal;
```

Orders 102 and 103 are retained with `jt.ordinal IS NULL`. To count **real elements**, use `COUNT(jt.ordinal)`, not `COUNT(*)`.

### Path from root vs. from items

Two conceptually equivalent forms on schema-valid data:

```sql
JSON_TABLE(o.payload, '$.items[*]' COLUMNS (...))
```

and:

```sql
JSON_TABLE(
  JSON_EXTRACT(o.payload, '$.items'),
  '$[*]' COLUMNS (...)
)
```

The second makes extracting the `items` array prior to expansion explicit. When the array is missing or non-array, verify MySQL's error/mismatch behavior and add proper input validation.

---

## 21. MySQL: PATH, ON EMPTY, ON ERROR, and JSON null

`JSON_TABLE` lets you declare how to handle:

- **Missing path data** (*ON EMPTY*).
- **Unconvertible values or conversion failures** (*ON ERROR*).

Example:

```sql
SELECT
    jt.ordinal,
    jt.sku,
    jt.qty
FROM JSON_TABLE(
    '[
       {"sku":"A","qty":2},
       {"sku":"B"},
       {"sku":"C","qty":"bad"}
    ]',
    '$[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        sku VARCHAR(40) PATH '$.sku'
            NULL ON EMPTY
            NULL ON ERROR,
        qty INT PATH '$.qty'
            NULL ON EMPTY
            NULL ON ERROR
    )
) AS jt
ORDER BY jt.ordinal;
```

With this policy, missing/mistyped `qty` values map to SQL NULL per MySQL rules. However, **not all numeric conversion issues are silent**: truncation or conversions may still emit warnings depending on version and SQL mode.

### When should you use ERROR ON ERROR?

In strict ingestion, turning bad `qty` into NULL hides source errors. Choosing to raise an error or using a separate validation step prevents pipelines from continuing with unknown quantities.

### JSON null across versions

MySQL changed `JSON_TABLE` behavior when JSON paths yield JSON `null` across 8.0 releases: starting in MySQL 8.0.21, JSON null maps cleanly to SQL NULL, whereas older releases could error in matching cases. When targeting older versions, check the exact release behavior.

### Do not confuse array position with ID

`FOR ORDINALITY` generates 1, 2, 3... per array expansion; it is not a stable item ID if the app inserts, deletes, or reorders elements. If items carry an independent `itemId`, preserve that key for business relationships.

---

## 22. SQL Server: OPENJSON in default mode

SQL Server provides `OPENJSON` to iterate over JSON objects or arrays. For arrays, default mode returns three columns:

- `[key]`: element position in the array, as text.
- `[value]`: element value in an appropriate SQL representation.
- `[type]`: JSON type code of the value.

Example:

```sql
-- SQL Server; requires database compatibility level supporting OPENJSON.
SELECT
    j.[key] AS index_text,
    j.[value] AS json_element,
    j.[type] AS json_type_code
FROM OPENJSON(
    N'[
      {"sku":"BK-01","qty":2},
      {"sku":"PEN-02","qty":3}
    ]'
) AS j
ORDER BY TRY_CONVERT(INT, j.[key]);
```

The two objects receive `[key]` values `'0'` and `'1'`. **OPENJSON uses 0-based array indexes** in default mode.

### Common type codes

| `type` | Meaning |
| ---: | --- |
| 0 | JSON null |
| 1 | String |
| 2 | Number |
| 3 | Boolean |
| 4 | Array |
| 5 | Object |

For JSON object elements, `j.[type]=5`.

### Projecting objects into columns

```sql
SELECT
    TRY_CONVERT(INT, j.[key]) AS offset0,
    JSON_VALUE(j.[value], '$.sku') AS sku,
    TRY_CONVERT(
        INT,
        JSON_VALUE(j.[value], '$.qty')
    ) AS qty
FROM OPENJSON(
    N'[
      {"sku":"BK-01","qty":2},
      {"sku":"PEN-02","qty":3}
    ]'
) AS j
WHERE j.[type] = 5
ORDER BY offset0;
```

`JSON_VALUE` extracts scalars. `TRY_CONVERT` returns SQL NULL instead of failing on many unconvertible values, making reads resilient, yet **SQL NULL alone does not classify whether data was missing or invalid**.

### OPENJSON and compatibility level

`OPENJSON` requires a compatible database compatibility level, typically **130 or higher**. Even on a modern SQL Server instance, a database running at an older compatibility level will not recognize `OPENJSON`. Check database configuration, not just instance version.

---

## 23. SQL Server: CROSS APPLY and OUTER APPLY with JSON arrays

Suppose a SQL Server table:

```sql
CREATE TABLE dbo.lab_json_orders_364 (
    order_id INT NOT NULL PRIMARY KEY,
    payload NVARCHAR(MAX) NOT NULL,
    CONSTRAINT ck_json_orders_364
        CHECK (ISJSON(payload) = 1)
);
```

Load three rows:

```sql
INSERT INTO dbo.lab_json_orders_364 (order_id, payload)
VALUES
    (101, N'{"items":[{"sku":"BK-01","qty":2},
                      {"sku":"PEN-02","qty":3}]}'),
    (102, N'{"items":[]}'),
    (103, N'{"customer":"C3"}');
```

Use `CROSS APPLY` to invoke `OPENJSON` on each order's array:

```sql
SELECT
    o.order_id,
    TRY_CONVERT(INT, j.[key]) AS offset0,
    JSON_VALUE(j.[value], '$.sku') AS sku,
    TRY_CONVERT(INT, JSON_VALUE(j.[value], '$.qty')) AS qty
FROM dbo.lab_json_orders_364 AS o
CROSS APPLY OPENJSON(o.payload, '$.items') AS j
WHERE j.[type] = 5
ORDER BY o.order_id, TRY_CONVERT(INT, j.[key]);
```

`CROSS APPLY` acts like an **inner lateral join**: orders without elements emit no rows.

### OUTER APPLY to retain parent rows

```sql
SELECT
    o.order_id,
    TRY_CONVERT(INT, j.[key]) AS offset0,
    JSON_VALUE(j.[value], '$.sku') AS sku
FROM dbo.lab_json_orders_364 AS o
OUTER APPLY OPENJSON(o.payload, '$.items') AS j
ORDER BY o.order_id, TRY_CONVERT(INT, j.[key]);
```

Orders 102 and 103 are retained with SQL NULL in columns from `j`.

### Notes on extracting fields

Default `OPENJSON` provides `[value]`; when elements are objects, JSON is returned as text so `JSON_VALUE(j.[value], '$.sku')` reads scalars inside it.

When an element is JSON null or scalar, applying an object path can return SQL NULL or produce unexpected behavior depending on mode; hence the inner sample filters `WHERE j.[type] = 5` to keep objects only. For heterogeneous inputs, retain `type` to classify and report errors.

## 24. SQL Server: OPENJSON WITH for typed column definitions

If you are certain the array contains only conforming objects, declare an explicit schema:

```sql
SELECT
    o.order_id,
    x.sku,
    x.qty
FROM dbo.lab_json_orders_364 AS o
CROSS APPLY OPENJSON(
    o.payload,
    '$.items'
) WITH (
    sku NVARCHAR(40) '$.sku',
    qty INT '$.qty'
) AS x
ORDER BY o.order_id, x.sku;
```

`WITH` defines target columns directly; however, it **drops the default `[key]`, `[value]`, and `[type]` columns**. If you need **array position**, keep a default `OPENJSON` step to capture `[key]` and extract fields from `[value]`.

### Keeping position while casting types

```sql
SELECT
    o.order_id,
    TRY_CONVERT(INT, j.[key]) AS offset0,
    x.sku,
    x.qty
FROM dbo.lab_json_orders_364 AS o
CROSS APPLY OPENJSON(o.payload, '$.items') AS j
CROSS APPLY OPENJSON(j.[value])
WITH (
    sku NVARCHAR(40) '$.sku',
    qty INT '$.qty'
) AS x
WHERE j.[type] = 5
ORDER BY o.order_id, TRY_CONVERT(INT, j.[key]);
```

For valid objects, this expands each object into defined columns. On mixed inputs, avoid running `OPENJSON` blindly on scalars/nulls and enforce clear filtering/validation.

### Note on JSON property names

JSON paths and `OPENJSON` property matching follow **case-sensitive BIN2** comparison rules in many contexts, not necessarily the table's standard collation. `'$.sku'` and `'$.SKU'` should not be assumed to match interchangeably.

### If scalars are too long

`JSON_VALUE` has a string length limit for scalar returns in SQL Server. For large strings, consider `OPENJSON WITH` declaring `NVARCHAR(MAX)` as needed rather than assuming every JSON string passes `JSON_VALUE` untruncated.

---

## 25. Oracle Database: JSON_TABLE and FOR ORDINALITY

In Oracle, `JSON_TABLE` projects JSON into a relational table with columns mapped via SQL/JSON paths. The syntax looks conceptually close to MySQL, yet **data types, error handling, native JSON features, and version specifics differ**.

Example:

```sql
-- Oracle Database: JSON literal example.
SELECT
    jt.ordinal,
    jt.sku,
    jt.qty
FROM JSON_TABLE(
    '[
      {"sku":"BK-01","qty":2},
      {"sku":"PEN-02","qty":3}
    ]',
    '$[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        sku VARCHAR2(40) PATH '$.sku',
        qty NUMBER PATH '$.qty'
    )
) jt
ORDER BY jt.ordinal;
```

Result:

| ordinal | sku | qty |
| ---: | --- | ---: |
| 1 | BK-01 | 2 |
| 2 | PEN-02 | 3 |

### Syntax breakdown

- `'$[*]'`: generates one row per root array element.
- `COLUMNS`: maps item properties to SQL columns.
- `FOR ORDINALITY`: **1-based** sequence number.
- `VARCHAR2` and `NUMBER`: Oracle types, distinct from MySQL's `VARCHAR`/`INT`.

### Which column type stores JSON?

Depending on Oracle version, source JSON may live in text/BLOB columns with `IS JSON` constraints or the newer native `JSON` type. Do not assume one DDL fits every Oracle generation; the example focuses on **array expansion**.

## 26. Oracle: expanding arrays from columns and retaining parent rows

Suppose Oracle table `orders` has:

```text
order_id NUMBER
payload  CLOB or JSON depending on version
```

Expand each order's array:

```sql
SELECT
    o.order_id,
    jt.ordinal,
    jt.sku,
    jt.qty
FROM orders o
CROSS APPLY JSON_TABLE(
    o.payload,
    '$.items[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        sku VARCHAR2(40) PATH '$.sku',
        qty NUMBER PATH '$.qty'
    )
) jt
ORDER BY o.order_id, jt.ordinal;
```

To retain orders without elements:

```sql
SELECT
    o.order_id,
    jt.ordinal,
    jt.sku,
    jt.qty
FROM orders o
OUTER APPLY JSON_TABLE(
    o.payload,
    '$.items[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        sku VARCHAR2(40) PATH '$.sku',
        qty NUMBER PATH '$.qty'
    )
) jt
ORDER BY o.order_id, jt.ordinal;
```

`CROSS APPLY` and `OUTER APPLY` express lateral correlation between `orders` rows and their JSON arrays in supported Oracle releases. Alternative lateral join/`JSON_TABLE` forms also exist depending on version.

### Errors and missing values

Oracle SQL/JSON paths have **lax/strict semantics** plus `ON ERROR`/`ON EMPTY` handlers. Defaults and limits vary across clauses and releases. If a pipeline must distinguish **missing properties, JSON null, and mistyped data**, specify behaviors explicitly instead of relying on defaults.

### Nested paths in Oracle

Oracle `JSON_TABLE` also supports `NESTED PATH` for nested arrays. When expanding multiple array levels, specify each level's row path carefully and understand how nested column groups join under SQL/JSON semantics rather than assuming mechanical Cartesian multiplication.

Conceptual example:

```sql
SELECT jt.*
FROM JSON_TABLE(
    '{"shipments":[{"shipmentId":"S1",
      "items":[{"sku":"A"},{"sku":"B"}]}]}',
    '$'
    COLUMNS (
        NESTED PATH '$.shipments[*]'
        COLUMNS (
            shipment_id VARCHAR2(30) PATH '$.shipmentId',
            NESTED PATH '$.items[*]'
            COLUMNS (
                item_pos FOR ORDINALITY,
                sku VARCHAR2(40) PATH '$.sku'
            )
        )
    )
) jt;
```

Verify exact nested column syntax against your target Oracle release documentation before deploying widely.

---

## 27. SQLite: json_each for single-level expansion

SQLite provides JSON functions such as `json_extract` and **table-valued functions** `json_each` and `json_tree` (when built with JSON support).

`json_each` iterates over top-level elements of an array or top-level properties of an object.

Example:

```sql
SELECT
    j.key AS offset0,
    j.value,
    j.type
FROM json_each(
    '[{"sku":"BK-01","qty":2},
      {"sku":"PEN-02","qty":3}]'
) AS j
ORDER BY CAST(j.key AS INTEGER);
```

For arrays, `key` is the **0-based index**; for objects, `key` is the property name. Thus, `json_each` does not force inputs to be arrays. Validate root type if your logic requires an array.

### Extracting fields from each object

```sql
SELECT
    CAST(j.key AS INTEGER) AS offset0,
    json_extract(j.value, '$.sku') AS sku,
    json_extract(j.value, '$.qty') AS qty
FROM json_each(
    '[{"sku":"BK-01","qty":2},
      {"sku":"PEN-02","qty":3}]'
) AS j
WHERE j.type = 'object'
ORDER BY offset0;
```

Result:

| offset0 | sku | qty |
| ---: | --- | ---: |
| 0 | BK-01 | 2 |
| 1 | PEN-02 | 3 |

SQLite's `json_extract` with a single path returns **the corresponding SQL value** for scalars, rather than always returning JSON text. Check this behavior when handling arrays/objects or porting queries from MySQL/SQL Server to SQLite.

## 28. SQLite: json_each from a column and LEFT JOIN

Suppose:

```sql
CREATE TABLE lab_json_orders_sqlite_364 (
    order_id INTEGER PRIMARY KEY,
    payload TEXT NOT NULL CHECK (json_valid(payload))
);

INSERT INTO lab_json_orders_sqlite_364 (order_id, payload)
VALUES
    (101, '{"items":[{"sku":"BK-01","qty":2},
                      {"sku":"PEN-02","qty":3}]}'),
    (102, '{"items":[]}'),
    (103, '{"customer":"C3"}');
```

Expand:

```sql
SELECT
    o.order_id,
    CAST(j.key AS INTEGER) AS offset0,
    json_extract(j.value, '$.sku') AS sku,
    json_extract(j.value, '$.qty') AS qty
FROM lab_json_orders_sqlite_364 AS o
JOIN json_each(o.payload, '$.items') AS j
WHERE j.type = 'object'
ORDER BY o.order_id, offset0;
```

SQLite allows `json_each` to reference `o.payload` from an earlier table in `FROM` natively.

### Retaining empty orders

```sql
SELECT
    o.order_id,
    j.key AS offset0,
    CASE
        WHEN j.type = 'object'
        THEN json_extract(j.value, '$.sku')
        ELSE NULL
    END AS sku
FROM lab_json_orders_sqlite_364 AS o
LEFT JOIN json_each(o.payload, '$.items') AS j
    ON TRUE
ORDER BY o.order_id, j.key;
```

Orders 102 and 103 retain parent rows with `j.key IS NULL`. To count real elements per order, use `COUNT(j.key)`; `COUNT(*)` counts null-extended rows too.

### Guarding that the source is an array

To guard against wrong types, SQLite offers `json_valid` and `json_type`. A clean pattern uses `CASE` to substitute an empty array when the input is not an array:

```sql
SELECT
    o.order_id,
    j.key,
    j.value
FROM lab_json_orders_sqlite_364 AS o
LEFT JOIN json_each(
    CASE
        WHEN json_type(o.payload, '$.items') = 'array'
        THEN json_extract(o.payload, '$.items')
        ELSE '[]'
    END
) AS j ON TRUE
ORDER BY o.order_id, j.key;
```

Because `payload` has `CHECK (json_valid(payload))`, calling `json_type` runs on valid JSON. If the source column **can hold syntactically invalid JSON**, validate `json_valid` **before** calling functions that error on malformed JSON, rather than writing two `WHERE` clauses hoping for short-circuit evaluation order.

---

## 29. SQLite: json_tree for nested data

`json_each` traverses **one level**; `json_tree` traverses JSON **recursively**, returning rows across all levels.

Example:

```sql
SELECT
    j.id,
    j.parent,
    j.key,
    j.fullkey,
    j.type,
    j.value
FROM json_tree(
    '{
      "shipments":[
        {"shipmentId":"S1",
         "items":[{"sku":"A"},{"sku":"B"}]}
      ]
    }'
) AS j
WHERE j.type = 'text'
ORDER BY j.id;
```

Columns include:

- `id`: internal node identifier in the traversal output.
- `parent`: parent node ID.
- `fullkey`: full path to the node.
- `type`: JSON type.
- `value`: node value.

**Never use `json_tree.id` as a durable business identifier.** SQLite makes no cross-version guarantees about internal node numbering; if stable IDs are needed, include keys in JSON or derive deterministic path/position rules.

### When to choose json_tree?

- Finding nodes across arbitrary depths when structure is unfixed.
- Auditing an entire JSON tree.
- Inspecting `fullkey` paths of values.

If the schema is known ("shipments → items"), two explicit `json_each` steps keep grain far easier to control than scanning the whole tree and filtering `fullkey` strings.

### SQLite and numeric casting

SQLite uses permissive casting in several places: `CAST('bad' AS INTEGER)` returns `0` rather than raising an error like PostgreSQL. If `qty` is required, check `json_type(j.value,'$.qty')` for an accepted numeric type and validate bounds; never treat a cast result of `0` as validation.

---

## 30. BigQuery: JSON_QUERY_ARRAY with UNNEST

In BigQuery, JSON data may reside in `JSON` columns or JSON-formatted strings. A common way to expand an array is extracting it and running `UNNEST`.

Suppose table `orders` has `order_id` and JSON `payload`:

```sql
-- BigQuery Standard SQL: orders table name is illustrative.
SELECT
    o.order_id,
    offset0,
    JSON_VALUE(item, '$.sku') AS sku,
    SAFE_CAST(JSON_VALUE(item, '$.qty') AS INT64) AS qty
FROM orders AS o
CROSS JOIN UNNEST(
    JSON_QUERY_ARRAY(o.payload, '$.items')
) AS item WITH OFFSET AS offset0
ORDER BY o.order_id, offset0;
```

- `JSON_QUERY_ARRAY` extracts the array at `$.items` matching the input type.
- `UNNEST` generates one row per element.
- `WITH OFFSET` provides **0-based indexes**.
- `JSON_VALUE` extracts scalars from item objects.
- `SAFE_CAST` returns SQL NULL on invalid conversions instead of failing the query.

When `JSON_QUERY_ARRAY` returns SQL NULL or an empty array, `CROSS JOIN UNNEST` emits no child rows. To retain parent orders, use **`LEFT JOIN UNNEST`** and handle NULL element columns per BigQuery semantics.

### JSON_VALUE_ARRAY for scalar arrays

For pure string arrays:

```sql
SELECT
    offset0,
    value
FROM UNNEST(
    JSON_VALUE_ARRAY('{"tags":["SQL","JSON","ETL"]}', '$.tags')
) AS value WITH OFFSET AS offset0
ORDER BY offset0;
```

Returns three rows with offsets 0, 1, 2. For arrays containing `null`, scalar-array functions have specific limits/rules; check your data and function semantics instead of assuming every JSON array converts cleanly to `ARRAY<STRING>`.

---

## 31. Snowflake: LATERAL FLATTEN

Snowflake provides `FLATTEN` to expand semi-structured data, typically stored in `VARIANT` columns.

General example:

```sql
-- Snowflake; orders.doc is assumed to be VARIANT.
SELECT
    o.order_id,
    f.index AS offset0,
    f.value:sku::STRING AS sku,
    TRY_TO_NUMBER(f.value:qty::STRING) AS qty
FROM orders AS o,
LATERAL FLATTEN(
    INPUT => o.doc:items
) AS f
ORDER BY o.order_id, f.index;
```

- `f.value` is the current element.
- `f.index` is the **0-based** array index.
- `f.key` applies to objects.
- `f.path` shows the path to the element.
- `OUTER => TRUE` retains a placeholder row for empty expansions per Snowflake semantics.

For nested JSON, `FLATTEN(RECURSIVE => TRUE)` traverses recursively, though for fixed structures, staged `LATERAL FLATTEN` steps per level clarify parent–child relationships.

### Why isn't there one shared syntax for BigQuery and Snowflake?

BigQuery uses `JSON`/array types and `UNNEST`; Snowflake uses `VARIANT` and `FLATTEN`. Even though both produce one row per element, **positions, value extraction, NULLs, and parent preservation** differ.

---

## 32. Dialect syntax comparison table

| DBMS | Array expansion | Element position | Retaining parent on empty array |
| --- | --- | --- | --- |
| PostgreSQL | `jsonb_array_elements` + `LATERAL` | `WITH ORDINALITY`, **1-based** | `LEFT JOIN LATERAL ... ON TRUE` |
| MySQL 8.0 | `JSON_TABLE(...,'$[*]' COLUMNS(...))` | `FOR ORDINALITY`, **1-based** | `LEFT JOIN JSON_TABLE ... ON TRUE` |
| SQL Server | `OPENJSON` + `CROSS APPLY` | `[key]`, **0-based** for arrays, as text | `OUTER APPLY OPENJSON(...)` |
| Oracle Database | `JSON_TABLE` with `PATH` | `FOR ORDINALITY`, **1-based** | `OUTER APPLY JSON_TABLE(...)` |
| SQLite | `json_each` | `key`, **0-based** for arrays | `LEFT JOIN json_each(...) ON TRUE` |
| BigQuery | `UNNEST(JSON_QUERY_ARRAY(...))` | `WITH OFFSET`, **0-based** | `LEFT JOIN UNNEST(...)` |
| Snowflake | `LATERAL FLATTEN` | `INDEX`, **0-based** | `FLATTEN(OUTER => TRUE)` |

**0-based vs. 1-based applies to the generated position column, not always to JSON paths.** Many JSON array path expressions use index 0 for the first element even when `FOR ORDINALITY` produces 1.

---

## 33. JSON null, empty array, missing, and SQL NULL across DBMSs

Test input set:

```json
{"items":[]}
```

```json
{}
```

```json
{"items":null}
```

```json
{"items":[null]}
```

```json
{"items":[{}]}
```

They are not equivalent:

| Data | Array present? | Array element count | If expanded to element rows |
| --- | --- | ---: | --- |
| `{"items":[]}` | Yes | 0 | Zero rows |
| `{}` | Key missing | — | Needs missing-key policy; usually zero rows |
| `{"items":null}` | Key has JSON null | — | Not an array; must define handling |
| `{"items":[null]}` | Yes | 1 | One row holding JSON null element |
| `{"items":[{}]}` | Yes | 1 | One row for an object lacking expected fields |

### Counting elements accurately

On engines with an ordinal/offset column:

- PostgreSQL `COUNT(ordinal)`.
- MySQL/Oracle `COUNT(ordinal)`.
- SQL Server `COUNT(j.[key])` in default mode.
- SQLite `COUNT(j.key)`.
- BigQuery `COUNT(offset0)` when using LEFT JOIN and offset is NULL on empty expansion rows.

This reliably **avoids counting LEFT JOIN null-extended rows** as items. Keep the actual offset/ordinal column in the query.

### Distinguishing JSON null elements

A real JSON null element produces a row with a **non-NULL** offset/ordinal, even though its extracted SQL value is NULL. Do not use `COUNT(value)` or `WHERE sku IS NOT NULL` if your goal is counting **all array positions**, including null elements.

### Errors and versions can differ

One function may emit 0 rows when a path is absent, while another errors when the input is actually a scalar. MySQL `JSON_TABLE` changes across versions and SQL/JSON `ON EMPTY`/`ON ERROR` options are why you must **specify source contracts and DBMS versions** in production code.

---

## 34. JSON paths are not SQL queries: watch root and item context

Three common paths:

```text
'$'
'$.items'
'$.items[*]'
```

- `'$'`: entire JSON document.
- `'$.items'`: value of the `items` key.
- `'$.items[*]'`: each element of the array under `items`.

### MySQL/Oracle case

```sql
JSON_TABLE(
    doc,
    '$.items[*]'
    COLUMNS (
        sku VARCHAR(40) PATH '$.sku'
    )
)
```

Inside `COLUMNS`, `PATH '$.sku'` is evaluated **relative to the item row context** selected by `'$.items[*]'`, not `$.sku` at the root of the entire document.

### PostgreSQL case

```sql
jsonb_array_elements(payload -> 'items')
```

The function receives **the already-extracted array value**; accessing `elem ->> 'sku'` applies to each single element.

### SQL Server case

```sql
OPENJSON(payload, '$.items')
```

`OPENJSON` expands direct elements of the array at `$.items`. Then `JSON_VALUE(j.[value], '$.sku')` reads fields from each element's object.

Never copy path strings blindly without knowing **whether the path applies to the root document, the array, or the current item**.

---

## 35. Scalar arrays vs. object arrays need different strategies

Scalar array:

```json
{"tags":["database","sql","json"]}
```

Desired output:

| tag_position | tag |
| ---: | --- |
| 1 | database |
| 2 | sql |
| 3 | json |

Object array:

```json
{"items":[{"sku":"A","qty":2},{"sku":"B","qty":3}]}
```

Desired output:

| item_position | sku | qty |
| ---: | --- | ---: |
| 1 | A | 2 |
| 2 | B | 3 |

Extraction methods differ:

- **PostgreSQL:** `jsonb_array_elements_text` for scalars; `jsonb_array_elements` + `->>` or `jsonb_to_recordset` for objects.
- **MySQL/Oracle JSON_TABLE:** scalar columns declare `PATH '$'` when the row context is the scalar itself; objects use `PATH '$.sku'`.
- **SQL Server:** default `OPENJSON` `[value]` holds scalars directly; objects use `JSON_VALUE` or `WITH`.
- **SQLite:** `json_each.value` is already the SQL scalar; objects use `json_extract(j.value,'$.sku')`.
- **BigQuery:** `JSON_VALUE_ARRAY` for scalar arrays; `JSON_QUERY_ARRAY` + `UNNEST` + `JSON_VALUE` for objects.
- **Snowflake:** `f.value` is the element; access object properties via `f.value:sku`.

### MySQL scalar array example

```sql
SELECT
    jt.ordinal,
    jt.tag
FROM JSON_TABLE(
    '["database","sql","json"]',
    '$[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        tag VARCHAR(50) PATH '$'
    )
) AS jt
ORDER BY jt.ordinal;
```

`PATH '$'` refers to the scalar element currently being iterated.

### SQL Server scalar array example

```sql
SELECT
    TRY_CONVERT(INT, j.[key]) AS offset0,
    j.[value] AS tag
FROM OPENJSON(N'["database","sql","json"]') AS j
ORDER BY offset0;
```

No `JSON_VALUE` is needed because `j.[value]` already holds the scalar in default mode.

---

## 36. Counting and summing must separate JSON elements from business items

An array might contain:

```json
[
  {"sku":"A","qty":2},
  null,
  {},
  {"sku":"B","qty":0},
  {"sku":"C","qty":-3}
]
```

There are **5 JSON elements**, yet the count of **valid business items** could be 1, 2, or 3 depending on rules:

- If an item must be an object with non-empty `sku` and `qty > 0`, only A is valid.
- If `qty = 0` is permitted, B is also valid.
- If negative `qty` represents returns, C may be valid in a return flow.

Name your metrics unambiguously:

| Metric | Meaning |
| --- | --- |
| `array_element_count` | Total positions in the JSON array |
| `object_element_count` | Elements of JSON type object |
| `valid_item_count` | Objects satisfying item business rules |
| `distinct_sku_count` | Distinct normalized SKUs |
| `total_quantity` | Sum of valid `qty` per business rules |
| `total_amount` | Sum of `qty × unitPrice` for accepted items |

### PostgreSQL example counting structurally valid objects

```sql
SELECT
    o.order_id,
    COUNT(e.ordinal) AS array_element_count,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(e.elem) = 'object'
    ) AS object_element_count
FROM lab_json_orders_364 AS o
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(o.payload -> 'items') = 'array'
        THEN o.payload -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(elem, ordinal)
    ON TRUE
GROUP BY o.order_id
ORDER BY o.order_id;
```

Inside `FILTER`, null-extended rows fail `jsonb_typeof(e.elem) = 'object'`, so they are not counted as objects.

**Never label a dashboard metric "product count" when it actually counts all JSON elements, including invalid nulls and `{}`.**

---

## 37. Expanding to JOIN with a product catalog table

Suppose a standard products table keyed on `sku`:

```sql
CREATE TABLE lab_products_364 (
    sku TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    active BOOLEAN NOT NULL
);

INSERT INTO lab_products_364 (sku, product_name, active)
VALUES
    ('BK-01',  'Notebook A', TRUE),
    ('PEN-02', 'Blue Pen', TRUE),
    ('BAG-03', 'Canvas Bag',  FALSE);
```

Expand items and JOIN:

```sql
WITH expanded AS (
    SELECT
        o.order_id,
        e.ordinal,
        e.elem ->> 'sku' AS sku
    FROM lab_json_orders_364 AS o
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(o.payload -> 'items') = 'array'
            THEN o.payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS e(elem, ordinal)
)
SELECT
    x.order_id,
    x.ordinal,
    x.sku,
    p.product_name,
    p.active
FROM expanded AS x
LEFT JOIN lab_products_364 AS p
  ON p.sku = x.sku
ORDER BY x.order_id, x.ordinal;
```

`LEFT JOIN` retains items whose SKU is missing from the catalog. Here `product_name IS NULL` could mean:

- Missing SKU.
- Misspelled SKU / casing mismatch.
- SKU absent from catalog.
- JSON element was not an object.

Classify the root cause with extra source checks rather than assuming every `NULL` means "deleted product."

### Do not JOIN on non-unique keys

If the catalog table holds multiple product versions per SKU and the JOIN omits `version`/`effective_date`, every item multiplies into multiple rows. Expansion produces one row per element; **downstream JOINs** must still match one-to-one by business key to preserve that grain.

---

## 38. Persisting a JSON array into a keyed relational table

A system may receive orders as JSON and persist items into a normalized table:

```sql
CREATE TABLE lab_order_item_rows_364 (
    order_id INTEGER NOT NULL
             REFERENCES lab_json_orders_364(order_id),
    item_ordinal BIGINT NOT NULL,
    sku TEXT NOT NULL,
    qty INTEGER NOT NULL CHECK (qty > 0),
    PRIMARY KEY (order_id, item_ordinal)
);
```

Example **selecting only order 101**, where both elements are valid:

```sql
BEGIN;

INSERT INTO lab_order_item_rows_364 (
    order_id, item_ordinal, sku, qty
)
SELECT
    o.order_id,
    e.ordinal,
    e.elem ->> 'sku',
    (e.elem ->> 'qty')::INTEGER
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL
    jsonb_array_elements(o.payload -> 'items')
    WITH ORDINALITY AS e(elem, ordinal)
WHERE o.order_id = 101;

SELECT *
FROM lab_order_item_rows_364
ORDER BY order_id, item_ordinal;

ROLLBACK;
```

Result inside the transaction:

| order_id | item_ordinal | sku | qty |
| ---: | ---: | --- | ---: |
| 101 | 1 | BK-01 | 2 |
| 101 | 2 | PEN-02 | 3 |

`ROLLBACK` leaves the sample table clean so it stays reusable for further exercises.

### Why isn't (order_id, item_ordinal) ideal for every business domain?

If the application **inserts a new item at the front of the array**, every subsequent ordinal shifts. Positional keys fit **a snapshot of one exact document version**, not durable item identities.

A better model when items have their own identity:

```json
{"itemId":"L-987","sku":"BK-01","qty":2}
```

can use `(order_id, item_id)` as the key.

### What if you use UPSERT instead of INSERT?

Upsert only inserts or updates items present in the new source payload. When an item **is removed from the array**, its old relational row does not vanish automatically if the pipeline only runs upsert.

A full snapshot sync must **delete items no longer present** in the new JSON version within a transaction and according to ordering/identity rules.

---

## 39. JSON array order and SQL result stability

JSON arrays have logical order; however, **SQL SELECT results have no guaranteed order without ORDER BY**.

PostgreSQL example:

```sql
SELECT
    e.ordinal,
    e.elem ->> 'sku' AS sku
FROM jsonb_array_elements(
    '[{"sku":"A"},{"sku":"B"},{"sku":"C"}]'::jsonb
) WITH ORDINALITY AS e(elem, ordinal)
ORDER BY e.ordinal;
```

When reporting across multiple orders:

```sql
ORDER BY order_id, ordinal
```

makes results deterministic per order and item position.

### Do not use arbitrary ROW_NUMBER to infer original position

If you expand an array, join/filter, and compute:

```sql
ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY sku)
```

that sequence is **sorted by SKU**, not the original array position. Capture original positions from `WITH ORDINALITY`, `FOR ORDINALITY`, `OPENJSON key`, `json_each key`, or `WITH OFFSET` prior to sorting or aggregating.

### Do not confuse object key order with array element order

A JSON object has keys `sku`, `qty`, `unitPrice`. Engines may store/output object keys in different orders; that has nothing to do with array element order.

---

## 40. Performance: when is expanding JSON arrays expensive?

A table with 1 million orders averaging 20 items each:

```text
1,000,000 orders × 20 items ≈ 20,000,000 rows after expansion
```

A `SELECT ... CROSS JOIN JSON_ARRAY_EXPANSION` query can materialize tens of millions of intermediate rows before joining or grouping. This is **cardinality expansion**, and it is not free.

### Cost factors

- Document size and elements per array.
- JSON parsing cost from text if the DBMS does not store a parsed internal format.
- Overhead of invoking a table function per parent row.
- Scalar casting cost per item.
- Row count emitted after expansion.
- Downstream joins, sorts, and groupings over expanded rows.
- Filter placement: before vs. after expansion.
- I/O and network transfer if returning all items to the application.
- JSON indexes only assist specific predicates; they do not eliminate expansion cost.

### Filter parent rows before expanding

If you only need orders on 2026-08-01:

```sql
SELECT ...
FROM orders AS o
CROSS JOIN LATERAL jsonb_array_elements(o.payload -> 'items') AS e(elem)
WHERE o.created_at >= TIMESTAMPTZ '2026-08-01 00:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-08-02 00:00:00+00';
```

The optimizer can apply selective parent predicates first to shrink the number of expanded parent rows, depending on the plan. Still, design queries with **selective filters on the parent table**, rather than expanding all history before filtering.

### Counting items does not always require expansion

When you only need array length on validated inputs, PostgreSQL provides `jsonb_array_length`:

```sql
SELECT
    order_id,
    jsonb_array_length(
        CASE
            WHEN jsonb_typeof(payload -> 'items') = 'array'
            THEN payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) AS element_count
FROM lab_json_orders_364
ORDER BY order_id;
```

This directly expresses **element count** without materializing a row per element just to `COUNT`. When per-item validity classification is needed, inspecting elements is still necessary.

### Avoid SELECT * after expansion

If each order holds a large JSON document, `SELECT o.*` after expanding 20 items repeats the entire payload across 20 output rows, inflating transfer size. Project only `order_id` and needed columns.

---

## 41. JSON indexes vs. relational indexes: different goals

There are two distinct query types:

1. **Finding parent rows whose JSON satisfies a condition.**
2. **Expanding elements to JOIN or aggregate.**

A JSON index helps (1), while doing little directly for the cost of emitting 20 rows per document in (2).

### PostgreSQL GIN example

```sql
-- Create only when needed and after evaluating workload.
CREATE INDEX lab_json_orders_364_payload_gin
ON lab_json_orders_364 USING GIN (payload);
```

Some `jsonb` operators like containment `@>` can leverage an appropriate GIN index. However:

- GIN indexes carry write and storage overhead.
- They do not turn `jsonb_array_elements` into an index-only scan.
- Not every JSON path predicate is supported equally by every operator class.
- Frequent payload updates increase index maintenance cost.

### Normalizing JSON into a child table

If the application constantly searches `sku` across all orders, aggregates, and joins products, an indexed relational `order_items(order_id, sku, qty, ...)` table is often a better fit than expanding JSON on every query.

However, a normalized table adds synchronization complexity when source JSON changes. Decide clearly on **the single source of truth** and consistent update mechanism.

---

## 42. Mistyped data and validation before casting to numbers

Example:

```json
[
  {"sku":"A","qty":2},
  {"sku":"B","qty":"2"},
  {"sku":"C","qty":"oops"},
  {"sku":"D","qty":null},
  {"sku":"E"}
]
```

The `qty` values vary:

- JSON number `2`.
- JSON string `"2"`.
- JSON string `"oops"`.
- JSON null.
- Missing key.

If the contract requires `qty` to be a **positive JSON integer**, do not accept `"2"` by default just because the DBMS can cast it to 2. Allowing numeric strings should be an explicit documented policy.

### Classify before casting

PostgreSQL:

```sql
SELECT
    e.ordinal,
    e.elem ->> 'sku' AS sku,
    jsonb_typeof(e.elem -> 'qty') AS qty_type,
    CASE
        WHEN jsonb_typeof(e.elem -> 'qty') = 'number'
        THEN (e.elem ->> 'qty')::NUMERIC
        ELSE NULL
    END AS qty_number
FROM jsonb_array_elements(
    '[
      {"sku":"A","qty":2},
      {"sku":"B","qty":"2"},
      {"sku":"C","qty":"oops"},
      {"sku":"D","qty":null},
      {"sku":"E"}
    ]'::jsonb
) WITH ORDINALITY AS e(elem, ordinal)
ORDER BY e.ordinal;
```

| ordinal | sku | qty_type | qty_number |
| ---: | --- | --- | ---: |
| 1 | A | number | 2 |
| 2 | B | string | SQL NULL |
| 3 | C | string | SQL NULL |
| 4 | D | null | SQL NULL |
| 5 | E | SQL NULL | SQL NULL |

Next, enforce `qty > 0`, integer precision, and range bounds before writing to an `INTEGER` column.

### SQL Server and BigQuery: safer casting

SQL Server offers `TRY_CONVERT`/`TRY_CAST`; BigQuery offers `SAFE_CAST` to prevent cast failures on bad rows. Yet because multiple invalid inputs collapse into SQL NULL, retain an error-status column if you need to **distinguish failure reasons**.

### MySQL/Oracle JSON_TABLE

Configure and understand `ON EMPTY`/`ON ERROR` per version to avoid silently ingesting NULLs or defaults on malformed sources. **Never treat successful SQL execution alone as proof that JSON satisfies business rules.**

---

## 43. Security: JSON is untrusted input by default

A document from an API or message queue is input data, not SQL code. Always use **prepared statements/parameters** when sending JSON to the database; never concatenate strings into SQL queries.

Conceptual Java/JDBC example:

```java
// Illustrates binding JSON text, not a complete repository layer.
String sql = """
    INSERT INTO incoming_documents (external_id, payload)
    VALUES (?, CAST(? AS jsonb))
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, externalId);
    ps.setString(2, jsonText);
    ps.executeUpdate();
}
```

This SQL is **PostgreSQL** and assumes `incoming_documents` exists with a `payload jsonb` column. The takeaway is **parameter binding**, never concatenating payload strings directly into SQL text.

### Dynamic JSON paths also need controls

If an API lets users pick JSON paths, never concatenate arbitrary user paths unchecked. Some DBMSs allow parameterized paths, while others require literal paths. In production:

- Use an allowlist of supported paths.
- Limit JSON payload size and array nesting depth.
- Cap maximum array elements to prevent one request from generating millions of rows.
- Never allow users to select arbitrary SQL columns or objects via string interpolation.
- Verify tenant/order ownership on the **parent table** before expanding, preventing cross-user item leaks.
- Restrict privileges of ETL processes and error quarantine tables.

### JSON can contain sensitive data

If you expand an object and log the entire `elem` on error, you may leak phone numbers, addresses, or tokens into logs. Log only **order ID, element position, error category, and non-sensitive identifiers** sufficient for tracing.

---

## 44. Common traps when porting across SQL dialects

| Misconception | Consequence | Correct mental model |
| --- | --- | --- |
| Using `jsonb_array_elements` in MySQL | PostgreSQL function does not exist | MySQL uses `JSON_TABLE` |
| Using `OPENJSON` in PostgreSQL | Syntax error | Use `jsonb`/`json` functions with `LATERAL` |
| Using MySQL's `INT`/`VARCHAR` identically in Oracle `JSON_TABLE` | Type/syntax errors | Use Oracle types and version syntax |
| Using `WITH ORDINALITY` assuming 0-based index | Off-by-one position bug | PostgreSQL ordinality starts at 1 |
| Using `OPENJSON key` as 1-based ordinality | Off-by-one position bug | SQL Server array keys start at 0 |
| Using `json_each.key` without knowing array vs. object | Confusing index with property name | Verify input JSON type |
| Using `COUNT(*)` after LEFT JOIN expansion | Counts empty-array orders as 1 item | Count non-NULL ordinal/offset |
| Treating JSON `null` as SQL NULL everywhere | Confusing real elements with left-extended rows | Preserve JSON type and ordinal |
| Calling array expansion on a scalar | Error or unexpected behavior | Check JSON type first |
| Misplacing `->> 'qty'::int` cast precedence | Syntax/type error | Write `(elem ->> 'qty')::INTEGER` |
| Casting `"oops"` to INT | Error or silent 0 depending on DBMS | Validate type, use TRY/SAFE conversions |
| Wrong MySQL `JSON_TABLE` root path | 0 rows or wrong values | Distinguish `'$[*]'` from `'$.items[*]'` |
| Reading `[key]` after `OPENJSON WITH` | Default key column is omitted | Use default `OPENJSON` first to keep position |
| Assuming INNER expansion keeps all orders | Empty-array orders vanish | Use LEFT/OUTER when parent retention is needed |
| Assuming OUTER expansion creates real empty items | Wrong counts | Use ordinal/offset indicator |
| Omitting `ORDER BY` when item order matters | Non-deterministic row order | `ORDER BY order_id, ordinal` |
| Using `ROW_NUMBER` by SKU to recover array order | Loses original JSON position | Capture index during expansion |
| Using ordinal as a permanent item ID | Array reordering breaks keys | Use a stable `itemId` when needed |
| Only running UPSERT on snapshot sync | Items deleted from JSON remain in table | Handle DELETE for absent items |
| Joining items with multi-row product versions | Multiplies quantities/revenue | Enforce key/grain uniqueness |
| Expanding entire documents just to filter orders | Generates massive intermediate rows | Use JSON containment/path predicates |
| Assuming JSON indexes speed up all expansions | Misunderstands index scope | Measure query shape and expansion cost |
| Treating missing JSON fields as default 0 | Masks bad source data | Define explicit validation policies |
| Ignoring JSON types in BigQuery/Snowflake | Function/cast mismatches | Match DBMS-specific `JSON`/`VARIANT` types |

---

## 45. Practice exercises

Exercises 1–12 use PostgreSQL tables `lab_json_orders_364`, `lab_products_364`, and `lab_order_item_rows_364` created above. Remaining exercises cover other dialects. Predict **row counts, ordering, and NULL values** before checking solutions.

### Exercise 1. Simple array expansion

Order 101 has two items. Write a PostgreSQL `CROSS JOIN LATERAL jsonb_array_elements` query returning `order_id` and `sku`.

### Exercise 2. Keeping 1-based positions

Add `WITH ORDINALITY` and `ORDER BY` to return `(order_id, ordinal, sku)` in exact JSON order.

### Exercise 3. Empty arrays

Why does order 102 disappear with `CROSS JOIN LATERAL`? Which JOIN retains order 102?

### Exercise 4. Distinguishing missing keys from JSON null

Order 103 lacks `items`, while order 104 has `"items":null`. Write a PostgreSQL query distinguishing them using `?` and `jsonb_typeof`.

### Exercise 5. Real null elements

Order 107 has two elements, the first being JSON `null`. Why does `COUNT(e.ordinal)` return 2 while checking `sku IS NOT NULL` finds only one item?

### Exercise 6. Counting elements for all orders

Write a PostgreSQL query keeping all orders and accurately counting real elements, even when `items` is missing or mistyped.

### Exercise 7. Scalar arrays

Given `'["A","B","C"]'::jsonb`, which PostgreSQL function returns scalars as text? What is C's ordinality position?

### Exercise 8. Projecting objects to typed columns

Write `jsonb_to_recordset` to extract `sku text, qty integer` from a valid object array. Why can't it be applied directly to order 107's array containing JSON null?

### Exercise 9. Validating qty

Suppose `qty` can be a JSON number, JSON string, JSON null, or missing. Write a `CASE` converting to number only when the JSON type is `number`.

### Exercise 10. Order 101 total

Calculate `SUM(qty * unitPrice)` across both items of order 101. What is the total?

### Exercise 11. Two-level expansion

JSON has `shipments[*].items[*]`. How many `jsonb_array_elements` calls are needed, and which keys must be kept to distinguish items across shipments?

### Exercise 12. Normalizing items into a relational table

Write an `INSERT ... SELECT` from order 101 into `lab_order_item_rows_364` (`order_id, item_ordinal, sku, qty`). Why is UPSERT alone insufficient when an element is deleted from a newer array?

### Exercise 13. MySQL JSON_TABLE

Write a MySQL 8.0 query expanding `$.items[*]` into `ordinal, sku, qty`. What number does ordinal start at?

### Exercise 14. MySQL scalar array

For `["red","green"]`, what does `PATH '$'` mean in `JSON_TABLE`? What happens if you mistakenly write `PATH '$.sku'`?

### Exercise 15. SQL Server OPENJSON

Expand `[{"sku":"A"},{"sku":"B"}]` using `OPENJSON`. What values does `[key]` return for the two elements? How do you extract `sku` and convert key to INT?

### Exercise 16. SQL Server OUTER APPLY

An order has `items=[]`. What is the difference between `CROSS APPLY OPENJSON` and `OUTER APPLY OPENJSON`?

### Exercise 17. OPENJSON WITH

When using `OPENJSON(...) WITH(sku NVARCHAR(40) '$.sku')`, is the default `[key]` column still available for offset? If offset is required, how do you preserve it?

### Exercise 18. Oracle JSON_TABLE

In Oracle, what syntax retrieves 1-based position and maps `sku`? What string type is commonly used in examples?

### Exercise 19. SQLite json_each

For `json_each('[10,20,30]')`, what values does `key` hold? How does it differ from PostgreSQL `WITH ORDINALITY`?

### Exercise 20. SQLite json_tree

When traversing JSON at unknown arbitrary depths, which function is better suited? Should `json_tree.id` be used as a durable business key?

### Exercise 21. BigQuery UNNEST

Write the BigQuery pattern using `JSON_QUERY_ARRAY`, `UNNEST`, and `WITH OFFSET` to retrieve item positions. What is the first element's offset?

### Exercise 22. Snowflake FLATTEN

A table has `doc VARIANT` containing `items`. Write `LATERAL FLATTEN(INPUT => doc:items)` selecting `INDEX` and `VALUE:sku`. Which option retains a row for empty expansions?

### Exercise 23. Performance and grain

A table has 2 million orders with 10 items each. A query expands all items and joins to a classification table with 3 categories per SKU. How many intermediate rows can be produced, and why might revenue get multiplied?

### Exercise 24. NULL and COUNT(*)

A `LEFT JOIN` array expansion produces 1 null-extended row for an empty-array order. How do `COUNT(*)` and `COUNT(ordinal)` differ per order?

### Exercise 25. Detecting schema-violating data

An order has `items="oops"` instead of an array. When should you coerce it to `[]`, and when must you raise an error? Describe the risk of silently treating mistyped data as an empty array.

---

## 46. Suggested solutions

### Exercise 1

```sql
SELECT
    o.order_id,
    e.elem ->> 'sku' AS sku
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL
    jsonb_array_elements(o.payload -> 'items') AS e(elem)
WHERE o.order_id = 101;
```

Returns two rows with SKUs `BK-01` and `PEN-02`. Only order 101 is selected because its input is a schema-valid array.

### Exercise 2

```sql
SELECT
    o.order_id,
    e.ordinal,
    e.elem ->> 'sku' AS sku
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL
    jsonb_array_elements(o.payload -> 'items')
    WITH ORDINALITY AS e(elem, ordinal)
WHERE o.order_id = 101
ORDER BY o.order_id, e.ordinal;
```

Ordinals are **1, 2**.

### Exercise 3

`CROSS JOIN LATERAL` only emits rows when the expansion returns elements. For `[]`, it emits 0 rows so order 102 disappears. To keep parent rows:

```sql
LEFT JOIN LATERAL jsonb_array_elements(...) AS e(elem) ON TRUE
```

The retained row has SQL NULL in columns from `e`; it is not a real item.

### Exercise 4

```sql
SELECT
    order_id,
    payload ? 'items' AS has_items,
    jsonb_typeof(payload -> 'items') AS items_type
FROM lab_json_orders_364
WHERE order_id IN (103, 104)
ORDER BY order_id;
```

Order 103: `has_items=false`, `items_type IS NULL`. Order 104: `has_items=true`, `items_type='null'` as text.

### Exercise 5

`ordinal` receives 1 and 2 because array 107 **has two real elements**. The first is JSON null, so `->>'sku'` yields NULL. `sku IS NOT NULL` only matches the object at position 2, ignoring the JSON null element.

### Exercise 6

```sql
SELECT
    o.order_id,
    COUNT(e.ordinal) AS element_count
FROM lab_json_orders_364 AS o
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(o.payload -> 'items') = 'array'
        THEN o.payload -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(elem, ordinal) ON TRUE
GROUP BY o.order_id
ORDER BY o.order_id;
```

Results for orders 101–107: **2, 0, 0, 0, 1, 0, 2**.

### Exercise 7

Use `jsonb_array_elements_text`:

```sql
SELECT e.ordinal, e.value
FROM jsonb_array_elements_text(
    '["A","B","C"]'::jsonb
) WITH ORDINALITY AS e(value, ordinal)
ORDER BY e.ordinal;
```

`C` is at position **3**.

### Exercise 8

```sql
SELECT x.sku, x.qty
FROM jsonb_to_recordset(
    '[{"sku":"A","qty":2},{"sku":"B","qty":3}]'::jsonb
) AS x(sku TEXT, qty INTEGER);
```

This function expects an **array of objects**. Arrays containing JSON null or scalars cannot be assumed to turn into valid records; classify elements first.

### Exercise 9

```sql
CASE
    WHEN jsonb_typeof(elem -> 'qty') = 'number'
    THEN (elem ->> 'qty')::NUMERIC
    ELSE NULL
END
```

This is basic JSON type checking; still validate positive integer and range bounds per contract.

### Exercise 10

`BK-01`: `2 × 50.00 = 100.00`. `PEN-02`: `3 × 5.00 = 15.00`. Total **115.00**.

```sql
SELECT SUM(
    (e.elem ->> 'qty')::NUMERIC
    * (e.elem ->> 'unitPrice')::NUMERIC
) AS total_amount
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL
    jsonb_array_elements(o.payload -> 'items') AS e(elem)
WHERE o.order_id = 101;
```

### Exercise 11

Use **two** expansion steps: first `shipments`, then `items` of the current shipment. Retain at least `shipment_pos` and `item_pos`, along with order ID if spanning multiple orders.

### Exercise 12

```sql
BEGIN;

INSERT INTO lab_order_item_rows_364 (
    order_id, item_ordinal, sku, qty
)
SELECT
    o.order_id,
    e.ordinal,
    e.elem ->> 'sku',
    (e.elem ->> 'qty')::INTEGER
FROM lab_json_orders_364 AS o
CROSS JOIN LATERAL
    jsonb_array_elements(o.payload -> 'items')
    WITH ORDINALITY AS e(elem, ordinal)
WHERE o.order_id = 101;

ROLLBACK;
```

Upsert does not delete item rows removed from a newer snapshot; you need a controlled DELETE/replace step and consider stable item keys.

### Exercise 13

```sql
SELECT jt.ordinal, jt.sku, jt.qty
FROM JSON_TABLE(
    '{"items":[{"sku":"A","qty":2}]}',
    '$.items[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        sku VARCHAR(40) PATH '$.sku',
        qty INT PATH '$.qty'
    )
) AS jt;
```

`FOR ORDINALITY` in MySQL starts at **1**.

### Exercise 14

`PATH '$'` in a scalar row context extracts **the current element's value**, e.g., `red` or `green`. `PATH '$.sku'` looks for an object property that does not exist on strings, returning NULL or triggering `ON EMPTY` behavior.

### Exercise 15

`OPENJSON` returns `[key]='0'` and `'1'` for arrays. Example:

```sql
SELECT
    TRY_CONVERT(INT, j.[key]) AS offset0,
    JSON_VALUE(j.[value], '$.sku') AS sku
FROM OPENJSON(
    N'[{"sku":"A"},{"sku":"B"}]'
) AS j
ORDER BY offset0;
```

### Exercise 16

`CROSS APPLY` emits no row for orders with empty arrays; `OUTER APPLY` retains **the parent row** with SQL NULL in element JSON columns.

### Exercise 17

No. When using a `WITH` explicit schema, default `key/value/type` columns are omitted from the output. To retain offset, run default `OPENJSON` first to keep `[key]`, then extract fields with `JSON_VALUE` or a chained `OPENJSON WITH` step.

### Exercise 18

```sql
SELECT jt.ordinal, jt.sku
FROM JSON_TABLE(
    '[{"sku":"A"},{"sku":"B"}]',
    '$[*]'
    COLUMNS (
        ordinal FOR ORDINALITY,
        sku VARCHAR2(40) PATH '$.sku'
    )
) jt;
```

Positions are **1, 2**; example string type is Oracle's `VARCHAR2`.

### Exercise 19

`json_each('[10,20,30]')` returns keys **0, 1, 2** for array elements. PostgreSQL `WITH ORDINALITY` produces **1, 2, 3**.

### Exercise 20

`json_tree` traverses multiple levels. Never use `json_tree.id` as a durable business key because it is an internal traversal node ID; derive keys from data properties or defined paths.

### Exercise 21

```sql
SELECT
    o.order_id,
    offset0,
    JSON_VALUE(item, '$.sku') AS sku
FROM orders AS o
CROSS JOIN UNNEST(
    JSON_QUERY_ARRAY(o.payload, '$.items')
) AS item WITH OFFSET AS offset0
ORDER BY o.order_id, offset0;
```

The first element has `offset0=0`.

### Exercise 22

```sql
SELECT
    o.order_id,
    f.index AS offset0,
    f.value:sku::STRING AS sku
FROM orders AS o,
LATERAL FLATTEN(
    INPUT => o.doc:items,
    OUTER => TRUE
) AS f;
```

`OUTER => TRUE` handles empty expansions in Snowflake. In real reporting, distinguish placeholder rows from real items via metadata columns.

### Exercise 23

2 million × 10 items = **20 million item rows**. Joining each item with 3 categories produces **60 million intermediate rows**. Summing `qty`/`amount` after that JOIN without adjusting grain multiplies totals by 3.

### Exercise 24

For an empty-array order retained via LEFT JOIN:

- `COUNT(*) = 1` because of the one null-extended parent row.
- `COUNT(ordinal) = 0` because there are no actual element positions.

### Exercise 25

If the task only displays an optional list and the contract permits treating malformed data as empty, falling back to `[]` **with a warning flag** can work.

In order ingestion, billing, or critical data sync, `"items":"oops"` is a **schema violation** that should be rejected or quarantined. Silently ignoring it turns an order with products but bad formatting into **an empty order**, losing revenue or skipping inventory checks.

---

## 47. Cleaning up the practice environment

Only drop **tables created by this lesson in your dedicated test database/schema**, after all related transactions finish.

### PostgreSQL

```sql
DROP TABLE IF EXISTS lab_order_item_rows_364;
DROP TABLE IF EXISTS lab_products_364;
DROP TABLE IF EXISTS lab_json_orders_364;
```

### MySQL

```sql
DROP TABLE IF EXISTS lab_json_orders_mysql_364;
```

### SQL Server

```sql
DROP TABLE IF EXISTS dbo.lab_json_orders_364;
```

### SQLite

```sql
DROP TABLE IF EXISTS lab_json_orders_sqlite_364;
```

Never run `DROP` on tables outside the lab scope or in another application's schema just because they share a name with an example.

---

## 48. Summary and dialect translation rules

**Expanding JSON arrays into rows** transforms an array-valued attribute into a SQL relation with **one row per element**. Doing it accurately requires preserving **parent keys**, capturing **element positions**, extracting **typed values**, and deciding **whether to retain empty parents**.

Key rules:

1. **Right path:** distinguish root array `'$[*]'` from nested `'$.items[*]'`.
2. **Right dialect:** PostgreSQL uses `jsonb_array_elements`/`LATERAL`; MySQL/Oracle use `JSON_TABLE`; SQL Server uses `OPENJSON`/`APPLY`; SQLite uses `json_each`/`json_tree`; BigQuery uses `UNNEST`; Snowflake uses `FLATTEN`.
3. **Right indexing:** PostgreSQL `WITH ORDINALITY` and MySQL/Oracle `FOR ORDINALITY` are **1-based**; SQL Server/SQLite/BigQuery/Snowflake in these array patterns are **0-based**.
4. **Right row counts:** inner/cross expansions drop parents without elements; left/outer expansions keep one null-extended parent row. `COUNT(*)` after outer expansion **is not** item count.
5. **Right NULL semantics:** empty arrays, missing keys, JSON null, JSON null elements, and null object fields are distinct cases.
6. **Right schema:** never blindly cast every `qty` to a number; validate JSON type, missing/mistyped policies, positive integers, and bounds.
7. **Right order:** capture ordinal/offset during expansion, then `ORDER BY`. Never infer array position from arbitrary SQL row order.
8. **Right grain:** expansion multiplies rows; subsequent one-to-many JOINs multiply SUM/COUNT if grain is unchecked.
9. **Right architecture:** if constantly joining, filtering, or aggregating items at scale, consider a keyed/indexed relational child table; when syncing JSON snapshots, handle deletes and reordering too.
10. **Right security:** bind JSON via parameters, limit payload size/nesting depth, enforce data access controls, and benchmark costs on realistic workloads.

When porting SQL across DBMSs, **never translate keyword-for-keyword**. Start from the data contract: *how many items per order, what each NULL state means, where positions start, and whether empty parents are retained*. Then pick the array-expansion construct suited to your DBMS, version, and business requirements.

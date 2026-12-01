# Building JSON Objects, Arrays, and Aggregating Relational Data

## 1. From multiple relational rows to a single JSON document

In a relational database, an order is typically stored across multiple tables:

- `customers` holds customer details.
- `orders` holds orders, each referencing a customer.
- `order_items` holds the line items belonging to an order.
- `products` holds product names and details.
- `payments` holds payment attempts; one order can have multiple payments.

When sending data to a web/mobile app or another system, you often need **a single JSON object with nested arrays** rather than four separate rowsets.

Example of one order:

~~~json
{
  "orderId": 1001,
  "status": "PAID",
  "customer": {
    "customerId": 1,
    "name": "An"
  },
  "items": [
    {
      "lineNo": 1,
      "sku": "NOTE-01",
      "productName": "Notebook",
      "quantity": 2,
      "unitPrice": 50.00
    },
    {
      "lineNo": 2,
      "sku": "PEN-02",
      "productName": "Ballpoint Pen",
      "quantity": 3,
      "unitPrice": 10.00
    }
  ],
  "subtotal": 130.00,
  "payments": [
    {"paymentId": 501, "method": "CARD", "amount": 100.00},
    {"paymentId": 502, "method": "CASH", "amount": 30.00}
  ]
}
~~~

The dataset in JSON has a **different shape** from the result of a flat JOIN:

~~~text
Relational:
customers ──1:N── orders ──1:N── order_items ──N:1── products
                       │
                       └──────1:N── payments

JSON:
{
  "orderId": ...,
  "customer": { ... },
  "items": [ { ... }, { ... } ],
  "payments": [ { ... }, { ... } ]
}
~~~

This lesson focuses on three core skills:

1. **Building JSON objects** from SQL columns, e.g., `jsonb_build_object(...)`.
2. **Building JSON arrays** from multiple rows, e.g., `jsonb_agg(...)`.
3. **Aggregating relations at the right grain**: one parent row becomes one object, child rows become an array, and multiple child branches are aggregated separately to prevent row multiplication.

The main examples use **PostgreSQL** and the `jsonb` type. Later sections compare MySQL, SQL Server, SQLite, Oracle, and SQL/JSON. Syntax as well as NULL, ordering, and data-type rules vary across engines.

## 2. What kind of structure is JSON?

A JSON document has six basic value types:

| JSON Type | Example | Meaning in queries |
| --- | --- | --- |
| Object | `{"id": 1, "name": "An"}` | Key–value property set for an entity |
| Array | `[{"id": 1}, {"id": 2}]` | Ordered list of elements |
| String | `"Processing"` | Unicode text string |
| Number | `12.5` | Numeric value in JSON syntax |
| Boolean | `true` | True/false value |
| null | `null` | JSON null value |

A JSON document can be an object, an array, or a scalar value. In API design, however, an object is usually the root shape because it is easy to extend fields and define contracts.

### 2.1. A SQL row is not automatically a JSON object

The result of:

~~~sql
SELECT order_id, order_status
FROM orders
WHERE order_id = 1001;
~~~

has two columns in a SQL row. It is not automatically equivalent to the JSON string:

~~~json
{"orderId": 1001, "status": "PAID"}
~~~

To construct JSON in the database, you need **builder functions** with explicit keys and values. SQL naming may use `order_id` while the API contract uses `orderId`; object builders let you map between these naming styles.

### 2.2. PostgreSQL json and jsonb

PostgreSQL has two primary JSON types:

| Criterion | `json` | `jsonb` |
| --- | --- | --- |
| Storage | Syntax-checked JSON text representation | Parsed binary representation |
| Whitespace and text formatting | Preserves input formatting better | Does not preserve original formatting |
| Object key ordering | Preserves key order from input text | Does not guarantee object key order |
| Duplicate object keys | Can preserve text containing duplicate keys | Does not keep multiple copies of a key; one value is retained |
| Operators/indexing | Available but more limited | Richer operators and indexing capabilities |
| JSON aggregation/mutation | Has `json_*` functions | Has `jsonb_*` functions and convenient operators |

Example:

~~~sql
SELECT
    json_build_object('id', 1, 'active', TRUE) AS as_json,
    jsonb_build_object('id', 1, 'active', TRUE) AS as_jsonb;
~~~

In this lesson, `jsonb` is chosen because queries building, combining, and inspecting documents stay type-consistent. **Do not assume `jsonb` is always better than `json` in every scenario**: if you must preserve exact original text, formatting, or payload signatures, storage requirements differ.

### 2.3. A JSON array is not a relational table

An array such as:

~~~json
[
  {"lineNo": 1, "sku": "NOTE-01"},
  {"lineNo": 2, "sku": "PEN-02"}
]
~~~

is a single JSON value. By default it has no foreign keys, unique constraints, or relational indexes per element like `order_items`.

Therefore, a common architecture is to **store data requiring integrity in relational tables**, and **build JSON when exporting data**. Just because an API expects JSON does not mean every relational table should be replaced with a `jsonb` column.

## 3. Sample dataset with complete one-to-many relationships

Statements from here through section 16 are **PostgreSQL**. Use a dedicated practice database to avoid modifying live application data.

### 3.1. Customers table

~~~sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    city TEXT
);

INSERT INTO customers (customer_id, full_name, city)
VALUES
    (1, 'An',   'Hanoi'),
    (2, 'Bình', 'Ho Chi Minh City'),
    (3, 'Chi',  'Da Nang'),
    (4, 'Dũng', NULL);
~~~

### 3.2. Products table

~~~sql
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    list_price NUMERIC(12, 2) NOT NULL
        CHECK (list_price >= 0)
);

INSERT INTO products (
    product_id, sku, product_name, list_price
)
VALUES
    (10, 'NOTE-01', 'Notebook', 50.00),
    (20, 'PEN-02',  'Ballpoint Pen', 10.00),
    (30, 'BAG-03',  'Shoulder Bag', 200.00);
~~~

### 3.3. Orders table

~~~sql
CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    order_status TEXT NOT NULL
        CHECK (
            order_status IN (
                'NEW', 'PENDING', 'PAID', 'CANCELLED'
            )
        )
);

INSERT INTO orders (
    order_id, customer_id, ordered_at, order_status
)
VALUES
    (1001, 1, TIMESTAMPTZ '2026-10-01 09:00:00+07', 'PAID'),
    (1002, 1, TIMESTAMPTZ '2026-10-03 10:00:00+07', 'PENDING'),
    (1003, 2, TIMESTAMPTZ '2026-10-04 11:00:00+07', 'PAID'),
    (1004, 3, TIMESTAMPTZ '2026-10-05 12:00:00+07', 'CANCELLED'),
    (1005, 2, TIMESTAMPTZ '2026-10-06 13:00:00+07', 'PAID');
~~~

Customer `Dũng` has no orders yet. This illustrates how to produce an **empty array `[]`** for a relationship with zero child rows.

### 3.4. Order line items

~~~sql
CREATE TABLE order_items (
    order_id INTEGER NOT NULL
        REFERENCES orders(order_id),
    line_no INTEGER NOT NULL
        CHECK (line_no > 0),
    product_id INTEGER NOT NULL
        REFERENCES products(product_id),
    quantity INTEGER NOT NULL
        CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
)
VALUES
    (1001, 1, 10, 2,  50.00),
    (1001, 2, 20, 3,  10.00),
    (1002, 1, 30, 1, 200.00),
    (1003, 1, 20, 4,  10.00),
    (1003, 2, 30, 1, 180.00),
    (1005, 1, 10, 1,  50.00);
~~~

We intentionally leave order `1004` without line items. In production, a cancelled order might keep historical lines; here it simulates handling an empty child set.

Subtotals calculated from line items:

| order_id | Calculation | Subtotal |
| ---: | --- | ---: |
| 1001 | 2 × 50 + 3 × 10 | 130.00 |
| 1002 | 1 × 200 | 200.00 |
| 1003 | 4 × 10 + 1 × 180 | 220.00 |
| 1004 | No line items | 0.00 |
| 1005 | 1 × 50 | 50.00 |

`unit_price` in `order_items` is the **unit price at the time of sale**, which can differ from current `products.list_price`. For example, order 1003 sold the bag at 180 even though the list price is 200.

### 3.5. Payments

~~~sql
CREATE TABLE payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES orders(order_id),
    payment_method TEXT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL
        CHECK (amount >= 0),
    payment_status TEXT NOT NULL
        CHECK (
            payment_status IN (
                'CAPTURED', 'FAILED', 'PENDING'
            )
        )
);

INSERT INTO payments (
    payment_id, order_id,
    payment_method, amount, payment_status
)
VALUES
    (501, 1001, 'CARD',     100.00, 'CAPTURED'),
    (502, 1001, 'CASH',      30.00, 'CAPTURED'),
    (503, 1003, 'TRANSFER', 220.00, 'CAPTURED'),
    (504, 1005, 'CASH',      50.00, 'CAPTURED');
~~~

Order `1001` has **2 line items** and **2 payments**. This is an essential scenario to see how joining two one-to-many relationships causes **row multiplication** if JSON is aggregated at the wrong level.

### 3.6. Relationship map

~~~text
customers (1) ────< orders (N)
                       |
                       +────< order_items (N) >──── products (1)
                       |
                       +────< payments (N)

Customer 1 / An
  ├── Order 1001: 2 items, 2 payments
  └── Order 1002: 1 item, 0 payments

Customer 2 / Bình
  ├── Order 1003: 2 items, 1 payment
  └── Order 1005: 1 item, 1 payment

Customer 3 / Chi
  └── Order 1004: 0 items, 0 payments

Customer 4 / Dũng
  └── No orders
~~~

JSON output must respect these cardinalities faithfully—without duplicating line items or turning an empty relation into an array holding a single all-`null` object.

## 4. Building a JSON object with jsonb_build_object

### 4.1. Basic syntax

PostgreSQL:

~~~sql
SELECT jsonb_build_object(
    'orderId', 1001,
    'status', 'PAID',
    'paid', TRUE,
    'amount', 130.00
) AS payload;
~~~

JSON value:

~~~json
{
  "orderId": 1001,
  "status": "PAID",
  "paid": true,
  "amount": 130.00
}
~~~

The syntax takes alternating **key, value** pairs:

~~~text
jsonb_build_object(
    key_1, value_1,
    key_2, value_2,
    ...
)
~~~

In PostgreSQL, the argument count must form pairs; passing an odd number of arguments is invalid. Key names are converted to JSON strings per function rules. SQL values are converted to the appropriate JSON value types.

### 4.2. Building an object from table columns

~~~sql
SELECT
    c.customer_id,
    jsonb_build_object(
        'customerId', c.customer_id,
        'name', c.full_name,
        'city', c.city
    ) AS customer_json
FROM customers AS c
WHERE c.customer_id = 1;
~~~

JSON result:

~~~json
{
  "customerId": 1,
  "name": "An",
  "city": "Hanoi"
}
~~~

The outer `customer_id` remains a SQL column; `customer_json` is **a single `jsonb` value**. This is useful when an application expects SQL rows each carrying its own JSON payload.

### 4.3. Nesting an object inside an object

~~~sql
SELECT jsonb_build_object(
    'orderId', o.order_id,
    'status', o.order_status,
    'customer', jsonb_build_object(
        'customerId', c.customer_id,
        'name', c.full_name
    )
) AS order_json
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.order_id = 1001;
~~~

Result:

~~~json
{
  "orderId": 1001,
  "status": "PAID",
  "customer": {
    "customerId": 1,
    "name": "An"
  }
}
~~~

This is an **object nested inside an object**, not a string containing braces. Because the inner `jsonb_build_object` returns `jsonb`, the outer builder preserves the nested JSON structure.

### 4.4. Never concatenate strings to build JSON

Unsafe pattern:

~~~sql
-- DO NOT USE:
SELECT
    '{"name":"' || full_name || '"}' AS document
FROM customers;
~~~

If `full_name` contains `"`, `\`, or control characters, manual concatenation produces invalid JSON or alters data meaning. For example, a name like `A "Book"` requires proper escaping.

Use:

~~~sql
SELECT jsonb_build_object(
    'name', full_name
) AS document
FROM customers;
~~~

The JSON builder handles escaping per data type. This **does not replace SQL parameterization** in applications: user-supplied filter values in SQL queries must still be bound safely to prevent SQL injection.

### 4.5. Specify keys clearly; do not confuse column names and values

These two queries are not the same:

~~~sql
-- Fixed key named "customerId".
SELECT jsonb_build_object(
    'customerId', customer_id
)
FROM customers;
~~~

~~~sql
-- Key taken from the VALUE of column full_name.
SELECT jsonb_build_object(
    full_name, customer_id
)
FROM customers;
~~~

If the API expects key `customerId`, pass a literal for the key name. Data-driven dynamic keys are only appropriate when intentionally constructing a map object like `{"NOTE-01": 2, "PEN-02": 3}`.

## 5. Numbers, strings, booleans, and NULL when building objects

### 5.1. Keeping numbers as JSON numbers

~~~sql
SELECT jsonb_build_object(
    'quantity', 2,
    'unitPrice', 50.00::NUMERIC,
    'active', TRUE,
    'sku', 'NOTE-01'
) AS payload;
~~~

Resulting types:

~~~json
{
  "quantity": 2,
  "unitPrice": 50.00,
  "active": true,
  "sku": "NOTE-01"
}
~~~

Do not cast every number to `TEXT`:

~~~sql
-- Easily breaks contract because unitPrice becomes a JSON string.
SELECT jsonb_build_object(
    'unitPrice', 50.00::TEXT
);
~~~

That produces `"unitPrice": "50.00"`, not a JSON number. In API design, monetary amounts often require **an explicit precision contract**: many JavaScript clients parse JSON numbers as IEEE-754 Numbers, which cannot represent all decimals or large integers exactly.

To avoid client precision issues, API contracts may specify fixed-format decimal strings or integer minor units. That is an **interface contract decision**, not a reason for the database to always cast numbers to strings.

### 5.2. SQL NULL becomes JSON null in object builders

~~~sql
SELECT jsonb_build_object(
    'customerId', customer_id,
    'city', city
) AS document
FROM customers
WHERE customer_id = 4;
~~~

Customer Dũng has `city IS NULL`, so the resulting object contains:

~~~json
{"customerId": 4, "city": null}
~~~

**JSON null is not the same as an omitted key.** These two documents are not equivalent under API contracts:

~~~json
{"customerId": 4, "city": null}
~~~

~~~json
{"customerId": 4}
~~~

The first explicitly states the `city` key holds null; the second omits the `city` key.

### 5.3. Stripping null keys when intentionally desired

PostgreSQL:

~~~sql
SELECT jsonb_strip_nulls(
    jsonb_build_object(
        'customerId', customer_id,
        'name', full_name,
        'city', city
    )
) AS document
FROM customers
WHERE customer_id = 4;
~~~

Result:

~~~json
{"customerId": 4, "name": "Dũng"}
~~~

`jsonb_strip_nulls` removes object properties whose value is JSON null per function rules; it does not turn an **empty array** into an absent key.

Pick an explicit policy:

- **Emit key with null** if clients need "known property with empty value."
- **Omit key** if the API defines optional fields as absent when unset.
- **Emit `[]`** for empty child sets if the API requires lists to always be present.

### 5.4. SQL NULL vs. string "null"

~~~sql
SELECT jsonb_build_object(
    'sqlNull', NULL,
    'textNull', 'null',
    'emptyText', ''
);
~~~

Result has three distinct types:

~~~json
{
  "sqlNull": null,
  "textNull": "null",
  "emptyText": ""
}
~~~

Never emit the string `"null"` as a substitute for JSON null. When returning JSON to clients, preserve the distinction between no value, empty string, zero, and empty array.

## 6. Building a JSON array from fixed values

### 6.1. jsonb_build_array

~~~sql
SELECT jsonb_build_array(
    'PAID', 'PENDING', 'CANCELLED'
) AS statuses;
~~~

Result:

~~~json
["PAID", "PENDING", "CANCELLED"]
~~~

Objects can be nested inside:

~~~sql
SELECT jsonb_build_array(
    jsonb_build_object('id', 1, 'name', 'An'),
    jsonb_build_object('id', 2, 'name', 'Bình')
) AS customers;
~~~

Result:

~~~json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Bình"}
]
~~~

`jsonb_build_array` fits when elements are known at SQL authoring time. When data comes from **multiple queried rows**, you need an aggregate function like `jsonb_agg`.

### 6.2. Objects do not guarantee key order; arrays preserve element order

Conceptually, a JSON object is an unordered key–value map; key order is rarely part of the data contract. In PostgreSQL `jsonb`, key ordering can change during storage/display.

JSON arrays, by contrast, have ordered elements:

~~~json
[{"lineNo": 1}, {"lineNo": 2}]
~~~

differs from:

~~~json
[{"lineNo": 2}, {"lineNo": 1}]
~~~

If the client displays line items by `line_no`, specify ordering **right inside the array aggregate**; never rely on physical table order.

## 7. jsonb_agg: turning multiple rows into an array

### 7.1. Creating a SKU list for one order

~~~sql
SELECT
    oi.order_id,
    jsonb_agg(
        p.sku
        ORDER BY oi.line_no
    ) AS skus
FROM order_items AS oi
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE oi.order_id = 1001
GROUP BY oi.order_id;
~~~

Result:

~~~json
["NOTE-01", "PEN-02"]
~~~

`jsonb_agg` is an **aggregate function**: it accepts one value per **input row** and collects them into a single JSON array.

### 7.2. Aggregating an array of objects

~~~sql
SELECT
    oi.order_id,
    jsonb_agg(
        jsonb_build_object(
            'lineNo', oi.line_no,
            'sku', p.sku,
            'productName', p.product_name,
            'quantity', oi.quantity,
            'unitPrice', oi.unit_price
        )
        ORDER BY oi.line_no
    ) AS items
FROM order_items AS oi
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE oi.order_id = 1001
GROUP BY oi.order_id;
~~~

Result:

~~~json
[
  {
    "lineNo": 1,
    "sku": "NOTE-01",
    "productName": "Notebook",
    "quantity": 2,
    "unitPrice": 50.00
  },
  {
    "lineNo": 2,
    "sku": "PEN-02",
    "productName": "Ballpoint Pen",
    "quantity": 3,
    "unitPrice": 10.00
  }
]
~~~

Each `order_items` row builds **one object**, and `jsonb_agg` builds **one array** containing those objects.

### 7.3. Place ORDER BY inside the aggregate

Correct:

~~~sql
jsonb_agg(
    jsonb_build_object('lineNo', oi.line_no, 'sku', p.sku)
    ORDER BY oi.line_no
)
~~~

Unreliable:

~~~sql
SELECT jsonb_agg(jsonb_build_object('lineNo', line_no))
FROM (
    SELECT line_no
    FROM order_items
    ORDER BY line_no
) AS pre_sorted;
~~~

A subquery `ORDER BY` may produce the desired order in specific cases, yet if results flow through joins/aggregates or the optimizer changes plans, **you cannot rely on input row ordering as a general guarantee**. Placing `ORDER BY` **inside `jsonb_agg` itself** is the clearest way to guarantee element order in PostgreSQL.

To avoid non-deterministic ties, include a tie-breaker key:

~~~sql
jsonb_agg(
    jsonb_build_object('lineNo', oi.line_no)
    ORDER BY oi.order_id, oi.line_no
)
~~~

Within a single order filtered by `order_id`, `line_no` is unique and sufficient; across broader sets, include appropriate sort keys.

### 7.4. Without GROUP BY, all source rows collapse into one array

~~~sql
SELECT jsonb_agg(order_id ORDER BY order_id) AS all_order_ids
FROM orders;
~~~

Result:

~~~json
[1001, 1002, 1003, 1004, 1005]
~~~

This returns **one SQL row** containing one array value. To produce one array **per customer**, use `GROUP BY customer_id` or a correlated subquery.

### 7.5. GROUP BY at the right parent level

~~~sql
SELECT
    o.customer_id,
    jsonb_agg(
        o.order_id
        ORDER BY o.ordered_at, o.order_id
    ) AS order_ids
FROM orders AS o
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

Result:

| customer_id | order_ids |
| ---: | --- |
| 1 | `[1001, 1002]` |
| 2 | `[1003, 1005]` |
| 3 | `[1004]` |

Customer `4` has no rows in `orders`, so they **do not appear in the output** of a query starting from `orders`. To retain customers without orders, start from `customers` as the parent table and handle empty arrays.

## 8. Empty arrays, JSON null, and LEFT JOIN

### 8.1. Aggregating zero rows returns SQL NULL

~~~sql
SELECT jsonb_agg(
    jsonb_build_object(
        'lineNo', oi.line_no,
        'quantity', oi.quantity
    )
) AS items
FROM order_items AS oi
WHERE oi.order_id = 1004;
~~~

Because order `1004` has no line items, `jsonb_agg` returns **SQL NULL**, not `[]`.

In many APIs, a list-typed field must be `[]` even when empty.

### 8.2. COALESCE returning []

~~~sql
SELECT COALESCE(
    jsonb_agg(
        jsonb_build_object(
            'lineNo', oi.line_no,
            'quantity', oi.quantity
        )
    ),
    '[]'::jsonb
) AS items
FROM order_items AS oi
WHERE oi.order_id = 1004;
~~~

Result:

~~~json
[]
~~~

`'[]'::jsonb` is an empty JSON array value, not the JSON string `"[]"`.

Wrong type intent:

~~~sql
COALESCE(jsonb_agg(...), '[]'::text)
~~~

Mixing incompatible types can prevent PostgreSQL from resolving types as intended. Keep both the expression and fallback as `jsonb`.

### 8.3. LEFT JOIN can generate a fake row with NULL right-hand columns

Query:

~~~sql
SELECT
    o.order_id,
    jsonb_agg(
        jsonb_build_object(
            'lineNo', oi.line_no,
            'quantity', oi.quantity
        )
    ) AS items
FROM orders AS o
LEFT JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.order_id = 1004
GROUP BY o.order_id;
~~~

This does **not** return `[]`. Because `LEFT JOIN` retains the parent row, the right side produces one **null-extended** row, so the object builder runs and constructs an object with null values:

~~~json
[
  {"lineNo": null, "quantity": null}
]
~~~

This is a **phantom element**, not a true empty list.

### 8.4. FILTER removes null-extended rows

Correct:

~~~sql
SELECT
    o.order_id,
    COALESCE(
        jsonb_agg(
            jsonb_build_object(
                'lineNo', oi.line_no,
                'quantity', oi.quantity
            )
            ORDER BY oi.line_no
        ) FILTER (
            WHERE oi.order_id IS NOT NULL
        ),
        '[]'::jsonb
    ) AS items
FROM orders AS o
LEFT JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.order_id = 1004
GROUP BY o.order_id;
~~~

Result:

| order_id | items |
| ---: | --- |
| 1004 | `[]` |

`oi.order_id` is part of the **PRIMARY KEY**, so it can never be NULL on a real child row. It is a reliable guard distinguishing real child rows from LEFT JOIN placeholder rows.

**Never filter on a nullable child column** like `note IS NOT NULL`, because that accidentally drops valid child rows whose note is empty.

### 8.5. One query for all orders, including orders without items

~~~sql
SELECT
    o.order_id,
    COALESCE(
        jsonb_agg(
            jsonb_build_object(
                'lineNo', oi.line_no,
                'productId', oi.product_id,
                'quantity', oi.quantity
            )
            ORDER BY oi.line_no
        ) FILTER (
            WHERE oi.order_id IS NOT NULL
        ),
        '[]'::jsonb
    ) AS items
FROM orders AS o
LEFT JOIN order_items AS oi
  ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
~~~

All five orders appear; `1004` has `items=[]`. This is the standard pattern for mapping **one-to-many** relationships.

## 9. Packaging an order as an object with items and subtotal

### 9.1. Aggregating by order_id

~~~sql
SELECT
    o.order_id,
    jsonb_build_object(
        'orderId', o.order_id,
        'status', o.order_status,
        'items', COALESCE(
            jsonb_agg(
                jsonb_build_object(
                    'lineNo', oi.line_no,
                    'sku', p.sku,
                    'productName', p.product_name,
                    'quantity', oi.quantity,
                    'unitPrice', oi.unit_price
                )
                ORDER BY oi.line_no
            ) FILTER (
                WHERE oi.order_id IS NOT NULL
            ),
            '[]'::jsonb
        ),
        'subtotal', COALESCE(
            SUM(oi.quantity * oi.unit_price),
            0::NUMERIC
        )
    ) AS order_json
FROM orders AS o
LEFT JOIN order_items AS oi
  ON oi.order_id = o.order_id
LEFT JOIN products AS p
  ON p.product_id = oi.product_id
WHERE o.order_id = 1001
GROUP BY o.order_id, o.order_status;
~~~

Result:

~~~json
{
  "orderId": 1001,
  "status": "PAID",
  "items": [
    {
      "lineNo": 1,
      "sku": "NOTE-01",
      "productName": "Notebook",
      "quantity": 2,
      "unitPrice": 50.00
    },
    {
      "lineNo": 2,
      "sku": "PEN-02",
      "productName": "Ballpoint Pen",
      "quantity": 3,
      "unitPrice": 10.00
    }
  ],
  "subtotal": 130.00
}
~~~

Explanation:

- `GROUP BY` forms one group for order 1001.
- `jsonb_agg` collects all line items into an array.
- `FILTER` eliminates phantom rows when an order has no items.
- `SUM(quantity * unit_price)` calculates line-item subtotal.
- `jsonb_build_object` wraps both subtotal and array into the order object.

For `order_id=1004`, the same pattern yields `"items": []` and `"subtotal": 0`.

### 9.2. Why not SUM products.list_price?

`products.list_price` is the current catalog price; `order_items.unit_price` is the price recorded when the order was placed. If promotions, discounts, or price changes occurred later, using the current product price to calculate historical revenue is wrong.

The sum in the example is:

~~~sql
SUM(oi.quantity * oi.unit_price)
~~~

Not:

~~~sql
SUM(oi.quantity * p.list_price)
~~~

Here `subtotal` excludes shipping, tax, and refunds; in real systems, define monetary sources and formulas explicitly.

### 9.3. Limitations of multi-column GROUP BY

If you want to include many order or customer attributes in the object, you must add every non-aggregated column to `GROUP BY`, or separate child aggregation first and join back to the parent.

A multi-level JSON document is usually easier to write and maintain using **pre-aggregated CTEs**, **correlated subqueries**, or `LATERAL` rather than one giant `GROUP BY`.

## 10. LATERAL: building a child array per parent row

### 10.1. Concept

A subquery may need to reference the current parent row's `order_id`. PostgreSQL supports `LATERAL`:

~~~text
orders o
   |
   | for each o.order_id
   v
LATERAL query → aggregates items into one JSON array
   |
   v
jsonb_build_object(...) → one object per order
~~~

### 10.2. Complete example

~~~sql
SELECT
    o.order_id,
    jsonb_build_object(
        'orderId', o.order_id,
        'status', o.order_status,
        'items', lines.items,
        'subtotal', lines.subtotal
    ) AS document
FROM orders AS o
CROSS JOIN LATERAL (
    SELECT
        COALESCE(
            jsonb_agg(
                jsonb_build_object(
                    'lineNo', oi.line_no,
                    'sku', p.sku,
                    'quantity', oi.quantity,
                    'unitPrice', oi.unit_price
                )
                ORDER BY oi.line_no
            ),
            '[]'::jsonb
        ) AS items,
        COALESCE(
            SUM(oi.quantity * oi.unit_price),
            0::NUMERIC
        ) AS subtotal
    FROM order_items AS oi
    JOIN products AS p
      ON p.product_id = oi.product_id
    WHERE oi.order_id = o.order_id
) AS lines
WHERE o.order_id IN (1001, 1004)
ORDER BY o.order_id;
~~~

For order 1001, `lines.items` has two elements and subtotal 130. For order 1004, `lines.items=[]` and subtotal 0.

### 10.3. Why doesn't CROSS JOIN LATERAL drop order 1004?

Inside the `lines` subquery, `jsonb_agg` and `SUM` are aggregates **without `GROUP BY`**. Even when the input has zero rows, PostgreSQL still returns **one aggregate row** with NULL values, which `COALESCE` turns into `[]` and 0.

If you changed the subquery to include `GROUP BY oi.order_id`, it would return **0 rows** when no items exist. Then `CROSS JOIN LATERAL` would drop the parent row; to retain the parent, you would need `LEFT JOIN LATERAL ... ON TRUE` and null handling.

### 10.4. Correlated scalar subqueries also work

When you only need a small array:

~~~sql
SELECT
    o.order_id,
    jsonb_build_object(
        'orderId', o.order_id,
        'items', COALESCE(
            (
                SELECT jsonb_agg(
                    jsonb_build_object(
                        'lineNo', oi.line_no,
                        'quantity', oi.quantity
                    )
                    ORDER BY oi.line_no
                )
                FROM order_items AS oi
                WHERE oi.order_id = o.order_id
            ),
            '[]'::jsonb
        )
    ) AS document
FROM orders AS o
ORDER BY o.order_id;
~~~

The correlated subquery sits directly as the **value of the `items` field**. It returns a single scalar aggregate row; parents without items are never dropped.

Choose `LATERAL` when you need **multiple values computed together in one pass** (such as `items`, `subtotal`, `itemCount`) or when readability improves. Choose a scalar subquery when the logic is compact. For very large parent sets, compare execution plans to verify which scales better.

## 11. Aggregating multiple one-to-many branches: avoiding data multiplication

This is the most critical pitfall when building JSON with multiple nested arrays.

### 11.1. Joining both items and payments directly

Suppose you write:

~~~sql
SELECT
    o.order_id,
    oi.line_no,
    oi.quantity,
    pa.payment_id,
    pa.amount AS payment_amount
FROM orders AS o
LEFT JOIN order_items AS oi
  ON oi.order_id = o.order_id
LEFT JOIN payments AS pa
  ON pa.order_id = o.order_id
WHERE o.order_id = 1001
ORDER BY oi.line_no, pa.payment_id;
~~~

Order 1001 has 2 items and 2 payments. The JOIN result:

| order_id | line_no | quantity | payment_id | payment_amount |
| ---: | ---: | ---: | ---: | ---: |
| 1001 | 1 | 2 | 501 | 100 |
| 1001 | 1 | 2 | 502 | 30 |
| 1001 | 2 | 3 | 501 | 100 |
| 1001 | 2 | 3 | 502 | 30 |

There are **4 rows**, not 2. This is the `2 × 2` Cartesian product of two independent child branches.

### 11.2. What goes wrong if jsonb_agg runs directly on this JOIN?

If you compute both:

~~~sql
jsonb_agg(jsonb_build_object('lineNo', oi.line_no, ...))
~~~

and:

~~~sql
jsonb_agg(jsonb_build_object('paymentId', pa.payment_id, ...))
~~~

over the four-row JOIN result, the `items` array will contain **each line item twice**, and the `payments` array will repeat each payment twice.

Even more dangerously:

~~~sql
SUM(oi.quantity * oi.unit_price)
~~~

will produce `260` instead of `130` for order 1001, because every item is counted twice.

**This is not a JSON bug.** It is a failure to establish the right **relational aggregation level** before constructing JSON.

### 11.3. Do not use DISTINCT as a blanket cure for fan-out

`jsonb_agg(DISTINCT ...)` may deduplicate identical objects, but:

- It can delete **legitimate** rows that happen to share identical field values.
- It can break or complicate element ordering.
- It does not fix inflated `SUM` calculations running over a fanned-out JOIN.
- `DISTINCT` aggregates with `ORDER BY` have PostgreSQL syntax constraints.
- It adds sorting/hashing overhead while masking a broken query grain.

The right fix is **aggregating each one-to-many branch separately** so each produces at most one row per `order_id`, then joining those pre-aggregated results to the parent table.

### 11.4. Pre-aggregating items in a CTE

~~~sql
WITH item_totals AS (
    SELECT
        oi.order_id,
        jsonb_agg(
            jsonb_build_object(
                'lineNo', oi.line_no,
                'sku', p.sku,
                'quantity', oi.quantity,
                'unitPrice', oi.unit_price
            )
            ORDER BY oi.line_no
        ) AS items,
        SUM(oi.quantity * oi.unit_price) AS subtotal
    FROM order_items AS oi
    JOIN products AS p
      ON p.product_id = oi.product_id
    GROUP BY oi.order_id
)
SELECT *
FROM item_totals
ORDER BY order_id;
~~~

Each `order_id` has **at most one row** in `item_totals`. Order 1004 has no row because it has no items; that will be handled when LEFT JOINing from `orders`.

### 11.5. Pre-aggregating payments in a separate CTE

~~~sql
WITH payment_totals AS (
    SELECT
        pa.order_id,
        jsonb_agg(
            jsonb_build_object(
                'paymentId', pa.payment_id,
                'method', pa.payment_method,
                'amount', pa.amount,
                'status', pa.payment_status
            )
            ORDER BY pa.payment_id
        ) AS payments,
        COALESCE(
            SUM(pa.amount) FILTER (
                WHERE pa.payment_status = 'CAPTURED'
            ),
            0::NUMERIC
        ) AS captured_amount
    FROM payments AS pa
    GROUP BY pa.order_id
)
SELECT *
FROM payment_totals
ORDER BY order_id;
~~~

`payment_totals` also has at most one row per order.

### 11.6. Combining both pre-aggregated branches

~~~sql
WITH item_totals AS (
    SELECT
        oi.order_id,
        jsonb_agg(
            jsonb_build_object(
                'lineNo', oi.line_no,
                'sku', p.sku,
                'quantity', oi.quantity,
                'unitPrice', oi.unit_price
            )
            ORDER BY oi.line_no
        ) AS items,
        SUM(oi.quantity * oi.unit_price) AS subtotal
    FROM order_items AS oi
    JOIN products AS p
      ON p.product_id = oi.product_id
    GROUP BY oi.order_id
),
payment_totals AS (
    SELECT
        pa.order_id,
        jsonb_agg(
            jsonb_build_object(
                'paymentId', pa.payment_id,
                'method', pa.payment_method,
                'amount', pa.amount,
                'status', pa.payment_status
            )
            ORDER BY pa.payment_id
        ) AS payments,
        COALESCE(
            SUM(pa.amount) FILTER (
                WHERE pa.payment_status = 'CAPTURED'
            ),
            0::NUMERIC
        ) AS captured_amount
    FROM payments AS pa
    GROUP BY pa.order_id
)
SELECT
    o.order_id,
    jsonb_build_object(
        'orderId', o.order_id,
        'status', o.order_status,
        'items', COALESCE(
            it.items, '[]'::jsonb
        ),
        'subtotal', COALESCE(
            it.subtotal, 0::NUMERIC
        ),
        'payments', COALESCE(
            pt.payments, '[]'::jsonb
        ),
        'capturedAmount', COALESCE(
            pt.captured_amount, 0::NUMERIC
        )
    ) AS document
FROM orders AS o
LEFT JOIN item_totals AS it
  ON it.order_id = o.order_id
LEFT JOIN payment_totals AS pt
  ON pt.order_id = o.order_id
WHERE o.order_id IN (1001, 1004)
ORDER BY o.order_id;
~~~

Order 1001 has:

- `items`: exactly 2 elements.
- `payments`: exactly 2 elements.
- `subtotal`: 130.
- `capturedAmount`: 130.

Order 1004 has:

- `items=[]`.
- `payments=[]`.
- `subtotal=0`.
- `capturedAmount=0`.

The payment total here simply illustrates summing `CAPTURED` payments; do not equate it with invoice totals in all lifecycle states (refunds, fees, partial captures, and chargebacks need explicit modeling).

### 11.7. Aggregate first, join later principle

~~~text
order_items -- GROUP BY order_id --> item_totals
                                  (1 row per order_id)
                                           |
orders ------------------------------------+-- JOIN --> order JSON
                                           |
payments ---- GROUP BY order_id --> payment_totals
                                  (1 row per order_id)
~~~

When multiple parallel arrays are needed, isolate each aggregation at its **proper child grain**, then join via the parent key. This protects both **JSON accuracy** and **arithmetic totals**.

## 12. Building multi-level JSON: customer → orders → items

### 12.1. Target shape

Example for customer An:

~~~json
{
  "customerId": 1,
  "name": "An",
  "orders": [
    {
      "orderId": 1001,
      "status": "PAID",
      "items": [
        {"lineNo": 1, "sku": "NOTE-01", "quantity": 2},
        {"lineNo": 2, "sku": "PEN-02", "quantity": 3}
      ]
    },
    {
      "orderId": 1002,
      "status": "PENDING",
      "items": [
        {"lineNo": 1, "sku": "BAG-03", "quantity": 1}
      ]
    }
  ]
}
~~~

One customer has **multiple orders**, and each order has **multiple items**. To build the document at the right grain, work from the inside out:

1. Aggregate `order_items` into an array per `order_id`.
2. Build one JSON object per order containing its `items` array.
3. Aggregate order objects into an array per `customer_id`.
4. Build the customer object containing its `orders` array.

### 12.2. Multi-CTE PostgreSQL query

~~~sql
WITH item_arrays AS (
    SELECT
        oi.order_id,
        jsonb_agg(
            jsonb_build_object(
                'lineNo', oi.line_no,
                'sku', p.sku,
                'quantity', oi.quantity
            )
            ORDER BY oi.line_no
        ) AS items
    FROM order_items AS oi
    JOIN products AS p
      ON p.product_id = oi.product_id
    GROUP BY oi.order_id
),
order_objects AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.ordered_at,
        jsonb_build_object(
            'orderId', o.order_id,
            'status', o.order_status,
            'items', COALESCE(
                ia.items, '[]'::jsonb
            )
        ) AS order_document
    FROM orders AS o
    LEFT JOIN item_arrays AS ia
      ON ia.order_id = o.order_id
),
customer_order_arrays AS (
    SELECT
        oo.customer_id,
        jsonb_agg(
            oo.order_document
            ORDER BY oo.ordered_at, oo.order_id
        ) AS orders
    FROM order_objects AS oo
    GROUP BY oo.customer_id
)
SELECT
    c.customer_id,
    jsonb_build_object(
        'customerId', c.customer_id,
        'name', c.full_name,
        'orders', COALESCE(
            ca.orders, '[]'::jsonb
        )
    ) AS customer_document
FROM customers AS c
LEFT JOIN customer_order_arrays AS ca
  ON ca.customer_id = c.customer_id
ORDER BY c.customer_id;
~~~

The final output has **4 SQL rows**, each containing one customer document:

| customer_id | Objects in orders | Notes |
| ---: | ---: | --- |
| 1 | 2 | Orders 1001 and 1002 |
| 2 | 2 | Orders 1003 and 1005 |
| 3 | 1 | Order 1004 with `items=[]` |
| 4 | 0 | Customer Dũng with `orders=[]` |

### 12.3. Why does this avoid duplication?

In `item_arrays`, each order has **at most one row**; in `order_objects`, each order forms **one object**; in `customer_order_arrays`, each customer has **at most one row**. Every JOIN across levels operates on properly reduced cardinalities.

Writing a single flat query joining customers → orders → items → payments and applying `jsonb_agg` directly can easily duplicate orders or line items.

### 12.4. One giant output or multiple small documents?

The query above returns one document per customer. If you need a **single array containing all customers**, wrap it:

~~~sql
WITH customer_docs AS (
    -- Replace with the SELECT building one JSON document
    -- per customer as in the full query above.
    SELECT
        customer_id,
        jsonb_build_object(
            'customerId', customer_id,
            'name', full_name
        ) AS document
    FROM customers
)
SELECT COALESCE(
    jsonb_agg(
        document ORDER BY customer_id
    ),
    '[]'::jsonb
) AS customers
FROM customer_docs;
~~~

This snippet illustrates the **outermost aggregate structure** using a simplified customer document so it runs standalone on the sample data. To return the full tree with orders and items, place the full customer-document query inside `customer_docs`.

In production APIs, avoid returning **the entire database as one giant JSON document**. Loading thousands of customers along with all orders and items spikes memory, serialization CPU, and response size. Filter and paginate at the parent level.

## 13. jsonb_object_agg: aggregating rows into a dynamic-key object

### 13.1. Arrays vs. object maps

From order 1001's two lines:

| sku | quantity |
| --- | ---: |
| NOTE-01 | 2 |
| PEN-02 | 3 |

There are two representations.

**Array of objects:**

~~~json
[
  {"sku": "NOTE-01", "quantity": 2},
  {"sku": "PEN-02", "quantity": 3}
]
~~~

**Object map:**

~~~json
{
  "NOTE-01": 2,
  "PEN-02": 3
}
~~~

Arrays work well when preserving **order and individual lines**. Object maps fit **lookup by key**, provided every key in the output is semantically **unique**.

### 13.2. Building an object map from two columns

~~~sql
SELECT COALESCE(
    jsonb_object_agg(
        p.sku,
        oi.quantity
        ORDER BY oi.line_no
    ),
    '{}'::jsonb
) AS quantity_by_sku
FROM order_items AS oi
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE oi.order_id = 1001;
~~~

Result:

~~~json
{
  "NOTE-01": 2,
  "PEN-02": 3
}
~~~

`jsonb_object_agg(key, value)` takes **the key from one column** and **the value from another** for each row. Unlike `jsonb_build_object`, key names are data-driven rather than static literals.

### 13.3. When there are zero rows, the empty object is {}

~~~sql
SELECT COALESCE(
    jsonb_object_agg(p.sku, oi.quantity),
    '{}'::jsonb
) AS quantity_by_sku
FROM order_items AS oi
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE oi.order_id = 1004;
~~~

Result:

~~~json
{}
~~~

Match the fallback to the contract type:

- `'[]'::jsonb` for an **array**.
- `'{}'::jsonb` for an **object**.

Never return `[]` when clients expect a map object, nor `{}` when a field is declared as a list.

### 13.4. Object keys cannot be NULL

In PostgreSQL, `jsonb_object_agg` rejects a SQL NULL key. Failing example:

~~~sql
-- Error example: NULL key is invalid.
SELECT jsonb_object_agg(sku, qty)
FROM (
    VALUES
        (NULL::TEXT, 2),
        ('PEN-02'::TEXT, 3)
) AS x(sku, qty);
~~~

If the source has nullable keys, you must:

- Filter out rows with NULL keys intentionally;
- Normalize keys upstream;
- Or switch to an array of objects if the key is not truly unique/required.

Never silently convert NULL into `"null"` or `"unknown"` without a clear business policy.

### 13.5. Duplicate keys lose data

Suppose order 1001 had two lines sharing the same SKU:

~~~text
line 1: NOTE-01, qty=2
line 2: NOTE-01, qty=5
~~~

If aggregated directly with `jsonb_object_agg(sku, qty)`, a JSON object cannot reliably store **two separate entries with the same key** like an array can. In `jsonb`, only one value is retained per duplicate key; per-line data is lost.

If the business wants total quantity per SKU, **`GROUP BY` SKU first**:

~~~sql
WITH quantity_by_sku AS (
    SELECT
        oi.order_id,
        p.sku,
        SUM(oi.quantity) AS total_quantity
    FROM order_items AS oi
    JOIN products AS p
      ON p.product_id = oi.product_id
    WHERE oi.order_id = 1001
    GROUP BY oi.order_id, p.sku
)
SELECT COALESCE(
    jsonb_object_agg(
        sku, total_quantity
    ),
    '{}'::jsonb
) AS quantity_map
FROM quantity_by_sku;
~~~

This makes the **merge rule** explicit: each SKU becomes a unique key holding total quantity. If individual lines must remain distinct, use an array instead of a map.

### 13.6. A JSON object is not a table with a UNIQUE constraint

Although `jsonb` object keys are structurally unique upon serialization, that does not replace a `UNIQUE(sku)` constraint on the source table. Aggregating duplicate keys silently drops values without raising a business conflict.

Never use a JSON object as the primary store when you need row counts, change history, and relational constraints.

## 14. row_to_json, to_jsonb, and selecting which columns to expose

### 14.1. Converting an entire row to JSON

PostgreSQL:

~~~sql
SELECT to_jsonb(c) AS document
FROM customers AS c
WHERE c.customer_id = 1;
~~~

Result based on table column names:

~~~json
{
  "customer_id": 1,
  "full_name": "An",
  "city": "Hanoi"
}
~~~

`row_to_json(c)` returns `json`; `to_jsonb(c)` returns `jsonb`.

This is convenient for turning a relatively stable record into JSON, yet it **can accidentally leak extra columns** if sensitive or internal fields are added to the table later.

### 14.2. Select fields and aliases before converting

~~~sql
SELECT to_jsonb(x) AS customer_json
FROM (
    SELECT
        customer_id AS "customerId",
        full_name AS "name"
    FROM customers
    WHERE customer_id = 1
) AS x;
~~~

Result:

~~~json
{"customerId": 1, "name": "An"}
~~~

Double quotes in PostgreSQL preserve **identifier casing** on aliases. Writing unquoted `AS customerId` folds the SQL identifier to lowercase `customerid`, breaking the JSON contract.

Depending on preference, `jsonb_build_object` is even clearer:

~~~sql
SELECT jsonb_build_object(
    'customerId', c.customer_id,
    'name', c.full_name
)
FROM customers AS c
WHERE c.customer_id = 1;
~~~

### 14.3. Removing or adding properties on a jsonb object

PostgreSQL supports `jsonb` operators:

~~~sql
SELECT
    to_jsonb(c) - 'city' AS without_city
FROM customers AS c
WHERE c.customer_id = 1;
~~~

`- 'city'` removes the top-level `city` key. You can combine operations cleanly:

~~~sql
SELECT
    jsonb_build_object(
        'customerId', c.customer_id,
        'name', c.full_name
    )
    || jsonb_build_object(
        'hasOrders', EXISTS (
            SELECT 1
            FROM orders AS o
            WHERE o.customer_id = c.customer_id
        )
    ) AS document
FROM customers AS c;
~~~

The `||` operator merges `jsonb` objects at the top level per PostgreSQL rules; colliding keys overwrite earlier values. It is **not a general recursive deep-merge** across nested objects.

### 14.4. Field names are part of the API contract

When JSON is consumed by frontends or other services, keys like `orderId`, `orderedAt`, and `lineNo` must remain consistent. Never blindly run `to_jsonb(table_alias)` assuming snake_case column names satisfy every client.

A stable schema/API contract should define:

- Key casing;
- Required vs. optional fields;
- Data types: number, string, boolean, object, array, null;
- Array ordering;
- Timestamp formats and currency units;
- Policy for null vs. omitted keys;
- Pagination and versioning.

## 15. Conditional aggregation: FILTER and separate arrays by status

### 15.1. A customer with both PAID and PENDING orders

~~~sql
SELECT
    o.customer_id,
    COALESCE(
        jsonb_agg(
            o.order_id
            ORDER BY o.order_id
        ) FILTER (
            WHERE o.order_status = 'PAID'
        ),
        '[]'::jsonb
    ) AS paid_order_ids,
    COALESCE(
        jsonb_agg(
            o.order_id
            ORDER BY o.order_id
        ) FILTER (
            WHERE o.order_status = 'PENDING'
        ),
        '[]'::jsonb
    ) AS pending_order_ids
FROM orders AS o
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

Result:

| customer_id | paid_order_ids | pending_order_ids |
| ---: | --- | --- |
| 1 | `[1001]` | `[1002]` |
| 2 | `[1003,1005]` | `[]` |
| 3 | `[]` | `[]` |

Customer 3 only has a CANCELLED order, so both filtered arrays are empty.

### 15.2. Why is FILTER better than inserting null?

The pattern:

~~~sql
jsonb_agg(
    CASE
        WHEN order_status = 'PAID' THEN order_id
        ELSE NULL
    END
)
~~~

injects **JSON null** elements for non-PAID orders. For a customer with one PAID and one PENDING order, the result becomes `[1001, null]` instead of `[1001]`.

Use `FILTER (WHERE ...)` to exclude **input rows** from the aggregate rather than turning their values into NULL.

### 15.3. Retaining customers without orders

Start from `customers` and `LEFT JOIN`:

~~~sql
SELECT
    c.customer_id,
    COALESCE(
        jsonb_agg(
            jsonb_build_object(
                'orderId', o.order_id,
                'status', o.order_status
            )
            ORDER BY o.order_id
        ) FILTER (
            WHERE o.order_id IS NOT NULL
        ),
        '[]'::jsonb
    ) AS orders
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Customer Dũng (4) gets `orders=[]`. Do not put `WHERE o.order_status='PAID'` at the end of the query if you still want customers without orders: a `WHERE` filter on the right table drops null-extended rows and turns the `LEFT JOIN` effectively into an `INNER JOIN` for those rows.

To filter for PAID orders while retaining all customers:

~~~sql
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.order_status = 'PAID'
~~~

combined with `FILTER (WHERE o.order_id IS NOT NULL)` inside the aggregate.

## 16. Querying built JSON data

Although this lesson focuses on **building JSON**, reading it back clarifies output types and structures.

### 16.1. The -> and ->> operators

PostgreSQL:

~~~sql
WITH doc AS (
    SELECT jsonb_build_object(
        'orderId', 1001,
        'customer', jsonb_build_object(
            'name', 'An'
        ),
        'items', jsonb_build_array(
            jsonb_build_object(
                'sku', 'NOTE-01',
                'quantity', 2
            )
        )
    ) AS payload
)
SELECT
    payload -> 'customer' AS customer_object,
    payload -> 'items' AS items_array,
    payload #>> '{customer,name}' AS customer_name_text,
    payload ->> 'orderId' AS order_id_text
FROM doc;
~~~

- `->` returns a JSON/JSONB value at the key or index.
- `->>` returns content as **TEXT**.
- `#>>` reads a multi-level path and returns TEXT.

For example, `payload ->> 'orderId'` returns the string `'1001'`, not SQL INTEGER. To compare numerically, cast safely when data is valid:

~~~sql
(payload ->> 'orderId')::INTEGER
~~~

### 16.2. Expanding an array with jsonb_array_elements

~~~sql
WITH doc AS (
    SELECT jsonb_build_object(
        'items',
        jsonb_build_array(
            jsonb_build_object('sku', 'NOTE-01', 'quantity', 2),
            jsonb_build_object('sku', 'PEN-02', 'quantity', 3)
        )
    ) AS payload
)
SELECT
    item ->> 'sku' AS sku,
    (item ->> 'quantity')::INTEGER AS quantity
FROM doc
CROSS JOIN LATERAL jsonb_array_elements(
    payload -> 'items'
) AS x(item);
~~~

Returns two rows: NOTE-01/2 and PEN-02/3. `jsonb_array_elements` turns a JSONB array into a **rowset** so SQL can process it relationally.

Never call `jsonb_array_elements` blindly on a scalar or JSON object; check the value type per contract. Validate input if a field might not be an array.

### 16.3. JSON null and missing keys

~~~sql
SELECT
    '{"city":null}'::jsonb ? 'city' AS has_city_key,
    '{}'::jsonb ? 'city' AS missing_city_key,
    '{"city":null}'::jsonb -> 'city' AS json_null_value,
    '{}'::jsonb -> 'city' AS absent_value;
~~~

- `? 'city'` checks **key existence** on a top-level object.
- `{"city":null}` has the `city` key, whereas `{}` does not.
- `-> 'city'` on a missing key returns **SQL NULL**; on a key holding JSON null it returns a **JSONB null value**.
- When printed in clients, both nulls can look identical; inspect types rather than relying on display text alone.

### 16.4. Do not treat JSON as the sole query source when normalized tables exist

If you need "all orders containing product NOTE-01" and already have `order_items`/`products`, a relational JOIN query is far cleaner:

~~~sql
SELECT DISTINCT oi.order_id
FROM order_items AS oi
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE p.sku = 'NOTE-01';
~~~

Never build JSON only to unnest it again with `jsonb_array_elements` just to query an existing relational association.

## 17. Performance, indexing, and pagination

### 17.1. JSON aggregation can consume significant memory

A single `jsonb_agg` can construct **a massive value**. Packing 1 million line items into one array and returning it over an API means:

- The database must allocate and build the JSON value;
- The client must receive, parse, and hold it in memory;
- The network transfers a huge payload;
- Sorting cost rises when `ORDER BY` is inside the aggregate;
- Memory limits, value size limits, or request timeouts can be hit.

**Never turn "it can be built as one JSON" into a requirement to dump everything in a single response.** Filter, paginate, and scope queries appropriately.

### 17.2. Paginate at the parent level before aggregating

If an API fetches a page of 20 orders, select the order list first:

~~~sql
WITH page_orders AS (
    SELECT
        order_id,
        customer_id,
        ordered_at,
        order_status
    FROM orders
    WHERE customer_id = 1
    ORDER BY ordered_at, order_id
    LIMIT 20
)
SELECT
    o.order_id,
    jsonb_build_object(
        'orderId', o.order_id,
        'items', COALESCE(
            (
                SELECT jsonb_agg(
                    jsonb_build_object(
                        'lineNo', oi.line_no,
                        'quantity', oi.quantity
                    )
                    ORDER BY oi.line_no
                )
                FROM order_items AS oi
                WHERE oi.order_id = o.order_id
            ),
            '[]'::jsonb
        )
    ) AS document
FROM page_orders AS o
ORDER BY o.ordered_at, o.order_id;
~~~

This limits **parent rows** before building child arrays. Applying `LIMIT` after joining `order_items` can slice an order in half, yielding incomplete `items` or fewer orders per page than expected.

This example illustrates `LIMIT` only; real systems need offset or keyset pagination with deterministic sort keys to prevent skipped or duplicated rows when data changes between pages.

### 17.3. Indexes for foreign keys and row ordering

Candidate PostgreSQL indexes:

~~~sql
CREATE INDEX idx_orders_customer_time
ON orders (customer_id, ordered_at, order_id);

CREATE INDEX idx_order_items_order_line
ON order_items (order_id, line_no);

CREATE INDEX idx_payments_order_id
ON payments (order_id, payment_id);
~~~

In our sample schema, `order_items` already has `PRIMARY KEY(order_id, line_no)`, so `idx_order_items_order_line` **would be redundant** and should not be added blindly just because it appears in an example. Always inspect existing indexes, read/write workloads, row counts, and query plans before creating indexes.

Indexes help fetch items/payments by `order_id` in order, yet no index makes serializing one million elements free.

### 17.4. CTE, LATERAL, or grouped JOIN?

No single pattern is always fastest:

- `LATERAL` and correlated subqueries cleanly express one child array per parent; with many parents, the optimizer and indexes determine cost.
- Pre-aggregated CTEs fit best when summarizing sets before joining multiple child branches.
- `JOIN + GROUP BY` is compact for a single one-to-many branch, though you must avoid fan-out with multiple branches.
- Building JSON inside the database reduces assembly code in the application, while increasing database CPU usage.

Measure with `EXPLAIN (ANALYZE, BUFFERS)` in PostgreSQL on test data. Evaluate both **database execution time and payload size**. Never guess based on SQL line count or assume DB-side JSON assembly is always faster than assembling in Java.

### 17.5. When to use GIN indexes on JSONB?

If the database also **stores JSONB documents in a column** and frequently queries containment/paths, a GIN index can help:

~~~sql
-- Separate illustrative table, not part of the orders schema above:
CREATE TABLE incoming_documents (
    document_id BIGINT PRIMARY KEY,
    payload JSONB NOT NULL
);

CREATE INDEX idx_incoming_payload_gin
ON incoming_documents
USING GIN (payload);
~~~

This indexes **stored JSONB data for querying**; it does not speed up `jsonb_agg` building JSON out of `order_items`. Distinguish building JSON for API responses from storing JSON as a queryable data source.

## 18. Correctness, security, and output contracts

### 18.1. JSON builders do not replace constraints

`jsonb_build_object` can produce:

~~~json
{"quantity": -5}
~~~

which is syntactically valid JSON yet violates business logic. Relational tables must still enforce `CHECK (quantity > 0)`, FKs, primary keys, uniqueness, and transactions.

Valid JSON syntax does not make the underlying data valid.

### 18.2. Do not blindly serialize sensitive columns

If `customers` contains email, phone number, auth credentials, or internal fields, `to_jsonb(c)` can expose fields that should never leave the server.

Prefer an **explicit allowlist of keys**:

~~~sql
jsonb_build_object(
    'customerId', c.customer_id,
    'name', c.full_name
)
~~~

Never use `SELECT *` or serialize entire rows just to save typing, unless the contract explicitly permits exposing every column.

### 18.3. Safe JSON differs from safe SQL

Safe JSON construction:

~~~sql
jsonb_build_object('name', c.full_name)
~~~

still leaves SQL injection risks if the client constructs the query via concatenation:

~~~text
SELECT ... WHERE customer_id = <directly concatenated user input>
~~~

Always bind parameters using `PreparedStatement` or the driver equivalent. Dynamic table/column names or `ORDER BY` clauses must be allowlisted since they cannot be bound as values.

### 18.4. Empty objects and nulls must be consistent

An API might choose:

~~~json
{
  "orders": [],
  "address": null,
  "metadata": {}
}
~~~

- `orders=[]`: zero order records.
- `address=null`: known property with no value.
- `metadata={}`: currently empty map object.

Never replace all three with empty strings `""` or `"null"`. Clients rely on JSON types for rendering and validation.

### 18.5. Timestamps and timezones

PostgreSQL `TIMESTAMPTZ` represents an instant in time; when converted to JSON, formatting/offsets depend on conversion rules and session timezone. If an API specifies UTC ISO 8601 timestamps or explicit offsets, format them consistently.

Example formatting UTC to an application-defined format:

~~~sql
SELECT
    jsonb_build_object(
        'orderId', order_id,
        'orderedAtUtc',
        to_char(
            ordered_at AT TIME ZONE 'UTC',
            'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
        )
    ) AS document
FROM orders
WHERE order_id = 1001;
~~~

`to_char` returns TEXT, making the field a JSON string. Appending `Z` is valid here because the value was converted to UTC first. If nanosecond precision, original offsets, or another standard is required, tailor the format explicitly; do not claim this exact expression is mandatory for every API.

### 18.6. Determinism and output testing

To compare JSON reliably across test runs, ensure:

- Every array has a deterministic `ORDER BY`;
- Assertions do not depend on object key order;
- Numeric and datetime types are consistent;
- Clear rules for NULL/missing/empty;
- One parent row → one object;
- No fan-out and no lost parent rows on LEFT JOIN;
- Duplicate-key policy for object maps.

When asserting JSON documents in tests, compare **parsed structure and values** rather than raw text strings that vary in key order or whitespace. With PostgreSQL `jsonb`, structural equality is cleaner than comparing formatted text when a specific byte sequence is not required.

## 19. Comparison across SQL DBMSs

The idea "row → object, row group → array" exists across major DBMSs, though syntax and return types are not identical.

### 19.1. PostgreSQL

Common functions:

| Task | PostgreSQL |
| --- | --- |
| Object from key/value pairs | `json_build_object`, `jsonb_build_object` |
| Array from fixed values | `json_build_array`, `jsonb_build_array` |
| Array from multiple rows | `json_agg`, `jsonb_agg` |
| Object map from multiple rows | `json_object_agg`, `jsonb_object_agg` |
| Row/composite → JSON | `row_to_json`, `to_jsonb` |
| Strip null properties | `json_strip_nulls`, `jsonb_strip_nulls` |
| Expand array into rows | `jsonb_array_elements` |
| Read key/path | `->`, `->>`, `#>`, `#>>` |
| Filter aggregate input rows | `FILTER (WHERE ...)` |
| Array element order | `ORDER BY` inside `jsonb_agg(...)` |

Short example:

~~~sql
SELECT COALESCE(
    jsonb_agg(
        jsonb_build_object(
            'orderId', order_id,
            'status', order_status
        )
        ORDER BY order_id
    ),
    '[]'::jsonb
)
FROM orders
WHERE customer_id = 1;
~~~

### 19.2. MySQL

MySQL provides functions such as:

- `JSON_OBJECT(key, value, ...)`.
- `JSON_ARRAY(value, ...)`.
- `JSON_ARRAYAGG(expression)`.
- `JSON_OBJECTAGG(key, value)`.

MySQL example for one order:

~~~sql
SELECT JSON_OBJECT(
    'orderId', o.order_id,
    'status', o.order_status,
    'items', COALESCE(
        (
            SELECT JSON_ARRAYAGG(
                JSON_OBJECT(
                    'lineNo', oi.line_no,
                    'quantity', oi.quantity
                )
            )
            FROM order_items AS oi
            WHERE oi.order_id = o.order_id
        ),
        JSON_ARRAY()
    )
) AS document
FROM orders AS o
WHERE o.order_id = 1001;
~~~

Notes:

- MySQL `JSON_ARRAYAGG` does not provide the same built-in ordering guarantee as PostgreSQL's `ORDER BY` inside `jsonb_agg`. Depending on MySQL version, `JSON_ARRAYAGG` element order may be undefined; never assume a source `SELECT` order suffices. If strict ordering is required, use version-supported mechanisms or sort by `lineNo` in the application layer.
- In MySQL, do not copy PostgreSQL's `FILTER (WHERE ...)` onto JSON aggregates where syntax is unsupported.
- Use a subquery reading real `order_items`, rather than a `LEFT JOIN` creating an all-NULL object when no items exist.
- Verify JSON null, duplicate-key, and numeric behavior against MySQL rather than assuming PostgreSQL `jsonb` semantics.

### 19.3. SQL Server: FOR JSON PATH

SQL Server commonly builds JSON using `FOR JSON PATH`:

~~~sql
-- SQL Server, assuming dbo.orders and dbo.order_items tables.
SELECT
    o.order_id AS [orderId],
    o.order_status AS [status],
    JSON_QUERY(
        (
            SELECT
                oi.line_no AS [lineNo],
                oi.quantity AS [quantity],
                oi.unit_price AS [unitPrice]
            FROM dbo.order_items AS oi
            WHERE oi.order_id = o.order_id
            ORDER BY oi.line_no
            FOR JSON PATH
        )
    ) AS [items]
FROM dbo.orders AS o
WHERE o.order_id = 1001
FOR JSON PATH, WITHOUT_ARRAY_WRAPPER;
~~~

Meaning:

- `FOR JSON PATH` generates JSON from a rowset.
- Aliases like `[orderId]` and `[unitPrice]` name output fields.
- The `FOR JSON PATH` subquery builds the order's `items` array.
- `JSON_QUERY` marks the subquery result as a valid JSON fragment so it is not serialized as an **escaped JSON string** in the outer output.
- `WITHOUT_ARRAY_WRAPPER` is only valid when the outer query genuinely returns **one single object**; if multiple rows return, the output may no longer be valid single-document JSON as expected.

SQL Server omits keys with SQL NULL values by default and provides `INCLUDE_NULL_VALUES` to emit null keys. Do not assume it matches PostgreSQL `jsonb_build_object`, which includes null-valued keys unless explicitly stripped.

### 19.4. SQLite: JSON1

Modern SQLite supports JSON functions including:

- `json_object(key, value, ...)`;
- `json_array(value, ...)`;
- `json_group_array(value)`;
- `json_group_object(key, value)`;
- `json_extract` and JSON reading functions.

SQLite example for one order:

~~~sql
SELECT json_object(
    'orderId', o.order_id,
    'status', o.order_status,
    'items', json(
        COALESCE(
            (
                SELECT json_group_array(
                    json_object(
                        'lineNo', oi.line_no,
                        'quantity', oi.quantity
                    )
                )
                FROM order_items AS oi
                WHERE oi.order_id = o.order_id
            ),
            '[]'
        )
    )
) AS document
FROM orders AS o
WHERE o.order_id = 1001;
~~~

In SQLite, JSON can be stored as text or in newer versions using SQLite's own JSONB binary variant; **never confuse SQLite JSONB with PostgreSQL `jsonb`**.

Important detail: passing a **JSON-shaped TEXT string** directly to `json_object` as a plain value can turn it into an escaped JSON string instead of a nested object/array. Wrap with `json(...)` or JSON builder functions when the text should be embedded as structured JSON.

Feature availability, aggregate ordering, null handling, and optimization depend on SQLite version. When ordered arrays are required, check aggregate `ORDER BY` syntax in your version or use safe alternatives; do not use PostgreSQL `FILTER ... ORDER BY` unverified.

### 19.5. Oracle Database: SQL/JSON functions

Oracle provides SQL/JSON functions such as:

~~~sql
-- Oracle: example on orders table.
SELECT JSON_OBJECT(
    'orderId' VALUE o.order_id,
    'status' VALUE o.order_status
    RETURNING CLOB
) AS document
FROM orders o
WHERE o.order_id = 1001;
~~~

Building an array from multiple rows:

~~~sql
SELECT JSON_ARRAYAGG(
    JSON_OBJECT(
        'lineNo' VALUE oi.line_no,
        'quantity' VALUE oi.quantity
    )
    ORDER BY oi.line_no
    RETURNING CLOB
) AS items
FROM order_items oi
WHERE oi.order_id = 1001;
~~~

Some Oracle releases support `RETURNING JSON` or other return types; `RETURNING CLOB` is frequently used to avoid default string size limits across contexts/versions. Verify return types and `FORMAT JSON`, `NULL ON NULL`/`ABSENT ON NULL` options per release.

Never use PostgreSQL's `jsonb_build_object` or `'[]'::jsonb` syntax in Oracle.

### 19.6. Standard SQL/JSON and compatibility

Modern SQL defines `JSON_OBJECT`, `JSON_ARRAY`, `JSON_ARRAYAGG`, and `JSON_OBJECTAGG` under SQL/JSON, yet:

- Function names, key/value syntax, and `RETURNING` clauses differ.
- NULL/missing options vary across engines.
- Array ordering guarantees differ.
- Return types vary among `JSON`, `JSONB`, `VARCHAR`, `CLOB`, `NVARCHAR`, or engine-specific types.
- Empty-set aggregate behavior must be verified.
- Newer releases of the same DBMS may add standard SQL/JSON syntax.

Do not simply rename `jsonb_agg` to `JSON_ARRAYAGG` while ignoring ordering, return types, empty arrays, and duplicate-key differences.

## 20. Common mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Concatenating `'{"name":"' || name || '"}'` | Escaping breaks on special chars | Use a JSON builder |
| Converting numbers to TEXT before building JSON | JSON numbers turn into strings | Keep numeric types or choose contract deliberately |
| Assuming SQL NULL and JSON null are identical | Bugs checking missing keys | Distinguish key presence, JSON null, and SQL NULL |
| Equating missing keys with null keys | Clients mishandle optional fields | Define null/missing policy |
| Using `jsonb_agg` without `ORDER BY` | Array order shifts across runs | Put `ORDER BY` inside the aggregate |
| Treating object key order as a contract | JSONB can reorder keys | Never rely on key order |
| Using `COALESCE` on `LEFT JOIN` without `FILTER` | Emits `[{"id":null}]` | `FILTER` on a `NOT NULL` child key |
| Calling `jsonb_agg` on empty set expecting `[]` | Returns SQL NULL | `COALESCE(..., '[]'::jsonb)` |
| Returning `'[]'` as a plain string | Client receives string, not array | Use `jsonb` type or JSON builder |
| Joining `items` and `payments` before aggregating | 2×2 fan-out duplicates arrays and SUMs | Aggregate each branch separately |
| Using `DISTINCT` to hide fan-out | Can drop valid lines and leave SUMs wrong | Fix cardinality and grouping grain |
| `GROUP BY` at the wrong child level | Multiple documents per order or missing rows | One object per parent key |
| Losing customers without orders | Query starts from child table or bad `WHERE` | Start from parent table with `LEFT JOIN` |
| Filtering child table in `WHERE` after `LEFT JOIN` | Drops parents without children | Put filter in `ON` or `FILTER` |
| Using `object_agg` with duplicate keys | Silently loses per-row data | `GROUP BY` key first or use an array |
| Using `object_agg` with NULL keys | Runtime errors or bad output | Filter or normalize keys |
| Using `products.list_price` for historical orders | Wrong subtotals on old orders | Use snapshot `order_items.unit_price` |
| Serializing whole tables with `to_jsonb(table)` | Exposes sensitive columns or breaks API | Allowlist fields explicitly |
| Paginating after joining child rows | Slices an order mid-way | Paginate parent rows first |
| Building one massive array for all rows | Heavy CPU/memory/network load | Paginate, batch, and scope properly |
| Expecting JSONB GIN index to speed up `jsonb_agg` | Wrong index purpose | Index JOIN/filter keys on source tables |
| Using PostgreSQL syntax on MySQL/SQLite | Syntax errors, wrong order/null behavior | Write per target dialect |
| Forgetting SQL Server `JSON_QUERY` on fragments | Nested JSON escaped as string | Wrap with `JSON_QUERY` properly |
| Treating JSON builders as business validation | Valid JSON carrying invalid data | Keep constraints and transactions |
| Comparing JSON strings in structure tests | Breaks when key order differs | Compare parsed structure/values |
| Returning unnormalized timestamps | Clients cannot determine timezone | Define explicit time/format contract |

## 21. Practice exercises with solutions

Exercises use the PostgreSQL `customers`, `products`, `orders`, `order_items`, and `payments` schema from section 3. The `SELECT` queries do not modify data. For exercises creating tables or inserting extra rows to test fan-out, use a transaction with `ROLLBACK` or a dedicated practice environment.

### Exercise 1 — Build an order object

Create an object with `orderId` and `status` for order 1001.

**Answer:**

~~~sql
SELECT jsonb_build_object(
    'orderId', order_id,
    'status', order_status
) AS document
FROM orders
WHERE order_id = 1001;
~~~

Result:

~~~json
{"orderId": 1001, "status": "PAID"}
~~~

### Exercise 2 — Build a nested customer object inside an order

Return `orderId` and a `customer` object with `customerId` and `name`.

**Answer:**

~~~sql
SELECT jsonb_build_object(
    'orderId', o.order_id,
    'customer', jsonb_build_object(
        'customerId', c.customer_id,
        'name', c.full_name
    )
) AS document
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.order_id = 1001;
~~~

### Exercise 3 — Specify numeric types

In `jsonb_build_object('quantity', oi.quantity)`, does `quantity` become a JSON number or string?

**Answer:** since `oi.quantity` is a SQL `INTEGER`, the JSON builder emits a **JSON number**. If cast to `TEXT` beforehand, it becomes a JSON string. Match the API contract.

### Exercise 4 — Distinguish missing keys from null

Are these two documents:

~~~json
{"city": null}
~~~

and:

~~~json
{}
~~~

identical?

**Answer:** no. The first has the `city` key with a JSON null value; the second lacks the key. You can use `? 'city'` in PostgreSQL to check key existence.

### Exercise 5 — Strip null city

Fetch customer Dũng (4) and build an object omitting `city` when NULL.

**Answer:**

~~~sql
SELECT jsonb_strip_nulls(
    jsonb_build_object(
        'customerId', customer_id,
        'name', full_name,
        'city', city
    )
)
FROM customers
WHERE customer_id = 4;
~~~

Result contains `customerId` and `name` without `city`.

### Exercise 6 — Build a fixed array

Create `["NEW","PENDING","PAID"]` in PostgreSQL.

**Answer:**

~~~sql
SELECT jsonb_build_array(
    'NEW', 'PENDING', 'PAID'
);
~~~

### Exercise 7 — Build a SKU array for order 1001

**Answer:**

~~~sql
SELECT jsonb_agg(
    p.sku ORDER BY oi.line_no
) AS skus
FROM order_items AS oi
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE oi.order_id = 1001;
~~~

Result: `["NOTE-01","PEN-02"]`.

### Exercise 8 — Why must ORDER BY be inside jsonb_agg?

A report builds an array of line items ordered by `line_no`. Can you place `ORDER BY` only on the outer `SELECT`?

**Answer:** `ORDER BY` on the outer `SELECT` sorts **output rows**, not elements inside the array. You need:

~~~sql
jsonb_agg(
    jsonb_build_object('lineNo', oi.line_no)
    ORDER BY oi.line_no
)
~~~

### Exercise 9 — Build an array of objects

Build the line-items array for order 1003 with `lineNo`, `quantity`, and `unitPrice`.

**Answer:**

~~~sql
SELECT jsonb_agg(
    jsonb_build_object(
        'lineNo', line_no,
        'quantity', quantity,
        'unitPrice', unit_price
    )
    ORDER BY line_no
) AS items
FROM order_items
WHERE order_id = 1003;
~~~

Result has two elements with quantities 4 and 1 and prices 10 and 180.

### Exercise 10 — What array results from zero rows?

Order 1004 has no `order_items`. What does `jsonb_agg(...)` return, and how do you return `[]`?

**Answer:** aggregating over zero rows returns **SQL NULL**. Use `COALESCE(..., '[]'::jsonb)`.

~~~sql
SELECT COALESCE(
    jsonb_agg(line_no ORDER BY line_no),
    '[]'::jsonb
)
FROM order_items
WHERE order_id = 1004;
~~~

### Exercise 11 — LEFT JOIN creating a phantom element

Why can `LEFT JOIN order_items` followed by `jsonb_agg(jsonb_build_object('lineNo', oi.line_no))` produce `[{"lineNo":null}]` for order 1004?

**Answer:** `LEFT JOIN` creates a null-extended row to retain the parent. The object builder still constructs an object from that row. Use `FILTER (WHERE oi.order_id IS NOT NULL)` and `COALESCE` to an empty array.

### Exercise 12 — One array per customer

Write a query retaining customer Dũng who has no orders.

**Answer:**

~~~sql
SELECT
    c.customer_id,
    COALESCE(
        jsonb_agg(
            o.order_id ORDER BY o.order_id
        ) FILTER (
            WHERE o.order_id IS NOT NULL
        ),
        '[]'::jsonb
    ) AS order_ids
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Customer 4 gets `[]`.

### Exercise 13 — Calculating subtotal accurately

Order 1003 has 4 pens at 10 and 1 bag at 180. What is the subtotal, and which SQL is correct?

**Answer:** `4×10 + 1×180 = 220`.

~~~sql
SELECT SUM(quantity * unit_price) AS subtotal
FROM order_items
WHERE order_id = 1003;
~~~

Do not use current `products.list_price` when preserving historical transaction amounts.

### Exercise 14 — Using one JOIN for one child array

Build order 1004's object with `items=[]` and `subtotal=0`.

**Answer:**

~~~sql
SELECT jsonb_build_object(
    'orderId', o.order_id,
    'items', COALESCE(
        jsonb_agg(
            jsonb_build_object(
                'lineNo', oi.line_no,
                'quantity', oi.quantity
            )
            ORDER BY oi.line_no
        ) FILTER (
            WHERE oi.order_id IS NOT NULL
        ),
        '[]'::jsonb
    ),
    'subtotal', COALESCE(
        SUM(oi.quantity * oi.unit_price),
        0::NUMERIC
    )
)
FROM orders AS o
LEFT JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.order_id = 1004
GROUP BY o.order_id;
~~~

### Exercise 15 — Detecting fan-out

Order 1001 has 2 line items and 2 payments. How many rows does joining both child tables directly return? What would `SUM` of line amounts yield?

**Answer:** `2 × 2 = 4` rows. `SUM(quantity * unit_price)` over this JOIN becomes **260** instead of 130 because each item appears twice.

### Exercise 16 — Fixing fan-out

State the solution when JSON needs both `items` and `payments`.

**Answer:** aggregate `order_items` to one row per `order_id` in a separate CTE or `LATERAL`, aggregate `payments` in another branch, then `LEFT JOIN` both results to `orders`. Never aggregate both arrays directly over a combined many-to-many JOIN of both branches.

### Exercise 17 — Object map by SKU

Build `{"NOTE-01":2,"PEN-02":3}` for order 1001.

**Answer:**

~~~sql
SELECT jsonb_object_agg(
    p.sku, oi.quantity
) AS quantity_map
FROM order_items AS oi
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE oi.order_id = 1001;
~~~

Do not depend on key ordering when serializing objects.

### Exercise 18 — Duplicate keys in object_agg

If two rows share the same SKU, will calling `jsonb_object_agg(sku, qty)` directly preserve both rows?

**Answer:** no. A JSONB object cannot hold two distinct members with the same key; one row's value gets overwritten. If you want total quantity, `GROUP BY sku` and `SUM(qty)` first; if individual rows must remain distinct, use an array of objects.

### Exercise 19 — Building {} from an empty set

A `jsonb_object_agg` query matches zero rows and the API expects an empty map object. Write the fallback.

**Answer:**

~~~sql
COALESCE(
    jsonb_object_agg(sku, quantity),
    '{}'::jsonb
)
~~~

Illustrative expression inside a query with `sku` and `quantity` columns. `'{}'::jsonb` is an empty object, not an empty array.

### Exercise 20 — Keeping only PAID orders without dropping customers

You want all customers, each with a `paidOrderIds` array (customers with no PAID orders still get `[]`). How do you prevent turning the `LEFT JOIN` into an `INNER JOIN`?

**Answer:**

~~~sql
SELECT
    c.customer_id,
    COALESCE(
        jsonb_agg(
            o.order_id ORDER BY o.order_id
        ) FILTER (
            WHERE o.order_id IS NOT NULL
        ),
        '[]'::jsonb
    ) AS paid_order_ids
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.order_status = 'PAID'
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Put the status filter in `ON` and filter null-extended rows inside the aggregate.

### Exercise 21 — to_jsonb and column names

Will `to_jsonb(c)` on the `customers` table emit key `customer_id` or `customerId`?

**Answer:** it uses the source column name, `customer_id`. To emit `customerId`, use `jsonb_build_object` or a subquery with quoted alias `AS "customerId"` before `to_jsonb`.

### Exercise 22 — JSON_QUERY in SQL Server

In SQL Server `FOR JSON PATH`, why might `JSON_QUERY(subquery_for_json)` be needed for a nested `items` array?

**Answer:** so the engine treats the content as a **JSON fragment** rather than double-escaping it as a JSON string literal. Exact usage depends on SQL Server context and version.

### Exercise 23 — MySQL JSON_ARRAYAGG ordering

Can you copy PostgreSQL's `jsonb_agg(... ORDER BY line_no)` verbatim to MySQL `JSON_ARRAYAGG` and assume ordering is guaranteed?

**Answer:** no. Verify syntax and ordering guarantees for your exact MySQL version; if strict order is required, use a supported strategy or sort elements by `lineNo` in the application.

### Exercise 24 — Multi-level JSON pagination

An API requests the first 20 orders, each with all its line items. Should `LIMIT 20` be applied after joining items or before?

**Answer:** select the **20 parent orders** first using a CTE/subquery with deterministic `ORDER BY`, then construct `items` arrays for those orders. Applying `LIMIT` after joining can split an order in half and return the wrong number of orders per page.

### Exercise 25 — Designing standard output

An API wants one document per order with `orderId`, `status`, `items`, `payments`, and `subtotal`—with no duplication, empty arrays when children are absent, and items ordered by `line_no`. Outline the steps.

**Suggested answer:**

1. Query the target `orders` set (apply parent-level filtering/pagination).
2. `order_items + products` branch: `GROUP BY order_id`, `jsonb_agg(object ORDER BY line_no)`, `SUM(quantity*unit_price)`.
3. `payments` branch: `GROUP BY order_id`, `jsonb_agg(object ORDER BY payment_id)`.
4. `LEFT JOIN` both aggregated results onto `orders` by `order_id`.
5. Use `COALESCE(items,'[]'::jsonb)`, `COALESCE(payments,'[]'::jsonb)`, and `COALESCE(subtotal,0)`.
6. Use `jsonb_build_object` to construct the final object; never concatenate strings manually.
7. Test 0-item rows, multi-item rows, multi-payment rows, and NULL fields.
8. Enforce relational constraints, access permissions, and explicit JSON contracts.

## 22. Implementation checklist

Before returning JSON aggregated from relational data, verify:

1. **Output unit:** Does each object represent a customer, order, or product row?
2. **Relationship cardinality:** Are child relations 0:1, 1:N, or N:M?
3. **Aggregation level:** Does each `GROUP BY` match the exact parent key?
4. **Multiple child branches:** Are branches pre-aggregated to prevent `N × M` multiplication?
5. **Array ordering:** Is there a deterministic `ORDER BY` inside the aggregate?
6. **Empty arrays:** Does the output emit `[]` when no child rows exist?
7. **LEFT JOIN:** Are null-extended rows excluded before `jsonb_agg` using `FILTER`?
8. **Data types:** Do numbers, booleans, timestamps, and strings match the JSON contract?
9. **NULL/missing:** Is there a clear policy for omitted fields, JSON null, and empty arrays?
10. **Object maps:** Are keys non-NULL and unique, or governed by explicit merge rules?
11. **Calculated values:** Is `SUM` running on an un-fanned-out grain?
12. **Historical values:** Are you using line-item snapshot `unit_price` rather than current catalog price?
13. **Pagination:** Is the parent list paginated before child aggregation?
14. **Payload size:** Are excessively large documents avoided?
15. **Indexes:** Are JOIN keys, filters, and sort columns properly indexed?
16. **Security:** Are fields allowlisted and source-data privileges restricted?
17. **SQL safety:** Are dynamic inputs parameterized and dynamic keys/columns allowlisted?
18. **Dialect:** Does syntax match the exact MySQL, SQL Server, SQLite, or Oracle version?
19. **Testing:** Are 0/1/N child rows, NULLs, ordering, and Unicode tested?
20. **API contract:** Are key names, field types, empty arrays, schema versions, and datetime formats documented?

## 23. Summary

**Building JSON objects, arrays, and aggregating relational data** reshapes structured rows into nested documents:

- `jsonb_build_object`: builds **one object** from key–value pairs.
- `jsonb_build_array`: builds **one array** from known expressions.
- `jsonb_agg`: aggregates **multiple rows** into an array; place `ORDER BY` inside the aggregate to guarantee element order.
- `jsonb_object_agg`: aggregates key–value pairs into an **object map**, requiring explicit handling for NULL or duplicate keys.
- `COALESCE(...,'[]'::jsonb)` or `'{}'::jsonb`: ensures proper empty JSON types when zero rows match.
- `FILTER`: removes LEFT JOIN null-extended rows before building a JSON array.
- CTEs/`LATERAL`/subqueries: aggregate **each child relation at its proper grain**, then join into multi-level parent objects.

The easiest mistake is not JSON syntax—it is **post-JOIN cardinality**. An order with two line items and two payments yields four rows if both child branches are joined before aggregating, multiplying both arrays and `SUM` totals. Always **aggregate items separately, aggregate payments separately, and then join back to orders**.

Different DBMSs share the goal with different syntax: PostgreSQL uses `jsonb_*`, MySQL uses `JSON_OBJECT`/`JSON_ARRAYAGG`, SQL Server uses `FOR JSON PATH`, SQLite uses `json_object`/`json_group_array`, and Oracle uses SQL/JSON functions. Always verify engine-specific rules for **array ordering, nulls, empty results, and nested JSON fragments**.

**Core principle:** *one parent entity builds one object; child entities build one ordered array; parallel child branches are aggregated separately before joining; and empty results preserve the declared JSON type.*

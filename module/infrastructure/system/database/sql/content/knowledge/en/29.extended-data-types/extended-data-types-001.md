# Choosing Between Relational Columns and Semi-Structured Data

## 1. The problem: one product table, yet each category has different attributes

A store has multiple product groups:

- **Shoes:** EU size, material, waterproof, intended use.
- **Laptops:** RAM, storage capacity, screen size, ports.
- **Desks:** width, depth, height, material.

Every product shares common information: SKU, name, category, price, and stock quantity.

There are two extremes when storing data:

**Approach A — put every attribute into relational columns:**

```text
products
  sku
  category
  product_name
  price
  stock_qty
  shoe_size_eu
  waterproof
  laptop_ram_gb
  laptop_storage_gb
  desk_width_cm
  desk_height_cm
  ...
```

When new product categories are added, the table may have to add many columns that do not apply to most products.

**Approach B — put everything in JSON:**

```json
{
  "sku": "SNEAK-42",
  "category": "shoes",
  "product_name": "Black Running Shoes 42",
  "price": 1200000,
  "stock_qty": 8,
  "size_eu": 42,
  "waterproof": true
}
```

Approach B is structurally flexible, but if all data lives inside a single JSON document, enforcing unique keys, non-negative prices, valid stock quantities, cross-table references, and the performance of critical queries can become harder.

A third option is often more practical:

```text
products
  product_id      INTEGER PRIMARY KEY
  sku             TEXT UNIQUE NOT NULL
  category        TEXT NOT NULL
  product_name    TEXT NOT NULL
  price           NUMERIC NOT NULL
  stock_qty       INTEGER NOT NULL
  attributes      JSONB NOT NULL
```

Here, **core attributes have a relational structure**; attributes that vary by product category live in **semi-structured data**.

This lesson does not advocate always using JSON or always creating separate columns. The goal is to know **which kind of data belongs where, why, and the consequences when querying or scaling the system**.

---

## 2. What are relational data and semi-structured data?

### 2.1. Relational columns

With a traditional SQL table:

```sql
CREATE TABLE sample_products (
    product_id INTEGER PRIMARY KEY,
    sku TEXT UNIQUE NOT NULL,
    price NUMERIC(12,2) NOT NULL,
    stock_qty INTEGER NOT NULL
);
```

Each column has a name, type, and constraints declared in the schema.

For example:

- `price` is a number with decimal precision.
- `stock_qty` is an integer.
- `sku` is unique.
- `product_id` identifies a row.

The database understands these attributes at the schema level, which helps support **constraints, indexes, JOINs, statistics, and developer tooling**.

### 2.2. Semi-structured data

A JSON value can contain objects, arrays, strings, numbers, booleans, and `null`:

```json
{
  "color": "black",
  "size_eu": 42,
  "waterproof": true,
  "tags": ["running", "outdoor"]
}
```

Keys in JSON do not necessarily have to be declared as fixed columns in the table. Two rows can carry two different sets of keys:

```json
{"size_eu": 42, "waterproof": true}
```

```json
{"ram_gb": 16, "storage_gb": 512}
```

JSON is often called **semi-structured** data because it still has an internal structure, but that structure can differ from one document or row to another.

### 2.3. Semi-structured does not mean schemaless

An application may require:

```text
If category = shoes:
    size_eu must be a positive integer
    waterproof must be a boolean

If category = laptops:
    ram_gb must be a positive integer
    storage_gb must be a positive integer
```

That is still a **business schema**, even if it is not declared entirely using standard SQL columns.

With JSON, the schema can be governed through a combination of:

- Validation in the application/API.
- `CHECK` constraints and JSON expressions in the database.
- JSON Schema or an equivalent validation mechanism at the appropriate layer.
- Versioning of payload structures.
- Data testing and drift monitoring.

**The absence of fixed columns does not mean data can be arbitrary.**

---

## 3. Four common modeling options

| Model | Example | Best suited when |
| --- | --- | --- |
| Direct relational columns | `price NUMERIC`, `stock_qty INTEGER` | Attributes are stable, critical, heavily queried, and need constraints/indexes |
| Relational child table | `product_variants(product_id, size, stock_qty)` | Attributes are multi-valued or require foreign keys, uniqueness, and JOINs |
| JSON/JSONB column | `attributes JSONB` | Attributes vary by type, are sparse, and change flexibly |
| Hybrid model | Common columns + JSONB + child tables | Both flexibility and core data integrity are needed |

Another option is the **EAV** (*entity–attribute–value*) model with multiple rows shaped like `entity_id, attribute_name, attribute_value`. It is useful in certain scenarios but comes with its own trade-offs, which we will analyze later.

### 3.1. There is no single best model for every application

A system performing 100 reads/second by `sku` and frequently filtering by `price` can benefit significantly from having these two fields as relational columns.

A system that only displays type-specific details for 200 product categories, each with a different set of attributes, can store those category-specific descriptions in JSON.

If data varies yet involves constraints across multiple rows, a relational child table is usually clearer than a JSON array.

### 3.2. Decide based on usage behavior, not input format

An API sending JSON does not require the database to store raw JSON.

API example:

```json
{
  "sku": "SNEAK-42",
  "price": 1200000,
  "attributes": {
    "size_eu": 42,
    "color": "black"
  }
}
```

The application can map `sku` and `price` to relational columns, and `attributes` to JSONB. **The communication format and the storage model are two separate decisions.**

## 4. Quick decision matrix

| Question | Favors relational columns/tables | Favors JSON |
| --- | --- | --- |
| Is it required on every row? | Usually yes | Usually no |
| Does it need `NOT NULL`, `UNIQUE`, `FOREIGN KEY` directly? | Very well suited | Requires additional/more complex mechanisms |
| Frequently used in `WHERE`, `JOIN`, `GROUP BY`? | Usually advantageous | Possible, but requires dedicated query/index design |
| Are the data type and semantics stable? | Well suited | Not a primary reason to use JSON |
| Applies only to certain entity types? | Child tables or separate columns can still work well | Suitable when rarely queried and highly varied |
| Changes frequently per category? | Repeated migrations can be costly | Increases flexibility |
| Need concurrency control for updates per attribute? | Columns/child tables are clearer | Can increase contention if sharing one large row |
| Contains small nested descriptive arrays/objects? | Requires many tables if fully normalized | JSON is often natural |
| Is it a list of entities with independent keys, queried independently? | **Child table** | Usually should not be stuffed into an array |
| Need optimized analytics over millions of records? | Typed columns and stable schemas are usually favorable | Can extract/pipeline data to columns or an analytical warehouse |
| Contains data requiring field-level access control? | Columns/tables can make authorization easier | Permissions per JSON key are usually harder |

**Starting principle:** Data critical to integrity and core queries favors relational modeling; flexible extension attributes favor semi-structured storage when the benefits outweigh the governance costs.

---

## 5. Preparing a hands-on PostgreSQL dataset

The main examples use **PostgreSQL** with the `JSONB` data type.

Run them on a learning database, not on production tables.

### 5.1. Creating the products table

```sql
CREATE TABLE lesson_products (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL
        CHECK (category IN ('shoes', 'laptops', 'furniture')),
    product_name TEXT NOT NULL,
    price NUMERIC(12,2) NOT NULL CHECK (price >= 0),
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0),
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT attributes_is_object
        CHECK (jsonb_typeof(attributes) = 'object')
);
```

Two structural layers coexist:

- The columns `sku`, `price`, and `stock_qty` are enforced by the database with explicit types and constraints.
- The `attributes` column accepts **different keys across rows**, but every value must be a JSON object.

### 5.2. Loading six products

```sql
INSERT INTO lesson_products (
    product_id, sku, category, product_name,
    price, stock_qty, attributes
)
VALUES
    (
        101, 'SNEAK-42', 'shoes', 'Black Running Shoes 42',
        1200000, 8,
        '{
          "color": "black",
          "size_eu": 42,
          "material": "mesh",
          "waterproof": true,
          "tags": ["running", "outdoor"]
        }'::jsonb
    ),
    (
        102, 'SNEAK-40', 'shoes', 'White Running Shoes 40',
        1050000, 12,
        '{
          "color": "white",
          "size_eu": 40,
          "material": "mesh",
          "waterproof": false,
          "tags": ["running"]
        }'::jsonb
    ),
    (
        103, 'BOOT-42', 'shoes', 'Black Hiking Boots 42',
        1850000, 3,
        '{
          "color": "black",
          "size_eu": 42,
          "material": "leather",
          "waterproof": true,
          "tags": ["outdoor", "hiking"],
          "warranty_months": 12
        }'::jsonb
    ),
    (
        201, 'LAP-14', 'laptops', 'Laptop 14 inch',
        18500000, 5,
        '{
          "color": "silver",
          "ram_gb": 16,
          "storage_gb": 512,
          "screen_inches": 14.0,
          "ports": ["usb-c", "hdmi"]
        }'::jsonb
    ),
    (
        202, 'LAP-16', 'laptops', 'Laptop 16 inch',
        24500000, 2,
        '{
          "color": "black",
          "ram_gb": 32,
          "storage_gb": 1024,
          "screen_inches": 16.0,
          "ports": ["usb-c", "hdmi"],
          "warranty_months": 24
        }'::jsonb
    ),
    (
        301, 'DESK-120', 'furniture', 'Work Desk 120 cm',
        2850000, 7,
        '{
          "color": "oak",
          "material": "wood",
          "dimensions": {
            "width_cm": 120,
            "depth_cm": 60,
            "height_cm": 75
          },
          "warranty_months": null
        }'::jsonb
    );
```

### 5.3. Overview table

| product_id | sku | category | price | stock_qty | Typical extended attributes |
| ---: | --- | --- | ---: | ---: | --- |
| 101 | SNEAK-42 | shoes | 1,200,000 | 8 | size_eu=42; waterproof=true |
| 102 | SNEAK-40 | shoes | 1,050,000 | 12 | size_eu=40; waterproof=false |
| 103 | BOOT-42 | shoes | 1,850,000 | 3 | size_eu=42; warranty_months=12 |
| 201 | LAP-14 | laptops | 18,500,000 | 5 | ram_gb=16; storage_gb=512 |
| 202 | LAP-16 | laptops | 24,500,000 | 2 | ram_gb=32; storage_gb=1024 |
| 301 | DESK-120 | furniture | 2,850,000 | 7 | dimensions.width_cm=120 |

The sample dataset has three groups: **3 pairs of shoes, 2 laptops, 1 desk**.

### 5.4. Why are price and stock_qty not inside JSON?

Because these fields:

- Have a common meaning across every product.
- Are frequently used for filtering, sorting, or calculations.
- Require numeric types and non-negative constraints.
- Can be updated frequently.
- Are part of business contracts and reporting.

Conversely, shoe size `size_eu` has no natural meaning for a desk or a laptop.

---

## 6. Querying relational data: concise and strongly typed SQL

Retrieve products priced at 2 million or higher:

```sql
SELECT
    sku,
    category,
    price
FROM lesson_products
WHERE price >= 2000000
ORDER BY price;
```

Results include:

| sku | category | price |
| --- | --- | ---: |
| DESK-120 | furniture | 2,850,000 |
| LAP-14 | laptops | 18,500,000 |
| LAP-16 | laptops | 24,500,000 |

Because `price` is `NUMERIC(12,2)`:

- Comparisons are numeric comparisons.
- A B-tree index can be created if the workload requires it.
- There is no need to cast from a JSON string on every query.
- `CHECK(price >= 0)` can be declared.
- Java drivers typically read it cleanly as `BigDecimal`.

### 6.1. Why not store price as a JSON string?

JSON:

```json
{"price": "2000000"}
```

is different from JSON:

```json
{"price": 2000000}
```

The first value is a **string**, and the second is a **number**. If read as text for comparison, lexicographical order does not match numeric order.

For example:

```text
"100" < "20"  -- may evaluate true in string comparison
100 > 20      -- true in numeric comparison
```

For critical monetary fields, a relational `NUMERIC` type prevents an entire class of data bugs and unnecessary casts.

## 7. Reading JSONB attributes with -> and ->>

PostgreSQL has two very common operators:

| Operator | Returns | Example |
| --- | --- | --- |
| `->` | Value as `JSONB` | `attributes -> 'size_eu'` |
| `->>` | Value as `TEXT` | `attributes ->> 'size_eu'` |

Query:

```sql
SELECT
    sku,
    attributes -> 'size_eu' AS size_as_json,
    attributes ->> 'size_eu' AS size_as_text
FROM lesson_products
WHERE category = 'shoes'
ORDER BY product_id;
```

Both values represent 42 or 40, but the result types differ:

- `size_as_json` is `JSONB` containing a JSON number.
- `size_as_text` is `TEXT` such as `'42'`.

### 7.1. Be careful with numeric comparisons

Do not write:

```sql
WHERE attributes ->> 'size_eu' >= '42'
```

if the goal is to compare sizes **numerically**. That expression performs string comparison according to collation.

When the data is guaranteed to be an integer:

```sql
SELECT sku
FROM lesson_products
WHERE category = 'shoes'
  AND (attributes ->> 'size_eu')::INTEGER >= 42
ORDER BY sku;
```

Result: `BOOT-42` and `SNEAK-42`.

### 7.2. Casting can raise errors

If the JSON contains:

```json
{"size_eu": "XL"}
```

then:

```sql
(attributes ->> 'size_eu')::INTEGER
```

can fail with a cast error.

The solution is not "blindly cast," but rather:

- Validate data structure at write time.
- Distinguish numeric EU sizes from letter sizes S/M/L.
- Define explicit attribute types per category.
- At large scale, consider promoting frequently filtered attributes to typed columns.

## 8. Reading nested JSON and arrays

Desk `DESK-120` has an object:

```json
{
  "dimensions": {
    "width_cm": 120,
    "depth_cm": 60,
    "height_cm": 75
  }
}
```

Retrieve the width:

```sql
SELECT
    sku,
    attributes #>> '{dimensions,width_cm}' AS width_text,
    (attributes #>> '{dimensions,width_cm}')::INTEGER
        AS width_cm
FROM lesson_products
WHERE category = 'furniture';
```

Result:

| sku | width_text | width_cm |
| --- | --- | ---: |
| DESK-120 | 120 | 120 |

### 8.1. #> and #>>

- `#>` traverses a path and returns `JSONB`.
- `#>>` traverses a path and returns `TEXT`.

The path `'{dimensions,width_cm}'` traverses into the `dimensions` object and then to the `width_cm` key.

### 8.2. JSON arrays

Shoe 101 has:

```json
"tags": ["running", "outdoor"]
```

Retrieve the first element:

```sql
SELECT
    sku,
    attributes -> 'tags' ->> 0 AS first_tag
FROM lesson_products
WHERE product_id = 101;
```

The result is `running`.

### 8.3. Descriptive arrays differ from entity lists

A `tags` array can be appropriate if it is just a list of labels for display or filtering.

However, an array containing **orders, order items, transactions, authorized users**, or **per-variant inventory** typically needs keys, constraints, independent updates, and JOINs. In that case, a **relational child table** is usually a better choice.

---

## 9. Filtering JSON using containment @>

PostgreSQL `JSONB` provides the `@>` operator: the JSON on the left **contains the JSON structure/value on the right** according to containment rules.

Find black products:

```sql
SELECT sku, category
FROM lesson_products
WHERE attributes @> '{"color": "black"}'::jsonb
ORDER BY sku;
```

Result:

| sku | category |
| --- | --- |
| BOOT-42 | shoes |
| LAP-16 | laptops |
| SNEAK-42 | shoes |

There are **3 black products**.

### 9.1. Filtering by a category's attribute

```sql
SELECT sku
FROM lesson_products
WHERE category = 'shoes'
  AND attributes @> '{"waterproof": true}'::jsonb
ORDER BY sku;
```

Result: `BOOT-42` and `SNEAK-42`.

### 9.2. Filtering an array by element

```sql
SELECT sku
FROM lesson_products
WHERE attributes @> '{"tags": ["outdoor"]}'::jsonb
ORDER BY sku;
```

Result: `BOOT-42` and `SNEAK-42`.

Here `@>` checks JSON containment, not a substring search over the serialized JSON text.

### 9.3. Why is containment useful?

It expresses a partial JSON structure without extracting every value into separate columns, and on PostgreSQL it can be supported by a **GIN index** for suitable queries.

However, `@>` does not replace all comparisons:

- Numeric greater-than/less-than ranges still require proper numeric access.
- Sorting on a JSON field requires casting and may need an expression index.
- Cross-table constraints still do not appear automatically.

## 10. Checking whether a JSON key exists

PostgreSQL supports the `?` operator on `JSONB` to check for a key at the **top level** of a JSON object (or string elements according to the object's semantics).

Example:

```sql
SELECT sku
FROM lesson_products
WHERE attributes ? 'warranty_months'
ORDER BY sku;
```

Result:

```text
BOOT-42
DESK-120
LAP-16
```

There are **3 products with the key** `warranty_months`.

### 10.1. Existence does not mean non-null value

Desk `DESK-120` contains:

```json
"warranty_months": null
```

The key still **exists**, so `attributes ? 'warranty_months'` returns true.

### 10.2. Finding products missing the key

```sql
SELECT sku
FROM lesson_products
WHERE NOT (attributes ? 'warranty_months')
ORDER BY sku;
```

Result:

```text
LAP-14
SNEAK-40
SNEAK-42
```

There are **3 products missing the key altogether**.

### 10.3. ? does not apply recursively to nested levels

`attributes ? 'width_cm'` does not search inside the desk's `dimensions`. To check if that key exists inside `dimensions`:

```sql
SELECT sku
FROM lesson_products
WHERE (attributes -> 'dimensions') ? 'width_cm';
```

With the sample data, this returns `DESK-120`.

**You must understand JSON paths and nesting levels**, rather than assuming key lookup recursively traverses every object.

## 11. Distinguishing JSON null, SQL NULL, and missing keys

This is one reason semi-structured data requires careful modeling.

Three distinct cases:

**A. Key does not exist**

```json
{"color": "black"}
```

**B. Key exists with a JSON null value**

```json
{"color": "black", "warranty_months": null}
```

**C. The SQL column attributes itself is SQL NULL**

```sql
-- Does not occur in lesson_products because attributes is NOT NULL.
UPDATE some_table
SET attributes = NULL;
```

### 11.1. Results of PostgreSQL expressions

| Condition | Missing key | Key with JSON null |
| --- | --- | --- |
| `attributes ? 'warranty_months'` | false | true |
| `attributes -> 'warranty_months' IS NULL` | true | false |
| `attributes ->> 'warranty_months' IS NULL` | true | true |
| `jsonb_typeof(attributes -> 'warranty_months') = 'null'` | Not true | true |

Reason:

- `->` returns **SQL NULL** when the key is not found.
- For a key with JSON `null`, `->` returns a `JSONB` value holding JSON null.
- `->>` converts to `TEXT`, causing both JSON null and a missing key to appear as SQL NULL.
- `jsonb_typeof` identifies the JSON type of the accessed value.

### 11.2. Full illustrative query

```sql
SELECT
    sku,
    attributes ? 'warranty_months' AS key_exists,
    attributes -> 'warranty_months' IS NULL
        AS key_missing,
    jsonb_typeof(
        attributes -> 'warranty_months'
    ) = 'null' AS is_json_null
FROM lesson_products
ORDER BY sku;
```

Result interpretation:

- `BOOT-42`, `LAP-16`: key has a numeric value.
- `DESK-120`: key has a JSON null value.
- `SNEAK-42`, `SNEAK-40`, `LAP-14`: key does not exist.

The `is_json_null` column can be SQL NULL when the key is missing, because `jsonb_typeof(SQL NULL)` returns SQL NULL. When an explicit Boolean is needed, use `COALESCE(..., FALSE)`.

### 11.3. Do not treat all three cases as identical

In some applications:

- **Missing key:** data has not been collected or does not apply.
- **JSON null:** the sender explicitly confirms the value is unknown.
- **Column SQL NULL:** the entire document does not exist / was not loaded.

Without clear rules, reports can easily misinterpret the count of products with a warranty.

---

## 12. Relational constraints protect core data

The constraints in the sample table:

```sql
sku TEXT NOT NULL UNIQUE
price NUMERIC(12,2) NOT NULL CHECK (price >= 0)
stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0)
```

enable the database to reject operations such as:

```sql
-- Error: duplicate existing SKU
INSERT INTO lesson_products (...)
VALUES (..., 'SNEAK-42', ...);

-- Error: negative price
UPDATE lesson_products
SET price = -100
WHERE product_id = 101;

-- Error: negative stock
UPDATE lesson_products
SET stock_qty = -5
WHERE product_id = 101;
```

The two `INSERT ...` examples containing `...` above are **illustrative snippets showing the error concept**, not runnable scripts. The `UPDATE` examples can be run to observe constraints in a learning database, though you should use a transaction and understand error handling.

### 12.1. Why shouldn't SKU be hidden inside JSON?

If you only have:

```json
{"sku": "SNEAK-42"}
```

then a standard `UNIQUE(sku)` constraint does not exist unless you proactively extract the value into an expression or generated column and create an appropriate unique index.

A relational column is simpler for an **entity's primary identifier**.

### 12.2. Why shouldn't foreign keys be hidden inside JSON?

Suppose a product belongs to a supplier:

```sql
supplier_id INTEGER REFERENCES suppliers(supplier_id)
```

which is a database-enforced relationship.

If you only store:

```json
{"supplier_id": 5001}
```

the database does not automatically treat that JSON key as a **foreign key**. You would have to add more complex linking/validation mechanisms to guarantee the supplier exists.

**Entity keys and relationships are usually strong reasons to use the relational model.**

## 13. Can JSON structure be enforced in the database?

Yes. PostgreSQL allows using JSON expressions inside `CHECK` constraints.

Suppose for shoes, business rules require `size_eu` to exist and be a JSON number.

```sql
ALTER TABLE lesson_products
ADD CONSTRAINT shoes_need_numeric_size
CHECK (
    category <> 'shoes'
    OR (
        attributes ? 'size_eu'
        AND jsonb_typeof(attributes -> 'size_eu') = 'number'
    )
);
```

In the sample dataset, all three shoe products have `size_eu` as a JSON number.

### 13.1. Why check both existence and type?

If you only write:

```sql
CHECK (
    jsonb_typeof(attributes -> 'size_eu') = 'number'
)
```

when the key is missing, the expression can evaluate to **SQL NULL**. In SQL, a standard `CHECK` constraint accepts **TRUE or UNKNOWN**, and only rejects `FALSE`.

Therefore, if you want to require the key to exist, you must check existence explicitly or use an expression that evaluates to FALSE when missing.

### 13.2. Adding a waterproof constraint for shoes

```sql
ALTER TABLE lesson_products
ADD CONSTRAINT shoes_need_boolean_waterproof
CHECK (
    category <> 'shoes'
    OR (
        attributes ? 'waterproof'
        AND jsonb_typeof(attributes -> 'waterproof') = 'boolean'
    )
);
```

For example, `waterproof` as a JSON boolean:

```json
{"waterproof": true}
```

is different from a JSON string:

```json
{"waterproof": "true"}
```

### 13.3. CHECK does not replace overall schema validation

When there are hundreds of product categories and thousands of attributes, a massive list of `CHECK` constraints can become hard to maintain.

You can divide responsibilities:

- Database checks critical invariants.
- Application/API validation checks schema per category/version.
- Pipelines monitor mistyped or invalid keys.
- Core attributes are promoted to relational columns or child tables.

You should not rely solely on application validation if multiple other systems also have permission to write directly to the database.

---

## 14. When should a JSON attribute be promoted to a column?

Suppose `color` was initially only displayed on the product detail page. Later, the search page adds a continuously used color filter:

```sql
WHERE category = 'shoes'
  AND attributes ->> 'color' = 'black'
```

At this point, evaluate:

- Is querying by color frequent?
- Is an INDEX needed?
- Does color share the same meaning across categories?
- Is `NOT NULL` or a controlled vocabulary required?
- Is reporting/grouping by color needed?
- Are multi-condition search, pagination, and accurate statistics needed?
- Does each product have a single color or multiple color variants?

### 14.1. Three options

**Keep in JSONB + expression index**

Suitable if the data remains primarily an extended attribute, but needs fast lookup.

**Promote to a relational column**

Suitable when the attribute has become a core criterion, is widely used, and requires clear constraints.

**Extract to a child table**

Suitable when a product has **multiple independent colors/sizes**, each variant having its own SKU, price, or inventory.

### 14.2. Do not mechanically create a separate column for every JSON key

A key present in 95% of rows that is never queried independently may still belong in JSON. Conversely, a key present in only 5% of products that is queried very frequently may still warrant an index or a dedicated table.

**Query frequency and access patterns matter more than key presence percentage alone.**

## 15. B-tree index on relational columns

If the workload frequently filters products by category and price:

```sql
CREATE INDEX lesson_products_category_price_idx
ON lesson_products(category, price);
```

Query:

```sql
SELECT sku, price
FROM lesson_products
WHERE category = 'shoes'
  AND price >= 1200000
ORDER BY price;
```

From the sample data, matching products are `SNEAK-42` and `BOOT-42`, sorted by ascending price.

### 15.1. An optimizer is not guaranteed to use an index on small tables

The demo table has only six rows. PostgreSQL may choose `Seq Scan`, and that can be the right choice.

Use:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT sku, price
FROM lesson_products
WHERE category = 'shoes'
  AND price >= 1200000
ORDER BY price;
```

to inspect the plan and measurements. Do not conclude "the index doesn't work" just because a tiny table uses a sequential scan.

### 15.2. Indexes have maintenance costs

Every index can increase:

- Storage space.
- `INSERT` cost.
- `UPDATE` cost on indexed columns.
- Maintenance overhead and WAL/I/O.

Indexes should serve real queries, not be created on every column.

---

## 16. GIN index for JSONB

PostgreSQL can use a **GIN index** for certain JSONB operations.

```sql
CREATE INDEX lesson_products_attrs_gin_idx
ON lesson_products
USING GIN (attributes);
```

Query:

```sql
SELECT sku
FROM lesson_products
WHERE attributes @> '{"color": "black"}'::jsonb
ORDER BY sku;
```

can leverage the GIN index if the optimizer deems it appropriate.

### 16.1. Which conditions suit GIN?

With the default JSONB operator class `jsonb_ops`, operations such as **containment** and key existence checks can be supported, depending on the specific operator and query shape.

For example:

```sql
WHERE attributes @> '{"waterproof": true}'::jsonb
```

or:

```sql
WHERE attributes ? 'warranty_months'
```

### 16.2. GIN does not automatically make every JSON query fast

For example:

```sql
WHERE (attributes ->> 'size_eu')::INTEGER >= 42
```

is a numeric range comparison after casting. A regular GIN index over the entire `attributes` column does not turn that operation into an integer B-tree range scan.

If numeric range filtering is frequent, consider an **expression index** or an extracted column.

### 16.3. jsonb_ops and jsonb_path_ops

PostgreSQL has GIN operator classes worth knowing:

- `jsonb_ops`: supports a broader set of operators, including key checks like `?`.
- `jsonb_path_ops`: can be smaller/more efficient for certain containment/JSONPath workloads, but **does not support all operators** of `jsonb_ops`, such as the key-exists operator `?`.

Example:

```sql
CREATE INDEX lesson_products_attrs_path_idx
ON lesson_products
USING GIN (attributes jsonb_path_ops);
```

Do not create multiple large GIN indexes simultaneously just to experiment arbitrarily. Choose the operator class based on **actual query patterns** and measure before/after.

### 16.4. JSONB indexes can become large

When each JSON document contains many keys/values and arrays, a GIN index can incur substantial storage and write overhead. If you only query `color`, an expression index on color can be much leaner than a GIN index on the whole document.

## 17. Expression index for a JSON attribute

Suppose `color` is used as a common filter:

```sql
CREATE INDEX lesson_products_color_expr_idx
ON lesson_products ((attributes ->> 'color'));
```

Query:

```sql
SELECT sku
FROM lesson_products
WHERE attributes ->> 'color' = 'black'
ORDER BY sku;
```

Can use the B-tree expression index when selected by the optimizer.

### 17.1. Numeric index for size_eu

Because the shoe schema is validated:

```sql
CREATE INDEX lesson_products_shoe_size_idx
ON lesson_products (
    ((attributes ->> 'size_eu')::INTEGER)
)
WHERE category = 'shoes'
  AND jsonb_typeof(attributes -> 'size_eu') = 'number';
```

This is a **partial expression index**: it only indexes shoe products whose size attribute is a JSON number matching the predicate.

A matching query:

```sql
SELECT sku
FROM lesson_products
WHERE category = 'shoes'
  AND jsonb_typeof(attributes -> 'size_eu') = 'number'
  AND (attributes ->> 'size_eu')::INTEGER >= 42;
```

### 17.2. Data protection caveat

An expression index containing a cast will fail if an indexed value cannot be cast to the target type. A very large JSON number can also overflow `INTEGER`.

If input data is unvalidated, check ranges, types, and conversion rules before using an expression index.

### 17.3. The index must match the expression and predicate

An index on:

```sql
(attributes ->> 'color')
```

does not necessarily help a query using a different expression, such as `LOWER(attributes ->> 'color')`, in the same way. If case-insensitive search is required, you may need an expression index on the exact expression, a specific collation, or another design approach.

---

## 18. Generated column: a bridge between JSON and queryable columns

When a JSON attribute becomes important, you do not always need to turn it into an independent source of truth right away. You can create a **generated column** computed from JSON.

PostgreSQL example:

```sql
ALTER TABLE lesson_products
ADD COLUMN color_search TEXT
GENERATED ALWAYS AS (
    attributes ->> 'color'
) STORED;
```

Query:

```sql
SELECT sku, color_search
FROM lesson_products
WHERE color_search = 'black'
ORDER BY sku;
```

Result: `BOOT-42`, `LAP-16`, `SNEAK-42`.

### 18.1. Benefits

- An extracted value with an explicit name and type.
- Simpler queries.
- Can be indexed as a column when appropriate.
- The application does not need to update two identical values manually when the generated column is managed by the DBMS.

### 18.2. Trade-offs

- Stored generated columns consume storage.
- Expression definitions are subject to PostgreSQL restrictions, such as requiring appropriate immutable expressions/functions.
- Adding a column can trigger data computation work and schema changes.
- Does not replace the need to validate that the JSON value has a valid type and meaning.
- Generated column features and limitations vary across DBMSs.

### 18.3. When should it become a full native column?

If `color` is already an essential part of the data contract, has independent update requirements, strong constraints, or is used in almost every query, a relational `color` column **as the single source of truth** can be clearer.

Do not maintain two writable copies `attributes.color` and `color` simultaneously without synchronization rules. **Two sources of truth cause data divergence.**

## 19. JSON does not replace one-to-many relationships

Suppose a shoe product has multiple size variants, and each variant has its own stock:

```json
{
  "variants": [
    {"size_eu": 40, "stock_qty": 12},
    {"size_eu": 41, "stock_qty": 9},
    {"size_eu": 42, "stock_qty": 8}
  ]
}
```

It looks compact, but a variant may need:

- Its own SKU.
- Uniqueness per product + size.
- Non-negative stock constraint.
- Inventory receipt/issue history.
- Independent locking/transactions during sales.
- References from order items.
- Queries like "which warehouses have size 42 variant in stock?".

At this point, consider a child table:

```sql
CREATE TABLE lesson_product_variants (
    variant_id BIGINT PRIMARY KEY,
    product_id INTEGER NOT NULL
        REFERENCES lesson_products(product_id),
    size_eu INTEGER NOT NULL CHECK (size_eu > 0),
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0),
    UNIQUE (product_id, size_eu)
);
```

### 19.1. Why is a child table clearer?

- Each variant is a row with a **primary key**.
- The database enforces `UNIQUE(product_id, size_eu)`.
- Other tables can reference it with a `FOREIGN KEY`.
- Updating one variant does not require rewriting the product's entire JSON.
- Queries and indexes on size/stock can be much cleaner.

### 19.2. When is a JSON array still appropriate?

If `tags` is just a few descriptive labels and no business table references individual tags, a JSON array can be simple enough.

**Useful rule:** When array elements have independent identity, lifecycle, permissions, or constraints, treat them as **relational entities** before deciding to put them into JSON.

---

## 20. The EAV model: flexible, but with a price

EAV stores attributes row by row:

```sql
CREATE TABLE lesson_product_attributes_eav (
    product_id INTEGER NOT NULL
        REFERENCES lesson_products(product_id),
    attribute_name TEXT NOT NULL,
    value_text TEXT,
    PRIMARY KEY (product_id, attribute_name)
);
```

Example:

| product_id | attribute_name | value_text |
| ---: | --- | --- |
| 101 | color | black |
| 101 | size_eu | 42 |
| 101 | material | mesh |
| 201 | ram_gb | 16 |
| 201 | storage_gb | 512 |

### 20.1. Advantages

- New attribute names can be added without running ALTER TABLE.
- Attributes can be queried or counted as rows.
- Can reference an attribute definition table to manage metadata.

### 20.2. Disadvantages

If all values are stored in `value_text`:

- Shoe size and RAM both become strings.
- Hard to define per-attribute type `CHECK` constraints.
- Multi-attribute queries require multiple JOINs or pivots.
- Hard to write cross-attribute constraints.
- Data is easily mistyped without strong metadata tables/validation.

For example, filtering black shoes in size 42 might require self-joining the EAV table twice by attribute name instead of reading `color` and `size_eu` columns.

### 20.3. EAV is not inherently better than JSON

EAV is useful when attribute metadata itself is an entity to manage, when a dynamic schema is strictly defined, or when querying at the attribute level is required.

But if you just need to hold a group of secondary attributes per product and display them, JSONB is usually more natural.

### 20.4. Do not choose EAV just out of fear of ALTER TABLE

In a system with a small set of stable core attributes, a relational model with clean migrations is usually much easier to maintain than an overly generic EAV schema.

---

## 21. JSONB can update individual attributes, but it is still a column value

Changing the color of product 101:

```sql
BEGIN;

UPDATE lesson_products
SET attributes = jsonb_set(
    attributes,
    '{color}',
    '"navy"'::jsonb,
    TRUE
)
WHERE product_id = 101
RETURNING
    sku,
    attributes ->> 'color' AS new_color;

ROLLBACK;
```

Result inside the transaction: `SNEAK-42` has `new_color = navy`.

### 21.1. Components of jsonb_set

```sql
jsonb_set(
    target_jsonb,
    path,
    replacement_jsonb,
    create_if_missing
)
```

- `target_jsonb`: the document to modify.
- `path`: path to the key or element.
- `replacement_jsonb`: a **JSON value**, not a plain SQL string.
- `create_if_missing`: allows creating the final element in appropriate cases.

### 21.2. Modifying JSON is a row-level UPDATE

From SQL's perspective, the database still executes an `UPDATE` on the row containing `attributes`. Modifying a small key does not mean PostgreSQL updates a few bytes inside JSONB without row-versioning/MVCC/WAL/index overhead.

With large, frequently updated documents:

- Write amplification can increase.
- WAL and storage usage grow.
- Related indexes may require maintenance.
- Two operations on two different keys of **the same row** still contend for the row lock.

### 21.3. When should you split tables?

If one part of the data updates very frequently (such as inventory) while the JSON description is large and rarely changes, store the frequently updated part in a **separate relational column/table**. The sample dataset placed `stock_qty` in a column for this reason.

## 22. Adding and removing JSONB keys

### 22.1. Adding a top-level key

```sql
BEGIN;

UPDATE lesson_products
SET attributes = attributes
    || '{"origin_country": "VN"}'::jsonb
WHERE product_id = 101
RETURNING attributes;

ROLLBACK;
```

The `||` operator on JSONB merges objects at the **top level** according to PostgreSQL rules; on key collision, the right-hand operand's value replaces the old value.

### 22.2. Do not confuse shallow merge with deep merge

Suppose you have:

```json
{
  "dimensions": {
    "width_cm": 120,
    "height_cm": 75
  }
}
```

If merged with:

```json
{
  "dimensions": {
    "width_cm": 140
  }
}
```

using `||`, the right-hand `dimensions` object will **replace the entire left-hand object**, rather than automatically preserving `height_cm`.

To update a specific nested key, use `jsonb_set` with a path.

### 22.3. Updating a nested key

```sql
BEGIN;

UPDATE lesson_products
SET attributes = jsonb_set(
    attributes,
    '{dimensions,width_cm}',
    '140'::jsonb,
    FALSE
)
WHERE product_id = 301
RETURNING
    attributes #>> '{dimensions,width_cm}' AS width_cm;

ROLLBACK;
```

Result inside the transaction: `140`.

The parent object `dimensions` must exist properly. The parameter allowing key creation does not guarantee creating missing intermediate paths in every structure.

### 22.4. Removing a key

```sql
BEGIN;

UPDATE lesson_products
SET attributes = attributes - 'warranty_months'
WHERE product_id = 301
RETURNING
    attributes ? 'warranty_months' AS still_exists;

ROLLBACK;
```

Result `still_exists = false` inside the transaction.

### 22.5. Removing a key vs. setting JSON null

- `attributes - 'warranty_months'`: removes the key completely.
- `jsonb_set(..., 'null'::jsonb, ...)`: keeps the key and sets it to JSON null.

The two options have different business meanings and affect key-existence queries.

---

## 23. JSON updates and the lost update problem

Suppose two services read the same JSON:

```json
{"color":"black","material":"mesh"}
```

Service A wants to change `color`; Service B wants to change `material`.

If both:

1. Read the entire JSON initially.
2. Construct a new JSON in the application.
3. Execute `UPDATE ... SET attributes = :whole_document`.

there is a risk that one service **overwrites the other service's change** unless proper concurrency control is in place.

### 23.1. Path-based updates in SQL prevent some errors

This form:

```sql
UPDATE lesson_products
SET attributes = jsonb_set(
    attributes, '{color}', '"navy"'::jsonb, TRUE
)
WHERE product_id = 101;
```

reads the current `attributes` value inside the `UPDATE` statement and modifies one path, which can reduce the risk of overwriting the entire stale document compared to a client sending a whole outdated JSON.

However, you still need to consider transaction isolation, locks, retries, and business state.

### 23.2. Optimistic locking with a version column

You can add:

```sql
ALTER TABLE lesson_products
ADD COLUMN row_version BIGINT NOT NULL DEFAULT 1;
```

When updating from a client that read `row_version=1`:

```sql
UPDATE lesson_products
SET
    attributes = jsonb_set(
        attributes,
        '{color}',
        '"navy"'::jsonb,
        TRUE
    ),
    row_version = row_version + 1
WHERE product_id = 101
  AND row_version = 1
RETURNING row_version;
```

If the row was updated by another transaction and the version is no longer 1, the statement returns **0 rows**. The application re-reads and decides to retry or merge per policy.

### 23.3. JSON does not inherently carry version semantics

Two JSON documents with the same keys do not indicate which one is newer. Version/watermark/idempotency must be designed as part of the synchronization contract, not inferred merely from differing JSON values.

## 24. Aggregation queries: when JSON makes SQL more complex

Count products by category:

```sql
SELECT
    category,
    COUNT(*) AS product_count
FROM lesson_products
GROUP BY category
ORDER BY category;
```

Result:

| category | product_count |
| --- | ---: |
| furniture | 1 |
| laptops | 2 |
| shoes | 3 |

With `category` as a relational column, statistics and aggregation are straightforward.

### 24.1. Aggregating by a JSON attribute

Count shoes by color:

```sql
SELECT
    attributes ->> 'color' AS color,
    COUNT(*) AS product_count
FROM lesson_products
WHERE category = 'shoes'
GROUP BY attributes ->> 'color'
ORDER BY color;
```

Result:

| color | product_count |
| --- | ---: |
| black | 2 |
| white | 1 |

SQL can still do this. However, if color values are stored as:

```text
black
Black
BLACK
đen
```

and the business considers them the same, you need **normalization rules** or a color lookup table rather than just running `GROUP BY` on raw strings.

### 24.2. Type errors when aggregating JSON numbers

For laptops, average RAM:

```sql
SELECT
    AVG((attributes ->> 'ram_gb')::NUMERIC) AS avg_ram_gb
FROM lesson_products
WHERE category = 'laptops';
```

Result: `24`.

Conditions for this query to be reliable:

- All laptops have `ram_gb` as a valid numeric value.
- There are no values like `"16 GB"` or `"unknown"` causing cast errors.
- Unit semantics are consistent (GB, not mixed with MB).

If this field is an important analytical dimension, promoting it to a **typed column or generated column** can reduce complexity.

---

## 25. When JSONB makes statistics and query plans harder

PostgreSQL maintains statistics for relational columns and supports indexing JSONB, but estimating the cardinality of an arbitrary JSON expression can be harder than for a column with an explicit type and schema.

For example:

```sql
SELECT sku
FROM lesson_products
WHERE attributes ->> 'color' = 'black';
```

At large data scale, you need to determine:

- How many rows have the `color` key?
- How common is the value `black`?
- Does the query also filter by `category`?
- Are appropriate expression indexes and statistics present?
- Do statistics represent different product types accurately?

### 25.1. Verifying with EXPLAIN

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT sku
FROM lesson_products
WHERE category = 'shoes'
  AND attributes ->> 'color' = 'black';
```

Inspect:

- Scan type.
- Estimated rows vs. actual rows.
- Index Cond/Filter.
- Buffers and execution time.

On a six-row table, `Seq Scan` is expected; do not use demo-sized data to claim an index will definitely be faster.

### 25.2. When is a whole-JSON index not enough?

If the system needs:

```text
Find all black shoes, size >= 42,
price between 1,000,000 and 2,000,000,
sorted by price and paginated.
```

then the workload combines:

- Relational category/price predicates.
- JSON-extracted color and size predicates.
- Range comparison and sorting by price.

A single GIN index on `attributes` does not automatically optimize the entire pipeline. You must test composite indexes, expression indexes, generated columns, or promoting key attributes to columns.

### 25.3. Do not evaluate a model based on a single query

JSONB may serve a few isolated queries well while introducing overhead in updates, analytics, and index size. Relational columns also incur migration and rigid schema costs.

You must evaluate the **entire workload**, not just one demo filter.

## 26. Using JSONB for sparse and frequently changing metadata

A suitable use case:

```json
{
  "marketing_badge": "new-season",
  "eco_label": "recycled-material",
  "display_notes": [
    "Plastic-free packaging",
    "Store in a dry place"
  ]
}
```

If:

- Not all products have these fields.
- They are rarely used for JOINs or constraints.
- Their structure changes per campaign.
- They are mainly displayed on detail pages.
- The data size is moderate.

then JSONB can help avoid repeated `ALTER TABLE` statements for small descriptive fields.

### 26.1. Still limit size and content types

An oversized or uncontrolled JSON payload can:

- Increase storage and bandwidth.
- Increase parse/serialize CPU overhead.
- Make `UPDATE` operations more expensive.
- Complicate log reading and debugging.
- Mix sensitive data into broadly accessible metadata fields.

Do not treat a JSON column as an unbounded dumping ground for arbitrary API payloads.

### 26.2. Do not stuff large files/binaries into JSON

Images, videos, PDFs, and large blobs should generally be stored using object storage or an appropriate column type, along with metadata/reference URLs governed by proper access controls.

JSON describing content and reference locations can be useful, but it is rarely the place to store raw binary payloads.

---

## 27. JSON Schema and attribute structure versioning

Suppose the initial version of laptop attributes is:

```json
{
  "ram_gb": 16,
  "storage_gb": 512
}
```

Later you want to add:

```json
{
  "ram_gb": 16,
  "storage_gb": 512,
  "cpu": {
    "vendor": "Example",
    "cores": 8
  }
}
```

You do not need a new SQL column each time, but you must manage versioning and compatibility.

### 27.1. Placing the version in a relational column

```sql
ALTER TABLE lesson_products
ADD COLUMN attributes_schema_version INTEGER
NOT NULL DEFAULT 1;
```

When changing the structural definition, you can increment the version according to policy.

### 27.2. The version contract

You need to know:

- Which keys does Version 1 require?
- Which keys does Version 2 add/remove/retype?
- Can old clients read v2?
- How do new clients handle v1?
- Is there a migration/backfill step for legacy data?

Merely adding a version number without accompanying schema definitions and checks **does not make data valid automatically**.

### 27.3. Policy for unknown keys

Two common options:

- **Open schema:** allow new keys, while governing naming, size limits, and general data types.
- **Closed schema:** allow only keys registered for the category/version.

Neither is universally best. For payment/healthcare/risk-management systems, a closed contract or strict schema is usually preferable. For UI metadata, an open contract offers flexibility.

### 27.4. Key normalization

Keys like:

```text
ram_gb
RAM_GB
ramGb
memory
```

may refer to the same specification yet make querying messy. Establish naming conventions and migration rules; JSON flexibility should not degenerate into multiple spellings for the same concept.

## 28. Process for migrating a JSON attribute to a relational column

Suppose `color` started in JSON but has now become an important search and reporting criterion.

A safe migration can follow the **expand → backfill → switch → contract** pattern.

### Step 1 — Add the new column

```sql
ALTER TABLE lesson_products
ADD COLUMN color TEXT;
```

### Step 2 — Backfill from JSON

```sql
UPDATE lesson_products
SET color = attributes ->> 'color'
WHERE color IS NULL;
```

In the sample dataset, all six rows have `color`, so the new column gets populated.

### Step 3 — Reconcile the data

```sql
SELECT
    product_id,
    sku,
    color,
    attributes ->> 'color' AS json_color
FROM lesson_products
WHERE color IS DISTINCT FROM attributes ->> 'color';
```

Expected result after backfilling the sample data: **0 rows**.

### Step 4 — Switch the application to the new column

The application should be updated so there is only **one source of truth**. There may be a controlled dual-write phase or a suitable generated column/trigger mechanism, but reconciliation and a transition plan are mandatory.

### Step 5 — Add constraints and indexes if needed

For example:

```sql
CREATE INDEX lesson_products_category_color_idx
ON lesson_products(category, color);
```

Only add `NOT NULL` or vocabulary checks after confirming the rules apply to all rows and verifying existing data.

### Step 6 — Clean up the JSON key or maintain compatibility

After clients have migrated and no longer depend on it, you can remove the `color` key from JSON to avoid duplication:

```sql
UPDATE lesson_products
SET attributes = attributes - 'color'
WHERE attributes ? 'color';
```

**Do not run the cleanup step before auditing all clients** still reading `attributes.color`.

### 28.1. Why not ALTER and delete immediately?

In deployments where multiple application versions run concurrently, old clients may still expect the JSON key. Deleting it prematurely can break APIs during the transition window.

### 28.2. When to use a generated column instead of a full migration?

If you still want JSON as the source of truth while needing convenient querying/indexing, a generated column fits in some DBMSs and scenarios. If you want strong column-level validation, updates, and contracts, migrating to a native column is usually better.

---

## 29. Reconciliation rules when migrating from JSON to relational

Do not just count rows:

```sql
SELECT COUNT(*) FROM lesson_products;
```

because two models can have the same row count while differing in values.

Check key by key:

```sql
SELECT
    sku,
    color,
    attributes ->> 'color' AS json_color
FROM lesson_products
WHERE color IS DISTINCT FROM attributes ->> 'color'
ORDER BY sku;
```

### 29.1. Distinguishing missing vs. explicit null during backfill

If an attribute is missing its key:

```json
{}
```

versus having an explicit null:

```json
{"color": null}
```

then `attributes->>'color'` returns SQL NULL in both cases. If the business needs to preserve the distinction, you cannot simply store a nullable `color TEXT NULL` column without extra metadata.

You may need:

- A status column such as `color_known` or `color_state`.
- A source table with provenance.
- Standardization rules defining "missing key = not collected" and "JSON null = confirmed unknown".

### 29.2. Data types must be converted accurately

If JSON contains decimals, booleans, or timestamps:

- Choose the right SQL type.
- Handle unconvertible values.
- Clarify timezones and units.
- Reconcile after conversion.
- Only add `NOT NULL`/`CHECK` once the data complies.

### 29.3. Schema migration is not just copying bytes

A JSON array containing multiple variants may need to be migrated into **multiple child table rows**, not a single TEXT column. In that case, reconcile by variant key, row count, uniqueness, and stock, not only by `product_id`.

## 30. When should you migrate from relational columns to JSON?

The reverse direction can also make sense.

Suppose a table has many rarely used descriptive columns:

```text
marketing_badge
legacy_label
campaign_title
display_notes
optional_certification
...
```

If these columns:

- Apply only to a small subset of products.
- Are mainly for display, rarely joined or filtered.
- Change frequently per campaign.
- Have no strong database constraints.
- Do not need separate access permissions.

you can consider consolidating them into `attributes` or a `display_metadata JSONB` column.

### 30.1. Do not consolidate data just to reduce column count

Reducing a table's column count is not a goal in itself. Evaluate:

- Existing queries.
- What problems DDL/migrations are actually causing.
- Will indexes and constraints be lost?
- Could keys collide?
- Which clients are still reading the old columns?
- Will updates cause write amplification?
- Does a dynamic schema genuinely provide value?

### 30.2. Splitting JSON by domain responsibility

Sometimes a single `attributes` column mixes too many kinds of data. You can split it into:

```text
technical_specs JSONB
display_metadata JSONB
integration_payload JSONB
```

if the three groups have different lifecycles, access permissions, and update frequencies.

However, splitting into too many small JSON columns can also add complexity. Design should follow **domain boundaries and workloads**.

---

## 31. Security: JSON can inadvertently become a container for sensitive data

Suppose an API allows submitting arbitrary keys:

```json
{
  "color": "black",
  "internal_supplier_cost": 750000,
  "customer_phone": "..."
}
```

If the application simply returns `attributes` verbatim to users, a sensitive field added later can cause a **data leak**.

### 31.1. Relational columns make data scope explicit

With separate columns, granting privileges or selecting columns in queries is more transparent:

```sql
SELECT sku, product_name, price
FROM lesson_products;
```

Instead of:

```sql
SELECT attributes
FROM lesson_products;
```

and hoping the client filters out every sensitive key.

### 31.2. Column-level privileges do not automatically become JSON-key privileges

A role granted permission to read the `attributes` column can read every key inside that column's value, unless additional protection mechanisms exist.

If data needs field-level authorization, you may need to:

- Separate columns or tables by privilege level.
- Create public views exposing only permitted attributes.
- Apply appropriate RLS/column privilege policies.
- Encrypt/redact sensitive data by design.
- Ensure APIs do not return raw internal payloads.

### 31.3. JSON is not a secrets vault

Never place passwords, access tokens, or operational secrets inside JSON just because the schema is flexible. Sensitive data requires dedicated storage, access policies, and lifecycles.

### 31.4. Preventing JSON path injection

When constructing dynamic JSON queries from user input, use parameterized values and whitelist allowed paths/fields instead of directly concatenating untrusted SQL/JSONPath fragments.

Do not let parameterizing **filter values** lull you into skipping validation for user-controlled **column names, operators, and paths**.

## 32. JSONB and cross-table data integrity

An e-commerce system has:

```text
customers
orders
order_items
products
suppliers
warehouses
```

These entities have clear keys and lifecycles. They should generally use relational tables with `PRIMARY KEY`, `FOREIGN KEY`, and appropriate constraints.

### 32.1. Why not store all order_items as a JSON array?

You may need:

- To enforce that every order item references an existing product.
- Price/tax at the time of purchase.
- Quantity totals and per-item refunds.
- Shipment history.
- Best-selling product reports.
- Independent locking when processing returns.
- Indexing by `product_id`.

An `order_items` table usually expresses those requirements in SQL much more directly.

### 32.2. JSON is an extension, not a foreign key replacement

A product row can still hold `attributes` for technical specs unrelated to other tables.

The key is **not confusing attribute flexibility with abandoning relational modeling for core entities**.

### 32.3. Auditing and change history

If the business needs to know when a product's price changed from 1,200,000 to 1,300,000, keeping only the current JSON is insufficient. You need a dedicated history/audit/versioning design. JSON can hold supplemental event metadata, but it does not automatically store historical timelines.

---

## 33. MySQL: JSON is a distinct column type, but syntax differs from PostgreSQL

MySQL 8.0/8.4 supports the `JSON` type with accessor functions.

Conceptual MySQL example for an equivalent product table:

```sql
CREATE TABLE product_mysql (
    product_id INT PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    price DECIMAL(12,2) NOT NULL,
    attributes JSON NOT NULL
);
```

Retrieving color:

```sql
SELECT
    sku,
    JSON_UNQUOTE(
        JSON_EXTRACT(attributes, '$.color')
    ) AS color
FROM product_mysql;
```

### 33.1. MySQL JSON_EXTRACT does not have the same return behavior as SQLite

MySQL's `JSON_EXTRACT` returns a value following MySQL JSON semantics; `JSON_UNQUOTE` converts a JSON string value into a standard SQL string.

MySQL also provides path operators like `->` and `->>` in supported versions. However, **do not copy PostgreSQL's `@>` or `?` into MySQL** expecting identical behavior.

### 33.2. JSON path

Paths like:

```text
$.color
$.dimensions.width_cm
```

are standard expressions in MySQL, unlike PostgreSQL's path array syntax `'{dimensions,width_cm}'`.

### 33.3. Indexing JSON data in MySQL

MySQL can use **generated columns** or functional indexes depending on the version and expression to serve frequently queried JSON fields.

Pay attention to:

- Data type of the extracted value.
- Collation.
- String index length limits.
- JSON array/multi-valued indexes having their own conditions and limits.
- Write overhead and optimizer statistics.

There is no PostgreSQL-style GIN index with the `jsonb_ops` operator class.

### 33.4. Keep relational columns for core fields

`sku`, `price`, and foreign keys still benefit from being relational columns, even though MySQL has native JSON.

---

## 34. SQL Server: JSON_VALUE, OPENJSON, and storage types

In many SQL Server deployments prior to recent native JSON capabilities, JSON is stored in string types like `NVARCHAR(MAX)` and accessed using JSON functions.

T-SQL example:

```sql
CREATE TABLE dbo.product_sqlserver (
    product_id INT PRIMARY KEY,
    sku NVARCHAR(60) NOT NULL UNIQUE,
    price DECIMAL(12,2) NOT NULL,
    attributes NVARCHAR(MAX) NOT NULL,
    CONSTRAINT CK_product_attributes_json
        CHECK (ISJSON(attributes) = 1)
);
```

Retrieving color:

```sql
SELECT
    sku,
    JSON_VALUE(attributes, '$.color') AS color
FROM dbo.product_sqlserver;
```

### 34.1. JSON_VALUE and JSON_QUERY

- `JSON_VALUE` typically extracts a scalar at a path.
- `JSON_QUERY` extracts an object/array according to T-SQL capabilities and semantics.
- `OPENJSON` turns an array/object into a rowset for relational querying.
- `JSON_MODIFY` updates a value at a JSON path.

### 34.2. Creating computed columns for indexing

A common pattern:

```sql
ALTER TABLE dbo.product_sqlserver
ADD color_search AS
    JSON_VALUE(attributes, '$.color');

CREATE INDEX IX_product_color_search
ON dbo.product_sqlserver(color_search);
```

In production, verify key size limits, data types/collations, determinism, computed column indexability, and SQL Server version-specific rules.

### 34.3. Newer SQL Server versions vary in JSON capabilities

Some newer SQL Server releases introduce native JSON types or expanded features. Therefore, you should not assume **every SQL Server version forever only has NVARCHAR**, or that every release supports the same JSON indexes.

Verify your actual edition/version before choosing DDL.

### 34.4. JSON does not replace entity constraints

Whether using `JSON_VALUE` or `OPENJSON`, keys like `sku` and monetary amounts like `price` are still usually best kept as typed columns.

---

## 35. SQLite: JSON functions and JSONB have their own meaning

SQLite supports JSON functions such as `json_extract`, `json_set`, and `json_valid` in supported versions.

Example:

```sql
CREATE TABLE product_sqlite (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    price NUMERIC NOT NULL,
    attributes TEXT NOT NULL
        CHECK (json_valid(attributes))
);
```

Reading color:

```sql
SELECT
    sku,
    json_extract(attributes, '$.color') AS color
FROM product_sqlite;
```

### 35.1. Scalar return values differ from MySQL

For a path returning a scalar, SQLite's `json_extract` typically returns the corresponding SQL value (e.g., TEXT for a JSON string), which is not identical to the JSON-typed value returned by the similarly named function in MySQL.

When porting SQL across DBMSs, inspect **return types** and JSON null/missing behavior.

### 35.2. SQLite JSONB is not PostgreSQL JSONB

SQLite has an internal **JSONB** format in newer versions (starting from SQLite 3.45.0). This is **not the same binary format nor the same operator set** as PostgreSQL JSONB.

Do not copy raw JSONB bytes between the two DBMSs as a directly readable storage format.

### 35.3. Indexing JSON values

SQLite supports **expression indexes** and generated columns in applicable versions. Example expression index:

```sql
CREATE INDEX idx_product_color_sqlite
ON product_sqlite(
    json_extract(attributes, '$.color')
);
```

Effectiveness depends on the query expression, data, statistics, and plan. You can inspect it using `EXPLAIN QUERY PLAN`.

### 35.4. JSON constraints

`CHECK(json_valid(attributes))` prevents invalid JSON strings, but it does not automatically enforce that `size_eu` is numeric or `price` is non-negative. Schema validation and appropriate relational columns are still needed.

---

## 36. Oracle: JSON_VALUE, JSON_TABLE, and schema control

Oracle Database supports JSON functionality; storage can be text, binary, or native JSON type depending on version and design.

Query example:

```sql
SELECT
    sku,
    JSON_VALUE(attributes, '$.color') AS color
FROM products;
```

### 36.1. JSON_TABLE to project JSON into rows and columns

An illustrative skeleton:

```sql
SELECT
    p.sku,
    j.ram_gb
FROM products p,
     JSON_TABLE(
         p.attributes,
         '$'
         COLUMNS (
             ram_gb NUMBER PATH '$.ram_gb'
         )
     ) j
WHERE p.category = 'laptops';
```

`JSON_TABLE` provides a mechanism to map JSON data into relational form as supported by Oracle.

### 36.2. Enforcing validity

For text-based JSON storage and versions, Oracle provides the `IS JSON` constraint and version-dependent validation features. Native JSON in supported versions also has its own rules.

### 36.3. Indexing and search

Oracle provides function-based indexes, JSON search indexes, or specialized options depending on the release. Do not blindly apply PostgreSQL's `USING GIN (attributes)`.

### 36.4. Modeling choices still depend on business rules

Even when the engine offers rich JSON functions, entities with keys, constraints, and cross-table relationships remain easier to manage in the relational model.

---

## 37. Comparison table across DBMSs for semi-structured storage

| Aspect | PostgreSQL | MySQL | SQL Server | SQLite | Oracle |
| --- | --- | --- | --- | --- | --- |
| Common JSON storage type | `JSON`, `JSONB` | `JSON` | JSON strings in many releases; native capability varies in newer versions | TEXT, internal JSONB in supported versions | JSON/text/binary depending on release |
| Reading scalars | `->>`, `#>>` | `JSON_UNQUOTE(JSON_EXTRACT(...))`, supported operators | `JSON_VALUE` | `json_extract` | `JSON_VALUE` |
| Reading objects/arrays | `->`, `#>` and JSONB functions | `JSON_EXTRACT` | `JSON_QUERY`, `OPENJSON` | JSON functions | `JSON_QUERY`, `JSON_TABLE` |
| Containment filtering | `@>` | Dedicated JSON functions | `JSON_VALUE`/`OPENJSON` and expressions | Dedicated JSON functions/queries | JSON_EXISTS and JSON tools |
| Indexing JSON fields | GIN, expression index, generated column | Generated/functional index and other options by version | Computed column/index; JSON index varies by version | Expression index/generated column | Function-based/JSON search index by version |
| Validating JSON | JSON/JSONB types, constraints | Native JSON type | `ISJSON` on string storage | `json_valid` | `IS JSON` or native type by version |
| Notable differences | `JSONB` has dedicated operators/indexes | `JSON_EXTRACT` returns JSON | Functions by JSON path, different metadata/indexes | JSONB incompatible with PostgreSQL | `JSON_TABLE` and version impact heavily |

**There is no single JSON SQL syntax that works identically across all DBMSs.** Concepts like **relational keys, JSON paths, null/missing, casting, and indexing** must still be translated intentionally.

## 38. Choosing a model for common scenarios

### 38.1. User accounts

Fields such as:

```text
user_id, email, password_hash,
created_at, account_status
```

should generally be relational columns with clear constraints, permissions, and queries.

Preferences such as UI theme or dashboard layout can live in JSON if the structure is flexible and needs no cross-table constraints.

**Never place password_hash into JSON that could be returned arbitrarily to clients.**

### 38.2. Multi-category products

- SKU, category, price, stock: relational columns.
- Category-specific specs: JSONB where appropriate.
- Variants with dedicated stock and SKUs: child table.
- Simple tags: JSON array or relational tables depending on search and tag management needs.

### 38.3. Orders and payments

- Order ID, customer, amount, status, timestamp: relational columns.
- Order items: child table.
- Payment gateway response payloads: can keep JSON for auditing/integration, **but** business fields needed for reconciliation and unique constraints must be extracted to proper columns.
- Sensitive card/payment data follows strict compliance policies; never dump raw payloads into uncontrolled JSON.

### 38.4. Event logs or inbound webhooks

- `event_id`, `source`, `received_at`, `event_type`, `processing_status`: relational columns.
- `payload`: JSON to preserve the inbound message as required.
- Frequently filtered/reconciled fields can be extracted into columns.

This is a strong example of a **hybrid model**.

### 38.5. Device telemetry and metrics

Devices may emit varying attribute sets:

```json
{"temperature_c": 28.3, "humidity_pct": 65}
```

```json
{"battery_v": 3.7, "signal_dbm": -74}
```

JSON fits well at the raw ingestion layer. However, metrics requiring averages/percentiles at large scale typically need an analytical schema with explicit types, units, and timestamps.

### 38.6. User preferences

Settings like language, theme, and rows per page can fit well in JSON when rarely joined and subject to flexible changes.

However, **access permissions, roles, and tenant ownership** should be relationally modeled and strictly enforced. Never trust client-modifiable JSON to determine authorization in the system.

---

## 39. Anti-pattern: putting an entire relational record into one giant JSON

A commonly seen design:

```sql
CREATE TABLE everything (
    id BIGINT PRIMARY KEY,
    document JSONB NOT NULL
);
```

storing:

```json
{
  "customer": {"id": 1, "name": "An"},
  "order": {"id": 101, "amount": 1200000},
  "items": [
    {"product_id": 101, "qty": 2},
    {"product_id": 202, "qty": 1}
  ],
  "payment": {
    "status": "PAID"
  }
}
```

It is not always wrong — some document-centric workloads need to preserve full message snapshots. However, for relational sales operations, it complicates:

- Keys and uniqueness.
- Foreign keys.
- Updating individual order items.
- Inventory reconciliation.
- Aggregate reporting.
- Synchronizing changed data.
- Avoiding customer info duplication across orders.
- Field-level authorization.

### 39.1. JSON does not bypass normalization without consequences

If customer names are embedded across thousands of documents, renaming a customer may require updating thousands of documents or accepting them as **historical snapshots**. You must define clearly whether embedded data is:

- An intentionally stale copy.
- A historical value at event time.
- Or current data that must stay synced with the source table.

Without that rule, denormalization easily causes inconsistencies.

### 39.2. Document snapshots are a valid use case

For example, an invoice storing the **shipping address at the time of order** may intentionally snapshot the data instead of joining to the customer's current address.

Even then, you can store `order_id`, `customer_id`, amount, and status in relational columns, while designing the address/invoice snapshot cleanly to meet audit requirements.

---

## 40. Choosing a model by read and write performance

| Workload characteristic | Risk of overusing JSON | Risk of overusing relational columns/tables |
| --- | --- | --- |
| Reading a product by SKU | Easy to end up extracting many fields from JSON | Low risk with core columns |
| Filtering many dynamic attributes | GIN/expression indexes can get complex | May require many sparse columns or multi-JOIN EAV tables |
| Large numeric reporting | Casting, schema drift, missing/null, hard statistics | Multi-table JOINs/aggregations have cost |
| Very frequent updates to one field | May rewrite large JSON documents/rows | Column/child-table updates are cleaner |
| Frequent optional schema changes | JSON is flexible | Repeated migrations |
| Relationships and foreign keys | Hard to enforce via JSON keys | Natural modeling |
| Sparse/unstable data | JSON fits well | Many NULL columns or extension tables |
| Field-level security | Harder to grant per-key permissions | Columns/tables make clearer boundaries |
| Concurrent stock/price changes | Keeping inside large JSON increases row contention | Dedicated columns/tables are easier to manage |
| Strongly typed analytics | Requires validation and casting | Typed columns are advantageous |

### 40.1. Measure with a representative workload

You cannot conclude `JSONB` is slower than relational columns by a fixed factor from architecture alone.

Performance depends on:

- Row count.
- JSON size.
- Index size and type.
- Selectivity.
- Update frequency.
- Parser/extraction overhead.
- Cache, I/O, and CPU.
- Concurrency level.
- DBMS/version and query plan.

Measure `EXPLAIN (ANALYZE, BUFFERS)`, update latency, index size, and write amplification in a representative environment.

### 40.2. Relational columns are not free either

Too many columns, child tables, JOINs, or migrations also carry costs. The goal is a **manageable and efficient model in your business context**, not extremes like "no JSON" or "everything in JSON."

---

## 41. A practical design decision workflow

A workflow you can apply when adding a new attribute to the system.

### Step 1 — Define semantics

For example: `warranty_months` means the product's warranty duration in months, not "warranty marketing text."

Ask:

- What numeric type?
- Can it be null?
- Does every category have it?
- Is the unit months or days?
- Is it versioned by purchase time?

### Step 2 — Define constraints

- Required?
- Must be non-negative?
- Restricted list of valid values?
- Unique?
- References another table?

### Step 3 — Define access patterns

- Display only?
- Equality search?
- Range filtering?
- `ORDER BY`?
- `GROUP BY`?
- JOIN?
- Frequent updates?
- Needed for historical reporting?

### Step 4 — Choose storage

- Relational column.
- Child table.
- JSONB.
- Generated column/expression index.
- Hybrid model.

### Step 5 — Define validation and permissions

- Data type.
- Database constraints.
- Schema version.
- Access permissions.
- Null/missing checks.
- Data normalization.

### Step 6 — Verify with realistic data

- Test queries.
- Test concurrent updates.
- Index plans and storage.
- Backfill/migration if changing models.
- Before/after reconciliation.
- Rollback capability.

### 41.1. Decision flowchart

```mermaid
flowchart TD
    A["A new attribute"] --> B{"Has own keys/relations or multiple independent elements?"}
    B -->|Yes| C["Prefer relational table/child table"]
    B -->|No| D{"Required, stable, needs constraints/heavy queries?"}
    D -->|Yes| E["Prefer relational column"]
    D -->|No| F{"Sparse extension, varies by category?"}
    F -->|Yes| G["Consider JSON/JSONB"]
    F -->|No| H["Re-evaluate contract and workload"]
    G --> I{"Frequently filtered/sorted/aggregated?"}
    I -->|Yes| J["Expression index/generated column or migrate to column"]
    I -->|No| K["Keep JSON with validation and schema version"]
    C --> L["Check FK/UNIQUE and transactions"]
    E --> M["CHECK/NOT NULL/indexes as needed"]
```

This diagram is a **thinking guide**, not an algorithm that automatically decides the right schema for every system.

---

## 42. Practice exercises and solutions

The PostgreSQL exercises use the `lesson_products` table created in section 5. Any exercise that modifies data should be run in a transaction and rolled back to preserve the original state.

### Exercise 1. Count products by category

```sql
SELECT category, COUNT(*) AS n
FROM lesson_products
GROUP BY category
ORDER BY category;
```

**Answer:** furniture=1, laptops=2, shoes=3.

### Exercise 2. Find products priced from 2 million

```sql
SELECT sku, price
FROM lesson_products
WHERE price >= 2000000
ORDER BY price;
```

**Answer:** DESK-120, LAP-14, LAP-16 in ascending price order.

### Exercise 3. Get shoe sizes as numbers

```sql
SELECT
    sku,
    (attributes ->> 'size_eu')::INTEGER AS size_eu
FROM lesson_products
WHERE category = 'shoes'
ORDER BY sku;
```

**Answer:** BOOT-42=42, SNEAK-40=40, SNEAK-42=42.

### Exercise 4. Find waterproof shoes

```sql
SELECT sku
FROM lesson_products
WHERE category = 'shoes'
  AND attributes @> '{"waterproof": true}'::jsonb
ORDER BY sku;
```

**Answer:** BOOT-42 and SNEAK-42.

### Exercise 5. Find black items

```sql
SELECT sku
FROM lesson_products
WHERE attributes @> '{"color": "black"}'::jsonb
ORDER BY sku;
```

**Answer:** BOOT-42, LAP-16, SNEAK-42.

### Exercise 6. Check the tags array

```sql
SELECT sku
FROM lesson_products
WHERE attributes @> '{"tags": ["outdoor"]}'::jsonb
ORDER BY sku;
```

**Answer:** BOOT-42 and SNEAK-42.

### Exercise 7. Read the desk width

```sql
SELECT
    sku,
    (attributes #>> '{dimensions,width_cm}')::INTEGER
        AS width_cm
FROM lesson_products
WHERE category = 'furniture';
```

**Answer:** DESK-120 has `width_cm=120`.

### Exercise 8. Count rows containing the warranty_months key

```sql
SELECT COUNT(*) AS n
FROM lesson_products
WHERE attributes ? 'warranty_months';
```

**Answer:** **3 rows** (BOOT-42, LAP-16, DESK-120), even though DESK-120 has JSON null.

### Exercise 9. Count missing warranty_months keys

```sql
SELECT COUNT(*) AS n
FROM lesson_products
WHERE NOT (attributes ? 'warranty_months');
```

**Answer:** **3 rows** (SNEAK-42, SNEAK-40, LAP-14).

### Exercise 10. Find explicit JSON null

```sql
SELECT sku
FROM lesson_products
WHERE jsonb_typeof(
    attributes -> 'warranty_months'
) = 'null';
```

**Answer:** DESK-120. Distinct from rows missing the key altogether.

### Exercise 11. What happens if using ->> IS NULL?

```sql
SELECT sku
FROM lesson_products
WHERE attributes ->> 'warranty_months' IS NULL
ORDER BY sku;
```

**Answer:** **4 rows**: DESK-120 and the three rows missing the key. `->>` cannot distinguish those two cases when checking `IS NULL` alone.

### Exercise 12. Calculate average laptop RAM

```sql
SELECT
    AVG((attributes ->> 'ram_gb')::NUMERIC)
        AS avg_ram_gb
FROM lesson_products
WHERE category = 'laptops';
```

**Answer:** `(16 + 32) / 2 = 24` GB.

### Exercise 13. Add a descriptive key

```sql
BEGIN;

UPDATE lesson_products
SET attributes = attributes
    || '{"marketing_badge": "new"}'::jsonb
WHERE product_id = 101
RETURNING sku, attributes ->> 'marketing_badge';

ROLLBACK;
```

**Answer:** inside the transaction, `SNEAK-42` has `marketing_badge = new`; after rollback, the original data is preserved.

### Exercise 14. Change color using jsonb_set

```sql
BEGIN;

UPDATE lesson_products
SET attributes = jsonb_set(
    attributes, '{color}', '"navy"'::jsonb, TRUE
)
WHERE product_id = 101
RETURNING sku, attributes ->> 'color';

ROLLBACK;
```

**Answer:** inside the transaction, the color is `navy`.

### Exercise 15. Delete one key without deleting the whole JSON

```sql
BEGIN;

UPDATE lesson_products
SET attributes = attributes - 'warranty_months'
WHERE product_id = 301
RETURNING attributes ? 'warranty_months';

ROLLBACK;
```

**Answer:** returns false; other keys such as `dimensions` remain.

### Exercise 16. Why should price be a column?

**Answer:** Price is core data requiring an exact numeric type, non-negative `CHECK` constraint, range filters, sorting, indexing, and aggregation. Putting price in JSON makes all of these harder to govern.

### Exercise 17. Should tags be stored in JSON or a child table?

**Scenario:** tags are just a few search/display labels without dedicated attributes or permissions.

**Answer:** A JSONB array can be suitable. If tags are centrally managed entities with analytics, permissions, or complex many-to-many relationships, `tags` and `product_tags` tables can be better.

### Exercise 18. Where should variants with separate inventory be stored?

**Scenario:** shoes have a separate SKU, quantity, price, and order history per size.

**Answer:** prefer a relational child table with primary keys, unique constraints, and foreign keys, rather than just a JSON array.

### Exercise 19. Does GIN solve every JSON condition?

**Answer:** No. GIN supports specific operators/JSON paths; numeric range comparisons after casting and sorting may require expression indexes or dedicated typed columns.

### Exercise 20. Will the optimizer use a JSONB index on six rows?

**Answer:** not guaranteed. Seq Scan can be cheaper on very small tables. Measure using `EXPLAIN` and representative data.

### Exercise 21. Design schema validation for shoes

**Requirement:** shoes must have `size_eu` as a JSON number.

```sql
ALTER TABLE lesson_products
ADD CONSTRAINT shoes_size_practice
CHECK (
    category <> 'shoes'
    OR (
        attributes ? 'size_eu'
        AND jsonb_typeof(attributes -> 'size_eu') = 'number'
    )
);
```

**Answer:** combine key existence and type checking to prevent `CHECK` evaluating to UNKNOWN from inadvertently allowing missing keys.

### Exercise 22. Backfill color to a column

```sql
ALTER TABLE lesson_products
ADD COLUMN color TEXT;

UPDATE lesson_products
SET color = attributes ->> 'color';

SELECT COUNT(*) AS mismatches
FROM lesson_products
WHERE color IS DISTINCT FROM attributes ->> 'color';
```

**Answer:** `mismatches = 0` on the sample dataset. In production, coordinate migration and concurrent writers before removing the old key.

### Exercise 23. Why are two sources of truth dangerous?

**Scenario:** column `color='black'` while `attributes.color='white'`.

**Answer:** queries taking different paths return conflicting results. Pick one source of truth or use generated/dual-write mechanisms with reconciliation during the transition period.

### Exercise 24. Does EAV completely replace JSON?

**Answer:** No. EAV works well when attribute metadata is managed as rows, but can struggle with value typing, constraints, and multi-attribute JOINs. JSON fits attribute documents; relational modeling fits keys and strong constraints.

### Exercise 25. Comparing NULL and missing during migration

**Question:** migrating `attributes->>'warranty_months'` to a nullable SQL column. Can you still tell whether it was originally a missing key or JSON null?

**Answer:** no, if you only store a SQL NULL value. Additional metadata or normalization rules are needed if the distinction matters.

### Exercise 26. Do SQL Server and MySQL use @> like PostgreSQL?

**Answer:** Do not apply it mechanically. SQL Server usually uses `JSON_VALUE`/`OPENJSON`; MySQL has `JSON_EXTRACT`/corresponding functions. Operators, return types, and indexes differ.

### Exercise 27. Can SQLite JSONB be read like PostgreSQL JSONB?

**Answer:** No. They are two different internal formats/implementations; SQLite JSONB is not binary-compatible nor does it share PostgreSQL's full operator set.

### Exercise 28. Designing webhook payloads

**Requirement:** receive multiple webhook types with differing structures, needing idempotency by event ID and lookups for failed events.

**Answer:** store unique `event_id`, `source`, `received_at`, and `processing_status` as relational columns; store the JSON payload with appropriate validation, permissions, and retention. Do not hide critical `event_id`/status inside arbitrary payloads.

### Exercise 29. Comparing two update approaches

**Question:** why can resending the whole JSON from the client cause a lost update when two services edit two keys?

**Answer:** a client can overwrite with a stale document. Updating a path inside a single database `UPDATE`, using transactions and version guards, helps manage contention, though real concurrency testing is still required.

### Exercise 30. Choosing a design for a mixed product catalog

**Requirement:** the system has shoes, laptops, and desks; needs price filtering and inventory management, while each group has very different specs.

**Suggested answer:** `sku/category/price/stock_qty` as relational columns; `attributes JSONB` holds category-specific specs with per-category schema checks; variants and relationships needing independent identity use child tables. Extract frequently queried keys into columns/indexes when the workload proves it necessary.

---

## 43. Checklist before deciding to store a field in JSON

Before adding a new key to `attributes`, ask yourself:

1. **Does the field have a common meaning across all rows?**
2. **Is it an identifier key or foreign key?**
3. **Does it need NOT NULL, UNIQUE, CHECK, or cross-table constraints?**
4. **Are there multiple elements with independent lifecycles/keys?**
5. **Is it frequently used in WHERE/GROUP BY/ORDER BY/JOIN?**
6. **Does it involve numeric or temporal range comparisons?**
7. **Are its type and unit stable?**
8. **If the key is missing, does that differ from JSON null?**
9. **Could data mix string/number/boolean types?**
10. **Are there normalization rules for key names and values?**
11. **Is schema validation enforced per category/version?**
12. **Does it contain sensitive data or need field-level permissions?**
13. **How large can the JSON grow?**
14. **Is the attribute updated very frequently?**
15. **Do multiple writers update the document concurrently?**
16. **Have indexes and query plans been evaluated and measured?**
17. **Is history/auditing required?**
18. **Is there a plan to extract it into a column in the future?**
19. **Do all target DBMSs support the required operators/functions?**
20. **Can data be reconciled during migration?**

If many answers lean toward keys, constraints, and core queries, **relational columns/tables** should be prioritized for evaluation.

If many answers indicate sparse, descriptive, and flexibly changing attributes, **JSON** is a fitting candidate with commensurate validation and security.

---

## 44. Summary

| Scenario | Well-founded choice |
| --- | --- |
| SKU, primary key, tenant ID | Relational column with constraints |
| Selling price, stock quantity, order status | Relational column with exact type and CHECK |
| Order with multiple line items | Relational child table with FK |
| Shoes with multiple variants, each with its own stock | `product_variants` table |
| Technical specs varying by product type | JSONB or type-specific extension tables |
| Simple descriptive tags | JSON array may suffice |
| Frequently searched JSON attribute | Expression/GIN index, generated column, or promote to column |
| Multi-format webhook payloads | JSON for payload, relational columns for event ID/status |
| Large JSON data with a few frequently updated keys | Consider splitting columns/tables to reduce write cost |
| Cross-entity constraints needed | Relational tables |
| Missing JSON key and JSON null carry different meanings | Explicit validation/status design |
| Need to change models while system is running | Expand–backfill–switch–contract, with reconciliation |
| Need multi-DBMS support | Abstract queries/validation per dialect, do not copy operators blindly |

**Conclusion:** Relational columns and semi-structured data solve **two different sets of needs**. Relational columns define core data with explicit types, keys, constraints, JOINs, and indexes. JSON/JSONB provides flexibility when attributes are sparse, vary by type, and do not always belong in a fixed schema. A strong model is usually an **intentional hybrid**: use relational structures for identity, money, status, inventory, and cross-entity relationships; use JSON for appropriate extensions; and extract child tables for values with independent lifecycles or keys. Most importantly, evaluate based on **business semantics, integrity, query patterns, update frequency, security, scalability, and migration cost**, rather than personal preference for a single storage format.

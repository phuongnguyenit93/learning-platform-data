# XML: Path Querying and Mapping to Tables by Engine Support

In **Database SQL**, data does not always arrive as normalized rows and columns. Many enterprise systems exchange electronic invoices, orders, reports, configurations, integration payloads, and business messages using **XML (Extensible Markup Language)**. An XML field can contain nested structures, attributes, repeating element lists, and namespaces. When reporting or combining that data with relational tables, we need to know how to **query by path** and **transform XML nodes into SQL rows and columns**.

The central question of this lesson:

> Given an XML document containing multiple orders and multiple order lines, how do we extract the exact required values, turn **each repeating element into one row in the result table**, assign appropriate data types, and handle differences in support across Database Management Systems (DBMS)?

For example, an input document:

```xml
<orders version="1">
  <order id="1001" status="PAID" placed_on="2026-11-01">
    <customer>
      <code>C001</code>
      <name>An &amp; Bình</name>
    </customer>
    <lines>
      <line no="1" sku="BOOK-SQL">
        <quantity>2</quantity>
        <unit_price>120.50</unit_price>
      </line>
      <line no="2" sku="PEN-BLUE">
        <quantity>3</quantity>
        <unit_price>10.00</unit_price>
      </line>
    </lines>
  </order>
  <order id="1002" status="PENDING" placed_on="2026-11-02">
    <customer>
      <code>C002</code>
      <name>Chi</name>
    </customer>
    <lines>
      <line no="1" sku="NOTE-A5">
        <quantity>1</quantity>
        <unit_price>50.00</unit_price>
      </line>
    </lines>
  </order>
</orders>
```

can be transformed into an **order header** table:

| order_id | status | placed_on | customer_code | customer_name |
| ---: | --- | --- | --- | --- |
| 1001 | PAID | 2026-11-01 | C001 | An & Bình |
| 1002 | PENDING | 2026-11-02 | C002 | Chi |

and an **order line** table:

| order_id | line_no | sku | quantity | unit_price |
| ---: | ---: | --- | ---: | ---: |
| 1001 | 1 | BOOK-SQL | 2 | 120.50 |
| 1001 | 2 | PEN-BLUE | 3 | 10.00 |
| 1002 | 1 | NOTE-A5 | 1 | 50.00 |

Key point: **an XML document has a nested tree; relational SQL requires deciding which element level represents "one row."** Turning a monolithic document into a single string is not mapping XML into tables.

## 1. XML Is a Tree, a SQL Table Is a Set of Rows

XML consists of nodes such as **element**, **attribute**, **text**, and in other cases comments, processing instructions, namespaces, and more.

Analyzing a snippet:

```xml
<order id="1001" status="PAID">
  <customer>
    <code>C001</code>
    <name>An &amp; Bình</name>
  </customer>
  <lines>
    <line no="1" sku="BOOK-SQL">
      <quantity>2</quantity>
    </line>
  </lines>
</order>
```

We can view it as a tree:

```text
order                         element
├── @id = "1001"              attribute
├── @status = "PAID"          attribute
├── customer                   element
│   ├── code                  element
│   │   └── "C001"            text
│   └── name                  element
│       └── "An & Bình"       text
└── lines                      element
    └── line                   element
        ├── @no = "1"          attribute
        ├── @sku = "BOOK-SQL"  attribute
        └── quantity           element
            └── "2"            text
```

An **element** can contain child elements and text values; an **attribute** belongs to an element and usually holds short metadata such as an ID, status, or type. Both can be queried.

The `&amp;` notation in XML represents the `&` character; this is **XML escaping**, not corrupted data. Placing a literal `&` directly inside text or an attribute without valid escaping can make the document no longer *well-formed* and cause parsing to fail.

### 1.1. Why Not Use LIKE on XML?

For example:

```sql
-- Do not treat an XML text string as relational structure:
WHERE CAST(payload AS TEXT) LIKE '%status="PAID"%'
```

This string-search approach is error-prone because:

- Attributes can change **order** or use single quotes instead of double quotes.
- Namespaces and prefixes can change.
- The same XML content can have multiple whitespace or escaping representations.
- Text inside a comment or another region can contain a string matching the condition.
- It cannot accurately distinguish which path an `order` element belongs to.
- It is difficult to turn each repeating element into a row and enforce data types.

**To query XML structure, use a parser/XML data type and an appropriate path language** instead of raw string matching.

## 2. Three Distinct Tasks When Processing XML in SQL

It is useful to separate them clearly:

1. **Storing XML:** keeping the raw document or storing a structured representation, typically using an `XML`/`XMLTYPE` type or text depending on the DBMS.
2. **Querying XML:** locating nodes, checking whether an element exists, and extracting values by path.
3. **Mapping XML to relational form:** producing **multiple SQL rows**, each with defined columns and data types that can be joined, grouped with `GROUP BY`, or inserted into target tables.

For example:

```text
XML document
   |
   +-- /orders/order[@status="PAID"]  -> find PAID orders
   |
   +-- /orders/order/@id             -> extract IDs
   |
   +-- XMLTABLE('/orders/order'...)  -> 1 row / order
   |
   +-- XMLTABLE('/orders/order/lines/line'...)
                                       -> 1 row / line
   |
   +-- INSERT INTO normalized tables  -> store true relational tables
```

An `XMLTABLE` query returns a rowset **in the query result**; it **does not automatically create a physical table**. Only when combined with `INSERT INTO ... SELECT ...`, `CREATE TABLE AS ...`, or a similar mechanism is the data persisted into new tables.

## 3. XPath: The Foundational Path Language

**XPath** is a language for expressing paths and conditions over an XML tree. It is especially useful when:

- Selecting repeating elements.
- Selecting attributes.
- Retrieving child nodes.
- Filtering by value or attribute.
- Navigating from the current node to a parent node or child element.

Key expressions applied to the opening XML example:

| XPath | Meaning |
| --- | --- |
| `/orders` | The `orders` element at the document root |
| `/orders/order` | All `order` elements that are direct children of `orders` |
| `/orders/order[1]` | The first `order` in the path context |
| `/orders/order/@id` | The `id` attributes of the orders |
| `/orders/order/customer/name` | The `name` elements under `customer` |
| `/orders/order[@status="PAID"]` | Only `order` elements whose `status` attribute equals `PAID` |
| `/orders/order[quantity > 1]` | Only works when `quantity` is a direct child of `order`; in this example it lives under `line`, so this expression does not fit |
| `/orders/order/lines/line` | Each order line belonging to an order |
| `/orders/order/lines/line[@sku="BOOK-SQL"]` | Order line with the matching SKU |
| `@sku` | The `sku` attribute of the **current node** |
| `quantity` | The `quantity` element that is a direct child of the current node |
| `../@id` | The `id` attribute of the **direct parent**, if the parent has that attribute |
| `../../@id` | The `id` attribute of the **grandparent**, if the structure matches |
| `text()` | Text node at the current level |
| `//line` | Any `line` element at any descendant depth below; convenient for exploration but can be overly broad |

### 3.1. Absolute vs. Relative Paths

- `/orders/order`: starts from the document root.
- `customer/name`: starts from the current **context node** (for example, one `order`).
- `@id`: attribute of the context node.
- `../../@id`: navigates up two levels from the context node.

To map **one SQL row per order**, choose row path `/orders/order`, then column paths such as `@id` and `customer/code`.

To map **one SQL row per line**, choose row path `/orders/order/lines/line`, then column paths such as `@no`, `@sku`, `quantity`, `unit_price`, and `../../@id` to retrieve the parent order ID according to the sample structure.

### 3.2. Filter Predicates on Nodes

For example:

```xpath
/orders/order[@status="PAID"]
```

finds only orders carrying the `PAID` status attribute. Do not confuse this with:

```xpath
/orders/order/status="PAID"
```

for selecting order nodes: depending on the context and XPath version, a comparison expression can return a **boolean** rather than a node-set of orders.

Writing the predicate directly on the node being selected makes the intent clearer.

## 4. XPath Is Not Identical to XQuery

Two names commonly appear in DBMS documentation:

- **XPath:** queries and selects nodes by path, conditional expressions, and a set of functions.
- **XQuery:** a more expressive XML query language that supports constructing XML results and complex expressions, including *FLWOR* clauses (`for`, `let`, `where`, `order by`, `return`) in supporting implementations.

DBMS implementations do not offer identical support:

- PostgreSQL provides `xpath`, `XMLEXISTS`, and `XMLTABLE` with an expression level based on **XPath 1.0** for those features; it is not a full XQuery engine.
- SQL Server supports a subset of **XQuery** through methods on the `xml` data type, such as `nodes()`, `value()`, `exist()`, and `query()`, with its own constraints.
- Oracle offers a rich SQL/XML feature set including `XMLTABLE`, `XMLQUERY`, and `XMLTYPE`, and supports XQuery in appropriate contexts.

Do not copy a complex XQuery expression from Oracle into PostgreSQL `xpath()` and expect it to run verbatim. **Basic XPath paths are conceptually quite similar; the full language and SQL embedding syntax vary significantly.**

## 5. Value Categories: Missing Element, Empty Element, SQL NULL

Consider three XML snippets:

```xml
<customer>
  <name>An</name>
</customer>
```

```xml
<customer>
  <name/>
</customer>
```

```xml
<customer>
</customer>
```

Structurally:

1. First case: element `name` exists and has text "An".
2. Second case: element `name` exists but is empty.
3. Third case: **there is no `name` element**.

When mapped to a SQL column, you may see:

- The string `'An'`.
- The empty string `''` or another representation depending on the DBMS, data type, and extraction method.
- `NULL` when the path produces no matching value.

**Do not assume "missing" and "empty" are always treated the same.** Some DBMSs, such as Oracle for commonly used character string types, treat empty strings as `NULL`, introducing further differences. In XML, an element with `xsi:nil="true"` also carries schema-defined meaning; **do not assume every XML parser automatically converts it to SQL NULL** without proper mapping or validation.

When designing ETL, decide on policies explicitly:

| Scenario | Example | Policy to Define |
| --- | --- | --- |
| Missing `customer/code` | Element absent | Reject, apply fallback, or allow SQL NULL? |
| Empty `<code/>` | Element exists, text is empty | Is an empty string valid? |
| `<quantity>abc</quantity>` | Value exists but cannot cast to `INTEGER` | Fail data validation or route to error table? |
| Two `<code>` elements under one customer | Path returns multiple values | Take the first under contract or reject as ambiguous? |
| Missing `status` attribute | `<order id="...">` | Use business `DEFAULT`, `NULL`, or error? |

If collapsing all of these cases into a single `NULL` loses information, the pipeline will struggle to distinguish source errors from valid optional fields.

## 6. One-to-Many Mapping: Choosing the Right Row Granularity

This is the step that determines the output.

One XML order can contain multiple lines:

```text
/orders/order                  -> order header level
/orders/order/lines/line       -> order line level
```

If generating one SQL row per **order**:

| order_id | customer_code | status |
| ---: | --- | --- |
| 1001 | C001 | PAID |
| 1002 | C002 | PENDING |

If generating one SQL row per **line**:

| order_id | line_no | sku |
| ---: | ---: | --- |
| 1001 | 1 | BOOK-SQL |
| 1001 | 2 | PEN-BLUE |
| 1002 | 1 | NOTE-A5 |

Each row path defines a different **unit of row granularity**. Do not dump all lines into a single text column and consider the document relationally mapped. Keeping the raw XML fragment as semi-structured data can be reasonable in certain cases, but that serves a different goal.

### 6.1. Mapping Independent Repeating Elements Can Multiply Rows

If you flatten two independent child lists at the same time:

```xml
<order>
  <lines>
    <line .../>
    <line .../>
  </lines>
  <discounts>
    <discount .../>
    <discount .../>
    <discount .../>
  </discounts>
</order>
```

a join between the two unnested lists can produce **2 × 3 = 6 rows** for a single order. This is row multiplication in a one-to-many-to-many relationship, **not an XPath bug**.

When you need both lines and discounts, you should normally create **two child tables**, each carrying `order_id`, rather than joining them directly and accidentally double-counting revenue.

## 7. XML Data Types and Storage by DBMS

| DBMS | Typical Support | Notes |
| --- | --- | --- |
| PostgreSQL | `xml` type, `XMLPARSE`, `xpath`, `XMLEXISTS`, `XMLTABLE` | XML path expressions in these features use XPath 1.0 capabilities; no full XQuery like Oracle |
| Oracle Database | `XMLTYPE`, `XMLTABLE`, `XMLQUERY`, and XML DB features | Rich SQL/XML and XQuery support; XML storage/indexing depends on version and configuration |
| SQL Server | `xml` type, `.nodes()`, `.value()`, `.exist()`, `.query()` methods | Uses an XQuery subset; supports typed XML and XML indexes where applicable |
| MySQL 8.x | No common native SQL/XML `XMLTABLE` equivalent like PostgreSQL/Oracle | Typically processed outside the DB or stored as text; legacy XML functions have changed |
| MariaDB | Provides XML extraction functions such as `EXTRACTVALUE()` in supported versions | Mainly for extracting values; does not mean standard `XMLTABLE` row unnesting is supported |
| SQLite | No built-in native SQL `XML`/XPath/`XMLTABLE` type | Can be processed in application code or via custom extensions |

**Always verify the actual version and capabilities of your running engine.** Just because a system speaks "SQL" does not mean it has `XMLTABLE`, and two DBMSs sharing `XMLTABLE` syntax do not necessarily share identical XQuery, namespace, typing, or indexing features.

## 8. PostgreSQL: XMLPARSE, XML, and Well-Formedness

In PostgreSQL:

```sql
SELECT XMLPARSE(DOCUMENT
    '<root><item id="1">A</item></root>'
) AS document_xml;
```

`XMLPARSE(DOCUMENT ...)` requires the text to form a structurally valid **XML document**, normally with a single root element.

Compare:

```sql
-- Valid as XML content/fragment, but not a document
-- with a single root element:
SELECT XMLPARSE(CONTENT
    '<a>1</a><b>2</b>'
) AS xml_fragment;
```

**DOCUMENT** and **CONTENT** are not the same. Some operations such as `XMLTABLE` require an appropriate document expression. When incoming data is a fragment, decide whether to wrap it in a root element or process it using supported operations rather than assuming every row path works as a document.

### 8.1. Well-Formed XML Does Not Equal Business Validity

`XMLPARSE` confirms that the document can be parsed; it does not automatically guarantee that:

- `@id` is a positive integer.
- `@status` is in the allowed status list.
- `quantity > 0`.
- Every order has at least one line.
- The SKU exists in the product catalog.
- The document conforms to a partner's XSD contract.

PostgreSQL does not automatically provide full XML Schema (XSD) validation simply by declaring a regular `xml` column. If XSD validation is needed, it is typically performed in the application, pipeline, or a dedicated environment-appropriate validator.

Combining **XML validation** at ingestion with **SQL constraints** on target tables prevents data that is "valid XML" yet invalid for the business domain.

## 9. Creating a PostgreSQL Dataset for Hands-On Practice

The main examples in this lesson use a dedicated `sql368` schema in a **learning database**. They demonstrate XML containing orders and lines, path extraction, unnesting, and loading into relational tables.

### 9.1. Creating the Schema and XML Staging Table

```sql
CREATE SCHEMA sql368;

CREATE TABLE sql368.import_batches (
    batch_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_name TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload XML NOT NULL
);
```

This is a **staging table**: it stores the raw XML alongside source metadata and receipt timestamp. Retaining the original XML is useful for auditing and replaying parsing logic, provided appropriate sensitive-data, retention, and access-control policies are enforced. Not every system should store raw XML forever.

### 9.2. Inserting a Document with Two Orders and Three Lines

```sql
INSERT INTO sql368.import_batches (source_name, payload)
VALUES (
    'partner-demo',
    XMLPARSE(DOCUMENT
'<orders version="1">
  <order id="1001" status="PAID" placed_on="2026-11-01">
    <customer>
      <code>C001</code>
      <name>An &amp; Bình</name>
    </customer>
    <lines>
      <line no="1" sku="BOOK-SQL">
        <quantity>2</quantity>
        <unit_price>120.50</unit_price>
      </line>
      <line no="2" sku="PEN-BLUE">
        <quantity>3</quantity>
        <unit_price>10.00</unit_price>
      </line>
    </lines>
  </order>
  <order id="1002" status="PENDING" placed_on="2026-11-02">
    <customer>
      <code>C002</code>
      <name>Chi</name>
    </customer>
    <lines>
      <line no="1" sku="NOTE-A5">
        <quantity>1</quantity>
        <unit_price>50.00</unit_price>
      </line>
    </lines>
  </order>
</orders>'
    )
);
```

Because the lab inserts **one new batch into an empty schema**, the generated `batch_id` is usually `1`; verify to be sure:

```sql
SELECT
    batch_id,
    source_name,
    received_at,
    XMLISDOCUMENT(payload) AS is_document
FROM sql368.import_batches;
```

`XMLISDOCUMENT` in PostgreSQL checks whether an `xml` value is a proper document. Expect one row with `is_document = true`.

To make the SQL snippets below easy to copy, subsequent examples filter `WHERE b.batch_id = 1`. If you run the insert multiple times and get an ID other than `1`, **replace `1` with the actual ID** returned by the check query; do not silently process all batches together and duplicate orders.

## 10. PostgreSQL: What Does xpath() Return?

PostgreSQL provides the function:

```sql
xpath(xpath_expression, xml_value [, namespace_mapping])
```

Its result is an **`xml[]` array** containing the values or nodes matching the expression; it does not automatically become a one-row-per-node table.

Example:

```sql
SELECT
    b.batch_id,
    xpath('/orders/order/@id', b.payload) AS order_ids
FROM sql368.import_batches AS b
WHERE b.batch_id = 1;
```

The output displays an XML array containing the IDs of both orders. Exact array and node formatting depends on the client.

### 10.1. Extracting a Single Value

```sql
SELECT
    xpath('/orders/order[1]/@id', b.payload) AS first_order_id_nodes
FROM sql368.import_batches AS b
WHERE b.batch_id = 1;
```

This is still an **XML array**, not a `BIGINT`. You can index into the array and cast carefully, though how attributes or text serialize from `xml` does not always fit every path cleanly. When the goal is a row with typed columns like `BIGINT`, `DATE`, and `NUMERIC`, **`XMLTABLE` is usually the clearer tool**.

### 10.2. Empty XPath Results

If a path matches no element or attribute, `xpath` generally returns an **empty array**, which differs from SQL `NULL` and differs from an `XMLTABLE` row with `NULL` columns.

When writing ETL, do not assume an "empty array" always means "no source data": sometimes the path itself is wrong or a namespace has not been declared.

## 11. PostgreSQL: XMLEXISTS to Check Whether Matching Nodes Exist

If you only need to know whether a document contains a `PAID` order:

```sql
SELECT
    b.batch_id,
    XMLEXISTS(
        '/orders/order[@status="PAID"]'
        PASSING BY REF b.payload
    ) AS has_paid_order
FROM sql368.import_batches AS b
WHERE b.batch_id = 1;
```

Expect `has_paid_order = true` because order 1001 has `status="PAID"`.

It can also be used in `WHERE`:

```sql
SELECT b.batch_id, b.source_name
FROM sql368.import_batches AS b
WHERE XMLEXISTS(
    '/orders/order[@status="PAID"]'
    PASSING BY REF b.payload
);
```

**`XMLEXISTS` does not return the `PAID` orders as SQL rows.** It returns a boolean indicating existence/condition satisfaction in the XML. To extract individual orders, use `XMLTABLE` or a corresponding unnesting mechanism.

### 11.1. Fixed Paths vs. Wildcards

`/orders/order[@status="PAID"]` specifies the expected structure explicitly.

`//order[@status="PAID"]` searches for `order` at any depth in the document and can accidentally match orders inside metadata, archived copies, or unintended structures. `//` is handy when exploring unfamiliar XML, but should not replace explicit paths in ETL contracts once the schema is known.

## 12. PostgreSQL: XMLTABLE — One Row per Order

This is the core pattern.

```sql
SELECT
    b.batch_id,
    x.order_id,
    x.status,
    x.placed_on,
    x.customer_code,
    x.customer_name
FROM sql368.import_batches AS b
CROSS JOIN LATERAL XMLTABLE(
    '/orders/order'
    PASSING b.payload
    COLUMNS
        order_id BIGINT PATH '@id',
        status TEXT PATH '@status',
        placed_on DATE PATH '@placed_on',
        customer_code TEXT PATH 'customer/code',
        customer_name TEXT PATH 'customer/name'
) AS x
WHERE b.batch_id = 1
ORDER BY x.order_id;
```

Step-by-step explanation:

1. `sql368.import_batches AS b` represents **each XML batch**.
2. `XMLTABLE('/orders/order' ...)` locates every `order` element in the batch's document.
3. Each `order` matching the row path becomes **one SQL row**.
4. `COLUMNS` defines **SQL column names, SQL column types, and XPath expressions relative to the current order**.
5. `@id` reads the order's `id` attribute and converts it to `BIGINT`.
6. `@status` reads the status, and `@placed_on` is cast to `DATE`.
7. `customer/code` and `customer/name` extract child elements.
8. `CROSS JOIN LATERAL` lets `XMLTABLE` reference `b.payload` from the current batch row and join the unnested rows with the outer relation.
9. `WHERE b.batch_id = 1` restricts parsing to only the required batch.
10. `ORDER BY` establishes output order; never rely solely on physical or node order without an explicit ordering requirement.

Result:

| batch_id | order_id | status | placed_on | customer_code | customer_name |
| ---: | ---: | --- | --- | --- | --- |
| 1 | 1001 | PAID | 2026-11-01 | C001 | An & Bình |
| 1 | 1002 | PENDING | 2026-11-02 | C002 | Chi |

**Important:** there is no `INSERT` or `CREATE TABLE AS` here; the result is only a **transient query relation in a `SELECT`**. The source XML is unmodified, and physical header/line tables have not been populated yet.

## 13. XMLTABLE: Distinguishing Row Path from Column Path

The two kinds of XPath in the previous query have separate responsibilities:

| Position | Example | Effect |
| --- | --- | --- |
| **Row expression** | `'/orders/order'` | Determines the number of **rows** returned |
| **Column expression** | `'@id'` | Extracts the value for one **column** of each row |
| **Column expression** | `'customer/code'` | Walks from the current order node to a child element |
| **Column expression** | `'customer/name'` | Extracts customer name inside the current order |
| **Column type** | `BIGINT` / `DATE` | Requests conversion of the XML value to a relational type |

If the row path is wrong:

```sql
XMLTABLE(
    '/orders/items/item'
    PASSING b.payload
    COLUMNS order_id BIGINT PATH '@id'
)
```

no order rows are returned because the lab document has no `/orders/items/item` path.

If the row path is right but a column path is wrong:

```sql
XMLTABLE(
    '/orders/order'
    PASSING b.payload
    COLUMNS customer_code TEXT PATH 'customer/customer_id'
)
```

you still get **two rows** because there are two orders, while `customer_code` becomes **`NULL`** since no `customer_id` element exists in the XML.

**Separate "zero rows" errors from "rows present with missing columns" errors.** This is the single most important debugging skill when working with `XMLTABLE`.

## 14. XMLTABLE: Mapping Repeating Order Lines

To get **one SQL row per `line`**, change the row path to:

```xpath
/orders/order/lines/line
```

PostgreSQL query:

```sql
SELECT
    b.batch_id,
    x.order_id,
    x.line_no,
    x.sku,
    x.quantity,
    x.unit_price,
    (x.quantity * x.unit_price) AS line_amount
FROM sql368.import_batches AS b
CROSS JOIN LATERAL XMLTABLE(
    '/orders/order/lines/line'
    PASSING b.payload
    COLUMNS
        order_id BIGINT PATH '../../@id',
        line_no INTEGER PATH '@no',
        sku TEXT PATH '@sku',
        quantity INTEGER PATH 'quantity',
        unit_price NUMERIC(12,2) PATH 'unit_price'
) AS x
WHERE b.batch_id = 1
ORDER BY x.order_id, x.line_no;
```

At the current `line` node:

```text
line                     <-- context node
  ..  = lines            <-- parent
  ../.. = order          <-- grandparent
  ../../@id              <-- order's ID
```

Thus `../../@id` fetches the ID of the enclosing order, not an attribute on `line`.

Result:

| batch_id | order_id | line_no | sku | quantity | unit_price | line_amount |
| ---: | ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 1001 | 1 | BOOK-SQL | 2 | 120.50 | 241.00 |
| 1 | 1001 | 2 | PEN-BLUE | 3 | 10.00 | 30.00 |
| 1 | 1002 | 1 | NOTE-A5 | 1 | 50.00 | 50.00 |

Per-order totals, multiplying `quantity × unit_price` only:

- Order 1001: `241.00 + 30.00 = 271.00`.
- Order 1002: `50.00`.

### 14.1. Update Parent Paths When XML Structure Changes

If a partner changes XML from `order/lines/line` to `order/line`, the path `../../@id` now climbs too many parent levels. XPath expressions must follow the **actual XML structure**, not a fixed trick copied across documents.

In larger ETL pipelines, you can separate header extraction and line extraction using parent context via `LATERAL` or nested node contexts supported by the DBMS to reduce reliance on fragile `../..` hops.

## 15. XMLTABLE: FOR ORDINALITY Is Not a Business ID

Some XML documents omit a `no` attribute on each line. You may need a sequence number reflecting the **element's position in the result**.

PostgreSQL `XMLTABLE` supports:

```sql
SELECT
    x.document_position,
    x.order_id,
    x.status
FROM sql368.import_batches AS b
CROSS JOIN LATERAL XMLTABLE(
    '/orders/order'
    PASSING b.payload
    COLUMNS
        document_position FOR ORDINALITY,
        order_id BIGINT PATH '@id',
        status TEXT PATH '@status'
) AS x
WHERE b.batch_id = 1
ORDER BY x.document_position;
```

Result:

| document_position | order_id | status |
| ---: | ---: | --- |
| 1 | 1001 | PAID |
| 2 | 1002 | PENDING |

`FOR ORDINALITY` numbers the rows **in the order nodes are returned by the row expression** within a single evaluation, starting at `1` in PostgreSQL `XMLTABLE`.

**Do not confuse ordinal position with a business key.** If the partner reorders two orders inside the XML, `document_position` changes while `order_id` remains `1001`/`1002`. In target tables, relational keys should use meaningful, stable identifiers rather than using document ordinal position as a system-wide primary key unless explicitly warranted.

Ordinals are useful for:

- Preserving order within a single batch.
- Recording the row position where a parse or validation error occurred.
- Generating temporary line numbers when XML omits them.
- Reconciling rows against the source document.

## 16. From XMLTABLE to JOIN, WHERE, and GROUP BY

Once the data becomes typed SQL columns, standard relational operators apply.

### 16.1. Fetching Lines Only for PAID Orders

```sql
WITH headers AS (
    SELECT x.order_id, x.status
    FROM sql368.import_batches AS b
    CROSS JOIN LATERAL XMLTABLE(
        '/orders/order'
        PASSING b.payload
        COLUMNS
            order_id BIGINT PATH '@id',
            status TEXT PATH '@status'
    ) AS x
    WHERE b.batch_id = 1
),
lines AS (
    SELECT
        x.order_id, x.line_no, x.sku,
        x.quantity, x.unit_price
    FROM sql368.import_batches AS b
    CROSS JOIN LATERAL XMLTABLE(
        '/orders/order/lines/line'
        PASSING b.payload
        COLUMNS
            order_id BIGINT PATH '../../@id',
            line_no INTEGER PATH '@no',
            sku TEXT PATH '@sku',
            quantity INTEGER PATH 'quantity',
            unit_price NUMERIC(12,2) PATH 'unit_price'
    ) AS x
    WHERE b.batch_id = 1
)
SELECT
    h.order_id,
    l.line_no,
    l.sku,
    l.quantity,
    l.unit_price
FROM headers AS h
JOIN lines AS l
  ON l.order_id = h.order_id
WHERE h.status = 'PAID'
ORDER BY h.order_id, l.line_no;
```

Only the two lines for order 1001 remain. **The `PAID` filter lives at the order-header level**, while lines are joined by `order_id`.

### 16.2. Aggregating Amounts from XML Lines

```sql
WITH lines AS (
    SELECT
        x.order_id,
        x.quantity,
        x.unit_price
    FROM sql368.import_batches AS b
    CROSS JOIN LATERAL XMLTABLE(
        '/orders/order/lines/line'
        PASSING b.payload
        COLUMNS
            order_id BIGINT PATH '../../@id',
            quantity INTEGER PATH 'quantity',
            unit_price NUMERIC(12,2) PATH 'unit_price'
    ) AS x
    WHERE b.batch_id = 1
)
SELECT
    order_id,
    COUNT(*) AS line_count,
    SUM(quantity * unit_price) AS subtotal
FROM lines
GROUP BY order_id
ORDER BY order_id;
```

Result:

| order_id | line_count | subtotal |
| ---: | ---: | ---: |
| 1001 | 2 | 271.00 |
| 1002 | 1 | 50.00 |

Calculating `SUM` this way avoids writing XPath functions to sum nodes manually. `XMLTABLE` **converts the structure to a relation**, and ordinary SQL handles the aggregation.

## 17. XMLTABLE: Type Conversion and Casting Errors

At the text layer, XML data might look like:

```xml
<quantity>2</quantity>
<unit_price>120.50</unit_price>
<placed_on>2026-11-01</placed_on>
```

When declaring:

```sql
quantity INTEGER PATH 'quantity',
unit_price NUMERIC(12,2) PATH 'unit_price',
placed_on DATE PATH '@placed_on'
```

the DBMS must convert extracted values into the target SQL types.

What happens if the payload contains:

```xml
<quantity>two</quantity>
```

or:

```xml
<placed_on>tomorrow</placed_on>
```

In PostgreSQL, an invalid type conversion usually raises a **query error**; never assume `XMLTABLE` silently skips the node and returns `NULL`.

### 17.1. Enforcing Type Control at the Right Layer

Common strategies:

1. **Validate XML/XSD before casting** using a safely configured parser/validator.
2. **Extract values as `TEXT` first**, then validate explicitly before casting to `INTEGER`, `NUMERIC`, or `DATE`.
3. Route bad source records to an **error staging table** with batch ID and node position.
4. Use constraints on target tables to enforce domain rules such as `quantity > 0`.
5. Define explicitly whether ETL is **all-or-nothing** or allows valid records to proceed.

### 17.2. NUMERIC for Monetary Amounts

In the example, `unit_price NUMERIC(12,2)` fits prices with two decimal places. Avoid `FLOAT` for money when exact decimal representation is required. Still, verify:

- Numbers too large for the declared precision.
- Values with extra decimal places that may round according to target-type rules.
- Whether negative or zero prices are valid.
- Currency and tax fields that are not yet represented.

`XMLTABLE` handles **data conversion**, not all financial business rules automatically.

## 18. Missing Paths, DEFAULT, and NOT NULL in XMLTABLE

In PostgreSQL, `XMLTABLE` columns can include `DEFAULT` or `NOT NULL` clauses according to supported SQL/XML syntax.

Illustrative example:

```sql
SELECT
    x.order_id,
    x.status
FROM sql368.import_batches AS b
CROSS JOIN LATERAL XMLTABLE(
    '/orders/order'
    PASSING b.payload
    COLUMNS
        order_id BIGINT PATH '@id' NOT NULL,
        status TEXT PATH '@status' DEFAULT 'UNKNOWN'
) AS x
WHERE b.batch_id = 1;
```

Meaning:

- If XML omits `@id` and the mapping specifies `NOT NULL`, the query will not silently produce a `NULL` ID.
- If `@status` is missing, the column can fall back to `'UNKNOWN'` using the default expression when supported and appropriate.

**Do not use `DEFAULT` to mask invalid data.** When `status` is a required partner field with a strict enum, you may need to reject the entire batch instead of silently turning a missing status into `'UNKNOWN'`. Business-required fields need explicit validation policies.

### 18.1. Multiple Matching Nodes for One Column Path

If an order contains:

```xml
<customer>
  <code>C001</code>
  <code>C099</code>
</customer>
```

then `PATH 'customer/code'` matches multiple nodes. When a column expects a scalar such as `TEXT`, behavior can error or vary by engine. Do not arbitrarily take the first value without a data contract.

If the document legitimately allows multiple codes, decide whether **each code becomes its own row**, or define a clear rule for "primary code." When only one code is permitted, XSD/validation or uniqueness checks in the pipeline are more appropriate.

## 19. XML Namespaces: Why a Seemingly Right XPath Returns Zero Rows

XML can use namespaces:

```xml
<orders xmlns="urn:demo:orders">
  <order id="1001">
    <customer>
      <code>C001</code>
    </customer>
  </order>
</orders>
```

Human eyes see `<orders>` and `<order>`, yet these elements belong to the **namespace URI `urn:demo:orders`**. An XPath without a namespace binding:

```xpath
/orders/order
```

may match zero nodes because it looks for **elements in no namespace**, not elements in the URI above.

### 19.1. Using a Prefix in Queries Even When XML Uses a Default Namespace

PostgreSQL `XMLTABLE`:

```sql
SELECT x.order_id, x.customer_code
FROM XMLTABLE(
    XMLNAMESPACES(
        'urn:demo:orders' AS d
    ),
    '/d:orders/d:order'
    PASSING XMLPARSE(DOCUMENT
'<orders xmlns="urn:demo:orders">
  <order id="1001">
    <customer><code>C001</code></customer>
  </order>
</orders>'
    )
    COLUMNS
        order_id BIGINT PATH '@id',
        customer_code TEXT PATH 'd:customer/d:code'
) AS x;
```

In the query, `d` is a **prefix declared by the XPath author**. It does not need to match any prefix in the XML file; what must match is the **namespace URI**.

Specifically, in XML with a **default namespace**, **unprefixed elements** belong to the default namespace, whereas **unprefixed attributes** like `id="1001"` generally **do not belong to the default namespace**. Therefore, use `@id`, not `@d:id`, unless the attribute is explicitly declared with its own namespace.

### 19.2. Namespace Array in PostgreSQL xpath()

Example:

```sql
SELECT xpath(
    '/d:orders/d:order/@id',
    XMLPARSE(DOCUMENT
        '<orders xmlns="urn:demo:orders"><order id="1001"/></orders>'
    ),
    ARRAY[
        ARRAY['d', 'urn:demo:orders']
    ]
) AS ids;
```

The third parameter supplies the prefix-to-URI mapping for `xpath()`; it does not alter the source XML document.

**Debug namespaces before rewriting an entire row path.** When the document clearly has the expected root and elements yet `XMLTABLE` returns zero rows, missing namespace mapping is one of the most common culprits.

## 20. Namespace Prefix vs. URI Are Two Different Things

These two documents can represent elements in the exact same namespace:

```xml
<a:orders xmlns:a="urn:demo:orders">
  <a:order id="1001"/>
</a:orders>
```

and:

```xml
<x:orders xmlns:x="urn:demo:orders">
  <x:order id="1001"/>
</x:orders>
```

Prefixes like `a` or `x` are merely local shorthand inside the document. Under XML namespaces, an element name's identity depends on its **namespace URI and local name**, not just the literal prefix string.

Hence your XPath should bind a prefix to the URI:

```xpath
/d:orders/d:order
```

where `d` maps to `urn:demo:orders`, instead of trying to match literal `<a:order>` text.

### 20.1. Risky "Namespace-Bypass" Workarounds

Some people write XPath like:

```xpath
//*[local-name()="order"]
```

to match every element named `order` regardless of namespace. While handy during ad-hoc exploration, it **loses namespace distinction**: an `order` element from a completely different namespace will still match, even if its business semantics differ.

For stable data contracts, **declaring the exact namespace URI** is safer and easier to maintain.

## 21. Persisting to Relational Tables: Design Targets Before INSERT

`XMLTABLE` yields a transient query result; if you want long-term relational querying or frequent joins with other tables, define target tables.

```sql
CREATE TABLE sql368.order_headers (
    order_id BIGINT PRIMARY KEY,
    batch_id BIGINT NOT NULL
        REFERENCES sql368.import_batches(batch_id),
    status TEXT NOT NULL
        CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    placed_on DATE NOT NULL,
    customer_code TEXT NOT NULL,
    customer_name TEXT NOT NULL
);

CREATE TABLE sql368.order_lines (
    order_id BIGINT NOT NULL
        REFERENCES sql368.order_headers(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Why keep both the XML source and relational tables?

- **Raw XML copy:** supports source reconciliation, mapping re-verification, debugging, and certain audit/retention requirements.
- **Relational tables:** provide primary keys, foreign keys, typed columns, `CHECK` constraints, indexes, and standard reporting queries.

You do not necessarily keep raw XML indefinitely. If the payload contains personal data, define read permissions, retention periods, and deletion policies per organizational requirements.

### 21.1. Choosing Keys Carefully

In this lab, `order_id` is assumed **globally unique**. In production, if multiple partners can issue conflicting order ID `1001`, the target key should include `source_system` or `batch`/`tenant` based on stable identity rather than forcing distinct source systems into colliding primary keys.

For order lines, `(order_id, line_no)` is a reasonable composite key if `line_no` is stable within an order. Do not use XML position as a durable identifier if element ordering can shift without contractual guarantees.

## 22. Loading Headers and Lines in the Same Transaction

Load **order headers first**, then **order lines** to satisfy the foreign key.

```sql
BEGIN;

INSERT INTO sql368.order_headers (
    order_id,
    batch_id,
    status,
    placed_on,
    customer_code,
    customer_name
)
SELECT
    x.order_id,
    b.batch_id,
    x.status,
    x.placed_on,
    x.customer_code,
    x.customer_name
FROM sql368.import_batches AS b
CROSS JOIN LATERAL XMLTABLE(
    '/orders/order'
    PASSING b.payload
    COLUMNS
        order_id BIGINT PATH '@id',
        status TEXT PATH '@status',
        placed_on DATE PATH '@placed_on',
        customer_code TEXT PATH 'customer/code',
        customer_name TEXT PATH 'customer/name'
) AS x
WHERE b.batch_id = 1;

INSERT INTO sql368.order_lines (
    order_id,
    line_no,
    sku,
    quantity,
    unit_price
)
SELECT
    x.order_id,
    x.line_no,
    x.sku,
    x.quantity,
    x.unit_price
FROM sql368.import_batches AS b
CROSS JOIN LATERAL XMLTABLE(
    '/orders/order/lines/line'
    PASSING b.payload
    COLUMNS
        order_id BIGINT PATH '../../@id',
        line_no INTEGER PATH '@no',
        sku TEXT PATH '@sku',
        quantity INTEGER PATH 'quantity',
        unit_price NUMERIC(12,2) PATH 'unit_price'
) AS x
WHERE b.batch_id = 1;

COMMIT;
```

With the sample dataset:

- `order_headers` has **2** rows.
- `order_lines` has **3** rows.
- All foreign-key references from lines to headers are valid.

**Transactions provide atomicity in this load pattern**: if the second step fails and is not intentionally skipped, the caller must `ROLLBACK` so headers are not persisted without their lines. In PostgreSQL, after an error inside an explicit transaction, subsequent statements cannot proceed normally until the transaction is rolled back or recovered via savepoint. Never attempt to `COMMIT` as though the import succeeded.

### 22.1. Verifying the Loaded Data

```sql
SELECT
    h.order_id,
    h.status,
    h.customer_code,
    h.customer_name,
    l.line_no,
    l.sku,
    l.quantity,
    l.unit_price
FROM sql368.order_headers AS h
JOIN sql368.order_lines AS l
  ON l.order_id = h.order_id
ORDER BY h.order_id, l.line_no;
```

The join returns 3 rows. Order 1001 appears twice in the joined output because it has **two lines**, not because `XMLTABLE` duplicated data.

Aggregation:

```sql
SELECT
    h.order_id,
    h.status,
    COUNT(l.line_no) AS line_count,
    SUM(l.quantity * l.unit_price) AS subtotal
FROM sql368.order_headers AS h
LEFT JOIN sql368.order_lines AS l
  ON l.order_id = h.order_id
GROUP BY h.order_id, h.status
ORDER BY h.order_id;
```

For an order with zero lines, `SUM` can be `NULL`; if reports require `0`, use `COALESCE(SUM(...), 0)` per business definition.

## 23. Error Handling When Loading XML

In real pipelines, distinguish **structural errors**, **type-conversion errors**, and **constraint errors**.

| Category | Example | Handling Strategy |
| --- | --- | --- |
| Non-well-formed XML | Missing closing tag, unescaped `&` | Reject parse; ask sender to fix document |
| Row path mismatch | Document uses a different namespace | Check XML contract and namespace mapping |
| Missing required node | Order lacks `@id` | Reject or record specific source error |
| Casting failure | `<quantity>two</quantity>` | Do not force into `INTEGER`; inspect source payload |
| Invalid value domain | Quantity = -1 | `CHECK(quantity > 0)` blocks at target |
| Invalid reference | Line references non-existent order | FK constraint blocks |
| Duplicate key | Re-loading same order ID | PK/UNIQUE blocks; requires idempotency handling |
| Inconsistent payload counts | Header states 2 lines but only 1 exists | Custom validation rule |
| Oversized XML | File size or node count exceeds limits | Enforce resource limits; consider streaming ETL |
| Duplicate XML identifier | Two identical `@id` values in one batch | Target key or validation rejects |

### 23.1. Do Not "Silently Ignore" Errors During Ingestion

If using `ON CONFLICT DO NOTHING` in PostgreSQL to avoid duplicate-key errors, ask:

- Is the incoming payload genuinely **identical data** to what was already loaded?
- If the `order_id` matches but the amount differs, does skipping silently drop an important update?
- What happens if headers are skipped while lines still get inserted?
- Should the batch be treated as an **idempotent retry**, an **update**, or a **conflict error**?

A reliable ingestion workflow defines clear rules separating **re-running the same batch** from **receiving modified data under an existing key**. Constraints detect conflicts; they do not define the full ingestion policy on their own.

## 24. SQL Server: Using xml.nodes() to Produce Rows

SQL Server provides the `xml` type and dedicated methods:

| Method | Purpose |
| --- | --- |
| `.nodes(XQuery)` | Returns a relational rowset of XML contexts, one row per matching node |
| `.value(XQuery, SQLType)` | Extracts a scalar value and converts it to a SQL type |
| `.exist(XQuery)` | Tests existence per SQL Server semantics |
| `.query(XQuery)` | Returns an XML result as type `xml` |

Standalone SQL Server example:

```sql
DECLARE @doc XML = N'
<orders>
  <order id="1001" status="PAID">
    <customer><code>C001</code><name>An</name></customer>
    <lines>
      <line no="1" sku="BOOK-SQL">
        <quantity>2</quantity><unit_price>120.50</unit_price>
      </line>
      <line no="2" sku="PEN-BLUE">
        <quantity>3</quantity><unit_price>10.00</unit_price>
      </line>
    </lines>
  </order>
</orders>';

SELECT
    O.n.value('(@id)[1]', 'bigint') AS order_id,
    O.n.value('(@status)[1]', 'nvarchar(20)') AS status,
    O.n.value('(customer/code/text())[1]', 'nvarchar(30)')
        AS customer_code,
    O.n.value('(customer/name/text())[1]', 'nvarchar(100)')
        AS customer_name
FROM @doc.nodes('/orders/order') AS O(n);
```

Explanation:

- `@doc` is an XML variable.
- `.nodes('/orders/order')` generates a context rowset, one row bound to each `order`.
- `AS O(n)` aliases the rowset and its XML context column.
- `O.n.value('(@id)[1]', 'bigint')` reads the `id` attribute from the current order; `[1]` satisfies SQL Server XQuery's static singleton requirement.
- `.value(..., 'nvarchar(...)')` converts the result into the SQL Server column type.

### 24.1. Extracting Lines with Parent-Child Context via CROSS APPLY

```sql
SELECT
    O.n.value('(@id)[1]', 'bigint') AS order_id,
    L.n.value('(@no)[1]', 'int') AS line_no,
    L.n.value('(@sku)[1]', 'nvarchar(30)') AS sku,
    L.n.value('(quantity/text())[1]', 'int') AS quantity,
    L.n.value('(unit_price/text())[1]', 'decimal(12,2)')
        AS unit_price
FROM @doc.nodes('/orders/order') AS O(n)
CROSS APPLY O.n.nodes('lines/line') AS L(n)
ORDER BY order_id, line_no;
```

In SQL Server, `CROSS APPLY` evaluates `O.n.nodes('lines/line')` against the **order context from the left row**. This keeps the parent order ID clear without writing an XPath climbing two parent levels from `line`.

The output produces two lines for order `1001` in this standalone SQL Server example.

### 24.2. Checking Existence

```sql
SELECT
    @doc.exist('/orders/order[@status="PAID"]') AS has_paid_order;
```

In SQL Server, `.exist()` returns `1`, `0`, or `NULL` depending on the input context, differing in both name and syntax from PostgreSQL's `XMLEXISTS`.

**Do not port PostgreSQL `XMLTABLE` directly to SQL Server thinking only function names change.** SQL Server uses its own XML methods and XQuery rules.

## 25. SQL Server: Avoiding Row Multiplication Across Multiple Child Lists

In SQL Server:

```sql
FROM @doc.nodes('/orders/order') AS O(n)
CROSS APPLY O.n.nodes('lines/line') AS L(n)
```

creates one row per line. Adding:

```sql
CROSS APPLY O.n.nodes('discounts/discount') AS D(n)
```

when an order has 2 lines and 3 discounts can multiply the output into 6 rows.

If you need total line amount and total discount, **compute each set independently**, aggregate by order, and then join the aggregated results. Never patch over multiplication with an arbitrary `DISTINCT`: two distinct lines with the same amount are still two separate items to preserve.

This is a relational cardinality issue regardless of whether the data comes from XML or ordinary tables.

## 26. Oracle Database: XMLTYPE and XMLTABLE

Oracle offers comprehensive SQL/XML capabilities. A conceptually similar `XMLTABLE` query with Oracle-specific syntax and types differs from PostgreSQL:

```sql
-- Oracle Database:
SELECT
    x.order_id,
    x.status,
    x.customer_code
FROM XMLTABLE(
    '/orders/order'
    PASSING XMLTYPE(
      '<orders>
         <order id="1001" status="PAID">
           <customer><code>C001</code></customer>
         </order>
         <order id="1002" status="PENDING">
           <customer><code>C002</code></customer>
         </order>
       </orders>'
    )
    COLUMNS
        order_id NUMBER PATH '@id',
        status VARCHAR2(20) PATH '@status',
        customer_code VARCHAR2(30) PATH 'customer/code'
) x
ORDER BY x.order_id;
```

In Oracle:

- `XMLTYPE` represents XML using Oracle's XML model.
- `XMLTABLE` generates a rowset from XML.
- `COLUMNS ... PATH ...` maps values into SQL types like `NUMBER` and `VARCHAR2`.
- `XMLTABLE`/`XMLQUERY` support a richer SQL/XML and XQuery capability set than PostgreSQL's XPath 1.0 support.

### 26.1. Oracle and Namespaces

When XML uses namespaces, Oracle `XMLTABLE` can declare `XMLNAMESPACES` accordingly:

```sql
-- Oracle sketch: XMLTYPE and COLUMNS matched to the actual schema.
XMLTABLE(
    XMLNAMESPACES('urn:demo:orders' AS "d"),
    '/d:orders/d:order'
    PASSING xml_column
    COLUMNS
        order_id NUMBER PATH '@id'
)
```

This is an **illustrative expression snippet** placed inside a `FROM` clause where `xml_column` is an existing `XMLTYPE` column; it is not a complete standalone query.

Different Oracle versions carry specific guidance on XML storage options, XML indexes, typed vs. untyped XML, and older deprecated APIs. For real systems, verify capabilities for your exact version rather than basing indexing decisions on generic examples.

### 26.2. Oracle Has XMLQUERY, Though It Is Not Always Needed

If you only need **one row per order or line**, `XMLTABLE` is often sufficient. `XMLQUERY` is suited when you need XQuery expressions to construct or return complex XML results; it is not automatically better than `XMLTABLE` for extracting flat relational columns.

## 27. MySQL and MariaDB: Do Not Assume XMLTABLE Exists

MySQL and MariaDB differ significantly in XML support.

### 27.1. Modern MySQL

In the MySQL 8.x line, legacy XML functions `ExtractValue()` and `UpdateXML()` have been removed, so you should not rely on them as generally available standard XML APIs. MySQL does not offer a native `XMLTABLE` equivalent to PostgreSQL/Oracle for general-purpose XML unnesting as shown in this lesson.

A practical approach:

1. Receive XML at the application or ETL tier.
2. Parse it using a hardened XML library.
3. Validate against XSD/schema and business rules.
4. Transform into strongly typed header/line structures.
5. Write via prepared statements or bulk inserts into relational tables inside a transaction.

If the system must store raw XML in MySQL, you can consider a text column such as `LONGTEXT` with appropriate encoding and size policies, keeping in mind that **`LONGTEXT` does not become a native XML type with standard XPath/`XMLTABLE` querying**.

### 27.2. MariaDB

MariaDB includes XML functions such as `EXTRACTVALUE()` in supported versions.

Conceptual example:

```sql
-- MariaDB: extracting XML data using a version-supported function.
SELECT EXTRACTVALUE(
    '<root><name>An</name></root>',
    '/root/name'
) AS name_text;
```

This is **value extraction**; it does not mean MariaDB supports `XMLTABLE` rowsets like PostgreSQL. Behavior for multi-value paths, missing paths, namespaces, and XPath coverage depends on the function's semantics.

**Implementing multi-level order/line ETL by stitching `EXTRACTVALUE` calls together with positional string hacks is discouraged** when high correctness is required. When the DBMS lacks native XML unnesting, an external parser or ETL step is clearer and easier to test.

### 27.3. What About Converting XML to JSON First?

Some modern setups have strong JSON querying ecosystems. You can parse XML in the application, convert it into a well-defined JSON schema, and then use the DBMS's JSON features. However, this conversion **is neither free nor guaranteed to preserve every XML semantic**, including:

- Namespaces.
- Interleaved text and elements (*mixed content*).
- Attributes vs. elements.
- Comments and processing instructions.
- Repeating elements with inconsistent counts.

If you choose XML → JSON, define **explicit mapping rules** and test edge cases. Do not treat JSON as a lossless drop-in replacement for XML via an automatic one-liner.

## 28. SQLite: Processing XML in the Application or via Extensions

SQLite does not provide built-in native SQL `XML`, `XMLTABLE`, or `XPath` features comparable to PostgreSQL or Oracle.

If a desktop or mobile application stores XML:

```sql
CREATE TABLE inbound_documents (
    document_id INTEGER PRIMARY KEY,
    payload TEXT NOT NULL
);
```

then `payload` is **plain text**. SQLite does not understand:

```sql
-- Not native SQLite XMLTABLE syntax:
SELECT *
FROM XMLTABLE(...);
```

Common practice is to:

- Parse XML using an application library.
- Map it into typed objects or records.
- Validate before writing to relational tables.
- If using a custom XML extension, verify its functions, syntax, overhead, and deployment trade-offs.

Do not assume third-party extensions are available by default in SQLite.

## 29. Portability: Same Problem, Different APIs

| Task | PostgreSQL | Oracle | SQL Server | MySQL/MariaDB | SQLite |
| --- | --- | --- | --- | --- | --- |
| Structure-aware XML storage | `xml` | `XMLTYPE` | `xml` | Mostly text/ETL depending on engine | `TEXT`/`BLOB` if needed |
| Check node existence | `XMLEXISTS` / `xpath` | `XMLExists` or matching SQL/XML feature | `xml.exist()` | Version/legacy-function dependent; app often better | Application/extension |
| Extract single value | `xpath` or `XMLTABLE` | `XMLTABLE`/`XMLQUERY` | `xml.value()` | `EXTRACTVALUE` in supported MariaDB versions | Application/extension |
| Unnest repeating nodes to rows | `XMLTABLE` | `XMLTABLE` | `xml.nodes()` with `CROSS APPLY` | Usually external ETL | Usually external ETL |
| Namespaces | Mapping in `XMLNAMESPACES` or `xpath` | `XMLNAMESPACES`/XQuery | XQuery `declare namespace` or `WITH XMLNAMESPACES` | Feature-dependent | Application |
| Extended XQuery | Not full like Oracle | Deeper support | XQuery subset | Do not assume present | Not built-in |
| Specialized XML indexes | Consider extracted columns/standard indexes; extension/feature dependent | XML DB/XML index dependent | XML indexes per workload | Staging/transformation dependent | Not built-in |

**Design advice:** if a project must run across multiple DBMSs, define a **shared mapping contract** (field names, types, requiredness, cardinality, namespaces, error handling) and implement engine-specific adapters or parse in the application layer. Do not hide major behavioral gaps behind a single "standard" SQL query that fails to run everywhere.

## 30. Indexing and Performance When Querying XML

Querying XML can consume more CPU and memory than a simple B-tree lookup because the engine must evaluate node/path structures, especially on large documents.

Contributing factors:

1. **XML size:** byte length and tree depth.
2. **Repeating element count:** thousands of orders/lines can expand into huge row counts.
3. **XPath/XQuery complexity:** wildcards, descendant axis `//`, and complex predicates cost more than explicit paths.
4. **Parse frequency:** calling `XMLTABLE` repeatedly on the same payload for headers and lines can duplicate parsing work; measure under your workload.
5. **Pre-filtering batches:** avoid parsing the entire staging table when only one batch is needed.
6. **Specialized indexes:** XML index support varies widely across DBMSs.
7. **Caching/materializing via ETL:** extract frequently queried fields into dedicated relational columns indexed with B-trees.
8. **Memory/temporary rows:** XML unnesting can generate large intermediate rowsets, especially when joining multiple child lists.

### 30.1. Extract Frequently Queried Relational Columns

If an application constantly asks:

> "What are customer C001's PAID orders in the last 30 days?"

parsing a million XML documents on every query is far less efficient than querying normalized `order_headers` with an appropriate index:

```sql
CREATE INDEX ix_sql368_headers_customer_date
ON sql368.order_headers(customer_code, placed_on);
```

Then query:

```sql
SELECT order_id, status, placed_on
FROM sql368.order_headers
WHERE customer_code = 'C001'
  AND status = 'PAID'
  AND placed_on >= DATE '2026-11-01'
ORDER BY placed_on DESC, order_id DESC;
```

This illustrates indexing mapped relational data, not a native XML index. If evaluating Oracle or SQL Server XML indexes, base decisions on the exact engine capabilities and actual workload.

### 30.2. Using EXPLAIN to Inspect PostgreSQL Plans

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT x.order_id, x.status
FROM sql368.import_batches AS b
CROSS JOIN LATERAL XMLTABLE(
    '/orders/order'
    PASSING b.payload
    COLUMNS
        order_id BIGINT PATH '@id',
        status TEXT PATH '@status'
) AS x
WHERE b.batch_id = 1;
```

Check:

- Is the target batch filtered before parsing XML?
- How many rows does `XMLTABLE` actually produce?
- Are multiple batches being parsed unnecessarily?
- What is the total query runtime?

On tiny lab documents, never treat differences of a few microseconds or milliseconds as conclusive optimization proof. Benchmark with representative data and repeated runs.

## 31. Large XML: Consider Streaming Instead of a Single Giant Payload

For XML files of a few megabytes, database-side `XMLTABLE` can be convenient. When files reach gigabytes or millions of elements, loading an entire document into a single XML value and parsing it in one statement creates heavy memory and transaction pressure.

An alternative pattern:

```text
Large XML file
     |
     v
Hardened streaming parser (SAX / StAX / pull parser)
     |
     +-- header events --> batch insert headers
     |
     +-- line events   --> batch insert lines
     |
     v
Validation + transaction/chunk boundaries
     |
     v
Tables + load checkpoints + error records
```

Benefits of streaming:

- Does not hold the entire XML tree in application RAM.
- Processes records in batches/chunks.
- Simplifies throughput control, checkpointing, and size limits.
- Can log errors with source line/record positions.

However, streaming must manage **parent context** (current order), transactions, retries, and FK ordering carefully. Large volume is never an excuse to bypass validation or constraints.

## 32. XML Security: XXE, XML Bombs, and XPath Injection

XML arriving from external partners or users is **untrusted input until validated**.

### 32.1. External Entities (XXE)

Some XML parsers support DTDs and external entities. If configured unsafely, a document can attempt to read local/internal files or exfiltrate information.

Mitigations:

- Use parsers/DBMS settings configured **not to resolve external entities** from untrusted sources.
- Restrict or disable DTD/external entity processing when not needed.
- Restrict network and file access available to the parsing process.
- Verify the **actual behavior of your library/DBMS version** instead of assuming safe defaults.

### 32.2. XML Expansion / "Billion Laughs"

A compact XML document can be crafted to expand exponentially during entity resolution, exhausting CPU and memory. Enforce limits on:

- Document size.
- Nesting depth.
- Node count and text length.
- Entity expansion.
- Parse timeout and resource usage.

### 32.3. XPath/XQuery Injection

If user input is concatenated directly into a path string:

```text
XPath: /orders/order[@status="USER_INPUT"]
```

and `USER_INPUT` contains quotes or special XPath syntax, the user can alter the filter semantics.

Safer practices:

- Use **fixed paths** matching the data contract.
- Bind values through API or query variables supported by the DBMS whenever possible.
- If dynamic paths are unavoidable, enforce strict allowlists for node/attribute names and escape/bind properly for the path language; never concatenate raw input into XPath strings.
- Enforce DBMS and application authorization so XML queries cannot expose out-of-scope data.

**Preventing SQL injection does not automatically prevent XPath injection** if you still build dynamic XPath strings in another layer.

## 33. Encoding, Special Characters, and Canonicalization

XML commonly uses UTF-8, though documents may include an encoding declaration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

Common issues:

- Actual byte encoding does not match the declared encoding.
- Strings were mis-decoded by the application before database insertion.
- Special XML characters (`&`, `<`, quotes inside attributes) are improperly escaped.
- Different Unicode normalizations make visually identical strings fail SQL equality checks.
- Line endings, whitespace, and serialization formatting change during storage/retrieval.

### 33.1. Do Not Compare Raw Strings to Test "Same XML"

Two documents can be semantically equivalent while differing in serialized text:

```xml
<item id="1" status="PAID"/>
```

```xml
<item status="PAID" id="1"></item>
```

Attribute order does not carry semantic weight the way child element order does in XML. Comparing raw byte strings can report a mismatch even though the trees represent identical business data.

For XML digital signatures, structural comparison, or canonicalization, use standard XML canonicalization mechanisms and signature libraries; **do not manually sort strings or strip whitespace arbitrarily**, as mixed content and signatures can break.

## 34. Impact of Structural Changes and XML Schema Versioning

A partner might switch from:

```xml
<order id="1001">
  <customer><code>C001</code></customer>
</order>
```

to:

```xml
<order id="1001">
  <buyer><customer_code>C001</customer_code></buyer>
</order>
```

At that point `PATH 'customer/code'` silently stops finding values even though the document remains well-formed.

Track and manage:

1. **XML contract version**, e.g., attribute `version="1"`.
2. Namespace URIs associated with each version.
3. Path mappings and column types per version.
4. Required vs. optional fields.
5. Backward-compatibility policies.
6. Test fixtures built from real documents of each version.
7. Explicit rejection of unsupported versions instead of silent data loss.

One useful pattern is a **version-based router** in the ETL layer:

```text
XML v1 --> mapping v1 --> canonical relational schema
XML v2 --> mapping v2 --> canonical relational schema
XML v3 --> mapping v3 --> canonical relational schema
```

Target relational tables can maintain a stable contract for reporting even as XML paths evolve across versions.

## 35. When to Keep XML vs. Flatten Everything into Tables

Not every XML document needs to be completely flattened.

**Keeping XML** makes sense when:

- You must retain the exact original document for reconciliation or re-transmission.
- The structure is open-ended with many rarely queried optional elements.
- Applications exchange intact XML payloads across systems.
- Suitable SQL/XML features and indexes exist for the real query workload.

**Mapping to tables** makes sense when:

- You need multi-table joins on keys.
- You need `FK`, `UNIQUE`, and `CHECK` constraints.
- Queries filter frequently by date, status, or customer.
- Large aggregations, reporting, and pagination are required.
- Multiple XML sources must be normalized into one unified schema.

A **hybrid design** is often effective: store metadata and heavily queried fields in SQL columns while keeping the raw XML for reference and reconciliation within permitted retention windows.

Avoid turning an XML column into a "dumping ground for every attribute" merely to avoid table design; equally, avoid creating hundreds of columns for volatile, unused XML fragments nobody queries.

## 36. Common Pitfalls When Mapping XML

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `XMLTABLE` returns 0 rows | Wrong row path or missing namespace | Verify root, path hierarchy, and namespace URI |
| Rows returned, columns all `NULL` | Wrong column path or missing element | Check context node and relative path |
| More lines than expected | Joining multiple independent child lists | Aggregate or split child tables by parent key |
| Cannot read attribute | Confused `@id` with `id` | Use `@...` for attributes |
| Line's `order_id` is `NULL` | Wrong number of `../..` hops | Inspect XML tree; consider nested context |
| XML fails to parse | Unclosed tag, bad escaping, wrong encoding | Use parser validation; report well-formedness error |
| `DATE`/`NUMERIC` conversion fails | Value violates format or domain | Validate before casting; quarantine bad rows |
| Missing customer code passes ETL | Missing path maps to `NULL`/default | Mark business-required fields `NOT NULL` |
| Node returns multiple values for scalar column | XML allows repeating elements unhandled by mapping | Define cardinality; unnest into child rows |
| `//order` catches extra unintended nodes | Matches elements at any depth | Use an appropriate explicit path |
| Namespace prefix change breaks paths | Hardcoded source prefix instead of URI | Bind XPath prefix to namespace URI |
| Re-loading batch causes PK collision | No idempotency strategy | Track batch IDs/keys; verify source payload identity |
| Slow XML queries on large staging table | Parsing many payloads / lacking indexes | Filter batches; materialize frequently queried fields |
| DBMS reports `XMLTABLE` unsupported | Engine/version differences | Use native XML API or external ETL |
| XML contains dangerous external entities | Unsafe parser XXE configuration | Disable external entities/network; cap resources |
| XML-to-JSON conversion loses attributes/namespaces | Lossy transformation mapping | Define and test explicit conversion rules |

## 37. Practice Exercises

These exercises use the XML and `sql368` schema from sections 9–22. For queries intended to trigger errors, run them separately in a learning environment.

### Exercise 1 — Identifying Nodes and Paths

In the opening XML document, state:

a. The absolute path to all orders.

b. The path to the order `id` attribute.

c. The path to all lines.

d. The path to the `quantity` element under each line.

e. The `sku` attribute of the current line node.

### Exercise 2 — Filtering Orders by Attribute

Write an XPath selecting `order` elements with `status="PAID"`. What is the purpose of `[...]`?

### Exercise 3 — Existence Check

Write a PostgreSQL `XMLEXISTS` query returning a boolean for batch 1: does the document have at least one `PAID` order?

### Exercise 4 — Extracting Headers to Rows

Write a PostgreSQL `XMLTABLE` query producing columns:

- `order_id BIGINT` from `@id`.
- `status TEXT` from `@status`.
- `customer_code TEXT` from `customer/code`.
- `customer_name TEXT` from `customer/name`.

Explain why the output has two rows.

### Exercise 5 — Extracting Lines to Rows

Write an `XMLTABLE` query returning `order_id`, `line_no`, `sku`, `quantity`, and `unit_price`. Starting at a `line` node, how many levels up do you climb to reach `order/@id`?

### Exercise 6 — FOR ORDINALITY

Add a `position FOR ORDINALITY` column when extracting orders. Why should `position` not replace `order_id` as a system-wide primary key?

### Exercise 7 — Revenue Calculation

From the line rowset, calculate the subtotal for orders 1001 and 1002 using `SUM(quantity * unit_price)`. How many output rows correspond to each order?

### Exercise 8 — Wrong Row Path vs. Wrong Column Path

Compare:

a. `XMLTABLE('/orders/item' ...)`.

b. `XMLTABLE('/orders/order' ... COLUMNS customer_code TEXT PATH 'buyer/code')`.

Using the sample XML, how do the results differ in **row count** and **column values**?

### Exercise 9 — Missing Element

Suppose order 1003 lacks `customer/code`. Describe two reasonable ETL policies: one requiring the code and one allowing an unknown code. Which layer enforces them?

### Exercise 10 — Namespaces

With XML declaring `xmlns="urn:demo:orders"`, why might `/orders/order` fail to match? Write the path using prefix `d` mapped to that URI.

### Exercise 11 — Default Namespace and Attributes

In `<orders xmlns="urn:demo:orders"><order id="1001"/></orders>`, where does an XPath selecting the `order` element and `id` attribute need the prefix?

### Exercise 12 — SQL Server

Show how `.nodes('/orders/order')` and `.value('(@id)[1]', 'bigint')` extract the ID. Explain why `[1]` frequently appears in `.value()`.

### Exercise 13 — SQL Server Nested Lines

Why is `CROSS APPLY O.n.nodes('lines/line')` more suitable than only querying `@doc.nodes('/orders/order')` when the goal is one row per line?

### Exercise 14 — Oracle

Name Oracle's XML data type and rowset-mapping feature. Write one column mapping `order_id NUMBER PATH '@id'` inside `XMLTABLE`.

### Exercise 15 — MySQL/MariaDB/SQLite

Explain why you cannot copy PostgreSQL `XMLTABLE(...)` as-is into MySQL 8.x or SQLite, and where XML processing should live in such pipelines.

### Exercise 16 — Loading and Constraints

Why must `order_headers` be inserted before `order_lines` in the lab schema? If a line arrives with `order_id=9999` and no matching header, what mechanism rejects it?

### Exercise 17 — Key Collisions on Retry

If you re-run the two `INSERT` statements from section 22 on the same batch, what error can occur? Why does `ON CONFLICT DO NOTHING` not guarantee business idempotency on its own?

### Exercise 18 — Large XML

A system must process an XML file containing 2 million lines. State when a streaming parser should be considered and what state must be retained to map each line back to its parent order.

### Exercise 19 — XXE and Injection

Name two defenses against XXE/XML bombs, and explain why user input must not be concatenated directly into dynamic XPath expressions.

### Exercise 20 — Design Thinking

A system needs daily reporting by customer while also archiving full partner XML documents. Propose a table/XML storage design, ETL data flow, relational indexes, and an XML retention policy.

## 38. Suggested Answers and Explanations

**Exercise 1.** a `/orders/order`; b `/orders/order/@id`; c `/orders/order/lines/line`; d `/orders/order/lines/line/quantity`; e `@sku` from the line node.

**Exercise 2.**

```xpath
/orders/order[@status="PAID"]
```

`[...]` is a predicate filtering `order` nodes according to the condition inside brackets.

**Exercise 3.**

```sql
SELECT
    XMLEXISTS(
        '/orders/order[@status="PAID"]'
        PASSING BY REF b.payload
    ) AS has_paid_order
FROM sql368.import_batches AS b
WHERE b.batch_id = 1;
```

Expected result: `TRUE`.

**Exercise 4.**

```sql
SELECT
    x.order_id, x.status, x.customer_code, x.customer_name
FROM sql368.import_batches AS b
CROSS JOIN LATERAL XMLTABLE(
    '/orders/order'
    PASSING b.payload
    COLUMNS
        order_id BIGINT PATH '@id',
        status TEXT PATH '@status',
        customer_code TEXT PATH 'customer/code',
        customer_name TEXT PATH 'customer/name'
) AS x
WHERE b.batch_id = 1
ORDER BY x.order_id;
```

There are two `order` elements, so two rows are returned.

**Exercise 5.**

```sql
SELECT
    x.order_id, x.line_no, x.sku, x.quantity, x.unit_price
FROM sql368.import_batches AS b
CROSS JOIN LATERAL XMLTABLE(
    '/orders/order/lines/line'
    PASSING b.payload
    COLUMNS
        order_id BIGINT PATH '../../@id',
        line_no INTEGER PATH '@no',
        sku TEXT PATH '@sku',
        quantity INTEGER PATH 'quantity',
        unit_price NUMERIC(12,2) PATH 'unit_price'
) AS x
WHERE b.batch_id = 1;
```

From `line` up to `lines`, then up to `order`—that is **two levels**.

**Exercise 6.** `FOR ORDINALITY` numbers nodes in the `XMLTABLE` rowset order. If the partner changes the order of elements in the XML, the ordinal changes; a contracted `order_id` remains stable.

**Exercise 7.** Order 1001 has 2 lines, subtotal `2×120.50 + 3×10.00 = 271.00`. Order 1002 has 1 line, subtotal `1×50.00 = 50.00`.

**Exercise 8.** a returns 0 rows because the document has no `/orders/item` nodes. b still returns 2 order rows, but `customer_code` is `NULL` because `buyer/code` does not exist.

**Exercise 9.** If required: enforce via XSD, `XMLTABLE` `NOT NULL`, or target-table constraints and reject the batch missing the code. If optional: intentionally allow `NULL`, record a warning/unmapped status, and follow up rather than silently hiding missing data.

**Exercise 10.**

```xpath
/d:orders/d:order
```

Declare `d` mapped to `urn:demo:orders`. An XML default namespace does not automatically apply to unprefixed element names in XPath.

**Exercise 11.** Elements require `d:orders/d:order`; the unprefixed attribute `id` uses `@id` (for example `/d:orders/d:order/@id`).

**Exercise 12.**

```sql
SELECT O.n.value('(@id)[1]', 'bigint') AS order_id
FROM @doc.nodes('/orders/order') AS O(n);
```

`[1]` ensures the expression is treated as a singleton under SQL Server XQuery's static typing rules.

**Exercise 13.** `.nodes('/orders/order')` only yields one row per order. `CROSS APPLY O.n.nodes('lines/line')` further unnests lines **within each order**, producing the exact order-line granularity.

**Exercise 14.** Oracle uses `XMLTYPE`; `XMLTABLE` builds the rowset. Example column:

```sql
order_id NUMBER PATH '@id'
```

**Exercise 15.** MySQL 8.x lacks native `XMLTABLE` like PostgreSQL/Oracle; SQLite also lacks native SQL `XMLTABLE`/XPath. XML can be parsed and validated via libraries in the application or ETL tier and batch-inserted into relational tables.

**Exercise 16.** `order_lines` has an FK referencing `order_headers`, so headers must exist before lines under immediate FK checks. A line referencing non-existent order `9999` is blocked by the FK constraint.

**Exercise 17.** `PRIMARY KEY` or `UNIQUE` errors can occur on the target tables. `ON CONFLICT DO NOTHING` only skips duplicate keys; it does not verify that source contents match the previous load or ensure updates are not silently lost.

**Exercise 18.** Streaming helps when a single document is too large to parse/store monolithically. The parser must retain current parent-order context (ID and needed header fields), line position, validation state, transaction/batch checkpoints, and error handling for incomplete or invalid orders.

**Exercise 19.** Disable unnecessary external entities/DTDs and enforce limits on payload size, nesting depth, entity expansion, and parse resources. Dynamic XPath built from untrusted input can alter query conditions, so bind values or apply strict allowlists/context-aware escaping.

**Exercise 20.** Use an XML staging table with batch metadata and clear access/retention policies; validate XML/namespaces/versions in ETL; load `order_headers` and `order_lines` with PK/FK/CHECK constraints inside a transaction; index `customer_code` and `placed_on` for reporting; retain raw XML only for the required audit period rather than indefinitely by default.

## 39. Cleaning Up Lab Data

After completing the lesson and confirming that schema `sql368` contains only objects created by **this lesson**, you can clean up:

```sql
-- PostgreSQL: run only in a confirmed learning database.
DROP SCHEMA sql368 CASCADE;
```

This drops the staging table, header table, line table, schema indexes, and dependent objects per PostgreSQL rules. **Do not run this on a shared or production schema** without checking dependencies first; `CASCADE` can affect external referencing objects.

## 40. Conclusion

Querying XML in SQL rests on two core mental steps: **selecting the right nodes by path** and **deciding which node level becomes one relational row**. XPath describes paths through the XML tree; mechanisms like PostgreSQL/Oracle `XMLTABLE` or SQL Server `xml.nodes()` paired with `.value()` turn repeating elements into typed rows and columns so SQL can join, filter, and aggregate them.

A correct implementation requires understanding that **elements differ from attributes**, **absolute paths differ from relative paths**, **namespace URIs differ from prefixes**, **missing nodes differ from empty nodes**, and **XML types differ from target SQL column types**. When mapping multi-level structures, keep parent-child keys explicit and use transactions and constraints when loading physical tables—never let a flawed XPath silently drop rows or required fields.

Finally, **XML support differs markedly across DBMSs**. PostgreSQL provides `xpath`/`XMLEXISTS`/`XMLTABLE`, Oracle offers comprehensive SQL/XML and XQuery, and SQL Server provides `xml` type methods, whereas MySQL/MariaDB and SQLite typically rely on ETL solutions or version-specific mechanisms. Choose your approach based on **actual engine capabilities, data volume, query requirements, and parsing safety**, not simply the name of a SQL function.

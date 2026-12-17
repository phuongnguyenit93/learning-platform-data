# Data, Information, and Databases: Concepts and Relationships

> **Chapter:** The Big Picture  
> **Module:** DATABASE_FUNDAMENTALS

When a customer places an order, the system may record the order ID, order timestamp, product, quantity, and amount. These recorded values are **data**. When combining them to answer the question "How many paid orders were there today and what was their total value?", we produce **information** serving a specific purpose. So that multiple users and features can store, search, modify, and use those records consistently, applications typically use a **database**.

These three concepts are closely related, yet not synonymous. Distinguishing them is the foundation for learning relational and non-relational models, tables and keys, integrity constraints, SQL, transactions, concurrent access, indexes, and how to operate data systems.

## Learning Objectives

After this lesson, you will be able to:

1. Explain data, information, and databases using concrete examples.
2. Describe how data is recorded, organized, queried, and interpreted into information.
3. Distinguish a database from a **Database Management System (DBMS)** and the application that uses it.
4. Recognize why context, data quality, and business rules determine the reliability of information.

## 1. What is Data?

**Data** consists of recorded values or representations about objects, events, states, or observations. Data can take the form of numbers, text, dates and times, images, audio, coordinates, sensor readings, or documents.

Example in a store:

| Recorded value | May represent |
|---|---|
| `DH101` | An order ID |
| `2026-12-14` | Order placement date |
| `SP01` | Product ID |
| `2` | Quantity of product purchased |
| `35000` | Unit price, if the unit convention is VND |
| `PAID` | Payment status according to application convention |

On its own, the value `35000` does not tell us whether it is a selling price, a quantity, a balance, or an identifier. To understand it, we need to know the **data field**, **unit**, **subject**, **timestamp**, and **recording rules**. Data can carry meaning as soon as it is created; the question is whether that meaning is sufficiently clear and relevant to the question being answered.

### Common Forms of Data

- **Structured:** organized according to a defined format, such as the `order_id`, `quantity`, and `unit_price` columns in an orders table.
- **Semi-structured:** has labels or flexible structure, such as a JSON object containing order information.
- **Unstructured:** free-form text, receipt photos, call recordings. They can still carry metadata for search and management.

For example, the same order can be represented in JSON:

```json
{
  "order_id": "DH101",
  "ordered_at": "2026-12-14",
  "payment_status": "PAID",
  "items": [
    { "product_id": "SP01", "quantity": 2, "unit_price_vnd": 35000 },
    { "product_id": "SP02", "quantity": 3, "unit_price_vnd": 10000 }
  ]
}
```

JSON is a **data representation format**; a JSON snippet by itself is not automatically a database. Similarly, a row in a spreadsheet is data, while the spreadsheet file itself does not inherently have the management mechanisms of a DBMS.

**Metadata** is data that describes data: field names, data types, meanings, units, collection sources, update timestamps, or access permissions. For instance, a description stating "`unit_price_vnd` is the price of one unit of product at the time of ordering, in VND" helps others interpret the number accurately.

## 2. What is Information?

**Information** is data that has been selected, cross-referenced, processed, or placed into **context** to answer a question or reduce uncertainty for the user.

Information does not necessarily require complex calculations. A record `DH101` with status `PAID` already becomes useful information when a staff member asks "Has order DH101 been paid?". Conversely, a very large summary table remains of little use if it is not clearly defined what it measures and over what time range.

Consider the following recorded store data:

| Order ID | Order Date | Status | Product | Quantity | Unit Price (VND) |
|---|---|---|---|---:|---:|
| DH101 | 2026-12-14 | PAID | SP01 – Notebook | 2 | 35.000 |
| DH101 | 2026-12-14 | PAID | SP02 – Ballpoint pen | 3 | 10.000 |
| DH102 | 2026-12-14 | PENDING | SP01 – Notebook | 1 | 35.000 |

Convention: `PAID` means paid, `PENDING` means unpaid. Each row here describes **one product in one order**; the two rows for `DH101` still belong to **one** order.

From the rows above, we can answer:

- **What is the merchandise value of order DH101?** `2 × 35.000 + 3 × 10.000 = 100.000 VND`.
- **How many paid orders were there on 14/12/2026?** `1` order: `DH101`. Do not count two product lines as two orders.
- **What is the total merchandise value of paid orders on that day?** `100.000 VND`. Order `DH102` is unpaid, so it is excluded from this calculation.

The results above are interpreted **according to the illustrative convention**: excluding shipping fees, discounts, refunds, or adjustments. If the goal is to calculate accounting revenue, the system needs separate revenue recognition rules; the total value of paid orders does not automatically equal accounting revenue.

A good report must therefore state: **what the metric is, what the scope is, what time period, which unit, and how it is calculated**. The number `100000` standing alone is data; the statement "The total merchandise value of `PAID` orders on 14/12/2026 is 100.000 VND" provides verifiable, actionable information.

### How Do Data, Information, and Knowledge Differ?

- **Data:** "`DH101`, `SP01`, `2`, `35000`".
- **Information:** "Order `DH101` has 2 notebooks with a total value of 70.000 VND for this product".
- **Knowledge or business insight:** "Notebooks sell well early in the week across many consecutive weeks" — an observation that requires additional observations, comparative methods, and verification.
- **Decision:** "Adjust the restocking plan" — an action that also depends on inventory, budget, and forecasts.

Information alone does not guarantee a right decision. Data quality, analytical assumptions, and business context all play a role.

## 3. What is a Database?

A **database** is an organized and managed collection of data so that it can be stored, retrieved, updated, and used according to defined rules. A database allows multiple operations to work together on a data source with a known structure or model.

A database does not have to be very large or run across multiple servers. For example, a small application can use an SQLite database stored in a single file. The key lies in **how data is organized and managed**, not the number of files or storage size.

### Distinguishing Four Easily Confused Concepts

| Concept | Role | Store example |
|---|---|---|
| **Data** | Recorded values or records | `DH101`, order date, quantity, unit price |
| **Database** | Organized collection of records for management and use | Customer, product, order, and order line item data |
| **Database Management System (DBMS)** | Software that manages the database, handles queries, updates, and control mechanisms | PostgreSQL, MySQL, SQLite |
| **Application** | Interface and features serving user needs, usually interacting with the DBMS | Ordering website, point-of-sale software |

Users typically interact with the **application**; the application sends requests to the **DBMS**; the DBMS reads or modifies data in the **database** according to configured permissions and rules. SQL is a common language for interacting with relational databases through a DBMS.

Do not assume "database" and "database management system" are the same thing. For example, PostgreSQL is a DBMS; order data managed by PostgreSQL belongs to a specific database.

### How Does a Database Organize Data?

In a **relational database**, data is typically modeled as **tables**. A simple design might include:

| Table | Typical fields | Meaning |
|---|---|---|
| `customers` | `customer_id`, `name` | List of customers |
| `products` | `product_id`, `name` | List of products |
| `orders` | `order_id`, `customer_id`, `ordered_at`, `payment_status` | General information for each order |
| `order_items` | `order_id`, `product_id`, `quantity`, `unit_price` | Products purchased in each order |

`order_id` can serve as the **primary key** of the `orders` table to distinguish orders. The `order_id` field in `order_items` is a **foreign key** referencing the corresponding order. One order can have multiple line items. Keys and constraints help prevent situations where a line item references a non-existent order.

Separating order header information from line items also avoids repeating all general order information on every product line. This is one motivation behind sound table design and **data normalization**, which will be covered in greater depth in later lessons.

In a **non-relational database (NoSQL)**, data can be modeled as documents, key-value pairs, wide columns, or graphs, depending on the system type. For instance, a document database can store an order much like the JSON object in section 1. Both relational and non-relational databases can support queries and updates; representation, querying capabilities, and trade-offs depend on the chosen DBMS.

## 4. The Relationship: From Event to Decision

```mermaid
flowchart LR
    A["Event or observation"] --> B["Record data"]
    B --> C["Validate, normalize"]
    C --> D[("Database")]
    D --> E["Query, join, calculate"]
    F["Context and business rules"] --> E
    E --> G["Meaningful information"]
    G --> H["Understand issue, make decision"]
    H -. "Action generates new events" .-> A
```

Reading the diagram from left to right:

1. **Event occurs:** a customer places an order or makes a payment.
2. **Record data:** the application receives the order ID, products, quantities, prices, status, and timestamp.
3. **Validate and store:** data is checked for format, validity conditions, and required relationships, then written to the database.
4. **Exploit:** the application or analytics tool queries, filters, joins, and computes on the data.
5. **Interpret:** results are labeled with names, units, time periods, and business definitions to become useful information.
6. **Use:** users take action, and that action can generate further new data.

The diagram is a **conceptual model**: in a real system, data may pass through multiple services, files, queues, or data warehouses before being analyzed. Not all data must be stored in a database before becoming information. Conversely, the fact that data is already in a database does not mean information derived from it is automatically accurate.

### Illustration with an SQL Query

Suppose the example data resides in the two tables `orders` and `order_items` introduced earlier. The `payment_status` field uses values `PAID` and `PENDING`; `unit_price` is the price of a product at the time of ordering, in VND.

The following query calculates the total value of line items belonging to **paid orders** on 14/12/2026:

```sql
SELECT
    o.ordered_at AS ngay,
    SUM(i.quantity * i.unit_price) AS tong_gia_tri_vnd
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.payment_status = 'PAID'
  AND o.ordered_at = '2026-12-14'
GROUP BY o.ordered_at;
```

Result with sample data:

| ngay | tong_gia_tri_vnd |
|---|---:|
| 2026-12-14 | 100000 |

Meaning of each step:

- `JOIN` links orders with the products in each order using `order_id`.
- `WHERE` restricts to paid orders on the exact target date.
- `quantity * unit_price` computes the value of each line item; `SUM` adds them up.
- `GROUP BY` aggregates by order date, so the result has one row for the selected day.

The database **stores the input data**; the DBMS **executes the query**; the result becomes **information** when users understand the metric definition and calculation scope. If the application places the result into a chart, email, or report, presentation may make the information easier to consume, but it does not change the underlying calculation.

## 5. Why Do Data Quality and Management Rules Matter?

"Having data" is a necessary condition; "having reliable information" also requires appropriate data and processing.

| Issue | Example | Impact on information |
|---|---|---|
| **Accuracy** | Entering `quantity = 20` instead of `2` | Total amount is inflated |
| **Completeness** | Missing a product line item of an order | Report undercounts value |
| **Consistency** | One place uses `PAID`, another uses `DaThanhToan` | Filters miss orders |
| **Uniqueness** | Recording the same payment twice | Transactions may be double-counted |
| **Timeliness** | Payment succeeded but status is not yet updated | Reports run at that moment do not reflect the change |
| **Proper context** | Mixing VND with USD, or dates in different time zones | Results are easily misunderstood or miscompared |
| **Traceability** | Unknown which system a record came from or when it was edited | Hard to verify and resolve discrepancies |

Several common mechanisms in a DBMS help manage these issues:

- **Data types and constraints:** require quantity greater than 0, unique order IDs, valid foreign key references.
- **Transactions:** group related operations into a single unit of work to avoid partial updates, such as creating an order without creating all line items.
- **Access control:** restrict who can view or modify data, especially personal information.
- **Concurrent access:** coordinate simultaneous read/write requests to minimize conflicts and inconsistencies.
- **Indexes:** support faster lookups on appropriate fields, such as `order_id`; indexes also carry storage and update overhead.
- **Backup and recovery:** reduce the risk of data loss when incidents occur.

These mechanisms do not replace sound business rules. A DBMS can enforce `quantity > 0`, but it typically cannot know whether a customer *actually* wanted to buy 2 or 20 items. Likewise, a syntactically valid query can still answer the wrong question if it selects the wrong timestamp or wrong status.

### Operational Data vs. Analytical Data

A database serving a sales application typically prioritizes recording and updating orders accurately, quickly, and consistently. When long-term analysis across multiple sources is needed, an organization may consolidate data into a **data warehouse** for reporting and comparison over time. A data warehouse still holds organized data; the main difference lies in **intended usage, modeling approach, and prioritized workloads**. This is part of selecting and operating an appropriate data architecture.

## 6. Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| "Data and information are the same." | Data consists of recorded values; information is meaningful content for a specific question and context. |
| "Having a file means having a database." | A file may merely hold data; a database also involves organization and management for exploitation. A DBMS like SQLite can still store a database in a single file. |
| "The DBMS is the data." | A DBMS is the management software; data is the content being managed. |
| "Databases only have tables and SQL." | Tables and SQL are standard in relational systems; non-relational systems have different models and query interfaces. |
| "Once stored in a database, data is guaranteed to be right." | A DBMS enforces constraints and controls, but cannot automatically guarantee that all input data reflects reality. |
| "Any aggregated number can be called revenue." | Metric names must follow business definitions; total paid order value, cash received, and accounting revenue can differ. |

## 7. Self-Check

**Question 1.** A sensor records `28`. What additional information is needed for this number to be meaningful to an operator?

**Question 2.** In the sample data table, why can we not conclude that there are two paid orders based on the two rows of `DH101`?

**Question 3.** If `DH102` changes from `PENDING` to `PAID` while all other data remains unchanged, what is the total merchandise value of paid orders on 14/12/2026?

**Question 4.** Why should the `order_items` table retain `unit_price` at the time of ordering, rather than only referencing the current price in the `products` table?

**Question 5.** When an SQL query executes successfully yet produces an incorrect report, name two possible causes other than syntax errors.

### Suggested Answers

1. We need to know the measured quantity (e.g., temperature), unit (°C), sensor or location, measurement timestamp, and interpretation conditions/limits.
2. Because `DH101` is the same order ID appearing on two **product line items**. To count orders, we must count distinct `order_id` values among orders matching the criteria.
3. `100.000 + 35.000 = 135.000 VND`, under the example's assumptions and without other adjustments.
4. Current selling prices can change. Storing the price at the time of ordering accurately reconstructs historical transaction values.
5. For example: data was entered inaccurately or incompletely; wrong filter conditions were used; line items were counted as orders; currency units, time zones, or business rules were inconsistent.

## Key Takeaways

- **Data** describes what is recorded; **information** answers questions based on data and context.
- A **database** organizes data for storage, access, and updates; a **DBMS** is the software that manages and performs those operations.
- **Structure, keys, constraints, transactions, indexes, and access permissions** help make data more efficiently and reliably exploitable.
- A result is truly useful only when it has an **appropriate data source, clear metric definitions, and accurate interpretation**.

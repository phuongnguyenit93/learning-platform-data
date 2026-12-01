# Comparing How the Same Business Domain Is Represented Across Four NoSQL Models

In NoSQL, **the same business domain can be represented with very different data structures**. The difference goes beyond whether data looks like JSON, tables, or graphs: each model shapes how data is located, how co-read data is grouped, update boundaries, and the cost when business requirements evolve.

This article uses **a single online store example** to place four common NoSQL models side by side:

1. **Key–value**.
2. **Document**.
3. **Wide-column / column-family**.
4. **Graph**.

The goal is to answer: If we manage the same customers, products, and orders, how is the data stored in each model? When reading an order, viewing purchase history, updating status, or discovering relationships, what must we do and what are the trade-offs?

## 1. One Business Domain, One Dataset, One Set of Requirements

Suppose the store has:

- **Customer:** \`U42\` — Nguyen Lan.
- **Products:** \`P101\` — Headphones, current price 450,000 VND; \`P205\` — Charging cable, current price 100,000 VND.
- **Order:** \`O900\` belonging to \`U42\`, created at \`2026-11-14T02:30:00Z\`, status \`PENDING\`.
- **Line item 1:** 2 units of \`P101\`, unit price at purchase time 450,000 VND.
- **Line item 2:** 1 unit of \`P205\`, unit price at purchase time 100,000 VND.
- **Total:** \`2 × 450,000 + 1 × 100,000 = 1,000,000 VND\`.

Product prices may change later, yet prices inside an already-placed order must reflect the **locked price at purchase time**. This is a business rule that affects all four models.

### Requirements to Satisfy

| Code | Business requirement | Primary access pattern |
| --- | --- | --- |
| Q1 | Retrieve details of order \`O900\`, including items and purchase prices | Lookup by \`orderId\` |
| Q2 | List the 10 newest orders of \`U42\` | Lookup by \`customerId\`, sorted by time |
| Q3 | Transition \`O900\` from \`PENDING\` to \`PAID\`, preventing duplicate payment | Conditional write, correctness required |
| Q4 | Display active catalog details for product \`P101\` | Lookup by \`productId\` |
| Q5 | Find products frequently bought together with \`P101\` | Aggregate relationships across orders and products |

Q1–Q4 represent day-to-day operational workloads. Q5 is a relationship discovery requirement that highlights sharper differences between models.

Conceptual diagram, **not tied to any specific DBMS**:

~~~mermaid
flowchart LR
    U["Customer U42"] -->|"places"| O["Order O900"]
    O -->|"2 units, 450,000/unit"| P1["Product P101"]
    O -->|"1 unit, 100,000/unit"| P2["Product P205"]
~~~

The relationships above are business facts; they do not force the database to have relational tables or physical foreign keys. Each model chooses a different representation.

## 2. Key–Value Model: Determine the Key First, Fetch the Value Second

### 2.1. Representation

In a key–value store, the fundamental unit of access is a **key → value** pair. The key uniquely identifies a data item; the value may be a string, number, blob, or serialized document depending on the database product.

A straightforward organization:

~~~text
customer:U42
  -> {"id":"U42","name":"Nguyen Lan"}

product:P101
  -> {"id":"P101","name":"Headphones","currentPrice":450000}

product:P205
  -> {"id":"P205","name":"Charging cable","currentPrice":100000}

order:O900
  -> {
       "id":"O900",
       "customerId":"U42",
       "createdAt":"2026-11-14T02:30:00Z",
       "status":"PENDING",
       "totalVnd":1000000,
       "lines":[
         {"productId":"P101","qty":2,"unitPriceVnd":450000},
         {"productId":"P205","qty":1,"unitPriceVnd":100000}
       ]
     }

customer-orders:U42:2026-11
  -> ["O900", "... other orderIds in newest-first order ..."]
~~~

\`customer-orders:U42:2026-11\` is an **application-maintained index**: it tracks which orders the customer placed in November 2026. This is not an automatic search capability provided by every key–value store.

Some systems like Redis offer sorted sets/lists supporting ordering and range reads; a key–value store supporting only `GET`/`PUT` would have to store and update this list as a single value, or implement indexing another way. The examples below use conceptual operations to avoid conflating them with commands of a specific product.

### 2.2. Q1 — View Order Details

~~~text
order = GET("order:O900")
RETURN order
~~~

Because line items are embedded inside the order's value, one lookup by key returns enough information for checkout details. If the UI also needs current product names, the application can additionally fetch \`product:P101\` and \`product:P205\`.

**Advantages:** Q1 has a short access path, is easy to cache, and is predictable.

**Trade-offs:** Finding orders by attributes not encoded in the key (for example, “all \`PAID\` orders over 500,000”) requires building additional indexes, scanning data if supported by the DBMS, or using another query engine.

### 2.3. Q2 — View a Customer's 10 Most Recent Orders

~~~text
ids = GET_ORDER_IDS("customer-orders:U42:2026-11", limit=10)
orders = MULTI_GET(ids.map(id => "order:" + id))
RETURN orders
~~~

If reads must span multiple months, the application must fetch from the relevant monthly buckets and merge results chronologically. Keeping one unbounded list per customer can bloat the value, create write contention, and complicate pagination.

### 2.4. Q3 — Update Order Status

~~~text
old = GET("order:O900")
IF old.status == "PENDING":
    new = old with status = "PAID"
    COMPARE_AND_SET("order:O900", expectedVersion=old.version, value=new)
~~~

This is **pseudocode**: \`COMPARE_AND_SET\` works only if the system supports conditional updates, versioning, or an equivalent mechanism. A naive \`GET\` followed by \`PUT\` allows two concurrent payment requests to overwrite each other, causing a race condition. Payment workflows also require idempotency keys, payment verification, and state-transition rules independent of the database.

If an operation modifies both \`order:O900\` and an index \`orders-by-status:PAID\`, you must specify how to keep them consistent. Some products support multi-key transactions within certain boundaries; others do not.

### 2.5. Q5 — Frequently Bought Together

A key–value store does not inherently know which \`Product\` items connect to \`P101\` through orders. A common optimization for frequent reads is maintaining a pre-aggregated value:

~~~text
frequently-bought-with:P101
  -> [{"productId":"P205","coPurchaseCount":125}, ...]
~~~

This value requires an update pipeline after order confirmation, rules for cancellations/returns, and acceptance of update lag if processed asynchronously.

**Key–value modeling mindset:** Design **keys around known read/write operations**; add secondary keys or self-maintained indexes for other queries. Very well suited for ID lookups, sessions, caching, and simple state; ad-hoc combinatorial queries usually require extra mechanisms.

## 3. Document Model: Grouping Co-Used Data Together

### 3.1. Representation

Document databases store nested structured documents, typically JSON-like/BSON. We can create collections \`customers\`, \`products\`, and \`orders\`.

Example document in \`orders\`:

~~~json
{
  "_id": "O900",
  "customerId": "U42",
  "createdAt": "2026-11-14T02:30:00Z",
  "status": "PENDING",
  "totalVnd": 1000000,
  "lines": [
    {
      "productId": "P101",
      "nameAtPurchase": "Headphones",
      "quantity": 2,
      "unitPriceVnd": 450000
    },
    {
      "productId": "P205",
      "nameAtPurchase": "Charging cable",
      "quantity": 1,
      "unitPriceVnd": 100000
    }
  ]
}
~~~

\`customerId\` and \`productId\` are **logical references**. The \`lines\` array is **embedded** inside the order. Product name and unit price at purchase time are stored as a snapshot so historical data remains unchanged when the product catalog changes.

Separate product document:

~~~json
{
  "_id": "P101",
  "name": "Headphones",
  "currentPriceVnd": 450000,
  "active": true
}
~~~

### 3.2. Q1 — View Order Details

Using illustrative MongoDB syntax:

~~~javascript
db.orders.findOne({ _id: "O900" });
~~~

Order metadata and line items can be read in a single document. This shape aligns closely with what the order-detail API returns.

On the flip side, embedding everything into the document—thousands of shipping events, payment logs, all reviews—can cause unbounded document growth, excessive reads, and write contention. Only embed data with bounded size and matching lifecycle.

### 3.3. Q2 — View Purchase History

~~~javascript
db.orders
  .find({ customerId: "U42" }, { _id: 1, createdAt: 1, status: 1, totalVnd: 1 })
  .sort({ createdAt: -1, _id: -1 })
  .limit(10);
~~~

For this workload, an index such as \`{ customerId: 1, createdAt: -1, _id: -1 }\` is typically a good candidate. The concrete index must be verified against the query plan and target product.

Document stores allow querying by fields, yet **that does not mean every filter and sort is fast**. Unindexed queries or large aggregations can still be expensive.

### 3.4. Q3 — Conditional Status Transition

~~~javascript
const result = db.orders.updateOne(
  { _id: "O900", status: "PENDING" },
  { $set: { status: "PAID" } }
);

// Check result.matchedCount/result.modifiedCount
// to distinguish a successful status transition from an already-changed status.
~~~

The example uses a conditional update to prevent two concurrent attempts from transitioning an order from \`PENDING\` to \`PAID\`. In products supporting single-document atomic updates, this update boundary is an advantage of co-locating order status with order details. If inventory and payment must also be updated atomically across separate documents, use appropriate transactions or business orchestration; multi-document atomicity cannot be assumed from a single \`updateOne\`.

### 3.5. Q5 — Frequently Bought Together

Because \`orders.lines\` contains the list of products, an aggregation pipeline can filter completed orders containing \`P101\`, unwind \`lines\`, exclude \`P101\`, group by \`productId\`, and count. While this can leverage an initial index, scan volume, intermediate memory, and aggregation cost grow as data scales.

If Q5 is called continuously, a **pre-aggregated table/document** or separate analytics pipeline may be needed rather than re-scanning all purchase history on every view.

**Document modeling mindset:** Choose **document boundaries around what is frequently read and updated together**. This model is convenient for business objects with nested structures and evolving attributes, yet still requires indexes, size bounds, duplicate control, and transaction design.

## 4. Wide-Column Model: Designing Tables Around Queries and Partition Keys

### 4.1. What Is Wide-Column?

In Apache Cassandra / ScyllaDB style systems, data is organized into tables with a **partition key** and **clustering columns**. Rows sharing a partition key can be stored adjacent to each other in clustering order to serve key and range queries.

This is **different from columnar analytical databases** such as data warehouses that read individual columns across many rows. The term “wide-column” in NoSQL emphasizes partitioned/column-family table modeling and access-path-driven design; it does not imply arbitrary ad-hoc analytical column scans are fast.

In this model, we intentionally create **multiple tables holding duplicated data** so each important query has an efficient read path.

### 4.2. Representing the Same Order

Illustrative CQL example (Cassandra style):

~~~sql
-- Q1: retrieve main order details by orderId
CREATE TABLE order_by_id (
    order_id text PRIMARY KEY,
    customer_id text,
    created_at timestamp,
    status text,
    total_vnd bigint
);

-- Q1: retrieve line items belonging to an order
CREATE TABLE order_lines_by_order (
    order_id text,
    line_no int,
    product_id text,
    name_at_purchase text,
    quantity int,
    unit_price_vnd bigint,
    PRIMARY KEY ((order_id), line_no)
);

-- Q2: list orders by customer and month, newest first
CREATE TABLE orders_by_customer_month (
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

-- Q4: retrieve product by ID
CREATE TABLE product_by_id (
    product_id text PRIMARY KEY,
    name text,
    current_price_vnd bigint,
    active boolean
);
~~~

One order \`O900\` is stored across **multiple representations**:

~~~text
order_by_id
  order_id=O900 -> customer_id=U42, status=PENDING, total=1000000

order_lines_by_order
  partition: order_id=O900
    line_no=1 -> P101, quantity=2, unit_price=450000
    line_no=2 -> P205, quantity=1, unit_price=100000

orders_by_customer_month
  partition: (customer_id=U42, month_bucket=2026-11)
    (2026-11-14T02:30:00Z, O900) -> status=PENDING, total=1000000
~~~

Storing the \`PENDING\` status in both \`order_by_id\` and \`orders_by_customer_month\` makes Q1 and Q2 fast, at the expense of **keeping copies consistent** when the status changes.

### 4.3. Q1 — Reading an Order

~~~sql
SELECT * FROM order_by_id WHERE order_id = 'O900';

SELECT *
FROM order_lines_by_order
WHERE order_id = 'O900';
~~~

Both queries target exact partition keys and can perform efficiently with proper partition sizes. The application combines the results into one DTO/API response.

### 4.4. Q2 — Reading a Customer's Newest Orders

~~~sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_customer_month
WHERE customer_id = 'U42' AND month_bucket = '2026-11'
LIMIT 10;
~~~

Clustering order stores the newest rows first within the monthly partition. If the current month has fewer than 10 orders, the application must query the previous month and merge results.

**Why include \`month_bucket\`?** If a customer places millions of orders, putting all of them in a single partition can create an oversized, hard-to-operate partition. Monthly bucketing is one option to consider; the right bucket size depends on order rate, time span, and actual load. A hyper-active buyer may need smaller buckets; an infrequent buyer may not need bucketing at all.

Do not expect a query like:

~~~sql
-- Illustrates a query incompatible with the key of the table above:
SELECT * FROM orders_by_customer_month
WHERE status = 'PAID';
~~~

to run well without additional design. In Cassandra-like CQL, you typically need another table keyed by \`status\` if this is an important business query, or use an appropriate search/analytics engine.

### 4.5. Q3 — Updating Status and Duplicated Data

In this schema, status appears in two tables. Transitioning from \`PENDING\` to \`PAID\` raises two issues:

1. **Business precondition:** transition only while the order is still \`PENDING\`. Conditional updates / lightweight transactions may be considered on the authoritative status table if supported by the product, factoring in their cost and scope.
2. **Synchronizing query views:** the customer-history table must also be updated via a coordinated write flow, events, or safe retry/repair mechanisms on failure.

Do not assume two \`UPDATE\` statements across two partitions/tables are automatically atomic like a SQL transaction. Depending on the technology, batch writes may group writes together yet **are not equivalent to a general multi-record ACID transaction**.

An alternative is storing only \`orderId\` and timestamp in \`orders_by_customer_month\`, then fetching status from \`order_by_id\`. That eliminates duplicating status while adding round trips whenever Q2 must display each order's status. This is a trade-off between **read cost** and **write synchronization cost**.

### 4.6. Q5 — Frequently Bought Together

The current tables are optimized around \`orderId\` and \`customerId\`, not the reverse query “orders containing \`P101\`.” You can add a table such as \`order_lines_by_product\` partitioned/bucketed by \`productId\`, or run analytics over an order event stream and store precomputed results in \`co_purchase_by_product\`.

If \`P101\` is a top-selling item, a partition keyed solely by \`productId\` easily becomes hot/oversized. Time bucketing, sharding, and aggregation strategies must be evaluated.

**Wide-column modeling mindset:** **Write down the query list first, then design partition/clustering keys for each primary query.** Key-based access speed can be excellent, whereas unexpected queries and multi-view updates quickly add complexity.

## 5. Graph Model: Storing Entities and Relationships as First-Class Data

### 5.1. Representation

Graph databases typically use **nodes**, **relationships/edges**, and **properties**. Instead of embedding all connections inside an order or building manual index keys, this model directly expresses “customer placed order,” “order has line item,” and “line item points to product.”

Suggested node types:

- \`Customer {id, name}\`
- \`Order {id, createdAt, status, totalVnd}\`
- \`OrderLine {id, lineNo, quantity, unitPriceVnd, nameAtPurchase}\`
- \`Product {id, name, currentPriceVnd}\`

And edge types:

- \`(Customer)-[:PLACED]->(Order)\`
- \`(Order)-[:HAS_LINE]->(OrderLine)\`
- \`(OrderLine)-[:FOR_PRODUCT]->(Product)\`

~~~mermaid
flowchart LR
    U["Customer U42"] -->|PLACED| O["Order O900"]
    O -->|HAS_LINE| L1["OrderLine O900-1<br/>qty=2, price=450000"]
    O -->|HAS_LINE| L2["OrderLine O900-2<br/>qty=1, price=100000"]
    L1 -->|FOR_PRODUCT| P1["Product P101"]
    L2 -->|FOR_PRODUCT| P2["Product P205"]
~~~

For simpler domains, \`quantity\` and \`unitPriceVnd\` could live on a \`CONTAINS\` edge from `Order` to `Product`. However, using a dedicated \`OrderLine\` node lets you represent line IDs, price history, per-line refunds, and future attributes cleanly. That is a modeling choice, not a requirement of all graph databases.

### 5.2. Creating Sample Data

Neo4j-style Cypher example:

~~~cypher
CREATE (u:Customer {id: 'U42', name: 'Nguyen Lan'})
CREATE (p1:Product {id: 'P101', name: 'Headphones', currentPriceVnd: 450000})
CREATE (p2:Product {id: 'P205', name: 'Charging cable', currentPriceVnd: 100000})
CREATE (o:Order {
  id: 'O900',
  createdAt: datetime('2026-11-14T02:30:00Z'),
  status: 'PENDING',
  totalVnd: 1000000
})
CREATE (l1:OrderLine {
  id: 'O900-1', lineNo: 1, quantity: 2,
  unitPriceVnd: 450000, nameAtPurchase: 'Headphones'
})
CREATE (l2:OrderLine {
  id: 'O900-2', lineNo: 2, quantity: 1,
  unitPriceVnd: 100000, nameAtPurchase: 'Charging cable'
})
CREATE (u)-[:PLACED]->(o)
CREATE (o)-[:HAS_LINE]->(l1)
CREATE (o)-[:HAS_LINE]->(l2)
CREATE (l1)-[:FOR_PRODUCT]->(p1)
CREATE (l2)-[:FOR_PRODUCT]->(p2);
~~~

These statements **only illustrate the representation**, assuming an empty test database. In real systems, configure uniqueness constraints/indexes on IDs and use \`MERGE\` or guarded creation so retried requests do not create duplicates.

### 5.3. Q1 — View an Order and Its Items

~~~cypher
MATCH (o:Order {id: 'O900'})-[:HAS_LINE]->(line:OrderLine)
MATCH (line)-[:FOR_PRODUCT]->(p:Product)
RETURN o.id AS orderId, o.status AS status,
       line.lineNo AS lineNo, line.quantity AS quantity,
       line.unitPriceVnd AS purchasePrice, p.id AS productId
ORDER BY lineNo;
~~~

The query starts from an order looked up by ID and **traverses** edges to line items and products. Relational links are explicit; in exchange, fetching a small order object may require traversing more edges compared to a document that already embeds \`lines\`.

### 5.4. Q2 — View Purchase History

~~~cypher
MATCH (u:Customer {id: 'U42'})-[:PLACED]->(o:Order)
RETURN o.id AS orderId, o.createdAt AS createdAt,
       o.status AS status, o.totalVnd AS totalVnd
ORDER BY createdAt DESC
LIMIT 10;
~~~

The graph clearly expresses \`Customer → Order\`; however, for a customer with very many orders, traversing and sorting can carry noticeable cost. Measure in practice, index appropriately, or design a specialized access path if Q2 is a hot path.

### 5.5. Q3 — Safe Status Transition

~~~cypher
MATCH (o:Order {id: 'O900', status: 'PENDING'})
SET o.status = 'PAID'
RETURN o.id AS orderId, o.status AS newStatus;
~~~

This is an example of conditional update syntax, **not by itself proof of concurrency safety in all scenarios**. For payments, you need the transaction/locking/optimistic concurrency mechanisms offered by the product, business constraints, and idempotency keys. You must also distinguish when no row matches because the order was already paid versus because the order does not exist.

### 5.6. Q5 — Finding Frequently Bought-Together Products

Here the graph shines: starting from product \`P101\`, traverse through order lines to the orders containing it, and onward to other products in the same orders.

~~~cypher
MATCH (target:Product {id: 'P101'})<-[:FOR_PRODUCT]-(a:OrderLine)
      <-[:HAS_LINE]-(o:Order)-[:HAS_LINE]->(b:OrderLine)
      -[:FOR_PRODUCT]->(other:Product)
WHERE other.id <> target.id AND o.status = 'PAID'
RETURN other.id AS productId,
       other.name AS productName,
       count(DISTINCT o) AS ordersBoughtTogether
ORDER BY ordersBoughtTogether DESC
LIMIT 10;
~~~

Here \`count(DISTINCT o)\` counts **the number of orders containing both products**, not the total unit count sold. If an order has multiple lines for the same product, \`DISTINCT\` prevents double-counting the order.

Graphs are convenient when queries involve **flexible multi-hop relationships**, such as customers buying overlapping bundles, multi-level product recommendations, connected routes, or access rights dependent on relationship chains. Yet traversing supernodes with huge degrees or unbounded expansions remains expensive. Never assume a graph is always faster for every query.

**Graph modeling mindset:** Identify **entities, relationship types, and query paths**. Ideal when relationships are central to the product and multi-hop traversal is needed; pure key lookups may not justify this complexity.

## 6. Putting the Four Representations Side by Side

### 6.1. Data Shape

| Aspect | Key–value | Document | Wide-column | Graph |
| --- | --- | --- | --- | --- |
| Primary data unit | Key → value | Document with fields and arrays | Row in a partition, ordered by clustering key | Nodes and relationships with properties |
| Representing \`O900\` | Value at \`order:O900\` | Document \`orders._id = O900\` | Row in \`order_by_id\` + rows in \`order_lines_by_order\` | \`Order\` node linked to \`OrderLine\` nodes |
| Representing \`U42\` placed \`O900\` | Secondary index / key list | \`customerId\` field inside order | \`orders_by_customer_month\` table | \`PLACED\` edge |
| Representing items in order | Array inside value | Nested \`lines\` array | Rows sharing \`order_id\` partition | \`OrderLine -[:FOR_PRODUCT]-> Product\` |
| Serving Q2 fast | Self-maintained index key | Index on \`customerId\`, \`createdAt\` | Table by \`customerId\` + bucket + clustering | Traverse edges from Customer, optimize query if needed |
| Serving Q5 | Pre-built aggregate value | Aggregation or pre-aggregation | Auxiliary query table / aggregation pipeline | Traverse relationship paths and count |
| Main challenges | Off-key queries and index sync | Document bloat, indexes, update boundaries | Multiple query tables, duplicate writes, hot partitions | Supernodes, heavy traversals, operational complexity |

**Note:** This comparison table is at the **conceptual model level**, not a feature guarantee or benchmark of specific products. Redis, DynamoDB, MongoDB, Cassandra, Neo4j, etc. differ in transactions, indexing, TTL, search, and distribution mechanics; verify the target system before deployment.

### 6.2. Scenario-by-Scenario Comparison

| Requirement | Typically favorable design | Reason |
| --- | --- | --- |
| Q1: fetch order by ID | Key–value, document; wide-column with \`orderId\` partition | Predefined access path; order data is co-located |
| Q2: sorted purchase history | Document with index; wide-column with clustering; key–value with secondary index | Customer + time queries require organizing/indexing on those exact keys |
| Q3: status update | Model with matching update boundary and conditional writes | Needs concurrency safety and retry idempotency |
| Q4: fetch product by ID | All four given an ID lookup | Simple lookup; not by itself a reason to pick graph or document |
| Q5: co-purchased products | Graph expresses path naturally; others can pre-aggregate | Complexity comes from hops linking orders and products, query frequency, and scale |

Do not read “typically favorable” as an absolute performance conclusion. For instance, a precomputed aggregate in key–value can answer Q5 extremely fast; in return, the system pays for computation, synchronization, and refresh pipelines.

## 7. Tracing a Business Change Across All Four Models

Suppose the store **changes the current price of \`P101\` from 450,000 to 470,000 VND**. Order \`O900\` already placed **must retain the unit price of 450,000 VND**. Each model enforces the same rule:

| Model | Update active catalog price | Preserve order history |
| --- | --- | --- |
| Key–value | Write new \`product:P101\` value | \`order:O900.lines[0].unitPriceVnd\` stays unchanged |
| Document | Update \`products\` document for \`P101\` | \`orders.lines.unitPriceVnd\` is a snapshot, untouched |
| Wide-column | Update \`product_by_id.current_price_vnd\` | \`order_lines_by_order.unit_price_vnd\` stays at purchase price |
| Graph | Update \`Product.currentPriceVnd\` property | \`OrderLine.unitPriceVnd\` stores its own snapshot |

If an order only stored \`productId\` and always read \`currentPrice\` from the product when displaying the order, **all four models would be business-incorrect**. A data model does not replace distinguishing which attributes represent **current state** versus **immutable historical snapshots**.

Consider another change: “Allow viewing every product that a customer's relatives bought and rated highly.” A graph can traverse \`Customer → KNOWS → Customer → PLACED → Order → Product → REVIEW\` directly. With the other three models, you typically need multiple queries, composite indexes, or precomputation pipelines. This is why **the types of questions a product must answer** can matter more than what the data superficially looks like.

## 8. Same Business Domain, Different Consistency Boundaries

When placing and paying for order \`O900\`, saving data is not enough; the system must uphold invariants:

- A single \`orderId\` must not create two distinct orders.
- Order total must match line items and locked pricing rules.
- Re-processing a duplicate payment event must not record multiple charges.
- Read views used for purchase history may need updating when order status transitions.

Whether invariants can be enforced depends on **specific transactional features and data boundaries**, not on the label “NoSQL”.

### 8.1. Update Scope

| Model | Common design boundary | What to verify in the concrete product |
| --- | --- | --- |
| Key–value | One or more keys | CAS/conditional writes, multi-key transactions, retries, and secondary indexes |
| Document | One document as the natural grouping unit | Atomic updates, multi-document transactions, conflict handling |
| Wide-column | A query-driven partition/row/table | Conditional updates, batch semantics, consistency levels, syncing logical copies |
| Graph | A set of nodes and relationships in a traversal/write | Transactions, locking/update contention, uniqueness constraints |

**Example:** When an order changes from \`PENDING\` to \`PAID\`, if \`orders_by_customer_month\` has not yet updated, Q1 and Q2 can temporarily show conflicting statuses. The design must specify required consistency, sync mechanism, retries, and self-healing when a pipeline fails. If the business requires immediate reads to always be accurate, asynchronous updates cannot simply be accepted by default.

### 8.2. Do Not Equate “Denormalization” with “Corrupt Data”

Embedding price snapshots, storing per-customer key lists, or creating \`orders_by_customer_month\` are all forms of **intentional data duplication** to optimize read paths. Duplicated data works cleanly when four rules are clear:

1. **Source of truth:** which field determines the authoritative state?
2. **How copies are derived:** synchronous writes, events, CDC, batch, or scheduled jobs?
3. **Acceptable lag:** how stale may Q2 be during updates?
4. **Repair mechanism:** after errors, how is auxiliary data rebuilt?

Without these rules, the same business domain can return contradictory answers across different APIs.

## 9. Choosing a Model from Workload, Not Technology Name

To evaluate practically, write out business questions like Q1–Q5 along with traffic volume, data size, key distribution, and target latency. Then estimate read and write costs.

Example initial decision guide:

| Prominent system characteristic | Model to evaluate first | Still must verify |
| --- | --- | --- |
| Most requests read/write objects by ID with fairly simple values | Key–value | Secondary indexes, multi-key atomicity, value sizes, hot keys |
| APIs regularly accept/return nested objects, filter and index on fields | Document | Document size, embedded array growth, indexes, transactions |
| High throughput, repeated queries by partition key and bounded time ranges | Wide-column | Partition size, skew, clustering, auxiliary table count, consistency |
| Product value lies in multi-level relationships, path queries evolve often | Graph | Node degrees, traversal depth, scalability, indexes, transactions |

In practice, **one product can use multiple models**: document store for orders, key–value for cart caching, a search engine for product search, and graph for relationship recommendations. This improves query fit per workload while increasing operational, synchronization, access-control, and cross-system failure complexity; add components only when clearly justified.

### Pragmatic Design Workflow

1. **Write read/write requirements first:** pick the 5–10 most frequent queries, specifying keys, filters, sorting, pagination, and conditional updates.
2. **Mark co-occurring data:** which fields always appear in Q1; which are immutable history; which change at independent rates?
3. **Sketch a representation for each candidate model:** using concrete keys, document boundaries, partition/clustering keys, or nodes/edges.
4. **Trace a real lifecycle:** create order → view history → pay → change product price → refund/cancel. List every place that must be written/updated.
5. **Calculate reads, writes, and sizes:** queries per API call, bytes transferred, logical copies, indexes, and fan-out.
6. **Load-test realistically:** check p95/p99 latency, hot keys, oversized records, large result sets, and failures mid-write.
7. **Choose on verifiable criteria:** business fit, latency, correctness, complexity, and team operational readiness.

## 10. Common Modeling Mistakes

**Mistake 1 — Using one structure for every question.** For instance, storing only \`order:O900\` keys yet needing to query thousands of orders by \`customerId\` and \`status\` without an index. Required access paths must be designed upfront.

**Mistake 2 — Unbounded embedding.** Embedding every shipping event inside an order document lets you fetch everything at once, yet bloats documents, slows updates, and risks hitting size limits. Separate core order data from unbounded event streams.

**Mistake 3 — Picking a partition key just because it is easy to write.** In wide-column stores, an \`orders_by_customer\` table partitioned solely by \`customerId\` can grow huge for heavy buyers; partitioning by \`status\` can funnel every \`PAID\` order into one hot group. Pick partitions based on access distribution and practical bounds.

**Mistake 4 — Thinking graphs automatically solve every join.** Multi-hop traversals are expressive, yet queries touching high-degree supernodes or scanning most of the graph remain expensive. Bound depth, filter early, and benchmark on real data.

**Mistake 5 — Failing to distinguish current data from historical data.** Using active catalog prices to display old order totals is a business bug no matter how fast the query runs.

**Mistake 6 — Assuming multi-object operations are always atomic.** Updating order status, inventory, payment, and secondary indexes requires an explicitly designed consistency workflow; one successful write API call does not prove all downstream steps succeeded.

## 11. Self-Practice Exercise

Using the same store example, add requirement **Q6: “Return the 20 most recent orders with status \`PAID\` for customer \`U42\`, newest first”**.

Guidance for thinking through each model:

- **Key–value:** do you need \`customer-paid-orders:U42\`, or fetch the order list and filter? On \`PENDING → PAID\`, how is the list synchronized?
- **Document:** query \`{customerId: "U42", status: "PAID"}\` with sort and limit; which compound index should be evaluated?
- **Wide-column:** does the existing table serve this well, or do you need \`paid_orders_by_customer_month\` / a \`status\`-aware key design? Where must status updates be written?
- **Graph:** traverse \`Customer -[:PLACED]-> Order\` filtering \`o.status = "PAID"\` and sorting; what happens when one customer has millions of orders?

Pick one option and justify it in terms of **operation count, access paths, and update cost**, rather than merely naming a database category.

## Conclusion

The four models express the same fact—“Nguyen Lan placed order O900 containing P101 and P205”—while emphasizing different data units:

- **Key–value** centers on the **key used to locate a value**.
- **Document** centers on the **object boundary read or modified together**.
- **Wide-column** centers on **partitions and row ordering serving designed queries**.
- **Graph** centers on **relationships and paths between entities**.

No model wins in every scenario. The same business domain is modeled well only when data structures support actual queries, protect invariants such as purchase-time pricing, and provide clear strategies for concurrent access, duplicated data, and growth.

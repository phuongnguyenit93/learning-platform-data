# Flow from Business Requirements to Queries, Storage Models, and Observable Results

A sound NoSQL design decision begins with the question **what must the system answer for users, and under what conditions**, before moving on to collections, documents, keys, or indexes. The same dataset can be organized in multiple ways; the right approach depends on critical read/write paths, data scale, consistency requirements, and the results that must be observed.

In this lesson, we trace a requirement from business language down to a concrete MongoDB query. MongoDB is used to illustrate document-oriented NoSQL design thinking; the same analytical process applies to key–value, wide-column, and graph databases, even though query syntax and storage models differ.

## 1. Seeing the Whole Flow Before Choosing Technology

~~~mermaid
flowchart TD
    A["Business requirement: who needs to see what?"] --> B["Access contract: filtering, sorting, limits, freshness"]
    B --> C["Access patterns: which reads/writes are frequent and critical?"]
    C --> D["Storage model: document, key, relationships, read replicas"]
    D --> E["Indexes and executed query"]
    E --> F["Returned results and displayed data"]
    F --> G["Observation: accurate data? fast? consistent?"]
    G -->|Does not meet requirements| B
    G -->|Meets requirements| H["Record the contract and monitor as load changes"]
~~~

Each arrow represents an explainable decision:

1. **Business rules** define who is acting, what constitutes a successful action, and what is considered correct.
2. **The access contract** translates that description into filter criteria, sort order, pagination, returned fields, and data freshness.
3. **Access patterns** reveal which paths must be optimized first. For instance, looking up one order by ID, listing orders by customer, and recording payment status are three distinct operations.
4. **The storage model** decides which data sits together, which data references other data, and when read replicas are needed.
5. **Queries and indexes** implement the contract at controlled cost.
6. **Observation** checks returned data, UI state, and execution metrics against the original requirement.

NoSQL does not mean "no schema needed." Schema still exists in data structures, application conventions, and business constraints. Document flexibility cannot replace defining invariants such as order ownership or how totals are calculated.

## 2. Starting from a Specific Business Requirement

Suppose the product team presents this requirement:

> When a customer opens the **My Orders** page, display the **3 most recent paid orders** belonging to that customer. Each row shows the order ID, order timestamp, total amount, and up to 2 item names as a preview. When opening the detail view, the user must see all items and the prices at the time of purchase.

The requirement still leaves several points to clarify. For this learning example, we lock down these assumptions:

| Aspect | Agreed Business Rule | Technical Impact |
|---|---|---|
| Viewer | Only view orders belonging to the authenticated account | Always filter by **customerId** taken from the auth context |
| "Paid" | **paymentStatus = PAID**; independent of shipping status | Must not filter by **shippingStatus** by mistake |
| "Most recent" | Descending by **createdAt**, then by **_id** as a tie-breaker | Deterministic order is required even when multiple orders share a timestamp |
| Count | At most 3 orders on the first page | Enforce the limit at the database level |
| Item preview | At most the first 2 elements of **items** | Return only the data needed for list display |
| Detail view | Show all items of a single specific order | Use a dedicated query for details |
| Historical prices | Item name, quantity, and unit price at purchase stay unchanged if the catalog changes | Store an item **snapshot** inside the order |
| Currency and time | VND amounts stored as integers; timestamps stored in UTC | Avoid currency rounding errors and timezone ambiguity |

To practice performance thinking, we can set a hypothetical target: "first-page query processing time at p95 must not exceed 200 ms under defined load." This is **a target to test against**, not a measured figure or a guarantee provided automatically by MongoDB.

From the requirement, we write an easily verifiable contract:

~~~text
Input:
  customerId = c7 (taken from authenticated identity)
  limit = 3

Filter:
  customerId == c7
  paymentStatus == PAID

Order:
  createdAt DESC, _id DESC

Output per row:
  _id, createdAt, orderTotal, currency, items[0..1]

Detail:
  (_id == orderId) AND (customerId == c7)
  return all items
~~~

The core point: before choosing how to store data, we already know precisely **what question the query must answer**. Without clearly writing this contract first, debates over "should we embed or reference?" usually happen prematurely.

## 3. From Contract to Access Patterns

Do not turn entity names like "Customer — Order — Product" directly into a storage design. First, list the application's real operations.

| Access Pattern | Inputs | Expected Output | Load Characteristics |
|---|---|---|---|
| View list of paid orders | customerId, limit, cursor | Latest orders, minimal fields | Frequent reads, latency-sensitive |
| View details of one order | customerId, orderId | One order and full items | Key-based read |
| Mark payment succeeded | orderId, payment event identifier | Business-level single-execution status update | Writes must be idempotent |
| Daily revenue statistics | date range, reporting group | Aggregated figures | Scans/aggregations, may need a separate data path |

A single collection does not have to optimize equally for all four access paths. List and detail views are the two central flows of this problem; revenue statistics are noted so we do not falsely assume one index serves every query efficiently.

In NoSQL, a helpful guiding question is:

> If the application runs this query thousands of times per minute, which data needs to sit close together so that read count, fetched data volume, and join operations stay bounded?

"Sitting close together" here can mean inside the same document, same partition, same key-space, or the same pre-built record for a read path; how it is implemented depends on the NoSQL type.

## 4. Choosing Document Boundaries by Read and Update Units

For this example, an order is a natural **aggregate**: a user opens an order and needs to view its items, total amount, and payment status. We can store one document per order:

~~~javascript
{
  _id: "o104",
  customerId: "c7",
  paymentStatus: "PAID",
  shippingStatus: "PACKING",
  createdAt: ISODate("2026-10-07T10:00:00Z"),
  orderTotal: 280000,
  currency: "VND",
  items: [
    { sku: "PEN", title: "Pen", quantity: 1, unitPrice: 80000 },
    { sku: "BOOK", title: "Notebook", quantity: 2, unitPrice: 50000 },
    { sku: "BAG", title: "Bag", quantity: 1, unitPrice: 100000 }
  ]
}
~~~

In this document, **orderTotal = 80,000 + 2 × 50,000 + 100,000 = 280,000 VND**. The **title** and **unitPrice** fields in **items** are a transaction snapshot, not catalog data re-fetched at current prices.

Reasons for embedding **items**:

- The order detail view reads all items together; no need to join individual items from another collection just to render an invoice.
- When an order is confirmed, its line items and total belong to the same business boundary; updates within one document are atomic at the document level in MongoDB.
- Historical product prices and names must remain immutable against catalog changes.

However, we must state the condition explicitly: this design assumes each order has a **reasonably bounded** number of items. If an order could hold millions of lines, embedding everything would create oversized documents, increase read/write costs, and risk hitting MongoDB's document size limit. In that case, you could place order headers in **orders** and line items in **order_items**, then redesign the detail read path, line-item pagination, and write consistency.

Similarly, you should **not** embed all orders of a customer inside a single customer document: order history grows without bound, concurrent order additions contend on the same document, and time-based pagination becomes difficult to manage.

Distinguish two categories of data:

| Data | Role | Illustrative Handling |
|---|---|---|
| Product catalog | Active prices and names, subject to change | Maintained in a separate data source |
| Order items snapshot | Transacted prices, names, quantities | Embedded in order; kept stable after confirmation |
| orderTotal | Finalized order amount | Written with the order; total invariant checked at creation |
| paymentStatus | Mutable business state | Updated via controlled payment workflow |
| customerId | Separates owners and access paths | Stored on every order and always checked on read |

Duplicating **title** and **unitPrice** here is **intentional denormalization to preserve transaction history**. Denormalization must have a business reason, update rules, and clear awareness of storage overhead; it does not mean copying every field everywhere.

## 5. Creating a Sample Dataset and Real Queries

The examples below use **mongosh** syntax. The data is completely synthetic and the commands can run in a test database.

~~~javascript
db.orders.insertMany([
  {
    _id: "o101", customerId: "c7", paymentStatus: "PAID",
    createdAt: ISODate("2026-10-04T10:00:00Z"),
    orderTotal: 300000, currency: "VND",
    items: [{ sku: "DESK", title: "Small desk", quantity: 1, unitPrice: 300000 }]
  },
  {
    _id: "o102", customerId: "c7", paymentStatus: "PAID",
    createdAt: ISODate("2026-10-05T10:00:00Z"),
    orderTotal: 450000, currency: "VND",
    items: [
      { sku: "MUG", title: "Mug", quantity: 2, unitPrice: 120000 },
      { sku: "LAMP", title: "Lamp", quantity: 1, unitPrice: 210000 }
    ]
  },
  {
    _id: "o103", customerId: "c7", paymentStatus: "PENDING",
    createdAt: ISODate("2026-10-06T10:00:00Z"),
    orderTotal: 100000, currency: "VND",
    items: [{ sku: "BOOK", title: "Notebook", quantity: 2, unitPrice: 50000 }]
  },
  {
    _id: "o104", customerId: "c7", paymentStatus: "PAID",
    createdAt: ISODate("2026-10-07T10:00:00Z"),
    orderTotal: 280000, currency: "VND",
    items: [
      { sku: "PEN", title: "Pen", quantity: 1, unitPrice: 80000 },
      { sku: "BOOK", title: "Notebook", quantity: 2, unitPrice: 50000 },
      { sku: "BAG", title: "Bag", quantity: 1, unitPrice: 100000 }
    ]
  },
  {
    _id: "o105", customerId: "c7", paymentStatus: "PAID",
    createdAt: ISODate("2026-10-08T10:00:00Z"),
    orderTotal: 120000, currency: "VND",
    items: [{ sku: "MUG", title: "Mug", quantity: 1, unitPrice: 120000 }]
  },
  {
    _id: "o106", customerId: "c9", paymentStatus: "PAID",
    createdAt: ISODate("2026-10-09T10:00:00Z"),
    orderTotal: 990000, currency: "VND",
    items: [{ sku: "CHAIR", title: "Chair", quantity: 1, unitPrice: 990000 }]
  }
]);
~~~

Among these six documents:

- **o103** is newer than o102 but is **PENDING**, so it is excluded.
- **o106** is the newest order in the entire collection but belongs to **c9**, so it does not appear for **c7**.
- **o101** is paid and belongs to c7, but is older than the three latest valid orders.

### List Page Query

~~~javascript
db.orders.find(
  {
    customerId: "c7",
    paymentStatus: "PAID"
  },
  {
    _id: 1,
    createdAt: 1,
    orderTotal: 1,
    currency: 1,
    items: { $slice: 2 }
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(3);
~~~

Reading the query from inside out:

1. The **customerId** predicate restricts results to the rightful owner; the application must pull this value from a verified token/session rather than trusting an arbitrary customer ID sent by the caller.
2. The **paymentStatus** predicate implements the exact meaning of "paid."
3. The projection retrieves only fields needed for the list view; **$slice: 2** limits **items** elements for preview without deleting stored data.
4. **sort** enforces newest-first ordering and uses **_id** to break ties.
5. **limit(3)** caps the number of documents returned by the query.

### Expected Observable Results

With the sample data, the expected order and basic fields are:

| Position | _id | createdAt (UTC) | orderTotal | Preview Items |
|---:|---|---|---:|---|
| 1 | o105 | 2026-10-08 10:00 | 120,000 VND | Mug |
| 2 | o104 | 2026-10-07 10:00 | 280,000 VND | Pen, Notebook |
| 3 | o102 | 2026-10-05 10:00 | 450,000 VND | Mug, Lamp |

Notably, **o104** has three line items in the database, while the list query returns only the first two. When opening the detail view, the UI must show the **Bag** line as well; otherwise, the application mistakenly treated preview data as complete data.

### Detail Query

~~~javascript
db.orders.findOne({
  _id: "o104",
  customerId: "c7"
});
~~~

This query returns document **o104** with all three line items. The **customerId** filter remains essential even though **_id** is unique: key uniqueness alone does not enforce access control. For user **c9**, the same filter with **_id = o104** must return **null**.

## 6. Indexes Are Derived from Query Predicates, Not Column Lists

The list read path filters two fields by equality and sorts by two subsequent fields. A sensible candidate index is:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  paymentStatus: 1,
  createdAt: -1,
  _id: -1
});
~~~

Meaning of the field order:

- **customerId** and **paymentStatus** are equality conditions that narrow down the key range.
- **createdAt** and **_id** match the sort order, giving the database a chance to read the newest keys directly.
- Because the query needs only the first 3 elements, it can stop early under an appropriate execution plan.

An index does not automatically make every query faster. It consumes storage and write-update overhead, and the query planner may still reject it if statistics or data distribution favor another plan. Since the query also reads **items**, this is not a covered query satisfied solely by the index; fetching the underlying documents may still be required.

For the detail query, the default unique index on **_id** usually locates the target document directly. The database still checks **customerId**; adding an extra compound index purely for an **_id** lookup is not necessarily warranted without evidence.

To inspect actual execution behavior, run **explain** on a representative query:

~~~javascript
db.orders.find(
  { customerId: "c7", paymentStatus: "PAID" },
  { _id: 1, createdAt: 1, orderTotal: 1, currency: 1, items: { $slice: 2 } }
)
.sort({ createdAt: -1, _id: -1 })
.limit(3)
.explain("executionStats");
~~~

Signals to interpret:

| Signal | Question to Answer |
|---|---|
| **winningPlan** and stages like **IXSCAN**, **FETCH**, **SORT**, **COLLSCAN** | Did the database traverse an index, fetch documents, or scan the collection? Was an extra in-memory sort step needed? |
| **nReturned** | Does the number of returned documents match the limit? |
| **totalKeysExamined** | How many index keys had to be scanned? |
| **totalDocsExamined** | How many documents had to be read to return those results? |
| **executionTimeMillis** | How long did this explain run take under current conditions? |

In a six-document dataset, timing holds very little value for predicting production performance. You must test at realistic scale, customer distribution, payment ratios, item sizes, and concurrent load. A single run's **executionTimeMillis** does not substitute for application p95 latency; evaluating latency targets requires measuring many requests under defined load.

## 7. Pagination While New Data Continues Arriving

Limiting the first page with **limit(3)** only covers the initial screen. If a customer has many orders, the application needs pagination. Using **skip** with large offsets can force the database to walk past many records before returning the requested page; new records inserted during page transitions can also cause duplicates or skipped items.

With the **createdAt DESC, _id DESC** order, **keyset/cursor pagination** can be used. The first page in the example ends at:

~~~text
lastCreatedAt = 2026-10-05T10:00:00Z
lastId        = o102
~~~

The next page only fetches records whose sort key is **less than** the last pair of the previous page:

~~~javascript
db.orders.find({
  customerId: "c7",
  paymentStatus: "PAID",
  $or: [
    { createdAt: { $lt: ISODate("2026-10-05T10:00:00Z") } },
    {
      createdAt: ISODate("2026-10-05T10:00:00Z"),
      _id: { $lt: "o102" }
    }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(3);
~~~

With the sample data, the next page leaves only **o101**. The second branch in **$or** handles cases where multiple orders share the exact same **createdAt**. In a real application, the cursor should encode both values and be validated against the user's filter. Never let a caller supply another customer's cursor to bypass access control.

Keyset pagination improves stability along the key order, yet it does not automatically create an immutable snapshot of the entire history while data is changing. If the requirement is "export a report as of a single point in time," the problem needs a snapshot mechanism or consistent read timestamp.

## 8. A Syntactically Valid Query Can Still Return Business-Incorrect Results

At least four levels of correctness must be distinguished:

**Correct record set.** Omitting **customerId** can expose another customer's orders. Filtering **shippingStatus = SHIPPED** instead of **paymentStatus = PAID** misinterprets the business definition of "paid."

**Correct values and history.** Pulling **unitPrice** from the current catalog to reconstruct an old invoice can change the total after a promotion. Transaction snapshots preserve the meaning of the amount charged.

**Correct order and response shape.** Without a tie-breaker sort, two orders with identical **createdAt** may swap positions across reads. Returning all items for the list screen bloats payload size; using the preview for the detail page drops needed data.

**Correct timing as observed by the user.** Suppose a payment gateway just reported success, but the webhook updating the order has not yet been processed. A query filtering **PAID** will not see the order yet. This may be an **update-flow and data-freshness issue**, not a bug in the **find** statement.

For this last scenario, define the experience contract explicitly:

- If the UI only confirms "paid" once the database has recorded the appropriate status, the write/read path can be configured so the user reads back their newly confirmed data with matching consistency settings.
- If payment processing is asynchronous, the UI needs a "confirming" state, progress updates, or reconciliation; it should not show final success based solely on a pending request.
- MongoDB offers choices for **read concern**, **write concern**, read preference, and transactions for different consistency requirements. Choose according to deployment topology and business needs; you cannot conclude all NoSQL queries are eventually consistent.

When updating a single order, single-document atomicity helps keep fields of that order consistent. If a business transaction spans multiple documents or external systems like payment gateways, handle transaction boundaries, retries, idempotency, and reconciliation explicitly. A retried request must never record the same payment twice.

## 9. From Query to Evidence-Based Observation

A thorough verification cycle does not stop at "the command succeeded." Check each layer against concrete evidence.

| Layer | Evidence to Observe | What Cannot Be Concluded from That Evidence Alone |
|---|---|---|
| Input data | Orders exist for c7/c9, PAID/PENDING, and fixture timestamps | Production data shares the same distribution as the fixture |
| Business correctness | Results contain o105, o104, o102 in order; no o103/o106 | Every edge case in the real system is covered |
| Response shape | List o104 returns 2 items; detail o104 returns 3 items | The query is payload-optimized under heavy load |
| Authorization | User c9 cannot read o104 through the API | Every other endpoint also enforces access control |
| Query plan | **explain** shows stages and keys/documents examined | p95 latency under concurrent load will definitely meet targets |
| End-user experience | Screen shows accurate orders, amounts, order, and update status | No issues remain around retries, caching, or async data |

The correlation diagram across inputs, query, and outputs can be drawn as follows:

~~~text
Requirement: "3 most recent paid orders for c7"
                     |
                     v
        {customerId: c7, paymentStatus: PAID}
                     |
               SORT + LIMIT 3
                     |
                     v
             [o105, o104, o102]
                     |
       +-------------+--------------+
       |                            |
       v                            v
  List view:                  Open order o104:
  2 preview items             3 full items
       |                            |
       +-------------+--------------+
                     |
                     v
   Verify against contract + observe plan/load
~~~

When results are wrong, trace backward in order: were business rules interpreted accurately; are filters and permissions right; was the data actually written; did projection/sort drop information; and finally inspect indexes and performance tuning. **An index can speed up a query, but it cannot fix a wrong filter condition.**

## 10. When Requirements Change, the Model Must Be Re-Evaluated

Suppose a new requirement arrives:

> Every morning, admins need to view paid daily revenue and the top 10 best-selling products over the past 30 days, with data lagging at most 5 minutes.

The new read path does not start with **customerId** and does not merely fetch a few recent orders. An index built for per-customer order lists does not automatically fit system-wide revenue aggregation.

At this point, walk through the original flow again:

1. Define **revenue rules**: counted at payment time or order creation time? Are refunds and cancellations subtracted? Which timezone defines "a day"?
2. Define **freshness**: a 5-minute lag allows asynchronous summary tables/documents; if instant precision is required, approaches and costs change.
3. Define the **access pattern**: reading daily totals and product rankings rather than fetching orders for one customer.
4. Evaluate options: aggregation over orders with suitable indexes and allowable load, or building a **read model / materialized view** pre-storing daily and product metrics.
5. Define **read-model update rules**: handling duplicate events, late updates, refunds, backfills, and reconciliation against source orders.
6. Monitor **data drift and sync lag**, alongside dashboard query execution times.

A pre-built read model shifts cost from "recomputing every time someone opens the dashboard" to "updating figures when events occur." In return, it introduces synchronization and consistency challenges for replicated data. Do not add a read model merely because "NoSQL encourages denormalization"; require a concrete query and evidence that the benefit justifies the cost.

## 11. How Does This Thinking Apply to Other NoSQL Types?

| Storage Type | Typical Leading Design Question | Illustration with the Order Requirement |
|---|---|---|
| Document database | Which fields are usually read/updated together as an aggregate? | One document for the order and item snapshot |
| Key–value | Which key enables fast retrieval? Where should list indexes be maintained? | Looking up details by orderId is natural; listing by customer requires an extra access structure |
| Wide-column | Which partition key and clustering order serve the query with bounded partitions read? | Partition orders by customerId, consider time bucketing for customers with huge histories |
| Graph database | Do queries need multi-hop traversals across varying depths? | More useful for exploring customer–product–referral networks; time-ordered order lists are rarely reason enough for a graph |

There is no single "standard NoSQL model" fitting every workload. Access operations, consistency, growth, partitionability, data evolution, and concrete operations determine the choice.

## 12. Practice Scenarios: From User Statements to Evidence

**Scenario A.** Product changes the requirement to "display the 3 most recent orders, including unpaid orders; unpaid orders must display a warning badge." Identify which part of the filter changes, which extra field must be returned, whether the current index remains sensible, and what the expected output from the six sample documents will be.

**Scenario B.** Two orders from the same customer have the exact same **createdAt**. Explain why sorting only by **createdAt** is insufficient for pagination and write the cursor condition for descending order on the **(createdAt, _id)** pair.

**Scenario C.** Each order can contain hundreds of thousands of line items because customers place wholesale orders. Re-evaluate the document boundary, detail read path, item pagination, and how to keep **orderTotal** accurate across multiple writes.

When solving these scenarios, follow the same chain: **clarified requirement → access contract → model → query/index → expected output → verification signals**. That is the core skill of NoSQL thinking: seeing the direct connection between what users need, the data we store, and what the system actually returns.

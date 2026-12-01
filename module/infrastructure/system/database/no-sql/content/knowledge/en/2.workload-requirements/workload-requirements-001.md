# Identifying Entities, Relationships, and Business Questions to Answer

## 1. Why Start from the Business Domain?

When building a system using a NoSQL database, the first question should not be “Which collections or tables should we create?”, but rather **“What questions must the system answer, for whom, from which data, and at what speed?”**. The same dataset of customers, products, and orders can be organized very differently depending on whether the application primarily looks up order details, displays purchase history, analyzes revenue, or tracks delivery status in real time.

Three activities should be carried out before deciding on the storage structure:

1. **Identify entities:** Which objects or events have an identity, attributes, and a lifecycle that need to be managed?
2. **Identify relationships:** How do entities link to one another, with what cardinality, optionality, and rules for change?
3. **Identify business questions:** What information do users need to search, filter, sort, aggregate, and update?

This is a domain analysis step, not yet the step for choosing MongoDB, DynamoDB, Cassandra, Redis, a graph database, or designing specific keys. In NoSQL, **the data model is typically driven by data access patterns**; therefore, you must understand entities, relationships, and queries before deciding to embed data, reference it, or create dedicated read models.

After this lesson, you will be able to compile an entity catalog, describe relationships and data integrity, build a catalog of business questions that can be translated into queries, and use those outputs to prepare for data modeling and data ingestion.

## 2. Running Scenario: An Online Retail System

Suppose an enterprise operates an e-commerce website with the following capabilities:

- Customers register accounts, update their profiles, and place multiple orders.
- Each order contains one or more products, with quantities and selling prices at the time of placement.
- An order may go through multiple payment attempts; each attempt may succeed or fail.
- Customer support agents look up orders and their processing progress.
- Operations teams manage inventory per warehouse.
- Business teams track revenue, order counts, and top-selling product groups.

Inputs may come from the ordering system, product catalog, payment gateway, and warehouse management system. Data across these sources may not update synchronously. It is essential to clearly distinguish which source is authoritative for each field, especially for payment status, selling price, and stock quantity.

Treat this as an illustrative scenario: decisions regarding queries, response-time bounds, and storage layouts in this lesson must be confirmed against the business requirements of your actual system.

## 3. Identifying Entities from Business Processes and Language

### 3.1. What Is an Entity?

An **entity** is an object, concept, or event that the system needs to identify, store attributes for, track changes on, or query independently. An entity typically has:

- **Identity:** Customer ID, order ID, product ID, or event ID.
- **Attributes:** Name, status, timestamp, monetary amount, quantity, and related characteristics.
- **Lifecycle:** When it is created, updated, completed, or deactivated.
- **Business rules:** Validity conditions and permitted actions.

Not every noun appearing in requirements must become a separate collection. “Color” might simply be an attribute of a product variant; “shipping address” might be a data structure inside an order; whereas “payment attempt” might need a separate record because it occurs multiple times and must be queried for reconciliation.

### 3.2. How to Discover Entities

Read a business description and mark:

1. **Nouns:** Who or what needs to be managed? For example: customer, order, product, warehouse.
2. **Verbs:** What happens between them? For example: place, contain, pay, store, deliver.
3. **Meaningful events:** When does an occurrence take place? For example: order placement, payment failure, delivery confirmation.
4. **Lookup questions:** Do you need to find or aggregate that object independently of other objects?
5. **Identity rules:** Can two records share the same name yet still be two distinct objects?

For example, from the sentence “A customer places an order containing multiple products; each payment attempt is recorded for reconciliation,” we identify candidate entities **Customer**, **Order**, **Product**, **Order Line**, and **Payment Attempt**. “Containing” and “payment” suggest relationships; “reconciliation” indicates that payment attempts need their own separate history.

### 3.3. Candidate Entity Catalog

| Entity | Proposed Identifier | Core Business Attributes | Rules or Notes |
|---|---|---|---|
| Customer | customerId | Name, contact details, account status | Personal details can change; appropriate access control is required |
| Product | productId; SKU per sellable variant | Name, category, current price, sellable status | Current price differs from the historical selling price in past orders |
| Order | orderId | Customer, placement timestamp, status, total amount | Total amount must follow a consistent calculation rule |
| Order Line | orderId + lineId | Product, SKU, quantity, unit price at purchase time | Two lines may reference the same product across different orders |
| Payment Attempt | paymentAttemptId | Order, provider, amount, status, timestamp | An order may have multiple attempts; duplicate notifications must be handled |
| Warehouse | warehouseId | Warehouse name, location, operational status | A single product can be stored across multiple warehouses |
| Inventory | warehouseId + SKU | Available quantity, reserved quantity, updated timestamp | Definitions of each quantity type must be agreed upon |
| Order Event | orderEventId | Order, event type, timestamp, source | History typically grows monotonically over time |

This catalog is a conceptual model. An entity may become its own collection, an embedded element, an event record, or another storage form depending on query needs. Do not equate **“entity”** with **“physical table/collection”**.

### 3.4. Distinguishing Entities, Attributes, Values, and Events

| Description | Initial Classification | Rationale |
|---|---|---|
| “Customer Nguyen A” | An instance of Customer | Has an identity and multiple attributes |
| “Customer’s phone number” | Attribute | Usually depends on Customer |
| “Order awaiting delivery” | Order and a status value | “Awaiting delivery” is a status, not automatically an entity |
| “Second payment attempt failed” | Event or payment attempt record | Requires timestamp, transaction ID, status, and reconciliation capability |
| “Shipping address selected at checkout” | Snapshot value at placement time | Should preserve history even if the customer edits their profile address |
| “Product category” | Entity or attribute depending on needs | If it has hierarchy, admin permissions, and independent queries, treat it as an entity |

**Check questions:** Does the object have its own identity? Is it created, modified, canceled, queried, or permission-controlled independently? Are there multiple records associated with a single parent object? If the answer is “yes,” the object deserves consideration as a distinct entity at the conceptual level.

## 4. Identifying Relationships, Cardinality, and Integrity Rules

### 4.1. Three Common Relationship Cardinalities

- **One-to-one (1:1):** An account has at most one active configuration profile; the relationship can be optional if the profile has not been created yet.
- **One-to-many (1:N):** A customer has many orders; each order belongs to one customer in the defined scenario.
- **Many-to-many (N:M):** An order contains many products, and a product appears in many orders. **Order Line** represents each occurrence of a product in an order, along with quantity and unit price.

Beyond cardinality, **optionality (mandatory vs. optional)** must be specified. For example, a customer might have zero orders; however, an accepted order must have at least one order line. An order might have zero payment attempts while awaiting buyer action.

### 4.2. Conceptual Relationship Diagram

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_LINE : contains
    PRODUCT ||--o{ ORDER_LINE : appears_in
    ORDER ||--o{ PAYMENT_ATTEMPT : has
    ORDER ||--o{ ORDER_EVENT : emits
    WAREHOUSE ||--o{ INVENTORY : manages
    PRODUCT ||--o{ INVENTORY : stored_at
~~~

The diagram illustrates **business relationships**, without forcing the NoSQL system to create collections matching every box in the diagram. For instance, order lines may be embedded inside the order document, yet they remain a distinct concept that must be defined.

### 4.3. What Else Must Be Documented for Each Relationship?

For each relationship, record at least:

| Aspect | Question to Finalize | Example |
|---|---|---|
| Cardinality and optionality | How many records relate to one record? Can it be empty? | An order has 1..N lines; a customer has 0..N orders |
| Lifecycle ownership | If the parent object is deleted or closed, what happens to child objects? | Closing an account does not mean deleting completed order history |
| Growth rate | Is the number of child items naturally bounded? | Order lines are usually bounded; time-series events can grow continuously |
| Change frequency | Does child data change together with or independently of parent data? | Catalog price changes independently of order history |
| Read needs | Are parent and child frequently fetched together? | The order detail screen needs order totals together with its lines |
| Consistency | Which values must be synchronized immediately? | Rules for deducting or reserving inventory must be explicitly defined |
| Access scope | Who is permitted to view or modify the link? | Only authorized personnel may view customer details |

It is especially important to distinguish **current relationships** from **historical data**. A product may change its name or price, but past invoices or orders must still show the name and price at the time of purchase. Linking to the base product supports management, while a price snapshot preserves history.

### 4.4. Relationships in NoSQL Do Not Mean JOINs

In relational models, tables are typically normalized and combined via foreign keys. In NoSQL, you can:

- **Embed:** Store a group of child data inside the same document when read together and bounded in size.
- **Reference:** Store a related identifier and fetch the referenced object from elsewhere when needed.
- **Intentionally denormalize:** Duplicate selected attributes to serve critical read paths, paired with explicit update rules.
- **Build dedicated read/aggregation models:** Precompute summary or search data when many records and stable performance are required.

There is no single default choice that fits all NoSQL systems. Support for transactions, cross-document queries, partition keys, indexes, and size limits varies by technology.

## 5. Turning Business Goals into Queryable Questions

A requirement like “View revenue” is too vague to design data around. You need to ask further:

- **Users:** Sales staff, customer support, accounting, or executives?
- **Result granularity:** Per order, per customer, per product, per day, or per store?
- **Filter conditions:** Time range, status, category, sales channel, geographic region?
- **Sorting and pagination:** Newest first, top 10, cursor-based next page?
- **Metric semantics:** Is revenue counted at order placement or upon successful payment? Are refunds and cancellations subtracted?
- **Frequency and scale:** How many requests per second? How many records read? How fast does the data grow?
- **Freshness, latency, and consistency:** Must new results appear immediately, or is a delay of a few minutes acceptable?
- **Authorization and sensitive data:** Can users view only their own orders or the entire system?

A sufficiently clear business question becomes a testable **data access pattern**. For example:

> “When a customer opens the Purchase History page, display the 20 most recent orders belonging to the authenticated customer, sorted descending by placement time, supporting next-page loading; return only order ID, placement date, total amount, and status.”

This description provides filter keys, sort order, record count, returned fields, and authorization requirements. It is far more actionable than “Fetch list of orders.”

### 5.1. Sample Business Question Catalog

The timing targets below are **illustrative assumptions for discussion**, not universal NoSQL performance guarantees.

| ID | Business Question | Conditions and Expected Output | Suggested Priority and Freshness |
|---|---|---|---|
| Q01 | Which orders has a customer placed recently? | customerId; 20 orders/page; sorted by placedAt descending | High; near real-time updates |
| Q02 | What are the details of this order? | orderId; order header, line items, selling prices, shipping address at placement | High; accurate to recorded order |
| Q03 | What stage is the order currently in? | orderId; current status, last updated time, and latest event | High; freshness per operational requirements |
| Q04 | How many paid orders were there per day? | Date range, sales channel; paid order count and total paid amount | Medium; batch updates acceptable |
| Q05 | Which products sold the most in the last 30 days? | Date range, category; total quantity sold, top N | Medium; a few minutes lag acceptable |
| Q06 | Which failed payment attempts need review? | Failed status, time range, provider | High for reconciliation team; near real-time |
| Q07 | Which SKUs have available quantity below threshold? | warehouseId, stock threshold; list of SKUs and remaining quantity | High for warehouse ops; freshness must be finalized |
| Q08 | Which orders belong to a customer needing support? | Look up customer by permitted identifier, then fetch recent orders | High; access control required |
| Q09 | What events has an order gone through? | orderId; chronological event sequence, paginated if long | Medium; history must be complete |

**Transactional lookup** questions (Q01–Q03, Q06, Q07) differ fundamentally from **analytical aggregation** questions (Q04–Q05). This may lead to multiple read models, indexes, or a separate analytics store, even though all originate from the same business domain.

### 5.2. Defining Metrics to Avoid Conflicting Results

Two teams may both say “today’s revenue” yet compute different numbers. Before designing the data model, agree on:

- **Timestamp anchor:** Order placement time, payment success time, or delivery completion time?
- **Reporting timezone:** Day according to Vietnam time or UTC? Store timestamps in a single standard (such as UTC), then convert to the reporting timezone.
- **Valid statuses:** How are successful payments, refunded orders, and canceled orders counted?
- **Amount breakdown:** How are taxes, shipping fees, discounts, and refunds handled?
- **Deduplication key:** If an order has multiple payment attempts, how many times is it counted?

For example, one definition could be: **“Daily paid revenue = total successfully collected amounts minus total refunded amounts recorded on that day, in the Asia/Ho_Chi_Minh timezone.”** This is just one possible definition; the business must approve it before it becomes the official calculation formula.

## 6. Building a Query-to-Data Matrix

Once you have a question catalog, map each question to entities, search predicates, and anticipated access paths.

| Query | Primary Entity | Filter / Sort Keys | Data to Return | Initial Design Direction |
|---|---|---|---|---|
| Q01 | Order | customerId + placedAt descending | Order summary info | Structure/index serving per-customer history |
| Q02 | Order, Order Line | orderId | Single order and all its line items | Embedding bounded line items into the order is a candidate |
| Q03 | Order, Event | orderId + event timestamp | Current status and history | Current status on order; history may be stored separately |
| Q04 | Order, Payment | paidAt + status/channel | Daily order count, total amount | Consider daily aggregated summary records |
| Q05 | Order Line, Product | Date range + category | Top SKUs by quantity | Aggregate from sales events or analytical model |
| Q06 | Payment Attempt | status + timestamp + provider | Transactions requiring review | Query by status and time range |
| Q07 | Inventory | warehouseId + availableQty | SKUs below threshold | Read path by warehouse and available quantity |
| Q08 | Customer, Order | Contact identifier → customerId | Permitted profile and related orders | May require a separate customer lookup step before Q01 |
| Q09 | Order Event | orderId + occurredAt | Chronological history | Store and query events by order |

The matrix helps uncover questions that lack corresponding data fields. For example, if you want to filter revenue by **sales channel** but the order entity does not yet define a sales channel attribute, add it to the conceptual model immediately. If you want to analyze by **category at purchase time**, decide whether to store a category snapshot or accept changing results when a product moves categories.

Key combinations in the matrix are only **logical access keys**. When selecting a specific database, you must also determine indexes, partition keys, field ordering, pagination strategies, read/write load balancing, and capacity limits.

## 7. From Business Relationships to a NoSQL Document Model

This section illustrates one possibility using a **document database**. It is not a mandatory structure for every NoSQL system.

### 7.1. An Order Document Containing Data Commonly Read Together

~~~json
{
  "_id": "ord-1052",
  "customerId": "cus-017",
  "placedAt": "2026-10-12T07:15:00Z",
  "status": "PAID",
  "salesChannel": "WEB",
  "currency": "VND",
  "shippingAddress": {
    "recipientName": "Nguyen A",
    "city": "Ha Noi",
    "addressLine": "Illustrative address"
  },
  "items": [
    {
      "lineId": "1",
      "productId": "prd-142",
      "sku": "SKU-142-BL",
      "nameAtPurchase": "Blue T-shirt",
      "unitPrice": 220000,
      "quantity": 2,
      "lineTotal": 440000
    }
  ],
  "shippingFee": 20000,
  "totalAmount": 460000,
  "paymentSummary": {
    "status": "SUCCEEDED",
    "paidAt": "2026-10-12T07:16:10Z"
  }
}
~~~

The example above reflects the following decisions:

1. **customerId** references the customer, enabling order history lookups and avoiding copying the full customer profile into every order.
2. **items** are embedded because the order detail screen typically reads order header and line items together. This is only suitable if line count and order size have practical bounds.
3. **nameAtPurchase** and **unitPrice** are snapshots at order placement so history does not mutate when the product catalog changes.
4. **shippingAddress** captures the address used for that specific order, independent of later edits to the customer’s default profile address.
5. **paymentSummary** serves the order screen. Detailed payment attempts can live in a separate dataset for reconciliation.
6. VND amounts use integers in the base unit (dong) to avoid common floating-point rounding errors in monetary calculations; if multiple currencies are supported, define the smallest unit per currency.

Never assume that **status** and **paymentSummary.status** stay synchronized automatically. You need an update workflow, duplicate-event handling, and recovery rules for partial updates.

### 7.2. Payment Attempts Usually Require Separate History

~~~json
{
  "_id": "pay-2031",
  "orderId": "ord-1052",
  "attemptNumber": 2,
  "provider": "payment-provider",
  "providerTransactionId": "txn-demo-882",
  "amount": 460000,
  "currency": "VND",
  "status": "SUCCEEDED",
  "occurredAt": "2026-10-12T07:16:10Z"
}
~~~

Storing payment attempts separately supports query Q06, preserves history, and handles an unbounded number of attempts. Depending on technology and requirements, a unique constraint can be enforced on the provider’s transaction ID to prevent duplicate writes.

### 7.3. When to Embed vs. When to Reference?

| Criterion | Consider Embedding | Consider Referencing or Storing Separately |
|---|---|---|
| Read pattern | Parent and child are almost always read together | Child is frequently queried independently |
| Number of child items | Small, predictable upper bound | Grows continuously or can become very large |
| Update cadence | Usually updated in the same business operation | Changes independently, updated by multiple actors |
| Lifecycle | Child strongly depends on parent | Child has its own retention period and access permissions |
| Duplication | Capturing historical snapshots is intentional | Canonical data must stay synchronized across many objects |
| Size | Within document size limits and read efficiency | Risk of bloat, costly updates, or expensive transfers |

For example: embedding a few line items inside an order can make sense; embedding **all orders** inside a customer document easily produces an unbounded array, making pagination and updates difficult. Similarly, do not embed an unbounded stream of all shipping events in a single document if history grows continuously.

### 7.4. Not Every NoSQL Database Is Document-Based

- For **key–value**, design key generation schemes and data grouping around read/write operations.
- For **wide-column**, partition key choices and clustering/sort order must closely match filters and frequent query paths.
- For **graph databases**, multi-hop relationships (such as referral networks or fraud rings) can be modeled as vertices and edges; edge types and traversal directions must be specified.
- For **document databases**, embedding vs. referencing structures are typically the prominent decisions.

Therefore, the output of this lesson should remain **technology-agnostic**: entities, relationships, constraints, and query questions. Physical design comes in the next step.

## 8. Finalizing Data Quality and Lineage Before Ingestion

Entity and query analysis also reveals where data must come from, whether it is trustworthy, and how it must be transformed when loading into NoSQL.

### 8.1. Source-to-Target Mapping Table

| Target Data | Business Source | Join / Match Identifier | Checks Required |
|---|---|---|---|
| Customer | Account system | customerId | Duplicate IDs; missing/invalid contact info |
| Product | Product catalog | productId, SKU | Duplicate SKUs; discontinued products; category hierarchy |
| Order | Ordering service | orderId | Orders missing customer, missing line items, or wrong total |
| Payment | Payment gateway | providerTransactionId, orderId | Duplicate callbacks, late payments, conflicting statuses |
| Inventory | Warehouse system | warehouseId + SKU | Negative quantities, stale updates, multiple concurrent writers |
| Order Event | Operations service | orderEventId, orderId | Incorrect timestamps, missing events, out-of-order events |

No single source is “authoritative” for every field. For example, the payment gateway may be the authority confirming a transaction succeeded, while the ordering service is the authority for the item list and locked-in prices. When two systems disagree, reconciliation rules and data owners must be established.

### 8.2. Data Rules to Document

1. **Stable keys:** Choose identifiers that do not change when display names, phone numbers, or record positions in a source file change.
2. **Types and units:** Standardize monetary amounts, quantities, timezones, timestamp formats, status codes, and null/empty representations.
3. **Uniqueness and deduplication:** Define business keys and handling mechanisms when reloading the same record or receiving duplicate events.
4. **Completeness:** Lock down required fields for each business status. For instance, a confirmed order must have at least one valid line item.
5. **Valid references:** Decide how to handle an order line pointing to a non-existent SKU or a payment record referencing an order not yet synced.
6. **Late-arriving data:** Handle out-of-order updates; never let an older event overwrite a newer status without explicit rules.
7. **History and retention:** Which data must be kept for reconciliation, and which can be purged under applicable policies and legal requirements?
8. **Security:** Classify personal data, restrict field-level access, mask or encrypt sensitive values appropriately; never log sensitive data into unprotected logs.

These rules govern how data is later cleansed, transformed, and loaded. For example, without knowing which key prevents duplicates, re-importing an order file could create duplicate phantom orders and skew analytics.

## 9. Step-by-Step Practical Workflow

### Step 1. Define Boundaries and Objectives

Clearly state who the system serves, which business capabilities are in scope, and which are out of scope. For example, version one covers only ordering, payment, order history lookup, and revenue reporting; inter-provincial shipping management may live in another system that emits status events.

### Step 2. Sketch the Business Flow

Write down actions in sequence:

~~~text
Customer views products
    -> Create order
    -> Record line items and selling prices
    -> Collect payment
    -> Confirm payment
    -> Update status / inventory per rules
    -> Customer looks up order
    -> Staff and reports read data
~~~

Every arrow is an opportunity to spot missing entities, events, links, or update rules. If shipping and refunds are in scope, add the corresponding event branches.

### Step 3. Create an Entity Table and Glossary

For each candidate, record:

- Standardized business name and short description.
- Identifier key, mandatory attributes, and optional attributes.
- Data owner, source system, creation and update rules.
- Valid statuses and permitted state transitions.
- Growth profile and retention period.

Clarify easily confused pairs such as **“placed order”** vs. **“paid order”**, **“on-shelf quantity”** vs. **“available quantity”**, and **“list price”** vs. **“price at purchase”**.

### Step 4. Draw Relationships and Check Edge Cases

Document 1:1, 1:N, N:M relationships, optionality, and lifecycles. Test scenarios such as: a customer who has never purchased, a canceled order, a payment resent twice, a product removed from the catalog, stock across multiple warehouses, and late-arriving source data.

If a relationship carries multiple attributes of its own (such as quantity and selling price between Order and Product), explicitly model the associative entity **Order Line**.

### Step 5. Interview Users to Write Business Questions

Ask each stakeholder group to describe the screens, reports, or decisions they actually need. Turn each description into a row in the query catalog:

| Field to Record | Example |
|---|---|
| Query ID and name | Q01 – Customer order history |
| User role | Authenticated customer |
| Inputs | customerId from session; page cursor |
| Filter condition | Only orders belonging to that customer |
| Sorting | placedAt descending; orderId as tie-breaker when needed |
| Output | 20 records: orderId, placedAt, totalAmount, status |
| Frequency and scale | Estimated from traffic and orders per customer |
| Quality requirements | Freshness, response time, and visibility confirmed by business |

Estimates must be clearly marked as assumptions if measured metrics are not yet available. For revenue queries, include the measurement formula and handling of cancellations/refunds.

### Step 6. Prioritize Read/Write Paths and Evaluate Storage Options

Flag which queries dominate user experience, which require reading very large numbers of records, and which operations update frequently. From there, propose embedding, referencing, indexing, or aggregation options. Evaluate the **write and synchronization cost** of denormalization, not just read speed.

### Step 7. Validate with Sample Data

Take a few representative cases and edge cases, and write down the expected output for each question. For example, an order with two payment attempts (one failed, one succeeded) must appear **once** in the order list and have **two records** in the payment history. If you cannot state the expected output, the conceptual model or query definition is still incomplete.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Translating a SQL schema 1-to-1 into collections before considering read patterns | Queries require multiple round-trips or complex application joins | List access patterns first, then choose the storage layout |
| Embedding every relationship assuming NoSQL has no links | Bloated documents, difficult pagination, synchronization, and history tracking | Evaluate cardinality, growth, lifecycle, and read frequency |
| Copying current price into orders without snapshotting purchase price | Historical orders change value when catalog prices update | Store immutable historical data inside the order |
| Collapsing all payment attempts into a single status | Loss of error reconciliation and audit trail | Store attempt history, and build a separate summary if needed |
| Writing “view top-selling products” without defining the metric | Different teams report conflicting numbers | Lock down time anchor, statuses, formula, and granularity |
| Lacking deduplication keys during data ingestion | Records and metrics get duplicated on re-imports | Define source identifiers and idempotent write rules |
| Ignoring volume and pagination | Queries return excessively large datasets | Cap result sizes, choose stable sort keys, and design pagination |
| Equating business relationships with database-enforced constraints | Orphaned records or out-of-sync statuses appear | Define which layer is responsible for validation and recovery |
| Optimizing summary reports by scanning all transactional data every time | Rising load and latency as data grows | Consider scheduled/event-driven aggregations or a separate analytics store |

## 11. Practice Exercise

**Context:** A car rental platform needs to manage renters, vehicles, pickup/drop-off locations, bookings, payments, and vehicle status. Renters want to view their most recent bookings; staff want to know which vehicles are currently rented; accounting wants monthly revenue.

**Requirements:**

1. List at least six candidate entities, their identifier keys, and two key attributes for each.
2. Identify 1:N and N:M relationships (if any). Name one relationship that needs a data snapshot to preserve history.
3. Write at least four business questions complete with inputs, filter conditions, sorting or aggregation, and output.
4. Pick one access pattern and explain when to embed versus when to reference related data.

**Suggested Solution:**

- Candidate entities can include **Renter** (customerId, name, contact), **Vehicle** (vehicleId, licensePlate, vehicleType), **Location** (locationId, name, region), **Booking** (bookingId, pickupTime, returnTime), **Payment** (paymentId, amount, status), and **Vehicle Status Event** (eventId, timestamp, statusType). Contracts, handover inspection forms, or pricing plans may also be added.
- A renter has many bookings; a vehicle has many bookings **over time**, though business rules must forbid overlapping confirmed rental periods for the same vehicle. A booking can have multiple payments. The booking should store the **locked-in price** and **selected pickup/drop-off locations** at confirmation time.
- Example specific questions: “Display the 10 most recent bookings for the logged-in renter, sorted descending by createdAt”; “Find vehicles with an active rental at timestamp T at location L”; “Total successful payment amount by month and pickup/drop-off location within date range A–B”; “List failed payments by timestamp and provider.”
- The booking detail screen typically needs the locked-in pricing and terms together, so a concise snapshot can be embedded. Continuously generated vehicle status history can be stored separately and linked via vehicleId. Finalize the model after measuring size, query frequency, and consistency needs.

Multiple valid solutions exist. The key is **justifying decisions through relationships, lifecycles, and access patterns**, rather than merely listing collections.

## 12. Output Artifacts Before Design and Data Ingestion

At the end of the analysis step, the team should have four shared artifacts:

1. **Entity Catalog and Data Dictionary:** Name, description, identifier, attributes, lineage, owner, and business rules.
2. **Conceptual Relationship Diagram:** Cardinality, optionality, lifecycle, historical data, and consistency-critical points.
3. **Business Question Catalog:** Role, inputs, filters, sorting, pagination, aggregations, frequency, freshness, latency, priority, and access permissions.
4. **Query–Data–Source Matrix:** Which question needs which entities and fields, which system supplies the data, quality rules, and deduplication before loading.

These artifacts bridge domain experts and system implementers. They guide selecting the NoSQL database type, designing storage structures, indexes, and ingestion pipelines based on verifiable needs. When business requirements change, update the questions and rules first, and only then assess the impact on the data model.

# Identifying Requirements from Data Shape and Business Relationships

> **Chapter:** Solution Selection  
> **Scope:** DATABASE_FUNDAMENTALS — building a foundation in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrency control, indexing, and principles for selecting, connecting, and operating data stores.

## 1. Start from Business Requirements Before Choosing a Database

When building a new system, an early question is often whether to use PostgreSQL, MySQL, MongoDB, Redis, Elasticsearch, or another data platform. If you answer that question before understanding the data and how the system uses it, the development team easily chooses technology out of habit or trend.

A sales application may store customers, products, orders, order items, payments, shipments, status history, and reporting data. These data items have different shapes and relationships:

- One order has many order items.
- One product can appear in many orders.
- One order can be paid multiple times or partially refunded.
- One customer can have multiple addresses, but the address used at the time of placing an order needs to be stored as a snapshot.
- A payment transaction must be recorded accurately, avoiding double-charging when a webhook is resent.
- Product search requires text queries, ranking, and attribute filtering.
- Revenue reporting requires aggregating large volumes of data by day, store, and product category.
- Product images are large binary data with a lifecycle and access pattern different from order lines.

No single simple storage type automatically optimizes all of the needs above. The selection needs to be based on these questions:

1. What entities and events does the system need to store?
2. Does the data have a stable structure, semi-structured format, or unstructured format?
3. With what cardinality and rules do entities relate to one another?
4. How does the application read, write, filter, join, search, and aggregate data?
5. Which business invariants must be protected within a single transaction?
6. Through what lifecycle does the data grow, undergo schema changes, get archived, and get deleted?
7. What levels of availability, latency, recoverability, and security does the system need?

**Core principle:** describe data requirements and business relationships first; then evaluate storage models and products that fit the workload.

### Learning Objectives

After this lesson, you will be able to:

1. Gather data requirements from business workflows, users, and business rules.
2. Identify data shapes: relational, document, key-value, graph, time-series, event, and file.
3. Identify entities, attributes, identifiers, and relationships between entities.
4. Describe cardinality, optionality, ownership, and the lifecycle of relationships.
5. Translate requirements into verifiable access patterns and workloads.
6. Specify requirements for transactions, consistency, concurrency, and idempotency.
7. Evaluate scale, growth, retention, latency, availability, and recovery.
8. Compare relational, document, key-value, wide-column, graph, search, time-series, and object storage.
9. Choose one or more storage models with clear boundaries and a clear source of truth.
10. Document decisions, assumptions, trade-offs, and conditions for revisiting the choice.

## 2. Gathering Requirements from Business Workflows

Data requirements are often scattered across workflows, forms, APIs, reports, regulations, and conversations with users. A field name in the UI is not enough to determine the data model.

For example, a form with a `customer_name` field does not tell you:
- Is this an individual's name or an organization's name?
- Is it necessary to store a legal name and a display name separately?
- Does the name change over time?
- Is it necessary to preserve the name at the time an invoice was issued?
- Is a missing name allowed?
- Is accent-insensitive/case-insensitive search required?

### 2.1. Identify User Roles and Decisions

For each workflow, determine:
- Who creates the data?
- Who views or updates it?
- Who approves it?
- Who is responsible when the data is wrong?
- Which decisions use this data?
- Which external systems send or receive the data?

A use case needs to state the actor, action, preconditions, outcome, and exceptions. For example, "an employee creates an order" needs to clarify whether the order is saved in draft status, when inventory is reserved, when a payment intent is created, and when it is considered confirmed.

### 2.2. Ask Questions Across the Data Lifecycle

| Stage | Questions to Ask |
|---|---|
| Create | Who creates it? Created manually, via API, import, or event? |
| Validate | What catalogs, domains, and rules define valid values? |
| Link | Which entities does the record reference? |
| Use | Which screens, APIs, reports, or jobs read the data? |
| Update | Who is allowed to edit it? Is change history needed? |
| Share | To which systems is the data sent? |
| Archive | For how long does it still need frequent access? |
| Delete | When can it be deleted, anonymized, or retained under obligations? |

### 2.3. Collect Real Data Examples

Ask for representative examples:
- Typical records.
- Records with many relationships.
- Records missing optional fields.
- Records in exceptional states.
- The largest record or the record with the most elements.
- Old records following a previous schema.
- Data coming from external integrations.

Real examples often expose edge cases that requirement descriptions miss. When using real data for analysis, access controls, masking, and information protection policies must be followed.

### 2.4. Separate Confirmed Requirements from Assumptions

Use a tracking table:

| Item | Type | Evidence | Verification Method |
|---|---|---|---|
| An order has multiple order lines | Confirmed | Sales workflow | Inspect schema and API |
| A customer has multiple addresses | Assumption | Current screen only has one address | Business interview |
| A payment can be captured multiple times | Needs verification | Provider documentation | Check provider API and refund flow |
| Images are stored separately from the database | Design assumption | Expected file sizes | Compare storage options |

Do not turn an assumption into a hard constraint or an architecture that is difficult to change before having evidence.

## 3. Distinguishing Business Requirements and Technical Requirements

Business requirements state what the system must guarantee. Technical requirements describe the operational characteristics needed to achieve that.

For example:

| Business Requirement | Derived Data/Technical Requirement |
|---|---|
| Do not charge twice for the same payment request | Idempotency key, unique constraint, transaction, and retry handling |
| Each order must preserve the price at the time of purchase | Store price and currency snapshot in the order item |
| Users only view data belonging to their organization | Tenant boundary, authorization, and possibly row-level security |
| Daily reports must be reproducible | Store period, timezone, source data, and rule version |
| Must be recoverable after an incident | Backup, restore testing, RPO/RTO, and recovery logs |
| Look up change history | Audit/event history and retention |

A requirement like "the screen opens in under one second" needs to be clarified:
- Measured at which percentile (p95, p99)?
- With how many concurrent users?
- At what data scale?
- Does it include network time or only query time?
- Is the cache allowed to return stale data?

Unmeasurable requirements are difficult to use when comparing options.

## 4. Identifying Data Shapes

Data shape is how data is structured and linked. A system can contain multiple shapes at the same time.

### 4.1. Tabular/Relational Data

Data is organized into rows and columns, where each row is a record with a relatively clear definition. Examples include customers, orders, products, and payments.

Common characteristics:
- Attributes have data types.
- A primary key identifies each record.
- Foreign keys represent relationships.
- Constraints protect validity.
- There is a need for joins and transactions across multiple tables.

This shape fits well when relationships and business invariants are critical, such as ensuring a payment is not recorded twice.

### 4.2. Document Data

A record is typically a JSON/BSON document with nested attributes. Examples include UI configurations, product profiles with varying attributes, or a snapshot of an object.

~~~json
{
  "productId": "P-100",
  "name": "Bàn làm việc",
  "attributes": {
    "material": "wood",
    "widthCm": 120,
    "color": "natural"
  },
  "variants": [
    {"sku": "P-100-N", "color": "natural"},
    {"sku": "P-100-B", "color": "black"}
  ]
}
~~~

Documents can be convenient when a group of data is typically read and written together, the structure has variants, and the aggregate boundary is clear. However, nesting a lot of data does not mean every relationship should be embedded.

### 4.3. Key-Value

Each key maps to a value. This model fits direct lookups by key, such as sessions, caches, feature flags, or idempotency markers.

~~~text
session:8f3a -> serialized session value
feature:checkout:v2 -> true
idempotency:payment:req-123 -> completed
~~~

Key-value is usually inconvenient for arbitrary join queries or searching across multiple attributes if the system does not provide corresponding indexing/querying capabilities.

### 4.4. Wide-Column / Column-Family

Data is organized by row key and column families, often serving distributed workloads with known-ahead queries, high write volume, or access by partition key. This model requires designing partition keys and clustering around access patterns; choosing a poor key can create hotspots or unbalanced data distribution.

### 4.5. Graph

A graph represents nodes and edges. Nodes represent entities; edges represent relationships that can carry properties.

Examples:
- User FOLLOWS another user.
- Account BELONGS_TO organization.
- Product SIMILAR_TO another product.
- Document REFERENCES another document.

Graph is useful when multi-hop relationship queries are central, such as finding connection paths or making recommendations based on a network of links.

### 4.6. Time-Series and Event Data

Time-series consists of measurement points attached to timestamps: temperature, CPU usage, request counts, or point-in-time balances.

Event data records events that have occurred: order created, payment captured, goods shipped. Events can be immutable and used to reconstruct state or for auditing.

Not every table with a timestamp column constitutes a time-series database requirement. Consider write throughput, time-range queries, retention, downsampling, and aggregation.

### 4.7. Unstructured Data and Objects

Images, videos, PDFs, audio, and file attachments are usually stored in object/file storage. The database holds metadata, access permissions, checksums, versions, and references to the object.

Metadata example:

~~~sql
CREATE TABLE attachments (
    attachment_id UUID PRIMARY KEY,
    owner_type TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    object_key TEXT NOT NULL UNIQUE,
    content_type TEXT NOT NULL,
    byte_size BIGINT NOT NULL,
    checksum TEXT NOT NULL,
    uploaded_at TIMESTAMPTZ NOT NULL
);
~~~

You must ensure objects and metadata do not drift out of sync in their lifecycles; upload/delete workflows should handle retries, orphan objects, and access permissions.

### 4.8. Analytical Data

A data warehouse/lakehouse typically stores facts, dimensions, snapshots, or events prepared for analysis. The workload leans toward scans, aggregations, historical data, and heavy reads rather than row-by-row transactional updates.

Do not assume by default that the database serving transactional applications is also the optimal place for heavy reporting.

## 5. Identifying Entities and Identifiers

An entity is a business object that needs to be identified and managed over time. Examples include Customer, Order, Product, Payment, Shipment, Account, Course, or Enrollment.

### 5.1. Distinguishing Entities from Attributes

An attribute usually describes an entity; an entity has its own identity and lifecycle.

Examples:
- `customer.email` can be an attribute if the system only needs one email.
- If a customer has multiple emails, each with its own verification status, effective time, and purpose, a `CustomerEmail` entity may be needed.
- `order.status` can be the current status.
- If every status transition needs to be known, an `OrderStatusHistory` model or event model is needed.

The decision to split out an entity depends on business rules, not just the number of columns.

### 5.2. Stable Identifiers

An entity usually needs keys:
- A surrogate key generated by the system.
- A natural/business key from the business domain.
- An external identifier from another system.

Do not use email or phone number as a primary key simply because they appear unique today. They can change, be reassigned, or be shared.

If integration across multiple systems is needed, store the source system and external ID with a unique constraint in the appropriate scope.

### 5.3. Weak Entities and Dependent Entities

An `OrderItem` usually has no meaningful independent existence if it does not belong to an order. You can use a composite key `(order_id, line_number)` or a surrogate key along with a foreign key and constraints.

If a child entity can be retained after its parent entity is deleted, lifecycle and retention behavior must be clearly defined.

## 6. Describing Business Relationships with Cardinality

Cardinality indicates how many entities on the other side an entity can associate with. Optionality indicates whether the relationship is mandatory or optional.

### 6.1. One-to-One (1:1)

For example, an account has at most one extended profile. Options include:
- A foreign key with `UNIQUE` on the secondary table.
- Merging into a single table if lifecycle and access permissions are the same.
- Splitting tables if data is sensitive, optional, or has a separate lifecycle.

1:1 does not automatically mean splitting into two tables.

### 6.2. One-to-Many (1:N)

For example, a customer has many orders; each order belongs to one customer.

Relational mapping usually places the FK on the "many" side:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL
);
~~~

The FK ensures an order references an existing customer via constraint. `NOT NULL` makes the relationship mandatory; if `NOT NULL` is omitted, an order may not yet be linked to a customer.

### 6.3. Many-to-Many (M:N)

For example, a product belongs to many categories and a category contains many products. In the relational model, use a junction table:

~~~sql
CREATE TABLE product_categories (
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    category_id BIGINT NOT NULL REFERENCES categories(category_id),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (product_id, category_id)
);
~~~

If the relationship has attributes such as role, order, effective time, or assigning user, the junction table becomes a business entity with its own significance.

### 6.4. Recursive Relationships (Self-Reference)

For example, an employee has a manager who is another employee, or a category has a parent category:

~~~sql
CREATE TABLE categories (
    category_id BIGINT PRIMARY KEY,
    parent_category_id BIGINT REFERENCES categories(category_id),
    category_name TEXT NOT NULL
);
~~~

Rules must be defined to prevent cycles if the business does not allow a category to be its own ancestor.

### 6.5. Optionality and Minimum/Maximum Bounds

Do not only ask "one or many"; ask:
- Can it be 0?
- Is exactly one required?
- Is there a maximum of N?
- Can it change over time?
- Is relationship history required?

For example, a draft order may not have a payment yet; a confirmed order may require at least one payment attempt. Constraints may not be able to express every multi-table rule; the remainder requires transactions and business logic.

## 7. Ownership, Reference, and Snapshot Relationships

Cardinality alone does not describe the full meaning. You must determine which entity owns the data and which relationships are merely references.

### 7.1. Composition/Ownership

If order items exist only as part of an order, deleting or canceling the order can affect the lifecycle of the order items. However, in financial systems, it may be necessary to keep orders and order items as historical records instead of deleting them.

### 7.2. Association/Reference

An order references the product catalog, but the product name and price at the time of ordering need to be preserved. If you only join to the current product table, invoice history can change when catalog names/prices are edited.

Common solutions are:
- Keep an FK to the product to know the original product.
- Store a snapshot of the name, SKU, unit price, and tax in the order item.
- Enforce that the snapshot is immutable after the order is confirmed, except for audited adjustments.

### 7.3. Temporal Relationships

Relationships can change over time: which department an employee belongs to, which addresses a customer has, or which tenant an account belongs to.

You may need `valid_from`, `valid_to`, `recorded_at`, or event history. Distinguish between:
- **Valid time:** the time when the information is true in the business domain.
- **Transaction/record time:** the time when the system records the information.

If you only overwrite the current value, you cannot answer historical questions such as "which branch did the customer belong to on the contract signing date?".

## 8. From Data Model to Access Patterns

Access patterns describe how the application actually reads and writes data. This is the bridge between business needs and technology choices.

For each use case, record:
- Which fields are queried/filtered?
- Are relational joins needed?
- Expected number of rows returned?
- Is sorting/pagination needed?
- Is aggregation needed?
- Single-record read or multi-hop query?
- How fresh does the data need to be?
- Frequency and concurrency level?
- Does the write path require a multi-entity transaction?

### 8.1. Access Pattern Matrix

| Use Case | Read/Write | Primary Query | Notable Requirements |
|---|---|---|---|
| Open order detail page | Read | Order + items + payment summary | Join by ID, consistent data |
| Search products | Read | Text, category, price range, facets | Search/ranking |
| Update inventory | Write | Product/location stock | Atomic update, prevent oversell |
| Record payment event | Write | Provider event ID | Idempotency, uniqueness |
| View status history | Read | Events by order/time | Ordering, retention |
| Revenue report | Read/aggregate | Group by day, store, currency | Large scan and aggregation |
| Load product image | Read | Object key | Throughput, CDN/cache |

### 8.2. Workload Is More Than Just Request Count

A system at 100 requests/second can be easy to operate if each request reads one row by primary key; a system at 10 requests/second can be heavy if each request scans millions of rows and joins multiple tables.

Measure:
- Read/write ratio.
- Rows/documents per operation.
- Payload size.
- Query selectivity.
- Frequency of updates to the same key.
- Peak traffic and bursts.
- Concurrent connections.
- Retry rate.
- Index size and cache working set.

### 8.3. Query Patterns Should Be Prioritized Early

A neat diagram model may fail to serve critical queries if indexes are missing or multiple round-trips are required. Conversely, optimizing a query by duplicating data can increase update costs.

List the top use cases and estimate their costs before deciding to embed, reference, denormalize, or split stores.

## 9. Identifying Business Invariants and Transaction Boundaries

An invariant is a condition that must always hold true according to business rules. Examples:
- No two payment records share the same provider transaction key.
- Inventory quantity cannot be negative.
- Total allocations do not exceed the allocatable quantity.
- An order can only transition from a valid state to the next state.
- Recorded monetary totals must follow the same currency and calculation rules.

### 9.1. Group Changes That Must Be Atomic

If creating an order requires simultaneously:
1. Creating the order.
2. Creating order items.
3. Recording inventory reservation.
4. Writing an outbox event.

Determine which steps must commit together in a single transaction. A relational DBMS with multi-table transactions is a natural choice when these invariants need to be protected in the same place.

### 9.2. Where Is Eventual Consistency Acceptable?

After an order commits:
- The search index can update a few seconds later.
- Analytics dashboards can lag by a few minutes.
- Caches can be invalidated asynchronously.

However:
- Do not return "paid" if the payment has not been verified according to rules.
- Do not oversell inventory if the business requires exact reservation.
- Do not create duplicate financial entries due to event retries.

Classify data by the required consistency level rather than declaring the entire system must be strongly consistent or eventual.

### 9.3. Idempotency and Retries

Networks can time out after the server has already committed. The client retries the same request. An idempotency key or unique business key is needed to avoid creating an order/payment a second time.

This is a business and integration requirement; it is not automatically solved merely by choosing a specific type of database.

## 10. Scale, Growth, and Data Lifecycle

Estimating scale helps avoid choosing a storage type that is too small or adopting a distributed architecture prematurely.

### 10.1. Measuring Volume, Velocity, and Variety

- **Volume:** number of records, current size, daily/monthly growth.
- **Velocity:** rate of data creation, updates, ingestion, and processing.
- **Variety:** number of payload types, schemas, and data sources.

Additionally:
- Average and p95 size of a record/document.
- Hot/cold data ratio.
- Number of partitions/tenants.
- Index growth rate.
- Number of records required to be retained by law/business.
- Storage and data transfer costs.

### 10.2. Hot, Warm, and Cold Data

Hot data is accessed frequently and requires low latency. Cold data is accessed less often and can be moved to cheaper storage with longer retrieval times.

Determine:
- How long until data moves from hot to warm/cold?
- Does cold data need to be queried directly?
- Must it be restored to the database before reading?
- Are indexes and metadata retained?
- Does archiving break reconciliation capabilities?

### 10.3. Retention and Deletion

Each data type needs a policy:
- How long is it kept?
- When is it archived?
- Does it need to be deleted upon user request?
- Must accounting/audit records be retained under obligations?
- Do backups have a separate deletion schedule?
- How are copies in caches, search indexes, and warehouses handled?

You cannot delete data from the primary database and assume all copies have vanished.

## 11. Non-Functional Requirements for Solution Selection

Beyond data shape and relationships, operational characteristics must be specified.

| Attribute | Questions |
|---|---|
| Latency | What p95/p99 needs to be achieved? |
| Throughput | How many reads/writes per second at peak? |
| Concurrency | How many concurrent requests/transactions? |
| Availability | What level of downtime is acceptable? |
| Durability | What is the maximum acceptable data loss? |
| RPO | How much data in time can be lost at most? |
| RTO | How quickly must the service be recovered? |
| Scalability | Scale up CPU/RAM or scale out horizontally? |
| Operability | Can the team back up, monitor, upgrade, and debug it? |
| Portability | Is there a need to migrate clouds/DBMSs? |
| Cost | Licensing, compute, storage, network, and staffing costs? |

RPO (Recovery Point Objective) describes the amount of data that can be lost measured in time; RTO (Recovery Time Objective) describes the target time to restore the service. They must be verified through restore/failover drills, not just written in documentation.

## 12. Security and Governance as Design Requirements

Before choosing where to store data, identify:
- Personal, financial, trade secret, or public data.
- Access control by tenant, organization, role, and data field.
- Encryption in transit and at rest.
- Auditing of access and changes.
- Masking/tokenization for test environments.
- Data residency and storage location requirements if applicable.
- Retention, deletion, and legal hold.
- How secrets and service identities are managed.

For example, a search store may contain copies of names, emails, and addresses for search. When a user requests deletion, the workflow must handle the search index, cache, and analytics according to policy. Deleting only the record in the primary database is not enough.

## 13. Comparing Storage Models

No model wins across every criterion. The table below describes general tendencies, not guarantees for every product.

| Model | Suitable Data/Workload | Strengths | Considerations |
|---|---|---|---|
| Relational | Entities with relationships, constraints, transactions | SQL, joins, FKs, ACID, and clear schema | Horizontal scaling/denormalization requires design |
| Document | Nested aggregates, flexible schema | Convenient aggregate-level document reads/writes | Joins, cross-document transactions, and updating duplicated data |
| Key-value | Key-based lookups, cache/sessions | Simple access path, low latency for matching workloads | Limited querying by attributes |
| Wide-column | Distributed workloads, clear partition/query patterns | Throughput and distribution by design | Query-driven modeling, partitions/hotspots |
| Graph | Multi-hop relationships are central | Natural traversal and link representation | Unnecessary if there are only simple FKs |
| Search engine | Full-text, relevance, faceting | Text analysis and ranking | Usually a projection/index, not a transactional source of truth |
| Time-series | Time-stamped measurements, retention/aggregation | Ingestion and queries over time windows | Cardinality/tag design and downsampling |
| Object storage | Images, videos, large files, backups | Large capacity, tiered cost | Metadata, permissions, consistency between object and DB |
| Warehouse/lakehouse | Historical analysis and large aggregations | Scans/aggregates, analytical models | Does not replace OLTP for per-transaction updates |

### 13.1. Relational Database

Consider relational when:
- Relationships and constraints are important.
- Multiple operations require transactions.
- Queries require flexible joins.
- Core data has a clear schema and clear rules.
- The team knows SQL and can operate the DBMS.

Examples: orders, order items, payment ledger, accounts, inventory reservations.

### 13.2. Document Database

Consider document when:
- Data is accessed primarily by aggregate/document.
- Attributes vary across record types.
- External relationships outside the aggregate are few or clearly handled.
- The application needs to read the entire nested structure in one access.

Do not embed an unbounded list inside a parent document if it can grow indefinitely, is updated independently, or needs to be queried separately.

### 13.3. Key-Value Store

Consider when keys are known and the main queries are reading/writing values:
- Sessions.
- Caches.
- Rate limit counters.
- Idempotency state.
- Temporary coordination.

If you need to find all sessions by multiple attributes or join with users, another index/query model is needed.

### 13.4. Graph Database

Consider when a frequent question is "how are entities connected across multiple hops?":
- Path discovery.
- Dependency relationships.
- Social networks.
- Network-based fraud analysis.
- Knowledge graphs.

If you only need to fetch orders by `customer_id`, relational FK/indexes are usually simpler.

### 13.5. Search Engine

Search engines fit full-text search, typo tolerance, relevance ranking, and faceted search. Data is usually synced from a primary source to the index. The index can lag or require rebuilding; therefore, the source of truth and update/delete workflows must be defined.

### 13.6. Time-Series Database

Consider when data consists mainly of time-stamped measurements with high ingest rates, time-range queries, retention, and aggregation. If you only store a few timestamps on orders, a relational database may already be sufficient.

### 13.7. Object Storage

Consider for large files and binary content. The database stores metadata and references to objects. You need to design:
- Temporary upload and finalization.
- Checksums.
- Versioning.
- Access policies.
- Lifecycle/archiving.
- Orphan cleanup.
- Deletion by retention.

### 13.8. Data Warehouse/Lakehouse

Consider when you need:
- Reporting across multiple years of data.
- Joining/aggregating multiple sources.
- History and snapshots.
- BI/ad hoc analytics.
- Offloading analytical load from OLTP.

Fact/dimension models have different goals than normalized transactional models; do not apply one schema to both workloads without evaluation.

## 14. Choosing Relational or Document Modeling from Cardinality

A practical rule of thumb: choose storage according to data boundaries commonly read/written together, while still respecting relationships and lifecycles.

### 14.1. When to Embed in a Document?

You can embed when:
- Child components belong to the parent aggregate.
- They are read almost always together with the parent.
- The quantity has a reasonable bound.
- Frequent independent updates are not needed.
- They do not need to be shared across multiple parents.
- Atomic updates within the document scope are needed per DBMS capabilities.

For example, a shipping address snapshot inside an order can make sense because it describes the address at the time of ordering.

### 14.2. When to Reference?

You should reference when:
- The child entity has its own identity and lifecycle.
- Multiple parents reference it.
- The number of children is unbounded.
- Independent querying is needed.
- Relational constraints are needed.
- Frequent separate updates occur.

For example, the product catalog is referenced by many order items; each order item still retains a snapshot of the name and price at purchase time.

### 14.3. Comparing Embedding and Referencing

| Criterion | Embed | Reference |
|---|---|---|
| Reading an aggregate | Usually fewer round-trips | May require multiple queries |
| Independent updates | Can be inconvenient | More natural |
| Sharing across parents | Prone to duplication | Reused via ID |
| Unbounded cardinality growth | Risk of large documents | More suitable |
| Consistency | Convenient updates within one document | Must manage multiple records |
| Historical snapshot | Fits when preserving a point-in-time copy | May require a separate snapshot |

There is no single always-correct choice; the decision must be based on specific queries and lifecycles.

## 15. Modeling Many-to-Many Relationships and Relationship Attributes

When a relationship has its own data, it should not be treated merely as a connecting line.

For example, employees assigned to projects:
- An employee participates in multiple projects.
- A project has multiple employees.
- Each assignment has a role, start date, end date, and allocation percentage.

Junction table:

~~~sql
CREATE TABLE project_assignments (
    employee_id BIGINT NOT NULL REFERENCES employees(employee_id),
    project_id BIGINT NOT NULL REFERENCES projects(project_id),
    role_name TEXT NOT NULL,
    allocation_percent NUMERIC(5, 2) NOT NULL
        CHECK (allocation_percent BETWEEN 0 AND 100),
    valid_from DATE NOT NULL,
    valid_to DATE,
    PRIMARY KEY (employee_id, project_id, valid_from),
    CHECK (valid_to IS NULL OR valid_to >= valid_from)
);
~~~

Here `ProjectAssignment` is a relationship entity with attributes and an effective period. The primary key needs to reflect that an employee can return to the same project in a different period.

## 16. Designing for Multi-Tenancy and Data Boundaries

If the system serves multiple organizations/tenants, determine:
- Is Tenant ID part of the primary/unique key?
- Are all relationships within the same tenant?
- Is physical isolation needed or only logical isolation?
- Are there large tenants creating hotspots?
- Is separate region/data residency required?
- Do tenants have customizable schemas?

For example, a unique key may need to be scoped by tenant:

~~~sql
UNIQUE (tenant_id, external_customer_id)
~~~

If uniqueness is placed only on `external_customer_id`, two tenants could accidentally collide even though codes are unique within each tenant.

Composite foreign keys can ensure relationships do not cross tenant boundaries if the schema is designed appropriately. Row-level security can add a layer of control, but it does not replace application-level authorization checks and key design.

## 17. Normalization, Denormalization, and Read Models

Normalization reduces data duplication and helps ensure consistent updates. Denormalization can improve read performance or fit aggregates, but creates synchronization responsibilities.

Examples:
- `products` holds the current name and price.
- `order_items` holds a snapshot of the name and unit price at purchase time.
- `order_summary` can hold the total amount for fast reads.
- The search index can hold denormalized documents for searching.

You must specify which copy is the source of truth, which copy is a projection/cache, and how to rebuild projections.

### 17.1. CQRS at a Conceptual Level

The command model protects write rules; the read model is optimized for queries. They can use the same DBMS or different DBMSs.

CQRS can be useful when read and write workloads differ significantly, but it increases synchronization complexity and eventual consistency. Do not apply it merely because an application has both `SELECT` and `UPDATE`.

### 17.2. Materialized Views and Read Replicas

Before adding a new database, consider:
- Appropriate indexes.
- Query tuning.
- Materialized views.
- Read replicas.
- Caches with TTL/invalidation.
- Partitioning.

Choose the least complex solution that still meets verified SLOs.

## 18. One Database or Multiple Databases?

Polyglot persistence is using multiple storage types within the same system when workloads have different requirements.

Example:
- Relational database holds orders/payments/inventory as the transactional source.
- Object storage holds images and files.
- Search engine serves product search.
- Cache/key-value holds sessions and frequently read data.
- Warehouse serves historical reporting.

~~~mermaid
flowchart LR
    A[Application services] --> B[(Relational OLTP)]
    B --> C[Outbox / change events]
    C --> D[Search index]
    C --> E[Analytics warehouse]
    A --> F[(Cache / key-value)]
    A --> G[Object storage]
    B --> H[Operational reports]
~~~

### 18.1. Benefits

- Choose suitable storage for each workload.
- Offload search/analytical load from core transactions.
- Optimize storage of large files.
- Scale individual components according to demand.

### 18.2. Costs and Risks

- Multiple systems require backup, monitoring, upgrades, and incident response.
- Data is duplicated and experiences synchronization lag.
- Difficult to perform transactions across multiple databases.
- Need to handle retries, ordering, duplicate events, and schema evolution.
- The team needs operational skills across multiple technologies.
- Network, storage, licensing, and observability costs increase.

Every new storage system needs a measurable justification and an operational owner.

### 18.3. Source of Truth and Projections

Clearly document:
- Which system has authority to create/update the original data?
- Which store is a copy serving queries?
- From which source can projections be rebuilt?
- How quickly must projections be updated?
- How are deletes/edits at the source propagated?
- If a consumer stops working, how do we replay?

Do not let two databases both be considered write-authoritative for the same field without clear conflict resolution rules.

## 19. Defining Criteria and Making Explainable Decisions

Do not score technologies by gut feeling. First define mandatory criteria, then compare trade-offs.

### 19.1. Hard Constraints

Examples:
- Must guarantee transactions for order/payment state.
- Must support unique constraints on business keys.
- Must run within permitted infrastructure.
- Must satisfy encryption and audit requirements.
- The team must be capable of operating it.
- Must have backup/restore meeting RPO/RTO.

Options that fail mandatory requirements should be eliminated or have documented remediation plans.

### 19.2. Weighted Criteria

After hard constraints, criteria can be scored such as:
- Fit with query patterns.
- Latency and throughput.
- Consistency semantics.
- Scale and growth.
- Total cost of ownership (TCO).
- Team skills.
- Migration/observability tooling.
- Portability and lock-in.
- Backup/restore and operations.

Scores only support discussion. Weights must be agreed upon; do not use a single total score to mask severe risks.

### 19.3. Example Decision Matrix

| Criterion | Relational OLTP | Document store | Search index | Object storage |
|---|---|---|---|---|
| Multi-entity transactions | Strong | Depends on product/scope | Not primary goal | No |
| Flexible joins | Strong | Usually more limited | Via document/index | No |
| Full-text ranking | Basic to extended | Depends on product | Strong | No |
| Large files | Not suitable as default | Not suitable as default | Indexes metadata/text only | Suitable |
| Flexible schema | Possible via JSON/JSONB, but core schema remains | Usually flexible | Mappings/indexes must be managed | Separate metadata |
| Transactional source | Suitable | Can fit by aggregate | Usually not | No |

The table compares general tendencies; specific products and specific versions must be evaluated.

## 20. Practical Example: Designing a Course Enrollment System

A learning platform has:
- Learner.
- Course.
- Module.
- Lesson.
- Enrollment.
- Progress.
- Assessment.
- Attempt.
- Certificate.
- Activity event.
- Video/PDF materials.
- Progress reports.

### 20.1. Identifying Entities and Relationships

- A learner has many enrollments.
- A course has many learners through enrollments.
- A course has many modules; a module has many lessons.
- A learner has many attempts for an assessment.
- A lesson has many activity events.
- A certificate is issued for an enrollment when completion requirements are met.

The Learner–Course relationship is M:N and needs an `Enrollment` entity because it has enrollment date, status, progress, completion time, and payment source.

~~~mermaid
erDiagram
    LEARNER ||--o{ ENROLLMENT : has
    COURSE ||--o{ ENROLLMENT : receives
    COURSE ||--o{ MODULE : contains
    MODULE ||--o{ LESSON : contains
    LESSON ||--o{ ACTIVITY_EVENT : records
    LEARNER ||--o{ ASSESSMENT_ATTEMPT : makes
    ASSESSMENT ||--o{ ASSESSMENT_ATTEMPT : receives
    ENROLLMENT ||--o| CERTIFICATE : may_issue
~~~

### 20.2. Choosing Storage Models

| Data | Suggested Model | Reason |
|---|---|---|
| Learner, Course, Enrollment | Relational | Relationships, uniqueness, and transactions |
| Module, Lesson metadata | Relational or document depending on authoring workflow | Clear structure and ordering |
| Current progress | Relational or key-value depending on queries | Needs updates and lookups by learner/lesson |
| Activity events | Event/time-series or partitioned relational | High write volume, time-based queries |
| Video/PDF | Object storage | Large files and separate lifecycle |
| Course search | Search index | Full-text, ranking, and filters |
| Completion reports | Warehouse/materialized projection | Aggregates across many learners and periods |

This is an initial proposal for discussion, not a mandatory architecture. If event volume is small, a relational database can serve well without adding a time-series store.

### 20.3. Identifying Invariants

- A learner cannot have two active enrollments for the same course if business rules disallow it.
- Each attempt belongs to one learner and one assessment.
- A certificate is issued only when the enrollment meets completion conditions.
- Event retries must not double-count progress.
- A hidden lesson must not appear in new study lists, though completed history may still need to be displayed.

### 20.4. Identifying Access Patterns

- Learner opens dashboard: fetch enrollments and progress.
- Learner opens lesson: fetch content and access permission status.
- System records progress: update status and record event idempotently.
- Instructor views class: filter enrollments by course and aggregate progress.
- Learner searches courses: query search index.
- Management reporting: aggregate by time, course, and cohort.

From there, determine indexes, partitions, caches, projections, and storage.

## 21. From Requirements to Schema: A Step-by-Step Process

### Step 1: Write Use Cases and Business Decisions

Use descriptions with actor, trigger, outcome, and exceptions. For example, "when a learner submits a test a second time, the system stores a new attempt and does not overwrite the previous attempt".

### Step 2: Build a Data Inventory

For each object, record:
- Name and definition.
- Attributes.
- Types and value domains.
- Identifiers.
- Source.
- Owner.
- Sensitivity.
- Retention.

### Step 3: Draw Entity Relationships

Specify:
- Cardinality.
- Optionality.
- PK/FK.
- Unique constraints.
- Temporal relationships.
- Child entities and ownership.
- Delete/update rules.

### Step 4: List Access Patterns

Do not just write "needs fast search". Record queries, filters, sorting, pagination, row counts, frequencies, and target latencies.

### Step 5: Define Consistency Boundaries

Record which changes must be atomic, which data may be eventual, and how retries and conflicts are handled.

### Step 6: Estimate Scale and Lifecycle

Volume, velocity, variety, payload size, growth, retention, archiving, and deletion.

### Step 7: Choose Storage Models

Compare the minimal options that meet requirements. You can start with a relational DBMS and add specialized stores when workload evidence justifies it.

### Step 8: Design Schema and Indexes

Choose types, constraints, keys, indexes, and partitions based on queries and integrity requirements.

### Step 9: Test with Representative Workloads

Use realistic data and test concurrency, query plans, failures, retries, backup/restore, and migrations.

### Step 10: Record an ADR and Revisit Triggers

Document the decision, alternatives, trade-offs, risks, assumptions, and signals that require re-evaluation.

## 22. Data Requirements Document Template

You can use the following table when starting a feature:

| Item | Information to Fill In |
|---|---|
| Business capability | Business process or capability |
| Actors | Who creates/reads/edits/approves |
| Entities | Entities and definitions |
| Attributes | Attributes, types, domains, nullability |
| Relationships | 1:1, 1:N, M:N, optionality |
| Identity | Primary/business/external keys |
| Invariants | Conditions that must always hold |
| Access patterns | Specific queries/reads/writes |
| Workload | RPS, concurrency, payload, growth |
| Consistency | Strong/eventual, transaction boundary |
| Lifecycle | Retention, archive, deletion |
| Security | Classification, tenant, access policy |
| Operations | SLO, backup, RPO/RTO, monitoring |
| Alternatives | Storage models considered |
| Decision | Choice and rationale |
| Revisit triggers | Signals requiring re-evaluation |

## 23. Common Mistakes

**"Choosing a database first and forcing data into it."** This can result in a model poorly suited for relationships, queries, and business invariants. Start from use cases and data requirements.

**"JSON data requires a document database."** No. JSON can be stored in a relational database when appropriate. The real questions are querying, constraints, lifecycle, and transactions.

**"Having relationships requires a graph database."** No. Foreign keys and joins in a relational database fit many common relationships. Graphs are useful when multi-hop traversal is the central workload.

**"Many-to-many is just two lists of IDs."** No. A relationship can have its own attributes and lifecycle; the relational model typically needs a junction entity/table.

**"One-to-one always requires splitting tables."** No. Split when there is a reason involving optionality, security, lifecycle, or access patterns.

**"The deeper a document is nested, the better."** No. Embedding data that grows without bound or is updated independently can create oversized documents and contention.

**"A flexible schema means no validation is needed."** No. Flexible data still requires contracts, versioning, validation, and compatibility rules.

**"All data must be strongly consistent."** No. Some data requires strict atomicity; search indexes/caches/analytics can accept eventual consistency if requirements permit.

**"Eventual consistency means no control is needed."** No. You need to define acceptable lag, retries, replay, duplicate handling, and how synchronizing states are displayed.

**"Adding a specialized database always improves performance."** No. It adds replication, monitoring, backup, operational, and consistency costs. Add it only when the workload proves the need.

**"A system only has one source of truth for all data."** Not necessarily. Authority can be per field and per workflow; document clearly who has authority to update which value.

**"Denormalization is just copying data and being done."** No. You must define the source of truth, update mechanisms, error handling, and projection rebuild capabilities.

**"The latest data always wins."** No. Consider authority, effective time, verification, and history.

**"Total requests/second is enough to choose a database."** No. Query shape, payload, selectivity, concurrency, write amplification, and latency percentiles all matter.

**"Having backups means having recoverability."** No. You must drill restores and measure actual RPO/RTO.

## 24. Practice Exercises

### Exercise 1. Identifying Entities

A store saves customers and shipping addresses. A customer can have multiple addresses, and each order needs to preserve the address at the time of ordering. How should this be modeled?

*Suggested answer:* `Customer` and `CustomerAddress` are separate entities if addresses are managed/reused. `Order` should keep a snapshot of the shipping address at order time so history does not change when the customer's address is updated.

### Exercise 2. Cardinality

A course has many learners and learners participate in many courses. What is the relationship? When is an intermediate entity needed?

*Answer:* M:N. Use `Enrollment` when the relationship has status, enrollment date, progress, payment, or its own attributes.

### Exercise 3. 1:N Relationship

A customer has many orders. Which table should hold the FK?

*Answer:* Usually place `customer_id` on the "many" side, `orders`, referencing `customers`.

### Exercise 4. Relationships with Attributes

Employees join projects with a role and allocation percentage. Why is the junction table a business entity?

*Answer:* The `Employee–Project` relationship has role, allocation, and effective time; it has its own data and lifecycle.

### Exercise 5. Choosing Document or Relational

A configuration profile has many attributes depending on type and is usually read/written in a single operation. What should be evaluated before choosing document?

*Answer:* Aggregate boundaries, size/growth, queries by attribute, shared relationships, validation, transactions, and independent update needs.

### Exercise 6. Choosing Graph

An application mainly fetches orders by `customer_id` and only joins a few tables. Is a graph database needed?

*Answer:* Usually no. Relational FK/indexes handle this naturally; graph is only worth considering when multi-hop traversal is a core query.

### Exercise 7. Key-Value

Sessions are accessed by a known session ID, without needing joins or attribute filtering. Which model could be suitable?

*Answer:* A key-value store or equivalent session storage mechanism, with TTL, durability, and security as required.

### Exercise 8. Time-Series

A table has a `created_at` column but only stores a few thousand orders per day. Is that sufficient reason to use a time-series database?

*Answer:* No. Having a timestamp does not automatically make a time-series workload. Evaluate volume, ingest rate, time-range queries, retention, and aggregation first.

### Exercise 9. Object Storage

An application stores lecture videos. Should videos be stored directly in the order/course table or use object storage?

*Answer:* Usually use object storage for large content and store metadata, object key, checksum, permissions, and lifecycle in the database.

### Exercise 10. Access Pattern

A dashboard needs to fetch the 20 most recent orders for a customer. What information should be recorded before choosing an index?

*Answer:* Filter `customer_id`, sort `created_at`, page size, frequency, cardinality, selectivity, and latency requirements; a composite index may be suitable after inspecting the query plan.

### Exercise 11. Transaction Boundary

Creating an order must simultaneously save the order and order items. If one order line fails, how should the system handle it?

*Answer:* If business rules require an order to exist only when all order lines are valid, write within a single transaction and roll back everything on failure.

### Exercise 12. Eventual Consistency

The search index updates a few seconds after a product is created. When is this acceptable?

*Answer:* When search permits that lag and the UI can handle unindexed states; authoritative transactional data is still written to the source of truth.

### Exercise 13. Embed or Reference

An order has 5–20 line items fixed after confirmation. A product can appear in millions of orders. What should be embedded?

*Suggested answer:* Order items can belong to the order aggregate; store a product reference and a snapshot of the name/SKU/price inside the item. Do not embed the entire product catalog into each order.

### Exercise 14. Tenant Key

Customer codes are unique only within each tenant. What scope should the unique constraint have?

*Answer:* Usually `UNIQUE(tenant_id, external_customer_id)`, not globally unique on `external_customer_id`.

### Exercise 15. Lifecycle

An image was deleted from a product, but object storage still retains the file. What needs to be managed?

*Answer:* Lifecycle between metadata and object, soft delete/retention, asynchronous cleanup, retries, orphan detection, and auditing.

### Exercise 16. Source of Truth

A product price changes after a customer has already placed an order. Should old invoices read the current price or the snapshot?

*Answer:* The snapshot of price/tax at the time of ordering or confirmation; the current catalog is the source for new transactions.

### Exercise 17. Polyglot Persistence

A system already has a relational database and wants to add a search engine. What points need to be defined?

*Answer:* Source of truth, projection schema, event/change capture, consistency lag, retry/replay, deletion propagation, rebuilding, and index operations.

### Exercise 18. Non-Functional Metrics

The team requests a "fast database". List questions to turn this requirement into measurable criteria.

*Suggested answer:* p95/p99 latency for specific use cases, peak throughput, concurrency, data volume, query shape, payload size, consistency, and measurement conditions.

### Exercise 19. RPO and RTO

A system tolerates losing at most 5 minutes of data and must recover within 30 minutes. What do these two numbers describe?

*Answer:* RPO is 5 minutes; RTO is 30 minutes. They must be verified via backup/restore/failover drills.

### Exercise 20. Explainable Decisions

A team chooses a document database because of a "flexible" schema. List at least four pieces of information needed in the ADR to evaluate the decision.

*Suggested answer:* Data shape/aggregates, access patterns, relationships and consistency, transaction scope, volume/growth, alternatives, trade-offs, operational skills, security, backup/restore, and revisit triggers.

## 25. Pre-Selection Requirements Checklist

- [ ] Use cases and actors have been described.
- [ ] Normal, exception, and historical data examples are available.
- [ ] Assumptions are separated from confirmed requirements.
- [ ] Entities, attributes, and identities have been identified.
- [ ] Cardinality, optionality, and relationship lifecycles are clear.
- [ ] Business keys and uniqueness scopes are clear.
- [ ] There is a list of read/write/query/aggregate access patterns.
- [ ] Query shapes, sorting, filtering, pagination, and joins have been identified.
- [ ] Invariants and transaction boundaries have been documented.
- [ ] Acceptable consistency and eventual lag have been defined.
- [ ] Retries, idempotency, and conflict handling have been considered.
- [ ] Volume, velocity, variety, growth, and payload sizes have been estimated.
- [ ] Retention, archiving, deletion, and data residency have been defined.
- [ ] Latency, throughput, concurrency, and availability have measurable targets.
- [ ] RPO/RTO and backup/restore procedures have been defined.
- [ ] Security, privacy, tenant isolation, and auditing have been considered.
- [ ] Storage models are compared based on realistic workloads.
- [ ] Source of truth and projections/read models have been identified.
- [ ] Operational costs and team skills have been accounted for.
- [ ] An ADR records the decision, alternatives, trade-offs, and revisit conditions.

## 26. Key Takeaways

- **Start from business workflows and decisions**, not by picking technology before understanding the data.
- Identify **data shapes**: tabular, document, key-value, wide-column, graph, time-series, event, file, or analytical data.
- Model **entities, identity, cardinality, optionality, and lifecycle**; a relationship can have its own attributes and require an intermediate entity.
- Access patterns describe real queries: filters, joins, sorting, pagination, aggregates, payloads, frequency, and concurrency.
- Define **invariants and transaction boundaries**; only use eventual consistency where the business can accept it.
- Estimate volume, velocity, variety, growth, retention, and hot/cold data.
- Turn latency, throughput, availability, durability, RPO/RTO, security, and operability into measurable criteria.
- Relational fits relationships, constraints, and transactions; document fits aggregates with flexible structures; key-value fits key-based access; graph fits traversal; search, time-series, object storage, and warehouses serve specialized workloads.
- Embed when data belongs to the same aggregate and is used together; reference when entities have independent lifecycles, sharing, or independent queries.
- Polyglot persistence can optimize workloads but adds synchronization, consistency, backup, monitoring, and operational skill costs.
- Clearly document source of truth, projections, alternatives, trade-offs, and revisit triggers in an ADR.
- Choose a solution only after requirements, models, and workloads are sufficiently clear; test with representative data and load before putting it into production.

A good data choice begins by understanding which business truths the system must protect, what shape the data has, how entities relate, and how the application uses them. When those requirements are clearly described, choosing relational or non-relational, one database or multiple stores becomes an evidence-based, explainable decision that can evolve as the real workload grows.

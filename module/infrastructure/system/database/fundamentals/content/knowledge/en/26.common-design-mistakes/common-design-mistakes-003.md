# Duplicating Business Data Without a Source of Truth

## 1. When the Same Fact Appears in Multiple Places

A sales system stores customer details in the `customers` table. When a customer places an order, the application copies the customer's name, email, phone number, and address into the `orders` table. After some time, the customer changes their email. The customers table is updated, yet thousands of older orders still retain the previous email. One screen displays information from `customers`, while another reads from `orders`; the same customer can appear with two different emails and no one knows which value is authoritative.

This is a common design mistake: **duplicating business data without defining a source of truth**. Data is stored multiple times, yet the system has no clear rules regarding who owns the value, how synchronization works, how conflicts are resolved, and when a copy is allowed to become stale.

Data duplication is not always wrong. An order may need to store the shipping address at order placement time; an order line item needs to store the unit price at sale time; a data warehouse may store snapshots of source data for historical analysis. Problems arise when copies are treated as equal current data without an owner or a consistency-maintenance process.

This lesson belongs to the **Common Design Mistakes** chapter of **DATABASE_FUNDAMENTALS**. The curriculum builds foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrent access, indexing, and principles for selecting, connecting, and operating data warehouses. Therefore, the content focuses on identifying where canonical data lives, distinguishing reference data from historical snapshots, recognizing update anomalies, and choosing controlled replication approaches.

After this lesson, learners can:

1. Explain the meaning of a source of truth for each business attribute.
2. Distinguish unintended duplicate data from intentional snapshots.
3. Identify insertion, update, and deletion anomalies caused by data duplication.
4. Design relationships using primary keys, foreign keys, and reference tables.
5. Choose between `JOIN`, `VIEW`, materialized views, caches, and analytical replicas.
6. Explain why dual writes and unruled synchronization easily create divergence.
7. Plan how to detect, reconcile, and migrate duplicated data.
8. Define the owner, origin, update timing, and acceptable staleness lag for each copy.

The SQL examples use **PostgreSQL**. Several principles apply to other DBMSs, though syntax, constraint mechanisms, and synchronization capabilities depend on the specific DBMS and application architecture.

---

## 2. What Is Business Data Duplication?

### 2.1. One Attribute, Multiple Stored Copies

Suppose a system has:

- `customers.email`: the customer's current email.
- `orders.customer_email`: email copied into each order.
- `support_tickets.customer_email`: email copied into each support ticket.
- `analytics_customer.email`: email copied into a reporting table.

If all four fields are used to answer the question "what is the customer's current email?", the system has multiple places storing the same current fact.

When the customer changes their email, every copy must be updated. If one process misses a copy or fails, the copies diverge. No standard foreign key constraint automatically guarantees these text columns remain equal.

### 2.2. Data Duplication vs. Identity Duplication

Two cases must be distinguished:

- **Identity duplication:** the same customer is created as multiple rows in `customers`, e.g., one person has two `customer_id`s.
- **Attribute duplication:** a customer has only one canonical row, yet their email/name/address is copied into multiple tables.

Both problems can occur together, but their remedies differ. Identity duplication requires entity resolution, merging, and updating foreign keys. Attribute duplication requires determining value ownership, copy type, and update rules.

### 2.3. Not Every Matching Value Is Bad Duplication

For example, two different customers share the same display name. That does not prove two rows are the same person. Conversely, if a customer changes email, both the old email and the new email can validly appear in history.

Distinguish between:

- Two rows with the same value belonging to two different entities.
- Two stored values both representing one current attribute.
- Two values belonging to two different points in time.
- A value intentionally copied to preserve a snapshot or serve queries.

Do not delete or merge data merely because text strings match.

---

## 3. What Is a Source of Truth?

### 3.1. The Source of Truth Holds Authority Over the Value

The source of truth for an attribute is the place where the system determines the authoritative value when discrepancies arise. Examples:

| Attribute | Common Source of Truth | Where Copies Might Exist? |
| --- | --- | --- |
| Customer's current email | `customers.email` or designated customer management system | Cache, search index, reports |
| Active product unit price | `products.current_price` | Catalog cache, search index |
| Unit price sold on an order | `order_items.unit_price` for that order | Invoices, financial reports |
| Current order status | `orders` table or designated status workflow | Cache, dashboard |
| Account balance | Ledger / financial transactions per chosen model | Summary balance table, cache |
| Confirmed shipping address | Address snapshot on the order | Invoices, shipping system |

The source of truth is determined by **business semantics**, not merely by where the most records live or where queries are fastest.

### 3.2. An Attribute Can Have Different Sources of Truth by Point in Time

`customers.email` can be the source of truth for the current email. However, the email printed on an invoice issued last month may be a historical snapshot per regulations or business policy.

Two similarly named fields answer two different questions:

- "Which email does the customer currently use?" → current email.
- "Which email was recorded on the invoice when it was issued?" → email at issuance time.

Do not sync the current email into every historical snapshot, as doing so can alter evidence of past transactions.

### 3.3. Assign an Owner for Each Data Domain

In large systems, sources of truth may live in different services or databases. For example:

- Customer service owns customer profiles.
- Catalog service owns current product names and prices.
- Order service owns order status and transaction snapshots.
- Payment service owns payment status.

Another service may store a copy for fast reads, provided it knows where that copy comes from, how it is updated, and how stale it is allowed to be.

Avoid saying "this database is the source of truth for everything" when in practice multiple business domains have separate owners.

### 3.4. Create a Data Dictionary Table

A practical way to avoid disputes is to document attribute ownership:

| Attribute | Owner | Copy | Purpose | Acceptable Lag |
| --- | --- | --- | --- | --- |
| Current email | Customer service | Profile cache | Fast display | Max 1 minute |
| Current product name | Catalog service | Search index | Search | Per index SLA |
| Price at order time | Order service | Do not sync back | Transaction history | Not applicable |
| Purchased order count | Order service | Summary dashboard | Reporting | 5 minutes |

Lag figures in the table are examples. Each system must define them based on business needs and technical capabilities.

### 3.5. Relation to Functional Dependencies and Normalization

Suppose each `customer_id` determines a current email and a current name. We have the functional dependencies:

~~~text
customer_id -> email, full_name
order_id -> customer_id
~~~

If the orders table has primary key `order_id` yet also stores `customer_email` as the current email, that value depends indirectly on `order_id` through `customer_id`. This is a transitive dependency and can cause update anomalies when the customer's email changes. Keeping customer attributes in the `customers` table ensures each current fact is stored in the proper place.

Normalization analysis does not mean every repeated value must be removed. If a column in an order represents `email_at_order_time`, that value depends on the transaction itself and the time of order creation; it is a snapshot with its own semantics, not a copy of the current email.

---

## 4. Why Duplicating Data Without a Source of Truth Causes Bugs

### 4.1. Update Anomalies

Suppose a customer's email is stored across 500 orders. The customer updates to a new email, yet the application only updates the `customers` table. Older orders still have the old email. One screen reads from `customers` and another reads from `orders`, producing two different results.

Even if attempting to update 500 rows with a separate command, risks remain:

- The update process stops midway.
- A service writes the old email after the sync job completes.
- Two concurrent operations write two different values.
- A new table is added but omitted from the update list.
- A retry job overwrites the new value with old data.

### 4.2. Insertion Anomalies

If the orders table is required to store a customer's email even when the customer has no orders yet, the system cannot store a customer profile independently without creating a fake order.

Conversely, if one table stores both customer and order data in the same row, adding a new customer may force filling in non-existent order columns. This indicates two entities with different lifecycles have been merged.

### 4.3. Deletion Anomalies

If customer name and address are stored only in the orders table, deleting the last order can erase the customer's details altogether. Customer info and transactions have different lifecycles; deleting a transaction should not accidentally erase a customer profile.

### 4.4. Inconsistency Between Reporting and Operations

The transactional table might store customer name as "Nguyen Van A", the reporting table as "Nguyễn Văn A", and the cache as "Nguyen A". When counting customers by name, reconciling, or searching, results depend on which table is queried.

Divergence is not merely a display issue. It can affect analytics, customer support, audits, and business decisions.

### 4.5. Increased Write Cost and Hard-to-Control Failures

Every copy adds another place to update, test, back up, recover, and monitor. When an attribute changes, the system must keep multiple copies in sync. Write and incident-handling costs can outgrow read benefits.

---

## 5. Relational Modeling Clarifies Canonical Data

### 5.1. A Design Prone to Data Duplication

A table combining customer and order details:

~~~sql
CREATE SCHEMA IF NOT EXISTS shop;

CREATE TABLE shop.order_export_bad (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    customer_name TEXT NOT NULL,
    customer_email TEXT NOT NULL,
    order_status TEXT NOT NULL,
    order_total NUMERIC(14, 2) NOT NULL
);
~~~

If a customer places 100 orders, the customer's name and email are stored 100 times. Changing the email requires updating many rows. Updating only part of them leaves data inconsistent.

A flattened table can work for a temporary export or staging table, but should not automatically become the source of truth for customer profiles.

### 5.2. Separating Entities and Referencing with Foreign Keys

Basic model:

~~~sql
CREATE SCHEMA IF NOT EXISTS shop;

CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES shop.customers(customer_id),
    status TEXT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Current customer information is stored once in `customers`. Orders reference customers by `customer_id`. The foreign key ensures orders only reference an existing customer.

To display the current email alongside an order, join both tables:

~~~sql
SELECT
    o.order_id,
    o.status,
    o.ordered_at,
    c.customer_id,
    c.full_name,
    c.email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id
WHERE o.order_id = 1001;
~~~

When the customer's email is updated in `customers`, this query returns the new email without modifying every order.

### 5.3. Foreign Keys Do Not Automatically Sync Copies

If `orders.customer_email` is still kept, the foreign key `orders.customer_id` only guarantees the customer exists. It does not guarantee `orders.customer_email = customers.email`.

`CHECK` constraints in PostgreSQL cannot be used to arbitrarily reference another table. Maintaining a copied value across multiple tables requires a separate synchronization mechanism—such as triggers, application transactions, or asynchronous workflows—each carrying its own limitations and costs.

The simplest approach when current values are needed is to query through the canonical relationship instead of storing an unnecessary copy.

### 5.4. Using a `VIEW` for Convenient Access

If multiple screens need the same join, you can create a view:

~~~sql
CREATE VIEW shop.order_customer_current AS
SELECT
    o.order_id,
    o.status,
    o.ordered_at,
    c.customer_id,
    c.full_name AS customer_name,
    c.email AS customer_email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
~~~

The application can read from it:

~~~sql
SELECT order_id, status, customer_name, customer_email
FROM shop.order_customer_current
WHERE order_id = 1001;
~~~

A standard view stores a query definition, not a physical copy of the result set like a physical table. Every time it is queried, the DBMS executes the view logic over current data according to its engine mechanisms.

Views aid logic reuse and reduce the risk of each screen writing joins differently. However, views do not automatically solve permission, performance, or data quality issues.

---

## 6. Distinguishing Canonical Data, Snapshots, and Derived Data

### 6.1. Canonical / Current Data

This is the authoritative current value designated by the system. Examples:

- Customer's current email.
- Current address in customer profile.
- Current product name in catalog.
- Current order status.

Each attribute needs clear ownership. If an attribute has multiple independent writers with no arbitration rule, maintaining consistency is difficult.

### 6.2. Historical Snapshot

A snapshot preserves values at a point in time to maintain transaction context. Example:

~~~sql
CREATE TABLE shop.order_shipping_snapshots (
    order_id BIGINT PRIMARY KEY
        REFERENCES shop.orders(order_id),
    recipient_name TEXT NOT NULL,
    shipping_address TEXT NOT NULL,
    recipient_phone TEXT NOT NULL,
    captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

If the customer changes their address after placing an order, the shipping address of the confirmed order may still need to stay unchanged. The snapshot answers "where was this order requested to be shipped at confirmation time?", whereas `customers.current_address` answers "what is the current address on file?".

These are two different facts across time. Do not automatically update historical snapshots just to match the current profile.

### 6.3. Selling Price at Transaction Time

Current product names and prices belong to the catalog. However, order line items typically need to keep the price at sale time:

~~~sql
CREATE TABLE shop.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_name TEXT NOT NULL,
    current_price NUMERIC(14, 2) NOT NULL CHECK (current_price >= 0)
);

CREATE TABLE shop.order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES shop.orders(order_id),
    product_id BIGINT NOT NULL REFERENCES shop.products(product_id),
    product_name_snapshot TEXT NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
~~~

`product_id` links to the canonical product. `product_name_snapshot` and `unit_price` record the transaction details at the time of sale per business policy.

If a product changes its name or raises its price tomorrow, old invoices must still display the transaction-time details. This snapshot is an intentional copy with a clear timestamp and purpose.

### 6.4. Derived Data

Some values are computed from other data, such as:

- Order total from line items.
- Order count for a customer.
- Remaining product inventory from stock-in/stock-out records.
- Daily total revenue.

If it can be computed directly at reasonable cost, there is no need to store the derived value additionally. Example:

~~~sql
SELECT
    order_id,
    SUM(quantity * unit_price) AS calculated_total
FROM shop.order_items
GROUP BY order_id;
~~~

If storing `orders.total_amount` for fast reads, this is materialized derived data. The system must define how it updates when items are added/edited/deleted, how rollbacks are handled, and run periodic reconciliation.

### 6.5. Comparison Table

| Data Type | Question Answered | Updated When Current Source Changes? |
| --- | --- | --- |
| Canonical / current | What is the current value? | Yes, at the owning source |
| Snapshot | What was the value at transaction time? | Not updated to current value |
| Derived | What is the value computed from source data? | Yes, per calculation rules and update schedule |
| Cache / replica | What is the latest copy of the source? | Yes, per sync mechanism and lag |
| Audit / history | Who changed what, and when? | Appends new events, does not overwrite |

Identical column names do not mean two fields share the same semantics. Name and document them clearly to distinguish `current`, `snapshot`, `calculated`, `cached`, or effective time.

---

## 7. When Should Data Be Copied Intentionally?

### 7.1. Fast Reads or Offloading the Source

An application may need to display customer names alongside an order list with low latency. If joining to the canonical source is too costly for a specific workload, a cache, search index, summary table, or read replica can be used.

Replication decisions should be backed by metrics:

- How much time and I/O does the current query consume?
- Can it be improved with indexes or query plans?
- Where will the copy relieve load?
- Is data staleness of a few seconds/minutes acceptable?
- How will lost messages, retries, and update ordering be handled?
- How can the copy be rebuilt if corrupted?

Do not denormalize just because a `JOIN` "looks slow". Measure on representative data and check indexes first.

### 7.2. Caching

A cache stores a copy for fast access, such as caching customer profiles by `customer_id`.

Define:

- Cache keys and tenant scope.
- TTL or invalidation policy.
- When the cache updates upon source changes.
- Behavior on cache miss or cache unavailability.
- How to prevent stale values from overwriting newer ones.
- How to clear or refresh caches on deployment.

Caches are generally not sources of truth. If the cache is lost, the application must be able to fetch from the owning source.

### 7.3. Read Replicas

Read replicas serve read queries or provide standby redundancy depending on architecture. Replicas can lag behind the primary. A recently committed write might not immediately appear on a replica.

Therefore, flows requiring read-after-write consistency may need to read from the primary or use appropriate wait/routing mechanisms. Do not assume replicas are always instantaneously synchronized.

### 7.4. Materialized Views

PostgreSQL materialized views store query results as of the refresh time:

~~~sql
CREATE MATERIALIZED VIEW shop.customer_order_totals AS
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM shop.customers AS c
LEFT JOIN shop.orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name;
~~~

Refresh when needed:

~~~sql
REFRESH MATERIALIZED VIEW shop.customer_order_totals;
~~~

Materialized views are useful for heavy reports, but results only reflect data as of the last refresh. If real-time freshness is required, evaluate a different maintenance strategy.

PostgreSQL supports `REFRESH MATERIALIZED VIEW CONCURRENTLY` when conditions are met, including having an appropriate unique index on the materialized view. This refresh mode has its own limitations and costs; check the documentation for the version in use.

For the view above, you can create a unique index per customer to satisfy this requirement:

~~~sql
CREATE UNIQUE INDEX uq_customer_order_totals_customer
ON shop.customer_order_totals(customer_id);

REFRESH MATERIALIZED VIEW CONCURRENTLY shop.customer_order_totals;
~~~

### 7.5. Maintained Summary Tables

A `customer_stats` table storing order count and total spend can speed up reads. However, whenever an order changes status, is canceled, refunded, or adjusted, the summary metrics must be updated accurately.

If choosing to persist them:

- Document the formula and business definition explicitly.
- Define the updating transaction or pipeline.
- Include keys to prevent duplicate processing.
- Provide a way to rebuild from source data.
- Schedule a reconciliation job for discrepancies.
- Do not let multiple services independently write the same figure without an owner.

### 7.6. Data Warehouses and Analytical Replicas

Data warehouses typically ingest data from multiple systems via ETL/ELT. Keeping copies is intentional for historical analysis, integration, and high-volume queries.

Still, pipelines must preserve lineage:

- Source table and source column.
- Extraction timestamp.
- Transformation rules.
- Business keys and merging rules.
- Data refresh timestamp.
- Handling of late-arriving data and historical corrections.

A warehouse table does not automatically become the transactional source of truth merely because it holds a fuller copy.

---

## 8. Why Dual Writes Easily Create Divergence

### 8.1. Non-Atomic Writes to Two Places

An application updates an email in the database and then sends a message to update a cache or search index:

~~~text
1. UPDATE customers SET email = ...
2. Publish event to message broker
3. Update search index/cache
~~~

If step 1 succeeds but step 2 fails, the source of truth has changed while the copy never receives the update.

If the event is published first and the database rolls back, consumers may update copies with values that were never committed.

If retries lack idempotency, the same event can be processed multiple times. If an older event arrives after a newer event, the stale value can overwrite the newer value.

### 8.2. Transactional Outbox

A common pattern writes business changes and an outbox event in the same database transaction:

~~~sql
CREATE TABLE shop.outbox_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ
);
~~~

Within a transaction, use `UPDATE ... RETURNING` to create an event only if the customer row was actually updated:

~~~sql
WITH changed AS (
    UPDATE shop.customers
    SET email = 'lan.new@example.test',
        version = version + 1,
        updated_at = NOW()
    WHERE customer_id = 1001
    RETURNING customer_id, email, version, updated_at
)
INSERT INTO shop.outbox_events
    (aggregate_type, aggregate_id, event_type, payload)
SELECT
    'customer',
    changed.customer_id,
    'CustomerEmailChanged',
    jsonb_build_object(
        'customer_id', changed.customer_id,
            'email', changed.email,
            'version', changed.version,
            'updated_at', changed.updated_at
    )
FROM changed;
~~~

A publisher reads the outbox and dispatches events after the transaction commits. If the publisher temporarily stops, events remain safely in the database for redelivery.

An outbox does not by itself guarantee consumers receive events exactly once. Consumers need idempotency, tracking processed events or using versions to discard stale events. Retry policies, dead-letter queues, and backlog monitoring are also needed.

### 8.3. Consumers Must Handle Duplicates and Out-of-Order Events

Suppose each customer has a monotonically increasing version. A consumer applies only events newer than the stored version:

~~~sql
CREATE TABLE shop.customer_search_projection (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL,
    source_version BIGINT NOT NULL DEFAULT 0
);

UPDATE shop.customer_search_projection
SET email = 'lan.new@example.test',
    source_version = 12
WHERE customer_id = 1001
  AND source_version < 12;
~~~

The version condition prevents old events from overwriting newer ones. This is a simplified example; versions must be generated and managed at the owning source, and projection updates must be atomic.

The `UPDATE` statement above assumes the projection already has a row for that customer; creation events need an `INSERT`/`UPSERT` first or a single version-conditioned `UPSERT`. Consumers should also record processed events in the same transaction as the projection change for safe retries.

### 8.4. No Single Synchronization Method Fits Every System

Several options exist:

| Mechanism | Characteristics | What Must Be Managed |
| --- | --- | --- |
| Single transaction in same DB | Changes commit/roll back together | Locks, update order, transaction scope |
| Triggers | Syncs inside DB when source operation occurs | Hidden side effects, complex logic, performance, debugging |
| Application transaction | Application coordinates changes | Must not miss any write path |
| Transactional outbox + consumer | Events written atomically with source changes | Retries, idempotency, ordering, latency |
| CDC | Reads changes from database logs | Schema evolution, offsets, duplicates, retention |
| Scheduled reconciliation | Periodic cross-checking | Divergence window before next repair run |

If data requires immediate consistency within a transaction, prefer keeping one source in the same transaction and querying relationally. If copies tolerate lag, asynchronous pipelines can work, provided lag SLAs and recovery procedures are clearly specified.

## 9. Constraints That Reduce Accidental Duplication Risks

### 9.1. `PRIMARY KEY` and `UNIQUE`

Primary keys identify rows in a table. Unique constraints protect uniqueness of business keys when the model permits:

~~~sql
ALTER TABLE shop.customers
ADD CONSTRAINT uq_customers_email UNIQUE (email);
~~~

This example applies only if the table does not already have an equivalent unique constraint or unique index; do not create duplicate constraints on the same column.

Email is not always a permanent human identifier. If business rules allow email changes or shared emails across users, choose another business key and define an appropriate uniqueness policy.

### 9.2. `FOREIGN KEY`

Foreign keys express relationships instead of copying all parent attributes:

~~~sql
ALTER TABLE shop.orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES shop.customers(customer_id);
~~~

Only add the constraint if the table does not already have an equivalent foreign key and existing data is valid; the model in Section 5 already declared the foreign key at table creation time.

Foreign keys ensure valid references, though they do not automatically synchronize copied name/email columns if the application still keeps them on the child table.

### 9.3. `CHECK` Only Validates the Current Row

Example:

~~~sql
ALTER TABLE shop.order_items
ADD CONSTRAINT ck_order_items_quantity_positive
CHECK (quantity > 0);
~~~

If an equivalent `CHECK` was already declared at table creation, there is no need to add it again.

`CHECK` is suited for protecting intra-row rules. Do not use `CHECK` assuming it can query rows in another table or keep multiple tables in sync.

### 9.4. Composite Keys for Multi-Tenant Data

If `customer_id` is unique only within each tenant, the model must reflect that:

This is an alternative model to the global `customer_id` example in Section 5; use it when keys are unique only within a tenant scope rather than creating another `customers` table of the same name in the same schema.

~~~sql
CREATE TABLE shop.customers (
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    email TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id),
    UNIQUE (tenant_id, email)
);

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES shop.customers(tenant_id, customer_id)
);
~~~

The composite foreign key prevents an order in tenant A from accidentally referencing a customer with the same `customer_id` in tenant B. Copying `tenant_id` or `customer_id` as disconnected fields without proper constraints can cause cross-tenant linking bugs.

---

## 10. Detecting Duplicated and Divergent Data

### 10.1. Finding Copies That Differ from the Source of Truth

Suppose a legacy table has `orders.customer_email` and the canonical table has `customers.email`. Find mismatched rows:

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.customer_email AS copied_email,
    c.email AS canonical_email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id
WHERE o.customer_email IS DISTINCT FROM c.email
ORDER BY o.order_id;
~~~

`IS DISTINCT FROM` compares `NULL` safely. It returns `TRUE` when two values differ, including when one side is `NULL` and the other is non-`NULL`.

### 10.2. Measuring Divergence Volume

~~~sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE o.customer_email IS DISTINCT FROM c.email
    ) AS mismatched_orders
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
~~~

The mismatch ratio helps gauge migration scope. However, counts alone do not indicate which value is correct. Historical sources, change timestamps, and business semantics must be checked before fixing data.

### 10.3. Detecting Multiple Profiles Sharing an Email

~~~sql
SELECT
    lower(trim(email)) AS normalized_email,
    COUNT(*) AS customer_count,
    ARRAY_AGG(customer_id ORDER BY customer_id) AS customer_ids
FROM shop.customers
GROUP BY lower(trim(email))
HAVING COUNT(*) > 1
ORDER BY customer_count DESC;
~~~

This query identifies duplicate candidates, not an automatic merge command. Two people might share a family or organizational email. Email normalization must also follow business policy; do not arbitrarily strip dots or plus-addressed suffixes, as those rules depend on the email provider.

### 10.4. Checking Whether Copies Match Update Timestamps

If the replica table has `source_updated_at`, compare against the source timestamp:

~~~sql
SELECT
    p.customer_id,
    p.source_updated_at,
    c.updated_at AS canonical_updated_at,
    p.source_version,
    c.version AS canonical_version
FROM shop.customer_projection AS p
JOIN shop.customers AS c
  ON c.customer_id = p.customer_id
WHERE p.source_version < c.version;
~~~

A copy with a lower version than the source may be lagging. Versions are usually more reliable than comparing timestamps across systems with differing clocks or time zones, though they must be managed consistently.

### 10.5. Reconciliation Must Have Scope and Schedule

Periodic reconciliation must define:

- Which tables and attributes are compared.
- Joining keys to match the same entity.
- Rules for excluding historical snapshots.
- How to handle `NULL`s and formatting differences.
- Divergence thresholds that trigger alerts.
- Who is authorized to repair copies or the canonical source.
- How results and remediation audits are stored.

Do not run a bulk `UPDATE` to force all values equal before confirming which copies are valid historical data.

---

## 11. Remediating a Design with Duplicated Data

### 11.1. Step 1: Inventory Attributes and Storage Locations

Example:

| Attribute | Current Storage | Current Meaning | Intended Source |
| --- | --- | --- | --- |
| `customer_email` | `customers` | Current email | `customers` |
| `customer_email` | `orders` | Unclear: current email or snapshot? | Needs confirmation |
| `customer_name` | `support_tickets` | Might be name at ticket creation | Needs confirmation |
| `product_price` | `products` | Current price | `products` |
| `unit_price` | `order_items` | Price at time of sale | `order_items` |

Do not drop a column before understanding why it exists and which consumers read it.

### 11.2. Step 2: Classify Each Copy

Each field falls into one of these categories:

1. Redundant copy of current data.
2. Intentional snapshot.
3. Derived data.
4. Synchronized cache/projection.
5. Audit or historical record.

Only the first category typically needs removal from the transactional model after migrating consumers. The others should be retained or have their update mechanisms redesigned appropriately.

### 11.3. Step 3: Determine the Right Value Before Consolidating

If `orders.customer_email` differs from `customers.email`, you cannot assume the email in `customers` is always right for every order. Older orders may require the email at placement time.

Change history or timestamps can help identify snapshots. If insufficient data exists to distinguish them, business rules or exception-handling workflows are required. Log row counts that cannot be classified automatically.

### 11.4. Step 4: Create Canonical Relationships and Backfill Keys

If a legacy table only stores email, identify the matching customer via reliable rules, create/reconcile customers, and populate `customer_id`. Do not join by current email if emails can change without history.

First, add the foreign key column as nullable to allow incremental backfilling:

~~~sql
ALTER TABLE shop.orders
ADD COLUMN customer_id BIGINT;
~~~

Before backfilling, check for emails matching multiple profiles:

~~~sql
SELECT
    lower(trim(email)) AS normalized_email,
    COUNT(*) AS matches
FROM shop.customers
GROUP BY lower(trim(email))
HAVING COUNT(*) > 1;
~~~

Next, verify each order matches exactly one customer profile:

~~~sql
SELECT
    o.order_id,
    o.customer_email,
    COUNT(c.customer_id) AS match_count
FROM shop.orders AS o
LEFT JOIN shop.customers AS c
  ON lower(trim(o.customer_email)) = lower(trim(c.email))
WHERE o.customer_id IS NULL
GROUP BY o.order_id, o.customer_email
HAVING COUNT(c.customer_id) <> 1;
~~~

Results must be resolved before backfilling: `match_count = 0` means no customer found, while greater than 1 is ambiguous. Do not run the update step until every row has a confirmed unique mapping.

Once unmatched and ambiguous cases are resolved, run the backfill:

~~~sql
UPDATE shop.orders AS o
SET customer_id = c.customer_id
FROM shop.customers AS c
WHERE o.customer_id IS NULL
  AND lower(trim(o.customer_email)) = lower(trim(c.email));
~~~

Only after resolving all ambiguous and unmatched rows should you consider making `customer_id` `NOT NULL` and adding a foreign key. If an order can exist unattached to a customer, keep it nullable per business rules.

### 11.5. Step 5: Switch Consumers and Stop Writing Redundant Copies

A safe rollout path can be:

1. Add canonical relationships and required constraints.
2. Backfill, reconcile, and resolve exceptions.
3. Deploy application reads from the canonical source via `JOIN`/views.
4. Monitor legacy consumers and queries still reading the copied column.
5. Stop writing the redundant column.
6. After confirming zero remaining consumers, drop the column or rename it clearly as a snapshot if business rules require.

When multiple application versions run concurrently, use expand-and-contract so older instances do not fail during cutover.

### 11.6. Step 6: Add Safeguards to Prevent Recurrence

- `UNIQUE` constraints for appropriate business keys.
- Foreign keys for relationships.
- `CHECK` constraints for intra-row rules.
- Migration and seed testing.
- Enforce write permissions by data owner.
- Audit critical changes.
- Periodic reconciliation for caches/projections.
- Monitor lag, consumer errors, and outbox backlogs.

Constraints do not replace defining attribute ownership, but they help enforce invariants that the database can express.

---

## 12. Practical Design Principles

### 12.1. One Current Attribute, One Clear Owner

If two services are both permitted to modify `customer.email` independently, define who holds authority. There may be many read copies, yet there must be one authoritative write path or a defined merge rule.

### 12.2. Copies Must Have a Purpose and Lifespan

For every copy, answer:

- Why is it copied?
- Who owns the source data?
- From where and how does it receive updates?
- What is the acceptable lag?
- What happens when events are lost or consumers fail?
- Can it be rebuilt from the source?
- When is the copy retired?

If these cannot be answered, the copy may be unnecessary.

### 12.3. Distinguish Immediate Consistency from Eventual Consistency

**Strong consistency** within a transaction scope may be needed when values must be observed simultaneously under business rules.

**Eventual consistency** tolerates lagging copies for a period, provided the system has convergence and error-handling mechanisms.

Do not say "data is synced" without specifying when it syncs, within what timeframe, and what happens on failure.

### 12.4. Avoid Dual Writes Without Recovery Mechanisms

If an operation must write to both a database and a message broker, two independent writes can partially succeed. Use outbox/CDC or appropriate transactional mechanisms; consumers need idempotency and error observability.

### 12.5. Compute Before Materializing Derived Data

If a value can be computed quickly with a query, start with direct computation. When performance evidence warrants materialization, define the formula, update mechanism, and reconciliation.

Do not store `customer_order_count` and let each endpoint increment/decrement it by guesswork. A single order cancellation, refund, data import, or retry can make the counter drift.

### 12.6. Historical Data Must Stay Immutable According to Semantics

Transaction snapshots, audit logs, and ledgers typically need to preserve values recorded at capture time. Bulk updating them to resemble current profiles can corrupt history.

If historical errors need correction, use an audited adjustment workflow that records changes per policy rather than silently overwriting.

### 12.7. Do Not Optimize by Blind Duplication

Denormalization can improve reads, yet increases write cost, storage, sync logic, and operational overhead. Evaluate overall read/write workloads, latency, recoverability, and rebuild costs.

---

## 13. Side-by-Side Comparison: Flawed vs. Source-of-Truth Design

| Scenario | Error-Prone Design | Intentional Design |
| --- | --- | --- |
| Customer current email | Copied into every order and ticket and treated as current | Stored in customer profile; joined when needed |
| Order shipping address | Reads customer's current address for all historical orders | Snapshots confirmed shipping address on each order |
| Product price | Updates prices in all order items when catalog changes | Current price in catalog; sale price snapshot in order item |
| Customer order count | Each service independently increments a counter | Computed from orders or owned projection with rebuild & reconciliation |
| Search index | Lets users edit search copies directly | Owned by catalog/customer service; index receives events/CDC |
| Data warehouse | Uses ETL tables to overwrite transactional profiles | Warehouse serves analytics; source systems retain write authority |
| Account balance | Multiple tables independently update balances | Ledger chosen as canonical source; summary balance is a controlled projection |

---

## 14. Applied Exercises

### Exercise 1 — Identifying the Source of Truth

An application stores email in `customers`, `orders`, `support_tickets`, and Redis.

**Task:** Identify the source of truth for current email. Classify the remaining copies and state their likely purposes.

**Hint:** The customer profile or designated customer service is the source of truth. Redis is a cache; `orders`/`tickets` need evaluation to see if they are historical snapshots or merely redundant copies.

### Exercise 2 — Distinguishing Snapshots

A customer changes their address after placing an order. The existing order still needs to be delivered to the confirmed address.

**Question:** Should the address in all past orders be updated? Which fields should be stored where?

**Hint:** Keep the current address in the customer profile and snapshot the shipping address on the order. The two fields have different temporal semantics.

### Exercise 3 — Identifying Update Anomalies

A customer has 200 orders. The team updates the email in `customers` but does not update `orders`.

**Task:** Explain the divergence and write a query to find orders whose copied email differs from the canonical email.

**Hint:** Join by `customer_id` and use `IS DISTINCT FROM` to find discrepancies, though before fixing, confirm whether `orders` is meant to be a historical snapshot.

### Exercise 4 — Choosing Between `JOIN` and Cache

The profile page needs exact current data; the dashboard tolerates a 2-minute lag.

**Task:** Propose read strategies for both screens.

**Hint:** The profile page can read from the canonical source/`JOIN`. The dashboard can use a projection/cache or materialized view with explicit refresh and lag SLAs.

### Exercise 5 — Partial Dual-Write Failure

The application updates `customers` successfully, yet fails to publish an event to the broker.

**Question:** What happens to the search index copy? Which mechanism prevents lost events?

**Hint:** The index becomes stale. A transactional outbox writes the event in the same transaction as the customer update; a publisher retries and consumers process idempotently.

### Exercise 6 — Handling Out-of-Order Events

A consumer receives event version 12 and then receives event version 11.

**Task:** Explain how to prevent the older version from overwriting the newer copy.

**Hint:** Store `source_version` and apply only events whose version is greater than the current stored version.

### Exercise 7 — Distinguishing Derived and Canonical Data

The `customers` table stores `order_count`. The `orders` table stores individual orders.

**Question:** What kind of data is `order_count`? What must be done if it is persisted for fast reads?

**Hint:** It is derived data. You must define the formula, update mechanism, retry/cancellation handling, and a rebuild/reconciliation job.

### Exercise 8 — Finding Duplicate Profile Candidates

Write a query to find duplicate emails after normalizing case and whitespace.

**Hint:** Group by `lower(trim(email))` and filter with `HAVING COUNT(*) > 1`. Results are only candidates requiring verification, not automatic merging.

### Exercise 9 — Migrating from Copies to Canonical Relations

The `orders` table currently stores only `customer_email`, without `customer_id`. Some customers have changed emails.

**Task:** Why could backfilling by current email assign the wrong customer? What data or process is needed?

**Hint:** Email change history, external identifiers, transaction timestamps, or a reconciliation process are needed. Current email is not necessarily the email at order placement time.

### Exercise 10 — Evaluating Denormalization

A `JOIN` query takes 300 ms on large tables.

**Task:** Outline the steps before deciding to copy data into another table.

**Hint:** Inspect `EXPLAIN ANALYZE`, check indexes/statistics, measure frequency and I/O, optimize the query first, and define lag SLAs and sync/rebuild costs if materializing.

---

## 15. Checklist Before Storing Duplicate Data

| Question | What Must Be Defined |
| --- | --- |
| Which business fact does this attribute describe? | Semantics and temporal scope |
| Where is the source of truth? | Authoritative table/service |
| Who is allowed to write the value? | Owner and write permissions |
| Is the copy truly necessary? | Measured benefit vs. `JOIN`/query |
| Is the copy a snapshot, derived, cache, or projection? | Data category and usage |
| How fresh must the copy be? | Consistency SLA and acceptable lag |
| How do updates propagate? | Transaction, trigger, outbox, CDC, or refresh |
| How are retries and duplicate events handled? | Idempotency and processing keys |
| How are out-of-order events handled? | Versioning or ordering rules |
| Can the copy be rebuilt? | Source data and reconstruction procedure |
| Are discrepancies checked periodically? | Reconciliation and alerting |
| Could historical snapshots be updated by mistake? | Immutability policy and auditing |
| Which constraints protect relationships? | PK, `UNIQUE`, FK, `CHECK` |
| What happens when the source changes schema? | Versioning and consumer compatibility |
| What happens when the source is deleted or anonymized? | Retention, cascades, privacy, and compliance |
| Is there a plan to migrate off redundant copies? | Backfill, consumer cutover, stop writes, and contract |

## 16. Takeaways

- Duplicating business data without a source of truth creates insertion, update, and deletion anomalies and causes screens or reports to return conflicting truths.
- Every current attribute needs clear ownership. Foreign keys protect relationships but do not automatically synchronize copied columns.
- Current data, historical snapshots, derived data, caches, and analytical replicas have distinct semantics. Do not force them to match if they answer different questions.
- Start with a relational model and `JOIN`/views. Materialize or replicate only when backed by measured performance or architectural reasons.
- Copies require a purpose, owner, origin, update policy, lag SLA, idempotency, rebuild capability, and reconciliation.
- Independent dual writes are prone to partial failure. Outbox/CDC enables recoverable change propagation, yet consumers still must handle duplicates and out-of-order delivery.
- When remediating existing duplication, classify snapshots vs. redundant copies, determine correct values, backfill, switch consumers, and drop columns only after verification.
- Denormalization involves trade-offs. Read speed must be balanced against write, storage, synchronization, and operational costs.

Designing clear sources of truth and boundaries between current data, snapshots, and copies helps systems maintain integrity, support reliable transactions, and serve reporting without creating multiple unauthoritative versions of the same fact in **DATABASE_FUNDAMENTALS**.

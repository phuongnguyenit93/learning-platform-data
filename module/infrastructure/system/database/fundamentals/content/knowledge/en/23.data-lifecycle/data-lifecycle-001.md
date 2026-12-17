# Current Data, Historical Data, and Derived Data

A sales system needs to know what status an order is currently in, what changes the order has gone through, and what the monthly revenue is. These three questions typically require three different ways of representing data:

- **Current data** describes the state considered the latest for an entity at query time.
- **Historical data** stores past states or events so that it is possible to explain what happened and when.
- **Derived data** is computed or generated from source data, such as total revenue, daily order counts, search indexes, or caches.

If only the current state is stored, the system has difficulty answering "when did the order change from PENDING to PAID?". If only every event is stored without a way to query the latest state, the application may have to recompute too much. If summary tables are created without tracking their source and update timestamp, users may mistake stale figures for the latest figures.

This lesson belongs to the **Data Lifecycle** chapter of the **DATABASE_FUNDAMENTALS** module. Within the scope of building a foundation in database management systems, relational and non-relational models, table structures, keys, constraints, normalization, SQL, transactions, concurrency, indexes, and data warehouses, this lesson shows how data changes and is used over time. The content explains the role, design, querying, updating, and management of the three data groups in relational systems, while showing how they relate to data warehouses and applications. SQL examples focus on PostgreSQL; other database management systems may have different syntax and history storage mechanisms.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between current data, historical data, events, and derived data.
2. Identify the source of truth for each type of information.
3. Choose among storing current state, change history, event logs, and snapshots.
4. Distinguish business effective time (valid time) from system recording time (transaction/recorded time).
5. Design history tables with validity intervals and query state as of a point in time.
6. Explain SCD Type 1 and Type 2 history storage models in data warehouses.
7. Recognize views, materialized views, summary tables, caches, and projections as forms of derived data.
8. Evaluate freshness, consistency, lineage, and refresh costs of derived data.
9. Choose an appropriate recomputation, synchronous update, or asynchronous update strategy.
10. Design archiving, retention, deletion, and verification processes across the data lifecycle.

## 2. Three Data Groups and the Questions They Answer

### 2.1. Current Data: The Latest State

Current data describes the value currently in effect from the application's perspective. For example:

- Order 100 is currently in the PAID status.
- A customer account currently has the latest email address.
- A product is currently being sold at the current price.
- A bank account has the currently recorded balance.

A current table typically keeps one row per entity or business key. When information changes, the current row is updated.

~~~sql
CREATE TABLE customers_current (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
~~~

This table is convenient for application operations: looking up a customer, displaying a profile, and checking status. However, if an UPDATE overwrites the old email, this table alone cannot tell what the previous email was.

### 2.2. Historical Data: What Happened in the Past?

Historical data retains old information or records changes over time. It serves:

- Auditing and change tracking.
- "As of" reporting at a point in time in the past.
- Incident investigation or business dispute resolution.
- Trend and behavior analysis.
- State recovery or data reconstruction when needed.

For example, order status history might record:

| order_id | status | changed_at | changed_by |
|---:|---|---|---|
| 100 | PENDING | 2026-12-01 09:00 | checkout_api |
| 100 | CONFIRMED | 2026-12-01 09:02 | payment_worker |
| 100 | PAID | 2026-12-01 09:03 | payment_worker |
| 100 | SHIPPED | 2026-12-02 14:10 | warehouse_app |

This is an event-style state transition history. It differs from a current table that only stores SHIPPED.

### 2.3. Derived Data: Results Computed from Other Data

Derived data is created from one or more sources:

- Order total amount from order line items.
- Daily order counts from the orders table.
- Customer ranking scores from revenue and purchase frequency.
- Search indexes from product names and descriptions.
- Caches of query results or configurations.
- Features for analytical models from multiple tables.

Derived data can be computed at query time, pre-stored in a table/materialized view, or stored outside the database such as in a cache, search engine, or data warehouse.

### 2.4. Comparison Table

| Characteristic | Current | Historical | Derived |
|---|---|---|---|
| Primary question | What is the state now? | What was the past state/event? | What result is computed from sources? |
| Update method | Usually UPDATE/UPSERT | Usually append or close validity interval | Refresh, recompute, or incremental update |
| Example | customers_current | customer_history | customer_order_summary |
| Source of truth | Usually the active operational source | Traceability source per policy | Usually depends on other sources |
| Main risks | Overwriting, losing history, lost updates | Missing events, wrong timestamps, unintended edits/deletes | Stale data, source drift, wrong formulas |

A system can use all three. They are not three equivalent copies: each group answers a different question and has its own update rules.

## 3. Source of Truth and Data Responsibility

### 3.1. Source of Truth

**Source of truth** is the designated authoritative source for a business event or attribute. For example:

- The order service is the source of truth for order status.
- The payment service is the source of truth for payment transaction results.
- The identity system is the source of truth for user identity.
- The ledger transaction table is the source of truth for balance movements; the current balance may be a balance computed or stored for acceleration from the ledger.

Not every table with the same column has the authority to determine the canonical value. If two systems both independently update "payment status," they can conflict without an arbitration rule.

### 3.2. Distinguishing Authoritative Records from Read Replicas/Copies

An application may replicate data from a source service to:

- Read replicas.
- Projection tables serving UI screens.
- Materialized views.
- Search engines.
- Data warehouses.

These copies may be optimized for querying, but they do not automatically become the source of truth. When discrepancies occur, it is necessary to know which data should be reconciled against and rebuilt from where.

### 3.3. Data Ownership and Lineage

For each critical dataset, the following should be documented:

- Business owner and responsible engineering team.
- Source system/table.
- Transformation rules and computation logic version.
- Destination systems and intended usage.
- Sync frequency, watermark, or last update timestamp.
- Retention policy, sensitivity classification, and deletion rules.

**Data lineage** describes the path of data from its source through transformation steps to a derived table or report. Lineage helps investigate incorrect figures, assess the impact of schema changes, and reproduce results.

## 4. Historical Data: Different Storage Approaches

### 4.1. Event Log

An event log stores each event that occurred, typically in an append-only manner:

~~~sql
CREATE TABLE order_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actor TEXT,
    details JSONB,
    UNIQUE (order_id, aggregate_version)
);
~~~

Event example:

~~~sql
INSERT INTO order_events
    (order_id, aggregate_version, event_type, event_at, actor, details)
VALUES
    (100, 3, 'STATUS_CHANGED', clock_timestamp(),
     'payment_worker',
     '{"from":"CONFIRMED","to":"PAID"}'::jsonb);
~~~

An event log answers the question "what events have occurred?". An event should describe what happened, have a stable identifier, and contain enough information to explain or reprocess according to the intended purpose.

aggregate_version indicates the version order within an order; events should not be ordered solely by event_at because two events can share a timestamp or arrive at the system out of business order. event_at is when the event took effect/occurred according to the source; recorded_at is when the database recorded it. For event logs requiring high integrity, restrict UPDATE/DELETE permissions and manage retention through a dedicated process.

Do not store everything in a single JSONB column without a schema or versioning convention. Attributes that are frequently queried, constrained, or joined should have appropriate relational columns.

### 4.2. Change Audit Table

An audit log typically records who changed which object, when, what changed, and through which access path. It may store:

- Before and after values.
- Actor/service identity.
- Recording timestamp.
- Reason or request ID.
- Operation source.

Auditing serves accountability and investigation. Not every audit log is event sourcing: an audit log may simply be evidence of changes, without sufficient information to reconstruct business state.

### 4.3. Historical Snapshots

A snapshot captures the state of an object at specific points in time. For example, capturing account balances at end of day or inventory levels every hour.

Advantages:

- Querying state at those checkpoints can be fast.
- No need to replay all events from the beginning.
- Well-suited for periodic reporting or reconciliation.

Limitations:

- Cannot know every exact change that happened between two snapshots.
- Snapshot frequency determines granularity and storage volume.
- If a snapshot is wrong, a source is needed to verify or regenerate it.

Snapshots do not replace an event log if the business needs every individual change.

### 4.4. History by Validity Interval

A common approach is storing each data version along with the time interval during which it is effective:

- valid_from: start time of validity.
- valid_to: end time of validity.
- The current row has valid_to as NULL or an "infinity" convention.

The half-open interval [valid_from, valid_to) ensures that a transition timestamp belongs to exactly one version: the old version ends at T, and the new version starts at T.

~~~sql
CREATE TABLE customer_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    status TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    change_reason TEXT,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
~~~

In a single-table model storing all versions, the active row has valid_to NULL under this convention. In the next example, current and history are split into two tables: customer_history only receives ended versions, while customers_current holds the active version. It is necessary to ensure that the version-transition transaction creates no gaps or overlaps.

The CHECK constraint above only guarantees each interval has positive length; it does not automatically prevent two versions of the same customer_id from overlapping. When all versions live in one table, consider an exclusion constraint on customer_id and the time range (PostgreSQL requires an appropriate operator class, typically via the btree_gist extension). When current and history are in two separate tables, both tables must be controlled within the same transaction, or storing all versions in a single table should be considered to enforce unified constraints.

### 4.5. Updating Current and History in the Same Transaction

Suppose the current table also stores the validity start time:

~~~sql
ALTER TABLE customers_current
ADD COLUMN valid_from TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp();
~~~

When changing an email, the application needs to lock the current row, write the old version to history, and then update current in the **same transaction**:

~~~sql
BEGIN;

SELECT customer_id
FROM customers_current
WHERE customer_id = $1
FOR UPDATE;

INSERT INTO customer_history (
    customer_id, full_name, email, status,
    valid_from, valid_to, recorded_at, change_reason
)
SELECT
    customer_id, full_name, email, status,
    valid_from, $2, clock_timestamp(), $3
FROM customers_current
WHERE customer_id = $1;

UPDATE customers_current
SET email = $4,
    valid_from = $2,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE customer_id = $1;

COMMIT;
~~~

The placeholders $1...$4 are PostgreSQL prepared statement/driver bind parameters; the same $2 is used as the validity boundary for both the old and new versions. The application must verify that the row exists and that the UPDATE affects exactly one row. If any step fails, ROLLBACK so that history is not written while current remains unchanged, or current is changed without saving history.

In systems with concurrent updates, locking the row and updating within a single transaction prevents two requests from reading the same old version and writing inconsistent history. Version control/optimistic locking can be added to detect requests operating on stale data.

The example above assumes effective_at is not earlier than the current valid_from. If a retroactive correction needs to be made into the middle of an existing validity interval, the affected version must be identified, the relevant interval closed or split, and the system time of the correction recorded—not merely changing valid_from on the current row.

### 4.6. Querying State at a Point in Time

If current and history are in two separate tables, the query for "the email effective at time T" can combine both sources:

~~~sql
SELECT customer_id, full_name, email, status
FROM customer_history
WHERE customer_id = $1
  AND valid_from <= $2
  AND $2 < valid_to

UNION ALL

SELECT customer_id, full_name, email, status
FROM customers_current
WHERE customer_id = $1
  AND valid_from <= $2;
~~~

The half-open interval condition ensures that a timestamp equal to valid_to of the old version belongs to the new version if the new version starts at the exact same timestamp. With current having valid_to NULL, the current branch only needs to check valid_from.

This is a simple pattern. Before using it in production business logic, define timezone handling, validity rules, backdate handling, and ensure no two versions are effective simultaneously for a customer.

### 4.7. Valid Time and Transaction Time

Two time concepts are frequently confused:

- **Valid time:** the time when an event or value is true in the business domain.
- **Transaction time / system time:** the time when the database records or knows about that value.

For example: on December 10, a staff member receives notice that a customer changed their address effective December 1. Valid time starts on December 1; recorded/transaction time starts on December 10.

If there is only one updated_at column, the system may know when it was recorded, but not when the value became effective. For legal, contractual, pricing, or retroactively corrected data, both timestamps can be critical.

### 4.8. Bitemporal Data

**Bitemporal** models store both time dimensions:

1. Valid-time interval: from when to when the value is true in the business domain.
2. System-time interval: from when to when the database believed that version was true.

For example, on December 10, the system discovers that a price effective from December 1 was entered incorrectly. A bitemporal model can preserve what the system believed prior to December 10 and record the corrected version starting December 10, while the valid time of the new price starts from December 1.

An illustrative schema:

~~~sql
CREATE TABLE product_price_bitemporal (
    row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    system_from TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    system_to TIMESTAMPTZ,
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (system_to IS NULL OR system_to > system_from)
);
~~~

The two intervals allow asking:

- "What was the business-effective price on date X?"
- "On date Y, what price did the system record as correct for date X?"

A bitemporal model is useful when both business truth and the history of system knowledge must be explained. It is more complex because each retroactive correction may require closing old system-time intervals and creating one or more new versions. Do not add two time dimensions if the business does not need those queries.

The two CHECK constraints in the example only validate each individual interval; they do not automatically prevent versions of the same product_id from overlapping in valid time or system time. Update logic must close old intervals and open new intervals atomically, and appropriate non-overlap constraints/checks are required. A single recorded_at column in the earlier history table only records when the event was logged and does not constitute a bitemporal model.

### 4.9. History Is Not Always Event Sourcing

Distinguish three designs:

| Design | What is stored? | Can state be reconstructed? |
|---|---|---|
| Audit log | Evidence of who changed what | Possibly not; depends on level of detail and rules |
| Event log | Business events that occurred | Yes, if events are complete, properly ordered, and reducer/versioning logic is managed |
| Snapshot/history row | State versions or point-in-time captures | Can query state over time directly; does not necessarily contain all intermediate events |

**Event sourcing** uses an event stream as the source of truth to reconstruct state; current state is a projection/snapshot for fast querying. Merely writing an extra audit row after every UPDATE does not automatically make an application an event-sourced system.

## 5. Historical Data in Data Warehouses: Slowly Changing Dimensions

### 5.1. What Problem Does SCD Solve?

In a data warehouse, a dimension describes attributes of an entity such as a customer, product, or store. When an attribute changes, reports may need to:

- Keep only the latest value.
- Retain history so past reports reflect the attribute in effect at that time.

These strategies are commonly called **Slowly Changing Dimensions (SCD)**.

### 5.2. SCD Type 1 – Overwrite

Type 1 updates the old value with the new value:

~~~sql
UPDATE dim_customer
SET city = 'Da Nang'
WHERE customer_id = 42;
~~~

Advantages:

- Simple design.
- Does not increase row count due to change history.
- Reports always use the latest attribute.

Limitations:

- Does not preserve the previous city.
- Historical reports may change when the dimension is updated.

Type 1 is suitable for fixing typos or attributes that do not require historical analysis, depending on data policy.

### 5.3. SCD Type 2 – Add a New Version

Type 2 stores each dimension version as a row, usually with a surrogate key, natural/business key, and validity interval:

~~~sql
CREATE TABLE dim_customer (
    customer_sk BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    city TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    is_current BOOLEAN NOT NULL,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
~~~

When a customer moves to a new city, ETL closes the old version and inserts the new version:

~~~sql
BEGIN;

UPDATE dim_customer
SET valid_to = DATE '2026-12-01',
    is_current = FALSE
WHERE customer_id = 42
  AND is_current = TRUE;

INSERT INTO dim_customer
    (customer_id, city, valid_from, valid_to, is_current)
VALUES
    (42, 'Da Nang', DATE '2026-12-01', NULL, TRUE);

COMMIT;
~~~

In practice, it is necessary to ensure each business key has only one current version, handle late-arriving changes, and prevent two ETL jobs from closing/opening versions concurrently. A unique partial index can be used for the current version:

~~~sql
CREATE UNIQUE INDEX uq_dim_customer_current
ON dim_customer (customer_id)
WHERE is_current;
~~~

ETL must verify that the UPDATE closed exactly one version before INSERTing the new version; if no current row is found or an anomalous state is detected, the batch must stop and handle it rather than silently creating another version. Type 2 enables historical revenue reporting by the city effective at the time of the transaction. When a fact table references a dimension, ETL must look up the right dimension version by effective date rather than always picking the current version.

### 5.4. SCD Type 3 and Variants

Type 3 keeps a limited number of previous values in separate columns, such as current_city and previous_city. This approach retains only a fixed amount of history and is unsuitable when many changes are needed.

Beyond Type 1/2/3, data warehouse systems can combine handling styles per attribute: some columns overwrite, while others create versions. Choose based on analytical questions and business policy rather than applying a single type to every dimension.

## 6. Derived Data and Storage Forms

### 6.1. View – Computed at Query Time

A view stores a query definition; when the view is read, the DBMS executes the logic over the source tables according to the database's semantics:

~~~sql
CREATE VIEW customer_order_totals AS
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_spent
FROM app.orders
WHERE status IN ('PAID', 'SHIPPED', 'COMPLETED')
GROUP BY customer_id;
~~~

Advantages:

- No need to maintain a separate summary copy.
- Results reflect source data at query time according to transaction snapshot semantics.
- Logic is centralized in the database and reusable.

Limitations:

- Querying the view can incur computation cost on every execution.
- Complex joins/aggregations can become slow as data grows.
- A regular view does not store results and is not a fixed snapshot.

### 6.2. Materialized View – Storing Computed Results

A materialized view stores the query results as of refresh time:

~~~sql
CREATE MATERIALIZED VIEW customer_order_totals_mv AS
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_spent
FROM app.orders
WHERE status IN ('PAID', 'SHIPPED', 'COMPLETED')
GROUP BY customer_id;
~~~

Querying a materialized view is often faster when source computations are expensive, but results can be older than the source tables because they are updated only on refresh:

~~~sql
REFRESH MATERIALIZED VIEW customer_order_totals_mv;
~~~

PostgreSQL supports:

~~~sql
CREATE UNIQUE INDEX uq_customer_order_totals_mv
ON customer_order_totals_mv (customer_id);

REFRESH MATERIALIZED VIEW CONCURRENTLY customer_order_totals_mv;
~~~

Refresh CONCURRENTLY requires the materialized view to already be populated and have a suitable unique index covering all rows, using real columns and not a partial or expression index. It allows reading the view during refresh, though it has its own requirements and overhead; it is not an automatic incremental refresh mechanism.

### 6.3. Summary Table

A summary table is a table typically updated by an application or ETL job to store aggregated results:

~~~sql
CREATE TABLE daily_sales_summary (
    sales_date DATE NOT NULL,
    store_id BIGINT NOT NULL,
    order_count BIGINT NOT NULL,
    gross_amount NUMERIC(14, 2) NOT NULL,
    calculated_at TIMESTAMPTZ NOT NULL,
    source_watermark TIMESTAMPTZ,
    source_position TEXT,
    PRIMARY KEY (sales_date, store_id)
);
~~~

Summary tables allow control over incremental updates, refresh schedules, and freshness metadata. However, the application must ensure figures are not double-counted when jobs re-run or handle late-arriving events.

### 6.4. Cache

A cache stores a copy of data to reduce latency or load on the source:

- In-process cache inside the application.
- Distributed cache such as Redis.
- CDN or API-layer cache.
- Query result cache.

Caches are usually not the source of truth. Expiration policies, invalidation, key versioning, and stale-data handling are required. A cache can return stale data even after the database has committed a new change.

### 6.5. Projections and Read Models

A projection is a data representation built from one or more source events/tables to support a specific read pattern. For example, an order management screen might need:

- Current order details.
- Customer name.
- Total amount.
- Payment status.
- Latest shipping status.

A read model can combine this information into an easily queryable table or collection. If updated asynchronously, the projection lags behind the source. If updated synchronously in the same transaction, write costs may increase and create coupling between components.

## 7. Freshness, Consistency, and Data Lag

### 7.1. What Is Freshness?

**Freshness** describes how up-to-date derived data is compared to source data. It should explicitly specify:

- The timestamp of the latest source data processed.
- The timestamp when the computation/refresh completed.
- The maximum acceptable lag.
- Whether the source scope has been fully or only partially processed.

A calculated_at column alone only tells when the computation ran; it does not prove all sources were updated up to that point. source_watermark helps describe the source point already processed.

### 7.2. Freshness Does Not Mean Consistency

A derived table can be updated nearly in real time and still be wrong if it processes duplicate, missing, or out-of-order events. Conversely, an end-of-day report may be several hours old yet remain consistent with a finalized snapshot.

| Concept | Question |
|---|---|
| Freshness | How recent is the data? |
| Consistency | Do the values obey rules and reflect the same source state? |
| Completeness | Have all records/events in scope been processed? |
| Accuracy | Are the formulas and transformations correct? |
| Lineage | Can the source and calculation method be traced? |

### 7.3. Choosing Latency by Use Case

For example:

- Checking balance to authorize a payment requires the source of truth and a consistent transaction.
- An operational dashboard may tolerate a few seconds or minutes of lag if it displays the last-updated timestamp.
- A daily summary report may only need to finish after ETL closes the period.
- A product page cache may tolerate short-lived stale data if price and inventory are re-verified at checkout.

Do not use eventual-consistent derived data as the basis for financial decisions or access control if the business requires the latest source state.

### 7.4. Recording Watermarks and Processing State

A simple metadata table:

~~~sql
CREATE TABLE derivation_runs (
    derivation_name TEXT NOT NULL,
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    source_watermark TIMESTAMPTZ,
    status TEXT NOT NULL,
    rows_processed BIGINT,
    error_message TEXT
);
~~~

In the summary example, source_watermark stores a timestamp checkpoint; source_position can store an offset, sequence, or batch ID from another source. The representation must preserve the semantics and ordering of the source rather than comparing strings arbitrarily. A watermark must reflect a contiguous point of processed source data; simply taking MAX(event_time) can skip late-arriving events with older event_time values.

## 8. Strategies for Updating Derived Data

### 8.1. Full Recompute

Read the entire source dataset and regenerate the result:

~~~sql
REFRESH MATERIALIZED VIEW customer_order_totals_mv;
~~~

Suitable when:

- Source data size is moderate.
- Computation is not overly expensive.
- Simple, easily verifiable logic is desired.
- Refresh duration is acceptable.

The drawback is that cost grows with data scale and can impose heavy read load.

### 8.2. Incremental Update

Process only the data changed since the previous watermark:

- New events increment order_count and total_spent.
- Cancelled orders decrease totals.
- Order modifications may require subtracting the old value and adding the new value.
- Late-arriving events may require recomputing an earlier time window.

Incremental updates save recomputation work but are more complex: duplicate events, ordering, updates/deletes, late-arriving data, and retries must all be handled.

### 8.3. Idempotency During Reprocessing

A job may re-run after a timeout or crash. If every run adds to total revenue, the same event could be counted twice.

One approach is storing processed event IDs:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_source TEXT NOT NULL,
    event_id BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (consumer_name, event_source, event_id)
);
~~~

The consumer records the event and updates the projection in the same transaction. If inserting the event ID conflicts, the consumer knows the event has already been processed and does not apply it again. Processing details must ensure the duplicate check and projection update share the same atomic boundary.

Example of claiming an event inside a transaction:

~~~sql
BEGIN;

INSERT INTO processed_events (consumer_name, event_source, event_id)
VALUES ($1, $2, $3)
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

The application applies the delta to the projection only if INSERT returns a row; if no row is returned, the event has already been processed. Claiming the event and updating the projection must be in the same transaction; if updating the projection fails, roll back the marker as well so a retry can reprocess it.

### 8.4. Outbox Pattern and Asynchronous Updates

When a business service writes source data and needs to emit events for other systems to update projections:

1. Update business data.
2. Write an outbox event in the same database transaction.
3. Commit.
4. A worker reads the outbox and publishes the event to a message broker.
5. Consumers update derived data with idempotency handling.

The outbox avoids the situation where the database commit succeeds but the application crashes before sending the message. Workers may re-send messages; consumers must still be idempotent.

### 8.5. Rebuilding Projections

If a projection becomes wrong or computation logic changes:

- Identify the source of truth and the data point to rebuild from.
- Create the new projection under a new version/schema.
- Run a backfill from source events/snapshots.
- Compare row counts, checksums, and business metrics.
- Switch reads to the new projection after verification.
- Keep rollback capability and record the logic version.

Do not manually edit a projection without a reproducible source; the next rebuild may overwrite that fix.

## 9. Choosing a Model Based on Business Requirements

### 9.1. Decision Matrix

| Need | Suitable Model | Notes |
|---|---|---|
| Fast display of latest state | Current table | Use locking, constraints, and concurrency control. |
| Know who edited and when | Audit log | Record actor, timestamp, before/after, and needed request context. |
| Reconstruct state from events | Event sourcing | Events must be complete, immutable by rule, and versioned. |
| View state at a point in time | Valid-time history | Ensure intervals do not overlap. |
| View what the system knew at a past point | Bitemporal | Store both valid time and system time. |
| Historical dimension attribute reporting | SCD Type 2 | Facts must join to the right dimension version. |
| Infrequently changing aggregate queries | Materialized view | Maintain refresh schedule and track freshness. |
| Fast reads for a specific screen | Projection/read model | Track lineage, version, and lag. |
| Reduce load of repeated queries | Cache | Have TTL/invalidation and accept business-tolerated staleness. |

### 9.2. Not All Data Needs Every Version Retained

Storing every change increases storage, indexing, backup, query costs, and sensitive data protection obligations. Determine:

- Which attributes need history?
- How long must it be retained?
- Is event-level detail or periodic snapshots needed?
- Is proof of who made the change required?
- Are there legal, contractual, or audit requirements?
- Is there personal data requiring correction/deletion per policy?

Retain only what has a clear purpose and an approved retention period.

### 9.3. Do Not Unintentionally Use Derived Data as Source of Truth

A summary table may become important because the application reads it frequently. That does not automatically make the summary table the source of truth. Define:

- Which source is authorized to write?
- Where can it be rebuilt from?
- If the source and projection diverge, which one wins?
- Who owns the computation logic?
- How are results verified after a rebuild?

## 10. Retention, Archiving, and Deletion

### 10.1. Retention Policy

A retention policy specifies what data is kept, for how long, why, and how it is handled after expiration:

- Current operational data may need to be kept while the business relationship remains active.
- Audit/event logs may have retention periods per audit requirements.
- Reporting snapshots may be retained per reporting period.
- Caches usually have short TTLs.
- Derived data can be deleted and rebuilt from sources.

Retention periods must be based on purpose, applicable regulations, contracts, and recovery needs. Do not default to "keep longer is always better."

### 10.2. Archiving and Partitioning

Large historical datasets can be partitioned by time to:

- Bound query scan ranges.
- Manage retention by partition.
- Separate hot data from older data.
- Archive or detach partitions systematically.

Partitioning does not automatically make queries faster if query predicates do not allow partition pruning. Design compatible partition keys, indexes, and queries.

### 10.3. Deleting Source Data and Derived Data

When a customer requests data deletion, inspect the entire lineage:

- Current table.
- History/audit per policy and retention requirements.
- Event log.
- Materialized views and summary tables.
- Caches, search indexes, exports, and data warehouses.
- Backups and recovery copies.

You cannot delete a row from the current table and assume the data has vanished from every copy. A process is needed to propagate deletion requests, handle backups per policy, record outcomes, and balance against legal retention obligations.

### 10.4. Deletion, Anonymization, and Preserving Evidence

Depending on purpose and regulations, a system may:

- Delete data from operational serving systems.
- Anonymize or pseudonymize identifying attributes in analytical data.
- Retain a minimal set of records per retention obligations.
- Restrict access and mark data as no longer in use.

Anonymization must assess re-identification risk from combined datasets. Hashing an email or phone number does not automatically make data anonymous if identities can still be matched or inferred.

## 11. End-to-End Design Example: Customer and Revenue Management

### 11.1. Identify Questions Before Creating Tables

A system needs to:

1. Display the latest customer email and status.
2. Answer which email was effective on a past date.
3. Know who changed the email and why.
4. Display total orders and total paid amount per customer.
5. Provide a dashboard that may lag a few minutes but must indicate up to what point data is updated.

These requirements should not be forced into a single table. A design can use:

| Requirement | Representation |
|---|---|
| Current profile | customers_current |
| Email versions by validity | customer_history |
| Actor and reason | audit/event metadata |
| Order count and total spend | view or summary/projection |
| Processed source timestamp | derivation_runs/source_watermark |

### 11.2. Profile Update Flow

When an email changes:

1. Authenticate the actor's permissions.
2. Begin a transaction.
3. Lock the current customer row.
4. Write the old version to history.
5. Update current and version.
6. Write an audit event/outbox entry if the system needs to emit an event.
7. Commit.

The steps changing current and history must be atomic. If sending a message to another system, write to the outbox inside the transaction and send after commit; do not hold the transaction open while calling a broker or HTTP endpoint.

### 11.3. Summary Update Flow

When an order is paid:

1. The order/payment service updates the source of truth and writes an event/outbox entry.
2. A worker reads the event and checks whether the event ID has already been processed.
3. The worker updates the projection/summary inside a transaction.
4. The worker persists the watermark or processing state.
5. The dashboard displays the summary along with the processed source timestamp.

If an event arrives twice, the consumer must not double-count revenue. If an event arrives late or an order is adjusted, the aggregation logic must know how to reverse the old value, add the new value, or rebuild the affected time window.

### 11.4. Reconciliation Checks

Periodically compare the projection against a direct calculation from the source within a manageable scope:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_spent
FROM app.orders
WHERE status IN ('PAID', 'SHIPPED', 'COMPLETED')
GROUP BY customer_id;
~~~

Compare the results against the summary/projection at the same snapshot or watermark. If source data changes during reconciliation, results can differ even though the projection was right at an earlier watermark; define the comparison scope and checkpoint clearly.

## 12. Data Lifecycle Design Checklist

Before implementation, answer:

1. Which current data is the source of truth for each attribute?
2. Do we need to know previous values or only the latest value?
3. Does history need events, audits, snapshots, or validity-interval versions?
4. Do we need to distinguish valid time from transaction/system time?
5. Who is allowed to update current and who is allowed to write history?
6. Are current and history updated in the same transaction?
7. Are there constraints preventing overlapping validity intervals or multiple current versions?
8. Is derived data computed via view, materialized view, summary table, cache, or projection?
9. What is the maximum acceptable latency?
10. Does derived data track watermarks, lineage, and logic versions?
11. Are jobs idempotent on retries or duplicate events?
12. Is there a way to rebuild and reconcile from the source of truth?
13. Which data is archived, partitioned, deleted, or anonymized after retention?
14. When deleting data, which copies and downstream systems must be handled?
15. Who owns and is responsible for operating each dataset?

## 13. Common Design Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Storing only current and later needing historical queries | Cannot recover overwritten values. | Identify attributes needing history and store appropriate events/versions. |
| Calling an audit log event sourcing | Insufficient data to reconstruct state. | Define clear event contracts and reducers if using event sourcing. |
| Mixing valid time with updated_at | Cannot separate business date from system recording date. | Store valid time and recorded/system time separately when needed. |
| Updating current and history in two transactions | New current may appear with missing history or vice versa. | Write both in the same transaction. |
| Not handling backdated changes | Validity intervals overlap or past queries are wrong. | Establish retroactive correction rules and update affected versions. |
| Not restricting to one current version | A business key has multiple current rows. | Use suitable constraints/indexes and controlled transactions. |
| Treating a materialized view as always fresh | Dashboards may show stale numbers. | Display refreshed_at/watermark and set freshness SLAs. |
| Incrementing projection on every event received | Event retries double totals. | Use event IDs, idempotency, and atomic transactions. |
| Updating summaries with non-reversible logic | Modified/cancelled transactions corrupt figures. | Store deltas, apply compensating updates, or rebuild affected intervals. |
| Not managing lineage | Unknown which source or formula produced a report. | Record source metadata, logic versions, and pipeline info. |
| Deleting current while forgetting copies | Data still remains in caches, events, warehouses, or backups. | Follow deletion workflows across lineage and retention policies. |
| Retaining all history indefinitely | Increases storage costs and sensitive data exposure risk. | Define clear retention based on purpose and obligations. |

## 14. Self-Check Exercises

### Question 1. Data Classification

A customers table has only one row per customer and is UPDATEd when the email changes. What kind of data is this?

**Answer:** current data. Unless old versions are saved elsewhere, previous emails will be lost from the query model.

### Question 2. Event Log vs. Snapshot

A system takes an inventory snapshot every night. Can it tell the exact details of every stock receipt and issue during the day?

**Answer:** no. Snapshots only record state at capture time; an event/transaction log is required to know every individual movement.

### Question 3. Valid Time vs. Recorded Time

On December 10 the system records a new address, while the customer states the address took effect on December 1. Which two timestamps should be stored?

**Answer:** valid_from is December 1; recorded/system time is December 10. The two timestamps answer two different questions.

### Question 4. Validity Interval

Why use a half-open interval [valid_from, valid_to) for consecutive versions?

**Answer:** at the transition timestamp T, the old version is no longer valid at T and the new version begins at T, avoiding two versions matching at the boundary.

### Question 5. Updating Current and History

Why must writing the old version and updating the current table happen in the same transaction?

**Answer:** to ensure atomicity. If one step fails, both roll back so current and history never conflict.

### Question 6. Bitemporal

When is valid time alone insufficient?

**Answer:** when you need to know what the system had recorded at a past point in time, especially when data is corrected retroactively. That requires a separate system/transaction-time interval.

### Question 7. SCD Type 1 and Type 2

A dimension needs to report revenue by the city where the customer lived at the time of purchase. Which type should be considered?

**Answer:** SCD Type 2 to retain city versions by validity interval and link facts to the matching dimension version.

### Question 8. View vs. Materialized View

What is the main difference between a regular view and a materialized view?

**Answer:** a view stores a query definition and computes at read time; a materialized view stores the results from the last refresh and can therefore be stale.

### Question 9. Freshness

A materialized view just refreshed at 10:00. Can we conclude that source data has been fully processed up to 10:00?

**Answer:** no. Refresh time is not necessarily the source watermark. Metadata indicating the processed source boundary and completeness scope is required.

### Question 10. Idempotency

A payment event is delivered twice. The projection adds revenue on every receipt. What is the issue and how do you fix it?

**Answer:** the projection double-counts. Store processed event IDs with a unique key and update both the processed marker and the projection in one transaction.

### Question 11. Rebuild

Revenue aggregation logic had a bug and needs fixing. Why shouldn't you just manually UPDATE the summary table?

**Answer:** manual edits lack a reproducible source; the next ETL run may overwrite them. Fix the logic, rebuild from the source of truth, and reconcile.

### Question 12. Retention and Deletion

A customer is deleted from the current table. What other places need checking?

**Answer:** history/audit, event logs, materialized views, summaries, caches, search indexes, exports, warehouses, and backups according to the retention policy.

## 15. Key Takeaways

1. **Current data** answers the latest state; **historical data** stores past versions or events; **derived data** is computed from source data.
2. Identify the source of truth and owner for each attribute. Read replicas, caches, and reports do not automatically become sources of truth.
3. Choose the right form of history: audit log, event log, snapshot, or validity-interval versions. They do not replace one another.
4. Valid time describes business time; transaction/system time describes when the system recorded it. Bitemporal stores both when retroactive queries are needed.
5. Write current and history in the same transaction; handle concurrent updates, validity intervals, and late-arriving changes.
6. SCD Type 1 overwrites; SCD Type 2 creates versions for historical dimension analysis.
7. Views compute at query time; materialized views and summaries store results, so they require refreshes, watermarks, and freshness control.
8. Asynchronous projections need idempotency, duplicate/late-event handling, lineage, and rebuild capability.
9. Retention, archiving, and deletion must cover derived copies, caches, warehouses, and backups per policy.
10. Every dataset needs a clear purpose, source, owner, retention period, and reconciliation process.

## 16. Official References

1. [PostgreSQL – CREATE VIEW](https://www.postgresql.org/docs/current/sql-createview.html): view definitions.
2. [PostgreSQL – CREATE MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-creatematerializedview.html): storing query results as a materialized view.
3. [PostgreSQL – REFRESH MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-refreshmaterializedview.html): regular and concurrent refresh, unique index requirements.
4. [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): snapshot and isolation semantics.
5. [PostgreSQL – Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): primary key, unique, check, and data constraints.
6. [PostgreSQL – Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html): partitioning and managing large data by range.

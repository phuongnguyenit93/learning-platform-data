# Confusing Historical Snapshots with Redundant Data to Be Deleted

A customer orders a laptop in March for 25 million VND and requests delivery to Address A. By June, the product is renamed, its list price rises to 27 million VND, and the customer moves to Address B. When reviewing the March order, the system must answer: which product did the customer buy, at what price, and where did they request delivery at the time the order was placed?

If the order stores only `product_id` and `customer_id` and always fetches the current name, price, and address from catalog tables, March history could be rewritten according to June's state. Certain fields must be stored as a **historical snapshot** to preserve the event as it actually occurred.

However, if every table copies all customer and product details without purpose, the system accumulates copies that are hard to synchronize, hard to correct, waste storage, and may retain personal data longer than necessary. At that point, repeated data becomes **unintended redundancy**.

The mistake lies in treating all data that appears multiple times as identical. One copy may be evidence of a transaction; another copy may simply be a cache or a replica of current state. The decision to keep or remove must be grounded in meaning, timing, ownership, and how the data is used.

This lesson belongs to the **Common Design Mistakes** chapter of the `DATABASE_FUNDAMENTALS` module. We will distinguish historical snapshots from redundant data, design snapshots for orders and delivery addresses, understand audit/history logs, event logs, temporal data, and slowly changing dimensions, and establish rules for synchronization, retention, querying, and safe deletion.

## 1. Learning Objectives

After this lesson, you can:

- Explain why the same value appearing in multiple tables is not automatically redundant.
- Distinguish historical snapshots, current canonical data, synchronized copies, caches, and derived data.
- Identify which information must stay fixed to an occurred event and which must always come from the current source.
- Design snapshots for orders, invoices, shipments, contracts, and other transactions.
- Distinguish business effective time from system recording time.
- Use audit logs, event history, temporal tables, or Slowly Changing Dimensions when appropriate.
- Recognize update anomalies, inconsistencies, and sync costs caused by unintended duplication.
- Design source keys, versions, timestamps, and lineage to trace snapshots.
- Determine when data can be reconstructed from sources versus when an immutable snapshot must be retained.
- Establish retention, privacy, and deletion workflows for historical snapshots.
- Write queries and tests to ensure history is not inadvertently altered.

## 2. Where Do Historical Snapshots and Redundant Data Differ?

### 2.1. Historical Snapshots Answer a Question About the Past

A snapshot is a set of values captured at a point in time or event to preserve state meaningful within that context.

Examples:

- Product name and unit price accepted by the customer at order placement.
- Shipping address confirmed by the customer for a specific order.
- Tax rate, discount, and terms applied when issuing an invoice.
- Legal name and address of signing parties at contract execution time.
- Exchange rate used to convert a transaction.
- Configuration or policy text applied when a decision was made.

If the current source changes, the snapshot must still reflect the past event according to established business and legal rules.

### 2.2. Redundant Data Repeats Current State Without Clear Reason

A copy typically becomes redundant when:

- No business question requires it.
- It can be fetched from an authoritative source at acceptable cost.
- There are no rules specifying who updates it or when synchronization happens.
- Values are copied without recording source timestamp/version.
- Copies are edited independently and gradually diverge.
- Nobody knows which copy is correct when conflicts occur.

For example, `customers`, `orders`, `support_tickets`, and `marketing_contacts` all store `current_phone` and allow independent edits in each place. If all represent the customer's current phone number, multiple unsynchronized copies produce conflicting versions.

### 2.3. The Same Value Can Need Multi-Place Storage and Still Avoid Duplication

An order can store `customer_id` to reference the current profile while also storing `shipping_address_snapshot` to record where that order was confirmed to ship. The two values are related yet answer different questions:

- What address does the customer's current profile have?
- Which address was this specific order confirmed to ship to?

Do not delete the snapshot simply because an address also exists in the customers table.

### 2.4. Quick Comparison Table

| Data Type | Meaning | Can Change When Current Source Changes? | Example |
|---|---|---|---|
| Master / current state | Current canonical state of an entity | Yes | Customer's current name and phone |
| Historical snapshot | Value at event time | Must not be rewritten just because source changed | Confirmed shipping address |
| Audit / history | Records changes and actors | Appends new records; old history is protected | Who changed order status and when |
| Event log | Occurred events in order | Usually append-only; mistakes fixed via new events | `PaymentAuthorized` |
| Cache | Temporary copy for speed | Can expire / be rebuilt | Product detail cache |
| Materialized view | Derived result stored for querying | Can be refreshed / rebuilt | Daily total revenue |
| Replica / read model | Copy serving reads or integration | Synced per defined mechanism | Read replica, search index |

Never decide based solely on how many times a value appears. Identify the role and contract of each copy.

## 3. Order Example: Which Data Needs Snapshotting?

Suppose the system has product and customer tables:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    current_name VARCHAR(200) NOT NULL,
    current_price DECIMAL(14, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    is_active BOOLEAN NOT NULL
);

CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    current_name VARCHAR(200) NOT NULL,
    current_email VARCHAR(320),
    current_phone VARCHAR(40)
);
```

These tables represent current information. When creating an order, if only reference keys are stored:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

once product name or price changes, historical queries joining `products` will display the new price. That can falsify invoices or historical revenue reports.

A better model stores the agreed transaction values:

```sql
CREATE TABLE order_items (
    order_item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT REFERENCES products(product_id),
    product_name_snapshot VARCHAR(200) NOT NULL,
    sku_snapshot VARCHAR(80),
    unit_price_snapshot DECIMAL(14, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    discount_snapshot DECIMAL(14, 2) NOT NULL DEFAULT 0,
    tax_rate_snapshot DECIMAL(8, 5),
    line_total_snapshot DECIMAL(14, 2) NOT NULL
);
```

Here:

- `product_id` keeps the link to the current product while it still exists.
- `product_name_snapshot` and `sku_snapshot` preserve description at sale time.
- `unit_price_snapshot`, `discount_snapshot`, `tax_rate_snapshot`, and `line_total_snapshot` preserve the applied transaction terms.
- `currency_code` specifies the monetary unit, preventing a number from being interpreted apart from its currency.
- Snapshots do not automatically update when the product catalog changes.

Not every product field needs copying. Long marketing descriptions, current images, or stock counts may not need to be retained on every order line. Store only attributes required to explain, fulfill, or verify the transaction.

## 4. Address and Contact Information Snapshots

### 4.1. Customer Address Is Not Necessarily Order Address

A customer may have a home address, office address, billing address, and shipping address. An order may ship to an address different from the current default.

A simple model:

```sql
CREATE TABLE order_addresses (
    order_address_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    address_role VARCHAR(20) NOT NULL
        CHECK (address_role IN ('SHIPPING', 'BILLING')),
    recipient_name_snapshot VARCHAR(200) NOT NULL,
    phone_snapshot VARCHAR(40),
    address_line1_snapshot VARCHAR(250) NOT NULL,
    address_line2_snapshot VARCHAR(250),
    ward_snapshot VARCHAR(120),
    district_snapshot VARCHAR(120),
    city_snapshot VARCHAR(120) NOT NULL,
    postal_code_snapshot VARCHAR(30),
    country_code CHAR(2) NOT NULL
);
```

The snapshot records the recipient and address confirmed for that order. If the customer moves, delivery history remains intact.

### 4.2. Contact Information Can Be Sensitive

Address and phone snapshots are personal data. Needing transaction evidence does not mean retaining every field forever.

Determine:

- Which fields are genuinely required for documents, disputes, or fulfilling obligations.
- Whether region codes or truncated details suffice instead of full data.
- Who may access snapshots.
- Retention periods per applicable purpose and regulation.
- How expiration, deletion, anonymization, or access restriction works.
- How copies in logs, backups, search indexes, and data warehouses are handled.

Do not copy emails, phone numbers, and addresses into every table merely for query convenience.

### 4.3. Current Info vs. Historical Info

| Attribute | Current Profile Screen | Completed Order |
|---|---|---|
| Current display name | Read from customer master | May need transaction-time name if documents require it |
| Current login email | Read from customer master | Usually no snapshot needed unless relevant to transaction |
| Shipping address | Use current choices when placing new order | Keep confirmed address for past order |
| Recipient phone number | Use current number for general contact | Keep number supplied for that delivery if proof is needed |
| Account status | Read current status | Do not copy into order without a specific historical requirement |

Snapshots should be designed around business context, not by copying the entire customer record.

## 5. Snapshot Design Rules

### 5.1. Snapshot Only Attributes with Historical Meaning

Ask for each attribute:

1. Can this value change after the event occurs?
2. If it changes, do we need the old value to explain the event?
3. Is there a document or confirmation source defining the value at that time?
4. Can it be reconstructed accurately from other historical data?
5. Is retaining it backed by a valid purpose and retention period?

If the answer to question 2 is no, a snapshot may be unnecessary.

### 5.2. Snapshots Should Tie to Events and Timestamps

A snapshot should link to the order/transaction/event ID, business effective time, system recording time, source version or source ID if applicable, units/currency/time zone/rounding rules, snapshot creator, and applied rule version.

Storing only `price = 25000000` without currency, timestamp, and context makes the value hard to interpret later.

### 5.3. Snapshots Are Immutable by Rule, Not Uneditable Under All Circumstances

Normally, once an order is confirmed, snapshot fields must not automatically update along with master data. However, controlled correction workflows may exist, such as fixing an address typo before dispatch or issuing an adjustment document.

When corrections are needed:

- Record the reason and the actor/process performing it.
- Keep before/after versions or an audit record.
- Distinguish error correction from a new business change.
- Never silently overwrite issued document data.
- Use adjustment documents or new events when required by business regulations.

### 5.4. Do Not Snapshot Reliably Reconstructible Values Unless Retention Is Needed

Some aggregates can be recomputed from order items, taxes, and fees. However, if calculation rules can change or the customer agreed to the final figure, consider storing both the finalized total and its component inputs for explanation.

The decision depends on documentary purpose, reproducibility requirements, and future reconstructibility.

## 6. Redundant Data and Anomalies

### 6.1. Update Anomaly

If `current_phone` is copied across 5 tables, changing a phone number requires updating all 5 places. Missing one place leaves the system with two phone numbers both treated as current.

### 6.2. Insertion Anomaly

It may become impossible to create customer details if the design forces creating an order first, or forces inserting product copies across multiple tables before any transaction exists.

### 6.3. Deletion Anomaly

Deleting an order line might accidentally erase the only remaining product information in the system if both kinds of data are mixed in the same structure.

### 6.4. Snapshots Are Not Automatically Anomalies

An order item repeating product name and price from the catalog can be a necessary snapshot. It is not a normalization error when its meaning is "the price and name agreed upon in this transaction".

Conversely, if a reporting table stores `customer_current_phone` as a current-state copy with no version or synchronization, that is likely uncontrolled duplication.

### 6.5. Comparison Table

| Phenomenon | Signs | Risk | Handling |
|---|---|---|---|
| Intentional snapshot | Tied to order/event and timestamp | Can store excessive data if scope is too broad | Keep needed fields, set retention |
| Current-state copy | Same current attribute in multiple places | Update anomalies, drift | Pick source of truth, sync or remove copy |
| Cache | Has TTL/invalidation policy | Stale reads | Rebuildable and expirable |
| Materialized view | Derived from source | Stale results before refresh | Schedule/trigger refresh and reconcile |
| Audit history | Appends changes and actors | Storage growth, complex permissions | Partition/retention, access control |
| Replica | Replicated per protocol | Lag / failover risk | Monitor replication and consistency contract |

## 7. Normalization and Denormalization: Use for the Right Purpose

### 7.1. Normalization Reduces Duplication of Canonical State

In a relational model, current customer info usually lives in one `customer` table; current products in `product`; orders reference them via foreign keys.

This reduces updating the same attribute in multiple places and lets constraints protect relationships.

### 7.2. Denormalization Can Be Intentional

Data may be copied to cut join counts for read workloads, store business-time snapshots, serve search/read models, pre-aggregate dashboard metrics, or keep event data inside the owning service.

Yet every copy needs a justification and an update contract.

### 7.3. Do Not Use Normalization to Erase History

Normalization does not mean storing only the latest value. When history is needed, use history tables, version tables, event logs, or dedicated snapshots. Separating history into dedicated tables still preserves a normalized data model.

### 7.4. Do Not Use Snapshots to Overwrite Master Data

If an order's address snapshot is used to update the customer's current profile, the system can accidentally revert a current address back to an old shipping address. A snapshot is evidence of an event, not a default source for updating master data.

## 8. Two Kinds of Time: Valid Time and Transaction Time

In historical data, distinguish two questions:

- **Valid time:** from when to when was the information effective in the business world?
- **Transaction time:** from when to when did the database know/record that information?

For example, a customer moves effective June 1, yet notifies the company on June 4:

- Valid time starts June 1.
- Transaction time starts June 4.

Storing only a single `updated_at` prevents the system from answering both questions.

### 8.1. Conceptual Bitemporal History Table

```sql
CREATE TABLE customer_address_history (
    customer_id BIGINT NOT NULL,
    address_line1 VARCHAR(250) NOT NULL,
    city VARCHAR(120) NOT NULL,
    valid_from TIMESTAMP NOT NULL,
    valid_to TIMESTAMP,
    recorded_from TIMESTAMP NOT NULL,
    recorded_to TIMESTAMP,
    PRIMARY KEY (customer_id, valid_from, recorded_from)
);
```

This is an illustrative model; constraints or transaction logic are needed to prevent unintended overlapping intervals and handle late-arriving data.

### 8.2. Correcting Late-Arriving Information

If the customer reports on June 4 that the address changed on June 1, the system may need to record both effective time and ingestion time. Avoid editing history in a way that erases the trace that the system only learned the fact on June 4.

### 8.3. Point-in-Time Queries

A report may ask:

- What was the effective address on June 2?
- Which address did the system know about on June 2?
- After receiving late information on June 4, how was the historical report restated?

This is why temporal data modeling is valuable in finance, insurance, HR, and contract management.

## 9. Audit Logs, Event History, and Temporal Tables

### 9.1. Audit Logs

Audit logs record who did what, when, to which object, and with what outcome. They may require actor ID, action, entity key, timestamp, request/correlation ID, and before/after values per policy.

Audits do not have to be full snapshots of entire tables. Logging every column can bloat storage and unnecessarily replicate PII.

### 9.2. Event History

Event history stores business-meaningful events, such as:

- `OrderPlaced`.
- `PriceConfirmed`.
- `PaymentAuthorized`.
- `ShipmentDispatched`.
- `AddressCorrectionApproved`.

Events describe what happened rather than merely storing current values. Consumers can build projections/read models from event streams.

Event logs need schema versions, event IDs, aggregate IDs, event times, recorded times, and rules for handling duplicate or out-of-order events.

### 9.3. Temporal Tables

Some DBMSs offer system-versioned temporal tables to retain row versions by transaction time. Capabilities and syntax vary by engine. Temporal tables allow querying states recorded by the database earlier, though they do not automatically know business valid time unless the application stores it separately.

### 9.4. Slowly Changing Dimensions (SCD)

In data warehouses, SCD Type 1 overwrites old values when history is unneeded. SCD Type 2 inserts a new version, tracks effective intervals, and flags the current record. Some models use Type 3 to hold selected prior values in separate columns.

Pick the type based on analytical questions. If reporting revenue by customer segment as of purchase time, SCD Type 2 or snapshot dimension keys may be required. If only the current name is needed, Type 1 may suffice.

## 10. Snapshots and Event Sourcing Are Not the Same

### 10.1. Transaction Snapshots

A snapshot preserves a set of attributes at a specific event, such as an order line item. It is typically stored alongside the aggregate or document.

### 10.2. Event Sourcing

Event sourcing stores a sequence of events as the source of truth for aggregate state. Current state is derived by applying events in valid order.

Example:

1. `AccountOpened`.
2. `MoneyDeposited`.
3. `MoneyWithdrawn`.
4. `AccountAddressChanged`.

Event sourcing is not merely turning on audit logging. It requires designing event schemas, versioning, replay, idempotency, event ordering, projections, and error-correction strategies.

### 10.3. Snapshots in Event Sourcing

When an event stream grows long, an aggregate state snapshot at a given version can be saved to shorten replay time. This snapshot is an optimization; the event log remains the authoritative source if the architecture defines it that way.

You must record the version/sequence of the last applied event. Otherwise, recovery may skip or double-apply events.

### 10.4. When Is Event Sourcing Unnecessary?

If only a few historical fields or simple auditing are needed, history tables or audit trails are usually simpler to operate. Event sourcing increases requirements around schema evolution, replay, projections, and debugging. Do not adopt it merely out of a desire to "save everything".

## 11. Snapshots, Caches, and Materialized Views

### 11.1. Caches Are Rebuildable Copies

Caches store data for speed, usually with TTLs, invalidation, or refresh policies. If a cache is lost, the system can reload from the source of truth.

Caches are normally not historical records. Never use a cache as the sole store for confirmed transaction details.

### 11.2. Materialized Views Are Derived Results

Materialized views persist query outputs for fast reads. They may be refreshed periodically or incrementally depending on the DBMS. Results can lag behind the source.

Track which source populates the view, the last refresh timestamp, acceptable lag, failure/retry behavior on refresh, and whether it can be rebuilt from source.

### 11.3. Read Models and Search Indexes

Search indexes may hold names, addresses, or statuses for search. They are usually projections from another source and can lag. Do not treat a search index as legal history or the canonical source for transactional data.

### 11.4. Classify Before Deleting

Before deleting a copy, ask:

- Can it be rebuilt?
- Is it evidence of an occurred event?
- Do any consumers depend on it?
- Must it be retained to meet contracts or regulations?
- Does deleting it here imply deleting it from replicas/caches/backups?
- Can it be replayed from events/sources later?

If these questions are unanswered, do not delete merely because you see repeated data.

## 12. Synchronizing Copies and Preventing Drift

### 12.1. Choose the Source of Truth

Each attribute or data category must define an authoritative source. Examples:

- Customer service owns current customer profiles.
- Catalog service owns current product names and list prices.
- Order service owns order snapshots and statuses.
- Payment service owns payment status per provider contract.

Never allow multiple services to write the same attribute without arbitration rules.

### 12.2. Versions and Timestamps

Current-state copies should carry metadata to detect stale versions:

- Source entity ID.
- Source version or sequence.
- Source updated time.
- Ingested/replicated time.
- Event ID or batch ID.
- Transformation version.

Timestamps alone can be insufficient due to clock skew across systems and out-of-order event delivery. Source-issued versions/sequences are usually more reliable for ordering changes.

### 12.3. Idempotent Updates

Consumers can receive the same event multiple times. Use event IDs/unique keys and version checks to avoid double-applying or regressing state.

For instance, a projection applies only events with a version newer than the recorded version. Define how to handle events missing versions, duplicate versions with differing payloads, and late events.

### 12.4. Reconciliation

Periodic reconciliation detects drifted copies:

- Compare counts by key and scope.
- Identify missing or extra keys.
- Compare versions and suitable checksums.
- Compare current fields against the source of truth.
- Distinguish normal lag from prolonged divergence.
- Repair via replay or rebuilding projections from source.
- Log findings and track recurrences.

Never sync a historical snapshot back to current master data just because the snapshot differs from master. Both can be valid for two different points in time.

## 13. Schema Evolution and Snapshot Provenance

### 13.1. Schema Evolution

A product name may later split into brand, model, and display name. When source schemas change, older snapshots must still be interpretable under the schema version active at creation time.

You can store snapshot schema/version, source system and source record ID, mapping transformation/version, event type/version, timestamps, and units.

Never assume historical data always matches the latest schema structure.

### 13.2. Keep Raw Payloads or Only Normalized Snapshots?

Raw payloads can aid replay and auditing, yet often carry unnecessary fields, unstable formats, and sensitive data.

Keep raw payloads only with clear purpose, access controls, retention, and deletion workflows. If only proving applied fields is required, structured snapshots with provenance may suffice.

### 13.3. Sources and Transformation Rules

A snapshot built from multiple sources should carry enough lineage to explain how it was formed. For instance, a final price combines catalog price, coupons, tax, shipping fees, and rounding rules. Storing the finalized result alongside key components is far easier to explain than keeping an unexplained number alone.

## 14. Retention, Privacy, and Deleting Historical Data

### 14.1. Keeping History Does Not Mean Keeping Forever

Each type of snapshot/history requires a retention purpose, legal basis and duration, personal/sensitive data classification, authorized roles, expiration handling, coverage across copies and backups, and deletion/anonymization logging.

### 14.2. Delete or Anonymize?

If transaction totals must be kept while personal identification is no longer needed, consider anonymization or separating identifying data from documents. However, assess whether records can still be re-identified via keys, addresses, contents, or other joined tables.

Pseudonymization replaces direct identifiers with codes yet still allows re-linking via a mapping table; it must not be treated as full anonymization.

### 14.3. Deleting a Snapshot Can Affect Documents

Before deleting, verify retention obligations and impacts on invoices/documents, disputes and warranties, audits, fraud investigations, reporting and reconciliation, replicas, warehouses, caches, search indexes, event logs, and backups.

If a valid legal hold or preservation order applies, follow policy. Do not retain or delete arbitrarily beyond valid purposes and regulations.

### 14.4. Do Not Replicate PII Just for Query Convenience

If multiple tables only need a customer ID, use the ID and control access to the master table. Snapshots should store only fields genuinely needed at business event time. Copying PII multiplies the places that must be governed, deleted, audited, and secured.

## 15. Migrating from Redundant Duplication to Intentional Design

When finding the same current attribute across multiple tables:

1. List all copies and consumers.
2. Classify each copy: snapshot, cache, projection, history, or duplicate current state.
3. Identify the source of truth and owner.
4. Check whether the copy must be retained for history.
5. Measure drift and inspect current update rules.
6. Design schemas/contracts for copies that remain needed.
7. Add source IDs, versions, event times, or snapshot context as appropriate.
8. Build backfills and reconciliation to clean up legacy data.
9. Cut over consumers in phases, optionally running in parallel and comparing results.
10. Retire/drop copies only after confirming zero remaining consumers and meeting retention requirements.
11. Monitor post-migration for sync bugs or impacted queries.

Never drop a column or table solely because it looks duplicated. A column might be backing invoices, reports, or integrations not yet identified.

## 16. Testing to Protect Historical Meaning

### 16.1. Master Data Change Tests

- Create a product and an order.
- Change the product name/price.
- Read back the old order.
- Verify the snapshot retains the finalized values.
- Verify the catalog screen displays the current price.

### 16.2. Address Change Tests

- Create an order shipping to Address A.
- Customer updates master address to B.
- Read back the old order and verify the address snapshot remains A.
- Create a new order and verify the new default can be B.

### 16.3. Projection Sync Tests

- Emit event version 5 then version 4.
- Send duplicate event version 5.
- Drop ACK after consumer write.
- Re-run consumer.
- Verify the projection neither regresses version nor doubles the effect.

### 16.4. Retention and Deletion Tests

- Identify expired snapshots.
- Check legal holds and exceptions.
- Delete/anonymize within exact scope.
- Verify replicas, caches, search indexes, and warehouses per policy.
- Test backup expiry/restore replay so deleted data does not unintentionally reappear.

### 16.5. Sample Test Suite

| ID | Scenario | Expected Result |
|---|---|---|
| S01 | Catalog price changes after order placement | Old order snapshot price stays unchanged |
| S02 | Product name changes after sale | Historical document name preserves context |
| S03 | Customer changes address | Old order keeps confirmed address |
| S04 | New order created after address change | New order uses current selection per workflow |
| S05 | Master deleted/anonymized | Transaction snapshot obeys retention and policy |
| S06 | Event redelivered | Projection does not apply effect twice |
| S07 | Out-of-order event arrives | Older version does not overwrite newer state |
| S08 | Cache expires | Rebuildable from source of truth |
| S09 | Materialized view refresh lags | Freshness exposed and alerted per SLA |
| S10 | Snapshot manually edited | Audit/permissions detect and record |
| S11 | Source schema evolves | Old snapshots remain interpretable |
| S12 | Personal data erased | Copies and backups handled per policy |
| S13 | Reconciliation detects drift | Fixed from canonical source, never overwriting from snapshot |
| S14 | Migration drops duplicate column | Zero dependent consumers remain before deletion |

## 17. Query Example: Viewing Snapshot and Master Side by Side

A query can display order-time price alongside current price to assist customer support:

```sql
SELECT
    oi.order_item_id,
    oi.product_id,
    oi.product_name_snapshot,
    oi.unit_price_snapshot,
    p.current_name,
    p.current_price,
    oi.currency_code
FROM order_items AS oi
LEFT JOIN products AS p
    ON p.product_id = oi.product_id
WHERE oi.order_id = :order_id;
```

Two differing prices are not automatically a bug. One is the finalized historical price; the other is the current list price. The UI should label them clearly so users are not confused.

### 17.1. Finding Snapshots Missing Provenance

```sql
SELECT order_id, order_item_id
FROM order_items
WHERE snapshot_created_at IS NULL
   OR source_version IS NULL;
```

This query assumes the schema includes those metadata columns. In real systems, define which provenance fields are mandatory and which valid exceptions exist.

### 17.2. Finding Drifted Current-State Copies

Suppose a read model copies current phone numbers and records source versions:

```sql
SELECT
    r.customer_id,
    r.current_phone,
    c.current_phone AS source_phone,
    r.source_version,
    c.version AS source_version_now
FROM customer_read_model AS r
JOIN customers AS c
    ON c.customer_id = r.customer_id
WHERE r.source_version < c.version;
```

Results only show the read model holds an older version. They do not prove the projection is broken; it may simply be lagging within acceptable bounds. Compare against freshness SLAs before alerting or repairing.

### 17.3. Never Compare Snapshots to Master with Equality and Overwrite

Never run bulk updates setting `unit_price_snapshot` to `products.current_price`. That rewrites transaction history. If documents need adjustment, use dedicated business workflows and audits.

## 18. Decision Checklist for Keeping or Deleting a Copy

Before creating or deleting a data copy, answer:

- Which business question does this copy answer?
- Does it represent current state or a past event?
- Does it have effective time and recording time?
- Is there a clear source of truth?
- Can it be accurately reconstructed from another source?
- If the source changes, must this copy stay unchanged?
- Who is allowed to update it and what is the sync mechanism?
- Are there versions, event IDs, or lineage to detect drift?
- Does the copy contain PII/secrets or sensitive data?
- Are retention, access policies, and deletion workflows defined?
- Which consumers depend on the copy?
- If deleted, does it affect reports, invoices, audits, backups, or replays?
- Have master changes, event replays, and retention been tested?

If a copy preserves evidence of an occurred event, design it as historical data. If it merely repeats current state, define source, version, sync, and reconstructibility; if there is no reason to keep it, remove it after verifying dependencies.

## 19. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
|---|---|---|
| A value appearing twice is always redundant | One may be master, the other a historical snapshot | Identify roles and timing |
| Always `JOIN` for current data when viewing old orders | Master values may have changed | Use snapshots for transaction attributes needing preservation |
| Snapshots are copies so they can sync with master | Rewrites past events | Protect snapshots with immutability rules |
| Snapshotting means copying the entire source record | Increases PII, storage, and protection scope | Store only required fields |
| Normalization means deleting all repeated data | Can lose documents/history | Separate master and history by purpose |
| Audit logs replace all snapshots | Logs may lack fields or be awkward for rebuilding documents | Pick the model based on questions to answer |
| Caches and snapshots are the same | Caches are rebuildable; snapshots preserve historical meaning | Apply different retention and consistency rules |
| Read replicas match primary instantly | Async replication has lag | Define staleness budgets and read routing |
| Event sourcing is just audit logging | It is also a source-of-truth and replay model | Adopt only when accepting operational cost |
| Deleting master requires deleting all snapshots | Document or retention obligations may still apply | Assess purpose, permissions, and regulations first |
| The newest copy is always right | Timestamps can skew or sources may lack authority | Rely on owner and version/sequence |
| Only keep snapshots, skip metadata | Loses origin, timing, and units | Keep minimal provenance and context |

## 20. Data Model Selection Process

1. Identify the business questions the data must answer.
2. Classify attributes into current state, historical fact, audit/event, cache, or derived data.
3. Identify the source of truth and owner for current state.
4. Write invariants and the exact moment snapshots are finalized.
5. Choose schemas: foreign keys, snapshot columns, history tables, temporal tables, event logs, or projections.
6. Define valid time, transaction time, source version, and provenance if needed.
7. Set immutability rules, edit permissions, and audits for snapshots.
8. Define freshness/replication contracts for current copies.
9. Define retention, privacy, legal holds, and deletion policies.
10. Test master changes, replays, out-of-order events, drift, and restores.
11. Migrate consumers and execute controlled rollouts.
12. Delete old data only after confirming zero dependencies and meeting retention rules.

```mermaid
flowchart TD
    A["Attribute to store"] --> B{"Must reconstruct past event?"}
    B -->|"Yes"| C["Historical snapshot / event / history"]
    B -->|"No"| D{"Is it current canonical state?"}
    D -->|"Yes"| E["Master data / source of truth"]
    D -->|"No"| F{"Rebuildable from source?"}
    F -->|"Yes"| G["Cache / materialized view / projection"]
    F -->|"No"| H["Clarify purpose, owner, and retention"]
    C --> I["Attach event, time, version, and provenance"]
    E --> J["Define write permissions and keys"]
    G --> K["Define refresh, lag, and rebuild"]
    H --> L["Review before storing or deleting"]
    I --> M["Test history and retention"]
    J --> M
    K --> M
    L --> M
```

## 21. Scenario Exercises

**Scenario 1 — Product price changes.** A March order references `product_id`. In June, the catalog updates the price. Which price must the old invoice display?

**Hint:** The price agreed upon in the March transaction. Store unit price, currency, and necessary pricing components in the order item snapshot.

**Scenario 2 — Address changes after delivery.** A customer moves and updates customer master. Should addresses on already delivered orders be updated?

**Hint:** Not automatically. Old orders must keep the confirmed shipping address; master address serves new transactions.

**Scenario 3 — Duplicated phone numbers.** `customer`, `support_ticket`, and `marketing_contact` tables all store `current_phone` and each can edit it independently. What kind of data is this?

**Hint:** Multiple current-state copies without clear source/version/sync. Make customer master the canonical source, require projections to have sync contracts, or drop unnecessary copies.

**Scenario 4 — Overly broad snapshot.** The team copies the entire customer row into every order, including login email, birth date, and internal notes. What is the risk?

**Hint:** PII is replicated widely, hard to erase, and broadens access exposure. Snapshot only fields needed for fulfilling or proving the transaction.

**Scenario 5 — Order without `product_id`.** A product is discontinued and its catalog row is deleted. Should the order item snapshot be deleted?

**Hint:** No. Keep `product_id` nullable or reference an archived identity per model, while name/SKU/price snapshots preserve transaction contents per retention policy.

**Scenario 6 — Total differs when recalculated.** An old invoice has total `10,000,000`, yet a new tax algorithm computes `10,200,000`. Should the old total be updated?

**Hint:** Never silently. Store the applied rules/tax; if an adjustment is required, issue an adjustment document per workflow.

**Scenario 7 — Out-of-order events.** A projection receives `CustomerAddressChanged` version 8 and then version 7. What should the system do?

**Hint:** Do not overwrite version 8 with version 7. Use sequence/version numbers, idempotency, and missing-event detection.

**Scenario 8 — Snapshots and valid time.** A customer reports on June 4 that their address changed on June 1. Which timestamps should be stored?

**Hint:** `valid_from` is June 1; `recorded_from` is June 4. Preserve the audit trail that the system only learned of the change on June 4.

**Scenario 9 — Expired cache.** A product cache holds an old price, has a 30-second TTL, and can be rebuilt from the catalog. Should the cache be stored as history?

**Hint:** No. A cache is a temporary copy for speed; use TTL/invalidation and never use it as transaction proof.

**Scenario 10 — Lagging read model.** A customer read model has `source_version` 12 while master is at version 14. Is this definitely corrupted data?

**Hint:** Not necessarily. It could be normal replication lag. Compare against freshness SLAs, backlogs, and sync duration before rebuilding or alerting.

**Scenario 11 — Erasing PII.** A customer requests deletion of personal data, yet invoices have a statutory retention obligation. Can the entire snapshot be retained?

**Hint:** Assess purpose, legal basis, and retention duration. Retain mandatory elements, restrict access, anonymize/delete fields no longer required, and handle copies per policy.

**Scenario 12 — Audit or event sourcing?** The application only needs to know who changed an order's status and when. Is event sourcing needed?

**Hint:** Probably not. An audit/history table can satisfy this at lower cost. Event sourcing fits when the event stream is the source of truth and replay/projections are needed.

**Scenario 13 — Dropping a duplicate table.** A team discovers `customer_export_copy`, which nobody remembers using. Can it be dropped immediately?

**Hint:** Not yet. Check dependencies, jobs, reports, downstream consumers, and retention; confirm zero consumers remain before a controlled migration/drop.

**Scenario 14 — Edited snapshot.** Staff updated an old order's address snapshot without auditing. What is missing?

**Hint:** Restricted edit permissions, a correction workflow, before/after audit trails, actor, reason, and adjustment documents when required.

**Scenario 15 — Event sourcing snapshot.** An aggregate snapshot is at version 100, yet event stream replay starts from version 95. What is the risk?

**Hint:** Events 95–100 may be double-applied onto state that already includes them. Snapshots must store the last applied sequence/version and replay must resume strictly from the next version.

## Summary

**Not all repeated data is redundant.** Historical snapshots preserve values applied to an event such as product prices, taxes, terms, or shipping addresses. Master data describes current state; caches, replicas, and materialized views are copies with refresh or rebuild mechanisms; audit/event histories record changes over time.

Good design explicitly identifies which record is the source of truth, which copies are intentional, when snapshots are finalized, how data may be corrected, and what retention applies. Store provenance, versions, valid time, and transaction time when needed to explain data. Never sync old snapshots backward into master, and never delete snapshots solely because matching values appear in another table.

Before deleting any copy, check consumers, documents, audits, backups, replicas, privacy requirements, and retention rules. **Keeping the right history and eliminating unintended current-state copies** keeps data trustworthy over time while remaining easy to synchronize and operate.

# Temporary Data, Business Data, and Derived Data

In a Java application, not all generated data needs to be stored long-term, and not all data stored in a database is the original source of information. Distinguishing between **temporary data**, **business data**, and **derived data** helps you choose where to store data, design transactions, handle errors, and control operational costs appropriately for each kind of data.

This lesson belongs to the **Data Lifecycle** chapter within the scope of **DATA_PERSISTENCE_FUNDAMENTALS**: understanding how data travels from creation to durable persistence, querying, updating, regeneration, backup, and removal. The focus is on determining **what must be preserved**, **what can be recomputed**, and **what merely serves a single processing step**.

## 1. Three Data Roles

| Category | Role-Based Definition | Examples in an Ordering System | Design Questions |
| --- | --- | --- | --- |
| **Temporary / transient data** | Serves a single request, session, job, or intermediate step; can expire once the work finishes or times out. | Form data under validation, in-memory DTOs, uploaded file awaiting virus scan. | How long must it be kept, when is it cleaned up, and would losing it block an incomplete task? |
| **Business / authoritative data** | Records events, states, or commitments meaningful to the business; serves as the basis for reconstructing system truth. | Confirmed orders, line items and prices locked at purchase, payments, inventory movements. | If this data is lost or corrupted, can the system still accurately explain what happened? |
| **Derived / projection data** | Computed, transformed, or indexed from source data according to a deterministic rule. | Daily sales totals, search indexes, order summary pages, product caches. | Do the source and computation rules suffice to rebuild it; how much lag is acceptable? |

These three concepts describe **roles**, not three types of storage media. A Java object in RAM might hold uncommitted business data; a SQL table might only hold a cache; a file in object storage might be temporary data awaiting processing.

### Role Differs from Lifetime and Durability

Three separate axes must be evaluated:

1. **Meaning:** is the data the authoritative record of truth, a derived result, or an intermediate state?
2. **Lifetime:** does it live for one request, a few minutes, across multiple sessions, or for years?
3. **Required durability:** is it acceptable to lose it on process restart, or must it survive a server failure?

For example, an order draft may be saved in a database so the user can return the next day. It is still an **unfinalized** state, yet if the product promises draft persistence, the draft becomes data that must be preserved per business requirements. Conversely, a revenue summary table may exist for years and be backed up to reduce recovery time, even though logically it remains derived data.

> **Core Rule:** Decide persistence policies based on the consequences of data loss and the ability to reconstruct the data—not merely by variable names, table names, or the technology in use.

## 2. Tracing an Order from Input to Display

Suppose a customer orders two products through an e-commerce application.

1. The browser sends product IDs and quantities. Request DTOs, syntax validation results, and intermediate data are **temporary**.
2. The server verifies purchase permissions, prices, promotions, and stock. Uncommitted calculation results are intermediate state; prices sent by the browser cannot be treated as authoritative.
3. When the order placement transaction succeeds, the server persists the order ID, line items, **unit prices at purchase time**, finalized taxes/discounts, payable total, and order status. This is **business data**.
4. The system builds daily revenue summaries, order history page caches, and search indexes from the order source. These are **derived data**.
5. When an order is refunded or cancelled, a new business event must be recorded; related summaries must be updated or regenerated.

```mermaid
flowchart LR
    A["Order placement request"] --> B["DTO and validation results<br/>Temporary"]
    B --> C["Confirm transaction"]
    C --> D[("Order, line items,<br/>locked prices<br/>Business")]
    C --> E[("Outbox event<br/>Durable")]
    E --> F["Consumer / worker"]
    F --> G[("Reports, indexes, caches<br/>Derived")]
    D -. "Reconcile / rebuild" .-> G
```

**Common pitfall:** `subtotal = quantity × unit price` looks like a derived value. However, **the payable amount agreed upon by both parties at order placement** may need to be persisted as an immutable business record. The reason is that catalog prices, tax policies, discounts, and rounding rules can change over time. Historical payment obligations must not be recalculated purely from current price tables.

Similarly, shipping details copied from a user profile are copyable data, whereas **the shipping address locked for a specific order** must be preserved as a proper snapshot. When a user changes their default address, the shipping history of past orders must not silently change with it.

## 3. How to Decide Which Category Data Belongs To

Before designing columns, tables, or caches, answer in order:

1. **If this data vanished right now, what happens?** If you only need to recompute a UI suggestion, it is likely derived data. If you lose proof of payment or shipped quantities, it is business data.
2. **Where is the source of truth?** Explicitly state the table, event log, or external system holding the authoritative record. Do not let two places claim to be the origin without reconciliation rules.
3. **Can it be accurately reconstructed?** You must have both the source data and the rules, algorithm versions, historical reference data, and required access permissions. "Able to re-run" does not automatically mean "produces the exact old result."
4. **When does the data expire?** Request completion, job completion, token expiration, order closure, or expiration of legal retention periods?
5. **What lag and consistency are acceptable?** Payable amounts must be consistent at checkout confirmation; analytics charts can lag within a published window.
6. **Who is responsible for updating and deleting?** Define the owner, transaction constraints, refresh events, TTL, archival, and personal data deletion.

The table below illustrates real-world cases:

| Data | Typical Role | Sound Storage and Handling Approach |
| --- | --- | --- |
| Search page filter parameters | Temporary | URL or request memory; no need to write to DB per action. |
| Import file under validation | Temporary, yet may need durable storage | Dedicated staging area; attach job ID, status, and cleanup deadline; publish official data only after validation. |
| Unpaid shopping cart | Depends on product commitment | Can be session-temporary; if promised across devices/sessions, use durable storage and conflict handling. |
| Order and its state transitions | Business | Transactions, data constraints, access control, auditing, and backups. |
| Ledger entry or refund record | Business | Do not replace with a cached balance; require reconciliation and adjustment entries. |
| Stock balance displayed on page | Can be derived | Can aggregate movements and reservations; stock deduction must rely on authoritative data with concurrency control. |
| Product search index | Derived | Synchronize via events or jobs; have a rebuild procedure when out of sync. |
| Daily revenue report | Derived | Projection or materialized view; publish lag, handle cancellations/refunds, and rebuild per period. |
| Active OTP code | Temporary, sensitive | Store minimally, limit attempts, short TTL, never write contents to logs; security requirements still apply. |
| Payment duplicate-submission key | Operational state needing durability for a window | Store processing state/result with unique key and retention long enough for safe retries. |

**Note:** data can change roles over its lifecycle. Estimated prices shown in a cart are temporary; prices locked in an order are business data. Summaries computed from source data are derived, yet if a summary itself is approved as an accounting voucher or settlement basis, it must be managed as a business record per specific requirements.

## 4. Persistence Boundaries in Java

### 4.1. Distinguishing In-Flight Objects from Committed State

In Java, name and design types to reflect their purpose:

- `CheckoutCommand` / `ValidatedCheckout`: input and validation results existing during a request.
- `Order` / `OrderLine` / `PaymentRecord`: business records requiring accurate and consistent persistence.
- `DailySalesProjection` / `ProductSearchDocument`: projections buildable from source data.

The snippet below shows a **derived** calculation from line items holding **locked historical prices**:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public final class OrderMath {
    private OrderMath() {}

    public record Line(String sku, int quantity, BigDecimal unitPriceAtPurchase) {
        public Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPriceAtPurchase, "unitPriceAtPurchase");
            if (sku.isBlank() || quantity <= 0 || unitPriceAtPurchase.signum() < 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }

        public BigDecimal amount() {
            return unitPriceAtPurchase.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public static BigDecimal subtotal(List<Line> lines) {
        Objects.requireNonNull(lines, "lines");
        return lines.stream()
                .map(Line::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

`subtotal` can be recomputed **if** the line items and prices at purchase time remain intact. Yet this is not the entire payable amount: shipping, taxes, discounts, and rounding rules can make `payableTotal` differ from `subtotal`. When confirming an order, the application must lock and persist key pricing components alongside the final total per the business contract.

### 4.2. Schema Storing Source and Projection

The example uses PostgreSQL syntax. Its purpose is to highlight the difference between source tables and derived tables; production systems must add constraints tailored to specific requirements.

```sql
-- Business source: finalized values for the order.
CREATE TABLE orders (
    order_id        UUID PRIMARY KEY,
    customer_id     UUID NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL,
    currency        CHAR(3) NOT NULL,
    status          VARCHAR(32) NOT NULL,
    payable_total   NUMERIC(19, 2) NOT NULL CHECK (payable_total >= 0),
    version         BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_lines (
    order_id              UUID NOT NULL REFERENCES orders(order_id),
    line_no               INTEGER NOT NULL,
    sku                   VARCHAR(64) NOT NULL,
    quantity              INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_purchase NUMERIC(19, 2) NOT NULL
        CHECK (unit_price_at_purchase >= 0),
    PRIMARY KEY (order_id, line_no)
);

-- Projection: has a rebuild procedure from business data.
CREATE TABLE daily_order_summary (
    report_date          DATE NOT NULL,
    currency             CHAR(3) NOT NULL,
    confirmed_orders     BIGINT NOT NULL,
    confirmed_amount     NUMERIC(19, 2) NOT NULL,
    refreshed_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (report_date, currency)
);
```

The `daily_order_summary` table **must not be assumed to be the deciding record** for how much a customer paid. Source data must be reconciled by order status, refunds, cancellations, and reporting time zone. Choose indexes for real queries: for example, daily reporting queries may need appropriate indexes on status and timestamp, but do not add indexes merely because a table is "business" or "derived."

For business data, use primary/foreign keys, `UNIQUE`, `CHECK`, and transactions to prevent invalid states. For projections, favor identifiers matching the aggregation unit and safely repeatable update mechanisms.

### 4.3. Transactions and Outbox

When confirming an order, persisting the order and the message requesting updates to other systems must have a consistent relationship. If the DB write succeeds yet the process dies before emitting the event, reports or downstream systems may miss the order. The **transactional outbox** pattern solves this by storing the intended outgoing event in the **same transaction** as the business data:

```text
BEGIN TRANSACTION
    Check and lock/reconcile required conditions
    Write orders and order_lines
    Write outbox_events with unique event_id
COMMIT

Worker reads outbox_events and dispatches events
Consumer updates projections idempotently
Mark event processed / save delivery status
```

You must accept that a worker can deliver the same event more than once upon retry. Consumers should track processed `event_id` values or apply appropriately keyed/versioned updates. Emit events only after source data commits; do not treat successful cache or projection updates as a precondition for acknowledging order creation.

Example Spring-style service structure (illustrative code; interfaces depend on the application):

```java
@Transactional
public CheckoutResult placeOrder(CheckoutCommand command) {
    ValidatedCheckout input = validator.validate(command); // Temporary

    Order order = checkoutPolicy.createConfirmedOrder(input);
    // Must reconcile inventory/pricing and control contention within the transaction.
    orderRepository.save(order);                          // Business

    outboxRepository.save(OrderConfirmed.from(order));    // Same transaction
    return new CheckoutResult(order.id(), order.payableTotal());
}
```

`@Transactional` groups database operations managed by the transaction manager; it **does not automatically** make external API calls part of the transaction. Keep network logic outside the transaction, coordinating via outbox or compensating workflows. For retryable payment or order-placement operations, also use an **idempotency key** and unique constraint to avoid creating duplicate orders on re-sent requests.

## 5. Lifecycle Management for Each Category

A lifecycle commonly includes stages: **intake → validation → recording → usage → update/regeneration → archival → deletion**. Not every piece of data goes through every stage.

| Activity | Temporary Data | Business Data | Derived Data |
| --- | --- | --- | --- |
| Creation | At start of request/job/session. | When a meaningful business action or event is accepted. | When source data is aggregated, indexed, or cached. |
| Update | Per task progress; usually has an expiration. | Per state rules, transactions, and concurrency control. | Per events, schedules, or on read. |
| Error handling | Retry, resume job from checkpoint, or safely clean staging. | Rollback before commit; after commit, reconcile, compensate, and recover. | Rebuild from source; resynchronize drifted portions. |
| Retention | TTL or cleanup policy tied to job state. | Per business, audit, legal, and privacy requirements. | Per usage value, rebuild cost, and required freshness. |
| Recovery | Needed only if the process requires resuming after incidents. | Requires backup/restore strategy and suitable RPO/RTO. | Can rebuild, though sometimes still backed up to reduce recovery time. |

### Temporary Does Not Mean Unnecessary

A job processing large files may save **checkpoints** and staging files on disk or object storage. This data remains temporary in nature because it serves a single import run; however, if the task must resume after a power loss, it must be durable enough for the job's duration.

Explicitly specify:

- Task identifier and owner of the staging data.
- Expiration time or cleanup conditions after the job succeeds, fails, or is cancelled.
- Retry, checkpoint, and partial-file handling policies.
- How unvalidated data is prevented from appearing in official business tables.

TTL is only a cleanup mechanism; if important data gets an incorrect TTL, it can still be deleted while still needed.

### Business Data Needs History and Change Control

For orders, transitioning from `CREATED` to `PAID` may require preconditions, versions, or row locks. Two concurrent tasks must not both confirm the last unit of stock if doing so violates inventory rules.

Commonly used techniques:

- **Transactions** to commit related changes as a unit.
- **Optimistic locking** with a `version` column or suitable locks to handle concurrent writes.
- **DB constraints** so correctness does not rely solely on Java-layer checks.
- **Event/audit logs** for traceable changes; an audit record can itself be critical business data, not a cache.
- **Backups and restore tests** aligned with RPO (acceptable data loss) and RTO (recovery time) targets.

Avoid overwriting history when business rules require an audit trail: refunds are typically recorded via refund transactions or adjustment entries rather than deleting the original payment.

### Derived Data Needs a Synchronization Contract

Three common strategies:

| Creation/Refresh Approach | Best Suited For | Trade-offs |
| --- | --- | --- |
| **Compute on read** | Small aggregations, low request volume, very high freshness needed. | Repeated query cost; degrades easily as data grows. |
| **Update on source change** (events/outbox) | Search indexes, dashboards needing frequent updates. | Introduces lag and handling for duplicate/out-of-order events. |
| **Periodic or on-demand rebuild** | Periodic reports, fixing historical data, recovering drifted projections. | Uses background resources; lag exists between rebuild runs. |

Any strategy should define:

- **Freshness:** display `refreshed_at` and acceptable lag; when exceeded, the UI can warn that data may be stale.
- **Idempotency:** re-processing the same event must not count revenue twice.
- **Event ordering:** older state changes must not overwrite newer versions; store offset/sequence/version as needed.
- **Rebuild path:** ability to drop and rebuild the projection from the source or a reliable event log.
- **Reconciliation:** periodically compare summaries against the business source, especially after incidents or calculation rule changes.

Projections cannot always be reconstructed identically: deleted sources, missing events, changed reference data, or retired historical algorithms can yield different results. You must therefore verify **actual reconstructibility**, rather than merely labeling data as "derived."

## 6. What Happens When Things Go Wrong?

| Scenario | Correct Required Behavior |
| --- | --- |
| Java process dies before order commit | Roll back transaction; in-RAM request data may be lost. Client can resubmit using idempotency key. |
| DB commit succeeds but HTTP response is lost | Client retry must not create a second order; look up by idempotency key or request identifier. |
| Order saved but reporting worker temporarily down | Order remains the source of truth; outbox backlog drains later, projection reflects lag. |
| Cache shows stale inventory count | Never rely on cache to accept a contested transaction; verify stock at source before commit. |
| Daily summary table wrong due to duplicate event processing | Rebuild from source and fix consumer deduplication/ordering; reconcile before publishing. |
| Business data lost due to disk failure or operator error | Restore from backup/WAL per drilled procedure; assess data loss and recovery time. |
| Import job dies mid-run | Resume from checkpoint or roll back unpublished portion; clean staging per policy without promoting partial import data to official records. |

A system that merely backs up its database without ever **testing restore** has not proven recoverability. Similarly, saying "we can recompute reports" is only valid once you verify that sources, rule versions, and rebuild times meet requirements.

## 7. Security, Retention, and Data Deletion

Role-based classification **does not replace** security classification. Passwords, tokens, shipping addresses, personal information, or payment data must still be protected whether in requests, logs, caches, staging files, or official tables.

- **Temporary data:** minimize collection, restrict read permissions, delete on time; avoid logging sensitive requests so a "temporary" copy does not turn into uncontrolled long-lived storage.
- **Business data:** role-based access control, appropriate encryption, access/modification auditing, retention and archival policies; deletion must align with recordkeeping obligations and privacy requirements.
- **Derived data:** enforce access rights equivalent to source data; propagate updates and deletions to related caches, indexes, exports, and reports. Projections must not become a bypass around source security policies.

Set deletion policies by *lifecycle*, for example: delete import files after completion and expiration of the support window; hide or archive closed orders per policy; refresh indexes when customer details are updated. Do not forget backups, exports, and downstream systems: separate procedures are needed to meet retention limits and valid deletion requests.

## 8. Common Mistakes

**1. Equating "in RAM" with "temporary."** A business-significant inventory change may sit in RAM before commit. If a request is confirmed as successful before durable persistence, that is a transaction design bug.

**2. Equating "in the database" with "business data."** Caches, summary tables, or staging data can also live in a database, with different retention and recovery procedures.

**3. Keeping only totals and discarding historical components.** A final total cannot explain individual lines, taxes, and discounts. Persist enough business snapshot data for reconciliation.

**4. Using current data to rewrite the past.** Updating a product price today must not alter old invoices. Any reference data that must be frozen at commitment time requires a snapshot or historical version.

**5. Assuming derived data is always fresh and always accurate.** Eventual consistency, consumer bugs, and duplicate events can introduce drift. You need bounded lag, reconciliation, and rebuild capability.

**6. Treating temporary data as harmless.** Import files, sessions, and logs can hold sensitive data or cause storage bloat without a cleanup policy.

**7. Letting multiple places write to the business source.** If the orders table, cache, and reporting service all independently decide payment status, conflicts become very hard to resolve. Establish write ownership, propagation rules, and remediation mechanisms.

## 9. Applying This to Feature Design

For a requirement that "customers can save carts, place orders, view order history, and view sales figures," you can design as follows:

| Need | Data to Keep | Persistence Decision |
| --- | --- | --- |
| Save cart across sessions | Cart lines and edit version until expired/converted to an order. | Persist durably per account; re-validate prices and stock at checkout. |
| Successful order placement | Order ID, line-item snapshots, locked prices/tax/discounts, status, and traceable change history. | Transactions, constraints, concurrency control, backups, and idempotency. |
| Display order history | Query from business source or read model. | If using a read model, account for lag/repair path; business source is authoritative in disputes. |
| Daily statistics | Aggregations by period, currency, and status/refund rules. | Projection with `refreshed_at`, reconciliation, and rebuildability. |
| Bulk product import | Uploaded file, validation results, checkpoints. | Access-controlled staging, job state, and cleanup deadline. |

A sufficiently clear design must answer these verification questions:

- If all caches and reporting tables are wiped, what data is used to rebuild them? How long does rebuilding take?
- If HTTP times out right after commit, will a retry create a duplicate order?
- When product prices or default addresses change, which details of old orders must remain untouched?
- When two people buy the last item simultaneously, which constraint decides the valid transaction?
- When a customer requests deletion of personal data under applicable policy, which copies must be processed?
- After losing a server, how are maximum data loss and recovery time proven?

Properly distinguishing the three data roles keeps Java persistence architectures able to **preserve business truth**, **flexibly recompute derived results**, and **clean up intermediate state** when it loses value. From there, you have a sound basis for choosing data models, transactions, isolation, indexes, caches, backups, and schema evolution strategies.

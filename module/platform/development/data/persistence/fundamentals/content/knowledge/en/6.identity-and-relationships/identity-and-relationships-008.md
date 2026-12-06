# Referential Integrity and Handling Non-Existent Records

Within the **Identity and Relationships** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, an essential question is: **what happens when record A references record B, but B has been deleted, deactivated, or cannot be accessed?** For example, orders reference customers, order lines reference orders, comments reference posts, and invoices reference payment transactions. If references lose meaning, a Java application can display wrong information, fail at query time, or corrupt business history.

To design persistence properly, combine **referential integrity** in the data schema with **lifecycle rules** in the business layer. These mechanisms tie directly into keys, transactions, isolation, concurrency, queries, and indexes; they also influence connection error handling, schema evolution, security, backups, recovery, and performance.

**Learning objectives:**

- Distinguish identity, relationships, foreign keys, orphan records, and entities that are no longer usable in business terms.
- Explain `ON DELETE RESTRICT`, `NO ACTION`, `CASCADE`, `SET NULL`, and `SET DEFAULT` along with their conditions of use.
- Design physical deletion, soft deletion, deactivation, history preservation, and relationship replacement without breaking invariants.
- Handle missing references in Java/JDBC and APIs, even under concurrent write operations.
- Recognize the limits of foreign keys when entities live in different databases or services; build reconciliation mechanisms.

## 1. What Does a Reference Mean?

Consider the relationships:

~~~text
Customer (Customer) 1 ----- N Order (Order)
Order    (Order)    1 ----- N OrderLine (OrderLine)
~~~

Each order has `customer_id`, and each order line has `order_id`. A **primary key** identifies a row in a table. A **foreign key** is a constraint requiring the referencing key value to exist in the referenced table, noting that `NULL` values follow dedicated rules per the constraint definition.

A valid foreign key answers a narrow question: **"does the key value point to a valid row within this database and constraint scope?"** It does not answer "is this customer currently allowed to place orders?", "has the account been deactivated?", "can the order still be edited?", or "is the current user authorized to see that row?".

| Situation | Technical Meaning | Business Decision Needed |
| --- | --- | --- |
| Foreign key points to an existing row | Structurally valid relationship | Is the target row active, in the right tenant, and permitted for use? |
| Foreign key points to a physically deleted row | **Dangling/orphan reference** if no constraint prevented it | Restore, repoint reference, retain snapshot, or delete dependent data? |
| Target row exists with non-`NULL` `deleted_at` | Foreign key can still be completely valid | Allow reusing soft-deleted entities, or display for history only? |
| Foreign key is `NULL` | Optional relationship with no assigned target | Does this mean "unassigned," "unknown," or an invalid state? |
| Target service returns `404` or times out | Insufficient evidence to conclude deletion | Distinguish non-existent, unauthorized to view, and temporarily unreachable |

**A record no longer existing** therefore has at least three distinct cases: *actually deleted from the data store*, *no longer usable under business rules*, and *unobservable at read time*. Solutions differ substantially.

### 1.1. Stable Identifiers Without Reuse

Avoid using display names or mutable values like email as primary reference keys merely because they are "human-readable." A stable `customer_id` keeps relationships intact when a customer changes email. If using natural keys, evaluate immutability, uniqueness, and key-change impact.

Deleted identifiers **should not be reassigned to other entities**. If ID `C-42` belonged to customer A and is later reissued to customer B, old historical records could accidentally point to the new person even while foreign keys remain technically satisfied. For systems requiring long-term traceability, enforce ID issuance policies, tombstones, and history protection.

## 2. Foreign Keys Protect Referential Integrity in the Database

The example below uses **PostgreSQL** syntax. Table names and rules are illustrative and should be adapted to your real domain:

~~~sql
CREATE TABLE customer_account (
    customer_id UUID PRIMARY KEY,
    display_name TEXT NOT NULL,
    deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE purchase_order (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES customer_account(customer_id)
        ON DELETE RESTRICT
);

CREATE TABLE order_line (
    order_id UUID NOT NULL,
    line_no INTEGER NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_order(order_id)
        ON DELETE CASCADE
);

CREATE INDEX idx_purchase_order_customer
    ON purchase_order (customer_id);
~~~

Two distinct rules are applied deliberately:

- A customer cannot be physically deleted while orders still reference them: `ON DELETE RESTRICT` blocks that deletion.
- If an order **is eligible for physical deletion under business policy**, its `order_line` rows are deleted along with it via `ON DELETE CASCADE`. This does **not** imply confirmed orders should ever be physically deleted.

Foreign keys are checked by the database during write operations using locking/concurrency controls to protect integrity. This prevents bugs like "two near-simultaneous requests where one deletes the parent while the other creates a child." Pre-checking existence in Java before `INSERT` helps produce friendly error messages, yet **cannot replace database constraints**.

### 2.1. Foreign Keys and NULL Values

With a single-column foreign key, `NULL` normally does not have to match a target row. When the relationship is mandatory, declare `NOT NULL` as on `purchase_order.customer_id`.

With multi-column foreign keys, behavior when one or more components are `NULL` depends on the `MATCH` mode and DBMS. Avoid assuming every combination containing nulls is accepted. Verify exact constraint behavior and add `NOT NULL` to mandatory components.

## 3. Choosing an Action When a Target Record Is Deleted

Foreign key actions apply to **physical deletion** of rows in the referenced table. They do not handle soft deletion, account deactivation, or deletions in external services.

| `ON DELETE` | What Happens When Deleting Parent | When It Fits | What to Watch Out For |
| --- | --- | --- | --- |
| `RESTRICT` | Rejects deletion if referencing rows exist | Order history must preserve links to customers | Must provide close/deactivate workflows instead of hard deletes |
| `NO ACTION` | Rejects if constraint fails at check time | Safe default when child rows shouldn't change | On DBs supporting deferred constraints, check timing can differ from `RESTRICT` |
| `CASCADE` | Database deletes referencing child rows | Children belong strictly to parent lifecycle and deletion is valid | Can trigger wide deletions across multiple FK levels |
| `SET NULL` | Sets child FK column to `NULL` | Relationship can be unassigned, like current support assignee | Column must be nullable; domain must understand untargeted state |
| `SET DEFAULT` | Sets child FK column to default value | A valid managed default entity exists, if business permits | Default must still satisfy the FK; risk of "dumping into a fake account" |

In PostgreSQL, `NO ACTION` can be checked at transaction end if the constraint is declared `DEFERRABLE` and deferred. `RESTRICT` cannot defer its delete restriction via that mechanism. By default, checks occur immediately. Do not rely on this difference without verifying syntax and semantics on your DBMS.

### 3.1. Why Must CASCADE Be Designed Carefully?

Suppose `Customer → Order → Payment` all use `ON DELETE CASCADE`. A single delete-customer command could wipe out payment records, reconciliation data, and business history. That can violate accounting rules and complicate recovery.

Conversely, draft order lines or temporary rows meaningful only while the parent exists may fit cascade, **provided deleting the parent is valid**. Before selecting cascade, ask: "does the child have independent meaning or separate retention obligations?"

A safe pattern is **blocking hard deletes on transactional records needing retention**, using statuses like `CANCELLED`, `ARCHIVED`, or `deleted_at` per policy, while reserving cascade for dependent data that can genuinely be purged.

### 3.2. Semantically Sound SET NULL Example

Suppose support tickets track a current assignee yet remain intact when an agent leaves:

~~~sql
CREATE TABLE support_agent (
    agent_id UUID PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE support_assignment (
    ticket_id UUID PRIMARY KEY,
    assigned_agent_id UUID NULL REFERENCES support_agent(agent_id)
        ON DELETE SET NULL
);
~~~

When an agent is physically deleted, `assigned_agent_id` becomes `NULL` and the ticket persists. However, if you need to know *who handled the ticket in the past*, keep a separate assignment log; `NULL` after deletion does not retain that history.

## 4. "No Longer Exists" in the Domain Differs from "No Row" in the Database

Three common delete/hide states:

1. **Hard delete:** row disappears from the table; the database applies FK rules.
2. **Soft delete:** row stays intact, marked with `deleted_at` or status `DELETED`; FKs can remain satisfied.
3. **Deactivate/archive:** row stays intact, barred from new operations while still readable for history.

Example:

~~~sql
UPDATE customer_account
SET deleted_at = CURRENT_TIMESTAMP
WHERE customer_id = :customer_id
  AND deleted_at IS NULL;
~~~

This statement does not remove the row from `customer_account`; existing `purchase_order.customer_id` rows still point to a valid key. **Foreign keys do not check `deleted_at IS NULL`.** Therefore, if the application relies solely on FKs, it could still create new orders for a deactivated customer.

### 4.1. Enforcing References to Active Rows

One approach in PostgreSQL locks the parent **within the same transaction** before creating the order:

~~~sql
BEGIN;

SELECT customer_id
FROM customer_account
WHERE customer_id = :customer_id
  AND deleted_at IS NULL
FOR UPDATE;

-- Proceed only if exactly one row is found.
INSERT INTO purchase_order(order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'DRAFT');

COMMIT;
~~~

This snippet demonstrates **coordination across write paths**. Soft-delete flows must follow a compatible lock/check protocol to prevent invalid business states. If policy forbids deactivating a customer with active orders, the soft-delete path locks the customer, checks related orders, and blocks or handles them inside an appropriate transaction. If deactivation is permitted after a draft exists, commit ordering must be understood and accepted.

Do not trust a `SELECT deleted_at IS NULL` run **before** the transaction to preserve that condition at `INSERT` time: between the two statements, another request could deactivate the customer. Alternatives include extra constraints, triggers, or state models verifiable at write time, depending on domain rules and DBMS capabilities.

### 4.2. Foreign Keys Do Not Replace Tenant and Permission Checks

In multi-tenant systems, mere existence of `customer_id` is insufficient: an order in tenant A must not reference a customer in tenant B. A **composite foreign key** over `(tenant_id, customer_id)` paired with a matching unique key on the parent table can help:

~~~sql
CREATE TABLE tenant_customer (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE tenant_order (
    order_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES tenant_customer(tenant_id, customer_id)
);
~~~

This constraint prevents cross-tenant references at the data layer. The application must still derive `tenant_id` from a verified identity, check permissions, and scope queries; FKs are not an authorization system.

## 5. Handling Non-Existent References in Java/JDBC

Suppose a create-draft-order endpoint receives `customerId`. Regardless of whether the API pre-checked the customer, **the database remains the final verifier** for referential constraints within the same transactional store.

### 5.1. Letting the Database Enforce the Foreign Key on INSERT

~~~sql
INSERT INTO purchase_order(order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'DRAFT');
~~~

When `customer_id` does not exist, PostgreSQL normally raises **SQLSTATE `23503` (foreign_key_violation)**. When an order duplicates `order_id`, it normally raises `23505` (unique_violation). APIs must not lump every `SQLException` into "customer does not exist": connection errors, timeouts, and other failures have distinct causes and retry behaviors.

### 5.2. JDBC Example Managing Transactions

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderWriter {
    private final DataSource dataSource;

    public OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void createDraft(UUID orderId, UUID customerId)
            throws SQLException {
        String sql = """
                INSERT INTO purchase_order(order_id, customer_id, status)
                VALUES (?, ?, 'DRAFT')
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement statement =
                        connection.prepareStatement(sql)) {
                    statement.setObject(1, orderId);
                    statement.setObject(2, customerId);
                    statement.executeUpdate();
                }
                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
~~~

This class demonstrates **saving a draft order protected by a foreign key**. The application layer must verify authentication, permissions, tenant scope, active status, and order-creation rules prior to calling it; those checks are omitted here. If order lines, outbox entries, or audit records must be added atomically, include them in the same transaction.

At the HTTP boundary, map errors consistently with your API contract:

| Case | Usually Appropriate Response |
| --- | --- |
| Malformed target ID | `400 Bad Request` with type/format details |
| Target ID does not exist or is unavailable per input rules | `404 Not Found` or `422 Unprocessable Content` depending on API semantics; avoid leaking unauthorized existence info |
| Relationship conflicts with current state | `409 Conflict` when contract expresses conflict |
| Resource permanently deleted and API safely confirms it | `410 Gone` only when certain and intentionally published |
| Database temporarily unreachable | Server-side retryable error per policy; never misreport as `404` |

Systems need not all pick identical HTTP codes, provided responses match API contracts and security policies. **Never infer "deleted" solely from network errors or cache misses.**

### 5.3. ORM/JPA: cascade and orphanRemoval Are Not Identical to FKs

In JPA/Hibernate, `CascadeType.REMOVE` or `orphanRemoval = true` causes the ORM to issue delete statements for related entities. That is **ORM-layer lifecycle behavior**. `ON DELETE CASCADE` is a **database-layer constraint/action**. Both can coexist, yet they do not necessarily emit the same SQL count, execution order, cache behavior, or lifecycle callbacks.

For example, `orphanRemoval = true` on an `OrderLine` list deletes a line when removed from the managed collection; this is valid only if lines have no independent lifecycle. Test direct SQL deletes, ORM deletes, and bulk operations, since paths bypassing the ORM still hit database constraints.

Never turn on cascade just to "silence FK errors" without understanding ownership and history retention for each relationship.

## 6. Deleting Parent and Writing Child Concurrently: Race Conditions

A common bug:

1. Request A runs `SELECT customer_id` and sees the customer exists.
2. Request B deletes the customer.
3. Request A writes an order referencing the just-deleted customer.

Without an FK constraint, an orphan is created. With an active FK, the database coordinates operations and **prevents any committed state from violating the constraint**. Request A may block/wait and fail, or B may be prevented from deleting, depending on timing, operation type, isolation level, and DBMS.

**Never rely on pre-write existence checks to solve concurrency.** Place invariants in the database or an authoritative write protocol.

### 6.1. When the Parent Is Soft-Deleted

When B merely runs `UPDATE customer_account SET deleted_at = ...`, the FK remains satisfied. Consequently, design clear transaction and locking rules if "no new orders after account deactivation" must hold strictly. For example, both order creation and account deactivation lock the customer row in a consistent order; deactivation checks open obligations and records state inside the same transaction.

Row locks can cause wait contention when many operations touch the same customer. Measure lock waits, deadlocks, and throughput; configure timeouts and retry policies for transient errors. Raising isolation to the maximum level is not always best: choose the mechanism based on the specific invariant and contention tests.

### 6.2. When Connection Drops at Commit Time

Order creation may have succeeded while the client missed the response. Retrying with a new ID can create a duplicate order even though FKs are completely valid. Foreign keys **do not solve idempotency**. Use stable `request_id` values, business uniqueness constraints, and prior-result lookups before retrying.

Similarly, a delete failing with a client timeout may have committed. Never blindly trigger compensating actions before determining actual state. Combine request IDs, versioning, and audit/outbox records to reconcile.

## 7. Orphan Records: Detecting and Repairing Corrupted Data

If a database always keeps valid FKs enabled, new data cannot violate them once validated. Orphans typically appear in **legacy data lacking FKs**, imports/migrations that disabled checks, stores lacking FKs, or links spanning separate databases/services.

### 7.1. Finding Broken References via Queries

~~~sql
-- Orders with a customer_id that has no matching customer row:
SELECT o.order_id, o.customer_id
FROM purchase_order AS o
LEFT JOIN customer_account AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;

-- Equivalent using NOT EXISTS:
SELECT o.order_id, o.customer_id
FROM purchase_order AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM customer_account AS c
    WHERE c.customer_id = o.customer_id
);
~~~

These two queries check for **physically missing target rows**. They do not catch soft-deleted targets. To find "target exists yet is no longer active," query separately:

~~~sql
SELECT o.order_id, o.customer_id, c.deleted_at
FROM purchase_order AS o
JOIN customer_account AS c
    ON c.customer_id = o.customer_id
WHERE c.deleted_at IS NOT NULL;
~~~

Do not assume every order pointing to a soft-deleted customer is corrupt data. Historical orders may **need to retain the reference** for reconciliation; only creating new orders for inactive customers may be forbidden under a specific policy.

### 7.2. Choosing Repair Strategies by Data Meaning

| Data Type | Potentially Suitable Repair | Prerequisites Before Fixing |
| --- | --- | --- |
| Temporary, regenerable records | Delete orphans or rebuild from source | Verify no history-retention duty exists |
| Transactional records that must stay | Restore parent from backup, retain historical snapshot, or migrate to valid archive relation | Evidence of original parent identity and state |
| Optional relationship | `SET NULL` or unlink | Permitted by business rules and column is nullable |
| Mis-imported ID link | Remap to true parent | Reliable reconciliation rules; never guess by matching names |
| Reference to external service | Retry verification, use tombstone, alert, or run compensation workflow | Distinguish network error from confirmed deletion |

**Never run a blanket delete to "clean up orphans" without classifying the data first.** For invoices, payments, and audit trails, deleting orphans can destroy essential evidence. Any data repair should include before/after counts, proper backups/restore points, audit logs, and business-owner policy sign-off.

## 8. Adding FK Constraints to Existing Data

If `purchase_order` already holds millions of rows without an FK, adding one directly can fail due to legacy orphans. In PostgreSQL, one strategy is:

1. Inventory broken links via `LEFT JOIN`/`NOT EXISTS`, grouped by source and timestamp.
2. Pick specific fixes: restore parents, set optional FKs to null, remap, or purge temporary rows if allowed.
3. Build an index supporting queries/deletes on `customer_id` in the child table, assessing write impact.
4. Add the FK with `NOT VALID` to **avoid scanning every existing row at creation time**.
5. After cleaning legacy rows, run `VALIDATE CONSTRAINT`; verify completion and monitor errors on new write paths.

~~~sql
-- Example when FK does not yet exist; do not re-run on section 2's schema.
ALTER TABLE purchase_order
ADD CONSTRAINT fk_order_customer
FOREIGN KEY (customer_id)
REFERENCES customer_account(customer_id)
ON DELETE RESTRICT
NOT VALID;

-- Run after reconciling and cleaning historical data.
ALTER TABLE purchase_order
VALIDATE CONSTRAINT fk_order_customer;
~~~

`NOT VALID` in PostgreSQL **does not allow new changes to introduce violations**: the constraint still enforces rules on new/modified rows within scope, while existing historical rows wait until validation. Exact locking, runtime, and syntax support depend on DBMS and version; plan migrations and measure on representative data.

**Note:** the DDL in section 2 already created `fk_order_customer`. The statements above illustrate *a legacy schema lacking the constraint*, not subsequent steps to run on the same database created earlier.

### 8.1. Indexes and FK Check Cost

In PostgreSQL, declaring an FK **does not automatically create an index on the child table's referencing column**. When deleting or updating a parent key, the DB may need to find related child rows. An index `purchase_order(customer_id)` can speed up finding children while increasing write overhead and index storage. Inspect query plans, parent delete/update frequency, and data volume before deciding.

The parent's primary/unique key must match the referenced target. With composite FKs, data types and index column order also matter. Never apply a rigid "always index" rule blindly across all DBMSs.

## 9. Cross-Service Relationships: When No Shared FK Exists

In distributed systems, Order may use its own database while Customer uses another. An FK in Order DB **cannot directly protect Customer rows in a separate database** as a local constraint. An order-creation command carries `customerId`, yet an API call confirming Customer at time T does not prove Customer remains active at T+1.

~~~mermaid
flowchart LR
    A["Order Service"] --> OD[("Order DB: customerId")]
    A -->|"Contracted read / command"| C["Customer Service"]
    C --> CD[("Customer DB")]
    C -->|"CustomerDeactivated + version"| E["Event stream / outbox"]
    E --> P["Order projection / reconciliation"]
~~~

Without shared transactions, design **lifecycle and consistency contracts**:

- **Ownership:** Customer owns identity and account status; Order owns order state and stores needed IDs/snapshots.
- **Deletion rules:** Customer can reject deletion/deactivation while open obligations remain, or emit events so Order updates future eligibility. Define acceptable lag windows.
- **Tombstones:** keep "deleted" markers with ID and version to prevent ID reuse or resurrection from stale events; set retention accordingly.
- **Reliable events:** transactional outbox, event IDs, versions, and idempotent consumers allow replay on failures without mis-deleting or overwriting newer data.
- **Reconciliation:** periodically compare references in Order against Customer, classify discrepancies, and run tested repair workflows.
- **Historical data:** Order can keep snapshots of shipping name or address from order time even if the live profile changes; enforce personal-data protection policies.

If the invariant "never create orders after Customer is deactivated" requires **strong, immediate** guarantees, simple async events are insufficient. You may need to adjust ownership boundaries, route through an authoritative command service, use locks/leases/approvals in a unified workflow, or design an explicit distributed protocol. Each option trades off latency and availability; never promise strong consistency merely because "we called a check API."

### 9.1. Do Not Confuse Observation Errors with Integrity Errors

When Customer Service times out, Order Service **does not know** whether the Customer still exists or was deleted. Distinguish:

- Documented `404` in contract: not found within observable scope.
- `403` or deliberate `404` to hide existence: unauthorized access.
- Timeout/5xx: temporarily unknown state; retry with backoff or place the request in a pending state per policy.
- Verified `CustomerDeleted` event with appropriate version: concrete lifecycle fact.

Never fabricate a placeholder parent from name or email when the target service fails to respond, as that breaks identity and data ownership.

## 10. Security, Retention, and Relationship Recovery

Referential integrity also ties into **access control and retention duties**:

1. **Deletion permissions:** only the business owner or authorized roles may delete/deactivate. Delete commands must check tenant and state, not just IDs.
2. **Mandatory history:** some transaction data must be kept for reconciliation; use soft delete, anonymization, or snapshots per real obligations. Never cascade-delete required history.
3. **Personal data:** erasure or masking must account for child tables, audits, replicas, caches, and backups; a valid FK does not prove erasure compliance was completed.
4. **Auditing:** record actor, request ID, reason, timestamp, and outcome of deletions or relationship changes; protect logs for investigation.
5. **Backup/restore:** restoring the parent DB to a different point in time than the child DB creates skewed references. Maintain coordinated restore points and reconcile FKs and external events.
6. **Migrations:** never drop parent tables/rows during schema evolution while child tables still rely on them; use expand–migrate–contract plans with rollback.

In soft-delete systems, most read queries filter `deleted_at IS NULL`. Yet historical order APIs may still need to JOIN a soft-deleted customer to explain a transaction. Design **distinct views/DTOs for live versus historical flows**, applying proper permissions and masking policies.

## 11. Practical Scenario: Account Deactivated Mid-Order

Suppose a system has:

- `Customer` storing `customer_id`, `deleted_at`.
- `Order` storing `order_id`, `customer_id`, `status`.
- `OrderLine` storing order lines.
- Both order-placement APIs and account-deactivation APIs access the transactional database.

Two requests arrive close together:

1. Request A starts creating a draft order for customer `C-17`.
2. Request B arrives to deactivate `C-17`.
3. A and B can race concurrently; the system must enforce a clear business rule.

**Questions:**

- Does FK `Order.customer_id → Customer.customer_id` prevent new orders from referencing a soft-deleted customer?
- If A ran `SELECT deleted_at IS NULL` before starting its transaction, could B deactivate the customer before A writes the order?
- When physically deleting a customer with orders, how does `RESTRICT` differ from `CASCADE`, and which policy fits transaction history?
- If A loses its connection right at commit and retries, does the FK prevent duplicate orders?
- If Customer and Order sit in separate databases, what mechanisms must be added?

**Reference solutions:**

1. FKs enforce *row existence*, not `deleted_at`. Business conditions are needed on the write path.
2. Pick a linearizable rule: e.g., both A and B lock the customer row inside their transactions. If A locks and creates first, B evaluates active orders per policy before deactivating. If B deactivates first, A cannot create a new order.
3. For critical order history, block hard deletes or use status/anonymization as required. Never add system-wide cascade just to make DELETE succeed.
4. Use a unique request ID for order creation and return the prior result on retry. FKs prevent orphans, not duplicate operations.
5. Across multiple services, define lifecycle contracts, committed events, idempotent handling, tombstones, reconciliation, and explicit consistency bounds. If immediacy is mandatory, add stronger coordination.

### 11.1. Essential Test Cases

| Test Case | Expected Outcome |
| --- | --- |
| Insert order with non-existent `customer_id` | Database rejects via FK; API returns appropriate error |
| Hard-delete customer with orders when FK is `RESTRICT` | Delete fails; child and parent remain untouched |
| Delete eligible draft order with `ON DELETE CASCADE` on order_line | Dependent lines deleted in the same DB operation |
| Deactivate customer while row remains | FK raises no error; new-order path enforces active rule |
| Concurrent order creation and customer deactivation | No committed state violates the published invariant |
| Connection lost at commit followed by retry | Does not produce two effects for the same request ID |
| Import legacy data containing orphans before adding FK | Migration detects, classifies, and resolves before `VALIDATE CONSTRAINT` |
| Database restore or event replay | Valid relationships preserved; discrepancies detected and reconciled |

## 12. Checklist When Designing Data Relationships

- [ ] Define stable identifying keys, uniqueness rules, and non-reuse ID policies.
- [ ] Separate mandatory vs. optional relationships; document the meaning of `NULL`.
- [ ] Use FKs and appropriate constraints for relationships inside the same transactional database.
- [ ] Select `RESTRICT`/`NO ACTION`/`CASCADE`/`SET NULL`/`SET DEFAULT` according to business lifecycle.
- [ ] Specify when hard delete, soft delete, archive, or deactivation is permitted.
- [ ] Enforce active-target, tenant, and access-permission rules on write paths.
- [ ] Implement concurrency coordination when creating children while deleting/deactivating parents.
- [ ] Make APIs distinguish non-existent, unauthorized, deleted, and network failure.
- [ ] Protect all retryable mutating calls with appropriate request IDs / idempotency.
- [ ] Maintain orphan-detection queries, reconciliation tools, and FK-addition migrations for legacy data.
- [ ] Across services, define lifecycle contracts, tombstones, sync latency tolerances, and event handling.
- [ ] Maintain audits, security checks, restore tests, and compliant history retention plans.

**Remember:** Foreign keys keep references **from pointing to structurally non-existent rows** within the database scope enforced by the constraint. Yet **row existence does not equal valid business state**. Proper Java persistence design coordinates stable identifiers, deliberate delete actions, transactions and concurrency control, retry handling, data ownership, and reconciliation when relationships cross database boundaries.

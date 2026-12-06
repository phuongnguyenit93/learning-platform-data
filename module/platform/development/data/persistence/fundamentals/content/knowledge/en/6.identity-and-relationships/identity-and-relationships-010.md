# Child Record Lifecycles When Updating or Deleting Parent Records

## 1. The Problem: When a Parent Record Changes, What Happens to Children?

In a persistence system, data rarely exists in isolation. Orders have order lines, customers have orders, projects have tasks, posts have comments, groups have members, and products have price history. When a **parent record** changes or is deleted, records linked to it must be handled according to business rules.

For example:

- Does removing an **order line** from a draft order delete that line outright, merely unlink it, or create an adjustment history line?
- Can deleting an **order** delete all its order lines? If the order is already paid, is there a duty to retain those records?
- Should deleting a **customer** also delete all orders they ever placed?
- Should discontinuing a **product** erase line items on historical orders?
- Does changing a parent record's identifying key require updating foreign keys on child records?
- If two processes concurrently add a child while deleting the parent, what protects the data from orphaned state?

This is the problem of **child record lifecycles when updating or deleting parent records**, within the **Identity and Relationships** topic of persistence. It relates directly to data modeling, keys, constraints, transactions, isolation, concurrency control, data retention, and recovery in Java applications.

**Starting principle:** A database relationship does not automatically imply the parent record "owns" the child record in a business sense. Before choosing `ON DELETE CASCADE` or `orphanRemoval = true`, determine **whether the child record is allowed to exist independently and whether its history must be retained**.

## 2. Separating Identity, Relationships, and Lifecycle Ownership

### 2.1. Primary Keys and Foreign Keys

In a relational database:

- **Primary key:** Identifies a record, such as `orders.id`.
- **Foreign key:** Requires the referenced value to have a valid parent row per DBMS rules, such as `order_lines.order_id → orders.id`.
- **Referential integrity:** Prevents or handles changes that risk creating invalid references.
- **Lifecycle ownership:** A business decision: when the parent goes away, should the child be deleted with it?

The last two concepts are not identical. A foreign key can link a customer to orders, yet paid orders usually **should not be cascade-deleted** merely because a customer account is deactivated.

### 2.2. Three Relationship Patterns to Reason About Separately

| Relationship Type | Example | Does Child Have Independent Identity? | Typical Behavior to Consider |
|---|---|---|---|
| **Child owned by parent lifecycle** | Line items of a **draft order**, entries inside a form | May have a technical ID, yet meaningful only within the parent | Delete child when removed from parent or when parent is deleted, if business permits |
| **Reference to independent entity** | Order referencing customer; order line referencing product | Yes, and exists independently | Block parent deletion, transition state, keep snapshots, or unlink per policy |
| **Many-to-many link** | User belonging to a group; post tagged with labels | Both ends are independent; join row represents the link | Delete link row, **never** delete the entity on the other side |

Reality can be subtler: a record may be technically a child yet constitute a legal document requiring independent retention, or a "child" may become an independent entity after a state transition. Never equate every `@OneToMany` association with cascading deletion rights.

### 2.3. Example Model for This Lesson

We use a small sales system:

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--o{ ORDER_LINE : contains
    PRODUCT ||--o{ ORDER_LINE : referenced_by
    ORDER ||--o{ ORDER_EVENT : records
```

- **Customer → Order:** A customer places orders, yet orders may need to outlive an active customer account.
- **Order → OrderLine:** Line items compose an order, typically tied to the order's lifecycle during the draft phase.
- **Product → OrderLine:** Line items store an SKU reference and a price/name *snapshot* at order time; history must not be lost when products change price or are discontinued.
- **Order → OrderEvent:** Event history usually has dedicated immutability, retention, and audit policies. Never default to deleting events just because a Java `Order` object is deleted.

The same `order_lines` table can have **two foreign keys to two parents with two different delete rules**: `order_id` allowed to cascade under a specific design, while `product_id/sku` must block deleting referenced products.

## 3. Options When a Parent Record Is Deleted

A relational DBMS lets you define foreign key behavior via `ON DELETE`. In PostgreSQL:

| Policy | When Deleting a Parent with Children | When to Consider | Notes |
|---|---|---|---|
| **`NO ACTION`** | Checks constraint; parent delete fails if references remain at check time | Wanting the app to handle relationships deliberately | Default in PostgreSQL; constraint check can be deferred if declared deferrable |
| **`RESTRICT`** | Blocks parent deletion while referencing children exist | Child data must be preserved or handled beforehand | Differs from `NO ACTION` regarding deferred checking in PostgreSQL |
| **`CASCADE`** | Database automatically deletes referencing child rows | Children strictly belong to parent lifecycle and deletion is valid | Can trigger wide deletes across multiple FK levels |
| **`SET NULL`** | Sets child's FK column to `NULL` | Child may exist independently after detaching from parent | Target column must be nullable by design; check invariants |
| **`SET DEFAULT`** | Sets child's FK column to its default value | A meaningful business default entity exists | Default must still satisfy the FK; avoid creating a "junk parent" to bypass errors |

**No single option is always best.** For transaction history, `RESTRICT` or keeping the relationship is usually safer; for detail rows meaningless on their own, `CASCADE` can be right; for records able to stand independently, `SET NULL` can make sense.

### 3.1. `NO ACTION` and `RESTRICT` Are Not Completely Identical

In PostgreSQL, `NO ACTION` is the default. When a constraint is declared `DEFERRABLE` and deferred, a transaction can temporarily hold unsatisfied references as long as validity is restored before the final check point. `RESTRICT` does not allow deferring its delete restriction that way.

For instance, when restructuring references within a transaction, deferred constraint checking can occasionally help. Yet it is a conditional technique: never use "we'll fix it later" as an excuse to tolerate committed orphan data.

### 3.2. `ON UPDATE` Is a Separate Decision

`ON DELETE CASCADE` and `ON UPDATE CASCADE` are not the same operation:

- `ON DELETE` acts when the parent row **is deleted**.
- `ON UPDATE` acts when **the referenced key value** on the parent changes.
- Updating non-referenced columns (such as `orders.status`) normally **does not** trigger FK `ON UPDATE` actions.

Prefer stable primary keys, such as internal UUIDs unaffected by name/email changes. When a business code must be editable, it is usually better to edit a separate unique-constrained code column rather than mutating primary keys and updating every foreign key.

### 3.3. Visualizing Delete Action Outcomes

Suppose `Parent P1` has two children `C1`, `C2`:

```text
BEFORE:
P1
├── C1 (parent_id = P1)
└── C2 (parent_id = P1)

ON DELETE RESTRICT / NO ACTION:
DELETE P1 -> rejected while C1, C2 remain.

ON DELETE CASCADE:
DELETE P1 -> P1, C1, C2 are all logically deleted in the transaction.

ON DELETE SET NULL:
DELETE P1 -> P1 deleted; C1.parent_id and C2.parent_id = NULL.

ON DELETE SET DEFAULT:
DELETE P1 -> C1, C2 point to a valid default value.
```

This describes relational data behavior, **not** automatic cleanup of caches, attached files, search indexes, or external systems.

## 4. Designing DDL Around Each Relationship's Meaning

An illustrative PostgreSQL schema:

```sql
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    display_name TEXT NOT NULL,
    deactivated_at TIMESTAMPTZ
);

CREATE TABLE products (
    sku TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    discontinued_at TIMESTAMPTZ
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL
        REFERENCES customers(id) ON DELETE RESTRICT,
    status TEXT NOT NULL
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);

CREATE TABLE order_lines (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL
        REFERENCES orders(id) ON DELETE CASCADE,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    sku TEXT NOT NULL
        REFERENCES products(sku) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(19, 2) NOT NULL CHECK (unit_price >= 0),
    UNIQUE (order_id, line_no)
);

CREATE INDEX ix_orders_customer ON orders(customer_id);
CREATE INDEX ix_order_lines_order ON order_lines(order_id);
CREATE INDEX ix_order_lines_sku ON order_lines(sku);
```

Here:

- **Deleting a customer:** If orders remain, the FK on `orders.customer_id` blocks deletion. Account deactivation typically just sets `customers.deactivated_at`.
- **Deleting an order:** The FK on `order_lines.order_id` allows the database to delete lines via `CASCADE`; however, **the application must forbid unauthorized order deletions**, such as confirmed orders or records under retention holds.
- **Deleting a product:** If order lines still reference the SKU, the FK blocks deleting the product; set `discontinued_at` instead of deleting.
- **Changing product price:** Does not automatically alter `order_lines.unit_price`, since that holds the locked transaction snapshot.
- **Changing order status:** Updates only `orders.status`, not a "parent key update"; triggers no FK action.

Note that this is an **illustrative schema**, omitting full tenant authorization, legal rules, taxes, ledgers, and payment states. Do not use `ON DELETE CASCADE` on paid orders if doing so violates document-retention requirements; an alternative design uses `RESTRICT` on order lines too and enforces an explicit purge workflow.

### 4.1. Why Are Indexes Needed on Child-Table Foreign Keys?

PostgreSQL automatically creates indexes backing `PRIMARY KEY` and `UNIQUE`, yet **does not automatically create indexes for every foreign key column on referencing tables**.

When deleting a parent or updating a referenced key, the database must look up/process child rows. Without an appropriate index on the FK column, finding child rows can cause heavy I/O and degrade latency/locking on large tables.

Indexes `ix_orders_customer`, `ix_order_lines_order`, and `ix_order_lines_sku` support known access paths. Yet indexes also raise write overhead; validate against workloads using `EXPLAIN (ANALYZE, BUFFERS)` on realistic test data instead of indexing indiscriminately.

## 5. Lifecycles When **Updating** a Parent Record

Changing a field on a parent **does not automatically mean** updating all child records. Evaluate the nature of the modified field.

| Parent Change | What Should Children Do? | What Must Be Protected? |
|---|---|---|
| Customer changes display name | Historical orders usually stay unchanged; recipient snapshots can be kept separately | Do not corrupt locked historical records |
| Product changes live name/price | Already-placed order lines usually keep snapshot name/price | Do not recalculate old prices without basis |
| Draft order changes shipping address | Can update a field on `orders` or delivery snapshot | Transaction preserving business invariants |
| Order transitions `DRAFT → CONFIRMED` | Usually locks line editing; may emit event/outbox | No confirmed order with invalid line data |
| Parent changes referenced primary key | Consider `ON UPDATE CASCADE` or controlled migration | Do not break links; maintain atomicity |
| Parent changes permissions/tenant | Re-evaluate child permissions and all access paths | Never cross tenant boundaries |
| Parent is soft-deleted | Children may need hiding/edit locking, yet FKs do not handle this automatically | Prevent children from mutating under an inactive parent |

Key point: **FKs enforce only referential validity**; they do not know what `CONFIRMED`, `ACTIVE`, or `DELETED` mean. State-transition rules must live in application logic, appropriate constraints/triggers, or a dedicated state model.

### 5.1. Do Not Automatically Propagate Business Field Updates

In Java:

```java
order.setStatus(OrderStatus.CONFIRMED);
```

This does not imply every `OrderLine` must alter its price, SKU, or be deleted. An ORM may dirty-check and emit `UPDATE orders`; child foreign keys remain untouched.

If a business action spans multiple tables—such as confirming an order and creating inventory reservations—execute the SQL statements **in the same transaction**. `ON UPDATE CASCADE` does not replace business transaction coordination.

### 5.2. Editing a Child List: Add, Update, Remove, or Replace All?

An order-update payload might carry a list of lines:

```json
{
  "orderId": "86e26820-5031-4ef1-af3a-49841936ef79",
  "expectedVersion": 4,
  "lines": [
    {"id": "b6695238-21ac-42e1-bdb9-c50c5c2e68e5", "sku": "BOOK-01", "quantity": 3},
    {"id": null, "sku": "PEN-02", "quantity": 1}
  ]
}
```

Before writing, specify the **update contract**:

1. **PATCH:** Modify only the listed lines; omitted lines stay untouched.
2. **PUT/replace collection:** The submitted list represents the complete desired state; previously present lines omitted from the list may be deleted if business rules permit.
3. **Dedicated commands:** `AddLine`, `ChangeQuantity`, `RemoveLine` express each intent explicitly, avoiding confusion between "omitted" and "delete."

When using `replace collection`, distinguish existing line IDs, new lines, and removed lines; never blindly delete every line and re-insert them. Doing so loses IDs, audits, timestamps, shipment links, or triggers other constraint failures.

### 5.3. Decision Table When Replacing a Child List

| Child Line | In Existing Data? | In New Request? | Potentially Suitable Action |
|---|---|---|---|
| A | Yes | Yes, unchanged content | Leave untouched |
| B | Yes | Yes, different quantity | `UPDATE` with validation/versioning |
| C | Yes | No (under replace contract) | `DELETE` or mark removed per lifecycle |
| D | No | Yes | `INSERT` after checking permissions and unique keys |

Every operation mutating an aggregate must execute in an appropriate transaction with concurrent-update protection. **Omitting an element in JSON does not mean delete** if the contract is PATCH.

## 6. Lifecycles When **Deleting** a Parent Record

### 6.1. Hard Delete and Soft Delete Are Not Equivalent

**Hard delete** removes the row from the table's logical dataset:

```sql
DELETE FROM orders WHERE id = :order_id;
```

Under the schema above, the database can delete `order_lines` via `ON DELETE CASCADE`, while `orders` deletion fails if other relationships hold blocking FKs.

**Soft delete** merely marks a record inactive:

```sql
UPDATE orders
SET deleted_at = now(),
    updated_at = now()
WHERE id = :order_id
  AND status = 'DRAFT'
  AND deleted_at IS NULL;
```

With soft delete, the `orders` row still exists; `ON DELETE CASCADE` **does not run**. `order_lines` rows still exist and remain queryable via SQL unless properly filtered. If children should be hidden, locked against edits, or scheduled for purge, implement those behaviors explicitly.

**Soft delete is not complete data erasure**: payloads may still sit in the database, caches, search indexes, logs, replicas, and backups. Retention/erasure policies must define when and where physical purging occurs.

### 6.2. Not Every Parent Should Be Hard-Deleted

| Parent State | Usually Safer Action | Why |
|---|---|---|
| Unused draft order | Can allow deleting along with draft lines | Child lines have no independent value |
| Confirmed/paid order | Business cancellation, refund, or archival instead of immediate deletion | Reconciliation history and retention duties needed |
| Customer with historical orders | Deactivate account, restrict access, handle PII per policy | Orders should not vanish with the account |
| Product previously ordered | Discontinue, do not delete SKU still referenced | Preserves historical transactions |
| Record under legal hold | Suspend purging within approved scope | Must honor valid preservation orders |
| Attachments on a draft order | Delete via workflow once metadata is gone | DB and object storage do not share one transaction |

API "delete" semantics should be distinguished from "business cancellation" and "hiding from view." A `DELETE /orders/{id}` endpoint should not blindly erase financial history when the real business need is "cancel order."

### 6.3. Decision Flowchart When Deleting a Parent

```mermaid
flowchart TD
    A["Parent delete request"]
    B{"Authorized and\nright tenant?"}
    C{"Retention duty,\nlegal hold, or finalized tx?"}
    D{"Children strictly belong\nto parent lifecycle?"}
    E["Soft delete / deactivate\nor reject hard delete"]
    F["Hard delete parent + children\nin one transaction"]
    G["Keep children / detach links\nif rules permit"]
    H["Emit event / cleanup\nvia outbox or job"]
    X["Deny access"]

    A --> B
    B -->|No| X
    B -->|Yes| C
    C -->|Yes| E
    C -->|No| D
    D -->|Yes| F
    D -->|No| G
    E --> H
    F --> H
    G --> H
```

This diagram is a decision guide, not a complete legal state machine. Even if children are owned by the parent yet **require separate historical retention**, ownership alone does not justify immediate physical deletion.

## 7. JPA: `cascade` and `orphanRemoval` Differ

At the Java layer, JPA provides entity lifecycle mechanisms. Keep them distinct from database foreign keys.

### 7.1. Common Mechanisms

- `CascadeType.PERSIST`: When persisting the parent, configured associated entities can be persisted too.
- `CascadeType.MERGE`: Propagates merge from parent to associated entities.
- `CascadeType.REMOVE`: When removing the parent, removal propagates to mapped child entities.
- `CascadeType.REFRESH` and `DETACH`: Propagates those respective operations.
- `CascadeType.ALL`: Encompasses all cascade types above.
- `orphanRemoval = true`: On suitable `@OneToOne`/`@OneToMany` associations, a child entity removed from the owning relationship can be scheduled for deletion when synchronizing the persistence context.

**Key differences:**

- `CascadeType.REMOVE` acts **when deleting the parent**.
- `orphanRemoval = true` acts **when removing a child from the owning association**; removing the parent can also remove children per JPA rules.
- `ON DELETE CASCADE` is **database behavior when executing a delete statement**.
- They can coexist, yet are not synonymous and differ in emitted SQL, entity callbacks, cache effects, and execution timing.

### 7.2. Mapping Orders and Order Lines in JPA

Example using Jakarta Persistence with dedicated IDs on order lines:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.*;

@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    @OneToMany(
        mappedBy = "order",
        cascade = {CascadeType.PERSIST, CascadeType.MERGE},
        orphanRemoval = true
    )
    private List<OrderLineEntity> lines = new ArrayList<>();

    protected OrderEntity() {}

    public void addLine(OrderLineEntity line) {
        Objects.requireNonNull(line);
        if (lines.contains(line)) {
            return;
        }
        lines.add(line);
        line.assignOrder(this);
    }

    public boolean removeLine(UUID lineId) {
        Iterator<OrderLineEntity> it = lines.iterator();
        while (it.hasNext()) {
            OrderLineEntity line = it.next();
            if (line.getId().equals(lineId)) {
                it.remove();
                line.assignOrder(null);
                return true;
            }
        }
        return false;
    }
}

@Entity
@Table(name = "order_lines")
public class OrderLineEntity {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private OrderEntity order;

    @Column(name = "line_no", nullable = false)
    private int lineNo;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal unitPrice;

    protected OrderLineEntity() {}

    public UUID getId() { return id; }

    void assignOrder(OrderEntity order) {
        this.order = order;
    }
}
```

This pattern illustrates keeping **both sides of a Java relationship** synchronized; it is not a complete production entity (domain constructors, validation, finalized-state guards, and ID initialization must be added). On a **managed** entity, removing a line from `lines` with `orphanRemoval = true` causes the ORM to issue a `DELETE` for that row on flush.

**Implementation warning:** In bidirectional mappings, the FK-owning side is `OrderLineEntity.order`; mutating only the inverse collection without syncing the owning side leaves object state inconsistent. Use helper methods and consistent configuration when removing children. Never move an entity treated as an "orphan" to another parent expecting orphan-removal to act as a safe reparenting operation; model relationship transfers as an explicit use case.

### 7.3. `orphanRemoval` Is Not Appropriate for All Children

If `OrderLine` is a financial record that must never be deleted once an order is confirmed, `orphanRemoval = true` becomes very dangerous if code allows `removeLine` in any state.

Always **validate parent state, permissions, and business constraints** before modifying collections. ORM annotations do not know that a `CONFIRMED` order must be contractually immutable.

In a **many-to-many** association between `User` and `Group`, removing a user from a group typically deletes only the join-table row. Never configure `CascadeType.REMOVE` from `User` to `Group` and accidentally delete groups shared with other users.

### 7.4. Does Parent `@Version` Increment Automatically When Editing Children?

Do not assume every child-collection edit automatically increments the parent's `@Version` identically across all ORM providers or mappings. Depending on ownership and update mechanics, parent version may not increment when only child rows change.

If the business treats **an order and its lines** as a single aggregate needing a shared optimistic lock, choose an explicit mechanism:

- Lock the parent using an appropriate mode like `OPTIMISTIC_FORCE_INCREMENT` in JPA, verifying provider support.
- Or execute `UPDATE orders SET version = version + 1 WHERE id = ? AND version = ?` before modifying children within the same transaction.
- Or maintain versions/constraints directly on child rows if they have independent lifecycles.

Most importantly, **every write path must follow the same concurrency protocol**, including batch jobs and SQL executed outside the ORM.

### 7.5. JPA Cascade Does Not Replace Database Behavior

A direct SQL delete statement:

```sql
DELETE FROM orders WHERE id = :order_id;
```

bypasses JPA's entity lifecycle callbacks and `CascadeType.REMOVE`. If the FK has `ON DELETE CASCADE`, the database still deletes child rows. Likewise, bulk JPQL `DELETE` statements do not behave identically to calling `entityManager.remove(entity)` on each entity.

This affects:

- Entity-layer callbacks and auditing.
- Persistence contexts or second-level caches that may hold stale objects.
- Business events if emitted solely from JPA callbacks.
- Flush/commit timing and constraint exceptions.

Never rely on entity callbacks to cover all deletion paths; for critical integrations, use a **same-transaction outbox** or appropriate DB-level auditing and test direct write paths.

## 8. JDBC Example: Safely Deleting a Draft Order Child

Consider the use case **removing one line from a draft order**. Requirements:

1. Only an authorized owner may edit the order.
2. The order must be in `DRAFT` status and not soft-deleted.
3. The client supplies `expectedVersion` to prevent overwriting concurrent changes.
4. The target line must **belong to that exact order**; never delete another order's line.
5. A draft order must retain at least one line after the update (an illustrative rule).
6. All steps commit or roll back together.

User/tenant authorization is assumed checked prior to calling **and must be re-enforced at the data boundary if it is a security invariant**, never relying solely on client input.

### 8.1. SQL Workflow

```sql
BEGIN;

-- Step 1: logically lock the aggregate via optimistic version and update parent.
UPDATE orders
SET version = version + 1,
    updated_at = now()
WHERE id = :order_id
  AND version = :expected_version
  AND status = 'DRAFT'
  AND deleted_at IS NULL;

-- If affected row count != 1: ROLLBACK, return conflict / not editable.

-- Step 2: delete the exact child belonging to this parent.
DELETE FROM order_lines
WHERE id = :line_id AND order_id = :order_id;

-- If affected row count != 1: ROLLBACK.

-- Step 3: if business rules forbid empty orders, verify:
SELECT count(*)
FROM order_lines
WHERE order_id = :order_id;

-- If count = 0: ROLLBACK.
COMMIT;
```

This pattern assumes all code editing lines **follows the rule of updating/locking the parent row first**. In PostgreSQL, updating `orders` holds a row lock until transaction end, serializing aggregate edits across cooperating writers.

If any direct write path touches `order_lines` without locking the parent, parent versioning cannot protect against all races. Fix the architecture, add constraints/triggers, or apply corresponding isolation/locking. Counting rows inside a transaction alone does not guard multi-row invariants without coordinated concurrency control.

### 8.2. Java JDBC Pattern with Explicit Transactions

```java
import javax.sql.DataSource;
import java.sql.*;
import java.util.UUID;

public final class DraftOrderEditor {
    private final DataSource dataSource;

    public DraftOrderEditor(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void removeLine(
            UUID orderId, UUID lineId, long expectedVersion)
            throws SQLException {
        if (orderId == null || lineId == null || expectedVersion < 0) {
            throw new IllegalArgumentException("Invalid request");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                int changed;
                try (PreparedStatement ps = connection.prepareStatement("""
                    UPDATE orders
                    SET version = version + 1, updated_at = now()
                    WHERE id = ?
                      AND version = ?
                      AND status = 'DRAFT'
                      AND deleted_at IS NULL
                    """)) {
                    ps.setObject(1, orderId);
                    ps.setLong(2, expectedVersion);
                    changed = ps.executeUpdate();
                }

                if (changed != 1) {
                    throw new IllegalStateException(
                        "Order changed or is not editable");
                }

                int removed;
                try (PreparedStatement ps = connection.prepareStatement("""
                    DELETE FROM order_lines
                    WHERE id = ? AND order_id = ?
                    """)) {
                    ps.setObject(1, lineId);
                    ps.setObject(2, orderId);
                    removed = ps.executeUpdate();
                }

                if (removed != 1) {
                    throw new IllegalArgumentException(
                        "Line not found in requested order");
                }

                long remaining;
                try (PreparedStatement ps = connection.prepareStatement("""
                    SELECT count(*) FROM order_lines WHERE order_id = ?
                    """)) {
                    ps.setObject(1, orderId);
                    try (ResultSet rs = ps.executeQuery()) {
                        rs.next();
                        remaining = rs.getLong(1);
                    }
                }

                if (remaining == 0) {
                    throw new IllegalStateException(
                        "Draft order must have at least one line");
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

The code illustrates PostgreSQL/JDBC and Java with text blocks. Real systems also need tenant/user authorization on write paths, full constraints, HTTP error mapping, idempotency, deadlock/timeout handling, and event emission when orders change.

If `commit()` fails due to connection loss, the outcome is **unknown**: never claim "the line was not deleted" merely because the client saw a timeout. Retries must re-read state/version and use a stable command ID if strong idempotency is required.

### 8.3. Attempting to Modify Another Parent's Child

A request sends `orderId=A` with a `lineId` belonging to `orderId=B`. `DELETE ... WHERE id = ? AND order_id = ?` affects **0 rows**, and the transaction rolls back A's version increment too. That guards against logic bugs and cross-resource access risks.

In multi-tenant systems, filtering by `order_id` alone is **insufficient** when IDs can be guessed or authorization lives in another layer. Add tenant/owner predicates or design composite keys/constraints ensuring every row stays within the right tenant.

## 9. Deleting Parents: When to Let Database Cascade vs. Explicit Deletion

### 9.1. Cascading Delete in One Transaction

With `order_lines.order_id REFERENCES orders(id) ON DELETE CASCADE`:

```sql
BEGIN;
DELETE FROM orders
WHERE id = :order_id
  AND status = 'DRAFT'
  AND deleted_at IS NULL;
-- Verify exactly 1 row deleted.
COMMIT;
```

The database automatically deletes referencing `order_lines` when deleting the parent. If the transaction rolls back, uncommitted deletes roll back too. This works well when **every child is eligible for deletion alongside the parent**.

Yet a SQL condition checking only `status = 'DRAFT'` does not verify access permissions or legal holds. Real systems need authorization checks, locks, retention policies, and other guards before permitting deletion.

### 9.2. Explicit Multi-Step Deletion When Business Duties Apply

If deleting an order requires:

- Writing minimal audit data.
- Creating a deletion event for search indexes/caches.
- Releasing inventory reservations.
- Cancelling in-flight jobs processing the order.
- Checking whether child records carry legal holds.

Then **cascade alone is insufficient**. A service must orchestrate business rules inside an appropriate transaction alongside a stateful workflow for side effects outside the database.

Note that "releasing inventory" is not always just incrementing `stock.available`: use idempotency keys, verify the reservation is genuinely still active, and protect concurrent updates. Never refund inventory on every user delete click if the stock deduction was already reversed by an earlier step.

### 9.3. When Is `SET NULL` Appropriate?

For example, a `support_ticket` can be assigned to an agent; when the agent leaves the company, the ticket persists awaiting reassignment:

```sql
CREATE TABLE support_agents (
    id UUID PRIMARY KEY,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE support_tickets (
    id UUID PRIMARY KEY,
    assigned_agent_id UUID
        REFERENCES support_agents(id) ON DELETE SET NULL,
    status TEXT NOT NULL
);
```

Deleting an agent sets `assigned_agent_id` to `NULL` if deleting the agent is allowed and no other references block it. Decide whether tickets **may be unassigned**, whether prior agents require auditing, and how reassignment works.

If ticket history must show everyone who ever handled it, store a **separate event/history table** with proper retention and permissions. `SET NULL` on the current column clears the current link; it does not preserve history.

### 9.4. `SET DEFAULT` Requires a Genuinely Valid Target

A definition like:

```sql
owner_id UUID NOT NULL DEFAULT '00000000-0000-0000-0000-000000000001'
    REFERENCES owners(id) ON DELETE SET DEFAULT
```

only works properly if that default owner row exists and transferring ownership to it is valid. Inventing a "default owner" just to dodge referential integrity can inadvertently grant wrong access or leave data without an accountable owner. In many domains, `RESTRICT` plus controlled reassignment is better.

## 10. Many-to-Many: Delete the Link, Not the Other Entity

A user can belong to many groups, and a group has many members:

```sql
CREATE TABLE app_users (
    id UUID PRIMARY KEY
);

CREATE TABLE user_groups (
    id UUID PRIMARY KEY
);

CREATE TABLE memberships (
    user_id UUID NOT NULL
        REFERENCES app_users(id) ON DELETE CASCADE,
    group_id UUID NOT NULL
        REFERENCES user_groups(id) ON DELETE CASCADE,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, group_id)
);
```

Deleting a user deletes that user's `memberships` rows. **The groups remain intact.** Deleting a group deletes that group's membership rows; users are not deleted.

If the business action is simply "leave group," the right operation is:

```sql
DELETE FROM memberships
WHERE user_id = :user_id
  AND group_id = :group_id;
```

Never call `entityManager.remove(group)` or configure `CascadeType.REMOVE` from `User` to `Group`. Mapping `@ManyToMany(cascade = CascadeType.ALL)` easily wipes out entities shared across many users.

If the link row holds status, roles, permissions, and history, model it as a dedicated **`Membership` entity with its own lifecycle**, not a hidden join table.

## 11. Reparenting: Moving a Child Record to Another Parent

Not every relationship change is an add or delete. A task can move from project A to project B; a document can move folders.

Technical statement:

```sql
UPDATE tasks
SET project_id = :new_project_id
WHERE id = :task_id
  AND project_id = :old_project_id;
```

Yet the business questions include:

- Is the child **permitted to move** once completed or locked?
- Are user permissions checked on the old parent, new parent, and child?
- Do both parents belong to the same tenant?
- Does sequence/ordering in the new parent collide with any unique constraint?
- If the child contributes to aggregate totals/counters on old and new parents, are both updates in the same transaction?
- Must audit/history record who moved it, when, and why?

If the child is an *owned* value lacking independent identity, moving parents may be disallowed; a **"copy to create a new child"** use case may be cleaner than reparenting.

### 11.1. Avoiding Cross-Tenant Reparenting Bugs

Suppose each project and task belongs to a tenant. An FK on `project_id` alone proves the project exists, yet **does not prove task and project share the same tenant**.

Add a composite FK:

```sql
CREATE TABLE tenant_projects (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE tenant_tasks (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    project_id UUID NOT NULL,
    title TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES tenant_projects(tenant_id, id)
        ON DELETE RESTRICT
);
```

The composite FK enforces "tasks only point to projects within the same tenant" in the database. Still authenticate/authorize the caller in the application; FKs do not replace authorization.

## 12. Concurrency: Adding a Child While the Parent Is Being Deleted

A common mistake is using a **read-then-act** sequence:

1. Transaction A reads `orders.status = 'DRAFT'`.
2. Transaction B soft-deletes or deletes the order.
3. A inserts `order_lines` because it saw the order active earlier.

### 12.1. What Does a Foreign Key Protect?

When the parent is **hard-deleted** and another transaction inserts a new FK child, the database uses locking/checking to prevent committing an orphan reference. One operation waits, fails, or serializes cleanly depending on isolation and timing.

However, FKs **do not protect soft-delete state**. The parent row still exists, so A can insert a child under an order whose `deleted_at IS NOT NULL` if the application checked status beforehand.

### 12.2. A Safe Coordination Protocol

For operations modifying an aggregate:

1. Start a transaction.
2. Lock or conditionally update the parent row at the authoritative store.
3. Verify the status still permits modification.
4. Insert/update/delete children in **the same transaction**.
5. Commit before returning success.

PostgreSQL example:

```sql
BEGIN;

SELECT id, status
FROM orders
WHERE id = :order_id
  AND deleted_at IS NULL
FOR UPDATE;

-- If not found, or status no longer allows editing: ROLLBACK.
INSERT INTO order_lines
    (id, order_id, line_no, sku, quantity, unit_price)
VALUES
    (:line_id, :order_id, :line_no, :sku, :quantity, :price);

COMMIT;
```

As long as every child writer locks the parent row first and soft-delete transactions also lock/update the same parent row, the two operations coordinate cleanly. Under high concurrency, optimistic versioning or suitable locking can be used; what matters is **enforcing the same protocol across all write paths**.

Note that `SELECT ... FOR UPDATE` and `DELETE` can cause lock waits and deadlocks if multiple tables are locked in inconsistent orders. Keep transactions short and standardize lock ordering.

## 13. Updating or Deleting Parents in a Multi-Level Tree

Consider a hierarchy like:

```text
Organization
  └─ Project
      └─ Task
          └─ Comment
              └─ AttachmentMetadata
```

If every FK uses `ON DELETE CASCADE`, a single `DELETE organization` can trigger deleting an enormous number of records.

**Risks:**

- One mistaken command or missing tenant filter wipes out massive amounts of data.
- Mass deletions generate heavy I/O, WAL, lock contention, and latency spikes.
- Certain subtrees hold data requiring separate retention, such as audit logs or legal documents.
- Object files in external storage are not deleted within the database transaction; metadata vanishes while files linger.
- Requires permission checks and feasibility of recovery after accidental deletion.

### 13.1. Choosing Cascade Boundaries Deliberately

You might allow `Project → Task` cascade **only** for disposable draft projects without retention duties, or use `RESTRICT` to enforce an approved staged purge workflow.

Another strategy is:

- Mark the parent `DELETING` inside a transaction.
- Block new child creation via status rules and locks.
- Clean up child types in dependency order, in retryable batches.
- Clean up data outside the DB via idempotent events/jobs.
- Finally delete the parent once all preconditions are satisfied.

**Trade-off:** A multi-transaction workflow is not a single ACID delete; intermediate states and reconciliation checks are needed so the system never serves half-old, half-new state.

### 13.2. Cycles and Multiple Cascade Paths

When data contains reference cycles or multiple FKs converging across different paths, delete ordering, deferrable constraints, cascades, and triggers can become complex. Analyze cycles and break them deliberately with `SET NULL`/`RESTRICT`, or perform explicit ordered deletion.

Never slap cascade onto every FK merely to silence delete errors. An FK error is often **a signal that the system is trying to delete data that is still in use**.

## 14. Historical Data, Auditing, and Retention Policies

Parent–child relationships often follow two very different timelines:

- **Business lifecycle:** Order moves from `DRAFT` to `CONFIRMED`, then `CANCELLED`.
- **Storage lifecycle:** Record active, archived, eligible for purge, deleted per policy.

A line item in a draft order may be deletable; the exact same line item after confirmation becomes an auditable record that must be kept. A design relying purely on `ON DELETE CASCADE` cannot distinguish these two states on its own.

### 14.1. Aggregate Soft Delete

When soft-deleting an order, you may retain lines while ensuring every user-facing query prevents exposing or modifying soft-deleted orders:

```sql
SELECT l.*
FROM order_lines AS l
JOIN orders AS o ON o.id = l.order_id
WHERE o.id = :order_id
  AND o.deleted_at IS NULL;
```

Do not add the filter to just one endpoint and assume the system is safe. Reporting queries, exports, background jobs, `line_id` lookup APIs, and caches all need corresponding rules.

### 14.2. Retention and Legal Holds

A delete request may need to be deferred because:

- Financial records or contracts are within mandatory retention windows.
- An order is under dispute or valid investigation.
- A child record carries a different retention duty than its parent.
- The system received a legal hold and must halt purging.

In such cases, never rely solely on foreign keys or cascades to decide deletion. Purge workflows must check hold flags and authoritative constraints **before deleting**; releasing a hold requires its own controlled process.

**Do not confuse hard deletion in the primary table with erasing every copy:** data may remain in caches, search indexes, read replicas, logs, backups, and object storage on their respective schedules. Define execution scope and reconciliation windows explicitly.

### 14.3. Auditing and Transactional Outbox

If order deletion must notify a search engine:

1. Inside the same DB transaction, execute the valid update/delete and insert an `outbox` row describing the event.
2. Commit the transaction.
3. A publisher reads committed outbox rows and emits events.
4. Consumers update/remove read models, handling duplicate events via ID or version.
5. Reconcile backlogged events and manage retention of the outbox table itself.

```mermaid
sequenceDiagram
    participant A as Java service
    participant D as Primary DB
    participant W as Outbox worker
    participant S as Search/Cache

    A->>D: BEGIN; validate delete
    A->>D: Delete/update parent and children
    A->>D: INSERT outbox event
    A->>D: COMMIT
    D-->>A: Commit success
    W->>D: Read committed outbox
    D-->>W: ParentDeleted event
    W->>S: Remove derived records
    S-->>W: Ack
    W->>D: Mark event delivered
```

If the database commits but the publisher crashes, the event stays in the outbox for redelivery. If delivery succeeds before the publisher records acknowledgment, the event can be delivered twice. **Outbox does not provide exactly-once delivery on its own**; consumers must be idempotent.

Audit logs need **their own purpose and retention period**; avoid copying full sensitive payloads of deleted records into audit logs and keeping them indefinitely.

## 15. Concurrent Updates, Locks, and Isolation

Atomicity and relational correctness require coordinating multiple layers:

| Mechanism | What It Protects | What It Does Not Protect On Its Own |
|---|---|---|
| `FOREIGN KEY` | Child cannot reference a non-existent parent while constraint is active | Soft-deleted parent, business permissions |
| `UNIQUE` | No duplicate keys or attribute tuples | Valid parent state transitions |
| `CHECK` | Row-local conditions, e.g., positive quantity | Multi-row aggregate invariants |
| Single DB transaction | All-or-nothing across participating SQL ops | Emails, brokers, object storage outside DB |
| `SELECT ... FOR UPDATE` | Serializes writers touching the locked row | Non-cooperating writers, permission bugs |
| Optimistic version | Detects updates built on a stale version | Write paths ignoring version, unguarded multi-row invariants |
| `SERIALIZABLE` | Semantics equivalent to a serial schedule per DBMS guarantees | Any external side effects; requires retry on serialization failure |

For example, if two admins edit all lines of an order concurrently, both starting from `version = 8`, only one `UPDATE orders WHERE version = 8` succeeds. The other must re-read and decide appropriately.

If both edit `order_lines` directly without updating/locking the parent, parent versioning does nothing. Isolation levels like `READ COMMITTED` do not automatically prevent multi-row **write skew** either; design for the specific invariants.

## 16. Performance and Operations When Parent–Child Lifecycles Change

### 16.1. Deleting a Parent with Many Children

If a parent has millions of children, a cascading `DELETE parent` can:

- Generate massive undo/redo/WAL log volume.
- Hold locks for long durations, blocking and deadlocking other transactions.
- Fire numerous triggers/constraints and index updates.
- Lag replicas or prolong vacuum cycles.
- Cause application timeouts while the DB keeps working or leaves commit status ambiguous.

Solutions depend on invariants:

- Block new child creation using a `DELETING` status and write protocol.
- Delete in idempotent locked batches if the domain tolerates intermediate states.
- Use partitions for data sharing identical retention terms, **only** when every row in the partition is eligible for deletion.
- Archive prior to purging if data must be kept.
- Monitor lock waits, overdue child cleanup counts, transaction duration, and replication lag.

Never trigger multi-million-row purges synchronously inside a short-timeout HTTP request.

### 16.2. N+1 Queries and JPA Collection Loading

When deleting a parent via ORM, depending on mappings, the provider might load the full collection and issue individual `DELETE` statements per child, whereas a DB cascade handles one parent delete efficiently. Yet DB cascade **skips** ORM callbacks and can leave stale entities in persistence contexts.

Benchmark empirically: SQL count, latency, lock time, cache behavior, and auditing. If choosing bulk deletes, explicitly design event/cleanup emission so crucial side effects are not dropped.

### 16.3. Indexes, Partitioning, and Locks

An index on `child.parent_id` is usually needed for FK checks and child lookups. In multi-tenant systems, a composite index `(tenant_id, parent_id)` may be warranted. Choose indexes based on query predicates, data distribution, write cost, and benchmarks.

Never keep a database transaction open while calling external APIs, sending emails, or waiting on user confirmation. Coordinate external actions after commit via durable workflows.

## 17. Testing Parent–Child Lifecycles

A test suite should cover **updates**, **deletes**, **concurrency**, **authorization**, **rollbacks**, and **recovery**.

| Scenario | Setup | What to Verify |
|---|---|---|
| Delete parent with `RESTRICT` FK | Parent has independent children | Deletion rejected; no children lost |
| Delete parent with `CASCADE` | Eligible draft order with multiple lines | Parent and related lines vanish together after commit |
| `CASCADE` followed by rollback | Delete parent in transaction, then trigger error | Both parent and children still exist |
| `SET NULL` | Child permitted without parent | Parent gone, child remains with null FK |
| Soft-delete parent | Set `deleted_at` | Children not physically deleted; queries and edit rules enforce behavior |
| Remove child from JPA collection | Managed parent, `orphanRemoval=true` | After flush/commit, child deleted per mapping; verify in fresh context |
| Remove child without orphan removal | Mapping without orphan removal | Do not assume row deleted; verify actual FK/mapping behavior |
| Two writers edit lines | Same `expectedVersion`, different edits | One transaction detects conflict, preventing lost update |
| Add child while deleting parent | Run two concurrent transactions | Zero orphans; soft-deleted parent rejects new children |
| Request targets another parent's child | Pass order B's `lineId` in order A's request | Order B's child untouched; order A's transaction rolls back |
| Delete one side of many-to-many | User leaves group | Only membership row deleted; group and user remain |
| Data under legal hold | Parent/child past retention yet held | Purge blocked within approved scope |
| Cache/index lag | Primary commits delete, worker lagging | Clear lag bounds and retry/reindex recovery |
| Restore old backup | Backup contains parent/child deleted later | Reapply required delete decisions before serving |

### 17.1. Verifying in a New Connection or Persistence Context

After calling `entityManager.remove(parent)` or `order.getLines().remove(...)`, reading within **the same persistence context** can reflect managed in-memory objects without proving commit succeeded.

To test persistence genuinely, query from a fresh transaction/connection after commit. For rollbacks, verify both parent and child rows retain their previously committed state.

### 17.2. Conceptual Assertion Example

```java
@Test
void removingDraftOrderRemovesOwnedLines() {
    UUID orderId = fixtures.createDraftOrderWithTwoLines();

    orderService.deleteDraft(orderId);

    // Verification queries run after commit via a fresh context/connection.
    assertFalse(orderQueries.exists(orderId));
    assertEquals(0L, lineQueries.countByOrder(orderId));
}

@Test
void deletingCustomerWithOrdersIsRejected() {
    UUID customerId = fixtures.createCustomerWithConfirmedOrder();

    assertThrows(RuntimeException.class,
        () -> customerService.hardDelete(customerId));

    assertTrue(customerQueries.exists(customerId));
    assertEquals(1L, orderQueries.countByCustomer(customerId));
}
```

These are test templates requiring implemented fixtures, services, and query helpers. If `customerService` chooses deactivation instead of hard delete, test that exact contract rather than always expecting an FK violation.

## 18. Common Mistakes

**"If there's `@OneToMany`, deleting the parent should delete the children."** Mappings describe structural relationships, not retention duties or independent child identity.

**"`CascadeType.REMOVE` and `ON DELETE CASCADE` are the same thing."** One is ORM lifecycle behavior, the other is a database FK constraint. Native/bulk deletes, callbacks, and cache behavior differ.

**"Removing a child from a `List` deletes it from the database."** Without orphan removal or explicit persistence writes, removing a Java list element may leave the database row intact; in bidirectional mappings, update the owning side too.

**"Soft-deleting a parent triggers `ON DELETE CASCADE`."** Without a physical `DELETE` on the parent row, FK cascades do not run.

**"Deleting a customer must delete all their orders."** Orders can be historical records requiring retention; explicitly define deactivation, anonymization, and retention instead of tree-wide deletion.

**"`ON DELETE SET NULL` automatically remembers the old parent."** It only clears the current FK; retaining history requires separate audit or assignment-history records.

**"Parent version automatically protects every child edit."** If any child write path skips checking/locking the parent, races and lost updates still happen.

**"Foreign keys protect tenant permissions too."** Simple FKs only check parent existence; tenant composite keys and service-layer authorization are needed.

**"Database cascade cleans up files, caches, search, and backups."** Only affected database rows covered by FKs are touched; external stores have separate lifecycles and sync mechanisms.

**"A successful delete means easy recovery."** Hard deletes can ripple across tables, logs, and backups; establish recovery policies and assess consequences before allowing them.

## 19. Practice Exercises

### Exercise A — Choosing Foreign Key Actions

Given these relationships:

1. `Invoice → InvoiceLine`: issued invoices must stay intact.
2. `DraftForm → DraftField`: fields have no meaning after deleting a draft form.
3. `SupportTicket → AssignedAgent`: tickets may be unassigned.
4. `Product → OrderLine`: confirmed orders must keep product history.
5. `User ↔ Group`: many-to-many membership.

Choose `RESTRICT`, `CASCADE`, `SET NULL`, or another business workflow. Explain not just structurally, but also regarding lifecycle, retention, and recoverability.

### Exercise B — PATCH vs. Replace Collection

A draft order has three lines: A, B, C. The client sends a list containing only A (updated quantity) and D (new). Describe the two different outcomes if the API defines this as:

- PATCH: update only listed lines.
- Replace: the list is the full desired state.

Add `expectedVersion` and specify how to handle the case where line C was edited by another process before the client submitted.

### Exercise C — Race Between Soft Delete and Child Insertion

One transaction sees an order is not deleted, then a second transaction sets `deleted_at`. The first transaction still inserts an `order_line` because the FK remains valid.

Design a parent-row locking or optimistic locking protocol to block this scenario, including when batch jobs write concurrently in the same system.

### Exercise D — Multi-Tenancy

Tenant A knows tenant B's `project_id` and tries creating a task pointing to that project. Design composite FK constraints and authorization checks that both reject cross-tenant references and avoid leaking information about tenant B.

### Exercise E — Deleting a Multi-Million-Row Tree

An organization has 10 million tasks and comments. Data has reached purge eligibility, except several projects are under legal hold.

Compare single-transaction cascading delete with a batched `DELETING` workflow. Design deletion blockers, execution ordering, cleanup events, backlog metrics, and crash-resume capability.

### Exercise F — Physically Deleted Yet Copies Remain

An order was deleted in PostgreSQL, yet the search index still returns it and its PDF file can still be downloaded. Identify which steps belong in the DB transaction, which need an outbox/worker, and how to verify deletion completion within policy bounds.

### Reasoning Guide

For each exercise, walk through:

1. **Who owns the child?** Does it have independent identity and meaning, or does it exist solely with the parent?
2. **Is the data finalized?** Are there business states, retention rules, or legal holds?
3. **What is the relationship action?** Delete child, keep child, detach FK, reparent, soft delete, or archive?
4. **Who enforces invariants?** Where do DB constraints, transactions, versions/locks, and authorization sit?
5. **How are systems outside the DB handled?** Caches, search, files, brokers, backups, and audits.
6. **How is the outcome verified?** Tests for commit/rollback, concurrency, performance, and recovery.

## 20. Pre-Deployment Checklist

1. Have **reference relationships** and **lifecycle ownership** been clearly separated for every FK?
2. For each parent, is behavior defined for **status updates, key updates, soft deletes, and hard deletes**?
3. Where `ON DELETE CASCADE` is used, is every child confirmed eligible for deletion, including historical data?
4. Do FKs using `SET NULL` allow nulls and make domain sense when detached from a parent?
5. Have child-side foreign keys and indexes been designed and measured against queries and workloads?
6. Do JPA mappings properly distinguish `cascade`, `orphanRemoval`, association owning side, and DB cascades?
7. Do collection-update APIs explicitly specify PATCH vs. replace, child IDs, validation, and deletion rules?
8. Are optimistic versions, locks, and all write paths coordinated to prevent child edits during parent deletion?
9. Do write operations verify tenant scope, edit permissions, and `child.parent_id` alignment?
10. For many-to-many links, do unlink operations avoid deleting shared entities?
11. Are retention policies, financial records, legal holds, and purge workflows decoupled from a user clicking "delete"?
12. Do outbox/worker mechanisms syncing external systems implement retries, idempotency, and reconciliation?
13. Do large deletions plan lock/WAL limits, batching, indexing, monitoring, and resumability?
14. Have rollbacks, concurrency, stale caches, backup restores, and multi-version schema changes been tested?

**Core principle:** A child record's lifecycle must be governed by **business semantics and ownership relationships**, then encoded via foreign keys, JPA mappings, and transactions. Cascade-delete only when children truly belong solely to the parent's existence; preserve or detach links when children carry independent value; and always account for concurrent updates, retention, access permissions, and copies outside the database.

# Preserving Referential Integrity on Insert, Update, or Delete

In **Data-Oriented Programming (DOP)**, values do not need to carry live objects with methods and pointers to every related object. We can represent an order as a record containing `customerId`, an order line with `sku`, while customers and products are managed in independent tables. This clarifies contracts, separates processing from storage, and works well for batch processing.

However, **splitting data across tables or component collections also creates the responsibility of protecting relationships between them**. Deleting a customer while leaving orders containing that `customerId` creates a *dangling reference*. Updating a product code without updating related order lines can cause reports to miss data or resolve the wrong product. A correct business function must preserve these invariants after every insert, update, or delete.

This lesson belongs to the **Data Relationships** chapter of the `DATA_ORIENTED_PROGRAMMING` module. The goal is understanding **referential integrity** across both business models and data layouts, keeping processing functions transparent, minimizing shared mutable state, and still providing a path to optimize for ECS, batch processing, and contiguous memory when needed.

After this lesson, you will be able to identify referential invariants, select delete and update policies, write transformations with explicit outcomes, use foreign keys and transactions to avoid invalid intermediate states, and test relationships under concurrent updates.

## 1. A Data Relationship Is Not Just an ID Field

Suppose there are three datasets:

| Dataset | Identifying Key | Outgoing References | Meaning |
| --- | --- | --- | --- |
| `Customers` | `customerId` | None in this example | A stably identified customer. |
| `Products` | `sku` | None in this example | A product with active or discontinued status. |
| `Orders` | `orderId` | `customerId` and `lines[].sku` | A customer's order, with lines pointing to products. |

Example:

```json
{
  "customers": [
    { "customerId": "KH-01", "name": "Mai" }
  ],
  "products": [
    { "sku": "BUT", "active": true },
    { "sku": "SACH", "active": true }
  ],
  "orders": [
    {
      "orderId": "DH-101",
      "customerId": "KH-01",
      "lines": [
        { "sku": "BUT", "quantity": 2 },
        { "sku": "SACH", "quantity": 1 }
      ]
    }
  ]
}
```

These **logical relationships** exist:

```mermaid
flowchart LR
    C["Customer KH-01"] -->|"referenced by Order"| O["Order DH-101"]
    O -->|"line 1: sku=BUT"| P["Product BUT"]
    O -->|"line 2: sku=SACH"| Q["Product SACH"]
```

Arrows in the diagram denote business relationships, not objects or memory pointers. A string `customerId` can be looked up in a hash map, database, or API. What matters is **key semantics**, not whether two objects sit near each other in memory.

### 1.1. Distinguish Identifiers from Storage Addresses

- **Business or stable identifiers** like `customerId` identify an entity under the contract.
- **Foreign keys** are attributes on a referencing record pointing to a key managed in another collection.
- **Array positions**, database row offsets, memory addresses, or buffer offsets are implementation details unless explicitly published as lifecycle-managed handles.
- **Display values** like customer names or product titles should not act as keys: they can collide and frequently change.

In *multi-tenant* applications, `customerId` may be unique only **within one tenant**. Then the true relationship key is the pair `(tenantId, customerId)`; joining on `customerId` alone can accidentally link data across tenants.

### 1.2. Write Invariants Before Writing CRUD

For a simple scope, define:

1. Each `orderId` identifies **at most one** order.
2. Each order has a `customerId` pointing to **an existing customer**.
3. Each order line has an `sku` pointing to **an existing product**, with `quantity` as a positive safe integer.
4. All reference codes must share the same comparison, normalization, and tenant-scope rules.
5. If a product is discontinued, historical orders must remain interpretable; new orders may be forbidden from referencing it.

Referential invariants can be written as:

\[
\forall o\in Orders,\quad o.customerId\in Keys(Customers)
\]

\[
\forall o\in Orders,\ \forall l\in o.lines,\quad l.sku\in Keys(Products)
\]

This states a requirement on **valid published state after a transaction**. Internal computation stages may construct temporary data, but an invariant-violating state must never be exposed externally or persisted durably.

## 2. What Must Inserts, Updates, and Deletes Protect?

### 2.1. Inserting Data

When inserting a new order:

- Verify `orderId` is not already in use.
- Verify the customer and all referenced `sku` values exist in the authoritative data version.
- Verify other constraints: quantities, units, product status, access permissions, and tenant scope.
- Ensure **no concurrent operation deletes or alters relationships between check and write**; checking beforehand with a separate query is usually insufficient.

If the customer does not exist yet and must be created alongside the order, both operations can execute within **one transaction**, or a multi-service workflow with pending states and compensation. Never fabricate a "blank" customer just to make a join succeed.

### 2.2. Updating Data

Updates come in several forms:

| Operation | Referential Risk | Approach |
| --- | --- | --- |
| Rename customer | Does not alter keys if `customerId` is stable | Update display value without changing ID. |
| Transfer order to another customer | New `customerId` might not exist | Validate new customer, permissions, and transfer policy. |
| Add product line to order | `sku` might not exist or be discontinued | Check product within the same consistency boundary. |
| Change product key `sku` | Many old order lines still point to old code | Prefer immutable IDs; if key edits are needed, use migrations or policy-driven `ON UPDATE`. |
| Change product price | Historical orders could recalculate at new price | Store applied unit price or price-list version on order documents. |
| Mark product discontinued | Old orders still point to existing product | Keep record; block only new references when required. |

A common design bug is updating a primary key directly on a parent record and "hoping" every reference somehow finds the new ID. **Stable IDs** greatly reduce cascading update needs.

### 2.3. Deleting Data

When a parent entity is still referenced, four common policies apply:

| Policy | When Deleting Parent | Suitable When | Caution |
| --- | --- | --- | --- |
| **RESTRICT / NO ACTION** | Reject deletion if dependent child rows exist | Historical orders cannot lose customer/product links | `RESTRICT` and `NO ACTION` differ in check timing across DBMSs. |
| **CASCADE** | Delete child rows along declared relationships | Child data truly depends on parent lifecycle, e.g., `OrderLine` of a purged canceled order | Cascading too deep; may wipe data meant for retention. |
| **SET NULL** | Set child foreign key to `NULL` | Relationship is genuinely optional, e.g., assigned agent leaves | Column must allow `NULL`, and business functions must handle "no target." |
| **Soft delete / archive** | Retain record, mark `archived/deletedAt` | History, auditing, or historical order lookups are required | Foreign key remains valid, yet business logic must distinguish "usable" from "present." |

Never pick `CASCADE` merely to silence foreign-key errors. **Each relationship edge has its own lifecycle policy**: deleting a draft order may delete its lines; discontinuing a product must not delete every historical order that ever bought it.

## 3. Relationships and Ownership Dictate Deletion Behavior

Distinguish clearly:

- **Reference relationship:** an order knows which customer placed it; the customer exists independently of the order.
- **Lifecycle-ownership relationship:** an order line has no meaning if its parent order is deleted.
- **Historical or audit relationship:** an issued invoice must retain necessary details even if referenced records are deactivated or renamed.

Design example:

```mermaid
flowchart TD
    C[Customer] -->|referenced by| O[Order]
    O -->|owns lines| L[OrderLine]
    P[Product] -->|referenced by| L
    O -->|may issue| I[Invoice immutable]
```

If deleting a draft order is allowed, its lines can be deleted too. However, an issued `Invoice` is a distinct business document: it may need to store a **snapshot of product name, unit price, tax, and totals**, not just a foreign key to a mutable `Product`. Hard-deleting historical data must obey applicable retention and legal policies, which cannot be inferred from a technical diagram alone.

## 4. Using Databases to Enforce Referential Integrity

In relational databases, **real foreign keys** and unique constraints block many bugs even under concurrent writers. Example common SQL syntax (adapt for your specific DBMS):

```sql
CREATE TABLE customers (
    customer_id VARCHAR(40) PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL
);

CREATE TABLE products (
    sku VARCHAR(40) PRIMARY KEY,
    active BOOLEAN NOT NULL
);

CREATE TABLE orders (
    order_id VARCHAR(40) PRIMARY KEY,
    customer_id VARCHAR(40) NOT NULL,
    FOREIGN KEY (customer_id)
      REFERENCES customers(customer_id)
      ON DELETE RESTRICT
      ON UPDATE RESTRICT
);

CREATE TABLE order_lines (
    order_id VARCHAR(40) NOT NULL,
    line_no INTEGER NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id)
      REFERENCES orders(order_id)
      ON DELETE CASCADE,
    FOREIGN KEY (sku)
      REFERENCES products(sku)
      ON DELETE RESTRICT
);
```

Meaning:

- `orders.customer_id` must point to an existing `customers.customer_id`.
- A line must belong to an existing order; when deleting an order under the appropriate policy, its lines delete alongside it.
- A product still referenced by an order line cannot be hard-deleted.
- Key `(order_id, line_no)` prevents duplicate line numbers within the same order.

DB constraints do not automatically check **every business rule**. For example, `active = false` does not violate a foreign key; forbidding new lines for discontinued products requires transaction/application logic handling concurrency conflicts. Nor should you assume all DBMSs allow, check, and defer constraints under identical rules.

### 4.1. Why "Read, Check, Then Write" Is Not Always Safe

Two concurrent transactions can hit a *time-of-check to time-of-use* race:

```text
T1: checks product BUT exists
T2: deletes or deactivates product BUT
T1: inserts order line referencing BUT
```

Without constraints or synchronization, T1 can write an invalid reference. **Foreign keys** block the corresponding existence violation in DBMSs enforcing them. Complex business rules like "only allow purchasing active products" require proper transaction isolation, locks, versions, or state checks; weak isolation levels do not automatically uphold all invariants.

### 4.2. Transactions and Published State

When creating an order with multiple lines, steps must be written atomically at the business level:

```sql
BEGIN;
INSERT INTO orders (order_id, customer_id)
VALUES ('DH-101', 'KH-01');

INSERT INTO order_lines (order_id, line_no, sku, quantity)
VALUES
  ('DH-101', 1, 'BUT', 2),
  ('DH-101', 2, 'SACH', 1);
COMMIT;
```

If any line violates a constraint, errors must be handled and the transaction rolled back without leaving a half-written order. Depending on the DBMS, clients may need to call `ROLLBACK` on error; the SQL above illustrates only the success path. If a workflow involves external systems like sending emails, use outbox/idempotency or another coordination pattern rather than expecting a database `COMMIT` to roll back an email.

## 5. Modeling with Separated Data and Functions

We can model a small relationship graph using `ReadonlyMap` and functions taking/returning state snapshots. This makes rules easy to test before wiring up a database or event system.

**Example scope:** data has already been decoded and validated at I/O boundaries, IDs are non-empty, and quantities are positive safe integers. Functions below re-verify rules directly tied to relationships. State is treated as a **single-owner-controlled snapshot**, not mutated externally during calls; `ReadonlyMap` is only a TypeScript constraint and does not freeze a `Map` at runtime.

### 5.1. Data Contracts and Error Codes

```ts
type Customer = Readonly<{
  id: string;
  name: string;
}>;

type Product = Readonly<{
  sku: string;
  active: boolean;
}>;

type Line = Readonly<{
  sku: string;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  lines: readonly Line[];
}>;

type State = Readonly<{
  version: number;
  customers: ReadonlyMap<string, Customer>;
  products: ReadonlyMap<string, Product>;
  orders: ReadonlyMap<string, Order>;
}>;

type ErrorCode =
  | "INVALID_INPUT"
  | "ALREADY_EXISTS"
  | "NOT_FOUND"
  | "INVALID_REFERENCE"
  | "REFERENCED"
  | "INACTIVE_PRODUCT"
  | "VERSION_CONFLICT";

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; code: ErrorCode; message: string }>;

function fail(code: ErrorCode, message: string):
    Readonly<{ ok: false; code: ErrorCode; message: string }> {
  return { ok: false, code, message };
}

function validId(id: string): boolean {
  return typeof id === "string" && id.trim().length > 0;
}
```

Keys `id` and `sku` serve as stable identifiers. Each new `State` increments `version`, though **incrementing a counter in a pure function is not real concurrency locking**. Under concurrent writes, storage layers must execute atomic *compare-and-swap* or transactional checks.

### 5.2. Adding an Order: Checking All References Before Publishing

```ts
function addOrder(state: State, order: Order): Result<State> {
  if (!validId(order.id) || !validId(order.customerId) ||
      !Array.isArray(order.lines) || order.lines.length === 0) {
    return fail("INVALID_INPUT", "Order missing ID, customer, or lines");
  }
  if (state.orders.has(order.id)) {
    return fail("ALREADY_EXISTS", "orderId already exists: " + order.id);
  }
  if (!state.customers.has(order.customerId)) {
    return fail("INVALID_REFERENCE", "Missing customerId: " + order.customerId);
  }

  const newLines: Line[] = [];
  for (const line of order.lines) {
    if (!validId(line.sku) || !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0) {
      return fail("INVALID_INPUT", "Invalid order line");
    }
    const product = state.products.get(line.sku);
    if (product === undefined) {
      return fail("INVALID_REFERENCE", "Missing sku: " + line.sku);
    }
    if (!product.active) {
      return fail("INACTIVE_PRODUCT", "Product discontinued: " + line.sku);
    }
    newLines.push({ sku: line.sku, quantity: line.quantity });
  }

  const nextOrders = new Map(state.orders);
  // Copy line list: do not retain caller-owned mutable reference.
  nextOrders.set(order.id, {
    id: order.id,
    customerId: order.customerId,
    lines: newLines,
  });
  return { ok: true, value: {
    ...state, version: state.version + 1, orders: nextOrders,
  } };
}
```

This function **does not mutate** `state.orders` or `order.lines`. If any reference is invalid, it returns an error without publishing a new snapshot. Under the order contract, copying lines avoids hidden aliasing with the caller's array; real systems must validate all values from JSON and establish ownership rules for source tables too.

### 5.3. Reassigning an Order: Edit Foreign Key, Keep Primary Key

```ts
function changeOrderCustomer(
  state: State,
  orderId: string,
  nextCustomerId: string,
): Result<State> {
  const order = state.orders.get(orderId);
  if (order === undefined) {
    return fail("NOT_FOUND", "Order not found: " + orderId);
  }
  if (!validId(nextCustomerId) ||
      !state.customers.has(nextCustomerId)) {
    return fail("INVALID_REFERENCE", "New customer does not exist");
  }
  if (order.customerId === nextCustomerId) {
    return { ok: true, value: state }; // No change; preserve version.
  }

  const nextOrders = new Map(state.orders);
  nextOrders.set(orderId, { ...order, customerId: nextCustomerId });
  return { ok: true, value: {
    ...state, version: state.version + 1, orders: nextOrders,
  } };
}
```

Here `orderId` remains untouched; only the customer-ownership link changes. Production apps may also enforce authorization, notifications, audit logs, or rules blocking changes to finalized orders. These are **additional invariants** to check before publishing updates.

### 5.4. Deleting a Product: Reject If Still Referenced

```ts
function removeProduct(state: State, sku: string): Result<State> {
  if (!state.products.has(sku)) {
    return fail("NOT_FOUND", "Product not found: " + sku);
  }
  for (const order of state.orders.values()) {
    if (order.lines.some(line => line.sku === sku)) {
      return fail("REFERENCED", "Product still referenced by order " + order.id);
    }
  }

  const nextProducts = new Map(state.products);
  nextProducts.delete(sku);
  return { ok: true, value: {
    ...state, version: state.version + 1, products: nextProducts,
  } };
}

function archiveProduct(state: State, sku: string): Result<State> {
  const product = state.products.get(sku);
  if (product === undefined) {
    return fail("NOT_FOUND", "Product not found: " + sku);
  }
  if (!product.active) return { ok: true, value: state };

  const nextProducts = new Map(state.products);
  nextProducts.set(sku, { ...product, active: false });
  return { ok: true, value: {
    ...state, version: state.version + 1, products: nextProducts,
  } };
}
```

`removeProduct` implements a **RESTRICT** policy: deletion is blocked while references remain. `archiveProduct` keeps the product so historical orders remain resolvable, while `addOrder` rejects new references to discontinued products.

Never treat soft delete as hiding data from every query automatically; reports and APIs must explicitly define whether archived records are included.

### 5.5. Deleting Orders Before Deleting a Customer: Ordering and Atomicity

```ts
function removeOrder(state: State, orderId: string): Result<State> {
  if (!state.orders.has(orderId)) {
    return fail("NOT_FOUND", "Order not found: " + orderId);
  }
  const nextOrders = new Map(state.orders);
  nextOrders.delete(orderId);
  return { ok: true, value: {
    ...state, version: state.version + 1, orders: nextOrders,
  } };
}

function removeCustomer(state: State, customerId: string): Result<State> {
  if (!state.customers.has(customerId)) {
    return fail("NOT_FOUND", "Customer not found: " + customerId);
  }
  for (const order of state.orders.values()) {
    if (order.customerId === customerId) {
      return fail("REFERENCED", "Customer still has order " + order.id);
    }
  }
  const nextCustomers = new Map(state.customers);
  nextCustomers.delete(customerId);
  return { ok: true, value: {
    ...state, version: state.version + 1, customers: nextCustomers,
  } };
}
```

Both separate operations can be chained on a **temporary snapshot**. Yet if business rules require "delete orders then delete customer" as a single action, publish results only after **both steps succeed**. When writing to a database, wrap in a transaction; never assume two sequential repository calls are atomic just because they sit back-to-back in code.

## 6. Running Example and Verification

We create an illustrative state whose `Map` instances are managed solely within the example scope:

```ts
const initial: State = {
  version: 1,
  customers: new Map([
    ["KH-01", { id: "KH-01", name: "Mai" }],
    ["KH-02", { id: "KH-02", name: "An" }],
  ]),
  products: new Map([
    ["BUT", { sku: "BUT", active: true }],
    ["SACH", { sku: "SACH", active: true }],
  ]),
  orders: new Map(),
};

const created = addOrder(initial, {
  id: "DH-101",
  customerId: "KH-01",
  lines: [{ sku: "BUT", quantity: 2 }],
});
if (!created.ok) throw new Error(created.message);

const blocked = removeProduct(created.value, "BUT");
console.log(blocked.ok); // false: order still references BUT.

const archived = archiveProduct(created.value, "BUT");
if (!archived.ok) throw new Error(archived.message);

const secondOrder = addOrder(archived.value, {
  id: "DH-102",
  customerId: "KH-02",
  lines: [{ sku: "BUT", quantity: 1 }],
});
console.log(secondOrder.ok); // false: product discontinued.

const deletedOrder = removeOrder(archived.value, "DH-101");
if (!deletedOrder.ok) throw new Error(deletedOrder.message);
const deletedProduct = removeProduct(deletedOrder.value, "BUT");
console.log(deletedProduct.ok); // true: no remaining orders reference it.

console.log(initial.orders.size); // 0: original snapshot remains untouched.
```

Under this example policy, hard-deleting `BUT` before deleting its order is blocked; archiving preserves historical links; only after deleting related orders is hard deletion permitted. **Operations have no infrastructure side effects**: the orchestration layer decides which snapshot gets committed.

## 7. Whole-Snapshot Integrity Verification

Validating individual operations is necessary, yet insufficient when systems import CSVs, restore backups, run migrations, or ingest external feeds. Provide a **full-dataset scan** to locate orphan references and inconsistent keys.

```ts
type Violation = Readonly<{
  ownerId: string;
  field: string;
  missingKey: string;
}>;

function findOrphans(state: State): readonly Violation[] {
  const problems: Violation[] = [];

  for (const [orderId, order] of state.orders) {
    if (!state.customers.has(order.customerId)) {
      problems.push({
        ownerId: orderId,
        field: "customerId",
        missingKey: order.customerId,
      });
    }
    for (const line of order.lines) {
      if (!state.products.has(line.sku)) {
        problems.push({
          ownerId: orderId,
          field: "lines[].sku",
          missingKey: line.sku,
        });
      }
    }
  }
  return problems;
}
```

For example, importing an order with `customerId: "KH-99"` when `KH-99` does not exist yields a violation record with order ID and field name. Never auto-heal data by fabricating dummy customers or deleting lines unless approved by an explicit error-repair policy. Preserve **reconciliation, structured logging, and source traceability**.

The function above **checks only orphan references**. It does not verify duplicate keys during `Map` construction, full quantity validity, agreement between `id` fields and Map keys, or cross-tenant isolation. Production systems need a verification suite covering all relevant invariants.

## 8. Concurrency, Snapshots, and Optimistic Updates

Transformations of the shape `State → Result<State>` are useful because they can be tested deterministically. Yet two requests reading `version = 5` can still produce two distinct `version = 6` updates. If the storage layer overwrites blindly without checking, a **lost update** occurs.

### 8.1. Compare-and-Swap at the Storage Layer

An optimistic update scheme:

```text
1. Read state at version = 5.
2. Compute nextState using I/O-free business functions.
3. Attempt commit only if current version still equals 5.
4. If true: write all changes, bump version to 6.
5. If false: abort write; reload fresh state, recompute, and revalidate.
```

**The critical point** is that steps 3 and 4 must execute atomically at the storage layer. Incrementing `version` inside each pure function cannot protect against concurrent threads reading stale snapshots. Across multiple related tables, scope conflict checks to match invariants rather than checking individual objects in isolation.

### 8.2. Multi-Source Updates and Distributed Systems

If `Orders` lives in an ordering service and `Products` in a catalog service, a local SQL transaction cannot enforce cross-service foreign keys. Options include:

- **One authoritative source per critical relationship**, exposing validation APIs or colocating required reference data within the same transaction boundary.
- **Events and projections** building read-only lookup replicas accompanied by versions and eventual-consistency policies.
- **Pending confirmation states** when relationships cannot be proven immediately; do not finalize orders before required checks complete.
- **Outbox, retries, idempotency, and compensating actions** for multi-system workflows.
- **Tombstones** or cancellation events so consumers know records are no longer active; enforce ordering and versions so stale events never "resurrect" deleted data.

Correctness cannot rest on "calling an existence-check API." If data can change before commit, the protocol must state **who guarantees what, and at which point in time**.

## 9. Referential Integrity Under Optimized Data Layouts

In DOP or Data-Oriented Design, relationships may be stored via array IDs, index lookup tables, or component handles. This avoids pointer chasing across objects yet introduces risks when data moves in memory.

### 9.1. Array Indexes Are Not Inherently Stable IDs

Suppose entities live in a contiguous array:

```text
index:     0       1       2
entity:   E-10    E-11    E-12
```

Removing element 1 and compacting shifts `E-12` from index 2 to index 1. Any reference holding `index = 2` is now wrong. With `swap-remove` (moving the last item into the removed slot), different elements move; `entityId → index` tables must update in lockstep.

To protect relationships, you can:

- Keep **stable IDs** separate from physical indexes and update lookup tables on sorts/deletes.
- Use **handles combining index + generation**; reusing a slot increments generation so stale handles are detected.
- Use **sparse sets / archetype maps** per ECS conventions, with rules for updating indexes and migrating components.
- **Defer structural changes** to frame or batch boundaries so systems never hold views invalidated mid-iteration.

Handle example:

```ts
type Handle = Readonly<{ slot: number; generation: number }>;
type Slot<T> = Readonly<{ generation: number; value: T | null }>;

function resolveHandle<T>(
  slots: readonly Slot<T>[],
  handle: Handle,
): T | undefined {
  if (!Number.isSafeInteger(handle.slot) || handle.slot < 0 ||
      !Number.isSafeInteger(handle.generation) || handle.generation < 0) {
    return undefined;
  }
  const entry = slots[handle.slot];
  if (entry === undefined || entry.generation !== handle.generation ||
      entry.value === null) {
    return undefined;
  }
  return entry.value;
}
```

This snippet illustrates only how to **detect** stale handles. The slot allocator must also increment generation on free/reuse, handle counter overflow, and ensure synchronized reads/writes. Adding a generation field without managing its lifecycle provides no safety.

### 9.2. Batch Processing, SoA, and SIMD

Large relationship tables can use **Array of Structures (AoS)** or **Structure of Arrays (SoA)**. An SoA order-line table might store:

```text
orderIds[]     = ["DH-101", "DH-101", "DH-102"]
productIds[]   = ["BUT", "SACH", "BUT"]
quantities[]   = [2, 1, 3]
```

All three columns must maintain **identical length and row-index alignment**. Filtering, deleting, sorting, or partitioning must apply the exact same permutation to every column; otherwise one line's quantity pairs with another line's product.

For large batches, you can:

1. Validate reference keys in batches via indexes or storage-layer joins.
2. Route invalid rows into a dedicated error collection with trace keys.
3. Run arithmetic calculations only after required references pass validation.
4. Commit or publish results at clear atomic/partition boundaries.

**SIMD** helps when applying uniform operations over contiguous numeric arrays, such as multiplying quantities by unit prices after key matching. It **cannot solve** deleted keys, stale IDs, cross-source foreign keys, or transaction rules. Measure reference-check overhead, AoS/SoA conversion, cache behavior, and peak memory instead of looking solely at a tight multiplication loop.

## 10. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Deleting a product while lines keep old `sku` | Orphan references, reports fail to resolve products | RESTRICT or archive/tombstone with explicit policy. |
| Putting `ON DELETE CASCADE` on every edge | Cascading deletion wipes needed historical data | Classify ownership vs. reference edges individually. |
| Changing primary key when display name changes | Requires bulk foreign-key updates | Separate stable IDs from display names and codes. |
| Checking existence via API then writing much later | Relationship can change during gap | Transactions, version/locking, or consistency protocols. |
| Assuming `ReadonlyMap` guarantees runtime immutability | External aliases can still mutate underlying `Map` | Independent snapshots, ownership, and clear publish policies. |
| Using tenant-local IDs without storing `tenantId` | Cross-tenant data links | Composite keys and scoped constraints. |
| Skipping validation on batch/migration imports | Corrupt references enter the store | Whole-set verification, quarantine, and reconciliation. |
| Removing ECS components while systems hold indexes | Handles mispoint after slot reuse | Generational IDs and deferred structural edits. |
| Reordering a single SoA column independently | Fields across rows misalign | Permute/move all aligned columns together. |
| Relying on archive status alone to protect new orders | New orders might still reference discontinued products | Check active status when creating new links. |

## 11. Testing Invariants Rather Than Just Calls

Key test cases:

1. Create order with valid customer and product: returns new snapshot; original state untouched.
2. Create order with missing `customerId`: returns `INVALID_REFERENCE`, no order added.
3. Create order with one non-existent `sku`: entire order rejected, no partial write.
4. Create order with `active = false` product: returns `INACTIVE_PRODUCT`.
5. Create order with duplicate `orderId`: returns `ALREADY_EXISTS`.
6. Reassign order to missing customer: fails, old relationship preserved.
7. Delete referenced product/customer: returns `REFERENCED`.
8. Archive product: historical orders still resolve, new orders cannot buy it.
9. Delete order then delete unreferenced product: succeeds per policy.
10. Two requests read same version and commit concurrently: only one succeeds; the other reloads or reports conflict.
11. Import dataset with orphan references: whole-set validator reports location and failing key.
12. ECS delete then slot reuse: old handle cannot resolve the new entity.

You can also write property-based tests for valid state:

```text
After every successful operation:
  every order.customerId exists in customers
  every order.lines[].sku exists in products
  no duplicate orderId values
  line quantities are positive safe integers
  version increments only when state changes

After every failed operation:
  input snapshot remains unchanged
  no invalid state is published
```

With databases, test **concurrency and rollbacks** too: pure-function unit tests cannot substitute for integration tests exercising real foreign keys, isolation levels, and commit behavior.

## 12. Relationship Contract Template

Before building a CRUD endpoint or ECS system, answer:

```text
Which datasets and records are referenced:
Stable identifiers, composite keys, tenant scope:
Relationship 1:1, 1:N, N:M and optionality/mandatoriness:
Insert rules: which targets and states must be validated:
Update rules: which keys are immutable, which links may change:
Delete rules per edge: RESTRICT / CASCADE / SET NULL / archive:
What must be retained for history/audit lookups:
Transactions, isolation, and concurrent write resolution:
Version/snapshot and when state may be published:
Authoritative source if relationships span services:
Orphan detection, error logging, and data repair strategy:
Handles, generations, and index updates if using ECS/SoA:
Memory limits, batch sizes, and reference validation boundaries:
Invariant tests before/after insert, update, delete:
```

**Practice exercise.** A course management system has `Students`, `Courses`, and `Enrollments`. Each enrollment references one student and one course; each `(studentId, courseId)` pair can have only one active enrollment. A course can be closed for new enrollments while preserving history. Design the data and invariants, pick deletion policies for students/courses, write `addEnrollment` and `archiveCourse` as snapshot-taking/returning functions, and describe the transaction handling two concurrent enrollment calls. Finally, assuming `Enrollments` are stored in parallel arrays, explain how to filter or delete rows without desynchronizing columns.

**Conclusion:** Referential integrity is the **commitment that relationships across data remain meaningful after inserts, updates, or deletes**, not merely having a string `id` property. Keeping keys stable, publishing lifecycle policies, controlling concurrent commits, and validating references at proper boundaries make DOP programs easier to reason about and evolve. When optimizing with indexes, buffers, ECS, batching, or SIMD, those invariants must still hold even as storage layout changes.

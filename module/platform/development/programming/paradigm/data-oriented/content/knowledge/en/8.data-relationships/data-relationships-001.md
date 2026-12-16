# Keys, Stable Identifiers, and Cross-Record References

In **Data Oriented Programming (DOP)**, data is described using structures with explicit contracts; processing operations are separated from how records are stored and reference one another. When an order links to customers and products, the choice of keys and identifiers directly affects **correctness**, **structural evolvability**, **lookup performance**, and **data integrity**.

This lesson belongs to the **Data Relationships** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We will distinguish keys from identities, choose durable identifiers, represent relationships via references rather than arbitrary copying, and join records using lookup tables. At the end of the lesson, we extend this mindset to databases, batch processing, ECS, and memory layouts for locality and SIMD.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **identity**, **key**, **primary key**, **foreign key**, **natural key**, **surrogate key**, and **composite key**.
2. Explain why **an element's array index** or **a memory address** is usually not a stable identifier for persistence or cross-system transmission.
3. Design records with ID-based references, clearly specifying one-to-many and many-to-many relationships.
4. Verify **uniqueness**, **reference existence**, and related invariants, including under concurrent data changes.
5. Use lookup indexes to join data and present results without introducing hidden, hard-to-control relationships.
6. State the trade-offs between clarity and performance when using string keys, numeric IDs, array indexes, and generational handles in ECS.

## 2. Starting with the Problem: Who Does an Order Link To?

Suppose a bookstore application has three record collections:

**Customers**

| Customer ID | Display Name |
| --- | --- |
| C-01 | An |
| C-02 | Binh |

**Products**

| Product ID | Name | Price VND |
| --- | --- | ---: |
| P-10 | Book A | 120.000 |
| P-20 | Pen B | 15.000 |

**Orders**

| Order ID | Customer ID | Line Items |
| --- | --- | --- |
| O-100 | C-01 | (P-10, 2), (P-20, 3) |
| O-101 | C-02 | (P-10, 1) |

Here, order O-100 references customer C-01 and two products, P-10 and P-20. Customer and product data may reside in different tables, arrays, or services. To connect them, we only need an **identifier value understood in common by all parties**, without embedding the entire product object into every order.

~~~mermaid
flowchart LR
    C1["Customer C-01"] --> O1["Order O-100"]
    C2["Customer C-02"] --> O2["Order O-101"]
    O1 --> L1["Line (P-10, 2)"]
    O1 --> L2["Line (P-20, 3)"]
    O2 --> L3["Line (P-10, 1)"]
    L1 --> P1["Product P-10"]
    L2 --> P2["Product P-20"]
    L3 --> P1
~~~

The diagram shows that **the same product can be referenced by multiple orders**. If a product's name changes, the catalog record is updated at the authoritative source; the UI can read the new name via the ID. However, the product name and unit price **committed at the time of ordering** may need to be stored as a snapshot in the order to reproduce transaction history. In that case, the historical copy serves a different purpose from current catalog data.

## 3. Distinguishing Identity, Keys, and References

| Concept | Question | Example |
| --- | --- | --- |
| **Identity** | Which logical entity is this across its lifecycle? | Product P-10 remains P-10 when renamed. |
| **Key** | Which attribute is used to locate or distinguish a record? | `productId`; or the tuple `(tenantId, productId)`. |
| **Primary key** | Which key is chosen as the unique identifier in a table? | `products.id`. |
| **Foreign key** | Which key does this record point to in another record? | `order_lines.product_id` points to `products.id`. |
| **Reference** | Which data represents the relationship? | `{ productId: "P-10" }`. |
| **Index / lookup index** | How do we quickly find a record by key? | `Map<string, Product>` or a database index. |

**Identity** is a domain concept: "Are these two records referring to the same customer?" A **Key** is a chosen representation for identification within a specific scope. An entity may have multiple candidate keys, but business logic should not arbitrarily switch from one key to another.

For example, a customer has both a `customerId` and an email address. An email can change, may require normalization, and might be reused after an account is closed. Using email as a **durable identifier** usually brings harder-to-manage consequences than using a stable internal ID.

### Unique Keys Always Have a Scope

An ID `123` might be unique system-wide, within a single tenant, or only within a single table. In a *multi-tenant* system, the same `orderNumber=123` can exist in two tenants:

~~~text
(tenantId = T1, orderNumber = 123)
(tenantId = T2, orderNumber = 123)
~~~

In that case, the logical key can be the **pair** `(tenantId, orderNumber)`. Avoid checking existence using only `orderNumber` and accidentally linking to another tenant's data. Even when a key is globally unique, permission to access the record remains a **separate authorization rule**.

## 4. Natural Keys, Surrogate Keys, and Composite Keys

### Natural Key

A natural key comes from an attribute that has meaning in the domain, such as the ISBN code of a **book edition**. It is only suitable if the attribute satisfies the exact uniqueness, stability, and scope rules of the entity being modeled. An edition's ISBN does not automatically identify every inventory item or every commercial product variant.

**Advantages:** records can be traced by a familiar business code, sometimes without needing an extra mapping table. **Risks:** domain rules change; codes can be edited, reassigned, or exist in multiple formats; the same code may not be unique across the system scope.

### Surrogate Key

A surrogate key is an ID issued specifically to identify a record, such as a database-generated integer or a UUID generated by an appropriate algorithm.

**Advantages:** reduces coupling between data relationships and mutable business attributes. **Trade-off:** requires an extra mapping step from external codes to internal IDs; unique constraints must still be placed on business codes if required by the domain.

### Composite Key

A composite key uses multiple columns to identify a record. For example, the relationship between orders and products can use `(orderId, productId)` if each product appears only once per order.

~~~text
OrderLine key = (orderId, productId)
O-100, P-10 -> quantity = 2
O-100, P-20 -> quantity = 3
~~~

If the contract **allows the same product to appear on multiple lines** in one order (for instance, each line has its own tax or promotion policy), this composite key is no longer unique. We need a `lineId` or `(orderId, lineNumber)` along with the corresponding invariants.

| Choice | When Suitable | What to Enforce |
| --- | --- | --- |
| Business code as key | Code is genuinely unique and stable within scope | Normalization rules and no reuse. |
| Surrogate ID | Business attributes may change; multiple integration sources | ID allocation and uniqueness protection. |
| Composite key | Relationship is identified by a natural combination of parts | Clear scope and component ordering. |
| Foreign key | A record references another entity | Target existence check, deletion policy, and authorization. |

## 5. Stable Identifiers Are Different from Storage Positions

Here is a common mistake when using arrays:

~~~typescript
const customers = [
  { id: "C-01", name: "An" },
  { id: "C-02", name: "Binh" }
];

const linkedCustomerPosition = 1; // currently points to Binh
customers.unshift({ id: "C-00", name: "Chi" });

console.log(customers[linkedCustomerPosition].id); // "C-01": wrong person!
~~~

The array index `1` is the **current position**, not Binh's logical identity. Insertions, deletions, sorting, and compaction can move elements around. A reference `customerId: "C-02"` still expresses the same customer, provided the system enforces ID issuance and retention rules.

Similarly:

- **Memory addresses / pointers:** can become invalid when memory is freed, reallocated, or an object is moved.
- **Query result indexes:** can change when sorting or filtering.
- **Display sequence numbers:** can change based on UI configuration.
- **Stable IDs:** have a contract covering lifecycle, scope, and resolution behavior when the entity is deleted.

A stable ID does not mean the record never changes. It means **the record can update its attributes while keeping the same identity**. Nor should an ID be arbitrarily reused for another entity, because old references could mistakenly point to the new object.

### A Stable ID Must Have an Allocation Strategy

A few common options:

- **Database-generated integers:** compact, efficient to access and store within the allocating system. Requires coordination when merging data from multiple sources.
- **Properly generated UUIDs:** convenient to allocate across many places; collisions are extremely unlikely with a proper algorithm and random source, though the database still needs a unique constraint.
- **Time-based or sortable ID formats:** can assist certain query patterns, but require understanding clock rules, distribution, ordering, and specific ID generation policies.
- **Namespaced IDs:** for example, combining `tenantId` with `localId` when identity is only unique within a tenant.

Do not rely on the "unpredictability" of an ID as a substitute for authorization checks; someone who knows an ID may still not be permitted to view or modify the record.

## 6. Representing Relationships as Data

DOP encourages **explicit data structures** and separate transformations to join or project data.

~~~typescript
type Customer = Readonly<{
  id: string;
  displayName: string;
}>;

type Product = Readonly<{
  id: string;
  name: string;
  currentPriceVnd: number;
}>;

type OrderLine = Readonly<{
  productId: string;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  lines: readonly OrderLine[];
}>;

const customers: readonly Customer[] = [
  { id: "C-01", displayName: "An" },
  { id: "C-02", displayName: "Binh" }
];

const products: readonly Product[] = [
  { id: "P-10", name: "Book A", currentPriceVnd: 120_000 },
  { id: "P-20", name: "Pen B", currentPriceVnd: 15_000 }
];

const orders: readonly Order[] = [
  {
    id: "O-100",
    customerId: "C-01",
    lines: [
      { productId: "P-10", quantity: 2 },
      { productId: "P-20", quantity: 3 }
    ]
  },
  {
    id: "O-101",
    customerId: "C-02",
    lines: [{ productId: "P-10", quantity: 1 }]
  }
];
~~~

Relationships here are expressed via **plain ID values**: `customerId` and `productId`. Order data does not hold pointers to specific `Customer` or `Product` objects. This works well for JSON serialization, database persistence, queue transmission, or loading each record collection separately.

However, declaring only `string` does not prevent accidentally assigning a `customerId` to a `productId`. In larger applications, you can use **branded ID types** in TypeScript or distinct ID types in languages with stronger type checking. Even so, runtime validation remains mandatory for data entering over the network.

## 7. Joining Data with Checked Indexes

A *join* operation needs to know the **lookup key**, the policy for handling non-existent references, and the expected result shape. For small datasets, scanning the entire list for every reference works; for many records, you should build a lookup table by ID.

~~~typescript
type Issue = Readonly<{
  path: string;
  code: "INVALID_ID" | "DUPLICATE_ID" |
        "MISSING_REFERENCE" | "INVALID_QUANTITY";
  message: string;
}>;

type IndexResult<T> = Readonly<{
  index: ReadonlyMap<string, T>;
  issues: readonly Issue[];
}>;

function indexById<T extends { readonly id: string }>(
  rows: readonly T[],
  collection: string
): IndexResult<T> {
  const index = new Map<string, T>();
  const issues: Issue[] = [];
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    const path = collection + "[" + i + "].id";
    if (row.id.trim() === "") {
      issues.push({
        path, code: "INVALID_ID", message: "ID cannot be empty"
      });
    } else if (index.has(row.id)) {
      issues.push({
        path, code: "DUPLICATE_ID", message: "Duplicate ID: " + row.id
      });
    } else {
      index.set(row.id, row);
    }
  }
  return { index, issues };
}

type OrderView = Readonly<{
  orderId: string;
  customerName: string;
  lines: readonly Readonly<{
    productName: string;
    quantity: number;
  }>[];
}>;

type JoinResult = Readonly<{
  views: readonly OrderView[];
  issues: readonly Issue[];
}>;

function resolveOrders(
  sourceCustomers: readonly Customer[],
  sourceProducts: readonly Product[],
  sourceOrders: readonly Order[]
): JoinResult {
  const c = indexById(sourceCustomers, "customers");
  const p = indexById(sourceProducts, "products");
  const o = indexById(sourceOrders, "orders");
  const issues: Issue[] = [...c.issues, ...p.issues, ...o.issues];
  if (issues.length > 0) {
    // Do not produce join results on collections with duplicate/invalid keys.
    return { views: [], issues };
  }

  const views: OrderView[] = [];
  for (const order of sourceOrders) {
    const customer = c.index.get(order.customerId);
    if (customer === undefined) {
      issues.push({
        path: "orders[" + order.id + "].customerId",
        code: "MISSING_REFERENCE",
        message: "Customer not found: " + order.customerId
      });
      continue;
    }

    const lines: { productName: string; quantity: number }[] = [];
    let valid = true;
    for (let i = 0; i < order.lines.length; i++) {
      const line = order.lines[i];
      const path = "orders[" + order.id + "].lines[" + i + "]";
      const product = p.index.get(line.productId);
      if (product === undefined) {
        valid = false;
        issues.push({
          path: path + ".productId",
          code: "MISSING_REFERENCE",
          message: "Product not found: " + line.productId
        });
      }
      if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
        valid = false;
        issues.push({
          path: path + ".quantity",
          code: "INVALID_QUANTITY",
          message: "Quantity must be a positive integer"
        });
      }
      if (product !== undefined &&
          Number.isSafeInteger(line.quantity) && line.quantity > 0) {
        lines.push({ productName: product.name, quantity: line.quantity });
      }
    }

    if (valid) {
      views.push({
        orderId: order.id,
        customerName: customer.displayName,
        lines
      });
    }
  }
  // Do not publish partial results if any reference has errors.
  return issues.length === 0 ? { views, issues } : { views: [], issues };
}

const joined = resolveOrders(customers, products, orders);
if (joined.issues.length === 0) {
  console.log(joined.views[0].customerName); // "An"
  console.log(joined.views[0].lines[0].productName); // "Book A"
}
~~~

In this code, the `Map` instances are **temporary indexes** created to serve a single join operation. If a dataset changes infrequently and receives many queries, you can maintain indexes longer, but whenever records are added, have their IDs changed, or are deleted, the indexes must also be updated consistently.

**Demonstrated contract:** all IDs are non-empty and unique per collection, every reference must resolve to a target record, and quantities must be positive integers. Join results are emitted only when there are no errors; the function does not mutate the source records. This step builds a **display projection**, not an ordering or payment operation.

With `n` source records to index and `m` references to resolve, expected time is **O(n + m)** when using a suitable hash table, while auxiliary memory is proportional to the number of keys and output data. Calling `find` to scan all products for every order line can cost **O(m × number of products)**.

## 8. One-to-Many and Many-to-Many Relationships

### One-to-Many

A customer has many orders; each order in the example belongs to exactly one customer. The foreign key `orders.customerId` expresses the relationship, and we can aggregate orders by customer:

~~~typescript
function countOrdersByCustomer(
  sourceOrders: readonly Order[]
): ReadonlyMap<string, number> {
  const counts = new Map<string, number>();
  for (const order of sourceOrders) {
    counts.set(order.customerId, (counts.get(order.customerId) ?? 0) + 1);
  }
  return counts;
}

console.log(countOrdersByCustomer(orders).get("C-01")); // 1
~~~

This function **counts references**; it does not check foreign keys itself. When data arrives from an unvalidated source, an integrity check step is needed before or alongside aggregation.

### Many-to-Many

An order has many products; a product appears in many orders. The relationship needs to carry additional data such as quantity and price at purchase time:

~~~text
OrderLine(orderId, productId, quantity, unitPriceAtPurchase)
~~~

`OrderLine` is a **relationship record with attributes**, not merely an arrow between two objects. We must decide whether the relationship record has its own identity or is identified by the key pair `(orderId, productId)`.

When many-to-many merely represents "user follows topic," the link table can use `(userId, topicId)` as its primary key. But if a user can follow, unfollow, and re-follow multiple times with separate history, **each subscription** may need a `subscriptionId` or a key incorporating timestamp/session so history is not overwritten.

## 9. Referential Integrity in Databases

In a relational database, primary keys, unique constraints, and foreign keys are part of the contract enforced by the storage system:

~~~sql
CREATE TABLE customers (
    id VARCHAR(40) PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL
);

CREATE TABLE products (
    id VARCHAR(40) PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    current_price_vnd BIGINT NOT NULL CHECK (current_price_vnd >= 0)
);

CREATE TABLE order_header (
    id VARCHAR(40) PRIMARY KEY,
    customer_id VARCHAR(40) NOT NULL
        REFERENCES customers(id) ON DELETE RESTRICT
);

CREATE TABLE order_line (
    order_id VARCHAR(40) NOT NULL
        REFERENCES order_header(id) ON DELETE CASCADE,
    product_id VARCHAR(40) NOT NULL
        REFERENCES products(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);
~~~

Examples of policy choices:

- Deleting a customer referenced by an order uses **RESTRICT**; orders are not implicitly lost.
- Deleting an order can delete its order lines via **CASCADE**, since lines are components of the order in this model.
- Deleting a product already referenced by an order uses **RESTRICT**. Many commerce systems choose to **discontinue/hide the product** and preserve history rather than deleting the catalog record.

These choices depend on business rules. Do not indiscriminately put `CASCADE` on every relationship because it can trigger cascading deletion of critical data. Exact syntax and behavior may vary by DBMS; verify what your system supports.

### Joining in SQL

~~~sql
SELECT
    o.id AS order_id,
    c.display_name AS customer_name,
    p.name AS product_name,
    ol.quantity
FROM order_header AS o
JOIN customers AS c ON c.id = o.customer_id
JOIN order_line AS ol ON ol.order_id = o.id
JOIN products AS p ON p.id = ol.product_id
ORDER BY o.id, p.id;
~~~

`JOIN` here produces a **data view** from the relationships. With `INNER JOIN`, records without a matching counterpart do not appear in the results. If you want to **detect** orphan records in a source lacking foreign keys, use a dedicated inspection strategy (such as `LEFT JOIN` filtering for target key `IS NULL`), rather than treating disappearing records as valid.

### Write-Time Verification

Suppose the application reads that product P-10 exists, but another process deletes the product right before the order line is written. Checking in the application against a stale snapshot does not guarantee the reference is still valid at commit time. **Foreign keys, transactions, and database coordination mechanisms** are what protect integrity at write time.

In distributed systems, cross-service foreign keys typically lack a shared database mechanism. You must define **who owns the relationship**, handle delete/update events, and account for reading stale projections. Do not treat a preceding HTTP GET check as an atomic transaction across two services.

## 10. Stable IDs and Changes Over Time

**Renaming does not change identity.** If book P-10 changes its display name from "Book A" to "Book A — Reprint", orders still reference P-10. If customer C-01 changes email, orders still belong to C-01.

**Changing a business code can differ from changing an ID.** If SKU is a code operators can edit, separate the stable `productId` from the mutable `sku`:

~~~typescript
type CatalogProduct = Readonly<{
  productId: string; // stable internal ID
  sku: string;       // business code changeable by rule
  name: string;
}>;
~~~

**Merging two entities:** If two customer profiles turn out to belong to the same person, do not arbitrarily delete one ID and leave orphan references behind. You need a merge policy, an `oldId -> canonicalId` mapping, reference updates within allowed scope, and history/audit records when required.

**Splitting an entity:** A record that initially represented two distinct entities cannot simply be "renamed by ID." You must decide which object owns old references, whether to retain a shared historical record, or whether a review step is needed.

**Deletion:** When data is deleted, references need clear behavior: reject deletion, controlled cascading delete, set references to `null` if the contract allows, or use a *tombstone* to mark the entity as no longer active. Soft delete does not automatically satisfy sensitive data deletion requirements; you must comply with the system's data policies.

## 11. References in APIs, Events, and Caches

An API can return canonical IDs:

~~~json
{
  "orderId": "O-100",
  "customerId": "C-01",
  "lines": [
    { "productId": "P-10", "quantity": 2 },
    { "productId": "P-20", "quantity": 3 }
  ]
}
~~~

To reduce round trips, an API can also return a joined projection:

~~~json
{
  "orderId": "O-100",
  "customer": { "id": "C-01", "displayName": "An" },
  "lines": [
    { "productId": "P-10", "productName": "Book A", "quantity": 2 },
    { "productId": "P-20", "productName": "Pen B", "quantity": 3 }
  ]
}
~~~

A projection is **derived data** for convenient reading; it is not necessarily the authoritative source for updating customers and products. If a read comes from a cache or asynchronous events, the product name may lag behind the canonical source. Consumers must not modify products through the projection without going through the update owner.

For events on a message queue, ensure:

1. Events explicitly state the **entity ID**, change type, version/sequence number if needed, and point-in-time semantics.
2. Consumers have a policy when the target reference has not yet arrived, has been deleted, or is out of sync.
3. Redelivering the same event does not create unintended duplicate relationships or records.
4. Schema upgrades can occur without silently changing ID semantics.

## 12. Memory Layout and Locality: IDs vs. Physical Indexes

DOP also focuses on **memory layout, batch processing, locality, and SIMD**. String ID references are easy to understand and convenient to store/transmit, but hash table lookups and accessing scattered objects can be expensive in loops running millions of times.

At a high-performance processing layer, you can maintain a **mapping from stable IDs to internal storage indexes**:

~~~text
Stable IDs:        [P-10, P-20, P-30]
ID -> row index:   P-10 -> 0, P-20 -> 1, P-30 -> 2

priceVnd:          [120000, 15000, 45000]
active:            [1,      1,     0]
~~~

Here `P-10` is the logical ID, while index `0` is its position in the data table at a given point in time. If the arrays are compacted or re-sorted, the mapping table must be updated. **Do not persist this index as a permanent identifier in APIs or databases** unless a special contract guarantees positions never change.

### In-Memory Index References

A pipeline can resolve string keys **once** at the beginning of a processing step, then use numeric indexes to scan columns:

~~~typescript
type ProductColumns = Readonly<{
  idAtRow: readonly string[];
  priceVnd: Float64Array;
  active: Uint8Array;
  rowById: ReadonlyMap<string, number>;
}>;

function priceOf(
  columns: ProductColumns,
  productId: string
): number | undefined {
  const row = columns.rowById.get(productId);
  if (row === undefined) return undefined;
  if (columns.active[row] !== 1) return undefined;
  return columns.priceVnd[row];
}
~~~

This example assumes equal column lengths, an index containing only valid rows, and synchronization whenever sorting or moving occurs. In practice, enforce these invariants when constructing or updating `ProductColumns`. `Float64Array` does not replace exact monetary types when values exceed the safe integer range or require decimal handling.

**Structure of Arrays (SoA)** fits well when processing only needs a few contiguous columns. Data can be processed in batches and leverage cache better depending on the workload. SIMD helps with uniform arithmetic operations over arrays, but **hash-table ID lookups, multi-source joins, and conditional branches** do not automatically vectorize efficiently. Measure before choosing an optimization structure.

## 13. ECS: Entity IDs, Slots, and Generations

In an **Entity Component System (ECS)**, entities typically have an ID or *handle* used to link components. A system can store position, velocity, and health as separate columns, and systems process the corresponding columns.

If entity E7 resides at slot 5 and is deleted, that slot can be reused for another entity. A handle containing only `slot=5` could accidentally reference the new entity (**stale reference**). A common approach is using **(slot, generation)**:

~~~text
Old entity: (slot=5, generation=12)
Delete entity -> slot generation increments
New entity: (slot=5, generation=13)

Handle (5,12) is no longer valid.
~~~

Verification example:

~~~typescript
type Handle = Readonly<{ slot: number; generation: number }>;

function isLive(
  handle: Handle,
  generations: Uint32Array,
  alive: Uint8Array
): boolean {
  const slot = handle.slot;
  return Number.isSafeInteger(slot) &&
    slot >= 0 &&
    slot < generations.length &&
    alive.length === generations.length &&
    alive[slot] === 1 &&
    generations[slot] === handle.generation;
}
~~~

This is a **runtime handle**, not necessarily a durable ID to persist across restarts or transmit between services. Real systems must manage lifecycle, slot reuse, generation overflow, and consistency across arrays. When saving games or synchronizing over a network, an extra mapping between **persistent entity ID** and **runtime handle** is typically needed.

## 14. Choosing the Right Reference Style

| Representation | Advantages | Risks / Conditions of Use |
| --- | --- | --- |
| **Stable ID** | Long-term persistence, transmission, and referencing; minimal memory-layout coupling | Requires lookup index, uniqueness rules, and missing-target handling. |
| **Nested object** | Convenient reads, direct access to related data | Easy to copy point-in-time data wrongly; hard to sync across multiple writers. |
| **Object/pointer reference** | Convenient within a single process with clear lifecycles | Not directly serializable; risks dangling references or hard-to-control shared state. |
| **Numeric array index** | Compact, fast column access | Usually unstable under inserts, deletes, compaction, or reordering. |
| **Generational handle** | Detects many stale slot references at runtime | Requires lifecycle/generation management; does not replace business IDs. |
| **Composite key** | Directly expresses relationship scope | Must normalize all components; can incur lookup/storage overhead. |

When **should related data be copied** instead of keeping only a reference? When you need a **snapshot with its own meaning**, such as the product name and price displayed at purchase time. Name the field explicitly, such as `unitPriceAtPurchase`, to distinguish it from `currentPriceVnd`. The two values belong to different points in time and different contracts, with no reason to always be equal.

## 15. Invariants and Recommended Tests

| Invariant | How to Verify |
| --- | --- |
| IDs are non-empty and match the published format | Decoder/validator at ingestion boundaries. |
| Primary key is unique within scope | Unique index or primary key in DB; duplicate check during import. |
| Foreign key target exists | Foreign key at commit; appropriate validation for external data. |
| No cross-tenant references | Explicitly scoped keys + separate authorization checks. |
| Relationship lines do not unintentionally duplicate | Unique on `(orderId, productId)` or line ID, per contract. |
| Deletions leave no orphan relationships | RESTRICT, CASCADE, tombstones, or compensating workflows. |
| IDs are not reused for different identities | Consistent allocation and lifecycle procedures. |
| In-memory indexes do not point to wrong rows | Update mappings on compaction/sorting; verify generation if using handles. |

### Frequently Overlooked Scenarios

**Duplicate IDs on import:** Two records share the same `id` with different information. Never simply call `Map.set` and keep the last record without reporting an error, because overwriting destroys evidence of the conflict. Handling rules must be explicit: reject, merge with checks, or distinguish sources.

**Orphan references:** Order O-100 contains `productId="P-99"`, but product P-99 does not exist. This could be bad data, unsynchronized data, or a deleted product. The contract decides whether to reject, wait for sync, or display historical info; never silently reassign the reference to a "similar" product.

**Two concurrent requests:** Both see an ID does not exist yet and create records with that same ID. Application-level checks are insufficient; enforce a unique constraint in the authoritative write store.

**Normalized data when display codes change:** Do not bulk-update IDs just because a display name, email, or SKU changes; keep stable IDs and update display attributes according to policy.

## 16. Practice Exercises

**Exercise 1 — Choosing a key.** A school system has students, courses, and enrollments. A student may enroll in the same course multiple times across different terms. Should `(studentId, courseId)` be used as the unique key for the enrollments table?

*Hint:* Not sufficient if each enrollment is a separate business record. You need `enrollmentId` or a composite key adding `offeringId/termId`, depending on term rules.

**Exercise 2 — Finding invalid references.** Order O-102 has `customerId="C-03"` while the customer table only contains C-01 and C-02. What should happen during import and when writing the transaction to the database?

*Hint:* Import must report a `MISSING_REFERENCE` error at location `orders[O-102].customerId`. If using foreign keys, the DB must reject writes violating the constraint, even if prior application checks passed.

**Exercise 3 — Reordering data.** A product array is sorted by price. Why can orders storing `productIndex` become wrong while orders storing `productId` still link accurately? If performance is needed, how would you combine IDs and internal indexes?

*Hint:* Positions change during sorting. Use IDs as the primary relationship, and build or update an `ID -> row index` mapping after data changes order.

**Exercise 4 — ECS.** An entity is deleted from slot 5, and the slot is reallocated. If two handles are `(5,12)` and `(5,13)` respectively, which handle must be accepted? Why is this handle not necessarily suitable for persisting in a database?

*Hint:* Only the handle matching the current generation of a live slot may be accepted. Runtime handles depend on lifecycle, memory layout, and slot reuse strategies.

**Exercise 5 — Multi-tenancy.** Two organizations both have `orderNumber=101`. Design a unique key and customer reference so that an order from T1 can never be linked to a customer of T2 just because they share the same local ID number.

*Hint:* Use tenant-scoped keys and apply corresponding referential constraints, while enforcing authorization checks on every request.

## 17. Key Takeaways

- **Identity is logical identity; array positions, pointers, or indexes are storage organization.** Never conflate these two layers.
- **Keys must have clear scope and lifecycle.** Natural keys are convenient when truly stable; surrogate keys decouple identity from volatile business attributes.
- **Relationships should be represented explicitly:** IDs, composite keys, foreign keys, or link records with their own attributes.
- **Valid references must be enforced at the authoritative write boundary.** Decoders, foreign keys, transactions, and deletion policies each serve distinct roles.
- **DOP lets you separate logical models from physical layouts:** use stable IDs for storage and transmission, and indexes/handles for batch processing, ECS, and cache optimization when needed, backed by consistent mappings.
- **Optimize with measured data:** ID lookups, index size, locality, and SIMD potential each carry distinct costs; choose based on real workloads.

**Closing question:** For every reference in your system, can you identify **in what scope that key is unique, who issues and protects the ID, what happens when the target record changes or is deleted, and whether the reference remains valid after data is reordered**?

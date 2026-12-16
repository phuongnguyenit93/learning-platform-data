# Normalizing Customer–Order Relationships and Querying with Indexes

## 1. Context and Expected Lab Deliverables

In **Data Oriented Programming (DOP)**, we model data with explicit structures, preserve inter-field contracts, limit uncontrolled mutable state, and separate data from processing. A commerce application fits well because it contains a very common relationship: **one customer can have many orders; each order belongs to exactly one customer**.

Suppose the interface receives a payload from a legacy service:

~~~json
[
  {
    "id": "c-101",
    "name": "An",
    "email": "an@example.test",
    "orders": [
      {
        "id": "o-501",
        "placedAt": "2026-12-01T09:00:00.000Z",
        "amountCents": 120000,
        "status": "paid"
      },
      {
        "id": "o-502",
        "placedAt": "2026-12-03T11:30:00.000Z",
        "amountCents": 0,
        "status": "pending"
      }
    ]
  },
  {
    "id": "c-102",
    "name": "Bình",
    "email": null,
    "orders": [
      {
        "id": "o-503",
        "placedAt": "2026-12-02T08:00:00.000Z",
        "amountCents": 9900,
        "status": "cancelled"
      }
    ]
  },
  {
    "id": "c-103",
    "name": "Chi",
    "email": "chi@example.test",
    "orders": []
  }
]
~~~

This nested shape is convenient for UIs, yet if every subsystem stores both customers and duplicated customer details inside each order, the system easily suffers from **duplicate records, inconsistent updates, missing indexes, and slow queries**. We need a canonical model and explicit access patterns.

### Deliverables You Will Build

By the end of the lab, you will have:

1. Independent `Customer` and `Order` models linked via `customerId` instead of nested object pointers.
2. A **decoder/normalizer** that takes untrusted data and rejects duplicate IDs, wrong types, negative amounts, and invalid dates.
3. Two primary lookup tables `customerById`, `orderById` and one secondary index `ordersByCustomerId`.
4. Query functions: lookup customer/order by ID; list a customer's orders; paginate chronologically; compute total paid amount.
5. Tests using fixed fixtures, covering customers with zero orders, duplicate IDs, orphan records, ordering, and immutability.
6. Corresponding SQL schema with `PRIMARY KEY`, `FOREIGN KEY`, and a composite index.
7. A performance measurement plan comparing **full order scan** vs. **indexed lookup** doing equivalent work.

This lab follows **correct data contracts first, access-pattern optimization second**. It includes illustrative TypeScript 5.x code and PostgreSQL-style SQL; examples were not compiled/executed during content authoring.

## 2. Concepts to Know Before Starting

| Concept | Meaning in This Lab |
|---|---|
| **Entity** | Customers and orders having distinct identities |
| **Primary key** | `Customer.id` and `Order.id` unique within each table |
| **Foreign key** | `Order.customerId` referencing an existing `Customer.id` |
| **1:N relationship** | One customer owns 0..N orders; each order belongs to 1 customer |
| **Logical normalization** | Separating facts about customers from facts about orders |
| **Primary index** | Fast lookup by entity ID |
| **Secondary index** | Finding all orders by reference key `customerId` |
| **Snapshot** | A data version readable consistently |
| **Projection** | Constructing nested data specifically for UI needs when required |
| **Ordered queries** | Results using explicit `ORDER BY` rules rather than arbitrary Map order |

### 2.1. Distinguishing Data Normalization from "Columnar Optimization"

In this lab, **relational normalization** splits facts into independent records with explicit keys and constraints, such as `Customer` and `Order`. It is **not synonymous** with converting every object to Structure of Arrays (SoA).

Once normalized, data may be stored in SQL tables, `Map<ID, Record>`, record arrays, columnar storage, or ECS depending on workload. SoA is a **physical layout**; foreign-key relationships are a **logical contract**.

### 2.2. Business Problem and Explicit Assumptions

Lab rules:

- `Customer.id` and `Order.id` are non-empty, stable ASCII strings. IDs are not auto-lowercased/trimmed during matching; malformed inputs are rejected.
- `Customer.name` must be a string with at least one non-whitespace character.
- `Customer.email` is a string matching a simple published format or `null`. Full RFC/verified email validation is outside lab scope.
- Every order belongs to **exactly one** customer. A customer may have zero orders.
- `amountCents` is a non-negative integer; do not use floating-point for money in minor units.
- `status` is one of `pending`, `paid`, or `cancelled`.
- `placedAt` is a canonical UTC ISO-8601 string with milliseconds and `Z` suffix, e.g. `2026-12-01T09:00:00.000Z`.
- If duplicate IDs appear or an order references a nonexistent customer, **reject** rather than arbitrarily picking the first or last record.
- Total paid amount in this lab is the **sum of `amountCents` for `paid` orders**. This is a learning model, not an accounting revenue formula (taxes, refunds, adjustments, and payment transactions may require different models).

In real applications, replace illustrative rules with agreed business contracts. Never assume "cancelled orders must have amount 0" if real data retains the original value of cancelled orders.

## 3. Analyzing Problems with Nested Data Structures

### 3.1. Initial Storage Shape

~~~text
customers[]
 |
 +-- Customer c-101
 |     name, email
 |     orders[]
 |       +-- Order o-501
 |       +-- Order o-502
 |
 +-- Customer c-102
 |     orders[]
 |       +-- Order o-503
 |
 +-- Customer c-103
       orders[] = []
~~~

If an API solely renders each customer with their order list and payloads are never mutated, nesting works well as a **view/DTO**. Problems arise when the view shape is treated as the **source of truth for updating and querying all relationships**.

### 3.2. Update, Insertion, and Deletion Anomalies

Suppose an order history table duplicates `customerName` and `customerEmail` into every order row:

| orderId | customerId | customerName | customerEmail | amountCents |
|---|---|---|---|---:|
| o-501 | c-101 | An | an@example.test | 120000 |
| o-502 | c-101 | An | an@example.test | 0 |
| o-503 | c-102 | Bình | null | 9900 |

When An's name changes, the system must update **every row** containing that customer. If one row keeps the old name, data becomes contradictory. If a customer's only order is deleted in a single order table holding customer fields, customer info can be lost. Without orders, a new customer is hard to represent.

These are **update anomalies, deletion anomalies, and insertion anomalies**. They do not occur automatically in every object graph; they occur when duplicated data is stored and updated as independent sources of truth.

### 3.3. Functional Dependencies in the Model

When each ID is unique:

\[
\text{customerId} \rightarrow
\{\text{name},\text{email}\}
\]

\[
\text{orderId} \rightarrow
\{\text{customerId},\text{placedAt},\text{amountCents},\text{status}\}
\]

That means name/email functionally depend on the **customer key**, while order fields depend on the **order key**. Mixing both kinds of facts into an order row repeats customer attributes.

### 3.4. Target Normalized Result

~~~text
Customers (authoritative)
  c-101 -> { name: An, email: an@example.test }
  c-102 -> { name: Bình, email: null }
  c-103 -> { name: Chi, email: chi@example.test }

Orders (authoritative)
  o-501 -> { customerId: c-101, placedAt, amountCents, status }
  o-502 -> { customerId: c-101, placedAt, amountCents, status }
  o-503 -> { customerId: c-102, placedAt, amountCents, status }

Secondary index (derived)
  c-101 -> [o-502, o-501]
  c-102 -> [o-503]
  c-103 -> []
~~~

Here secondary ID lists are sorted by `placedAt DESC, id DESC`. This is a **derived** index rebuildable from the Orders table; it is not a third source of truth.

## 4. Data Model Before and After Normalization

### 4.1. Nested Input DTO

~~~typescript
type OrderStatus = "pending" | "paid" | "cancelled";

type LegacyOrder = Readonly<{
  id: string;
  placedAt: string;
  amountCents: number;
  status: OrderStatus;
}>;

type LegacyCustomer = Readonly<{
  id: string;
  name: string;
  email: string | null;
  orders: readonly LegacyOrder[];
}>;
~~~

These types only **describe** the shape; never treat a cast to `LegacyCustomer[]` as runtime validation. Data from JSON/network must be processed starting from `unknown`.

### 4.2. Canonical Entities

~~~typescript
type Customer = Readonly<{
  id: string;
  name: string;
  email: string | null;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  placedAt: string;
  amountCents: number;
  status: OrderStatus;
}>;
~~~

Core difference: `Order` **contains no Customer object** and does not duplicate `name`/`email`. It holds only the foreign key `customerId`. Both entity types can be updated/versioned cleanly without updating bulk copies of customer attributes.

### 4.3. Entity-Relationship Diagram

~~~text
+------------------------+         +-------------------------+
| Customer               | 1     N | Order                   |
|------------------------|<--------|-------------------------|
| PK id                  |         | PK id                   |
| name                   |         | FK customerId           |
| email nullable         |         | placedAt                |
|                        |         | amountCents             |
|                        |         | status                  |
+------------------------+         +-------------------------+

Customer c-103 exists even when it has zero Orders.
Every Order must reference a valid Customer.
~~~

### 4.4. Invariants to Protect

| Invariant ID | Description | Where Checked |
|---|---|---|
| I1 | Customer IDs unique | Decoder and database PK |
| I2 | Order IDs unique across entire table | Decoder and PK |
| I3 | Every `Order.customerId` exists | Normalizer/transaction and FK |
| I4 | `amountCents` non-negative integer | Decoder and CHECK |
| I5 | `status` matches enum | Decoder and CHECK/type |
| I6 | `placedAt` canonical UTC | Decoder and timestamp type |
| I7 | Index contains no nonexistent order IDs | Index built by canonical builder |
| I8 | Every order appears in index exactly once | Index built from order PK |
| I9 | Queries against same snapshot return same results | Ownership/versioning |
| I10 | Customer with no orders returns `[]`; unknown customer ID returns "not found" | API contract |

**Design tests before optimizing:** every normalization or indexing step must preserve these invariants. A faster query that mixes orders from two customers is far worse than any latency difference.

## 5. Designing Keys and Missing Values

### 5.1. Identifiers Must Have Stable Meaning

`id` is not an array element position. Deleting the first element shifts numeric indices; using array indices as external IDs breaks references.

Do not use:

~~~typescript
// Wrong when array position is treated as long-term identity.
const externalOrderId = orders.findIndex(o => o.id === "o-502");
~~~

Instead, keep `Order.id` stable while storage position remains an implementation detail. An `id -> rowIndex` mapping can be used if storing data in SoA, provided the mapping is updated consistently on reorder/delete.

### 5.2. Distinguish Three Situations

| Situation | Interpretation |
|---|---|
| `Customer c-103` exists, has no orders | Query result is an empty list |
| ID `c-999` does not exist | Not found; do not pretend the customer has 0 orders |
| `orders` field missing or `null` when schema requires an array | Schema error; do not turn into an empty list |

In some APIs, nonexistent customer IDs also return `[]` to avoid leaking account existence. That is an **explicit security/API policy**; in this lab we intentionally distinguish them to clarify data semantics.

### 5.3. Do Not Confuse `null` with Empty String

`email: null` means no email stored per schema. `email: ""` is a string yet not a valid email address under the illustrative rules; the decoder rejects it. Never merge these two states casually via truthiness or defaulting operators.

### 5.4. Do Not Use Floating-Point for Money in the Example

`amountCents = 120000` is a count of smallest currency units, not `1,200.00` formatted display. Sum amounts using `bigint` in the TypeScript example to avoid precision loss when totals exceed `number`'s safe integer range.

JSON cannot serialize `bigint` directly; APIs may transmit decimal strings or a money type with an explicit spec. **Never mix cents with major currency units** when aggregating.

## 6. Step 1 — Writing the Decoder to Lock Contracts at the Boundary

Before building indexes, ensure inputs are representable in the canonical model. Silently turning `amountCents: "120000"` into a number, `orders: null` into `[]`, or overwriting duplicate order IDs lets a "fast" index return wrong results silently.

The TypeScript blocks in sections 4, 6, 7, 8, and 9 are written to be **assembled in order into a single file `customerOrderLab.ts`**. Types `LegacyOrder`, `LegacyCustomer`, `Customer`, `Order`, and `OrderStatus` from section 4 are reused in the subsequent code.

### 6.1. Defining Errors with Codes and Paths

~~~typescript
class ContractError extends Error {
  constructor(
    public readonly code: string,
    public readonly path: string
  ) {
    super(code + " at " + path);
    this.name = "ContractError";
  }
}

function fail(code: string, path: string): never {
  throw new ContractError(code, path);
}

const MAX_CUSTOMERS = 100_000;
const MAX_ORDERS_TOTAL = 1_000_000;
const MAX_ORDERS_PER_CUSTOMER = 100_000;
const MAX_AMOUNT_CENTS = 1_000_000_000_000;

const CUSTOMER_KEYS = ["id", "name", "email", "orders"];
const ORDER_KEYS = ["id", "placedAt", "amountCents", "status"];
~~~

Size limits are **illustrative contract bounds**. A production API may enforce lower per-request limits and reject excessive HTTP body sizes and JSON nesting depth **before** loading the entire payload into RAM.

### 6.2. Accepting Only Plain Records with Exact Fields

~~~typescript
function requireRecord(
  value: unknown, path: string
): Record<string, unknown> {
  if (typeof value !== "object" ||
      value === null || Array.isArray(value)) {
    return fail("EXPECTED_OBJECT", path);
  }
  const prototype = Object.getPrototypeOf(value);
  if (prototype !== Object.prototype && prototype !== null) {
    return fail("EXPECTED_PLAIN_OBJECT", path);
  }
  return value as Record<string, unknown>;
}

function hasOwn(value: object, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(value, key);
}

function requireExactKeys(
  value: Record<string, unknown>,
  keys: readonly string[],
  path: string
): void {
  for (const key of keys) {
    if (!hasOwn(value, key)) {
      fail("MISSING_FIELD", path + "." + key);
    }
  }
  for (const key of Object.keys(value)) {
    if (!keys.includes(key)) {
      fail("UNKNOWN_FIELD", path + "." + key);
    }
  }
}
~~~

The example uses a **strict schema**: unknown fields are rejected. In an evolving API with versioning, unknown fields may be accepted under a compatibility policy; define and test that explicitly rather than relying on implicit `JSON.parse` behavior.

### 6.3. Validating IDs, Names, Emails, Dates, and Amounts

~~~typescript
function requireId(value: unknown, path: string): string {
  if (typeof value !== "string" ||
      !/^[a-z][a-z0-9-]{1,63}$/.test(value)) {
    return fail("INVALID_ID", path);
  }
  return value;
}

function requireName(value: unknown, path: string): string {
  if (typeof value !== "string" ||
      value.trim().length === 0 ||
      value.length > 100) {
    return fail("INVALID_NAME", path);
  }
  // Validate only; do not alter identity or display name.
  return value;
}

function requireEmail(value: unknown, path: string): string | null {
  if (value === null) return null;
  if (typeof value !== "string" ||
      value.length > 254 ||
      !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value)) {
    return fail("INVALID_EMAIL", path);
  }
  return value;
}

function requireAmount(value: unknown, path: string): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      Object.is(value, -0) ||
      value < 0 || value > MAX_AMOUNT_CENTS) {
    return fail("INVALID_AMOUNT", path);
  }
  return value;
}

function requirePlacedAt(value: unknown, path: string): string {
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    return fail("INVALID_TIMESTAMP", path);
  }
  const milliseconds = Date.parse(value);
  if (!Number.isFinite(milliseconds) ||
      new Date(milliseconds).toISOString() !== value) {
    return fail("INVALID_TIMESTAMP", path);
  }
  return value;
}

function requireStatus(value: unknown, path: string): OrderStatus {
  if (value !== "pending" &&
      value !== "paid" &&
      value !== "cancelled") {
    return fail("INVALID_STATUS", path);
  }
  return value;
}
~~~

In the example:

- IDs use **lowercase ASCII letters and hyphens**, 2 to 64 characters long. This is a lab choice, not a universal commercial ID rule.
- `name` limits to 100 **UTF-16 code units**, not claiming 100 graphemes or 100 UTF-8 bytes.
- The email regex illustrates a minimal format check; it **does not validate full RFC compliance or verify mailbox existence**, nor replace product email-verification policies.
- Timestamps are round-trip verified with `Date.toISOString()` to reject non-canonical dates or dates silently normalized by the runtime.
- `amountCents: 0` is valid, while `"0"`, `null`, `NaN`, decimals, and negative numbers are rejected.

### 6.4. Why Not Handle Complex Getters or Proxies Here?

Section 6 targets **plain objects produced by `JSON.parse`**, not a sandbox defending against arbitrary JavaScript Proxies, side-effecting getters, or concurrently mutated objects. If a public API accepts `unknown` from untrusted in-process JavaScript code, consider snapshot/copy policies, rejecting accessor descriptors, resource caps, and side-effect isolation.

On a server, the HTTP/parser layer must also reject oversized bodies, duplicate JSON object keys if required by protocol, and parser hazards before calling the normalizer. Standard `JSON.parse` discards overridden duplicate keys.

## 7. Step 2 — Defining Indexes and the Canonical Query API

We need two primary-key maps and one secondary index by customer. However, **never return mutable `Map`s externally** assuming TypeScript's `ReadonlyMap` provides runtime protection.

### 7.1. Query Result Types

~~~typescript
type OrderCursor = Readonly<{
  snapshotVersion: number;
  placedAt: string;
  id: string;
}>;

type OrderPage = Readonly<{
  items: readonly Order[];
  nextCursor: OrderCursor | null;
}>;

type CustomerOrderQueries = Readonly<{
  snapshotVersion: number;
  customerCount: number;
  orderCount: number;
  getCustomer: (id: string) => Customer | undefined;
  getOrder: (id: string) => Order | undefined;
  listOrders: (customerId: string) =>
    readonly Order[] | undefined;
  paidTotalCents: (customerId: string) =>
    bigint | undefined;
  pageOrders: (
    customerId: string,
    limit: number,
    after?: OrderCursor
  ) => OrderPage | undefined;
}>;
~~~

Two intentional choices:

- `listOrders("c-103")` returns an empty array, whereas `listOrders("c-999")` returns `undefined`.
- `paidTotalCents` returns `bigint` because summing multiple `amountCents` values can exceed JavaScript `number`'s safe integer range. Callers format to decimal strings when emitting JSON.

### 7.2. Query Ordering Must Be Deterministic

Orders are sorted by:

~~~sql
ORDER BY placed_at DESC, id DESC
~~~

Because `placedAt` uses a fixed canonical UTC format, lexicographical string comparison matches chronological order within that scope. `Order.id` acts as tie-breaker when two orders share the exact same timestamp, preventing unstable page order.

~~~typescript
function compareOrderDesc(
  a: Pick<Order, "placedAt" | "id">,
  b: Pick<Order, "placedAt" | "id">
): number {
  if (a.placedAt !== b.placedAt) {
    return a.placedAt > b.placedAt ? -1 : 1;
  }
  if (a.id === b.id) return 0;
  return a.id > b.id ? -1 : 1;
}
~~~

The `ordersByCustomerId` index sorts each group once using this comparator. Rely on the explicit comparator rather than `Map` insertion order or assuming IDs increase chronologically.

## 8. Step 3 — Normalizing Data and Building Indexes Once

Workflow:

~~~text
Input unknown / JSON array
        |
        v
Validate root array, record shape, scalar fields
        |
        v
Customers: Map<customerId, Customer>
Orders:    Map<orderId, Order>
        |
        v
For each order:
  derive customerId from its parent Customer
  verify unique order ID
  append to group of this customer
        |
        v
Sort each group's orders by (placedAt DESC, id DESC)
        |
        v
Freeze canonical records, lists, query facade
        |
        v
Publish one consistent snapshot
~~~

### 8.1. Main Normalizer

~~~typescript
function normalizeLegacy(
  input: unknown,
  snapshotVersion = 1
): CustomerOrderQueries {
  if (!Number.isSafeInteger(snapshotVersion) ||
      snapshotVersion < 1) {
    return fail("INVALID_VERSION", "snapshotVersion");
  }
  if (!Array.isArray(input) || input.length > MAX_CUSTOMERS) {
    return fail("INVALID_CUSTOMERS", "root");
  }

  const customerById = new Map<string, Customer>();
  const orderById = new Map<string, Order>();
  const grouped = new Map<string, Order[]>();

  for (let i = 0; i < input.length; i++) {
    const path = "root[" + i + "]";
    const rawCustomer = requireRecord(input[i], path);
    requireExactKeys(rawCustomer, CUSTOMER_KEYS, path);

    const customer: Customer = Object.freeze({
      id: requireId(rawCustomer.id, path + ".id"),
      name: requireName(rawCustomer.name, path + ".name"),
      email: requireEmail(rawCustomer.email, path + ".email")
    });

    if (customerById.has(customer.id)) {
      return fail("DUPLICATE_CUSTOMER_ID", path + ".id");
    }
    customerById.set(customer.id, customer);

    const rawOrders = rawCustomer.orders;
    if (!Array.isArray(rawOrders) ||
        rawOrders.length > MAX_ORDERS_PER_CUSTOMER) {
      return fail("INVALID_ORDERS", path + ".orders");
    }

    const thisCustomersOrders: Order[] = [];
    grouped.set(customer.id, thisCustomersOrders);
    for (let j = 0; j < rawOrders.length; j++) {
      const opath = path + ".orders[" + j + "]";
      const rawOrder = requireRecord(rawOrders[j], opath);
      requireExactKeys(rawOrder, ORDER_KEYS, opath);

      const order: Order = Object.freeze({
        id: requireId(rawOrder.id, opath + ".id"),
        customerId: customer.id,
        placedAt: requirePlacedAt(
          rawOrder.placedAt, opath + ".placedAt"
        ),
        amountCents: requireAmount(
          rawOrder.amountCents, opath + ".amountCents"
        ),
        status: requireStatus(rawOrder.status, opath + ".status")
      });

      if (orderById.has(order.id)) {
        return fail("DUPLICATE_ORDER_ID", opath + ".id");
      }
      if (orderById.size >= MAX_ORDERS_TOTAL) {
        return fail("TOO_MANY_ORDERS", opath);
      }
      orderById.set(order.id, order);
      thisCustomersOrders.push(order);
    }
  }

  // Do not mutate input arrays; these are fresh builder arrays.
  const ordersByCustomerId =
    new Map<string, readonly Order[]>();
  for (const [customerId, orders] of grouped) {
    orders.sort(compareOrderDesc);
    ordersByCustomerId.set(
      customerId, Object.freeze(orders.slice())
    );
  }

  // Return query facade, never expose internal Maps to callers.
  return makeQueryFacade(
    snapshotVersion, customerById, orderById,
    ordersByCustomerId
  );
}
~~~

Because of the **parent–child relationship in the nested payload**, the builder safely assigns `order.customerId` from the already-validated `customer.id`. When importing flat independent Orders tables, **foreign keys must be checked** because inputs may reference nonexistent `customerId`s; see the dedicated check and exercise later.

### 8.2. Ownership Characteristics

- `customerById` and `orderById` are constructed locally and never exposed through the public API.
- Every `Customer` and `Order` is a fresh object built from validated scalars and `Object.freeze`d.
- Order groups are freshly built, sorted, and frozen prior to publication.
- No references to mutable input `orders[]` arrays are kept.
- `makeQueryFacade` returns read-only closures with no methods to mutate maps.

This establishes a **read-only snapshot at this API boundary**, not a proof that arbitrary external JavaScript objects are deeply immutable. In worker/shared-memory environments or when defending against malicious same-process code, dedicated ownership/isolation models and runtime controls are needed.

## 9. Step 4 — Implementing the Query Facade, Aggregates, and Pagination

### 9.1. Validating a Cursor from an Untrusted Request

A pagination cursor must belong to **the right snapshot** and **the right customer**. Never accept an arbitrary `placedAt` and filter customer orders without verifying the cursor.

~~~typescript
function requireCursor(
  value: unknown,
  snapshotVersion: number,
  customerId: string,
  orderById: ReadonlyMap<string, Order>
): OrderCursor {
  const raw = requireRecord(value, "cursor");
  requireExactKeys(
    raw, ["snapshotVersion", "placedAt", "id"], "cursor"
  );
  if (raw.snapshotVersion !== snapshotVersion) {
    return fail("STALE_CURSOR", "cursor.snapshotVersion");
  }
  const id = requireId(raw.id, "cursor.id");
  const placedAt = requirePlacedAt(
    raw.placedAt, "cursor.placedAt"
  );
  const anchor = orderById.get(id);
  if (anchor === undefined ||
      anchor.customerId !== customerId ||
      anchor.placedAt !== placedAt) {
    return fail("INVALID_CURSOR", "cursor");
  }
  return Object.freeze({ snapshotVersion, placedAt, id });
}
~~~

`snapshotVersion` in this lab is the logical version at build time. It detects **cursors from another snapshot** if the app increments version on changes. In HTTP APIs, versions may need to be bound inside tokens, cryptographically signed, or looked up server-side; a client-constructed object cannot prove authorization. **Always enforce customer/tenant authorization at the application layer**; never treat a valid cursor as authorization.

### 9.2. Primary-Key and Secondary-Index Queries

~~~typescript
function makeQueryFacade(
  snapshotVersion: number,
  customerById: ReadonlyMap<string, Customer>,
  orderById: ReadonlyMap<string, Order>,
  ordersByCustomerId: ReadonlyMap<string, readonly Order[]>
): CustomerOrderQueries {
  const facade: CustomerOrderQueries = {
    snapshotVersion,
    customerCount: customerById.size,
    orderCount: orderById.size,

    getCustomer: id => customerById.get(id),
    getOrder: id => orderById.get(id),
    listOrders: customerId => ordersByCustomerId.get(customerId),

    paidTotalCents: customerId => {
      const rows = ordersByCustomerId.get(customerId);
      if (rows === undefined) return undefined;
      let total = 0n;
      for (const row of rows) {
        if (row.status === "paid") {
          total += BigInt(row.amountCents);
        }
      }
      return total;
    },

    pageOrders: (customerId, limit, after) => {
      const rows = ordersByCustomerId.get(customerId);
      if (rows === undefined) return undefined;
      if (!Number.isSafeInteger(limit) ||
          limit < 1 || limit > 100) {
        return fail("INVALID_PAGE_SIZE", "limit");
      }

      let start = 0;
      if (after !== undefined) {
        const cursor = requireCursor(
          after, snapshotVersion, customerId, orderById
        );

        // Rows are sorted DESC. Find first position
        // strictly AFTER cursor under the same comparator.
        let low = 0;
        let high = rows.length;
        while (low < high) {
          const mid = low + Math.floor((high - low) / 2);
          if (compareOrderDesc(rows[mid], cursor) <= 0) {
            low = mid + 1;
          } else {
            high = mid;
          }
        }
        start = low;
      }

      const items = Object.freeze(
        rows.slice(start, start + limit)
      );
      const hasMore = start + items.length < rows.length;
      const nextCursor = hasMore
        ? Object.freeze({
            snapshotVersion,
            placedAt: items[items.length - 1].placedAt,
            id: items[items.length - 1].id
          })
        : null;

      return Object.freeze({ items, nextCursor });
    }
  };
  return Object.freeze(facade);
}
~~~

### 9.3. Operation Complexity

| Operation | Implementation | Expected / Estimated Cost |
|---|---|---|
| `getCustomer(id)` | `Map.get` | O(1) average |
| `getOrder(id)` | `Map.get` | O(1) average |
| `listOrders(customerId)` | Return prebuilt group | O(1) average to fetch reference, O(K) to iterate/emit K items |
| `paidTotalCents(customerId)` | Scan K orders of one customer | O(K), avoids scanning all M orders |
| `pageOrders(id,limit,after)` | Map + binary search cursor + slice | O(log K + pageSize), once index is sorted |
| Build two Maps | One pass over customers/orders | O(C + M) average |
| Sort groups in index | Sort per customer | Sum O(Σ Kc log Kc), bounded by O(M log M) |
| Index memory | Reference arrays per group | O(C + M) beyond the two Maps |

Here `C` is customer count, `M` is total orders, and `K` is the queried customer's orders. Costs of `Object.freeze`, object creation, Map allocations, GC, and caches are hidden by Big-O notation. Calling `listOrders` does not copy arrays: it returns the **frozen array** belonging to the snapshot, avoiding allocations on every query.

### 9.4. Why Pagination Needs a Tie-Breaker

Suppose:

~~~text
Order o-901: 2026-12-03T11:30:00.000Z
Order o-902: 2026-12-03T11:30:00.000Z
Order o-903: 2026-12-02T08:00:00.000Z
~~~

If paginating solely by `placedAt`, two orders sharing a timestamp can be duplicated or skipped on the next page. `(placedAt DESC, id DESC)` establishes a **total order** because `Order.id` is unique.

In this lab, cursors point into a frozen snapshot. In live systems where orders are deleted/edited between page fetches, define cursor expiration/snapshot retention or "latest keyset page" semantics; never claim automatic snapshot isolation merely from using a cursor.

### 9.5. Why Aren't Totals Cached Up Front?

`paidTotalCents` scans the customer's indexed orders. For continuous total queries, a **materialized aggregate** `paidTotalByCustomerId` can achieve near-O(1) reads. Yet that aggregate is **derived data that must stay consistent** whenever an order changes status, amount, customer, or is deleted.

In the core lab, correctness and simplicity come first: `ordersByCustomerId` already cuts scanning from M total orders down to K customer orders. Add an aggregate index only after profiling confirms recomputation is a bottleneck and proper update/transaction handling is in place.

## 10. Step 5 — Fixtures, Sample Queries, and Expected Output

### 10.1. Test Data Including a Customer Without Orders

~~~typescript
function sampleLegacy(): LegacyCustomer[] {
  return [
    {
      id: "c-101",
      name: "An",
      email: "an@example.test",
      orders: [
        {
          id: "o-501",
          placedAt: "2026-12-01T09:00:00.000Z",
          amountCents: 120000,
          status: "paid"
        },
        {
          id: "o-502",
          placedAt: "2026-12-03T11:30:00.000Z",
          amountCents: 0,
          status: "pending"
        }
      ]
    },
    {
      id: "c-102",
      name: "Bình",
      email: null,
      orders: [
        {
          id: "o-503",
          placedAt: "2026-12-02T08:00:00.000Z",
          amountCents: 9900,
          status: "cancelled"
        }
      ]
    },
    {
      id: "c-103",
      name: "Chi",
      email: "chi@example.test",
      orders: []
    }
  ];
}

function check(ok: boolean, label: string): void {
  if (!ok) throw new Error("ASSERT_FAILED: " + label);
}

const store = normalizeLegacy(sampleLegacy(), 7);
check(store.snapshotVersion === 7, "version");
check(store.customerCount === 3, "customerCount");
check(store.orderCount === 3, "orderCount");
check(store.getCustomer("c-101")?.name === "An", "customer");
check(store.getOrder("o-503")?.customerId === "c-102", "foreign key");

const c101Orders = store.listOrders("c-101");
check(
  c101Orders?.map(o => o.id).join(",") === "o-502,o-501",
  "sorted list"
);
check(store.listOrders("c-103")?.length === 0, "empty orders");
check(store.listOrders("c-999") === undefined, "unknown customer");
check(store.paidTotalCents("c-101") === 120000n, "paid total");
check(store.paidTotalCents("c-102") === 0n, "cancelled not paid");
check(store.paidTotalCents("c-103") === 0n, "no orders");

const firstPage = store.pageOrders("c-101", 1);
check(firstPage?.items[0].id === "o-502", "page 1");
check(
  firstPage !== undefined && firstPage.nextCursor !== null,
  "next cursor"
);
const secondPage = store.pageOrders(
  "c-101", 1, firstPage?.nextCursor ?? undefined
);
check(secondPage?.items[0].id === "o-501", "page 2");
check(secondPage?.nextCursor === null, "last page");

console.log("PASS: normalization, index, totals, paging");
~~~

### 10.2. Expected Logical Output

~~~text
customerCount = 3
orderCount    = 3
orders(c-101) = [o-502, o-501]
orders(c-102) = [o-503]
orders(c-103) = []
orders(c-999) = NOT_FOUND
paidTotal(c-101) = 120000 cents
paidTotal(c-102) = 0 cents
page(c-101, 1): o-502 -> next cursor -> o-501
~~~

To run, assemble the specified TypeScript blocks in order inside one file. In an environment with TypeScript:

~~~bash
tsc --strict --target ES2022 --lib ES2022,DOM \
  --module commonjs customerOrderLab.ts
node customerOrderLab.js
~~~

In Windows PowerShell, write the `tsc` command on a single line instead of using POSIX `\` line continuation. The first milestone of the lab is seeing:

~~~text
PASS: normalization, index, totals, paging
~~~

This is the **expected output when the code runs cleanly**, not a claim that the code was executed while authoring this lesson. Compiler/runtime checks in STEP_6 or your local environment verify actual execution.

## 11. Step 6 — Negative Tests: Bad Data Must Not Enter Indexes

A normalizer tested only on valid data is insufficient. **Rejected inputs** must emit stable error codes without publishing any partial snapshot.

### 11.1. Error-Code Assertion Helpers

Append to `customerOrderLab.ts`:

~~~typescript
function expectReject(
  payload: unknown, expectedCode: string
): void {
  let actualCode = "NO_ERROR";
  try {
    normalizeLegacy(payload);
  } catch (error) {
    if (!(error instanceof ContractError)) throw error;
    actualCode = error.code;
  }
  check(
    actualCode === expectedCode,
    "expected " + expectedCode + ", got " + actualCode
  );
}

function expectQueryReject(
  operation: () => unknown, expectedCode: string
): void {
  let actualCode = "NO_ERROR";
  try {
    operation();
  } catch (error) {
    if (!(error instanceof ContractError)) throw error;
    actualCode = error.code;
  }
  check(
    actualCode === expectedCode,
    "query expected " + expectedCode + ", got " + actualCode
  );
}

function alterFirstOrder(
  changes: Record<string, unknown>
): unknown {
  const customers = sampleLegacy();
  return customers.map((customer, index) => {
    if (index !== 0) return customer;
    return {
      ...customer,
      orders: customer.orders.map((order, orderIndex) =>
        orderIndex === 0 ? { ...order, ...changes } : order
      )
    };
  });
}
~~~

### 11.2. Runnable Failure Matrix

~~~typescript
expectReject(null, "INVALID_CUSTOMERS");
expectReject({}, "INVALID_CUSTOMERS");

const duplicateCustomers = sampleLegacy();
expectReject(
  [...duplicateCustomers, duplicateCustomers[0]],
  "DUPLICATE_CUSTOMER_ID"
);

const duplicateOrders = sampleLegacy();
expectReject([
  duplicateOrders[0],
  {
    ...duplicateOrders[1],
    orders: [
      ...duplicateOrders[1].orders,
      { ...duplicateOrders[0].orders[0] }
    ]
  },
  duplicateOrders[2]
], "DUPLICATE_ORDER_ID");

expectReject([
  { id: "c-900", name: "Missing orders", email: null }
], "MISSING_FIELD");

expectReject([
  {
    id: "c-900",
    name: "Invalid orders type",
    email: null,
    orders: null
  }
], "INVALID_ORDERS");

expectReject([
  {
    id: "c-900", name: "Customer", email: "",
    orders: []
  }
], "INVALID_EMAIL");

expectReject([
  {
    id: "C-900", name: "Customer", email: null,
    orders: []
  }
], "INVALID_ID");

expectReject(
  alterFirstOrder({ amountCents: -1 }),
  "INVALID_AMOUNT"
);
expectReject(
  alterFirstOrder({ amountCents: 1.5 }),
  "INVALID_AMOUNT"
);
expectReject(
  alterFirstOrder({ amountCents: "120000" }),
  "INVALID_AMOUNT"
);
expectReject(
  alterFirstOrder({ amountCents: null }),
  "INVALID_AMOUNT"
);
expectReject(
  alterFirstOrder({ placedAt: "2026-02-30T00:00:00.000Z" }),
  "INVALID_TIMESTAMP"
);
expectReject(
  alterFirstOrder({ status: "delivered" }),
  "INVALID_STATUS"
);
expectReject(
  alterFirstOrder({ unexpected: true }),
  "UNKNOWN_FIELD"
);

// Same snapshot: cursor cannot be reused across version/customer.
const safePage = store.pageOrders("c-101", 1);
const cursor = safePage?.nextCursor;
check(cursor !== undefined && cursor !== null, "cursor exists");
if (cursor !== undefined && cursor !== null) {
  expectQueryReject(
    () => store.pageOrders("c-101", 1, {
      ...cursor, snapshotVersion: 6
    }),
    "STALE_CURSOR"
  );
  expectQueryReject(
    () => store.pageOrders("c-102", 1, cursor),
    "INVALID_CURSOR"
  );
}
expectQueryReject(
  () => store.pageOrders("c-101", 0),
  "INVALID_PAGE_SIZE"
);

console.log("PASS: invalid input and cursor tests");
~~~

Expected output:

~~~text
PASS: invalid input and cursor tests
~~~

### 11.3. Also Test Valid Boundary Cases

Do not test only rejections. The following valid cases must be accepted:

- `root=[]`: two empty tables, zero customers/orders.
- `orders=[]`: customer exists with an empty order list.
- `email=null`: valid, distinct from empty string email.
- `amountCents=0`: valid, distinct from negative numbers and string `"0"`.
- Two orders with different IDs sharing a timestamp: sorted by `id DESC` for deterministic order.
- Unsorted order list in input payload: normalizer does not mutate input order, yet output index has canonical order.
- Pages with `limit=1`, `limit=100`, final page, and customer with zero orders.
- A customer with multiple orders that are all `pending/cancelled`: paid total equals `0n`.

A test suite containing only negative cases can leave validators **too strict**, silently rejecting valid data without the learner noticing.

### 11.4. Testing Payload Aliasing

JSON inputs are mutable objects. After normalization, mutating the payload **must not alter the published snapshot**:

~~~typescript
const mutableInput = JSON.parse(
  JSON.stringify(sampleLegacy())
) as Array<{
  name: string;
  orders: Array<{ amountCents: number }>;
}>;

const immutableView = normalizeLegacy(mutableInput, 8);
mutableInput[0].name = "Name changed after build";
mutableInput[0].orders[0].amountCents = 1;

check(
  immutableView.getCustomer("c-101")?.name === "An",
  "customer alias leaked"
);
check(
  immutableView.getOrder("o-501")?.amountCents === 120000,
  "order alias leaked"
);
check(
  Object.isFrozen(immutableView.getCustomer("c-101")),
  "customer should be frozen"
);
check(
  Object.isFrozen(immutableView.listOrders("c-101")),
  "index list should be frozen"
);
~~~

In this test, the type cast describes **the test payload constructed from JSON**, not trusting data off the network. `normalizeLegacy` still takes `unknown` and validates at runtime.

## 12. Step 7 — Two-Table Data: Checking Foreign Keys Directly

In a nested payload, each order's `customerId` is derived from its parent node. Yet when reading two independent tables, an order may point to a missing or deleted customer.

### 12.1. Orphan Data Case

~~~text
Customers:
  c-101
  c-102

Orders:
  o-501 -> c-101   OK
  o-777 -> c-999   ORPHAN: c-999 does not exist
~~~

When using two SQL tables with an FK, the transaction rejects inserting order `o-777`. When using CSVs, message buses, caches, or in-memory imports, enforce referential integrity at that ingestion path.

### 12.2. Uniqueness and Reference Verification Function

This checks **relationships** across records whose schemas/types were already validated from separate sources. It does not replace a raw JSON decoder:

~~~typescript
function checkNormalizedReferences(
  customers: readonly Customer[],
  orders: readonly Order[]
): void {
  const knownCustomers = new Set<string>();
  for (let i = 0; i < customers.length; i++) {
    const id = customers[i].id;
    if (knownCustomers.has(id)) {
      fail("DUPLICATE_CUSTOMER_ID", "customers[" + i + "].id");
    }
    knownCustomers.add(id);
  }

  const knownOrders = new Set<string>();
  for (let i = 0; i < orders.length; i++) {
    const order = orders[i];
    if (knownOrders.has(order.id)) {
      fail("DUPLICATE_ORDER_ID", "orders[" + i + "].id");
    }
    knownOrders.add(order.id);
    if (!knownCustomers.has(order.customerId)) {
      fail("ORPHAN_ORDER", "orders[" + i + "].customerId");
    }
  }
}

const knownCustomer = store.getCustomer("c-101");
check(knownCustomer !== undefined, "known customer");
if (knownCustomer !== undefined) {
  const foreignOrder: Order = Object.freeze({
    id: "o-777",
    customerId: "c-999",
    placedAt: "2026-12-04T00:00:00.000Z",
    amountCents: 100,
    status: "paid"
  });

  expectQueryReject(
    () => checkNormalizedReferences(
      [knownCustomer], [foreignOrder]
    ),
    "ORPHAN_ORDER"
  );
}
console.log("PASS: orphan reference rejected");
~~~

### 12.3. Policy When a Customer Is Deleted

Choose a policy before writing SQL or cache updates:

| Policy | Meaning | What Must Be Checked |
|---|---|---|
| **RESTRICT/NO ACTION** | Disallow deleting a customer with referencing orders | FK blocks deletion |
| **CASCADE** | Automatically delete all the customer's orders | Risk of wiping transaction history; requires explicit business approval |
| **Soft delete** | Keep customer/orders, mark customer inactive | Queries and authorization must handle inactive status |
| **Separate personal data** | Retain order history while erasing/anonymizing PII per policy | Do not break references or violate retention requirements |

In this lab, we **forbid hard-deleting customers who have orders**. Never enable `CASCADE` out of habit on historically meaningful transaction data.

### 12.4. Do Not Substitute FK for Authorization

An FK proves **an ID exists**, not that the caller is permitted to view that customer's orders. In multi-tenant systems, keys and FKs should carry tenant scope or equivalent isolation, such as `(tenantId, customerId)`. Every API-layer query must enforce access control.

## 13. Step 8 — Normalized SQL Schema with PK, FK, and Composite Index

We translate the same logical model to two relational tables. The SQL below uses **illustrative PostgreSQL syntax**; table names and data types should be adapted to your actual database/runtime.

### 13.1. DDL for the Customers Table

~~~sql
CREATE TABLE customers (
    id        TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email     TEXT NULL,
    CONSTRAINT customer_id_format
        CHECK (id ~ '^[a-z][a-z0-9-]{1,63}$'),
    CONSTRAINT customer_name_nonblank
        CHECK (char_length(btrim(full_name)) BETWEEN 1 AND 100)
);
~~~

`PRIMARY KEY` already guarantees `id` is both **NOT NULL** and unique. Do not create a redundant second unique index on `id` just from forgetting that PK creates an index.

Name/email contracts in TypeScript and SQL should be reviewed for Unicode differences: JavaScript `String.length` counts UTF-16 code units, PostgreSQL `char_length` counts characters per DB representation, and `trim`/`btrim` may treat whitespace classes differently. Both examples enforce core constraints yet **do not claim absolute equivalence across all Unicode strings**. Real systems must standardize length/normalization definitions and test cross-platform.

### 13.2. DDL for the Orders Table

~~~sql
CREATE TABLE orders (
    id           TEXT PRIMARY KEY,
    customer_id  TEXT NOT NULL,
    placed_at    TIMESTAMPTZ NOT NULL,
    amount_cents BIGINT NOT NULL,
    status       TEXT NOT NULL,

    CONSTRAINT order_id_format
        CHECK (id ~ '^[a-z][a-z0-9-]{1,63}$'),
    CONSTRAINT order_amount_bounds
        CHECK (amount_cents BETWEEN 0 AND 1000000000000),
    CONSTRAINT order_status_valid
        CHECK (status IN ('pending', 'paid', 'cancelled')),
    CONSTRAINT order_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);
~~~

In SQL, `TIMESTAMPTZ` stores a timezone-aware **instant**; it does not preserve the literal input ISO string with `Z` as the TypeScript snapshot does. When emitting JSON, the backend should format to canonical UTC ISO-8601 at the contracted precision. PostgreSQL preserves microsecond precision whereas the TypeScript example requires exact milliseconds, so production systems need consistent precision/timezone policies.

### 13.3. Composite Index for Queries by Customer and Time

~~~sql
CREATE INDEX orders_customer_time_id_idx
ON orders (customer_id, placed_at DESC, id DESC);
~~~

This index serves queries with:

~~~sql
WHERE customer_id = $1
ORDER BY placed_at DESC, id DESC
~~~

It leads with `customer_id` to filter to the target group, followed by the required display order. The `orders` table still keeps its primary key on `id` for single-order lookups.

**Never assume a composite index is always chosen:** the query planner may pick a sequential scan on small tables, skewed statistics, or differing queries. Use `EXPLAIN` and real measurements to inspect plans. Indexes can **speed up reads in certain workloads** while adding storage footprint and insert/update/delete overhead.

### 13.4. Inserting Fixtures into the Database Transactionally

~~~sql
BEGIN;

INSERT INTO customers (id, full_name, email) VALUES
    ('c-101', 'An', 'an@example.test'),
    ('c-102', 'Bình', NULL),
    ('c-103', 'Chi', 'chi@example.test');

INSERT INTO orders
    (id, customer_id, placed_at, amount_cents, status)
VALUES
    ('o-501', 'c-101', '2026-12-01T09:00:00.000Z', 120000, 'paid'),
    ('o-502', 'c-101', '2026-12-03T11:30:00.000Z', 0, 'pending'),
    ('o-503', 'c-102', '2026-12-02T08:00:00.000Z', 9900, 'cancelled');

COMMIT;
~~~

Run this SQL on an **empty or isolated test database**. If IDs already exist, `PRIMARY KEY` rejects them; do not blindly replace with `ON CONFLICT DO NOTHING`, as that masks duplicate data needing investigation.

### 13.5. Testing DB Constraints, Not Just Application Code

In an isolated test environment, verify that the following **is rejected by FK**:

~~~sql
INSERT INTO orders
    (id, customer_id, placed_at, amount_cents, status)
VALUES
    ('o-777', 'c-999', '2026-12-04T00:00:00Z', 100, 'paid');
~~~

Likewise test inserting duplicate `customers.id`, `orders.id`, negative amounts, and unknown statuses. After an error inside a PostgreSQL transaction, issue `ROLLBACK` before continuing with subsequent tests.

Do not rely solely on fake repositories to claim DB constraints work. Integration tests must run against the **actual database engine/configuration** when verifying FKs, transaction isolation, and index behavior.

## 14. Step 9 — Writing SQL Queries That Use Indexes Effectively

### 14.1. Lookup One Customer or One Order

~~~sql
SELECT id, full_name, email
FROM customers
WHERE id = $1;

SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE id = $1;
~~~

Both queries use **primary keys**. No join to `customers` is needed to return an order if the caller only needs `customerId`.

### 14.2. Querying All Orders for a Customer

~~~sql
SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE customer_id = $1
ORDER BY placed_at DESC, id DESC;
~~~

For `$1 = 'c-101'`, expected order is `o-502` then `o-501`. However, if the customer does not exist, this query also returns **0 rows**, matching a customer with 0 orders.

**To preserve the lab contract**, the application layer must verify `customers.id` exists when distinguishing those two states, or design an API response with explicit existence metadata. Never infer customer existence solely from finding zero orders.

### 14.3. Counting Orders per Customer

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE customer_id = $1
GROUP BY customer_id;
~~~

Note that this query returns zero rows when the customer exists without orders. To return 0 for existing customers, use:

~~~sql
SELECT c.id,
       COUNT(o.id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.id
WHERE c.id = $1
GROUP BY c.id;
~~~

Using `COUNT(o.id)` instead of `COUNT(*)` returns 0 when `LEFT JOIN` yields a null-padded order row. When the customer does not exist, no row is returned—matching `undefined` in the TypeScript API.

### 14.4. Summing Paid Orders

~~~sql
SELECT c.id,
       COALESCE(
           SUM(o.amount_cents)
               FILTER (WHERE o.status = 'paid'),
           0
       ) AS paid_total_cents
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.id
WHERE c.id = $1
GROUP BY c.id;
~~~

PostgreSQL typically returns `SUM(BIGINT)` as `NUMERIC`; on the backend, handle it as decimal/bigint or string per driver and contract. Never coerce large sums into JavaScript `number` and lose precision.

**Verify case `c-103`:** the query must return one row with total 0; `c-999` returns zero rows.

### 14.5. Keyset Pagination Instead of Deep OFFSET

First page:

~~~sql
SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE customer_id = $1
ORDER BY placed_at DESC, id DESC
LIMIT $2;
~~~

Next page, using a cursor with `placed_at` and `id`:

~~~sql
SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE customer_id = $1
  AND (placed_at, id) < ($2::timestamptz, $3::text)
ORDER BY placed_at DESC, id DESC
LIMIT $4;
~~~

When both sort columns are descending, row-value `<` selects records **strictly after the cursor**. Verify tuple comparison syntax and planner support for your DB engine/version; mixed ASC/DESC ordering requires a different predicate.

In the API, **bound `LIMIT`**, verify the cursor belongs to the authorized customer, and manage snapshot versions. Keyset pagination avoids skipping large row counts compared to high `OFFSET` in many scenarios, yet does not by itself provide snapshot isolation across separate HTTP requests/transactions.

### 14.6. Checking Query Plans and Write Overhead

In a test database with representative data:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE customer_id = 'c-101'
ORDER BY placed_at DESC, id DESC
LIMIT 20;
~~~

`EXPLAIN ANALYZE` **actually executes the query**, consuming CPU/I/O and potentially impacting systems. Run only where permitted, preferably in test environments. On tiny tables, sequential scan can be optimal; when data is large and selective, an index may help.

Also monitor `INSERT/UPDATE/DELETE`: composite indexes must be maintained when orders are inserted, change `customer_id` or `placed_at`, or are deleted. **Indexes are not free.**

## 15. Step 10 — Updating Relationships Without Leaving Stale Indexes

We now have a queryable snapshot. What happens when a new order arrives or a customer updates their name?

### 15.1. Separating Source of Truth from Derived Data

~~~text
Authoritative tables:
  Customers + Orders
        |
        | Build/maintain
        v
Derived query indexes:
  customerById
  orderById
  ordersByCustomerId
        |
        v
Query snapshot version 7
~~~

If order `o-504` for `c-101` is added only to `orderById` without adding the new ID to `ordersByCustomerId`, then:

- `getOrder("o-504")` returns data.
- `listOrders("c-101")` omits `o-504`.

Two queries against the same snapshot contradict each other. This is an **index-vs-source invariant bug**, not a speed issue.

### 15.2. Simple Lab Approach: Build a New Snapshot and Publish

An easy-to-reason-about and testable approach:

~~~text
Snapshot v7 (readers active)
       |
       | receive change batch
       v
Validate all changes
       |
Build Customers v8 + Orders v8 + indexes v8
       |
Verify invariants / reconcile
       |
Publish one reference to snapshot v8
       |
Old readers finish on v7;
new readers use v8.
~~~

In a single JavaScript process with an event loop and no shared mutable memory, you can swap the reference to a completely built query facade at a controlled publication point. Across multiple processes, shared memory, or distributed caches, proper versioning/transactions/pub-sub are needed; **assigning a JS variable does not switch snapshots atomically across servers**.

### 15.3. Illustrating Atomic Complete-Snapshot Publication

The code below reuses the same normalizer. Here the input is **the full new dataset**, not a patch:

~~~typescript
class SnapshotRegistry {
  private current: CustomerOrderQueries;

  constructor(initialPayload: unknown) {
    this.current = normalizeLegacy(initialPayload, 1);
  }

  read(): CustomerOrderQueries {
    return this.current;
  }

  replaceAll(nextPayload: unknown): void {
    const version = this.current.snapshotVersion + 1;
    if (!Number.isSafeInteger(version)) {
      fail("INVALID_VERSION", "nextVersion");
    }

    // May throw ContractError; old snapshot stays untouched.
    const next = normalizeLegacy(nextPayload, version);
    this.current = next;
  }
}

const registry = new SnapshotRegistry(sampleLegacy());
const oldSnapshot = registry.read();
const changed = sampleLegacy().map(customer =>
  customer.id === "c-101"
    ? { ...customer, name: "An New" }
    : customer
);
registry.replaceAll(changed);
const newSnapshot = registry.read();

check(oldSnapshot.snapshotVersion === 1, "old version");
check(newSnapshot.snapshotVersion === 2, "new version");
check(oldSnapshot.getCustomer("c-101")?.name === "An",
      "old snapshot mutated");
check(newSnapshot.getCustomer("c-101")?.name === "An New",
      "new snapshot not published");
~~~

**Limitation:** this code has no compare-and-set or cross-thread/cross-process transactions, does not handle competing writers, and does not automatically reclaim old snapshots. It illustrates snapshot publication in the lab, **not a distributed data store**.

### 15.4. When Data Is Large, Rebuilding Everything Every Time Does Not Scale

With tens of millions of orders, rebuilding all Maps and re-sorting every group after one new order is costly in CPU/RAM. Advanced strategies include:

- Letting the database manage `B-tree` indexes and FKs inside transactions.
- Using **incremental index updates** within a transaction or exclusive write ownership.
- Copy-on-write on **affected customer groups only**, reusing unchanged groups where structures allow.
- Snapshot versioning, event logs, and asynchronous rebuilds with version gates.
- Maintaining ordered index structures if frequent inserts land mid-group in huge lists.

Each involves trade-offs across update throughput, read latency, memory, and complexity. Never compromise consistency between `orderById` and `ordersByCustomerId` just to reduce rebuild work.

### 15.5. SQL Transactions When Updating Relationships

Creating an order should be atomic:

~~~sql
BEGIN;

INSERT INTO orders
    (id, customer_id, placed_at, amount_cents, status)
VALUES
    ('o-504', 'c-101', '2026-12-05T06:00:00Z', 18000, 'pending');

COMMIT;
~~~

The PK blocks duplicate order IDs, the FK blocks nonexistent customers, and CHECKs block invalid amounts/statuses. The database maintains its indexes inside the transaction per engine semantics; the application does not manually patch a hand-rolled Map to maintain SQL composite indexes.

To reassign an order from `c-101` to `c-102`, update the foreign key within **a single transaction** after checking authorization and business rules allow moving orders. Never manually "delete from index A" and then "insert into index B" in two steps where readers can observe an intermediate state.

## 16. Concurrency, Versioning, and Retries

Suppose two staff members concurrently edit the same order:

~~~text
Database:
  o-501 status=pending, version=4

Writer A reads version=4 -> wants paid
Writer B reads version=4 -> wants cancelled
~~~

If both overwrite unconditionally, the final state depends on commit timing and can silently drop the prior decision. This is a **lost update**, which cannot be solved by choosing SoA, Maps, or adding indexes.

### 16.1. Conditional Updates / Optimistic Locking

In a production schema, add:

~~~sql
ALTER TABLE orders
ADD COLUMN row_version BIGINT NOT NULL DEFAULT 1
CHECK (row_version >= 1);
~~~

And perform conditional updates:

~~~sql
UPDATE orders
SET status = $1,
    row_version = row_version + 1
WHERE id = $2
  AND row_version = $3
RETURNING id, row_version, status;
~~~

If zero rows are returned, the caller must distinguish a missing order from a changed version per policy. Re-read current state, evaluate whether the action is still valid, and retry if appropriate. **Never blindly bump `expectedVersion` and overwrite with the stale decision** when business state changed.

An order's `row_version` is a per-row update revision. It is **different** from `snapshotVersion` of the whole catalog/query snapshot in the TypeScript example.

### 16.2. Indexes Do Not Prevent Write Skew or Authorization Bypass

Indexes speed up row lookups; consistency comes from transactions, isolation levels, constraints, and update protocols. When a decision spans multiple rows or cross-order invariants, checking a single row's version may be insufficient.

In multi-tenant systems, include tenant scope in both queries and writes; `UPDATE ... WHERE id = $2` is unsafe if `id` is guessable and the caller lacks access rights.

### 16.3. Idempotency When Receiving the Same Command Twice

Messages or HTTP requests may retry after a successful commit whose acknowledgment was lost. Creating the same order ID twice must not create two orders:

- PK prevents two rows with the same ID.
- The application must define whether **retrying the same payload** is idempotent success or conflict.
- If treating as idempotent success, compare payload contents/identity or use an idempotency key rather than silently accepting a duplicate order ID with a different amount or customer.

Tests must cover retries after timeouts, competing writers, and transaction rollbacks. A fast index does not replace these guarantees.

## 17. Step 11 — Comparing Linear Scans vs. Indexed Queries

### 17.1. Semantically Equivalent Baseline

Suppose there are `M` orders and we query `Q` customers (customers may be queried repeatedly). If each query scans all Orders:

\[
T_{\mathrm{scan}} \in O(QM)
\]

in rows examined, plus result sorting. If `ordersByCustomerId` is built once:

\[
T_{\mathrm{index}} \approx
T_{\mathrm{build}}(M)
+ T_{\mathrm{sort\ groups}}(M)
+ T_{\mathrm{queries}}(Q,\text{output size}).
\]

Once the index is built and queries share a snapshot, fetching the **group reference** averages near O(1), yet **reading/serializing K orders** still costs O(K). Never claim a query returning 100,000 orders is O(1) when the API must emit all 100,000 items.

### 17.2. Reference Full-Scan Query

~~~typescript
function scanOrdersForCustomer(
  allOrders: readonly Order[],
  customerId: string
): readonly Order[] {
  // Use the same comparator to preserve exact output order.
  const result = allOrders.filter(
    order => order.customerId === customerId
  );
  result.sort(compareOrderDesc);
  return result;
}

function consumeQueries(
  ids: readonly string[],
  query: (id: string) => readonly Order[] | undefined
): Readonly<{ count: number; cents: bigint }> {
  let count = 0;
  let cents = 0n;
  for (const id of ids) {
    const rows = query(id);
    if (rows === undefined) {
      throw new Error("UNKNOWN_QUERY_CUSTOMER");
    }
    for (const order of rows) {
      count++;
      cents += BigInt(order.amountCents);
    }
  }
  return { count, cents };
}
~~~

**Why is `consumeQueries` needed?** If an indexed benchmark only reads `rows.length` while the scan benchmark constructs and sorts the order list, the two paths are not performing the same "read every returned order" work. Here both **iterate through every returned order** to compute a simple business checksum.

### 17.3. Performance Fixture with Deterministic Distribution

~~~typescript
function generatedFixture(
  customerCount: number,
  ordersPerCustomer: number
): LegacyCustomer[] {
  if (customerCount < 1 ||
      ordersPerCustomer < 0 ||
      customerCount > 10_000 ||
      ordersPerCustomer > 100) {
    throw new Error("INVALID_TEST_SIZES");
  }

  const customers: LegacyCustomer[] = [];
  for (let c = 0; c < customerCount; c++) {
    const orders: LegacyOrder[] = [];
    for (let i = 0; i < ordersPerCustomer; i++) {
      orders.push({
        id: "o-" + (1000 + c * ordersPerCustomer + i),
        placedAt: new Date(
          Date.UTC(2026, 11, 1, 0, 0, i)
        ).toISOString(),
        amountCents: i * 100,
        status: i % 3 === 0 ? "paid" : "pending"
      });
    }
    customers.push({
      id: "c-" + (1000 + c),
      name: "Customer " + c,
      email: null,
      orders
    });
  }
  return customers;
}

const perfInput = generatedFixture(2000, 20);
const perfAllOrders: Order[] = perfInput.flatMap(
  c => c.orders.map(o => ({ ...o, customerId: c.id }))
);
const perfStore = normalizeLegacy(perfInput, 11);
const perfIds: string[] = Array.from(
  { length: 10000 },
  (_, i) => "c-" + (1000 + ((i * 73) % 2000))
);

const scanned = consumeQueries(
  perfIds,
  id => scanOrdersForCustomer(perfAllOrders, id)
);
const indexed = consumeQueries(
  perfIds,
  id => perfStore.listOrders(id)
);
check(scanned.count === indexed.count, "row counts differ");
check(scanned.cents === indexed.cents, "amounts differ");
console.log("PASS: scan and index are equivalent");
~~~

`customerCount=2000`, `ordersPerCustomer=20` creates 40,000 orders and 10,000 queries. `perfIds` contains only existing customers. Do not treat this as **representative of production**: order counts per customer, timestamps, statuses, and hot customers vary in real products.

### 17.4. Fair Measurement Plan

| Approach | Included in Timer | Excluded from Timer |
|---|---|---|
| Scan-only | Filter/sort customer orders and consume all rows | Building `perfAllOrders` |
| Index query-only | Lookup group and consume all rows | Validation, building Maps, sorting groups |
| Scan end-to-end | Preparing canonical source + all Q queries | Generating raw fixture only |
| Index end-to-end | Normalizing/building index + all Q queries | Generating raw fixture only |

In **end-to-end** measurements, both approaches must pay their own input-preparation costs; never give one side pre-validated/converted data while forcing the other to build it. When data is queried repeatedly, benchmark across varying reuse counts.

Never publish speedup claims based solely on unexecuted sample code. Use proper harnesses and statistics (JMH if rewritten in Java, or multi-sample warm-up harnesses in JavaScript), reporting runtime/CPU/GC, verified outputs, and input distributions.

### 17.5. Indexes Can Lose on Very Small Tables

With one customer, two orders, and one query, allocating Maps, sorting groups, and freezing a snapshot can cost more than filtering a tiny array. On huge tables with many queries, redundant scans dominate.

Ask the **break-even question**:

\[
B + Qc_i \lt Qc_s
\]

where `B` is index build cost, `c_i` is average indexed query cost, and `c_s` is scan cost at fixed scale. When `c_s > c_i`:

\[
Q > \frac{B}{c_s-c_i}.
\]

This is a model for designing measurements, not an exact prediction when `Q`, `K`, or cache state vary; measure actual build/GC/serialization costs and reuse levels.

## 18. Step 12 — Projecting Nested Views from Normalized Sources

Normalization **does not mean the UI can never receive nested data**. You can assemble DTOs on demand for display without storing customer copies inside every order as a source of truth.

~~~typescript
type CustomerWithOrders = Readonly<{
  customer: Customer;
  orders: readonly Order[];
}>;

function projectCustomerWithOrders(
  queries: CustomerOrderQueries,
  customerId: string
): CustomerWithOrders | undefined {
  const customer = queries.getCustomer(customerId);
  if (customer === undefined) return undefined;
  const orders = queries.listOrders(customerId);
  if (orders === undefined) {
    throw new Error("BROKEN_CUSTOMER_INDEX");
  }
  return Object.freeze({ customer, orders });
}

const profile = projectCustomerWithOrders(store, "c-101");
check(profile?.customer.name === "An", "projection customer");
check(profile?.orders.length === 2, "projection orders");
~~~

This is a **read model/projection**. It does not duplicate `email` into every Order; customer metadata lives on `customer`. If an API only needs the customer's name and three most recent orders, return a slim projection instead of serializing full history.

If a user is authorized to read an order yet not permitted to view customer emails, the API layer must filter exposed fields. **Normalized data does not enforce data security automatically.**

## 19. Lab Variant — Normalizing Flat Rows with Repeated Customer Info

Not every legacy system stores trees. Some store one row per order with repeated customer name/email:

~~~text
customerId | customerName | orderId | amountCents
-----------+--------------+---------+------------
c-101      | An           | o-501   | 120000
c-101      | An           | o-502   | 0
c-102      | Bình         | o-503   | 9900
~~~

Group rows by `customerId`, verify all duplicated customer fields agree, and enforce global uniqueness of `orderId`. **Never use first-wins/last-wins** when repeated fields contradict:

~~~text
c-101 | An    | o-501
c-101 | An M. | o-502

Cannot tell which name is right without a source-of-truth policy.
~~~

### 19.1. Normalizer for Flat Data

Add this snippet when practicing this variant:

~~~typescript
const FLAT_KEYS = [
  "customerId", "customerName", "customerEmail",
  "orderId", "placedAt", "amountCents", "status"
];

function nestedFromFlatRows(input: unknown): LegacyCustomer[] {
  if (!Array.isArray(input) || input.length > MAX_ORDERS_TOTAL) {
    return fail("INVALID_FLAT_ROWS", "rows");
  }

  const grouped = new Map<string, {
    id: string;
    name: string;
    email: string | null;
    orders: LegacyOrder[];
  }>();
  const orderIds = new Set<string>();

  for (let i = 0; i < input.length; i++) {
    const path = "rows[" + i + "]";
    const row = requireRecord(input[i], path);
    requireExactKeys(row, FLAT_KEYS, path);
    const id = requireId(row.customerId, path + ".customerId");
    const name = requireName(
      row.customerName, path + ".customerName"
    );
    const email = requireEmail(
      row.customerEmail, path + ".customerEmail"
    );
    const orderId = requireId(row.orderId, path + ".orderId");

    if (orderIds.has(orderId)) {
      return fail("DUPLICATE_ORDER_ID", path + ".orderId");
    }
    orderIds.add(orderId);

    let customer = grouped.get(id);
    if (customer === undefined) {
      customer = { id, name, email, orders: [] };
      grouped.set(id, customer);
    } else if (customer.name !== name ||
               customer.email !== email) {
      return fail("CONFLICTING_CUSTOMER_FIELDS", path);
    }

    customer.orders.push({
      id: orderId,
      placedAt: requirePlacedAt(
        row.placedAt, path + ".placedAt"
      ),
      amountCents: requireAmount(
        row.amountCents, path + ".amountCents"
      ),
      status: requireStatus(row.status, path + ".status")
    });
  }
  return [...grouped.values()];
}

const flatInput: unknown = [
  {
    customerId: "c-101", customerName: "An",
    customerEmail: "an@example.test", orderId: "o-501",
    placedAt: "2026-12-01T09:00:00.000Z",
    amountCents: 120000, status: "paid"
  },
  {
    customerId: "c-101", customerName: "An",
    customerEmail: "an@example.test", orderId: "o-502",
    placedAt: "2026-12-03T11:30:00.000Z",
    amountCents: 0, status: "pending"
  }
];

const fromFlat = normalizeLegacy(
  nestedFromFlatRows(flatInput), 12
);
check(fromFlat.orderCount === 2, "flat order count");
check(fromFlat.customerCount === 1, "flat customer count");
~~~

### 19.2. Critical Limitation: Flat Order Data Cannot Recover Zero-Order Customers

If a table has **one row per order**, customer `c-103` with zero orders **does not appear**. `nestedFromFlatRows` cannot fabricate a customer not represented in the input.

For a **lossless** migration, add an independent customer catalog source or a flat-row format representing zero-order customers via explicitly contracted nullable order fields. Never synthesize fake customers from guessed IDs.

### 19.3. Conflict Resolution Is a Business Policy

When two copies of `customerName` differ, resolve via:

- An authoritative customers table.
- A newer timestamp/version if event logs have trustworthy semantics.
- A reconciliation/quarantine workflow with a designated human/owner decision.

Never silently pick `rows[0].customerName` or `rows[last]` to "normalize" conflicting data. Normalization must expose errors, not bury them.

## 20. Extending to Three Tables: Orders and Line Items

Once Customer–Order is solid, add an `OrderItem` entity:

~~~text
Customer (id)
    |
    | 1 : N
    v
Order (id, customerId, placedAt, status)
    |
    | 1 : N
    v
OrderItem (orderId, lineNo, productId, quantity, unitPriceCents)
~~~

### 20.1. Why Do Line Items Need Their Own Table?

An order can hold many items. Flattening items into columns `product1, product2, ...` hardcodes max item counts and creates empty/null columns. Copying Order metadata onto every `OrderItem` row repeats Order fields.

Normalized schema:

~~~sql
CREATE TABLE order_items (
    order_id         TEXT NOT NULL,
    line_no          INTEGER NOT NULL,
    product_id       TEXT NOT NULL,
    quantity         INTEGER NOT NULL,
    unit_price_cents BIGINT NOT NULL,

    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id)
        REFERENCES orders(id) ON DELETE RESTRICT,
    CHECK (line_no >= 1),
    CHECK (quantity > 0),
    CHECK (unit_price_cents >= 0)
);
~~~

Composite primary key `(order_id, line_no)` lets one order have multiple lines, each at an explicit position. If a product appears on two lines due to differing discounts/tax rules, do not blindly run `DISTINCT product_id` and lose multiplicity.

### 20.2. Is Order Total Source Data or Derived Data?

If `Order` holds `amountCents` while `OrderItems` hold `quantity × unitPriceCents`, the two representations can diverge. Define a rule:

- If `amount` is the final charged total, it may include taxes, shipping, discounts, or adjustments and **not equal** the raw sum of line items.
- If `amount` must equal the line-item sum under a simplified schema, derive it from `OrderItems` or maintain it with transactions/reconciliation.

Never write a naive single-row SQL `CHECK (amount = SUM(items))` assuming a row CHECK expression can query other rows arbitrarily. Cross-table constraints require appropriate triggers, transactions, or application logic.

### 20.3. New Secondary Index

To query line items per order, maintain a derived mapping:

~~~text
itemsByOrderId:
  o-501 -> [line 1, line 2]
  o-502 -> []
~~~

In SQL, `PRIMARY KEY(order_id,line_no)` already creates an index leading with `order_id`, typically serving `WHERE order_id = ?` ordered by `line_no`. Do not add redundant indexes without evidence of need.

## 21. Migrating Legacy Data to the Normalized Model

### 21.1. Safe Data Migration Plan

1. **Survey sources:** identify every customer/order store, row counts, null/duplicate rates, ID scopes, and fields with historical significance.
2. **Lock contracts:** primary keys, foreign keys, uniqueness, statuses, money bounds, and zero-order customer handling.
3. **Prepare target tables:** create `Customers`/`Orders`, constraints, and indexes in a test environment.
4. **Read and validate:** construct canonical records from source data, quarantine conflicts; never silently drop rows to make migration look "green."
5. **Controlled backfill:** write customers first, orders second, with appropriate transactions/batches and idempotency.
6. **Reconcile:** customer/order counts, duplicate/orphan counts, amount sums per status, sample checksums, and key queries.
7. **Switch readers/writers:** follow a cutover/rollback plan, handling concurrent writes during backfill; never mix incompatible data versions.
8. **Monitor and clean up:** watch for stale indexes/read models, monitor performance/constraint failures, and only then retire legacy data paths per policy.

### 21.2. Do Not Rely Only on "Matching Row Counts"

If the legacy source has 1,000 flat rows where each customer appears 20 times, after normalization the `Customers` count will be **far less than 1,000** by design. Verify:

~~~text
distinct customer IDs before/after
distinct order IDs before/after
order.customerId has valid FK
sum of order amounts by status before/after (if comparable)
customers with zero orders preserved
duplicate/conflict exceptions explicitly accounted for
~~~

Do not blindly compare `amountCents` sums if legacy held duplicate orders or corrupted records: define the accepted scope and reconciliation rules explicitly.

### 21.3. Backfilling While New Data Arrives

If the application keeps creating orders during migration, a "gap" can open between the backfill snapshot and cutover. Use a catch-up mechanism such as:

- Change Data Capture (CDC) / logs with offsets and replay rules.
- Controlled dual-write with idempotency checks and divergence detection.
- A maintenance window pausing writes if scale/operations permit.

Never copy tables once and flip readers while legacy writers keep mutating without a sync plan.

## 22. Integration Test Matrix for the Entire Lab

A relational lab is complete only when normalizer, indexes, queries, and database **all uphold the invariants**. Use this matrix as an acceptance checklist:

| Test ID | Input / Operation | Must Hold |
|---|---|---|
| T01 | 3 customers / 3 orders valid fixture | 3 customers, 3 orders, all FKs valid |
| T02 | Customer `c-103` with zero orders | Query returns empty array, customer still exists |
| T03 | Nonexistent customer ID | Query returns not found / `undefined` |
| T04 | Duplicate `customer.id` | Decoder rejects, publishes no snapshot |
| T05 | Duplicate `order.id` across two customers | Decoder rejects |
| T06 | Flat rows sharing customer ID with differing names | Quarantine / `CONFLICTING_CUSTOMER_FIELDS` |
| T07 | Order referencing nonexistent `c-999` | FK/import validator rejects |
| T08 | `email=null` | Accepted, not converted to empty string |
| T09 | `orders=null` | Rejected, not converted to `[]` |
| T10 | `amountCents=0` | Valid |
| T11 | `amountCents=-1`, decimals, strings | Rejected with exact error code |
| T12 | Non-canonical timestamp | Rejected or canonicalized per chosen policy |
| T13 | Multiple orders with identical timestamp | `id DESC` provides stable tie-breaker |
| T14 | Page 1 then page 2 | No duplicates, no skipped orders on fixed snapshot |
| T15 | Cursor belonging to another customer | Rejected |
| T16 | Cursor from stale snapshot version | `STALE_CURSOR` |
| T17 | Mutate input object after normalization | Canonical snapshot unchanged |
| T18 | Rename customer in new snapshot | Order IDs and customer FKs stay valid |
| T19 | Insert new order into DB | PK/FK/CHECK and composite index remain consistent |
| T20 | Hard-delete customer with existing orders | DB blocks via `RESTRICT` policy |
| T21 | Retry create with same order ID | Does not duplicate order |
| T22 | Two writers update stale row version | One writer gets conflict, no lost update |
| T23 | Compare scan vs. index on 10,000 queries | Identical results, row counts, and cent totals |
| T24 | Count orders for zero-order customer | Returns 0 for existing customer, not found for missing |
| T25 | SUM paid amount | Sums only `paid`, excludes `pending`/`cancelled` |

### 22.1. On Error, Check More Than the Exception

If the last order in a batch is invalid, tests must prove:

- No partial new snapshot was published.
- No database rows were committed if the contract is **all-or-nothing**.
- No `OrderCreated` event was emitted as committed.
- Counters/indexes/revisions did not advance unexpectedly.

For APIs explicitly allowing **per-row results**, the policy differs: valid rows commit while invalid rows receive individual error codes. Yet those two operation styles must have **distinct names and contracts**; never silently switch from atomic batch to partial success during streaming optimizations.

### 22.2. Layout-Independent Correctness Testing

If Orders are later moved to SoA:

~~~text
orderIds[]
customerIds[]
placedAtEpochMillis[]
amountCents[]
statusCodes[]
~~~

verify all columns share the same row count, every index `i` belongs to one coherent Order, status codes map cleanly, and cursors preserve identical ordering. Never compare only total order counts and miss an order assigned to the wrong customer.

## 23. Common Normalization and Indexing Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Keeping `customerName` in every order as source of truth | Update anomaly | Separate Customer entity |
| Treating array position as external ID | Reorder/delete breaks references | Stable IDs + index |
| Using `Map.put` to overwrite duplicate IDs | Silent data loss | Check duplicates before insert |
| Confusing `[]` with customer not found | Wrong semantics | Separate existence from empty relation |
| Confusing missing `orders` with empty list | Masks schema errors | Check own property and exact type |
| Auto-trimming/lowercasing IDs | May merge distinct identities | Validate canonical form per contract |
| Using floating-point for money | Precision drift | Integer minor units / decimals |
| Requiring `email` to always be string | Rejects valid `null` | Explicit nullable contract |
| Dropping zero-order customers on migration | Data loss | Read from independent Customers source |
| Treating conflicting flat rows as normal | Contradictory customers | Source of truth / quarantine |
| Checking `order.id` uniqueness only per customer | Duplicate IDs across customers | Global uniqueness across Orders |
| Building indexes before validation | Indexes hold corrupt data | Validate before build/publish |
| Exposing mutable `Map` from API | Callers corrupt indexes | Encapsulation / ownership |
| Relying on TS `readonly` as runtime lock | JS can mutate backing maps | Freeze snapshot values, hide maps |
| Updating `orderById` without customer index | Contradictory queries | Atomic maintenance / rebuild |
| Sorting orders by timestamp only | Duplicates/skips during paging | Tie-break by ID |
| Accepting cursors from other snapshots | Inconsistent pages | Versioned cursors / expiration |
| Skipping cursor customer check | Cross-customer leakage/logic bug | Validate FK/cursor/authorization |
| Using deep `OFFSET` unmeasured | DB scans and discards many rows | Keyset pagination where fitting |
| Choosing `ON DELETE CASCADE` out of habit | Loss of order history | Approved deletion policy |
| Assuming FK equals authorization | Cross-tenant data leak | Authorization / tenant isolation |
| Using `COUNT(*)` with `LEFT JOIN` expecting 0 | Counts null-joined row as 1 | `COUNT(o.id)` |
| Coercing `SUM(BIGINT)` to JS `number` | Precision loss on large totals | BigInt / decimal / string |
| Omitting build cost in benchmarks | Index looks artificially fast | Measure query-only and end-to-end |
| Testing only customers with orders | Misses dropped empty customers | T02 / T24 |
| Sorting IDs without reordering other columns | IDs point to wrong orders | Reorder by global row permutation |
| Benchmarking unequal work/semantics | Meaningless speedup | Independent oracle and equal work |
| Caching snapshots forever unversioned | Stale indexes | Versioning and retention |
| Checking migration by row count only | Wrong for split tables | Reconcile distinct keys / FKs / totals |

### 23.1. Three Self-Check Questions When a Query Returns Wrong Results

1. **Is the source data valid?** Have customer/order IDs, FKs, statuses, and amounts been validated under the same schema version?
2. **Are indexes on the same version?** Were `orderById` and `ordersByCustomerId` built/updated from the exact same snapshot?
3. **Does the query preserve semantics?** Does it distinguish missing customers from zero-order customers, tie-break cursors, and enforce tenant/authorization filters?

If any of the three is missing, cache or SIMD optimizations will only produce wrong answers faster.

## 24. Guided Extension Exercises

### Exercise A — Modeling and Keys

Two customers have five orders total; a third customer has never ordered. Sketch the Customer–Order relationship, pick PK/FK, and explain how zero-order customers are represented.

**Criteria:** Customers has 3 rows, Orders has 5 rows; `Order.customerId` references Customer's PK; no need to copy `name`/`email` onto every Order.

### Exercise B — Normalizing Conflicting Flat Data

Three rows share `customerId=c-101`: two have email A, one has email B. Use `nestedFromFlatRows` to catch the conflict. Design a reconciliation workflow without first-wins.

**Criteria:** do not pick A or B by input order; designate an authoritative source or quarantine/reconciliation flow.

### Exercise C — Upgrading the Decoder

Add validation for `amountCents` in `0..1,000,000,000,000`, status enum, and canonical UTC timestamp, then write tests for negatives, fractions, null, Feb 30, and unknown statuses.

**Criteria:** invalid data rejected before publish with accurate error codes; `0` and `email=null` remain accepted.

### Exercise D — One Order ID Across Two Customers

Insert `o-501` under both `c-101` and `c-102`. Confirm the normalizer throws `DUPLICATE_ORDER_ID`. Explain why per-customer deduplication is insufficient.

**Criteria:** uniqueness is enforced across the **global Orders table**, not per customer list.

### Exercise E — Keyset Pagination

Add two orders with identical `placedAt` to `c-101`. Run `pageOrders(...,1)` across pages using cursors until the end. Reconcile all returned IDs against `listOrders`.

**Criteria:** no duplicates or skipped orders on a fixed snapshot; order `placedAt DESC, id DESC`; cursors for wrong customers or versions are rejected.

### Exercise F — SQL Queries and Zero-Order Customers

Write SQL returning order count and `paid` total for `c-103`. Distinguish `c-103` from `c-999`. Why can `COUNT(*)` on a `LEFT JOIN` unexpectedly return 1?

**Criteria:** `COUNT(o.id)=0`, paid total `0`, zero rows when the customer does not exist.

### Exercise G — Testing FKs and Delete Policies

On a test database, try inserting order `o-777` referencing `c-999`. Try deleting `c-101` while orders exist. Explain both results via FK and `ON DELETE RESTRICT`.

**Criteria:** both violating statements fail, leaving no orphan data or deleted history outside policy.

### Exercise H — Benchmarking Indexed Queries

Generate 2,000 customers × 20 orders and 10,000 deterministic queries. Compare full scan vs. `ordersByCustomerId`, verifying row counts and cent sums before timing. Measure query-only and normalize+query across multiple runs.

**Criteria:** identical workload and outputs, report build/index/GC costs separately, never claim fixed speedup from Big-O alone.

### Exercise I — Snapshot v7/v8

Initialize a snapshot; create a new dataset adding `o-504` to `c-101`. Publish via `SnapshotRegistry` and verify readers holding the old snapshot do not see the new order while readers fetching the new snapshot do.

**Criteria:** old snapshot immutable; new snapshot keeps `orderById` and group index in sync; no shared Map mutated.

### Exercise J — Two Writers Updating the Same Order

Two workers both read `row_version=4`; A updates status to `paid`, B to `cancelled`. Describe an interleaving under optimistic locking and how version conflicts are handled.

**Criteria:** no lost updates, never blindly retry a stale decision when state changed; domain checks transitions and authorization before commit.

### Exercise K — Adding OrderItem

Design `OrderItem(orderId,lineNo,productId,quantity,unitPriceCents)`; build `itemsByOrderId` preserving line order. Analyze differences between line-item sums and final paid amounts.

**Criteria:** composite PK or unique `lineId`, FK to Order, no duplicated Order metadata, and never collapsing distinct lines inappropriately.

### Exercise L — Multi-Tenant Query Safety

Suppose `c-101` can exist in two different tenants. Update the schema and queries so one tenant cannot read another tenant's orders. Design composite or tenant-scoped global keys and a negative test.

**Criteria:** PK/FK, query filters, and authorization are consistently tenant-scoped; knowing an order ID alone does not grant read access.

## 25. Organizing the Lab Session and Acceptance Criteria

### 25.1. Completion Milestones

| Milestone | Deliverable | Mandatory Check |
|---|---|---|
| **M1 — Modeling** | ER diagram and Customer/Order definitions | 1:N, PK, FK, nullability, deletion policy |
| **M2 — Decoder** | Normalizer accepting `unknown` | Duplicates/missing/wrong types rejected |
| **M3 — Indexes** | Query facade with three Maps/indexes | ID lookup, grouped orders, zero-order customer |
| **M4 — Queries** | Stable sort, aggregate, keyset paging | Correct order, no duplicates/skips, exact cents |
| **M5 — Database** | DDL PK/FK/CHECK/index and SELECTs | FK rejects orphans, empty-vs-missing accurate |
| **M6 — Correctness** | Golden fixtures and negative tests | T01–T25 per implemented scope |
| **M7 — Performance** | Scan vs. index query-only and end-to-end | Same workload, includes build cost and real timings |
| **M8 — Operations** | Snapshot update/migration plan | No stale indexes, no lost updates, reconciliation included |

Can be taught in two rounds:

**Foundational round:** M1–M6. Focuses on proper data modeling, invariant-enforcing decoders, and accurate queries.

**Advanced round:** M7–M8. Focuses on evaluating index costs, write consistency, and real migrations; do not start before correctness passes.

### 25.2. Suggested Grading Rubric

| Criterion | Max Points | Requirements |
|---|---:|---|
| Data model and contracts | 20 | Proper normalization, no customer fields duplicated in orders as source of truth |
| Validation and referential integrity | 25 | Duplicate keys, wrong types, orphans, null/empty handled explicitly |
| Indexes and query accuracy | 25 | Primary/secondary lookups, ordering, cursors, accurate totals |
| Database, transactions, security | 15 | PK/FK/CHECK/index, safe updates, and proper access checks |
| Benchmarks and reporting | 10 | Same workload, separate build cost, never conclude from a single run |
| Documentation and trade-off analysis | 5 | Examples, tests, limitations, reproducibility steps |
| **Total** | **100** | |

This rubric is a guide, not a rigid grading engine rule. Bugs like leaking another tenant's data, bypassing FKs, or returning wrong query results must be treated far more seriously than a low performance score.

### 25.3. A Reproducible Lab Report

Report template:

~~~text
Lab: Customer - Order Normalization
Commit / version: ...
Schema version: ...
Fixture generator / seed: ...
Customer count: ...
Order count: ...
Queries per run: ...
Hit/miss distribution: ...
Validation tests passed: ...
Reference result checksum/counts: ...
Index build and sort cost: ...
Scan query-only time: ...
Indexed query-only time: ...
Scan end-to-end time: ...
Indexed end-to-end time: ...
Runtime/CPU/memory: ...
Statistical variation / number of runs: ...
Limitations: ...
~~~

Blank fields must be filled with **actual measurements** or marked `not measured`; never fabricate figures to complete the table.

### 25.4. Verify Correctness Before Accepting Optimizations

If an indexed version runs faster yet:

- Misses the last order,
- Drops zero-order customers,
- Collapses two orders sharing a timestamp,
- Returns another customer's order,
- Or serves a stale snapshot version,

then it is a **functional bug**, not a performance improvement. Never report a speedup for a workload that did less work or produced different outputs.

## 26. Final Lab Checklist

- [ ] Can explain the 0..N orders per customer, 1 customer per order relationship.
- [ ] Distinguishes entity identity from array element position.
- [ ] Can explain update/insert/delete anomalies from duplicating customer fields in orders.
- [ ] Identifies functional dependencies of Customer and Order.
- [ ] Distinguishes relational normalization from converting AoS to SoA.
- [ ] Keeps `Customer.id` and `Order.id` independent and unique.
- [ ] Uses `Order.customerId` as foreign key instead of embedding the Customer object.
- [ ] Understands zero-order customers still exist and differ from customer not found.
- [ ] Distinguishes missing fields, null, empty string, empty list, and zero amount.
- [ ] Does not auto-trim/lowercase IDs without a canonicalization contract.
- [ ] Avoids floating-point for minor currency units in the lab.
- [ ] Decoder takes `unknown` and checks schema, scalar types, domains, and extra fields.
- [ ] Enforces rejection of duplicate customer IDs and globally duplicate order IDs.
- [ ] Checks referential integrity when importing two independent tables.
- [ ] Normalizer creates fresh objects without retaining aliases to mutable payloads.
- [ ] Never exposes mutable `Map`s outside the query facade.
- [ ] Secondary index groups orders accurately by `customerId`.
- [ ] Index sorts by `placedAt DESC, id DESC` with stable tie-breaking.
- [ ] `getCustomer`, `getOrder`, and `listOrders` handle not-found cases accurately.
- [ ] Computes `paid` totals using `bigint` or equivalent exact monetary representation.
- [ ] Never passes raw `bigint` directly to JSON without a serializer/contract.
- [ ] Cursors carry version, anchor ID, timestamp, and validate customer match.
- [ ] Pagination is tested across multiple pages with zero duplicates/skips on a fixed snapshot.
- [ ] Understands keyset pagination does not provide snapshot isolation over live data.
- [ ] SQL includes PK, FK, CHECK, and composite index matching query patterns.
- [ ] Understands FKs do not replace authorization/tenant isolation checks.
- [ ] Uses `COUNT(o.id)` with `LEFT JOIN` to count zero orders accurately.
- [ ] Verifies FK rejects orphan orders and `RESTRICT` blocks deleting customers with orders.
- [ ] Understands DB indexes incur maintenance cost on inserts/updates/deletes.
- [ ] Has a consistent snapshot/index publication strategy when data changes.
- [ ] Distinguishes row version (conditional updates) from snapshot version (consistent reads).
- [ ] Tests concurrent updates, idempotent retries, and transaction rollbacks.
- [ ] Does not use first/last wins when flat rows have conflicting customer fields.
- [ ] Understands order-only data cannot recover zero-order customers.
- [ ] Plans migration/backfill, reconciliation, and cutover while writes continue.
- [ ] Knows how to extend to `OrderItem` with appropriate FK and primary key.
- [ ] Does not equate item sums with final paid amount without tax/fee/discount rules.
- [ ] Separates query-only and end-to-end when evaluating index benefit.
- [ ] Understands queries returning K records still take O(K) work to traverse/serialize.
- [ ] Records seeds, sizes, key distributions, build cost, runtime, and variance.
- [ ] Always validates outputs against an oracle; never accepts fast-but-wrong results.
- [ ] Reports limitations and unimplemented invariants transparently.

## Conclusion

**Normalizing customer–order relationships and querying with indexes** is a core exercise in Data Oriented Programming: data should **accurately model business facts**, establish identity and relationships via stable keys, and only then organize access structures suited to the workload. Separating `Customer` and `Order` into two authoritative tables prevents update anomalies, preserves zero-order customers, and enables derived indexes for fast lookups without full scans.

In this lab, the decoder guards invariants before publication; primary maps support ID lookup, the secondary index groups by customer, stable sorting enables pagination, and SQL PK/FK/CHECK plus transactions protect relationships under concurrent writers. Derived indexes are built or updated from **the exact same snapshot**, never allowed to become a conflicting second source of truth alongside the Orders table.

Keep this order of reasoning: **lock contracts → normalize → verify correctness → build indexes → measure on real workloads → optimize further with evidence**. AoS, SoA, batching, and locality techniques belong at the end once data and query semantics are right; they never replace uniqueness, foreign keys, versioning, security, or data ownership.

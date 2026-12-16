# Building Data Views Tailored to Each Usage Need

In the **Data Relationships** chapter of **Data-Oriented Programming (DOP)**, designing a sound data model is only the starting point. A system must serve data to diverse tasks: buyers viewing order history, warehouse staff preparing shipments, accountants computing revenue, admins monitoring statuses, and background jobs updating statistics. **Each task looks at the same underlying entities and relationships through a different set of fields, structures, and access patterns.**

The answer is rarely duplicating everything or forcing every screen onto one giant object. You can identify the **source of truth**, then construct **data views**, **projections**, or **read models** with explicit contracts for each purpose. DOP separates data and transformations, limiting shared mutable state; Data-Oriented Design (DOD) adds ways to organize queries, memory, batching, and locality at scale.

**Lesson objective:** after studying this lesson, you can determine required views from data relationships, implement projections from source data, decide when to compute on demand versus persist derived results, and balance correctness, consistency, security, and performance.

## 1. What Is a Data View?

A **data view** is a representation of a subset or transformation of source data tailored to serve **a specific usage need**. It can be:

- **Field projection:** selecting only needed fields from a record, such as `id`, `name`, and `price` for a product card.
- **Relational view:** combining information across link keys, such as order + customer + product lines.
- **Aggregate view:** counting orders by status, computing daily revenue, or summing item quantities.
- **Point-in-time view:** representing entity state at a specific version/snapshot.
- **Pre-stored view:** derived results maintained and persisted to serve frequent queries.

Terms to distinguish:

| Term | Meaning | Must Be Stored Separately? |
|---|---|---|
| **Projection** | Selecting/transforming fields into a suitable output shape | No |
| **Join / relationship traversal** | Locating and combining related data by keys | No |
| **Database view** | Named query, typically executed at read time | Usually does not store full results |
| **Materialized view** | Persisted query result refreshed via a defined mechanism | Yes |
| **Read model** | Representation serving queries or a consumer group | Can be computed dynamically or stored |
| **DTO / API response** | Data-exchange contract with external consumers | Not necessarily |

A DTO can be produced from a view, yet **a view is how data is organized for a need**, whereas a DTO is the boundary transport contract. Likewise, in TypeScript, a function returning a new object acts as a projection without requiring a database or specialized architecture framework.

## 2. Start from Needs and Access Patterns

Suppose a commerce system has `Customer`, `Product`, `Order`, and `OrderLine`. Instead of asking "can we return the whole order graph?", ask:

1. **Who uses it?** Buyer, warehouse, accounting, or automated job?
2. **What will they do?** Browse quickly, edit, reconcile, aggregate, or export reports?
3. **Which fields are needed?** Do they truly need addresses, emails, current prices, and change histories?
4. **Which records, in what order, and what bounds?** One order, the 20 latest orders, or a full year's orders?
5. **How fresh must it be?** Immediate post-transaction state or a few seconds' lag?
6. **Who is authorized to view it?** Cost prices, shipping addresses, and personal info must be restricted by role.

| Consumer / Task | Key Fields and Relationships | Processing Pattern | Watchouts |
|---|---|---|---|
| **Customer order list** | Orders for one `customerId`; status, date, total | Filter + sort + paginate + line sum | Latency and never leaking other users' orders |
| **Warehouse picking details** | Order → OrderLine → Product; Customer → shipping address | Multi-relationship join | Only authorized staff may view addresses |
| **Product catalog list** | Product: name, image, current price | Selective field read | Omit long descriptions or logistics info until needed |
| **Revenue report** | Valid-status Orders + OrderLines | Scan + group-by + sum | Handle refunds, timezones, historical prices |
| **Status notification** | Order ID, new status, recipient | Minimal read/transform | Idempotency and privacy rules |

**A good view is not merely fewer fields:** it must get **semantics**, **authorization**, **freshness**, **access order**, and **processing volume** right.

## 3. Keep Relationships and Sources of Truth Explicit

In a simple relational model, source tables or collections can represent:

| Entity | Key | Relationships | Notes |
|---|---|---|---|
| `Customer` | `customerId` | One customer has many orders | Contains identity/address info needing protection |
| `Order` | `orderId` | References `customerId` | Date, status, version |
| `OrderLine` | `orderId` + line position (or line ID) | References `orderId`, `productId` | Quantity and **unit price at sale time** |
| `Product` | `productId` | Referenced by many OrderLines | Name and **current price** can change |

Using **link keys** rather than embedding all related data in every record keeps ownership boundaries clear and avoids unnecessary duplication. When building views, follow keys to fetch appropriate data.

**Crucial semantic example:** a product's current price is not the price charged on a historical order. Order lines should retain `salePriceMinor` (price at purchase time), while catalog views use `currentPriceMinor`. Joining an old order with current catalog prices to compute order totals is a transformation that can be **business-wrong** even when code runs cleanly.

```mermaid
flowchart TD
    C["Customer"] -->|"customerId"| O["Order"]
    O -->|"orderId"| L["OrderLine"]
    L -->|"productId"| P["Product"]
    O --> V1["View: order list"]
    L --> V1
    O --> V2["View: picking & shipping"]
    L --> V2
    P --> V2
    C --> V2
    O --> V3["View: daily revenue"]
    L --> V3
```

Arrows depict **logical relationships**; they do not imply memory stores every entity via pointers or eagerly loads entire object graphs whenever opening an order.

## 4. A Projection Is a Data Transformation

Creating a slim view from a full record is a common practice:

```ts
type Product = Readonly<{
  id: string;
  name: string;
  description: string;
  currentPriceMinor: number;
  imageUrl: string | null;
  internalCostMinor: number;
}>;

type ProductCard = Readonly<{
  id: string;
  name: string;
  priceMinor: number;
  imageUrl: string | null;
}>;

function toProductCard(product: Product): ProductCard {
  return {
    id: product.id,
    name: product.name,
    priceMinor: product.currentPriceMinor,
    imageUrl: product.imageUrl,
  };
}
```

`toProductCard` accepts explicit inputs, constructs explicit outputs, and **does not expose** `internalCostMinor`. This benefits API contracts and least-privilege access.

However, **never rely solely on omitting a UI field for security**. Authorization and field filtering must occur at the appropriate server/consumer boundary; source queries should also avoid fetching unneeded sensitive fields whenever feasible.

Projections can also:

- rename fields for external contracts;
- reformat values, e.g., timestamp → ISO string;
- apply display masking rules like masking emails;
- normalize missing values to `null`;
- summarize multiple fields into a single display status.

**Avoid burying volatile business rules inside a "display-only" projection without explicit contracts.** Tax calculation, currency conversion, or order eligibility often require authoritative source data and point-in-time policies.

## 5. Complete Example: Multiple Views from Shared Relationship Sources

This TypeScript example assumes validated data contracts. Data resides in separate collections; each view function picks only the fields and relationships its consumer actually needs.

### 5.1. Source Data Contracts

```ts
type Customer = Readonly<{
  id: string;
  displayName: string;
  shippingAddress: string;
}>;

type Product = Readonly<{
  id: string;
  name: string;
  currentPriceMinor: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  createdAtMs: number;
  status: "pending" | "paid" | "shipped" | "cancelled";
}>;

type OrderLine = Readonly<{
  orderId: string;
  productId: string;
  quantity: number;
  salePriceMinor: number; // Committed price at sale time
}>;

type ShopData = Readonly<{
  customers: ReadonlyArray<Customer>;
  products: ReadonlyArray<Product>;
  orders: ReadonlyArray<Order>;
  lines: ReadonlyArray<OrderLine>;
}>;
```

Here **relationships are represented by IDs**. Quantities, unit prices, and timestamps must be validated at data ingestion boundaries; the view functions below assume valid data rather than re-parsing JSON on every call.

### 5.2. Building Read Indexes to Avoid Repeated Linear Scans

If every order scans the whole product list for names, or displaying an order scans every order line, total cost climbs quickly at scale. Build indexes by ID and by relationship:

```ts
type ShopIndexes = Readonly<{
  customerById: ReadonlyMap<string, Customer>;
  productById: ReadonlyMap<string, Product>;
  orderById: ReadonlyMap<string, Order>;
  linesByOrderId: ReadonlyMap<string, ReadonlyArray<OrderLine>>;
}>;

function indexById<T extends { id: string }>(
  rows: ReadonlyArray<T>
): Map<string, T> {
  const result = new Map<string, T>();
  for (const row of rows) {
    if (result.has(row.id)) {
      throw new Error("Duplicate ID: " + row.id);
    }
    result.set(row.id, row);
  }
  return result;
}

function buildIndexes(data: ShopData): ShopIndexes {
  const linesByOrderId = new Map<string, OrderLine[]>();
  for (const line of data.lines) {
    const group = linesByOrderId.get(line.orderId);
    if (group === undefined) {
      linesByOrderId.set(line.orderId, [line]);
    } else {
      group.push(line);
    }
  }
  return {
    customerById: indexById(data.customers),
    productById: indexById(data.products),
    orderById: indexById(data.orders),
    linesByOrderId,
  };
}
```

Building indexes takes roughly **O(C + P + O + L)** time and auxiliary memory in customers, products, orders, and lines, assuming near-constant average hash-map operations. In return, ID lookups and fetching line groups are far faster than rescanning collections. These `Map` structures still carry memory and maintenance costs; never rebuild them for **every individual display row**.

**Note:** `ReadonlyMap` restricts mutation only via TypeScript types, not runtime immutability. These example indexes do not auto-update when source collections add/delete records. In production systems, rebuild per snapshot, update with write events, or let the database manage indexes.

### 5.3. Customer Order History View

```ts
type OrderListRow = Readonly<{
  orderId: string;
  createdAtMs: number;
  status: Order["status"];
  itemCount: number;
  totalMinor: number;
}>;

function orderListForCustomer(
  orders: ReadonlyArray<Order>,
  indexes: ShopIndexes,
  customerId: string
): OrderListRow[] {
  return orders
    .filter((order) => order.customerId === customerId)
    .map((order) => {
      const lines = indexes.linesByOrderId.get(order.id) ?? [];
      const totalMinor = lines.reduce(
        (sum, line) => sum + line.quantity * line.salePriceMinor, 0
      );
      const itemCount = lines.reduce(
        (sum, line) => sum + line.quantity, 0
      );
      return {
        orderId: order.id,
        createdAtMs: order.createdAtMs,
        status: order.status,
        itemCount,
        totalMinor,
      };
    })
    .sort((a, b) =>
      b.createdAtMs - a.createdAtMs ||
      a.orderId.localeCompare(b.orderId)
    );
}
```

The output needs only date, status, item count, and total amount; **no shipping address, product names, or internal costs**. Totals use `salePriceMinor` from each line, **not current product prices**.

This illustrative function builds all results before sorting. For very long histories, database queries should typically **filter by customer ID, sort, and paginate at storage**, alongside a suitable summation strategy. More importantly, the server must verify the caller is authorized to read the requested `customerId`; passing an arbitrary ID into a function does not grant access rights.

### 5.4. Warehouse Order Packing View

```ts
type PickingLine = Readonly<{
  productId: string;
  productName: string;
  quantity: number;
}>;

type PickingView = Readonly<{
  orderId: string;
  recipient: string;
  shippingAddress: string;
  lines: ReadonlyArray<PickingLine>;
}>;

type LookupResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; reason: string }>;

function pickingView(
  orderId: string,
  indexes: ShopIndexes
): LookupResult<PickingView> {
  const order = indexes.orderById.get(orderId);
  if (order === undefined) {
    return { ok: false, reason: "Order not found" };
  }
  const customer = indexes.customerById.get(order.customerId);
  if (customer === undefined) {
    return { ok: false, reason: "Missing linked customer" };
  }
  const lines = indexes.linesByOrderId.get(order.id) ?? [];
  const items: PickingLine[] = [];
  for (const line of lines) {
    const product = indexes.productById.get(line.productId);
    if (product === undefined) {
      return { ok: false, reason: "Missing linked product" };
    }
    items.push({
      productId: product.id,
      productName: product.name,
      quantity: line.quantity,
    });
  }
  return {
    ok: true,
    value: {
      orderId: order.id,
      recipient: customer.displayName,
      shippingAddress: customer.shippingAddress,
      lines: items,
    },
  };
}
```

This view **traverses multiple relationships** to produce data warehouse staff can act on immediately. It needs neither payment history nor admin roles. However, shipping addresses are sensitive; **authorization must occur before issuing this view to callers**. Parts of the result may need masking or expiration once delivery completes.

The example handles missing links with an error result rather than inserting blank defaults as if data were valid. Depending on business rules, deleted products might need a **historical product name stored on OrderLine** rather than relying on current Product records. Design source contracts around those real requirements.

### 5.5. Sharing One Snapshot Across Multiple Views

```ts
const data: ShopData = {
  customers: [{
    id: "c-1",
    displayName: "An",
    shippingAddress: "District 3, HCMC",
  }],
  products: [{
    id: "p-1",
    name: "Notebook",
    currentPriceMinor: 9_000,
  }],
  orders: [{
    id: "o-1",
    customerId: "c-1",
    createdAtMs: 1_735_689_600_000,
    status: "paid",
  }],
  lines: [{
    orderId: "o-1",
    productId: "p-1",
    quantity: 2,
    salePriceMinor: 7_000,
  }],
};

const indexes = buildIndexes(data);
const history = orderListForCustomer(
  data.orders, indexes, "c-1"
);
const picking = pickingView("o-1", indexes);

console.log(history[0].totalMinor); // 14000
console.log(picking.ok ? picking.value.lines[0].productName : null);
// "Notebook"
```

The same source dataset produces **two outputs with distinct shapes and access levels**. Current price 9,000 vs. historical sale price 7,000 illustrates semantic separation. The data above is hypothetical for illustration and does not represent a real commerce system.

## 6. Dynamic Views, Pre-Stored Results, and Read Models

Not every query needs a standalone persisted view. Three common options exist:

| Serving Approach | Mechanism | Strengths | Trade-offs |
|---|---|---|---|
| **Compute on read** | Query/join/aggregate current data | No separate derived store to sync | Heavy queries may increase latency |
| **Result caching** | Temporarily hold a read result | Cuts repeated queries | Requires TTL/invalidation and stale handling |
| **Materialized view / read model** | Pre-store projections or aggregates, updated on source changes | Fast reads for matching workloads | Adds write cost, storage, and sync pipelines |

For example, a daily revenue report can query Order/OrderLine directly while data is small. As volume and query load grow, you can maintain a `DailySales` table with `day` and `totalMinor`, provided you define:

- Which order statuses count toward revenue?
- How must cancellations, refunds, or price edits add/subtract?
- Can duplicate event deliveries double-count?
- Should late-arriving data update past days?
- Which timezone defines a "day"?
- Does the view refresh inside the transaction or update asynchronously?

Never take a "fast" precomputed aggregate and treat it as the source of truth by default. **Read models are usually derived data**, reconstructible from source data and change history if designed with sufficient information.

### CQRS Is Related, Not Mandatory

**Command Query Responsibility Segregation (CQRS)** separates the path handling state-mutating commands from the path serving queries. A CQRS system may optimize read models for UIs while write models focus on invariants and transactions. However, **creating DTOs or projections does not force adopting CQRS, event sourcing, or separate databases**. Choose separation granularity matching real complexity and load.

## 7. Consistency, Versioning, and Point-in-Time Semantics of Views

A page might show "20 orders, 5 million total" while the order list displays a newer version than the summary. This happens when different parts of a view are computed at **different points in time**.

When business rules require consistent outputs, define:

1. **At what point was source data fixed?** Which snapshot/transaction or version?
2. **How far have derived views caught up?** Is there an offset, event ID, or watermark?
3. **What lag is acceptable?** Does the user need immediate read-your-writes, or are a few seconds tolerable?
4. **Can it be recomputed?** If a view corrupts, lags, or changes schema, is there a rebuild process?
5. **When should it signal "syncing"?** Never disguise stale data behind numbers that look fresh.

```mermaid
flowchart LR
    S["Source of truth / Write model"] -->|"Valid write"| E["Change events / CDC"]
    E --> W["Projection worker"]
    W --> R["Read model: Dashboard"]
    C["Consumer"] --> R
    W --> V["Checkpoint / version"]
```

In asynchronous update models, events can arrive late, duplicate, or arrive out of order. Workers need **idempotency**, versioning, and ordering rules so views do not corrupt. Where transactions require immediate consistency, build views inside the transaction or query a consistent snapshot directly instead of waiting on async pipelines.

**Access-control coupling:** if a user's permissions change, previously cached views must not keep serving data they are no longer authorized to see. Cache keys, TTLs, and invalidation must factor in **identity, permission scope, and data version**, not just record IDs.

## 8. Many-to-Many Relationships, Missing Data, and Join Rules

In relational models, joins do not automatically yield "one row per entity." An order has many lines; a product sits in many orders; a learner joins many courses and a course holds many learners.

When building views, decide:

- **One-to-one:** is there strictly one linked record? If not, is missing or multiple an error?
- **One-to-many:** should output nest a list or flatten into multiple rows?
- **Many-to-many:** do we need a link table or relationship attributes (role, enrollment time)?
- **Optional links:** when related records are absent, return `null`, omit, or error?
- **Deleted links:** use historical snapshots, tombstones, or reject?
- **Ordering:** do nested lists require deterministic sorting by a specific field?

For example, counting a customer's orders after an Order ↔ OrderLine join easily **double-counts orders** when each line produces a row. Use `COUNT(DISTINCT orderId)`, appropriate grouping, or count over the Order set directly. Likewise, joining multiple 1:N relationships multiplies row counts by the product of child counts.

Joins must also preserve **tenant/user filtering**. In multi-tenant apps, filtering Orders by tenant while omitting tenant checks on a sensitive joined table can leak data. View contracts should state data-scoping predicates and authorization policies clearly.

## 9. Choosing Execution from Access Patterns and Memory Layout

The same logical view can be implemented very differently:

| Access Pattern | Implementations to Consider | What to Measure |
|---|---|---|
| Read one entity by ID | Hash table, primary-key index | Point-lookup latency, index memory |
| Read child entities by parent key | Foreign-key index, ID-to-list map | Related item count, group update cost |
| Filtered/sorted/paginated lists | Appropriate query, composite index | Rows scanned, p95 latency, query plan |
| Heavily read aggregate views | Aggregate / materialized view | Refresh cost, sync lag, freshness |
| Scan a few numeric fields across millions of rows | SoA, columnar storage, vectorized batch | Cache locality, bytes read, CPU, allocations |
| ECS simulations with systems using varied components | System component queries, suitable chunk/archetype | Iteration, sync, and archetype-change costs |

### AoS, SoA, and Computational Views

With record-oriented data (**AoS — Array of Structures**), each entity stores its fields together; this fits when consumers typically use most fields of a record. With **SoA — Structure of Arrays**, each field sits in its own array; when averaging or filtering millions of values, the CPU reads contiguous numeric arrays without pulling unrelated fields into cache.

Consider an ECS with `Position`, `Velocity`, `Health`, and `RenderAppearance`. Movement systems need only Position + Velocity; rendering needs Position + RenderAppearance; detailed UI panels may need Health and names. Each system forms a **logical view over needed components**, while physical storage dictates scan locality. Archetype, sparse-set, and SoA layouts all carry trade-offs; using ECS does not automatically make things fast.

### Batch Processing and SIMD

When a view aggregates large numeric ranges, batch processing cuts call overhead and suits vectorization/**SIMD** for uniform operations. However, random joins, complex branches, or scattered pointer lookups behave very differently. **Using SoA or typed arrays does not guarantee the runtime emits SIMD instructions**; benchmark and inspect execution on the target platform.

A good view for a customer's order list is **not necessarily** optimal for system-wide revenue scans. You may maintain distinct derived representations when measurements justify their value and synchronization remains reliable.

## 10. Avoiding the N+1 Problem and Over-Fetching

An easy implementation mistake: fetch 100 orders, then for **each order** query the database for its lines and customer. With two extra queries per order, round trips scale with order count (**N+1** or worse).

Alternatives depending on technology:

- **Batch loading:** fetch all lines matching `orderId` in the display set, then group by ID.
- **Targeted joins/column projection:** let the database optimize the query plan; avoid selecting full records when only a few fields are needed.
- **In-query projection:** compute sums or counts in the query instead of pulling every raw line into the application.
- **Relationship indexes:** avoid full table scans when fetching children per parent.
- **Caching or read models:** suitable when a view repeats frequently, is costly to build, and freshness bounds are controllable.

Do not assert "a single JOIN is always better than multiple queries." A join can multiply rows, inflate transferred data, or require complex deduplication. Depending on relationship shape, batched queries grouped in the application can be easier to control. **Measure query count, rows, bytes transferred, latency, and allocations** rather than judging by syntax alone.

## 11. Guidelines for Safe and Evolvable View Design

A data view is a contract between provider and consumer. Clarify:

| Concern | Design Question |
|---|---|
| **Field names and types** | Do consumers know units, missing-value semantics, and field meanings? |
| **Access permissions** | Does the view expose fields the consumer is not allowed to see? |
| **Value provenance** | Does the value come from historical or current data? May it be recalculated? |
| **Freshness** | Which version/snapshot does the view reflect? Is update lag acceptable? |
| **Missing relationships** | Error, omit, return null, or fall back to historical snapshots? |
| **Sorting / pagination** | Is ordering deterministic with appropriate pagination tokens/offsets? |
| **Contract versioning** | When adding/changing fields, do existing consumers keep working? |
| **Derived data** | Can it be recomputed if caches corrupt or schemas evolve? |

### Never Let Views Become Ambiguous Write Sources

If a consumer edits `totalMinor` in a read model, the system cannot tell which OrderLines to adjust or how to recalculate taxes and discounts. **Write paths must go through explicit command contracts or business operations with clear ownership**, never by reverse-engineering edits to a view object.

When UI updates are needed, issue commands like `ChangeOrderStatus` or `UpdateShippingAddress` carrying IDs, expected versions, and authorization; the system validates invariants and updates the source of truth. Views then recalculate or refresh per policy.

### Views Can Have Contracts Different from Source Models

Changing source schemas need not break APIs if adapters can still assemble the same `OrderListRow`. That is a key benefit of placing projections at boundaries: consumers stay decoupled from underlying storage. However, if value semantics shift—such as switching from "pre-tax total" to "post-tax total"—manage the contract change explicitly.

## 12. Step-by-Step Workflow for Building Views

1. **Identify tasks and consumers.** Document the screen, API, system, or report served, along with permissions and latency targets.
2. **List truly needed fields.** Distinguish displayed fields, computed fields, and sensitive fields strictly barred from the view.
3. **Map relationships and sources of truth.** Primary keys, foreign keys, 1:N / N:M, historical facts, and write ownership.
4. **Define the output contract.** Field names, types, units, not-found behavior, ordering rules, and freshness.
5. **Implement projections/joins/aggregations.** Isolate from I/O where appropriate for deterministic testing; prevent consumers from stitching relationships ad hoc everywhere.
6. **Guard boundaries.** Validate inputs, authorize before serving views, handle missing links, and enforce cross-field invariants.
7. **Choose dynamic vs. pre-stored.** Introduce caches/materialized views/read models only when queries repeat or run too heavy, backed by explicit update strategies.
8. **Define consistency and refresh.** Snapshots/versions, event ordering, idempotency, retries, rebuilds, and lag alerts.
9. **Measure and verify.** Compare p95/p99 latency, query counts, rows read, allocations, memory, bytes transferred, cache hit rates, and freshness; verify business accuracy.

## 13. Common Mistakes

**"One data model should serve every consumer."** Not necessarily. A canonical model unifies core meanings, while individual views can pick structures tailored to lists, details, alerts, or analytics.

**"Returning fewer fields always makes queries faster."** Not always. Storage may still read full pages/rows, execute joins, or compute expressions. Inspect query plans and actual bytes.

**"The read model is the new source of truth."** Not automatically. Derived outputs can lag; you must know how to sync or rebuild them and where write rules are enforced.

**"UI pagination is enough."** No. If the server loads every order and picks 20, I/O and CPU remain huge. Filter and paginate at the data source appropriately.

**"Joins always keep one row per entity."** False for one-to-many and many-to-many relationships; account for row multiplication, grouping, and duplicate counts.

**"Because data has an ID, anyone can fetch by ID."** False. Knowing an ID is not proof of authorization; servers must check caller identity and resource scope before returning views.

**"With SoA/ECS, every view is automatically optimal."** No. A layout tuned for scanning components can perform poorly for single-entity lookups. Pick per workload and measure.

## 14. Self-Check Exercises

### Scenario A — Learning Platform

A system has `Student`, `Course`, `Enrollment`, and `LessonProgress`. Students need an "Enrolled Courses" page, instructors need per-student progress lists, and operations needs overall completion rates per course. Which views should be created?

> **Hint:** Student page joins their own enrollments + course titles + progress; instructor view joins enrollments with students, progress, and course management permissions; operations report aggregates by course ID. Exclude emails or private fields from views that do not need them. If reporting is expensive, consider a read model with documented lag.

### Scenario B — Product Price Change

A product currently costs 120,000, while an order last month sold at 100,000. Should a historical revenue report pull the price from Product or OrderLine?

> **Hint:** Use the committed transaction price, alongside applicable refund/tax policies. Joining current Product can supply names or categories if policy allows, but never alter historical transaction amounts.

### Scenario C — Slow UI Loading 200 Orders

Server code loads 200 orders, then queries the database twice per order for lines and customer details. Propose improvements without altering data semantics.

> **Hint:** Measure N+1, batch-load by sets of order IDs/customer IDs, or use appropriately indexed queries/joins/projections. Project only needed fields, bound record counts, and paginate at source. Compare latency/bytes before and after; prevent join row multiplication from inflating sums.

### Scenario D — Dashboard Mismatches List Count

The dashboard shows 50 orders while the order list shows 51 because the analytics read model lags by a few seconds. Is this automatically a bug?

> **Hint:** It depends on the freshness contract. If immediate consistency is required, read from the same snapshot or update synchronously. If eventual consistency is acceptable, display version/last-updated timestamps and ensure reliable refresh pipelines.

## Conclusion

**Building data views tailored to each usage need** turns a single relationship model into **outputs with exact contracts for every consumer**: lists, details, aggregates, business actions, or batch jobs. Start by defining the source of truth, link keys, historical data semantics, required fields, and access permissions; then pick suitable projections, joins, aggregates, or read models. DOP keeps data–processing boundaries sharp, limits shared mutation, and eases transformation testing; DOD guides indexes, batching, SoA, ECS, and locality when needed. **A good view must be ergonomic, business-accurate, secure, explicitly bounded in freshness, and efficient for real access patterns.**

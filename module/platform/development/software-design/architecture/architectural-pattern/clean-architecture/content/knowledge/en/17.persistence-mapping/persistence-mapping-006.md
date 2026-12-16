# Designing Projections and Queries to Prevent N+1 Without Leaking ORMs into Use Cases

A **List Orders** screen needs to display 30 orders for a customer: order ID, status, placement timestamp, line item count, total item quantity, and the subtotal across line items. A developer writes one query fetching 30 orders, then loops over each order to read `order.items`. With an ORM supporting lazy loading, each read of `items` can issue a new `SELECT`. The result is **1 + 30 queries**. When the list grows to 50, the query count becomes 51; if each line also queries product details, round trips climb even higher.

To fix it, a hasty approach passes `PrismaClient` or `IQueryable<Order>` directly to the use case, letting it decide `include`, `select`, `join`, or `AsNoTracking()`. That might cut N+1 in one scenario, yet **pulls ORM details into the inner core**, coupling business policy to drivers, schemas, and fetching strategies. Another approach runs `include` on every relation "just to be safe"—which can cause **row explosion**, over-fetching, and broken pagination.

In **Clean Architecture**, **application owns data needs and output port contracts**; **the persistence adapter owns projection mapping, SQL/ORM query plans, batching, and transactions/snapshots**. The use case asks to "return a page of order summaries for a customer," not "join table X" or "include collection Y." Domain continues to own business rules; a read-only projection does not automatically become an aggregate root or authoritative financial decision source.

This lesson belongs to the **Persistence Mapping** chapter of the Clean Architecture module on separating business policy from UI, databases, and frameworks under the **Dependency Rule**. After this lesson, you will be able to:

- Diagnose N+1 using query counts, call graphs, lazy loading, and real data rather than measuring request duration alone.
- Distinguish **entities/aggregates**, **application read projections**, **database rows/ORM models**, and **HTTP response DTOs**.
- Keep `select`, `join`, `group by`, `batch loading`, and mapping inside the persistence adapter instead of the use case.
- Design a paginated read port with a **narrow projection**, authorization filters, cursors, and deterministic ordering.
- Implement an orders page using **one header query + one aggregate query** whose round trips do not scale with page size.
- Spot traps like one-to-many `JOIN`s, row multiplication, pre-/post-join pagination, precision loss on money, and cross-query consistency.
- Compare batched queries, join/aggregate, eager loading, DataLoader, read models, and keyset pagination by context.
- Write unit tests, adapter contract tests, integration tests, query-count tests, and Dependency Rule checks.

## 1. N+1 Is a Query-Strategy Problem, Not Just an ORM Problem

An **N+1 query** is a data-access pattern where fetching **N primary objects** triggers **N additional queries** to load related data, typically after one initial query. It is a common pitfall in lazy-loading ORMs, though it also happens with raw SQL or per-item external API calls.

Example:

~~~ts
// infrastructure/orm - code causing N+1.
const orders = await orm.order.findMany({
  where: { tenantId, customerId },
  take: 30,
});

const result = [];
for (const order of orders) {
  // One query per order if items is a lazy relation.
  const lines = await orm.orderLine.findMany({
    where: { orderId: order.id },
  });
  result.push({
    orderId: order.id,
    itemCount: lines.length,
  });
}
~~~

Illustrative query count:

\[
Q(N) = 1 + N
\]

With `N=30`, 31 query round trips can occur. That does **not** mean duration is literally 31 times one query's duration: connection pooling, caching, query plans, and network latency all matter. Still, **query count growing linearly with item count** is a significant design signal.

### 1.1. N+1 Can Hide Behind Small Demo Data

| Orders on Page | Header Queries | Per-Order Line Queries | Total Queries |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 2 |
| 10 | 1 | 10 | 11 |
| 30 | 1 | 30 | 31 |
| 50 | 1 | 50 | 51 |

These are **counts derived from the example structure**, not benchmark measurements. If an ORM supports **batch lazy loading** or relation caching, real numbers may differ; always measure via instrumentation rather than guessing from loops.

### 1.2. Multi-Level N+1

A screen with orders → order lines → product details:

~~~text
SELECT 30 orders                       -- 1 query
For each order: SELECT order_lines     -- up to 30 queries
For each line: SELECT product          -- potentially hundreds of queries
~~~

Depending on the ORM, an identity map may avoid re-querying **the exact same product**, yet offers no general protection against N+1. If the view accesses `order.items[0].product.name`, the issue can still happen even when the controller calls no repository explicitly.

### 1.3. N+1 Happens in APIs and Gateways Too

Instead of one SQL query per order, an adapter calling a pricing SDK 30 times still commits "N+1 network calls" in a broader sense. Batching or gateway projections can help, subject to partner contracts. **This lesson focuses on persistence**, though the principle holds: I/O batching belongs to adapters/gateways, never entities.

## 2. Identify What Data the Screen Actually Needs

Before optimizing, separate **display data** from **business aggregates**.

The listing screen needs only:

| Field | Meaning | Source / Unit |
| --- | --- | --- |
| `orderId` | Order identifier. | Stable ID, not a row/ORM handle. |
| `status` | Order status. | Enum in application vocabulary. |
| `placedAtEpochMs` | Placement timestamp. | Unix milliseconds, safe integer. |
| `lineCount` | Number of line items. | Non-negative integer, bounds-checked. |
| `itemQuantity` | Total product units. | Sum of `quantity`, not row count. |
| `lineSubtotalVnd` | Sum of `quantity × unitPriceVnd` across lines. | **Integer VND string**, never rounded via floating point. |

In this example, `lineSubtotalVnd` is the **sum of lines using snapshot prices at placement**, excluding discounts, taxes, shipping fees, or refunds. It must **not** be treated as "amount payable" when a real app has complex pricing policies. To display final totals, read the **settled authoritative figure** or a projection whose contract covers all financial policies.

### 2.1. A Projection Shapes Data Around Read Needs

~~~ts
export type OrderOverview = Readonly<{
  orderId: string;
  status: "PLACED" | "PACKED" | "SHIPPED";
  placedAtEpochMs: number;
  lineCount: number;
  itemQuantity: number;
  lineSubtotalVnd: string;
}>;
~~~

`OrderOverview` is not an entity with a `ship()` behavior, not an ORM row, and not a JSON object exposing column names like `placed_at_ms`. It is an **application read model**: a data contract the use case needs to fulfill its listing goal.

### 2.2. No Need to Reconstitute Full Aggregates Just to Render a Row

If the screen needs only those six fields, loading all of:

- every line item;
- detailed payment records;
- fulfillment history;
- customer objects;
- product variants, media, and inventory;

just to count lines and sum quantities is **over-fetching**. Full aggregates fit when a use case must **make state-changing decisions** governed by aggregate invariants; read-only listings can use projections.

**Using projections does not break Clean Architecture.** It is an output-port capability owned by application and implemented by the adapter with efficient SQL/ORM queries. CQRS can apply this without requiring two databases or event sourcing.

## 3. Right Dependency Direction: Use Case States the Need, Adapter Chooses the Query Plan

~~~mermaid
flowchart TB
    subgraph O["Interface Adapters / Infrastructure"]
      HTTP["HTTP List Orders Controller"]
      SQL["SqlOrderOverviewReader"]
      MAP["SQL Row/Projection Mapper"]
      DATABASE["Database / ORM Driver"]
      ROOT["Composition Root"]
    end
    subgraph A["Application"]
      IB["ListCustomerOrdersInputBoundary"]
      UC["ListCustomerOrders Interactor"]
      PORT["OrderOverviewReader Port"]
      DTO["OrderOverview / PageCursor DTO"]
    end
    subgraph D["Domain"]
      SEM["Order status vocabulary / policies"]
    end

    HTTP --> IB
    UC -. "implements" .-> IB
    UC --> PORT
    UC --> DTO
    UC --> SEM
    SQL -. "implements" .-> PORT
    SQL --> MAP
    SQL --> DATABASE
    ROOT --> UC
    ROOT --> SQL
    ROOT --> HTTP
~~~

The diagram emphasizes **source dependencies**, not runtime execution order. At runtime, the use case invokes `OrderOverviewReader` and the SQL adapter performs I/O; yet application never imports `PrismaClient`, `IQueryable`, query builders, or rows/proxies.

### 3.1. Comparing Right and Wrong Interfaces

Avoid:

~~~ts
// Application depends on ORM: violates Dependency Rule.
interface OrderReader {
  query(): Prisma.OrderFindManyArgs;
  findMany(args: Prisma.OrderFindManyArgs):
    Promise<Prisma.OrderGetPayload<unknown>[]>;
}

// Also concerning: returning IQueryable<T> so the use case calls
// Where/Include/ToListAsync, pushing I/O decisions inward.
~~~

Prefer:

~~~ts
interface OrderOverviewReader {
  readPage(query: OrderOverviewQuery): Promise<OrderOverviewPage>;
}
~~~

`OrderOverviewQuery` uses business criteria (tenant, customer, page size, cursor), with no ORM `select`, `include`, `where`, or table names. Thus the SQL adapter can use JOINs, CTEs, batch queries, or materialized read models **without touching the use case**, as long as the contract holds.

### 3.2. When to Read a Projection vs When to Read an Entity?

| Goal | Suitable Data | Why |
| --- | --- | --- |
| List 50 orders and total quantities. | `OrderOverview` projection. | Few fields, no aggregate behavior needed. |
| Show monthly summary report. | Aggregate/grouping projection. | Purpose-built set query. |
| Change delivery address with status rules. | `Order` entity + version. | Needs invariant protection and concurrency control. |
| Settle payment with discounts, taxes, fees. | Domain policy/aggregate and authoritative data. | Simple SQL subtotal cannot act as final price. |
| Inspect each SKU prior to shipment. | Aggregate or specialized port. | Decision data/behavior must be exact. |

Never force every read screen through full entities just because the system uses the repository pattern; nor let projections replace domain invariants during write commands.

## 4. End-to-End Example: A Customer Orders Page

The following assumptions serve only this lesson:

1. A placed order has `tenantId`, `customerId`, `orderId`, `status`, and `placedAtEpochMs`.
2. The listing shows statuses `PLACED`, `PACKED`, and `SHIPPED`; other statuses are excluded from this list.
3. Every order in the listing must have at least one valid line item.
4. Each line stores positive integer `quantity` and non-negative integer `unit_price_vnd` **as of placement**, not live product prices.
5. `lineSubtotalVnd` is the sum of `quantity × unit_price_vnd`, not final payment after promos, taxes, or fees.
6. The actor is authenticated; `tenantId` and `customerId` must come from the verified actor, never trusted from client-supplied body/query parameters.
7. The list has a max page size of **50**, ordered by `placedAtEpochMs DESC, orderId DESC`; on timestamp ties, `orderId` breaks ties.
8. The cursor marks the position after the last record of the previous page; **never use a cursor as proof of authorization**.
9. Within each page, the adapter strives to read data under the **same read snapshot** so an old-version header is never paired with new-version line aggregates.

### 4.1. Why Deterministic Ordering Matters

`ORDER BY placed_at_ms DESC` is insufficient when multiple orders share the same timestamp. Repeated queries can swap tied orders, causing duplicates or skipped items across pages. Adding `id DESC` yields a total ordering **if IDs are unique within scope and have a stable comparison order**.

With string UUIDs, database collation lexical ordering can differ from JavaScript string ordering; **the adapter must follow one consistent convention** when querying and encoding/decoding cursors. In this example, all cursor comparisons execute in SQL, never re-sorted in JavaScript.

### 4.2. Why Filter by Tenant Upfront?

If the adapter loads orders across the whole system and lets the use case filter out records not belonging to the customer, out-of-scope data **has already crossed the boundary**. It also over-reads, breaks pagination, and creates side-channel risks. Filter `tenant_id` and `customer_id` right in the header query; keep scope filters in the aggregate query too as defense in depth.

## 5. Ports and DTOs Owned by Application

Instead of accepting an ORM query object, the use case defines application-meaningful types:

~~~ts
// application/order-overview-contract.ts
export type OrderOverviewStatus = "PLACED" | "PACKED" | "SHIPPED";

export type OrderListCursor = Readonly<{
  placedAtEpochMs: number;
  orderId: string;
}>;

export type OrderOverview = Readonly<{
  orderId: string;
  status: OrderOverviewStatus;
  placedAtEpochMs: number;
  lineCount: number;
  itemQuantity: number;
  lineSubtotalVnd: string;
}>;

export type OrderOverviewQuery = Readonly<{
  tenantId: string;
  customerId: string;
  pageSize: number;
  after: OrderListCursor | null;
}>;

export type OrderOverviewPage = Readonly<{
  items: readonly OrderOverview[];
  nextCursor: OrderListCursor | null;
}>;

export interface OrderOverviewReader {
  readPage(query: OrderOverviewQuery): Promise<OrderOverviewPage>;
}

export type VerifiedCustomer = Readonly<{
  tenantId: string;
  customerId: string;
}>;

export type ListCustomerOrdersInput = Readonly<{
  actor: VerifiedCustomer;
  pageSize: number;
  cursor: OrderListCursor | null;
}>;

export type ListCustomerOrdersResult =
  | Readonly<{ ok: true; page: OrderOverviewPage }>
  | Readonly<{ ok: false; code: "INVALID_INPUT" }>;

export interface ListCustomerOrdersInputBoundary {
  execute(input: ListCustomerOrdersInput):
    Promise<ListCustomerOrdersResult>;
}
~~~

**No SQL/ORM types appear in these signatures.** The cursor holds a timestamp and ID because that is the **application-published listing order**, not a `DbCursor` holding a transaction or session. If the product needs cursors completely opaque, token encoding/versioning can live in the input adapter or behind a dedicated port contract; application still never needs a query builder.

### 5.1. `Readonly` Is Not Runtime Validation

TypeScript's `Readonly` does not validate data coming from HTTP or DB drivers. Input adapters must parse shapes; use cases validate required bounds; SQL mappers validate rows. A JSON-decoded cursor token can hold wrong types, oversized numbers, or blank IDs even if TypeScript claims the type matches after `as`.

## 6. Interactor Orchestrates, Never Decides `JOIN` or `SELECT`

~~~ts
// application/list-customer-orders.ts
import type {
  ListCustomerOrdersInput,
  ListCustomerOrdersResult,
  ListCustomerOrdersInputBoundary,
  OrderOverviewReader,
  OrderListCursor,
} from "./order-overview-contract";

function isValidCursor(value: unknown): value is OrderListCursor {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) return false;
  const c = value as Record<string, unknown>;
  return Number.isSafeInteger(c.placedAtEpochMs) &&
    typeof c.placedAtEpochMs === "number" &&
    c.placedAtEpochMs >= 0 &&
    c.placedAtEpochMs <= 8_640_000_000_000_000 &&
    typeof c.orderId === "string" && c.orderId.trim().length > 0;
}

export class ListCustomerOrders
  implements ListCustomerOrdersInputBoundary {
  constructor(private readonly reader: OrderOverviewReader) {}

  async execute(
    input: ListCustomerOrdersInput,
  ): Promise<ListCustomerOrdersResult> {
    if (!input ||
        typeof input.actor?.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Number.isSafeInteger(input.pageSize) ||
        input.pageSize < 1 || input.pageSize > 50 ||
        (input.cursor !== null && !isValidCursor(input.cursor))) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    // Never reads request/PrismaClient; never causes N+1 in interactor.
    const page = await this.reader.readPage({
      tenantId: input.actor.tenantId,
      customerId: input.actor.customerId,
      pageSize: input.pageSize,
      after: input.cursor,
    });
    return { ok: true, page };
  }
}
~~~

The use case validates verified actor context and pagination limits, invokes **one output port**, and returns the result. It does not know whether the adapter runs one SQL statement, two SQL statements, or reads a materialized read model.

**Authentication provenance matters:** `VerifiedCustomer` is a contract, not an automatic TypeScript proof of authentication. Controllers must populate the actor from verified middleware/session state; service-to-service tokens or CLIs must supply an identity matching authorized permissions.

### 6.1. One Port Call Does Not Guarantee One Database Call

This is easily misunderstood. `reader.readPage()` is called once, yet internally it could run:

- 1 large query;
- 2 batched queries;
- 1 header query + N line queries (**N+1**);
- a query against a materialized read table;
- a cache or API call.

Therefore, beyond **use case unit tests**, you need **adapter/query-count tests** measuring actual I/O. Hiding N+1 behind an interface does not mean N+1 is fixed.

## 7. Query Plan: Two Batched Queries, Independent of Page Size

In this example, we choose:

1. **Query A:** fetch up to `pageSize + 1` order headers filtered by tenant/customer in keyset order. The extra lookahead row indicates whether a next page exists.
2. **Query B:** fetch **line item aggregates for all IDs on the page** in a single SQL query using `GROUP BY order_id`.
3. **Mapping:** join results inside the adapter via `Map<orderId, Aggregation>`, preserving Query A's ordering and constructing fresh output DTOs.

For any non-empty page, the query count is **2** whether displaying 1, 10, 30, or 50 orders, assuming those two driver queries run. On an empty page, only Query A runs.

| Displayed Orders | Sample N+1 Strategy | Two-Query Batch |
| ---: | ---: | ---: |
| 1 | 2 | 2 |
| 10 | 11 | 2 |
| 30 | 31 | 2 |
| 50 | 51 | 2 |

It is not true that "two queries are always faster than one." A well-indexed `JOIN + GROUP BY` with proper pagination can beat it. Here, **two bounded queries** clearly demonstrate how to avoid N-scaled round trips without inflating rowsets; measure latency, rows examined, bytes transferred, CPU, and query plans on real data.

### 7.1. Query A — Fetch One Page of Headers Without Joining Collections

PostgreSQL-style syntax example; adapters can use query builders or ORMs to generate equivalent SQL:

~~~sql
-- When there is no cursor, omit the after branch completely.
SELECT
    o.id AS order_id,
    o.status,
    o.placed_at_epoch_ms
FROM orders AS o
WHERE o.tenant_id = :tenantId
  AND o.customer_id = :customerId
  AND o.status IN ('PLACED', 'PACKED', 'SHIPPED')
  AND (
      :afterPlacedAtMs IS NULL
      OR o.placed_at_epoch_ms < :afterPlacedAtMs
      OR (
          o.placed_at_epoch_ms = :afterPlacedAtMs
          AND o.id < :afterOrderId
      )
  )
ORDER BY o.placed_at_epoch_ms DESC, o.id DESC
LIMIT :pageSizePlusOne;
~~~

`:...` denotes **illustrative placeholders**. In real implementations, use driver parameter binding properly—never concatenate request strings into SQL. `:afterPlacedAtMs` and `:afterOrderId` must appear together; the adapter should build **two query templates** (with and without cursor) to keep expressions and query plans clean rather than forcing nulls through every driver.

Avoid `OFFSET 200000` just because an API asks for page 4000; large offsets force the database to scan and discard many rows. Keyset pagination generally fits unbounded feeds better, though pagination UX and sorting requirements must still be evaluated.

### 7.2. Query B — Aggregate All Lines for the Selected ID Set

~~~sql
SELECT
    li.order_id,
    COUNT(*)::text AS line_count_text,
    SUM(li.quantity::numeric)::text AS item_quantity_text,
    SUM(li.quantity::numeric * li.unit_price_vnd::numeric)::text
        AS line_subtotal_vnd_text
FROM order_lines AS li
JOIN orders AS o
  ON o.id = li.order_id
 AND o.tenant_id = li.tenant_id
WHERE o.tenant_id = :tenantId
  AND o.customer_id = :customerId
  AND li.order_id = ANY(:orderIds)
GROUP BY li.order_id;
~~~

Intentional details:

- `:orderIds` comes **from Query A's results**, already scope-filtered—never directly from an arbitrary ID list sent by an HTTP client.
- `JOIN orders` and `o.tenant_id/o.customer_id` enforce scope as defense in depth; key names and join predicates must match the **real schema keys**, especially if IDs are only unique per tenant.
- `COUNT(*)` counts line rows; `SUM(quantity)` counts units. They are not the same quantity.
- `SUM(quantity::numeric * unit_price_vnd::numeric)` avoids JavaScript precision loss and reduces integer overflow risk on multiplication prior to SQL summation. The example assumes prices and quantities are integers with suitable representations.
- Casting aggregates to `text` gives the mapper **digit strings** to parse safely; never use `Number(...)` for potentially huge monetary totals.
- `GROUP BY order_id` returns one aggregate row per order with lines; the adapter must handle missing or unexpected extra rows.

**SQL dialect capabilities vary.** `::numeric` and `ANY(array)` are PostgreSQL syntax; on SQL Server, MySQL, or an ORM, implement with appropriate numeric types and array/IN parameters instead of copying syntax verbatim.

### 7.3. Why Not Join Headers and Lines First, Then Apply `LIMIT 50`?

Wrong:

~~~sql
SELECT o.id, li.id, li.quantity
FROM orders AS o
LEFT JOIN order_lines AS li ON li.order_id = o.id
WHERE o.customer_id = :customerId
ORDER BY o.placed_at_epoch_ms DESC
LIMIT 50;
~~~

`LIMIT 50` here caps **joined result rows**, not **50 orders**. If the first order has 20 line items, it consumes 20 result rows; the page may contain only a handful of orders, and the last order's lines can get sliced mid-order. Some ORMs try to work around this with subqueries or `DISTINCT`, which you should not guess at.

The fix is to **paginate roots/headers first, then join/aggregate over the selected roots**; the two-query strategy above accomplishes this cleanly.

## 8. Persistence Adapter: Mapper Builds Only Application DTOs, Never Returns Rows or ORM Proxies

The SQL adapter will:

- Run both queries inside one **read snapshot** (unless the page is empty).
- Parse rows and aggregates into application-meaningful types.
- Check for corrupt data, line-less orders, or duplicate aggregate IDs.
- Join by `orderId` key while preserving Query A's order.
- Instantiate fresh objects with allowed fields only; never return raw rows, connections, or lazy collections.

### 8.1. Adapter-Internal Database Interface

~~~ts
// infrastructure/sql/order-overview-db.ts
import type {
  OrderListCursor,
} from "../../application/order-overview-contract";

export type SqlHeaderRow = Readonly<{
  order_id: unknown;
  status: unknown;
  placed_at_epoch_ms: unknown;
}>;

export type SqlAggregateRow = Readonly<{
  order_id: unknown;
  line_count_text: unknown;
  item_quantity_text: unknown;
  line_subtotal_vnd_text: unknown;
}>;

export interface SqlReadTransaction {
  selectPagedOrderHeaders(args: {
    tenantId: string;
    customerId: string;
    after: OrderListCursor | null;
    limit: number;
  }): Promise<readonly SqlHeaderRow[]>;

  selectLineAggregates(args: {
    tenantId: string;
    customerId: string;
    orderIds: readonly string[];
  }): Promise<readonly SqlAggregateRow[]>;
}

export interface OrderOverviewDatabase {
  // Technical contract: callback runs against a consistent
  // read snapshot, with the transaction ending after callback.
  withRepeatableRead<T>(
    task: (tx: SqlReadTransaction) => Promise<T>,
  ): Promise<T>;
}
~~~

`OrderOverviewDatabase` here is an **adapter-internal infrastructure interface**, not an application output port. A PostgreSQL implementation can use a **read-only + `REPEATABLE READ`** transaction so both `SELECT`s share a snapshot; another NoSQL/driver implementation must offer an equivalent consistency guarantee or document its limits. Not every ORM needs an explicit transaction when executing a single aggregating SQL statement.

### 8.2. Runtime-Validating External Data Mapper

~~~ts
// infrastructure/sql/order-overview-mapping.ts
import type {
  OrderOverviewStatus,
} from "../../application/order-overview-contract";
import type {
  SqlHeaderRow, SqlAggregateRow,
} from "./order-overview-db";

export class CorruptOrderProjection extends Error {
  constructor() {
    super("Invalid order overview projection data");
  }
}

export function nonemptyId(value: unknown): string {
  if (typeof value !== "string" || !value.trim()) {
    throw new CorruptOrderProjection();
  }
  return value;
}

export function parseCountText(
  value: unknown,
  allowZero: boolean,
): number {
  if (typeof value !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(value)) {
    throw new CorruptOrderProjection();
  }
  const n = BigInt(value);
  if ((!allowZero && n === 0n) ||
      n > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new CorruptOrderProjection();
  }
  return Number(n); // Already verified within safe integer range.
}

export function parseMoneyText(value: unknown): string {
  if (typeof value !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(value)) {
    throw new CorruptOrderProjection();
  }
  // Keep exact digits; never convert large money to number.
  return value;
}

export type ParsedHeader = Readonly<{
  orderId: string;
  status: OrderOverviewStatus;
  placedAtEpochMs: number;
}>;

export type ParsedAggregate = Readonly<{
  orderId: string;
  lineCount: number;
  itemQuantity: number;
  lineSubtotalVnd: string;
}>;

export function parseHeader(row: SqlHeaderRow): ParsedHeader {
  if (row.status !== "PLACED" &&
      row.status !== "PACKED" &&
      row.status !== "SHIPPED") {
    throw new CorruptOrderProjection();
  }
  const epoch = row.placed_at_epoch_ms;
  if (typeof epoch !== "number" ||
      !Number.isSafeInteger(epoch) ||
      epoch < 0 || epoch > 8_640_000_000_000_000) {
    throw new CorruptOrderProjection();
  }
  return {
    orderId: nonemptyId(row.order_id),
    status: row.status,
    placedAtEpochMs: epoch,
  };
}

export function parseAggregate(
  row: SqlAggregateRow,
): ParsedAggregate {
  return {
    orderId: nonemptyId(row.order_id),
    lineCount: parseCountText(row.line_count_text, false),
    itemQuantity: parseCountText(row.item_quantity_text, false),
    lineSubtotalVnd: parseMoneyText(row.line_subtotal_vnd_text),
  };
}
~~~

**Key point:** SQL aggregates use `numeric`, which drivers can return as strings. The mapper checks a digit regex, converts counts/quantities to `number` **only after safe-integer verification**, and keeps `lineSubtotalVnd` as a string.

If the business permits negative amounts (adjustments/refunds) or decimals, the contract must use an appropriate Value Object/decimal representation—never silently relax the regex to accommodate "weird data."

### 8.3. Joining Results by ID, Never by Position

~~~ts
// infrastructure/sql/sql-order-overview-reader.ts
import type {
  OrderOverviewReader, OrderOverviewQuery,
  OrderOverviewPage, OrderOverview,
} from "../../application/order-overview-contract";
import type {
  OrderOverviewDatabase,
} from "./order-overview-db";
import {
  CorruptOrderProjection,
  parseHeader, parseAggregate,
} from "./order-overview-mapping";

export class SqlOrderOverviewReader
  implements OrderOverviewReader {
  constructor(private readonly db: OrderOverviewDatabase) {}

  async readPage(
    query: OrderOverviewQuery,
  ): Promise<OrderOverviewPage> {
    if (!Number.isSafeInteger(query.pageSize) ||
        query.pageSize < 1 || query.pageSize > 50 ||
        !query.tenantId || !query.customerId) {
      throw new TypeError("Invalid OrderOverviewQuery");
    }

    return this.db.withRepeatableRead(async (tx) => {
      const rawHeaders = await tx.selectPagedOrderHeaders({
        tenantId: query.tenantId,
        customerId: query.customerId,
        after: query.after,
        limit: query.pageSize + 1,
      });
      if (rawHeaders.length > query.pageSize + 1) {
        throw new CorruptOrderProjection();
      }

      const headers = rawHeaders.map(parseHeader);
      const hasMore = headers.length > query.pageSize;
      const pageHeaders = headers.slice(0, query.pageSize);

      if (pageHeaders.length === 0) {
        return Object.freeze({
          items: Object.freeze([]),
          nextCursor: null,
        });
      }

      const ids = pageHeaders.map((h) => h.orderId);
      const idSet = new Set(ids);
      if (idSet.size !== pageHeaders.length) {
        throw new CorruptOrderProjection();
      }

      const rawAggregates = await tx.selectLineAggregates({
        tenantId: query.tenantId,
        customerId: query.customerId,
        orderIds: ids,
      });
      const aggregateById = new Map<
        string, ReturnType<typeof parseAggregate>
      >();

      for (const row of rawAggregates) {
        const agg = parseAggregate(row);
        if (!idSet.has(agg.orderId) ||
            aggregateById.has(agg.orderId)) {
          throw new CorruptOrderProjection();
        }
        aggregateById.set(agg.orderId, agg);
      }

      // Example assumption: every placed order on the page must have lines.
      if (aggregateById.size !== pageHeaders.length) {
        throw new CorruptOrderProjection();
      }

      const items: OrderOverview[] = pageHeaders.map((h) => {
        const agg = aggregateById.get(h.orderId);
        if (!agg) throw new CorruptOrderProjection();
        return Object.freeze({
          orderId: h.orderId,
          status: h.status,
          placedAtEpochMs: h.placedAtEpochMs,
          lineCount: agg.lineCount,
          itemQuantity: agg.itemQuantity,
          lineSubtotalVnd: agg.lineSubtotalVnd,
        });
      });

      const last = pageHeaders[pageHeaders.length - 1];
      const nextCursor = hasMore
        ? Object.freeze({
            placedAtEpochMs: last.placedAtEpochMs,
            orderId: last.orderId,
          })
        : null;

      return Object.freeze({
        items: Object.freeze(items),
        nextCursor,
      });
    });
  }
}
~~~

Core differences:

- **No** `for (const order) await db.selectLines(order.id)`.
- Calls `selectLineAggregates` **once** for all selected IDs.
- `Map` joins by `orderId`, never assuming the database returns aggregates in header order.
- Mapper throws on missing, duplicate, or out-of-page aggregates instead of silently falling back to `0` when the contract requires at least one line.
- Every output is a brand-new data object holding no query builders, ORM relations, transactions, or row references.
- `nextCursor` points to **the last displayed header** when a lookahead `pageSize+1` row exists, never to the lookahead row itself.

### 8.4. Limitations of the Illustrative Code

Production implementations must also handle driver possibilities: transaction snapshot unavailability, network errors, query timeouts, SQL injection prevention, mapping `Date` or `bigint` rows, ID collation, and anomalous query results. If the adapter uses an ORM, `withRepeatableRead` hooks into the ORM's transaction API; **the use case still sees only `OrderOverviewReader`**.

Never convert every exception inside `withRepeatableRead` into `INVALID_INPUT`. Use technology-neutral errors such as `ReadStoreUnavailable`, `CorruptOrderProjection`, or `UnexpectedReadFailure` classified by the adapter; the outer error handler logs and returns a safe error without leaking raw SQL exceptions. When retrying transient failures on read-only operations, still bound total time and attempt count.

## 9. A Single Query Can Also Be Right: CTE Root Page Then Aggregate

The two-query strategy is not the only option. One SQL statement can both paginate roots and aggregate:

~~~sql
WITH page AS (
    SELECT o.id, o.status, o.placed_at_epoch_ms
    FROM orders AS o
    WHERE o.tenant_id = :tenantId
      AND o.customer_id = :customerId
      AND o.status IN ('PLACED', 'PACKED', 'SHIPPED')
      -- Keyset predicate same as Query A.
    ORDER BY o.placed_at_epoch_ms DESC, o.id DESC
    LIMIT :pageSizePlusOne
)
SELECT
    p.id AS order_id,
    p.status,
    p.placed_at_epoch_ms,
    COUNT(li.order_id)::text AS line_count_text,
    COALESCE(SUM(li.quantity::numeric), 0)::text
        AS item_quantity_text,
    COALESCE(
        SUM(li.quantity::numeric * li.unit_price_vnd::numeric),
        0
    )::text AS line_subtotal_vnd_text
FROM page AS p
LEFT JOIN order_lines AS li ON li.order_id = p.id
GROUP BY p.id, p.status, p.placed_at_epoch_ms
ORDER BY p.placed_at_epoch_ms DESC, p.id DESC;
~~~

Because the CTE selects **roots first**, `LIMIT` never slices an order's lines mid-way. `LEFT JOIN` exposes line-less orders (with `lineCount = 0`) so the mapper/domain contract catches data corruption per assumption. In multi-tenant schemas where IDs are not globally unique, add matching `li.tenant_id` predicates and supporting indexes. This query is **illustrative structure only**: the keyset clause must be fully implemented with safely bound cursor and scope parameters.

### 9.1. Conditions Favoring a One-Query Approach

- The query planner uses indexes well for `tenant/customer` filtering and ordering.
- Dataset and join shape do not blow up intermediate rows.
- Aggregation spans **only one collection**, avoiding multiplication from multiple one-to-many relations.
- Avoids scanning the entire dataset before root pagination.
- Tests verify exact order counts, totals, and ordering when multiple orders share timestamps.

The major benefit is **one snapshot within one statement** and fewer round trips. The tradeoff is more complex SQL, and ORMs cannot always express CTE/aggregate shapes cleanly or efficiently. Choose based on measurements and maintainability, not the slogan "fewer SQL statements is always better."

## 10. Trap of Joining Multiple One-to-Many Relations: Multiplied Totals

Suppose an order has:

- 3 line items (`order_lines`);
- 4 tracking updates (`shipment_events`).

If you `JOIN` both collections directly onto the orders table:

~~~sql
SELECT
    o.id,
    COUNT(li.id) AS line_count,
    SUM(li.quantity * li.unit_price_vnd) AS subtotal
FROM orders AS o
JOIN order_lines AS li ON li.order_id = o.id
JOIN shipment_events AS se ON se.order_id = o.id
WHERE o.id = :orderId
GROUP BY o.id;
~~~

The intermediate result can contain **3 × 4 = 12 rows**, inflating `COUNT(li.id)` to 12 and adding each line's subtotal four times. A common mistake is adding `COUNT(DISTINCT li.id)` and assuming it is fixed: `SUM(quantity * price)` is still multiplied. Nor is `SUM(DISTINCT amount)` safe if two distinct lines share the same amount, as it drops valid amounts.

### 10.1. Separate Aggregations Before `JOIN`

~~~sql
WITH line_totals AS (
  SELECT
      order_id,
      COUNT(*) AS line_count,
      SUM(quantity::numeric * unit_price_vnd::numeric) AS subtotal
  FROM order_lines
  GROUP BY order_id
),
event_totals AS (
  SELECT order_id, COUNT(*) AS event_count
  FROM shipment_events
  GROUP BY order_id
)
SELECT
    o.id,
    lt.line_count,
    lt.subtotal,
    COALESCE(et.event_count, 0) AS event_count
FROM orders AS o
LEFT JOIN line_totals AS lt ON lt.order_id = o.id
LEFT JOIN event_totals AS et ON et.order_id = o.id
WHERE o.id = :orderId;
~~~

Each collection is aggregated **separately by `order_id`** before joining, so `subtotal` is never multiplied by tracking event count. In production, **filter the order ID set first** or push predicates into the CTEs so you do not aggregate **the entire table** just to render one page. This skeleton explains **correct math**, not a fully tuned production query.

### 10.2. When You Need Child Lists, Not Just Totals

An order detail screen may need 20 line items, not just totals. You can:

1. Query the authorized single-order header.
2. Query lines for that one ID.
3. Query tracking events for that ID if truly needed.

For **one order**, three queries are not N+1 by order count. For **50 orders**, three queries per order become N+1; batch lines/tracking by ID sets, or design a different endpoint. "A single query" matters less as a quality metric than **correctness, bounded data, and I/O not scaling with N**.

## 11. Batching, Eager Loading, and DataLoader: Choosing by Need

| Strategy | Best When | Benefits | Risks to Measure |
| --- | --- | --- | --- |
| **Batched `SELECT IN`** | N roots need one set of related info. | Near-constant round trips per bounded page. | Oversized `IN`, memory, mapping, parameter limits. |
| **`JOIN + GROUP BY`** | Single/multi-table summary aggregates cleanly. | Fewer round trips, DB handles aggregation. | Join explosion, heavy sort/group, broken pagination. |
| **CTE page first then `JOIN`** | Paginating roots and fetching aggregates together. | One statement, consistent snapshot. | Complex SQL, suboptimal plan without right indexes. |
| **Eager load collection** | Whole entity/collection is genuinely needed. | Avoids surprise lazy queries. | Over-fetching, Cartesian product, large object graphs. |
| **ORM split query** | ORM supports loading collections in batched queries. | Can reduce row explosion. | Query count, snapshot consistency, pagination semantics. |
| **DataLoader / request batching** | GraphQL resolvers load relations per field. | Coalesces key lookups into batches, per-request cache. | Cross-user/tenant cache leaks, batch scheduling, wrong scope. |
| **Materialized read model** | Read-heavy reports/views with low real-time churn. | Fast queries, minimal read-time joins. | Staleness, event sync, versioning, reconciliation. |

### 11.1. Eager Loading Does Not Automatically Mean Optimal

With an ORM, adding `include: { lines: true, payments: true, shipmentEvents: true }` eliminates lazy N+1 yet introduces:

- Row duplication from joining multiple collections.
- Thousands of in-memory objects just to display a few numbers.
- Harder-to-optimize query plans, higher locks/memory usage.
- Wrong root sets when pagination applies across joins.

If the ORM uses **split queries**, it may run batched queries automatically rather than a single join; measure actual query counts, pagination behavior, and consistency. Never judge solely from `include` or `select` keywords in code.

### 11.2. DataLoader Must Be Request/Tenant-Scoped

A batch loader keyed by `orderId` can help in GraphQL. However, a **singleton DataLoader cache** shared across customers and keyed solely by `orderId` can leak another tenant's data or stale unauthorized data. Instantiate loaders **per request/operation** or enforce strict scoping keys, authorization, and invalidation.

For the summary screen in this lesson, `OrderOverviewReader.readPage` with an explicit specialized contract is usually simpler than introducing DataLoader or ORM relations into application.

### 11.3. Do Not Replace N+1 with One Giant Query

`WHERE id IN (:allIds)` with millions of IDs can blow past bind-parameter limits, exhaust memory, pick poor query plans, or time out. **The page size of 50** in our example is an intentional bound, not merely a UI choice.

If a job truly needs to process millions of records, that is a separate **batch/export use case** with streaming/chunking, watermarks, deadlines, checkpoints, and its own contract; never use a listing endpoint to pull the whole database.

## 12. Keyset Pagination, Cursors, and Concurrent Data Changes

### 12.1. Keyset vs Offset

`OFFSET n LIMIT k` is easy to implement yet has two issues:

1. At large offsets, the database must walk past many rows before returning the page.
2. If new orders are inserted at the top between two calls, offset shifts can **duplicate or skip** records at page boundaries.

Keyset pagination uses the sort keys of the previous page's final row:

~~~sql
-- Sort DESC by (placed_at_epoch_ms, id).
WHERE o.tenant_id = :tenantId
  AND o.customer_id = :customerId
  AND (
      o.placed_at_epoch_ms < :afterPlacedAtMs
      OR (
          o.placed_at_epoch_ms = :afterPlacedAtMs
          AND o.id < :afterOrderId
      )
  )
ORDER BY o.placed_at_epoch_ms DESC, o.id DESC
LIMIT :pageSizePlusOne;
~~~

Never flip `<` to `>` while keeping `DESC` ordering. Both timestamps and IDs must maintain consistent representation and comparison ordering across calls.

### 12.2. A Cursor Is a Position, Not an Authorization Credential

A cursor encoded from `{ placedAtEpochMs, orderId }` can be tampered with by users. **Tampering with a cursor must never grant different read access**: queries still filter strictly by `tenant/customer` from the verified actor, and adapters still validate shapes.

If the API must prevent cursor tampering, hide IDs, support expiration, or bind cursors to filters/query versions, use an **HMAC-signed** versioned token or server-side cursor storage. Signing tokens does not replace authorization checks. Contracts must define whether invalid or expired cursors return `INVALID_INPUT` or another explicit code.

### 12.3. Single-Page Snapshot Consistency vs Cross-Page Consistency

Suppose Query A reads headers at `t1`; before Query B runs, a line item is modified. If both `SELECT`s run under isolation that does not preserve a snapshot, the output can mix old headers with new aggregates.

A **read-only `REPEATABLE READ` transaction** in PostgreSQL lets both queries observe the same MVCC snapshot within the transaction (subject to practical deployment caveats). The adapter's `withRepeatableRead` contract aims for that guarantee.

However, page 1 read in request A and page 2 read in request B are typically **two distinct transactions**, so they may observe two different snapshots. Keyset stabilizes navigation by sort keys, **without creating an immutable snapshot across an entire browsing session**. Reports requiring multi-page snapshot consistency may need snapshot tokens, as-of watermarks, versioned views, or a dedicated mechanism.

### 12.4. Never Hold Database Transactions Open Across Network Calls

Adapters can hold a short read transaction across two SQL statements, yet should never keep a transaction open while a controller awaits a carrier SDK, renders remote templates, or waits on user interaction. Transaction boundaries belong to designed persistence/application scopes with bounded lifetimes.

## 13. Indexes and Execution Plans: Cutting Query Count Is Not Enough

An adapter running exactly two queries can still be slow if both scan millions of rows. Optimization targets include:

- **Round trips:** how many times the app talks to the database.
- **Rows examined:** how many rows/index entries the database must scan.
- **Bytes transferred:** whether unnecessary columns/collections are returned.
- **CPU / sort / aggregate:** whether large datasets are sorted or grouped.
- **Memory:** whether the ORM creates object graphs or row explosions.
- **Tail latency:** p95/p99 endpoint latency, not just averages.
- **Consistency:** whether returned fields share a consistent snapshot and meaning.

### 13.1. Index for Header Queries

For tenant/customer filtering and deterministic ordering, a PostgreSQL candidate index:

~~~sql
CREATE INDEX idx_orders_customer_timeline
ON orders (
    tenant_id,
    customer_id,
    placed_at_epoch_ms DESC,
    id DESC
);
~~~

This index can let the database locate a customer's rows and walk them in chronological order without sorting the entire set, depending on data distribution and execution plan. If listing only a fixed subset of statuses, a **partial index** can also help:

~~~sql
CREATE INDEX idx_orders_visible_timeline
ON orders (
    tenant_id,
    customer_id,
    placed_at_epoch_ms DESC,
    id DESC
)
WHERE status IN ('PLACED', 'PACKED', 'SHIPPED');
~~~

Do not blindly create both indexes in every system. Indexes add write overhead, disk usage, and maintenance costs; evaluate query workloads, cardinality, update churn, and planner behavior. Run tools such as `EXPLAIN (ANALYZE, BUFFERS)` in safe environments to inspect the **actual plan**, rather than guessing an index will be chosen.

### 13.2. Index for Line Aggregation Queries

~~~sql
CREATE INDEX idx_order_lines_tenant_order
ON order_lines (tenant_id, order_id);
~~~

Query B filters by a set of order IDs and tenant. A matching index retrieves lines for that exact set efficiently. Consider a covering index with `INCLUDE (quantity, unit_price_vnd)` on PostgreSQL for read-heavy workloads if index cost is acceptable; never assume an index-only scan always occurs, as visibility maps and runtime conditions still apply.

### 13.3. Use Measurements in Context

When investigating:

~~~text
Endpoint: GET /orders (pageSize=50)
queryCount: 2
headerRowsReturned: 51
aggregateRowsReturned: 50
linesExamined: measured from DB, never inferred from returned rows
bytesTransferred: measured
p95Latency: measured
planIndex: observed via EXPLAIN, never guessed
~~~

Do not base decisions on made-up latency numbers. Query-count tests prove **no per-order query loop occurs** on the tested code path; performance tests and production tracing evaluate load, indexes, and latency.

## 14. HTTP Input Adapter: Cursors at the Boundary, Never Passing ORM Handles into Application

In our example, clients may send:

~~~text
GET /orders?pageSize=20&cursor=<opaque-token>
~~~

The input adapter:

1. Extracts `tenantId` and `customerId` from the authenticated actor.
2. Parses `pageSize`, bounding structure and token length.
3. Decodes `cursor` into an application `OrderListCursor` (or rejects invalid input).
4. Invokes `ListCustomerOrdersInputBoundary.execute()`.
5. Encodes `nextCursor` and serializes DTO results; never returns `PrismaCursor` or SQL rows.

### 14.1. Outer Cursor Mapper Example

~~~ts
// infrastructure/http/order-cursor-codec.ts (Node.js)
import { Buffer } from "node:buffer";
import type {
  OrderListCursor,
} from "../../application/order-overview-contract";

export class InvalidPageCursor extends Error {}

export function encodeCursor(cursor: OrderListCursor): string {
  return Buffer.from(JSON.stringify({
    v: 1,
    t: cursor.placedAtEpochMs,
    id: cursor.orderId,
  }), "utf8").toString("base64url");
}

export function decodeCursor(value: unknown): OrderListCursor | null {
  if (value === undefined) return null;
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 512 ||
      !/^[A-Za-z0-9_-]+$/.test(value)) {
    throw new InvalidPageCursor();
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(
      Buffer.from(value, "base64url").toString("utf8"),
    );
  } catch {
    throw new InvalidPageCursor();
  }

  if (!parsed || typeof parsed !== "object" ||
      Array.isArray(parsed)) throw new InvalidPageCursor();
  const c = parsed as Record<string, unknown>;
  if (c.v !== 1 ||
      typeof c.t !== "number" ||
      !Number.isSafeInteger(c.t) ||
      c.t < 0 || c.t > 8_640_000_000_000_000 ||
      typeof c.id !== "string" ||
      !c.id.trim() || c.id.length > 160) {
    throw new InvalidPageCursor();
  }
  return { placedAtEpochMs: c.t, orderId: c.id };
}
~~~

**Security note:** `base64url` is only **encoding**, not encryption or signing. Clients can decode or edit cursors. The example tolerates this because `tenant/customer` are bound by the verified actor on every query; the cursor is merely a position. If tampering or cross-filter replay must be blocked, use signed versioned tokens and verify scope/expiry per product requirements.

### 14.2. Controller Receives the Use Case, Not the ORM

~~~ts
// infrastructure/http/list-orders-route.ts (illustrative)
import type {
  ListCustomerOrdersInputBoundary,
} from "../../application/order-overview-contract";
import {
  InvalidPageCursor, decodeCursor, encodeCursor,
} from "./order-cursor-codec";

function parsePageSize(value: unknown): number {
  if (value === undefined) return 20;
  if (typeof value !== "string" ||
      !/^[1-9][0-9]?$/.test(value)) {
    throw new TypeError("Invalid pageSize");
  }
  const size = Number(value);
  if (size < 1 || size > 50) {
    throw new TypeError("pageSize out of bounds");
  }
  return size;
}

export function registerOrderListRoute(
  router: Router,
  useCase: ListCustomerOrdersInputBoundary,
): void {
  router.get(
    "/orders",
    requireVerifiedCustomer,
    async (req, res, next) => {
      try {
        let pageSize: number;
        let cursor;
        try {
          pageSize = parsePageSize(req.query.pageSize);
          cursor = decodeCursor(req.query.cursor);
        } catch (error) {
          if (error instanceof TypeError ||
              error instanceof InvalidPageCursor) {
            res.status(400).json({ code: "INVALID_INPUT" });
            return;
          }
          throw error;
        }

        const result = await useCase.execute({
          actor: {
            tenantId: req.auth.tenantId,
            customerId: req.auth.customerId,
          },
          pageSize,
          cursor,
        });

        if (!result.ok) {
          res.status(400).json({ code: result.code });
          return;
        }

        res.setHeader("Cache-Control", "private, no-store");
        res.status(200).json({
          items: result.page.items,
          nextCursor: result.page.nextCursor === null
            ? null : encodeCursor(result.page.nextCursor),
        });
      } catch (error) {
        next(error);
      }
    },
  );
}
~~~

`Router`, `requireVerifiedCustomer`, and `req.auth` are illustrative HTTP framework elements. Ensure **error responses** on sensitive endpoints also obey appropriate cache and logging policies; for instance, set cache headers in middleware prior to branching.

### 14.3. Why Not Return Raw `OrderOverviewPage` to Every Channel?

An HTTP API may return `lineSubtotalVnd` as an integer string and an opaque cursor; a CLI may print formatted currency; a batch export may write CSV. Application output provides **normalized facts**. Presenters/HTTP adapters pick channel representations. If UI wants formatted VND, never add thousand separators or `₫` inside the SQL mapper, which would break channel neutrality of the shared projection.

## 15. Query-Count Testing and Mapping Guarantees

A unit test on `ListCustomerOrders` with a fake port proves only that the interactor **calls the right capability**. To prove N+1 was avoided, test the adapter with a fake transaction **counting executed queries** and validating output shapes.

### 15.1. Fake Database Returning 30 Orders

~~~ts
// infrastructure/sql/sql-order-overview-reader.test.ts
import { strict as assert } from "node:assert";
import { SqlOrderOverviewReader } from "./sql-order-overview-reader";
import type {
  OrderOverviewDatabase, SqlReadTransaction,
} from "./order-overview-db";

function makeFakeDb(orderCount: number) {
  let headerQueries = 0;
  let aggregateQueries = 0;

  const tx: SqlReadTransaction = {
    async selectPagedOrderHeaders(args) {
      headerQueries++;
      return Array.from(
        { length: Math.min(args.limit, orderCount) },
        (_, i) => ({
          order_id: "ORD-" + String(i + 1),
          status: "PLACED",
          placed_at_epoch_ms: 2_000_000 - i,
        }),
      );
    },
    async selectLineAggregates(args) {
      aggregateQueries++;
      return args.orderIds.map((id) => ({
        order_id: id,
        line_count_text: "2",
        item_quantity_text: "3",
        line_subtotal_vnd_text: "9007199254740993",
      }));
    },
  };

  const db: OrderOverviewDatabase = {
    async withRepeatableRead<T>(
      task: (t: SqlReadTransaction) => Promise<T>,
    ): Promise<T> {
      return task(tx);
    },
  };

  return {
    db,
    counters: () => ({ headerQueries, aggregateQueries }),
  };
}

for (const count of [1, 10, 30, 50]) {
  const fake = makeFakeDb(count);
  const reader = new SqlOrderOverviewReader(fake.db);
  const page = await reader.readPage({
    tenantId: "T-1",
    customerId: "C-1",
    pageSize: 50,
    after: null,
  });
  assert.equal(page.items.length, count);
  assert.deepEqual(fake.counters(), {
    headerQueries: 1, aggregateQueries: 1,
  });
  assert.equal(page.items[0].lineSubtotalVnd, "9007199254740993");
}

const empty = makeFakeDb(0);
const emptyPage = await new SqlOrderOverviewReader(empty.db).readPage({
  tenantId: "T-1",
  customerId: "C-1",
  pageSize: 50,
  after: null,
});
assert.equal(emptyPage.items.length, 0);
assert.deepEqual(empty.counters(), {
  headerQueries: 1, aggregateQueries: 0,
});
~~~

This test shows `SqlOrderOverviewReader` issues exactly **one header query and one aggregate query** for root counts from 1 to 50 with a fake DB. It cannot prove that real ORM-generated queries contain no hidden N+1. You need **integration tests with the real SQL driver/ORM** and query logging/counters to verify real round trips.

### 15.2. Pagination Test with Lookahead Row

~~~ts
import { strict as assert } from "node:assert";

const fake = makeFakeDb(51);
const reader = new SqlOrderOverviewReader(fake.db);
const page = await reader.readPage({
  tenantId: "T-1",
  customerId: "C-1",
  pageSize: 50,
  after: null,
});

assert.equal(page.items.length, 50);
assert.equal(page.items[0].orderId, "ORD-1");
assert.equal(page.items[49].orderId, "ORD-50");
assert.deepEqual(page.nextCursor, {
  placedAtEpochMs: 2_000_000 - 49,
  orderId: "ORD-50",
});
assert.deepEqual(fake.counters(), {
  headerQueries: 1, aggregateQueries: 1,
});
~~~

This uses the `makeFakeDb` helper from Section 15.1. It verifies that **the 51st row never appears in `items`**, the cursor points to the 50th row, and the aggregate query receives only displayed IDs. To test page 2, the fake must simulate **keyset filtering by cursor**, rather than returning the first 50 IDs unconditionally as this simple fake does.

### 15.3. Testing Mapping Does Not Leak Rows or Trust Aggregate Ordering

A fake can intentionally return aggregates in reverse order:

~~~ts
// Test idea: suppose headers are [A, B, C],
// aggregates return [C, A, B].
const headerIds = ["A", "B", "C"];
const aggregateIds = ["C", "A", "B"];

// Expect page.items to preserve A, B, C in header order.
// For each ID, counts/subtotals must match that exact ID.
// Never match by array index across the two queries.
~~~

Additional cases to test:

| Raw Data Received by Adapter | Expected Outcome |
| --- | --- |
| Valid headers, aggregates returned out of order. | Matched by ID; header order preserved. |
| Headers contain two rows with same `order_id`. | `CorruptOrderProjection`. |
| Aggregates missing an ID when all orders require lines. | `CorruptOrderProjection`. |
| Aggregate returns an ID outside the page. | `CorruptOrderProjection`. |
| `line_count_text = "3.5"`. | Reject non-integer data. |
| `item_quantity_text = "-1"`. | Reject negative quantity. |
| `line_subtotal_vnd_text = "1e6"`. | Reject format violating contract. |
| `line_subtotal_vnd_text = "9007199254740993"`. | Preserve **exact** string without digit loss. |
| `placed_at_epoch_ms` is string when contract expects number. | Mapping error or explicit driver-contract parsing. |
| Unsupported header status. | Mapping error; never arbitrarily map to `PLACED`. |
| Empty page. | Empty items, null cursor, Query B never executed. |

**Never use `JSON.parse(JSON.stringify(ormModel))` to "strip proxies"**: it drops `bigint`, breaks `Date` types, and accidentally picks up extra fields. The mapper should read required scalars explicitly and construct a validated object shape.

### 15.4. Testing Use Case Independently of SQL

~~~ts
// application/list-customer-orders.test.ts
import { strict as assert } from "node:assert";
import { ListCustomerOrders } from "./list-customer-orders";
import type {
  OrderOverviewReader, OrderOverviewQuery,
} from "./order-overview-contract";

const received: OrderOverviewQuery[] = [];
const reader: OrderOverviewReader = {
  async readPage(query) {
    received.push(query);
    return Object.freeze({ items: Object.freeze([]), nextCursor: null });
  },
};
const useCase = new ListCustomerOrders(reader);

const ok = await useCase.execute({
  actor: { tenantId: "T-1", customerId: "C-1" },
  pageSize: 20,
  cursor: null,
});
assert.equal(ok.ok, true);
assert.equal(received.length, 1);
assert.deepEqual(received[0], {
  tenantId: "T-1",
  customerId: "C-1",
  pageSize: 20,
  after: null,
});

const invalid = await useCase.execute({
  actor: { tenantId: "T-1", customerId: "C-1" },
  pageSize: 999,
  cursor: null,
});
assert.deepEqual(invalid, {
  ok: false, code: "INVALID_INPUT",
});
assert.equal(received.length, 1); // Never calls DB when size is invalid.
~~~

This unit test imports no drivers, query builders, or concrete SQL repositories. It serves as **evidence of the dependency boundary**, not a performance test.

## 16. Integration Tests: Query Plans, Snapshots, and Tenant Isolation

After adapter fake tests, an integration suite against a real database must confirm:

1. **Page sizes:** 0, 1, 20, 50, 51 orders; exact item counts and `nextCursor`.
2. **Timestamp ties:** multiple orders sharing `placedAtEpochMs` paginate cleanly with no duplicates or gaps via `id DESC`.
3. **Aggregate math:** 1 order with many lines, many orders with varied prices/quantities, zero multiplied totals.
4. **Two tenants:** actor T1/C1 cannot read orders of T2/C1 or T1/C2; both Query A and Query B enforce scope.
5. **Concurrent mutation:** update lines between Query A and Query B; snapshot guarantees consistent output per call (if contract requires).
6. **Round-trip count:** use driver/ORM query instrumentation; verify query count does not grow with `N` within page bounds.
7. **Execution plan:** inspect index scan / bitmap / seq scan / sort on realistic data; never deduce index usage from index names.
8. **Precision:** subtotals exceeding `Number.MAX_SAFE_INTEGER` retain every digit.
9. **Mapping failures:** unknown status rows, bad amounts/quantities, and transaction failures are classified properly rather than returning an empty page.
10. **Pagination across concurrent changes:** verify intentional behavior and document cross-request limitations.

### 16.1. Verifying No Hidden N+1 Behind ORM Relations

A SQL adapter might write:

~~~ts
const orders = await orm.order.findMany({ /* ... */ });
return Promise.all(
  orders.map(async (order) => ({
    id: order.id,
    lines: await orm.orderLine.findMany({
      where: { orderId: order.id },
    }),
  })),
);
~~~

`Promise.all` runs queries **concurrently**, yet still issues **N extra queries**. N+1 is about **round-trip count and scaling with N**, not just sequential wall-clock time. It also strains connection pools and increases DB load.

Query logging must count ORM-generated SQL statements triggered when reading relations or serializing entities. Writing `await Promise.all(...)` or reducing `await` lines in code does not fix N+1.

### 16.2. Testing Page Consistency Is Not Testing Write Locking

A read-only snapshot prevents combining data from two different instants, yet is not a lock blocking others from editing orders. Read use cases need not hold locks while users view screens. Subsequent **write** commands still need status/version checks and invariants in application/domain.

### 16.3. Controlling Telemetry Data

Query logs and distributed traces can capture order IDs, customer IDs, SQL parameters, prices, or personal data. When adding observability for N+1:

- Prefer **query counts, durations, operation kinds, and correlation IDs**.
- Redact or hash identifiers per policy.
- Never log raw customer addresses, payment tokens, or full output DTOs.
- Enable detailed query-parameter logging only in controlled test environments when strictly necessary.

## 17. Common Anti-Patterns

| Symptom | Problem | Fix |
| --- | --- | --- |
| Use case imports `PrismaClient` or ORM models. | Violates Dependency Rule; hard to swap ORM. | Port belongs to application; SQL adapter maps rows/projections. |
| Port returns `IQueryable<Order>` / query builder. | Inner caller decides SQL and I/O lifecycle. | Return materialized `OrderOverviewPage`. |
| Loop `findLines(order.id)` inside adapter for N-order page. | 1+N queries. | Batch by IDs or aggregate properly. |
| `Promise.all(orders.map(fetchLines))`. | N queries in parallel—still N+1. | One batched query. |
| Eager-load every collection. | Row explosion, huge object graphs. | Narrow projection matching need. |
| Join lines and events then `SUM` money. | Subtotals multiplied by Cartesian join. | Aggregate each collection separately before join. |
| `LIMIT 50` after joining order-lines. | 50 result rows, not 50 orders. | Paginate roots first. |
| `SELECT *` then spread row into DTO. | Over-fetching, leaked fields, schema coupling. | Explicit select/allowlist, scalar parsing. |
| Letting frontend compute final payable total from line subtotals. | May miss taxes, discounts, fees. | Domain pricing policy / authoritative total. |
| `Number(totalVnd)` for formatting. | Precision loss on large amounts. | Keep `BigInt`/decimal and format in presenter. |
| Load then filter tenant inside use case. | Out-of-scope data leaked and pagination broken. | Filter tenant/customer inside SQL adapter. |
| Cursor holds only `placedAt`, no ID tie-breaker. | Duplicates/gaps on equal timestamps. | Total ordering with stable tie-breaker key. |
| Singleton DataLoader cache keyed by `orderId`. | Cross-tenant/actor data leak. | Request-scoped loader or isolated cache keys. |
| Two queries without shared snapshot when consistency is required. | Header and subtotal can skew. | Read snapshot / single-statement query. |
| Asserting only `latency < 100 ms` in tests. | CI machines fluctuate; misses N+1 structure. | Query-count + correctness tests; benchmark separately. |
| Replacing N+1 with one `IN` containing millions of IDs. | Memory/bind/plan failures. | Bound page sizes; chunk/stream for batch jobs. |

### 17.1. Avoid Turning a Query Problem into Domain Coupling

This is a poor design:

~~~ts
// Application dictates persistence shape.
async function execute(query: Prisma.OrderWhereInput) {
  return this.prisma.order.findMany({
    where: query,
    include: { lines: { include: { product: true } } },
  });
}
~~~

It violates the **inward dependency direction** and turns a query plan into the use case's API. Even if `include` makes current code faster, short-term speed does not compensate for locking domain/application to an ORM. You can use the exact same `select/include` **inside the adapter** without exporting ORM types on the port.

### 17.2. A Fast Query Returning Wrong Data Is Still a Failure

A single-round-trip query whose subtotal is multiplied by 4 due to joining tracking events is not a "successful optimization." **Correctness is the prerequisite**, followed by I/O and latency optimization. For money, summation errors are far worse than slow page loads.

## 18. Refactoring Process from N+1 to a Contracted Projection

Suppose a system currently has a controller reading `OrderEntity[]`, and views access `order.lines` and `line.product`. A controlled migration path:

1. **Specify exactly what the screen needs:** ID, status, timestamp, `lineCount`, `itemQuantity`, `lineSubtotal`, page size/cursor.
2. **Define money semantics:** subtotal vs payable total; snapshot prices vs current prices; where rounding/tax policies live.
3. **Measure baseline:** query counts for `N=1/10/30/50`, row counts, endpoint p95, and realistic data scale—never measure only with 2 demo orders.
4. **Trace dependencies:** do application/domain import ORM/SQL? Do views access lazy relations?
5. **Define `OrderOverview` in application:** ORM-independent output DTO/port with clear units and representations.
6. **Design the input boundary:** verified actor, bounded `pageSize`, stable cursor, no SQL expressions accepted.
7. **Pick the query strategy:** single-query CTE or header + batched aggregate; guarantee root pagination accuracy.
8. **Move SQL/ORM mapping into the adapter:** parse status, epoch, counts, and money; never return rows/proxies.
9. **Enforce tenant/customer filters in the query:** never wait for the use case to filter post-fetch.
10. **Verify consistency:** single SQL statement or read snapshot across multi-query reads when results must align.
11. **Add indexes thoughtfully:** inspect query plans before/after on realistic volumes, weighing write cost.
12. **Write correctness tests:** multiple lines, tied timestamps, missing aggregates, overflow, invalid statuses, and page cursors.
13. **Write query-count tests:** verify query count does not scale with root count per page.
14. **Run integration tests with real ORM/driver:** observe lazy loading, statement counts, and transaction isolation.
15. **Switch controllers/views to output DTOs:** never call repositories inside presenters or format money in SQL.
16. **Remove old paths and monitor production:** ensure no parallel eager/lazy paths remain and watch for regressions.

### 18.1. Never Mix Performance Refactoring with Policy Changes

If the system previously showed **final payment after discounts**, switching to **undiscounted line snapshot sum**—even if faster—is a **wrong business change**. Before modifying queries, establish what the displayed number means and lock it down with specification tests.

When discounts, taxes, or price changes apply, choose the authoritative source or a business-maintained read model rather than cramming complex pricing logic into `SUM(quantity * unitPrice)` and calling it domain policy.

### 18.2. Recording an Architecture Decision

A short ADR can state:

~~~text
Decision: ListCustomerOrders uses OrderOverviewReader.
Read shape: 6 scalar fields, returns no lines or ORM entities.
Query: page headers + batch aggregate, shared read snapshot.
Page limit: 50, order by placed_at_ms DESC, id DESC.
Authorization: scoped by verified tenantId/customerId.
Money: integer VND as string; never use number for subtotal.
Observability: query count and plans checked in integration tests.
Tradeoff: two round trips instead of a more complex single SQL CTE.
Revisit when: real workload or cross-page snapshot needs change.
~~~

An ADR helps the team understand **why** the strategy was chosen instead of accidentally adding `include: true` and reintroducing N+1 in a later change.

## 19. Practice Exercises

### Exercise A — Counting N+1 by Query Count

A screen fetches 40 orders in one query, then for each order runs one query for lines and one query for tracking.

**Requirement:** calculate maximum query count for the sequential version and propose how to reduce it relative to root count.

**Hint:** `1 + 40 + 40 = 81` queries (if each call emits one query). One approach queries headers, queries lines by `orderIds IN (...)`, and queries tracking events by ID set—roughly 3 queries for a non-empty page, before accounting for other queries. No need to pull the ORM into the use case.

### Exercise B — `JOIN` and Broken Pagination

A developer writes:

~~~sql
SELECT o.id, li.quantity
FROM orders o
JOIN order_lines li ON li.order_id = o.id
ORDER BY o.placed_at_epoch_ms DESC
LIMIT 20;
~~~

**Requirement:** explain why this is not "the 20 most recent orders" and rewrite it into a correct query plan.

**Hint:** `LIMIT` applies to post-`JOIN` rows, so one order with many lines eats multiple slots. Select 20 **header IDs first** via a CTE or Query A, then join/aggregate or load lines by that ID set.

### Exercise C — Two Collections Breaking the Subtotal

An order has 3 lines: 10,000, 20,000, 30,000 VND, plus 4 shipment events. A query joins both lines and events and runs `SUM(line.price)`.

**Requirement:** what wrong subtotal is produced, and why is `SUM(DISTINCT ...)` not a general fix?

**Hint:** 60,000 gets multiplied by 4 to 240,000 VND. `SUM(DISTINCT price)` collapses equal prices across distinct lines; it does not represent the true sum. Aggregate each collection separately before joining.

### Exercise D — Port Boundaries and ORM

Application uses:

~~~ts
interface OrderReader {
  list(args: Prisma.OrderFindManyArgs): Promise<Prisma.Order[]>;
}
~~~

**Requirement:** replace it with a use-case-meaningful output port, and specify where `select`/`include` belong.

**Hint:** Use `OrderOverviewReader.readPage(OrderOverviewQuery): Promise<OrderOverviewPage>` owned by application. `PrismaClient`, `select`, `orderBy`, batching, and row mapping belong in the persistence adapter.

### Exercise E — Using a Projection for Write Operations

A `CancelOrder` use case fetches `OrderOverview` containing ID, status, and subtotal, then directly executes `UPDATE orders SET status='CANCELLED'`.

**Requirement:** why is a read projection insufficient to authorize cancellation?

**Hint:** Cancellation may depend on payments, shipments, refunds, permissions, and versions. Use domain invariants/use cases over authoritative data with conditional updates. Fast read projections do not guarantee command consistency.

### Exercise F — Large Money and Precision

A SQL aggregate returns `line_subtotal_vnd_text = "9007199254740993"`. A developer wants to use `Number(value)` to attach a currency symbol.

**Requirement:** describe the bug that can occur and the proper design.

**Hint:** Values past `Number.MAX_SAFE_INTEGER` get rounded. The adapter preserves the validated integer string, the application DTO declares VND units, and the presenter parses with `BigInt`/decimal to format without losing digits.

### Exercise G — Cursors, Duplicate Timestamps, and Concurrent Edits

Orders A and B share the same `placedAtEpochMs`. The API puts only the last row's timestamp in the page 1 cursor.

**Requirement:** what can happen to B on page 2, and what is the fix?

**Hint:** Use `(placedAtEpochMs, id)` as a total-order key; keyset predicates must use both in matching `DESC` direction. Orders can still change between two requests, so keyset alone does not create a session-wide snapshot.

### Exercise H — Lazy Relations in the Presenter

A use case returns ORM `Order[]` to the presenter, and the presenter reads `order.lines.length` to show `lineCount`. In demo tests no extra queries appeared because the ORM cached relations, yet production hits N+1.

**Requirement:** identify two design flaws and how to test for them.

**Hint:** ORM proxies crossed the boundary, and the presenter triggered hidden I/O. Return a projection with precomputed line counts; add adapter/integration tests with query instrumentation and uncached relations verifying query counts do not scale with N.

### Exercise I — Two Queries and Snapshots

Query A fetches 20 orders at `t1`. Between Query A and B, a job edits a line item's quantity. Query B returns the new subtotal while status/timestamp reflect the older snapshot.

**Requirement:** what mechanism guarantees a single snapshot, and what limits remain?

**Hint:** A single SQL statement or a read-only transaction with snapshot-preserving isolation such as `REPEATABLE READ` on a suitable DB. Two separate paginated HTTP requests still normally observe two different snapshots; session-wide snapshot reporting needs additional design.

### Exercise J — Where Should Tenant Filtering Happen?

An adapter loads 100 orders across all tenants and hands them to the use case; the use case filters down to 20 orders belonging to the customer.

**Requirement:** list performance, security, and pagination risks.

**Hint:** Unauthorized data crossed the boundary; over-reading occurred; 20 post-filter items is not an accurate scoped page of 20. `WHERE tenant_id/customer_id` must live in the root query, and the aggregate query must also enforce scope.

### Exercise K — Choosing Indexes After Cutting Query Count

Queries dropped from 51 to 2, yet the page remains slow when a customer has one million orders. Query A filters by tenant/customer and sorts by time `DESC` and ID `DESC`.

**Requirement:** propose a candidate index and how to confirm it helps.

**Hint:** Composite index `(tenant_id, customer_id, placed_at_epoch_ms DESC, id DESC)`. Run `EXPLAIN (ANALYZE, BUFFERS)` in a safe environment and compare rows scanned, sorts, and p95; weigh write overhead and partial indexes.

### Exercise L — Are Two-Query Tests Enough to Claim "N+1 Fixed"?

A fake transaction executes `selectPagedOrderHeaders` once and `selectLineAggregates` once. Unit tests pass, yet the real ORM implementation of `selectLineAggregates` calls `findOne` per ID internally.

**Requirement:** specify additional tests and the limits of fakes.

**Hint:** Fakes test only adapter-internal abstractions. You need query counters on the **real driver/ORM**, across varying root counts, plus correctness and latency/plan checks on representative data.

## 20. Review Checklist for Projections and N+1-Safe Queries

- [ ] Read use case goals are explicit; required display fields are listed with types and units.
- [ ] Read projections carry only needed fields; full aggregates/ORM graphs are not loaded automatically.
- [ ] Projections belong to application/output ports, free of column names, transaction handles, or ORM models.
- [ ] Domain/application never import `PrismaClient`, `IQueryable`, `EntityManager`, or SQL query builders.
- [ ] Use cases invoke capabilities like `readPage` rather than dictating `select/include/join`.
- [ ] Lazy loading never fires outside persistence adapters, especially inside presenters or controllers.
- [ ] Query counts are measured for `N=1, 10, 30, and 50` or representative sizes.
- [ ] Query count does not grow linearly with root count in bounded pages.
- [ ] `Promise.all` is not mistaken for eliminating N+1 when it still runs N queries.
- [ ] Page sizes have sensible upper bounds; never replaced with an unbounded giant `IN`.
- [ ] Pagination applies to **roots first** before joining/aggregating collections.
- [ ] Sorting has a deterministic tie-breaker; cursors use matching keyset comparison direction.
- [ ] Cursors are never treated as authorization; tenant/customer come from verified actors.
- [ ] Header queries filter tenant/customer and status per contract.
- [ ] Aggregate queries use only selected IDs and still enforce data scope.
- [ ] Subtotals are never multiplied when joining two one-to-many collections.
- [ ] `COUNT(lines)` and `SUM(quantity)` are distinguished; subtotals have clear definitions.
- [ ] Integer VND totals compute/serialize accurately without large-number `number` coercion in JavaScript.
- [ ] Mappers validate statuses, epochs, counts, quantities, subtotals, and missing/duplicate data.
- [ ] Aggregates join by `orderId`, never by SQL row position.
- [ ] Output DTOs contain no rows, proxies, SDK responses, lazy relations, or excess sensitive fields.
- [ ] Adapters have a snapshot/transaction strategy across multi-query reads when contracts require consistency.
- [ ] It is documented that single-page consistency does not imply cross-page consistency.
- [ ] Indexes are evaluated via query plans and workloads rather than guesswork.
- [ ] Query-count/integration tests exist against real ORMs/drivers, not just fake ports.
- [ ] Use case unit tests are database-independent; adapter contract tests verify mapping and scope.
- [ ] Presenters only format output; never call repositories to fill missing fields.
- [ ] Domain write policies are never replaced by display-oriented SQL subtotal math.
- [ ] Logging and tracing do not accidentally record PII, query parameters, or financial payloads.
- [ ] Explicit decisions document when to use `JOIN`, batching, split queries, DataLoader, or read models.

## Conclusion

**N+1 usually forms when object-graph navigation dictates I/O count**: a list of N orders triggers N line-item reads, even when code is only a few lines long and the ORM hides queries behind properties. The durable fix is not moving `include` or `PrismaClient` into the use case, but **defining exact data needs and delegating query strategy to the persistence adapter**.

In the `ListCustomerOrders` example, application knows only `OrderOverviewReader`, `OrderOverviewPage`, and a semantically stable cursor. The SQL adapter selects a page of headers within tenant/customer scope, aggregates lines across the ID set via one batch query, validates rows, and builds **pure projections**, never letting ORM proxies or query builders cross boundaries. When needed, the adapter can swap two queries for a CTE, split queries, or a read model without altering use case policy.

Proper optimization simultaneously satisfies **subtotal/quantity accuracy, tenant protection, bounded memory and I/O, proper snapshots, stable pagination ordering, and testability**. Query counts, execution plans, and latency serve as complementary evidence. That is the practical payoff of the **Dependency Rule**: the business defines *what data it needs and what it means*, while the persistence adapter decides *how to fetch that data efficiently with current technology*.

# Designing Queries, Pagination, and Sorting with Framework-Independent Data Types

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why repository/gateway ports should accept **application-defined query criteria**, without exposing HTTP, ORM, or query-library types.
2. Design **filters**, **sorts**, **page requests**, and **page results** with clear invariants: page limits, deterministic ordering, data units, and authorized read scopes.
3. Distinguish **offset pagination** from **cursor/keyset pagination** regarding cost, consistency, and UI requirements.
4. Map pure query types to SQL/ORM inside persistence adapters without leaking column names, `Pageable`, `Page`, or database cursors into use cases.
5. Prevent SQL injection via `ORDER BY`, unbounded queries, cross-owner data leaks, forged cursors, and loss of monetary precision.
6. Design unit tests, integration tests, and **Dependency Rule** checks tailored to each layer.

## 1. The Problem: Query Requirements Coupled to Frameworks

A **"My Orders"** screen needs filtering by status, total amount, and time range; buyers can choose sort order and paginate. A quick solution often forwards almost the entire HTTP query directly into the ORM:

~~~typescript
// Illustrative anti-pattern: HTTP/ORM/authorization mixed together.
async function listOrders(req: HttpRequest, orm: SomeOrm) {
  return orm.order.findMany({
    where: { ownerId: req.user.id, ...req.query },
    orderBy: req.query.sort,
    skip: Number(req.query.page) * Number(req.query.size),
    take: Number(req.query.size)
  });
}
~~~

This is not merely code sitting in the wrong folder. The external protocol directly dictates filters, `ORDER BY` expressions, and query cost. No contract guarantees maximum page size, ownership scoping, or stable ordering. An extra field added by the client could accidentally widen the query scope.

With Spring Data, a similar symptom is having the use case expose framework types:

~~~java
// Do not use this signature as an application core contract.
interface ListOrdersUseCase {
    org.springframework.data.domain.Page<OrderJpaEntity> list(
        org.springframework.data.domain.Pageable pageable
    );
}
~~~

The signature depends on both Spring Data and the JPA entity. Switching from REST to CLI or changing storage technology affects the use case even though **the business need** is still simply "find the customer's orders matching criteria, return one page".

**Clean Architecture places a translation boundary:** application defines *what can be filtered, what can be sorted, how large a page may be, and what results mean*; the persistence adapter decides *SQL, indexes, ORM, driver, and how rows are actually fetched*.

### Classification Question

If you remove Spring/JPA/Prisma/PostgreSQL and replace it with another data store, does the concept of **page 2, 20 orders, `PAID` status, newest first** still make sense? Yes. Therefore, they can become pure data types owned by application.

Conversely, SQL `ORDER BY`, `ResultSet`, Spring Data `Sort`, Prisma `orderBy`, or a library-specific query builder AST should **not** be types of an inner contract.

## 2. Repositories and Gateways in the Read Flow

A repository port is the contract a use case uses to access data in application vocabulary. A gateway port is a broader concept describing an external capability; a gateway may call a search engine or remote search service instead of running SQL directly.

| Component | Primary responsibility | Allowed to know frameworks? |
| --- | --- | --- |
| Entity, Value Object | Domain rules, invariants | No |
| Use case | Defines search scope, query policy | No |
| `OrderFilters`, `OrderSort`, `PageSpec` | Query contract in application terms | No |
| `OrderReadPort` | Read capability needed by the use case | No |
| Persistence/search adapter | Maps criteria, executes query, maps data | Yes, in the outer ring |
| Controller | Parses HTTP query and trusted identity | Yes, in the outer ring |
| Presenter | Transforms `PageSlice` into view model/JSON | Yes, in the outer ring |

### Read Models Do Not Have to Be Entities

A listing page typically only needs order ID, status, total amount, and creation timestamp. There is no need to load the entire aggregate with addresses, payment details, and line items just to display four fields. An application-owned **read projection** can fit better.

This does not require complex CQRS or separate databases. The same database can still serve a **read port** returning `OrderSummary` and a **write port** working with the `Order` aggregate. The unit of separation is responsibility, not the number of databases.

## 3. Running Scenario and Conventions

The **`ListMyOrders`** use case supports:

- Viewing only orders belonging to the **authenticated buyer**, never letting the client pick an arbitrary `ownerId`.
- Status filtering: **`DRAFT`**, **`PAID`**, **`CANCELLED`**.
- Filtering minimum total amount in **integer VND**, never formatted strings.
- Filtering creation time over the interval **`[createdFrom, createdBefore)`** expressed in UTC Unix epoch milliseconds.
- Sorting by **`CREATED_AT`** or **`TOTAL_VND`**, each `ASC` or `DESC`.
- **0-based index** pagination, default page size 20, max 100, max page index 10,000 in this example.
- A separate timeline mode supporting cursors ordered by **`createdAt DESC, id DESC`**.

These are **illustrative conventions**, not default limits for every system. Real products must decide filter fields, monetary ranges, indexes, cost, page depth, and consistency semantics per requirements.

### Invariants That Must Not Be Skipped

1. All queries are scoped by **`ownerId` from a trusted identity**.
2. Page size is bounded; there is no `size = -1` meaning "fetch all".
3. Sort includes a unique tie-breaker key to avoid non-deterministic ordering across rows with equal values.
4. `ORDER BY` never includes client-supplied SQL strings.
5. `totalVnd` is exact, `createdAt` uses consistent units, and null/corrupt data is never silently turned into plausible-looking defaults.
6. Returned results are application models; HTTP DTOs are produced in the presenter.

## 4. Dependency Direction and Data Flow

~~~mermaid
flowchart LR
    CLIENT["Web / CLI"] --> CTRL["Controller / input adapter"]
    CTRL --> UC["ListMyOrders use case"]
    UC --> QUERY["OrderSearchQuery"]
    UC --> PORT["OrderReadPort"]
    SQL["SQL / ORM adapter"] -.->|implements| PORT
    SQL --> DB[("Storage")]
    SQL -->|"PageSlice<OrderSummary>"| UC
    UC --> VIEW["Presenter / view mapper"]
    VIEW --> CLIENT
~~~

The diagram shows **runtime flow**. At the **source-code dependency** level, application defines `OrderReadPort`, filters, and results; the SQL adapter imports those types to implement them. Application does not import the SQL adapter class or a framework `Pageable`. The composition root knows concrete implementations to inject into the use case.

~~~text
application -> domain
application -> interface OrderReadPort (residing in application)
adapters/db -> application/domain + SQL/ORM/driver
adapters/http -> application + HTTP framework
adapters/presentation -> application + formatter
bootstrap -> concrete implementations
~~~

Dependency inversion does not forbid the use case from calling the repository at runtime: calls go through **an interface owned by the inner layer**.

## 5. Designing Framework-Independent Types

The primary examples use TypeScript, though the same representations can be implemented with Java records, Kotlin data classes, or C# records. Name types after application needs rather than framework class names.

~~~typescript
// application/orders/OrderReadContracts.ts
export type OrderState = "DRAFT" | "PAID" | "CANCELLED";
export type OrderSortField = "CREATED_AT" | "TOTAL_VND";
export type SortDirection = "ASC" | "DESC";

export type OrderFilters = Readonly<{
  states: readonly OrderState[];
  minTotalVnd?: bigint;
  createdFromMs?: number;
  createdBeforeMs?: number;
}>;

// 0-based index; size is the maximum number of rows requested.
export type PageSpec = Readonly<{
  index: number;
  size: number;
}>;

export type OrderSort = Readonly<{
  field: OrderSortField;
  direction: SortDirection;
}>;

export type OrderSummary = Readonly<{
  id: string;
  state: OrderState;
  createdAtEpochMs: number;
  totalVnd: bigint;
}>;

export type PageSlice<T> = Readonly<{
  items: readonly T[];
  pageIndex: number;
  pageSize: number;
  hasNext: boolean;
}>;

export type OrderSearchQuery = Readonly<{
  ownerId: string; // determined by application from actor.
  filters: OrderFilters;
  page: PageSpec;
  sort: OrderSort;
}>;

export interface OrderReadPort {
  search(query: OrderSearchQuery):
    Promise<PageSlice<OrderSummary>>;
}
~~~

**`OrderFilters`** contains permitted criteria; **`OrderSort`** only permits selecting from two fields, never accepting an arbitrary SQL expression; **`PageSpec`** expresses page semantics, not Spring's `PageRequest`; **`OrderSummary`** is an application projection, not an ORM entity.

### Why Doesn't `PageSlice` Require `totalCount`?

To know whether a next page exists, the adapter can read **`size + 1` rows**. That is typically a single page-read query, rather than also counting every matching row. `COUNT(*)` can be expensive, especially with complex filters or large datasets.

If the UX needs **exact order counts or total page counts**, define a `CountedPage<T>` or add `totalCount` via an explicit contract; also clarify whether the count is measured at the same snapshot as the list. **Never let a library's `Page<T>` silently dictate that every use case must compute total record counts.**

### Filter Semantics

| Field | Meaning | What needs clarification |
| --- | --- | --- |
| `states = []` | No status filter applied | Must not silently mean "no statuses match" |
| `minTotalVnd` | Total amount no lower than given value | Whole VND units; exact comparison |
| `createdFromMs` | Lower bound **inclusive** | Instant, not an ambiguous calendar date |
| `createdBeforeMs` | Upper bound **exclusive** | Prevents one transaction from falling into two adjacent intervals |
| `ownerId` | Mandatory access scope | Taken from trusted principal, never from HTTP query |
| `sort` | Permitted ordering | Must have a unique tie-breaker in the adapter |

Do not bring `vi-VN` formatting, separator-formatted money, or server timezones into `OrderFilters`. If HTTP accepts user-selected **calendar dates**, the transport layer must interpret dates under an agreed timezone before constructing an instant interval.

## 6. Normalizing and Validating Query Requests

TypeScript types do not guarantee HTTP data is valid at runtime. Application must enforce limits and semantics even if a CLI adapter or worker calls the same use case.

~~~typescript
// application/orders/MakeOrderQuery.ts
import type {
  OrderFilters, OrderSearchQuery, OrderSort,
  OrderState, OrderSortField, SortDirection
} from "./OrderReadContracts";

const MAX_PAGE_SIZE = 100;
const MAX_PAGE_INDEX = 10_000;
const MAX_FILTER_TOTAL_VND = 1_000_000_000_000n;
const STATES: readonly OrderState[] = [
  "DRAFT", "PAID", "CANCELLED"
];
const SORT_FIELDS: readonly OrderSortField[] = [
  "CREATED_AT", "TOTAL_VND"
];
const DIRECTIONS: readonly SortDirection[] = [
  "ASC", "DESC"
];

export class InvalidOrderSearch extends Error {
  constructor(public readonly field: string) {
    super("INVALID_ORDER_SEARCH");
  }
}

export function makeOrderQuery(input: {
  ownerId: string;
  states?: readonly OrderState[];
  minTotalVnd?: bigint;
  createdFromMs?: number;
  createdBeforeMs?: number;
  pageIndex: number;
  pageSize: number;
  sort: OrderSort;
}): OrderSearchQuery {
  if (typeof input.ownerId !== "string" ||
      !input.ownerId.trim()) {
    throw new InvalidOrderSearch("ownerId");
  }
  if (!Number.isSafeInteger(input.pageIndex) ||
      input.pageIndex < 0 ||
      input.pageIndex > MAX_PAGE_INDEX) {
    throw new InvalidOrderSearch("pageIndex");
  }
  if (!Number.isSafeInteger(input.pageSize) ||
      input.pageSize < 1 ||
      input.pageSize > MAX_PAGE_SIZE) {
    throw new InvalidOrderSearch("pageSize");
  }
  const states = input.states ?? [];
  if (states.some(s => !STATES.includes(s))) {
    throw new InvalidOrderSearch("states");
  }
  if (!input.sort ||
      !SORT_FIELDS.includes(input.sort.field) ||
      !DIRECTIONS.includes(input.sort.direction)) {
    throw new InvalidOrderSearch("sort");
  }
  if (input.minTotalVnd !== undefined &&
      (typeof input.minTotalVnd !== "bigint" ||
       input.minTotalVnd < 0n ||
       input.minTotalVnd > MAX_FILTER_TOTAL_VND)) {
    throw new InvalidOrderSearch("minTotalVnd");
  }
  const from = input.createdFromMs;
  const before = input.createdBeforeMs;
  for (const time of [from, before]) {
    if (time !== undefined && !Number.isSafeInteger(time)) {
      throw new InvalidOrderSearch("createdAtRange");
    }
  }
  if (from !== undefined && before !== undefined &&
      from >= before) {
    throw new InvalidOrderSearch("createdAtRange");
  }

  const filters: OrderFilters = {
    states: [...new Set(states)],
    minTotalVnd: input.minTotalVnd,
    createdFromMs: from,
    createdBeforeMs: before
  };
  return {
    ownerId: input.ownerId,
    filters,
    page: { index: input.pageIndex, size: input.pageSize },
    sort: { ...input.sort }
  };
}
~~~

The 1,000,000,000,000 VND filter cap is merely an **illustrative query rule**, not an invariant for every `Money` type in the domain. Maximum page size is enforced by application so no channel has the power to request unbounded results.

With `pageIndex <= 10,000` and `pageSize <= 100`, offset is capped at 1,000,000 in the example; this does not claim an `OFFSET 1,000,000` query will be fast. Teams must measure real queries and may enforce a smaller cap.

### Owner Scope Is Not an Optional Filter

If you design a query with an optional `ownerId`, an adapter might accidentally omit the `owner_id` predicate when a client does not pass it. Separate **mandatory security predicates** from **optional UX filters**. In this example, `ownerId` is a mandatory field constructed inside.

## 7. Use Case Constructs Queries from Trusted Identity

~~~typescript
// application/orders/ListMyOrders.ts
import type {
  OrderReadPort, OrderSort, OrderState,
  OrderSummary, PageSlice
} from "./OrderReadContracts";
import { makeOrderQuery } from "./MakeOrderQuery";

export type ListMyOrdersInput = Readonly<{
  actorId: string; // already authenticated at inbound adapter
  states?: readonly OrderState[];
  minTotalVnd?: bigint;
  createdFromMs?: number;
  createdBeforeMs?: number;
  pageIndex: number;
  pageSize: number;
  sort: OrderSort;
}>;

export interface ListMyOrdersInputBoundary {
  execute(input: ListMyOrdersInput):
    Promise<PageSlice<OrderSummary>>;
}

export class ListMyOrders
    implements ListMyOrdersInputBoundary {
  constructor(private readonly orders: OrderReadPort) {}

  execute(input: ListMyOrdersInput):
      Promise<PageSlice<OrderSummary>> {
    const query = makeOrderQuery({
      ownerId: input.actorId,
      states: input.states,
      minTotalVnd: input.minTotalVnd,
      createdFromMs: input.createdFromMs,
      createdBeforeMs: input.createdBeforeMs,
      pageIndex: input.pageIndex,
      pageSize: input.pageSize,
      sort: input.sort
    });
    return this.orders.search(query);
  }
}
~~~

The use case knows **who is searching for orders** and the listing requirements, yet builds no SQL, Hibernate Specification, or ORM filter objects. The repository adapter receives only the contract constructed by application.

A multi-tenant system may require `tenantId` and policies for viewing on someone else's behalf. In that case, query scope should be determined by an authorization-checked **read-access scope**, rather than simply trusting a client-declared `tenantId`. Organization-wide lists must also enforce read permissions in application and in the adapter.

## 8. HTTP Controller Parses Queries Without Passing Raw Queries to the ORM

Suppose a request arrives:

~~~http
GET /v1/me/orders?state=PAID,CANCELLED&page=2&size=20&sort=createdAt:desc&minTotalVnd=100000
Authorization: Bearer <access-token>
~~~

Under the illustrative contract:

- `page` is 0-based;
- `sort` accepts only `createdAt` or `total` and `asc`/`desc`;
- amount uses a non-negative decimal digit string;
- `state` is an enum code;
- there is no client-selectable `ownerId` field.

~~~typescript
// adapters/http/ParseOrdersQuery.ts
import type { ListMyOrdersInput }
  from "../../application/orders/ListMyOrders";
import type { OrderSort, OrderState }
  from "../../application/orders/OrderReadContracts";

export class InvalidOrdersHttpQuery extends Error {}

function parseInteger(
  text: string | undefined, fallback: number
): number {
  if (text === undefined) return fallback;
  if (!/^(0|[1-9][0-9]*)$/.test(text) ||
      text.length > 15) {
    throw new InvalidOrdersHttpQuery();
  }
  const n = Number(text);
  if (!Number.isSafeInteger(n)) {
    throw new InvalidOrdersHttpQuery();
  }
  return n;
}

function parseStates(text?: string): OrderState[] {
  if (text === undefined) return [];
  if (!text) throw new InvalidOrdersHttpQuery();
  const values = text.split(",");
  const allowed = ["DRAFT", "PAID", "CANCELLED"];
  if (values.some(s => !allowed.includes(s))) {
    throw new InvalidOrdersHttpQuery();
  }
  return [...new Set(values)] as OrderState[];
}

function parseSort(text?: string): OrderSort {
  if (text === undefined) {
    return { field: "CREATED_AT", direction: "DESC" };
  }
  const parts = text.split(":");
  if (parts.length !== 2) {
    throw new InvalidOrdersHttpQuery();
  }
  const field = parts[0] === "createdAt" ? "CREATED_AT"
    : parts[0] === "total" ? "TOTAL_VND" : null;
  const direction = parts[1] === "asc" ? "ASC"
    : parts[1] === "desc" ? "DESC" : null;
  if (!field || !direction) {
    throw new InvalidOrdersHttpQuery();
  }
  return { field, direction };
}

export function parseOrdersQuery(
  query: Readonly<Record<string, string | undefined>>,
  authenticatedActorId: string
): ListMyOrdersInput {
  let minTotalVnd: bigint | undefined;
  if (query.minTotalVnd !== undefined) {
    if (!/^(0|[1-9][0-9]*)$/.test(query.minTotalVnd) ||
        query.minTotalVnd.length > 20) {
      throw new InvalidOrdersHttpQuery();
    }
    minTotalVnd = BigInt(query.minTotalVnd);
  }
  return {
    actorId: authenticatedActorId,
    states: parseStates(query.state),
    minTotalVnd,
    pageIndex: parseInteger(query.page, 0),
    pageSize: parseInteger(query.size, 20),
    sort: parseSort(query.sort)
  };
}
~~~

This is an example of **parsing and mapping**, not a full HTTP framework controller. Authentication middleware must verify identity before providing `authenticatedActorId`. If the framework produces arrays/nested objects for repeated query parameters, the adapter must reject or normalize them explicitly before calling a string-expecting parser. If the client sends calendar dates, the adapter must determine the timezone and convert them into instant intervals with clear conventions.

Parse errors -> HTTP 400; missing authentication -> 401; application rejecting out-of-bounds `pageSize` -> 4xx response per contract. The presenter only transforms `PageSlice` into JSON/an appropriate format; it never pulls ORM rows directly or exposes all entity internals.

## 9. Offset Pagination: Selecting Pages by Index

With 0-based indexing:

~~~text
index=0, size=20 -> OFFSET 0 LIMIT 20
index=1, size=20 -> OFFSET 20 LIMIT 20
index=2, size=20 -> OFFSET 40 LIMIT 20
~~~

### Deterministic Ordering Is Mandatory

~~~sql
-- Missing tie-breaker: multiple rows share the same created_at_ms.
ORDER BY created_at_ms DESC;

-- With a unique, consistent tie-breaker.
ORDER BY created_at_ms DESC, id DESC;
~~~

If multiple rows share `createdAt`, the database is allowed to return them in different orders when no secondary key is present. Across page boundaries, users may see duplicates or skipped rows. Append a **unique key** such as `id` at the end of `ORDER BY`; sorting by total amount also needs one:

~~~sql
ORDER BY total_vnd ASC, id ASC;
~~~

The `id` key must genuinely be unique; collation rules between `ORDER BY` and cursor predicates must be compatible. Never assume string IDs sort chronologically.

### Fetch `size + 1` to Determine `hasNext`

If page size = 20, the query can fetch 21 rows. The adapter returns the first 20 rows; if a 21st row exists, `hasNext = true`. This avoids `COUNT(*)` in use cases that only need pagination navigation.

**`hasNext` is not an immutable promise:** new rows can be added or deleted after the query runs. If total record count is required, add an explicit count contract and evaluate the cost and consistency of `COUNT`.

### Illustrative Schema and Index

~~~sql
CREATE TABLE orders (
    id VARCHAR(64) PRIMARY KEY,
    owner_id VARCHAR(64) NOT NULL,
    state VARCHAR(20) NOT NULL,
    created_at_ms BIGINT NOT NULL,
    total_vnd BIGINT NOT NULL,
    CHECK (total_vnd >= 0)
);

CREATE INDEX idx_orders_owner_created_id
ON orders (owner_id, created_at_ms DESC, id DESC);
~~~

`created_at_ms` is stored as `BIGINT` milliseconds to avoid cursor precision mismatches between database timestamps and application timestamps. If the real DB stores `TIMESTAMP` with microseconds, preserve full cursor precision instead of truncating to milliseconds and hoping keyset pagination will not drop rows.

The index above helps per-owner timelines; queries with multiple filters or sorting by `total_vnd` may need different indexes. Always use `EXPLAIN`/`EXPLAIN ANALYZE` and load testing rather than guessing one index fits all.

### Persistence Adapter Translating Criteria to SQL

~~~typescript
// adapters/persistence/SqlOrderReadAdapter.ts
import type {
  OrderReadPort, OrderSearchQuery, OrderSummary,
  OrderState, OrderSortField, PageSlice, SortDirection
} from "../../application/orders/OrderReadContracts";

type DbParam = string | number;

interface DbRow {
  id: string;
  state: string;
  created_at_ms: string; // Driver returns BIGINT as string.
  total_vnd: string;
}

export interface DbReader {
  query<T>(
    sql: string, params: readonly DbParam[]
  ): Promise<readonly T[]>;
}

const sortColumn: Record<OrderSortField, string> = {
  CREATED_AT: "created_at_ms",
  TOTAL_VND: "total_vnd"
};
const sortDirection: Record<SortDirection, string> = {
  ASC: "ASC",
  DESC: "DESC"
};

function mapState(value: string): OrderState {
  if (value === "DRAFT" ||
      value === "PAID" ||
      value === "CANCELLED") return value;
  throw new Error("INVALID_STORED_ORDER_STATE");
}

function mapRow(row: DbRow): OrderSummary {
  if (typeof row.id !== "string" || !row.id ||
      typeof row.created_at_ms !== "string" ||
      typeof row.total_vnd !== "string") {
    throw new Error("INVALID_STORED_ORDER_DATA");
  }
  const createdAtEpochMs = Number(row.created_at_ms);
  const totalVnd = BigInt(row.total_vnd);
  if (!Number.isSafeInteger(createdAtEpochMs) ||
      totalVnd < 0n) {
    throw new Error("INVALID_STORED_ORDER_DATA");
  }
  return {
    id: row.id,
    state: mapState(row.state),
    createdAtEpochMs,
    totalVnd
  };
}

export class SqlOrderReadAdapter implements OrderReadPort {
  constructor(private readonly db: DbReader) {}

  async search(q: OrderSearchQuery):
      Promise<PageSlice<OrderSummary>> {
    const where: string[] = ["owner_id = $1"];
    const params: DbParam[] = [q.ownerId];
    const bind = (value: DbParam): string => {
      params.push(value);
      return "$" + params.length;
    };

    if (q.filters.states.length > 0) {
      const positions = q.filters.states.map(s => bind(s));
      where.push("state IN (" + positions.join(", ") + ")");
    }
    if (q.filters.minTotalVnd !== undefined) {
      where.push("total_vnd >= " +
        bind(q.filters.minTotalVnd.toString()));
    }
    if (q.filters.createdFromMs !== undefined) {
      where.push("created_at_ms >= " +
        bind(q.filters.createdFromMs));
    }
    if (q.filters.createdBeforeMs !== undefined) {
      where.push("created_at_ms < " +
        bind(q.filters.createdBeforeMs));
    }

    // Column and direction must come solely from static allowlists.
    const column = sortColumn[q.sort.field];
    const direction = sortDirection[q.sort.direction];
    if (!column || !direction) {
      throw new Error("INVALID_SORT_CONTRACT");
    }
    const orderBy = column + " " + direction +
      ", id " + direction;
    const offset = q.page.index * q.page.size;
    const limitParam = bind(q.page.size + 1);
    const offsetParam = bind(offset);

    const sql =
      "SELECT id, state, created_at_ms, total_vnd " +
      "FROM orders WHERE " + where.join(" AND ") +
      " ORDER BY " + orderBy +
      " LIMIT " + limitParam +
      " OFFSET " + offsetParam;

    const rows = await this.db.query<DbRow>(sql, params);
    return {
      items: rows.slice(0, q.page.size).map(mapRow),
      pageIndex: q.page.index,
      pageSize: q.page.size,
      hasNext: rows.length > q.page.size
    };
  }
}
~~~

SQL uses PostgreSQL-style placeholders. `DbReader` is an abstraction **inside the adapter**, not an application port; the concrete driver supplies query execution and `BIGINT` mapping. When changing ORMs/DBMS, modify the adapter layer rather than `OrderSearchQuery`.

**On injection:** filter values, limit, and offset are parameterized; column names and sort directions are never taken verbatim from the request, instead resolved via **static allowlists**. Never concatenate client-supplied `ORDER BY` strings directly into SQL.

**On NULLs:** the illustrative schema specifies `NOT NULL`. With `JOIN`s or legacy data, the adapter must detect invalid data instead of turning `NULL` amounts into `0`, `NULL` timestamps into "now", or unknown statuses into `PAID`. Stored data corruption is not a user's 400 error.

### Trade-Offs of Offset

Offset makes jumping to arbitrary page numbers easy for UIs, yet deep `OFFSET` forces the DB to scan/discard many rows; cost can grow substantially. Furthermore, if a new order is inserted at the top between page flips, the next page can repeat or skip rows. A tie-breaker ensures deterministic ordering **within one snapshot**, but does not make separate independent requests share a single snapshot.

For small datasets or UX requiring page jumps 1/2/3, offset can still be the right fit. For long, frequently changing timelines, evaluate keyset/cursor pagination.

## 10. Keyset/Cursor Pagination: Resuming from a Position

Cursor pagination does not use page index to compute `OFFSET`. Instead, it takes a **position after the last row** of the previous page to continue along the same ordering.

For a timeline allowing only:

~~~sql
ORDER BY created_at_ms DESC, id DESC
~~~

suppose the last row of the previous page has:

~~~text
created_at_ms = 1760000000000
id            = O-120
~~~

The next page needs rows **coming after** that key pair:

~~~sql
-- Continuation predicate; the full query also includes
-- owner_id, status filter, amount, and time range.
WHERE created_at_ms < :last_created_ms
   OR (created_at_ms = :last_created_ms
       AND id < :last_id)
ORDER BY created_at_ms DESC, id DESC
LIMIT :size_plus_one;
~~~

**Why is `id` needed?** Multiple orders can be created in the same millisecond. If the cursor contains only `createdAt`, remaining rows with the same timestamp can be skipped on the next page. The `id` tie-breaker must be unique and use **the exact same comparison order** in `ORDER BY` and the continuation predicate.

### 10.1. Application Cursor Type Is Not an HTTP Token

~~~typescript
// application/orders/TimelineContracts.ts
import type {
  OrderFilters,
  OrderSummary
} from "./OrderReadContracts";

// Logical position after the cursor token has been verified.
export type OrderCursorPosition = Readonly<{
  createdAtEpochMs: number;
  orderId: string;
}>;

export type TimelineQuery = Readonly<{
  ownerId: string;
  filters: OrderFilters;
  limit: number;
  after?: OrderCursorPosition;
}>;

export type TimelineSlice = Readonly<{
  items: readonly OrderSummary[];
  nextPosition: OrderCursorPosition | null;
}>;

export interface OrderTimelinePort {
  timeline(query: TimelineQuery): Promise<TimelineSlice>;
}
~~~

The port knows only **the logical position keys**, knowing nothing of Base64, HMAC, cookies, or framework requests. In this example, the timeline always uses **`CREATED_AT DESC, ID DESC`**. To support cursors over `TOTAL_VND`, define a position shape containing `totalVnd` and `orderId`, and adjust comparison predicates accordingly.

### 10.2. Mapping Keyset to the Database

An adapter might build the query:

~~~sql
-- Pseudocode: adapter omits unrequested filters.
SELECT id, state, created_at_ms, total_vnd
FROM orders
WHERE owner_id = :trusted_owner
  AND state IN (:allowed_states)
  AND total_vnd >= :min_total
  AND created_at_ms >= :from_ms
  AND created_at_ms < :before_ms
  AND (
    :is_first_page = TRUE
    OR created_at_ms < :last_created_ms
    OR (
      created_at_ms = :last_created_ms
      AND id < :last_id
    )
  )
ORDER BY created_at_ms DESC, id DESC
LIMIT :limit_plus_one;
~~~

The placeholders illustrate semantics and **are not runnable verbatim on every DBMS**. For example, some drivers do not expand arrays for `IN (:allowed_states)`; the adapter must bind individual values or use supported array operators. Proper parentheses are mandatory so `ownerId` and filters always apply across the `OR` branches.

When requesting `limit = 20`, the adapter fetches up to 21 rows:

1. Return **the first 20 rows**.
2. If a 21st row exists, `nextPosition` is taken from **the last of the 20 returned rows**, never from the 21st row.
3. If no 21st row exists, `nextPosition = null`.
4. The next call reapplies **the exact same filters** and keyset predicate.

Why use the 20th row's position? The 21st row has not been returned to the client yet and must be eligible to appear on the next page. Using the 21st row as the cursor would **skip that row**.

### 10.3. Keyset Is Not a Snapshot

Keyset generally reduces the disruption of new records **inserted at the head of the timeline**, because subsequent pages only read keys older than the known position. However, it **does not guarantee** immutable results:

- Deleting a row before the client loads the next page changes the actual remaining rows.
- A **mutable** sort field causes rows to shift, risking duplicates or omissions.
- Changing filters or revoking access permissions changes the result set.
- Pages read across separate transactions do not automatically share a single database snapshot.

For **audit reports, reconciliation, or data exports requiring zero missed records**, design watermarks, snapshots, transaction isolation, or a dedicated synchronization mechanism. Never promise "exactly once over the whole dataset" merely because cursors are used.

### 10.4. Comparing Offset and Cursor

| Criterion | Offset | Cursor/keyset |
| --- | --- | --- |
| Navigation | Arbitrary page by index | Continue from a known position |
| Suitable UX | Small tables, pages 1/2/3, page jumping | "Load more", infinite scroll, batches |
| Deep page cost | Can be high due to skipping many rows | Can stay efficient with a proper index |
| When new rows insert at top | Prone to duplicates/skips across pages | Less affected with a stable sort key |
| Needs deterministic ordering | Yes | Yes, especially critical for cursors |
| Showing total page count | Easy to express if `COUNT` exists | Not provided automatically |
| Concurrent data updates | Still occurs | Still occurs; does not create a snapshot |
| Implementation detail | `LIMIT`/`OFFSET` or equivalent | Seek predicate on sort keys |

Neither option is universally right. **UX and consistency contracts** must be decided before choosing the technique.

## 11. Cursor Tokens Must Be Protected at the Communication Boundary

HTTP clients typically receive:

~~~json
{
  "items": [
    { "id": "O-121", "state": "PAID" }
  ],
  "nextCursor": "opaque-signed-token"
}
~~~

The client should only **store and send back** the token, without interpreting it. If the token is merely Base64-encoded JSON, clients can decode and tamper with its contents. **Base64 is neither a signature nor security encryption.**

### Useful Fields in a Protected Payload

| Property | Role |
| --- | --- |
| `version` | Distinguishes cursor format versions |
| `position` | `createdAtEpochMs + orderId` |
| `sortId` | Detects cursor reused with a different sort order |
| `filterFingerprint` | Binds the position to the initial filters |
| `subject/tenant binding` | Prevents using another user's token |
| `expiresAt` | Limits token lifetime when needed |
| `MAC/signature` | Detects token tampering, e.g., HMAC |

A properly scoped workflow:

1. **Inbound adapter** reads the cursor string, enforcing length and format limits.
2. **Adapter cursor codec** verifies signature, version, expiry, subject, filter fingerprint, and `sortId`.
3. Once valid, the adapter turns the token into **`OrderCursorPosition`**, never passing raw HTTP tokens into application.
4. **Use case** attaches `ownerId` from the principal and calls `OrderTimelinePort`.
5. **Repository adapter** executes the keyset query and returns `TimelineSlice`.
6. **Presenter/HTTP adapter** builds the next token from `nextPosition` (if present), with appropriate bindings and signature.

Note that **the codec must not be trusted as an authorization grant**. Even with a signed cursor, the persistence adapter must always apply `owner_id`/`tenant_id` from the scope provided by application. Never read a self-declared `ownerId` from the token payload instead of the authenticated identity.

If filters differ from the first page while the old cursor is resent, the contract should reject with `INVALID_CURSOR` or ask the client to start over. Never silently apply an old position to new filters.

If a token contains sensitive info and can be Base64-decoded by clients, a signature **does not hide the contents**. Avoid placing sensitive data in tokens or use properly designed and tested encryption when necessary. Never roll custom signing or encryption algorithms inside presenters.

## 12. Multi-Field Sorting, NULLs, Collation, and N+1

### 12.1. When Multi-Field Sorting Is Needed

An admin table might need sorting by:

~~~text
state ASC, createdAt DESC, id DESC
~~~

The contract can be extended:

~~~typescript
type SortTerm = Readonly<{
  field: "STATE" | "CREATED_AT" | "TOTAL_VND";
  direction: "ASC" | "DESC";
}>;
type MultiSort = Readonly<{
  terms: readonly SortTerm[];
}>;
~~~

Cap the **maximum number of sort fields**, forbid repeating a field with conflicting directions, and append the unique `id` key. Multi-field cursors require a **lexicographic predicate** matching every `ASC`/`DESC` direction and `NULL` convention; you cannot simply tack on a smaller-`id` check and assume it works.

### 12.2. `NULL` Must Have Defined Ordering

If a sortable field can be `NULL`, agree on `NULLS FIRST`/`LAST` and corresponding cursor predicates. Never leave optional fields in application without semantics: **`NULL` means absent value**, not automatically `0` or an empty string.

One database's default `NULL` ordering may differ from another's. If you want identical behavior when swapping adapters, the contract must specify which fields can be `NULL` and their placement.

### 12.3. Collation Affects String Sorting

Sorting by customer name or region code depends on case sensitivity, Vietnamese diacritics, locale, and database collation. Application can define a semantic sort such as `CUSTOMER_NAME_ASC`, while the adapter must apply rules compatible with that contract.

Do not sort by **localized status labels** like "Đã thanh toán", because changing translations alters sort order unpredictably. If the business wants a custom status priority order, declare a **named, explicitly verified ordering**.

### 12.4. Sort Keys Can Mutate

`totalVnd`, `state`, or `updatedAt` may change while the client pages through results. If a system requires lossless synchronization, choose an immutable key/watermark or snapshot rather than expecting a cursor over a mutable field to visit every row exactly once.

### 12.5. Avoiding N+1 and Row Duplication on JOIN

Loading 100 `OrderSummary` items and firing 100 extra queries for customer names, images, or totals is **N+1**. Use projections, controlled `JOIN`s, or batch loading.

However, a one-to-many `JOIN` can also **duplicate `Order` rows** before `LIMIT`/`OFFSET`, causing pages to contain fewer orders than expected or repeat the same order. Paginate over **the exact result unit** (one order), e.g., selecting the page's IDs first and batch-fetching secondary details, or designing a dedicated read model.

## 13. When Swapping Adapters, Semantics Must Still Be Protected

`OrderReadPort` can be implemented by PostgreSQL, a read replica, or a search service. In source code, every adapter implements the same interface. Yet **technical substitutability does not automatically imply identical behavior**.

For example:

- The primary database reflects recently committed records; a read replica has lag.
- An asynchronously updated search index might miss a newly created order.
- A search engine has different collation, pagination limits, and scoring rules than a relational database.
- A search provider might support cursors only for certain sort orders.

Explicitly document in the repository contract:

1. Must results reflect immediately written records, or is eventual consistency acceptable?
2. Is sorting guaranteed deterministic when values tie?
3. Are all published filters supported?
4. Are total counts calculated; if so, exact or approximate?
5. How are tenant/user access predicates enforced?

If full-text relevance-ranked search differs substantially from exact order lookup, **defining a separate `SearchOrdersPort`** can be better than cramming everything into a `GenericRepository` with arbitrary predicates and sorts.

## 14. Testing: Verifying from Contracts Down to Real Adapters

### 14.1. Unit Testing the Use Case with a Spy Port

~~~typescript
// application/orders/ListMyOrders.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { ListMyOrders } from "./ListMyOrders";
import type {
  OrderReadPort, OrderSearchQuery,
  OrderSummary, PageSlice
} from "./OrderReadContracts";

class SpyReadPort implements OrderReadPort {
  readonly queries: OrderSearchQuery[] = [];

  async search(query: OrderSearchQuery):
      Promise<PageSlice<OrderSummary>> {
    this.queries.push(query);
    return {
      items: [],
      pageIndex: query.page.index,
      pageSize: query.page.size,
      hasNext: false
    };
  }
}

test("scopes by trusted actor and preserves filters", async () => {
  const spy = new SpyReadPort();
  await new ListMyOrders(spy).execute({
    actorId: "C-42",
    states: ["PAID", "CANCELLED"],
    minTotalVnd: 100_000n,
    pageIndex: 2,
    pageSize: 20,
    sort: { field: "CREATED_AT", direction: "DESC" }
  });

  assert.equal(spy.queries.length, 1);
  assert.equal(spy.queries[0].ownerId, "C-42");
  assert.deepEqual(
    spy.queries[0].filters.states,
    ["PAID", "CANCELLED"]
  );
  assert.equal(
    spy.queries[0].filters.minTotalVnd,
    100_000n
  );
  assert.deepEqual(spy.queries[0].page, {
    index: 2, size: 20
  });
});
~~~

This test proves the use case orchestrates and sets scope, **not that the SQL adapter actually filters `owner_id`**. Separate integration tests are needed.

### 14.2. Unit Tests Verifying Query Invariants

~~~typescript
// application/orders/MakeOrderQuery.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  makeOrderQuery,
  InvalidOrderSearch
} from "./MakeOrderQuery";

const base = {
  ownerId: "C-42",
  pageIndex: 0,
  pageSize: 20,
  sort: {
    field: "CREATED_AT" as const,
    direction: "DESC" as const
  }
};

test("page size exceeding limit is rejected", () => {
  assert.throws(
    () => makeOrderQuery({
      ...base, pageSize: 10_000
    }),
    InvalidOrderSearch
  );
});

test("empty time interval is rejected", () => {
  assert.throws(
    () => makeOrderQuery({
      ...base, createdFromMs: 2000, createdBeforeMs: 2000
    }),
    InvalidOrderSearch
  );
});

test("bigint money preserves exact value", () => {
  const query = makeOrderQuery({
    ...base, minTotalVnd: 2_500_000n
  });
  assert.equal(query.filters.minTotalVnd, 2_500_000n);
});
~~~

### 14.3. Integration Tests for SQL and Keyset

Using a test database, prepare rows with **duplicate `createdAt` and `total`**, multiple owners, and boundary values:

| Case | Data / condition | Outcome to verify |
| --- | --- | --- |
| I-01 | Orders from A and B with same status | Sees only actor A's orders |
| I-02 | Filter `PAID` and `minTotalVnd` | Exact intersection of filters |
| I-03 | An order at exact `createdFromMs` | Included |
| I-04 | An order at exact `createdBeforeMs` | Excluded |
| I-05 | Multiple orders with identical `createdAt` | Deterministic order via `id` tie-breaker |
| I-06 | `size` 2, with 3 matching orders | Returns 2, `hasNext=true`; next page returns the remaining one |
| I-07 | No matching data | `items` empty, `hasNext=false` |
| I-08 | Large VND total within storage limits | Zero digit loss converting `BIGINT` |
| I-09 | Driver returns unknown status/`null` | Adapter raises data error, never returns a fake projection |
| I-10 | Invalid sort request | Rejected, never reaches any SQL expression |
| I-11 | Cursor across duplicate timestamps | No rows skipped across boundary |
| I-12 | Cursor belonging to actor A used by B | Rejected or unable to cross B's scope |
| I-13 | New data inserted between two offset pages | Document actual consistency behavior, do not expect a snapshot |

Integration tests should use transaction/isolation mechanics and data types **matching production**, because many bugs with `BIGINT`, `NULL`, `ORDER BY`, collation, indexes, or query plans never show up in fake repositories.

### 14.4. Testing HTTP Controller and Presenter

The controller must verify:

1. Missing principal: never calls use case, returns 401.
2. Negative `page`, `size` = 0, oversized `size`, non-integer `page`: rejected properly.
3. `sort` containing unknown column names or SQL expressions: blocked.
4. Repeated/array query parameters or overly long strings: no type confusion.
5. Client-supplied `ownerId` cannot override the authenticated actor.
6. Created-date in chosen timezone converts to an instant range per contract.

The presenter must verify:

1. Converts `totalVnd` `bigint` to decimal string and `VND` currency code.
2. Preserves accurate `pageIndex`/`pageSize`/`hasNext`.
3. Never serializes raw ORM rows or private owner data.
4. Only emits `nextCursor` when `nextPosition` exists, properly signed/scoped.

### 14.5. Architecture Tests for the Dependency Rule

~~~text
domain/*       MUST NOT import application, HTTP, ORM, SQL adapter
application/*  MUST NOT import Spring Pageable/Page, JPA Criteria,
               Prisma, TypeORM, SQL driver, adapters/*
adapters/db/*  MAY import application/domain and database framework
adapters/http/* MAY import application and HTTP framework
bootstrap/*    MAY import concrete implementations
~~~

In Java you can use ArchUnit; in TypeScript use `dependency-cruiser` or ESLint import rules. Placing an interface in the `application` package is insufficient if its signature **still returns a framework `Page`/`JpaEntity` type**.

## 15. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Repository port accepts ORM `Pageable`/`Specification` | Application coupled to framework | Pure `PageSpec`/`Filter`/`Sort` types |
| Returning JPA/Prisma entity to screen | Leaks schema, lazy loading, and sensitive fields | Read projection with explicit fields |
| Concatenating raw `ORDER BY` from query string | SQL injection and uncontrolled queries | Allowlist columns/sort directions |
| Unbounded `pageSize` | DoS, excessive RAM/CPU/bandwidth | Enforce size and depth bounds |
| `ORDER BY createdAt` alone | Ties have non-deterministic order | Unique `id` tie-breaker |
| Deep `OFFSET` without measuring cost | Unpredictably slow queries | Cap depth, evaluate keyset |
| Running `COUNT(*)` on every page | Wastes resources, count can skew | `PageSlice` + `hasNext`, conditional count |
| Unsigned Base64-only cursor | Client can tamper with position/scope | Tested HMAC/codec |
| Applying cursor with different filters | Skips/duplicates rows | Filter/sort fingerprint |
| Read scope based on client-supplied `ownerId` | Leaks other users'/tenants' data | Scope from principal, enforced in SQL |
| Using floats for money | Precision loss, faulty filters | Exact `bigint`/decimal |
| Using mutable sort key for snapshot sync | Duplicate/missing rows across pages | Immutable key, watermark/snapshot |
| Turning DB errors into "no data found" | Hides infrastructure failures | Classify errors separately |
| One-to-many `JOIN` followed directly by `LIMIT` | Duplicates rows, wrong page unit | Paginate IDs / read projection |
| `GenericRepository` accepting raw predicates everywhere | Lacks semantics and bounds | Specialized ports per use case |

## 16. Checklist When Designing a New Query

1. **Describe the search need** in business terms: who views, what is filtered, what is sorted, does UX want "page 2" or "load more"?
2. **Define mandatory scope:** owner, organization, tenant, or other permissions taken from a trusted source.
3. **Design a minimal read model:** include only needed fields; distinguish projections from aggregates.
4. **Define pure `Filter`, `Sort`, `PageSpec`/`CursorPosition`:** enums/VOs, `NULL` conventions, time intervals, money, and limits.
5. **Choose pagination strategy:** offset for arbitrary page jumping, cursor for positional continuation; note consistency characteristics.
6. **Ensure deterministic ordering:** add a unique tie-breaker, align collation and sort directions.
7. **Define port result:** `hasNext`, cursor, or count per real need; never inherit framework types.
8. **Write SQL/ORM adapter:** parameter binding, sort allowlist, exact data mapping, `NULL`/error handling, and indexes.
9. **Design HTTP adapter:** guarded parsing, request/cursor limits, identity protection, and error codes.
10. **Test the contract:** query/use case unit tests, adapter integration tests, security, concurrency, and dependency rule tests.
11. **Measure real performance:** query plans, rows scanned, p95/p99 latency, memory, query count; tune indexes/policies using measurements.

A small system may only need one read port and one mapper. Not every query needs a custom query-specification framework. The goal is **reasonable boundaries of change**, not maximizing abstraction count.

## 17. Applied Exercise: E-Wallet Transaction History

A wallet app needs `GET /me/transactions` with these features:

- Filter `CREDIT` or `DEBIT` transactions.
- Filter by user-selected calendar date range in their timezone.
- Filter minimum VND amount.
- Sort newest booked timestamp first.
- Use cursors to paginate because data is large and continuously growing.

Business assumptions: users may only view wallets they own or have read permission for; booked transaction IDs are immutable; amounts must be exact; clients may resend old cursors or intentionally tamper with tokens.

**Practice requirements:**

1. Design `TransactionFilters`, `TransactionCursorPosition`, `TransactionSummary`, `CursorSlice`, and `TransactionReadPort` completely independent of frameworks.
2. Distinguish user-selected **calendar dates** from **UTC instants** used to filter `bookedAt`; specify the timezone conversion boundary.
3. Design an input boundary ensuring wallet/tenant scope is authenticated and applied to the query; never trust self-declared `walletId`.
4. Write the keyset predicate for `booked_at_ms DESC, transaction_id DESC`, including equal timestamps.
5. Design a cursor token with version, position, `sortId`, filter fingerprint, subject binding, expiry, and signature.
6. List at least eight tests: equal timestamps, multiple wallets, exact amount, time intervals, tampered token, changed filter, newly inserted rows, and stored data corruption.
7. Explain why audit reconciliation reports requiring immutable data must use snapshots/watermarks or a suitable ledger mechanism, not cursors alone.

### Reference Solution Approach

Application uses `TransactionFilters` with transaction type, exact amount, and instant interval **`[from, before)`**. The inbound adapter validates an IANA timezone and converts calendar dates per product rules into instant intervals; the use case enforces wallet read permissions and attaches trusted scope to `TransactionReadPort`. The persistence adapter executes a keyset query with the predicate **`booked_at_ms` less than cursor, or equal timestamp and `transaction_id` less than cursor ID**, combined with all filters and owner scope.

The HTTP adapter verifies cursor signature and fingerprint before supplying the pure position to the use case; the presenter constructs the next token and returns amounts in an exact machine-readable form. If a fixed list of transactions is needed for auditing, use a snapshot or watermark capability appropriate to the ledger semantics.

## Takeaways

**Queries, pagination, and sorting are application needs; SQL, ORM `Pageable`, and cursor tokens are implementation details.** Design `Filter`, `Sort`, `PageSpec`, `CursorPosition`, and `PageSlice` with framework-independent data types; bind access scopes from trusted identities, guarantee deterministic ordering, and cap costs. Persistence adapters map them into safe queries; HTTP adapters validate inputs/tokens; presenters format outputs. By keeping source-code dependencies aligned with the **Dependency Rule**, the system can swap databases, ORMs, frameworks, and delivery channels without rewriting read policies.

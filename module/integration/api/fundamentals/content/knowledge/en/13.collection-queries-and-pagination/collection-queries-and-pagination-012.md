# Limiting Query Complexity to Protect System Resources

A list-query API can feel effortless at launch: clients pass filters, sorts, field projections, and pagination, and the server returns matching resources. Yet as data volume, consumer count, and query flexibility grow, **a syntactically valid request is not necessarily cost-safe**. On the exact same `GET /v1/orders` endpoint, filtering by order ID may take a few milliseconds, while combining dozens of `OR` branches, sorting on an unindexed field, `expand`ing multiple relationships, and paging millions of rows can saturate CPU, RAM, database connections, and starve unrelated traffic.

Therefore, **query complexity limits are part of the API contract**, not merely internal server tuning. Clients need to know supported query capabilities and published bounds; the server must **reject over-budget requests early**, **enforce hard resource limits** during execution, and return actionable errors so clients can simplify queries without guessing.

This lesson belongs to the chapter **Designing Queries, Collections, and Pagination** of the `INTEGRATION_API_FUNDAMENTALS` module. It approaches APIs as communication contracts between systems, connecting HTTP semantics, representations, and schemas with reliability, security, performance, compatibility, and real-world integration needs.

Throughout this lesson, numbers like `limit <= 100`, max 12 filter nodes, 2-second execution timeout, or a 1,000-point budget are **illustrative policies**, **not HTTP mandates or universal optimal thresholds**. Real production thresholds must be measured, tested, and tuned to your data, SLOs, and infrastructure capacity.

## 1. Why Protect the System Against Overly Complex Queries?

Consider three requests to the same orders collection:

```http
GET /v1/orders?status=confirmed&limit=25 HTTP/1.1
Accept: application/json
```

```http
GET /v1/orders?sort=-totalAmount&limit=100 HTTP/1.1
Accept: application/json
```

```http
GET /v1/orders?filter=(...many-OR-conditions...)&expand=items,payments,shipments&limit=100 HTTP/1.1
Accept: application/json
```

The first can use an index on `tenantId`, `status`, and sort keys. The second may sort huge row sets if no matching index exists. The third can trigger multi-way joins or secondary queries causing massive data **fan-out**.

Even when an API supports `sort`, `filter`, and `expand`, not **every combination** of them should be permitted.

### Common Consequences

- **Database saturation:** large table scans, memory-heavy sorts, aggregations, and joins inflating intermediate results.
- **N+1 queries:** fetching 100 orders and calling payment and shipment services individually for each.
- **Connection exhaustion:** slow requests pinning DB connections, transactions, or worker threads.
- **Cascading timeouts:** gateways abort before the database stops working; client retries pile on more load.
- **Noisy neighbor:** one tenant or consumer issuing heavy queries slows down every other tenant.
- **Unexpected costs:** surging bandwidth, cache misses, memory, I/O, and downstream service bills.
- **Security risks:** queries abused for denial of service (DoS), probing sensitive fields, or escaping tenant scope if mishandled.

**`GET` being safe under HTTP semantics does not mean a query is cheap or lightweight.** A valid read-only GET can still consume massive CPU and I/O.

## 2. Which Dimensions Define "Complexity"?

Never measure complexity by **URL length** alone. A short query like `sort=-largeTextField` can be very expensive; a longer query listing several indexed IDs can be cheap. Evaluate across these dimensions:

| Dimension | Example | Impacted Resources |
|---|---|---|
| **Output size** | `limit=100000` or wide field payloads | Bandwidth, RAM, serialization |
| **Filter logic depth** | Deeply nested `(A OR (B AND (C OR D)))` | Parser, planner, CPU |
| **Filter node/branch count** | Hundreds of `OR` branches, thousands of `IN` elements | Query planning, indexes, CPU |
| **Operator cost** | `contains`, regex, fuzzy match, leading wildcards | Scans, CPU, ReDoS |
| **Sorting** | Computed expressions or unindexed columns | CPU, RAM, disk spill |
| **Join / expand** | `expand=items,payments,shipments` | DB joins, fan-out, downstream RPCs |
| **Aggregation** | Count distinct, high-dimensional group-by | RAM, scans, CPU |
| **Pagination depth** | `offset=500000` | I/O, reading/skipping vast rows |
| **Rate and concurrency** | 100 heavy queries concurrently | Queues, connection pools, total load |
| **Per-tenant data volume** | Tenant holding 10 million orders | Skewed cost across partitions |
| **Selectivity** | `status=confirmed` matches 99% of data | Rows needing inspection |
| **Freshness and consistency** | Exact total count on a snapshot | Locks, compute, duration |

Rather than a single `tooComplex` flag, designs usually pair **hard structural limits** with a **relative cost budget**. Hard limits reject cheaply before touching the database; cost estimation catches heavy combinations even when every single parameter stays within its individual limit.

## 3. Illustrative Query Contract for an Orders Collection

Suppose an API exposes:

```http
GET /v1/orders?status=confirmed&createdFrom=2026-01-01T00%3A00%3A00Z&sort=-createdAt,id&limit=25 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
```

To focus on design, assume:

- Every request queries **only orders within the caller's current tenant and permission scope**.
- `status` and `createdFrom` follow documented query syntax.
- `sort=-createdAt,id` means `createdAt DESC, id ASC` per API convention.
- `limit` defaults to 25 and maxes at 100.
- Clients use `cursor` for next pages without parsing cursor internals.
- Certain queries disallow `expand` or `aggregate`; where supported, each has explicit bounds.

### Illustrative Policy Table

| Component | Example Policy | Rationale |
|---|---|---|
| `limit` | Default 25, max 100 | Bounds response payload size |
| `filter` | Max 12 nodes, max depth 3 | Bounds parser and planner work |
| `OR` | Max 4 branches per group | Curbs hard-to-optimize combinations |
| `IN` | Max 50 values on supported fields | Bounds plan size |
| `sort` | Max 2 business keys + ID tie-breaker | Limits sort cost and ensures total order |
| `expand` | Max 2 relationships; no arbitrary nesting | Bounds fan-out |
| `fields` | Allowlisted names only, max count enforced | Prevents unexpected projections |
| `offset` | Disallowed or capped at 1,000 for legacy APIs | Prevents deep-offset scans |
| `cursor` | Opaque, bound to filter/sort/tenant | Protects pagination correctness |
| `regex` | Unsupported on this endpoint | Prevents ReDoS and uncontrolled scans |
| Estimated cost | Max 1,000 points per internal model | Blocks costly combinations |
| Query runtime | Illustrative 2-second deadline | Protects SLOs and shared resources |
| Per-tenant concurrency | E.g., 5 heavy queries | Mitigates noisy neighbors |

These figures are strictly **an example configuration**. Never copy them into production without evaluating row counts, infrastructure, peak traffic, selectivity, caching, permissions, and SLO budgets.

### Structured Response Example

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id":"ord_2048","status":"confirmed","createdAt":"2026-10-15T09:30:00Z"},
    {"id":"ord_2041","status":"confirmed","createdAt":"2026-10-15T08:40:00Z"}
  ],
  "page": {
    "limit": 25,
    "nextCursor": "opaque-page-token"
  }
}
```

`page.limit` shows the applied limit; actual item counts can be smaller. `nextCursor` is illustrative; servers may return `null` or omit the field on the final page, provided **the contract is consistent**.

## 4. First Layer of Defense: Bounded Query Syntax and Allowlists

Letting clients submit arbitrary SQL-like strings concatenated straight into queries threatens both **cost** and **injection**. Use a **small, controlled, well-documented query language**.

For example, the API supports only:

```text
status        : eq, in
createdAt     : gte, lte
customerId    : eq
totalAmount   : gte, lte
sort          : createdAt, id, totalAmount (per policy)
limit         : integer within published bounds
cursor        : opaque string
```

For consumers, the allowed field/operator list is **part of the contract**. For providers, it is the boundary for safely mapping queries to database statements.

### Never Accept "Any Column Name"

**Avoid:**

```typescript
// WRONG EXAMPLE: never splice client-supplied column names straight into SQL.
const sql = "SELECT * FROM orders ORDER BY " + request.query.sort;
```

Using prepared statements for **values** does not solve **SQL identifiers** like column names or sort directions. The server must maintain an **allowlist + mapping to known columns/expressions**, e.g.:

```typescript
const sortColumns = {
  createdAt: "orders.created_at",
  totalAmount: "orders.total_amount",
  id: "orders.id"
} as const;

function sqlSortColumn(field: string): string {
  if (!Object.prototype.hasOwnProperty.call(sortColumns, field)) {
    throw new QueryValidationError("UNSUPPORTED_SORT_FIELD");
  }
  return sortColumns[field as keyof typeof sortColumns];
}
```

This is pseudocode; real SQL builders must still bind **filter values**, restrict sort directions strictly to `ASC`/`DESC`, and apply trusted tenant scoping.

### Fail Early When Requests Exceed the Contract

Example:

```http
GET /v1/orders?sort=rawDatabaseExpression&limit=25 HTTP/1.1
```

Reject rather than "trying to run" client expressions. `400 Bad Request` fits invalid parameters per contract. Return stable machine codes like `UNSUPPORTED_SORT_FIELD` so clients do not parse localized messages.

## 5. Filter Limits: Nodes, Depth, `OR`, `IN`, and Expensive Operators

Filters are a frequent source of unpredictable cost. Capping "at most 10 conditions" by counting `=` signs fails when syntax allows nested groups, wide `OR`s, or huge lists.

### 5.1. Expression Tree (AST) for Analysis

An expression like:

```text
(status = confirmed OR status = shipped)
AND createdAt >= 2026-01-01T00:00:00Z
AND (totalAmount >= 100000)
```

parses into a tree:

```mermaid
flowchart TB
    A["AND"] --> B["OR"]
    A --> C["createdAt >= date"]
    A --> D["totalAmount >= 100000"]
    B --> E["status = confirmed"]
    B --> F["status = shipped"]
```

Once parsed into an AST, the server accurately measures:

- **Total node count:** operators and predicates.
- **Depth:** nesting levels.
- **`OR` branch count:** logical fan-out.
- **`IN` element count:** list size.
- **Operator types:** indexed comparisons, prefix matching, fuzzy, full-text...
- **Distinct fields** and combinations, where policy restricts them.

Never check limits only before decoding/parsing assuming string length protects you. Short expressions using costly operators can still be dangerous.

### 5.2. `OR` and `IN` Cause Unpredictable Query Plans

Example:

```http
GET /v1/orders?status=in:(draft,confirmed,shipped)&limit=25 HTTP/1.1
```

uses a hypothetical query contract mapping to a small list predicate. Yet:

```text
customerId IN (10000 values)
OR notes CONTAINS "..."
OR totalAmount >= 0
```

can match huge sets or prevent efficient index plans.

Capping `IN` elements and `OR` groups eliminates extremes, yet **never replaces measuring real query costs**. Even a small `OR` over unindexed, low-selectivity columns can force a large scan.

### 5.3. Regex, `contains`, and Wildcards

Search operators vary drastically in cost:

| Hypothetical Operator | Example | Risk |
|---|---|---|
| `eq` on indexed ID | `customerId = cus_17` | Usually low with proper data/indexes |
| `gte`/`lte` on indexed timestamp | `createdAt` range | Depends on range span and sort |
| `prefix` on string | `name STARTS_WITH "Lan"` | Optimizable depending on collation/index |
| `contains` | `note CONTAINS "sale"` | May require full scan without a search index |
| `regex` | Client-supplied regex | Risks regex backtracking, scans, ReDoS |
| `fuzzy` | Approximate text match | Requires search engine or costly algorithms |
| `geoWithin` | Large polygon lookup | Cost depends on geometry and spatial indexes |

If the product does not genuinely need general regexes, **disallow them**. If needed, use an appropriate engine and bound pattern length, complexity, execution time, and search scope; even a "valid" regex can stall on long inputs.

## 6. Sorting: Key Count, Indexes, Nulls, and Total Order

Sorting is not merely presentation. Across millions of rows, sorting on the wrong column forces huge scans or disk spills.

### Bounding Sort Keys

An example contract permits:

```http
GET /v1/orders?sort=-createdAt,id&limit=25 HTTP/1.1
```

Here:

- `createdAt DESC` defines primary order.
- `id ASC` acts as a **unique tie-breaker** establishing total order.
- If the client omits `id`, the server **appends a fixed tie-breaker** per contract.
- Only fields vetted for cost/indexing and meaningful to consumers are sortable.

Never silently accept `sort=-notesText,-customerName,-paymentHistory.totalAmount` without measuring cost.

### Order Stability and Depth Limits

`ORDER BY created_at DESC` alone leaves tied timestamps unordered. Cursors duplicate or omit items without a unique secondary key. Appending `id` guarantees **deterministic order within a snapshot**, though not immutable membership across mutating pages.

### Nulls, Collation, and Timezones Belong to the Contract

For name sorts, specify case and diacritic collation rules. For amounts, specify units and currency conversion rules. For nullable fields, define nulls first/last or disallow sorting on nullable fields. Never let a database swap alter public sort order without compatibility review.

## 7. Pagination: Capping Page Size Alone Is Not Enough

An API enforcing `limit <= 100` can still be overwhelmed by:

```http
GET /v1/orders?limit=100&offset=9000000 HTTP/1.1
```

Despite returning only 100 rows, typical `OFFSET` execution must **walk or skip vast preceding rows**. Cost grows with offset depth, query shape, and indexing.

### 7.1. Offset Pagination

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

Pros: intuitive, supports page-number jumping on small datasets, simple. Cons: deep offsets consume heavy resources, and inserts/deletes between pages cause duplicates or omissions.

Policy options:

- Restrict offset to small ranges, e.g., `0..1000`.
- Require cursors for deep traversal.
- Disallow offset entirely on massive collections.
- Offload **full-dataset exports** to asynchronous jobs.

### 7.2. Cursor/Keyset Pagination

Request:

```http
GET /v1/orders?status=confirmed&sort=-createdAt,-id&limit=25 HTTP/1.1
```

Server response:

```json
{
  "items": [
    {"id":"ord_2050","createdAt":"2026-10-20T12:00:00Z"},
    {"id":"ord_2049","createdAt":"2026-10-20T11:00:00Z"}
  ],
  "page": {
    "nextCursor": "opaque-signed-or-encrypted-token",
    "hasMore": true
  }
}
```

Next page:

```http
GET /v1/orders?status=confirmed&sort=-createdAt,-id&limit=25&cursor=opaque-signed-or-encrypted-token HTTP/1.1
```

When both keys sort descending, keyset SQL uses:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'confirmed'
  AND (
    created_at < :last_created_at
    OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
```

This **example assumes both keys sort descending**. For mixed directions, adapt the predicate accordingly—never reuse this formula blindly for `createdAt DESC, id ASC`.

Cursors should:

- Be **opaque** to clients; never assume readable embedded IDs.
- Bind to filters, sort, tenant, and permissions where needed.
- Have bounded lifetimes and format versions; reject tampered, expired, or query-mismatched tokens.
- Avoid leaking plaintext secrets; sign or encrypt per threat model.
- Enforce page-size caps.
- Define behavior when data mutates between reads.

**Cursors do not equal snapshots.** Keyset avoids deep-offset costs, yet deletes, inserts, sort-key edits, or permission changes still alter multi-page results. Point-in-time reports need snapshot/version tokens or export jobs.

## 8. `expand` and Nested Data: Fan-Out Can Explode

Query:

```http
GET /v1/orders?limit=100&expand=items,payments,shipments HTTP/1.1
```

looks harmless for a few orders, yet suppose each order has:

- 5 line items.
- 3 payments.
- 4 shipments.

If an ORM/SQL query JOINs **all three 1:N relationships simultaneously**, intermediate rows can reach `5 × 3 × 4 = 60` rows for **one order**, or `6,000` rows for 100 orders before deduplicating into 100 JSON objects. That illustrates **cardinality multiplication**, not a fixed formula for every query plan.

With N+1 loading instead, the API runs:

```text
1 query   for 100 orders
100 queries for items
100 queries for payments
100 queries for shipments
--------------------------------
301 internal queries
```

Both extremes are expensive. Measure and bound **expected fan-out**, not just the count of `expand` names.

### Published Bounds

An illustrative policy:

- Allow `expand=items` and `expand=payments`, yet forbid unbounded nested `shipments.events`.
- Max two expanded relations; max nesting depth 1.
- Bound embedded child collections or require separate child pagination.
- Disallow expanding fields calling expensive downstream services unless budgeted.
- Tighten limits on heavy expands, e.g., `expand=items` requires `limit <= 25`.

**Never stuff an entire object graph into one response** just to save round trips if every call becomes slow and unscalable.

### Implementation Patterns

- Batch-load by ID lists instead of N+1 loops.
- Query each relation separately and assemble safely with item caps.
- Use field selection or child endpoints like `GET /orders/{id}/shipments?limit=...`.
- Build read models / materialized views for frequent heavy patterns.
- Move large aggregate reports to async jobs.

Every approach must enforce **per-relationship authorization**: permission to view an order never automatically grants permission to view all payment details.

## 9. Field Selection Is Not Always Cheaper

An API may support:

```http
GET /v1/orders?fields=id,status,createdAt&limit=100 HTTP/1.1
```

Projections shrink payloads yet have hidden traps:

- Derived field `totalRefunded` may require calling a payment service or aggregating rows.
- `riskScore` may trigger expensive ML inference.
- Nested `customer.address.history` may traverse multiple joins.
- Fewer output bytes do not guarantee less DB work.

Hence **`fields` also needs allowlists and cost weights**. If clients request heavy derived fields, route to a specialized endpoint, tighten page limits, or use async jobs.

### Example Field "Weight" Model

| Field | Illustrative Cost | Rationale |
|---|---:|---|
| `id` | 1 | Existing primary column |
| `status` | 1 | Simple scalar attribute |
| `createdAt` | 1 | Simple scalar attribute |
| `totalAmount` | 2 | Likely stored column |
| `itemCount` | 5 | Needs aggregation unless materialized |
| `paymentSummary` | 15 | Requires related query or service call |

**Points are strictly relative heuristics**, not exact CPU cost or latency promises. Changing storage layouts may warrant re-weighting without altering field semantics.

## 10. Aggregates, Counts, Group-By, and Exports: Separate Interactive Queries from Heavy Work

A collection endpoint might offer:

```http
GET /v1/orders?status=confirmed&includeTotalCount=true&limit=25 HTTP/1.1
```

Yet exact `totalCount` can scan/count massive sets under complex filters even when returning only 25 items. Always returning `totalCount` imposes silent overhead on every call.

### Contract Options

1. **Omit `totalCount` by default:** clients rely on `hasMore`/`nextCursor`.
2. **Compute count only when requested and allowed:** subject to tighter query bounds and higher cost weight.
3. **Return estimated counts:** explicitly labeled as approximations, never used for accounting.
4. **Serve counts from snapshots/indexes/materialized views:** accepting published freshness lag.
5. **Use jobs for large exact reports:** with status tracking, quotas, and permissions.

Example:

```json
{
  "items": [{"id":"ord_2048"}],
  "page": {
    "nextCursor": "opaque-token",
    "hasMore": true
  },
  "count": {
    "value": 12500,
    "accuracy": "estimated",
    "asOf": "2026-11-27T00:00:00Z"
  }
}
```

This schema is illustrative; `accuracy` and `asOf` are API-defined fields. Never present `estimated` figures as exact audit numbers.

### Group-By and High-Cardinality Aggregation

`GROUP BY tenantId, customerId, skuId, day` can produce millions of groups. If group-by is supported, bound:

- Allowed group-by fields.
- Number of dimensions and expected group cardinality.
- Time range span.
- Number of complex aggregate functions.
- Input data size.
- Permissions on grouped fields.

Heavy analytics fit **data warehouses/analytics services or async exports** far better than low-p95 interactive GET endpoints.

## 11. Do Not Count Parameters Alone: Use a Cost Budget

Two requests both have three parameters:

```http
GET /v1/orders?customerId=cus_17&sort=-createdAt&limit=25 HTTP/1.1
```

```http
GET /v1/orders?filter=notes_contains_risky_pattern&expand=payments&limit=25 HTTP/1.1
```

They do not cost the same merely because both contain two `&` characters. A **query budget** scores requests using AST shape, page size, operators, sort, expand, and aggregates.

### Illustrative Scoring Model

Suppose:

```text
estimatedCost =
    baseCost
  + filterNodeCost
  + expensiveOperatorCost
  + sortCost
  + expandFanoutCost
  + outputCost
  + aggregateCost
```

Example hypothetical internal weights:

| Component | Illustrative Score |
|---|---|
| Base | 10 |
| Each ordinary predicate | +5 |
| Unindexed `contains` | +100 or disallowed |
| Sort lacking supported index | +150 or disallowed |
| Expand `items` | +2 × pageSize |
| Expand `payments` | +5 × pageSize |
| Output | +pageSize |
| Request `exactCount` | +200 or require job |
| Budget ceiling | 1,000 |

`limit=100, expand=payments` already scores at least `10 + 500 + 100 = 610` before filters or sort. Adding `exactCount` plus several filters exceeds the ceiling.

**This is not a standardized algorithm.** Tune weights empirically (via query plans, p95/p99 latency, and DB load), noting estimates can miss due to data skew. Combine **hard limits, runtime budgets, and concurrency controls**.

### Hard Limits and Soft Budgets Serve Distinct Roles

| Control | Detects | Effect |
|---|---|---|
| Hard limit | `limit > 100`, AST depth > 3, disallowed regex | Cheap, instant rejection |
| Cost estimate | Expensive sort + expand + count combos | Rejects before executing query |
| Deadline / timeout | Query running too long in practice | Safety net when estimates miss |
| Memory / output cap | Huge response or hash/sort buffer | Prevents OOM crashes |
| Rate / concurrency quota | Flood of concurrent heavy requests | Prevents noisy-neighbor starvation |
| DB / resource governance | Excessive scans, CPU, or I/O | Protects storage tier |
| Circuit breaker / backpressure | Slow or failing downstream | Prevents cascading failure |

**No single defense suffices.** Even a low-scored query can time out if data skew or index plans shift.

## 12. Designing the AST Parser and Budget Checker

Recommended pipeline:

1. **Parse query under a strict grammar**; reject unknown syntax.
2. **Authenticate identity/permissions** and apply server-enforced tenant filters.
3. **Normalize parameters** per contract (defaults, allowed aliases).
4. **Enforce hard limits:** page size, AST nodes/depth, `OR`, `IN`, expand, sort.
5. **Estimate cost** over the parsed AST and server config.
6. **Build parameterized SQL/queries** with DB-level limits.
7. **Execute under a deadline**, emit metrics, and cap output.
8. **Return structured errors** on breach suggesting how to lighten the query.

### TypeScript Pseudocode

```typescript
type FilterNode =
  | { kind: "and" | "or"; children: FilterNode[] }
  | {
      kind: "predicate";
      field: string;
      operator: "eq" | "in" | "gte" | "lte";
      value: unknown;
    };

type QueryRequest = {
  filter?: FilterNode;
  sort: string[];
  expand: string[];
  limit: number;
  cursor?: string;
  exactCount: boolean;
};

const POLICY = {
  defaultLimit: 25,
  maxLimit: 100,
  maxFilterNodes: 12,
  maxFilterDepth: 3,
  maxOrChildren: 4,
  maxInValues: 50,
  maxSortKeys: 3, // Includes normalized tie-breaker.
  maxExpand: 2,
  maxCost: 1000
} as const;

function measureFilter(node: FilterNode | undefined) {
  let nodes = 0;
  let maxDepth = 0;
  let expensiveCost = 0;

  function walk(n: FilterNode, depth: number): void {
    nodes++;
    maxDepth = Math.max(maxDepth, depth);

    if (n.kind === "predicate") {
      assertAllowedFieldOperator(n.field, n.operator);
      if (n.operator === "in") {
        assertInListSize(n.value, POLICY.maxInValues);
      }
      expensiveCost += predicateCost(n.field, n.operator);
      return;
    }

    if (n.kind === "or" && n.children.length > POLICY.maxOrChildren) {
      throw queryError("TOO_MANY_OR_BRANCHES");
    }
    for (const child of n.children) walk(child, depth + 1);
  }

  if (node) walk(node, 1);
  return { nodes, maxDepth, expensiveCost };
}

function validateQuery(q: QueryRequest) {
  if (!Number.isInteger(q.limit) || q.limit < 1 ||
      q.limit > POLICY.maxLimit) {
    throw queryError("PAGE_SIZE_EXCEEDED");
  }

  assertAllowedSort(q.sort);
  assertAllowedExpand(q.expand);

  if (q.sort.length > POLICY.maxSortKeys ||
      q.expand.length > POLICY.maxExpand) {
    throw queryError("QUERY_COMPLEXITY_LIMIT_EXCEEDED");
  }

  const m = measureFilter(q.filter);
  if (m.nodes > POLICY.maxFilterNodes ||
      m.maxDepth > POLICY.maxFilterDepth) {
    throw queryError("QUERY_COMPLEXITY_LIMIT_EXCEEDED");
  }

  const cost =
    10 +
    m.expensiveCost +
    q.limit +
    estimatedExpandCost(q.expand, q.limit) +
    estimatedSortCost(q.sort) +
    (q.exactCount ? 200 : 0);

  if (cost > POLICY.maxCost) {
    throw queryError("QUERY_COMPLEXITY_LIMIT_EXCEEDED");
  }

  return { estimatedCost: cost };
}
```

This is **illustrative pseudocode**, omitting helper definitions, parsers, byte caps, tenant checks, cursor validation, and execution. In production:

- Enforce size/depth limits **during parsing** so deeply nested inputs cannot blow the stack before validation.
- Never trust client-supplied ASTs; validate every node, field, and operator.
- Handle **duplicate query parameter names** per policy so parser discrepancies between gateway and backend cannot bypass rules.
- Never trust client-supplied `estimatedCost`.
- For custom query expressions, compile only into allowlisted ASTs—never execute client SQL or code.
- Remember actual cost varies with tenant size, permissions, and DB statistics.

### Authenticate Before or After Costing?

Basic request size and syntax checks can run pre-auth to stop floods cheaply, though guard against leaks. **Never read tenant data, disclose sensitive field names, or expose query plan details to unauthenticated callers.** Order checks per your security model, always authorizing before returning results or sensitive details.

## 13. Estimation Is Only Layer One: Runtime Timeouts and Resource Budgets

Queries passing AST and cost checks can still run slowly due to:

- Rapid data growth or shifting distributions.
- Missing indexes, stale stats, or plan regressions.
- High overall system contention.
- Deadlocks, lock contention, or pool exhaustion.
- Slow downstream services.
- Outlier tenants far larger than average.

Therefore enforce runtime boundaries.

### End-to-End Deadline Propagation

Suppose an endpoint targets p95 under 1 second (example only). Budget layers cleanly:

```text
Gateway / client deadline:     3.0 s
API request budget:            2.5 s
Database statement timeout:    1.8 s
Serialization / response:      remainder
```

Never set a database timeout far longer than the gateway timeout, or disconnected requests keep burning DB resources invisibly.

Better yet, **propagate deadlines/cancellation** across layers wherever supported:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as API service
    participant D as Database
    C->>G: GET /orders?filter=...
    G->>A: Request + deadline
    A->>A: Parse, authorize, estimate cost
    alt Exceeds policy
      A-->>G: 422 + QUERY_COMPLEXITY_LIMIT_EXCEEDED
      G-->>C: 422 with query guidance
    else Valid
      A->>D: Query with statement timeout
      alt Completes within budget
        D-->>A: Bounded page
        A-->>G: 200 JSON
        G-->>C: 200 JSON
      else Exceeds deadline
        A->>D: Cancel query if supported
        A-->>G: Appropriate timeout/dependency error
        G-->>C: Structured error
      end
    end
```

**Timeouts do not replace cancellation.** If a client disconnects yet the DB query keeps running, capacity still drains. Verify statement/RPC cancellation behavior in your stack and monitor "orphaned" work after disconnects.

### Guarding Against Oversized Responses

Beyond `limit`, consider bounding:

- Serialized response bytes.
- Total expanded nested items.
- Individual blob/long-text field sizes.
- Serialization CPU time.
- Rows scanned/streamed from DB per policy.
- Peak RAM for grouping and sorting.

Once the server begins streaming response chunks, it cannot always cleanly change the HTTP status code on an overflow error. **Estimate sizes early, bound streams, and design safe error boundaries** rather than promising JSON Problem Details after headers and partial bodies already flushed.

## 14. Cost-Weighted Rate Limiting and Concurrency Limits

Capping `limit` bounds **one request**, yet cannot stop thousands of light requests or hundreds of heavy queries arriving concurrently.

A layered architecture includes:

1. **Identity / API key / tenant rate limits:** requests per minute per endpoint tier.
2. **Weighted quotas:** a 500-point query consumes more budget than a 10-point query.
3. **Concurrency limits:** cap simultaneous heavy queries per tenant or service.
4. **Global admission control:** shed load temporarily when CPU or DB pools saturate.
5. **Fairness:** prevent one tenant from starving critical traffic.

### Weighted Token Bucket — Concept

```text
Tenant A budget: 3000 cost units / minute (example)
Request X estimatedCost: 100 -> consumes 100 units
Request Y estimatedCost: 850 -> consumes 850 units
If budget is insufficient, reject/throttle per contract.
```

**Cost points are internal governance units**, not billing figures or exact CPU seconds. Publish what consumers need (limits, rejection signals, retry rules) without exposing every weight if doing so enables gaming.

### `429` Differs from Over-Complexity Errors

- **Query inherently violates policy:** the client must **rewrite the query** (trim fields, limit, expand, `OR`...); a consistent `400` or `422` fits well.
- **Valid query temporarily exceeds caller rate/quota:** `429 Too Many Requests` fits, optionally with `Retry-After`.
- **Server/service temporarily overloaded:** `503 Service Unavailable` fits, with `Retry-After` when recovery timing is known.

Never return `429` for permanently invalid over-complex queries, or clients will keep waiting and retrying the exact broken request.

## 15. Designing Errors That Help Clients Trim Query Cost

A good error gives the **right HTTP status** and a **stable machine code**, without revealing query plans, index layouts, other tenants, or sensitive internals.

Example over-budget request:

```http
GET /v1/orders?limit=100&expand=items,payments&includeTotalCount=true HTTP/1.1
Accept: application/problem+json
```

When cost exceeds policy, the server returns:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req_c42

{
  "type": "https://api.example.test/problems/query-too-complex",
  "title": "Query exceeds the allowed complexity",
  "status": 422,
  "code": "QUERY_COMPLEXITY_LIMIT_EXCEEDED",
  "detail": "Reduce the page size or the number of expanded relationships.",
  "requestId": "req_c42",
  "limits": {
    "maxPageSize": 100,
    "maxExpandRelations": 2
  },
  "suggestions": [
    "Reduce limit",
    "Request related resources separately",
    "Use an asynchronous export job for a large report"
  ]
}
```

`code`, `limits`, and `suggestions` are **illustrative API extensions**; RFC Problem Details mandates no specific schema for query budgets. You may include violated constraints like `filterDepth` while avoiding verbose internal leaks.

### Reference Error Table

| Scenario | Typical HTTP Status | Illustrative App Code |
|---|---|---|
| `limit=-5` or unsupported `sort` | `400 Bad Request` | `INVALID_QUERY_PARAMETER` |
| Unparseable filter syntax | `400 Bad Request` | `INVALID_FILTER_SYNTAX` |
| Syntactically valid query exceeding cost policy | `422 Unprocessable Content` or `400` per contract | `QUERY_COMPLEXITY_LIMIT_EXCEEDED` |
| Oversized POST search body | `413 Content Too Large` | `REQUEST_TOO_LARGE` |
| Oversized request URI | `414 URI Too Long` | `QUERY_URI_TOO_LONG` |
| API key / tenant exceeded rate limit | `429 Too Many Requests` | `RATE_LIMITED` |
| Concurrent query quota exceeded | `429` (caller quota) or `503` (service overload) per contract | `TOO_MANY_ACTIVE_QUERIES` |
| Resource temporarily overloaded | `503 Service Unavailable` | `SERVICE_OVERLOADED` |
| Gateway timed out awaiting downstream | `504 Gateway Timeout` at gateway | `UPSTREAM_TIMEOUT` if structured |
| Unauthorized resource field queried | `403 Forbidden` or `404` per concealment policy | `QUERY_FIELD_NOT_AUTHORIZED` |
| Expired / mismatched cursor | `400` or `422` per contract | `INVALID_CURSOR` |

**`422` is not mandatory for all "too complex" errors.** Some APIs return `400` for any query rejected by input policy; document and stay consistent. In this `GET` example, `422` expresses that syntax parsed cleanly yet violated query policy—a **design choice**, not an HTTP-defined complexity status.

### Prevent Infinite Client Retries

Distinguish clearly:

- `QUERY_COMPLEXITY_LIMIT_EXCEEDED`: **modify the request**; never retry verbatim.
- `RATE_LIMITED` (`429`): **wait per `Retry-After`/backoff** before retrying if appropriate.
- `SERVICE_OVERLOADED` (`503`): **bounded retry** only when safe, with jitter.
- `INVALID_CURSOR`: typically restart the query/pagination per policy rather than resending the broken cursor.

Translated `title`/`detail` prose may change; clients should branch on `code`, `status`, and headers.

## 16. Offloading Huge Queries to Asynchronous Jobs

A user wants to export 2 million annual orders. Never bump `limit=2000000` to turn a list endpoint into a multi-minute export job.

Dedicated design:

```http
POST /v1/order-export-jobs HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-tenant-a-2026-req-1

{
  "filter": {
    "createdFrom": "2026-01-01T00:00:00Z",
    "createdTo": "2027-01-01T00:00:00Z"
  },
  "format": "csv"
}
```

When the job resource is created immediately:

```http
HTTP/1.1 201 Created
Location: /v1/order-export-jobs/job_72
Content-Type: application/json

{
  "id":"job_72",
  "status":"queued",
  "statusUrl":"/v1/order-export-jobs/job_72"
}
```

**`201 Created` indicates creating the job resource**, not that the export file is ready. Designs that merely accept processing may use `202 Accepted` with tracking mechanics.

The client polls `GET` on the job through `queued → running → completed | failed`; upon completion, an authorized download URL is provided.

### Async Does Not Mean Unlimited

Export jobs still require:

- Per-tenant and per-user quotas; max concurrent jobs.
- Caps on duration, output bytes, record count, and file size.
- Snapshot policy, retention window, and download-link expiration.
- Authorization checks at both job creation and artifact download.
- Duplicate-job prevention on POST timeouts via `Idempotency-Key` or reconciliation.
- Cancellation, progress reporting, worker retries, and failure states.
- Dedicated queues/worker pools isolated from interactive API traffic.

**Moving from synchronous to asynchronous is a contract change** requiring documented job resources, states, and client flows.

## 17. Caching, Precomputation, and Performance: Cutting Load Without Breaking Semantics

Many optimizations lower query cost, each carrying correctness rules.

### Caching by Filter, Sort, Cursor, and Scope

When caching collection responses, cache keys typically must include:

- Tenant and relevant permissions or visible partition.
- **Canonicalized** filter, sort, limit, and cursor.
- Schema/representation version or field selection.
- Content-negotiation headers like `Accept` if responses vary.
- Consistency mode or snapshot version if required by contract.

**Never key a shared cache solely on path `/v1/orders`** across tenants or queries. Broken cache isolation causes severe data leaks.

### Caching Does Not Replace Cost Protection

Unique, rare, or constantly shifting filters have terrible cache hit rates. Attackers can vary one parameter to trigger mass cache misses. Keep admission and cost bounds even behind CDNs or Redis.

### Precomputation and Materialized Views

For frequent reports (e.g., daily order totals), serve pre-aggregated read models faster than raw `GROUP BY` queries. Publish:

- Maximum data lag.
- `asOf` or `lastUpdatedAt` timestamp.
- Whether figures qualify as exact accounting/audit evidence.
- Fallback behavior if aggregation pipelines lag.

Never switch silently from exact counts to estimated read models under the same field/meaning if consumers rely on exactness.

## 18. Measuring Real Cost and Tuning Policies

An initial query budget is only a **hypothesis**. Calibrate using production telemetry:

| Metric | Purpose |
|---|---|
| `request_count` by route / tenant tier | Measures traffic and skew |
| `QUERY_COMPLEXITY_LIMIT_EXCEEDED` rate | Identifies blocked queries and impacted consumers |
| Estimated cost vs. actual CPU/I/O | Calibrates scoring weights |
| p50/p95/p99 latency by query shape | Surfaces slow query classes |
| DB rows examined vs. returned | Catches large scans behind small outputs |
| Memory / disk spill on sorts/aggregates | Detects expensive query plans |
| Connection pool usage and wait time | Signals saturation |
| Active expensive queries | Tracks concurrency pressure |
| Cache hit/miss by query shape | Evaluates caching/precomputation |
| Timeouts and cancellation success | Verifies runtime deadlines actually stop work |
| Downstream RPC count / fan-out | Spots N+1 and heavy expansions |
| Async job queue depth | Protects workers and wait times |

### Tag Telemetry with Query Shape, Not Sensitive Data

Example event:

```json
{
  "route": "GET /v1/orders",
  "tenantClass": "large",
  "queryShape": "status_eq+created_range+created_desc",
  "pageSize": 100,
  "filterNodes": 3,
  "expandCount": 1,
  "estimatedCost": 230,
  "elapsedMs": 145,
  "rowsExamined": 350,
  "rowsReturned": 100,
  "status": 200
}
```

Never put **search terms, emails, customer names, raw filters, raw cursors, or unique IDs** into metric labels; they leak PII and explode cardinality. For debugging individual queries, use access-controlled, redacted logs.

### Measure Before Tightening Existing Limits

In live production APIs, lowering `maxLimit` or banning sort fields can break consumers. Roll out safely:

1. Measure current usage of query patterns.
2. Run **shadow evaluation**: compute cost and emit metrics without rejecting.
3. Pick thresholds aligned with capacity/SLOs and key tenant analysis.
4. Announce policy, deprecation timelines, or alternative endpoints.
5. Enable enforcement via controlled rollout.
6. Monitor 4xx, 429, 503, latency, and support tickets.
7. Tune weights/limits while keeping published contract semantics intact.

This minimizes breakage when turning internal protection into public API policy.

## 19. Testing: Correct Results, Correct Limits, and Resource Isolation

Tests must prove not only that "valid queries return right data," but also that **expensive prohibited requests are blocked cheaply**.

### Contract Test Matrix

| Case | Expectation |
|---|---|
| Omitted `limit` | Applies published default, e.g., 25 |
| `limit=0`, negative, non-integer | Clear parameter error; never coerced unexpectedly |
| `limit=101` when max is 100 | Rejected, or clamped **only if contract publishes clamping** |
| Filter nodes right at ceiling | Accepted for further evaluation |
| Filter nodes exceeding ceiling | Rejected early without heavy DB access |
| Excessively nested filters | Parser/validator rejects safely without stack overflow |
| Huge `OR` / `IN` lists | Blocked before query planning |
| Disallowed fields / operators | Stable error, zero SQL injection |
| Unindexed / unsupported sort fields | Rejected or routed only to supported capability |
| Sort with tied timestamps | Tie-breaker ensures deterministic ordering |
| Deep offset | Rejected per bound or guided to cursor |
| Tampered / expired / wrong-filter cursor | Rejected safely; leaks zero tenant data |
| `expand` exceeding depth/count | Rejected early; zero N+1 |
| 1:N `expand` on huge child sets | Enforces nested caps or fan-out bounds |
| Exact count on huge sets | Follows policy without hiding cost |
| Exceeds estimated cost | Query complexity error with stable status/code |
| Low estimated cost, slow runtime | Timeout/cancellation/resource caps engage |
| Concurrent multi-tenant load | Fairness; tenant A cannot starve tenant B |
| Valid request burst | `429`/backoff per quota |
| System overload | `503`/backpressure; prevents retry storms |
| Insufficient auth | Never leaks schema, query plans, or other-tenant rows |
| Client disconnects mid-query | DB query/RPC cancels where supported |
| Oversized export job | Quotas, retention, and permissions enforced |

### Property-Based and Fuzz Testing

Generate valid and invalid filter ASTs randomly:

- Depth and node counts right around thresholds.
- Long Unicode strings, nested objects, empty groups.
- Repeated/duplicate parameter names.
- Huge `IN` arrays, unusual IDs.
- Complex regexes if supported.
- Tampered cursors, cross-tenant tokens, mutated filters/sorts.
- Boundary combinations of `expand` + `sort` + `exactCount` + `limit`.

Expectations: **parser never crashes, zero data leaks, policy violations fail before costly work, and valid queries execute within bounds**. Pair with load tests and fault injection (slow DB/downstream) to prove deadlines truly shed load.

### Testing Query Equivalence and Pagination

When an API promises shared snapshots across pages, concatenating pages should preserve order with zero duplicate IDs. When the contract is non-snapshot, test separately:

- **Single-response consistency.**
- **Stability over static data.**
- **Behavior when inserts/updates/deletes occur between pages.**

Never assert strict snapshot invariants against simple keyset pagination when underlying data mutated.

## 20. Case Study Exercises

Suppose `GET /v1/orders` uses an illustrative policy: default `limit=25`, max `100`; filter AST max 12 nodes and depth 3; max 2 `expand` relations; sort allowed only on `createdAt` and `id`; max 1,000 estimated cost points; cursors bound to filter/sort/tenant; separate rate limit.

**Q1.** A client calls `GET /orders?limit=5000`. Is this a page-size limit or rate-limit error? Should the server return `429` telling the client to wait and retry?

**Q2.** A client passes `limit=25` yet `offset=9000000`. Why doesn't a small page guarantee low cost? What alternative fits?

**Q3.** A client sends 2,000 `IN` values on `customerId`. Syntax is valid, yet list size exceeds policy. When should the server reject it?

**Q4.** A client asks to sort by `noteText`, absent from the allowlist. Why not interpolate it into `ORDER BY` and try running it?

**Q5.** A client requests `expand=items,payments,shipments` with `limit=100`. Why can just 3 relation names become hugely expensive?

**Q6.** A GET collection unconditionally computes exact `totalCount`. The UI shows 25 items, while the DB holds 20 million orders. What alternative designs exist?

**Q7.** The server already caps filter depth=3 and cost <= 1000. Are runtime timeouts and cancellation still needed?

**Q8.** A valid request receives `429 Too Many Requests` with `Retry-After: 20`. Should the client immediately split it into 20 parallel smaller requests?

**Q9.** Tenant A's cursor is passed to tenant B. Beyond token syntax, what must the server verify?

**Q10.** A user wants to export 2 million orders as CSV. Why not raise `limit` to 2 million? What resource design fits?

**Q11.** A query has just 1 predicate—`contains` on an unindexed column matching 90% of rows. Is it necessarily cheaper than an 8-predicate exact ID filter?

**Q12.** Enabling the new policy breaks legacy clients sending `limit=500`. How do you roll out with minimal breakage?

**Q13.** Two requests share the exact same GET URI across two tenants. Can a cache keyed solely on URL share responses?

**Q14.** A search API has `riskScore` requiring 100 calls to an ML service. The client passes `fields=riskScore`. Why doesn't selecting a single field make the query cheap?

**Q15.** A query exceeds the cost threshold while the system happens to be idle. Should the server waive policy for "easy-looking" requests?

### Answers and Explanations

1. This is a **page-size limit violation**. Return `400` or `422` with a code like `PAGE_SIZE_EXCEEDED` per contract. **Never** use `429` for permanently invalid requests; waiting won't fix them.
2. Deep `OFFSET` can force the DB to read/skip vast rows. Use **cursor/keyset** pagination, or cap offset and move exports to async jobs.
3. **During parsing/validation before executing the query**, enforced via the `IN` cap with a clear error; never let the DB plan a massive list only to time out.
4. Risks **SQL injection and unindexed sorts**. Allowlist permitted fields, map internally to approved columns, and bind values.
5. Triggers **JOIN cardinality multiplication** or **N+1 RPC/SQL fan-out**, multiplying cost many times over a 100-item page.
6. Omit count by default, use `hasMore`/cursors, offer opt-in counts, labeled estimates, materialized views, or async reports.
7. **Yes.** Estimates miss as data and load shift; runtime timeouts, cancellation, output/memory caps, and concurrency quotas provide defense in depth.
8. **No.** That triggers retry storms and blows past quotas. Honor `Retry-After`, apply backoff with jitter, and cap concurrency.
9. Verify tenant, caller identity/permissions, filters, sort, expiry, and cursor integrity; **never let tokens bypass authorization**.
10. Create `POST /order-export-jobs` (`201` if job resource creates immediately) and `GET /order-export-jobs/{id}` to track progress, enforcing quotas, retention, permissions, and secure downloads.
11. **No.** Operator type, indexes, selectivity, and data stats outweigh raw predicate count.
12. Measure usage, shadow-evaluate cost, announce deprecations, offer cursors or alternative endpoints, roll out gradually, and run consumer contract tests.
13. **No.** Cache keys and policies must isolate by tenant/permissions, filters, and variants. URL-only keying leaks cross-tenant data.
14. Computed fields can trigger **100 downstream RPCs** or N+1 calls. Apply field weights, batching/caching, dedicated endpoints, and bounds.
15. **Never arbitrarily break the contract.** You may design explicit, rule-based adaptive admission controls with runtime safeguards, yet published policies and consumer predictability must hold.

## 21. Checklist for Query-Budgeted Collection APIs

- [ ] Every `filter`, `sort`, `fields`, `expand`, `limit`, and `cursor` parameter has explicit syntax and semantics.
- [ ] Filters allow only allowlisted fields/operators—never raw client SQL or code.
- [ ] Caps exist on **request size, AST nodes/depth, `OR`, `IN`, sort keys, and `expand` depth/fan-out**.
- [ ] `limit` defines default and max; deep `offset` is capped or replaced with cursors.
- [ ] Pagination order is deterministic with a tie-breaker; cursors are opaque and scope-bound.
- [ ] High-cost fields, 1:N expansions, and `exactCount` are budgeted separately.
- [ ] Both **hard limits and estimated cost budgets** are enforced, not just a single page-size cap.
- [ ] Query execution enforces timeouts, cancellation, and memory/output caps.
- [ ] Rate limiting, weighted quotas, concurrency limits, and noisy-neighbor isolation are active.
- [ ] Error policies distinguish permanently invalid queries, temporary quota exhaustion, and service overload.
- [ ] Error payloads provide stable machine codes and query-reduction hints without leaking DB plans or PII.
- [ ] SQL/query builders use safe binding, field allowlists, and server-side tenant scoping.
- [ ] Caching and precomputation preserve permissions, semantics, and published freshness.
- [ ] Export/reporting jobs enforce permissions, quotas, retention, idempotency, and cancellation.
- [ ] Telemetry tracks estimated-vs-actual cost, DB rows scanned, p95/p99 latency, fan-out, and timeouts.
- [ ] Tests cover boundaries, AST fuzzing, concurrent load, cursor tampering, and downstream failures.
- [ ] Public policy changes use usage measurement, advance notice, and compatibility migration paths.

**Conclusion:** A well-designed collection API not only returns accurate data, but also **keeps per-query cost and aggregate load within predictable bounds**. Design a bounded query language, constrain filter/sort/expand/aggregation/pagination, fail fast via AST checks and cost budgets, and reinforce with runtime deadlines, resource caps, quotas, and observability. Offload genuinely massive queries to dedicated jobs/reports. Publishing these bounds as **part of the API contract** empowers consumers to optimize requests while protecting performance, security, fairness, and reliability across the entire integration platform.

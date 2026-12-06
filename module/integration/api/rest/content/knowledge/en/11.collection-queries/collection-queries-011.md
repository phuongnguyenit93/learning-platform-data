# Sparse Field Selection and Controlled Relationship Expansion

## 1. The collection-query problem in REST APIs

In a REST API, resources and resource collections are identified by URIs; clients issue GET requests for representations tailored to their permissions. An endpoint like `GET /api/orders` may serve multiple UIs: a compact order list, an admin table showing totals, and a detail view needing customer info and line items. If the API always returns every field and relation, a simple list query turns into reading thousands of rows across multiple auxiliary tables.

Two capabilities are commonly added to the query contract:

- **Sparse field selection:** the client requests a subset of fields in the representation, such as `id`, `status`, and `totalAmount`.
- **Controlled relationship expansion:** the client asks the server to embed permitted related resources, such as `customer` or `items.product`, instead of returning only IDs or links.

Illustrative example:

~~~http
GET /api/orders?fields=id,status,totalAmount&expand=customer&limit=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

A response might look like:

~~~json
{
  "data": [
    {
      "id": "ord-101",
      "status": "CONFIRMED",
      "totalAmount": 350000,
      "customer": {
        "id": "cus-8",
        "displayName": "Customer A"
      }
    },
    {
      "id": "ord-102",
      "status": "PENDING_PAYMENT",
      "totalAmount": 200000,
      "customer": {
        "id": "cus-9",
        "displayName": "Customer B"
      }
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-example-token"
  }
}
~~~

Here, `fields` and `expand` **are conventions defined by this lesson's API**, not mandatory HTTP/REST parameters. Other APIs may use `select`, `include`, `fields[type]`, `expand[]`, or different encodings. What matters is **a stable, clearly bounded, documented contract**.

**Lesson goal:** design the set of queryable fields and relations, bound expansion costs, protect multi-tenant data, optimize SQL/ORM queries, align pagination–caching–OpenAPI, and contract-test with Java/Spring or equivalent stacks.

> **Core principle:** Clients may select a subset **strictly within the scope the server permits**. `fields` and `expand` shape the response; they never grant read permissions.

## 2. Why not always return the full representation?

### 2.1. Over-fetching and under-fetching

- **Over-fetching:** returning unnecessary fields and relations inflates bandwidth, serialization time, CPU, memory, query cost, and information-exposure risk.
- **Under-fetching:** returning too little data forces clients into multiple follow-up requests to render a screen, causing request waterfalls and high network latency.

For instance, a list view needs 20 orders with only `id`, `status`, and `totalAmount`. Returning internal notes, full street addresses, all line items, payment history, and event logs wastes most of the payload. Conversely, returning only `orderId` and forcing `GET /orders/{id}` plus `GET /customers/{id}` per row creates dozens of calls.

**Field selection** trims unused fields; **controlled expansion** cuts client round-trips. Yet both add server complexity: custom queries, field-level permissions, relation bounds, cache variants, and join costs.

### 2.2. A flexible API is not an unbounded query engine

Allowing clients to expand arbitrary relations to arbitrary depth leads to:

- Many tables joined or loaded into massive object graphs.
- **N+1 queries** when ORMs lazy-load each relation per element.
- **Cartesian explosions** when joining multiple one-to-many relations simultaneously.
- Serialization cycles such as `order → customer → orders → customer`.
- Queries blowing past CPU/memory budgets, data leaks, or cross-tenant exposure.
- Cache explosion across infinite `fields`, `expand`, `filter`, and `sort` combinations.

Limits are not arbitrary inconveniences; they are part of the contract for **performance, reliability, security, and cost**.

## 3. Distinguishing field selection, expansion, filtering, and pagination

| Feature | Question the client asks | Example | Effect |
|---|---|---|---|
| **fields** | Which fields should each item include? | `fields=id,status,totalAmount` | Shapes payload fields |
| **expand** | Which permitted relations should be embedded? | `expand=customer` | Adds related data |
| **filter** | Which records match the result set? | `status=CONFIRMED` | Changes matched record set |
| **sort** | In what order are records returned? | `sort=-createdAt,id` | Ordering and keyset |
| **limit/cursor** | How many items and which page? | `limit=20&cursor=...` | Page size and navigation |

Do not confuse **fields** with SQL `WHERE` clauses: `fields` never filters rows. Do not confuse **expand** with filtering by relation: `expand=customer` requests the customer representation, not "return only orders that have a customer".

Example:

~~~http
GET /api/orders?status=CONFIRMED&fields=id,status,totalAmount&expand=customer&limit=20 HTTP/1.1
~~~

Logical processing order:

1. Authenticate caller and resolve tenant/permission scope.
2. Parse and validate `filter`/`sort`/`fields`/`expand`/`limit`.
3. Query **authorized orders**, sort deterministically, and paginate.
4. Load related data for **only the current page's orders**, within contract and permission bounds.
5. Shape each representation, build links/cursors, and apply caching policies.

Implementations may optimize steps out of order as long as **observable semantics stay identical**. Specifically, never drop an order merely because the caller lacks permission to expand a relation, unless business filters explicitly dictate so.

## 4. Locking down the `fields` and `expand` contract before coding

For consistent examples, this lesson adopts the **OmniOrder API** conventions:

| Parameter | Convention | When omitted |
|---|---|---|
| `fields` | Comma-separated root field names | Returns default field set |
| `expand` | Comma-separated allowed relation paths | Embeds no optional relations |
| `limit` | Max orders per page; 1 to 50 | 20 |
| `cursor` | Server-issued opaque page token | First page |
| `status` | Valid business status filter | No status filter |
| `sort` | Defined order, e.g., `-createdAt,id` | `-createdAt,-id` |

In this example, **`id` is always returned** so clients can identify resources; if a client omits `id` from `fields`, the server adds it automatically. `fields` selects **only root-level scalar order fields**. Relation names `customer` and `items` are not allowed in `fields`; they are requested via `expand`. Expanded objects carry **their own fixed public default fields**; the sample API **does not yet support sparse field selection on nested objects**.

The contract should state explicitly:

- **Default order fields:** `id`, `status`, `totalAmount`, `createdAt`.
- **Selectable fields:** `id`, `status`, `totalAmount`, `createdAt`. Never expose `internalNotes`, `paymentToken`, or `tenantId` via `fields`.
- **Expandable relations:** `customer`, `items`, `items.product`.
- **Nested paths:** `expand=items.product` implicitly includes `items`; no need to list `items` separately.
- **Bounds:** max relation depth 2, max limit 50, and a single request cannot exceed the server's **expansion cost budget**.
- **Normalization:** whitespace around names is trimmed, duplicate names are deduplicated, and names are case-sensitive.
- **Invalid inputs:** blank `fields=`, unsupported names, disallowed `expand`, exceeding depth/cost, or out-of-range `limit` → **400 Bad Request** with Problem Details.
- **Unauthorized data:** enforce authorization policies before shaping representations; `fields`/`expand` can never bypass permission checks.

**Auto-including `id`** and **returning 400 on unsupported names** are this example's policies. Another API might require `id` explicitly or ignore unknown names; either way, publish, test, and apply it consistently. On public APIs, failing explicitly is safer than silently ignoring requests and letting clients think they got what they asked for.

### 4.1. Field selection example

~~~http
GET /api/orders?fields=status,totalAmount HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "data": [
    {"id": "ord-101", "status": "CONFIRMED", "totalAmount": 350000},
    {"id": "ord-102", "status": "PENDING_PAYMENT", "totalAmount": 200000}
  ],
  "page": {"limit": 20, "nextCursor": null}
}
~~~

The server adds `id`, yet **omits `createdAt`** because the client did not request it when `fields` was explicitly given. When `fields` is omitted, orders return the default field set.

### 4.2. Single-relation expansion example

~~~http
GET /api/orders?fields=id,status&expand=customer&limit=1 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "data": [
    {
      "id": "ord-101",
      "status": "CONFIRMED",
      "customer": {
        "id": "cus-8",
        "displayName": "Customer A"
      }
    }
  ],
  "page": {"limit": 1, "nextCursor": null}
}
~~~

The relation appears because of `expand`, **regardless of whether `customer` is listed in `fields`**. Nested `customer` may carry sensitive attributes; expose only permitted fields. Publishing this rule clearly prevents divergent interpretations across endpoints.

### 4.3. Two-level relationship expansion example

~~~http
GET /api/orders?fields=id,status&expand=items.product&limit=1 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "data": [
    {
      "id": "ord-101",
      "status": "CONFIRMED",
      "items": [
        {
          "id": "line-1",
          "quantity": 2,
          "product": {
            "id": "prod-1",
            "name": "Notebook"
          }
        },
        {
          "id": "line-2",
          "quantity": 1,
          "product": {
            "id": "prod-2",
            "name": "Fountain Pen"
          }
        }
      ]
    }
  ],
  "page": {"limit": 1, "nextCursor": null}
}
~~~

If a product has been discontinued, the API must define whether `product` embeds an order-time snapshot, the current catalog record, or null/a historical link. **This is a business rule:** never let `expand` alter order totals, statuses, or finalized historical facts.

### 4.4. Rejected request example

~~~http
GET /api/orders?fields=id,paymentToken&expand=payments.card HTTP/1.1
Authorization: Bearer <access-token>
~~~

Since `paymentToken` and `payments.card` lie outside the permitted contract, the request is rejected:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-query-shape",
  "title": "Invalid query shape",
  "status": 400,
  "detail": "Requested field selection or expansion is not supported",
  "code": "INVALID_QUERY_SHAPE"
}
~~~

**Never disclose secret internal field lists** in error messages. For published fields requiring elevated permissions, return 403 when the caller lacks access, or return a generic error per concealment policy. Never treat `fields` filtering as a substitute for authorization.

## 5. Relationship expansion: controlling depth, breadth, and cost

### 5.1. Depth limits alone are not enough

`expand=items` has depth 1, yet a single order might contain 5,000 line items. Conversely, `expand=customer` has depth 1 and adds only one object. Do not cap only dot counts in paths; consider:

- **Depth:** relationship hops, e.g., `items.product` has depth 2.
- **Fan-out/breadth:** number of embedded elements per relation.
- **Payload bytes:** serialization and network transfer size.
- **Query cost:** statement counts, JOINs, rows read, I/O, and scatter.
- **Resource permissions:** access checks on every relation, including tenant boundaries.
- **Latency budget:** end-to-end response time and endpoint SLOs.

When an entity has multiple one-to-many relations, expanding several collections at once multiplies intermediate records even at shallow depth.

### 5.2. Relation allowlist and example cost budget

Suppose the API assigns cost points to **block overly heavy combinations**:

| Expand path | Depth | Illustrative cost points | Bounds / response |
|---|---:|---:|---|
| `customer` | 1 | 1 | One authorized current customer |
| `items` | 1 | 2 | Max 100 line items per order |
| `items.product` | 2 | 4 | Includes `items` and public `product` per line |
| `payments` | 1 | Unsupported | 400 because relation is excluded from public contract |
| `items.product.supplier` | 3 | Unsupported | 400 because depth exceeds cap |

**This example's max budget is 5 points.** `expand=customer,items.product` costs `1 + 4 = 5` and succeeds if runtime guardrails pass. `expand=items,items.product` **does not sum 2 and 4**, since `items` is already implied by `items.product`; normalize into a unique expansion tree costing 4.

This is a pedagogical heuristic, **not a universal DB cost metric**. Real costs depend on row counts, selectivity, tenant skew, indexes, datasets, and cache hits. Benchmark and monitor p95/p99 to tune weights.

### 5.3. Bounding collection relationships

With 50 orders per page and 100 items per order, `expand=items` can emit 5,000 items in one response. Expanding `product` on each item grows payloads further. An API can choose to:

1. Allow `expand=items` with a hard cap of **at most N items per order**, returning truncation status and a continuation URI.
2. Restrict expansion to to-one relations (`customer`), requiring large collections to use dedicated sub-endpoints like `GET /api/orders/{id}/items`.
3. Support **dedicated pagination for nested collections** with clear contracts when business needs genuinely require it.

Never **silently truncate items** and let clients believe they received the complete order. When a relation is bounded, return explicit `hasMore`/next links or reject the expansion per contract. In this lesson, we assume business rules cap orders at 100 lines so all items fit safely; if that rule changes, re-evaluate the bound.

### 5.4. Avoiding reference cycles

An object graph might form:

~~~mermaid
flowchart LR
    O[Order] --> C[Customer]
    C --> OL[Customer's orders]
    OL --> C
    O --> I[Order items]
    I --> P[Product]
    P --> OTHER[Supplier / Category / ...]
~~~

Never let clients traverse `customer.orders.customer.orders` indefinitely. Allowlists, depth caps, and dedicated DTOs prevent serializers from walking raw ORM graphs. JSON library cycle-breaking annotations are merely a safety net—**never a substitute for a bounded expansion contract**.

### 5.5. Why not simply allow `expand=*`?

Wildcards couple API payloads to every future backend relation. After a schema migration, the exact same request suddenly leaks sensitive info or spikes load. If any wildcard exists, it must map to an explicitly versioned fixed set; on public APIs, **explicit allowlists** are far easier to govern and predict.

## 6. Authorization is a hard boundary on both `fields` and `expand`

### 6.1. Resource-, field-, and relationship-level permissions

Upon receiving `GET /api/orders?fields=id,totalAmount&expand=customer`, the server must guard three layers:

1. **Resource-level:** which orders may the caller see by user, role, tenant, and business state?
2. **Field-level:** may the caller view `totalAmount` or other order fields?
3. **Relationship-level:** may the caller view the corresponding `customer`, and which fields inside it?

A token carrying `orders.read` **does not automatically** grant `customer.pii.read`. Even within the same tenant, email, phone number, and address may need masking. Here, expanded `customer` exposes only `id` and `displayName`. Never embed raw `Customer` entities holding password hashes, internal risk scores, or sensitive identifiers.

### 6.2. Authorization before projection and serialization

A safe pipeline looks like:

~~~mermaid
flowchart TD
    R[GET /api/orders with fields and expand] --> A[Authentication: valid token / session]
    A --> B[Authorization: scope, tenant, ACL]
    B --> C[Parse and validate query shape]
    C --> D[Query orders within authorized scope]
    D --> E[Load relationships per allowlist and permissions]
    E --> F[Projection / DTO with permitted fields only]
    F --> G[Serialize, cache policy, response]
    C --> X[Controlled 400 or 403 if query disallowed]
    B --> Y[401 / 403 / 404 per policy]
~~~

Exact ordering between parsing and certain auth checks varies by framework, yet **unauthorized data must never be queried or exposed**. Keep error handling consistent when a request has both bad query syntax and invalid credentials to prevent error-based information leaks.

### 6.3. Data ownership and multi-tenancy

An anti-pattern:

~~~sql
-- Unsafe if prior query lacked tenant restriction
SELECT * FROM orders WHERE id IN (:ids);
~~~

A safer multi-tenant approach:

~~~sql
SELECT o.id, o.status, o.total_amount
FROM orders o
WHERE o.tenant_id = :authenticatedTenantId
  AND o.id IN (:ids);
~~~

Apply equivalent tenant and access predicates to related `customer` and `items`. Querying solely by a URL/body `customerId` never replaces tenant or ACL verification. When legitimate cross-tenant sharing exists, use an explicit authorization model and auditing instead of dropping tenant filters globally.

**Dangerous example:** a Tenant A list endpoint allows `expand=customer`. If the backend joins `orders` to `customers` solely on `customer_id`, bad data or a misconfigured ID could pull in a Tenant B customer, leaking data through both list routes and serializers. Test broken or cross-tenant foreign-key references, not just clean happy-path rows.

### 6.4. Client requests an unauthorized field

Two common policies:

- **Explicit denial (strict):** published field that the caller lacks permission to read returns `403 Forbidden`, provided naming the field poses no disclosure risk.
- **Concealment:** return a generic error indistinguishable from "field does not exist" (or never advertise restricted fields publicly) to prevent enumeration.

Never return sensitive fields merely because a client guessed their names. Never rely on **`fields`** to strip secret attributes *after* serializing or logging/caching a full entity. Enforce authorization and projection **before emitting responses**, across success, error, and debug paths.

## 7. Avoiding N+1 queries when expanding collections

### 7.1. Understanding N+1 accurately

Suppose an API returns 20 orders. The backend executes one query for the 20 orders, then calls `order.getCustomer()` inside a loop over lazy relations:

~~~text
1 query:   SELECT orders LIMIT 20
20 queries: SELECT customers WHERE id = ? (once per order)
---------------------------------------------------------
21 queries for one request, before even counting items and product
~~~

If each order also has 10 items and each item loads a product, query count explodes. N+1 scales latency and DB load linearly with page size even when responses look small.

**N+1 is not a JSON bug or unique to JPA.** It occurs whenever data fetching is not batched to match the request's unit of work.

### 7.2. Fetching strategies

| Strategy | Best for | Watch out for |
|---|---|---|
| **SQL projection** selecting only needed columns | Read-only lists with few shape variants | DTO mapping; multiple query shapes |
| **JOIN FETCH / EntityGraph** for single-valued relations | Small numbers of many-to-one / one-to-one relations | Joining collections multiplies rows and breaks pagination |
| **Batch loading** by ID lists | `customer`, `items`, `product` for one page of orders | Bound `IN` list size and permissions; group by parent |
| **Read model / materialized view** | Lists needing heavy stats/aggregations | Document sync lag and freshness guarantees |
| **Caching** by appropriate keys and scope | Rarely changing, frequently accessed reference data | Cache invalidation, authorization, negative caching |
| **Dedicated sub-endpoints** | Large collection relationships | Extra client request, yet cleaner pagination control |

Pick strategies via traces and benchmarks on real data instead of assuming eager loading everything is optimal.

### 7.3. Two-phase loading: paginate root first, then batch-load relations

For a list endpoint with `expand=items.product`:

1. Query order IDs and needed root columns **with filters, sort, limit, and cursor**.
2. Using that page's order IDs, batch-query **all matching items**.
3. Using those items' product IDs, batch-query **all permitted products**.
4. Group items by `orderId` and attach products by `productId` into DTOs.
5. Serialize only permitted fields and relations.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders API
    participant D as Database
    C->>A: GET /orders?limit=20&expand=items.product
    A->>D: Query page of 20 orders by tenant/sort/cursor
    D-->>A: 20 orders + IDs
    A->>D: Query items WHERE order_id IN (page IDs)
    D-->>A: Page items
    A->>D: Query products WHERE id IN (item product IDs)
    D-->>A: Permitted products
    A->>A: Assemble DTOs by parent ID, apply permissions
    A-->>C: 200 + page + relationships
~~~

Query count stays roughly constant for small pages even as orders per page grow. Data volume and response size still scale, so batch loading does not waive **payload caps, permissions, timeouts, or fan-out limits**.

### 7.4. Why one-to-many JOINs break pagination

Example:

~~~sql
-- Problem illustration: LIMIT applies to JOIN rows, not 20 distinct orders
SELECT o.id, i.id, p.id
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.id
LEFT JOIN products p ON p.id = i.product_id
WHERE o.tenant_id = :tenantId
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
~~~

If one order has 15 items, 20 joined rows may represent only one or two orders. Paginating after JOIN **is not equivalent** to paginating 20 root orders. It leads to missing orders, duplicates, or truncated nested collections.

In Spring Data JPA, collection join-fetches combined with pagination often trigger warnings, in-memory pagination across the entire dataset, or errors depending on version/provider. A reliable pattern is **paginating root IDs first, then batch-fetching relations by ID**.

### 7.5. Query projections and internal processing columns

Suppose a client requests only `fields=status,totalAmount`. The backend may still need `id` for identification, `createdAt` for cursor generation, `tenantId` for authorization checks, and `version` for ETags. **Internal columns do not have to be exposed in the response.**

Avoid two extremes:

- Selecting *strictly* client-requested columns and losing keys needed for authorization/sort/cursor.
- Selecting *every* column and relation and stripping fields only at JSON serialization, wasting resources and risking leaks.

Design query models/DTOs separating **columns required to load** from **fields permitted for public output**.

## 8. Coordinating `fields` and `expand` with pagination

### 8.1. Paginating the root collection

On `GET /api/orders?limit=20`, the server paginates **orders**, not joined child rows. Response metadata must reflect this:

~~~json
{
  "data": [
    {"id": "ord-101", "status": "CONFIRMED"},
    {"id": "ord-102", "status": "PENDING"}
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-next-page-token"
  }
}
~~~

**Page item count** counts orders, not embedded order items. Nested collections have their own documented per-parent caps.

### 8.2. Keyset/cursor pagination and deterministic ordering

Offset pagination grows expensive on deep pages and shifts under new inserts. For large sets, keyset/cursor over deterministic ordering is usually better.

For default order `createdAt DESC, id DESC`, seeking past `(lastCreatedAt, lastId)` in PostgreSQL looks like:

~~~sql
SELECT
    o.id, o.status, o.total_amount, o.created_at
FROM orders o
WHERE o.tenant_id = :authenticatedTenantId
  AND (
       o.created_at < :lastCreatedAt
       OR (o.created_at = :lastCreatedAt AND o.id < :lastId)
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :limitPlusOne;
~~~

Omit the keyset predicate on page 1. Fetch **limit + 1** rows to detect whether a next page exists. Ensure ID types and comparisons match your DB schema; this query is illustrative, not universal SQL.

**Opaque cursors are not authorization tokens.** They carry or reference sort keys and filter context, and should be signed/encrypted or verified server-side, bound to tenant/scope/filter/sort as needed, expired via TTL, and kept free of PII. Clients must never hand-craft cursors by editing Base64 JSON.

### 8.3. Preserving query shape across pages

If a client begins with:

~~~http
GET /api/orders?status=CONFIRMED&fields=id,status&expand=customer&limit=20
~~~

subsequent pages should preserve **status, fields, expand, limit, sort, and permissions**. Two approaches:

1. Clients keep all prior query parameters and swap only `cursor`.
2. The server emits a fully encoded, accurate `next` link carrying the query context.

When cursors are bound to query shape, changing `expand`/`fields`/filters mid-traversal requires **restarting pagination** rather than accepting a mismatched token. Document this clearly.

### 8.4. Cross-page consistency

Cursors avoid offset-shifting bugs, yet **do not create a transactional snapshot across requests**. Orders can still be created, deleted, or change status mid-traversal. When business needs require a point-in-time snapshot, build snapshot tokens, cutoffs, or read models with explicit costs and bounds.

## 9. Caching, ETags, and representation correctness

### 9.1. Each query shape can be a distinct representation

Two URIs:

~~~http
GET /api/orders?fields=id,status&limit=20
GET /api/orders?fields=id,status,totalAmount&expand=customer&limit=20
~~~

return different shapes. A cache key ignoring query parameters serves corrupt responses. Ensure gateway, CDN, and application caches **key on all representation-affecting query parameters**.

Output also varies by `Authorization`, tenant, locale, feature flags, and data policies. For private resources like orders, use e.g.:

~~~http
Cache-Control: private, no-store
~~~

`no-store` forbids caches from storing responses, while `private` restricts shared caches; alongside `no-store`, `private` is redundant yet clarifies intent. No single header fits every endpoint: public catalogs can cache under intentional TTLs.

### 9.2. Canonicalizing parameters to reduce cache fragmentation

Two requests:

~~~text
fields=id,status&expand=customer
expand=customer&fields=status,id
~~~

have identical semantics under this lesson's contract. Keying caches on raw query strings fragments them into two entries. You can sort/canonicalize `fields` and `expand` in the cache pipeline to curb fragmentation, **provided normalization strictly matches API semantics**, never dropping meaningful parameters or merging non-equivalent URIs.

### 9.3. ETags must reflect exact shapes and permissions

When issuing ETags, compute validators over the rendered representation (or equivalent versioned inputs), never solely on a root version field that ignores changes inside expanded relations.

Suppose an order is unchanged, yet `customer.displayName` changed. For `expand=customer`, the representation changed even though `order.version` did not. Relying solely on `order.version` causes a **false 304 Not Modified**, leaving stale customer names on the client.

Before returning 304:

1. Confirm the caller still has permission to view that representation.
2. Identify the exact request variant (`fields`/`expand`, locale, etc.).
3. Match the validator against current representation semantics.
4. Evaluate HTTP preconditions in standard order.

Never treat ETags as shortcuts around authorization or serve one tenant's cached data to another.

### 9.4. Caching responses with PII

With `expand=customer`, responses may contain personal data. Review permissions, content sensitivity, and cache keys before enabling CDN caching; `no-store` is often right for order APIs. If using per-user/tenant caches, control keys, TTLs, invalidation, and deletion policies carefully.

## 10. Building a query-shape parser in Java

Safe implementations never splice client field names into `SELECT`, `JOIN`, or reflection expressions. First parse the query string into **an allowlist-validated plan**.

### 10.1. Data model for field selection requests

This example targets modern Java (`record`, `Stream.toList`). Split into separate project source files as appropriate.

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

record OrderReadShape(
        Set<String> fields,
        Set<String> expands,
        int limit,
        String cursor) {

    private static final Set<String> ALLOWED_FIELDS = Set.of(
            "id", "status", "totalAmount", "createdAt");

    private static final Set<String> ALLOWED_EXPANSIONS = Set.of(
            "customer", "items", "items.product");

    private static final Set<String> DEFAULT_FIELDS = Set.of(
            "id", "status", "totalAmount", "createdAt");

    static OrderReadShape parse(
            String rawFields,
            String rawExpand,
            int limit,
            String cursor) {

        if (limit < 1 || limit > 50) {
            throw new InvalidQueryShapeException(
                    "limit must be between 1 and 50");
        }

        Set<String> fields = rawFields == null
                ? new LinkedHashSet<>(DEFAULT_FIELDS)
                : parseCsv(rawFields, ALLOWED_FIELDS);

        // id is always present to identify resources under this contract.
        fields.add("id");

        Set<String> expansions = rawExpand == null
                ? new LinkedHashSet<>()
                : parseCsv(rawExpand, ALLOWED_EXPANSIONS);

        // Deep path implicitly requires parent relation.
        if (expansions.contains("items.product")) {
            expansions.add("items");
        }

        int cost = 0;
        if (expansions.contains("customer")) {
            cost += 1;
        }
        if (expansions.contains("items.product")) {
            cost += 4;
        } else if (expansions.contains("items")) {
            cost += 2;
        }

        if (cost > 5) {
            throw new InvalidQueryShapeException(
                    "Expansion budget exceeded");
        }

        return new OrderReadShape(
                Collections.unmodifiableSet(fields),
                Collections.unmodifiableSet(expansions),
                limit,
                cursor);
    }

    private static Set<String> parseCsv(
            String raw,
            Set<String> allowed) {

        if (raw.isBlank()) {
            throw new InvalidQueryShapeException(
                    "Empty query selection");
        }

        List<String> names = Arrays.stream(
                    raw.split(",", -1))
                .map(String::trim)
                .toList();

        LinkedHashSet<String> result = new LinkedHashSet<>();
        for (String name : names) {
            if (name.isBlank() || !allowed.contains(name)) {
                throw new InvalidQueryShapeException(
                        "Unsupported query selection");
            }
            result.add(name);
        }
        return result;
    }
}

final class InvalidQueryShapeException extends RuntimeException {
    InvalidQueryShapeException(String message) {
        super(message);
    }
}
~~~

Notable details:

- **Allowlist:** accepts only published fields and relations; rejects arbitrary columns/tables.
- **Empty lists/tokens:** `fields=` or `fields=id,,status` fail explicitly rather than silently dropping bad tokens.
- **Duplicates:** `fields=id,id,status` deduplicates cleanly without inflating cost.
- **Deep paths:** `items.product` auto-adds `items` without double-charging parent cost.
- **Limit:** 1 to 50 per sample contract.
- **Cursor:** left unparsed here; pagination layer must independently verify content, scope, and expiration.

This snippet does not handle every guardrail such as total param caps, URL length, role-gated fields, or per-record permissions. Enforce those at gateway/application layers; **parsing never replaces authorization**.

### 10.2. Using the parser in Spring MVC

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrdersQueryController {
    private final AuthorizedOrdersQuery query;

    OrdersQueryController(AuthorizedOrdersQuery query) {
        this.query = query;
    }

    @GetMapping("/api/orders")
    ResponseEntity<OrderPageView> listOrders(
            @RequestParam(required = false) String fields,
            @RequestParam(required = false) String expand,
            @RequestParam(defaultValue = "20") int limit,
            @RequestParam(required = false) String cursor,
            @AuthenticationPrincipal Jwt jwt) {

        OrderReadShape shape =
                OrderReadShape.parse(fields, expand, limit, cursor);

        // CallerScope must derive from verified JWT and server policy;
        // never trust tenantId from query strings.
        CallerScope caller = CallerScope.fromVerifiedJwt(jwt);
        OrderPageView result = query.listVisible(caller, shape);

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(result);
    }
}
~~~

`AuthorizedOrdersQuery`, `CallerScope`, and `OrderPageView` are application interfaces/types. The core work lives inside **`listVisible`**: querying within tenant/ACL bounds, paginating the root, batch-loading relations, enforcing field/relationship policies, and assembling public DTOs.

If a client passes `limit=abc`, Spring throws a conversion error before calling the parser. Handle **`MethodArgumentTypeMismatchException`** (or equivalent) to return a consistent 400 contract instead of handling only `InvalidQueryShapeException`.

### 10.3. Returning Problem Details for invalid query shapes

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class QueryErrorAdvice {

    @ExceptionHandler(InvalidQueryShapeException.class)
    ResponseEntity<ProblemDetail> invalidShape(
            InvalidQueryShapeException exception) {

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setType(URI.create(
                "https://api.example.test/problems/invalid-query-shape"));
        problem.setTitle("Invalid query shape");
        problem.setDetail(
                "Requested field selection or expansion parameters are invalid");
        problem.setProperty("code", "INVALID_QUERY_SHAPE");

        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .contentType(MediaType.valueOf(
                        "application/problem+json"))
                .body(problem);
    }
}
~~~

Internal exceptions can log details for investigation without blindly echoing `exception.getMessage()` in responses. The handler intentionally emits a generic public message to prevent callers from probing unpublished relation or field names.

### 10.4. Never serialize JPA entities directly to JSON

ORM entities typically contain bidirectional links, lazy-loading proxies, and internal attributes; serializers can trigger extra queries or leak unintended fields. Build **public response DTOs** with curated fields and an explicit assembler.

Logical response structure example:

~~~java
record CustomerPreview(String id, String displayName) {}
record ProductPreview(String id, String name) {}
record OrderItemPreview(
        String id,
        int quantity,
        ProductPreview product) {}

record PageInfo(int limit, String nextCursor) {}
record OrderPageView(
        java.util.List<java.util.Map<String, Object>> data,
        PageInfo page) {}
~~~

`Map<String,Object>` here merely illustrates dynamic field subsets. When shape variants are few, **strongly typed DTOs or dedicated projection classes** provide cleaner schemas and better performance. When using maps, populate only assembler-approved keys from the allowlist, never raw entities or raw DB row maps.

An assembler might do:

~~~java
// Pseudocode: columns loaded and relations already authorized
for (OrderRow order : pageRows) {
    Map<String, Object> output = new LinkedHashMap<>();
    output.put("id", order.id());

    if (shape.fields().contains("status")) {
        output.put("status", order.status());
    }
    if (shape.fields().contains("totalAmount")) {
        output.put("totalAmount", order.totalAmount());
    }
    if (shape.fields().contains("createdAt")) {
        output.put("createdAt", order.createdAt());
    }
    if (shape.expands().contains("customer")) {
        output.put("customer", authorizedCustomerPreview(order));
    }
    if (shape.expands().contains("items")) {
        output.put("items", authorizedItemPreviews(order, shape));
    }
    results.add(output);
}
~~~

This is **Java pseudocode**: types, variables, and helper methods are omitted from the fragment. Production code must assemble previews from pre-authorized, batch-loaded data without issuing per-order N+1 queries.

## 11. Expanding relations must preserve resource semantics

### 11.1. Live reference vs. transaction-time snapshot?

In e-commerce, finalized orders must retain purchased names, unit prices, and business terms. If `expand=items.product` reads the live `Product` table, catalog prices or names may have changed since checkout. Therefore:

- **Snapshot attributes on order items** (e.g., `unitPriceAtPurchase`) should be owned by Ordering.
- Live **product relations** serve current catalog metadata.
- Name fields and document contracts clearly so clients never confuse `currentPrice` with the historical purchase price.

Never let relationship expansion corrupt the immutability of historical transaction records.

### 11.2. Optional, deleted, or inaccessible relations

Suppose a customer existed previously but was deleted or restricted. When `expand=customer` runs, options include:

- `customer: null`, if the schema explicitly marks the relation nullable.
- Omitting `customer` and retaining only `customerId`/link when the caller may see the ID.
- Rejecting that specific expansion request with an appropriate authorization error.
- Returning a minimal permitted public snapshot if business policy allows retaining/sharing it.

Each choice impacts schemas and UX. **Never replace an unauthorized relation with placeholder data that leaks state.** Notably, a 404 on a child resource does not automatically fail the parent collection GET unless the contract mandates atomic expansion.

### 11.3. Link-only is a valid option

Not every relation belongs inline. A response can simply expose links:

~~~json
{
  "id": "ord-101",
  "status": "CONFIRMED",
  "links": {
    "self": "/api/orders/ord-101",
    "items": "/api/orders/ord-101/items"
  }
}
~~~

Clients load line items only upon opening details by calling the child endpoint. Links do not grant permissions: calls to `/api/orders/ord-101/items` **must still authenticate and authorize independently**.

An API can pair default links with optional `expand` embedding a slim preview. This balances round-trips against payload cost without building an arbitrary graph-query engine.

## 12. Documenting with OpenAPI

Good APIs never force clients to guess valid fields or `expand` syntax. The condensed OpenAPI 3.x snippet below describes CSV query parameters without claiming JSON:API compliance.

~~~yaml
paths:
  /api/orders:
    get:
      summary: List visible orders with optional sparse fields and expansion
      parameters:
        - name: fields
          in: query
          required: false
          description: >
            Comma-separated scalar fields of the root order.
            id is always present in the response.
          style: form
          explode: false
          schema:
            type: array
            uniqueItems: true
            items:
              type: string
              enum: [id, status, totalAmount, createdAt]
          example: [id, status, totalAmount]
        - name: expand
          in: query
          required: false
          description: >
            Comma-separated allowlisted relationship paths.
            items.product implies items. Maximum depth is 2.
            Expansion budget is 5 points.
          style: form
          explode: false
          schema:
            type: array
            uniqueItems: true
            items:
              type: string
              enum: [customer, items, items.product]
          example: [customer, items.product]
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 50
            default: 20
        - name: cursor
          in: query
          required: false
          schema:
            type: string
          description: Opaque pagination token issued by the server
      responses:
        '200':
          description: Authorized page of orders
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderCollection'
        '400':
          description: Invalid query selection, limit, cursor, or syntax
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '401':
          description: Missing or invalid authentication
        '403':
          description: Insufficient permission to query requested data
components:
  schemas:
    OrderCollection:
      type: object
      required: [data, page]
      properties:
        data:
          type: array
          items:
            $ref: '#/components/schemas/OrderPreview'
        page:
          type: object
          properties:
            limit:
              type: integer
            nextCursor:
              type: string
              nullable: true
    OrderPreview:
      type: object
      required: [id]
      properties:
        id:
          type: string
        status:
          type: string
        totalAmount:
          type: integer
        createdAt:
          type: string
          format: date-time
        customer:
          $ref: '#/components/schemas/CustomerPreview'
        items:
          type: array
          items:
            $ref: '#/components/schemas/ItemPreview'
    CustomerPreview:
      type: object
      properties:
        id:
          type: string
        displayName:
          type: string
    ItemPreview:
      type: object
      properties:
        id:
          type: string
        quantity:
          type: integer
    ApiProblem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
~~~

This is an **illustrative snippet**, omitting `ProductPreview`, JWT security schemes, ETags, detailed auth errors, link relations, and full response examples. In OpenAPI 3.0, `nullable: true` is valid; in OpenAPI 3.1, express nullability via JSON Schema types. Production specs must state their OpenAPI version and undergo client-generation contract tests.

### 12.1. What OpenAPI cannot enforce by itself

Schemas do not enforce:

- Expansion budgets (e.g., `customer=1` and `items.product=4`).
- Tenant-, resource-, and field-level permissions.
- Actual fan-out limits, DB timeouts, and query costs.
- Cursor binding to filters and sorts.
- Per-shape, per-permission cache keys.

Document these rules explicitly and **verify them with runtime tests**. Never treat schema enums as data access security.

### 12.2. Future syntax extensibility

Some APIs support per-resource-type fieldsets like `fields[orders]=id,status` and `fields[customers]=id,displayName`, or use `include` instead of `expand`. Those are **different contracts**, typical of JSON:API or bespoke designs.

Before adding nested-object field selection, specify:

1. How resource types differ from relation names.
2. Separate allowlists and permissions per resource type.
3. How mandatory fields and IDs are preserved.
4. Precedence if `fields` omits a relation requested in `expand`.
5. How costs, caching, and schemas adapt.

**Never silently mix multiple syntaxes** on one endpoint where clients interpret them differently. This lesson's rules remain order-level `fields`, path-based `expand`, and fixed nested previews.

## 13. Testing `fields`/`expand` contracts

### 13.1. Behavioral test matrix

| Request / scenario | Expected | Additional verification |
|---|---|---|
| GET `/orders` without `fields`, without `expand` | 200, default fields, no embedded relations | `id` present; internal fields omitted |
| `fields=status,totalAmount` | 200, `id` added, only those two + `id` | `createdAt` absent |
| `fields=id,id,status` | 200, no duplicated keys | Consistent canonicalization |
| `fields=` | 400 | Never silently treated as "all fields" |
| `fields=id,,status` | 400 | Empty CSV tokens caught |
| `fields=id,paymentToken` | 400 or matching concealment error | `paymentToken` never exposed |
| `expand=customer` | 200 with permitted customer preview | Restricted PII omitted |
| `expand=items.product` | 200 with items and product preview | Depth and parent expansion work |
| `expand=customer,items.product` | 200 with cost = 5 | Parent `items` not double-counted |
| `expand=items.product.supplier` | 400 | Depth exceeds limit |
| `expand=payments.card` | 400 | Relation outside allowlist |
| `limit=0` / `limit=51` | 400 | Bounds 1–50 enforced |
| `limit=abc` | 400 | Conversion exception maps cleanly |
| Missing / expired token | 401 per security contract | No sensitive data queried |
| Caller lacks permission for `fields` or `expand` | 403 or agreed concealment error | Leaks neither field names nor data |
| Order belongs to another tenant | Excluded from collection | Tenant/ACL predicates enforced |
| Another tenant's cursor | 400/403 per token policy | Token never crosses tenant boundary |
| Cursor mismatched with filter/sort | Rejected or reset per contract | Never mixes pages across queries |
| Expand across orders with thousands of items | Rejected/bounded per contract | Never silently truncates items |
| Missing optional relation | `null`/omitted per schema | Does not drop root collection item accidentally |

Do not assert only status codes; verify **exact JSON keys**, per-tenant isolation, row counts, and pagination logic.

### 13.2. Unit testing the query parser

JUnit 5 example testing `OrderReadShape` directly:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderReadShapeTest {

    @Test
    void addsMandatoryIdToSparseFields() {
        OrderReadShape shape =
                OrderReadShape.parse(
                        "status,totalAmount", null, 20, null);

        assertTrue(shape.fields().contains("id"));
        assertTrue(shape.fields().contains("status"));
        assertTrue(shape.fields().contains("totalAmount"));
        assertFalse(shape.fields().contains("createdAt"));
    }

    @Test
    void normalizesNestedExpansion() {
        OrderReadShape shape =
                OrderReadShape.parse(
                        "id", "customer,items.product", 20, null);

        assertTrue(shape.expands().contains("items"));
        assertTrue(shape.expands().contains("items.product"));
        assertTrue(shape.expands().contains("customer"));
    }

    @Test
    void rejectsForbiddenSelection() {
        assertThrows(InvalidQueryShapeException.class,
                () -> OrderReadShape.parse(
                        "id,paymentToken", null, 20, null));
    }

    @Test
    void rejectsDeepExpansion() {
        assertThrows(InvalidQueryShapeException.class,
                () -> OrderReadShape.parse(
                        "id", "items.product.supplier", 20, null));
    }

    @Test
    void rejectsOutOfRangeLimit() {
        assertThrows(InvalidQueryShapeException.class,
                () -> OrderReadShape.parse(
                        null, null, 51, null));
    }
}
~~~

Parser tests prove **allowlisting and normalized shapes** only; they do not prove returned data accuracy, query efficiency, or permissions. Pair them with integration tests and SQL statement-count assertions.

### 13.3. Testing with MockMvc

This fragment assumes MockMvc, security, and test data/`AuthorizedOrdersQuery` are wired:

~~~java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;

// Inside a test class with injected mockMvc:
@Test
void unknownExpansionReturns400() throws Exception {
    mockMvc.perform(get("/api/orders")
            .queryParam("fields", "id,status")
            .queryParam("expand", "payments.card"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.status").value(400))
        .andExpect(jsonPath("$.code")
                .value("INVALID_QUERY_SHAPE"));
}
~~~

When an endpoint requires authentication, supply valid principals/tokens via Spring Security test helpers; otherwise requests fail with 401 **before** reaching the parser. Test 401 behavior explicitly rather than weakening production security to ease 400 tests.

Higher-value data assertions:

- For a Tenant A caller, responses **never include Tenant B orders** under any `fields`/`expand`.
- In expanded `customer`, internal fields like `riskScore`, `phonePrivate`, and `passwordHash` **never appear**.
- When changing `fields`, JSON keys contain only permitted selections plus `id` and requested expansions.
- With `expand=items.product`, item ordering and historical snapshot quantities/prices are accurate.
- ETag/304 never returns stale representations when expanded `customer` mutates or permissions are revoked.
- `nextCursor` preserves filters/sorts/query context; root order counts per page stay unaffected by `items` joins.

### 13.4. Testing N+1 and cost bounds

An integration test against a real DB can seed 1, 10, 20, and 50 orders with varying item counts, run `expand=items.product`, and measure:

| Metric | What to inspect |
|---|---|
| SQL statement count | Does it grow linearly per order or per item? |
| Rows read | Do multi-collection JOINs multiply rows? |
| DB latency | Do queries slow down on large tenants or skewed distributions? |
| Endpoint p95/p99 | Does it meet SLO at `limit=50` with heavy expansion? |
| Serialized bytes | Do responses stay within payload budgets? |
| App CPU/memory | Does mapping/serialization spike abnormally? |
| Authorization correctness | Are cross-tenant relations blocked? |
| Cache behavior | Do shapes and tenants stay isolated? |

**Avoid brittle tests asserting "SQL count must equal 3"** across differing DB/ORM versions and legitimate query variations. Verify instead that statement count does not scale with N, total latency and rows read stay bounded, and data is accurate. Set regression thresholds from measured baselines.

### 13.5. Manual testing with curl

~~~bash
curl -i -G 'https://api.example.test/api/orders' \
  -H 'Authorization: Bearer <test-token>' \
  -H 'Accept: application/json' \
  --data-urlencode 'fields=id,status,totalAmount' \
  --data-urlencode 'expand=customer,items.product' \
  --data-urlencode 'limit=20'
~~~

Use **-G** with **--data-urlencode** to pass properly encoded parameters in the query string. Tokens, URLs, and data above are illustrative; test only against authorized environments. Never share logs containing `Authorization` headers or personal data.

## 14. Engineering evaluation for large relationship expansions

### 14.1. Bounding processing time

Even syntactically valid requests can overwhelm runtime when a tenant has huge orders/items. Combine:

- Per-caller/tenant quotas or rate limits.
- Max root collection limit.
- Per-relation item caps; paginate child endpoints when large.
- Appropriate timeouts and query budgets.
- Shape-based query cost estimation paired with query-plan metrics.
- Payload size limits, concurrency caps, and backpressure under load.

**Never count HTTP 200 as a quality success** if requests take tens of seconds and starve the DB. Keep responses within SLO without degrading other callers.

### 14.2. Bounding query length and parameter counts

Long query strings listing hundreds of fields or relations can be rejected by reverse proxies before reaching Spring. Set and document explicit bounds rather than assuming clients/gateways support infinite URIs.

Never abuse GET request bodies to dodge URI limits; GET body semantics and interoperability across intermediaries are non-standard. For rich query expressions, use a dedicated search resource or endpoint with an explicit contract.

### 14.3. When to build read models or specialized endpoints?

If a dashboard needs 20 aggregates, multi-source data, and huge nested collections, cramming everything into `expand` creates an unmanageable API. Alternatives:

- Build a **read model** tuned for reporting, publishing sync lag explicitly.
- Provide a dedicated composite endpoint for a stable, high-frequency use case.
- Link to independently paginated, cacheable child endpoints.
- Separate query paths from transactional write paths when workload and architecture justify CQRS.

You do not need a bespoke endpoint per UI screen. Choose based on frequency, contract stability, performance demands, and operational simplicity.

### 14.4. Considering GraphQL—without dodging query governance

GraphQL offers flexible shape selection, yet still demands **schema authorization, query complexity limits, depth caps, batching (DataLoader), caching, rate limits, and observability**. A bounded `fields`/`expand` REST API often satisfies common needs with simpler operations. Never adopt GraphQL merely to avoid designing relation allowlists or solving N+1.

## 15. Observability and operating query-shape endpoints

In production, monitor:

| Metric or log | Purpose |
|---|---|
| Request counts by route and error code | Catch 400s from invalid client `fields`/`expand` |
| Top canonicalized query shapes | Identify popular shapes to optimize or cache |
| p50/p95/p99 by shape cost bucket | Detect heavy expansions threatening SLOs |
| SQL counts, rows scanned, DB waits | Catch N+1, Cartesian explosions, missing indexes |
| Response bytes and serialization time | Measure nested-collection payload impact |
| 401/403/404 and policy denials | Spot unauthorized probes and enumeration |
| Invalid/expired cursors | Detect compatibility bugs or stale client tokens |
| Cache hit/miss by variant | Evaluate fragmentation and stale-cache risks |
| Cost per request / per tenant | Pinpoint shapes driving disproportionate load |

Log **canonicalized `fields`/`expand` lists** or classified shape codes—never raw queries carrying PII, sensitive cursors, or secrets. Keep user IDs, raw cursors, and unique request IDs out of high-cardinality metric labels.

One useful metric is **heavy expansions whose embedded fields clients never consume**; since servers cannot observe UI rendering directly, measure that only via authorized client telemetry or business-flow analysis.

### 15.1. Troubleshooting an N+1 incident

1. Locate routes with spiking p99 or query counts scaling with page size.
2. Inspect distributed traces for a request using a specific `expand`.
3. Count SQL statements, rows, durations, and waits; inspect query plans.
4. Identify where mappers/serializers touch lazy relationships.
5. Switch to batch loading or tuned projections while preserving scope/ACL and root pagination.
6. Re-benchmark under identical workload, dataset, and shape; compare latency, DB load, and correctness.
7. Add regression tests and alerting metrics.

Never "fix" N+1 by flipping every relationship to unbounded **EAGER** loading. That forces non-expanding requests to load huge graphs and introduces new bottlenecks.

## 16. Practice exercises

### Exercise 1 — Selecting fieldsets

An API publishes root fields `id`, `status`, `totalAmount`, `createdAt`; `id` is always returned. Write the URL to fetch 10 orders containing only `id` and `status` with no expanded relations.

**Hint:** `GET /api/orders?fields=id,status&limit=10`. Under this contract, `fields=status&limit=10` also includes `id` automatically. Expect neither `createdAt` nor `customer`.

### Exercise 2 — Normalizing expansions

A user sends `expand=items,items.product,customer`. Using our cost table, is the request valid and what is its cost?

**Answer:** Valid in this example: `items.product` implies `items`, costing 4 points for `items.product` plus 1 point for `customer` → 5 points total, not `2 + 4 + 1 = 7`. Runtime guardrails like fan-out and response-size caps still apply.

### Exercise 3 — Detecting N+1 risks

A page returns 50 orders, each having 12 items. The ORM executes 1 SQL for orders, 50 SQLs for items per order, and 600 SQLs for products per item.

**Question:** What are the cause, impact, and remediation?

**Hint:** Two-level N+1. Paginate the 50 orders first, batch-query items by order IDs, batch-query products by product IDs, assemble by ID, enforce permissions, and benchmark SQL count and latency before/after. If many items share products, deduplicating product IDs into a lookup map eliminates redundant reads.

### Exercise 4 — Fields and authorization

A Tenant A caller with `orders.read` sends `fields=id,internalNotes&expand=customer`. `internalNotes` is internal; `customer` holds PII. Should the server return them if the SQL query fetched them?

**Answer:** No. `fields` never grants permission. `internalNotes` is outside the allowlist and rejected; `customer` embeds only its public DTO under proper ACL/scope. Queries must enforce tenant filters and never serialize raw entities directly.

### Exercise 5 — Paginating with one-to-many JOINs

A SQL query JOINs `orders` and `items`, then applies `LIMIT 20`, returning only three distinct orders because each has multiple items.

**Question:** Does the API honor `limit=20` orders?

**Answer:** No. `LIMIT 20` capped joined rows rather than 20 root orders. Paginate root orders first under deterministic sort/cursor, then batch-load items/products for that page.

### Exercise 6 — ETags on expanded representations

A client cached `GET /api/orders?fields=id,status&expand=customer` with an ETag derived solely from `order.version`. The customer updates `displayName` while `order.version` stays unchanged.

**Question:** Is returning 304 safe?

**Answer:** No. The expanded representation changed; validators must cover all data and permissions shaping the representation, or caches must invalidate properly. Relying only on `order.version` produces false 304s.

### Exercise 7 — Handling oversized relations

An order has 50,000 line items while the API supports `limit=50` orders and `expand=items`. The server plans to silently cap items at 100 rows without telling the client.

**Question:** Is this acceptable, and what should replace it?

**Hint:** Wrong, because clients may assume they got all items. Reject the expansion, expose a paginated `/api/orders/{id}/items` endpoint, or return explicit `hasMore`/`next` links per contract. Root `limit=50` does not bound nested collections safely.

### Exercise 8 — Designing client policies

Two clients hit the same route: mobile needs only `id`/`status`, while admin web needs `customer`/`items`. Propose caching, limits, and performance monitoring.

**Hint:** Use targeted fieldsets/expansions, block sensitive relations, apply `no-store` for private orders, cap limits and fan-out. Track p95/p99 and DB query counts by shape cost bucket; if admin workloads routinely pull heavy trees, consider a dedicated endpoint or read model.

## 17. Pre-release design checklist

- [ ] Defined selectable root scalar fields and the default field set?
- [ ] Documented whether `id` is mandatory and auto-included?
- [ ] Defined relation allowlist, nested defaults, `expand` syntax, and max depth?
- [ ] Set `limit`, fan-out/payload caps, and expansion cost budget?
- [ ] Enforced consistent handling for unsupported fields, blank params, duplicates, and bad syntax?
- [ ] Prevented raw `fields`/`expand` strings from entering SQL, reflection, or unchecked entity serialization?
- [ ] Enforced resource-, field-, relationship-, and tenant/ACL-level permissions?
- [ ] Blocked PII or payment relations from embedding just because clients requested them?
- [ ] Paginated root resources before batch-loading one-to-many relations?
- [ ] Measured N+1, SQL counts, rows read, DB latency, and response bytes under deep expansion?
- [ ] Distinguished order-time snapshots from live catalog/customer records?
- [ ] Defined explicit behavior for optional, deleted, or unauthorized relations?
- [ ] Bound cursors to filters/sort/query context with scope validation and expiration?
- [ ] Partitioned caches/ETags by `fields`/`expand` and current permissions?
- [ ] Prevented silent truncation of nested collections; exposed status and continuation links if bounded?
- [ ] Documented query params, bounds, error codes, and schemas in OpenAPI?
- [ ] Added parser unit tests, MockMvc, integration/contract tests, security tests, and performance regression tests?
- [ ] Instrumented metrics spotting heavy query shapes without logging PII/cursors in labels?

## 18. Conclusion

**Sparse field selection** lets clients retrieve only the fields they need; **controlled relationship expansion** embeds bounded related data to reduce API round-trips. Both add value only when paired with stable contracts governing **permitted fields, permitted relations, depth, item caps, cost budgets, pagination, and caching**.

In REST APIs, `fields` and `expand` **never replace authorization** and must never turn collection queries into dumping full ORM graphs. Start from the caller's authorized record set, paginate the root, batch-load relations, map to public DTOs, enforce cost bounds, and measure performance. Paired with Java/Spring, OpenAPI, contract tests, and telemetry, this design balances **client flexibility with system reliability, security, and performance**.

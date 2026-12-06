# Identifying URI Designs That Couple Callers to Internal Structure

## 1. Why can an API path become a long-term liability?

Suppose a sales system publishes the API:

```http
GET /api/mysql/order_tbl/5831?join=order_item_tbl HTTP/1.1
Host: sales.example.test
Accept: application/json
```

Initially this endpoint works. Later, however, the provider renames table `order_tbl` to `orders`, splits line items to another service, or replaces MySQL with a different database engine. **Should every partner app have to update its URLs?** If so, the API contract has accidentally turned an internal implementation decision into something callers must understand and maintain.

A more durable design is:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: sales.example.test
Accept: application/json
```

Here the API publishes an **order resource** and a stable business identifier. The server is free to read one table, multiple tables, call multiple services, or assemble aggregated data. Callers rely solely on the observable contract: method, URI, order identification, schema, semantics, and errors.

That is the core theme of the **Resource Modeling and URI Design** chapter: **distinguishing public structure carrying business meaning from internal details that should never become client dependencies**.

### 1.1. What does coupling to internal structure mean?

A URI design creates a **leaky abstraction** when it forces clients to know or assume details that the provider wants freedom to change independently. For example:

- Table names, primary keys, column names, or stored procedure names.
- Class/controller names, method names in code, packages, or frameworks.
- Microservice names, pods, deployment hosts, database shards, or clusters.
- Directory layouts, physical file paths, or internal application build numbers.
- Parent-child structures true only for today's storage layout, not stable business semantics.
- Record ordering in storage or technical offsets treated by clients as durable identifiers.

Not every URI containing `internal` or multiple levels is automatically wrong. A better question is:

> **If the provider changes an implementation detail while preserving business capability, are clients forced to change their URIs or how they interpret URIs?**

If the answer is frequently "yes", examine how tightly the contract couples to internal structure.

## 2. Public contracts differ from implementation models

A resource-oriented API typically publishes **identity**, **relationships**, **representations**, and **supported operations**. All must align with vocabulary API consumers understand, not necessarily with backend tables or functions.

| Aspect | Can be part of public contract | Should remain internal choice |
| --- | --- | --- |
| Object | Order `/orders/{orderId}` | How many tables or services store the order |
| Identity | `orderId` is a published stable code | Database primary key, insert order, shard holding data |
| Relationships | An order has shipments `/orders/{id}/shipments` | Table join mechanics or event stream layout |
| Status | `CONFIRMED`, `CANCELLED` and clear meanings | Code enum names, status columns, handler classes |
| Communication | HTTPS, HTTP methods, schemas, error codes | Framework route/controller, server/process handling request |
| Permissions | Client reads only authorized account's orders | Database partitioning or internal caching |
| Committed performance | Pagination, limits, latency if SLA exists | Indexes, query plans, batching, cache implementation |

A "clean" URI alone does not guarantee full decoupling: if `/orders/5831` looks stable yet `5831` is a physical ID reassigned during data migrations, clients still depend on storage. Conversely, a technical code can be safely published if the provider commits to **preserving its stability and identifier namespace** across internal changes.

### 2.1. Business names do not mean a single URL shape

The following can all be valid API options depending on the contract:

```text
GET /v1/orders/ORD-5831
GET /v1/orders?externalOrderId=SHOP-5831
GET /v1/accounts/ACC-42/orders
```

The first identifies an order; the second looks up by attribute; the third lists orders belonging to an account within a **business context**. There is no need to force the entire API into one URL shape. The question is whether clients rely on guaranteed **identifiers, filters, permissions, and relationships**, or are simply learning how the backend queries its data.

## 3. Signs that URIs expose storage structure

### 3.1. Putting table names, columns, and SQL operations into paths

Risky examples:

```text
GET /api/tables/order_header/5831
GET /api/order_header/5831/join/order_details
GET /api/sql/select?table=orders&where=customer_id:91
POST /api/stored-procedures/sp_create_order
```

Callers must know which tables hold data, which table is the "header table", and how data joins. When the database is normalized, columns are renamed, or data moves to another service, the API surface tends to shift with it.

Contract-oriented modeling:

```text
GET  /v1/orders/ORD-5831
GET  /v1/orders/ORD-5831/items
POST /v1/orders
```

Clients care about an order and its line items; **this does not require the server to store them in the same database**. Separate contract clauses still define creation, listing, authorization, error handling, and schemas.

**Note:** database admin APIs, specialized query services, or DBA tools *may* intentionally expose tables and SQL because that is the API's actual domain. Risk arises when those details leak into an **order integration API** where consumers need none of them.

### 3.2. Exposing database primary keys as unguaranteed identifiers

Example:

```text
GET /v1/orders/5831
```

You cannot conclude this URI is wrong merely because the ID is numeric. The issue is **what the number 5831 means in the contract**. If it is a table primary key that gets reassigned on migration or can collide across two tenants, clients storing long-term paths will fail or resolve wrong records.

The design must publish rules such as:

- Within what scope is `orderId` unique: entire API, per-tenant, or per-partner?
- Does the ID remain stable across the resource lifecycle and across storage migrations?
- Can the ID be reused after resource deletion?
- If clients have their own `clientOrderId`, how does the API map it to the server ID?
- Does the old URI remain accessible if the resource moves regions, services, or changes internal keys?

You can use public codes like `ORD-5831`, UUIDs, ULIDs, or another opaque identifier; **there is no universal mandate that every URI must use UUIDs**. Whichever style is chosen, explain its semantics, stability, and compatibility.

### 3.3. Using URIs like physical file paths

Example:

```text
GET /api/files/var/data/archive/2026/11/ORD-5831.json
GET /uploads/s3-bucket-prod-a/tenant91/invoices/883.pdf
```

If an object is published for long-term lookup, this naming forces clients to know folder layouts or bucket names. When files move storage locations, paths easily break.

For an **invoice resource**, consider:

```text
GET /v1/invoices/INV-883
GET /v1/invoices/INV-883/document
```

The service can return file contents or issue a time-limited download URL depending on needs and permissions. A **signed URL** to object storage is appropriate when its purpose is **temporary download authorization**, not a durable identifying URI. Clearly distinguish expiring URLs from the official invoice link.

## 4. Signs that URIs expose code and deployment structure

### 4.1. Controller, class, method, or framework names

Example:

```text
POST /api/OrderController/ConfirmOrderAction
GET  /api/com.company.orders.OrderService/getOrderById
POST /api/v2/OrderManagementBean/doCancel
```

If the provider switches frameworks, renames classes, changes controller patterns, or splits methods into multiple steps, clients have no business reason to care about those changes.

Instead publish:

```text
GET  /v1/orders/{orderId}
POST /v1/orders/{orderId}:confirm
POST /v1/orders/{orderId}:cancel
```

URIs containing verbs **are not automatically design errors**. A business action like "confirm order" may need its own contract for preconditions, side effects, and retries. What to avoid is **leaking implementation function names** like `doConfirmV3Internal` instead of naming stable business capabilities.

### 4.2. Microservice, pod, host, or deployment version names

Risky examples:

```text
https://orders-service-v4-pod-07.internal.example.test/order/5831
https://cluster-b-east.example.test/shard-12/orders/5831
/api/services/orders-service-2026-11-27/orders/5831
```

Coupling clients directly to pod names, shards, or container locations hinders scaling or region moves. During scaling, failover, or architecture shifts, the backend is forced either to preserve legacy technical routes or update every consumer.

A public interface can use:

```text
https://api.example.test/v1/orders/ORD-5831
```

Behind it, a gateway, router, or service layer coordinates internally:

```mermaid
flowchart LR
    C["Consumer"] -->|"GET /v1/orders/ORD-5831"| A["Public API"]
    A --> R["Internal router"]
    R --> S1["Orders Service"]
    R --> S2["Another Orders Service"]
    S1 --> DB1[("Data store A")]
    S2 --> DB2[("Data store B")]
    Note["Clients need not know shard / pod / cluster"]
    R -.-> Note
```

**Not every deployment boundary must be hidden unconditionally.** An API with jurisdictional data-residency requirements may need region-specific endpoints. When "region" is a **data/latency/residency commitment** rather than merely where servers sit today, exposing region can carry real business meaning. Distinguish a contractual `region` from a technical `shard-12`.

### 4.3. Embedding internal rollout variants instead of contract versions

Example:

```text
/api/orders/new-implementation-2/5831
/api/orders/blue-deployment/5831
/api/orders/java17/5831
```

These paths expose rollout mechanics or runtime stacks. Once `blue-deployment` disappears after a release, consumers storing that path break.

A public version like `/v1/orders/{id}` makes sense if the organization selects **path-based versioning**. Yet `v1` must represent **the API compatibility commitment**, not an internal service, class, or container build number.

## 5. Signs of path nesting mirroring internal trees instead of business relationships

Nested paths are not wrong. They are useful when a child resource has meaning only within a parent resource's scope:

```text
/v1/orders/ORD-5831/items/ITEM-2
```

A line item typically belongs to exactly one order; `orderId` provides meaningful context, while `itemId` may be unique only within the order.

Now examine:

```text
/v1/customers/CUS-91/accounts/ACC-42/orders/ORD-5831/warehouses/WH-1/shipments/SHP-77
```

This path may simply copy **a join chain or service call chain**. If an order switches owning accounts, orders merge, or a shipment moves warehouses, must **the same shipment's** URL change? If the resource remains `SHP-77` yet its URI changes with storage location or mutable relationships, it cannot serve as a stable identifier.

You can separate:

```text
GET /v1/shipments/SHP-77
GET /v1/orders/ORD-5831/shipments
GET /v1/warehouses/WH-1/shipments
```

Here:

- `/shipments/SHP-77` is the **canonical URI** of a shipment with its own identity.
- `/orders/ORD-5831/shipments` is a **relationship collection** scoped by order.
- `/warehouses/WH-1/shipments` is a **warehouse-context collection**, if needed by the business and permitted.

You do not need to publish all three if clients do not need them. The goal is decoupling **durable shipment identity** from mutable relationships.

### 5.1. Checklist for evaluating a nested URI

1. If the parent tier is removed, does the child still have an independent identity and lifecycle?
2. Is the parent-child relationship **always true in business terms**, or true only because they currently share a table/service?
3. If the parent renames, changes management ownership, or re-partitions, must the child URI change?
4. Do callers actually need to supply every parent tier for authorization or resource resolution?
5. Is there one canonical URI for the child, or do multiple URLs accidentally identify it without convention?
6. Are permissions to list a collection under a parent identical to permissions to read each child resource?

If the child genuinely depends on the parent, a nested URI can fit well. If it is merely a reference relationship, consider keeping the resource standalone and exposing context-based listing endpoints.

## 6. Cases to distinguish: business context vs. infrastructure detail

Some information looks like internal structure yet is **a real part of the business domain**.

| URI component | When it can be a valid contract element | When it may be an internal leak |
| --- | --- | --- |
| `tenantId` | Tenant is a published identity/authorization scope, IDs unique within tenant | Tenant merely maps to a database or shard name clients should not know |
| `region` | Data must reside in a chosen region for compliance or SLA | "Region" is just a temporary cluster; may change with no business impact |
| `accountId` | Account is a business entity clients act upon | Account ID is actually a DB schema name |
| `version` | `v1` is a supported contract with compatibility policies | `v1` increments weekly with internal builds or releases |
| `warehouseId` | Callers must select a physical warehouse for fulfillment/pickup | Warehouse is only for internal routing with no caller choice |
| `itemId` in `/orders/{id}/items/{itemId}` | Item is identifiable only within the order scope | Item has a global ID, yet API forces routing through mutable relation chains |

**"Named in business terms"** is a strong hint, not an absolute test. Confirm with API consumers: do they genuinely understand and use this concept as part of the contract, or did the backend team merely instruct them how to fill it in to make calls work?

## 7. Migrating from internal-coupled URIs to stable URIs

Suppose a warehouse service previously published:

```text
GET /api/inventory-db/stock_rows/928731?warehouse_table=wh_east
```

Clients had to know `stock_rows`, `wh_east`, and the table key. Meanwhile, the real need is **checking available stock of a SKU at a specific business warehouse**.

### 7.1. Define public concepts before changing URLs

Provider and consumers must clarify:

- Is the client asking for **available stock**, **physical stock**, or **available-to-promise**? These numbers can differ.
- Are `sku` and `warehouseId` meaningful business identifiers to clients or merely storage keys?
- Which point-in-time snapshot does the API read, and is data freshness guaranteed?
- Does reading inventory grant a stock reservation? **No**, unless explicitly designed in the contract.
- If the SKU or warehouse does not exist, or the caller lacks access to the warehouse, which HTTP responses and error codes apply?

A design aligned with public semantics could be:

```http
GET /v1/warehouses/WH-HCM-01/inventory/SKU-1024 HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-1024",
  "warehouseId": "WH-HCM-01",
  "availableQuantity": 18,
  "unit": "item",
  "asOf": "2026-11-27T09:30:00Z"
}
```

Here `WH-HCM-01` is a **business warehouse** consumers recognize and are authorized to access. If the app only needs total stock regardless of warehouse, forcing clients to pick `warehouseId` may still be an unnecessary internal detail. In that case, another URI fits better:

```text
GET /v1/products/SKU-1024/availability
```

**No single URI is optimal for every situation.** Contracts must start from business questions, not from existing database tables.

### 7.2. Separating the public API layer from internal routing and data

```mermaid
flowchart TD
    A["Client: GET /v1/products/{sku}/availability"] --> B["API/contract boundary"]
    B --> C["Auth + permissions + business rules"]
    C --> D{"Select internal data source"}
    D --> E["Data store / shard A"]
    D --> F["Data store / shard B"]
    D --> G["Another inventory service"]
    E --> H["Normalize result per contract"]
    F --> H
    G --> H
    H --> I["Stable response: availableQuantity, unit, asOf"]
```

This acts as an **anti-corruption layer against internal model leakage**. The provider is responsible for translating between public identifiers/semantics and internal keys or structures. Clients do not need to know which shard holds data; changing indexes, databases, or sourcing algorithms does not force URL or schema changes.

This separation has costs: ID translation, routing, observability, and performance control. Not every system needs a separate gateway; the contract boundary can live inside the service itself as long as boundaries are preserved.

### 7.3. Clarify commitments beyond URI structure

URLs cannot convey the entire contract. The API must still publish:

| Area | Example commitment to describe |
| --- | --- |
| Identity | `sku` and `warehouseId` stability, uniqueness scope; clients must not parse IDs |
| Data | `availableQuantity` is available unit count, not carton count |
| HTTP | `GET` is read-only; `404`, `403`, `429`, `503` per case |
| Security | Valid token and permission to read stock at the relevant warehouse |
| Reliability | Timeouts do not mutate data; infra errors distinguished from "out of stock" |
| Performance | Pagination when listing many SKUs, rate limits, and freshness guarantees if any |
| Compatibility | Support policy for legacy URIs, schema changes, and versions |

A new URI with great business naming still breaks contracts if the response changes the meaning of `availableQuantity`. Reducing internal coupling must go hand-in-hand with **syntactic, semantic, and behavioral stability**.

## 8. Identifying coupling through client behavior

Not every coupling appears in URI syntax. Some assumptions are inferred by clients from URLs or returned codes:

| Consumer assumption | Why dangerous | Better contract direction |
| --- | --- | --- |
| `/orders/1001` implies order `1002` exists | Sequential IDs are allocation details, not list semantics | Provide collection/filter/pagination APIs |
| `/shard-5/...` means data always lives on shard 5 | System may reshard | Keep public URIs; route internally |
| `/customers/{id}/orders/{id}` is the sole path to an order | Ownership can change; canonical URI may differ | Publish canonical URI and relationship endpoints |
| Calls to `/api/v2/...` are always faster than `/v1` | Interface version is not a performance SLA | Publish SLOs if any, measure and verify |
| Every link from server shares origin and safely takes bearer tokens | Links may point to other origins | Verify origins, link-following policies, never leak secrets |
| 4-character ID prefix is a data center code | Internal structure codes can change | Treat IDs as opaque strings; expose semantic fields if region is business data |
| Changing `status` changes the URI | URIs need not embed state | Use durable IDs and published `status` fields |

### 8.1. URIs containing mutable state or location

Example:

```text
/v1/orders/pending/ORD-5831
/v1/orders/completed/ORD-5831
```

If the same order transitions from `pending` to `completed`, the URI may shift. This is not necessarily wrong if those two URIs represent **two status-based collections**, yet it is risky when clients store them as the order's sole identity.

A clearer model:

```text
GET /v1/orders/ORD-5831
GET /v1/orders?status=PENDING
GET /v1/orders?status=COMPLETED
```

The order's canonical URI does not change with status; collections and filters represent result sets **varying over time**. Clients must not treat `nextCursor` or list positions as order IDs.

### 8.2. URIs carrying environment info must serve a public purpose

Having `https://api.staging.example.test` and `https://api.example.test` for **two distinct integration environments** is normal. However, public paths like `/api/deployment-20261127/...` should not change on every deployment if consumers expect stable URLs.

Clients should receive environment base URLs via configuration, rather than reading pod names or internal hosts from responses. If the API returns absolute links, ensure links match the environment and security policy, avoiding leaking internal hostnames to partners.

## 9. Authorization and security: hiding details does not replace permission checks

A URI containing a database key does not automatically create a vulnerability; a URI with an unguessable UUID is not automatically secure. The core security issue is **whether the server checks that the caller is permitted to read/edit that exact resource**.

Example request:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: sales.example.test
Authorization: Bearer <access-token>
```

The server must verify caller identity, order read permission, and caller relationship to `ORD-5831`. Never allow reads merely because a token is valid or the ID syntax passes. Nested APIs like `/accounts/ACC-42/orders/ORD-5831` must also verify **the order actually belongs to the specified account**; querying solely by child ID while ignoring parent ID creates BOLA/IDOR vulnerabilities.

Risks tied directly to internal leaks:

- Endpoints exposing table, query, or column names may inadvertently allow consumers to infer or manipulate query structures.
- IDs encoding `tenantId`/`shard` leak architectural details; never treat ID format as a secret protecting the system.
- Error responses must not expose raw SQL, DB names, file paths, or stack traces to "explain bad URLs".
- URIs containing secrets, access tokens, or personal info risk appearing in logs, access history, and shared links; **HTTPS protects in transit yet does not hide them at endpoints**.
- Absolute links supplied by third parties require destination-validation policies to prevent SSRF or leaking credentials to untrusted domains.

**Security does not come from obscure URIs**, but from explicit access boundaries, authentication, authorization, validation, data minimization, and operational controls.

## 10. Impact on integration performance and reliability

Decoupling URIs from the backend does not eliminate processing costs. A public endpoint like `/v1/orders/{id}` may aggregate multiple services, increasing timeout and dependency failure risks if designed carelessly.

### 10.1. Avoid forcing clients to call along internal join schemas

Suppose an old design forced clients to:

1. Call `/api/order_tbl/5831` to get `customer_pk`.
2. Call `/api/customer_tbl/91` to get customer name.
3. Call `/api/order_item_tbl?order_pk=5831` to get line items.
4. Call `/api/warehouse_tbl?item_pk=...` to infer delivery status.

Clients must understand join schemas and perform multiple requests. Whenever backend data models change, clients must rewrite their call flows.

A clearer contract can offer `GET /v1/orders/{id}` with **an appropriate summary representation**, plus links to related collections. Still, never embed unbounded data: apply pagination, bounded field/`include` options, and clear freshness definitions.

### 10.2. Stable public APIs must handle infrastructure failures

If a data store resharding temporarily fails, clients should receive **API contract errors** (e.g., proper HTTP codes and stable error codes), not `shard-12-not-found` messages or stack traces. The provider owns rerouting, monitoring, and permission protection.

For write operations, the risk is higher: a client timeout on `POST /orders` does not prove the order was not created. Stable URIs alone do not solve retries. Design idempotency keys or result lookup mechanisms, timeouts, backoff, and consistency rules. **URI abstraction decoupling** and **behavioral commitments** are complementary parts of a reliable API.

### 10.3. Caching considerations when multiple paths reach one resource

If an order has both:

```text
/v1/orders/ORD-5831
/v1/customers/CUS-91/orders/ORD-5831
```

clients and proxies may treat them as **two distinct cache keys**. If both access the same object, the provider must document the relationship between URIs and appropriate cache/invalidation or redirect strategies. Prefer one **canonical URI** for order identity and use per-customer collections to list references, rather than creating redundant detail endpoints.

ETags, `Cache-Control`, `If-Match` preconditions, and updates to related data must be evaluated per resource. Never assume an order's ETag automatically guards representations of customers, shipments, and line items.

## 11. Changing URIs changes the contract: safe migration strategies

If an API already published `/api/order_tbl/{id}`, even with an awkward shape, **clients may already rely on it**. Never arbitrarily rename endpoints just because a new design looks cleaner. Manage it as a potentially breaking compatibility change.

### 11.1. Before changing

1. **Map consumers:** who calls the old endpoint, how often, and are there rarely updated applications? Avoid relying solely on logs if logs omit some callers.
2. **Finalize business meaning:** how do old IDs map to new IDs, which fields keep/change semantics, which resources moved or merged?
3. **Check permissions and limits:** do new endpoints differ in tokens, scopes, rate limits, timeouts, or data freshness?
4. **Publish migration plan:** parallel old and new endpoints, start/sunset dates, ID conversion methods, or how clients discover new links.
5. **Test compatibility:** test key consumers against the new endpoint; verify errors, retries, caching, and write operations.

### 11.2. Redirects are not magic

For `GET` reads, redirects like `301` or `308` can help migrate URIs depending on clients, caches, and auth handling. However:

- Clients may not follow redirects automatically or may cap redirect hops.
- Redirecting to **another origin** demands extreme care with `Authorization` and cookies; never auto-forward credentials to untrusted targets.
- `301`/`302` historically caused some clients to switch `POST` to `GET`; `307`/`308` preserve methods on automatic redirects, yet client behavior and body-resending safety still require testing.
- For order-creation/state-change requests, clients auto-replaying at the new target can cause duplicate side effects without idempotency guarantees.
- Migrating URIs involves more than redirects; data types, ID meanings, permissions, and error codes must also remain compatible.

A generally safer strategy for widely used APIs is **maintaining a compatibility adapter** at the old endpoint for a transition period while offering the new endpoint and migration guides. Retire the old path later per announced policy and verification.

### 11.3. Check for "implicit" dependencies too

Even if a new endpoint returns identical JSON, clients might be:

- Slicing paths to extract `order_pk` or shard names.
- Building URLs using `basePath + tableName + primaryKey`.
- Storing absolute URLs for future access.
- Ignoring server links and hardcoding parent-child paths.
- Allowing only the old hostname in firewalls, proxies, or CORS configs.
- Assuming ID ordering and pagination match old database query behavior.

When such assumptions surface, document them in a **migration impact matrix**, with alternatives: public IDs, link relations, collection endpoints, old-to-new ID maps, or host configuration guides.

## 12. Pre-publication URI review checklist

Evaluate each URI with these questions:

| Review question | Warning sign | Suggested action |
| --- | --- | --- |
| Do API consumers understand path nouns in business terms? | `tbl`, `bean`, `stored-proc`, `shard` | Name after public resources/capabilities |
| Would changing the database force URI changes? | Table names, physical keys in path | Separate IDs and internal routing |
| Would scaling/moving pods/regions force client host/path changes? | Hosts tied to pods, clusters, shards | Publish stable endpoints; route server-side |
| Does changing state or relationships change the resource's URI? | `/orders/pending/{id}` used as ID | Consider canonical URIs and collection filters |
| Are IDs uniquely scoped, stable, and free of out-of-contract parsing? | Clients read IDs as timestamps, shards, or order | Publish opaque IDs and separate semantic fields |
| Do nested paths express long-term business relationships? | Parent tier is just a join table or topology | Split independent resources and relationship endpoints |
| Must clients guess links from route names? | Assembling URLs by unpublished conventions | Publish links or stable routing conventions |
| Are permissions checked per resource and parent-child relation? | Checking only token or child ID | Enforce object-level authorization |
| Can the API scale without teaching clients new architecture? | New microservice = new physical route | Keep contract boundaries, manage versions |
| Is there a way to measure and migrate legacy consumers? | Silently changing paths | Versioning, notices, testing, and support windows |

**Rule of thumb:** do not ask "is the URI short?" first; ask "does this URI represent a **durable public concept** while leaving internal change freedom to the provider?".

## 13. Exercises: spotting leaks and redesigning

### Scenario A: Payment API

A company publishes:

```text
POST /api/payment-service/PaymentV2Bean/insertTransaction
GET  /api/payment-db/transaction_row/{rowId}
```

Identify:

1. Which words leak class, service, or table structures?
2. Do callers really need the ability to **create payment requests** and **look up payment status**, or know `PaymentV2Bean`?
3. Can `POST /v1/payments` and `GET /v1/payments/{paymentId}` be designed? When should a **payment attempt** or **payment operation** with its own ID be added?
4. What must be published about retry/idempotency, permissions, and async states when changing URIs?

Hint: replace `insertTransaction` with the business capability **create/execute payment**, while never treating `201` or `202` as "money collected" if the contract only confirms acceptance for processing.

### Scenario B: E-learning API

Current API:

```text
GET /api/courses-db/course_tbl/71/lesson_tbl/9
GET /api/courses-db/course_tbl/71/lesson_tbl/9/content_file_3
```

Distinguish:

- Is `lessonId = 9` unique only within course `71` or globally unique?
- Can a lesson be moved to another course?
- Is `content_file_3` an official versioned content representation or just a physical file in storage?

If lessons only make sense inside a course, `/v1/courses/{courseId}/lessons/{lessonId}` can fit. If lessons have independent identities and are reused across courses, consider `/v1/lessons/{lessonId}` as the canonical URI and `/v1/courses/{courseId}/lessons` as a relationship collection. Content can be accessed via `/lessons/{lessonId}/content` without leaking storage.

### Scenario C: Multi-region shipping API

Legacy API:

```text
GET https://cluster-hcm-3.example.test/shard-8/shipments/SHP-9027
```

Partners store this URL in their databases. Operations plans to reshard and move containers.

Propose:

1. Public URI/hostname independent of clusters, pods, and shards.
2. How partners distinguish **legally meaningful data regions** from **technical deployment regions** if needed.
3. Options for legacy stored URLs: compatibility routing, new links, notice and sunset plan.
4. Tests for permissions, errors, latency, redirects, and accessibility post-migration.

There is no single one-line solution: plans must fit committed stability levels, consumer counts, data sensitivity, and existing infrastructure. What matters is **not turning provider release schedules or topology changes into forced contract changes when business capabilities have not changed**.

## 14. Summary

A URI couples clients to internal structure when it exposes table names, unstable physical keys, controller names, implementation methods, clusters, shards, storage files, or relationships that exist solely due to current data layout. The reliable warning sign is not URI length or having verbs, but **change coupling**: does changing the backend while preserving business logic force clients to change how they call the API?

Durable design targets **resources and business capabilities with clear identity, semantics, and lifecycles**; using nested URIs for real containment, stable public IDs for references, and links/collections when clients need discovery or relationship listings. Those choices must accompany HTTP contracts, authorization, error handling, performance, retries, and compatibility policies.

**The goal is not hiding every technical detail at all costs**, but preserving contract boundaries so providers can improve implementations while consumers continue integrating accurately and safely.

# Verifying Optimizations Preserve Semantics, Security, and Consistency

## 1. Faster Yet Wrong Is Not a Successful Optimization

A REST API currently returns orders in 180 ms (p95). The team adds a Redis cache, a narrow column projection, and read-replica routing. p95 drops to 35 ms and performance dashboards turn green. Yet one user receives another tenant's cached order, a successful PATCH is followed by a GET returning the old version, or `GET /v1/orders/{id}` accidentally returns `200` for an unauthorized order instead of a neutral `404`. **Fast response times never compensate for broken contracts, data leaks, or business inconsistency.**

~~~mermaid
flowchart LR
    A["Optimization: cache / DB / async / batching"] --> B["Measure p95, throughput, resources"]
    A --> C["Verify HTTP contract"]
    A --> D["Verify object/field authorization"]
    A --> E["Verify versions, transactions, replays"]
    B --> F{"All criteria pass?"}
    C --> F
    D --> F
    E --> F
    F -->|Yes| G["Canary → rollout within error budget"]
    F -->|No| H["Rollback / fix optimization"]
~~~

This lesson belongs to the **Performance** chapter of the **INTEGRATION_API_REST** module. You have already covered resources/URIs, HTTP methods and status codes, pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and Java/Spring testing. The focus here is **proving that an optimization preserves mandatory behaviors**, not merely measuring RPS.

**After this lesson**, you will be able to catalog invariants before optimizing, design baseline-vs-candidate comparisons, verify auth/permissions and freshness across caches and replicas, test transactions and retries under concurrency, run Spring Boot contract/integration/load tests, and make reversible rollout decisions.

## 2. Defining Optimization Along Two Axes: Performance and Correctness

Every optimization needs **two sets of acceptance criteria**:

| Axis | Example criteria | Do not confuse with |
|---|---|---|
| **Performance** | p95 latency drops, p99 stays within budget, throughput rises, CPU/DB load drops | High RPS does not prove responses are valid |
| **HTTP semantics** | Status, body, headers, and side effects honor each operation's contract | `200` with JSON does not equal business success |
| **Authorization** | Enforces principal/tenant/resource/field rules, including cache hits and batches | URL-only cache keys are unsafe for private data |
| **Consistency** | Commit/ETag/precondition/RYW/idempotency stay within published SLAs | Stale replicas may be faster while serving wrong data |
| **Reliability** | Bounded timeouts, cancellation, retries, fallbacks, dependency failures | Good p50 can mask poor p99 or duplicate side effects |
| **Security/PII** | Never reflect tokens, headers, or forbidden fields in responses, logs, or metrics | "Hidden in the frontend" does not excuse bloated responses |

A useful decision rule:

\[
\text{Accept optimization} =
\text{meets performance targets}
\;\land\;
\text{violates zero mandatory invariants}.
\]

Never combine them into a weighted score that trades a 50 ms gain for a rare security bug. Invariants like **zero cross-tenant data leaks**, **zero double-charges**, **zero lost updates**, and **zero wrong-audience token acceptance** must act as **hard release gates**.

### 2.1. Catalog Invariants Before Editing Code

Example for `GET /v1/orders/{id}` and `PATCH /v1/orders/{id}`:

| ID | Invariant | How to verify |
|---|---|---|
| S1 | Successful GET returns only published public fields | JSON schema/allowlist, contract snapshots |
| S2 | User A never sees order B even when cached | HTTP `404`/`403` per policy, no leaked body/ETag |
| S3 | Invalid/expired tokens never unlock cached/private resources | `401`, proper `WWW-Authenticate`; service never bypasses security |
| S4 | Mismatched `If-Match` writes nothing and returns `412` | Version/row counts before and after |
| S5 | Successful PATCH increments version; RYW GET never reads a lower version | ETag/version floor, primary/replica fault tests |
| S6 | Retrying POST with same key/intent creates no second side effect | Order, outbox, and provider event counts |
| S7 | Pagination preserves tenant scope and deterministic ordering | Item sets, cursor/next links, counts |
| S8 | Caches and HTTP `304` never serve stale copies after permission/representation changes | ETag, `Vary`, cache-key tests |
| S9 | Error bodies omit stack traces, SQL, and PII | Problem Details, sentinel tests |
| S10 | On dependency failure, fallbacks never turn errors into fake data | Timeouts/deadlines, fail-safe responses |

Never define invariants as "whatever the current code happens to do" if the baseline already has bugs. Use **OpenAPI specs, business rules, privacy/security policies, and consistency decisions** as the authoritative source; the old baseline is empirical evidence, **not absolute truth**.

### 2.2. Classifying Changes by Risk

- **Execution-only changes preserving identical outcomes:** trimming query counts, projecting exact fields, tuning indexes, reusing connections. Still verify behavior under concurrency.
- **Shifting where or when data is observed:** caches, CDNs, read replicas, denormalized read models, batching. Must define freshness, tenant visibility, and invalidation.
- **Changing side-effect boundaries:** async `202`, outboxes, retries, bulk updates, queues. Often a **contract change**, no longer a "transparent optimization".
- **Changing representations or transport:** compression, streaming, ETags, pagination, serializers. Must preserve `Content-Type`/statuses/headers/shapes; if semantics change, version and migrate the contract rather than calling it behavior-preserving.

## 3. Verifying HTTP Contracts Before and After Optimization

### 3.1. A GET Has Multiple Valid Outcomes—Not All Are `200`

~~~http
GET /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <redacted-access-token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"
Cache-Control: private, no-cache

{"id":"o-42","status":"PAID","totalMinorUnits":125000}
~~~

When unauthorized to view the resource under an existence-hiding policy:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.com/problems/not-visible",
 "title":"Resource not found","status":404,"code":"RESOURCE_NOT_FOUND"}
~~~

When the client holds a valid cached representation and sends a conditional GET:

~~~http
GET /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <redacted-access-token>
If-None-Match: "order-v7"

HTTP/1.1 304 Not Modified
ETag: "order-v7"
Cache-Control: private, no-cache
~~~

Here `private, no-cache` lets private caches store the representation while **requiring revalidation before reuse**; `304` helps only if the client already holds a matching copy and remains authorized. For strictly sensitive data that must not be stored, use `no-store` instead and **do not expect cache reuse**. Always check authorization, variants, and freshness before returning `304`.

**Never turn `404` into `200 {"items":[]}` just because a cache returns an empty default**, never turn `401` into `500` when a JWT decoder slows down, and never parse JSON from `204`/`304`. HTTP statuses `201/202/204/304/409/412/422/429/503` all carry distinct semantics that must be verified per operation.

### 3.2. Preconditions and Side Effects on PATCH

~~~http
PATCH /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <redacted-access-token>
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"deliveryNote":"Gọi trước khi giao"}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v8"

{"id":"o-42","status":"PAID","deliveryNote":"Gọi trước khi giao"}
~~~

If the ETag is stale, return **412 Precondition Failed** and **commit nothing**. Optimizing via `UPDATE orders SET ... WHERE id=?` while dropping `version=?` may run faster yet introduces **lost updates**. Under optimistic concurrency, SQL must enforce `version` and distinguish "0 rows due to stale version" from "0 rows outside tenant" according to security policy.

**ETag validates a representation**, not authorization. Strong and weak ETags have different comparison semantics; `If-Match` requires **strong comparison**. If a customer view differs from a support view, do not assume one entity version automatically serves as a valid strong ETag for **every representation**. Where content encodings, projections, or locales vary, align validators and `Vary` across actual variants.

### 3.3. OpenAPI Contract Tests, Not Just JSON Equality

Compare responses across:

1. Method/URI and exact status codes (not just "any 2xx").
2. `Content-Type`, `Location`, `ETag`, `Cache-Control`, `Vary`, and `Retry-After` where meaningful.
3. JSON schema: required/optional/nullable fields, enums, formats, pagination cursors, and Problem Details.
4. Read/field permissions per role, tenant, and resource state.
5. Side effects: persisted rows, emitted events, and idempotency outcomes.

If an optimization deliberately changes `201` to `202` for async execution, that is a **public contract change**: clients must poll operations; update OpenAPI, versioning, migrations, and tests. Never mark it passing solely because response latency fell.

## 4. Database Optimizations: Projections and N+1 Must Preserve Scope

### 4.1. Anti-Pattern: Selecting Fewer Columns While Dropping Tenant Filters

Suppose an endpoint previously called:

~~~java
OrderEntity order = repository
    .findByIdAndTenantIdAndCustomerId(
        id, actor.tenantId(), actor.customerId())
    .orElseThrow(ResourceNotVisibleException::new);
return mapper.toCustomerView(order);
~~~

An optimization team notices lazy relations on the entity and proposes a projection query:

~~~sql
-- WRONG: faster, yet reads orders belonging to other tenants
SELECT id, status, total_minor_units
FROM orders
WHERE id = :orderId;
~~~

The query runs faster by reading fewer columns, yet **drops object-level authorization**. The proper customer query:

~~~sql
SELECT id, status, total_minor_units, currency, version
FROM orders
WHERE id = :orderId
  AND tenant_id = :trustedTenantId
  AND customer_id = :trustedCustomerId;
~~~

`trustedTenantId`/`trustedCustomerId` come from the **verified** principal/membership, never path/body `tenant_id` values. When support roles can read other customers' orders, express that policy explicitly (assignments/roles and field projections) rather than **deleting all predicates**. For queries joining ACL tables, constrain predicates carefully and test orders with multiple assignments to prevent row multiplication.

### 4.2. Spring Data JPA Projections with Explicit Public Boundaries

~~~java
public record CustomerOrderView(
    UUID id, String status,
    long totalMinorUnits, String currency, long version
) {}

public interface OrderReadRepository extends JpaRepository<OrderEntity, UUID> {
    @Query("""
        select new com.example.api.CustomerOrderView(
            o.id, o.status, o.totalMinorUnits, o.currency, o.version)
        from OrderEntity o
        where o.id = :id
          and o.tenantId = :tenantId
          and o.customerId = :customerId
        """)
    Optional<CustomerOrderView> findCustomerView(
        UUID id, UUID tenantId, UUID customerId);
}

@Service
class OrderQueryService {
    private final OrderReadRepository repo;

    OrderQueryService(OrderReadRepository repo) {
        this.repo = repo;
    }

    @Transactional(readOnly = true)
    CustomerOrderView getVisible(Actor actor, UUID id) {
        return repo.findCustomerView(
            id, actor.tenantId(), actor.customerId())
            .orElseThrow(ResourceNotVisibleException::new);
    }
}
~~~

This uses **Java 17+ and Spring Boot 3.x / Spring Data JPA**; `Actor` is an authenticated identity and imports/packages are omitted. The constructor expression `new com.example.api.CustomerOrderView(...)` must match the real package and the entity's **enum/status type**; in production if `o.status` is an enum, pass the enum or map in the service. This snippet assumes `o.status` is already normalized as a `String`. If `status` is an enum, update the constructor projection to accept the enum and map to a stable public code before serialization.

This is the right optimization direction when wide entities or lazy loading cause bottlenecks. Still, **selecting fewer columns does not prove predicates enforce permissions**; run multi-tenant tests against the real repository/query. If filtering lives only in controllers, async exports or batch jobs calling the repository directly will bypass it.

### 4.3. Eliminating N+1 and Batching Without Duplicates or Missing Items

N+1 commonly occurs when fetching 20 orders and querying items per order. Batch fetching, entity graphs, or scoped ID queries help, provided you guard against pitfalls:

- `JOIN FETCH` on collections combined with pagination can break page sizes, duplicate root rows, or paginate in memory; pick ORM/SQL patterns carefully and test DB-level page bounds.
- Batch `WHERE id IN (...)` **does not preserve input order** and does not enforce tenant isolation without explicit scoped predicates.
- A bulk query may return 19/20 rows when one order is unauthorized; **never return "approximate" rows** or leak existence of filtered-out IDs in errors.
- Never return full entities from caches/batches and strip fields on the frontend; server-side projections must enforce **field-level authorization**.

Splitting page IDs from child-row fetching:

~~~text
1) SELECT order.id FROM orders
   WHERE tenant_id=? AND customer_id=?
   ORDER BY created_at DESC, id DESC LIMIT ?;
2) SELECT ... FROM order_items
   WHERE tenant_id=? AND order_id IN (:scopedIds);
3) Assemble OrderView following the ID order from step 1.
~~~

**Consistency issue:** between steps 1 and 2, orders or items may mutate. If the contract promises a consistent snapshot, use appropriate transaction isolation/snapshots or version checks; if eventual/non-atomic lists are acceptable, document that explicitly. Dropping from 21 queries down to 2 **is not enough** if results duplicate, drop items, miscompute totals, or leak tenants.

## 5. Caches/CDNs: Faster Yet Risk Wrong Users, Versions, and States

### 5.1. Cache Keys Are More Than Just URIs

Common anti-pattern:

~~~java
@Cacheable(cacheNames = "orders", key = "#id")
public CustomerOrderView get(UUID id, Actor actor) { ... }
~~~

When permissions or projections differ by tenant, actor, or role, keying solely by ID causes **cross-tenant disclosure**. Worse, a cache hit can return an authorized user's DTO **before object-level authorization even runs**.

A simpler rule for sensitive data is **never cache private responses**, caching only public/immutable resources. Where private caching is truly warranted, design:

~~~text
cache key =
  (resource type, resource ID, trusted tenant ID,
   viewer/policy scope, representation variant, locale, policy version)

value = properly authorized DTO + version/expiry
~~~

Never build keys from client-supplied `X-Tenant-ID` headers; resolve identity from the security context. **Even when keys include `actor`**, permissions can be revoked while entries remain cached; enforce short TTLs, policy/version invalidation, or **re-verify authorization on cache hits** per policy. Caching a `Page<OrderDto>` must include filters, sort, cursor, tenant, and permissions—keying solely on `page=1` is broken.

### 5.2. Cache Hits and Misses Must Yield Identical Observable Outcomes

~~~mermaid
flowchart TD
    A["Request + authenticated principal"] --> B["Authorization & scope"]
    B -->|Denied| C["401/403/404 per policy"]
    B -->|Allowed| D{"Cache hit matches version/permissions?"}
    D -->|Yes| E["Contract-compliant DTO"]
    D -->|No| F["Read source with required freshness"]
    F --> G["DTO + cache policy/invalidation"]
    G --> E
~~~

**Never treat a cache hit as authorization.** For public data under separate policies, edges may cache ahead of the app only with proof that the resource/variant is genuinely public and contains zero auth-specific data. For private APIs, CDNs must never bypass `Authorization` or share private responses across principals.

### 5.3. Conditional Requests and Cache Revalidation

To let private client caches revalidate safely, an API may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "orders-customer-v7"
Cache-Control: private, no-cache
Vary: Accept-Language

{"id":"o-42","status":"PAID"}
~~~

Under HTTP semantics, `private` bars shared caches from storing the response; `no-cache` **permits storing while requiring revalidation before reuse**. `no-store` is stricter: **store nothing**. For highly sensitive records, prefer `private, no-store` and do not expect 304 cache reuse.

A `304 Not Modified` is valid only when **the server already authorized the caller, selected the matching variant, and checked the ETag against sufficiently fresh state**. Returning `304` because a replica holds v7 while the primary holds v8 violates RYW contracts. `ETag` also never replaces `If-Match` on writes: check write preconditions directly at the write boundary to stop lost updates.

**HTTP caches do not automatically understand custom consistency tokens.** When a GET route uses `X-Read-After-Write` to request a minimum version, avoid HTTP caching or define `Vary`/cache partitioning explicitly; never rely on `Vary: Authorization` alone as security if CDNs override it.

### 5.4. Stampedes, Stale Fallbacks, and Fail-Open Must Be Bounded

When hot keys expire, stampeding requests can flood the DB. Single-flight coalescing cuts load, yet must **lock per scoped cache key**. `stale-while-revalidate` fits public catalogs, not revoked permissions, balances, or recently paid orders. Define per-operation policies:

| Endpoint | Staleness allowed? | Cache / fallback |
|---|---|---|
| `GET /v1/catalog` (public) | Yes, within published SLA | Shared cache, bounded staleness |
| `GET /v1/orders/{id}` (private) | Tightly bounded; RYW if promised | Private cache/invalidation/revalidation or primary |
| `GET /v1/wallet/balance` | Never use stale for transfer decisions | Authoritative read / fail explicitly |
| Permissions / ACLs / token revocation | Per security SLA, usually strict | Never fail open from stale cache when unknown |

A fallback that "serves stale cache blindly whenever DB errors" trims `500`s at the cost of **fake successes**. When freshness or authorization cannot be verified, return an error and alert rather than returning `200` just to make availability dashboards look green.

## 6. Replicas and Read Models: Lower Latency Must Not Roll Back Versions

Routing read-heavy GETs to replicas lowers primary load, yet async replication introduces **replica lag**. `201 Created` after a primary commit does not automatically mean an immediate GET on a replica sees the order. Similarly, PATCH returning ETag v8 followed by a replica GET at v7 can serve stale JSON or a false `304`, violating RYW.

~~~text
t0 primary: order o-42 version=7, status=CREATED
t1 PATCH If-Match "order-v7" -> COMMIT version=8, PAID
t2 API returns 200 / ETag "order-v8"
t3 GET routed to replica v7 -> CREATED (WRONG if RYW promised)
t4 replica applies version=8 -> PAID
~~~

### 6.1. Specify Consistency Per Operation

| Use case | Recommended contract | Data path |
|---|---|---|
| Slowly changing catalog | Eventual or bounded staleness | Replica / read cache |
| User just created/updated order | Read-your-writes (RYW) | Primary, version-floored affinity, or wait for replica version |
| Stock check before reservation | Authoritative during write TX | Primary/authoritative state, concurrency control |
| Search index / dashboards | Eventual with checkpoint/SLO | Async read model; surface freshness timestamp if helpful |
| Just-revoked permissions | Per security revocation SLA | Sufficiently fresh auth source, cache invalidation, or deny |

Spring's `@Transactional(readOnly=true)` **does not route queries to replicas automatically**; configure datasource routing intentionally and test it. Sticky app pods also do not guarantee sticky DB primaries. When using **consistency tokens** carrying minimum versions, sign and scope tokens to actor–tenant–resource–expiry; **tokens never replace object authorization**.

### 6.2. Conditional Optimization: Replica When Fresh Enough, Primary Fallback

~~~java
record VerifiedReadFloor(UUID tenantId, UUID orderId, long minVersion) {}

class VersionAwareOrderReader {
    private final OrderReadPort replica;
    private final OrderReadPort primary;

    OrderView read(Actor actor, UUID orderId, VerifiedReadFloor floor) {
        requireAuthorizedScope(actor, orderId, floor);
        Optional<OrderView> fromReplica =
            replica.findVisible(actor, orderId);
        if (fromReplica.isPresent()
                && fromReplica.get().version() >= floor.minVersion()) {
            return fromReplica.get();
        }
        OrderView authoritative = primary.findVisible(actor, orderId)
            .orElseThrow(ResourceNotVisibleException::new);
        if (authoritative.version() < floor.minVersion()) {
            throw new ConsistencyUnavailableException();
        }
        return authoritative;
    }
}
~~~

This is an **illustrative algorithm**, not a ready-to-compile class: `OrderReadPort`, `Actor`, `OrderView`, `requireAuthorizedScope`, and exceptions are app-defined, and `floor` is **already verified** prior to invocation. Enforce current **actor/subject read permissions** in addition to tenant; scope every replica and primary query. `minVersion` must be monotonic from a trustworthy source—never let clients pass arbitrarily huge versions to force primary-read DoS.

When **DELETE** removes a row, checking version on existing rows cannot distinguish a replica holding a pre-delete row from a primary where it was deleted; route deletes/post-delete reads to primary or use tombstones/checkpoints. After failover, if the new primary lost previously acknowledged commits, never silently return an older version claiming RYW succeeded—that is an RPO/replication durability issue retries cannot fix.

### 6.3. Measure Both Freshness and Fallback Cost

Lower replica-read p95 alone does not validate the optimization. Measure `stale_read_detected_total`, `minimum_version_unmet_total`, `replica_lag`, `fallback_primary_ratio`, wait/fallback latency, primary connections/CPU, and false 404 rates after 201. If replicas fail, routing 100% of reads onto the primary can trigger a **cascading overload**; enforce concurrency caps, timeouts, circuit breakers, and critical-endpoint priority.

## 7. Optimizing the Write Path: Batching, Transactions, and Retries Must Not Duplicate Side Effects

### 7.1. Bulk Updates Must Preserve Preconditions and Tenant Scope

Replacing per-order updates with bulk SQL trims round-trips yet easily bypasses optimistic locking and lifecycle hooks:

~~~sql
-- WRONG when API enforces If-Match and tenant isolation:
UPDATE orders SET status='CANCELLED'
WHERE id IN (:ids);

-- ILLUSTRATIVE per-order/version guard:
UPDATE orders
SET status = 'CANCELLED', version = version + 1
WHERE id = :id
  AND tenant_id = :trustedTenantId
  AND customer_id = :trustedCustomerId
  AND version = :expectedVersion
  AND status = 'CREATED';
~~~

In the second statement, updated row count must be **1 when authorized and precondition/state match**. When 0, resolve errors per policy: invisible resource → neutral `404`; stale version → `412`; disallowed state → `409` if caller is authorized to know. Never use raw row counts to disclose existence of another tenant's orders. Multi-order bulk updates need explicit **all-or-nothing atomic** or **per-item result** contracts—never return `200` "all succeeded" when only 7 of 10 updated.

Bulk JPQL updates in JPA can **bypass entity listeners, dirty checking, and automatic `@Version` checks** depending on configuration; do not assume equivalence with `repository.save`. Keep audits, outbox records, and stock reservations firing once inside the exact transaction boundary.

### 7.2. Timeouts and Retries: Lower Latency Can Cause Duplicate Charges

Aggressive timeouts, parallel retries, or hedged requests lower tail latency yet multiply calls and side effects. On non-idempotent POSTs, **losing the response after primary commit is hazardous**: the client assumes failure and retries.

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: "b912be4b-11d9-43db-84dc-34ff61f157ad"

{"productId":"sku-7","quantity":2}

HTTP/1.1 201 Created
Location: /v1/orders/o-42
Content-Type: application/json

{"id":"o-42","status":"CREATED"}
~~~

Servers need a ledger scoped to `(tenant, actor/client, operation, key)`, request fingerprinting, and **atomic commit of ledger + business state** in the same DB. Retries with matching key/payload replay the stored outcome; matching key with a different payload must be rejected; concurrent retries while in progress follow an explicit in-progress policy. For external payment providers, pass a **provider idempotency key** or reconcile; local DB rollbacks never reverse external charges.

### 7.3. Async `202` Can Be a Contract Change, Not a Transparent Optimization

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-91
Retry-After: 3
Content-Type: application/json

{"id":"op-91","status":"QUEUED"}
~~~

If an API previously returned `201` after committing the order, switching to `202` on enqueue **changes semantics**: clients must poll operations, and the order may not exist or finish yet. Update OpenAPI/migrations, persist durable operation state and outboxes, and test retries and failure recovery. Never "optimize" latency by **pushing failures to the background while telling callers everything succeeded**.

### 7.4. Parallel Fan-Out and Races

Running 5 downstream calls in parallel for `GET /v1/checkout-summary` cuts latency, yet:

- If sources sit at different versions, combining a new balance with an old order produces invalid state. Enforce a consistency boundary/checkpoint or document snapshot semantics.
- When running writes, never reorder business steps (reserve stock, charge, confirm) without state machines and compensation.
- Define client-cancellation propagation policies; never promise rollback of already committed side effects.
- Retries and hedging raise downstream load; bound concurrency, deadlines, and idempotency. **Hedged POSTs** are unsafe without strict deduplication guarantees.

## 8. Pagination, Compression, and Streaming: Preserve Ordering, Bytes, and Errors

### 8.1. Pagination Must Not Break When Changing `ORDER BY` or Indexes

A new index may speed up page 1, yet dropping `ORDER BY created_at DESC, id DESC` assuming "the DB naturally returns rows in order" is wrong: **SQL guarantees no order without `ORDER BY`**. When rows share `created_at`, add a deterministic tie-breaker like `id`; cursors must bind the same sort tuple, filters, and visibility scope.

~~~sql
SELECT id, status, total_minor_units, created_at
FROM orders
WHERE tenant_id = :trustedTenantId
  AND customer_id = :trustedCustomerId
  AND (
      :cursorCreatedAt IS NULL
      OR created_at < :cursorCreatedAt
      OR (created_at = :cursorCreatedAt AND id < :cursorId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

In keyset pagination, `cursorId` travels alongside `cursorCreatedAt` and is validated/signed/opaque when clients must not tamper with boundaries; enforce exact types and scopes. **Counts, next links, filters, and sorts must share the exact same permissions/tenant scope**; switching offset to cursor changes the contract if clients depend on total counts or random page jumps.

### 8.2. Compression, HEAD, and Conditional Content

Gzip/Brotli shrinks wire bytes yet adds CPU and affects representation validators. Test `Content-Encoding`/`Vary: Accept-Encoding`/`Content-Length` where present, decode payloads, and validate schemas. On `HEAD`, **send zero body** while preserving matching metadata; on `204`/`304`, never parse JSON. Never emit identical strong ETags for two distinct encoded byte representations under HTTP validator rules.

### 8.3. Streaming: Fast First Byte Means Errors Can Arrive After `200`

Switching from buffered `List<OrderView>` to streaming JSON cuts memory and TTFB. Yet once `200` headers flush, if the DB fails at item 100, **you cannot change the status to `500`**: clients see truncated JSON or incomplete responses. Contracts must choose between **atomic responses and partial streams**, adopt framed formats (NDJSON/SSE) where appropriate, and specify cancellation and completion verification.

Test large payloads, mid-stream errors, client disconnects, slow-consumer backpressure, timeouts, compression, and zero field leaks. For file downloads, test `Range`/`206 Partial Content`/`Content-Range`/checksums where supported. Never benchmark first-byte alone while ignoring **time-to-last-byte, completeness, and peak memory**.

## 9. Verification Methods: Contract, Differential, Metamorphic, and Fault Injection

### 9.1. Build an Oracle Independent of the Optimized Path

A strong way to prove optimizations preserve logic is running **baseline and optimized implementations against the same test snapshot** and comparing observable outcomes:

~~~text
Known DB/identity/policy fixture
          |
          +-- Baseline implementation --+
          |                             |
          +-- Optimized implementation -+--> Normalized responses
                                        |
                             Contract/invariant assertions
                                        |
                               Performance comparison
~~~

**Never shadow production writes to both implementations hoping idempotency saves you:** shadow writes risk duplicate orders, double charges, or duplicate events. Differential comparison fits **read-only endpoints** best over snapshot or isolated test databases. For write paths, use **isolated environments**, independent business fixtures, and invariant assertions—or verify state machines and side effects via fake providers with ledgers.

For JSON responses, compare parsed semantic structures rather than raw text if field ordering differs. Still, **never ignore arbitrary fields or headers**, because leaked fields may hide inside the skipped diff. Normalize only contract-allowed non-deterministic fields (server-generated request IDs, `Date`, environment-specific pagination hosts). For security checks, assert **both allowed and forbidden field lists**.

### 9.2. Change–Risk–Evidence Matrix

| Optimization | Common silent bug | Minimum evidence |
|---|---|---|
| JPA projection / N+1 fix | Missing tenant filter, leaked fields, JOIN duplicates | Multi-tenant DB tests, DTO schemas, page membership/order |
| Index / query rewrite | Broken sort, wrong count, stale snapshot | Differential queries on large fixtures, `EXPLAIN`, page tests |
| Redis / CDN cache | Wrong user cache key, stale ACL, stale ETag | A/B principals, hit/miss, invalidation/permission revocation |
| Replica read routing | False `404` after `201`, version regression | Immediate commit→read, version floors, fallback/failover tests |
| Bulk `UPDATE` | Skipped `If-Match`, hooks, or outbox | Concurrency, affected row counts, events, version increments |
| Timeouts / retries / hedging | Duplicate POST/charges, retry storms | Drop response post-commit, reuse idempotency key, count side effects |
| Async queue / `202` | Early completed state, lost jobs | Poll lifecycles, crash recovery, outbox/idempotent consumers |
| Compression / streaming | Broken `Content-Encoding`/ETag, truncated JSON | Decode, schemas, midstream failure, checksums/EOF |
| Pagination / keyset | Missing/duplicated rows, leaked totals | Deterministic ordering, cursor scoping, concurrent inserts/deletes |
| Pool / concurrency tuning | Deadlocks, pool starvation, p99 tail growth | Compare latency distributions, saturation, controlled overload |

**A test checking only "lower response time" does not belong in the correctness column.** For each optimization, select matching negative and fault cases before running benchmarks.

### 9.3. Metamorphic Tests: Vary Inputs While Preserving Invariants

When enumerating every expected JSON output is impractical, assert relationships across paired calls:

- Change **order ID** within the same tenant: result switches to the target order while permissions stay consistent.
- Switch **tenant principal** while keeping the same ID: result becomes `404`/`403` per policy, never the prior tenant's data even on cache hit.
- Reorder JSON properties in requests **when the contract treats payloads as equivalent**: idempotency fingerprinting must not trigger two side effects.
- Send two concurrent `PATCH If-Match: "order-v7"` calls: at most one transitions v7→v8, and the other receives `412` per contract.
- Fetch subsequent pages with signed cursors: on a fixed snapshot with zero concurrent writes, every order appears once with zero gaps.
- Grow fixture size from 10 to 100,000 rows: latency may shift, yet **authorization and result membership remain exact**.

Always state **preconditions**. Paginating a DB undergoing concurrent inserts/deletes does not offer a strict snapshot across requests; never assert "zero missing rows" unless the contract promises snapshots. Tie metamorphic invariants directly to **published consistency guarantees**.

### 9.4. Test Concurrency with Barriers, Not Luck

To force real contention between two operations, use `CountDownLatch`, `CyclicBarrier`, transaction test hooks, or timed DB locks—**not `Thread.sleep(100)`**. Under heavy load, rare races become serious incidents: lost updates, double charges, bad row counts, or cache invalidation racing ahead of commits.

Test isolation, unique constraints, and locking on **production-compatible PostgreSQL/MySQL**; in-memory mocks and H2 miss real transaction semantics. Assert "zero duplicate rows, outbox entries, or provider charges" alongside HTTP responses.

## 10. Java/Spring Tests: Verifying Contracts and Authorization

### 10.1. MockMvc: Response Allowlists and Security Failures

Suppose `GET /v1/orders/{id}` requires scope `orders.read`, resolves `actor` from the security context, and returns `CustomerOrderView`. Controller slice test (`@MockitoBean` in Spring Boot 3.4+; Boot 3.2/3.3 typically uses `@MockBean`):

~~~java
@WebMvcTest(OrderController.class)
@Import({SecurityConfig.class, ApiErrorAdvice.class})
class OrderContractMvcTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderQueryService queries;
    @MockitoBean ActorFactory actors;
    @MockitoBean JwtDecoder jwtDecoder; // If required by security config

    @Test
    void authorizedGetReturnsOnlyPublicDto() throws Exception {
        UUID id = UUID.fromString(
            "7c4a604d-573d-4aab-82a5-667d73d4de3c");
        Actor actor = fixtureActor("tenant-a", "customer-1");
        when(actors.fromVerifiedJwt(any(Jwt.class))).thenReturn(actor);
        when(queries.getVisible(actor, id)).thenReturn(
            new CustomerOrderView(id, "PAID", 125000L, "VND", 7L));

        mvc.perform(get("/v1/orders/{id}", id)
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(id.toString()))
            .andExpect(jsonPath("$.status").value("PAID"))
            .andExpect(jsonPath("$.internalNotes").doesNotHaveJsonPath())
            .andExpect(jsonPath("$.paymentToken").doesNotHaveJsonPath())
            .andExpect(jsonPath("$.riskScore").doesNotHaveJsonPath());
    }

    @Test
    void missingAuthenticationDoesNotReturnCachedResource()
            throws Exception {
        mvc.perform(get("/v1/orders/{id}", UUID.randomUUID()))
            .andExpect(status().isUnauthorized());
        verifyNoInteractions(queries);
    }
}
~~~

**Note:** `OrderController`, `ActorFactory`, `SecurityConfig`, `ApiErrorAdvice`, and fixtures are illustrative app components; adapt signatures to your endpoint. Spring Security Test's `jwt()` **mocks authentication** without verifying cryptographic JWT signatures, issuers, or audiences; add separate resource-server verification integration tests. This verifies serialization and route contracts, **not** that JPA queries preserve tenant filters since the service is mocked.

### 10.2. PostgreSQL Integration Test: Optimized Projections Must Stay Scoped

A critical test exercises the **real repository**, e.g., Testcontainers PostgreSQL with two tenants:

~~~java
@SpringBootTest
@Testcontainers
class OrderProjectionIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderReadRepository repository;
    @Autowired TestOrderFixtures fixtures; // Inserts into real DB

    @Test
    void projectionNeverReturnsOrderOfOtherTenant() {
        UUID tenantA = UUID.randomUUID();
        UUID tenantB = UUID.randomUUID();
        UUID customerA = UUID.randomUUID();
        UUID customerB = UUID.randomUUID();
        UUID foreignId = fixtures.insertOrder(
            tenantB, customerB, "PAID", 42_000);

        assertTrue(repository.findCustomerView(
            foreignId, tenantA, customerA).isEmpty());
        assertTrue(repository.findCustomerView(
            foreignId, tenantB, customerB).isPresent());
    }
}
~~~

`TestOrderFixtures` is a test helper **you implement**; production migrations/schemas should run in the test. Add tests for support-role projections, field visibility, and pagination. Assert **scope at the DB/query layer** rather than mocking repository methods to return `Optional.empty()`. For optimized queries with `JOIN`s, seed multiple child rows to catch duplicate root rows and skewed counts.

### 10.3. Cache Test: User A Sees It, User B Never Does

~~~text
Given: order X belongs to tenant A, support A has read access
  1. GET X as principal A -> 200, cache miss then cache hit
  2. GET X as principal B -> 404/403 per policy, zero body/ETag from A
  3. Revoke A's permission or advance policy version
  4. GET X as A -> never serves stale cached permission
  5. Update X from v7 to v8
  6. GET requiring RYW -> zero 304 or v7 body from cache/replica
Assert: identical outcomes with caching enabled vs. disabled per contract
~~~

For TTL tests, use **fake clocks or controlled invalidation** instead of `sleep`. Use Testcontainers Redis or real cache instances because in-memory caches miss distributed issues. Inspect cache keys, stored projections, and **where authorization runs**; cache hits must never bypass recently revoked permissions.

## 11. Testing Concurrency, Consistency, and Failures via Fault Injection

### 11.1. Minimum Regression Test Matrix

| Case | Related change | Scenario | Required invariant |
|---|---|---|---|
| P01 | JPA projection | ID belonging to another tenant | Returns no fields/order; errors per visibility policy |
| P02 | Cache | A hits cache, then B GETs same URI | B never receives A's DTO or ETag |
| P03 | Cache invalidation | A's permission is revoked | Stops serving cached copies under old permissions |
| P04 | Conditional GET | Primary v8, replica/cache v7, floor v8 | Never returns `304`/v7 body pretending RYW passed |
| P05 | Pagination | 2 orders sharing `createdAt` | Deterministic order via tie-breaker; zero repeats on fixed snapshot |
| P06 | JOIN / batching | Order with 4 items | No duplicated orders or missing items |
| P07 | Bulk update | Two PATCHes with `If-Match: "v7"` | Exactly one succeeds; version increments cleanly |
| P08 | Async / queue | Worker crashes post-commit | Zero lost or wrong outcomes; retries follow policy |
| P09 | HTTP retry | POST commits, response drops | Retry with same key creates no second order/charge |
| P10 | Idempotency scope | Same key in tenant A and B | No cross-tenant replay or false conflict locks |
| P11 | Streaming | Client aborts after 10/100 rows | Resources clean up; never misreported as completed |
| P12 | Compression | `Accept-Encoding: gzip` | Decodes to valid schema; `ETag`/`Vary`/`Content-Encoding` accurate |
| P13 | Load / circuit breaker | DB timeout / Redis outage | Bounded fallback/errors; no disallowed stale data |
| P14 | Security filters | Expired JWT with warm cache | Still `401`, never returns private JSON |
| P15 | Observability | 100,000 raw order IDs | Metric labels and traces do not explode cardinality or log PII |
| P16 | Canary | 10% traffic on optimized build | Zero invariant violations; p95/p99/error/saturation within budget |

Every test needs a **clear oracle**, not status assertions alone. For example, P09 must inspect **order rows, idempotency ledger, outbox, and fake-provider charges** rather than stopping at "retry returned 201". P07 must check **final version and payload**. P04 needs a **server-verified version floor**, never letting clients supply arbitrary versions to overload the primary.

### 11.2. Using Barriers to Prove Lost Updates Cannot Happen

~~~text
Given: order o-42 version=7, status=CREATED
T1: PATCH If-Match "order-v7", waits at barrier
T2: PATCH If-Match "order-v7", arrives at barrier
Release: both transactions contend for the same row/version
Expected:
  - One transaction updates version 7 → 8
  - The other writes nothing and returns 412 per contract
  - DB holds one new version; outbox event emitted once
~~~

When switching from entity `@Version` to bulk SQL, this test immediately catches dropped optimistic locking. Place the barrier at the **real contention point** before the update rather than firing HTTP calls simultaneously and hoping the scheduler overlaps them. With PostgreSQL, use Testcontainers and real transaction boundaries rather than `@Transactional` on the test method rolling everything back invisibly.

### 11.3. Fault Injection at Consequence Boundaries

For checkout:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Optimized API
    participant D as Primary DB
    C->>A: POST checkout + idempotency key K
    A->>D: Commit order + ledger + outbox
    D-->>A: COMMIT
    Note over A,C: Fault proxy drops response after commit
    C--xA: Client observes timeout
    C->>A: Retry with same K and payload
    A->>D: Read outcome for K
    D-->>A: COMPLETED + order o-42
    A-->>C: Replay outcome
~~~

**Dropping responses post-commit** differs from dropping requests before the server receives them. Whenever tuning timeouts or auto-retries, test both. When timeouts hit an external payment provider, remote state may be unknown; retry with a **stable provider idempotency key** or reconcile rather than charging with a fresh key. If an endpoint switches to `202`, test `QUEUED/RUNNING/SUCCEEDED/FAILED` lifecycles and consistent status GETs.

### 11.4. Differential Tests Under Changing Permissions and Data

When comparing baseline vs. optimized over a shared snapshot, seed:

~~~text
Tenant A: customers A1, A2; order A1 v7, order A2 v2
Tenant B: customer B1; order B1 v4 (known ID)
Support A: assigned to one order A2
Fraud A: permitted to view riskScore; customers are not
Orders with identical createdAt, 0/1/many items, varied statuses
One recently DELETED order, one order with recently revoked access
~~~

Compare **exact roles and field sets**; benchmarking solely on Tenant A with "clean" data hides JOIN and privilege bugs. If an optimized repository matches a baseline that already forgot a tenant predicate, both are wrong—anchor tests to an **independent expected oracle from policy**, not differential equality alone.

## 12. Load Testing: Same Correct Data Under Equivalent Load

### 12.1. Preparing a Fair Comparison

Meaningful benchmarks need:

- **Baseline** and candidate on comparable hardware, configs, dependencies, and data scales, with separate warmup, steady measurement, and recorded commit/config versions.
- **Realistic operation mix:** detail/list GETs, PATCH/POST, cache hits/misses, varied tenant sizes, small/large payloads, and error paths—not one cached ID.
- **Both closed-loop and open-loop** where needed: closed-loop masks overload because users wait for responses; track arrivals/RPS and latency into saturation.
- Observe **p50, p95, p99**, timeouts, throughput, pool/DB saturation, retry amplification, Redis/cache hits/evictions, queue lag, and GC/memory.
- Simultaneously track **semantic error rate**: malformed JSON/schema, `200` instead of `404`, missing rows, cross-tenant data, stale versions, duplicate side effects. This differs from HTTP `5xx` rate.

**Never benchmark production using real charge-creating writes.** Use isolated environments, test payment providers, and synthetic data; if production canaries monitor read-only/dry-run paths under explicit policy, never shadow writes to both backends.

### 12.2. Load Test Example: GET Checking Correctness Too

Illustrative k6 GET flow (not a replacement for full security testing):

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    orders_read: {
      executor: 'constant-arrival-rate',
      rate: 50, timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 40,
      maxVUs: 120,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<250', 'p(99)<500'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const url = String(__ENV.API_URL) + '/v1/orders/' + __ENV.ORDER_ID;
  const token = __ENV.READ_TOKEN; // test credential, never log
  const result = http.get(url, {
    headers: {
      Authorization: 'Bearer ' + token,
      Accept: 'application/json',
    },
    tags: { operation: 'orders.read' },
  });
  const valid = result.status === 200
      && result.headers['Content-Type']?.includes('application/json');
  let body = null;
  if (valid) {
    try { body = result.json(); } catch (_) {}
  }
  check(result, {
    'expected HTTP 200': () => valid,
    'body matches chosen order': () =>
      body?.id === __ENV.ORDER_ID,
    'internal fields absent': () =>
      body !== null
      && !('paymentToken' in body)
      && !('internalNotes' in body),
  });
}
~~~

**Note:** this assumes the **fixture order belongs to `READ_TOKEN`** and GET always returns `200`; test `401/403/404/304` in dedicated scenarios so expected business rejections do not skew `http_req_failed`. `API_URL`/`ORDER_ID`/`READ_TOKEN` are test env vars; never print tokens or commit them. If VUs cannot sustain arrival rate, report **dropped iterations** rather than cherry-picking a clean p95 at lower throughput.

The `250/500 ms` and `1%` thresholds are **illustrative only**, not universal SLOs. Add custom `semantic_violation` counters alongside expected `404/412/429` scenarios. Inspect DB/fake-provider duplicate metrics post-run rather than reading k6 reports alone.

### 12.3. Separating Performance Failures from Security and Consistency Failures

~~~text
Release gate (example):
  Performance: p95 <= 250 ms; p99 <= 500 ms; RPS >= target
  Reliability: timeouts + unexpected 5xx < allowed threshold
  Security:    0 cross-tenant disclosures, 0 forbidden fields
  Semantics:   0 status/schema/precondition violations
  Consistency: 0 RYW violations on committed endpoints
  Side effect: 0 duplicate charges/orders for the same logical intent
~~~

"0" in a test run means **zero violations detected by that suite**, not a mathematical proof of zero production bugs. Supplement rare-race coverage with formal invariants, DB unique constraints, chaos testing, and post-rollout monitoring; never relax security gates just because tests did not catch a flaw.

## 13. Canaries, Feature Flags, and Rollbacks Must Not Corrupt State

### 13.1. Optimize Reads First and Monitor Differences Under Control

A safe rollout plan:

~~~text
Baseline fixtures + invariant tests
      |
      v
DB/cache/fault integration + performance benchmarks
      |
      v
Shadow-read on snapshots or eligible read-only traffic
      |
      v
Canary 1% -> 5% -> 25% -> 100%
      |        |       |
      +-- Each step: latency + status + semantics + tenant + staleness + errors
      |
      +-- Gate fails: roll back feature flag, investigate, do not scale up
~~~

Canary percentages are illustrative; tune to traffic volume, reversibility, side effects, and business sensitivity. **Shadow reads** must never leak sensitive data to unprivileged environments or execute writes twice. When diffing JSON at proxies, never log full private bodies; compare **schemas, field presence, statuses, and permitted digests** inside protected channels.

**When a feature flag selects read replicas**, audit config changes, gate by verified tenant/route allowlists, and fall back to primary when lag climbs. After changing cache-key schemas, rolling back code does not fix already-populated cache entries: use versioned keys or explicit invalidation plans. After emitting outbox events or running migrations, write-path rollbacks **cannot undo committed data**; design forward-compatible schemas and matching runbooks.

### 13.2. Each Signal Has Its Own Source of Truth and Limits

| Canary signal | Purpose | Interpretation caveat |
|---|---|---|
| p95/p99 by route + status | Is it genuinely faster? | Traffic mix or cold caches may differ from baseline |
| Unexpected 5xx/timeouts and retry amplification | Is it causing cascading overload? | `429` may reflect rate policies; do not lump with `500` |
| SQL query count/rows scanned, DB CPU/connections | Did N+1/index/bulk changes cut load? | Fewer queries do not guarantee fewer rows or locks |
| Cache hit/miss and auth denials | Is caching effective or leaking access? | High hit rate does not prove cache keys are safe |
| `ryw_version_violation`, abnormal post-write `304`s | Are replicas/caches returning stale data? | Requires version/floor checks, not wall-clock guesses |
| Duplicate intent / outbox charge counts | Are retries/async duplicating side effects? | Never use HTTP `201` counts instead of DB/provider counts |
| Per-operation semantic diff rate | Candidate diverges unexpectedly from baseline | Ignore only explicitly approved non-deterministic fields |
| Metric label cardinality and log/trace PII | Is observability causing failures or leaks? | Never tag metrics with raw `tenantId` or `requestId` |

If a business safety signal **cannot be measured**, never assume "zero violations"; add counters, tests, or audits before rollout. Redact tokens, raw bodies, and restricted attributes from investigation logs/traces. On any cross-tenant leak, **halt the canary immediately**—do not wait for more p99 samples.

### 13.3. Rehearse Rollbacks Instead of Leaving Them on Paper

Before rollout, rehearse:

1. Disabling new caches / reverting reads to primary without serving bad entries from still-warm cache layers.
2. Backward compatibility if schemas/queries changed so older code still reads rows written by newer code (**expand/contract migrations**).
3. In-flight retries still matching the idempotency ledger without creating duplicates during rolling pod replacements.
4. Active background workers / queue consumers handling event versions cleanly, or draining/canarying consumers separately.
5. Retaining SLO, security, freshness, and correlation-ID metrics across rollbacks for incident reconciliation.

**Rollbacks cannot "uncharge" a settled payment** or restore privacy after leaking a response. Guard those invariants at the data, model, and transaction boundaries rather than relying on feature flags alone.

## 14. Practice Exercise and Verification Checklist

### 14.1. Scenario

Your team optimized `GET /v1/orders/{id}` from **220 ms p95 down to 45 ms** via three changes:

- Switching JPA entity loading to a projection fetching only `id,status,totalMinorUnits`.
- Adding Redis with cache key `"order:" + orderId` and a 5-minute TTL.
- Routing all GETs to a read replica to offload the primary.

Simultaneously, to trim `POST /v1/orders` tail latency, the client enabled one automatic retry on timeout (without preserving the idempotency key).

Tasks:

1. List at least **six contract, security, or consistency risks**.
2. Design matching tests, specifying which require real DB/Redis and which can use mocks.
3. Propose a safer design that still reduces latency.
4. Define release gates and rollback actions if the canary catches one cross-tenant order returning `200`.

### 14.2. Reference Solution

| Risk | Test evidence | Remediation |
|---|---|---|
| Projection drops `tenant/customer` predicates | Create order in tenant B; A GETting B's ID must get `404/403` per policy | Scope SQL/JPA projections using verified principal |
| Cache key uses `orderId` only | A GET warms cache; B GETting same ID never sees A's data | Key by tenant/actor/policy + recheck auth/invalidation or skip private caching |
| Redis retains revoked ACLs/permissions | Revoke A; subsequent cache-hit GET stops returning restricted data | Policy version/TTL + invalidation/authorization check |
| Replica returns `404` right after POST | POST `201` then immediate GET by same actor under lag still finds order | Route critical GETs to primary or enforce min-version gate/fallback |
| GET/ETag/`304` served from stale replica | PATCH v7→v8 then conditional GET must not return `304`/v7 if RYW promised | Check freshness before conditional caching |
| Projection drops public `currency`/`version` | JSON schema/contract tests comparing baseline vs. candidate | Project all contract-required fields with clear version semantics |
| POST retried with fresh key | Drop response **post-commit**; retry adds no second order/charge | Reuse scoped `Idempotency-Key`; ledger + transaction/outbox |
| Concentrated fallback overloads primary | Simulate replica lag / open circuit under high load | Concurrency caps, deadlines, prioritize critical reads |

**Improved design:** keep projections DB-scoped into public DTOs; if private order data carries high risk, **remove the Redis response cache** first and measure index/projection gains alone. Where caching remains, use scoped/versioned/policy-bound keys and check permissions on every read; route RYW-critical detail GETs to primary while leaving explicitly eventual aggregate GETs on replicas. Add an idempotency ledger for POSTs, bounded retries, and preserve key/payload per intent.

**Release gate:** p95/p99 and DB load meet targets **simultaneously with** zero cross-tenant leaks across tests/anomaly monitors, zero RYW violations in contract tests, and zero duplicate side effects under fault tests. Detecting even one cross-tenant `200` → **halt/roll back the canary immediately, isolate/purge caches, audit restricted logs, assess data impact, and execute incident response**—never wait to see if p95 stays good.

### 14.3. Pre-Approval Checklist for Optimizations

- [ ] **Baseline, p95/p99 targets, workload, and saturation bounds** are documented—not just one hot-cached GET.
- [ ] Invariant catalog covers HTTP statuses/headers/bodies, `201/202/204/304/409/412`, pagination, idempotency, and Problem Details.
- [ ] Returned data is defined via **public DTOs/OpenAPI**, never serializing entities or uncontracted fields.
- [ ] Every query, projection, and cache key enforces **tenant, principal, and object/field policies**, with cross-tenant negative tests.
- [ ] `If-Match`/versions/transactions are enforced at write boundaries; bulk SQL preserves outboxes, events, and state machines.
- [ ] GETs, caches, and replicas honor freshness contracts, tested for commit→read, `304`/ETag, permission revocation, and failover.
- [ ] Retries, timeouts, and hedging enforce deadlines, budgets, and idempotency; external side effects use deduplication/reconciliation.
- [ ] Sorting, counts, cursors, stable pagination, compression, and streaming preserve response semantics.
- [ ] Differential, metamorphic, contract, and integration tests run against real DB/caches where needed, including **post-commit** fault injection.
- [ ] Load tests assert **semantic correctness** alongside p95/p99, queues/DB/Redis, retry amplification, and dropped iterations.
- [ ] Canaries track security/freshness/duplicate signals with a rehearsed rollback plan.
- [ ] Logs, traces, and metrics redact PII/tokens, bound route labels, and avoid turning observability into a new bottleneck.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [OWASP API Security Top 10](https://owasp.org/API-Security/), [Spring Data JPA — Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html), [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html), [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html), [Spring Framework — Transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction.html).

**Conclusion:** REST API performance optimization only succeeds when the system is **faster while still returning the right resource, the right fields, the right HTTP status, the right version, and the right single execution of business side effects**. Prove it with contract invariants, multi-tenant/concurrency/fault-injection tests, correctness-gated load tests, and reversible canaries. Any change that compromises semantics, authorization, or promised consistency is a **regression**, never an acceptable trade-off for lower latency.

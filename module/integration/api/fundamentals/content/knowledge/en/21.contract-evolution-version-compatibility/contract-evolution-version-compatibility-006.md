# Changing Status Codes, Error Codes, Ordering, and Pagination

## 1. A "very small" change can break the entire integration flow

An orders API initially has the contract:

```http
GET /v1/orders?limit=2&page=1 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id": "ORD-1001", "createdAt": "2026-11-27T09:00:00Z"},
    {"id": "ORD-1002", "createdAt": "2026-11-27T08:30:00Z"}
  ],
  "page": 1,
  "limit": 2,
  "total": 125
}
```

A partner wrote a job: increment `page` from 1 until `items` is empty, process in descending chronological order, and retry on HTTP `5xx`. A subsequent API upgrade simultaneously changes:

- Returning `204 No Content` instead of `200 {"items":[]}` on an empty page.
- Changing quota-exhausted errors from `429 RATE_LIMIT_EXCEEDED` to `403 QUOTA_EXCEEDED`.
- Dropping the default ordering guarantee; relying on database scan order.
- Replacing `page` with `cursor`, while keeping the old URL and silently ignoring the `page` parameter.

Every change might have an implementation rationale: saving bytes, standardizing errors, optimizing indexes, or adopting keyset pagination. However, **existing consumers can break**: SDKs calling `response.json()` on an empty body, retrying incorrectly, duplicating/dropping orders, or looping endlessly on page one.

In the chapter **Contract Evolution, Versioning, and Compatibility** of the `INTEGRATION_API_FUNDAMENTALS` module, we learn how to identify an API's real commitments and how to change **HTTP status codes, application error codes, result ordering, and pagination** without inadvertently altering client intent. This topic connects request-response, data contracts, security, reliability, performance, and cross-system integration.

**Key message:** **Compatibility is not just whether JSON can still be parsed.** If consumers alter business decisions, retry paths, termination conditions, or processing order because of a contract change, that can be a **breaking change** even if endpoint names and schemas stay largely unchanged.

## 2. Compatibility has multiple layers, not just "can old callers still call it?"

Let us separate the following layers:

| Layer | Question | Example change |
| --- | --- | --- |
| **Wire/protocol** | Do HTTP statuses, headers, media types, and bodies still conform to the protocol? | `200` → `204`; adding `Retry-After`. |
| **Syntactic/schema** | Can clients parse and validate responses? | `items` array → `data` object; removing `total`. |
| **Semantic** | Do the same fields/statuses retain the same meaning? | `total` shifts from exact to estimated; `succeeded` changes meaning. |
| **Behavioral** | Can clients still perform the same job properly? | Result order changes; page numbers ignored. |
| **Operational** | Do retries, caching, rate limits, timeouts, and SLAs remain reasonable? | `429` changed to `503`; cursors expire faster. |
| **Security/privacy** | Do callers keep the right permissions and information scope? | `404` changed to `403` leaks resource existence. |
| **Temporal/concurrency** | Does behavior while data mutates remain as before? | Offset pages shift on inserts; snapshot tokens expire. |

A change can be **compatible at one layer yet breaking at another**. Adding `nextCursor` to the body usually causes no JSON error for tolerant clients, yet if the provider simultaneously changes the **pagination stop rule** from `items.length < limit` to `nextCursor == null`, old jobs can still drop data.

### 2.1. "Consumer-driven" means knowing what clients rely on

Not every response detail is a commitment:

- If documentation states `items` has **no default ordering**, a client relying on DB order depends on unpromised behavior.
- If documentation committed to `createdAt desc, id desc`, changing the default to `id asc` **changes the contract**, even if the JSON schema stays identical.
- If the contract states `error.code` is a stable machine-readable identifier, renaming the code breaks clients switching on that code.
- If `detail` is explicitly marked human-readable and localizable, a client parsing English prose in `detail` is a fragile integration; even so, the provider should assess real impact and announce changes.

Distinguish **formal commitments** from **observed actual dependencies**. A long-lived system may have "de facto contracts" despite gaps in old docs; inspect logs, SDKs, and contract tests, and coordinate with partners before dismantling them.

## 3. Classifying changes: safe, conditional, breaking

| Change | Initial assessment | Why / conditions |
| --- | --- | --- |
| Add optional `nextCursor` field while keeping `page` | Usually compatible | If clients ignore unknown fields and stop condition stays intact. |
| Add a new error code for a **new** scenario | Conditional | Clients must have a fallback for unrecognized codes. |
| Fix typo in `detail` | Usually machine-compatible | Unless clients parse text or UI relies on exact wording. |
| Change `404` to `403` | Can be breaking | Affects security, retries, and handling paths. |
| Change `200` empty body to `204` | Usually breaking | Clients expect a JSON body; cache/status branches differ. |
| Change sync `200` to async `202` job | Breaking | Clients must poll operations instead of using results immediately. |
| Rename `INSUFFICIENT_STOCK` to `OUT_OF_STOCK` | Breaking if code is committed | Clients switching on old code lose their branch. |
| Change default sort | Usually breaking | Clients page/merge assuming a fixed order. |
| Add unique sort tie-breaker while **preserving committed order** | Usually semantically safe | Only if old contract promised no other tie order; test cursors. |
| Increase max page size | Conditional | Can raise load and alter client numeric/cost limits. |
| Decrease max page size or change default limit | Can be breaking | Clients may miss data or generate extra requests. |
| Replace `page` with `cursor` and drop `page` | Breaking | Clients cannot continue using the old protocol. |
| Support new cursor **alongside** old page | Usually safer transition | Both modes need clear semantics; never mix tokens. |
| Remove `total`, or change exact to estimated | Usually breaking | UI, pagination loops, and reports rely on count semantics. |

Do not turn this table into a mechanical rule that "additive is always safe". Adding a field can break strict SDK deserializers, bloat payloads, expose data, or collide with client extension field names. Verify using **committed contracts + consumer behavior + real systems**.

## 4. HTTP status codes are part of the behavioral contract

HTTP statuses do more than show green or red. They affect:

- **Parsers**: whether a JSON body exists, e.g., `204` has no content.
- **Retries**: `429`/`503` may wait and retry, whereas `400` usually requires fixing inputs.
- **Caching**: some statuses are cacheable under HTTP rules; `304` governs revalidation.
- **Redirects**: `301`/`302`/`307`/`308` differ in method semantics.
- **Monitors/SDKs**: libraries may throw on non-2xx or branch specially on `404`/`409`/`412`.
- **Security**: `403` vs `404` can reveal resource existence.
- **Business state**: `202` means "accepted for processing", not completed business effects.

### 4.1. Do not stop at "2xx good, 4xx client error, 5xx server error"

Class buckets give orientation, yet **specific semantics** govern proper behavior:

| Status | Example meaning | Consumer reaction |
| --- | --- | --- |
| `200 OK` | Request succeeded with representation. | Parse body per `Content-Type`/schema. |
| `201 Created` | Resource created. | Inspect `Location`/resource ID and specific state. |
| `202 Accepted` | Request accepted for processing, not yet complete. | Track operation; do not conclude business success. |
| `204 No Content` | Succeeded, no response content. | Do not call `response.json()` on empty body. |
| `206 Partial Content` | Valid HTTP range response. | Assemble bytes per `Content-Range`/validator. |
| `304 Not Modified` | Conditional request/cache validation. | Use cached representation for matching variant; do not parse JSON body. |
| `400 Bad Request` | Unparseable or invalid request per contract. | Fix request; do not retry blindly. |
| `401 Unauthorized` | Missing valid authentication credentials. | Run permitted auth flow; do not loop infinitely. |
| `403 Forbidden` | Caller not permitted. | Do not try escalating access by guessing IDs/tokens. |
| `404 Not Found` | Target does not exist or is hidden per policy. | Check resource/reference; mind privacy. |
| `409 Conflict` | Conflict with current resource/business state. | Fetch fresh state; resolve business conflict. |
| `412 Precondition Failed` | HTTP precondition like `If-Match` failed. | Re-fetch validator, inspect changes before updating. |
| `422 Unprocessable Content` | Valid syntax yet semantically invalid per API. | Fix business fields. |
| `428 Precondition Required` | API requires a precondition client omitted. | Include conditional header per contract. |
| `429 Too Many Requests` | Caller exceeded rate/quota. | Delay per `Retry-After` if provided; respect retry budget. |
| `503 Service Unavailable` | Service temporarily unavailable/overloaded. | Apply backoff and idempotency; avoid retry storms. |
| `504 Gateway Timeout` | Gateway received no timely upstream response. | For POSTs, commit status may be indeterminate. |

Status is only the **first layer**. A `409` could stem from a duplicate business reference, state conflict, idempotency key reuse, or an in-flight operation. Clients usually need error codes/Problem Details to tell them apart.

## 5. Changes within 2xx: `200`, `201`, `202`, and `204`

### 5.1. `200` → `204` on empty collections

Initial contract:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"nextCursor":null}
```

To save a few bytes, the provider switches to:

```http
HTTP/1.1 204 No Content
```

This change is usually **breaking** if clients always parse `items`, check `nextCursor` to stop, or use SDKs returning `Page<Order>`. `204` carries no content and cannot "implicitly" hold an empty JSON array. A system may choose `204` from day one for bodyless operations, yet **changing semantics after consumers deploy must be governed**.

**Lower-risk approach:** Keep `200 {"items":[], "nextCursor":null}` for paged collections under the old contract; use `204` only for new operations/versions with consumer support and clear rationale.

### 5.2. Synchronous `200` → asynchronous `202`

Initially:

```http
POST /v1/report-exports HTTP/1.1
Content-Type: application/json

{"period":"2026-11"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"downloadUrl":"/v1/reports/R-42"}
```

Optimized version later:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-42
Content-Type: application/json

{"operationId":"OP-42","status":"queued"}
```

Old clients expecting `downloadUrl` for immediate download will fail. This changes not only the response schema, but also the **completion commitment**. You can support two operation paths (`/reports:sync` and `/report-exports`) or API versions to migrate, provided capacity limits are enforced rather than maintaining an overloaded sync handler forever.

### 5.3. `200`/`201` does not mean every business workflow finished

`201 Created` confirms **a resource was created**, such as a job resource with `status:"queued"`. It does not mean the report is finished. If an API switches from `202` to `201` because it models tasks as resources, verify consumers understand **which resource succeeded** and which postconditions hold.

### 5.4. `206` is not the standard status for ordinary JSON pages

`206 Partial Content` belongs to HTTP range semantics (`Range`, `Content-Range`), and does not naturally mean "this is page 2 of a collection". A response to:

```http
GET /v1/orders?limit=50&cursor=abc HTTP/1.1
```

normally returns `200` with page metadata/cursor. Switching to `206` merely because "not all orders were returned" can break clients, caches, and range-aware intermediaries while failing to implement byte-range semantics. **Application-layer pagination differs from HTTP Partial Content.**

## 6. Changing `404`, `403`, and representing empty result sets

A collection query returning zero elements is usually a **valid result**:

```http
GET /v1/orders?status=cancelled HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"nextCursor":null}
```

It differs from:

```http
GET /v1/orders/ORD-DOES-NOT-EXIST HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type":"https://api.shop.example/problems/order-not-found",
  "title":"Order not found",
  "status":404,
  "code":"ORDER_NOT_FOUND"
}
```

**Changing `200 []` to `404` when a query has no matches** confuses consumers between "no results" and "endpoint/resource does not exist or is hidden". That can cause UI error banners, SDK failures, and wrong retries/alerts.

### 6.1. `403` ↔ `404` carries a security boundary

A provider may return `404` instead of a specific `403` to **avoid disclosing resource existence**, especially for IDs belonging to another tenant. Yet if `404` previously hid existence, switching to `403` with body `"You cannot access order ORD-42"` leaks another user's resource/state. Contracts must define error policies by authorization context.

### 6.2. `410 Gone` and intentional data deletion

`410 Gone` can fit when the server **knows** a resource is permanently gone and intends to communicate that. Never assume every `404` on deleted data should become `410`: deletion reasons, retention, and security may lead the provider to avoid confirming prior existence.

## 7. Changing state errors: `400`, `422`, `409`, `412`, `428`

An API previously returned `400 INVALID_UPDATE` for every invalid update. Later it splits them:

| Case | Commonly considered code | Why |
| --- | --- | --- |
| Unparseable JSON | `400` | Syntax error. |
| Negative `quantity` or unsupported currency | `422` or `400` per contract | Semantic validation. |
| Order already `delivered` when requesting `cancel` | `409` | Business state conflict. |
| Stale `If-Match` | `412` | HTTP precondition failed. |
| API requires `If-Match` yet client omitted it | `428` | Required precondition missing. |
| Same idempotency key with different payload | `409` per contract | Logical operation conflict, not a valid retry. |

Splitting codes may be **semantically cleaner**, yet if old clients rely on `400` to render validation errors and treat `409` as retryable, behavior breaks. Keep old error codes compatible where possible, support new enums in SDKs, or version the behavior.

### 7.1. Do not treat `409` as "always retry"

`409 INSUFFICIENT_STOCK` does not resolve itself after 100 ms. `409 OPERATION_IN_PROGRESS` may require waiting/checking the operation. Both share the same status while requiring different client actions. Therefore, **status + type/code + documented recovery** should stay synchronized; changing one without updating the others leaves the contract incomplete.

### 7.2. `412` does not automatically prove an earlier request succeeded

If `If-Match` mismatches, the server normally skips the precondition-guarded update. Still, the client must inspect actual state, because network failures before receiving an earlier response create other ambiguities. Never replace a stale ETag with a guessed string to force an overwrite.

### 7.3. Default validation semantics are also part of the contract

Switching an endpoint from returning `200` on a missing field (server supplies default) to `422` requiring the field is a **precondition change**, not "just a status tweak". Tightening/loosening validation must be assessed separately from status mapping changes.

## 8. `429`, `503`, timeouts, and changing retry guidance

Suppose the API initially returns:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json

{
  "type":"https://api.shop.example/problems/rate-limit",
  "status":429,
  "code":"RATE_LIMIT_EXCEEDED"
}
```

After a gateway upgrade, the same condition becomes `503 Service Unavailable` without `Retry-After`. Client middleware that retries only `5xx` will suddenly **generate more attempts**, while clients that waited for quota reset lose their signal.

### 8.1. Different failure sources

- **`429`:** caller exceeded a quota/limit on their scope; does not mean the overall service is broken.
- **`503`:** service is temporarily unable to handle requests due to overload/maintenance, even if the caller still has quota.
- **`504` or network timeout:** does not prove whether the business operation failed or committed.

Changing status codes must reflect **actual root causes and published semantics**, not merely a desire to steer retry middleware down a different branch.

### 8.2. For POSTs with side effects

If a client loses the response after `POST /payments`, the server may have committed the payment. Changing the error status or adding `retryable:true` to the body does not create idempotency. You need an **operation ID**, consistent `Idempotency-Key` scoping/TTL/payload rules, reconciliation capability, and retry budgets. An API upgrade changing 503 to 429 must never cause clients to rotate keys on every attempt.

### 8.3. `Retry-After` is a hint, not a reservation

`Retry-After` can be **delay-seconds** or an **HTTP-date** per RFC 9110; it is not a guarantee that retrying after that mark will succeed. If you change how the header is emitted, update SDKs, test parsers, verify clock-skew handling, and apply jittered backoff to avoid thundering herds.

## 9. Error contracts: from human messages to stable machine codes

A structured error using **Problem Details (RFC 9457)**:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-77aa

{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Cannot modify order in current state",
  "status": 409,
  "detail": "Order cannot be cancelled after delivery.",
  "code": "ORDER_STATE_CONFLICT",
  "operation": "cancel_order"
}
```

Here:

- `type` identifies the problem type and can act as a machine-readable discriminator if promised stable by the contract.
- `title` is a short human-readable summary; **never** use it as a logic key.
- `status` mirrors the HTTP status; it should stay consistent with the actual HTTP status.
- `detail` explains a specific occurrence and may change or be localized.
- `code` and `operation` are **API-defined extensions**, not required members in RFC 9457.
- `X-Request-ID` is a diagnostic convention, never an authorization token.

### 9.1. Why not switch on message strings

```typescript
// Anti-pattern: depends on human-readable text.
if (problem.detail === "Order is already delivered") {
  showCannotCancel();
}
```

When language changes or copy is edited, the client branch breaks. Use committed `type` or `code` combined with HTTP status:

```typescript
if (response.status === 409 &&
    problem.code === "ORDER_STATE_CONFLICT") {
  showCannotCancel();
}
```

### 9.2. Do not treat codes as secrets or internal dumps

Error codes must be **stable and publicly meaningful**, yet should not expose DB table names, WAF rule IDs, access tokens, other tenants, or sensitive anti-abuse logic. Keep detailed debug context in access-controlled logs/traces, returning a sanitized correlation ID for support investigation.

## 10. When changing or splitting error codes

An old contract had code `ORDER_INVALID`. Later the team wants to split it into:

```text
ORDER_NOT_CANCELLABLE
ORDER_ALREADY_SHIPPED
ORDER_VERSION_CONFLICT
ORDER_BLOCKED_BY_PAYMENT
```

The new codes help clients pick recovery actions, yet **are not automatically compatible** if old clients recognize only `ORDER_INVALID` and treat unrecognized codes as program bugs.

### 10.1. Three transition strategies

| Strategy | Approach | Benefits | Risks |
| --- | --- | --- | --- |
| **Keep old code, add optional detail field** | `code:"ORDER_INVALID"`, `reason:"ALREADY_SHIPPED"` | Minimal disruption to `code` switches. | New clients must inspect two levels; taxonomy can get messy. |
| **Use new types/codes in a new API version** | `/v2` or separate media type/contract version. | Clear behavioral boundary; clean semantic separation. | Requires maintaining two contracts, migration, and telemetry. |
| **Phased rollout** | Add support/fallbacks in SDKs, notify, then swap codes after window. | Reduces consumer risk; measures adoption. | If clients miss the upgrade window, cutover still breaks them. |

No single strategy fits every system; weigh consumer control, release cadence, security, and upgrade urgency.

### 10.2. Stable code means stable in *meaning*

Keeping `ORDER_INVALID` while changing its meaning from "cannot cancel" to "user unauthenticated" is not compatible just because the string stayed identical. One code must map to a **published set of conditions and recovery actions**. If semantics truly change, introduce a new code and deprecate the old one on a schedule.

### 10.3. Do not collapse every exception into one generic code

`INTERNAL_ERROR` for everything prevents clients from telling fixable input errors, conflicts, quotas, and server failures apart. Conversely, leaking thousands of internal codes creates tight coupling. Design a **right-sized taxonomy**: stable codes at the boundary, clear categories, detailed diagnostics kept internal.

## 11. Collection ordering is part of the contract

Suppose `GET /v1/orders` previously always returned **newest orders first**, because the query used `ORDER BY created_at DESC`. After adding a new index, the database picks a different execution plan and returns rows in `id ASC` order. Even if docs never promised a sort order, customers can still suffer real impact.

### 11.1. Three ways to define ordering

| Approach | Example | When appropriate? |
| --- | --- | --- |
| **No ordering guaranteed** | `items` is an unordered set. | Consumers process each ID independently; never rely on "first item". |
| **Committed default ordering** | `createdAt desc, id desc` when `sort` is omitted. | UIs, chronological sync, pagination needing stability. |
| **Consumer-selected ordering** | `sort=createdAt:desc,id:desc`. | API serves multiple use cases with explicitly indexed queries. |

If an API truly does not guarantee ordering, **state that explicitly**; never use "depends on DB ordering" as a pagination guarantee. For a paginated collection, the provider should choose a **reproducible** ordering so callers do not encounter erratic overlapping pages even on static data.

### 11.2. Filtering does not automatically define ordering

A filter such as `status=paid` only restricts the result set; it **does not define sort order**. A SQL query lacking `ORDER BY` has no guaranteed order, even if test environments happen to return rows sorted by primary key.

### 11.3. Changing default sort is a semantic change

An API defaulted to `createdAt DESC` and switched to `updatedAt DESC`. Partners syncing "newest orders" suddenly see an old edited order jump to page one, pushing other orders down across pages. If business intent needs tracking updates, design a **change feed** or separate update-version sort instead of silently changing the meaning of a creation-ordered list.

## 12. Stable sorting needs a tie-breaker and deterministic sort keys

Ordering solely by `createdAt DESC` can yield multiple records with identical timestamps:

| ID | createdAt |
| --- | --- |
| `ORD-105` | `2026-11-27T09:00:00Z` |
| `ORD-103` | `2026-11-27T09:00:00Z` |
| `ORD-104` | `2026-11-27T09:00:00Z` |

A database is free to return three tied rows in varying orders across queries when sorting only by `ORDER BY created_at DESC`.

Create a **total order** with a deterministic tie-breaker, typically a unique key:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :trusted_tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

When `createdAt` ties, `id` decides placement. Even then:

- `id` must have a **stable, deterministic** comparison order in storage/collation.
- Never assume string IDs like `ORD-10` sort greater than `ORD-9` numerically; lexical order differs. Use a sortable key or numeric column if numeric semantics are needed.
- If a business key is mutable, avoid using it as the tie-breaker for long-lived cursors.
- A tie-breaker guarantees **deterministic order for a fixed dataset**, not snapshot consistency while concurrent inserts/deletes/updates happen.

### 12.1. Changing tie-breakers can also affect clients

If an API previously published `createdAt desc, externalOrderId asc` and switches to `createdAt desc, id desc`, tied timestamps will reorder and page boundaries will shift. Treat that as a contract change and manage cursors/compatibility. If previously only `createdAt desc` was promised with **unspecified tie order**, adding a tie-breaker is usually a safe improvement—still verify what partners actually rely on.

## 13. The `sort` contract: syntax, allowed keys, and direction

Endpoint example:

```http
GET /v1/orders?sort=createdAt:desc,id:desc&limit=50 HTTP/1.1
Authorization: Bearer <access-token>
```

Documentation should specify:

| Rule | Committed example |
| --- | --- |
| **Parameter name** | `sort` is a comma-separated list of `field:direction`. |
| **Allowed fields** | `createdAt`, `updatedAt`, `totalMinor`; `id` may always be appended as server tie-breaker. |
| **Directions** | `asc` or `desc`, case-sensitivity specified by contract. |
| **Default** | When `sort` omitted: `createdAt:desc,id:desc`. |
| **Multi-field precedence** | Compare first field; ties use subsequent fields. |
| **Null ordering** | `NULLS LAST` in both directions if supported and published. |
| **Data types** | Money is numeric, time is instant, IDs are opaque with defined ordering. |
| **Invalid sort** | `400` or `422` with `INVALID_SORT`; never silently drop fields. |
| **Cursor binding** | Cursors are valid only with matching filter, sort, tenant, and page policy. |

Never interpolate `sort` directly from requests into SQL identifiers. Map fields and directions via an **allowlist** to prevent injection; field-level authorization also restricts sortable fields. Never let users sort by secret columns (e.g., internal risk scores) if result order could leak values.

### 13.1. Sorting by computed values

Adding `sort=relevance`, `sort=distance`, or `sort=stockAvailable` can be CPU/DB-heavy and cause rapidly shifting pages. Contracts must specify semantics, precision, nulls, secondary keys, rate/cost limits, and **cursor supportability**. Do not promise keyset pagination on an unstable sort without an appropriate version/checkpoint.

### 13.2. Locale, collation, and case sensitivity

A customer list sorted by `name` can reorder after Unicode/ICU upgrades, collation changes, or locale changes:

```text
name ASC under Vietnamese collation
name ASC under binary code-point order
name ASC under case-insensitive collation
```

Results are not always identical. If alphabetical ordering by name is a compatibility promise, document collation/locale/version when needed, or commit only to system-independent business ordering. **Never use a normalized display name as an immutable ID**; two names can collide after normalization.

## 14. Sorting by time, nulls, and precision

For timestamps, distinguish:

- `createdAt`: server time when the resource was created.
- `updatedAt`: time of last modification, continuously updated.
- `eventOccurredAt`: externally reported event time, potentially delayed or skewed.
- `ingestedAt`: time the service received the event.

### 14.1. Sort by time instant, not arbitrary strings

```text
2026-11-27T10:00:00+07:00
2026-11-27T03:00:00Z
```

Both strings represent **the same instant**. When sorting by timestamp, contracts should define comparison by normalized instant, not lexical string comparison across differing offsets. If business requirements demand sorting by local wall time, define timezones and DST ambiguity handling.

### 14.2. Null ordering and absent fields

If `shippedAt` is unset, switching between `NULLS FIRST` and `NULLS LAST` can move an order from the last page to the first page once shipped. Changing the null-ordering policy from `nulls last` to `nulls first` alters page contents even if it is "just a default change". Keep SQL, cursor encoding, and client expectations aligned.

### 14.3. Precision

If an API used seconds and upgrades to milliseconds, orders that previously tied now have distinct orders. This may be a **valid improvement yet affects tie-breakers and cursors**, especially if clients checkpoint timestamps without IDs. Plan compatibility and test records at time boundaries when changing precision/format.

## 15. Offset/page pagination: simple yet limited

An API may use:

```http
GET /v1/orders?page=3&limit=50&sort=createdAt:desc,id:desc HTTP/1.1
Authorization: Bearer <access-token>
```

If `page` is 1-based, the offset of page 3 is:

```text
offset = (page - 1) × limit = (3 - 1) × 50 = 100
```

SQL example:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :trusted_tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

### 15.1. Contracts must state clearly

- Whether `page` starts at **0 or 1**; `offset` is record count, not page number.
- Default, minimum, and maximum `limit`, and what happens when exceeded (reject or clamp).
- Default sort and tie-breaker.
- Semantics of `total`: exact, approximate, or snapshot count?
- Last page, empty page, offset past end, and paging after deletions.
- Filters, tenant scope, authorization, and invalid parameters.
- Consistency rules when the collection changes between requests.

### 15.2. Deep offsets can be expensive

With many database/index plans, `OFFSET 1000000` forces the engine to scan and discard huge numbers of rows before returning a small page. Exact cost depends on query planner, indexes, filters, and storage. Never promise constant latency for deep pages without benchmarking.

### 15.3. Risk of data shifting between pages

Client reads page 1 newest-first:

```text
Page 1 (limit=3): [A, B, C]
Expected Page 2:  [D, E, F]
```

Before page 2, a new order `X` is inserted at the top:

```text
New list:        [X, A, B, C, D, E, F]
Page 2 offset=3: [C, D, E]    // C is duplicated
```

If an item at the front is deleted, the client can **skip** the item that used to sit at the start of the next page. This is an **inherent consequence of mutable collections + offset**, not merely a SQL bug.

## 16. Cursor/keyset pagination: shifting continuation from page numbers to positions

With sort `createdAt DESC, id DESC`, a cursor can encode the key of the last returned item:

```http
GET /v1/orders?limit=3&sort=createdAt:desc,id:desc HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-108","createdAt":"2026-11-27T09:15:00Z"},
    {"id":"ORD-107","createdAt":"2026-11-27T09:10:00Z"},
    {"id":"ORD-106","createdAt":"2026-11-27T09:10:00Z"}
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "opaque-cursor-example"
  }
}
```

Next page:

```http
GET /v1/orders?limit=3&sort=createdAt:desc,id:desc&cursor=opaque-cursor-example HTTP/1.1
Authorization: Bearer <access-token>
```

A cursor is a **continuation token**: the server defines where to resume, the tie-breaker algorithm, filter/scope binding, and validity lifetime. Consumers must not edit or guess tokens from `id` if the contract marks them opaque.

### 16.1. Illustrative keyset SQL

When both timestamp and ID sort descending:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND (
    created_at < :cursor_created_at
    OR (
      created_at = :cursor_created_at
      AND id < :cursor_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

This predicate requires the **exact same collation, timestamp type, null policy, and sort semantics** between cursor creation and subsequent queries. This template fits **one specific ordering**; do not copy it blindly for `amount ASC` or other multi-field sorts.

`:limit_plus_one` is typically `limit+1` so the server knows whether more items follow and sets `hasNextPage` accurately; never expose the extra item or miscalculate when authorization/filters apply.

### 16.2. Cursors are not snapshot magic

Keyset pagination reduces duplicate risk when new rows insert ahead of the cursor and is usually more efficient than deep offset on matching indexes. However, it **does not automatically guarantee every record is seen exactly once** if sort keys mutate, records delete, or rows are inserted before the cursor position.

To scan an immutable dataset as of a point in time, you need snapshots/as-of versions, change feeds, or a dedicated consistency protocol.

## 17. Switching from page/offset to cursor: where does it break?

| Aspect | Old API | Cursor API | What must be preserved/migrated |
| --- | --- | --- | --- |
| Request | `page=4&limit=50` | `cursor=...&limit=50` | Old clients need a continuation path. |
| Position | Page number/offset. | Opaque token bound to order/filter. | Never silently drop `page`. |
| Sort | Might default to createdAt. | Usually requires stable total order. | Define tie-breakers and defaults. |
| Response | `items,page,total`. | `items,pageInfo.nextCursor`. | SDKs must read new schema and stop rule. |
| Deep navigation | Jump directly to page 100 if supported. | Usually sequential forward from cursor. | "Go to page N" UIs may need redesign. |
| Consistency | Can shift on inserts/deletes. | Fewer shifts yet still mutable. | Document snapshot guarantees. |
| Retention | Offsets need no token version. | Cursors can expire. | TTLs, error codes, and recovery. |
| Count | Often returns `total`. | May omit exact total. | UIs and consumers must adapt. |

### 17.1. Anti-pattern: accepting the old parameter and silently ignoring it

```http
GET /v1/orders?page=20&limit=50 HTTP/1.1
```

The new server ignores `page` and always returns page 1. A looping client receives the same 50 orders infinitely, creating duplicate processing and burning quota. **Never change old parameter semantics unannounced**; if unsupported, return a structured error or maintain the promised v1 handler.

### 17.2. Two migration options

**Option A — Parallel support on the same version:**

```text
GET /v1/orders?page=3&limit=50        → legacy page/offset
GET /v1/orders?cursor=abc&limit=50     → keyset cursor
GET /v1/orders?page=3&cursor=abc       → 400 INVALID_PAGINATION_MODE
```

Requires clear semantics when both are omitted, plus explicit sorting and response schemas per mode. Never silently combine `page` and `cursor` into an unexplainable position.

**Option B — New endpoint version:**

```text
GET /v1/orders?page=3&limit=50        → keeps legacy contract
GET /v2/orders?cursor=abc&limit=50     → cursor-first contract
```

Clearer when response shapes and semantics shift substantially, though it carries maintenance, migration, and dual-policy costs during overlap.

### 17.3. Clients cannot arbitrarily "convert offset into cursor"

To jump to page 100 with cursors, clients normally cannot compute a cursor from the number 100 and must walk pages or call a separate "seek"/indexed endpoint. Do not market this migration as "just renaming a query parameter".

## 18. Opaque cursors: binding, expiry, encoding, and security

A continuation token may hold **internal state**:

```json
{
  "sort": ["createdAt:desc", "id:desc"],
  "lastCreatedAt": "2026-11-27T09:10:00Z",
  "lastId": "ORD-106",
  "filterHash": "digest-of-canonical-filter",
  "tenantScope": "tenant-internal-key",
  "snapshot": "snapshot-or-watermark",
  "issuedAt": "2026-11-27T09:15:00Z",
  "expiresAt": "2026-11-27T10:15:00Z",
  "version": 2
}
```

**This illustrates logical content, not a token to return raw.** Public cursors should be opaque and reveal no PII/secrets if decoded. Base64 is **encoding**, not encryption or authentication. If tokens carry sensitive state, encrypt appropriately or store state server-side; if clients could tamper with tokens, add HMAC/signatures or authoritative validation per threat model.

### 18.1. What a cursor should bind to

1. **Identity/tenant scope** from authentication, never trusting caller-supplied `tenantId`.
2. **Resource/endpoint**: a `/orders` cursor cannot be reused on `/customers`.
3. **Filter/query semantics**: `status=paid` differs from `status=cancelled`.
4. **Sort field/direction/collation**: a `createdAt desc` cursor cannot serve `amount asc`.
5. **Page-size policy** when the contract fixes limits (or permits changes by rule).
6. **Snapshot/watermark**, if the API promises snapshots.
7. **Version/TTL/key rotation** so the provider can upgrade algorithms safely.

### 18.2. Modifying a cursor does not grant broader access

If a token holds an unsigned Base64 `tenantId`, an attacker can swap in another tenant. The backend must **always** bind queries/authorization to the trusted principal, not merely verify that a token parses. HMACs hinder tampering yet **never replace authorization**.

### 18.3. Expired/invalid cursor errors carry semantics

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type":"https://api.shop.example/problems/invalid-cursor",
  "title":"Invalid cursor",
  "status":400,
  "code":"INVALID_CURSOR"
}
```

For expired tokens, an API may emit a distinct `code:"CURSOR_EXPIRED"` and status per contract (e.g., `400`, or `410` if resource/expiry semantics fit). **There is no single mandatory HTTP status for all expired cursors.** What matters is giving clients a recovery path: restart scanning, acquire a new snapshot, or reconcile checkpoints without dropping or duplicating business effects.

### 18.4. Tokens can be sensitive data

Do not log raw cursors if they contain positioning, filter, or tenant state. URL query strings can leak into access logs, analytics, browser histories, and referrers. Consider TTLs, encoding/encryption, redaction, and `Referrer-Policy`; never embed access tokens inside cursors or treat cursors as auth credentials.

## 19. Pagination under data mutation: duplicates, misses, and checkpoints

Three distinct scenarios:

### 19.1. New inserts ahead of the scanned position

Offset may repeat items from the prior page. Keyset on `createdAt desc,id desc` after `C` usually **does not repeat A/B/C** when a new record inserts at the head, yet the new record `X` ahead of the cursor **is absent from the rest of the scan**. If the goal is "every record existing by completion time", a different mechanism is required.

### 19.2. Updating the sort key of an unscanned record

If sorting by `updatedAt desc`, a record on page 5 may be updated and jump to the top before the client reaches page 5. A keyset cursor resuming from the old position can **skip** that record entirely. For syncing, use a **sequence-ordered change log/cursor** or snapshots/versions instead of assuming keyset over a mutable sort key is complete.

### 19.3. Deletions and visibility changes

A deleted record or one whose read access was revoked between pages can disappear. If caller permissions narrow, pagination must never continue serving unauthorized records just because an older snapshot included them; policies must define per-request authorization and consistency trade-offs.

### 19.4. "Exactly once" requires a clear scope

A cursor advances traversal, yet does not promise exactly-once business processing. A client can time out **after processing a page yet before saving its checkpoint**, then retry and receive the same page again. Consumers must **deduplicate by stable resource ID/event ID** and store checkpoints atomically with business effects or reconcile.

## 20. Snapshots, watermarks, and change feeds: pick guarantees matching the problem

| Model | Goal | Guarantees/limits |
| --- | --- | --- |
| **Best-effort live pagination** | Browse mutating data. | May encounter inserts/deletes/position shifts; publish guarantee level. |
| **Snapshot pagination** | Scan a consistent dataset as of a point. | Needs snapshot ID/retention or storage support; adds cost. |
| **Watermark + keyset** | Scan data bounded by upper time/sequence. | Late-arriving or updated timestamps may need reconciliation. |
| **Change feed / event cursor** | Sync changes by sequence/version. | Needs ordering, retention, replay, and delete/tombstone handling. |
| **Export job** | Produce large artifact with manifest/digest/version. | Has latency before download, plus storage and access controls. |

### 20.1. Snapshot consistency has a cost

Holding a DB transaction snapshot open while a client pages through millions of rows over HTTP incurs MVCC overhead, retains locks/version history, or risks timeouts. Alternatively, generate a **snapshot/export artifact** for stable paging/downloading, or persist snapshot tokens/state with TTLs. Budget CPU/storage/retention instead of promising infinite snapshots.

### 20.2. Watermarks have defined meanings, not arbitrary "now"

`asOf=2026-11-27T09:00:00Z` could mean data effective at that instant, or data ingested before that cutoff. With late events, those differ. Contracts must specify **clock/sequence authority**, timezones, tie-breakers, and handling of identical timestamps.

### 20.3. Do not treat `total` as proof of a snapshot

Even if a response includes `total:125`, subsequent pages may execute over changing data. `total` is merely a count at **one moment/condition**, not proof every page shares one snapshot. For exact snapshot counts, pair with a snapshot identifier and consistent query rules.

## 21. Page size, total count, and termination conditions

A well-designed paged response returns more than `items`:

```json
{
  "items": [
    {"id":"ORD-17"},
    {"id":"ORD-16"}
  ],
  "pageInfo": {
    "limit": 2,
    "hasNextPage": true,
    "nextCursor": "cursor-2"
  },
  "total": {
    "value": 1245,
    "accuracy": "estimated"
  }
}
```

Here `total` is an object distinguishing **estimated** from exact counts. That is an **illustrative new schema**; if an old API returned integer `total:1245`, changing it to an object is breaking and needs migration.

### 21.1. Stop on `nextCursor` or `items.length`?

`items.length < limit` does not always mean the end of data. A server may return fewer items than `limit` due to post-auth filtering, adaptive page sizing, or quotas, while more pages remain. With cursor APIs, consumers should **rely on `hasNextPage`/`nextCursor` per contract**, not array length unless promised.

### 21.2. Final cursor is often null, but must be specified clearly

```json
{"items":[],"pageInfo":{"hasNextPage":false,"nextCursor":null}}
```

If an API previously **omitted the field** on the last page, switching to `null` can break strict deserializers or `"nextCursor" in response` checks. You can make the field optional/nullable in OpenAPI with compatible design, yet never assume both behave identically across all SDKs.

### 21.3. Page size limits and defaults

Lowering max `limit` from 500 to 100 can:

- Cause old requests to receive `400`.
- When silently clamped by the server, trick clients checking `items.length == 500` into stopping early and **dropping data**.
- Increase round trips/quota consumption for full-scan jobs.

Publish `min`/`max`/default, over-limit behavior, applied count in responses, and upgrade guidance. Resource protection changes must balance **fairness, compatibility, and safety**; do not keep outage-inducing thresholds just because clients used them.

### 21.4. Exact, estimated, or omitted counts

`COUNT(*)` on huge tables with filters/row-level auth can be expensive or leak unauthorized dataset sizes. Cursor APIs may omit totals or return clearly labeled estimates. **Never switch `total:1000` from exact to estimated while keeping the old promise**; "last page" UIs or reconciliations will break.

## 22. Empty pages, last pages, `206`, and link descriptions

A paginated API must separate **valid GET query results** from **transport or business contract errors**.

### 22.1. An empty collection does not mean resource not found

```http
GET /v2/orders?limit=3&status=shipped HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "pageInfo": {"hasNextPage":false,"nextCursor":null}
}
```

A `200` with an empty collection is valid; `404` belongs to missing targets or targets hidden per policy. Changing `200 []` to `404` for "no matching filters" makes jobs treat normal completion as an error.

### 22.2. The last page is not an error and need not be empty

```json
{
  "items": [{"id":"ORD-17"}],
  "pageInfo": {"hasNextPage":false,"nextCursor":null}
}
```

Even when `limit=50` and 1 item returns, the final page is a **successful data page**, needing neither `204`, `206`, nor `416`. Never force clients to fetch one extra empty page to learn they reached the end.

### 22.3. `206 Partial Content` differs from application-layer pages

`206` is for HTTP range requests on a selected representation using `Range`/`Content-Range` semantics. A cursor API returning one logical page of a collection via `GET /orders?cursor=...` normally returns `200`; **never switch 200 to 206 just because more pages exist**.

### 22.4. `Link` headers and body metadata

To advertise the next page via HTTP link relations:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v2/orders?limit=50&cursor=opaque-next>; rel="next"

{"items":[{"id":"ORD-1"}],"pageInfo":{"hasNextPage":true,"nextCursor":"opaque-next"}}
```

**`Link` per RFC 8288** expresses link relations. Contracts must specify whether `Link`, `pageInfo`, or both are canonical; if both appear, they must **point to the exact same continuation**. For absolute links, clients must verify trusted origins before sending credentials, never forwarding tokens to untrusted hosts.

## 23. Caching, ETag, and versioning a data page

Pagination interacts subtly with caching:

- Page 1 changes when new records arrive; ETags/cached bodies change.
- Cursor pages may carry snapshots/watermarks and TTLs.
- Filters, sorts, tenants, and authorization affect representations.
- Cache variants depend on `Accept`/`Accept-Encoding` and any selection headers.

### 23.1. Public cache vs private data example

A stable public catalog may allow caching:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-page-1-v18"
Cache-Control: public, max-age=120
```

User/tenant-scoped orders require stricter policy:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "orders-tenant-page-v27"
Cache-Control: private, no-store
```

`private` forbids shared caches from reusing responses; `no-store` forbids caching altogether. For auth-sensitive data, never assume `Vary: Authorization` alone guarantees safe access control. Verify cache-layer permissions and tenant isolation.

### 23.2. ETags bind to snapshot/page representations

A client sends:

```http
GET /v2/orders?cursor=abc&limit=50 HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "orders-page-abc-v27"
```

If the representation is unchanged and cache policy permits, the server may return `304 Not Modified`; `304` carries no JSON body. Yet an empty `304` **differs** from a `200` page with `items:[]`. Clients must match the right cached page variant, user scope, and cursor. Never return `304` across tenants because an ETag string happens to collide.

### 23.3. `Vary` does not cover query variations

Query strings (`filter`, `sort`, `cursor`) belong to the target URI and normally form part of the cache key; `Vary` describes differences from **request header fields**. A gateway mis-canonicalizing query params could make `?sort=asc` and `?sort=desc` share a cache entry—a severe bug. Verify actual cache keys, percent encoding, repeated query parameters, and security scopes.

### 23.4. Expiring cursors can break cached pages

A cached page fresh for 5 minutes whose `nextCursor` expires after 1 minute traps consumers mid-scan. If publishing cursor TTLs, coordinate caching policies or restart/reconciliation guidance. Never promise "1-hour cache" for a page chain whose continuation tokens live 30 seconds without recovery support.

## 24. API versioning: when must versions be separated?

Versioning is a **tool for organizing breaking changes**, not a substitute for compatibility analysis. Common mechanisms:

| Method | Example | Benefit | Trade-off |
| --- | --- | --- | --- |
| **Path** | `/v1/orders` and `/v2/orders` | Easy to spot, route, and document. | New URLs, risk of endpoint duplication. |
| **Media type parameter** | `Accept: application/vnd.shop.orders+json;version=2` | Keeps paths stable, uses content negotiation. | SDKs/proxies/caches need exact negotiation and `Vary`. |
| **Header contract version** | `Api-Version: 2026-11-27` per provider convention. | Preserves URIs; flexible for date versions. | Custom header must be understood by clients/gateways; logs/caches/SDKs must track it. |
| **Operation-specific endpoint** | `/orders/export-jobs` instead of sync export. | Expresses new behavior with distinct domain semantics. | Additional resources/operations and migration logic. |
| **Parallel opt-in feature** | `pagination=cursor` while legacy `page` stays supported. | Gradual migration with telemetry. | System maintains two modes for a period. |

**HTTP and REST impose no single mandatory versioning style.** An API may choose path versioning for major breaking changes while allowing additive changes within a version. Nor is a version bump required merely for adding an error code for a new failure condition already allowed by the old contract.

### 24.1. What belongs together across a version boundary?

If simultaneously changing:

1. `200` → `202` for exports.
2. `page`/`total` → `cursor`/`pageInfo`.
3. Error codes from `ORDER_INVALID` to detailed codes.
4. Default sort from `createdAt desc` to `updatedAt desc`.

versioning helps consumers adopt a **coherent contract bundle**. Still, bundling too many changes slows migration: consider splitting by operation, supporting incremental migration, and publishing a behavior matrix.

### 24.2. Never use versioning to postpone security fixes

If v1 leaks cross-tenant data, never keep the vulnerability open until every client upgrades to v2. Fix the security invariant and coordinate with customers even if v1 behavior changes; label it clearly as a **security fix** and provide remediation guidance.

### 24.3. Versions must be verifiable where consumers look

If a client sends `Api-Version: 2`, the gateway strips the header, and origin executes v1, debugging becomes painful. Contracts should expose response/diagnostic versions where helpful, run contract tests through the real routing path, and log versions without PII. Shared caches/proxies must partition cache entries by the selected version.

## 25. Deprecation, Sunset, and migration timelines

A breaking change may follow **announce → run in parallel → warn → cut over → retire**.

```mermaid
flowchart LR
    A["Announce changes and semantics"] --> B["Let consumers test v2 / cursor"]
    B --> C["SDK + contract tests + telemetry"]
    C --> D["Parallel support period"]
    D --> E["Warn clients still on legacy"]
    E --> F["Sunset on schedule if eligible"]
    F --> G["Controlled retirement"]
```

### 25.1. Deprecation differs from removal

- **Deprecated**: old operation/field/mode still works, yet new integrations should avoid it; replacement is planned.
- **Sunset**: provider expects to stop serving the resource/behavior at a published timestamp.
- **Removed**: old contract is gone; clients must have migrated.

RFC 9745 defines the HTTP `Deprecation` field to signal resource/context deprecation; RFC 8594 defines `Sunset`. Adding headers alone does not make consumers compatible: you also need docs, SDKs, notices, deadlines, and migration support.

Illustrative example once a provider chooses dates:

```http
HTTP/1.1 200 OK
Deprecation: @1796083200
Sunset: Fri, 31 Dec 2027 23:59:59 GMT
Link: <https://api.shop.example/docs/migrate-pagination-v2>; rel="deprecation"
```

`Deprecation` uses Structured Field Date syntax (`@` + Unix seconds), whereas `Sunset` uses HTTP-date per its specification. **Dates are examples only**; verify exact timestamps/timezones, validity, and specifications when implementing. `Link` here points to migration docs; if custom link relations are used, document them accurately.

### 25.2. Migration plans must define concrete actions

A notice saying "v1 retires next year" is insufficient. Include:

- Mapping table of differences in HTTP statuses/errors/sorting/pagination.
- Sample v2 endpoints/SDKs, migration code, and testing instructions.
- Reconciliation procedures when old checkpoints become invalid.
- Parallel v1 support duration, contacts, and extension request process.
- Adoption metrics, traffic by version/client, and rollback triggers.
- Rules while v1 and v2 operate concurrently on **the same business resources**.

### 25.3. Never cut over on calendar date alone

If Sunset arrives while 30% of critical payment integrations have not upgraded, controlled postponement, adapters, or other safe mitigations may be necessary. Conversely, if an old version breaks security, it cannot linger indefinitely. Decide based on risk, customers, support capacity, and company policy.

## 26. A consistent new contract: OpenAPI 3.1

The example below specifies a **cursor-first collection** with default sort, `200` for empty pages, error codes, and invalid-cursor handling. It does **not** describe legacy v1; keep a separate v1 spec and test suite while v1 remains supported.

```yaml
openapi: 3.1.0
info:
  title: Orders API - cursor contract
  version: 2.0.0
servers:
  - url: https://api.shop.example/v2
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, createdAt, status]
      properties:
        id:
          type: string
          description: Opaque ID; do not infer sorting from ID format.
        createdAt:
          type: string
          format: date-time
        status:
          type: string
          enum: [created, paid, shipped, cancelled]
    PageInfo:
      type: object
      required: [hasNextPage, nextCursor, limit]
      properties:
        hasNextPage:
          type: boolean
        nextCursor:
          type: [string, "null"]
          description: >
            Opaque cursor bound to caller, filter, sort and policy.
            Null when no next page remains per contract.
        limit:
          type: integer
          minimum: 1
          maximum: 100
    OrderPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/Order"
        pageInfo:
          $ref: "#/components/schemas/PageInfo"
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Stable application extension, not required by RFC 9457.
paths:
  /orders:
    get:
      summary: List orders by cursor
      description: >
        Default sorting: createdAt DESC, id DESC.
        Sorting is deterministic for a fixed authorized result set;
        this endpoint does not promise a frozen snapshot unless an
        explicit snapshot contract is used. Empty pages return
        200 with items: [] and nextCursor: null.
        Changing sort/filter requires a new cursor sequence.
      operationId: listOrders
      security:
        - bearerAuth: []
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 50
          description: Server validates instead of silently clamping.
        - name: sort
          in: query
          required: false
          schema:
            type: string
            enum:
              - createdAt:desc,id:desc
              - createdAt:asc,id:asc
            default: createdAt:desc,id:desc
          description: Secondary id provides a deterministic tie-breaker.
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [created, paid, shipped, cancelled]
        - name: cursor
          in: query
          required: false
          schema:
            type: string
          description: >
            Opaque continuation token. Do not modify or reuse
            across tenants, filters, sorts or endpoint versions.
      responses:
        "200":
          description: A page of orders, including empty pages.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderPage"
        "400":
          description: Invalid sort, limit, or cursor.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "401":
          description: Missing or invalid credentials.
        "403":
          description: Insufficient permissions for this query.
        "429":
          description: Rate quota exceeded.
          headers:
            Retry-After:
              schema:
                type: string
              description: Optional; delay-seconds or HTTP-date.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "503":
          description: Service temporarily unavailable.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
```

### 26.1. OpenAPI cannot enforce the entire contract automatically

Schemas check types/ranges/codes, yet cannot guarantee on their own that:

- Queries actually run `ORDER BY createdAt DESC, id DESC`.
- Cursors are cryptographically signed or bound to tenant/filter.
- Cross-tenant rows/counts/caches never leak.
- Limits hold accurately under authorization filtering.
- Clients lose no data under concurrent updates per snapshot promises.
- HTTP gateways always return Problem Details bodies as the application intends.

Those require **contract tests, integration tests, security tests, and observability**.

### 26.2. While v1 and v2 run concurrently

Do not merely change `info.version` from `1.0.0` to `2.0.0` in one file and delete `page`. Maintain two contract artifacts or explicit version/mode specs, ensuring routing and SDK generation never mix schemas across versions. For header-versioned APIs, document values, defaults/fallbacks, `Vary`/caching, and unsupported-version handling.

## 27. Client SDKs must branch by status and contract, not guess

An illustrative TypeScript helper for safely reading responses:

```typescript
type Problem = {
  type?: string;
  title?: string;
  status?: number;
  code?: string;
  detail?: string;
};

async function readMaybeProblem(response: Response): Promise<Problem> {
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/problem+json")) {
    return {};
  }
  try {
    return await response.json();
  } catch {
    return {};
  }
}

async function fetchOrderPage(url: string, token: string) {
  // Token may only be sent to trusted HTTPS API origin.
  const trustedOrigin = new URL("https://api.shop.example").origin;
  const target = new URL(url, trustedOrigin);
  if (target.protocol !== "https:" || target.origin !== trustedOrigin) {
    throw new Error("Untrusted orders URL");
  }
  const response = await fetch(target, {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json"
    },
    redirect: "error"
  });

  if (response.status === 200) {
    const page = await response.json();
    if (!Array.isArray(page.items) ||
        typeof page.pageInfo?.hasNextPage !== "boolean") {
      throw new Error("Unexpected page schema");
    }
    return page;
  }

  if (response.status === 204) {
    // Contract v2 does not promise 204 for collections.
    // Do not call response.json() on an absent body.
    throw new Error("Unexpected 204 in v2 listOrders");
  }

  const problem = await readMaybeProblem(response);
  if (response.status === 429 || response.status === 503) {
    // Production needs Retry-After parsing, budget, jitter, deadline.
    throw new Error("Deferred: " + (problem.code ?? response.status));
  }
  if (response.status === 400 && problem.code === "CURSOR_EXPIRED") {
    throw new Error("Cursor expired; restart with reconciliation");
  }
  if (response.status === 400 && problem.code === "INVALID_SORT") {
    throw new Error("Fix sort parameter");
  }
  throw new Error("HTTP " + response.status);
}
```

**This is a contract-reading illustration, not a production SDK.** It omits request timeouts, full error taxonomy, structured exceptions, retry schedulers, and pagination loops. Compatibility decisions must follow the **invoked version**, not "if the body has field X, assume it is v2".

### 27.1. Handling unknown error codes

SDKs should include:

- Known branches by `HTTP status + problem type/code`.
- A fallback branch preserving status, unknown code, request ID, and sanitized diagnostics.
- **Cautious** retry behavior: never auto-retry non-idempotent POSTs on an unrecognized code.
- No spurious parser crash merely because the provider added an optional extension.

This does not mean accepting arbitrary changes blindly; fallbacks prevent total crashes and feed telemetry to catch contract drift.

### 27.2. Pagination consumers use continuations, never incrementing cursors

```typescript
async function readAllOrders(
  firstUrl: string,
  token: string,
  buildNextUrl: (cursor: string) => string
) {
  const seen = new Set<string>();
  const items: Array<{ id: string }> = [];
  let url = firstUrl;
  const maxPages = 1000; // Guard against runaway loops.

  for (let pageNumber = 0; pageNumber < maxPages; pageNumber++) {
    const page = await fetchOrderPage(url, token);
    for (const order of page.items) {
      if (!seen.has(order.id)) {
        seen.add(order.id);
        items.push(order);
      }
    }

    if (!page.pageInfo.hasNextPage) return items;
    const cursor = page.pageInfo.nextCursor;
    if (typeof cursor !== "string" || cursor.length === 0) {
      throw new Error("Invalid continuation contract");
    }
    url = buildNextUrl(cursor); // Keep same filter/sort/scope.
  }
  throw new Error("Exceeded safe pagination limit");
}
```

This example keeps all items in memory for brevity; for huge datasets, **stream records to storage**, persist authoritative checkpoints, and deduplicate durably instead of holding millions of IDs in RAM. Never construct `buildNextUrl` via unencoded string concatenation or trust absolute links without origin checks.

### 27.3. Deduplicating by ID alone does not handle updates

If a record changes between two pages, deduplicating solely by ID misses **the newer version of that record**. Proper syncing usually requires `(id, version)` or change sequences, watermarks, event IDs, and defined "last write wins/merge" rules. That is distinct from paging through a collection without repeating IDs.

## 28. Safe deployment sequence from old version to new

Changing all four contract surfaces at once requires an **observable migration plan**:

1. **Step 1 — Capture the v1 contract.** Record examples/statuses/error codes, default sorts, tie-breakers, page numbering, total semantics, and real consumer assumptions. Write golden contract tests for current behavior.
2. **Step 2 — Define v2 by scenarios.** Write a "request → HTTP status/body/headers/client action" table and data consistency guarantees. Clarify old/new status and code mappings.
3. **Step 3 — Offer early testing.** Preview/staging/sandbox APIs with stable fixtures, error data, and pagination mutation tests; run new SDKs in parallel.
4. **Step 4 — Opt-in/parallel run.** Keep v1 routes/modes while enabling v2 for ready partners. Never flip all callers overnight by default.
5. **Step 5 — Measure adoption and regressions.** Track 204 parse errors, 4xx/5xx retries, duplicate pages, cursor expiry, skipped records, and helpdesk tickets per client/version.
6. **Step 6 — Announce deprecation/sunset.** Publish docs, dates, fallbacks, rollbacks, and support; resolve exceptions for un-migrated clients before shutting down v1.
7. **Step 7 — Controlled cutover.** Verify SLOs, security, data completeness, checkpoint migration, and rollback paths without duplicating side effects.

Small APIs may not need full parallel environments, yet **must never compromise data correctness when real consumers exist**. In particular, breaking pagination can stall sync jobs on page one with zero HTTP errors.

### 28.1. Migrating old checkpoints to new cursors

If a client is on v1 `page=103`, you cannot always derive an equivalent `nextCursor` while data is mutating. Options:

- Let the client finish its current scan on v1 and start its next scan on v2.
- Provide a "seek after resource ID/time" endpoint if semantics can be preserved.
- Take a snapshot and issue a cursor anchored to that known snapshot.
- Restart on v2 with deduplication + reconciliation instead of pretending the two positions match.

**Never alter checkpoints silently** if transactions/events risk getting dropped. For financial sync, keep business references/sequences and reconcile counts/amounts post-migration.

### 28.2. Reducing risk with adapters

A v1 adapter can keep returning `page`/`total` to legacy callers by querying v2 internally, yet **emulating random-access offsets over sequential cursors** can be very costly and lose snapshots. Never advertise an adapter as equivalent unless it upholds old guarantees; cap deep offsets, offer an export alternative, or retain legacy implementations during transition.

## 29. Compatibility testing: test behavior, not just JSON Schema diffs

A good contract test answers **"for the same request, does the consumer still make the right decision?"** JSON response snapshots alone miss sort changes, duplicate payment retries, or filter mismatches in cursors.

### 29.1. HTTP status and error code test matrix

| Scenario | Old contract / change | Test expectation |
| --- | --- | --- |
| Empty collection | `200` + `items:[]` | V1 retains valid body; does not unexpectedly return `204`. |
| Bodyless update | Promised `204` | Returns no JSON body on `204`; SDK does not parse body. |
| Resource creation | `201` + `Location` | Defines created resource and business state. |
| Sync to async switch | `200` → `202` on v2 | V2 provides operation ID/monitoring and clients poll terminal outcome; v1 unchanged. |
| Collection page | `200` logical page | Never misuses `206` HTTP byte range. |
| Item not found | `404` | Never confused with `200 []` on empty queries. |
| Cross-tenant item | `403`/`404` per security policy | Leaks neither existence, state, nor unauthorized tenant. |
| Invalid JSON | `400` | Client recognizes invalid request; no infinite retries. |
| Semantic validation | `400`/`422` per contract | Error codes, error schemas, and SDK branches align. |
| State conflict | `409` + code | No blind retries; returns workflow resolution hint. |
| Stale ETag | `412` | `If-Match` fails; update not committed. |
| Missing precondition | `428` | Client learns `If-Match` is required. |
| Quota exhausted | `429`/`Retry-After` | Client backs off; does not switch to auth `403` unannounced. |
| Overload | `503` | Client handles as transient per policy, not personal quota. |
| POST timeout | `504` or lost response | Idempotency/operation lookup prevents duplicate side effects. |
| Problem Details | `type`, `title`, `status`, extensions | Stable `type`/`code`; text localizable without breaking clients. |
| Unknown error code | New code | SDK falls back safely; never treats unknown errors as business success. |
| Gateway-generated errors | Reverse proxy returns HTML/plaintext `502/503/504` | SDK does not assume every error is JSON Problem Details. |

### 29.2. Sort and pagination test matrix

| Case | Condition | Expectation |
| --- | --- | --- |
| Default sort | `sort` omitted | Matches published default even after index/DB plan changes. |
| Tie-breaker | Multiple records share `createdAt` | Deterministic order via secondary ID key. |
| ASC/DESC | Opposite sort directions | Cursor queries/keyset predicates match direction. |
| Invalid sort | `sort=privateRiskScore` | Rejected or handled via allowlist; no SQL injection/leakage. |
| Nulls | Multiple `shippedAt=null` | Null ordering matches contract. |
| Time offsets | Same instant in different timezones | Sorted by instant if contract specifies. |
| Page numbering | `page=0`/`page=1` | Accurate 0-based/1-based indexing, no off-by-one. |
| Deep offset | `page=10000` | Performance, limits, and errors clearly published. |
| Default limit | `limit` omitted | Applies default; response metadata reflects it accurately. |
| Max limit | `limit` exceeds max | Rejected or clamped **exactly as published**, no silent data loss. |
| Empty page | No results | `200` + `items:[]` + terminal continuation per v2. |
| Non-empty last page | Single remaining record | `hasNextPage:false` without extra empty-page call. |
| Cursor continuation | Filter/sort unchanged | No dropped/duplicated records on static dataset. |
| Cursor vs filter | Change `status=paid` with old cursor | Token rejected or explicitly reset per contract. |
| Cursor vs sort | Change direction mid-scan | Rejects mismatched token order. |
| Cursor vs tenant | Tenant A's token used by B | Leaks no data/counts; auth and token binding enforced. |
| Cursor tampering | Modify Base64 payload | Cannot escalate access or read out-of-scope records. |
| Cursor expired | Past published TTL | Error carries stable code and clear recovery path. |
| Insert ahead of page | Insert new record at top | Observes offset risk vs keyset behavior; never promises false snapshots. |
| Sort key updated | Update `updatedAt` of unscanned row | Catches skips if snapshot promised; documents limits if live. |
| Delete during scan | Delete record between pages | Reacts per consistency policy and permissions. |
| Total count | Exact/estimated/none | Accurate field/schema/accuracy; leaks no unauthorized counts. |
| Cache variant | Different tenant/filter/sort/cursor/encoding | Never serves wrong cached page; validators match. |
| Link vs body | Both `Link rel=next` and `nextCursor` | Both point to same continuation when API promises both. |
| Legacy parameter | V1 sends `page=8` | Not ignored by new server to return page 1. |

### 29.3. Golden tests for promised versions

A fixed v1 fixture set:

```text
Order rows:
  A: createdAt=10:00, id=ORD-10
  B: createdAt=09:00, id=ORD-9
  C: createdAt=09:00, id=ORD-8
  D: createdAt=08:00, id=ORD-7

Contract v1:
  Default sort in this fixture: createdAt DESC, id DESC
  GET /v1/orders?page=1&limit=2
  → HTTP 200, items [A, B], page=1, limit=2, total=4

  GET /v1/orders?page=2&limit=2
  → HTTP 200, items [C, D], page=2, limit=2, total=4

  GET /v1/orders?page=3&limit=2
  → HTTP 200, items [], page=3, limit=2, total=4
```

If v1 truly promises these outcomes, tests must stay green during parallel support. V2 may define a different cursor contract; never edit v1 golden fixtures "just to pass" when the API accidentally broke old behavior.

### 29.4. Property-based and concurrency tests

Generate rows sharing timestamps, inject inserts/deletes between pages, test filter/sort combinations, and verify properties:

```text
In an immutable snapshot:
  every authorized record appears exactly once across full pagination;
  concatenated order across pages obeys the committed comparator;
  final nextCursor is null, hasNextPage=false;
  clients never enter an infinite cursor loop.

In live pagination:
  do not promise snapshot properties absent from the contract;
  verify security invariants, bounded work, and published behavior;
  measure duplicates/misses under expected workloads.
```

For critical sync jobs, **inspect database/business state after the consumer finishes**, not merely `200` response counts.

## 30. Case study: partner drops orders after status and pagination migration

### 30.1. Context

A shipping platform syncs orders with a logistics partner. Contract v1:

```text
GET /v1/orders?page=N&limit=100
HTTP 200 + {"items":[...], "page":N, "total":T}
Default order: createdAt DESC
Empty page: HTTP 200 + items=[]
Error: HTTP 429 + code RATE_LIMIT_EXCEEDED + Retry-After
```

The partner runs a worker using:

```text
page = 1
while true:
  response = GET page
  if response.status != 200:
    retry_or_abort(response.status)
  data = parse_json(response.body)
  if data.items.length == 0:
    break
  process_each_order(data.items)
  page += 1
```

### 30.2. Incompatible upgrade

The API team wants to optimize performance and introduces:

1. Returning `204` when a page has zero records.
2. Changing error code to `QUOTA_EXHAUSTED` and HTTP `403` because "plan exhausted".
3. Changing default order to `updatedAt DESC` to put "recently modified orders" first.
4. New router ignores `page`, keeping only `cursor`, without rejecting legacy queries.

What happens?

```text
GET page=1 → HTTP 200, orders [A, B, C, ...]
GET page=2 → HTTP 200, still orders [A, B, C, ...] (page ignored)
Client keeps incrementing page, reprocessing duplicates; API load climbs.
Another night: empty page → HTTP 204, JSON body parser crashes.
On hitting quota: HTTP 403, client misreads as permission denial,
stops waiting for Retry-After.
Previously processed orders that get updated jump to the front,
pushing unprocessed records onto other pages.
```

Server logs show plenty of HTTP `200`s, hiding the data corruption initially. This proves **endpoint health does not equal consumer contract correctness**.

### 30.3. Risk analysis

| Change | Integration failure | Severity |
| --- | --- | --- |
| `200 []` → `204` | JSON parse exception or failure to detect end of pages. | High if job requires full scan. |
| `429` → `403` | Client aborts instead of backing off; automation halts for hours. | High for batch integrations. |
| Default sort changed | Duplicates, misses, broken cursor logic, or altered UI order. | Very high without reconciliation. |
| Ignore `page` | Infinite loop, duplicate processing, quota exhaustion. | Very high. |

### 30.4. Safer migration design

**Provider:**

1. Freeze published v1 contract: `200` for empty collections, `429` for rate limits, `page` and default sort preserving semantics.
2. Introduce cursor-first v2 with `items`, `pageInfo`, `nextCursor`, and documented `createdAt desc, id desc` ordering.
3. To sync updates, offer a **change feed** with sequences/checkpoints instead of altering the default meaning of the order-creation list.
4. Publish v2 error taxonomy, status/error mapping, fallbacks, and `Retry-After` behavior.
5. Provide sandbox/test fixtures, new SDKs, and checkpoint migration guides.
6. Monitor adoption, aborted loops, cursor expiry, requests/page, and client support.
7. Deprecate v1 on an appropriate schedule; never shut down before key partners are ready or have safe exits.

**Consumer:**

1. Call the exact registered endpoint/version; never mix `v1` and `v2` continuations.
2. Advance pages via v2 `nextCursor`/`hasNextPage`; stop incrementing `page`.
3. Enforce maxPages/deadlines/retry budgets to prevent runaway loops.
4. Use stable ID + version/event ID and persistent checkpoints/dedup during sync.
5. Distinguish `429/503` from `403/404`; read `problem.code` with a safe fallback.
6. Check exact/estimated `total` and reconcile with the source system when needed.
7. Never auto-retry non-idempotent POSTs/side effects if status changes happen in another workflow.

### 30.5. Proving zero lost orders after migration

An acceptance test should use a snapshot dataset with tied `createdAt` orders, newly updated orders, newly inserted orders, and cancelled orders. Run both v1 and v2 consumers over equivalent data in a controlled environment, comparing **sets of processed IDs and versions**, not merely page counts, request counts, or totals.

For incremental sync, also test **tombstones/deletes, late events, and out-of-order updates**. Never claim "compatible" solely because both SDKs got HTTP 200.

## 31. Practice exercises

**Exercise 1 — Breaking change.** Why can changing `200 {"items":[]}` to `204` be breaking even though both are 2xx?

**Exercise 2 — HTTP Partial Content.** An endpoint returns page 2 of a collection with `206` because it returns only 50 of 1000 orders. Does this naturally conform to HTTP range semantics?

**Exercise 3 — Accepted is not completed.** A report-export API used to return `200 + downloadUrl`, and now returns `202 + operationId`. What must consumers update?

**Exercise 4 — Privacy.** Previously GETting another tenant's order returned `404`; after upgrading it returns `403 ORDER_ALREADY_SHIPPED`. What is the risk?

**Exercise 5 — 400/422/409.** A cancel-order request has valid JSON, yet the order state is already `delivered`. Why is `409` more fitting than `400`/`422`?

**Exercise 6 — Preconditions.** Client sends `If-Match: "order-v5"`, while the server is on version 6. Should it return `412` or `409` if the failure is an HTTP precondition mismatch?

**Exercise 7 — Retries.** Gateway changes `429 + Retry-After` to `503` for caller-level quota limits. What impacts need evaluation?

**Exercise 8 — Stable error codes.** Provider changes `ORDER_INVALID` to `ORDER_ALREADY_SHIPPED`, while old SDKs only switch on `ORDER_INVALID`. What transition options are safer?

**Exercise 9 — Human-readable text.** Client parses `detail==="Order cannot be cancelled"`. Provider translates `detail` to Vietnamese. Where does the design flaw lie?

**Exercise 10 — SQL ordering.** Why can `SELECT ... LIMIT 50` without `ORDER BY` produce unstable pagination results?

**Exercise 11 — Tie-breaker.** Many orders share `createdAt`. If sorting only by `createdAt DESC`, what bug can hit the next cursor?

**Exercise 12 — Timestamps.** Do `10:00+07:00` and `03:00Z` on the same day represent the same instant? When sorting by instant, should you sort strings lexically?

**Exercise 13 — Offset duplicates.** Page 1 returns `[A,B,C]`; before page 2, `X` inserts at the top. What can page 2 with `offset=3` return?

**Exercise 14 — Keyset.** With sort `createdAt DESC, id DESC`, the last cursor is `(T, ORD-10)`. State the general predicate for the next page.

**Exercise 15 — Mutable sort.** When sorting by `updatedAt DESC`, a record on an unscanned page gets updated and jumps to the top; does keyset automatically guarantee that record gets scanned?

**Exercise 16 — Opaque cursors.** Why is Base64 insufficient to protect a cursor containing tenant ID and checkpoint? What must it bind to?

**Exercise 17 — Expired cursors.** Client gets `CURSOR_EXPIRED` mid-sync. Should it retry the same cursor 1000 times? What is a sound recovery path?

**Exercise 18 — Unknown codes.** SDK receives `HTTP 409` with an unrecognized `code:"NEW_CONFLICT"`. Should it retry non-idempotent POSTs by default?

**Exercise 19 — Total count.** Provider keeps integer `total` yet switches from exact to estimated. What issues can UI/consumers hit?

**Exercise 20 — Stop condition.** A cursor API returns `items.length=20`, `limit=50`, `hasNextPage=true`. Should the client stop based on items length?

**Exercise 21 — Migration.** A client is at `page=103` when the provider switches to cursors. Why can you not always compute an equivalent cursor purely from the number 103?

**Exercise 22 — Parallel versions.** Provider keeps `/v1/orders` and adds `/v2/orders`. Which cases must be tested to prove v1 behavior did not change?

**Exercise 23 — Caching.** A CDN caches two pages sharing the same URL yet differing in token/tenant or sort due to misconfigured query normalization. What is the risk?

**Exercise 24 — Security migration.** If v1 leaks cross-tenant data, should the bug be kept until all clients upgrade?

<details>
<summary>Suggested answers</summary>

1. `204` carries no body, causing clients parsing `items`/`nextCursor` to fail; status semantics, caching, and stop conditions also differ.
2. No. `206` belongs to HTTP range semantics, not query-level logical paging; `200` with metadata is normally appropriate.
3. Store operation ID, poll status until terminal, fetch results after true completion, and update errors/idempotency/timeouts and UI.
4. Can leak resource existence, and even another tenant's state. Enforce object-level auth and a consistent `403`/`404` policy.
5. The request is syntactically/input-valid yet conflicts with current state; `409` + clear error code reflects the conflict.
6. `412 Precondition Failed` when `If-Match` fails; `409` is used for other business conflicts.
7. Client retry patterns, jitter/Retry-After, load amplification, HTTP status branching, and mixing caller quota with service overload.
8. Keep old code + optional reason, version the new code, or prepare SDKs/fallbacks in parallel and announce migration before cutover.
9. Client used human-readable prose as a machine identifier. Use stable `type`/`code` and handle localized/evolving details.
10. SQL guarantees no row order without ORDER BY; plans/indexes can change, repeating or skipping rows across pages.
11. Rows sharing timestamps can appear in non-deterministic order, and a timestamp-only keyset predicate can drop ties. Add a unique tie-breaker.
12. Same instant. Compare timestamps normalized to instant/storage temporal types; lexical ISO strings with differing offsets can sort wrongly.
13. `[C,D,E]`: C is duplicated because the new insert shifted offsets.
14. `createdAt < T OR (createdAt = T AND id < ORD-10)` matching the defined comparator/order; always combine with auth/filters and matching collation.
15. No. The record can jump ahead of the cursor; use appropriate snapshots/change feeds/reconciliation.
16. Base64 is only encoding. Tokens need integrity/tamper protection or server-side state; bind tenant/identity, endpoint, filters, sort, policy, expiry/snapshot, and never replace auth.
17. No. Stop blind retries, acquire a fresh checkpoint/snapshot or restart scanning, and deduplicate/reconcile per contract.
18. No. Use controlled fallbacks and query operation/business state; retrying non-idempotent POSTs can duplicate side effects.
19. UI displays wrong page counts, stop/limit logic breaks, reconciliation reports fail. Needs clear schema/accuracy semantics and migration.
20. No. While the contract says more pages exist, follow `hasNextPage`/`nextCursor`; fewer items than limit does not mean the end.
21. Offset positions depend on dataset/snapshot/sort and intervening inserts/deletes; cursors need the last record's key or an authoritative snapshot.
22. Statuses/errors/empty pages/default order/tie-breakers/page numbering/total semantics/rate-limit behavior, concurrency, auth, caching, and old SDKs.
23. Cross-tenant data leaks, wrong records or cursors returned, cache poisoning. Enforce tenant isolation and accurate cache-key/query normalization.
24. No. Fix security invariants promptly, support migration/notices, and check regressions; never treat data leaks as valid commitments.

</details>

## 32. Checklist for changing status codes, error codes, sorting, and pagination

1. **Inventory:** listed all v1 statuses, error types/codes, default sort, tie-breakers, page mode, and count semantics?
2. **Consumer reality:** know client versions, SDK assumptions, and de facto dependencies?
3. **Wire semantics:** do `200/201/202/204` alter body presence or operation completion timing?
4. **Ranges:** distinguished `206/416` for HTTP byte ranges from application pagination?
5. **Error taxonomy:** do `400/422/409/412/428/429/503` accurately reflect root causes and recovery paths?
6. **Problem Details:** are `type`/`code` stable, with `title`/`detail` never used as machine IDs?
7. **Unknown errors:** do SDKs have safe fallbacks without auto-retrying non-idempotent side effects?
8. **Privacy:** do `403`/`404` and error metadata avoid revealing out-of-scope resources/tenants?
9. **Default sort:** documented fields, directions, null/locale/collation, and timestamp semantics?
10. **Total order:** enforced unique/stable tie-breaker instead of queries lacking ORDER BY?
11. **Offsets:** 0/1-based paging, default/max limits, deep-offset cost, and mutable collections clarified?
12. **Cursors:** opaque tokens, bound to endpoint/tenant/filter/sort/page policy, with TTL/version/integrity?
13. **Consistency:** live, snapshot, watermark/change feed, or export modes promising accurate guarantees?
14. **Result completeness:** stop condition follows `nextCursor`/`hasNextPage`, not mistakenly page length?
15. **Total:** exact/estimated/omitted clearly specified and type-compatible?
16. **Empty pages:** return `200 items:[]` per contract, never silently swapping to `204`/`404`?
17. **Caching:** `ETag`, `304`, cache keys, auth/tenant, `Vary`, and cursor TTLs aligned?
18. **Versioning:** clear boundaries for breaking semantics and separate v1/v2 specifications?
19. **Migration:** parallel/opt-in runs, SDK docs, checkpoint migration, and consumer adoption telemetry?
20. **Deprecation/Sunset:** milestones, notices, fallback/support, security exceptions, and rollback plans?
21. **Testing:** golden v1/v2, concurrent inserts/deletes, tie-breakers, cursor tampering/expiry, errors, and gateway variants?
22. **Observability:** detects repeated pages, skipped records, retry storms, error code drift, and cross-tenant issues?
23. **Business integrity:** financial/order sync includes dedup/checkpoints/reconciliation, not just HTTP success?
24. **Review:** undocumented behaviors clients rely on evaluated and handled transparently?

## 33. References and conclusion

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): statuses `200/201/202/204/206`, `400/403/404/409/412/422/503`, conditional requests, `ETag`, `Range`, `If-Match`, and `Retry-After`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` and `429 Too Many Requests`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json`, `type`, `title`, `status`, `detail`, and extension members.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache keys, `Cache-Control`, `Vary`, revalidation, and `304`.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288): HTTP `Link` relations like `rel="next"` when APIs publish continuation links.
- [RFC 9745 — The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745): signaling resource/behavior deprecation via `Deprecation`.
- [RFC 8594 — The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594): signaling expected Sunset timestamp as HTTP-date.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): describing parameter schemas, response statuses, error representations, and API contracts.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization, unrestricted resource consumption, API inventory, and security risks when changing endpoints.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): reference on ordering, concurrency, snapshots, data consistency, and distributed sync models.

**Key takeaway:** **Changing HTTP status codes** can alter body parsing, retries, caching, or business completion timing. **Changing error types/codes** can break SDK handling branches even when responses remain valid. **Changing default sorts or tie-breakers** alters how collections appear; **switching page/offset to cursors** changes continuation models, consistency, TTLs, and stop conditions. To evolve API contracts safely, define precisely **what consumers are guaranteed**, keep old versions working accurately during transition, introduce versioning/opt-in when genuinely breaking, test against mutating data, and reconcile business outcomes rather than relying solely on HTTP 2xx.

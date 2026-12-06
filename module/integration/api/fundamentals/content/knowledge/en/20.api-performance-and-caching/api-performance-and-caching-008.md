# ETag, Last-Modified, and Conditional Requests When Reading Data

Suppose a partner app syncs a product catalog by calling `GET /v1/products` every minute. Most of the time the catalog hasn't changed, yet the API keeps sending hundreds of kilobytes of JSON. The client repeatedly downloads, parses, and overwrites identical data. Across thousands of clients, these redundant reads drive up bandwidth, latency, CPU, and backend load.

An **HTTP conditional request** lets a client ask: **"Is the resource representation I already hold still valid?"** The server can attach a version validator—typically **`ETag`** or **`Last-Modified`**—to a `200 OK` response. When rechecking, the client sends **`If-None-Match`** or **`If-Modified-Since`**. If the selected representation has not changed under the applied condition, the server returns **`304 Not Modified`** without resending the body; the client/cache reuses its stored representation.

This lesson belongs to the **Performance, Caching, and Resource Utilization** chapter of **INTEGRATION_API_FUNDAMENTALS**. Building on the goal of designing APIs as communication contracts between systems, it connects request-response, HTTP, errors, compatibility, authorization, and security, reliability, and performance considerations.

After this lesson, learners can explain the conditional GET/HEAD lifecycle; distinguish strong and weak ETags; apply precedence between `If-None-Match` and `If-Modified-Since`; choose safe cache policies; construct validators without false `304`s; and test CDNs, pagination, representation variants, and private data.

## 1. Real Benefit: Saves Transfer Bytes, Not a Magic Bullet for All Costs

An API serves a 400 KiB body to 2,000 requests per minute. Ignoring compression and overhead, body traffic is:

\[
400\ \mathrm{KiB}\times 2,000=800,000\ \mathrm{KiB/minute}.
\]

If 90% of rechecks can reuse cached copies, wire body bytes drop sharply. However, **the server still receives revalidation requests** and must decide whether the current representation matches the validator.

| Cost Category | GET Always Returning `200` | Conditional GET Returning `304` |
|---|---|---|
| Body bytes over network | Full representation | Zero body bytes |
| Client parses fresh JSON | Usually yes | Reuses existing body |
| Headers, TLS, network round trip | Yes | Still yes |
| Authentication/authorization | Still needed | **Still needed** |
| DB query & serialization | Depends on design | Can drop **if validator is cheap to verify** |
| Origin calls while cache fresh | Possibly none depending on cache | No revalidation needed while cache allowed fresh |

Critically, **`304` saves body bytes yet does not automatically cut request counts hitting origin**. To reduce requests as well, combine freshness via `Cache-Control` with properly configured intermediate caches.

## 2. Resource, Representation, and Validator Are Not Synonyms

A resource has a URI such as `/v1/products/sku_101`. Yet different callers can receive different *selected representations*:

- Vietnamese JSON vs. English JSON by `Accept-Language`.
- Gzip-compressed vs. uncompressed representation by `Accept-Encoding`.
- Responses with different field sets by role/permissions.
- List endpoints varying by filter, sort, page, and limit.
- Responses reflecting data state at read time.

**A validator identifies a selected representation**, not necessarily the version of a single DB row or of the entire resource regardless of formatting.

Example:

```text
GET /v1/products/sku_101
Accept-Language: vi
→ {"id":"sku_101","name":"Áo khoác"}

GET /v1/products/sku_101
Accept-Language: en
→ {"id":"sku_101","name":"Jacket"}
```

Both target the same resource yet produce different representations. When generating ETags and cache keys, account for every representation-selection axis.

| Concept | Question | Example |
|---|---|---|
| Resource | What object does the URI identify? | `/v1/products/sku_101` |
| Selected representation | Which data/format did the server pick for this request? | Vietnamese JSON |
| Validator | Is the held representation still current? | `ETag: "sku-101-vi-v7"` |
| Freshness lifetime | How long may caches reuse stored copies without asking? | `Cache-Control: max-age=60` |
| Revalidation | When asking origin, how does the client validate? | `If-None-Match: "sku-101-vi-v7"` |

A valid validator does not automatically make a response shareable across users; that depends separately on **cache policy and access permissions**.

## 3. Complete Lifecycle: `200` → `304` → `200`

Consider a **public** catalog API returning Vietnamese JSON.

### 3.1. First Call: Normal GET

```http
GET /v1/products?category=apparel HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
```

Server responds:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 10:00:00 GMT
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "catalog-vi-v42"
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT

{
  "items": [
    {"id": "sku_1", "name": "Áo khoác", "priceMinor": 490000},
    {"id": "sku_2", "name": "Áo sơ mi", "priceMinor": 280000}
  ]
}
```

The client/cache stores the body and metadata: URI with query, variant selectors, `ETag`, `Last-Modified`, `Cache-Control`, and response timestamp. `Vary: Accept-Language` signals that request language affects the selected representation.

### 3.2. Stored Entry Expires: Sending `If-None-Match`

After 60 seconds, a cache generally must revalidate before reusing stale data unless policy says otherwise. Request:

```http
GET /v1/products?category=apparel HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "catalog-vi-v42"
```

If the current ETag still matches, the server returns:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 10:01:05 GMT
ETag: "catalog-vi-v42"
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
Cache-Control: public, max-age=60
Vary: Accept-Language
```

**`304` carries no response body**. The client/cache reuses the body saved from the earlier `200` while updating cache metadata per HTTP rules. Never treat `304` as empty JSON, an empty product list, or an error.

### 3.3. Catalog Changes: Returning a New `200`

A price updates and the ETag becomes `"catalog-vi-v43"`. A client sending the old tag receives:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 10:03:00 GMT
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "catalog-vi-v43"
Last-Modified: Fri, 27 Nov 2026 10:02:30 GMT

{
  "items": [
    {"id": "sku_1", "name": "Áo khoác", "priceMinor": 510000},
    {"id": "sku_2", "name": "Áo sơ mi", "priceMinor": 280000}
  ]
}
```

On `200`, the client replaces its cached body and validator with the new ones. That is the core flow of conditional GET.

```mermaid
sequenceDiagram
  participant C as Client / HTTP Cache
  participant A as Origin API
  C->>A: GET /products
  A-->>C: 200 + JSON + ETag v42
  Note over C: Store body + metadata
  C->>A: GET + If-None-Match v42
  A-->>C: 304, no body
  Note over C: Reuse stored JSON
  Note over A: Data updates to v43
  C->>A: GET + If-None-Match v42
  A-->>C: 200 + new JSON + ETag v43
```

## 4. `ETag`: Syntax, Strong Validators, and Weak Validators

An **ETag** (*entity tag*) is an opaque value formatted per HTTP syntax. Example:

```http
ETag: "product-rev-17"
```

Weak form:

```http
ETag: W/"product-rev-17"
```

Double quotes are part of entity-tag syntax. The `W/` prefix marks a **weak validator**. Servers choose the inner string; clients must not assume it encodes a timestamp, hash, numeric version, or business data.

### 4.1. Strong ETag

A strong ETag satisfies strict equivalence for representation data. Sharing the same strong ETag requires two representations to match at the level needed for strong comparison—not merely "roughly the same meaning."

Example:

```http
ETag: "sha256-6ab41..."
```

A strong tag can be a byte hash of the representation or an internal revision **provided revision generation never reuses the same strong tag across different representation bytes**.

If content changes without updating its strong ETag, the server can emit a **false `304`**—a correctness bug, not just a cache miss. Changing a strong ETag when bytes haven't changed causes extra downloads, yet at least never tricks clients into reusing mismatched bodies.

### 4.2. Weak ETag

A weak ETag permits a looser equivalence relation. Two JSON outputs differing in whitespace or field ordering might be deemed semantically equivalent for revalidation.

```http
ETag: W/"summary-rev-18"
```

Weak ETags help when an API cannot or chooses not to guarantee byte-identical output yet wants to confirm data hasn't changed meaningfully.

**Weak does not mean unsafe or unusable for conditional GETs.** `If-None-Match` uses **weak comparison** and matches weak ETags. However, strong comparison in `If-Match` requires **both tags to be strong**.

### 4.3. Comparing Weak and Strong

| Client ETag | Current ETag | Weak Comparison | Strong Comparison |
|---|---|---|---|
| `"v7"` | `"v7"` | Match | Match |
| `W/"v7"` | `"v7"` | Match | No |
| `"v7"` | `W/"v7"` | Match | No |
| `W/"v7"` | `W/"v7"` | Match | No |
| `"v7"` | `"v8"` | No | No |

Therefore:

- `If-None-Match: W/"v7"` matches a selected representation having strong ETag `"v7"`.
- `If-Match: W/"v7"` fails strong comparison against strong ETag `"v7"`.
- Never strip `W/` before running comparisons; the header type dictates which comparison applies.

## 5. `If-None-Match`: Conditional Requests by ETag

A request may send one tag:

```http
If-None-Match: "v7"
```

Or a list:

```http
If-None-Match: "v6", W/"v7", "other-version"
```

On `GET` or `HEAD`, when any tag matches the current selected representation under weak comparison, the server typically returns **`304`** if the request would otherwise succeed. If none match, it returns the current representation, typically **`200`**.

### 5.1. Wildcard

```http
If-None-Match: *
```

The `*` checks **whether any current representation exists** for the target resource—not for a literal asterisk ETag. On `GET`/`HEAD` when a representation exists, the condition evaluates to **`304`**.

On write methods—e.g., creating a resource **only if it doesn't exist yet**—`If-None-Match: *` prevents overwrites; if it already exists, the failed precondition yields **`412 Precondition Failed`**. Never apply "matching `If-None-Match` = `304`" blindly across non-read methods.

### 5.2. Never Write a Naive String-Equality ETag Parser

This is insufficient for real HTTP:

```javascript
// Insufficient for real HTTP.
if (request.headers["if-none-match"] === currentEtag) {
  return response304();
}
```

It fails on multi-tag lists, weak comparison, wildcards, multiple HTTP preconditions, and malformed headers.

Use a well-tested HTTP conditional-request evaluator. If building one yourself, follow the RFC and test tag lists, weak/strong matching, opaque quoting, wildcards, and precedence.

## 6. `Last-Modified` and `If-Modified-Since`

**`Last-Modified`** is a validator recording when the server last modified the selected representation:

```http
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
```

A client can ask:

```http
GET /v1/products/sku_1 HTTP/1.1
Host: api.example.test
If-Modified-Since: Thu, 26 Nov 2026 08:10:00 GMT
```

If the selected representation has not changed **after** that timestamp per a reliable validator, the server can respond:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 10:01:05 GMT
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
Cache-Control: public, max-age=60
```

If changed afterward, or if reliability cannot be confirmed, return `200` with the new body when authorized.

### 6.1. HTTP-Date and Resolution Limits

`Last-Modified` uses **HTTP-date**, typically at **one-second** precision. That creates an important constraint:

```text
10:00:00.120  Price changes from 100 to 120
10:00:00.840  Price changes from 120 to 150

Both map to HTTP-date: 10:00:00 GMT.
```

Without stronger guarantees, the server cannot tell two same-second edits apart and can emit a false `304`. Reliable revision-based ETags handle rapid mutations far better.

Additional notes:

- The timestamp source must cover the whole selected representation, not just one base table.
- Format as standard GMT HTTP-date, not arbitrary ISO 8601 strings.
- Multi-server clocks can skew; avoid local server clock timestamps as revisions.
- If no reliable modification timestamp exists, **you do not have to emit `Last-Modified`**.
- Permission changes or joined service data can alter the representation even if the primary row's `updatedAt` did not move.

### 6.2. `Last-Modified` Differs from Freshness

`Last-Modified` reports **when content last changed**, not **when caches expire**. A resource untouched since last month can still emit `Cache-Control: no-cache` forcing revalidation on every read. A freshly updated resource can still emit `max-age=60` if business rules allow 60s caching.

## 7. Precedence of `If-None-Match` Over `If-Modified-Since`

Clients/caches may send both:

```http
GET /v1/products?category=apparel HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-vi-v42"
If-Modified-Since: Thu, 26 Nov 2026 08:10:00 GMT
```

**Standard rule:** When `If-None-Match` is present, the server **must ignore `If-Modified-Since`** when evaluating this precondition.

Suppose the selected representation has:

```text
Current ETag          = "catalog-vi-v43"
Current Last-Modified = Thu, 26 Nov 2026 08:10:00 GMT

Client If-None-Match     = "catalog-vi-v42"
Client If-Modified-Since = Thu, 26 Nov 2026 08:10:00 GMT
```

The ETag **differs**. Even though `Last-Modified` matches, the server must not treat the timestamp as "unchanged"; a successful GET must return `200` with the new representation. This rule prevents sub-second timestamp collisions from causing stale `304`s.

### 7.1. GET/HEAD Decision Table

| Request | Current Validator | Typical Appropriate Result |
|---|---|---|
| No precondition | — | `200`, GET carries body |
| `If-None-Match: "v7"` | `"v7"` | `304`, no body |
| `If-None-Match: "v7"` | `"v8"` | `200`, new body |
| `If-None-Match: W/"v7"` | `"v7"` | `304`, weak match |
| List of multiple tags | One tag weak-matches | `304` |
| `If-None-Match: *` | Representation exists | `304` on GET/HEAD |
| `If-Modified-Since: T`, no `If-None-Match` | Unchanged after T | `304` if reliably verified |
| `If-Modified-Since: T`, no `If-None-Match` | Changed after T | `200` |
| Both headers present | Different ETag, matching date | `200`; date ignored |
| Both headers present | Matching ETag, different date | `304`; date ignored |
| Malformed conditional header | Cannot evaluate validly | Per RFC/framework; never emit ungrounded `304` |

This table assumes the resource exists, the caller is authorized, and an **unconditional** request would succeed. When unauthorized or missing, never return `304` to mask `401`/`403`/`404`.

## 8. Status `304`: No Body, Updates Cache Metadata

**`304 Not Modified`** answers a conditional GET/HEAD, telling the client/cache its stored copy remains valid. It is **not** a new JSON payload, not an HTTP error, and not a signal meaning "no products."

Practical rules:

- Never send a JSON body, not even `{}` or `[]`.
- Clients must already hold a usable cached body; if missing, re-request unconditionally.
- Caches update metadata on the stored response per HTTP rules.
- `304` differs from `204 No Content`: `204` reports a bodyless successful action, whereas `304` revalidates a representation.
- Conditional `HEAD` can also return `304`, though `HEAD` already omits bodies.

Servers generating `304` should emit the relevant metadata headers they would include on `200` per HTTP Semantics—such as `Cache-Control`, `Content-Location`, `Date`, `ETag`, `Expires`, and `Vary` where applicable.

```http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 10:01:05 GMT
ETag: "catalog-vi-v42"
Cache-Control: public, max-age=60
Vary: Accept-Language
```

Do not blindly assume `Content-Length: 0` is required on `304`. HTTP rules around `Content-Length` on `304` differ from body-bearing responses; let compliant frameworks/proxies handle framing.

### 8.1. Clients Must Not Parse JSON on `304`

Anti-pattern:

```javascript
// Wrong: 304 has no JSON body.
const res = await http.get(url, {
  headers: { "If-None-Match": cachedEtag }
});
const data = await res.json();
```

Illustrative handling flow:

```javascript
async function loadCatalog(url, cacheEntry) {
  const headers = {};

  if (cacheEntry?.etag) {
    headers["If-None-Match"] = cacheEntry.etag;
  }

  const response = await http.get(url, { headers });

  if (response.status === 304) {
    if (cacheEntry?.body) {
      updateCacheMetadata(cacheEntry, response.headers);
      return cacheEntry.body;
    }
    // No representation available to reuse with 304.
    return getFullRepresentationWithoutConditions(url);
  }

  if (response.status === 200) {
    const body = await response.json();
    storeRepresentationWithMetadata(url, body, response.headers);
    return body;
  }

  throw mapHttpError(response);
}
```

This pseudocode omits full `Vary`-aware cache keys, account scoping, concurrency, freshness, non-storable responses, and network errors. Browsers or compliant HTTP caching libraries handle merging `304` metadata with stored representations automatically when stacks work properly.

## 9. Freshness, Stale, and Revalidation

Two distinct mechanisms:

1. **Freshness:** Within a permitted `Cache-Control` window, caches respond from storage **without contacting origin**.
2. **Revalidation:** Once no longer fresh or when policy mandates validation, caches send conditional requests; origin responds `304` or `200`.

```mermaid
flowchart TD
  A["Client needs GET"] --> B{"Cache holds permitted copy?"}
  B -->|No| C["Normal GET to origin"]
  C --> D["200 + body + validator"]
  B -->|Yes| E{"Fresh under policy?"}
  E -->|Yes| F["Serve cached body, skip origin"]
  E -->|No| G["Conditional GET to origin"]
  G --> H{"HTTP status?"}
  H -->|304| I["Reuse old body, update metadata"]
  H -->|200| J["Use new body, replace cache entry"]
  H -->|Error| K["Handle error or specific stale policy"]
```

### 9.1. Common `Cache-Control` Directives

| Directive | Primary Meaning | Relationship to Validators |
|---|---|---|
| `public` | Shared caches may store when other conditions allow | Suits genuinely public resources |
| `private` | Private caches only; shared caches must not share | Suits certain personal data |
| `max-age=60` | 60-second freshness lifetime | Typically triggers revalidation once expired |
| `no-cache` | Caches must revalidate successfully before reuse | Still allows storing body and using ETag |
| `no-store` | Caches must not store the response | No stored body for standard cache revalidation |
| `must-revalidate` | Constrains serving stale responses | Does not replace ETag |
| `stale-while-revalidate` | May serve stale within allowed window while revalidating in background | Evaluate data staleness, infra support, and policy |

**`no-cache` does not mean "cannot be stored."** A `Cache-Control: no-cache` response with an ETag can be stored and revalidated before reuse. For sensitive data where storage is forbidden, use `no-store`.

### 9.2. Resources with `max-age` Can Still Mutate at Origin

With `max-age=300`, if origin changes at second 10, caches holding a fresh entry **can continue serving the old copy** for the remaining freshness lifetime. That is the freshness/performance trade-off, not an ETag bug. If business rules demand checking every read, mandate revalidation or avoid caching.

## 10. Generating ETags: Content Hash or Revision?

Common validator sources:

| ETag Source | Pros | Risks |
|---|---|---|
| Hash of serialized response bytes | Bound directly to actual transmitted bytes | Still must query/serialize body before knowing whether `304` applies |
| DB row version/revision | Cheap, easy metadata read | May miss changes in joined tables |
| Collection / materialized view revision | Fast checks on large lists | Must bump revision whenever membership or sort order shifts |
| Precomputed content hash | Saves hashing on every GET | Hash update workflow must stay atomic and accurate |
| `Last-Modified` from source timestamp | Easy if timestamps exist | Second-level granularity and clock skew |

ETags do not have to be hashes. If a version increments on every visible change and the server preserves strong equivalence, revisions make clean ETag components.

### 10.1. Every Displayed Field Must Participate in Revisioning

Suppose a response returns:

```json
{
  "id": "sku_1",
  "name": "Áo khoác",
  "priceMinor": 490000,
  "availability": "in_stock"
}
```

`name` and `priceMinor` come from the product DB, while `availability` comes from the inventory service. If the ETag uses only `products.version`, stock updates won't change the ETag even though the response body changed.

Solutions:

1. Separate endpoints or freshness boundaries by business domain.
2. Compute a composite revision across dependencies where consistency allows.
3. Materialize representations/aggregate versions and cache them.
4. Hash the built body when compute cost is acceptable.
5. Never publish unreliable validators merely to inflate `304` rates.

**Never return `304` unless certain the selected representation still matches the validator.**

### 10.2. Collections, Filters, and Pagination

For `GET /v1/products?category=apparel&sort=price&offset=50&limit=25`, the body changes when:

- A new product inserts before offset 50.
- A product is deleted or switches categories.
- A price update shifts sort order.
- Item read permissions change.
- A field joined from another service changes.

You cannot rely solely on `MAX(updatedAt)` of the 25 items currently on the page to claim nothing changed. Membership and item positions matter too.

You need a revision covering **the selected result set and ordering**, or compute validators from the actual result snapshot. Remember also that **ETags do not turn multi-page offset scans into an atomic snapshot**: separate page requests still observe different points in time.

### 10.3. Consistent ETags Across Load-Balanced Instances

Load-balanced instances must never generate random per-request ETags or embed instance names. If API A returns `"A-v42"` and API B returns `"B-v42"` for identical representations, clients suffer needless `200` reloads.

Worse, if two instances emit the same strong ETag while serializing differing bodies, caches reuse wrong copies. Standardize versioning, variant normalization, and validator generation across instances.

## 11. Race Conditions Between Reading Validators and Building Bodies

A subtle race:

```text
T0: Handler reads revision = 42.
T1: Concurrent transaction updates product to revision = 43.
T2: Handler builds body from new revision 43 data.
T3: Handler returns revision 43 body with ETag "v42".
```

The client stores the new representation under the old validator, corrupting future revalidations. Prevent this by:

- Reading both metadata and body inside a single consistent DB snapshot/transaction.
- Hashing the exact serialized bytes.
- Serving immutable materialized snapshots per revision.
- Re-reading within retry bounds if version drift is detected mid-assembly.
- Defining explicit consistency points for multi-service aggregators.

Also avoid the reverse race: returning `304` from stale metadata right after an update commits. Clarify **the exact evaluation instant for the selected representation** and ensure body and validator never mix snapshots.

## 12. `Vary`, `Content-Encoding`, and Localization

Caches must distinguish representations along every selection header used by the server.

```http
Vary: Accept-Language, Accept-Encoding
```

If returning Vietnamese or English JSON, keep variants separate. For content coding, strong validators must match encoded representation data.

### 12.1. Strong ETags and Gzip

Two responses with identical logical content yet different wire bytes due to content coding:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "product-v15-gzip"
```

And:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "product-v15-identity"
```

Tag suffixes are illustrative, not mandated by standards. What matters is **never assigning identical strong tags to differing representation bytes**. Weak tags may be shared across semantically equivalent variants per weak validator rules.

### 12.2. Queries, Tenants, and Authorization

Paths/queries are part of URI keying, yet **caller permissions** depend on server-side principals rather than a clean `Vary` header.

For example, `GET /v1/me/profile` shares one URI across users while returning completely different data per logged-in account. Never share cache entries across users merely because ETags match or `Authorization` is present. Use `private`/`no-store`, or build identity/tenant/scope-partitioned caches with reliable invalidation if truly justified.

**`Vary: Authorization` is not an automatic authorization solution.** `Vary` only selects cache variants by header; revoked users must still be blocked, and shared caches must never expose private data.

## 13. Authorization Must Run Before Returning `304`

Request:

```http
GET /v1/accounts/acc_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
If-None-Match: "acc-204-v7"
```

If the token is invalid, expired, or lacks read permission on `acc_204`, return `401`/`403`/`404` per policy—**never return `304` just because the tag matches**.

Reasons:

1. `304` leaks "the record exists and still has this version."
2. Clients could keep reusing cached bodies containing data they are no longer permitted to read.
3. Field-level permissions can alter representations even while underlying business data stays untouched.
4. Client-supplied headers used carelessly for tenant/role keying can be spoofed.

### 13.1. Caching Private Data

| Data | Design Direction |
|---|---|
| Public catalog | `public` with suitable freshness and ETag |
| Private profile permitted in client cache | `private, no-cache` or equivalent if revalidating every read |
| Sensitive financial/transactional data | `no-store` if policy disallows cache storage |
| Tenant- and role-scoped resources | Enforce scope on every request; avoid miskeyed shared caches |
| Endpoints with temporary grants | Handle revocation, invalidation, and stale representations carefully |

`private` blocks shared caches per HTTP semantics yet does not isolate accounts on a shared browser/device when switching users. For sensitive data, evaluate full lifecycle and privacy rather than optimizing purely for `304` hits.

## 14. Server Flow for Conditional GETs

A basic flow:

```mermaid
flowchart TD
  A["GET or HEAD"] --> B["Authentication & authorization"]
  B --> C{"Authorized & resource exists?"}
  C -->|No| X["401/403/404 per policy"]
  C -->|Yes| D["Select representation/variant"]
  D --> E["Fetch reliable current validators"]
  E --> F{"If-None-Match present?"}
  F -->|Yes| G{"Weak comparison matches?"}
  G -->|Yes| H["304, no body, return metadata"]
  G -->|No| I["200, fresh representation"]
  F -->|No| J{"Valid If-Modified-Since?"}
  J -->|Yes| K{"Unmodified since timestamp?"}
  K -->|Yes| H
  K -->|No| I
  J -->|No| I
```

This diagram is **abbreviated** for GET/HEAD without other preconditions. HTTP also defines `If-Match`, `If-Unmodified-Since`, and `If-Range` with distinct evaluation orders. Never replace your framework's complete conditional-request evaluator with this simplified chart.

### 14.1. Backend Pseudocode

```javascript
async function getProduct(request, principal) {
  // Authentication is enforced in upstream middleware.
  const product = await repository.findVisible({
    id: request.params.id,
    tenantId: principal.tenantId
  });

  if (!product) return notFound();

  const selection = selectRepresentation(request, principal, product);
  const validators = await getValidatorsForSelection(selection);

  // Helper must parse If-None-Match lists, wildcards, and weak comparison.
  if (hasHeader(request, "If-None-Match")) {
    if (matchesIfNoneMatch(request, validators.etag)) {
      return notModifiedWithMetadata(selection, validators);
    }
  } else if (
    hasUsableIfModifiedSince(request) &&
    notModifiedSince(request, validators.lastModified)
  ) {
    return notModifiedWithMetadata(selection, validators);
  }

  // Body construction and validator must come from the same snapshot.
  const body = await buildPermittedBody(selection, product);

  return json200(body, {
    etag: validators.etag,
    lastModified: validators.lastModified,
    cacheControl: selection.cacheControl,
    vary: selection.vary
  });
}
```

**Limitations:** This is pseudocode. Production code must enforce full precondition evaluation order, compliant response headers, `HEAD`, non-200 statuses, concurrency, and representation variants. `matchesIfNoneMatch` must perform weak comparison. Additionally, **body and validators must match the exact same data snapshot**; if data changes mid-build, recheck snapshots or derive the tag directly from the serialized body.

### 14.2. Can DB Queries Be Reduced?

With a reliable `representation_version`, the server can query lightweight metadata first:

```sql
SELECT representation_version, last_modified
FROM product_representations
WHERE product_id = :product_id
  AND locale = :locale;
```

On a match, return `304` without loading the full body. The query must still enforce permissions, and the version must bump whenever **any displayed field** changes.

Hashing the full serialized body is simpler for correctness on small resources, though it still builds the body; measure empirically before optimizing.

## 15. `HEAD` and Conditional Requests

`HEAD` requests the same metadata as `GET` for a resource **without a response body**.

```http
HEAD /v1/reports/report_812 HTTP/1.1
Host: api.example.test
Accept: application/pdf
```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
ETag: "report-812-v4"
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
Cache-Control: private, max-age=60
```

Clients can include `If-None-Match` on `HEAD` and receive `304` when matched per HTTP conditional semantics. Since `HEAD` already omits bodies, the value lies in **confirming metadata and representation status**, not saving a body transfer.

`HEAD` must still check authentication and authorization—ETags, timestamps, and file sizes can all be sensitive metadata.

## 16. Distinguishing Read Checks from Write Preconditions

Conditional headers are frequently confused:

| Header | Usage Semantics | Result When Unmet |
|---|---|---|
| `If-None-Match` on GET/HEAD | Avoid redownloading unchanged representations | `304` |
| `If-Modified-Since` on GET/HEAD | Only redownload if modified after timestamp | `304` |
| `If-Match` on PUT/PATCH/DELETE | Write only if current representation matches strong validator | Usually `412 Precondition Failed` |
| `If-Unmodified-Since` on writes | Proceed only if unmodified since known timestamp | Usually `412` |
| `If-None-Match: *` on creation | Proceed only if no representation exists yet | Usually `412` if already exists |

Optimistic concurrency example:

```http
PATCH /v1/products/sku_1 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "prod-v42"

{"name":"Áo khoác mới"}
```

If the current strong ETag mismatches:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-failed",
  "title": "Data has changed",
  "status": 412,
  "detail": "Read the current version before updating."
}
```

ETags compare representation versions. They are **not idempotency keys**: idempotency keys identify one business intent across retries; `If-Match` prevents lost updates when concurrent intents modify the same resource.

## 17. CDNs, Gateways, Proxies, and Content Transformation

A production path may span:

```text
Client
  ↓
CDN / HTTP Cache
  ↓
API Gateway / Reverse Proxy
  ↓
Origin API
  ↓
Database and services
```

CDNs serve fresh hits directly or issue conditional GETs when stale. Gateways may compress JSON, strip/add headers, or transform bodies. If a gateway alters representation bytes without keeping strong ETags aligned, clients receive broken validators.

Clarify:

- Which tier generates ETags and attaches cache policies?
- Which tier compresses or transforms representations?
- Do ETags differ between gzip and identity?
- Are `Vary: Accept-Encoding` and `Vary: Accept-Language` preserved across every hop?
- Do proxies handle `304` and cache metadata cleanly?
- Is the CDN permitted to cache responses carrying `Authorization` under policy?
- Is there any risk of mixing cache entries across tenants or users?

Never stop at origin unit tests. Test **end-to-end** in a production-like topology to catch cache-key and content-coding bugs.

## 18. Lists, Aggregates, and Fast-Changing Data

Not every endpoint suits the same strategy.

| Endpoint | Characteristics | Options to Consider |
|---|---|---|
| `GET /v1/countries` | Rarely changes | Longer freshness, ETag/`Last-Modified` |
| `GET /v1/products/{id}` | Moderate change rate | ETag from representation revision |
| `GET /v1/products?filter=...` | Membership and sort mutate | Collection/revision validator or result hash |
| `GET /v1/stock/{sku}` | Fast-changing stock | Short caching or uncached per consistency needs |
| `GET /v1/payment-jobs/{id}` | Progressing job status | ETag by job version, quota-bounded polling |
| `GET /v1/me/profile` | Private data | `private`/`no-store`; authorize before `304` |
| `GET /v1/reports/{id}/download` | Immutable once finalized | Strong ETag, authorized file download policy |
| `GET /v1/analytics/summary` | Multi-source aggregate | Snapshot revision/materialized view or explicit freshness |

`GET /v1/payment-jobs/{id}` returning `304` while a job is processing only says **the status representation hasn't changed since last check**—it does not mean the job finished, canceled, or reached a terminal state.

### 18.1. Caching Does Not Provide Consistency Across Multi-Page Reads

A client reading 10 pages via offsets can encounter mutations mid-scan. Even with accurate per-page ETags/`Last-Modified`, items inserted or deleted earlier shift pages, causing duplicates or skips. If a full consistent snapshot is required, use a snapshot/cursor protocol designed for it.

## 19. Measuring Before and After

A high `304` ratio is not a guaranteed win if each revalidation still executes heavy DB queries and JSON serialization just to hash the body.

| Metric | Meaning |
|---|---|
| `304` ratio on conditional requests | Body reuse efficiency |
| Fresh cache hits at CDN/client | Requests avoiding origin entirely |
| Response bytes and egress bandwidth | Wire savings |
| p50/p95/p99 latency | Whether callers actually receive faster responses |
| Serialization/hashing CPU | Cost incurred to compute validators |
| DB query count/cost | Whether ETags eliminate heavy queries |
| Origin revalidation RPS | Concurrent revalidation load hitting origin |
| False cache misses | ETags changing even when representations stayed equivalent |
| Stale/incorrect cache incidents | Wrong data due to flawed revisions or keys |
| Per-tenant/role `304`s | Scope errors or metadata leaks |

### 19.1. Revalidation Stampede

If thousands of caches expire together at 10:00:00, they can simultaneously flood origin with `If-None-Match`. Even if most receive `304`, origin still faces a spike.

Mitigations depending on stack:

- Well-chosen freshness lifetimes.
- Single-flight/coalesced revalidation at caches or gateways.
- Background refreshes for materialized views.
- Concurrency limits, quotas, and backpressure.
- Controlled stale policies where business permits.
- Monitoring origin RPS alongside wire bytes.

Never stretch cache lifetimes on financial, inventory, or private permissioned data beyond acceptable staleness just to boost hit rates.

## 20. HTTP and Security Test Suite

| Test Case | Scenario | Expectation |
|---|---|---|
| Initial GET | No validator | `200`, body, valid ETag |
| Matching ETag | `If-None-Match` current tag | `304`, **no body** |
| Mismatched ETag | `If-None-Match` old tag | `200`, new body |
| Weak match | Client `W/"v7"`, server `"v7"` | `304` on `If-None-Match` |
| Multiple ETags | One tag in list matches | `304` |
| Wildcard | `If-None-Match: *`, resource exists | `304` on GET/HEAD |
| Matching `Last-Modified` | IMS equals reliable last change | `304` if unmodified since |
| Stale `Last-Modified` | IMS before last edit | `200` |
| Both conditional headers | ETag differs, timestamp matches | `200` because ETag takes precedence |
| Both conditional headers | ETag matches, timestamp differs | `304` because ETag takes precedence |
| Client lost cached body | Receives `304` with no stored copy | Does not parse empty JSON; re-fetches full body |
| Normal `HEAD` | `HEAD` request | Metadata only, no body |
| Conditional `HEAD` | Matching ETag | `304`, no body |
| Unauthorized | Expired token, lacking permission | `401/403/404` per policy, **never `304`** |
| Cross-tenant | A's ETag sent by B | Never matches or leaks cross-tenant data |
| Field permission revoked | Caller lost email access | Never validates old body containing email |
| Private data | Multi-user cache/CDN | Never serves wrong representation |
| Two locales | VI and EN sharing URI | Proper `Vary`/variants |
| Compression | Gzip vs. identity | Distinct strong ETags when bytes differ |
| Collection item added | New item alters page membership | Affected page validator updates |
| Joined DB data changes | Inventory changes while product row unchanged | Never emits false `304` |
| Body/version race | DB mutates between queries | Body and ETag come from same snapshot |
| Gateway compression | End-to-end HTTP | ETag/`Vary` accurate across proxies |
| `304` metadata | `Date`, `Cache-Control`, `ETag`, `Vary` | Accurate headers, absent body |
| Unconditional request | GET without validators | Never returns `304` unprompted |
| Internal failure | DB unavailable | Never masks `5xx` with stale `304` |
| `If-Match` weak | Weak tag on `PATCH` | Rejected by strong comparison |
| `If-Match` stale | Version changed | `412`, no write |
| Same-second updates | `Last-Modified` shares second | Version/ETag prevents false `304` |
| Browser account switch | Same `/me/profile` URL | Never reuses previous identity's body |

After tests run, verify **actual cache bodies and representations**, not just HTTP codes. A system can return syntactically valid `304`s for the wrong variant or tenant, leaving clients on stale or unauthorized data.

## 21. Common Anti-Patterns

**"304 means the API returned an empty list."** False. `304` carries no representation body; clients reuse stored copies.

**"ETag matches because the main row's `updatedAt` didn't change."** Insufficient when the body joins other tables or services.

**"When `If-Modified-Since` is present, just compare timestamps."** Wrong when `If-None-Match` is also present; ETag takes precedence.

**"Weak ETags can't be used for GET."** False; `If-None-Match` uses weak comparison.

**"Weak ETags are safe for `If-Match`."** False; `If-Match` requires strong comparison.

**"`max-age=300` proves origin won't change for 300 seconds."** No; it is a cache freshness policy, not a data lock.

**"`no-cache` = `no-store`."** False; `no-cache` allows storage yet requires revalidation before reuse.

**"Adding `Vary` makes the CDN handle authorization automatically."** `Vary` differentiates request headers, not identities/tenants.

**"Skip authorization when ETag matches."** False; `304` leaks metadata and validates unauthorized representations.

**"Instances can generate random per-instance ETags."** Destroys cache hits and causes inconsistency.

**"Gzip and identity can share one strong ETag regardless of bytes."** Violates strong representation equivalence.

**"Hashing the whole body always cuts CPU."** Still requires building the full body to hash; savings are mainly network bandwidth.

**"ETags guarantee consistent multi-page pagination snapshots."** No; separate requests can still observe different points in time.

## 22. Practice Scenario

A team needs to optimize two endpoints:

1. `GET /v1/catalog/products?locale=vi`, public catalog updated a few times daily.
2. `GET /v1/me/billing-summary`, private payment summary containing sensitive caller data.

### Public Catalog

Illustrative contract:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "catalog-vi-rev-85"
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
```

Clients cache bodies for 300 seconds per policy. When revalidating:

```http
GET /v1/catalog/products?locale=vi HTTP/1.1
If-None-Match: "catalog-vi-rev-85"
```

The server returns `304` if the revision genuinely covers **the entire selected representation**, including additions, deletions, and sort order. When changed, return a fresh `200`.

### Private Billing Summary

Conservative contract:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
```

ETags are unnecessary when data/policy forbid cache storage. If private revalidation is genuinely needed, also solve: identity/session-partitioned caching, field permissions, representation-accurate validators, revocation handling, and never serving one account's body to another.

**Self-check questions:**

1. Why can't a client blindly parse JSON when receiving `304`?
2. Server holds ETag `"v8"`, while client sends `If-None-Match: "v7"` and a matching `If-Modified-Since`. Which condition wins?
3. Do weak ETags work with `If-None-Match`? With `If-Match`?
4. How can an ETag tied only to product version go wrong when inventory lives in another service?
5. Why doesn't `private` prevent client-side cross-account leaks when switching accounts?
6. Why can origin CPU remain high even with a high `304` rate?

**Answer hints:** (1) `304` has no body; (2) `If-None-Match`, returning fresh `200`; (3) yes under weak comparison, no under strong comparison; (4) body changes without version changing; (5) apps must partition/clear local caches per session; (6) backend may still query and serialize the full body just to compute the ETag.

## 23. Checklist for Applying `ETag` and `Last-Modified`

- [ ] Defined endpoint URIs, queries, headers, and selected representations.
- [ ] ETags follow valid syntax, stay opaque and stable, and contain no secrets.
- [ ] Strong vs. weak ETags separated and compared properly.
- [ ] Never share the same strong ETag across content codings with differing representation bytes.
- [ ] `Last-Modified` relies on trustworthy timestamps accounting for one-second precision and clock skew.
- [ ] `If-Modified-Since` ignored when `If-None-Match` is present.
- [ ] Conditional GET/HEAD returns `304` accurately with zero body.
- [ ] `304` carries required cache metadata and is never treated as a business error.
- [ ] `200` bodies and validators belong to the exact same snapshot of the selected representation.
- [ ] Authentication and tenant/object/field authorization execute before returning `304`.
- [ ] `Cache-Control` picks `public`/`private`/`no-cache`/`no-store` per policy.
- [ ] `Vary` covers variant-selection headers without replacing authentication/authorization.
- [ ] CDNs/gateways keep compression, ETags, and cache keys aligned.
- [ ] Revisions cover joins, collection membership, sorting, paging, and returned fields.
- [ ] Clients/caches keep and reuse valid bodies on `304` rather than parsing empty JSON.
- [ ] `HEAD`, `If-Match`, and other preconditions follow HTTP semantics.
- [ ] Tests cover same-second updates, body/version races, multi-instance consistency, and proxy transforms.
- [ ] Measured egress bytes, origin RPS, serialization CPU, DB cost, and latency.
- [ ] Sensitive data never shared or revalidated past permissions just to boost cache hits.
- [ ] SDKs/OpenAPI document validators, `Cache-Control`, and `200`/`304` responses cleanly.

**Conclusion:** `ETag` and `Last-Modified` let HTTP verify **whether a stored representation remains valid**. Conditional GET/HEAD can slash bandwidth on unchanged data, yet stays safe only when validators accurately reflect selected representations, `304` omits bodies, cache policies and `Vary` align, and authorization always runs. This improves performance through **accurate HTTP contracts**, not shortcuts skipping queries or security.

### Reference Specifications

- **RFC 9110 — HTTP Semantics**: Conditional Requests, ETag, Last-Modified, `If-None-Match`, `If-Modified-Since`, `If-Match`, and `304`. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9111 — HTTP Caching**: freshness, revalidation, `Cache-Control`, and `Vary`. https://www.rfc-editor.org/rfc/rfc9111
- **RFC 5861 — HTTP Cache-Control Extensions**: `stale-while-revalidate` and `stale-if-error`. https://www.rfc-editor.org/rfc/rfc5861
- **RFC 9457 — Problem Details for HTTP APIs**: contractual structured errors for preconditions. https://www.rfc-editor.org/rfc/rfc9457
- **OpenAPI Specification 3.1**: describing headers and `200`/`304`/`412` responses. https://spec.openapis.org/oas/v3.1.1.html
- **MDN — HTTP conditional requests**: practical examples and guides. https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests

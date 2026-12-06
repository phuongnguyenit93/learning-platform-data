# ETag, Last-Modified, and Conditional Read Requests

## 1. The Problem: Re-Reading a Resource When Data Has Not Changed

In REST APIs, applications frequently call **GET** to retrieve a resource's representation: product details, order info, categories, or configuration. Repeated reads often return identical content. Sending the entire JSON every time wastes bandwidth, transmission time, serialization resources, and sometimes the effort of assembling the representation.

**HTTP conditional requests** let a client express: *"I already hold a version of this resource; send the content again only if the representation to be used has changed."* Two common validators are:

- **ETag (entity tag):** an opaque version/identifier label issued by the server for a representation.
- **Last-Modified:** the timestamp when the server believes the representation was last modified, formatted as an HTTP-date.

Clients can send back:

- **If-None-Match:** compares against a held ETag.
- **If-Modified-Since:** compares against a received Last-Modified timestamp.

If revalidation conditions on a valid GET/HEAD request show the representation has not changed, the server can return **304 Not Modified** and **send no response body**. If the representation changed, the server returns **200 OK** with the new representation and new validator.

Example of a client calling a public endpoint:

~~~http
GET /api/products/prod-42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v7"
Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT

{"id":"prod-42","name":"Sổ tay","price":45000}
~~~

Later, when revalidating the version:

~~~http
GET /api/products/prod-42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v7"

HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: public, max-age=60
Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT
~~~

The client can continue using the matching stored representation if it remains eligible for reuse. **304 carries no JSON body**; it confirms cache conditions for a known representation, rather than acting as a success response carrying a new resource.

Within the REST API design module, this mechanism should be understood alongside **URIs, GET/HEAD, HTTP status codes, cache policies, per-representation ETags, authentication/authorization, OpenAPI, and Java/Spring testing**.

> **Rule to remember:** ETag/Last-Modified are **validators**; If-None-Match/If-Modified-Since are **conditions sent by the client**; 304 is the **revalidation result when the representation has not changed**, not a status code for any arbitrary bodyless response.

## 2. Three Concepts to Keep Separate

| Concept | Question Answered | Examples |
|---|---|---|
| **Representation** | What content is returned for a resource in the request context? | Product JSON, per Accept/locale/permissions |
| **Validator** | How do we compare representation versions? | ETag, Last-Modified |
| **Freshness/cache policy** | How long can a stored copy be used without asking the server? | Cache-Control: max-age=60, no-cache |

An ETag **does not by itself mean the response is cacheable**. Conversely, `Cache-Control: max-age=60` does not force the server to emit an ETag. They work together both to leverage fresh windows and to revalidate when needed.

### 2.1. General Flow

~~~mermaid
sequenceDiagram
    participant C as HTTP Client / Cache
    participant A as REST API
    C->>A: GET /products/42
    A-->>C: 200 OK + body + ETag "v7"
    Note over C: Store representation if policy allows
    C->>A: GET /products/42 + If-None-Match "v7"
    A->>A: Check permissions, resource, and validator
    alt Representation unchanged
      A-->>C: 304 Not Modified + headers, no body
      Note over C: Reuse matching stored body
    else Representation changed
      A-->>C: 200 OK + new body + ETag "v8"
      Note over C: Update stored copy
    end
~~~

The diagram simplifies the main flow and omits authentication failures, deleted resources, requests with multiple preconditions, and intermediate HTTP caches. **Never compare ETags and return 304 before checking access permissions and current resource state.**

### 2.2. Distinguishing Data Source from Representation

A product in the database has column `version = 7`, yet its public representation can change when:

- Product price changes.
- An embedded related category name changes.
- A client selects another language via Accept-Language.
- The API changes fields/expand or content negotiation.
- Authorization policy hides or reveals a field.

Thus, the validator must reflect the **representation returned in the request context**, rather than defaulting to a single DB row's version regardless of how the body is assembled.

## 3. ETag: Opaque Version Tag of a Representation

### 3.1. Syntax and Meaning

A syntactically valid ETag is a quoted string; a weak ETag carries the **W/** prefix:

~~~http
ETag: "product-42-v7"
ETag: W/"product-42-v7"
~~~

Clients must treat ETag values as **opaque**: never parse the string to infer DB versions, timestamps, hashes, security properties, or update ordering. Servers may use versions, hashes, or other labels as long as they adhere to the comparison semantics they advertise.

Do not confuse ETag with:

- A resource URI or primary key.
- An access token or authorization signature.
- A cryptographically authenticated integrity check; ETag is not a security checksum by default.
- Last-Modified; one is a tag, the other is a timestamp.

### 3.2. Strong ETag vs. Weak ETag

| Type | Example | Comparison Guarantee | Used in GET Revalidation |
|---|---|---|---|
| **Strong entity tag** | "p42-v7" | Distinguishes representations whenever representation data changes significantly for strong comparison | Yes |
| **Weak entity tag** | W/"p42-v7" | Two representations may differ bytewise yet are considered equivalent under server-chosen semantics | Yes |

HTTP uses two comparison functions:

- **Strong comparison:** matches only if *both tags are strong* and their opaque tags are identical.
- **Weak comparison:** matches if the opaque tags are identical, regardless of any `W/` prefix.

**If-None-Match uses weak comparison**; this is a key point when optimizing GET/HEAD. Meanwhile, **If-Match**, typically used with conditional updates, uses strong comparison to guard against concurrent edits.

Examples:

| Current Validator | Client Header | Comparison Result for If-None-Match |
|---|---|---|
| "abc" | If-None-Match: "abc" | Match |
| W/"abc" | If-None-Match: "abc" | Match under weak comparison |
| "abc" | If-None-Match: W/"abc" | Match under weak comparison |
| "abc" | If-None-Match: "xyz" | No match |

Clients must never add/strip `W/` themselves to "change" tag strength; the server is responsible for issuing validators with accurate semantics.

### 3.3. How Are ETags Generated?

| Strategy | Strength | Risks/Checks Needed |
|---|---|---|
| **Hash of representation bytes** | Tied directly to generated content | May require serializing/building body first; Content-Encoding and variants must be considered |
| **Resource version** | Cheap if DB already maintains accurate version increments | Misses changes from joined tables, locale, or projections |
| **Composite version** | Incorporates related data and rendering version | Must ensure every change affecting the representation updates the tag |
| **Gateway/storage-managed ETag** | Convenient if infrastructure provides accurately | Never assume an object store's ETag is always a content hash as clients expect |

If `/products/42` includes `name` and `price`, a version-based ETag works when **every body-relevant change increments version**. If the body expands `categories.name` and updating the category does not bump product version, that ETag becomes a **false validator**.

### 3.4. Strong Tags and Content-Encoding

When the same resource can return both gzip-compressed and uncompressed representations, their byte contents differ. One **strong ETag** should not be reused across different content codings when representation bytes differ. Servers can emit distinct strong tags per content coding or use a weak validator where suitable.

Illustrative example:

~~~http
Vary: Accept-Encoding
ETag: "p42-v7-gzip"
Content-Encoding: gzip
~~~

versus:

~~~http
Vary: Accept-Encoding
ETag: "p42-v7-identity"
~~~

These are merely application-chosen example labels, not a mandatory format. **Vary** helps caches recognize differences caused by request headers affecting representations, while ETag must accurately reflect equivalence of the selected representation.

### 3.5. Why Is Hashing Not Always Better Than Versioning?

If a server must query the entire aggregate, build JSON, compress, and hash **before learning it can return 304**, DB/CPU cost can rival a 200 request. Conditional GET then saves mostly network bandwidth.

An accurately maintained source version enables cheap checks, yet is safe only if it covers **all data affecting the response**. Choose a validator generation approach by trading off correctness, computation cost, complexity, and cache scope.

## 4. Last-Modified: Time-Based Validator

Last-Modified indicates when the origin server believes the representation was last modified, in **HTTP-date** syntax:

~~~http
Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT
~~~

Example of a client storing the header and sending:

~~~http
If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT
~~~

If the server determines the representation has not changed since that timestamp under applicable conditions, a GET/HEAD response may be 304.

### 4.1. Last-Modified Differs from Record Creation Time

- **createdAt:** when the resource was created.
- **updatedAt:** when the database record was updated.
- **Last-Modified:** timestamp serving as validator for the **current representation**.

If an API embeds category info and the category changes, Last-Modified derived solely from `product.updatedAt` may fall short. Compute it across related components or omit Last-Modified if accuracy cannot be guaranteed.

### 4.2. One-Second Resolution Limit

HTTP-date has **one-second** precision. If a representation changes twice within the same second, Last-Modified can collide even though content changed.

~~~text
10:00:00.100  product price 45,000
10:00:00.800  product price 49,000
Last-Modified both show: 10:00:00 GMT
~~~

A client relying solely on If-Modified-Since may miss the update when the server evaluates time at insufficient resolution. Hence, for rapidly changing resources, **prefer an accurate ETag**; Last-Modified can supplement when reliable.

**Never treat millisecond DB timestamps as having the same resolution in HTTP Last-Modified.** Understand HTTP-date conversion, rounding, and comparison to prevent false precondition evaluations.

### 4.3. Clock Skew and Unreliable Timestamps

If multiple nodes have skewed clocks or data replicates asynchronously, `updatedAt` may move backward or reflect a timestamp before a newer version becomes visible. Use consistent time sources and versioning mechanisms, verifying consistency during replica failovers.

If a client sends an invalid date, that header must never trigger a 500 error. If a client sends a future timestamp or a value meaningless for versioning, the server must follow HTTP rules and validate its logic; never treat client headers as access rights or proof that data updated.

## 5. If-None-Match: ETag Precondition

### 5.1. Single ETag

A client previously received:

~~~http
ETag: "product-42-v7"
~~~

It requests:

~~~http
GET /api/products/prod-42 HTTP/1.1
If-None-Match: "product-42-v7"
~~~

If the current representation still has a matching tag under weak comparison and other conditions hold, **304** is the appropriate response. If the current tag is `"product-42-v8"`, the response is **200** with body and validator v8.

### 5.2. List of ETags

The header may carry multiple tags:

~~~http
If-None-Match: "product-42-v5", "product-42-v7", W/"product-42-v6"
~~~

The condition matches if **any** tag in the list matches the current ETag per If-None-Match rules.

Never write a naive comma-splitting parser that ignores entity-tag syntax, quoted strings, and valid formatting. In Java/Spring, use the framework's HTTP precondition handling rather than raw string comparison.

### 5.3. Wildcard in If-None-Match

~~~http
If-None-Match: *
~~~

The asterisk matches when a **current representation exists for the target resource** per HTTP rules. For GET/HEAD, this condition can lead to 304 if the resource currently exists and the request is authorized. If the resource does not exist, this is **no reason to return 304**: the server processes according to resource state, e.g., 404.

For a **creating PUT**, `If-None-Match: *` is also commonly used to require *create only if the resource does not yet exist*; if that condition fails, the response for non-GET/HEAD methods is typically **412 Precondition Failed**, not 304. Conditional updates are distinguished further below.

### 5.4. ETag Is Not an Authentication Token

A client can guess or know an old ETag. If a resource now belongs to another tenant or read permissions were revoked, the server must never return 304 merely because If-None-Match matches. **Authentication/authorization and current resource state must be evaluated before using validators to short-circuit a response.**

## 6. If-Modified-Since: Timestamp Precondition

A client read:

~~~http
HTTP/1.1 200 OK
Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT
ETag: "product-42-v7"
Content-Type: application/json

{"id":"prod-42","price":45000}
~~~

A client not using ETags may send:

~~~http
GET /api/products/prod-42 HTTP/1.1
If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT
~~~

If the current Last-Modified is **not later than** the header timestamp, the server can return 304 per standard HTTP rules. If modified after that time, the server returns 200 with the new representation.

Notes:

- If-Modified-Since is defined primarily for **GET and HEAD**; for other methods, servers do not apply it for the same revalidation semantics.
- The header value must be a **valid HTTP-date**. For invalid values, the server ignores the condition rather than guessing.
- Last-Modified must not be derived solely from the requester's clock; it must reflect origin representation state.
- If an accurate timestamp cannot be determined, omit Last-Modified and rely on ETag.

### 6.1. When Both Headers Are Sent

~~~http
GET /api/products/prod-42 HTTP/1.1
If-None-Match: "product-42-v6"
If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT
~~~

When **If-None-Match is present**, the server **must ignore If-Modified-Since** when evaluating this read precondition. This is neither "return 304 if either header matches" nor an AND of both conditions.

Suppose the current ETag is `"product-42-v7"` while Last-Modified still reads 10:00:00 GMT due to two edits in the same second:

- `If-None-Match: "product-42-v6"` **does not match**.
- The server does not use the If-Modified-Since result to overturn that conclusion.
- For a valid GET request, return **200** containing the new representation.

This is a major benefit of ETag when Last-Modified lacks sub-second resolution.

## 7. Status 304 Not Modified: What May and May Not Be Sent?

**304** applies to conditional GET/HEAD when preconditions allow using a stored representation; it is neither an empty-body 200 nor 204 No Content.

Example:

~~~http
HTTP/1.1 304 Not Modified
Date: Wed, 18 Nov 2026 10:05:00 GMT
ETag: "product-42-v7"
Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=60
Vary: Accept-Language
~~~

### 7.1. Key Properties of 304

- **No message body**. Never send empty JSON, Problem Details, or a new resource body with status 304.
- Appropriate headers let caches **update metadata of the stored response** to continue serving the representation.
- 304 **does not mean the resource was deleted, the body is null, or the user lacks permission**.
- Returning 304 may still require querying/checking metadata and authorization; "sending no body" does not mean "zero CPU/DB cost".
- APIs can return 304 for eligible HEAD requests even though HEAD never carries a response body.

Under HTTP semantics, an origin generating 304 must include the required metadata headers from the corresponding 200 response—such as **ETag, Vary, Cache-Control, Expires, Content-Location, Date**—when applicable. Last-Modified should generally stay consistent when used. Avoid sending headers describing a new payload that could mislead clients into expecting a body.

### 7.2. When Must 304 Never Be Returned?

| Situation | Appropriate Response | Why |
|---|---|---|
| Old ETag does not match current representation | 200 (if authorized to read) | Client needs the new body |
| No read precondition sent and resource exists | 200 | Client did not request revalidation |
| Resource does not exist or is hidden | 404/410 per contract and permissions | No current accessible representation exists |
| Unauthenticated client on private API | 401 with appropriate challenge | Do not let validators bypass authentication |
| Client lacks read permission | 403 or 404 per concealment policy | Do not let 304 leak permissions/existence |
| Server cannot reach DB and has no valid fallback | Appropriate 5xx error | Do not fabricate "unchanged" when unable to verify |
| Client sends PUT with mismatched If-Match | 412 | This is a write precondition, not GET revalidation |
| Server wants to report create/delete success with no body | 201/204/202 per business case | 304 does not express write results |

### 7.3. What Will a Client Without a Cached Copy Do with 304?

If a client manually sends If-None-Match **without holding a matching representation**, it may receive 304 and have no body to render. That is not the right way to fetch data initially.

Clients should send conditional headers only when holding a valid copy to compare against; if the stored body is unusable or cache metadata no longer aligns, **send an unconditional GET** to obtain 200 and the representation. 304 is not a convenience API for merely asking "does the resource exist?" in all contexts.

## 8. Evaluation Order of HTTP Preconditions

For common GET/HEAD requests, remember this practical order:

1. Check **authentication, authorization, URI, and representation**; early errors follow HTTP semantics.
2. If the request carries **other preconditions** such as If-Match or If-Unmodified-Since, they have their own standard precedence and may halt further processing.
3. If **If-None-Match** is present, evaluate ETag matching against the current validator using weak comparison.
4. If **If-None-Match is absent** and If-Modified-Since is present for GET/HEAD, evaluate Last-Modified timestamp.
5. If revalidation preconditions indicate no change, return 304; if changed, return 200 with the current representation.

Viewed as a simple flow:

~~~mermaid
flowchart TD
    A[GET or HEAD to resource] --> B{Valid authentication and read permission?}
    B -->|No| C[401 / 403 / 404 per policy]
    B -->|Yes| D{Resource and representation exist?}
    D -->|No| E[404 / 410]
    D -->|Yes| P[Evaluate other preconditions if present]
    P --> F{If-None-Match present?}
    F -->|Yes| G{Current ETag matches?}
    G -->|Yes| H[304 with no body]
    G -->|No| I[200 with body for GET]
    F -->|No| J{Valid If-Modified-Since present?}
    J -->|No| I
    J -->|Yes| K{Modified after timestamp?}
    K -->|No| H
    K -->|Yes| I
~~~

The diagram intentionally focuses on the two **conditional read request** headers; full handling of all preconditions must obey the RFC and framework. Never use this simplified diagram to hand-code precondition logic across all HTTP methods.

### 8.1. Why Does If-Match Differ from If-None-Match?

- **If-None-Match** on GET/HEAD avoids **re-downloading** a representation when the validator matches.
- **If-Match** typically prevents **overwriting a newer version** when a client updates a resource. It uses strong comparison; mismatch usually leads to **412 Precondition Failed**.
- **If-Unmodified-Since** is a timestamp-based write precondition with limited precision.
- **428 Precondition Required** can be returned by a server when requiring preconditions to prevent lost updates.

Example conditional update:

~~~http
PUT /api/products/prod-42 HTTP/1.1
If-Match: "product-42-v7"
Content-Type: application/json

{"name":"Sổ tay mới","price":49000}
~~~

If the current version already differs, return 412 rather than overwriting. This is **conditional update behavior**, not a 304 scenario; also verify atomicity between version checking and the write operation.

## 9. Combining Validators with Cache-Control

Validators let servers and caches determine **whether a representation has changed**. Cache-Control guides **when a cache may serve stored content** and whether it must contact the server.

| Directive | Primary Meaning | Impact on Conditional GET |
|---|---|---|
| **public** | Permits shared caches to store if other rules allow | Useful for public catalogs |
| **private** | Response is for private caches only, not shared caches | Fits user-dependent data |
| **max-age=60** | 60-second freshness lifetime per cache rules | While fresh, caches generally skip revalidation |
| **s-maxage=60** | Freshness for shared caches | Can differ from private cache max-age |
| **no-cache** | Cache may store, **must revalidate before reuse** per requirement | Generates If-None-Match / If-Modified-Since |
| **no-store** | Caches must not store response per policy | No stored copy to revalidate under standard caching |
| **must-revalidate** | Once stale, must not reuse without successful revalidation | Restricts serving stale data |

### 9.1. no-cache Is Not Synonymous with no-store

Two responses:

~~~http
Cache-Control: private, no-cache
ETag: "my-order-v7"
~~~

and:

~~~http
Cache-Control: no-store
ETag: "my-order-v7"
~~~

**are not alike**.

- With **private, no-cache**, a private cache may store the response yet must verify with the origin or valid revalidation before reuse. ETag enables receiving 304 instead of re-downloading JSON.
- With **no-store**, a compliant HTTP cache does not store the response for reuse; expecting automatic 304 bandwidth savings from a browser-cached copy is wrong.

An application may actively manage data and validators outside HTTP caches, provided this complies with security policies, data requirements, and contracts. **Never add an ETag assuming `no-store` still saves browser-cache bandwidth.**

### 9.2. max-age and When Revalidation Happens

Example:

~~~http
Cache-Control: public, max-age=60
ETag: "catalog-v12"
~~~

During freshness, caches can reuse the stored response **without sending requests to the origin**. Once stale (or when the client requests appropriate revalidation), the cache can send If-None-Match. If 304 is returned, metadata is updated and the body is reused per cache rules.

**304 still incurs a network round-trip** between cache/client and the validating tier. When the goal is reducing latency for rarely changing public resources, well-chosen freshness is often more effective than forcing revalidation on every request. Conversely, rapidly changing data may need low `max-age` or `no-cache` to stay fresh.

### 9.3. Multi-Tier Caching

A read journey can pass through:

~~~mermaid
flowchart LR
    U[App or browser] --> B[Private HTTP cache]
    B --> G[Gateway / CDN / Shared cache]
    G --> A[Origin REST API]
    A --> D[(Database / Read model)]
~~~

Each tier can check freshness or issue conditional requests downstream. A 304 from the origin allows the CDN to reuse its stored body; the CDN can return **200 with body from cache** to the end client or return 304 to a conditional client, depending on the request and cache state.

Therefore, **never assume the end client always sees 304** simply because the origin emitted 304. Logs/metrics must distinguish edge responses from origin responses.

### 9.4. Negative Caching for 404/410

HTTP caches may also store certain error responses like 404/410 under applicable rules. If a resource did not exist and is then created, a cached 404 can prolong the "not found" state.

For resources that can appear/recover quickly, account for TTL and invalidation on **negative caches**. Never solve stale 404s by emitting fake 304s: a "not found" response and an existing representation are two different states.

## 10. Validators Must Match Both Representation and Permissions

### 10.1. Content Negotiation and Vary

The same URI `/api/products/prod-42` can return:

- Vietnamese JSON for `Accept-Language: vi`.
- English JSON for `Accept-Language: en`.
- A representation with `Content-Encoding: gzip` when accepted.
- Another media type representation, e.g., `application/vnd.example.product+json`.

If content varies by request header, declare appropriate **Vary** so caches select the right variant. For example:

~~~http
HTTP/1.1 200 OK
Vary: Accept-Language, Accept-Encoding
ETag: "p42-v7-vi-gzip"
Content-Encoding: gzip
~~~

The ETag must validate the exact selected representation. Never emit the identical strong ETag for two bytewise-different representations expecting caches to infer context. If a weak ETag is shared across semantically equivalent variants, ensure that matches the standard and API usage.

### 10.2. Fields, Expand, and Query Parameters

Requests:

~~~http
GET /api/orders/42?fields=id,status
GET /api/orders/42?fields=id,status,totalAmount&expand=customer
~~~

can return different bodies. Query strings are normally part of the URI used for cache keys, yet gateways/CDNs may be configured to ignore or normalize certain query parameters. **Never let cache keys collapse two URIs with differing representations.**

If ETag is generated from `order.version` yet an expanded `customer` changes, the validator can be wrong. Build ETags covering the **shape and related data**, or omit validators for expansion combinations whose accuracy cannot be ensured.

### 10.3. Personal Data and Multi-Tenancy

Suppose user A and user B both call `GET /api/orders/42`. One might lack permission to view the order, or each might see a different subset of fields. Therefore:

1. **Authentication/authorization** must execute on every request, including conditional requests.
2. If user B lacks permission, never return 304 simply because user A previously saw an identical ETag.
3. Never use shared caches for private data without a trusted isolation/authorization design.
4. ETag must never act as proof of resource ownership; it is purely a validator.
5. If permissions are revoked, GET with an old ETag must reflect **current** permission policy, never revalidating forbidden copies.

Example response for a personal resource:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "order-42-view-v5"
Content-Type: application/json
~~~

This policy is only an option when private cache storage is acceptable. For sensitive data where storage must be forbidden, prefer **no-store**; automatic conditional GET cache savings will then be limited.

**Warning:** Simply adding `Vary: Authorization` does not make a shared cache safe for multi-user data. Obey Cache-Control, key/permission design, and intermediary cache rules; when unsure, choose `private` or `no-store` per data classification.

### 10.4. Deleted, Hidden, or Re-Permissioned Resources

A public product can be unpublished; an order can be soft-deleted; a caller can lose permissions. In that situation, a conditional request:

~~~http
GET /api/orders/42 HTTP/1.1
If-None-Match: "order-42-v5"
~~~

does not automatically get 304. The server must check:

- Does the resource still have an accessible current representation?
- Is deletion exposed via 410 or concealed via 404?
- Does the caller hold sufficient read permissions (401/403/404 per security model)?
- If permitted and a representation exists, does the current validator match?

**Returning 304 for an old ETag when a resource is deleted or forbidden is wrong**; it lets clients retain unauthorized data or leaks existence.

## 11. Business Scenarios and Caching Decisions

| Resource | Volatility | Reference Validator Usage | Reference Cache Policy |
|---|---|---|---|
| Public catalog | Periodic price/name updates | Strong ETag from accurate version or hash; Last-Modified if reliable | public, intentional short max-age |
| Versioned document | Nearly immutable | Stable ETag per representation, Last-Modified | Long TTL if URI carries version and never mutates |
| Personal order | Changing state and sensitive | ETag tied to state and permissions; omit if hard to verify accurately | private, no-cache or no-store per classification |
| Paginated order list | Volatile due to inserts/deletes/sorts | Validator covering query shape, page, and data version if feasible | Usually cautious with freshness/caching |
| Static binary file | Changes per version | Exact strong ETag for selected representation | Long cache when filename/version is immutable |
| Aggregated dashboard | Reads multiple sources | Composite validator if properly maintained; or TTL only | Based on staleness tolerance and cost |

No single header set fits every endpoint. Choose based on **publicness, required freshness, change rate, payload size, validator computation cost, network latency, permission management, and invalidation capability**.

### 11.1. Rapidly Changing Data Example

Endpoint `GET /api/stock/{sku}` has stock quantities fluctuating dozens of times per second. A one-second Last-Modified easily misses consecutive updates. Consider accurate ETag/sequence versions and business staleness tolerance. **Caches must never serve as the source of truth to confirm stock reservation** in checkout transactions; write operations must check authoritative inventory.

### 11.2. Immutable-by-URI Data Example

A file `/assets/manual-v3.pdf` never changes after publication and can use long cache freshness and a stable ETag. When updated, the system creates `/assets/manual-v4.pdf`. This reduces conditional requests; not every file needs revalidation on every read.

### 11.3. Collections and Pagination Example

The ETag for `GET /api/products?category=books&sort=name&page=2` must reflect **that specific result page**, not merely one product's version. If a product is inserted prior to page 2, page 2's membership shifts even though items previously on page 2 did not change. Collection validators are therefore harder to maintain than single-resource validators; use query version/snapshot strategies or omit ETags where accuracy cannot be guaranteed.

## 12. Implementing Conditional GET in Java/Spring MVC

### 12.1. Why Use Framework Support?

Manual comparisons like:

~~~java
if (clientHeader.equals(currentEtag)) {
    return ResponseEntity.status(304).build();
}
~~~

miss full ETag syntax, tag lists, weak comparison, wildcards, precedence of If-None-Match over If-Modified-Since, HEAD, and other HTTP preconditions. They also easily overlook authorization, Vary, and required 304 headers.

**Prefer the framework's battle-tested HTTP precondition support**, paired with validators accurately generated per representation.

### 12.2. ProductSnapshot and Controller Example

The code below illustrates Spring MVC in Spring Framework 6 / Spring Boot 3. Types are defined to make the example self-contained; real implementations must integrate repositories, security, and application version management.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

record ProductView(String id, String name, long price) {}

record ProductSnapshot(
        String id,
        long representationVersion,
        Instant modifiedAt,
        ProductView view) {}

interface ProductReader {
    // Must check identity, permissions, status, and tenant before returning snapshot.
    ProductSnapshot readVisible(
            String id, Authentication authentication);
}

@RestController
class ProductReadController {
    private final ProductReader reader;

    ProductReadController(ProductReader reader) {
        this.reader = reader;
    }

    @GetMapping("/api/products/{id}")
    ResponseEntity<ProductView> get(
            @PathVariable String id,
            Authentication authentication,
            WebRequest webRequest,
            HttpServletResponse servletResponse) {

        // Enforce authorization and resource checks before revalidation.
        ProductSnapshot current = reader.readVisible(id, authentication);

        // Example assumes a single JSON representation per ID within permission scope.
        // Version must change whenever any field in ProductView changes.
        String etag = "\"product-" + current.id()
                + "-v" + current.representationVersion() + "\"";
        long lastModified = current.modifiedAt()
                .truncatedTo(ChronoUnit.SECONDS)
                .toEpochMilli();

        // Preserve cache policy even when checkNotModified emits 304.
        servletResponse.setHeader(
                HttpHeaders.CACHE_CONTROL, "private, no-cache");

        // Spring handles GET/HEAD preconditions per HTTP rules.
        // If true, the framework has already populated the revalidation response.
        if (webRequest.checkNotModified(etag, lastModified)) {
            return null;
        }

        return ResponseEntity.ok()
                .eTag(etag)
                .lastModified(lastModified)
                .cacheControl(CacheControl.noCache().cachePrivate())
                .body(current.view());
    }
}
~~~

**Design explanation:**

1. **readVisible** must enforce authentication, authorization, and resource state before retrieving validators. If missing or forbidden, return 404/403/401 per contract; never let the request turn into 304.
2. **representationVersion** is the version of **ProductView in this illustrative contract**, not automatically a DB version if the body depends on joins or locale.
3. **Last-Modified** is truncated to seconds when emitted. ETag distinguishes sub-second changes provided version is maintained properly.
4. **WebRequest.checkNotModified** handles read preconditions, including If-None-Match precedence over If-Modified-Since, rather than raw string comparison.
5. **ResponseEntity** on the 200 branch returns the body and related headers. On the 304 branch, Spring already configured status/validators; returning `null` simply ends handler execution after successful precondition evaluation.
6. **private, no-cache** lets private caches store while forcing revalidation before reuse; this is only a policy example. For sensitive data requiring no storage, switch to `no-store` per classification.

The example assumes a single fixed representation and a consistent snapshot: **view, version, and modifiedAt** must originate from the same logical resource state. Fetching version first and data later in separate transactions risks returning a 200 body that does not match its ETag.

### 12.3. Applicability Conditions and Production Adjustments

- **Security:** requires an appropriate SecurityFilterChain, token validation, and permission checks; never trust a client-supplied arbitrary authentication object.
- **Vary and content negotiation:** if responses vary by Accept-Language, Accept-Encoding, or scope/fields, generate variant-specific validators, add proper Vary headers, and test.
- **Cache-Control:** `public, max-age` for public resources can perform better than `private, no-cache`; never copy product cache settings onto personal order APIs.
- **HEAD:** Spring MVC generally supports HEAD via GET mappings; verify responses omit bodies while keeping consistent status and headers.
- **Error handling:** 404, 403, 401, and server errors must never accidentally turn into 304.
- **Hash/ETag format:** examples use version and ID for clarity. If ID/version could leak sensitive metadata, use appropriate opaque tokens instead of exposing raw metadata directly.
- **Storage errors:** if current version cannot be verified and no reliable fallback exists, never return 304 by guessing data "probably didn't change".

### 12.4. Shallow ETag Filter and Its Limitations

Some Spring apps use **ShallowEtagHeaderFilter** to generate ETags from rendered responses. This can save client/cache bandwidth on revalidation, yet generating ETags this way still requires the application to **process, serialize, and buffer the response** first, so it does not necessarily reduce database or CPU load.

If heavy queries are the bottleneck, adding shallow ETags is insufficient. Measure query count, representation build time, bandwidth, and p95/p99 before and after. Be careful with large or streaming responses; a filter buffering bodies impacts memory and does not suit every endpoint.

## 13. OpenAPI Contract for Conditional Reads

OpenAPI should document supported request headers, response headers, and **bodyless** 304 status. Abbreviated example:

~~~yaml
paths:
  /api/products/{id}:
    get:
      summary: Read product with conditional HTTP caching
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
        - name: If-None-Match
          in: header
          required: false
          description: >
            One or more entity-tags from an earlier representation.
            For GET, a matching current validator yields 304.
          schema:
            type: string
          example: '"product-42-v7"'
        - name: If-Modified-Since
          in: header
          required: false
          description: >
            HTTP-date of a previously seen Last-Modified.
            Ignored when If-None-Match is present.
          schema:
            type: string
          example: "Wed, 18 Nov 2026 10:00:00 GMT"
      responses:
        '200':
          description: Current product representation
          headers:
            ETag:
              schema:
                type: string
            Last-Modified:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
        '304':
          description: >
            Representation has not changed according to the
            applicable conditional request. No response body.
          headers:
            ETag:
              schema:
                type: string
            Last-Modified:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
        '401':
          description: Authentication required or invalid
        '403':
          description: Insufficient permission
        '404':
          description: Product not found or deliberately hidden
components:
  schemas:
    Product:
      type: object
      required: [id, name, price]
      properties:
        id:
          type: string
        name:
          type: string
        price:
          type: integer
          format: int64
~~~

This is an **illustrative OpenAPI snippet** omitting full securitySchemes, error schemas, Vary/Content-Encoding, cache scopes, and multi-variant policies. In real endpoints, document validator reliability and access requirements clearly.

**Important when generating SDKs:** declaring a 304 response in OpenAPI does not make generated HTTP clients automatically cache bodies, emit conditional headers, or merge 304 with cached copies. That depends on the HTTP library, cache configuration, and client logic. An SDK without an integrated cache may receive 304 as a bodyless status and must handle it explicitly.

## 14. Testing Conditional GET/HEAD

### 14.1. Testing via curl

First fetch representation and headers:

~~~bash
curl -i \
  -H 'Accept: application/json' \
  https://api.example.test/api/products/prod-42
~~~

Suppose the returned ETag is `"product-42-v7"`; test revalidation:

~~~bash
curl -i \
  -H 'If-None-Match: "product-42-v7"' \
  https://api.example.test/api/products/prod-42
~~~

When the resource is unchanged and the caller has permission, expect 304 with **no JSON body**. Send an older tag:

~~~bash
curl -i \
  -H 'If-None-Match: "product-42-v6"' \
  https://api.example.test/api/products/prod-42
~~~

Expect 200 with the current representation and new ETag.

Test Last-Modified:

~~~bash
curl -i \
  -H 'If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT' \
  https://api.example.test/api/products/prod-42
~~~

Test HEAD:

~~~bash
curl -I \
  -H 'If-None-Match: "product-42-v7"' \
  https://api.example.test/api/products/prod-42
~~~

Note that **curl -I sends HEAD**, which does not prove GET returns the right body. Test both GET and HEAD. Use only authorized environments, and never record real tokens or sensitive data in shared logs.

### 14.2. Contract Test Matrix

| # | Request and Server State | Expected Result | What to Verify |
|---:|---|---|---|
| 1 | Unconditional GET, resource exists | 200 | Has body, ETag/Last-Modified if declared |
| 2 | GET with matching If-None-Match | 304 | No body, matching validator/cache headers |
| 3 | GET with mismatched If-None-Match | 200 | Has new body and current ETag |
| 4 | GET with ETag list, one matches | 304 | List parser and weak comparison work properly |
| 5 | GET with weak tag `W/"abc"`, server holds strong `"abc"` | 304 if condition matches | If-None-Match uses weak comparison |
| 6 | GET with `If-None-Match: *` and current representation exists | 304 if request authorized | Wildcard handled properly |
| 7 | GET with If-Modified-Since equal to Last-Modified | 304 if unchanged | HTTP-date parsed accurately |
| 8 | GET with Last-Modified newer than If-Modified-Since | 200 | Client receives updated representation |
| 9 | GET with **mismatched** If-None-Match and matching If-Modified-Since | 200 | If-None-Match takes precedence |
| 10 | GET with malformed If-Modified-Since | Treated as if header were absent | Does not 500 or arbitrarily return 304 |
| 11 | GET with missing/expired token even if tag matches | 401 | Proper challenge returned, not bypassed by 304 |
| 12 | GET cross-tenant resource even if tag matches | 403/404 per policy | Does not leak existence or data |
| 13 | GET deleted resource even if old tag matches | 404/410 per policy | Never returns 304 for removed representation |
| 14 | HEAD with matching If-None-Match | 304 | No response body |
| 15 | Unconditional HEAD, resource exists | 200 | Metadata matches GET, no body |
| 16 | GET with different locale/fields variant | 200 or 304 for exact variant | Never validates against wrong shape |
| 17 | GET via gateway/CDN and stale cache | 200/304 per cache chain | Never mixes users/variants |
| 18 | PUT with mismatched If-Match | 412 | Not confused with 304, data not overwritten |
| 19 | DB unable to verify current representation | Appropriate contract error | Never fabricates 304 |

The matrix should run through **supported real HTTP clients**. Proxies, CDNs, and SDKs may handle 304s or modify headers themselves, so origin outcomes and app-observed outcomes are not always identical.

### 14.3. Spring MockMvc Fragment

Assuming a test class with MockMvc, valid authentication setup, and ProductReader returning a ProductSnapshot at version 7:

~~~java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.head;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;

// Fragment inside a test class with injected mockMvc and security configured:
@Test
void matchingEtagReturns304WithoutBody() throws Exception {
    mockMvc.perform(get("/api/products/prod-42")
            .header(HttpHeaders.IF_NONE_MATCH, "\"product-prod-42-v7\""))
        .andExpect(status().isNotModified())
        .andExpect(header().string(
                HttpHeaders.ETAG, "\"product-prod-42-v7\""))
        .andExpect(content().string(""));
}

@Test
void oldEtagReturns200WithBody() throws Exception {
    mockMvc.perform(get("/api/products/prod-42")
            .header(HttpHeaders.IF_NONE_MATCH, "\"product-prod-42-v6\""))
        .andExpect(status().isOk())
        .andExpect(header().string(
                HttpHeaders.ETAG, "\"product-prod-42-v7\""))
        .andExpect(content().json("""
            {"id":"prod-42","name":"Sổ tay","price":45000}
            """));
}

@Test
void conditionalHeadHasNoBody() throws Exception {
    mockMvc.perform(head("/api/products/prod-42")
            .header(HttpHeaders.IF_NONE_MATCH, "\"product-prod-42-v7\""))
        .andExpect(status().isNotModified())
        .andExpect(content().string(""));
}
~~~

**This is a test fragment**, not a standalone runnable class. To run it, set up a WebMvc/Spring Boot test context, inject `mockMvc`, stub `ProductReader`, and provide a principal/token with read rights. If security filters reject the request before it reaches the controller, the result may be 401; never disable production security just to test 304.

### 14.4. Testing Rapid Sub-Second Updates

A subtle bug to catch:

1. Write price 45,000 at `10:00:00.100`, returning ETag v7 and Last-Modified `10:00:00 GMT`.
2. Write price 49,000 at `10:00:00.800`, changing ETag to v8 while Last-Modified stays `10:00:00 GMT`.
3. Client sends both `If-None-Match: "v7"` and `If-Modified-Since: 10:00:00 GMT`.

**Expected:** 200 with the new price because If-None-Match does not match and takes precedence. If code evaluates the date first, it may wrongly return 304.

Tests should control snapshots/clocks rather than using real-time `Thread.sleep`; use controlled test data/clocks to produce two versions within the same second.

### 14.5. Security and Variant Testing

- Same ETag yet caller lost permissions → never return 304.
- Tenants A and B never share cached copies despite similar URIs/paths or proxy query normalization.
- Different Accept-Language and Content-Encoding → matching body/ETag/Vary.
- Different fields/expand queries → ETag reflects exact content.
- After deleting/hiding a resource, stale If-None-Match requests → reflect current access status.
- When the CDN serves from cache, Vary and Cache-Control remain properly enforced.

These cases require **integration tests across production-equivalent infrastructure**, not just MockMvc controller calls.

## 15. Measuring Benefits and Costs of Conditional GET

Do not add ETags to every endpoint without a clear goal. For a catalog API averaging 50 KB responses:

- 10,000 full 50 KB body downloads transfer roughly **500 MB of body data** (decimal units, excluding headers/protocol overhead).
- If 80% of revalidations see no change and clients/caches hold valid bodies, the server avoids sending bodies for roughly 8,000 requests.
- Theoretical body savings in this example are about **400 MB**, though actual results depend on cache coverage, compression, proxies, mutation rates, and other transfer overheads.

This is a **hypothetical calculation**, not production telemetry. Measure these metrics:

| Metric | Question Answered |
|---|---|
| **304 / conditional GET count** | How many requests revalidated successfully? |
| **200 after conditional GET** | How often did representations actually change or validators miss? |
| **Edge cache hit / miss / revalidation** | Is the CDN serving from cache or always hitting origin? |
| **Response bytes / egress** | Did data transfer volume actually drop? |
| **Origin CPU, DB queries, serialization time** | Did validator checks avoid expensive work? |
| **p50/p95/p99 end-to-end latency** | Are clients faster or still waiting on round-trips? |
| **Validator computation latency** | Is hashing/versioning creating a new bottleneck? |
| **4xx/5xx by query and authorization** | Are 304s returned improperly, leaking data, or causing retry loops? |

### 15.1. A High 304 Rate Does Not Prove Optimal Performance

A system with a high 304 ratio that still executes 200 ms queries and hashes large JSON on every request saves bandwidth without saving much CPU/DB. A CDN with well-chosen freshness can serve 200 from the edge **without touching the origin**, outperforming forcing the origin to handle every conditional GET.

Evaluate **total cost per successful read, latency, and data correctness**, rather than maximizing 304 ratios in isolation.

### 15.2. Validator Consistency

With multiple app instances behind a load balancer, every instance must generate identical validators for **the same representation**. Avoid random values, local deployment timestamps, or unstable serialization ordering when building strong ETags if instances could emit different bytes.

If one node reads from a lagging replica and returns an old ETag after the client already saw a newer version, users can experience version regression. Evaluate read-model/cache consistency, routing, and version computation, especially when Last-Modified or ETag drives 304 decisions.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating ETag as cache TTL | Serves stale copies or revalidates wrongly | Separate validators from Cache-Control |
| Treating no-cache as synonymous with no-store | Misunderstands private cache storage | Pick directives matching storage and freshness policy |
| Comparing If-None-Match with `equals` | Misses weak tags, lists, wildcards | Use HTTP framework conditional handling |
| Prioritizing If-Modified-Since when both present | Risk of false 304 on sub-second updates | If-None-Match takes precedence |
| Deriving Last-Modified from createdAt only | Misses updates | Use representation modification time or omit |
| Treating millisecond timestamps like HTTP-date | Misses multiple sub-second edits | Use accurate ETags, truncate cleanly, and test |
| Using one strong ETag for gzip and identity bytes | Violates strong validator semantics | Issue distinct validators per selected representation |
| Building ETag from row version while expand changes | Client keeps stale body | Version/hash must cover full representation |
| Returning 304 before checking permissions | Leaks existence, reuses forbidden data | Check auth/tenant/ACL first |
| Returning 304 for deleted resources | Client keeps invalid representation | Check lifecycle, return 404/410 per contract |
| Returning JSON body with status 304 | Violates protocol semantics | 304 carries only appropriate headers |
| Returning 304 on failed PUT precondition | Confuses read and write preconditions | Use 412 with atomic version checks |
| Enabling public caching on private orders | Cross-user leak risk via shared caches | Use private/no-store per classification |
| Ignoring Vary or query shape | Cache serves wrong language/fields/expand | Align keys/validators with variants |
| Using shallow ETag assuming DB queries stop | Does not offload origin, may buffer heavily | Measure DB/CPU and optimize versions/queries |
| Clients sending If-None-Match without a stored body | Receives 304 with nothing to render | Revalidate only when holding a reusable copy |
| Skipping tests through real CDN/proxy | Behavior differs in production | Integration test across cache layers |

## 17. Practice Exercises and Suggested Answers

### Exercise 1 — Choosing 200 or 304

Server holds current ETag `"article-v8"`. Client sends:

~~~http
GET /api/articles/42 HTTP/1.1
If-None-Match: "article-v7"
~~~

**Question:** Which status should be returned if the resource exists and the caller is authorized? What if the client's tag is `"article-v8"`?

**Hint:** Mismatched v7 → 200 with v8 body. Matching v8 → 304, no body, with appropriate revalidation headers.

### Exercise 2 — Strong and Weak Comparison

Server sends:

~~~http
ETag: W/"product-v9"
~~~

A reading client sends:

~~~http
If-None-Match: "product-v9"
~~~

**Question:** Does it match? What if a client uses `If-Match: "product-v9"` for a write operation?

**Hint:** If-None-Match uses **weak comparison**, so it matches when opaque tags are equal. If-Match uses **strong comparison**, where a weak current ETag cannot strongly match under those rules; the write precondition fails.

### Exercise 3 — Both Preconditions Present

Server holds ETag `"v12"` and Last-Modified `Wed, 18 Nov 2026 10:00:00 GMT`. Client sends:

~~~http
GET /api/products/42 HTTP/1.1
If-None-Match: "v11"
If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT
~~~

**Question:** Return 304 or 200?

**Answer:** 200 if the resource is valid and readable. If-None-Match is present and **does not match**, so the server ignores If-Modified-Since; never use the matching timestamp to return 304.

### Exercise 4 — Sub-Second Updates

An API updates price from 45,000 to 49,000 within the same second. HTTP-date Last-Modified stays unchanged, while database version bumps from 10 to 11.

**Question:** Which validator should be emitted to distinguish the two representations? What must be verified?

**Hint:** An accurate ETag based on version 10/11 or content, ensuring every meaningful body change updates ETag. Verify body and version are fetched from the same snapshot; if prices derive from other sources, version must cover them.

### Exercise 5 — no-cache and no-store

Two endpoints:

1. Public catalog, updated hourly.
2. Sensitive payment profile, forbidden from client/cache storage.

**Question:** Which policies fit best? Does ETag always yield benefits?

**Hint:** The catalog can use short `public, max-age` and ETag to revalidate once stale. The sensitive profile can use `no-store`, preventing HTTP caches from storing bodies to leverage 304; ETag does not yield standard HTTP cache savings here.

### Exercise 6 — Skipping Authorization on Conditional GET

User A previously viewed order 42 and saved ETag `"order-v5"`. Next day permissions are revoked, yet the client still sends `If-None-Match: "order-v5"`.

**Question:** May the server return 304?

**Answer:** No. Authorization must evaluate current permissions; return 403 or concealment 404 per policy, never revalidating a forbidden representation merely because ETag matches.

### Exercise 7 — Language Variants

Two clients both GET `/api/articles/42`, one requesting Vietnamese and the other English. Content differs, yet the server emits the same strong ETag `"v8"` and caches have no Vary.

**Question:** What is the risk and how do you fix it?

**Hint:** Caches may serve the wrong representation, and a single strong ETag fails to distinguish different bodies. Add `Vary: Accept-Language` and issue variant-accurate validators or an explicit representation/URL strategy; test both languages through a real cache.

### Exercise 8 — Performance Evaluation

After enabling `ShallowEtagHeaderFilter`, the 304 rate rises by 70%, yet origin SQL counts and p95 latency stay nearly unchanged.

**Question:** Is this a complete failure? What else should be measured?

**Hint:** Not necessarily. It may save body bytes/bandwidth while still executing DB queries and serialization. Measure egress, response bytes, client latency, CPU, memory/buffering, and resource costs; consider cheap version/read-model validators or appropriate TTL caching.

## 18. Checklist Before Deploying Conditional Caching

- [ ] Identified the resource and **selected representation** validated by ETag/Last-Modified?
- [ ] ETag is valid, treated as opaque, and has explicit strong/weak semantics?
- [ ] Every change affecting the body updates the validator or invalidates revalidation?
- [ ] Last-Modified reflects the representation, not defaulting to createdAt or an unrelated row timestamp?
- [ ] Accounted for one-second precision, rapid updates, clock skew, and read replicas?
- [ ] If-None-Match evaluated with weak comparison, supporting lists and wildcard `*`?
- [ ] If-None-Match takes precedence over If-Modified-Since when both exist?
- [ ] 304 returned only for eligible GET/HEAD requests, with no body and required cache headers preserved?
- [ ] 200 returns a representation matching the ETag/Last-Modified from the same data snapshot?
- [ ] Never returns 304 before checking authentication, authorization, tenant, and resource state?
- [ ] Hidden/deleted resources and DB errors return proper status codes, never turning into 304?
- [ ] Distinguished `no-cache`, `no-store`, `private`, `public`, `max-age`, `s-maxage`, and `must-revalidate`?
- [ ] Cache keys, Vary, and validators align across Accept, Accept-Language, Content-Encoding, and query fields/expand?
- [ ] Never shares private representations across tenants/users?
- [ ] Spring uses tested HTTP precondition handling rather than raw ETag string comparison?
- [ ] OpenAPI documents 200/304, conditional request headers, and 401/403/404 errors?
- [ ] Tested GET, HEAD, weak tags, tag lists, wildcards, Last-Modified, both headers together, and sub-second updates?
- [ ] Tested across clients/SDKs, gateways/CDNs, and multi-node deployments?
- [ ] Measured bandwidth, cache hits, origin CPU/DB, serialization, memory, and p95/p99 instead of 304 ratio alone?

## 19. Conclusion

**ETag** and **Last-Modified** are validators that determine whether a representation has changed. Clients send **If-None-Match** or **If-Modified-Since** on GET/HEAD to revalidate; servers return **304 Not Modified with no body** when conditions hold, or **200 OK with the new representation** when re-fetching is needed.

In REST API design, the hard part is not adding two headers. It is ensuring validators **match the representation, permissions, content variants, and resource lifecycle**, obeying **precondition precedence**, coordinating properly with **Cache-Control/Vary**, and testing both Java/Spring and intermediate caches. Only when correctness, security, and performance measurements come together does conditional GET truly reduce load and improve read efficiency.

# If-None-Match, If-Modified-Since, and 304 Responses

> **Module:** INTEGRATION_API_REST — learn REST API design built on resources, URIs, HTTP methods, and status codes alongside clear data contracts. Learners practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent stacks.  
> **Chapter:** Caching.  
> **Lesson objective:** Understand and implement **cache revalidation** with `If-None-Match`, `If-Modified-Since`, and `304 Not Modified`, from browser/CDN cache lifecycles to conditional handling in REST APIs and testing behavior when data changes.

## 1. The Problem: APIs Called Repeatedly Even When Data Rarely Changes

A documentation app displays article details:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

Initially, the API returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
ETag: W/"article-42-v7"
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT

{"id":42,"title":"Thiết kế REST API","version":7}
```

If a user re-opens the same article within a few minutes, three outcomes are possible:

1. **Stored copy is still fresh:** the cache serves stored content directly without contacting the server.
2. **Stored copy needs revalidation, content still valid:** the cache sends a **conditional request**, the server returns `304 Not Modified` with no body, and the cache keeps using the old JSON.
3. **Stored copy is invalid because content changed:** the server returns `200 OK` and the new representation; the cache replaces the old copy.

Without this mechanism, the origin may repeat identical serialization work and send large payloads. Implemented poorly, clients may see outdated content, fail to render because 304 carries no body, or worse, share data across accounts.

This lesson answers six questions:

- When do clients send `If-None-Match` or `If-Modified-Since`?
- How does ETag differ from Last-Modified, and which is more reliable in each scenario?
- If both conditions appear, which takes precedence?
- Which headers belong in a 304 response, and how do caches use them?
- What is required in Spring MVC, reverse proxies, CDNs, and OpenAPI for consistent behavior?
- How do you test and observe caching without leaking private data?

## 2. Two Concepts to Separate: Freshness and Validation

### 2.1. Freshness: No Need to Call the Origin Yet

A response can be cached and reused for a policy-defined duration:

```http
Cache-Control: public, max-age=60
```

`max-age=60` indicates how long it is considered **fresh** per HTTP cache age calculation, not simply "60 seconds from when JavaScript received the body". Caches calculate age from metadata such as `Date`, `Age`, and storage rules.

While a storable copy remains fresh, browsers or proxies can use it immediately, **with no new GET reaching the origin**. This is typically the lowest-network-cost cache hit.

### 2.2. Revalidation: Asking Whether the Old Copy Is Still Usable

When a stored copy turns stale, or policy requires checking before each reuse, the cache sends a conditional request:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
If-None-Match: W/"article-42-v7"
```

The server compares the validator against the **current selected representation**:

- If it satisfies the `If-None-Match` condition, the server returns **304**, without resending JSON.
- If it does not match, the server returns **200** with the current JSON and validator.

**304 saves body transfer** yet still usually incurs an HTTP round-trip and potential server processing. It is not equivalent to a fully fresh local browser hit.

### 2.3. Overview Model

```mermaid
flowchart TD
    USER["App needs to read a resource"] --> CACHE{"Matching stored copy<br/>eligible for use?"}
    CACHE -->|No| FULL["Normal GET"]
    FULL --> OK["200 + body + cache metadata"]
    OK --> STORE["Store representation if policy allows"]
    CACHE -->|Yes| FRESH{"Stored copy fresh<br/>and directly usable?"}
    FRESH -->|Yes| USE["Use stored body,<br/>do not call origin"]
    FRESH -->|No| REVAL["Conditional GET<br/>If-None-Match / If-Modified-Since"]
    REVAL --> STATUS{"Condition evaluation result"}
    STATUS -->|304| UPDATE["Update metadata,<br/>reuse stored body"]
    STATUS -->|200| REPLACE["Receive new body/validator,<br/>replace stored copy"]
    STATUS -->|401/403/404/5xx| ERROR["Handle error per contract<br/>and cache policy"]
```

**Note:** the diagram illustrates the common case. HTTP caching also involves stale-response rules, request directives, cache keys, shared/private caches, and other status codes; not every GET is storable, nor does 304 apply to every old copy.

## 3. HTTP Validators: The Basis for Revalidation

A **validator** characterizes a representation well enough to verify whether a stored copy still matches the current representation.

| Response Validator | Request Precondition | Advantages | Limitations |
|---|---|---|---|
| `ETag` | `If-None-Match` | Identifies specific version/representation; does not rely directly on clock precision | Server must emit stable validators consistent with body/variants |
| `Last-Modified` | `If-Modified-Since` | Easy when data has a reliable update timestamp | Limited timestamp precision; rapid edits may collide in one second; clock skew |
| Both | Client may send both | Compatible with diverse caches/clients | **`If-None-Match` takes precedence** when both appear on GET/HEAD |

A validator is not an "access permission". Even an accurate ETag never lets a caller bypass authentication, authorization, or cache storage policies.

### 3.1. ETag: Representation Version Tag

For example:

```http
ETag: "article-42-v7"
```

This string is opaque to clients. The server may base it on a record revision, content fingerprint, or another scheme. With a **strong ETag** (no `W/` prefix), representations sharing the tag must satisfy strong comparison for the selected representation's bytes.

A weak ETag looks like:

```http
ETag: W/"article-42-v7"
```

A weak ETag indicates representations can be treated as **semantically** equivalent, even if bytes are not identical—for example, if serialization formatting shifts while meaningful client content stays equivalent, per the API's validator policy.

**When validating caches via `If-None-Match`**, HTTP uses **weak comparison**. Hence a weak request validator can still match. By contrast, **`If-Match`** for protecting updates uses strong comparison: never assume a weak ETag from a GET works for guarding every PUT/PATCH.

### 3.2. Which Changes Require Updating the ETag?

For the same `/api/articles/42` resource:

| Change | Validator Impact |
|---|---|
| Title returned in JSON changes | Validator must identify the new representation |
| New field added to API representation | Must evaluate impact on ETag and client compatibility |
| Internal-only record update not affecting representation | Weak validator may stay if semantics are unchanged |
| Language changes from `vi` to `en` | Needs variant-accurate validators and `Vary` policy |
| Different servers produce byte-different representations | Never arbitrarily assign the same strong ETag |
| Compressed vs. uncompressed responses differ bytewise | Strong ETag must handle content-coding differences properly |

If ETag is generated randomly on every request, revalidation rarely yields 304. If ETag uses only a static ID, the server can falsely return **304** after content updates. Both errors break caching in opposite ways.

An ETag **does not have to** be a cryptographic hash, and clients have no right to infer internal fields from it. Never embed access tokens, emails, or sensitive data verbatim inside an ETag.

### 3.3. Last-Modified: Last Modification Timestamp

A response can include:

```http
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT
```

When revalidating without ETag, the client sends:

```http
If-Modified-Since: Tue, 17 Nov 2026 08:00:00 GMT
```

The server checks whether the representation changed after that timestamp. If **not modified after the timestamp**, eligible GET/HEAD requests can receive `304`. If newer changes occurred, return the new representation.

GMT HTTP-dates generally resolve to **seconds**. If data is edited twice within the same second, Last-Modified alone cannot distinguish them. Database timestamps have fractional seconds, yet HTTP-dates still carry that format limit.

Across multiple nodes, clock skew or timestamps reflecting processing time instead of actual commits can make Last-Modified unreliable. For fast-changing resources, **prefer an ETag designed around the representation**.

### 3.4. Should Both ETag and Last-Modified Be Sent?

Yes, when appropriate. For example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
ETag: W/"article-42-v7"
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT

{"id":42,"title":"Thiết kế REST API","version":7}
```

Modern clients usually prefer ETag, while others may use Last-Modified. The server must keep **both describing the exact same representation**. If ETag reflects version 8 while Last-Modified still reflects version 7 due to buggy updates, revalidation becomes unpredictable and risks stale data bugs.

## 4. If-None-Match: Checking Whether the Representation Still Matches

### 4.1. Conditional GET Flow

After receiving ETag `W/"article-42-v7"`, the client sends:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
Accept: application/json
If-None-Match: W/"article-42-v7"
```

Suppose the current representation still corresponds to revision 7:

```http
HTTP/1.1 304 Not Modified
Date: Wed, 18 Nov 2026 09:02:00 GMT
ETag: W/"article-42-v7"
Cache-Control: public, max-age=60, must-revalidate
```

**No body.** The client/cache holding the representation uses the body stored from the prior `200` and updates metadata per HTTP caching rules.

If revision 8 is now current, the old tag mismatches:

```http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 09:05:00 GMT
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
ETag: W/"article-42-v8"
Last-Modified: Wed, 18 Nov 2026 09:04:00 GMT

{"id":42,"title":"Thiết kế REST API nâng cao","version":8}
```

The client stores the new version and will use ETag `W/"article-42-v8"` next time.

### 4.2. Weak Comparison in If-None-Match

On GET/HEAD, the `If-None-Match` precondition uses **weak comparison**. That means the opaque tag portion can match even if one or both tags are weak, per validator equivalence rules.

Examples:

| Current ETag | Request Header | Matches for GET If-None-Match? |
|---|---|---|
| `"v7"` | `If-None-Match: "v7"` | Yes |
| `W/"v7"` | `If-None-Match: W/"v7"` | Yes |
| `"v7"` | `If-None-Match: W/"v7"` | Yes under weak comparison |
| `W/"v7"` | `If-None-Match: "v7"` | Yes under weak comparison |
| `"v8"` | `If-None-Match: "v7"` | No |

Clients holding multiple stored representations may send a list:

```http
If-None-Match: "v5", W/"v6", "v7"
```

If **any value** matches the current validator per `If-None-Match` rules, the precondition fails to allow transmitting content on GET, and the server can return 304 subject to remaining conditions.

### 4.3. What Does If-None-Match: * Mean?

The syntax:

```http
If-None-Match: *
```

checks **whether any current representation exists**, rather than a specific revision.

- For GET/HEAD on a resource with a current representation, the "none match" condition fails; the typical outcome branch is `304`.
- For state-changing operations like a creating PUT at a known URI, `If-None-Match: *` is commonly used to **create only if no representation currently exists**; when the resource already exists, failing the precondition typically yields **`412 Precondition Failed`**, not 304.

Evaluate preconditions according to the HTTP semantics of the **invoked method**. Never apply a single "if ETag matches return 304" rule across every method.

## 5. If-Modified-Since: Time-Based Validation

Suppose a client stored a representation with:

```http
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT
```

The client sends:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
If-Modified-Since: Tue, 17 Nov 2026 08:00:00 GMT
```

If the server evaluates that the current representation was not modified after that time, the typical response is:

```http
HTTP/1.1 304 Not Modified
Date: Wed, 18 Nov 2026 09:07:00 GMT
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT
Cache-Control: public, max-age=60, must-revalidate
```

If the representation was modified more recently:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Last-Modified: Wed, 18 Nov 2026 09:06:00 GMT
Cache-Control: public, max-age=60, must-revalidate

{"id":42,"title":"Bài viết đã cập nhật"}
```

### 5.1. Cases Requiring Caution

- If `If-Modified-Since` **is not a valid HTTP-date**, the server ignores that condition rather than guessing.
- If the same request includes `If-None-Match`, the server **ignores `If-Modified-Since`** in GET/HEAD evaluation per precedence rules.
- If a representation can update multiple times within one second, timestamps alone cannot prevent false 304s.
- If the server lacks a reliable `Last-Modified` or does not support it for the resource, never fake precision using cache timestamps or request time.
- The `Last-Modified` timestamp must originate from committed representation data or version; never emit the response transmission time as a fake "modification" on every request.

### 5.2. Do Not Confuse If-Modified-Since with If-Unmodified-Since

| Header | Typical Intent | Typical Methods | When Condition Fails |
|---|---|---|---|
| `If-Modified-Since` | Reload only if content **changed after timestamp** | GET/HEAD | `304` if unchanged and other conditions hold |
| `If-Unmodified-Since` | Act only if data **was not modified after timestamp** | PUT/PATCH/DELETE or eligible conditional requests | `412` if data changed |
| `If-None-Match` | On GET/HEAD: cache revalidation | GET/HEAD | `304` if tag matches |
| `If-Match` | Guard updates using strong validators | PUT/PATCH/DELETE | `412` if tag mismatches |

`If-Match` and `If-Unmodified-Since` relate to optimistic concurrency; this lesson focuses on revalidation, yet distinguishing them prevents turning GET caching logic into write-guard logic.

## 6. When Both If-None-Match and If-Modified-Since Are Present

Here is the crucial rule to remember:

> For GET/HEAD, **If-None-Match takes precedence over If-Modified-Since**. When a request contains If-None-Match, the server ignores If-Modified-Since when deciding whether to return 304.

Example:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
If-None-Match: W/"article-42-v7"
If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT
```

Suppose the current representation is revision 8 with Last-Modified `09:04 GMT`. By timestamp, 09:04 is not after 10:00, which could trick custom code into concluding "unchanged". Yet **ETag v7 mismatches v8**, so the server must return **200 + representation v8** on a normal GET path.

### 6.1. Decision Table

Assuming the resource exists, caller has permission, and no higher-precedence precondition applies:

| `If-None-Match` | `If-Modified-Since` | Current State | Appropriate Normal GET Result |
|---|---|---|---|
| Omitted | Omitted | Representation exists | `200 + body` |
| Matches | Omitted | Equivalent ETag | `304` |
| Mismatches | Omitted | Different ETag | `200 + body` |
| Omitted | Valid, no newer edit | Unchanged since timestamp | `304` |
| Omitted | Valid, newer edit exists | Modified after timestamp | `200 + body` |
| Mismatches | Date implies "unchanged" | ETag mismatches | **`200 + body`** |
| Matches | Date implies "modified" | ETag matches | **`304`** |
| Omitted | Malformed date | Time condition ignored | `200 + body` |
| `*` | Any | Current representation exists | `304` for GET/HEAD when condition applies |

**Never compare raw header strings via `header.equals(etag)`.** Account for weak/strong comparison, tag lists, wildcards, HTTP precondition precedence, and method semantics.

### 6.2. Typical Evaluation Flowchart

```mermaid
flowchart TD
    REQ["GET /resource"] --> NORMAL["Check auth, permissions, existence,<br/>normal request conditions"]
    NORMAL --> FAIL{"Request allowed<br/>to proceed?"}
    FAIL -->|No| ERR["Return appropriate error<br/>401/403/404..."]
    FAIL -->|Yes| SELECT["Select representation variant<br/>and its validator"]
    SELECT --> ET{"If-None-Match present?"}
    ET -->|Yes| MATCH{"Current ETag matches<br/>weak comparison?"}
    MATCH -->|Yes| NM["304 Not Modified<br/>no body"]
    MATCH -->|No| OK["200 OK<br/>current representation"]
    ET -->|No| LM{"Valid and applicable<br/>If-Modified-Since?"}
    LM -->|No| OK
    LM -->|Yes| CHANGED{"Representation modified<br/>after timestamp?"}
    CHANGED -->|Yes| OK
    CHANGED -->|No| NM
```

*This diagram is simplified for common conditional GETs. HTTP defines additional preconditions such as If-Match/If-Unmodified-Since/If-Range with their own evaluation order. Do not use a simplified diagram to replace the full precondition algorithm of RFC 9110.*

## 7. What Does 304 Not Modified Really Mean?

`304 Not Modified` is a 3xx HTTP status used when preconditions on GET/HEAD show **there is no need to transfer the representation again** to a client/cache holding a valid copy.

Properties:

1. **304 has no message body.** Never add JSON `{"message":"unchanged"}` or an empty body carrying another business meaning.
2. **304 is not a redirect.** It does not point to a target URI like 301/302.
3. **304 is not 204.** `204 No Content` indicates an action completed with no content to return; `304` pertains to conditional requests and reusing a stored representation.
4. **304 does not replace access control.** Permission checks, resource state, and security rules must still pass before returning it.
5. **304 does not prove content will never change.** It only confirms the validator matched during this evaluation.
6. **304 does not necessarily reach the end client.** A CDN can get 304 from the origin and return 200 with body from its cache to the browser.

### 7.1. Headers to Preserve in 304

The server must send the applicable cache metadata it would send on an equivalent 200 response, such as:

- `Date`
- `ETag`
- `Cache-Control`
- `Expires`
- `Vary`
- `Content-Location`

These fields tell caches **which stored entry** to update and the reuse policy going forward. `304` has no content body, even though it carries metadata headers.

For example:

```http
HTTP/1.1 304 Not Modified
Date: Wed, 18 Nov 2026 09:10:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: W/"article-42-v7"
Vary: Accept-Language
```

Never attach `Content-Type: application/json` to justify sending a JSON body in a 304 response. HTTP has strict framing/content rules for 304; the simplest and safest API practice is **writing no body** and letting the HTTP framework finalize the response.

### 7.2. What Does a Cache Do Upon Receiving 304?

Suppose a cache holds:

```text
Cache key: /api/articles/42 + Vary variants
Body:      {"id":42,"title":"Thiết kế REST API","version":7}
ETag:      W/"article-42-v7"
Age/state: needs revalidation
```

Upon receiving 304:

1. The cache locates one or more **matching stored responses** per validator and HTTP caching rules.
2. Updates the stored entry's headers/metadata using valid headers from the 304.
3. Continues using the **stored body**, requiring no body in the 304.
4. If the updated cache entry is eligible for use, serves the representation to the consumer.

If the cache **no longer holds a matching body**, 304 does not supply enough content to render. The client must re-fetch the representation via an unconditional GET or another valid cache mechanism.

### 7.3. Does 304 Reduce Server Load?

It generally **reduces bandwidth** by skipping payload transfer, yet does not always reduce CPU or DB load:

- If the server derives ETags from lightweight metadata like a revision number, it can avoid loading and serializing the full body.
- If the server runs complex queries and serializes JSON to compute an ETag hash, origin cost approaches a 200 request.
- If a CDN serves fresh copies directly, the origin receives no request at all—a larger gain.
- If clients keep sending `Cache-Control: no-cache`, the server still handles frequent revalidations despite a long max-age.

Measure effectiveness via **bytes transferred, origin request volume, latency, and processing resources**, not solely the 304 response ratio.

## 8. Full Lifecycle: 200 → Fresh Cache → 304 → New 200

Consider the public resource `/api/articles/42`.

### Step 1 — Initial Fetch

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 09:00:00 GMT
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
ETag: "article-42-json-v7"
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT

{"id":42,"title":"REST caching","version":7}
```

The cache stores the body along with validator and metadata if storage conditions are met.

### Step 2 — Cache Is Still Fresh

During the fresh window, the application requests the content; the cache can return the stored copy **without sending a new request to the origin**. Developer tools may display a cache hit or served-from-cache indicator depending on the tool. No 304 occurs at the origin because no revalidation took place.

### Step 3 — Cache Needs Revalidation

Once stale, or when policy demands validation:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
Accept: application/json
If-None-Match: "article-42-json-v7"
```

Response:

```http
HTTP/1.1 304 Not Modified
Date: Wed, 18 Nov 2026 09:02:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "article-42-json-v7"
```

The cache updates metadata and reuses JSON v7. Applications using an automatic HTTP cache typically receive only the **final representation** rather than manually stitching 304 with the body.

### Step 4 — Data Updated

The author edits the title; representation moves to v8. Client/cache sends validator v7:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.com
If-None-Match: "article-42-json-v7"
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
ETag: "article-42-json-v8"
Last-Modified: Wed, 18 Nov 2026 09:04:00 GMT

{"id":42,"title":"REST caching nâng cao","version":8}
```

The cache replaces the old entry with v8 per policy. If the application must immediately show updated data upon edit, `max-age=60` freshness may be unsuitable: choose TTL and invalidation/revalidation per business requirements, never assuming having an ETag updates cached copies immediately.

## 9. Cache-Control Decides When Validators Are Used

`Cache-Control` and validators work together yet answer **two distinct questions**:

- `Cache-Control`: may it be stored, which caches may store it, and when can it be used without contacting the origin?
- `ETag`/`Last-Modified`: when checking back, does the stored copy still match the current representation?

### 9.1. Common Directives

| Directive | Meaning to Caches | Relation to 304 |
|---|---|---|
| `public` | Allows shared caches to store if HTTP conditions hold | Can revalidate across CDN/origin |
| `private` | Disallows shared cache storage; private caches may store | Browser can use validators to revalidate |
| `no-store` | Must not store request/response within scope | Not designed to reuse stored bodies via standard caching |
| `no-cache` | **May store**, must successfully validate with origin before reuse | Frequently triggers conditional GET and 304 |
| `max-age=60` | Allows freshness within cache-age bounds calculated from metadata | No revalidation needed while fresh unless other conditions apply |
| `s-maxage=300` | Freshness specific to **shared caches** | CDN can cache longer than browser if policy fits |
| `must-revalidate` | When stale, must not reuse without successful validation per rules | Must check with origin before reuse |
| `immutable` | Fresh responses are treated as unchanged | Reduces revalidation during fresh lifetime, suits hashed asset URLs |
| `stale-while-revalidate=30` | Where supported, allows serving stale while revalidating asynchronously | Trades freshness for latency; must check security and SLOs |

**Two misconceptions to eliminate:**

- `Cache-Control: no-cache` **does not** mean "forbid storage". It requires revalidation before reuse.
- `Cache-Control: no-store` **does not guarantee wiping** pre-existing copies or blocking writes outside HTTP caches; it instructs compliant caches not to store objects per the directive. For sensitive data, never rely on it as the sole security control.

### 9.2. Policy Selection Examples

| Endpoint | Illustrative Policy | Reason |
|---|---|---|
| Public `GET /api/articles/42` | `public, max-age=60, must-revalidate` + ETag | News/articles change moderately |
| Public `GET /api/catalog` | `public, max-age=30, s-maxage=120` + validator | Allows shared caches to differ from browsers as needed |
| Personal `GET /api/me` | `private, no-cache` + ETag if risk acceptable | Private cache can still revalidate; not stored in shared cache |
| Sensitive `GET /api/payment-methods` | `no-store` | Avoid storing financial data |
| Content-hashed asset filename | `public, max-age=31536000, immutable` | URL changes when content changes, little need for revalidation |

These are **illustrative policies**, not mandatory rules for every domain. APIs with cookies, `Authorization` headers, tenant data, permission changes, or session-based content require exact verification of shared caching rules. **Never turn on `public` for user data just to raise hit rates.**

### 9.3. Client Proactively Forcing Validation

A request can carry the directive:

```http
GET /api/articles/42 HTTP/1.1
Cache-Control: no-cache
```

This asks caches to revalidate before using a stored copy, depending on cache capabilities and policies. Browsers or proxies may attach conditional headers if they hold a validator.

This differs from response `Cache-Control: no-cache` emitted by the origin to state that stored copies need validation before every reuse. Clearly distinguish **request directives** from **response directives**.

## 10. Vary and Multiple Representations of the Same Resource

A resource can return multiple representations depending on:

- `Accept: application/json` vs. `Accept: application/xml`.
- `Accept-Language: vi` vs. `Accept-Language: en`.
- `Accept-Encoding: gzip` vs. uncompressed representation.
- Other headers affecting representation selection.

If a cache looks only at the URI, it can mistakenly serve the wrong language, format, or compression. `Vary` informs caches which request headers participate in representation selection.

### 10.1. Multilingual Example

Vietnamese response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language
ETag: W/"article-42-vi-v7"
Cache-Control: public, max-age=60

{"id":42,"title":"Thiết kế REST API"}
```

English response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: en
Vary: Accept-Language
ETag: W/"article-42-en-v7"
Cache-Control: public, max-age=60

{"id":42,"title":"REST API Design"}
```

With a different ETag for English, a client sending the Vietnamese ETag on an English request will **not trigger a false 304** using the wrong representation. The server must select the variant by headers before comparing validators.

### 10.2. Strong ETag and Content Coding

When a server sends `Content-Encoding: gzip`, representation bytes differ from the uncompressed version. Never assign the same **strong ETag** to byte-different representations in contexts where HTTP requires strong comparison. Emit distinct validators per content coding or a weak ETag designed with proper semantics.

Caches and CDNs also need `Vary: Accept-Encoding` or related variant-management rules. In practice, frameworks/proxies may handle compression automatically; emitting ETags in application code before a proxy re-encodes the response must be verified end-to-end.

### 10.3. Query Strings and Cache Keys

`GET /api/articles?tag=java` and `GET /api/articles?tag=spring` are two distinct target URIs. When caching is permitted, query parameters affecting the representation must be included in the cache key appropriately.

Especially in paginated APIs:

```text
GET /api/orders?status=PAID&cursor=A
GET /api/orders?status=PAID&cursor=B
```

are two different pages. Never share a cache entry simply because they share the `/api/orders` path. For tenant-private data, also restrict shared caching and verify permissions on every request, regardless of URI or cursor.

## 11. Browser Cache, CDN, and Origin: Where Can 304 Appear?

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as CDN / shared cache
    participant O as Origin REST API
    B->>C: GET /api/articles/42
    C->>O: GET /api/articles/42
    O-->>C: 200 + JSON + ETag
    C-->>B: 200 + JSON + ETag
    Note over B: Store representation if cache policy permits
    Note over C: Store public representation
    Note over C: CDN cache needs revalidation
    C->>O: GET + If-None-Match
    O-->>C: 304 + cache headers (no body)
    C-->>B: 200 + stored body if B needs full representation
```

A noteworthy scenario:

- **Origin logs:** `304` because the CDN revalidated and avoided transferring the body from origin.
- **CDN logs:** origin 304, client 200.
- **Browser:** may receive 200 with body from the CDN, never seeing the origin's 304.

Always specify the **tier** when reporting 304 rates. "Many 304s at origin" does not prove browsers downloaded less data or experienced faster loads.

### 11.1. What Happens When a Cached Copy Is Stale?

If the CDN cannot revalidate because the origin errors out, serving stale content depends on policy and HTTP caching rules (`must-revalidate`, `stale-if-error` where supported, etc.). Never assume the CDN always serves stale data when the origin returns `503`.

For data with strict consistency or security requirements, serving stale content may be unacceptable. Agree on maximum staleness with product/security teams and test outage scenarios.

### 11.2. When a Cache Receives 304 Without a Body

If a CDN or client lost its stored response and only holds an ETag at another layer, it cannot synthesize a payload from 304. The fix is fetching the full representation via an unconditional GET. Compliant caches must assemble responses using matching validators and metadata, never returning an empty body as data success.

### 11.3. Invalidation and Time to Show New Content

If the server updates an article from v7 to v8 while browsers hold a fresh `max-age=60` copy, browsers **may continue using v7** until freshness expires or a revalidation trigger occurs. ETags do not push change notifications proactively.

If business needs require immediate updates, consider short TTLs, active cache invalidation, push events, or suitable real-time data models. Each carries its own costs and complexity.

## 12. Security: Never Use 304 to Bypass Authorization

### 12.1. Conditional Requests Still Require Auth

Suppose a client previously had permission to read:

```http
GET /api/customers/17 HTTP/1.1
Authorization: Bearer <token-A>
If-None-Match: "customer-17-v5"
```

Later, permissions are revoked. The server **must never return 304** merely because ETag matches without checking current identity and permissions. A safe handling flow:

1. Check authentication and resource scope/tenant.
2. Check authorization on the current resource.
3. Select the representation the caller is allowed to see.
4. Only then evaluate cache validators.
5. Return `401`, `403`, `404`, or `304/200` per semantics and permission policy.

If a cache already stored a private response and the user lost permissions, client-side invalidation is a separate problem; **never use ETag as an access credential**.

### 12.2. Distinguishing Private and Shared Caches

`Cache-Control: private` prevents shared caches from storing the response. `no-store` is stricter, prohibiting storage. Choose based on sensitivity and UX.

For responses to requests carrying an `Authorization` header, HTTP caching restricts shared caches unless permitting standard directives are present. **Never assume every response with Authorization is automatically safe in a CDN**, especially as cache key settings vary by provider.

Common risks:

- CDN shared-caches by path while responses vary by cookie/session/tenant.
- `ETag` is reused across two users whose bodies differ.
- `Vary` omits headers that actually affect the representation.
- 304 is returned before authorization or based on another tenant's data.
- Bodies are served from cache bypassing system authorization policies.

### 12.3. ETag, Tracking, and Privacy

ETags can persist for long periods and reappear in repeated requests. Avoid using per-user unique values as improper tracking mechanisms; avoid embedding emails, sensitive tenant identifiers, or tokens directly inside tags.

Logs and traces also require redaction. Systems can record `304`, cache hits, and latency without storing raw `Authorization` headers, cookies, or returned payloads.

## 13. Implementing Conditional GET in Java/Spring MVC

Spring MVC supports evaluating conditional requests via `WebRequest.checkNotModified(...)`. The example below uses a **public** article resource to focus on revalidation; do not copy it as a template for private customer data without updating cache policies and permission checks.

### 13.1. Controller Using ETag and Last-Modified

```java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
public class PublicArticleController {
    private final ArticleQueryService articles;

    public PublicArticleController(ArticleQueryService articles) {
        this.articles = articles;
    }

    @GetMapping(
        path = "/api/articles/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<ArticleDto> getArticle(
            @PathVariable long id,
            WebRequest request,
            HttpServletResponse response) {

        // Ensure article is published and exists before checking validator.
        // If unauthorized or invalid state, service handles error separately.
        ArticleSnapshot snapshot = articles.findPublished(id);

        // Weak ETag example: revision changes when representation changes.
        String etag = "W/\"article-" + snapshot.id()
                + "-v" + snapshot.version() + "\"";
        long lastModified = snapshot.updatedAt().toEpochMilli();

        // Set cache metadata before checkNotModified so
        // 304 responses also carry Cache-Control.
        response.setHeader(
                HttpHeaders.CACHE_CONTROL,
                "public, max-age=60, must-revalidate"
        );

        // Spring handles If-None-Match / If-Modified-Since,
        // including precedence and setting status/validators.
        if (request.checkNotModified(etag, lastModified)) {
            return null; // Response prepared by framework; no body.
        }

        // Return body only when a new representation is needed.
        return ResponseEntity.ok()
                .eTag(etag)
                .lastModified(lastModified)
                .body(snapshot.view());
    }
}
```

**Assumptions:**

- `ArticleQueryService`, `ArticleSnapshot`, and `ArticleDto` are application-defined types. `ArticleSnapshot` holds ID, version, updatedAt, and a DTO accessor.
- `findPublished` returns a viewable resource or throws an error mapped to an appropriate HTTP status, never returning an unpublished draft and checking ETag anyway.
- `snapshot.version()` reflects every change affecting the representation, including derived/computed fields emitted in output.
- Uses a **weak** ETag because the example only promises the same revision shares semantic data equivalence, not identical JSON bytes and content coding.
- Code illustrates Spring MVC and needs appropriate service/DTO/config/tests plus header/status testing on your target Spring version.
- For responses with language/media-type variants, select the variant first, compute the matching ETag, and include appropriate `Vary`.
- `return null` is used only after `WebRequest.checkNotModified` populates the response. **Never replace** it with `ResponseEntity.ok().body(null)`, which can turn 304 into an empty-body 200.

### 13.2. Optimizing to Avoid Loading the Full Body Before Comparison

An inefficient implementation might:

1. Query dozens of tables.
2. Build a large DTO.
3. Serialize JSON to hash it.
4. Only then compare ETag and return 304.

That saves bandwidth yet still consumes database/CPU. When your model allows, optimize as follows:

```text
Request
  -> Auth/resource existence/variant
  -> Read lightweight version/updatedAt metadata
  -> Compute ETag / evaluate preconditions
       If 304: exit with no body
       If 200: load full data, build DTO, serialize JSON
```

**TOCTOU (time-of-check/time-of-use) risk:** if version changes between reading metadata and building the body, the returned ETag could describe v7 while the JSON is v8. Solve this with consistent snapshots, appropriate transaction/isolation levels, immutable cached objects, or reading version alongside data. A 200 response whose ETag mismatches its body is a severe cache bug.

### 13.3. Should 304 Be Returned for HEAD?

`HEAD` uses metadata matching GET without transferring a body. When a GET route supports HEAD under MVC rules, conditional HEAD can yield `304` if the validator matches. Test on your actual framework version; both `200` for HEAD and `304` carry no body.

Never write a separate HEAD controller returning null JSON while dropping ETag/Last-Modified if clients rely on metadata to revalidate.

### 13.4. If the API Uses Strong ETags

When generating ETags by hashing representation bytes, examine:

- At what step is the hash computed, and under which encoding/compression?
- Which variants does content negotiation produce?
- Do frameworks/proxies alter bytes after the ETag is computed?
- Do all instances produce the exact same result?
- Does serialization/hashing cost negate the benefit of 304?

If strong semantics cannot be guaranteed, a weak ETag suited for cache revalidation can be more accurate than putting a "strong" tag on a revision that does not reflect exact bytes.

## 14. Protocol Testing with curl

**Note:** `curl` does not act as a full browser cache automatically from the examples below. Use it to **explicitly send preconditions and inspect HTTP responses**.

### 14.1. Fetch ETag and Last-Modified

```bash
curl -i "https://api.example.com/api/articles/42"
```

Suppose you receive:

```http
HTTP/2 200
content-type: application/json
etag: W/"article-42-v7"
last-modified: Tue, 17 Nov 2026 08:00:00 GMT
cache-control: public, max-age=60, must-revalidate

{"id":42,"title":"Thiết kế REST API","version":7}
```

### 14.2. Send Current If-None-Match

```bash
curl -i \
  -H 'If-None-Match: W/"article-42-v7"' \
  "https://api.example.com/api/articles/42"
```

If unchanged:

```http
HTTP/2 304
etag: W/"article-42-v7"
cache-control: public, max-age=60, must-revalidate
```

No body. If updated to v8, returns 200 with the new JSON.

### 14.3. Send If-Modified-Since

```bash
curl -i \
  -H 'If-Modified-Since: Tue, 17 Nov 2026 08:00:00 GMT' \
  "https://api.example.com/api/articles/42"
```

Expect 304 if not modified after the timestamp and no higher-precedence precondition applies; 200 if modified.

### 14.4. Send Both to Test Precedence

```bash
curl -i \
  -H 'If-None-Match: W/"article-42-v6"' \
  -H 'If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT' \
  "https://api.example.com/api/articles/42"
```

If currently at v7, **ETag v6 mismatches**, so the server must return **200** even though the timestamp suggests 304. This is a critical test to catch custom implementations with reversed evaluation order.

### 14.5. Send Conditional HEAD

```bash
curl -I \
  -H 'If-None-Match: W/"article-42-v7"' \
  "https://api.example.com/api/articles/42"
```

Inspect status and validators; expect no body.

## 15. Testing with Spring MockMvc

### 15.1. Testing the HTTP Contract

The test sample below assumes the app has `PublicArticleController` and article 42 fixture at revision 7. **Not proof of executed tests**; supply database fixtures, services, Spring security setup, and proper test config.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ArticleCacheContractTest {

    @Autowired
    MockMvc mvc;

    @Test
    void normalGetReturnsBodyAndValidators() throws Exception {
        mvc.perform(get("/api/articles/42"))
            .andExpect(status().isOk())
            .andExpect(header().exists(HttpHeaders.ETAG))
            .andExpect(header().exists(HttpHeaders.LAST_MODIFIED))
            .andExpect(header().exists(HttpHeaders.CACHE_CONTROL))
            .andExpect(jsonPath("$.id").value(42));
    }

    @Test
    void matchingEtagReturns304WithoutBody() throws Exception {
        mvc.perform(get("/api/articles/42")
                .header(HttpHeaders.IF_NONE_MATCH, "W/\"article-42-v7\""))
            .andExpect(status().isNotModified())
            .andExpect(header().string(
                    HttpHeaders.ETAG, "W/\"article-42-v7\""))
            .andExpect(content().string(""));
    }

    @Test
    void staleEtagReturns200WithNewRepresentation() throws Exception {
        mvc.perform(get("/api/articles/42")
                .header(HttpHeaders.IF_NONE_MATCH, "W/\"article-42-v6\""))
            .andExpect(status().isOk())
            .andExpect(header().string(
                    HttpHeaders.ETAG, "W/\"article-42-v7\""))
            .andExpect(jsonPath("$.version").value(7));
    }

    @Test
    void ifNoneMatchOverridesIfModifiedSince() throws Exception {
        mvc.perform(get("/api/articles/42")
                .header(HttpHeaders.IF_NONE_MATCH, "W/\"article-42-v6\"")
                .header(HttpHeaders.IF_MODIFIED_SINCE,
                        "Wed, 18 Nov 2026 10:00:00 GMT"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.version").value(7));
    }

    @Test
    void conditionalHeadDoesNotReturnBody() throws Exception {
        mvc.perform(head("/api/articles/42")
                .header(HttpHeaders.IF_NONE_MATCH, "W/\"article-42-v7\""))
            .andExpect(status().isNotModified())
            .andExpect(content().string(""));
    }
}
```

To verify Last-Modified, use a fixture with a deterministic update timestamp and test `If-Modified-Since` both before and after that mark. For multi-node setups or variants, add integration tests traversing the HTTP layer, proxies, and CDNs.

### 15.2. Recommended Test Matrix

| Test ID | Setup and Request | Expected Outcome |
|---|---|---|
| CACHE-01 | Initial unconditional GET | 200, body, ETag/Last-Modified, and cache policy |
| CACHE-02 | GET with current `If-None-Match` | 304, **no body** |
| CACHE-03 | GET with stale ETag | 200 + body and new validator |
| CACHE-04 | GET with valid `If-Modified-Since`, no edit after timestamp | 304 if precondition applies |
| CACHE-05 | GET with `If-Modified-Since` prior to newer edit | 200 + body |
| CACHE-06 | Both headers present, stale ETag, date implies "unchanged" | 200 per If-None-Match |
| CACHE-07 | Multiple ETags in `If-None-Match` | 304 if any tag matches |
| CACHE-08 | Weak/strong tags sharing opaque value | Matches for GET If-None-Match under weak comparison |
| CACHE-09 | ETag `*`, resource exists | 304 for GET per HTTP rules |
| CACHE-10 | Resource does not exist | 404 per API, no fake 304 |
| CACHE-11 | Caller lacks permission yet knows ETag | Never returns 304 to bypass auth/authorization |
| CACHE-12 | HEAD with valid ETag | Proper conditional response, empty body |
| CACHE-13 | Representation modified without bumping ETag | Test catches version/validator bug |
| CACHE-14 | Two language variants | `Vary` and ETag prevent serving wrong variant |
| CACHE-15 | Compressed vs. uncompressed | Never reuses strong validator/representation improperly |
| CACHE-16 | Cache lacks body yet retains ETag | Client re-fetches full 200 |
| CACHE-17 | 304 from origin via CDN | CDN updates metadata and serves right body |
| CACHE-18 | `no-store` policy | Body not reused under standard caching |
| CACHE-19 | `Cache-Control: no-cache` | Cache stores yet revalidates before reuse |
| CACHE-20 | Request with `If-Match`/PUT fails | `412`, no 304 and no data overwrite |

Checking `status().isNotModified()` alone is insufficient if a body was written or cache metadata was dropped. Tests must assert status line, headers, and body simultaneously.

## 16. OpenAPI: Documenting Conditional GET and 304

OpenAPI 3.0.3 documentation example for a public article resource:

```yaml
openapi: 3.0.3
info:
  title: Public Articles API
  version: 1.0.0
paths:
  /api/articles/{id}:
    get:
      summary: Get article with cache revalidation support
      description: >
        Clients may send If-None-Match or If-Modified-Since
        when holding a stored representation. When the validator matches,
        the server returns 304 with no body.
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: integer
            format: int64
        - name: If-None-Match
          in: header
          required: false
          description: One or more stored entity tags
          schema:
            type: string
        - name: If-Modified-Since
          in: header
          required: false
          description: Last modification date of stored representation
          schema:
            type: string
      responses:
        '200':
          description: Returns current representation
          headers:
            ETag:
              schema: {type: string}
            Last-Modified:
              schema: {type: string}
            Cache-Control:
              schema: {type: string}
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: integer
                  title:
                    type: string
                  version:
                    type: integer
        '304':
          description: >
            Representation unchanged per validator;
            cache may reuse stored copy; response has no body.
          headers:
            ETag:
              schema: {type: string}
            Cache-Control:
              schema: {type: string}
            Last-Modified:
              schema: {type: string}
        '404':
          description: Resource not found
```

**Notes:**

- `304` **declares no `content`**: there is no JSON body for the client to parse.
- `200` and `304` emit validator headers consistent with the selected representation.
- Some OpenAPI-generated SDKs do not manage HTTP caching or combine old bodies with 304 automatically. Clients need a proper HTTP cache or explicit logic retaining body and validators.
- If the API has private representations, add security schemes and document cache policies; never use a public `Cache-Control: public` template for personal data.

## 17. Common Anti-Patterns

### 17.1. Returning 304 Immediately Whenever If-None-Match Is Present

**Wrong:** the server sees an `If-None-Match` header and returns 304 without comparing its value against the current representation.

**Right:** return 304 for GET/HEAD only when the precondition matches after evaluating auth, permissions, and representation selection.

### 17.2. Returning a JSON Body in 304

```http
HTTP/1.1 304 Not Modified
Content-Type: application/json

{"message":"Nothing changed"}
```

Violates HTTP semantics. `304` carries no body; clients use the stored old body. If a business message is needed, pick another appropriate response.

### 17.3. Equating no-cache with no-store

`no-cache` allows storage yet requires revalidation; `no-store` forbids storage within applicable scope. Confusing the two degrades performance or leaks data.

### 17.4. Prioritizing Date Over ETag

When both `If-None-Match` and `If-Modified-Since` are present, the server must prioritize ETag. Returning 304 by timestamp when ETag differs is a serious bug causing clients to keep stale bodies.

### 17.5. ETag Remains Unchanged When Representation Changes

Server uses only `id` for ETag or forgets to increment revision when derived data changes. Clients keep stale caches even after the article updates.

### 17.6. ETag Changes Randomly on Every Request

Every GET generates a fresh UUID. Impact: clients almost never receive 304 even when bodies never change. ETag must be stable per representation.

### 17.7. Ignoring Variants When Caching

API returns Vietnamese and English without `Vary`, or emits the same strong ETag for different bytes. CDNs/browsers serve the wrong copy or evaluate 304 wrongly.

### 17.8. Failing to Check Authorization Before 304

Server checks ETag before checking permissions, leaking resource existence or state; clients whose access was revoked may still be encouraged to reuse stored copies. Authorization always applies to the current request.

### 17.9. Client Has ETag But Lost the Body

Application persists ETags in separate storage while discarding old JSON, yet keeps sending `If-None-Match`. 304 does not supply content to render. Re-fetch unconditionally when no matching representation remains.

### 17.10. Omitting Cache Metadata in 304

Origin returns `304` without preserving required `ETag`, `Cache-Control`, or `Vary` per the equivalent response, causing caches to mis-update or revalidate continuously. Frameworks/proxies must be tested end-to-end.

### 17.11. Thinking 304 Solves All Latency Problems

When the server still executes heavy queries or hashes large payloads, 304 saves mostly bandwidth. To cut origin load, optimize validators, freshness, and CDN usage appropriately.

### 17.12. Reporting Cache Hit Rate Without Naming the Tier

Origin sees 304, browser sees 200, CDN reports a cache hit. If dashboards fail to distinguish tiers, teams can make bad TTL/cost decisions.

## 18. Observing and Optimizing Cache Efficiency

Useful metrics:

| Metric | Question |
|---|---|
| Browser memory/disk cache hit rate | How many reads are served without network traffic? |
| CDN hit/miss/revalidation rate | How many requests are served before reaching origin? |
| `304` rate at origin | How many conditional requests avoided sending a new body? |
| Total response bytes transferred | Did 304 actually reduce bandwidth? |
| GET p50/p95/p99 with and without validators | Does revalidation reduce end-to-end latency? |
| Validator generation latency | Is querying/serializing to compare expensive? |
| Database queries/CPU per endpoint | Did caching avoid origin work or only trim body bytes? |
| Stale content rate or invalidation incidents | Does the TTL suit business needs? |
| `304` rate right after data updates | Any signs validators fail to bump when bodies change? |
| `401/403` distribution before conditional handling | Is authz enforced consistently? |

Measure using representative workloads, separating client/browser, CDN, and origin. Never log raw tokens, cookies, tenant data, or sensitive payloads just to calculate hit rates.

### 18.1. Freshness and Performance Trade-offs

Optimal policies are not always "longest TTL" or "revalidate every request".

- Long TTL: fewer origin requests and lower latency, yet content can stay stale longer.
- `no-cache` with ETag: content is validated before reuse, saving body transfer when unchanged, yet incurs round-trips.
- Short `max-age` + ETag: middle ground between the two.
- Proactive cache invalidation: updates quickly on data changes, yet requires reliable invalidation distribution.
- Content-hashed URLs: ideal for versioned assets; poorly suited for URIs representing live mutable state.

Choose based on **business requirements** for freshness, stale-data risk, bandwidth, cost, and operability.

## 19. Practical Exercises and Self-Checks

### Exercise A — Cache Lifecycle Analysis

Given a response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
ETag: W/"catalog-v4"
Last-Modified: Tue, 17 Nov 2026 08:00:00 GMT
Content-Type: application/json

{"products":[{"id":1,"name":"Bàn phím"}]}
```

Answer:

1. While fresh, must the browser send `If-None-Match`?
2. Once stale, if unchanged, what does the server return? Where does the client get the JSON?
3. If the server updates catalog to v5, what must the conditional GET result be?
4. If the client retains only the ETag without the JSON, what should it do?
5. If the client sends `Cache-Control: no-cache` in the request while the response is fresh, what can change?

### Exercise B — Conflicting If-None-Match and If-Modified-Since

Server currently has `ETag: "article-v9"`, `Last-Modified: Wed, 18 Nov 2026 09:00:00 GMT`.

Request:

```http
GET /api/articles/42 HTTP/1.1
If-None-Match: "article-v8"
If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT
```

Explain why the 10:00 timestamp must not be used to return 304. Then replace the request ETag with `"article-v9"`, keep the timestamp header, and predict the status.

### Exercise C — Differentiating Cache Policies

An API has three endpoints:

1. `GET /api/news` public, data changes every few minutes.
2. `GET /api/me` depends on logged-in account.
3. `GET /api/payment-methods` holds highly sensitive data.

Select appropriate Cache-Control and validators for each endpoint. Analyze shared caches, cache keys, and how permissions may change between revalidations.

### Exercise D — Spring Testing

Design `GET /api/products/{id}`:

- Initial response includes data-derived ETag and Last-Modified.
- GET with current ETag returns bodyless 304.
- GET with old ETag returns 200 and current body.
- When both conditional headers appear, ETag takes precedence.
- GET by an unauthorized caller must never return 304.
- Variants by `Accept-Language` use `Vary` and variant-accurate validators.

Write the controller and at least six MockMvc tests; describe how to test sub-second updates, multi-instance consistency, and data changing after metadata lookup.

### Exercise E — Explaining CDN and Browser Logs

Inspecting a dashboard:

```text
Browser: 200, 25 KB
CDN → origin: 304, 0 KB body
Origin logs: conditional GET OK
```

Why do these three lines not contradict each other? Where did the 25 KB body come from? Which metrics show whether real cost/latency dropped? If the CDN mis-cached tenant data because its config stripped Authorization/cookies, how do you fix it?

## 20. Conditional Caching Design Checklist

- [ ] Defined which resources are cached and which private/shared caches may store them.
- [ ] `Cache-Control` accurately separates freshness, `no-cache`, and `no-store`.
- [ ] `200` responses carry validators matching the current representation and version.
- [ ] ETags are consistent across requests/nodes for the same representation; update when representation changes.
- [ ] If Last-Modified is used, timestamps are reliable and resolution limits are understood.
- [ ] Conditional GET with matching `If-None-Match` returns `304` **with no body**.
- [ ] Conditional GET with stale tag returns `200` + new body.
- [ ] `If-None-Match` takes precedence over `If-Modified-Since` when both are present.
- [ ] ETag lists, weak comparison, and wildcards handled per HTTP rules.
- [ ] `304` carries appropriate cache metadata like ETag/Cache-Control/Vary where applicable.
- [ ] Never returns 304 for failed PUT/PATCH preconditions; uses `412` appropriately.
- [ ] AuthN/AuthZ and resource existence checked before allowing 304.
- [ ] User/tenant data never placed into shared caches against policy.
- [ ] `Vary` and cache keys reflect Accept/Language/Encoding/query variants.
- [ ] Clients/caches never rely on 304 without a matching stored body.
- [ ] Multi-tier browser/CDN/origin tests verify consistent status, headers, and bodies.
- [ ] Metrics track cache hit/revalidation, bandwidth, p95, and alerts for stale/cross-permission data.
- [ ] OpenAPI documents conditional headers and 304 having no response content.

## 21. Key Takeaways

- **Freshness** permits reusing cached copies without calling the origin; **revalidation** checks whether a stored copy still matches the current representation.
- **`If-None-Match`** sends ETags, uses weak comparison for GET/HEAD, and takes precedence over `If-Modified-Since` when both appear.
- **`If-Modified-Since`** uses last modification timestamps—simple yet unreliable for fast-changing data or clock-skewed systems.
- **`304 Not Modified`** carries no body; caches update metadata and **reuse the stored body**. When data changes, the server returns `200` and the new representation.
- **Cache-Control, Vary, ETag, and security** must be designed together. Validators never replace authentication, authorization, or private/shared caching policies.

A REST API implementing these three mechanisms well **cuts redundant transfers** while preserving **data accuracy, security, and operability**. The value of revalidation must be proven through protocol tests and tier-specific metrics, rather than seeing a 304 response and assuming optimization is complete.

# ETag, Last-Modified, and the Idea of Revalidating Cached Data

In HTTP request-response communication, a client often requests the same URL multiple times. If the previous response is stored in a **cache**, the client can use the stored copy to reduce data transfer and wait time. However, after some time, the client needs to know whether that copy still matches the current state on the server.

**ETag** and **Last-Modified** are two pieces of metadata that enable **cache revalidation**: the client sends a conditional request, and the server replies that the resource **has not changed** or sends a new representation if it has changed.

> **Module Scope:** This lesson belongs to `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, a module exploring the HTTP request-response journey through URL, method, status code, headers, body, protocol versions, and connections. It focuses on the meaning of conditional headers in the exchange between client, cache, and server.

## 1. Why Does Caching Still Require Revalidation?

Suppose a browser has loaded product information from `GET /products/42`. The response has status `200 OK`, a JSON body, and headers allowing caching. Afterward, an administrator may update the product price on the server. When reopening the page, the browser faces three situations:

1. **The cached copy is still fresh:** According to HTTP caching rules, the cache is allowed to reuse the stored response without contacting the server.
2. **The cached copy is stale or requires revalidation:** The client/cache needs to contact the server before using the stored copy.
3. **No usable cached copy exists:** The client must fetch the full response from the server.

In the second situation, downloading the entire body again is wasteful when the data has not changed. A **conditional request** solves this problem: the client carries information about the stored version; the server compares it and can return `304 Not Modified` instead of resending the entire representation.

Two questions must be distinguished:

- **Can I use the cached copy immediately?** — decided by freshness rules and cache policy, such as `Cache-Control: max-age=60`.
- **If I need to ask the server, is my copy still the current version?** — checked via validators such as `ETag` and `Last-Modified`.

Having a validator **does not mean** the response is allowed to be stored indefinitely. Conversely, a response that is still fresh can be reused **without** sending a validator on every request.

## 2. Two Validators: ETag and Last-Modified

### 2.1. ETag: Representation Version Label

The server can attach an **entity tag** to a resource representation:

~~~http
HTTP/1.1 200 OK
ETag: "product-42-v7"
Content-Type: application/json

{"id":42,"name":"Thermos bottle","price":250000}
~~~

`ETag` is an **opaque value**: the client stores and sends back the exact value without inferring that it is a hash, version number, or update timestamp. The server can generate the tag from a revision number, content hash, or custom mechanism, as long as it uses the exact comparison semantics required by HTTP.

HTTP distinguishes two types:

| Type | Example | Practical Meaning |
|---|---|---|
| **Strong ETag** | `"product-42-v7"` | Used when the server asserts that two corresponding representations are equivalent at the level required for strong comparison, such as when handling byte ranges. |
| **Weak ETag** | `W/"product-42-v7"` | Indicates that two representations are semantically equivalent even though bytes may differ; suitable for many cache validation scenarios. |

The `W/` prefix is part of the weak ETag syntax; do not add or remove it yourself. The quotation marks are also part of the ETag syntax.

For example, a server might consider two HTML pages with the same user-visible content but different whitespace to be **weakly equivalent**. A strong ETag is typically changed when the representation changes at a byte level that matters for transmission.

**Key takeaway:** In `If-None-Match` for `GET`/`HEAD`, HTTP uses **weak comparison**. Therefore, a weak ETag is still useful to confirm that a cached copy does not need to be replaced. In contrast, `If-Match` uses strong comparison, typically to protect data update operations; do not confuse these two purposes.

### 2.2. Last-Modified: Timestamp of Most Recent Change

The server can also send the timestamp when the resource was last modified:

~~~http
HTTP/1.1 200 OK
Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT
Content-Type: application/json

{"id":42,"name":"Thermos bottle","price":250000}
~~~

`Last-Modified` uses the **HTTP-date** format (GMT timezone), not a Unix timestamp or an arbitrary time string. The client does not need to infer the time from its own clock; it just needs to send the value back in the `If-Modified-Since` condition.

Notable limitations:

- HTTP-date typically has **one-second precision**; two updates within the same second may not be distinguished.
- Recorded timestamps may drift due to system clocks or data sources.
- A timestamp is a signal about change, not a proof that the byte content is identical.

Therefore, when the server supports both, **ETag is usually a more accurate validator** for identifying a representation version. `Last-Modified` remains useful because it is simple, widespread, and can serve as a fallback.

## 3. From Validator to Conditional Request

The client receives and stores the validator in the `200 OK` response, then sends it back in the **next request**:

| Header in Stored Response | Conditional Header Sent by Client | Question Sent to Server |
|---|---|---|
| `ETag: "product-42-v7"` | `If-None-Match: "product-42-v7"` | "Does the current representation still match the tag I hold?" |
| `Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT` | `If-Modified-Since: Sat, 28 Nov 2026 12:00:00 GMT` | "Has the representation been modified after this time?" |

For a normal `GET` or `HEAD` request:

- The condition indicates **unchanged** → the server can return `304 Not Modified`, **without sending the resource body**.
- The condition indicates **changed** → the server returns a normal response, typically `200 OK` with the new body and validator.
- If another condition or normal processing leads to an error status, that status's semantics must be evaluated; do not assume every conditional request yields only `200` or `304`.

**Precedence order:** If a request contains both `If-None-Match` and `If-Modified-Since`, the server honors `If-None-Match` and ignores `If-Modified-Since` when evaluating this condition. A client may send both for compatibility, but must not view them as two independent "votes".

Note that `If-None-Match` can also be used with other methods; when this condition fails for a method other than `GET`/`HEAD`, the standard status is `412 Precondition Failed`, **not `304`**. This lesson focuses on the caching flow of `GET`.

## 4. Full Journey Example: 200 → 304 → 200

The following example assumes a browser accessing a product API, with a private cache, and a server supporting both validators. Timestamps are only used to illustrate before/after relationships.

### Step A — Initial Load, Store Representation

The client sends:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
~~~

The server responds:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: private, max-age=60
ETag: "product-42-v7"
Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT
Vary: Accept-Language
Content-Type: application/json

{"id":42,"name":"Thermos bottle","price":250000}
~~~

In this example:

- `200 OK` contains the **current body** of the product.
- `private` allows storage in a private cache such as a browser, and prevents a shared cache from using this response in the normal way.
- `max-age=60` indicates a maximum freshness lifetime of 60 seconds, evaluated by HTTP's response age calculation mechanism (not merely based on a clock starting at receipt time).
- `ETag` and `Last-Modified` are metadata for **revalidation later**.
- `Vary: Accept-Language` informs the cache that selecting a representation also depends on the `Accept-Language` value; a different language copy must not be used by mistake.

While the cached copy remains fresh, a request for the same variant can be served from the cache without generating a network request.

### Step B — Cache Needs Revalidation, Resource Unchanged

Suppose the cache is no longer fresh. The client retains the old body and sends a conditional request:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "product-42-v7"
If-Modified-Since: Sat, 28 Nov 2026 12:00:00 GMT
~~~

The server sees that the current representation still matches the ETag and responds:

~~~http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:02:00 GMT
Cache-Control: private, max-age=60
ETag: "product-42-v7"
Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT
Vary: Accept-Language

~~~

`304` **contains no response body**. The client/cache can update the metadata of the stored copy according to caching rules, then reuse the JSON body from the previous `200` response. Sending a validator and receiving `304` still incurs **one network round-trip**, but avoids retransmitting the entire representation.

Do not interpret `304` as "the server could not find the resource" or "the current body is empty". It only has meaning in the context of a conditional request, when the requester already holds a representation to reuse.

### Step C — Data Changed, Must Receive New Copy

An administrator changes the price to 270000 and the server issues a new ETag. On the next check:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "product-42-v7"
~~~

Response:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:04:00 GMT
Cache-Control: private, max-age=60
ETag: "product-42-v8"
Last-Modified: Sun, 29 Nov 2026 10:03:00 GMT
Vary: Accept-Language
Content-Type: application/json

{"id":42,"name":"Thermos bottle","price":270000}
~~~

Because the old ETag **no longer matches**, the server sends back the new body and metadata; the cache replaces the corresponding stored entry. The UI receives the new price from this `200` response.

### Flow Diagram

~~~mermaid
sequenceDiagram
    participant C as Client and cache
    participant S as Origin server
    C->>S: GET /products/42
    S-->>C: 200 OK + body + ETag "v7"
    Note over C: Store response; use while fresh
    C->>S: GET + If-None-Match "v7"
    S-->>C: 304 Not Modified (no body)
    Note over C: Update metadata; use stored body
    Note over S: Product content changes
    C->>S: GET + If-None-Match "v7"
    S-->>C: 200 OK + new body + ETag "v8"
    Note over C: Replace representation in cache
~~~

## 5. How Does the Cache Decide When to Revalidate?

An ETag does not automatically decide whether a cache is fresh or stale. The client/cache must inspect the storage rules and lifetime of the response. A simplified flow:

~~~text
Is there a stored response for the URL and matching variant needed?
├─ No → Normal GET; consider storing the received response.
└─ Yes
   ├─ Still fresh and rules allow reuse?
   │  └─ Yes → Use stored copy; no request to server needed.
   └─ Need to revalidate?
      ├─ Has ETag → GET with If-None-Match.
      ├─ No ETag, has Last-Modified → GET with If-Modified-Since.
      └─ No suitable validator → Normal GET.
         After request:
         ├─ 304 → Update metadata; use matching stored body.
         ├─ 200 → Use and possibly store new body/metadata.
         └─ Other status or network error → Handle per status
            and cache rules; do not assume stale copy is allowed.
~~~

This diagram reflects the common path of a successful `GET`. Real-world HTTP also involves rules for `Age`, shared caches, heuristic freshness, authorization, certain directives for serving stale data, and multi-representation conditions.

### Easily Confused Headers

| Header or Directive | Effect | Must Send Validation Request Every Time? |
|---|---|---|
| `Cache-Control: max-age=60` | Sets a 60-second freshness lifetime according to response age calculation rules. | No, while the cache is still fresh and allowed to be reused. |
| `Cache-Control: no-cache` | Allows storage, but **must revalidate successfully** before reuse. | Yes, if reusing the stored copy. |
| `Cache-Control: no-store` | Instructs caches not to store the request/response as specified. | No eligible copy exists to revalidate via a compliant cache. |
| `Cache-Control: must-revalidate` | Once the response is stale, the cache must not reuse it without successful validation (except as permitted by related standard rules). | When stale and intending to use that response. |
| `ETag` | Tag-based validator for a representation. | This header alone does not specify revalidation frequency. |
| `Last-Modified` | Modification-time-based validator. | This header alone does not specify revalidation frequency. |

The most common mistake is confusing **`no-cache` with `no-store`**: `no-cache` does not mean "forbid storing", it means "do not reuse without revalidating"; `no-store` is the directive against storage.

## 6. Cases Requiring Careful Handling

### 6.1. One Resource with Multiple Representations

The same URL can return Vietnamese/English, JSON/HTML, or different compressed forms depending on request headers. Therefore, the cache key, `Vary`, and how the server generates ETags must be consistent with the **selected representation**.

For example:

~~~http
GET /articles/5 HTTP/1.1
Host: api.example.test
Accept-Language: vi
~~~

If the response includes `Vary: Accept-Language`, the cache must not arbitrarily serve the Vietnamese body for an English request just because the URL is identical. ETags must also be issued so that two representations with different content are not mistakenly validated as identical. For representations with different content encodings, strong ETags must properly reflect strong equivalence requirements; a single strong tag cannot be assigned to two byte-different representations and treated as one.

### 6.2. Consecutive Updates Within the Same Second

Suppose data is modified twice at 10:03:00 and `Last-Modified` only records that timestamp with one-second resolution. A client sending `If-Modified-Since: Sun, 29 Nov 2026 10:03:00 GMT` may fail to detect the difference as intended. An ETag based on content revision, such as `"v8"` then `"v9"`, can distinguish them clearly.

Do not generate `Last-Modified` solely from the current system time of every request: such a timestamp can make clients think the data is always changing even when the body stays the same.

### 6.3. Without an Old Body, 304 Cannot Reconstruct the Response

`304` does not carry a full representation. If a client has lost its previously stored body and kept only the ETag, it **cannot** extract application data from the body of a `304`. A normal `GET` must be performed to fetch a full representation. The client/cache also needs to update metadata from the `304` onto the corresponding stored response accurately.

### 6.4. Distinguishing Cache Revalidation from Write Protection

`If-None-Match` with `GET` asks "do I need to re-download the representation?". Another problem is **lost update**: two users editing a resource concurrently.

With `PUT`/`PATCH`, a client can send `If-Match: "v8"` to request an update only if the current ETag still matches under **strong comparison**. If it does not match, the server typically returns `412 Precondition Failed`. This is an optimistic concurrency control mechanism, not the caching `304` flow.

### 6.5. Network Errors Do Not Automatically Make Stale Copies Valid

If connecting to the server fails during revalidation, do not assume the stale cache is always safe to return. Serving a stale response depends on cache policy and permitting directives (such as the conditions of `stale-if-error` if present). For sensitive or rapidly changing data, the server must choose appropriate cache directives.

## 7. How to Read and Inspect an HTTP Exchange

When inspecting the **Network** tab in Developer Tools or request/response logs, you can follow this order:

1. **First request:** Record the URL, method, representation-selecting headers (such as `Accept-Language`), status, `Cache-Control`, `ETag`, `Last-Modified`, and `Vary`.
2. **Subsequent request:** Check whether the stored response is still fresh; if a network request occurs, look for `If-None-Match` or `If-Modified-Since`.
3. **Subsequent response:** Distinguish `304` (no body, requires matching stored copy) from `200` (may include new body and validator). Verify whether the status actually came from the network or is just a cached response served locally in the inspection tool.
4. **When results are unexpected:** Check `Vary`, ETag version, freshness policy, `Last-Modified` timestamp, and whether middleware/proxies altered representations or headers.

You can simulate this yourself with an HTTP request tool. After receiving a real ETag value from a response, send a second request with:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v7"
~~~

If the resource has not changed and the condition applies, expect `304`. Modify the resource on the server and resend with the **old** ETag; expect a response carrying the new representation (usually `200`). `api.example.test` and the data in examples are illustrative addresses only.

## 8. Self-Check on Semantics Understanding

**Scenario A.** A response has `Cache-Control: max-age=120` and `ETag: "a1"`. After 20 seconds, the cache still determines the response is fresh and no other directive forces revalidation. Is it necessary to send `If-None-Match`?

**Answer:** No. The cache can use the stored body. The ETag is ready for use when revalidation is needed later.

**Scenario B.** The cache is stale and sends `If-None-Match: "a1"`; the server currently still uses ETag `"a1"` for the same representation. What should the server return when handling `GET` successfully?

**Answer:** `304 Not Modified`, without sending a new body. The cache updates the appropriate metadata and reuses the stored representation.

**Scenario C.** A client sends both `If-None-Match: "a1"` and `If-Modified-Since: Sat, 28 Nov 2026 12:00:00 GMT`. The server currently has ETag `"a2"`, while `Last-Modified` is still the old date. Which condition should the server rely on?

**Answer:** `If-None-Match` takes precedence; the tag does not match, so the `GET` request is processed normally and can return `200`. Do not use the old timestamp to "override" the ETag comparison result.

**Scenario D.** A response has `Cache-Control: no-store` and `ETag: "a1"`. Can the ETag be treated as permission to store the response in the cache for later use?

**Answer:** No. A validator does not override the `no-store` policy.

## 9. Key Takeaways

- **Cache freshness** answers "can I use the stored copy immediately?"; **revalidation** answers "does my stored copy still match the server?".
- **ETag** labels a representation; **Last-Modified** marks the modification time. ETag usually distinguishes versions better when updates happen closely together.
- `If-None-Match` and `If-Modified-Since` turn `GET` into a conditional request; if both are sent, `If-None-Match` takes precedence.
- `304 Not Modified` saves body transfer because the receiver **already has a copy to reuse**; when data changes, the server typically returns `200` with a new body and validator.
- Decisions to store, reuse, and revalidate must also consider `Cache-Control`, `Vary`, and response status. Validator headers **do not replace** HTTP caching rules.

**Standard references for further reading:** RFC 9110 — *HTTP Semantics* (conditional requests, validators, `304`); RFC 9111 — *HTTP Caching* (freshness, cache revalidation, and updating stored responses).

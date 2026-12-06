# Idempotent methods: effects of repeating a request

In HTTP, **idempotency** is a property of **a method's semantics**: *multiple identical requests using that method have the same intended effect on the server as a single request*. Thus, if a client sends `PUT /profiles/u42` to set a profile to a specific state, resending the same PUT does not request an additional "cumulative" state change. Similarly, sending `DELETE /documents/42` repeatedly still expresses one intent: remove the association between the target URI and the resource's current functionality.

The single most important point: **idempotent does not mean responses are always identical, requests never alter data, or the server has zero side effects**. PUT and DELETE both alter state and are idempotent methods. The first PUT may return `201 Created`, and the next `204 No Content`; the first DELETE returns `204`, and the next may return `404 Not Found`. Those differing responses **do not break idempotency**.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, aiming to understand the HTTP request-response journey across URL, method, status codes, headers, body, protocol versions, and connections; and to practice analyzing caching, redirects, content negotiation, and transport errors for semantically sound client–server communication. We will move from definitions and method comparison tables to timeout retries, conditional requests with ETags, and anti-duplication API design.

After this lesson, you will be able to:

- Explain accurately **intended effect**, the condition of **multiple identical requests**, and why responses may differ.
- Distinguish **safe**, **idempotent**, and **cacheable**, and identify which methods HTTP deems idempotent by default.
- Analyze PUT, DELETE, GET, HEAD, OPTIONS, TRACE, along with POST/PATCH scenarios with or without deduplication.
- Understand why **timeouts, 502, or 504 do not prove the server did not commit**, and how to perform bounded retries.
- Use `ETag`, `If-Match`, `If-None-Match: *`, contract-based idempotency keys, and reconciliation mechanisms to prevent duplicates and lost updates.
- Read statuses, headers, bodies, redirects, caches, and connection errors through cURL and Java HttpClient examples.

## 1. Standard definition: intended effect, not identical response sequences

Under [RFC 9110, Section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2), a request method is **idempotent** if **the intended effect on the server of multiple identical requests with that method is the same as the effect for a single such request**.

Read three points carefully:

1. **"Identical requests"**: we compare attempts sharing the same method, target URI, content, and relevant conditional headers. If the request body, URI, or precondition changes, they are no longer identical requests.
2. **"Intended effect"**: evaluates what the client asks the server to do under method semantics, **not every unintended physical effect**, such as logging, metrics, or audits.
3. **"Once or multiple times"**: sending extra copies of the same request in principle does not accumulate additional actions the client intended to request, even though response outputs may differ and real-world state can be interleaved by other requests.

### 1.1. Intuitive model

If an ideal operation on state `S` is `f`, idempotency is commonly illustrated as:

\[
f(f(S)) = f(S)
\]

Example of a "set status to `ACTIVE`" operation:

```text
Initial state: PENDING
Call 1: set status = ACTIVE  → ACTIVE
Call 2: set status = ACTIVE  → ACTIVE
Call 3: set status = ACTIVE  → ACTIVE
```

Conversely, an "increment quantity by 1" operation:

```text
Initial state: quantity = 5
Call 1: quantity = quantity + 1  → 6
Call 2: quantity = quantity + 1  → 7
Call 3: quantity = quantity + 1  → 8
```

**"Set to a value"** typically fits idempotent thinking; **"add an increment"** typically does not. Still, the formula above is an **intuitive model for the intended effect**, not a rule claiming a real HTTP system has only one state variable or is immune to concurrency, clocks, versioning, or policy.

### 1.2. Idempotent does not require identical status or body

```text
PUT /documents/guide-v2 with the same representation

First call:      201 Created        → resource created
Subsequent call: 204 No Content     → resource reset to same state
```

```text
DELETE /documents/guide-v2

First call:      204 No Content     → resource disassociated from current functionality
Second call:     404 Not Found      → resource currently not found at URI
```

These sequences are **examples of valid possible behavior**, not mandatory status patterns. An API may return `200` on updating PUT or `204` on repeated DELETE depending on its contract. Non-accumulation of the requested effect across attempts is what lies at the core.

### 1.3. Side effects beyond the intended effect

A server can write access logs, metrics, access history, audits, or permission checks on every PUT/DELETE it receives. RFC 9110 does not require those secondary activities to vanish when a request repeats. However, if an endpoint defines "every PUT call adds a new charge," that is no longer a state-replacement operation matching PUT semantics.

**Designs must not rely on the word "idempotent" to guarantee zero duplicate notifications, zero double charges, or exactly-once execution across all downstream systems.** Business guarantees require dedicated mechanisms when downstream side effects exist.

## 2. Which HTTP methods are considered idempotent by default?

RFC 9110 specifies that **all safe methods are idempotent**, and **PUT and DELETE are also idempotent**. There is no default method-level idempotency guarantee for POST, PATCH, or CONNECT.

| Method | Safe? | Idempotent in HTTP? | Intended effect |
|---|---|---|---|
| **GET** | Yes | **Yes** | Retrieve representation |
| **HEAD** | Yes | **Yes** | Retrieve metadata matching GET, no content |
| **OPTIONS** | Yes | **Yes** | Query communication options |
| **TRACE** | Yes | **Yes** | Request echoing back the received HTTP message |
| **PUT** | No | **Yes** | Create or replace state at target URI |
| **DELETE** | No | **Yes** | Remove association of target URI with current functionality |
| **POST** | No | **Not by default** | Target resource processes content per its own semantics |
| **PATCH** | No | **Not by default** | Apply set of changes per patch document |
| **CONNECT** | No | **Not by default** | Ask proxy to establish a tunnel |

**A method not being idempotent by default does not mean every endpoint using it causes duplicate effects.** A POST API designed with a deduplication key can achieve idempotent behavior for a given operation, and a JSON Patch using only `replace` with a fixed value may not accumulate changes. Yet clients **cannot infer** that guarantee for arbitrary POST/PATCH endpoints from the method name alone.

### 2.1. Comparing three easily confused properties

| Property | Question | Example |
|---|---|---|
| **Safe** | Is the client requesting a business state change? | GET and HEAD are safe; PUT and DELETE are unsafe |
| **Idempotent** | Does repeating the same request have the same requested effect as once? | PUT/DELETE are idempotent even though they alter state |
| **Cacheable** | May the response be stored and reused per HTTP caching rules? | GET/HEAD may be cached; PUT/DELETE responses are not cacheable |

**Safe does not mean cacheable**: OPTIONS and TRACE are safe/idempotent yet their responses are not cacheable. **Idempotent does not mean safe**: PUT and DELETE can mutate state. **Unsafe does not mean uncacheable**: POST has constrained caching cases under RFC 9110; PATCH has its own rules in RFC 5789.

## 3. GET, HEAD, OPTIONS, and TRACE: idempotency derived from safety

### 3.1. GET reads a representation

```http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

```

GET requests no business state change. Sending GET repeatedly can cause the server to write multiple logs or return updated data if someone else just edited the product; **it remains idempotent** under method semantics.

Example:

```text
GET /products/42 call 1 → 200 OK, price=120000
An admin changes the product price to 130000 via a write method
GET /products/42 call 2 → 200 OK, price=130000
```

**Different output caused by external changes does not make GET non-idempotent.** GET still only requested a read both times.

### 3.2. HEAD receives no content

```http
HEAD /documents/manual.pdf HTTP/1.1
Host: files.example.com

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 5242880
ETag: "manual-v3"

```

HEAD shares GET's semantics yet **carries no response content**. `Content-Length` can describe the content length of the corresponding GET; the client receives no 5 MiB body from HEAD. Resending HEAD to read metadata remains idempotent, even if the validator changes when the document is edited in between.

### 3.3. OPTIONS queries communication capabilities

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH

```

The request asks which methods the server supports for the resource. If the server reconfigures and `Allow` changes on the next call, OPTIONS remains idempotent: no business write was requested by the client.

### 3.4. TRACE echoes messages, never used to run tasks

TRACE is also safe/idempotent under HTTP Semantics, though many servers disable it due to header exposure risks. Clients must not send request content or intentionally include sensitive headers in TRACE. **Idempotency does not replace security or access control.**

Never use GET/HEAD/OPTIONS/TRACE to trigger order cancellation, payment recording, job creation, or email sending merely to gain auto-retries. That violates safe semantics; pick the right business method and implement dedicated deduplication if needed.

## 4. PUT: the classic example of a write operation that is idempotent

Under RFC 9110, `PUT` requests that the resource state at the **target URI** be created or replaced according to the submitted representation. It is a **write operation**, yet not "increment state" on every call.

Suppose the client wants to set profile `/profiles/u42`:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

If the server accepts this body as the full representation the client is permitted to replace, resending the **same URI + body** expresses the same intent: the profile is in the described state.

### 4.1. First call creates, subsequent call replaces

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: PUT /profiles/u42 + representation S
    Note over S: URI does not exist yet, server allows creation
    S-->>C: 201 Created
    C->>S: PUT /profiles/u42 + same representation S
    Note over S: URI already exists, replace state with S
    S-->>C: 204 No Content
```

`201` on the first call and `204` on the next does not contradict idempotency. The server can also return `200` with a response body for updating PUT. Clients must inspect the **status** and response contract rather than expecting the same JSON string every time.

### 4.2. PUT is not an "increment counter" command

Semantically **flawed** example:

```http
PUT /inventory/sku-42/increment HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"by":1}
```

If the server interprets each PUT as "add 1 to stock," sending the same request twice adds 2. That is cumulative command semantics incompatible with PUT's idempotency. Consider a POST endpoint processing an increment command with an idempotency key for important operations, or design full state updates with version preconditions to handle conflicts.

A more semantically accurate PUT:

```http
PUT /inventory/sku-42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"quantity":42}
```

Repeating "set quantity to 42" does not intentionally increase the count further. Still, **another client** updating the same resource between calls could cause a repeated PUT to overwrite the newer state; conditional requests below address that hazard.

### 4.3. Can PUT trigger side effects?

A server may write audits, emit internal events, or update a search index while processing PUT. Method-level idempotency **does not guarantee all downstream events fire only once**. If each event triggers billing or sends meaningful business notifications, the server needs transactions, outbox patterns, deduplication, or dedicated safeguards.

In distributed systems, never cite PUT's idempotency to promise "exactly once" across DB, message broker, and email service without real engineering guarantees.

## 5. DELETE: repeating a removal request does not mean "delete again"

DELETE asks to **remove the association between the target resource and its current functionality**. HTTP does not require physically purging data, erasing backups, or cascading to all child resources.

Example:

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com

```

A reasonable sequence of outcomes:

```text
Attempt 1: 204 No Content
    → Resource at URI is no longer served under its prior functionality

Attempt 2: 404 Not Found
    → No resource currently advertised at URI

Attempt 3: 404 Not Found
    → Does not request a new cumulative deletion
```

Another API might return `204` all three times, or `410 Gone` when the resource is known to be absent. **No idempotency rule requires the second status to match the first.**

### 5.1. URI reuse is a real risk during retries

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: DELETE /documents/team-guide
    S-->>A: 204 No Content
    B->>S: PUT /documents/team-guide (new resource)
    S-->>B: 201 Created
    A->>S: DELETE /documents/team-guide (stale retry, unconditional)
    Note over S: May delete B's new resource
    S-->>A: 204 No Content
```

Both identical DELETE requests carry the **same intent** to disassociate the target URI, yet B's request intervened and created a new state. **Idempotency is not a concurrency lock or protection against URI reuse.** For critical resources, use non-reusable identifiers, `If-Match`, or appropriate version/operation checks.

### 5.2. DELETE and asynchronous state

A DELETE may return `202 Accepted` when queued and not yet finished. If the client resends it, the system should define whether it returns the existing job, rejects it, or creates a new job. **An idempotent DELETE method does not automatically deduplicate queues/jobs.** The API needs an explicit state-management contract when asynchronous work and other side effects exist.

## 6. POST: processing semantics usually do not guarantee idempotency

`POST` asks the target resource to process request content according to its own semantics. Example order-creation request:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 44

{"customerId":17,"sku":"KB-01","quantity":1}
```

If two identical requests are sent, the server **may create two orders**:

```text
POST /orders call 1 → 201 Created; Location: /orders/123
POST /orders call 2 → 201 Created; Location: /orders/124
```

That is not an HTTP bug: POST **is not guaranteed idempotent by the standard**. Yet for payments, emails, ticket booking, or job creation, duplication can be severe. Client and server must agree on a deduplication mechanism to retry safely.

### 6.1. API-layer idempotency keys

Many APIs support a **business-intent identifier key** so the server distinguishes a retry of **the same operation** from a brand-new request:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-checkout-9a31
Content-Length: 44

{"customerId":17,"sku":"KB-01","quantity":1}
```

Common pattern:

```text
Receive POST + key + caller/tenant + content fingerprint
  ├─ Key unseen within applicable scope:
  │    reserve/record key atomically
  │    execute business logic, store status/result
  ├─ Key seen, same intent/content:
  │    return stored result or processing status per contract
  └─ Key seen with different content:
       reject to avoid conflating two distinct operations
```

**Never assume every server understands `Idempotency-Key`.** Header name, key format, TTL, user/tenant scoping, in-flight duplicate handling, error replay, and transactional safety must all be **defined and implemented by the API**. If the server ignores it, sending the header will not prevent creating two orders.

For the **same business intent**, the client reuses the same key across retries; for a brand-new order, generate a new key. The server must guard against races when two requests with the same key arrive near-simultaneously. Keys do not replace authentication, authorization, CSRF protection, or consistent transactions.

### 6.2. Search via POST may lack side effects, yet the method remains different

A `POST /search` API may only evaluate filters and return data without touching the database. Still, HTTP **does not declare POST idempotent** across all endpoints; if clients should auto-retry, the contract must explicitly confirm behavior and consequence handling.

## 7. PATCH: whether it is idempotent depends on format and operations

PATCH applies changes from a **patch document**. In HTTP, PATCH **is not considered idempotent by default** because a patch format can represent cumulative changes or depend on current state.

### 7.1. JSON Patch setting a fixed value

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"replace","path":"/displayName","value":"Linh"}]
```

If `displayName` exists, reapplying `replace` with the same value may not accumulate changes on that field. Yet the patch can still hit preconditions, validation, business logic, or concurrency conflicts on repeat. **Do not promote this behavior into a default guarantee of the PATCH method.**

### 7.2. JSON Patch appending to the end of an array

```http
PATCH /carts/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"add","path":"/items/-","value":"KB-01"}]
```

If the server receives this twice, `items` can contain `"KB-01"` twice. This is a **non-idempotent** example.

### 7.3. JSON Merge Patch and its limits

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"timezone":"Asia/Ho_Chi_Minh"}
```

Against a stable object state, repeating Merge Patch with the same values typically does not accumulate changes. However, Merge Patch has specific rules such as `null` deleting properties and arrays replacing whole arrays; the server may still experience concurrency or side effects. Idempotency of a workflow must be evaluated against the **entire contract and intended effect**, not merely the JSON shape.

**JSON Patch** (`application/json-patch+json`) and **JSON Merge Patch** (`application/merge-patch+json`) are two distinct formats. You cannot simply change `Content-Type` and expect the same body to work identically.

### 7.4. Atomicity differs from idempotency

Under RFC 5789, PATCH must be applied **atomically**: if the entire change set cannot be applied, the server must leave no partial changes behind. That differs from idempotency:

- **Atomicity:** a multi-step PATCH → all succeed or nothing is applied.
- **Idempotency:** multiple identical PATCHes → how does the intended effect compare to one PATCH?

A PATCH can be atomic yet still append the same element to an array twice across two requests.

## 8. Conditional requests: If-Match, ETag, and lost updates

Idempotency **does not by itself protect against interleaved edits by other clients**. To replace or delete the exact version a user reviewed, use **conditional requests** when supported by the API.

### 8.1. Conditional PUT with a strong ETag

Suppose GET returned:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"displayName":"Lan","timezone":"UTC"}
```

The client wants to replace the representation only if the resource is still at version v7:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "profile-v7"
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

If the current strong ETag matches and the server accepts, PUT updates successfully, e.g.:

```http
HTTP/1.1 204 No Content

```

**`If-Match` requires strong comparison**. Weak ETags like `W/"profile-v7"` are unsuitable for protecting updates via `If-Match`.

### 8.2. When retrying the same conditional PUT returns 412

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: PUT /profiles/u42 + If-Match "v7" + state S
    S->>D: Commit state S, ETag changes to v8
    D-->>S: Succeeded
    Note over S,C: Success response lost on network
    C->>S: Identical retry PUT + If-Match "v7" + state S
    S-->>C: 412 Precondition Failed (v7 no longer matches)
    Note over C: GET to check whether state S was already applied
```

**`412` does not prove the first PUT failed.** It normally indicates the precondition for the current attempt was not satisfied. After the first PUT succeeded, the ETag changed, causing the *identical* retry request to be rejected.

This scenario **does not contradict PUT's idempotency**: the request still expresses the intent to set state, while the precondition prevents executing when current state no longer matches. When uncertain, the client re-GETs, compares representations, and decides whether a new operation is needed.

*Standard note:* RFC 9110 also permits returning a success response if the server verifies the requested change was already completed earlier even though the precondition no longer holds. Thus, never rigidly rely on a single status code to classify every retry; the API contract should specify appropriate reconciliation.

### 8.3. Conditional DELETE also needs reconciliation

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com
If-Match: "document-v4"

```

If another client already edited the document to v5, DELETE avoids deleting the newer version and can return `412`. If the first request succeeded yet the response was lost, a retry may receive `404` or `412` depending on state and precondition handling. **Never drop `If-Match` just to retry**, as the URI might already hold new content.

### 8.4. If-None-Match: * to create without overwriting

When a client wants to use PUT **only to create if the URI has no current representation**:

```http
PUT /documents/http-guide HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-None-Match: *
Content-Length: 40

{"title":"HTTP guide","published":false}
```

If the URI does not exist and the API permits creation via PUT, the server can return `201 Created`. If it already exists, `412 Precondition Failed` is normal. This condition is not an idempotency key: it constrains **when the operation may apply**, rather than caching business outcomes across calls.

## 9. Why do retries become tricky when responses are lost?

HTTP communicates across connections and intermediaries. A client can send a request, the server commits, and **the response is lost**. When the client times out, it does not know how far the original request progressed.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant S as Server
    C->>P: POST /orders
    P->>S: Forward request to origin
    Note over S: Order created and committed successfully
    S--xP: Response lost or connection failed
    P--xC: Client only sees timeout/502/504 depending on case
    Note over C: Cannot conclude order was not created
```

Distinguish clearly:

- **Failure before the request is sent**: you can be confident the server did not receive the request if the client has reliable evidence of the failure point.
- **Failure while sending the body or waiting for a response**: the request may have reached the server partially or completely.
- **Failure after server commit but before client receives response**: the server changed state even though the client never saw a success status.
- **Gateway returns `502`/`504`**: this is a real HTTP response from the gateway, yet does not prove the origin rolled back or never processed it.

### 9.1. HTTP retry principles

Under RFC 9110, clients may adopt policies to **automatically retry** idempotent methods after certain communication failures because repeating identical requests is not intended to accumulate effects. However, for **non-idempotent methods**, clients should not auto-retry unless there is proof the operation is effectively idempotent under the contract or the first request was never applied.

This **does not mean every GET/PUT/DELETE failure should be retried**. Depending on status, task deadlines, data churn, permissions, and server load, retries may be unnecessary or harmful.

### 9.2. Initial decision table

| Scenario | Can retry verbatim? | Notes |
|---|---|---|
| GET/HEAD transient connection error | Usually yes, bounded attempts | Safe/idempotent, still consumes resources |
| Unconditional PUT timed out | Can consider, check concurrency | May overwrite concurrent updates from other clients |
| PUT with stale `If-Match` timed out | Do not drop condition; reconcile on `412` | First attempt may have committed |
| Unconditional DELETE timed out | Can consider, watch URI reuse | May delete a newly created resource if URI reused |
| DELETE with `If-Match` timed out | Keep condition and verify state | `404`/`412` on retry cannot conclusively judge first attempt |
| Payment/order-creation POST timed out | **Never retry blindly** | Use idempotency key / operation lookup |
| Array-append PATCH timed out | **Never retry blindly** | May append duplicates |
| `400`/`401`/`403`/`415` from invalid request | Usually do not retry verbatim | Fix syntax, permissions, or media type |
| `429`/`503` | Inspect `Retry-After` and policy | Waiting does not make retrying unsafe ops safe |
| `502`/`504` from gateway | Origin outcome may be unknown | Reconcile side-effecting operations |

### 9.3. Backoff, deadlines, and Retry-After

A sound retry policy typically includes:

1. **Max attempt limit** instead of infinite loops.
2. **Exponential backoff** plus small randomness (*jitter*) to reduce synchronized retry storms across clients.
3. **Overall deadline** matching user experience or job SLAs.
4. **Honoring `Retry-After`** in applicable responses like `429` or `503` when sent by the server.
5. **Error classification**: separating transport exceptions, HTTP statuses, and validation/business errors.
6. **Outcome observation** via request IDs, ETags, operation IDs, or idempotency keys when available.
7. **Retry safety preconditions**: never use backoff as a substitute for protecting non-idempotent operations.

**`Retry-After: 10` only suggests when to try again**; it does not guarantee retrying POST or PATCH won't duplicate business effects.

## 10. Retries via redirects: a new request need not have the exact same effect

An HTTP redirect generates **a new request** to the URI in `Location`, so check whether the method changes and whether the body is resent.

| Status | Meaning | Effect on method when following redirect |
|---|---|---|
| `301 Moved Permanently` | URI moved permanently | Has special historical compatibility rules for POST in some clients; verify behavior |
| `302 Found` | Temporary redirect | Has historical behavior switching POST to GET; do not rely on guesswork |
| `303 See Other` | Directs client to read outcome at another URI | Typically switches to GET to retrieve results |
| `307 Temporary Redirect` | Temporary redirect | **Does not change method** |
| `308 Permanent Redirect` | Permanent redirect | **Does not change method** |

### 10.1. POST/Redirect/GET (PRG)

```mermaid
sequenceDiagram
    participant C as Browser
    participant S as Server
    C->>S: POST /orders
    S-->>C: 303 See Other + Location: /orders/123
    C->>S: GET /orders/123
    S-->>C: 200 OK + representation
    Note over C: Refreshing confirmation page calls GET, not POST again
```

PRG separates order creation (POST, non-idempotent by default) from viewing the outcome (GET, safe/idempotent). It **does not automatically prevent double submits or retries from a lost response before `303`**; critical APIs still need deduplication strategies.

### 10.2. 307/308 preserve method, yet risks remain

If a server returns `307` or `308` on a client's PUT, the next request preserves PUT and the body. Yet **the target URI changed**, so it is no longer an identical request in target. For non-idempotent POST/PATCH, re-sending a body to a different URI also requires verifying the contract and body replayability.

Never auto-follow redirects to untrusted hosts carrying `Authorization` or sensitive bodies. Configure an appropriate redirect policy on your HTTP client; idempotency grants no license to bypass destination checks.

## 11. Caching: idempotency does not decide response reusability

A GET response can normally be cached per `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, and HTTP caching rules. However, **being an idempotent method does not mean responses are permitted to be cached**.

### 11.1. Conditional GET and 304 Not Modified

```http
GET /catalog/items HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

```

If the current copy still matches:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: public, max-age=60

```

`304` carries no response body; it supports reusing a representation from cache. GET remains idempotent even when returning `200` on the first call and `304` on the next. **Changing statuses do not change method properties.**

### 11.2. PUT and DELETE invalidate stale caches

Under RFC 9111, a cache observing a **non-error response** to an unsafe request such as PUT/DELETE must invalidate stored responses for the target URI per applicable rules. Hence PUT/DELETE can affect cached data used by subsequent GETs, even though **PUT/DELETE responses themselves are not cacheable**.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant S as Origin
    C->>K: GET /profiles/u42
    K->>S: GET /profiles/u42
    S-->>K: 200 + ETag "v7" + old body
    K-->>C: 200 + old body
    C->>K: PUT /profiles/u42 + new body
    K->>S: PUT /profiles/u42 + new body
    S-->>K: 204 No Content
    Note over K: Invalidate cached GET/HEAD at target URI
    K-->>C: 204 No Content
    C->>K: GET /profiles/u42
    K->>S: GET because old representation is no longer valid
    S-->>K: 200 + new body
```

In multi-tier caches, if a PUT takes another path bypassing the cache, a CDN may keep serving the stale GET. That is a system consistency/invalidation issue and **does not strip PUT of idempotency**.

### 11.3. Content negotiation and Vary

| Header | Role |
|---|---|
| Request `Accept` | Client chooses desired response type |
| Request `Accept-Language` | Client prefers language |
| Request `Accept-Encoding` | Client accepts content coding |
| Request `Content-Type` | Format of submitted body for methods with a body |
| Response `Content-Type` | Actual response body format |
| Response `ETag` | Representation validator |
| Response `Cache-Control` | Policy for storing/reusing response |
| Response `Vary` | Which request headers influence representation selection |

Two GET requests with different `Accept-Language` values can receive different content while still remaining idempotent. Nor should request `Content-Type: application/json` be confused with response `Accept: application/json`: they belong to opposite directions of communication.

**Private data warning:** safe/idempotent GET can still return sensitive data. Enforce authorization and `Cache-Control: private`/`no-store` where appropriate; idempotency does not substitute for cache security.

## 12. HTTP/1.1, HTTP/2, and HTTP/3: transport does not change idempotency semantics

HTTP versions change how messages travel over the wire without **changing method definitions**.

| Version | Transport format | Connection to retries |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; framed by `Content-Length` or `Transfer-Encoding: chunked` as appropriate | Mid-stream connection drops leave client unsure how far the server processed |
| **HTTP/2** | Pseudo-headers and DATA/HEADERS frames over multiplexed TCP streams | A failed/closed stream does not reveal whether the business transaction committed |
| **HTTP/3** | HTTP streams over QUIC | Stream/connection errors still require separating transport outcome from application processing |

Example pseudo-headers of a PUT in HTTP/2 or HTTP/3:

```text
:method = PUT
:scheme = https
:authority = api.example.com
:path = /profiles/u42
content-type = application/json
```

The body can arrive across many frames rather than one socket read. Idempotency belongs to **method/request semantics**, not TCP retransmissions, HTTP/2 streams, or QUIC packets.

**TCP retransmitting a packet is not the client issuing a second HTTP request.** That is a transport-layer recovery mechanism. Once an HTTP client decides to send **a second HTTP request**, method idempotency and application preconditions become directly relevant.

### 12.1. Content-Length is byte count, not retry count

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

`Content-Length` states the octet length of the request body in this ASCII example. It says nothing about how many times the server processed the request. For Vietnamese Unicode bodies, UTF-8 byte count can exceed character count; let the HTTP library compute framing.

Never hand-craft HTTP/1.1 messages with an inaccurate `Content-Length` or conflicting framing headers simultaneously; errors cause truncated/overflow reads and request-smuggling risks. Standard HTTP clients/frameworks should handle message framing.

### 12.2. Where do errors have an HTTP status?

- **DNS/TCP/QUIC/TLS failure before receiving a response:** the client has no valid HTTP status.
- **Gateway returns `502` or `504`:** an HTTP response from the gateway exists, yet origin processing state may remain unknown.
- **Origin returns `412`, `409`, or `200`:** an HTTP response exists; inspect status meaning and error body.
- **Client loses response after server commit:** verify via GET, ETag, operation ID, or idempotency key.

Never use a single network exception to conclude the server rolled back.

## 13. Business safety: idempotency is neither authentication nor exactly-once

Idempotency is an important design tool, yet must be paired with:

1. **Authentication:** identify the caller; an idempotent request from an unauthenticated user must still be rejected.
2. **Authorization:** verify the caller has permission to replace/delete that specific resource and tenant.
3. **CSRF:** for cookie-authenticated browser apps, unsafe operations like PUT/DELETE/POST need proper CSRF defenses. Idempotent PUT **does not stop CSRF**.
4. **CORS:** browser policy for cross-origin requests/responses, not proof of business authorization.
5. **TLS:** protects requests/responses in transit; idempotent methods do not encrypt bodies.
6. **Transactions and uniqueness:** enforce commit integrity, concurrency control, unique business identifiers, and downstream deduplication.
7. **Logging/audits:** distinguish repeated request arrivals from executed operations, preserving request IDs and safe audit trails.
8. **Idempotency-key scoping:** never let another caller reuse the same key to view sensitive results; bind keys to identity/tenant and relevant payload per contract.
9. **Timeouts and retry policies:** avoid infinite retries or resending requests past business expiration.

### 13.1. Commonly conflated guarantee levels

```text
Idempotent method:
  "Repeating the same request does not intentionally accumulate method effects."

API-level deduplication:
  "The same operation key is processed according to the service's deduplication rules."

Exactly-once end-to-end:
  "Business effects across components occur only once."
  → Requires multiple dedicated guarantees, never automatic from an HTTP method/key alone.
```

A server may handle PUT properly yet emit two events upon receiving two requests; if a consumer sends two emails without deduplication, the user still gets two emails. To prevent that, design event pipelines and consumers with idempotent processing, outbox patterns, and deduplication.

## 14. Hands-on with cURL: observing differing effects and responses

`example.com`/`api.example.com` hosts are illustrative only; **never run PUT/DELETE against production resources** to test this lesson. Use a test environment with clear permissions.

### 14.1. PUT with the same representation twice

```bash
# First PUT (may create or replace)
curl -i -X PUT 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  --data-binary '{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}'

# Resend exact same request (test on test resources only)
curl -i -X PUT 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  --data-binary '{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}'
```

Observe that statuses may differ while the final representation at the URI is requested to be identical. **Do not conclude an API is idempotent solely from two responses** when complex side effects exist; inspect both contract and business state.

### 14.2. GET after PUT to observe state

```bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.com/profiles/u42'
```

GET lets the client reconcile current state after PUT when verifying outcomes. If GET reads from a cache or lagging replica, account for the system's consistency model rather than treating stale output as proof PUT failed.

### 14.3. PUT with If-Match and create-only

```bash
# Fetch real ETag via GET before using If-Match
curl -i 'https://api.example.com/profiles/u42'

# Example if GET returned ETag: "profile-v7"
curl -i -X PUT 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "profile-v7"' \
  --data-binary '{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}'

# Create only when resource does not exist (if endpoint supports create-by-PUT)
curl -i -X PUT 'https://api.example.com/documents/http-guide' \
  -H 'Content-Type: application/json' \
  -H 'If-None-Match: *' \
  --data-binary '{"title":"HTTP guide","published":false}'
```

`If-Match` guards versions, and `If-None-Match: *` guards create-only semantics. These are HTTP preconditions, **not automatic retry commands**.

### 14.4. Conditional DELETE in a test environment only

```bash
curl -i -X DELETE \
  'https://api.example.com/documents/http-guide' \
  -H 'If-Match: "document-v4"'
```

The hypothetical ETag is illustrative only. Before real use, fetch the current ETag per API contract and verify permission to delete. Never test repeated unconditional DELETE against live environments "to see if it's idempotent."

### 14.5. Observing redirects and timeouts

```bash
curl -v -i --max-time 10 \
  'https://api.example.com/catalog/latest'
```

`-v` shows connections, request/response headers, and redirects; `--max-time` caps duration. For unsafe requests, a timeout **does not prove the transaction was not executed**. When following redirects is needed, pass `-L` intentionally after verifying the target URI and whether the method is preserved or changed.

In Windows PowerShell 5.1, use `curl.exe` to invoke real cURL instead of the `curl` alias. `\` line continuations follow Unix shell syntax; in PowerShell, write on one line or use matching continuation syntax.

## 15. Java HttpClient (Java 11+): version preconditions and handling ambiguous outcomes

Java `HttpClient` supports `.PUT(...)`, `.DELETE()`, `.GET()`, and the `If-Match` header. The example illustrates reading then performing conditional PUT; **do not automatically retry on `IOException`**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ConditionalPutExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("https://api.example.com/profiles/u42");
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest get = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> current = client.send(
                get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (current.statusCode() != 200) {
            System.out.println("GET did not succeed: " + current.statusCode());
            return;
        }

        String etag = current.headers()
                .firstValue("ETag").orElse(null);
        if (etag == null || etag.startsWith("W/")) {
            System.out.println("Need a strong ETag before conditional update.");
            return;
        }

        // Example: full representation per resource contract.
        String json = "{\"displayName\":\"Linh\","
                + "\"timezone\":\"Asia/Ho_Chi_Minh\"}";

        HttpRequest put = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("If-Match", etag)
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    put, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            int status = response.statusCode();

            if (status == 200 || status == 204) {
                System.out.println("PUT succeeded: " + status);
            } else if (status == 412) {
                System.out.println(
                        "Precondition failed: re-GET and reconcile state.");
            } else if (status == 409) {
                System.out.println("Resource state conflict.");
            } else {
                System.out.println("Need to handle status: " + status);
            }
        } catch (IOException e) {
            System.out.println("Cannot determine whether PUT committed.");
            System.out.println("Must GET/reconcile instead of retrying blindly.");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.out.println("Thread interrupted; reconcile if necessary.");
        }
    }
}
```

**Analysis:**

- `.GET()` reads the representation and ETag; GET is safe/idempotent, yet the response can change if the resource is updated.
- `.PUT(...)` sends the new representation to the target URI. State replacement is idempotent per method semantics.
- `.header("If-Match", etag)` requires the update to match the exact strong version just read.
- `statusCode()` is only available when an HTTP response arrives; `412` requires resolving conflict and does not prove the earlier write failed.
- `IOException` can occur after the request was sent and committed by the server; never issue an unconditional auto-retry.
- `Redirect.NEVER` lets the app observe redirects instead of silently replaying the body to another destination.
- The snippet is illustrative; the hypothetical URI does not guarantee existence. In production, parse/validate full representations and apply schemas, permissions, logging, and appropriate timeouts.

### 15.1. Why not use a simple `catch (IOException)` retry loop?

The pattern below is **dangerous for a payment POST**:

```java
// Counterexample: DO NOT apply to side-effecting business operations.
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        client.send(paymentPost, HttpResponse.BodyHandlers.discarding());
        break;
    } catch (IOException e) {
        // Wrong if the prior request was already processed and response lost.
    }
}
```

Instead, establish an idempotency-key contract, transaction state, and operation lookup mechanism before retrying. A technical retry loop **does not create idempotency by itself**.

## 16. Status codes table in retry and idempotency scenarios

| Status | Typical scenario | Why you cannot infer idempotency from status alone |
|---|---|---|
| `200 OK` | GET/PUT/POST succeeded with a result | Command-creating POST can still be non-idempotent |
| `201 Created` | PUT created at URI or POST created new resource | Subsequent PUT may return 200/204; repeated POST may create new IDs |
| `202 Accepted` | Operation accepted for later processing | Unclear if job completed or duplicated |
| `204 No Content` | PUT/DELETE succeeded without body | Says nothing about downstream side effects or post-retry state |
| `304 Not Modified` | Conditional GET matched cache validator | GET is idempotent; differing response from prior call stays valid |
| `400 Bad Request` | Syntax/invalid request | Identical retry does not fix the error |
| `401` / `403` | Authentication or authorization failed | Idempotency does not grant client permissions |
| `404 Not Found` | Resource not found / not disclosed | Could be repeated DELETE or wrong URI from the start |
| `409 Conflict` | Conflicts with current state | Must understand business logic before resending |
| `412 Precondition Failed` | `If-Match`/`If-None-Match` no longer met | First attempt may have committed; reconcile |
| `429 Too Many Requests` | Rate limited | Retrying after waiting still requires checking if method is safe to retry |
| `500` / `502` / `503` / `504` | Server/gateway/upstream error | Origin may have processed request before error response |

**Read error headers and bodies too**: `Location`, `ETag`, `Retry-After`, `Content-Type`, and operation IDs (if defined by the API) help determine the next step. Never treat a status table as a substitute for verifying actual business effects.

## 17. Self-check scenarios

**Question 1.** A PUT with the same URI and same body returns `201 Created` the first time and `204 No Content` the next time. Does it lose idempotency?

*Answer:* No. Idempotency refers to the intended effect on the server, not requiring identical response statuses. The first PUT created the resource, and the second set the same state.

**Question 2.** The first DELETE returns `204`, the second returns `404`. Does this prove the server is buggy?

*Answer:* No. Once the resource's association with its current functionality has been removed, repeated requests can receive `404`; that does not contradict idempotency.

**Question 3.** GET returns different data at two timestamps because an admin edited the product. Is GET still idempotent?

*Answer:* Yes. GET still only requested a read. The resource can change due to another actor between calls.

**Question 4.** PUT is idempotent; can it be considered safe and left for browsers to prefetch?

*Answer:* No. PUT is unsafe because it requests a state change; safe and idempotent are two different properties.

**Question 5.** An order-creation POST times out right after the server commits. Can the client resend the exact same POST without checking?

*Answer:* No. POST is not idempotent by default; the server could create a second order. Use a contract-defined idempotency key or reconcile the operation.

**Question 6.** A client sends PUT with `If-Match: "v7"`; the server applies it and updates the ETag. The response is lost; an identical retry receives `412`. Did the first call definitely fail?

*Answer:* No. The first attempt may have succeeded and made the old ETag no longer match. Re-GET to verify state; do not drop preconditions to force a write.

**Question 7.** An API handles `PUT /counter/increment` by adding 1 on every call. Is this consistent with PUT's idempotent semantics?

*Answer:* Inappropriate. Repeating the same request accumulates value. Use POST for an increment command or design a state-setting operation with concurrency control.

**Question 8.** A JSON Patch uses `add /items/-` to append an item. Is resending the same patch guaranteed harmless?

*Answer:* No. Repeating can append a second item. PATCH is not idempotent by default.

**Question 9.** POST sends an arbitrary `Idempotency-Key` header, yet the server does not implement handling for that header. Does it achieve idempotency?

*Answer:* No. The key only helps when the API contract and server implementation record and match duplicate keys.

**Question 10.** A server returns `Retry-After: 10` with `503` for a payment POST. Does that mean retrying 10 seconds later will not duplicate the transaction?

*Answer:* No. The header suggests how long to wait; it does not replace deduplication or outcome reconciliation.

**Question 11.** PUT with `If-None-Match: *` receives `412` on the second attempt. Does that mean PUT lost idempotency?

*Answer:* No. The create-only precondition rejects duplicate creation once the resource exists; the requested effect did not accumulate.

**Question 12.** GET responses can be cached, whereas PUT responses cannot. Does that mean only GET is idempotent?

*Answer:* No. Cacheability is a different property. PUT is also idempotent, yet PUT responses are not cacheable under HTTP Semantics.

**Question 13.** A server sends two notification emails upon receiving two identical PUTs. Can "exactly once" be guaranteed solely by using PUT?

*Answer:* No. Method idempotency does not automatically deduplicate all side effects in an email service. Separate event/command deduplication is required.

**Question 14.** A client sees `504 Gateway Timeout` after DELETE. Can you be sure the origin did not delete?

*Answer:* No. The gateway may have timed out after the origin committed. Check state/identifier before deciding to retry.

**Question 15.** A GET request undergoes TCP retransmission at the network layer. Did the client send two new HTTP GET requests?

*Answer:* Not necessarily. TCP retransmission resends transport segments, distinct from the HTTP client creating a new request turn.

**Question 16.** Repeating an unconditional DELETE can wipe a newly created resource at the same URI after another client recreates it. Why is DELETE still considered idempotent?

*Answer:* Idempotency describes the intent of identical requests, without guaranteeing no interleaved system changes occurred. Use immutable identifiers, `If-Match`, or policies restricting URI reuse to protect new resources.

## 18. Key takeaways

**Idempotent = multiple identical requests have the same intended effect as a single request.** This property **does not** promise identical responses/statuses, zero logs/audits, immunity to concurrent modifications, zero network failures, or end-to-end exactly-once execution across all components. Under HTTP Semantics, **GET, HEAD, OPTIONS, TRACE, PUT, and DELETE are idempotent**. **POST, PATCH, and CONNECT carry no default guarantee**; an API may design custom deduplication behavior.

When a request fails or times out, distinguish **actual HTTP statuses** from **pre-response transport errors**. An origin may have committed even though the client received no status. For PUT/DELETE, consider bounded retries while accounting for concurrency, `If-Match`, URI reuse, and current state. For POST/PATCH with repeatable effects, use idempotency keys, operation IDs, or API-contract reconciliation rather than blind retries.

For semantically sound client–server communication, inspect **method + URI + headers + body**, track **status + response headers**, and understand caching, redirects, content negotiation, and HTTP/1.1–HTTP/3 differences. Idempotency helps build resilient systems, yet **is effective only when the server enforces accurate method semantics and manages side effects consistently**.

### Standards for further reference

- [RFC 9110 — HTTP Semantics, Section 9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): definition of idempotency and retry guidance.
- [RFC 9110 — Section 9.2.1 Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): safety and side effects outside the intended effect.
- [RFC 9110 — Section 9.2.3 Methods and Caching](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.3): distinguishing idempotency from caching.
- [RFC 9110 — Section 9.3 Method Definitions](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3): GET, HEAD, POST, PUT, DELETE, CONNECT, OPTIONS, and TRACE.
- [RFC 9110 — Section 13 Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13): `ETag`, `If-Match`, and `If-None-Match`.
- [RFC 9110 — Section 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `201`, `204`, `409`, `412`, `429`, `5xx`, and other codes.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, invalidation after unsafe methods, and cache validators.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html), and [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): PATCH semantics and patch formats.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): identical HTTP semantics across different transports.

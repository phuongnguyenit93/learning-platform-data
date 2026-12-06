# Safe methods: meaning regarding intended state changes

In HTTP, a method is called **safe** when its semantics essentially only request **reading, observing, or retrieving information**, without asking the origin server to perform a **business-meaningful state change intentionally requested by the client**. The key phrase to remember is **requested change**, not "the server writes absolutely zero bytes of data."

For instance, `GET /products/42` asks to retrieve the current representation of a product; the server may write access logs, increment telemetry counters, populate a cache, or perform temporary computations to serve the request. Those side effects **do not strip GET of its safe semantics**, because the client did not ask to update product details. Conversely, if `GET /orders/42/cancel` actually cancels an order, the server placed a **business state-changing operation** behind a method with read semantics: that is a **design violating GET's safety**, even though the request still uses the method name GET.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. For semantically sound client–server communication, we connect the *safe* property to URL, method, status codes, request/response headers, body, protocol versions, and connections; while examining caching, redirects, content negotiation, and transport failures. Scenarios such as browsers preloading links, bots crawling pages, or clients retrying requests on flaky networks make this property especially vital.

After this lesson, you will be able to:

- Define **safe accurately per RFC 9110**, distinguishing **client-requested effects** from server operational side effects.
- Identify **GET, HEAD, OPTIONS, and TRACE** as the methods defined by HTTP as safe.
- Explain the differences between **safe**, **idempotent**, and **cacheable** without equating the three properties.
- Spot flawed API designs that let GET/HEAD/OPTIONS/TRACE trigger business actions such as deleting, confirming, paying, or sending emails.
- Design resource-reading and state-changing journeys with appropriate methods across browsers, Java apps, and proxy/cache setups.
- Diagnose outcomes from status codes, headers, redirects, and connection errors without assuming a "successful response" proves a handler is safe.

## 1. Standard definition: "the client does not request a state change"

Under [RFC 9110, Section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1), a request method is considered **safe** if its defined semantics are essentially **read-only**: the client **does not request**, and **does not expect**, any state change on the origin server as a result of applying that method to a target resource. This concept separates read actions that can be executed automatically from actions with consequences that users must deliberately choose.

Two distinct situations:

```text
GET /products/42
  Client requests: "Show me product 42"
  Server may: read DB, build JSON, write access log, update cache
  Client DOES NOT request: changing price, stock, or product status

POST /orders/42/cancellation
  Client requests: "Process the cancellation request for order 42"
  Server may: check permissions, constraints, update state, return result
  Client DOES request: a business effect on the order
```

**The deciding factor is the semantics of the request**, not a checklist of "whether SQL INSERT/UPDATE runs." A server may always need to record operational telemetry. Conversely, if an API uses GET to execute a "transfer funds" command, omitting a response body **does not make that action safe**.

### 1.1. Safe does not mean zero physical side effects

Behaviors that may occur when handling GET without counting as a client-requested change:

| Server behavior | Automatically makes GET unsafe? | Reason |
|---|---|---|
| Writing access logs | No | Client requested a read, not logging |
| Incrementing traffic/metrics counters | No | System measuring service activity |
| Creating temporary cache entries, warming cache | No | Infrastructure work to serve the result |
| Updating performance statistics | No | Operational observability |
| Computing reports in memory | No | Supporting representation construction |
| Incrementing download count for analytics | No, if purely non-business-intent telemetry | Not an operation requested by the client |
| Confirming an order | **Problematic** | Intentional business state change |
| Deleting an account or article | **Problematic** | Client actually triggered a write operation |
| Transferring money or sending transactional emails | **Problematic** | Produces business impact triggered by a read request |

RFC 9110 acknowledges that side effects such as logging or instrumentation not requested by the client may occur. **Safe does not promise the server is strictly stateless**, yet the server bears responsibility for separating internal operational side effects from functionality a user could accidentally trigger via a mere read request.

### 1.2. Do not infer safety from status codes

```http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"name":"Bàn phím","available":true}
```

`200 OK` reports that the request was processed successfully; **it does not verify the server left state unchanged**. Safety is determined by **method semantics** and server adherence to those semantics, not by `200`, `204`, `304`, or any single status code.

Similarly, a `404` or `500` error does not make a safe method unsafe. However, if a GET handler performed a business write and then errored, returning an error **does not undo the improper behavior** that occurred.

## 2. Which HTTP methods are defined as safe?

RFC 9110 explicitly defines **GET, HEAD, OPTIONS, and TRACE** as safe. These methods must not be used to request business state changes on the target resource.

| Method | Safe? | Intent requested by client | May have a response body? |
|---|---|---|---|
| **GET** | **Yes** | Retrieve the resource's current representation | Typically yes, depending on status |
| **HEAD** | **Yes** | Retrieve metadata matching GET, without receiving content | None |
| **OPTIONS** | **Yes** | Query communication options for resource/server | Possible, though usually metadata only |
| **TRACE** | **Yes** | Request echoing back the received HTTP message for diagnostics | Possible if server supports it |
| **POST** | No | Ask target resource to process content per its own semantics | Possible |
| **PUT** | No | Create/replace state at target URI | Possible |
| **PATCH** | No | Apply a set of changes to the resource | Possible |
| **DELETE** | No | Request removing resource association with current functionality | Possible |
| **CONNECT** | No | Ask proxy to establish a tunnel | `2xx` response switches to tunnel |

An API might implement `POST /search` purely to search and return results without modifying the database. However, **HTTP does not classify POST as safe**, so clients, caches, and crawlers cannot assume every POST is safe the way they can with GET. If a search can be expressed cleanly in the URI without state changes, GET leverages read semantics well; POST may be chosen per contract when search payloads are complex or for other reasons.

### 2.1. GET: retrieve a representation, do not trigger commands

Safe example:

```http
GET /catalog/products?category=keyboard&sort=price HTTP/1.1
Host: shop.example.com
Accept: application/json

```

The client asks for a product list. Query parameters describe read criteria, not a write action.

Example **not to design**:

```http
GET /orders/42?do=cancel HTTP/1.1
Host: shop.example.com

```

If the server actually cancels the order upon seeing `do=cancel`, **the server violates GET's safe semantics**. Naming a query parameter `do` or `action` does not change the method's properties: write actions must be separated from GET or rejected when invoked with a safe method.

### 2.2. HEAD: same read semantics as GET, without receiving content

```http
HEAD /documents/manual.pdf HTTP/1.1
Host: files.example.com

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 5242880
ETag: "manual-v5"

```

`Content-Length`, if present, may describe the body size of the corresponding GET. **HEAD sends no response content**, even when `Content-Length` is greater than 0. Because HEAD is also safe, querying metadata must never trigger business changes such as "marking the document approved."

### 2.3. OPTIONS: querying communication capabilities

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH

```

OPTIONS can reveal which methods a resource supports. **`Allow: PATCH` does not mean OPTIONS updated the profile**, nor does it mean the current client has permission to PATCH. Permissions and body validity are checked when an actual request reaches the resource.

Browser CORS preflight also uses OPTIONS to ask about cross-origin capabilities; it **must not** be used to create transactions in the backend.

### 2.4. TRACE: message diagnostics, not a transaction

TRACE is defined as safe because it merely requests a loop-back of the received message. However, it can expose headers if misconfigured, so many systems **disable or restrict TRACE**. Clients must not send request content or headers carrying sensitive data via TRACE under HTTP Semantics.

**Safe does not mean secure or harmless.** GET/HEAD can leak data if authorization is broken; OPTIONS can expose metadata; TRACE risks echoing headers. "Safe" strictly describes **the state effect requested by the client**.

## 3. Safe, idempotent, and cacheable: three semantically independent properties

These three terms are often mentioned together yet answer **three distinct questions**:

- **Safe:** Is the client **intending to request a business state change**?
- **Idempotent:** Does repeating **the same request** have the same requested effect as executing it once?
- **Cacheable:** Can the response be **stored and reused** per HTTP caching rules?

### 3.1. Comparison table of common methods

| Method | Safe | Idempotent | Response cacheable? |
|---|---|---|---|
| GET | Yes | Yes | **Possible**, per caching rules |
| HEAD | Yes | Yes | **Possible**, per caching rules |
| OPTIONS | Yes | Yes | No under HTTP Semantics |
| TRACE | Yes | Yes | No under HTTP Semantics |
| POST | No | Not by default | Possible under limited conditions |
| PUT | No | Yes | No |
| PATCH | No | Not by default | Possible under RFC 5789 conditions |
| DELETE | No | Yes | No |
| CONNECT | No | Not by default | No |

**All standard safe methods are idempotent**, yet the converse does not hold: **PUT and DELETE are idempotent without being safe**. Because they can request state changes, clients must never issue them automatically like a read request.

Examples:

```text
GET /profiles/u42
  Repeated: reads same URI; requests no state change → safe and idempotent

PUT /profiles/u42 with full state S
  Repeated: requests setting state S repeatedly → idempotent, NOT safe

DELETE /documents/guide-v2
  Repeated: requests removing association at already-removed URI → idempotent, NOT safe

POST /orders
  Repeated: can create two orders → not safe, not idempotent by default
```

### 3.2. Idempotent does not promise identical statuses

The first DELETE may return `204 No Content`, and the second `404 Not Found` because the resource is gone. Even though the statuses differ, the **intended effect** on the resource still aligns with idempotency. Two GET calls may return different representations if another actor modified data in between; GET remains safe and idempotent.

Likewise, retrying a GET must not be taken to mean "the output is always identical." Clients should read `ETag`, `Last-Modified`, and cache preconditions when version consistency is required.

### 3.3. Safe does not promise a response is cacheable

OPTIONS and TRACE are safe, yet **their responses are not cacheable under HTTP Semantics**. GET and HEAD can be cached, subject to status, `Cache-Control`, `Vary`, authentication, and related caching rules.

Unsafe POST still has cases where responses can be cached under explicit conditions in RFC 9110; hence **there is no rule saying "only safe methods are cacheable."** If a response carries `Cache-Control: no-store`, do not reuse it as a stored representation merely because the method is GET.

### 3.4. Intent-level method selection diagram

```mermaid
flowchart TD
    A[What does the client want to do?] --> B{Intend to change business state?}
    B -->|No| C{Want metadata or representation?}
    C -->|Representation| D[GET]
    C -->|GET metadata| E[HEAD]
    C -->|Query methods/capabilities| F[OPTIONS]
    C -->|Authorized message diagnostics| G[TRACE in controlled environment]
    B -->|Yes| H{What is the operation contract?}
    H -->|Process command/submit data| I[POST]
    H -->|Set entire URI state| J[PUT]
    H -->|Apply partial changes| K[PATCH]
    H -->|Remove resource association| L[DELETE]
```

This is a **semantic selection guide**, not a replacement for the API contract. Sometimes POST processes a complex query without writing state; the method remains POST and is not automatically marked safe by HTTP.

## 4. Why does safety matter for browsers, crawlers, and automation?

HTTP is used by many agents beyond a human deliberately clicking a button. Browsers load images, preview links, prefetch pages, or reopen tabs; bots crawl links; proxies check metadata; clients retry after network errors. **If a GET URI performs a write action**, seemingly harmless activities can cause real consequences.

```mermaid
sequenceDiagram
    participant B as Browser or link scanner
    participant S as Server
    Note over B: Scans link to generate page preview
    B->>S: GET /orders/42?do=cancel
    Note over S: Flawed design: cancels order on GET
    S-->>B: 200 OK
    Note over S: Order cancelled even though user never confirmed
```

`GET /orders/42?do=cancel` is wrong not because of the `?`, but because **the request semantics are asking for a state change**. Safety lets applications trust that read-style requests are not command buttons with side effects.

### 4.1. Sources of GET/HEAD beyond explicit business clicks

- **Browsers:** loading links, images, CSS/JS assets, link previews, refreshes, prefetching, or restoring tabs.
- **Search bots:** discovering and indexing URLs.
- **Link checkers or unfurling:** tools validating URLs or extracting titles when a user pastes a link in chat.
- **Monitoring/health checks:** verifying a readable endpoint responds properly.
- **Proxies/CDNs:** revalidating caches or altering access patterns per policy.
- **HTTP clients:** retrying idempotent methods after certain connection failures if policy permits.

Not every component issues every method, and real behavior varies by implementation. Nonetheless, **sound API design must never rely on assuming GET only happens when a user intentionally clicks a button**.

### 4.2. "Actions hidden in query parameters" are the server's responsibility

Under RFC 9110, when a URI parameter selects a state-changing **action** (such as `?do=delete`), **the resource owner must ensure that action is disabled or disallowed when accessed via a safe method**.

Flawed design example:

```http
GET /accounts/42?action=close HTTP/1.1
Host: api.example.com

```

A more reasonable redesign could be:

```http
POST /accounts/42/closure-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"reason":"requested-by-owner"}
```

or another command defined by the API contract. Then the user/application must **intentionally send an unsafe request**, and the server enforces permissions, validation, and CSRF protection where needed.

Do not merely change the method in the client while leaving the server accepting writes on GET. The server must **actually refuse to execute writes** when receiving a safe method.

## 5. Safety is a property of method semantics, not a conclusion from implementation

These two statements sound similar yet differ fundamentally:

1. **"GET is safe in HTTP."** True under standard semantics.
2. **"No GET handler in the wild causes business side effects."** No guarantee whatsoever.

A handler can be written incorrectly:

```java
// Counterexample illustration: do not build APIs like this.
@GetMapping("/orders/{id}/approve")
public String approve(@PathVariable String id) {
    orderService.approveOrder(id); // Business write behind GET!
    return "approved";
}
```

Having the word `approve` in the path does not turn GET into a valid approval command. The server is violating client and HTTP ecosystem expectations. The fix is to create an **explicit unsafe request**, such as POST to an approval resource, with authentication, authorization, and deduplication.

### 5.1. Never use safe methods to "hide" state-changing operations

Counterexamples:

| Flawed API | Effect occurring on GET | Why is it dangerous? |
|---|---|---|
| `GET /orders/42/cancel` | Cancels order | Bots or previews can trigger it |
| `GET /users/42/delete` | Deletes account | Clicking/scanning links mutates data |
| `GET /emails/send?to=...` | Sends email | Retries/crawlers can send multiple emails |
| `GET /payments/42/confirm` | Confirms payment | Confuses reading with financial transaction |
| `HEAD /files/42/archive` | Archives file | HEAD health checks can trigger it |
| `OPTIONS /jobs/42/restart` | Restarts job | CORS preflight/method discovery can cause harm |

The examples use hypothetical endpoint names; the criterion is **what action the server executes**. A URI containing the word `delete` that **only returns deletion documentation** can be read with GET without violating safety.

### 5.2. Do not assume POST is "already safe" because a handler only reads

For instance, `POST /search` takes a complex filter and only returns results. Current behavior may **leave state unchanged**. Still, POST is not in HTTP's safe set; intermediaries cannot rely on the method to permit automatic prefetching as they do for GET.

When designing, weigh: can the query criteria fit cleanly in a URI/query, is the length reasonable, is there sensitive data, and does the contract require complex request content? If choosing POST, document it as a query API and handle it under an explicit policy; **do not redefine the standard meaning of safe**.

## 6. GET request and response: safety lies in intent, not in the body

Example read request:

```http
GET /products/42?view=details HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
If-None-Match: "product-v8"

```

If the representation has not changed per cache conditions:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v8"
Cache-Control: private, max-age=120

```

If the representation has changed:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
ETag: "product-v9"
Cache-Control: private, max-age=120
Vary: Accept-Language

{"id":42,"name":"Bàn phím","available":true}
```

Significant fields:

1. **`GET`** states the client wants to read a representation, not asking to update the resource.
2. **URI** selects product `42` and view/variant per contract.
3. **`Accept`**, **`Accept-Language`** express client capabilities or preferences for the representation.
4. **`If-None-Match`** sends the cached copy's validator so the server decides between `304` and a new representation.
5. **`304 Not Modified`** carries no response content; it helps reuse the stored representation per cache rules.
6. **`Cache-Control`** guides how caches store/reuse data without turning GET into a write command.
7. **`Vary`** indicates which request headers influenced representation selection; caches must match variants accordingly.

**A conditional GET remains safe.** Sending `If-None-Match` does not ask the server to update product price, stock, or status. It only requests conditional evaluation to save data transfer.

### 6.1. Does GET have a request body?

HTTP defines no general semantics for content in a **GET request**. Never send a body merely to invoke a "hidden action" under GET; some clients, proxies, or servers may reject it or interpret it inconsistently. For normal read queries, use path/query and request headers per contract; for complex inputs needing a body, define an appropriate POST API.

**Does GET have a response body?** Typically yes on `200 OK`, yet statuses like `204` and `304` inherently carry no content. Never assume "GET is safe" implies a response body is always present, or "no body" implies the request wasn't executed.

### 6.2. Reading query strings without assuming side effects

```text
GET /products?sort=price&page=2
→ Query describes how to fetch data; normally safe.

GET /transactions?export=true
→ May be safe if returning an on-the-fly generated representation.
→ Semantically flawed if it actually starts a persistent export job
   and sends emails/records business state.

GET /users/42?delete=true
→ If the server deletes the user, it violates GET safety.
```

Names like `export`, `delete`, `action`, or `confirm` **are not self-deciding**. Read the endpoint contract and **the effect requested by the client**.

## 7. Redirects must not silently create side effects

A GET reading a resource may encounter a redirect:

```http
GET /catalog/latest HTTP/1.1
Host: api.example.com

HTTP/1.1 302 Found
Location: /catalog/2026

```

The client can normally follow `Location` with GET to read the new URI. Redirecting never grants the server license to use GET to trigger deletion, payment, or confirmation.

### 7.1. Redirect codes to recognize

| Status | Primary meaning | Relation to safety |
|---|---|---|
| `301 Moved Permanently` | New URI is permanent | Follow redirect to read new URI; does not turn GET into a write |
| `302 Found` | Temporary redirect | Client must still read the right resource and obey redirect policy |
| `303 See Other` | Directs client to use GET to retrieve outcome at another URI | Common after POST to display results safely |
| `307 Temporary Redirect` | Temporary redirect, preserve method | GET stays GET; for write methods, do not switch to GET |
| `308 Permanent Redirect` | Permanent redirect, preserve method | Method preserved; new target must be trusted |

### 7.2. POST/Redirect/GET (PRG) pattern

After an actual write operation, the server can return `303 See Other` so the browser reads the result page with GET:

```mermaid
sequenceDiagram
    participant C as Browser
    participant S as Server
    C->>S: POST /orders (create order)
    S-->>C: 303 See Other + Location: /orders/123
    C->>S: GET /orders/123
    S-->>C: 200 OK + confirmation page
    Note over C: Refreshing confirmation page only sends GET
```

PRG separates **writing via POST** from **reading the outcome via GET**. It does not guarantee protection against duplicate POST submissions in every scenario; critical transactions still require idempotency/reconciliation designs. Yet PRG cleanly illustrates the principle: **reading a confirmation page is not a command to create another order**.

### 7.3. Redirects to external sources require checks

Safe GET does not mean auto-following every redirect is harmless to privacy or security. Redirecting to another host can leak the URL in destination logs or alter where requests go. HTTP clients should enforce redirect limits, safe credential forwarding, and loop prevention; reading sensitive data still requires permission checks.

## 8. Caching, validators, and content negotiation do not alter safety

A system often serves multiple representations at the same URI: Vietnamese/English, JSON/HTML, compressed/uncompressed, or user-scoped data. GET and HEAD remain safe when selecting different representations based on request headers.

| Request/response header | Example | Role |
|---|---|---|
| `Accept` | `application/json` | Client prefers response media type |
| `Accept-Language` | `vi, en;q=0.8` | Client prefers language |
| `Accept-Encoding` | `gzip, br` | Client accepts content coding |
| `Content-Type` | `application/json` | Actual response body type sent by server |
| `Content-Language` | `vi` | Language of representation |
| `Content-Encoding` | `gzip` | How representation is encoded/compressed |
| `ETag` | `"product-vi-v9"` | Validator of selected representation |
| `Cache-Control` | `private, max-age=120` | Policy for storing/reusing response |
| `Vary` | `Accept-Language` | Headers participating in variant selection |

For example, User A can read personal data via GET while User B is denied. **GET remains safe**, yet **caching and authorization must be designed properly** so one user's representation never leaks to another. Safety does not replace `private`/`no-store`, `Vary`, or access checks.

### 8.1. Cache hits reduce origin requests without changing intent

```mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP Cache
    participant S as Origin
    C->>K: GET /catalog/items
    K->>S: GET /catalog/items
    S-->>K: 200 + ETag + Cache-Control
    K-->>C: 200 + representation
    C->>K: GET /catalog/items
    K-->>C: 200 + fresh stored copy
    Note over S: Origin may never receive the second GET
```

Even though the origin does not receive the second GET, **the client still issued a safe read request**. This also explains why business side effects must never depend on every GET hitting the backend: caches, proxies, or browsers can serve cached responses without invoking the handler.

### 8.2. HEAD provides metadata without executing actions

```http
HEAD /catalog/items HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
ETag: "catalog-v11"
Cache-Control: public, max-age=60

```

HEAD can be used to inspect validators/metadata, assist caching, or check a resource without receiving content. If a server uses HEAD to update an "order confirmed" flag, the endpoint violates safety expectations just like GET.

## 9. Safety and retries on connection errors

Safe/idempotent properties help when the client does not know whether a request reached the server. Suppose a client sends GET, the server completes processing, and the response is lost:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /products/42
    Note over S: Process read and write access log
    S--xC: Response lost in transit
    Note over C: No HTTP status received, can retry GET
    C->>S: GET /products/42 again
    S-->>C: 200 OK + representation
```

Because GET is safe and idempotent, **resending a read request** carries far less business risk than retrying a payment POST. Still, that does not mean retries are always necessary or unlimited:

- **Consumes CPU, I/O, service cost, or quota**, even though the server was not asked to change business state.
- **Rate limits** may return `429 Too Many Requests`; slow down and honor `Retry-After` if present.
- **Responses can change** between requests if another actor updated the resource; safety does not guarantee an unchanging snapshot.
- **A server might improperly implement GET** with business writes; retrying exposes that design bug without making GET compliant.
- With private data, **retrying the same URI** still requires valid auth and avoiding forwarding credentials to other origins.
- If the application requires a specific version, use ETag/conditional requests or contract-supported consistency mechanisms.

**If no HTTP response was received** due to DNS, TLS, timeout, or dropped connection, never call the error `HTTP 500`. A `500` status only exists when the client actually received an HTTP response carrying that code.

### 9.1. Recognizing error types

| Symptom | Has HTTP status? | Accurate interpretation |
|---|---|---|
| GET returns `404 Not Found` | Yes | Resource not found/not disclosed at URI; request remains safe |
| HEAD returns `405 Method Not Allowed` | Yes | Resource does not support HEAD; does not prove a write request |
| GET returns `429 Too Many Requests` | Yes | Slow down, do not bypass rate limits |
| GET returns `500 Internal Server Error` | Yes | Server error; insufficient alone to know if handler wrote anything |
| Client times out before response | Not necessarily | Transport outcome unknown, no valid status received |
| TLS certificate error | No, if HTTP was not established | Connection security failure, not a GET status |

## 10. Safety and security: two separate problems

A safe GET request can still read sensitive data. If an API returns a private profile to an unauthorized caller, that is an **authorization bug**, even though the method is safe. Conversely, a properly authenticated POST confirming an order remains **unsafe** because the client explicitly requested a state change.

Principles to place alongside safety:

1. **Authentication:** identify who is accessing the resource.
2. **Authorization:** verify the caller has permission to read or modify the specific resource.
3. **HTTPS/TLS:** protect traffic in transit; GET does not encrypt data.
4. **CORS:** controls how cross-origin JavaScript accesses responses per browser policy; CORS does not replace server authorization.
5. **CSRF:** especially dangerous if the backend places writes behind GET. Browsers can dispatch cross-site requests even when scripts cannot read responses; servers must keep safe methods side-effect-free and protect unsafe operations.
6. **Caching:** personal responses require appropriate `Cache-Control` and cache keys; safe GET does not mean data may be shared.
7. **URL privacy:** GET queries frequently appear in history, logs, analytics, and shared links; avoid putting passwords, tokens, or overly sensitive data in URLs.
8. **Observability:** metrics/logs can be recorded without making GET unsafe, yet control what data is logged and who can view logs.

### 10.1. GET is no substitute for CSRF protection

If a backend lets `GET /users/me/delete` delete an account, a third-party HTML tag or link can cause the browser to send GET without the user intending to delete. **Being defined as safe in the standard does not protect a non-compliant handler from CSRF.**

Proper fix: the server must **never** delete via GET; move deletion to an unsafe method, enforce authentication/authorization, and deploy CSRF protections suited to your cookie/browser model. CORS alone is not a complete CSRF defense.

### 10.2. Privacy concerns with HEAD

HEAD sends no response content yet can return `Content-Length`, `Content-Type`, `ETag`, or `Last-Modified`. Such metadata can disclose a resource's existence, size, or version. Servers must still enforce appropriate authorization. **Safe does not mean "publicly callable by anyone."**

### 10.3. TRACE is method-safe yet often disabled

TRACE is considered safe under HTTP semantics, yet risks echoing sensitive header info; many servers proactively refuse this method. Never use TRACE to probe tokens, cookies, or private data in echoed responses. Rejecting a safe method with `403`/`405` does not mean the HTTP standard stops classifying it as safe.

## 11. HTTP/1.1, HTTP/2, and HTTP/3 preserve safe semantics

An HTTP method maintains **consistent semantics across protocol versions**, even though request formatting differs.

| Version | Method representation | Example |
|---|---|---|
| HTTP/1.1 | Text-based request line | `GET /products/42 HTTP/1.1` |
| HTTP/2 | Pseudo-header `:method` and frames/streams over TCP | `:method = GET` |
| HTTP/3 | Method/URI via HTTP streams over QUIC | `:method = GET` |

Example HTTP/2/HTTP/3 metadata meaning:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /products/42
accept = application/json
```

In HTTP/1.1, a GET request and response can share a reused TCP connection; HTTP/2 multiplexes streams on one TCP connection; HTTP/3 runs over QUIC. **No transport protocol turns GET into a write command merely by running over TCP or QUIC.**

When analyzing failures, separate the layers:

```text
DNS/Connection/TLS or QUIC error
  → likely no HTTP response yet

HTTP status 301/302/304/404/429/500
  → HTTP response received, read status and headers

Application handles GET by writing business state
  → method semantics design/implementation bug
```

**Note:** A connection failure does not say whether the client changed data; for properly implemented safe requests, business state change was never requested in the first place. If a system still mutates data on GET, fix the server design rather than masking the bug with retry policies.

## 12. Hands-on examples with cURL

The `example.com` and `api.example.com` hosts in examples are illustrative only; live endpoints are not implied. Practice against test resources or APIs controlled by your team.

### 12.1. GET reading a representation

```bash
# -i prints status, headers, and body
curl -i 'https://api.example.com/products/42'

# Request JSON specifically
curl -i -H 'Accept: application/json' \
  'https://api.example.com/products/42'
```

GET does not require `-X GET`. When reading results, inspect `Content-Type`, status, and `Cache-Control`; **do not infer safety from the status code**.

### 12.2. HEAD checking metadata without receiving a body

```bash
# -I (or --head) actually sends HEAD
curl -I 'https://api.example.com/products/42'
```

`curl -I` differs from `curl -i`: `-I` sends HEAD, while `-i` only asks to print response headers and defaults to GET. Even if HEAD returns a non-zero `Content-Length`, the client **downloads no body per HEAD semantics**.

### 12.3. OPTIONS querying communication capabilities

```bash
curl -i -X OPTIONS \
  'https://api.example.com/products/42'
```

A response may advertise `Allow: GET, HEAD, OPTIONS`. Yet `Allow` does not grant the client permission to invoke other methods; it only reports which methods the resource supports.

### 12.4. Testing conditional GET and redirects

```bash
# Send ETag only if obtained from an earlier response
curl -i -H 'If-None-Match: "product-v8"' \
  'https://api.example.com/products/42'

# Inspect redirect without automatically issuing the follow-up request
curl -i -v 'https://api.example.com/catalog/latest'
```

With conditional GET, `304` indicates the cached representation remains valid. It is not a state-modifying operation. Use `curl -L` once redirect policy is confirmed and you intend to follow the target; when debugging, inspect each status/`Location`.

### 12.5. Counterexample of an unsafe operation: never execute via GET

```http
GET /orders/42?do=cancel HTTP/1.1
Host: api.example.com

```

This is an **example of what NOT to implement**. Never send this request to a live system just to "test whether it is safe." If an API mistakenly cancels orders on GET, fix the server to reject/disable write actions on safe methods and migrate to an unsafe contract with authentication, authorization, and deduplication.

In Windows PowerShell 5.1, use `curl.exe` to invoke real cURL instead of the `curl` alias. `\` line continuations suit Unix shells; in PowerShell, commands can be written on one line.

## 13. Java HttpClient (Java 11+) examples for safe methods

Java `java.net.http.HttpClient` supports GET directly, and HEAD/OPTIONS via custom method calls with no request body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SafeMethodExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI uri = URI.create("https://api.example.com/products/42");

        HttpRequest getRequest = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> getResponse = client.send(
                getRequest, HttpResponse.BodyHandlers.ofString());

        System.out.println("GET status: " + getResponse.statusCode());
        System.out.println("GET body: " + getResponse.body());

        HttpRequest headRequest = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> headResponse = client.send(
                headRequest, HttpResponse.BodyHandlers.discarding());

        System.out.println("HEAD status: " + headResponse.statusCode());
        System.out.println("HEAD ETag: " + headResponse.headers()
                .firstValue("ETag").orElse("(absent)"));

        HttpRequest optionsRequest = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> optionsResponse = client.send(
                optionsRequest, HttpResponse.BodyHandlers.discarding());

        System.out.println("OPTIONS status: " + optionsResponse.statusCode());
        System.out.println("Allow: " + optionsResponse.headers()
                .firstValue("Allow").orElse("(absent)"));
    }
}
```

**Points to analyze:**

1. `.GET()` selects the GET method; per standard, the client requests no resource state change.
2. `method("HEAD", noBody())` creates HEAD with no request body and expects no response content.
3. `method("OPTIONS", noBody())` queries communication metadata; responses need not include `Allow` except in specific cases like `405`.
4. `BodyHandlers.discarding()` handles HEAD/OPTIONS responses when the program only cares about status and headers. If OPTIONS returns a representation to read, use `BodyHandlers.ofString()` per `Content-Type`.
5. `Redirect.NEVER` helps observe `3xx` before the client decides whether to follow `Location`.
6. `send(...)` can throw `IOException` or `InterruptedException` before an HTTP response arrives. In that event, **no valid status code exists** on `HttpResponse`.

**Note:** This example only illustrates sending safe methods; the hypothetical URI does not guarantee a live connection. "The application only sends GET/HEAD/OPTIONS" **does not prove the server was designed properly**, since a handler could still execute a write action violating standard semantics.

## 14. Diagnostic table of misconceptions about safety

| Symptom or statement | Core issue | Right approach |
|---|---|---|
| "GET writes access logs, so GET isn't safe." | Confusing operational side effects with client-requested changes | GET remains safe if it only requests a read |
| "API deletes orders on GET yet returns 200, so it's valid." | Confusing success status with method properties | Move delete/cancel actions to an unsafe method |
| "HEAD returns no body so it can confirm a transaction." | Confusing absence of body with absence of effect | HEAD must keep GET's read semantics |
| "OPTIONS returned Allow: DELETE so I'm allowed to delete." | Confusing capability with authorization | Server checks authorization on the actual DELETE |
| "TRACE is safe so no security controls are needed." | Safe does not mean confidential/harmless | Restrict TRACE and strip sensitive headers |
| "POST /search only reads so HTTP treats POST as safe." | Confusing implementation with standard method property | POST is not classified as safe |
| "PUT is idempotent so it is safe." | Idempotency differs from safety | PUT can mutate resources; do not auto-trigger |
| "GET is safe so responses are always cacheable." | Confusing safety with cacheability | Check `Cache-Control`, `Vary`, auth, and status |
| "GET after redirect can charge payment at the new URI." | Redirect does not change GET semantics | Never let safe methods execute transactions |
| "Retrying GET never consumes resources." | Safe does not mean free | Enforce timeouts, backoff, and rate limits |
| "GET returned 304 meaning the server modified the resource." | Confusing cache revalidation with state update | `304` confirms cache precondition, carries no content |
| "TLS error on GET is HTTP 500." | Confusing transport layer with HTTP | Separate connection failures from response statuses |
| "GET has `?action=delete` so the action is in the URL and valid." | Query string does not alter method semantics | Server must block unsafe actions under GET |
| "CORS blocked JS from reading the response, so GET didn't run." | CORS and server execution are separate mechanisms | Never put writes behind GET; check server logs |

### 14.1. Review checklist for an API that seems "unsafe"

1. **Read method and URI:** Does the endpoint use GET/HEAD/OPTIONS/TRACE?
2. **Read contract:** Is the client asking to view, look up, or fetch metadata, or deliberately asking to cancel, write, send, or confirm?
3. **Check business effect:** Does it alter resources, trigger transactions, or propagate mutations to other systems?
4. **Separate operational side effects:** Access logs, cache warming, and metrics do not turn GET into an unsafe method.
5. **Check automated agents:** If a bot, link checker, or prefetch accidentally hits the URL, does data change?
6. **Inspect response/status:** `200`, `304`, or `500` alone are insufficient to verify safety.
7. **Check cache/redirects:** Does the endpoint behave strangely when served from cache or following redirects automatically?
8. **Check permissions and CSRF:** Are unsafe operations protected by proper methods, authentication, authorization, and CSRF defenses?
9. **Fix server contract:** Do not merely switch the method in the frontend; GET/HEAD handlers must **never execute requested writes**.
10. **Verify in tests:** Use test resources, testing idempotence/safety on business effects without running destructive operations in production.

## 15. Self-check scenarios

**Question 1.** A server writes access logs and metrics on every `GET /catalog`. Does GET lose its safe property?

*Answer:* No. The client only requested a read. Logging/metrics are internal side effects not requested by the client.

**Question 2.** `GET /orders/42?do=cancel` cancels the order when called. Is this a safe GET because the wire method is GET?

*Answer:* GET is **defined** as safe, yet the handler **violates** those semantics. The server must disable write actions when a safe method is used.

**Question 3.** Because PUT is idempotent, can it be treated as safe and automatically invoked by crawlers?

*Answer:* No. PUT can alter resource state even though repeating it has the same requested effect as once.

**Question 4.** `POST /search` only reads the database and returns results. Does HTTP classify POST as safe?

*Answer:* No. POST is not among the methods standardized as safe, even if a specific endpoint only performs reads.

**Question 5.** A client sends HEAD and sees `Content-Length: 5242880` yet receives no 5 MiB body. Did the server handle it wrongly or trigger an update?

*Answer:* No. HEAD returns the metadata of the corresponding GET without sending response content. `Content-Length` may describe the corresponding GET body length.

**Question 6.** OPTIONS returns `Allow: GET, PATCH, DELETE`. A caller lacking delete permission still receives `403` on DELETE. Is there a contradiction?

*Answer:* No. `Allow` advertises methods the resource supports; it does not grant business permissions to the caller.

**Question 7.** Must a safe GET always return identical data across two calls?

*Answer:* No. The resource may be updated by another request between calls. Safety does not promise an immutable snapshot.

**Question 8.** GET uses `If-None-Match` and receives `304 Not Modified`. Is this "writing cache" as a business action requested by the client?

*Answer:* No. Conditional GET supports version checks and representation reuse in caching; the method retains read semantics.

**Question 9.** A link previewer calls GET to fetch a title. The server automatically sends a signup confirmation email from that GET. Who is responsible for fixing this?

*Answer:* The resource/server owner must ensure safe requests do not trigger email-sending actions intended to be deliberately requested by the client. You cannot blame a preview tool for sending GET.

**Question 10.** TRACE is safe, yet the server returns `405`. Does the standard require every API to enable TRACE?

*Answer:* No. Safe does not mean a method is mandatory to support. TRACE is frequently restricted due to sensitive header reflection risks.

**Question 11.** GET is safe, so can a client retry thousands of times without limit on timeout?

*Answer:* No. Retries still cost resources and quota; enforce timeouts, backoff, and respect rate limits. Safety does not guarantee invariant responses.

**Question 12.** A GET carries authentication cookies and reads confidential data. Is it still safe, yet vulnerable to leakage?

*Answer:* Yes. Safety only addresses the state effect requested by the client; it does not replace TLS, authentication, authorization, CORS, or cache policies.

## 16. Key takeaways

**Safe = method semantics do not request a business state change on the server.** It does not mean zero access logs, metrics, cache warming, or internal computation. Under RFC 9110, **GET, HEAD, OPTIONS, and TRACE** are defined as safe. **PUT/DELETE are idempotent yet not safe**; **POST/PATCH are not idempotent by default**. **Safe and cacheable are not synonymous either.**

This property preserves predictability across the entire HTTP ecosystem: browsers, crawlers, link previewers, proxies, caches, monitors, and client retries can perform read actions without accidentally firing business operations. **If a URI uses a query like `?do=delete`, the server is responsible for blocking the write when a safe method is used**, rather than relying on the assumption that "users won't click it by mistake."

When building and testing APIs, start from **request intent and target resource**, then inspect method, status, headers, body, cache/redirects, and network errors. A `200` status does not prove a handler enforces safety; HTTP clients and intermediaries can only rely on safe semantics when servers uphold the standard contract.

### Standards for further reference

- [RFC 9110 — HTTP Semantics, Section 9.2.1 Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): definition of safe, side effects, and responsibility not to place unsafe actions behind safe methods.
- [RFC 9110 — Section 9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): comparing safety and idempotence.
- [RFC 9110 — Section 9.2.3 Methods and Caching](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.3): cacheability of methods.
- [RFC 9110 — Section 9.3 Method Definitions](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3): GET, HEAD, POST, PUT, DELETE, CONNECT, OPTIONS, and TRACE.
- [RFC 9110 — Section 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): interpreting status codes in the request-response journey.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, validation, `Cache-Control`, `Vary`, and caching rules.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): identical HTTP semantics across protocol versions.

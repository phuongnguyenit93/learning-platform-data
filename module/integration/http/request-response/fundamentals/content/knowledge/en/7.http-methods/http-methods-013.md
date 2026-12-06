# Common pitfalls: mutating data with GET and equating POST with creation

Two pervasive mistakes in HTTP API design are **using GET to execute an action that changes business state** and **assuming POST always means creating a new resource**. Both stem from equating HTTP syntax with application function names or an overly simplistic CRUD mapping.

For example, when a client sends `GET /orders/42/cancel`, HTTP specifies that GET carries **resource-reading semantics**; if the server actually cancels the order, that implementation **violates GET's safety**. Conversely, `POST /orders` can create a new order and return `201 Created`, yet `POST /reports/recalculate` can request computation, `POST /payments/42/captures` can submit a processing command, and `POST /search` can simply return query results. Resource creation is **one pattern for using POST**, not its complete definition.

This lesson sits in the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. We trace the entire HTTP request-response journey: URL and method describe intent; request headers, content, and preconditions specify data; the server executes business logic per contract; status, headers, and response body report the outcome; and caching, redirects, content negotiation, HTTP/1.1–HTTP/3, and connection errors shape how clients perceive the operation. The goal is knowing how to **read protocol semantics accurately, design proper endpoints, and spot where an application is misbehaving**, rather than merely memorizing a CRUD table.

After this lesson, you will be able to:

- Prove why **GET must not be used to cancel, delete, confirm payments, or submit write commands**, even when the path/query contains words like `action` or `delete`.
- Distinguish **client-requested state changes** from **operational side effects** such as access logs, metrics, or cache warming.
- Explain why **link scanners, crawlers, previews, prefetching, retries, and caching** turn a write-performing GET into a severe bug.
- Interpret POST accurately as **asking the target resource to process request content per its own semantics**, not defaulting to resource creation.
- Distinguish `200`, `201`, `202`, `204`, and `303` when handling POST; and use `Location` and `Content-Location` properly.
- Model reading, command submission, resource creation, state replacement, and partial updates using GET, POST, PUT, PATCH, and DELETE per contract.
- Analyze retries/duplicates, API-level `Idempotency-Key`, CSRF, CORS, caching, redirects, timeouts, and cURL/Java examples.

## 1. Start from client intent, not from verbs in the URL

In HTTP, the method answers: **what kind of interaction is the client requesting with the target resource?** The URI identifies the resource; headers and content clarify preconditions, representation format, or processing data. A method is not a Java function name, a SQL statement, or a claim about a single fixed endpoint.

| Client request | Usually sensible method | Why? |
|---|---|---|
| "Show me order 42" | **GET** | Reads representation, does not ask to modify order |
| "Tell me the PDF's size" | **HEAD** | Fetches GET response metadata without content |
| "Create an order from the data I'm submitting" | **POST** | `/orders` processes info and may create a new resource |
| "Request cancellation of order 42" | **POST** to an action resource, or suitable **PATCH** | This is a write action requiring its own contract |
| "Set the entire profile representation at this URI to S" | **PUT** | Creates/replaces target state |
| "Apply changes to several attributes" | **PATCH** | Processes agreed patch document |
| "Remove the document at this URI from current functionality" | **DELETE** | Requests removing association at target |
| "Which methods does this endpoint advertise?" | **OPTIONS** | Queries communication options |

A server can implement business-equivalent endpoints with differing resource contracts. For example, order cancellation can be modeled as **creating a cancellation request** (`POST /orders/42/cancellations`) or **transitioning current state via patch** (`PATCH /orders/42`). No rule forces every system to pick the exact same path. Yet **GET must never become a cancellation command simply because the path is named `/cancel`**.

## 2. Mistake number one: modifying business data with GET

Under [RFC 9110, Section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1), **GET is a safe method**: its semantics are essentially read-only. The client neither requests nor expects the origin server to change state as a result of applying a GET request.

Counterexample:

```http
GET /orders/42?operation=cancel HTTP/1.1
Host: shop.example.com

```

If the server interprets `operation=cancel` as "transition order 42 to `CANCELLED`," the handler used GET to execute a business state-changing operation that HTTP clients **cannot be assumed to intentionally request**.

Another counterexample:

```http
GET /accounts/u42/delete HTTP/1.1
Host: api.example.com

```

If it only reads documentation on how to delete an account, GET is valid; if it actually deletes the account, it **violates safe method semantics**. Judge by the **requested/applied effect**, not the path string.

### 2.1. Why does merely changing the status code not fix it?

Suppose the controller executes cancellation and returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"CANCELLED"}
```

or:

```http
HTTP/1.1 204 No Content

```

Whether `200` or `204`, **the write action still happened behind GET**. Status codes only report the processed request outcome; they do not change the nature of the wire method.

### 2.2. Putting an action in the query string is still GET

All of these are GET if the actual method is GET:

```text
GET /users/42?delete=true
GET /orders/42?do=cancel
GET /payments/42?action=capture
GET /emails/send?template=receipt
GET /jobs/42?restart=1
```

RFC 9110 explicitly addresses URIs containing parameters that select an **action**: **the resource owner must ensure that unsafe actions are disabled or rejected when the resource is accessed via a safe method**. Saying "just don't click the link" or "the frontend won't call this GET" is insufficient; **the server must enforce the invariant**.

### 2.3. Real-world consequences of a mutating GET

If GET executes transactions, the following can happen:

- Email/chat link scanners visit the link and accidentally trigger cancellation, confirmation, or unsubscription.
- Search bots or link checkers access the URL without any business intent.
- Browsers run previews/prefetching, preload links, or users refresh/reload pages.
- Caches or proxies serve stale responses so an action expected to run never executes, or revalidation fires an unexpected fresh request.
- HTTP clients auto-retry GET after network failures, causing duplicate side effects.
- Another site directs a victim's browser to navigate/send a read request to a sensitive endpoint; if the backend treats GET as a write command, that opens a CSRF risk.

**Bad GET design can cause both unintended execution and missed execution**: sometimes crawlers fire transactions, and sometimes cached responses prevent GET from reaching the server. Thus, it is far more than a matter of "pretty REST naming."

## 3. Distinguishing operational side effects from client-requested state changes

An opposite misconception claims GET cannot write anything at all, not even access logs. HTTP **does not demand** the server leave physical state completely untouched when serving safe methods.

| What the server does on GET | Usually violates safety? | Analysis |
|---|---|---|
| Writes access logs and request ID | **No** | Internal observability activity |
| Records response-time metrics | **No** | Client did not request a business update |
| Warms cache, stores temporary representation | **No** | Supports serving reads |
| Computes representation across multiple tables | **No** | Builds return data without mutating business resources |
| Updates traffic stats | **No**, if purely non-business-intent telemetry | Not a request to alter product state |
| Marks a message read per user-facing feature | **Problematic** | This may be a business state users care about changing |
| Deducts inventory count | **Wrong** | GET executed a write transaction |
| Sends payment confirmation email | **Wrong** | Business command triggered by read request |
| Unsubscribes merely by visiting link | **Wrong** | Link crawlers can send GET |
| Launches expensive business job on every page view | **Problematic** if job is a requested/identifiable business action | Separate command submission from status reading |

Subtle point: a GET can consume CPU, write logs, or incur infrastructure cost as the server operates; **safe does not mean "zero resource cost,"** nor does it guarantee zero unintended side effects. Yet when a state change **is the business feature the endpoint is designed for the client to trigger**, that is no longer a read query fit for GET.

### 3.1. A tricky boundary: "reading a message" vs. "marking as read"

Applications often want `readAt` updated when a user views a message. If **`GET /messages/123` implicitly modifies `readAt`**, it attaches a user-visible state transition onto a read method.

A cleaner separation:

```text
GET  /messages/123
    → read content and current state

POST /messages/123/read-receipts
    → submit intent to mark as read

GET  /messages/123
    → observe updated state
```

Or an API might use PATCH on a user-state resource with appropriate schema and preconditions. **Not every write inside GET is an error**, yet **writes intentionally requested by the client must be modeled explicitly with an appropriate method**.

## 4. Why do crawlers, previews, and browser prefetching make GET bugs dangerous?

HTTP defines GET as safe specifically so user agents can issue read requests **without asking the user for confirmation every time**.

```mermaid
sequenceDiagram
    participant U as User
    participant M as Email/chat app
    participant B as Link scanner
    participant S as Origin server
    U->>M: Receives notification with link /orders/42/cancel
    M->>B: Check link / generate preview
    B->>S: GET /orders/42/cancel
    Note over S: Flawed handler: cancels order on GET
    S-->>B: 200 OK
    Note over U: Order may already be cancelled before user clicks
```

Not every scanner follows every link and not every browser prefetches every page. Yet **the mere reasonable possibility that GET can be issued automatically is enough reason for servers to uphold safe semantics**.

### 4.1. How should an "account deletion" link in email work?

Wrong:

```text
Email contains link:
https://app.example.com/users/me/delete?token=...
→ GET visiting URL = immediate deletion
```

Safer pattern:

1. The GET link opens an **informational and confirmation request page**, causing no business changes.
2. The user performs an explicit action, such as clicking a **Confirm Deletion** button.
3. The browser sends **POST** to an action endpoint, or DELETE via JavaScript per contract.
4. The server validates authentication, permissions, CSRF token (when needed), resource state, and confirmation/extra preconditions.
5. The response distinguishes synchronous completion from asynchronous acceptance, then displays the result via GET if appropriate.

**A secret token inside a GET URL does not make GET allowed to delete.** Link scanners can still follow the link and send that token. Tokens can also appear in browser history, logs, or URL shares; enforce appropriate security policies.

### 4.2. Unsubscribe and one-time flows

Email unsubscribe links, signup confirmations, magic login links, or transaction approvals may have specific product requirements. The general principle remains: **a GET request issued by a user agent just to read a link should not silently complete critical state changes**. If a product needs a "one-click" action, use an intentional POST contract conforming to the corresponding ecosystem protocols instead of turning raw GET into a consequential command.

## 5. Caching makes it even clearer why GET is not a business command

GET and HEAD carry standard caching semantics. A cache can serve a stored response **without forwarding a new GET to origin**. If an application uses GET to mark "invoice paid," callers cannot predict whether the handler ever runs.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache/CDN
    participant S as Origin
    C->>K: GET /invoices/42?markPaid=true
    K->>S: GET /invoices/42?markPaid=true
    Note over S: Wrong: updates PAID status on GET
    S-->>K: 200 + Cache-Control: max-age=60
    K-->>C: 200 + representation
    C->>K: GET same URI again
    K-->>C: 200 from cache
    Note over S: Origin may never see the second GET
```

Even though the client receives `200` both times, **the write action may run once, multiple times, or not at all on origin during a specific view**, depending on cache and routing. Never build business workflows assuming GET is guaranteed to hit the backend.

### 5.1. Cache hit differs from a successful transaction

`Cache-Control: max-age=60` is a freshness directive, not a guarantee that a business action runs every time a client views the URL. `ETag` and `304 Not Modified` exist for representation revalidation; they must never trigger payments, emails, or resource state transitions.

To change state, pick an appropriate unsafe method, handle the transaction and response, then **read the new representation via GET** under an appropriate cache policy.

### 5.2. GET can still be cached even with a query string

Do not assume `?do=cancel` prevents caching merely because `?` is present. URIs with queries remain cacheable when HTTP caching conditions are met. Query parameters **do not redefine safe semantics** and create no automatic protection against response reuse.

## 6. Fixing a mutating GET: separating confirmation page from execution command

Suppose an "order cancellation" feature was built as:

```http
GET /orders/42/cancel HTTP/1.1
Host: api.example.com

```

Fixing it requires more than swapping `@GetMapping` to `@PostMapping` on one function. Redefine **resource, method, data, status, permissions, and user experience**.

An illustrative contract:

| Step | Request | Meaning |
|---|---|---|
| View order | `GET /orders/42` | Read order and current status |
| View confirmation page | `GET /orders/42/cancel-confirmation` | Read impact details and cancellation rules |
| Request cancellation | `POST /orders/42/cancellations` | Submit a business cancellation request |
| View result | `GET /orders/42` or `GET /cancellation-jobs/abc` | Read post-operation state |

### 6.1. POST request executing the write operation

```http
POST /orders/42/cancellations HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 31

{"reason":"requested-by-owner"}
```

Server processes per contract:

- Check whether caller has permission to cancel **that exact order and tenant**.
- Check whether order status still permits cancellation.
- Apply transaction or create a cancellation request/job.
- Return appropriate response: `200`, `201`, `202`, `204`, `303`, or an error depending on actual processing.
- Provide an outcome lookup/reconciliation method so clients do not resend commands unchecked.

**POST here does not necessarily create a new order**: it submits a **cancellation command** or creates a cancellation-request resource, depending on design. This illustrates both fixing the GET bug and showing directly that POST is not synonymous with create.

### 6.2. POST/Redirect/GET after completion

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    B->>S: GET /orders/42/cancel-confirmation
    S-->>B: 200 OK + confirmation page
    Note over B: User deliberately clicks Confirm
    B->>S: POST /orders/42/cancellations
    Note over S: Check permissions and run business logic
    S-->>B: 303 See Other, Location: /orders/42
    B->>S: GET /orders/42
    S-->>B: 200 OK + updated order status
```

The **POST/Redirect/GET (PRG)** pattern ensures that refreshing the result page in the browser **sends a read GET**, instead of resubmitting POST. Yet PRG **does not guarantee** protection against double-clicks, timeout-induced POST retries, or parallel requests. Deduplication requires dedicated API or data mechanisms.

### 6.3. When legacy GET links must remain

During migration, the old `GET /orders/42/cancel` endpoint must **stop executing cancellation when called with GET**. It can:

- Return a guidance/confirmation page without mutating state.
- Redirect with `303` or an appropriate redirect to a **read confirmation page**, if safe.
- Return a clear error requiring clients to update to the new contract.

**Never add a new POST endpoint while leaving the old GET silently canceling orders.** Scanners and old bookmarks would continue triggering the original hazard.

## 7. What does POST standardize?

Under [RFC 9110, Section 9.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3), **POST requests that the target resource process the enclosed representation according to the resource's own semantics**. Standard examples include providing a block of data for processing, submitting form info, posting a message, appending data to a resource, or creating a new resource.

Thus, POST is a **target-resource content-processing method**, not a generic SQL INSERT command.

### 7.1. Many POST cases are not simple creation

| Illustrative request | Application intent | Typically appropriate status | Must create a new resource? |
|---|---|---|---|
| `POST /orders` | Submit a new order | `201 Created` | Often yes |
| `POST /orders/42/cancellations` | Request order cancellation processing | `200`, `202`, `204`, or `201` | Does not create a new order |
| `POST /payments/42/captures` | Request payment capture | `200`/`202`/`409` depending on outcome | Not creating a new "payment" by default |
| `POST /calculate` | Compute calculation from body | `200 OK` | Probably not |
| `POST /search` | Process complex query filters | `200 OK` | Probably not |
| `POST /reports/exports` | Start export job | `202 Accepted` or `201 Created` | May create job, file not yet ready |
| `POST /messages` | Accept message into a collection | `201`, `202`, `200` | May create message |
| `POST /forms/contact` | Accept contact form | `200`, `202`, `303` | May simply handle command |
| `POST /carts/42/items` | Request adding item to cart | `200`/`201` | Depends on resource model and contract |

**HTTP does not map URLs to database operations automatically.** A POST can write one or many tables, publish messages, call other services, or simply compute and return output. The target resource and API docs decide.

### 7.2. POST does not require the body to be JSON

A POST may carry:

- `application/json` for JSON APIs.
- `application/x-www-form-urlencoded` for traditional HTML forms.
- `multipart/form-data` for uploading multi-part data/files.
- `text/plain`, `application/octet-stream`, or specialized media types.
- An empty body if the endpoint's meaning **requires no request content** per contract.

For example, `POST /jobs/42/retry` can be defined as a bodyless command, given proper permissions. There is no universal HTTP rule saying **POST must carry a JSON object and respond with `201`**.

### 7.3. Do not equate an endpoint containing "create" with POST

`POST /orders/create` may be an app-defined URI, yet the `/create` segment adds no standard semantics. A collection resource `/orders` with POST is more idiomatic because it expresses "submit representation for collection processing." Still, **HTTP does not mandate plural nouns on every path**, so judge correctness from the contract and method.

## 8. POST processing a calculation: example creating no resource

Suppose a simple calculation endpoint:

```http
POST /calculations/sum HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 32

{"a":12,"b":7,"operation":"sum"}
```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"result":19}
```

The server might simply compute `12 + 7` in memory and return the result. **No new resource is required to be created.** POST can be read/compute-only on a **specific API**, even though HTTP **does not classify POST as safe/idempotent by default**.

### 8.1. Why not use GET for every calculation by default?

If a calculation is genuinely read-only, GET is also a great choice when inputs map naturally into the URI:

```http
GET /calculations/sum?a=12&b=7 HTTP/1.1
Host: api.example.com

```

Yet POST may be chosen per contract to handle complex, overly long, or specialized payloads. **Choosing POST does not prove an INSERT occurred**, and choosing GET is appropriate only if the handler preserves safety.

**Security note:** POST bodies are not encrypted automatically; HTTPS/TLS is still required to protect data in transit. Sensitive data also needs appropriate logging, authorization, and caching policies.

## 9. Asynchronous POST: 202 does not mean already created or finished

Another example not to blindly label "create": a client submits a report export request.

```http
POST /reports/exports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"reportId":"sales-2026-11","format":"csv"}
```

The server simply queues the job:

```http
HTTP/1.1 202 Accepted
Location: /jobs/export-71
Content-Type: application/json

{"jobId":"export-71","state":"QUEUED"}
```

**`202 Accepted` does not guarantee the work finished**, and the job might even fail later. `Location` here is a helpful contract choice for polling job status; **HTTP does not require every `202` to include Location**.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker
    C->>A: POST /reports/exports
    A-->>C: 202 Accepted + Location /jobs/export-71
    A->>W: Enqueue task
    C->>A: GET /jobs/export-71
    A-->>C: 200 + state RUNNING
    W-->>A: Store result or error
    C->>A: GET /jobs/export-71
    A-->>C: 200 + state SUCCEEDED/FAILED
```

If an API creates a **job resource** and wants to express resource creation, `201 Created` can be used in an alternative design, while still separating **job created** from **export finished**. Status must describe the actual HTTP outcome, rather than being inferred from the method name POST.

## 10. POST and codes 200, 201, 202, 204, 303

An overly simplistic rule of thumb is "POST → 201." In reality, statuses reflect **what happened when the server processed the request**, not a rigid table tied to the method.

| Status | When POST may use it | What must not be inferred |
|---|---|---|
| **`200 OK`** | Processed successfully and response carries result representation | That the server definitely created a new resource |
| **`201 Created`** | Created one or more new resources | That only POST can return 201; or that the new resource always lives under collection URI |
| **`202 Accepted`** | Request accepted for processing yet unfinished | That the task will definitely succeed later |
| **`204 No Content`** | Request processed successfully, no content needed | That no state changed |
| **`303 See Other`** | Directs client to read outcome at another URI via GET | That POST became cacheable or idempotent |
| `400 Bad Request` | Request syntax error | That all business errors can only be 400 |
| `401 Unauthorized` | Missing/invalid credentials | That caller is allowed just by adding a body |
| `403 Forbidden` | Server denies permission to execute | That resource does not exist |
| `409 Conflict` | Request conflicts with resource state | That retrying verbatim works without checking state |
| `415 Unsupported Media Type` | Content media type unsupported by server | That any JSON suffices without schema |
| `422 Unprocessable Content` | Request content understood yet instructions unprocessable | That server never read the body |
| `429 Too Many Requests` | Rate limit exceeded | That retrying POST after waiting won't duplicate business effects |
| `500/502/503/504` | Server/gateway/upstream error | That origin never committed the operation |

### 10.1. POST response creating a resource

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 47

{"customerId":"u42","sku":"KB-01","quantity":1}
```

When created successfully:

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123","status":"PENDING"}
```

`Location` identifies the new resource URI in this response. If the client wants to read the order, it can send `GET /orders/123` per access control and cache policy. **This is one creation case for POST, not POST's sole definition.**

### 10.2. POST response completed without creating a new resource

```http
HTTP/1.1 204 No Content

```

For example, a business command succeeded with no result info to return. `204` carries no response content, so the client **must not try parsing a JSON body**. If result details are needed, `200` with a body is more appropriate.

### 10.3. POST response redirecting to a result page

```http
HTTP/1.1 303 See Other
Location: /orders/123

```

`303` directs the client to retrieve the outcome URI using GET, commonly in browsers after form submission. It does not imply GET is allowed to re-execute order creation. The post-redirect GET **only reads state**.

## 11. Location and Content-Location are not the same header

When POST creates a resource:

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123"}
```

**`Location`** normally points to the created resource (in `201`) or redirect target (in `3xx`). **`Content-Location`**, when sent, identifies the URI of the representation in the response and plays a distinct role in caching rules.

An example of POST's caching exception:

```http
POST /reports/summary HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"recalculate":true}
```

If the server genuinely returns the current representation of **the exact target URI**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /reports/summary
Cache-Control: public, max-age=60

{"period":"2026-11","total":42}
```

Under RFC 9110, a POST response with **explicit freshness information** and **`Content-Location` matching the target URI** may serve as a representation for **subsequent GET/HEAD** if remaining caching rules are satisfied. **It cannot automatically answer a second POST** and creates no idempotency for processing.

When a response depends arbitrarily on the POST body such that it cannot be treated as a stable representation of the target URI, do not use `Content-Location`/caching this way. **HTTP does not permit arbitrarily swapping a body-dependent response for a GET representation at the same URI.**

## 12. Safe, idempotent, and cacheable: why do these two mistakes often appear together?

An API using GET to alter state breaks **safe/idempotent/cacheable** expectations. An API treating POST as "create" misses POST's broader processing capabilities, and sometimes tries to auto-retry every POST like PUT.

| Method | Safe? | Idempotent by method? | Response cacheability |
|---|---|---|---|
| **GET** | **Yes** | **Yes** | Possible per HTTP caching rules |
| **HEAD** | **Yes** | **Yes** | Possible, no response content |
| **POST** | No | **Not by default** | Special conditions with freshness and `Content-Location` |
| **PUT** | No | **Yes** | Not cacheable |
| **PATCH** | No | **Not by default** | Exception under RFC 5789 |
| **DELETE** | No | **Yes** | Not cacheable |
| **OPTIONS** | Yes | Yes | Not cacheable under HTTP Semantics |
| **TRACE** | Yes | Yes | Not cacheable |
| **CONNECT** | No | Not by default | Not cacheable |

### 12.1. Safe does not mean "no logging"

GET is safe regarding **the effect requested by the client**. Servers can log or warm caches as operational side effects. Yet using GET to create orders, transfer money, or cancel orders is a design bug.

### 12.2. Idempotent does not mean identical responses

PUT with the same representation may return `201` first and `204` next. DELETE may return `204` first and `404` next. Both methods remain idempotent in their intended effect. **Never treat POST as idempotent merely because it sends the same JSON body**; depending on the resource, each POST can create a separate transaction.

### 12.3. Cacheable is not synonymous with safe

OPTIONS and TRACE are safe yet uncacheable under HTTP Semantics. POST is unsafe yet has the caching exception noted earlier. HTTP caching and browser preflight caching are also distinct mechanisms: `Access-Control-Max-Age` does not make regular OPTIONS responses cacheable.

## 13. Choosing POST, PUT, PATCH, or DELETE instead of a mutating GET

There is no rule saying "everything other than GET must be POST." Choose based on resource modification intent.

| Intent | Potentially suitable design | What to check |
|---|---|---|
| Submit data to create a resource under a collection | `POST /orders` | `201`, `Location`, duplicate requests |
| Create/replace state at a client-chosen URI | `PUT /profiles/u42` | Full representation, `If-Match` or create-only |
| Apply formatted change set | `PATCH /profiles/u42` | Media type, atomicity, concurrency |
| Remove resource association at URI | `DELETE /documents/42` | Hard/soft delete/cascade per contract |
| Request canceling an order while keeping history | `POST /orders/42/cancellations` | Cancellation contract and permissions |
| Send payment capture command | `POST /payments/42/captures` | Transaction reconciliation, idempotency key |
| Record state change via patch document | `PATCH /orders/42` | Cases where business permits direct state patching |
| Create report regeneration job | `POST /reports/exports` | `202`, polling, and job status |

**Canceling an order is not automatically equivalent to DELETEing the order.** If the order must remain queryable for reconciliation, history, or reporting, a cancellation-request resource or state patch makes far more sense. HTTP DELETE requests removing the target resource's association with its current functionality; **it does not define business cancellation**.

### 13.1. Why does PUT differ from POST?

`PUT /profiles/u42` sets resource state at the target URI per the sent representation. Meanwhile, `POST /profiles` asks the collection or target resource to process request content; the server may decide to assign a new URI.

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

PUT can create or replace state at `/profiles/u42` if permitted, not merely "update." PUT is **idempotent** by method semantics. Using PUT to "increment by 1" on every call creates cumulative effects incompatible with those semantics.

### 13.2. Not every JSON can merge with PATCH

`PATCH /profiles/u42` uses a patch document matching an agreed media type, e.g., JSON Patch:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"replace","path":"/displayName","value":"Linh"}]
```

JSON Merge Patch uses `application/merge-patch+json` and its own rules (`null` can mean delete property). **Never set `Content-Type: application/json-patch+json` while sending a Merge Patch object**. RFC 5789 requires atomic PATCH application: either all changes succeed or no partial update remains.

## 14. POST is not idempotent by default: duplicates and timeouts

Another bug from "POST just creates" thinking: developers often assume a client sends POST once, the server creates one resource, and on timeout "it probably wasn't created." In distributed systems, **a request may have committed while the response was lost**.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Origin
    C->>G: POST /orders (payload X)
    G->>S: Forward POST request
    Note over S: Order 123 committed successfully
    S--xG: Response lost
    G-->>C: 504 Gateway Timeout
    Note over C: Unclear whether origin created it
    C->>G: POST /orders again, payload X
    G->>S: Forward POST again
    Note over S: May create order 124
```

`504` may be returned by a gateway when upstream exceeds a deadline; it **does not prove origin failed to commit**. A timeout before the client receives a response is also not an HTTP status returned by origin.

### 14.1. Idempotency keys are an API-layer contract

Some APIs allow clients to send a unique key for **a single business intent**:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: checkout-42-abc
Content-Length: 47

{"customerId":"u42","sku":"KB-01","quantity":1}
```

When properly implemented, the server:

1. Scopes the key appropriately by caller/tenant or operation.
2. Checks whether the key was already used and whether the payload fingerprint matches.
3. Records processing status/outcome and executes the business operation consistently.
4. On repeated requests with the same intent, returns the stored result or processing status per the **API contract**.
5. If the key matches yet the payload differs, rejects it rather than mixing two operations.
6. Defines TTL, concurrent in-flight request handling, and error replay rules.

**This is not automatic across all HTTP servers.** Adding an `Idempotency-Key` header has no effect unless the API advertises and implements support. Idempotency keys also do not replace transactions, permission checks, or CSRF defenses.

### 14.2. POST/Redirect/GET does not prevent double submits on its own

After a successful POST, the server can return `303 See Other` so the browser uses GET to read the result page. This prevents refreshing the confirmation page from resubmitting POST. However, **two rapid clicks, concurrent requests, or retries after losing a response before `303` can still create duplicate commands**. Important workflows need dedicated idempotency/unique constraints/reconciliation.

### 14.3. Must search POSTs always require idempotency keys?

No. A read-only `POST /search` may carry low duplication risk; the contract may permit retries in certain cases. Yet POST **is not guaranteed idempotent by HTTP**, so clients need to know whether a specific endpoint permits retries. Never assume from any POST that "it creates a new record" or "it can be retried under GET rules."

## 15. Content-Type, Accept, and request bodies do not dictate the method

`Content-Type` describes the media type of the **request content being sent**. `Accept` expresses the representation type the client prefers in the **response**. They are not business function names.

| Field | Example | Effect |
|---|---|---|
| Request `Content-Type` | `application/json` | Outgoing body is JSON |
| Request `Accept` | `application/json` | Client wants JSON response if present |
| Response `Content-Type` | `application/problem+json` | Response body is JSON problem details if API uses it |
| Request `Accept-Language` | `vi, en;q=0.8` | Response language preference |
| Response `Vary` | `Accept-Language` | Header influencing representation selection |
| Request `If-Match` | `"profile-v7"` | Apply operation only if current strong ETag matches |

A POST can use `multipart/form-data` for uploads, `application/x-www-form-urlencoded` for forms, or a custom media type for submitted data. **There is no rule that POST must be JSON and must return a new resource.**

### 15.1. A GET body does not legalize a write command

GET request content **has no HTTP-defined general semantics**. Never use:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"action":"cancel"}
```

to "keep GET for convenient caching" while requesting cancellation in the body. Clients, proxies, and servers may ignore or reject GET bodies; such requests also introduce framing/request-smuggling hazards when components parse them differently. **GET remains safe by standard intent**, never becoming POST just because a body holds JSON.

### 15.2. POST can carry no body

```http
POST /jobs/42/retry HTTP/1.1
Host: api.example.com
Content-Length: 0

```

If the application contract defines submitting a retry command for job 42 without a payload, POST can be valid with an empty body. **Never force every POST to carry JSON solely from the method**; check the schema/resource contract.

### 15.3. Mismatched media types may return 415

If an API expects JSON Patch and receives `Content-Type: application/xml`, it can return `415 Unsupported Media Type`. If the media type is valid yet the patch cannot be applied semantically, `422 Unprocessable Content` or another contract status may apply. **Statuses must reflect the real cause**, rather than lumping every failure into "POST wrong because it didn't create."

## 16. Redirects: 303, 307, and 308 change how the client proceeds

After a write operation, client redirect handling must match the status:

| Status | Key semantics | Effect on method when following redirect |
|---|---|---|
| `301 Moved Permanently` | URI moved permanently | Historical exception converting POST to GET in some clients |
| `302 Found` | Temporary redirect | Historical POST → GET behavior in some clients |
| **`303 See Other`** | Directs client to read outcome from another URI | Typically uses GET for the result URI |
| **`307 Temporary Redirect`** | Temporary redirect preserving method | **Never converts POST/PUT/PATCH/DELETE to GET** |
| **`308 Permanent Redirect`** | Permanent redirect preserving method | **Never changes method** |

When a client POSTs a form and the server wants to show the outcome, `303` is typically appropriate. **If a client auto-follows `307` after POST, the POST body can be resent to the new URI**; verify target, credentials, and contract to avoid sending writes to untrusted hosts.

The post-redirect GET must also remain safe: a result URI `GET /orders/123` **must never repeat order creation/cancellation**.

## 17. Cache invalidation after POST and why GET must not depend on side effects

Under RFC 9111, when a cache observes a **non-error response** for an unsafe method like POST/PUT/PATCH/DELETE, it must invalidate stored responses associated with the target URI per rules. Yet a cache **cannot know** about writes taking another path it did not see.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /orders/42
    K->>O: GET /orders/42
    O-->>K: 200 + ETag "v7" + old body
    K-->>C: 200 + old body
    C->>O: POST /orders/42/cancellations (bypasses cache)
    O-->>C: 204 No Content
    C->>K: GET /orders/42
    K-->>C: May still serve v7 body if cache not invalidated
```

**POST is the right write command in this example, yet the system still needs cache synchronization design.** If POST bypasses the CDN, the CDN may require an explicit purge. If multiple URIs reflect the same order (e.g., list and summary pages), default target-URI invalidation alone will not refresh every representation.

### 17.1. GET returning 304 does not mean no writes occurred anywhere

GET with `If-None-Match` receiving `304 Not Modified` means the representation matches the validator under request conditions; the response has no body. It **does not prove** no subsystem changed state. Know which representation a validator binds to, which cache path is used, and which business effects actually occur.

### 17.2. Cacheability and safety are not the same thing

- GET/HEAD have caching semantics, yet `Cache-Control: no-store` can forbid storing a specific response.
- POST is unsafe yet has the limited caching case shown earlier.
- PUT/DELETE are idempotent yet uncacheable in their responses.
- OPTIONS is safe yet uncacheable under HTTP Semantics; browser CORS preflight caching is a separate mechanism.

## 18. Security: CSRF, CORS, and authorization when turning mutating GET into writes

One of the deadliest consequences of side-effecting GETs is **CSRF**. Browsers can be navigated to URLs or triggered to send read requests in many ways without malicious pages reading the response. If the server transfers money or deletes accounts on a GET carrying user cookies, the risk is severe.

Defensive principles:

1. **Never execute unsafe business actions on GET/HEAD/OPTIONS/TRACE**. This is a critical method boundary.
2. **Use appropriate unsafe methods** for creating/editing/deleting/commanding, then enforce authentication/authorization.
3. **Defend against CSRF** on apps relying on cookies and automatically attached credentials: CSRF tokens, Origin/Referer checks, SameSite cookies, and other threat-model controls.
4. **Never treat CORS as CSRF protection**. CORS primarily governs cross-origin script access to responses and certain preflighted requests; it does not block top-level navigations or simple HTML form submissions.
5. **Authorize on the actual resource**, not just "user is logged in": User A must not cancel/delete User B's resources.
6. **Never put tokens or sensitive data** in URLs/queries; URLs leak into history, analytics, and intermediary logs.
7. **Constrain redirects and origins** before forwarding credentials or sensitive bodies to another URI.
8. **Reconcile transactions** when responses are lost; never retry financially impactful POSTs just because the browser threw an error.
9. **Never use GET with a secret token to "skip CSRF"** if that GET still performs a business mutation; scanners/link previews can still trigger it.

### 18.1. CORS preflight is not proof the API accepted POST

A browser sending a cross-origin `POST` with `Content-Type: application/json` or an `Authorization` header may send an **OPTIONS preflight** before the real request. A `204` preflight with `Access-Control-Allow-*` headers only confirms part of cross-origin policy; **it does not prove the actual POST ran or passed authorization**.

If preflight fails, the actual request normally never went out. If the actual request went out yet its response lacked valid CORS headers, JavaScript errors even though the server processed POST; for critical transactions, **reconcile before retrying**.

## 19. Java/Spring framework: counterexample code and how to fix it

### 19.1. Antipattern: GET canceling an order

```java
// COUNTEREXAMPLE: do not use in real APIs.
@RestController
class BadOrderController {
    private final OrderService orders;

    BadOrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/orders/{id}/cancel")
    public String cancel(@PathVariable String id) {
        orders.cancel(id); // Write operation placed behind GET.
        return "cancelled";
    }
}
```

The framework accepts and runs the request, yet **the handler violates the GET contract**. Changing the return type to `ResponseEntity<Void>` or switching status to `204` fixes nothing while `orders.cancel(id)` still executes on GET.

### 19.2. Redesign: GET reads only, POST submits command

```java
// Illustrative Spring MVC routing example; omits imports and detailed security.
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderView> get(@PathVariable String id) {
        OrderView view = orders.findVisibleOrder(id);
        return ResponseEntity.ok(view);
    }

    @PostMapping("/{id}/cancellations")
    public ResponseEntity<Void> requestCancellation(
            @PathVariable String id,
            @RequestBody CancellationRequest input) {

        // Service must check caller/tenant, state, and deduplication.
        CancellationResult result = orders.requestCancellation(id, input);
        return ResponseEntity
                .accepted()
                .location(URI.create("/jobs/" + result.jobId()))
                .build();
    }
}
```

**Assumption in example:** `orders.requestCancellation(...)` only **accepts the request** and returns a job ID; hence `202 Accepted` with `Location` fits. If the service **completes cancellation synchronously**, adjust status/representation to match the real outcome rather than always returning `202`. The snippet omits imports, DTO definitions, and security annotations to spotlight the method boundary.

### 19.3. Splitting routes is not enough: server behavior must also change

During migration, verify:

- The legacy `GET /orders/{id}/cancel` no longer invokes `orders.cancel(...)`.
- UI links/buttons no longer send GET to mutate state.
- The new POST enforces authentication, authorization, CSRF where needed, and validation.
- Jobs/operations prevent duplicates on retry.
- Emails are not sent multiple times for two requests with identical intent.
- Caches/CDNs are invalidated or configured with suitable TTLs/purges.
- API docs, client SDKs, and legacy integrations are updated.

### 19.4. Method override does not turn wire POST into GET

Traditional HTML forms mainly support GET/POST. Frameworks may offer conventions like `_method=DELETE` or method-override headers for internal routing. When the wire-level request is POST, intermediaries observe **POST** unless explicitly configured to recognize overrides. Design caching, logging, and security accordingly rather than assuming every network layer sees the same method as your framework annotation.

## 20. Designing tests to catch side-effecting GETs

Asserting `200` is insufficient; verify **business state before and after the request**.

A contract/integration testing matrix:

| Case | Request | Expectation |
|---|---|---|
| Read order | `GET /orders/42` | Accurate representation, order status unchanged |
| Access legacy link | `GET /orders/42/cancel` | Does not invoke cancellation logic; shows confirmation page or safe error |
| HEAD metadata | `HEAD /orders/42` | Leaves state unchanged; no response content |
| Query capability | `OPTIONS /orders/42` | Does not cancel/edit; returns metadata if supported |
| Submit cancellation request | `POST /orders/42/cancellations` | Enforces permissions, transaction, accurate status |
| Two POSTs with same operation key | Two POSTs sharing key/payload | Deduplication matches contract |
| Two POSTs without key | Two identical POSTs | Do not assume server deduplicated; policy must be explicit |
| POST timeout after commit | Simulate response loss | Client reconciles before retrying |
| Another user cancels order | POST with unauthorized caller | `403`/`404` per policy, order unchanged |
| Wrong media type | JSON POST endpoint receives XML | Error like `415` per contract |
| Cached GET | Repeated GET while cache fresh | No business action depends on origin hit count |

### 20.1. Testing that writes no longer sit behind GET

Pseudocode for tests (framework-dependent):

```text
given order 42 has status PENDING

when GET /orders/42/cancel
then no call to cancelOrder(...)
and order 42 still has status PENDING
and response is informational or rejects the unsafe action

when POST /orders/42/cancellations with authorized caller
then validate request and start/perform the cancellation according to contract
and return the correct status (202 if queued, 204 if completed with no body)
```

**Checking that GET leaves DB untouched is insufficient if GET publishes broker events or calls a payment API.** Assert across all business-meaningful side effects like messages, emails, charges, or job scheduling. Conversely, **do not fail tests simply because access logs or metrics incremented**, as those are valid operational side effects.

## 21. Hands-on cURL: observing real methods and statuses

Domains `api.example.com`/`app.example.com` illustrate syntax only; live endpoints are not implied. **Never send POST/DELETE/PATCH to live systems without authorization and a test environment.**

### 21.1. GET reading order state only

```bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.com/orders/42'
```

Inspect status, `Content-Type`, `ETag`, `Cache-Control`, and body. **Never run a destructive GET just to test whether the server has a bug.**

### 21.2. POST a cancellation request per contract

```bash
curl -i -X POST \
  'https://api.example.com/orders/42/cancellations' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"reason":"requested-by-owner"}'
```

If `202`, track the job per contract. If `409`, inspect order status; if `415`, inspect request media type. **POST is not required to return `201`.**

### 21.3. Computation POST creating no resource

```bash
curl -i -X POST \
  'https://api.example.com/calculations/sum' \
  -H 'Content-Type: application/json' \
  --data-binary '{"a":12,"b":7,"operation":"sum"}'
```

A `200 OK` with `{"result":19}` can be completely valid. Never infer from POST alone that the server must create a resource.

### 21.4. OPTIONS and HEAD for discovery/reading metadata

```bash
curl -i -X OPTIONS 'https://api.example.com/orders/42'
curl -I 'https://api.example.com/orders/42'
```

OPTIONS may return `Allow`, yet **grants no permission to act**. `curl -I` sends HEAD, not a body-bearing GET. `curl -i` prints headers alongside body if present, yet **does not change the method**.

### 21.5. Observing redirects, timeouts, and preflights

```bash
curl -v -i --max-time 10 \
  'https://api.example.com/orders/42'

# Simulate CORS preflight in a lab
curl -i -X OPTIONS \
  'https://api.example.com/orders/42/cancellations' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
```

cURL **does not enforce CORS like a browser**, so simulated preflight output only reveals headers; to test browser behavior, inspect the Network panel and real requests. `--max-time` expiring does not prove whether the server processed POST.

In Windows PowerShell 5.1, invoke `curl.exe` when you need real cURL instead of the `curl` alias. `\` line continuations follow Unix shell syntax; in PowerShell, write commands on one line.

## 22. Java HttpClient (Java 11+): GET reads, POST processes per contract

Java `java.net.http.HttpClient` makes wire methods explicit: `.GET()` reads a representation, `.POST(...)` submits request content for target processing. The example uses hypothetical URIs and demonstrates **not blindly retrying POST**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class GetVsPostExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI readUri = URI.create("https://api.example.com/orders/42");

        HttpRequest read = HttpRequest.newBuilder()
                .uri(readUri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> order = client.send(
                read,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("GET status: " + order.statusCode());
        System.out.println("GET body: " + order.body());

        // Send POST only after user explicitly requests cancellation.
        String json = "{\"reason\":\"requested-by-owner\"}";
        HttpRequest cancel = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.com/orders/42/cancellations"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    cancel,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            int status = response.statusCode();
            if (status == 202) {
                System.out.println("Command accepted, job tracking needed.");
                response.headers().firstValue("Location")
                        .ifPresent(uri -> System.out.println("Job: " + uri));
            } else if (status == 200 || status == 204) {
                System.out.println("Processed per API contract.");
            } else if (status == 201) {
                System.out.println("Server reported a resource was created.");
            } else if (status == 409) {
                System.out.println("State conflict, reconciliation required.");
            } else {
                System.out.println("HTTP status: " + status);
            }
        } catch (IOException ex) {
            System.out.println(
                    "Unclear if POST committed; reconcile before retrying.");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            System.out.println("Task interrupted; verify state first.");
        }
    }
}
```

Key takeaways:

- **GET** returns order state; the server must never cancel the order merely because the client read it.
- **POST** submits intent to process cancellation; outcome need not be `201 Created`.
- **`Redirect.NEVER`** avoids silently forwarding to another URI when inspecting statuses.
- **`202`** means accepted, not confirming job completion.
- **`204`** has no content; avoid parsing a JSON body when none exists.
- **`IOException`** after POST can happen even when the server committed, so never auto-retry unconditionally.
- This is a protocol example and omits production credentials, authorization, CSRF, validation, and deduplication.

### 22.1. A Java method named `create` does not turn GET into POST

In Java client code, `createOrder()` is just an internal function name; if it builds `HttpRequest.GET()`, the wire request is still GET. Likewise, a server controller method named `getOrder()` annotated with `@PostMapping` receives POST. **Evaluate the real wire method sent/received, never guessing from function or class names.**

## 23. Symptom and resolution table

| Symptom | Misconception / root cause | Resolution |
|---|---|---|
| Link preview bot cancels order | Business side effect inside GET | GET shows confirmation only; POST/PATCH executes real mutation |
| GET `?delete=true` deletes resource | Query used to bypass safety | Block unsafe actions under GET at server |
| Repeated GET hits handler inconsistently | Cache or prefetch/connection alters path | Remove write logic from behind GET |
| HEAD checks resource yet marks it read | HEAD used like a write command | Keep HEAD strictly metadata-only |
| Computation POST returning `200` treated as error by client | Assuming POST always returns `201` | Read contract and task-appropriate status |
| Job-creating POST returns `202`, UI claims complete | Confusing accepted with completed | Poll job/status or handle callback per contract |
| Empty-body POST rejected solely for lacking JSON | Framework enforces wrong schema | Check whether resource actually needs content |
| POST retry after timeout creates two orders | POST not idempotent by default | Idempotency key / reconciliation / unique constraints |
| `204` passed to JSON parser throws exception | `204 No Content` has no body | Branch on status before parsing |
| POST returns `409` and client keeps retrying verbatim | Unresolved business conflict | Read error details and updated state |
| Cookie-authenticated GET mutates payments | Unsafe GET design, CSRF exposure | Move to unsafe method and enforce permissions/CSRF |
| CORS preflight `204`, actual POST `401` | Confusing preflight with authorization | Authenticate and authorize actual request |
| Using `PUT /counter/increment` to add 1 | PUT used as cumulative command | POST command or PUT target state |
| Using PATCH body with wrong media type | Confusing JSON Patch and Merge Patch | Match `Content-Type` and schema |
| DELETE `204` yet backups retain data | Thinking DELETE physically erases everywhere | Check retention/soft-delete contract |
| POST `201` with Location cached like arbitrary GET | Confusing `Location` with `Content-Location` | Apply caching rules accurately |
| `502/504` after POST assumed uncommitted | Conflating gateway with origin | Reconcile operation before retrying |
| Origin writes succeed yet GET still serves stale data | Cache not invalidated | Check TTL/CDN/purge and write path |
| `307` redirect sends POST to unintended URI | Auto-follow preserves method/body | Check `Location`, origin, and credentials |
| Tests only assert GET returns 200 | Not checking side effects | Assert business state stays unchanged |

### 23.1. Layer-by-layer diagnostic checklist

1. **Real wire method:** GET or POST? Is there framework override or proxy rewrite?
2. **URI and query:** Does the endpoint have `?do=delete`, `/cancel`, or an action resource?
3. **Business intent:** Does the client want to read, submit a command, create a resource, or set state?
4. **Server effects:** Are there SQL updates, events, emails, jobs, payments, or resource state changes?
5. **Status:** Do `200`, `201`, `202`, `204`, `303`, `409`, `412`, `415`, `422` match the outcome?
6. **Headers and body:** Are `Content-Type`, `Accept`, `Location`, `Content-Location`, and `ETag` interpreted accurately?
7. **Cache/redirects:** Did origin receive the request or did a cache serve it? Did a redirect change URI/method?
8. **Permissions and security:** Is caller authenticated, authorized, protected against CSRF, and configured cleanly for CORS?
9. **Connection errors:** Was an HTTP response received, or only timeout/DNS/TLS? Could POST have committed?
10. **Retry/reconciliation:** Does the server implement deduplication and an operation-status lookup?
11. **Regression tests:** Legacy GET endpoint no longer writes, UI uses new method, proxy/CDN updated properly.
12. **Contract documentation:** Are behaviors not specified by RFCs clearly documented?

## 24. Self-check exercises

**Question 1.** `GET /orders/42/cancel` returns `200 OK` and cancels the order. Can you conclude this GET complies with the standard because the response succeeded?

*Answer:* No. GET is standardized as safe; canceling an order is a business state change. A `200` status cannot fix a flawed design.

**Question 2.** `GET /orders/42` writes access logs and metrics. Must it be switched to POST?

*Answer:* No. Operational logging/metrics do not violate safety. If GET only asks to read the resource, keeping GET is right.

**Question 3.** Because the path has `?delete=true`, may the server execute deletion on GET?

*Answer:* No. Query parameters do not alter GET semantics. The server must disable or reject unsafe operations accessed via safe methods.

**Question 4.** Why can an email link scanner turn an account-deleting GET into a critical bug?

*Answer:* Link scanners/previewers can send GET to inspect links before the user intends to delete. GET must be safe to avoid unintended actions.

**Question 5.** `POST /search` only reads and returns results. Must it create a new resource and return `201`?

*Answer:* No. POST asks the target resource to process content per contract. It can return `200 OK` with search results without creating a new resource.

**Question 6.** `POST /reports/exports` returns `202 Accepted`. Can you announce the export file is ready?

*Answer:* No. `202` only states the request was accepted for processing; track the job per contract.

**Question 7.** `POST /orders` creates an order and returns `201` + `Location: /orders/123`. Does that mean every other POST must return `Location`?

*Answer:* No. `201` applies when a resource is created; POSTs executing other tasks can return other statuses without `Location`.

**Question 8.** After `303 See Other` from POST, the browser GETs `/orders/123`. Should GET create another order?

*Answer:* No. GET should only read the result resource. That is the core principle of POST/Redirect/GET.

**Question 9.** `POST /orders` times out after origin commits. Is resending the exact same request guaranteed safe?

*Answer:* No. POST is not idempotent by default; the second request can create a duplicate order. Use a server-supported idempotency key or reconcile.

**Question 10.** Does adding an `Idempotency-Key` header to a POST against a server unaware of that header prevent duplicates?

*Answer:* No. Keys work only when the server stores and matches keys per contract.

**Question 11.** `POST /calculations/sum` returns `200` and `{"result":19}`. Is this wrong because POST created no resource?

*Answer:* No. Computing and returning a result fits POST semantics cleanly.

**Question 12.** `HEAD /messages/42` returns no body yet silently marks the message as read. Is that safe?

*Answer:* Improper if that is a client-initiated business state change. HEAD is safe and only requests metadata corresponding to GET.

**Question 13.** A `POST /jobs/42/retry` request has no body. Does that violate POST?

*Answer:* Not automatically. POST may omit request content if the resource contract defines a payloadless command.

**Question 14.** Does a read-only computation POST cause HTTP to define POST as safe?

*Answer:* No. A specific endpoint may be read-only, yet HTTP never classifies POST in the default safe set.

**Question 15.** Does POST with `Content-Type: application/json` imply the server must INSERT a row?

*Answer:* No. `Content-Type` describes body format, whereas the target resource defines how to process it.

**Question 16.** An API uses DELETE to cancel an order yet needs to keep the order resource for history. Must it use DELETE?

*Answer:* No. If the order remains an active historical resource and merely changes status, a cancellation-request POST or suitable PATCH may be clearer. DELETE is not synonymous with "cancel" across all domains.

**Question 17.** Can repeating the same PUT request create a resource the first time and update it the second time?

*Answer:* Yes. PUT can create or replace at the target URI; idempotency concerns the intended effect, without requiring identical statuses.

**Question 18.** A GET is served by a CDN without reaching origin. If an app placed business side effects inside the GET handler, what happens?

*Answer:* The handler may not run on cache hits. That is yet another reason never to place write commands behind GET.

**Question 19.** A browser cross-origin POST hits a CORS error after the server committed. Should you retry POST immediately?

*Answer:* No. CORS can block script access to the response even though the request executed. Reconcile business state before retrying.

**Question 20.** A server receives POST with a JSON body yet returns `204 No Content`. Should the client parse a JSON body?

*Answer:* No. `204` has no response content; request body and response body are independent directions.

## 25. Key takeaways

**Mistake 1: Mutating business data with GET.** GET/HEAD are defined by HTTP as safe. Access logs, metrics, and cache warming do not make GET invalid; however, canceling orders, charging payments, deleting accounts, or submitting writes via GET violates semantics. Browsers, scanners, crawlers, prefetching, retries, and caching can trigger those effects unintentionally or skip them when expected. **Keep GET for reads; use appropriate unsafe methods for writes and enforce authentication, authorization, and CSRF/concurrency controls as needed.**

**Mistake 2: Equating POST with creation.** POST asks the target resource to process content according to application semantics. A POST can create a resource (`201`), return a processing result (`200`), accept an async job (`202`), complete without a body (`204`), or send the client to GET an outcome (`303`). **Never impose a universal rule that "POST must carry JSON and return 201" across all endpoints.**

When integrating, inspect **URI + method + headers + body + status**, distinguish `Location` from `Content-Location`, check cache invalidation and redirects, and reconcile before retrying side-effecting POST/PATCH requests. HTTP methods define **communication intent**; resources and API contracts define **specific business logic**; servers must enforce both consistently so clients, proxies, and browsers never misinterpret an action.

### Standards for further reference

- [RFC 9110 — HTTP Semantics, Section 9.2.1 Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): safety semantics, side effects, and duty to block URI actions on safe methods.
- [RFC 9110 — Section 9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): effects of repeated requests and auto-retry bounds.
- [RFC 9110 — Section 9.3.1 GET](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.1) and [Section 9.3.3 POST](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3): purpose of both methods.
- [RFC 9110 — Section 9.3.4 PUT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4) and [Section 9.3.5 DELETE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.5): state replacement and removing resource associations.
- [RFC 9110 — Section 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `201`, `202`, `204`, `303`, and error codes.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): GET/HEAD caching and invalidation after unsafe methods.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html), and [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): partial updates via patch documents.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): identical method semantics across protocol versions.
- [Fetch Standard — CORS](https://fetch.spec.whatwg.org/): preflight, CORS policies, and browser request constraints.

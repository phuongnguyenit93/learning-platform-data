# DELETE: requesting removal of the target resource association and its semantic bounds

In HTTP, **`DELETE` requests that the origin server remove the association between the resource identified by the target URI and its current functionality**. That phrasing matters far more than the common shorthand "delete a row in the database." DELETE describes **what the client wants to happen at the target URI**; HTTP does not dictate how physical data, backups, version history, or related resources must disappear.

For example, a client sends `DELETE /documents/guide-v2` to request that the document no longer be served as the current resource at that URI. The server might remove the route mapping, move the document to archival storage, mark it soft-deleted, delete database records, free files, or apply another policy. HTTP only standardizes request and response semantics; **storage mechanisms and retention policies** are the responsibility of the origin server and application contract.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. We will place DELETE within the entire HTTP request-response lifecycle: URL points to the resource, method expresses intent, request headers carry preconditions and client capabilities, the server checks permissions/state and returns a status code, response headers, and optionally a response body. Caching, redirects, content negotiation, HTTP versions, and connection errors all affect how the client observes deletion.

After this lesson, you will be able to:

- Explain the **accurate and bounded** semantics of DELETE under RFC 9110.
- Distinguish removing a URI association from physical deletion, soft deletion, audit logging, and effects on related resources.
- Analyze `200 OK`, `202 Accepted`, `204 No Content`, `404 Not Found`, `409 Conflict`, `410 Gone`, and other error statuses.
- Explain why DELETE is **not safe yet idempotent**, even when responses and side effects differ.
- Use `ETag`/`If-Match` to reduce accidental deletion of newer versions and understand ambiguous outcomes after timeouts.
- Practice with `curl`, Java `HttpClient`, and a diagnostic workflow for cache, redirects, auth, and transport failures.

## 1. What does DELETE request to remove?

The definition in RFC 9110, Section 9.3.5, is a request that the origin server **remove the association between the target resource and its current functionality**. Think of a URI as the current name or access point of a resource. DELETE asks the server to sever that association.

Example:

```text
https://api.example.com/documents/guide-v2
```

Request breakdown table:

| Component | Example | Role |
|---|---|---|
| Scheme | `https` | Uses HTTPS for transport |
| Host | `api.example.com` | Identifies the origin/authority |
| Path | `/documents/guide-v2` | Identifies the target resource |
| Method | `DELETE` | Requests removing the association between target resource and current functionality |
| `If-Match` if used | `"document-v7"` | Requests execution only against a known version |
| `Authorization` if used | `Bearer ...` | Carries credentials per API contract |
| Response status | `204 No Content` | One way to report that deletion was executed with no further info needed |

### 1.1. Distinguishing "removing the association" from "wiping all data"

Suppose the server stores documents in object storage, version metadata in a database, and separate backups. Upon receiving DELETE, the system may:

- Stop serving the document as an active resource at `/documents/guide-v2`.
- Retain backups or version history for a policy-defined retention window.
- Transition to a "deleted" state (soft delete) so it can be restored.
- Keep an audit log record to track the action.
- Physically purge data immediately, if designed and authorized to do so.
- Retain other resources that previously linked to the document, or handle them per business rules.

**None of these specific storage behaviors are automatically guaranteed by HTTP.** HTTP does not determine whether deleting a URI equates to legally "permanently forgetting data"; the API and data policy must specify the scope, retention period, and impact of the operation.

A single resource may also have multiple URIs. Removing the association at one URI does not automatically erase all other access paths or related resources. Similarly, never assume `DELETE /folders/9` deletes all child files; cascading behavior requires explicit contract and permissions.

### 1.2. Why not equate HTTP DELETE with SQL DELETE?

```text
HTTP DELETE /documents/guide-v2
    → Protocol-level request to target resource
    → Server authenticates, validates constraints, chooses implementation mechanism
    → May update DB, remove mapping, write tombstone, enqueue job, or delete file
    → Returns appropriate HTTP response
```

SQL `DELETE FROM documents ...` is a storage-layer implementation choice. An HTTP client **cannot infer** a specific SQL statement or physical deletion behavior solely from the DELETE method.

## 2. Reading an HTTP/1.1 DELETE message

Suppose the client already fetched the document via GET and knows strong validator `ETag: "document-v7"`. The client sends:

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com
Accept: application/json
If-Match: "document-v7"

```

If the server executes the request and needs to send no further description, the response may be:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

What to note:

1. **`DELETE`** is the method; **`/documents/guide-v2`** is the target resource. The path is not a SQL command name.
2. **`Host`** identifies the authority in HTTP/1.1. The target URI and request headers determine which request reaches the origin.
3. **`If-Match`** is an optional precondition to avoid deleting a resource that changed since the client's version.
4. **`Accept`** expresses the media type the client wants if the server returns response content; it does not specify a request body.
5. **`204 No Content`** confirms the operation was performed with no additional response content; the client **must not parse JSON** from an empty body.
6. **`Cache-Control: no-store`** illustrates a policy against caching the response under cache rules. DELETE responses are not cacheable under HTTP Semantics anyway.

The example request has no body. **DELETE does not need a request body to identify what to delete** in a resource-URI-oriented API; the target is already identified by the URL.

### 2.1. Does DELETE have a request body?

Per RFC 9110, **content in a DELETE request has no generally defined HTTP semantics**; a body must not be relied upon to alter the request's meaning or target. Including content in DELETE can also cause some systems to reject the request due to inconsistent handling across clients, servers, and proxies or request-smuggling risks. Clients **should not generate a body for DELETE** unless explicitly agreed upon directly with the origin server regarding purpose and support.

If an API defines `DELETE /items/batch` with a JSON list of IDs, that is a **custom contract**; intermediaries may handle it poorly and the endpoint requires careful scrutiny. For operations processing a command list like "bulk deletion," an alternative is **POST to a task resource** with an explicit schema, such as `POST /bulk-deletions`, when appropriate for the API design.

**Never send an arbitrary JSON body and assume it carries meaning for every DELETE.** The presence of `Content-Type: application/json` merely describes the data type, not DELETE semantics.

## 3. How do DELETE, GET, PUT, PATCH, and POST differ?

| Method | Core intent | Safe? | Idempotent under HTTP semantics? |
|---|---|---|---|
| **GET** | Retrieve the resource's current representation | Yes | Yes |
| **HEAD** | Retrieve response metadata matching GET, without receiving content | Yes | Yes |
| **POST** | Ask target resource to process content per its own semantics | No | Not by default |
| **PUT** | Create or replace state at target URI per sent representation | No | Yes |
| **PATCH** | Apply set of changes described in patch document | No | Not by default |
| **DELETE** | Request removing association between target resource and current functionality | **No** | **Yes** |

Easy-to-compare examples:

```http
GET /documents/guide-v2 HTTP/1.1
Host: api.example.com
```

Meaning: read the document's representation.

```http
PUT /documents/guide-v2 HTTP/1.1
Host: api.example.com
Content-Type: text/plain

New guide content
```

Meaning: request setting the document state at this URI to the new content, if permitted.

```http
PATCH /documents/guide-v2 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"replace","path":"/title","value":"New guide"}]
```

Meaning: request applying changes per the patch document, if the representation and format support it.

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com

```

Meaning: request removing the association between the resource at this URI and its current functionality.

An easily confused case is **canceling an order**. If `/orders/123` must still exist for history queries and only transitions from `PENDING` to `CANCELLED`, the API might use `POST /orders/123/cancellation` or `PATCH /orders/123` per contract. **Do not assume DELETE always means "cancel"** across every business domain.

## 4. Safe and idempotent: why does DELETE have these properties?

### 4.1. DELETE is not safe

A **safe** method means the client is not requesting a business state change. DELETE does the opposite: it asks the server to remove the resource's association, so it is **not safe**.

Therefore, never design an API like:

```http
GET /documents/guide-v2/delete HTTP/1.1
Host: api.example.com
```

to perform deletion. Browsers, search bots, link previewers, or prefetching systems may issue GET automatically. If GET deletes, an operation meant for reading can destroy business state.

Deletion requires an appropriate method and permissions, and in user interfaces typically requires explicit user confirmation. "Safe" here is an **HTTP semantic property**, not a promise that an API has no security vulnerabilities.

### 4.2. DELETE is idempotent

A method is **idempotent** when the intended effect on the server of multiple identical requests is equivalent to the effect of a single request. DELETE is defined as idempotent in method semantics: once the association at that URI has been removed, requesting removal again **does not accumulate further removals**.

Example:

```text
Attempt 1: DELETE /documents/guide-v2
→ 204 No Content (association removed)

Attempt 2: DELETE /documents/guide-v2
→ 404 Not Found (resource no longer present at URI)

Attempt 3: DELETE /documents/guide-v2
→ 404 Not Found
```

This is **one valid possible implementation**, not a mandatory status sequence. An API might return `204` even when the resource is already absent, or return `410 Gone` to advertise that the resource previously existed and is now gone. **Idempotency does not require all responses to be identical.**

Nor should idempotency be misread as "the server does absolutely nothing when called again": the server can still record access logs, metrics, audits, or side effects outside the effect requested by the client. If an application triggers a brand-new transaction on every DELETE—such as charging a fee, shipping items, or creating cumulative records unrelated to removing the URI association—that design should be reconsidered against method semantics.

### 4.3. Idempotent does not mean safe for unlimited retries

If Client A deletes `/documents/guide-v2` and Client B later creates a new resource **at the same URI**, Client A automatically resending an unconditional DELETE can delete **Client B's new resource**. Semantically, DELETE remains idempotent, yet retrying in a concurrent environment can be dangerous.

Hence, enforce retry limits, verify state, and use **`If-Match`** when the client intends to delete the exact version it read.

## 5. DELETE outcomes: 200, 202, 204, and error statuses

RFC 9110 describes three common success responses matching processing intent:

| Status | Typical DELETE scenario | What the client should do |
|---|---|---|
| **`200 OK`** | Deletion has been enacted; response includes a representation describing the result | Read response body per `Content-Type` |
| **`202 Accepted`** | Request accepted and likely to be processed, yet **has not yet been enacted** | Track task status per contract |
| **`204 No Content`** | Deletion has been enacted and no further information needs to be sent | Treat as success, **do not read body** |

### 5.1. Successful DELETE with 204 No Content

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content

```

`204` is a concise response when no result content needs to be returned. **It does not mean data has been physically erased everywhere**; it merely reflects that the server reports successfully executing the deletion per resource/contract.

### 5.2. Successful DELETE with 200 OK

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"documentId":"guide-v2","result":"removed"}
```

The server may send a status representation describing the operation outcome. `200` does not have to return the old resource representation and does not guarantee backups were purged.

### 5.3. Asynchronous DELETE with 202 Accepted

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker
    C->>A: DELETE /exports/old-archive
    A-->>C: 202 Accepted + Location: /jobs/delete-71
    A->>W: Enqueue deletion job
    C->>A: GET /jobs/delete-71
    A-->>C: 200 + status: running
    W-->>A: Completed or failed
    C->>A: GET /jobs/delete-71
    A-->>C: 200 + status: completed/failed
```

`202` means the request has been **accepted for processing**; later, the task may complete, fail, or be cancelled. It **does not certify deletion has already succeeded**. An API should publish how to check task status; `Location: /jobs/delete-71` is a helpful design in this example, not a mandatory header for every `202`.

### 5.4. Reading common error codes

| Status | Interpretation in DELETE | Handling |
|---|---|---|
| `400 Bad Request` | URL, headers, preconditions, or request data invalid | Check request and API contract |
| `401 Unauthorized` | Missing/invalid authentication credentials | Check credentials and `WWW-Authenticate` |
| `403 Forbidden` | Not authorized to perform deletion | Check caller permissions for the specific resource |
| `404 Not Found` | Server cannot find or refuses to disclose the resource | Check URI/permissions; do not assume physical deletion |
| `405 Method Not Allowed` | Target does not support DELETE | Check `Allow` and endpoint documentation |
| `409 Conflict` | Deletion conflicts with current state/constraints | Read business error, resolve dependencies |
| `410 Gone` | Resource is known to be absent at URI and condition is likely permanent | Stop using old URI per policy |
| `412 Precondition Failed` | `If-Match` or other HTTP precondition failed | Re-GET/reconcile version |
| `428 Precondition Required` | Server requires a precondition before deleting | Fetch ETag and use `If-Match` as appropriate |
| `429 Too Many Requests` | Rate limit exceeded | Slow down; check `Retry-After` if present |
| `500` / `502` / `503` / `504` | Processing or gateway/upstream error | Investigate actual state and apply bounded retry |

**`404` does not prove a prior DELETE succeeded**: the URI could have been wrong initially, the caller may lack permission to know it exists, or another actor may have deleted it. **`410`** indicates the server knows the absence is likely permanent; it is likewise not proof of physical data destruction.

`409` is especially useful if the resource has constraints that must be resolved before disassociating, such as active references or a non-deletable status. The API contract decides whether to cascade, reject, or switch to an asynchronous deletion flow; **never assume DELETE automatically deletes all dependencies**.

## 6. Conditional DELETE: deleting the exact version with ETag and If-Match

Suppose a client reads a document at 10:00, and someone else edits it at 10:01. If the client deletes it at 10:02 without checking the version, it could delete a state its user never saw.

Use a **strong ETag** and `If-Match` to reduce this risk:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /documents/guide-v2
    S-->>A: 200 + ETag "document-v7"
    B->>S: PUT /documents/guide-v2 (update)
    S-->>B: 204
    Note over S: Resource is now at version v8
    A->>S: DELETE /documents/guide-v2 + If-Match "document-v7"
    S-->>A: 412 Precondition Failed
    Note over A: Re-GET and confirm new content before deciding to delete
```

Workflow:

1. Send **GET** to the URI and retrieve the representation along with its current `ETag`, e.g., `"document-v7"`.
2. When the user requests deleting the viewed version, send DELETE with **`If-Match: "document-v7"`**.
3. The server checks the current validator using **strong comparison**. On mismatch, the typical outcome is **`412 Precondition Failed`** with no deletion performed.
4. The client re-GETs, reads the new state/version, and reconfirms business intent before proceeding.

`If-Match` uses **strong comparison**. Weak ETags like `W/"document-v7"` do not satisfy this strong comparison condition. `If-Match: *` only checks that a current representation exists at the target resource (per precondition rules); it **does not verify a specific version**, so it is insufficient to guard against accidentally deleting a newly updated copy.

Some APIs require `If-Match` on every DELETE and return `428 Precondition Required` if omitted. This is a sound application policy for critical resources, not a universal obligation for all HTTP servers.

### 6.1. What if DELETE succeeded yet the response was lost, and a retry receives 412?

For example, the initial DELETE with `If-Match: "document-v7"` executed, yet the client timed out. The retry resends the old precondition while the resource is now absent or changed, so the server may return `412` or a status like `404` depending on circumstances.

**Do not conclude the initial DELETE failed solely from `412`/`404` on retry.** Reconcile the resource state and identifier via API-provided mechanisms. Never drop `If-Match` and send an unconditional DELETE "just to be sure," because the URI might already have been reused for a new resource.

### 6.2. What if deletion should proceed only if unmodified since a timestamp?

`If-Unmodified-Since` can be used when the server supports modification timestamps, though ETag is usually more accurate for representation versions. Timestamps vary in resolution and update behavior; prefer strong ETags where possible, especially under concurrent edits.

## 7. DELETE and retries when a response or connection is lost

A typical scenario:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Storage
    C->>S: DELETE /documents/guide-v2
    S->>D: Remove association at target URI
    D-->>S: Commit succeeded
    Note over S,C: Response lost in transit
    C--xS: Timeout, no HTTP status seen
    Note over C: Deletion state unknown
```

**A timeout does not prove the server did not delete.** Even when a gateway returns `502`/`504`, the origin may have applied the change before the response was lost or a downstream step errored.

Because DELETE is idempotent, clients **can** consider retrying on transport errors, subject to checking:

- **Could the resource have been recreated at the same URI** between attempts, especially in systems reusing IDs/slugs? Retrying an unconditional DELETE could wipe the new resource.
- **Was `If-Match` used?** Keep the same precondition; on `412`, re-GET/reconcile rather than dropping the condition.
- **What application side effects exist?** DELETE may trigger jobs, audits, or notifications; ensure business deduplication where side effects matter.
- **Which attempt does the current response reflect?** `404`/`410` after a retry may reflect changed state without proving exactly what occurred on the first request.
- **What are the retry bounds?** Use timeouts, backoff, and max attempts; honor `429`/`503` and `Retry-After` if present.

For critical resource deletion workflows, use an operation ID, job ID, or API-provided reconciliation mechanism if completion proof is needed. **Method-level idempotency does not replace an explicit deduplication contract in distributed systems.**

## 8. DELETE, caching, and stale GET data

**DELETE responses are not cacheable.** Under RFC 9111, when a cache receives a **non-error response** to an unsafe method like DELETE, it must invalidate stored responses for the **target URI** per applicable rules.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant S as Origin
    C->>K: GET /documents/guide-v2
    K->>S: GET /documents/guide-v2
    S-->>K: 200 + ETag "v7" + old body
    K-->>C: 200 + old body
    C->>K: DELETE /documents/guide-v2
    K->>S: DELETE /documents/guide-v2
    S-->>K: 204 No Content
    Note over K: Invalidate stored GET entry for target URI
    K-->>C: 204 No Content
    C->>K: GET /documents/guide-v2
    K->>S: GET because old cache entry was invalidated
    S-->>K: 404 Not Found (illustrative)
    K-->>C: 404 Not Found
```

**Crucial caveat:** a cache can only directly apply invalidation to requests/responses it actually observes. If DELETE goes directly to the origin while an independent CDN still holds the cached GET, the system may need an explicit purge or invalidation sync mechanism.

Beyond the target URI, caching rules may also require invalidating URIs appearing in `Location` or `Content-Location` of a non-error response when conditions hold, notably same-origin constraints. Never assume every related URI across the system automatically clears its cache.

`Cache-Control: no-store` can be sent to prevent storing a response, yet **it is not a prerequisite for DELETE to invalidate GET caches**. Deleting a resource does not require the server to emit a new `ETag` in the DELETE response; if the resource no longer has a current representation, there is no new copy to cache.

### 8.1. Does GET after DELETE always return 404?

No. After DELETE, the server may:

- Return **`404 Not Found`** because no resource is served at the URI.
- Return **`410 Gone`** if it knows the URI used to exist and the absence is likely permanent.
- Serve a different representation at the same URI per contract (e.g., a notice page or replacement resource), if permitted by the system.
- Return temporarily inconsistent results due to eventual consistency or multi-tier caching, though this warrants investigation.

Therefore, do not measure DELETE success solely by "GET must return 404 immediately" unless the contract and consistency model guarantee that. Read the DELETE status and post-processing resource state together.

## 9. Redirects with DELETE: preserving method and controlling the new target

A redirect can cause the client to send a new request to the URI in `Location`. With DELETE, forwarding the request can modify a resource **at a different address**, requiring tighter control than a GET read.

Example:

```http
DELETE /documents/old-guide HTTP/1.1
Host: api.example.com

HTTP/1.1 307 Temporary Redirect
Location: /documents/guide-v2

```

If the client follows `307 Temporary Redirect` or `308 Permanent Redirect`, **the subsequent request's method remains DELETE**. The application must confirm the new target is indeed what the user intends to disassociate, and that permissions/validators still apply.

Redirect codes worth distinguishing:

| Status | Meaning relevant to DELETE |
|---|---|
| `301 Moved Permanently` | URI moved permanently; verify how the client handles method and redirect |
| `302 Found` | Temporary redirect; do not assume DELETE will convert to GET |
| `303 See Other` | Directs client to use GET to retrieve a URI showing the operation outcome |
| `307 Temporary Redirect` | Preserve method when following redirect |
| `308 Permanent Redirect` | Preserve method when following redirect |

`301`/`302` have historical exceptions converting POST to GET in some cases; **do not use that exception to predict DELETE behavior**. `303` fits when the server wants the client to fetch a result page or resource using GET.

To avoid risks, modify/delete applications should typically disable auto-redirect when inspecting `Location`, cap redirect hops, verify the target origin, and never automatically forward credentials to unfamiliar hosts. Never allow redirect loops or silent cross-tenant switches.

## 10. Content negotiation, headers, and authorization errors

DELETE typically carries no request body, yet clients can still use request headers to specify desired response formats or execution preconditions.

| Header | Example | Meaning |
|---|---|---|
| `Accept` | `application/json` | Prefers JSON if the response contains result/error info |
| `Accept-Language` | `vi, en;q=0.8` | Response language preference if supported by server |
| `Authorization` | `Bearer ...` | Supplies authentication per contract |
| `If-Match` | `"document-v7"` | Delete only if current representation matches ETag |
| Response `Content-Type` | `application/problem+json` | Media type of error response content, if present |
| Response `Location` | `/jobs/delete-71` | May point to tracking URI or redirect target depending on status |
| Response `Retry-After` | `30` | Suggested wait time on applicable statuses |
| Response `Allow` | `GET, HEAD, OPTIONS` | Allowed methods when server returns `405` |
| Response `Cache-Control` | `no-store` | Response storage policy, does not replace invalidation mechanics |

`Accept: application/json` **does not force the server to return JSON in a `204`**. `204 No Content` by definition has no response content. If the server returns `200` or `4xx` with JSON, inspect response `Content-Type` before parsing.

`401 Unauthorized` typically requests valid authentication and may include `WWW-Authenticate`; `403 Forbidden` means the server refuses the action despite understanding the request. An API might return `404` to hide resource existence from unauthorized callers. **Never assume "deletion succeeded" merely from receiving `404` on an unauthorized request.**

### 10.1. Does a DELETE request have a Content-Type?

Without a request body, `Content-Type` is normally unnecessary because there is no body to describe. A `Content-Type: application/json` header neither creates JSON content nor carries deletion instructions.

If a specialized API supports DELETE with a body, `Content-Type` must describe that body, though doing so still requires explicit server agreement and intermediary compatibility checks as noted in Section 2.

## 11. HTTP/1.1, HTTP/2, HTTP/3: DELETE semantics do not change

| Version | Message transport format | Notes |
|---|---|---|
| HTTP/1.1 | Text request line, headers; message boundaries determined via framing | `DELETE /... HTTP/1.1` is a method and target URI, not a TCP-level command |
| HTTP/2 | Pseudo-headers like `:method`, `:path` and frames/streams over TCP | Multiple requests share a connection while keeping distinct semantics |
| HTTP/3 | HTTP over QUIC with streams/frames | Different transport; DELETE, ETag, and status meanings follow HTTP Semantics |

In HTTP/2 or HTTP/3, a request can be expressed via pseudo-headers:

```text
:method = DELETE
:scheme = https
:authority = api.example.com
:path = /documents/guide-v2
```

DELETE normally carries no request body, yet the response still has headers and a status. `204` has no response content in any version. **Do not confuse "no body" with "no response"**: the server still communicates via an HTTP response message whenever processing completes over a working connection.

### 11.1. When do transport errors occur without an HTTP status?

- **DNS** fails to resolve the host.
- **TCP/QUIC** fails to connect or drops before receiving a response.
- **TLS** fails during secure handshake or certificate validation.
- **Proxy/gateway** disconnects before the client receives a valid response.
- **Timeout** while sending the request, processing, or awaiting the response.

Before receiving an HTTP response, **there is no status code** to read; calling that "HTTP 500" is inaccurate. If a gateway sends a `502`/`504` response, that is a real status, yet it still does not prove whether the origin applied DELETE.

## 12. Access control, CSRF, and data safety

DELETE can mutate business state and therefore requires appropriate controls:

1. **HTTPS:** protects URL path/query, request headers, and responses over the network. DELETE does not encrypt or authenticate on its own.
2. **Authentication:** identify the caller; never treat knowledge of a URI as proof of permission to delete.
3. **Authorization:** verify permission for the **exact resource, tenant, owner, and state** before removing the association.
4. **UI confirmation:** significant deletions should clearly explain consequences to users; depending on the product, extra confirmation may be needed.
5. **CSRF:** cookie-based web apps where credentials are sent automatically need cross-site request forgery protection via CSRF tokens, origin checks, and cookie policies; DELETE alone does not stop CSRF.
6. **CORS:** JavaScript sending cross-origin DELETE usually triggers an OPTIONS preflight. CORS does not replace authorization or CSRF checks.
7. **Validation and limits:** check IDs, permissions, resource state, dependency constraints, and rate limits; prevent callers from switching tenants arbitrarily or deleting other users' resources.
8. **Auditing and log hygiene:** record necessary metadata like actor, request ID, resource, timestamp, and status; avoid logging tokens or unnecessary sensitive info.
9. **Retention and privacy:** if the product promises permanent or time-bound data erasure, implement and verify dedicated workflows outside HTTP DELETE semantics.

**HTTP DELETE does not automatically satisfy legal or internal data-erasure policies.** It is a protocol method; the depth of deletion must be defined, implemented, and verified by the system.

### Can HTML forms send DELETE directly?

Standard HTML forms primarily support **GET** and **POST**, and cannot send DELETE directly simply via `method="DELETE"`. Web applications can use JavaScript `fetch(..., { method: "DELETE" })` or design a POST to a dedicated action resource per server architecture. Framework support for method override does not change wire-level HTTP semantics if the actual request is POST; understand how middleware interprets it.

## 13. Practicing with curl

The `example.com` domains below are illustrative addresses and should not be assumed to host live endpoints.

### 13.1. Inspect current state before DELETE

```bash
# Read the resource and ETag before deciding to delete
curl -i 'https://api.example.com/documents/guide-v2'
```

Inspect `200 OK`, `ETag`, `Content-Type`, and content if present. If the server returns `ETag: "document-v7"`, it can serve as a strong precondition for DELETE.

### 13.2. Conditional DELETE

```bash
curl -i -X DELETE \
  'https://api.example.com/documents/guide-v2' \
  -H 'If-Match: "document-v7"' \
  -H 'Accept: application/json'
```

`-X DELETE` specifies the method; `-i` prints response headers and body if any. `If-Match` in this example is an **illustrative value** that must be retrieved from the actual representation beforehand.

When you see:

- `204`: server succeeded and the response has no body.
- `200`: check `Content-Type` then read the status representation if sent by the server.
- `202`: request was accepted; progress must be tracked.
- `412`: version no longer matches; re-GET and decide.
- `404`/`410`: URI no longer serves a resource as reported by the server; do not assume all copies of data were purged.

### 13.3. Checking allowed methods

```bash
curl -i -X OPTIONS \
  'https://api.example.com/documents/guide-v2'
```

If the server provides `Allow`, you can see whether the resource advertises DELETE support. However, not every endpoint exposes full capability metadata in OPTIONS; API documentation remains the authoritative contract.

### 13.4. Observing redirects and timeouts

```bash
curl -v -i --max-time 10 -X DELETE \
  'https://api.example.com/documents/guide-v2'
```

`-v` shows headers and connection steps; do not blindly pass `-L` to follow DELETE redirects to an unverified URI. If the command times out, **deletion state may be unknown**; reconcile via GET/job status and system logs.

In Windows PowerShell 5.1, use `curl.exe` to avoid the `curl` alias; `\` line continuations suit Unix shells, whereas PowerShell has its own syntax or commands can be written on one line.

**Never practice DELETE against real resources without confirming a test environment and permission to act.** Use recreatable test resources and endpoints controlled by your study group.

## 14. DELETE with Java HttpClient (Java 11+)

Java `java.net.http.HttpClient` provides a convenience `.DELETE()` method to build a DELETE request with no request body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class DeleteExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/documents/guide-v2"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .header("If-Match", "\"document-v7\"")
                .DELETE()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int status = response.statusCode();
        System.out.println("Status: " + status);

        if (status == 204) {
            System.out.println("Deleted per API semantics; no body.");
        } else if (status == 200) {
            System.out.println("Processed: " + response.body());
        } else if (status == 202) {
            System.out.println("Accepted; task tracking required.");
        } else if (status == 404 || status == 410) {
            System.out.println("Resource no longer served at URI.");
        } else if (status == 412) {
            System.out.println("ETag mismatch: re-GET and reconcile.");
        } else if (status == 409) {
            System.out.println("Deletion conflicts with current state/constraints.");
        } else {
            System.out.println("Need to handle HTTP status " + status);
        }

        response.headers().firstValue("Location")
                .ifPresent(value -> System.out.println("Location: " + value));
    }
}
```

Key points to explain:

- **`.DELETE()`** selects the DELETE method with no request body. Java does not require JSON to identify the target; the target URI already specifies it.
- **`.header("If-Match", ...)`** performs a conditional update/delete. In real apps, fetch the ETag from GET and verify it is an appropriate validator.
- **`Redirect.NEVER`** lets you observe `3xx` responses rather than silently sending another DELETE to a different URI. Choose redirect handling per contract.
- **`.statusCode()`** only exists once an HTTP response is received.
- **`204`** has no body; **`202`** does not confirm task completion; **`404`** does not prove your client just deleted it.
- When `send(...)` throws `IOException` due to DNS, TLS, connection, or timeout, the client may not have received a response and must **reconcile** before deciding to retry. `InterruptedException` must be handled consistently with application thread management.

The example uses an illustrative domain and is not guaranteed to execute against a live endpoint; the code compiles on Java 11+, while actual connectivity and status depend on the deployed server.

### 14.1. Browser sending DELETE with fetch

```javascript
async function removeDocument(id, etag) {
  const url = "/api/documents/" + encodeURIComponent(id);
  const response = await fetch(url, {
    method: "DELETE",
    headers: {
      "If-Match": etag,
      "Accept": "application/json"
    },
    credentials: "same-origin",
    redirect: "manual"
  });

  if (response.status === 204) return { removed: true };
  if (response.status === 202) return { pending: true };
  if (response.status === 412) return { stale: true };

  return { ok: response.ok, status: response.status };
}
```

This is a simple example focusing on method, URI, and status. Real applications also need handling for network errors, permissions, CSRF, CORS, redirects, version verification, and the API contract; `redirect: "manual"` in browsers has Fetch-defined restrictions on redirect visibility, so do not assume JS can read every cross-origin `Location`.

## 15. Diagnostic workflow when DELETE "fails to delete"

Check from the outside in:

1. **URI and method:** Are scheme, host, path, and query right? Did the client actually send DELETE, or did a framework convert it to GET/POST? Does the URI point to the right resource?
2. **Connectivity:** Did DNS, TCP/QUIC, proxy, and TLS succeed? Was a valid HTTP response received?
3. **Authentication/authorization:** `401` is missing/invalid credentials; `403` is denied. Does the server mask missing permissions with `404`?
4. **Version precondition:** Was `If-Match` sent, and does the validator match current state? Could `412` mean the resource changed or an earlier request already succeeded?
5. **Resource state:** Are active dependencies or rules disallowing deletion causing `409`? Is soft delete or asynchronous delete used?
6. **Response status:** `204` and `200` report the operation was enacted; `202` only means accepted for processing. Does an error body match `Content-Type`?
7. **Redirects:** Did `307`/`308` cause DELETE to be sent to another URI? Did the client follow `Location` unchecked?
8. **Cache and consistency:** Is GET after DELETE reading from a stale CDN/replica? Did the cache observe the unsafe request and invalidate properly?
9. **Retries:** Could a response have been lost after server commit? Could the URI have been reused? Is reconciliation needed before resending?
10. **Data policy:** Does the API define "delete" as revoking access, soft delete, archival for recovery, or physical purge? Are separate processes and proofs required for retention/permanent erasure?

Common errors:

| Symptom | Hypothesis to verify | Handling |
|---|---|---|
| DELETE returns `204`, yet data still appears in GET | Stale cache, replica lag, different URI, or contract archival state | Check origin, cache, and actual resource |
| DELETE returns `202`, yet client reports "deleted completely" | Confusing accepted with completed | Poll job or status endpoint |
| First call `204`, second call `404` | Association was likely removed on the first call | Do not treat different statuses as breaking idempotency |
| DELETE returns `412` | `If-Match` mismatch | Re-GET and ask for decision after state change |
| DELETE returns `409` | Active constraint such as dependent resources | Handle per business contract; avoid reckless cascade deletes |
| DELETE returns `405` | Endpoint does not support method | Check `Allow` and API docs |
| DELETE returns `404` and unclear if deleted | Wrong URI, insufficient permissions, or resource already gone | Reconcile identifier, audit logs, operation ID |
| Client sends DELETE body, gateway rejects | DELETE body has no general HTTP semantics | Use supported contract, consider task POST |
| DELETE follows `307` to unfamiliar host | Client auto-follows preserving method | Disable auto-redirect, verify target and permissions |
| Client times out with no status | Transport error or lost response | Check logs and state before retrying |
| Retrying DELETE wipes a new resource at the same URI | URI reused between attempts | Use validators/immutable IDs and controlled retries |

### Scenario: DELETE committed yet API returned 500

A server can remove the resource association and then encounter an error generating the response or recording an extra operational step, resulting in `500`. Therefore, clients must not conclude "nothing changed" purely from `500`. For operations affecting critical resources, rely on current state, audit logs, and transaction/job IDs to distinguish pre-commit failures from post-commit failures.

## 16. Self-check exercises

**Question 1.** `DELETE /documents/guide-v2` returns `204 No Content`. Can you conclude the file was physically erased from all backups and storage systems?

*Answer:* No. HTTP DELETE only requests removing the association between the resource URI and its current functionality. Physical deletion and retention are determined by the system/contract.

**Question 2.** The first DELETE returns `204`, the second returns `404`. Does DELETE lose its idempotency?

*Answer:* No. Idempotency refers to the intended effect, not requiring identical response statuses. Once the association is removed, a subsequent request can return `404`.

**Question 3.** A DELETE returns `202 Accepted` with a job ID. Can you immediately announce deletion is finished?

*Answer:* No. `202` only means the request was accepted for processing. Check the task status or completion confirmation mechanism.

**Question 4.** Client GETs a document and gets `ETag: "v7"`; another client updates it to v8. What should DELETE with `If-Match: "v7"` receive?

*Answer:* Typically `412 Precondition Failed` when the precondition fails. The client must re-GET, inspect the new state, and decide whether to still delete.

**Question 5.** Since DELETE is idempotent, can you retry unconditionally as many times as you like?

*Answer:* No. Retries can delete a new resource created at the same URI after the first call. Enforce retry limits, version preconditions, and outcome reconciliation.

**Question 6.** An API receives `DELETE /folders/9`. Must all documents inside the folder be deleted per RFC 9110?

*Answer:* No. DELETE does not standardize cascading or how dependent relationships are handled. The application contract must clarify this.

**Question 7.** A server receives `DELETE` with body `{"ids":[1,2,3]}`. Must every HTTP proxy and server understand that ID list?

*Answer:* No. DELETE request content has no general HTTP semantics; an explicit contract and compatibility confirmation are required. A POST task resource can be chosen for batch operations.

**Question 8.** A client receives `307` after DELETE and auto-follows `Location`. What is the method of the next request?

*Answer:* Still DELETE. Verify the target URI, permissions, origin, and risk of deleting the wrong target before following.

**Question 9.** DELETE succeeds, yet a CDN serves an old GET version. Because DELETE is uncacheable, is this impossible?

*Answer:* No. A cache only auto-invalidates based on unsafe requests/responses it observes and applicable rules. If deletion bypassed the CDN or data came from a lagging replica, caches/configs can still serve stale data.

**Question 10.** A browser DELETE call times out. Is there an HTTP status to classify the error if no response was received?

*Answer:* No. This could be a DNS, TLS, connection, or timeout failure prior to an HTTP response. Distinguish transport errors from server-returned statuses and reconcile whether the operation executed.

## 17. Key takeaways

**DELETE = ask the server to remove the association between the resource at the target URI and its current functionality.** HTTP does not guarantee physical deletion, backup erasure, cascading deletion, or recovery policies. DELETE is **not safe** because it requests a state change, yet **idempotent** in its intended effect; responses across repeated DELETE calls may differ.

When integrating, inspect the full journey: URI identifies the resource, DELETE expresses intent, `Authorization` and `If-Match` protect permissions/versions, status distinguishes completion from acceptance (`200`/`204` vs. `202`), and response headers clarify redirects, content negotiation, and errors. Account for cache invalidation, URI reuse possibilities, bounded retries, and uncertain state after network failures before concluding an operation completed cleanly in business terms.

### Standards for further reference

- [RFC 9110 — HTTP Semantics, Section 9.3.5 DELETE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.5): DELETE semantics, effects and bounds of the method, success statuses, and caching.
- [RFC 9110 — Section 9.2 Method Properties](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2): safe and idempotent.
- [RFC 9110 — Section 13 Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13): `If-Match`, ETag, and preconditions.
- [RFC 9110 — Section 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `202`, `204`, `404`, `409`, `410`, `412`, `428`, and other errors.
- [RFC 9111 — HTTP Caching, Section 4.4 Invalidation](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.4): cache invalidation after unsafe methods.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP message representation across protocol versions.

# Using Location for Resource Creation or Publishing Task Tracking Endpoints

## 1. The problem: creating a resource and accepting a task are two different things

A sales application sends a request to create an order. If the order is created immediately, the client wants to know the **new resource's address** so it can view, update, or display details. Another application requests generating a summary report across millions of transactions; generating the report may take several minutes. Here, the client needs to know **where to track progress**, rather than receiving a response that looks as if the report is already finished.

Both scenarios can use the HTTP **`Location`** header, but **the status code and the meaning of the URI in `Location` are not the same**:

- With **`201 Created`**, `Location` typically identifies the **primary resource that was successfully created**.
- With **`202 Accepted`**, the server **may adopt an API convention**: placing in `Location` the address of a **status/operation resource** so the client can track the accepted work. This is **a useful design convention, not a rule HTTP automatically enforces on every 202 response**.
- With **`303 See Other`**, `Location` identifies a **target the client should access to retrieve a result/representation from another resource**, such as redirecting from a completed creation request to a GET-able result resource.

Without distinguishing these clearly, a client may GET the wrong address, display “success” while work is still pending, or resend POST after a timeout and create two identical tasks.

This lesson belongs to the **HTTP Status Codes and Response Metadata** chapter in `INTEGRATION_API_FUNDAMENTALS`. The focus is treating an API as a **communication contract between systems**: specifying status, headers, body, URLs, access control, timeouts, retries, business states, and compatibility.

After this lesson, you will be able to:

1. Interpret `201`, `202`, `303`, and `Location` accurately according to HTTP semantics.
2. Design **synchronous resource creation** and **asynchronous task execution** flows with tracking URLs.
3. Distinguish `Location` from `Content-Location`, `Link` headers, and links inside JSON.
4. Handle relative paths, gateways/reverse proxies, access permissions, caching, and redirects.
5. Design idempotency, polling, timeout handling, and contract tests so clients do not misinfer results.

## 2. What is Location in an HTTP response?

`Location` is a **response header field** containing a **URI reference** associated with the response. Its specific meaning depends on the **status code**. Per RFC 9110:

- With `201 Created`, `Location` identifies the primary created resource.
- With `3xx` redirection codes, `Location` provides the target URI for redirection.
- `Location` may appear in other API designs, but you must not infer that **every `Location` carries the same meaning of “newly created resource”**.

Illustrative response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/o_204
Content-Type: application/json
Cache-Control: no-store

{
  "id": "o_204",
  "status": "CREATED",
  "totalAmount": 350000,
  "currency": "VND"
}
```

`Location: /v1/orders/o_204` tells the client the target URI to access the resource. It is **not a request header**; a client does not send `Location` to tell the server where to create data. When a client wants to specify a target URI per contract, it can use `PUT` to an allowed URI under PUT semantics, or pass an identifier field in the body validated by the server.

### 2.1. The value may be an absolute or relative URI

Both examples can be valid:

```http
Location: https://api.example.test/v1/orders/o_204
```

```http
Location: /v1/orders/o_204
```

Relative values are resolved against the request's base URI following URI reference resolution rules. Do not treat `Location` as a path string that can always be concatenated onto a hostname via string addition.

A common trap:

```text
Request URL: https://api.example.test/v1/orders
Location: o_204
Result:      https://api.example.test/v1/o_204
```

Because the request path `/v1/orders` does not end with `/`, the final segment is replaced when resolving `o_204`. If `/v1/orders/o_204` is intended, use `Location: /v1/orders/o_204` or an absolute URI to avoid ambiguity. If the request URL were `/v1/orders/`, relative resolution rules would behave differently.

### 2.2. Location does not guarantee public visibility of the resource

Receiving a URI does not mean every caller is allowed to GET or modify it. The created resource may belong to a specific tenant, await publication, carry restricted permissions, or have a short lifetime. The client must manage credentials per security policy, and **never automatically send tokens to an unfamiliar host** simply because that host appeared in `Location`.

Additionally, the URI in `Location` must align with the contract and resource lifetime. A temporary URI valid for only 5 minutes must be documented differently from a long-lived order identifier URI.

## 3. Synchronous flow: POST creating a resource and 201 Created

Suppose the Orders API creates an order immediately during synchronous processing, after validating input and persisting the record.

Client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 8461d9aa-3a3b-4e62-8e01-46f8b4a08f23

{
  "customerId": "c_17",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ]
}
```

If order `o_204` is created successfully:

```http
HTTP/1.1 201 Created
Location: /v1/orders/o_204
Content-Type: application/json
ETag: "order-o_204-v1"
Cache-Control: private, no-store

{
  "id": "o_204",
  "customerId": "c_17",
  "status": "CREATED",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ],
  "totalAmount": 350000,
  "currency": "VND"
}
```

The client can store `id` and the URI in `Location`, or perform:

```http
GET /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

### 3.1. Why is 201 appropriate?

`201 Created` indicates the request **was fulfilled and resulted in one or more new resources being created**. If the response contains `Location`, that URI identifies the **primary created resource**, which is especially useful when POSTing to a collection such as `/v1/orders`.

HTTP does not mandate that a 201 response must include a JSON body. The server may return `Location` with `201` and an empty body or a representation per contract. However, when the client needs server-assigned attributes (ID, status, creation time), returning a body saves an extra GET call.

### 3.2. What if Location is missing?

Per HTTP Semantics, the primary resource created by 201 is identified by `Location` **if present**, or by the **request's target URI** if `Location` is absent. This is unambiguous for `PUT /v1/orders/o_204` creating a resource at the target URI. However, when a client POSTs to the **collection `/v1/orders`**, omitting `Location` leaves the URI of the new order ambiguous for the client; the target URI in that case is the collection, not the individual order's URI.

Therefore, for **POST creating an item inside a collection**, expose the item's URI via `Location` (and/or a link in the representation), rather than forcing clients to guess by concatenating `/v1/orders/` with an ID.

### 3.3. One request can create multiple resources

An order creation operation might also create line-item records, history logs, or internal reservations. `201` still uses `Location` to identify the **primary resource** per contract (such as the order). Do not invent custom ways to cram multiple URIs into one `Location` header; if related resources need to be exposed, use the representation and clearly named relational links.

### 3.4. 201 does not mean all business steps are finished

Successfully creating an order resource does not necessarily mean **it has been paid or shipped**. Status `CREATED` may just be the initial step in the order lifecycle. Clients must read the status field or relations in the representation per contract instead of equating `201` with “every downstream system succeeded”.

## 4. Asynchronous flow: 202 Accepted and tracking address

Some tasks take too long or cannot guarantee an immediate result within a single request: report exports, video processing, bulk imports, profile verification, or workflows spanning multiple services. Keeping an HTTP connection open for minutes risks timeouts at the client, proxy, gateway, or upstream.

One option is to **accept the request, persist a task record, and respond early**. The client queries status later.

`202 Accepted` means the request **has been accepted for processing, but processing has not completed**; it may execute later, or eventually be rejected. This is a **noncommittal** response. HTTP has no mechanism to push a “new final status” replacing a 202 already sent, so the API must design a way to track the outcome.

### 4.1. Report export example

The client requests a report export:

```http
POST /v1/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: report-export-nov-2026-req-17

{
  "type": "sales-summary",
  "from": "2026-11-01",
  "to": "2026-11-26",
  "format": "csv"
}
```

The server accepts it, creates a task record, and responds:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op_901",
  "message": "The export has been queued."
}
```

Here, `Location` **points to the tracking resource `op_901`**. This is a **convention chosen and documented by the API**, not a universal meaning defined by RFC 9110 for all `202` responses. In another contract, the tracking URL might appear only in the body or `Link` header; clients must never assume every `202` automatically includes `Location`.

### 4.2. Client GETs the Location

```http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

While running:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "RUNNING",
  "progress": {
    "completed": 35,
    "total": 100,
    "unit": "percent"
  },
  "createdAt": "2026-11-27T08:00:00Z",
  "updatedAt": "2026-11-27T08:00:08Z"
}
```

Upon success:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "SUCCEEDED",
  "result": {
    "href": "/v1/reports/r_501",
    "contentType": "text/csv"
  },
  "completedAt": "2026-11-27T08:02:11Z"
}
```

The client proceeds to call `GET /v1/reports/r_501` to retrieve the result if authorized.

**Important point:** `200 OK` on the **GET status** endpoint means reading the status succeeded. The business outcome sits in `status`: `RUNNING`, `SUCCEEDED`, or `FAILED`. Do not return `500` for every failed task when the status-reading endpoint itself is functioning normally; keep “failed to fetch status” distinct from “fetched status of a failed task”.

### 4.3. Lifecycle sequence diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    participant W as Worker
    C->>A: POST /report-exports + Idempotency-Key
    A-->>C: 202 Accepted + Location: /operations/op_901
    A->>W: Enqueue operation
    C->>A: GET /operations/op_901
    A-->>C: 200 + status RUNNING
    W->>A: Store result r_501, mark SUCCEEDED
    C->>A: GET /operations/op_901
    A-->>C: 200 + status SUCCEEDED + result href
    C->>A: GET /reports/r_501
    A-->>C: 200 + CSV
```

The diagram assumes the system persists the operation record durably so the client can keep tracking it after the POST connection ends. If the server only holds the task in the memory of a single instance and returns `202`, a restart can wipe out the tracking endpoint. The contract must specify durability, retention period, and recovery behavior.

## 5. Designing the status resource: do not mix HTTP status with task status

An operation resource such as `/v1/operations/op_901` should have a clear schema so clients can track it from acceptance to completion.

| Illustrative application status | Meaning | Client behavior |
|---|---|---|
| `PENDING` | Request has been recorded and is waiting in queue | Display “pending”, poll at a reasonable interval. |
| `RUNNING` | Currently executing | May display progress if provided by the server. |
| `SUCCEEDED` | Operation completed successfully | Read `result` or follow the result link. |
| `FAILED` | Operation terminated with confirmed business/technical error | Display error and recovery guidance per contract. |
| `CANCELLED` | Operation was cancelled per confirmed policy | Stop waiting; do not assume zero side effects occurred. |
| `RECONCILING` | System is verifying an uncertain outcome with a downstream dependency | Keep waiting within limits or escalate to support; do not guess failure. |

This is an **API-defined enum**, not standard HTTP statuses. For simpler systems, `PENDING`, `SUCCEEDED`, and `FAILED` may suffice. What matters is distinguishing **non-terminal** from **terminal** states and clearly defining the meaning of each outcome.

### 5.1. Failure representation

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "FAILED",
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Report source could not be read.",
    "retryable": false
  },
  "completedAt": "2026-11-27T08:02:11Z"
}
```

The `GET` endpoint is working properly; it is returning **terminal failure details of the task**. The `retryable` field in this example is custom business metadata: the server must document whether the client can create a new task, resubmit the same intent, or requires intervention.

### 5.2. Progress is not always a percentage

A task can span phases: reading data, aggregating, writing file, verifying. `progress: 50` does not necessarily mean half the time remains. If the server cannot measure reliable progress, it can return only `status: RUNNING` and `updatedAt`. Do not promise smooth percentages or accurate ETAs without a reliable measurement mechanism.

### 5.3. Task state must have a lifecycle and retention period

After completion, an operation resource may remain accessible for some time to support retries, auditing, and customer support. The contract should specify:

- How long after completion is the operation still GET-able?
- How long does the result (report file) persist, and does it require a time-limited signed URL?
- Does it return `410 Gone` when the tracking resource has been intentionally purged, or `404 Not Found` per policy?
- Does operation expiration imply **the earlier report/transaction never happened**? (The answer is usually **no**.)
- Is there an API to look up an operation by client identifier or idempotency key?

A `404` when querying immediately after a timeout is also **insufficient to conclude the original command was not executed** if the request is still in flight or a read model has replication lag. Authoritative lookup sources and consistency guarantees must be published.

## 6. 201 and 202: choose the status based on what actually happened

Two cases can easily be confused:

- `POST /v1/reports` immediately creates a complete report resource and returns `201` with `Location: /v1/reports/r_501`.
- `POST /v1/report-exports` accepts the request without finishing the report yet, returning `202` and a tracking URL if the contract adopts that convention.

### Selection table

| State at response time | Usually appropriate status | Location should point to | What the client may conclude |
|---|---|---|---|
| Primary resource creation finished | `201 Created` | Newly created primary resource | Resource creation is done; other business steps may remain pending. |
| Request accepted, processing continues | `202 Accepted` | **By convention**: operation/status resource if present | Final outcome unknown yet; tracking required. |
| Operation succeeded and returns representation without creating new resource | `200 OK` | Usually no `Location` needed | Succeeded per the operation's semantics. |
| Operation succeeded, no body returned | `204 No Content` | Usually no `Location` needed | Completed what the contract confirms; no body. |
| Direct client to another resource post-processing | `303 See Other` | URI of resource to GET | Another read target exists; follow redirect. |

**Important nuance:** If the request's actual purpose is to **create a job resource** and that job resource was created successfully, `201 Created` with the job's `Location` can also make sense, even though the underlying work the job represents has not completed. If the request is “generate this report” and processing is unfinished, `202` usually communicates incompleteness better. The contract must clarify **which resource** is considered created and **which part** of the workflow “success” refers to.

Do not pick `201` merely because a database ID was generated; nor pick `202` merely because an operation takes a few milliseconds. Choose based on the **client-facing guarantee** the server actually provides at response time.

## 7. 303 See Other: when the client should fetch the result at a different URI

An API may wish to direct a client after POST to a GET-able resource. `303 See Other` provides clear HTTP semantics for this: the response points to another resource, and after a POST, a user agent typically issues a **GET** to the new URI to retrieve the representation.

Example where a creation operation finished and the server does not send the result representation directly:

```http
HTTP/1.1 303 See Other
Location: /v1/reports/r_501
Cache-Control: no-store
```

The client executes:

```http
GET /v1/reports/r_501 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Another option is that after an operation succeeds, `GET /v1/operations/op_901` returns `303` to `/v1/reports/r_501` per a **specific contract**. In that case, the client must know that reading status in the final phase may redirect to the result resource rather than always returning status JSON.

### 7.1. Do not confuse 303 with 307 or 308

| Redirect status | Key characteristic | Risk if misused |
|---|---|---|
| `303 See Other` | Directs client to access another resource, typically via GET after POST | Unsuitable when the **POST request itself** must be replayed to the new address. |
| `307 Temporary Redirect` | Must not change method on automatic redirect | May replay POST/body to the new host; requires security and idempotency assessment. |
| `308 Permanent Redirect` | Preserves method; signals permanent redirection | Clients may cache the redirect, strongly affecting write commands. |
| `301`/`302` | Historical client behavior converting POST to GET | Should not be relied upon for ambiguous behavior in critical transactions. |

`Location` on `303` is a **retrieval target**, differing from `Location` on `201` which is the **identifier of the created resource**. If a system requires task tracking, redirecting immediately to a report that does not exist yet is a design prone to confusing `404` responses. Return the operation address first, then point the client to the result once completion is confirmed.

## 8. Location, Content-Location, Link, and URI fields in JSON

Four common ways of publishing addresses are not synonymous:

| Mechanism | Role | Example |
|---|---|---|
| **`Location`** | URI reference per status semantics, typically new resource for `201` or redirect target for `3xx` | `Location: /v1/orders/o_204` |
| **`Content-Location`** | URI associated with the **representation enclosed in the message** per HTTP, not a redirect directive | `Content-Location: /v1/orders/o_204` |
| **`Link` header** | Typed relation (*rel*) link between resources per RFC 8288 | `Link: </v1/operations/op_901>; rel="status"` per contract-defined relation |
| **Link or URL in body** | Data field defined by the API media type/schema | `"statusUrl": "/v1/operations/op_901"` |

### 8.1. Content-Location does not replace Location

In a `201` response, if `Content-Location` matches `Location`, there are specific HTTP implications that the enclosed representation is the current representation of the newly created resource. However, `Content-Location` describes the **representation**, not “poll here for progress”.

Example:

```http
HTTP/1.1 201 Created
Location: /v1/orders/o_204
Content-Location: /v1/orders/o_204
Content-Type: application/json

{"id":"o_204","status":"CREATED"}
```

Do not set `Content-Location: /v1/operations/op_901` just to tell the client where to poll when the body describes a different resource. When defining a tracking location, use `Location` per published API convention, a relational link, or a clearly documented status URL field.

### 8.2. Link relations can explicitly express relationship types

HTTP `Link` allows attaching a relation type to a URI. Standard relations have registered names (such as `self`, `next`); custom business relations should be properly defined, potentially using extension relation URIs. Never assume `rel="status"` is a universally understood standard across all software: if used in an API, document it and how clients should interpret it.

A response can advertise the tracking URL simultaneously in the body and via `Location` for convenience, but **those values must be consistent**. Do not provide three different URLs without explaining which is the operation, which is the result, and which is the representation.

## 9. Designing Location behind reverse proxies and API gateways

An application may be served publicly at:

```text
https://api.example.test/v1/orders
```

while the internal backend runs at:

```text
http://orders.internal:8080/orders
```

If the backend returns:

```http
HTTP/1.1 201 Created
Location: http://orders.internal:8080/orders/o_204
```

external clients cannot reach the internal URL, or the address leaks internal infrastructure layout. The gateway/reverse proxy must ensure the **public URI clients are permitted to use** appears in `Location`, via proper base URL configuration or controlled rewriting.

### 9.1. Constructing public URLs safely

- Prefer a **reliably configured public base URL** or root-relative paths starting with `/` when appropriate.
- If using `Forwarded`, `X-Forwarded-Proto`, or `X-Forwarded-Host` to determine scheme/host, trust only values set and sanitized by authorized proxies.
- Do not directly trust a client-supplied `Host` header to build `Location` pointing to arbitrary domains; this can lead to host header injection or unwanted redirects.
- When responses traverse multiple proxies, test that URIs reconstruct the correct scheme, host, base path, and query per contract.
- When generating absolute URLs, never accidentally emit `http://` for an API exposed only over HTTPS.

### 9.2. Do not concatenate paths from IDs when Location is provided

A client receiving:

```http
Location: /v1/tenants/t_9/orders/o_204
```

should not ignore it and call `/v1/orders/o_204` merely because it knows `id = o_204`. The target URI may encode tenant, version, path changes, or point to a dedicated trusted host. The client should resolve the URI reference in `Location` **within permitted host and access-control boundaries**.

### 9.3. Never treat arbitrary URIs as internal fetch targets

If a backend service automatically GETs any `Location` value returned by a partner without origin validation, it can be tricked into accessing internal addresses or sensitive endpoints (**SSRF**). Follow only URLs belonging to allowed services, enforcing redirect, credential, DNS, and destination controls per system security policy.

## 10. When responses are lost: Location alone is insufficient for recovery

Suppose a client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-intent-3a9ce4f2
Authorization: Bearer <access_token>

{"customerId":"c_17","items":[{"productId":"p_204","quantity":2}]}
```

The backend creates `o_204` and returns `201 Created` with `Location: /v1/orders/o_204`, but the response is lost before reaching the client.

**The client does not know `Location`**, even though the order was created. If the client resends POST with a new key, duplicate orders may occur. Therefore, beyond `Location`, an API needs a mechanism to **identify business intent** and look up outcomes:

- The client generates a stable `Idempotency-Key` **before the first attempt** and persists it durably.
- The server binds the key to the tenant, operation, and meaningful payload, preventing concurrent execution of two requests with the same key.
- When the client retries **the same intent with the same key/payload** within the contract window, the server does not create a second order and instead returns the previous result or a consistent tracking address.
- If the same key is reused with a different payload, the server must reject it per clear rules.
- If the system cannot determine the outcome, the client falls back to querying/reconciliation rather than guessing failure.

`Idempotency-Key` in these examples is a **convention committed to by the API**, not a header that automatically guarantees exactly-once processing for every POST. Document key retention duration and recovery procedures after key expiration.

### 10.1. Returning the identical response is only one option

On retry, the server might replay `201` and the original `Location`, or return `200` with the created resource or `202` with the running operation, **depending on the published contract**. What matters most is avoiding duplicate business side effects for the accepted intent and giving the client a way to learn the result URI.

### 10.2. Timeouts or 504 do not prove the operation did not occur

A gateway returning `504 Gateway Timeout` due to a slow upstream does not mean the backend rolled back. If `202` with `Location` was lost, the operation may still be running. In such cases, look up by the known key/client request ID or use reconciliation, rather than creating a second command simply because Location was not seen.

## 11. Tracking tasks: polling, backoff, and rate limits

After receiving `202` and a tracking address, the client typically uses **GET** to read status. Do not resend the task-creating POST on every check interval.

### 11.1. Bounded polling

```mermaid
flowchart TD
    A[POST creation request] --> B{Received 202 and tracking URL?}
    B -- Yes --> C[GET operation status]
    B -- No / timeout --> D[Lookup by key or reconcile]
    D --> C
    C --> E{Terminal state?}
    E -- SUCCEEDED --> F[GET result link if needed]
    E -- FAILED / CANCELLED --> G[Show final error and recovery steps]
    E -- PENDING / RUNNING --> H{Wait budget remaining?}
    H -- Yes --> I[Wait with backoff/jitter]
    I --> C
    H -- No --> J[Stop polling, save operation ID and show in-progress notice]
```

The diagram assumes cases where a lost response can still locate the operation via a persisted identifier. If the API lacks safe lookup, the client must not infer from `404` that no task exists. Once the wait budget expires, the UI should report “still processing; check back later” or follow a clear support flow.

### 11.2. Polling frequency guidelines

The contract should specify minimum or recommended intervals, backoff, maximum attempts, and concurrency limits. **Hypothetical** example:

```text
First GET status: after 2 seconds
Next check:       after 4 seconds
Next check:       after 8 seconds
UI wait limit:    60 seconds, then save ID to check later
```

This is merely an illustrative strategy, not a standard prescription for every API. If thousands of clients poll every 100 ms, the status endpoint may become overloaded even while main tasks run normally.

**`Retry-After`** carries specific HTTP standard semantics in cases like `503 Service Unavailable` and redirects; some APIs repurpose it as a **polling interval hint** in `202` or operation status responses. If adopting this pattern, document it as an **API convention**, rather than assuming every HTTP client automatically treats `Retry-After` on `202` as a standard poll schedule.

When receiving `429 Too Many Requests`, the client must adjust its cadence and honor `Retry-After` if supplied. On `503`, apply bounded retry/backoff and never fall back to re-sending POST “just to be sure” if the task was already accepted.

### 11.3. Can events or callbacks replace polling?

Yes. Some systems use webhooks, queues, or server-sent events to signal completion, though these too can arrive late, duplicate, or get lost. Even with callbacks, a **queryable status resource** remains valuable for recovering from disconnects and reconciliation. Consumers should process events idempotently, authenticate callbacks, and verify authoritative state when outcomes are critical.

## 12. Caching and metadata of created resources and status resources

### 12.1. Caching operation status

Status resources can change continuously; caching too long causes clients to keep seeing `PENDING` after completion. For user-scoped data, you can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"operationId":"op_901","status":"RUNNING"}
```

To reduce load via controlled caching, an API can expose `ETag` on operation status and let clients send `If-None-Match`. When unchanged, the server can return `304 Not Modified` per HTTP rules; the client reuses the matching stored representation. Define freshness duration, access control, and stale-data risk.

**Do not** assume `201` or `202` is cacheable by default for all users to share; obey `Cache-Control`, RFC 9111 rules, and privacy requirements. A response containing a private report URL or someone else's operation ID could leak data.

### 12.2. ETag of the result resource

A completed report may carry `ETag` or `Last-Modified` for client version checks, and appropriate `Content-Type`/`Content-Disposition` for file downloads. Metadata of the **result** differs from the **operation** status: an `ETag` on `/v1/operations/op_901` must not be confused with the validator of the file `/v1/reports/r_501`.

### 12.3. Expiring download URLs

If results live in object storage and the API returns a time-limited signed URL, document the validity window and renewal flow. Do not place long-lived signed URLs into logs or publicly cached responses. If a client misses downloading before the URL expires, the operation may still have succeeded; the client needs an authorized way to request a fresh download link.

## 13. Security of Location and status endpoints

### 13.1. Tracking addresses are also data to protect

An operation resource can reveal the requester, report name, filter criteria, transaction counts, or error codes. Therefore:

1. Require authentication appropriate to the data and service.
2. Enforce **object- and tenant-level authorization** on every `GET /operations/{id}`, even if IDs are hard to guess.
3. Do not treat possessing a URL as proof of authorization, unless intentionally designing capability URLs with dedicated safeguards.
4. Omit stack traces, tokens, sensitive internal identifiers, or unnecessary personal data from status bodies.
5. Apply rate limiting to polling, restrict ID enumeration, and control caching.

### 13.2. Location does not grant access permissions

Resource `/v1/reports/r_501` may have been created by user A while user B has no permission to view it. Obtaining `Location` from an old response or log does not elevate privileges. When a client follows the URL, the server must enforce identity checks and object policies at the target endpoint.

On cross-hostname redirects, **do not automatically forward `Authorization` or cookies**. Send credentials only to allowed origins; HTTP libraries vary in redirect behavior and must be tested. For signed expiring URLs, keep tokens in URLs confidential and prevent leakage via referrer/logs per policy.

### 13.3. Location through gateways must avoid open redirects and host spoofing

If a service reads a spoofable client header for the hostname and injects it into `Location`, responses can steer users to attacker-controlled domains. Determine the public base URL from secure configuration or trusted reverse-proxy metadata, and restrict redirect hosts. Never expose unauthorized internal URLs to clients.

## 14. Error codes and workflow edge cases

The statuses below must be defined by **which request context** applies: POST creating the request, or GET status/result.

| Status | In creation and tracking flow | What not to infer |
|---|---|---|
| `200 OK` | GET status succeeded or operation succeeded returning representation | `200` from GET status does not prove the operation `SUCCEEDED`. |
| `201 Created` | Primary resource creation succeeded | Does not mean payment, shipping, or background jobs all finished. |
| `202 Accepted` | Accepted for processing, not yet completed | Does not commit to final outcome; monitoring `Location` is an API convention if used. |
| `204 No Content` | Operation succeeded with no body | Client must not expect JSON after headers. |
| `303 See Other` | Points to another resource to read the outcome | Not an instruction to replay POST with the same body. |
| `400 Bad Request` | Request syntax or request rules invalid | Do not retry identically without fixing. |
| `401 Unauthorized` | Missing/invalid credentials | Do not skip authentication when following a `Location` URI. |
| `403 Forbidden` | No permission to access resource/operation | Do not treat task ID as an automatic access ticket. |
| `404 Not Found` | Not found or existence concealed | When looking up after a timeout, does not prove the initial request never happened. |
| `409 Conflict` | Idempotency key reused with different payload, or business conflict per contract | Do not blindly retry with the same data. |
| `410 Gone` | Tracking resource was purged and status is known unavailable | Does not mean the earlier business operation failed. |
| `429 Too Many Requests` | Polling too fast or quota exceeded | Adjust schedule, honor `Retry-After` if present. |
| `500`/`502`/`503`/`504` | Service or intermediary error | Do not conclude with certainty that resource creation/task rolled back. |

### Distinguishing GET status failure from FAILED task state

If `GET /v1/operations/op_901` succeeds and the body says `"status":"FAILED"`, that is **information about a failed task**. If the tracking system itself cannot query its store, it may return `503` or an appropriate error; in that case the client **does not yet have evidence of the final state**. Keep the two cases distinct in logs, metrics, and UI.

### Problem Details for synchronous errors

For error responses with a body, an API can use `application/problem+json` per RFC 9457:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Idempotency key already used with different input",
  "status": 409,
  "detail": "Use the original request for this key or create a new business intent."
}
```

However, Problem Details does not help when a **response is completely lost**. Key-based lookup and authoritative state sources remain core parts of the contract.

## 15. Compatibility when changing URLs or states

Clients may persist `Location` in databases, bookmarks, or background jobs. When changing URL structures, treat **published URIs as long-lived parts of the contract**.

Principles to reduce breakage:

- Avoid breaking existing created resource URIs when possible; if moving them, use controlled redirects when suitable, mindful of `303`/`307`/`308` differences and replayed methods.
- For short-lived operations, publish the expiration policy so clients do not expect infinite tracking.
- Avoid renaming `status` from `SUCCEEDED` to `DONE` without an enum evolution strategy; older clients may not recognize it.
- If `202`'s `Location` previously pointed to the operation, do not silently switch it to the result file URL while the work is still unfinished.
- A new `result` link can be added alongside an existing `statusUrl`, provided its relation and availability timing are documented.
- When using absolute URLs, account for staging/production environments, gateways, hostnames, and TLS during upgrades.
- When publishing contracts with OpenAPI, document response headers (`Location`), media types, `201`/`202` schemas, errors, redirects, and access requirements.

An **illustrative conceptual example** (not a complete OpenAPI spec):

```yaml
operation: requestReportExport
method: POST
path: /v1/report-exports
acceptedResponse:
  status: 202
  headers:
    Location: /v1/operations/{operationId}
  body:
    operationId: string
    status: PENDING
statusEndpoint:
  method: GET
  path: /v1/operations/{operationId}
  states: [PENDING, RUNNING, SUCCEEDED, FAILED]
  resultWhenSucceeded: /v1/reports/{reportId}
security:
  operationAccess: owner-or-authorized-tenant-role
recovery:
  idempotencyKey: required
  pollRate: bounded-by-contract
```

For real implementation, convert illustrative fields into valid schemas and responses in your chosen contract tool. Never document `Location` in specs while forgetting to test responses traversing the API gateway.

## 16. Common design mistakes

| Flawed design | Consequence | Improvement |
|---|---|---|
| POST creating order returns `201` with `Location` pointing to collection `/v1/orders` | Client cannot locate newly created order | Return URI of primary resource `/v1/orders/{id}`. |
| Task still pending yet server returns `201` with `Location` of uncreated file | Client GETs `404` and misinterprets as failure | Use `202` + tracking URL per contract, or clarify that a job resource was created. |
| Server returns `202` with no way to fetch outcome later | Client never knows if it succeeded/failed | Publish operation ID and status URL, or callbacks with recovery. |
| Client assumes every `202` `Location` is always the final resource | GETs wrong target or misreads state | Document clearly whether URI is **operation/status** or **result**. |
| Using `Content-Location` to indicate polling endpoint | Violates HTTP representation semantics | Use URL in body/`Location` by convention/`Link` with clear relation. |
| Backend returns `http://service.internal:8080/...` | Unreachable for client or leaks internal hostname | Generate public URIs via trusted config/gateway. |
| Client appends `o_204` after request URL instead of reading `Location` | Breaks prefixes/versions/tenants | Resolve URI references properly, honoring published targets. |
| GET status `200`/`FAILED` shown by UI as “Completed” | Confuses HTTP success with business outcome | Inspect `status` and final operation result. |
| Polling continuously every 100 ms | Overloads status service | Bounded polling, backoff/jitter, rate limits, events where suitable. |
| On POST timeout, generate a new key and resend | Risks creating duplicate resources/tasks | Reuse same idempotency key; lookup/reconcile. |
| GET operation by any ID without tenant check | Leaks other users' task states and data | Object-level authorization on every GET and result link. |
| Returning signed expiring result URL with public cache headers | Leaks access tokens and sensitive links | Configure proper cache/TTL and access controls. |

## 17. Contract testing checklist

Testing should go through the **public endpoint just as real clients do**, not merely calling internal services directly.

| Scenario | Expected check |
|---|---|
| POST creates resource successfully | `201`, `Location` identifies primary resource, GET works per permissions. |
| POST creates resource with unauthorized preset ID | Server assigns safe ID; client cannot arbitrarily control target URI. |
| Request has multiple side effects | `Location` identifies primary resource; body/links describe related resources when needed. |
| 201 response without body | Client still knows URI and does not expect JSON if contract omits it. |
| POST long-running task | `202`, tracking URL per convention, body clarifies work is unfinished. |
| GET status while running | `200` + `RUNNING`/`PENDING`, not treated as operation success. |
| GET status finished successfully | `SUCCEEDED` and result link GET-able per permissions. |
| GET status finished with failure | `FAILED` + structured error, distinct from GET status failure. |
| 303 redirect | `Location` points to result; client uses appropriate method. |
| Relative Location and through gateway | Resolves to proper external URI, no internal addresses leaked. |
| Location pointing to disallowed host | Client does not automatically send credentials or call internal targets. |
| POST committed yet response lost | Retry with same key/lookup avoids duplicates and recovers original URI. |
| POST same key with different payload | Rejected consistently, never returns wrong customer's data. |
| Concurrent/rapid polling | Bounded, avoids uncontrolled load spikes; handles `429`. |
| Expired operation retention | `404`/`410` per contract; does not claim task definitely failed. |
| Cross-tenant user accesses operation | Blocked from seeing status/metadata/results without permission. |
| Proxy domain and prefix changes | `Location` response still publishes valid client URL. |
| Result resource caching/ETag | Never mixes validators between operation and result; never publicly caches private data. |

### Testing with curl in a test environment

Creating a resource:

```bash
curl -i --max-time 10 \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-order-intent-001' \
  --data '{"customerId":"c_17","items":[{"productId":"p_204","quantity":2}]}' \
  'https://api.example.test/v1/orders'
```

Tracking an operation **already created in a test environment**:

```bash
curl -i --max-time 10 \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/operations/op_901'
```

`example.test` is an example domain. If a real API requires authentication, use securely managed credentials and never record real tokens in shell history or logs. Verify **status, `Location` header, body, and actual business state**; do not treat a test as passing solely because the response contains a URL string.

## 18. Scenario exercise: revenue report generation service

A development team implements an API:

```text
POST /v1/revenue-reports
GET  /v1/revenue-reports/{reportId}
GET  /v1/report-operations/{operationId}
```

Requirements: small reports can be generated immediately, while large reports take several minutes. Clients want to track progress, avoid duplicate reports on flaky networks, restrict viewing results to owners, and ensure URLs work behind a reverse proxy.

The team currently proposes:

- For all POSTs, return `201 Created`, `Location: /v1/revenue-reports/r_501` even before the worker creates the file.
- When a large report is not done yet, `GET /revenue-reports/r_501` returns `404`.
- Timed-out clients automatically resend POST with a new key.
- Any `202` response is treated as “report succeeded”.
- The backend sets `Location: http://reports.internal:8080/report/r_501`.
- `GET /report-operations/op_901` skips tenant checks because IDs are UUIDs.

**Answer the following:**

1. Propose appropriate statuses and `Location` values for immediate creation vs. background execution.
2. For background execution, design the status resource representation across `PENDING`, `RUNNING`, `SUCCEEDED`, and `FAILED`.
3. At which step could `303 See Other` be used, and how does it differ from `307`?
4. Why are `404` on the uncreated report URL or `504` from the gateway insufficient to prove the POST failed?
5. How should idempotency keys and lookup endpoints be used to recover when the POST response is lost?
6. Which tests prove internal URLs are not leaked, cross-tenant data is not exposed, and polling is bounded?
7. If the operation already `SUCCEEDED` yet the signed download URL expired, does that mean the task failed? What mechanism should be published?

**Suggested solutions:**

- **(1)** A finished report can return `201` + `Location: /v1/revenue-reports/r_501`. An unfinished task can return `202` + `Location: /v1/report-operations/op_901` **per documented convention**, with ID and status in the body.
- **(2)** Each operation has ID, status, and update timestamps; `SUCCEEDED` returns a link to the report; `FAILED` returns a structured reason code. `200` on GET status confirms only that reading succeeded.
- **(3)** `303` can direct the client to the completed report resource to GET. `307` preserves method/body on redirect, making it unsuitable for replacing a “POST then GET result” flow without specific justification.
- **(4)** Report nonexistence does not mean the task isn't running; `504` does not guarantee backend rollback. Clients must query status or reconcile.
- **(5)** The client generates a stable key per export intent before sending; the server binds key and payload, returning the same operation or result on retries within the committed window.
- **(6)** Test through the gateway to verify `Location` uses public HTTPS URLs with no internal hosts; verify cross-tenant GET on operation/result is blocked; verify excessive polling hits rate limiting.
- **(7)** No. The task remains `SUCCEEDED`; the client needs an authorized mechanism to fetch a fresh download URL or request result retrieval per contract and retention period.

**Extension exercise:** Write OpenAPI response definitions for `201`, `202`, and `303` (including `Location`, body, and error schemas); then write a test simulating “backend committed operation but gateway dropped the response” and verify the client recovers the exact `operationId`.

## 19. Conclusion

**`Location` is status-dependent metadata, not a URL with a fixed meaning across all responses.** With `201 Created`, it usually identifies the primary newly created resource; with `3xx`, it identifies the redirect target. With `202 Accepted`, an API **may intentionally use `Location` as a task tracking URI**, provided it documents that convention clearly and supplies a status schema so clients do not confuse acceptance with completion.

Good integration design goes beyond a single header: URIs must resolve properly through gateways, tracking resources need authorization and lifetimes, clients need bounded polling or suitable notifications, and write operations need intent identifiers/reconciliation to recover from lost responses. Test both **HTTP outcomes and business states**, because a missing response never proves the server did not perform the work.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (`201`/`202`/`303` statuses, `Location`, `Content-Location`, methods); [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) (relative URI references and resolution); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (link relations); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (error representation); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (documenting response headers and schemas); [W3C Trace Context](https://www.w3.org/TR/trace-context/) (cross-service tracing).
# 406, 412, 416, and 428: Mismatched Conditions or Capabilities

Not every rejected HTTP request suffers from syntax errors or invalid business fields. Sometimes a request is **completely valid**, yet the server **cannot provide the representation the client wants**, **a client-supplied precondition fails**, **a byte range cannot be satisfied**, or **the server requires the client to supply a precondition** before executing the operation.

The four status codes reflecting these scenarios are:

- **`406 Not Acceptable`:** No current representation matches the *proactive content negotiation* criteria in the request, and the server is unwilling to supply a default representation.
- **`412 Precondition Failed`:** At least one **HTTP precondition** sent by the client in the request evaluated to **false**.
- **`416 Range Not Satisfiable`:** The server cannot satisfy the requested set of byte ranges, or rejects an unreasonable range set.
- **`428 Precondition Required`:** The origin server requires the request to be **conditional**, typically to prevent overwriting data during concurrent updates.

This topic belongs to the **Status Codes** chapter of the HTTP request–response module. To read these four codes accurately, examine the full journey comprising **URL, method, request headers, response headers, body, HTTP version, caching, and connection**; the exact same status code is only fully meaningful once you know which headers the request sent.

> **Remember:** `406` is about the **desired response representation**; `412` is **a precondition was sent and evaluated false**; `416` is **requested data range cannot be supplied**; `428` is **missing a precondition required by the server**.

## 1. Quick Comparison Table

| HTTP Status | Core Issue | Request Headers Worth Checking | Client Action to Consider |
|---|---|---|---|
| **`406 Not Acceptable`** | Server lacks a representation matching selection criteria and declines to return a default | `Accept`, `Accept-Language`, `Accept-Encoding` | Relax or adjust desired representation criteria |
| **`412 Precondition Failed`** | A sent HTTP precondition **evaluated false** | `If-Match`, `If-None-Match`, `If-Unmodified-Since`, `If-Modified-Since` | Fetch latest metadata/resource and decide how to resolve the conflict |
| **`416 Range Not Satisfiable`** | Range cannot be satisfied or range set was rejected | `Range`, sometimes `If-Range` | Read `Content-Range`, verify size, and adjust byte requests |
| **`428 Precondition Required`** | Request **lacks a precondition** required by the server | Missing `If-Match` or equivalent API condition | Fetch validator, then resend a conditional request |

All four belong to **`4xx Client Error`**. Still, do not assume the bug is necessarily in client code: for example, `406` can happen because the server does not yet support a required format; `428` reflects a safety policy when multiple users edit the same resource.

### One Endpoint, Four Different Issues

Suppose an API supports resource `/api/documents/42`. Different requests can yield:

```text
GET /api/documents/42
Accept: application/xml
  -> 406, if the server only serves JSON and declines to return a default

PUT /api/documents/42
If-Match: "doc-v3"
  -> 412, if the current resource has ETag "doc-v4"

GET /api/documents/42/file
Range: bytes=1000000-
  -> 416, if the file is 800,000 bytes long and no range is satisfiable

PUT /api/documents/42
(no If-Match or API-required precondition)
  -> 428, if the server mandates conditional updates
```

These arrows are **illustrative scenarios**, not an assertion that servers must evaluate checks in this order. A request can also fail authentication, authorization, missing URI, or unsupported media type before these checks apply.

## 2. `406 Not Acceptable`: No Matching Representation to Return

**Content negotiation** is the process of choosing an appropriate representation for a response. A resource may have JSON, HTML, or XML versions, multiple languages, or multiple content codings. Clients state what they **want to receive** via request headers such as `Accept`, `Accept-Language`, and `Accept-Encoding`.

`406 Not Acceptable` indicates that the origin server does not have a **current representation** matching the received *proactive negotiation* criteria, **and is unwilling to send a default representation** instead. A server may choose to return a default representation rather than `406` if policy permits; sending a narrow `Accept` value alone does not automatically force every server to return `406`.

### Example: Client Wants Only XML, Server Supports Only JSON

Client:

```http
GET /api/products/42 HTTP/1.1
Host: api.example.test
Accept: application/xml

```

The server only represents this resource as `application/json` and refuses to return JSON as a fallback default:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/representation-unavailable",
  "title": "Requested representation is not available",
  "status": 406,
  "detail": "This resource currently only provides application/json.",
  "availableMediaTypes": ["application/json"]
}
```

The JSON body in this example describes the **error**, not an `application/xml` representation of the product. `availableMediaTypes` is an **extension field defined by this illustrative API**, not a mandatory HTTP field. A `406` response can include a body explaining the error or listing available representations. Selecting the format of the error response itself also follows the API contract and content negotiation policy.

If the client can accept JSON, it sends a new request:

```http
GET /api/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

And the server can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: public, max-age=60

{"id":42,"name":"HTTP Guide"}
```

`Vary: Accept` signals that representation selection depended on `Accept`; caches must factor in this request header when looking up reusable stored responses.

### `Accept` Syntax and Quality Factor `q`

Clients can declare multiple acceptable representations:

```http
Accept: application/json, text/html;q=0.8, */*;q=0.1
```

In this example:

- `application/json` has the default priority `q=1`.
- `text/html;q=0.8` has a lower priority.
- `*/*;q=0.1` permits other media types at low priority.
- `q=0` indicates that the corresponding choice **is not acceptable** per header matching rules.

The server evaluates criteria, specificity, and `q` weights per `Accept` rules when choosing a representation. Never assume "whichever appears first wins"; matching also depends on specificity, media range parameters, and `q`.

### `Accept-Language` and `Accept-Encoding`

Example:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: vi, en;q=0.6
Accept-Encoding: gzip, identity;q=0.5

```

The client prefers Vietnamese over English and accepts the listed content codings. If the server only offers another language, **not every system is forced to return `406`**: some servers fall back to a default language to keep content accessible. That policy should be documented clearly and reflected accurately via `Content-Language`/`Vary` when used.

`Accept-Encoding` states which **response encodings** the client accepts; unlike `Content-Encoding` on a **request**, which declares how the client encoded the outbound body. Rejecting a request's content coding usually relates to `415 Unsupported Media Type`, not `406`.

### `406` vs. `415 Unsupported Media Type`

| Element | What Is the Client Describing? | Dedicated Error |
|---|---|---|
| `Accept: application/xml` | Wants to **receive an XML response** | **`406`** may fit if server cannot satisfy and returns no default |
| `Content-Type: application/xml` | Body the client **is sending** is XML | **`415`** if endpoint does not accept XML requests |
| `Accept-Encoding: gzip` | Client accepts gzip-encoded response | Part of response content negotiation; does not itself cause `415` |
| `Content-Encoding: br` | Request body is Brotli-compressed | **`415`** may fit if server cannot decode that request coding |

Never try to fix `406` by blindly changing request `Content-Type` when the mismatch is in **response** selection criteria. On bodyless `GET` requests, request `Content-Type` is usually unnecessary anyway.

## 3. `412 Precondition Failed`: Precondition Sent and Evaluated False

HTTP lets clients send a **conditional request** so the server executes the action only if a resource condition holds. The goal is to avoid acting on stale data, protect concurrent updates, and reuse caches.

`412 Precondition Failed` indicates that **one or more conditions given in the request header fields evaluated to false**. The core difference from `428` is that **the request included a precondition, yet the precondition failed**.

### Complete Example: Updating Based on ETag

Step 1, client reads the resource:

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-42-v5"
Cache-Control: private, no-store

{"id":42,"title":"HTTP Document","content":"Version 5"}
```

The client saves **ETag `"doc-42-v5"`** of the representation it just read. While the client is editing, someone else updates the document to **v6**. The first client submits its edit based on v5:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "doc-42-v5"

{"id":42,"title":"HTTP Document","content":"Edit by User A"}
```

The server sees that the current representation has ETag `"doc-42-v6"`, which does not match the sent `If-Match`. It can return:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-document",
  "title": "Document version no longer matches",
  "status": 412,
  "detail": "The document has changed since you last read it.",
  "action": "Reload the latest version and review before saving."
}
```

`action` is an optional field under this illustrative API contract, not a mandatory standard field. **Do not simply overwrite with the new ETag upon seeing `412`**: your payload may clobber someone else's changes. The client should fetch the current version, compare/merge, or prompt the user to resolve the conflict.

### `If-Match` Uses Strong ETag Comparison

`If-Match` uses **strong comparison**. Because updates require reliable equivalence guarantees, a **weak ETag** like `W/"doc-42-v5"` fails strong comparison against a strong ETag, even if the quoted string looks identical.

```http
If-Match: "doc-42-v5"
```

The value `If-Match: *` means the condition holds only if **any current representation exists** for the resource. It helps avoid replacing a nonexistent resource, yet **does not fully prevent lost updates** when multiple users edit an existing resource. To avoid overwriting a version you read, use a **specific strong ETag**.

### `If-Unmodified-Since`

When no suitable ETag exists, a client can use the last-modified timestamp:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Unmodified-Since: Sun, 29 Nov 2026 08:40:00 GMT

{"id":42,"title":"New version"}
```

If the resource was modified **after the stated time**, the precondition can fail and the server returns `412`. Time-based validators have resolution and clock limitations, so **strong ETags are usually preferable** for precise concurrency control. When a request includes `If-Match`, the server must **ignore `If-Unmodified-Since`** per precondition precedence rules.

### `If-None-Match`: `304` for `GET`, `412` for Writes

`If-None-Match` uses **weak comparison** to ask whether the current representation **does not match** any known ETags.

For example, a client wants to re-read only if content changed:

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
If-None-Match: "doc-42-v5"

```

If the current representation still matches and other conditions hold, the server returns **`304 Not Modified`**, allowing reuse of the cached entry.

Conversely, if the client sends:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json

{"id":42,"title":"Create only if absent"}
```

... then if the resource **already exists**, `If-None-Match: *` fails and typically yields **`412 Precondition Failed`**, not `304`. This is the **create-if-absent** control pattern when an API allows `PUT` to create resources at client-specified URIs.

| Precondition | Common Purpose | When Unsatisfied |
|---|---|---|
| `If-Match: "v5"` | Update only if still at the exact read version | **`412`** |
| `If-Match: *` | Act only if a current representation exists | **`412`** if absent |
| `If-Unmodified-Since: <HTTP-date>` | Act only if unmodified since known time | **`412`** |
| `If-None-Match: "v5"` on `GET`/`HEAD` | Fetch representation only if different from stored copy | **`304`** if matched |
| `If-None-Match: *` on `PUT` | Create only if resource does not yet exist | **`412`** if already exists |
| `If-Modified-Since: <HTTP-date>` on `GET`/`HEAD` | Fetch if modified since known time | **`304`** if unchanged |

**Not every failing conditional request returns `412`.** Method semantics and evaluation order determine whether `304` or `412` applies. Servers only evaluate preconditions when the request otherwise qualifies under HTTP Semantics; a request already rejected for another reason may return another code without evaluating preconditions.

### Precondition Precedence: Never Combine Arbitrarily with `AND`

RFC 9110 defines the **evaluation order for preconditions**. Key points:

1. `If-Match` takes priority when present; `If-Unmodified-Since` is then ignored.
2. `If-None-Match` is evaluated before `If-Modified-Since`; when `If-None-Match` is present, `If-Modified-Since` is ignored.
3. `If-Range` is not a precondition that triggers `412`; it decides whether to serve a `Range` or the full representation.

Never use `412` to report malformed JSON syntax, missing permissions, or oversized payloads. Other HTTP codes describe those issues much better.

## 4. `428 Precondition Required`: Server Demands Conditional Updates

`428 Precondition Required` (defined in **RFC 6585**) means the origin server **requires the request to be conditional**. It is commonly used to prevent **lost updates** — where someone saves edits based on an old version and accidentally overwrites another user's changes.

Key distinction:

- **`428`:** The required precondition is missing, or the request fails to meet the contract's conditionality requirement.
- **`412`:** An HTTP precondition was supplied, yet **evaluated to false**.

### How Does a Lost Update Happen?

Suppose a document is at version `v5`:

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as Server
    participant B as Client B
    A->>S: GET /documents/42
    S-->>A: 200 + ETag "v5"
    B->>S: GET /documents/42
    S-->>B: 200 + ETag "v5"
    B->>S: PUT + If-Match "v5"
    S-->>B: 204 (saved new version v6)
    A->>S: PUT + If-Match "v5"
    S-->>A: 412 Precondition Failed
    Note over A,S: Does not overwrite B's edit
```

If the server did not require a precondition and check ETag, Client A could save edits built on v5 right over v6, causing **Client B's update to be lost**. Requiring `If-Match` upfront mitigates this risk.

### Example: `PUT` Missing `If-Match` Receives `428`

Client sends:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"id":42,"title":"Client-edited version"}
```

The API mandates that `PUT` updates carry a strong ETag in `If-Match`. Because the request has no precondition, the server returns:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Precondition required",
  "status": 428,
  "detail": "Updating a document requires sending the If-Match header with the current ETag."
}
```

`428` **does not itself carry the current version** and does not obligate the server to put the ETag inside the error body. The client can `GET` the resource to acquire the latest copy and strong ETag, then decide to submit a conditional update.

### Proper Sequence: `428` → GET ETag → Conditional PUT

```text
PUT /api/documents/42 without If-Match
    -> 428 Precondition Required

GET /api/documents/42
    -> 200 OK, ETag: "doc-42-v5"

PUT /api/documents/42, If-Match: "doc-42-v5"
    -> 204 No Content (if condition still holds and update succeeds)
    -> 412 Precondition Failed (if resource changed before saving)
```

Getting an ETag from `GET` **does not guarantee** the subsequent `PUT` will succeed: the resource can change between those two requests. That is exactly why the server must compare the validator **atomically right before applying the update**, using appropriate backend concurrency primitives.

### `428` Is Not a Default Behavior on Every Server

HTTP does not force every write endpoint to return `428` when `If-Match` is absent. This is an **origin server/API policy**; an endpoint may allow unconditional writes, use a version field in the body, or apply another concurrency scheme. If using `428`, the response **should explain how to resubmit a valid request**, and the API docs must clarify accepted preconditions/validators.

**Special caching rule:** Under RFC 6585, a response with status **`428 MUST NOT be stored by a cache`**. This rule is intrinsic to `428`; `Cache-Control: no-store` in the example merely reinforces intent and is not required for the storage prohibition to apply.

## 5. `416 Range Not Satisfiable`: Requested Byte Slice Cannot Be Served

HTTP supports **byte range requests** so clients fetch only part of a representation: resuming the tail of a file, seeking video, or reading blocks of a large binary. The client sends `Range`, and the server can return:

- **`206 Partial Content`** if it satisfies one or more ranges.
- **`200 OK`** if it ignores `Range` or must send the full representation (e.g., `If-Range` mismatch).
- **`416 Range Not Satisfiable`** when the range set cannot be satisfied per protocol semantics.

### Example: 1,000-Byte File, Client Asks From Byte 1,000

Suppose `/files/report.bin` is **1,000 bytes** long, so valid byte indices run from **0 through 999**. Request:

```http
GET /files/report.bin HTTP/1.1
Host: static.example.test
Range: bytes=1000-

```

The request has zero bytes overlapping the current representation. The server can return:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

In `Content-Range: bytes */1000`:

- **`*`** before `/` means **no byte range is being returned**.
- **`1000`** is the **complete length of the current representation** in bytes.
- Never read `*/1000` as "bytes 0 to 1000" or "received 1000 bytes."

RFC 9110 recommends that a server generating `416` for a byte-range request send `Content-Range` with the current complete length, if known. This header helps the client adjust offsets. `416` can have an explanatory body, though it is **optional**; the example uses `Content-Length: 0` for an empty body.

### Byte Ranges Are Zero-Based and Inclusive

For a 1,000-byte file:

| `Range` in Request | Interpretation | Result When Server Satisfies Single Range |
|---|---|---|
| `bytes=0-99` | First 100 bytes | `206`, `Content-Range: bytes 0-99/1000` |
| `bytes=900-999` | Last 100 bytes | `206`, `Content-Range: bytes 900-999/1000` |
| `bytes=500-` | From byte 500 to end | `206`, `Content-Range: bytes 500-999/1000` |
| `bytes=-100` | Last 100 bytes | `206`, `Content-Range: bytes 900-999/1000` |
| `bytes=999-999` | Final single byte | `206`, `Content-Range: bytes 999-999/1000` |
| `bytes=1000-` | Starts past the final byte | May return **`416`**, `Content-Range: bytes */1000` |

`bytes=-100` is a **suffix range** of the last 100 bytes, **not a negative byte index**. If the suffix length exceeds the file size, the served portion can be the entire file. With `first-last`, both bounds are inclusive; actual bytes equal `last - first + 1` when fully inside the representation.

### Multiple Ranges, Overlapping Ranges, and Resource Protection

A request can contain:

```http
Range: bytes=0-99,400-499
```

If one or more ranges are satisfiable and the server chooses to serve them, the response can be `206` with **`multipart/byteranges`** for multiple parts. Do not return `416` simply because **one** element in the list falls out of bounds while another range is satisfiable; the server can also coalesce or adjust ranges per HTTP rules.

Servers can reject range sets containing too many tiny, overlapping, or abusive ranges to mitigate resource exhaustion. Hence `416` **does not strictly prove the file has zero matching bytes**; sometimes the server rejected an **unreasonable range set**.

### `Range` Only Applies to `GET`

Under HTTP Semantics, **servers must ignore `Range` on methods other than `GET`**. Do not expect `PUT` with `Range` to perform a "partial update" or return `416`; partial resource updates need their own contract, such as `PATCH` with an appropriate media type.

### `If-Range` Mismatch Does Not Trigger `412`

When resuming a download, clients should use a validator to avoid splicing slices from different versions:

```http
GET /files/report.bin HTTP/1.1
Host: static.example.test
Range: bytes=500-
If-Range: "report-v3"

```

If the current ETag is still `"report-v3"` and the range is satisfied, **`206`** can be returned. If the representation changed to `"report-v4"`, `If-Range` fails to match and the server **ignores `Range`**, returning **`200 OK` with the full representation** if the request succeeds. **Never return `412` just because `If-Range` did not match**.

`If-Range` differs from `If-Match`: one controls whether to receive a **byte slice** or the full copy, while the other is a **precondition** for executing the request. For ETag-based `If-Range`, use a **strong validator**, never a weak ETag like `W/"report-v3"`, to splice bytes safely.

### Content Coding Changes Byte Offsets

If a representation is encoded with `gzip` via `Content-Encoding`, byte ranges count over the **byte stream of the selected representation**—that is, potentially the compressed bytes, not character offsets of the decompressed text. HTTP libraries sometimes decompress responses automatically before passing the body to application code, causing received byte lengths to differ from wire-level ranges.

When implementing resume/download logic, match `Content-Range`, `ETag`, `Content-Encoding`, `Vary`, and byte offsets for the **exact same representation**. Never blindly concatenate responses from different variants.

## 6. Separating the Four Codes with a Decision Flowchart

```mermaid
flowchart TD
    A[Valid request reaches server] --> B{Issue with response Accept criteria?}
    B -->|Yes, no matching representation and no default returned| C[406 Not Acceptable]
    B -->|No| D{GET requested an unsatisfiable Range?}
    D -->|Yes or range set rejected| E[416 Range Not Satisfiable]
    D -->|No| F{Server requires request to carry a precondition?}
    F -->|Yes, yet required precondition is missing| G[428 Precondition Required]
    F -->|No or present| H{HTTP precondition evaluated false?}
    H -->|Yes| I[412 Precondition Failed]
    H -->|No| J[Evaluate method, auth, data, and outcome]
```

This diagram is a **learning tool for classification**, **not** a mandatory check order enforced on servers. Under HTTP, precondition evaluation has a standard ordering and also depends on the outcome of normal checks before `Range` is processed; a request with multiple issues may receive whichever status corresponds to the step where the server rejected it early.

### Comparing Four Requests Side by Side

| Request | Server State | Code Reflecting the Exact Issue |
|---|---|---|
| `GET /products/42`, `Accept: application/xml` | JSON only and server refuses default | **`406`** |
| `PUT /documents/42`, `If-Match: "v3"` | Resource is currently at `"v4"` | **`412`** |
| `GET /files/a.bin`, `Range: bytes=2000-` | File is 1,000 bytes | **`416`** |
| `PUT /documents/42` with no `If-Match` | Server mandates conditional updates | **`428`** |

Changing a single detail changes the code: if `PUT` sends the **right** `If-Match`, the request can succeed; if `GET` has a matching `If-None-Match`, the server can return `304`; if `Range` is valid, the server can return `206`.

## 7. Codes Easily Confused with `406`/`412`/`416`/`428`

| Code | Why Easily Confused? | Quick Distinction |
|---|---|---|
| **`400 Bad Request`** | Bad request input | Syntax/framing/malformed request; not specialized for content negotiation or preconditions |
| **`401 Unauthorized`** | Server refuses execution | Lacks valid auth credentials; includes `WWW-Authenticate` per HTTP |
| **`403 Forbidden`** | Valid request rejected | Permissions/policy refusal, not necessarily a mismatched condition header |
| **`404 Not Found`** | Unable to fetch resource | Current representation not found or concealed |
| **`406 Not Acceptable`** | No representation matching client preference | Negotiating **response** via `Accept`, etc. |
| **`409 Conflict`** | Conflict during update | Conflicts with current resource state; not necessarily a failed HTTP precondition header |
| **`412 Precondition Failed`** | Updating from stale data | A **supplied precondition** failed |
| **`415 Unsupported Media Type`** | Incompatible media type | Format or coding of **request content** is unsupported |
| **`416 Range Not Satisfiable`** | Unable to fetch data | Requested byte slice cannot be satisfied |
| **`428 Precondition Required`** | Server demands something before write | **Missing precondition** required by server |
| **`304 Not Modified`** | Involves conditions and ETag | Conditional `GET`/`HEAD` matched cached entry: reuse stored body |
| **`206 Partial Content`** | Involves Range | Server **delivered the requested byte slice** |

### `409`, `412`, and `428` in Concurrent Updates

Suppose two people edit the same document:

- Request lacks a precondition, and server **requires** `If-Match`: **`428`**.
- Request includes `If-Match`, yet the version changed: **`412`**.
- Request passes preconditions yet conflicts with **business state**, such as moving a `shipped` order back to `draft`: **`409`** may fit.

Do not force every conflict into `412` when the request **never had a failing HTTP precondition**. Conversely, when `If-Match` mismatches, `412` explains the cause more precisely than a generic `409` in many APIs.

## 8. Reading Request/Response Headers in Their Proper Roles

| Header | Direction | Related To | How to Read |
|---|---|---|---|
| `Accept` | Request | **`406`** | Media types client wants to receive |
| `Accept-Language` | Request | **`406`** | Languages client prefers for the representation |
| `Accept-Encoding` | Request | Content negotiation | Response content codings client accepts |
| `Content-Type` | Request/response | **`415`** or body description | Media type of the **body sent in that same direction** |
| `If-Match` | Request | **`412`**, **`428`** | Precondition requiring matching strong ETag |
| `If-Unmodified-Since` | Request | **`412`** | Execute only if unmodified after stated time |
| `If-None-Match` | Request | **`304`/`412`** | Cache revalidation or create only if absent |
| `ETag` | Response | **`412`/`428`**, caching | Representation validator assigned by server |
| `Range` | Request | **`206`/`416`** | Byte ranges client wants to fetch |
| `If-Range` | Request | **`206`/`200`** | Apply Range only if validator matches |
| `Content-Range` | Response | **`206`/`416`** | Byte slice delivered or complete length when unsatisfiable |
| `Accept-Ranges` | Response | Byte ranges | Server advertises byte range support, usually `bytes` |
| `Vary` | Response | **`406`** and caching | Request headers participating in representation selection |
| `Cache-Control` | Response/request | Caching | Rules for storing and reusing responses |

### Status Codes Do Not Replace Header Information

You cannot tell how long a file is from `416` **without an appropriate `Content-Range`**. You cannot tell from `406` alone whether XML or Vietnamese was missing. You cannot tell whether `412` failed on `If-Match` or `If-Unmodified-Since` without reading the request. And `428` does not obligate a server to accept a specific precondition type if the API contract does not document it.

### Response Bodies Are a Design Choice

`406`, `412`, `416`, and `428` **may carry response bodies**. An API can use **`application/problem+json`** per RFC 9457, for example:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-failed",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "ETag of the current resource does not match.",
  "requestId": "req-c42"
}
```

`requestId` is an **API-specific extension field**, not a mandatory Problem Details field. Error messages must never leak private data, resource versions the caller lacks permission to see, or sensitive internal system details.

## 9. Caching and Content Negotiation: Avoiding Stale or Wrong Cached Entries

### `406` and Variants

A resource can have JSON and HTML representations:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept: text/html

```

```http
HTTP/1.1 200 OK
Content-Type: text/html
Vary: Accept
Cache-Control: public, max-age=120

<h1>Help</h1>
```

Another client sending `Accept: application/json` must receive the **corresponding representation** from cache/server, rather than erroneously getting the stored HTML copy. `Vary: Accept` tells caches to key responses by the request header that drove selection. Similarly, selecting by language or content coding may require `Vary: Accept-Language` or `Vary: Accept-Encoding`.

A `406` does not prove the URL has no resource at all; it only describes **ability to satisfy the current request's representation criteria**. Whether an error response is cacheable depends on method, `Cache-Control`, RFC 9111 rules, and application policy; never assume every `4xx` is always uncacheable or always cacheable.

### `412` and Validators

`ETag` is typically stored by caches alongside representations for conditional requests. Yet a `412` response after `PUT` **must never let the client treat its edited payload as saved**. When current content is needed, send `GET` again and verify access rights, ETag, and returned body; never rely on a stale copy to confirm an update succeeded.

### `428` Has an Explicit Storage Prohibition

Per RFC 6585, a **`428 Precondition Required` response MUST NOT be stored in a cache**. Any intermediary cache must honor that prohibition. Distinguish this from `Cache-Control: no-cache`: `no-cache` **does not forbid storage**, instead requiring revalidation before reuse; `428` has its own status-specific storage ban.

### `416` and Data Across Versions

If a client already downloaded the first 1,000 bytes of version A, and the server swaps in a shorter version B, `Range: bytes=1000-` may return `416`. The client **must not conclude** the download is complete merely because total length in `Content-Range` equals previously downloaded bytes: verify that **validator and representation** still match.

## 10. Hands-On Practice with `curl`

The `example.test` URLs below are illustrative only; replace them with real APIs/resources. Exact returned codes depend on server configuration and endpoint policies.

```bash
# 406: request XML even though test API may only return JSON.
curl -i \
  -H 'Accept: application/xml' \
  https://api.example.test/api/products/42

# Change Accept to permit JSON.
curl -i \
  -H 'Accept: application/json' \
  https://api.example.test/api/products/42

# Fetch the resource and inspect the current ETag.
curl -i \
  https://api.example.test/api/documents/42

# 428: send PUT without If-Match when the API requires conditional updates.
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  --data '{"title":"New revision"}' \
  https://api.example.test/api/documents/42

# 412: send an old ETag to demonstrate a failed precondition.
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "doc-42-old"' \
  --data '{"title":"New revision"}' \
  https://api.example.test/api/documents/42

# 416: request bytes past the illustrative file size.
curl -i \
  -H 'Range: bytes=1000000-' \
  https://static.example.test/files/small.bin
```

**Practice warning:** `PUT` can mutate live data if the ETag matches or the server permits unconditional updates. Only run write commands against **test environments/resources you are authorized to modify**, and adapt values to the real API. Never assume `If-Match: "doc-42-old"` is guaranteed to fail if the test server happens to hold that ETag.

`curl -i` prints response headers and body; `curl -v` reveals method, request headers, protocol, and connection details. When using `curl -I`, you are sending **`HEAD`**, not `GET`. `Range` applies only to `GET`, so `HEAD` is not the way to test `206`/`416` partial downloads.

### Four Responses to Recognize in Logs

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"title":"Representation unavailable","status":406}
```

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Version mismatch","status":412}
```

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

With `428`, the response should guide the client to add the precondition:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Precondition required","status":428,"detail":"Send If-Match."}
```

## 11. JavaScript Fetch: Inspecting Status Before Reading Body

In browsers, `fetch()` **does not reject its Promise just because HTTP status is `4xx` or `5xx`**. Check `response.status`, `response.ok`, and `Content-Type` before parsing JSON. DNS, TLS, CORS, or connection drops can reject the Promise and leave **no HTTP response readable by JavaScript**.

### Example: Conditional Update Request

```js
async function updateDocument(id, newDocument) {
  const url = '/api/documents/' + encodeURIComponent(id);

  // Read current version and validator.
  const current = await fetch(url, {
    headers: { Accept: 'application/json' },
    cache: 'no-store'
  });
  if (!current.ok) {
    throw new Error('Unable to read document: HTTP ' + current.status);
  }

  const etag = current.headers.get('ETag');
  if (!etag || etag.startsWith('W/')) {
    throw new Error('API did not provide a strong ETag for safe updates');
  }

  // Real apps must let the user compare/edit the current version
  // before constructing newDocument and sending PUT.
  const response = await fetch(url, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/problem+json, application/json',
      'If-Match': etag
    },
    body: JSON.stringify(newDocument)
  });

  if (response.status === 428) {
    return { kind: 'missing_required_precondition' };
  }
  if (response.status === 412) {
    // Do not silently swap ETag and replay the stale body.
    return { kind: 'version_conflict', action: 'reload_and_review' };
  }
  if (!response.ok) {
    throw new Error('Update error: HTTP ' + response.status);
  }

  // 204 has no response body.
  return { kind: 'saved', status: response.status };
}
```

This snippet demonstrates **fetching ETag then sending `If-Match`**, not a full editor: `newDocument` must come from editing a version the user read and reviewing conflicts if any arise. If `PUT` succeeds and returns `200` with a JSON body, the app can read it per contract; this example only returns result metadata. A `PUT` request may be processed before the client loses connectivity, so retrying when **no response was received** requires idempotency and API policy checks.

If the API is cross-origin, browsers may need `Access-Control-Expose-Headers: ETag` for JavaScript to read `ETag`. Sending `If-Match` cross-origin can also trigger a **CORS preflight**, which the server must handle properly. CORS **never** replaces authentication/authorization.

### Example: Distinguishing `406` and `416` When Reading Data

```js
async function requestPart(url) {
  const response = await fetch(url, {
    headers: {
      Range: 'bytes=500-999',
      Accept: 'application/octet-stream'
    }
  });

  if (response.status === 406) {
    return { kind: 'representation_not_acceptable' };
  }
  if (response.status === 416) {
    return {
      kind: 'range_not_satisfiable',
      contentRange: response.headers.get('Content-Range')
    };
  }
  if (response.status === 206) {
    return {
      kind: 'partial_content',
      contentRange: response.headers.get('Content-Range'),
      bytes: await response.arrayBuffer()
    };
  }
  if (response.status === 200) {
    // Server may ignore Range and return the full representation.
    return { kind: 'full_content', bytes: await response.arrayBuffer() };
  }
  throw new Error('HTTP ' + response.status);
}
```

This example only branches on outcomes and **is not a file-assembly library**: never concatenate bytes across responses without verifying strong validators, encoding, total length, byte offsets, and browser auto-decompression risks. On cross-origin responses, reading `Content-Range` in JavaScript may require `Access-Control-Expose-Headers: Content-Range`.

## 12. Java `HttpClient`: Preconditions and Response Headers

In Java 11+, `java.net.http.HttpClient` supports sending `If-Match` and inspecting statuses/headers directly. The example below uses a hardcoded ETag to illustrate; production applications must fetch the validator from a prior valid `GET`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ConditionalUpdateExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        URI uri = URI.create("https://api.example.test/api/documents/42");

        String etag = "\"doc-42-v5\""; // Obtained from a prior GET response.
        String json = "{\"title\":\"Update document\"}";

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("Content-Type", "application/json")
            .header("If-Match", etag)
            .PUT(HttpRequest.BodyPublishers.ofString(json))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        switch (response.statusCode()) {
            case 412:
                System.out.println("Stale ETag: reload and resolve conflict");
                break;
            case 428:
                System.out.println("Server requires an additional precondition per contract");
                break;
            case 200:
            case 204:
                System.out.println("Update succeeded");
                break;
            default:
                System.out.println("HTTP " + response.statusCode());
        }
    }
}
```

Run this example **only in test environments**, as `PUT` can modify data. `HttpClient` can throw exceptions on connection errors or timeouts, leaving **no `HttpResponse` to inspect**; never misclassify transport exceptions as `412` or `428`.

## 13. Diagnosing Issues in Browsers, Proxies, and Production Systems

An HTTP request can traverse **browser → CDN → gateway → origin server → database**. Thus, issues can surface at different layers:

| Observation | Likely Cause | How to Verify |
|---|---|---|
| Client gets `406` with `Accept: application/xml` | Origin lacks or disallows XML representation | Compare `Accept` against endpoint's published media types |
| Client gets `412` when updating | Validator mismatch | Inspect `If-Match`, ETag from prior `GET`, and current resource state |
| Client gets `428` despite sending `If-Match` | API expects another condition, or gateway stripped the header | Inspect actual request at gateway/origin and endpoint docs |
| Client gets `416` when resuming | Offset past EOF or resource changed size | Read `Content-Range: bytes */N`, validator, and Content-Encoding |
| Status code disagrees with app logs | Gateway/CDN rejected early | Match correlation ID and response headers across hops |
| Browser reports only CORS error | JavaScript blocked from reading response or preflight failed | Check `OPTIONS`, CORS headers, and whether main request went out |
| Browser still receives stale content | Cache/revalidation or service worker | Inspect `Cache-Control`, `Vary`, ETag, Network tab, and cache source |
| `fetch()` rejects on network drop | Likely no HTTP response | Inspect DNS/TLS/TCP/HTTP stream and timing of failure |

In HTTP/1.1, status appears on the status line, e.g., `HTTP/1.1 412 Precondition Failed`. In **HTTP/2/HTTP/3**, status is conveyed via the `:status` pseudo-header (e.g., `412`), with no text status line. Semantics of `406`/`412`/`416`/`428` remain identical; framing or stream/connection errors do not necessarily yield an HTTP response.

### Reading Logs Effectively

For `406`, log **`Accept` and the server's chosen representation** without leaking sensitive data. For `412`/`428`, log **precondition presence/absence, outcome, and correlation ID**, avoiding logging sensitive full bodies. For `416`, log valid range info as needed, representation length, and validator; bound log sizes to prevent abuse from huge headers.

**Never rely on response body text to identify error classes** when the server provides standard status codes. Problem Details bodies add context; status codes and headers govern HTTP-level handling.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`406` means the request JSON is invalid." | `406` relates to the **response the client wants to receive**; invalid request JSON may be `400`/`415`. |
| "Sending `Accept: application/xml` forces every server to return `406` if XML is absent." | Servers may return a default representation per policy; `406` applies when no matching representation exists and no default is returned. |
| "`412` and `428` are the same error." | **`412`: sent precondition failed**; **`428`: required precondition missing**. |
| "`If-Match: *` prevents every lost update." | It only checks existence; specific strong ETags distinguish read versions. |
| "Weak ETag `W/"v1"` works for `If-Match`." | `If-Match` uses **strong comparison**; weak ETags fail strong matching. |
| "A matching `If-None-Match` always returns `412`." | On `GET`/`HEAD`, it can return **`304`**; on other methods it can yield **`412`**. |
| "`428` can be cached like any `4xx`." | RFC 6585 forbids storing `428` responses in caches. |
| "`416` means the file does not exist." | `416` relates to **unsatisfiable Range**; missing files typically return `404`. |
| "`bytes=500-999` has 499 bytes." | The range spans **500 bytes**, since both bounds are inclusive. |
| "`Content-Range: bytes */1000` means 1,000 bytes were transferred." | It reports **total representation length**, with no range body. |
| "`If-Range` mismatch returns `412`." | On mismatch, the server ignores Range and can return **full `200`**. |
| "Seeing `416` proves prior downloaded chunks are complete." | Must verify **same representation version** and validator, not offset alone. |
| "`fetch()` rejects when the API returns `412`." | HTTP `412` is a normal response; rejections stem from network/CORS/aborted requests. |
| "If CORS allows it, updates won't hit `428`." | CORS does not substitute for precondition checks or authorization. |

## 15. Practice Scenarios and Answers

**Scenario 1 — Client only accepts XML.** API serves JSON; `GET` sends `Accept: application/xml`; server serves no default. Which code fits?

**Answer:** **`406 Not Acceptable`**. The client must request a supported representation such as `Accept: application/json`.

**Scenario 2 — Valid JSON request, incompatible Accept.** `POST` carries valid `Content-Type: application/json` and `Accept: application/xml`; server handles JSON input yet offers no XML response. Is this `415` or `406`?

**Answer:** **`406`** may fit if the server refuses a default; `415` addresses **request content media type**, not desired response format.

**Scenario 3 — Stale ETag.** Client holds document `"v3"`, sends `PUT` with `If-Match: "v3"`, while server stores `"v4"`. Which code?

**Answer:** **`412 Precondition Failed`**. A precondition was sent, yet the strong ETag mismatched. Reload and review the new version.

**Scenario 4 — Missing precondition.** Server mandates `If-Match` for all `PUT` updates; client sends `PUT` without that header. Which code?

**Answer:** **`428 Precondition Required`** per server policy. The response should explain which precondition is required.

**Scenario 5 — Updating with `If-Match: *`.** Client sends `PUT` with `If-Match: *` on an existing resource that just changed. Does this prevent overwriting another person's edit?

**Answer:** **No.** `*` checks whether a current representation exists, not whether it is the **exact version read**. A specific strong ETag is required to guard against lost updates.

**Scenario 6 — 2,000-byte file.** Client sends `Range: bytes=2000-`. If the server returns `416`, what `Content-Range` should appear?

**Answer:** **`Content-Range: bytes */2000`** if the server knows the length. The last valid byte has index `1999`.

**Scenario 7 — 2,000-byte file, fetching last 200 bytes.** Client uses `Range: bytes=-200`. Is this a `416` error?

**Answer:** **Not** merely because of the `-`. That is a valid suffix range; if satisfied, `206` can carry `Content-Range: bytes 1800-1999/2000`.

**Scenario 8 — Resuming with changed validator.** Client uses `Range: bytes=1000-` and `If-Range: "file-v1"`, while the current file is `"file-v2"`. Should it expect `412`?

**Answer:** **No.** Server ignores `Range` because `If-Range` mismatched; normal response is **`200 OK` with the full representation**, assuming the request succeeds.

**Scenario 9 — Conditional GET unchanged.** Client sends `If-None-Match: "v5"` and server still holds ETag `"v5"`. Is this `412`?

**Answer:** For `GET`/`HEAD`, the proper outcome is usually **`304 Not Modified`** to reuse the stored copy; not the `412` used on write operations.

**Scenario 10 — Client receives `428` with no `Cache-Control`.** May a shared cache store the `428` response?

**Answer:** **No.** RFC 6585 forbids caching `428`, regardless of whether `Cache-Control: no-store` is present.

**Scenario 11 — Multiple ranges.** On a 1,000-byte file, client asks for `bytes=0-99,5000-6000`. Must the server return `416` because one range is out of bounds?

**Answer:** **No.** Range `0-99` is still satisfiable. The server can process ranges per HTTP rules; `416` can also occur when a **range set is rejected as abusive**, not solely when a single slice exceeds length.

**Scenario 12 — Browser cannot read status.** `fetch()` rejects due to TLS failure before receiving a response. Can we conclude the server returned `406`?

**Answer:** **No.** No HTTP response may exist at all; investigate the transport error first.

## 16. Implementation and Debugging Checklist

When encountering any of these four codes, proceed step by step:

1. **Identify request-target and method.** Is it asking for a representation (`GET`), updating (`PUT`/`PATCH`), or fetching a file slice?
2. **Read the right request headers.** `Accept` and `Accept-Language` govern response selection; `If-Match` governs conditional updates; `Range` governs byte ranges.
3. **Identify the specific code.** `406`: criteria unmet; `412`: precondition false; `416`: range unsatisfiable; `428`: precondition missing.
4. **Read response headers.** `Content-Type` explains the body; `Content-Range` helps adjust offsets; `ETag` supports versioning per contract; `Vary` and `Cache-Control` affect caching.
5. **Do not blindly retry the identical request.** Broaden `Accept` when appropriate; reload resource to resolve `412`; supply strong ETag for `428`; adjust `Range` and check versions for `416`.
6. **Separate HTTP errors from connection failures.** DNS/TLS/reset/CORS may leave no readable status for clients.
7. **Maintain access controls and reliability.** Conditional requests do not replace authentication/authorization; ETags are not security tokens. For write requests, backends must enforce preconditions consistently, avoiding non-atomic *check-then-write* races.
8. **Check browser caches, CDNs, and gateways.** Which tier emitted the code, is `Vary` right, is the `428` no-store rule honored, and are sensitive responses protected?

**Conclusion:** `406` says client and server **could not agree on a returned representation**; `412` says a **client-supplied precondition failed**; `416` says the **requested byte range cannot be served**; `428` says the **server requires a precondition before processing**. Distinguishing these accurately gives APIs clear statuses, lets clients react safely, and prevents lost updates, bad caching, or corrupted multi-version downloads.

### References

- [RFC 9110 — `406 Not Acceptable`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.7): proactive content negotiation and lack of matching representation.
- [RFC 9110 — `412 Precondition Failed`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.13): failed request precondition.
- [RFC 9110 — `416 Range Not Satisfiable`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.17): byte ranges, rejection reasons, and `Content-Range`.
- [RFC 6585 — `428 Precondition Required`](https://www.rfc-editor.org/rfc/rfc6585.html#section-3): requiring conditional requests, preventing lost updates, and banning caching of `428`.
- [RFC 9110 — Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13), [Range Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-14), and [Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12): header syntax and evaluation order.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): selecting stored representations, freshness, validators, and reuse conditions.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): structured error format `application/problem+json`.

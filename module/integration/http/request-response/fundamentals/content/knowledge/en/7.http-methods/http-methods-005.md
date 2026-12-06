# PATCH: applying partial changes according to an agreed format

**PATCH** is an HTTP method used to ask the server to **apply a set of changes described in the request content to the target resource**. The request content of PATCH is typically a **patch document**: a document with a format and execution rules agreed upon by the client and server. It describes *what must change* rather than necessarily sending the entire desired state of the resource.

For example, a user only wants to change the display name in a multi-field profile. The client can send `PATCH /profiles/u42` with an instruction to replace the `displayName` field, rather than transmitting a full profile representation as typically done with PUT. However, **PATCH does not default to merging any uploaded JSON into the existing object**. How the content is interpreted depends on the **media type of the patch document** and the API contract: JSON Patch, JSON Merge Patch, or another format each have their own rules.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. To use PATCH accurately, you need to understand the entire HTTP request-response journey across URL, method, status codes, request/response headers, body, protocol versions, and connections; while analyzing caching, redirects, content negotiation, concurrent updates, and transport errors.

After this lesson, you will be able to:

- Explain PATCH semantics and distinguish PATCH from PUT, POST, and GET.
- Read and construct two common formats: **JSON Patch** (`application/json-patch+json`) and **JSON Merge Patch** (`application/merge-patch+json`).
- Apply the **atomicity** rule: the entire set of changes succeeds or nothing changes, even when an intermediate operation fails.
- Use `ETag`, `If-Match`, and `412 Precondition Failed` to reduce overwrite risks when multiple clients update the same resource.
- Analyze idempotency across operation types, retries on lost responses, caching, redirects, and HTTP/transport errors.
- Practice PATCH with `curl` and Java `HttpClient`.

## 1. What does PATCH actually ask the server to do?

Under RFC 5789, PATCH asks the server to **apply the set of changes described by the request content** to the resource identified by the Request-URI. This is the key distinction from PUT: PUT uses the request content to **create or replace the state at the target resource**, whereas PATCH uses the request content as a **document of changes** against existing state.

Suppose GET returns the profile state:

```http
GET /profiles/u42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh","emailNotifications":true}
```

The client wants to change the name to `Linh` while keeping the timezone and notification preference intact. If the API supports JSON Patch, the client can send:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json
If-Match: "profile-v7"
Content-Length: 55

[{"op":"replace","path":"/displayName","value":"Linh"}]
```

The server checks permissions, current version, syntax, and patch document conditions, then applies the changes. On success, it may return:

```http
HTTP/1.1 204 No Content
ETag: "profile-v8"
Cache-Control: no-store

```

A subsequent GET may show:

```json
{
  "displayName": "Linh",
  "timezone": "Asia/Ho_Chi_Minh",
  "emailNotifications": true
}
```

Key takeaways:

1. **`/profiles/u42` is the target resource**, not a method named "update-profile." Edit permissions and data structures are defined by the API.
2. **`PATCH`** expresses the intent to *apply changes*. PATCH can modify state, so it does not belong to the safe methods group.
3. **`Content-Type: application/json-patch+json`** declares that the body uses **JSON Patch**, featuring operations such as `replace`, `add`, and `remove`.
4. **`If-Match`** protects the request from being applied against a version that no longer matches what the client observed.
5. **`204 No Content`** signals success with **no response body**; do not attempt to parse an empty JSON body.
6. **`ETag`** in the response, if provided, informs the client of the new representation's validator.
7. **The request body contains only instructions to change one field**; it is not a full profile representation.

High-level flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as API Server
    participant D as Database
    C->>S: GET /profiles/u42
    S-->>C: 200 OK + ETag "profile-v7" + JSON
    C->>S: PATCH /profiles/u42 + If-Match "profile-v7" + patch document
    Note over S: Check permissions, Content-Type, ETag, and patch instructions
    S->>D: Apply all changes within a single transaction
    D-->>S: Commit succeeded
    S-->>C: 204 No Content + ETag "profile-v8"
```

## 2. Distinguishing patch document, representation, and request body

Three easily confused concepts:

| Concept | Example | Meaning |
|---|---|---|
| **Resource** | `/profiles/u42` | The object identified by the URI |
| **Current representation** | `{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}` | Data describing resource state, typically retrieved via GET |
| **Patch document** | `[{"op":"replace","path":"/displayName","value":"Linh"}]` | State-change instructions sent in PATCH |

In HTTP/1.1, a PATCH request follows the same structure as other methods:

```text
PATCH /profiles/u42 HTTP/1.1   ← method + request target + version
Host: api.example.com         ← identifies authority
Content-Type: ...             ← patch document format
If-Match: "profile-v7"        ← version precondition
Content-Length: ...           ← request content length, if using this framing

...patch document...          ← request body
```

**Request `Content-Type` describes the semantics of the patch document format**, whereas request `Accept` (if present) indicates which media type the client wants for the **response**. `Accept: application/json` does not mean the server supports JSON Patch; to advertise accepted PATCH formats, the server can use the **`Accept-Patch`** header (Section 10).

A PATCH body can be JSON Patch, Merge Patch, an XML patch type, or a custom agreed-upon format. There is no single universal body interpretation across all PATCH endpoints. Therefore:

- `Content-Type: application/json` only states that the body is plain JSON; it **does not yet define** change-set semantics.
- `Content-Type: application/json-patch+json` and `application/merge-patch+json` denote **two distinct standards**.
- The server must validate media type, permissions, and patch content; never apply instructions without verifying which fields the caller is permitted to modify.

## 3. JSON Patch (RFC 6902): an ordered list of operations

**JSON Patch** expresses a set of changes as an **array of operation objects**. Each operation has an `op` field and usually a `path`; depending on the operation type, it also includes `value` or `from`.

Example:

```json
[
  { "op": "test", "path": "/emailNotifications", "value": true },
  { "op": "replace", "path": "/displayName", "value": "Linh" },
  { "op": "replace", "path": "/emailNotifications", "value": false }
]
```

The server must apply operations **in order of appearance**: verify notifications are currently enabled, rename, then disable notifications. If `test` fails, the entire patch fails; the name change alone must not remain applied. Before applying, the server must also verify that the caller has permission to modify the targeted paths.

### 3.1. Six standard operations

| `op` | Main required fields | Meaning | Example |
|---|---|---|---|
| `add` | `path`, `value` | Adds a value at the specified location; for an object whose key already exists, replaces that key's value | `{"op":"add","path":"/nickname","value":"Li"}` |
| `remove` | `path` | Removes the value at the specified path; the target must exist | `{"op":"remove","path":"/nickname"}` |
| `replace` | `path`, `value` | Replaces the value at an existing path | `{"op":"replace","path":"/displayName","value":"Linh"}` |
| `move` | `from`, `path` | Moves a value from the source location to the target location | `{"op":"move","from":"/oldName","path":"/name"}` |
| `copy` | `from`, `path` | Copies a value from the source location to the target location | `{"op":"copy","from":"/name","path":"/alias"}` |
| `test` | `path`, `value` | Checks whether the current value equals the expected value | `{"op":"test","path":"/version","value":3}` |

**`replace` differs from `add`.** `replace` requires the target element at `path` to already exist; `add` can create a new property or insert into an array, and can replace an object property's value if the key exists. `remove` also requires the target to exist. If any operation's precondition fails, the entire patch must fail under atomicity rules.

### 3.2. JSON Pointer: locating fields and elements

The `path` field in JSON Patch uses **JSON Pointer** (RFC 6901) with segments separated by `/`.

Suppose the resource is:

```json
{
  "profile": {
    "name": "Lan",
    "skills": ["Java", "HTTP"],
    "a/b": 1,
    "x~y": 2
  }
}
```

Example pointers:

| Pointer | Points to |
|---|---|
| `/profile/name` | `"Lan"` |
| `/profile/skills/0` | First element: `"Java"` |
| `/profile/skills/1` | Second element: `"HTTP"` |
| `/profile/a~1b` | Property named `a/b` |
| `/profile/x~0y` | Property named `x~y` |
| Empty string `""` | The entire JSON document |

In JSON Pointer, `~1` represents `/` and `~0` represents `~` **inside a property name**. Do not confuse `path` with a URL path or filesystem path.

For arrays, `add` supports an index at a valid insertion position. Specifically, `-` represents the position immediately after the last element when used with `add`:

```json
[
  { "op": "add", "path": "/profile/skills/-", "value": "REST" }
]
```

If the server applies this patch again after it already succeeded, `"REST"` can be appended **a second time**. That illustrates why JSON Patch cannot always be assumed idempotent.

### 3.3. Test, ordering, and atomicity

Consider the state:

```json
{"stock":10,"status":"ACTIVE"}
```

Patch:

```json
[
  { "op": "test", "path": "/status", "value": "ACTIVE" },
  { "op": "replace", "path": "/stock", "value": 9 },
  { "op": "remove", "path": "/doesNotExist" }
]
```

The first two operations succeed during evaluation, but the final `remove` is **invalid** because the field does not exist. The server must treat **the entire PATCH as failed**, not leaving `stock` set to 9.

RFC 5789 requires servers to **apply the entire change set atomically**: if it cannot all be applied, **apply none of it**. Concurrent GET requests must never observe a half-applied intermediate state. This still requires careful engineering when a patch touches multiple data components or interdependent resources.

A `test` command in JSON Patch verifies a specific value, yet **does not fully replace `If-Match`**: ETag protects the representation version across the entire resource at the HTTP layer; `test` only inspects locations explicitly mentioned in the patch document. Both can be combined when required by the contract.

## 4. JSON Merge Patch (RFC 7396): describing changes by object structure

**JSON Merge Patch** uses a JSON document as an update instruction under specific rules:

- For objects, **omitted properties** remain untouched in the current state.
- Properties with a **non-`null`** value are added or recursively updated per merge patch rules.
- Properties with a **`null`** value request **removing the corresponding property** from the target object if it exists.
- **Arrays are replaced as a single value**, rather than patched element-by-element by index.
- A non-object patch (e.g., string, number, or array) **replaces the entire target** per MergePatch rules.

Example original state:

```json
{
  "displayName": "Lan",
  "timezone": "UTC",
  "emailNotifications": true,
  "contacts": {
    "phone": "0123",
    "telegram": "@lan"
  },
  "roles": ["USER", "EDITOR"]
}
```

Client sends:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
Content-Length: 58

{"timezone":"Asia/Ho_Chi_Minh","emailNotifications":false}
```

If accepted, the updated representation keeps `displayName`, `contacts`, and `roles`, while updating the two specified fields. Unlike JSON Patch, this request **has no `op` or `path`**.

A more complex patch example:

```json
{
  "contacts": {
    "phone": null,
    "telegram": "@linh"
  },
  "roles": ["USER"]
}
```

Result: deletes `contacts.phone`, updates `contacts.telegram`, and **replaces the entire `roles` array** with `["USER"]`. Other `contacts` fields are preserved if present.

### Merge Patch and the meaning of null

In Merge Patch, `{"middleName":null}` means **delete the `middleName` key**, not assign the JSON value `null` to that key. If the data model must distinguish between "a property with value null" and "absent property," Merge Patch has notable limitations; consider JSON Patch or a more explicit update mechanism.

Do not confuse `null` in JSON Merge Patch with a `null` value in JSON Patch:

```json
[
  { "op": "replace", "path": "/middleName", "value": null }
]
```

In JSON Patch, the operation above **sets the field's value to JSON null** (if the path exists), rather than deleting the field. To delete, use `op: "remove"`.

### Which should you choose: JSON Patch or Merge Patch?

| Criterion | JSON Patch | JSON Merge Patch |
|---|---|---|
| Media type | `application/json-patch+json` | `application/merge-patch+json` |
| Structure | Ordered array of operations | JSON document applying merge rules |
| Delete a property | `remove` | Set the field to `null` |
| Set a JSON null value | `replace`/`add` with `value: null` | Cannot naturally express for object properties |
| Append an array element | `add` at index/`-` | Must replace the whole array |
| Change a single value | `replace` via JSON Pointer | Declare key with new value |
| Assert specific value inside patch | `test` | No equivalent operation |
| Complexity | Flexible, requires managing paths and order | Concise for simple object updates |

**Do not swap `Content-Type` "just to see if it works."** Use the agreed media type and build the body per that specification; although both are JSON-based, JSON Patch and Merge Patch cannot be interpreted interchangeably.

## 5. Comparing PATCH with GET, PUT, POST, and DELETE

| Method | What does the client request? | Safe? | Idempotent by default? |
|---|---|---|---|
| **GET** | Retrieve current representation | Yes | Yes |
| **HEAD** | Retrieve response info matching GET, without body | Yes | Yes |
| **POST** | Ask target resource to process request content per its own semantics | No | No |
| **PUT** | Create or replace target resource state per sent representation | No | Yes |
| **PATCH** | Apply changes described in the patch document | No | **No** |
| **DELETE** | Request removing association of target resource with current functionality | No | Yes |

**PATCH is not safe:** the client can alter resource state through the request. Never put write operations behind GET links or treat PATCH as a pure read.

**PATCH is not idempotent by default:** patch content may contain cumulative operations, array appends, or state-dependent transformations. Still, **an idempotent PATCH can be designed** at the business layer or through suitable patch instructions; the method property merely states that HTTP **does not guarantee** it for all PATCH requests.

Examples:

```text
PATCH setting displayName to "Linh"
→ If repeated on the same structure, the name state remains "Linh"

PATCH appending "REST" to /skills/-
→ Repeating can insert multiple "REST" elements

PATCH with "increment counter" semantics
→ Repeating typically increments again (if the API defines such patch semantics)
```

Do not judge the method by how many fields appear in the body. If an API requires the client to send the entire representation to replace state, PUT is generally appropriate even if that representation only has one field. If partial modification instructions are needed, PATCH is appropriate. If requesting a target-specific command execution, POST may fit better.

## 6. Can PATCH create a new resource?

PATCH is typically used to modify an existing resource, though RFC 5789 allows a server to **create a new resource** if all of these hold: the target URI has no current representation, the patch document type can reasonably be applied to a nonexistent resource, and the server permits it.

This is **not true by default**. For example, a JSON Patch calling `replace /displayName` requires an existing key, so it cannot apply naturally to an uninitialized object. Other formats may define how initial data is established.

If PATCH results in creating a new resource, `201 Created` is an appropriate status. If the API requires the resource to exist beforehand, it typically returns `404 Not Found` or another contract-defined status. Do not send a create-only PATCH without checking API documentation.

For ordinary updates, the server can return `200 OK` with a representation/result, or `204 No Content` on success without a body. Clients should not expect every status to carry JSON.

## 7. Atomicity: a PATCH must succeed completely or fail completely

In JSON Patch, operation order can matter. For PATCH in general, **the server must never leave a half-applied state**.

```mermaid
flowchart TD
    A[Receive PATCH document] --> B[Check auth, permissions, and format]
    B --> C{Preconditions and validation met?}
    C -->|No| F[Return error, leave state unchanged]
    C -->|Yes| D[Apply all changes atomically]
    D --> E{All operations succeeded?}
    E -->|No| F
    E -->|Yes| G[Commit new state]
    G --> H[Return 200 or 204]
```

Atomicity must hold even when a patch touches multiple records or related resources. If the server uses database transactions, it can roll back on error; if external side effects exist, the design must avoid emitting side effects before knowing the entire patch is valid, or provide appropriate recovery mechanisms.

Other requests must never observe a temporary "2 out of 3 operations applied" state. A concurrent GET must read either the state before the patch or after a successful patch, never an intermediate partial state. That is an RFC 5789 requirement for servers handling PATCH.

**Atomicity differs from idempotency:** atomicity means "all or nothing" *within a single request*; idempotency describes the effect of *repeating multiple identical requests*. A PATCH can be atomic yet non-idempotent.

## 8. Preventing lost updates with ETag and If-Match

Two clients both doing GET then PATCH is a classic **lost update** scenario: Client A updates, Client B sends a patch built from stale data, and B's result can overwrite or conflict with A's.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /profiles/u42
    S-->>A: 200 + ETag "v7"
    B->>S: GET /profiles/u42
    S-->>B: 200 + ETag "v7"
    A->>S: PATCH + If-Match "v7"
    S-->>A: 204 + ETag "v8"
    B->>S: PATCH + If-Match "v7"
    S-->>B: 412 Precondition Failed
    Note over B: Re-GET to inspect new changes before sending again
```

Proper workflow:

1. Client **GETs** the resource and stores the representation along with its **strong ETag**, e.g., `"profile-v7"`.
2. Client builds the patch document based on the representation it read.
3. Client sends PATCH with **`If-Match: "profile-v7"`**.
4. Server checks the current ETag using **strong comparison**. On mismatch, it returns **`412 Precondition Failed`** without applying the patch.
5. Client re-GETs, inspects differences, and builds a new patch if the user/application still wishes to update.

`If-Match` is especially important for patches relying on a **known baseline**: modifying array indices, moving elements, or applying structural changes based on a stale version can corrupt data if state has shifted. Weak ETags like `W/"profile-v7"` do not satisfy strong comparison for `If-Match`.

Some APIs return **`428 Precondition Required`** to force clients to include preconditions when modifying resources. That is an effective defense against unconditional updates. `409 Conflict` may be used for other state/operation conflicts; **`412`** specifically states that an HTTP request precondition failed.

### Does JSON Patch `test` replace If-Match?

Not entirely. `test` only inspects data at the paths explicitly listed. If the server added another field changing the overall representation, a `test` on one path might still pass. `If-Match` uses the representation's validator to check conditions at the resource level.

They can be combined:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json
If-Match: "profile-v7"

[
  {"op":"test","path":"/emailNotifications","value":true},
  {"op":"replace","path":"/emailNotifications","value":false}
]
```

In this example, the server must ensure **precondition checks and patch application execute on the same consistent state**; otherwise a race condition can occur between checking and writing.

## 9. Idempotency and retries: network failure leaves PATCH commit status unknown

Suppose the client sends:

```http
PATCH /carts/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"add","path":"/items/-","value":"KB-01"}]
```

The server appends the item, then the connection drops before the client receives a response:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Storage
    C->>S: PATCH /carts/42 - add 1 product
    S->>D: Apply patch and commit
    D-->>S: Commit OK
    Note over S,C: Response lost due to connection failure
    C--xS: Client only sees timeout
    Note over C: Unclear whether patch was applied
```

If the client resends **the same append PATCH**, the cart may end up containing `KB-01` twice. **A timeout does not mean the server never executed the request.** Even `502`/`504` from a gateway does not necessarily prove the backend did not commit.

How to handle this:

- **Never blindly retry cumulative PATCH operations.** First try to GET/reconcile the latest state.
- Use **`If-Match`** when you want to ensure a patch applies only to a known version. If the first request succeeded yet the response was lost, a retry keeping the stale `If-Match` may receive `412`; GET to verify, **do not conclude the first attempt failed**.
- If the API supports a contract-defined **idempotency key**, send the same key for the same business intent so the server can detect duplicates. Scope, TTL, duplicate responses, and concurrency handling must be defined by the API; an arbitrary header has no effect on its own.
- For operations designed to be idempotent (e.g., `replace` with a fixed value), retries may be easier to manage, though concurrent edits by other clients and business side effects still matter.
- Enforce timeouts, backoff, max retry limits, and honor `Retry-After` on applicable statuses to avoid overloading the server.

**The server must enforce atomicity per request**, while handling duplicate requests is a separate concern requiring version control or deduplication.

## 10. PATCH status codes and how to handle them

| Status | Meaning in a PATCH flow | How the client should handle it |
|---|---|---|
| `200 OK` | Processed successfully; response may contain representation/result | Read body per response `Content-Type` |
| `201 Created` | PATCH created a new resource where permitted | Read resource URI/`Location` if present |
| `204 No Content` | Applied successfully, response has no body | Do not parse empty JSON |
| `303 See Other` | Points to another URI to retrieve outcome | Follow `Location` with GET per redirect rules |
| `307 Temporary Redirect` / `308 Permanent Redirect` | Changes target URI while keeping method on follow | Check host and ability to replay the patch document |
| `400 Bad Request` | Invalid request/patch syntax | Fix JSON, paths, headers |
| `401 Unauthorized` | Missing or invalid credentials | Check `WWW-Authenticate` and credentials |
| `403 Forbidden` | Server denies permission to modify resource | Check write permissions and field-level authorization |
| `404 Not Found` | Target resource does not exist / is not disclosed | Check URI and whether PATCH supports creation |
| `405 Method Not Allowed` | Resource does not support PATCH | Check `Allow` and method contract |
| `406 Not Acceptable` | Cannot select response representation per `Accept` | Check supported response types |
| `409 Conflict` | Patch conflicts with current state or operation cannot apply in context | Re-GET and resolve conflict |
| `412 Precondition Failed` | `If-Match` or another HTTP precondition failed | Re-GET, check ETag, and build a new patch |
| `413 Content Too Large` | Patch document exceeds limit | Reduce size, split tasks per contract |
| `415 Unsupported Media Type` | Server does not support the submitted patch format | Check `Content-Type` and `Accept-Patch` |
| `422 Unprocessable Content` | Patch is format/syntax-valid yet instructions cannot be processed | Check paths, values, and business constraints |
| `428 Precondition Required` | Server requires conditional updates | Send an appropriate `If-Match` |
| `429 Too Many Requests` | Rate limited | Slow down, inspect `Retry-After` |
| `500` / `502` / `503` / `504` | Server/gateway/upstream error | Reconcile state before retrying |

There is no **universal fixed status mapping for every JSON Patch error**. For instance, a failed `test`, nonexistent `path`, or disallowed edit to a sensitive field may be mapped by APIs to different context-appropriate statuses (commonly `409`, `422`, or `403`). Consult the API contract and error details, while ensuring **failures never leave partial updates behind**.

**`422` is not synonymous with every validation error.** Malformed JSON syntax can return `400`; unsupported media types are typically `415`; a syntactically valid patch that cannot be applied may be `422`. `412` is specifically for when an **HTTP precondition** fails.

## 11. OPTIONS, Allow, and Accept-Patch: discovering supported formats

When you do not yet know whether an endpoint supports PATCH, check the API contract or send `OPTIONS` if the server advertises capabilities.

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json

```

Meaning:

- **`Allow`** lists methods permitted by the resource, including PATCH if supported.
- **`Accept-Patch`** (RFC 5789) lists the **patch document media types** accepted by the server.
- If the server omits `Accept-Patch`, **you cannot conclusively infer PATCH is unsupported**: the resource might support PATCH without advertising media types.
- Presence of `Accept-Patch` signals that the resource supports PATCH; the client must still satisfy access control and business rules.

**`Accept-Patch` differs from `Accept`:**

| Header | Who sends it? | What does it describe? |
|---|---|---|
| Request `Content-Type` | Client | Format of the patch document actually sent |
| Response `Accept-Patch` | Server | Patch document formats accepted by the server |
| Request `Accept` | Client | Response representation types the client wants back |
| Response `Content-Type` | Server | Actual response body type (if present) |

Do not confuse **regular OPTIONS** with **CORS preflight**. A browser may automatically send OPTIONS when JavaScript issues PATCH to a different origin. A preflight request includes headers like `Origin` and `Access-Control-Request-Method`; the CORS response must return the corresponding CORS headers. `Allow`/`Accept-Patch` do not replace `Access-Control-Allow-Methods` or CORS policies.

## 12. PATCH, caching, and Content-Location

PATCH is an **unsafe** method, so a successful PATCH response can invalidate cached GET/HEAD entries for the same URI.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant S as Origin
    C->>K: GET /profiles/u42
    K->>S: GET /profiles/u42
    S-->>K: 200 + ETag "v7" + old body
    K-->>C: 200 + old body
    C->>K: PATCH /profiles/u42
    K->>S: PATCH /profiles/u42
    S-->>K: 204 No Content
    Note over K: Invalidate cached GET/HEAD for target URI
    K-->>C: 204 No Content
    C->>K: GET /profiles/u42
    K->>S: GET /profiles/u42 because old entry is unusable
    S-->>K: 200 + ETag "v8" + new body
    K-->>C: 200 + new body
```

Under RFC 9111, when a cache observes a **non-error response** for an unsafe method like PATCH, it must invalidate stored responses for the target URI per applicable rules; related URIs in `Location`/`Content-Location` may also be invalidated if conditions are met.

**PATCH responses are not cacheable by default**, yet RFC 5789 permits caching under specific conditions: the response has **explicit freshness information** and **`Content-Location` equal to the target URI of the PATCH**, indicating the response is a representation of the target resource; plus other HTTP caching conditions must hold. When validly stored, a cache may use that representation to serve future **GET or HEAD** requests, **not** to answer another PATCH.

Example of an API returning the new representation of the target resource itself:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /profiles/u42
Cache-Control: private, max-age=30
ETag: "profile-v8"

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

In this example, a private cache *may* reuse this representation per RFC 5789/9111 rules, provided the original PATCH request URI was `/profiles/u42` and no other restrictions apply. Never assume all browsers, proxies, or CDNs support this feature. Personal data requires appropriate cache policies; `private` prevents shared caches from storing the representation, while `no-store` forbids storing.

Systems can still serve stale GET data after PATCH due to multi-tier caches, proxies not observing write requests, replication lag, or cache keys missing `Vary` variants. When debugging, check request routing and data consistency, not just the `204` status.

## 13. Redirects after PATCH: preserve or change method?

Redirects can change the target URI and trigger an additional request. With PATCH, resending a body to a different URI requires special caution.

```http
PATCH /users/u42/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"theme":"dark"}

HTTP/1.1 307 Temporary Redirect
Location: /profiles/u42/preferences

```

If a client follows **`307 Temporary Redirect`** or **`308 Permanent Redirect`**, the next request's method must remain **PATCH**. The patch document may need to be resent to the new URI; if the body is a non-replayable stream or the new destination is untrusted, the client should fail or follow application policy rather than automatically forwarding sensitive data.

**`303 See Other`** directs the client to retrieve another URI, typically via GET, to view the outcome after the change. `301`/`302` have historical POST-specific rules; never assume every PATCH redirect will switch to GET. Verify the HTTP client's actual behavior rather than guessing from the final status.

Risks to weigh: redirect loops, cross-origin redirects, leaking credentials/body, permission differences, and state changes before the client received `3xx`.

## 14. PATCH over HTTP/1.1, HTTP/2, and HTTP/3

**PATCH semantics are preserved across all HTTP versions**, while framing and connection details differ.

| Version | Message transport | What client/server must remember |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; framed via `Content-Length` or another valid mechanism like `Transfer-Encoding: chunked` | Do not assume one socket read equals the complete patch document |
| **HTTP/2** | Pseudo-headers and DATA/HEADERS frames across multiple streams on one TCP connection | `:method = PATCH` carries the exact same intent as HTTP/1.1 |
| **HTTP/3** | HTTP streams/frames over QUIC | Transport differs from TCP, yet PATCH and status semantics remain identical |

Example metadata in pseudo-header form:

```text
:method = PATCH
:scheme = https
:authority = api.example.com
:path = /profiles/u42
content-type = application/json-patch+json
```

In HTTP/1.1, `Content-Length` is the request body length in **octets** when used; with UTF-8 Unicode, byte count may exceed character count. HTTP/2 and HTTP/3 do not use HTTP/1.1 `Transfer-Encoding: chunked`. Let the HTTP library handle framing and content encoding.

For large PATCH payloads or many operations, the server must limit payload size, JSON/JSON Pointer depth, processing time, memory resources, and atomic transaction scope. Do not send a massive patch and leave a client waiting indefinitely; applications may need to split work into distinct business operations if independently executable per contract.

### Connection errors are not HTTP statuses

Distinct scenarios:

1. **HTTP response received**, e.g., `412` or `422`: a real status exists and an error body may be present.
2. **DNS/TCP/QUIC/TLS/timeout before receiving a response**: the client has no HTTP status code; never call it `500`.
3. **Response lost after server committed**: resource state is unknown to the client; reconcile via GET or application mechanisms before retrying.

With non-idempotent PATCH, the third case is especially prone to duplicate updates if the client retries automatically.

## 15. Security and controlling patch documents

PATCH can modify sensitive data and nested JSON paths, so it requires:

- **HTTPS:** protect body and headers in transit; PATCH does not encrypt content by itself.
- **Authentication and authorization:** authenticate callers, check permission to edit the resource and **each targeted path** in the patch; prevent unauthorized changes to `/role`, `/isAdmin`, or `/tenantId`.
- **Pre-commit validation:** validate media type, patch structure, operation count, JSON Pointer syntax, value types, byte limits, and business rules.
- **Atomicity:** commit all valid changes together; if any operation fails, leave no partial state behind.
- **Race/lost-update prevention:** use `If-Match`, strong ETags, and transactions under concurrency.
- **CSRF and CORS:** cookie-authenticated browser APIs need CSRF protection; cross-origin PATCH typically triggers preflight. CORS does not replace authorization checks.
- **Resource limits:** deeply nested patches or operations on huge arrays can consume excessive CPU/memory. Never trust client bodies blindly.
- **Safe logging:** log request IDs, statuses, error types, and latency; avoid logging entire patch documents containing tokens, personal data, or secrets.

**JSON Pointer is not a filesystem path**, yet servers still must not allow arbitrary pointers to traverse internal properties. If mapping a patch document directly onto database updates or domain objects, restrict modifiable fields and enforce business-layer authorization.

## 16. Practicing PATCH with curl

The `example.com` domains only illustrate syntax; they do not imply live endpoints exist.

### 16.1. JSON Patch: replacing a value

```bash
curl -i -X PATCH 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json-patch+json' \
  -H 'Accept: application/json' \
  -H 'If-Match: "profile-v7"' \
  --data-binary '[{"op":"replace","path":"/displayName","value":"Linh"}]'
```

`-X PATCH` sets the method; `--data-binary` sends the body verbatim; `Content-Type` identifies JSON Patch. `If-Match` here is purely illustrative: in practice, retrieve the validator via GET before updating rather than hardcoding an ETag.

If the server returns `204`, PATCH succeeded yet **the response contains no JSON**. If `412`, the validator no longer matches; re-GET and resolve concurrent edits.

### 16.2. JSON Merge Patch: modifying properties

```bash
curl -i -X PATCH 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/merge-patch+json' \
  --data-binary '{"timezone":"Asia/Ho_Chi_Minh","emailNotifications":false}'
```

Here the body is a Merge Patch object, not a JSON Patch array. To delete `middleName`, Merge Patch uses `{"middleName":null}` per RFC 7396. To **keep the property with a JSON null value**, choose an appropriate format such as JSON Patch.

### 16.3. Discovering supported methods and formats

```bash
curl -i -X OPTIONS 'https://api.example.com/profiles/u42'
```

If the server advertises `Allow` and `Accept-Patch`, check for `PATCH` and your desired media type. Not every API implements OPTIONS for this purpose; API documentation remains the authoritative source for the contract.

### 16.4. Debugging headers, redirects, and errors

```bash
curl -v -i --max-time 10 -X PATCH \
  'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json-patch+json' \
  --data-binary '[{"op":"replace","path":"/displayName","value":"Linh"}]'
```

- `-i` prints response headers and body (if any).
- `-v` reveals connection negotiation and headers, useful for debugging method rewrites or redirects.
- `--max-time` caps duration; a timeout does not prove the server did not process the request.
- Do not blindly enable `-L` to follow PATCH redirects to another host without verifying policy and body-replay risks.

In Windows PowerShell 5.1, use `curl.exe` to invoke real cURL instead of the `curl` alias. Examples use `\` for Unix shell line continuation; in PowerShell, write the command on one line or use appropriate syntax.

## 17. PATCH with Java HttpClient (Java 11+)

Java `java.net.http.HttpClient` lacks a dedicated `.PATCH()` builder method; select the method using `method("PATCH", BodyPublisher)`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PatchExample {
    public static void main(String[] args) throws Exception {
        String patch = "[{\"op\":\"replace\","
                + "\"path\":\"/displayName\",\"value\":\"Linh\"}]";

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/profiles/u42"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json-patch+json")
                .header("Accept", "application/json")
                .header("If-Match", "\"profile-v7\"")
                .method("PATCH", HttpRequest.BodyPublishers.ofString(
                        patch, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int status = response.statusCode();
        System.out.println("HTTP status: " + status);

        if (status == 200) {
            System.out.println("Updated: " + response.body());
        } else if (status == 204) {
            System.out.println("Updated, no response body.");
        } else if (status == 412) {
            System.out.println("Stale ETag: re-GET and resolve conflict.");
        } else if (status == 415) {
            System.out.println("Patch format not supported.");
        } else if (status == 409 || status == 422) {
            System.out.println("Patch could not be applied: " + response.body());
        } else {
            System.out.println("Need to handle status " + status);
        }

        response.headers().firstValue("ETag")
                .ifPresent(value -> System.out.println("New ETag: " + value));
    }
}
```

Key points to remember:

1. `method("PATCH", ...)` sets the HTTP method and sends the patch document as UTF-8.
2. `Content-Type: application/json-patch+json` tells the server to apply **JSON Patch**, not Merge Patch.
3. `If-Match` uses a previously read ETag; `"profile-v7"` is illustrative only.
4. `Redirect.NEVER` prevents automatically replaying PATCH when the server returns `307`/`308`; the application can inspect `Location` intentionally.
5. `204` has no response body. On `200`, check `Content-Type` before deserializing.
6. If `send(...)` throws `IOException` due to DNS/TLS/connection/timeout or `InterruptedException` on thread interruption, the client may **have no HTTP response**; do not automatically retry non-idempotent PATCHes.

In real systems, construct patches with a JSON library, validate validators and error schemas, and enforce access control, backoff, logging, and size limits. The `api.example.com` endpoint here is purely illustrative.

## 18. Diagnostic workflow for PATCH in real applications

When PATCH does not produce the expected result:

1. **Check URI and method:** Did the client send PATCH to the exact target resource with the right host/path/query? Did a proxy change the method or redirect?
2. **Check format:** Is `Content-Type` `application/json-patch+json`, `application/merge-patch+json`, or a custom format? Does the body match the media type?
3. **Check patch syntax and logic:** Is the JSON valid? Do JSON Pointers exist? Do `replace`/`remove` target existing elements? Do `test` operations pass?
4. **Check permissions:** Does the caller have permission to edit the resource and **each field** targeted by the patch?
5. **Check version:** Was `If-Match` included, and is the strong ETag still valid? `412` usually requires re-GETting before sending new changes.
6. **Check status:** `200`/`204` indicate success, `201` indicates creation where supported; `409`, `415`, and `422` indicate different failure modes.
7. **Check atomicity:** Did a multi-operation patch apply halfway? If so, that is a design/implementation bug that must be fixed.
8. **Check cache:** Does GET after PATCH still read an old representation from a cache/CDN or lagging replica?
9. **Check network and retries:** Did the request reach the server, or was the response lost after commit? Did duplicate PATCHes append array items twice?
10. **Check security:** Are CORS/preflight, cookie/CSRF, `Authorization` headers, and redirect policies configured properly?

Typical issues:

| Symptom | Common cause | Resolution |
|---|---|---|
| `415 Unsupported Media Type` | Sending JSON Patch declared as `application/json`, or server only supports Merge Patch | Use the proper media type per `Accept-Patch`/API docs |
| `422` when calling `replace /nickname` | `nickname` does not exist yet | Use `add` if key creation is needed, per contract |
| JSON Merge Patch deletes a field intended to be `null` | In Merge Patch, `null` means delete property | Use JSON Patch to set a JSON null value |
| Array element appended twice after timeout | Uncontrolled resend of `add ... /-` | Reconcile state, use `If-Match`/idempotency where appropriate |
| Partial changes remain after the last operation fails | Atomicity not enforced | Apply the entire change set inside a transaction/rollback |
| Client B overwrites Client A's changes | Patch built on stale data without preconditions | Use strong ETag and `If-Match` |
| `412` on retry after lost response | First attempt may have succeeded, changing the ETag | GET to verify outcome, do not drop `If-Match` |
| `204` yet JSON parser throws error | Client assumes every success has a body | Skip parsing body on `204` |
| PATCH succeeds yet GET returns stale data | Cache/replica/different read path | Check invalidation and consistency |
| Browser reports CORS error after PATCH | Preflight or CORS response misconfigured | Check `OPTIONS`/CORS at gateway, verify business state before retrying |
| Only timeout seen, no status | Transport error or response never arrived | Inspect logs/request ID and resource state; do not assume `500` |

## 19. Self-check scenarios

**Scenario 1.** A server receives `PATCH /profiles/u42` with `Content-Type: application/json` and body `{"displayName":"Linh"}`. Can you automatically conclude the remaining fields are preserved under JSON Merge Patch?

*Answer:* No. `application/json` only indicates JSON, not patch semantics. Server and client must agree on the format, such as `application/merge-patch+json`.

**Scenario 2.** A client wants to replace `displayName` without sending the entire profile. With JSON Patch, what body is appropriate?

*Answer:* `[{"op":"replace","path":"/displayName","value":"Linh"}]` with `Content-Type: application/json-patch+json`, provided `displayName` already exists and the API permits editing it.

**Scenario 3.** Does Merge Patch `{"contacts":{"phone":null}}` set `contacts.phone` to JSON null?

*Answer:* No. In JSON Merge Patch, a `null` value on an object property requests **removing the `phone` property**.

**Scenario 4.** A JSON Patch has three operations; the first two succeed and the third fails. May the server keep the first two changes?

*Answer:* No. RFC 5789 requires atomic PATCH application; if the entire set of changes cannot be applied, no partial changes may remain.

**Scenario 5.** Clients A and B both read ETag `"v7"`; A's PATCH succeeds, and B's PATCH with `If-Match: "v7"` receives `412`. What should B do?

*Answer:* Re-GET the resource and new ETag, resolve conflicts, and build a new patch. Never drop the precondition to blindly overwrite.

**Scenario 6.** A PATCH appending an item to `/items/-` succeeded on the server, yet the response was lost. The client resends the same patch and gets two identical items. Why?

*Answer:* PATCH is not idempotent by default; `add` at the end of an array can produce duplicate effects. Control retries, reconcile state, or use preconditions/deduplication keys per contract.

**Scenario 7.** A server returns `Allow: GET, PATCH` without `Accept-Patch`. Can you conclude the endpoint has no valid PATCH format?

*Answer:* No. `Allow` only reports supported methods; lacking `Accept-Patch` means accepted media types aren't advertised there, so consult the API docs or server discovery mechanisms.

**Scenario 8.** PATCH succeeds with `204 No Content`. Where should the client look for the JSON result in the response?

*Answer:* There is no response body on `204`. If current state is needed, send GET or use the metadata/endpoint specified by the contract.

**Scenario 9.** A client sends PATCH without preconditions; the server returns `409 Conflict`. Is this always an `If-Match` failure?

*Answer:* No. `409` indicates conflict with state/constraints; `412` is the status specifically indicating an HTTP precondition failed. Read the error body and API contract.

**Scenario 10.** POST, PUT, and PATCH can all carry a JSON body. Can you infer the method's intent just by looking at the JSON?

*Answer:* No. Intent resides in **method + target URI + representation or patch document semantics**. POST requests resource-specific processing, PUT creates/replaces state at the URI, and PATCH applies changes per a patch format.

## 20. Key takeaways

**PATCH = apply a set of changes to the target resource according to an agreed patch document format.** It differs from PUT in that it **describes changes** rather than sending the full replacement state by default; and differs from POST by carrying dedicated patch-application semantics. Two common formats are **JSON Patch** (an ordered array of `op/path/value`) and **JSON Merge Patch** (updated keys, where `null` deletes a key and arrays replace whole arrays).

PATCH is **not safe**, **not idempotent by default**, yet **must be applied atomically**. When concurrent clients or network-failure retries are possible, use strong validators and `If-Match`, handle `412`, interpret `409`/`422` accurately in context, and reconcile outcomes instead of retrying blindly. Read the whole request/response—URI, Content-Type, Accept-Patch, status, ETag, Location, cache headers, redirects, and connection errors—to ensure client and server stay properly synchronized.

### Standards for further reference

- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html): PATCH semantics, atomicity, `Accept-Patch`, preconditions, and caching.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html): the six operations `add`, `remove`, `replace`, `move`, `copy`, `test`.
- [RFC 6901 — JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901.html): syntax for addressing JSON values.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): merge rules, `null`, and array replacement.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): method properties, conditional requests, status codes, and headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache invalidation for unsafe methods, freshness, and `Vary`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): carrying HTTP messages across protocol versions.

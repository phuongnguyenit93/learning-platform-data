# PUT: creating or replacing representation state at the target resource

**PUT** is an HTTP method asking the server to **create the state of the target resource if permitted, or replace its existing state with the state defined by the representation enclosed in the request content**. Unlike POST, where the target resource decides how to process submitted data, PUT expresses a specific intent: *make the resource at this URI have the state corresponding to the representation I am sending*.

For example, a profile configuration app can send `PUT /profiles/u42` with JSON containing the full editable profile state. If the resource already exists and the server accepts the request, the new content is applied at **that exact target URI**. If it does not yet exist and the server allows the client to create resources at that URI, the server can create it. HTTP does not grant creation permission or enforce any JSON schema by default; the API contract and resource policy determine the details.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. To understand PUT thoroughly, we trace the full HTTP request-response journey: URI, method, request headers and body, status and response headers, protocol versions, connections, caching, redirects, content negotiation, and transport failures.

After this lesson, you will be able to:

- Explain PUT as **creating or replacing state at the target URI** and compare it accurately with POST, PATCH, and GET.
- Read and build PUT requests/responses, and interpret `201 Created`, `200 OK`, `204 No Content`, and error statuses.
- Understand why **idempotent** does not mean every PUT yields the same status, leaves ETag unchanged, or is unconditionally safe to retry.
- Use `If-Match`, `ETag`, and `If-None-Match: *` to prevent unintended overwrites or enforce create-only semantics.
- Analyze cache invalidation, validators after data transformation, redirects, negotiation, and HTTP/1.1–HTTP/3 implications.
- Practice PUT using `curl` and Java `HttpClient`, while diagnosing connection failures or concurrent updates.

## 1. Understanding the target resource, representation, and post-PUT state

Consider the URI:

```text
https://api.example.com/profiles/u42
```

In a `PUT /profiles/u42` request:

| Component | Question it answers | Example |
|---|---|---|
| Scheme and host | Which system, over which protocol? | `https://api.example.com` |
| Path | Which target resource is being created/replaced? | `/profiles/u42` |
| Method | What does the client want the server to do with the target resource? | `PUT` |
| Request `Content-Type` | What format is the submitted representation? | `application/json` |
| Request body | What data describes the desired state? | `{"displayName":"Lan",...}` |
| `If-Match` (if used) | Proceed only if the resource is still at the expected version? | `"profile-v7"` |
| Response status | What did the server do and what is the outcome? | `204 No Content` |

**A resource** is the object identified by the URI; **a representation** is the content transmitted over HTTP to describe a state of that object. PUT asks that the target resource's state correspond to the submitted representation. This **does not mean the server must store the raw body byte-for-byte on disk**: the system can validate it, map it into a data model, update a database, and enforce constraints.

Nor should PUT be interpreted as "update a few arbitrary fields" merely because the body is JSON. **Semantically by default, PUT replaces the representation state at the target URI**, per the resource's contract. If required fields are omitted, the server may reject the request or apply replacement rules defined by the API; the client must not assume omitted fields will be preserved.

In APIs with field-level permissions, the server may manage data such as IDs, creation dates, or audit metadata outside the representation the client is allowed to replace. The contract must specify which parts of state fall under client responsibility; never assume PUT overwrites every database column.

### Flow for PUT replacing an existing resource

```mermaid
sequenceDiagram
    participant C as Client
    participant S as API /profiles/u42
    participant D as Storage
    C->>S: PUT /profiles/u42 + JSON + If-Match
    Note over S: Authenticate, authorize, validate content type and version
    S->>D: Write new representation state at target URI
    D-->>S: Commit succeeded
    S-->>C: 204 No Content (+ ETag if valid)
    C->>S: GET /profiles/u42
    S-->>C: 200 OK + current state
```

PUT and GET connect this way: PUT requests **setting state**, while GET requests **reading the current representation**. A PUT response may carry no body; the client can follow up with GET if it needs to inspect the post-processing representation.

## 2. Reading a PUT request and response in HTTP/1.1

Suppose the client already read the resource and received strong validator `ETag: "profile-v7"` from GET. The client wants to replace the profile using UTF-8 JSON:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
If-Match: "profile-v7"
Content-Length: 51

{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}
```

The server verifies the matching precondition, accepts, and stores the **request representation unmodified**; a valid response may be:

```http
HTTP/1.1 204 No Content
ETag: "profile-v8"
Cache-Control: no-store

```

Part-by-part explanation:

1. **`PUT`** is the method; **`/profiles/u42`** is the resource target, not an arbitrary operation named "update".
2. **`Content-Type: application/json`** describes the media type of the submitted body. The server can reject unsupported types with `415 Unsupported Media Type`.
3. **`Accept: application/json`** tells the server what response representation type the client wants *if the response has content*. A successful `204` still carries no content.
4. **`If-Match: "profile-v7"`** requires the current version to match the validator known to the client. On mismatch, the server typically returns `412 Precondition Failed`.
5. **`Content-Length: 51`** is the actual byte length of the illustrative ASCII JSON. HTTP/1.1 requires proper framing; the HTTP library should compute lengths instead of application code guessing.
6. **`204 No Content`** means the update succeeded and the response has no body. Do not attempt to parse JSON from an empty response.
7. **`ETag: "profile-v8"`** in this example is valid assuming the server stored the request representation **without transformation** and the validator reflects the new representation. This condition is critical for PUT (Section 8).
8. **`Cache-Control: no-store`** is a policy to avoid storing the response; PUT responses themselves are not cacheable under HTTP Semantics anyway.

The blank line separates headers from message content. The request has a JSON body; the `204` response has no body. If the body contains accented/non-ASCII characters, `Content-Length` must be measured in UTF-8 octets, not Unicode character count.

### Must PUT always send a body?

At the HTTP level, a PUT request can have empty content if the target resource defines a meaningful empty representation. However, **specific APIs typically require a valid representation**. Missing or empty bodies may be rejected for invalid media type, missing schema fields, or violated constraints. Do not use an empty PUT as a substitute for DELETE unless the API contract explicitly defines it.

## 3. Creating resources with PUT: the client chooses the target URI

PUT can also create a resource at the requested URI **if the server allows it**. For example, the client chooses a stable slug:

```http
PUT /documents/team-guide HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-None-Match: *
Content-Length: 45

{"title":"Team guide","summary":"HTTP notes"}
```

If no current representation exists at that URI and the server allows creation:

```http
HTTP/1.1 201 Created
Location: /documents/team-guide
Content-Type: application/json

{"id":"team-guide","title":"Team guide","createdAt":"2026-11-29T09:00:00Z"}
```

Here **`201 Created` is the standard status when PUT has created a previously nonexistent target resource**. `Location` can help the client confirm the resource URI, even though with PUT that URI was already in the request target. The response body may include server-generated fields such as creation time; it does not have to mirror the request body.

**`If-None-Match: *`** expresses the condition "create only if no current representation exists." If the resource already exists, the server typically returns `412 Precondition Failed`, preventing accidental overwrites of someone else's state. When the client already knows the URI to create, this pattern is safer than sending an unconditional PUT as an "upsert."

Not every endpoint supports creation via PUT. An API may restrict PUT to updating existing resources, reject invalid URIs, enforce write permissions, or require creation via POST so the server selects the ID. If the target resource has constraints forbidding the new representation, the server can return `409 Conflict` or another appropriate error.

### Choosing POST or PUT when creating resources?

| Need | Usually appropriate method | Example |
|---|---|---|
| Server assigns the ID; client asks a collection to process data to create a new item | **POST** to the collection | `POST /orders` → `Location: /orders/123` |
| Client already chose a specific URI and asks to establish state there | **PUT** to that URI | `PUT /documents/team-guide` |
| Only read current resource content | **GET** | `GET /documents/team-guide` |
| Only modify part of state with a suitable patch document | **PATCH** | `PATCH /documents/team-guide` |

**PUT does not randomly create a different URI at the server's discretion.** If the server wants content placed at another URI, HTTP provides appropriate redirect response mechanisms so the client can decide whether to send a request to the new target. This differs from POST, where the server typically processes a request on a collection URI and assigns a new resource URI as a result.

## 4. How do PUT, POST, PATCH, GET, and DELETE differ?

| Method | Core intent | Safe? | Idempotent per method semantics? |
|---|---|---|---|
| **GET** | Request to retrieve a resource representation | Yes | Yes |
| **HEAD** | Retrieve GET response info without content | Yes | Yes |
| **POST** | Ask target resource to process content per its own semantics | No | Not by default |
| **PUT** | Create or replace target resource state per submitted representation | No | **Yes** |
| **PATCH** | Apply a set of changes per patch document semantics | No | Not by default |
| **DELETE** | Request removing association between resource and current functionality | No | Yes |

**PUT is not safe:** the client actively requests modifying the target resource's state, so browsers, link previewers, or crawlers must never issue PUT automatically the way they issue GET.

**PUT is idempotent:** repeating the *same PUT request* under the same conditions has an intended effect on the target state equivalent to a single PUT. For example, sending the same full representation to `/settings/u42` does not mean "increment by one" each time, but "set settings to this value."

However:

- Idempotent **does not require identical responses**. The first creation may return `201`; a subsequent request with the same URI and body (if the server permits replacement) may return `200` or `204`.
- Idempotent **does not mean zero side effects**. The server may record logs, metrics, permission checks, audits, or history versions per application rules.
- Idempotent **does not guarantee the value stays the same forever** against concurrent changes from other requests. Clients need version preconditions to prevent overwrites.
- A PUT must not be designed with "increment balance on every call" semantics; such command-like behavior fits POST better.

## 5. Why PUT represents replacement, not partial patching

Suppose the current representation of `/profiles/u42` is:

```json
{
  "displayName": "Lan",
  "timezone": "Asia/Ho_Chi_Minh",
  "emailNotifications": true
}
```

The client sends:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"displayName":"Lan"}
```

**Do not assume the remaining two fields will be preserved.** Under replacement semantics, the server should treat the submitted representation as the new state within the scope managed by PUT. If the contract requires all fields, an incomplete request may be rejected. If the API defines defaults for missing fields, those values may change. Some APIs use PUT to update a few fields, but such behavior must be **explicitly documented**, rather than inferred by the client from the word PUT.

If the requirement is simply to change one field while preserving the rest, PATCH with an agreed patch format and rules is usually more appropriate:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"displayName":"Lan"}
```

`application/merge-patch+json` has its own semantics under JSON Merge Patch (RFC 7396). Never arbitrarily treat every PATCH JSON body as a merge patch; the API must declare the media type and update rules.

### Content-Range and PUT

Some clients think sending `Content-Range: bytes=0-1023/4096` in PUT will replace one segment of a large resource. **That is not standard partial PUT.** RFC 9110 requires an origin server to **reject a PUT containing a `Content-Range` header with `400 Bad Request`**, because the data is likely a partial slice mistakenly sent as a full representation.

If you need to replace part of a file, use a dedicated chunked upload contract or PATCH when the server supports an appropriate format. GET with `Range` is a **partial read** mechanism, not a partial write mechanism via PUT.

## 6. PUT outcomes: 201, 200, 204, and error statuses

| Status | Meaning when using PUT | Appropriate action |
|---|---|---|
| `201 Created` | PUT succeeded and created a new target resource | Read `Location`/metadata, consider GET for state |
| `200 OK` | Replaced existing resource successfully; response includes result representation/status | Read response body per `Content-Type` |
| `204 No Content` | Replaced successfully, no response content sent | Handle as success without parsing body |
| `301` / `308` | Target URI should permanently move to a new URI per redirect directive | Check `Location` and re-sending PUT |
| `307` | Temporary redirect preserving method when following | Verify target URI and body replayability |
| `400 Bad Request` | Invalid request, including PUT with `Content-Range` | Fix request/framing |
| `401 Unauthorized` | Valid authentication credentials required | Check credentials and `WWW-Authenticate` |
| `403 Forbidden` | Server understood request but refuses it | Check write permissions on the resource |
| `404 Not Found` | Resource not found or not disclosed, and creation not supported at this URI | Check URI and creation contract |
| `405 Method Not Allowed` | Target resource does not support PUT | Check `Allow` |
| `409 Conflict` | Representation conflicts with state or constraints of target resource | Check current data/business rules |
| `412 Precondition Failed` | `If-Match`, `If-None-Match`, or equivalent precondition failed | Re-read resource, resolve conflict |
| `413 Content Too Large` | Body exceeds server-accepted limit | Reduce size or switch upload mechanism |
| `415 Unsupported Media Type` | Request media type or content coding unsupported | Check `Content-Type` and `Content-Encoding` |
| `422 Unprocessable Content` | Content is syntactically parseable but instructions inside cannot be processed | Fix data per API contract |
| `428 Precondition Required` | Server requires update requests to include a precondition | Fetch validator then send `If-Match` |
| `429 Too Many Requests` | Rate limit exceeded | Slow sending rate, honor `Retry-After` if present |
| `500` / `502` / `503` / `504` | Server, gateway, or dependency error | Verify actual outcome and retry appropriately |

Per RFC 9110, when PUT **creates a new resource**, the origin server must indicate `201 Created` upon successful completion. When PUT **modifies an existing representation** successfully, the server must send `200 OK` or `204 No Content`. This rule helps clients distinguish creation from replacement, though status alone **is not enough to indicate how much the database contents changed**.

`409` and `412` are easily confused:

- `409 Conflict` indicates the content or action conflicts with resource state/constraints, e.g., the URI is reserved for image files yet the client sends incompatible data.
- `412 Precondition Failed` means **a client-requested header precondition was not satisfied**, commonly when `If-Match` contains a stale ETag.

Error codes should carry a clear application error schema if a body is present; do not rely solely on the status reason phrase to identify every business cause.

### Examples of 200 and 204 responses

Success with result:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}
```

Success without sending content:

```http
HTTP/1.1 204 No Content
ETag: "profile-v8"

```

Both can be valid for a PUT updating an existing resource. With `204`, there is no JSON body even if the request declared `Accept: application/json`.

## 7. Conditional PUT with ETag: avoiding overwriting someone else's update

Two clients reading a profile and then editing it creates a **lost update** problem:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /profiles/u42
    S-->>A: 200 + ETag "v7" + state S7
    B->>S: GET /profiles/u42
    S-->>B: 200 + ETag "v7" + state S7
    A->>S: PUT /profiles/u42 + If-Match "v7" + SA
    S-->>A: 204 + ETag "v8"
    B->>S: PUT /profiles/u42 + If-Match "v7" + SB
    S-->>B: 412 Precondition Failed
    Note over B: Re-GET and resolve conflict
```

If B sends PUT **without `If-Match`**, state from A can be overwritten by B's stale version. PUT remains idempotent, yet **does not prevent lost updates**. That is a critical reason to use conditional requests when multiple users or services can edit the same resource.

Safe update workflow:

1. Send `GET /profiles/u42` to receive the current representation and `ETag: "profile-v7"`.
2. Let the user edit state starting from that version.
3. Send `PUT /profiles/u42` with the new representation and `If-Match: "profile-v7"`.
4. On `200`/`204`, the update succeeded; on `412`, **re-GET** and let the client decide which changes to keep.
5. On `428 Precondition Required`, the server enforces preconditions to block unconditional updates.

**`If-Match` uses strong ETag comparison**; weak validators like `W/"profile-v7"` are unsuitable when exact byte-level change detection is needed. `If-Unmodified-Since` with `Last-Modified` can be used in some systems, though timestamp precision is usually lower than ETag.

To **create only when absent**, use `If-None-Match: *`. To **replace only when already present**, `If-Match: *` checks for the presence of a current representation, yet **does not protect against lost updates from version changes**; to ensure the exact version, use a specific ETag.

## 8. Server representation transformation and PUT's special ETag rule

A system might accept JSON and enrich it with server-managed information:

```json
// Client sends
{"displayName":"Lan"}

// Server normalizes or stores in another form
{"id":"u42","displayName":"Lan","updatedAt":"2026-11-29T09:00:00Z"}
```

Or the server may normalize whitespace, convert formats, or compute derived fields. **The representation stored by the server may differ from the body sent by the client.**

This directly governs `ETag`/`Last-Modified` in a **successful PUT response**:

> RFC 9110 specifies that an origin server **must not send a validator field** such as `ETag` or `Last-Modified` in a successful PUT response **unless** the stored representation is untransformed from the request content and that validator reflects the new representation.

This rule prevents the client from treating the body it just sent as a validated copy of the resource when the server actually altered the data during storage. If the server transforms the representation, the client can re-GET to retrieve the actual representation and new validator.

Decision diagram:

```mermaid
flowchart TD
    A[Server accepts PUT] --> B{Is representation stored untransformed?}
    B -->|Yes| C[Valid validator may be sent if it reflects the new representation]
    B -->|No| D[Do not send validator in successful PUT response]
    C --> E[Client uses result per contract]
    D --> F[Client runs GET to read new state and validator]
```

**Do not confuse a validator with a transaction ID.** `ETag` identifies a representation for HTTP conditional requests and caching; a business ID or database version may be mapped into an ETag, but must obey HTTP semantics.

### Representation constraints on the target resource

A server can restrict `/images/logo` to storing only `image/png`. If a client sends `image/jpeg`, the server can convert it to a valid format per policy, change the resource configuration if allowed, or reject it with `415 Unsupported Media Type`/`409 Conflict` depending on the situation and contract. Avoid returning success if the "replacement" could not actually be honored under advertised constraints.

## 9. PUT is idempotent, yet retries still face uncertain outcomes

Suppose a client sends PUT, the server commits, and the response is lost due to a network failure:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Storage
    C->>S: PUT /settings/u42 + new state
    S->>D: Write new state
    D-->>S: Commit succeeded
    Note over S,C: Link fails before client receives status
    C--xS: No HTTP response on client side
    Note over C: Unclear whether PUT succeeded
```

Because PUT is idempotent, if the request **has no version precondition or complex non-standard side effects**, resending the same representation is often a reasonable way to achieve the desired state when the outcome is unknown. However, **do not equate "idempotent" with "unconditionally safe to retry forever"**:

- If another client updated the resource via GET/PUT in between, retrying an unconditional PUT can **overwrite newer changes**. Use `If-Match` for concurrency control.
- If the initial PUT with `If-Match: "v7"` succeeded, a retry keeping that precondition may receive `412` because the current state is already `"v8"`. **`412` here does not prove the first attempt failed**; the client must GET and reconcile state.
- The server may create logs/audits or trigger associated workflows on every arriving PUT, even if the final target state is identical. HTTP does not automatically eliminate such side effects.
- If an error stems from permissions, media type, validation, or a clear conflict, retrying verbatim will not fix the cause.
- On timeouts, TLS failures, or gateway `502`/`504`, the client may not know whether the server applied the change; reconcile before proceeding with sensitive operations.

A good retry policy sets timeouts, backoff, max attempt counts, honors `429`/`503` and `Retry-After` when present, and tracks request IDs or resource state. For operations with non-standard side effects beyond replacing resource state, the API should expose appropriate deduplication or confirmation mechanisms.

## 10. PUT and caching: invalidating stale representations

**PUT responses are not cacheable under HTTP Semantics.** However, a successful PUT can render **cached GET/HEAD responses for the same resource stale/invalid**.

Example:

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
    Note over K: Invalidate GET/HEAD cache of target URI
    K-->>C: 204 No Content
    C->>K: GET /profiles/u42
    K->>S: GET /profiles/u42 because old entry was invalidated
    S-->>K: 200 + ETag "v8" + new body
    K-->>C: 200 + new body
```

Per RFC 9111, a cache **must invalidate stored responses for the target URI** upon receiving a non-error response to an unsafe method like PUT, according to invalidation rules. The cache may also need to invalidate certain URIs indicated by `Location` or `Content-Location` when conditions are met and they share the same origin. Whether the cache observes the PUT, multiple CDN tiers, or external cache configurations also affects how effective this mechanism is.

Do not expect `Cache-Control: max-age=60` on a **PUT response** to make that response a cacheable GET representation. POST has specific caching exceptions, whereas a PUT response **is not eligible for reuse like GET**. After PUT, if the client wants to read the new version, use GET or read the response representation per contract; for caching, rely on GET/HEAD responses with appropriate `ETag`, `Cache-Control`, and `Vary`.

On the other hand, applications can still encounter **stale data** if PUT requests bypass the cache holding the data, if multiple cache tiers are uncoordinated, or if cache keys misidentify URIs. When diagnosing, trace request paths, cache headers, and purge/invalidation mechanisms in the deployed system.

## 11. Content negotiation: submitted body differs from returned representation

PUT typically carries a request body, so distinguish the two transfer directions:

| Field | Direction | Example | Meaning |
|---|---|---|---|
| Request `Content-Type` | Client → server | `application/json` | Media type of the representation to place at the target URI |
| Request `Content-Encoding` | Client → server | `gzip` | How request content is encoded/compressed |
| Request `Accept` | Client → server, for response | `application/json` | Representation type the client wants returned |
| `Accept-Language` | Client → server, for response | `vi, en;q=0.8` | Preferred language of the response |
| Response `Content-Type` | Server → client | `application/json` | Actual content type returned if a body is present |
| Response `ETag` | Server → client | `"profile-v8"` | Validator when valid to send |
| Response `Vary` | Server → client | `Accept-Language` | Request headers influencing representation selection |

**`415 Unsupported Media Type`** typically relates to an unsupported request representation. **`406 Not Acceptable`** typically relates to inability to produce a response representation satisfying `Accept`. **`409 Conflict`** relates to resource state/constraints rather than media type syntax alone.

For example, a client can send JSON to replace configuration state, yet receive an HTML summary of the result if the API supports it and the client asks with `Accept: text/html`. That does not turn PUT into POST; the method conveys intent to replace target resource state, while negotiation governs representation format.

For file uploads, the client must send the actual `Content-Type`, e.g., `image/png` or `application/pdf`, rather than trusting MIME types from filename extensions. If compressing the request, the server must genuinely support the corresponding `Content-Encoding`. In JSON, UTF-8 byte length may differ from character count; with compression, transmitted byte length changes further.

## 12. PUT redirects: watch method and body preservation

A server may return a redirect if the resource must be accessed at another URI:

```http
PUT /users/42/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"theme":"dark"}
```

```http
HTTP/1.1 308 Permanent Redirect
Location: /profiles/u42/preferences

```

If the client follows `308`, the next request must still be **PUT** and must transmit the request content to the new URI. `307 Temporary Redirect` also preserves the method when redirecting. With large uploads or non-replayable streaming bodies, clients may be unable to auto-follow; design stable URIs and handle redirects deliberately.

`301`/`302` have historical compatibility behaviors causing some clients to convert POST to GET; with PUT, never assume "a redirect turns it into GET." `303 See Other` directs the client to retrieve another URI, typically using GET to read the result after an operation.

Specifically:

- Never automatically follow redirects to unfamiliar hosts and replay bodies containing sensitive data.
- Verify target URI, post-redirect method, and `Authorization`/cookie policies before proceeding.
- A redirect does not mean the prior operation committed successfully, unless confirmed by the contract and specific status.
- If the server disallows PUT on the target URI, it can return `405` with `Allow` rather than silently creating a different resource.

## 13. HTTP/1.1, HTTP/2, HTTP/3, and PUT transport errors

PUT semantics remain identical across protocol versions, though how requests travel on the wire differs:

| Version | Transport mechanism | Points to note when sending PUT |
|---|---|---|
| HTTP/1.1 | Request line, headers, and body; framed via `Content-Length` or `Transfer-Encoding: chunked` per rules | Body may be written across multiple socket writes; message boundaries must be accurately framed |
| HTTP/2 | Pseudo-headers and frames over multiplexed streams on one TCP connection | `:method = PUT` and `:path` carry the same meaning as HTTP/1.1 |
| HTTP/3 | HTTP streams running over QUIC | Different transport layer, does not make PUT a new method |

Example PUT metadata in HTTP/2 or HTTP/3:

```text
:method = PUT
:scheme = https
:authority = api.example.com
:path = /profiles/u42
content-type = application/json
```

A PUT body can be very large, such as uploading a complete file. Server and client must enforce appropriate size, time, rate, and memory limits. HTTP/1.1 can use `Expect: 100-continue` so the client waits for preliminary server approval before sending a large body; `100 Continue` is an **interim response**, not the final PUT status. The server can still reject the request if authentication, authorization, or validation fails.

Distinguish three scenarios:

1. **HTTP response received**, e.g., `412`, `413`, `500`: a real status code exists; handle per the status's meaning.
2. **DNS/TCP/QUIC/TLS/timeout before a response**: the client received no HTTP status; never arbitrarily label it `500`.
3. **Connection lost after server received the request and possibly committed**: update state is **unknown to the client**; use GET, validators, or reconciliation mechanisms to verify before deciding to retry.

HTTP does not equate one TCP write with one complete request. Manually implementing framing—especially across `Content-Length`, `Transfer-Encoding`, HTTP/2/3 frames, compression, and chunked uploads—is error-prone; let an HTTP library handle it.

## 14. Authentication, authorization, and data protection with PUT

PUT can modify sensitive information or resource configuration, so the server needs:

- **HTTPS** to protect body and headers in transit; PUT does not encrypt data by itself.
- **Authentication** to identify the caller, and **authorization** to verify permission to replace state at the specific URI, tenant, and fields.
- **Validation** of schema, data types, required fields, body size, media type, and business constraints.
- **Version precondition checks** via `If-Match` or equivalent to avoid lost updates where needed.
- **Appropriate CORS and CSRF policies** for cookie-based web apps. Cross-origin browser PUTs typically require preflight; CORS does not replace authentication and CSRF protections.
- **Rate limits and safe logging**, avoiding logging passwords, tokens, or entire JSON payloads with personal data; use request IDs to trace errors.
- **Mass assignment control**: allow updating only permitted fields, never binding raw input directly into domain models containing fields like `role`, `ownerId`, or `isAdmin` without checks.

Even though the method is idempotent, the server must authenticate **every** request. Never skip authentication on PUT under the rationale that "calling it again changes nothing."

## 15. Practicing PUT with curl

The `example.com` domains below are solely for syntax illustration and must not be assumed to be real APIs.

### 15.1. Replacing JSON with PUT

```bash
curl -i -X PUT 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'If-Match: "profile-v7"' \
  --data-binary '{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}'
```

Here:

- `-X PUT` tells cURL to use the PUT method.
- `--data-binary` sends the body verbatim, useful when preserving exact bytes; `Content-Type` declares JSON.
- `If-Match` only behaves as expected if validator `"profile-v7"` was genuinely issued by the server for the current representation. Hardcoded example headers must not be used in applications without reading the ETag first.
- `-i` prints status and response headers, helping distinguish `200`, `204`, and `412`.

Before editing an actual profile, use GET to obtain the current body and ETag. After PUT, if the response is `204`, send GET if you need the new representation. Do not assume success merely because cURL exits with code 0: cURL can receive HTTP `4xx`/`5xx` while the connection succeeds; always inspect the status.

### 15.2. Create only if it does not exist

```bash
curl -i -X PUT 'https://api.example.com/documents/team-guide' \
  -H 'Content-Type: application/json' \
  -H 'If-None-Match: *' \
  --data-binary '{"title":"Team guide","summary":"HTTP notes"}'
```

If the resource does not yet exist and the API supports creation via PUT, the outcome may be `201`. If it already exists, `412` signals the create-only condition was not met. Never strip `If-None-Match: *` and resend unconditionally if overwriting is disallowed.

### 15.3. Uploading a full file representation

```bash
# -T (or --upload-file) uploads a file using HTTP PUT by convention
curl -i -T './guide.pdf' \
  -H 'Content-Type: application/pdf' \
  'https://storage.example.com/documents/guide.pdf'
```

`-T` reads a file from the client machine. This uploads the **entire representation** to the target URI, not an automatic partial upload. If chunked/resumable uploads are needed, use the protocol specified by the storage service; never attach `Content-Range` to an ordinary PUT.

In Windows PowerShell 5.1, use `curl.exe` to run real cURL instead of the `curl` alias. Backslash `\` line continuations in examples suit Unix shells; in PowerShell, write the command on one line or use PowerShell's continuation syntax.

### 15.4. Observing redirects and errors

```bash
curl -v -i --max-time 10 -X PUT \
  'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  --data-binary '{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}'
```

When analyzing redirects, inspect `Location` and the method sent on **each hop**. Do not blindly add `-L` before confirming the target host is trusted and the body is replayable.

## 16. PUT with Java HttpClient (Java 11+)

Java provides APIs for sending PUT and handling responses:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PutExample {
    public static void main(String[] args) throws Exception {
        String json = "{\"displayName\":\"Lan\","
                + "\"timezone\":\"Asia/Ho_Chi_Minh\"}";

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/profiles/u42"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("If-Match", "\"profile-v7\"")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int status = response.statusCode();
        System.out.println("Status: " + status);

        if (status == 201) {
            System.out.println("Created: " +
                    response.headers().firstValue("Location").orElse("(same URI)"));
        } else if (status == 200) {
            System.out.println("Replaced: " + response.body());
        } else if (status == 204) {
            System.out.println("Replaced, no response body.");
        } else if (status == 412) {
            System.out.println("Version no longer matches; GET to resolve conflict.");
        } else if (status == 428) {
            System.out.println("Server requires an update precondition.");
        } else {
            System.out.println("Need to handle status: " + status);
        }

        response.headers().firstValue("ETag")
                .ifPresent(value -> System.out.println("ETag: " + value));
    }
}
```

**Explanation:**

- `PUT(BodyPublishers.ofString(...))` sets the PUT method and sends the UTF-8 request body. `HttpClient` handles necessary framing.
- `header("If-Match", "\"profile-v7\"")` demonstrates version control; in a real application you must obtain the ETag from the resource's GET response.
- `Redirect.NEVER` allows inspecting `3xx` responses and `Location`. If redirect-following is enabled, check method/body replay rules.
- `statusCode()` is only valid when `client.send(...)` returns a response; when `IOException` or `InterruptedException` occurs due to connection error or thread interruption, the client may not have received an HTTP status.
- With `204`, the body is empty; with `200`, check `Content-Type` before deserializing.
- If PUT succeeds yet the server transforms the representation, do not expect an `ETag` in the PUT response: per RFC 9110, servers must not send validators unless the representation was stored untransformed.

The example uses an illustrative endpoint and cannot succeed without a live server supporting that URI. In real implementations, cleanly separate request building, JSON parsing, business error handling, and retry logic.

## 17. Diagnosing a PUT returning unexpected results

An inspection workflow from request to final state:

1. **URI and method:** Are `PUT`, scheme, host, path, and query accurate? Did you accidentally call POST on a collection or send PUT to a resource that does not support it?
2. **Body and media type:** Is the JSON complete per contract? Did you send an empty body, missing fields, wrong `Content-Type`, wrong `Content-Encoding`, or oversized content?
3. **Framing/transport:** Did the request finish transmitting over TLS/TCP/QUIC? Was there a timeout or failure before receiving a response? Never label socket errors as `500`.
4. **Status:** `201` means newly created, `200`/`204` mean replaced successfully, `409` is conflict, `412` is precondition, `428` requires precondition; `415` and `422` relate to content type/processing.
5. **Version conditions:** Does `If-Match` match the current strong ETag? Did another client write while you were editing? Did `If-None-Match: *` reject a create-only attempt?
6. **Representation and validator:** Does the server transform input? If so, do not use a validator from a successful PUT response contrary to rules; re-GET to read the new state.
7. **Cache and redirects:** Does GET after PUT still return stale cache? Which caches did PUT pass through? Did the client auto-follow `307`/`308` and replay the body to another URI?
8. **Permissions and business effects:** Are authentication/authorization correct? Were restricted fields overwritten, was the wrong resource ID used, or did database concurrency occur?
9. **Retry:** Was the response lost after commit? If retrying with the old `If-Match` returns `412`, reconcile state rather than concluding the initial PUT failed.

Common design mistakes:

| Symptom | Possible mistake | Resolution |
|---|---|---|
| `PUT 204` yet client reports JSON parse error | Assuming every success has a response body | Skip body parsing on `204` |
| Sending JSON with only `displayName` wipes other fields | Confusing PUT with per-field patching | Send full representation or use PATCH per contract |
| User A overwrites User B's changes | Unconditional PUT updates | Use `If-Match` and handle `412` |
| Trying partial upload using `Content-Range` in PUT | Confusing GET Range with partial writes | Use a dedicated upload protocol or PATCH if supported |
| PUT committed yet retry receives `412` | Validator from before the first write is now stale | GET to reconcile state and verify initial outcome |
| GET after PUT still returns old data | Uninvalidated cache or stale read replica | Check cache, replication lag, and request path |
| No `ETag` after PUT | Server transformed data or omits validators | Re-GET to fetch current representation/validator |
| `415` when PUTting an image | Unsupported media type or encoding | Send proper `Content-Type` and representation |
| `308` causes client to send PUT to another host | Automatic redirect replaying body | Check target URL, permissions, and follow policy |
| PUT succeeds yet `role` gets altered unexpectedly | Uncontrolled binding of all JSON fields | Whitelist fields and enforce server-side authorization |

### Special scenario: error response yet resource changed

A server can commit an update and then fail while generating the response or when a proxy relays the result back to the client, leaving the client with `500` or just a timeout. For an unconditional PUT, the same representation can be resent under a bounded retry policy, while mindful of concurrent modifications. For a PUT with `If-Match`, never drop the precondition just to retry: re-GET to verify state and decide next steps.

## 18. Practical self-check questions

**Scenario 1.** A client knows the URI `/documents/guide-v2` in advance and wants to create the resource at that exact URI if it does not yet exist. Which method and condition are appropriate?

*Answer:* `PUT /documents/guide-v2` with `If-None-Match: *` if the server supports creation via PUT. If created successfully, the server returns `201 Created`. If it already exists, `412` is typically returned.

**Scenario 2.** Sending the same PUT to the same URI twice returns `201` the first time and `204` the second time. Does this break PUT's idempotency?

*Answer:* No. Idempotency refers to the intended effect on resource state, not requiring identical statuses. The first call creates the resource, and the second can replace it with the same representation.

**Scenario 3.** Using PUT with a body of only `{"displayName":"Lan"}` to rename a 5-field profile. Are the remaining 4 fields guaranteed to be preserved?

*Answer:* No. PUT expresses replacing representation state. Check the contract regarding full representations and omitted fields, or use PATCH when appropriate for partial updates.

**Scenario 4.** Two clients both GET and receive `ETag: "v7"`. Client A's PUT succeeds, then Client B sends `If-Match: "v7"` and receives `412`. How should B proceed?

*Answer:* Client B must re-GET the new state, resolve conflicts, and attempt an update with the new validator if needed; do not drop `If-Match` to blindly overwrite.

**Scenario 5.** PUT succeeds, but the server normalizes the JSON and adds `updatedAt`. Can it emit an `ETag` in the successful PUT response purely for the client's convenience?

*Answer:* No. Under RFC 9110, a validator in a successful PUT response may only be emitted if the stored representation was not transformed relative to the request content and the validator reflects the new version. The client can re-GET instead.

**Scenario 6.** A user sends `PUT /files/video.mp4` with `Content-Range: bytes=0-1023/4096` to write the initial bytes. What should the server do per the standard?

*Answer:* The origin server must reject a PUT containing `Content-Range` with `400 Bad Request`. Use a partial update mechanism that the server actually supports.

**Scenario 7.** A client sends PUT and times out. Is it certain the update did not happen? And can the version precondition be dropped on retry?

*Answer:* It is not certain the update failed to happen; the response may have been lost after commit. If `If-Match` was used earlier, keep concurrency-control rules, re-GET to reconcile, and decide—never drop preconditions recklessly.

**Scenario 8.** A cache already stored a GET of `/profiles/u42`, then observes a successful PUT to the same URI. What should the cache do?

*Answer:* Per RFC 9111 rules for unsafe requests receiving non-error responses, the cache must invalidate stored responses for the target URI within its scope. Do not treat the PUT response as a cacheable GET copy.

## 19. Key takeaways

**PUT = create or replace the state of the resource pointed to by the target URI according to the request representation.** Unlike POST, PUT targets **that exact resource**. Unlike PATCH, PUT carries **replacement** semantics, not "modify only the included fields" by default. PUT is idempotent but not safe; idempotency does not replace version control, authentication, or handling ambiguous outcomes on network errors.

Read the complete request-response: URI identifies the resource, method expresses effect, `Content-Type` describes the submitted body, `If-Match`/`If-None-Match` guard the operation, status reports creation vs. update, and response headers/body describe the outcome. Check `ETag`, cache invalidation, redirects, content negotiation, and transport errors before concluding client and server state are properly synchronized.

### Standards and references

- [RFC 9110 — HTTP Semantics, Section 9.3.4 PUT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4): PUT definition, create/replace, validators in successful PUT responses, and `Content-Range`.
- [RFC 9110 — Section 9.2 Method Properties](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2): safe and idempotent.
- [RFC 9110 — Section 13 Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13): `If-Match`, `If-None-Match`, and validators.
- [RFC 9110 — Section 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `201`, `204`, `409`, `412`, `428`, and other codes.
- [RFC 9111 — HTTP Caching, Section 4.4 Invalidation](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.4): cache invalidation after unsafe methods.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html) and [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): when partial updates are needed.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): carrying the same HTTP semantics across protocol versions.

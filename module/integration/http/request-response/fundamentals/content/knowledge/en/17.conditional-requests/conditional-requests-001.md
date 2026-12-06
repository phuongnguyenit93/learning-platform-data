# Validators and the Goal of Avoiding Unnecessary Data Transmission or Writes

When a client calls `GET /books/7` a second time, does the server need to resend the entire JSON if the data has not changed at all? When two people edit the same record concurrently, should the server accept an update based on stale data, unintentionally overwriting someone else's changes? **HTTP conditional requests** solve these two scenarios by letting the client send a **validator-based condition**.

A validator is information provided by the server so a client or cache can **identify the version of a resource's representation**. The two common types are the **entity tag (ETag)** and the **last modification time (Last-Modified)**. Clients use them in conditional fields such as `If-None-Match`, `If-Match`, `If-Modified-Since`, or `If-Unmodified-Since`.

This lesson places validators along the HTTP request–response journey: from URIs, methods, and status codes, through header fields and bodies, to caching, redirects, content negotiation, connections, and error inspection. The most important goal is knowing **when content does not need to be transferred again** and **when a write operation should not be performed**.

## 1. Two problems that validators solve

| Problem | Without conditions | Using validators and conditional requests | Typical outcome |
| --- | --- | --- | --- |
| **Avoid retransmitting data** | Every fetch returns the entire document, even when unchanged | The client/cache sends a known ETag or modification date to ask "has anything changed?" | `304 Not Modified`, without resending the representation body |
| **Avoid overwriting newer updates** | A client writes data based on an older version and can erase another user's changes | The client sends the condition "only write if the current version is still the one I read" | If it does not match: `412 Precondition Failed`, without performing the unsafe write |
| **Create only when the resource does not exist** | Two clients both create the same URI and may overwrite existing data | The write request uses `If-None-Match: *` | If the resource already has a current representation: `412` |

The two problems serve different goals but rely on the same idea: **let the server check the current state before resending or modifying a resource**.

```mermaid
flowchart TD
    A["Client already knows a validator"] --> B{"Request purpose?"}
    B -->|"Read, avoid re-downloading"| C["GET + If-None-Match"]
    C --> D{"Does the current representation still match?"}
    D -->|"Yes"| E["304: reuse stored copy, do not transfer new content"]
    D -->|"No"| F["200: send new representation and new validator"]
    B -->|"Write, avoid overwriting"| G["PUT/PATCH + If-Match"]
    G --> H{"Does the current version match?"}
    H -->|"Yes"| I["Evaluate and process update, then return result"]
    H -->|"No"| J["412: do not perform that write operation"]
```

**Note:** `304` and `412` are **status codes**, not ETag values. Validators live in HTTP fields; the status indicates how the server handled the condition.

## 2. What does a validator describe?

A single URI can have multiple different representations: JSON/HTML, Vietnamese/English, with or without content coding, or versions changing over time. A validator is associated with the **selected representation** and can be used by the server when comparing request conditions.

For example, the client reads a resource:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v3"
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Cache-Control: max-age=60
Content-Length: 22

{"id":7,"name":"Book"}
```

We read this as follows:

- **`/books/7`** is the request target; `Host` helps identify the resource URI.
- **`200 OK`** indicates that the `GET` request succeeded and a representation is being sent.
- **`Content-Type`** describes the JSON data format; the body `{"id":7,"name":"Book"}` is **22 ASCII bytes** long.
- **`ETag: "book-7-v3"`** is the entity tag issued by the server for the selected representation. The client should **store the exact value**, including the double quotes.
- **`Last-Modified`** states the time the server believes the representation was last modified, in HTTP-date format.
- **`Cache-Control: max-age=60`** allows a compliant cache to treat the response as fresh under the relevant rules for a period of time; the validator remains useful when revalidation is needed.

The server is **not required** to send both `ETag` and `Last-Modified` in every response. When both are present, the client/cache can prioritize the validator appropriate to its goal and HTTP rules.

### 2.1. An ETag is not a mandatory checksum, password, or resource UUID

```http
ETag: "book-7-v3"
```

This is an **opaque** value to the client: do not split `book`, `7`, `v3` on your own to infer the versioning algorithm or resource content. An ETag may be implemented using a hash, a version counter, or another mechanism, but HTTP does not require it to be a **cryptographic checksum** or a business ID. Nor does an ETag **replace** `Authorization`, and it must not be treated as a secret proving permission to modify data.

The opaque tag portion of an ETag is case-sensitive. For example, `"Book-V3"` and `"book-v3"` must not be assumed to be identical. Clients use the exact syntax of the entity tag when populating conditional fields.

### 2.2. Last-Modified is not an absolute version lock

```http
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
```

Its advantage is that it is easy to observe and apply in systems that already track modification dates. Its limitation is that its resolution is typically **one second**; two rapid edits can share the same represented timestamp. Server clocks, synchronization processes, and implementation details can also make a timestamp insufficiently accurate for detecting every conflict.

Therefore, when **concurrent write control** is needed, a properly server-managed **strong ETag** is usually more reliable than relying solely on `Last-Modified`.

## 3. Strong validators and weak validators

HTTP distinguishes between **strong** and **weak** validators. For entity tags:

```http
ETag: "book-7-v3"
```

is the syntax of a **strong ETag** (without the `W/` prefix), whereas:

```http
ETag: W/"book-7-v3"
```

is a **weak ETag**. The `W/` marker is a meaningful part of the syntax; you must not strip it yourself.

| Property | Strong validator | Weak validator |
| --- | --- | --- |
| Design criterion | Must distinguish meaningful changes at the representation data level under strong validator rules | May treat byte-different representations that are semantically equivalent as the same version |
| Entity tag example | `"book-7-v3"` | `W/"book-7-v3"` |
| Cache validation with `If-None-Match` | Usable | Usable, via **weak comparison** |
| Write condition `If-Match` | Uses **strong comparison** | Does not match under strong comparison |
| Range/`If-Range` in ETag form | Requires a strong ETag | Weak ETag must not be used as `If-Range` |

### 3.1. ETag comparison is not ordinary string comparison

| Value A | Value B | Strong comparison | Weak comparison |
| --- | --- | --- | --- |
| `"v3"` | `"v3"` | Match | Match |
| `W/"v3"` | `"v3"` | **No match** | Match |
| `W/"v3"` | `W/"v3"` | **No match** | Match |
| `"v3"` | `"v4"` | No match | No match |

Reason: weak comparison ignores the strong/weak distinction when comparing the opaque tag; strong comparison requires **both tags to be strong** and their opaque parts to be identical. Which comparison function applies is defined by the **specific HTTP field**, not decided ad hoc by the application based on filenames.

### 3.2. How does content negotiation affect validators?

The same URI can return JSON, HTML, or `gzip`-encoded content. These variants can have **different representation data**. If a server provides strong ETags, it must manage ETags consistently with strong validator requirements; it must not use the same strong tag to assert that different representation bytes are identical under strong criteria.

For example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "book-7-json-gzip-v3"

```

This block only illustrates **header fields**, not a complete response with framing. `Vary` tells caches that representation selection depends on `Accept-Encoding`; the validator needs to be tied to the selected variant. Do not take the ETag of a gzipped version and arbitrarily infer that all uncompressed versions share the same strong validator.

## 4. Conditional GET: avoiding retransmitting unchanged content

Suppose on the first call the client received 22 bytes of JSON with `ETag: "book-7-v3"`. Next time, when it needs to validate its stored copy, it sends:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "book-7-v3"

```

**`If-None-Match`** means: perform the method only on the condition that **no current representation matches the given entity tags**. For `GET` or `HEAD`, if the condition fails because the representation has not changed, the server returns **`304 Not Modified`** instead of resending the content.

### 4.1. Unchanged case: `304 Not Modified`

```http
HTTP/1.1 304 Not Modified
ETag: "book-7-v3"
Cache-Control: max-age=60

```

- The response **has no body**. No `{"id":7,...}` JSON is sent.
- `ETag` and `Cache-Control` are metadata for cache validation/updating, not a new 0-byte representation.
- The client/cache can **reuse the appropriate stored copy**, provided caching and validation conditions are met.
- The header section is still transferred; savings are mainly in representation data, which does not mean total network cost is zero.

### 4.2. Changed case: `200 OK` and new representation

If the resource has changed to the name `Revised`, the server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v4"
Cache-Control: max-age=60
Content-Length: 25

{"id":7,"name":"Revised"}
```

The value `{"id":7,"name":"Revised"}` is **25 ASCII bytes**. The cache must update the stored representation and appropriate validator if storage is allowed. When `If-None-Match` does not match, `GET` is processed and returns a result according to normal semantics; `200` is a common example, though other statuses may still be appropriate depending on the situation.

```mermaid
sequenceDiagram
    participant C as Client/Cache
    participant S as Origin
    C->>S: GET /books/7
    S-->>C: 200 + ETag "v3" + body
    Note over C: Store representation and validator if allowed
    C->>S: GET + If-None-Match "v3"
    alt Unchanged
        S-->>C: 304 + metadata, no body
        Note over C: Reuse appropriate stored representation
    else Changed
        S-->>C: 200 + ETag "v4" + new body
    end
```

### 4.3. Using `If-Modified-Since` when no suitable ETag is available

If the client only has a modification date:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

For `GET`/`HEAD`, when the time condition indicates the representation **has not been modified since that point** according to applicable rules, the server may return `304`. If there are changes, the server processes `GET` and usually returns the new version.

**Important precedence:** If a request includes **both `If-None-Match` and `If-Modified-Since`**, the recipient must **ignore `If-Modified-Since`** under the standard precondition evaluation order. ETag is the prioritized mechanism in this situation.

### 4.4. When a cache copy is still fresh, sending a conditional request is not always necessary

Suppose a response has `Cache-Control: max-age=60` and the cache still considers it fresh under applicable rules. The cache can **immediately reuse the stored representation** without sending a request to the origin. When revalidation is needed (for example, the stored copy is stale, a policy requires revalidation, or a corresponding cache directive applies), validators enable exchanging a conditional request and a `304` response.

Distinguish the two behaviors:

| Behavior | Communicates with origin? | Resends content? |
| --- | --- | --- |
| Cache serves a suitable **fresh** copy | Usually **no** | Not retransmitted from origin |
| Cache **revalidates**, validator still matches | Yes: conditional request → `304` | Does **not** resend representation body |
| Cache revalidates, validator does not match | Yes: conditional request → new response | May send a new representation |

`Cache-Control: no-cache` is not strictly synonymous with `no-store`: a response with `no-cache` may be stored but must be **revalidated before reuse**, whereas `no-store` directs not storing it within the directive's scope.

## 5. Conditional writes: avoiding overwriting someone else's data

Another important purpose of validators is **optimistic concurrency control**: the client does not lock the record for the entire time the user is editing, but asks the server to write only if the current version still matches the version the client read.

### 5.1. The lost update problem

Suppose two clients A and B both read a book record at version `"book-7-v3"`:

1. **A** and **B** both call `GET /books/7` and receive `ETag: "book-7-v3"`.
2. **A** edits the book title and saves successfully; the server advances the validator to `"book-7-v4"`.
3. **B** is still working based on `v3` data. If B sends an unconditional `PUT`, B can accidentally **overwrite** A's edit.

Adding `If-Match` to B's request tells the server to **process only if the current representation is still version v3**.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /books/7
    S-->>A: 200 + ETag "v3"
    B->>S: GET /books/7
    S-->>B: 200 + ETag "v3"
    A->>S: PUT + If-Match "v3"
    S-->>A: 204 + ETag "v4" (example)
    B->>S: PUT + If-Match "v3"
    S-->>B: 412 Precondition Failed
    Note over B: Reload current version and resolve conflict
```

### 5.2. Concrete HTTP example

Client B has read ETag `"book-7-v3"` and wants to write:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: "book-7-v3"
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Mine"}
```

If the server still has a representation matching `"book-7-v3"`, the `If-Match` condition holds and the server **may** process the `PUT` operation under normal semantics. If A has already updated it to `"book-7-v4"`, the server must **not perform the write whose precondition failed** and typically returns:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

The `412` response here has a 0-byte body; the server can also return an error explanation body per the API contract. `412` is not `409 Conflict`: `412` specifically indicates that **an HTTP precondition failed**. `409` can describe other application-defined conflicts.

**Do not automatically retry the write with a new ETag** without reviewing the other user's changes. The safe approach is usually to reload the representation, display the conflict or merge data according to business rules, and only then send a new conditional request.

### 5.3. `If-Match` uses strong comparison

```http
If-Match: "book-7-v3"
```

This condition applies **strong comparison** against the current entity tag. A weak tag like `W/"book-7-v3"` is not suitable for accurately expressing a write condition under strong comparison. Never strip `W/` yourself to turn a weak tag into a strong tag.

`If-Match: *` can be used to allow an operation only if the target resource **has a current representation**. However, `*` does not prove that the client is working on a specific version, so it does not replace strong ETag comparison when preventing lost updates is required.

### 5.4. Date-based condition: `If-Unmodified-Since`

When no suitable ETag is available, the client can use:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 21

{"id":7,"name":"New"}
```

This field asks to **perform the method only if the representation has not been modified since the stated timestamp** under HTTP rules. If it has been modified after that timestamp, the server typically returns `412` and does not perform the write. However, time resolution and reliability constraints generally make this a weaker mechanism than a properly managed strong ETag.

If both `If-Match` and `If-Unmodified-Since` are present, the server **ignores `If-Unmodified-Since`** according to the precondition evaluation order.

## 6. `If-None-Match: *` — create a resource only if it does not yet exist

Updates are not the only case. A client may want to create a known URI **without overwriting an existing resource**, for example creating a configuration profile once:

```http
PUT /configs/team-a HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json
Content-Length: 15

{"name":"Book"}
```

`If-None-Match: *` requires the condition that there is **no current representation** for the target resource. For a state-changing method like `PUT`:

| Resource state at check time | Condition result | Typical behavior |
| --- | --- | --- |
| No current representation exists | **Satisfied** | Server may create the resource, often `201 Created` |
| A current representation already exists | **Not satisfied** | `412 Precondition Failed`, no overwrite |

Do not confuse this with `If-Match: *`: that condition requires a current representation **to exist**, whereas `If-None-Match: *` requires one **not to exist**. On `GET`/`HEAD`, an unsatisfied `If-None-Match` typically leads to **`304`**, whereas for other methods it is typically **`412`**.

**Design note:** `If-None-Match: *` guards an existence condition at a specific URI under HTTP semantics. It does not by itself solve every type of database uniqueness constraint; the server must still check business rules and enforce the write condition consistently.

## 7. Comparison table of key preconditions

| Request field | Based on | Question the server needs to answer | Common methods | If the condition fails |
| --- | --- | --- | --- | --- |
| `If-Match: "v3"` | ETag, **strong comparison** | Is the current representation the exact known version? | `PUT`, `PATCH`, `DELETE` | Typically `412`; standard exception exists when the operation was already applied |
| `If-None-Match: "v3"` | ETag, **weak comparison** | Does the current representation **not match** that tag? | `GET`, `HEAD`; can also be used on write methods | `304` for `GET`/`HEAD`; `412` for other methods |
| `If-None-Match: *` | Existence of a current representation | Can we confirm the resource has no current representation? | `PUT` create-if-absent | `412` if the URI already has a current representation |
| `If-Modified-Since: <date>` | Modification date | Has the representation changed after that time? | `GET`, `HEAD` | `304` if unchanged per rules |
| `If-Unmodified-Since: <date>` | Modification date | Has the representation not changed after that time? | Write methods | Typically `412` |
| `If-Range: "strong-tag"` | Strong validator or valid HTTP-date | Does the range still apply to the same representation? | `GET` with `Range` | Ignore `Range` and return the appropriate full representation; do not use `412` solely because `If-Range` mismatched |

**`If-Range` is a specialized case** of partial resource retrieval: the client wants to resume downloading a byte range only if the representation has not changed. If the validator does not match, the server can send the full representation instead of stitching bytes from two different versions. Weak ETags **must not be used** in `If-Range`.

### 7.1. Precedence order when a request has multiple conditions

Under the RFC 9110 precondition evaluation model, when related conditions appear together, the server must not evaluate them arbitrarily and pick a convenient status. Key rules:

1. Evaluate `If-Match` first; when this field is present, `If-Unmodified-Since` is ignored.
2. If `If-Match` is absent, `If-Unmodified-Since` may be evaluated under applicable rules.
3. Evaluate `If-None-Match`; if this field is present, `If-Modified-Since` is ignored.
4. For `GET`/`HEAD`, `If-Modified-Since` is evaluated when appropriate and `If-None-Match` is absent.
5. `If-Range` has its own rules related to `Range` and is evaluated at the appropriate step after the preceding conditions.

Precondition evaluation is also subject to the prerequisite of **what the request's outcome would be if preconditions were omitted**: the server does not necessarily perform every comparison on every request, especially when the request would already fail under other rules. A `412` also does not guarantee that the client was authorized to modify the resource; authentication and authorization must still be enforced.

### 7.2. Why choose `If-Match` instead of `If-None-Match` when updating?

`If-Match` checks that the representation **still matches the version** the client used for editing—exact for preventing lost updates. `If-None-Match` checks the opposite ("does not match"), making it suitable for cache validation or create-if-absent, **not the standard way to guard updates based on a prior read**.

## 8. What validators do not do for the application

Validators are useful, but they are not an all-purpose synchronization and security mechanism.

| What validators can assist with | What validators **do not guarantee by themselves** |
| --- | --- |
| Avoiding re-downloading bytes of an unchanged representation | Do not guarantee zero request/response headers, latency, or network cost |
| Detecting an ETag mismatch before an update | Do not automatically merge conflicting edits between two users |
| Providing a conditional create mechanism | Do not replace storage-layer unique constraints or transactions |
| Supporting cache revalidation | Do not grant access rights or bypass `Authorization` or security checks |
| Supporting byte-range consistency when using `If-Range` | Not a cryptographic checksum or signature verifying integrity |

### 8.1. Conditions must be checked together with the write operation

For example, it is **unsafe** when a server executes detached logic:

```text
1. Read current ETag: "v3".
2. Compare against If-Match: "v3" -> match.
3. Another client writes new data and changes ETag to "v4".
4. Server still writes the old request's data -> lost update.
```

At the storage/application layer, the server must design condition checking and state updating to be sufficiently **atomic/consistent** under its concurrency model—for example, a compare-and-swap operation, a versioned update inside a transaction, or an appropriate locking mechanism. HTTP specifies **conditional semantics**, but does not by itself ensure the data store executes them properly.

### 8.2. `428 Precondition Required` when the server requires the client to send a condition

An API may enforce a policy requiring clients to use conditional requests to prevent overwrites. When a write request omits the required condition, the server can return:

```http
HTTP/1.1 428 Precondition Required
Content-Type: text/plain
Content-Length: 23

Precondition is missing
```

The body `Precondition is missing` is **23 ASCII bytes**, matching `Content-Length: 23`. What to remember is that **`428` = missing precondition per policy**, as opposed to **`412` = a precondition was sent but not satisfied**.

> `428 Precondition Required` is a status defined in RFC 6585. Not every server/API enforces it; it is a policy option that can remind clients to use `If-Match` when updating.

## 9. How validators relate to HTTP/1.1, HTTP/2, and HTTP/3

**Validator semantics do not change across HTTP versions.** Fields like `ETag`, `If-None-Match`, and `If-Match` can be used over HTTP/1.1, HTTP/2, and HTTP/3. What differs is **how messages are framed/encoded**:

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method, target, status | Text-based request/status line | Pseudo-headers such as `:method`, `:status` | Similar pseudo-headers |
| Conditional fields | `If-None-Match: "v3"` line terminated with CRLF | Field in HEADERS block, HPACK-compressed | Field in HEADERS block, QPACK-compressed |
| Body on `200` | Message body per HTTP/1.1 framing | DATA frames on stream | DATA frames on QUIC stream |
| `304` response | No message body | No content; stream ends appropriately | No content; request stream ends appropriately |
| `PUT` request with failed `If-Match` | `412` | `:status: 412` | `:status: 412` |
| Cache validation | HTTP semantics + HTTP caching rules | **Same semantics** | **Same semantics** |

HTTP/1.1 has `Content-Length`, chunked encoding, CRLF, and body length rules; HTTP/2 and HTTP/3 use frames and streams. **Do not infer from a 0-length `304` body that the cached resource is empty.** `304` means the server is not resending representation content because the condition matched.

A CDN/gateway may accept HTTP/3 from the client, use HTTP/2 to an intermediate proxy, and then HTTP/1.1 to the origin. The hops have different wire formats, but must **respect the same validator semantics** when processing or forwarding requests.

## 10. Hands-on observation with curl

The following examples use the illustrative endpoint `http://localhost:8080/books/7`. They only run if you have a test server/API that supports the relevant conditions.

### 10.1. Fetching a validator from a response

```bash
curl --http1.1 -i -v http://localhost:8080/books/7
```

Inspect the `ETag` and/or `Last-Modified` response fields. Record the **exact syntax** of the returned ETag, including `W/` or quotation marks.

### 10.2. Testing revalidation with `If-None-Match`

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "book-7-v3"' \
  http://localhost:8080/books/7
```

If the current representation still matches under weak comparison, the client can receive `304` with no body. If it has changed, it can receive `200` and the new representation. Note that the ETag in the command is an **example**: replace it with the validator the server actually sent.

### 10.3. Testing a conditional update

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "book-7-v3"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"name":"Mine"}' \
  http://localhost:8080/books/7
```

The sample JSON body is **22 ASCII bytes**. If the current ETag differs from `"book-7-v3"`, a server supporting conditional requests will typically return `412`. Do not run this command on important data without a test environment and appropriate authorization.

On Windows PowerShell, quote syntax and program invocation may differ from Bash; use `curl.exe` and adjust quoting accordingly. Do not paste logs containing `Authorization`, cookies, or personal data in public places.

## 11. Checklist when conditions return unexpected results

| Symptom | What to check | Correct interpretation |
| --- | --- | --- |
| Client sends `If-None-Match` but still receives `200` | Does the ETag still match? Which representation did the server/cache select? | The representation may have changed, or the response has other contextual conditions |
| Client receives `304` but sees no JSON | Is there a suitable cached copy? | `304` **has no content**; the valid stored representation must be used |
| Client sends `If-Match: W/"v3"` and receives `412` | Strong vs. weak comparison | A weak ETag does not match under strong comparison |
| Client has both ETag and date, unexpected result | Precondition order | `If-None-Match` takes precedence over `If-Modified-Since` |
| Client `PUT` gets `412` after someone else edited | Client's validator is stale | Re-read, resolve conflict, do not overwrite blindly |
| Client `PUT` gets `428` | Does the server require a precondition? | The request may be missing `If-Match` per policy |
| Resource has HTML and JSON, cache returns wrong variant | `Vary`, `Accept`, `Accept-Encoding`, and corresponding ETag | The validator belongs to the selected representation |
| HTTP/2 has no `If-Match: ...\r\n` line on the wire | HEADERS frame/pseudo-headers | Field semantics are not lost, only the encoding changes |
| Response is truncated mid-stream despite having an ETag | Framing/stream reset/body length | Validators do not replace message completeness checks |

**Separate the two error layers:** `412` is an **unsatisfied precondition** under HTTP; connection errors, timeouts, or missing body bytes are **transport/framing errors**. Do not call every reload failure a "cache miss" or every update conflict a "network drop."

## 12. Self-check exercises

**Question 1.** What are the two main purposes validators serve in HTTP?

**Answer:** (1) **Revalidating a stored copy** to avoid retransmitting an unchanged representation; (2) **checking the version before a write operation** to avoid unintentionally overwriting newer data.

**Question 2.** Can `ETag: W/"v3"` be used with `If-None-Match`? Is it suitable for `If-Match` to prevent lost updates?

**Answer:** With `If-None-Match`, weak comparison can match. With `If-Match`, strong comparison requires a strong tag, so a weak tag should not be used to accurately check a version for an update.

**Question 3.** A client sends `GET` with `If-None-Match: "v3"`, and the server sees the current representation still matches. What is the typical status, and is there a body?

**Answer:** **`304 Not Modified`**, with no response content; the client/cache can reuse the appropriate stored representation.

**Question 4.** A client sends `PUT` with `If-Match: "v3"`, and the server currently has ETag `"v4"`. What typically happens?

**Answer:** The condition is not satisfied; typically the server **does not write** and returns **`412 Precondition Failed`** (except for the standard exception concerning an already-applied operation).

**Question 5.** What is the effect of `If-None-Match: *` on a `PUT`?

**Answer:** Allows the operation only on the condition that **no current representation exists** at the target URI; if one already exists, the condition fails and typically returns `412`.

**Question 6.** A `GET` request sends both `If-None-Match` and `If-Modified-Since`. Which field takes precedence?

**Answer:** **`If-None-Match`**; when this field is present, `If-Modified-Since` is ignored according to HTTP rules.

**Question 7.** Does `304 Not Modified` mean the resource is 0 bytes long or has never existed?

**Answer:** No. `304` only indicates that the revalidation condition held per response semantics; the server does not resend content. The representation may still exist in the cache and contain many bytes.

**Question 8.** Can `Last-Modified` replace a strong ETag to prevent every lost update in all cases?

**Answer:** No. Timestamps have resolution and reliability limitations. A properly managed strong ETag is usually more suitable for `If-Match` conditions during concurrent updates.

**Question 9.** Two clients both send `PUT` with `If-Match: "v3"`. If the server checks the condition and then writes in two non-atomic steps, what error can occur?

**Answer:** Both can see `v3` and then write, leading to a **lost update**. The server must ensure condition checking and data updating are consistent with the system's concurrency mechanism.

**Question 10.** Can you conclude that an ETag is a security hash used to authenticate users?

**Answer:** No. An ETag is a validator for a representation, not authentication/authorization, and is not required to be a cryptographic hash.

## Key takeaways

- **Validators** help answer the question "has this representation changed?", thereby **avoiding retransmitting** an unchanged representation or **avoiding overwriting** someone else's changes.
- **ETags** can be **strong** (e.g., `"v3"`) or **weak** (`W/"v3"`). `If-Match` uses strong comparison; `If-None-Match` uses weak comparison.
- **Conditional GET** with `If-None-Match` or `If-Modified-Since` can return `304 Not Modified` **with no body**, allowing the cache/client to reuse the appropriate stored copy.
- **Conditional writes** with `If-Match` or `If-Unmodified-Since` help prevent lost updates; a failed precondition typically returns **`412 Precondition Failed`**. Use `If-None-Match: *` to create only when the resource does not yet exist.
- **`428 Precondition Required`** (when an API enforces this policy) differs from `412`: one means **a condition is missing**, while the other means **the condition was not satisfied**.
- HTTP/1.1, HTTP/2, and HTTP/3 share the **same validator semantics**, differing only in how fields and content are transmitted; always separate **condition errors** from **transport/framing errors**.

### Authoritative references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): validator fields, entity tags, strong/weak comparison, conditional requests, and precondition evaluation order (§8.8, §13).
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, cache revalidation, `304`, and combining metadata with a stored representation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): header fields, message body, Content-Length, and framing.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): representing HTTP fields via HEADERS frames and streams.

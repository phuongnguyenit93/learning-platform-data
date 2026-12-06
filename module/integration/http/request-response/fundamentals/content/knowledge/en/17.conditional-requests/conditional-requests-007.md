# If-Match and Concurrent Update Control

Imagine two people opening the edit page for the same book. User A changes the title to "Revised" and saves. User B is still looking at the old version, changes the title to "Mine," and clicks save afterward. If the server accepts both writes without checking the version, A's change can be **silently overwritten**. This is a **lost update**—a common concurrency problem in APIs.

HTTP provides a way for the client to state explicitly **"perform this operation only if the current representation is still the version I read"**: the **`If-Match`** request field. The client obtains a **strong ETag** from an earlier response, stores the exact value, and sends that ETag back in a `PUT`, `PATCH`, or other appropriate request. The server checks the condition **before performing the operation**. If the validator no longer matches, the server typically returns **`412 Precondition Failed`** instead of overwriting newer data.

This lesson focuses on using `If-Match` across the HTTP request–response journey: URL identifies the resource, method expresses write intent, headers carry validators, body carries proposed update data, status reflects the outcome, and the server must pair the condition with a **consistent update mechanism at the storage layer**. This understanding applies across HTTP/1.1, HTTP/2, and HTTP/3.

**After learning this, you will be able to:**

1. Explain lost updates and why an ordinary `PUT` request does not prevent them on its own.
2. Read `If-Match` syntax, **strong comparison**, ETag lists, and the `*` wildcard accurately.
3. Trace the `GET -> ETag -> PUT/PATCH + If-Match -> 2xx/412` flow.
4. Distinguish `412` from `409`, `428`, `304`, and other HTTP errors.
5. Design version checking and data updating to be **atomic/consistent**, not merely "read first, then write later."
6. Practice with `curl`, Java HttpClient, and conflict-handling scenarios.

## 1. Lost update: what goes wrong without version checks?

Consider resource `/books/7` currently having the representation:

```json
{"id":7,"name":"Book"}
```

Concurrently:

1. **Client A** calls `GET /books/7` and receives the title `Book`.
2. **Client B** also calls `GET /books/7` and receives the same title `Book`.
3. A updates the title to `Revised`. The server saves successfully.
4. B, unaware of A's change, updates from the version it is viewing to `Mine`.
5. If the server writes B's request directly, A's `Revised` title is lost.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /books/7
    S-->>A: 200, name=Book
    B->>S: GET /books/7
    S-->>B: 200, name=Book
    A->>S: PUT name=Revised (unconditional)
    S-->>A: 204, saved
    B->>S: PUT name=Mine (unconditional)
    S-->>B: 204, saved
    Note over S: A's change may have been overwritten
```

**The issue is not HTTP speed.** Even if every request is syntactically valid, TLS works properly, and every response is `2xx`, business logic is still broken because B wrote over **stale state**.

### 1.1. Why can an idempotent `PUT` still cause a lost update?

Under HTTP semantics, `PUT` is **idempotent**: multiple identical consecutive `PUT` requests have the same intended effect as a single such request, at the method-semantics level. Yet idempotency **does not mean concurrent update control** across **different requests from different clients**.

- A sends `PUT` with content `Revised`.
- B sends `PUT` with content `Mine`.
- The two payloads **differ**; the server cannot automatically know B viewed a version prior to A's edit unless the client supplies version information.

`If-Match` lets the client attach a **version precondition** to the request, while the server is responsible for enforcing that condition properly.

## 2. Strong ETag: version information the client receives from a response

To use `If-Match`, the client typically reads the ETag from an earlier response:

**Request:**

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

**Response:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v3"
Cache-Control: no-cache
Content-Length: 22

{"id":7,"name":"Book"}
```

Reading each component:

| Component | Role |
| --- | --- |
| `GET` | Retrieves the current representation of the target resource |
| `/books/7` with `Host` | Identifies the resource the client is reading |
| `200 OK` | Request succeeded and returns representation content |
| `Content-Type: application/json` | Describes the JSON representation |
| `{"id":7,"name":"Book"}` | Body of **22 ASCII bytes** |
| `ETag: "book-7-v3"` | **Strong entity tag** of the selected representation |
| `Cache-Control: no-cache` | Response may be stored if rules allow, but must be revalidated before reuse within directive scope |

An ETag is a **validator**, not a password, authentication token, or digital signature. The part inside double quotes is **opaque**: clients must not interpret `book-7-v3` as a rule meaning "version = 3" and guess future validators. Clients must **preserve the exact value**, including the quotes.

### 2.1. Strong ETag vs. weak ETag

```http
ETag: "book-7-v3"
```

is syntactically a **strong ETag**, whereas:

```http
ETag: W/"book-7-v3"
```

is a **weak ETag**. These are **two separate examples**, not two fields to merge arbitrarily.

A strong validator must reflect changes in representation data per HTTP's strong validator requirements. A weak validator may treat byte-different yet semantically equivalent representations as the same group. **`If-Match` uses strong comparison**, so you must never strip `W/` to "upgrade" a weak ETag into a strong ETag.

### 2.2. The selected representation is the comparison scope

One URI can have multiple representations due to `Accept`, `Accept-Language`, or `Accept-Encoding`, such as JSON/HTML or gzip/identity copies. A validator belongs to the **selected representation** in the request context.

Therefore, when designing an API:

- Do not use an identical strong tag for two byte-different representation payloads in violation of strong validator requirements.
- If the server transforms representation data, ensure the validator still accurately represents the representation the client receives.
- Do not take an ETag from another URI and assume it validates `/books/7`.
- Caches must also evaluate `Vary` and response selection conditions, not just ETag.

## 3. If-Match syntax and strong comparison rules

`If-Match` is a **request field**. Its value can be a single entity tag, a **list of entity tags**, or the special token `*`.

```http
If-Match: "book-7-v3"
```

```http
If-Match: "book-7-v2", "book-7-v3"
```

```http
If-Match: *
```

The three blocks above are **three independent options**, not an instruction to send all three in one request.

### 3.1. What does the condition mean?

With an ETag list, `If-Match` essentially asks:

> "Does at least one entity tag I sent **strongly match** the entity tag of the current selected representation?"

- If **at least one** tag matches under strong comparison, the condition **holds**.
- If **no** tag matches, the condition **fails**.
- A satisfied condition **does not guarantee** the update will succeed: other checks still apply, such as access permissions, body format, business constraints, and resource state.

### 3.2. Strong comparison table

| Current ETag | An ETag in `If-Match` | Strong comparison | Meaning |
| --- | --- | --- | --- |
| `"v3"` | `"v3"` | **Match** | Processing may continue if other conditions permit |
| `"v3"` | `"v4"` | No match | Precondition fails if evaluated |
| `W/"v3"` | `"v3"` | No match | One side is a weak tag |
| `"v3"` | `W/"v3"` | No match | One side is a weak tag |
| `W/"v3"` | `W/"v3"` | No match | **Two weak ETags do not strongly match**, even with identical opaque values |
| `"V3"` | `"v3"` | No match | Opaque tags are case-sensitive |

**Strong comparison requires both tags to be strong and their opaque parts to be identical.** It is not an "approximate" match, does not strip `W/`, and does not normalize casing.

**Distinction from `If-None-Match`:** that field uses **weak comparison**, suited for `GET` cache revalidation. Do not swap the two fields just because their names sound similar:

| Field | Question to answer | ETag comparison | Typical use case |
| --- | --- | --- | --- |
| `If-Match: "v3"` | Does the selected representation **still match** v3? | **Strong** | Conditional update, preventing lost updates |
| `If-None-Match: "v3"` | Does the selected representation **not match** v3? | **Weak** | Conditional GET/cache revalidation |
| `If-None-Match: *` | Does **no** current representation exist? | Existence check | `PUT` create-if-absent |

## 4. Successful update flow: GET v3 -> PUT If-Match v3

Suppose client A read a response with ETag `"book-7-v3"`. Client A wants to replace the representation per `PUT` semantics:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: "book-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"name":"Revised"}
```

**Part-by-part explanation:**

1. Method `PUT` asks the server to create or replace the target resource's state using the request's representation data per the API's PUT semantics.
2. Request target `/books/7` and `Host` identify the resource to update.
3. `If-Match: "book-7-v3"` is the **precondition** checking the current representation before writing.
4. `Content-Type: application/json` indicates the request content is sent as JSON.
5. Body `{"id":7,"name":"Revised"}` is **25 ASCII bytes**, matching `Content-Length: 25`.

If the current selected representation still strongly matches `"book-7-v3"`, the server can perform the update, satisfy other conditions, and return:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

**`204 No Content`** means the operation succeeded and the response has no content. The blank line ending the header section also ends the response; **do not add `Content-Length` to an HTTP/1.1 `204` response**.

The server may choose a different success status (such as `200` with a representation) depending on the API contract. Do not assume every successful `PUT` must return `204`.

### 4.1. Fetching the new version

After the update, a new `GET` request can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v4"
Content-Length: 25

{"id":7,"name":"Revised"}
```

The new ETag `"book-7-v4"` illustrates the server changing the validator after representation data changed. **The client must not guess the value v4 itself**: it must read the real validator from a server response.

**RFC 9110 note on `PUT`:** A server may send validators like `ETag` or `Last-Modified` in a successful `PUT` response only when standard conditions are satisfied regarding storing the representation data **unmodified** and the validator reflecting the new representation. Hence the `204` example above **does not automatically emit a new ETag**; a `GET` can retrieve the updated copy and its assured corresponding validator.

## 5. Conflict flow: client B holds stale ETag -> 412

Suppose A and B both received ETag `"book-7-v3"` at the same time. After A updates successfully, the server's current ETag has changed to `"book-7-v4"`. B still sends:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: "book-7-v3"
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Mine"}
```

The server compares:

```text
Current selected representation ETag: "book-7-v4"
Client If-Match:                    "book-7-v3"
Strong comparison:                 NO MATCH
```

Typical outcome:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**`412` means the precondition sent in the request failed**. The server does not perform the write whose precondition failed per rules, so A's change is not silently overwritten by B.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /books/7
    S-->>A: 200 + ETag "v3"
    B->>S: GET /books/7
    S-->>B: 200 + ETag "v3"
    A->>S: PUT + If-Match "v3" + Revised
    Note over S: Check v3 and write consistently
    S-->>A: 204 No Content
    Note over S: New representation has ETag "v4"
    B->>S: PUT + If-Match "v3" + Mine
    S-->>B: 412 Precondition Failed
    Note over B: Reload current copy and resolve conflict
```

### 5.1. What should the client do after `412`?

A safe workflow:

1. **Do not automatically strip `If-Match` and resend `PUT`.** Doing so defeats the protection mechanism itself.
2. **Re-read the resource** with an appropriate request to obtain the current representation and new validator.
3. **Compare the version the user edited against the copy the server just returned.** You can display the conflict, ask the user to choose, or apply a merge algorithm permitted by the API.
4. **Only after deciding how to resolve**, send a new conditional request with the corresponding ETag.
5. If another conflict occurs, handle it again instead of silently overwriting.

`412` can return a body explaining the error per the API contract; the example above chose `Content-Length: 0` just to highlight the status. **Do not treat an empty-bodied `412` as a `304` response.**

## 6. If-Match: * and lists of multiple ETags

### 6.1. Asterisk checks whether a current representation exists

```http
If-Match: *
```

The `*` token is **not** a literal entity tag `"*"`. It means the condition holds only if the origin has a **current representation of the target resource** under HTTP semantics.

Example of a request allowing an operation only on an already existing resource:

```http
DELETE /books/7 HTTP/1.1
Host: api.example.test
If-Match: *

```

If a current representation exists, this precondition holds; the server still decides whether deletion is permitted. If **no current representation exists** and the server evaluates the precondition, the condition fails.

**Important limitation:** `If-Match: *` checks only existence, **not "is this still the exact version I just read."** It does not replace a specific strong ETag when the goal is preventing lost updates.

### 6.2. List of multiple tags

```http
If-Match: "book-7-v2", "book-7-v3"
```

If the current selected representation has strong ETag `"book-7-v3"`, **one element in the list strongly matching suffices** for the precondition to hold. If the current one is `"book-7-v4"`, no element matches.

Do not send a list when the application actually knows only **one version used for editing** without a sound reason. For concurrent update control, a single specific ETag usually makes the request's intent clearer.

### 6.3. Comparing `If-Match: *` with `If-None-Match: *`

| Condition | Meaning | Typical use case |
| --- | --- | --- |
| `If-Match: *` | Process only if **a current representation exists** | Delete/edit only while resource still exists |
| `If-None-Match: *` | Process only if **no current representation exists** | `PUT` create new without overwriting |
| `If-Match: "v3"` | Process only if **selected representation strongly matches v3** | Edit the exact version read |

For example, the same URI has a resource that changed from `v3` to `v4`: `If-Match: *` can still hold, whereas `If-Match: "v3"` **does not hold**.

## 7. Write conditions must be checked atomically with the update operation

Simply writing "read ETag -> compare -> write data" is **not enough** to prevent lost updates if those three steps are not synchronized.

### 7.1. Race condition despite If-Match

```text
T0: Server handles A, reads current ETag = "v3".
T1: Server handles B, reads current ETag = "v3".
T2: A checks If-Match "v3" -> match.
T3: B checks If-Match "v3" -> match.
T4: A writes name "Revised", state becomes v4.
T5: B writes name "Mine", state becomes v5.
RESULT: A's change is still overwritten.
```

Here both requests **sent the precondition**, yet the server checked and wrote **inconsistently**, still causing a lost update.

### 7.2. Compare and write in the same consistent operation

One implementation approach is **compare-and-swap** at the storage layer—for example, a `version` column in the database and a conditional SQL update:

```sql
-- Illustrative example; :... are parameters passed by the data access layer
UPDATE books
SET name = :new_name,
    version = version + 1
WHERE id = :book_id
  AND version = :expected_version;
```

If **one row** is affected, the version matched at write time and the update ran atomically via the database's mechanism. If **zero rows** are updated, the server must determine the appropriate cause: version changed, resource does not exist, or another state. When an evaluated `If-Match` precondition fails, the response is typically `412`.

**Do not assume the ETag must equal the raw database version number string.** The API layer may map a strong ETag to an internal version, yet must ensure that mapping accurately reflects the **selected representation** and any meaningful changes per validator strength.

### 7.3. Server-side processing pattern

```text
1. Authenticate request and check appropriate access permissions.
2. Identify target resource and selected representation.
3. Validate If-Match syntax/values per HTTP semantics.
4. Perform strong ETag comparison and state update atomically/consistently
   with respect to competing write operations.
5. If precondition fails: do not write, return 412
   (except for the specific RFC 9110 exception when the effect was already applied).
6. If condition holds and write succeeds: return appropriate 2xx.
7. Manage the new representation's validator for subsequent reads.
```

Whether you use **resource locks, transactions, optimistic locking, version columns, or CAS** is an implementation choice. HTTP defines precondition semantics, **not database transactions by itself**. If an operation spans multiple tables or resources, the server must also protect related consistency invariants.

### 7.4. Not every conflict is a lost update

For example, the version still matches, yet inventory quantity cannot fulfill an order. This can be a **business conflict** reflected by the API as `409 Conflict` or another suitable status, **not necessarily** a failed `If-Match` precondition. HTTP conditions are one layer of protection, not a replacement for business validation and transactions.

## 8. Distinguishing 412, 428, 409, 304, and common statuses

| Status | Primary semantics | When does it relate to If-Match? |
| --- | --- | --- |
| **`200 OK`** | Success; response may carry resulting representation | Update succeeded and API returns content |
| **`204 No Content`** | Success; no response content | Update succeeded without returning a body |
| **`201 Created`** | Success; one or more resources created | May occur when conditions hold and method creates resource |
| **`412 Precondition Failed`** | A request precondition failed | **Typical outcome when If-Match fails** |
| **`428 Precondition Required`** | Server requires request to include a precondition | Request omitted condition mandated by API policy |
| **`409 Conflict`** | Conflict with current resource state | May be a business conflict even when If-Match holds |
| **`304 Not Modified`** | Revalidation on `GET`/`HEAD`, returns no content | **Not** the status for a failed If-Match |
| **`401/403`** | Authentication/authorization issue | If-Match **does not grant permissions** |
| **`404 Not Found`** | Not found or refusing to disclose current representation | Preconditions do not automatically outrank this error |

### 8.1. What if the server requires If-Match and the client forgets to send it?

An API with a policy **"every PUT/PATCH must carry a precondition"** can return:

```http
HTTP/1.1 428 Precondition Required
Content-Length: 0

```

This is a status from RFC 6585. **`428` differs from `412`**:

- `428`: server requires a **precondition to be present**, and the request did not satisfy that policy.
- `412`: request had an evaluated condition, and the **condition failed**.

Requiring the field or using status `428` is an **API design decision**, not a rule forcing all HTTP servers to require `If-Match`.

### 8.2. Preconditions do not bypass authentication/authorization

A `PUT` request with `If-Match: "v3"` **must not bypass** `401 Unauthorized`, `403 Forbidden`, media-type checks, or business constraints. RFC 9110 specifies evaluating conditional requests after considering how the request would be processed **if preconditions were omitted**.

Therefore, do not conclude "every request with a stale ETag always returns 412" when it can validly be rejected by other checks first.

## 9. Precedence order of preconditions

If a client sends multiple conditional fields, the server must follow the evaluation order in RFC 9110 rather than checking arbitrarily.

| Situation | Key rule |
| --- | --- |
| `If-Match` present | Evaluated via **strong comparison** at high precedence |
| Both `If-Match` and `If-Unmodified-Since` present | **Ignore `If-Unmodified-Since`** |
| No `If-Match`, `If-Unmodified-Since` present | Date condition may be evaluated when applicable |
| `If-None-Match` present | Evaluated via **weak comparison**, and ignores `If-Modified-Since` if also present |
| `If-Range` with `Range` | Separate rule for serving byte ranges, after related conditions |

Example:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: "book-7-v3"
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Mine"}
```

For this request, because `If-Match` is present, the server **ignores `If-Unmodified-Since`**, rather than checking the date to find an excuse to accept a request that failed ETag comparison.

**Why prioritize strong ETags?** HTTP-dates like `Last-Modified` have **one-second** resolution. If two edits happen within the same second, time comparison can miss changes. A properly managed strong ETag is usually better suited for concurrent update control.

## 10. Retries, timeouts, and the "already applied" exception

Consider a client sending `PUT` with `If-Match: "v3"`; the server successfully writes v4, yet the **connection drops before the client reads the response**. The client does not know whether the request completed and resends the same request.

On the retry:

- Current ETag may already be `"v4"`, so `If-Match: "v3"` **no longer matches**.
- By default, the server will **not write again** and returns `412` when the precondition fails.
- RFC 9110 permits a **narrow exception**: the origin may return a **2xx success status** if it verifies that the **state change has already been applied** and the final state of the resource matches what the request asked for.
- Under that exception, the server **must not send validator fields in the 2xx**, unless it can verify the request is a duplicate of the immediately preceding change performed by the same user agent per standard rules.

**Do not infer from a `412` after a timeout that the first write failed.** It could be the result of the first write having succeeded, or of another client updating the resource. The client should check the current state, use application-level transaction/operation IDs when appropriate, and avoid blind retries.

### 10.1. PUT, PATCH, and idempotency do not mean "exactly once"

- `PUT` has idempotent semantics, yet retries carrying a **precondition** can still return different statuses once state changes.
- `PATCH` is not idempotent by default; using `If-Match` helps prevent applying a patch onto a stale version, yet **does not guarantee exactly-once**.
- APIs handling money, inventory, or irreversible events may also need dedicated **idempotency keys**, transactions, and reconciliation mechanisms.

**Conclusion:** `If-Match` guards the resource's version precondition; it does not replace the entirety of retry handling, connection-loss recovery, and distributed business workflows.

## 11. Caching, content negotiation, and validators after an update

### 11.1. If-Match is not conditional GET for saving body bytes

A conditional `GET` typically uses:

```http
If-None-Match: "book-7-v3"
```

When the selected representation has not changed, the server can return `304 Not Modified` and the cache reuses its stored copy. Meanwhile:

```http
If-Match: "book-7-v3"
```

means **requiring the current selected representation to match strongly**; when it does not match, the typical result is `412`, **not `304`**.

| Need | Preferred field | Common outcome |
| --- | --- | --- |
| Avoid resending unchanged representation | `GET` + `If-None-Match` | `304` or `200` with new content |
| Prevent lost updates on write | `PUT/PATCH` + `If-Match` | `2xx` or `412` |
| Create only when URI has no representation | `PUT` + `If-None-Match: *` | `201` or `412` |

### 11.2. gzip/identity variants and strong validators

Suppose the same URI returns identity JSON or a gzip version depending on `Accept-Encoding`. The two selected representations have **byte-different representation data**. The server must manage strong ETags consistently with representation identity requirements, rather than arbitrarily reusing one identical strong tag.

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "book-7-json-identity-v3"
Content-Length: 22

{"id":7,"name":"Book"}
```

A gzip response will have `Content-Encoding: gzip` and different encoded body bytes; when issuing strong validators, the server must manage corresponding tags. If a client takes an ETag from one variant into a request selecting another variant, comparison results may be unexpected.

**In APIs**, design clear validator rules for resources with multiple representations while ensuring storage and delivery keep `Content-Type`/`Content-Encoding`/`Vary` consistent.

### 11.3. Caches must handle changes after write requests

When an unsafe method such as `PUT` or `PATCH` succeeds, relevant caches must follow RFC 9111 rules for **invalidating stored responses**. A new ETag **does not automatically** refresh every cached copy across every proxy/CDN immediately unless the system applies proper invalidation mechanisms.

Do not conflate **conditional write** with **cache validation**:

- Conditional write uses a version to decide whether state may be modified.
- Cache validation uses a validator to decide whether a stored representation can be reused without retransferring content.

The two mechanisms complement each other yet protect against different problems.

## 12. Reading If-Match messages across HTTP/1.1, HTTP/2, and HTTP/3

### 12.1. HTTP/1.1: request line, fields, CRLF, and body

An HTTP/1.1 request on the wire has the logical form:

```text
PUT /books/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Match: "book-7-v3"\r\n
Content-Type: application/json\r\n
Content-Length: 22\r\n
\r\n
{"id":7,"name":"Mine"}
```

Each `\r\n` represents **two bytes, CR and LF**. The blank line after `Content-Length` ends the header section; then the recipient reads exactly **22 bytes** of body in the example.

**Do not conflate framing:** `If-Match` does not determine body length, nor does it replace `Content-Length` or chunked rules. Missing bytes or broken message boundaries are protocol/transport errors, not a `412` precondition error.

### 12.2. HTTP/2 and HTTP/3: same semantics, different wire format

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method and target | Request line and `Host` | `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| If-Match | Field line terminated with CRLF | `if-match` field in HEADERS block (HPACK) | `if-match` field in HEADERS block (QPACK) |
| Request content | Message body per HTTP/1.1 framing | DATA frames on HTTP/2 stream | DATA frames on QUIC request stream |
| Response status `412` | `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| Response status `204` | `HTTP/1.1 204 No Content` | `:status: 204` | `:status: 204` |
| Strong comparison | Per RFC 9110 | **Unchanged** | **Unchanged** |

Logical representation over HTTP/2/3 (**not raw wire bytes**):

```text
REQUEST HEADERS:
  :method: PUT
  :scheme: https
  :authority: api.example.test
  :path: /books/7
  if-match: "book-7-v3"
  content-type: application/json
  content-length: 22
REQUEST DATA:
  {"id":7,"name":"Mine"}

RESPONSE HEADERS:
  :status: 412
  content-length: 0
```

HTTP/2 uses frames/streams over TCP; HTTP/3 uses QUIC streams. Multiple concurrent requests may travel over multiple streams, yet **multiplexing does not automatically protect a record from lost updates**. The server must still enforce preconditions and consistent writes.

## 13. Practice with curl in a test environment

The following commands use the hypothetical endpoint `http://localhost:8080/books/7`. They only work if you have a matching test server/API; **do not run PUT on production data without verifying permissions and impact**.

### 13.1. Reading the initial ETag

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/books/7
```

Look for the `ETag` response field. If the server provides `W/"..."`, that is a weak ETag and **cannot be used as a strong ETag in `If-Match`**.

### 13.2. Sending PUT with a validator

```bash
curl --http1.1 -i -v -X PUT \
  -H 'If-Match: "book-7-v3"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"name":"Revised"}' \
  http://localhost:8080/books/7
```

`"book-7-v3"` is only an example: replace it with the **actual ETag** returned by the server for the representation the client read. The sample body is **25 ASCII bytes** long. If the validator still matches, the server can return `2xx`. If it does not match, `412` is typically returned.

### 13.3. Simulating two competing clients

1. Use two clients (or two terminals) to **read the same version** and note the same ETag.
2. Client A sends `PUT` with that ETag; verify a success status.
3. Client B sends `PUT` **with the old ETag** and different content.
4. Verify B receives `412` if the server implements the mechanism properly.
5. Call `GET` again, confirming A's content was not overwritten by B.

**On Windows PowerShell:** Use `curl.exe` and adjust JSON/header quoting for the shell. Never publish logs containing `Authorization`, cookies, tokens, or private data.

## 14. Java 11+: GET for ETag, PUT with If-Match, and handling 412

The following Java snippet demonstrates **client-side optimistic concurrency**: fetching the ETag via `GET`, sending `PUT` with the validator, and distinguishing success from conflict. The program does not start a server, does not assume a live endpoint exists, and does not auto-retry on `412`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class IfMatchUpdateExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/books/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest get = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<String> initial = client.send(
                get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (initial.statusCode() != 200) {
            System.out.println("Cannot read: HTTP " + initial.statusCode());
            return;
        }

        String etag = initial.headers().firstValue("ETag").orElse(null);
        if (etag == null || etag.startsWith("W/")) {
            System.out.println("Need a strong ETag for If-Match.");
            return;
        }

        String json = "{\"id\":7,\"name\":\"Revised\"}";
        HttpRequest put = HttpRequest.newBuilder(uri)
                .header("If-Match", etag) // Preserve quotes and opaque tag
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> result = client.send(
                put, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        switch (result.statusCode()) {
            case 200:
            case 204:
                System.out.println("Update succeeded.");
                break;
            case 412:
                System.out.println("Stale version: reload and resolve conflict.");
                // DO NOT strip If-Match and resend old data.
                break;
            case 428:
                System.out.println("Server requires an acceptable precondition.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Limitations of the example:** There is no merge mechanism or full cache management. The code only ensures the **client sends a syntactically valid precondition**; actually preventing lost updates depends on the **server evaluating the strong ETag and writing atomically**. If the endpoint returns `200` with an error body under a non-standard contract or returns another success status, the client must also obey the actual API contract.

## 15. Design and troubleshooting checklist

| Symptom | What to check | Correct interpretation |
| --- | --- | --- |
| `PUT` returns `412` | Did current ETag change? Did request use right tag/URI/variant? | Precondition failed; do not overwrite blindly |
| `If-Match: W/"v3"` never matches | Weak vs. strong comparison | Weak ETag does not strongly match |
| Both clients succeed and data is lost | Does server use CAS/transaction binding check with write? | Checking first then writing later still races |
| `If-Match: *` allows overwriting v4 when client read v3 | Asterisk checks only existence | Do not use `*` to prevent lost updates |
| `PUT` missing If-Match returns `428` | Does API enforce precondition policy? | `428` differs from `412` |
| `PUT` with valid If-Match still returns `409` | Business constraint or other state? | Not every conflict is an ETag mismatch |
| After timeout, retrying PUT with old ETag returns `412` | Did the first write already succeed? | Re-read state; do not assume failure |
| `GET` with `If-None-Match` returns `304` | That is cache revalidation | Do not confuse with `If-Match` on writes |
| API returns weak ETag yet demands If-Match | Validator design/selected representation scope | Requires an appropriate strong validator |
| Body missing bytes without `412` | Framing/Content-Length or stream reset | Transport errors differ from preconditions |
| Result changes through proxy or CDN | Proxy converting HTTP version, cache/validator selection | Semantics must hold, yet hops differ |
| ETag from gzip fails to match identity | `Vary`, `Content-Encoding`, strong validators | Do not assume two byte-different variants are identical |

**Trace-reading sequence:** (1) URI and method; (2) ETag issued by server; (3) whether `If-Match` is syntactically valid, strong or weak, or `*`; (4) current selected representation; (5) strong comparison result; (6) whether server writes atomically; (7) status; (8) body/framing; (9) client recovery step.

## 16. Self-check exercises with answers

**Question 1.** What is a lost update?

**Answer:** A client writes based on stale data and **overwrites newer changes** recently saved by another client, causing the earlier update to be lost without being handled as a conflict.

**Question 2.** Is `If-Match` in the request or response? Where does the initial validator usually come from?

**Answer:** `If-Match` is a **request field**. Clients typically obtain the validator from the **`ETag` response field** of an earlier read.

**Question 3.** The server has strong ETag `"v4"`, and a client sends `PUT` with `If-Match: "v3"`. What is the typical result?

**Answer:** Strong comparison **fails to match**; the server typically **does not write** and returns **`412 Precondition Failed`**, when the request is eligible for precondition evaluation.

**Question 4.** Do the two tags `W/"v3"` and `"v3"` match in `If-Match`?

**Answer:** No. `If-Match` uses **strong comparison**, requiring **both tags to be strong** and their opaque tags to be identical.

**Question 5.** Does `If-Match: "v2", "v3"` with current ETag `"v3"` require both elements to match?

**Answer:** No. **A single strongly matching entity tag** in the list suffices for the precondition to hold.

**Question 6.** Does `If-Match: *` prevent a client from overwriting when the server changed from v3 to v4?

**Answer:** Not necessarily. The `*` token requires only **a current representation to exist**, not binding a specific version. To prevent lost updates, use the **strong ETag you read**.

**Question 7.** Why can two separate steps—"check current ETag" and "write data"—still cause lost updates?

**Answer:** Another request can write **between the two steps**, causing the checked condition to no longer hold at write time. Consistent transactions/CAS/optimistic locking are needed.

**Question 8.** Does a successful `PUT` returning `204 No Content` contain a 0-byte JSON body constructed from `null`?

**Answer:** No. `204` **has no response content**; do not invent JSON `null` or `{}` from the absence of a body.

**Question 9.** Distinguish `412` and `428`.

**Answer:** `412` means a **precondition failed**; `428` means the server **requires the client to send a precondition** by policy, and the request has not complied.

**Question 10.** If a `PUT` fails due to an inventory constraint even though the ETag still matches, must it return `412`?

**Answer:** No. That can be a business conflict, such as `409 Conflict` per the API contract. `If-Match` does not replace business validation.

**Question 11.** If a request has both `If-Match` and `If-Unmodified-Since`, which field does the server prioritize?

**Answer:** **`If-Match`**; when that field is present, `If-Unmodified-Since` is ignored per precondition precedence order.

**Question 12.** After a `PUT` timeout, a client retries with the same `If-Match` and receives `412`. Can you be sure the first `PUT` failed?

**Answer:** No. The first request may have written successfully and changed the ETag. Check current state or use an appropriate reconciliation/idempotency mechanism.

**Question 13.** Why does `PUT` being idempotent still not prevent lost updates by itself?

**Answer:** Idempotency concerns **repeating the same single request**, not guaranteeing two different requests from two clients do not conflict. Version conditions and consistent server-side handling are required.

**Question 14.** How do `If-None-Match` and `If-Match` differ?

**Answer:** `If-None-Match` requires **no match** (using weak comparison) and commonly aids cache validation; `If-Match` requires a **strong match** and commonly guards updates based on a read version.

**Question 15.** Does switching from HTTP/1.1 to HTTP/3 resolve update conflicts between two clients?

**Answer:** No. HTTP/3 changes transmission to frames and QUIC streams; it **does not alter `If-Match` semantics** and does not provide data transactions by itself.

## Key takeaways

- **`If-Match` is a request precondition** enabling the client to ask the server to execute an operation only when the **current selected representation matches** the sent validator.
- `If-Match` uses **strong ETag comparison**. A weak tag `W/"..."` **does not match** under this comparison; do not strip `W/` or invent a new ETag yourself.
- For concurrent updates, use the flow **`GET -> strong ETag -> PUT/PATCH + If-Match -> 2xx or 412`**, then reload and resolve conflicts upon receiving `412`.
- **`If-Match: *` checks only the existence of a current representation**, not protecting a specific version. The asterisk of `If-None-Match` expresses the opposite condition.
- **`412` is a failed precondition**, **`428` is a missing condition per policy**, while `409` may be a business conflict. `304` belongs to conditional GET/cache, not the typical result of a failed If-Match.
- **The server must bind validator comparison with the write operation atomically/consistently.** Reading, checking, and writing as detached steps still leaves room for lost updates.
- Be careful with retries after timeouts: `412` on retry **does not prove** the previous write never succeeded.
- HTTP/1.1, HTTP/2, and HTTP/3 **preserve the same If-Match semantics**; only message representation, framing, and connections differ.

### Authoritative references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8 on validators, §13.1.1 on `If-Match`, §13.2 on precondition order, §9.3.4 on `PUT` and validators, §15.5.13 on `412`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache validation, invalidation after unsafe methods, and `Vary`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): field lines, CRLF, Content-Length, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames, streams, and representation of HTTP fields.

# 412 Precondition Failed and 428 Precondition Required

Suppose two people edit the same document via an HTTP API. If one client writes based on a stale version and the server accepts it anyway, the other user's newer changes can be **silently overwritten (lost update)**. HTTP provides **conditional requests**, allowing clients to send information about the representation they read while the server verifies the condition before performing the operation.

Two status codes commonly appear in this workflow:

- **`428 Precondition Required`:** the origin server requires requests to **include an appropriate precondition** per policy—for example, requiring `PUT` to use `If-Match`. The client has not met that requirement.
- **`412 Precondition Failed`:** one or more preconditions were sent in the request and **evaluated as not satisfied**. For example, the client sent `If-Match: "guide-v8"` while the current selected representation has ETag `"guide-v9"`.

These two codes are **not interchangeable**. `428` guides the client on **how to send a safer request**; `412` reports that the **current conditional request does not meet the conditions to execute**. Neither is a connection error, nor a generic name for every business conflict.

This lesson belongs to the **Conditional Requests** chapter, within HTTP request–response communication: URLs, methods, status codes, fields, bodies, caching, redirects, content negotiation, framing, and connections. Examples use HTTP/1.1; conditional semantics still apply over HTTP/2 and HTTP/3.

## 1. Quick comparison: where do 412 and 428 differ?

| Criterion | `412 Precondition Failed` | `428 Precondition Required` |
| --- | --- | --- |
| Defining standard | **RFC 9110**, HTTP Semantics | **RFC 6585**, Additional HTTP Status Codes |
| Core issue | An evaluated precondition **failed** | Origin server **requires a conditional request** per policy |
| Example | `If-Match: "v8"` when current ETag is `"v9"` | `PUT` without `If-Match` in an API mandating version control |
| What client should do | Fetch/inspect current state, resolve conflict, obtain matching validator | Read API requirements, fetch validator, resend a **request with proper precondition** |
| Which methods can see it? | Any method with applicable unsatisfied precondition; common on writes | When origin policy requires conditional requests; common on `PUT`/`PATCH` |
| Automatically tells who edited the resource? | **No** | **No** |
| May caches store the response? | No separate absolute ban like `428`; still subject to general caching rules | **MUST NOT be stored by a cache** per RFC 6585 |
| Is it an HTTP transport error? | **No** | **No** |

**Mnemonic rule:** *428 = requirement to include a condition was not met; 412 = condition was evaluated and failed.* When an API mandates a **specific** precondition type, such as strong `If-Match`, the server needs a clear contract; do not assume just any `If-*` header satisfies the policy.

## 2. What is a precondition, and what object does the server check it against?

A precondition is a **condition placed on request processing** under HTTP semantics. For example:

```http
If-Match: "guide-7-v3"
```

means the client wants the method executed only when the current **selected representation** of the target resource matches an entity tag under **strong comparison**.

Here we must distinguish:

| Term | Meaning |
| --- | --- |
| **Target resource** | Resource identified by the target URI |
| **Selected representation** | Representation chosen by the server for the request, potentially depending on content negotiation |
| **Representation data** | Representation bytes; JSON/HTML, possibly with content coding applied |
| **Validator** | Information used to validate a representation, such as `ETag` or `Last-Modified` |
| **Precondition** | Condition sent in a request, such as `If-Match` or `If-Unmodified-Since` |
| **Lost update** | Writing based on stale state and unintentionally erasing another request's newer change |

Not every `If-*` field serves the same purpose. Conditions must be evaluated with the **right semantics, against the right selected representation, and in the specified order**. Preconditions **do not grant access rights** and do not replace business checks.

### 2.1. Related conditional fields

| Request field | Check performed | Typical use | When condition fails |
| --- | --- | --- | --- |
| `If-Match` | **Strong comparison** against current entity tag, or existence check via `*` | Version control on `PUT`/`PATCH`/`DELETE` | Typically **`412`** |
| `If-Unmodified-Since` | Representation unmodified **after** HTTP-date | Time-based conditional writes | Typically **`412`** |
| `If-None-Match` | **Weak comparison** or non-existence via `*` | Cache revalidation; create-if-absent | **`304`** for `GET`/`HEAD`; **`412`** for other methods |
| `If-Modified-Since` | Whether representation changed **after** HTTP-date | Conditional `GET`/`HEAD` | **`304`** when unmodified after timestamp |
| `If-Range` | Is the representation still eligible to serve a byte range? | Resuming partial data downloads | **Ignore Range**, typically return full representation; does not yield `412` by itself |

`If-Modified-Since` applies only in an appropriate `GET`/`HEAD` context; do not use it as a `PUT` condition to prevent lost updates. `If-Range` has separate rules and **does not lead to `412` solely because the validator mismatched**.

## 3. Main scenario: API requires preconditions to prevent lost updates

Suppose a resource at `https://api.example.test/guides/7` has representation:

```json
{"id":7,"title":"HTTP"}
```

Two clients A and B open the edit screen simultaneously. If B sends `PUT` after A has saved, B's request could overwrite A. Origin decides to enforce a policy:

> Every request modifying a document must carry **`If-Match` with the strong ETag** of the read representation.

This is a **hypothetical API policy**, not a mandatory rule for all HTTP servers.

```mermaid
flowchart TD
    A["Client wants to update document"] --> B{"Has suitable precondition per policy?"}
    B -->|"No"| C["428 Precondition Required"]
    B -->|"Yes"| D{"Does selected representation still match condition?"}
    D -->|"No"| E["412 Precondition Failed"]
    D -->|"Yes"| F["Check permissions, data, and business rules"]
    F --> G{"Write allowed?"}
    G -->|"No"| H["Appropriate error status, e.g., 403/409/415"]
    G -->|"Yes"| I["Write consistently/atomically; return 2xx"]
```

The diagram illustrates **one API's** business workflow. When implementing the protocol, origin must consider **what the request's outcome would be without preconditions** and the **condition evaluation order** per RFC 9110. Not every permission error must wait until after preconditions as the graphical layout might suggest; access rights can be checked early.

## 4. 428 Precondition Required: server rejects requests missing verification

### 4.1. Example: PUT without sending If-Match

Client B sends a request with new JSON yet **without carrying a validator**:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

The body is **25 ASCII bytes**, matching `Content-Length: 25`. However, origin enforces a policy mandating `If-Match`. It can reject it:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/json
Cache-Control: no-store
Content-Length: 65

{"error":"precondition_required","hint":"GET then send If-Match"}
```

The explanatory body here is **65 ASCII bytes**, illustrating a response with valid content. Field names `error`/`hint` belong to an **illustrative API contract**, not a mandatory JSON format in RFC 6585.

**Meaning of the response:**

1. The request failed to satisfy the origin's **condition-requirement policy**.
2. The client should retrieve the resource's validator, for instance via `GET`, before constructing a new write request.
3. `428` **does not prove there is a version conflict**. The client may simply not have sent any validator yet.
4. Origin **does not** have to grant write permission merely because the client adds `If-Match` next time.

RFC 6585 states that a `428` response **SHOULD explain how to resubmit the request successfully**. Therefore a clear body or API guidance is usually helpful. `Cache-Control: no-store` in the example is supplemental metadata; **even without this header, caches still MUST NOT store responses with status `428`** per RFC 6585.

### 4.2. 428 does not require specifically If-Match in every system

Depending on origin, "conditional request" can use whichever precondition type fits the domain. Still:

- An API preventing lost updates **typically requires `If-Match` with a strong validator** since `If-Unmodified-Since` has one-second resolution.
- An API allowing only create-if-absent may require **`If-None-Match: *`**.
- An API using a date-based scheme might accept **`If-Unmodified-Since`**, if its limits are acceptable.

Clients **must follow the API contract**. Sending any random conditional header does not mean the request satisfied the policy. When a condition is present yet invalid or unsuitable, handling depends on field semantics and API design; there is no rule saying "if any `If-*` is present, `428` cannot be returned."

### 4.3. 428 and caching: mandatory prohibition on storage

Per **RFC 6585 §3**, *responses with 428 status code MUST NOT be stored by a cache*. Do not reuse a previously received `428` response to block future requests **without sending them to origin** merely because the URL matches.

Note the difference:

- **`428`**: carries an explicit prohibition against cache storage.
- **`412`**: follows general HTTP caching rules; it has no identical dedicated storage ban like `428`. Still, `412` is not naturally reused by caches like a valid `200` either.

Do not confuse a `428` response with an HTTP redirect: origin is not asking the client to automatically switch to another URI via `Location`; what usually needs changing is **how the precondition is sent**.

## 5. GET for ETag, then send an appropriately conditioned request

After receiving guidance from `428`, client B fetches the current representation and validator.

**Request:**

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

**Response:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
ETag: "guide-7-v3"
Cache-Control: no-cache
Content-Length: 23

{"id":7,"title":"HTTP"}
```

In the example:

| Field | Meaning |
| --- | --- |
| `ETag: "guide-7-v3"` | Syntactically strong ETag, provided by origin |
| `Content-Length: 23` | JSON body of exactly **23 ASCII bytes** |
| `Cache-Control: no-cache` | Does not forbid storage outright; on reuse, caches must revalidate per rules |
| `GET` and URI | Identify the **resource and selected representation** the client just read |

Clients must not deduce the next ETag from the characters `v3`, strip double quotes, or convert a weak tag `W/"v3"` into a strong tag `"v3"`.

### 5.1. Client sends PUT with If-Match

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

When the selected representation still has strong ETag `"guide-7-v3"`, the condition matches; if permissions and data are valid, the server can write and return:

```http
HTTP/1.1 204 No Content

```

`204 No Content` **has no response content**; in HTTP/1.1, `204` **must not** contain `Content-Length`. The server may choose another success status per the API contract, such as `200` with a resulting representation.

### 5.2. After writing, the selected representation gets a new validator

A new `GET` can receive:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "guide-7-v4"
Content-Length: 25

{"id":7,"title":"From A"}
```

Origin is responsible for changing the strong validator when representation data changes per HTTP criteria. The client **does not update the ETag string** from v3 to v4 itself; it must read the real value from origin.

## 6. 412 Precondition Failed: condition was sent yet is no longer true

Suppose A and B both fetched ETag `"guide-7-v3"`. A writes first, transitioning the representation to `"guide-7-v4"`. B still relies on the old version and sends:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Origin evaluates:

```text
Current selected representation ETag: "guide-7-v4"
If-Match from client B:              "guide-7-v3"
Strong comparison:                   NO MATCH
Precondition result:                 FAILED
```

Typical outcome:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json
Content-Length: 62

{"error":"stale_version","hint":"Reload and resolve conflict"}
```

The sample body in this response is **62 ASCII bytes** long; an API can also return an empty body or another explanatory format. **The status code is the protocol signal**, not the field name `stale_version`.

**`412` means** one or more evaluated request conditions **failed**. The server typically **does not perform the write** violating the condition, with a narrow RFC 9110 exception when it can verify the requested outcome was already applied previously.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Origin
    A->>S: GET /guides/7
    S-->>A: 200 + ETag v3
    B->>S: GET /guides/7
    S-->>B: 200 + ETag v3
    A->>S: PUT + If-Match v3 + From A
    Note over S: Check v3 and write consistently
    S-->>A: 204 No Content
    Note over S: Current ETag changes to v4
    B->>S: PUT + If-Match v3 + From B
    S-->>B: 412 Precondition Failed
    Note over B: Re-read, resolve conflict
```

### 6.1. Client workflow for handling 412

1. **Preserve the user's current edits**; do not wipe out what they typed.
2. **Do not drop `If-Match` to resend the request right away.** Doing so can cause a lost update.
3. Send an appropriate `GET` to fetch the current representation and new validator, with suitable cache conditions.
4. Compare the version the user read, the intended edit, and the current copy.
5. Resolve the conflict per business rules: user choice, controlled merge, or cancel update.
6. If deciding to write, construct a **new request** with the current representation's precondition; another conflict is still possible.

Do not equate `412` with "the user lacks permission" or "the server returned an empty JSON body." It is an **HTTP precondition** state, to be handled separately from auth errors and body errors.

## 7. Strong ETag and weak ETag: why does If-Match use strong comparison?

An ETag with strong syntax:

```http
ETag: "guide-7-v3"
```

and an ETag with weak syntax:

```http
ETag: W/"guide-7-v3"
```

These are **two separate illustrative values**, not two ETags from the same response. `If-Match` uses **strong comparison**:

| Current ETag | Tag in `If-Match` | Strong comparison |
| --- | --- | --- |
| `"v3"` | `"v3"` | **Match** |
| `"v3"` | `"v4"` | No match |
| `W/"v3"` | `"v3"` | No match |
| `"v3"` | `W/"v3"` | No match |
| `W/"v3"` | `W/"v3"` | No match |
| `"V3"` | `"v3"` | No match |

**Both tags must be strong and their opaque parts must be identical**, case-sensitively. Weak ETags suit certain cache revalidation needs, yet **do not strongly match**. Never edit `W/"v3"` into `"v3"`.

### 7.1. If-Match with multiple tags or asterisk

```http
If-Match: "guide-7-v2", "guide-7-v3"
```

The condition holds if **at least one** tag in the list strongly matches the current selected representation.

```http
If-Match: *
```

The asterisk is an **existence condition**: requiring a **current representation** of the target resource. It **does not** prove the selected representation is still the exact copy the client just read, so it **does not replace a specific strong tag** when preventing lost updates.

### 7.2. Selected representation and content negotiation

A single URI can return JSON or HTML, Vietnamese or English, identity or gzip depending on `Accept`, `Accept-Language`, and `Accept-Encoding`. The representation data of two copies can differ in bytes.

**Strong ETags must be managed for the exact selected representation.** A strong tag of a gzipped copy does not automatically prove identity bytes are identical. For caches, `Vary` helps choose the right stored response before reuse.

APIs with multiple variants sharing a single business state to protect must design a **consistent validator scope and update flow**. Do not treat an ETag string as a globally unique Internet key or an authentication token.

## 8. Which other conditions can produce 412?

`If-Match` is the common case on updates, yet **`412` is not exclusive to it**.

### 8.1. If-Unmodified-Since: representation changed after timestamp

Suppose the client previously received:

```http
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
```

Then sent a write request:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

If current Last-Modified is `10:04:00 GMT`, the representation was modified **after** `10:00:00`; the condition fails and the server typically returns `412`.

**Limitation:** HTTP-date has **one-second** resolution. Two edits in the same second may be indistinguishable, especially when metadata is inconsistent or node clocks drift. For high-frequency updates, strong `If-Match` is usually more suitable.

### 8.2. If-None-Match: * to create only when absent

A client wants to create a configuration at a fixed URI **without overwriting** an existing copy:

```http
PUT /configs/team-a HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json
Content-Length: 16

{"name":"Alice"}
```

The sample body is **16 ASCII bytes**. Outcome:

| Resource state | `If-None-Match: *` | Typical outcome |
| --- | --- | --- |
| No current representation exists | **Satisfied** | May create and return `201 Created` |
| Current representation already exists | **Not satisfied** | **`412 Precondition Failed`**, avoids overwrite |

This is **conditional create**, serving a different goal from `If-Match` checking the **exact read version**.

### 8.3. If-None-Match on GET differs from PUT

`If-None-Match` uses **weak comparison**. When the condition **fails** because the selected representation has a matching ETag:

- For `GET`/`HEAD`: origin typically returns **`304 Not Modified`**, letting the cache reuse its stored representation.
- For other methods: origin typically returns **`412 Precondition Failed`** to avoid performing the operation against the condition.

Therefore **you must not** code logic like "every unsatisfied If-None-Match returns 412." The method and conditional request semantics govern the status.

## 9. Precondition evaluation order and non-applicable cases

Per RFC 9110 §13.2, origin must not evaluate conditions arbitrarily in a convenient order. The table below lists key rules:

| General order | Field | What to remember |
| --- | --- | --- |
| 1 | `If-Match` | Evaluated via **strong comparison**; failure typically yields `412` |
| 2 | `If-Unmodified-Since` | **Ignored** if `If-Match` is present |
| 3 | `If-None-Match` | Uses weak comparison; failure → `304` for `GET`/`HEAD`, `412` for other methods |
| 4 | `If-Modified-Since` | Used for `GET`/`HEAD` when applicable; **ignored** if `If-None-Match` is present |
| 5 | `If-Range` with `Range` | Separate byte-range rule; does not turn into `412` on its own |

### 9.1. Both If-Match and If-Unmodified-Since present

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

When `If-Match` is present, origin **ignores `If-Unmodified-Since`**. A stale ETag cannot be "rescued" by a date timestamp that still looks valid.

### 9.2. Both If-None-Match and If-Modified-Since present

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-None-Match: "guide-7-v3"
If-Modified-Since: Tue, 10 Nov 2026 10:00:00 GMT

```

Origin must **ignore `If-Modified-Since`** when `If-None-Match` is present. If the current selected representation already changed to v4, you cannot rely on the old timestamp to force `304`.

### 9.3. Preconditions do not override authentication or other state errors

RFC 9110 requires considering how the request would be processed **if all preconditions were omitted**. If the normal outcome would not be **2xx** or **`412`**, origin must ignore preconditions per that rule. For example, an unauthorized request can still receive `401`/`403`; do not turn every request with a bad ETag into `412`.

Nor should preconditions **confirm resource existence or reveal ETags to unauthorized callers**.

## 10. Servers must check conditions and write atomically

**Sending syntactically valid `If-Match` does not prevent lost updates on its own if the backend has a race condition.** Anti-pattern example:

```text
T0: A reads current ETag = "v3".
T1: B reads current ETag = "v3".
T2: A checks If-Match "v3" -> match.
T3: B checks If-Match "v3" -> match.
T4: A writes From A, increments version to v4.
T5: B writes From B, increments version to v5.
Result: A's change is overwritten even though both sent If-Match.
```

### 10.1. Optimistic locking / compare-and-swap

One option is tying an internal version to state and performing **check + update in a single operation**:

```sql
-- :... are safely bound parameters at the data access layer.
UPDATE guides
SET title = :new_title,
    version = version + 1
WHERE id = :guide_id
  AND version = :expected_version;
```

If the update affects **one row**, the version matched at write time. If it affects **0 rows**, the server must determine why: resource gone, version changed, or another state issue. When an evaluated `If-Match` precondition fails, the typical status is **`412`**.

**Do not arbitrarily equate SQL version with strong ETag.** The server must ensure the tag matches the selected representation under HTTP semantics; if JSON bytes or content coding change while keeping an invalid strong ETag, the HTTP layer is advertising the wrong validator.

### 10.2. Race condition on create-if-absent

If two clients both send `PUT` with `If-None-Match: *`, the server cannot simply do:

```text
SELECT to see it does not exist
... other processing ...
INSERT
```

and assume there will be no contention. Both clients can see "does not exist" before inserting. Use transactions/unique constraints or an appropriate atomic creation mechanism. Once one client creates it, the other request must not silently overwrite under `If-None-Match: *`.

### 10.3. Clear separation of responsibilities

- **HTTP client:** retain genuine validators, send suitable preconditions, handle `412`/`428` and conflicts.
- **HTTP origin:** verify permissions, pick the right representation, evaluate conditions, and return accurate statuses.
- **Data layer:** protect concurrent state using transactions, CAS, versions, or locks.
- **Cache/CDN:** obey cache directives and invalidation; do not invent a new version truth.

HTTP does not turn a `PUT` into a database transaction merely by adding a header.

## 11. Distinguishing 412/428 from 409, 304, 404, 401/403, and transport errors

| Status / observation | Meaning | Handling |
| --- | --- | --- |
| **`412 Precondition Failed`** | Precondition was evaluated and failed | Re-read, review conflict, use new validator after deciding |
| **`428 Precondition Required`** | API requires conditional requests | Fetch validator, send request with suitable precondition |
| **`409 Conflict`** | Conflict with current state, typically business-level | Inspect state transition/data rules; do not assume ETag failed |
| **`304 Not Modified`** | `GET`/`HEAD` revalidation, no content | Reuse matching cached copy; not an update failure |
| **`204 No Content`** | Request succeeded, returns no response content | Do not parse body as `null` |
| **`404 Not Found`** | Target resource absent/not disclosed | Check URI and permissions; do not force to `412` |
| **`401 Unauthorized` / `403 Forbidden`** | Authentication/authorization failed per rules | Do not treat ETag as proof of permission |
| **`400/415/422` where applicable** | Syntax, media type, or payload unprocessable | Fix request body, content type, or data |
| **Connection reset/timeout/stream error** | Incomplete HTTP response or transport failure | Check network/framing; reconcile whether write succeeded |

### 11.1. 409 is not a duplicate of 412

For example, an API allows transitioning a document from `draft` to `published` only once. Even if the current ETag still matches, an invalid business state transition can receive **`409 Conflict`** or an appropriate status per the API contract. Meanwhile, `412` states that **an HTTP precondition failed**, not just any kind of conflict.

### 11.2. 428 is not a redirect or ignorable status

Do not automatically follow `Location` to another URL assuming "428 means authenticate elsewhere." This status asks the client to **comply with the origin's conditional request policy**. A `428` response **must not be stored by caches** per RFC 6585.

## 12. Retries after timeout: 412 can follow a successful write

A tricky scenario:

1. Client sends `PUT` with `If-Match: "v3"`.
2. Origin updates successfully and changes ETag to `"v4"`.
3. Connection drops **before the client receives the response**.
4. Client retries the **same PUT** with `If-Match: "v3"`.
5. The retry sees current ETag v4, so the precondition fails and **can receive `412`**.

**You must not conclude "the first write never happened" solely from a `412` after a timeout.**

RFC 9110 allows a **narrow exception** when origin can verify that the requested state change **has already been applied** and the final state matches: origin may reply **2xx** instead of `412`, subject to specific restrictions on sending validator fields. Do not casually assume every retried request must return success.

### 12.1. Client retry policy

| Situation | What not to do | What to do |
| --- | --- | --- |
| `428` missing precondition | Repeat identical request indefinitely | Fetch validator and send new request per policy |
| `412` stale validator | Strip `If-Match` and immediately write again | Re-read current copy, resolve concurrent changes |
| Timeout with no response | Claim the request definitely did not write | Reconcile actual state; use idempotency key when suitable |
| `409` business conflict | Alter ETag to force success | Fix request according to business rules |

`PUT` has idempotent semantics, yet **does not provide exactly-once delivery**; `PATCH` is not idempotent by default. For payments, inventory, or external side effects, application-level transactions and idempotency mechanisms may be needed.

## 13. Cache, Vary, and statuses 428/412

### 13.1. 428 must not be stored in caches

Per RFC 6585 §3, a `428` response **MUST NOT be stored by a cache**. This constraint is especially critical for reverse proxies, browser caches, and CDNs.

`412` has no identical standalone ban; however, whether a response may be stored or reused still follows standard caching rules. **Do not** treat `412` as a new resource representation capable of replacing a stored `200` body.

### 13.2. Vary and selected representation affect validators

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "guide-7-json-identity-v3"
Content-Length: 23

{"id":7,"title":"HTTP"}
```

The same URI can have a gzip version and an identity version with **byte-different representation data**. Strong ETags must match the selected representation; caches use `Vary` to identify the matching stored response. Do not take one variant's tag and assume every variant can share that strong tag.

For update APIs with multiple representations, origin must define a **consistent version-control scope**. Do not treat an ETag as a globally unique Internet identifier or an authentication replacement.

### 13.3. Invalidation must be considered after updates

When an unsafe method like `PUT`, `PATCH`, or `DELETE` is processed successfully, caches must evaluate **invalidation per RFC 9111**. Receiving `204` from origin does not guarantee every cache at every hop immediately holds new content unless proper invalidation policies are applied.

Conditional writes, cache validation, and cache invalidation are **three related yet distinct responsibilities**:

- **Conditional write:** decides whether writing is allowed based on current state.
- **Cache validation:** decides whether a stored representation can be reused or must be fetched anew.
- **Cache invalidation:** prevents reusing stored responses that are no longer valid after state changes.

## 14. HTTP/1.1, HTTP/2, and HTTP/3: statuses keep the same meaning

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method/target | Request line, `Host` | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| `If-Match` | Field line ending with CRLF | `if-match` field in HEADERS (HPACK) | Field in HEADERS (QPACK) |
| JSON request body | Message body per HTTP/1.1 framing | DATA frames on stream | DATA frames on QUIC request stream |
| `412` | Status line `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| `428` | Status line `HTTP/1.1 428 Precondition Required` | `:status: 428` | `:status: 428` |
| Precondition semantics | RFC 9110 / 6585 | **Unchanged** | **Unchanged** |

An HTTP/1.1 request can be shown with CRLF:

```text
PUT /guides/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Match: "guide-7-v3"\r\n
Content-Type: application/json\r\n
Content-Length: 25\r\n
\r\n
{"id":7,"title":"From B"}
```

Each `\r\n` represents **two bytes, CR and LF**. The blank line ends the header section; then come 25 body bytes per `Content-Length`. `If-Match` does not participate in framing, and `412`/`428` **are not** signs of truncated body transmission.

HTTP/2 and HTTP/3 do not send HTTP/1.1 text request lines or HTTP/1.1 `Transfer-Encoding: chunked`. Yet using TCP or QUIC, concurrent streams, or header compression **does not solve lost updates automatically**; origin must still evaluate conditions and write consistently.

## 15. Practice with curl: deliberately triggering 428 then 412

These commands use a **test server you control** at `http://localhost:8080/guides/7`, assumed to enforce a policy requiring strong `If-Match` on updates. Do not run write commands against production data without knowing permissions and impact.

### Step 1. Unconditional PUT -> expect 428 per example policy

```bash
curl --http1.1 -i -v -X PUT \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From B"}' \
  http://localhost:8080/guides/7
```

If the server genuinely **mandates** preconditions as assumed, it can return `428`. If the server has no such policy, it may handle the request differently; **do not conclude curl is broken**.

### Step 2. GET to retrieve ETag

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Record the **actual strong ETag** returned by origin. Do not use a weak tag `W/"..."` in `If-Match` expecting a strong match.

### Step 3. PUT with the ETag just read

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-v3"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From A"}' \
  http://localhost:8080/guides/7
```

Replace `"guide-7-v3"` with the value actually issued by origin. If the tag still matches and the request is allowed, the status is typically `2xx`.

### Step 4. Repeat with the stale ETag -> expect 412

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-v3"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From B"}' \
  http://localhost:8080/guides/7
```

If the current ETag changed, the server typically returns **`412`** and does not write. Then use `GET` to verify the final data.

**Note:** The goal is observing a **test API with an explicit policy**. On PowerShell, use `curl.exe` and adjust quoting appropriately. Never include `Authorization`, cookies, tokens, or private data in public traces.

## 16. Java HttpClient: handling 428, 412, and successful updates

The following Java 11+ example reads a resource to obtain an ETag, then sends `PUT` with `If-Match`. It distinguishes the statuses and **does not automatically drop the condition** after a failure:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class ConditionalWriteStatusExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest read = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> initial = client.send(
                read, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (initial.statusCode() != 200) {
            System.out.println("GET failed: HTTP " + initial.statusCode());
            return;
        }

        String etag = initial.headers().firstValue("ETag").orElse(null);
        if (etag == null || etag.startsWith("W/")) {
            System.out.println("Need a strong ETag; consult API contract.");
            return;
        }

        String json = "{\"id\":7,\"title\":\"From B\"}";
        HttpRequest write = HttpRequest.newBuilder(uri)
                .header("If-Match", etag) // Keep exact value issued by server
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> result = client.send(
                write, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        switch (result.statusCode()) {
            case 200:
            case 204:
                System.out.println("Update succeeded.");
                break;
            case 412:
                System.out.println("Stale version: reload and resolve conflict.");
                break;
            case 428:
                System.out.println("Origin requires a suitable precondition.");
                // Inspect origin guidance; do not retry old request indefinitely.
                break;
            case 409:
                System.out.println("Business conflict; inspect API response.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Limitations:** This is **illustrative client code**; it does not create a server, does not guarantee origin executes compare-and-swap, does not implement an HTTP cache, and has no conflict-merge UI. `428` may not appear if the client already sends a precondition accepted by origin; the handler is still needed for different policies or non-compliant requests.

## 17. Diagnostic checklist when receiving 412/428

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| `PUT` without If-Match → `428` | API requires conditional writes | Read policy/guidance response, fetch validator |
| `PUT` with stale If-Match → `412` | Current ETag differs | Re-`GET`, resolve conflict |
| `If-Match: W/"v3"` does not match | Weak tag fails strong comparison | Use strong ETag issued by origin |
| Sending `If-None-Match: *` when URI exists → `412` | Create-if-absent unsatisfied | Inspect resource, do not overwrite |
| `GET` with If-None-Match → `304` | Cache revalidation | Do not confuse with conditional writes |
| `If-Unmodified-Since` fails to block two same-second writes | HTTP-date has one-second resolution | Prefer strong ETag/appropriate version |
| Matching `If-Match` yet server still overwrites | Check and write are not atomic | Transactions/CAS/optimistic locking |
| `428` cached by CDN and replayed repeatedly | RFC 6585 violation | Caches **MUST NOT** store 428 |
| Getting `401`/`403` despite valid ETag | Lacks access permission | Check authentication/authorization |
| Receiving `409` despite matching ETag | Business conflict | Check state/API constraints |
| Retry after timeout receives `412` | Previous attempt may have succeeded | Re-read/reconcile, do not assume failure |
| Body missing bytes, stream reset | Framing/transport error | Check `Content-Length`, connection, HTTP version |
| gzip ETag differs from identity | Strong tag belongs to selected representation | Check `Vary`, `Content-Encoding` |
| `428` yet API does not say what is needed | Missing resubmit guidance | Consult API contract; suggest server return clear instructions |

**Verification sequence:** (1) identify method and URI; (2) check whether API mandates preconditions; (3) read `If-Match`/`If-None-Match`/date; (4) identify current selected representation; (5) apply standard comparison and precedence; (6) distinguish `412`/`428`/`409`/`304`; (7) check whether backend writes consistently; (8) decide retry or conflict resolution.

## 18. Self-check exercises with answers

**Question 1.** A client sends `PUT` without any precondition to an API mandating `If-Match`. Which status fits the policy?

**Answer:** **`428 Precondition Required`**. Origin requires a conditional request; it should explain how to resubmit properly.

**Question 2.** A client sends `If-Match: "v3"`, while the current strong ETag is `"v4"`. Typical status?

**Answer:** **`412 Precondition Failed`**: strong comparison does not match, so the operation violating the condition is not performed.

**Question 3.** How do `412` and `428` differ in one sentence?

**Answer:** `428` means **the policy requirement to provide a precondition was not met**; `412` means **a precondition was evaluated and failed**.

**Question 4.** A `428` response has `Cache-Control: public, max-age=60`. May a cache store it?

**Answer:** **No.** RFC 6585 mandates that `428` responses **MUST NOT be stored by a cache**, regardless of absent or present cache directives trying to do otherwise.

**Question 5.** A client has `ETag: W/"v3"`. Can it drop `W/` and send `If-Match: "v3"`?

**Answer:** **No.** Clients have no authority to turn a weak validator into a strong validator; use only strong ETags actually issued by origin.

**Question 6.** Why is `If-Match: *` insufficient to prevent lost updates based on a read version?

**Answer:** It checks only the **existence of a current representation**, without binding a specific version.

**Question 7.** When is `If-None-Match: *` useful?

**Answer:** When you want to **create a resource only if no current representation exists**, avoiding overwriting what someone else just created.

**Question 8.** If a `GET` with `If-None-Match` has a matching tag, is the typical response `412`?

**Answer:** **No.** For `GET`/`HEAD`, an unsatisfied condition typically yields **`304 Not Modified`**, sending no representation content.

**Question 9.** If a `PUT` with `If-None-Match: *` hits an existing resource, what does the failed condition typically return?

**Answer:** **`412 Precondition Failed`**, without overwriting per that request.

**Question 10.** Does `If-Unmodified-Since` completely resolve writes occurring within the same second?

**Answer:** **No.** HTTP-date has one-second resolution, so two different versions can share the same timestamp; properly managed strong `If-Match` is generally more suitable.

**Question 11.** A request has both `If-Match` and `If-Unmodified-Since`. Which condition does origin prioritize?

**Answer:** **`If-Match`**; `If-Unmodified-Since` is ignored when `If-Match` is present.

**Question 12.** Two requests both send `If-Match: "v3"`, yet the server checks and writes in two separate steps. What risk remains?

**Answer:** **Race condition/lost update** because both can pass the check before either writes. Consistent transactions, CAS, or optimistic locking are needed.

**Question 13.** The server returns `409` even though the current ETag still matches. Did the server necessarily implement preconditions wrong?

**Answer:** No. The request may violate a **business constraint**, independent of the ETag matching.

**Question 14.** A client receives `412`—should it immediately resend `PUT` without `If-Match`?

**Answer:** **No.** It must reload the current state and resolve the conflict; dropping the condition can cause a lost update.

**Question 15.** After a timeout, a client retries the request with the old ETag and receives `412`. Can you be sure the previous attempt did not write?

**Answer:** No. The previous attempt may have succeeded and lost its response; **reconcile** before deciding to retry.

**Question 16.** Does moving `PUT` from HTTP/1.1 to HTTP/3 alter strong comparison?

**Answer:** **No.** HTTP/3 changes framing/transport; precondition semantics remain defined in RFC 9110.

**Question 17.** Is `428` an HTTP redirect asking the client to switch URLs?

**Answer:** **No.** It reports that origin requires an appropriate conditional request; the client must change the **precondition/request**, not automatically change URLs.

**Question 18.** Does a `204` response after a successful `PUT` contain a JSON body?

**Answer:** **No.** `204 No Content` has no response content; do not parse it as `null` or `{}`.

## Key takeaways

- **`412 Precondition Failed`**: a precondition was evaluated and **failed**; common when `If-Match` carries a stale version.
- **`428 Precondition Required`**: origin **requires a conditional request per policy**; a `428` response **MUST NOT be stored by caches** per RFC 6585.
- Safe update flow: **`GET -> strong ETag -> PUT/PATCH + If-Match -> 2xx if suitable, 412 if stale`**. If the request omits a required precondition per API policy, `428` may be returned.
- **`If-Match` uses strong comparison**. Weak tags `W/"..."` do not match under this comparison; `If-Match: *` checks existence only, without guarding a specific version.
- **`If-None-Match: *`** is for create-if-absent; `If-None-Match` on `GET` can lead to `304` rather than `412`.
- **`If-Unmodified-Since`** can guard writes by timestamp yet is limited to one-second resolution; `If-Match` takes precedence if both are present.
- **Origin must bind precondition checking with data updates atomically/consistently**. Headers do not replace transactions on their own.
- **`409` is a state/business conflict, `304` is revalidation, `401/403` is authentication/authorization**; do not lump everything into `412` or `428`.
- On timeouts and retries, **`412` does not prove the first write failed**. Reconcile state before writing further.
- HTTP/1.1, HTTP/2, and HTTP/3 **use the same HTTP semantics** for `412`/`428`, even though framing, header encoding, and transport differ.

### Authoritative references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8 on validators, §13.1 on conditional requests, §13.2 on evaluation order, §15.5.13 on **`412 Precondition Failed`**, §9.3.4 on `PUT`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): **§3 `428 Precondition Required`**, status meaning, guidance on explaining how to resubmit, and prohibition against caching responses.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache freshness, `Vary`, validation, and invalidation after unsafe methods.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, field lines, CRLF, `Content-Length`, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames, streams, and representation of HTTP fields.

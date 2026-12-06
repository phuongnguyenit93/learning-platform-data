# Preventing Lost Updates with Conditional Requests

In a client–server application, two people can open the same form, edit independently, and save at different times. If the server simply processes write requests in arrival order, **the later write can silently erase the result of the earlier write**. That situation is called a **lost update**.

HTTP offers a mechanism well suited to reducing this risk: **conditional requests**, especially `If-Match` with a **strong ETag**. The client reads the resource's representation and validator, then asks the server to perform `PUT`, `PATCH`, or an appropriate operation only if **the current representation still matches the read version**. When the condition fails, the typical outcome is **`412 Precondition Failed`** instead of overwriting data.

However, merely sending an extra HTTP field is **not enough**. The server must evaluate the precondition **tightly bound to the write operation**, via transactions, optimistic locking, compare-and-swap (CAS), or an equivalent mechanism. This lesson connects HTTP semantics across URLs, methods, statuses, headers, bodies, caching, content negotiation, and protocol versions with concurrency issues in Java backends.

**Expected outcomes:** Identify lost updates; trace two competing clients end-to-end; choose `If-Match`, `If-Unmodified-Since`, or `If-None-Match: *` for the right goal; design atomic updates; handle `412`, `428`, and safe retries; practice with HTTP, SQL, Java, and `curl`.

## 1. What problem is a lost update?

Suppose resource `/guides/7` currently has the content:

```json
{"id":7,"title":"HTTP"}
```

Two clients A and B both read that representation:

1. A calls `GET /guides/7`; the screen displays `HTTP`.
2. B calls `GET /guides/7`; the screen also displays `HTTP`.
3. A changes the title to `From A` and sends `PUT`. The server saves successfully.
4. B, still editing from the old copy, changes the title to `From B` and sends `PUT`.
5. If the server accepts B's request without checking versions, A's change `From A` **is overwritten**.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /guides/7
    S-->>A: 200 + title HTTP
    B->>S: GET /guides/7
    S-->>B: 200 + title HTTP
    A->>S: PUT title From A
    S-->>A: 204 success
    B->>S: PUT title From B, unconditional
    S-->>B: 204 success
    Note over S: A's change is lost
```

Both `204` responses can be **HTTP successes**, yet the result **violates user collaboration expectations**. This is a data consistency bug, **not automatically a network error**, timeout, invalid JSON, or `5xx` status.

### 1.1. Why does PUT idempotency not solve the problem?

`PUT` is **idempotent** under HTTP semantics: repeating *the same* request has the same intended effect as sending it once, at the method level. Yet A and B send **two requests with two different payloads**, and each may have read an older version. Idempotency does not provide write locks, transactions, or conflict detection across two clients.

Therefore:

- **Without conditional requests:** the server can apply both and produce a lost update.
- **With conditional requests but inconsistent server handling:** a lost update risk remains due to race conditions.
- **With an appropriate precondition and atomic server execution:** a request based on stale state is detected, avoiding silent overwrites.

### 1.2. The goal is not necessarily to reject every concurrent update

Two clients might edit **non-conflicting** fields; an application can allow merging per business rules. The goal of a precondition is to **avoid blindly applying an operation based on state that is no longer true**. Once a conflict is detected, the application can prompt the user, perform a controlled merge, or issue a new request against the updated version.

## 2. How do conditional requests protect updates?

Core idea:

```text
On read:
  GET /guides/7
  <- 200 OK + ETag: "guide-7-r8" + representation

On write:
  PUT /guides/7
  If-Match: "guide-7-r8"
  + edited representation

Server:
  If current version still strongly matches -> may perform write.
  If already changed to another version     -> typically return 412, no write.
```

`If-Match` is a **request precondition**. It does not turn `PUT` into a new method; HTTP still evaluates the method and target resource, while the server must check the appropriate condition before performing state changes.

| Component | Example | Role in concurrency control |
| --- | --- | --- |
| Target URI | `https://api.example.test/guides/7` | Identifies the target resource |
| Request method | `PUT` or `PATCH` | Expresses the intended update operation |
| Response validator | `ETag: "guide-7-r8"` | Version marker of the selected representation on read |
| Request precondition | `If-Match: "guide-7-r8"` | Execute method only if current ETag strongly matches |
| Request content | Edited JSON | Proposed data to write |
| Outcome | Commonly `2xx` or `412` | Succeeds or rejects write based on stale version |

**Validators are not access permissions.** Even if a client holds the exact ETag, the origin must still check authentication, authorization, request syntax, and business constraints. `If-Match` does not replace `Authorization`.

## 3. Preparation: GET and strong ETag from origin

Clients A and B both fetch the initial representation:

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
ETag: "guide-7-r8"
Cache-Control: no-cache
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Reading the message:

- `GET` requests a representation of the resource indicated by request target and authority.
- `200 OK` is a normal success response carrying JSON content.
- Body `{"id":7,"title":"HTTP"}` consists of exactly **23 ASCII bytes**; decorative Markdown block newlines do not count.
- `ETag: "guide-7-r8"` is syntactically a **strong entity tag**: no `W/` prefix.
- `Cache-Control: no-cache` **is not synonymous with `no-store`**: when a cache is allowed to store it, it must still revalidate before reuse within the directive's scope.

Clients record **both the data the user is editing and the received validator**. Do not store only the body and deduce a new ETag by incrementing `r8` to `r9`: entity tags are **opaque** values issued by the server.

### 3.1. How does a strong ETag differ from a weak ETag?

```http
ETag: "guide-7-r8"
```

is a **strong tag**. Conversely:

```http
ETag: W/"guide-7-r8"
```

is a **weak tag**. These are two separate examples, not two fields coexisting in one response.

A strong validator must change whenever representation data changes under HTTP's strong validator requirements. A weak validator may permit treating byte-different yet semantically equivalent representations as the same validation group.

**`If-Match` uses strong comparison**: two tags match only when **both are strong** and their opaque parts are identical. If one side is weak, the result is **no strong match**, even when the characters inside quotes match.

| Current ETag | Tag client sends in `If-Match` | Strong comparison |
| --- | --- | --- |
| `"r8"` | `"r8"` | **Match** |
| `"r8"` | `"r9"` | No match |
| `W/"r8"` | `"r8"` | No match |
| `"r8"` | `W/"r8"` | No match |
| `W/"r8"` | `W/"r8"` | No match |
| `"R8"` | `"r8"` | No match |

Do not remove the `W/` prefix or quotes, or convert uppercase to lowercase. A client cannot unilaterally "upgrade" a weak validator into a strong validator.

## 4. Flow A updates the right version and is accepted

A wants to replace the entire representation with the new title `From A`:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

Parts to read together:

1. **`PUT`** is the method requesting creation/replacement of target resource state per semantics and API contract.
2. **`/guides/7` + `Host`** still identify the same resource A read.
3. **`If-Match: "guide-7-r8"`** means: perform the operation only if the current selected representation strongly matches that tag.
4. **`Content-Type: application/json`** describes the request content.
5. The **25-ASCII-byte** JSON body is framed with `Content-Length: 25` in HTTP/1.1.

Suppose it is still `"guide-7-r8"`; the precondition holds, the server updates successfully, and can return:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

`204 No Content` is a success response **with no content**. Do not fabricate JSON `null` from this response; in HTTP/1.1, `204` must not have `Content-Length`.

Afterward, a new read request can receive:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "guide-7-r9"
Content-Length: 25

{"id":7,"title":"From A"}
```

**`r9` is only a hypothetical origin-generated value**, not a result the client is allowed to extrapolate from `r8`. If an API returns an ETag in a successful `PUT` response, origin must also comply with RFC 9110 conditions on storing the representation data **unmodified** and the validator reflecting the stored data; thus the `204` example does not automatically emit a new validator.

## 5. Flow B uses a stale version and is blocked from overwriting

B also received the copy with ETag `"guide-7-r8"`. However, A updated first, changing the current selected representation's ETag to `"guide-7-r9"`. B sends:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

The server compares:

```text
Current ETag:        "guide-7-r9"
If-Match from B:     "guide-7-r8"
Strong comparison:   NO MATCH
```

Typical outcome:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

This is a **version conflict** detected by HTTP before writing. The server does not execute the update violating the precondition, per RFC 9110 rules and the narrow exception for operations already applied previously.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Origin
    A->>S: GET /guides/7
    S-->>A: 200 + ETag r8 + JSON
    B->>S: GET /guides/7
    S-->>B: 200 + ETag r8 + JSON
    A->>S: PUT + If-Match r8 + From A
    Note over S: Check version, write consistently
    S-->>A: 204 No Content
    Note over S: Current ETag changes to r9
    B->>S: PUT + If-Match r8 + From B
    S-->>B: 412 Precondition Failed
    Note over B: Reload new copy and resolve conflict
```

### 5.1. What should B do after `412`?

**Do not drop `If-Match` and retry the old request.** Doing so turns a solid safeguard into a blind overwrite. Appropriate workflow:

1. Keep the edits B just typed; **do not erase user input**.
2. Send an appropriate `GET` to retrieve the current representation and new validator, respecting caching rules.
3. Compare the version B viewed, B's proposed changes, and the current version.
4. Depending on business logic, display the conflict, ask the user to decide, or perform a controlled merge.
5. If saving is still needed, build **a new request based on the new version** and send `If-Match` with the corresponding validator.

A `412` can carry an error body per the API contract; the example above used `Content-Length: 0`. Do not confuse an empty-bodied `412` response with a `304 Not Modified` used for caching.

### 5.2. "There is a conflict" does not mean "all changes must be lost"

Suppose A edited the title while B edited the description. An application supporting field-level merging can combine them, yet must **make a deliberate decision** based on the current representation. If A and B both edited the title with two different ideas, automatically picking last-write-wins can cause data loss.

HTTP preconditions provide the signal that **a notable change occurred**; the conflict-resolution algorithm remains the application's responsibility.

## 6. Choosing the right condition: If-Match, If-Unmodified-Since, and If-None-Match

| Request field | What does it check? | How is it evaluated? | Common goal |
| --- | --- | --- | --- |
| `If-Match: "r8"` | Selected representation **must match** known tag | **Strong ETag comparison** | Prevent lost updates on update |
| `If-Unmodified-Since: <HTTP-date>` | Representation **has not been modified after** that time | Time comparison when applicable | Prevent writes on stale state when only date exists |
| `If-None-Match: *` | **No** current representation exists | Existence check | Create resource without overwriting |
| `If-Match: *` | **A** current representation exists | Existence check | Operate only when resource already exists |
| `If-None-Match: "r8"` | Representation **does not match** known tag | **Weak ETag comparison** | Conditional `GET`/cache revalidation |
| `If-Modified-Since: <HTTP-date>` | For `GET`/`HEAD`, modified **after** that time? | Date comparison when applicable | Avoid retransmitting representation |

**Do not use `If-None-Match: "r8"` to ask for "write only if still r8."** It expresses the **opposite** condition of `If-Match`. Field names are easy to mix up when reading code.

### 6.1. Why is using If-Match stronger?

`Last-Modified` and `If-Unmodified-Since` can guard writes when modification timestamps are sufficiently reliable. However, HTTP-date has **one-second** resolution:

```text
10:00:00.120  A and B both read v8.
10:00:00.450  A saves v9.
10:00:00.780  B sends If-Unmodified-Since: 10:00:00 GMT.
```

If both v8 and v9 carry `Last-Modified: ... 10:00:00 GMT`, a server comparing only rounded timestamps may fail to detect A's change. A **strong ETag that changes whenever representation data changes** distinguishes v8/v9 even within the same second.

Other time-based limitations include clock skew across nodes and inconsistent metadata updates. Therefore, **for high-frequency updates or high cost of data loss, strong ETag + `If-Match` is generally preferable**.

### 6.2. What if only Last-Modified is available?

The client can use:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

If origin determines the selected representation was modified **after** the timestamp, the precondition fails and typically returns `412`. If the current time is **earlier than or equal to** the timestamp, the time condition can hold, yet does not prove requests do not conflict at sub-second granularity.

**Do not generate timestamps using the client clock.** Use the `Last-Modified` value issued by origin, keeping valid HTTP-date format (IMF-fixdate when sending).

## 7. Conditional create: preventing data loss when two clients create the same URI

Lost updates have a close cousin: two clients both try to create a resource at a fixed URI, and one request accidentally replaces the copy the other client just created.

```http
PUT /profiles/user-7 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json
Content-Length: 17

{"title":"Draft"}
```

`If-None-Match: *` means execute the method only when **no current representation exists** at the target resource:

| Resource state at evaluation | Condition result | Typical response |
| --- | --- | --- |
| No current representation exists | Satisfied | May create resource and return `201 Created` |
| A current representation already exists | Not satisfied | `412 Precondition Failed`, avoids overwriting |

Conversely, `If-Match: *` requires **a current representation to exist**. It does not check a specific version, so it **cannot replace `If-Match: "r8"` to prevent lost updates**.

**Storage note:** The create-if-absent mechanism must also be executed consistently/atomically. A `SELECT` seeing nothing followed by an `INSERT` later is **not enough** if two requests can both pass the `SELECT` step. Unique constraints and proper transactions are supporting backend tools.

## 8. Server responsibility: compare and write must be consistent/atomic

Sending `If-Match` from the client is a **necessary but insufficient condition**. The backend must ensure no other request interleaves between version verification and writing.

### 8.1. Anti-pattern: reading version and writing separately

```text
T0: A reads current ETag = "r8".
T1: B reads current ETag = "r8".
T2: A checks If-Match "r8" -> match.
T3: B checks If-Match "r8" -> match.
T4: A writes From A, advances version to r9.
T5: B writes From B, advances version to r10.
Result: A's change is still overwritten.
```

This illustrates a race condition **even when both clients sent preconditions**. It cannot be fixed simply by adding `If-Match` in the controller if the underlying storage steps are not consistent.

### 8.2. Correct pattern: compare-and-swap with version in SQL

A data model might have:

```text
guides(id, title, version)
Current row: id=7, title="HTTP", version=8
```

Suppose the API has a proper mapping from the selected representation's ETag to the internal version. The server uses a conditional update statement:

```sql
-- Parameters :... are safely bound by the application layer.
UPDATE guides
SET title = :new_title,
    version = version + 1
WHERE id = :guide_id
  AND version = :expected_version;
```

If **one row is updated**, the version still matched at write time and the request won the race for that record. If **no rows are updated**, the server must distinguish whether the resource does not exist, the version changed, or another condition applied; for an unsatisfied `If-Match`, the typical response is `412`.

**Do not mechanically equate ETag with the version column.** HTTP strong ETags must also match the **actual representation data** the client receives. If JSON serialization changes bytes, content coding changes, or a different representation is selected, the server must ensure ETag design still satisfies strong validator rules.

### 8.3. Other backend implementation options

| Mechanism | How it protects | Notes |
| --- | --- | --- |
| SQL conditional `UPDATE` by version | Checks and increments version in one operation | Requires accurate validator–state mapping |
| ORM/JPA optimistic locking | Checks version on write/flush/commit | Catch and map conflict exceptions per API contract |
| Row lock + transaction | Serializes related checks and writes | Incurs lock overhead, deadlock risk, and latency |
| Storage compare-and-swap | Writes only if current value/version matches | Ensure condition scopes the right resource |
| Unique constraint on create | Prevents two requests from claiming the same unique key | Must handle conflict on concurrent inserts |

If an operation updates **multiple tables or multiple resources**, an appropriate business-scope transaction mechanism is needed. HTTP carries only the **precondition**; it does not open a database transaction by itself.

### 8.4. Conceptual server processing order

```text
1. Receive request: method, target, headers, and content.
2. Check syntax, access permissions, and processing prerequisites.
3. Determine current state and selected representation.
4. Evaluate HTTP preconditions per RFC 9110 order.
5. Bind condition evaluation to the write operation consistently.
6. If version is stale: do not write against condition, typically return 412.
7. If condition holds: execute business logic and write.
8. Return 2xx or appropriate status; manage validator for new version.
```

This is a conceptual flowchart, **not** permission for a controller to check at step 4, let another transaction write, and then execute step 5. State checking and writing must be bound for consistency as described above.

## 9. PUT, PATCH, DELETE: which operations can conditions guard?

`If-Match` is not restricted to `PUT`. It can guard methods whose behavior depends on the resource's current state.

| Method | Related semantics | Precondition usage example |
| --- | --- | --- |
| `PUT` | Replace/create target resource state | Replace only if version still matches |
| `PATCH` | Apply change set to resource | Apply patch only to the version it was based on |
| `DELETE` | Remove binding/state of target resource | Delete only if version still matches |
| `POST` | Process request per target resource semantics | Can accept preconditions if API designs them appropriately |
| `GET`/`HEAD` | Retrieve info/metadata, not for writing | Commonly uses `If-None-Match` for cache validation |

### 9.1. PATCH can also suffer lost updates

Suppose A and B both start from v8. A updates the title to `From A`; B sends a patch replacing the same field with `From B`. If the server lets B's patch run on v9 without checking versions, a lost update can still occur.

Example JSON Patch request (RFC 6902) with a **51-ASCII-byte** body and corresponding HTTP/1.1 framing:

```http
PATCH /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"
Content-Type: application/json-patch+json
Content-Length: 51

[{"op":"replace","path":"/title","value":"From B"}]
```

These are extension semantics from PATCH (RFC 5789) and JSON Patch; the server must actually support this media type. **Do not equate every `PATCH` body with JSON Patch.**

### 9.2. DELETE may need version protection

```http
DELETE /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"

```

If the resource was already edited by A to r9, precondition r8 fails to match and the server typically returns `412`, preventing B from accidentally deleting **a newer version** B never saw.

## 10. Statuses to distinguish when handling conflicts

| Status | Main meaning | Example in this lesson |
| --- | --- | --- |
| **`200 OK`** | Request succeeded, may carry representation | Reading resource or updating and returning result |
| **`201 Created`** | Resource created successfully | `PUT` with `If-None-Match: *` when absent |
| **`204 No Content`** | Succeeded without sending content | `PUT`/`DELETE` completed, no body returned |
| **`304 Not Modified`** | Revalidation on `GET`/`HEAD`, carries no content | Not a write-conflict signal |
| **`409 Conflict`** | Conflict with resource state or business rule | Business rule forbids operation despite valid version |
| **`412 Precondition Failed`** | Precondition was evaluated and failed | Client sent stale `If-Match` |
| **`428 Precondition Required`** | API requires request to include a precondition | Client sent unconditional `PUT` when policy mandates one |
| **`401/403`** | Authentication/authorization failed | ETag does not grant permissions |
| **`404 Not Found`** | Not found or refusing to disclose resource | May be returned before condition evaluation per semantics |

### 10.1. Why is 412 not the same as 409?

- `412` arises from an **HTTP precondition**: the validator/timestamp provided by the client failed the condition.
- `409` can represent a **business conflict** unrelated to an ETag mismatch—for instance, a document state machine forbidding transitioning from "published" back to "draft."

Do not force every update failure into `409`, and do not use `412` as a substitute for all business validation errors.

### 10.2. When is 428 used?

An API can establish a rule: "Every `PUT`/`PATCH` request must include an acceptable precondition." If a request omits a condition, the server can return:

```http
HTTP/1.1 428 Precondition Required
Content-Length: 0

```

`428` is defined in RFC 6585. **Not all APIs mandate `If-Match` by default.** `428` signals a missing policy requirement; `412` signals a sent/evaluated condition that failed.

## 11. Preconditions have a precedence order; they are not checked arbitrarily

A request may contain multiple conditions. Under RFC 9110, evaluation steps follow a strict order; certain fields must be ignored when higher-precedence fields are present.

| Condition | Key rule |
| --- | --- |
| `If-Match` | Uses strong comparison and is checked before other ETag conditions when applicable |
| `If-Unmodified-Since` | **Ignored if the request has `If-Match`** |
| `If-None-Match` | Uses weak comparison |
| `If-Modified-Since` | **Ignored if the request has `If-None-Match`**; for `GET`/`HEAD` only |
| `If-Range` | Separate rule when combined with `Range`, not used to prevent lost updates on PUT |

Example of a request sending both ETag and date:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

If `If-Match` fails to match the current strong ETag, the server **must not use `If-Unmodified-Since` to rescue a request that already failed the ETag condition**. When `If-Match` is present, that time field is ignored.

### 11.1. Do not evaluate preconditions ahead of everything regardless of context

The server must also consider what the request outcome would be **if preconditions were omitted**. A request rejected for being unauthenticated, unauthorized, or failing normal processing rules does not necessarily become `412` merely because its validator is stale. RFC 9110 provides specific rules for this.

**Security:** Do not leak the existence/version of a restricted resource through precondition status differences before checking permissions.

## 12. Timeouts, retries, and the "already applied" exception

A harder scenario:

1. Client sends `PUT` with `If-Match: "r8"`.
2. Server processes successfully, transitioning state to r9.
3. The TCP or QUIC connection drops **before the client receives the response**.
4. Client retries the **exact same old request** with `If-Match: "r8"`.
5. Current ETag is r9, so the precondition no longer matches.

**`412` on the retry does not prove the first write failed.** It may have succeeded with its response lost, or another client may have modified the resource.

RFC 9110 permits a **narrow** exception: when origin verifies that the **requested state change has already been applied** and the final state matches what the request proposed, it may return a **2xx** status instead of `412` under standard-defined conditions. In that case, the server **must not emit validator fields in the 2xx** unless it can verify the request is a duplicate of the immediately preceding change performed by the same user agent.

### 12.1. Safe retry handling

- Do not automatically drop `If-Match` or increment ETag values.
- Re-read state and check whether the previous write actually took effect.
- For operations affecting state beyond a single resource, consider **idempotency keys**, transactions, and application reconciliation.
- Distinguish **network failures with no response** from **valid HTTP `412` responses**; do not attribute both to the same cause.

`PUT` has idempotent semantics, yet that **does not guarantee exactly-once delivery**; `PATCH` is not idempotent by default. Conditional requests help control state; they do not replace the full retry workflow.

## 13. How do caching and content negotiation relate to lost updates?

### 13.1. Cache validation differs from conditional writes

`GET` can use:

```http
If-None-Match: "guide-7-r8"
```

to revalidate a stored representation; when it matches, the server can return `304 Not Modified` **with no body**. That is a mechanism to **avoid retransmitting data**, unlike:

```http
If-Match: "guide-7-r8"
```

which aims to **write only when on the exact version**. When this condition fails on a write operation, the server typically returns `412`.

If a user begins editing from a **stale cached copy**, that is all the more reason for the client to retain that copy's validator and send a conditional write. Do not assume that because a form just loaded from cache, it must be the latest copy at origin.

### 13.2. Vary, gzip, and selected representation

The same URI can return JSON or HTML, Vietnamese or English, gzip or identity. For example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "guide-7-json-identity-r8"
Content-Length: 23

{"id":7,"title":"HTTP"}
```

This is an identity-copy example. If the server provides a `Content-Encoding: gzip` version, the encoded representation data is **byte-different**; strong ETags must be managed per strong validator requirements. Caches must inspect `Vary` and selection conditions to serve the **exact variant**.

**Design note:** For APIs with multiple representations sharing one underlying business state to protect, the server must clearly define the **versioning scope** and how ETags are generated/compared. Do not arbitrarily use a gzipped strong ETag as proof that identity bytes match; nor use an internal version while violating strong ETag rules on representation data.

### 13.3. After a write, caches may need invalidation

After an unsafe method succeeds, relevant caches must evaluate **RFC 9111 invalidation rules**. Finishing a write at origin does not mean every browser, CDN, or reverse proxy has immediately replaced its stored body with the new content.

**Distinguish three tasks:** (1) checking version to permit writing, (2) updating source data, (3) validating/invalidating cached copies per rules. All three matter, yet they are not the same operation.

## 14. HTTP/1.1, HTTP/2, and HTTP/3 do not prevent lost updates on their own

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method/target | Request line and `Host` | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| `If-Match` | Field line with CRLF | `if-match` field in HEADERS (HPACK) | `if-match` field in HEADERS (QPACK) |
| JSON request | Message body per HTTP/1.1 framing | DATA frames on HTTP/2 stream | DATA frames on QUIC stream |
| `412` response | `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| `204` response | `HTTP/1.1 204 No Content` | `:status: 204` | `:status: 204` |
| Lost-update protection mechanism | Strong ETag + precondition + consistent write | **Same semantics** | **Same semantics** |

HTTP/1.1 example showing CRLF notation:

```text
PUT /guides/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Match: "guide-7-r8"\r\n
Content-Type: application/json\r\n
Content-Length: 25\r\n
\r\n
{"id":7,"title":"From B"}
```

Each `\r\n` represents **two bytes, CR and LF** on the wire; the blank line ends the header section. Then the request carries exactly **25 bytes of JSON** in the example.

HTTP/2/3 do not use textual request lines or HTTP/1.1 `Transfer-Encoding: chunked`; they encode fields and content into frames/streams. **Multiplexing** enables processing many requests concurrently, yet provides neither database transactions nor guarantees that two clients will not update the same record.

## 15. Practice with curl: two clients read together, one must be rejected

Commands use the **hypothetical test API** `http://localhost:8080/guides/7`. They run only if you have a server supporting the corresponding endpoint and ETags. **Do not run PUT/PATCH/DELETE on production data** without verifying permissions and impact.

### Step 1: Both clients read

Open two terminals A and B:

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Record the **actual ETag** sent by origin. For instance, both see `ETag: "guide-7-r8"`. If the server issues only a weak ETag (`W/"..."`), **do not use it as a strong validator** in `If-Match`.

### Step 2: A updates

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-r8"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From A"}' \
  http://localhost:8080/guides/7
```

Replace the example ETag with the real value from step 1. If the current representation still matches and the server accepts the data, A can receive `204` or another `2xx` status.

### Step 3: B updates with the stale ETag

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-r8"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From B"}' \
  http://localhost:8080/guides/7
```

If A modified the representation and the validator changed, B's request typically receives **`412`**. Call `GET` again to verify A's content was not overwritten by B.

### Step 4: Read and resolve the conflict

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Do not rush to send B a new `PUT` with the updated ETag without addressing the meaning of A's change. That would be **accepting an overwrite**, no longer conflict detection.

**Environment:** Examples use Bash syntax. On PowerShell, use `curl.exe` and adjust quoting appropriately. When sharing HTTP traces, strip `Authorization`, cookies, tokens, and personal data.

## 16. Java HttpClient: keeping ETag from GET and sending conditional PUT

The following Java 11+ snippet illustrates only the **client-side flow**. It extracts a strong ETag from a `GET` response and sends `PUT` with `If-Match`. Upon hitting `412`, the program reports the need to reload and resolve the conflict—**without dropping the condition**.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class LostUpdateGuardExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/7");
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
            System.out.println("Need a strong ETag to guard the update.");
            return;
        }

        String json = "{\"id\":7,\"title\":\"From B\"}";
        HttpRequest put = HttpRequest.newBuilder(uri)
                .header("If-Match", etag) // Keep exact quoted tag
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> result = client.send(
                put, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        switch (result.statusCode()) {
            case 200:
            case 204:
                System.out.println("Update accepted.");
                break;
            case 412:
                System.out.println("Version changed: reload and resolve conflict.");
                break;
            case 428:
                System.out.println("Server requires an acceptable precondition.");
                break;
            case 409:
                System.out.println("Business conflict; inspect API contract.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Limitations:** This is not a Java server, does not implement an HTTP cache, does not auto-merge data, and does not guarantee atomic writes. Real lost-update protection requires the **origin to evaluate the validator and write consistently**. If the API returns another success status, the client must also handle it per the endpoint contract.

## 17. API design and troubleshooting checklist

| Symptom | Possible error/confusion | What to check |
| --- | --- | --- |
| A finishes writing, B still overwrites | B omitted precondition or server ignored it | Inspect `If-Match` request and handler logic |
| Both A and B send If-Match yet updates still vanish | Check and write are not atomic | Check transactions, CAS, DB versioning |
| Server issues `W/"r8"` yet requires If-Match | Weak tag cannot strongly match | Provide suitable strong ETag or another version guard |
| B receives `412` | Current ETag changed | Reload, display/merge conflict |
| B auto-retries with new ETag and overwrites | Retry ignores conflict semantics | Require user decision or valid merge |
| Unconditional `PUT` returns `428` | API mandates preconditions | Check endpoint policy |
| `PUT` with matching ETag still returns `409` | Business conflict | Check state/constraints and error response |
| Timeout then retry receives `412` | First request may have succeeded | Re-read state, reconcile operation |
| Sent `If-None-Match` and received `304` | That is cache revalidation, not lost-update prevention | Use `If-Match` when updating versions |
| Strong ETag differs between gzip/identity | Representation data differs in bytes | Check `Vary`, `Content-Encoding` |
| HTTP/1.1 body missing bytes | Framing or connection cut | Check `Content-Length`, parser, timeouts |
| HTTP/2/3 stream reset | Stream/transport issue | Do not assume it is `412` |
| API has CDN yet client reads stale copy | Cache freshness/invalidation | Check cache selection and validators |
| Client has ETag yet still receives `403` | Validator is not access permission | Check authentication/authorization |

**Trace-reading flow:** Identify URI/method → validator from initial read → request content → `If-Match` or date condition → current selected representation → comparison result → atomic backend write → returned status → client handling step.

## 18. Scenario exercises and answers

**Question 1.** Two clients both `GET` version r8; A saves r9 and then B writes from r8 without a precondition. What error can happen?

**Answer:** **Lost update**: A's change can be overwritten by B without being detected.

**Question 2.** `PUT` is idempotent. Does that prevent two clients from overwriting each other?

**Answer:** **No.** Idempotency concerns repeating the same single request, not resolving conflicts between two requests with different payloads.

**Question 3.** A client receives `ETag: "r8"`. When updating based on r8, which field should it send?

**Answer:** **`If-Match: "r8"`** with the strong ETag supplied by origin.

**Question 4.** Server currently has `ETag: "r9"`, and a client sends `PUT` with `If-Match: "r8"`. Typical result?

**Answer:** **`412 Precondition Failed`**, without executing the update violating the precondition.

**Question 5.** Does `If-Match: W/"r8"` match current `ETag: "r8"`?

**Answer:** **No.** `If-Match` uses strong comparison; one weak tag prevents a match.

**Question 6.** If a client sends `If-Match: "r7", "r8"` while current is `"r8"`, do both tags need to match?

**Answer:** **No.** Only one tag in the list needs to **strongly match** the current selected representation.

**Question 7.** Does `If-Match: *` protect "edit only version r8"?

**Answer:** **No.** It checks only that **a current representation exists**, without binding a specific version.

**Question 8.** Which field is used when `PUT` must only create a URI that does not yet exist?

**Answer:** **`If-None-Match: *`**; when the resource already has a current representation, the precondition typically fails with `412`.

**Question 9.** Why is a strong ETag generally better than Last-Modified during rapid updates?

**Answer:** HTTP-date has **one-second resolution**; two changes in the same second can share the same timestamp. A properly managed strong ETag can distinguish changed representation data.

**Question 10.** A request has both `If-Match` and `If-Unmodified-Since`. Which condition takes precedence?

**Answer:** **`If-Match`**; origin ignores `If-Unmodified-Since` per RFC 9110 rules.

**Question 11.** A and B both send If-Match r8; the backend checks r8 and then writes in two separate steps. What risk remains?

**Answer:** **Race condition**: both can pass the check before either writes, then both write. Version updates must be guarded by consistent CAS/transactions/locks.

**Question 12.** An API returns `428` when `PUT` omits a validator. How does it differ from `412`?

**Answer:** `428` means **missing precondition per policy**; `412` means an **evaluated precondition failed**.

**Question 13.** If the strong ETag matches yet the change violates a business rule, must `412` be returned?

**Answer:** **No.** `409` or a status appropriate to the business issue may be returned, depending on the API contract.

**Question 14.** B receives `412`. Should it drop If-Match and immediately resend PUT?

**Answer:** **No.** It must read the current state and resolve the conflict. Dropping the condition can cause a lost update.

**Question 15.** A PUT request succeeded in writing, yet the response was lost; retrying with the same stale ETag receives 412. Does that prove the first attempt failed?

**Answer:** **No.** The first attempt may have written successfully and changed the ETag. Reconcile against server state.

**Question 16.** If `GET` with `If-None-Match` returns `304`, is that "a lost update was blocked"?

**Answer:** **No.** `304` is **cache revalidation** for a read request, not a failed write condition.

**Question 17.** When using HTTP/3, does multiplexing/QUIC automatically help the server avoid lost updates?

**Answer:** **No.** HTTP/3 changes framing/transport; you still need appropriate preconditions and consistent server-side writes.

**Question 18.** Why can identity and gzip JSON representations not automatically share the same strong ETag?

**Answer:** Content coding can make **representation data differ in bytes**. Strong validators must be managed properly for the selected representation; caches also need to evaluate `Vary`.

## Key takeaways

- A **lost update** occurs when a write based on stale state **overwrites** another client's recent change without being resolved as a conflict.
- Typical flow: **`GET -> strong ETag -> PUT/PATCH/DELETE + If-Match -> 2xx if valid, 412 if version is stale`**.
- `If-Match` uses **strong comparison**; a weak tag `W/"..."` does not strongly match. `If-Match: *` checks only existence, not protecting a specific version.
- `If-Unmodified-Since` checks a modification time when needed, yet **HTTP-date has one-second resolution** and can miss rapid changes. If `If-Match` is present, the time field is ignored.
- **`If-None-Match: *`** helps create a resource only when no current representation exists; do not confuse it with `If-Match` for updating a read copy.
- **Origin must combine precondition checking and the write operation atomically/consistently**. Checking only in the controller and saving later is not enough.
- **`412`** means a precondition failed; **`428`** means a condition is missing per policy; **`409`** can be a business conflict; **`304`** is for `GET`/`HEAD` revalidation.
- Retries after timeouts require reconciliation: **`412` on a retry does not prove the initial write failed**.
- HTTP/1.1, HTTP/2, and HTTP/3 share the **same conditional semantics**, even though how headers, bodies, and streams are transmitted differs.

### Authoritative references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): validators (§8.8), `If-Match` (§13.1.1), `If-Unmodified-Since` (§13.1.4), precondition precedence (§13.2), `PUT` (§9.3.4), `412` (§15.5.13).
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Vary`, cache validation, and invalidation after unsafe methods.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): `PATCH` semantics and conditions to avoid conflicts.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): `application/json-patch+json` format.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, CRLF, message framing, and Content-Length.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames, streams, and field representations.

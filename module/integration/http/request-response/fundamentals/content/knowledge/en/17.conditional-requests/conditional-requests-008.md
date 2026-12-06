# If-Unmodified-Since and Conditions Based on Modification Time

Two people are editing a document in a Java application. User A saves changes at 09:04; user B is still editing the copy downloaded at 09:00. If B sends a `PUT` carrying no information about the version read, the server can accidentally **overwrite A's changes**. This is the *lost update* problem when multiple clients update a single resource concurrently.

HTTP supports a time-based condition: **`If-Unmodified-Since`**. The client sends a known timestamp and asks the origin server to **perform the method only if the selected representation has not been modified after that time**. If the representation changed after that time, the server typically returns **`412 Precondition Failed`** and does not execute the write violating the condition.

Unlike `If-Modified-Since`, which is commonly used in conditional `GET` to receive `304 Not Modified` and save re-downloading content, `If-Unmodified-Since` is typically used when **updates based on stale data must be avoided**. However, HTTP-date has one-second resolution: two edits occurring close together may not be distinguished. Therefore, it is essential to understand **its benefits, limitations, and how to design servers that enforce the condition**.

**Lesson goals:**

1. Read `Last-Modified`, `If-Unmodified-Since`, method, URI, headers, body, and status together in an HTTP request–response pair.
2. Apply the time comparison rule accurately: **before or equal to** versus **after** the timestamp supplied by the client.
3. Distinguish `412` from `304`, `409`, `428`, `204`, and transport errors.
4. Understand the precedence of `If-Match` and why strong ETags are usually better suited to preventing lost updates.
5. Design condition checking and data writing to be **consistent/atomic**.
6. Practice with HTTP traces, `curl`, Java HttpClient, and self-check exercises with answers.

## 1. Context: a resource can change after a client reads it

Suppose an API exposes a resource at URI `https://api.example.test/guides/7`. Client A and client B both read the current copy:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:01:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 23

{"id":7,"title":"HTTP"}
```

The JSON body is **23 ASCII bytes**. The response provides two distinct timestamps:

| HTTP field | Timestamp in example | Meaning |
| --- | --- | --- |
| `Date` | 09:01:00 GMT | Response generation time per `Date` field semantics |
| `Last-Modified` | 09:00:00 GMT | Time origin believes the **selected representation** was last modified |
| `Content-Type` | `application/json` | Type of representation data the client just received |
| `Content-Length` | `23` | Actual body transmitted is 23 bytes in this HTTP/1.1 response |

The client can retain the `Last-Modified` timestamp alongside the read data. It serves as a **time-based validator**, useful for a subsequent conditional request.

### 1.1. What happens without conditions?

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /guides/7
    S-->>A: 200 + title=HTTP
    B->>S: GET /guides/7
    S-->>B: 200 + title=HTTP
    A->>S: PUT title=From A
    S-->>A: 204 No Content
    B->>S: PUT title=From B, unconditional
    S-->>B: 204 No Content
    Note over S: A's change may be overwritten
```

This is **neither** an HTTP syntax error **nor** a TCP/QUIC failure. Both requests can be valid and receive successful responses. The flaw is that the server does not know B is working on **an older representation**.

## 2. What is `If-Unmodified-Since`?

`If-Unmodified-Since` is an HTTP **request field**. It defines a **precondition** on the method:

> Perform the request method only if the selected representation of the target resource **has not been modified after** the time stated in the field.

Example:

```http
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
```

This is a **condition**, not a request scheduling execution at 09:00, and not an API allowing retrieval of the resource "as of 09:00." The client is asking to check the **current state** of the selected representation against that timestamp.

| HTTP field | Direction | Role |
| --- | --- | --- |
| `Last-Modified` | Response | Indicates the last modification time origin associates with the selected representation |
| `If-Unmodified-Since` | Request | Requests executing the method only if unmodified **after** the known time |
| `If-Modified-Since` | Request | Usually validates `GET`/`HEAD` to check if modified **after** the time to avoid re-downloading |
| `ETag` | Response | Entity-tag validator supplied by the server |
| `If-Match` | Request | Requires **strong comparison** against current ETag; commonly used to prevent lost updates |

**Quick mnemonic:** `If-Unmodified-Since` cares about **"not modified since timestamp"**; `If-Modified-Since` cares about **"modified since timestamp?"** when re-reading. Swapping the two fields inverts the application's intent.

### 2.1. The inspection scope is the selected representation

One URI can have multiple representations due to content negotiation: JSON/HTML, Vietnamese/English, or gzip/identity encoded content. Conditional HTTP evaluates against the **selected representation** per corresponding semantics and method; it is not a "global timestamp" applied automatically across every URI or variant.

When an API supports updating the same resource through multiple representation formats, the server must design a **consistent state and validator resolution**. Do not take a timestamp from an unrelated translation or response to infer the current state of all representations.

## 3. HTTP-date format: timestamps must be sent with valid syntax

The value of `If-Unmodified-Since` is an **HTTP-date**. Senders must generate dates in IMF-fixdate format:

```text
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
                     └───────────────────────────┘
                               HTTP-date
```

| Component | Example | Reading |
| --- | --- | --- |
| Day of week | `Tue` | Tuesday |
| Day month year | `10 Nov 2026` | November 10, 2026 |
| Hour minute second | `09:00:00` | Time with **one-second resolution** |
| Timezone | `GMT` | Do not substitute `UTC+7` or local timezone names |

Do not send `2026-11-10T09:00:00+07:00`, `now`, `yesterday`, or a Unix timestamp as if it were IMF-fixdate. RFC 9110 defines compatibility parsing rules for obsolete historical HTTP-date formats, yet **new senders** must emit the standard format.

**Client guideline:** **Store and resend the exact `Last-Modified` value** from the origin whenever possible. Do not take the client machine's current clock and assume it is when the resource was modified. Client and server clocks can drift.

### 3.1. One-second resolution creates a limitation

Suppose the backend writes:

```text
09:00:00.150 GMT  v1 is saved
09:00:00.820 GMT  v2 is saved
```

If origin serializes both events as `09:00:00 GMT` in `Last-Modified`, two different data versions can carry the **exact same HTTP-date timestamp**. Client B holds that timestamp and sends `If-Unmodified-Since`, potentially causing the server to **fail to detect** a change occurring in the same second if the server relies only on truncated time metadata.

That is why **modification time is not an absolute version counter**. A properly server-managed **strong ETag** usually protects high-precision concurrent updates better.

## 4. Time comparison rules: before, equal, or after?

For a selected representation with appropriate modification time information, the condition can be understood as:

| Current Last-Modified | `If-Unmodified-Since` | Modified **after** timestamp? | Evaluation result |
| --- | --- | --- | --- |
| 08:59:00 GMT | 09:00:00 GMT | **No** | Condition **holds** |
| 09:00:00 GMT | 09:00:00 GMT | **No** (equal to timestamp) | Condition **holds** |
| 09:00:01 GMT | 09:00:00 GMT | **Yes** | Condition **fails** |
| 09:04:00 GMT | 09:00:00 GMT | **Yes** | Condition **fails** |

In short:

```text
Last-Modified <= If-Unmodified-Since  -> condition holds
Last-Modified >  If-Unmodified-Since  -> condition fails
```

This is an **explanatory model** when a time condition is validly evaluated, not comparison code any server can run while ignoring other rules. HTTP also specifies **when to ignore fields**, **precondition precedence**, and **what happens if the request would not succeed without preconditions**.

### 4.1. "Not modified after" includes equality

If the server records the modification time as 09:00:00 and the client sends 09:00:00, the condition **holds** under standard time comparison. **Do not** use a strict inequality `Last-Modified < If-Unmodified-Since` that would wrongly reject the **equal** case.

Conversely, if Last-Modified is 09:00:01, the resource **was modified after 09:00:00**, so the condition fails.

### 4.2. What if there is no reliable time validator?

Do not assume a precondition holds merely because the client sent a date string. If the origin lacks sufficient time data to evaluate or the field is invalid, the server must follow relevant HTTP rules instead of **fabricating a modification time**.

On the API client side, if a response provides no `Last-Modified`, **do not invent** an `If-Unmodified-Since` timestamp from the local clock and assume it prevents lost updates. Use **`If-Match` with an appropriate ETag** if supported by the API, or another versioning mechanism.

## 5. Success flow: GET -> PUT with If-Unmodified-Since

Client A read the document at timestamp 09:00:00. After editing, A sends:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

**Reading the request:**

- **`PUT`:** requests replacing/creating target resource state per method semantics and API contract.
- **`/guides/7`, `Host`:** identify the target resource.
- **`If-Unmodified-Since`:** condition comparing the modification time of the current selected representation.
- **`Content-Type`:** body is sent as JSON.
- **`Content-Length: 25`:** body `{"id":7,"title":"From A"}` contains exactly **25 ASCII bytes**.
- **Blank line before JSON:** ends the HTTP/1.1 header section; the next 25 bytes are the body.

Assuming origin determines current Last-Modified is still `09:00:00 GMT`, the condition **holds**. If the request is also valid regarding permissions, content, and business rules, the server can save the change and return:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

`204 No Content` indicates the request succeeded and **has no response content**. In HTTP/1.1, servers **must not send `Content-Length` in a `204` response**; the blank line ending the header section also ends the message.

The server may also use another appropriate success status, such as `200` with a result, per the API contract. Do not conclude that only `204` proves the condition held.

### 5.1. Re-reading state after the update

A subsequent `GET` may yield:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:04:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

Here `Last-Modified` changed to 09:04:00 to reflect the update. This is a **hypothetical example**; clients must not infer that every `PUT` creates a new timestamp separated from the old one by a fixed interval.

## 6. Failure flow: client B keeps old timestamp and receives 412

Client B also fetched the copy from `09:00:00 GMT`. After A saves successfully at 09:04, B sends a request replacing the data with B's edits:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

At the time the server evaluates the request:

```text
Current Last-Modified:  Tue, 10 Nov 2026 09:04:00 GMT
If-Unmodified-Since:    Tue, 10 Nov 2026 09:00:00 GMT
Comparison:             09:04:00 > 09:00:00
Precondition result:    NOT SATISFIED
```

The server typically replies:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**`412 Precondition Failed`** indicates an HTTP condition was evaluated and **failed**; the write violating the condition is not executed, except in the special case permitted by the standard when the change was already applied.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Origin
    A->>S: GET /guides/7
    S-->>A: 200 + Last-Modified 09:00
    B->>S: GET /guides/7
    S-->>B: 200 + Last-Modified 09:00
    A->>S: PUT + If-Unmodified-Since 09:00 + From A
    Note over S: Current time 09:00, condition holds
    S-->>A: 204, saved change at 09:04
    B->>S: PUT + If-Unmodified-Since 09:00 + From B
    Note over S: Current time 09:04, condition fails
    S-->>B: 412 Precondition Failed
    Note over B: Re-read resource, resolve conflict
```

### 6.1. What should client B do after 412?

1. **Do not drop `If-Unmodified-Since` and immediately resend the old request.** That could overwrite the content A just saved.
2. **Re-`GET` the resource** using appropriate cache directives to retrieve the current representation and new validator.
3. **Compare the current content with B's edits.** Depending on business logic, display the conflict or merge data.
4. **Send a new write request only after deciding how to resolve**, carrying the precondition matching the current copy.
5. If the server provides a suitable strong ETag, consider using **`If-Match`** for the next write.

A `412` response can include an explanatory error body per the API contract; the example above chose a 0-byte body. **`412` is not `304`**, and does not mean the client can serve old cached data as after a successful revalidation.

## 7. Why do time-based conditions not prevent every lost update?

The earlier case was **four minutes** apart so one-second timestamps clearly separated them. However, that does not hold when two changes happen rapidly:

```text
09:00:00.100  Original copy is saved.
09:00:00.200  A and B both GET, receiving Last-Modified 09:00:00 GMT.
09:00:00.450  A succeeds with PUT, updating state.
09:00:00.800  B sends PUT with If-Unmodified-Since 09:00:00 GMT.
```

If origin only has a **one-second-resolution** Last-Modified and A's update is still represented as `09:00:00 GMT`, B's condition can **appear to still hold**. Consequently, A's data remains at risk of being overwritten even though B sent a precondition.

Common causes:

| Source of limitation | Consequence |
| --- | --- |
| HTTP-date has one-second resolution | Two changes within one second can share the same validator |
| Clocks across nodes drift | Timestamps of newer writes do not necessarily increase monotonically |
| Metadata not updated alongside data | Last-Modified value can become stale |
| Timestamps rounded, copied, or preserved from older copies | Different versions yet identical timestamp |
| Detached condition check and write | Race condition still causes lost updates |

**Engineering recommendation:** For data requiring high-precision concurrent updates, prefer **strong ETag + `If-Match`** properly managed by the server, paired with atomic writes or appropriate versioning/transactions. `If-Unmodified-Since` remains useful when an application only has time validators or data changes infrequently, though its limits must be evaluated.

## 8. Comparison with If-Match, If-Modified-Since, and If-None-Match

| Request field | Data checked against | Meaning | Typical scenario | When precondition fails |
| --- | --- | --- | --- | --- |
| **`If-Unmodified-Since`** | HTTP-date | Process only if unmodified **after** timestamp | Time-based conditional write | Typically **`412`** |
| **`If-Match`** | ETag, **strong comparison** | Process only if current representation **strongly matches** validator | More accurate lost-update prevention | Typically **`412`** |
| **`If-Modified-Since`** | HTTP-date | For `GET`/`HEAD`, ask if representation modified **after** timestamp | Cache revalidation | **`304`** if not modified after timestamp |
| **`If-None-Match`** | ETag, **weak comparison** | Process only if selected representation **does not match** known tag | Conditional GET; create-if-absent | **`304`** for `GET`/`HEAD` or **`412`** for other methods |

### 8.1. Same timestamp, two opposite intents

Suppose the current selected representation's Last-Modified is 09:04:00 and the client knows timestamp 09:00:00:

- `GET` with `If-Modified-Since: ...09:00:00 GMT`: the representation **changed after the timestamp**, so the read request proceeds normally; it may return **`200` with new content**.
- `PUT` with `If-Unmodified-Since: ...09:00:00 GMT`: the "not modified after timestamp" condition fails, so it typically returns **`412`** and does not write.

Do not swap the two field names in code, and do not use `If-Modified-Since` to guard `PUT`. Per RFC 9110, `If-Modified-Since` is evaluated only for `GET`/`HEAD`.

### 8.2. How do strong ETags solve the time-resolution limit?

If origin generates ETag `"guide-7-v3"` for the earlier version and `"guide-7-v4"` as soon as representation data changes, a request with:

```http
If-Match: "guide-7-v3"
```

no longer strongly matches `"guide-7-v4"`, **even if both changes occurred within the same second**. Still, the server must generate validators accurately and check/write consistently; an ETag does not grant permissions or ensure transactions by itself.

A weak tag `W/"guide-7-v3"` **cannot match under `If-Match`'s strong comparison**. Clients must not remove `W/` to convert a weak tag into a strong one.

## 9. Precondition precedence when both If-Match and If-Unmodified-Since are present

This is a critical rule in RFC 9110: **If a request includes `If-Match`, origin must ignore `If-Unmodified-Since`** when evaluating preconditions.

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 26

{"id":7,"title":"HTTP v2"}
```

This request has a **26-ASCII-byte** body. The server must not ignore a mismatched ETag and then use an apparently favorable date timestamp to accept the write.

### 9.1. Order of related conditions

| General order | Conditional field | Notes |
| --- | --- | --- |
| 1 | `If-Match` | Evaluated first, using strong comparison |
| 2 | `If-Unmodified-Since` | Evaluated when applicable **only if `If-Match` is absent** |
| 3 | `If-None-Match` | Uses weak comparison, with `304`/`412` rules depending on method |
| 4 | `If-Modified-Since` | For `GET`/`HEAD`; **ignored** if `If-None-Match` is present |
| 5 | `If-Range` | Evaluated separately with `Range` when range processing applies |

This is a **learning outline** of RFC 9110's order, not a guarantee that every precondition is evaluated for every request. Origin must also determine what the request outcome would be **without conditions**; an unauthorized request does not automatically turn into `412` merely because the client sent an old timestamp.

### 9.2. Invalid dates or requests lacking timing information

When an `If-Unmodified-Since` value **is not a valid HTTP-date**, the recipient must **ignore the field** per rules; do not automatically return `412` simply because the value failed to parse.

Invalid example:

```http
If-Unmodified-Since: yesterday
```

If the server wants to **require a precondition for writes**, the API needs an explicit policy and appropriate response when the required condition is missing/unmet, rather than relying on an invalid field to silently guard data.

## 10. Servers must check and write consistently, not check the date and write later

Even when `Last-Modified` timestamps **can distinguish two versions**, a server can still cause lost updates if checking and updating are not synchronized:

```text
T0: A reads Last-Modified = 09:00, evaluates condition -> holds.
T1: B reads Last-Modified = 09:00, evaluates condition -> holds.
T2: A writes "From A", changing state to new version.
T3: B writes "From B", relying on the check at T1.
Result: A's data is still overwritten.
```

**The solution lies in server and storage design.** Precondition verification and state updates must be structured consistently/atomically with respect to competing operations.

### 10.1. A pattern using compare-and-swap with an internal version

If a database has a version column and the API maps appropriate validators to that version, a conditional update can look like:

```sql
-- Conceptual example; :... parameters are passed by the data access layer
UPDATE guides
SET title = :new_title,
    version = version + 1,
    modified_at = :new_modified_at
WHERE id = :guide_id
  AND version = :expected_version;
```

If **one row** is affected, the version check and update happened within the same database operation. If **zero rows** are updated, the application must determine the appropriate cause: data changed, resource does not exist, or another condition. When the `If-Unmodified-Since` precondition truly fails, the server typically returns `412`.

**Do not treat the SQL above as a complete direct implementation of If-Unmodified-Since.** The server must ensure the protected state/version matches the HTTP-date condition of the selected representation. With one-second timestamps, comparing only a truncated `modified_at` does not detect two versions in the same second. **Stronger version/CAS** can be used as extra protection; for APIs with strict precision needs, design explicit strong ETags and `If-Match`.

### 10.2. Business protections are still needed

`If-Unmodified-Since` does not replace:

- **Authentication and authorization:** a client lacking write permission cannot bypass `403` merely with a matching timestamp.
- **Validation:** valid JSON types, valid data, length constraints, and state rules still need checking.
- **Transactions/locking:** multi-row or multi-system updates need appropriate consistency mechanisms.
- **Idempotency/retries:** retries after timeouts may require dedicated idempotency keys and reconciliation.

HTTP defines **precondition semantics**; it does not make the storage engine execute parallel operations properly on its own.

## 11. Distinguishing statuses 412, 428, 409, 204, and 304

| Status | Main meaning | Relationship to If-Unmodified-Since |
| --- | --- | --- |
| **`204 No Content`** | Operation succeeded, no response content sent | Can be returned after successful `PUT` when condition holds |
| **`200 OK`** | Request succeeded, may return resulting representation | Can be returned when appropriate operation succeeds |
| **`412 Precondition Failed`** | A precondition in the request failed | **Typical outcome when current timestamp is later than client's** |
| **`428 Precondition Required`** | Origin requires client to send a precondition per policy | Can be used when write request omits required condition |
| **`409 Conflict`** | Request conflicts with current resource state | Can be a business conflict even if time precondition holds |
| **`304 Not Modified`** | Revalidation of `GET`/`HEAD`; carries no response content | **Not** the typical outcome of a failed `If-Unmodified-Since` |
| **`401/403`** | Unauthenticated/unauthorized under relevant rules | Precondition does not grant access |
| **`404 Not Found`** | No current representation or server refuses to disclose | Not forced to `412` if request lacks valid outcome |

### 11.1. When the API requires the client to send a condition

An API enforcing a policy "every update request must carry an acceptable precondition" can return:

```http
HTTP/1.1 428 Precondition Required
Content-Length: 0

```

`428` is defined in **RFC 6585**. **`428` differs from `412`**: one relates to a **missing condition per policy**, while the other means a **condition was evaluated and failed**.

### 11.2. When the operation already applied but the response was lost

Suppose A sends `PUT`, the server saves successfully, yet TCP/QUIC disconnects before A receives the response. If A resends the old request, the old timestamp may no longer match and A receives `412`.

**`412` after a retry does not prove the initial write failed.** You must re-read state or use an appropriate reconciliation/idempotency mechanism. RFC 9110 also allows a **narrow exception** when origin verifies the requested effect **has already been applied** and can return a 2xx result under standard conditions; that does not allow clients to drop preconditions for unconditional retries.

## 12. Caching and content negotiation do not replace write conditions

### 12.1. Read revalidation differs from write updates

A cache might use:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

If the representation has not changed, the server can return `304 Not Modified` and the cache uses the appropriate stored response. The goal is **avoiding retransferring content**, not confirming write safety.

For a write operation:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 26

{"id":7,"title":"HTTP v2"}
```

The goal is **modifying state only if unmodified after the timestamp**. When the precondition fails, the typical result is `412` and no write is performed.

### 12.2. Vary and selected representation

Suppose the server supports:

```http
Vary: Accept, Accept-Language
```

Requests selecting Vietnamese JSON, English HTML, or a different content coding may receive **different selected representations**. One copy's `Last-Modified` timestamp is not automatically a validator for all variants.

Especially in write APIs, design preconditions scoped **accurately to the resource and application state being protected**; avoid letting clients use a timestamp from an unrelated response and accidentally pass or fail a condition.

### 12.3. Changes from unsafe methods and caching

When `PUT`, `PATCH`, or another unsafe method succeeds, related caches must evaluate **invalidation** rules per RFC 9111. Receiving `204` from a write does not automatically mean every browser/CDN along every hop immediately holds the new content unless proper cache rules are applied.

## 13. Same semantics across HTTP/1.1, HTTP/2, and HTTP/3

`If-Unmodified-Since` is part of HTTP semantics per RFC 9110. Its meaning does not change when systems switch protocol versions.

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method, target | Request line and `Host` | `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| `If-Unmodified-Since` | Field line with CRLF | `if-unmodified-since` field in HEADERS (HPACK) | Field in HEADERS (QPACK) |
| JSON request body | Message body per HTTP/1.1 framing | DATA frames on HTTP/2 stream | DATA frames on QUIC stream |
| Status `412` | Status line `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| Status `204` | Status line `HTTP/1.1 204 No Content` | `:status: 204` | `:status: 204` |
| HTTP-date resolution | **Seconds** | **Seconds** | **Seconds** |
| Lost-update/precondition meaning | RFC 9110 | **Preserved** | **Preserved** |

At the byte level, an HTTP/1.1 `PUT` request can be displayed as:

```text
PUT /guides/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT\r\n
Content-Type: application/json\r\n
Content-Length: 25\r\n
\r\n
{"id":7,"title":"From A"}
```

`\r\n` represents **two bytes, CR and LF**; the blank line ends the header section. Then come **25 bytes of body**, not "read until the next newline."

HTTP/2 and HTTP/3 do not transmit literal HTTP/1.1 text request lines. They represent control fields and content with HEADERS/DATA frames on streams, yet there are **no new statuses or new time-comparison rules** simply because QUIC is used.

## 14. Practice with curl

Commands use the **hypothetical** endpoint at `http://localhost:8080/guides/7`; run them only when a test server supports these conditional fields. Do not execute `PUT` on important data before confirming permissions and impact.

### 14.1. Step 1: inspect Last-Modified

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Find the `Last-Modified` response field and save the exact value. If the server does not provide this field, do not guess from your machine's current clock.

### 14.2. Step 2: conditional PUT by date

```bash
curl --http1.1 -i -v -X PUT \
  -H 'If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From A"}' \
  http://localhost:8080/guides/7
```

Replace the date with the actual `Last-Modified` read earlier. If the server has not updated the representation since that time, the request can succeed. If it has been updated, it typically returns `412`.

### 14.3. Step 3: simulate a conflict scenario

1. Open two terminals A and B, call `GET` in both, and record the **same Last-Modified timestamp**.
2. A sends `PUT` with that timestamp and content `From A`; check the status.
3. B sends `PUT` with the **old timestamp** and content `From B`.
4. If A changed Last-Modified to a **different second** and the server checks properly, B typically receives `412`.
5. Call a final `GET` to verify whether A's content was preserved.

**Testing warning:** If both writes happen within the **same second**, Last-Modified may fail to detect the contention. That is precisely the limitation to observe. Do not equate both A and B succeeding with your lost-update protection working properly.

On Windows PowerShell, use `curl.exe` and adjust JSON/header quoting for the shell. Never share logs containing `Authorization`, cookies, or tokens.

## 15. Java 11+: GET for date timestamp, PUT with If-Unmodified-Since

The program below reads `Last-Modified` from `GET`, then sends `PUT` with the date condition. It distinguishes **success**, **unsatisfied precondition**, and **other statuses**; it does not automatically drop the condition to retry.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class IfUnmodifiedSinceExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest get = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> original = client.send(
                get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (original.statusCode() != 200) {
            System.out.println("Read failed: HTTP " + original.statusCode());
            return;
        }

        String lastModified = original.headers()
                .firstValue("Last-Modified")
                .orElse(null);
        if (lastModified == null) {
            System.out.println("No Last-Modified; need another version guard.");
            return;
        }

        // This JSON snippet only fits the illustrative API.
        String json = "{\"id\":7,\"title\":\"From B\"}";
        HttpRequest put = HttpRequest.newBuilder(uri)
                .header("If-Unmodified-Since", lastModified)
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
                System.out.println("Stale data: reload and resolve conflict.");
                // Do not drop precondition and resend old request!
                break;
            case 428:
                System.out.println("Server requires an acceptable precondition.");
                break;
            case 409:
                System.out.println("Business/state conflict; inspect API response.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Demo limitations:** The client only sends the condition; the code does not guarantee the origin performs atomic check-and-write, and does not handle all media types, retries, caching, or conflict merging. If the API supplies strong ETags, consider `If-Match` for more accurate protection.

## 16. Debugging checklist and common pitfalls

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `PUT` returns `412` | Origin modified representation after client's known timestamp | Re-read `Last-Modified`/current representation, resolve conflict |
| `PUT` returns `204` yet someone else's changes are lost | Same second, or server does not check/write consistently | Compare one-second timestamp resolution, transactions, version/CAS |
| `If-Unmodified-Since: yesterday` does not block write | Value is not a valid HTTP-date so it was ignored | Use HTTP-date issued by origin |
| Client used local clock as timestamp | Client clock differs from origin | Keep exact `Last-Modified` from response |
| Client sent both `If-Match` and `If-Unmodified-Since` | Date condition is ignored | Check strong comparison result of `If-Match` |
| `GET` with `If-Modified-Since` returns `304` | That is revalidation, not a write | Distinguish the two conditional fields containing "Modified" |
| `PUT` missing precondition returns `428` | API mandates sending a condition | Read policy, use appropriate validator |
| Strong ETag available yet client uses only date | Skipping more accurate mechanism | Prefer `If-Match` when preventing lost updates |
| Different JSON/HTML copies mix timestamps | Wrong selected representation scope | Check `Vary`, `Accept`, and endpoint semantics |
| Timeout then retry with old timestamp receives `412` | First request may have succeeded | Re-read state, reconcile effect |
| API returns `409` despite unchanged date | Business conflict | Check validation and API contract |
| JSON body truncated at client | Framing/connection or stream reset | Check Content-Length, HTTP version, transport |
| `204` response has no JSON | This is a no-content status | Do not parse body as `null` or `{}` |

**Trace-reading sequence:** (1) method and target URI → (2) `Last-Modified` from previous read → (3) `If-Unmodified-Since` in write request → (4) current selected representation → (5) check whether higher-precedence `If-Match` is present → (6) compare timestamps → (7) determine whether server writes atomically → (8) read status and handle response/body per proper semantics.

## 17. Self-check exercises with answers

**Question 1.** Is `If-Unmodified-Since` a request field or a response field?

**Answer:** It is a **request field**. The client sends a condition based on a timestamp, typically taken from the **`Last-Modified` response field** of a previous read.

**Question 2.** Current Last-Modified is 09:00:00, and If-Unmodified-Since is 09:00:00. Does the condition hold?

**Answer:** **Holds**, under appropriate date comparison; the representation was not modified **after** that time. The equality case is accepted.

**Question 3.** Current Last-Modified is 09:04:00, and If-Unmodified-Since is 09:00:00. What does a `PUT` carrying that precondition typically receive?

**Answer:** The condition **fails**; typically **`412 Precondition Failed`**, without performing the update violating the condition.

**Question 4.** A client sends `If-Unmodified-Since: now`. Is that considered a valid timestamp?

**Answer:** **No.** `now` is not an HTTP-date; the recipient **ignores an invalid field** per RFC.

**Question 5.** Why should you not use the client machine's current clock instead of Last-Modified?

**Answer:** The client clock may drift from origin, and the current time **does not prove** when the representation was last modified.

**Question 6.** Why can two updates within the same second still cause a lost update when using time-based conditions?

**Answer:** HTTP-date has only **one-second resolution**; two different states can share the same Last-Modified, causing comparison not to detect the newer version.

**Question 7.** A client has both a strong ETag and Last-Modified. For updates requiring high precision, which should be used?

**Answer:** Usually prefer **`If-Match` with a strong ETag** properly managed by origin, combined with a consistent/atomic write mechanism.

**Question 8.** If a request has both `If-Match` and `If-Unmodified-Since`, which condition takes precedence?

**Answer:** **`If-Match`**; origin ignores `If-Unmodified-Since` per RFC 9110 precondition precedence.

**Question 9.** A client sends `GET` with `If-Modified-Since` and receives `304`. Is that equivalent to a `PUT` with `If-Unmodified-Since` getting `412`?

**Answer:** **No.** `304` belongs to `GET`/`HEAD` revalidation; `412` reports a failed precondition, typically used to block a write operation.

**Question 10.** An API returns `428` instead of `412` when a write request omits a condition. Where is the difference?

**Answer:** `428` indicates the server **requires a precondition** by policy; `412` means an evaluated precondition **failed**.

**Question 11.** If client B receives `412`, should it strip the conditional field and retry immediately?

**Answer:** **No.** It must re-read state, inspect the other user's changes, and resolve the conflict; stripping the condition can cause a lost update.

**Question 12.** A server has If-Unmodified-Since yet checks the timestamp and updates the database in two separate operations. What risk remains?

**Answer:** **Race condition**: another request can write between the check and the write, causing a lost update. Consistent transactions/CAS/versioning are required.

**Question 13.** Why should `204 No Content` after `PUT` not be parsed as JSON `null`?

**Answer:** Because status `204` **has no response content**; it does not transmit a `null` or `{}` JSON document.

**Question 14.** Can `Last-Modified` be used as a cache expiration date instead of `Cache-Control`?

**Answer:** No. `Last-Modified` is metadata/a validator about modification time; **freshness** is a separate concept per RFC 9111.

**Question 15.** Does moving requests from HTTP/1.1 to HTTP/3 make time comparison accurate to milliseconds?

**Answer:** No. Conditional fields retain HTTP-date semantics with **one-second resolution**; only how fields and content travel on streams changes.

**Question 16.** When a client retries after a timeout and receives `412`, is it certain the first write failed?

**Answer:** No. The first write may have succeeded while the response was lost. Re-read state or apply an appropriate reconciliation/idempotency mechanism.

## Key takeaways

- **`If-Unmodified-Since` checks that the selected representation has not been modified after the timestamp sent by the client**. When evaluated and failed, origin typically returns **`412 Precondition Failed`**.
- The field value is an **HTTP-date** (IMF-fixdate when sent), typically taken from `Last-Modified`. Do not use the local clock as a validator.
- In normal time comparison, when **Last-Modified is earlier than or equal to the timestamp**, the condition holds; when **later than the timestamp**, it fails.
- **One-second resolution, clock skew, and inconsistent metadata** can leave two different versions with the same Last-Modified. Thus, for important writes, **strong ETag + `If-Match`** is generally more reliable.
- If **`If-Match`** is present, origin **ignores `If-Unmodified-Since`**; conditions are not evaluated in an arbitrary convenient order.
- **The server must perform condition checking and data writing consistently/atomically.** HTTP does not supply transactions or resolve business conflicts by itself.
- **`412` differs from `428` (missing precondition per policy), `409` (business conflict), and `304` (cache revalidation)**.
- HTTP/1.1, HTTP/2, and HTTP/3 **preserve the same `If-Unmodified-Since` semantics**; changing framing and transport does not alter HTTP-date resolution.

### Authoritative references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8.2 on `Last-Modified`; **§13.1.4 on `If-Unmodified-Since`**; §13.1.1 on `If-Match`; §13.2 on precondition evaluation; §15.5.13 on `412`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Vary`, cache freshness, revalidation, and invalidation after unsafe methods.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, header section, CRLF, and Content-Length framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames and streams.

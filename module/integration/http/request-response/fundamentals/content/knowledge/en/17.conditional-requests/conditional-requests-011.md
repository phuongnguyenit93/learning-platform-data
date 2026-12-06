# Evaluation Order When Multiple Conditions Appear in the Same Request

A single HTTP request can simultaneously carry `If-Match`, `If-Unmodified-Since`, `If-None-Match`, `If-Modified-Since`, and `If-Range`. Can the origin server evaluate all fields and pick whichever result is convenient? **No.** HTTP defines a **precondition evaluation order** so independent clients, caches, and servers interpret a request consistently.

For example, a `GET` request sends both `If-None-Match` and `If-Modified-Since`. If the ETag shows the representation changed yet the timestamp has not reflected that change, **the ETag result is used**; the server must ignore `If-Modified-Since`. For a `PUT` request sending both `If-Match` and `If-Unmodified-Since`, **`If-Match` is evaluated first and the date condition is ignored**.

An even easier point to get wrong: **`If-Match` and `If-None-Match` are not mutually exclusive**. If a request contains both and `If-Match` **holds**, the server still evaluates `If-None-Match` in the next step. If `If-Match` **fails**, processing usually stops with `412 Precondition Failed`; you must not use `If-None-Match`'s result to "rescue" the request.

This lesson belongs to the **Conditional Requests** chapter of HTTP request–response fundamentals. We will move from URIs, methods, HTTP fields, statuses, and bodies to caching, byte ranges, and HTTP/1.1–HTTP/3 versions, then practice reading traces and handling requests in Java applications.

## 1. Goals and concepts to distinguish

After this lesson, you will be able to:

1. Explain **when** the server begins evaluating preconditions, including requests that would be rejected for other reasons.
2. Follow the **RFC 9110 §13.2.2 order** while understanding which conditions are ignored, which continue to be checked, and which halt processing.
3. Analyze requests with **two or more** simultaneous fields and predict `200`, `204`, `206`, `304`, `412`, or other statuses in context.
4. Distinguish **strong** and **weak ETag comparison**, as well as time validators and byte-range conditions.
5. Understand why write-time precondition checks must be paired with **atomic/consistent data updates**.
6. Experiment with `curl` and Java HttpClient while avoiding common pitfalls in caches, proxies, and content negotiation.

| Term | Meaning in this lesson |
| --- | --- |
| **Target resource** | Resource identified by the request target/URI |
| **Selected representation** | Representation chosen for the request, potentially depending on `Accept`, `Accept-Language`, `Accept-Encoding` |
| **Validator** | ETag or modification time used to validate a representation |
| **Precondition** | Request condition evaluated by the server before performing an operation |
| **Strong comparison** | ETag comparison requiring **both tags to be strong** and their opaque values identical |
| **Weak comparison** | ETag comparison permitting one/both tags to have `W/` when their opaque values are identical |
| **Stored response** | Response stored by a cache along with representation data and metadata |

**Do not confuse preconditions with permission checks.** Even if an ETag matches, the client must still be authenticated/authorized; JSON must still be valid; the backend must still satisfy business constraints.

## 2. Overview of the five key conditional fields

| Request field | What does it ask? | Comparison type | Common scenario |
| --- | --- | --- | --- |
| `If-Match` | Does the current representation **still match** the validator I know? | **Strong ETag** or `*` existence check | `PUT`/`PATCH` preventing lost updates |
| `If-Unmodified-Since` | Has the current representation **not been modified after** this time? | HTTP-date | Updating when only a timestamp exists |
| `If-None-Match` | Does the current representation **not match** the known tags? | **Weak ETag** or `*` | Conditional `GET`; create-if-absent |
| `If-Modified-Since` | Has the representation **been modified after** this time? | HTTP-date | Conditional `GET`/`HEAD` receiving `304` if unchanged |
| `If-Range` | Can `Range` be applied on the **exact version**? | Appropriate strong validator | Resuming byte ranges |

A few response fields with similar names **are not preconditions**:

- `ETag` sent by origin is a **response validator**; the client places it into `If-Match` or `If-None-Match` in another request.
- `Last-Modified` is metadata on representation modification time; `Date` is message generation time, **not** a request condition field.
- `Range` specifies the byte span desired. `Range` itself is not a request to "update only if the version is still fresh."

## 3. Step zero: evaluate normal request handling before preconditions

Under RFC 9110, a recipient must perform **normal checks** before evaluating preconditions, and only evaluate preconditions **immediately prior to performing the method's action**. If an unconditional request would return a status **other than `2xx` or `412`**, origin **must ignore preconditions** per RFC 9110 rules.

This is crucial when debugging:

```http
PUT /private/guides/7 HTTP/1.1
Host: api.example.test
If-Match: "old-v1"
Content-Type: application/json
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Suppose the client **lacks permission to edit the resource**. If normal request processing results in `403 Forbidden`, sending a stale ETag does not force the server to return `412`; the server **must not use preconditions to bypass permission checks**.

| Outcome without preconditions | Interpretation |
| --- | --- |
| Request is valid, authorized, and can succeed with `2xx` | Proceed to evaluate preconditions in order |
| Request would be denied with `401`/`403` | Do not replace authentication/authorization errors with arbitrary ETag results |
| Target not found and normal response is `404` | Do not force to `412` just because `If-Match: *` is present |
| Request has media-type/syntax issues, normal response is `400`/`415` | Handle normal errors per HTTP semantics |
| Origin policy requires preconditions and request fails to comply | May use `428 Precondition Required` per RFC 6585; **not a validator comparison branch in RFC 9110's algorithm** |

**Preconditions are not a method for probing unauthorized resources.** A compliant server must also avoid leaking state or validators via status differences prior to permission checks.

## 4. Official order: quick reference table for RFC 9110 §13.2.2

After passing necessary checks, read in this exact order:

| Step | When evaluated? | If condition **holds** | If condition **fails** |
| --- | --- | --- | --- |
| **1. `If-Match`** | Recipient is **origin server** and field is present | Proceed to step 3 | Typically **`412 Precondition Failed`**; exception exists when requested effect was already applied |
| **2. `If-Unmodified-Since`** | Origin server, **no `If-Match`**, and field present/applicable | Proceed to step 3 | Typically **`412`**, with the same kind of exception |
| **3. `If-None-Match`** | Field is present and applicable | Proceed to step 5 | If `GET`/`HEAD`: **`304 Not Modified`**; other methods: **`412`** |
| **4. `If-Modified-Since`** | Method `GET`/`HEAD`, **no `If-None-Match`**, field present/applicable | Proceed to step 5 | **`304 Not Modified`** |
| **5. `If-Range` with `Range`** | `GET` has `Range` and `If-Range` is applicable | Process `Range` | **Ignore `Range`**, process normal `GET` |
| **6. Finish** | Relevant conditions held or were properly ignored | Proceed to process method, content/range, and return appropriate status | — |

Steps 1 and 2 are phrased by the RFC for the case where the **recipient is the origin server**. Caches/intermediaries must distinguish their role, performing caching and forwarding per standard rather than arbitrarily acting as origin to perform updates.

### 4.1. "Proceed to step 3" does not mean skipping If-None-Match

If `If-Match` **is present**, step 2 (`If-Unmodified-Since`) does not apply. **Yet step 3 (`If-None-Match`) can still be evaluated** if that field is present.

Similarly, when `If-None-Match` is present, step 4 (`If-Modified-Since`) is ignored. That **does not** mean step 1 or step 2 could not have been evaluated earlier.

### 4.2. Evaluation flowchart

```mermaid
flowchart TD
    A["Receive request and check normal handling"] --> B{"Without preconditions, is status 2xx or 412?"}
    B -->|"No"| C["Ignore preconditions, use normal outcome"]
    B -->|"Yes"| D{"Origin has If-Match?"}
    D -->|"Yes"| E{"Strong comparison holds?"}
    E -->|"No"| F["412 (or already-applied exception)"]
    E -->|"Yes"| G{"Has If-None-Match?"}
    D -->|"No"| H{"Origin has applicable If-Unmodified-Since?"}
    H -->|"Yes"| I{"Unmodified since timestamp?"}
    I -->|"No"| F
    I -->|"Yes"| G
    H -->|"No"| G
    G -->|"Yes"| J{"If-None-Match holds?"}
    J -->|"No"| K{"Method GET or HEAD?"}
    K -->|"Yes"| L["304 Not Modified"]
    K -->|"No"| F
    J -->|"Yes"| M{"GET/HEAD has If-Modified-Since and no If-None-Match?"}
    G -->|"No"| M
    M -->|"Yes"| N{"Modified after timestamp?"}
    N -->|"No"| L
    N -->|"Yes"| O{"GET has Range + If-Range?"}
    M -->|"No"| O
    O -->|"Yes"| P{"If-Range matches?"}
    P -->|"Yes"| Q["Process Range: possibly 206 or 416"]
    P -->|"No"| R["Ignore Range; process full GET"]
    O -->|"No"| S["Process method normally"]
```

The diagram simplifies invalid-field conditions, caching cases, and other HTTP branches. **The authoritative rule is the RFC 9110 table/order**, not node arrangement in the diagram.

## 5. Step 1: If-Match is evaluated first — strong comparison

`If-Match` lets the client ask origin to execute the operation only when the **current selected representation strongly matches** a known validator.

Example initial read:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "guide-7-v3"
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Body `{"id":7,"title":"HTTP"}` is **23 ASCII bytes**. The client stores the ETag **verbatim**, including double quotes.

### 5.1. Request with both If-Match and If-Unmodified-Since

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-Unmodified-Since: Tue, 10 Nov 2026 10:30:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

Suppose the current ETag is `"guide-7-v4"`. Even though the date timestamp appears to allow writing, `If-Match` **does not strongly match**. Origin typically returns:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**You must not** skip If-Match and check the date, because **If-Unmodified-Since is ignored when If-Match is present**. The strong condition takes precedence.

### 5.2. What if If-Match holds?

If the current ETag is `"guide-7-v3"`, step 1 holds; origin moves to **step 3**, ignoring `If-Unmodified-Since`. If the request has no `If-None-Match`, it can then process `PUT` normally.

A typical success response:

```http
HTTP/1.1 204 No Content

```

`204` **has no response content**; HTTP/1.1 does not send `Content-Length` in a `204` response. If the API returns `200` with a replacement body, read and verify framing/content per the actual response.

### 5.3. Strong and weak ETags

| Current ETag | Tag in `If-Match` | Strong comparison |
| --- | --- | --- |
| `"v3"` | `"v3"` | **Match** |
| `"v3"` | `"v4"` | No match |
| `W/"v3"` | `"v3"` | No match |
| `"v3"` | `W/"v3"` | No match |
| `W/"v3"` | `W/"v3"` | No match |
| `"V3"` | `"v3"` | No match |

Strong comparison requires **both tags to be strong** and their opaque values identical, case-sensitively. **Do not strip `W/`** yourself to upgrade a weak validator.

With `If-Match: "v2", "v3"`, **one** strongly matching tag suffices. With `If-Match: *`, the condition checks that **a current representation exists**, without protecting a specific version.

## 6. Step 2: If-Unmodified-Since is used only when If-Match is absent

Clients sometimes lack an ETag yet receive `Last-Modified` from origin:

```http
HTTP/1.1 200 OK
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 23

{"id":7,"title":"HTTP"}
```

The client sends an update request:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Suppose current Last-Modified is `10:04:00 GMT`: the representation changed **after** the time the client knew, so the precondition **fails**; the response is typically **`412`**.

| Current Last-Modified | If-Unmodified-Since | Condition |
| --- | --- | --- |
| `09:59:00 GMT` | `10:00:00 GMT` | **Holds** |
| `10:00:00 GMT` | `10:00:00 GMT` | **Holds** (equal to timestamp) |
| `10:00:01 GMT` | `10:00:00 GMT` | **Fails** |
| `10:04:00 GMT` | `10:00:00 GMT` | **Fails** |

Remember the simple rule: **not modified after timestamp** means the last time is **earlier than or equal to the request timestamp**. The table assumes a valid field and a resource state eligible for precondition evaluation.

### 6.1. Limitation of time validators

HTTP-date uses **one-second** resolution. Two edits at `10:00:00.100` and `10:00:00.800` can both be emitted as:

```http
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
```

If comparing only rounded one-second timestamps, origin may **fail to detect that the version changed**. Clock skew across nodes or unsynchronized metadata raises the risk further. When high-precision lost-update prevention is required, **strong ETag + If-Match** is usually more suitable.

### 6.2. Invalid time field case

```http
If-Unmodified-Since: yesterday
```

`yesterday` is not a valid HTTP-date; origin **ignores the field** per rules. Do not treat it as a rejecting timestamp and do not automatically turn it into `412`. If the API mandates preconditions, that policy must be designed independently of invalid HTTP fields.

**Important:** When `If-Match` is present, `If-Unmodified-Since` is ignored, **even when `If-Match` holds**. Do not evaluate both simultaneously as two independent checks.

## 7. Step 3: If-None-Match and 304 vs. 412 depending on method

`If-None-Match` requires the selected representation **not to match** the entity tag list under **weak comparison**.

```http
If-None-Match: "guide-7-v3"
```

Weak comparison only requires matching opaque tags, regardless of `W/`:

| Current ETag | Tag in If-None-Match | Weak comparison |
| --- | --- | --- |
| `"v3"` | `"v3"` | **Match** |
| `W/"v3"` | `"v3"` | **Match** |
| `"v3"` | `W/"v3"` | **Match** |
| `W/"v3"` | `W/"v3"` | **Match** |
| `"v4"` | `"v3"` | No match |
| `"V3"` | `"v3"` | No match |

If **at least one** entity tag in the list matches, the "none match" condition **fails**.

### 7.1. Same validator, different method yields different status

**GET** with stored ETag:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-None-Match: "guide-7-v3"

```

If current ETag is still `"guide-7-v3"` and the request is eligible, origin typically returns:

```http
HTTP/1.1 304 Not Modified
ETag: "guide-7-v3"

```

**`304` carries no response content**; the cache/client reuses the matching stored representation.

Yet a **PUT** with an unsatisfied "none match" condition:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-None-Match: "guide-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

typically receives **`412 Precondition Failed`**, not `304`. `304` belongs to conditional `GET`/`HEAD`.

### 7.2. The asterisk token is not a literal ETag

- `If-None-Match: *` **holds** when **no current representation exists**. Useful for `PUT` creating a resource without overwriting an existing one.
- `If-Match: *` **holds** when **a current representation exists**. It does not bind a specific version.

Do not confuse `*` with the literal string `"*"` inside an ETag. When the target does not exist, the normal response might be `404` or another status; the normal request check step still takes priority as in section 3.

## 8. Step 4: If-Modified-Since is ignored when If-None-Match is present

Suppose the server previously returned:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 10:05:00 GMT
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
ETag: "guide-7-v3"
Content-Type: application/json
Content-Length: 23

{"id":7,"title":"HTTP"}
```

The client later sends:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-None-Match: "guide-7-v3"
If-Modified-Since: Tue, 10 Nov 2026 10:00:00 GMT

```

**Rule:** When `If-None-Match` is present, the recipient **must ignore `If-Modified-Since`**. The date condition must not be used to override the ETag result.

### 8.1. Two scenarios that can cause confusion

| Current ETag | Current Last-Modified | Client sends | Outcome on `GET` |
| --- | --- | --- | --- |
| `"guide-7-v3"` | `10:00:00 GMT` | INM v3 + IMS 09:00 | **`304`** because `If-None-Match` matched; IMS is ignored |
| `"guide-7-v4"` | `10:00:00 GMT` | INM v3 + IMS 10:00 | **Must not return `304` merely because of IMS**; ETag mismatched so `GET` processes normally, possibly `200` |

In the table, INM = `If-None-Match` and IMS = `If-Modified-Since`.

The second scenario can happen when content changes multiple times within one second, causing `Last-Modified` timestamps to collide. That is why ETag precedence has practical value, not an arbitrary order.

### 8.2. When only If-Modified-Since is present

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-Modified-Since: Tue, 10 Nov 2026 10:00:00 GMT

```

With current Last-Modified **earlier than or equal to** the timestamp and appropriate conditions, the typical result is **`304`**. If current Last-Modified is **after** the timestamp, the request is processed as a normal `GET`, possibly returning **`200` and new content**.

`If-Modified-Since` is used only for `GET`/`HEAD` when applicable, not as a `PUT` condition. Values that are not valid HTTP-dates must be ignored per rules.

## 9. Tricky case: both If-Match and If-None-Match present

Many guides say "If-Match takes precedence over If-None-Match," leading learners to mistakenly think **if If-Match is present, If-None-Match is never evaluated**. **That is wrong.**

In reality:

1. Origin evaluates `If-Match` first.
2. **If it fails**, the typical outcome is **`412`**, without evaluating the remaining conditions.
3. **If it holds**, origin moves to step 3 and **evaluates `If-None-Match` if that field is present**.

### 9.1. GET with both conditions naming the same ETag

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-None-Match: "guide-7-v3"

```

Suppose current strong ETag = `"guide-7-v3"`:

- `If-Match` **strongly matches** → proceed.
- `If-None-Match` uses weak comparison and **matches** → the "none match" condition **fails**.
- Because the method is `GET`, the typical response is **`304 Not Modified`**, with no content.

If current strong ETag = `"guide-7-v4"`:

- `If-Match: "guide-7-v3"` **fails** immediately at step 1.
- The typical response is **`412 Precondition Failed`**; **do not** fall through to `If-None-Match` just because it might hold.

### 9.2. PUT with the same two conditions

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-None-Match: "guide-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

With current strong ETag = `"guide-7-v3"`:

1. `If-Match` holds.
2. `If-None-Match` fails because the tag matches.
3. The method is `PUT`, so it typically returns **`412`** and performs no update.

These two conditions are **not syntactically conflicting**, yet with the same specific tag, they can prevent the request from ever achieving its business goal. **Do not deliberately send both just to "be extra safe."** Choose the field matching your intent: `If-Match` to edit an exact version, `If-None-Match: *` to create only if absent.

### 9.3. Truth table for the same strong tag

Suppose both fields contain `"v3"`:

| Current ETag | `If-Match` step 1 | `If-None-Match` step 3 | Typical `GET` response | Typical `PUT` response |
| --- | --- | --- | --- | --- |
| `"v3"` | **Holds** | **Fails** | **`304`** | **`412`** |
| `"v4"` | **Fails** | **Not evaluated** | **`412`** | **`412`** |

The table assumes the target and request are otherwise eligible for processing, with no auth or state errors overriding.

## 10. Step 5: If-Range is evaluated after other conditions

`Range` and `If-Range` solve a different problem: **fetch a partial representation only if it is still the version the client already knows**.

Suppose resource `/files/demo.txt` has **10 ASCII bytes**:

```text
HelloWorld
```

The client wants the first 5 bytes:

```http
GET /files/demo.txt HTTP/1.1
Host: files.example.test
Range: bytes=0-4
If-Range: "file-v3"

```

Suppose `"file-v3"` is a valid **strong ETag** and the current selected representation still matches:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
ETag: "file-v3"
Content-Range: bytes 0-4/10
Content-Length: 5

Hello
```

`Hello` is **5 bytes** out of a full representation of **10 bytes**. If `If-Range` **does not match**, origin **ignores `Range`** and processes a full `GET`, typically returning:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
ETag: "file-v4"
Content-Length: 10

HelloWorld
```

**Do not return `412` solely because `If-Range` did not match.** `Range` is ignored to prevent the client from stitching bytes of two different versions. If the range is valid yet out of bounds for the data, `416 Range Not Satisfiable` can occur per `Range` rules.

### 10.1. What if If-Match or If-None-Match is also present?

```http
GET /files/demo.txt HTTP/1.1
Host: files.example.test
If-Match: "old-file"
Range: bytes=0-4
If-Range: "file-v3"

```

If the current ETag differs from `"old-file"`, `If-Match` fails **before** `If-Range` is considered. The typical result is **`412`**; do not return `206` merely because `If-Range` could match.

If earlier preconditions lead to **`304`**, processing also stops; do not extract a byte range and send `206` instead of `304`.

**Note:** Clients **must not use a weak ETag (`W/"..."`) in `If-Range`**. When using an HTTP-date, the client may use it only when there is a basis to treat that date validator as **strong** per RFC. Without such a basis, use an appropriate strong ETag or download in full.

## 11. Conditional HEAD, empty bodies, and status codes

`HEAD` shares `GET`'s metadata-request semantics, yet its response **has no content**. It can be evaluated with `If-None-Match` or `If-Modified-Since`; an unsatisfied precondition can lead to `304`.

These responses **are not equivalent**:

| Status / situation | Has response content? | Meaning |
| --- | --- | --- |
| **`304 Not Modified`** | **No** | Conditional `GET`/`HEAD` needs no representation retransmission; cache may use matching copy |
| **`204 No Content`** | **No** | Operation succeeded without sending content |
| **`200 OK` with `Content-Length: 0`** | **0-byte** body | A normal `200` response whose content length is 0 |
| **`412 Precondition Failed`** | May or may not | Precondition failed; response may explain the error |
| **`428 Precondition Required`** | May or may not | API requires a conditional request per policy |
| **`206 Partial Content`** | Usually partial representation | Returns content per `Range` when appropriate |

A `304` can carry metadata fields, yet **has no response body**. If `Content-Length` appears on `304` where permitted by the RFC, it describes the length of content in the corresponding `200 GET` response, **not body bytes transmitted in `304`**.

**Do not treat "no JSON seen" as sufficient proof that the status is `304` or `412`.** Read the actual status line or `:status` along with fields and framing.

## 12. 412, 428, 409, and errors prior to preconditions

| Status | When typically seen? | What must not be inferred |
| --- | --- | --- |
| **`412 Precondition Failed`** | An evaluated condition failed | Does not by itself prove client lacks permission or body is bad |
| **`428 Precondition Required`** | Origin requires a precondition per policy and request failed to comply | Does not by itself prove the validator is stale |
| **`409 Conflict`** | Business/resource state conflict | Does not mean `If-Match` failed |
| **`401/403`** | Authentication/authorization failed | Must not be turned into `412` just because ETag is wrong |
| **`404 Not Found`** | Resource not found/not disclosed | Not every `If-Match: *` request must yield `412` |
| **`400/415`** | Request syntax/media type problem | Do not try to fix by changing validators |
| **Network error/timeout** | No complete HTTP response received | Do not conclude the operation definitely did not happen |

**`428` is not a step in the ordered evaluation of section 4.** It reflects an **origin policy** requiring clients to send conditional requests. RFC 6585 also mandates that **`428` responses MUST NOT be stored by caches**, regardless of other cache directives.

### 12.1. Example of 428 when missing a precondition

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

If the API mandates strong `If-Match`, it can return:

```http
HTTP/1.1 428 Precondition Required
Cache-Control: no-store
Content-Length: 0

```

The remedy is to **fetch the validator** and send a compliant request per the API contract, not to change URLs via redirect mechanics.

### 12.2. Example of 409 even when ETag matched

A client sends `PUT` with a valid `If-Match`, yet the API forbids transitioning a document from `published` to `draft`. If that is a business state conflict, the server can return **`409 Conflict`** per the API contract, even though the ETag precondition held.

**Do not lump all write errors into `412`.** HTTP preconditions are one condition layer; business rules and security are separate layers.

## 13. Caches, proxies, and selecting the selected representation

### 13.1. Same URI does not guarantee same representation

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v3"
Content-Length: 16

{"title":"HTTP"}
```

A request with `Accept-Language: en` or `Accept: text/html` can select a different representation with a different ETag. Origin evaluates preconditions against the **appropriate selected representation**, not arbitrarily borrowing an ETag from another variant.

`Vary` is metadata informing caches which request fields affect **stored response selection**. It does not replace ETag comparison, yet is vital when a cache holds multiple copies for the same URI.

### 13.2. Caches can sit between client and origin

A client sends `GET` with `If-None-Match` to a cache. The cache may serve a fresh stored response, or forward a conditional request to origin to revalidate per RFC 9111. When origin returns `304`, the cache can update the stored response and serve valid stored content.

However, a cache/intermediary **must not arbitrarily impersonate origin** to evaluate `If-Match`/`If-Unmodified-Since` on write requests as if it held authoritative source state. Distinguish **origin HTTP semantics**, **caching**, and **forwarding**.

### 13.3. Strong/weak ETags and content coding

A gzip representation and an identity representation can have **byte-different representation data**. The server must manage strong validators properly; two different byte sequences must not be treated as strong-equal merely because they decompress to the same JSON.

For caches, `Vary: Accept-Encoding` helps select the right stored copy. For updating clients, obtain and use validators matching the exact **selected representation and resource scope** required by the API.

**Never use ETags as authentication tokens, client-incremented version numbers, or globally unique Internet IDs.**

## 14. On updates, check and write operations must be atomic

Even the right precondition order **cannot prevent lost updates** if the server executes:

```text
A reads current ETag v3, If-Match v3 -> holds.
B reads current ETag v3, If-Match v3 -> holds.
A writes data and updates version to v4.
B writes data and updates version to v5.
Result: A's change is overwritten.
```

The bug here is a **race condition between the check and the write**. HTTP defines conditions, not database transactions.

### 14.1. CAS/optimistic locking pattern in SQL

```sql
-- :... are parameters passed by the application via prepared statements.
UPDATE guides
SET title = :new_title,
    version = version + 1
WHERE id = :guide_id
  AND version = :expected_version;
```

If the update affects **one row**, the version matched at write time. If **0 rows**, the backend must determine whether the version is no longer right or the resource does not exist. When `If-Match` is evaluated as failing, the typical response is **`412`**.

**Do not sloppily map** all ETag values to the same internal version. Strong ETags must accurately reflect representation data; variants and content codings may require appropriate validator management.

### 14.2. Caution with multiple conditions

Semantically, origin must evaluate **every effective precondition after applying precedence** before performing a write. For instance, if `If-Match` holds yet `If-None-Match` fails on `PUT`, **no write may happen**.

If the server splits condition handling into multiple independent steps, ensure no competing operation can interleave between evaluation and state application. Transactions, CAS, locks, or equivalent atomic mechanisms must protect the full business scope.

### 14.3. Readable pseudocode, not a replacement for the RFC

```text
handle(request):
    normalResult = validateMethodTargetAuthMediaTypeBusinessBasics(request)
    if normalResult would not be 2xx or 412:
        return normalResult  // preconditions do not override normal errors

    state = loadSelectedRepresentationStateConsistently()

    if origin and If-Match present:
        if not strongMatch(state.etag, request.IfMatch):
            return 412  // except RFC already-applied exception
        // If-Unmodified-Since is ignored
    else if origin and If-Unmodified-Since applicable:
        if state.modifiedAfter(request.IfUnmodifiedSince):
            return 412

    if If-None-Match applicable:
        if weakMatchOrWildcardMakesConditionFalse(state, request):
            return request.method in [GET, HEAD] ? 304 : 412
        // If-Modified-Since is ignored
    else if request.method in [GET, HEAD] and If-Modified-Since applicable:
        if not state.modifiedAfter(request.IfModifiedSince):
            return 304

    if request.method == GET and Range and If-Range applicable:
        if ifRangeMatchesStrongly(state, request.IfRange):
            return processRangeAccordingToHTTP()
        else:
            return processGETIgnoringRange()

    return performMethodAtomicallyWhenWriting()
```

This is **illustrative pseudocode**: it omits full syntax rules, missing-validator cases, repeated-success exceptions, caching aspects, and byte-range parsing. Always take **RFC 9110 §13.2.2** as the standard for actual evaluation order.

## 15. Retries, timeouts, and the exception when an operation was already applied

Suppose a client sends `PUT` with `If-Match: "v3"`. The server writes successfully and changes the ETag to v4, yet **the response is lost due to a dropped connection**. The client retries the same request with tag v3 and may receive `412`.

**`412` after a retry does not prove the first write failed.** It may have written successfully, or another client may have updated it. The client needs to reload state, reconcile effects, or use an appropriate idempotency mechanism.

RFC 9110 allows a **narrow** exception for `If-Match`/`If-Unmodified-Since`: origin can reply **2xx** when it verifies that the requested state change **has already been applied** and the final state matches. Sending validators in that case is also restricted by the standard. Do not abuse this exception to bypass arbitrary stale preconditions.

**Do not strip `If-Match` and resend `PUT`.** Doing so can turn a detected conflict into a lost update.

## 16. HTTP/1.1, HTTP/2, and HTTP/3: same order, different transport

Conditional fields and evaluation order belong to **HTTP Semantics (RFC 9110)**. Protocol versions change only how messages are represented and transmitted. Using HTTP/2 multiplexing or HTTP/3 over QUIC **does not** alter precedence among `If-Match`, `If-Unmodified-Since`, `If-None-Match`, `If-Modified-Since`, and `If-Range`.

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method and target | Request line and `Host` | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| Conditional request fields | Field lines, e.g., `If-Match: "v3"` | HEADERS block (HPACK), field names lowercase | HEADERS block (QPACK), field names lowercase |
| JSON request body | Per HTTP/1.1 message framing | DATA frames on stream | DATA frames on QUIC request stream |
| Response status | `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| `304` response | No response content | No response content | No response content |
| Precondition order | Per RFC 9110 | **Unchanged** | **Unchanged** |

Symbolic illustration on an HTTP/1.1 wire:

```text
PUT /guides/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Match: "guide-7-v3"\r\n
Content-Type: application/json\r\n
Content-Length: 25\r\n
\r\n
{"id":7,"title":"From A"}
```

Each `\r\n` represents **two bytes, CR and LF**, not literal printed characters. The blank line ends the header section; after it is a **25-ASCII-byte** body. `If-Match` does not determine body length; `Content-Length`/framing rules govern message reading in this example.

For HTTP/2 or HTTP/3, a **logical** representation (not wire-format bytes) is:

```text
REQUEST HEADERS:
  :method: PUT
  :scheme: https
  :authority: api.example.test
  :path: /guides/7
  if-match: "guide-7-v3"
  content-type: application/json
  content-length: 25
REQUEST DATA:
  {"id":7,"title":"From A"}

RESPONSE HEADERS:
  :status: 412
  content-length: 0
```

If you encounter a stream reset, timeout, or missing body bytes, first separate **transport/framing errors** from **HTTP response statuses 412/304**. Do not infer `412` from a dropped connection; there must be an actual status in the response.

## 17. Practice with curl: observing which condition wins

Illustrative commands target a **test origin** at `http://localhost:8080`. Results are meaningful only when the server supports validators, conditional requests, and the corresponding statuses. Do not run `PUT` against real resources you are not authorized to modify.

### 16.1. Getting an ETag from GET

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Record the ETag and Last-Modified **actually returned by the server**, without inventing a version. In the next examples, assume the current ETag is `"guide-7-v3"`.

### 16.2. GET sending both If-None-Match and If-Modified-Since

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "guide-7-v3"' \
  -H 'If-Modified-Since: Tue, 10 Nov 2026 10:00:00 GMT' \
  http://localhost:8080/guides/7
```

If the ETag matches and the request is eligible, the server can return **`304`** due to `If-None-Match`; **`If-Modified-Since` is ignored**.

Replace the ETag with a different tag while keeping the old date: when the tag does not match, the server processes `GET` normally. You must not expect the date timestamp to force `304`.

### 16.3. GET intentionally sending If-Match and If-None-Match with the same tag

```bash
curl --http1.1 -i \
  -H 'If-Match: "guide-7-v3"' \
  -H 'If-None-Match: "guide-7-v3"' \
  http://localhost:8080/guides/7
```

If current ETag is indeed v3: `If-Match` holds, `If-None-Match` fails → typically receives **`304`**. If current ETag is already v4: `If-Match` fails first → typically receives **`412`**.

### 16.4. PUT with If-Match and If-Unmodified-Since

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-v3"' \
  -H 'If-Unmodified-Since: Tue, 10 Nov 2026 10:30:00 GMT' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From A"}' \
  http://localhost:8080/guides/7
```

If the ETag is stale, the typical outcome is **`412`**, even though the date timestamp has not been exceeded; the date is **ignored** when `If-Match` is present.

**Shell:** Examples use Bash syntax. In Windows PowerShell, call `curl.exe` and adjust JSON quoting. Do not share traces containing `Authorization`, cookies, tokens, or sensitive data.

## 18. Java 11+: illustrating a client sending multiple conditions

The following code reads an initial response to obtain ETag and Last-Modified, then performs a **conditional GET** carrying both `If-None-Match` and `If-Modified-Since`. Upon receiving `304`, it **does not read the body as new JSON** and uses the retained copy instead.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class MultiplePreconditionsExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest initialRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<String> initial = client.send(
                initialRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
        if (initial.statusCode() != 200) {
            System.out.println("GET failed: HTTP " + initial.statusCode());
            return;
        }

        String storedBody = initial.body();
        String etag = initial.headers().firstValue("ETag").orElse(null);
        String lastModified = initial.headers()
                .firstValue("Last-Modified").orElse(null);

        if (etag == null) {
            System.out.println("No ETag; cannot demonstrate ETag precedence.");
            return;
        }

        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("If-None-Match", etag);
        if (lastModified != null) {
            // When ETag is in the request, the server must ignore this date condition.
            builder.header("If-Modified-Since", lastModified);
        }
        HttpRequest revalidate = builder.GET().build();

        HttpResponse<String> result = client.send(
                revalidate,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        switch (result.statusCode()) {
            case 304:
                System.out.println("304: use stored representation:");
                System.out.println(storedBody);
                break;
            case 200:
                System.out.println("200: new representation:");
                System.out.println(result.body());
                break;
            case 412:
                System.out.println("412: check other active preconditions.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Limitations:** These are two illustrative requests, **not a complete HTTP cache**. A real cache must apply `Vary`, `Cache-Control`, `Age`, `304` response fields, and stored-response selection rules per RFC 9111. Nor does the program implement a transactional origin for write requests.

### 18.1. Java PUT snippet (no auto-retry on 412)

```java
String json = "{\"id\":7,\"title\":\"From A\"}";
HttpRequest put = HttpRequest.newBuilder(uri)
        .header("If-Match", etag)  // Requires strong ETag issued by origin
        .header("Content-Type", "application/json")
        .PUT(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

HttpResponse<String> writeResult = client.send(
        put, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

if (writeResult.statusCode() == 412) {
    System.out.println("Reload, compare versions, resolve conflict.");
} else if (writeResult.statusCode() == 428) {
    System.out.println("Follow origin precondition policy.");
}
```

This is a **snippet continuing a Java context that already has `client`, `uri`, and `etag` variables**; it is not a standalone class. Before using in an application, confirm `etag` **is not a weak ETag**, the API accepts updates, and the backend executes consistent compare-and-write.

## 19. Diagnostic table when multiple preconditions give surprising results

| Symptom | Cause to consider | What to check |
| --- | --- | --- |
| `If-Match` fails while `If-None-Match` would hold, still gets `412` | `If-Match` failed **first** | Compare current strong ETag |
| `If-Match` holds and `If-None-Match` has same tag, GET gets `304` | Server proceeded to evaluate `If-None-Match` at step 3 | Do not confuse "higher precedence" with "skip all later conditions" |
| `PUT` with both fields sharing same tag gets `412` | `If-Match` held, `If-None-Match` failed | Do not send two conflicting-intent fields |
| `If-Unmodified-Since` permits yet stale `If-Match` yields `412` | Date field is ignored when `If-Match` is present | Check precondition evaluation order |
| `If-Modified-Since` says unchanged, GET still gets `200` | `If-None-Match` had a different tag | ETag takes precedence; date is ignored |
| `GET + Range + If-Range` returns full `200` body | `If-Range` mismatched or `Range` was ignored | Check strong validator and `Range` |
| `GET + Range` returns `412` | Another precondition failed before `If-Range` | Check `If-Match`/`If-Unmodified-Since`/`If-None-Match` |
| `PUT` with stale `If-Match` returns `403` instead of `412` | Request denied on permissions first | Check authentication/authorization |
| `PUT` omitting fields returns `428` | Origin policy requires preconditions | Fetch validator, send proper conditional request |
| `GET` gets `304` yet UI has no data | Cache lost stored body | Fetch full representation; `304` has no body |
| Two `If-Match` requests both win and overwrite | Server check and write are non-atomic | Use transactions/CAS/versioning |
| HTTP/2 stream reset mistaken for `412` | Confusing transport error with HTTP status | Check whether `:status: 412` actually arrived |
| gzip ETag differs from identity | Selected representation differs in bytes | Check `Vary` and `Content-Encoding` |
| Retry after timeout receives `412` | Previous attempt may have succeeded | Re-read/reconcile before retrying |

**Trace-reading sequence:** Identify method/URI → check normal request outcome → select representation → apply `If-Match` → `If-Unmodified-Since` if eligible → `If-None-Match` → `If-Modified-Since` if eligible → `If-Range`/`Range` if applicable → status, body, cache/transport.

## 20. Self-check exercises with answers

**Question 1.** Should a server evaluate `If-Match` before checking access permissions?

**Answer:** Not in a way that bypasses normal checks. RFC 9110 requires evaluating normal request handling first; if an unconditional request would produce an error like `403`, it must not be forced to `412` just because the validator is stale.

**Question 2.** Both `If-Match` and `If-Unmodified-Since` are present. Which field is used?

**Answer:** **`If-Match`** is evaluated; `If-Unmodified-Since` **is ignored**, whether `If-Match` holds or fails.

**Question 3.** Both `If-None-Match` and `If-Modified-Since` are present. Can origin use the date timestamp to alter the ETag result?

**Answer:** **No.** `If-Modified-Since` is ignored when `If-None-Match` is present.

**Question 4.** `GET` sends `If-Match: "v3"` and `If-None-Match: "v3"`; current strong ETag is `"v3"`. Typical result?

**Answer:** **`304 Not Modified`**: `If-Match` holds, origin still evaluates `If-None-Match`; the "none match" condition fails on `GET`.

**Question 5.** Same as question 4, except current strong ETag is `"v4"`. Typical result?

**Answer:** **`412 Precondition Failed`** immediately at `If-Match`. Origin does not proceed to `If-None-Match`.

**Question 6.** `PUT` sends `If-Match: "v3"` and `If-None-Match: "v3"`; current is `"v3"`. Will the write succeed?

**Answer:** **No** in normal circumstances: `If-Match` holds, `If-None-Match` fails, and `PUT` receives **`412`**.

**Question 7.** Does `If-Match` use strong or weak comparison?

**Answer:** **Strong comparison**. If either tag is weak (has `W/`), the comparison does not strongly match.

**Question 8.** Does `If-None-Match` use strong or weak comparison?

**Answer:** **Weak comparison**. Identical opaque values can match even if one or both ETags carry the `W/` prefix.

**Question 9.** `If-Unmodified-Since: ... 10:00 GMT` and current Last-Modified is 10:01 GMT. Does the condition hold?

**Answer:** **No.** The representation was modified after that timestamp; when the field applies, a write request typically receives **`412`**.

**Question 10.** `If-Modified-Since: ... 10:00 GMT` and current Last-Modified equals 10:00 GMT on `GET`. Typical result?

**Answer:** **`304`** if no higher-precedence condition overrides and the request is eligible; the representation was not modified **after** that timestamp.

**Question 11.** Why should timestamps not be used as an absolute version counter?

**Answer:** HTTP-date has **one-second** resolution; multiple edits in the same second, clock skew, or inconsistent metadata can prevent time validators from distinguishing states.

**Question 12.** `If-Range` fails to match the current strong ETag. Must the server return 412?

**Answer:** **No.** The server ignores `Range` and processes a full `GET`, typically returning **`200`** with the representation.

**Question 13.** There is a failed `If-Match` and a valid `Range + If-Range`. Should `206` or `412` be returned?

**Answer:** Typically **`412`** because `If-Match` fails **before** the `Range` step.

**Question 14.** What does `If-None-Match: *` in `PUT` mean?

**Answer:** Process only when **no current representation exists** for the target resource; if one already exists, the condition typically fails with `412`.

**Question 15.** Does `If-Match: *` prevent a client from overwriting a newer version?

**Answer:** Not sufficiently. The asterisk checks only **existence of a current representation**, without binding a specific version.

**Question 16.** An API returns `428` when no precondition is sent. Is `428` inside the ETag comparisons of steps 1–5?

**Answer:** **No.** `428` is a status reflecting an **origin policy** requiring conditional requests; it differs from `412` when an evaluated precondition fails.

**Question 17.** Does `304` with no JSON body mean the resource is empty?

**Answer:** No. `304` has no response content, allowing caches/clients to reuse the appropriate stored representation.

**Question 18.** Why can two valid `PUT + If-Match` requests still cause a lost update?

**Answer:** If origin checks the validator and writes in **two inconsistent steps**, both requests can pass the check before either writes. Transactions/CAS/optimistic locking must guard the exact operation.

**Question 19.** After a `PUT` timeout, retrying with the same ETag receives `412`. Is it certain the first attempt failed?

**Answer:** **No.** The first attempt may have written successfully while its response was lost; re-read/reconcile state.

**Question 20.** Does switching from HTTP/1.1 to HTTP/3 change the precondition evaluation order?

**Answer:** **No.** The order belongs to **HTTP semantics (RFC 9110)**, whereas HTTP/2/3 change framing, header encoding, and transport.

## 21. Summary in one single flow

Remember **one ordered sequence**:

1. **Normal request checks first:** method, target, permissions, processability; normal errors can cause preconditions to be ignored.
2. **`If-Match` first:** strong comparison; failure typically yields `412`.
3. **`If-Unmodified-Since` only when If-Match is absent:** processing continues only if unmodified after the timestamp.
4. **`If-None-Match`:** weak comparison; failure typically yields `304` for `GET`/`HEAD` or `412` for other methods.
5. **`If-Modified-Since` only when If-None-Match is absent and on GET/HEAD:** if unmodified after the timestamp, typically `304`.
6. **`If-Range` with Range on GET:** if validator matches, evaluate Range; if not, ignore Range and return full representation per normal semantics.
7. **Only then perform the operation** if effective conditions held; on writes, state checking and updating must be **consistent/atomic**.

**Two "ignored" pairs to remember:** `If-Match` causes `If-Unmodified-Since` to be ignored; `If-None-Match` causes `If-Modified-Since` to be ignored. **Do not assume** `If-Match` causes `If-None-Match` to be ignored: if `If-Match` holds, `If-None-Match` **can still be evaluated**.

### Authoritative references

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): **§13.2.2 Precedence of Preconditions**, §13.1.1 `If-Match`, §13.1.2 `If-None-Match`, §13.1.3 `If-Modified-Since`, §13.1.4 `If-Unmodified-Since`, §13.1.5 `If-Range`; §15.4.5 `304` and §15.5.13 `412`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): stored responses, `Vary`, cache freshness, validation, and invalidation.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` and the rule forbidding caches from storing `428` responses.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, field line, CRLF, `Content-Length`, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames and streams, without altering HTTP semantics.

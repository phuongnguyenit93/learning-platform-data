# Repeated Requests Can Return Different Statuses Even When the Effect Is Unchanged

## Lesson Objectives

After completing this lesson, you can:

1. Explain why **idempotency** of an HTTP request concerns the **intended server effect**, not whether every send produces the same **HTTP status code** or response body.
2. Analyze sequences such as **`PUT: 201 → 200/204`**, **`DELETE: 204 → 404`**, and **conditional `PUT: 201/204 → 412`** without mistakenly concluding the operation ran twice.
3. Distinguish HTTP **idempotent methods** from **business deduplication contracts**, especially when using `POST` and `Idempotency-Key`.
4. Explain why timeouts, lost responses, proxy errors, cache validation, or state changes from other actors make judging by a single status code dangerous.
5. Design **final-effect testing** by inspecting resources, record counts, transaction references, ETags, and side effects rather than merely asserting two statuses are equal.
6. Propose bounded retry behavior and status handling aligned with each endpoint's semantics.

This lesson belongs to the **Retries and Idempotency** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Across the HTTP request–response journey—from URLs, methods, headers, bodies, status codes, and protocol versions to connections and transport failures—a client may have to resend a request when an earlier response fails to arrive. This lesson focuses on the most common source of confusion when observing retries: **a different status on the second attempt does not suffice to prove the business effect on the second attempt differed from the first**.

> **Remember from the outset:** `201 Created` then `200 OK`, `204 No Content` then `404 Not Found`, or `204 No Content` then `412 Precondition Failed` can all be valid outcomes when repeating an operation that has already reached its goal. **Evaluate the contract and final state**, rather than enforcing a rigid status equality check across every endpoint.

---

## 1. "State" Has Two Meanings to Separate

In this topic, the phrase "different state/status" is easily misread in two ways:

- **HTTP status code:** the code the server returns in the status line, such as `201`, `204`, `404`, or `412`.
- **Resource/business state:** the system's actual data, such as a profile having `displayName="Lan"`, a deleted document, or order `#101` having been created.

The two concepts are related but not identical.

Suppose the goal is to set a profile's display name to `"Lan"`:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Lan"}
```

If the first request creates the profile, the server may return `201 Created`. On the second attempt, because the profile already exists, the server may return `200 OK` or `204 No Content`. Even though the response codes differ, **the target state requested by the client can remain the same**.

Comparison:

| Observation | First attempt | Second attempt |
| --- | --- | --- |
| Method, URI, and body | `PUT /profiles/42` and JSON | Identical to first |
| HTTP status | `201 Created` | `204 No Content` |
| Target data | `displayName="Lan"` | Still `displayName="Lan"` |
| Intended effect | Create/set profile at URI | Maintain the same desired state |
| Contradicts idempotency? | No | No |

When debugging, **do not use differing statuses as sole proof that the server performed an extra business effect**.

## 2. Defining Idempotency: What Must Remain the Same?

Under HTTP semantics, a method is **idempotent** if the **intended server effect** of multiple **identical** requests executed sequentially is equivalent to the effect of a single request.

Think of it as:

```text
Setting an absolute value:
    set(locale, "vi")
    set(locale, "vi")
    set(locale, "vi")
Final intended outcome: locale = "vi"

Relative change:
    increment(points, 10)
    increment(points, 10)
    increment(points, 10)
Outcome: points increased by 30 instead of 10
```

This equivalence refers to the **effect requested by the request**, not requiring physically identical executions.

| Must match across sends? | Conclusion | Explanation |
| --- | --- | --- |
| **Final intended effect** when repeating identical request | **Yes**, if truly idempotent | This is the property to verify |
| **HTTP status code** | **No** | Resource may already have been created or deleted |
| **Response body** | **No** | Body may contain metadata, timestamps, current representation |
| **`Date`, `ETag`, `Last-Modified`** | **Not required** | Metadata may change over time/implementation versions |
| **Number of handler executions** | **No** | Server may process the request multiple times |
| **Number of log/metric entries** | **No** | Logging each attempt does not necessarily break idempotency |
| **All business side effects** | **Must assess separately** | Two emails or two charges can break workflow guarantees |
| **Outcome under concurrent writes by other actors** | **Not guaranteed automatically** | Idempotency does not replace concurrency control |

**Repeating an identical request** means the same method, target URI, precondition info, and data relevant to the effect. If the client generates a new transaction ID, changes quantity, or alters the body across attempts, that may be a **different operation**, no longer repeating the initial intent.

### Idempotency Is Not "Processed Strictly Once"

A server may receive and execute a `PUT` three times, yet because all three set the same value, the **final intended effect** matches a single execution. That is idempotency.

Conversely, ensuring "only one order is created for the same logical operation" usually requires **application-level deduplication**. No single method, status, or header yields system-wide *exactly-once* guarantees on its own.

## 3. Method Table: Idempotent vs. Safe

| HTTP method | Safe? | Idempotent by method semantics? | Can outcomes vary across calls? |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Yes: data may change over time, transient errors, caches |
| `HEAD` | Yes | Yes | Yes: metadata/status may change |
| `OPTIONS` | Yes | Yes | Yes: policies/capabilities may change |
| `TRACE` | Yes by HTTP semantics | Yes | Yes; often disabled for security |
| `PUT` | No | Yes | Yes: `201` on creation, `200`/`204` on update |
| `DELETE` | No | Yes | Yes: `204` on deletion, later `404` or other choices |
| `POST` | No | Not guaranteed by default | Yes; effects **can** also be duplicated |
| `PATCH` | No | Not guaranteed by default | Yes; depends on patch type and endpoint contract |

**Safe** means semantics do not request state modification as a primary effect; **idempotent** is a property of effects under repetition. Thus `PUT` and `DELETE` are idempotent yet **not safe**.

A server may still write logs, increment counters, or gather metrics when handling `GET`. Those unrequested technical side effects do not strip `GET` of its safe property. However, if an application uses `GET /payments/charge` to actually debit money, that is faulty semantic design and makes prefetches, crawlers, or retries dangerous.

## 4. Full Example: `PUT` Create Returns `201`, Repeat Returns `204`

Suppose `/profiles/42` does not exist yet; the server lets clients use `PUT` to create a resource at the target URI.

### Attempt 1: Creation

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Lan","locale":"vi"}
```

Illustrative response:

```http
HTTP/1.1 201 Created
Location: /profiles/42
Content-Type: application/json

{"id":42,"displayName":"Lan","locale":"vi"}
```

When the server creates a resource that had no prior current representation, `201 Created` reflects the **newly created resource**.

### Attempt 2: Same Method, URI, and Body

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Lan","locale":"vi"}
```

The server may return:

```http
HTTP/1.1 204 No Content
```

Attempt 2 does not need to create a new profile, because the profile at that URI already exists with the desired state. Under `PUT` semantics, when updating an existing resource succeeds, `200 OK` or `204 No Content` are common choices depending on whether a response body is returned.

**Do not send a body with `204 No Content`**. It is not a response with empty JSON; status `204` specifies no response content.

### Correct Conclusion

```text
Initial request: PUT /profiles/42, body X
Retry request:   PUT /profiles/42, body X

HTTP status:
    201 Created -> 204 No Content

Intended effect:
    Profile 42 has displayName="Lan", locale="vi"
    -> Goal unchanged after retry
```

What to assert in tests is not `status1 == status2`, but that **after both requests, the single profile at the target URI holds the same data as after one request**.

### Beware of Server-Added Metadata

If each `PUT` increments a **business version counter** or sends **a new email** unwanted by the client, check whether those generate extra intended effects. If those changes matter to business semantics, repeated calls may fail desired guarantees despite using `PUT`.

HTTP semantics do not automatically make application code right. **The server must implement the `PUT` resource and effect contract properly.**

## 5. `PUT` on Existing Resource Example: `200` Then `204`

Status differences do not require starting with creation.

Suppose the profile already exists:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Minh"}
```

The server might return on the first call:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"displayName":"Minh"}
```

A subsequent identical request might return:

```http
HTTP/1.1 204 No Content
```

**Condition:** The endpoint contract allows the server to return a representation after updating in some cases and omit response content in others. The final profile state remains `"Minh"`.

| Aspect | `200 OK` | `204 No Content` |
| --- | --- | --- |
| Update request succeeded? | Yes | Yes |
| Can response carry representation? | Yes | No response content |
| Requests applying another new state? | Not necessarily | No |
| Breaks `PUT` idempotency? | No | No |

Do not write clients assuming **every successful PUT returns only `200`**. When permitted by the contract, clients should accept `200`, `201`, or `204` per scenario and schema.

## 6. `DELETE` Example: `204` Then `404`

Suppose document 42 exists.

### Attempt 1: Delete Document

```http
DELETE /documents/42 HTTP/1.1
Host: api.example.test
```

Server returns:

```http
HTTP/1.1 204 No Content
```

The document is no longer served at that URI per the API's deletion policy.

### Attempt 2: Same Request

```http
DELETE /documents/42 HTTP/1.1
Host: api.example.test
```

Server may return:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"title":"Not Found","status":404}
```

At the time of the second request, no target resource remains to delete. This **is not proof that the first deletion failed**.

```text
Before attempt 1: /documents/42 exists
After attempt 1:  /documents/42 no longer exists
After attempt 2:  /documents/42 still does not exist

Status: 204 -> 404
Final intended effect: resource no longer at target URI
```

### `404` Is Not Mandatory

An endpoint can choose to return `204` when deleting an already absent resource if designed that way. Another application might use `404` or `410 Gone` under suitable conditions. HTTP does not mandate that all servers return the same status on repeated `DELETE`.

Therefore:

- **`204 → 404`**: can align with idempotency.
- **`204 → 204`**: can also align.
- **`202 Accepted`** for asynchronous deletion: track job status per contract; do not equate "accepted" with "already deleted."
- **`410 Gone`**: may be used when the server knows unavailability is permanent; not a default replacement for `404`.

### Avoid the Rule "Every `404` After DELETE = Success"

`404` can also result from a **wrong URI**, a resource that never existed, permissions hiding the resource, or misrouted environments. Clients should treat "does not exist" as goal reached only when **there is evidence of the right resource, right account, and contract acceptance**.

## 7. Conditional Request: `PUT` Succeeds Then Retry Returns `412`

This is a case learners frequently misread.

Client reads profile:

```http
GET /profiles/42 HTTP/1.1
Host: api.example.test
```

Server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"id":42,"displayName":"Lan"}
```

Client wants to update only if the resource **has not changed** since it was read:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "profile-v7"

{"displayName":"Minh"}
```

The server accepts the precondition and updates the profile; the new representation's ETag becomes `"profile-v8"`. The response might be:

```http
HTTP/1.1 204 No Content
ETag: "profile-v8"
```

Suppose this response is lost in transit. Unaware the request succeeded, the client resends **the exact same request, including `If-Match: "profile-v7"`**.

The server may return:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Precondition Failed","status":412}
```

**Reason:** `If-Match: "profile-v7"` no longer matches the current representation, which moved to `"profile-v8"`. The retry causes no further update, yet the HTTP status differs completely from the first attempt.

### Correctly Analyzing the Event Sequence

| Point in time | Server validator | Client request | Outcome |
| --- | --- | --- | --- |
| Before update | `"profile-v7"` | `PUT` with `If-Match: "profile-v7"` | Precondition matches |
| After first attempt | `"profile-v8"` | Desired body applied | Possibly `204` |
| Retry same request | `"profile-v8"` | Still `If-Match: "profile-v7"` | `412` because precondition no longer matches |

**`412` does not prove the first attempt failed.** Nor can you conclude the first attempt succeeded from `412` alone; someone else might have modified the resource. The client must **re-read the resource and ETag**, compare with desired state, and decide on reconciliation/next steps.

### `If-Match` Is Not an Idempotency-Key

`If-Match` performs **optimistic concurrency control**: preventing overwrites when the representation no longer matches a validator. It **does not identify a business intent** across attempts like an idempotency key.

The two mechanisms solve different problems:

| Mechanism | What does it prevent? |
| --- | --- |
| `If-Match` | Overwriting data based on a stale version |
| API-supported `Idempotency-Key` | Processing the same logical operation multiple times |
| `PUT` idempotency | Additional identical requests increasing intended effects |
| Status check after timeout | Drawing wrong conclusions when prior execution is unknown |

## 8. Conditional Creation: `201` Then `412`

One way for a client to create a resource at a client-chosen URI is using `PUT` with the condition "create only if no current representation exists":

```http
PUT /documents/client-document-1001 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-None-Match: *

{"title":"Annual Report"}
```

If the URI has no representation and the server allows creation, the first call may return:

```http
HTTP/1.1 201 Created
Location: /documents/client-document-1001
```

If the client repeats identically:

```http
PUT /documents/client-document-1001 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-None-Match: *

{"title":"Annual Report"}
```

the server may return:

```http
HTTP/1.1 412 Precondition Failed
```

Reason: a resource already exists at that URI; `If-None-Match: *` is no longer true. **A different status does not mean another document was created.**

A well-behaved client should:

1. Verify the URI and scope to ensure it refers to the right document.
2. Query current state, if permitted.
3. Compare the representation/fingerprint against the desired data.
4. If already matching, record that the prior creation may have achieved its goal.
5. If different, handle the conflict instead of blindly overwriting.

`If-None-Match: *` does not solve every creation workflow across secondary systems, but it clearly illustrates **the same conditional request returning different statuses**.

## 9. `GET` Can Also Return Different Statuses Without Writing

`GET` is **safe** and **idempotent**, yet statuses can vary between two calls due to factors outside GET's own effects:

- Another actor created, modified, or deleted the resource in between.
- The backend temporarily failed and recovered.
- Requests hit different instances, proxies, or caches.
- One call used different conditional headers than the last.
- The contract requires authentication/authorization, and access rights changed.

Example:

```text
GET /lessons/42 -> 503 Service Unavailable
Wait briefly
GET /lessons/42 -> 200 OK
```

This retry succeeded because a temporary glitch cleared. `GET` did not need to mutate the resource for the status to change.

Another example:

```text
GET /lessons/42 -> 200 OK
An administrator deletes the resource
GET /lessons/42 -> 404 Not Found
```

Two `GET` requests may be identical, yet **another actor** changed the resource state. That is not an effect of GET and does not strip GET of idempotency.

### Do Not Infer Two Writes from Status Differences

`200` then `404` on GET merely describes two points in time at which the server observed the resource; it does not prove two deletes or creates occurred. To diagnose, check the corresponding transaction or audit logs.

## 10. `304 Not Modified`: Status Differs Due to Cache Preconditions

A case often mentioned alongside idempotency is `200` then `304`.

Client fetches resource first:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
```

Server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "lesson-v3"

{"id":42,"title":"HTTP"}
```

Later, the client sends a **conditional GET**:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
If-None-Match: "lesson-v3"
```

If the selected representation still matches the validator, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "lesson-v3"
```

`304` **has no response content** to replace the stored body; the cache/client applies `304` metadata per cache validation rules.

**Precise distinction to emphasize:** The two requests in this example **are not identical** because the second includes `If-None-Match`. It shows a client can receive a different status **without requesting any resource state change**, yet it is **not** evidence of repeating **an identical request**. To analyze idempotency, distinguish raw request retries from new conditional requests.

### `ETag` Does Not Guarantee Immutable Response Bodies Forever

An ETag validates a representation in a specific context. A resource can change after an ETag is issued; a later `GET` can return `200` with a new representation. `Vary` also helps caches pick the right variant by `Accept`, `Accept-Language`, or `Accept-Encoding`. These caching mechanisms do not alter the definition of GET idempotency.

## 11. `POST` with Deduplication Key: Duplicate Status Depends on API Contract

`POST` is **not guaranteed idempotent by HTTP by default**. However, an API can provide a mechanism to identify **a single business intent**.

Example:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-operation-7f3a

{"sku":"BOOK-42","quantity":1}
```

The server creates one order and stores the key, payload, status, and result. First response:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json

{"orderId":101,"status":"CREATED"}
```

When the client resends **the same key, same payload, same scope**, a deduplicating server can choose among:

| API policy | Possible retry response | Business effect |
| --- | --- | --- |
| **Replay result** | Returns stored `201` and body | No new order created |
| **Return existing resource** | `200 OK` with order `101` details | No new order created |
| **Pending operation** | Status/application error code indicating in-progress, per contract | No parallel execution |
| **Reject mismatched payload** | `409 Conflict` or documented error | Refuses to run different intent under old key |

There is no universal rule requiring that **a duplicate POST must return `200`** or **must return the same `201`**. Which approach the server takes must be documented per endpoint.

### Preserving Intent Is Key

Two requests with the same JSON **do not automatically mean the same logical operation**. A user might want to create **two identical orders**. The client must generate a **new key** for the second intent, while retaining the **old key** when merely retrying the first intent.

```text
Intent A: Order one book
    attempt 1 -> key K1
    retry     -> key K1

Intent B: Order another book
    attempt 1 -> key K2 (different from K1)
```

**`Idempotency-Key` only works when the server documents and implements** key binding, scope, payload checks, concurrency, and retention. Clients cannot unilaterally guarantee deduplication simply by adding the header.

## 12. Why Can the Same Key Return `201`, `200`, or an In-Progress Error?

Suppose an API tracks operation states:

```text
RECEIVED -> IN_PROGRESS -> COMPLETED
                       \-> FAILED
```

A duplicate request can arrive at different moments:

1. Before the first operation **has started**: the server distinguishes a new key from an already-claimed one.
2. While the first operation is `IN_PROGRESS`: the server may return a pending status or handleable conflict error per contract.
3. Once `COMPLETED`: the server may replay the response or return the existing resource.
4. Once `FAILED`: the contract defines whether the failure is retained, retryable with the same key, or requires a new intent.
5. Once the key record **expires past TTL**: resending may no longer be deduplicated, so reconciliation is needed first.

### Concurrency Increases Status Variety

```mermaid
sequenceDiagram
    participant C1 as Client attempt 1
    participant C2 as Client retry
    participant S as API
    participant D as Data store
    C1->>S: POST /orders + key K
    S->>D: Atomically claim K
    D-->>S: K is IN_PROGRESS
    C2->>S: POST /orders + key K
    S->>D: Look up K, payload matches
    D-->>S: K is IN_PROGRESS
    S-->>C2: Return pending/conflict status per contract
    S->>D: Commit order 101 and COMPLETED
    S-->>C1: 201 Created
    C2->>S: Query or retry K per policy
    S-->>C2: Completed result per contract
```

Even though C2 may receive a different status from C1, the **designed business effect** remains **at most one order for K** within the guaranteed scope.

To remain correct across multiple instances, storing keys **only in memory** is insufficient. You need atomic claiming/unique constraints, proper transactions, and concurrency handling. Failure outcomes and secondary system side effects must also be explicitly designed.

## 13. Connection Errors: Uncertain Outcomes Differ from Business Errors

A client does not always receive a status code.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Server
    participant DB as Database
    C->>G: PUT /profiles/42
    G->>S: Forward PUT
    S->>DB: Set displayName="Lan"
    DB-->>S: COMMIT OK
    S-->>G: 204 No Content
    G--xC: Response lost
    Note over C: Client sees read timeout, never sees 204
    C->>G: Retry same PUT
    G->>S: Forward PUT
    S-->>G: 200 OK or 204 per contract
    G-->>C: Retry response
```

**Read timeout** only says the client did not receive a response in time. The server may have:

- Not received the request yet.
- Still been processing.
- Processed and failed.
- **Processed successfully while the response was lost**.

Never read a timeout as an "unchanged / no effect" signal.

### With Idempotent Methods

If `PUT`/`DELETE` is implemented with proper semantics, the request body is replayable, and the error is likely transient, the client can consider bounded retries. The status after retry may differ because server state has already reached the goal.

### With Methods Not Idempotent by Default

If `POST /payments` hits a read timeout or the gateway returns `504 Gateway Timeout`, **do not assume** the first attempt did not transfer funds. You need server-supported idempotency, a transaction reference, or a reconciliation endpoint.

**A `502` or `504` from a gateway also does not prove upstream did not commit.** The gateway merely reports that it failed to obtain a valid/timely response from upstream.

## 14. Do Not Conclude "Success" Solely from Status Differences

A common fallacy:

> "The first call returned `204`, the second returned `404`; therefore, the first call deleted it successfully."

This **can be true**, yet is not sufficient in all cases. For example:

- The first request might have gone to a different environment or a misrouted URI.
- `404` might mask a resource you are unauthorized to access.
- Another actor might have deleted the resource in between.
- The `204` response might have come from a misconfigured intermediary.
- Under eventual consistency, replicas might not be synchronized at the two timestamps.

Similarly, `412` after a conditional `PUT` **does not prove** the first attempt succeeded: another request could have changed the ETag.

### Four Types of Evidence to Combine

| Evidence | Which question does it answer? | Limitations |
| --- | --- | --- |
| Current attempt's HTTP status | What did the server/gateway report for this attempt? | Does not fully reflect prior attempts |
| Final resource state | Was the client's goal reached? | Does not always reveal which actor produced that state |
| Transaction/business reference | Which record did a specific intent create? | Depends on lookup endpoint reliability |
| Audit/trace/idempotency record | Actual attempt count and side effects | Requires consistent cross-layer logging |

For high-value transactions, **reconcile by business identifier** rather than guessing from a sequence of status codes.

## 15. Repeated Requests and Concurrent Updates: Idempotency Does Not Replace Versioning

Suppose two clients simultaneously update `/profiles/42`:

```text
Client A: PUT state A
Client B: PUT state B
Client A: retry PUT state A
```

Even if each `PUT` is idempotent **when repeated in isolation**, A's retry **can overwrite** the newer state set by B. Idempotency does not guarantee update ordering or prevent *lost updates*.

### Why Is There a Difference?

- **Idempotency** compares the intended effect when **the same operation** is repeated.
- **Concurrency control** handles **different** operations that may interleave over time.

Diagram:

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as Server
    participant B as Client B
    A->>S: PUT value=A
    S-->>A: 204
    B->>S: PUT value=B
    S-->>B: 204
    A->>S: Retry PUT value=A
    S-->>A: 204
    Note over S: Final value=A; B's update was overwritten
```

To prevent **lost updates**, applications can use `ETag` and `If-Match`, or an equivalent version/concurrency mechanism. On receiving `412`, the client must re-read, compare, and decide how to merge data. Never automatically drop `If-Match` to "retry until it succeeds," as doing so can overwrite someone else's changes.

### Do Not Reuse Conditional Requests Once Mismatch Is Known

If `PUT` with `If-Match: "v7"` returns `412`, resending it verbatim multiple times usually resolves nothing. That is a state requiring **reconciliation**, not a transient connection error. To send a new update, the client needs the current version and a newly confirmed modification intent.

## 16. Distinguishing Retry, Polling, Cache Revalidation, and Duplicate Delivery

Not every pair of requests to the same URI is a "retry."

| Mechanism | Why is there a follow-up request? | Necessarily the same request? |
| --- | --- | --- |
| **Retry** | Previous attempt errored/outcome unclear; repeating same logical operation | Usually preserves intent, though necessary metadata may be re-signed |
| **Polling** | Work was accepted; client checks if completion is reached | Often hits a **different** status endpoint |
| **Cache revalidation** | Verify whether stored representation is still fresh | Typically includes conditional headers like `If-None-Match` |
| **Redirect** | Follow `Location` to another target resource | May change URI and sometimes method per redirect rules |
| **Duplicate delivery** | Message broker/gateway redelivers the same event | Occurs inside the system, not from HTTP client replay |

### `202 Accepted` Is Not a Request to Retry POST

Example:

```http
HTTP/1.1 202 Accepted
Location: /jobs/99
```

If the API indicates the job has been accepted for background processing, the client should query `GET /jobs/99` or the published status endpoint. **Do not resend `POST /jobs`** just because the final result is not ready: doing so can create a second job.

### `304` Is Not a GET Error Status

`304 Not Modified` is a signal for conditional requests and cache validation. Receiving `200` then `304` is neither evidence of a failed HTTP retry nor of a duplicated business effect.

## 17. Designing Retry Policies When Statuses Can Vary

A safe retry policy does not simply check `status != 200`.

### Evaluation Rules

1. **Identify method and contract:** `GET`/`HEAD` primarily read; `PUT`/`DELETE` carry idempotent semantics; `POST`/`PATCH` require checking specific guarantees.
2. **Classify status or transport error:** `429`/`503` may be transient; `400`/`415` usually require fixing the request; `409`/`412` usually require reconciliation.
3. **Separate success statuses from target business states:** `201`, `200`, `204` can all be valid outcomes; `404` after DELETE depends on contract; `412` after conditional PUT does not mean the first attempt failed.
4. **Evaluate uncertain outcomes:** read timeouts or `504` after writes require idempotency/reconciliation states.
5. **Confirm request replayability:** body can be re-read, and preconditions, keys, checksums, and operation IDs remain valid.
6. **Set bounds:** max attempts, overall deadline, per-attempt timeout, exponential backoff, and jitter.
7. **Respect backpressure:** `429`/`503` may include `Retry-After`.
8. **Stop retrying once goal is achieved:** if a status query confirms the final effect is right, move to the next step instead of continuing to resend the operation.

### Illustrative Status Matrix

| Method and scenario | Status/observation | Handling guidance |
| --- | --- | --- |
| `PUT` creation | `201` | Success; store URI/metadata |
| `PUT` repeating same state | `200` or `204` | Success; statuses need not match |
| `DELETE` initial | `204` | Deletion goal reported succeeded |
| `DELETE` retry | `404` | Check against contract and goal; do not assume duplicate error |
| `PUT` with stale `If-Match` | `412` | Re-read/reconcile; do not retry same condition |
| `PUT` creation with `If-None-Match: *` after prior call | `412` | Verify whether resource already exists as intended |
| `POST` with key, operation completed | `201` then `200` or replayed `201` | Per contract; no extra business effect created |
| `POST` with key, operation running | Pending status or API conflict | Do not mint a new key to send the operation a second time |
| `GET` | `503` then `200` | Can perform bounded retry if error is transient |
| Conditional `GET` | `304` | Use cache/validator; do not treat as error |
| `POST` without dedup | Read timeout / `504` | Verify effect first; do not retry blindly |
| Any method | `400`/`415` due to bad request | Fix request; do not retry unchanged |

There is no universal status rule that turns `404`, `409`, or `412` into **success** for every application. They are outcomes requiring **interpretation by semantics and final state**.

## 18. Java Example: Verifying Final Effect, Not Asserting Equal Statuses

The following example illustrates a **`PUT` idempotency test** using Java `HttpClient`. Assume a test API at `http://localhost:8080` supports `PUT` and `GET` for `/profiles/42`; actual data and status codes depend on server implementation.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PutIdempotencyDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        URI uri = URI.create("http://localhost:8080/profiles/42");
        String body = "{\"displayName\":\"Lan\",\"locale\":\"vi\"}";

        HttpRequest put = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .PUT(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> first = client.send(
            put, HttpResponse.BodyHandlers.ofString()
        );
        HttpResponse<String> second = client.send(
            put, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("PUT attempt 1: " + first.statusCode());
        System.out.println("PUT attempt 2: " + second.statusCode());

        HttpRequest get = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> after = client.send(
            get, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("GET final state: " + after.statusCode());
        System.out.println("Final representation: " + after.body());

        // Exercise:
        // 1. Accept PUT returning 201, 200, or 204 per contract.
        // 2. Parse GET JSON to confirm displayName and locale.
        // 3. Verify only one resource exists at URI /profiles/42.
        // 4. Verify no duplicate business side effects occurred.
    }
}
```

### Why Not Write `assert(first.statusCode() == second.statusCode())`?

Because that tests **response invariance**, not idempotency. A server following PUT semantics can return different statuses depending on whether the resource already existed and whether response content is sent.

Better testing should:

- Verify each response falls within the **contract-permitted status set**.
- Read the final representation to confirm data goals.
- Check resource counts per URI and related side effects.
- With multiple actors, test versioning/conditional updates separately.

**Limitations of the example:** The code only demonstrates two deliberate `PUT` sends in a test environment. It is not a production retry policy; there is no exponential backoff, overall deadline, timeout handling, retry-after, or JSON parser. Running against real systems with important data can overwrite information; use test resources.

## 19. Practicing with `curl`: Observing Differing Statuses

The commands below assume your test API runs at `http://localhost:8080`. Output depends on the endpoint contract. They do not claim a live API exists or guarantees the example statuses.

### 19.1. PUT Twice to the Same URI

```bash
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  --data '{"displayName":"Lan","locale":"vi"}' \
  http://localhost:8080/profiles/42

curl -i -X PUT \
  -H 'Content-Type: application/json' \
  --data '{"displayName":"Lan","locale":"vi"}' \
  http://localhost:8080/profiles/42
```

Observe:

- First call may return `201` if creating; second may return `200` or `204`.
- If the profile already existed, both may return `200`/`204`.
- Use `GET /profiles/42` to compare data state after each call.

### 19.2. DELETE Twice

```bash
curl -i -X DELETE http://localhost:8080/documents/42
curl -i -X DELETE http://localhost:8080/documents/42
```

Observe statuses and **final resource state**. Do not treat `404` as proof the first call deleted it without verifying scope, URI, and contract.

### 19.3. Conditional Creation

```bash
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -H 'If-None-Match: *' \
  --data '{"title":"Test report"}' \
  http://localhost:8080/documents/test-id-1001

curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -H 'If-None-Match: *' \
  --data '{"title":"Test report"}' \
  http://localhost:8080/documents/test-id-1001
```

If the URI did not previously exist and the endpoint allows PUT creation, the first call may return `201`, and the next `412`. If the resource already exists, **even the first call** may return `412`. Do not run this test on URIs containing data you need to keep.

### 19.4. Conditional GET and ETag

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

If the response includes `ETag: "lesson-v3"`, call again:

```bash
curl -i \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "lesson-v3"' \
  http://localhost:8080/lessons/42
```

The response may be `304` if the validator matches. Remember that **these two requests differ because of the conditional header**.

### 19.5. POST with Key Only When Supported by API

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-order-9e2d' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Repeat the same command **only in a test environment and when the API implements deduplication**. Verify that exactly one logical order exists while recording each attempt's response status.

### Observation Log Table

| Attempt | Method and URI | Status | Business state afterward | Side-effect count |
| --- | --- | --- | --- | --- |
| 1 | `PUT /profiles/42` | Fill result | Fill state | Fill count |
| 2 | `PUT /profiles/42` | Fill result | Fill state | Fill count |
| 1 | `DELETE /documents/42` | Fill result | Fill state | Fill count |
| 2 | `DELETE /documents/42` | Fill result | Fill state | Fill count |

Fill in actual observed data instead of merely comparing two statuses. For APIs with secondary systems, track emails, queues, payments, or inventory if they belong to the business effects being guarded.

## 20. 18-Scenario Test Matrix

| Case | Repeated request | Observable statuses | What to verify |
| --- | --- | --- | --- |
| T1 | `PUT` creates then repeats | `201 → 200/204` | Only one resource at URI, target state correct |
| T2 | `PUT` on existing resource | `200 → 204` or other valid success status | Target state does not accumulate |
| T3 | `DELETE` then repeats | `204 → 404` or `204 → 204` | Resource is gone, no duplicate side effects |
| T4 | Async `DELETE` | `202`, later status per contract | Do not treat `202` as deletion completed |
| T5 | `PUT` with `If-Match`, first response lost | `204 → 412` | Verify state/ETag before concluding |
| T6 | `PUT` with `If-None-Match: *` | `201 → 412` | No duplicate resource created at URI |
| T7 | `GET` encounters temporary issue | `503 → 200` | GET produces no write effect |
| T8 | `GET` before and after another actor deletes | `200 → 404` | Status changed due to external state |
| T9 | Plain GET then conditional GET | `200 → 304` | Not two completely identical requests |
| T10 | `POST` without key, same JSON twice | `201 → 201` | May create two orders: matching status **does not prove** idempotency |
| T11 | `POST` valid key already completed | `201 → 201` or `201 → 200` | One logical order per key scope |
| T12 | `POST` key in progress | `202`/`409` or status per API | No parallel execution for same key |
| T13 | `POST` old key with different body | Error status per contract | Do not treat different payload as valid retry |
| T14 | `PUT` hits read timeout | No status → retry status | Final state and side effects |
| T15 | `POST /payments` gets `504` | `504` then uncertain | Reconcile; do not auto-resend without key |
| T16 | `PATCH` increment `+1` sent twice | Both may return `200` | Counter increments twice: not idempotent |
| T17 | `PUT` interleaved with someone else's update | Both may return `204` | Do not mistake idempotency for lost-update protection |
| T18 | API key expires past TTL then retry | Any status per API | Do not assume continued dedup; reconcile |

**Key contrast:** T10 and T16 show **identical statuses do not prove idempotency**. T1, T3, T5, T6 show **different statuses do not disprove idempotency**. Checking status alone is insufficient in both directions.

## 21. Reasoning Errors and How to Fix Them

| Misconception | Correct understanding |
| --- | --- |
| "Both calls must return `200` to be idempotent." | Idempotency rests on **intended effect**, not invariant status |
| "`201` then `204` means the server ran two different actions." | Can be the same PUT operation; resource moved from absent to existing |
| "`204` then `404` means DELETE failed." | The resource may have been deleted on the first call |
| "A DELETE retry returning `404` must always count as success." | Requires checking contract, scope, and target state |
| "`412` after PUT retry means the first call did not commit." | ETag may have changed because the first call succeeded or another actor wrote |
| "Same POST JSON must create only one order." | POST is not idempotent by default; two intents with identical bodies remain independent |
| "Idempotency-Key always makes retries return the same status." | Contract may replay response or return current resource |
| "`409` on duplicate key means the API lost the order." | First operation may still be running; read the error contract |
| "`200` then `304` are two identical requests." | Conditional GET adds `If-None-Match`; not an identical request |
| "GET returning `503` then `200` proves GET writes data." | Infrastructure can recover without GET mutating resources |
| "Equal statuses mean equal side effects." | POST can return `201` twice and create two orders |
| "PUT/DELETE are idempotent so every error can be retried." | Needs transient error, replayability, deadline, backoff, and API correctness |
| "Idempotency protects concurrent updates." | Requires separate preconditions/ETag/locking |
| "No response received means the request definitely failed." | Server may commit successfully and response is lost |
| "One order record means the entire workflow is deduplicated." | Payments, emails, inventory, and queues can still repeat side effects |
| "HTTP/2 or HTTP/3 changes idempotency definitions." | Protocol versions change framing/transport, not method semantics |

## 22. Self-Check Questions

**Q1.** A `PUT /profiles/42` creates a resource and returns `201`, then repeating the same request returns `204`. Does that violate idempotency? Why?

**Q2.** `DELETE /documents/42` returns `204` then `404`. What stays unchanged at the effect layer, and what changed at the HTTP layer?

**Q3.** Can `status1 == status2` serve as the sole test for idempotency? Give one counterexample in each direction.

**Q4.** `PUT` with `If-Match: "v7"` returns `204` but the response is lost; retry returns `412`. Can you assert the first attempt failed?

**Q5.** A `PUT` with `If-None-Match: *` returns `201` on the first call and `412` on the second. Why does the second call not create a second resource?

**Q6.** A client sends `POST /orders` with the same body twice and receives two `201`s. Why do matching statuses not guarantee a single order?

**Q7.** A `POST` with `Idempotency-Key` and server deduplication returns `201` first and `200` on retry. What should be verified?

**Q8.** `GET` twice returns `503` then `200`. Does this situation strip GET of its safe/idempotent properties?

**Q9.** Why is the `200` then `304` example with `If-None-Match` not described as two completely identical HTTP requests?

**Q10.** Why can an idempotent `PUT` request still overwrite another client's data when retries interleave?

**Q11.** When a second `DELETE` returns `404`, can business success be concluded from that status alone?

**Q12.** A `POST /payments` request receives `504` from a gateway. What does this status tell you and what does it not tell you?

**Q13.** Why must side effects in queues, emails, and payment systems be inspected when testing idempotency?

**Q14.** If an idempotency key has expired past TTL, does retrying with the same key still guarantee no new order is created?

**Q15.** Propose at least four conditions for a client deciding to retry a semantically idempotent request.

### Suggested Answers

1. No. The first call creates the resource, and the second maintains the same target state; statuses reflect different states.
2. The document remains gone after both calls; HTTP status changes from "deleted" to "currently not found."
3. No. `PUT 201 → 204` can be idempotent; `POST 201 → 201` can create two orders non-idempotently.
4. No. The first attempt may have succeeded, changing the ETag; re-read representation and validator.
5. After the first attempt, the URI has a current representation; the create-only-if-absent condition no longer holds.
6. `POST` is not idempotent by default; two requests can create two orders with distinct IDs.
7. Verify only one logical order and side effects within key scope; statuses may differ per contract.
8. No. Temporary infrastructure failures can recover without GET requesting writes.
9. The second request includes `If-None-Match`; conditional headers differ from the first.
10. Idempotency does not prevent different operations from interleaving; `If-Match` or concurrency control is needed.
11. Not always. Must cross-check URI, permissions, contract, and resource state.
12. Gateway timed out waiting on upstream; does not prove upstream did not commit payment.
13. Storing one DB row does not protect business effects in secondary systems from duplication.
14. Not guaranteed. Once the key record expires, the server may treat it as a new operation; reconciliation is needed.
15. Examples: likely transient error, replayable request, same intent/payload, deadline/attempt budget remaining, honoring `Retry-After`, backoff+jitter, not overwriting concurrent edits.

## Remember

- **Equivalent intended effect** is the heart of idempotency; **HTTP statuses and response bodies are not invariants**.
- **`PUT` can return `201` then `200`/`204`**; **`DELETE` can return `204` then `404`**. These sequences do not prove an operation was duplicated.
- **Conditional requests can return `412` after a successful update** because `If-Match` or `If-None-Match` no longer matches. Inspect state/validators rather than inferring the prior attempt failed.
- **`POST` is not guaranteed idempotent by HTTP by default**. An API with `Idempotency-Key` can deduplicate at the business layer and may return different statuses per contract.
- **Matching statuses do not prove idempotency; differing statuses do not disprove idempotency.** Measure resources, transactions, side effects, and final goals.
- **Timeouts and gateway errors can mask committed outcomes**; retries must be safe, bounded, and backed by reconciliation.
- **Idempotency differs from concurrency control, retry, polling, and cache validation.** Each mechanism solves a separate problem.

When reading multiple HTTP responses for **the same intent**, trace the chain **method + URI + headers/body → pre-request state → intended effect → post-request state → per-attempt status → final business consequence**. Only by observing this full chain can you distinguish a **safe retry with a different status** from a retry that **duplicates business effects**.

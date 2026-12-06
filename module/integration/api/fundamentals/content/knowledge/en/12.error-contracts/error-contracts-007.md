# Distinguishing Retryable Errors from Errors Requiring Request Fixes

## 1. Why Is "Retry" Not the Default Reaction to an API Error?

A sales system calls a partner API to create an order:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
~~~

Two situations look externally identical as "API call failed," yet require completely different actions:

- The API returns **422 Unprocessable Content** because `quantity` is `-2`. Resending the exact same body a hundred times will never make the quantity valid. **The client must fix the request**.
- The API returns **503 Service Unavailable** due to brief server maintenance. Resending after an appropriate wait **might** succeed. However, if the order creation actually executed before a transport failure occurred, resending a POST without duplicate protection can create **two orders**.

Therefore, the question is not just **"is the status 4xx or 5xx?"** but:

> Can the error resolve on its own without changing the data? Is resending the request safe? Do we know whether the previous attempt's side effects already happened?

In the **INTEGRATION_API_FUNDAMENTALS** module, APIs are treated as **communication contracts between systems**. A good error contract enables integrators to choose programmatic actions: **fix input**, **refresh credentials**, **re-read state**, **wait and retry**, **reconcile outcome**, or **escalate to manual handling**.

This lesson belongs to the **"Designing Errors as Part of the Contract"** chapter and focuses on classifying errors by **recoverability**, rather than memorizing HTTP status codes in isolation.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **errors requiring request fixes**, **transient retryable errors**, **conflicts requiring state refresh**, and **unknown-outcome errors**.
2. Evaluate 400/401/403/404/409/412/422 and 408/425/429/500/502/503/504 in their proper contexts.
3. Design bounded retries using **backoff, jitter, Retry-After, timeouts, and deadlines**.
4. Identify side effects of POST/PATCH/PUT/DELETE and apply **idempotency keys** or conditional updates when needed.
5. Build error responses using **RFC 9457 Problem Details**, specify client actions, and test real failure scenarios.

## 2. Two Independent Questions: Is the Error Transient, and Is Retrying Safe?

Two axes are frequently conflated:

**Axis A — Can the underlying cause resolve on its own?**

- **Persistent or request-caused errors:** invalid body schema, unauthorized resource, invalid business value. Resending the exact same request under the same state and permissions usually keeps failing.
- **Transient errors:** brief overload, downstream service disconnect, short-term rate limits, gateway timeouts. Conditions can improve over time.
- **State-dependent errors:** stale resource version or order in an incompatible state. Resolvable via **re-reading, modifying the request, waiting for an event, or user action**.
- **Indeterminate:** timeout or dropped connection where it is unknown whether the server processed the request. Never draw conclusions solely from receiving no response.

**Axis B — Can resending trigger unintended side effects?**

- **GET/HEAD** are defined as *safe* under HTTP semantics; resending carries low risk of business side effects, though load and permissions still matter.
- **PUT/DELETE** are *idempotent* under HTTP: multiple identical intents have the intended effect of a single request. Still consider versioning, permissions, concurrency, and actual implementation.
- **POST/PATCH** are **not idempotent by default**. Creating an order, charging money, or incrementing quantity can cause duplicate side effects if replayed.
- A **specific API** can make a POST operation safely retryable using an idempotency key or unique business identifier, provided there is a **concrete commitment and implementation**.

Two-axis matrix:

| Error Cause | Safe to Resend the Exact Same Request? | Priority Action |
| --- | --- | --- |
| Validation failure | Safe to send technically, but guaranteed pointless unchanged | **Fix data/schema**, then send a new request |
| Temporary overload | Yes | **Bounded wait and retry** |
| Temporary overload | No/unclear | **Verify outcome or prevent duplicates before retrying** |
| Version conflict | Do not resend blindly | **Fetch latest via GET, merge changes, use new precondition** |
| Unknown whether committed | Unclear | **Reconcile state via ID/idempotency key**, then decide |
| Insufficient permission | Even if technically retryable, will not resolve | **Fix permissions or follow valid auth flow** |

**Never treat a `retryable=true` label as blanket permission to resend every request.** Clients must still evaluate the method, business intent, and duplicate protection.

## 3. Five Action Categories an Error Contract Should Clarify

Responses can be grouped into practical action categories:

| Category | Signals | What the Client Must Do |
| --- | --- | --- |
| **FIX_REQUEST** | Syntax error, wrong type, invalid value, or business constraint violation | Fix payload, URI, headers, or user selection |
| **FIX_AUTH_OR_ACCESS** | Expired credentials, missing permission, or wrong scope | Refresh credentials properly, request access, or stop calling |
| **REFRESH_STATE** | Version conflict, unmet update precondition | Re-read resource, resolve conflict, build a new request |
| **RETRY_LATER** | Rate limit or recoverable transient disruption | Wait appropriately, cap retries, prevent duplicates on side effects |
| **VERIFY_OUTCOME** | Lost response/timeout after a write operation; outcome unknown | Look up status by identifier or idempotency key before resending |

**VERIFY_OUTCOME** must be treated as its own branch, never forced into "retry" or "fix request." This distinction is critical when building integrations involving payments, orders, or shipping.

A resilient client needs a **decision policy** keyed on **operation + status + error code + response headers + request state**, rather than a naive `if (status >= 500) retry()`.

## 4. 4xx Generally Requires Client Action — But Not All 4xx Errors Are Alike

The **4xx Client Error** class indicates the server cannot or will not fulfill the request as received, yet specific causes vary widely.

| Code | Typical Scenario | Better Action |
| --- | --- | --- |
| **400 Bad Request** | Malformed JSON, unparseable query params | Fix request, **do not retry identically** |
| **401 Unauthorized** | Missing/invalid credentials | Run proper authentication flow; may retry **once with bounds** after getting fresh credentials |
| **403 Forbidden** | Authenticated identity lacking permission | Stop and handle authorization, **do not auto-retry** |
| **404 Not Found** | URI/resource missing or undisclosed | Check ID/URI/permissions; poll only if contract states eventual appearance |
| **405 Method Not Allowed** | URI does not support method | Fix method/endpoint per `Allow` and contract |
| **409 Conflict** | Resource state conflicts with operation | Re-read state, handle per business error code; **no blind retries** |
| **412 Precondition Failed** | `If-Match`/`If-None-Match` failed | Refresh validator/state then decide next step |
| **415 Unsupported Media Type** | Unsupported request `Content-Type` or content coding | Use an API-supported format/coding |
| **422 Unprocessable Content** | Valid syntax, semantically invalid data | Fix business/schema data |
| **428 Precondition Required** | API requires a precondition omitted from request | Add appropriate condition, usually after reading resource |
| **429 Too Many Requests** | Rate/quota limit exceeded | **May retry after waiting**, depending on quota type and contract |

**Notable exception:** `429` is in 4xx yet **often has a transient aspect**. Conversely, `409` or `412` may resolve after conditions change, yet that **does not make blindly retrying the identical request valid**.

### 4.1. Validation Errors: 400 and 422

Example:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "BOOK-01", "quantity": -2 }]
}
~~~

If `quantity` must be a positive integer, an appropriate response might be:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "code": "INVALID_ORDER",
  "invalidParams": [
    {
      "name": "items[0].quantity",
      "reason": "Must be greater than 0"
    }
  ]
}
~~~

**Action:** fix `quantity` to a valid value and send a **corrected request**. Never automatically repeat the old request after a few seconds.

An API may pick 400 for certain validation failures and 422 for syntactically valid content violating semantic rules. What matters is **publishing the classification rule and stable error codes**, rather than assuming every service draws the exact same boundary.

### 4.2. 401 Differs from 403

**401** typically requests valid credentials under HTTP authentication; servers emit an appropriate `WWW-Authenticate` challenge. Clients can:

1. Determine whether the token expired or needs refreshing.
2. Run the approved flow to acquire a new token.
3. Resend **once within bounds** with valid credentials if appropriate for the request/operation.
4. If still 401, report an auth failure rather than refreshing endlessly.

**403** tells the caller they are not allowed to perform that action in that context. Refreshing tokens repeatedly **does not grant permissions**. Some APIs return 404 to avoid disclosing unauthorized resources; clients should not infer existence from differing error codes.

### 4.3. 404 Can Be Temporary Under an Asynchronous Contract

After receiving `202 Accepted` for a job, a read replica may not yet show the job resource immediately. If **the contract explicitly documents eventual consistency**, 404 may briefly signal "not visible yet" within a bounded window.

However, **404 is normally not an error to retry indefinitely**. Better designs return an explicit state like `QUEUED` or `PENDING` from status endpoints instead of making clients guess from 404. Only poll 404 when both sides explicitly agreed to that contract.

## 5. 409 and 412: Conflicts Requiring State Refresh, Not Network Errors

These two statuses are crucial whenever multiple systems update the same resource.

### 5.1. 409 Conflict — Business State or Rule Conflict

Example:

~~~http
POST /v1/orders/ord-501/confirmations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{ "confirmedBy": "partner-a" }
~~~

If the order is already `CANCELLED`, the API can return:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Cannot confirm order",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "detail": "Order is not currently in a state that allows confirmation.",
  "currentState": "CANCELLED"
}
~~~

**Action:** the client re-reads state, adjusts the workflow, or asks the user to decide. Waiting one second and sending the same command again achieves nothing if the order is permanently cancelled.

On the other hand, some conflicts are **transient**, such as a business lock held by another worker. If an API publishes `RESOURCE_TEMPORARILY_LOCKED` with controlled backoff rules, clients can retry per contract. Thus, **the same 409 status can lead to different actions based on the error code**, never guesswork.

### 5.2. 412 Precondition Failed — Stale Version

Suppose the client reads an order and gets a strong ETag:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{ "id": "ord-501", "deliveryNote": "Morning delivery" }
~~~

Then the client sends an update:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{ "deliveryNote": "Afternoon delivery" }
~~~

If the order was already updated to a newer version, the server can return:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/version-conflict",
  "title": "Update precondition failed",
  "status": 412,
  "code": "RESOURCE_VERSION_CHANGED"
}
~~~

**Right action:** `GET` the resource again, inspect the other party's changes, decide whether to keep or revise your intent, and send a **new** request with the updated `If-Match`. Never strip `If-Match` to bypass the check, as that risks **lost updates**.

If an API requires conditional headers and the client omits them, **428 Precondition Required** may apply.

### 5.3. 409 and 412 Are Not Interchangeable

- **409**: conflicts with the resource's current state or semantics for the requested action.
- **412**: a client-supplied **HTTP precondition** evaluated to false.

Both may require **refreshing state**, yet they should not be swapped casually because clients may branch on the specific published status.

## 6. Which 5xx Errors Can Retry, and What Makes Them Unsafe?

5xx generally reports that the server or an intermediary failed to fulfill the request. However, **5xx is no guarantee the error will clear in seconds**, and **does not reveal whether side effects already happened**.

| Code | Common Interpretation | Conditional Retry |
| --- | --- | --- |
| **500 Internal Server Error** | Unclassified processing error | Could be transient or a permanent bug; avoid blind retries, especially on writes |
| **502 Bad Gateway** | Gateway/proxy received an invalid upstream response | May be transient; evaluate whether upstream already processed the request |
| **503 Service Unavailable** | Temporarily unavailable due to overload/maintenance | Can retry after waiting; consider `Retry-After` if present |
| **504 Gateway Timeout** | Gateway did not receive a timely upstream response | Business outcome **may be unknown**; avoid resending non-deduplicated writes |

### 6.1. Scenario: 504 While the Order Was Already Created

~~~text
Client                     API Gateway            Order Service/Database
   |                             |                          |
   |--- POST /orders ----------->|--- forward ------------->|
   |                             |                          |
   |                             |                  create order, COMMIT
   |                             |                          |
   |                             X-- upstream wait timeout -|
   |<-- 504 Gateway Timeout -----|                          |
   |                             |                 order still exists
~~~

If the client sees 504 and immediately re-POSTs, the system may create two orders or duplicate side effects. **504 describes a gateway communication timeout, not proof that the backend transaction rolled back.**

For write operations, combine **business identifiers**, **idempotency keys**, and **status lookup endpoints** before retrying.

### 6.2. Repeated 500s Will Not Necessarily Self-Heal

If server code throws an exception every time it hits an unsupported field, retrying the same request adds load without changing the result. Clients should enforce **attempt caps**, monitor error rates, and use **circuit breakers** when a service fails persistently. Operations should inspect logs/traces by request ID and fix the root cause.

### 6.3. Why Servers Must Not Return 500 for Every Failure

If a client sends an invalid SKU and the server responds with 500, the client may treat it as an infrastructure glitch and retry, triggering a **retry storm**. Contracts should classify validation and business errors as appropriate 4xx codes, reserving 5xx for genuine server-side failures.

## 7. 408, 425, and 429: Three Statuses Worth Understanding Properly

### 7.1. 408 Request Timeout

**408 Request Timeout** indicates the server did not receive the **complete request message** within its allowed wait time. Clients may repeat an incomplete request over a new connection per HTTP rules, while still considering method safety and recurrence.

Distinguish **HTTP 408** from **client-side timeouts**:

- **Receiving HTTP 408:** an actual status sent by the server.
- **Client timeout or connection reset:** may have **zero HTTP status**. The request might never have been sent, might already have been processed, or the response might have been lost.

A `connect timeout` before any request bytes are sent typically carries lower side-effect risk than a `read timeout` after sending the body, though applications should only assume this when the networking library provides reliable evidence.

### 7.2. 425 Too Early

**425 Too Early** applies when a server is unwilling to risk processing a request that might be **replayed**, particularly when sent over TLS early data (0-RTT).

Do not look at 425 and blindly auto-resend a payment command. The client and transport layer must know whether the request used early data, whether it can be resent **after the handshake completes**, and whether the operation is protected against replay. For non-idempotent operations, examine 0-RTT policies and duplicate protections.

### 7.3. 429 Too Many Requests

**429 Too Many Requests** signals the client exceeded a server-enforced rate limit, scoped by API key, account, tenant, IP, endpoint, or operational conditions.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30

{
  "type": "https://api.example.com/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED",
  "detail": "Slow down request rate and try again later."
}
~~~

`Retry-After: 30` means **30 seconds**, not a Unix timestamp or milliseconds. `Retry-After` can also be an **HTTP-date** instead of seconds:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 10:00:00 GMT
~~~

When `Retry-After` is present, clients must check its syntax, current clock time, and **operation deadline**. Never wait indefinitely if the suggested wait exceeds the business deadline.

A `429` error is not always a short-term burst limit: a daily or plan quota might be exhausted. In that case, retrying after a few seconds is useless; contract **error codes and quota metadata** must help clients distinguish the two.

## 8. Network Errors Without a Status: `UNKNOWN` State Must Be Handled Separately

In distributed systems, clients can encounter errors **with no HTTP response**:

- Temporary DNS lookup failure or `NXDOMAIN`.
- TCP/QUIC connection failure.
- TLS handshake failure.
- Connection reset while sending the request.
- Client write timeout while sending body.
- Client read timeout while awaiting response.
- Proxy closing the connection before sending a status line.

Never lump all of these into "500" or automatically mark them `retryable=true`.

| Error | What Can Be Known | Recommended Handling |
| --- | --- | --- |
| Connect timeout before sending request bytes, with clear evidence | Upstream likely never received request | Can retry after evaluation, still bounded |
| Read timeout after sending a write request | **Unknown** whether upstream committed | Look up/use idempotency before resending |
| Untrusted TLS certificate | Config/security problem, must not bypass | Fix cert/trust store, **never disable TLS verification** |
| Transient resolver DNS failure | May self-recover | Bounded retry, observe |
| DNS `NXDOMAIN` from wrong hostname | Likely permanent misconfiguration | Check DNS/endpoint, do not retry continuously |
| Connection reset mid-upload | Unclear how much server received or processed differently | Verify outcome per contract |
| Gateway dropped connection | May lack status even though backend ran | Reconcile first for side-effecting operations |

For payments, order creation, invoice issuance, or fulfillment commands, **UNKNOWN OUTCOME** is a real state that must be modeled—never blindly flipped into "FAILED" without evidence. Clients can record `PENDING_VERIFICATION` locally so users do not accidentally submit duplicate operations.

## 9. Retry Safety Depends on HTTP Method and Business Operation

HTTP defines several properties for methods:

| Method | Safe per HTTP? | Idempotent per HTTP? | Typical Retry Guidance |
| --- | --- | --- | --- |
| **GET** | Yes | Yes | Can retry transient errors, bounded and respecting cache/rate limits |
| **HEAD** | Yes | Yes | Same as GET, no response body |
| **PUT** | No | Yes | Can retry same target state, while checking version and side effects |
| **DELETE** | No | Yes | Can retry same intent; subsequent responses may differ (e.g., 404) |
| **POST** | No | Not by default | Retry only when contract prevents duplicates/reconciles |
| **PATCH** | No | Not by default | Depends on patch semantics and preconditions; no blind retries |

**Safe** describes client-requested effects: GET is not intended to alter business resource state. Server logging or metrics do not violate safeness in that sense.

**Idempotent** describes the **intended effect** of applying multiple identical requests, not a promise that responses remain byte-identical or that no extra log entries occur.

### 9.1. PUT Is Idempotent, Yet Can Still Overwrite Newer Data

Suppose client A PUTs order status `READY`, and then client B updates it to `SHIPPED`. If A retries its stale PUT, it could overwrite `SHIPPED` back to `READY` unless the server enforces version checks.

Even though PUT is idempotent, **a stale retry after state changed** can violate business rules. Use `If-Match`, versions, or state transition validation where needed. When a stale `If-Match` fails, the server returns **412**; clients must re-read state instead of dropping the precondition.

### 9.2. Repeated DELETEs Can Return Different Responses

The first `DELETE /v1/drafts/d-1` may return **204 No Content**, while the second returns **404 Not Found**, depending on the contract. That **does not break idempotency**, because the intended effect ("the draft no longer exists") has been achieved.

However, if the server issues a refund or fires a new business notification on **every** DELETE call, that design needs side-effect guards to avoid unintended duplicate events.

### 9.3. A PATCH May or May Not Be Idempotent

An operation **setting a value** like `active=false` may have an unchanging repeated effect; an operation **incrementing quantity by 1** does not. Because PATCH is **not idempotent by default in HTTP**, clients must check the patch media type, application rules, preconditions, and reconciliation support of the specific endpoint.

### 9.4. Request Bodies May Need to Be Rebuilt

Not every request can be replayed as-is. With upload streams or single-read bodies, middleware might be **unable to replay** the body after a connection error. Retry contracts must consider body replayability, token expiry, and data changes since the prior attempt.

## 10. Idempotency Keys and Business Identifiers: Preventing Duplicates on POST Retries

An order API can explicitly support **`Idempotency-Key`**:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: partner-a-create-order-781
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
~~~

If the request completes but the response drops, the client can resend **the same business intent, same key, and matching payload** per the API's duplicate-prevention contract.

### 10.1. Headers Alone Do Not Create Guarantees

A server merely logging `Idempotency-Key` is **not enough**. Real protection requires defining:

1. **Key scope:** unique per partner, tenant, endpoint, operation type, or system-wide?
2. **Request binding:** will reusing a key with a different payload be rejected?
3. **Retention TTL:** how long are keys kept; after TTL expires, what risks do clients face?
4. **Atomic side effects:** key state and order creation must be coordinated so two concurrent requests never both execute.
5. **In-flight handling:** does a duplicate arriving while the first is still running wait, receive 409/202, or another response?
6. **Result replay:** does it replay the exact same status/body or a distinct lookup state?
7. **Error handling:** are validation errors cached against the key; are 5xx outcomes persisted?
8. **Post-timeout reconciliation:** is there a URI/ID to `GET` result status?

Answers depend on the **specific contract and implementation**. Never assume an API supports this header unless documented.

### 10.2. Example Duplicate-Protected Workflow

~~~text
Client                              API                  State Store
  |                                  |                         |
  |-- POST + key K ----------------->| check K and payload     |
  |                                  |---- record request ---->|
  |                                  |---- create + commit --->|
  X<-- 201 lost to network error ----|                         |
  |                                  |                         |
  |-- repeat POST with same key K -->| lookup K                |
  |<-- result per contract ----------| do not create 2nd order |
~~~

The API can replay the original `201 Created` body/Location, or return another **documented result**. What matters is **never duplicating unintended business side effects**.

### 10.3. Distinguishing Idempotency Key from Request ID

- **Idempotency key:** kept **stable by the client for one business intent** across retries; used by the server to prevent duplicate execution per contract.
- **Request ID:** identifies **one HTTP request attempt** for tracing; each attempt can have its own request ID.
- **Business ID** such as `externalOrderId`: aids entity reconciliation and can carry uniqueness constraints, though it only prevents duplicates if enforced appropriately by the server.

Never swap these three concepts by name. A fresh request ID on every retry **does not let the server recognize the same intent** when deduplication relies on the idempotency key.

### 10.4. Duplicate Protection Does Not Yield Absolute Exactly-Once

In distributed systems, failures across databases, queues, and external services mean side effects may require coordination, reconciliation, or compensation. Idempotency handles repeated requests, yet does not automatically guarantee **every side effect across multiple systems executes exactly once** under every failure mode.

## 11. `Retry-After`, Exponential Backoff, and Jitter

Retries help only when they **do not worsen an already overloaded system**. If thousands of clients receive 503 and all retry after exactly one second, the synchronized traffic spike can prolong the outage.

### 11.1. Exponential Backoff

An illustrative policy:

~~~text
baseDelay = 0.5 seconds
maxDelay = 8 seconds

attempt 1: wait up to 0.5 seconds before retry
attempt 2: wait up to 1.0 seconds
attempt 3: wait up to 2.0 seconds
attempt 4: wait up to 4.0 seconds
attempt 5: wait up to 8.0 seconds
~~~

You can compute `cap = min(maxDelay, baseDelay * 2^retryIndex)`, then apply **full jitter** by picking a random wait between **0 and cap** instead of every client waiting the full cap.

Illustrative pseudocode:

~~~text
retryIndex = 0

while retryIndex < maxRetries:
    response = sendRequestOnce()

    if successful(response):
        return response

    decision = classify(response, operation, sideEffectRisk)

    if decision is FIX_REQUEST or FIX_AUTH_OR_ACCESS:
        return errorToCaller(response)

    if decision is REFRESH_STATE or VERIFY_OUTCOME:
        return controlledRecoveryFlow(response)

    if decision is not RETRY_LATER:
        return errorToCaller(response)

    cap = min(maxDelay, baseDelay * (2 ^ retryIndex))
    delay = randomBetween(0, cap)  # full jitter

    if validRetryAfter(response):
        delay = max(delay, retryAfterRemaining(response))

    if now() + delay >= overallDeadline:
        return deadlineExceeded()

    sleep(delay)
    retryIndex = retryIndex + 1
~~~

This is an **illustrative algorithm**, not production code. Each attempt needs its own timeout; the entire operation needs an **overall deadline**, retry count cap, and cancellation support. `classify` must also inspect **whether POST has duplicate protection**, request state, and business error codes.

### 11.2. `Retry-After` Is a Signal, Not a Guarantee of Success

If the server returns:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
~~~

the client may consider waiting **120 seconds** before retrying. Yet if the business deadline has only 10 seconds left, it should **stop and report the appropriate state**, never forcing the user to wait past contract limits.

When `Retry-After` is an HTTP-date, parse HTTP-dates and account for clock handling properly. Clients should avoid blindly trusting invalid, negative, or absurdly distant timestamps; enforce sensible caps and emit observability alerts when needed.

### 11.3. Limits to Prevent Retry Storms

Essential controls:

- **Maximum attempts:** total allowed attempts, including the initial call.
- **Per-attempt timeout:** no single request waits forever.
- **Overall deadline:** whole operation bounded appropriately for the business flow.
- **Retry budget:** caps retry ratio or volume relative to normal traffic.
- **Backoff + jitter:** spreads out synchronized attempts.
- **Circuit breaker:** temporarily halts calls to persistently failing dependencies.
- **Rate limiting:** client proactively stays within known quotas.
- **Cancellation:** once user/system cancels the task, abort fruitless retries.

Avoid **uncoordinated multi-layer retries**. If the SDK retries 3 times, the backend service retries 3 times, and the gateway retries 3 times, one request can multiply into dozens of upstream calls.

## 12. When Should You Re-Read State Instead of Resending the Request?

Order update scenario:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{
  "id": "ord-501",
  "status": "READY",
  "deliveryNote": "Morning delivery"
}
~~~

The client sends PATCH with `If-Match: "order-v7"` and receives **412** because another user edited the note. Two wrong reactions:

- Retrying the exact same PATCH and stale ETag forever; repeating 412 endlessly.
- Stripping `If-Match` to force an overwrite; potentially wiping out the other user's edit.

**Better flow:**

~~~text
1. GET current representation and fresh ETag.
2. Compare fresh state against original update intent.
3. If safely mergeable, build a new PATCH/PUT.
4. Send with the new If-Match.
5. If conflicts persist, cap attempts and request a business decision.
~~~

Some scenarios use version numbers or compare-and-swap fields in the body instead of ETags, yet the contract must enforce consistency and prevent lost updates.

## 13. Standardized Error Contracts: HTTP Status + Problem Details + Action Policy

A valid status code is still insufficient if clients need to know **which field to fix**, **whether to retry**, or **where to check state**.

**RFC 9457 Problem Details for HTTP APIs** defines common fields such as:

- `type`: URI identifying the problem type; may point to documentation.
- `title`: short, stable summary of the problem type.
- `status`: HTTP code matching the response.
- `detail`: specific incident description, generally for humans.
- `instance`: URI identifying the specific occurrence when appropriate.

APIs can add **extension members** like `code`, `invalidParams`, `retryable`, `requestId`, and `resourceId` per **custom contract**.

### 13.1. Error Requiring a Request Fix

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Invalid data",
  "status": 422,
  "detail": "One or more fields fail validation.",
  "code": "VALIDATION_FAILED",
  "retryable": false,
  "invalidParams": [
    { "name": "items[0].quantity", "reason": "Must be greater than 0." }
  ],
  "requestId": "req-901"
}
~~~

**Action:** fix the body and construct a new request. `retryable=false` is an **example API convention**, not a required RFC 9457 field.

### 13.2. Transient Error That Can Be Retried

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 15

{
  "type": "https://api.example.com/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Please try again after the service recovers.",
  "code": "TEMPORARY_UNAVAILABLE",
  "retryable": true,
  "requestId": "req-902"
}
~~~

**Action:** if the operation is safe to retry, wait per `Retry-After` and deadline policy. If it was an unprotected order-creation POST whose side effects are ambiguous, the client **still needs to reconcile**.

### 13.3. Never Equate HTTP Retry with Sending a Fixed New Request

A request sent after fixing `quantity` or refreshing `If-Match` is no longer **the same request** in the retry sense. It is an **error recovery workflow** issuing a new action. Distinguishing these helps telemetry: user-corrected validation errors should not be counted as technical infrastructure retries.

### 13.4. Signal Precedence

When making decisions, follow this order:

1. **Was an HTTP response received, or was it a statusless transport failure?**
2. **Can the operation cause side effects or require preconditions?**
3. **Do the HTTP status and error `code/type` define a concrete action?**
4. **Do `Retry-After` or quota metadata constrain retry timing?**
5. **Does overall client policy permit retrying within the deadline?**

`retryable` should only be a **context-sensitive hint**, never overriding duplicate protection or authorization controls.

## 14. Sketching an OpenAPI Contract for Retries and Validation

Abbreviated OpenAPI 3.1 example for an order creation endpoint:

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order with reconcilable business intent
      description: >
        If the endpoint supports Idempotency-Key, clients use the
        same key for the same intent and payload within the separately
        published key retention policy.
      parameters:
        - name: Idempotency-Key
          in: header
          required: false
          schema:
            type: string
          description: >
            Duplicate-prevention key if supported by the service; scope and TTL
            must be documented in the integration contract.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId, items]
              properties:
                externalOrderId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        "201":
          description: Order created
        "400":
          description: Malformed request syntax
        "409":
          description: Conflict per business rules
        "422":
          description: Syntactically valid but semantically invalid data
        "429":
          description: Rate limit exceeded
          headers:
            Retry-After:
              description: Delta-seconds or HTTP-date if available
              schema:
                type: string
        "503":
          description: Service temporarily unavailable
          headers:
            Retry-After:
              description: Wait duration if available
              schema:
                type: string
~~~

This is an **illustrative skeleton**, omitting security schemes, response schemas, full headers/statuses, and Problem Details definitions. Implementation contracts must state explicitly **whether the endpoint actually supports Idempotency-Key** and how results replay. An OpenAPI spec listing 503 without describing **retry and duplicate-prevention strategies** falls short of reliable integration needs.

## 15. Asynchronous Cases: Polling Is Not Retrying Resource Creation

Suppose a report export job runs long:

~~~http
POST /v1/reports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{ "month": "2026-11" }
~~~

Server accepts:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job-507
Content-Type: application/json

{
  "jobId": "job-507",
  "status": "QUEUED",
  "statusUrl": "/v1/report-jobs/job-507"
}
~~~

The client should **poll the job resource** per published rules:

~~~http
GET /v1/report-jobs/job-507 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

If the job returns `RUNNING`, the client waits and `GET`s again after an appropriate interval. **This is status polling**, not resending the report-creation POST. If the job turns `FAILED`, the client inspects the job error code to see whether creating a new job or fixing parameters is needed.

**202 Accepted does not mean processing succeeded**, nor should an unready report trigger another POST. When jobs expire or have deadlines, documentation must explain cancellation, lookup, and recovery after disruptions.

## 16. End-to-End Scenario: Creating, Confirming, and Reconciling Orders After Errors

System A creates orders in System B. System A must ensure a single source order never duplicates in B and is never dropped during flaky connectivity.

### 16.1. Contract Decisions

| Element | Illustrative Rule |
| --- | --- |
| **Source identifier** | `externalOrderId` unique per partner |
| **Order creation** | `POST /v1/orders` with `Idempotency-Key` supported by B |
| **Result lookup** | `GET /v1/orders/by-external-id/{externalOrderId}` with proper permissions |
| **Validation** | 400/422 + error code and faulty field paths |
| **Order state** | 409 on invalid state transitions |
| **Concurrency** | 412 when `If-Match` precondition fails |
| **Overload** | 429/503, optionally with `Retry-After` |
| **Timeout with unknown outcome** | Look up by ID or key before recreating |
| **Retry bounds** | Attempt limit, backoff+jitter, and deadline enforced by A |
| **Tracing** | Each attempt gets a request ID; attempts for one intent share an appropriate correlation ID |

The `/by-external-id/` lookup URI and idempotency behavior in the table are **illustrative choices**, not universal requirements of every API.

### 16.2. Decision Flow After Sending POST

~~~mermaid
flowchart TD
    A["POST create order with business ID and idempotency key"] --> B{"What outcome arrived?"}
    B -->|"201/200 per contract"| C["Record order created"]
    B -->|"400/422"| D["Fix request then send valid intent"]
    B -->|"401/403"| E["Handle authentication or permissions"]
    B -->|"409/412"| F["Read state, resolve conflict"]
    B -->|"429/503"| G{"Safe to retry and deadline remains?"}
    G -->|"Yes"| H["Wait Retry-After/backoff+jitter"]
    H --> A
    G -->|"No"| I["Reconcile or escalate"]
    B -->|"504/timeout/connection lost"| J["Look up outcome by ID/key"]
    J --> K{"Order already exists with matching intent?"}
    K -->|"Yes"| C
    K -->|"Unknown"| I
    K -->|"Not yet, permitted to resend"| A
~~~

This diagram simplifies the flow; in real implementations, the `504` branch **may also require duplicate protection** just like timeouts. On `429/503`, even when the server allows retries, clients must respect side-effect policies, quotas, deadlines, and safety checks.

### 16.3. Actionable Error Example

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-already-exists",
  "title": "Source order already exists",
  "status": 409,
  "code": "EXTERNAL_ORDER_ID_CONFLICT",
  "detail": "externalOrderId has already been used with different data.",
  "externalOrderId": "partner-a-781",
  "retryable": false
}
~~~

This case **must not auto-retry with the same data**. The client needs to reconcile which request created the order and whether the same business ID was reused with another payload. APIs must never disclose another partner's order data merely because a client guessed an ID.

### 16.4. Acceptance Test Matrix

| Test | Expected Outcome |
| --- | --- |
| Request with `quantity=-2` | 422/400 per contract; no automatic retry |
| Expired token | 401; bounded refresh via valid credentials |
| Unauthorized to create for another tenant | 403/404 per policy; no privilege escalation |
| Cancelled order confirmed again | 409; read state and handle business logic |
| Stale ETag | 412; re-GET and adjust, do not drop `If-Match` |
| Rate limit exceeded | 429; honor wait/quota |
| Brief service overload | 503; backoff+jitter, deadline, safe retry |
| Gateway timeout after B committed | Lookup/idempotency key prevents duplicate order |
| Resend with same idempotency key + payload | No duplicate side effects per commitment |
| Same key with different payload | Contract error or rejection per duplicate policy |
| Multi-layer retries | Total attempt count remains bounded |
| Request without replayable body | No auto-retry if body cannot be reconstructed |
| 202 job still running | Poll GET job, never POST a new job |
| Deadline exceeded | Stop retrying, mark for reconciliation or report clear error |
| Error with `requestId` | Logs and traces correlate cleanly without leaking sensitive data |

## 17. Security and Operations When Putting Retries into Production

### 17.1. Do Not Introduce New Risks via Recovery Mechanisms

- **Re-authenticate properly**: expired or revoked tokens must follow valid flows; never bypass TLS checks or authorization.
- **Never put tokens in URLs just to make retries convenient**: URLs end up in logs and proxy histories.
- **Never send sensitive raw bodies to error logs**; log safe metadata and trace IDs only.
- **Never let retries bypass authorization** when resources, tenants, or policies have changed.
- **Never turn side-effecting operations into GET** just to claim HTTP idempotency.
- **Never use free-text error messages as retry switches**; messages can be translated or reworded.

### 17.2. Useful Metrics

| Metric | Helps Answer |
| --- | --- |
| Error rate by HTTP status + error code | Bad requests or transient disruptions? |
| Retry attempts per business operation | Is retry traffic inflating load? |
| Retry success rate | Are retries actually recovering requests? |
| End-to-end latency from first attempt to final outcome | What is the user/partner latency? |
| `UNKNOWN_OUTCOME` or manual reconciliation rate | Are post-commit response drops happening frequently? |
| Duplicate/idempotency conflict rate | Are retries creating duplicates or misusing keys? |
| 429s and wait times | Are clients honoring rate limits? |
| 503/504, timeouts, circuit breaker opens | Is upstream overloaded or unstable? |

**Request IDs** should differ per attempt and link via **operation/correlation IDs** across attempts. Avoid logging public idempotency keys if they can be used to probe or infer business state; enforce appropriate data protection and TTL policies.

### 17.3. Circuit Breakers, Queues, and Dead-Letter Queues

In high-volume integrations, immediate inline retries are not the only tool:

- **Circuit breakers** throttle calls to persistently failing dependencies, probing recovery cautiously.
- **Queues** smooth traffic to match processing capacity; each message still needs identifiers and duplicate handling.
- **Dead-letter queues** capture items still failing after bounded retries for inspection/reprocessing.
- **Outbox/inbox or deduplication** coordinates data mutations with event emission/consumption when architectures require it.

Never shove every failed request into an infinite retry queue. Validation errors need fixed content; permission errors need config fixes; state conflicts need state reconciliation; only appropriate transient failures belong in automated retries.

## 18. Common Misconceptions to Avoid

| Misconception | More Accurate Understanding |
| --- | --- |
| "Always retry 5xx." | 5xx can be a deterministic bug; writes may also have unknown outcomes |
| "Never retry 4xx." | 429 can retry after waiting; 401 can resend after refreshing credentials; 409/412 need recovery actions |
| "A timeout means the server did nothing." | The request may have committed and only the response dropped |
| "504 proves upstream never ran." | Gateway timeouts do not determine business execution outcomes |
| "Retrying and fixing a request are the same." | Fixing data or preconditions creates a new request, unlike technical identical retries |
| "POST can retry because the body is identical." | POST is not idempotent on its own; a duplicate-protection contract is required |
| "Adding Idempotency-Key automatically prevents duplicates." | The server must enforce scope, TTL, payload checks, concurrency, and side effects |
| "PUT is idempotent so we can always resend it." | Stale retries can overwrite newer changes from other actors |
| "Retry-After is in milliseconds." | It is delta-seconds or an HTTP-date |
| "More retries means higher reliability." | Can worsen overload and latency; budgets and deadlines are essential |
| "429 is always a few-second burst limit." | It may reflect long-term quotas requiring metadata/contract inspection |
| "409 can always be retried immediately." | Many conflicts require refreshing state or business decisions |
| "412 can be solved by omitting If-Match." | Doing so risks lost updates |
| "202 Accepted means the task finished." | 202 only means the request was accepted for processing |
| "Apps receiving 304 should retry because there is no body." | 304 is cache validation, not an error; reuse the cached body |
| "A `retryable=true` field is enough to decide." | Method, idempotency, side effects, deadlines, and permissions still matter |
| "No HTTP status means treat as 500." | Transport failures must preserve UNKNOWN status when applicable |

## 19. Self-Check Questions

**Q1.** The API returns 422 because `quantity=-5`. Should the client retry the exact same request after one second?

**Answer:** No. Data errors do not fix themselves; update `quantity` per schema and send a valid request.

**Q2.** The API returns 503 with `Retry-After: 30` for a catalog GET. What can be done?

**Answer:** If deadline and retry budget allow, wait at least the indicated duration and resend the GET. Add backoff/jitter as needed to prevent retry storms.

**Q3.** A POST creating an order hits a read timeout after sending the full body. Can we conclude no order was created?

**Answer:** No. The server may have committed while the response dropped. Use an idempotency key or look up by business ID to reconcile before resending.

**Q4.** Client receives 412 on a PUT with a stale `If-Match`. Should it drop `If-Match` and resend?

**Answer:** No. GET the latest version, decide how to merge changes, and send a new request with the current precondition.

**Q5.** Client gets 401 due to an expired token and refreshes successfully. Does this prove 401 is always retryable?

**Answer:** No. This is **bounded action-driven auth recovery**; if refreshing fails or credentials are permanently invalid, stop.

**Q6.** Both 429 and 409 are 4xx. Why can't they be handled identically?

**Answer:** 429 is typically a rate limit that clears after waiting; 409 is a state conflict requiring state refresh or workflow adjustments rather than identical retries.

**Q7.** Can `retryable=true` in error JSON be used to auto-retry every POST?

**Answer:** No. That is merely an API extension metadata hint; clients must still ensure duplicate protection and stay within deadlines and permissions.

**Q8.** A GET returns 404 right after a POST returned 202 for a new job. Should the client retry GET forever?

**Answer:** Poll 404 within bounds only if the contract explicitly documents eventual visibility. Otherwise, 404 can mean a wrong ID or lacking permissions.

**Q9.** The first DELETE returns 204, and the second returns 404. Does that make DELETE non-idempotent?

**Answer:** Not necessarily. The intended effect was achieved; subsequent status codes may differ.

**Q10.** Why is jitter needed instead of every client retrying after exactly one second?

**Answer:** Jitter spreads out retry attempts, reducing the chance of all clients slamming a recovering service simultaneously.

## 20. Checklist for Building Error Contracts and Retry Policies

- [ ] Every error code states **the cause and recommended action**, not just free-form text.
- [ ] Distinguishes **fix input**, **fix auth/permissions**, **re-read state**, **retry after wait**, and **reconcile unknown outcome**.
- [ ] Never classifies retries solely by 4xx/5xx; considers operation and error code.
- [ ] Validation responses pinpoint faulty fields without exposing sensitive data.
- [ ] 401 has bounded credential refresh; 403 does not retry endlessly.
- [ ] 409/412 provide state refresh and conflict resolution flows.
- [ ] 429/503 clearly specify `Retry-After`, quotas, and deadlines.
- [ ] 408, 504, and network timeouts are handled according to outcome certainty.
- [ ] Side-effecting POST/PATCH operations only retry when **duplicate protection/reconciliation** is guaranteed.
- [ ] PUT/DELETE uphold idempotent semantics alongside concurrency controls.
- [ ] `Idempotency-Key` defines scope, TTL, payload comparison, and side-effect coordination.
- [ ] A lookup API/ID exists to **verify outcomes** after timeouts when needed by business logic.
- [ ] Retries enforce **max attempts, per-attempt timeout, overall deadline, backoff, and jitter**.
- [ ] Avoids uncoordinated multi-layer retries; uses retry budgets/circuit breakers where appropriate.
- [ ] Clients parse error bodies via Problem Details or stable schemas, never prose.
- [ ] 202 and job polling are separated from retrying job creation.
- [ ] Logs/metrics capture request IDs and correlation IDs without leaking tokens or sensitive payloads.
- [ ] Tests cover **committed-but-response-lost**, concurrent duplicates, and quota failures.
- [ ] Changing error codes, retry defaults, or TTL policies is treated as a **contract change**.
- [ ] Manual intervention procedures exist when retries exhaust limits or outcomes remain ambiguous.

## 21. Takeaways

**A "retryable" error must meet two conditions:** the cause can recover over time **and** retrying is **safe for that specific operation**. Validation errors generally need request fixes; permission errors need identity/authorization fixes; conflicts need state refreshes; temporary overload can wait and retry; timeouts after writes may demand reconciliation first.

In integration API contracts, explicitly publish **HTTP statuses, stable error codes, invalid field locations, `Retry-After` policies, duplicate-prevention terms, outcome lookup paths, and retry bounds**. Clients must apply **backoff, jitter, and deadlines**, ensuring recovery logic never triggers load storms or duplicate side effects. Understanding these boundaries reduces data errors, prevents duplicate orders, and enables controlled recovery when infrastructure fails.

**Guiding References:** RFC 9110 (*HTTP Semantics*, error responses, method semantics, conditional requests, and Retry-After); RFC 6585 (*Additional HTTP Status Codes*, 428/429); RFC 8470 (*Using Early Data in HTTP*, 425); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1. All URLs, extension error codes, TTLs, and policies in this lesson are illustrative examples and must be confirmed against actual inter-system contracts.

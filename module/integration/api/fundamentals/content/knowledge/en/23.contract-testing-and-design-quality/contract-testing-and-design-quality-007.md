# Testing Network Errors, Timeouts, Retries, and Uncertain Outcomes

## 1. A Failing Request Does Not Mean the Transaction Failed

Sales system A calls system B's order creation API:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Idempotency-Key: create-order-tenant-a-intent-781
Content-Type: application/json
Accept: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "SKU-501", "quantity": 2 }
  ]
}
~~~

A sets a **5-second read timeout**. After 5 seconds, the HTTP library raises a timeout, so A sees no response. Three possibilities may have occurred:

1. The request **never fully reached B**, and no order was created.
2. B is **still processing**, unknown whether it will commit or fail.
3. B **already committed the order**, yet the response was delayed or lost on the network.

If the client unilaterally transitions state to `FAILED` and POSTs a new order, A may create **two orders for the same business intent**. If the client transitions to `SUCCEEDED`, A may report an order exists when B created nothing. The core problem is **uncertainty about the outcome**.

This is why **API contract testing cannot stop at checking HTTP 200/201 and JSON schemas**. For a reliable integration system, tests must intentionally break connections, trigger timeouts, replay requests, drop responses after COMMIT, and verify **the client recovers properly**.

This lesson belongs to the chapter **“Contract Testing and Design Quality Evaluation”** of the **INTEGRATION_API_FUNDAMENTALS** module. The module's overarching goal is designing APIs as **communication contracts between systems**, spanning request–response, HTTP data, errors, and versioning through security, reliability, performance, and compatibility.

### Learning Outcomes

Upon completing this lesson, you will be able to:

- Classify network errors by **DNS, connect, TLS, body upload, server processing, and response reading stages**.
- Separate **HTTP error responses** from **transport exceptions carrying no HTTP status**.
- Distinguish **operation failure**, **request failure**, and **`UNKNOWN_OUTCOME`**.
- Build fault-injection tests at **pre/post side-effect and COMMIT boundaries**.
- Verify **idempotency keys, business IDs, duplicate suppression, and reconciliation capabilities**.
- Test **retry policies**, including retry conditions, `Retry-After`, backoff, jitter, attempt counts, and overall deadlines.
- Test **race conditions, eventual consistency, 202 Accepted, webhooks, and queue redelivery**.
- Build **test oracles**, metrics, traces, and deterministic CI suites verifying correctness.
- Distinguish real design bugs from random/flaky tests caused by uncontrolled fault injection.

## 2. What Must Contract Testing Prove?

**Contract testing** verifies expectations agreed upon by participating parties. For network resilience, expectations lie not only in schemas, but also in **behavior when communication fails to complete cleanly**.

| Test Layer | Core Question | Example |
| --- | --- | --- |
| **Schema/validation** | Are requests and responses valid per spec? | Field `quantity` is a positive integer |
| **Protocol/HTTP** | Are status codes, headers, and Content-Type right? | 429 includes wait guidance per contract |
| **Behavioral contract** | Does the API handle business scenarios properly? | Same key and payload never create two orders |
| **Failure/recovery contract** | When responses are lost, how are outcomes reconciled? | Lookup by business ID |
| **Concurrency contract** | Do simultaneous attempts cause duplicates? | Unique constraint + idempotency |
| **Operational contract** | Do retries/deadlines/quotas prevent overload? | Max 3 attempts within budget |
| **Security contract** | Do errors and reconciliation preserve permissions? | Cannot look up another tenant's operation |
| **End-to-end outcome** | Are final business side effects right? | Exactly one order/payment per intent |

An API can score 100% on schema tests and still carry a severe defect: a client receives `504 Gateway Timeout`, immediately retries with a fresh key, and creates duplicate orders.

### 2.1. “Error Handled” Does Not Mean “No Error Occurred”

A well-designed system does not force every failure into success. During a 30-minute downstream outage, an acceptable outcome can be:

- Zero wrong side effects created.
- Attempts and load bounded.
- Recording bounded **`PENDING_VERIFICATION`**.
- Enabling lookup and escalation.
- Never marking fake success or fake failure.
- Informing users with wording reflecting actual certainty.

**Correctness matters more than always returning an immediate answer.**

### 2.2. Separate Provider and Consumer Tests

- **Provider tests:** Does the API/worker suppress duplicates, record accurate state, and return the error contract?
- **Consumer tests:** Does the client understand timeouts/504, keep keys stable, look up outcomes, and halt retries properly?
- **Integration/E2E tests:** Together, do both sides preserve business invariants when links drop and messages repeat?

Testing only the server without exercising real SDK behavior can miss recovery bugs living inside the client.

## 3. Three States Never to Conflate: HTTP, Server Execution, and Business State

View an operation along **three axes**:

~~~text
Transport axis:
  OPEN -> RESPONSE_RECEIVED
       -> TIMEOUT
       -> CONNECTION_RESET
       -> CLIENT_CANCELLED

Server execution axis:
  NOT_RECEIVED -> RECEIVED -> VALIDATING -> PROCESSING -> COMMITTED
                                          \-> REJECTED
                                          \-> ABORTED

Business axis:
  NOT_CREATED -> PENDING -> SUCCEEDED
                        \-> FAILED
                        \-> CANCELLED
                        \-> NEEDS_RECONCILIATION
~~~

These states are illustrative, not a mandatory HTTP state machine. **A value on the transport axis does not uniquely determine the business axis.**

| Client Observation | What the Server May Have Done | Safe Client Interpretation |
| --- | --- | --- |
| 201 with valid response | Created resource per contract | Record success per contract |
| 202 with operation ID | Accepted for later processing | Track until terminal outcome |
| 400/422 | Rejected input per contract | Fix request, do not retry blindly |
| 409 | Conflict per business code | Read state/resolution guidance |
| 429 | Quota exceeded | Wait, back off within budget |
| 503/504 | Some component unavailable/timed out | Verify outcome before retrying mutation |
| Read timeout | Unprocessed, in-flight, or committed | **`UNKNOWN_OUTCOME`** |
| Connection reset | Dropped before or after body reached server | Do not infer rollback |
| Client abort | Client stopped waiting | Do not assume business operation cancelled |

### 3.1. `UNKNOWN_OUTCOME` Is an Epistemic State

`UNKNOWN_OUTCOME` means **the client lacks definitive proof of the result**, not a state that must live in the server's DB. While the client does not know, the server may already hold terminal state `SUCCEEDED`.

### 3.2. Terminal States Should Be Clearly Defined

Tests must know when to conclude:

- **`SUCCEEDED`:** business success condition recorded.
- **`FAILED`:** operation ended unsuccessfully per contract; will not silently keep running.
- **`CANCELLED`:** cancelled per promised semantics, not merely cancellation requested.
- **`PENDING/RUNNING`:** still ongoing; needs deadline or tracking.
- **`UNKNOWN`:** observer lacks proof; reconciliation required.

Never reuse the same word `FAILED` for “client gave up,” “HTTP request errored,” and “transaction genuinely failed” when those states differ.

## 4. Fault Map Across Request–Response Stages

An HTTP attempt can fail at many points:

~~~mermaid
flowchart TD
    A["Client prepares intent and request"] --> B["DNS resolve"]
    B --> C["TCP/QUIC connect"]
    C --> D["TLS handshake / HTTP setup"]
    D --> E["Send headers and body"]
    E --> F["Gateway forwards to application"]
    F --> G["Validate, transaction, and downstream"]
    G --> H["COMMIT / side effects"]
    H --> I["Serialize and send HTTP response"]
    I --> J["Client reads complete response"]

    B -.-> X["DNS timeout/error"]
    C -.-> Y["Connect timeout/reset"]
    D -.-> Z["TLS failure"]
    E -.-> P["Write timeout/partial upload"]
    F -.-> Q["Gateway 502/503/504"]
    G -.-> R["Server/DB timeout"]
    H -.-> S["Committed yet response lost"]
    I -.-> T["Read timeout/partial response"]
~~~

**The fault-injection point dictates the expected oracle.** Placing a fault before B receives the body yields a completely different result than placing a fault after COMMIT yet before the client receives the response.

### 4.1. Quick Classification Table

| Failure Point | What Client Typically Sees | Possible Side Effect from This Attempt? |
| --- | --- | --- |
| DNS fails to resolve before connecting | DNS/resolve exception, no HTTP response | Typically HTTP request not sent for this attempt |
| Connect fails before HTTP bytes | Connect timeout/refused | Request not sent over failed connection |
| TLS handshake fails before HTTP send | TLS/certificate exception | Typically app HTTP request not sent; consider 0-RTT edge cases |
| Write timeout | Write exception, no reliable status | **Possibly** partial/full request reached proxy/server |
| Server received body, pre-processing | Timeout/reset | Likely no side effects yet |
| Server mid-commit | Timeout/reset/504 | **UNKNOWN** until reconciled |
| Server committed then response lost | Read timeout/reset | **Side effect occurred**, client lacks proof |
| Client receives partial response | Truncated body/parse error | Server may have completed |
| Proxy times out on upstream | HTTP 504 if client still connected | Upstream may still finish or have committed |

**Never conclude with certainty from the failure stage if the architecture involves proxies, retries, or connection pooling.** For example, an operation sent on an earlier attempt may still be processing when a subsequent attempt hits a DNS error.

## 5. Designing Test Oracles Before Injecting Faults

A **test oracle** is the basis for judging right vs. wrong. Under fault injection, inspecting only client exceptions is insufficient.

Define the business invariant for order creation:

> For an intent `tenant-a + externalOrderId=partner-a-781`, the system creates at most one accepted order per contract; if the response is lost, the client has a path to determine the outcome without minting a new intent.

Oracles can inspect:

- **Committed row count** in test datastore or business lookup endpoint.
- **Side-effect count** at fake payment/shipping providers.
- **Operation status** and state version.
- **Idempotency record** or replay result per contract.
- **HTTP attempts** and idempotency keys actually sent by the client.
- **Event outbox** and logical event count, separate from delivery attempts.
- **Reconciliation outcome** ultimately written by the client to local storage.

### 5.1. Useful Assertion Example

~~~text
Given:
  tenant = A
  externalOrderId = partner-a-781
  idempotencyKey = key-K

When:
  POST create order commits on server
  HTTP response is dropped before reaching client
  client retries/reconciles per contract

Then:
  count(orders where tenant=A and externalOrderId=partner-a-781) == 1
  count(actualCharge for same business intent) <= 1
  client eventually learns orderId or remains PENDING_VERIFICATION
  client never claims "FAILED_NO_ORDER" without evidence
~~~

Adjust assertions to the real contract. For instance, **at most one charge** holds only if the API promises duplicate-charge suppression per intent; if not, tests must surface the design gap instead of assuming it is already solved.

### 5.2. HTTP Status Is Not the Only Oracle

A test expecting 504 can PASS even while the backend creates **two orders** on retry. Verify business invariants via datastore state or fake downstreams.

### 5.3. Evidence Scope Must Be Trustworthy

Never read unauthorized production data to verify tests. Use test tenants, fake services, test-only instrumentation, or authorized contract lookup endpoints. Avoid exposing internal idempotency tables on public APIs solely for testing.

## 6. Placing Fault Injection Points Precisely Before and After COMMIT

Use a **test harness** capable of pausing at explicit checkpoints instead of random sleeps:

~~~text
Checkpoint A: BEFORE_ACCEPT
Checkpoint B: AFTER_ACCEPT_BEFORE_VALIDATE
Checkpoint C: AFTER_VALIDATE_BEFORE_TRANSACTION
Checkpoint D: AFTER_DB_WRITE_BEFORE_COMMIT
Checkpoint E: AFTER_COMMIT_BEFORE_RESPONSE
Checkpoint F: AFTER_RESPONSE_SERIALIZATION_BEFORE_DELIVERY
Checkpoint G: AFTER_NOTIFICATION_ENQUEUED
~~~

Not every endpoint has every checkpoint. In test environments, they deterministically reproduce hard-to-hit failure windows.

### 6.1. Two Opposing Test Cases

**Case A — failure before COMMIT:**

~~~text
Client sends POST with key K
Server reaches BEFORE_TRANSACTION
Harness aborts operation
Oracle:
  no business order committed
  no payment called
  outcome may be retryable only if contract permits
~~~

**Case B — failure after COMMIT:**

~~~text
Client sends POST with key K
Server commits exactly one order
Harness drops HTTP response
Client sees read timeout
Oracle:
  one order exists
  client outcome is UNKNOWN until lookup
  subsequent same-intent retry cannot create second order
~~~

The exact same client exception corresponds to **two different business outcomes**. Hence, a single “timeout” test is insufficient.

### 6.2. Testing Transactions and External Side Effects Separately

If the API writes the DB then calls a shipping provider, checkpoints should include:

~~~text
BEFORE_DB_COMMIT
AFTER_DB_COMMIT_BEFORE_OUTBOX
AFTER_OUTBOX_COMMIT
BEFORE_EXTERNAL_CALL
AFTER_EXTERNAL_ACCEPT_BEFORE_LOCAL_ACK
AFTER_LOCAL_ACK_BEFORE_RESPONSE
~~~

A transactional outbox writes the business record and outbox event **in the same transaction** where suitable; adapt checkpoints to real transaction boundaries. **Never assume atomic commits across DB and external providers.**

## 7. Testing DNS, Connect Timeouts, and TLS Handshakes

Early-stage failures are among the easiest to simulate, yet still require accurate assertions.

### 7.1. DNS

Configure a test resolver to return `NXDOMAIN`, timeout, or `SERVFAIL`. Expectations:

- Client classifies as **DNS failure**, never fabricating HTTP status 500.
- Does not attempt to parse a nonexistent error body.
- Retries only if policy permits and budget remains.
- Never sends credentials to another host as an inferred “fallback.”
- Logs error category without logging raw tokens/secrets.

~~~text
Test DNS_TIMEOUT:
  resolver never returns within 300ms
  expect client error category = NETWORK_RESOLUTION
  expect httpStatus = absent
  expect attempts <= configured budget
  expect no direct app request on unresolved destination
~~~

### 7.2. TCP/Connect

Simulate connection refused or connect timeout. Expect the client not to classify it as server 503 without an HTTP response. Note that if the library performs **automatic retries**, observe total attempts and target hosts tried.

### 7.3. TLS

Simulate expired certificate, hostname mismatch, or handshake failure. Expectations:

- **Never disable TLS validation** to “make retries pass.”
- Distinguish certificate/policy errors from transient network failures.
- Do not retry hundreds of times on an invalid certificate.
- Never transmit tokens to unauthenticated endpoints.
- Emit operational alerts to fix certificates/trust stores.

For protocols supporting **early data/0-RTT**, evaluate replay safety separately when enabled; never assume all TLS handshakes behave identically. For HTTP/2 and HTTP/3, streams and connections have distinct mechanics, yet recovery contracts still hinge on **whether the request reached the application**.

## 8. Testing Partial Body Uploads and Write Timeouts

A `POST` may send a large body. If the client stalls at 60% of the body:

~~~http
POST /v1/batch-orders HTTP/1.1
Content-Type: application/json
Content-Length: 800000

<only first part of payload reaches server>
~~~

Verify:

1. Server never deserializes **truncated JSON** as a valid complete request.
2. Body size limits and request read timeouts exist.
3. Never process a partial payload as **the whole batch** unless a streaming/partial-success contract defines that behavior.
4. If a buffering proxy delivered the **full body** to the server before the client saw a write timeout, the outcome may still be unknown.
5. Aborted uploads clean up temporary resources without leaking connections, files, or cursors.
6. If resumable upload is supported, server/client enforce clear **upload session ID, offset/checksum, and commit rules**.

### 8.1. Content-Length and Chunked Transfer Are Not Business Transactions

HTTP framing helps detect incomplete messages in appropriate cases, yet **does not automatically provide all-or-nothing business atomicity**. If an API intentionally streams items one by one, the contract must specify partial outcomes, checkpoints, and rollback/compensation.

### 8.2. Testing Full Body Reaching Server While Client Thinks Write Failed

With buffering proxies, the server can receive the entire body even if the client disconnects elsewhere. Tests need **server-side observation points**, not just client bytes-written counts.

### 8.3. Deep Smuggling or Header Ambiguity Tests Sit Outside Core Scope

Framing bugs touch security. In this lesson, the focus is **outcome classification and preventing side effects from incomplete requests**; specialized request-smuggling tests require dedicated security scenarios/environments.

## 9. Reading Truncated Responses: Status Arrived Yet Body Is Incomplete

An often-missed failure mode: the client **receives HTTP 201 and headers**, yet the socket closes before the JSON body finishes:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Content-Length: 80

{"orderId":"ord-501","status":"CRE
~~~

Clients should:

- Distinguish **incomplete/truncated responses** from valid JSON responses.
- Never assume `orderId` does not exist because body parsing failed.
- Never POST a brand-new intent to “get the response again.”
- Look up by business ID or idempotency key.
- Respect checksums/lengths/framing when provided.
- Never persist partial bodies as complete business results.

### 9.1. A Success Status Line Is Not Enough for the Client to Know the Business Result

If the body carries `orderId` and was truncated, the client lacks the ID needed to link the result. Still, the server **may have committed** before starting the response. Record **`UNKNOWN_OUTCOME/PENDING_VERIFICATION`** instead of `FAILED_NO_ORDER`.

### 9.2. Streaming

For streamed reports, mid-stream disconnects can leave half-written files. Tests must verify:

- Client marks the file incomplete.
- Does not parse/import 60% of rows as 100%.
- If HTTP Range or session resume is supported, verifies **ETag/checksum/version** per contract.
- Never stitches together bytes from two different resource versions.

If the API does not support resume, the client must redownload per policy rather than faking resume.

## 10. HTTP Error Responses, Proxy Errors, and Errors Without an HTTP Response

### 10.1. Distinction Table

| Observation | Typical Meaning | Testing Note |
| --- | --- | --- |
| **408 Request Timeout** | Server timed out waiting for complete request message | Not a generic code for client read timeouts |
| **425 Too Early** | Server declines processing replay-risky early data | Mostly HTTP early data/0-RTT; do not treat like 429 |
| **429 Too Many Requests** | Caller exceeded rate limit per policy | `Retry-After` may be provided |
| **500 Internal Server Error** | Server hit unexpected condition | Does not prove side effects rolled back |
| **502 Bad Gateway** | Gateway received invalid upstream response | Does not prove operation never ran |
| **503 Service Unavailable** | Server temporarily unable due to overload/maintenance | Bounded retry when safe |
| **504 Gateway Timeout** | Gateway did not receive upstream response in time | Upstream may still be running or committed |
| **499 in proxy logs** | **Non-standard** code logged by some proxies when client closes connection | Client may have received zero HTTP status |
| **Client timeout exception** | SDK/client timed out waiting | **No HTTP status** if no response arrived |
| **TLS/reset/DNS exception** | Transport failure | Never inspect `response.status` when no response exists |

### 10.2. Testing Gateway Timeout After Backend Commit

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Order Service
    participant D as Database
    C->>G: POST /orders key K
    G->>S: Forward request
    S->>D: Transaction create order
    D-->>S: COMMIT succeeds
    Note over S,D: Side effect committed
    G-->>C: 504 Gateway Timeout
    S-->>G: Response 201 arrives too late
    C->>S: GET outcome by key/business ID
    S-->>C: One order already exists
~~~

Valid test outcome: **client does not treat 504 as proof no order was created**, and server does not create a second order on same-intent retry.

### 10.3. Never Fabricate Status Codes for Exceptions

Pseudocode:

~~~text
try:
    response = http.post(...)
    if response.exists:
        handleHttpResponse(response.status, response.headers, response.body)
catch NetworkTimeout:
    handleOutcomeUnknown()
    # Never set httpStatus = 504 when client received no response from gateway
~~~

An SDK may define distinct exceptions for HTTP `504` responses vs. **read timeouts**; contract tests should cover both paths.

## 11. Client Disconnects, Aborts, and Deadlines Do Not Auto-Cancel Business Work

A client cancels a request or triggers a cancellation token:

~~~javascript
const controller = new AbortController();

async function fetchStatus(operationId) {
  return fetch("/v1/operations/" + encodeURIComponent(operationId), {
    signal: controller.signal
  });
}

// User leaves the status screen:
controller.abort();
~~~

This JavaScript example **stops waiting on the client**. There is no guarantee `controller.abort()` rolls back a committed server transaction or cancels an accepted background job.

### 11.1. Four Distinct Tests

| Test | Expectation |
| --- | --- |
| Abort in-flight GET query | Client stops waiting; server may abort cancellable work and free resources |
| Abort POST before sending | Sends no HTTP attempt if aborted early enough; tests verify implementation behavior |
| Abort POST after server COMMIT | Business state persists; client must reconcile |
| POST business cancellation endpoint | Follows `CANCEL_REQUESTED/CANCELLED` state machine, distinct from network abort |

### 11.2. Per-Attempt Timeout vs. Overall Deadline

Example:

~~~text
perAttemptTimeout = 5 seconds
overallDeadline = 12 seconds
maxAttempts = 3
backoff = exponential with jitter
~~~

If attempt 1 takes 5s, backoff takes 3s, and attempt 2 takes 5s, the total already exceeds 12s. Clients must **honor the overall deadline** rather than granting each attempt an independent budget that stretches operations unboundedly.

### 11.3. Deadline Propagation Needs a Policy

Servers may propagate remaining time downstream, yet must never blindly trust huge caller deadlines. Tests must verify clamping against **server maximums, business deadlines, and internal budgets**, ensuring request cancellation never deletes durably accepted background jobs.

## 12. Retry Safety: HTTP Methods and Business Semantics Are Separate Layers

| Method | HTTP Semantics | Considerations When Retrying After Network Errors |
| --- | --- | --- |
| **GET/HEAD** | Safe, idempotent per HTTP | Quotas, consistency, caches, resource freshness |
| **PUT** | Idempotent per HTTP | Versions/preconditions, overwriting newer data, auxiliary side effects |
| **DELETE** | Idempotent per HTTP | Subsequent response may be 404 even though target state holds |
| **POST** | Not idempotent by default | Duplicate orders/charges unless protected |
| **PATCH** | Not idempotent by default | Merge/replace, lost updates, version checks |
| **POST cancel** | Semantics depend on business contract | Avoid duplicate refund/cancel operations on retry |

**HTTP idempotency does not mean identical responses** or zero logging/billing side effects. It refers to the intended server-state effect of repeating identical requests under the method's standard conditions.

### 12.1. Testing Different Responses with Right Outcomes

For instance, the first DELETE may return `204`, while a retry on the same URI returns `404`. If the resource is deleted, the **idempotent effect** still holds; contracts must define how clients interpret 404 on retry.

### 12.2. PUT with ETag

PUT is normally idempotent, yet when using `If-Match` to prevent lost updates, retrying with an old ETag after the first attempt succeeded can return `412 Precondition Failed`. **Never treat 412 as proof the first attempt failed**; re-GET to inspect the new resource state.

### 12.3. POST with Idempotency-Key

A provider can make a POST **operation idempotent** via keys and appropriate storage. Tests must verify the implementation rather than assuming the header alone guarantees it.

## 13. Retry Decision Matrix by Outcome and Operation Type

| Observation | GET Status | Keyed Create POST | Unkeyed Create POST |
| --- | --- | --- | --- |
| DNS/connect failure pre-send | Bounded retry | Retry same intent/key per policy | Consider only if guaranteed unsent |
| Read timeout | Bounded GET retry | Lookup by key/business ID, then safely retry if needed | **Do not retry blindly**; reconcile or escalate |
| HTTP 429 | Backoff per Retry-After/quota | Backoff, preserve key, check outcome if needed | Avoid bursts; duplicate risk remains |
| HTTP 503 | Bounded retry | Check outcome and idempotency | Do not assume uncommitted |
| HTTP 504 | Bounded GET retry | **UNKNOWN**, reconcile | **UNKNOWN**, high duplicate risk |
| HTTP 400/422 | Usually fix request | Fix request; new key for new intent per policy | Fix request |
| HTTP 409 | Inspect error code and state | Distinguish idempotency conflict vs. business conflict | Do not blindly retry |
| HTTP 401/403 | Fix auth/permissions | Never retry unchanged infinitely | Never retry unchanged infinitely |

This matrix is directional; **retries must follow the exact contract and side-effect boundaries**. A GET lacking authorization might return 404 to hide existence; that is not a network error.

### 13.1. Test “Classify Before Retry”

Important assertion:

~~~text
Given:
  HTTP 422 with code INVALID_QUANTITY
When:
  client handles response
Then:
  no automated retry with identical invalid payload
  client displays actionable validation issue
~~~

### 13.2. Test “Timeout Without Body/Status”

~~~text
Given:
  socket read times out before HTTP response is available
When:
  client handles exception
Then:
  client does not invent HTTP 500 or 504
  client records UNKNOWN_OUTCOME for non-idempotent mutation
  client starts safe reconciliation
~~~

## 14. Retry-After, Backoff, and Jitter: Must Be Tested with a Fake Clock

An API may return:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.net/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429
}
~~~

`Retry-After: 30` means **30 seconds**. It can also be an HTTP-date:

~~~http
Retry-After: Sat, 28 Nov 2026 01:00:00 GMT
~~~

Clients need explicit rules for parsing valid headers, capping waits, handling clock skew, deadlines, and retry conditions.

### 14.1. Exponential Backoff

~~~text
baseDelay = 1 second
maxDelay = 30 seconds

cap(attempt) = min(maxDelay, baseDelay * 2^(attempt - 1))
~~~

### 14.2. Full Jitter

~~~text
sleep(attempt) = random(0, cap(attempt))
~~~

Jitter policies have many variants. **Jitter does not mean infinite retries**; max attempts, overall deadlines, quotas, and cancellation still apply.

### 14.3. Using Fake Clock + Deterministic Randomness

Instead of waiting 30 real seconds in tests:

~~~text
fakeClock = 2026-11-27T00:00:00Z
randomSequence = [0.25, 0.50, 0.75]

When 429 Retry-After: 30
Then retry is scheduled no earlier than effective policy delay
And no retry occurs after overall deadline
And maxAttempts is respected
~~~

If the contract states **always respect Retry-After as a floor**, jitter must never schedule a retry earlier than that floor. If policy differs, publish and test the exact rule—for example, `max(retryAfterDelay, randomizedBackoff)`.

### 14.4. Test Malformed Headers

Some servers/proxies return syntactically invalid or huge `Retry-After` values. Clients need **ignore/fallback/cap** policies instead of overflowing, sleeping forever, or retrying immediately at high rates.

## 15. Calculating Retry Budgets and Avoiding Cross-Layer Amplification

If the SDK retries 3 times, the gateway retries 3 times, and the service retries downstream 3 times, one request can trigger **far more calls than expected**.

~~~text
Client SDK        x3
  Gateway         x3
    API -> Payment x3

Potential downstream attempts: 3 * 3 * 3 = 27
~~~

This is a **simple upper-bound model** when every layer runs 3 attempts per call without early cutoff. Real systems limit retries via budgets, policies, and error classes.

### 15.1. Contract Tests Must Measure Total Observed Requests

Configure a transient downstream failure and count:

- Client sends.
- Gateway forwards.
- Handler executions.
- Downstream calls.
- Actual side effects created.

Asserting `clientAttempts == 3` is insufficient if the gateway quietly retries and sends 9 attempts downstream.

### 15.2. Retry Ownership

Assign **the layer responsible for retries** per operation:

- SDK can retry safe GETs or transient connect errors per policy.
- Gateway can retry a safe subset before forwarding upstream, never blindly retrying unsafe mutations.
- Service can retry read-only DB queries or idempotent downstream calls within limits.
- Background jobs manage their own retries and idempotency.

No single policy fits every layer. **Retry coordination** prevents retry storms and duplicate side effects.

### 15.3. Rate Limits and Circuit Breakers

Under overload, retries amplify load. Tests should measure 429/503, concurrency caps, backpressure, and recovery time. When a circuit breaker opens, it must fail cleanly without hammering downstream.

## 16. Idempotency: Test Exactly What Was Designed

An `Idempotency-Key` header is just **data**. The contract defines:

- Key scoping by **tenant, client, endpoint, or operation type**.
- Key retention (**TTL/retention**).
- Criteria for **two payloads sharing the same intent**.
- Status/error code when same key has a different payload.
- Race handling when initial intent is still in flight.
- Whether replay returns **initial snapshot** or **current operation state**.
- Which errors bind to keys and when retries are allowed.
- How the receiver coordinates keys, unique constraints, and external side effects.

### 16.1. Core Idempotency Test Set

| Test | Oracle |
| --- | --- |
| Same key, same payload sent sequentially | One business effect |
| Same key, same payload concurrently | Zero duplicates despite concurrency |
| Same key, different payload | Conflict per contract, original intent unaltered |
| Different key, same business ID | Unique constraint/policy decides, no accidental duplicates |
| Same key, different tenant | Properly scoped, no cross-tenant leak |
| Initial response lost after commit | Retry recognized, returns matching outcome/operation |
| Key near TTL expiry | Deduplicated within retention; post-TTL follows policy |
| Server restarts between key write and effect | No unrecoverable “key recorded without effect” state |
| Payment provider timeout | Zero double charges on retry of same payment intent |
| Client intentionally starts new intent | Uses fresh key per contract rather than misusing old key |

### 16.2. Testing Races with a Barrier

~~~text
Test TWO_CONCURRENT_POSTS_SAME_KEY:
  prepare two HTTP requests with same key K and identical body
  pause both before idempotency reservation
  release concurrently
  wait for terminal state

Assert:
  one logical operation/one order by business intent
  second request gets documented replay/in-progress response
  no duplicate external charges
~~~

Use a **barrier/latch** instead of `sleep(10ms)` for reproducibility.

### 16.3. Do Not Equate Request ID with Idempotency Key

- `requestId`: traces **one HTTP attempt**, typically changing on every retry.
- `idempotencyKey`: identifies **one business intent** across attempts.
- `operationId`: identifies accepted server-side work.
- `externalOrderId`: caller's business identifier for reconciliation.

Tests must verify IDs link together without conflating their roles.

## 17. Recovering from UNKNOWN Outcomes: Designing and Testing Every Branch

Suppose a client times out after POST. A suggested recovery flow:

~~~mermaid
flowchart TD
    A["POST without certain response"] --> B["Record UNKNOWN_OUTCOME"]
    B --> C["Lookup by operationId, business ID, or key per contract"]
    C --> D{"Outcome found?"}
    D -->|"SUCCEEDED"| E["Record result, do not recreate"]
    D -->|"Definitive FAILED"| F["Classify error, fix request or new intent"]
    D -->|"RUNNING/QUEUED"| G["Track within deadline"]
    D -->|"NOT_FOUND/unsynced"| H["Check consistency, retention, and re-lookup"]
    D -->|"Unverifiable"| I["Keep pending, escalate, or reconcile manually"]
    H --> C
    G --> C
~~~

Illustrative flow. **`NOT_FOUND` does not automatically prove the original request never arrived**, especially if status stores are eventually consistent, replicas lag, operation ID was never received, or key retention expired.

### 17.1. Testing Lookup by Business ID

~~~http
GET /v1/orders/by-client-reference/partner-a-781 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord-501",
  "externalOrderId": "partner-a-781",
  "status": "CREATED"
}
~~~

No single standard lookup URI fits every API. Test the **actual contracted endpoint**, tenant scoping, and timing when records become visible.

### 17.2. Lookup Returns 404 Right After COMMIT

If a read replica lags:

~~~text
t0: write primary committed
t1: client timeout
t2: lookup via lagging replica -> 404
t3: replication catches up
t4: lookup -> 200 SUCCEEDED
~~~

The client must not POST a new intent just because `t2` returned 404, unless the contract proves **no operation was accepted** under a sufficiently strong consistency mechanism.

### 17.3. Recovery Has a Deadline and Escalation Path

If the outcome cannot be verified within the published window, the client needs `PENDING_VERIFICATION` (or equivalent) plus escalation. **Avoid infinite polling/retry loops**, and never mark FAILED when the deadline expires while the server may still finish.

## 18. Testing Asynchronous 202, Status Endpoints, and Webhooks

An API may return:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-701
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-701"
}
~~~

For long-running jobs, test independently:

1. `202` means **accepted**, never mark SUCCEEDED immediately.
2. Operation persisted durably per contract before the server promises acceptance.
3. GET status can return `200 + RUNNING` or `200 + FAILED`.
4. Client polls honoring intervals, budgets, and rate limits.
5. Network timeout during GET status never recreates the job.
6. Webhook arriving **before the client sees new status on a replica** has a reconciliation policy.
7. Repeated webhooks are deduplicated by event ID.
8. Out-of-order webhooks never revert terminal states back to RUNNING.
9. Client aborting the initial HTTP request does not auto-cancel the background job unless contracted.
10. Business cancellation distinguishes `CANCEL_REQUESTED` from `CANCELLED`.

### 18.1. Testing Lost Delivery Acknowledgements

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Webhook receiver
    participant DB as Durable inbox
    S->>R: POST eventId=evt-901
    R->>DB: INSERT evt-901 COMMIT
    R--xS: 204 response lost
    S->>R: Retry same eventId=evt-901
    R->>DB: Duplicate recognized
    R-->>S: 204 No Content
~~~

Oracle: **one business effect** across multiple delivery attempts.

### 18.2. Testing Worker Crash After COMMIT Before Queue Ack

Queues can redeliver messages. Tests must confirm workers do not re-run dangerous side effects, never revert terminal status to RUNNING, and emit no unnecessary duplicate logical events.

## 19. Testing Timing Contention Points

The hardest bugs often emerge only under concurrency:

- Client retries right as the first request reaches COMMIT.
- Two instances receive the same `Idempotency-Key` simultaneously.
- Operation status writes SUCCEEDED at the same instant a cancel request arrives.
- Webhook arrives before a read replica catches up.
- Worker crashes after downstream accepts an operation yet before writing local status.
- Cache returns a stale ETag just as the client sends `If-Match`.
- Rate limiter updates quotas during a retry burst.

### 19.1. Use Barriers to Control Races

~~~text
prepare request A and B with same intent
pause A just before commit
start B, pause before key reservation
release both at the same logical instant
observe transaction outcomes and generated effects
~~~

Tests relying on `sleep(100)` flake because CI machine speeds fluctuate.

### 19.2. Use Compare-and-Set for State

Example SQL transition check:

~~~sql
UPDATE operations
SET status = 'SUCCEEDED',
    version = version + 1
WHERE id = :operationId
  AND tenant_id = :tenantId
  AND status = 'RUNNING'
  AND version = :expectedVersion;
~~~

If `affectedRows=0`, the caller must re-read state per policy. Concurrency tests should confirm no two conflicting terminal outcomes occur for one operation. **DB CAS does not auto-rollback external charges**; downstream idempotency/reconciliation is still required.

### 19.3. Testing Stale Events

~~~text
Given: receiver state version=9, status=CANCELLED
When: delayed webhook version=8, status=RUNNING arrives
Then: no stale overwrite
And event is deduped/ignored or reconciled according to contract
~~~

**Resource versioning** and snapshots/deltas must be specified; never assume timestamps alone establish strict ordering.

## 20. Test Plan Table: Every Fault Needs a Timing Point, Trigger, and Oracle

A test case saying **“network timeout”** is too vague. Specify at minimum:

| Field | Question |
| --- | --- |
| **Test ID** | How is the test case identified? |
| **Precondition** | What state are DB, queues, credentials, and business IDs in? |
| **Client operation** | Method, endpoint, headers, payload, SDK version? |
| **Fault point** | Before send, mid-body, pre-COMMIT, post-COMMIT, pre-response...? |
| **Fault type** | Delay, drop, reset, partial body, 429, 503, 504, crash...? |
| **Duration / trigger** | How long does the fault last or after which event? |
| **Expected client behavior** | How does it retry/lookup/wait/stop/escalate? |
| **Expected provider behavior** | How does it commit transactions, idempotency, errors, status? |
| **Business invariant** | How many orders/charges/events may exist? |
| **Observability** | Which traces/metrics/logs provide evidence? |
| **Cleanup** | How are synthetic data and fault injectors reset afterward? |

### 20.1. A Complete Test Case Example

~~~yaml
testId: NET-POST-AFTER-COMMIT-001
description: Lost response after order committed
environment: isolated-integration
preconditions:
  tenant: tenant-a
  clientReference: partner-a-781
  idempotencyKey: key-K
  existingOrdersForIntent: 0
action:
  method: POST
  path: /v1/orders
fault:
  checkpoint: AFTER_COMMIT_BEFORE_RESPONSE
  type: DROP_RESPONSE
expect:
  clientTransportOutcome: TIMEOUT_OR_RESET
  clientBusinessKnowledge: UNKNOWN_UNTIL_RECONCILED
  maxCommittedOrders: 1
  safeReconciliation: true
  stableIdempotencyKeyAcrossRetry: true
  noDuplicateExternalCharge: true
cleanup:
  removeTestTenantData: true
  restoreFaultControls: true
~~~

This is an **illustrative test case schema**, not a standard format defined by HTTP/OpenAPI. Assertions must match the **API's agreed specification**.

### 20.2. Do Not Assert Only One Possible Response Branch

The exact same test can validly conclude with:

- Client looks up the order and records SUCCEEDED.
- Client remains PENDING_VERIFICATION when lookup also fails, yet **creates no duplicate**.
- Provider ultimately records FAILED with proof of non-commit, allowing the client to start a fresh intent per policy.

**Test oracles should permit all contract-valid outcomes**, rather than over-constraining on unstable network timing.

## 21. Designing a Fault-Injection Harness in Isolation

A **fault-injection harness** controls or observes traffic across client, gateway, API, database, and downstreams to reproduce failures.

~~~text
Client under test
      |
      v
Controllable HTTP Proxy / Fake Transport
      |
      v
API under test
      |
      +--> Fault checkpoints in test instrumentation
      |
      +--> Test Database
      |
      +--> Fake Payment / Fake Shipping
      |
      +--> Test Queue / Outbox
      |
      +--> Trace + Assertion Collector
~~~

### 21.1. Useful Fault Types

| Injected Fault | Objective |
| --- | --- |
| **Delay** | Push response past client deadline |
| **Drop** | Drop response or message at exact point |
| **Reset** | Abruptly close connection |
| **Partial write** | Transmit only part of request/response bytes |
| **HTTP injection** | Simulate 429/503/504, valid or malformed `Retry-After` |
| **Process crash** | Kill worker post-COMMIT/pre-ack |
| **Network partition** | Isolate client or service from downstream |
| **DB latency/failure** | Test cancellation/transactions and deadlines |
| **Queue redelivery** | Test duplicate messages |
| **Clock skew** | Test HTTP-date Retry-After, token/lease expiries |
| **Concurrent release** | Fire multiple attempts at one race point |

Use these techniques only in **authorized, controlled test environments**. Never inject random faults into production or real partner systems without proper safeguards and approvals.

### 21.2. Proxy Faults vs. Application Faults

A proxy can drop a response **after the application commits**, ideal for testing UNKNOWN_OUTCOME. Yet to pause a worker **right before COMMIT**, you need application or database test hooks/checkpoints, since proxies cannot see transaction progress.

### 21.3. Test Hooks Must Stay Isolated from Production Behavior

If internal endpoints pause execution pre-commit, ensure:

- Present only in test builds/environments or strictly gated by controls.
- Public clients cannot manipulate side effects of other requests.
- Fault-injection tools never log sensitive payloads.
- Faults have timeouts and auto-cleanup.
- Injection endpoints never become denial-of-service vectors in production.

### 21.4. Every Test Needs a Clean Environment

If an earlier test leaves behind idempotency records or operations, later tests can skew and misreport. Use **unique tenants, keys, and business IDs per test run**, controlled cleanup, or test database snapshots.

## 22. Fake Clocks, Deterministic Schedulers, and Test Doubles

Retry tests using real `sleep(30s)` are slow and flaky. Extract clock/scheduler abstractions to verify retry timing without waiting wall-clock time.

### 22.1. Illustrative Interfaces

~~~typescript
interface Clock {
  nowMillis(): number;
}

interface Scheduler {
  sleepMillis(duration: number): Promise<void>;
}

interface RandomSource {
  nextUnit(): number; // [0, 1)
}

interface HttpTransport {
  send(request: ApiRequest): Promise<ApiResponse>;
}
~~~

These are **conceptual interfaces**; `ApiRequest` and `ApiResponse` follow the real SDK. A testable client accepts these dependencies externally, allowing retry policies to be tested independently of real networks.

### 22.2. Testing Delays with a Fake Clock

~~~text
Given:
  fakeClock.now = T0
  attempt 1 returns HTTP 429 Retry-After: 30
  overallDeadline = T0 + 60 seconds

When:
  client schedules next attempt

Then:
  scheduledAt >= T0 + 30 seconds
  no busy loop
  no request is sent before allowed delay
  no attempt after overallDeadline
~~~

If the implementation supports cancellation during backoff, verify the cancelled scheduler **sends no further requests**.

### 22.3. Seeded Randomness

Jitter depends on random numbers. In unit tests, supply a **fixed seed or fake random sequence** so assertions reproduce deterministically. In production, use an appropriate technical random source; **never seed jitter from secrets or tokens**.

### 22.4. Do Not Equate Job Execution Time with Fake Clocks

Fake clocks control retry/poll scheduling, yet real DBs or queues advance in wall-clock time. In integration tests, use explicit synchronization points; never assume a worker finished merely by advancing a fake clock 5 minutes.

## 23. Distinct Roles of Unit, Component, Integration, E2E, and Chaos Tests

| Layer | Best Used For | Limitations |
| --- | --- | --- |
| **Unit** | Retry decisions, Retry-After parsing, delays, status classification | Does not see server side effects |
| **Component** | SDK with fake transport, API handler with fake downstreams | May bypass real proxies/DBs |
| **Integration** | Application + DB/queue + controllable proxy | Slower, harder to reproduce all network conditions |
| **Consumer-driven contract** | Request/response/error compatibility expectations | Does not cover all production behaviors |
| **E2E** | Business workflows across multiple services | Harder to isolate faults; complex oracles |
| **Controlled resilience/chaos** | Cascading failures, backpressure, recovery | Requires guardrails, observability, and kill switches |

### 23.1. Do Not Use Chaos Testing to Replace Unit Tests of Retry Logic

If a retry function miscalculates `Retry-After`, test it with a fast, deterministic fake clock. Random network chaos tests struggle to prove header-parsing edge cases.

### 23.2. Do Not Use Unit Tests to Prove Duplicate-Free Transactions

A unit test mocking a DB to always succeed never tests **atomic reservation/idempotency** under real concurrency. Integration tests with representative DB/queue semantics are needed.

### 23.3. Consumer-Driven Tests Are Partial, Not Absolute Assurance

A consumer expecting 201 + orderId will catch switching to 202; yet without expectations covering timeout retries, contract tests can stay green while clients create duplicate orders. **Contract tests must extend to failure behavior.**

## 24. Property-Based and Metamorphic Testing for Resilient Systems

Instead of testing only one key and two requests, generate many failure sequences and verify **invariants** always hold.

### 24.1. Strong Invariants to Measure

- **Never create more than one business entity** per intent when contracted for idempotency.
- **Never transition from terminal SUCCEEDED to RUNNING** on stale events.
- **Never exceed maxAttempts/overallDeadline**.
- **Never retry an unchanged 422 validation request**.
- **Never send credentials to unauthenticated hosts**.
- **Never treat timeouts as proof of rollback**.
- **Never apply tenant B's business update to tenant A**.
- **Never duplicate charges on repeated deliveries/retries**.

### 24.2. Metamorphic Relations

Repeating **the same intent and same idempotency key** N more times must yield the same contracted business result as executing once, even as HTTP attempt counts differ.

~~~text
run(intent K, attempts = 1) -> orderCount = 1
run(intent K, attempts = 2) -> orderCount = 1
run(intent K, attempts = 20) -> orderCount = 1
~~~

Runs must have isolated test states or well-defined shared business intents so they do not interfere.

### 24.3. Generating Diverse Event Orderings

~~~text
Sequence A: POST, COMMIT, RESPONSE, webhook
Sequence B: POST, COMMIT, timeout, retry, webhook
Sequence C: POST, COMMIT, webhook, delayed response
Sequence D: POST, COMMIT, webhook retry, consumer GET
Sequence E: POST, timeout, lookup 404 due lag, lookup 200
~~~

When contracts promise the same **final business outcome** per intent, all valid sequences must converge to the exact same result without duplicating side effects.

### 24.4. Do Not Force Every Transformation to Expect Identical Results

If payloads change, keys differ, permissions change, or deadlines expire, outcomes legitimately differ. Property tests must match **contract semantics**, never asserting “every request to the same URI is equivalent.”

## 25. Error Contract Testing and OpenAPI: What Can Be Specified?

An OpenAPI specification can enumerate responses:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API Reliability Contract
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create order with idempotency protection
      security:
        - clientOAuth: [orders:create]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: >
            Keep stable for the same business intent across retries.
            Scope and retention are published in the API guide.
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId, items]
              additionalProperties: false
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
          content:
            application/json:
              schema:
                type: object
                required: [orderId, status]
                properties:
                  orderId:
                    type: string
                  status:
                    type: string
        "202":
          description: Accepted for later processing
          headers:
            Location:
              schema:
                type: string
        "409":
          description: Business or idempotency conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        "422":
          description: Invalid request
        "429":
          description: Quota exceeded
          headers:
            Retry-After:
              schema:
                type: string
        "503":
          description: Service temporarily unavailable
        "504":
          description: Gateway timeout if response received from gateway
  /v1/operations/{operationId}:
    get:
      summary: Read operation status
      security:
        - clientOAuth: [orders:read]
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Operation may be QUEUED, RUNNING, SUCCEEDED, or FAILED
          content:
            application/json:
              schema:
                type: object
                required: [operationId, status]
                properties:
                  operationId:
                    type: string
                  status:
                    type: string
                    enum: [QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED]
                  result:
                    type: object
        "404":
          description: Operation not found or hidden
components:
  securitySchemes:
    clientOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            orders:create: Create orders
            orders:read: Read orders and operations
  schemas:
    Problem:
      type: object
      required: [type, title]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
~~~

**This is an illustrative OpenAPI spec**, omitting full error schemas, headers, and operation lifecycles. `code` is an API extension member, not a mandatory member of RFC 9457.

### 25.1. OpenAPI Cannot List Every Network Exception as a Status Code

A client read timeout occurs **without any HTTP response**; you cannot simply invent `"599": Client timeout` as a server response and consider it specified. Document **SDK exception models and recovery behavior** outside OpenAPI schemas.

### 25.2. Semantics Require Prose and Tests

OpenAPI shows an Idempotency-Key header exists, yet **does not guarantee atomicity**, TTL, payload matching, or when an operation counts as accepted. Those need documentation and contract/integration tests.

### 25.3. Problem Details Needs Exact Tests

Example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.net/problems/idempotency-conflict",
  "title": "Idempotency key reused with different payload",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED"
}
~~~

Test that response status/body stay consistent, error codes are stable, and no stack traces/credentials/PII appear; clients must never parse `title` prose to decide retries.

## 26. Security When Testing Network Errors and Reconciliation

Network errors can tempt teams to “temporarily relax” guards while debugging. Tests must prove **resilience never compromises authentication or authorization**.

### 26.1. Tokens, TLS, and Retries

- Never disable certificate validation on TLS handshake errors.
- Never forward tokens to another host on DNS/redirect fallback.
- On 401 from expired tokens, refresh credentials per policy and retry within limits.
- On 403 from missing scope/tenant, never escalate privileges or probe resource IDs.
- Never log raw `Authorization`, Cookies, API keys, or webhook HMAC secrets in traces.

### 26.2. Tenant Isolation in Idempotency and Lookups

Test:

~~~text
Given:
  tenant A uses idempotency key "K"
  tenant B also uses idempotency key "K"

When:
  A and B perform authorized independent operations

Then:
  no cross-tenant collision outside the declared key scope
  A cannot inspect B operation via key/business reference
  B cannot read A result or secret metadata
~~~

If a contract defines global keys, scoping must be designed accordingly, yet **never return tenant B's result to A merely due to key collision**.

### 26.3. Never Turn Test Hooks into Attack Endpoints

Fault-injection endpoints, fake credentials, and internal DB-inspection APIs must remain restricted to test environments, never accidentally deployed publicly.

### 26.4. Privacy When Observing UNKNOWN Outcomes

A trace may need `requestId`, `operationId`, `clientId`, `errorCategory`, and status, yet never raw payment payloads, card numbers, addresses, or personal data. **Use synthetic data and redaction** in test artifacts.

## 27. Performance Testing, Backpressure, and Retry Storms

When a downstream slows down, client retries can slow it further. Single-request tests never expose this amplification.

### 27.1. Illustrative Load Model

~~~text
Normal traffic: 100 requests/s
Downstream p99 latency: 500 ms
During fault: latency rises to 8 s
Client timeout: 3 s
Client retries: 3 attempts without jitter
Potential request attempts: up to ~300 requests/s
~~~

This is a simple model, not measured data. In practice, attempts overlap and multi-layer retries compound load further.

### 27.2. Testing with Safe Limits

Instead of pushing uncontrolled load:

1. Create a synthetic workload with a fixed quota.
2. Increase downstream latency within permitted limits.
3. Observe retry counts, queue depth, concurrency, 429/503, and recovery time.
4. Verify backoff+jitter/circuit breakers bound load.
5. Restore downstream and measure whether the system recovers cleanly.
6. Confirm zero business duplicates or stuck operations remain after the incident.

### 27.3. SLOs and Deadlines

A server returning 200 after 30 seconds looks “successful” in backend logs while **the client timed out at second 5**. Quality tests must measure **client-perceived outcomes** against API deadlines/commitments.

### 27.4. Retry Queues Must Avoid Thundering Herds on Recovery

If thousands of queued jobs fire simultaneously the instant downstream recovers, a second overload occurs. Tests must verify jitter, rate limiting, batch sizing, fairness, and priority where needed.

## 28. Observability: Connecting Request Attempts to Business Operations

Troubleshooting network-error tests requires **multi-layer correlation data**:

~~~text
HTTP attempt:
  requestId = req-901
  transportOutcome = READ_TIMEOUT
  observedHttpStatus = none

Business operation:
  operationId = op-701
  idempotencyKeyHash = [redacted/hashed reference]
  businessOutcome = SUCCEEDED
  orderId = ord-501

Client reconciliation:
  intentId = partner-a-781
  knowledgeState = UNKNOWN -> SUCCEEDED
~~~

Never log raw idempotency keys if keys could act as sensitive signals; log hashed/redacted references per policy.

### 28.1. Useful Metrics

| Metric | What It Measures |
| --- | --- |
| DNS/connect/TLS/read/write errors | Which transport layer dominates errors |
| Gateway 502/503/504 rates | Whether upstream/proxy has issues |
| Client unknown outcome rate | How many mutations require reconciliation |
| Reconciliation success/latency | How long outcome lookup takes |
| Duplicate prevention hits | How many attempts were deduplicated |
| Retry attempts per intent | Whether retry amplification is happening |
| Retry budget exhaustion | Whether the system halts on budget |
| 429 and Retry-After adherence | Whether clients respect rate limits |
| Business side effects per intent | Non-duplication invariant |
| Stuck operation age | Whether jobs linger in PENDING/RUNNING |
| Queue redelivery/inbox duplicates | Whether events/workers process safely |
| Compensation backlog | Whether side effects require compensating work |
| p95/p99 latency and recovery | Whether failures push latency past deadlines |

### 28.2. Structured Log Example

~~~json
{
  "event": "api.client.reconciliation.completed",
  "requestId": "req-901",
  "operationId": "op-701",
  "clientApplication": "partner-a-orders",
  "transportOutcome": "READ_TIMEOUT",
  "observedHttpStatus": null,
  "businessOutcome": "SUCCEEDED",
  "recoveryMethod": "LOOKUP_BY_CLIENT_REFERENCE",
  "retryCount": 0
}
~~~

`observedHttpStatus=null` shows the client **received no HTTP response**. Never log a fake 504 for a client-side SDK timeout.

### 28.3. Never Infer Consistency from Log Ordering

In distributed systems, clock skew and buffering reorder logs. Use **correlation IDs, event sequences/versions, and transaction evidence** to establish actual side effects.

## 29. End-to-End Scenario: Order Payment with Lost Response

System A calls payment service B to **capture payment**. This is high-risk: uncontrolled retries can cause **double charges**.

### 29.1. Illustrative Contract

~~~http
POST /v1/payments HTTP/1.1
Host: payments.example.net
Authorization: Bearer <access-token>
Idempotency-Key: pay-tenant-a-order-781
Content-Type: application/json

{
  "merchantReference": "partner-a-781",
  "amountMinor": 150000,
  "currency": "VND"
}
~~~

Illustrative success response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/payments/pay-501

{
  "paymentId": "pay-501",
  "status": "SUCCEEDED",
  "merchantReference": "partner-a-781"
}
~~~

`amountMinor` and minor units are **conventions of the example API**, not universal rules across all currencies; `150000` must follow the real payment contract.

### 29.2. Failure After Provider Commit

~~~mermaid
sequenceDiagram
    participant A as Merchant A
    participant B as Payment API B
    participant P as Processor
    participant DB as Payment DB
    A->>B: POST /payments + key K
    B->>P: Charge with external idempotency/reference
    P-->>B: Charge accepted, id pay-501
    B->>DB: COMMIT SUCCEEDED + external reference
    DB-->>B: COMMIT OK
    B--xA: 201 response dropped
    Note over A: A observes READ_TIMEOUT
    A->>B: GET payment outcome by merchantReference/key
    B-->>A: SUCCEEDED pay-501
~~~

B must use idempotency/lookup contracts matching the real processor; a local DB alone cannot prevent external double charges if outbound calls resend under a new intent.

### 29.3. Illustrative Test Cases

| Test | Injected Fault | Oracle |
| --- | --- | --- |
| PAY-01 | DNS fails before HTTP | Zero payment requests from that attempt |
| PAY-02 | Write timeout after proxy buffer | Do not conclude uncharged; reconcile |
| PAY-03 | Processor accepts charge then B times out | No double-charge when B retries/looks up |
| PAY-04 | B commits then 201 response lost | A records UNKNOWN then resolves pay-501 |
| PAY-05 | A retries same key + body | One charge per intent |
| PAY-06 | A retries same key + different amount | Conflict, zero additional charge |
| PAY-07 | Two concurrent POSTs with same key | One charge/operation per contract |
| PAY-08 | GET lookup replica lag returns 404 | A does not immediately create new intent |
| PAY-09 | Processor stays unknown for 20 minutes | A marks pending/escalates, no fake failure |
| PAY-10 | Webhook SUCCEEDED redelivered | A does not record payment twice |
| PAY-11 | HTTP 429 during A's reconciliation | A backs off without flooding |
| PAY-12 | Tenant B guesses A's merchantReference | A's payment never disclosed |

### 29.4. When Tests Reveal Missing Idempotency

If the processor lacks idempotent external charges and B has no post-timeout lookup path, **that is a design gap to surface**, not something a client retry policy can fully fix. It may require **unique business references, intermediate states, reconciliation workflows, and manual review**.

### 29.5. Test Conclusions Must Reflect Real Boundaries

Do not demand a system “guarantee global exactly once” via queues or headers alone. Define the **guarantee boundary**—especially between B and the processor—then test each side effect and recovery state.

## 30. Comprehensive Acceptance Test Matrix

This matrix is a starting point for an integration API supporting mutations, status lookups, and retries. Adapt every cell to the actual contract.

| ID | Scenario | Acceptance Evidence |
| --- | --- | --- |
| N-01 | DNS NXDOMAIN | No fake HTTP status; right error category |
| N-02 | DNS timeout | Bounded attempts/budget |
| N-03 | TCP connect refused | No attempt to parse nonexistent response |
| N-04 | Invalid TLS certificate | Never disables verify/never retries infinitely |
| N-05 | Request upload cut off at 30% | Never commits corrupt partial batch |
| N-06 | Client write timeout after proxy buffer | Never assumes server missed the body |
| N-07 | Server receives body yet validation fails | 400/422, no unchanged retries |
| N-08 | DB fails before commit | Zero erroneously committed side effects |
| N-09 | DB commits yet response lost | UNKNOWN then reconciles outcome |
| N-10 | 201 response truncated | Never parses partial body as complete order |
| N-11 | Read timeout on POST | Never blindly creates new intent |
| N-12 | Gateway 504 after backend commit | Client reconciles, creates no duplicates |
| N-13 | Proxy logs 499 | Never treated as HTTP status received by client |
| N-14 | HTTP 408 | Classified differently from client read timeout |
| N-15 | HTTP 425 under early-data policy | Never retries unsafe requests against replay policy |
| N-16 | HTTP 429 + Retry-After seconds | Never retries before allowed delay |
| N-17 | HTTP 429 + Retry-After HTTP-date | Parsed properly, accounts for clock/deadline |
| N-18 | Malformed Retry-After | Safe fallback, no overflow |
| N-19 | HTTP 503 under overload | Proper retry/backoff/limits |
| N-20 | HTTP 401 expired credentials | Refreshes per policy, leaks no tokens |
| N-21 | HTTP 403 missing permissions | Never retries requesting unauthorized access |
| N-22 | HTTP 409 business conflict | Client adjusts/looks up per error code |
| N-23 | HTTP 412 stale ETag | Re-GETs, prevents lost update |
| N-24 | HTTP 422 validation error | Never infinitely retries identical input |
| N-25 | PUT retry with stale ETag | Never infers first attempt failed from 412 |
| N-26 | DELETE 204 then retry gets 404 | Evaluates target state per contract |
| N-27 | Sequential POST same key/body | One business effect |
| N-28 | Concurrent POST same key/body | One effect despite race |
| N-29 | Same key different body | Conflict, no overwrite |
| N-30 | Same key across tenants | No cross-scope leaks/collisions |
| N-31 | Key nearing TTL expiry | Retention behavior obeys policy |
| N-32 | Worker restarts between key claim and commit | Zero lost or duplicated business effects |
| N-33 | Reconcile GET returns 404 due to lag | Does not immediately mint new intent |
| N-34 | Reconcile endpoint also times out | Pending verification with deadline |
| N-35 | Long-running RUNNING status | Bounded polling, never multiplies POSTs |
| N-36 | 202 Accepted before SUCCEEDED | Never reports premature success |
| N-37 | Client aborts after COMMIT | Never records fake CANCELLED |
| N-38 | Cancel request races completion | Single terminal outcome per state machine |
| N-39 | Webhook 204 ack lost | Sender retries, receiver deduplicates |
| N-40 | Older-version webhook arrives late | Never rolls back newer state |
| N-41 | Queue message redelivery | Never duplicates external side effects |
| N-42 | Concurrent retries across SDK/gateway | Stays within total request budget |
| N-43 | Circuit breaker open | Does not flood downstream |
| N-44 | Backoff cancelled mid-sleep | Sends no attempt after cancel |
| N-45 | Overall deadline expired | Stops network attempts, never fakes outcome |
| N-46 | Payment processor charges then times out | Lookup/idempotency prevents double charges |
| N-47 | Problem Details exposes PII/token | Test fails, responses must be safe |
| N-48 | GET operation by another tenant | 403/404 per policy, leaks no state |
| N-49 | Crash after outbox commit pre-publish | Event remains recoverable for delivery |
| N-50 | Cached stale status after success | Client honors consistency and retention per contract |
| N-51 | Polling/retrying under high load | 429/backoff and recovery, no retry storm |
| N-52 | Leftover test/dedup data from prior run | Proper test isolation and cleanup |
| N-53 | Timeout after headers before body | Never treats 201 as sufficient when body required |
| N-54 | Client rotates idempotency key on retry | Test catches risk of new intent creation |
| N-55 | Operation done yet lookup retention expired | Client uses business lookup/escalation per policy |

### 30.1. Avoid “Box-Checking” Matrix Tests

Each test needs **a defined fault point, evidence collection, and clear pass/fail criteria**. If a fault injector cannot tell whether a response was dropped after COMMIT or before COMMIT, the test cannot prove the corresponding invariant.

### 30.2. Verify Negative Guarantees Too

Passing requires more than finding the order; it must prove **no second order appeared**, no double charge occurred, no data leaked, and no unbounded background retries lingered.

## 31. CI Pipeline: Which Tests Run at Which Tier?

A pragmatic pipeline:

~~~text
Pull Request:
  - Retry classification unit tests
  - Retry-After/fake-clock tests
  - SDK consumer contract tests
  - Schema + error examples validation

Integration branch:
  - Client + API + DB/queue/fake downstream
  - Checkpoint fault injection
  - Idempotency concurrency tests
  - Read timeout after commit
  - Reconciliation/event dedup tests

Pre-release / sandbox:
  - Canary with supported SDK versions
  - Controlled gateway timeout tests
  - Load/retry amplification tests
  - Security/tenant isolation checks

Operational review:
  - Compare error/reconciliation metrics
  - Check runbooks, rollback, alerting and support contacts
~~~

### 31.1. Fast Tests First, Heavy Tests Later

Unit tests with fake clocks are ultra-fast and deterministic. E2E/fault-injection suites are slower with more moving parts; schedule and gate them appropriately. No single pipeline fits all; what matters is **never skipping failure behavior checks for mutations before release**.

### 31.2. Deployed Consumers Must Be Represented

The newest SDK passing does not prove old partner SDKs in production pass. Maintain consumer test fixtures for supported or widely deployed versions.

### 31.3. Never Use Production Secrets in CI

Use isolated test tenants/data, fake services, least-privilege credentials, and test-managed secrets. Never log signatures or tokens in CI artifacts or failure snapshots.

## 32. Determining Whether a Test Is PASS or FLAKY in Async Scenarios

A test can fail due to **a race in the test harness**, not necessarily the product; it can also “pass” falsely by missing the fault window.

### 32.1. Criteria for Trustworthy Tests

- Confirms **exactly which checkpoint triggered the fault**.
- Correlates attempts, transactions, and business intents.
- Waits on **events/state conditions** instead of fixed sleeps.
- Sets clear test timeouts and explains why timeouts occurred.
- Asserts state/side effects, not just exceptions.
- Cleans up/isolates tenants and keys between runs.
- Seeds jitter/clocks when logic permits.
- Retains diagnostic traces on failure.

### 32.2. Anti-Pattern: sleep 100ms Assuming Commit Finished

~~~text
send POST
sleep(100ms)
close connection
assert order committed
~~~

On slow CI, 100 ms might fall before COMMIT; on fast machines, COMMIT already completed. This test is **unstable and fails to control fault timing**.

Alternative:

~~~text
send POST
waitForCheckpoint(AFTER_COMMIT_BEFORE_RESPONSE)
dropResponseAtControlledProxy()
assertClientUnknown()
assertBusinessStateExactlyOnce()
~~~

### 32.3. Quarantine Does Not Mean Ignoring Bugs

When a test flakes, open an issue and find the root cause: unstable harness, product race, or timing dependence. Never permanently mute critical tests just because they “fail occasionally.”

### 32.4. Test Eventual Consistency with Timeouts, Not Instant Assumptions

Poll within a bounded deadline with explicit stop conditions. When the deadline expires, fail with observations and timestamps. **Never replace with infinite sleeps.**

## 33. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Timeout means the request failed with zero side effects.” | Server may have COMMITTED; client must reconcile |
| “504 proves the backend never processed it.” | Gateway timeout does not report upstream outcome |
| “Client read timeout is HTTP 408.” | Client exceptions may carry no HTTP status |
| “Proxy log 499 means client received 499.” | 499 is non-standard, often logged server-side only |
| “A 201 status line guarantees a full JSON body.” | Body can truncate after headers |
| “Retry every network error immediately.” | Must consider safety, deadlines, outcomes, backoff |
| “GET needs no rate-limit checks.” | Aggressive GET retries/polls also overload servers |
| “PUT is idempotent so retries return identical codes.” | Idempotent effects allow differing status codes |
| “POST with Idempotency-Key deduplicates automatically.” | Server must implement atomic dedup and constraints |
| “Request ID is an idempotency key.” | Request ID tracks an attempt; key tracks an intent |
| “Same key with different payload should still run.” | Should conflict per contract |
| “Two simultaneous POSTs are rare so skip testing.” | Idempotency races are core defects |
| “404 on lookup proves POST never reached server.” | Replica lag, TTL, or permissions can yield 404 |
| “202 means the job succeeded.” | Means only accepted for later processing |
| “GET status 200 means job SUCCEEDED.” | Can return business status FAILED |
| “Client abort rolls back payments.” | Transport abort is not business cancellation |
| “Overall deadline expiry means operation FAILED.” | Only client stopped waiting; server may continue |
| “Retry-After is in milliseconds.” | Uses delay-seconds or HTTP-date |
| “Unbounded jitter prevents retry storms.” | Still requires max attempts, deadlines, quotas |
| “SDK retrying 3 times caps downstream at 3 attempts.” | Gateways/services can multiply retries |
| “Unit tests with mocked DB prove exactly once.” | Transaction/concurrency/external tests are needed |
| “Outbox guarantees webhooks deliver once.” | Deliveries repeat if ACKs drop |
| “Webhook 204 proves receiver business work finished.” | Receiver may have only saved inbox |
| “Seeing expected timeout/exception means PASS.” | Must also verify the business oracle |
| “Sleeping a few ms makes race tests reliable.” | Requires checkpoints/barriers and controlled faults |
| “Passing CI means no metrics needed.” | Production and consumer behavior may diverge |
| “Logging raw tokens/bodies speeds debugging so it’s fine.” | Privacy/security and auth boundaries still apply |
| “If a test flakes, ignore it.” | Must investigate harness vs. real concurrency bug |
| “One network-error test covers all stages.” | Pre- vs. post-COMMIT create different outcomes |

## 34. Self-Check Questions

**Q1.** Client sends POST and hits a read timeout. Can it conclude the server created no order?

**A:** No. The request may have committed and lost its response. Record UNKNOWN and reconcile by business ID/key.

**Q2.** Why inject faults both before and after COMMIT?

**A:** Because the same client timeout corresponds either to zero side effects or a committed transaction. Tests must prove safe recovery in both.

**Q3.** When GET operation returns HTTP 200 with `status=FAILED`, how should tests classify it?

**A:** The GET HTTP request succeeded; the business operation failed per contract.

**Q4.** Why must a DNS error before connecting never be tagged with HTTP status 504?

**A:** The client never received an HTTP response from any server/gateway; it is a network exception, not an HTTP status.

**Q5.** If a gateway returns 504 after DB commit, what should the client do?

**A:** Reconcile using business ID, idempotency key, or operation ID before retrying mutations; never blindly create a fresh intent.

**Q6.** When the server returns 429 with `Retry-After: 30`, may a client retry after 5 seconds due to jitter?

**A:** No if the contract requires respecting at least 30 seconds. Jitter must combine with Retry-After per policy and overall deadline.

**Q7.** Is testing idempotency sequentially with the same key/body enough?

**A:** No. Test concurrent attempts, different payloads, tenant scoping, TTLs, restarts, and external side effects.

**Q8.** Can a 201 response truncated mid-body be treated as business failure?

**A:** No. The server may have committed; the client lacks full response proof and must look up.

**Q9.** If lookup returns 404 right after commit on a lagging replica, what should the client do?

**A:** Do not assume the original request never arrived. Retry lookup within limits or read from a consistent source per contract.

**Q10.** Why use fake clocks and seeded randomness?

**A:** To test Retry-After/backoff/jitter deterministically, rapidly, and without wall-clock flakiness.

**Q11.** Two workers receive the same event concurrently; how do you test against double charges?

**A:** Use a barrier to trigger concurrent processing, verifying unique/idempotency/business state and external charge count on the fake processor.

**Q12.** Why does observing exactly 3 client HTTP attempts not prove the retry policy is safe?

**A:** Gateways and services may retry further, multiplying downstream calls. Observe total calls and side effects across layers.

**Q13.** When the client calls `AbortController.abort()` after COMMIT, should the operation be marked CANCELLED?

**A:** No. HTTP abort stops only the client wait; business cancellation requires its own contract and confirmation.

**Q14.** Does a test expecting 504 that gets 504 yet leaves two orders in the database PASS?

**A:** No when the contract requires one order per intent. Business invariants are the decisive oracle.

**Q15.** Why never expose fault-injection endpoints publicly in production?

**A:** They can be abused to disrupt service or leak state; restrict them to protected/controlled test scopes.

**Q16.** If a timeout happens calling the payment processor and the API marks local FAILED, does that prove the card wasn't charged?

**A:** No. The processor may have accepted the charge. Reconcile by external reference before retrying or finalizing failure.

## 35. Network Fault Design and Testing Checklist

- [ ] Clearly distinguish **HTTP attempt outcome**, **server execution outcome**, and **business outcome**.
- [ ] Clients track `UNKNOWN_OUTCOME/PENDING_VERIFICATION` when mutations lose responses.
- [ ] Business IDs/idempotency keys/operation IDs support post-timeout reconciliation.
- [ ] Agreed test oracles verify **side-effect counts, transaction state, and final outcomes**.
- [ ] Fault injection covers pre/post-commit and post-external-acceptance checkpoints.
- [ ] Tested DNS failures, connect refused/timeouts, and TLS handshake failures.
- [ ] Tested write timeouts, partial request bodies, and proxy buffering.
- [ ] Tested responses where headers arrive yet the body truncates.
- [ ] Tested post-COMMIT read timeouts and post-COMMIT connection resets.
- [ ] Distinguished 408/429/500/502/503/504 from statusless client exceptions.
- [ ] Never treated proxy-logged 499 as a standard HTTP status received by clients.
- [ ] Evaluated 425/early-data replay when applicable.
- [ ] Verified HTTP request cancellation does not equate to business operation cancellation.
- [ ] Verified overall deadlines cap attempts and backoff.
- [ ] Tested per-method retry safety across GET/PUT/DELETE/POST/PATCH per contract.
- [ ] Tested delay-seconds and HTTP-date `Retry-After`, malformed values, and clock skew.
- [ ] Verified backoff and jitter deterministically using fake clocks/random sources.
- [ ] Enforced maxAttempts, retry horizons/budgets, and overload safeguards.
- [ ] Observed total retries across SDK, gateway, API, and downstream.
- [ ] Tested same Idempotency-Key/body **sequentially and concurrently**.
- [ ] Tested key reuse with different bodies, tenant scoping, TTLs, and server restarts.
- [ ] Verified business unique constraints and external provider idempotency.
- [ ] Verified 404 lookups from eventual consistency never trigger reckless new intents.
- [ ] Tested `202 Accepted` jobs, RUNNING/FAILED states, and cancel races.
- [ ] Tested queue redelivery, duplicate/out-of-order webhooks, and lost ACKs.
- [ ] Verified stale events never overwrite terminal states.
- [ ] Tested TLS, tokens/scopes, tenant isolation, and safe error payloads.
- [ ] Tested fault behavior under high load with guardrails protecting production.
- [ ] Metrics/traces link request attempts to operations and business outcomes.
- [ ] Never logged raw bearer tokens, payment data, secrets, or PII.
- [ ] Test harnesses include barriers/checkpoints, cleanup, and proof the fault fired.
- [ ] CI covers appropriate unit, component, integration, consumer contract, and E2E layers.
- [ ] PASS verdicts depend on business invariants, not just status/error shapes.
- [ ] Flaky tests are investigated and resolved rather than muted.
- [ ] Escalation runbooks exist when post-timeout outcomes remain unverifiable.
- [ ] Recovery behaviors are documented in API/SDK guides and tested with real consumer versions.

## 36. Conclusion and References

**Network errors, timeouts, and retries are part of the integration contract—not exceptions outside API design.** For a mutation, missing a response could mean the request never arrived, is still running, or already committed. Thus **`UNKNOWN_OUTCOME`** represents missing proof, never meaning the business operation failed.

Reliable test suites **inject controlled faults at every boundary**—especially **after COMMIT yet before the response**—and verify **business invariants and reconciliation paths**. Also test idempotency under concurrency, retry budgets, backoff+jitter, Retry-After, eventual consistency, cancellation, async jobs/webhooks, security/tenant isolation, and cross-layer call counts.

The goal of contract testing should never be merely “seeing the right HTTP status.” The real goal is proving **clients classify errors accurately, never create duplicate side effects, never misreport business state, have reliable post-timeout recovery paths, and never overload systems during outages**. That is the foundation for evaluating an integration API's design quality.

**Reference Standards:** RFC 9110 (*HTTP Semantics*, method semantics, 202/408/409/412/503/504, and Retry-After); RFC 6585 (*Additional HTTP Status Codes*, including 429); RFC 8470 (*Using Early Data in HTTP*, including 425); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1; JSON Schema 2020-12; RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); and foundational literature on idempotency, consumer-driven contract testing, transactional outbox/inbox, distributed transactions, exponential backoff, and fault injection. **All URIs, error codes, retry counts, durations, states, and scenarios in this lesson are educational examples; verify against real contracts, security policies, and operational environments before applying.**

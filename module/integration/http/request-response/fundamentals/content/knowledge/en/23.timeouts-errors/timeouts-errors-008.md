# Timing Out While the Server May Have Already Executed the Operation

An application sends `POST /payments` to pay for an order. After 3 seconds, the client reports a **timeout**, and the user clicks **Retry**. Yet the bank already accepted the transaction from the first submission; only the **confirmation response** was lost on the way back. If the application resends the request with no deduplication mechanism, the user may be charged **twice**.

This is an **uncertain outcome for the caller** (*ambiguous outcome*). An HTTP timeout only indicates that the caller **did not receive the needed result before the cutoff**; it does not prove the server never received the request, never processed it, rolled back, or failed to commit.

This lesson belongs to the **Timeouts and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Spanning the HTTP request–response journey — URL, method, status code, headers, body, protocol versions, connections, proxies, and timeouts — we will learn how to **classify what is known**, design **idempotency**, handle **retries and state reconciliation**, and practice with Java HttpClient, JavaScript Fetch, and `curl`.

## 1. Timeout Is Not a Business Outcome

Separate two concepts:

- **Transport/communication outcome:** did the client receive a complete HTTP response within the allowed time?
- **Business outcome:** did the server create the order, record the payment, deduct inventory, or send the notification?

These two axes are **not equivalent**.

| Client observation | What can be concluded | What must **not** be assumed |
|---|---|---|
| Connect fails before sending HTTP request | Client has no HTTP response from origin | No proxy/hop did any work, if topology is unknown |
| Request sent, timed out waiting for response | Client got no timely response | Server did not execute, did not commit |
| Received `504 Gateway Timeout` | Gateway/proxy returned an HTTP 504 response | Backend definitely did no work |
| Received `200`/`201` with truncated body | Headers/status arrived, response body incomplete | Returned data is completely usable |
| Received `201 Created` with full response body | Server reported success per HTTP contract | Every external system definitely shares the same state if contract does not guarantee it |
| Got `operation status=SUCCEEDED` from trusted lookup API | Per contract, that operation succeeded | A new retry request will always be safe if using a different ID |

**Absence of a response is not proof of a negative response.** While the server state is unknown, record **`UNKNOWN`/`PENDING_CONFIRMATION`**, never default to `FAILED`.

### Defining a "Logical Operation"

A logical operation is a business intent, such as:

- "Pay order O-42 exactly once."
- "Create an order from the current cart."
- "Reserve seat A12 for customer C-9."
- "Send confirmation email for request R-123."
- "Transfer 200,000 VND between two accounts."

One logical operation can span **multiple HTTP attempts** due to timeouts, retries, or redirects. Idempotency must bind to the **logical operation**, rather than generating a fresh identifier on every network transmission.

## 2. Timeline: Server Commits, Yet Client Still Times Out

Example payment request through an API gateway:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant P as Payment Service
    participant D as Database/PSP
    C->>G: POST /payments (operation O-42)
    G->>P: Forward request
    P->>D: Execute/record transaction
    D-->>P: Committed or PSP accepted
    Note over P: Business effect already occurred
    P-->>G: 201 Created
    Note over G,C: Response delayed, connection dropped, or cancelled
    Note over C: 3s deadline expires
    C--xG: Client stops waiting
    Note over C: DOES NOT KNOW whether transaction succeeded
```

Illustrative quantitative timeline:

```text
t = 0 ms      Client sends POST /payments, timeout = 3000 ms
t = 250 ms    Gateway forwards request to Payment
t = 900 ms    Payment/PSP executes transaction
t = 1050 ms   System records COMMITTED result
t = 1350 ms   Payment builds 201 response
t = 1500 ms   Proxy/network drops response on the return path
t = 3000 ms   Client wait expires and reports timeout
```

At `t=3000 ms`:

- **True:** the client did not receive full confirmation in time.
- **False:** the payment transaction failed.
- **Unknown to client:** whether Payment executed or not, lacking a lookup/idempotency mechanism.

**Risk:** the client generates a new `POST` with a **new transaction ID** after the timeout, causing the server to treat it as **another payment request**.

### Why Can't the Client "Guess" Based on Elapsed Time?

A 3-second POST can mean:

1. Request never left the device while waiting on a connection pool.
2. Proxy received the request, not yet forwarded to backend.
3. Backend received part of the body before connection dropped.
4. Backend processed partway, not yet committed.
5. Backend committed, yet the response was lost.
6. Response headers arrived, yet body truncated and decoder failed.

Many distinct states produce the exact same **local timeout**. When crucial information is lost, elapsed wait time is **not enough** to distinguish them.

## 3. "Failure Windows" Along the Request–Response Path

| Stage when failure occurs | What may have happened? | Caller-side certainty |
|---|---|---|
| **A. Before sending any bytes** | DNS/connect/TLS incomplete; request never sent on that connection | Strong basis that **that attempt** never reached origin, though check if proxy/client retried silently |
| **B. While sending request** | Origin/proxy received part or all of body; streaming processing possible | Unknown how far server processed |
| **C. Request sent, no response yet** | Server queued, processed, committed, crashed, or response lost | **Ambiguous outcome** |
| **D. Response headers received, body incomplete** | HTTP status known, content/framing incomplete | Do not treat response **data** as complete; business state depends on contract |
| **E. Full response received and validated** | Server-declared outcome matching schema | Can rely on contract, though understand whether external/async steps remain |

An API can **return `202 Accepted` upon merely accepting the work**, so even a complete `202` response **does not mean** the task succeeded. Use the job tracking endpoint.

### Failure After Sending a Successful Response

A `201 Created` written by the server to a socket does not guarantee it **reached the client**. When the server logs "response sent", that log may only prove bytes entered a buffer or transport API; it does not mean the client parsed JSON and displayed the result.

Conversely, a client seeing a timeout **does not automatically make the server roll back** a committed transaction. TCP/TLS/HTTP mechanics and database transactions live in separate layers.

## 4. Understanding HTTP Methods Properly: Safe and Idempotent

Per HTTP semantics (RFC 9110), two properties must be distinguished:

- **Safe:** methods defined primarily for retrieval, requesting no client-intended meaningful state changes. `GET`, `HEAD`, `OPTIONS`, and `TRACE` are defined as safe.
- **Idempotent:** multiple identical requests have the **same intended effect on the server** as a single request. Idempotent does **not** mean the response is always identical or that no logs/audits are written.

| Method | Safe per semantics | Idempotent per semantics | On timeout |
|---|---|---|---|
| `GET` | Yes | Yes | Can retry on transient error while budget remains; validate cache/representation |
| `HEAD` | Yes | Yes | Similar to GET, no response body received |
| `PUT` | No | Yes | Retrying same **desired state/resource URI** may make sense; still check optimistic locking and contract |
| `DELETE` | No | Yes | Intended effect after repeats is resource absence; responses may vary, e.g., 204 then 404 |
| `POST` | No | **Not guaranteed** | Creating resources/payments can duplicate; requires API idempotency support |
| `PATCH` | No | **Not guaranteed** | Some patches are idempotent, others are not; check payload/contract |

### Idempotent Does Not Mean "No Side Effects"

`DELETE /items/42` may write audit logs multiple times, yet the **intended effect** is that the item no longer exists. `PUT /users/42` writing the same representation multiple times has the same intended effect as once, though an implementation failing to uphold expected semantics might update timestamps, emit events, or create versions.

`POST /counters/42/increment` incrementing a counter is normally **not idempotent**: sending twice increments by two. A `PATCH` meaning "increment by 1" likewise differs from "set value to 5."

**Do not decide retries solely by method name when an API does not uphold that contract.** Know what the endpoint actually guarantees, especially for billing/financial side effects.

## 5. Three Ways to Prevent Duplicate Operations — and Each One's Limits

No single solution fits every workflow. Three mechanisms are commonly combined:

| Strategy | When appropriate | Limitations |
|---|---|---|
| **Idempotent-semantics methods** (e.g., PUT to stable URI) | Setting desired resource state | Concurrency/version conditions, side effects beyond resource |
| **Idempotency key / operation ID** | Resource-creating POSTs, payments, jobs, notifications | Must be **server-enforced**, with proper scope/retention/concurrency |
| **Status lookup / reconciliation** | Client missed response, asynchronous provider | Lookup may temporarily lack info; requires `UNKNOWN/PENDING` state |

Additional tools include **conditional requests**, **database unique constraints**, **transactional outbox**, **state machines**, and **consumer deduplication**. They address different failure points.

### "Exactly Once" Does Not Come Free from HTTP

If a network can drop responses, a client cannot simultaneously guarantee:

1. Always retry until success is confirmed;
2. And never execute a side effect twice;

unless a **protocol/identifier/shared state store** recognizes the same operation. This is why idempotency and reconciliation matter more than merely raising timeouts.

Real systems usually achieve **effectively once business effects** via *at-least-once attempts + deduplication + transaction constraints*, rather than simply claiming every network provides "exactly-once delivery."

## 6. Idempotency Key: Identifying One Business Intent Across Attempts

An API may advertise support for an `Idempotency-Key` header. Example:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-O42-attempt-group-1

{"orderId":"O-42","amountMinor":1999,"currency":"USD"}
```

Note that **`Idempotency-Key` only works if the API explicitly defines and implements it**. HTTP servers, proxies, databases, and libraries **do not automatically prevent duplicates** just because this header exists.

An API's idempotency contract must answer:

1. **Scope:** is the key unique system-wide, per account, per tenant, per route, or per operation type?
2. **Payload binding:** does the server verify the same key carries the **same intent/parameters**? How are mismatched payloads rejected?
3. **Key retention:** 24 hours, multiple days, or full business lifecycle? Value depends on contract.
4. **Concurrent requests with the same key:** one executes while the other waits, receives pending/409, or replays the result?
5. **Stored result:** which status and response body are replayed? How are errors before/during/after commit handled?
6. **Crash between commit and saving result:** can it recover/reconcile?
7. **Security boundary:** could keys collide or leak across different customers? Can keys be guessed or enumerated?

**One key must bind to one logical operation, not one HTTP transmission.** Retries of the same operation must use the **same key** per contract. A brand-new transaction must use a **new key**.

### Same Key, Different Body

First call:

```http
Idempotency-Key: pay-O42-2026-11
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999,"currency":"USD"}
```

Sending the same key later with `amountMinor=2999` is **a different intent**. A safe server must not silently create a new payment or replay misleadingly. The API may return `409 Conflict` or another validation error per contract; **HTTP does not force all APIs to use the same status** for this case.

On the server, store a **well-defined fingerprint** (canonical payload or key business fields) with the key to prevent reusing keys with altered payloads. Do not assume two JSON payloads with different field ordering will produce the same fingerprint if the server hashes raw bytes.

### Idempotency Keys Should Avoid Collisions and Secrets

Typically generate sufficiently long random keys, such as UUID v4 from a proper cryptographic random generator, or use a clearly namespaced operation ID. Never put account numbers, tokens, or passwords in the key. Never rely solely on a millisecond timestamp if multiple clients send concurrent requests.

## 7. Server-Side Idempotency Record: Atomicity Is Required

A server may maintain an operation control table:

| Field | Example | Purpose |
|---|---|---|
| `scope` | `tenant-7 + POST /payments` | Isolates keys across customers/operation types |
| `key` | `d9b...` | Identifies the intent |
| `payloadFingerprint` | Hash/canonical params | Detects key reuse with changed payload |
| `state` | `PENDING`, `SUCCEEDED`, `FAILED` | Tracks progress/final outcome |
| `resourceId` | `payment-874` | Looks up created side effect |
| `httpStatus`, `responseData` | `201`/representation | Replays response per contract |
| `createdAt`, `expiresAt` | Retention timestamps | Governs record retention window |
| `lastError` | Classified error code | Operations/reconciliation |

**Do not implement this non-atomically:**

```text
1. SELECT idempotency key → not found
2. Call payment gateway
3. INSERT idempotency key
```

Two concurrent requests can **both** see "not found" in step 1 and **both** charge before either inserts. The key exists at the end, yet the user was charged twice.

### First Step Requires a Database Unique Constraint

One approach is a unique key on scope + idempotency key:

```sql
CREATE TABLE payment_operations (
    tenant_id           VARCHAR(64) NOT NULL,
    idempotency_key     VARCHAR(128) NOT NULL,
    payload_fingerprint VARCHAR(128) NOT NULL,
    state               VARCHAR(24) NOT NULL,
    payment_id          VARCHAR(128),
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

A primary key by itself guarantees **only one key row** is inserted, which is **not yet enough to guarantee only one external charge**. It must be combined with proper transactions/state transitions and worker coordination.

### State Machine for an Operation

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PENDING: Claim key + validate fingerprint
    PENDING --> SUCCEEDED: Side effect confirmed
    PENDING --> FAILED: Definitive failure
    PENDING --> UNKNOWN: Commit outcome uncertain
    UNKNOWN --> SUCCEEDED: Reconciliation confirmed
    UNKNOWN --> FAILED: Reconciliation confirmed no effect
    SUCCEEDED --> [*]
    FAILED --> [*]
```

**`UNKNOWN` must not automatically become `FAILED` solely due to a timeout.** When an external provider accepted the request and the response was lost, query by **provider idempotency/reference ID**, webhook, or reconcile before creating any new attempt.

### Crash Between External Charge and Saving `SUCCEEDED`

A seemingly simple flow with a flaw:

```text
DB: state=PENDING
↓
Call PSP: payment succeeds
↓
Server crashes before updating DB to SUCCEEDED
```

After restart, the table still reads `PENDING`. If a worker calls the PSP again using a **new PSP request ID**, it can still double-charge. You need **idempotency at the PSP** or verification of the external transaction via the **same operation/reference ID**, not just the backend deduplication table.

**Two independent transactional resources (internal database and external provider) do not commit atomically together.** Design recovery/saga/outbox patterns matching system capabilities.

## 8. Server Implementation Model: One Key, One "Owner" Executing the Side Effect

This is **architectural pseudocode**, not copy-paste runnable code; atomicity and failure recovery must be built using concrete transactions, indexes, locks/leases, and PSP contracts.

```text
POST /payments:
    authenticate caller
    validate request syntax and business permissions
    derive scope = tenant + operationType
    fingerprint = canonicalBusinessPayload(request)
    key = request.idempotencyKey

    atomically INSERT operation(scope, key, fingerprint, PENDING)
       if key already exists:
           read existing operation
           if fingerprint differs:
               reject key reuse with conflicting payload
           if SUCCEEDED:
               replay documented success / resource reference
           if FAILED with definitive outcome:
               replay documented error / state
           if PENDING or UNKNOWN:
               return pending / in-progress / conflict per API contract
           never start a duplicate side effect blindly

    only the winner that safely owns operation:
       start or enqueue business processing
       use same stable provider idempotency/reference ID
       on confirmed success: atomically record SUCCEEDED and resource ID
       on definitive failure: record FAILED
       on uncertain provider timeout: record UNKNOWN and reconcile

    return documented state/status response
```

Core principles:

- **Unique key** + atomic claim prevent two concurrent requests with the same key from running the same side effect within a scope.
- **Payload fingerprint** prevents reusing the same key for a different intent.
- **Retries with the same key** receive the stored result or progress, rather than opening an independent transaction.
- **`PENDING/UNKNOWN` states** survive crashes and have recovery workers.
- **PSP/downstream must also be idempotent** or support reconciliation for uncertain outcomes.
- **Retention** must be no shorter than the window during which clients may retry per contract; financial transactions need long-term policies considering regulatory/operational needs.

Distinguish **idempotency of external side effects** from **deduplication of an HTTP response**. Caching sent responses without linking commit state cannot protect against every crash scenario.

## 9. APIs Returning `202 Accepted` and Status Lookup Endpoints

For asynchronous or long-running work, an API can:

1. Accept the request with an `operationId`/idempotency key.
2. **Durably persist** the intent/job per contract.
3. Return `202 Accepted` and a URI to check status.
4. Execute the side effect in a worker.
5. Let the client track state via bounded/rate-controlled `GET` polling.

Example response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /operations/op-874
Retry-After: 2

{
  "operationId": "op-874",
  "state": "PENDING",
  "statusUrl": "/operations/op-874"
}
```

`202` only means the server **accepted the request for processing**, not that the job finished or will definitely succeed. `Location` and `Retry-After` here are **illustrative API contract choices**; not every `202` response uses those exact headers or JSON fields.

The client can then call:

```http
GET /operations/op-874 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-874",
  "state": "SUCCEEDED",
  "paymentId": "pay-874"
}
```

Clearly defined states (`PENDING`, `UNKNOWN`, `SUCCEEDED`, `FAILED`, possibly `CANCELLED`) tell users when they **must not start a new operation**.

### What If the Status Endpoint Returns `404` Right After a POST Timeout?

Do not automatically conclude the payment never happened. Possible reasons:

- The operation was not durably written yet, or the request never arrived;
- A read replica/index is experiencing replication lag;
- A different key/identifier was used for lookup;
- The status service is temporarily slow;
- TTL/retention differs from contract.

Only when the API **guarantees `404` means a definitive "not accepted"** under clear conditions can the client decide how to retry accordingly. Otherwise, keep marking **`UNKNOWN`** and use the same key when replaying safely per contract.

## 10. Conditional Requests and Optimistic Locking Do Not Replace Idempotency Keys

HTTP supports **preconditions** such as `If-Match`. They are great for preventing overwriting someone else's edits:

```http
PUT /inventory/items/SKU-42 HTTP/1.1
Host: api.example.test
If-Match: "version-7"
Content-Type: application/json

{"available":10}
```

If the current representation no longer matches the ETag, the server can return `412 Precondition Failed`. This prevents **lost updates**, yet:

- `If-Match` checks **representation version**, rather than always identifying a single payment attempt.
- After the first PUT succeeds and its response is lost, retrying with the **same `If-Match: "version-7"`** can receive `412` because the resource is now `"version-8"`.
- `412` on retry **does not prove** the first PUT failed; perform a GET on the resource/status and compare against desired state.

Idempotency keys and conditional requests solve **two different problems**: preventing **duplicate operations** vs. preventing **concurrent state overwrites**. Many APIs need both.

## 11. Retries Must Not Default to "Send an Identical Fresh Request"

A safe post-timeout strategy can look like:

```mermaid
flowchart TD
    A["Caller timeout or lost response"] --> B{"Does request have side effects?"}
    B -->|No: idempotent GET/HEAD| C["Consider bounded retry, budget left, backoff"]
    B -->|Yes: POST/PATCH/PUT/DELETE| D{"Explicit idempotency/status contract?"}
    D -->|No| E["Do not retry blindly; mark UNKNOWN and reconcile"]
    D -->|Yes| F["Look up operation by stable ID/key"]
    F --> G{"State?"}
    G -->|SUCCEEDED| H["Display completed result"]
    G -->|PENDING/UNKNOWN| I["Wait/poll/reconcile with limits"]
    G -->|Definitive FAILED| J["Display failure per contract"]
    G -->|Unclear| K["Retry with same key only when API permits"]
    K --> L["Enforce deadline/attempt/quota limits + backoff"]
```

**Do not confuse "idempotent method" with "client should retry anytime."** `DELETE` and `PUT` have idempotent semantics per RFC, yet retries must still consider body replayability, preconditions, rate limits, security, and actual side effects implemented by the API.

### Priority Order on a Payment POST Timeout

1. If an **operation ID** or idempotency key exists: **query status** per contract.
2. If state is `SUCCEEDED`: show success; do not create another payment.
3. If `PENDING/UNKNOWN`: keep tracking/reconciling; only replay the **same key** if the server allows it and budget remains.
4. If the server confirms **definitive failure**: handle the error and let the user initiate a **new operation** per business rules.
5. If no status contract exists: **keep `UNKNOWN`**, support reconciliation/ops tooling; never assume "failed" and charge again.

### `Retry-After` and the Overall Budget

`Retry-After` can accompany `429` or `503` as seconds or an HTTP-date. If the suggested wait **exceeds remaining deadline**, do not wait and silently create a new deadline inside the same operation.

Example:

```text
Overall budget = 3000 ms
Attempt 1 lost response after 1600 ms
Reconciliation/status call uses 300 ms
Planned backoff 200 ms
Remaining before retry ≈ 900 ms
```

All attempts and backoffs draw from **the same budget**; never reset `3s` per retry. If reconciliation must span several minutes, move into an **asynchronous tracking workflow** with its own deadline/cadence rather than holding a synchronous web request open indefinitely.

## 12. Distinguishing Local Timeouts from `408`, `502`, `503`, and `504`

In systems behind gateways, the same slow-network condition can surface as an **exception** or a **real HTTP error response** depending on which side expires first.

| Signal seen by client | Who emitted it? | Proves operation never ran? |
|---|---|---|
| `HttpTimeoutException` / Fetch abort | Local HTTP client/browser/runtime | **No** |
| `curl exit 28` | `curl` tool timeout | **No** |
| `408 Request Timeout` | Server/proxy did not get full request message in time | **Cannot conclude zero side effects**, especially with streaming handlers |
| `502 Bad Gateway` | Gateway/proxy got invalid upstream response or mapped upstream failure per policy | **No** |
| `503 Service Unavailable` | HTTP component unavailable, possibly overloaded/maintenance | **Uncertain** if request crossed hops/retries |
| `504 Gateway Timeout` | Gateway/proxy did not receive required upstream response in time | **No** |
| `200`/`201`, then body resets | Status received, body incomplete | Cannot use partial body; side effects may have committed |

### `408` Is Not "Client Waited Too Long for Response"

`408 Request Timeout` normally means **the server did not receive the complete request within the time it was prepared to wait**. If a client sent the complete request yet waited too long for the backend response, the client may time out locally, or the gateway may return `504` — never `408`.

With streaming request bodies, the server **may already have done partial work** before timing out while receiving the body. Thus even 408 is not a universal certificate of "zero side effects" for every application. Side effects before full request receipt should be designed very carefully.

### `504` Does Not Prove Upstream Failed to Commit

`504 Gateway Timeout` is a response from a **gateway/proxy whose wait on upstream expired**. Upstream may:

- Never have received the request;
- Be waiting on DB;
- Have committed and be generating the response;
- Have sent the response, lost on the network/upstream hop;
- Have its stream cancelled by the proxy after caller abandoned.

From `504` alone you cannot distinguish these. You need **gateway/upstream traces and operation status/idempotency records**.

### Timeout After Receiving `201`

If the client received `201 Created` and then the response body truncated, headers indicate business success, yet client-needed data like `paymentId` may be missing. Never create a second payment because the body broke; look up by **operation key** or resource URI if known.

## 13. Java 11+ HttpClient: One Idempotency Key per Operation

Java `java.net.http.HttpClient` distinguishes **received HTTP statuses** from **timeout/I/O exceptions**. `HttpRequest.Builder.timeout` bounds a single request per Java semantics; **it does not make the server roll back**.

The example below illustrates a payment intent with a **stable operation key** and a key-based lookup endpoint. Both endpoints are **assumed by a hypothetical test API contract**, not universal HTTP URLs or endpoints.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

public final class PaymentOutcomeExample {
    private static final String BASE =
        "https://api.example.test";

    static HttpRequest createPaymentRequest(String key) {
        String json =
            "{\"orderId\":\"O-42\",\"amountMinor\":1999,"
            + "\"currency\":\"USD\"}";

        return HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/payments"))
            .header("Accept", "application/json")
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", key)
            .timeout(Duration.ofSeconds(3))
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();
    }

    static void inspectStatus(
            HttpClient client, String operationKey)
            throws InterruptedException {

        // Illustrative path, valid only if published by the API.
        HttpRequest query = HttpRequest.newBuilder()
            .uri(URI.create(
                BASE + "/operations/by-key/" + operationKey
            ))
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(2))
            .GET()
            .build();

        try {
            HttpResponse<String> result = client.send(
                query,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            System.out.println(
                "Status-query HTTP: " + result.statusCode()
            );
            System.out.println(
                "Status-query body: " + result.body()
            );

            // Production: parse JSON, read state, and verify owner.
            // HTTP 200 on status query does NOT automatically mean
            // payment SUCCEEDED; must check the state field.
            // HTTP 404 also does not necessarily prove
            // the first request did not commit.
        } catch (IOException e) {
            System.err.println(
                "Reconciliation not available yet: " +
                e.getClass().getSimpleName()
            );
        }
    }

    public static void main(String[] args) throws Exception {
        // Generate once for this payment intent.
        // If app restarts, persist/retrieve the key durably.
        String operationKey = UUID.randomUUID().toString();

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(800))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        try {
            HttpResponse<String> result = client.send(
                createPaymentRequest(operationKey),
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            int status = result.statusCode();
            System.out.println("POST HTTP status: " + status);

            if (status == 201 || status == 200) {
                System.out.println(
                    "Server returned a success response"
                );
            } else if (status == 202) {
                System.out.println(
                    "Accepted; check operation status"
                );
                inspectStatus(client, operationKey);
            } else if (status == 504 || status == 502) {
                System.out.println(
                    "Gateway error; outcome uncertain"
                );
                inspectStatus(client, operationKey);
            } else {
                System.out.println(
                    "Inspect API error contract: " +
                    result.body()
                );
            }
        } catch (HttpConnectTimeoutException e) {
            System.err.println("Local connect timeout");
            inspectStatus(client, operationKey);
        } catch (HttpTimeoutException e) {
            System.err.println(
                "Local request timeout; do not retry blindly"
            );
            inspectStatus(client, operationKey);
        } catch (IOException e) {
            System.err.println(
                "Network/I/O error; outcome unknown: " +
                e.getClass().getSimpleName()
            );
            inspectStatus(client, operationKey);
        }
    }
}
```

**Key technical points:**

- `HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`, so catch the specific type first.
- For real `502`/`504` statuses, `send()` normally returns `HttpResponse`; it does not throw `HttpTimeoutException` merely because the HTTP status is 5xx.
- `operationKey` is generated **once per intent**; API-permitted retries must **keep the same key and payload**. **Never generate a fresh key for the same payment** after a timeout.
- Status lookups have their own **timeout** per the reconciliation workflow. They do not make the original POST "succeed", nor should they be treated as retrying a charge.
- In code, `HTTP 200` from `GET /operations/...` only proves the endpoint returned data; inspect the business `state` to tell `PENDING`, `UNKNOWN`, `SUCCEEDED`, or `FAILED`.
- This example uses `BodyHandlers.ofString()`; large responses need streaming/byte limits. Parse bodies per actual `Content-Type` rather than assuming every gateway error is JSON.
- If a service does not support `Idempotency-Key`/status lookup, **examples do not conjure those features into existence**. Use the real API contract.
- `inspectStatus` propagates `InterruptedException` to the caller rather than swallowing interrupts; production systems must handle cancellation rules properly.

### Why Didn't the Program Auto-Retry?

Because this exercise focuses on **ambiguous outcomes**. Automatic POST retries after a timeout should occur only when the server **commits to** key-based deduplication, specifies concurrent-attempt behavior, key retention, and status lookup. The safer practice is **inspecting state first**, not firing a second request immediately on an exception.

## 14. JavaScript Fetch: Keeping Operation ID Stable When the Caller Cancels

JavaScript `fetch()` normally **resolves `Response` for HTTP 4xx/5xx**; it rejects on abort or network/policy errors. An `AbortSignal.timeout(3000)` cancels only on the **caller side**; it does not make the server roll back.

Browser application example:

```javascript
async function submitPaymentOnce(
  operationId,
  { orderId, amountMinor, currency }
) {
  // operationId is created before calling and kept intact if
  // the app needs to reconcile/retry the same intent.
  const signal = AbortSignal.timeout(3000);

  try {
    const response = await fetch("/api/payments", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Idempotency-Key": operationId
      },
      body: JSON.stringify({
        orderId, amountMinor, currency
      }),
      signal
    });

    if (response.status === 202) {
      return {
        state: "PENDING",
        operationId
      };
    }

    if (response.status === 502 || response.status === 504) {
      return {
        state: "UNKNOWN",
        operationId
      };
    }

    if (!response.ok) {
      return {
        state: "HTTP_ERROR",
        httpStatus: response.status,
        operationId
      };
    }

    // Body can fail after headers arrive.
    try {
      const body = await response.json();
      return {
        state: "REPORTED_SUCCESS",
        operationId,
        body
      };
    } catch (readError) {
      return {
        state: "UNKNOWN",
        operationId,
        reason: "response_body_incomplete"
      };
    }
  } catch (error) {
    // Could be timeout, CORS, DNS/TLS, or network.
    // No proof the payment was not executed.
    return {
      state: "UNKNOWN",
      operationId,
      reason: signal.aborted ? "caller_abort" : "network_or_policy"
    };
  }
}

async function queryPaymentOperation(operationId) {
  const response = await fetch(
    "/api/operations/" + encodeURIComponent(operationId),
    {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(3000)
    }
  );

  if (!response.ok) {
    // HTTP 404 does not automatically prove first attempt had no side effect.
    throw new Error("Status lookup HTTP " + response.status);
  }
  return await response.json(); // Caller must check the state field.
}

async function checkout(orderId, amountMinor) {
  // Generate exactly one ID for one user payment request.
  const operationId = crypto.randomUUID();

  const initial = await submitPaymentOnce(operationId, {
    orderId,
    amountMinor,
    currency: "USD"
  });

  if (initial.state === "UNKNOWN" ||
      initial.state === "PENDING") {
    // Real apps need a "Verifying" UI state.
    // Do not send a new POST with a new ID.
    return {
      state: "NEEDS_RECONCILIATION",
      operationId
    };
  }

  return initial;
}
```

### Important Browser Details

1. **`crypto.randomUUID()` creates an ID per intent, not per attempt.** When a page reloads or crashes, in-RAM JavaScript variables disappear. For critical operations, the app must **persist/restore the operation ID safely and appropriately** or have the backend issue/persist it before executing side effects.
2. Custom header `Idempotency-Key` in cross-origin requests can trigger a **CORS preflight**. The server must configure valid CORS; never use `mode: "no-cors"` as a workaround if the app needs to read responses.
3. `AbortSignal.timeout()` does not stop the server from continuing after the client aborts; nor does it interrupt synchronous JavaScript calculations already started.
4. In the example, `HTTP_ERROR` must not automatically be treated as a **definitive payment failure**. An API contract may guarantee certain validation errors have no side effects, whereas 5xx/transport and many others need separate classification.
5. On a timeout reading `response.json()` after a success status, still **query the operation**, rather than skipping it just because `201` headers arrived.
6. The client should not auto-retry when the key/contract/remaining budget is unclear.

### What Should the UI Say?

In the `UNKNOWN` state, display something like:

> "We could not confirm your transaction outcome yet. The system is checking its status; please do not submit another payment for this order."

Do not immediately say **"Payment failed — try again"** before checking the provider. Also provide a way to check progress, receive notifications, or contact reconciliation support rather than leaving the user stranded.

## 15. `curl`: Are Two Submissions with the Same Key Two Transactions?

Test only on an **authorized sandbox API** with clear idempotency docs; never run payment commands in live environments. Example Bash script:

```bash
KEY='example-operation-O42-001'
URL='https://api.example.test/payments'
BODY='{"orderId":"O-42","amountMinor":1999,"currency":"USD"}'

curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 3 \
  --request POST \
  --header "Idempotency-Key: $KEY" \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --data "$BODY" \
  --write-out '\nhttp=%{http_code} curl_exit=%{exitcode} total=%{time_total}s\n' \
  "$URL"
```

If the first attempt times out, **never infer from `curl_exit=28` that the transaction did not happen**. An API may provide a status endpoint:

```bash
curl --silent --show-error \
  --max-time 3 \
  --header 'Accept: application/json' \
  "https://api.example.test/operations/by-key/$KEY"
```

If the API **commits to safe replay with the same key**, you can test a second attempt keeping the **exact `KEY` and `BODY`**:

```bash
curl --silent --show-error \
  --max-time 3 \
  --request POST \
  --header "Idempotency-Key: $KEY" \
  --header 'Content-Type: application/json' \
  --data "$BODY" \
  --write-out '\nhttp=%{http_code} curl_exit=%{exitcode}\n' \
  "$URL"
```

This is **not guidance to "just retry POST after timeout"**: replay only when the sandbox/API contract permits it, budget remains, and you can verify the actual transaction count.

### Curl Exit Codes Differ from HTTP Statuses

| `curl` output | Proper interpretation |
|---|---|
| `curl_exit=28 http=000` | Curl expired before an applicable response status; unknown whether server committed |
| `curl_exit=0 http=201` | HTTP 201 response received per command; check content/API contract |
| `curl_exit=0 http=504` | Gateway returned 504 response; does not prove payment did not run |
| `curl_exit=22 http=504` | HTTP 504 received, with fail-on-status enabled such as `--fail-with-body` |
| `curl_exit=18 http=201` | Status 201 likely arrived then body truncated; received data is incomplete |

`000` is not an HTTP status code. Curl exit code **28** reflects a tool timeout, **not HTTP status 408**. Curl exit code **22** reflects the fail-on-HTTP-error policy, and does not turn status 504 into 22.

### Why Not Key by Per-Attempt Timestamp?

If the first attempt sends `Idempotency-Key: pay-10001` and a retry sends `pay-10002`, the server treats them as **two intents**. A new key breaks deduplication for the operation. Generate one **stable operation ID** before the first request and reuse it when retrying the exact operation per contract.

## 16. Retry Storms, Proxy Retries, and Stacked Timeouts

A system can have three retry layers:

```text
Mobile app:    up to 3 POST /orders attempts
API gateway:   up to 2 upstream attempts
Orders server: up to 3 Inventory calls
```

Under bad conditions, total Inventory calls can reach:

```text
3 × 2 × 3 = 18 Inventory attempts
```

If each layer grants a **fresh 3-second timeout** and generates a **fresh operation ID**, we simultaneously increase:

- User wait time;
- Load on an already overloaded service;
- Likelihood of duplicate processing;
- Difficulty tracing root causes;
- Risk of holding locks/queues long after the caller stopped waiting.

Policies must coordinate:

- Pick an appropriate **retry-owning layer**, avoiding uncoordinated retries at every hop.
- Share an **overall deadline** across attempts, backoff, and status lookups.
- Enforce **bounded attempts**, exponential backoff + jitter, and retry quotas.
- Do not replay non-replayable request bodies like streaming uploads if client/server lack support.
- Keep the **same operation/idempotency key** across replays of the same intent.
- Use circuit breakers/concurrency limits and queue bounds to protect downstream services.

**Do not assume a proxy automatically understands `Idempotency-Key`**. If a proxy uses a retry policy, configure it appropriately for method, body, and backend contract.

## 17. Reset Connections or Truncated Responses Also Produce Uncertain Outcomes

Ambiguous outcomes do **not only** arise when a timeout clock expires. Responses can be cut after the server commits:

```text
Client ── POST /orders ──> Gateway ──> Orders
                         │
                 Orders commits order O-42
                         │
               HTTP/1.1 201 Created
               Content-Type: application/json
               Body sent halfway
                         │
                 Connection reset
```

The client may have received status `201` yet lack the full JSON containing `orderId`. Resending `POST` solely because the body failed to parse can create another order.

### HTTP Framing and `Content-Encoding`

- With HTTP/1.1 `Content-Length: 1000` and only 400 bytes received, the body is truncated.
- With `Transfer-Encoding: chunked`, lacking a valid terminating chunk makes the message incomplete.
- With HTTP/2/3, a stream reset or abnormal termination can occur after response headers.
- With `Content-Encoding: gzip`, a truncated compressed body can cause decompression/CRC errors in addition to HTTP framing errors.
- With `204 No Content` or `304 Not Modified`, **no response body exists per semantics**; do not mistake absent bodies for timeouts.

**Received status and complete body are two independent axes.** If the server reports `201` while the body is incomplete, prioritize **looking up by operation ID** before creating a new side effect.

### Connection Close Differs from Business Outcome

TCP FIN, TCP RST, TLS close, HTTP/2 `RST_STREAM`, and QUIC `RESET_STREAM` are signals at different layers. None of them automatically means "payment failed." Conversely, an HTTP `504` response is a message sent by a gateway, and also does not prove backend commit state.

## 18. Transactional Outbox and Event Consumers: Deduplication Beyond HTTP

Even when the HTTP endpoint deduplicates cleanly, side effects can continue through a message broker, webhook, or email worker:

```text
POST /orders (Idempotency-Key: K)
    │
    ▼
Orders DB: write order + outbox event in same transaction
    │
    ▼
Outbox publisher sends event to broker
    │
    ▼
Consumer sends email / reserves stock / writes ledger
```

An outbox **records the intent to emit an event in the same transaction as business data**; if the publisher crashes before broker ACK, the event may be re-sent. Consumers therefore still need **event-ID deduplication/idempotency**.

### An Event Consumer May Receive Messages Multiple Times

```text
Event E-42 received attempt 1
  → consumer executes side effect
  → crashes before ACK

Broker redelivers Event E-42
  → consumer receives attempt 2
```

If the consumer does not record **processed event IDs** or make its action idempotent, the side effect happens twice.

Design approach:

- Every event carries a **stable event ID**.
- Consumers keep a unique constraint `(consumerGroup, eventId)` or destination-resource idempotency.
- Use a transaction to atomically **write business state and processed marker** when both live in the same database.
- For external side effects (email/SMS/PSP), use **provider deduplication** or reconciliation; local DB transactions do not automatically span external services.
- Webhooks can arrive duplicated or out of order; consumers must handle **duplicates and reordering** per contract rather than assuming each event arrives exactly once.

**HTTP-ingress idempotency is necessary, not sufficient for end-to-end effects.** Achieving "one business effect" requires inspecting downstream steps after request acceptance too.

## 19. Observability and Reconciliation: What Do We Know vs. Not Know?

A useful trace links the whole journey:

```text
trace_id=tr-008-1
operation_id=op-874
idempotency_key_hash=...
method=POST
route=/payments
attempt=1
caller_timeout_ms=3000
caller_elapsed_ms=3012
caller_result=timeout
http_status=none
backend_operation_state=UNKNOWN
```

The backend may log separately:

```text
trace_id=tr-008-1
operation_id=op-874
request_received=true
provider_reference=psp-573
provider_outcome=confirmed
operation_state=SUCCEEDED
response_status_intended=201
response_delivery_to_client=unknown
```

This is an **illustrative log schema**, not HTTP headers. Because of `operation_id`, we know both logs describe **the same operation** even though the client never received `201`.

### Fields to Track

| Field | Question answered |
|---|---|
| `operation_id` / idempotency key ref | Which attempts belong to the same intent? |
| `request_id` / `trace_id` | Links hops client → gateway → backend |
| `attempt_index` | How many transmission attempts occurred? |
| `request_received` / `request_body_complete` | Did backend receive the full request? |
| `business_state` | `PENDING`, `UNKNOWN`, `SUCCEEDED`, or `FAILED`? |
| `commit_id` / provider reference | Is there commit/PSP evidence? |
| `http_status_received` | Did the client receive a real HTTP status? |
| `response_body_complete` | Did the client read the full body? |
| `failure_stage` / exception class | DNS, connect, TLS, write, upstream, response body, or parse? |
| `remaining_budget_ms` | Does time remain for a retry? |
| `reconciliation_age_ms` | How long has the operation remained `UNKNOWN`? |

Never log raw `Authorization`, tokens, card numbers, or payment bodies. Idempotency keys can link requests or look up operations; apply protection policies and avoid logging keys publicly if they act as sensitive secrets/identifiers. Log a **hash/short reference** per policy for correlation.

### Monitoring Cases Needing Manual Intervention

An operational dashboard should flag:

- `UNKNOWN` lingering past expected duration;
- Requests sharing a key with different payload fingerprints;
- Same `orderId` linked to multiple payment resources;
- PSP confirmed while internal DB remains `PENDING`;
- Duplicated or late webhooks;
- Abnormal spikes in retry counts;
- Rising client timeouts while backend commit rate remains high.

These signal a need for **reconciliation**, not proof that timed-out requests failed.

## 20. User Experience: "Unconfirmed" Differs from "Failed"

A broken UI flow looks like:

```text
POST /payments times out
→ shows "Payment failed"
→ "Pay again" button generates a new operation ID
→ risks double charging
```

A safer UX flow:

```mermaid
flowchart TD
    A["User confirms payment"] --> B["Generate stable operation ID"]
    B --> C["Send POST with idempotency key"]
    C --> D{"Result received?"}
    D -->|201 + complete data| E["Show success"]
    D -->|202| F["Show processing"]
    D -->|Timeout / 502 / 504 / truncated response| G["Show unconfirmed"]
    F --> H["GET status by operation ID"]
    G --> H
    H --> I{"Business state"}
    I -->|SUCCEEDED| E
    I -->|Definitive FAILED| J["Show failure and next-step guidance"]
    I -->|PENDING/UNKNOWN| K["Continue tracking/reconciliation"]
    K --> H
```

The diagram is a logical model; real applications must **cap polling count and observation time**, providing notifications/async handling or manual support if it takes too long. Never place an infinite polling loop in the browser.

### When the User Clicks the Button Multiple Times

Within a single operation:

- Disable the button while sending or while still unconfirmed, per UX design.
- If allowing clicks to resume/check, **retain the operation ID** of the pending operation.
- Do not create another independent payment for the same intent.
- Provide a reference code for lookup and reconciliation support.
- Allow cancelling only when a **cancellation contract** exists; cancelling the UI or HTTP request does not guarantee cancelling a committed payment.

**The `UNKNOWN` state is an engineering outcome that must be designed for**, not a rare edge case to ignore.

## 21. Business Scenarios Require Different Strategies

| Operation | If response is lost, what may have happened? | Approach |
|---|---|---|
| **Payment** | Charged/authorized/captured | Operation ID, PSP idempotency, reference reconciliation |
| **Order creation** | Order created while client missed ID | Idempotency key, `GET /operations/{id}`, or lookup by client reference |
| **Seat reservation** | Seat held with expiry | Reservation ID, state/TTL, never reserve twice |
| **Inventory deduction** | Inventory reservation recorded | Idempotent reservation, controlled release/compensation |
| **Funds transfer** | Ledger posted, response missing | Transaction reference, reconciliation, never auto-transfer twice |
| **Email/SMS send** | Provider sent while response timed out | Message ID, provider dedup/receipt; accept eventual state |
| **Report generation** | Job queued | `202` + job ID + status, do not create duplicate jobs |
| **`PUT` update resource** | Desired state applied while response lost | GET resource, ETag/`If-Match`, check concurrent updates |
| **`DELETE` resource** | Resource deleted, retry gets 404 | Idempotent intended effect, handle status per contract |
| **`GET` fetch data** | Server sent bytes, client missed them | Bounded retry/cache/conditional GET; no business mutation per semantics |

### Compensation Is Not Instant Rollback

In a saga, if charging succeeds yet order creation fails, the system may need a **refund/void/compensating action**. That is usually **a new operation with its own state and outcome**, not HTTP timeouts magically reversing a payment.

## 22. Anti-Patterns That Cause Severe Bugs

| Mistake | Risk | Fix |
|---|---|---|
| Timeout = payment FAILED | User pays again, risks double charge | Use `UNKNOWN` + status lookup |
| Generating a fresh UUID on every retry | Server treats them as separate intents | Keep one key for the logical operation |
| Inserting unique key **after** calling PSP | Concurrent requests both charge | Atomic claim before side effect, provider idempotency |
| Assuming DB unique constraint suffices for PSP | Crash between PSP commit and DB update stays ambiguous | Same PSP reference/key and reconciliation |
| Same key with altered payload | Unclear replay/mismatch | Fingerprint and reject improper key reuse |
| Expiring key TTL too early | Late retry creates new transaction | Retention aligned to contract and business risk |
| `GET status` returning 404 = never executed | Replicas/indexes may lag | Consistency contract / definitive outcome |
| HTTP `504` = never committed | Gateway missed response, upstream state unknown | Query operation |
| Receiving `201` with cut body = must re-POST | High duplicate risk | Query resource/operation |
| Client retries 5 times and gateway retries 5 times | 25x attempt amplification | Coordinate retry ownership/quotas |
| Retrying without a deadline | UI hangs and adds load | Shared budget, backoff with jitter |
| Logging only per-attempt `request_id` | Cannot link attempts of one intent | Add stable `operation_id` |
| Logging raw idempotency keys/tokens publicly | Exposes info / enables lookup abuse | Log hash/reference, enforce access control |
| Outbox replays without consumer dedup | Emails/credits/stock applied multiple times | Event ID and consumer idempotency |
| Having `PENDING` state with no recovery worker | Operations stuck forever | Leases/recovery/reconciliation |
| Assuming request abort = rollback | External side effects still occur | Best-effort cancellation + state machine |

## 23. Self-Check Exercises

**Question 1.** Client sends `POST /payments` and times out after 3 seconds. Can it conclude the payment failed?

**Answer:** No. The client only knows it did not receive a result in time. The payment may not have reached the server, may still be running, or may have committed. Operation status/idempotency/reconciliation is required.

**Question 2.** Payment server commits, then the proxy loses the `201` response. If the client retries the operation with a **new key**, what is the risk?

**Answer:** The server may treat it as a fresh request and create a second payment. Reuse the same key per contract or query the operation.

**Question 3.** `GET /orders/42` times out. Does GET have idempotent semantics?

**Answer:** Yes, per RFC 9110. Bounded retries are allowed while budget remains and the endpoint honors semantics, though never infinite retries.

**Question 4.** `POST /counters/42/increment` times out and the same body is resent. Is this method guaranteed idempotent?

**Answer:** No. Incrementing a counter is a non-idempotent side effect unless a mechanism recognizes already-processed operations.

**Question 5.** Two requests with the same `Idempotency-Key` and payload arrive concurrently. Is checking `SELECT` "key not found" before charging enough?

**Answer:** No. That has a race condition. You need a unique constraint/atomic claim plus coordinated side effects and provider dedup.

**Question 6.** Two POSTs share a key yet carry different amounts. How should the backend respond?

**Answer:** Under a deduplication contract, detect the mismatched payload fingerprint and **refuse to execute a new payment** under that key; return a clearly defined conflict/error.

**Question 7.** Database saved `PENDING`, PSP charge succeeded, server crashed before saving `SUCCEEDED`. May it call the PSP with a new ID after restart?

**Answer:** Unsafe. Query the PSP using the stable operation/provider reference or rely on provider idempotency, then update state.

**Question 8.** Client receives `504 Gateway Timeout`. Does that prove the backend never received the `POST`?

**Answer:** No. The gateway merely failed to receive an upstream response in time; the backend may have committed.

**Question 9.** API returns `202 Accepted` with `Location: /operations/op-874`. Can the UI immediately show "Payment succeeded"?

**Answer:** No. `202` only means accepted for processing; poll/check operation status until a definitive outcome arrives per contract.

**Question 10.** Status endpoint returns `200` with JSON `{"state":"PENDING"}`. Did the payment succeed?

**Answer:** Not yet. HTTP 200 on status lookup only indicates the lookup succeeded; business state is still `PENDING`.

**Question 11.** Client POST times out and an immediate status lookup returns 404. Can it conclude the first POST never ran?

**Answer:** Not automatically. You must know whether the API guarantees consistency and defines 404 as a definitive "not accepted."

**Question 12.** A PUT with `If-Match: "version-7"` succeeds, yet the response is lost. Retrying with the same `If-Match` receives `412`. What likely happened?

**Answer:** The first call updated the representation to a new version, invalidating the old precondition. Fetch the resource and check desired state/operation rather than assuming the first call failed.

**Question 13.** Why doesn't sending `Idempotency-Key` in a header automatically deduplicate across every server?

**Answer:** The header requires a server contract and implementation: scope, fingerprint, unique record, concurrency handling, retention, and recovery. HTTP infrastructure does not conjure these guarantees by itself.

**Question 14.** Is `curl exit 28` HTTP status 408 or 504?

**Answer:** No. Exit 28 is curl's tool timeout. 408/504 are HTTP statuses only when real responses arrive.

**Question 15.** Browser `fetch` receives HTTP 503. Does the promise reject automatically due to status 503?

**Answer:** Usually no. Fetch resolves `Response` with `status=503`; code must check `response.ok`/status.

**Question 16.** If the browser's `AbortSignal.timeout` expires, does the server automatically roll back a committed transaction?

**Answer:** No. Abort is a caller-side signal; server/downstream cancellation is best effort and cannot reverse committed side effects.

**Question 17.** Client has a 3-second deadline, first attempt took 2 seconds, backoff is 500 ms. How long remains for the next attempt before margin?

**Answer:** About 500 ms, not another 3 seconds. If insufficient for useful completion, stop retrying.

**Question 18.** Why is keeping a stable `operation_id` more important than merely giving each attempt a new `request_id`?

**Answer:** `operation_id` ties multiple attempts of one intent together for deduplication, lookup, and reconciliation. `request_id` usually identifies only one transmission.

**Question 19.** An outbox event is redelivered because the consumer crashed before ACK. Is HTTP-ingress idempotency enough to avoid sending two emails?

**Answer:** Not yet. Consumers need event-ID deduplication or provider idempotency because the broker can redeliver past the HTTP step.

**Question 20.** Users see "verifying payment" after a timeout. Is that worse UX than immediately saying "failed"?

**Answer:** "Unconfirmed" accurately reflects the evidence. Reporting "failed" while uncertain tempts users to pay again and get double-charged; provide clear lookup and reconciliation paths instead.

## Key Takeaways

- **A timeout is a caller wait limit, not proof the server never executed the operation.** The outcome may be `UNKNOWN`.
- **One logical operation needs one stable identifier** across HTTP attempts. Only an API with an idempotency contract protects against duplicates on POST retries.
- **An idempotent method does not guarantee every implementation is automatically safe**; understand HTTP semantics and business contracts. Order/payment `POST`s generally require dedicated protection.
- **Atomic claim + unique constraint + payload fingerprint** protect server ingestion; external side effects still need provider idempotency/reconciliation.
- **`202 Accepted` is not completion.** Status endpoints returning `200` do not mean payment succeeded if `state` is still `PENDING`.
- **`408`, `502`, `503`, `504`, client aborts, TCP resets, and truncated bodies** do not prove the backend did not commit.
- **Bounded retries, shared deadlines, backoff/jitter, status queries, and reconciliation** work together to handle timeouts without duplicate transactions.
- **Cancellation is not rollback.** Idempotency must be considered from HTTP ingress through workers, PSPs, webhooks, and consumers.
- When UI state is uncertain, **display "Unconfirmed / Checking"**, never prompting users to create fresh side effects blindly.

### References

- [RFC 9110 — HTTP Semantics: safe/idempotent methods, status 408/502/503/504, and retries](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing, incomplete messages](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 stream semantics](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 9111 — HTTP caching and conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — Exit codes](https://everything.curl.dev/cmdline/exitcode.html)
- [curl — manpage: --max-time, --fail-with-body, --write-out](https://curl.se/docs/manpage.html)
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
- [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)

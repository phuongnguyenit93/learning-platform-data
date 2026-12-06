# Testing Retries and Business Effect Counts

A client sends `POST /orders` to create an order. After two seconds, the connection drops and the client **receives no response**. If it resends the request, what happens: does the order still not exist, get created exactly once, or get created twice?

You cannot answer from status codes alone, because the first request may have reached the server, committed data, and lost its response on the return trip. That is why you must test **retries** alongside the **number of business effects actually created**. This lesson belongs to the **Communication Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, where learners examine the complete HTTP request–response journey: URLs, methods, status codes, headers, bodies, protocol versions, connections, caching, redirects, content negotiation, and transport errors.

Lesson goal: upon completion, learners can distinguish HTTP transmissions from business executions; determine when retries are safe; design ambiguous lost-response test scenarios; verify idempotency mechanisms; and detect duplicated side effects even when the system returns seemingly normal status codes.

## 1. A Request Can Be Sent Multiple Times Yet Should Create Only One Effect

Consider a checkout operation with synthetic data:

```http
POST /v1/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json
Idempotency-Key: checkout-a51d

{"cartId":"cart-17","amount":250000,"currency":"VND"}
```

Sample API contract: the same customer, same `Idempotency-Key`, and same payload represent **one ordering intent**. When the first request succeeds, the origin creates order `ord-901`. Retries with the same key and data must not create additional orders. The example system chooses to return status `201 Created` and the `Location` header of the original order; another API might return `200` or `202` depending on its contract.

Common failure timeline:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Gateway
    participant O as Order Service
    participant D as Database
    C->>P: POST /orders (attempt 1)
    P->>O: POST /orders
    O->>D: COMMIT order ord-901
    D-->>O: Success
    O-->>P: 201 Created
    Note over P,C: Response lost / timed out on return path
    P--xC: Did not receive 201
    C->>P: POST /orders (attempt 2, same key)
    P->>O: POST /orders
    O->>D: Look up result by key
    D-->>O: ord-901 already exists
    O-->>P: 201 Created, Location: /orders/ord-901
    P-->>C: 201 Created
```

If the server creates an extra `ord-902` on attempt 2, the system has created **two business effects from one intent**. The fact that the client ultimately received `201` still does not prove correct behavior.

### Four Distinct Quantities

| Symbol | Meaning | Example |
|---|---|---|
| `S` | Number of times the client actively sends a request | Client tries 2 times |
| `A` | Total requests reaching the handler/upstream, including proxy retries | Gateway also retries, so origin receives 3 times |
| `R` | Number of complete HTTP responses the client actually receives | Client receives a response only on the 2nd attempt |
| `E` | Number of committed business effects for the same intent | 1 order created, 1 payment charged |

A system can have `S = 2`, `A = 3`, `R = 1`, and `E = 1`. Deduplication tests must measure **E**, not merely count requests or responses. For an ordering operation, measure each related effect separately: orders created, inventory reservations/deductions, successful payment charges, and emitted events/notifications when the contract permits only one.

**Note:** `E = 0` can be right when a request is rejected by validation. For a successful intent, the criterion is typically `E = 1`. Tests must define expected outcomes up front, because not every HTTP request is meant to create a business effect.

## 2. HTTP Method Semantics Govern Retry Conditions

Two key concepts:

- **Safe:** the method is defined to request retrieval/observation only, not to cause business state changes as its primary purpose.
- **Idempotent:** sending the same request once or multiple times has **an equivalent intended effect on the server**. Response statuses and contents of individual attempts need not be identical.

| Method | Safe per HTTP semantics? | Idempotent per HTTP semantics? | Meaning on retry |
|---|---|---|---|
| `GET` | Yes | Yes | Ordinarily retryable on transient errors; never attach order-creation effects to `GET` |
| `HEAD` | Yes | Yes | Retrieving metadata can be retried; response has no body |
| `OPTIONS` | Yes | Yes | Capability queries can be retried; note CORS/proxy config |
| `PUT` | No | Yes | Overwrites with the same target state; later calls may return different statuses yet target state remains the same |
| `DELETE` | No | Yes | Deleting a resource once or multiple times converges to the same absent state; later calls may return `404` |
| `POST` | No | Not by default | Do not auto-retry without a deduplication contract or proof the earlier request was not applied |
| `PATCH` | No | Not by default | Depends on patch definition; repeating an increment-balance patch normally doubles the balance |

For instance, `PUT /users/7/preferences` with a deterministic body can be resent while leaving the final configuration state identical. Conversely, `PATCH /wallets/7` with a payload "add 100,000" sent twice will typically add to the balance twice unless the API guarantees idempotency.

Per HTTP semantics, servers may still write access logs, metrics, or statistics on `GET`, yet those ancillary side effects do not turn `GET` into a method requesting business state changes. A custom API where `GET /pay?amount=...` executes a payment violates standard safe-method expectations and easily causes bugs when browsers, caches, or crawlers re-invoke it.

### Idempotent Does Not Mean Identical Responses

```http
PUT /v1/profile/7 HTTP/1.1
Content-Type: application/json

{"displayName":"Lan"}
```

The first call may return `200` or `204`; the second call may validly return another status per design, provided the intended effect is the profile having `displayName = Lan`. Similarly, `DELETE` returning `204` the first time and `404` the second time does not necessarily violate idempotency.

Conversely, two `POST` calls both returning `201 Created` yet creating two distinct order IDs signal duplicate effect creation if both belong to one defined intent.

## 3. Distinguishing "Not Yet Processed" from "Unknown Whether Processed"

When a client receives a **complete HTTP response**, it can inspect status, headers, and body. When it receives only a transport-layer error (timeout, TCP reset, abnormal TLS close, HTTP/2 stream reset...), the client lacks certain proof of the business commit state.

```mermaid
flowchart TD
    A["Client sends request"] --> B{"Received final response?"}
    B -- "Yes" --> C["Evaluate status, body, API contract"]
    B -- "No" --> D{"Certain proof server never received/processed?"}
    D -- "Yes" --> E["May retry per policy"]
    D -- "No" --> F["Ambiguous outcome: may have committed"]
    F --> G{"Operation has idempotency or state verification?"}
    G -- "Yes" --> H["Retry with same key / query status"]
    G -- "No" --> I["Do not resend blindly; reconcile or handle manually"]
```

Three points where responses can be lost:

1. **Before reaching the origin:** DNS, TLS, or edge connection failures; if you know for certain the server never received the request, no side effects occurred.
2. **While the origin is processing:** the request may be running, partially processed, or committed. A client timeout does not automatically roll back an origin transaction.
3. **After the origin commits:** `201` was emitted yet lost between gateway and client. Resending without deduplication can create an extra effect.

Never infer `E = 0` from a client-side `timeout` log. In systems with queues or background jobs, `202 Accepted` likewise does not confirm the final effect has completed.

**HTTP/1.1, HTTP/2, and HTTP/3:** connection closes or stream resets have different mechanics, yet the business question is unchanged: did the server process/commit? Retry only when processing state can be safely established or the request carries appropriate protection. Never assume "stream reset = not processed".

## 4. When Should a Client or Proxy Retry?

A retry policy must consider **simultaneously** the method, error type, request body replayability, deadline, and business contract. There is no universal "retry every 5xx" rule safe for all APIs.

| Observed signal | When can it be retried? | Pitfall |
|---|---|---|
| Connect error before sending request | Generally retryable within budget | Verify exact failure stage; another proxy may have received the request |
| Read timeout / connection reset after sending | Only when idempotent, using idempotency key, or state is known | First attempt may have committed |
| `408 Request Timeout` | Retryable if matching semantics and connection state | Never assume internal layers definitely never started business work |
| `429 Too Many Requests` | When API allows and deadline permits; respect `Retry-After` if present | Aggressive retries worsen quota exhaustion |
| `502 Bad Gateway` | May be transient; needs safe policy | Gateway may have missed a response from an upstream that committed |
| `503 Service Unavailable` | Common retry candidate with backoff | Respect quotas, system load, and deadlines |
| `504 Gateway Timeout` | Only when business-safe to retry | Origin may still be running or have committed |
| `500 Internal Server Error` | Only if determined transient and allowed by contract | Some APIs commit successfully then fail building the response |
| `400`, `401`, `403`, `404`, `422` | Usually require fixing request, auth, or data | Retrying the exact same request does not fix the root cause |
| `409 Conflict`, `412 Precondition Failed` | Re-read state and resolve conflict per contract | Resending verbatim will likely keep failing |
| `301`, `302`, `303`, `307`, `308` | These are **redirects**, not transient-error retries | Watch method/body rules per code; redirects can also span layers |
| Complete `2xx` response | Normally finishes the operation | Do not retry just because you want the response to "look like last time" |

Signals are **candidates**, not commands to retry. If an upload is a non-replayable stream, the client may not be able to recreate the exact body of the earlier attempt. For APIs sending emails or transferring money, clients must know the deduplication policy before enabling auto-retries.

If the server returns:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 4
Content-Type: application/problem+json

{"title":"Service temporarily unavailable"}
```

`Retry-After: 4` suggests waiting at least 4 seconds before retrying. The header can also carry an HTTP-date. Respecting this value must still fit within the operation's **overall deadline**. `429` may include `Retry-After`; not every server provides it.

## 5. Effect-Count Models to Test

| Model | Expected behavior for one business intent | Risk |
|---|---|---|
| **At-most-once effect** | `E ≤ 1`: never duplicates effect, yet may fail to create effect | If retries are skipped or requests lost, `E = 0` |
| **At-least-once execution/delivery** | Retries until processed at least once | Without dedup, `E` can exceed 1 |
| **Effectively-once business effect** | May process multiple attempts, yet under contract conditions commits only one effect | Depends on keys, stored results, transactions, retention, and downstream integration |
| **Exactly-once end-to-end** | Overused phrase | Cannot be inferred solely from HTTP or receiving `200`; external side effects require coordination and reconciliation |

"Exactly once" is a very strong claim when multiple independent systems are involved. For example, saving an order in a DB and calling an external payment provider do not automatically share one transaction. Therefore, write precise test criteria: "For each valid `checkoutId` within the 24-hour key retention scope, at most one committed order and at most one successful charge." That is a measurable criterion; "the system guarantees absolute exactly-once" is not a useful test case.

### Naming Counts Across Boundaries

An SDK retrying 3 attempts, a gateway retrying up to 2 upstream attempts per request, and a service proxy retrying up to 3 times **can theoretically generate up to 3 × 2 × 3 = 18 calls at the final hop** if every layer triggers. Not every system hits that worst case, yet the example shows why you need a **route-wide retry budget** and retry observability at each layer.

For order creation, the ultimate target remains `E = 1`. Configuring idempotency only in the SDK offers incomplete protection if a gateway or background worker can execute the effect again; idempotency must be enforced where the **effect is committed**.

## 6. Designing an Idempotency-Key Contract

Many `POST` APIs let clients send a key identifying a logical operation:

```http
POST /v1/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json
Idempotency-Key: checkout-a51d

{"cartId":"cart-17","amount":250000,"currency":"VND"}
```

`Idempotency-Key` is a contract-defined API mechanism; never assume every HTTP server understands this header by default. When supported, the contract should publish:

1. **Key generation:** collision-resistant across intents; reuse the same key across all retries of the *same* operation, generate a new key when the user intends an independent order.
2. **Key scope:** e.g. `tenantId + endpoint + Idempotency-Key`; never let two different users collide on the same deduplication record.
3. **Request fingerprint:** bind the key to method, route, and meaningful payload. If the same key arrives with a different body, return an error per contract (e.g. `409 Conflict`) rather than silently returning the old body's result.
4. **Retention period:** e.g. 24 hours; if reused after expiration, handling may differ. Tests must respect the published window.
5. **First attempt still in flight:** concurrent duplicate retries arriving before the first finishes may block, return `202`, or `409` with lookup instructions; choose and test per API contract.
6. **Result replay:** may replay status, `Location` header, and body, or return the current state of the created resource. Business equivalence matters more than byte-for-byte identity.
7. **Which errors are stored:** decide whether successes, validation errors, or transient errors are memoized; avoid permanently caching transient errors that would block valid retries from progressing.

An idempotency key **is not authorization**. Requests must still be authenticated and authorized. Avoid putting sensitive data such as card numbers, access tokens, or unnecessary emails into keys or logs.

### Same Key, Different Payload

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: checkout-a51d
Content-Type: application/json

{"cartId":"cart-17","amount":300000,"currency":"VND"}
```

If this key was previously bound to amount `250000`, the sample system should reject reusing the key with a different payload and **create no new order**. To change the checkout, the client must create a new intent per business rules. Some APIs use `422` instead of `409` for mismatches; the exact code must be documented in the contract, not inferred from generic HTTP.

### Same Payload, Different Key

Two requests with identical bodies yet different keys **may** represent two intentional transactions. Under a contract deduplicating solely by idempotency key, creating two orders can be valid. If business rules require each `cartId` to be checked out at most once, an **explicit business constraint** is required, such as a unique constraint on `cartId` or `businessOperationId`. Do not credit idempotency keys with catching all duplicate business transactions.

## 7. Server-Side Mechanisms to Guarantee One Effect

Minimal data model:

```sql
CREATE TABLE idempotency_records (
    tenant_id      VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    fingerprint    VARCHAR(64) NOT NULL,
    state          VARCHAR(20) NOT NULL,
    response_code  INTEGER,
    response_body  TEXT,
    resource_id    VARCHAR(64),
    expires_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);

CREATE TABLE orders (
    id                VARCHAR(64) PRIMARY KEY,
    tenant_id         VARCHAR(64) NOT NULL,
    business_operation_id VARCHAR(128) NOT NULL,
    amount            BIGINT NOT NULL,
    UNIQUE (tenant_id, business_operation_id)
);
```

Processing idea (pseudo-code) when **all effects belong to a single database transaction**:

```text
handle POST /orders:
  authenticate and authorize
  identify tenant and validated operation input
  key = Idempotency-Key
  fingerprint = hash(method, route, canonical business payload)

  BEGIN TRANSACTION
    attempt to reserve (tenant, key) with unique constraint

    if reservation already exists:
      read existing record
      if fingerprint differs: reject conflict
      if completed: return stored business result
      if in progress: follow documented concurrent-request policy

    if reserved by this transaction:
      insert order with business_operation_id unique
      save completed result for (tenant, key)
  COMMIT

  return result
```

At the implementation level, unique constraints and transactions must handle races between **two concurrent requests**. Simply doing "SELECT finds no key, then INSERT order" across two parallel requests is insufficient: both may see "missing" before both create the effect. Within a single transaction, if it rolls back, both the key reservation and the effect roll back; if it commits, retries find the stored result.

**Important exception:** a single DB transaction cannot automatically roll back payment commands, emails, or webhooks already sent to external systems. For these effects, you may need a **transactional outbox**, consumer dedup/inbox, a separate idempotency key at the payment provider, controlled retries, and reconciliation. Verify using successful charge counts at the provider or settlement records, not just row counts in the orders table.

An idempotency record in `IN_PROGRESS` state also needs recovery if a process crashes. Lease durations, locks, expiry, and terminal states require explicit rules so requests never stay stuck indefinitely when an old worker dies.

### `If-Match` Also Helps, but Solves a Different Problem

For updating existing resources, an API can use ETags and conditional requests:

```http
PATCH /v1/accounts/7 HTTP/1.1
If-Match: "version-12"
Content-Type: application/json

{"change":100000}
```

If the first call updates the account to version 13, a retry carrying `If-Match: "version-12"` may receive `412 Precondition Failed`. Version preconditions prevent reapplying unintended updates, yet the client must still **read the final state** to learn whether the first attempt succeeded. `If-Match` does not replace idempotency keys for resource-creation or multi-effect workflows.

## 8. Client Retry Policy: Bounds, Backoff, and Preserving Intent

A sound policy controls at least four parameters:

- **Max attempts:** e.g. 3 total sends, not 3 retries on top of the initial attempt.
- **Per-attempt timeout:** e.g. 2 seconds per attempt; never assume a timeout canceled server processing at the origin.
- **Overall deadline:** e.g. 10 seconds including wait intervals; never let a retry chain overrun the limit.
- **Jittered backoff:** increasing delays with randomness so multiple clients do not thundering-herd a recovering server simultaneously.

Illustrative algorithm:

```text
operationId = createOncePerBusinessIntent()
idempotencyKey = createOncePerBusinessIntent()
deadline = now + 10 seconds

for attempt in 1..3:
    remaining = deadline - now
    if remaining <= 0: report outcome unknown / reconcile

    send HTTP request with:
        same method, URL, business payload, idempotencyKey
        perAttemptTimeout = min(2 seconds, remaining)

    if response is terminal success:
        return response

    if response is permanent failure:
        return failure

    if failure is transient AND replay is business-safe:
        delay = boundedExponentialBackoffWithJitter(attempt)
        if Retry-After exists:
            apply server-provided delay within remaining deadline
        wait no longer than remaining deadline
        continue

    report outcome unknown / reconcile
```

This is policy pseudo-code, not a complete SDK. Classify responses per the API; for example, a `409` from a concurrent request should not be treated as a normal transient retry if the contract prescribes polling by operation ID. For `POST`, **preserve the exact idempotency key, method, and payload** across every attempt. Never generate a new key after each timeout, as that defeats deduplication.

Retries address only potentially transient failures. If a token expires, refresh credentials per the auth flow before resending; if a payload is invalid, retrying identical data will not succeed. When a client cancels due to timeout, the server task may still run; if needed, provide a status-lookup API by `operationId`.

### Coordinating Multi-Layer Retries

Know where retries occur: SDK, browser/service worker, API gateway, load balancer, service mesh, queue worker, or payment adapter. Having 3 attempts per layer does not mean the overall path retries only 3 times.

A common approach designates **one layer responsible for business retries**, keeping transport retries tightly bounded; propagate deadlines/correlation IDs, measure total attempts, and guard effects at the commit point. In multi-proxy systems, tests must traverse the **real call path**, because calling the origin directly will not exercise gateway retry policies.

## 9. Business Effect Testing Matrix

Suppose the test API creates one order per `businessOperationId`; on success, there must be exactly one order and one charge. The measurement standard must be **committed state**, rather than only the final response status.

| ID | Fault / input | Response & retry checks | Effect-count check |
|---|---|---|---|
| **RT-01** | Send valid `POST` once | Succeeds per contract | `E_order = 1`, `E_charge = 1` |
| **RT-02** | Resend same key + body after success | Result points to same order, no new order created | Still `E_order = 1`, `E_charge = 1` |
| **RT-03** | Drop response **after server commits**, client retries | First attempt times out/resets, second confirms same operation | Still one order and one charge |
| **RT-04** | Drop request **before server receives** | Retry reaches success | Final total effects `= 1` |
| **RT-05** | Two concurrent requests with same key/body | One creates, the other waits/gets in-progress/replays per contract | At most 1 per effect |
| **RT-06** | Same key, different body or amount | Returns mismatch error per contract | No second order/charge created |
| **RT-07** | Different key, identical body | Per contract: either two valid intents or rejected by business rule | Effect count matches business uniqueness rules |
| **RT-08** | Resend after key expires | Observe retention policy and business state | Do not assume infinite dedup without a commitment |
| **RT-09** | Gateway returns `502`/`504` while origin commits | Retry only with idempotency guarantee | Never duplicate order/charge |
| **RT-10** | `429`/`503` with `Retry-After` | Waits properly, obeys deadline and max attempts | No burst retries or duplicate tasks |
| **RT-11** | `400`/`401`/`422` from bad data/auth | Does not auto-retry identical request fruitlessly | `E = 0` |
| **RT-12** | Multi-layer retries SDK → gateway → worker | Count attempts per hop and deadline | `E = 1` despite multiple executions |
| **RT-13** | Origin/process crashes after DB commit before responding | Retry retrieves committed result | `E = 1` |
| **RT-14** | Payment provider commits yet response to order service is lost | Reuses provider key, reconciles state | One actual charge, not just one order row |
| **RT-15** | Repeated `PUT`/`DELETE` or `PATCH` with `If-Match` | Status may differ across attempts | Final state accurate, no unintended extra effects |

At minimum, include tests for **success, lost response after commit, concurrency, changed payload, and retry budget**. Do not enable all fault types in production; use staging, payment provider sandboxes, and test data to construct controlled scenarios.

## 10. Practicing with `curl` in Staging

The host `shop.example.test`, order IDs, and data in this lesson are illustrative only. Replace them with an authorized staging environment and never use real payment accounts. Sample contract setup: identical `Idempotency-Key` with identical payload returns the **same `Location`** and creates only one order.

### 10.1. First Submission

```bash
curl --verbose --include \
  --max-time 5 \
  -X POST 'https://shop.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-checkout-17' \
  --data '{"cartId":"cart-17","amount":250000,"currency":"VND"}'
```

Record status `201`, header `Location: /v1/orders/ord-901`, and the actual order ID received. `--max-time 5` limits only client wait time; **it does not prove the server stops processing** when expired.

### 10.2. Retry with Same Key and Body

```bash
curl --verbose --include \
  --max-time 5 \
  -X POST 'https://shop.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-checkout-17' \
  --data '{"cartId":"cart-17","amount":250000,"currency":"VND"}'
```

Under the sample contract, the response still references `ord-901`. A mandatory verification step is querying the source of truth to confirm no duplicate order was created. Comparing response bodies alone is insufficient.

### 10.3. Retry with Same Key but Different Data

```bash
curl --include \
  -X POST 'https://shop.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-checkout-17' \
  --data '{"cartId":"cart-17","amount":300000,"currency":"VND"}'
```

Expected per the example contract: conflict error and no new order for amount `300000`. Verify the backend did not silently accept the new request and did not return the old response as if it matched the new payload.

### 10.4. Simulating a Lost Response After Commit

Run a **fault-injection proxy** in front of the staging API. Configure rule: forward the entire request to the origin, wait for the origin to commit successfully, then **drop the response** on the return path. The client receives a timeout/reset and retries **with the same key/body**. Observe from both sides:

```text
Client -> Fault Proxy -> Gateway -> Order Service -> Database
                              (COMMIT ord-901)
Client <- X  Response dropped by fault proxy after commit

Client -> Fault Proxy -> Gateway -> Order Service
                              (find checkout-a51d -> ord-901)
Client <- 201 / same order
```

If you only disconnect the client before the request reaches the origin, the test fails to simulate the hardest problem: **the commit happened, yet the client does not know**. When using a proxy simulation, verify via logs/transactions that the commit finished before the response was dropped. Fault-injection setup depends on the test tool; never run disruptive network commands outside test environments.

### 10.5. Checking Real Effects in Test Data

Suppose staging allows querying test data by `businessOperationId`:

```sql
SELECT COUNT(*) AS created_orders
FROM orders
WHERE tenant_id = 'tenant-test'
  AND business_operation_id = 'checkout-17';

SELECT COUNT(*) AS successful_charges
FROM payment_transactions
WHERE tenant_id = 'tenant-test'
  AND business_operation_id = 'checkout-17'
  AND state = 'SUCCEEDED';
```

Expect each count to equal `1`. When charging via a third party, local tables may not reflect all transactions; cross-check the provider transaction ID in the sandbox as well. If an event queue exists, also count **business events processed with effect**, not just published messages.

## 11. Integration Test Example with Java and JUnit 5

The test below runs on Java 11+ with JUnit 5. It verifies that two POSTs with the same key/body reference **one resource URL** per the sample contract. Configure the staging environment via `ORDERS_TEST_URL`; do not run against production because the test creates data.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderRetryContractTest {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    @Test
    void sameIdempotencyKeyReturnsSameOrder() throws Exception {
        String endpoint = System.getenv("ORDERS_TEST_URL");
        assertTrue(endpoint != null && !endpoint.isBlank(),
                "Set ORDERS_TEST_URL to a staging /v1/orders URL");

        String key = "test-" + UUID.randomUUID();
        String cartId = "cart-" + UUID.randomUUID();
        String body = "{\"cartId\":\"" + cartId
                + "\",\"amount\":250000,\"currency\":\"VND\"}";

        HttpResponse<String> first = sendOrder(endpoint, key, body);
        HttpResponse<String> retry = sendOrder(endpoint, key, body);

        assertEquals(201, first.statusCode());
        assertEquals(201, retry.statusCode());
        String firstLocation = first.headers()
                .firstValue("Location").orElseThrow();
        String retryLocation = retry.headers()
                .firstValue("Location").orElseThrow();
        assertEquals(firstLocation, retryLocation);

        // Separate verification via test DB or audit API:
        // countCommittedOrders(cartId) == 1
        // countSuccessfulCharges(cartId) == 1
    }

    private HttpResponse<String> sendOrder(
            String endpoint, String key, String body) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(endpoint))
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", key)
                .POST(HttpRequest.BodyPublishers.ofString(body))
                .build();
        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }
}
```

In the example, a new `cartId` is generated with UUID to isolate each run; the staging environment must permit this ID or the test fixture must **create a valid cart beforehand**. If the API requires an existing cart, sending a random unregistered ID will return a validation error and fail to test retries.

In this test, comparing `Location` **proves only response consistency**. To prove no duplicate effects occurred, the test suite must include **independent** checks against the DB/audit API and payment sandbox (noted in the two comments). To test post-commit timeouts, use a fault-injection proxy or fixture server controlling when responses drop; sending two successful calls does not cover that failure mode.

Extend tests using a concurrent executor to fire two requests with the same key simultaneously; after requests finish, wait for eventual consistency within the published bound and verify one order, one charge. Tests must control fixture state and use fresh keys per case to avoid stale results from prior runs.

## 12. Logging and Metrics to Catch Duplicate Creation

A retry bug is hard to trace if each layer has only its own HTTP request ID without a shared identifier for the business intent.

| Suggested field | Purpose |
|---|---|
| `business_operation_id` | Groups all attempts belonging to one intent, e.g. checkout |
| `idempotency_key_hash` | Correlates keys without exposing raw sensitive values |
| `trace_id` and `request_id` | Joins the path through CDN/gateway/service |
| `attempt_number` and `retry_source` | Distinguishes SDK, gateway, service mesh, worker |
| `method`, `route`, status, upstream_status | Identifies which layer returned an error and whether rewrites occurred |
| `order_id`, `payment_provider_txn_id` | Links to committed effects |
| `dedup_outcome` | `new`, `replay`, `in_progress`, `payload_mismatch` |
| `duration`, `deadline_remaining` | Separates network timeouts from slow processing |

Example coherent event sequence:

```text
op=checkout-17 attempt=1 source=client method=POST edge_status=504
op=checkout-17 attempt=1 service_commit=ord-901 payment=pay-201
op=checkout-17 attempt=2 source=client method=POST edge_status=201
op=checkout-17 attempt=2 dedup_outcome=replay resource=ord-901
```

This is **one** commit despite two requests. From here you can measure retry rate, retries unexpectedly creating new effects, `dedup_outcome=replay` ratio, unresolved timeouts, and retry amplification per gateway.

Across hops, correlation headers may be stripped/altered or spoofed externally. Configure gateways to trust headers only from trusted components; never treat client-supplied `X-Request-ID` as sole proof of authorization or idempotency.

## 13. Common Implementation and Testing Mistakes

**Mistake 1 — Retrying `POST` with a new key after seeing `504`.** If the first attempt already created an order, the next attempt creates another. The right approach is reusing the same key or checking operation status.

**Mistake 2 — Checking request counts instead of effect counts.** An API can receive 5 requests and properly create one order; it can also receive 1 request, emit two events, and wrongly charge twice. Measure all critical side effects.

**Mistake 3 — Using HTTP caching as `POST` deduplication.** Normal caching addresses representation distribution, not transactional uniqueness. `Cache-Control`, `ETag`, and `Vary` play different roles from idempotency keys.

**Mistake 4 — Immediately resending every `5xx` status.** Retry storms overload upstream further and can multiply effects. Use jitter/backoff, deadlines, max attempts, and proper error classification.

**Mistake 5 — Ignoring races when identical keys arrive concurrently.** Sequential two-request tests can pass even while two concurrent requests both create orders; concurrency tests and unique constraints/transactions are required.

**Mistake 6 — Deduplicating only orders while still charging twice.** A DB transaction does not guard side effects sent to a payment provider. Downstream idempotency and real outcome reconciliation are needed.

**Mistake 7 — Replaying an expired key and concluding the system is broken.** Evaluate against the published retention period. If business rules require deduplication longer than TTL, the design needs a separate business uniqueness constraint.

**Mistake 8 — Treating `202 Accepted` as completed effect.** The task may still be queued, retried internally, or fail later; verify final state by operation ID.

**Mistake 9 — Testing only directly against the origin.** Gateways, service meshes, browsers, or SDKs may auto-retry and alter total request counts. Tests must traverse the real communication path to catch multi-layer retries.

## 14. Scenario Exercises

### Exercise A — Timeout After Commit

Client `POST /orders` with key `op-100`; server commits `ord-100`, then gateway returns `504` to the client. SDK retries three times with three different keys and the DB ends up with four orders.

**Question:** How many business intents existed? What is the root cause and how do you fix it?

**Solution:** One intent, yet four order-creation effects. The SDK must retain one key per intent; the server must enforce atomic deduplication where orders commit; retest by dropping the response post-commit and verifying `E_order = 1`.

### Exercise B — Two Concurrent Requests

Two checkout tabs submit the same `Idempotency-Key` and body simultaneously. Server code runs `SELECT`, sees no key yet, and each request `INSERT`s an order. Two orders are created.

**Question:** Why did sequential tests miss the bug? How do you prove the fix?

**Solution:** This is a check-then-write race. Use a unique constraint and appropriate transaction/locking; run concurrent tests repeatedly with fresh keys, measuring actual order and charge counts after all attempts settle.

### Exercise C — Latest State Differs from Old Response

First `PATCH` with `If-Match: "v8"` adds reward points; server commits `v9` yet the response is lost. Retry returns `412 Precondition Failed`.

**Question:** Does `412` guarantee the first attempt failed?

**Solution:** No. The old version condition may fail because the first attempt succeeded or because another actor modified it. The client must query/audit state and operation ID to distinguish; blindly retrying with the new version could double-credit points.

### Exercise D — Gateway and Worker Both Retry

SDK uses 2 attempts; gateway uses 3 attempts per request; queue worker processes 2 times. Without dedup, total executions can grow larger than expected. Propose at least three metrics.

**Solution:** Measure attempts at each hop, messages processed by workers, and committed orders/charges per business operation ID; add metrics for dedup replays, timeouts, and retry budgets. Deduplication must cover the effect-creation point.

## 15. Test Completion Criteria

A retry test suite meets requirements when data proves:

- **Business intent is clearly identified:** you know which requests are attempts of the same operation and which are new intents.
- **Conditional retry policy:** methods, network states, statuses, `Retry-After`, timeouts, backoff, and total attempts are defined.
- **Ambiguous failures are simulated:** includes at least the scenario where origin **committed yet client received no response**.
- **Concurrency is covered:** two or more simultaneous requests with the same key do not create multiple effects.
- **Real effects are counted:** verifies orders, payments, inventory, or downstream events from independent sources, not solely HTTP status.
- **Keys and payloads obey contract:** same key + same payload, same key + different payload, different key + same payload, and key retention duration are all tested.
- **Full path is observable:** you know client sends, proxy/worker retries, and final commits to diagnose issues.
- **HTTP success is not mistaken for business success:** `200`/`201`/`202` responses are only partial evidence; systems can complete asynchronously or partially.

The decisive point is that **retries may increase the number of requests crossing the network, yet must never increase the number of business effects beyond the contract**. Good testing injects faults at the right moment, identifies every retrying layer, and proves the committed state of a business intent.

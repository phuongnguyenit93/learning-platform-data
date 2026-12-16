# Testing Scope for Timeouts, Retries, Caching, and Idempotency

In HTTP contracts, methods, paths, headers, status codes, and response payloads are items two services can agree upon and verify. Yet in live production systems, a call can also time out, be retried, serve cached data, or be submitted multiple times for the same business request (idempotency). These behaviors can trigger severe integration failures even when the API's JSON schema never changes.

In Java/Spring systems, Pact, Pact Broker, and Spring Cloud Contract help verify **commitments observable at the HTTP boundary**: for example, the provider returning `429` with `Retry-After`, supporting `ETag` and `304`, or accepting an `Idempotency-Key` header. They do not prove the network always responds within deadlines, the client retries on the right cadence, distributed caches stay consistent, or a transaction is recorded exactly once under concurrent requests.

This lesson focuses on **drawing testing boundaries**: what belongs in consumer/provider contracts, and what must be tested via client-side logic tests, stateful integration tests, network-fault tests, or load tests.

## 1. Distinguishing the Four Behaviors and Their Assurance Boundaries

Suppose `checkout-service` calls `payment-service` over HTTP to create a payment. The client sets a 2-second timeout, may retry on transient errors, and attaches an idempotency key to avoid charging twice for one checkout. A GET endpoint looking up payments may use caching/conditional requests to reduce load.

| Topic | Commitments visible over HTTP | What contract tests do NOT verify on their own |
|---|---|---|
| **Timeout** | Error statuses `408`, `503`, `504` when actually returned; agreed error body | Network latency, whether client actually cancels after 2 seconds, latency SLAs under load |
| **Retry** | Statuses `429`/`503`, `Retry-After`, responses when requests are resent | Attempt counts, backoff intervals, jitter, stopping retries on time, safety when responses drop |
| **Cache** | `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `304 Not Modified` | Cache hit ratio, actual CDN expiration, system-wide invalidation, race consistency |
| **Idempotency** | `Idempotency-Key` header, status codes, bodies, and errors per published policy | Zero duplicate rows under concurrent load, database atomicity, crash recovery mid-flight |

A passing contract test answers "does the provider satisfy the **published interaction**?" It does not fully answer "does the overall system survive all timing faults and duplicate submissions?" Those two questions require different testing methods.

### Four complementary testing layers

1. **Consumer contract tests:** consumer calls mock servers/stubs generated from contracts, verifying constructed requests and handling of described responses.
2. **Provider verification:** real provider runs in a test environment, prepares provider states, and verifies responses for published interactions.
3. **Client/integration resilience tests:** use fake clocks, fake HTTP servers, fault injection, or controlled real dependencies to simulate timeouts, connection resets, retry sequences, cache hits/misses, and repeated requests.
4. **End-to-end/load/failure tests:** test multi-component concurrency, cache/broker/database infrastructure, and deployment-scale failure scenarios.

A system may need all four, though not every behavior needs a test at every layer. Prioritize risks that users or downstream systems actually face.

## 2. Timeout: What Belongs in an HTTP Contract?

### 2.1. A client-side timeout is not an HTTP status code

If `checkout-service` waits on `payment-service` past 2 seconds and aborts the call, **the client may receive no HTTP response at all**. That is a client/transport timeout. Do not write a pact saying "after 2 seconds provider returns HTTP 408" to represent that case.

Distinguish clearly:

- **Client-side timeout:** client enforces its own deadline or read/response timeout; the call ends via exception/cancellation without an HTTP status from the provider.
- **HTTP 408 Request Timeout:** server replies that it did not receive a complete request within its wait window. This is not the default code for a client waiting too long on a response.
- **HTTP 504 Gateway Timeout:** a gateway/proxy replies because it did not receive a timely response from upstream. Clients genuinely can receive an HTTP 504 response.
- **HTTP 503 Service Unavailable:** server/gateway is temporarily unable to handle requests, optionally with `Retry-After`; the cause need not be a timeout.
- **Connection refused/reset, DNS failure, TLS failure:** transport or connectivity errors, not valid HTTP response interactions from the provider.

If an API defines an error structure for `503` or `504`, contracts can verify that structure. Yet the client's chosen **2-second** deadline must be tested in client configuration and behavior tests, typically against a slow fake server or controllable clock.

### 2.2. What should go into contracts

Suppose `payment-service`'s gateway has the convention:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/json

{
  "code": "PAYMENT_UPSTREAM_TIMEOUT",
  "retryable": true
}
```

If the consumer relies on `code` and `retryable` to decide whether to show "System busy" or choose retry behavior, those fields belong in the contract. If the consumer ignores `message` and `traceId` contents, do not lock them to fixed values.

Conversely, pacts **should not** assert that a provider "must respond within 2000 ms" when the goal is verifying structure and compatibility. Typical contract test environments lack representative load, network, and timing conditions to prove SLAs.

### 2.3. Testing client behavior on timeout

For a payment call with side effects, a timeout creates an **unknown outcome**: the request may never have reached the provider, arrived without processing, or succeeded while the response was lost. Clients must never assume "timeout means payment failed."

A consumer resilience test might verify:

```text
Given:
  HTTP client configured with 2 s response timeout
  Fake server holds connection open without responding
When:
  checkout calls POST /v1/payments
Then:
  client terminates per timeout policy
  never asserts definitively "not paid"
  if retrying, preserves the exact same Idempotency-Key
  if outcome remains unknown, queries payment status or reports pending processing
```

This test requires delay injection and/or test clocks. Pact ensures related request/response interactions match the contract; it cannot verify deadlines or cancellation behavior by itself.

## 3. Retry: Contracts for HTTP Signals, Separate Tests for Retry Algorithms

Retrying is **sender-side behavior** deciding whether to resend after a failure. The provider supports retries by emitting consistent error codes and headers, yet does not control the consumer's retry schedule.

### 3.1. Agree on which scenarios are retryable

Illustrative policy for a payment client:

| Call outcome | Retry consideration | What to test |
|---|---|---|
| `429 Too Many Requests` | Usually retryable after an appropriate delay | Contract for `429`/`Retry-After`; consumer test for waiting |
| `503 Service Unavailable` | Retryable if operation is safe and within budget | Contract for response; resilience test for attempt count/backoff |
| `502`/`504` | Depends on API policy; never treat every POST as safe | Error-branch tests and deduplication |
| Connection reset or timeout with no response | Unknown whether server processed request | Resilience + idempotency integration tests |
| `400` from invalid input | Normally do not retry unchanged request | Consumer test stops retrying |
| `401`/`403` | Do not retry blindly | Separate auth flow, no tight loops |
| `409` from idempotency key conflict with different payload | Must never retry same key with new payload | Error contract and client logic tests |

This table illustrates a policy; the permitted retryable code set must align with API semantics and agreed rules. Specifically, **HTTP method safety/idempotency** and **business safety upon replay** must be evaluated together.

Under HTTP semantics, GET, HEAD, OPTIONS, and TRACE are defined as safe; PUT and DELETE are idempotent in intended effect. POST has no default idempotency guarantee. A retried DELETE might return `404` after an initial `204`, yet the intended end state remains that the resource no longer exists. A retried payment POST can create duplicate charges unless the system implements explicit deduplication.

### 3.2. Retry-After headers can belong in contracts

`Retry-After` can carry **non-negative integer seconds** or an **HTTP-date**. Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/json

{"code":"RATE_LIMITED"}
```

If the consumer reads `Retry-After`, the contract should constrain header presence and format/value to the degree needed by the consumer. For varying wait durations, format matchers are usually better than hard-coding exact seconds. A separate interaction can describe the succeeding response after rate limits lift.

In Java/Spring, Spring Cloud Contract can express a response scenario in concise Groovy DSL:

```groovy
Contract.make {
    description "Report temporary rate limiting"
    request {
        method GET()
        urlPath("/v1/payments/PAY-42")
    }
    response {
        status 429
        headers {
            contentType(applicationJson())
            header("Retry-After", "3")
        }
        body(code: "RATE_LIMITED")
    }
}
```

This illustrates **HTTP 429 and the header the consumer depends on**. In real projects, use appropriate matchers when wait times vary dynamically and configure provider states to put the provider into a rate-limited condition. This contract does not dictate that consumers wait exact 3 seconds or retry exact 2 times.

### 3.3. Retry counts, backoff, and jitter belong in resilience tests

Suppose a consumer allows up to 3 attempts (initial call + up to 2 retries), bounded exponential backoff, and stops once an overall deadline expires. Client tests should verify:

- Retries trigger on permitted codes/exceptions and stop on `400`, `403`, or unrecoverable errors.
- `Retry-After` is respected when required by policy; avoids retry storms.
- Attempt caps and total timeout budgets are never exceeded.
- Pending requests cancel when the parent task is cancelled.
- The exact same idempotency key and business payload are preserved when retrying a POST.
- Once a retry succeeds, the consumer processes the success response exactly once in UI/business state.

Use WireMock, MockWebServer, fake clocks/test schedulers, or equivalent tools to simulate sequences like `503 → 503 → 200` and assert call counts. Never turn retry counts or backoff curves into provider pacts, because providers are not responsible for consumer retry scheduling.

**Design warning:** if a POST's initial response is lost to a timeout, the client cannot tell whether the provider created the resource. Retrying is safe only when deduplication exists or after reconciling state. This ties directly into idempotency.

## 4. Cache: What Is Truly Part of the Contract?

Caching has two faces. The **protocol face** appears in HTTP headers and statuses emitted by the provider. The **execution face** lives inside client caches, proxies, CDNs, or distributed cache layers.

Contract testing fits the protocol face; integration and operational tests verify actual cache execution.

### 4.1. Caching headers and limits of assurance

Examples:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "payment-v7"

{"paymentId":"PAY-42","status":"PAID"}
```

If clients or gateways rely on `Cache-Control`, `ETag`, `Vary`, or `Last-Modified`, their presence and semantics belong in contracts. Note:

- `no-store`: directive forbidding caches from storing responses under HTTP rules.
- `private`: response is not for shared caches; does not automatically wipe all local copies immediately.
- `max-age=60`: freshness lifetime per HTTP directive; does not prove a CDN expires entries to the exact second.
- `ETag`: validator representing a resource representation version; `If-None-Match` enables conditional requests.
- `Vary`: declares which request headers influence cached representation selection. For personal data, enforce proper caching and authorization policies; one header alone never substitutes for security design.

If an API returns sensitive payment details, design cache policies carefully. Contracts can enforce `Cache-Control: no-store` on sensitive responses when that is an API commitment. Still, contract tests cannot prove a misconfigured proxy will not store data.

### 4.2. Conditional GET and HTTP 304 are testable interactions

Illustrative flow:

```text
Call 1
GET /v1/catalog/items/SKU-7
→ 200 OK
  ETag: "sku7-v3"
  Cache-Control: public, max-age=60
  body: {...}

Call 2 (client already holds representation and validator)
GET /v1/catalog/items/SKU-7
If-None-Match: "sku7-v3"
→ 304 Not Modified
  ETag: "sku7-v3"
  (no response body)
```

Contracts should verify requests carrying `If-None-Match`, providers returning `304`, and required headers when the validator remains current. When the resource changes, another interaction can expect `200` with a body and a new validator.

This fits Spring Cloud Contract or Pact well. Illustrative Groovy contract structure for conditional GET:

```groovy
Contract.make {
    description "Valid ETag returns 304"
    request {
        method GET()
        urlPath("/v1/catalog/items/SKU-7")
        headers {
            header("If-None-Match", '"sku7-v3"')
        }
    }
    response {
        status 304
        headers {
            header("ETag", '"sku7-v3"')
            header("Cache-Control", "public, max-age=60")
        }
    }
}
```

The contract defines no body for `304`, since this response type must not carry representation content. Provider verification needs reproducible test data/validators so `304` triggers reliably.

In Java/Spring, provider/integration tests can also use `MockMvc` to inspect detailed responses:

```java
mockMvc.perform(get("/v1/catalog/items/SKU-7")
        .header(HttpHeaders.IF_NONE_MATCH, "\"sku7-v3\""))
    .andExpect(status().isNotModified())
    .andExpect(header().string(HttpHeaders.ETAG, "\"sku7-v3\""))
    .andExpect(content().string(""));
```

This is a provider HTTP assertion; it does not measure cache hit ratios, real expiration times, or cross-node cache invalidation.

### 4.3. What must be tested outside contracts

The following are not proven merely because `304` or `Cache-Control` matches a pact:

- Does a proxy/CDN actually key caches by `Vary` and `Authorization`?
- After data updates, does the cache invalidate properly when required?
- Does the client correctly reuse its stored representation upon receiving `304`?
- Is stale data acceptable, or does it cause wrong business decisions?
- Do cache keys include tenant/user/locale when required?
- Does high traffic trigger cache stampedes or thundering herds?

Run integration tests against real cache configurations, mutating data across multiple requests and testing multi-tenant/multi-role cases. Never attribute these assurances to contracts merely because responses emit valid validators.

## 5. Idempotency: The Hardest Boundary When Retrying Write Requests

**Idempotency** means executing the same operation multiple times has the **same intended effect** as executing it once. Subsequent calls do not necessarily have to return the exact same status or identical bytes.

In HTTP, PUT and DELETE are defined as idempotent by method semantics, yet implementation code can still get it wrong. POST is not idempotent by default. For operations like creating payments, booking tickets, or issuing invoices, application-level idempotency is required whenever consumers may retry after timeouts.

### 5.1. Idempotency-Key conventions

Suppose an API defines:

```http
POST /v1/payments
Content-Type: application/json
Idempotency-Key: pay-checkout-42

{
  "orderId": "ORD-42",
  "amountCents": 125000,
  "currency": "VND"
}
```

Business policies **must be explicitly published**, for example:

1. For a new key, the provider creates one payment and returns a success response.
2. For the **same key and same operation payload**, the provider creates no second payment. The API returns the result published per agreed policy.
3. For the **same key with a different payload**, the provider rejects with an agreed error code instead of silently reusing the prior result.
4. Key scoping (e.g., per merchant/tenant) and retention TTL are explicitly defined, with post-expiration behavior documented.
5. If two requests with the same key arrive concurrently, the provider applies atomic synchronization/persistence fitting business requirements.

One API may return `201 Created` on the first call and `200 OK` on replay; another may return `201` both times. `409 Conflict` may be used while a key is in flight, or a distinct error code may handle key reuse with mismatched payloads. **No universal rule forces every system to pick the exact same codes**; contracts must reflect the actual designed policy.

Example of **one** contract choice:

```text
First call:
  POST /v1/payments
  Idempotency-Key: pay-checkout-42
  → 201 Created
  body: {paymentId: "PAY-42", status: "ACCEPTED"}

Replay with same key, same payload:
  POST /v1/payments
  Idempotency-Key: pay-checkout-42
  → 200 OK
  body: {paymentId: "PAY-42", status: "ACCEPTED"}

Same key with different amountCents:
  POST /v1/payments
  Idempotency-Key: pay-checkout-42
  → 409 Conflict
  body: {code: "IDEMPOTENCY_KEY_REUSED"}
```

Consumers can use status codes and `paymentId` to determine whether the operation already completed. Contracts must constrain headers, data types, and errors the consumer actually handles.

### 5.2. What do Pact and Spring Cloud Contract prove?

Separate interactions can be written for:

- Request missing `Idempotency-Key` when required by the API.
- Valid request with a fresh key.
- Duplicate key after a completed operation.
- Duplicate key with a differing payload.
- "Same key currently in progress" if the API specifies a distinct response for it.

In Pact, **provider states** per interaction can set up "key does not exist," "key already processed," or "key bound to different payload." During provider verification, the provider must return status, headers, and body per pact. In Spring Cloud Contract, contracts generate matching provider tests and stubs; provider state data must be seeded in the appropriate test layer.

However, having two separate passing interactions **does not prove** two consecutive live requests share an idempotency store, nor does it prove only one payment is created under concurrent requests. Matchers inspecting only HTTP responses miss a system silently inserting two rows into the database.

### 5.3. Business-effect verification belongs in integration tests

An integration test should issue two real requests to the same provider instance with identical keys and payloads, then inspect final persisted state:

```java
@Test
void sameKeyMustNotCreateTwoPayments() {
    PaymentRequest request =
        new PaymentRequest("ORD-42", 125000, "VND");

    PaymentResponse first =
        paymentClient.create("pay-checkout-42", request);
    PaymentResponse repeated =
        paymentClient.create("pay-checkout-42", request);

    assertThat(repeated.paymentId()).isEqualTo(first.paymentId());
    assertThat(paymentRepository.countByOrderId("ORD-42"))
        .isEqualTo(1);
}
```

This is **conceptual code**: `paymentClient` and `paymentRepository` belong to a hypothetical app, not Pact or Spring Cloud Contract APIs. Tests must run against real storage or a representative integration environment.

Other cases to cover include two concurrent requests sharing a key, mismatched payloads sharing a key, restarts mid-processing, lost responses after commit, key expiration, cross-tenant key isolation, and retries routed to different instances. These belong in integration/concurrency/fault tests and cannot be concluded from a pact alone.

### 5.4. Timeout + retry + idempotency must be designed together

A dangerous failure follows this sequence:

```text
checkout-service                  payment-service
       |  POST /payments, key K          |
       |-------------------------------->|
       |                         persists payment P successfully
       |              (201 response lost on network)
       |         client timeout          |
       |  POST /payments, key K          |
       |-------------------------------->|
       |                         detects K already processed
       |<--------------------------------|
       |  returns payment P result       |
```

If the client generates a **fresh key** on retry, the provider treats it as a new transaction and creates a second payment. Thus, contracts must protect the consumer sending `Idempotency-Key` per convention; client tests must confirm retries of the same operation keep the **same key**; provider integration tests must prove the idempotency store behaves atomically and returns the same business outcome.

Contracts should capture conditions that genuinely govern interface behavior. They do not need to prescribe database locking algorithms, isolation levels, or internal provider caches.

## 6. Combining Scenarios into a Coherent Test Strategy

Suppose a system includes `checkout-service`, `payment-service`, and `catalog-service`. This risk-allocation table prevents writing the wrong kind of test:

| Scenario | Verified via contract | Supplemental tests |
|---|---|---|
| `payment-service` returns `429` with `Retry-After` | Status, headers, and error body | Client parses delay, waits, and caps retries per policy |
| Gateway returns `504` with API error code | Status, error schema, and fields consumer reads | Live gateway/upstream timeout behavior |
| Connection drops before HTTP response | No response for provider contract to verify | Fault injection, client timeout/cancellation tests |
| Retried POST keeps same `Idempotency-Key` | Verified in consumer interaction | Client resilience test across multiple attempts |
| Provider returns same `paymentId` for processed key | Interaction with "key exists" provider state | Two-request integration test, race/concurrency, and database check |
| GET with `If-None-Match` receives `304` | Request header, status, validator, empty body | Client reuses cached representation |
| `Cache-Control: no-store` on sensitive data | Header per agreed convention | Inspect proxies, cache configuration, and authorization |
| Cache invalidated after data mutation | Optionally model certain HTTP states | Integration test: update → read sequence verifying freshness |
| p95 latency under high load | Not proven by contracts | Load/performance tests |
| Max 2 retries with backoff/jitter | Not a provider HTTP contract obligation | Policy unit/integration tests with fake clock/server |

### Interaction design principles

**Verify what the consumer needs, not every system behavior.** If the consumer relies on `Retry-After`, include it in the contract. If the consumer ignores `message` wording, do not lock every character of `message`.

**Split cases by observable state.** For idempotency, a "new key" interaction differs from "existing key" and "conflicting key." For caching, `200` for fresh content differs from `304` for a valid validator. Provider states must be independent and reproducible.

**Never make wall-clock duration a primary contract assertion.** CI environments have fluctuating latency; asserting "response under 100 ms" causes flaky failures. Use dedicated benchmark/performance tests with controlled environments and thresholds.

**Never infer data side effects from stubs.** A mock server can return the same `paymentId` repeatedly from fixtures without proving the provider avoided inserting duplicate database rows.

**Never auto-retry every POST.** Retry only when the operation has deduplication, reconcilable outcomes, and a policy accounting for servers completing work when clients lose responses.

## 7. Applying This in Java/Spring Workflows and CI/CD

A test workflow can be structured as:

1. **Consumer defines HTTP conventions:** error responses it recognizes, `Retry-After`, cache validators, `Idempotency-Key` requirements, and corresponding status responses.
2. **Consumer contract tests:** run real HTTP client logic against the Pact mock server or Spring Cloud Contract stubs; describe requests/responses the client actually uses.
3. **Provider verification:** with Pact, verify contracts published to Pact Broker while preparing provider states for "rate limited," "valid ETag," or "key already processed"; with Spring Cloud Contract, run generated provider tests. Do not attach timing or concurrency conclusions to these results.
4. **Separate resilience/integration tests:** simulate timeouts, connection resets, `503 → 200` sequences, verify retry policies, send duplicate requests against real storage, check cache invalidation, and run concurrency tests where needed.
5. **CI/CD:** publish contract versions and verification results. With Pact Broker, combine versions and deployment records to run `can-i-deploy` on target versions. Add resilience/integration jobs for assurances outside contract scope.

**Limit of Pact Broker:** `can-i-deploy` tells you whether versions have compatible evidence across recorded pacts/verifications. It does not know whether client deadlines are right, retry storms occur, or idempotency stores survive simultaneous requests. Those conclusions depend on appropriate tests and complete deployment tracking.

### Four questions before adding a new test expectation

Before adding an assertion to a contract, ask:

1. **Is there an observable HTTP value?** E.g., status 429, `Retry-After` header, `304` response, `Idempotency-Key` header, or replay response.
2. **Does the consumer depend on that value?** If yes, it is a strong candidate for the contract.
3. **Does it require observing call sequences, clocks, network faults, or database side effects?** If yes, add client/integration/resilience tests to cover it.
4. **Is the result stable and reproducible?** If provider state is unisolated or timing depends on CI load, redesign the test rather than hard-coding brittle expectations.

## 8. Self-Study Scenario

An API `POST /v1/reservations` accepts `Idempotency-Key` and occasionally returns `503` with `Retry-After: 5`. `GET /v1/reservations/{id}` returns `ETag` and supports `If-None-Match`. The consumer has a 3-second timeout and retries at most twice after the initial attempt.

Design questions to answer on your own:

- Which contract protects the POST with its idempotency header and success response structure?
- Which interaction describes `503` with `Retry-After` and the error fields the consumer reads?
- Which interaction describes conditional GET returning `304` when `ETag` remains valid?
- Which test proves the client waits per policy, caps retry attempts, and preserves the key if the first request times out?
- Which test proves two POST requests with the same key create only one reservation, even concurrently?
- Which test proves cached data refreshes after a reservation mutates?

A balanced allocation: **contracts** check agreed interaction headers/statuses/bodies; **consumer resilience tests** check deadlines, retry counts, backoff, and key preservation; **provider integration/concurrency tests** verify idempotency side effects; **cache integration tests** verify freshness, TTLs, and invalidation against real caches.

The core takeaway is that timeouts, retries, caching, and idempotency each span both a **protocol aspect** and a **system behavior aspect**. Pact and Spring Cloud Contract protect the HTTP commitments consumers depend on; Pact Broker tracks version compatibility. Safety under flaky networks, concurrent racing requests, or stale caches is only established through dedicated tests at the right layers.

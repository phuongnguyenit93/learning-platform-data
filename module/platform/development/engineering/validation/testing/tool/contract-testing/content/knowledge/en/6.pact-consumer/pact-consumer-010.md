# Identifying Mismatched Requests and Unexercised Interactions

A consumer contract test can fail even without calling the real provider. This is not necessarily a Pact bug: **the Pact mock server is checking whether the HTTP client actually sends requests matching the expectations the consumer described**. If Order Service calls the wrong path, omits a header, sends a different body, or never calls Inventory Service at all, the test must flag that before the contract goes to the provider.

The two most important failure categories are:

1. **Request mismatch / unexpected request:** the consumer sent an HTTP request to the Pact mock server, but the actual request does not match the expected interaction.
2. **Unexercised / missing interaction:** an interaction was declared to be tested, yet no request satisfied it during the test; the consumer may never have called the endpoint, called the wrong mock server, taken another code branch, or exited early.

Both phenomena can appear **at the same time**. For example, the consumer sends `GET /api/reservations` while Pact expects `POST /api/reservations`: the mock server sees an unexpected request, while the `POST` interaction remains unsatisfied. Diagnosing both sides accurately avoids fixing the wrong place or making matchers overly loose.

This lesson focuses on Pact JVM consumer tests with **JUnit Jupiter**, Java/Spring HTTP clients, methods for reading match results, identifying root causes, and keeping these failures reliable signals in CI/CD. Pact Broker and provider verification are discussed to clearly separate **failures at the consumer mock** from **compatibility failures of the real provider**.

## 1. What Does the Pact Mock Server Match?

An HTTP Pact interaction typically consists of three parts:

- **Description and precondition:** `uponReceiving(...)` names the scenario; `given(...)` describes the provider state used during provider verification.
- **Expected request:** HTTP method, path, query, headers, and body along with matching rules if needed.
- **Mocked response:** HTTP status, headers, and body that the mock server returns for a matching request.

When the consumer sends a request, the mock server looks for an interaction that can match the declared criteria. If found, the mock returns the interaction's response; if not, the mock records an unexpected request or diff against expectations and the test usually fails. How messages are displayed and what HTTP status is returned on mismatch can vary by **Pact JVM version and mock server configuration**, so do not rely on one fixed status code as the sole indicator of an error.

### Four outcome groups to separate

| Situation | Did consumer send a request? | Was expected interaction satisfied? | Where to check first |
|---|---|---|---|
| **Interaction matched** | Yes | Yes | Assertions on how the client handles the response |
| **Request mismatched/unexpected** | Yes, but differs from expectation | No, for that interaction | Diff between actual and expected request |
| **Expected interaction not exercised** | No matching request; possibly none sent | No | Consumer execution path, mock URL, conditional branches |
| **Response handled incorrectly** | Yes, request may have matched | Possibly yes | Jackson/DTO, HTTP error mapper, consumer logic |

Do not equate “the client called the URL” with “the interaction was satisfied”. Sending a request with the wrong path to the mock server does not satisfy the interaction expecting the right path.

## 2. Test Lifecycle in JUnit Jupiter

With the Pact JVM 4.x line, consumer tests typically use `PactConsumerTestExt`:

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(consumer = "OrderService", provider = "InventoryService")
    RequestResponsePact reservation(PactDslWithProvider builder) {
        // Define interaction
        return builder
            .uponReceiving("a reservation request")
            .path("/api/reservations")
            .method("POST")
            .willRespondWith()
            .status(201)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reservation")
    void testReservation(MockServer mockServer) {
        // Call real HTTP adapter at mockServer.getUrl()
    }
}
```

The example above only illustrates wiring annotations, not a complete contract for a reservation API. Key roles:

- `@ExtendWith(PactConsumerTestExt.class)` registers the extension with Jupiter.
- `@Pact` marks the contract-building method and names consumer/provider.
- `@PactTestFor(pactMethod = "...")` selects the right Pact definition used in the test.
- `MockServer` is supplied by Pact so the test gets the listening base URL/port.
- `@Test` from `org.junit.jupiter.api.Test` lets Jupiter discover and execute the test method.

During the consumer test phase, Pact processes requests arriving at the mock server and checks whether expectations were exercised. Returning a response from the mock per the Pact **does not call the real Inventory Service**, does not connect to the provider's database, and does not execute `given(...)` handlers. Provider state is a commitment about how data will be prepared when **provider verification** runs later.

A request can produce a mismatch right when it is sent; checking unexercised interactions typically occurs at the end of the test lifecycle. Therefore, error messages may appear inside the body/exception observed by the client, in Pact logs, or in a failure reported by the Jupiter extension after the test. Read the **entire failure output**, not just the first assertion line.

## 3. Canonical Example: Successful Reservation Interaction

Suppose Order Service is the consumer and Inventory Service is the provider. Agreed contract:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-701-reserve

{"sku":"SKU-701","quantity":2}
```

The provider is expected to return:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-701","status":"RESERVED"}
```

In this test, `sku` and `quantity` are fixed to verify the consumer sends the right product and quantity. `status=RESERVED` carries business meaning and is matched strictly. `reservationId` can vary on the real provider, so only a type/format matcher is needed if the consumer does not depend on an absolute value.

### 3.1. Consumer's real HTTP adapter

Uses Spring `RestClient` (Spring Framework 6.1+) for illustration. Constructor takes a base URL so tests switch to the Pact mock server without changing HTTP logic:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record ReserveRequest(String sku, int quantity) {}
record ReservationResponse(String reservationId, String status) {}

final class InventoryClient {

    private final RestClient http;

    InventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    ReservationResponse reserve(
            String sku, int quantity, String idempotencyKey) {

        return http.post()
            .uri("/api/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", idempotencyKey)
            .body(new ReserveRequest(sku, quantity))
            .retrieve()
            .body(ReservationResponse.class);
    }
}
```

The illustrative snippet executes the same serialization, header, and response mapping path in both tests and production. In a real system, the client may have `RestClient.Builder`, authentication, timeouts, and interceptors injected; ensure tests use the **real adapter code** rather than writing a different request just to match Pact.

### 3.2. Pact definition and JUnit Jupiter test

Example with Pact JVM/JUnit 5; imports are shown to clarify required components:

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(consumer = "OrderService", provider = "InventoryService")
    RequestResponsePact reserveTwoUnits(PactDslWithProvider builder) {
        return builder
            .given("SKU-701 has at least two units available")
            .uponReceiving("a valid reservation request")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json",
                "Idempotency-Key", "order-701-reserve"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-701")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-701")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveTwoUnits")
    void clientSendsExpectedRequest(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        ReservationResponse actual =
            client.reserve("SKU-701", 2, "order-701-reserve");

        assertNotNull(actual);
        assertEquals("RESERVED", actual.status());
        assertFalse(actual.reservationId().isBlank());
    }
}
```

The test has two layers of verification: **Pact** compares the request against the interaction and returns the contracted response; **JUnit assertions** check that the consumer adapter reads and uses the data properly. A test that merely calls the mock server and ignores the result can miss response-to-DTO mapping bugs.

If the test runs and the request matches, Pact creates a JSON artifact in the project's configured directory (e.g., `build/pacts` or `target/pacts`). That artifact is used in the provider verification step; do not interpret it as proof the provider is already compatible when only consumer mock tests have run.

## 4. What Is a Request Mismatch? Reading “Expected” and “Actual”

Intentionally modify the adapter to call the wrong path:

```java
// Bug: missing trailing "s" on "reservations"
return http.post()
    .uri("/api/reservation")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", idempotencyKey)
    .body(new ReserveRequest(sku, quantity))
    .retrieve()
    .body(ReservationResponse.class);
```

While Pact still expects:

```text
Expected:
  method = POST
  path   = /api/reservations

Actual:
  method = POST
  path   = /api/reservation
```

This **illustrates the diff section to look for**, not a verbatim copy of logs printed by a specific Pact version. The mock may report no matching interaction found, list unrecognized requests, or itemize differences by criterion. The client may also throw an exception because the mock returns an error response on mismatch.

The cause lies in the **actual consumer request**, not in the response the consumer wants to receive. Fix the path in the adapter if the contract matches the agreed API. If the provider officially uses `/api/reservation`, then the contract is what is wrong: the team must verify the API docs and adjust the Pact intentionally.

### 4.1. Criteria that can cause mismatches

| Criterion | Pact expects | Consumer actually sends | Where to investigate |
|---|---|---|---|
| HTTP method | `POST` | `GET` | Wrong operation or HTTP client method |
| Path | `/api/reservations` | `/api/reservation` | Wrong route, prefix, slash, proxy path |
| Query | `?includeDetails=true` | `?includeDetails=false` | Wrong parameter/value or encoding |
| Required header | `Content-Type: application/json` | `text/plain` | Serializer or header configuration |
| Business header | `Idempotency-Key: order-701-reserve` | Missing header | Client forgot key / interceptor changed |
| Body field | `sku=SKU-701` | `sku=SKU-702` | Wrong request DTO mapping |
| Body type | `quantity=2` (number) | `quantity="2"` (string) | Serializer emitting wrong type |
| Body structure | `{"sku": "...", "quantity": 2}` | Field renamed to `amount` | Contract or DTO drifted |
| Body null/absent | `sku` present | `sku` omitted | Null/serialization rules and input mapping |
| Media type & body | JSON object | Form URL encoded | Unexpected message converter |

**Path, query, headers, and body are not one monolithic string that must match byte-for-byte.** Pact applies per-part matching rules. For instance, JSON objects do not need identical field ordering or whitespace. Yet a renamed field or wrong data type remains a potentially breaking change for consumer/provider.

## 5. Distinguishing Mismatch, Unexpected Request, and Missing Interaction

Three labels often appear together in logs or reports, yet describe different facets:

- **Mismatch:** a difference between an observed request and a closest or comparable expected interaction.
- **Unexpected request:** the mock received a request not permitted by the active contract or impossible to assign to an appropriate interaction.
- **Missing/unused interaction:** an interaction was defined, yet no matching request arrived before the test ended.

With one wrong-path request, the mock may record an unexpected request **and** report the expected interaction was unfulfilled. Those are not two independent bugs needing two separate fixes: fixing the route resolves both.

### 5.1. Diagnostic matrix by symptom

| Observation in test report | Primary interpretation | Next step |
|---|---|---|
| HTTP request reached mock with wrong method/path | Request mismatch | Compare contract method/path against adapter |
| Mock saw request with different body | Request mismatch | Compare request DTO, serialization, and matchers |
| Mock saw extra call after interaction already matched | Unexpected extra request | Check retries, interceptors, or duplicate calls |
| No request reached mock | Unexercised interaction | Check base URL, code branches, caches, early exceptions |
| Wrong-path request and expected interaction unused | Mismatch + missing | Fix the wrong request; do not add an extra interaction to “catch” the buggy request |
| Pact matched cleanly, DTO assertions fail | Consumer response-handling bug | Check deserialization, mapping, and assertions |
| Consumer Pact test green, provider verification red | Provider doesn't satisfy Pact or state/test setup is wrong | Investigate provider verification, do not arbitrarily alter consumer test |

Specific messages vary by mock server version, transport, and how the IDE renders exceptions. Diagnose from **evidence of sent requests and unsatisfied interactions** rather than memorizing exception class names alone.

## 6. An Unexercised Interaction: No Matching Request Arrives

Suppose the contract states Order Service must call Inventory Service to reserve stock. However, due to a coding bug, the consumer exits early:

```java
ReservationResponse reserveForOrder(
        String sku, int quantity, String key) {

    // Illustrative bug: returns fake result without calling InventoryClient.
    return new ReservationResponse("local-placeholder", "RESERVED");
}
```

If the Pact test calls only this method without hitting the mock over HTTP, asserting `status=RESERVED` can pass. Yet the `reserveTwoUnits` interaction remains **unexercised**. A proper consumer contract test must flag that the expected contract was never used.

Intentionally flawed test showing the risk:

```java
@Test
@PactTestFor(pactMethod = "reserveTwoUnits")
void problematicTest(MockServer mockServer) {
    // Has Pact mock server, but never uses its URL.
    ReservationResponse result =
        new ReservationResponse("local-placeholder", "RESERVED");

    assertEquals("RESERVED", result.status());
    // Assertions pass, yet expected interaction was never called.
}
```

When the test lifecycle is fully verified by the extension, an unused interaction should be reported as an error. Do not treat “assertions ran” as the sole success criterion; inspect both Jupiter results and Pact's verification checks.

### 6.1. Common root causes

1. **Early return:** validation on the consumer returns before calling the remote API.
2. **Branch skipping the provider:** feature flag, cache hit branch, open circuit breaker, or other business condition.
3. **Failure before sending HTTP:** serializer, input validation, or authentication configuration throws an exception immediately.
4. **Wrong base URL:** adapter calls the real service or another stub instead of `mockServer.getUrl()`.
5. **Mocked the wrong class:** unit-test style mocking of `InventoryClient`, preventing any real HTTP request from running.
6. **Test did not await async work:** test method exits while a reactive stream, future, or callback has not yet emitted the request.
7. **Broken test wiring:** Spring bean still holds an old base URL, or `@PactTestFor` points to the wrong definition.
8. **Request sent but did not match:** requests arrived at the mock yet satisfied no interaction; usually accompanied by an unexpected/mismatch report.

Distinguish cause #8 from “nothing sent at all”. In cause #8, there is an actual request to diff against. In cases 1–7, the priority is proving **why the HTTP-sending code path never ran**.

## 7. Do Not Confuse with Tests Never Executed by JUnit

An unexercised interaction **within an executed test** differs from a **test method never discovered by Jupiter**.

Common pitfall:

```java
// Wrong in a Jupiter test class if JUnit 4 is accidentally imported:
import org.junit.Test;
```

While the test class declares `@ExtendWith(PactConsumerTestExt.class)` for Jupiter, accidentally importing `org.junit.Test` may cause another engine to run it or fail to trigger the Jupiter extension as expected. If the build reports zero tests run, do not conclude “the Pact mock verified everything and saw no requests”. In that case there is **no evidence** the contract test ran at all.

Pre-diagnostic checklist before reading mismatches:

- Does the report confirm Jupiter ran the target test class and test method?
- Is the import `org.junit.jupiter.api.Test`?
- Does Gradle have `useJUnitPlatform()`, or Maven Surefire an appropriate config/version?
- Is `PactConsumerTestExt` registered?
- Does `@PactTestFor(pactMethod = "...")` match the corresponding `@Pact` method name?
- Is `MockServer` actually injected and its URL used inside the adapter?
- Are there “tests run = 0” or “test skipped” notices?

A passing pipeline that failed to discover tests creates worse **false confidence** than a clear mismatch.

## 8. Query, URL Encoding, and Base URL Bugs

### 8.1. Confusing path with query

Pact distinguishes path from query parameters. For the API:

```http
GET /api/products/SKU-701?warehouse=HCM&includeStock=true
Accept: application/json
```

If the contract describes `path("/api/products/SKU-701")` with the expected query, the client sending `includeStock=false` can cause a mismatch even if the response JSON looks similar.

When debugging:

- Compare the full request URL from the HTTP client against method/path/query in the interaction.
- Check for missing, extra, or altered parameter values.
- Check URI encoding: spaces, plus signs, percent signs, and Unicode characters may be encoded by the client.
- Do not assume query strings must match character-for-character in order; rely on Pact matching rules and parameter semantics.
- Do not turn every query matcher into a wildcard just to pass the test if the consumer needs a specific value.

A right path with the wrong base URL (e.g., `http://localhost:8080` instead of the dynamic mock port) is a **test routing error**: no request reaches the Pact mock. That usually produces “expected interaction not exercised”, rather than a Pact-observed mismatch.

### 8.2. Context path and reverse proxies

The real application might be deployed under `/inventory` behind an API gateway while the controller listens at `/api/reservations`. When testing the client directly against the Pact mock, agree on **which boundary the contract represents**:

- If the real consumer calls the gateway with the `/inventory` prefix, tests may need to include the prefix.
- If the real consumer calls the service directly at `/api/reservations`, the contract should reflect that boundary.
- Do not strip prefixes in Pact for “convenience” if the production client actually sends them.
- If the gateway rewrites paths, test gateway routing at its own layer; Pact consumer tests prove requests only at the boundary they simulate.

## 9. Header Mismatches: Required, Dynamic, and Secret Headers

A request can have the right method/path/body yet fail on headers:

```text
Expected:
  Content-Type: application/json
  Accept: application/json
  Idempotency-Key: order-701-reserve

Actual:
  Content-Type: text/plain
  Accept: application/json
  Idempotency-Key: (missing)
```

Therefore, inspect HTTP client configuration, message converters, interceptors, authentication, and dynamically generated values.

**Inspection guidelines:**

- HTTP header names are case-insensitive.
- Header values have their own syntax; not all headers are interchangeable arbitrary strings.
- `Content-Type: application/json` differs semantically from `text/plain`, whereas media type parameters may require compatible matching rules.
- `Idempotency-Key` may be generated dynamically per order in production; tests should use deterministic values or matchers suited to the committed format.
- Never place real bearer tokens, session cookies, API keys, or personal data in Pact artifacts or CI logs.

If the Pact demands the exact token from an earlier run, the contract is **overly strict** on dynamic values. Conversely, dropping auth/idempotency header checks entirely when the consumer depends on them makes the contract **overly loose**. Matcher choices must reflect real commitments, not a desire to make tests pass.

## 10. Body Mismatches: Data Types, Fields, and Matching Rules

In JSON, the following request is **not equivalent** to the expected request when the contract requires `quantity` as an integer:

```json
{
  "sku": "SKU-701",
  "quantity": "2"
}
```

`quantity` became a string. A mismatch may highlight the difference between `expected: 2` and `actual: "2"`. Inspect the record/DTO, Jackson annotations, custom serializers, or input data.

Another change:

```json
{
  "productId": "SKU-701",
  "quantity": 2
}
```

If the contract requires `sku`, sending `productId` is a noteworthy mapping bug. Do not fix it with matchers allowing every field to be absent.

### 10.1. Exact values and matchers

In the Pact JVM DSL, for example:

```java
new PactDslJsonBody()
    .stringValue("sku", "SKU-701")
    .integerValue("quantity", 2)
```

`stringValue` and `integerValue` express concrete sample values used as expectations. For dynamic responses, you can use:

```java
new PactDslJsonBody()
    .stringType("reservationId", "res-701")
    .stringValue("status", "RESERVED")
```

Here the ID can vary since only the type must match, while the status must equal the committed value. Exact matcher syntax depends on the Pact DSL and version in use; distinguish helpers creating **type matchers** from helpers requiring **specific values** when reading diffs.

Do not interpret this as “every field in the response must match byte-for-byte”. For JSON objects, property ordering and whitespace normally carry no meaning; structural matchers avoid unnecessary failures. On the other hand, changing `code=INSUFFICIENT_STOCK` to `code=INVALID_QUANTITY` is a genuine breaking change if the client branches on that code.

### 10.2. Absence, null, and default values

These three bodies can behave differently:

```json
{}
```

```json
{"quantity": null}
```

```json
{"quantity": 0}
```

If client serialization omits fields when null while the contract requires the field to be present, the test must catch it. Conversely, for APIs allowing an optional field to be omitted, do not require it by default just because a sample JSON contains it. These conventions must be agreed upon between consumer and provider, never guessed solely from Java primitive vs. wrapper types.

## 11. Extra Requests: Retries, Interceptors, or Double Calls

A subtle case: the consumer sends the right request the first time, the mock returns the Pact response, and then the client sends the **same request a second time**. When the contract only describes one interaction, the second call may be recorded as an unexpected request, or cause a mismatch depending on how the mock server tracks used interactions.

Causes may include:

- A retry interceptor automatically retrying on a status or timeout.
- Consumer calling both inside a service and again inside a listener.
- A callback registered twice.
- An HTTP client following a redirect and firing another request automatically.
- The test calling the adapter twice while only describing one interaction.
- A circuit breaker/fallback calling another service or the same service via an alternate path.

**Adding an identical duplicate interaction just to pass the test is not always right.** Determine whether the contract genuinely expects **one or multiple calls**. If the request has side effects like reserving stock, an extra call can create duplicate reservations. When retries are permitted, idempotency policies and stateful provider tests are needed to ensure safety.

Do not assume every Pact consumer test can act as a multi-step state machine scenario. The primary goal is verifying interactions at the API boundary; side-effect relationships, write counts, and concurrency need supplementary integration/scenario tests. If multiple interactions are needed within one test, design their descriptions, matching, and ordering explicitly per your Pact version's capabilities.

## 12. Do Not Confuse Response Mapping Failures with Request Mismatches

Suppose the request matched the Pact and the mock returned:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-701","status":"RESERVED"}
```

Yet the client deserializes JSON into the wrong record:

```java
// Wrong relative to response: DTO field is named "id"
record ReservationResponse(String id, String status) {}
```

If Jackson is configured to ignore unknown fields and allow missing data, `id` can become null; if strict, the client can throw an exception. In either case, **the request already matched successfully**. The bug lies in how the consumer processes the response, not in the request method/path/headers.

Therefore, tests should also assert the result read by the consumer:

```java
ReservationResponse result =
    client.reserve("SKU-701", 2, "order-701-reserve");

assertNotNull(result);
assertEquals("RESERVED", result.status());
assertNotNull(result.reservationId());
```

If a test only confirms that the HTTP call occurred, it can miss response-to-DTO mapping errors or business logic reading the wrong field.

### Distinguishing symptoms

| Symptom | Did request likely match? | Where to look for the bug |
|---|---|---|
| Pact reports method/path/body mismatch | No | Actual HTTP request |
| Mock reports expected interaction unused | No matching request arrived | Routing, consumer branches, or wrong request |
| Pact reports no request mismatch, Jackson throws deserialize exception | Yes | DTO, mapper, `Content-Type`, response body |
| Assertions on domain result fail | Yes | Mapping and response handling logic |
| Provider verification fails after consumer test passed | Consumer mock matched | Provider response/state or Pact compatibility |

An exception from Spring `RestClient` alone is insufficient to conclude a mismatch: it could be 4xx/5xx status handling, response parsing, or connection failure. Cross-check Pact logs and HTTP requests first.

## 13. Reading Mismatch Reports in an Ordered Process

When a test turns red, diagnose using the steps below rather than blindly changing the Pact or adapter.

### Step 1 — Confirm the test actually ran

Check the test count, test method, and engine. If `tests run = 0` or tests were skipped, fix JUnit/Gradle/Maven first.

### Step 2 — Confirm the consumer called the right mock server

Check whether the base URL in the test client comes from `mockServer.getUrl()`. If the client is wired via a Spring context, verify the URL is injected into the right bean at the right time, not cached from an older context.

### Step 3 — Read the expected interaction

Identify `consumer`, `provider`, `uponReceiving(...)`, and `given(...)`, then inspect:

- Method and path.
- Query, required headers.
- Request body and matching rules.
- Mocked response the client will receive when the request matches.

When running an error branch, ensure the test binds `@PactTestFor` to the right Pact method. Do not read the happy-path interaction while the test emits an out-of-stock request.

### Step 4 — Extract the actual request and diff in order

Compare method/path first, then query, headers, and body. An obvious discrepancy like `POST` vs. `GET` usually explains the entire failure; do not investigate Jackson response parsing before the request matches.

Example diagnostic note table:

| Attribute | Expected | Actual | Assessment |
|---|---|---|---|
| Method | `POST` | `POST` | Matches |
| Path | `/api/reservations` | `/api/reservations` | Matches |
| Header `Idempotency-Key` | `order-701-reserve` | Missing | Mismatch with specific cause |
| Body `quantity` | 2 (integer) | 2 (integer) | Matches |
| Body `sku` | `SKU-701` | `SKU-701` | Matches |

No need to touch the body when the root cause is a missing header. This keeps contracts high-signal for diagnostics.

### Step 5 — Classify which side owns the root cause

- **Consumer bug:** the adapter does not fulfill the agreed API. Fix the adapter/serialization.
- **Pact bug:** contract is outdated because the test misstated the API. Fix only after cross-checking commitments with real provider and consumer.
- **Matcher too strict:** expectation locks a runtime value outside the contract. Use a more semantic matcher without dropping checks altogether.
- **Test setup bug:** base URL, JUnit extension, feature flag, consumer-side seed data, or test not awaiting async execution. Fix test setup.
- **Cannot tell:** save the diff and verify the interface with the provider team instead of arbitrarily altering the contract to match desired responses.

### Step 6 — Rerun the right test layer and continue to provider verification

After resolving consumer mismatches/unexercised interactions, rerun consumer tests and inspect the corresponding Pact artifact. Once the Pact is published, provider verification checks whether the real provider satisfies expectations. A green consumer Pact test does **not** yet prove the provider is compatible.

## 14. Negative Experiments to Understand the Mechanism

Use a copy of the practice repo or an experimental branch to inject simple bugs one by one. Do not keep these bugs in production code.

| Intentional experiment | Expected observation | Lesson learned |
|---|---|---|
| Change client method from `POST` to `GET` | Unexpected/mismatched request, expected `POST` unsatisfied | Request matching checks HTTP method |
| Change path to `/api/reservation` | Path diff, old interaction unused | Endpoint path is a critical part of the contract |
| Change `quantity` to string `"2"` | Body type mismatch when Pact requires integer | Cannot rely solely on visual JSON appearance |
| Drop `Idempotency-Key` | Header mismatch | Business headers are part of the interaction |
| Skip calling `client.reserve(...)` | Expected interaction unexercised | Jupiter assertions do not replace Pact verification |
| Send request to real provider URL | Mock server receives no request; external connection attempted | Base URL must be injected from Pact mock |
| Call client twice instead of once | Extra request or mismatch depending on mock | Retries/call counts must be designed intentionally |
| Rename response DTO field | Request may match, yet assert/deserialize fails | Consumer response handling is a separate verification layer |
| Edit response in Pact without editing provider | Consumer test may stay green against new mock | Provider verification is mandatory to know real compatibility |

For each experiment, note the **expected request, actual request, failure kind, root cause, and proper fix**. Reading test output accurately matters more than memorizing exact exception names, which can change across library versions.

## 15. Avoiding “Fixes” That Destroy Contract Value

**Dropping the requirement that an interaction be used just to pass.** If a Pact definition is no longer needed, delete or migrate it intentionally alongside consumer logic. Never keep a “contract” test that never hits the HTTP boundary and treat it as compatibility proof.

**Widening all matchers to “anything”.** Type matchers like `stringType` are only appropriate when the consumer depends on type but not specific values. For statuses or error codes, overly loose matchers let breaking changes slip through.

**Automatically editing the Pact to match a wrong request.** If the client omits a required header, editing the Pact to drop the header hides the bug. Confirm the official interface and what the consumer depends on first.

**Mocking the HTTP adapter itself under test.** `when(inventoryClient.reserve(...)).thenReturn(...)` is useful for unit-testing business services, not for consumer contract testing at the HTTP boundary. No request passes through the Pact mock.

**Ignoring extra requests from retries.** On APIs with side effects, extra calls can create duplicate transactions. Investigate retries and idempotency instead of adding unlimited stub responses.

**Byte-for-byte comparison of meaningless values.** Runtime headers, timestamps, UUIDs, JSON field ordering, and whitespace can vary validly. Pact matchers must describe **actual commitments**, not pin incidental values.

**Equating passing consumer tests with system compatibility.** The provider must verify the Pact; Pact Broker needs results tagged with exact consumer/provider versions to support `can-i-deploy`. If provider verification has not run or lacks states, compatibility is unproven.

## 16. Relationship with Provider Verification and Pact Broker

After consumer tests match all required interactions, a Pact artifact is created for the provider to verify. An illustrative lifecycle:

```mermaid
flowchart TD
    A[Consumer JUnit Jupiter test] --> B{Request matches Pact mock?}
    B -->|No| C[Diagnose actual vs expected request]
    B -->|Yes| D{All required interactions used?}
    D -->|No| E[Check skipped branches, URL, async, and extra calls]
    D -->|Yes| F[Assert consumer response handling]
    F --> G[Publish Pact with consumer version]
    G --> H[Provider verification with provider states]
    H --> I{Real provider satisfies Pact?}
    I -->|No| J[Investigate provider/state/response]
    I -->|Yes| K[Publish verification result]
    K --> L[Evaluate can-i-deploy before deployment]
```

**Consumer mismatch** means the client has not sent a request matching expectations described on the mock. **Provider verification mismatch** means the real provider did not return the expected response when the verifier executed the interaction with corresponding state data. Both failure types should be reported separately to identify the responsible team accurately.

Pact Broker can store Pacts and verification results by version/branch and evaluate deployability of version combinations. The Broker **does not** fix mismatches and **does not** infer compatibility for undescribed interactions or unverified providers.

With Spring Cloud Contract, the goals of checking requests/responses and stubs are similar, yet contract declaration, test generation, and interaction control mechanisms differ from Pact. Do not apply mismatch messages or annotations from one framework to the other.

## 17. Actionable CI Logging and Reporting

In CI, a single line “contract test failed” is insufficient for developers to know what to do. A useful report should contain:

- Test class/method, consumer/provider names, and `uponReceiving(...)` description.
- Pact JVM/JUnit Jupiter version and running commit/build.
- List of expected interactions left unsatisfied, if any.
- Actual HTTP method/path/query and critical header/body differences.
- Failure category: request mismatch, unexpected request, missing interaction, or client assertion/deserialization.
- Pact artifact name, consumer version, and separate publish/verification statuses.
- Instructions to reproduce with the specific test without needing to boot the real provider.

**Log security:** strip `Authorization`, session cookies, API keys, personal info, and customer data. Do not automatically dump every request body into CI logs if bodies may contain sensitive info. Detailed redacted logs can be stored in test artifacts with restricted access and appropriate retention.

For stable tests:

1. Use dynamic mock server ports and `mockServer.getUrl()`.
2. Isolate configuration, feature flags, and cache branches that could suppress HTTP calls.
3. Do not depend on Jupiter test method execution order.
4. For async clients, await results properly with bounded timeouts so tests do not finish before requests are sent.
5. Pin Pact/JUnit versions consistently with the build, avoiding silent upgrades.
6. Never publish an old Pact or an artifact produced by a build that did not properly run consumer tests.
7. Let the provider run verification independently and publish results under its exact version.

A CI build should only pass the consumer contract gate when tests **actually ran**, interactions were verified successfully, and assertions on client response handling met expectations.

## 18. Quick Diagnostic Checklist

- [ ] JUnit Jupiter discovered and executed the corresponding test method.
- [ ] `PactConsumerTestExt` is registered; `@PactTestFor` selects the right `@Pact` definition.
- [ ] Client calls the mock server via `mockServer.getUrl()`, not the real provider.
- [ ] Test traverses the consumer's production HTTP adapter, without mocking that adapter itself.
- [ ] Compared actual vs. expected method/path, then query/headers/body.
- [ ] Distinguished mismatched requests from interactions receiving no requests at all.
- [ ] If unexpected requests occurred, checked extra calls, retries, redirects, and interceptors.
- [ ] If an interaction went unused, checked early returns, caches, feature flags, pre-HTTP exceptions, and async execution.
- [ ] Distinguished request mismatches from response deserialization/logic bugs.
- [ ] Matchers relax only valid dynamic parts; critical error codes/statuses remain strict enough.
- [ ] No real tokens, credentials, or sensitive data in contracts/logs.
- [ ] Pact artifacts are handled only upon valid test results and tagged with the corresponding consumer version.
- [ ] After consumer tests, provider verification runs against the real provider application with isolated states.
- [ ] CI does not equate “tests run = 0”, “consumer mock test pass”, and “provider compatible”.

**Conclusion:** a request mismatch answers **“what did the consumer send that differs from the contract?”**; an unexercised interaction answers **“why did no request satisfy this expectation?”**. Separating these two questions, comparing actual against expected, and tracing HTTP client code paths and the JUnit Jupiter lifecycle ensures the right root cause is fixed. Pact delivers the highest value when tests force the consumer **to genuinely cross the HTTP boundary**, keep matchers aligned with commitments, and carry locally verified contracts onward to provider verification and CI/CD compatibility gates.
# Contracts for Responses Without a Body

In HTTP contract testing, not every response returns JSON or text. Many APIs signal operation completion through **status codes and headers** without sending a response body. Familiar examples are `DELETE /orders/{id}` returning `204 No Content`, or `HEAD` requests returning resource metadata without transmitting content. Declaring this case incorrectly can make consumer tests expect nonexistent JSON, while provider tests may overlook important protocol differences.

This lesson belongs to the **HTTP Contracts** section in practicing Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract. We will define precisely what "no body" means, declare interactions, write consumer and provider tests, set up isolated data, and tie results into CI/CD to catch integration-breaking changes.

## 1. How Does "No Body" Differ from Empty JSON?

The body is the HTTP message content section following headers. A response **without a body** means zero response content is sent. This differs from a response carrying valid content whose value happens to be empty or minimal.

| Response | Content after headers | Has data body? | What the consumer observes |
|---|---|---|---|
| `204 No Content` | None | No | Success; no body decoding needed |
| `200 OK` with `{}` | Two characters `{}` | Yes | An empty JSON object |
| `200 OK` with `[]` | Two characters `[]` | Yes | An empty JSON array |
| `200 OK` with `null` | Four characters `null` | Yes | JSON `null` value |
| `200 OK` with `""` | Two double quotes | Yes | Empty JSON string |
| `200 OK` with zero-length content | Zero content bytes | Zero body bytes | Still status `200`, with semantics distinct from `204` |

**Status codes are part of the contract.** `200` with zero-length content and `204` might both cause an HTTP client's body-reading method to return `null`, yet that does not make them equivalent. The consumer may check `204` to mark deletion successful, or check `200` to take a different branch.

Avoid vague phrasing like "returns empty JSON" when you genuinely mean "sends no body." An exact contract specifies the status, required headers, and whether the consumer expects content.

## 2. HTTP Cases That Normally Send No Response Body

| Case | Semantics | Key point when designing contracts |
|---|---|---|
| `204 No Content` | Server processed successfully, no content to send | Assert exact `204`; never declare a JSON response |
| `205 Reset Content` | Server asks user agent to reset input UI to initial state | Send no content; consumer must understand `205` semantics |
| `304 Not Modified` | Cache condition indicates cached copy can be reused | Send no body; cache-related headers can be critical |
| `HEAD` with `200 OK` | Same metadata as `GET` without transferring content | No response body even when corresponding `GET` has a body |
| `202 Accepted` | Request accepted for processing, not necessarily finished | Body may or may not exist per API contract |
| Successful `DELETE` | Commonly uses `204`; may use another code per API | HTTP method alone does not dictate status or body |

`204`, `205`, `304`, and responses to `HEAD` have specific protocol rules forbidding content. By contrast, `202` is an **API design choice**: it may return a progress body or no body. Never infer "no body" solely from method names `DELETE`, `PUT`, or `POST`.

### Example `204 No Content`

Consumer calls:

```http
DELETE /orders/O-700 HTTP/1.1
Host: order-service.example
```

Provider responds:

```http
HTTP/1.1 204 No Content
ETag: "order-v7"

```

The response ends immediately after the headers. `ETag` here is just example metadata, not mandatory for every delete API. With `204`, do not attach JSON `{}`, literal `null`, or text `deleted` to the response. Under HTTP semantics, servers **must not send `Content-Length` in a `204` response**, not even `Content-Length: 0`; therefore, do not put that header into contract expectations. If the API needs no `ETag`, it can return only the status.

### Examples for `HEAD` and `304`

```http
HEAD /reports/annual HTTP/1.1
Host: report-service.example

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 18432
ETag: "report-v3"

```

`HEAD` has no response body. However, the `Content-Length` header **may reflect the body size of the corresponding `GET`**, not the byte count transferred in the `HEAD` response. Do not force it to 0 simply because `HEAD` carries no content.

```http
GET /reports/annual HTTP/1.1
Host: report-service.example
If-None-Match: "report-v3"

HTTP/1.1 304 Not Modified
ETag: "report-v3"
Cache-Control: private, max-age=60

```

In this caching scenario, `304` returns no body; the consumer may reuse its previously cached copy. Do not confuse `304` with an error response or try to decode JSON from the `304` response itself. Headers like `ETag` and `Cache-Control` can be a vital part of the contract if the consumer relies on them. Unlike `204`, HTTP rules allow certain `304` responses to carry a `Content-Length` indicating the length of the corresponding `200` content, so do not force it to 0 either.

## 3. Designing an Independently Verifiable Bodyless Scenario

Consider an illustrative `order-service` API:

```text
DELETE /orders/{orderId}

If order exists and can be deleted:
  204 No Content, no response body

If order does not exist:
  404 Not Found
  {"code":"ORDER_NOT_FOUND"}
```

This is this example's convention; another project might decide to return `204` even when the resource is already gone. What needs testing is the **specific commitment agreed with the consumer**.

Split into two interactions:

1. **Delete existing order:** provider state `order O-700 exists and can be deleted`; send `DELETE /orders/O-700`; expect `204`, no body required.
2. **Delete nonexistent order:** provider state `order O-404 does not exist`; send `DELETE /orders/O-404`; expect `404` with the `ORDER_NOT_FOUND` error code the consumer handles.

These two scenarios are independent. Verifying the second interaction must not depend on running the first interaction to delete the order beforehand. Required data and state must be prepared separately for each provider verification run.

## 4. Declaring Bodyless `204` in Pact JVM

In consumer-driven contract testing, the consumer defines the request it actually sends and the response it needs. In Pact JVM, an HTTP `204` interaction can be described as:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact deleteExistingOrder(PactDslWithProvider pact) {
    return pact
        .given("order O-700 exists and can be deleted")
        .uponReceiving("delete an existing order")
            .method("DELETE")
            .path("/orders/O-700")
        .willRespondWith()
            .status(204)
        .toPact();
}
```

Here, the response declares only `.status(204)`; **do not call `.body(...)`**. If the consumer relies on no response headers, omit header declarations as well. The `DELETE` request here carries no body either, so there is no `.body(...)` on the request.

The snippet above is the interaction definition. To build a real consumer contract test, use the Pact mock server and **invoke the consumer's HTTP client code**. Example with JUnit 5 and Spring `RestClient`:

```java
@Test
@PactTestFor(pactMethod = "deleteExistingOrder")
void deletesOrderWithoutReadingResponseBody(MockServer mockServer) {
    RestClient client = RestClient.builder()
        .baseUrl(mockServer.getUrl())
        .build();

    ResponseEntity<Void> response = client
        .delete()
        .uri("/orders/O-700")
        .retrieve()
        .toBodilessEntity();

    assertEquals(HttpStatus.NO_CONTENT, response.getStatusCode());
    assertNull(response.getBody());
}
```

This compact test illustrates Pact JVM and Spring `RestClient` APIs; real test classes need the Pact JUnit 5 extension, imports, dependencies, and proper configuration. In production apps, invoke a **real consumer adapter or client** instead of constructing a throwaway `RestClient`, so the test protects the exact code path consumer code uses. `toBodilessEntity()` lets the consumer process bodyless responses without attempting DTO conversion.

The two assertions serve distinct purposes: status confirms the `204` branch, while `null` body shows the client expects no response object. `assertNull(response.getBody())` **does not prove by itself** that the real provider sends zero content bytes; `toBodilessEntity()` is designed to ignore body content when converting responses. Pact consumer tests also run only against declared mock responses, so provider verification is mandatory.

### Do not use dummy bodies to "satisfy a schema"

These declarations are not equivalent to omitting a body:

```java
// Wrong semantics for 204: forces the provider to return a JSON object.
.willRespondWith()
    .status(204)
    .body("{}")

// Wrong semantics: JSON literal null is not the absence of a body.
.willRespondWith()
    .status(204)
    .body("null")
```

Setting body `""`, `null`, or omitting body can be handled differently across libraries, Pact specification versions, and verifiers. When designing a **bodyless** scenario, the clearest way is defining no response body and using status/headers to convey API semantics. Never guess that a JSON body containing `null` will be treated as an absent body.

**Limitation to remember:** depending on library version and interaction representation, omitting the body field from Pact may mean "place no body expectation" rather than a strict check that the wire response has literally zero bytes. For `204`, HTTP itself forbids content; if the goal is catching a non-compliant provider sending stray bytes, add an actual HTTP-level check on the provider. Do not claim a single `.status(204)` line proves every detail on the wire.

## 5. Verifying a Spring Provider with Isolated Data

When provider verification runs, Pact sends requests to the real Spring app and compares received responses against interactions. Provider state prepares `O-700` as existing and deletable:

```java
@Provider("order-service")
@PactBroker
class OrderProviderPactTest {

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("order O-700 exists and can be deleted")
    void orderExists() {
        fixture.resetOrders();
        fixture.insertDeletableOrder("O-700");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an illustrative skeleton: `fixture` is a project-defined helper, not a Pact API; real tests need imports, app configuration, Pact Broker connection, and appropriate authentication. For a `404` interaction, add a separate `@State` ensuring `O-404` **does not exist**. Never rely on deletion from the `204` interaction to prepare data for the `404` interaction.

To isolate data across runs, initialize data in a dedicated test database, reset state before each interaction, or use separate containers/schemas for parallel execution. With Spring Boot running a live server, the test method's transaction is not necessarily the same transaction handling HTTP requests, so relying solely on test transaction rollback may fail to clean up properly.

### Directly checking that the response contains zero content bytes

Beyond Pact provider verification, add a specific HTTP/controller check when strictly enforcing zero body bytes. Example with Spring MockMvc:

```java
mockMvc.perform(delete("/orders/O-700"))
    .andExpect(status().isNoContent())
    .andExpect(content().bytes(new byte[0]));
```

This test requires a fixture ensuring `O-700` is deletable, and `MockMvc` must be configured for the real controller. Checking `content().bytes(new byte[0])` confirms the payload captured by MockMvc is an empty byte array. This helps verify application-layer behavior; to confirm full HTTP behavior outside the container or through proxies, check over a real HTTP endpoint inspecting status, headers, and content. Never turn that separate test into an order-dependent prerequisite for Pact interactions.

If a `204` response carries an `ETag` that the consumer actually reads, add that header to the contract with an appropriate matcher or value; if `ETag` is metadata unused by the consumer, do not force every provider version to emit one hard-coded value.

## 6. Declaring Bodyless Responses in Spring Cloud Contract

Spring Cloud Contract lets you describe interactions in a DSL and generate provider tests plus stubs for independent consumer testing. For a `DELETE` returning `204`, a simple Groovy DSL definition looks like:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Delete an existing order without response body'

    request {
        method 'DELETE'
        url '/orders/O-700'
    }

    response {
        status 204
        // Intentionally omit body.
    }
}
```

In a Spring Cloud Contract build:

1. The provider stores contract definitions in the contract directory configured by the build plugin.
2. The plugin generates provider tests checking that the endpoint satisfies the described request and response.
3. The plugin can generate and publish stubs from contracts so consumers test clients without running the provider.
4. The pipeline tags tests and stubs with the corresponding provider version to avoid grabbing stubs from a different release.

The DSL does not automatically seed `O-700` in the database. Configure a base test, fixtures, or another setup mechanism for generated provider tests so data always starts in the expected initial state. When consumer tests run against the `204` stub, the consumer should likewise avoid running a JSON parser on the success response.

| Aspect | Pact | Spring Cloud Contract |
|---|---|---|
| Declaring response | `.willRespondWith().status(204)`, omit `.body(...)` | `response { status 204 }`, omit `body(...)` |
| Consumer testing | HTTP client interacts with Pact mock server | HTTP client interacts with generated stub |
| Provider verification | Provider verification against published Pact | Generated provider tests from contract definition |
| Preparing data | Provider state handler `@State` or equivalent fixture | Setup in base class of generated tests |
| Version management | Pact Broker stores Pacts and verification results by version | Contract and stub artifacts travel with build/release versions |

Both tools require contracts describing exact consumer expectations. Never add a body just to give a framework an object to deserialize when the API intentionally sends no content.

## 7. Designing Contracts for `HEAD` and `304` Caching

Not every bodyless response is `204`. A consumer inspecting metadata with `HEAD` needs different expectations:

```text
Request:
  HEAD /reports/annual

Response:
  status = 200
  Content-Type = application/pdf
  ETag = "report-v3"
  no body
```

The contract here centers on status and headers. If the consumer relies on `Content-Length` to display file size, include it in the contract while remembering it reflects the content length of a corresponding `GET`. Never require `HEAD` to send `Content-Length: 0`.

For `304`, an independent interaction requires a conditional request such as `If-None-Match` and a provider state ensuring the current resource has that same ETag. If a `304` test only works after a `GET` test populated a cache, it is not independent: seed the ETag and resource directly inside the provider state.

```text
Provider state: annual report has ETag "report-v3"
Request:        GET /reports/annual
                If-None-Match: "report-v3"
Response:       304 Not Modified
                ETag: "report-v3"
                no body
```

When consumers use caching, `ETag` or `Cache-Control` can matter more than the body. Declare those headers per real usage and stable test states. For `205`, consumers must interpret the reset signal per interface contract; never assume `205` and `204` share the same meaning just because both send no body.

## 8. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning `204` while serializing `{}` or `null` | Violates no-body semantics; clients/proxies behave inconsistently | Return `204` with zero content, verify on provider |
| Declaring `.body("{}")` for `204` | Forces contract to expect nonexistent JSON | Omit response body |
| Asserting only `getBody() == null` on consumer | Misses empty `200` or content discarded by client | Assert exact status; verify zero body on provider if needed |
| Assuming `DELETE` always returns `204` | Breaks on APIs using `200`, `202`, `404`, or other cases | Follow agreed API contract, separate scenarios |
| Requiring `Content-Length: 0` on `204` | Sets expectation violating HTTP rules | Do not send or require this header on `204` |
| Requiring `Content-Length: 0` on `HEAD` | Misrepresents resource size | Check header against corresponding GET resource if consumer needs it |
| Sharing mutable data between `204` and `404` interactions | Order-dependent tests, intermittent failures | Prepare separate provider states for each case |
| Skipping header checks because response has no body | Misses breakages in caching, navigation, or flow control | Declare exact headers consumer relies on, e.g., `ETag` |

A subtle bug is switching `204` to `200` while still returning zero content bytes. Body decoders may hide that difference; contract tests must assert status and consumer application behavior tied to status. Conversely, switching `204` to `202` indicates the task was merely **accepted for processing**, not necessarily completed—a semantic change even though both responses may lack a body.

## 9. Connecting Bodyless Contracts to CI/CD and Service Versions

In multi-service Java/Spring systems, contract testing for bodyless responses follows the full workflow:

1. **Consumer test:** run real HTTP client code against the Pact mock server or Spring Cloud Contract stub. Assert exact status and required headers; never invoke JSON deserialization in the `204` branch.
2. **Provider verification:** prepare isolated state, run interactions against the provider app, verify status and headers. Add zero-byte HTTP/controller checks when strict wire compliance is required.
3. **Publishing and versioning:** with Pact, publish contracts by consumer version and verification results by provider version to Pact Broker; with Spring Cloud Contract, version contract/stub artifacts alongside build artifacts.
4. **Pre-deploy compatibility check:** evaluate verification results for the exact versions slated to run together. With Pact Broker, run `can-i-deploy` when workflows and environment tracking are configured properly.

For example, a new version of `order-service` changes `DELETE /orders/{id}` from `204` to `200` with `{ "deleted": true }`. Older consumers treat only `204` as success. Contract tests catch the status mismatch during provider verification, and version compatibility can be recorded on the Broker prior to deployment. Without proper versioning and verification tracking, an accurate yet stale contract creates a false sense of safety.

## 10. Checklist Before Finalizing an Interaction

When designing a bodyless response, verify:

1. **What is the exact status?** `204`, `205`, `304`, `HEAD 200`, or another API-specific case each has distinct semantics.
2. **Is content truly absent, or just an empty JSON value?** Clarify `no body` versus `{}`, `[]`, `null`, `""`.
3. **Which headers does the consumer need?** E.g., `ETag`, `Cache-Control`, relevant metadata; avoid constraining irrelevant headers.
4. **Did the DSL accidentally add a body?** In Pact or Spring Cloud Contract, never declare a JSON body when the response carries no content.
5. **Does the consumer test assert status?** Do not rely solely on body object being `null`.
6. **Is the provider state independent?** Seed data separately for each interaction rather than relying on prior tests.
7. **Does the provider truly follow the protocol?** Where strictness matters, verify zero bytes at the controller/HTTP layer and verify headers per status/method rules.
8. **Are results tied to exact versions?** Ensure contracts, verifications, and stub artifacts match the tested and deployed service versions.

A contract for a bodyless response is still a **complete contract**: it defines the request, business preconditions, status code, and metadata the consumer uses. Clear design stops consumers from parsing nonexistent content, keeps providers HTTP-compliant, and lets CI/CD catch integration-breaking changes early.

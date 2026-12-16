# Contracts for Error Responses and Bodyless Cases

## 1. HTTP Contracts Do Not Only Describe 200 Responses

When building APIs with Spring Boot, the familiar example is a consumer sending `GET /products/sku-42` and the provider returning HTTP 200 with product JSON. However, consumers must also handle many other outcomes: missing products, invalid inputs, already-created resources, unauthorized access, or successful operations that **return no content**.

If contract testing protects only successful responses with bodies, the provider could accidentally change 404 to 200, delete a stable error code, or return empty JSON after a DELETE while the consumer assumes everything remains compatible. Such changes alter communication behavior even when the success DTO stays untouched.

**HTTP contracts must accurately describe status, headers, and the presence or absence of a response body for each scenario.** With Spring Cloud Contract (SCC), we use Groovy DSL to describe these interactions, generating provider tests and stubs for consumers. With Pact, consumers can likewise define error interactions or status-only responses and require provider verification.

Running example:

- `product-provider`: Spring Boot API supplying products.
- `checkout-consumer`: ordering application querying products, deleting drafts, or inspecting errors.
- `GET /products/sku-42`: succeeds, returns JSON.
- `GET /products/missing`: 404 error with JSON error code.
- `DELETE /products/sku-42`: succeeds, returns `204 No Content`.
- `POST /products`: extended examples for 400 and 409 errors.

This lesson belongs to the **HTTP Contract DSL** chapter in the Java/Spring contract testing module with Pact, Pact Broker, and Spring Cloud Contract. You will learn how to express each scenario in DSL, avoid erroneous assertions about response bodies, and protect error-handling logic on both provider and consumer sides.

After this lesson, you can:

1. Distinguish HTTP errors with JSON bodies from responses without bodies.
2. Choose status codes matching business behavior and consumer handling.
3. Write SCC DSL for 404, 400, 409, and 204.
4. Recognize differences among no body, empty body, JSON `null`, `{}`, and `[]`.
5. Verify behavior using generated provider tests, Pact interactions, and direct HTTP tests.
6. Design isolated fixtures so success/error contracts do not depend on execution order.
7. Integrate error contracts into CI/CD to catch integration-breaking changes.

## 2. Choose Status Codes by Semantics, Not Controller Convenience

HTTP status is not a decorative detail. It can dictate which DTO the consumer deserializes into, whether it retries, displays input errors, or prompts re-authentication.

| Scenario | Typical status | How might body be designed? | What must the consumer do? |
|---|---|---|---|
| Fetch product succeeds | 200 OK | Product JSON | Deserialize DTO |
| Malformed request/parameters | 400 Bad Request | JSON with error code and field info | Display/fix request |
| Unauthenticated or invalid credentials | 401 Unauthorized | Optional error JSON | Handle authentication |
| Authenticated yet lacking permission | 403 Forbidden | Optional error JSON | Do not retry infinitely |
| Resource not found | 404 Not Found | Optional error JSON or no body | Handle absent resource |
| Business state conflict | 409 Conflict | JSON error code, sometimes conflict info | Switch handling branch |
| Resource deleted successfully, no result needed | 204 No Content | **No response body** | Check success only |
| Resource creation succeeded | 201 Created | Optional representation and `Location` | Store ID/Location if specified |
| Request accepted for async processing | 202 Accepted | With or without body | Track status if API offers mechanism |
| Unexpected server error | 500 Internal Server Error | Optional safe error JSON | Notify/retry per policy |

Not every 404 must have a JSON body; that is an API design choice. However, **if the consumer depends on a JSON error code**, the contract must preserve that code. Similarly, not every success returns a body; a DELETE operation may return 204 and the consumer must not attempt to read `ProductDto`.

### Status and Body Contracts Must Be Consistent

Example:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"code":"PRODUCT_NOT_FOUND","message":"Product not found"}
```

Compared to:

```http
HTTP/1.1 204 No Content

```

The first response has a body and should declare content type. The second has no body; do not attach a JSON body and do not force consumers to decode non-existent content.

## 3. Designing a Testably Stable Error Structure

Suppose the consumer needs to distinguish missing products from invalid input errors. A small, clear structure is:

```json
{
  "code": "PRODUCT_NOT_FOUND",
  "message": "Product not found"
}
```

Here:

- `code` is a stable, machine-readable code for consumer branching.
- `message` supports observability or display; if localized, wording may vary.
- Fields like `traceId`, `timestamp`, or `instance` may aid operations yet usually carry dynamic data.

**Constrain what consumers actually need; avoid pinning volatile data.** If consumer logic branches on `code=PRODUCT_NOT_FOUND` without depending on the exact English phrasing, contracts can match `code` exactly and check only that `message` is a string when needed.

Some systems use Spring `ProblemDetail` (Problem Details format), e.g.:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/product-not-found",
  "title": "Product Not Found",
  "status": 404,
  "detail": "No product with id sku-42"
}
```

That is an **alternative design**, not the default body used by the contracts below. When choosing `ProblemDetail`, align on field names, `application/problem+json` content type, stable extensions, and check strictness for `detail`/`instance`. Do not mix `code/message` shapes with Problem Details shapes inside one interaction expecting generated tests to remain meaningful.

### What Must Never Enter Public Error Contracts

- Java stack traces, database table names, or SQL queries.
- Access tokens, session IDs, and authentication secrets.
- Server file paths, internal configuration contents.
- Fixed timestamps added solely to make tests green.
- Internal exception class names if consumers do not genuinely depend on them.

An error contract is an external API commitment, not a dump of `Exception` internals.

## 4. Minimal Spring Boot Provider Example

To keep a consistent flow across all contracts, we create a controller with deterministic data. This is a minimal example without a database; in real applications, fixtures and data state are managed separately.

```java
package com.example.product;

import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ProductController {

    public record ProductResponse(
            String id, String name, boolean available) {}

    public record ApiError(String code, String message) {}

    @GetMapping("/{id}")
    public ResponseEntity<?> get(@PathVariable String id) {
        if (!"sku-42".equals(id)) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND)
                    .body(new ApiError(
                            "PRODUCT_NOT_FOUND",
                            "Product not found"));
        }
        return ResponseEntity.ok(new ProductResponse(
                "sku-42", "Mechanical Keyboard", true));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        if (!"sku-42".equals(id)) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.noContent().build();
    }

    @PostMapping
    public ResponseEntity<?> create(
            @RequestBody Map<String, Object> input) {
        Object value = input.get("id");
        if (!(value instanceof String id) || id.isBlank()) {
            return ResponseEntity.badRequest().body(
                    new ApiError("INVALID_PRODUCT_ID",
                                 "Product id is required"));
        }
        if ("sku-42".equals(id)) {
            return ResponseEntity.status(HttpStatus.CONFLICT)
                    .body(new ApiError(
                            "PRODUCT_ALREADY_EXISTS",
                            "Product already exists"));
        }
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new ProductResponse(id, "New product", true));
    }
}
```

Intentional choices:

- GET `missing` returns **404 + JSON** with error code.
- DELETE `sku-42` returns **204 with no body**.
- DELETE any other ID returns 404 without body; APIs may do this if consumers do not need JSON errors on delete operations.
- POST with blank ID returns 400 + JSON; duplicate ID returns 409 + JSON.
- GET/DELETE do not mutate real data: this is a minimal fixture illustrating order-independent tests.

The controller above does not replace a real repository/service. With a database, DELETE must actually delete or soft-delete, and tests must reset state before each interaction; never use a deleted record as input for a subsequent GET test.

## 5. Spring Cloud Contract DSL: Describing a 404 Error with JSON Body

Create `src/test/resources/contracts/product/get_missing_product.groovy` in the provider repository:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_missing_product"
    description "Unknown product returns a stable error code"

    request {
        method GET()
        urlPath("/products/missing")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "PRODUCT_NOT_FOUND",
            message: "Product not found"
        )
    }
}
```

This contract constrains:

1. Consumer calls HTTP GET on the right path.
2. Provider responds with status 404, not 200 or 204.
3. Response has JSON `Content-Type`.
4. JSON contains `code` and `message` per defined example.

With this contract, if the provider changes `code` to `ITEM_NOT_FOUND`, generated provider tests can catch the discrepancy. If the provider switches the response to a default HTML error handler page, content type/body checks can also fail.

### Flexible Matcher for Message Content

If the consumer relies only on the error code while `message` can be localized, relax the constraint **only on `message`**. Spring Cloud Contract supports body matchers in DSL, conceptually:

```groovy
response {
    status NOT_FOUND()
    headers {
        contentType(applicationJson())
    }
    body(
        code: "PRODUCT_NOT_FOUND",
        message: "Product not found"
    )
    bodyMatchers {
        jsonPath('$.message', byType())
    }
}
```

With this matcher, `message` is checked by type instead of requiring the exact string; `code` remains a stable commitment. Apply matcher configuration matching your project's SCC version and inspect generated assertions to see exactly what gets compared.

Never relax the entire body to "any JSON" if the consumer needs `code`. An overly loose matcher makes tests green even when the provider breaks error-handling branches.

## 6. Spring Cloud Contract DSL: HTTP 204 Without a Body

Create `src/test/resources/contracts/product/delete_existing_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "delete_existing_product"
    description "Deleting an existing product returns no content"

    request {
        method DELETE()
        urlPath("/products/sku-42")
    }

    response {
        status NO_CONTENT()
    }
}
```

The crucial point is **omitting `body`** and not mechanically adding `Content-Type: application/json`. With 204, the response carries no content; clients must not expect JSON to parse.

Do not replace the snippet above with:

```groovy
// Semantically wrong: 204 yet declares JSON as response body.
response {
    status NO_CONTENT()
    body([success: true])
}
```

If the API must return `{"success": true}`, choose a status suited to responses with bodies (typically 200) and agree on that contract; never use 204 while expecting consumers to read JSON.

### Distinguishing Omitting `body` in Contract from Empty-Body Assertions

In some test generation mechanisms, **omitting `body` in the DSL** causes generated tests mainly to verify status and declared headers, rather than emitting an explicit assertion that response byte count is 0. Therefore, when strict guarantees are needed that the provider sends zero content, add an HTTP integration test asserting an empty body and/or check against the real server.

Example with Spring MockMvc:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProductNoContentHttpTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void deleteReturns204WithoutBody() throws Exception {
        mockMvc.perform(delete("/products/sku-42"))
                .andExpect(status().isNoContent())
                .andExpect(content().string(""));
    }
}
```

This is a supplementary test, not a replacement for generated contract tests. It verifies the exact response across the Spring MVC boundary. In WebFlux systems, `WebTestClient` can be used instead of MockMvc.

## 7. Extending DSL: 400 and 409 Errors with Request Bodies

400 and 409 errors should not be collapsed into a 200 response carrying a `success=false` flag if the API has standardized on HTTP statuses.

### 7.1. Bad Request: Blank ID

Create `src/test/resources/contracts/product/create_invalid_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "create_invalid_product"

    request {
        method POST()
        urlPath("/products")
        headers {
            contentType(applicationJson())
        }
        body(
            id: "",
            name: "Keyboard"
        )
    }

    response {
        status BAD_REQUEST()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "INVALID_PRODUCT_ID",
            message: "Product id is required"
        )
    }
}
```

What is protected: the provider rejects blank IDs, returning 400 and an error code the consumer can handle. This illustrates business validation in the sample controller; in applications using Bean Validation, tests may flow through `@Valid` and `@ControllerAdvice`.

### 7.2. Conflict: ID Already Exists

Create `src/test/resources/contracts/product/create_duplicate_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "create_duplicate_product"

    request {
        method POST()
        urlPath("/products")
        headers {
            contentType(applicationJson())
        }
        body(
            id: "sku-42",
            name: "Keyboard"
        )
    }

    response {
        status CONFLICT()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "PRODUCT_ALREADY_EXISTS",
            message: "Product already exists"
        )
    }
}
```

Why separate from 400? `400` typically means the request is malformed, whereas `409` reflects conflict with the resource's current state per API convention. The consumer can prompt the user to choose another ID or inspect the existing product on 409, rather than showing a generic input error.

If your provider has no product-creation operation, do not copy POST contracts into the project and treat red tests as framework bugs. Create interactions matching only real endpoints and confirmed consumer needs.

## 8. No Body Differs from `null`, `{}`, `[]`, and Empty String

This is a very common confusion in Java/Spring.

| Wire response | Has body? | Typical meaning |
|---|---|---|
| HTTP 204, no payload | No | Operation completed with no representation returned |
| HTTP 200 with `{}` | Yes: empty JSON object | An object exists with no fields exposed |
| HTTP 200 with `[]` | Yes: empty JSON array | A list with 0 elements |
| HTTP 200 with `null` | Yes: JSON `null` literal | JSON null value |
| HTTP 200 with `""` | Yes: empty JSON string | An empty JSON string |
| HTTP 200 with 0-byte body | No payload bytes, though status is 200 | Behavior differs from 204; must be explicitly agreed by API |

Consumers can observe very different outcomes:

- `List<ProductDto>` can deserialize from `[]` into an empty list.
- `{}` can produce a DTO missing properties, or fail depending on validation/Jackson.
- `null` can become Java `null`.
- A 0-byte response leaves the body reader with no JSON to parse.
- 204 is usually represented by HTTP clients as success without representation.

For instance, a search API that **succeeds yet finds no matches** normally returns 200 with `[]` when the contract promises a list. Do not switch to 204 just because the list is empty; consumers expecting an array can break.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

Completely different from:

```http
HTTP/1.1 204 No Content

```

Pick consistent semantics, document them in contracts, and protect with tests. Do not write `body: null` in SCC intending to mean "zero response bytes at all"; omit the body declaration and add HTTP checks when needed.

## 9. Other Bodyless Responses: HEAD, 304, and 205

204 is not the only status with a no-content rule.

### HEAD

HTTP HEAD retrieves metadata for a corresponding representation without sending content in the response. Status can be 200 or 404 depending on resource, and the server may emit headers mirroring the corresponding GET. **Do not assume HEAD must return status 204.**

If a consumer needs HEAD, the contract should describe method HEAD, path, status, and useful headers like `ETag` or `Last-Modified`; never declare a JSON body.

### 304 Not Modified

When a consumer sends a conditional request, e.g., `If-None-Match` matching an ETag, the provider can return 304. This response has no content body; the consumer should use its cached representation per HTTP caching rules.

```http
GET /products/sku-42 HTTP/1.1
If-None-Match: "product-v7"

HTTP/1.1 304 Not Modified
ETag: "product-v7"
```

Contracts must express conditional request headers and response status/headers; never invent a JSON body after 304.

### 205 Reset Content

205 tells the client to reset the input UI per HTTP semantics. It likewise sends no response body content. This is a specialized status; do not substitute it casually for 204 after DELETE unless the consumer implements matching reset behavior.

### Headers on Bodyless Responses

Do not blindly require `Content-Type: application/json` when there is no JSON representation. With 204, do not set `Content-Length` in a way implying a body; HTTP frameworks manage message framing. Avoid asserting transport headers like `Transfer-Encoding` when consumers do not genuinely depend on them.

Metadata headers like `ETag` can still carry meaning on bodyless responses. Contracts can verify them if consumers rely on them, without confusing metadata with payload.

## 10. Generated Provider Tests Need a Base Class and Real Test Target

SCC reads contracts and generates test code. In Spring MVC setups, generated tests can inherit from a base class booted via Spring Test:

```java
package com.example.product;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractVerifierBase {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void configureContractTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

In the Gradle plugin, configure the corresponding base class, e.g.:

```groovy
contracts {
    baseClassForTests = 'com.example.product.ContractVerifierBase'
}
```

Plugin/test dependencies and Spring Boot versions must align with MockMvc mode. If the project uses WebFlux or runs an HTTP server on a real port, swap to the matching target; never mix two test mechanisms and blame contract errors on startup failures.

Observed flow:

```mermaid
flowchart TD
    A[HTTP Contract DSL] --> B[Generate provider tests]
    B --> C[Run against Spring controller and converters]
    C --> D{Match status / headers / body?}
    D -->|Yes| E[Provider verification PASS]
    D -->|No| F[FAIL: identify response mismatch]
    A --> G[Generate stub mappings]
    G --> H[Consumer HTTP client test]
```

**A green provider test must come from tests that actually executed**, not an empty green Gradle task caused by misplaced DSL folders or skipped tasks. When checking bodyless responses, keep generated assertion limits in mind if the DSL does not emit payload assertions.

## 11. Pact: Describing Error and Bodyless Interactions from the Consumer

Spring Cloud Contract typically uses provider-managed contracts. Pact has consumers describe real interactions they need and providers verify them afterward. Both protect the HTTP boundary, yet contract management and evidence generation differ.

### Pact for 404 Error

Illustrative interaction in Pact JVM:

```java
@Pact(consumer = "checkout-consumer",
      provider = "product-provider")
RequestResponsePact missingProduct(PactDslWithProvider pact) {
    return pact
            .given("product missing does not exist")
            .uponReceiving("request for a missing product")
            .path("/products/missing")
            .method("GET")
            .willRespondWith()
            .status(404)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("code", "PRODUCT_NOT_FOUND")
                    .stringType("message", "Product not found"))
            .toPact();
}
```

Here `code` is value-constrained; `message` is typed as a string. Consumer Pact tests must invoke the real client against the mock server and verify 404 branching logic, rather than merely generating a Pact file via DSL and stopping.

### Pact for DELETE Returning 204

```java
@Pact(consumer = "checkout-consumer",
      provider = "product-provider")
RequestResponsePact deleteProduct(PactDslWithProvider pact) {
    return pact
            .given("product sku-42 exists")
            .uponReceiving("delete an existing product")
            .path("/products/sku-42")
            .method("DELETE")
            .willRespondWith()
            .status(204)
            .toPact();
}
```

Do not call `body(...)` after `status(204)`. If strict 0-byte body verification is needed, supplement with HTTP integration tests since "no body matcher" may not turn into a dedicated zero-payload-length assertion in every verifier/version.

Provider verification must prepare states `product sku-42 exists` and `product missing does not exist` per interaction. With a database, state handlers must create/delete the corresponding fixtures before tests without depending on interaction ordering.

## 12. Spring Consumer Handles Errors and 204 Differently

Provider contract PASS does not prove the consumer handles responses properly. Consumers should test their real HTTP clients against stub/mock server responses.

### Reading Success Responses and Branching on 404

Example with Spring `RestClient`:

```java
public ProductDto find(String id) {
    return restClient.get()
            .uri("/products/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .onStatus(
                    status -> status.value() == 404,
                    (request, response) -> {
                        throw new ProductNotFoundException(id);
                    })
            .body(ProductDto.class);
}
```

This example branches on status; if the consumer needs `PRODUCT_NOT_FOUND` error codes, the handler must read the error body with a suitable mapper and check `code`. Never let consumers deserialize every 404 directly into `ProductDto` and treat null fields as "not found".

Never blindly retry all 400/404/409 responses. Validation errors or business conflicts usually require different action from transient 503/timeout failures; retry policies must respect API semantics and request idempotency.

### For 204: Read Status Only, Do Not Parse `ProductDto`

```java
public void remove(String id) {
    ResponseEntity<Void> response = restClient.delete()
            .uri("/products/{id}", id)
            .retrieve()
            .toBodilessEntity();

    if (response.getStatusCode().value() != 204) {
        throw new IllegalStateException(
                "Unexpected delete status: " +
                response.getStatusCode());
    }
}
```

`toBodilessEntity()` signals the consumer expects no representation. A client calling `body(ProductDto.class)` after 204 might receive `null`; logic should not treat `null` as a valid DTO.

For 404 on DELETE, the sample API returns 404 without body. Consumers must handle by status; do not try to read the same `ApiError` if the DELETE contract promises no error body.

## 13. Test Data Isolation: Same Endpoint, Different Branches

A contract suite may include GET, DELETE, and POST for the same ID `sku-42`. If DELETE actually deletes the record in the test database, a subsequent GET may receive 404, making the suite flaky. If POST creates a duplicate product, a subsequent run may receive 409 instead of 201.

To keep tests independent:

1. Use an isolated test database, never production data.
2. Seed fixtures in the right state before each interaction.
3. Reset data after tests or use isolated transactions/schemas per configuration.
4. When running in parallel, avoid tests mutating the same record in the same database.
5. Use distinct IDs for success, missing, and conflict scenarios when needed.
6. If tests need timestamps, tokens, or UUIDs, use matchers and controllable data sources.
7. Never rely on DSL file order or JUnit-generated method order.

With Pact provider states, you can design:

| Provider state | Fixture |
|---|---|
| `product sku-42 exists` | Insert product `sku-42` into test database |
| `product missing does not exist` | Delete or ensure ID `missing` is absent |
| `product sku-42 already exists` | Used for POST 409 |
| `product sku-42 can be deleted` | Insert separate record so DELETE returns 204 |

SCC can use initialization methods in base classes/hooks or DSL-supported test setups depending on implementation. Do not assume Pact annotations/provider states exist automatically with identical syntax in SCC.

## 14. Common Pitfalls with Errors and No-Content

| Symptom | Likely cause | Remediation |
|---|---|---|
| Generated contract test for 404 receives 200 | Controller defaults to 200 with error object | Use `ResponseEntity` or exception handler to set right status |
| 404 returns HTML instead of JSON | Default error handler/gateway differs from contract | Configure proper error responses and test over HTTP |
| 404 has right code yet changed `code` field | DTO/exception mapper renamed/changed field | Preserve committed error code or coordinate migration |
| 400 becomes 500 | Validation exception unhandled | Map input errors to 400 responses per policy |
| 409 collapsed into 400 | Validation not distinguished from conflict | Align semantics with consumers |
| 204 has JSON body in DSL | Confused no-content success with status-carrying body | Omit body or choose body-appropriate status |
| 200 `[]` changed to 204 | Treated empty list as no body | Keep array per consumer contract |
| 204 test green yet anomalous body suspected | Generated test checks status only | Add HTTP test asserting empty string / zero bytes |
| 404 test flaps PASS/FAIL | Missing data created by another test | Isolate fixtures/provider states |
| Consumer gets 204 and throws JSON parse error | Client attempts to deserialize body | Use bodyless API, e.g., `toBodilessEntity()` |
| Consumer Pact test green, provider fails in prod | Provider verification unrun/unpublished or version mismatch | Verify exact Pact against provider build; manage versions |
| Overly strict message assertion | Text localized/changed per data | Constrain stable code; use matchers for message when suitable |

When investigating, inspect **HTTP status + Content-Type + actual body bytes** before looking at Java DTOs. If an API gateway or security filter exists, test at the exact boundary to catch response alterations before consumers see them.

## 15. Scaling to CI/CD and Compatibility Management

A provider pipeline can execute:

```text
Contract DSL (200 / 400 / 404 / 409 / 204)
    -> generateContractTests
    -> run provider tests against Spring controller
    -> verify HTTP no-body semantics where required
    -> generate and publish versioned stubs
    -> package immutable provider artifact
```

Consumer pipelines use stubs or the Pact mock server to run real clients, including error branches. Do not assert only success bodies; assert the client:

- Receives 404 and returns the proper result/exception.
- Distinguishes 400 and 409.
- Does not parse JSON on 204.
- Does not retry non-retryable errors infinitely.
- Reads committed `Content-Type` and error codes.

If teams use Pact Broker, consumers publish Pacts for exact application versions, providers publish verification results, and `can-i-deploy` runs before deploying to target environments. If using SCC stubs, publish versioned stub artifacts and pin versions on consumers. **SCC generated tests do not automatically produce Pact Broker verification evidence**, so do not equate the two streams.

With multiple running consumer versions, changing error codes or switching 404 JSON to bodyless 404 can be breaking even while provider unit tests stay green. Know which consumers depend on error bodies before changing contracts.

## 16. Practice Exercise: From Error DSL to Meaningful Test Suite

Practice with `product-provider` and `checkout-consumer`:

1. Create a Spring Boot controller returning GET 200 for `sku-42`, GET 404 JSON for `missing`, and DELETE 204 for `sku-42`.
2. Write Groovy contract for GET 404 with `code=PRODUCT_NOT_FOUND`.
3. Write DELETE 204 contract, omitting `body` and `Content-Type`.
4. Add POST 400 contract for blank ID and POST 409 contract for duplicate ID.
5. Configure SCC verifier and appropriate base test class; inspect actual generated tests.
6. Run contract tests and record each interaction; never mark green if the task ran no tests.
7. Intentionally change 404 to 200; verify the contract test turns red, then restore it.
8. Intentionally change `PRODUCT_NOT_FOUND` to another code; observe the failure.
9. Write an HTTP test for DELETE 204 using `content().string("")`.
10. On the consumer, invoke real `RestClient` against the stub, testing 404 and 204 through corresponding status/logic.
11. Try changing `[]` to no-body on a list endpoint to explain why that constitutes a contract change.
12. Add error and no-content tests to the pipeline and maintain clear artifact/stub versions.

### Results Matrix to Record

| Interaction | Expected status | Expected body | Provider test | Consumer test |
|---|---:|---|---|---|
| GET `/products/sku-42` | 200 | Product JSON | PASS/FAIL | PASS/FAIL |
| GET `/products/missing` | 404 | Error code JSON | PASS/FAIL | PASS/FAIL |
| DELETE `/products/sku-42` | 204 | No body | PASS/FAIL | PASS/FAIL |
| POST `/products` with blank ID | 400 | Validation error JSON | PASS/FAIL | PASS/FAIL |
| POST `/products` with duplicate ID | 409 | Conflict error JSON | PASS/FAIL | PASS/FAIL |

Every PASS/FAIL cell must reflect actual test execution on the exact version. Test DSL only declares commitments; running tests against real provider/client produces evidence.

## 17. Checklist and Self-Assessment

- [ ] Every error scenario is described with a meaningful status code.
- [ ] Error contracts protect machine-readable fields used by consumers.
- [ ] Message/timestamp/trace IDs matched at the right stability level.
- [ ] 204/304/HEAD are not arbitrarily given JSON bodies.
- [ ] No body distinguished from `null`, `{}`, `[]`, and `""`.
- [ ] Generated provider tests actually run error and no-content interactions.
- [ ] Supplementary HTTP assertions exist when zero-byte bodies must be proven.
- [ ] Consumers use real HTTP clients and handle 404/400/409/204 per contract.
- [ ] Fixtures isolated, independent of DELETE/GET/POST execution order.
- [ ] Contracts and verification tied to exact versions before release.

Self-assessment questions:

1. Why are 404 with JSON error body and 404 without body two different contracts?
2. Why should 204 not declare `body([success: true])`?
3. What is the difference between 200 returning `[]` and 204 returning nothing?
4. If the consumer branches only on `code`, should you exact-match all of `message` and `timestamp`?
5. Why is a green generated test with omitted body in DSL insufficient to guarantee a 0-byte HTTP body?
6. How do you keep DELETE contracts from breaking GET contracts when running in parallel?
7. Which boundaries do Pact consumer tests and SCC provider-generated tests protect?

**Core takeaway:** error responses and bodyless cases are essential parts of HTTP contracts, not out-of-scope exceptions. Describe status, headers, and body accurately per consumer behavior; never put JSON in 204, never conflate empty body with empty JSON, and test both providers and real HTTP clients. Doing so enables Spring Cloud Contract and Pact to catch communication-breaking changes even when 200 success flows stay green.

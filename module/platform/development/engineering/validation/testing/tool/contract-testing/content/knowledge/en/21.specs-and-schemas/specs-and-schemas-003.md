# Detecting Drift Between Specifications and Running Applications

## 1. Objectives and Context

An API may have a polished OpenAPI document while returning the wrong status, omitting headers, using different field names, or handling a request under undocumented rules at runtime. The reverse also happens: the application adds a field, endpoint, or error branch without updating the specification. When that happens, the documentation no longer reflects the actual behavior consumers receive.

The gap between a **specification** and the **running application** is called contract drift or specification drift. Drift can accumulate gradually across many small pull requests: a controller changes a response DTO, Jackson alters how `null` is serialized, a security filter adds a status code, a gateway alters a path prefix, or a service adds a query parameter without updating OpenAPI.

Contract testing helps catch drift early by verifying behavior at the boundary. With Java/Spring, you can combine OpenAPI schema validation, Spring integration tests, Spring Cloud Contract, Pact, and runtime observations. Each has a specific scope:

- OpenAPI describes the expected HTTP API: paths, methods, requests, responses, headers, schemas, and security.
- Schema validators check whether actual requests/responses match the document.
- Spring integration tests run the real application in a test context and verify behavior across the HTTP boundary.
- Pact checks interactions required by specific consumers and verified by the provider.
- Spring Cloud Contract describes HTTP/message contracts and can generate provider tests alongside stubs.
- Runtime telemetry/captured traffic reveals requests and responses observed in an environment, though it must be handled carefully regarding data privacy and representativeness.

This lesson belongs to the **Specs and Schemas** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module teaches practical contract testing automation in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, from authoring consumer interactions to provider verification and stub generation. Learners also manage versions, isolate data, detect integration-breaking changes, and connect tests to CI/CD.

This lesson focuses on detecting **drift between OpenAPI/schemas and runtime behavior**. After completing it, you will be able to:

1. Classify drift between OpenAPI/schemas and runtime.
2. Distinguish specification syntax validation, comparing two specification versions, and testing the running application.
3. Design integration tests that send real requests to a Spring application and validate responses against OpenAPI.
4. Use Pact/Spring Cloud Contract to verify consumer needs and provider behavior.
5. Collect runtime evidence under control and separate real drift from unrepresentative data.
6. Determine the appropriate remediation target: update the application, update the specification, or execute a versioned/migrated contract change.
7. Integrate drift detection into CI/CD without creating unmanageable false positives.

## 2. Specifications and Runtime Are Two Different Sources of Evidence

A **specification** is a declaration of supported behavior. **Runtime** is the behavior the application actually exhibits when receiving a request under specific conditions.

For example, OpenAPI states:

~~~yaml
paths:
  /api/stocks/{sku}:
    get:
      responses:
        '200':
          description: Stock found
          content:
            application/json:
              schema:
                type: object
                required: [sku, available]
                properties:
                  sku:
                    type: string
                  available:
                    type: integer
        '404':
          description: Stock not found
~~~

The running application may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "quantityAvailable": 7
}
~~~

Runtime returns `200` as expected, but the body does not match the schema: `available` is missing and `quantityAvailable` appears instead. This is payload drift, even though the endpoint works and the JSON parses cleanly.

Another example: OpenAPI specifies `404` when a SKU does not exist, yet the controller returns `200` with an error body. Consumers branching on status codes may mishandle it.

You cannot draw conclusions from one side alone:

- A valid OpenAPI file does not prove the application conforms to it.
- Passing an integration test does not prove all valid requests/responses have been specified.
- A production log does not prove observed behavior is long-term supported behavior.

To detect drift, you must define **which specification is the baseline**, **which runtime is observed**, **which requests triggered the behavior**, and **which comparison rules apply**.

## 3. Common Categories of Drift

| Drift group | Specification | Runtime | Risk |
| --- | --- | --- | --- |
| Endpoint | `GET /api/stocks/{sku}` | Only `GET /stocks/{sku}` exists | Consumers calling old path get `404`. |
| HTTP method | `POST /reservations` | Runtime only accepts `PUT` | Requests are not processed per contract. |
| Status | `404` when not found | `200` with error body | Consumers branch incorrectly. |
| Content type | `application/json` | `text/plain` or another vendor type | Decoders fail to pick the right converter. |
| Required field | `available` mandatory | Runtime omits `available` | Consumers error or fall back to wrong defaults. |
| Type | `quantity` is integer | Runtime serializes as string | Deserialization or arithmetic logic breaks. |
| Optionality | `note` may be absent | Runtime always returns `null` or drops field | Consumers distinguishing missing vs. `null` break. |
| Enum | `status` only has `CREATED`/`CONFIRMED` | Runtime adds `UNKNOWN` | Old consumers may reject it. |
| Header | `Location` required on `201` | Runtime omits `Location` | Consumers cannot locate newly created resource. |
| Security | Bearer token required | Runtime allows anonymous access | Security vulnerability. |
| Error model | `code` and `message` | Runtime uses `errorCode` and `detail` | Error handlers cannot read details. |
| Constraint | `quantity >= 1` | Runtime accepts `0` | Business rule goes unprotected. |

Drift can be **breaking**, **non-breaking**, **security-sensitive**, or **environment-only**. Not every discrepancy requires immediate fixes; classify it by semantics and consumer dependencies.

## 4. Four Questions Before Comparing

Before running tools, answer:

1. **What is the baseline?** Published OpenAPI, SCC contracts, consumer Pacts, or a schema registry artifact?
2. **Which runtime?** Local Spring test, test environment, staging, or production?
3. **Which traffic?** Requests representing which consumers, versions, and data states?
4. **What comparison depth?** Status/headers/schema, semantic constraints, security, latency, or all of them?

For instance, if OpenAPI is generated from code on the current branch, comparing that file against the runtime of the same build only proves code and generator consistency. It does not prove older consumers remain compatible. If the baseline is the OpenAPI published in the previous release, comparison can surface unannounced changes.

Record inspection metadata:

~~~text
service: inventory-service
application-version: 7.3.0+commit.1d80f4a
spec-version: 7.2.1
environment: contract-test
request-source: inventory-api-contract-suite
timestamp: build-generated
validator-version: pinned-by-build
~~~

This metadata helps separate application drift from validator, schema version, or environment differences.

## 5. Distinguishing Three Types of Specification Checks

### Checking Whether the Spec File Is Valid

Checks that the OpenAPI document parses, uses the right version, resolves references, has valid schemas, and has valid operation structures. This is static specification validation. It sends no requests to the application.

### Comparing Two Specification Versions

For example, OpenAPI release `1.4` vs. release `1.5`. Diff tools can report removed paths, changed response statuses, newly required fields, or narrowed enums. This is spec-to-spec compatibility analysis.

### Comparing a Specification Against a Running Application

Sends requests to the application and validates actual responses or received requests against schemas/contracts. This is true runtime conformance/drift detection.

| Check | Inputs | What it detects |
| --- | --- | --- |
| Spec lint/validation | OpenAPI document | Spec file violates structure or conventions. |
| OpenAPI diff | Two OpenAPI versions | Differences between two specification versions. |
| Runtime schema validation | OpenAPI + HTTP exchange | Actual request/response mismatches the spec. |
| Pact provider verification | Pact interactions + provider | Provider fails to satisfy consumer interactions. |
| SCC provider test | SCC contracts + provider | Provider fails to satisfy declared contracts. |
| Traffic analysis | Captured HTTP exchanges | Observed behavior is undocumented or differs from expectations. |

Do not call an OpenAPI diff a runtime drift detector if the tool only takes two specification files. It is useful in a pipeline, but executing the application is still required.

## 6. Building a Reliable OpenAPI Baseline

With Spring Boot, teams may generate OpenAPI from annotations/metadata via `springdoc-openapi` or maintain separate YAML/JSON files. Either way, decide which is the source of truth:

- Code annotations generate OpenAPI;
- OpenAPI file-first, code must conform;
- Contract-first combined with a generator;
- A review workflow keeping code and spec synchronized.

Example operation:

~~~yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 1.4.0
paths:
  /api/stocks/{sku}:
    get:
      operationId: getStock
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Stock found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/StockResponse'
        '404':
          description: Stock not found
components:
  schemas:
    StockResponse:
      type: object
      required:
        - sku
        - available
      properties:
        sku:
          type: string
          pattern: '^SKU-[A-Z0-9-]+$'
        available:
          type: integer
          minimum: 0
~~~

The specification should include stable `operationId` values, clear request path/query/header/body definitions, supported response statuses, accurate content types, required fields and schema types, necessary error responses, security requirements, representative examples, and version/lifecycle policies.

If schemas lack constraints or response branches, runtime validators cannot catch certain drift. Drift detection quality depends on baseline quality.

## 7. Normalizing the Runtime Environment Before Comparison

The same request can return different responses depending on:

- Application version;
- Active Spring profile;
- Authentication principal/role;
- Tenant;
- Feature flags;
- Database fixtures;
- Locale/timezone;
- Gateway/proxy;
- Downstream dependency availability;
- Content negotiation headers.

If the specification promises `401` when no token is present, yet tests only send valid tokens, the `401` branch goes untested. If a response has a tenant-optional `note`, testing only one tenant misses the other branch.

Build a scenario matrix:

| Scenario | Request condition | Behavior to verify |
| --- | --- | --- |
| Stock exists | SKU present in fixture | `200` + `StockResponse` |
| Stock missing | SKU does not exist | `404` + error schema |
| Invalid SKU | Path value has invalid format | `400` per policy |
| Unauthorized | No token | `401` |
| Forbidden | Role lacks permission | `403` |
| Unsupported media type | Unsupported `Content-Type` | `415` if promised |
| Accept unsupported | Unsupported `Accept` | `406` if promised |

Do not use a production database or real data as contract fixtures. Use fixed IDs, reset data, and isolate tests so results are reproducible.

## 8. Checking Spring Application Responses with HTTP Integration Tests

A Spring Boot integration test can start the application on a random port and send requests over HTTP:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryApiRuntimeTest {

    @LocalServerPort
    int port;

    @Test
    void returnsStockForExistingSku() {
        RestClient client = RestClient.create(
            "http://localhost:" + port
        );

        ResponseEntity<String> response = client.get()
            .uri("/api/stocks/SKU-123")
            .retrieve()
            .toEntity(String.class);

        assertEquals(200, response.getStatusCode().value());
        assertTrue(response.getHeaders().getContentType()
            .isCompatibleWith(MediaType.APPLICATION_JSON));
    }
}
~~~

This test verifies real HTTP behavior of the application inside the test context. However, the assertions only check status and content type; they do not yet verify the full body schema. You can add a JSON Schema/OpenAPI validator or deserialize into a DTO and check fields.

Do not call service methods directly if the goal is detecting drift at the HTTP boundary. Internal calls bypass routing, serialization, headers, security filters, and exception mapping.

## 9. Validating Runtime Responses Against OpenAPI

One Java approach uses an OpenAPI request/response validator library integrated with RestAssured. For instance, the Swagger Request Validator ecosystem offers a RestAssured module; pin the exact API to your project's version:

~~~java
OpenApiValidationFilter validationFilter =
    new OpenApiValidationFilter("openapi.yaml");

given()
    .filter(validationFilter)
    .baseUri("http://localhost:" + port)
    .accept("application/json")
    .when()
    .get("/api/stocks/SKU-123")
    .then()
    .statusCode(200);
~~~

When the filter observes the response, it compares status, headers, and body against OpenAPI. Depending on the validator and version, configure file resolution, base path, formats, security, and supported extensions.

Key points:

- Run requests against the real application in tests.
- Give the validator the exact OpenAPI baseline to enforce.
- Send requests representative of each operation.
- Failure reports must identify the operation and the drifting JSONPath/header/status.

Simply instantiating `OpenApiValidationFilter` without attaching it to the request chain performs no runtime validation. Simply parsing OpenAPI YAML does not check the application either.

## 10. Checking Requests Received by the Application

Drift can also occur on the request side: a client sends a request per the specification, yet the Spring application accepts or rejects it incorrectly.

For example, OpenAPI requires `quantity` to be an integer `>= 1`:

~~~yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        type: object
        required: [sku, quantity]
        properties:
          sku:
            type: string
          quantity:
            type: integer
            minimum: 1
~~~

Runtime may accept `quantity=0`, coerce `quantity="2"`, fail to return `400` when `sku` is missing, or return `500` on malformed JSON instead of the published error response.

To detect this, send both valid and invalid requests across the HTTP boundary. Check statuses, error schemas, and side effects. An invalid request must not create a reservation before returning `400`.

Example DTO:

~~~java
public record ReservationRequest(
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}
~~~

The controller must trigger validation, typically via `@Valid`:

~~~java
@PostMapping("/api/reservations")
ResponseEntity<ReservationResponse> create(
        @Valid @RequestBody ReservationRequest request) {
    return ResponseEntity.status(HttpStatus.CREATED)
        .body(service.create(request));
}
~~~

If `@Valid` is omitted or an exception handler returns the wrong error schema, runtime can drift from OpenAPI even when DTO annotations look complete.

## 11. Classifying Status and Header Mismatches

Example OpenAPI:

~~~yaml
responses:
  '201':
    description: Reservation created
    headers:
      Location:
        schema:
          type: string
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ReservationResponse'
  '409':
    description: Insufficient stock
~~~

Runtime returns `201` without `Location`. That is drift if `Location` is a committed header that consumers use to access the new resource.

Checks to run:

- Exact status code;
- Compatible `Content-Type`;
- `Location`/`ETag`/`Cache-Control` if specified;
- Header casing should not be treated as a difference since HTTP header names are case-insensitive;
- Header values must be compared with appropriate semantics;
- Do not lock down headers injected by proxies or servers if consumers do not depend on them.

For example, OpenAPI declares `application/json`, yet runtime returns `application/problem+json`. Both media types represent JSON, yet they are not automatically contract-equivalent. Consumer converters may accept both or only one; the baseline must be explicit.

## 12. Schema Drift in Objects and Arrays

Suppose OpenAPI declares:

~~~yaml
StockResponse:
  type: object
  required: [sku, available]
  properties:
    sku:
      type: string
    available:
      type: integer
    warehouse:
      type: object
      required: [id]
      properties:
        id:
          type: string
~~~

Runtime returns:

~~~json
{
  "sku": "SKU-123",
  "available": "7",
  "warehouse": {
    "warehouseId": "WH-01"
  }
}
~~~

There are two mismatches:

1. `available` is a string instead of an integer;
2. `warehouse.id` became `warehouse.warehouseId`.

If consumers expect `Integer available` and `warehouse.id`, deserialization or logic fails. The JSON is syntactically valid, yet fails schema conformance.

### Specific Cases to Check

- Missing required field;
- Renamed field;
- Type change between integer/number/string/boolean;
- Object changed to array or vice versa;
- Array element shape change;
- New enum value;
- Numeric range widened or narrowed;
- Pattern/format no longer satisfied;
- Nested property turning `null`/missing;
- Additional properties added or forbidden.

Do not assume adding a field is always non-breaking. Consumers with strict deserialization, generated DTOs, or schema validation may reject unknown fields.

## 13. Required, Nullable, and Optional Are Not Synonymous

In OpenAPI 3.0, `required` is a property of the object schema, while `nullable` may be set on a schema property. OpenAPI 3.1 uses different JSON Schema semantics, so read the exact document version.

For example:

~~~yaml
type: object
required:
  - sku
properties:
  sku:
    type: string
  note:
    type: string
    nullable: true
~~~

In OpenAPI 3.0:

- `sku` must be present;
- `note` is not in `required`, so it may be absent;
- if `note` is present, `nullable: true` allows JSON `null`.

The following response shapes differ:

~~~json
{"sku":"SKU-123"}
~~~

~~~json
{"sku":"SKU-123","note":null}
~~~

~~~json
{"sku":"SKU-123","note":""}
~~~

If runtime returns `note: null` while the spec allows omitting the field, the response may still conform. If the spec requires `note` to always be present and nullable, omitting it is drift. If consumers distinguish all three forms, contract tests must cover them.

## 14. Enum and Format Drift

OpenAPI:

~~~yaml
status:
  type: string
  enum: [PENDING, CONFIRMED, CANCELLED]
~~~

Runtime begins returning `PARTIALLY_FULFILLED`. This is schema drift even though the field remains a string.

Risk depends on the consumer:

- Strict Java enum deserialization may throw an exception;
- A consumer with an `UNKNOWN` fallback may handle it;
- A UI may lack a label for the new status;
- A downstream state machine may not know the new transition.

Similarly for formats:

- OpenAPI specifies `date-time`, yet runtime returns a string without a timezone;
- `uuid` format, yet runtime returns a short code;
- `email` format, yet runtime returns arbitrary text.

Validators may not enforce all semantic formats uniformly across versions. If format matters to consumers, add explicit assertions or parser/business tests.

## 15. Error Response Drift

APIs typically have more error responses than success responses. If OpenAPI only describes `200`, drift detection cannot tell whether runtime `400`/`401`/`403`/`404`/`409`/`422`/`500` responses conform.

An error schema:

~~~yaml
ErrorResponse:
  type: object
  required: [code, message]
  properties:
    code:
      type: string
    message:
      type: string
    details:
      type: array
      items:
        type: object
        required: [field, reason]
        properties:
          field:
            type: string
          reason:
            type: string
~~~

If runtime returns:

~~~json
{
  "errorCode": "STOCK_NOT_FOUND",
  "detail": "No stock"
}
~~~

the schema drifts. Consumers reading `code`/`message` will break.

Spring Boot can use `@RestControllerAdvice` to standardize error responses. However, annotations and DTOs are not enough; invoke the endpoint to verify real exception mapping.

Include tests for validation errors, resource not found, authentication/authorization, conflict/business rule violations, downstream unavailable if the API publishes `503`, and unexpected errors per public error envelope policy.

Do not expose stack traces or internal exception messages as part of a public contract.

## 16. Security Drift Is a Distinct Category

OpenAPI may declare:

~~~yaml
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
~~~

Yet the runtime endpoint accidentally allows anonymous access due to a misconfigured security matcher. The response schema remains valid; this is security behavior drift.

Check at least:

| Request | Expectation |
| --- | --- |
| No token | `401` |
| Valid token lacking role | `403` |
| Valid token with sufficient role | `200` |
| Invalid/expired token | `401` |

An OpenAPI security requirement is a declaration; it does not configure Spring Security. Integration tests must execute through the real security filter chain rather than calling controller methods directly.

Do not use production tokens or real credentials in test fixtures. Use dedicated synthetic test identities/keys and store secrets in the CI secret store.

## 17. Runtime Traffic: Observe Without Over-Generalizing

Captured traffic from staging or production can surface responses that test suites did not cover. For example, logs or traces show an endpoint returning `206 Partial Content` while OpenAPI only declares `200`.

However, observed traffic has limitations:

- It only reflects requests that happened to occur;
- It may be sampled;
- Headers/bodies may have been modified by a gateway;
- It may contain personal data or secrets;
- An anomalous response caused by a transient error is not necessarily a contract;
- Unobserved branches are not proven unsupported.

Therefore, traffic analysis should serve as a source of **drift candidates**, which are then reproduced safely with test fixtures and confirmed with the API owner.

### Separating Observation Points

~~~text
Consumer
   |
   v
Gateway / ingress
   |
   v
Spring application
   |
   v
Downstream services
~~~

If a captured response is taken at the gateway, headers or bodies may have been rewritten. To determine whether drift belongs to the application or gateway, compare at the appropriate boundary and record the capture location.

## 18. Normalizing Traffic Before Diffing

Do not naively diff raw HTTP bytes. The following differences usually carry no contract meaning:

- Header ordering;
- JSON object key ordering;
- Whitespace/formatting;
- Random request IDs or trace IDs;
- Runtime timestamps;
- Newly generated UUIDs;
- Proxy hop-by-hop headers;
- Compression;
- Header casing.

Controlled normalization:

1. Parse statuses and headers according to HTTP semantics.
2. Parse JSON into a data tree before comparing schemas.
3. Ignore or mask dynamic fields only when they are not contract-significant.
4. Preserve fields consumers rely on.
5. Do not ignore all unknown fields if schema policy requires detecting field additions.
6. Document normalization rules so they do not hide drift.

For instance, stripping all headers before comparison hides drift in `Content-Type`, `Location`, or `ETag`. Masking must follow a justified allowlist rather than erasing every difference.

## 19. Using Pact to Detect Consumer-Driven Drift

Pact describes interactions required by a specific consumer. Consumer tests produce Pact artifacts; provider verification runs the provider implementation against those interactions and publishes results.

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockInteraction(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 has stock")
        .uponReceiving("Checkout queries stock")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7))
        .toPact();
}
~~~

If the provider renames `available` to `quantityAvailable`, provider verification catches the mismatch when the Pact requires `available`.

Pact does not replace OpenAPI:

- Pact checks the needs of specific consumers;
- OpenAPI describes the broader API, including published operations and responses;
- A Pact interaction does not cover every API response branch;
- A provider can pass all existing Pacts yet still drift on endpoints lacking consumer Pacts.

This is why combining OpenAPI conformance with consumer-driven contract tests is typically more valuable than using only one.

## 20. Using Spring Cloud Contract to Verify Provider Behavior

SCC contracts can define HTTP requests/responses and generate provider-side tests. Example:

~~~groovy
Contract.make {
    name "getStockWhenSkuExists"
    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7
        )
    }
}
~~~

When the generated test runs against the provider, it can detect a runtime status other than `200`, an incorrect `Content-Type`, missing/renamed/wrong-type JSON fields, or values/matchers that fail to match.

SCC and OpenAPI can coexist, but require a clear ownership process. If OpenAPI is the public API baseline and SCC provides consumer/provider executable interactions, avoid maintaining two conflicting descriptions without a synchronization step.

## 21. Using an OpenAPI Validator Alongside Spring Integration Tests

A test suite can be organized by operation:

~~~text
InventoryOpenApiRuntimeTest
  - GET /api/stocks/{sku} -> 200
  - GET /api/stocks/{sku} -> 404
  - POST /api/reservations -> 201
  - POST /api/reservations -> 400
  - POST /api/reservations -> 409
~~~

Each test:

1. Prepares deterministic fixtures/state.
2. Starts the Spring application or uses an appropriate test environment.
3. Sends an HTTP request over the network/client.
4. Attaches an OpenAPI validation filter or validates the response using a schema validator.
5. Asserts specific business behavior.
6. Resets fixtures.

The schema validator answers "does the response match the document?". Business assertions answer "did the application handle this case correctly?". Both are needed; a schema-valid response can still carry wrong business values.

## 22. Comparing OpenAPI Versions and Runtime Builds

A pipeline can maintain two artifacts:

~~~text
published/openapi-1.4.0.yaml
current-build/openapi.yaml
current-build/application
~~~

Comparisons:

| Comparison | What it detects |
| --- | --- |
| Published spec vs. current generated spec | New code annotations/spec changed relative to release. |
| Current spec vs. current runtime | Application conforms to the spec built alongside it. |
| Published spec vs. current runtime | New application preserves previously published behavior. |
| Consumer Pact vs. current runtime | New provider preserves interactions consumers actively use. |

Do not compare only the current generated spec against current runtime while ignoring the published baseline: code and spec can both change inconsistently in the same pull request, letting internal checks pass while breaking older consumers.

## 23. Classifying Drift: Application Bug, Spec Bug, or Intentional Change

When a validator reports a mismatch, do not automatically edit the spec to match runtime. Classify first:

### Runtime Violates Published Contract

For example, the spec requires `404` while runtime returns `200`. If the old behavior is supported and consumers depend on it, fix the application to conform to the contract.

### Spec Lags Behind Approved Behavior

For example, an optional field addition was approved and consumers migrated, yet OpenAPI was not updated. Update the spec, version, and release notes.

### Intentional Breaking Behavior Change

For example, changing a path or removing a required field. This requires versioning/migration, parallel support, or release coordination; do not simply edit the spec and treat drift as resolved.

### Environment or Test Setup Difference

For example, a staging gateway adds a prefix, a fixture lacks a record, a feature flag differs, or the test calls the wrong application version. Fix the environment/fixture and rerun before modifying any contract.

| Evidence | Appropriate action |
| --- | --- |
| Old contract is supported, runtime violates it | Fix runtime or roll back the change. |
| New behavior is approved, spec is outdated | Update spec and release a version. |
| Planned breaking change | Execute migration/version strategy. |
| Unrepresentative runtime sample | Reproduce request and inspect environment. |
| Validator lacks support for a schema feature | Add secondary validator/explicit assertions and document the limit. |

## 24. OpenAPI Diff Is Not Enough to Prove Backward Compatibility

Suppose OpenAPI v1 and v2 are identical, yet application v2 changes behavior under a feature flag or data state. Spec-to-spec diff sees no difference. Runtime can still return a different response.

Conversely, OpenAPI v2 adds an optional field that runtime does not yet emit. If consumers do not require the field, there may be no breaking behavior yet; however, if the spec says the server always returns it, that is a mismatch.

Compatibility requires examining schema changes, HTTP semantics, consumer usage, runtime configuration, data state, security behavior, and supported versions.

OpenAPI diff is a useful gate for document changes, not final proof of runtime conformance.

## 25. False Positives and False Negatives

### False Positives

The validator reports drift, yet the difference does not break the contract:

- Different JSON key order;
- Dynamic timestamp differing from example;
- Gateway adding a trace header that does not affect consumers;
- Spec format not supported by the validator;
- Runtime response containing an allowed extension field.

### False Negatives

The validator reports nothing, yet drift exists:

- Test suite never calls the modified endpoint;
- Tests check only `200`, skipping `404`/`409`;
- Overly loose matchers;
- Ignoring all unknown fields;
- Checking only spec vs. spec;
- Tests mock controllers/services instead of hitting the HTTP boundary;
- Observing only a single tenant/role/feature flag.

Reduce false positives with controlled normalization and reviewed exceptions. Reduce false negatives with scenario coverage, deliberate matchers, and combining runtime conformance with consumer contracts.

## 26. Dynamic Data and Matching Rules

A response containing a timestamp, ID, or computed value:

~~~json
{
  "reservationId": "res-unique-83921",
  "createdAt": "2026-12-12T10:30:01.492Z",
  "status": "CREATED"
}
~~~

If the spec only requires `reservationId` to be a string and `createdAt` to be `date-time`, do not exact-match a specific literal value. Use schema formats/types or suitable Pact/SCC matchers.

However, do not mask dynamic fields indiscriminately. If the consumer uses `reservationId` to call `GET /reservations/{id}`, the presence and format of the ID are critical parts of the contract. If `createdAt` must use UTC timezone by policy, checking only string type is too loose.

Classify every field: exact value, type, format/pattern, range, required/optional/nullability, business invariant, or out-of-contract.

Schema validators typically handle structural categories; business invariants may need extra assertions.

## 27. Actionable Error Reporting

A useful drift report:

~~~text
Operation: GET /api/stocks/{sku}
Application version: 7.3.0+commit.1d80f4a
OpenAPI version: 7.2.1
Scenario: existing SKU

Mismatch:
  JSONPath: $.available
  Expected: integer, required
  Actual: missing

Additional observation:
  JSONPath: $.quantityAvailable
  Actual: integer

Likely change:
  Response field was renamed without updating the published contract.
~~~

Reports should state the operation/method/path, scenario and inputs, application/spec versions, actual status and headers, JSONPath or schema location, expected vs. actual, traceable test/trace ID, runtime source, and environment.

Do not include full sensitive payloads in default logs. Mask PII, tokens, payment data, and secret fields before persisting artifacts.

## 28. Multi-Layered CI/CD Gates

A pipeline can be organized as:

~~~mermaid
flowchart TD
    A["Lint + validate OpenAPI"] --> B["Diff spec against published baseline"]
    B --> C["Build Spring application"]
    C --> D["Run HTTP integration scenarios"]
    D --> E["Validate runtime request/response against OpenAPI"]
    E --> F["Run Pact provider verification"]
    F --> G["Run SCC provider contract tests"]
    G --> H["Publish reports and versioned artifacts"]
    H --> I["Compatibility/deployment decision"]
~~~

Not every project needs both Pact and SCC on the same boundary. Choose tools based on ownership and existing workflow, while retaining a way to check runtime against the published specification.

### Gates Should Have Severity Levels

| Gate | Example | Action on failure |
| --- | --- | --- |
| Static spec | Invalid OpenAPI | Block merge |
| Spec diff | Unmigrated breaking change | Block merge or require approval |
| Runtime conformance | Response fails schema/status | Block merge |
| Consumer Pact | Provider fails consumer needs | Block release/deploy |
| SCC provider tests | Provider fails contract | Block build |
| Runtime observation | New traffic missing from spec | Open finding for review; do not auto-edit |

Do not apply a single pass/fail threshold to every finding. Security drift may demand an immediate block; unconfirmed anomalous telemetry may need investigation first.

## 29. Monorepos and Multiple Consumer Versions

In a monorepo, a provider and consumer may change in the same commit. Tests against the new code of both may pass yet fail to prove the provider remains compatible with already-deployed consumers.

For example:

~~~text
checkout-service v4.8 deployed
checkout-service v4.9 current branch
inventory-service v7.3 current branch
~~~

Provider v7.3 must stay compatible with checkout v4.8 if v4.8 is still supported. Running only checkout v4.9 against inventory v7.3 is not enough.

Combine Pact Broker selectors to fetch deployed/released consumer versions, pinned SCC contract/stub versions, the published OpenAPI baseline, provider runtime integration tests, and deployment metadata to track active versions.

Never let a new branch overwrite evidence for older versions or use a `latest` tag in place of immutable versions.

## 30. Safely Detecting Drift via Runtime Traffic

When using traffic capture/proxies/observability:

1. Select the observation boundary: ingress, gateway, or application.
2. Mask authorization, cookies, personal data, payment details, and secrets.
3. Normalize dynamic JSON/header values per policy.
4. Compare against the exact OpenAPI version in effect.
5. Group mismatches by operation and schema path.
6. Exclude errors caused by environment or transient dependencies.
7. Build a reproducer using synthetic fixtures.
8. Turn confirmed drift into integration/contract tests.

Captured production traffic must never automatically become fixtures containing real data. Retained data must follow organizational security and retention policies.

### Do Not Treat All Traffic as an Absolute Oracle

Live traffic can include truncated requests, retries, health checks, malformed probes, or unsupported legacy client versions. Classify traffic sources and client versions before turning a mismatch into a defect.

## 31. Distinguishing Drift from Undocumented Behavior

An API may exhibit runtime behavior not mentioned in the spec:

- Extra headers added by a gateway;
- Error responses from a reverse proxy;
- Debug endpoints enabled only in the local profile;
- Internal fields emitted by a serializer;
- Legacy endpoints not officially supported.

Do not automatically add everything runtime returns into OpenAPI. Ask whether the behavior is intentionally supported, which consumers are allowed to rely on it, whether it belongs to the public API boundary, whether it has security/privacy implications, and what version/lifecycle applies to it.

If the behavior is unsupported, remove or restrict access to it. If it is a public commitment, update the specification and tests.

## 32. End-to-End Example: Detecting a Renamed Response Field

OpenAPI baseline:

~~~yaml
StockResponse:
  type: object
  required: [sku, available]
  properties:
    sku:
      type: string
    available:
      type: integer
~~~

Controller returns DTO:

~~~java
public record StockResponse(
    String sku,
    Integer quantityAvailable
) {}
~~~

Runtime JSON:

~~~json
{
  "sku": "SKU-123",
  "quantityAvailable": 7
}
~~~

Detection workflow:

1. Integration test calls `GET /api/stocks/SKU-123` over HTTP.
2. Validator uses OpenAPI baseline `1.4.0`.
3. Validation reports `$.available` is required but missing.
4. Report highlights `$.quantityAvailable` as an extra field.
5. Team identifies this as an unplanned rename.
6. Fix the DTO/serialization to return `available`, or implement a versioned migration if the rename is intentional.
7. Re-run OpenAPI validation, Pact provider verification, and SCC provider tests.
8. Publish corresponding application and spec versions.

If existing consumers read `available`, editing the spec to rename it to `quantityAvailable` only aligns documentation with runtime while still breaking consumers. Decisions must follow compatibility and release policies.

## 33. Example Drift in Status and Error Schema

OpenAPI:

~~~yaml
responses:
  '404':
    description: Stock not found
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
~~~

Runtime controller returns:

~~~java
return ResponseEntity.ok(
    new ErrorResponse("STOCK_NOT_FOUND", "Stock item does not exist")
);
~~~

HTTP status `200` causes consumers checking only status to treat the request as successful and misprocess the body. Contract validation must check both status and schema; asserting only body fields is insufficient.

The proper fix depends on public API policy:

~~~java
return ResponseEntity.status(HttpStatus.NOT_FOUND)
    .body(new ErrorResponse(
        "STOCK_NOT_FOUND",
        "Stock item does not exist"
    ));
~~~

Then tests must send a request with a nonexistent SKU and assert `404` alongside the error body. Do not test only a helper method that builds `ErrorResponse`.

## 34. Drift Handling Strategy by Severity

| Severity | Example | Action |
| --- | --- | --- |
| Critical/security | Endpoint drops authentication relative to spec | Block deploy, investigate immediately. |
| Breaking contract | Removed required field, changed status/path | Block release or require migration/versioning. |
| Consumer-specific | Provider changed a field used by a consumer Pact | Provider verification fails; fix or coordinate release. |
| Stale spec | Approved new runtime with outdated OpenAPI | Update spec, changelog, and version. |
| Non-breaking extension | Added optional field ignored by consumers | Review compatibility and update baseline. |
| Environment-only | Staging gateway adds a prefix | Fix config/validator target; do not rush API contract edits. |
| Unconfirmed traffic | Strange response from a sample | Create finding, reproduce, then classify. |

Never blindly fix drift by updating OpenAPI to match every runtime response. Doing so can legitimize bugs or expose unintended behavior as public API.

## 35. Hands-On Exercise with Answers

An OpenAPI baseline describes:

~~~yaml
GET /api/reservations/{id}
200:
  application/json:
    required: [id, status, items]
    properties:
      id: string
      status: enum [PENDING, CONFIRMED]
      items: array
404:
  application/json:
    required: [code, message]
~~~

Observed runtime:

~~~json
HTTP 200
{
  "id": "RES-1001",
  "status": "PROCESSING",
  "items": null,
  "createdBy": "checkout-service"
}
~~~

### Task A — Find Mismatches

- `status` `PROCESSING` is not in the enum;
- `items` is `null` while the schema specifies only `array`;
- `createdBy` is an extra field not in the schema;
- response status `200` matches the operation, but the body fails the schema.

### Task B — Classify

Ask the owner:

- Is `PROCESSING` a new supported public status?
- Can `items` be `null` or must it be `[]`?
- Is `createdBy` a public field consumers are allowed to rely on?
- Are any strict consumer parsers affected by the new field?

### Task C — Propose Remediation

If `PROCESSING` is a new status, update the enum and consumer handling before release. If `items` is always a collection, fix the serializer/provider to return `[]` when empty. Add `createdBy` to the spec only if it is an intentional commitment.

### Task D — Design Tests

1. Test `PENDING` response with empty `items`.
2. Test `CONFIRMED` response with items.
3. Test `404` with `ErrorResponse`.
4. Test `PROCESSING` if that state is supported.
5. Run runtime validation and provider contract tests.

### Self-Check Questions

1. Does a valid OpenAPI file prove runtime conformance?
2. Does an OpenAPI diff between two versions directly test the running application?
3. Why must you call through the HTTP boundary to detect serialization/security drift?
4. Is adding a new runtime field always non-breaking?
5. Can captured traffic serve as the sole source of truth?
6. If an old spec and new runtime both change in one pull request, which baseline is needed to check older consumers?

**Answers:** (1) No. (2) No, that is spec-to-spec. (3) Because routing, filters, serialization, and exception handling live at the boundary. (4) No, strict consumers can reject it. (5) No; traffic can be sampled, unrepresentative, or contain buggy behavior. (6) The published spec and still-supported consumer contracts/versions.

## 36. Spec/Runtime Drift Detection Checklist

- [ ] Clearly select the OpenAPI/schema baseline and version.
- [ ] Identify the running application build/version.
- [ ] Record environment, profile, feature flags, and security context.
- [ ] Test accurate method/path/query/header/body.
- [ ] Cover key success and error statuses.
- [ ] Validate status, content type, and committed headers.
- [ ] Validate required fields, types, enums, formats, and constraints.
- [ ] Check nested objects/arrays and optional/null/missing states.
- [ ] Check security requirements through the real filter chain.
- [ ] Execute across the HTTP boundary rather than calling service methods directly.
- [ ] Use stable fixtures and reset data.
- [ ] Distinguish spec lint, spec diff, and runtime conformance.
- [ ] Combine Pact/SCC when consumer interactions need protection.
- [ ] Do not treat passing one consumer Pact as proof the entire OpenAPI spec is valid.
- [ ] Do not treat captured traffic as the complete set of supported behaviors.
- [ ] Normalize dynamic values deliberately.
- [ ] Do not mask critical headers or fields.
- [ ] Report mismatches by operation, JSONPath, expected/actual, and version.
- [ ] Classify drift before editing code or specs.
- [ ] Maintain a migration/version strategy for breaking changes.
- [ ] Verify deployed/released consumer versions.
- [ ] Keep secrets/PII out of logs and reports.
- [ ] Put runtime conformance into CI with a clear failure policy.
- [ ] Store test evidence traceable to build and spec.

## 37. Summary

**Drift is reliably detected only by comparing a deliberate baseline against runtime behavior triggered by representative requests.** OpenAPI describes the broad API; Pact protects interactions consumers need; Spring Cloud Contract generates provider tests/stubs from contracts; integration tests and schema validators inspect what the application actually returns.

~~~text
Published API specification
        |
        v
Build Spring application
        |
        v
Run representative HTTP scenarios
        |
        v
Capture status + headers + body
        |
        v
Validate against OpenAPI baseline
        |
        +--> Pact provider verification
        |
        +--> SCC provider contract tests
        |
        v
Classify drift: app / spec / environment / planned change
        |
        v
Fix, version, migrate and publish evidence
~~~

Three principles to remember:

1. **Do not confuse spec validation with runtime validation.** A valid OpenAPI file does not prove the application conforms.
2. **Do not edit specifications just to hide runtime bugs.** Determine which behaviors are committed and which consumers depend on them.
3. **Use multiple deliberate sources of evidence.** OpenAPI conformance, Pact/SCC, and traffic observations complement each other, each with its own limits.

By integrating drift detection into integration tests and CI/CD, Java/Spring teams can detect bad responses/statuses/headers/schemas early, preserve compatibility across consumer/provider versions, and evolve APIs under control.

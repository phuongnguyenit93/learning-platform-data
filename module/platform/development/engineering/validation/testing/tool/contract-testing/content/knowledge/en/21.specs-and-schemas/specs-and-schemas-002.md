# Validating Actual Requests and Responses Against Specifications

An API having a valid OpenAPI document does not mean the running implementation conforms to that specification. The OpenAPI file may describe the endpoint accurately while the controller still returns the wrong status; the client may omit a required header; a JSON serializer may turn a number into a string; or a gateway may rewrite a path or strip query parameters. Therefore, specification validation must observe the **actual requests and responses transmitted across the HTTP boundary**, and compare them against the published rules.

In Java/Spring, you can combine OpenAPI, JSON Schema, Spring Cloud Contract (SCC), Pact, and HTTP test tools to accomplish this. Each tool answers a different question: schema validation checks whether messages have the right structure and constraints; contract tests check whether interactions a consumer needs are satisfied by the provider; and integration tests check whether real components collaborate properly in a specific environment.

This lesson belongs to the **Specs and Schemas** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. The module covers practical contract testing automation in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, data isolation, version management, and CI/CD. This lesson focuses on turning specifications into executable checks against real HTTP messages and storing version-linked evidence.

**Objectives:** accurately read request/response requirements from OpenAPI; validate method, URL, headers, query, body, status, and response schemas; distinguish serialization bugs from business mismatches; execute checks at the consumer/provider boundary; manage the limits of schema validation; and integrate results into CI/CD.

## 1. Specifications Are the Source of Rules; Traffic Is the Data to Check

OpenAPI describes an API at the communication level: paths, operations, parameters, request bodies, responses, schemas, security schemes, and content types. JSON Schema describes data structure and JSON constraints. Together they can define rules such as:

- The request body must contain a string `sku` field.
- `quantity` is an integer between 1 and 100.
- The `Content-Type` header must indicate JSON.
- A successful response has status `201` and a JSON media type.
- The response body contains `quoteId`, `amount`, and `currency`.
- Fields may be optional, nullable, or carry patterns, enums, or length limits.

However, a specification is only a **description of expectations**. To know whether an implementation conforms, you must capture messages from an actual execution and validate those messages.

```mermaid
flowchart LR
    S[OpenAPI / JSON Schema] --> R[Rules for request and response]
    T[Actual HTTP exchange] --> Q[Capture request and response]
    R --> V[Validator]
    Q --> V
    V --> D{Conforms?}
    D -->|Yes| P[Schema conformance evidence]
    D -->|No| F[Violation report]
    P --> C[Contract / release evidence]
```

A passing validator result proves that the message falls within the scope of the checked schemas. It does not by itself prove that the provider has correct business behavior, that all consumers are compatible, or that the version has been deployed safely.

## 2. Distinguishing OpenAPI, JSON Schema, and Contract Testing

| Component | Question answered | Example |
|---|---|---|
| OpenAPI | Which operations, parameters, requests/responses, and security requirements does the API have? | `POST /v1/quotes` returns 201 |
| JSON Schema | Does the JSON instance have the right types, required fields, and constraints? | `quantity` is an integer from 1 to 100 |
| Consumer contract test | Which interactions does the consumer actually send and what response does it need? | Checkout sends SKU-42, reads amount |
| Provider verification | Does the provider implementation satisfy those interactions/expectations? | Pricing returns the right status and body |
| Integration test | How do components in a test environment collaborate? | Gateway, auth, database, and service work together |

OpenAPI can include JSON Schemas for request/response models, but the two concepts are not identical. OpenAPI also describes operations, parameters, responses, security, and media types. Contract testing typically focuses on the set of interactions a consumer actually uses, which may be narrower than the entire schema.

### 2.1. Why Check Both Directions?

If you only validate requests, you may confirm that the client sends the right body without knowing whether the provider returns the wrong response. If you only validate responses, you may miss a client sending the wrong query or header that the server happens to accept with a `200`.

In a single exchange, you should inspect:

1. Request method/path/query/header/body.
2. Response status/header/body.
3. Correlation between the invoked operation and the actual response.
4. Versions of the spec and application build.
5. Whether the validator/report actually ran against the target traffic.

## 3. Example API and OpenAPI Contract

Suppose `checkout-service` calls `pricing-service` to create a quote. The OpenAPI operation should describe the request and response concretely.

```yaml
openapi: 3.1.0
info:
  title: Pricing API
  version: 1.0.0
paths:
  /v1/quotes:
    post:
      operationId: createQuote
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
                - sku
                - quantity
              properties:
                sku:
                  type: string
                  minLength: 1
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 100
      responses:
        "201":
          description: Quote created
          content:
            application/json:
              schema:
                type: object
                required:
                  - quoteId
                  - amount
                  - currency
                properties:
                  quoteId:
                    type: string
                    format: uuid
                  amount:
                    type: integer
                    minimum: 0
                  currency:
                    type: string
                    pattern: "^[A-Z]{3}$"
        "400":
          description: Invalid request
```

This is a condensed fragment. A real API needs servers, security, headers, error schemas, examples, reusable components, and agreed response codes. OpenAPI 3.1 is based on modern JSON Schema; OpenAPI 3.0 differs on `nullable` and schema keywords, so the validator must support the right dialect.

### 3.1. Specifications Must Reflect Consumer-Visible Behavior

If a consumer needs to distinguish `400` from `404`, do not lump them under a generic "4xx error". If `amount` is serialized as an integer, do not declare it broadly as `number` and ignore scale/precision that the client depends on. If a tenant header is mandatory, declare it properly under `parameters` or `securitySchemes`.

An overly loose specification lets broken responses slip through; an overly strict one can lock the provider into internal fields consumers do not need. Strictness must follow behavior and compatibility policy.

## 4. Where to Capture Actual Requests and Responses?

| Capture point | What is observed | Limitations |
|---|---|---|
| Consumer HTTP client test | Requests built by the client and responses received from a mock/stub/provider | Mock servers do not prove the real provider |
| Provider integration test | Requests sent to the provider and responses returned by the provider | Covers only the test environment/state |
| API gateway test | Messages before or after the gateway depending on capture point | Must specify which side of the gateway is captured |
| End-to-end test | Exchanges across multiple real components in a test environment | Hard to isolate, slow, hard to pinpoint defects |
| Production traffic sampling | Messages that ran in production | Requires privacy/security controls and redaction |

For contract testing, consumer client tests and provider verification are usually prioritized. Consumer tests catch request serialization bugs; provider verification catches response implementation bugs. Gateway and E2E tests supplement when routing, auth, or transformations lie outside unit-level contract tests.

### 4.1. Capture Must Happen at the Right Boundary

If a test captures a Java object before Jackson serializes it, you are only checking DTO state, not actual JSON bytes or headers. If you use MockMvc, you observe HTTP requests/responses inside a mock servlet environment. If you use a random-port server, requests traverse the embedded server's network stack. The level of realism differs; reports should state the test mode.

For consumer adapters, invoke the production client (`RestClient`, `WebClient`, or Feign) and capture requests at the HTTP boundary. For providers, send requests through the real endpoints of the Spring application and inspect raw status, headers, and response body.

## 5. Checking Request Line, Path, and Method

The method and path identify the operation. A request with a valid JSON body sent as `PUT` instead of `POST` still fails to conform to the specification.

Common errors include:

- Wrong HTTP method.
- Missing or extra path segments.
- Wrong version prefix such as `/v1` instead of `/v2`.
- Unencoded path parameters.
- Trailing slash mismatch against routing rules.
- Calling the wrong base URL or service discovery target.

Example sending a request with RestAssured:

```java
given()
    .baseUri(pricingBaseUrl)
    .contentType(ContentType.JSON)
    .body(new CreateQuoteRequest("SKU-42", 2))
.when()
    .post("/v1/quotes")
.then()
    .statusCode(201);
```

This snippet illustrates sending a request, but if the goal is checking a production adapter, call the adapter's method instead of constructing the request manually in the test. Then capture the emitted request or attach a validator filter at the client boundary.

### 5.1. Operation Resolution

The validator must know which OpenAPI operation corresponds to a request. It typically relies on the method and path template, such as `/v1/items/{itemId}`. If the actual path is `/v1/items/A%2FB`, the validator must match using proper URL semantics rather than mutating the URI before resolving the operation.

When two paths could match ambiguously, fix the spec/path design or configure the resolver explicitly. Do not select an operation by test case name while ignoring the actual path.

## 6. Checking Query Parameters and Encoding

A specification can declare required, optional, enum, formatted, and serialized query parameters. Cases to check:

- Missing parameter.
- Empty value versus omitted parameter.
- Repeated parameter keys.
- Spaces, Unicode, plus signs, and percent signs.
- Arrays serialized as repeated keys versus comma-separated values.
- Booleans/numbers serialized as text according to convention.

For example:

```http
GET /v1/items?tag=clearance&tag=fragile&page=2
```

If the contract specifies `tag` as an array serialized via repeated parameters, the client must send two keys. `tag=clearance,fragile` may not be equivalent.

### 6.1. Do Not Validate Queries Just by Inspecting the DTO

A DTO containing `List<String> tags` does not prove the HTTP serializer built the right query string. Capture the actual URI, check encoding, and compare against OpenAPI parameter serialization rules.

## 7. Checking Headers and Content Negotiation

Headers can directly affect an operation:

- `Content-Type` describes the request body format.
- `Accept` describes response media types the consumer accepts.
- `Authorization`/cookies carry security credentials.
- Correlation ID, tenant ID, or idempotency keys may be contract-relevant headers.
- Header versioning may select a different representation.

For example, a client sends JSON without `Content-Type`; the provider may return `415`. Or `Accept: application/xml` causes the provider to return a representation the consumer cannot parse.

Do not include every transport or internal header in the contract. Constrain only headers meaningful to the consumer or API policy. Avoid recording real tokens in test reports and payload captures.

### 7.1. Header Names and Value Comparison

HTTP header names are case-insensitive, while value semantics depend on the header. Validators must follow HTTP rules rather than comparing raw header maps as arbitrary strings. For `Content-Type`, parameters like `charset` may be present; tests should define the required level of precision.

## 8. Checking the Request Body Against the Schema

For JSON requests, a validator can check:

- Valid JSON syntax.
- Correct object/array structure.
- Presence of required fields.
- Correct types: `string`, `integer`, `number`, `boolean`, `array`, `object`.
- Enums, patterns, min/max, lengths, and formats.
- Nested objects and array items.
- Additional properties per policy.

Valid request:

```json
{
  "sku": "SKU-42",
  "quantity": 2
}
```

Invalid requests that should be tested:

```json
{
  "sku": "SKU-42",
  "quantity": "2"
}
```

```json
{
  "sku": "SKU-42",
  "quantity": 0
}
```

```json
{
  "sku": "SKU-42"
}
```

These three cases respectively violate type, violate `minimum`, and omit a required field. The specification may require the provider to return `400` with a specific error schema; confirming that the validator flags the request as invalid does not prove the provider's error response is also right.

### 8.1. Required vs. Nullable vs. Empty

Three states must be distinguished:

- Field absent.
- Field present with value `null`.
- Field present with an empty value such as `""`, `[]`, or `{}`.

In JSON Schema, `required` only mandates that the property be present. To forbid `null`, the type/schema must disallow `null`. To forbid empty strings, add `minLength`. To forbid empty arrays, add `minItems`. Do not infer these constraints from `required`.

## 9. Checking Response Status and Headers

Response validation must start with the status code, because the same body under different statuses can carry different semantics:

- `200`: successful request with response representation.
- `201`: resource created; may include `Location`.
- `202`: accepted for asynchronous processing, not yet completed.
- `204`: succeeded with no response body.
- `400`: invalid request.
- `401`/`403`: authentication/authorization.
- `404`: resource not found.
- `409`: state conflict.
- `422`: well-formed data that cannot be processed per rules.
- `429`: rate limited.
- `5xx`: server-side error.

This list only gives common HTTP examples; the API contract must choose statuses matching operation semantics. Do not validate a `201` body if the operation actually returns `204`, and do not allow any `2xx` if the consumer distinguishes `201` from `202`.

Response headers can also be part of the contract: `Content-Type`, `Location`, `ETag`, `Cache-Control`, `Retry-After`, or correlation IDs. Check the headers consumers actually rely on and those mandated by API policy.

## 10. Checking Response Bodies and Nested Schemas

Example response:

```json
{
  "quoteId": "9d7f0c2e-3a2b-4f1c-8d5e-1a2b3c4d5e6f",
  "amount": 250000,
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-42",
      "quantity": 2
    }
  ]
}
```

The schema can require:

- `quoteId` is a UUID string.
- `amount` is a non-negative integer.
- `currency` is a three-letter currency code string.
- `items` is an array; each element has `sku` and `quantity`.
- `quantity` is a positive integer.
- Other fields are optional or forbidden per policy.

If a validator only checks whether the response is a JSON object, most contract bugs will slip through. Use the schema matching the actual status and media type returned.

### 10.1. Responses Without Bodies

For `204`, do not expect a JSON body if OpenAPI does not declare one. For `304`, responses typically have no representation body. The validator must select the response definition by status and handle body absence according to HTTP semantics.

## 11. Using a JSON Schema Validator with the Right Dialect

OpenAPI 3.0 and 3.1 differ significantly in schema models. For instance, OpenAPI 3.0 has the `nullable` keyword; OpenAPI 3.1 follows JSON Schema 2020-12 semantics and expresses null via type unions. A plain JSON Schema validator may not understand full OpenAPI operation semantics; conversely, an OpenAPI validator must know the dialect and schema location in use.

In Java, you can choose:

- An OpenAPI request/response validator integrated with RestAssured or Spring MockMvc.
- A JSON Schema validator such as NetworkNT when validating JSON instances against extracted or standalone schemas.
- SCC/Pact contract verification to validate real interactions.
- An OpenAPI parser to load and resolve references, components, parameters, and response definitions.

Do not extract a schema fragment from OpenAPI and feed it into a validator with an incompatible dialect, especially when `$ref`, `oneOf`, `anyOf`, `discriminator`, `nullable`, or `format` assertions are involved.

### 11.1. `format` May Only Be an Annotation Unless Assertions Are Enabled

Formats like `uuid`, `date`, `date-time`, and `email` are sometimes handled according to validator configuration. Some validators treat `format` purely as an annotation or support only a subset. If an API strictly relies on a format, configure format assertions or add explicit tests; do not assume declaring `format: uuid` causes every runtime validator to enforce it automatically.

## 12. Checking Responses Against Status-Specific Schemas

OpenAPI allows each response status to have its own schema. Do not apply the `200` schema to all outcomes. For example, the pricing API has:

```yaml
responses:
  "201":
    description: Quote created
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/Quote"
  "400":
    description: Invalid request
    content:
      application/problem+json:
        schema:
          $ref: "#/components/schemas/Problem"
  "404":
    description: SKU not found
    content:
      application/problem+json:
        schema:
          $ref: "#/components/schemas/Problem"
```

When the provider returns `404`, the validator must select response `404` and media type `application/problem+json`. If the test only validates the body against the `Quote` schema, the failure may be reported with the wrong root cause.

### 12.1. `Content-Type` Is Part of Schema Selection

A single status can return multiple media types. The validator must select the schema by the actual `Content-Type`, handle valid parameters, and report an error if the provider returns an undeclared media type. Do not blindly parse every response as JSON if the server returns plain text or no body.

## 13. Placing Validators on Consumer and Provider Sides

There are two common points to apply validators:

**On the consumer:** capture the request before sending and the response after receiving. The goal is verifying client serialization/deserialization and consumer assumptions against OpenAPI. If the response comes from a stub, the result only shows the consumer handles the stub representation; it does not prove the real provider conforms.

**On the provider:** send requests to the application running in a test context, capture actual responses, and validate against OpenAPI. The goal is catching controllers, serializers, exception handlers, or security configurations producing messages that diverge from the spec.

Example provider test architecture:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingOpenApiConformanceTest {

    @LocalServerPort
    int port;

    @Test
    void createsQuoteResponseConformingToOpenApi() {
        Response response =
            given()
                .baseUri("http://localhost")
                .port(port)
                .contentType("application/json")
                .body(Map.of("sku", "SKU-42", "quantity", 2))
            .when()
                .post("/v1/quotes");

        // Validate actual request/response against the pinned OpenAPI document.
        // Assert the operation, status, headers and response schema.
    }
}
```

This is a skeleton to clarify the capture point. In a real project, attach the appropriate OpenAPI validation filter/library to RestAssured or use a configured validator service; the comments must be replaced with real validator calls. Do not report a test as PASS if it merely sends the request without performing validation.

### 13.1. Consumer-Side Capture

With `RestClient` or `WebClient`, you can install an interceptor or filter to capture method, URI, headers, and body bytes before sending; and status, headers, and body bytes after receiving. Buffer the body properly because response streams can usually be read only once. Ensure instrumentation does not alter the request, content length, encoding, or stream semantics.

## 14. Example OpenAPI Validation Wrapper in Java

A testable design wraps the OpenAPI validator library behind a dedicated interface:

```java
public interface ApiMessageValidator {
    ValidationReport validateRequest(
        String method,
        URI uri,
        HttpHeaders headers,
        byte[] body
    );

    ValidationReport validateResponse(
        String method,
        URI uri,
        int status,
        HttpHeaders headers,
        byte[] body
    );
}
```

The implementation loads a pinned OpenAPI document, resolves the operation from method/path, selects the request/response schema, and returns a report containing violation locations. This interface is an **application abstraction**, not a built-in standard API of any specific library.

A test can use the validator as follows:

```java
ValidationReport report = validator.validateResponse(
    "POST",
    URI.create("/v1/quotes"),
    response.statusCode(),
    response.headers(),
    response.body()
);

assertThat(report.isValid())
    .as(report.describeViolations())
    .isTrue();
```

The benefit is that tests do not duplicate schema selection logic. However, the implementation itself must be tested separately for reference resolution, path templating, media types, status selection, schema dialect, and format assertions.

### 14.1. Validators Must Not Mutate Messages

The validator must observe the original message and report violations. If it trims strings, injects headers, coerces `"2"` into `2`, or strips unknown fields before validating, it masks serialization bugs. Normalization should only apply where allowed by the specification or HTTP semantics, such as case-insensitive header names or standard URI normalization.

## 15. Combining OpenAPI with Spring Cloud Contract

SCC can generate provider tests from a contract DSL and stub mappings for consumers. An OpenAPI validator adds a broader check: do actual messages conform to the published API description?

The two layers complement each other:

- SCC interaction test: verifies a specific interaction needed by a consumer, with request/response expectations.
- OpenAPI conformance: verifies messages conform to published operations and schemas.
- Provider integration test: verifies the real Spring application produces messages across the HTTP boundary.

For example, an SCC contract only checks that checkout uses `sku`, `quantity`, and `amount`. The OpenAPI schema also enforces constraints on currency pattern, nested items, or error responses. A validator can catch the provider returning an invalid currency format even if the current SCC contract does not assert that field.

Do not create two conflicting sources of truth. If an SCC contract and OpenAPI spec describe the same operation with different statuses or bodies, establish a synchronization/review process and decide which artifact is canonical for each purpose.

## 16. Combining OpenAPI with Pact

Pact focuses on interactions that consumers actually execute and publish. OpenAPI typically describes a broader API surface. Both can be used together:

- OpenAPI checks overall API conformance against published operations and schemas.
- Pact protects consumer-specific expectations and compatibility between consumer and provider versions.
- Pact Broker manages Pact contents, verification results, and deployment records.
- The OpenAPI document version is linked to the provider build to identify which schema was validated.

A passing Pact verification does not automatically prove every response field conforms to the entire OpenAPI schema; it proves that the interactions and matchers in the Pact are satisfied by the provider. Conversely, passing an OpenAPI schema check does not prove consumer-specific behavior or that a specific consumer/provider version pair has been verified.

## 17. Strictness: `additionalProperties`, Unknown Fields, and Compatibility

A schema can allow or forbid undeclared properties. For example:

```yaml
type: object
additionalProperties: false
properties:
  quoteId:
    type: string
  amount:
    type: integer
```

If the provider adds `debugLabel`, a strict schema may report it as invalid. This may make sense for request payloads where the provider wants to reject unknown fields, whereas response schemas usually need to consider forward compatibility: older consumers can ignore new fields.

A pragmatic policy:

- Request schema: base strictness on how the provider handles unknown input and security requirements.
- Response schema: consider allowing additive fields if consumers must tolerate expanded responses.
- Consumer-specific contracts: assert only fields the consumer needs, avoiding coupling to internal fields.
- Security-sensitive objects: forbid unlisted fields where unknown input could cause mass assignment or data leakage.

No single `additionalProperties` setting fits every schema. Decisions must align with versioning and compatibility policies.

### 17.1. New Required Fields Can Be Breaking

Adding an optional response field is generally more compatible than adding a required request field. However, if a consumer uses a strict deserializer, even a new response field can cause failures. Test real clients and supported consumer versions; do not infer compatibility solely from the schema change.

## 18. Dynamic Values, Timestamps, and Format Matching

Real responses often include UUIDs, timestamps, trace IDs, or computed values. Comparing exact payloads against static fixtures can cause tests to fail despite correct behavior.

Use appropriate schema constraints:

- UUID: `format` or `pattern` per policy.
- Timestamp: `date-time` with valid timezone/offset.
- Amount: appropriate numeric type and precision/range.
- ID: string `pattern`/`length`.
- Dynamic fields unused by consumers: no need to assert exact values.

However, format validators might not have assertions enabled; verify this. The specification must also define timezone semantics, precision, units, and nullability. Checking simply "is a string" is insufficient if the consumer parses `date-time`.

### 18.1. A Fixed Clock Remains Useful

If a response has `expiresAt` or `createdAt`, provider tests should inject a fixed `Clock` to check boundary semantics such as expiration before/after the current time. Schema validation confirms the format; business assertions confirm the timestamp obeys the rules. The two complement each other.

## 19. Security and Sensitive Data in Message Captures

Actual requests and responses may contain bearer tokens, cookies, emails, addresses, or financial data. Do not log raw payloads into reports or CI logs by default.

Best practices:

- Redact `Authorization`, `Cookie`, `Set-Cookie`, and sensitive fields.
- Use synthetic test data.
- Restrict read access to reports and artifacts.
- Retain raw payloads only when needed for debugging and per retention policy.
- Do not send production data to public validators or unapproved third-party endpoints.
- Keep hashes or correlation metadata for traceability without storing secret values.

Redaction must happen when persisting logs or reports; the validator needs to inspect the unredacted message beforehand. If pre-validation redaction removes required fields, the result is no longer a full conformance check.

## 20. Negative Tests: Proving the Validator Catches Errors

A validator tested only with valid payloads passing does not prove it catches violations. Write tests for expected errors:

| Mutation | Expected violation |
|---|---|
| Change `quantity` from integer to string | Type mismatch |
| Omit `sku` | Required property missing |
| `quantity = 0` | Minimum constraint |
| `currency = "vnd"` | Pattern/enum mismatch if schema requires uppercase |
| Response status 200 instead of 201 | Response status not declared/expected |
| `Content-Type` changed to `text/plain` | Unsupported media type |
| Missing `Location` when operation requires it | Required response header missing |
| Return a body on `204` | Response body violates semantics/definition |
| Add unknown field when schema forbids it | Additional property violation |

Negative tests should prove the validator returns violations with clear paths and keywords, rather than merely throwing a generic exception. For example, the report should point out `response.body.amount` expected integer but was string.

### 20.1. Do Not Turn Negative Requests into Passing Tests Just Because the Validator Complained

In a conformance test suite, you can assert that the validator catches an invalid fixture. In a provider behavior suite, send an invalid request and assert that the provider returns an error response per the spec. These are two distinct claims: the validator recognizes malformed messages, and the provider handles invalid input according to rules.

## 21. CI/CD: Pin Specs, Run Validators, and Store Evidence

The pipeline should version the OpenAPI document alongside provider code or reference an immutable spec artifact. Suggested sequence:

```mermaid
flowchart TD
    A[Checkout commit] --> B[Resolve pinned OpenAPI spec]
    B --> C[Build provider and consumer test contexts]
    C --> D[Capture actual HTTP requests/responses]
    D --> E[Validate operation and schemas]
    E --> F{Conformance}
    F -->|Fail| G[Report violations and block gate]
    F -->|Pass| H[Store reports with build identity]
    H --> I[Run SCC/Pact verification gates]
    I --> J[Compatibility and deployment decision]
```

Metadata to record:

```text
Application: pricing-service
Application version: P-204
Git commit: immutable SHA
OpenAPI document version/digest: 1.0.0 / checksum
Validator implementation/version: pinned
OpenAPI dialect: 3.1.0
Test target: random-port provider
Operations validated: createQuote, getQuote
Request/response count: actual executed count
Result: PASS or FAIL
Report: CI artifact reference
```

If the OpenAPI document comes from another repository, store the artifact coordinate and digest so runs are reproducible. Never point to a mutable spec URL without recording its revision.

### 21.1. Only Pass When the Validator Actually Ran

A pipeline can pass green even if the validator was disabled by a profile, excluded by a test filter, or skipped because a request matched no operation. Inspect test counts, operation counts, skipped counts, and reports. If no operation matched, the result should be a validation error or `UNKNOWN` per policy, never a default PASS.

## 22. Diagnosing Common Mismatches

| Symptom | Possible cause | How to check |
|---|---|---|
| Request body wrong type | Incorrect serializer/DTO mapping | Capture raw JSON bytes |
| Required field missing | Null omission or mapper config | Compare serialized body with schema |
| Query parameters merged incorrectly | Array serialization style mismatch | Capture raw URI |
| 415 Unsupported Media Type | Missing or wrong `Content-Type` | Capture request headers |
| Provider returns 200 instead of 201 | Wrong controller/exception mapping | Check operation response definitions |
| Response with extra field rejected | Strict `additionalProperties` | Review compatibility policy |
| Invalid UUID/date-time undetected | Format assertion not enabled | Check validator dialect/config |
| 404 validated against success schema | Wrong response selector | Select schema based on actual status |
| OpenAPI references fail to resolve | Relative URI/base path or parser config | Check document root and references |
| Tests pass with zero requests | Suite skipped or assertions never invoked | Check executed test/operation count |
| Local and CI differ | Different spec version or validator version | Pin artifact and tool versions |
| Report leaks tokens | Capture logging lacks redaction | Redact before persisting report |

Do not edit OpenAPI just to turn tests green. First determine whether the implementation is wrong, the spec is stale, or the test is picking the wrong operation/schema. When the spec and implementation disagree, review the contract change and version policy.

## 23. Exercise: Validate `createQuote` End-to-End at the Test Boundary

A repository contains:

- `checkout-service` as consumer.
- `pricing-service` as provider.
- An OpenAPI 3.1 document describing `POST /v1/quotes`.
- SCC generating provider tests/stubs.
- A Pact consumer test describing the interaction checkout needs.
- CI capable of running provider random-port tests and consumer Stub Runner tests.

### 23.1. Tasks

1. Identify the OpenAPI document version and pin its digest.
2. Write the request schema: `sku` required, `quantity` integer from 1 to 100.
3. Write response schemas for status `201` and error responses `400`/`404`.
4. Invoke the production `PricingClient` from a checkout test.
5. Capture raw method/path/query/headers/body.
6. Validate the request against the OpenAPI operation.
7. Invoke the provider implementation inside the provider test context.
8. Capture raw response status/headers/body.
9. Validate the response by status and media type.
10. Add negative mutations for type, required, range, and media type.
11. Run SCC generated provider tests and Pact provider verification separately.
12. Record the spec digest, app versions, validator version, test counts, and report.

### 23.2. Expected Evidence Matrix

| Test | PASS proves | Does not prove |
|---|---|---|
| Checkout request schema validation | Client sends requests valid per OpenAPI | Real pricing handles the request properly |
| Checkout test with SCC stub | Client interacts properly with pinned stub artifact | Deployed provider is compatible |
| Provider response schema validation | Actual provider response conforms to schema | Consumer business behavior is correct |
| SCC generated provider test | Provider satisfies interactions from SCC contract | All OpenAPI operations are correct |
| Pact provider verification | Provider satisfies consumer's Pact content | Entire OpenAPI surface is valid |
| Integration/E2E | Components in test env work together per scenario | Production environment definitely matches test |

### 23.3. Interpreting Results

If request schema validation passes but the provider returns `500`, the fault lies in provider behavior/runtime rather than request conformance. If the provider returns `201` but response schema validation fails because `amount` is a string, the implementation does not conform to its published representation. If schema validation passes but Pact verification fails because the consumer requires a specific currency, that is the difference between structural conformance and consumer-specific expectations.

## 24. Checklist Before Making Spec Validation a Release Gate

- [ ] OpenAPI document has an immutable version/digest.
- [ ] Validator supports the exact OpenAPI version and JSON Schema dialect.
- [ ] Request method/path is resolved from the actual HTTP exchange.
- [ ] Query parameters are checked for serialization/encoding.
- [ ] Headers, media type, and security requirements are checked in proper scope.
- [ ] Request body is validated for required, type, range, pattern, and nested fields.
- [ ] Response schema is selected by actual status and `Content-Type`.
- [ ] Response headers and body absence follow proper HTTP semantics.
- [ ] Format assertions are explicitly configured, never assumed to be enforced automatically.
- [ ] `$ref`, `oneOf`/`anyOf`, and `discriminator` resolve properly.
- [ ] Capture happens at the boundary being protected, after serialization and before parsing.
- [ ] The validator does not mutate messages before checking.
- [ ] Negative tests exist proving the validator catches violations.
- [ ] Consumer schema tests are not mistaken for provider verification.
- [ ] Provider schema tests are not mistaken for deployment compatibility.
- [ ] SCC/Pact are used for appropriate consumer-specific interactions.
- [ ] Strictness/`additionalProperties` aligns with forward/backward compatibility.
- [ ] Dynamic values, UUID, `date-time`, and timezones have clear matching policies.
- [ ] Raw payloads/tokens are redacted before storing reports.
- [ ] CI verifies that the validator suite and operation counts actually executed.
- [ ] Reports attach application version, commit, spec digest, and validator version.
- [ ] Missing operation matches or missing evidence never default to PASS.
- [ ] Release gate distinguishes FAIL from UNKNOWN with clear handling guidance.

**Conclusion:** validating requests and responses against specifications is valuable when the validator sees real messages at the right HTTP boundary and uses the right OpenAPI/JSON Schema version. Request method, path, query, headers, media type, body, response status, and schema all need verification; a passing schema check only proves the message fits the described structure and constraints. Combining it with SCC generated tests, Pact consumer/provider verification, and integration tests builds layered evidence, provided each result is linked to the exact operation, contract/spec revision, and application version. Once CI confirms the validator actually executed and stores traceable reports, the specification becomes an enforceable control rather than merely reference documentation.

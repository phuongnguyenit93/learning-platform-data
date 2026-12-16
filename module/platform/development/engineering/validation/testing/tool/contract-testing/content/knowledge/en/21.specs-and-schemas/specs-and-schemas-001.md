# OpenAPI for Describing HTTP Contracts and the Need for Implementation Verification

OpenAPI is a machine-readable specification format for describing HTTP APIs. An OpenAPI document can specify endpoints, HTTP methods, path/query/header parameters, request bodies, response statuses, response headers, data schemas, security schemes, and examples. As a result, consumers and providers share a common description of the interface published by a service.

However, **a valid OpenAPI document does not by itself prove that the running application conforms to that specification**. A YAML file may parse successfully, the schema may be valid, and a client may be generated, yet the controller may still return the wrong status, omit fields, use the wrong content type, or require an undocumented header. To turn OpenAPI into contract testing evidence, a pipeline must check both the specification and the actual requests/responses of the implementation.

This lesson belongs to the **Specs and Schemas** chapter in the practical Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. The focus is on understanding OpenAPI as an HTTP contract, identifying what the specification can express, distinguishing document checks from runtime verification, and designing an implementation verification workflow in CI/CD.

## 1. What Does OpenAPI Describe?

An HTTP API is more than a list of URLs. Consumers need to know how to invoke an endpoint and the shape of the exchanged data. OpenAPI describes the key parts of that interface:

- **Paths and operations:** resources, paths, and HTTP methods such as GET, POST, PUT, PATCH, and DELETE.
- **Parameters:** path, query, header, and cookie parameters.
- **Request body:** media types and schemas of the submitted payload.
- **Responses:** status codes, headers, media types, and body schemas for each outcome.
- **Components:** reusable schemas, parameters, responses, security schemes, and other reusable definitions.
- **Security:** mechanisms such as HTTP bearer, API key, or OAuth2.
- **Servers:** server addresses by environment or configuration.
- **Examples:** sample data to help understand how an operation is used.

For example, a consumer calling `GET /api/stock/SKU-42` may need to know whether the path parameter `sku` is required and what format it must have; whether the request needs `Accept: application/json`; which fields are returned on a `200` success response; what error schema a `404` returns when a SKU does not exist; and whether the endpoint requires a Bearer token.

OpenAPI provides a structured description so tools can analyze it, generate documentation, generate client/server scaffolding, and validate request/response conformance.

## 2. OpenAPI Is an Interface Contract, Not All Business Behavior

A specification typically describes what a consumer can observe at the HTTP boundary. It can state that a valid request to an endpoint returns `200` with a specific schema. However, it does not by itself fully describe all internal business rules.

For example, a schema might state:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

The specification can constrain `availableQuantity` to be a non-negative integer. However, looking at the schema alone does not tell you which warehouse inventory is calculated from, whether reserved stock is subtracted, how long data remains consistent, whether two concurrent requests can reserve the same unit of stock, or which users have permission to view which warehouses.

Those rules need to be supplemented with business documentation, examples, business tests, event/sequence contracts, or specialized tests.

**Do not cram all business logic into a schema.** OpenAPI should clarify the HTTP interface and constraints verifiable at the boundary; things that cannot be expressed accurately with a schema need other testing evidence.

## 3. A Minimal OpenAPI Document

The following example uses OpenAPI 3.1.0 to describe an inventory API:

```yaml
openapi: 3.1.0
info:
  title: Inventory API
  version: 2.8.0
servers:
  - url: https://inventory.example.test
paths:
  /api/stock/{sku}:
    get:
      operationId: getStock
      summary: Read available stock for a SKU
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
            minLength: 1
      responses:
        "200":
          description: Stock was found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/StockResponse"
        "404":
          description: SKU was not found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ApiError"
components:
  schemas:
    StockResponse:
      type: object
      required:
        - sku
        - availableQuantity
      properties:
        sku:
          type: string
        availableQuantity:
          type: integer
          minimum: 0
    ApiError:
      type: object
      required:
        - code
        - message
      properties:
        code:
          type: string
        message:
          type: string
```

This is a condensed example. A production document may add descriptions, examples, headers, security, pagination, error cases, reusable parameters, and full schemas.

For `GET /api/stock/{sku}`, `operationId` is a stable identifier for the operation across tooling; `sku` is in the path so `required` is `true`; the `200` response has media type `application/json`; the `200` body must conform to `StockResponse`; and the `404` response has a body conforming to `ApiError`.

If the application returns `200` but the body is missing `availableQuantity`, the response does not conform to the schema. If the application returns `404` without a body while the specification requires a JSON error body, the implementation also fails to conform to the description.

## 4. Distinguishing Three Types of OpenAPI Checks

The same OpenAPI file can participate in multiple validation steps. These steps answer different questions:

| Check type | Target | Question |
|---|---|---|
| Document validation | YAML/JSON file | Does the document follow valid OpenAPI structure and schema dialect? |
| Design/lint review | Specification content | Does the API follow design conventions, naming, error formats, and security policies? |
| Runtime conformance | Actual request/response | Does the running application conform to the described operations and schemas? |

Document validation can PASS when the document is completely valid syntactically yet describes the implementation inaccurately. Lint can PASS conventions while the real endpoint still returns the wrong status. Only runtime conformance compares actual HTTP behavior against the specification.

Therefore, a contract testing pipeline should have separate steps and report separate results. Do not merge everything into a single "OpenAPI test passed" line without indicating whether the document, style, or runtime was checked.

## 5. How Does OpenAPI Differ from Pact?

OpenAPI is typically an API description published by the provider or managed in a design-first workflow. It can describe the entire public API and the responses the provider supports.

Pact is a form of consumer-driven contract: the consumer records the exact interactions it needs, and then the provider verifies those interactions. Pact Broker manages Pact versions, verification results, and the compatibility Matrix.

| Aspect | OpenAPI | Pact |
|---|---|---|
| Perspective | API interface description | Description of interactions the consumer actually uses |
| Scope | Can cover many API operations | Focused on interactions recorded by consumers |
| Common source | Provider/design team or API governance | Consumer tests |
| Structural check | Schema and operation definitions | Pact request/response matching |
| Provider verification | Requires runtime conformance/test integration | Provider verifier replays interactions in the Pact |
| Compatibility management | Requires additional tooling/policy | Pact Broker Matrix and deployment records |

The two approaches can complement each other:

- OpenAPI helps publish the overall API, generate documentation, and build client SDKs.
- Pact helps verify the specific communication needs between consumer versions and provider versions.

A valid OpenAPI specification does not replace Pact provider verification if an organization uses a Broker to manage compatibility between participants. Conversely, passing a handful of Pact interactions does not prove the entire public API is thoroughly described in OpenAPI.

## 6. How Does OpenAPI Differ from Spring Cloud Contract?

Spring Cloud Contract provides a DSL and plugin to generate provider tests along with stub mappings. OpenAPI is an API description format; it does not by itself create the full SCC workflow.

| Aspect | OpenAPI | Spring Cloud Contract |
|---|---|---|
| Role | API description/specification | Framework/tooling for contract tests and stubs |
| Source | YAML/JSON OpenAPI document | Contract DSL or configured contract source |
| Generated output | Client/server code, docs, or artifacts depending on generator | Provider tests and stub mappings |
| Provider verification | Must integrate a validator/test harness | Generated verifier tests run against the provider |
| Consumer stubs | Requires tools to mock from spec or a test server | Stubs JAR and Stub Runner |
| Build gate | Tooling/lint/runtime validator | Generated test execution and publish policy |

OpenAPI can be used as the primary description source and then paired with a runtime validator or converted into another workflow. However, do not assume the SCC plugin automatically understands every OpenAPI detail just because the project has an `openapi.yaml`. When using a converter or plugin, explicitly verify the supported OpenAPI version scope and keywords.

## 7. Specifications Must Clarify Request Parameters

Each parameter must describe its exact location, name, type, required status, and serialization rules.

For example:

```yaml
parameters:
  - name: sku
    in: path
    required: true
    schema:
      type: string
      minLength: 1
  - name: warehouse
    in: query
    required: false
    schema:
      type: string
  - name: X-Tenant-Id
    in: header
    required: true
    schema:
      type: string
```

If the provider actually requires `X-Tenant-Id` but OpenAPI does not describe it, a consumer may generate a client that fails to send the required header. If OpenAPI marks a parameter as optional while the provider rejects requests missing it, that is contract drift.

You should verify that path parameters are marked `required`; whether query parameters have defaults; which `style`/`explode` rules serialize array/object parameters; whether headers have appropriate HTTP semantics; whether parameter names collide across multiple locations and cause ambiguity; and whether types and formats are consistently supported by client and server tooling.

## 8. Specifying Request Bodies and Media Types

OpenAPI describes request bodies by media type:

```yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        $ref: "#/components/schemas/ReserveStockRequest"
      examples:
        reserveTwo:
          value:
            sku: SKU-42
            quantity: 2
```

The schema can specify:

```yaml
ReserveStockRequest:
  type: object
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
```

`requestBody.required: true` states that a body must be present. The `required` array inside the object schema states that those properties must exist in the JSON object. These are two different levels.

A request may include a body yet omit `quantity`; that request still violates the schema. A request may include all fields yet send `Content-Type: text/plain` when the operation only describes `application/json`, which also fails media type conformance.

## 9. Responses Must Be Described by Status Code and Content Type

Do not declare only the success response. Consumers need to know the structure of error outcomes.

For example:

```yaml
responses:
  "200":
    description: Stock found
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/StockResponse"
  "400":
    description: Invalid request
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/ApiError"
  "401":
    description: Authentication required
  "404":
    description: SKU not found
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/ApiError"
  "500":
    description: Unexpected server error
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/ApiError"
```

Some responses have no body, such as `204 No Content`. Do not attach a body schema to a status that carries no payload. Response headers such as `Location`, `ETag`, or `Retry-After` must also be described if consumers depend on them.

If the provider returns an undocumented status, a runtime validator may report an undeclared operation response. The API team must decide whether to add that response to OpenAPI or fix an implementation returning a status outside its commitment.

## 10. Required, Optional, Absent, and Null

A schema must accurately express the difference between a required field, a field that may be absent, and a field that may hold `null`.

In OpenAPI 3.1 with a compatible JSON Schema dialect, a field can allow `null` using a type union:

```yaml
properties:
  displayName:
    type:
      - string
      - "null"
```

If the field is not listed in `required`, the property may be absent. If the field is listed in `required` and the schema allows `null`, the property must be present, but its value may be `null`.

In OpenAPI 3.0, nullability is expressed differently, typically using `nullable: true` alongside a specific type. Do not copy syntax between 3.0 and 3.1 without checking the specification version and tooling.

| JSON state | Meaning |
|---|---|
| Field not in object | Absent; valid if not required |
| `displayName: null` | Explicit null; valid only if the schema allows null |
| `displayName: ""` | Empty string; distinct from null and absent |
| `displayName: "An"` | String with a value |

An ambiguous schema can cause generated clients, validators, and providers to interpret data differently. Determine the exact semantics the consumer needs and write tests for those cases.

## 11. Reusing Schemas with `components` and `$ref`

An API often shares schemas across multiple operations. OpenAPI supports defining them under `components` and referencing them:

```yaml
components:
  schemas:
    StockResponse:
      type: object
      required: [sku, availableQuantity]
      properties:
        sku:
          type: string
        availableQuantity:
          type: integer
          minimum: 0
paths:
  /api/stock/{sku}:
    get:
      responses:
        "200":
          description: Stock found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/StockResponse"
```

Reuse reduces duplication, but changing a shared schema can affect multiple operations. Before modifying a schema, find all references within the same document and assess consumer impact using appropriate tooling or tests.

An external `$ref` can point to another file or URL. Pipelines must be able to resolve references in the build environment, avoiding dependencies on unstable URLs or private documents lacking credentials. For releases, pin the external spec revision and record its provenance.

## 12. What Schema Constraints Can Be Checked?

OpenAPI schemas can express many structural constraints:

- `type`: `string`, `integer`, `number`, `boolean`, `object`, `array`.
- `required`: mandatory properties.
- `enum`: set of allowed values.
- `minimum`/`maximum`: numeric bounds.
- `minLength`/`maxLength`: string length bounds.
- `pattern`: regular expression for strings.
- `minItems`/`maxItems`: array size bounds.
- `uniqueItems`: non-duplicate array elements according to schema semantics.
- `format`: formatting hints such as `date`, `date-time`, `email`, or `uuid`.
- `additionalProperties`: controls undeclared properties according to the schema.

For example:

```yaml
StockResponse:
  type: object
  additionalProperties: false
  required:
    - sku
    - availableQuantity
  properties:
    sku:
      type: string
      pattern: "^[A-Z0-9-]+$"
    availableQuantity:
      type: integer
      minimum: 0
```

If `additionalProperties: false` is enabled, a response containing extra fields outside the schema may be rejected by the validator. This can make the API harder to evolve if consumers do not need strict closure. Decide the policy explicitly: may consumers ignore new fields, or must the provider maintain a closed schema?

Depending on the dialect and tooling, `format` may be treated as an annotation or an assertion by a validator. If a format is mandatory, verify that the validator actually enforces it; do not rely solely on the OpenAPI document containing `format: uuid`.

## 13. `oneOf`, `anyOf`, and `allOf` in Polymorphic Responses

An API may return multiple response shapes based on a discriminator or state.

- `oneOf`: data must match exactly one schema in the list.
- `anyOf`: data must match at least one schema.
- `allOf`: data must match all combined schemas.

When using composition, verify the JSON Schema dialect and validator version. A schema with overlapping branches can cause `oneOf` to fail even when the payload looks reasonable.

If using `discriminator` to map subtypes, verify whether generated clients and runtime validators support it in the way the project expects. Rendering correctly in documentation is not enough; consumer deserialization must also be tested.

## 14. Security Schemes and Security Requirements

OpenAPI can describe authentication mechanisms:

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - bearerAuth: []
```

Placing `security` at the root level applies it by default to operations unless overridden at the operation level. An operation can use `security: []` to explicitly indicate that the endpoint requires no security according to the specification.

However, OpenAPI security schemes primarily describe the mechanism and requirement. They do not verify the provider's JWT signature, token expiry, issuer, audience, or role policy. Those checks require security integration tests or appropriate runtime tests.

Runtime conformance can check whether a request missing `Authorization` returns the documented status, but verifying token contents is a separate concern. Use appropriate synthetic test tokens or mock identity providers; never place production credentials in contract examples.

## 15. Examples Clarify Contracts but Do Not Automatically Provide Coverage

OpenAPI `example` or `examples` help consumers understand valid requests and responses. An example can be used to create mocks or test data, but **a single example is not a full test suite**.

For instance, `availableQuantity: 5` does not test a quantity of `0`, a nonexistent SKU, a request missing `sku`, a missing tenant header, a `503` response when a dependency is temporarily unavailable, or a payload with `null` fields.

Teams must select examples and test cases reflecting key interactions. Test data can be generated from schemas, but expected behavior and assertions still need to be defined.

## 16. Document Validation: Check the OpenAPI File First

The first step is confirming that the YAML/JSON parses and conforms to the declared OpenAPI version structure.

Errors that can be caught include:

- Missing `openapi` or `info`.
- Invalid path item or operation structure.
- Responses missing `description`.
- Unresolved references.
- Misplaced schema keywords.
- Using 3.1 syntax in a document declaring 3.0.
- YAML indentation errors or duplicate keys.

A linter or parser can run in CI and fail if the document is invalid. However, that result only proves **the specification is valid**, not that the provider implementation conforms to it.

OpenAPI 3.0 and 3.1 differ in schema dialect and how `null` is modeled. Tooling support can vary unevenly. Specify the version explicitly, pin validator/generator versions, and upgrade deliberately so the same document is not interpreted differently between developers and CI.

## 17. Linting and Design Contract Review

Linting checks design conventions, such as:

- Every operation has an `operationId`.
- Error responses follow a common format.
- Consistent path naming.
- All significant requests/responses have descriptions.
- Security requirements are explicitly declared.
- Overly broad schemas such as `type: object` without properties are avoided unless intentional.
- No uncontrolled external URL references.
- Breaking changes undergo review.

Lint rules can be organizational policies rather than mandatory rules of the OpenAPI Specification. A document can be valid according to the standard yet fail internal linting. Reports should clearly distinguish standard violations, policy violations, and style issues.

## 18. Runtime Conformance: Verifying the Running Implementation

To verify that a provider actually conforms to OpenAPI, tests should:

1. Load the OpenAPI document at the exact version.
2. Start the provider in a test environment.
3. Send a request to the selected operation.
4. Capture the status, headers, and body.
5. Resolve the operation matching the request.
6. Verify that the response status is declared.
7. Verify the media type and relevant response headers.
8. Validate the body against the response schema.
9. Record the request/response and appropriate diagnostics.
10. Fail the build on any mismatch.

```mermaid
flowchart TD
    A[OpenAPI document] --> B[Resolve operation and schemas]
    C[Start Spring provider] --> D[Send HTTP request]
    D --> E[Capture actual response]
    B --> F[Runtime conformance validator]
    E --> F
    F --> G{Conforms?}
    G -->|Yes| H[Record PASS evidence]
    G -->|No| I[Report status/header/schema mismatch]
```

Not every operation needs to be tested the same way. You can select high-risk operations, build tests from examples, or use generated clients/test data. What matters is that the report states the scope of operations tested; do not extrapolate a few passing tests into claiming the entire API is verified.

## 19. Check Response Status Before Validating the Body

The validator must verify that the actual status has a corresponding response definition.

For example, OpenAPI declares `200`, `404`, and `500`. A provider returning `202 Accepted` may be a mismatch if there is no `202` response or appropriate `default` response.

OpenAPI allows declaring responses by specific status, status ranges such as `2XX` in supported versions, and `default` for otherwise undeclared responses. Tooling may have specific limitations in how it selects responses.

After selecting the right response definition, the validator checks headers and content against that response. If the response has no content, it should not attempt to parse the body as JSON.

| Actual response | OpenAPI expectation | Conclusion |
|---|---|---|
| 200 + valid JSON schema | 200 JSON | PASS for interaction |
| 200 + missing required field | 200 JSON | Schema mismatch |
| 200 + text/plain | 200 application/json | Media type mismatch |
| 404 + valid error body | 404 JSON error | PASS for interaction |
| 404 + HTML proxy page | 404 JSON error | Content mismatch |
| Undeclared 202 | Only 200/404 | Status mismatch |
| 204 with JSON body | 204 with no content | Response semantics mismatch |

## 20. Validating Requests Against OpenAPI

A runtime validator can check requests sent by a consumer:

- Do the method and path match an operation?
- Do path/query/header parameters satisfy types and required constraints?
- Is the request media type supported by the operation?
- Does the body validate against the schema?
- Are security requirements met at the appropriate verification level?

This is especially useful when testing consumer adapters. For example, a consumer might serialize `quantity` as the string `"2"` instead of the integer `2`, or send the wrong query parameter name.

Request validation can be placed in consumer integration tests or API gateway tests. However, be clear about whether a test checks a consumer request or a provider response; the two directions produce different kinds of evidence.

## 21. Integrating an OpenAPI Validator into Java/Spring Tests

One approach is building a test harness that loads the OpenAPI spec, starts the Spring Boot provider, and uses a compatible validator library to compare requests and responses against the corresponding operation.

Conceptual test structure example:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryOpenApiConformanceTest {

    @LocalServerPort
    int port;

    @Test
    void getStockResponseConformsToOpenApi() {
        // 1. Prepare deterministic provider state.
        // 2. Send GET /api/stock/SKU-42 to the running application.
        // 3. Capture status, headers and response body.
        // 4. Resolve GET /api/stock/{sku} in the OpenAPI document.
        // 5. Validate the actual response against the selected response schema.
        // 6. Fail with a diagnostic if the response does not conform.
    }
}
```

This is an illustrative skeleton, not the complete API of a specific validator. Each library differs in how it loads OpenAPI, resolves operations, captures responses, and validates. Choose a library that supports the exact OpenAPI version, schema dialect, parameter serialization, and media types used by the project.

If the goal is verifying the provider, requests must reach the real controller, service, and serializer. You can use a test database or Testcontainers for persistence and fake outbound dependencies outside the boundary. Do not mock the controller to return a canned schema-compliant response.

## 22. MockMvc or Real HTTP?

| Testing approach | Advantages | Limitations |
|---|---|---|
| MockMvc | Fast, no TCP port needed, tests Spring MVC mapping/serialization | Does not test HTTP server sockets or proxies |
| WebTestClient bound to application | Useful for WebFlux and certain integration setups | Must clarify bind mode and actual server behavior |
| RANDOM_PORT + HTTP client | Tests the real HTTP server inside the application | Higher resource cost; requires readiness/port lifecycle |
| Deployed environment test | Tests ingress/gateway/network path | Easily coupled to external environment and data |

OpenAPI describes the external HTTP interface. If you want to verify full wire behavior, tests should send real HTTP requests to the provider. MockMvc remains useful for contract conformance at the Spring MVC layer, but it does not prove network components outside the app.

## 23. OpenAPI and Spring Boot: Keeping the Spec in Sync with Code

A Spring Boot project can manage OpenAPI in two ways:

**Design-first:** the OpenAPI file is reviewed as the source contract; the implementation must conform to the document. Code generation or validators can assist.

**Code-first:** annotations and models in Spring code are used to generate the OpenAPI document, for example via an integration library such as `springdoc-openapi`. The generated spec still needs review and validation because annotations do not automatically guarantee correct semantics.

Whichever direction is chosen, CI should store the versioned OpenAPI artifact alongside the provider build. If the spec is generated from the application, generate it from the exact commit/build under test rather than downloading a document from a server running a different version.

With design-first, the API owner reviews the OpenAPI diff, generated clients/interfaces can be updated, runtime tests verify the implementation, and breaking changes are evaluated before release.

With code-first, controller/DTO annotations describe the endpoints; the build generates the OpenAPI artifact; linting and diffs check changes; and runtime conformance checks actual responses. Do not let the generated spec go stale or diverge from the release artifact.

## 24. OpenAPI Generator Is Not a Runtime Conformance Verifier

OpenAPI Generator can create client SDKs, server stubs, or code models from an OpenAPI document. That is useful, but it does not by itself prove the running server conforms to the document.

For example, a generated client may deserialize `availableQuantity` as an integer because the schema says so. If the provider returns a string, the client may fail at runtime. Generating a client successfully only shows that the generator read the spec and produced source according to a template; you still need consumer/provider tests to verify actual behavior.

Similarly, a server interface generated from OpenAPI does not automatically guarantee the controller implementation returns the right response. Executable tests and validators are required.

## 25. Using OpenAPI to Generate Consumer Test Data

Schemas and examples can assist in creating request/response test cases:

- Valid example requests for each operation.
- Boundary values from `minimum`, `maximum`, `minLength`, `maxLength`.
- Enum values and out-of-enum values.
- Missing required properties.
- `null` and absent values when the schema distinguishes them.
- Empty arrays and arrays exceeding `minItems`/`maxItems`.
- Formats such as UUID/date-time.

However, generated test data does not inherently know the expected business outcome if the spec only describes schemas. For example, a negative `quantity` may be rejected by the schema, but whether the status should be `400` or `422` must be specified under `responses`.

Generating test cases from schemas should be paired with expected response definitions and clear test oracles. Simply sending random payloads and checking that the server does not crash is not full contract conformance.

## 26. Compatibility: Does an OpenAPI Change Break Consumers?

A schema change can affect consumers even when the OpenAPI document remains valid.

| Change | Common risk |
|---|---|
| Removing a response field used by consumers | Breaking |
| Changing a field type from integer to string | Breaking |
| Adding a required request field | Potentially breaking for older consumers |
| Adding an optional response field | Usually compatible if consumers ignore unknown fields |
| Narrowing a response enum | Potentially breaking for consumers handling old values |
| Removing a response status consumers rely on | Breaking |
| Changing path or HTTP method | Breaking |
| Changing a nullable field to non-null | Potentially breaking |
| Adding a new error response | Can affect consumers if they handle unknown statuses specially |
| Relaxing a request constraint | Usually non-breaking for consumers, but requires policy review |

Not every additive change is safe. For example, adding an enum value can cause generated consumer code using an exhaustive switch to fail or route the application into an unhandled branch. Understand how consumers parse and process responses.

## 27. OpenAPI Diff and Breaking-Change Checks

Tools can compare two OpenAPI versions:

- Base spec from the previous branch/release.
- Candidate spec from the current pull request/build.
- Report on operation/schema changes.
- Policy determining which changes are allowed.

A pipeline can fetch the base version's OpenAPI artifact; generate the candidate OpenAPI from the new source revision; validate both documents; run a linter; run a breaking-change diff; run runtime conformance tests on the provider; store reports and spec artifacts; and allow release only when policies pass.

OpenAPI diff tools typically use compatibility heuristics. A change may be flagged as breaking by schema rules yet remain compatible with a specific consumer; conversely, a change not flagged as breaking can still break a consumer due to semantic behavior. Thus, a diff is a review signal, not a replacement for consumer-driven verification.

## 28. How Can OpenAPI and Pact Broker Work Together?

OpenAPI describes the overall API. Pact Broker tracks specific interactions of consumer versions and provider verification results.

A combined pipeline can publish the OpenAPI artifact alongside the provider release/build; lint and diff OpenAPI for API governance; have consumers generate Pacts from the interactions they actually use and publish them to the Broker; have provider verification run Pact interactions and publish results; consult the Pact Broker Matrix to check whether the provider version is compatible with relevant consumer versions; and use `can-i-deploy` as the deployment gate for the target environment.

Do not upload an OpenAPI document to the Broker and assume it automatically produces a Pact verification result. Pact Broker does not run runtime validation just by receiving a spec. Both kinds of evidence must be stored and linked by provider version/source commit.

## 29. How Can OpenAPI and Spring Cloud Contract Work Together?

If an organization chooses OpenAPI as its API design source while using SCC for provider tests/stubs, a conversion or synchronization mechanism must be defined:

1. OpenAPI is reviewed and versioned.
2. Tooling generates test cases or contract sources according to a defined mapping.
3. Generated provider tests run against the real application.
4. Stub mappings are generated and published by version.
5. Consumers use stubs at a specific version.
6. The pipeline records the link between the OpenAPI revision and the SCC contract/stub artifact.

Do not assume OpenAPI-to-SCC conversion is lossless. An OpenAPI schema may contain composition, security, callbacks, or constraints that a converter does not fully support. Check for dropped sections or altered semantics.

If no suitable converter exists, an OpenAPI runtime validator can be run alongside SCC for interactions requiring consumer-driven stubs. Avoid maintaining two independent contract sources and letting them drift apart.

## 30. What OpenAPI Does Not Fully Describe

OpenAPI primarily describes the HTTP request/response interface. Some behaviors require other mechanisms:

- **Message/event contracts:** Kafka, AMQP, or message brokers need appropriate schemas/event contracts.
- **Ordering and timing:** event ordering, eventual consistency, and timeouts usually require sequence/behavior tests.
- **Idempotency semantics:** headers can be described, but repeated-request rules require business tests.
- **Concurrency:** race conditions and transaction isolation require integration tests.
- **Side effects:** sending emails, processing payments, and database updates need dedicated tests.
- **Business invariants:** business rules spanning multiple resources require scenario tests.
- **Consumer-specific expectations:** a consumer uses only a subset of an API; Pact can describe specific interactions more precisely.

If a provider has both HTTP APIs and async messages, do not use a single OpenAPI document to replace event schemas. Use OpenAPI for HTTP and AsyncAPI or a schema registry/event contract for messaging.

## 31. Testing Negative Cases and Error Contracts

A solid contract must specify errors consumers may encounter. For example:

```yaml
responses:
  "400":
    description: Invalid quantity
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
  "409":
    description: Reservation conflict
    content:
      application/problem+json:
        schema:
          $ref: "#/components/schemas/Problem"
```

Provider runtime tests must establish corresponding conditions to verify each response. Do not test only `200` and conclude the entire operation is conformant.

Agree on which fields are required in the error schema; whether `code` is machine-readable or message text; whether a correlation ID is returned; whether validation errors have a stable structure; whether retryable errors are distinguished; and whether error responses leak sensitive data.

If the provider returns a stack trace or HTML error page while OpenAPI specifies Problem JSON, that is a mismatch that must be caught.

## 32. Security Checks and Test Data

When a runtime validator runs against a provider, tests must use deterministic data and test credentials. Do not call production endpoints or use real data merely to produce a schema-compliant response.

With Spring Boot:

- Use a `contract` or `test` profile.
- Use a test database or Testcontainers if persistence is in scope.
- Seed independent fixtures per operation.
- Fake outbound dependencies outside the boundary.
- Issue controlled test tokens or mock identities.
- Disable unrelated scheduled jobs.
- Do not log authorization tokens or sensitive payloads.

OpenAPI may contain examples, but do not use personal data or real credentials in examples. Specifications are often shared widely within an organization; do not embed secrets in server URLs or extension fields.

## 33. Separating Validator Failures from Provider/Infrastructure Failures

A runtime conformance test can fail for several reasons:

| Symptom | Initial classification | Investigation approach |
|---|---|---|
| OpenAPI YAML parse error | Document | Check syntax and version |
| Unresolved `$ref` | Document/build input | Check relative paths, external refs, and packaging |
| Provider port connection refused | Test infrastructure | Check Spring startup and port |
| Database fixture setup failure | Test dependency/state | Check database readiness and transactions |
| HTTP 200 but missing required field | Runtime contract mismatch | Check DTO, mapper, and serializer |
| HTTP 200 with wrong content type | Runtime contract mismatch | Check controller, `produces`, and converters |
| HTTP 404 operation missing from spec | Runtime/spec mismatch | Check route or specification |
| Validator does not support schema keyword | Tooling limitation | Check version/dialect and choose a suitable validator |
| Broker unreachable | Pact workflow infrastructure | Check Broker URL, credentials, and network |
| Generated client compile failure | Code generation/tooling | Check generator version and schema |

Do not treat every non-zero test exit code as a breaking change. Report the failing stage and which evidence was not produced. If a validator does not support a keyword, do not ignore it and report a PASS for the entire spec.

## 34. An OpenAPI Conformance Pipeline for Spring Boot

A provider pipeline can be structured as follows:

```mermaid
flowchart TD
    A[Checkout provider commit] --> B[Generate or load OpenAPI]
    B --> C[Validate document]
    C --> D[Lint and review diff]
    D --> E[Build Spring Boot provider]
    E --> F[Start isolated test environment]
    F --> G[Run runtime conformance tests]
    G --> H{All selected operations conform?}
    H -->|No| X[Fail build and retain diagnostics]
    H -->|Yes| I[Publish OpenAPI artifact and reports]
    I --> J[Publish provider artifact]
    J --> K[Compatibility/deployment gates]
```

A complete pipeline should record the source commit and provider version; OpenAPI document version/hash; validator/linter versions; operations checked; request/response examples or test case IDs; runtime conformance report; provider artifact digest; Pact/SCC verification evidence if used by the workflow; build URL; and deployment target.

If only document validation and linting were run, the report must record strictly those two steps. Do not mark the provider as verified if requests/responses have not been executed against the implementation.

## 35. Example: Checking an Operation End-to-End

For `GET /api/stock/SKU-42`, a test can:

1. Start `inventory-service` in a Spring Boot test context.
2. Create a fixture for `SKU-42` with quantity `5`.
3. Send an HTTP `GET` to the random port.
4. Capture the response status, headers, and body.
5. Resolve operation `getStock` in OpenAPI.
6. Select response definition `200`.
7. Verify content type `application/json`.
8. Validate the body against `StockResponse`.
9. Run an additional `SKU-404` interaction to verify the `404` response.
10. Store the report linked to the provider commit and spec revision.

Results might look like:

| Interaction | Actual | Expected | Result |
|---|---|---|---|
| SKU exists | 200 JSON, quantity 5 | 200 + StockResponse | PASS |
| SKU does not exist | 404 JSON error | 404 + ApiError | PASS |
| Missing tenant header | 200 | Spec requires 400/401 | FAIL |
| Body quantity is string | `availableQuantity: "5"` | Integer | FAIL |

A PASS applies only to the interactions executed. If authorization, pagination, or other error cases have not been tested, do not extrapolate the conclusion to them.

## 36. Managing OpenAPI Versions and Artifacts in CI/CD

An OpenAPI document should be versioned as an artifact with clear provenance:

- Store the spec in Git or generate it from the exact provider build.
- Record `info.version` per the API release policy; do not confuse it with the Git commit.
- Attach the source commit and build URL.
- Store the spec artifact checksum.
- Pin validator and generator versions.
- Diff against the base spec before release.
- Retain reports and specs according to the retention policy.
- Do not overwrite a published release spec version.

`info.version` is the version of the API description by project convention. It is not automatically the provider version in Pact Broker, nor the binary artifact digest. The pipeline must link these identifiers explicitly.

If the OpenAPI document is published to an artifact repository, consumers can fetch the exact spec version to generate clients or verify compatibility. Do not use `latest` for release builds when reproducibility is required.

## 37. Common Design Mistakes

**1. Validating YAML only and calling the API verified.** A valid document does not prove runtime conformance. Add runtime conformance tests.

**2. Generating a client only and treating it as provider testing.** Code generation sends no requests to the provider. Run tests against the implementation.

**3. Describing only the `200` response.** Consumers will not know error structures. Add necessary error responses.

**4. Marking every field optional.** An overly loose spec prevents validators from catching missing fields that consumers need. Declare `required` accurately.

**5. Failing to distinguish absent and `null`.** Consumers may misprocess data. Use the appropriate schema dialect and test each case.

**6. Using 3.1 syntax in a 3.0 document.** Validators and generators may interpret it differently. Pin the version and dialect.

**7. Assuming `format` is always enforced.** Tooling may treat `format` as an annotation. Verify that the validator enforces assertions for critical formats.

**8. Using `additionalProperties: false` on every object.** This can unintentionally turn additive fields into breaking changes. Choose open/closed policies deliberately.

**9. Mocking the controller in runtime conformance.** The test misses the implementation that needs verification. Keep the real controller and serializer.

**10. Omitting the spec revision from reports.** You cannot tell which contract the test used. Record the spec hash/version and provider commit.

**11. Mixing OpenAPI, Pact, and SCC as a single source.** Each tool produces a different kind of evidence. Define the source of truth and link versions.

**12. Neglecting error responses.** An API may return HTML or a stack trace even when the spec requires JSON errors. Test negative cases.

## 38. Checklist Before Concluding a Provider Conforms to OpenAPI

| Question | Acceptance criterion |
|---|---|
| Is the OpenAPI version explicitly declared? | 3.0/3.1 matches the schema dialect |
| Does the document validate? | Parser/schema validation PASS |
| Do `$ref` references resolve? | No missing references |
| Did design linting run? | Policy report stored |
| Are operations to test identified? | Explicit list/paths/methods |
| Are parameters accurately described? | Location, type, required, serialization |
| Are request body/media types clear? | `required` and schema are accurate |
| Do responses cover statuses/error cases? | Necessary responses present, not just 200 |
| Are required/nullable/absent clear? | Consistent semantics |
| Are security requirements accurate? | Appropriate test profile/credentials |
| Is the real provider implementation started? | Tests hit the boundary being verified |
| Are requests/responses validated at runtime? | Status, headers, media type, body |
| Does tooling support the schema dialect? | Critical keywords are not ignored |
| Are fixtures/dependencies isolated? | Reproducible results |
| Does the report record spec revision and provider version? | Traceable |
| Are infrastructure errors separated from mismatches? | Stage-level diagnostics |
| Is Pact/SCC evidence linked when used? | No confusion of tool roles |

## 39. Key Takeaways

OpenAPI provides a **structured description of an HTTP contract**: operations, parameters, request bodies, response statuses, headers, schemas, and security requirements. The document supports API governance, client generation, and data structure checks.

However, a valid OpenAPI document does not automatically prove the provider implements it correctly. To obtain runtime evidence, send requests to a real Spring application, compare status/headers/media type/body against the matching operation and schema, exercise both success and error cases, and store results linked to source and spec versions.

OpenAPI, Pact, and Spring Cloud Contract can complement each other: OpenAPI describes the overall API; Pact manages consumer-needed interactions and the verification Matrix; and SCC generates provider tests along with stubs JARs from a contract DSL. Keep the source of truth, versions, and evidence type distinct for each tool. Only when the pipeline connects the spec revision to the tested provider implementation does the team have a sound basis to say a deployment conforms to the published HTTP contract.

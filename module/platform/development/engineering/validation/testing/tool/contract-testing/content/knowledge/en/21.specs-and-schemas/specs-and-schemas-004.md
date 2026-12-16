# Limits of Only Generating a Client or Server from OpenAPI

**OpenAPI code generation reduces the effort of writing HTTP boilerplate, yet by itself it does not prove that a client and provider integrate properly.** Generating a client from OpenAPI only produces client code based on the API description at generation time; generating a server only produces scaffolding or adapters according to that description. If either side changes, the generator misses semantics, or the actual implementation drifts from the specification, generated code can still compile and unit tests can stay green while real integration fails.

In Java/Spring, OpenAPI typically describes paths, methods, parameters, request/response schemas, statuses, headers, and security schemes. Tools like OpenAPI Generator can create Java clients, Spring server interfaces, model classes, serialization code, and documentation. This is a useful foundation for API-first development. However, code generation solves the problem of creating code from a specification; **contract testing solves the problem of verifying interactions between application versions under development and deployment**.

This lesson belongs to the **Specs and Schemas** chapter in the practical Java/Spring contract testing module using **Pact, Pact Broker, and Spring Cloud Contract**. It focuses on the limits of single-sided generation, the kinds of drift codegen fails to detect, how to supplement with consumer/provider contract tests, and how to feed compatibility evidence into CI/CD.

After this lesson, you will be able to:

- Distinguish an OpenAPI specification, generated client/server code, and a contract test.
- Explain why generating a client does not verify the provider, and generating a server does not verify the consumer.
- Identify spec drift, generator gaps, runtime differences, and undocumented behaviors.
- Design tests for generated clients and generated servers at the right boundaries.
- Combine OpenAPI with Pact or Spring Cloud Contract to verify both sides.
- Manage versions, compatibility, and pipelines when specifications change.

## 1. OpenAPI Is an API Description; Code Generation Is a Transformation

An OpenAPI document describes an HTTP API in a machine-readable structure. A condensed example:

~~~yaml
openapi: 3.0.3
info:
  title: Order API
  version: 1.4.0
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '404':
          description: Order not found
components:
  schemas:
    Order:
      type: object
      required:
        - orderId
        - status
        - totalCents
      properties:
        orderId:
          type: string
        status:
          type: string
          enum: [CREATED, PAID, CANCELLED]
        totalCents:
          type: integer
          format: int64
~~~

A generator reads the document and creates code according to choices such as language, library, framework, package name, serialization library, and templates. With Java/Spring, output may include API interfaces or controller scaffolding, DTO/model classes, client API classes, HTTP transport adapters, JSON serializer/deserializer configuration, validation annotations, and documentation.

However, a specification can only express what is modeled in the document and understood by the tool. Generated code is **one realization of the specification**, not proof that the running provider conforms to it.

### 1.1. Three Layers to Distinguish

| Layer | Examples | Question |
|---|---|---|
| Specification | OpenAPI YAML/JSON | How is the API described? |
| Generated code | Java client, Spring interface, DTO | What code did the generator produce from the description? |
| Runtime implementation | Running provider, deployed client | Do the two applications actually communicate properly? |

A pipeline that only generates and compiles code tests only part of the relationship between the specification and generated code. It has not tested the runtime implementation of the other side.

## 2. Two Directions of Code Generation Do Not Replace Integration Verification

There are two common patterns:

~~~mermaid
flowchart TD
  O["OpenAPI specification"] --> GC["Generate client"]
  GC --> C["Generated Java client"]
  C --> P["Running provider"]
  O --> GS["Generate server"]
  GS --> S["Generated Spring API/interface"]
  S --> I["Provider implementation"]
  I --> P
  P --> R["Runtime HTTP behavior"]
  R --> V["Contract verification"]
  C --> V
~~~

**Generate client:** the consumer team receives a Java client generated from OpenAPI and uses it to call the provider. If the provider does not implement the specification accurately, the client still compiles because compilation sends no requests to the provider.

**Generate server:** the provider team receives interface/controller scaffolding from OpenAPI and implements business logic. If a consumer is using an older client or wrote one with different expectations, the server can still compile and server unit tests can still pass.

**Generate both from the same file:** both sides may agree on generator-created Java types, yet that does not prove the OpenAPI file describes consumer needs accurately or that runtime behavior matches the document. A flawed specification can still produce two mutually consistent yet unusable codebases.

## 3. Limits of Generating Only the Client

A generated client usually handles URL construction, request serialization, HTTP dispatch, response parsing, and mapping HTTP errors into exceptions or response wrappers. These reduce boilerplate, yet do not verify the provider.

### 3.1. Client Compilation Does Not Mean the Provider Has the Endpoint

Suppose the generator produces the method:

~~~java
Order getOrder(String orderId);
~~~

Consumer code calls the method and compiles cleanly. Yet the provider may not have implemented `GET /v1/orders/{orderId}`, may expose only `/orders/{orderId}` without the `/v1` prefix, may use `POST` instead of `GET`, may require a mandatory header the client omits, may return `200` with a different body schema, may return `404` with a different error structure, or may support the endpoint only on a different API version.

None of these issues will necessarily fail generated client compilation. Errors appear only when the client sends requests to the server.

### 3.2. A Generated Client Reflects the Document, Not Provider Runtime

The client generator does not inspect the running provider on every method call. It uses the document or previously generated client code. If the provider changes its response, older clients do not update themselves.

| OpenAPI at generation time | Provider runtime after deploy | Possible consequence |
|---|---|---|
| `totalCents` is integer | Provider returns string | Deserialization/coercion error or wrong type |
| `status` enum has `PAID` | Provider adds `SETTLED` | Client enum cannot interpret new value |
| `404` has `Problem` schema | Provider returns empty body | Error decoder cannot parse |
| Header `X-Request-Id` optional | Provider requires this header | Request rejected |
| Path `/v1/orders/{id}` | Provider moves to `/v2/orders/{id}` | `404` or route mismatch |

A generated client can catch certain mismatches when parsing responses, but only if real responses are passed through the client in tests with corresponding assertions. Mere code generation never exercises those scenarios.

### 3.3. Testing the Client Against a Mock Does Not Verify the Provider

Consumers can use WireMock or a mock HTTP server to verify the client constructs requests and handles responses. This is useful testing, yet the mock is configured from tests or fixtures, not the real provider.

Such a test verifies only that the client calls the right path, sends the right headers, serializes the JSON body accurately, and deserializes sample responses properly. It proves client behavior against the mock. It does not prove the running provider returns that response for the request. Two-sided compatibility requires provider verification or integration/contract verification.

## 4. Limits of Generating Only the Server

A server generator can produce interfaces, controller skeletons, model classes, delegate patterns, or routing code. The business implementation is still typically written by the provider team.

### 4.1. A Generated Interface Does Not Implement Business Logic

Example server interface:

~~~java
public interface OrdersApi {
    ResponseEntity<Order> getOrder(String orderId);
}
~~~

A delegate/controller may be generated to call the implementation:

~~~java
@RestController
public class OrdersController implements OrdersApi {

    private final OrdersDelegate delegate;

    public OrdersController(OrdersDelegate delegate) {
        this.delegate = delegate;
    }

    @Override
    public ResponseEntity<Order> getOrder(String orderId) {
        return delegate.getOrder(orderId);
    }
}
~~~

Generated code does not automatically know whether an order exists, whether the caller has permission to view it, or how totals should be calculated. The delegate can return the wrong DTO, wrong status, or omit headers. The server generator does not prove business behavior meets consumer expectations.

### 4.2. Validation Annotations Do Not Guarantee Requests Are Validated as Expected

A generated DTO may contain annotations:

~~~java
@NotNull
@Size(min = 1, max = 40)
private String customerId;
~~~

However, validation runs only if the Spring application has the right dependencies, configuration, and controller method wiring. If the validation dependency is missing, the method fails to activate validation, or an exception handler maps errors to the wrong status/body, the runtime API can still violate the specification.

Even when validation runs, OpenAPI constraints and business rules differ. A schema can specify `quantity` as a positive integer; business rules may also require quantity not to exceed available stock or the customer to be permitted to buy that item.

### 4.3. Regeneration Can Alter Scaffolding Unexpectedly

Upgrading the generator or templates can alter annotations, package imports, Spring Boot integrations, Jackson annotations, validation, error handling, and default content negotiation. If custom code lives inside generated files, regeneration can overwrite it. If implementation lives in a separate delegate, interface changes can break compilation; if changes affect only runtime semantics, compilation still passes.

Review generated code diffs and keep implementations separate from regenerable output.

## 5. What OpenAPI Describes Well and What Needs Additional Testing

| Topic | What OpenAPI can describe | What usually needs tests/runtime policy |
|---|---|---|
| Method/path | `GET`, `POST`, path templates | Does the provider route properly when deployed? |
| Parameters | Path/query/header/cookie and schemas | Precedence, defaults, parsing behavior |
| Request/response body | Media types and schemas | Real serializer, custom converters |
| Status codes | Declared response codes | Logic choosing status by state/error |
| Security schemes | Bearer, OAuth2, API key at API level | Token validation, scopes, authorization |
| Schemas | Types, required, enum, format, constraints | Business invariants and cross-field rules |
| Examples | Sample payloads | Does runtime return matching payloads? |
| Callbacks/webhooks | Callback operation descriptions | Delivery, retry, signing, idempotency |
| Links | Operation relationships | Actual workflows and state transitions |
| Version | API document version | Deployment compatibility across participant versions |

OpenAPI does not replace tests for timeouts, retries, caching, idempotency, transactions, ordering, eventual consistency, rate limits, or side effects if those behaviors are not modeled and tested separately.

### 5.1. A Valid Schema Does Not Prove Correct Business Rules

A schema may accept:

~~~json
{
  "quantity": 2,
  "unitPriceCents": 125000,
  "totalCents": 1
}
~~~

Every field has the right type and satisfies the schema. Yet `totalCents` does not equal `quantity` multiplied by `unitPriceCents`. JSON Schema/OpenAPI constraints do not automatically enforce all business relationships between fields. Business assertions or provider tests are required.

## 6. Gaps Between Schemas and Java/Spring Runtime Types

Generators must map schema types to language types. The mapping does not always preserve all semantics.

### 6.1. Integer, Number, Precision, and Range

An OpenAPI schema may use `integer/int32`, `integer/int64`, `number/float`, and `number/double`. A generator may map these to `Integer`, `Long`, `Float`, or `Double`. Large monetary amounts or decimals needing exact precision may not fit `Double`. Generator configurations, libraries, or custom type mappings can alter the types.

If consumers perform monetary calculations, clearly specify wire format representation, range, scale, and rounding. Do not assume every Java generator maps `number` to `BigDecimal` or every JSON parser preserves precision identically.

### 6.2. Nullable and Optional

OpenAPI 3.0 and 3.1 express nullability differently. Generator versions can also interpret required/nullable differently, such as generating nullable fields, `Optional`, or annotations. In particular, **an optional field does not automatically mean explicit `null`**.

These three JSON bodies differ:

~~~json
{"currency":"VND"}
~~~

~~~json
{"currency":null}
~~~

~~~json
{}
~~~

A plain Java DTO can erase the distinction between missing and explicit `null`. If consumers depend on presence, write JSON-level tests or model presence explicitly. Do not inspect a generated DTO alone and conclude the wire contract is protected.

### 6.3. Enums and Unknown Values

A generated enum contains only values known at generation time. When a provider adds a new enum value, older clients may fail deserialization, map to `UNKNOWN`/`null` if configured to do so, hold a raw string if the generator uses another type, or accept the value while business logic leaves it unhandled.

Enum compatibility depends on the generator, JSON library, and client code. If the provider needs enum extensibility, establish an unknown-value policy and test against older client versions.

### 6.4. Date/Time, Timezones, and Formats

A string field with `format: date-time` can map to `OffsetDateTime`, `Instant`, `LocalDateTime`, or `String` depending on generator and configuration. If the timezone is stripped or precision differs, clients can misinterpret timestamps. OpenAPI format is schema metadata; runtime serialization still needs testing with actual Jackson modules and configuration.

## 7. Serialization, Deserialization, and HTTP Behavior Can Diverge

Using the same Java DTO does not guarantee the same wire representation across modules or versions. Factors that can make output differ from the specification include Jackson naming strategies or `@JsonProperty`, `@JsonInclude` dropping `null` fields, custom serializers/deserializers, Spring `HttpMessageConverter` settings, `Content-Type` and `Accept` negotiation, charset/date-time modules/timezones, unknown-property/coercion policies, and polymorphic type metadata.

For example, a provider returns:

~~~json
{
  "orderId": "ORD-42",
  "totalCents": "250000"
}
~~~

while OpenAPI requires an integer. The server DTO may declare a `String`, allowing compilation and controller tests with mocked responses to pass. A client generated from OpenAPI may fail deserialization or coerce the string to a number depending on the library. Only testing actual HTTP responses reliably catches wire-type mismatches.

### 7.1. Content Negotiation

OpenAPI may list both `application/json` and `application/problem+json`. Yet if the provider returns `application/json` for a `422` error while the client error decoder reads only Problem Details, integration fails. Tests must verify status, `Content-Type`, and body together, not just the body schema.

### 7.2. Error Responses Need Modeling and Testing

Many APIs document only the `200` response in detail. In reality, consumers depend on `400`, `401`, `403`, `404`, `409`, `422`, and `5xx`. A generated client may throw a default exception, while mapping error codes, retries, or displaying errors is the consumer's responsibility.

If the provider returns an error envelope differing from the schema, the client may receive only a generic exception, losing business error codes. Create contract interactions for error paths the consumer actually uses.

## 8. OpenAPI Security Schemes Do Not Verify Real Access Control

Example OpenAPI:

~~~yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
security:
  - bearerAuth: []
~~~

Generators can configure clients to attach an `Authorization` header or generate server scaffolding with security annotations. That does not verify that tokens are signed by the right issuer, that audience and expiry are checked, that scopes/roles are enforced, that unauthorized users receive `403` instead of `200`, that missing/invalid tokens get the right status/error schema, or that headers are not logged or leaked.

Security behavior requires tests using synthetic tokens and real test security configurations. Do not place production tokens in contract fixtures. Contracts can check header shapes or status/error interactions, while authorization policies need dedicated provider tests.

## 9. What Do Generated Client Tests and Provider Contract Tests Check?

Distinguish the test types clearly:

| Test | Target | What it proves |
|---|---|---|
| Generated client unit test with mock | HTTP mock/server stub | Client builds requests and handles sample responses properly |
| Provider generated test from SCC | Real provider implementation in test context | Provider satisfies declared contracts |
| Pact consumer/provider verification | Consumer interaction artifact and provider | Provider is compatible with published consumer expectations |
| End-to-end/integration test | Integrated applications and infrastructure | Real flow across multiple boundaries works in test environment |

No single test replaces all the others. Client unit tests do not prove the provider; OpenAPI-based provider tests do not prove a specific client uses the API properly; end-to-end tests are broad and slow and do not pinpoint which exact interaction broke.

## 10. Supplementing with Consumer-Driven Contract Testing Using Pact

Pact is useful when the consumer defines **the interactions it actually needs**. Consumer tests call the application's HTTP client through a Pact mock server; Pact artifacts are published to Pact Broker. The provider verifier then replays interactions against the provider implementation.

~~~mermaid
flowchart TD
  C["Consumer test + production client"] --> M["Pact mock server"]
  M --> A["Pact artifact"]
  A --> B["Pact Broker"]
  P["Provider implementation"] --> V["Provider verification"]
  B --> V
  V --> R["Verification result"]
  R --> G["Compatibility/deploy decision"]
~~~

OpenAPI and Pact complement each other:

- OpenAPI describes the public API/schemas published by the provider.
- Pact describes interactions the consumer depends on.
- The Pact verifier checks that the current provider satisfies published interactions.
- The Broker stores versions/branches and verification results to coordinate deployments.

Not every field in OpenAPI needs to become a Pact expectation. Pact should focus on requests/responses the consumer uses; schema governance protects the entire public API at another layer.

### 10.1. Example Consumer Test with Pact

Conceptual Java example:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact orderIsPaid(PactDslWithProvider builder) {
    return builder
        .given("order ORD-42 is paid")
        .uponReceiving("a request for the paid order")
            .path("/v1/orders/ORD-42")
            .method("GET")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("orderId", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalCents", 125000))
        .toPact();
}
~~~

This is an illustrative DSL example; exact annotations and APIs depend on the Pact JVM/JUnit version. The consumer test must invoke the production client against the mock server to test URL, headers, serialization, deserialization, and application behavior.

Pact does not automatically read an OpenAPI document to verify the provider in this example. The contract artifact is generated from the consumer interaction. Schema conversion tools or supplemental checks may exist, but do not assume the two artifacts are identical.

## 11. Supplementing Provider Contract Verification with Spring Cloud Contract

Spring Cloud Contract is commonly used in a provider-owned workflow: the provider stores Groovy/YAML contracts, and the plugin generates provider tests and stubs. A base class wires generated tests to the appropriate Spring MVC/WebFlux or messaging target.

Example HTTP contract:

~~~groovy
Contract.make {
    description 'Get a paid order'

    request {
        method GET()
        url '/v1/orders/ORD-42'
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000
        )
    }
}
~~~

Generated provider tests must exercise the real provider implementation within the chosen boundary. They can catch nonexistent endpoints or wrong paths, incorrect response statuses/headers, missing/mistyped/wrong JSON fields, divergent error responses, serialization/configuration drift, and improperly prepared provider fixtures/states.

SCC contracts do not automatically replace OpenAPI documents. A provider can manage both: OpenAPI for public API descriptions and SCC contracts for generated verification/stubs in the workflow. Rules must prevent the two sources from conflicting.

## 12. Using OpenAPI with Contract Testing Without Two Conflicting Sources of Truth

A sound architecture must answer: which document is the source for public schemas, which records consumer interactions, and who is responsible for updates when the API changes?

| Model | Primary source | Supplemental contract testing |
|---|---|---|
| Provider-first | OpenAPI managed by provider | Provider tests validate implementation; consumer tests verify client |
| Consumer-driven | Pact interactions from consumers | Provider verifier checks interactions on the Broker |
| Spring Cloud Contract | Groovy/YAML contracts of provider | Generated provider tests and stubs JAR |

Models can be combined. For example, the provider manages OpenAPI to publish schemas, consumers produce Pacts to record specific needs, and the provider runs both OpenAPI conformance/schema checks and Pact verification. What to avoid is editing OpenAPI in one place and Pact/SCC contracts elsewhere without review and traceability.

### 12.1. What Must Update on an API Change?

When adding a `currency` field to a response:

1. Update the OpenAPI schema/example if it is a public API change.
2. Update the provider DTO/serializer.
3. Update Pact consumer interactions once a consumer starts depending on `currency`.
4. Update SCC contracts if provider-owned verification needs to check the field.
5. Regenerate clients/servers using pinned versions/templates.
6. Run consumer client tests and provider contract verification.
7. Publish new artifacts with clear version/provenance.
8. Check compatibility before deploying.

Not every change requires updating every artifact; update only artifacts whose semantics are affected. However, that decision must be intentional.

## 13. Schema Validation Does Not Replace Interaction Verification

A JSON schema validator can verify that a response has the right fields, types, enums, and required constraints. Yet it usually does not prove the complete request/response flow.

For example, a schema confirms that a `200` response has `status` and `totalCents`. It does not prove the `GET` endpoint uses the right path/query parameters, the request carries required auth headers, `404` is returned when the order does not exist, `409` is returned on state conflict, a `Location` header is returned after `POST`, the provider restricts access to the order's owner, or the request body is processed against business state properly.

**Schema tests check shape; contract interaction tests check how the two sides exchange messages.** They complement each other.

### 13.1. OpenAPI Response Examples Are Not Verification Results

An example in OpenAPI is an illustration for users and tools. It does not prove the provider returned that payload. If an example goes stale while the document remains valid, codegen may build models matching the old document while runtime has diverged.

For real evidence, tests must send requests to the implementation and assert actual responses or verify interactions from consumer contracts.

## 14. Generators and Templates Have Their Own Limits

No single generator creates identical output for every target. Output depends on the generator name (`java`, `spring`, `spring-cloud`, `webclient`, `resttemplate`, `okhttp`, etc.), selected library, generator version, OpenAPI version, schema constructs, custom templates, additional properties, type mappings, and nullable/optional settings.

A construct valid in OpenAPI may be partially supported or interpreted differently by a generator. For example, `oneOf`/`anyOf`/`allOf`, `discriminator`, callbacks, multipart, binary, `nullable`, `readOnly`/`writeOnly`, and schema composition must be tested against the exact generator version.

### 14.1. Regeneration Can Change Unrelated Code

Upgrading a generator can alter imports, annotations, nullability, and serialization wholesale. A large diff is not necessarily an API change, yet it can change runtime behavior.

A safe workflow:

1. Pin generator/plugin versions.
2. Keep configuration and custom templates in the repository.
3. Regenerate in a separate, easy-to-review change.
4. Inspect model/client/server diffs.
5. Compile and run tests on generated code.
6. Run contract verification against real providers/consumers.
7. Record the generator version in the build manifest.

Do not upgrade the generator version at the same time as an API breaking change unless necessary; isolating changes makes root causes clear.

## 15. OpenAPI 3.0/3.1 and JSON Schema Compatibility

OpenAPI 3.1 aligns its schema model more closely with JSON Schema than OpenAPI 3.0, which does not mean every generator or validator supports the entire vocabulary identically. The project must determine toolchain support for the OpenAPI version/dialect, schema keywords, `$ref` resolution, nullable conventions between 3.0 and 3.1, `oneOf`/`anyOf`/`allOf` generation, `additionalProperties`, format handling, `discriminator` mapping, and `readOnly`/`writeOnly` semantics.

If a generator ignores a keyword, generated DTOs may not fully reflect the schema. Maintain test fixtures covering key edge cases and run schema validation in CI.

## 16. Version Drift Between OpenAPI, Generated Code, and Runtime

A common failure is components coming from different revisions:

~~~text
OpenAPI revision:       commit A
Generated client:       generated from commit A
Provider deployment:    built from commit B
Consumer deployment:    built from client generated at commit A
Provider docs published: commit C
~~~

Without provenance tracking, teams can debug the wrong specification or artifact. Each build should record the OpenAPI document digest/commit, generator name/version/config, generated client/server artifact version, provider source commit and image digest, Pact consumer version/Pact revision if used, SCC contract revision/stubs artifact version if used, and test reports/verification results.

The version string in OpenAPI's `info.version` does not replace a commit SHA or artifact digest. Two documents with the same `info.version` can still differ in content without proper governance.

## 17. Compatibility Is More Than Compile Compatibility

A change can preserve compilation while breaking runtime:

| Change | Can compile pass? | Can integration break? |
|---|---|---|
| Provider changes path | Yes | Yes |
| Provider changes number to string | Yes | Yes |
| Provider returns 200 instead of 201 after POST | Yes | Yes |
| Provider drops required response header | Yes | Yes |
| Provider changes error body | Yes | Yes |
| Consumer changes Accept header | Yes | Yes |
| Provider adds enum value | Yes | Possibly |
| Provider drops field consumer uses | Yes | Yes |
| Provider changes authorization policy | Yes | Yes |
| Provider changes idempotency semantics | Yes | Yes |

Compilation only checks type compatibility inside compiled code. It does not check HTTP wire behavior between two independent binaries.

## 18. Full Example: Client Generated from OpenAPI While Provider Drifts from Schema

OpenAPI describes:

~~~yaml
totalCents:
  type: integer
  format: int64
~~~

The generated client has model:

~~~java
public class Order {
    private Long totalCents;
}
~~~

The provider implementation returns:

~~~json
{
  "orderId": "ORD-42",
  "totalCents": "250000"
}
~~~

What can happen:

1. Client code compiles.
2. Provider code compiles.
3. Provider unit tests mocking the repository return the right DTO.
4. Consumer client unit tests with numeric response fixtures pass.
5. At runtime, the provider serializes the field as a string due to a DTO/mapper/configuration.
6. At runtime, client parsing fails or performs unwanted coercion.

How to resolve:

- Capture the raw HTTP response from the provider test environment.
- Inspect the JSON token type at `$.totalCents`.
- Identify the provider DTO/serializer producing the string.
- Fix the provider to return a JSON number if OpenAPI/consumers expect a number.
- Add a provider contract test to protect the wire response.
- Test the consumer via the generated client and Pact/Stub Runner to verify mapping.
- Re-run both sides with exact versions and store verification evidence.

Do not change OpenAPI from `integer` to `string` just to make a schema-violating provider valid, unless the API intentionally changes representation and consumers upgrade on a planned schedule.

## 19. Full Example: Server Generated While Business Errors Are Wrong

OpenAPI declares `GET` order returns `200` on success, `404` with `Problem` schema when missing, and `403` with `Problem` schema when unauthorized. The server generator creates the controller interface and DTO. A developer implements:

~~~java
@Override
public ResponseEntity<Order> getOrder(String orderId) {
    return ResponseEntity.ok(orderService.getOrder(orderId));
}
~~~

If the order does not exist, the service may throw an exception. Without a `ControllerAdvice` mapping the exception, Spring may return `500` with the default error body instead of a `404` `Problem` schema. The generated interface remains valid; compilation passes; a unit test mocking the service to always return an order passes.

Provider contract tests need separate interactions:

| Provider state | Request | Expected |
|---|---|---|
| Order exists and caller owns it | `GET /v1/orders/ORD-42` | `200` + `Order` |
| Order does not exist | `GET /v1/orders/ORD-404` | `404` + `Problem` |
| Order exists but caller is unauthorized | `GET /v1/orders/ORD-42` | `403` + `Problem` |

Tests must execute controller advice, security configuration, and serializers within the boundary being protected. Do not test only the happy path.

## 20. Choosing a Test Strategy by Risk

| Risk | Appropriate check |
|---|---|
| Client serializes path/header/body wrongly | Consumer client test with HTTP mock/Pact mock server |
| Provider response has wrong schema/status | Provider contract test/SCC generated tests |
| Client and provider are incompatible | Pact provider verification or integration contract verification |
| OpenAPI document has syntax/reference errors | OpenAPI lint/validation |
| Generated code changes unexpectedly | Regeneration diff + compile/tests |
| Business validation is wrong | Provider unit/integration tests |
| Auth/scopes are wrong | Security tests + contract interactions |
| Timeout/retry/idempotency is wrong | Dedicated resilience/behavior tests |
| Misaligned deployment versions | Pact Broker Matrix/`can-i-deploy` or equivalent release policy |

OpenAPI validation, codegen, unit tests, contract tests, and end-to-end tests produce different kinds of evidence. A solid pipeline applies them according to risk rather than turning a single generation step into the sole criterion.

## 21. Recommended Pipelines for Java/Spring

### 21.1. Provider-Side Pipeline

~~~mermaid
flowchart TD
  A["Checkout provider commit"] --> B["Validate/lint OpenAPI"]
  B --> C["Generate server code if used"]
  C --> D["Compile + unit tests"]
  D --> E["Run provider contract tests"]
  E --> F["Run security/schema/error tests"]
  F --> G["Package provider artifact"]
  G --> H["Record spec digest + generator + commit"]
  H --> I["Publish immutable artifact"]
~~~

If the provider uses SCC, step E runs generated provider tests from managed contracts. If the provider verifies Pacts, step E runs the verifier against Pact artifacts resolved per policy. If using both, store results separately.

### 21.2. Consumer-Side Pipeline

~~~mermaid
flowchart TD
  A["Checkout consumer commit"] --> B["Resolve pinned OpenAPI revision"]
  B --> C["Generate/update client"]
  C --> D["Review generated diff"]
  D --> E["Compile + unit tests"]
  E --> F["Run client tests with mock/Pact"]
  F --> G["Publish Pact if applicable"]
  G --> H["Resolve provider compatibility evidence"]
  H --> I["Deployment decision"]
~~~

Generated clients must be tested with production client configuration: base URL, TLS, authentication, timeouts, error decoders, retries, and serialization. Consumer tests should invoke the exact client used by the application.

### 21.3. Never Auto-Generate from a Mutable Document Without Recording Revision

If CI downloads `latest/openapi.yaml`, two builds of the same commit can generate different clients. Pin the document artifact/version or commit; if fetched from a registry, record its digest and version. Builds must be reproducible.

## 22. Reviewing OpenAPI Changes and Contract Impact

When OpenAPI changes, reviewers should check both syntax diffs and consumer impact:

- Were any paths/methods/headers removed?
- Did required/optional flags change?
- Did nullability, types, formats, enums, or ranges change?
- Did status codes or response media types change?
- Did security requirements change?
- Did request/response examples change?
- Did schema references or discriminators change?
- Did pagination, sorting, or error semantics change?
- Which consumers use the affected fields/operations?
- Which Pact verifications/stub tests need to run?

Breaking-change analysis tools can help flag certain schema changes, yet they do not fully understand business semantics or consumer code. Combine API reviews, consumer contracts, and provider verification.

### 22.1. Adding a Field Is Not Always Non-Breaking

Adding an optional response field is usually compatible if consumers ignore unknown fields. However, clients configured with strict deserialization can fail. Adding an enum value can break older generated enums. Adding a required request field breaks older clients. Compatibility must consider both wire format and runtime client behavior.

## 23. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Remediation |
|---|---|---|
| Generated client compiles but calls 404 | Provider path/version differs from document | Contract interaction tests and check deployed routes |
| Client fails to parse response | Provider type/null/body diverges from schema | Inspect raw response, Jackson config, and provider verification |
| Client mock test passes but integration fails | Mock fixture does not represent provider | Pact/provider verification or integrated environment tests |
| Generated server compiles but returns 500 | Incomplete business logic/error mapping | Provider tests for error states |
| Generated DTO differs from expectations | Generator version/options/schema constructs | Pin config, review generated diff |
| Null field disappears | Serialization inclusion policy | Test raw JSON and nullable/optional semantics |
| New enum breaks old clients | Unknown enum policy | Compatibility policy and backward-compatible client handling |
| Date/time timezone mismatch | Generator/Jackson/timezone config | Test format/offset against raw payload |
| Incorrect 401/403 | Security wiring differs from spec or policy | Provider security tests |
| Error decoder ignores Problem Details | Different Content-Type/body schema | Contract error responses |
| OpenAPI lint passes but API fails | Lint only checks document | Runtime contract verification |
| Generated server tests pass but consumer breaks | Different consumer expectation or overly broad mock tests | Pact/consumer contracts and client integration |
| Regeneration produces massive diff | Generator/template version changed | Pin versions, isolate generator upgrades |
| Both sides generated from same spec still fail | Wrong specification or runtime drift | Check spec against consumer needs and provider behavior |

## 24. Checklist: Is Generating One Side Enough?

### Specification and Provenance
- [ ] OpenAPI document is versioned or pinned by digest.
- [ ] Version/dialect and `$ref` references are validated.
- [ ] Generator version, library, and options are recorded.
- [ ] Required/nullable/enum/format fields are reviewed.
- [ ] Error responses and security schemes are adequately described.

### Generated Client
- [ ] Client code is regenerated from the exact spec revision.
- [ ] Serialization/deserialization is tested with realistic payloads.
- [ ] Base URL, auth, TLS, timeouts, and error decoders are configured.
- [ ] Consumer tests invoke the production client via mock/Pact server.
- [ ] Evidence exists that the real provider satisfies required interactions.

### Generated Server
- [ ] Generated interface/controller is not confused with business implementation.
- [ ] Validation, security, exception mapping, and serializers are configured.
- [ ] Provider tests run the real implementation.
- [ ] Happy paths, error paths, headers, and content types are tested.
- [ ] Contract tests use isolated fixtures/states.

### Two-Sided Compatibility and CI
- [ ] OpenAPI changes are reviewed for impact.
- [ ] Pact or SCC is used to check relevant interactions.
- [ ] Pact Broker/stubs artifacts have immutable versions and provenance if used.
- [ ] Consumer/provider verification results are stored.
- [ ] Builds do not rely on mutable `latest` documents or generated code.
- [ ] Tests cover non-schema risks such as retry/idempotency/auth when needed.
- [ ] Deploy gates verify the exact consumer and provider versions.

## 25. References

- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [OpenAPI Generator documentation](https://openapi-generator.tech/docs/usage/)
- [OpenAPI Generator — Java generators](https://openapi-generator.tech/docs/generators/java/)
- [OpenAPI Generator — Spring generator](https://openapi-generator.tech/docs/generators/spring/)
- [Pact — Getting started and matching](https://docs.pact.io/getting_started/matching)
- [Pact JVM — Consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact JVM — Provider JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)

Generator options, server templates, JSON Schema/OpenAPI support, and framework integrations change across releases. Consult the documentation for the exact pinned versions in your project; do not assume that every keyword allowed by the OpenAPI specification produces the same Java type or runtime behavior across all generators.

---

**Conclusion:** Generating only a client from OpenAPI produces API-calling code based on a document; generating only a server produces adapters/interfaces for the provider to implement. Neither proves that two independent applications are compatible at runtime. OpenAPI validation protects specification quality, generated-code tests protect codegen output, and Pact/Spring Cloud Contract provider verification tests interactions between consumer and provider. Combining these layers with version pinning, isolated fixtures, error/security path testing, and CI provenance helps Java/Spring teams catch spec drift and breaking integrations before deployment.

# Role of OpenAPI, JSON Schema, AsyncAPI, and Specification Validation Tools

In a Java/Spring system with multiple consumers and providers, the question "Are both sides compatible?" cannot be answered solely by an API description file or a single test calling an endpoint. **Specifications** help both sides agree on the shape, protocol, and capabilities of an interface; **contract testing** turns necessary agreements into executable checks; **specification validation tools** catch definition errors and compatibility-breaking changes early.

Three types of specifications appear frequently in this work:

- **OpenAPI:** describes HTTP API interfaces, including endpoints, methods, parameters, requests, responses, status codes, headers, and security options.
- **JSON Schema:** describes the structure and constraints of JSON data; can be used standalone or as schema components within interface specifications.
- **AsyncAPI:** describes asynchronous and message-driven communication, including channels, send/receive operations, messages, payloads, and protocol/broker details.

In this module practicing contract testing with Pact, Pact Broker, and Spring Cloud Contract, all three provide a design language and data source for testing. They do not directly replace consumer tests, provider verification, stubs, or business-state testing.

## 1. Distinguishing Specifications, Contracts, and Test Evidence

Four related but non-identical items must be distinguished:

| Item | What Does It Tell Us? | Example |
|---|---|---|
| **Specification** | How an API or message is designed/published | `openapi.yaml`, reservation JSON Schema, `asyncapi.yaml` |
| **Interaction contract** | Which requests/responses or messages a consumer actually depends on | Pact interaction "reserve 2 units of SKU-451 when in stock" |
| **Specification check** | Whether the specification file is valid, clear, and follows conventions | OpenAPI validator, Spectral, JSON Schema validator, AsyncAPI parser |
| **Implementation verification** | Whether the real application fulfills what was described | Pact provider verification, Spring Cloud Contract generated tests, HTTP conformance tests |

For example, an OpenAPI file may declare that `POST /api/reservations` can return `201` with JSON containing a string `reservationId`. That file **does not prove** Spring Boot actually returns `201`, much less prove the system successfully reserves stock.

Conversely, a Pact test checking a single `201` interaction only proves the described interaction is performed correctly by the verified provider version. It **does not prove every endpoint** matches OpenAPI, every error branch is tested, or concurrency and idempotency work properly.

An overall view:

```mermaid
flowchart TD
    A[API/message specification] --> B[Lint and structural checks]
    A --> C[Sample data schema checks]
    A --> D[Compatibility change analysis]
    E[Consumer implementation] --> F[Consumer contract test / stub test]
    F --> G[Interaction contract]
    G --> H[Provider verification]
    I[Provider implementation] --> H
    I --> J[Business and stateful tests]
    B --> K[CI/CD gate]
    C --> K
    D --> K
    H --> K
    J --> K
```

Each arrow produces a different kind of evidence. The quality of contract testing comes from choosing the right evidence for the right kind of commitment.

## 2. OpenAPI Describes HTTP Interfaces

The OpenAPI Specification (OAS) describes HTTP APIs in a machine-readable way. A document typically includes:

- `info`: API name, version, and related metadata.
- `servers`: sample server addresses or published environments.
- `paths` and operations like `get`, `post`: resources, methods, and parameters.
- `requestBody`: media types and schemas for request payloads.
- `responses`: status codes, headers, and response schemas per state.
- `components`: reusable schemas, parameters, responses, and security schemes.
- `security`: how authentication/authorization requirements are described at the interface contract level.

Example of a condensed **OpenAPI 3.1** specification for the Inventory Service:

```yaml
openapi: 3.1.0
info:
  title: Inventory Reservation API
  version: 1.2.0
servers:
  - url: https://inventory.example.test
paths:
  /api/reservations:
    post:
      operationId: createReservation
      summary: Reserve available inventory
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ReserveRequest'
      responses:
        '201':
          description: Reservation created
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Reservation'
        '409':
          description: Insufficient stock
          content:
            application/problem+json:
              schema:
                type: object
                required: [type, title, status, code]
                properties:
                  type:
                    type: string
                    format: uri
                  title:
                    type: string
                  status:
                    type: integer
                    const: 409
                  code:
                    type: string
                    const: INSUFFICIENT_STOCK
components:
  schemas:
    ReserveRequest:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
    Reservation:
      type: object
      required: [reservationId, status]
      properties:
        reservationId:
          type: string
        status:
          type: string
          enum: [RESERVED]
```

This specification answers several important questions: what JSON the consumer sends, which statuses the provider may return, what structure the success response has, which code indicates insufficient stock, and which fields are required. Some tools can generate documentation, SDKs, or skeletons from it.

However, OpenAPI does not by itself prove:

- Whether the Inventory Service actually saves the reservation before returning `201`.
- If inventory decreases due to concurrent calls, whether `status=RESERVED` still reflects reality.
- Whether sending the same `Idempotency-Key` twice reserves stock twice.
- Whether the provider actually returns `409` with concrete data when out of stock.
- Whether real authentication actually blocks unauthorized access as documented.

Those behaviors require contract interactions with defined preconditions, provider tests, or additional integration tests.

### 2.1. OpenAPI Describes Each Status and Media Type

Each status can have a different schema. For example, `201` uses `application/json` while `409` uses `application/problem+json`. If a real consumer only handles plain JSON errors, the provider switching to Problem Details is a change that can break the client even though both bodies are JSON.

The specification should list enough responses for which the consumer has handling branches—especially validation errors, insufficient stock, version conflicts, authentication, and rate limits. Do not document only the happy path and assume all errors share the same shape.

### 2.2. Mind OpenAPI Versions and Schema Dialects

OpenAPI 3.0.x and OpenAPI 3.1 differ in how schemas are expressed:

- OpenAPI **3.1** aligns its Schema Object model with JSON Schema 2020-12 under the OAS 3.1 dialect; JSON Schema keywords such as `const` can be used in appropriate contexts.
- OpenAPI **3.0.x** uses a schema subset close to, though not identical with, standard JSON Schema; keywords and ways to express null have specific limitations. `nullable: true` is common in 3.0, whereas 3.1 can express a nullable type via `type: [string, 'null']`.
- Do not use a validator that only understands OAS 3.0 to declare a 3.1 document invalid; likewise, do not copy arbitrary JSON Schema 2020-12 into OpenAPI 3.0 and assume all tools support it.

The version of the specification file and the execution version of the validation tool must be compatible. This is crucial when upgrading OpenAPI Generator, validators, or schema-processing libraries in pipelines.

## 3. JSON Schema: A Language for Expressing Data Constraints

JSON Schema focuses on **whether a JSON instance satisfies declared constraints**. It can be used independently of HTTP: JSON responses, configuration, event payloads, fixtures, or data exchanged between components.

Example of a standalone schema following **JSON Schema Draft 2020-12**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/inventory/reserve-request.json",
  "type": "object",
  "required": ["sku", "quantity"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "warehouseId": {
      "type": ["string", "null"]
    }
  },
  "additionalProperties": false
}
```

This schema rejects bodies missing `sku`, bodies with `quantity` as a string, quantity values of 0 or above 100, and unknown fields when `additionalProperties: false` applies. It also allows `warehouseId` to be a string or JSON null when present.

Notable points:

| Keyword | Condition Expressed | Example Error It Can Catch |
|---|---|---|
| `type` | JSON type | `quantity: "2"` instead of an integer |
| `required` | Member must be present on object | Missing `sku` |
| `minimum` / `maximum` | Numeric bounds | `quantity: -1` |
| `minLength` / `pattern` | String length and regex format | Empty SKU or invalid syntax |
| `enum` / `const` | Set of values or single value | `status: UNKNOWN` |
| `items` | Schema for array elements | Array items containing malformed objects |
| `additionalProperties` | Policy for properties outside `properties`/`patternProperties` | Body has unknown fields when schema forbids them |
| `oneOf` / `anyOf` / `allOf` | Combining schemas | Payload matches no message variant |
| `$ref` / `$defs` | Reusing schemas | Repeating one definition in multiple places |

### 3.1. Common Misconceptions When Validating JSON Schema

**`required` does not mean non-null.** A property present on an object with value `null` is still present; if the schema should reject null, restrict `type` or apply suitable constraints.

**`properties` does not automatically block unknown fields.** Without further constraints, JSON Schema normally permits unlisted fields. This can help extensibility, though you must decide whether it suits a specific request, response, and consumer.

**`format` requires understanding validator capabilities.** Declaring `format: date-time` or `format: email` may be treated as an annotation by some validators unless corresponding assertion support is enabled. Do not assume every tool performs deep format checks just because `format` appears in the schema.

**Schema only sees what the instance contains.** It can match the structure of `reservationId`, but cannot query a database to check whether the ID was persisted. It can verify a syntactically valid timestamp, but cannot prove a reservation expires at the exact business-defined moment.

### 3.2. Schema-Valid Data Can Still Be Business-Invalid

For instance, both JSON objects below have `sku: string` and `quantity: integer`:

```json
{"sku":"SKU-451","quantity":2}
```

```json
{"sku":"SKU-451","quantity":20}
```

If only 5 units remain for the SKU, the second request cannot reserve stock regardless of whether it is below or above `maximum: 100`. This failure depends on **the current state of the provider** and needs tests with an appropriate provider state.

For monetary data, type `integer` does not tell whether the unit is VND, cents, or something else. For status codes, `enum` does not say whether transitioning from `RESERVED` to `CONFIRMED` is valid. Schema checks are a useful guard layer, but do not replace semantic and stateful testing.

## 4. AsyncAPI: Contracts for Asynchronous Channels and Messages

For Kafka, RabbitMQ, MQTT, or WebSocket systems, the integration boundary may be events/messages rather than an HTTP request/response pair. **AsyncAPI** helps describe channels/addresses, messages, payload schemas, servers, and send/receive capabilities.

Example: Inventory Service emits a `ReservationCreated` event after creating a reservation. Illustrated in **AsyncAPI 2.6**:

```yaml
asyncapi: '2.6.0'
info:
  title: Inventory Events API
  version: '1.0.0'
servers:
  local:
    url: kafka://broker.example.test:9092
    protocol: kafka
channels:
  inventory.reservation.created:
    description: Reservation successfully created
    publish:
      operationId: publishReservationCreated
      message:
        name: ReservationCreated
        contentType: application/json
        payload:
          type: object
          required: [eventId, reservationId, sku, quantity]
          properties:
            eventId:
              type: string
            reservationId:
              type: string
            sku:
              type: string
            quantity:
              type: integer
              minimum: 1
```

In **AsyncAPI 2.x** semantics, `publish` and `subscribe` describe actions of **the application being specified**. The example above depicts Inventory Service publishing the event; Order Service is a subscriber that must handle that event. Do not confuse `publish` with the Kafka broker being the publisher or define it from an arbitrary reader's viewpoint.

**AsyncAPI 3.x changes the description structure** compared to 2.x, notably separating channels and operations along with `send`/`receive` actions. Therefore, when taking examples, using tools, or migrating documents between versions, clearly specify the AsyncAPI version and do not mix 2.x and 3.x syntax.

### 4.1. Message Schemas Are Not Enough for Event-Handling Contracts

The `ReservationCreated` schema may require `eventId`, `reservationId`, `sku`, and `quantity` to have the right types. Yet the consumer also needs to know:

- Can events be delivered more than once? How is `eventId` used for deduplication?
- Is ordering guaranteed between `ReservationCreated` and `ReservationCancelled`?
- When message processing fails, does the broker or application retry or route to a dead-letter message?
- Does `reservationId` already exist in data when the event is emitted?
- Does the producer send the event reliably once after the transaction, or is there risk of lost events if publishing before/after commit is uncoordinated?
- Will a new field in the payload break a consumer using a strict deserializer?
- Within which tenant scope is the event published, and which headers are needed for tracing or authorization?

Some details can be documented in AsyncAPI or protocol bindings. However, rules around delivery, ordering, transactions, deduplication, and side effects require **integration testing with the broker or real processing layer**, rather than being inferred from a payload's field types.

### 4.2. Example Event Consumer in Spring

A Spring Kafka handler might deserialize the event into a DTO:

```java
record ReservationCreated(
    String eventId,
    String reservationId,
    String sku,
    int quantity
) {}

@Component
class ReservationCreatedListener {

    private final OrderProjectionService projectionService;

    ReservationCreatedListener(OrderProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @KafkaListener(topics = "inventory.reservation.created",
                   groupId = "order-service")
    void onReservationCreated(ReservationCreated event) {
        projectionService.applyReservationCreated(event);
    }
}
```

The example focuses on the consumer role; serializer/deserializer config, authentication, DLQ, and retries are omitted. Schema tests can confirm incoming JSON contains required fields. Another test must confirm `applyReservationCreated` does not update the projection twice when the same `eventId` is re-delivered, if that is a business commitment.

## 5. How Are the Three Specifications Related?

| Criterion | OpenAPI | JSON Schema | AsyncAPI |
|---|---|---|---|
| Primary subject | HTTP APIs and operations | JSON data instances | Asynchronous APIs, channels/messages/operations |
| Protocol description | HTTP methods, paths, parameters, statuses, headers | Does not describe HTTP or brokers | Brokers/protocols, channels, operations, and bindings |
| Payload description | Schemas in requests/responses | Schema is the primary goal | Schemas in message payloads |
| When to use | REST/HTTP APIs between consumer and provider | Payload validation, fixtures, configuration, messages | Kafka/RabbitMQ/MQTT or event-driven systems |
| Strengths | Thoroughly describes HTTP interfaces and generates docs/clients | Constrains JSON types, structure, and values | Describes message flows and asynchronous communication rules |
| What it does not prove | Correct server execution and business state | System behavior, side effects, ordering | Actual delivery, ordering, retries/deduplication, business logic |
| Typical tools | OpenAPI parser/validator, Spectral, openapi-diff | JSON Schema validator, e.g., matching Java libraries | AsyncAPI parser/CLI, Spectral rulesets for AsyncAPI |

Do not equate "having a JSON Schema" with "having an HTTP contract," because JSON Schema does not know which endpoint receives the request or which status accompanies the body. Nor should you use OpenAPI to describe every event-driven concern simply because both use JSON payloads.

If an organization has both HTTP APIs and Kafka events, it can use OpenAPI for HTTP and AsyncAPI for messages. Shared payload parts need an owner and schema synchronization mechanism to prevent diverging definitions; do not assume a `$ref` written for one tool will be understood identically by another across every dialect.

## 6. Layers of Specification Checking: Do Not Call Everything a "Contract Test"

The phrase "validate API" is often used for very different operations. Name each verification gate clearly:

### 6.1. Parsing and Specification Structure

Checks whether the document has valid YAML/JSON syntax, valid version, valid OpenAPI/AsyncAPI structure, and resolvable `$ref`s. For instance, a file with `openapi: 3.1.0` missing `info.version` will fail OAS structural requirements.

**Evidence gained:** the specification file can be parsed and conforms to structural rules. **Not yet proved:** that the real API exists or behaves correctly.

### 6.2. Linting and Design Conventions

Linters evaluate team-chosen rules: `operationId` must be present, paths must be consistent, endpoints have clear error responses, schema names follow conventions, and examples exist on key endpoints.

A linter can report design issues even when a file is specification-valid. For instance, OpenAPI does not require every operation to have an `operationId`, yet a team can enforce it to generate stable SDKs.

**Evidence:** specification follows conventions. **Not yet proved:** client/server run correctly.

### 6.3. Validating Sample or Real Data Against Schemas

Use a JSON Schema validator or OpenAPI/AsyncAPI-based tool to check requests, responses, fixtures, and event payloads. With `quantity: 2`, the schema allows a positive integer; with `quantity: "two"`, the validator can reject it.

**Evidence:** tested data matches the corresponding schema. **Not yet proved:** side effects, authorization, pagination, and business state are right.

### 6.4. Analyzing Changes Between Two Versions

A diff tool compares a **baseline** and a **candidate** OpenAPI/schema to detect potentially compatibility-breaking changes: removing an endpoint, adding a required request field, dropping a response field needed by consumers, or changing types or media types.

**Evidence:** the tool detected structural changes per its rule set. **Not yet proved:** all real consumers remain compatible, since behavior, data, and concrete deserialization also matter.

### 6.5. Checking Implementation Conformance

Conformance/contract testing sends requests or emits messages through the real application, then compares against the specification or expected interactions. For example, an API declares response `201 application/json`, yet the controller returns `text/plain`: static file linting misses this bug, whereas tests against the real server catch it.

### 6.6. Checking Multi-Step Behavior

Invariants such as "replaying the same key does not deduct stock twice" or "the same `eventId` is not processed twice" require fixtures and multiple calls/messages. These are supplementary **integration/scenario tests**, not merely schema validation operations.

## 7. Common Tools and How to Choose

Tool names below are illustrative examples for functional categories; compatible versions and dialect support must be verified in your specific project.

| Tool / Tool Category | Suitable Work | Limitations to Remember |
|---|---|---|
| **OpenAPI parser/validator** | Reads and checks OpenAPI docs, references, structure | Does not call provider to prove behavior |
| **Spectral** | Lints OpenAPI or AsyncAPI against rulesets | Conventions are defined by ruleset; not provider verification |
| **openapi-diff / breaking-change analyzers** | Compares two HTTP specification versions | Does not capture all client semantic dependencies |
| **OpenAPI Generator** | Generates SDKs, models, and server skeletons from OAS | Generated code does not guarantee real API obeys the contract |
| **JSON Schema validator** | Checks JSON fixtures and payloads | Must pick matching draft, format assertions, and `$ref` handling |
| **AsyncAPI parser / AsyncAPI CLI** | Validates, processes AsyncAPI docs and may generate docs/code depending on tool | Does not verify broker ordering/delivery |
| **Pact JVM** | Interaction-based consumer tests and provider verification | Covers only interactions that have been written |
| **Pact Broker** | Stores Pacts, verification results, versions, and supports `can-i-deploy` | Does not run tests for CI; unaware of undescribed commitments |
| **Spring Cloud Contract Verifier/Stub Runner** | Generates provider tests and consumer stubs from contracts | Valid stubs do not prove real provider compatibility without running generated tests |

The same tool may serve multiple purposes, but you should name the exact **kind of evidence** produced by each run. A "spec valid" message should not be interpreted as "provider compatible."

## 8. Example: From OpenAPI to Contract Testing with Pact

Suppose Order Service uses only part of the Inventory API. OpenAPI publishes many endpoints, yet the client only calls `POST /api/reservations` and needs two branches:

- Reservation created successfully: `201`, JSON response with `reservationId` and `status=RESERVED`.
- Insufficient stock: `409`, `application/problem+json`, and error code `INSUFFICIENT_STOCK`.

The consumer can create two Pact interactions for these two branches. Example error interaction, omitting imports to focus on the contract:

```java
@Pact(consumer = "Order Service", provider = "Inventory Service")
RequestResponsePact insufficientStock(PactDslWithProvider builder) {
    return builder
        .given("SKU-451 has zero units available")
        .uponReceiving("a reservation request when stock is empty")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-451")
            .integerValue("quantity", 2))
        .willRespondWith()
        .status(409)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "INSUFFICIENT_STOCK"))
        .toPact();
}
```

This is a consumer-driven Pact JVM example. Consumer tests run the real `InventoryClient` against the Pact mock server to verify requests, response mapping, and error handling. Provider verification sets up state `SKU-451 has zero units available`, calls the real Inventory Service application, and checks the response.

The verification layers work together as follows:

1. **OpenAPI validator:** specification has valid endpoint, statuses, and schema syntax/structure.
2. **Linter:** team included `operationId`, error responses, and naming conventions per policy.
3. **OpenAPI diff:** if `409` or response structure changes in the spec, the pipeline flags it.
4. **Pact consumer test:** `InventoryClient` sends the right request and reads the described error code.
5. **Pact provider verification:** Inventory Service actually returns the expected response when stock is empty.
6. **Provider integration test:** when returning an error, stock truly does not decrease; this test inspects post-request state.

No single layer replaces all the others. On the other hand, avoid repeating the same assertion without increasing defect-detection power; choose based on risk and truly critical interactions.

## 9. How Does Spring Cloud Contract Combine with Specifications?

For Java/Spring teams wanting the provider to own contracts and publish stubs, Spring Cloud Contract (SCC) is an option. A Groovy contract for the success scenario:

```groovy
Contract.make {
    description "Reserve two units of available stock"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-451",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-451",
            status: "RESERVED"
        )
    }
}
```

In this workflow:

- The provider reviews contracts alongside Spring source code.
- SCC Verifier generates tests verifying the provider app meets the described interaction.
- SCC can produce versioned stub artifacts.
- The consumer runs `Stub Runner` with the appropriate artifact to test its adapter without starting the real provider.
- OpenAPI can still serve as the published HTTP specification, linted/diffed separately.

Note that **SCC contracts and OpenAPI do not stay automatically synchronized just because they describe the same endpoint**. Teams must designate a single source of truth or a review process verifying both forms reflect the same interface. If auto-generating contracts from specifications, verify the converter tool's scope and quality; do not assume every business rule converts cleanly.

## 10. Checking Compatibility-Breaking Changes from the Consumer's Perspective

A diff tool is helpful because it catches transformations reviewers might miss. Yet the concept of "breaking change" depends on **data direction** and how clients use the API.

| Candidate Change | Common Risk | Additional Verification Needed |
|---|---|---|
| Removing endpoint or changing method | Old consumers cannot call it | Which endpoints are still used |
| Adding required field in request | Old clients do not send enough data | Whether fallback/default and migration exist |
| Narrowing accepted request values | Previously valid requests may be rejected | Actual consumer input data |
| Dropping response field read by consumer | Deserialization or business branch breaks | Pact/consumer tests with real versions |
| Changing `quantity` type from integer to string | Client DTO incompatible | How Jackson/client SDK deserializes |
| Adding optional field to response | Usually compatible with clients ignoring unknown fields | Whether any client rejects unknown fields |
| Adding enum value to response | Consumers using exhaustive switches may break | Actual consumer branching |
| Changing `application/json` to another media type | Client rejects new representation | `Accept` headers, mappers, and error handlers |
| Changing meaning of `status=RESERVED` while keeping schema | Schema diff may miss it | Business tests and semantic agreements |
| Changing `amount` unit while keeping `integer` | Wrong monetary amount; diff usually misses it | Unit rules and regression tests |

For AsyncAPI messages, consider changes like deleting channels, renaming topics, dropping payload fields required by consumers, changing message codes, or altering event ordering or delivery policies. Some faults are caught by schema diffing; behavioral changes require integration testing.

### 10.1. Is "Adding a Field" Always Compatible?

No. For instance, adding `discount` to a JSON response normally causes no error if consumers ignore unknown fields, yet a client configured with strict deserialization can fail. In the reverse direction, adding a **required field to a request** usually breaks older consumers immediately.

Suddenly enabling `additionalProperties: false` on a request schema can reject previously accepted payloads. Tightening unknown-field policy on a **response** can also affect consumers differently depending on who validates and how the client handles payloads.

Therefore, diff results should be treated as important review signals, not final verdicts on compatibility with every consumer.

### 10.2. Versioning Contracts and Artifacts

At least three version layers must be distinguished:

- **Specification version:** the OpenAPI/AsyncAPI/JSON Schema dialect version used to read the file, e.g., `openapi: 3.1.0`.
- **API or message version:** the interface version integrators use, e.g., `info.version: 1.2.0` or event schema version.
- **Build/commit version:** version of consumer/provider code, Pact artifacts, provider verification results, or stub artifacts fed into CI/CD.

Specification version is not application version. Changing `openapi: 3.0.3` to `3.1.0` changes document representation; it does not automatically mean the HTTP API bumped to a new business version. Similarly, a file named `reservation-v2.json` does not prove the real provider version already supports v2.

## 11. Embedding Checks into CI/CD

An effective pipeline layers checks by cost and detection timing:

```mermaid
flowchart TD
    A[Pull request modifying API or contract] --> B[Parse and validate OpenAPI / AsyncAPI / JSON Schema]
    B --> C[Lint against team conventions]
    C --> D[Diff against supported baseline]
    D --> E[Schema tests for fixtures and payloads]
    E --> F[Consumer tests with Pact mock or SCC stub]
    F --> G[Provider verification / generated tests]
    G --> H[Critical stateful and integration tests]
    H --> I[Evaluate version compatibility before deploy]
    I --> J[Deploy and monitor drift]
```

With two separate repositories, not every job has to run in the same pipeline:

- **Specification pull request:** parse, lint, diff, and validate sample data.
- **Consumer CI:** use the specification to generate/check clients if needed; run integration tests with Pact mocks or published stubs; publish Pact with consumer version/commit.
- **Provider CI:** fetch matching Pacts or run SCC generated tests, build isolated test data, verify the provider, and publish results.
- **Before deployment:** with Pact Broker, use `can-i-deploy` based on version and target environment data; with SCC or spec-driven workflows, use compatibility gates and tests per organizational process.
- **After deployment:** record deployed versions and monitor response codes, schema mismatches, deserialization errors, and message processing failures.

Gates can be described in pseudocode as follows:

```text
On pull request:
  validate_spec(openapi_or_asyncapi_file)
  lint_spec(team_rules)
  compare_spec(baseline, candidate)
  validate_fixtures_against_schema()

On consumer build:
  run_consumer_contract_tests()
  publish_pact_with_consumer_version()  # if using Pact

On provider build:
  run_provider_verification_or_scc_generated_tests()
  run_stateful_tests()
  publish_verification_with_provider_version()  # if using Pact

Before deployment:
  check_compatibility_for_target_environment()
  deploy_only_after_required_gates_pass()
```

This is a process description, not a ready-to-run script. Each team must select version-appropriate CLIs/plugins and explicitly declare paths, baseline sources, branches, versions, and environments.

### 11.1. The Baseline Must Be an Actually Supported Version

When diffing APIs, comparing the candidate only against the latest commit on a branch can miss changes that break consumers running an older supported version. The baseline may be the version currently deployed in production or a list of versions guaranteed compatible. For events, also account for subscribers not yet upgraded, since producers and consumers may deploy independently.

### 11.2. Managing False Positives and False Negatives

A linter may flag a convention inapplicable to that API; a diff tool may mark a structural change as breaking even though consumers do not use the changed field. Conversely, tools can miss a change in the meaning of an error code.

Review exceptions with justification, recording the exempted rule and a re-review date. Never disable entire rule sets or bypass compatibility gates simply because of one unclassified warning.

## 12. Data Isolation, Fixtures, and Verification Environments

Validators generally do not need a database: they can inspect schemas and JSON samples locally. However, when running **provider verification against a Spring application**, preconditions must be controlled for stable results.

For example, the Pact interaction "SKU-451 has 5 units" must have a provider state preparing that data before each verification:

```java
@State("SKU-451 has five units available")
void sku451IsAvailable() {
    inventoryTestFixture.replaceAvailable("SKU-451", 5);
}
```

`inventoryTestFixture` is a test utility built by the project, not a Pact API. It must be able to reset data and avoid conflicts across parallel runs. For message-emitting tests, isolated topics/queues or consumer groups are needed where appropriate, along with deterministic message data and retry/dead-letter controls.

Fixtures for schema tests should include:

- Valid payloads on the success path.
- Payloads with wrong types, missing fields, out-of-range numbers, or invalid enum values.
- Error responses with the error code and `Content-Type` the client requires.
- Valid events and events missing required fields.
- Still-supported legacy payload versions, to verify reading older data after schema evolution.

Do not use real customer data, credentials, tokens, or PII in committed fixtures. Passing validation against fixtures is useful evidence, yet if fixtures were built from the same mistaken assumptions as the schema, both may "match" while the real provider still does not conform; combine with tests calling the real application.

## 13. Strategy by API Type and Ecosystem

### 13.1. Internal HTTP APIs

Teams owning consumers and providers can coordinate closely. Use OpenAPI to publish interfaces and run static checks, Pact when tracking specific expectations across multiple consumers, or Spring Cloud Contract when the provider wants to manage contracts and publish stubs. Provider verification ensures both sides have matching evidence.

### 13.2. Public HTTP APIs

OpenAPI is typically the primary publishing source for external clients. Versioning, migration docs, lint/diff, and provider conformance tests are needed. Pacts from known partners can add evidence, though they do not represent all public clients, especially unknown consumers.

### 13.3. Third-Party APIs

You usually cannot run provider verification in a vendor's pipeline. Use vendor-provided OpenAPI/JSON Schema to validate adapters and fixtures, supplemented by consumer-side mock/stub tests and sandbox smoke tests if available. Monitor vendor changelogs and drift. Do not claim provider compatibility merely because client tests pass against mocks you wrote yourself.

### 13.4. Internal Event-Driven Systems

Use AsyncAPI to publish channels, payloads, and message conventions; use schema validation for data, plus consumer/producer contract tests and broker integration tests. Commitments such as ordering, deduplication, outbox, at-least-once processing, and partitioning must be expressed and verified separately.

## 14. Common Design and Tool-Usage Mistakes

**Equating a valid specification with a compatible provider.** An OpenAPI file can pass linters while the Spring controller returns a different schema or status. Run tests against the real provider.

**Treating Pact as a complete copy of OpenAPI.** Pact reflects interactions described by consumers; it does not automatically verify every endpoint or every option in documentation.

**Assuming JSON Schema proves business logic.** `quantity >= 1` does not prove stock is available, pricing is right, or transactions update properly. Stateful invariants require other tests.

**Failing to pin specification and validator versions.** Upgrading from OpenAPI 3.0 to 3.1 or AsyncAPI 2.x to 3.x can cause existing tools to misunderstand new constructs.

**Letting OpenAPI, SCC contracts, and Pacts drift apart.** If maintaining multiple contract forms for the same boundary, assign an owner and cross-checking process.

**Over-constraining response payloads.** Not every JSON field is an actual consumer need. Overly strict schemas or tests comparing every dynamic value can fail when the provider makes compatible field additions.

**Skipping negative and error cases.** Checking only `200/201` responses fails to catch consumers mishandling `409`, `422`, `429`, or invalid event payloads.

**Failing to check compatibility by data direction.** Adding a required field to a request differs from adding a field to a response. Producers and consumers have different roles with messages; evaluation must account for who sends and who reads.

**Using shared test data.** Unstable provider states and integration tests create false alarms, eroding team trust in contract tests.

**Generating a client and assuming it matches the provider.** A generated client only reflects the input specification and generator capabilities; if the provider diverges from docs, runtime tests remain necessary.

## 15. Selection Workflow and Adoption Checklist

When starting a new integration in a Java/Spring project, proceed in this order:

1. **Identify protocol and boundary.** HTTP request/response or asynchronous messages? Who is consumer, who is provider/producer?
2. **Choose the appropriate specification.** OpenAPI for HTTP; AsyncAPI for channels/messages; JSON Schema for JSON payloads. Lock down version and dialect from the start.
3. **Assign ownership.** Who reviews schemas, error codes, statuses, event names, compatibility rules, and deprecation schedules?
4. **Add parsing, validation, and linting.** Ensure files have valid structure, valid references, and follow conventions.
5. **Add fixture tests.** Test valid and invalid payloads, especially fields consumers depend on.
6. **Add breaking-change analysis.** Compare against a truly still-supported baseline and classify warnings.
7. **Write interaction tests.** Pact or SCC for critical request/responses; for messages, test publisher/subscriber at observable boundaries.
8. **Verify against the real application.** Build isolated provider states, run verification, and check real responses/events along with critical postconditions.
9. **Tie artifacts to versions.** Contracts, stubs, specs, verification results, and builds must trace back to the exact commit and environment.
10. **Set CI/CD gates and monitoring.** Block releases when required evidence fails; monitor changes uncovered by tests after deployment.

Before considering a contract ready, self-check:

- [ ] Clearly understand when to use OpenAPI, JSON Schema, and AsyncAPI.
- [ ] Specification version and schema dialect are explicitly recorded.
- [ ] Specification files are parsed/validated; `$ref` errors are detected.
- [ ] Linters enforce team conventions with clear ownership.
- [ ] Valid and invalid fixtures exist for critical payloads.
- [ ] Diffs compare against supported baselines, not just arbitrary commits.
- [ ] Consumer tests run through real clients or adapters, not just DTO checks.
- [ ] Provider verification or generated provider tests run against the real application when you control the provider.
- [ ] Additional tests cover state, idempotency, retries, ordering, and authorization when business rules require.
- [ ] Contracts, stubs, and verification results are versioned for deployment decisions.
- [ ] No tokens, user info, or production secrets are stored in fixtures/contracts.
- [ ] Team understands which mismatches static validation **cannot** detect.

**OpenAPI, JSON Schema, and AsyncAPI provide a language for describing contracts at different boundaries; validation/lint/diff tools keep those descriptions valid and evolving under control.** Pact and Spring Cloud Contract add evidence that real consumer and provider code fulfill committed interactions. When these layers are properly combined and integrated into CI/CD with isolated data and traceable versions, teams catch integration-breaking changes earlier without mistaking a valid spec file for a working system.

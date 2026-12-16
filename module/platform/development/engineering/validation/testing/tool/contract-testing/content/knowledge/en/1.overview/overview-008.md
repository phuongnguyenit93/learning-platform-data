# Distinguishing Contracts, API Documentation, and Data Schemas

In a Java/Spring system with multiple communicating services, a small change on the provider side can break an application using that service (the consumer). For example, the consumer calls `GET /customers/42` and reads the `displayName` field; if the provider renames that field to `name`, the consumer can fail even though the endpoint still returns HTTP 200. Contract testing helps catch this kind of incompatibility before versions are deployed together.

When building contract tests, three concepts frequently appear side by side: **contracts**, **API documentation**, and **data schemas**. They are related and are sometimes stored in the same file, yet they answer different questions. Understanding the boundary between them helps teams pick the right tools, write sufficient tests, and avoid mistaking good documentation for proof that two services are truly compatible.

Within this lesson, "contract" primarily refers to a verifiable agreement about an interaction between consumer and provider, as supported by Pact and Spring Cloud Contract. In a broader sense, an OpenAPI specification can also be viewed as an API contract. However, a specification describing an API and a test suite verifying interactions between two applications do not automatically replace each other.

## 1. What is a contract in contract testing?

A contract is a set of conditions agreed upon by both sides at an integration boundary. It describes what the consumer sends, what the consumer expects the provider to return, and what preconditions must hold for that interaction to occur. A contract focuses on **observable behavior between the two parties**, not on how the provider is implemented internally.

For an HTTP API, an interaction in a contract can specify:

- Method and path, such as `GET /customers/42`.
- Query parameters, headers, or request body sent by the consumer.
- HTTP status, headers, and response body needed by the consumer.
- Data types, values, or matching rules that must be satisfied.
- Business state required on the provider—for example, "customer 42 exists".

Not every detail of an API needs to appear in a consumer-driven contract. A contract should reflect what the consumer genuinely depends on. If the consumer only reads `id` and `displayName`, forcing the contract to verify every other internal field can make tests brittle when the provider adds or changes unrelated parts.

### Consumer-driven contracts with Pact

With **Pact**, the consumer describes a specific interaction via consumer-side tests. Tests run against a mock provider created by Pact and confirm that consumer code sends requests and reads responses as declared. The resulting interaction is recorded into a Pact contract file.

The provider then runs provider verification against published contracts. During verification, Pact sends the corresponding requests to the real provider in a test environment and compares actual responses against expectations in the contract. The provider can prepare data according to each provider state before the interaction executes.

Abbreviated example of an interaction needed by a consumer:

```java
@Pact(consumer = "customer-portal", provider = "customer-service")
RequestResponsePact customerExists(PactDslWithProvider builder) {
    return builder
        .given("customer 42 exists")
        .uponReceiving("a request for customer 42")
        .path("/customers/42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("id", "42")
            .stringType("displayName", "An Nguyen"))
        .toPact();
}
```

This snippet illustrates a single interaction, not an entire JUnit test class. `given("customer 42 exists")` names the data state the provider must prepare. `stringType` expresses that the consumer needs string-typed fields; sample values illustrate the response, while the matcher allows the provider to return another suitable string. When an exact match is needed, tests can use matchers or concrete values matching the requirement.

On the provider side, a state handler can create customer 42 in the test database before Pact sends the request. Once the interaction finishes, the data should be cleaned up or rolled back. State setup can use application repositories or fixtures, yet the contract itself still describes only observable business conditions; it should not depend on table names or internal provider class structures.

### Contracts with Spring Cloud Contract

**Spring Cloud Contract (SCC)** lets teams describe interactions using a DSL or YAML. From the contract, the tool can generate provider-side verification tests and create stubs for consumers to use during testing. Depending on project organization, contracts are commonly managed alongside provider source code in a provider-first style; teams can also collaborate to incorporate consumer needs into the specification.

Abbreviated Groovy DSL example for the same endpoint:

```groovy
Contract.make {
    request {
        method GET()
        urlPath('/customers/42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: $(consumer(regex('[0-9]+')), producer('42')),
            displayName: $(consumer(anyNonEmptyString()), producer('An Nguyen'))
        )
    }
}
```

This example illustrates key DSL ideas; exact syntax and `consumer`/`producer` placement must align with the Spring Cloud Contract version and contract type used by the project. From the specification, SCC can generate provider test code to verify the real endpoint and generate stubs simulating responses for the consumer. Stubs allow consumers to develop and test independently of the provider's deployment schedule, while the generated tests on the provider are what verify that the provider satisfies the contract.

### A contract is not a description of the entire system

A contract may contain only one or a few interactions that a consumer needs. A provider may serve many consumers, each depending on a different set of interactions. Therefore, do not assume a single contract file must list every endpoint, every data field, or every business rule of a service.

For systems using events or message brokers, contracts can also describe topic names, keys, headers, message formats, and what the consumer must process. The principle remains the same: record expectations at the communication boundary and verify that both sides are compatible at that boundary.

## 2. What is API documentation for?

API documentation explains what capabilities an API offers and how to use them. Readers are typically integration developers, client authors, operators, or new team members. Good documentation helps readers answer questions such as:

- Which endpoints or operations does the service expose?
- Which path parameters, query parameters, headers, and bodies does each operation accept?
- How should authentication, authorization, or tokens be sent?
- Which responses and error codes exist?
- What examples and data structures do requests and responses have?
- Are there limits, conventions, or usage notes?

For HTTP APIs, **OpenAPI** is a widely used format for describing operations, parameters, security schemes, responses, and schemas. An OpenAPI file can be used to render documentation pages, generate clients, build mock servers, or serve as input for specification-checking tools.

Example OpenAPI excerpt for the customer endpoint:

```yaml
paths:
  /customers/{customerId}:
    get:
      summary: Retrieve customer information
      parameters:
        - name: customerId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Customer found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/CustomerSummary'
        '404':
          description: Customer not found
```

This documentation tells integrators that the endpoint accepts a customer ID in the URL, can return 200 or 404, and uses the `CustomerSummary` schema for successful responses. It provides an operation-level view of the API. However, the mere existence of an OpenAPI file does not prove that the running provider version actually returns that response, nor does it prove that a specific consumer handles that response properly.

Checks can be added to compare the implementation against OpenAPI, or tools can generate tests from the specification. In that case, documentation becomes an input to a verification process. On its own, static documentation remains purely descriptive until an executable check runs and its results are evaluated.

## 3. What does a data schema describe?

A data schema describes **the structure and constraints of a data value**. It focuses on the shape of a payload or message: which fields are present, their data types, which fields are required, which value sets are valid, and how data is nested.

Common formats include:

- JSON Schema for JSON data.
- Avro or Protobuf for messages and serialized data.
- XML Schema (XSD) for XML data.

Example JSON Schema for the response portion used by the consumer:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "displayName"],
  "properties": {
    "id": {
      "type": "string",
      "pattern": "^[0-9]+$"
    },
    "displayName": {
      "type": "string",
      "minLength": 1
    }
  },
  "additionalProperties": true
}
```

This schema states that the data must be an object containing `id` and `displayName`, both strings; `id` contains only digits, and `displayName` cannot be empty. `additionalProperties: true` allows the object to contain extra fields. This rule is useful when validating that a payload has a valid shape.

However, the schema above does not state that the request must use `GET`, where the endpoint lives, which token is required, whether the response status must be 200 or 404, or whether customer data must exist prior to the call. One schema can be reused across many endpoints and messages, whereas an interaction contract also requires request/response context and business state.

Nor can a schema by itself express all business rules. For example, `displayName` being a non-empty string does not guarantee the name came from the right customer, that the caller has permission to view that customer, or that account state permits access. Those conditions must be verified at the appropriate layer through application logic or interaction tests.

## 4. Comparing the three concepts

| Perspective | Test Contract (Pact/SCC) | API Documentation (e.g., OpenAPI) | Data Schema (e.g., JSON Schema) |
|---|---|---|---|
| Primary question | Do two applications interact compatibly according to agreed expectations? | Which operations does the API have and how are they used? | Does a payload have valid structure and values? |
| Scope | An interaction or set of interactions at the consumer-provider boundary | API surface, operations, security, requests, responses, and usage descriptions | Structure of an object, message, or payload |
| Viewpoint | Consumer expectations and provider ability to fulfill them | API reader or integrator | System producing, receiving, or validating data |
| Typical content | Requests, responses, matchers, provider states, interaction rules | Paths, methods, parameters, security, statuses, examples, schemas | Fields, types, required flags, enums, patterns, limits, and nested structures |
| How it is verified | Consumer tests and provider verification; runnable in CI | Linting tools, conformance checks, or tests generated from specs | Validators checking whether data conforms to the schema |
| What it does not prove on its own | Does not prove all internal behavior or undescribed business flows | Does not prove the running version matches the documentation | Does not prove endpoints, access permissions, or full interaction behavior |

The three artifacts can reference one another. OpenAPI can embed or reference schemas; Pact contracts can contain JSON bodies with matchers resembling type constraints; SCC contracts can also define bodies and headers. Describing the same data field does not collapse all three artifacts into one.

## 5. Placing all three in the same example

Suppose `customer-portal` calls `customer-service` to display customer details. The screen only needs the ID and display name. We can view the same endpoint from all three angles.

**API documentation** describes `GET /customers/{customerId}`, the `customerId` parameter, authentication mechanisms, 200/404 responses, and response schemas. Its goal is to help developers understand how to call the service and the cases the API publishes.

**Data schema** describes the response as an object with string fields `id` and `displayName`, plus constraints such as `id` containing digits only. Its goal is to validate that payloads have the proper structure.

**Consumer-provider contract** records that `customer-portal` sends `GET /customers/42` and expects a 200 response with `Content-Type: application/json`, containing `id` and `displayName` with the right types. The contract can declare the provider state "customer 42 exists" so provider verification prepares the matching data. Its goal is to confirm the provider version fulfills the interaction the portal uses.

Suppose the provider changes the response:

```json
{
  "id": 42,
  "name": "An Nguyen"
}
```

This change can be analyzed from each perspective:

1. The old schema rejects a numeric `id` if it requires a string; the required `displayName` field has also disappeared. Schema validation catches the structural mismatch.
2. The old OpenAPI specification no longer describes the actual response accurately if the provider has not updated its docs. Comparing implementation against specification detects the drift.
3. `customer-portal`'s contract fails during provider verification when `displayName` is missing or `id` fails its type matcher. This is direct evidence that the change can break an existing consumer.

The three checks point out different facets of the same change. The schema catches data-shape issues; API documentation shows that published specs have drifted; contract tests prove that the interaction the consumer relies on is no longer satisfied by the provider.

## 6. How do they work together in a contract testing workflow?

In a Java/Spring project, a team can organize the workflow as follows:

### With Pact and Pact Broker

1. **Consumer describes needs.** The consumer team writes Pact tests for interactions actually used by the application. Tests run against a mock provider to check consumer code and generate the contract.
2. **Publish version-identified contracts.** The consumer publishes the contract to Pact Broker tagged with the corresponding application version or commit. Do not rely solely on a `latest` tag, because that tag does not clearly identify which code version produced the contract.
3. **Provider verifies contracts.** The provider pipeline fetches relevant contracts from the Broker, sets up provider states, runs verification, and publishes verification results tagged with the provider version.
4. **Check deployability.** Before deployment, the pipeline can use version metadata and verification results in the Broker (such as a `can-i-deploy` check) to confirm that the planned consumer-provider version pair is compatible according to verified evidence.

Pact Broker is therefore more than a JSON file store. It links contracts, application versions, environments, and verification results so teams know which version combinations have been tested. Publishing accurate versions and recording verification results are essential for deployment decisions to be meaningful.

### With Spring Cloud Contract

1. **Define interactions.** Teams place SCC contracts in the repository per project conventions, describing required requests, responses, headers, and bodies.
2. **Verify the provider.** SCC generates provider-side tests from contracts. When executed, these tests invoke the real Spring application in a test environment and inspect responses.
3. **Generate and distribute stubs.** SCC can package stubs from contracts so consumers can fetch them via Stub Runner or the distribution mechanism configured by the project. Consumers use stubs to test independently of the running provider.
4. **CI integration.** The provider build pipeline runs generated tests; the consumer pipeline fetches the matching stub version; contract and stub updates are released according to the project's versioning workflow.

A stub is a contract-backed simulation. It helps consumers test how they send requests and handle responses under stable conditions, yet consumer tests passing with stubs do not prove the provider implemented things properly. Provider verification must run to test the real provider application.

OpenAPI and schemas still play their own roles in both workflows: they aid API discovery, align data models, and validate structure. If a project uses OpenAPI as its primary specification source, teams can generate or cross-check part of their test contracts from it; even so, it remains necessary to identify clearly which interactions are verified and which application versions passed verification.

## 7. Managing changes and identifying breaking changes

Not all changes have the same impact. Evaluate changes from the perspective of consumers using the contract, while considering how matchers, schemas, and clients handle data.

| Provider change | Likely impact | Checks to review |
|---|---|---|
| Removing a field required by the consumer | Usually a breaking change | Pact/SCC provider verification; schema validation |
| Changing field type from string to number | Breaking if consumer or schema requires the old type | Contract matchers and schema |
| Renaming endpoint or changing HTTP method | Breaking for consumers calling the old endpoint | Contract tests and OpenAPI cross-check |
| Changing success status or content type format | Can break response-handling logic | Contract tests; check API documentation |
| Adding an optional response field | Usually compatible if consumers ignore unknown fields and the contract does not forbid extra fields | Inspect matchers, parsers, and actual schema policy |
| Adding a new endpoint | Usually does not affect existing consumers | Update documentation and add contracts once consumers use it |
| Changing authentication rules or access permissions | May prevent consumers from calling the API | Contracts for auth/headers where appropriate and dedicated security tests |

Whether a change is compatible also depends on client behavior. For instance, adding a JSON field is usually safe for consumers that ignore unknown fields, yet can break clients configured with strict parsers. Therefore, do not conclude safety solely from whether a schema allows or rejects additional properties. Understand how consumers parse payloads and what contracts actually check.

Versioning must also tie back to source code. When a consumer publishes a new contract, you must know which version produced that contract. When a provider publishes verification results, you must know which provider version those results belong to. When using environment tags, branches, or releases, teams must follow consistent conventions and avoid overwriting version metadata in ways that destroy traceability.

## 8. Isolating data during contract verification

Provider state is a vital part of contract testing. An interaction such as "customer 42 exists" must be tested with deterministic data. If tests depend on a shared database, data created by another test, or execution order, results can fluctuate between pass and fail.

To keep tests stable:

- Create required state before each interaction using fixtures, repositories, or helper APIs dedicated to the test environment.
- Use clearly identified data and avoid relying on pre-existing development environment data.
- Clean up or roll back data after each interaction; prevent earlier tests from altering outcomes of later tests.
- Isolate shared resources when running in parallel—for example, using separate databases/schemas or unique data identifiers per run.
- Keep state handlers at the level of preparing business state. Do not turn contracts into detailed descriptions of how the provider stores data internally.

For Spring, use test profiles, test databases, transactions, or fixtures suited to the application's architecture. Cleanup mechanisms must be compatible with how the server handles requests during verification; do not assume a test transaction always spans requests executing on another thread or process.

## 9. Common misconceptions

**"We already have OpenAPI, so we don't need contract tests."** OpenAPI describes an API, but may not reflect specific consumer needs or be verified against the running provider version. Contract tests add evidence about interactions between specific application versions.

**"A valid schema means the API works properly."** A payload can have valid types yet come from the wrong endpoint, wrong customer, wrong permissions, or wrong HTTP status. A schema only checks the structural constraints it declares.

**"Passing stub tests mean the provider is correct."** A consumer can work well against a stub even when the real provider has changed its response. Provider verification is required to check the provider against the contract.

**"Contracts should include every field to protect data."** Include only the details the consumer truly needs. Overly strict contracts can make compatible changes—such as adding an unrelated field—break pipelines. Conversely, overly loose contracts can miss required fields or critical rules.

**"One passing verification guarantees every environment is compatible."** Results apply only to the tested version pair, configuration, and conditions. Tie results to explicit versions and maintain checks for version combinations slated for deployment.

## 10. Choosing the right artifact for the right question

When starting an integration change, identify the question that needs an answer:

- If you need to help other teams understand endpoints, authentication, parameters, and published responses, update **API documentation**.
- If you need to specify what fields a payload has, their types, whether they are required or optional, and what constraints they obey, define or update the **data schema**.
- If you need to prove that a specific consumer and a specific provider remain compatible across changes or releases, write or update **test contracts** and run consumer tests / provider verification.

Before bringing changes into CI/CD, review the following questions:

1. Which interactions are consumers using and which fields are genuinely required?
2. Does API documentation accurately describe current operations, security, statuses, and responses?
3. Does the schema accurately express the data structure and constraints the system needs?
4. Do contracts verify appropriate requests/responses and matchers while avoiding unnecessary internal details?
5. Do provider states create stable, isolated, and cleanable data?
6. Are contracts and verification results tagged with exact consumer/provider versions so pipelines can evaluate deployability?

Contracts, API documentation, and data schemas reinforce one another. API documentation helps people understand how to use a service; schemas define data shapes; test contracts verify the interactions applications depend on. When versioned together and integrated into CI/CD, these three artifacts help teams catch discrepancies early, reduce integration risk, and deploy Java/Spring services with greater control.

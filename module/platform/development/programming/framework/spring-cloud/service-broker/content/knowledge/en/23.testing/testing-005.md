# Testing JSON Contracts, HTTP Statuses, and OSB Headers

A service broker communicates with a platform using the Open Service Broker API (OSB API). Both parties not only exchange business data but must also strictly follow the HTTP contract: endpoints, methods, query parameters, headers, JSON requests, JSON responses, and status codes. A broker might provision a database successfully on the provider and still be treated as failed by the platform if it returns the wrong status, omits an operation ID, or uses the wrong JSON structure.

Contract tests verify that broker requests and responses conform to the protocol the platform expects. With `SPRING_CLOUD_SERVICE_BROKER`, you must test both synchronous and asynchronous flows for catalog, provision, update, deprovision, bind, unbind, and `last_operation`; while verifying headers such as `X-Broker-API-Version`, `Content-Type`, `Accept`, and platform identity headers when used.

The goal is to catch compatibility issues early during development and CI, before registering the broker with Cloud Foundry or another OSB-compatible platform.

## 1. What Do Contract Tests Verify?

An endpoint might return HTTP `200 OK` with a body that violates the schema; or return valid JSON with a status inappropriate for the operation's state. Therefore, contract tests must verify multiple layers together.

| Contract Layer | What to Verify | Example Bug |
|---|---|---|
| HTTP routing | Method, path, query parameters | Using `POST` instead of `PUT` for provision |
| Request headers | API version, content type, authentication | Missing `X-Broker-API-Version` |
| Request JSON | Field names, data types, nested structures | `plan_id` sent as `planId` |
| Response status | Status prescribed by OSB for endpoint and outcome | Returning `204` for DELETE instead of `200` |
| Response headers | Content type, polling hint headers if applicable | JSON response missing appropriate Content-Type |
| Response JSON | Required fields, optional fields, and data types | `operation` returned as a number instead of a string |
| Error response | Error code and description | Returning an HTML stack trace instead of error JSON |
| Lifecycle semantics | Retries, async polling, idempotency | Provision retry creates an extra database |

Contract tests do not merely check that a controller received a request. They verify behavior observable from the platform's perspective, because that determines whether the broker is compatible.

## 2. Distinguishing Unit Tests, Integration Tests, and Contract Tests

These three test types have distinct purposes and complement one another.

| Test Type | Scope | Primary Question |
|---|---|---|
| Unit test | A mapper, validator, or use case | Is internal logic accurate? |
| Integration test | Spring application, database, security filters, mocked provider adapter | Do components collaborate properly? |
| Contract test | HTTP request/response observed by an OSB client | Does the broker conform to the protocol? |
| End-to-end test | Broker with Cloud Foundry or a test platform | Can a real platform provision, bind, and revoke? |

For example, a unit test can prove `ProvisionResult` maps to a response model accurately. A contract test must verify the HTTP endpoint actually returns `201 Created` or `202 Accepted`, the right body, and the right headers. Calling a Java method directly cannot substitute for HTTP contract verification.

## 3. OSB API Versions and the `X-Broker-API-Version` Header

The platform sends the `X-Broker-API-Version` header to inform the broker which OSB API version the request follows. Example:

```http
X-Broker-API-Version: 2.17
```

Contract tests should verify:

- Valid requests with a broker-supported version are accepted.
- The broker does not interpret the request under a different version than the header specifies.
- Unsupported versions are handled per the OSB contract, typically `412 Precondition Failed`.
- API version changes do not silently alter status, body, or field semantics.
- Every version the broker claims to support is verified by a dedicated test matrix.

Do not hardcode a single version across all tests if the broker intentionally supports multiple versions. Declare constants or test parameters so each version is tested explicitly.

Example declaration:

```java
final class OsbContract {
    static final String API_VERSION_HEADER = "X-Broker-API-Version";
    static final String API_VERSION = "2.17";
    static final String CATALOG_PATH = "/v2/catalog";
}
```

HTTP header names are case-insensitive per the HTTP standard, but tests should use canonical casing for consistent documentation and logs.

## 4. Headers to Verify

Not every header plays the same role. Some are protocol elements, while others depend on deployment configuration.

| Header | Direction | Purpose | How to Test |
|---|---|---|---|
| `X-Broker-API-Version` | Request | OSB API version | Present, well-formed, and supported |
| `Content-Type` | Request | Body format sent to broker | `application/json` when sending JSON body |
| `Accept` | Request | Response format accepted by client | Broker returns matching format |
| `Authorization` | Request | Authenticates platform to broker | Missing/wrong credentials rejected |
| `X-Broker-API-Originating-Identity` | Request, if sent by platform | Actor/platform info per OSB extension | Parsed properly; never used instead of authentication |
| `Content-Type` | Response | Response body format | JSON responses use `application/json` |
| `Retry-After` | Response, when applicable | Suggested wait before next poll | Valid value consistent with async policy |

### `X-Broker-API-Originating-Identity`

Cloud Foundry can send the `X-Broker-API-Originating-Identity` header to provide information on the originating identity. This header typically carries platform name and an encoded value per platform conventions. If the broker uses it for auditing or policy, verify proper format validation, safe decoding, and size limits.

The originating identity header does not replace `Authorization`. Never grant permissions merely because a body or header self-declares an organization, space, or user. Authoritative identity must come from the platform's verified trust boundary.

### Correlation IDs and Custom Headers

Some environments add `X-Correlation-ID`, trace headers, or gateway-specific headers. They are useful for observability but are not automatically standard OSB API headers. Contract tests should distinguish mandatory OSB headers from platform-configured extension headers, avoiding accidental dependence on headers present only in dev environments.

## 5. Rules for Testing JSON Requests

JSON is a transport format, yet field names and data types remain part of the contract. Example provision request:

```json
{
  "service_id": "postgres-service",
  "plan_id": "standard",
  "context": {
    "platform": "cloud-foundry",
    "organization_guid": "org-7",
    "space_guid": "space-3"
  },
  "organization_guid": "org-7",
  "space_guid": "space-3",
  "parameters": {
    "storage_gb": 100,
    "backup_enabled": true
  }
}
```

Contract tests must verify:

- `service_id` and `plan_id` are strings matching protocol format.
- `context` is an object when provided.
- `parameters` is an object validated against the service/plan's specific schema.
- Booleans are not deserialized as strings like `"true"`.
- Numbers are not sent as strings when the schema requires number/integer.
- Absent optional fields are handled accurately; do not collapse `null`, `""`, and missing fields into the same state if business logic distinguishes them.
- OSB `snake_case` field names are not replaced with Java model `camelCase`.

Do not verify JSON via verbatim string comparison because property order is meaningless in JSON objects. Use JSONPath, Jackson trees, or JSON Schema to verify structure and values.

## 6. Verifying JSON Responses and Schemas

Responses must contain the exact fields and types expected for each endpoint. Example catalog:

```json
{
  "services": [
    {
      "id": "postgres-service",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "standard",
          "name": "standard",
          "description": "Production database plan",
          "free": false
        }
      ]
    }
  ]
}
```

A test checking only that `services` exists is insufficient. Verify:

- `services` is an array.
- Each service has `id`, `name`, and `description` per schema.
- `id` is unique within the catalog.
- `bindable` is a boolean.
- `plans` is an array and each plan has `id`, `name`, and `description`.
- Plan ID is unique within the service per catalog rules.
- Capabilities such as `instances_retrievable`, `bindings_retrievable`, `plan_updateable`, or schemas appear only when meaningful and with the right types.
- JSON does not accidentally expose passwords, tokens, or provider credentials.

Responses can be validated with JSON Schema. Schema tests should match the exact OSB version advertised by the broker; do not author schemas narrower than the spec that reject valid extension fields.

## 7. Verifying Status Codes by Endpoint

Status codes are a critical part of the contract. Do not assert only that the response falls in the `2xx` range.

| Endpoint | Synchronous Outcome | Asynchronous Outcome | Error Cases Worth Testing |
|---|---|---|---|
| `GET /v2/catalog` | `200` | Not applicable | `401`, `412`, `5xx` |
| `PUT /v2/service_instances/{id}` provision | `201` on new creation; `200` on matching retry | `202` | `400`, `409`, `422`, `5xx` |
| `PATCH /v2/service_instances/{id}` update | `200` | `202` | `400`, `404`, `409`, `422`, `5xx` |
| `DELETE /v2/service_instances/{id}` deprovision | `200` | `202` | `410` if instance does not exist, provider errors |
| `PUT .../service_bindings/{binding_id}` bind | `201` on new creation; `200` on matching retry | `202` | `400`, `404`, `409`, `422`, `5xx` |
| `DELETE .../service_bindings/{binding_id}` unbind | `200` | `202` | `410` if binding does not exist |
| `GET .../last_operation` | `200` with state | Not applicable | `404`; `410` during async delete polling per spec conditions |
| `GET instance/binding` | `200` if capability advertised and resource exists | Not applicable | `404` if not found |

Do not substitute `204 No Content` for an OSB-mandated status merely because the response body is empty. Contract tests must assert exact statuses like `200`, `201`, `202`, or `410` per endpoint and state, never relying on `is2xxSuccessful()` alone.

## 8. Distinguishing HTTP Status from Business State

HTTP `200 OK` on the `last_operation` endpoint only means the broker read and returned the status successfully. Internally, the operation may be `in progress`, `succeeded`, or `failed`.

Example responses:

```json
{
  "state": "in progress",
  "description": "Creating database"
}
```

```json
{
  "state": "succeeded",
  "description": "Database is ready"
}
```

```json
{
  "state": "failed",
  "description": "Provider rejected due to quota exhaustion"
}
```

Contract tests must verify both status `200` and the `state` value. If a test checks only the status, a broker could return `200` with `state=failed` and the test would still pass despite business failure.

Conversely, a `202 Accepted` response on provision means the operation was accepted but is not yet finished. Tests must verify an operation ID is present, is a string, and can be used to poll `last_operation`.

## 9. Testing Synchronous and Asynchronous Responses

For operations supporting async, at least two test groups are required.

### Synchronous

- Request does not request async.
- Mocked provider completes within request handling time.
- Broker returns the synchronous status for the endpoint.
- Response body matches the schema; for operations needing no body, verify an empty body per contract.
- No unnecessary operation record is created if the implementation does not require one for sync flows.

### Asynchronous

- Request sends `accepts_incomplete=true`.
- Broker persists the operation durably before returning the response.
- Response is `202 Accepted` with an operation ID.
- Platform polls the exact `last_operation` endpoint.
- State transitions from `in progress` to `succeeded` or `failed`.
- Operation ID does not change when requests are retried for the same operation.
- Broker does not return credentials or unready resource details in the initial async response if the contract requires waiting for completion.

If the broker only supports async for an operation and the request omits `accepts_incomplete=true`, tests must verify error `422` with `error=AsyncRequired`. If the request asks for async when the broker does not support it, test `AsyncNotSupported` per capabilities and OSB semantics.

## 10. Testing Error Responses

Error responses are also part of the JSON contract. Example:

```http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json
```

```json
{
  "error": "AsyncRequired",
  "description": "Operation requires asynchronous support"
}
```

Required assertions:

- Status code matches the error category.
- `Content-Type` is JSON when returning a JSON error body.
- `error` is a stable error code, not an arbitrary Java exception class name.
- `description` is a string suitable for users or operators.
- No stack traces, SQL, provider tokens, passwords, or secrets.
- Never return HTTP `200` with a business error payload.
- Authentication/authorization errors do not leak another tenant's resources.

Example minimal error body:

```json
{
  "error": "Conflict",
  "description": "Service instance already exists with different parameters"
}
```

Avoid asserting the entire `description` sentence if wording may be refined without altering semantics. Assert the error code and key phrase; use full-text snapshot assertions only when exact wording is a product requirement.

## 11. Testing Idempotency and Conflicts

Platforms may retry requests upon timeouts or lost responses. Contract tests must verify observable behavior:

| Scenario | Outcome to Verify |
|---|---|
| First provision | `201` and one instance created |
| Repeated provision with same ID and parameters after completion | `200` per OSB idempotency semantics; no second provider resource created |
| Repeated provision while operation is running | `202` with the same operation ID |
| Provision with same ID but different parameters | `409 Conflict` |
| First bind | `201` and one binding/credential created |
| Repeated bind with same binding ID and parameters | `200` per spec conditions; no second principal created |
| Bind with same ID but different parameters | `409 Conflict` |
| DELETE re-sent after deletion | Returns `410 Gone` when resource no longer exists |
| Two concurrent requests with the same ID | Only one side effect; consistent responses |

Do not inspect only the HTTP response. Use mocked providers to verify invocation counts or read repositories to ensure no duplicate resources, principals, or operations exist.

## 12. Testing the Catalog Contract

The catalog is usually the first endpoint a platform reads when registering a broker. Catalog tests should verify:

- HTTP `GET /v2/catalog` returns `200`.
- Response has `Content-Type: application/json`.
- Root object has `services` as an array.
- Service IDs and plan IDs are stable and unique.
- `bindable` reflects actual capability.
- Plan metadata, costs, schemas, and capabilities have valid structure when published.
- Catalog never leaks provider accounts, internal hostnames, credentials, or tenant data.
- Catalog responses can be read repeatedly without mutating state.
- API version header is handled properly.

Example test using `WebTestClient`:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class CatalogContractTest {

    @Autowired
    WebTestClient client;

    @Test
    void catalogMatchesOsbContract() {
        client.get()
                .uri("/v2/catalog")
                .header("X-Broker-API-Version", "2.17")
                .accept(MediaType.APPLICATION_JSON)
                .headers(headers -> headers.setBasicAuth("broker", "test-secret"))
                .exchange()
                .expectStatus().isOk()
                .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
                .expectBody()
                .jsonPath("$.services").isArray()
                .jsonPath("$.services[0].id").isNotEmpty()
                .jsonPath("$.services[0].name").isNotEmpty()
                .jsonPath("$.services[0].bindable").isBoolean()
                .jsonPath("$.services[0].plans").isArray()
                .jsonPath("$.services[0].plans[0].id").isNotEmpty();
    }
}
```

This example uses Spring WebFlux. If the application uses Spring MVC, use `MockMvc` with equivalent assertions. Credentials in tests must be dummy values, never production credentials.

## 13. Testing Provisioning and Headers/Body

Example testing synchronous provisioning:

```java
@Test
void provisionCreatesNewInstance() {
    client.put()
            .uri("/v2/service_instances/instance-42?service_id=postgres-service&plan_id=standard")
            .header("X-Broker-API-Version", "2.17")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .headers(headers -> headers.setBasicAuth("broker", "test-secret"))
            .bodyValue(Map.of(
                    "service_id", "postgres-service",
                    "plan_id", "standard",
                    "parameters", Map.of("storage_gb", 100)))
            .exchange()
            .expectStatus().isCreated();

    verify(providerClient).createDatabase(any());
}
```

Example testing async:

```java
@Test
void provisionCanBeAcceptedAsynchronously() {
    client.put()
            .uri("/v2/service_instances/instance-43?service_id=postgres-service&plan_id=standard&accepts_incomplete=true")
            .header("X-Broker-API-Version", "2.17")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(Map.of(
                    "service_id", "postgres-service",
                    "plan_id", "standard",
                    "parameters", Map.of("storage_gb", 500)))
            .exchange()
            .expectStatus().isAccepted()
            .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
            .expectBody()
            .jsonPath("$.operation").isNotEmpty();
}
```

Async tests should extract the operation ID from the response and then call `last_operation` with that actual ID to verify the lifecycle rather than checking only `202`.

## 14. Testing `last_operation`

A test can simulate a provider job progressing through states:

1. When the operation is newly accepted, `last_operation` returns `200` and `state=in progress`.
2. After the provider completes, the endpoint returns `200` and `state=succeeded`.
3. If the provider fails permanently, the endpoint returns `200` and `state=failed` with a safe description.
4. For async delete, verify `410 Gone` semantics when the resource is already deleted and the platform should forget the instance/binding per spec.
5. For non-existent instance/binding IDs, verify `404` on normal polling endpoints.

Example:

```java
client.get()
        .uri("/v2/service_instances/instance-43/last_operation?operation=op-43")
        .header("X-Broker-API-Version", "2.17")
        .headers(headers -> headers.setBasicAuth("broker", "test-secret"))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.state").isEqualTo("in progress");
```

The polling endpoint should read from the persisted operation store. Tests can disable or verify zero calls on the provider mock after operation creation to prove `last_operation` does not synchronously query the provider on every platform poll.

## 15. Testing Bind and Unbind

Bind contract tests should verify:

- `PUT` hits the right path with `service_id` and `plan_id` query parameters.
- Request body supports `context`, `bind_resource`, and `parameters` per schema.
- A new binding returns `201 Created` with a valid credentials response.
- A matching repeated binding returns `200` without generating new credentials.
- Async binding returns `202` with an operation ID when the request accepts async.
- Credentials contain fields of the right types and nothing outside the consumer's scope.

Unbind contract tests should verify:

- `DELETE` hits the right binding path.
- Synchronous unbind returns `200` per contract with a schema-compliant body (typically no business payload).
- Async unbind returns `202` when requested and supported.
- Non-existent binding returns `410 Gone` per DELETE semantics.
- Provider principal is revoked for the right binding without revoking other bindings.
- Repeated requests cause no side-effect errors or accidental instance deletion.

Do not assume `bind_resource` is always present. Test bindings with `app_guid`, bindings with routes, and consumers without an attached application if supported by the service.

## 16. Testing Deprovision and Delete Responses

Deprovision contract tests should cover:

- Synchronous DELETE completes and returns `200`.
- Async DELETE returns `202` with an operation ID when `accepts_incomplete=true`.
- Non-existent instance returns `410 Gone`.
- Provider timeouts are not faked as success.
- Repeated requests during deprovisioning preserve the same operation ID.
- After deletion, GET instance no longer returns active data.
- Resources belonging to other instances are not deleted due to mistaken provider mapping.

For empty `200` response bodies, tests must reflect the endpoint's exact contract. Do not force every response to be a JSON object if OSB permits an empty body; nor change the status to `204` to simplify assertions.

## 17. JSON Schema Validation

JSON Schema helps validate nested structures and data types. A validator library can be used in tests to validate fixture responses or received bodies.

A simplified illustrative schema for `last_operation`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["state"],
  "properties": {
    "state": {
      "type": "string",
      "enum": ["in progress", "succeeded", "failed"]
    },
    "description": {
      "type": "string"
    }
  },
  "additionalProperties": true
}
```

This is a simplified schema for illustration, not a substitute for the full OSB API schema. For catalog or binding responses, use the corresponding schema and handle extension fields per specification rules.

### Avoiding Overfitting Schema Tests

- Require only fields mandated by the OSB version under test.
- Allow optional fields to be absent when permitted by the contract.
- Do not lock JSON property ordering.
- Do not assume internal provider metadata must appear in public responses.
- Do not forbid valid extensions if OSB allows brokers to extend responses.
- Verify types and semantics rather than only field names.

## 18. Testing Negative Headers and Security

Contract tests must also prove the broker rejects invalid requests:

| Request | Outcome to Verify |
|---|---|
| Missing `X-Broker-API-Version` | Handled per protocol version requirement and broker policy |
| Unsupported API version | `412 Precondition Failed` per OSB |
| Missing Authorization | `401 Unauthorized` or configured auth response |
| Invalid credentials | Rejected without calling provider |
| Malformed JSON body | `400 Bad Request` |
| Wrong Content-Type with JSON body | Rejected per HTTP/framework contract |
| Malformed originating identity | Does not crash; handled per policy without granting unverified privileges |
| Tenant/space does not own instance | Rejected without returning another tenant's data |
| Oversized or invalid-character headers | Bounded and handled safely |

Authentication tests must verify requests are blocked before the provider adapter is invoked. This prevents bugs discovered only after resources or credentials have already been created.

## 19. Contract Testing with Spring `WebTestClient` and `MockMvc`

`WebTestClient` fits WebFlux applications and can test HTTP end-to-end in a Spring test context. `MockMvc` fits Spring MVC. Both allow verifying statuses, headers, JSONPath, and bodies.

Example error response test:

```java
@Test
void unsupportedApiVersionReturnsPreconditionFailed() {
    client.get()
            .uri("/v2/catalog")
            .header("X-Broker-API-Version", "99.0")
            .headers(headers -> headers.setBasicAuth("broker", "test-secret"))
            .exchange()
            .expectStatus().isEqualTo(HttpStatus.PRECONDITION_FAILED)
            .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
            .expectBody()
            .jsonPath("$.error").isNotEmpty()
            .jsonPath("$.description").isNotEmpty();
}
```

Example unauthenticated request test:

```java
@Test
void catalogRequiresBrokerAuthentication() {
    client.get()
            .uri("/v2/catalog")
            .header("X-Broker-API-Version", "2.17")
            .exchange()
            .expectStatus().isUnauthorized();

    verifyNoInteractions(providerClient);
}
```

Adjust examples to match the actual security configuration, base paths, and Spring Cloud Open Service Broker version. Do not create test-only controllers that bypass filters or endpoint routing used in production.

## 20. Ensuring Responses Do Not Leak Sensitive Data

Contract tests should verify fields that must never appear in unrelated responses:

- Provider API tokens or access keys.
- Database administrator passwords.
- Private keys or secret encryption keys.
- Internal provider account credentials.
- Stack traces or SQL statements containing sensitive data.
- Secrets belonging to other bindings or tenants.

Example asserting body does not contain sensitive field names:

```java
String response = result.getResponse().getContentAsString();
assertThat(response).doesNotContain("provider_admin_password");
assertThat(response).doesNotContain("access_token");
assertThat(response).doesNotContain("-----BEGIN PRIVATE KEY-----");
```

Do not check field names alone. Secrets can be embedded inside `description`, nested objects, or debug properties. With dummy secrets in tests, assert that canary values do not appear in any response or log outside permitted places.

## 21. Test Fixtures and Test Data Management

Fixtures keep sample requests/responses stable and easy to review. Organize them by endpoint and OSB version:

```text
src/test/resources/osb/v2.17/
  catalog-response.json
  provision-request.json
  provision-created-response.json
  provision-accepted-response.json
  update-request.json
  bind-request.json
  bind-created-response.json
  last-operation-in-progress.json
  last-operation-succeeded.json
  error-async-required.json
```

Fixture management guidelines:

- Use only dummy IDs, hostnames, and secrets.
- Document the corresponding endpoint and scenario.
- Never copy production responses containing tenant data.
- When upgrading OSB API versions, review fixture and schema changes together.
- Do not share a single fixture across sync and async responses if bodies/statuses differ.
- Keep test data concise enough that reviewers can grasp the contract.

## 22. Integration Testing with Mocked Providers

OSB contract tests should not depend on live cloud services on every run. Use provider stubs or WireMock/MockWebServer to control responses:

- Provider create returns resource ID and completed state.
- Provider create returns a running job ID.
- Provider returns `429`, `5xx`, timeouts, or malformed JSON.
- Provider returns an unknown state.
- Provider returns a malformed response.
- Provider job completes but resource is not yet ready.
- Provider created the resource, but the broker lost connection before saving the mapping.

Then verify the broker reflects the OSB contract accurately. For example, a provider timeout must not make the broker return `201 Created` if the resource is unverified. If the broker accepted async, the `202` response must correspond to a durable operation record and `last_operation` must reflect progress.

## 23. Testing Concurrency and Retries

A broker can run multiple replicas and platforms may send concurrent requests. Contract or integration tests should simulate:

- Two concurrent PUT provisions with the same `instance_id` and parameters.
- Two concurrent PUT bindings with the same `binding_id`.
- DELETE binding running concurrently with a new bind request.
- Update arriving while deprovision is sent.
- Two pollers reading/updating the same provider job concurrently.
- A retry request hitting another replica after the first replica committed the operation.

Required guarantees:

- Database unique constraints and locking prevent duplicate records.
- Provider side effects are not duplicated when idempotency keys are supported.
- Operation IDs remain stable for the same request.
- Responses to competing requests stay consistent with final state.
- No success response is returned before mapping data is persisted durably.

## 24. Contract Tests in CI

A CI pipeline can execute test groups in order:

1. Compile and run unit tests for mappers/validators.
2. Run JSON Schema validation on fixtures.
3. Run Spring HTTP contract tests for statuses, headers, and bodies.
4. Run integration tests with a test database and provider stubs.
5. Run security tests for authentication, tenant isolation, and secret leakage.
6. Run concurrency/retry tests for idempotency and operation stores.
7. Optional sandbox tests against Cloud Foundry or staging providers before release.

Running tests against production providers on every commit is unnecessary. Sandbox tests can run on a schedule or before major releases, while fast contract tests must run continuously.

When a contract test fails, clearly report the endpoint, request fixture, API version, expected status/header/body, and actual result. Avoid logging bearer tokens or secrets in CI output.

## 25. Consolidated Contract Test Matrix

| Group | Minimum Test Cases | Key Assertions |
|---|---|---|
| Catalog | Valid GET catalog, wrong version, wrong auth | `200`, JSON schema, `412`, `401` |
| Provision | Sync create, async accept, retry, conflict | `201`, `202`, `200`, `409`, and matching body |
| Update | Sync update, async update, invalid parameters | `200`, `202`, `422` |
| Deprovision | Sync delete, async delete, missing instance | `200`, `202`, `410` |
| Binding | Create, retry, async, conflict | `201`, `200`, `202`, `409`, and credentials |
| Unbinding | Sync, async, missing binding | `200`, `202`, `410` |
| Last operation | In progress, succeeded, failed, delete complete | `200` with state; `410` in delete context |
| Fetch | Retrievable instance/binding | `200`, `404`, right capabilities |
| Headers | Version, content type, auth, originating identity | Headers parsed and validated accurately |
| Errors | Malformed JSON, unsupported version, provider failure | Exact status and error JSON, no secret leaks |
| Reliability | Retries, concurrency, restarts | Idempotency, durable mappings, no duplicate resources |

## 26. Common Contract Testing Pitfalls

**Checking only that status is in 2xx:** `204` can slip through despite violating the OSB contract. Assert the exact status per endpoint.

**Checking only status and ignoring body:** `last_operation` can return `200` with `state=failed`. Assert JSON state as well.

**Comparing JSON as strings:** Tests fail when key ordering changes even though JSON is equivalent. Use JSONPath or JSON Schema.

**Not testing API versions:** Brokers might accept unsupported requests or misinterpret contracts. Test version headers and `412`.

**Bypassing auth in tests:** Endpoints pass in tests yet break or remain exposed in production. Test the real security filters.

**Testing only service methods:** Misses routing, query parsing, serialization, content types, and HTTP mapping bugs. Use `WebTestClient`/`MockMvc`.

**Using real providers for every test:** Tests become slow and dependent on network, quotas, and cloud state. Use controlled stubs plus separate sandbox tests.

**Fixtures containing real secrets:** Risks leaking through repositories and CI. Use only synthetic data.

**Not testing retries/concurrency:** Brokers may create multiple resources when the platform retries requests. Verify idempotency in both responses and provider side effects.

## 27. Sequence for Building Service Broker Contract Tests

When building a test suite for `SPRING_CLOUD_SERVICE_BROKER`, follow this sequence:

1. Lock down the OSB API version and list all endpoints supported by the broker.
2. Specify request methods/paths/queries/headers and JSON schemas for each endpoint.
3. Build a table of synchronous, asynchronous, idempotent, and error statuses for each operation.
4. Create JSON fixtures using only dummy data.
5. Write HTTP contract tests using `WebTestClient` or `MockMvc` on a Spring application context.
6. Validate catalog, provision, update, deprovision, bind, unbind, and `last_operation`.
7. Test version headers, authentication, content types, and originating identity per platform.
8. Test error responses, JSON schemas, secret leakage, and tenant isolation.
9. Use provider stubs to test timeouts, retries, async jobs, and partial failures.
10. Simulate repeated/concurrent requests and verify no duplicate side effects occur.
11. Run tests in CI and archive results by endpoint/API version.
12. Add sandbox integration before release when verifying interactions with real foundations.

Contract tests are valuable when they accurately mirror how the platform perceives the broker. Verifying JSON, HTTP statuses, and headers together catches protocol bugs before they cause failed provisions, broken bindings, endless operation polling, or orphaned resources. Combined with integration tests, idempotency tests, and sandbox tests, teams can evolve Spring implementations while keeping the OSB contract stable.

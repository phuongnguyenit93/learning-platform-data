# Testing the Asynchronous Chain from HTTP 202 to Final State

## 1. Purpose of Asynchronous Operation Testing

An operation in a service broker can take longer than an HTTP request timeout. For example, provisioning a managed database, configuring a cache cluster, granting permissions on a messaging system, or revoking cloud resources may involve multiple steps and waiting for a provider to complete. The Open Service Broker API (OSB API) allows a broker to accept an operation asynchronously, return `202 Accepted`, and let the platform poll status until the operation finishes.

With the `SPRING_CLOUD_SERVICE_BROKER` module, testing cannot stop at verifying that the endpoint returns `202`. An asynchronous chain works properly only when:

1. The broker accepts a valid request and confirms the client accepts async processing.
2. The broker persists the operation durably before returning the response.
3. The worker executes the right work against the provider.
4. Operation state is updated according to actual progress.
5. The `last_operation` endpoint returns the accurate state to platform polling.
6. The operation reaches a terminal state of `succeeded` or `failed`.
7. Retries, timeouts, restarts, and repeated polling requests do not create duplicate resources or corrupt state.

Therefore, tests must traverse the HTTP controller, service layer, operation repository, worker, provider adapter, and polling endpoint. Unit testing an isolated method cannot prove the entire chain works.

## 2. Standard Flow from 202 Accepted to Final State

Suppose the platform requests provisioning a database. The request sends `accepts_incomplete=true` so the broker can process asynchronously:

```http
PUT /v2/service_instances/inst-1001?accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgresql",
  "plan_id": "isolated",
  "organization_guid": "org-01",
  "space_guid": "space-01",
  "parameters": {
    "storage_gb": 100
  }
}
```

The broker saves the instance and operation, then returns:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "provision-inst-1001-01"
}
```

The platform calls the last operation endpoint:

```http
GET /v2/service_instances/inst-1001/last_operation?service_id=postgresql&plan_id=isolated&operation=provision-inst-1001-01 HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

While the worker is running, the broker returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "state": "in progress",
  "description": "Creating managed database"
}
```

When the provider confirms the database is ready:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "state": "succeeded",
  "description": "Database is ready"
}
```

If the operation fails:

```json
{
  "state": "failed",
  "description": "Provider could not create database"
}
```

`operation` is an identifier generated and returned by the broker to distinguish each run precisely. The platform must echo that value in the `operation` query parameter. If the broker omits an operation ID, the OSB API limits concurrent async operations on the same service instance; thus, issuing dedicated operation IDs usually makes polling and testing clearer.

```mermaid
sequenceDiagram
    participant P as Platform
    participant H as OSB HTTP Controller
    participant S as Provisioning Service
    participant DB as Operation Store
    participant W as Background Worker
    participant R as Provider
    P->>H: PUT service_instances/{id}?accepts_incomplete=true
    H->>S: CreateServiceInstanceRequest
    S->>DB: Save instance + operation PENDING
    S->>DB: Dispatch durable work
    S-->>H: async=true, operation ID
    H-->>P: 202 Accepted
    W->>DB: Claim operation, state RUNNING
    W->>R: Create database
    P->>H: GET .../last_operation?operation=...
    H->>DB: Read operation
    DB-->>H: IN_PROGRESS
    H-->>P: 200 state=in progress
    R-->>W: Resource ready
    W->>DB: Mark SUCCEEDED
    P->>H: GET .../last_operation?operation=...
    H->>DB: Read operation
    DB-->>H: SUCCEEDED
    H-->>P: 200 state=succeeded
```

## 3. Components That Must Be Tested

| Component | What to Verify |
|---|---|
| HTTP controller | Route, method, query parameters, headers, authentication, and HTTP status per OSB API. |
| Service interface | Request maps accurately to `ServiceInstanceService` or `ServiceInstanceBindingService`. |
| Operation service | Generates operation ID, checks state, and guarantees idempotency. |
| Operation repository | Persists state durably and is readable across replicas. |
| Worker/queue | Safely claims work, retries, and updates outcomes. |
| Provider adapter | Distinguishes success, transient error, permanent error, and unknown outcome. |
| Last-operation endpoint | Returns `in progress`, `succeeded`, `failed`, and delete-specific responses. |
| State machine | Does not transition out of order or skip cleanup steps. |
| Audit/metrics | Records progress and errors without leaking secrets. |

An end-to-end test should use the real application context and a controllable fake provider. Connecting to a production cloud provider is unnecessary for testing the HTTP contract and operation state transitions.

## 4. Designing Test Fixtures and Fake Providers

For reliable testing, build a fake provider adapter whose completion timing and outcome can be controlled. Modes to provide include:

- **Pending:** provider has not returned yet, enabling verification of the `in progress` state.
- **Success:** provider returns a valid resource ID and endpoint.
- **Retryable failure:** provider times out, returns `429`, or returns `5xx` errors.
- **Permanent failure:** provider rejects due to invalid config or permissions.
- **Unknown outcome:** request to provider times out after the provider may have created the resource.
- **Partial failure:** one step succeeds while the next step fails.

Fixtures should produce deterministic instance IDs and operation IDs so assertions do not rely on random values. You can use real test repositories with an embedded database or Testcontainers, while substituting test implementations for workers and provider adapters.

Example test abstraction:

```java
interface TestProviderControl {
    void completeProvision(String operationId, String providerResourceId);
    void failProvision(String operationId, String errorCode);
    void keepProvisionPending(String operationId);
}
```

This is an internal test API defined by the application. The goal is to control provider outcomes without using `Thread.sleep()` to wait for a fixed duration.

## 5. Testing HTTP 202 and Operation ID

The first test verifies the request is accepted asynchronously and the operation is persisted before the response is sent to the client.

Example with Spring Boot WebFlux and `WebTestClient`:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class AsyncProvisioningHttpTest {

    @Autowired
    WebTestClient webTestClient;

    @Autowired
    OperationRepository operationRepository;

    @Test
    void provisioningReturnsAcceptedWithPersistedOperation() {
        webTestClient.put()
                .uri("/v2/service_instances/inst-1001?accepts_incomplete=true")
                .headers(headers -> headers.setBasicAuth("broker-client", "test-secret"))
                .header("X-Broker-API-Version", "2.17")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of(
                        "service_id", "postgresql",
                        "plan_id", "isolated",
                        "parameters", Map.of("storage_gb", 100)))
                .exchange()
                .expectStatus().isAccepted()
                .expectBody()
                .jsonPath("$.operation").isNotEmpty();

        StepVerifier.create(operationRepository.findByInstanceId("inst-1001"))
                .assertNext(operation -> {
                    assertThat(operation.getState()).isIn("PENDING", "RUNNING");
                    assertThat(operation.getOperationId()).isNotBlank();
                })
                .verifyComplete();
    }
}
```

This is an illustrative skeleton; repository names, states, and security setup depend on the application. If the worker can execute very quickly, the state after the HTTP response might already be `RUNNING` or `SUCCEEDED`. Tests should not mandate `PENDING` if the system lets workers claim operations immediately upon enqueueing.

Key assertions:

- HTTP status is `202 Accepted`.
- Response body contains the operation ID if the broker chooses to return it.
- Operation ID in the response matches the ID stored in the repository.
- Instance and operation are persisted durably before the request is considered accepted.
- Provider adapter is called at most once for the initial operation.

Do not assert only status `202`. If the response returns an operation ID without a corresponding record, the platform will poll an operation the broker cannot find.

## 6. Testing `last_operation` While the Operation Is Running

After receiving `202`, the test calls the last operation endpoint with the exact instance ID, service ID, plan ID, and operation ID.

```java
webTestClient.get()
        .uri(uriBuilder -> uriBuilder
                .path("/v2/service_instances/{instanceId}/last_operation")
                .queryParam("service_id", "postgresql")
                .queryParam("plan_id", "isolated")
                .queryParam("operation", operationId)
                .build("inst-1001"))
        .headers(headers -> headers.setBasicAuth("broker-client", "test-secret"))
        .header("X-Broker-API-Version", "2.17")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.state").isEqualTo("in progress");
```

Tests must verify:

- The route uses the exact `instance_id`.
- Query parameters `service_id`, `plan_id`, and `operation` are read accurately.
- Operation ID is not ignored when an instance has multiple historical operations.
- Internal states `PENDING` or `RUNNING` map to `in progress`.
- Response contains no credentials, provider admin tokens, or sensitive internal details.
- Polling does not restart provisioning or produce side effects.

If the request passes a non-existent operation ID or one belonging to another instance, the broker must never return another operation's state. Return the appropriate error per contract and broker policy.

## 7. Testing Transition to `succeeded`

After verifying the operation is in progress, the test instructs the fake provider to succeed. The worker must persist the provider resource ID and update both instance and operation to terminal states.

Assertion sequence:

1. Trigger provisioning and receive `202` with an operation ID.
2. Poll last operation and confirm `in progress`.
3. Instruct the fake provider to complete.
4. Wait for the worker to process and write `SUCCEEDED`.
5. Poll again with the exact operation ID.
6. Confirm response `state: succeeded`.
7. Verify the instance is in `ACTIVE` state and the resource mapping exists.
8. Confirm the provider created only one resource.

Example terminal check:

```java
testProviderControl.completeProvision(operationId, "db-provider-7821");

await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            webTestClient.get()
                    .uri(lastOperationUri("inst-1001", operationId))
                    .headers(headers -> headers.setBasicAuth("broker-client", "test-secret"))
                    .header("X-Broker-API-Version", "2.17")
                    .exchange()
                    .expectStatus().isOk()
                    .expectBody()
                    .jsonPath("$.state").isEqualTo("succeeded");
        });
```

`await()` illustrates Awaitility here. Use a bounded timeout and appropriate polling interval; never wait indefinitely. `lastOperationUri()` is a test helper that builds a URI with encoded query parameters.

Once the state becomes `succeeded`, tests should verify post-provisioning invariants such as resource ID, plan, normalized parameters, and required metadata. Do not check only the JSON response, because a worker might report success without persisting enough mapping data for subsequent retrieve, bind, or deprovision calls.

## 8. Testing the `failed` State

An operation can fail due to provider rejection, quota exhaustion, invalid provider credentials, or misconfiguration. The broker must persist a terminal `FAILED` state and provide a sanitized description.

Example:

```java
testProviderControl.failProvision(operationId, "QUOTA_EXCEEDED");

await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            webTestClient.get()
                    .uri(lastOperationUri("inst-1001", operationId))
                    .headers(headers -> headers.setBasicAuth("broker-client", "test-secret"))
                    .header("X-Broker-API-Version", "2.17")
                    .exchange()
                    .expectStatus().isOk()
                    .expectBody()
                    .jsonPath("$.state").isEqualTo("failed");
        });
```

Things to check:

- Operation transitions to `FAILED` instead of staying `in progress` indefinitely.
- `description` contains no passwords, tokens, SQL, or stack traces.
- Error is recorded with a traceable error code in internal logs/audits.
- Instance is not marked `ACTIVE` when the resource is not ready.
- If partial resources were created, compensation or cleanup state is recorded.
- Platform polling receives a consistent terminal state across repeated calls.

For provisioning or update last-operation calls, the response is typically HTTP `200 OK` with `state: failed`. Do not turn business failure into HTTP `500` merely because the operation failed; HTTP `500` is reserved for errors handling the polling request itself or server failures preventing state retrieval.

## 9. Testing `accepts_incomplete` and `AsyncRequired`

If the broker can process synchronously, requests without `accepts_incomplete=true` may complete inline. If the operation can only be handled asynchronously, the broker must require the client to accept async.

| Request | Expected Behavior |
|---|---|
| `accepts_incomplete=true`, operation takes time | `202 Accepted`, operation ID if returned. |
| `accepts_incomplete=false` or omitted, broker can complete synchronously | Completes and returns synchronous success response per endpoint contract. |
| `accepts_incomplete=false` or omitted, broker requires async | `422 Unprocessable Entity`, `error: AsyncRequired`. |

Example test:

```java
webTestClient.put()
        .uri("/v2/service_instances/inst-async-required")
        .headers(headers -> headers.setBasicAuth("broker-client", "test-secret"))
        .header("X-Broker-API-Version", "2.17")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(validProvisionRequest())
        .exchange()
        .expectStatus().isEqualTo(422)
        .expectBody()
        .jsonPath("$.error").isEqualTo("AsyncRequired");
```

This test must verify the broker does not spawn a background operation and return `202` contrary to the client's declared capability. If the broker wrote a reservation before noticing async is disallowed, roll back the reservation or ensure no orphaned resources/operations remain.

## 10. Testing Retries and Idempotency

HTTP clients or platform controllers may re-send the initial request when a response is lost. The provider may also have created the resource before the broker lost the response. Tests must prove retries do not create two resources for the same instance.

Scenario:

1. Send PUT provisioning with a fixed `instance_id`.
2. Keep the provider pending or simulate a timeout after the provider has created the resource.
3. Resend the exact same request with identical service ID, plan ID, and parameters.
4. Verify the broker finds the existing instance/operation and does not create a duplicate operation/resource.
5. Complete the provider and verify only one allocation is stored.

Cases to distinguish:

- Same instance ID and identical meaningful payload: handle idempotently, returning current result or operation per OSB contract.
- Same instance ID but conflicting service/plan/parameters: return appropriate conflict without silently altering the existing resource.
- Retry with old operation ID: last operation still points to that exact run.
- Two concurrent requests: unique constraints or locking prevent two workers from provisioning simultaneously.
- Unknown provider timeout: look up the resource by idempotency key/tag before calling create again.

Do not merely mock the repository to return the same operation ID. Include integration tests with real unique constraints and transactions to prove competing requests cannot insert duplicate records.

## 11. Testing Operation Persistence and Worker Restarts

Operations must not live only in process-local variables or memory caches. If the broker returns `202` and restarts, the platform must still be able to poll and workers must be able to resume work.

Persistence tests can execute as follows:

1. Submit provisioning and capture the operation ID.
2. Confirm the operation record is committed.
3. Stop or recreate the application context/worker.
4. Restart the worker against the same database operation store.
5. Poll last operation from the new instance.
6. Verify the operation still exists and is resumed or reconciled.

If using queues, test the gap between committing the operation and publishing the message. Transactional outbox is one pattern to reduce the risk of committing an operation without sending the message. Tests must prove the outbox publisher can re-emit events after restart without duplicating side effects.

An operation stuck in `RUNNING` too long must be detected. Reconciliation jobs can inspect leases/heartbeats, query provider state, and resume missing steps. Do not automatically mark every stale operation `FAILED` if the provider may have finished the job while the response was lost.

## 12. Testing Provider Timeouts and Unknown Outcomes

A timeout does not prove the provider never executed the operation. For example, a database creation request reached the provider, the provider finished creating it, and the response was dropped on the network. The broker sees a timeout; if it blindly retries create, it could create a second database.

Tests must simulate:

- Provider times out before executing the operation.
- Provider completes execution, but the response times out.
- Provider returns `429` or `503`, then succeeds on retry.
- Provider returns a permanent error such as quota or policy violation.
- Provider returns a resource ID, but saving the mapping in the broker fails.

Proper behavior:

1. Persist unknown outcome or retryable state.
2. Query the provider using an idempotency key, tag, or external request ID.
3. If the resource already exists and belongs to the instance, resume from saving the mapping/configuration.
4. If confirmed not yet created, retry with backoff.
5. If indeterminable, leave the operation awaiting reconciliation and emit an alert.

Tests must verify provider create counts, allocation counts, and final mappings. Checking HTTP `202` alone cannot detect duplicate creation bugs at the provider.

## 13. Testing Different Operation Types

The OSB API defines multiple asynchronous flows. Test structures are similar, though routes, terminal responses, and side effects differ.

| Operation | Initiating Request | Polling Endpoint | What to Verify in Final State |
|---|---|---|---|
| Provision | `PUT /v2/service_instances/{id}` | `/v2/service_instances/{id}/last_operation` | `succeeded` only when instance is ready; `failed` if provisioning fails. |
| Update | `PATCH /v2/service_instances/{id}` | Same instance last-operation | `succeeded` after config/plan updates; never returns half-old/half-new snapshot. |
| Deprovision | `DELETE /v2/service_instances/{id}` | Same instance last-operation | On async deprovision success, last operation returns `410 Gone` per OSB contract. |
| Create binding | `PUT /v2/service_instances/{id}/service_bindings/{binding_id}` | `/v2/service_instances/{id}/service_bindings/{binding_id}/last_operation` | `succeeded` when credentials and permissions are ready. |
| Delete binding | `DELETE /v2/service_instances/{id}/service_bindings/{binding_id}` | Same binding last-operation | On async unbind success, last operation returns `410 Gone` per OSB contract. |

Specifically, do not share a single terminal HTTP assertion across all operation types. For provisioning/update, terminal state is typically returned as HTTP `200 OK` with `state: succeeded`; for completed async deprovision/unbind, `410 Gone` indicates the resource has been deleted per the OSB API contract.

## 14. Testing Polling, `Retry-After`, and Timeouts

Platforms may poll repeatedly while an operation runs. The broker must return stable state without mutating the operation on every GET.

Tests should verify:

- Continuous polling while the worker is pending always returns `in progress`.
- Polling after worker completion returns the terminal state.
- Repeated polling after a terminal state still returns the same result during operation retention.
- Polling with an invalid operation ID does not leak another operation's state.
- Concurrent polls from multiple requests do not lock workers or corrupt state.
- `Retry-After`, if emitted by the broker, is a valid value per policy and does not couple tests to exact timing.
- Operations exceeding time limits trigger alerts/reconciliation; they do not remain `in progress` forever.

Never write tests using `Thread.sleep(5000)` assuming the worker has surely finished. Use test signals, `StepVerifier`, Awaitility with bounded deadlines, or appropriate test schedulers. Test durations must be bounded to avoid hanging CI.

## 15. Testing State Transitions and Invariants

Operations typically have finer-grained internal states than the OSB API. Example:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> RUNNING
    RUNNING --> FAILED
    RUNNING --> CLEANUP_REQUIRED
    CLEANUP_REQUIRED --> RETRY_WAIT
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Disallow arbitrary transitions such as `SUCCEEDED -> RUNNING` or `FAILED -> SUCCEEDED` without an explicit recovery/re-run policy. If a retry constitutes a fresh run, create a new operation and preserve the prior operation's history.

Invariants to check:

- One operation ID represents at most one operation.
- An instance cannot have two conflicting concurrent provisioning operations.
- `ACTIVE` is recorded only after the provider resource is ready and the mapping is persisted.
- `SUCCEEDED` never appears before mandatory steps complete.
- `FAILED` carries a clear error code and cleanup status.
- Polling creates no side effects and mutates no state.
- Terminal operations remain readable during the retention window.
- Workers update state only while holding a valid lease/version.

State machine tests can use property-based or parameterized testing to exercise many valid and invalid transition sequences. For concurrency, use multiple threads or parallel requests against the same instance to verify optimistic locking/unique constraints.

## 16. Testing HTTP Security and Response Correctness

Both operation-initiating endpoints and last-operation endpoints must be protected. Tests should verify:

- Missing or invalid broker credentials receive `401 Unauthorized`.
- Callers lacking permission on a platform/instance cannot read another tenant's operations.
- `X-Broker-API-Version` is validated per broker configuration.
- Mismatched `service_id` and `plan_id` do not return operations of another instance.
- The `operation` query parameter is URL-decoded and matched accurately.
- Response `description` contains no secrets, provider tokens, stack traces, or sensitive content.
- Response `state` uses only OSB API-permitted values: `in progress`, `succeeded`, `failed`.
- HTTP responses for terminal deprovision/unbind follow `410 Gone` semantics.

If the broker supports multi-tenancy, create two platform identities and two instances in tests. Verify identity A cannot poll operations of instance B even when knowing the instance ID or operation ID.

## 17. Combining Unit Tests, Integration Tests, and Contract Tests

No single test type covers the entire asynchronous chain.

| Test Type | Scope | Suggested Tools |
|---|---|---|
| Unit test | State mapping, plan resolver, idempotency decisions, error mapping. | JUnit 5, Mockito, AssertJ. |
| Reactive unit test | Publisher completion, errors, and reactive step ordering. | Reactor Test `StepVerifier`. |
| HTTP integration test | PUT/PATCH/DELETE return 202, GET last operation returns right state. | `@SpringBootTest`, `WebTestClient` or `MockMvc` per web stack. |
| Persistence integration test | Operation commit, unique constraints, transactions, and restarts. | Testcontainers or corresponding test database. |
| Worker integration test | Queues, retries, leases, outbox, and reconciliation. | Test queue adapter or corresponding container. |
| Provider adapter test | Success, not found, timeouts, rate limits, and permanent failures. | WireMock, MockWebServer, or provider sandbox. |
| Contract test | Requests/responses comply with OSB API version. | OSB API test suite and broker HTTP tests. |

HTTP tests must flow through real controllers and security filter chains. Unit tests calling `getLastOperation()` directly do not prove routes, query parameters, HTTP statuses, or authentication are configured properly.

## 18. Minimum End-to-End Test Matrix

| Scenario | Initial HTTP | Polling | Final Outcome / Invariant |
|---|---|---|---|
| Provision succeeds | `202` | `in progress` then `succeeded` | Instance `ACTIVE`, single provider resource. |
| Provision fails | `202` | `in progress` then `failed` | Not marked `ACTIVE`, error/cleanup recorded. |
| Async rejected | `422 AsyncRequired` | No operation executed | No orphaned resources. |
| Duplicate request | `202` or consistent result for active operation | Same operation ID | No duplicate resources created. |
| Provider timeout with unknown outcome | `202` if async accepted | `in progress`/retry state | Queries provider before re-creating. |
| Worker restart | Initial request `202` | Polls continue after restart | Operation persistence and recovery work. |
| Update succeeds | `202` | `in progress` then `succeeded` | New plan/config applied. |
| Deprovision succeeds | `202` | Poll last operation | `410 Gone` when async deprovision finishes. |
| Create binding succeeds | `202` | `in progress` then `succeeded` | Credentials ready, no secrets leaked in logs. |
| Unbind succeeds | `202` | Poll last operation | `410 Gone` when async unbind finishes. |
| Wrong operation ID | GET returns appropriate error | Does not return another operation | No tenant data leakage. |
| Operation overdue | Request accepted | Poll stays pending past deadline | Alert/reconciliation triggered. |

## 19. Common Testing Pitfalls

- **Asserting only `202`:** fails to verify the operation was persisted and the worker ran.
- **Using fixed sleeps:** makes tests flaky when CI is slow or workers finish quickly.
- **Mocking last-operation responses:** skips testing the real operation store, state transitions, and worker.
- **Not testing retries:** misses duplicate resource creation bugs after timeouts.
- **Not testing restarts:** operations kept only in memory are lost if the process stops.
- **Not distinguishing operation types:** deprovision/unbind have different terminal HTTP semantics than provisioning/update.
- **Not checking resource state:** operation reports `succeeded` while provider resource or mapping is missing.
- **Not checking secrets:** error descriptions or logs may leak credentials.
- **Waiting indefinitely:** test suites hang when a worker crashes or a queue stalls.
- **Testing only service methods:** misses routing, authentication, header, and JSON response bugs.

## 20. Completion Checklist for Asynchronous Chain Testing

1. Test initiating request with `accepts_incomplete=true` returning `202`.
2. Test operation ID is persisted durably before returning the response.
3. Test polling returns `in progress` while the worker is unfinished.
4. Test worker success transitions to `succeeded` with consistent instance/resource state.
5. Test worker failure transitions to `failed` with error code and cleanup state.
6. Test `AsyncRequired` when client disallows async.
7. Test duplicate and concurrent requests do not create duplicate operations/resources.
8. Test provider timeouts, retries, outbox, and worker restarts.
9. Test repeated polling, invalid operation IDs, and operation retention.
10. Test terminal semantics separately for provision/update, deprovision, create binding, and unbind.
11. Test security, tenant isolation, and zero secret exposure.
12. Use bounded deadlines, test signals, and controllable fake providers.
13. Run HTTP integration tests through real controllers and contract tests per OSB API version.

## 21. Key Principles to Remember

- `202 Accepted` only confirms the broker accepted asynchronous work; it does not mean the resource is ready.
- Operations must be persisted durably before returning `202` and be readable from every replica.
- Platforms poll last operation using the corresponding instance/binding ID and operation ID.
- OSB API states are `in progress`, `succeeded`, and `failed`; internal states must map accurately.
- Worker success/failure must update both operation and resource state consistently.
- Retries, timeouts, and restarts must be tested to prove idempotency and recoverability.
- Provision/update and deprovision/unbind have different terminal responses; never use one status assertion across all operations.
- End-to-end HTTP tests must pass through controllers, security, persistence, workers, provider adapters, and the last-operation endpoint.
- Use controllable fake providers, bounded deadlines, and never rely on `Thread.sleep()`.

## References

- [Open Service Broker API v2.17 – Asynchronous Operations](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md#asynchronous-operations): `accepts_incomplete`, `202` responses, operations, and polling last operation.
- [Open Service Broker API v2.17 – Provisioning a Service Instance](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md#provisioning-a-service-instance): provisioning contract and idempotency.
- [Open Service Broker API v2.17 – Polling Last Operation](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md#polling-last-operation): state responses and polling semantics.
- [Spring Cloud Open Service Broker 4.4.1 Reference](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/): service interfaces, request/response models, and asynchronous operation support.
- [Spring Framework – WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): testing HTTP endpoints on WebFlux or MVC.
- [Project Reactor – Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` and testing reactive publishers.

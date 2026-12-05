# Unit Testing Instance, Binding, and Operation Lifecycles

A service broker manages several interconnected state machines: service instances are provisioned, updated, and deprovisioned; bindings are created and revoked; operations may run synchronously or asynchronously and then get polled by the platform via `last_operation`. A small bug in a state transition can create duplicate resources, issue credentials for an instance being deleted, or report success before the provider finishes. Unit tests verify these business rules quickly and independently of a real cloud provider.

With `SPRING_CLOUD_SERVICE_BROKER`, unit tests should focus on domain services and application services: whether inputs are validated, whether state transitions are valid, how repositories are updated, when the provider is called, whether operations are persisted durably, and how errors are handled. Spring Cloud Open Service Broker provides the OSB API adapter layer; unit tests for business services do not need to boot an entire HTTP server for every case. Verifying HTTP mapping, serialization, and filters/security belongs in separate contract/integration tests.

## 1. Scope of Unit Tests

A good unit test verifies one meaningful rule or behavior at low cost. It does not require a real database, message broker, or cloud provider.

| Component | What Unit Tests Should Verify | Typical Mocks/Fakes |
|---|---|---|
| Domain state machine | Valid state transitions, rejecting invalid transitions | No Spring context needed |
| Provision service | Validate request, create instance/operation, decide sync vs async | Repository, provider port, clock, operation service |
| Update service | Compare plan/parameters, check capability and instance state | Repository, provider client |
| Deprovision service | Block deletion while bindings remain per policy, clean up exact external ID | Repository, provider port |
| Binding service | Valid consumer/instance, credential scoped to right binding, idempotency | Binding repository, credential provider |
| Operation service | Persist state, map state and `last_operation` | Operation repository, clock |
| Retry/reconciliation policy | Classify errors, compute `nextRetryAt`, never retry permanent errors | Clock, policy config |

Unit tests do not prove the OSB API HTTP contract, real database transactions, or provider behavior. Those belong to contract tests, repository tests, or integration tests respectively. The goal here is to test business logic without turning every test into an application startup.

## 2. Defining the State Machine Before Writing Tests

Before writing assertions, you must know the valid states and transitions. A reference model:

```mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> AVAILABLE: provider ready
    PROVISIONING --> PROVISION_FAILED: permanent failure
    PROVISIONING --> PROVISION_RETRY: transient failure
    PROVISION_RETRY --> PROVISIONING: retry claimed
    AVAILABLE --> UPDATING: update accepted
    UPDATING --> AVAILABLE: update succeeded
    UPDATING --> UPDATE_FAILED: update failed
    AVAILABLE --> DEPROVISIONING: delete accepted
    DEPROVISIONING --> DEPROVISIONED: cleanup confirmed
    DEPROVISIONING --> DEPROVISION_RETRY: transient failure
    DEPROVISION_RETRY --> DEPROVISIONING: retry claimed
```

Bindings have their own state machine:

```text
CREATING -> ACTIVE -> UNBINDING -> REVOKED
    |          |           |
    v          v           v
  FAILED     FAILED       RETRY
```

Operations may use internal states such as `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, `RETRY`, or `UNKNOWN`. This is an internal model; the OSB `last_operation` response must map to the states supported by the API, typically `in progress`, `succeeded`, or `failed`.

Unit tests must check both valid paths and forbidden transitions. For example, `DEPROVISIONING` must never transition back to `AVAILABLE` simply because an old provision/update worker writes a late result.

## 3. Preparing Stable Test Fixtures

Do not repeat dozens of long constructor calls in every test. Use fixture factories or test data builders to construct valid instances, bindings, operations, and requests; each test alters only what relates to the scenario under test.

Simple builder example:

```java
public final class TestInstances {
    private TestInstances() {}

    public static ServiceInstance available(String id) {
        return new ServiceInstance(
                id,
                "postgres-service",
                "postgres-small",
                "tenant-a",
                "db-external-123",
                InstanceState.AVAILABLE,
                3L
        );
    }

    public static ServiceInstance provisioning(String id) {
        return new ServiceInstance(
                id,
                "postgres-service",
                "postgres-small",
                "tenant-a",
                null,
                InstanceState.PROVISIONING,
                1L
        );
    }
}
```

Class, constructor, and field names here illustrate the application's domain model; replace them with your actual model. Fixtures should have clear, valid values. Avoid using a default object with many `null` fields, as tests might accidentally verify data unlike production.

### Test Naming Principles

Test names should describe the condition and outcome, for example:

- `provision_creates_instance_and_operation_when_request_is_valid`
- `provision_reuses_existing_operation_for_same_instance_request`
- `bind_rejects_instance_that_is_deprovisioning`
- `unbind_revokes_only_credentials_of_requested_binding`
- `last_operation_returns_failed_when_worker_marks_operation_failed`

Specific names make test reports readable without opening each method to understand failures.

## 4. Configuring JUnit 5 and Mockito

For plain Java services, JUnit 5 and Mockito are usually sufficient. Use `MockitoExtension` to initialize mocks and inject dependencies:

```java
@ExtendWith(MockitoExtension.class)
class ProvisionServiceTest {

    @Mock
    ServiceInstanceRepository instanceRepository;

    @Mock
    OperationRepository operationRepository;

    @Mock
    ProviderProvisioner provider;

    @Mock
    OutboxPublisher outboxPublisher;

    @InjectMocks
    ProvisionService provisionService;
}
```

`@InjectMocks` works well for services with explicit constructor dependencies. If `Clock`, policies, or mappers are needed, declare corresponding mocks/fakes and pass them into the constructor. `@SpringBootTest` is unnecessary for a service containing only Java logic and mocked dependencies.

## 5. Testing Synchronous Provisioning

For providers that complete quickly, the service can create the instance and return a synchronous response. Tests should verify:

1. The service looks up the service/plan and validates the request.
2. The instance is saved with the appropriate initial state.
3. The provider is called exactly once with normalized parameters.
4. The external resource ID is persisted after provider success.
5. The instance transitions to `AVAILABLE` and the operation (if any) is recorded as succeeded.
6. The provider is never called if the request is invalid.

Illustrative example:

```java
@Test
void provision_marks_instance_available_after_provider_success() {
    ProvisionCommand command = validProvisionCommand("instance-123");
    ProviderResource resource = new ProviderResource("db-123");

    when(instanceRepository.findById("instance-123"))
            .thenReturn(Optional.empty());
    when(provider.provision(any(ProvisionSpec.class)))
            .thenReturn(resource);

    ProvisionResult result = provisionService.provision(command);

    assertEquals("instance-123", result.instanceId());
    assertEquals(InstanceState.AVAILABLE, result.state());
    assertEquals("db-123", result.externalResourceId());
    verify(provider, times(1)).provision(any(ProvisionSpec.class));
    verify(instanceRepository).save(argThat(instance ->
            instance.state() == InstanceState.AVAILABLE
                    && "db-123".equals(instance.externalResourceId())
    ));
}
```

This example follows a custom synchronous service. If the application uses a reactive API or async operations, tests must verify the corresponding publisher/operation state rather than assuming the method returns `ProvisionResult` directly.

### Verifying the Provider Is Not Called When Validation Fails

```java
@Test
void provision_rejects_invalid_plan_without_calling_provider() {
    ProvisionCommand command = commandWithUnknownPlan("instance-123");

    assertThrows(PlanNotFoundException.class,
            () -> provisionService.provision(command));

    verifyNoInteractions(provider);
    verify(instanceRepository, never()).save(any());
}
```

`verifyNoInteractions` is helpful when proving no side effects occurred. Use it only on dependencies you genuinely expect to remain untouched; if the service reads from a repository during validation, verify the exact read calls instead of asserting zero interactions on the entire repository.

## 6. Testing Asynchronous Provisioning

When a provider takes a long time, the broker typically saves an operation and returns `202 Accepted`. Service unit tests should verify that the operation is persisted durably before dispatching the job, and that the instance is not marked `AVAILABLE` immediately upon accepting the request.

Key scenarios:

- Valid request creates an instance in `PROVISIONING` and an operation in `IN_PROGRESS`/`PENDING`.
- An outbox event is created alongside the operation per the application service contract.
- The provider is not called directly in the HTTP acceptance path if a worker handles side effects.
- Repeated requests with the same instance ID do not create a second operation.
- If the request disallows async while the service requires async, throw `AsyncRequired` per OSB API mapping.

Example:

```java
@Test
void accepts_async_provision_and_records_operation() {
    ProvisionCommand command = asyncProvisionCommand("instance-123");
    when(instanceRepository.findById("instance-123"))
            .thenReturn(Optional.empty());
    when(operationRepository.insert(any(Operation.class)))
            .thenAnswer(invocation -> invocation.getArgument(0));

    ProvisionAcceptance acceptance = provisionService.accept(command);

    assertTrue(acceptance.async());
    assertNotNull(acceptance.operationId());
    verify(operationRepository).insert(argThat(op ->
            op.state() == OperationState.IN_PROGRESS));
    verify(outboxPublisher).publish(any(ProvisionRequested.class));
    verifyNoInteractions(provider);
}
```

If the outbox is written directly within the same database transaction, `outboxPublisher` in the example may be a repository rather than a message publisher. Unit tests verify the application service calls the right port; true transactional atomicity requires separate repository/integration tests.

## 7. Testing Instance State Transitions

Tests should exist for every key transition as well as disallowed transitions:

| Current State | Event | Expected Outcome |
|---|---|---|
| `PROVISIONING` | Provider confirms ready | `AVAILABLE` |
| `PROVISIONING` | Transient failure | `PROVISION_RETRY` or operation retry |
| `AVAILABLE` | Update accepted | `UPDATING` |
| `UPDATING` | Update succeeded | `AVAILABLE` with new configuration |
| `AVAILABLE` | Deprovision accepted | `DEPROVISIONING` |
| `DEPROVISIONING` | Provider confirms deletion | `DEPROVISIONED` |
| `DEPROVISIONING` | Old provision worker reports success | Must not transition back to `AVAILABLE` |
| `DEPROVISIONED` | New bind | Rejected |

Example testing an invalid transition:

```java
@Test
void deprovisioning_instance_cannot_become_available_from_stale_worker() {
    ServiceInstance instance = instanceInState(
            "instance-123", InstanceState.DEPROVISIONING, 8L);

    assertThrows(InvalidInstanceTransitionException.class,
            () -> instance.markAvailable("db-123", 7L));
}
```

This example uses a version to represent a stale worker. If the domain model does not accept a version in its methods, verify optimistic locking at the application service/repository layer. The key point is that stale outcomes must never overwrite newer state.

## 8. Testing Service Instance Updates

Updates typically depend on the `plan_updateable` capability, current plan, target plan, and parameter schemas. Unit tests must cover:

- Rejecting updates when the service/plan does not support them.
- Rejecting updates when the instance is provisioning or deprovisioning.
- Accepting updates when the instance is in an eligible state and the target plan is valid.
- Sending the exact delta/configuration to the provider rather than creating a new instance.
- Updating current plan/parameters only after provider confirmation per policy.
- Repeated requests do not apply the same change multiple times.
- Provider failures do not leave the broker recording new state as if the update completed.

Example:

```java
@Test
void update_rejects_instance_that_is_deprovisioning() {
    ServiceInstance instance = instanceInState(
            "instance-123", InstanceState.DEPROVISIONING, 4L);
    when(instanceRepository.findById("instance-123"))
            .thenReturn(Optional.of(instance));

    assertThrows(InvalidInstanceStateException.class,
            () -> updateService.update(validUpdateCommand("instance-123")));

    verifyNoInteractions(providerUpdater);
}
```

For async updates, verify the operation ID and `UPDATING` state; separate worker tests verify provider outcomes and subsequent instance updates.

## 9. Testing Synchronous and Asynchronous Deprovisioning

Deprovisioning requires testing both data safety and side effects:

- Non-existent instances or service/plan mismatches are handled per contract.
- Active bindings are handled per policy; do not delete a database actively used by consumers.
- The provider is called only with the stored external resource ID.
- When the provider confirms deletion, the instance transitions to `DEPROVISIONED`.
- When the provider times out with an unknown outcome, the operation is not falsely marked succeeded.
- Repeated DELETE requests do not spawn competing cleanup operations or delete other resources.
- For async cleanup, `last_operation` reflects the state persisted by the worker.

Example testing remaining active bindings:

```java
@Test
void deprovision_is_rejected_when_active_bindings_remain() {
    ServiceInstance instance = TestInstances.available("instance-123");
    when(instanceRepository.findById("instance-123"))
            .thenReturn(Optional.of(instance));
    when(bindingRepository.countActiveByInstanceId("instance-123"))
            .thenReturn(2L);

    assertThrows(ActiveBindingsException.class,
            () -> deprovisionService.deprovision(
                    validDeleteCommand("instance-123")));

    verifyNoInteractions(providerDeprovisioner);
}
```

If the design permits force-cleaning bindings during deprovisioning, tests must verify the ordering: revoking binding credentials before deleting the instance resource. Do not assume a single policy for all brokers; tests must reflect the chosen policy.

## 10. Testing Binding and Unbinding

Bindings grant isolated access to a consumer. Unit tests must prove bindings are not confused across instances and unbinding affects only the targeted credential.

Cases to test:

1. Binding is allowed only when the service advertises `bindable=true` and the instance is `AVAILABLE`.
2. `service_id`/`plan_id` match the provisioned instance.
3. Consumer identity and tenant context are validated.
4. A new binding ID creates dedicated credentials and saves a binding record.
5. Retrying the same binding ID returns the stored result or current operation.
6. Same binding ID with a different consumer/instance is rejected.
7. An instance in `DEPROVISIONING` does not accept new bindings.
8. Unbind revokes the corresponding binding's credentials.
9. Repeated unbinds are handled idempotently.
10. Revocation failures do not mark the binding as revoked.

Example:

```java
@Test
void bind_creates_scoped_credential_for_consumer() {
    ServiceInstance instance = TestInstances.available("instance-123");
    BindCommand command = validBindCommand(
            "instance-123", "binding-456", "app-789");
    when(instanceRepository.findById("instance-123"))
            .thenReturn(Optional.of(instance));
    when(bindingRepository.findById("binding-456"))
            .thenReturn(Optional.empty());
    when(credentialProvider.createForBinding(eq("instance-123"),
            eq("binding-456"), any()))
            .thenReturn(new BindingCredentials("user_app", "secret-value"));

    BindingResult result = bindingService.bind(command);

    assertEquals("binding-456", result.bindingId());
    assertEquals("user_app", result.credentials().username());
    verify(bindingRepository).save(argThat(binding ->
            binding.instanceId().equals("instance-123")
                    && binding.consumerId().equals("app-789")
                    && binding.state() == BindingState.ACTIVE));
}
```

In real tests, never use production secrets. Use dummy sentinel values and verify they do not appear in logs/errors. If secrets are stored via a secret manager, tests should verify the secret reference is persisted and raw credentials are not written to ordinary records.

## 11. Testing Operations and `last_operation`

When the platform calls `last_operation`, the broker must return the stored operation state for the exact instance and operation ID. Unit tests should verify:

- The operation belongs to the queried instance.
- A mismatched operation ID does not return another operation's state.
- `IN_PROGRESS` maps to `in progress`.
- `SUCCEEDED` maps to `succeeded`.
- `FAILED` maps to `failed` with a safe description.
- Completed operations are not mutated just because the platform polls repeatedly.
- Polling does not re-invoke the provider or produce side effects.
- `Retry-After`/polling intervals (if applicable) are computed per policy and are non-negative.

Example:

```java
@Test
void last_operation_returns_failed_without_restarting_provider_work() {
    Operation operation = failedOperation(
            "op-123", "instance-123", "PROVIDER_QUOTA_EXCEEDED");
    when(operationRepository.findById("op-123"))
            .thenReturn(Optional.of(operation));

    LastOperationResult result = operationService.lastOperation(
            "instance-123", "op-123");

    assertEquals("failed", result.state());
    assertTrue(result.description().contains("quota"));
    verifyNoInteractions(provider);
}
```

`LastOperationResult` is an illustrative domain model. The actual response class is determined by the Spring Cloud Open Service Broker version. Service tests focus on state mapping; separate contract tests verify the framework serializes valid OSB JSON.

## 12. Testing Reactive Services with `StepVerifier`

If a service uses Reactor `Mono`/`Flux`, do not call `.block()` in unit tests to retrieve results. Use `StepVerifier` to verify emissions, completion, and errors.

```java
@Test
void reactive_bind_emits_response_after_credential_is_saved() {
    when(instanceRepository.findById("instance-123"))
            .thenReturn(Mono.just(TestInstances.available("instance-123")));
    when(bindingRepository.findById("binding-456"))
            .thenReturn(Mono.empty());
    when(credentialProvider.createForBinding(any(), any(), any()))
            .thenReturn(Mono.just(testCredentials()));
    when(bindingRepository.save(any(ServiceBinding.class)))
            .thenAnswer(invocation -> Mono.just(invocation.getArgument(0)));

    StepVerifier.create(bindingService.bind(validReactiveBindCommand()))
            .assertNext(result -> {
                assertEquals("binding-456", result.bindingId());
                assertEquals("user_app", result.credentials().username());
            })
            .verifyComplete();

    verify(credentialProvider).createForBinding(any(), any(), any());
    verify(bindingRepository).save(any(ServiceBinding.class));
}
```

Repository/provider methods in the example are application-defined reactive ports. For errors, use `.expectErrorMatches(...)` or `.expectErrorSatisfies(...)`. For delayed publishers, `TestPublisher` can verify the service does not transition state before the provider finishes.

Example error check:

```java
StepVerifier.create(bindingService.bind(command))
        .expectError(InstanceNotFoundException.class)
        .verify();

verifyNoInteractions(credentialProvider);
```

## 13. Testing Retries, Idempotency, and Provider Timeouts

Retries are critical because the provider may have already executed a side effect while the response was lost. Tests must simulate at least these scenarios:

- Provider times out before creating the resource.
- Provider creates the resource successfully, but the response times out.
- Provider returns rate limiting and `Retry-After`.
- Provider returns permanent errors such as invalid request or authorization failure.
- Worker receives the same event or operation again after restart.
- Same instance/binding ID is resubmitted with an identical or different fingerprint.

Unit tests must verify the broker uses the same idempotency key across retries, does not increment attempts infinitely, and does not create a new resource when a lookup finds an existing one.

Example:

```java
@Test
void retry_uses_same_provider_idempotency_key() {
    ProvisionJob job = provisionJob(
            "op-123", "instance-123", "broker-instance-123-op-123");
    when(provider.create(any(), eq(job.idempotencyKey())))
            .thenThrow(new ProviderTimeoutException())
            .thenReturn(new ProviderResource("db-123"));

    assertThrows(ProviderTimeoutException.class,
            () -> provisionWorker.process(job));
    provisionWorker.process(job);

    verify(provider, times(2)).create(any(), eq("broker-instance-123-op-123"));
}
```

The test above only proves the key remains stable across two calls. For timeout-after-side-effect scenarios, use a fake provider that persists the resource before throwing a timeout; on the next call, the fake provider must return the same resource when given the same key. That proves idempotent behavior rather than merely counting calls.

## 14. Testing Time and Retry Schedules

Never use `Thread.sleep()` to wait for retries or expirations in unit tests. Inject `Clock` to control time:

```java
class OperationRetryPolicyTest {

    @Test
    void computes_next_retry_time_from_injected_clock() {
        Instant now = Instant.parse("2026-11-27T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        OperationRetryPolicy policy = new OperationRetryPolicy(
                clock, Duration.ofMinutes(2), 5);

        Instant next = policy.nextRetryAt(1);

        assertEquals(now.plus(Duration.ofMinutes(2)), next);
    }
}
```

If a policy uses exponential backoff and jitter, inject a random/jitter source or extract deterministic delay calculation for testing. Do not rely on real wall-clock time because tests become flaky depending on machine speed and CI schedules.

## 15. Testing Security and Sensitive Data Handling

Unit tests can verify several security rules at the service layer:

- Tenant/consumer mismatches are rejected before calling the provider.
- Binding IDs belonging to another instance cannot retrieve credentials.
- Secrets do not appear in error descriptions or log events.
- Provider credential references are stored instead of raw secrets when required by architecture.
- Deprovisioning uses only the verified external resource ID.
- Operation descriptions do not contain raw provider responses.

Example using a dummy secret sentinel:

```java
@Test
void error_description_does_not_expose_provider_secret() {
    String secret = "UNIT_TEST_SECRET_123";
    when(provider.provision(any()))
            .thenThrow(new ProviderException("failed using " + secret));

    BrokerException error = assertThrows(BrokerException.class,
            () -> provisionService.provision(validProvisionCommand("instance-123")));

    assertFalse(error.publicDescription().contains(secret));
}
```

To verify log redaction, attach a test appender to the logging framework and assert the secret sentinel does not appear in log events. Never use real credentials in fixtures or test reports.

## 16. Testing Workers and Concurrency Handling

Worker unit tests should verify that an operation is claimed, side effects execute in order, and outcomes are persisted. Cases include:

- If an operation is already `SUCCEEDED`, the worker does not run the provider again.
- If a worker fails to claim a lease, it executes no side effects.
- If an operation is canceled or the instance is already `DEPROVISIONING`, a stale worker does not overwrite state.
- If the provider succeeds but recording the result fails, the operation can be reconciled.
- Exceeding retry limits transitions to `FAILED` or an intervention-required state per policy.

Example verifying a worker skips an already-completed operation:

```java
@Test
void worker_does_not_repeat_completed_operation() {
    Operation operation = succeededOperation("op-123", "instance-123");
    when(operationRepository.claim("op-123"))
            .thenReturn(Optional.of(operation));

    worker.process("op-123");

    verifyNoInteractions(provider);
}
```

Race conditions between two JVMs or real transaction isolation cannot be proven with mocks alone. Use repository/database integration tests to verify unique constraints, optimistic locking, lease claiming, and transaction boundaries. Unit tests remain valuable for verifying the worker respects the claim result.

## 17. Using `ArgumentCaptor` to Inspect Provider Payloads

Do not only verify that the provider was called; verify that the request contains the right external ID, resource name, plan, and ownership metadata:

```java
@Test
void deprovision_uses_external_id_from_instance_record() {
    ServiceInstance instance = TestInstances.available("instance-123");
    when(instanceRepository.findById("instance-123"))
            .thenReturn(Optional.of(instance));

    deprovisionService.deprovision(validDeleteCommand("instance-123"));

    ArgumentCaptor<String> resourceId = ArgumentCaptor.forClass(String.class);
    verify(providerDeprovisioner).delete(resourceId.capture());
    assertEquals("db-external-123", resourceId.getValue());
}
```

If the provider request is an object, capture the object and assert on specific fields. Avoid over-specifying assertions on unrelated internal fields; tests should focus on values that determine behavior and safety.

## 18. Separating Unit Tests from Contract and Integration Tests

Do not use a single test type to prove every layer:

| Test Type | What to Verify | Example Tools |
|---|---|---|
| Domain unit test | State transitions and policies | JUnit 5, AssertJ |
| Service unit test | Orchestration and side-effect boundaries | JUnit 5, Mockito |
| Reactive unit test | Emission/error/completion | Reactor StepVerifier, TestPublisher |
| Repository test | Queries, unique constraints, optimistic locking | Testcontainers, appropriate database |
| OSB contract test | HTTP status, JSON schema, path/query/header mapping | WebTestClient/MockMvc, contract fixtures |
| Provider adapter test | Request/response mapping and provider errors | MockWebServer/WireMock or fake server |
| End-to-end test | Platform, broker, and provider collaboration | Dedicated integration environment |

Unit tests do not need to start a Spring context. If a test must verify bean wiring, filter chains, JSON serialization, or real OSB endpoints, it belongs in a higher layer and should be named/categorized accordingly.

## 19. Common Anti-Patterns

| Anti-pattern | Problem | How to Improve |
|---|---|---|
| Asserting only HTTP status | Does not prove state/side effects are right | Assert instance, binding, operation, and provider interactions. |
| Mocking every domain object | Tests only verify mock wiring | Use real domain objects; mock boundaries like repositories/providers. |
| `Thread.sleep()` in tests | Slow and flaky | Inject `Clock`, use StepVerifier/TestPublisher. |
| `@SpringBootTest` for every unit test | Slow, hard to isolate failures | Use JUnit/Mockito for services; test context separately when needed. |
| Not checking provider calls | Invalid requests might still trigger side effects | Verify provider is never called on negative paths. |
| Testing multiple lifecycle actions in one test | Hard-to-read assertions, difficult fault isolation | Split by provision/update/bind/unbind/deprovision behavior. |
| Testing only happy paths | Misses retries, timeouts, duplicates, and races | Add a failure matrix and idempotency tests. |
| Overly brittle full-object assertions | Tests break on behavior-preserving refactors | Assert business-relevant fields. |
| Using real secrets in fixtures | Leaks into logs/reports | Use dummy sentinels and test redaction. |

## 20. Minimal Lifecycle Test Matrix

| Group | Happy Path | Negative/Failure Path | Retry/Concurrency |
|---|---|---|---|
| Provision | Create instance and resource | Wrong plan, provider error | Same instance ID, timeout after side effect |
| Update | Apply new configuration | Non-updateable plan, invalid state | Repeated request, update racing deprovision |
| Deprovision | Cleanup completed | Active bindings remain, provider refuses | Repeated DELETE, timeout after delete |
| Bind | Create dedicated credential | Non-existent instance, non-bindable | Duplicate binding ID, consumer mismatch |
| Unbind | Revoke credential | Provider revoke failure | Repeated DELETE, worker retry |
| Operation | Return in progress/succeeded/failed | Wrong operation ID, instance mismatch | Repeated polling causes no side effects |

Not every row has to live in the same test class. Place tests close to their corresponding service/domain and share fixtures only for genuinely repetitive data.

## 21. Checklist Before Completing Unit Tests

- Every lifecycle action has a happy-path test and at least one critical negative-path test.
- Both valid and forbidden state transitions are tested.
- The provider is called only after validation and authorization succeed.
- Instance/binding/operation records are persisted with the right states and external IDs.
- Repeated requests produce no unintended side effects.
- `last_operation` only reads state and never restarts provider work.
- Async acceptance does not mark the instance `AVAILABLE` prematurely.
- Timeouts/unknown outcomes are reconciled before retrying creation.
- Binding and unbinding affect only the targeted binding's credentials.
- Stale workers cannot overwrite newer state.
- Time-dependent tests use `Clock`, never sleep.
- Reactive services are tested with `StepVerifier`/`TestPublisher`.
- Secret sentinels never appear in errors or logs.
- Repository concurrency and transactions are tested in appropriate integration tests.
- The OSB HTTP contract is tested separately via real endpoints.

Unit tests for instance, binding, and operation lifecycles are valuable when they prove business rules and side-effect boundaries. Test state machines, identifiers, idempotency, async operations, and provider error handling; use repository/provider mocks to isolate services, `Clock` to control time, and `StepVerifier` for reactive flows. Combining unit tests with contract/repository/integration tests at the right layers helps a Spring Cloud Service Broker catch lifecycle bugs early while keeping the test suite fast, readable, and reliable.

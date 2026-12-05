# Implementing `updateServiceInstance()` and the Request/Response Model

In the Open Service Broker API (OSB API), the service instance update operation allows a platform to request a broker to change the plan or configuration parameters of a provisioned resource. In Spring Cloud Open Service Broker, the business integration point for this operation is the `updateServiceInstance()` method of `ServiceInstanceService`. The method receives an `UpdateServiceInstanceRequest`, validates the request against the instance state and service policies, coordinates the change with the provider, and returns an `UpdateServiceInstanceResponse`.

With `SPRING_CLOUD_SERVICE_BROKER`, updates must be designed as controlled state transitions. A structurally valid request may still be disallowed because the plan does not support upgrades, quota is insufficient, the instance is running another operation, or the provider cannot execute the change. The broker must distinguish between input errors, state conflicts, and transient infrastructure failures, while ensuring that retries do not unintentionally modify the resource multiple times.

## 1. Updating a Service Instance in the OSB API

The platform sends an update request via HTTP `PUT` to the service instance endpoint, with `instance_id` in the path and service/plan identifiers according to the OSB API contract. The request body can carry context, parameters, and previous values information so the broker understands the change the platform is requesting.

```http
PUT /v2/service_instances/instance-8f21?service_id=postgres-service&plan_id=postgres-standard HTTP/1.1
Host: broker.example.com
Content-Type: application/json
X-Broker-API-Version: 2.17
Authorization: Bearer <platform-token>
```

An illustrative request body:

```json
{
  "service_id": "postgres-service",
  "plan_id": "postgres-standard",
  "context": {
    "platform": "cloud-foundry",
    "organization_guid": "org-42",
    "space_guid": "space-17"
  },
  "parameters": {
    "storage_gb": 200,
    "backup_enabled": true
  },
  "previous_values": {
    "service_id": "postgres-service",
    "plan_id": "postgres-small",
    "organization_id": "org-42",
    "space_id": "space-17"
  }
}
```

In this example, the platform requests the instance to move from the `postgres-small` plan to `postgres-standard` and reset several parameters. `previous_values` provides what the platform knows about the prior state. The broker should cross-check this information against its internal instance record and provider data; do not use it as the sole source of truth because incoming external requests still need to be validated.

The OSB API specifies detailed query parameters, request fields, and headers per protocol version. When implementing, follow the exact API version advertised and configured by the broker. The example above shows a common shape and does not replace checking the schema of the specific version.

## 2. When Does the Platform Call Update?

Several common scenarios:

- **Plan upgrade or downgrade:** transitioning from a smaller configuration to a larger one, or to a plan with different capabilities.
- **Parameter changes:** increasing storage, enabling backups, changing maintenance windows, or updating connection limits.
- **Changing both plan and parameters:** the platform requests a new plan along with parameters suitable for that plan.
- **Applying user-approved changes:** the platform sends the request after a user selects a new configuration in the UI.

Not every broker supports all forms of updates. The service definition has a `plan_updateable` flag to advertise plan update capability. This flag applies to changing plans; it does not assert that all parameters can be modified, nor does it guarantee that every pair of plans can transition between each other. The broker must still define the list of permitted transitions and which parameters can be updated.

If a service does not support plan updates, the broker must advertise the capability accurately and reject plan change requests with the appropriate OSB API error code. If only certain parameters can be modified, clearly describe the schema and re-validate it at the business layer.

## 3. The `UpdateServiceInstanceRequest` Model

Spring Cloud Open Service Broker maps the protocol request into an `UpdateServiceInstanceRequest` model for the service implementation to process. Specific package and accessor names must be checked against the project's dependency version, though the important data groups generally include:

| Component | Meaning | How the broker uses it |
|---|---|---|
| `serviceInstanceId` | Instance identifier on the broker | Look up the instance record and current operation |
| `serviceDefinitionId` | Requested service identifier | Verify the request belongs to the service that created it |
| `planId` | Target plan requested by the platform | Verify the plan exists and check transition policy |
| `parameters` | New parameters for the update operation | Validate, normalize, and build the target configuration |
| `context` | Platform-provided context | Determine platform/tenant info from a trusted source |
| `previousValues` | Pre-change info sent by the platform | Compare against stored state and assist migration |
| `asyncAccepted` | Whether the platform accepts asynchronous processing | Decide whether an async result can be returned when needed |

In some library versions, the model may provide additional fields or represent optional values differently. Do not assume an accessor always returns a non-`null` value or that all versions share identical signatures. Use the model provided by the actual dependency.

### Distinguishing the Request from the Effective Configuration

`parameters` is the data the platform sends for this update. It is not necessarily the complete final effective configuration. Under a partial update contract, an omitted field may mean keeping the old value. The broker needs to read the current configuration, merge the changes, apply defaults per the contract, and validate the target configuration before calling the provider.

For example, an instance currently has `storage_gb=100` and `backup_enabled=false`. The request only sends `backup_enabled=true`. If the contract specifies partial updates, the target configuration must be `storage_gb=100` and `backup_enabled=true`, and must not reset storage to a default simply because the request omitted that field.

## 4. The `UpdateServiceInstanceResponse` Model

After processing the request, the handler returns an `UpdateServiceInstanceResponse`. The response informs the platform whether the operation completed immediately or the broker is executing an asynchronous operation.

| Field/property | Meaning |
|---|---|
| `async` | Indicates the update is processed asynchronously |
| `operation` | Operation identifier generated by the broker for platform progress polling |
| HTTP status | Distinguishes an immediately completed update from one accepted for background processing |

For a synchronous update, the broker returns a success response per the OSB API contract once the change has completed and the resource state is confirmed. For an asynchronous update, the broker returns `202 Accepted`, marks the response as async, and provides an operation identifier for the platform to poll `last_operation`.

An example synchronous response may be HTTP `200 OK` with an empty body per protocol specification. An example asynchronous response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "operation": "update-op-2026-0017"
}
```

Field names and serialization depend on the model/framework version. Do not return `202` merely because the handler enqueued a message; before accepting the operation, the broker must durably persist the operation ID, status, and required data so a worker can resume after a process restart.

## 5. Registering `ServiceInstanceService` in Spring

The application provides a bean implementing `ServiceInstanceService`. The framework uses this bean as the extension point for service instance lifecycle operations. `updateServiceInstance()` should act as an adapter: converting the framework request into a business command, invoking the use case, and mapping the result into a response.

The example below illustrates the reactive API style common in modern Spring Cloud Open Service Broker versions. Verify the exact interface and return types for your library version before placing code in a project:

```java
package com.example.broker.instance;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.model.instance.UpdateServiceInstanceRequest;
import org.springframework.cloud.servicebroker.model.instance.UpdateServiceInstanceResponse;
import org.springframework.cloud.servicebroker.service.ServiceInstanceService;
import reactor.core.publisher.Mono;

@Service
public class BrokerServiceInstanceService implements ServiceInstanceService {

    private final UpdateServiceInstanceUseCase updateUseCase;

    public BrokerServiceInstanceService(
            UpdateServiceInstanceUseCase updateUseCase) {
        this.updateUseCase = updateUseCase;
    }

    @Override
    public Mono<UpdateServiceInstanceResponse> updateServiceInstance(
            UpdateServiceInstanceRequest request) {
        return updateUseCase.execute(request)
                .map(result -> {
                    if (result.async()) {
                        return UpdateServiceInstanceResponse.builder()
                                .async(true)
                                .operation(result.operationId())
                                .build();
                    }
                    return UpdateServiceInstanceResponse.builder().build();
                });
    }

    // Other ServiceInstanceService methods are implemented
    // following the same Spring Cloud Open Service Broker API version.
}
```

This is an example of the adapter and use-case boundary; builder/accessor names may differ across versions. Some older versions or other configurations may use synchronous signatures. Do not create your own controller for OSB endpoints when the framework already provides the corresponding endpoints and routing.

The use case should receive a business command converted from the request rather than coupling the entire domain directly to the protocol model. This enables testing update rules without booting Spring WebFlux or mocking HTTP.

## 6. Internal Processing Steps Inside `updateServiceInstance()`

A safe update flow typically includes the following steps:

1. **Find the instance:** look up by `serviceInstanceId`; if missing, return the appropriate error.
2. **Verify the service:** `serviceDefinitionId` must match the service the instance belongs to. Never allow an update to turn into a cross-service transfer.
3. **Read current state:** check whether the instance is currently provisioning, updating, or deprovisioning.
4. **Validate the target plan:** confirm the plan exists, belongs to the right service, and is still permitted for use.
5. **Check update permissions:** verify `plan_updateable` and the transition policy from the current plan to the target plan.
6. **Normalize parameters:** merge the request with the current configuration per update semantics; apply defaults and validate the schema.
7. **Check policies:** quota, tenant, deployment region, feature entitlements, and provider capabilities.
8. **Persist the operation:** save the target configuration, operation ID, status, and fingerprint before starting a long-running task.
9. **Execute the change:** call the provider directly if it completes quickly, or hand off to a worker if background processing is required.
10. **Update state and respond:** mark as succeeded only after the provider confirms the new configuration; return a synchronous or asynchronous response matching the outcome.

This flow should be split across an application service, repositories, and a provider adapter. The protocol adapter should not contain SQL, retry loops, or provider-specific logic.

## 7. Validating Plans and Transition Rules

The broker must clearly specify which plans can transition to which plans. For example:

| Current plan | Target plan | Illustrative rule |
|---|---|---|
| `small` | `standard` | Upgrade permitted, increasing quota and storage |
| `standard` | `production` | Permitted if tenant has sufficient quota and provider supports replicas |
| `production` | `small` | May be rejected if current data exceeds small plan limits |
| `standard` | `standard` | May be a parameter update or no-op if configuration is unchanged |

Do not rely solely on comparing plan names. Use stable plan IDs and a policy registry to determine characteristics, resource limits, and permitted transitions. If the target plan equals the current plan, the broker must still inspect parameters: the request may solely ask to resize storage or enable backups.

`previous_values` can help reveal which plan the platform thinks the instance is on. The broker should compare it with its internal record. If they differ, determine whether this is a stale request, a change applied elsewhere, or out-of-sync platform state. Never silently overwrite the actual state just because `previous_values` reports an older value.

## 8. Normalizing Parameters and Building the Target Configuration

An update request may carry a partial set of parameters. The broker must clearly define how omitted fields, `null` fields, and populated fields are interpreted, then construct an immutable target configuration for validation, provider calls, and operation records.

Example domain model:

```java
public record DatabaseConfiguration(
        int storageGb,
        boolean backupEnabled,
        String maintenanceWindow) {
}

public record UpdateDatabaseParameters(
        Integer storageGb,
        Boolean backupEnabled,
        String maintenanceWindow) {
}
```

An illustrative merge function for a partial update contract:

```java
public DatabaseConfiguration apply(
        DatabaseConfiguration current,
        UpdateDatabaseParameters changes) {
    return new DatabaseConfiguration(
            changes.storageGb() == null
                    ? current.storageGb()
                    : changes.storageGb(),
            changes.backupEnabled() == null
                    ? current.backupEnabled()
                    : changes.backupEnabled(),
            changes.maintenanceWindow() == null
                    ? current.maintenanceWindow()
                    : changes.maintenanceWindow());
}
```

This snippet is only valid if both `null` and an omitted field mean "no change." If the API needs to allow clearing a value with `null`, the DTO must retain whether the field appeared in the JSON. You can use a wrapper type representing presence or keep the input `JsonNode`/map to distinguish them. Do not let default deserialization behavior dictate contract semantics.

After merging, validate the complete target configuration. For instance, `storage_gb` may increase from 100 to 200 but cannot shrink to 50 if existing data already occupies 80 GB. `backup_enabled=true` is only valid if the plan and region support backups.

## 9. Synchronous and Asynchronous Processing

An update might take a few milliseconds if only changing internal metadata, or several minutes if resizing a database, migrating data, or creating replicas. The broker must choose a response model suited to the duration and provider capabilities.

### Synchronous Update

Used when the operation completes within a reasonable HTTP timeout and the broker can confirm the final state before responding. Basic flow:

1. Validate the request and instance state.
2. Call the provider to apply the update.
3. Wait for the provider to confirm the new configuration is active.
4. Persist the new plan/configuration and `AVAILABLE` state.
5. Return a synchronous response per the OSB API.

Do not return success immediately after issuing a command to an eventually consistent provider before confirming the outcome. If a timeout leaves the outcome uncertain, reconcile provider state before deciding to retry.

### Asynchronous Update

If the platform sends `accepts_incomplete=true` and the broker supports asynchronous operations, the broker can accept a long-running update. Typical flow:

1. Validate and check async capability.
2. Generate a unique operation ID.
3. Persist the operation with a snapshot of the target configuration and status `IN_PROGRESS`.
4. Ensure the job is durably queued, for example via a transactional outbox.
5. Return HTTP `202 Accepted` with the operation identifier.
6. The worker calls the provider, monitors progress, and updates status.
7. The platform polls the `last_operation` endpoint to check whether the update is still running, succeeded, or failed.

Example response body with operation ID:

```json
{
  "operation": "update-op-2026-0017"
}
```

When the platform polls, the broker returns the operation state per the OSB API contract, such as `in progress`, `succeeded`, or `failed`, along with an appropriate description on failure. `operation` must be stable enough for the platform to continue querying the same operation after losing connectivity.

If the request does not allow async while the update requires long-running execution, the broker must return the appropriate protocol error instead of arbitrarily switching to async. Supporting `accepts_incomplete` must stay consistent with the broker's capabilities and endpoint configuration.

## 10. State Management and Preventing Concurrent Requests

Updating is a state-changing operation and requires an explicit state transition model. For example:

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> UPDATE_PENDING: valid update received
    UPDATE_PENDING --> UPDATING: worker starts
    UPDATING --> AVAILABLE: provider confirms success
    UPDATING --> UPDATE_FAILED: recoverable or actionable error
    UPDATE_FAILED --> UPDATING: controlled retry/reconciliation
    UPDATE_FAILED --> AVAILABLE: previous configuration restored
    AVAILABLE --> DELETING: deprovision
    UPDATE_PENDING --> [*]: cancelled per policy if not started
```

Not every system needs these exact state names; what matters is defining which states permit updates, deletes, or binds. If an instance is `UPDATING`, a new update request can be rejected with a conflict or queued per policy. Never let two concurrent operations modify the same instance without serialization.

You can use optimistic locking with a version field, transactions, and unique constraints on active operations. For instance, when creating an operation, updating the instance record succeeds only if the version still matches the value just read. If another request has changed the state, the current request must abort and return an appropriate conflict error.

## 11. Idempotency and Retries for Updates

The platform may resend the same request if it did not receive a response. Updates must be designed so retries do not repeat unintended side effects.

One approach is building a fingerprint from:

- `serviceInstanceId`;
- operation type `UPDATE`;
- service ID and target plan ID;
- normalized target configuration;
- contract version used to normalize the request.

When receiving a request whose fingerprint matches an in-progress or completed operation, the broker returns the corresponding result/status instead of creating a new operation. If the same instance ID arrives with a different target configuration while an operation is running, the broker detects a conflict.

Broker-side idempotency is insufficient if the provider does not also support safe retries. The adapter should pass an idempotency key if the provider API supports one, or perform a read-before-retry check to verify whether the resource has already reached the target configuration. After a timeout, never assume the update command was not executed.

## 12. Error Handling and HTTP Response Mapping

Update errors may originate from the request, broker policies, instance state, or the provider. Categorize them before mapping to OSB API errors.

| Scenario | Broker handling | Typical API-contract response |
|---|---|---|
| Invalid JSON or parameters | Return validation error specifying the invalid field | `400 Bad Request` |
| Instance does not exist | Do not call provider; return not found error | `404 Not Found` |
| Service/plan does not exist or mismatch | Reject request | `400` or the spec error code for the case |
| Plan update not supported | Reject per capability and OSB API rules | `422 Unprocessable Entity` where specified |
| Instance has a conflicting active operation | Do not start a second operation | `409 Conflict` |
| Platform does not accept async for async-only operation | Do not run silently in background | OSB API-specified error for unaccepted async |
| Provider temporarily unavailable | Bounded retry or mark operation as recoverable failure | `5xx` if sync; failed state if async |

HTTP status codes and error body structures must match the implemented OSB API version. Do not turn every exception into a `500`, as that prevents the platform from distinguishing client errors, conflicts, and transient failures. Also never return internal details or credentials in error messages.

For async operations, failures occurring after returning `202` must be persisted in the operation state so `last_operation` reports the failure. The initial HTTP response cannot be altered once the platform has received it.

## 13. Security and Update Access Control

Updates can increase costs or expand access privileges, so the broker must enforce access checks on every call:

- Authenticate the calling platform and verify authorization on the service instance.
- Obtain the tenant/organization from authenticated context or trusted mappings; do not trust an arbitrary `tenant_id` in parameters.
- Verify the tenant is authorized to switch to the target plan and has sufficient quota.
- Validate parameters against schemas, policies, and provider limits.
- Never log tokens, passwords, or sensitive data inside parameters.
- Record audit events capturing who requested the update, before/after plan and configuration, operation ID, and timestamp.
- Limit detail in error messages so infrastructure endpoints or structure are not exposed.

If an update can alter permissions, such as widening CIDR blocks or enabling public access, apply specialized policies and require additional approvals depending on product requirements.

## 14. Example Update Orchestration Use Case

The use case should make validation order and transaction boundaries clear. The example below is illustrative application-layer code, not framework API signatures:

```java
public UpdateResult execute(UpdateCommand command) {
    ServiceInstance instance = instances.require(command.instanceId());
    instance.assertBelongsTo(command.serviceId());
    instance.assertUpdateAllowed();

    ServicePlan targetPlan = plans.require(command.planId());
    policies.assertPlanTransitionAllowed(
            instance.planId(), targetPlan.id(), instance.tenantId());

    DatabaseConfiguration target = configurationMapper.mergeAndValidate(
            instance.configuration(), command.parameters(), targetPlan);

    String fingerprint = fingerprints.create(
            instance.id(), targetPlan.id(), target, command.contractVersion());

    return operations.findByFingerprint(fingerprint)
            .map(UpdateResult::fromExisting)
            .orElseGet(() -> startUpdate(instance, targetPlan, target, fingerprint));
}
```

`startUpdate` can execute synchronously if the provider responds immediately, or persist an operation and dispatch a durable job. When saving the operation, write the target configuration and instance version in the same transaction; if publishing to a queue, a transactional outbox avoids committing to the database while losing the message.

Do not hold a database transaction open across a long-running provider call. Commit the `UPDATE_PENDING` state, perform the external work outside the transaction, and then open another transaction to record the outcome. If the provider supports its own operation polling, the worker can store the provider operation ID and check again later.

## 15. Testing `updateServiceInstance()`

Testing should span multiple layers:

**Unit tests for the use case:**

- Reject nonexistent instances or instances belonging to a different service.
- Reject nonexistent plans or disallowed plan transitions.
- Preserve old parameter values when omitted from the request under a partial update contract.
- Reject configurations exceeding quota or incompatible with the plan.
- Recognize duplicate requests and return the existing operation/result.
- Reject concurrent updates when the instance has an incompatible active operation.

**Tests for the response adapter:**

- Synchronous completion produces `async=false` and the right HTTP status.
- Asynchronous results contain an operation ID and map to `202 Accepted`.
- Business exceptions map to the proper error response types.

**Integration tests:**

- Send `PUT` to the OSB API endpoint with a valid request and verify the response.
- Send a request with `accepts_incomplete` and test the async branch.
- Poll `last_operation` until completion.
- Verify the broker persists the new plan/configuration after provider confirmation.
- Simulate timeouts, provider failures, and worker restarts.
- Resend the same request as a retry to verify no duplicate side effects occur.

Example test for merging configurations (using JUnit and AssertJ):

```java
@Test
void updateKeepsUnspecifiedFields() {
    DatabaseConfiguration current =
            new DatabaseConfiguration(100, false, "02:00-03:00");
    UpdateDatabaseParameters changes =
            new UpdateDatabaseParameters(null, true, null);

    DatabaseConfiguration updated = mapper.apply(current, changes);

    assertThat(updated.storageGb()).isEqualTo(100);
    assertThat(updated.backupEnabled()).isTrue();
    assertThat(updated.maintenanceWindow()).isEqualTo("02:00-03:00");
}
```

This test verifies one specific partial update rule. If the contract uses different semantics, adjust assertions to match the published rules. This test does not replace endpoint and provider adapter tests.

## 16. Common Implementation Pitfalls

**Updating the record before the provider succeeds:** the broker reports the new plan even though the resource still uses the old configuration. Store desired state separately and transition effective state only after provider confirmation.

**Blindly trusting `previous_values`:** platform-sent data may be stale. Cross-check against internal state and the provider before executing transitions.

**Treating `plan_updateable=true` as permitting every transition:** the capability only advertises service-level plan update support. The broker still needs per-pair policies and resource checks.

**Merging parameters as a full configuration:** omitted fields might unintentionally reset to defaults. Define partial vs. desired-state semantics explicitly and test them.

**Returning `202` before saving the operation:** the platform holds an operation token that the broker cannot look up or recover after a crash. Persist the operation durably before responding.

**Retrying provider updates without idempotency:** timeouts can cause the broker to apply changes multiple times. Use provider idempotency keys or state reconciliation before retrying.

**Allowing concurrent updates:** two requests may overwrite configurations or finish out of order. Use locking, version checks, or per-instance serialization.

**Logging raw parameters:** this can leak secrets. Log only necessary fields and mask sensitive data.

## 17. Broker Update Implementation Sequence

When implementing `updateServiceInstance()` for a service plan, you can follow this sequence:

1. Identify which services and plans support updates; advertise `plan_updateable` accurately.
2. Define parameter schemas and semantics for create/update, including omitted fields and `null`.
3. Build the effective configuration model and plan transition policy registry.
4. Implement repositories for reading instances, operations, and versions with proper transactions/locking.
5. Build the use case to validate, merge parameters, check quotas, and create desired state.
6. Build the provider adapter with timeouts, idempotency, and reconciliation.
7. Register the `ServiceInstanceService` bean and map `UpdateServiceInstanceRequest` to the command.
8. Return `UpdateServiceInstanceResponse` synchronously or asynchronously matching the outcome and platform capabilities.
9. Expose `last_operation` so the platform can poll asynchronous updates.
10. Test old/new requests, retries, conflicts, provider errors, rollbacks, and existing instances.

When `updateServiceInstance()` is implemented with clear boundaries between protocol requests/responses, business use cases, state storage, and provider adapters, the broker can update plans or parameters while preserving consistency. The platform receives contract-compliant responses, while the broker retains resilience across long-running operations, retried requests, and provider failures.

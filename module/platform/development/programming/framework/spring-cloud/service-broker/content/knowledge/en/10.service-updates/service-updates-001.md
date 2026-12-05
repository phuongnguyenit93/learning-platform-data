# PATCH /v2/service_instances/{instance_id} and the plan_updateable Condition

The Open Service Broker API (OSB API) uses the **PATCH /v2/service_instances/{instance_id}** endpoint to request a service broker to update an already-provisioned service instance. The request may change configuration parameters permitted by the broker or transition the instance to another service plan if the offering advertises plan update support.

In Spring Cloud Open Service Broker (SCOSB), this business logic is implemented through the **ServiceInstanceService** abstraction and its corresponding update handler method. The broker must authenticate and validate the request, inspect the instance and plan, determine whether the change is allowed, and only then invoke the provider. In particular, the **plan_updateable** attribute in the catalog is a capability signal advertised by the broker to the platform; it does not mean that every plan transition is valid.

This lesson belongs to the **SPRING_CLOUD_SERVICE_BROKER** module and focuses on the PATCH request structure, the meaning of **plan_updateable**, source/target plan validation rules, parameter updates, synchronous or asynchronous responses, idempotency, and how to organize the implementation in Spring Cloud.

## 1. What Is PATCH Used For?

A service instance is created via a provision request. Once active, the user may need to modify its configuration, such as increasing database storage, changing backup retention periods, or upgrading the plan from **small** to **standard**. The platform sends an update request to the broker, and the broker decides whether the change is supported and coordinates with the provider to execute it.

Standard endpoint:

~~~http
PATCH /v2/service_instances/{instance_id}
~~~

**instance_id** is the identifier of the service instance assigned by the platform and used throughout the resource lifecycle. The broker uses this ID to look up its internal record and identify the provider resource ID, current plan, state, and provisioned configuration.

General flow:

~~~mermaid
sequenceDiagram
    actor User as User
    participant P as Platform
    participant B as Service broker
    participant DB as Broker store
    participant V as Validator / Policy
    participant S as Service provider

    User->>P: Request plan or configuration change
    P->>B: PATCH /v2/service_instances/{instance_id}
    B->>DB: Read instance and current state
    DB-->>B: Service, plan, provider resource, version
    B->>V: Check permissions and update conditions
    V-->>B: Change is valid
    B->>DB: Record operation / state
    B->>S: Update resource
    S-->>B: Update result
    B->>DB: Save new plan and configuration
    B-->>P: 200 OK or 202 Accepted
~~~

PATCH does not create a new service instance. It changes the desired state of an existing instance. The broker must preserve the instance identifier and necessary history so that subsequent fetch, bind, unbind, or deprovision requests continue referencing the correct resource.

## 2. Update Request Structure

An update request may contain the following fields:

| Field | Role |
|---|---|
| **service_id** | ID of the service offering to which the instance belongs |
| **plan_id** | ID of the plan that the platform wants the instance to use after the update |
| **parameters** | Configuration parameters allowed to be updated according to the broker's contract |
| **previous_values** | Information about previous values known to the platform, helping the broker identify changes |
| **context** | Platform context if used in the deployment environment |

Example request upgrading a database from a small plan to a standard plan:

~~~http
PATCH /v2/service_instances/instance-7f31?accepts_incomplete=true
Content-Type: application/json
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
~~~

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-pg-standard",
  "parameters": {
    "storageGb": 200,
    "backupEnabled": true,
    "backupRetentionDays": 14
  },
  "previous_values": {
    "service_id": "svc-postgresql",
    "plan_id": "plan-pg-small",
    "organization_id": "org-123",
    "space_id": "space-456"
  }
}
~~~

This is illustrative data. The broker needs to determine the exact update schema advertised by the offering and the fields supported by the OSB API/platform version in use.

### Meaning of Each Part

**service_id** identifies the offering of the instance. During a normal update, the service offering cannot be changed arbitrarily. The broker must verify that the service ID sent in the request matches the service ID stored for the instance. Moving to a different service type is typically a separate migration process, not changing `service_id` via PATCH.

**plan_id** identifies the target plan. If the platform sends a plan ID different from the current plan, the broker must check plan update capability and the transition policy. If the plan has not changed, the request may still update supported parameters.

**parameters** contains the new configuration according to the update schema. The broker must distinguish between omitted parameters, parameters sent with a null value, and parameters sent with a specific value according to the offering's contract. Do not assume that every omitted field must be reset to its default.

**previous_values** can inform the broker what old values the platform sees, such as the previous plan or organization/space context. This is supporting information for comparing changes; the broker must still read the authoritative state from its own store and the provider when necessary. Do not use client-supplied `previous_values` as the sole proof of the current plan or state.

## 3. What Is plan_updateable?

In the OSB API catalog, a service definition has a **plan_updateable** attribute for the broker to advertise plan change capability for that service offering.

Abbreviated catalog example:

~~~json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "plan-pg-small",
          "name": "small",
          "description": "Small database instance"
        },
        {
          "id": "plan-pg-standard",
          "name": "standard",
          "description": "Standard database instance"
        }
      ]
    }
  ]
}
~~~

When **plan_updateable** is true, the platform knows that the broker supports plan transitions for instances belonging to that offering and may display plan upgrade/downgrade actions. If the attribute is omitted or false, the platform should not offer plan transition operations for that service.

Three things must be distinguished:

1. **Service-level capability:** `plan_updateable` indicates whether the offering supports plan changes.
2. **Plan-pair-level conditions:** even if the offering supports plan updates, not every source and target plan pair can be transitioned. For example, downgrading from enterprise to small is not supported if the current storage exceeds the small limit.
3. **Instance-level conditions:** the specific instance must be in a state that permits updates, the caller must be authorized, and the provider must support the change at the time of the request.

Therefore, **plan_updateable=true** is a general capability advertisement, not an automatic permit for every transition. The broker always needs to enforce actual policies.

### Configuring the Attribute in Spring Cloud Open Service Broker

When using SCOSB, the service definition built in the catalog can declare this capability:

~~~java
import java.util.List;

import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.model.catalog.Plan;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;

Catalog catalog = Catalog.builder()
        .serviceDefinitions(List.of(
                ServiceDefinition.builder()
                        .id("svc-postgresql")
                        .name("postgresql")
                        .description("Managed PostgreSQL database")
                        .bindable(true)
                        .planUpdateable(true)
                        .plans(List.of(
                                Plan.builder()
                                        .id("plan-pg-small")
                                        .name("small")
                                        .description("Small database instance")
                                        .build(),
                                Plan.builder()
                                        .id("plan-pg-standard")
                                        .name("standard")
                                        .description("Standard database instance")
                                        .build()
                        ))
                        .build()
        ))
        .build();
~~~

**planUpdateable(true)** is set on **ServiceDefinition**, because it is a capability of the service offering. It is not an attribute of each individual Plan object. The broker still needs to validate the specific plan pair during the service update.

If the broker does not support changing plans, it should advertise **plan_updateable=false** or leave the attribute at the default value defined by the framework's catalog model. Do not declare true just so the platform displays an upgrade button when the provider is not yet capable of performing it.

## 4. Distinguishing Parameter Updates from Plan Updates

A PATCH request may update parameters without changing the plan, or change the plan. The two cases require different validations.

| Scenario | plan_id in request | Key conditions |
|---|---|---|
| Parameter-only change | Matches current plan | Update schema allows the fields; instance and provider support it |
| Plan upgrade | Different from current plan, higher target plan | `plan_updateable=true`, plan pair is permitted, and provider can upgrade |
| Plan downgrade | Different from current plan, lower target plan | `plan_updateable=true`, data/resources meet target plan limits |
| Plan update not supported | Different from current plan | Broker rejects the plan change request |
| Only current plan ID sent | Matches current plan | May be a parameter update or a no-op request; handle consistently |

Some offerings may only allow upgrades and not downgrades. Some providers require stopping the instance or running a migration before changing plans. This policy belongs to the broker and provider and cannot be inferred solely from the ordering of plan names.

### Example Transition Rules

Suppose there are three plans:

| Plan | Maximum capacity | Can transition to |
|---|---:|---|
| small | 100 GB | standard |
| standard | 500 GB | enterprise |
| enterprise | 2,000 GB | Direct downgrade not supported |

For an instance currently on the **small** plan, a request to switch to **standard** may be accepted if current capacity, quota, and the provider allow it. A request to move from **enterprise** to **small** must be rejected if the current data or configuration exceeds the target plan's limits.

Supported transitions should be represented as an explicit policy rather than comparing plan name strings or assuming a higher-priced plan is a larger plan.

## 5. Validating the Update Schema of Parameters

The catalog may advertise a dedicated schema for the update operation. This schema describes the parameters the platform may send, but the broker must still validate them server-side.

Example update schema:

~~~json
{
  "schemas": {
    "service_instance": {
      "update": {
        "parameters": {
          "type": "object",
          "additionalProperties": false,
          "properties": {
            "storageGb": {
              "type": "integer",
              "minimum": 10,
              "maximum": 500
            },
            "backupEnabled": {
              "type": "boolean"
            },
            "backupRetentionDays": {
              "type": "integer",
              "minimum": 7,
              "maximum": 35
            }
          }
        }
      }
    }
  }
}
~~~

The update schema needs to be designed separately from the create schema when there are fields that can only be set at provision time. For example, **databaseName** or **region** may be immutable after instance creation; the broker should not include them in the update schema if changing them is not supported.

Broker-side validation should verify:

- Whether the field is in the allowlist of the update operation.
- Whether the data type is correct; do not coerce strings into numbers or booleans.
- Whether the value falls within the target plan limits or update policy.
- Whether interdependent fields are valid together, for example backup retention only makes sense when backups are enabled.
- Whether the parameter can be changed in the instance's current state.
- Whether the new plan supports the submitted configuration.

With PATCH, do not assume the request body follows JSON Merge Patch. How omitted fields, nulls, and default values are interpreted must be defined by the service broker's parameters contract. Some brokers treat parameters as the complete desired configuration; others treat them as a set of deltas. This must be documented and enforced consistently.

## 6. PATCH Processing Workflow in the Broker

An update flow can be broken down into the following steps:

1. Authenticate the platform and the caller's permissions.
2. Look up the service instance by `instance_id`.
3. Read the service ID, current plan, current configuration, state, and provider resource ID from the broker data store.
4. Confirm that `service_id` in the request matches the service ID stored for the instance.
5. Determine the target plan and compare it with the current plan.
6. If the plan changed, check `plan_updateable`, the source/target plan pair, and the migration policy.
7. Validate the update schema, parameters, quota, and provider limits.
8. Verify that the instance is in an updatable state and has no conflicting operation.
9. Persist the operation or update state before executing side effects.
10. Call the provider to modify the configuration or transition the plan.
11. Save the new plan/configuration after the provider confirms success.
12. Return a synchronous or asynchronous response according to the capabilities and requirements of the platform.

~~~mermaid
flowchart TD
    A["PATCH request"] --> B["Load instance by instance_id"]
    B --> C{"Instance exists and authorized?"}
    C -->|"No"| X["Return OSB error"]
    C -->|"Yes"| D["Check service_id"]
    D --> E["Compare current plan and target plan"]
    E --> F{"Plan changed?"}
    F -->|"Yes"| G{"plan_updateable is true?"}
    G -->|"No"| X
    G -->|"Yes"| H["Validate transition policy"]
    F -->|"No"| I["Validate update parameters"]
    H --> I
    I --> J{"Parameters, quota and state valid?"}
    J -->|"No"| X
    J -->|"Yes"| K["Persist update operation"]
    K --> L["Apply provider change"]
    L --> M{"Provider succeeded?"}
    M -->|"No"| N["Record failure / reconcile"]
    M -->|"Yes"| O["Persist new plan and configuration"]
    O --> P["Return 200 or 202 workflow result"]
~~~

Persisting the operation and state before calling the provider helps the broker recover after a restart. However, the broker also needs to handle failure windows: the provider may have applied the change before the broker could save the result. Idempotency and reconciliation mechanisms help detect the true state and avoid re-running unsafe migrations.

## 7. Implementing Update via ServiceInstanceService

Spring Cloud Open Service Broker provides the **ServiceInstanceService** interface for brokers to handle the service instance lifecycle. The update logic should use the request model provided by the framework and delegate the data to a dedicated business logic layer.

An organizational structure could look like this:

~~~text
ServiceInstanceService
        |
        v
ServiceInstanceUpdateHandler
        |
        +--> InstanceRepository
        +--> CatalogService / PlanPolicyRepository
        +--> UpdateParameterValidator
        +--> PlanTransitionPolicy
        +--> OperationRepository
        +--> ProviderClient
~~~

The code below is a skeleton illustrating business responsibilities. Specific accessor and constructor names must be checked against the SCOSB version in the project:

~~~java
public Mono<UpdateServiceInstanceResponse> updateServiceInstance(
        UpdateServiceInstanceRequest request) {

    String instanceId = request.getServiceInstanceId();

    return instanceRepository.findById(instanceId)
            .switchIfEmpty(Mono.error(
                    new ServiceInstanceNotFoundException(instanceId)))
            .flatMap(instance -> authorizationService
                    .checkCanUpdate(request, instance)
                    .thenReturn(instance))
            .flatMap(instance -> planPolicyRepository
                    .load(instance.getServiceId(),
                            request.getPlanId())
                    .switchIfEmpty(Mono.error(
                            new PlanNotAvailableException()))
                    .map(targetPlan -> new UpdateContext(
                            instance, targetPlan, request)))
            .flatMap(updateValidator::validate)
            .flatMap(updateHandler::execute)
            .map(result -> UpdateServiceInstanceResponse.builder()
                    .build());
}
~~~

This is a skeleton to illustrate layering, not a complete implementation for every SCOSB version. In a real application:

- **InstanceRepository** reads the current state and controls concurrent updates.
- **AuthorizationService** verifies that the caller has permissions on the instance and tenant.
- **PlanPolicyRepository** reads the service definition, target plan, and limits.
- **UpdateValidator** validates parameters and state.
- **PlanTransitionPolicy** decides whether the plan pair can transition.
- **OperationRepository** persists the operation state and identifier.
- **ProviderClient** calls the provider's management API.
- The response builder is configured based on the synchronous or asynchronous result returned by the handler.

Do not place provider-calling logic in the controller or in a simple mapping step. A dedicated handler class allows testing plan transition rules and error handling independently of the HTTP protocol.

### Example plan_updateable Check

Pseudocode:

~~~java
void validatePlanChange(
        ServiceDefinition service,
        String currentPlanId,
        String targetPlanId) {

    if (currentPlanId.equals(targetPlanId)) {
        return; // No plan change; still validate update parameters.
    }

    if (!service.isPlanUpdateable()) {
        throw new PlanUpdateNotSupportedException();
    }

    if (!transitionPolicy.canTransition(
            currentPlanId, targetPlanId)) {
        throw new InvalidPlanTransitionException(
                currentPlanId, targetPlanId);
    }
}
~~~

Getter names may vary depending on the model version. The key point is to retrieve `plan_updateable` from the catalog's service definition and use a broker-side policy to validate the actual transition. Do not take a boolean sent by the client in `parameters` to decide whether plan changes are permitted.

## 8. Synchronous and Asynchronous Responses

An update may complete quickly or require a long time, such as expanding storage, relocating data, or migrating a database.

### Synchronous Update

If the provider finishes within the request processing time, the broker saves the new state and returns **200 OK**. The platform can treat the update as complete and proceed with dependent operations.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{}
~~~

### Asynchronous Update

If the operation needs to run in the background, the platform must inform the broker that it accepts asynchronous processing using the query parameter:

~~~http
PATCH /v2/service_instances/instance-7f31?accepts_incomplete=true
~~~

The broker can record the operation, return **202 Accepted** with an operation identifier, and process the provider change in the background:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operation": "resize-storage-op-981"
}
~~~

The platform uses the `last_operation` endpoint to poll progress:

~~~http
GET /v2/service_instances/instance-7f31/last_operation?operation=resize-storage-op-981
~~~

The status response may look like:

~~~json
{
  "state": "in progress",
  "description": "Increasing database storage"
}
~~~

When finished, the broker returns **succeeded** or **failed** per the OSB API contract. The platform should not send a new update that depends on the previous result before the current operation reaches a terminal state.

If the broker needs to process asynchronously but the platform does not send **accepts_incomplete=true**, the broker must not silently accept a background operation that the platform cannot track. Return the OSB API-specified error for unaccepted async processing (typically **422 Unprocessable Entity** with the **AsyncRequired** error).

In SCOSB, the update response can be built with an async flag and operation identifier according to the library version's API. Check **UpdateServiceInstanceResponse** and the documentation for your version before choosing a specific builder method.

## 9. Idempotency and Handling Duplicate Requests

The platform may resend PATCH if the connection times out without receiving a response, while the broker or provider has already started modifying the resource. If the broker treats every request as a new update, it could run a migration twice, expand storage repeatedly, or create duplicate operations.

The broker should identify duplicate requests using a combination of:

- `instance_id` and operation type.
- Service ID and target plan ID.
- Normalized parameters.
- Current operation and request fingerprint.
- Operation ID / provider operation if supplied by the provider.

If the exact same request has already been processed or is currently running, the broker should return the existing result/operation per the contract instead of creating a new side effect. If a new request conflicts with an in-progress operation, the broker needs to reject it or ask the platform to wait for completion, according to defined policy.

Do not rely solely on `previous_values` to determine whether a request is a retry. That is platform-supplied data; the broker must cross-check against its stored state and operations.

## 10. Concurrent Updates and Instance State

Two users or two automation processes might send PATCH almost simultaneously for the same instance. For example, one request upgrades the plan to standard, while another changes storage and resubmits the small plan. Without concurrency control, the final state may become inconsistent with the provider.

You can apply:

- **Optimistic locking:** store the instance version; only update if the version remains the same as when read.
- **Pessimistic lock or per-instance queue:** allow only one update to affect an instance at a time.
- **State machine:** only accept updates when the instance is in READY or another defined permissible state.
- **Operation ownership:** each operation stores instance ID, target plan, target parameters, and status.
- **Reconciliation:** reconcile broker state with the provider after timeouts, crashes, or partial failures.

Example state transitions:

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> UPDATING: PATCH accepted
    UPDATING --> READY: Provider success + persist
    UPDATING --> UPDATE_FAILED: Provider failure
    UPDATE_FAILED --> READY: Reconcile / rollback completed
    UPDATING --> UPDATING: Poll status
    READY --> DEPROVISIONING: DELETE
~~~

Do not transition the instance back to READY immediately upon sending the provider request. Mark the update as succeeded only when the provider has confirmed the change and the broker has persisted the latest state. If the provider performs a partial update, the broker must record the failure state and have a clear recovery or reconciliation procedure.

## 11. Error Handling During Update

The broker should distinguish between validation errors, policy errors, state errors, and provider errors.

| Scenario | Handling approach |
|---|---|
| `instance_id` does not exist | Return not found error per OSB API |
| `service_id` does not match instance | Reject request |
| Offering does not enable `plan_updateable` but plan ID changes | Reject plan change request |
| Target plan does not exist or no longer accepts updates | Reject per policy |
| Plan pair does not support transition | Return descriptive business error |
| Parameters have wrong type or exceed limits | Return invalid parameters error |
| Instance is currently provisioning/updating/deprovisioning | Reject or ask to wait per state machine |
| Caller lacks permission | Return authorization error without leaking another tenant's data |
| Provider timeout | Track operation, retry safely, or reconcile |
| Broker state persistence fails after provider succeeds | Record inconsistency and reconcile |

Do not return stack traces, SQL, provider credentials, or internal data in responses. Every error should include a correlation ID so operations teams can link the request, operation, and provider call in logs.

If the provider times out, do not assume the provider has not applied the change. The request may have reached the provider and been applied before the connection dropped. The broker needs to query provider status or use the provider's operation ID/idempotency key to determine the outcome before retrying.

## 12. Testing PATCH and plan_updateable

Both catalog metadata and update endpoint behavior must be tested.

| Test case | Expected result |
|---|---|
| `plan_updateable=false`, plan ID unchanged | Parameters can be updated if schema and policy allow |
| `plan_updateable=false`, plan ID changed | Plan change request is rejected |
| `plan_updateable=true`, permitted plan pair transition | Provider receives the expected update request |
| `plan_updateable=true`, forbidden plan pair | Request is rejected before side effects |
| Valid update parameters | Broker updates and persists new configuration |
| Parameters contain unknown field | Validation fails; provider is not called |
| Missing or wrong service ID | Request is rejected |
| Instance does not exist | Return not found error |
| Instance has an active operation | Conflicting update is not executed |
| Provider completes synchronously | Return 200 and save new state |
| Provider needs background processing, platform accepts async | Return 202 and operation ID |
| Provider needs background processing, platform does not accept async | Return appropriate `AsyncRequired` error |
| Retry of same request | Does not create duplicate side effects |
| Two concurrent PATCH requests | Version/lock prevents inconsistent overwrites |
| Provider succeeds but broker restarts before saving | Reconciliation recovers correct state |

Example unit test for plan transition policy:

~~~java
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class PlanTransitionPolicyTest {

    private final PlanTransitionPolicy policy =
            new PlanTransitionPolicy();

    @Test
    void allowsSamePlanWhenPlanUpdatesAreDisabled() {
        assertThatCode(() -> policy.validate(
                false,
                "plan-pg-small",
                "plan-pg-small"))
                .doesNotThrowAnyException();
    }

    @Test
    void rejectsPlanChangeWhenServiceDoesNotSupportIt() {
        assertThatThrownBy(() -> policy.validate(
                false,
                "plan-pg-small",
                "plan-pg-standard"))
                .isInstanceOf(PlanUpdateNotSupportedException.class);
    }

    @Test
    void rejectsUnsupportedTransitionEvenWhenCapabilityIsEnabled() {
        assertThatThrownBy(() -> policy.validate(
                true,
                "plan-pg-enterprise",
                "plan-pg-small"))
                .isInstanceOf(InvalidPlanTransitionException.class);
    }
}
~~~

This is a test example for an independent policy class; real implementations should inject the project's transition matrix and exceptions. Beyond unit tests, there should be HTTP integration tests sending PATCH directly to the broker, verifying status codes, bodies, operation polling, and that the provider is only invoked when the request is valid.

## 13. Safe Update Implementation Checklist

Before advertising update capability for a service offering, verify the following points:

- The service definition declares `plan_updateable` accurately reflecting the broker's real capabilities.
- The catalog schema includes an update schema matching the supported parameters.
- The broker verifies `service_id`, instance ID, current plan, and target plan.
- Plan transition policies are clearly defined per plan pair.
- Parameter, quota, authorization, and state validations run before side effects.
- The provider API supports updates or has an appropriate migration workflow.
- Operations are persisted durably and can be polled after a restart.
- Retries do not repeat side effects; concurrent requests are controlled.
- The broker saves the new plan/configuration after the provider confirms.
- Reconciliation exists for cases where the provider succeeds before the broker records the result.
- Responses and logs do not leak secrets.
- Unit tests, HTTP integration tests, and platform contract tests are in place.

## Conclusion

**PATCH /v2/service_instances/{instance_id}** enables a platform to ask a broker to update the configuration or plan of an existing service instance. The **plan_updateable** attribute in the service definition advertises that the offering supports plan changes; the broker must still verify the source plan, target plan, instance state, quotas, permissions, and provider capabilities. In Spring Cloud Open Service Broker, place update logic inside **ServiceInstanceService**, separate validation and transition policies, persist operations durably, handle synchronous/asynchronous flows per the OSB API, and guarantee safe retries. When these conditions are consistently enforced, the platform can provide a service upgrade experience while the broker retains full control over resource lifecycle and state.

## References

- [Open Service Broker API Specification — Updating a Service Instance](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md) — PATCH request, `previous_values`, `accepts_incomplete`, `last_operation`, and catalog capabilities.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — `ServiceInstanceService`, request/response models, and operation handling.
- [Spring Cloud Open Service Broker — ServiceDefinition API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/model/catalog/ServiceDefinition.html) — catalog model and the `planUpdateable` property.
- [Spring Cloud Open Service Broker — UpdateServiceInstanceResponse API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/model/instance/UpdateServiceInstanceResponse.html) — response for the update operation.

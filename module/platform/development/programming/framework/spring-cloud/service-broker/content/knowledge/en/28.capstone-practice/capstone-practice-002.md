# Completing the Lifecycle of Instance Provisioning, Retrieval, Updating, and Deprovisioning

## Capstone Objectives

In this comprehensive hands-on exercise, you build a Spring Cloud Service Broker that provides a managed PostgreSQL service for the Orders application. The platform can view the catalog, request provisioning of a service instance, track asynchronous operations, retrieve instance metadata, change the plan or configuration, create bindings for the application, and finally deprovision the instance.

The capstone combines the core capabilities of a broker according to the Open Service Broker API (OSB API):

- Publish a service offering and service plans with stable IDs.
- Provision an instance according to plan and parameters.
- Persist instance and operation state durably.
- Handle repeated requests safely using idempotency.
- Support asynchronous operations and the last_operation endpoint.
- Retrieve instances within platform/tenant scope.
- Update the plan or configuration according to compatibility policies.
- Bind/unbind credentials for consumers.
- Deprovision and verify that provider resources have been reclaimed.
- Protect credentials, isolate multiple tenants, and observe processing durations.

The expected result is an end-to-end testable lifecycle flow that can recover when the broker or provider times out and does not create duplicate databases when the platform retries requests.

## 1. Problem Statement and Real-World Scenario

An internal platform allows teams to create databases for their applications without calling cloud provider APIs directly. The platform only knows about the broker and the broker's catalog. The broker is responsible for creating the PostgreSQL database, granting access, managing changes, and reclaiming resources.

Sample scenario:

| Component | Value |
|---|---|
| Service offering | Managed PostgreSQL |
| Service ID | postgres-managed |
| Small plan | development |
| Standard plan | standard |
| Large plan | production |
| Consumer | orders-api |
| Instance ID | orders-db-01 |
| Binding ID | orders-api-binding |
| Provider | PostgreSQL service or PostgreSQL Operator |

The development plan can provision a small database for testing environments. The standard plan includes backups and higher connection limits. The production plan offers large capacity, backup/HA policies, and stricter operational requirements. Resource values in this example are illustrative only; the broker must advertise the exact limits and capabilities the provider actually supports.

### Role of Each Component

- **Platform:** calls the OSB API, manages service instances in the marketplace experience, and binds instances to applications.
- **Spring Cloud Service Broker:** authenticates requests, validates plans/parameters, manages lifecycle, idempotency, and operations.
- **Operation worker:** executes long-running work, retries, and reconciles outcomes.
- **Provider adapter:** translates domain requests into API calls to the PostgreSQL provider or Operator.
- **Persistence:** stores instances, bindings, operations, idempotency fingerprints, and the outbox.
- **Secret manager:** stores credentials and supports rotation/revocation.
- **Monitoring:** tracks provision duration, backlog, operation age, provider latency, and errors.

~~~mermaid
flowchart TB
    P[Cloud platform / marketplace] -->|OSB API| B[Spring Cloud Service Broker]
    B --> A[Application and domain services]
    A --> R[(Instance, binding, operation DB)]
    A --> O[(Transactional outbox)]
    O --> Q[Queue]
    Q --> W[Lifecycle workers]
    W --> PA[Provider adapter]
    PA --> PG[(PostgreSQL provider)]
    W --> SM[Secret manager]
    B --> M[Metrics, logs and traces]
    W --> M
    P -->|Application binding| SM
~~~

## 2. OSB API Scope and Retrieval Concepts

The OSB API provides a standard contract for catalog, provision, update, deprovision, binding, and operation polling. Common endpoints used in the capstone:

| HTTP | Endpoint | Purpose |
|---|---|---|
| GET | /v2/catalog | Read offerings and plans |
| PUT | /v2/service_instances/{instance_id} | Provision a service instance |
| PATCH | /v2/service_instances/{instance_id} | Update a service instance |
| DELETE | /v2/service_instances/{instance_id} | Deprovision a service instance |
| GET | /v2/service_instances/{instance_id}/last_operation | Poll operation status |
| PUT | /v2/service_instances/{instance_id}/service_bindings/{binding_id} | Create a binding |
| DELETE | /v2/service_instances/{instance_id}/service_bindings/{binding_id} | Delete a binding |

### Distinguishing Instance Retrieval and Operation Polling

The OSB API does not define a generic GET endpoint for the platform to read full service instance details by instance ID. The last_operation endpoint only returns the status of a lifecycle operation, such as provision or update, rather than serving as a full instance inventory API.

Therefore, in the capstone, these two needs must be separated:

1. **OSB operation polling:** the platform calls GET last_operation per contract to know whether an operation is still in progress, succeeded, or failed.
2. **Instance metadata lookup:** the broker reads the instance from the repository in the application service; if an admin interface or inventory API is needed, build a separate internal endpoint with authentication/authorization, tenant scope, and redacted responses.

Do not add a custom GET service instance endpoint to the public OSB contract and treat it as a standard endpoint. If the platform has its own API to display instances, the platform can use data it persists itself or integrate a separately published management API.

### ID Types That Must Not Be Conflated

| ID | Lifecycle | Meaning |
|---|---|---|
| service_id | Stable per offering | Selects the service type |
| plan_id | Stable per plan | Selects size/features |
| instance_id | Provided by platform | Identifies the service instance within platform scope |
| binding_id | Provided by platform | Identifies a consumer binding |
| operation ID | Generated/returned by broker | Tracks a lifecycle operation |
| provider_resource_id | Generated by provider | Identifies the actual database |

The broker must store the mapping between these IDs. Do not use the provider resource ID as the instance ID, and do not use a Kubernetes resourceVersion/UID in place of an operation ID.

## 3. Functional Requirements and Acceptance Criteria

### Functional Requirements

1. The catalog returns the postgres-managed offering and three plans with stable IDs.
2. Provisioning validates the service ID, plan ID, parameters, and context.
3. The broker durably creates an instance record and an operation record.
4. Retry requests with the same instance and same intent do not create a second database.
5. Requests with the same instance ID but an incompatible payload must be rejected according to policy.
6. Long-running operations are returned as asynchronous responses when the caller allows it.
7. The platform polls last_operation until reaching a terminal state.
8. Operators can retrieve instance metadata within tenant scope.
9. Update checks whether the plan transition and parameters are supported.
10. Deprovision reclaims provider resources and credentials according to policy.
11. Binding creates dedicated credentials per consumer; unbinding revokes credentials.
12. All endpoints and workers enforce ownership checks.

### Acceptance Criteria

| Item | Verification Criterion |
|---|---|
| Catalog | JSON matches contract; service_id/plan_id are stable |
| Provision | Creates exactly one instance and returns appropriate sync/async response |
| Operation | last_operation reflects durable state, independent of process memory |
| Retrieval | Looks up the right instance within platform/tenant scope without exposing secrets |
| Update | Only changes attributes supported by the plan/provider |
| Binding | Each binding has dedicated credentials and is stored securely |
| Unbind | Provider credentials are revoked and secrets are handled per retention policy |
| Deprovision | Provider resources are reclaimed or clearly reconciled |
| Idempotency | Retries do not duplicate provider side effects |
| Recovery | Restarts do not lose operations or create duplicate resources |
| Security | Tenant A cannot read/modify/delete Tenant B's resources |
| Monitoring | Tracks duration, backlog, and oldest incomplete age |

## 4. Catalog and Plan Design

The catalog is the contract the platform uses to discover services. Service IDs and plan IDs must remain stable across deployments. Do not use display names as business keys because display names can change or be translated.

Abbreviated example response:

~~~json
{
  "services": [
    {
      "id": "postgres-managed",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL for application workloads",
      "bindable": true,
      "plans": [
        {
          "id": "development",
          "name": "Development",
          "description": "Small database for development",
          "free": false
        },
        {
          "id": "standard",
          "name": "Standard",
          "description": "Production-ready database with backup",
          "free": false
        },
        {
          "id": "production",
          "name": "Production",
          "description": "Larger database with enhanced availability",
          "free": false
        }
      ]
    }
  ]
}
~~~

The actual response must follow the schema and capabilities of the OSB API version advertised by the broker. Fields such as metadata, plan_updateable, maintenance_info, or dashboard_url should only be declared when the implementation actually supports them.

### Plan Definition in the Domain

~~~java
public record PlanDefinition(
        String id,
        String displayName,
        int storageGiB,
        int maxConnections,
        boolean backupEnabled,
        boolean highAvailability,
        Set<String> allowedRegions) {
}
~~~

Example plan mapping:

~~~java
Map<String, PlanDefinition> plans = Map.of(
    "development", new PlanDefinition(
        "development", "Development", 10, 20,
        false, false, Set.of("region-a")),
    "standard", new PlanDefinition(
        "standard", "Standard", 50, 100,
        true, false, Set.of("region-a", "region-b")),
    "production", new PlanDefinition(
        "production", "Production", 200, 300,
        true, true, Set.of("region-a", "region-b"))
);
~~~

The catalog service and application service must use the exact same source of plan definitions. If the catalog advertises a plan that the provider adapter cannot execute, the platform will let users request a nonexistent configuration.

## 5. Lifecycle Data Model

A baseline design has three main aggregates: ServiceInstance, ServiceBinding, and ServiceOperation. OutboxEvent and ProviderAttempt can be added to manage event delivery and provider call history.

### Service Instance

~~~sql
CREATE TABLE service_instance (
    platform_id          VARCHAR(128) NOT NULL,
    tenant_id            VARCHAR(128) NOT NULL,
    instance_id          VARCHAR(128) NOT NULL,
    service_id           VARCHAR(128) NOT NULL,
    plan_id              VARCHAR(128) NOT NULL,
    instance_state       VARCHAR(32) NOT NULL,
    provider_resource_id VARCHAR(256),
    parameters_json      JSON,
    created_at           TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at           TIMESTAMP WITH TIME ZONE NOT NULL,
    version              BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (platform_id, tenant_id, instance_id)
);
~~~

This schema is an example and should be adjusted to the database in use. Parameters may contain sensitive data or personal information; do not store plaintext arbitrarily. Only store required attributes, encrypt them, or offload secrets to a secret manager.

### Service Operation

~~~sql
CREATE TABLE service_operation (
    operation_id       VARCHAR(128) PRIMARY KEY,
    platform_id        VARCHAR(128) NOT NULL,
    tenant_id          VARCHAR(128) NOT NULL,
    instance_id        VARCHAR(128) NOT NULL,
    operation_type     VARCHAR(32) NOT NULL,
    operation_state    VARCHAR(32) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    accepted_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    completed_at       TIMESTAMP WITH TIME ZONE,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    safe_error_code    VARCHAR(64),
    safe_description   VARCHAR(512),
    version            BIGINT NOT NULL DEFAULT 0
);
~~~

The operation record is the source of truth for serving last_operation and recovering workers after a restart. Never store operation state solely in Java variables, futures, or queue messages.

### Service Binding

~~~sql
CREATE TABLE service_binding (
    platform_id       VARCHAR(128) NOT NULL,
    tenant_id         VARCHAR(128) NOT NULL,
    instance_id       VARCHAR(128) NOT NULL,
    binding_id        VARCHAR(128) NOT NULL,
    consumer_identity VARCHAR(256),
    binding_state     VARCHAR(32) NOT NULL,
    credential_ref    VARCHAR(512),
    created_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked_at        TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (platform_id, tenant_id, instance_id, binding_id)
);
~~~

The database should only store a credential reference if the secret manager is responsible for storing passwords/tokens. Never store passwords in logs, operation errors, or metric labels.

### Outbox and Provider Attempt

The outbox records the intent to publish a message in the same transaction as the operation. A worker reads the outbox and publishes the message; once published successfully, it marks the event as sent. ProviderAttempt records the attempt number, provider request reference, start/end timestamps, and a sanitized error category.

## 6. State Machines for Instances and Operations

Instance state and operation state describe two different things. The instance indicates what state the resource is in; the operation indicates how a specific request is progressing.

### Instance States

| State | Meaning |
|---|---|
| PROVISIONING | Creating provider resource |
| AVAILABLE | Instance ready for use |
| UPDATING | Changing configuration/plan |
| DEPROVISIONING | Reclaiming resource |
| FAILED | Lifecycle failed and requires policy-based handling |
| DELETED | Reclaimed or tombstoned for history |

### Operation States

| State | Terminal? | Meaning |
|---|---|---|
| ACCEPTED | No | Broker has accepted and persisted the operation |
| QUEUED | No | Waiting for a worker |
| IN_PROGRESS | No | Worker is processing |
| RETRY_WAIT | No | Waiting for the next retry |
| RECONCILING | No | Verifying outcome with the provider |
| SUCCEEDED | Yes | Operation completed |
| FAILED | Yes | Operation ended in error |
| CANCELLED | Yes | Operation cancelled per policy |

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> IN_PROGRESS
    IN_PROGRESS --> RECONCILING
    IN_PROGRESS --> RETRY_WAIT
    RETRY_WAIT --> QUEUED
    RECONCILING --> SUCCEEDED
    RECONCILING --> FAILED
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> FAILED
    ACCEPTED --> FAILED
~~~

Not every operation passes through every state. For example, a synchronous operation may complete immediately; an asynchronous operation may transition directly from IN_PROGRESS to a terminal state if the provider response already confirms it.

### Transition Rules

- Only defined transitions are permitted.
- Terminal states never revert to IN_PROGRESS.
- Retries create new attempts, not new business operations for the same request intent.
- Workers must use versioning/leases/fencing to prevent stale workers from overwriting newer states.
- Instance state and operation state are updated in a consistent transaction in the broker database.
- Provider side effects are outside the database transaction; idempotency and reconciliation are required.

## 7. Spring Application Architecture

When using Spring Cloud Open Service Broker, the library handles mapping the HTTP/OSB protocol to service interfaces. You do not need to rewrite all endpoint controllers when the framework already provides the protocol adapter. Business logic should live in application/domain services, decoupled from the framework's request/response models.

Reference package structure:

~~~text
service-broker/
  catalog/
    CatalogService
    PlanRegistry
  osb/
    ProvisioningHandler
    UpdatingHandler
    DeprovisioningHandler
    BindingHandler
    LastOperationHandler
  application/
    ProvisionInstanceUseCase
    RetrieveInstanceUseCase
    UpdateInstanceUseCase
    DeprovisionInstanceUseCase
    CreateBindingUseCase
    DeleteBindingUseCase
  domain/
    ServiceInstance
    ServiceBinding
    ServiceOperation
    PlanDefinition
    OperationState
  persistence/
    InstanceRepository
    BindingRepository
    OperationRepository
    OutboxRepository
  provider/
    DatabaseProvider
    PostgresProviderAdapter
  worker/
    OperationDispatcher
    OperationWorker
    ReconciliationWorker
  security/
    TenantScopeResolver
    ResourceAuthorizationService
  observability/
    OperationMetrics
~~~

OSB handlers should be thin: convert requests into commands, invoke use cases, and map results back to framework responses. The domain should not depend on library request classes.

## 8. Provisioning: From Request to Ready Database

### Sample Request

~~~http
PUT /v2/service_instances/orders-db-01?accepts_incomplete=true HTTP/1.1
Authorization: Basic <broker-credential>
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgres-managed",
  "plan_id": "standard",
  "organization_guid": "org-retail",
  "space_guid": "space-orders",
  "parameters": {
    "region": "region-a",
    "database_name": "orders"
  },
  "context": {
    "platform": "cloud-foundry"
  }
}
~~~

This payload is illustrative. In a real implementation, the broker needs to authenticate the platform, verify the context, validate allowed fields, and enforce plan limits. Never trust caller-supplied organization/space or tenant values unless verified against platform registration.

### Processing Flow

1. The framework receives and parses the OSB request.
2. The security layer authenticates the broker/platform caller.
3. TenantScopeResolver determines the platform/tenant scope.
4. The provision use case validates the service ID and plan ID.
5. The parameter validator checks region, database name, quota, and reserved fields.
6. The idempotency service searches for an instance in the same scope.
7. A transaction creates instance state PROVISIONING, operation ACCEPTED, and an outbox event.
8. The broker returns a response according to the sync/async contract.
9. A worker claims the operation, calls the provider adapter, and records the provider resource ID.
10. The worker/reconciler verifies database readiness, updates the instance to AVAILABLE, and sets the operation to SUCCEEDED.

~~~mermaid
sequenceDiagram
    participant Platform
    participant Broker
    participant DB as Broker database
    participant Queue
    participant Worker
    participant Provider

    Platform->>Broker: PUT provision instance
    Broker->>Broker: Authenticate, authorize, validate
    Broker->>DB: Save instance + operation + outbox
    DB-->>Broker: Commit
    Broker-->>Platform: 202 Accepted + operation reference
    Broker->>Queue: Publish outbox event
    Queue-->>Worker: Deliver operation ID
    Worker->>DB: Claim operation lease
    Worker->>Provider: Create database
    Provider-->>Worker: Provider resource reference
    Worker->>Provider: Verify database readiness
    Worker->>DB: Mark instance AVAILABLE / operation SUCCEEDED
    Platform->>Broker: GET last_operation
    Broker->>DB: Read operation
    Broker-->>Platform: succeeded
~~~

### When to Return Synchronously and When to Return 202?

If the provider can complete within the request timeout and the broker can genuinely verify the result, it can return synchronously per contract. If the operation takes longer, a queue/worker and asynchronous operation support are required. The caller must allow incomplete operations via the appropriate OSB parameter, typically accepts_incomplete=true. If the request does not allow async and the broker cannot complete synchronously, return the appropriate protocol error rather than holding the request indefinitely.

Never return 202 before the operation and processing intent are durably persisted. If the broker returns accepted but the process crashes before saving the operation, the platform will poll a nonexistent operation.

### Provision Application Service

~~~java
public ProvisionResult provision(ProvisionCommand command) {
    var scope = authorization.requireProvisionPermission(command.scope());
    var plan = planRegistry.requirePlan(command.serviceId(), command.planId());
    var parameters = parameterValidator.validate(plan, command.parameters());
    var fingerprint = requestFingerprint.of(command, plan, parameters);

    return transactionTemplate.execute(status -> {
        var existing = instanceRepository.find(
                scope.platformId(), scope.tenantId(), command.instanceId());

        if (existing.isPresent()) {
            return idempotency.resolveProvisionRetry(
                    existing.get(), fingerprint);
        }

        var operation = operationFactory.newProvision(
                scope, command.instanceId(), fingerprint);
        var instance = ServiceInstance.provisioning(
                scope, command.instanceId(), plan, parameters);

        instanceRepository.insert(instance);
        operationRepository.insert(operation);
        outboxRepository.append(OperationRequested.provision(operation.id()));

        return ProvisionResult.accepted(operation.id());
    });
}
~~~

This is pseudocode illustrating boundaries of responsibility, not mandatory Spring Cloud Open Service Broker method signatures. Unique-key races must be handled: two concurrent requests might both observe the instance as absent. A unique constraint is the last line of defense; on an insert conflict, re-read the instance and apply the idempotency policy.

## 9. Idempotency and Handling Repeated Requests

The platform may retry due to timeouts or lost responses. The broker must assume any request can be delivered multiple times.

### Rules for Provisioning

| Case | Behavior |
|---|---|
| Same scope, same instance ID, same fingerprint | Return existing result/operation per contract |
| Same scope, same instance ID, different payload | Conflict or equivalent error per policy |
| Different tenant, duplicate instance ID | Independent resources if scope key permits |
| Same request arriving concurrently | Only one logical instance and one provider side effect |
| Retry after broker restart | Read operation/instance from database, do not blindly recreate |

The fingerprint is computed from a canonicalized payload and attributes affecting the resource. It must not depend on JSON key order. Clearly define which fields are significant, which are volatile, and which are ignored. Never omit tenant/platform scope from the idempotency key.

### Provider Idempotency

Broker idempotency is insufficient if a worker calls the provider to create a database and crashes before persisting the provider resource ID. The provider adapter should send a stable idempotency token or external request ID if supported by the provider. If not supported, attach an ownership marker/tag and perform lookup/reconciliation before recreating.

Never generate a new token on every retry. The token must be stable per operation intent.

### Transactional Outbox

Persist the operation and outbox in the same transaction:

~~~text
BEGIN
  INSERT service_instance (state = PROVISIONING)
  INSERT service_operation (state = ACCEPTED)
  INSERT outbox_event (operation_id, event_type = PROVISION)
COMMIT
~~~

The outbox publisher may emit an event multiple times. Workers must be idempotent by operation ID and claim/lease. Queue delivery is typically at-least-once; never assume exactly-once.

## 10. Retrieving Instance and Operation Status

### Repository Lookup

Internal use cases must query with the full scope:

~~~java
public InstanceView retrieve(
        TenantScope scope,
        String instanceId) {

    var instance = instanceRepository
            .find(scope.platformId(), scope.tenantId(), instanceId)
            .orElseThrow(ResourceNotFoundException::new);

    authorization.requireRead(scope, instance);
    return InstanceView.from(instance);
}
~~~

InstanceView contains only safe metadata: service ID, plan ID, instance state, timestamps, region, capacity, and provider health summary if allowed. Never return passwords, private endpoint credentials, secret manager paths, or provider access tokens.

### Internal Management API (If Needed)

If operators need an inventory endpoint, a dedicated API can be designed such as:

~~~http
GET /internal/v1/service-instances/orders-db-01
Authorization: Bearer <admin-token>
X-Tenant-Scope: retail
~~~

This is an illustrative internal API, not part of the OSB API. It requires separate authentication, explicit roles/scopes, access auditing, and response redaction. Do not expose this endpoint to platform callers just because they have permission to invoke OSB provision.

### Polling last_operation

~~~http
GET /v2/service_instances/orders-db-01/last_operation?service_id=postgres-managed&plan_id=standard&operation=op-123
Authorization: Basic <broker-credential>
X-Broker-API-Version: 2.17
~~~

Abbreviated response:

~~~json
{
  "state": "in progress",
  "description": "Database is being provisioned"
}
~~~

Upon completion, the state transitions to succeeded or failed per OSB contract. The description must be safe and must not contain SQL passwords, provider tokens, or stack traces.

### Last Operation Handler

~~~java
public LastOperationResult lastOperation(LastOperationQuery query) {
    var scope = authorization.resolvePlatformScope(query.authentication());
    var operation = operationRepository
            .findByScopeAndInstanceAndOperation(
                    scope, query.instanceId(), query.operationId())
            .orElseThrow(ResourceNotFoundException::new);

    authorization.requireRead(scope, operation);
    return lastOperationMapper.toOsbResult(operation);
}
~~~

If the query omits the operation ID when allowed by contract, the broker must resolve the appropriate operation by instance and operation type. Never return another tenant's operation simply because the instance ID matches.

## 11. Updating Plans and Parameters

Updating a service instance allows changing the plan or configuration according to advertised capabilities. Not all plan transitions are valid.

### Update Policy

Example:

| Current plan | Target plan | Policy |
|---|---|---|
| development | standard | Upgrade allowed |
| standard | production | Allowed if quota and region support it |
| production | standard | Allowed only if provider supports safe downgrade |
| standard | development | Rejected if data loss or incompatible configuration would occur |

Real rules must be grounded in the provider. Updates can include resizing storage, increasing connection limits, enabling backups, changing maintenance windows, or upgrading plans.

### Validating Updates

1. Verify the instance belongs to the caller.
2. Verify the instance is AVAILABLE and has no conflicting operations.
3. Read the current plan and target plan.
4. Validate the plan transition.
5. Validate parameters and maintenance information.
6. Create the update operation and outbox entry in a transaction.
7. Worker applies changes in a safe order.
8. Reconcile provider state.
9. Update plan/parameters and terminal operation state in a transaction.

### Update Application Service

~~~java
public UpdateResult update(UpdateCommand command) {
    var instance = instanceRepository.requireOwned(
            command.scope(), command.instanceId());
    authorization.requireUpdate(command.scope(), instance);
    lifecycleGuard.requireNoConflictingOperation(instance);

    var targetPlan = planRegistry.requirePlan(
            instance.serviceId(), command.targetPlanId());
    planTransitionPolicy.validate(instance.planId(), targetPlan.id());
    var targetParameters = parameterValidator.validateUpdate(
            targetPlan, command.parameters());

    return operationCoordinator.acceptUpdate(
            instance, targetPlan, targetParameters, command);
}
~~~

The update API must support request fields according to the schema of the OSB version in use. Only update validated fields; never overwrite ownership metadata, platform scope, or provider resource identity from the request.

### Updates That May Require Maintenance

Some providers only perform resizing or engine upgrades during a maintenance window. In that case, the broker must represent the operation as awaiting schedule, keep a non-terminal state, and return last_operation as in progress. Never mark succeeded when it is only scheduled.

## 12. Binding and Unbinding

Provisioning creates the database; binding grants permission for a consumer to connect to that database. Isolating credentials per binding enables revoking one consumer without rotating passwords for all other consumers.

### Create Binding

1. Verify the instance exists, belongs to the scope, and is AVAILABLE.
2. Check that the offering/plan is bindable.
3. Verify the consumer context according to the platform.
4. Check the binding ID and idempotency.
5. Provider creates a dedicated database principal or credential.
6. Secret manager stores the secret and returns a credential reference.
7. Broker persists the binding record.
8. OSB response returns credentials per contract and policy.

Example response:

~~~json
{
  "credentials": {
    "hostname": "postgres.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "orders_api_user",
    "password": "<generated-secret>",
    "sslmode": "verify-full"
  }
}
~~~

Do not use these illustrative credentials in a real environment. Never log binding responses. If the platform requires credentials in the binding response, the broker must return the exact consumer's credentials and never pull secrets from a different binding.

### Delete Binding

1. Verify the instance and binding belong to the scope.
2. Provider revokes/drops the database principal or token.
3. Secret manager revokes/expires the secret.
4. Mark the binding REVOKED/DELETED and record revoked_at.
5. Return response per OSB contract.

If the Secret is deleted while forgetting to revoke the principal in the database, old credentials remain usable. Unbinding must complete provider side effects and verify revocation per policy.

## 13. Deprovisioning and Resource Reclamation

Deprovisioning is a destructive operation; it requires checking ownership, state, active bindings, and data protection policies.

### Deprovision Flow

1. The platform sends DELETE with instance ID and service/plan identifiers.
2. The broker authenticates the caller and looks up the instance within tenant scope.
3. Check idempotency and active operations.
4. Check active bindings; handle per policy (reject, revoke, or controlled cascade).
5. Create deprovision operation and outbox entry.
6. Worker reclaims the database, principals, and backups/replicas per retention policy.
7. Provider adapter verifies the resource is deleted or already absent.
8. Broker marks the instance DELETED/tombstoned and the operation SUCCEEDED.

### Do Not Treat 404 as Always Successful

A provider returning 404 may mean the resource was already deleted, or it may be caused by the wrong account/project/region. Treat it as idempotent success only when the broker verifies the correct provider scope and owner marker. If the resource cannot be determined, transition the operation to RECONCILING or FAILED with a safe description and raise an alert.

### Retention and Backups

Deprovisioning must determine whether backups are deleted immediately, retained per retention policy, or moved to archival storage. This policy must be documented in the plan/contract and enforced consistently. Never delete compliance-mandated backups merely upon receiving DELETE if policy requires retention.

## 14. Workers, Leases, and Reconciliation

Workers can crash at any moment. A durable claiming mechanism is required:

- Workers claim operations using an atomic update or row lock.
- Leases have an expiration and heartbeat.
- Each claim has a fencing token/version.
- A worker only updates state if its lease/token is still valid.
- When a lease expires, another worker can take over.
- Retries use backoff and an attempt limit.
- Operations with unknown provider outcomes transition to RECONCILING.

### Recovery After Timeout

For example, a worker calls the provider to create a database, the provider succeeds, but the response is lost. The broker does not know the resource ID. Calling create again could create a second database.

Recovery:

1. Search for the resource using a stable idempotency token or owner marker.
2. If the matching resource is found, update the provider_resource_id mapping.
3. If not found yet, account for the provider consistency window and retry lookup.
4. Only recreate after verifying no corresponding resource exists.
5. If multiple resources carry the same marker, route to manual reconciliation and alert.

### Worker Pseudocode

~~~java
public void process(String operationId) {
    var claim = operationRepository.claim(operationId, workerId, leaseDuration);
    if (claim.isEmpty()) {
        return;
    }

    var operation = claim.get().operation();
    try {
        var instance = instanceRepository.requireForOperation(operation);
        var result = providerAdapter.execute(
                operation, instance, claim.get().fencingToken());
        reconciliationService.verify(operation, result);
        operationCoordinator.markSucceeded(
                operation.id(), claim.get().fencingToken(), result);
    } catch (RetryableProviderException ex) {
        operationCoordinator.scheduleRetry(
                operation.id(), claim.get().fencingToken(), safeCategory(ex));
    } catch (UnknownProviderOutcomeException ex) {
        operationCoordinator.markReconciling(
                operation.id(), claim.get().fencingToken());
    } catch (PermanentProviderException ex) {
        operationCoordinator.markFailed(
                operation.id(), claim.get().fencingToken(), safeCategory(ex));
    }
}
~~~

This is pseudocode. Never pass raw exception messages into API responses. Workers must check the lease/fencing token before persisting results; database errors when committing terminal states must be recovered through the operation ledger.

## 15. Authentication, Authorization, and Data Protection

The broker must authenticate platform callers using the registered mechanism. After authentication, resolve TenantScope from the trusted identity and enforce authorization on every resource.

Requirements:

- Never trust tenant ID, organization ID, space ID, or namespace from the request without verification.
- Every repository query must include platform/tenant scope.
- Unique keys must reflect true identity scope.
- Binding IDs must be validated alongside instance ID and tenant.
- Operation polling must verify the operation's owner.
- Provider credentials must never be stored in plaintext in logs/databases.
- Secret manager access must follow least privilege.
- Internal inventory endpoints require separate roles and auditing.
- Error responses must not leak resources belonging to other tenants.
- Metric labels must not contain high-cardinality tenant/instance/binding IDs.

### Response Redaction

An instance retrieval view can return:

~~~json
{
  "instance_id": "orders-db-01",
  "service_id": "postgres-managed",
  "plan_id": "standard",
  "state": "AVAILABLE",
  "region": "region-a",
  "created_at": "2026-11-27T10:00:00Z",
  "updated_at": "2026-11-27T10:03:00Z"
}
~~~

Never return passwords, tokens, secret values, private keys, or raw provider configuration. Such data is only provided in binding responses to authorized callers and in strict accordance with the contract.

## 16. Error Mapping and Retry Behavior

The broker must distinguish request errors, authorization errors, retryable provider errors, and terminal errors.

| Error Category | Examples | Behavior |
|---|---|---|
| Invalid request | Wrong service ID/plan ID, invalid parameters | Reject request, create no provider resource |
| Unauthorized | Wrong broker credentials | Reject at security layer |
| Forbidden/out of scope | Caller does not own instance | Reject, disclose no metadata |
| Conflict | Instance already exists with different fingerprint | Return appropriate error, do not overwrite |
| Provider transient | Rate limit, network unavailable | Retry with backoff if operation was accepted |
| Provider permanent | Quota exceeded, unsupported region | Terminal failed with safe description |
| Unknown outcome | Timeout after side effect | Reconcile before retrying create |
| Internal failure | Database/outbox failure | Do not return accepted if transaction did not commit |

OSB error descriptions should be concise, actionable, and free of secrets or stack traces. Internal logs use error category, operation ID, and correlation ID for investigation.

## 17. Lifecycle Observability

The capstone requires at least these metrics:

| Metric | Purpose |
|---|---|
| provision duration histogram | Duration from accepted_at to terminal |
| operation count by state | Number of QUEUED/RUNNING/RETRY_WAIT/RECONCILING operations |
| oldest incomplete operation age | Detect stuck operations |
| queue wait histogram | Detect insufficient worker capacity |
| provider call duration | Monitor dependencies |
| retry attempts counter | Detect repeated provider failures |
| terminal failure counter | Track lifecycle errors |

Use Micrometer Timer/Counter/Gauge and a Prometheus registry. Only use bounded tags such as operation_type, provider, outcome, and plan_tier if the plan set is controlled. Never attach instance ID, tenant ID, binding ID, or operation ID as metric tags.

Structured logs may contain operation ID, instance ID, policy-approved tenant reference, attempt, and error category. Never log credentials or raw binding requests/responses.

Alerts should be based on per-plan SLOs. For example, oldest operation age continuously exceeding a threshold, queue backlog growing while throughput is low, or rising provider timeout rates. Thresholds must be calibrated from real operational data.

## 18. Testing the Capstone

Organize tests by layer and always verify side effects, not just HTTP status codes.

### Catalog Tests

- Catalog returns the right service ID and plan IDs.
- Bindable plans reflect actual capabilities.
- Changing display names does not alter IDs.
- Plans not yet supported by the provider adapter are not advertised.

### Provision Tests

- Valid requests create a PROVISIONING instance and operation.
- Requests missing service ID/plan ID are rejected.
- Out-of-bounds parameters are rejected before provider calls.
- accepts_incomplete=true permits async operations if supported by the broker.
- Async is rejected if the caller disallows it and the broker cannot finish synchronously.
- Retries with the same fingerprint do not create a second instance/provider resource.
- Same instance ID with a different fingerprint causes a conflict.
- Two concurrent requests create only one logical instance.
- Timeouts after provider side effects are reconciled.

### Retrieval and Polling Tests

- Tenant A reads instance A successfully.
- Tenant A cannot read instance B.
- Inventory responses contain no secrets.
- last_operation returns the right operation for the instance and scope.
- Repeated polling does not record extra durations or create new operations.
- Unknown operation IDs do not disclose another tenant's operations.

### Update Tests

- Valid parameter updates update the provider and repository.
- Unsupported plan transitions are rejected.
- Updates while an instance is deprovisioning cause a conflict.
- Async updates keep the operation IN_PROGRESS until the provider is ready.
- Stale workers cannot overwrite newer updates.

### Binding Tests

- Binding creates a dedicated principal.
- Retrying with the same binding ID does not create duplicate credentials.
- Bindings belonging to another tenant cannot be read.
- Responses contain only credentials for the authorized binding.
- Unbinding revokes the principal and secret.
- Old credentials lose access after revocation.

### Deprovision Tests

- Deprovisioning deletes provider resources in the right scope.
- Retrying DELETE causes no dangerous side effects.
- Provider 404 is treated as success only when owner/scope has been verified.
- Active bindings are handled per policy.
- Backup retention adheres to plan/policy.
- After completion, the instance no longer appears in active inventory.

### Failure and Recovery Tests

- Broker restart after an operation is accepted.
- Worker crash after the provider creates the resource.
- Duplicate outbox publishing.
- Queue redelivery.
- Lease expiration and takeover by another worker.
- Provider timeout with unknown outcome.
- Database failure while committing terminal state.
- Reconciliation finding orphaned resources.

### Security and Observability Tests

- Broker authentication is mandatory.
- Tenant spoofing cannot alter the authenticated scope.
- Repository queries always include tenant scope.
- Canary secrets never appear in logs/traces/errors.
- Metrics contain no dynamic IDs.
- Oldest age and backlog change with state.
- Global gauges are not multiplied by replica count.

## 19. End-to-End HTTP Testing Examples

The examples below illustrate a request sequence. Broker credentials and internal endpoints must be replaced with your test environment configuration.

### Read Catalog

~~~bash
curl -u broker-user:broker-password \
  -H "X-Broker-API-Version: 2.17" \
  http://localhost:8080/v2/catalog
~~~

Confirm that the postgres-managed service and three plans are returned.

### Provision Instance

~~~bash
curl -i -u broker-user:broker-password \
  -X PUT \
  -H "X-Broker-API-Version: 2.17" \
  -H "Content-Type: application/json" \
  "http://localhost:8080/v2/service_instances/orders-db-01?accepts_incomplete=true" \
  -d '{
    "service_id": "postgres-managed",
    "plan_id": "standard",
    "organization_guid": "org-retail",
    "space_guid": "space-orders",
    "parameters": {
      "region": "region-a",
      "database_name": "orders"
    }
  }'
~~~

Expected: async response per OSB contract with an appropriate operation reference. Verify that the instance and operation were durably persisted before the worker executes the provider call.

### Poll Operation

~~~bash
curl -u broker-user:broker-password \
  -H "X-Broker-API-Version: 2.17" \
  "http://localhost:8080/v2/service_instances/orders-db-01/last_operation?service_id=postgres-managed&plan_id=standard&operation=op-123"
~~~

Poll at reasonable intervals using backoff and stop at terminal state. Avoid continuous polling to prevent unnecessary load on the broker.

### Update Instance

~~~bash
curl -i -u broker-user:broker-password \
  -X PATCH \
  -H "X-Broker-API-Version: 2.17" \
  -H "Content-Type: application/json" \
  "http://localhost:8080/v2/service_instances/orders-db-01?accepts_incomplete=true" \
  -d '{
    "service_id": "postgres-managed",
    "plan_id": "production",
    "parameters": {
      "region": "region-a"
    }
  }'
~~~

Expected: the broker validates the standard → production transition, records the update operation, and reports succeeded only after the provider confirms the new configuration.

### Deprovision Instance

~~~bash
curl -i -u broker-user:broker-password \
  -X DELETE \
  -H "X-Broker-API-Version: 2.17" \
  "http://localhost:8080/v2/service_instances/orders-db-01?service_id=postgres-managed&plan_id=production&accepts_incomplete=true"
~~~

Expected: the broker creates a deprovision operation, revokes bindings/credentials per policy, deletes the provider resource, and marks the instance tombstone upon completion.

These commands use mock data and credentials. Never run directly against production. In real testing, capture the returned operation ID and pass that exact value when polling.

## 20. Milestone Implementation Sequence

| Milestone | Work | Required Result |
|---|---|---|
| M1 — Contract | Catalog, service ID, plan ID, capabilities | Catalog contract tests pass |
| M2 — Persistence | Instance, binding, operation, unique keys | Repository tests pass |
| M3 — Provision | Validation, idempotency, outbox, provider adapter | Provision/retry tests pass |
| M4 — Async | Worker, lease, last_operation, recovery | Restart/replay tests pass |
| M5 — Retrieval | Inventory use case, scope, redaction | Cross-tenant tests pass |
| M6 — Update | Plan transition, provider update, reconcile | Update tests pass |
| M7 — Binding | Principal, Secret, bind/unbind | Credential lifecycle tests pass |
| M8 — Deprovision | Cleanup, retention, tombstone | Delete/retry tests pass |
| M9 — Operations | Metrics, dashboard, alerts, runbook | Monitoring tests pass |
| M10 — Integration | End-to-end flow and failure injection | Capstone acceptance passes |

Do not start by writing all endpoints at once. Complete the contract and state model first, then implement each lifecycle use case incrementally. Each milestone needs tests proving side effects and recovery.

## 21. Definition of Done

The capstone is considered technically complete when:

- [ ] The catalog is valid and plan IDs are stable.
- [ ] Provisioning creates exactly one logical instance.
- [ ] Operations are durably persisted before returning accepted.
- [ ] Async polling returns the accurate last_operation state.
- [ ] Inventory retrieval enforces tenant authorization and redaction.
- [ ] Updates apply valid plan transitions and parameters.
- [ ] Binding creates dedicated credentials per consumer.
- [ ] Unbinding revokes credentials at the provider.
- [ ] Deprovisioning reclaims provider resources and honors retention.
- [ ] Retries/replays do not duplicate provider side effects.
- [ ] Worker/broker restarts can recover in-flight operations.
- [ ] Unknown provider outcomes are reconciled.
- [ ] Tenant A cannot access Tenant B's instances/bindings/operations.
- [ ] Secrets never appear in logs, traces, or error responses.
- [ ] Metrics reflect provision duration, backlog, and oldest age.
- [ ] Integration tests cover success, failure, timeout, and concurrency.
- [ ] Runbooks document how to investigate stuck operations and provider cleanup.

## Conclusion

A complete service broker must manage the lifecycle as a durable business chain, starting from catalog and provisioning, continuing through operation polling, inventory retrieval, and updates, and ending with deprovisioning. Spring Cloud Open Service Broker provides the protocol adapter; the application/domain layer manages instances, bindings, operations, and idempotency; the provider adapter executes side effects; and workers with reconciliation ensure recovery after timeouts or restarts. By clearly separating OSB last_operation from internal inventory retrieval APIs, enforcing tenant scope on every query, managing credentials per binding, and testing both retry and failure paths, a broker can deliver a reliable marketplace experience across multiple platforms and tenants.

## References

- [Open Service Broker API Specification](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md)
- [Spring Cloud Open Service Broker Reference](https://docs.spring.io/spring-cloud-open-service-broker/reference/)
- [Spring Boot Reference Documentation](https://docs.spring.io/spring-boot/reference/)
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/)
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/)

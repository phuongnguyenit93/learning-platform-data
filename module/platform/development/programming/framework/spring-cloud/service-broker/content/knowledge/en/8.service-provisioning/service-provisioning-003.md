# Implementing createServiceInstance() in ServiceInstanceService

In the Open Service Broker API (OSB API), the provision operation begins when the platform asks the broker to create a service instance according to the selected service and plan. With Spring Cloud Open Service Broker, this request handling is implemented via the createServiceInstance() method in ServiceInstanceService. This is the bridge between the OSB API HTTP contract and actual resource provisioning logic.

In the **SPRING_CLOUD_SERVICE_BROKER** module, this method needs to coordinate several responsibilities: validating the service and plan, checking parameters, ensuring idempotency, recording state, calling the provider API, handling synchronous or asynchronous execution, and returning a contract-compliant response. A handler that simply calls a database creation API and returns success is not safe enough for cloud environments, because requests can be resent, providers can time out, and broker processes can stop mid-flight.

This lesson walks from the request contract to the implementation structure, Java examples with Reactor, state and operation management, error handling, testing, and common operational scenarios.

## 1. Position of createServiceInstance() in the Provision Flow

A basic provision flow proceeds as follows:

1. A user selects a service and plan on the platform.
2. The platform sends a request to the broker's service instance creation endpoint.
3. Spring Cloud Open Service Broker receives the HTTP request, converts the payload into CreateServiceInstanceRequest, and invokes ServiceInstanceService.
4. The handler validates the request and creates an instance record or looks up an existing one.
5. The broker calls the provider adapter to create the resource.
6. The broker stores the result, state, and operation details if applicable.
7. The handler returns CreateServiceInstanceResponse so the framework maps it to an OSB API response.

The OSB API v2 endpoint has the form:

~~~http
PUT /v2/service_instances/{instance_id}
Content-Type: application/json
Accept: application/json
~~~

Example request:

~~~json
{
  "service_id": "postgres-service",
  "plan_id": "postgres-small-v1",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 30
  },
  "context": {
    "platform": "cloud-foundry",
    "organization_name": "commerce",
    "space_name": "production"
  }
}
~~~

Key fields:

| Field | Meaning | How the handler uses it |
|---|---|---|
| instance_id | Platform-provided service instance identifier in the URL | Idempotency key and instance lookup key |
| service_id | Service ID in the catalog | Identifies the resource type to provision |
| plan_id | Plan ID belonging to the service | Selects configuration and resource limits |
| organization_guid | Organization identifier on the platform | Stores ownership relationship and applies policies |
| space_guid | Space or deployment scope identifier | Partitions resources by platform scope |
| parameters | Parameters specific to the provision request | Schema validation and forwarding to the provider adapter |
| context | Metadata sent by the platform per contract | Adjusts integration behavior per platform when needed |

The request may also carry headers or query parameters depending on the OSB API version, including information indicating whether the client accepts asynchronous operations. Spring Cloud Open Service Broker transfers that context into the request object. Check the API of the exact library version in use to confirm accessor names and how the framework maps data.

## 2. ServiceInstanceService and Handler Responsibilities

ServiceInstanceService is the service-layer abstraction in Spring Cloud Open Service Broker. The application provides an implementation to handle the service instance lifecycle. Depending on the library version, the interface may also require methods to retrieve, update, delete an instance, or query last operation.

In terms of responsibility, createServiceInstance() should orchestrate provisioning business logic rather than holding all HTTP details or provider-specific logic.

A common layering approach:

| Component | Responsibility |
|---|---|
| ServiceInstanceService implementation | Orchestrates the provisioning workflow and builds the OSB response |
| Catalog/Plan registry | Looks up published services, plans, capabilities, and schemas |
| Provisioning policy | Checks permissions, limits, and provisioning rules |
| ServiceInstanceRepository | Stores and reads instance state |
| OperationRepository | Stores asynchronous operations and processing state |
| Provider adapter | Calls the management API of a database, cache, or cloud service |
| Idempotency component | Detects duplicate requests and handles conflicts |
| Worker or message consumer | Continues long-running operations after the request is accepted |

A clean handler makes testing easier and lets you swap providers without rewriting the OSB API contract.

## 3. Designing Data Before Writing the Method

Before calling the provider, the broker needs a place to store instance state. Do not rely solely on in-process memory variables, because the broker can restart or run multiple replicas.

A service instance record may contain:

| Attribute | Purpose |
|---|---|
| instanceId | Platform-sent ID |
| serviceId | Selected service |
| planId | Provisioned plan |
| organizationGuid, spaceGuid | Ownership scope |
| parameters | Normalized parameters, stripped of sensitive data if not needed for storage |
| requestFingerprint | Fingerprint of the request to detect conflicting retries |
| state | Lifecycle state |
| providerResourceId | Resource ID returned by the provider |
| operationId | Tracked operation if applicable |
| createdAt, updatedAt | Creation and update timestamps |
| lastErrorCode | Safe error code for reconciliation |

The operation table can store operationId, instanceId, operationType, state, providerOperationId, startedAt, updatedAt, and sanitized error details.

A simplified state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING: new request recorded
    PROVISIONING --> SUCCEEDED: provider confirms creation complete
    PROVISIONING --> FAILED: terminal error
    PROVISIONING --> PROVISIONING: waiting or safe retry
    SUCCEEDED --> DEPROVISIONING: deprovision request
    FAILED --> PROVISIONING: controlled retry
    DEPROVISIONING --> DEPROVISIONED: deprovision complete
~~~

Not every state in the diagram is a mandatory OSB API state. This is an internal model for the broker to coordinate and recover work. Responses sent to the platform must map internal states according to the protocol contract.

## 4. Processing Steps in createServiceInstance()

A reliable implementation can split the workflow into the following steps.

### Step 1: Validate the Service and Plan

Look up serviceId and planId in the internal catalog. Verify that the plan belongs to the right service, is currently open for creating new instances, and has a valid provider profile.

Do not assume a request is valid merely because the platform fetched the catalog earlier. The catalog may have changed, or a client may send a request directly.

Conditions to verify:

- The service exists and is actively offered.
- The plan exists and belongs to that service.
- The plan is enabled for new provisioning.
- The provision capability is implemented.
- The provider adapter and required configuration are ready.

### Step 2: Validate Parameters and Context

Check data types, required fields, limits, enums, lengths, and cross-parameter relationships. For example, storage_gb must fall within the plan's range; database_name must satisfy naming rules.

Context can help the broker identify platform or organization information, but context should not be treated as proof of identity authentication. Authentication and authorization must be performed at the broker's security layer based on trusted mechanisms.

Forward only permitted fields to the provider adapter. Do not pass the raw request object straight to the provider without control.

### Step 3: Compute Fingerprint and Check Idempotency

The OSB API uses the platform-assigned instance_id to identify a provision request. The platform may retry the same request on timeout or connection loss. The broker must prevent creating two databases just because the same request was resent.

The fingerprint should be computed from data meaningful to provisioning, such as serviceId, planId, organizationGuid, spaceGuid, and normalized parameters. Key ordering, data types, and default values must be normalized before hashing.

Handling rules:

- No instanceId yet: start the new creation flow.
- Existing instanceId with identical fingerprint and state PROVISIONING: return the same operation or in-progress result.
- Existing instanceId with identical fingerprint and state SUCCEEDED: return the existing result per idempotency rules.
- Existing instanceId with a different fingerprint: reject with a conflict; do not alter the existing resource.
- Record in FAILED state: apply controlled retry or reconciliation policy; do not blindly create a new resource without determining the previous attempt's outcome.

The database needs a unique constraint on instanceId. Simply checking existence and then inserting in two separate statements can cause a race condition when two requests enter concurrently.

### Step 4: Record the Request Before Calling the Provider

After validation, the broker creates an instance record in the PROVISIONING state and a corresponding operation if needed. Recording must be atomic in the database.

Do not hold a database transaction open while waiting on a long-running cloud API. A short transaction to reserve the instance and write an outbox event is usually safer. A worker reads the outbox, calls the provider, and updates the state afterward.

If the provider supports an idempotency key, use a stable key tied to instanceId or operationId. That way, if the broker times out after the provider already created the resource, a retry can query or resume the same request instead of creating another resource.

### Step 5: Call the Provider Adapter

The provider adapter receives a validated internal command, for example:

~~~java
public record ProvisionCommand(
    String instanceId,
    String serviceId,
    String planId,
    String organizationGuid,
    String spaceGuid,
    Map<String, Object> parameters,
    String idempotencyKey
) {}
~~~

The adapter is responsible for translating the command into the provider's specific API request. It should not depend on OSB's CreateServiceInstanceRequest across every layer, as doing so tightly couples provider logic to the framework.

The adapter's result should give the broker enough to store providerResourceId, reference endpoints, and provisioning status. Secrets must be stored in a secret store or encrypted per policy, never written to logs or unintended responses.

### Step 6: Return a Response Matching the State

If the provider finishes creating the resource within the request window, the broker saves the SUCCEEDED state and returns a synchronous success response.

If asynchronous processing is required and the client accepted it, the broker returns a response indicating the operation is in progress, accompanied by a stable operation ID for the platform to call last operation.

If the client does not accept asynchronous processing and the broker cannot finish synchronously, the broker must return an error per the OSB API contract for cases requiring async processing. Never return success before the resource is actually created.

## 5. Implementation Example with Spring Cloud Open Service Broker

The following snippet illustrates an implementation structure using Spring Cloud Open Service Broker's common reactive API. Exact accessors, constructors, builders, and return types must be verified against your project's dependency version; the repository and provider interfaces in the example are application-defined abstractions.

~~~java
@Service
public class DatabaseServiceInstanceService
        implements ServiceInstanceService {

    private final CatalogRegistry catalogRegistry;
    private final ProvisioningPolicy provisioningPolicy;
    private final ServiceInstanceRepository instanceRepository;
    private final ProvisioningCoordinator provisioningCoordinator;

    public DatabaseServiceInstanceService(
            CatalogRegistry catalogRegistry,
            ProvisioningPolicy provisioningPolicy,
            ServiceInstanceRepository instanceRepository,
            ProvisioningCoordinator provisioningCoordinator) {
        this.catalogRegistry = catalogRegistry;
        this.provisioningPolicy = provisioningPolicy;
        this.instanceRepository = instanceRepository;
        this.provisioningCoordinator = provisioningCoordinator;
    }

    @Override
    public Mono<CreateServiceInstanceResponse> createServiceInstance(
            CreateServiceInstanceRequest request) {

        return Mono.defer(() -> {
            ProvisionCommand command = toCommand(request);

            return catalogRegistry.findPlan(
                        command.serviceId(), command.planId())
                    .switchIfEmpty(Mono.error(
                        new InvalidServicePlanException()))
                    .flatMap(plan ->
                        provisioningPolicy.validate(command, plan)
                            .then(provisioningCoordinator.create(
                                command, plan, request.isAsyncAccepted()))
                    )
                    .map(this::toResponse);
        });
    }

    private ProvisionCommand toCommand(
            CreateServiceInstanceRequest request) {
        return new ProvisionCommand(
                request.getServiceInstanceId(),
                request.getServiceDefinitionId(),
                request.getPlanId(),
                request.getOrganizationGuid(),
                request.getSpaceGuid(),
                request.getParameters(),
                request.getServiceInstanceId()
        );
    }

    private CreateServiceInstanceResponse toResponse(
            ProvisioningResult result) {
        CreateServiceInstanceResponse.Builder builder =
                CreateServiceInstanceResponse.builder();

        if (result.isAsync()) {
            builder.async(true)
                   .operation(result.operationId());
        }

        if (result.dashboardUrl() != null) {
            builder.dashboardUrl(result.dashboardUrl());
        }

        return builder.build();
    }
}
~~~

This is a skeleton to illustrate boundaries and processing flow, not a standalone compilable class without defining the application abstractions. In particular, verify the ServiceInstanceService signature, the asyncAccepted accessor, and builder methods against the exact Spring Cloud Open Service Broker version you are using.

The handler does not call subscribe() itself to run in the background. It returns a Mono for the framework to manage subscription. Asynchronous work must be durably persisted and handed off to a worker or message consumer. Calling subscribe() arbitrarily inside a handler can detach errors from the response, lose requests if the process exits, and make backpressure hard to control.

### Coordinator Orchestrating Instance Creation

The coordinator can return an internal result:

~~~java
public record ProvisioningResult(
    boolean async,
    String operationId,
    String dashboardUrl
) {}
~~~

A conceptual implementation:

~~~java
public Mono<ProvisioningResult> create(
        ProvisionCommand command,
        ServicePlan plan,
        boolean asyncAccepted) {

    return reservationService.reserve(command)
        .flatMap(reservation -> {
            if (reservation.isExisting()) {
                return Mono.just(reservation.toResult());
            }

            if (plan.requiresAsyncProvisioning()) {
                if (!asyncAccepted) {
                    return reservationService.cancelUnstarted(
                            reservation)
                        .then(Mono.error(
                            new AsyncProvisioningRequiredException()));
                }

                return outboxService.enqueueProvision(
                            reservation.operationId(),
                            command)
                    .thenReturn(new ProvisioningResult(
                            true,
                            reservation.operationId(),
                            null));
            }

            return providerAdapter.provision(command, plan)
                .flatMap(providerResource ->
                    reservationService.markSucceeded(
                            reservation,
                            providerResource)
                        .thenReturn(new ProvisioningResult(
                            false, null,
                            providerResource.dashboardUrl()))
                )
                .onErrorResume(error ->
                    reservationService.markFailure(
                            reservation, error)
                        .then(Mono.error(error)));
        });
}
~~~

This snippet is also pseudocode: repository, reservation, and exception types belong to the application. In a real system, ensure the reservation is committed before the worker processes it; the outbox event and operation record should be written in the same transaction. The synchronous path needs timeouts and reconciliation if the provider created the resource but the response was lost.

## 6. Synchronous vs. Asynchronous: Choosing by Provisioning Duration

Not every provision operation needs to be asynchronous. If the provider can create the resource quickly and the broker can finish within a reasonable request window, synchronous processing keeps the flow simpler.

Use asynchronous processing when:

- The provider requires multiple steps or a long resource creation time.
- The process must wait on a scheduler, network, or approval system.
- The provider API returns an operation ID and requires polling.
- Processing time may exceed gateway or platform timeouts.

For asynchronous operations, the workflow should be:

1. Persist the service instance in PROVISIONING state.
2. Generate an operation ID and persist the operation state.
3. Write an outbox event in the same transaction.
4. Return an async response to the platform if the request permits it.
5. A worker picks up the event and calls the provider.
6. The worker updates providerResourceId and the terminal state.
7. The platform calls last operation to receive status per contract.

An async response typically needs to set the async flag and the operation identifier. The framework maps the response object to an HTTP response per the OSB API. Do not manually set custom HTTP statuses or JSON structures when the framework manages the protocol layer.

If the platform does not accept asynchronous execution, the broker must either complete synchronously or return an appropriate error per the OSB API. Never enqueue work and return a synchronous success response before the resource exists.

## 7. Idempotency and Handling Concurrent Requests

Idempotency is a core requirement of createServiceInstance(). The platform may resend requests due to timeouts, automatic retries, or lost responses. The broker must ensure one instance ID does not create multiple unintended resources.

A strategy can include:

- A unique constraint on instanceId.
- A fingerprint of the normalized request payload.
- A reservation transaction before calling the provider.
- A stable idempotency key sent to the provider if the API supports it.
- An operation record with a unique constraint for the corresponding logical operation.
- A mechanism to check provider status when the previous attempt's outcome is unknown.

Concurrent two-request scenario:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B1 as Broker node A
    participant B2 as Broker node B
    participant DB as Database
    participant API as Provider API

    P->>B1: Provision instance-123
    P->>B2: Retry instance-123
    B1->>DB: Insert reservation
    B2->>DB: Insert same instance ID
    DB-->>B1: Insert succeeds
    DB-->>B2: Unique constraint conflict
    B2->>DB: Read existing instance
    DB-->>B2: PROVISIONING + same fingerprint
    B1->>API: Create with stable idempotency key
    API-->>B1: Provider resource ID
    B1->>DB: Mark SUCCEEDED
    B1-->>P: Provision result
    B2-->>P: Existing operation/result
~~~

Node B must not treat a unique constraint conflict as an immediate provisioning failure. It must re-read the existing record and compare fingerprints. If it is the same request, return the existing state. If the request content differs, return a conflict error per broker rules.

If the provider does not support idempotency keys, the broker needs a reconciliation strategy: look up the resource by external reference or stable tag before issuing a create command again. There is no way to guarantee absolute exactly-once semantics across two independent systems using only a database transaction; the design must tolerate retries and detect uncertain states.

## 8. Error Management and Mapping to the OSB API

Errors in createServiceInstance() must be categorized so the platform receives an appropriate response and operations can remediate issues.

| Error type | Example | Handling approach |
|---|---|---|
| Invalid request | Parameters fail schema | Reject with a meaningful client error |
| Invalid service/plan | Nonexistent ID or plan does not belong to service | Reject without calling the provider |
| Insufficient permissions | Tenant is not allowed to use the plan | Reject and record a safe error code |
| Idempotency conflict | Same instance ID with different request | Return conflict error; keep the existing instance intact |
| Provider rejection | Invalid quota or configuration | Map to an appropriate business error |
| Provider temporarily unavailable | Timeout, 429, or 5xx | Bounded retry or keep operation in waiting state |
| Indeterminate outcome | Timeout after provider may have created resource | Reconcile before recreating |
| Internal error | Database or serializer failure | Return server error; log correlation ID |

Do not return stack traces, access tokens, passwords, or secret provider content to the platform. Logs should contain instanceId, operationId, provider request ID, and sanitized error codes, without credentials.

Distinguish retryable errors from terminal errors. Retries must use backoff, jitter, a retry limit, and a dead-letter or alerting mechanism. When the provider returns a rate limit, honor the retry delay if provided by the API.

## 9. Transactions, Outbox, and Crash Recovery

A single database transaction cannot safely span both internal data writes and an HTTP call to a provider. If the broker holds a transaction open while calling the provider, locks can linger and cause contention. If it calls the provider first and writes to the database afterward, the process might crash after the provider creates the resource but before the broker saves the result.

The outbox pattern helps close this gap:

1. In a short transaction, insert the service instance, operation, and outbox event.
2. Commit the transaction.
3. A worker reads unprocessed outbox events.
4. The worker calls the provider with a stable idempotency key.
5. The worker saves the result and marks the event processed.
6. If the worker stops, incomplete events can be reprocessed.

Outbox typically provides at-least-once delivery semantics. Therefore, workers and provider adapters must still be idempotent. A worker may reprocess an event after the provider succeeded but before the broker persisted the result.

Periodically run a reconciliation job to find:

- Instances stuck in PROVISIONING for too long.
- Operations not updated within the expected window.
- Provider resources that exist without a broker record.
- Broker records reporting success while the provider resource no longer exists.
- Outbox events that failed or exceeded retry thresholds.

Recovery procedures must maintain an audit trail so operators know who requested it, which request, which provider, and what remediation took place.

## 10. Security During Provisioning

Provisioning can create billable resources and new access privileges, so the handler must protect both incoming requests and data sent to the provider.

- Authenticate platforms calling the broker using the deployed security mechanism, such as TLS and appropriate authentication.
- Authorize by tenant, organization, space, and service usage policies.
- Validate parameters against an allowlist; do not pass arbitrary fields to the provider.
- Use a service account with least-privilege permissions.
- Encrypt sensitive data at rest; use a secret manager for credentials.
- Never write passwords, tokens, or secrets into logs, traces, or error messages.
- Bound request sizes and validate input data to reduce abuse risk.
- Attach correlation IDs and audit events for traceability without exposing secrets.

Do not trust organizationGuid or spaceGuid in the payload as standalone proof of authorization. The broker must cross-check them against the authenticated identity or trusted context provided by the platform under the integration model.

## 11. Testing createServiceInstance()

Tests need to verify both business behavior and the OSB API contract. Key test groups:

| Case | Expected outcome |
|---|---|
| Valid service and plan | Creates instance with the right plan |
| Nonexistent service | Rejects without calling the provider |
| Plan does not belong to service | Rejects without creating a provisioning record |
| Parameters outside schema | Rejects with a meaningful error |
| New request | Creates one reservation and one provisioning attempt |
| Retry of same request | Returns the same instance or operation; does not create a second resource |
| Same ID with different parameters | Returns conflict |
| Two concurrent requests | Only one reservation wins; the other reads the existing result |
| Provider timeout before creation | Retries per policy |
| Provider timeout after possible creation | Reconciles before sending create again |
| Client accepts async | Returns operation and worker continues processing |
| Client does not accept async | Completes synchronously or returns appropriate async-required error |
| Broker restart mid-process | Recovers from persisted records and outbox |

Use a mock/stub provider to control responses, timeouts, and errors. Integration tests can use a provider sandbox or suitable test containers. Beyond response output, verify how many times the provider was called, instance record count, operation status, and that no secrets leak into logs.

With Reactor, avoid calling block() on the reactive processing path. If the provider SDK only offers blocking APIs, isolate it behind an adapter and run it on a scheduler suitable for blocking work. Never let a blocking call occupy an event-loop thread.

## 12. Common Implementation Pitfalls

**Calling the provider before saving the instance.** The broker can lose the result if the process stops after the provider creates the resource. Reserve the instance and operation first, then call the provider using a retryable mechanism.

**Using only an existence check to prevent duplicates.** Two concurrent requests can both observe non-existence. Use a unique constraint and handle conflicts by re-reading the record.

**Returning success upon merely enqueuing work.** Accepting asynchronous execution must be represented by an async response and operation ID per the contract. Do not report provisioning complete before the provider confirms.

**Generating a new operation ID on every retry.** Retrying the same in-flight request must recognize the existing operation. Creating multiple operations for one instance makes tracking hard for the platform and can trigger multiple resource creations.

**Swallowing errors in the reactive chain.** Do not use onErrorResume to turn every error into a success response or Mono.empty(). Map errors deliberately and preserve correlation IDs.

**Treating parameters as trusted data.** Requests can contain out-of-bounds values or unsupported fields. Always validate in the broker and pass only an allowlist to the provider.

**Ignoring indeterminate provider outcomes.** A timeout does not prove creation failed. Query by external reference or idempotency key before retrying.

## 13. Connecting to Other Lifecycle Operations

createServiceInstance() establishes the state foundation that subsequent operations use. Bind must verify the instance provisioned successfully. Update needs to read the current plan, operation, and transition capabilities. Deprovision needs to know providerResourceId and whether bindings still exist. Last operation must query the operation record created during provisioning.

Therefore, share common ServiceInstance, Operation, and ProviderResource models across handlers in ServiceInstanceService. Each handler updates the state machine under explicit rules rather than inventing its own separate source of state.

When a resource is provisioned successfully, the broker must store enough data for other operations to continue: provider resource ID, selected service/plan, ownership info, state, non-sensitive metadata, and references to separately managed secrets.

## 14. Implementation Summary

A solid createServiceInstance() fulfills the OSB API contract and produces a recoverable provisioning workflow. The handler validates the service, plan, parameters, and context; uses instanceId to guarantee idempotency; persists state and operation before calling the provider; invokes the adapter with a stable key; and returns a synchronous or asynchronous response matching client capabilities.

In Spring Cloud Open Service Broker, keep the handler focused on orchestration, move provider logic into an adapter, persist state durably, and use an outbox/worker for long-running tasks. Test duplicate requests, concurrent requests, provider timeouts, broker restarts, and security failures. This implementation style enables the platform to request service instance provisioning consistently, even when network or provider systems fail.

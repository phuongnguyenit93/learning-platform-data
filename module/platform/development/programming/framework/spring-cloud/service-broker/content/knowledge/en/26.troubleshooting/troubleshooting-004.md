# Provisioning Called Repeatedly and Resource Already Exists on the Provider

In a service broker, a provision request can be resent when the platform does not receive a response, the connection times out, or an operator re-runs the operation. Meanwhile, the provider may already have created the database, bucket, queue, or namespace on the previous call. If the broker treats the subsequent call as a brand-new request, it may create duplicate resources, receive an "already exists" error, or persist state that disagrees with the actual resource.

With **SPRING_CLOUD_SERVICE_BROKER**, this is a critical failure mode because the Open Service Broker API (OSB API) requires brokers to handle the service instance lifecycle idempotently. Spring Cloud Open Service Broker (SCOSB) provides the request/response model and service abstractions; the broker application is responsible for identifying instances, persisting operations, orchestrating provider calls, and recovering when outcomes are uncertain.

This lesson explains how to distinguish duplicate requests from orphaned resources, diagnose provider "already exists" errors, design idempotency at the broker and provider layers, handle race conditions, reconcile after timeouts, recover database state, and test repeated provisioning scenarios.

## 1. Identifying Symptoms

Common symptoms include:

- The platform sends multiple `PUT` provision requests for the same service instance ID.
- Broker logs record provisioning starting multiple times for the same instance.
- The provider returns errors such as `ResourceAlreadyExists`, `AlreadyExists`, `DuplicateName`, or HTTP 409.
- The broker database has no instance record while the provider already has the resource.
- The database holds an instance in `PROVISIONING` state for an unusually long time.
- Multiple provider resources with similar names exist for a single request.
- The platform polls `last_operation`, yet the operation makes no progress.
- A worker retry creates a new resource even though the previous call may have succeeded.
- The provision response timed out while the provider console shows the resource was created.
- An instance record points to a provider resource ID that no longer exists.

Do not immediately conclude that the provider is broken just because the response says "already exists." It may be a legitimate duplicate request, a previous attempt that succeeded before the broker recorded the result, two workers running concurrently, or a resource pre-existing from another system.

## 2. Distinguishing Four Scenarios

Classify the scenario before retrying or modifying resources.

| Scenario | Broker Database | Provider | Handling |
|---|---|---|---|
| Duplicate request with identical payload | Instance and operation already exist | Resource already exists and belongs to the instance | Return idempotent result or current operation status |
| Provider created resource, broker failed to save result | Instance/operation creating or missing provider ID | Resource exists with matching ownership marker | Reconcile and attach the provider resource ID to the instance |
| Two workers provision concurrently | One operation or two competing attempts | Two create calls may run close together | Claim/lock and provider idempotency; avoid a second side effect |
| Pre-existing resource not owned by the broker | No valid mapping | Resource has matching name/ID but different or unknown owner | Report conflict; do not claim ownership or delete the resource |

Two easily confused concepts:

**Duplicate request** is the same business request resent due to retries, timeouts, or client resubmission. If the business meaning and instance ID match, the broker must treat it as the same provision attempt.

**Pre-existing resource** is a provider resource that existed before the current provision attempt. It may belong to the broker from a prior run, belong to another instance, or have been created by an operator/external system. Only when ownership and configuration are verified can it be reconciled safely.

## 3. Where Does the OSB API Require Idempotency?

OSB API provisioning uses a `PUT` request keyed by service instance ID:

~~~http
PUT /v2/service_instances/{instance_id}?accepts_incomplete=true
Content-Type: application/json
X-Broker-API-Version: 2.17
~~~

The request typically carries service ID, plan ID, parameters, and context. The platform may resend the same request if the previous response was lost or indeterminate.

The broker must guarantee:

- Same instance ID and same business payload do not create additional provider resources.
- A duplicate request while an operation is running does not start a separate operation.
- A duplicate request after provisioning succeeds returns the existing outcome per the OSB API contract.
- Same instance ID with conflicting service, plan, or parameters must be detected.
- A retry after a timeout must determine the outcome of the prior attempt before creating new side effects.

For synchronous provisioning, the initial response is typically **201 Created**. For accepted asynchronous processing, the broker returns **202 Accepted** along with an operation identifier. For an equivalent duplicate request, the broker returns the idempotent success response specified by the OSB API version; a request conflicting with an existing instance must follow the conflict contract, typically **409 Conflict**.

Do not use HTTP status codes as a substitute for checking state. A 202 response only means the broker accepted the operation; it does not prove the provider finished creating the resource.

## 4. Defining the Identifying Key of a Provision Request

Do not use the provider resource name as the sole idempotency key. A name like **orders-db** might be reused in another tenant, account, or region.

An internal identifier typically combines:

- Platform or broker registration, if the broker serves multiple platforms.
- Service instance ID sent by the OSB platform.
- Verified tenant/organization reference.
- Service ID and plan ID.
- Provider account/region or target chosen by policy.
- Operation ID and request fingerprint.

Example:

~~~text
platform_id = cf-prod
tenant_id = org-42
instance_id = 6bcb...
service_id = svc-postgresql
plan_id = plan-standard
provider_account = aws-account-a
region = ap-southeast-1
~~~

In the database, use a unique constraint on the instance key appropriate for the deployment scope:

~~~sql
CREATE TABLE broker_service_instance (
    platform_id VARCHAR(64) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    service_id VARCHAR(128) NOT NULL,
    plan_id VARCHAR(128) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    provider_resource_id VARCHAR(256),
    state VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (platform_id, instance_id)
);
~~~

If a broker serves only a single platform and OSB instance IDs are already unique within that scope, the schema can be simpler. Choose the key based on actual identification scope and ensure the unique constraint is enforced by the database, not merely checked in code.

## 5. Building a Stable Request Fingerprint

To distinguish duplicate requests from conflicting ones, the broker can compute a fingerprint from semantically meaningful business fields:

- Service ID.
- Plan ID.
- Parameters after validation and normalization.
- Context fields that influence provider selection or resource creation.
- Provider target resolved by the broker.
- Schema version or provisioning configuration version if applicable.

Example payload before fingerprinting:

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard",
  "parameters": {
    "storage_gb": 100,
    "region": "ap-southeast-1"
  },
  "provider_target": "aws-account-a/ap-southeast-1"
}
~~~

Canonicalize JSON so field ordering does not alter the fingerprint. For example, two payloads with different key orders but identical business values must yield the same fingerprint.

Exclude fields irrelevant to provisioning, such as request timestamps or trace IDs. If the platform changes metadata that has no impact on the resource, the broker should not treat it as a different provision request.

If parameters contain secrets, never store plaintext in the fingerprint. You can use an HMAC with a separately managed key for a safer digest than a plain hash; never log raw parameters. Include a version in the fingerprint so changes to canonicalization rules do not cause miscomparisons against older records.

## 6. Handling Duplicate Requests at the Broker

A safe processing flow:

1. Authenticate the request and validate the service/plan.
2. Validate parameters and compute the fingerprint.
3. Attempt to insert the instance along with the operation inside a database transaction.
4. If the insert succeeds, write an outbox event in the same transaction.
5. On a unique constraint violation, read the existing instance.
6. Compare tenant, service, plan, and fingerprint.
7. If it is the same request, return the idempotent result or current operation.
8. If the payload conflicts, return a conflict per contract.
9. Workers only process operations that have been validly claimed.

Diagram:

~~~mermaid
flowchart TD
    A["OSB provision request"] --> B["Validate and fingerprint"]
    B --> C["Insert instance + operation + outbox"]
    C --> D{"Insert succeeds?"}
    D -->|Yes| E["Commit and return accepted/success"]
    E --> F["Worker provisions provider resource"]
    D -->|Unique conflict| G["Load existing instance"]
    G --> H{"Same tenant and fingerprint?"}
    H -->|Yes| I{"Operation state"}
    I -->|QUEUED / RUNNING| J["Return current operation"]
    I -->|SUCCEEDED| K["Return idempotent success"]
    I -->|FAILED| L["Apply retry/recovery policy"]
    H -->|No| M["Return conflict"]
~~~

The key point is relying on a database unique constraint. A "SELECT first, then INSERT" pattern without a constraint still suffers from race conditions: two concurrent requests both observe no existing row and both try to insert.

## 7. Handling Duplicate Requests in Each State

An identical duplicate request can arrive while the instance is in different states.

| Instance/operation state | Behavior for request with matching fingerprint |
|---|---|
| No record yet | Create new instance and operation |
| QUEUED | Do not create a second operation; return accepted state |
| CLAIMED/PROVISIONING | Do not call the provider again; return current operation |
| WAITING_PROVIDER | Return operation waiting on provider |
| SUCCEEDED/READY | Return existing provision result per OSB contract |
| Clear FAILED with no side effect | May permit retry per policy and idempotency |
| FAILED with unclear provider outcome | Reconcile before retrying |
| RECONCILIATION_REQUIRED | Do not create a new operation; continue reconciliation |

Never automatically transition `FAILED` back to `QUEUED` without knowing whether the provider already created the resource. If the provider call timed out after the provider server accepted the request, the outcome may be "succeeded but response lost."

## 8. Distinguishing Resource Collisions from Prior-Attempt Resources

A provider returning `AlreadyExists` does not tell you who owns the resource. The broker must verify via metadata or provider queries.

When creating a resource, attach broker-managed ownership markers, for example:

~~~text
managed_by = spring-cloud-service-broker
broker_instance_id = 6bcb...
broker_operation_id = provision-op-100
tenant_reference = org-42
service_id = svc-postgresql
plan_id = plan-standard
~~~

With Kubernetes, use labels/annotations. With cloud resources, use tags or metadata supported by the provider. Never put passwords, tokens, or personal data in tags.

When the provider reports the resource already exists:

1. Look up the resource by external ID or stable ownership marker.
2. Read the resource metadata.
3. Verify broker identity, tenant, instance ID, and service.
4. Compare critical configuration against the current request.
5. Determine whether the resource belongs to the current operation, a prior attempt, or another system.
6. Adopt/reconcile only when both ownership and state are verified.
7. If unable to verify, leave it as a conflict for operator handling.

Do not rely solely on matching resource names. A resource with the same name belonging to another tenant is not a resource the broker may automatically adopt.

## 9. Designing Provider Idempotency Keys

If the provider API supports an idempotency token, send a stable key for the same operation:

~~~text
idempotency_key = broker_id + platform_id + instance_id + operation_type
~~~

For a single provision operation, every retry must use the exact same key. Do not generate a new UUID on each provider call, as doing so makes the provider treat every retry as a brand-new request.

The provider idempotency key should be derived from stable data, stay within the provider API's length limit, and contain no secrets. Persist the key alongside the operation so a worker can reuse it after a restart.

Internal payload example:

~~~json
{
  "operation_id": "provision-op-100",
  "instance_id": "6bcb...",
  "provider_idempotency_key": "broker-cf-prod-6bcb-provision",
  "attempt": 3
}
~~~

The attempt count changes, while the provider idempotency key remains constant across retries of the same operation.

If the provider does not support idempotency tokens, the broker must use a stable external reference, resource tags, or lookups by ownership marker to determine whether the resource already exists before calling create again.

## 10. Provider Timeout After Resource Creation

This is the hardest scenario:

1. Worker sends the create request.
2. Provider creates the resource successfully.
3. Provider response is lost or the worker times out.
4. Broker has not yet saved the provider resource ID.
5. Queue redelivers the message or the worker retries.
6. Provider returns `AlreadyExists`.

The broker should not immediately treat `AlreadyExists` as a terminal failure. It must transition to reconciliation:

~~~mermaid
sequenceDiagram
    participant W as Broker worker
    participant P as Provider
    participant DB as Broker database

    W->>P: Create resource with stable idempotency key
    P->>P: Resource created
    P--xW: Response lost / timeout
    W->>DB: Mark outcome uncertain
    Note over W,DB: Retry/reconciliation starts
    W->>P: Lookup by idempotency key or ownership marker
    P-->>W: Existing resource metadata
    W->>W: Verify owner, tenant and configuration
    W->>DB: Save provider resource ID and READY state
~~~

Reconciliation steps:

- Look up using the provider operation ID or idempotency key if available.
- Otherwise, query by the unique ownership marker.
- Inspect the provisioning status of the resource.
- If the resource is still being created, continue polling.
- If the resource is ready and belongs to the right instance, record the mapping and complete the operation.
- Only consider re-sending create if the resource does not exist.
- If a resource exists but ownership/configuration mismatches, mark a conflict for handling.

Do not search by generic resource name if that name is not guaranteed unique across the account or tenant.

## 11. Transaction Boundary Between the Broker Database and the Provider

The broker database and the provider normally do not participate in the same ACID transaction. You cannot roll back a cloud resource simply by rolling back a database transaction.

A suitable pattern:

- Transaction A: create instance, operation, and outbox.
- Worker: invoke the provider outside any transaction.
- Transaction B: save provider resource ID, state, and operation result.
- If the provider outcome is uncertain: write `RECONCILIATION_REQUIRED` so another worker follows up.

Example operation table:

~~~sql
CREATE TABLE broker_operation (
    operation_id VARCHAR(128) PRIMARY KEY,
    platform_id VARCHAR(64) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    operation_type VARCHAR(32) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    provider_idempotency_key VARCHAR(256) NOT NULL,
    state VARCHAR(32) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    provider_resource_id VARCHAR(256),
    last_error_code VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Do not hold a database transaction open across a provider call. Long transactions hold locks, exhaust the connection pool, and increase deadlocks. Persist checkpoints before and after side effects using short transactions.

## 12. Preventing Two Requests or Two Workers from Creating the Same Resource

Two kinds of contention can occur:

**Request race:** the platform sends two `PUT` requests almost simultaneously for the same instance ID.

**Worker race:** the queue delivers the same message multiple times, or a lease expires causing a second worker to start while the first has not stopped.

Safeguards at the broker:

- Unique constraint on the instance key.
- Transaction and conditional update when claiming an operation.
- Time-bounded leases with heartbeats.
- Version or fencing token so an old worker cannot overwrite a newer worker's result.
- A running operation has only one valid owner.
- Consumer idempotency when receiving duplicate queue messages.

Example claim via conditional update:

~~~sql
UPDATE broker_operation
SET state = 'CLAIMED',
    worker_id = :worker_id,
    lease_until = now() + interval '60 seconds',
    version = version + 1,
    updated_at = now()
WHERE operation_id = :operation_id
  AND state IN ('QUEUED', 'RETRYABLE')
  AND (lease_until IS NULL OR lease_until < now());
~~~

The worker proceeds only if the update affects exactly one row. When a lease expires, the new worker must inspect provider state before repeating side effects. Fencing/version checks must be enforced on database writes so a stale worker cannot record a late result.

## 13. When the Provider Does Not Support Idempotency

Some providers do not accept idempotency keys or allow querying resources by request token. In that case, the broker must strengthen self-reconciliation:

- Construct an external resource name with a stable identifier, if the provider permits.
- Attach ownership tags/labels/annotations.
- Store the operation ID in resource metadata if supported by the provider.
- Query existing resources by marker before calling create.
- Persist the provider resource ID immediately upon receipt.
- Limit concurrency per instance/provider account.
- Run a reconciliation job for operations with uncertain outcomes.

If the provider supports neither markers nor reliable lookup APIs, broker logic alone cannot guarantee total elimination of duplicate side effects. Choose a controlled strategy: serialize creates by key, use unique resource names, or route uncertain outcomes to manual reconciliation. Do not claim exactly-once semantics if the provider does not offer the necessary primitives.

## 14. Pre-Existing Resource Without a Broker Mapping

A provider resource might have been created manually before the broker managed the service instance. When the broker provisions with a similar name, the provider returns `AlreadyExists` while the broker database has no record.

Before adopting the resource, verify:

- Does the resource have the right broker `managed_by` marker?
- Do tenant and account match the request?
- Does the resource belong to this instance ID?
- Are service type and plan compatible?
- Do critical settings such as region, storage, network, and encryption match?
- Is the broker permitted to manage externally created resources?
- Is adoption supported by policy and product contract?

If all verification checks pass and the product allows import/adoption, create an audited mapping and record the resource origin. Otherwise, return a conflict or route to an approved import workflow. Never auto-adopt solely because the resource name matches.

## 15. Do Not Delete Resources Just to Make a Retry Succeed

When encountering `AlreadyExists`, a dangerous shortcut is deleting the existing resource and recreating it. This can destroy production data or break bindings of another instance.

Only delete a resource when:

- Ownership has been verified.
- The resource was created by the current operation or an attempt belonging to the same instance.
- Policy allows compensation.
- No consumers or bindings are actively using it.
- Checkpoints and audits exist for the deletion action.
- A data recovery plan exists if the resource holds critical data.

If the resource belongs to another tenant or its owner is unknown, do not delete it. If the resource was created by an earlier attempt of the same operation, prefer reconciling/adopting rather than deleting and recreating.

## 16. Diagnosing Using Logs, Operations, and Provider Metadata

During investigation, you must be able to link an OSB request to its operation and provider calls.

Useful log fields:

~~~text
event=provision_attempt
platform_id=cf-prod
instance_id=6bcb...
operation_id=provision-op-100
request_fingerprint=v2:...
provider_account=aws-account-a
provider_idempotency_key=broker-cf-prod-6bcb-provision
attempt=3
provider_result=ALREADY_EXISTS
correlation_id=trace-91a2
~~~

Do not log raw parameters, passwords, tokens, or full provider request bodies. If the fingerprint is built from sensitive inputs, log a restricted digest or a masked identifier per policy.

During investigation, collect:

1. Platform request ID/correlation ID.
2. Instance ID, service ID, and plan ID.
3. Operation ID and state transition history.
4. Request fingerprint and canonicalization version.
5. Attempt count, worker ID, lease, and retry timestamps.
6. Provider idempotency key or external reference.
7. Provider resource ID and ownership metadata.
8. Error code, HTTP status, and timestamp returned by the provider.
9. Database rows and outbox/queue delivery history.

Do not read only the last log line. Establish the chronological order: did the provider create the resource before or after the broker persisted the operation? Which worker held the lease? Did any response time out?

## 17. Decision Tree for Handling AlreadyExists

You can apply the following sequence:

~~~mermaid
flowchart TD
    A["Provider returns AlreadyExists"] --> B["Lookup resource by stable ID/marker"]
    B --> C{"Resource found?"}
    C -->|No| D["Check provider consistency / retry lookup"]
    D --> E{"Still absent?"}
    E -->|Yes| F["Retry create with same idempotency key"]
    E -->|No| G["Continue verification"]
    C -->|Yes| G
    G --> H{"Ownership matches this broker instance?"}
    H -->|No| I["Conflict / manual review"]
    H -->|Yes| J{"Configuration and state match?"}
    J -->|No| K["Reconcile or report conflict"]
    J -->|Yes| L["Adopt mapping and complete operation"]
~~~

This decision tree should not be oversimplified to "AlreadyExists = success." Only when the resource is verified to belong to the right broker instance with matching configuration can the operation complete as a success.

## 18. Recovering Operations After Failure

An operation can transition through these states:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> CLAIMED
    CLAIMED --> PROVISIONING
    PROVISIONING --> SUCCEEDED: Provider confirmed and mapping saved
    PROVISIONING --> RETRYABLE: Safe transient failure
    PROVISIONING --> RECONCILIATION_REQUIRED: Outcome uncertain / AlreadyExists
    RETRYABLE --> QUEUED
    RECONCILIATION_REQUIRED --> PROVISIONING: Resource verified and resume
    RECONCILIATION_REQUIRED --> SUCCEEDED: Existing resource adopted safely
    RECONCILIATION_REQUIRED --> FAILED: Confirmed unrecoverable conflict
~~~

Distinguish:

- **RETRYABLE:** known for certain that the previous step produced no side effect, or provider idempotency guarantees a safe retry.
- **RECONCILIATION_REQUIRED:** outcome of the previous attempt is uncertain; must query the provider before acting again.
- **FAILED:** terminal failure confirmed with no valid automatic recovery path remaining.
- **SUCCEEDED:** provider resource verified and broker has persisted the mapping/state.

Do not blindly transition `RECONCILIATION_REQUIRED` to `QUEUED`. A worker must run a lookup or reconciliation step first.

## 19. Application Service Example in Spring

Pseudocode illustrating how to handle duplicate provision requests using a repository and fingerprint:

~~~java
import reactor.core.publisher.Mono;

public class ProvisionApplicationService {

    private final InstanceRepository instanceRepository;
    private final OperationRepository operationRepository;
    private final OutboxRepository outboxRepository;
    private final RequestFingerprint fingerprint;

    public Mono<ProvisionDecision> accept(ProvisionCommand command) {
        String requestHash = fingerprint.of(command);

        return instanceRepository.insertIfAbsent(
                        command.platformId(),
                        command.instanceId(),
                        command.tenantId(),
                        command.serviceId(),
                        command.planId(),
                        requestHash)
                .flatMap(inserted -> {
                    if (inserted) {
                        return operationRepository.createQueued(
                                        command, requestHash)
                                .flatMap(operation ->
                                        outboxRepository.insertProvisionRequested(
                                                        operation.operationId())
                                                .thenReturn(
                                                        ProvisionDecision.accepted(operation)));
                    }

                    return instanceRepository.find(
                                    command.platformId(),
                                    command.instanceId())
                            .flatMap(existing -> {
                                if (!existing.matches(
                                        command.tenantId(),
                                        command.serviceId(),
                                        command.planId(),
                                        requestHash)) {
                                    return Mono.just(
                                            ProvisionDecision.conflict());
                                }

                                return operationRepository.findCurrent(
                                                existing.instanceId())
                                        .map(ProvisionDecision::replay);
                            });
                });
    }
}
~~~

This is a design example, not a built-in SCOSB class. In a real implementation:

- `insertIfAbsent` must rely on a unique constraint and handle duplicate keys at the database level.
- Creating the instance, operation, and outbox entry must occur in the same transaction.
- If inserting the instance succeeds but operation/outbox fails, the transaction must roll back.
- When an instance already exists, verify the record belongs to the right tenant and platform.
- `findCurrent` must return the operation corresponding to the provision under consideration, not an arbitrary operation of that instance.
- The HTTP adapter converts `ProvisionDecision` into status/response per the OSB API version.
- Do not call the provider directly in the request handler when the operation must run asynchronously.

## 20. Worker Provider Calls and Reconciliation

The worker can use a stable provider idempotency key:

~~~java
public Mono<ProviderResource> provisionOrReconcile(
        ProvisionOperation operation) {

    return providerClient.findByIdempotencyKey(
                    operation.providerIdempotencyKey())
            .flatMap(found -> verifyOwnershipAndConfiguration(
                    operation, found))
            .switchIfEmpty(Mono.defer(() ->
                    providerClient.create(
                            operation.command(),
                            operation.providerIdempotencyKey())))
            .flatMap(resource ->
                    instanceRepository.attachProviderResource(
                            operation.instanceId(),
                            resource.id(),
                            resource.state())
                    .then(operationRepository.markSucceeded(
                            operation.operationId(),
                            resource.id()))
                    .thenReturn(resource))
            .onErrorResume(ProviderAlreadyExistsException.class,
                    error -> reconcileExistingResource(operation));
}
~~~

This is pseudocode to demonstrate the concept. A provider lookup may return empty when the resource does not yet exist, or return an eventual consistency error right after creation. Perform bounded lookup retries before concluding the resource is absent.

`verifyOwnershipAndConfiguration` must compare the broker marker, tenant, instance ID, service type, and key attributes. On mismatch, raise a conflict with a clear internal error code; do not attach the resource.

When saving the mapping, use conditional updates/versioning so an older operation cannot overwrite a newer result. Mark `SUCCEEDED` only after the provider resource ID and instance state are durably persisted.

## 21. Scenarios to Test

The test suite must prove no duplicate resources are created and no external system's resources are mistakenly adopted.

| ID | Scenario | Expected Result |
|---|---|---|
| IDEM-001 | Initial provision | Creates one instance, one operation, and one provider resource |
| IDEM-002 | Same instance ID, identical request resent | Does not call provider create a second time |
| IDEM-003 | Same instance ID with different plan | Conflict, no side effects |
| IDEM-004 | Same instance ID with different parameters | Conflict per policy/contract |
| IDEM-005 | Two concurrent requests for the same instance ID | Only one operation is created |
| IDEM-006 | Worker receives duplicate message | Does not create a second resource |
| IDEM-007 | Provider finishes creating, broker times out before saving | Reconciliation finds and attaches the resource |
| IDEM-008 | Provider returns `AlreadyExists`, marker matches | Verifies then completes the operation |
| IDEM-009 | Provider returns `AlreadyExists`, different owner | Conflict, does not adopt or delete |
| IDEM-010 | Resource exists with different configuration | Reconciliation/conflict, does not mark fake READY |
| IDEM-011 | Worker lease expires during provider call | New worker looks up state before retrying |
| IDEM-012 | Provider does not support idempotency keys | Uses markers/lookup or manual reconciliation |
| IDEM-013 | Broker DB fails after provider create | Operation remains inconclusive; recovers mapping |
| IDEM-014 | Duplicate request while operation is running | Returns current operation |
| IDEM-015 | Duplicate request after READY | Returns idempotent success result |
| IDEM-016 | Retry after FAILED confirmed not to have created resource | Retries per policy |
| IDEM-017 | Retry after error with uncertain side effect | Reconciles before creating |
| IDEM-018 | Provider lookup eventual consistency | Bounded lookup retries, no blind create |
| IDEM-019 | Resource with same name in another tenant | Does not misidentify tenant |
| IDEM-020 | Deprovision/retry on reconciled mapping | Deletes the exact resource belonging to the instance |

Each test should verify HTTP response, database state, operation history, and provider call count. The mock provider must be able to simulate a create succeeding while the response is lost.

## 22. Operational Verification After Remediation

After resolving an incident:

- Exactly one broker instance record exists for the platform/instance key.
- One primary provision operation represents the request.
- The provider resource ID is stored in the mapping.
- Ownership markers on the provider match the broker instance.
- Plan, region, tenant, and critical configuration match.
- The operation ends in `SUCCEEDED` or the final contract state.
- `last_operation` returns the right status.
- Retrying the request creates no additional resources.
- No unexplained stuck messages remain in the outbox/queue.
- No orphaned resources remain from earlier attempts.
- Logs and audits enable traceability without exposing secrets.

If manual intervention is required, record the actor, reason, resource ID, action taken, and outcome. Do not edit the database directly to mark `READY` without verifying the provider.

## 23. Prevention Checklist

Before releasing the broker, verify:

- Instance ID has a properly scoped unique constraint.
- Request fingerprints are canonicalized and versioned.
- Identical duplicate requests do not create new operations/provider resources.
- Requests with the same ID but conflicting content are rejected.
- Operations and outbox events are persisted atomically.
- Provider idempotency keys stay stable across retries.
- Provider resources carry ownership markers.
- Worker claims use leases/versions/fencing.
- Timeouts after provider creation transition to reconciliation.
- `AlreadyExists` is treated as success only after verifying ownership and configuration.
- External resources outside the broker are never auto-adopted or deleted.
- Operation state and `last_operation` accurately reflect the outcome.
- Tests cover request races, worker duplicates, lost responses, and eventual consistency.
- Metrics exist for duplicate requests, `AlreadyExists`, reconciliation, and orphan resources.
- Runbooks exist for controlled manual conflict handling and cleanup.

## Conclusion

Repeated provisioning calls and the provider reporting that a resource already exists are issues of idempotency and state synchronization between the broker and external systems. The broker must combine instance IDs with request fingerprints to detect duplicate requests, use unique constraints and transactions to prevent duplicate records, and keep provider idempotency keys stable across retries. When the provider has created a resource but the response was lost, the broker must reconcile via provider operation ID, idempotency key, or ownership marker before sending create again. Adopt a resource only after verifying the right owner, tenant, and configuration; otherwise, retain the conflict for controlled handling. This approach prevents Spring Cloud Service Broker from creating duplicate resources, avoids adopting resources owned by other systems, and keeps OSB operation state accurate.

## References

- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md) — provision, asynchronous operations, conflicts, and service instance lifecycle.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — provision service abstractions and request/response model.
- [AWS API — Making requests idempotent](https://docs.aws.amazon.com/ec2/latest/devguide/ec2-api-idempotency.html) — idempotency tokens and handling repeated requests.
- [Kubernetes — Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/) — object identification and naming scope.
- [Kubernetes — Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — attaching metadata to identify and query resources.
- [Transactional Outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html) — coordinating database commits and event delivery.
- [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html) — unique constraints and `ON CONFLICT`.

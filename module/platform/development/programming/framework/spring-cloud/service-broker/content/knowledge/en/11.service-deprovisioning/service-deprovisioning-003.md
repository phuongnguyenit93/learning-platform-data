# Verifying service_id, plan_id, and Ownership Before Deletion

## Goal and context

When the platform sends a deprovision request, the service broker receives an order to reclaim a previously created service instance. This is a high-impact operation: the broker may delete databases, buckets, queues, volumes, access accounts, or other backend resources. If the broker simply receives an instance ID and deletes immediately, an erroneous or spoofed request could wipe out another instance's data.

In the Open Service Broker API (OSB API), the deprovision request carries `service_id` and `plan_id` via the query string. The broker must cross-check these two values against the information stored at provision time. At the same time, the broker must verify that the instance belongs to a platform and tenant authorized to perform the operation. Verification must take place before calling the backend to delete resources.

This lesson belongs to the Service Deprovisioning chapter of the Spring Cloud Service Broker module. It focuses on three validation layers:

- **Service identity:** `service_id` in the request must match the service definition used to create the instance.
- **Plan identity:** `plan_id` in the request must match the plan selected during provisioning or the current plan per update policy.
- **Ownership:** the instance must belong to the authenticated platform, tenant, or administrative scope permitted to deprovision it.

After this lesson, you will be able to read OSB API DELETE requests, design safe instance queries, validate service and plan, verify ownership, handle duplicate requests, prevent race conditions, and map appropriate errors before executing deprovisioning.

## 1. The OSB API deprovision contract

The platform requests service instance reclamation via the endpoint:

~~~http
DELETE /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id}
Authorization: Basic <broker-credentials>
X-Broker-API-Version: <supported-version>
~~~

If the operation can run asynchronously and the platform supports it, the request may include:

~~~http
DELETE /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id}&accepts_incomplete=true
~~~

A standard deprovision request does not carry a JSON body containing instance configuration. The broker receives `instance_id` from the path and `service_id`, `plan_id` from the query string. Details needed to identify the tenant and backend resources must be persisted during provisioning or obtained from a trusted authentication context per the integration design.

Example request:

~~~http
DELETE /v2/service_instances/instance-7f82?service_id=service-postgresql&plan_id=plan-standard&accepts_incomplete=true
Authorization: Basic <broker-credentials>
X-Broker-API-Version: <supported-version>
~~~

Components:

| Component | Source | Role |
|---|---|---|
| instance_id | Path | Identifier of the instance the platform requests to deprovision |
| service_id | Query | Confirms the service type attached to the instance |
| plan_id | Query | Confirms the plan currently referenced by the platform |
| accepts_incomplete | Query, optional | Indicates the platform accepts asynchronous operations |
| Authorization | Header | Authenticates the platform or broker client |
| X-Broker-API-Version | Header | OSB API version requested by the client |

The broker must validate the API version and credentials before executing business logic. However, successful platform authentication alone is not enough to prove the platform has permission to delete every instance in the broker. Access permissions must be checked at the instance and tenant levels.

### 1.1. Why validate service_id and plan_id?

An instance ID identifies a record, while `service_id` and `plan_id` confirm that the request references the right service type and service plan. The broker saves these IDs from initial provisioning and updates the plan information through supported update workflows.

Example:

| Stored data | Request value | Result |
|---|---|---|
| service_id = service-postgresql | service-postgresql | Match |
| service_id = service-postgresql | service-redis | Mismatch |
| plan_id = plan-standard | plan-standard | Match |
| plan_id = plan-premium | plan-standard | Mismatch |

If an ID does not match, the broker must stop before calling the backend. Never use `service_id` or `plan_id` from the request to overwrite stored data and proceed with deletion. Doing so would allow a request to alter the identity of a resource managed by the broker.

### 1.2. Which state should the plan be cross-checked against?

A service instance can have its plan updated after provisioning. Therefore, the broker must clearly define which plan data serves as the reference source for deprovisioning.

Typically, the broker should persist the instance's current plan after a plan update operation finishes. The deprovision request must match the current plan referenced by the platform under the OSB API contract. If an update is in progress or the plan state is indeterminate, the broker must resolve the operation state before allowing deletion.

Do not store only the initial `plan_id` forever if the broker supports plan updates. Nor should you accept any arbitrary `plan_id` simply because `service_id` matches. You can retain plan or operation history for auditing, while the instance record must consistently reflect the current plan.

## 2. Storing ownership information right from provision

Deprovisioning needs to determine who owns the instance. A standard request does not resend the full organization, space, or namespace details as during provision. Therefore, the broker must save tenant and platform information when accepting the instance creation request.

A service instance record may contain:

| Field | Purpose |
|---|---|
| instance_id | ID supplied by the platform |
| service_id | Selected service definition |
| plan_id | Current plan |
| platform_id | Platform registered with the broker |
| tenant_id | Internal tenant identifier |
| organization_id | Cloud Foundry organization if applicable |
| space_id | Cloud Foundry space if applicable |
| namespace_id | Kubernetes namespace if integrated via controller |
| owner_subject | Owning subject or account per product model |
| backend_resource_id | Actual backend resource identifier |
| state | Instance lifecycle state |
| version | Record version for concurrency control |

Not every platform has organizations and spaces. Some Kubernetes integrations use namespaces, clusters, or a custom tenant identifier. The broker should normalize that information into an internal `TenantContext` and store it alongside the instance.

Java model example:

~~~java
public record TenantContext(
        String platformId,
        String tenantId,
        String organizationId,
        String spaceId,
        String namespaceId
) {}

public record ServiceInstanceRecord(
        String instanceId,
        String serviceId,
        String currentPlanId,
        TenantContext tenant,
        String backendResourceId,
        InstanceState state,
        long version
) {}
~~~

This is an illustrative domain-layer model. Actual field names and structure depend on the platform integration. Crucially, ownership data must be persisted from an authenticated provision request, never inferred from an arbitrary value in the DELETE request.

### 2.1. Context is not standalone proof of authentication

The OSB API can pass user or platform origin information via headers such as `X-Broker-API-Originating-Identity`. This header is useful for auditing and can supplement actor information, but the broker should not trust a header sent by an arbitrary client if the request has not been authenticated and the sender verified.

Key principles:

- Authenticate the platform using configured credentials or security mechanisms.
- Bind the instance to `platform_id` and `tenant_id` during provision.
- Use originating identity only after authenticating the request source and validating its format.
- Never take `tenant_id` from untrusted parameters or headers to authorize deletion.
- Record actor and request origin in audit logs for traceability.

If multiple platforms share one broker account, the broker needs a reliable mechanism to distinguish platforms, such as separate credentials, client identities, or registration configurations. If the broker cannot determine which platform sent the request, it must never assume every platform is allowed to delete every instance.

## 3. Pre-deletion verification flow

A safe deprovision can be organized into steps:

~~~mermaid
flowchart TD
    A[Receive DELETE service instance] --> B[Authenticate platform and API version]
    B --> C[Read instance by ID and platform scope]
    C --> D{Instance exists?}
    D -->|No| E[Return not found result per OSB]
    D -->|Yes| F[Compare service_id]
    F --> G{Match?}
    G -->|No| X[Reject request]
    G -->|Yes| H[Compare current plan_id]
    H --> I{Match?}
    I -->|No| X
    I -->|Yes| J[Check tenant and ownership]
    J --> K{Authorized?}
    K -->|No| X
    K -->|Yes| L[Check state and running operations]
    L --> M{Can deprovision?}
    M -->|No| N[Return conflict or state error]
    M -->|Yes| O[Lock/transition to DEPROVISIONING]
    O --> P[Reclaim backend resources]
    P --> Q[Update operation and instance]
~~~

A practical sequence:

1. Authenticate the platform and validate `X-Broker-API-Version`.
2. Validate that `instance_id` conforms to format and size limits.
3. Look up the instance within the authenticated platform or tenant scope.
4. Verify that `service_id` in the request matches the stored record.
5. Verify that `plan_id` matches the current plan according to update policy.
6. Verify tenant, owner, and permission to perform deprovisioning.
7. Check whether the instance is currently provisioning, updating, or deprovisioning.
8. Perform a controlled state transition and create an operation if needed.
9. Only after all checks pass, call the backend adapter.

The order may vary slightly depending on query design and information hiding. For example, querying by `instance_id` and `platform_id` in a single query prevents leaking the existence of another platform's instance. However, all validations must finish before any destructive action occurs.

### 3.1. Querying within platform scope

Instead of looking up the instance globally and checking the owner afterward, scope the query immediately:

~~~sql
SELECT instance_id,
       service_id,
       current_plan_id,
       tenant_id,
       state,
       backend_resource_id,
       version
FROM service_instance
WHERE instance_id = :instanceId
  AND platform_id = :authenticatedPlatformId;
~~~

This query pattern prevents platform A from probing instances belonging to platform B. If the system allows multiple platforms to co-manage an instance, the query scope must reflect the designed ownership relationship rather than blindly dropping the `platform_id` filter.

A corresponding repository method can be used:

~~~java
Optional<ServiceInstanceEntity> findByInstanceIdAndPlatformId(
        String instanceId,
        String platformId
);
~~~

Do not create a repository method that takes only `instanceId` and calls delete directly without passing through the business authorization layer.

### 3.2. Comparing service_id and plan_id

After locating the record within the proper scope:

~~~java
private void validateServiceAndPlan(
        DeprovisionRequest request,
        ServiceInstanceRecord instance) {

    if (!instance.serviceId().equals(request.getServiceId())) {
        throw new ServiceIdentityMismatchException();
    }

    if (!instance.currentPlanId().equals(request.getPlanId())) {
        throw new PlanIdentityMismatchException();
    }
}
~~~

This is illustrative pseudocode. Request models and exception mapping must match the Spring Cloud Open Service Broker version in the project.

Do not fetch the service definition or plan from the current catalog and merely check whether the ID still exists. A plan may have been deprecated or removed from the catalog while an existing instance still needs to be deprovisioned. The primary comparison is against the ID stored with the instance and its lifecycle state. The current catalog assists metadata checks, but it does not replace historical instance data.

### 3.3. Verifying ownership

A policy service can validate the request's tenant context against the stored tenant:

~~~java
public void authorizeDeprovision(
        AuthenticatedPlatform platform,
        TenantContext owner) {

    if (!platform.platformId().equals(owner.platformId())) {
        throw new InstanceOwnershipException();
    }

    if (!platform.canManageTenant(owner.tenantId())) {
        throw new TenantAccessDeniedException();
    }
}
~~~

This snippet is illustrative. In a real system, authorization may be represented via platform registration, credential scopes, service accounts, tenant mappings, or a policy engine. Avoid relying on a simple string comparison if platform and tenant identities follow complex association rules.

## 4. Distinguishing authentication, ownership, and business validity

These three checks answer three distinct questions:

| Check | Question | Failure example |
|---|---|---|
| Authentication | Who is calling the broker? | Invalid credentials or expired token |
| Authorization / Ownership | Is the caller allowed to manage this instance? | Different platform or unauthorized tenant |
| Business validation | Does the request reference the right service, plan, and state? | Mismatched service_id/plan_id or instance currently updating |

Do not collapse these three layers into a single "instance exists" check. A caller may authenticate validly yet lack permission for a tenant. An authorized tenant may still send the wrong `plan_id`. A request with matching service and plan still cannot delete safely if the instance has an incompatible operation running.

You must also decide how to respond when an instance does not belong to the caller. Some systems return not found so they do not disclose resource existence; others return forbidden if policy allows. The mapping must be consistent with the OSB API, threat model, and what information the platform is permitted to know.

## 5. Checking state before deprovisioning

A service instance can be in various states:

| State | Deprovision handling |
|---|---|
| READY | Can begin deprovisioning |
| PROVISIONING | Wait for provisioning to finish or coordinate workflow cancellation |
| UPDATING | Wait for update to finish or apply controlled cancellation rules |
| DEPROVISIONING | Return current operation if the request is a valid retry |
| DELETED | Handle idempotently per policy |
| FAILED | Check whether backend resources still exist before reclaiming |
| CLEANUP_PENDING | Resume or return current cleanup state; do not spawn parallel delete workflows |

Do not allow provision/update and deprovision operations to manipulate the same instance concurrently without synchronization. If an update is modifying backend resources, a concurrent delete command can produce an indeterminate state.

Control mechanisms include:

- Optimistic locking using a `version` column.
- Pessimistic row locks inside a short transaction.
- Distributed locks or leases keyed by `instance_id`.
- Unique constraints ensuring at most one active deprovision operation.
- Conditional state transitions, e.g., transitioning `READY` to `DEPROVISIONING` only if `version` still equals the read value.

Conditional update example:

~~~sql
UPDATE service_instance
SET state = 'DEPROVISIONING',
    version = version + 1
WHERE instance_id = :instanceId
  AND platform_id = :platformId
  AND service_id = :serviceId
  AND current_plan_id = :planId
  AND state = 'READY'
  AND version = :expectedVersion;
~~~

If the affected row count is 0, a condition changed or the request is no longer valid. The broker must re-read the state and classify the cause rather than proceeding to delete backend resources.

## 6. Synchronous and asynchronous deprovision handling

A simple reclamation operation may finish quickly. However, if the backend must delete a database server, snapshots, volumes, network policies, and credentials, processing time may exceed HTTP limits.

The OSB API allows brokers to support asynchronous operations when the platform sends `accepts_incomplete=true`. In that case, the broker can return `HTTP 202 Accepted` with an operation token, and the platform polls via the last operation endpoint.

Example response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operation": "deprovision-op-456"
}
~~~

While deprovisioning is running:

~~~json
{
  "state": "in progress",
  "description": "Deprovisioning service instance resources"
}
~~~

When complete:

~~~json
{
  "state": "succeeded",
  "description": "Service instance has been deprovisioned"
}
~~~

If deprovisioning fails, the operation must reflect `failed` per the contract. The broker should persist a normalized error and remaining resources so workers can retry or reconciliation can continue.

If the platform does not accept incomplete operations, the broker must not return `202` for an incomplete operation. The broker must complete synchronously within appropriate limits or return an error per the OSB API contract when synchronous execution is not possible.

### 6.1. Separating the verification transaction from backend calls

Do not hold a database transaction or row lock open for the duration of cloud API calls. A sound workflow:

1. Open a short transaction.
2. Locate the instance within the caller scope.
3. Validate `service_id`, `plan_id`, owner, and state.
4. Transition the instance to `DEPROVISIONING` via a conditional update.
5. Create the operation and outbox event in the same transaction.
6. Commit.
7. Worker picks up the event and calls the backend.
8. Worker updates the operation and instance in a separate transaction.

This preserves atomicity between the state change and work recording without holding transactions open for minutes.

### 6.2. Outbox and worker

When persisting `DEPROVISIONING`, the broker must guarantee the resource deletion job is not lost if the process restarts. A transactional outbox persists both the operation and the deprovision request event in the same transaction.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant API as Broker API
    participant DB as Broker Database
    participant Q as Queue
    participant W as Deprovision Worker
    participant B as Backend

    P->>API: DELETE service instance
    API->>DB: Validate + mark DEPROVISIONING
    API->>DB: Save operation + outbox
    API-->>P: 202 Accepted + operation
    DB->>Q: Publish outbox event
    Q->>W: Deprovision command
    W->>B: Delete backend resources
    B-->>W: Result
    W->>DB: Update operation and instance
    P->>API: GET last_operation
    API->>DB: Read operation state
    API-->>P: in progress / succeeded / failed
~~~

## 7. Idempotency and duplicate requests

The platform may resend DELETE when a response is lost. The broker should treat duplicate requests as normal occurrences and handle them based on persisted state.

Cases:

- Instance `READY` and request valid: begin deprovisioning.
- Instance `DEPROVISIONING` and request matches current operation: return the current state or operation per the OSB API.
- Instance already `DELETED`: handle as a completed duplicate request per policy and contract.
- Instance does not exist: return not found/gone per OSB API rules.
- `service_id` or `plan_id` mismatch: reject, do not run cleanup.
- Instance exists but belongs to another platform/tenant: do not disclose or allow the operation per security policy.

Idempotency does not mean every DELETE request is accepted regardless of data. It means sending the same valid request multiple times does not trigger dangerous duplicate deletions or create conflicting operations.

An operation record may store:

- `operation_id`.
- `instance_id`.
- `platform_id` and `tenant_id`.
- Verified `service_id` and `plan_id`.
- Current state and cleanup step.
- Idempotency key or request fingerprint.
- Start, update, and completion timestamps.
- Standardized error code and retry metadata.

Do not create a new operation every time the platform retries the same DELETE while the existing operation is still running. Look up the active operation by instance and operation type, and return the corresponding result.

## 8. Error mapping and OSB API responses

The broker needs to classify authentication, ownership, ID mismatch, and instance state errors to return appropriate responses. Specific HTTP codes must match the supported OSB API version and the integrated platform's behavior.

| Scenario | Response direction |
|---|---|
| Missing or invalid credentials | 401 Unauthorized |
| Authenticated caller not permitted | 403 Forbidden or 404 per non-disclosure policy |
| Instance does not exist | 410 Gone or appropriate response per OSB API version |
| service_id or plan_id mismatches instance | Reject request with appropriate OSB API client error |
| Instance has a conflicting operation | 409 Conflict or operation state per contract |
| Request missing required query param or malformed | 400 Bad Request |
| Backend temporarily unavailable | Transient error or async operation if accepted |
| Deprovision complete | 200 OK |
| Deprovision accepted asynchronously | 202 Accepted |

Never return stack traces, SQL, credentials, or sensitive backend details in responses. The description should briefly explain an actionable issue, such as "service_id does not match stored instance" or "instance has an active update operation".

For unauthorized access errors, consider returning `404` so you do not reveal that an instance exists in another tenant. However, the broker must maintain internal audit logs distinguishing non-existence from lack of permission.

## 9. Example logic organization in Spring Cloud Service Broker

Spring Cloud Open Service Broker provides abstractions for the service instance lifecycle. The application implements the deprovision handler and delegates verification to an application service.

Overall flow:

~~~mermaid
flowchart TD
    HTTP[OSB Deprovision Endpoint] --> AUTH[Authentication]
    AUTH --> HANDLER[ServiceInstanceService]
    HANDLER --> APP[DeprovisionApplicationService]
    APP --> REPO[(Instance Repository)]
    APP --> POLICY[Ownership and Identity Policy]
    APP --> VALIDATE[Service/Plan Validator]
    APP --> OP[(Operation + Outbox)]
    OP --> WORKER[Deprovision Worker]
    WORKER --> ADAPTER[Backend Adapter]
~~~

An illustrative service layer:

~~~java
public DeprovisionDecision requestDeprovision(
        DeprovisionCommand command) {

    ServiceInstanceRecord instance =
            repository.findByInstanceIdAndPlatformId(
                    command.instanceId(),
                    command.platformId()
            ).orElseThrow(InstanceNotFoundException::new);

    identityValidator.validateServiceAndPlan(
            command.serviceId(),
            command.planId(),
            instance
    );

    ownershipPolicy.authorize(
            command.authenticatedPlatform(),
            instance.tenant()
    );

    return transactionTemplate.execute(status -> {
        ServiceInstanceRecord current =
                repository.lockById(instance.instanceId());

        statePolicy.assertCanDeprovision(current.state());

        BrokerOperation operation =
                operationRepository.findActiveDeprovision(
                        current.instanceId()
                ).orElseGet(() ->
                        operationRepository.createDeprovision(current)
                );

        repository.markDeprovisioning(
                current.instanceId(),
                current.version()
        );

        outboxRepository.save(
                OutboxEvent.deprovisionRequested(operation.id())
        );

        return DeprovisionDecision.accepted(operation.id());
    });
}
~~~

This is pseudocode illustrating responsibility boundaries. Exact signatures of `ServiceInstanceService`, request models, reactive types, and response objects depend on the Spring Cloud Open Service Broker version in use. Do not copy this snippet directly into a project without aligning it with your current library API.

### 9.1. Do not delete directly inside the controller

Controllers or protocol handlers should only forward requests into the application service. Never put all owner lookup, ID comparison, and backend invocation logic inside the controller.

Benefits of this layering:

- Policy services can be unit-tested independently.
- The same logic can be reused when running cleanup from workers or administrative tools.
- There is a single place to enforce tenant and service identity checks.
- Backends can be swapped without changing the OSB API contract.
- Operations are easy to audit and trace.

### 9.2. Re-verifying inside the worker

The application service verifies permissions when accepting the request. If work runs asynchronously, the worker must also confirm the operation still belongs to the instance and tenant recorded in the operation record before calling the backend. A worker should never accept an arbitrary resource ID from a message without verifying its link to the instance.

This protects against forged messages, stale messages, or publishing bugs. Queue payloads should carry the operation ID or instance ID; the worker reads authoritative data from the database rather than trusting all resource metadata sent in the message.

## 10. Defending against IDOR and cross-tenant deletion

Insecure Direct Object Reference (IDOR) occurs when an application accepts an ID from a client and grants access to a resource based solely on that ID without verifying ownership.

In a broker, IDOR can occur when:

- Platform A sends an `instance_id` belonging to platform B.
- Tenant A substitutes `service_id` or `plan_id` to match another resource.
- A user allowed to create instances lacks permission to delete another tenant's instance.
- A worker receives a resource ID in a message without verifying the owner.
- An admin endpoint bypasses tenant scoping because it is treated as internal.

Defenses:

1. Authenticate the platform before processing.
2. Query instances within the platform or tenant scope.
3. Compare `service_id` and `plan_id` against stored records.
4. Check action-specific permissions for deprovision.
5. Never use client-supplied resource IDs as the source of truth.
6. Attach ownership metadata at the backend and verify it before deletion.
7. Audit every rejection caused by owner or ID mismatch.
8. Apply least privilege to backend service accounts.

If the backend supports tags or labels, attach normalized instance ID, platform ID, and tenant ID when creating resources. Before deleting, the adapter can verify that this metadata matches the resource ledger. This provides an extra safeguard if the broker database has stale data or a resource ID was mismatched.

## 11. Testing pre-deletion verification

A test suite must confirm not only successful deletion but also that invalid requests stop before the backend is called.

| Scenario | Expected outcome | Backend delete called? |
|---|---|---|
| Matching service_id, matching plan_id, valid owner | Deprovision accepted | Yes |
| service_id mismatch | Request rejected | No |
| plan_id mismatch | Request rejected | No |
| Another platform sends instance ID | Disallowed or returns not found per policy | No |
| Tenant lacks delete permission | Request rejected | No |
| Instance does not exist | Returns response per OSB API | No |
| Instance is updating | Handles conflict or coordinates safely | No concurrent delete |
| Duplicate DELETE while deleting | Returns current operation | Does not start second delete workflow |
| Instance already deleted | Idempotent per policy | No new side effects |
| Backend resource tag mismatches owner | Stops cleanup and alerts | No |
| Query missing plan_id | Returns request error | No |

### 11.1. Unit test for service and plan mismatch

Example testing a request with the wrong `plan_id`:

~~~java
@Test
void rejectsDeprovisionWhenPlanDoesNotMatch() {
    ServiceInstanceRecord instance =
            fixture.instance(
                    "instance-1",
                    "service-postgresql",
                    "plan-standard"
            );

    DeprovisionCommand command =
            fixture.command(
                    "instance-1",
                    "service-postgresql",
                    "plan-premium"
            );

    assertThatThrownBy(() ->
            deprovisionService.requestDeprovision(command))
            .isInstanceOf(PlanIdentityMismatchException.class);

    verifyNoInteractions(backendProvisioner);
}
~~~

This test confirms the broker does not invoke the backend when the plan mismatches. Similar tests are needed for service ID, platform ID, and tenant ownership.

### 11.2. Integration tests for OSB requests

Send DELETE to the broker endpoint under these conditions:

- Valid credentials and matching IDs.
- Invalid credentials.
- Wrong `service_id`.
- Wrong `plan_id`.
- Instance belonging to another platform.
- Instance with an active update operation.
- Request resent after the first response was lost.

Verify status codes, response bodies, operation records, and the number of times the backend adapter received commands. For rejected cases, confirm that zero delete commands were sent to the backend.

## 12. Auditing, logging, and operations

Deprovisioning is a sensitive operation, so auditing must be thorough enough to answer who requested deletion, which resources were affected, and why the broker accepted or rejected it.

Useful audit fields:

- `instance_id`.
- `service_id` and `plan_id` from the request.
- Stored `service_id` and `plan_id`.
- `platform_id` and `tenant_id`.
- Authenticated actor or originating identity.
- `operation_id`.
- Authorization decision.
- Instance state before and after.
- Appropriately masked backend resource reference.
- Timestamp and outcome.

Never log `Authorization` headers, passwords, tokens, or connection strings. When logging mismatches, record normalized IDs or reference codes for investigation under data protection policies.

Metrics can include:

- Count of deprovision requests by outcome.
- Count of requests rejected due to service/plan mismatch.
- Count of requests rejected due to ownership.
- Synchronous and asynchronous deprovision duration.
- Count of operations currently `DEPROVISIONING`.
- Backend delete retry count.
- Count of resources with pending cleanup.

Do not use instance IDs or tenant IDs as high-cardinality metric labels. Use bounded labels such as provider, result, and operation type.

## 13. Checklist before calling backend delete

Before the backend adapter performs deletion, the broker should confirm:

- Request is authenticated and API version is supported.
- `instance_id` was resolved within the proper platform/tenant scope.
- `service_id` matches the stored service.
- `plan_id` matches the current plan according to completed state.
- Owner and tenant have been verified.
- Caller is authorized to deprovision the instance.
- No conflicting operations exist, or they are handled per policy.
- Instance transitioned to `DEPROVISIONING` via a conditional update.
- Backend resource reference comes from stored broker data.
- Backend ownership metadata matches if the backend supports verification.
- Operation and outbox event are durably persisted when running asynchronously.
- Audit is recorded without exposing secrets.

If any identity or ownership check fails, stop before calling the backend. Rejecting a request is safer than an unrecoverable accidental deletion.

## Conclusion

Deprovisioning requires complete identity and ownership verification before deleting resources. `service_id` and `plan_id` in the request must be cross-checked against the instance's stored data; platform and tenant permissions must be verified using authenticated identity and ownership recorded at provision time.

In Spring Cloud Service Broker, consolidate checks inside the application service or policy service, query instances within the caller's scope, enforce conditional state transitions, and invoke the backend only after verification completes. Combine durable operations, idempotency, outbox, auditing, and mismatch tests to prevent IDOR, race conditions, and accidental cross-tenant resource deletion.

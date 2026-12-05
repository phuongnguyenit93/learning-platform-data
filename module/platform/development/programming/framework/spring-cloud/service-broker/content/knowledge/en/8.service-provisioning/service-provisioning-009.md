# Reclaiming Created Resources When Provisioning Partially Succeeds

## Goals and Context

A provision request in a service broker often needs to create multiple resources across different systems. For example, provisioning a PostgreSQL service might involve creating a network rule, creating a database, creating an admin user, configuring backups, and registering connection details. These steps usually do not reside within a single database transaction.

If the first and second steps succeed but the third fails, the broker must handle the resources already created earlier. Merely returning an error to the platform and abandoning the backend can leave behind an empty database, unmanaged users, leftover security rules, or volumes with no corresponding service instance. These orphan resources incur costs, create an attack surface, and introduce state drift between the broker and the backend.

This lesson focuses on reclaiming created resources when provisioning only partially succeeds in the Spring Cloud Service Broker module. The primary approach is the saga pattern with compensating actions, combined with a resource ledger, durable operation state, retries, and reconciliation.

After this lesson, you will be able to:

- Identify potential failure points in a multi-step provision workflow.
- Design compensating actions for each created resource.
- Reclaim resources in reverse order of provisioning.
- Handle ambiguous timeouts and perform safe retries.
- Persist provisioning and cleanup progress to recover after broker restarts.
- Represent failed provision outcomes through OSB API operations.
- Test both successful cleanup and cases where cleanup itself fails.

## 1. Why Can Provisioning Partially Succeed?

A service instance is typically constructed from multiple independent steps. For example, a PostgreSQL service may require:

1. Checking tenant quota and configuration.
2. Creating a network policy or firewall rule.
3. Creating a database server or database instance.
4. Creating a database/schema.
5. Creating an admin role and credentials.
6. Configuring backups and monitoring.
7. Saving the backend reference in the broker.
8. Marking the service instance ready.

These steps may call multiple APIs, each with its own timeouts, authentication errors, rate limits, or eventual consistency behavior. There is no ACID transaction spanning the broker's database, cloud provider, and database server.

Example:

~~~mermaid
flowchart TD
    A[Receive provision request] --> B[Check quota]
    B --> C[Create network policy]
    C --> D[Create database instance]
    D --> E[Create database user]
    E --> F[Configure backup]
    F --> G[Save backend reference]
    G --> H[Mark READY]
    E -->|Error| X[Start compensation]
    F -->|Error| X
    X --> Y[Revoke database user]
    Y --> Z[Delete database instance]
    Z --> W[Delete network policy]
    W --> Q[Mark operation failed]
~~~

Suppose the network policy and database instance were created, but the backend refuses to create the user due to a role quota limit. The broker cannot treat the overall workflow as successful. It must reclaim the created database instance and network policy to bring the system back to an appropriate state.

### 1.1. Failure Types

| Scenario | Example | Handling approach |
|---|---|---|
| Failure before creating resources | Invalid parameters, tenant over quota | Reject request; no backend compensation needed |
| Failure within a step | Database creation succeeded, user creation failed | Compensate completed steps |
| Indeterminate timeout | Create database API timed out, though cloud may have received it | Look up by idempotency key or resource tag before deciding |
| Failure during cleanup | Deleting database is rate-limited | Record cleanup pending, retry, and reconcile |
| Broker restart | Process stops mid-resource deletion | Recover from operation and resource ledger |
| Shared resource | Network policy shared by multiple instances | Reclaim only exclusively owned parts; do not delete shared resource |

The key point is that a timeout does not equate to a failed operation. The backend may have executed the command while the response was lost. If the broker immediately issues another create command, two resources may end up serving one instance.

## 2. Sagas and Compensating Actions

A saga splits a long workflow into local steps. Each step performs a change in one system and has a corresponding compensating action to undo its effect if the workflow cannot proceed.

Example:

| Provisioning step | Created resource | Compensating action |
|---|---|---|
| Create network policy | Instance-dedicated firewall rule | Delete that rule |
| Create database instance | Database server or database instance | Delete the instance |
| Create database user | Backend role or user | Revoke role/user |
| Configure backup | Dedicated backup policy | Delete or disable the policy |
| Register DNS | Dedicated DNS record | Delete record if still owned |

If the workflow runs in order A → B → C → D and D fails, compensating actions typically run in reverse order: undo C → undo B → undo A. This ordering handles dependencies: before deleting the database instance, the broker must revoke the user and policies depending on it.

~~~mermaid
sequenceDiagram
    participant Broker
    participant Ledger as Resource Ledger
    participant Network as Network API
    participant DB as Database API
    participant User as Identity API

    Broker->>Ledger: Record operation and step A
    Broker->>Network: Create network policy
    Network-->>Broker: Succeeded
    Broker->>Ledger: A = CREATED
    Broker->>DB: Create database instance
    DB-->>Broker: Succeeded
    Broker->>Ledger: B = CREATED
    Broker->>User: Create database user
    User-->>Broker: Error
    Broker->>Ledger: Operation = COMPENSATING
    Broker->>DB: Delete database instance
    DB-->>Broker: Deleted
    Broker->>Ledger: B = COMPENSATED
    Broker->>Network: Delete network policy
    Network-->>Broker: Deleted
    Broker->>Ledger: A = COMPENSATED
    Broker->>Ledger: Operation = FAILED
~~~

Compensation is not always a perfect inverse. For instance, sending an email, writing an audit log, or emitting an event to an external system cannot be erased from history. For such steps, the compensating action might be emitting a corrective event, revoking permissions, or marking a state needing attention. Therefore, identify the side effects of each step before designing the workflow.

### 2.1. Compensation Must Be Idempotent

A cleanup action may execute multiple times due to worker retries, broker restarts, or duplicate queue deliveries. Thus, compensation must be safe under repetition:

- If the resource has already been deleted, a subsequent delete is treated as completed.
- If the resource was never created, do not produce spurious cleanup failures.
- If the resource belongs to another instance, refuse deletion and log a conflict.
- If the backend times out, re-check status before sending another delete command.
- Each compensating action has a stable identifier tied to the operation and resource.

Do not rely on "delete returned 404" to always conclude cleanup succeeded. First verify whether 404 means the resource no longer exists or the broker used the wrong ID or wrong tenant. Treating "not found" as deleted must be confirmed against the backend API.

### 2.2. Do Not Blindly Compensate Shared Resources

Some resources are shared across multiple service instances, such as a network, subnet, cluster, database server, or storage pool. If provisioning one instance fails, the broker may reclaim only the portion owned by that instance.

Distinguish between:

- **Exclusive resources:** created solely for one instance and safe to delete when that instance fails.
- **Shared resources:** managed at the platform or tenant level; delete only when no consumers remain and policy permits.
- **Borrowed resources:** the broker holds only a reference and has no lifecycle ownership.

The resource ledger must record ownership type or owner references so compensation never deletes a shared resource by mistake.

## 3. Storing the Resource Ledger and Workflow Progress

The broker must keep a durable trail of created resources and the status of each step. Do not store only a `provisioned=true/false` flag, because that flag cannot express what the workflow already created.

A reference data model:

| Table | Key fields | Purpose |
|---|---|---|
| service_instance | instance_id, service_id, plan_id, tenant_id, state | Business state of the instance |
| broker_operation | operation_id, instance_id, type, state, current_step, error_code | Workflow tracking |
| provision_step | operation_id, step_key, sequence, state, attempts, resource_ref | Per-step tracking |
| managed_resource | resource_id, instance_id, provider, external_id, ownership, state | Recording backend resources |
| outbox_event | event_id, aggregate_id, event_type, payload, published_at | Durable job dispatch |

You do not have to implement these exact tables. You can use an operation table with a structured payload or another data store, as long as per-step progress and references needed for cleanup are persisted.

### 3.1. Step States

A state machine for each step can include:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> CREATED
    RUNNING --> FAILED
    FAILED --> UNKNOWN
    CREATED --> COMPENSATING
    COMPENSATING --> COMPENSATED
    COMPENSATING --> CLEANUP_FAILED
    CLEANUP_FAILED --> COMPENSATING
~~~

Meanings:

- PENDING: the step has not been executed yet.
- RUNNING: the broker has started calling the backend.
- CREATED: the backend confirmed the resource was created.
- FAILED: the operation returned a clear error.
- UNKNOWN: indeterminate outcome, usually due to timeout or connection loss.
- COMPENSATING: currently reclaiming the resource.
- COMPENSATED: the compensating action has completed.
- CLEANUP_FAILED: cleanup failed and requires retry or intervention.

The UNKNOWN state is especially important. If the resource creation API times out, the broker cannot yet know whether the resource exists. A worker must look up by resource name, idempotency key, or metadata before deciding whether to resume provisioning or compensate.

### 3.2. Persist External Resource References Early

As soon as the backend returns a resource ID, the broker must save that reference alongside the operation and step. If the broker waits until the end of the workflow to save all references, a failure in a later step could leave the broker unaware of which resources to delete.

A resource record should contain:

- Instance ID and operation ID.
- Provider/backend name.
- External resource ID.
- Resource type.
- Ownership: exclusive, shared, or borrowed.
- Provisioning and cleanup state.
- Metadata needed for lookup or reclamation.
- Creation, update, and deletion timestamps.

Do not store raw credentials in the resource ledger. If authentication details are required for cleanup, use a secret manager and store a reference to the secret.

### 3.3. Transactional Outbox

If the broker writes an operation to the database and then publishes a message to a queue in two independent operations, the database might commit without sending the message, or the message might send while the transaction rolls back.

The transactional outbox closes this gap by writing the operation and event in the same database transaction. A separate publisher reads the outbox and dispatches messages. Workers process messages with at-least-once semantics and must be idempotent.

~~~mermaid
flowchart LR
    API[Provision API] --> TX[Database Transaction]
    TX --> I[(Instance + Operation)]
    TX --> O[(Outbox Event)]
    O --> P[Outbox Publisher]
    P --> Q[Queue]
    Q --> W[Provision Worker]
    W --> B[Backend APIs]
    W --> L[(Resource Ledger)]
~~~

## 4. Provisioning and Compensation Workflow

A provision workflow can be split into clear phases.

### 4.1. Pre-Creation Validation Phase

Before calling the backend:

1. Authenticate the platform and request.
2. Validate service ID, plan ID, and instance ID.
3. Validate parameters, quota, and tenant permissions.
4. Check whether the instance ID has already been used.
5. Create the instance in PROVISIONING state.
6. Create the operation and PENDING steps.
7. Emit an event for the worker via the outbox.

If validation fails in this phase, there are no backend resources to compensate. The broker returns an appropriate request error per the OSB API.

### 4.2. Resource Creation Phase

The worker executes each step:

- Mark the step RUNNING and record the attempt.
- Call the backend adapter with a stable idempotency key or resource name.
- Once the backend confirms success, save the external resource ID.
- Transition the step to CREATED.
- Start the next step only after persisting the required result of the current step.

Illustrative pseudocode:

~~~java
public void executeProvision(ProvisionOperation operation) {
    for (ProvisionStep step : operation.pendingStepsInOrder()) {
        stepRepository.markRunning(step.id());

        try {
            ResourceReference resource =
                    provisioner.create(step.command());

            resourceRepository.save(
                    ManagedResource.created(
                            operation.instanceId(),
                            step.key(),
                            resource
                    )
            );

            stepRepository.markCreated(step.id(), resource.id());
        } catch (Exception failure) {
            operationRepository.recordFailure(
                    operation.id(),
                    classify(failure),
                    safeDescription(failure)
            );
            compensationScheduler.schedule(operation.id());
            return;
        }
    }

    instanceRepository.markReady(operation.instanceId());
    operationRepository.markSucceeded(operation.id());
}
~~~

This pseudocode illustrates responsibilities of the application service and worker, not mandatory signatures of Spring Cloud Service Broker. In an actual implementation, handle transactions, retries, timeouts, and concurrency for each step.

### 4.3. Compensation Phase

When a step fails, the broker transitions the operation to COMPENSATING. A worker fetches the list of resources confirmed as created, sorts them in reverse order, and runs cleanup.

Pseudocode:

~~~java
public void compensateProvision(String operationId) {
    BrokerOperation operation = operationRepository.get(operationId);

    operationRepository.markCompensating(operationId);

    List<ManagedResource> resources =
            resourceRepository.findCreatedResources(operationId)
                    .stream()
                    .sorted(Comparator.comparingInt(
                            ManagedResource::sequence).reversed())
                    .toList();

    for (ManagedResource resource : resources) {
        if (resource.isSharedOrBorrowed()) {
            resourceRepository.markRetained(resource.id());
            continue;
        }

        try {
            provisioner.delete(resource.reference());
            resourceRepository.markCompensated(resource.id());
        } catch (Exception cleanupFailure) {
            resourceRepository.markCleanupFailed(
                    resource.id(),
                    safeDescription(cleanupFailure)
            );
            operationRepository.markCleanupPending(operationId);
            return;
        }
    }

    instanceRepository.markProvisionFailed(operation.instanceId());
    operationRepository.markFailed(operationId);
}
~~~

This pseudocode illustrates the concept. A production system should continue cleaning up other independent resources even when one cleanup step fails, while recording all errors. If resource B depends on A, do not delete A until B has been reclaimed. Therefore, ordering and dependencies among resource steps should be modeled explicitly rather than relying solely on sequence numbers.

If cleanup fails, the broker must not mark all resources as reclaimed. Keep the operation in an internal cleanup pending state, save the failed step, and schedule retries. Only after handling all resources requiring reclamation should the operation end with a provision failed result.

## 5. Handling Timeouts and Indeterminate Outcomes

This is one of the hardest scenarios in provisioning.

For example, the broker sends a create database command to a cloud provider. The provider creates the database successfully, but the response is lost. The broker receives a timeout. If it treats the timeout as failure and immediately runs compensation, the broker may not yet know which database needs deletion. If it resends the create command and the backend is not idempotent, a second database could be created.

A safer workflow:

1. Mark the step UNKNOWN instead of FAILED immediately.
2. Query the backend using a stable resource name, operation ID, or idempotency key.
3. If the resource exists and belongs to the current instance, record its reference in the ledger.
4. If the resource does not exist yet, retry the create command per policy.
5. If ownership cannot be determined, move to a state requiring reconciliation or intervention.
6. Once the resource is confirmed created and the workflow cannot proceed, route the resource into compensation.

Each resource creation command should carry a stable identifier, such as a resource name containing a normalized instance ID. Metadata tags like broker-instance-id, broker-operation-id, and broker-owner can be attached. Metadata helps locate resources after a timeout or restart.

Do not use user-supplied raw names directly as external resource IDs. Normalize them, restrict characters, and guarantee uniqueness per backend rules.

## 6. Idempotency for Provisioning and Cleanup

The platform may retry PUT provision due to a lost response. A worker may also receive the same message multiple times. Consequently, both creation and deletion operations must be idempotent.

### 6.1. Provisioning Idempotency

For the same instance ID and request intent:

- Do not create a second service instance.
- Do not create a new provision operation if the previous operation is still processing.
- Return the corresponding status or operation per the OSB API contract.
- If a request shares the ID but conflicts in service, plan, or parameters, return an appropriate conflict error.

The backend adapter should receive a stable idempotency key for each step. For example, a key can be derived from the instance ID and step key. Never generate a new key on every worker retry because the backend will treat it as a brand-new request.

### 6.2. Compensation Idempotency

Cleanup must be safe to re-run after a worker restart:

- Before deleting, check the resource state in the ledger.
- If already COMPENSATED, skip it.
- If UNKNOWN, query the backend first.
- If the backend confirms the resource is gone, update to COMPENSATED.
- If the backend still has the resource, send the delete command using the stable identifier.
- On transient errors, increment attempts and retry with backoff.

Do not rely solely on broker database state because the ledger may not have been updated before a crash. Backend state and the ledger must be reconciled when the outcome is unclear.

## 7. Connecting Compensation to the Open Service Broker API

The OSB API provides the contract for the platform to invoke provision and track operations. When the broker processes asynchronously, the provision request can return HTTP 202 Accepted with an operation token if the platform sent accepts_incomplete=true and the broker supports async operations.

Example request:

~~~http
PUT /v2/service_instances/instance-123?accepts_incomplete=true
X-Broker-API-Version: <supported-version>
Authorization: Basic <broker-credentials>
Content-Type: application/json
~~~

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "organization_guid": "org-100",
  "space_guid": "space-200",
  "parameters": {
    "storage_gb": 100
  }
}
~~~

The broker can respond:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operation": "provision-op-123"
}
~~~

While the workflow is provisioning or compensating, the last operation endpoint can report state in progress. The broker reports state succeeded only when the instance is ready. If provisioning fails and compensation finishes, the operation ends with state failed.

Example response while cleanup is running:

~~~json
{
  "state": "in progress",
  "description": "Reclaiming created resources"
}
~~~

After cleanup finishes:

~~~json
{
  "state": "failed",
  "description": "Provisioning failed; created resources have been reclaimed"
}
~~~

If cleanup cannot complete despite retries, the broker must report operation failed for the provisioning result, retain an internal cleanup pending state, and emit an operational alert. Never state that resources have been reclaimed if resources still exist. Descriptions sent to the platform should be truthful, concise, and free of secrets or sensitive internal details.

If the request does not permit asynchronous operations, the broker must not return 202 for a long-running workflow. The broker must complete within synchronous bounds or return an error per the OSB API contract when unable to run in that mode. Verify the API version and target platform behavior.

### 7.1. Distinguishing OSB States from Internal States

| Internal state | Meaning | OSB operation state typically returned |
|---|---|---|
| PROVISIONING | Creating resources | in progress |
| COMPENSATING | Reclaiming created parts | in progress |
| CLEANUP_PENDING | Cleanup encountered transient error and will retry | in progress while the broker continues the workflow |
| PROVISION_SUCCEEDED | Instance ready | succeeded |
| PROVISION_FAILED_CLEAN | Provisioning failed, cleanup complete | failed |
| PROVISION_FAILED_ORPHANED | Provisioning failed, resources still need handling | failed, with an honest description and internal alert |

The names above are illustrative internal states. The OSB API does not require the broker to expose every internal state verbatim. The broker maps them to the operation states defined by the API.

## 8. Handling Errors During Cleanup

Cleanup can fail too. For example, the backend is under maintenance, the API returns 429, a resource is currently in use, or deletion permissions changed.

A reliable strategy needs to:

- Classify transient errors vs. non-recoverable errors.
- Retry with exponential backoff and jitter.
- Limit retry attempts within a time window.
- Store normalized error codes and resource references.
- Continue reclaiming independent resources when safe.
- Avoid deleting parent resources while dependent resources have not yet been reclaimed.
- Route persistent failures to a dead-letter queue or intervention queue.
- Emit metrics and alerts when cleanup pending exceeds thresholds.
- Provide operational tooling to retry or remediate manually with proper permissions.

Example classification:

| Cleanup error | Handling approach |
|---|---|
| Network timeout | Look up resource, then retry delete |
| HTTP 429 | Honor Retry-After if present, backoff, and retry |
| HTTP 5xx | Bounded retry |
| HTTP 401/403 | Do not retry infinitely; alert on credentials or permissions error |
| Resource in use | Reclaim dependencies first or wait per policy |
| Resource does not exist | Verify identity/tenant; if the right resource is already deleted, mark complete |
| Resource belongs to another owner | Stop cleanup and report conflict; do not attempt deletion |

Do not retry infinitely inside a synchronous worker thread, as it ties up thread resources and clogs the queue. Retries must be durably scheduled with delays and limits.

## 9. Reconciliation and Detecting Orphan Resources

Even with sagas and retries, a broker can be interrupted between two systems. Reconciliation compares the resource ledger against backend state and detects orphan resources.

A reconciler can look for:

- COMPENSATING operations with no active worker processing them.
- CLEANUP_FAILED steps past their retry window.
- Resource ledger entries in CREATED state while the instance is already PROVISION_FAILED.
- Backend resources tagged as belonging to the broker with no matching instance.
- FAILED instances whose backend still retains databases, users, policies, or volumes.
- UNKNOWN resources left unverified for too long.

Reconciliation flow:

1. Fetch operations or resources due for inspection.
2. Query the backend using external IDs or tags.
3. Verify the owner and instance ID.
4. Compare actual state with the ledger.
5. If the resource still exists and needs reclamation, schedule a cleanup operation.
6. If the resource is already gone, update the ledger.
7. If ownership cannot be verified, raise an alert and require intervention.

Do not automatically delete every resource whose tag resembles the broker's name. The reconciler must verify the exact account, tenant, owner, and resource ID to avoid deleting resources outside managed scope.

## 10. Workflow Observability and Auditing

Partial provisioning and compensation should be tracked as a single workflow. Each log or trace should include these identifiers:

- instance_id.
- operation_id.
- step_key.
- resource_id or appropriately masked external resource ID.
- attempt number.
- provider/backend.
- before and after states.
- correlation ID or trace ID.

Do not log passwords, access tokens, connection strings, or full parameter payloads that may contain secrets. Descriptions returned to the platform should also omit internal provider details.

Useful metrics:

| Metric | Meaning |
|---|---|
| provision_started_total | Total provision requests |
| provision_failed_total | Number of failed provision requests |
| compensation_started_total | Number of workflows that started compensation |
| compensation_completed_total | Number of completed compensation workflows |
| cleanup_pending_resources | Number of resources awaiting reclamation |
| cleanup_retry_total | Total cleanup retry attempts |
| orphan_resource_detected_total | Number of orphan resources detected |
| provision_duration_seconds | Provisioning duration |
| compensation_duration_seconds | Cleanup duration |

Do not put instance IDs or resource IDs into high-cardinality metric labels. Use bounded-cardinality labels such as provider, step type, and result.

Auditing should record who or which platform initiated provisioning, which step failed, which resources were created and reclaimed, retry timestamps, and any operator intervention.

## 11. Testing Compensation

Do not test only successful provisioning. Actively fail each step to verify the broker leaves no unintended resources behind.

Suppose a workflow has three steps:

- A: create network policy.
- B: create database instance.
- C: create database user.

Test scenarios:

| Scenario | Expected outcome |
|---|---|
| A fails | No resources to compensate |
| B fails after A succeeds | Delete A |
| C fails after A and B succeed | Delete B then delete A |
| B times out, but backend created resource | Look up and record reference before compensation |
| Delete B times out, but backend deleted it | Reconcile and mark B reclaimed |
| Delete B returns 429 | Record cleanup pending and retry after backoff |
| Delete B returns 403 | Keep failed cleanup state, alert, and do not assume deleted |
| Broker restarts during compensation | Worker resumes from the resource ledger |
| Compensation message delivered twice | No erroneous deletion or duplicate side effects |
| Resource is shared | Do not delete shared resource |
| Cleanup fails for one independent resource | Still process other independent resources if safe |

### 11.1. Unit Test for Compensation Ordering

You can verify that compensating actions are invoked in reverse order:

~~~java
@Test
void compensatesCreatedResourcesInReverseOrder() {
    operationFixture.markCreated("network-policy", 1);
    operationFixture.markCreated("database", 2);
    operationFixture.markCreated("database-user", 3);

    compensationService.compensate("operation-123");

    InOrder order = inOrder(provisioner);
    order.verify(provisioner).delete("database-user");
    order.verify(provisioner).delete("database");
    order.verify(provisioner).delete("network-policy");
}
~~~

This is an illustrative example with mocks and assumed fixtures. Real tests must also verify resource ledger updates, operation state transitions, and behavior when a delete call throws an exception.

### 11.2. Integration Tests with a Simulated Backend

Use a fake backend or container/service test double to simulate:

- Create resource API succeeds, but response times out.
- Delete API returns 429 on the first few attempts.
- Delete API finishes, but response is lost.
- Backend forbids deletion because the resource is still referenced.
- Worker restarts after a step created a resource but before the ledger updated.

After the test, query the backend to confirm no exclusive resources from the failed instance remain, or any remaining resource is recorded as cleanup pending with a clear reason.

## 12. Common Design Mistakes

- **Returning an error and skipping cleanup:** backend resources become orphaned.
- **Not saving resource references after each step:** the broker does not know which resources to reclaim.
- **Cleaning up in creation order:** may delete parent resources before reclaiming dependencies.
- **Treating timeouts as definite failures:** easily creates duplicate resources or misses created ones.
- **Non-idempotent compensation:** retries can cause errors or duplicate side effects.
- **Deleting shared resources:** impacts other service instances.
- **Marking FAILED immediately when a provision step fails:** the operation ends while cleanup is still running.
- **Marking cleanup succeeded without verification:** broker and backend remain out of sync.
- **Infinite retries inside a thread:** exhausts workers and hides configuration errors.
- **No reconciliation:** orphan resources persist long after crashes or timeouts.
- **Writing secrets into the resource ledger or logs:** exposes credentials during incident handling.

## 13. Process for Designing Compensation in a Broker

When building a new provision workflow, design compensating actions alongside creation actions:

1. List all backend resources to be created.
2. Determine creation order and dependencies between resources.
3. For each step, define the external ID, owner, and how to relocate the resource after a timeout.
4. Define the compensating action and completion criteria.
5. Classify which resources are exclusive, shared, or borrowed.
6. Persist per-step progress into a resource ledger.
7. Design idempotency keys for both create and delete.
8. Specify retry, backoff, timeout, and dead-letter policies.
9. Map the workflow to OSB API operations.
10. Write tests for failures at every step, cleanup failures, and broker restarts.
11. Build reconciliation to detect orphan resources.
12. Create metrics, logs, and audits for operations.

A workflow should be considered complete only when backend state and broker state are consistent per policy. If provisioning fails and a resource cannot yet be reclaimed, the broker must retain the trail and continue cleanup; never conceal that state.

## Conclusion

When provisioning only partially succeeds, the service broker must reclaim already created resources to prevent orphaned costs, access privileges, and data. Sagas with compensating actions allow breaking the workflow into independent steps, persisting per-step progress, and running cleanup in reverse dependency order.

In Spring Cloud Service Broker, combine a resource ledger, durable operations, idempotent backend adapters, bounded retries, and reconciliation. With the OSB API, an operation reports succeeded only when the instance is ready; if provisioning fails, the broker must reflect the failed state and maintain internal cleanup state until resources are reclaimed or explicitly recorded for intervention. This design lets the broker recover from timeouts, restarts, and backend failures while preserving service instance lifecycle consistency.

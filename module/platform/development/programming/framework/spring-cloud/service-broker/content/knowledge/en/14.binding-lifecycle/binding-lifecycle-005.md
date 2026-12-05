# Synchronous or asynchronous binding deletion

## Objectives and context

A service binding creates a relationship between a service instance and a consumer, usually an application or workload that needs to use a resource. When a binding is created, the broker may provision a database user, access key, token, queue access permissions, route configuration, or mount details. When the consumer no longer needs the service, the platform calls unbind so the broker revokes the granted permissions.

Deleting a binding is a critical security operation. If the broker only deletes the binding record in its database without invalidating credentials on the backend, the application can still access the resource using the information it previously received. Conversely, if the broker deletes the entire service instance when only one binding needs to be deleted, other consumers using the instance can be disrupted.

This lesson belongs to the Binding Lifecycle chapter of the Spring Cloud Service Broker module. The content focuses on the unbind lifecycle, synchronous handling, and coordinating background cleanup when multiple steps are needed. One protocol point to understand clearly: the standard OSB API requires unbind operations to be handled synchronously. A broker may use a worker or queue for internal cleanup after access permissions have been invalidated, but must not assume the unbind endpoint has a 202 Accepted and last_operation mechanism like provision, update, or deprovision.

After this lesson, you will be able to:

- Understand the DELETE service binding request and the identifiers that must be verified.
- Distinguish unbind from deprovision.
- Design a secure workflow for revoking credentials and access permissions.
- Implement synchronous unbind in Spring Cloud Service Broker.
- Use a background worker for remaining cleanup without violating the OSB API contract.
- Handle repeated requests, timeouts, partial failures, and non-existent bindings.
- Test permission revocation and ensure other consumers are unaffected.

## 1. Unbind in the Open Service Broker API

The platform requests deletion of a binding via the endpoint:

~~~http
DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}?service_id={service_id}&plan_id={plan_id}
Authorization: Basic <broker-credentials>
X-Broker-API-Version: <supported-version>
~~~

Example:

~~~http
DELETE /v2/service_instances/instance-100/service_bindings/binding-app-200?service_id=service-postgresql&plan_id=plan-standard
Authorization: Basic <broker-credentials>
X-Broker-API-Version: <supported-version>
~~~

The request identifies the binding using three main identifiers:

| Component | Source | Role |
|---|---|---|
| instance_id | Path | Service instance being used by the consumer |
| binding_id | Path | Binding to be revoked |
| service_id | Query | Confirm the instance's service type |
| plan_id | Query | Confirm the plan referenced by the platform |
| Authorization | Header | Authenticate the platform calling the broker |
| X-Broker-API-Version | Header | OSB API version |

The broker must authenticate the platform, locate the binding within the appropriate instance and tenant scope, and verify `service_id` and `plan_id` against stored data. Only when these checks pass should permission revocation begin.

### 1.1. Unbind differs from deprovision

The two operations have different goals:

| Operation | Target | Outcome |
|---|---|---|
| Unbind | Relationship between a consumer and a service instance | Revoke the consumer's credentials or permissions |
| Deprovision | Service instance and managed resources | Revoke the instance's resources according to policy |

An instance can have multiple bindings. For example, a billing database may be used by billing-api, billing-worker, and reporting-job. When billing-api stops using it, the broker revokes only billing-api's binding. The database and remaining bindings must continue operating.

~~~mermaid
flowchart TD
    I[Service Instance: billing database]
    I --> B1[Binding: billing-api]
    I --> B2[Binding: billing-worker]
    I --> B3[Binding: reporting-job]
    B1 --> U[DELETE binding billing-api]
    U --> R[Revoke dedicated user and credentials]
    B2 --> KEEP1[Keep intact]
    B3 --> KEEP2[Keep intact]
    I --> DB[Database remains active]
~~~

Therefore, the unbind backend adapter must receive the binding ID or corresponding backend principal ID. Do not issue a command to delete the entire database simply because a single binding was deleted.

## 2. Synchronous and asynchronous boundaries in the OSB API

The OSB API supports asynchronous operations for certain service instance lifecycle actions, typically provision, update, and deprovision. These operations can use `accepts_incomplete=true`, return HTTP `202 Accepted`, and allow the platform to query the `last_operation` endpoint.

For unbind, the standard OSB API contract requires synchronous processing. The DELETE binding request does not use `accepts_incomplete` to initiate an asynchronous unbind operation, and there is no dedicated `last_operation` endpoint for bindings.

This does not prevent the broker from using queues or workers internally. Two layers must be distinguished:

- **Synchronous at the protocol level:** the DELETE endpoint returns success only when the unbind completion criteria have been met, specifically that credentials or access permissions can no longer be used.
- **Asynchronous internally:** after permissions have been disabled, the broker can enqueue auxiliary cleanup jobs—such as deleting metadata, releasing caches, or reclaiming secondary resources that no longer affect access.

Do not return HTTP 202 with an operation token for unbind and expect the platform to poll `last_operation` as it does for deprovision. That is not the standard OSB API asynchronous unbind flow.

### 2.1. Pattern A: fully synchronous revocation

This pattern fits when the backend can invalidate credentials and delete binding-specific resources within a short time.

Workflow:

1. Verify instance, binding, service, plan, and ownership.
2. Transition the binding to REVOKING.
3. Revoke the user, token, key, or ACL on the backend.
4. Confirm old credentials are no longer valid.
5. Delete the secret reference and necessary binding data.
6. Mark the binding UNBOUND or delete the record according to retention policy.
7. Return a successful response to the platform.

The endpoint completes only when the binding's access permissions have been revoked. If the backend does not respond or revocation fails, the broker must preserve state for safe retries.

### 2.2. Pattern B: synchronous invalidation, asynchronous auxiliary cleanup

Some backends involve multiple cleanup steps. For example, the broker can disable a database role immediately, whereas deleting audit artifacts, cache entries, or auxiliary resources takes longer.

You can proceed as follows:

1. Revoke or disable access permissions immediately during the unbind request.
2. Confirm old credentials no longer work.
3. Record the binding in the REVOKED or UNBOUND state.
4. Write a cleanup event to a transactional outbox in the same transaction.
5. Return a successful response for the OSB API.
6. A worker processes the remaining housekeeping tasks.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant API as Broker API
    participant DB as Broker Database
    participant BE as Access Backend
    participant Q as Outbox / Queue
    participant W as Cleanup Worker

    P->>API: DELETE service binding
    API->>DB: Verify binding and owner
    API->>BE: Disable credential / revoke grant
    BE-->>API: Access revoked
    API->>DB: Save UNBOUND + cleanup outbox
    API-->>P: 200 OK
    Q->>W: Cleanup event
    W->>BE: Delete metadata or auxiliary resources
    BE-->>W: Cleanup result
    W->>DB: Update cleanup state
~~~

In this pattern, the worker must never delay revoking access permissions. Jobs placed into the queue must be tasks that can safely run after the consumer has already lost access via the binding.

### 2.3. Pattern C: unable to disable permissions within the request

If the backend can only revoke credentials via a long-running workflow and credentials remain valid while waiting, the broker must not return success early. Because the standard OSB API does not provide asynchronous unbind, the broker should:

- Return an appropriate transient error if it cannot complete yet.
- Keep the binding in `REVOKE_PENDING` or `REVOKE_RETRY_WAIT`.
- Record an internal operation so a worker can retry if appropriate.
- Allow the platform to retry the same DELETE request.
- Ensure repeated requests do not grant extra permissions or accidentally delete another binding.

If the broker can disable credentials with a fast operation, such as disabling a user or revoking a token, perform that step synchronously first; longer cleanup can run in the background after access is blocked.

## 3. Data model and binding states

The broker needs to store enough information to know which permissions must be revoked. Do not store only `binding_id` and `instance_id` if the backend requires a principal ID or secret reference to revoke.

A binding record can contain:

| Field | Purpose |
|---|---|
| binding_id | ID supplied by the platform |
| instance_id | Service instance owning the binding |
| service_id | Selected service definition |
| plan_id | Plan referenced when creating the binding |
| platform_id | Platform registered with the broker |
| tenant_id | Tenant owning the instance |
| consumer_id | Application or workload using the binding |
| backend_principal_id | User, role, key, or principal on the backend |
| secret_ref | Reference to the issued secret |
| state | Binding lifecycle state |
| version | Version for controlling concurrent updates |
| created_at / revoked_at | Creation and revocation timestamps |

Do not store passwords or access tokens in plaintext in the binding table. Store secrets in a secret manager and keep `secret_ref` so the broker can retrieve the exact information needed for revocation.

### 3.1. State machine

A simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> BINDING
    BINDING --> BOUND
    BINDING --> FAILED
    BOUND --> REVOKING
    REVOKING --> UNBOUND
    REVOKING --> REVOKE_RETRY_WAIT
    REVOKE_RETRY_WAIT --> REVOKING
    UNBOUND --> [*]
~~~

Meanings:

- BINDING: the broker is creating permissions and credentials.
- BOUND: the consumer has been granted permission to use the instance.
- REVOKING: the broker is disabling permissions.
- REVOKE_RETRY_WAIT: the most recent revocation failed transiently, awaiting retry.
- UNBOUND: the binding's permissions have been revoked.

Auxiliary cleanup state can be stored separately. For example, the binding is already UNBOUND while the cleanup event is still PENDING. This state is valid if access permissions have already been disabled and the remaining work does not affect security or unbind correctness.

### 3.2. Do not delete the record too early

If the binding record is deleted before the backend revoke succeeds, the broker can lose the information needed to retry. A safe sequence:

- Read and lock the binding.
- Transition state to REVOKING.
- Call the backend to revoke.
- Confirm revocation.
- Delete the secret or mark the secret revoked.
- Persist UNBOUND state and audit record.
- Retain a tombstone or audit record per policy.

A tombstone helps recognize repeated DELETE requests and prevents an old binding ID from being mistaken for a new binding.

## 4. Verifying the request before revoking

Unbind also requires verifying identifiers and ownership. A request that is valid at the HTTP level can still reference the wrong binding or tenant.

Verification steps:

1. Authenticate the platform and check the API version.
2. Locate the service instance within the platform/tenant scope.
3. Locate the binding by `binding_id` and `instance_id`.
4. Compare `service_id` and `plan_id` against the stored record.
5. Verify that the consumer and tenant fall within the proper ownership scope.
6. Check the binding state.
7. Only then invoke the backend revoke.

Scoped query example:

~~~sql
SELECT binding_id,
       instance_id,
       service_id,
       plan_id,
       tenant_id,
       consumer_id,
       backend_principal_id,
       secret_ref,
       state,
       version
FROM service_binding
WHERE binding_id = :bindingId
  AND instance_id = :instanceId
  AND platform_id = :authenticatedPlatformId;
~~~

Do not look up a binding solely by `binding_id` and delete it. Binding the record to the instance and platform helps prevent IDOR and keeps one platform from affecting a binding belonging to another platform.

### 4.1. Checking service_id and plan_id

The service ID and plan ID in the query must match the data stored by the broker per the OSB API contract. Do not use values from the request to overwrite the binding record.

If the instance's plan was updated, the broker must maintain a consistent mapping between the binding and the instance. Some bindings are created under the plan at bind time; some policies may use the instance's current plan. Clearly define your broker's data model and validate against the contract sent by the platform. Do not accept an arbitrary plan ID merely because it belongs to the same service.

## 5. Revoking credentials and backend permissions

Credentials are the most sensitive part of a binding. Consumers may have copied credentials into environment variables, secret stores, or runtime configs. Deleting the secret inside the broker does not automatically invalidate already issued credentials.

Therefore, revocation must happen on the backend or at an access-control layer trusted by the backend.

Examples by backend type:

| Backend | Revocation action |
|---|---|
| PostgreSQL | Disable or drop the binding's dedicated role; terminate sessions if policy requires |
| Redis | Disable ACL user or revoke corresponding key |
| Kafka/RabbitMQ | Delete dedicated principal, credentials, or ACL |
| Object storage | Disable access key or delete policy attached to the binding |
| Kubernetes | Delete or invalidate dedicated credentials/Secret and RBAC |
| API service | Revoke token, client credentials, or grant |

If the backend uses one shared account for multiple bindings, the broker cannot delete that account when unbinding a single consumer. Create a dedicated principal per binding or have a per-consumer grant/revoke mechanism.

### 5.1. Revocation order

A common order:

1. Transition the binding to REVOKING to prevent re-issuance or conflicting operations.
2. Disable credentials or permissions on the backend.
3. Terminate sessions or connections if supported by the backend and required by policy.
4. Delete the secret or mark the secret revoked.
5. Delete ACLs, network rules, or metadata specific to the binding.
6. Persist audit record and transition the binding to UNBOUND.

Do not delete the secret before ensuring the backend no longer accepts the old credentials, unless another mechanism exists to locate and revoke the principal. Losing the backend principal identifier can prevent cleanup from ever completing.

## 6. Synchronous processing in Spring Cloud Service Broker

Spring Cloud Open Service Broker provides the `ServiceInstanceBindingService` abstraction for applications to handle the binding lifecycle. The implementation receives the unbind request and returns a response once synchronous processing is complete.

Illustrative example:

~~~java
@Service
public class BrokerBindingService
        implements ServiceInstanceBindingService {

    private final UnbindApplicationService unbindApplicationService;

    public BrokerBindingService(
            UnbindApplicationService unbindApplicationService) {
        this.unbindApplicationService = unbindApplicationService;
    }

    @Override
    public Mono<DeleteServiceInstanceBindingResponse>
    deleteServiceInstanceBinding(
            DeleteServiceInstanceBindingRequest request,
            String serviceInstanceId,
            String bindingId) {

        UnbindCommand command = new UnbindCommand(
                serviceInstanceId,
                bindingId,
                request.getServiceDefinitionId(),
                request.getPlanId()
        );

        return unbindApplicationService.unbind(command)
                .thenReturn(
                        DeleteServiceInstanceBindingResponse.builder().build()
                );
    }
}
~~~

This is an example in the reactive API style of Spring Cloud Open Service Broker. Method signatures, packages, and builders must match the dependency version your application uses. The application service must complete the mandatory revocation step before the `Mono` emits a successful response.

Do not call `block()` inside a reactive handler to wait on the backend. Use the appropriate reactive API or offload blocking I/O to a bounded scheduler with concurrency limits. Even when the implementation is reactive, the HTTP contract of unbind remains synchronous: a successful response is emitted only after access permissions have been disabled.

### 6.1. Application service

The application service can be broken into steps:

~~~java
public Mono<Void> unbind(UnbindCommand command) {
    return bindingRepository
            .findForUpdate(
                    command.instanceId(),
                    command.bindingId()
            )
            .switchIfEmpty(Mono.error(
                    new BindingNotFoundException()
            ))
            .flatMap(binding ->
                    identityValidator.validate(command, binding)
                            .then(bindingStateService.markRevoking(binding))
                            .then(backendAccessService.revoke(binding))
                            .then(secretService.markRevoked(binding.secretRef()))
                            .then(auditService.recordUnbound(binding))
                            .then(bindingRepository.markUnbound(binding.id()))
            );
}
~~~

This is pseudocode illustrating the processing sequence. In a real implementation, consider transaction boundaries and a reactive transaction manager. Do not hold a database lock while calling a slow backend if it can be replaced with a conditional state transition and a short lease.

### 6.2. Transactions and backend on separate systems

A database transaction cannot roll back a revocation already executed on the backend. Therefore, the broker must persist intermediate states:

- Write REVOKING before calling the backend.
- Invoke revoke with a stable identifier.
- If revoke succeeds, write UNBOUND.
- If the backend times out, check the principal or permission state before retrying.
- If the backend returns a transient error, save `REVOKE_RETRY_WAIT` and allow repeated requests or a worker to proceed.

Do not mark UNBOUND merely because the broker sent a revoke command. There must be evidence that the backend disabled permissions or that another access-blocking mechanism has been activated.

## 7. Background cleanup after access is revoked

When unbind involves multiple auxiliary tasks, the broker can write a cleanup event to an outbox after credentials have been invalidated. Background tasks can include:

- Deleting cache entries related to the binding.
- Deleting temporary metadata or artifacts.
- Reclaiming unused auxiliary resources.
- Updating inventory or billing records.
- Deleting a Kubernetes Secret after workloads have been updated.
- Emitting audit events to monitoring systems.

These tasks may be offloaded to a background worker only if delaying them neither leaves old credentials valid nor grants unintended access.

Example post-revoke transaction:

~~~java
@Transactional
public void completeUnbind(
        String bindingId,
        String operationId) {

    bindingRepository.markUnbound(bindingId);

    outboxRepository.save(
            OutboxEvent.bindingCleanupRequested(
                    bindingId,
                    operationId
            )
    );

    auditRepository.save(
            AuditEvent.bindingRevoked(bindingId)
    );
}
~~~

After the transaction commits, a publisher sends the cleanup event to a queue. The worker can retry without affecting the unbind outcome already returned to the platform.

### 7.1. Tracking internal cleanup

The broker can maintain a separate `cleanup_task` table:

| Field | Meaning |
|---|---|
| cleanup_id | Cleanup task ID |
| binding_id | Associated binding |
| state | PENDING, RUNNING, RETRY_WAIT, SUCCEEDED, FAILED |
| attempt | Number of attempts |
| next_attempt_at | Next retry timestamp |
| error_code | Standardized error |
| completed_at | Completion timestamp |

This is internal state, not an operation token for platform polling under the OSB API. The service instance's `last_operation` endpoint must not be used to simulate unbind state.

## 8. Idempotency and repeated DELETE requests

The platform may resend DELETE if a response is lost or the connection drops. The broker must handle repeated requests without causing dangerous errors.

Cases:

| Binding state | Repeated request | Behavior |
|---|---|---|
| BOUND | Valid DELETE | Start revoke |
| REVOKING | DELETE for same binding | Continue or return retryable result based on current state |
| REVOKE_RETRY_WAIT | DELETE for same binding | Retry revoke or keep retry schedule |
| UNBOUND | Repeated DELETE | Produce no side effects; respond per contract 200/410 code |
| Non-existent | DELETE | Return not found/gone per OSB API version |
| ID or owner mismatch | DELETE | Reject without calling backend |

Idempotency must be enforced at multiple layers:

- Unique key for `binding_id` within the instance scope.
- Stable backend principal ID.
- Revoke API capable of repeated calls or state lookup.
- Conditional state transition so only one request starts revocation.
- Tombstone or audit record to recognize terminated bindings.
- Repeated requests do not create unnecessary duplicate cleanup tasks.

If the backend returns "principal not found", the broker treats it as revocation complete only after verifying the right tenant, principal, and binding. Do not turn every 404 error into success if there is a risk of the wrong ID.

## 9. Error handling and timeouts

Unbind can encounter errors before, during, or after backend revocation.

| Scenario | Handling approach |
|---|---|
| Binding does not exist | Return response per OSB API contract |
| `service_id` or `plan_id` mismatch | Reject before calling backend |
| Caller lacks permission | Reject and record audit event |
| Backend timeout | Check principal state before retrying |
| Backend returns 429 | Respect Retry-After and retry within limits |
| Backend returns 5xx | Keep REVOKING/RETRY_WAIT and allow retry |
| Backend returns 401/403 | Stop blind retries, alert on credential/permission error |
| Revoke succeeds but secret deletion fails | Keep completed revoke state, retry secret cleanup |
| Auxiliary cleanup fails | Keep cleanup task pending; do not restore revoked permissions |

If backend revocation fails and credentials remain valid, the broker must not return success. It can return a transient error so the platform retries DELETE. If the broker continues retrying internally, ensure repeated requests and workers do not contend on the same binding.

If revocation succeeded but cleaning up the secret or auxiliary metadata fails, the broker can return success once unbind criteria are met, while keeping the cleanup task to process later.

## 10. Security and consumer isolation

Bindings typically contain specific credentials or access permissions. Therefore, unbind must ensure it does not affect other consumers and does not expose secret information.

Principles:

- Associate the binding with the authenticated instance, tenant, and consumer.
- Create a dedicated principal or credential per binding if supported by the backend.
- Do not use a client-supplied `binding_id` to delete a principal whose ownership has not been verified.
- Disable backend permissions before deleting the secret reference.
- Do not log credentials, access tokens, or connection strings.
- Audit actor, tenant, binding ID, operation, and outcome.
- Restrict the broker service account's permissions to only what is necessary.
- Check backend ownership tags before deleting resources if supported by the provider.

With Kubernetes, if credentials are stored in a Secret, deleting the Secret only stops new workloads from reading it from the API; pods or processes that already read the value may still hold the credentials in memory. Backend credentials must be revoked or rotated so the old values become invalid. Only then should the controller clean up the Secret and update workloads per policy.

## 11. Interaction with Cloud Foundry and Kubernetes

### 11.1. Cloud Foundry

Cloud Foundry calls the broker to create a binding, and when an app stops using a service, the platform calls unbind. The broker must revoke the authentication details or permissions issued for the application binding.

A typical flow:

1. The app is bound to the service instance.
2. The broker creates dedicated credentials or backend permissions for the app.
3. The platform supplies binding information to the app.
4. When a user unbinds, Cloud Controller calls DELETE service binding.
5. The broker disables the corresponding credentials or grants.
6. The broker returns the unbind result per contract.
7. The platform updates the app's binding state.

Do not deprovision a database simply because a single Cloud Foundry application is unbound. The service instance may still be used by other applications.

### 11.2. Kubernetes

Kubernetes can integrate with a service broker via a controller or adapter. The controller watches a resource representing the binding and calls the unbind endpoint when the resource is deleted or its spec changes.

A workflow using finalizers:

1. The controller detects that the binding resource is being deleted.
2. The finalizer retains the resource in the API server.
3. The controller calls DELETE binding on the broker.
4. The broker revokes permissions and returns the result synchronously.
5. The controller deletes the Secret or related resources per policy.
6. The controller removes the finalizer after completion.

If the broker returns a transient error, the controller keeps the finalizer and retries. Do not remove the finalizer before the binding has been revoked, otherwise Kubernetes could delete the object while backend credentials are still active.

~~~mermaid
flowchart LR
    U[Binding CR deleted] --> C[Controller]
    C --> F[Finalizer retains resource]
    F --> API[DELETE OSB Binding]
    API --> R[Broker revoke credentials]
    R --> OK[Unbind complete]
    OK --> S[Cleanup Secret / metadata]
    S --> D[Remove finalizer]
    D --> END[Resource deleted]
~~~

## 12. Testing synchronous unbind and background cleanup

A test suite must verify both protocol outcomes and backend permission states.

| Scenario | Expected outcome |
|---|---|
| Binding exists, credentials valid | Backend revoke succeeds and endpoint returns success |
| Binding does not exist | Response complies with OSB API; no side effects |
| Wrong `service_id` | Rejected before calling backend |
| Wrong `plan_id` | Rejected before calling backend |
| Binding belongs to another tenant | Revocation disallowed |
| Backend revoke times out after disabling credentials | Backend checked and state updated accurately |
| Backend revoke times out while credentials remain valid | Does not return success; preserves state for retry |
| Backend returns 429 | Retry with backoff or platform retry |
| Secret cleanup fails after revoke | Unbind completed; cleanup task continues |
| DELETE sent twice | No dangerous side effects or duplicate principals |
| One binding deleted | Other bindings and service instance keep operating |
| Cleanup worker restarted | Cleanup task recovered from database/outbox |
| Kubernetes controller restarted | Finalizer retains resource until unbind completes |

### 12.1. Unit test for revoking before completion

Example verifying that the service calls backend revoke before marking the binding UNBOUND:

~~~java
@Test
void revokesBackendAccessBeforeMarkingBindingUnbound() {
    bindingFixture.givenBound("instance-1", "binding-1");

    unbindService.unbind(command("instance-1", "binding-1"))
            .block();

    InOrder order = inOrder(backendAccessService, bindingRepository);
    order.verify(backendAccessService).revoke(any());
    order.verify(bindingRepository).markUnbound("binding-1");
}
~~~

This is an illustrative example. Actual tests should use reactive APIs or mocks appropriate to your implementation and verify that the OSB response is emitted only after the mandatory revocation step completes.

### 12.2. Testing non-interference with other bindings

Create two bindings pointing to the same instance, then unbind one binding. Verify:

- The canceled binding's principal is disabled.
- The remaining binding's principal still works.
- The service instance remains in the READY state.
- The backend database or shared resources were not deleted.
- Audit records the exact consumer and binding that were deleted.

## 13. Observability and auditing

Fields that should appear in logs or traces:

- `instance_id` and `binding_id`.
- `service_id` and `plan_id`.
- `platform_id` and `tenant_id`.
- `consumer_id` appropriately masked or encoded.
- `backend_principal_id` according to protection policy.
- binding state before and after.
- revoke and cleanup duration.
- cleanup task ID if applicable.
- correlation ID and request outcome.

Do not log the Authorization header, passwords, tokens, or connection strings. Descriptions sent to the platform should be concise and not leak backend details.

Useful metrics:

- Unbind request count by outcome.
- Credential revocation duration.
- Number of bindings in REVOKING or REVOKE_RETRY_WAIT.
- Number of pending cleanup tasks.
- Number of backend revoke retries.
- Number of requests rejected due to ownership or service/plan mismatch.
- Number of bindings detected still having a backend principal after being marked UNBOUND.

Alert when a binding stays in REVOKING too long, cleanup tasks exceed thresholds, or backend revocations fail repeatedly. These indicators help detect credentials that might still be valid after the platform requested binding deletion.

## 14. Common design mistakes

- **Deleting only the binding record:** backend credentials remain valid.
- **Deleting the entire service instance:** disrupts other consumers.
- **Returning success before revoking:** the platform believes access is gone while the consumer can still connect.
- **Simulating async unbind with 202:** does not follow the standard asynchronous operation contract of the OSB API.
- **Deleting the secret before revoking:** the broker can lose the data needed to disable the principal.
- **Not persisting REVOKING state:** repeated requests can spawn conflicting workflows.
- **Lacking idempotency:** retries can cause errors or delete the wrong principal.
- **Not separating mandatory from auxiliary cleanup:** slow auxiliary tasks unnecessarily prolong unbind, or critical cleanup is skipped.
- **Always treating backend 404 as success:** can mask a wrong tenant or wrong resource ID.
- **Removing the Kubernetes finalizer too early:** the object disappears while the backend binding remains active.
- **Not testing other consumers:** deleting one binding can affect the entire instance.

## 15. Safe unbind implementation sequence

When building a binding service, implement in this order:

1. Identify the binding data and backend principal to manage.
2. Save instance, service, plan, tenant, and consumer at bind time.
3. Design a state machine for BOUND, REVOKING, UNBOUND, and retries.
4. Verify caller, instance, binding, `service_id`, `plan_id`, and ownership.
5. Use conditional updates or locking so only one request performs revocation.
6. Disable credentials or backend permissions.
7. Confirm old credentials can no longer be used.
8. Delete the secret reference and finalize binding state.
9. Write audit and outbox events for auxiliary cleanup.
10. Return a synchronous response per the OSB API.
11. Use a worker to retry cleanup tasks that do not affect revoked access.
12. Test repeated requests, backend timeouts, tenant mismatches, and bindings sharing an instance.

If permissions cannot be disabled within the request, preserve state for retries and return an appropriate error. Never declare unbind successful while the consumer still retains access.

## Conclusion

Binding deletion revokes a single consumer's permissions for a service instance; it does not delete the service instance or shared resources. The broker must verify the binding, service, plan, and ownership, then disable credentials or grants on the backend before marking unbind complete.

The standard OSB API requires synchronous unbind. A broker can still use queues and workers for auxiliary cleanup after access permissions have been disabled, provided a success response is returned only once the security boundary has been reached. In Spring Cloud Service Broker, combine `ServiceInstanceBindingService`, an application service, an idempotent backend adapter, REVOKING/UNBOUND states, an outbox, and auditing to handle repeated requests, timeouts, and partial failures without affecting other consumers.

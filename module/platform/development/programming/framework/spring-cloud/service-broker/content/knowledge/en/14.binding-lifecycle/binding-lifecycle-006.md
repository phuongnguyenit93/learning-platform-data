# Non-existent bindings and response rules for repeated deletions

## Context

In the Open Service Broker API (OSB API), a service binding connects a service instance with an application or consumer that needs to use that resource. When the Platform sends an unbind request, the broker must revoke credentials, principals, tokens, mappings, or auxiliary resources created for the binding. After revocation succeeds, the binding no longer exists in the broker's business model.

The Platform may resend the same DELETE request due to a timeout, dropped connection, or retry from an internal queue. The broker may also receive a delete request after the binding was already deleted by an earlier call. Therefore, unbind handling must distinguish among:

- A binding that exists and is deleted by the current request.
- A binding that was deleted earlier or never existed.
- A binding currently being deleted asynchronously.
- A binding currently being processed by another operation and unable to be deleted yet.
- An undetermined outcome due to a provider or network error.

The OSB API clearly specifies responses for these cases. For DELETE binding, the broker returns 200 OK when the binding is deleted by the current request; returns 202 Accepted if the delete operation is still running; and returns 410 Gone if the binding does not exist. If a DELETE request is resent while the first asynchronous deletion has not completed, the broker must continue returning 202 Accepted with the corresponding operation. Once the binding has finished being deleted, a subsequent DELETE will receive 410 Gone.

The distinction between 200 and 410 matters to the Platform. Both indicate that an active binding no longer exists, but 200 confirms that the current request performed the deletion, whereas 410 confirms that the binding no longer existed when the broker processed the request.

## 1. HTTP contract of the unbind operation

The Platform requests binding revocation via the endpoint:

~~~http
DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}?service_id={service_id}&plan_id={plan_id}
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
~~~

Where:

- instance_id identifies the provisioned service instance.
- binding_id identifies the binding to revoke within that instance.
- service_id and plan_id are required query parameters under the unbind contract.
- accepts_incomplete=true may be sent if the Platform accepts asynchronous operations.

The binding ID must be looked up within the corresponding Platform and service instance scope. Do not search globally by binding_id alone and delete a record with the same ID belonging to another instance or tenant. The business lookup key typically consists of Platform ID, instance ID, and binding ID.

### Main response statuses

| HTTP status | Condition | Meaning to the Platform |
|---|---|---|
| 200 OK | Binding was deleted by the current request | Synchronous unbind completed |
| 202 Accepted | Unbind is in progress | Platform continues polling last_operation |
| 400 Bad Request | Malformed request or missing required data | Invalid request |
| 401 Unauthorized | Authentication failed | Check Platform credentials |
| 410 Gone | Binding does not exist | Platform can remove the binding from its managed state |
| 422 Unprocessable Entity | AsyncRequired or ConcurrencyError | Requires async acceptance or waiting for conflicting operation |
| 5xx | Broker/provider execution error | Platform must consider the operation not confirmed as succeeded |

When synchronous unbind succeeds, the response body under the OSB API is an empty JSON object:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{}
~~~

When the binding does not exist:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/json

{
  "error": "BindingDoesNotExist",
  "description": "The requested service binding does not exist."
}
~~~

BindingDoesNotExist is an illustrative error code chosen by the broker; the OSB API requires status 410 when a binding does not exist, though it does not mandate this exact error string. If an error body is returned, the error and description fields must conform to the OSB API error structure and not leak information about bindings belonging to another tenant.

## 2. Rules for repeated deletions

DELETE is idempotent at the resource-effect level: sending the same delete request multiple times must not produce multiple different deletion effects. However, the response status can differ depending on the binding's state at the time each request is processed.

### First deletion succeeds, subsequent call finds binding absent

Suppose binding bind-api exists:

1. Platform sends DELETE bind-api.
2. Broker revokes credentials and resources attached to the binding.
3. Broker verifies credentials are no longer valid and updates the binding to REVOKED/DELETED.
4. Broker returns 200 OK because the binding was deleted by the current request.
5. Platform or proxy resends the same DELETE after the first call completed.
6. Broker determines the binding no longer exists and returns 410 Gone.

A 410 response on the subsequent call does not mean the broker encountered an error. It indicates that the state requested by the Platform has already been reached: the binding no longer exists.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant DB as Binding Repository
    participant I as Provider

    P->>B: DELETE binding bind-api
    B->>DB: Find active binding
    DB-->>B: Binding exists
    B->>I: Revoke credential / delete principal
    I-->>B: Revocation succeeds
    B->>DB: Mark binding as deleted
    B-->>P: 200 OK {}
    Note over P,B: Platform resends DELETE after completion
    P->>B: DELETE binding bind-api
    B->>DB: Look up binding
    DB-->>B: Binding no longer exists
    B-->>P: 410 Gone
~~~

Do not return 200 for every repeated DELETE merely to make responses look uniform. The OSB API contract clearly distinguishes when the current request deleted the binding from when the binding does not exist; the Platform relies on 410 to synchronize the removed state out of its management database.

### First deletion is still running

If the broker handles unbind asynchronously and the first request returned 202 Accepted, the Platform may resend DELETE before the worker finishes. In that case, the OSB API requires the broker to keep returning 202 Accepted, not 200 OK.

The operation in the repeated response must match the operation returned for the initial request. This helps the Platform poll the exact running job and avoids creating a second operation for the same binding.

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "unbind-7f31a9"
}
~~~

If the Platform resends DELETE while this operation is still pending, the broker returns 202 again with the same operation ID:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "unbind-7f31a9"
}
~~~

After the operation completes, a new DELETE sees that the binding no longer exists and returns 410 Gone. Do not return 200 for a repeated request while the first operation is still running, because that leads the Platform to believe deletion is complete even though the provider might still hold credentials or principals.

### Decision matrix

| Broker state when receiving DELETE | Action | Response |
|---|---|---|
| ACTIVE, deleted immediately | Revoke and verify resources | 200 OK |
| ACTIVE, background processing needed and Platform accepts | Create operation and worker | 202 Accepted |
| REVOKING, same operation running | Return existing operation | 202 Accepted |
| REVOKED/DELETED, binding gone | Produce no new side effects | 410 Gone |
| Another operation active and unbind cannot be accepted | Do not modify state | 422 ConcurrencyError |
| Async required but request does not accept | Do not accept background work | 422 AsyncRequired |
| Provider/network outcome unknown | Reconcile or report temporary error | Appropriate 5xx |

## 3. Non-existent binding differs from provider error

A broker should not treat every failure to read a binding as meaning the binding has been deleted. The following causes must be distinguished:

- **No binding record:** the broker determines the binding does not exist within the Platform/instance scope.
- **Provider confirms principal already deleted:** the revocation step can be considered complete once the broker verifies all related resources are gone.
- **Provider timeout:** it is unknown whether the delete command was executed.
- **Provider returns permission error:** the broker lacks permission to revoke; the binding may still be active.
- **Broker database temporarily unreachable:** internal state cannot be determined.
- **Binding ID belongs to another instance:** the request is not permitted to delete that binding; do not disclose cross-tenant information.

Return 410 only when the broker has sufficient basis to determine the binding does not exist. If the provider times out or the state is unknown, do not infer that the resource has vanished. Preserve a state requiring reconciliation and return an appropriate error so the Platform continues tracking the binding.

### Distinguishing GET endpoints

The OSB API defines different contexts for statuses 404 and 410:

| Endpoint | Non-existent binding | Meaning |
|---|---|---|
| DELETE binding | 410 Gone | The binding to delete no longer exists |
| GET binding (if broker supports fetch) | 404 Not Found | Binding not found to read, or binding operation is still processing |
| GET binding last_operation | 404 Not Found | The binding requested for polling does not exist |
| GET binding last_operation for async delete | May return 410 Gone | Used only for asynchronous delete; Platform must treat it as deletion succeeded |

Do not substitute the status of GET fetch for the status of DELETE. Specifically, 404 on the retrieve endpoint does not carry the same contractual meaning as 410 on the unbind endpoint.

## 4. Deleting a binding while binding creation is running

There is a special scenario: the Platform sends DELETE while the broker is still creating the binding. For example, the provider has started creating a database role but the PUT response has not yet been returned, or a worker is issuing a token and saving the binding record.

The OSB API specifies that if a broker accepts a delete binding request while the binding is being created, the broker must stop the ongoing creation process and begin deleting the resources associated with that binding. The goal is to prevent a binding from appearing after the Platform has already requested its deletion.

The broker must:

1. Mark the binding or current operation as cancellation requested.
2. Prevent subsequent creation steps from continuing to issue credentials or resources.
3. Wait for or coordinate with the creation worker to determine what side effects occurred.
4. Revoke any principals, tokens, mappings, or secrets already created.
5. Verify the binding can no longer be used.
6. Finalize the deletion operation and save the terminal state.

If unbind is handled asynchronously, the binding's last_operation should reflect the delete request state, unless the broker returns a different operation ID per the contract. If cancelled synchronously while create is running, last_operation should reflect that the create request failed.

If the binding is being processed by another operation and the broker cannot accept unbind at that moment, the broker returns 422 with the ConcurrencyError error. This is a conflict condition, distinct from AsyncRequired:

| Error | Cause | Platform action |
|---|---|---|
| AsyncRequired | Broker can only unbind asynchronously, but request lacks accepts_incomplete=true | Resend request with accepts_incomplete=true if Platform supports it |
| ConcurrencyError | Binding is being processed by another operation and broker cannot accept unbind now | Wait for the current operation to finish, then retry |

Do not use ConcurrencyError to avoid cancelling an ongoing create if the broker has accepted the capability to halt creation and revoke resources per OSB API requirements.

## 5. Asynchronous unbind handling and polling

If revocation takes time, the Platform sends accepts_incomplete=true. The broker durably records the operation and returns 202 Accepted. The response may include an operation ID:

~~~http
DELETE /v2/service_instances/db-42/service_bindings/app-17?service_id=postgres&plan_id=standard&accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "unbind-7f31a9"
}
~~~

Platform polling endpoint:

~~~http
GET /v2/service_instances/db-42/service_bindings/app-17/last_operation?service_id=postgres&plan_id=standard&operation=unbind-7f31a9 HTTP/1.1
X-Broker-API-Version: 2.17
~~~

In-progress response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 5

{
  "state": "in progress",
  "description": "Revoking credentials for the service binding"
}
~~~

Terminal response:

~~~json
{
  "state": "succeeded",
  "description": "The service binding has been removed"
}
~~~

The binding's last_operation may return 410 Gone for an asynchronous delete operation. On this polling endpoint, 410 is appropriate only for async delete; the Platform must treat that response as success and remove the binding from its management database. Do not return 410 when polling a create binding operation, as the Platform might misinterpret that the binding was deleted.

Distinction:

- DELETE returns 410: the binding did not exist at the time the delete request was received.
- GET last_operation returns 410: the broker uses a completion signal dedicated to async delete; the Platform must consider the deletion successful.
- GET last_operation returns 200 with state succeeded: the operation completed and the Platform stops polling.
- GET last_operation returns 200 with state in progress: the Platform continues polling per policy.
- GET last_operation returns 200 with state failed: the Platform stops polling and may require orphan mitigation.

If the broker returns an operation ID in the 202 response, the Platform must pass that exact operation back in the query parameter of last_operation. If the broker does not return an operation ID, only one async operation is supported at a time for the binding per OSB API rules. Returning a stable ID therefore usually makes retry and polling management clearer.

## 6. Binding state and tombstone design

To handle repeated requests, the broker must durably persist the binding lifecycle. Do not immediately delete every trace from the database once the provider revokes credentials, because the Platform may resend DELETE or poll the operation afterward.

Reference model:

~~~text
ServiceBinding
  platformId
  instanceId
  bindingId
  providerPrincipalId
  secretReference
  state
  currentOperationId
  requestFingerprint
  createdAt
  revocationStartedAt
  revokedAt
  lastErrorCode

BindingOperation
  operationId
  platformId
  instanceId
  bindingId
  operationType
  state
  phase
  providerRequestId
  retryCount
  createdAt
  completedAt
~~~

Possible states include:

| State | Meaning |
|---|---|
| CREATING | Creating principal or credentials |
| ACTIVE | Binding is ready for use |
| REVOKING | Revoking resources |
| REVOKED | Credentials and binding resources have been revoked |
| FAILED | Unrecovered error encountered |
| RECONCILING | Reconciling broker state with provider |

A tombstone is a minimal record for a deleted binding. It retains the binding ID, Platform/instance scope, deletion timestamp, and last operation for an appropriate retention period. Tombstones help:

- Distinguish a deleted binding from a record that was never created.
- Recognize repeated DELETE requests.
- Return consistent state to polling after the provider resource is gone.
- Prevent an old worker from recreating the binding after a delete request has been accepted.
- Support auditing and incident investigation.

Tombstones must not retain revoked secrets. The secret reference can be deleted or disabled once mandatory audit/retention steps finish. Tombstone retention must be long enough to handle retries and late polling, while bounded to avoid unbounded data growth.

## 7. Idempotency and concurrency handling

Unbind idempotency is not just checking whether a record exists. The broker must ensure concurrent requests or multiple retrying workers do not simultaneously revoke, delete, or write conflicting states.

### Business key

The unique key should include:

- Platform ID.
- Service instance ID.
- Binding ID.

A unique constraint in the database prevents two duplicate binding records within the same scope. Every read, revoke, and state write must use this same key.

### State-based rules

~~~text
unbind(platform, instance, binding):
    record = findByCompositeKey(platform, instance, binding)

    if record is absent:
        reconcile any provider resource tagged for this binding
        if provider outcome is unknown:
            return RETRYABLE_ERROR
        return GONE

    if record.state == REVOKED:
        return GONE

    if record.state == REVOKING:
        return ACCEPTED(existingOperationId)

    if record has incompatible active operation:
        return CONCURRENCY_ERROR

    reserve revocation with compare-and-set
    revoke provider credentials and resources
    verify access is no longer possible
    mark REVOKED and write tombstone
    return OK
~~~

This pseudocode illustrates policy; a real implementation must explicitly handle the provider timeout and unknown-outcome branches. Never transition to REVOKED merely because a worker sent a request to the provider.

### Compare-and-set and leases

When multiple broker replicas receive the same DELETE, only one replica should earn the right to transition the binding from ACTIVE to REVOKING. You can use optimistic locking with a version column, row-level locking, or a conditional update:

~~~sql
UPDATE service_binding
SET state = 'REVOKING',
    version = version + 1
WHERE platform_id = :platform_id
  AND instance_id = :instance_id
  AND binding_id = :binding_id
  AND state = 'ACTIVE'
  AND version = :expected_version;
~~~

If the updated row count is 0, the replica must re-read the state. The binding may already be deleted, being processed by another replica, or moved to another operation. Never call the provider before winning the right to process.

If using a distributed lock with a lease, include a fencing token or generation so an old worker cannot overwrite state after its lease expires and a new worker takes over.

## 8. Safely revoking provider resources

A binding can create multiple resources: database login, role, token, secret, network rule, service account, or gateway mapping. Unbind must revoke all resources the broker created for the binding.

A possible order is:

1. Mark the binding REVOKING to prevent further provisioning or usage.
2. Disable credentials/tokens to block new connections.
3. Revoke mappings, roles, users, or service accounts.
4. Terminate active sessions if required by the provider.
5. Delete network rules or dependent resources.
6. Verify credentials are no longer accepted.
7. Delete secret material or disable the secret reference.
8. Write the tombstone and finish the operation.

Exact ordering depends on the provider. With databases, you may need to revoke login first, terminate sessions, transfer object ownership, and then drop the role. With Kubernetes, you may delete Secrets, RoleBindings, ServiceAccounts, or custom resources according to dependencies. With a gateway, you may revoke token mappings before revoking the backend identity.

### Provider returns "not found"

If the provider returns 404/NotFound for the principal the broker intends to delete, the broker can treat that deletion step as having reached the desired state after verifying the exact resource identity. This is the idempotency of the cleanup step: deleting a principal that no longer exists should not produce a permanent error.

However, do not treat every 404 error from the provider as success. Verify:

- The right provider account/cluster/project.
- The right resource tag attached to Platform, instance, and binding.
- No other principal with the same name belongs to another binding.
- No secondary credentials or tokens remain valid.

### Provider timeout

If the delete request times out, the broker does not know whether the provider deleted the principal. Keep REVOKING or transition to RECONCILING, then query provider state. If the principal is gone, finalize the tombstone. If it still exists, retry the delete operation per idempotency policy. If the state cannot be determined, do not return 410 merely to end retries.

## 9. Non-existent bindings and security boundaries

A broker typically serves multiple Platforms and tenants. A binding ID may collide between two different Platforms or two different instances. Therefore, a 410 response must be based on a lookup in the proper scope.

Principles:

- Authenticate the caller before looking up the binding.
- Check Platform/tenant scope and permissions to operate on the instance.
- Use the composite key when looking up the binding.
- Do not return information about principals, usernames, or consumers belonging to another binding.
- Do not delete resources based solely on a request-supplied binding ID without verifying the owner tag.
- Do not include secrets or raw provider responses in error descriptions.
- Audit request identity, appropriately masked binding ID, operation ID, and revocation outcome.

If the caller is authenticated but the binding does not exist within the permitted scope, return 410 per the unbind contract without disclosing whether a binding with the same ID exists in another tenant.

## 10. Integrating with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for the binding lifecycle. The application implements the service handling delete binding, receives the request model, and orchestrates the application service. Exact method names, exceptions, and response types must be verified against the dependency version in use.

Recommended layering:

| Component | Responsibility |
|---|---|
| OSB binding service | Receives delete requests and passes data to use cases |
| Binding application service | Checks binding state, owner, and active operations |
| Revocation policy | Chooses revocation order and handles retries |
| Binding repository | Stores state, version, and tombstones |
| Operation repository/outbox | Durably persists asynchronous progress |
| Provider adapter | Revokes credentials, principals, and auxiliary resources |
| Last operation service | Returns unbind progress to the Platform |

Pseudocode example:

~~~java
DeleteBindingResult unbind(UnbindCommand command) {
    var binding = repository.find(
            command.platformId(),
            command.instanceId(),
            command.bindingId());

    if (binding == null) {
        providerAdapter.reconcileByBindingTag(command);
        if (providerAdapter.hasUnknownOutcome(command)) {
            throw new RetryableProviderException();
        }
        return DeleteBindingResult.gone();
    }

    if (binding.isRevoked()) {
        return DeleteBindingResult.gone();
    }

    if (binding.isRevoking() && binding.currentOperationId() != null) {
        return DeleteBindingResult.accepted(
                binding.currentOperationId());
    }

    if (binding.isRevoking() || binding.hasIncompatibleOperation()) {
        throw new ConcurrencyErrorException();
    }

    var reservation = repository.reserveRevocation(binding.id());
    if (!reservation.acquired()) {
        return resolveCurrentState(command);
    }

    if (revocationPolicy.requiresAsync(binding)) {
        if (!command.acceptsIncomplete()) {
            repository.releaseReservation(reservation);
            throw new AsyncRequiredException();
        }

        var operation = operationService.enqueueUnbind(binding);
        return DeleteBindingResult.accepted(operation.id());
    }

    providerAdapter.revoke(binding.providerPrincipalId());
    providerAdapter.verifyRevoked(binding);
    repository.markRevoked(binding.id());
    return DeleteBindingResult.deleted();
}
~~~

This is pseudocode illustrating business decisions, not exact Spring Cloud Open Service Broker API signatures. Reserving revocation and checking accepts_incomplete must be organized in a transaction to prevent two requests from creating operations concurrently. If async is not accepted, roll back the reservation and leave no outbox event or side effects.

### Error mapping

- Binding does not exist: map to HTTP 410 Gone per the unbind contract.
- Previously deleted: still a non-existent binding, return 410.
- Same operation running: return 202 and the same operation ID.
- Only async supported but request does not accept: 422 with error AsyncRequired.
- Another operation prevents unbind: 422 with error ConcurrencyError.
- Provider timeout or unknown error: return an appropriate execution error and preserve state for reconciliation.

Do not create a custom controller duplicating endpoints already registered by the framework. Use the exception mapping or response handling supported by your framework version so status codes and JSON error bodies conform to the OSB API.

## 11. Testing repeated deletion scenarios

Tests must cover status codes, operation IDs, database state, and provider resources. Checking only the HTTP response is insufficient.

| Test case | Expected outcome |
|---|---|
| Delete ACTIVE binding, provider succeeds | 200 OK, body {} and binding marked REVOKED |
| Delete non-existent binding | 410 Gone |
| Second DELETE after synchronous deletion completes | 410 Gone, provider not called again |
| Repeated DELETE while async unbind is running | 202 Accepted with the same operation ID |
| DELETE after async unbind completes | 410 Gone |
| Async unbind without accepts_incomplete=true | 422 AsyncRequired, no operation or side effects created |
| Binding has an incompatible active operation | 422 ConcurrencyError |
| Provider returns NotFound for verified principal | Cleanup step considered complete |
| Provider times out after revoke command | Preserve unknown state and reconcile |
| Broker restarts while REVOKING | Worker resumes from operation/checkpoint |
| Two replicas receive DELETE concurrently | Only one replica wins reservation and executes cleanup |
| Duplicate binding ID across two tenants | Only the binding in the proper scope is affected |
| GET last_operation for async delete returns 410 | Platform treats as success and removes binding |
| GET last_operation for create returns 410 | Not treated as success signal; handle per contract |
| Unbind while create is running | Create is halted and created resources are revoked |

### Testing against deleting the wrong binding

Create two bindings with the same binding ID but different Platform or instance scopes. Send DELETE for one binding and confirm:

1. Only the principal with the matching owner tag is revoked.
2. The remaining binding continues operating.
3. The response discloses no data from the remaining binding.
4. The tombstone is written under the exact composite key.

### Testing provider timeouts

Simulate the provider executing revocation while the response is lost. When the worker retries, the adapter must read provider state, detect that the principal is gone, and finish cleanup without creating a new principal or reporting a false error. Also test the case where the provider has not yet revoked so the worker continues retrying.

## 12. Observability and operations

Metrics and logs should help operations teams distinguish deleted bindings, pending bindings, and stuck bindings:

- Count of DELETE requests by status 200, 202, 410, 422, and 5xx.
- Count of unbind operations in REVOKING or RECONCILING.
- Duration from receiving DELETE until confirming credentials are revoked.
- Number of provider retries and orphaned principals detected.
- Number of binding tombstones retained under retention policy.
- Failure rate of unbind operations by provider/plan.

Structured logs should include request ID, operation ID, Platform scope, instance ID, properly protected binding ID, provider resource reference, and before/after state. Do not log passwords, tokens, credentials, or full binding responses.

If a binding stays in REVOKING too long, the system must alert and run reconciliation. Do not automatically delete tombstones or mark REVOKED merely to reduce pending operations; you must verify the provider no longer permits access.

## 13. Implementation checklist

- [ ] DELETE binding uses the correct endpoint and requires service_id/plan_id.
- [ ] Binding lookup is scoped by Platform, instance, and binding ID.
- [ ] 200 is returned only when the current request deleted the binding.
- [ ] 410 is returned when the binding does not exist, including repeated DELETE after deletion completes.
- [ ] Repeated DELETE while an async operation is running returns 202 with the same operation ID.
- [ ] 422 AsyncRequired is used when async is required but the request does not accept it.
- [ ] 422 ConcurrencyError is used when another operation blocks unbind.
- [ ] Do not confuse 410 on DELETE with 404 on GET binding or GET last_operation.
- [ ] 410 on last_operation is used only for async delete and the Platform must treat it as success.
- [ ] Unbind during create is coordinated to halt creation and revoke resources if accepted by the broker.
- [ ] Provider timeouts are handled via reconciliation, not by inferring the binding vanished.
- [ ] Binding state, operations, and tombstones are durably persisted.
- [ ] Compare-and-set/locking prevents two replicas from revoking the same binding concurrently.
- [ ] Secrets and credentials are invalidated and unusable after reporting success.
- [ ] Integration tests exist for 200, 202, 410, 422, and retry scenarios.

## Conclusion

During unbind, the broker must accurately reflect the binding's state at the time the request is processed. If the current request deletes the binding successfully, return 200 OK; if the binding no longer exists, return 410 Gone; if the operation is still running, return 202 Accepted and keep the same operation ID on repeated DELETEs. After async delete finishes, the Platform can poll last_operation and receive 200 with a terminal state or 410 Gone under the polling endpoint's specific rules. Designing binding states, tombstones, idempotency, and reconciliation enables the broker to handle retries safely, revoke credentials in the right scope, and keep state consistent across the Platform, Spring Cloud, and the provider.

## References

- [Open Service Broker API specification — Unbinding](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#unbinding)
- [Open Service Broker API specification — Polling Last Operation for Service Bindings](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#polling-last-operation-for-service-bindings)

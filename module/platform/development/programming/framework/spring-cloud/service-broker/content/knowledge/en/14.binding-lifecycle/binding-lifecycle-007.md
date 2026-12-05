# Ordering binding deletion, instance deletion, and handling concurrent operations

A service instance can be used by multiple applications through service bindings. Therefore, revoking an instance is not simply calling a command to delete a database or volume. The broker must ensure all related bindings have been revoked first, each consumer's credentials are no longer valid, and no new bind request slips in while the instance is being deleted.

In the Open Service Broker API (OSB API), this lifecycle has a clear order: the platform deletes each binding via unbind, and only then deprovisions the service instance. The broker must still enforce that order itself because requests can arrive concurrently, be retried, or pass through multiple broker replicas. With the SPRING_CLOUD_SERVICE_BROKER module, bindings and instances must be managed as two connected parts of the same lifecycle, using a state store and synchronization mechanisms to prevent race conditions.

## 1. Relationship between service instance and service binding

A service instance represents a provisioned service resource, such as a PostgreSQL database. A service binding represents a consumer's access permissions—usually an application's—to that instance. An instance can have multiple bindings:

    ServiceInstance: postgres-instance-123
      ├── Binding: orders-api
      ├── Binding: reporting-worker
      └── Binding: billing-service

Each binding may own its own database user, token, secret, or policy. Thus, when deleting one binding, the broker revokes only that consumer's permissions. Only when deleting the instance does the broker revoke the underlying resource shared by all bindings.

| Object | Lifecycle | Typical resources |
|---|---|---|
| Service instance | Provision, update, deprovision | Database, cache, volume, cluster, endpoint |
| Service binding | Bind, unbind | Database user, access token, secret, role, grant |

Do not confuse deleting a binding record with revoking access permissions. If the broker deletes the record while the database user or token remains active, the consumer can still access the resource. Conversely, do not delete the database while valid consumers are still using it.

## 2. Lifecycle order according to OSB

The normal revocation flow consists of two phases:

1. The platform calls unbind for each binding attached to the instance.
2. After all bindings have been revoked, the platform calls deprovision for the instance.

An unbind request typically looks like:

    DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}
        ?service_id={service_id}&plan_id={plan_id}

After the broker confirms a binding has been revoked, the platform can proceed with the next binding. When no bindings remain, the platform sends:

    DELETE /v2/service_instances/{instance_id}
        ?service_id={service_id}&plan_id={plan_id}

According to OSB deprovision semantics, the broker must reject deprovisioning while the service instance still has bindings, responding with 422 Unprocessable Entity. This protects consumers from sudden service loss when the platform has not yet revoked bindings.

General sequence:

    Platform
      -> Broker: DELETE binding-A
      <- Broker: 200 OK
      -> Broker: DELETE binding-B
      <- Broker: 200 OK
      -> Broker: DELETE binding-C
      <- Broker: 200 OK
      -> Broker: DELETE service instance
      <- Broker: 200 OK or 202 Accepted

If the platform calls deprovision while bindings still exist, the broker checks the state store and returns the appropriate error; it does not start deleting the instance. Once the bindings have been unbound successfully, the platform can resend deprovision.

## 3. Binding states and conditions to allow instance deletion

The broker should explicitly represent binding states rather than having only an exists flag. For example:

| Binding state | Meaning | Blocks deprovision? |
|---|---|---:|
| CREATING | Creating principal/credentials | Yes |
| BOUND | Binding is active | Yes |
| UNBINDING | Revoking access permissions | Yes |
| UNBIND_FAILED | Complete revocation not yet confirmed | Yes |
| UNBOUND | Access permissions confirmed revoked | No |
| FAILED_CLEANED | Binding creation failed and temporary resources cleaned up | No |

A crucial condition is that a binding is considered finished only when the broker has evidence that cleanup completed. If an unbind operation times out, the broker must not automatically mark it UNBOUND merely because the request to the backend timed out. Credentials might still remain valid.

Deprovision may start only when no bindings remain in CREATING, BOUND, UNBINDING, or UNBIND_FAILED. Depending on the model, the broker can use a dedicated set of terminal states to query the count of still-active bindings. Do not merely count binding records that have not been physically deleted, because UNBOUND records may be retained for auditing or handling repeated requests.

## 4. State machine of a service instance

An instance also needs lifecycle control states:

    ACTIVE
      -> DEPROVISION_REQUESTED
      -> DEPROVISIONING
      -> DEPROVISIONED

Once deprovision begins, the state no longer allows creating new bindings. If bindings exist, the request is rejected and the instance stays ACTIVE so the platform can perform unbinds.

| Instance state | Allow new bind? | Allow unbind? | Allow deprovision? |
|---|---:|---:|---:|
| PROVISIONING | No | No | Per current operation/provision rules |
| ACTIVE | Yes | Yes | Only when no bindings remain |
| UPDATING | Per policy; typically blocks concurrent lifecycle changes | Per policy, must preserve safety | No |
| DEPROVISION_REQUESTED | No | Yes, to finish remaining bindings if policy allows | Waiting to re-check conditions |
| DEPROVISIONING | No | No new bindings accepted; remaining bindings must follow recovery policy | Deprovision operation already exists |
| DEPROVISIONED | No | Old bindings must already be terminal | Return result per instance-gone semantics |

A simple and safe approach is allowing ACTIVE to transition to DEPROVISIONING only when a transaction verifies no active bindings remain. Once the transition succeeds, every new bind request must be rejected. That way, the broker avoids deleting an instance while simultaneously creating new credentials for an application.

## 5. Race condition between bind and deprovision

A dangerous scenario:

1. A bind request reads the instance as ACTIVE.
2. A deprovision request also reads the instance as ACTIVE and sees no bindings yet.
3. Deprovision starts deleting the database.
4. Bind creates a database user successfully and returns credentials.
5. The application receives credentials, but the database has already been deleted or is being deleted.

Checking state with a plain SELECT cannot prevent this race. Both bind and deprovision must synchronize on the same instance record or the same logical locking mechanism.

Decision rules:

- If bind wins the write first, the binding transitions to CREATING/BOUND, and deprovision must see that binding and reject with 422.
- If deprovision wins the transition of the instance to DEPROVISIONING first, bind must see the new state and be rejected.
- No ordering permits both operations to be accepted as if they were independent.

Contention diagram:

    Bind request                  Deprovision request
         |                                |
         v                                v
    Lock instance                  Lock instance
         |                                |
    Check ACTIVE                   Check ACTIVE
         |                                |
    Insert CREATING binding        Count active bindings
         |                                |
    Commit                         If count > 0: reject 422
         |                                |
    Create credentials             Do not delete instance
         |
    Mark BOUND

If deprovision acquires the lock first and commits DEPROVISIONING, the subsequent bind request will fail the state check. Actual ordering depends on which transaction acquires the lock first; the mandatory requirement is that both flows follow one synchronization protocol.

## 6. Instance-level locking and transactions

One option is locking the instance row in the database at the start of bind, unbind, or deprovision. Every lifecycle operation first locks the same parent record before reading or updating child bindings.

Pseudocode example:

    @Transactional
    public BindReservation reserveBinding(
            String instanceId,
            String bindingId) {

        ServiceInstance instance =
                instanceRepository.findByIdForUpdate(instanceId)
                        .orElseThrow(InstanceNotFoundException::new);

        if (instance.status() != InstanceStatus.ACTIVE) {
            throw new InstanceNotBindableException();
        }

        return bindingRepository.insertCreating(
                instanceId, bindingId);
    }

The deprovision method locks the same instance row:

    @Transactional
    public DeprovisionReservation reserveDeprovision(
            String instanceId) {

        ServiceInstance instance =
                instanceRepository.findByIdForUpdate(instanceId)
                        .orElseThrow(InstanceNotFoundException::new);

        if (instance.status() == InstanceStatus.DEPROVISIONING) {
            return operationRepository
                    .findActiveDeprovision(instanceId)
                    .map(DeprovisionReservation::existing)
                    .orElseThrow(OperationStateException::new);
        }

        if (instance.status() != InstanceStatus.ACTIVE) {
            throw new InvalidInstanceStateException();
        }

        if (bindingRepository.existsBlockingDeprovision(instanceId)) {
            throw new BindingsExistException();
        }

        instance.markDeprovisioning();
        DeprovisionOperation operation =
                operationRepository.create(instanceId);
        outboxRepository.append(operation.toEvent());

        return DeprovisionReservation.created(operation);
    }

This pseudocode shows transaction boundaries. The repository methods and enums are illustrative application-defined models. Do not keep a database transaction open while calling a database server, Kubernetes API, or secret manager. The transaction should only lock and persist durable state; remote calls run after commit.

If using optimistic locking instead of SELECT FOR UPDATE, update the instance with a version condition, e.g., UPDATE ... WHERE id = ? AND version = ?. Only one transaction can increment the version successfully. The losing request must re-read state and decide whether to return a binding conflict, 422 due to remaining bindings, or an existing operation result.

## 7. Safe unbind processing sequence

Unbind usually must complete synchronously under the OSB binding contract; do not assume accepts_incomplete and last operation can be used like deprovision. If the backend takes a long time, the broker should optimize revocation, apply controlled timeouts, and return an appropriate error when completion cannot yet be confirmed.

An unbind flow:

1. Authenticate the caller and look up the binding by instance ID + binding ID.
2. Lock the instance under the shared lifecycle locking protocol.
3. Confirm the instance/binding belong to the caller's scope and the binding has no conflicts.
4. If the binding is already UNBOUND, handle the repeated request per OSB semantics.
5. Transition the binding to UNBINDING and commit state.
6. Revoke the principal, token, grant, or credentials on the backend.
7. Delete or mark the secret reference revoked.
8. Update the binding to UNBOUND and record an audit event.

While the binding is in UNBINDING, it still counts as a binding blocking deprovision. Only after the backend confirms permissions have been revoked does the broker transition to UNBOUND. If revocation fails or times out, preserve the non-terminal state so the platform can retry and deprovision remains blocked.

Do not delete the binding record immediately upon receiving DELETE. The record needs to exist long enough to handle retries, verify outcomes, and prevent a new bind request from reusing the same binding ID in a confusing way.

## 8. Race condition between unbind and deprovision

Platforms usually serialize unbind then deprovision, but the broker should not rely entirely on that ordering. Two requests may arrive almost simultaneously, or a deprovision request may be resent before unbind finishes.

Cases:

| Transaction order | Outcome |
|---|---|
| Unbind transitions binding to UNBINDING first | Deprovision sees non-terminal binding and returns 422 |
| Unbind completes, transitions binding to UNBOUND first | Deprovision can proceed if no other bindings remain |
| Deprovision checks before unbind starts | If binding is still BOUND, returns 422; unbind proceeds |
| Deprovision transitions instance to DEPROVISIONING first | Unbind of any remaining binding must follow recovery policy; do not delete instance until bindings are revoked |

The design should avoid a situation where the instance transitioned to DEPROVISIONING while an active binding still exists. Therefore, the "no bindings remain" condition must be checked in the same transaction as transitioning the instance state, under the same instance lock.

If deprovision is rejected because bindings remain, there is no need to keep the instance in DEPROVISION_REQUESTED indefinitely unless the product has a dedicated workflow. The broker can return 422 and let the platform orchestrate unbinding. If an internal revocation-requested state exists, that state must still allow unbind to complete and must not block the platform from performing the required step.

## 9. Asynchronous deprovision after bindings are gone

Deprovision can take time because it must delete databases, volumes, snapshots, and network resources. Once no bindings remain, if the request permits asynchronous operations, the broker can:

1. Lock the instance and re-verify no blocking bindings remain.
2. Transition the instance to DEPROVISIONING.
3. Create the operation and outbox event in the same transaction.
4. Return 202 Accepted with an operation key per OSB.
5. Worker executes cleanup and updates the operation.
6. When cleanup completes, mark the instance DEPROVISIONED and save a tombstone.

From the moment the instance transitions to DEPROVISIONING, new binds must be rejected. If a bind request placed a CREATING reservation earlier, that reservation must be counted as an existing binding and cause deprovision to be rejected. If deprovision wins the lock first, bind will fail to create a reservation.

If the platform does not accept async, the broker must complete synchronously or return an error per OSB/framework rules. Do not return 202 without a durable operation and a worker capable of resuming after restart.

## 10. Idempotency and repeated requests per operation

Bind, unbind, and deprovision have different repeat rules:

| Operation | Repeated request | Desired behavior |
|---|---|---|
| Bind | Same instance ID and binding ID, same consumer | Do not create duplicate principal/secret; return existing binding result per contract |
| Bind | Binding ID already belongs to another instance or consumer | Reject conflict |
| Unbind | Binding already UNBOUND or no longer exists | Return result matching unbind semantics, commonly 410 Gone when binding does not exist |
| Deprovision | Instance still has bindings | Reject 422, do not start deletion |
| Deprovision | Operation already running | Do not create parallel deletion operation; return current operation state if appropriate |
| Deprovision | Instance already deprovisioned | Return gone result per OSB semantics, commonly 410 Gone |

Idempotency must be persisted durably. Do not use an in-memory Set in the broker to remember processed binding IDs, because multiple replicas or restarts will lose that information. Use unique constraints, operation records, binding state, and resource ownership metadata.

## 11. Partially failed binding states

A bind request may create a database user successfully but fail when saving the secret or response. An unbind request may revoke a token successfully but time out before updating the binding record. These are states that cannot be solved by deleting the record immediately.

Save checkpoints or enough state to reconcile:

| Scenario | State to save | Recovery approach |
|---|---|---|
| Bind created principal successfully, secret reference not saved | CREATING or BIND_FAILED_NEEDS_RECONCILE | Look up principal by ownership metadata; finish saving or revoke partial creation |
| Bind failed before creating resources | FAILED_CLEANED after confirming no resources exist | Allow retry per policy |
| Unbind revoked successfully, DB not updated | UNBINDING | Retry checking principal is absent, then transition to UNBOUND |
| Unbind backend timeout | UNBINDING/UNBIND_RETRYABLE | Query backend before resending revoke |
| Deprovision sees binding UNBINDING | Instance stays ACTIVE; deprovision returns 422 | Wait for unbind to complete, then retry |

Workers/reconcilers must use the same idempotency key or binding ownership ID so they do not create additional principals during recovery. While it is undetermined whether credentials have been revoked, the broker must preserve the state that blocks deprovision.

## 12. Avoiding deadlocks and long-held locks

Lifecycle operations may need to lock multiple records. If locking order differs among bind, unbind, and deprovision, the database may detect deadlocks.

A useful convention:

1. Lock the service instance first.
2. Then lock bindings in a stable binding ID order if multiple bindings are needed.
3. Finally update operation/quota records in a consistently defined order.

Keep transactions short and never make network API calls while holding a row lock. If multiple remote steps are required, use intermediate states such as CREATING, UNBINDING, or DEPROVISIONING together with an outbox/worker. Intermediate states both prevent contending requests and allow the system to recover after a process stops.

If using a distributed lock, require lease/expiry and a fencing token or version so an old worker cannot continue writing state after the lock expired and a new worker took over. Lock expiration does not prove the earlier remote call did not happen; the new worker must still reconcile the backend.

## 13. Error handling and response mapping

The broker must distinguish lifecycle ordering errors from dependency errors:

| Scenario | Response/handling approach |
|---|---|
| Deprovision while bindings remain | 422 Unprocessable Entity per OSB semantics |
| Unbind succeeds | 200 OK |
| Unbind binding already gone | 410 Gone per unbind semantics |
| Deprovision completes synchronously | 200 OK |
| Deprovision accepted and processed async | 202 Accepted if permitted by platform |
| Instance already deprovisioned | 410 Gone per deprovision semantics |
| Database/secret manager temporarily unreachable | Appropriate dependency error; do not assume revoked |
| Two concurrent operations changed version | Re-read state and return appropriate result; do not overwrite newer state |

Specific response codes must be verified against the OSB version advertised by the broker. Do not turn database errors into 410 Gone; do not return 200 for unbind while credentials remain valid; do not return 202 for unbind if the API/framework does not support asynchronous binding operations.

## 14. Testing ordering and concurrency

Unit tests for policies are not enough. You need to test transactions, concurrent requests, and backend outcomes:

| Test case | Expected outcome |
|---|---|
| Instance has one BOUND binding, receives deprovision | Returns 422; instance does not transition to DEPROVISIONING |
| Unbind succeeds then deprovision | Instance is deleted only after binding becomes UNBOUND |
| Bind and deprovision arrive concurrently | Only one side wins the lock; no new bindings after instance starts deprovisioning |
| Unbind and deprovision arrive concurrently | Deprovision is blocked until revocation finishes |
| Binding in CREATING | Deprovision treats it as an existing binding and rejects |
| Binding in UNBINDING or UNBIND_FAILED | Deprovision remains blocked |
| Two concurrent deprovision requests | Only one active operation for the instance |
| Two bind requests with same binding ID | Does not create two principals or two secrets |
| Backend revoke succeeds but DB update fails | Retry/reconcile transitions binding to UNBOUND |
| Deprovision worker stops mid-cleanup | Reconciler resumes without skipping active bindings |
| Request arrives from another tenant | Does not disclose binding or instance and does not call backend |
| Instance already deprovisioned | Repeated request receives response per defined semantics |

Use integration tests with a real database or test containers to verify SELECT FOR UPDATE, optimistic locking, unique constraints, and transaction isolation. Concurrency tests should issue multiple parallel requests and check final invariants:

- An instance in DEPROVISIONING/DEPROVISIONED has no active bindings.
- An instance is not deprovisioned if any non-terminal binding remains.
- Each binding has only one managed principal/credential.
- Each instance has at most one active deprovision operation.
- Quotas and secret references are not released or deleted multiple times unintentionally.

## 15. Common mistakes

- Deleting the service instance before unbinding all consumers.
- Counting only BOUND bindings while ignoring CREATING or UNBINDING.
- Checking that no bindings exist and transitioning instance state in two separate transactions.
- Allowing new binds after deprovision has started.
- Holding a database transaction open while calling backend APIs.
- Deleting the binding record before actually revoking credentials.
- Treating a timeout as proof that unbind succeeded.
- Creating a new deprovision operation for each repeated request.
- Using a distributed lock without fencing/versioning to block old workers.
- Returning 200 or 202 before satisfying OSB contract conditions.

## Conclusion

The safe order is to unbind every consumer first, confirm no non-terminal bindings remain, and only then deprovision the service instance. OSB requires the broker to reject deprovision while an instance still has bindings with 422 Unprocessable Entity. To protect this order when requests arrive concurrently, bind, unbind, and deprovision must all synchronize on the instance state; the transaction must ensure checking bindings and transitioning the instance to DEPROVISIONING is an atomic decision. Combining intermediate states, durable operations, idempotency, checkpoints, and reconciliation enables a Spring Cloud broker to revoke credentials on time, avoid creating new bindings during instance deletion, and recover safely from timeouts or partial failures.

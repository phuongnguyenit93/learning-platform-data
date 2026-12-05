# Unbinding or Instance Deletion Fails and Leaves Orphan Resources

When the platform requests an unbind or a service instance deletion (deprovision), the broker must revoke the exact resources created at the provider and update internal state consistently. In practice, the request may time out, the provider may reject deletion, a worker may stop mid-flight, or the database may fail to persist the outcome after the provider already executed the side effect. The broker may then report failure while the database still has the resource, or mark it deleted in the database while credentials, databases, or network resources still remain externally. Such leftover resources are called **orphan resources**.

With `SPRING_CLOUD_SERVICE_BROKER`, clearly distinguish binding resources from service instance resources, store external ID mappings, verify ownership before destructive actions, and design unbind/deprovision idempotently. Never delete manually based solely on a name or tag; first identify which operation failed, how far the provider got, and whether the remaining resource genuinely belongs to that instance or binding. This lesson guides diagnostics from the OSB request to the provider, operation recovery, and safe resource cleanup.

## 1. Distinguishing Unbind from Deprovision

The OSB API defines two distinct lifecycle operations:

- **Unbind:** revokes access or credentials created for a specific binding between a service instance and a consumer.
- **Deprovision:** reclaims the service instance and instance-owned resources per the service/plan contract.

An instance can have multiple bindings. Unbinding one binding must not delete a shared instance database or queue if the service contract only requires revoking the per-binding user/credential. Conversely, deprovisioning must handle remaining bindings per platform semantics and broker policy before deleting instance resources.

| Operation | Primary Identifier | Typical Side Effects | Resources to Protect |
|---|---|---|---|
| Unbind | `instance_id` + `binding_id` | Revokes the binding's database user, token, role, or ACL | Main database/queue and other bindings of the instance |
| Deprovision | `instance_id` | Deletes the database, cluster, queue, endpoint, backups, or instance-owned resources | Shared resources, other instances, and data outside broker scope |

Platforms normally require unbinding active bindings before deprovisioning, yet the broker must still handle retries, duplicate requests, and out-of-order operational flows. Never assume the platform sends a request exactly once or that workers always run to completion.

## 2. Signs of Orphan Resources

A resource can be left behind at several layers:

- The binding record transitioned to `REVOKED`, yet the database user or provider token still works.
- The service instance transitioned to `DEPROVISIONED`, yet the database, queue, or network endpoint remains.
- The broker returned `202 Accepted`, yet the operation never leaves `IN_PROGRESS`.
- The provider deleted the resource successfully while the broker timed out, and the operation retries indefinitely.
- The broker database lost the external ID mapping and can no longer locate the resource to clean up.
- A worker deleted child resources yet failed before deleting the parent resource.
- A resource was created at the provider, yet the transaction saving the external ID rolled back.

Operational signs can include:

| Sign | What to Cross-Check |
|---|---|
| Provider costs do not drop after deprovision | Resource inventory, billing tags, external ID, and deletion timestamp. |
| Binding deleted yet consumer still connects | Credentials/users/ACLs at the provider and revocation timestamp. |
| `last_operation` stays `in progress` too long | Worker lease, retry schedule, queue backlog, and provider operation status. |
| Instance missing from broker DB yet resource still exists | Audit logs, tombstones, provider ownership tags, and backup/restore history. |
| Retrying deprovision returns not found | Check whether the provider resource was deleted earlier or the ID mapping is wrong. |
| One instance has multiple resources with the same ownership tag | Check for duplicate creates, retries after timeouts, or naming collisions. |

Do not declare a resource an orphan solely because a record is missing from one table. Inspect mappings, operation history, binding records, provider inventory, and audit trails within the same tenant/account/region scope.

## 3. Collecting Information Before Acting

Before retrying or performing manual cleanup, record a consistent set of identifiers:

- `service_instance_id` and `binding_id` (if unbinding).
- `service_id`, `plan_id`, and tenant/organization/space or namespace context.
- `operation_id`, operation type, current state, and retry count.
- Provider name, account/project, region, and `external_resource_id`.
- Resource name, ownership tags/labels, and provider request ID.
- Correlation/trace ID, request timestamp, and normalized error.
- Running versions of the broker, provider adapter, and cleanup policy.

Structured log example:

```json
{
  "event": "broker.cleanup.failed",
  "operation_id": "op-unbind-456",
  "instance_id": "instance-123",
  "binding_id": "binding-789",
  "operation_type": "UNBIND",
  "provider": "example-cloud",
  "resource_type": "database-user",
  "external_resource_id": "user-42",
  "attempt": 3,
  "error_code": "PROVIDER_TIMEOUT",
  "correlation_id": "corr-abc"
}
```

Never log passwords, tokens, connection strings, private keys, or raw provider responses containing secrets. If the external ID is missing, do not guess it from a name; use operation metadata, provider request IDs, or ownership tags to locate the resource via a verified workflow.

## 4. Identifying Which Layer Failed Cleanup

The cleanup flow spans multiple components:

```mermaid
flowchart TD
    A[Platform DELETE request] --> B[Broker API / authentication]
    B --> C[Load instance or binding mapping]
    C --> D[Persist operation and cleanup intent]
    D --> E[Worker claims operation]
    E --> F[Provider revoke/delete API]
    F --> G[Verify provider result]
    G --> H[Persist final state / tombstone]
    H --> I[Return or expose operation result]
```

Pinpoint where it stopped by correlating logs and state:

1. **No request at the broker:** check platform routes, authentication, network, and URL.
2. **Request received but no operation:** check validation, instance/binding lookup, and the operation-creation transaction.
3. **Operation exists but no worker claimed it:** check outbox, queue, scheduler, leases, and worker health.
4. **Worker called provider and got an error:** classify auth, permissions, quota, rate limit, dependency, or resource conflict.
5. **Provider deleted resource yet broker did not update:** check timeouts, transaction result persistence, database failover, and worker restarts.
6. **Broker reported success yet provider resource remains:** check missing cleanup steps in mappings, adapter returning success prematurely, or async provider API semantics.

Do not rely solely on the final HTTP status. For async operations, a `202` response means the broker accepted the operation; check `last_operation` and provider state to know whether cleanup actually finished.

## 5. Checking Operation State and `last_operation`

When unbind or deprovision runs asynchronously, the broker must persist the operation durably. The platform may poll `last_operation` repeatedly or resend the request after a timeout.

Inspect these fields:

| Field | Diagnostic Question |
|---|---|
| `operation_id` | Is this the right operation for the instance/binding being cleaned up? |
| `state` | Is it `PENDING`, `RUNNING`, `RETRY`, `UNKNOWN`, `SUCCEEDED`, or `FAILED`? |
| `attempt_count` | Are retries steadily incrementing? |
| `next_retry_at` | Is the worker waiting on a valid backoff? |
| `claimed_by` / `lease_until` | Which worker owns it; has the lease expired? |
| `current_step` | Did it revoke credentials, delete the resource, or verify the provider? |
| `last_error_code` | Is the error classified and retryable? |
| `external_resource_id` | Is the worker deleting the right resource? |

Illustrative diagnostic query:

```sql
SELECT operation_id, resource_id, operation_type, state,
       attempt_count, next_retry_at, claimed_by, lease_until,
       current_step, last_error_code
FROM broker_operation
WHERE resource_id = :instance_or_binding_id
ORDER BY created_at DESC;
```

Adjust table/column names to match your real schema. Never directly update an operation to `SUCCEEDED` just to stop the platform from polling. Final state must rest on proof that cleanup achieved the target state at the provider.

## 6. Inspecting the Provider Resource Before Retrying

A timeout does not prove the provider failed to execute the delete/revoke. For example, the provider may have deleted the database user while the response was lost; a retry might receive `404 Not Found` because the user no longer exists. If the broker treats every 404 as a permanent failure, the operation can get stuck even though the desired state was achieved.

Before retrying:

1. Look up the resource by its saved external ID.
2. Verify account/project and region.
3. Read ownership metadata and compare instance/binding IDs.
4. Check the provider operation/request ID if the API supports it.
5. Determine whether the resource still exists, was deleted, or is indeterminate.
6. Choose retry or record success according to provider semantics.

For `DELETE`, `not found` can be treated as an idempotent success if the broker verified the exact external resource identity and absence is the target state. Do not apply this rule to an unverified resource ID or when the provider could return 404 due to the wrong account/region/endpoint.

For credential revocation, verify the token/user/role genuinely no longer holds access. If the provider offers no lookup, you may need an idempotent revoke per contract or an alternative verification flow. Do not mark a binding `REVOKED` solely because a revoke request was sent.

## 7. Classifying Provider Errors and Deciding on Retries

Not every error should be retried in the same way:

| Provider Error | Handling |
|---|---|
| Connect timeout before request reaches provider | Bounded retry with the same idempotency key. |
| Read timeout after provider may have deleted | Lookup/verify before retrying. |
| HTTP 429/rate limit | Respect `Retry-After`, backoff, and jitter. |
| Transient HTTP 5xx | Bounded retry if delete/revoke is idempotent or verifiable. |
| HTTP 401/403 | Stop retrying quickly; fix credentials or IAM policy. |
| HTTP 400/validation | Fix request/adapter; retrying the same payload will not help. |
| Resource lock/in-use | Check dependencies and cleanup order. |
| Resource not found | Verify identity/scope; may count as target state for idempotent `DELETE`. |
| Ownership mismatch | Halt automatic cleanup; require reconciliation or operator verification. |

Use exponential backoff with jitter and attempt caps. Long-lived retries should be durably persisted in a database/queue rather than holding an HTTP request or an in-memory loop. Once retry budget is exhausted, move the operation to an intervention-required state while keeping enough metadata to resume.

## 8. Handling Failed Unbinds

Unbind must revoke access for the exact binding. The workflow should pinpoint the exact provider resource representing that binding, such as a database user, role, API key, or ACL entry.

### Diagnostic Steps

1. Find the binding record by `binding_id` and `instance_id`.
2. Verify consumer identity, binding state, and provider credential reference.
3. Check whether the external binding resource ID (user ID, token ID, role ID) was saved.
4. Read operation history to see whether revocation started or completed.
5. Query the provider to verify whether the credential is still active or revoked.
6. Check permissions of the provider principal used to perform revocation.
7. Retry revocation using the same binding identity/idempotency key if state allows.
8. Transition the binding to `REVOKED` only when the provider confirms or you verify the credential is no longer valid.

### Common Mistakes

- The broker deletes the binding row before provider revocation, losing the external ID needed for cleanup.
- A binding ID is mapped mistakenly to another consumer's credential.
- The provider credential expired or lacks permission to revoke users/tokens.
- A worker retry creates a new credential instead of continuing to revoke the old one.
- The broker deletes the entire database instance when only one binding needed revocation.
- The provider times out after revoking, and the broker marks failure even though the credential was already revoked.

Keep binding records or tombstones long enough for retries and reconciliation. You may delete secret material after revocation, while keeping IDs, state, operation references, and non-sensitive audit metadata.

## 9. Handling Failed Deprovisions

Deprovision can involve multiple steps: verifying bindings, revoking leftover credentials, deleting the primary resource and dependent resources, verifying provider cleanup, and updating the instance/tombstone.

Example cleanup order for a managed database:

```text
1. Stop accepting new bindings
2. Confirm/unbind active bindings according to policy
3. Revoke instance-scoped credentials
4. Remove dependent network/endpoint configuration
5. Delete database instance
6. Verify database is absent
7. Persist DEPROVISIONED + tombstone
```

The real ordering depends on the provider and service contract. Some resources require deleting network resources after the database; some require detaching before deletion. Model the dependency graph explicitly in the adapter instead of deleting in arbitrary order.

If a step fails, save `current_step` and resume from that step after resolving the error. If the provider already deleted the database while deleting the backup policy failed, do not recreate the database to "roll back"; continue cleaning up the remaining items or transition the operation to intervention-required state.

## 10. Database Transactions Do Not Span Provider APIs

`@Transactional` only manages transactions for the configured resource manager. HTTP calls to providers do not participate in database transactions. Consequently:

- The provider deletes the resource successfully, yet the database rolls back when saving the result.
- The broker commits `DEPROVISIONED` prematurely while the provider delete fails.
- The worker stops after the provider side effect but before persisting operation state.
- An event is published twice and two workers attempt cleanup concurrently.

A safe design should:

1. Persist cleanup intent and the operation inside a short transaction.
2. Commit before calling the provider.
3. Have a worker claim the operation using a lease/optimistic lock.
4. Call the provider outside the transaction with a stable idempotency key.
5. Verify the provider outcome.
6. Open another local transaction to update the operation, binding/instance state, and tombstone.

Never hold row locks or database connections while waiting on provider HTTP calls. If the result-recording transaction fails after the provider deleted the resource, retry/reconciliation must look up the resource and record the prior result without executing uncontrolled side effects.

## 11. Idempotency for DELETE and Revoke

The platform may resend the same `DELETE` after a timeout. The broker must ensure duplicate requests cause neither secondary errors nor accidental deletion of the wrong resource:

- Same `instance_id`/`binding_id` and same logical operation must identify the existing operation.
- The provider idempotency key remains constant across retries.
- `external_resource_id` comes from the verified mapping rather than being recomputed arbitrarily.
- If the provider resource is already gone, verify account/region/owner and record target state reached.
- If the ID is absent from the broker DB while the provider resource still exists, use ownership metadata to reconcile.
- Same ID with a different tenant/fingerprint must not be treated as a valid retry.

Do not generate a new operation ID on every retry of the same operation. If the platform sends a new request after an earlier operation completed, the broker must apply OSB semantics and tombstones so resources are not unexpectedly recreated or deleted.

## 12. Finding Orphan Resources When External IDs Are Lost

A hard failure occurs when the provider created a resource before the broker saved the external ID, or when the mapping was lost after a restore. Locate the resource using multiple traces:

1. `provider_request_id` or idempotency key from logs/operation metadata.
2. Ownership tags/labels such as `managed-by`, `broker-instance-id`, `broker-binding-id`.
3. Deterministic resource name used at creation time.
4. Provider account/project, region, and resource type.
5. Creation timestamp near the provision/bind time.
6. Audit events from the provider.

If a single resource is found and ownership matches, you may restore the mapping after verification. If multiple resources are found, never pick one at random and never bulk-delete. Record a conflict, cross-check operations, and escalate to manual review.

A name or tag alone is not sole proof of authorization. Before deleting, verify external ID, owner, tenant scope, and resource type. Never run bulk deletes based solely on a prefix like `sb-` or tag `managed-by`.

## 13. Reconciliation and Orphan Cleanup

Reconciliation compares desired state in the broker against actual state at the provider. It can run on a schedule or via a dedicated queue, but must enforce rate limits and idempotency.

A reconcile job can classify cases as follows:

| Broker State | Provider State | Action |
|---|---|---|
| `DEPROVISIONING` | Resource exists and owner matches | Continue deletion per cleanup steps. |
| `DEPROVISIONING` | Resource absent, identity verified | Record that deletion reached target state. |
| `DEPROVISIONED` | Resource still exists and owner matches | Create cleanup operation/review per policy; do not silently ignore. |
| Missing mapping | Resource carries ownership tag | Verify audit/owner then restore mapping or queue for orphan review. |
| `REVOKING` | Credential still active | Retry revoke or escalate permission/provider issue. |
| `REVOKED` | Credential still active | Security incident; prioritize emergency revoke and audit. |
| `AVAILABLE` | Resource does not exist | Flag drift and apply recovery policy; do not auto-recreate if data loss is possible. |

Reconciliation needs:

- Batch sizing and rate limits to avoid overloading the provider.
- Leases/claims so multiple replicas do not process the same resource simultaneously.
- Ownership verification before any destructive action.
- Dry-run/report mode before enabling broad automatic cleanup.
- Audit records for every action and rationale.
- Pause/resume controls and resource-type/account allowlists.
- Alerts when discovering resources with unknown owners or conflicting metadata.

## 14. Recovery via Controlled Manual Intervention

When operator cleanup is needed, follow a runbook with verification before execution:

1. Identify the instance/binding/operation and tenant owner.
2. Read the external ID mapping from the broker database or audit logs.
3. Verify provider account/project/region and resource type.
4. Query the provider to inspect the current resource, owner, and dependencies.
5. Compare ownership tags/labels and timestamps.
6. Check whether the resource is shared with another instance.
7. If owner matches and no dependencies remain, execute revoke/delete via the provider API.
8. Re-query the provider to verify post-cleanup status.
9. Update broker state/tombstone via an audited operation/procedure with references.
10. Re-run reconciliation to ensure no drift remains.

Never delete database rows directly to erase traces of a resource. Never mark an operation succeeded before verifying provider state. If DB intervention is unavoidable, use a migration/maintenance procedure with backups, transactions, and audit logs; prefer application services or controlled operational tooling.

## 15. Protecting Data and Credentials During Cleanup

Cleanup can cause irreversible data loss. Before production deprovisioning, verify retention, backups, and data deletion requirements under the service contract. Unbinding usually only revokes consumer access and does not mean deleting database data.

Principles:

- Never log secrets when revoking credentials.
- Delete/rotate secret material per policy after credentials are revoked.
- Retain non-sensitive audit metadata for investigation.
- Never delete shared backups/snapshots or those protected by retention policies.
- Verify owners and dependencies before deleting networks, volumes, or databases.
- For data that must be preserved, use an approved backup/export/migration workflow prior to deprovisioning.
- Distinguish revoking a binding credential from deleting an instance's administrative credential.

If a binding is found `REVOKED` while its credential remains valid, treat it as a security incident: perform emergency revocation, verify consumer access, and record an audit trail. Do not wait for a periodic orphan cleanup cycle.

## 16. Cleanup Worker Pattern Example in Spring

The following example illustrates a worker executing step-by-step with idempotency and result recording. Repositories/ports are application-defined abstractions:

```java
public void processUnbind(String operationId) {
    CleanupOperation operation = operationRepository.claim(operationId)
            .orElse(null);
    if (operation == null || operation.isTerminal()) {
        return;
    }

    BindingResource binding = bindingRepository
            .findById(operation.bindingId())
            .orElseThrow(BindingNotFoundException::new);

    ProviderDeleteResult result = providerClient.revokeBinding(
            binding.externalCredentialId(),
            operation.providerIdempotencyKey());

    providerVerifier.assertCredentialRevoked(binding, result);
    cleanupResultRecorder.markBindingRevoked(
            operationId, binding.bindingId());
}
```

This illustrative snippet omits full exception/retry/lease handling. In production:

- Claiming the operation must be atomic and lease-backed.
- `externalCredentialId` must be verified as belonging to the current binding.
- `providerIdempotencyKey` must stay stable across retries.
- `revokeBinding` timeouts require lookup/verification before calling again.
- `markBindingRevoked` opens a short local transaction and checks state/version.
- If the operation is already terminal, the worker must not repeat side effects.

For multi-step deprovisions, persist `current_step` after each successful step so workers resume from the remaining step. Never store progress only in memory.

## 17. Testing Cleanup Failures and Orphan Resources

Tests should simulate failures at every window:

1. Provider revoke succeeds but response times out; retry verifies the credential is already revoked.
2. Provider delete succeeds but DB result transaction rolls back; subsequent worker sees resource absent and records success.
3. Worker stops after deleting a child resource; next run resumes from `current_step`.
4. Provider returns 429/5xx; retries follow backoff and caps.
5. Provider returns 403; operation stops and alerts on IAM config rather than retrying forever.
6. External ID missing from DB; lookup by ownership tag finds the exact resource.
7. Lookup returns multiple resources with the same tag; system refuses auto-delete and raises an alert.
8. Ownership tag mismatches; cleanup is blocked.
9. Unbinding one binding does not delete the database or other bindings.
10. Deprovisioning while active bindings remain follows the defined policy.
11. Repeated `DELETE` does not trigger duplicate side effects or spurious errors when the resource is gone.
12. Two workers receive the same operation; only one claims it and provider side effects remain idempotent.
13. Running reconciliation twice for the same resource causes no unintended impact.
14. Logs/audits contain no passwords, tokens, or connection strings.

Fake providers must support "perform side effect and then time out" and "resource disappeared before retry." Tests that only mock `thenThrow(timeout)` before any side effect will miss the most critical distributed cleanup bugs.

## 18. Observability and Alerting

Track the following metrics:

| Metric | Purpose |
|---|---|
| `broker_unbind_failed_total` | Unbind failures by provider/error category. |
| `broker_deprovision_failed_total` | Deprovision failures. |
| `broker_cleanup_operation_age_seconds` | Age of active cleanup operations. |
| `broker_orphan_resource_detected_total` | Detected orphan candidates. |
| `broker_ownership_mismatch_total` | Resources with mismatched owner metadata. |
| `broker_cleanup_retry_total` | Cleanup retry count. |
| `broker_active_binding_after_unbind_total` | Bindings requested for revocation whose credentials remain active. |

Logs/traces should link `instance_id`, `binding_id`, `operation_id`, provider request ID, and controlled external resource IDs. Do not use high-cardinality IDs as unbounded metric labels; use structured logs for detailed lookups.

Alerts should fire when:

- Cleanup operations exceed SLA duration.
- Retries exceed budget or leases expire repeatedly.
- Deprovision succeeded in the broker while the provider resource still exists.
- Credentials remain valid after unbinding.
- Ownership mismatches or duplicate external resources appear.
- Provider costs keep rising unexpectedly after deprovisioning.

## 19. Troubleshooting Checklist

- Distinguish whether you are handling unbind or deprovision.
- Identify the exact instance ID, binding ID, and operation ID.
- Inspect operation state, retry count, worker lease, and current step.
- Verify provider account/project/region and external resource ID.
- Query provider state before retrying after a timeout.
- Classify errors as transient, permanent, permission, quota, or ownership mismatch.
- Keep idempotency keys stable across retries.
- Unbind revokes only the credential of the corresponding binding.
- Deprovision follows dependency order and binding/backup policies.
- Never mark success before verifying provider state.
- If the external ID is lost, locate via request ID/tags/name and verify owner.
- Run reconciliation with batching, rate limits, leases, and audits.
- Manual cleanup includes dry-run/verify steps and never deletes by prefix alone.
- Retain tombstones/audits long enough to block duplicate requests and aid investigations.
- Maintain tests for post-side-effect timeouts, worker restarts, and repeated cleanups.

When unbind or deprovision fails, retain operations and mappings long enough to know precisely which resources were reclaimed. Verify provider state before every retry, rely on idempotency and ownership metadata, and persist outcomes via local transactions. For orphan resources, reconciliation and manual cleanup require verifying ownership, dependencies, and audits; never bulk-delete based solely on names or tags. This approach ensures the broker revokes the right credentials and resources, recovers from partial failures, and avoids impacting other instances or tenants.

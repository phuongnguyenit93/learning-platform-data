# Testing Duplicate Submissions, Partial Failures, and Cleaning Up Incomplete Resources

## 1. Objective of the hands-on exercise

An **Internal Developer Platform (IDP)** enables developers to self-serve service creation, resource provisioning, and deployment through standardized paths. A self-service workflow may create a catalog record, repository, database, identity binding, DNS record, and workload. These steps call distinct systems; each system can commit independently, time out, or respond slowly.

This lab simulates a common scenario: a developer submits a service creation request twice, a provider commits a database creation but the response is lost, the deployment step fails, and certain resources must be retained or cleaned up under control. You will verify operation states, idempotency, provider readbacks, compensation, and cleanup.

The exercise uses illustrative APIs and state names. Map them to the contract of the IDP sandbox you are using; do not assume the example endpoints exist verbatim in every platform.

### Expected outcomes

After the lab, you will be able to:

1. Create a test service with a traceable owner and operation ID.
2. Resend the same request and verify no duplicate resources are created.
3. Distinguish retries with the same idempotency key from new requests.
4. Simulate a provider commit succeeding while the response is lost.
5. Bring an operation in an `UNKNOWN` state to a deterministic state via reconciliation.
6. Fail a workflow after some resources have already been created.
7. Choose to retain, adopt, or clean up each resource based on preconditions.
8. Handle cleanup timeouts without accidentally deleting the wrong resource.
9. Verify that provider inventory, catalog, and operation state converge.
10. Collect evidence and close the lab without leaving unintended resources behind.

## 2. Workflow model under test

The lab uses a simulated service named `orders-lab` with the following components:

| Component | Purpose | Where to check |
| --- | --- | --- |
| Catalog record | Stores service identity and owner | IDP catalog |
| Repository | Holds source scaffold | Git sandbox or provider simulator |
| Database | Stores test data | Cloud sandbox/provider simulator |
| Identity binding | Grants workload access to database | Identity sandbox |
| Deployment | Runs service in lab namespace | Runtime sandbox |
| Operation | Tracks entire workflow | Operation API/portal |

Expected workflow:

~~~mermaid
flowchart TD
    A[Submit create-service] --> B[Validate owner and policy]
    B --> C[Create catalog record]
    C --> D[Create repository]
    D --> E[Provision database]
    E --> F[Create identity binding]
    F --> G[Deploy workload]
    G --> H[Verify health]
    H --> I[Mark service READY]
    G -->|Injected failure| J[Recovery decision]
    J --> K[Reconcile, retain or compensate]
~~~

Not all lab environments have every real provider. If only a simulator is available, verify simulator state and adapter contracts; clearly note which parts were not tested against real providers.

## 3. Prepare a safe sandbox

Perform create/delete actions only inside the tenant, account, or namespace dedicated to the lab.

### Preconditions before starting

- Permission to create resources in the sandbox.
- A permitted test owner/team.
- Bounded quotas and budgets.
- Ability to view operation history and provider inventory.
- Provider simulator or fault-injection switch for timeout exercises.
- A way to inspect resource IDs and tags.
- A cleanup owner and expiry deadline.
- No production credentials, customer data, or real secrets.

### Do not proceed if

- Base URL points to production.
- Account/project/region cannot be identified.
- You do not know which resources may be deleted.
- The sandbox has shared databases or shared network resources with unclear ownership.
- There is no way to disable fault injection.
- You lack read permissions on provider state to verify results.

### Lab variables

The values below are placeholders. Replace them with sandbox endpoints/tokens as instructed in your actual environment.

~~~sh
export IDP_BASE_URL="https://idp-sandbox.example.invalid"
export SANDBOX_TOKEN="<sandbox-token>"
export LAB_OWNER="group:default/platform-lab"
export LAB_RUN_ID="lab-2026-12-01-a17"
export LAB_SERVICE="orders-lab-a17"
~~~

Do not commit tokens to repositories, and do not paste tokens into feedback or logs. If the environment provides a CLI, use the CLI equivalent for the HTTP requests below.

## 4. Verify target and baseline inventory

Before creating resources, verify the target.

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/sandbox"
~~~

Illustrative response:

~~~json
{
  "environment": "sandbox",
  "account": "lab-account",
  "region": "region-a",
  "allowProvisioning": true,
  "allowDelete": true
}
~~~

If the response does not confirm sandbox, stop the lab. Save baseline inventory to separate pre-existing resources from resources created during the exercise.

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/resources?tag=lab-run:$LAB_RUN_ID"
~~~

The initial result should be empty. If resources already share `LAB_RUN_ID`, pick a new run ID; do not reuse old resources or delete them by guessing.

## 5. Record the test plan and expected outcomes

Before sending requests, create a test record in your lab notes.

| Field | Value |
| --- | --- |
| Lab run ID | `LAB_RUN_ID` value |
| Service | `LAB_SERVICE` value |
| Owner | `LAB_OWNER` value |
| Environment | Sandbox |
| Request intent | Create service |
| Idempotency key | A stable key for the logical request |
| Expected resource count | One catalog record, one repository, and at most one resource per kind |
| Cleanup deadline | Per sandbox TTL |
| Evidence location | Operation ID, resource IDs, provider readbacks |

For each exercise, record: action, injected fault, expected operation state, expected provider state, and actual evidence. If actual results differ from expected, pause the next step and investigate.

## 6. Exercise 1 — Create a service along the happy path

Start with a valid request and no fault injection enabled.

### Submit request

~~~sh
curl --fail --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/service-requests" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $LAB_RUN_ID-create-service" \
  -d '{
    "name": "orders-lab-a17",
    "ownerRef": "group:default/platform-lab",
    "template": "http-service-standard",
    "environment": "sandbox",
    "labRunId": "lab-2026-12-01-a17"
  }'
~~~

Endpoints, fields, and headers are examples. Use the equivalent contract of your real environment.

The response may return HTTP 202 with an operation ID:

~~~json
{
  "operationId": "op-lab-a17-001",
  "phase": "QUEUED",
  "statusUrl": "/v1/operations/op-lab-a17-001"
}
~~~

Save the operation ID. Poll the operation until a terminal state.

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/operations/op-lab-a17-001"
~~~

### Expected outcome

- Operation moves from `QUEUED` to `RUNNING` and then `SUCCEEDED`.
- Catalog record has the correct service name and owner.
- Repository has operation provenance.
- Resource IDs are recorded in the operation/catalog.
- Service shows `READY` only after deployment health passes.
- Provider inventory holds resources with the matching run ID.

If the environment does not yet support the entire workflow, note which steps are unimplemented; do not mark the lab as passed simply because the API returned 202.

## 7. Exercise 2 — Resend the same request with the same idempotency key

This is a duplicate submission test. Reuse the exact payload and idempotency key from Exercise 1.

~~~sh
curl --fail --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/service-requests" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $LAB_RUN_ID-create-service" \
  -d '{
    "name": "orders-lab-a17",
    "ownerRef": "group:default/platform-lab",
    "template": "http-service-standard",
    "environment": "sandbox",
    "labRunId": "lab-2026-12-01-a17"
  }'
~~~

### Verify

- API returns the existing operation or indicates the request is already processing.
- No second catalog record is created.
- No second repository is created.
- No second database is provisioned.
- Operation history records duplicate/replay if supported by the contract.
- Resource IDs remain identical to the first submission.

An idempotency key must represent the same logical intent. Using the same key with a different payload must be rejected with a conflict rather than silently returning old results for a new request.

### Additional test

Change one field such as `template` or `owner` while keeping the old key. Expected outcome is a conflict/validation error. No new resources are created. Afterward, restore the valid payload and verify the original operation remains intact.

## 8. Exercise 3 — Send two identical requests concurrently

If the sandbox supports concurrency tests or you can run two clients, send two requests with the same payload and same idempotency key nearly simultaneously.

For example, run in two separate terminals using the same key:

~~~sh
curl --silent --show-error -X POST "$IDP_BASE_URL/v1/service-requests" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $LAB_RUN_ID-concurrent-create" \
  -d '{"name":"orders-lab-concurrent","ownerRef":"group:default/platform-lab","environment":"sandbox"}'
~~~

### Expected outcome

- Only one logical operation is created.
- Both callers receive the same operation reference or equivalent response.
- There are not two resources sharing the same logical identity.
- State transitions have a single valid writer.
- Audit traces both submissions.

If two operations or two resources appear, record the evidence and stop. That is a concurrency/idempotency bug that must be fixed before enabling automatic retries in production.

## 9. Exercise 4 — Provider commits successfully, but the response is lost

This is the most critical failure mode in the lab. It requires a provider simulator or fault proxy capable of executing the commit and then dropping the response.

### Configure the fault

Enable the fault for exactly one operation/step:
- Target: database provision.
- Fault: commit resource, drop response.
- Scope: current `LAB_RUN_ID`.
- Count: once.
- Auto-disable: after the fault triggers.

Never inject faults into shared providers or resources outside the lab.

### Submit request

Use a new service name, e.g. `orders-lab-timeout`, and a new idempotency key.

~~~sh
curl --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/service-requests" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $LAB_RUN_ID-timeout-create" \
  -d '{
    "name": "orders-lab-timeout",
    "ownerRef": "group:default/platform-lab",
    "template": "http-service-standard",
    "environment": "sandbox",
    "labRunId": "lab-2026-12-01-a17"
  }'
~~~

### Outcomes to observe

- Workflow does not conclude definitively that the database was not created.
- Step transitions to `UNKNOWN`, `PROVIDER_PENDING`, or `RECONCILING` per contract.
- Provider simulator/inventory shows one database was committed.
- Operation does not report `SUCCEEDED` while subsequent steps remain unfinished.
- Do not send a new create request with a different idempotency key to "retry".

### Reconcile

Query the provider by operation ID, idempotency key, or provenance tag.

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/provider-resources?tag=lab-run:$LAB_RUN_ID"
~~~

When a matching resource is found, the adapter must bind that resource ID to the current operation. Then resume the workflow or transition to recovery per policy.

### Assertion

One logical database intent has only one provider resource ID. Resending the same request/key after reconciliation must not create a second database.

## 10. Exercise 5 — Failure in a later step after the database was created

Simulate an identity binding or deployment denial after the database already exists.

### Fault scenario

- Catalog create: success.
- Repository create: success.
- Database provision: success.
- Identity binding: policy deny or provider error.
- Deployment: not run yet.

Pick a reproducible reason code, e.g. `IDENTITY_POLICY_DENIED`. Do not use uncontrollable random errors.

### Track the operation

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/operations/<operation-id>"
~~~

Expected:
- Operation is not marked `READY`/`SUCCEEDED`.
- Completed steps preserve their evidence.
- Failed step has a reason code and retry classification.
- Database still has a resource ID and owner.
- Workflow clearly records recovery strategy: retry, compensate, retain, or manual review.

### Decide how to handle the database

Answer these questions:
1. Does the database contain data?
2. Have any consumers or connections used it?
3. Has the owner adopted the resource?
4. Does retention policy permit deletion?
5. Can the workflow resume after fixing the identity policy?

If there is no data and the owner has not adopted it, policy may allow cleanup after approval. If data/consumers exist or status is unclear, keep the resource and escalate to review.

## 11. Exercise 6 — Test compensation when deployment fails

Create a new operation and inject an admission failure at deployment, e.g. invalid image signature.

### Expected state

- Catalog record retains operation history.
- Repository is not deleted if commits or retention requirements exist.
- Database is retained or retired per data/owner policy.
- Unused identity bindings can be revoked if preconditions are met.
- DNS has not published traffic or is removed after verification.
- Deployment must not show `READY`.
- Operation transitions to `COMPENSATING`, `COMPENSATED`, or `RECOVERY_REQUIRED` matching actual results.

### Verify each compensation

| Resource | Preconditions | Post-action evidence |
| --- | --- | --- |
| Identity binding | Correct owner/operation, no consumers | Provider confirms revoked |
| DNS record | Correct operation, no traffic/consumers | Authoritative readback |
| Database | No data, no consumers, retention allows | Provider confirms deleted or retained |
| Repository | No developer commits, cleanup policy allows | Repo archived/deleted per policy |
| Catalog record | Preserve audit/lifecycle history | Phase reflects failure/recovery |

Failed compensation must not be hidden behind a generic `FAILED` status. Remaining resources must have clear statuses and next actions.

## 12. Exercise 7 — Cleanup timeout after provider deleted the resource

A delete request can also commit while the response is lost.

### Configure the fault

- Choose an empty lab resource confirmed to belong to `LAB_RUN_ID`.
- Enable fault `commit-delete-then-drop-response`.
- Apply solely to the specific resource ID.
- Never use wildcards or bulk deletes.

### Execute cleanup

~~~sh
curl --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/resources/<resource-id>/cleanup" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Idempotency-Key: $LAB_RUN_ID-cleanup-<resource-id>"
~~~

### Expected outcome

- Cleanup operation transitions to `UNKNOWN`/`RECONCILING`.
- Do not send repeated deletes with new keys.
- Provider readback determines whether the resource disappeared or still exists.
- If already deleted, control plane updates state to `DELETED`.
- If still present, retry the same logical cleanup operation per policy.
- Catalog/IaC references are handled consistently.

A Delete API returning 202 only confirms the request was received. You must poll/read back until a terminal state.

## 13. Exercise 8 — Detect orphaned resources via inventory

After the fault exercises, compare three sources:
1. Operation store.
2. IDP catalog/IaC state.
3. Provider inventory.

### Illustrative queries

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/resources?tag=lab-run:$LAB_RUN_ID"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/operations?labRunId=$LAB_RUN_ID"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/catalog/components?labRunId=$LAB_RUN_ID"
~~~

Endpoints are examples. If the system lacks a `labRunId` filter, use the recorded operation IDs and provider IDs.

### Cross-check

| Provider | Catalog/State | Assessment |
| --- | --- | --- |
| Present | Has owner and operation | Managed resource |
| Present | No mapping | Orphan candidate, requires verification |
| Absent | Has mapping | Dangling reference or eventually consistent provider read |
| Present | Operation FAILED | Possible partial side effect |
| Unknown | Any | UNKNOWN, do not clean up |
| Present | Different owner or shared | Outside lab cleanup scope |

Do not delete a resource simply because one inventory query returned empty. Check source freshness, provider account/region, and perform direct readbacks.

## 14. Exercise 9 — Quarantine and owner review

Select a lab resource flagged `ORPHAN_SUSPECTED` in the sandbox.

### Steps

1. Record the provider resource ID and related operation ID.
2. Verify account/project/region.
3. Check tags, owner, and creation timestamp.
4. Check data, consumers, and network exposure.
5. Mark `QUARANTINED` if supported by policy.
6. Block automatic cleanup during review.
7. Choose adopt, retain, retire, or manual review.

Quarantine does not necessarily disable the resource. For a database with active consumers, keep the data plane running and restrict only destructive operations. Clearly record who is responsible during quarantine.

## 15. Exercise 10 — Perform precondition-gated adoption or cleanup

Perform only on verified lab resources.

### Adoption

If the resource needs to be kept:
- Create a logical resource record.
- Attach the provider ID.
- Attach owner and service reference.
- Record source as `orphan-recovery`/`adoption`.
- Import/rebind into state backend per contract.
- Run read-only reconciliation.
- Confirm no unexpected create/replace/delete occurs.

### Cleanup

If the resource qualifies for deletion:
- Verify no data/consumers exist.
- Verify no legal hold/retention applies.
- Confirm owner has not claimed/adopted it.
- Verify resource ID and generation.
- Create a separate cleanup operation.
- Run dry-run/preview if available.
- Execute delete with a stable idempotency key.
- Confirm terminal state via provider readback.

Never use resource name as the sole deletion condition. If owner or data state is unclear, choose manual review.

## 16. Exercise 11 — Retry after fixing root cause

Some failures are fixable, such as missing permissions or invalid policy inputs.

### Procedure

1. Preserve the old operation history.
2. Identify the failed step and reason code.
3. Fix input/policy/permission via an authorized process.
4. Check that already-completed resources remain valid.
5. Choose to resume the operation or create a linked new operation.
6. Reuse existing resources by immutable provider ID if allowed by policy.
7. Do not re-run already-completed side effects.
8. Verify deployment and service health.

If the platform does not support resume, create a new request linked to the old operation with an explicit resource adoption plan. Never delete old history or pretend a brand-new request is a retry of a prior operation.

## 17. Verify idempotency keys and request identity

Use this table to evaluate behavior:

| Request | Payload | Idempotency key | Expected |
| --- | --- | --- | --- |
| A | P1 | K1 | Create operation/resource |
| B | P1 | K1 | Replay/return operation A |
| C | P2 different from P1 | K1 | Conflict |
| D | P1 | K2 | New logical request; uniqueness policy decides |
| E | P1, sent concurrently | K1 | One logical operation |

Note: different keys can represent a new intent. If a service name or business identity must be unique, uniqueness constraints must still prevent duplicate resources. Idempotency and business uniqueness solve related but distinct problems.

## 18. Verify the operation state machine

Use operation history to verify transitions.

~~~text
QUEUED
  -> RUNNING
  -> RECONCILING
  -> RUNNING
  -> SUCCEEDED

QUEUED
  -> RUNNING
  -> COMPENSATING
  -> COMPENSATED

QUEUED
  -> RUNNING
  -> COMPENSATING
  -> RECOVERY_REQUIRED
~~~

Not every workflow uses these exact state names. What to verify:
- Transitions are valid and monotonic.
- Completed steps have evidence.
- Unknown outcomes are not treated as definite failures.
- Terminal states are not overwritten by stale events.
- Compensation states are tracked separately.
- Callers cannot self-declare an operation `SUCCEEDED`.

## 19. Record evidence for each exercise

Each exercise requires before/after evidence.

### Evidence record

~~~yaml
labRunId: lab-2026-12-01-a17
testCase: provider-commit-response-lost
request:
  idempotencyKey: lab-2026-12-01-a17-timeout-create
  operationId: op-lab-a17-002
fault:
  type: commit-then-drop-response
  targetStep: database-provision
observed:
  operationPhase: RECONCILING
  providerResourceCount: 1
  catalogResourceCount: 1
assertions:
  duplicateResource: false
  ownerVerified: true
  finalStateConsistent: true
result: PASS
~~~

Do not save tokens, secrets, raw customer data, or sensitive request contents in evidence. If a test fails, record actual results and open an issue; never alter evidence to match expected results.

## 20. Reconcile final results

After completing all exercises, build a reconciliation table.

| Resource kind | Expected | Actual | Owner verified | Action |
| --- | ---: | ---: | --- | --- |
| Catalog component | Per test case | Record actual count | Yes/No | Retain/archive |
| Repository | At most one per intent | Record actual count | Yes/No | Retain/archive |
| Database | At most one per intent | Record provider IDs | Yes/No | Retain/delete per policy |
| Identity binding | Per workflow | Record actual count | Yes/No | Revoke/retain |
| DNS record | Per workflow | Record actual count | Yes/No | Remove/retain |
| Deployment | Per workflow | Record observed state | Yes/No | Delete/retain |
| Unknown resource | 0 when closing lab | Record actual count | N/A | Investigate |

Do not just count totals. Compare provider IDs, owners, operation provenance, lifecycle states, and actual statuses.

## 21. Clean up the lab in dependency order

End-of-lab cleanup must follow the right order and respect ownership.

### Before cleaning up

- Stop fault injection and confirm it is disabled.
- List all resources by `LAB_RUN_ID`.
- Cross-check provider inventory with catalog and operation history.
- Identify which resources must be retained as evidence.
- Identify which resources were adopted or are shared.
- Confirm data/retention policies.
- Check cleanup approvals and permissions.

### Suggested order

1. Drain/scale down test workloads.
2. Remove lab DNS routes/endpoints if no traffic remains.
3. Revoke identity bindings with no remaining consumers.
4. Handle secret/certificate references per rotation/revocation policy.
5. Archive/delete repositories per policy.
6. Delete databases/queues/storage only when empty, consumer-free, and permitted.
7. Delete network/load balancer artifacts per dependencies.
8. Update catalog and operation lifecycles.
9. Perform provider readback to confirm final state.
10. Save cleanup evidence and close the lab.

Actual order depends on the dependency graph. Never delete a database before confirming workloads are stopped and no consumers remain.

## 22. Cleanup verification

After every delete:
- Poll provider operation to terminal state.
- Query resource by immutable ID.
- Check catalog/IaC references.
- Check finalizers/cleanup jobs.
- Check provider inventory after the convergence window.
- Record timestamps and evidence.

After full cleanup, query again by `LAB_RUN_ID`. The result must show:
- No resources left needing deletion.
- Retained resources have an owner, reason, and expiry/review date.
- No operations in `UNKNOWN`.
- No pending compensations.
- No unexpected secret/identity bindings.
- No DNS/network artifacts pointing to deleted workloads.

If provider inventory has eventual consistency, wait the defined convergence window and direct-read resources before concluding.

## 23. Troubleshooting common outcomes

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Two operations for one request | Idempotency store/lock not working | Check keys, transactions, and concurrency |
| Two databases for one service | Retry key changed or uniqueness missing | Cross-check operation/provider IDs |
| Operation FAILED while DB exists | Provider committed before timeout | Query provider and reconcile |
| Operation READY while deploy unhealthy | Wrong postcondition/state transition | Check observed runtime state |
| Cleanup says success while resource remains | API accepted non-terminal or stale read | Poll provider operation/direct read |
| Resource gone from catalog but still in cloud | Control-plane mapping deleted early | Inventory and adoption |
| Finalizer stuck | Controller error or provider unavailable | Check finalizer owner/events |
| Resource deleted after owner claim | Race between cleanup and adoption | Expected revision, lease/fencing |
| Resource not found after create | Wrong account/region or stale inventory | Check target and provider request ID |

## 24. Errors requiring immediate lab stop

Stop and notify the sandbox owner if:
- A request accidentally targets production.
- Fault injection affects anything outside `LAB_RUN_ID`.
- A resource has an unclear owner or contains real data.
- Cleanup preview shows out-of-scope resources.
- A shared resource is included in cleanup.
- Duplicate resources appear in an account outside the lab.
- Tokens/secrets leak in output.
- Provider state cannot be verified.
- Delete operations impact unapproved dependencies.

Do not try to "clean up quickly" when unsure who owns a resource. Escalate to manual review and preserve evidence.

## 25. Reset the lab and verify clean state

If the sandbox supports resetting by run ID, use the provided feature and verify results.

~~~sh
curl --fail --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/sandbox-runs/$LAB_RUN_ID/reset" \
  -H "Authorization: Bearer $SANDBOX_TOKEN"
~~~

This is an illustrative endpoint; do not run it if the environment does not publish a reset capability. Reset must have clear semantics and target only resources created by this run.

After resetting, re-query provider inventory, catalog, and operation store. If any resources are retained, document the owner/reason and do not mark the sandbox clean until someone accepts responsibility.

## 26. Pass/fail evaluation for the whole lab

### PASS when

- Duplicate requests with the same key produce no duplicate side effects.
- Same key / different payload triggers conflict.
- Commit-then-timeout reconciles to a single resource.
- Operations never report `READY` before health verification.
- Partial failures retain/clean up resources according to policy.
- Compensation timeouts reconcile before retrying.
- Orphan candidates are quarantined and reviewed by owners.
- Cleanup acts only on resources with valid provenance and preconditions.
- Provider, catalog, and operation states converge.
- No unknown/pending cleanups remain outside documented recovery cases.

### FAIL when

- Retries create duplicate resources.
- Timeouts are assumed definitely uncommitted.
- Operations report success when postconditions are unmet.
- Cleanup deletes resources with unclear owner/data/consumers.
- Resources lose mappings with no recovery path.
- Compensation fails yet the operation is closed.
- It is impossible to trace who/which operation created or deleted a resource.
- The lab leaves behind resources lacking an owner and expiry.

A failed lab is still valuable if evidence is complete and issues are logged. Never adjust expected results just to make tests pass.

## 27. Extension exercises

### Challenge A — Owner claim while cleanup is pending

1. Flag a lab resource as `ORPHAN_SUSPECTED`.
2. Create a cleanup plan in pending state.
3. Have the owner claim/adopt the resource before the executor runs.
4. Resume the cleanup worker.
5. Verify expected revision/adoption state prevents deletion.

### Challenge B — Worker crash after provider commit

1. Enable a crash fault after create commit but before persisting the resource ID.
2. Restart the worker.
3. Confirm the operation loads from the durable store.
4. Query the provider by idempotency key.
5. Rebind the resource and continue the workflow.
6. Confirm only one provider resource exists.

### Challenge C — Compensation failure

1. Create a database and identity binding.
2. Fail the deployment.
3. Inject an error into identity revocation.
4. Confirm the operation enters `COMPENSATING`/`RECOVERY_REQUIRED`.
5. Restore the identity provider.
6. Retry compensation with the same logical key.
7. Verify the binding is ultimately revoked or explicitly retained by the owner with rationale.

### Challenge D — Stale inventory

1. Make provider inventory return an outdated snapshot.
2. Direct-read the resource by provider ID.
3. Confirm the classifier does not mark the resource absent.
4. Wait for the inventory watermark to update.
5. Compare results after convergence.

## 28. Lab result report

A brief report should contain:

~~~text
LAB RUN
  run_id:
  environment:
  owner:
  start_time:
  end_time:

TESTS
  duplicate_same_key:
  same_key_different_payload:
  concurrent_duplicate:
  provider_commit_response_lost:
  partial_workflow_failure:
  compensation_failure:
  cleanup_commit_response_lost:
  orphan_detection:
  adoption_or_cleanup:
  final_reconciliation:

RESOURCE SUMMARY
  created:
  retained:
  adopted:
  deleted:
  unknown:
  orphan_remaining:

EVIDENCE
  operation_ids:
  provider_resource_ids:
  audit_refs:
  issues:

RESULT
  PASS / FAIL / BLOCKED
  follow_up_owner:
  cleanup_verified:
~~~

Do not include access tokens, secrets, emails, or raw user data in the report. If retained resources remain, the report must record their owner and review date.

## 29. Self-check questions

1. Why is sending the same payload twice insufficient to prove idempotency?
2. When must reusing the same idempotency key return a conflict?
3. If a provider committed but the response was lost, which state should the operation enter?
4. Why must we not retry a create with a new key after a timeout?
5. When deployment fails, why should the database not necessarily be deleted?
6. Which preconditions are required before revoking identity or deleting a database?
7. Why does an accepted delete request not prove a resource was deleted?
8. How do you distinguish a true orphan from stale inventory?
9. Why can adoption be safer than cleanup?
10. Which sources must be reconciled before closing the lab?
11. What prevents an owner claim and a cleanup worker from colliding?
12. What evidence proves the lab left no orphaned resources?

**Conclusion:** this lab tests a realistic IDP failure sequence: duplicate request submissions, a provider committing while the response is lost, a workflow failing after partial resource creation, and cleanup timing out. Use stable idempotency keys, durable operation state, provider readbacks, and reconciliation before retrying; decide retain, adopt, or delete based on owner, consumers, data, and policy. Close the lab only when provider inventory, catalog, and operation history are reconciled, all remaining resources have explicit owners/reasons, and cleanup evidence confirms the final state.

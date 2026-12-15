# Dangerous operation

## Lesson objectives

After this lesson, you will be able to:

- Identify application operations requiring privilege controls based on real consequences.
- Distinguish application access permissions from permissions to execute a specific dangerous operation.
- Design workflows for requesting, approving, granting temporary permissions, executing, and verifying.
- Handle post-approval data changes, bulk operations, partial failures, and resent requests.
- Collect evidence sufficient for accountability without exposing credentials or sensitive data.

## 1. What is a dangerous operation?

In this lesson, a **dangerous operation** is an operation capable of causing severe consequences if the actor selects the wrong object, enters incorrect parameters, suffers account compromise, or abuses permissions. Danger depends on impact, scope, and recoverability; it does not depend solely on button labels or role names.

Examples in applications:

- Bulk deleting data or deleting backups needed for recovery.
- Exporting customer data at scale.
- Granting administrative permissions, changing ownership, or altering authentication configuration.
- Disabling logs, alerts, or control mechanisms.
- Changing payout destinations, issuing bulk refunds, or altering transaction limits.
- Replacing credentials of a critical integration.
- Changing policies that grant additional permissions to many service accounts.

Not all of these operations carry the same risk in every system. Exporting a simulated record in a learning environment differs from exporting all real data. Deleting an object recoverable within a clear window differs from destroying keys so data loses decryptability.

In PAM, the goal is to restrict **who may do what, on which object, under what conditions, for how long, and with what evidence**. Managing administrative passwords is only part of it. A well-protected credential can still be used to execute the wrong operation if the application lacks action-level controls.

## 2. Login permission does not equate to permission for every action

Applications typically have multiple control layers:

| Layer | Question to answer | Example |
|---|---|---|
| Authentication | Who is sending the request? | Logged-in operations staff |
| Application permission | What type of permission does that person have? | Permitted to manage operational configuration |
| Object permission | Which resources does the permission apply to? | Only assigned tenant and environment |
| Operation permission | Which action is permitted? | Allowed to change alert thresholds, not disable audit |
| Execution conditions | Under what circumstances is the action allowed? | Valid approval and appropriate change window |

A hidden button in the UI is not a complete authorization mechanism. The backend must check the actual request. Callers can send API requests directly, use an old UI version, or call another integration flow.

Similarly, having permission to read a group of objects does not automatically grant permission to export the whole group. Permission to edit one record does not automatically include bulk updates. Permission to create accounts should not implicitly include creating accounts with privileges equal to or higher than the creator's.

A useful rule is to separate **routine permissions** from **permissions to perform high-consequence operations**. The latter have narrow scope, clear expiration, and appropriate additional conditions.

## 3. Assessing risk by consequence

### 3.1. Dimensions to evaluate

For each operation, determine:

1. **Sensitivity:** does it involve credentials, personal data, finances, administrative permissions, or investigation evidence?
2. **Blast radius:** one record, one service, one tenant, or the entire platform?
3. **Recoverability:** is there a true undo, how long does it take, and on what conditions does it depend?
4. **Speed of consequence:** can it be checked partially or does impact occur immediately?
5. **Amplification potential:** can new permissions be used to create further privilege?
6. **Detectability:** do auditing and alerts remain trustworthy after the operation?
7. **External impact:** can money, notifications, data, or permissions transferred to third parties be recalled?

Do not assign a dangerous label based solely on endpoint names. A routine configuration-update endpoint can become a privilege escalation path if it allows changing identity provider addresses or modifying approver lists.

### 3.2. Tiering control measures

The following table is a design example, not a mandatory classification standard:

| Operation group | Illustrative conditions |
|---|---|
| Small impact, easy recovery | Bounded standing permissions, input validation, auditing |
| Sensitive change in narrow scope | Risk-based additional authentication, temporary permissions, change justification |
| Large impact or bulk operation | Specific plan, independent approval, quantity limits, batched rollout |
| Hard to reverse or weakens controls | Stricter checks, separation of duties, independently protected evidence; may be prohibited in routine operations |

Do not resolve every risk with an "Are you sure?" dialog. Dialogs reduce mistakes, but do not substitute for authorization, server-side checks, or independent approval.

## 4. Inventorying dangerous operations in applications

A useful catalog should bind actions to objects and consequences:

| Field | Information to record |
|---|---|
| Action identifier | Stable name used in policies and audits |
| Owner | Business-accountable team and operations team |
| Target | Resource type, tenant, environment, and valid scope |
| Critical parameters | Quantity, limits, effective time, destination, or permission type |
| Consequences | Data loss, data exposure, service outage, or privilege increase |
| Input conditions | Data state, change request, approval, and authentication |
| Execution method | API, background task, support tool, or service account |
| Verification method | Final state, per-object outcomes, and independent checks |
| Recovery | Realistic conditions for rollback or compensation |
| Evidence | Which events to store and where evidence is protected |

Survey UI, APIs, scheduled tasks, integrations, and support tools. If controls apply only to the admin portal, broadly privileged service accounts can become paths executing the same action without checks.

The catalog must also include operations that **modify the control mechanism itself**: editing approval policies, changing approvers, granting executor permissions, altering audit retention periods, or modifying execution limits.

## 5. Separating roles in an operation

A sensitive operation flow may require these roles:

- **Requester:** states the need, targets, and scope.
- **Approver:** evaluates the specific plan, authority, and consequences.
- **Authorization decision component:** checks identity, policies, and current conditions.
- **Executor:** executes only the permitted action.
- **Verifier person or system:** checks outcomes and detects discrepancies.
- **Evidence custodian:** protects audits per organizational design.

Not every action requires six different people or six different systems. The level of separation depends on risk. However, for high-consequence operations, one person should not be able to self-request, self-approve, execute, and delete evidence without independent controls.

Splitting two accounts belonging to the same person is insufficient to create independent approval. Real identity relationships and separation-of-duties rules must be verified.

Permission to modify the approval workflow must also be controlled. If an operator can add one of their accounts to the approver group and self-approve, the "no self-approval" rule becomes merely formal.

## 6. Designing an approvable request

### 6.1. Approving a specific plan

A request to "grant admin access for one hour" is usually too broad if the goal is only to delete an identified group of objects.

An operation plan should include:

- Request ID and requester.
- Permitted action.
- Tenant, environment, and object list.
- Parameters affecting consequences.
- Object version or state conditions.
- Quantity, value, or rate limits.
- Execution window and expiration timestamp.
- Justification and related work reference.
- Pre-change check evidence.
- Stop conditions and error-handling plan.
- Permitted executor identity or group.

Do not let a free-text description field replace machine-checkable constraints. "Run only on test data" in notes is insufficient if the API still accepts production environments.

### 6.2. Previews must reflect actual scope

For bulk actions, previews should display counts, scope, excluded objects, and notable consequences. Avoid displaying only an overly vague filter.

For example, a request to delete "all jobs older than 90 days" might select a different object set at execution time. Two common design approaches exist:

- Lock the object list at planning time and execute only on that list.
- Approve a dynamic criterion with clearly described limits and conditions; re-evaluate right before execution and require re-approval when scope is exceeded.

For hard-to-reverse operations, locking the list usually helps approvers clearly understand what they permit. Whichever approach is chosen, the system must not silently expand scope after approval.

### 6.3. Protecting plan integrity

Plans can be stored immutably by version, binding approvals to that version. A digest can help detect modified content if the system canonicalizes data consistently and protects referenced records.

A digest does not by itself create execution permission, does not replace approver authentication, and does not stop someone permitted to edit both the plan and the approval record. Design must thoroughly protect storage, write permissions, and verification mechanisms.

Do not put secrets into the plan. Instead of writing a new password, use a credential reference or appropriate version ID.

## 7. Reference workflow from request to completion

### Step 1: Create and validate request

Verify the requester has permission to propose the action on the chosen scope. Canonicalize resource identifiers, environment, and parameters. Reject ambiguous values or out-of-policy scope.

Assess consequences and determine required controls. Do not let requesters self-declare a low risk level and bypass checks.

### Step 2: Generate plan and preview

Read necessary state, compile object list, and compute limits. Explicitly state recoverable parts, non-recoverable parts, and unverified conditions.

A dry run reflects only what the tool actually checks. If a dry run only counts records, it does not prove all records can be safely deleted, recovered, or processed.

### Step 3: Approve exact version

The approver must have authority over the specific action and scope. Check independence, approval validity, and number of approvals required by policy.

If the object list, environment, critical parameters, or limits change after approval, re-evaluate and obtain new approval per design. Do not retain an old approval for a different plan.

### Step 4: Grant time-bounded execution capability

Grant temporary permission or a bounded execution capability tied to the specific request. Bind it to calling identity, executor, action, resources, expiration, and usage limits.

A request pass or ticket ID is not a credential. Knowing a request ID alone must not allow performing the action. If using a token for the executor, protect the token, verify issuer and audience, and limit replayability per actual mechanisms.

### Step 5: Re-check right before execution

The backend checks:

1. Request and approval remain valid.
2. Caller and executor still hold required authority.
3. Plan matches the approved version.
4. Objects remain in a permitted state.
5. Execution window and limits remain satisfied.
6. No cancellation or revocation has taken effect.
7. Required auditing and observability mechanisms exist per policy.

Authorization decision time may be separated from data modification time. For concurrently modifiable data, put critical conditions into conditional writes, transactions, or appropriate coordination mechanisms. Checking early and writing blindly does not prevent changes in between.

### Step 6: Execute within limits

Execute on the exact allowed object set and parameters. If batching, check stop points and track each batch's outcome.

Do not let the executor turn a plan into arbitrary administrative commands. Inputs like "run this command string" are harder to control than an action with a clear schema and allowlisted parameters.

### Step 7: Verify outcomes

Distinguish:

- Request accepted.
- Task started.
- Changes applied.
- Final outcome verified.

A success response code from a task-creation endpoint does not prove the background task completed. Actual state and related consequences must be verified.

### Step 8: Close permissions and records

Upon expiration or completion, revoke execution capability per design. Store outcomes, exceptions, and verification evidence. Do not close the record while objects have unknown outcomes or temporary permissions remain unhandled.

## 8. Workflow states and concurrency handling

An illustrative state model:

~~~text
DRAFT
  -> PLANNED
  -> PENDING_APPROVAL
  -> APPROVED
  -> EXECUTING
  -> VERIFYING
  -> COMPLETED

Possible branches:
REJECTED / EXPIRED / CANCELLED
FAILED / PARTIAL / NEEDS_RECONCILIATION
~~~

State names are internal examples, not mandatory product terminology.

### 8.1. Pre-execution cancellation vs. mid-flight stop

A request canceled before starting should no longer be claimable by an executor. Claiming requests and transitioning to EXECUTING needs a mechanism preventing two executors from claiming the same job as designed.

Once partially executed, cancellation does not make earlier changes disappear. It may only prevent subsequent batches. UI and audits must reflect counts of processed, unprocessed, and unknown-outcome objects.

### 8.2. Version checks to prevent drift

Suppose a plan is approved when a record is at version 12. Before the executor runs, another process updates the record to version 13.

If the change relates to safety conditions, the executor must stop or replan. A conditional write may require "update only if version is still 12." Specific mechanisms depend on storage and architecture.

UI-only locking is insufficient, because other APIs or background processes can modify the same data.

### 8.3. Revocation while running

Permission expiration or approval revocation can take effect differently:

- Not yet started: refuse to claim work.
- Between batches: stop before the next batch.
- Mid-flight in an uninterruptible operation: record stop request, verify outcome, and proceed per runbook.

Do not promise "revocation stops immediately" if the target system does not support it. Identify permission check points, latency, and consequences during the transition window.

## 9. Retries, idempotency, and unknown outcomes

A timeout can occur after the change succeeded but before the response returns. If the client retries immediately, the action might execute a second time.

For refunds, sending notifications, or data exports, executing twice can create new consequences. For deletions, the second attempt might encounter a different state or hit a recreated object if identifiers are reused.

### 9.1. Design requests with stable identifiers

An idempotency key can help link retries to the same operation if the backend stores and enforces complete rules.

Bind the key to the caller or appropriate domain, plan, and canonicalized parameters. If the same key has different parameters, reject or handle as a conflict per design.

Keys do not replace authorization. Unauthorized users must still be denied even if they know an existing key.

### 9.2. Limits of once-only guarantees

A deduplication record inside an application does not by itself guarantee an external system executes only once. If an application updates its database and then calls another service, failures can occur between the two sides.

Know how the target system supports deduplication, outcome queries, or transaction-ID reconciliation. When outcomes are unknown, transition to a state needing reconciliation; do not treat timeouts as certain failure and do not mark success by guessing.

### 9.3. Bulk operations need per-object outcomes

If a batch has 100 objects and 80 succeed, the next run needs to know the exact 20 remaining objects. Do not rerun the whole batch while ignoring potential side effects.

Outcome records should distinguish success, definite failure, not yet executed, and unknown. These states lead to different recovery actions.

## 10. Execution identity and service accounts

Many applications perform sensitive operations using service accounts on behalf of users. In those cases, PAM must control both layers:

- Who requested and was approved to execute the action.
- Which service account performed the change at the target system.

The executor should not implicitly hold administrative permission over all resources. Restrict permissions to required action groups and environments; split executors when risk or scope differences are significant.

Executor credentials must be lifecycle-managed: owner, storage, issuance method, lifetime, rotation, and revocation. Using workload identities or short-lived credentials where architecture supports them reduces distributing long-lived secrets, but does not replace operation-level permission checks.

### Confused-deputy risk

A powerful backend can be abused as follows:

1. User only has permission on tenant A.
2. User sends an object ID belonging to tenant B.
3. Backend uses a globally privileged service account to execute.
4. Target system accepts because the service account has permission.

To prevent this scenario, the backend must verify the relationship among caller, action, and object. Do not check only "logged in" or "object ID exists."

Audit logs should link the initiator to the executor. However, a client-asserted initiator field is not trustworthy proof of identity. The backend must obtain identity from verified authentication context.

## 11. Example: deleting expired operational data

An application allows the operations team to delete old diagnostic records for a tenant. Some records are under investigation hold, so they must not be deleted via the normal workflow.

### 11.1. Risky initial design

Someone with the operator role sends a "older than 90 days" filter. The backend uses a broadly privileged service account and deletes all records matching the filter.

Weaknesses:

- The operator role is not clearly bounded to a tenant.
- Investigation-hold status is not checked.
- The dataset can change between preview and execution.
- No quantity limits or batch stopping mechanism exist.
- Retries after timeouts can produce hard-to-explain results.
- Audit logs record only "delete success" without stating scope.

### 11.2. Controlled plan

An illustrative plan containing no secret data:

~~~json
{
  "requestId": "req-example-042",
  "action": "diagnostic-record.delete",
  "environment": "production",
  "tenantId": "tenant-example-a",
  "planVersion": 3,
  "objectSetRef": "object-set-example-09",
  "maxObjects": 120,
  "batchSize": 20,
  "requiredState": {
    "retentionExpired": true,
    "investigationHold": false
  },
  "executionWindow": "approved-change-window",
  "executorClass": "diagnostic-retention-worker"
}
~~~

Field names and values only illustrate the data model. The object-set reference must point to protected data; disallow requesters from altering contents behind the reference after approval.

Approvers review the list and count. Executors re-check hold conditions before each change. If an object is placed on hold after approval, the executor must not delete it merely because it was once in the plan.

### 11.3. Execution and reconciliation

Suppose the first three batches succeed and the fourth times out.

The executor must:

1. Stop expanding while outcomes are unclear.
2. Query or reconcile the objects in the fourth batch.
3. Record each object's status.
4. Continue only on objects still valid and belonging to the plan.
5. Require re-evaluation if the execution window expired or conditions changed.

Do not recover by pulling data from an unauthorized source. If real data was deleted, recovery options depend on actual storage capabilities and previously tested policies.

### 11.4. Appropriate outcome reporting

> Plan version 3 had 120 objects. Verified deletion of 116 objects. Two objects were retained due to investigation-status changes, two objects were not executed because the allowed window ended. Execution permission is closed. Record remains open to handle the four objects per follow-up decision.

This report reflects concrete outcomes better than a "task succeeded" message.

## 12. Pseudocode for the execution flow

The snippet below describes backend responsibilities; it is not directly runnable API or script code:

~~~text
execute_sensitive_operation(authenticated_context, request_id):
    request = load_request(request_id)
    plan = load_protected_plan(request.plan_version)

    authorize_actor(authenticated_context, plan.action, plan.scope)
    verify_independent_approvals(request, plan)
    verify_window_and_revocation(request)

    execution = claim_execution_conditionally(request, plan.version)
    if execution.already_exists:
        return authorized_execution_status(execution)

    for batch in plan.object_batches:
        verify_request_still_executable(request)
        verify_batch_is_within_approved_set(batch, plan)
        verify_remaining_limits(execution, batch)

        for object in batch:
            observed = load_current_state(object)

            if preconditions_changed(observed, plan):
                record_skipped_or_blocked(object, observed.version)
                continue

            result = apply_conditionally(
                object_id=object.id,
                expected_version=observed.version,
                action=plan.action,
                approved_parameters=plan.parameters
            )

            record_result_without_sensitive_values(result)

        reconcile_uncertain_results_before_next_batch(execution)

    verify_final_state(execution)
    close_temporary_execution_authority(request)
    persist_final_outcome(execution)
~~~

The pseudocode omits error branches to clarify the main flow. Real systems must handle errors during claiming, auditing, calling target systems, closing permissions, and saving state.

If where changes are executed does not support version conditions, another appropriate mechanism is needed to control concurrency and verify. Do not assume merely adding a lock in the application causes every other component to obey that lock.

## 13. Audit evidence and monitoring

### 13.1. What needs to be linked

A useful evidence chain links:

| Evidence group | Content |
|---|---|
| Request | Requester, reason, action, and scope |
| Plan | Version, object set, parameters, and limits |
| Approval | Identity, authority, timestamp, and approved version |
| Permission decision | Check outcome and related policy version |
| Execution | Executor, timestamp, attempt, and correlation ID |
| Outcome | Success, failure, skipped, or unknown per object |
| Verification | Final state, verifying person or system |
| Permission closure | Revocation, expiration, and open exceptions |

It is unnecessary to copy full before-and-after data into logs. For sensitive data, record sufficient metadata and protected references. Secrets, access tokens, private keys, or new credentials must not become routine audit content.

### 13.2. Protecting evidence from the operator themselves

If an executor can delete all traces of its actions, auditing struggles to serve accountability. Partition storage permissions, protect transport paths, and establish appropriate missing-event detection mechanisms.

Merely labeling logs "immutable" does not guarantee integrity. Understand administrative permissions, retention durations, configuration modification capabilities, and evidence verification methods in the actual deployment.

If the audit mechanism is unavailable, operation behavior must follow designed policy. For hard-to-reverse operations, blocking or using a separate emergency workflow with protected alternative evidence may be necessary. Do not let executors bypass auditing without permission and trace.

### 13.3. Actionable alerts

Examples of useful alerts:

- Requests exceeding limits or outside permitted environments.
- One person repeatedly denied across multiple tenants.
- Changes to approver groups immediately before a high-consequence operation.
- Executor running outside its window or after request revocation.
- Unreconciled outcomes past deadline.
- Temporary permissions unclosed after work ended.
- Requests to disable auditing or reduce recoverability.
- Operation executed via a call path unbound to a valid request.

Alerts require owners and follow-up handling steps. Merely increasing log volume without anyone owning accountability does not create complete control.

## 14. Emergency path and recovery limits

An incident may require faster action than normal workflows. Break-glass flows should be pre-designed, bounding objects, users, duration, and evidence.

Determine:

- Which conditions allow activation.
- Who can activate and who receives notifications.
- Which controls are replaced by specific emergency mechanisms.
- How to record evidence when a normal component is failing.
- How to close permissions, rotate credentials if needed, and conduct post-incident review.

Emergency does not mean credentials are shared indefinitely or every action is allowed. Remaining applicable limits must be clearly expressed and enforced.

### Rollback does not always reverse consequences

A configuration change can be reverted, yet during the misconfigured period data may already have been exported or money transferred. Deleting new permissions does not automatically recall copies of data users already downloaded.

Therefore, recovery plans must distinguish:

- Reverting technical state.
- Addressing business consequences.
- Terminating created access or credentials.
- Reconciling what cannot be reversed.

Do not approve an operation based on an untested rollback promise.

## 15. Common design mistakes

| Mistake | Consequence | Fix direction |
|---|---|---|
| Only hide UI buttons | API can still execute | Server-side checks on all call paths |
| Use admin role for all operations | Broad permissions and hard to attribute | Separate action, object, and conditions |
| Approve a generic ticket | Execution scope can be changed | Bind approval to a specific plan |
| Check tenant from client-asserted data | Executor can act on wrong tenant | Verify relationship with object at backend |
| Check only before queuing | State changes when task runs | Re-check and write conditionally |
| Automatically retry on timeout | May execute twice | Deduplicate and reconcile outcomes |
| Interpret expiration as immediate stop | Running task still causes consequences | Define stop points and verify |
| Allow self-editing approver groups | Separation of duties bypassed | Control policy management permissions too |
| Log full requests and responses | Data and credentials exposed | Store needed metadata and mask appropriately |
| Mark success upon job creation | Misses background errors and partial results | Verify final state |
| Treat rollback as always feasible | Fails to address irreversible consequences | Verify recovery and limits before change |

## 16. Design practice

### Exercise 1: Exporting customer data

A support engineer needs to export a customer's data to handle an incident.

Design the action bounded by customer, data type, file expiration, and recipient. Distinguish permission to generate the export from permission to download. State how to check direct-link downloads, expired permissions, and already-downloaded copies.

Hint: expiring a link cannot automatically delete an externally downloaded copy. The plan must evaluate both data scope and post-distribution consequences.

### Exercise 2: Changing approvers

An application administrator can edit the approver list and create payment-limit increase requests.

Show how a self-approval path can arise even if the two actions use two accounts. Propose how to separate authority and evidence for approval-policy changes.

### Exercise 3: Timeout during bulk operation

A task processed 200 out of 300 objects and lost connection. It is unclear how many additional objects the target system processed.

Define statuses to store, reconciliation methods, and conditions to resume. Explain why resending the entire list is not necessarily safe and why a gateway idempotency key is insufficient if the target system lacks corresponding guarantees.

### Exercise 4: Checking conditions that change after approval

A data-deletion plan was approved. Before execution, an object was placed under investigation hold.

Indicate where conditions must be re-checked and how to avoid the gap between checking and writing. State how to report partial outcomes without silently expanding or editing the approved plan.

## 17. Key takeaways

Controlling dangerous operations is controlling the consequences of each action within an application. Trusted identities and protected credentials are necessary conditions, yet permissions must also be restricted by action, object, parameters, and execution time.

A complete workflow binds approvals to a specific plan, checks conditions at execution time, handles concurrency and unknown outcomes, and verifies final state. Evidence must link requester, approver, and executor; temporary permissions must have actual endpoints.

# Retry Provisioning in IAM Identity Lifecycle Management

## 1. What Is Retry Provisioning?

**Retry provisioning** is the mechanism of **re-attempting an account/access provisioning, update, or revocation operation when a prior attempt did not reach the desired state**, typically due to network errors, temporary target unavailability, API rate limits, or asynchronous synchronization.

In **Identity and Access Management (IAM)**, provisioning goes beyond creating accounts. It spans:

- **Joiner:** creating or linking IdP/application accounts, assigning initial groups and entitlements.
- **Mover:** updating attributes, adjusting roles, adding new permissions, and revoking old ones upon role change.
- **Leaver:** disabling/deprovisioning accounts, removing memberships, revoking permissions, sessions, and credentials per policy.

A request may traverse **SCIM, admin APIs, connectors, message queues, or manual workflows**. Every integration point can fail and requires distinct recovery mechanisms.

**The most critical point:** safe retry does not mean **resending an identical request until HTTP returns success**. The system must verify **what state the target currently holds**, **whether the request remains valid**, and **whether resending can cause side effects**.

### 1.1. Why Can We Not Rely on a Single Call?

Suppose IAM sends an account creation command to a SaaS application:

1. SaaS creates the account successfully.
2. Connection drops before the response reaches IAM.
3. IAM logs `TIMEOUT`, even though the account **already exists**.
4. If retry resends `POST /Users` without checking, the system may create a duplicate account or hit a conflict error.

Conversely, if IAM does **not** retry, a network glitch before SaaS receives the request leaves the user without an account. The solution must distinguish **confirmed failure** from **unknown outcome**.

### 1.2. Retry, Reconciliation, and Reprocessing Differ

| Concept | Purpose | Example |
|---|---|---|
| **Retry** | Re-attempt an unfinished task after a recoverable error | Resending a group-removal request after `503` |
| **Reconciliation** | Compare desired state with actual state, fixing drift | Reading SaaS groups and finding the user still a member |
| **Reprocessing** | Re-handle an event or workflow with updated data/policy version | Replaying an HR event previously sent to a dead-letter queue |
| **Compensating action** | Execute an offsetting action to handle side effects of a completed step | Disabling an account created for a rescinded Joiner event |
| **Manual remediation** | Route to an authorized person when automation is unsafe | App does not support removing group membership via API |

These mechanisms often combine. **Final-state reconciliation** is the foundation ensuring retries do not leave residual access.

## 2. Situations Requiring Retry in IAM

| Operation | Incident | Risk If Handled Incorrectly |
|---|---|---|
| Joiner account creation | `POST` times out after target created user | Duplicate or orphaned account |
| Attribute update | SaaS temporarily fails during department change | App keeps evaluating permissions using old attributes |
| Group addition | API throttled | New hire lacks day-one access to work |
| Group removal | Connector cannot connect | Transferred/departed staff retain old rights |
| Leaver account disablement | IdP or SaaS unresponsive | Login path may remain valid |
| Session/token revocation | Revocation endpoint unavailable | Old tokens or sessions remain usable |
| Service account owner change | Owner update workflow fails | Workload lacks valid accountable owner |
| Non-API app sync | Manual task unconfirmed | Cannot assume access was revoked |

For **Joiner**, retries typically restore system usability. For **Leaver**, retries can dictate how long invalid access persists; **risk-based prioritization** with alerting and compensating measures is required.

## 3. Error Classification: Which Errors Are Retryable?

Before retrying, understand the **error type** and connector/app response meaning. The table below gives general guidance; each target's API contract always takes precedence in interpretation.

| Signal | Possible Cause | Handling Approach |
|---|---|---|
| Timeout, connection reset, lost response | Uncertain whether target applied request | **Read back state** before retrying side-effecting ops |
| `429 Too Many Requests` | Rate limit exceeded | Honor `Retry-After` if valid; bounded backoff |
| `500/502/503/504` | Temporary server or gateway error | Retry with backoff and jitter; verify side effects before resending |
| `401 Unauthorized` | Expired token or invalid credential | Refresh credential via authorized flow; do not loop endlessly on same token |
| `403 Forbidden` | Missing API/tenant scope or policy denial | Do not retry blindly; fix rights/config or escalate |
| `400/422` | Invalid payload or constraint violation | Fix input/schema; usually permanent for current request |
| `404 Not Found` | Wrong ID, deleted object, or sync lag | Verify target: for deletes, absence may be desired; for updates, investigate |
| `409 Conflict` | Duplicate, state conflict, or provider-specific constraint | Query existing object, reconcile, and decide; do not keep creating |
| `412 Precondition Failed` | ETag/version mismatch | Read back state, recompute op, use proper concurrency condition |
| DNS, TLS, signature verification error | Config, connectivity, or security issue | Triage incident; never disable security checks "to let retries pass" |
| `2xx` yet async task unfinished | API accepted request, not yet complete | Poll job/target status; **do not resend duplicates just because result isn't instant** |

**HTTP codes do not independently dictate retries.** For example, a `404` after a group-removal command could mean membership is already absent, or it could mean **wrong Group ID or tenant**. Verify exact target and final goal.

### 3.1. Three Decision Groups

1. **Retryable / transient:** temporary error where retrying is likely to succeed.
2. **Permanent / actionable:** bad data, rights, or policy; fix inputs first.
3. **Unknown outcome:** cannot determine prior command's side effects; requires **readback or reconciliation** before retrying.

Immediate state readback is not always feasible; if a target suffers a full outage, IAM must hold the task, cap retries, and mark **unverified**, rather than guessing success.

## 4. Recommended Retry Provisioning Architecture

An architecture can include **JML event sources**, **state orchestrator**, **task queue**, **connectors**, **state readback**, **retry mechanism**, and **monitoring/audit**.

```mermaid
flowchart LR
    HR["HRIS / contracts / JML source"] -->|"Events with version and effective_at"| IAM["IAM / IGA: compute desired state"]
    IAM --> Q["Provisioning queue"]
    Q --> W["Worker / connector"]
    W -->|"SCIM / API"| APP["IdP / SaaS / target app"]
    APP -->|"Result / job ID"| W
    W --> V["Readback / reconciliation"]
    V -->|"Observed state"| IAM
    W -->|"Transient / unknown error"| R["Retry scheduler: backoff + jitter"]
    R --> Q
    W -->|"Permanent error / budget exhausted"| D["DLQ / exception handling"]
    D -->|"Approved remediation"| IAM
    IAM --> AUD["Audit / metrics / alerts"]
    V --> AUD
    D --> AUD
```

This architecture avoids holding an HTTP request open across retry loops. Each task needs **ID, target identity, action, source version, status, next retry time, and verification outcome** for safe recovery after worker restarts.

### 4.1. Separating Business Events from Execution Commands

A `WORKER_TERMINATED` event describes an **ended employment relationship**. It should not convert directly into a rigid group-deletion command retried forever. Instead:

1. Verify the event remains authoritative fact.
2. Compute the current **desired identity state**.
3. Generate tasks for targets currently out of sync.
4. Before each retry, verify the task **is still needed**.

This distinguishes simple **event-to-command** designs from safer **desired-state reconciliation** in dynamic JML environments.

## 5. At-Least-Once, Idempotency, and Unknown Outcomes

Event emitters, queues, and connectors may **redeliver** messages without acknowledgment. Therefore, assume **a task can execute multiple times**.

Never claim "system-wide exactly once" merely because a queue or event ID exists: network, DB, and multi-SaaS side effects do not inherently share one atomic transaction.

### 5.1. What Is Idempotency?

An operation is **idempotent** if applying it once or multiple times to the same target leaves the system in the **same desired state**. Examples:

- Setting `active=false` on an already inactive account.
- Ensuring a user is **no longer** a member of a group, even if removal already applied earlier.
- Updating `department=FIN` when it is already `FIN`.

However, **APIs are not automatically idempotent just because intent sounds identical**. `POST /Users` may create multiple accounts without deduplication; resending an invitation or credential-creation command may issue multiple emails/secrets on retry.

### 5.2. Three Control Layers

| Layer | Mechanism | Limit |
|---|---|---|
| **Event** | `event_id`, `source_version` keys to detect processed events | Does not prove SaaS operation completed |
| **Task** | `operation_id` and stable idempotency keys when supported by target | Not every API/SCIM provider supports idempotency keys |
| **Target state** | Lookup account, read groups/roles, compare desired/actual | Reads may lag due to eventual consistency or insufficient read rights |

Combine all three layers. If a target officially provides **Idempotency-Key** or request deduplication, use it per target docs; **do not assume standard SCIM mandates this header**.

### 5.3. Why Handle Unknown Outcomes?

A user-creation `POST` may succeed even when IAM gets a timeout. Safe retries should:

1. Verify the **exact tenant and subject** of the original request.
2. Look up the user by **known target ID** or appropriate external linkage key if supported by the provider.
3. Verify the located object truly belongs to that identity and request.
4. If already at desired state, record `VERIFIED` and **do not re-send creation**.
5. If not found, consider sync lag, readback policy, and bounded retries.
6. If multiple similar objects or conflicts exist, halt and escalate instead of guessing by email.

SCIM `externalId` can aid matching, yet **never assume it is universally unique across all providers or tenants**. Confirm the mapping contract with the target system.

## 6. Backoff, Jitter, and Retry Caps

Tight retry loops worsen overload. A common mechanism is **exponential backoff with jitter**: increasing wait durations plus randomness so workers do not retry in lockstep.

An **illustrative** formula:

```text
base_delay = 2 seconds
max_delay  = 60 seconds
attempt    = 0, 1, 2, ...
cap        = min(max_delay, base_delay * 2^attempt)
delay      = random_uniform(0, cap)   # full jitter
```

For example, at `attempt=0`, `cap=2s` waiting randomly up to 2 seconds; at `attempt=3`, `cap=16s`. Numbers are **not universal configs** for all IAM systems: balance API limits, SLAs, risk, and capacity.

### 6.1. Honoring Retry-After

If an API returns `429` or `503` with a `Retry-After` header, clients should parse per API spec, check bounds, and coordinate with the retry schedule. Per HTTP, this header may carry **seconds** or an **HTTP-date**; do not assume a Unix timestamp.

Simulated response example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{
  "error": "rate_limit",
  "message": "Please retry later"
}
```

In this case, IAM should not resend after 100 ms. Also avoid letting critical Leaver tasks get starved behind routine Joiner tasks; priority scheduling must respect **actual rate limits** and fair queuing.

### 6.2. When to Stop Retrying?

A retry policy should simultaneously define:

- **Maximum attempts** or retry budget, avoiding infinite loops.
- **Total elapsed time budget** since task creation or effective time.
- **Business deadline**, especially post-Leaver revocation SLAs.
- **Retryable error classes** versus errors requiring immediate halt to fix root causes.
- **Circuit breaker** when a target is unavailable for prolonged periods.
- **Escalation mechanism** when goals are missed before deadlines.

Exhausting the retry budget **does not mean deleting the task**. Transition state clearly, alert, preserve trails, and enable controlled reprocessing once fixed.

## 7. Desired-State Retry Algorithm

The safe pattern is **reconcile first, act if discrepancy remains, verify afterward**. Pseudocode:

```text
function process_provisioning_task(task):
    source = load_authoritative_identity_state(task.identity_id)
    if task.source_version < source.version:
        mark_superseded(task)
        enqueue_reconciliation(task.identity_id)
        return

    desired = compute_desired_state(source, current_policy())
    observed = read_target_state(task.target, task.target_account_ref)

    if observed.matches(desired.for_target(task.target)):
        mark_verified(task, observed)
        return

    action = plan_minimal_safe_change(observed, desired)

    if not action.is_authorized_or_still_needed:
        mark_stale_or_blocked(task)
        return

    try:
        result = execute(action, stable_operation_id=task.operation_id)
        if result.is_async:
            schedule_status_check(result.job_id)
        else:
            schedule_readback(task)
    catch error:
        kind = classify(error)
        if kind == UNKNOWN_OUTCOME:
            schedule_readback_before_retry(task)
        else if kind == TRANSIENT and task.retry_budget_remains:
            schedule_with_backoff_and_jitter(task)
        else:
            mark_failed_and_escalate(task, error)

function verify_task(task):
    observed = read_target_state(task.target, task.target_account_ref)
    current_desired = compute_desired_state(load_authoritative_identity_state(task.identity_id))
    if observed.matches(current_desired.for_target(task.target)):
        mark_verified(task, observed)
    else:
        schedule_reconciliation_or_escalation(task)
```

**This is pseudocode**; real implementations must address concurrency, query limits, delayed readbacks, partial permission mappings, and partial success states. Do not deploy this pseudocode verbatim for production APIs.

### 7.1. Mandatory Guardrails

1. **Read current source state** before retrying important grants or revocations.
2. **Do not execute stale tasks** if HRIS or policies have changed.
3. **Bind tenant, account ID, and target ID** before acting.
4. **Cause only necessary side effects**: if goal is already achieved, stop sending.
5. **Distinguish execution from verification**: API success may not reflect effective permissions yet.
6. **Never re-grant after Leaver** merely because an old Joiner/Mover op replayed.
7. **Keep complete trails** to recover when workers or queues restart.

## 8. Retries in SCIM Provisioning

**SCIM (System for Cross-domain Identity Management)** is commonly used to create, update, disable users, and manage group memberships on SCIM-capable apps. Retries must follow **each SCIM provider's capabilities**, never assuming every endpoint supports every operation.

### 8.1. Creating Accounts: POST /Users

**Illustrative** request to create an account in a designated tenant:

```http
POST /scim/v2/Users HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "userName": "employee-1042",
  "externalId": "iam-identity-1042",
  "active": true
}
```

If the request times out, two cases exist:

- **Not yet created:** retry after verifying timing, source, and eligibility.
- **Already created:** never send another `POST`. Query or look up the user ID mapping and reconcile.

Persist the provider-returned **target account ID**, along with tenant and identity source. `userName` and email can change or collide and must not serve as the sole account-merging key.

### 8.2. Updating Users: PATCH or PUT

For changes like `active=false` on Leaver, state-update commands are generally friendlier to idempotency than creation, yet provider handling of that attribute must still be checked.

```http
PATCH /scim/v2/Users/target-user-1042 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
```

If the API supports **ETag/If-Match**, use version preconditions to avoid overwriting concurrent updates. On precondition failures, read back the object and recompute the action.

**Never assume `active=false` immediately kills all sessions or tokens in the app.** Dedicated session/credential revocation and capability-based verification are needed.

### 8.3. Modifying Group Memberships

A `PATCH /Groups/{id}` operation can add or remove membership per SCIM PATCH if supported. Retries must verify:

- User ID presence/absence in the group matches desired state.
- Group belongs to the right tenant and still exists.
- Membership is not re-added by another connector or rule.
- Application internal roles/entitlements update alongside membership.

For Leaver, **"user is no longer in the group"** can be the completion condition—no need to replay remove once membership is verified absent for the right object.

### 8.4. Do Not Use a Single HTTP Response to Declare Completion

Some providers return `2xx` upon queuing a job while updating rights asynchronously. Some sync groups yet **do not** sync directly assigned roles. Determine the right **observed state**, such as reading back user/groups and app entitlements.

If the API lacks detailed readback, the workflow must log the unobservable scope and alternative verification mechanism.

## 9. Retries and Joiner–Mover–Leaver Event Ordering

A dangerous failure is **an old grant task succeeding after a newer revocation event has taken effect**.

### 9.1. Example Race Between Joiner and Leaver

Suppose:

1. `T1`: Joiner dispatches account creation; target app returns transient error.
2. `T2`: HR confirms rescinded hire/Leaver; IAM locks identity and plans revocation.
3. `T3`: Old Joiner retry runs and creates an **ACTIVE** account.

If the worker skips checking authoritative state before retrying, it **accidentally re-grants access after revocation**.

Controls:

- Tasks retain `identity_id` and `source_version`.
- Before granting, load the identity's **current desired state**.
- If Leaver/rescind superseded Joiner, mark the old grant `SUPERSEDED`.
- Reconcile any previously created target account: disable/deprovision if needed.
- Prioritize and verify **deny/revoke** operations, not just cancelling old queued jobs.

### 9.2. Mover Changes Roles Mid-Retry

Someone transfers from project A to B. Adding `project-b-readers` fails; later they shift to project C. On retry, never continue granting B once B lacks justification. Compute permissions from assignments **effective at processing time**.

### 9.3. Preserving Per-Subject Ordering

Systems can key by **identity/account** to serialize related operations, using per-subject locks, source versions, optimistic concurrency, or state orchestrators. However:

- Queue ordering does not solve **asynchronous target API processing**.
- An earlier command may finish after a later one.
- Final outcomes must still be **reconciled against current desired state**.

Never rely solely on "Leaver sits behind Joiner in the queue" to prove no access remains.

## 10. Retries When Provisioning Only Partially Succeeds

A Joiner may have an IdP account yet lack a SaaS account. A Leaver may have disabled IdP yet keep groups in another app. This is **partial success**, not full completion.

| Target System | Desired State | Observed State | Result |
|---|---|---|---|
| IdP | `DISABLED` | `DISABLED` | `VERIFIED` |
| SaaS A | User inactive | User inactive | `VERIFIED` |
| SaaS B | No Finance group | Membership remains | `RETRY_PENDING` |
| Source repo | No personal SSH keys | Unverified | `UNKNOWN` |
| Legacy app | Disable local account | API unsupported | `MANUAL_ACTION_REQUIRED` |

Each system requires **its own state, operation ID, and evidence**. Never "roll back everything" by re-enabling the IdP account just because one SaaS failed group removal: that would reopen already-blocked access.

### 10.1. Compensating Actions Differ from Database Rollbacks

Across multi-system operations, atomic commits across SaaS platforms are impossible. Use **saga/compensating action** thinking: each succeeded step is recorded, and if business plans change, generate appropriate corrective steps.

For example, Joiner is cancelled after an app created the user:

- Do not "undo" by blindly deleting all data and logs.
- Compute current desired state: disallow login; may need to disable then delete on a retention schedule.
- Perform compensating actions matching data policies and app capabilities.
- Verify no access permissions remain.

## 11. State Machine and Error Queues

A provisioning task can be modeled as a state machine to avoid dropping errors or miscounting SLAs.

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: Worker picks up task
    RUNNING --> VERIFYING: Target accepted / applied
    RUNNING --> UNKNOWN: Timeout unknown outcome
    RUNNING --> RETRY_SCHEDULED: Transient error
    RUNNING --> NEEDS_ATTENTION: Permanent error / budget exhausted
    UNKNOWN --> VERIFYING: Query state
    UNKNOWN --> RETRY_SCHEDULED: Confirmed missing, safe retry
    VERIFYING --> VERIFIED: Desired = observed
    VERIFYING --> RETRY_SCHEDULED: Not yet met, retryable
    VERIFYING --> NEEDS_ATTENTION: Unverifiable or persistent error
    RETRY_SCHEDULED --> QUEUED: Retry due
    NEEDS_ATTENTION --> QUEUED: Fixed and controlled re-trigger
    QUEUED --> SUPERSEDED: Source/policy changed, old job unneeded
    RUNNING --> SUPERSEDED: Pre-op source check
    VERIFIED --> [*]
    SUPERSEDED --> [*]
```

This is an **illustrative** model. Persist state durably to avoid losing work if a process crashes between calling an API and saving results.

### 11.1. Dead-Letter Queue (DLQ)

When errors repeat or exceed the retry budget:

1. Move the task to a **DLQ** or owned exception store.
2. Save error codes, attempt history, target, source version, and remaining residual scope.
3. Alert per severity and deadline.
4. Once fixed, **reconcile fresh state** before replaying.
5. Never blindly bulk-replay stale tasks.

A DLQ is not a "trash bin"; it ensures hard-to-process JML events never vanish silently.

### 11.2. Circuit Breakers and Rate Limiting

If consecutive operations fail due to a SaaS outage, a **circuit breaker** can temporarily throttle or pause requests to avoid overload. Meanwhile:

- Tasks remain durably stored.
- High-risk Leavers trigger alerts and compensating control reviews.
- Recovery is probed safely.
- When the target recovers, retry at controlled rates instead of dumping the whole backlog at once.

## 12. Priority Retries in the Leaver Lifecycle

For Leaver, the security goal is **blocking and revoking invalid access as early as possible per policy and risk**, without missing per-app permissions.

### 12.1. Tiering Revocation Tasks

| Tier | Example | Prioritization |
|---|---|---|
| **Block new sign-in** | Disable at IdP, cut VPN access | High priority on effective or emergency Leaver |
| **Sessions and credentials** | Revoke sessions, refresh tokens, PATs, SSH keys | Prioritize by ability to continue access and sensitivity |
| **Privileged access** | PAM, `production-admin` groups, admin roles | Fast alerts, thorough reconciliation |
| **Business entitlements** | Project groups, SaaS, local apps | Revoke per scope and SLA |
| **Reconciliation and cleanup** | Orphan accounts, excess groups, data deletion schedules | Complete per data and audit policies |

**Disabling the IdP does not guarantee issued access tokens lose validity**, and removing groups may not immediately end app sessions. Retries for each action must follow target APIs/contracts and dedicated security controls.

### 12.2. When a Target System Cannot Yet Revoke

If an app is experiencing an outage while high-risk rights remain:

- Identify access paths blockable at **other layers** like IdP, gateway, VPN, or policy engine, if authorized and effective.
- Notify app/security owners of the **unrevoked risk**.
- Keep retrying with appropriate priority and caps.
- Never claim "offboarding complete" for unverified targets.
- Persist failure timestamps, compensating control decisions, and post-remediation results.

Do not arbitrarily disable shared resources or block entire networks just for one user; all compensating controls require impact assessment and proper authorization.

## 13. Retries for Service Accounts and Workload Identities

**Service accounts, bots, CI/CD runners, and workload identities** also require provisioning and retries, though their lifecycles do not necessarily start from HRIS.

Authoritative sources may be **service catalogs, CMDBs, deployment systems, or workload platforms**. Retries must respect:

- **Owner and purpose:** who may request creation/revocation and is the service still active?
- **Workload scope:** tenant, `dev/staging/prod` environment, namespace, and project.
- **Credentials:** key or secret creation has side effects; timeouts may have created credentials requiring reconciliation/rotation per policy.
- **Availability:** never roll back or delete a valid workload merely because its human owner changed teams.
- **Privileges:** machine rights are often invisible in human groups; check service roles, tokens, and platform policies.

For example, a timed-out **secret rotation** request must not blindly rerun and spawn multiple secrets without knowing which secret the workload is currently using. Verify secret versions at the authoritative store, rollout status, and old-secret revocation plan.

## 14. Security and Privacy in Retries

Retries increase data processing counts and state-storage locations, demanding least privilege and data protection upfront.

1. **Least-privilege connector accounts:** permitted only to create/edit/revoke assigned scoped objects.
2. **No tokens/secrets in queues or logs:** use secret managers, credential references, and rotation policies.
3. **Authenticate webhooks and event sources:** prevent unauthorized actors from forging grant or revoke events.
4. **Verify tenant/account/group IDs before retrying:** prevent mutating another organization's tenant.
5. **Never skip TLS, signatures, or token checks to fix errors:** security errors are incidents to fix, not reasons to relax controls.
6. **Prevent replay and stale events:** old events must not restore access after newer state takes effect.
7. **Minimize HR data:** logs retain IDs, states, event types, and error codes; never copy full personnel files.
8. **Restrict DLQ access:** operators may only replay/edit tasks within authorized scope; audit every action.
9. **Limit retention:** purge event payloads and sensitive fields per retention policy, not keeping indefinitely for retries.
10. **Review connector changes:** updates to API scopes, mappings, and retry policies can affect bulk accounts.

## 15. Operational Observability and Audit Evidence

A trustworthy retry process must answer: **why was the op needed, what was tried, what is current target state, and who is accountable if incomplete?**

| Audit Field | Purpose |
|---|---|
| `identity_id`, `worker_id`, or `workload_id` | Binds task to exact identity |
| `source_event_id`, `source_version` | Identifies origin event and current version |
| `operation_id`, `operation_type` | Distinguishes create/update/revoke tasks |
| `target_system`, `tenant_id`, `target_account_id` | Identifies execution system and object |
| `desired_state_hash` / `policy_version` | Explains desired state at decision time |
| `attempt_no`, `attempted_at` | Tracks attempt count and intervals |
| `error_class`, `http_status` | Classifies error and retry reason |
| `next_retry_at`, `retry_policy_version` | Explains retry schedule |
| `observed_state`, `verified_at` | Evidence of target state post-operation |
| `exception_owner`, `escalation_at` | Accountability when SLA is missed |

Avoid flooding logs with full SCIM payloads containing PII, bearer tokens, or auth secrets. For debugging, prefer **correlation IDs, trace IDs, and redacted fields**.

### 15.1. Useful Metrics

- **Provisioning success rate:** share of tasks reaching desired state post-reconciliation.
- **First-attempt success rate:** share succeeding without retries.
- **Retry attempts distribution:** attempt distribution by system and operation type.
- **Time to verified:** duration from effective time until verified complete.
- **Leaver revocation latency:** duration access lingers past effective event time.
- **Unknown-outcome backlog:** count of unverified timed-out ops.
- **DLQ size/age:** count and age of tasks needing manual handling.
- **Stale-grant prevention:** count of stale grant tasks blocked post-Mover/Leaver.
- **Reconciliation drift rate:** share of target states differing from desired state.
- **Rate-limit incidents:** frequency of `429` waves and backoff effectiveness per API.

Segment metrics by **target**, **risk level**, **task type**, and **JML stage** to pinpoint which systems delay Leavers or leave new hires without day-one access.

## 16. End-to-End Example: Timeout, Retry, and Subsequent Leaver

Suppose the company must provision a SaaS account for employee **An**, identity ID `I-2048`, with an HRIS-approved start date.

### 16.1. Phase A — Unanswered Joiner

IAM sends `POST /Users` to create the account in the document app. The connection times out. The worker **does not know** whether the app created the user, so it records:

```json
{
  "operation_id": "op-create-I-2048-docs",
  "identity_id": "I-2048",
  "source_version": 18,
  "target": "documents-saas",
  "action": "ENSURE_USER_EXISTS",
  "state": "UNKNOWN_OUTCOME",
  "attempt_no": 1,
  "next_action": "READBACK_BEFORE_RETRY"
}
```

The worker searches for an account linked to the exact identity and tenant. If found from the prior request, the workflow **does not POST again**, adding only missing mappings and checking required rights.

### 16.2. Phase B — A Permission Still Missing

Another connector hits `429` while assigning group `data-readers`. IAM schedules a retry, honors `Retry-After` if valid, then reads back membership. Once membership is confirmed present, state is marked `VERIFIED`.

### 16.3. Phase C — HRIS Rescinds Hire Before Next Retry

Suppose HRIS subsequently emits hire-cancellation event version `19`. The new desired state is **no business access**.

An older worker attempts to retry version `18` `ADD_GROUP`. Before executing, it loads source state and sees version `19` superseded it. It marks the old job `SUPERSEDED` and skips group assignment.

If the account was already created earlier, IAM must **disable/deprovision per policy and verify**, rather than merely dropping remaining jobs.

### 16.4. Outcome Tracking Matrix

| Timestamp | Event / Task | Proper Handling State |
|---|---|---|
| `T1` | Joiner v18, user create timeout | `UNKNOWN_OUTCOME`; readback |
| `T2` | Found already-created user | `VERIFIED` for creation step; no duplicate POST |
| `T3` | Group assignment hits `429` | `RETRY_SCHEDULED` per rate limit |
| `T4` | HR rescinds hire v19 | Update desired state; prioritize revocation |
| `T5` | Worker tries to retry grant v18 | `SUPERSEDED`; no further grants |
| `T6` | Disable user and revoke groups/sessions | Inspect target, record `VERIFIED` or exception |

This illustrates the cardinal rule: **retrying an old request is safe only while it still aligns with current IAM state**.

## 17. Mandatory Test Scenarios

| Case | Expected Result |
|---|---|
| `POST /Users` times out yet target created account | Readback finds right user; no duplicates |
| `POST` times out and no user exists after appropriate wait | Controlled retry with idempotency/mapping |
| `429` with `Retry-After` | Wait per valid guidance; no API spam |
| Prolonged `503` | Backoff+jitter, circuit breaker, alert on deadline breach |
| `401` due to expired credential | Valid refresh/rotate; no infinite retry with same credential |
| `403` due to missing rights | Route to config fix; stop futile retries |
| `409` due to duplicate user | Verify existing object matches identity/tenant; no mis-linking |
| `412` due to stale ETag | Read back state, recompute action |
| `2xx` returns job ID for async processing | Poll/query status; `VERIFIED` only after reconciliation |
| Retry group removal when user is already absent | Recognize target state achieved; affect nobody else |
| Stale Joiner arrives after new Leaver | Old grant blocked, target state reconciled |
| Mover switches project B to C while B retries | Do not grant unneeded B access |
| One SaaS fails on Leaver while others succeed | Record partial success; retry/escalate failing target individually |
| Connector restarts after sending request before saving result | No lost jobs, no duplicate side effects |
| DLQ replayed after error fixed | Read fresh desired state before acting |
| User holds two active contracts | Do not revoke still-justified rights merely because one assignment ended |
| Unexpired token remains after IdP disablement | Log residual risk and apply feasible controls |
| Target lacks readback support | Record `UNKNOWN/UNVERIFIED` and alternative verification workflow |
| Service account secret rotation times out | Reconcile versions/consumers; do not spawn arbitrary duplicate secrets |
| Failed task logs/debugging | No exposed bearer tokens, secrets, or unnecessary HR data |

## 18. Common Mistakes

| Mistake | Consequence | Avoidance |
|---|---|---|
| Retrying immediately and endlessly on every error | Causes overload, increases rate limits and latency | Backoff+jitter, retry budgets |
| Resending `POST` after timeout without checking | Duplicate users/credentials | Readback, idempotency, stable mappings |
| Treating `2xx` as access completely present/gone | Async flows or local permissions diverge | Verify observed state |
| Retrying `403` or bad payloads | Accomplishes nothing, delays real fixes | Classify errors and fix root cause |
| Old grant tasks skip checking HR status | Re-grants access post-Leaver | Versioning/fencing, desired-state reconciliation |
| Single `COMPLETED` state across multiple SaaS apps | Conceals failed steps | Per-target state and separate evidence |
| Lacking DLQ and alerts | Silent failures, prolonged residual access | Escalation, owner, SLAs |
| Replaying entire DLQ verbatim | Grants wrong access from stale data | Recompute policy/desired state before replay |
| Checking groups only at the IdP | Drift in SaaS/local roles goes unnoticed | Reconcile through to target applications |
| Neglecting sessions/tokens | Departed staff continue using old sessions | Revoke/introspection/timeouts and risk-based control |
| Treating compensating actions as atomic rollbacks | Accidentally reactivates revoked access | Policy- and approval-governed compensating actions |
| Logging raw payloads and tokens | Exposes HR info or credentials | Redaction, minimal metadata, access control |

## 19. Implementation Principles to Remember

**Retry provisioning is a core recovery mechanism of the IAM lifecycle, not merely a request-retry technique.** A reliable implementation ensures:

1. **Determine desired outcome before each action**, based on authoritative events and states.
2. **Classify errors accurately:** transient, permanent, or unknown outcome; be especially cautious with timeouts after creation commands.
3. **Design multi-layer idempotency:** event IDs, operation IDs, and target state reconciliation.
4. **Retry within bounds:** appropriate exponential backoff, jitter, `Retry-After`, retry budgets, and circuit breakers.
5. **Never re-grant stale rights:** Joiner/Mover retries must check latest versions and states, especially once Leaver is effective.
6. **Reconcile per target:** never infer all rights are accurate from one HTTP response or global success flag.
7. **Prioritize high-risk revocations**, never letting retry failures prolong residual access unalerted.
8. **Manage failures durably:** queues, DLQs, owners, manual remediation, deadlines, and controlled replays.
9. **Protect data and credentials:** secure API connections, least privilege, redacted logs, and complete audit trails.
10. **Measure real outcomes:** time to `VERIFIED`, Leaver latency, drift rates, and unverified task counts.

**Conclusion:** trustworthy provisioning is not provisioning that "never fails", but a system that **can fail, recover safely, create no erroneous permissions, and prove final actual access aligns with the identity lifecycle**.

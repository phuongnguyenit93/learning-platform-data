# Account deletion in the IAM lifecycle

Account deletion is the step that terminates an identity within a defined management scope: the account is no longer allowed to authenticate, holds no access permissions, and has its data processed according to defined policies. This work involves more components than a single row in a `users` table: identity providers, login sessions, tokens, permission groups, SaaS applications, API keys, owned resources, and audit evidence.

Within the **Account lifecycle** chapter of the IAM fundamentals module, this lesson's goal is to design account deletion so that access genuinely ceases, dependent systems converge to the right state, and data is processed in a controlled manner. Knowledge of authentication, MFA, RBAC, ABAC, SSO, OAuth/OIDC, and the principle of least privilege all participate in this workflow.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish account lock, disable, deprovisioning, soft delete, hard delete, and data anonymization.
- Determine deletion scope when a person holds multiple accounts, roles, or belongs to multiple organizations.
- Design workflows that revoke permissions, sessions, tokens, and credentials before cleaning up data.
- Handle dependencies, partial failures, duplicate requests, late-arriving events, and backup restorations.
- Produce verification evidence for access termination and data processing status.

## 2. Account deletion is more than deleting a data row

Suppose Lan leaves the company. Lan's account exists in an IdP, a project management app, a VPN, and a source repository. Lan also has an active web session, a refresh token on mobile, a personal access token, and payment approval rights.

If an administrator only deletes Lan's record in the HR database, other systems may continue running as before. If only the IdP user is deleted, target apps may still accept local sessions or tokens they have not re-checked. If owned data is deleted blindly, teams may lose documents or needed operational jobs.

A complete workflow must answer three independent questions:

1. **Has access been blocked?** Can the account, sessions, tokens, and related access paths still be used?
2. **Have provisioning and dependencies been handled?** Which systems received the change, and which resources need ownership transfer?
3. **How far has data processing progressed?** Which data was deleted, which must be retained, for how long, and for what purpose?

Do not use a single `deleted = true` flag to imply all three tasks are complete.

### 2.1. Operations commonly grouped under "deletion"

| Operation | Main effect | What not to assume |
| --- | --- | --- |
| Temporary auth lock | Blocks some login attempts, e.g., after repeated wrong passwords | Does not mean all permissions were revoked or all sessions invalidated |
| Account disable | Transitions account to a disallowed state | Data, permission groups, and credentials may still remain |
| Deprovisioning | Removes permissions, groups, licenses, or accounts on target systems | Does not guarantee every system physically deletes data |
| Soft delete | Keeps record marked as deleted, often with a recovery window | Not a protective control if auth and authz paths ignore the marker |
| Physical delete, hard delete, or purge | Removes data within a defined storage scope | Does not automatically erase backups, logs, search indexes, or copies elsewhere |
| Data anonymization | Transforms data so individuals are no longer identifiable under a defined model | Replacing names with ID codes alone does not prove data is anonymized |

Replacing direct identifiers with a lookup code is typically **pseudonymization**, not guaranteed anonymization. Remaining behavioral data, relationships, or mapping tables may still allow identifying the user.

### 2.2. Three time dimensions to separate

- **Access termination point:** the milestone when the account must lose ability to perform actions.
- **Target system processing window:** the interval for applications to finish deprovisioning.
- **Data processing deadline:** when data is deleted or retention expires, including procedures applied to backups.

For example, an organization may require blocking access when employment ends, processing applications within a committed operational window, and cleaning up data on a separate retention schedule. This is policy to define clearly; no single deadline fits every organization.

## 3. Accurately identifying the identity and deletion scope

In IAM, "one person" and "one account" are not always the same object.

One person may have an employee account, a separate admin account, a guest account in a partner tenant, and a personal product account. Conversely, a workload identity may be owned by a team without representing a specific person.

Before deleting, determine:

- Immutable account identifier in the source system.
- Organization or tenant to which the request applies.
- Relationships between the source identity and accounts in each target app.
- Identity type: employee, customer, guest, administrator, or workload.
- Desired action: remove membership from one organization, delete an app account, or delete a global identity.

**Example:** Minh leaves Company A while still using a personal account to participate in Company B on the same platform. Deleting membership in A must block access to A; that request does not authorize deleting Minh's global account and data in B.

### 3.1. Use stable identifiers, avoid relying on email

Email is an attribute that can change or be reassigned. If a deletion event carries only `email = lan@example.test`, a late-arriving event could affect a new account that later received that address.

Use an immutable internal key along with organization scope and lifecycle version, for example:

```json
{
  "eventType": "AccountDeletionRequested",
  "accountId": "usr_72af",
  "tenantId": "tenant_a",
  "lifecycleVersion": 18,
  "requestId": "delreq_1042",
  "requestedAt": "2026-04-03T09:00:00Z"
}
```

Field names here are illustrative designs. `lifecycleVersion` requires consistent increment and checking rules in the system; adding the field to messages alone does not resolve conflicts.

With OIDC federation, external identity mapping must rely on issuer-provided identifiers within the right scope, typically including the `iss` and `sub` pair, rather than display email. When deleting or recreating accounts, never auto-connect a new account to old data simply because both share the same email.

### 3.2. Verify request authority

The workflow must verify the requester has authority over the **right account and right scope**. A tenant admin does not implicitly have authority to delete a global identity or another tenant's account.

Self-deletion requests may require re-authentication or additional verification commensurate with risk. Do not treat an old session cookie as sufficient proof for every sensitive action. Users who lost an MFA factor must go through a controlled recovery process; never skip verification merely because the request is account deletion.

Requests from HR, admins, or automated systems also require trusted origins, permission controls, and traceability. Separate urgent access termination requests from data cleanup requests so each receives appropriate priority.

## 4. State model: separating access, provisioning, and data

An implementation model may use three independent status fields:

```text
accessState:        ACTIVE | BLOCKED
provisioningState:  PROVISIONED | REMOVAL_PENDING | REMOVED | PARTIAL_FAILURE
dataState:          PRESENT | RETENTION_HOLD | PURGE_PENDING | PURGED
```

Additionally, a deletion job has progress states such as `REQUESTED`, `RUNNING`, `WAITING`, `COMPLETED`, or `FAILED`. Job state serves orchestration; it does not replace actual access state.

Key invariants:

1. Once an active block command exists, data-cleanup failures or target connection errors must never auto-reopen access.
2. Blocked accounts must not receive new sessions, new refresh tokens, or new permissions via normal flows.
3. Stale provisioning events must not reactivate an account that has advanced to a newer lifecycle version.
4. Repeating the same deletion request produces no dangerous side effects.
5. Record completion only within verified scope; items awaiting retention must remain clearly represented.

```mermaid
flowchart TD
    A[Receive and verify request] --> B[Block access and durably record request]
    B --> C[Revoke sessions, permissions, and credentials]
    C --> D[Deprovision at target systems]
    D --> E[Transfer resources and process data]
    E --> F{Any items still waiting?}
    F -->|Yes| G[Record errors or retention deadlines and keep tracking]
    G --> D
    F -->|No| H[Verify and close job by scope]
```

The diagram is a high-level orchestration sequence. Some steps can run in parallel once the access-blocking decision is committed. Request intake, resource handoff, or waiting for data-cleanup approval must not accidentally extend access past the defined termination time.

## 5. End-to-end account deletion workflow

### Step 1: Intake, verification, and scope recording

Store a request with a unique ID, initiator, target account, tenant, business reason, effective time, and data scope. Avoid putting passwords, tokens, recovery codes, or unnecessary personal data into requests and logs.

Look up dependencies from the provisioning catalog and ownership relationships. If the account holds high privileges, is part of incident response, or owns critical jobs, route into the appropriate branch. Inspecting resources beforehand aids handoff; it does not need to delay emergency access blocking.

### Step 2: Block further access

Record the blocked state at the authoritative source. At authentication and authorization points, ensure this state is actually checked or propagated to enforcement mechanisms within committed limits.

Depending on architecture, block:

- Sign-ins via password, passkey, or federated identity.
- New session creation, credential exchange, and new token issuance.
- Session renewal, refresh token use, or personal access token re-issuance.
- Re-assignment of groups, roles, or licenses by routine automated tasks.
- Self-registration, self-recovery, or JIT provisioning flows that could recreate the account within the terminated scope.

JIT provisioning is automatic account creation upon federated sign-in. Deleting only the application account while leaving JIT eligibility enabled allows the next SSO login to recreate the account.

### Step 3: Revoke sessions and credentials

Do not stop at changing passwords. Inventory and handle relevant access artifacts:

| Object | What to check or do |
| --- | --- |
| Web and mobile sessions | Destroy sessions in the session store; ensure apps validate session validity |
| Refresh tokens | Revoke grants or relevant refresh token families; stop further access token issuance |
| Access tokens | Determine rejection mechanisms for issued tokens and how long tokens may still be accepted |
| Personal access tokens, user-bound API keys | Revoke by owning identity; check usage paths outside the web UI |
| SSH keys, personal certificates | Remove from trust stores or apply corresponding revocation; check enforcing systems |
| MFA, passkeys, recovery codes | Invalidate server-side or unlink per policy; clean up remaining data on schedule |
| User-authorized app permissions | Handle related grants and credentials; distinguish user-scoped grants from independent app rights |

Do not assume deleting a credential record on the server erases key material on the user's device. What must be ensured is that the server no longer accepts that material for the blocked account.

### Step 4: Revoke permissions and deprovision at target systems

Remove group memberships, direct roles, ABAC attributes, temporary rights, and PAM special rights if any. Check permissions inherited from multiple sources; deleting one direct role may leave equivalent access via a group.

Next, deprovision across integrated applications. With SCIM-enabled systems, updating an inactive status and deleting a resource may carry different semantics on the target product. Determine each connector's capabilities and policies instead of assuming all targets physically delete identically.

Each target's result must have its own status: pending, succeeded, retry needed, or intervention required. An unresponsive target must never be marked complete merely because the request entered a queue.

### Step 5: Handle ownership and dependencies

Before cleaning up related records, determine which resources must be kept and who takes over:

- Documents, source repositories, dashboards, schedules, and groups owned by the user.
- Approval workflows, open tasks, and automated schedules.
- Integrations, OAuth clients, or workloads previously created by the user.
- Service accounts and shared secrets the user could previously access.
- Last-remaining admin privileges for a tenant or operations team.

Transferring resource ownership does not mean transferring passwords or sharing old accounts. If an automated job uses the departing employee's personal token, migrate it to a workload identity with minimum permissions and a clear operational owner.

For shared secrets the user knew, deleting their personal account does not erase those secrets from their memory or devices. Evaluate rotating secrets and confirming dependent systems updated. Workload identities also need their own lifecycle workflows; never auto-delete every workload simply because its original creator left.

### Step 6: Process data per policy

Classify data to determine appropriate actions:

| Data category | Processing decision needed |
| --- | --- |
| Personal profile and account preferences | Delete or transform per request scope and applicable policy |
| Secrets and authentication material | Stop accepting immediately upon blocking access; clean storage per secret management |
| Business content | Transfer, retain with limits, or delete per ownership and policy |
| Security logs and audit evidence | Retain minimal necessary info, restrict read access, apply retention limits |
| Search indexes, caches, analytics data | Propagate deletion or transformation; verify derived copies too |
| Backups and recovery snapshots | Apply expiration schedules, access controls, and procedures preventing policy-violating restoration |

Hold requirements for disputes, investigations, or defined obligations may affect when certain data can be purged. Retaining data does not require keeping the account in a login-capable state. Policies must specify what data is retained, the organization-confirmed basis, who may view it, and the next review date.

### Step 7: Verify and close by scope

Reconcile desired state against actual state across critical systems. Check both sessions predating deletion and non-SSO access paths.

Outcomes should distinguish:

- Access blocked within committed scope.
- Where deprovisioning finished or remains incomplete.
- Which data was deleted and which awaits policy retention.

If data deletion spans longer than permission revocation, the access-revocation job may close while the data-processing job continues separately. Never use "fully deleted" while unhandled or unverified items remain.

## 6. Why do JWTs, SSO, and local sessions require separate handling?

### 6.1. Self-contained JWTs may still be accepted

A resource server verifying only JWT signature and expiration may keep accepting an issued access token even after the IdP account is deleted. Deleting the account does not alter token contents or the resource server's verification logic.

Common design options include:

- Short-lived access tokens to limit the remaining usage window.
- Checking account or session status when handling requests, with clear cache policies.
- Introspection or centralized check points if token architecture and infrastructure support it.
- Revocation lists or account security versions actually checked by enforcers.

Every mechanism must be deployed where requests are accepted. A `tokenVersion` field in a database has no effect if the service only verifies JWT signatures and never reads or compares that version.

**Example:** an access token is issued at 09:00 and expires at 09:15. The account is blocked at 09:02. If the service only checks signature and `exp`, the token may remain accepted until expiration, potentially plus configured clock skew. If business requirements demand earlier blocking, additional checks or revocation must be enforced at the service.

Actual latency also depends on status caches, sync intervals, config propagation, and local sessions. A long-lived app session can outlast the token used to create it if the app does not force re-checks. Thus, access token lifetime alone is insufficient to deduce a cutoff bound for all access.

### 6.2. Ending SSO does not end every app session

The IdP and target apps may hold independent sessions. Destroying the IdP session usually blocks subsequent SSO authentications, but apps still must handle their own sessions. Federated logout mechanisms work only across components that support and implement them properly.

Also check fallback local accounts, VPNs, database access, SSH keys, and APIs. Application inventories and provisioning maps are foundational to avoid missing these paths.

### 6.3. Delegated grants and app identities are separate scopes

Tokens acting on behalf of a user must be addressed during that user's deletion. An application holding its own permissions via a workload identity can keep operating independently. Revoking the app creator's account does not replace evaluating and transferring ownership of the application.

Conversely, do not arbitrarily revoke every app identity simply because it relates to a deleted user. Base decisions on owner, purpose, and actual permissions to avoid disrupting services outside request scope.

## 7. Reliable orchestration design

Account deletion across multiple systems is a distributed workflow. Do not assume a single database transaction spans IdP, SaaS apps, session stores, API services, and data stores.

### 7.1. Durably persist blocking decisions and pending work

In systems with transactional databases, write the blocked state alongside an outbox event in one local transaction. Background workers read the outbox to perform remote steps.

```text
requestDeletion(actor, accountId, tenantId, requestId):
    requireAuthorized(actor, accountId, tenantId)

    transaction:
        previous = findRequest(tenantId, requestId)
        if previous exists:
            requireSameTargetAndIntent(previous, accountId, tenantId)
            return previous

        account = loadAccountForUpdate(accountId, tenantId)
        account.accessState = BLOCKED
        account.lifecycleVersion = account.lifecycleVersion + 1

        request = createDeletionRequest(
            requestId, accountId, tenantId, account.lifecycleVersion
        )
        insertOutboxEvent("AccountDeletionRequested", request)

    return request
```

This is illustrative pseudocode. Implementations need unique constraints on request keys within appropriate scope, concurrency handling, and consistent authorization checks. This transaction only guarantees local state and the event were saved; it does not prove remote systems have revoked permissions.

If the target account has already been purged, the system still needs minimal request info or lifecycle traces to recognize duplicate requests. How that info is retained must comply with data policy.

### 7.2. Idempotent handling and controlled retries

Orchestrators may resend the same task upon connection drops or missing responses. Each step must handle safe repeats, commonly called **idempotency**.

For example, "ensure target account is inactive" is easier to make idempotent than "toggle active status." For deletions, a response that the resource no longer exists may match desired state, but only after checking the right connector, tenant, and ID mapping. Do not treat every `404` as success if the wrong target might be getting called.

Store attempt counts, next retry time, error type, and per-target status. Use exponential backoff with jitter as needed to avoid overwhelming a failing service. Connector admin-permission errors must be handled differently from transient network failures.

### 7.3. Guarding against stale events and unintended reprovisioning

Typical risks:

- A previously scheduled account creation job executes after a deletion job.
- An old department-change event adds the account back into a permission group.
- Directory sync recreates the account because the source data has not updated yet.
- JIT provisioning creates a new account when the user signs in via SSO.

Use lifecycle versions, check desired state before every operation, and keep an appropriate recreation-blocking trace. If a target system lacks version checks, the orchestrator must serialize per account and reconcile afterward; remote jobs already started earlier must still be accounted for.

A **tombstone** is a minimal marker indicating an identity was deleted or blocked at a lifecycle version. It helps prevent reverse syncing, yet is itself data requiring management. Never retain full personal profiles indefinitely under the name "tombstone"; define minimal content and appropriate retention periods.

### 7.4. Handling in-flight actions

Blocking new requests may not stop a previously accepted job. A long-running data export job might still run using a permission context captured at start time.

For sensitive jobs, define permission re-check points, job cancellation capability, and conditions for returning results. Similarly, in-flight write requests may require status checks at commit time depending on the risk model. This is part of authorization enforcement design; it cannot be solved merely by deleting a user row.

### 7.5. Reconcile instead of trusting success notices

An API returning task accepted does not prove target state changed. Reconciliation compares desired state against observed state, prioritizing targets with critical privileges.

If a connector fails, the central account must stay blocked. Direct target-side revocation via a controlled workflow may be needed. Retrying or switching to manual steps must preserve the same audit trail, avoiding forgotten cleanup steps after emergency actions.

## 8. Soft delete, recovery, and re-provisioning

Soft delete can help fix mistakes, but a recoverable state does not mean access remains enabled. During the retention window, authentication paths and permissions must stay blocked per policy.

When recovering a soft-deleted account:

1. Verify who is permitted to request and approve recovery.
2. Re-verify validity of the HR relationship or organizational membership.
3. Re-grant permissions based on current role and least privilege.
4. Create appropriate credentials and sessions; never auto-restore revoked tokens.
5. Reconcile target apps and record a new lifecycle event.

Do not auto-restore all old privileges simply because linked data remains. A returning person may hold a different role and require different permissions.

If policy calls for creating a new account, that account needs a new identifier within managed scope. Do not reuse the old account's internal key, avoiding historical ambiguity and stale-event interference. If data inheritance is needed, perform it as an explicitly authorized transfer operation.

## 9. Backups and post-deletion auditing

### 9.1. Restoring from backup can revive stale states

Suppose an account was blocked on Wednesday, but the system restores from Monday's backup. That backup may contain active accounts, old permission groups, and data requested for deletion after the backup point.

Recovery procedures need a step reapplying lifecycle changes and deletion decisions occurring after the backup timestamp, followed by verification before opening access. The source used to reapply must be durable and appropriately recoverable; a deletion table living solely inside the rolled-back database itself may be insufficient.

For backups that do not support per-record deletion, establish expiration policies, access restrictions, and handling procedures during restore. Never claim data vanished everywhere simply because it was deleted from live serving systems.

### 9.2. Retaining minimal evidence

A useful audit trail may include:

- Request ID and account identifier within appropriate scope.
- Initiating principal, authority, and effective timestamp.
- State transitions and lifecycle versions.
- Per-target status, verification timestamp, and errors requiring action.
- Retained data items, review milestones, and disposition decisions.

Avoid logging token contents, MFA secrets, recovery codes, or full personal profiles. Internal identifiers and cross-event linkability also need protection. Audit logs require access controls, retention periods, and appropriate integrity protections.

## 10. Comprehensive example: employee with SSO and automated jobs

Ha leaves at 17:00. Ha has an SSO account, a session in a project management app, a source-repo personal access token, and a scheduled report using a personal token.

| Time or stage | Action | Evidence to observe |
| --- | --- | --- |
| Before 17:00 | Verify request from authoritative source, inventory provisioning and resources, prepare report migration to workload | Request has target account, tenant, effective time, and successor |
| At effective time | Block account at authoritative source, record durable revocation job | Blocked state committed; no further sessions or tokens issued via normal flows |
| During revocation | Destroy sessions, revoke refresh tokens and PATs, remove groups and roles | Results from session store, token service, and each permission system |
| Handling target apps | Disable or delete per connector capability; reconcile local access | Observed target state, not merely dispatch receipts |
| Handling dependencies | Finish migrating report to owned workload identity with right permissions | Report runs under new identity; old personal token rejected |
| Handling data | Transfer retained documents, clean profiles and derived data per policy | Processed list, retention-pending items, and next milestone |

Suppose the project management app temporarily loses connectivity. The orchestrator logs the error, retries, and maintains the central block. However, if the app holds local sessions and does not re-check the IdP, central blocking does not prove Ha lost access in that app. App-side blocking or enforcement-layer controls are needed, and the unmet gap must be recorded.

If report migration is unfinished, do not keep Ha's personal token active to keep the report running. Operations must handle the dependency via another valid identity or accept controlled downtime per business decision.

## 11. Common design mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Deleting only the `users` row | Sessions, tokens, or target accounts may remain usable | Design permission and credential revocation as mandatory steps |
| Blocking only SSO login | Local sessions and API paths may keep accessing | Inventory and enforce across every access path |
| Using email as deletion key | Can affect the wrong person if email is recycled | Use immutable IDs, tenant, and lifecycle version |
| Marking complete right on dispatch | Hides target errors or lag | Track results and reconcile actual state |
| Restoring accounts with all old rights | Brings back unneeded privileges | Re-grant permissions based on current need |
| Cascading deletion of all owned data | Loses organizational documents and resources | Classify, transfer, and set clear data relationship rules |
| Keeping account active to preserve evidence | User can keep accessing | Retain necessary data while blocking account usability |
| Recreating via sync or JIT | Deleted account reappears | Sync source status, block out-of-policy reprovisioning, handle stale events |
| Restoring backups and opening system immediately | Revived revoked accounts, permissions, or data | Reapply lifecycle decisions and verify before opening access |

## 12. Verification criteria for a deletion workflow

Before certifying a job complete, implementers should hold evidence for criteria matching system scope:

### Access

- Target account cannot start new logins or self-restore permissions via unauthorized flows.
- Old sessions, refresh tokens, personal access tokens, and scoped credentials have been handled.
- Access token acceptance windows and state propagation lags are measured or verified per design.
- Direct, inherited, and special permissions no longer permit actions against blocked state.
- In-flight jobs and sensitive data exports are handled per established policy.

### Target systems and dependencies

- Complete target list exists based on actual provisioning and out-of-catalog discoveries.
- Each target has an individual outcome; remaining errors have an owner and next step.
- Late events, duplicate requests, or resyncs do not accidentally re-provision the account.
- Retained resources have valid owners; workloads no longer depend on revoked personal tokens.

### Data and evidence

- Deleted, transferred, and retention-pending data are clearly distinguished.
- Policies for caches, indexes, derived data, and backups are built into the workflow.
- Logs suffice to explain who requested, what was done, and what remains missing, while limiting sensitive data.
- Backup restorations or account recoveries have controls preventing revival of old permissions.

These criteria support design and operational verification. Verification depth should reflect account type, data sensitivity, and system enforcement capabilities, rather than a single UI action labeled "Delete."

## 13. Self-practice exercise

Design a deletion workflow for an application with a central IdP, web sessions stored in Redis, JWT access tokens, and two SaaS applications.

1. Distinguish global account deletion from removing membership in one tenant.
2. List places that may keep accepting permissions after the IdP has blocked the account.
3. Choose how to bound the token usage window, stating enforcement points and cache impact.
4. Describe how to handle one SaaS app failing to respond during deprovisioning.
5. Design minimal data to block stale account-creation events arriving after a deletion command.
6. Classify profiles, business content, logs, and backups by data handling action.
7. State conditions to verify before closing the access-revocation job and the data-cleanup job.

An acceptable design must pinpoint **enforcement points**, **observable states**, **time bounds**, and **error handling**. Answering "delete user at IdP" describes only one action in the full lifecycle.

## 14. Takeaway

Account deletion in IAM is a clearly scoped workflow: verify requests, block access, revoke sessions and permissions, handle target systems, transfer dependencies, then process data and verify. Separating access state, provisioning state, and data state prevents declaring completion prematurely. Stable identifiers, idempotent handling, and reconciliation make the workflow resilient to distributed failures without accidentally re-granting permissions.

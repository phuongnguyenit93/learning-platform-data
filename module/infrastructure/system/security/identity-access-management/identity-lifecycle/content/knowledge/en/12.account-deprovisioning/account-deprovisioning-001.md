# What is Deprovisioning in IAM Identity Lifecycle Management?

**Account deprovisioning** is the process of revoking, disabling, or removing the right to use an account and its associated access permissions when the subject no longer has sufficient grounds for access. In **Identity and Access Management (IAM)**, deprovisioning is not merely deleting an account: it is a sequence of activities that brings **actual access** back to the state permitted by policy, while preserving the necessary data, ownership accountability, and audit evidence.

Deprovisioning is most commonly mentioned during the **Leaver** phase of the **Joiner–Mover–Leaver (JML)** model, such as when an employee resigns or a contractor's contract expires. However, deprovisioning also occurs during **Mover** when a user changes departments and must lose permissions from their previous role, or when an application, project, or service account is decommissioned.

Key takeaway: **disabling login at the Identity Provider (IdP) does not mean all permissions across all applications have been revoked**. An application may store local accounts, its own roles, active login sessions, or independent API keys; the process must verify state on every target system.

## 1. Distinguishing Deprovisioning from Related Operations

| Term | Meaning | Example |
| --- | --- | --- |
| **Provisioning** | Creating or updating accounts and permissions | Creating a new user in CRM, assigning the support group |
| **Deprovisioning** | Revoking access capabilities that are no longer permitted | Removing the accounting role, disabling the CRM account |
| **Disable / suspend** | Disabling the use of an account while potentially keeping the record | Setting the account to inactive |
| **Delete** | Removing an account or object according to system capabilities | Deleting the account after the appropriate retention period |
| **Revoke entitlement** | Revoking a specific permission without necessarily disabling the entire account | Removing the `invoice-approver` permission |
| **Revoke session/token** | Terminating the ability to use already-issued sessions/tokens | Revoking a refresh token or application session |
| **Offboarding** | A broader relationship-termination process beyond IAM | Handing over assets, data, and responsibilities |

**Disable, delete, and revoke are not interchangeable.** An account may be disabled to prevent access while still needing its record retained for audit requirements; a person transferring roles may only need old entitlements revoked while keeping their account and login method.

Proper deprovisioning must start from the question: **what actions is the subject no longer permitted to perform, on which resources, and starting from what time?**

## 2. Why is Deprovisioning a Critical Security Control?

If an employee has transferred departments but can still view financial data from their previous role, they possess **residual access**. If a contractor's contract has expired but their API key remains valid, the risk does not lie in their HR account status—it lies in the fact that the system still accepts that credential.

Deprovisioning helps:

1. **Enforce the principle of least privilege:** permissions that are no longer needed must be removed.
2. **Reduce privilege creep after Mover:** avoid retaining permissions simultaneously across multiple previously held positions.
3. **Prevent access after Leaver:** block logins and legacy access paths into systems.
4. **Protect data and continuity:** transfer ownership of data, workflows, or workloads before deleting dependent objects.
5. **Improve auditability:** provide evidence of which permissions were revoked, where, and when.

The process must also avoid the opposite mistake: accidentally deleting a shared service account and causing business systems to go down. It is essential to distinguish between **human subjects**, **technical accounts**, and **resources owned by that person**.

## 3. When Must Deprovisioning Be Triggered?

| Event | Typical Handling Scope | Notes |
| --- | --- | --- |
| **Leaver — termination** | Accounts, sessions, tokens, entitlements, privileged access | Based on the authoritative termination effective time |
| **Mover — role change** | Permissions no longer needed; account may be retained | Do not merely add permissions for the new role |
| **Partner contract expiration** | Memberships, B2B accounts, APIs, and project-based permissions | Consider both partner users and workloads |
| **Temporary access expiration** | Time-bound entitlements or roles | Revoke on time and reconcile at target |
| **Suspected account compromise** | Emergency lock and credential/session revocation | Follow incident response process; investigate separately |
| **Application or workload retirement** | Service accounts, keys, roles, and integrations | Handle dependencies and handover before deletion |

Not every event leads to deleting the root identity. A person moving from accounting to data analytics usually retains their **human identity**; the permissions to revoke are the accounting permissions no longer appropriate for the new job.

## 4. Deprovisioning Process from Source to Target System

```mermaid
flowchart TD
    A[Authoritative HR / Contract / System Event] --> B[Identify identity, effective date, and scope]
    B --> C[Discover accounts, roles, sessions, and credentials]
    C --> D[Evaluate permissions to revoke and resources to hand over]
    D --> E[Block access / revoke entitlements / sessions and tokens]
    E --> F[Sync via SCIM, connector, or custom API]
    F --> G[Read back state and check actual access]
    G --> H{Target state reached?}
    H -->|No| I[Remediate errors and track exceptions]
    I --> F
    H -->|Yes| J[Record audit log and close request]
```

### Step 1 — Ingest the Event and Determine Scope

The HRIS/HCM source, contract management system, or application owner must provide a **stable identifier**, relationship type, effective timestamp, and scope of change. Do not rely solely on name or email, because one person may use multiple accounts, have a separate privileged account, or have had their email changed.

For urgent terminations, policy may require blocking access immediately once the event is confirmed. Do not let waiting for routine access-provisioning approval workflows delay security revocation.

### Step 2 — Inventory Accounts and Permissions

Starting from an identity, IAM must identify:

- Accounts at the IdP, directory, SaaS, internal systems, and legacy applications.
- Groups, **RBAC** roles, direct permissions, inherited permissions, and **ABAC** conditions.
- Administrative accounts, temporary permissions, or emergency access.
- SSO sessions, application sessions, refresh tokens, and still-usable credentials.
- API keys, service accounts, or workloads with ownership or dependency relationships that require review.
- Data, shared resources, or approval workflows that need handover.

An inventory based solely on IdP groups can miss local roles inside applications. Therefore, the ability to **reconcile permissions at the target** is just as important as the ability to issue revocation commands.

### Step 3 — Determine the Target State

For a Leaver, the desired state is typically **unable to authenticate or access** resources belonging to the terminated relationship. For a Mover, the desired state is **retaining full new permissions while no longer having old permissions**.

This can be expressed simply as:

```text
current_permissions = actual permissions across systems
target_permissions  = permissions allowed after the event
to_revoke           = current_permissions - target_permissions
to_keep             = current_permissions ∩ target_permissions
```

This is a logical model. In practice, there are also temporary permissions, nested groups, resource-based conditions, and approved exceptions. Permissions retained for handover must have a clearly documented deadline and accountable owner, and verification steps must not be skipped.

### Step 4 — Execute Access Blocking and Revocation

The system can disable the account at the IdP, use **SCIM** or connectors to update user/group status, and use dedicated APIs to remove entitlements. Systems that only support manual operations require a workflow with an accountable owner, evidence, and a processing deadline.

**SSO is a federated authentication method, not a complete deprovisioning tool.** Disabling the IdP may prevent new logins, but does not always terminate already-existing application sessions. Similarly, SCIM may support updating accounts without automatically revoking all access tokens.

For sensitive accounts, revoking sessions, refresh tokens, API keys, credentials, and administrative permissions should be evaluated in parallel with disabling the account.

### Step 5 — Reconcile and Verify

After each operation, check the **actual** state of the account, roles, groups, and sessions at the target. Distinguish between:

- **Request sent:** the connector accepted the task.
- **Target responded:** the system reported receiving or processing the operation.
- **Target reached desired state:** readback and permission checks confirm the result.

A successful HTTP status does not always prove permissions have been completely removed, especially when an application applies changes asynchronously or uses caching. The process must log errors, retry safely, and route exceptions to an owner for handling; never mark as complete without sufficient evidence per policy.

### Step 6 — Handover, Retention, and Lifecycle Closure

Do not automatically delete business data along with the account without reviewing retention obligations, regulatory requirements, and application dependencies. Document folders, dashboards, scheduled jobs, integration keys, and approval workflows may need to be transferred to a new owner.

**Permanent deletion** of an account can take place after access has been blocked and the appropriate retention period has expired, if policy permits. Deprovisioning prioritizes **blocking invalid access** first; it does not mean immediately deleting all data associated with the subject.

## 5. Leaver Example: Employee Leaves but CRM Retains an Old Session

Suppose Minh's termination is effective at 17:00. Minh has an IdP account, a CRM account, a test admin account, and an API key used for personal reporting.

| Object | Measure | Verification Required |
| --- | --- | --- |
| IdP account | Disable at the Leaver effective time | New logins are not possible |
| CRM account | Disable via connector or API | Status in CRM and actual data-read permissions |
| Pre-17:00 CRM session | Revoke or block at the enforcement point | Old cookie can no longer exercise permissions |
| Admin account | Revoke privileges / disable account | No remaining administrative access path |
| Personal API key | Revoke and stop accepting the key | API calls with the old key are rejected |
| Dashboards owned by Minh | Hand over per process | Recipient continues operations without restoring Minh's permissions |

If CRM uses self-contained access tokens (such as JWTs) and only verifies signature, `exp`, `iss`, and `aud`, an old token may still be accepted until expiration even though the IdP has disabled the account. Depending on the architecture, the organization may use short-lived tokens, introspection, access-state checks, or revocation lists to reduce the **residual access window**. Do not claim tokens are invalidated immediately without an appropriate mechanism and evidence.

## 6. Deprovisioning in Mover: Revoke Permissions, Not Identity

Suppose Ha transfers from Finance to Data Analytics:

1. HR confirms the Mover event and effective date.
2. IAM computes target roles under **RBAC/ABAC**, including the new resource scope.
3. The `invoice-preparer` permission and no-longer-appropriate finance permissions are revoked.
4. The `analytics-reader` permission is granted per policy, and necessary common permissions are retained.
5. IAM reads back actual entitlements at the accounting application and analytics platform.
6. Sessions or tokens containing old permissions are evaluated and handled according to the application's mechanism.

If old permissions persist, the user can accumulate privileges across multiple positions. Conversely, if old permissions are revoked without granting sufficient new permissions, the Mover process is also incomplete from a business standpoint. Therefore, **both excess permissions and missing permissions** must be measured.

## 7. Service Accounts and Workload-Owned Permissions

A departing employee may have created or maintained **service accounts** for multiple applications. A shared service account should not be deleted solely because an individual owner left the organization if doing so disrupts business operations. Instead, you must:

- Identify the workload actually using the credential and the new business/technical owner.
- Revoke the departing employee's ability to view or modify secrets, vaults, and service configurations.
- Rotate credentials, certificates, or keys when there is a risk they were known or held by the individual.
- Review API scopes, roles, and least-privilege permissions of the workload.
- Retire and deprovision the technical identity when the workload is no longer in use, after handling dependencies.

Prefer **workload identity federation** or short-lived credentials when the platform supports them; do not use long-lived personal tokens to run automated tasks.

## 8. Auditing, Exceptions, and Measurement Metrics

A deprovisioning record must show **who or which workload**, which source event, **which permissions must be revoked**, which systems are affected, when revocation must take effect, what the outcome was, and who handles errors.

| Metric | What to Measure |
| --- | --- |
| **Time to revoke** | Time from event effective timestamp until actual access is blocked |
| **Coverage** | Percentage of accounts/applications discovered and brought into scope |
| **Reconciliation success** | Percentage of target systems confirming the desired state |
| **Residual entitlements** | Number of permissions without justification that remain valid |
| **Orphaned accounts** | Number of accounts that cannot be linked to a valid identity or owner |
| **Overdue exceptions** | Unrevoked permissions past deadline or lacking risk-mitigation controls |

Logs must record identity ID, correlation ID, timestamp, decision, update outcome, and reconciliation evidence; **never log passwords, raw tokens, API keys, or private keys**. Where a target application does not support automated revocation, there must be an owner, manual procedure, deadline, and independent verification commensurate with the risk.

## 9. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Disabling only the IdP | Local apps or old sessions still grant access | Reconcile each target system and handle sessions/tokens |
| Treating SCIM success as completion | Roles/ACLs or tokens remain unrevoked | Perform readback and verify actual access |
| Forgetting privileged accounts | Sensitive access paths remain after Leaver | Inventory PAM, secondary accounts, and temporary privileges |
| Deleting accounts before handover | Loss of data ownership, task disruption | Separate access blocking, handover, retention, and deletion |
| Forgetting service identities | API keys or workloads become orphaned | Manage owners and workload lifecycles separately |
| Only adding permissions on Mover | Privilege creep | Compute target permissions and revoke the difference |
| Failing to handle sync errors | Residual access goes undetected | Safe retry, alerting, reconciliation, and exception management |

## 10. Self-Check Questions

**Scenario A:** HR records an employee resignation and the IdP disables the account, but CRM still accepts an old session. Is deprovisioning complete? **No.** The CRM session must be handled and access denial verified.

**Scenario B:** An employee transfers departments; accounting permissions were revoked and analytics permissions were granted, but a local accounting role remains in a legacy app. Is there a risk? **Yes.** This is residual access and must be reconciled and removed at the target.

**Scenario C:** A service account running a critical job was created by a departing employee. Should that account be deleted immediately? **Not automatically.** First identify a new owner, handle secrets and dependencies, and then revoke only the permissions that are no longer valid.

**Scenario D:** A connector returns success, but entitlements cannot be read back. Can revocation be declared certain? **No.** An approved verification method must be used, or an exception, evidence limitation, and residual risk must be recorded.

**Scenario E:** A contractor's temporary access has expired, but a new contract has not yet been confirmed. Should it be automatically extended? **No.** Access must be based on a valid relationship and approval; without sufficient grounds, permissions must expire per policy.

## Key Takeaways

**Deprovisioning** is the process of controlling the **invalidation of access permissions**, not merely deleting an account. Within the **Joiner–Mover–Leaver** lifecycle, deprovisioning must combine events from authoritative sources, **IdP/SSO**, **SCIM/connectors**, **RBAC/ABAC** controls, session/token/credential management, service accounts, and auditing. A request is reliably complete only when **actual permissions at the target systems** have reached the desired state or any remaining exceptions are explicitly governed, thereby reducing residual access.

# Deleting Accounts in Account Deprovisioning (IAM)

An employee has resigned, their account on the Identity Provider (IdP) has been disabled, and permission groups have been revoked. A few weeks later, the operations team wants to **permanently delete the account** so no old account remains in applications. However, that account might own project documents, automated schedules, approval histories, or records required for audit retention. Deleting too early can cause loss of necessary data; keeping an active account too long can allow residual access to persist.

In **Account Deprovisioning**, **account deletion** is the operation of removing an account record from a system according to lifecycle policy, after access capability has been controlled, dependencies handled, and data retention requirements satisfied. This is typically a step **after blocking access and revoking permissions** during the **Leaver** phase of the **Joiner–Mover–Leaver (JML)** model. However, there are cases where an account must be deleted to fix duplicate provisioning errors or end an integration, not strictly when an employee leaves.

This lesson focuses on **when to delete an account, what to prepare, how to execute it, and how to verify it**. Examples connect **IdP, SSO, SCIM, RBAC/ABAC, privileged accounts, service accounts, and auditing**, as well as methods to reduce **residual access**.

## 1. What is Account Deletion?

An **Account** is an object managed by a system to recognize a subject and associate that subject with login state, permissions, resources, or usage history. An **organizational identity** may link to multiple accounts: an IdP account, a SaaS application account, an internal account, a separate administrative account, and environment-scoped accounts.

**Deleting an account** is the operation that causes the target account object to no longer exist or no longer be presented as an active object under the system's contract. However, the word "delete" can carry different meanings depending on the product:

- **Hard delete:** removes the primary object from the active data store per product behavior; recoverability and copy handling depend on system policy.
- **Soft delete:** marks the object as deleted or moves it to a holding area, recoverable for a certain period.
- **Scheduled deletion:** schedules deletion after a retention period, recovery waiting period, or additional conditions.
- **Logical deactivation:** merely disables account usage; this is a different operation from deletion even though some product UIs lump it under the label "remove user".

You cannot infer that **clicking Delete in the UI** means all data, sessions, tokens, or backup copies vanish immediately. The outcome must be understood according to the **API contract and actual storage mechanisms** of that system.

### 1.1. Distinguishing Identity, Account, Permissions, and Data

| Component | Meaning | Considerations When Deleting an Account |
|---|---|---|
| **Organizational identity** | Record representing a person, contractor, or workload in IAM scope. | May need to retain identity, status, and history for audit or rehire. |
| **Target account** | Object in IdP, SaaS, internal system, or cloud. | The object being deleted per system. |
| **Entitlement / role** | Permissions of the account or principal over resources. | Must be revoked or verified no longer effective. |
| **Credential / token** | Secret or authenticator used to log in / call APIs. | Must be handled independently if still accepted after account deletion. |
| **Session** | Already-opened access session. | May persist until terminated or expired per system mechanism. |
| **Owned resource** | Documents, keys, repositories, jobs, records, or configs owned by the account. | May need handover, retention, or deletion under separate policy. |
| **Audit record** | Evidence of access and changes. | Must retain per retention and access policy, separate from login rights. |

An account may be deleted while the organizational identity remains archived; this helps track who previously accessed systems and what permissions were revoked. Conversely, deleting the source identity while target accounts still exist can turn those accounts into **orphan accounts** that are hard to trace.

### 1.2. How Account Deletion Differs from Disabling or Revoking Permissions

| Action | Primary Goal | Recoverable? | Assurance to Check |
|---|---|---|---|
| **Disable / suspend account** | Block or restrict account usage per system mechanism. | Usually reactivable if policy permits. | New logins blocked; old sessions/tokens handled separately. |
| **Revoke entitlement** | Remove a permission, group, role, or delegation. | Can be re-granted via workflow. | No remaining effective access violating policy. |
| **Revoke credential/session** | Make credentials or sessions no longer accepted. | Depends on type; new credentials usually need reissuance. | Target actually rejects old credentials/sessions. |
| **Delete account** | Remove account object from system per deletion contract. | Depends on hard/soft delete and recovery window. | Account no longer exists in API/registry and no access paths remain. |
| **Archive/retain records** | Keep justified data/records without maintaining access. | Has separate retrieval process. | Retention evidence follows policy, does not reactivate account. |

**Disabling login immediately** and **deleting the object later** are usually two different milestones. In an urgent Leaver scenario, do not wait until data deletion is permitted before blocking access.

## 2. When Should an Account Be Deleted?

Deleting an account requires a **trusted source event, valid policy, and completion conditions**. Common scenarios include:

1. **Leaver with access blocking complete:** the employee or contractor has left the organization, the target account is no longer needed for work, and data/resources have been handled per regulations.
2. **Temporary account expired:** accounts for trials or short-term collaborations have passed expiration and are no longer needed.
3. **Fixing mistakenly created or duplicate accounts:** non-primary records selected for removal; avoid confusing with the real identity and migrate data if any.
4. **Application or tenant decommissioned:** accounts scoped strictly to that application can be deleted as part of the system shutdown process.
5. **Service/workload retired:** service accounts, principals, or bots no longer used by any workload.
6. **Valid data erasure request:** data protection policies or data subject rights may require processing accounts and related data within applicable law.

Each scenario has different **approval workflows, data retention needs, and technical constraints**. Do not impose a rule of "employee leaves = delete everything immediately" across all accounts, nor keep accounts forever once they no longer have a valid subject.

### 2.1. Evaluating Conditions Before Deletion

| Question | Why It Must Be Answered |
|---|---|
| Has the identity lost eligibility to use this account? | Avoid deleting an active person's account or the wrong record. |
| Is the account still a valid access path for a workload/application? | Avoid disrupting running integrations. |
| Have access, permissions, sessions, and related credentials been blocked/revoked? | Reduce residual access risk while awaiting deletion. |
| Are there resources or data owned by the account? | Avoid losing documents, schedules, admin keys, and business records. |
| Is there a retention requirement or deletion hold? | Meet record-keeping policies, investigations, or legal obligations. |
| Can the account or data be recovered if operated by mistake? | Assess irreversibility before applying. |
| Who has authority to approve deletion? | Prevent misuse of admin functions and enforce SoD controls. |
| How can account deletion at the target be proven? | Do not confuse command acknowledgment with completion. |

**Termination of personnel status** does not automatically dictate the **data deletion schedule**. Organizations must separate access revocation policy from information retention/deletion schedules.

## 3. Account Deletion in the Joiner–Mover–Leaver Lifecycle

### 3.1. Joiner: Preparing for Deprovisionability From Creation

During initial account provisioning, the system should record:

- **Source identity** and stable correlation key.
- **Target system**, target account identifier, and provisioning method.
- **Owner**, intended purpose, account type, environment, and effective date.
- **Granted permission types**, grant path, and corresponding revocation mechanism.
- **Dependent resources** created later and how to hand them over.
- **Retention/deletion policy** applicable to the target's accounts and data.

If accounts are created without owners, target ID mappings, or known disablement methods, the organization will struggle to deprovision thoroughly upon Leaver.

### 3.2. Mover: Usually Adjust Permissions, Not Yet Delete Account

When an employee changes departments, IAM should typically **recompute target permissions**, remove old roles/groups, and grant new roles/groups. Account deletion may be needed if the person **no longer has rights to use a dedicated application** from the former department and policy requires cleaning up the account after a waiting period.

For example, an employee moves from Support to Finance:

- Keep the IdP account and organizational identity to continue working.
- Remove CRM permissions that are no longer appropriate.
- Grant Finance reporting permissions upon approval.
- If CRM only serves Support, **disable and schedule deletion of the CRM account** once related data/resources are handled.
- Ensure CRM sessions and credentials are revoked per application capability.

Thus, Mover can trigger deprovisioning of **certain target accounts**, without deleting all accounts of the employee.

### 3.3. Leaver: Block Access First, Clean Up Accounts per Policy

A Leaver flow may proceed through:

1. Receive an authoritative employment termination event.
2. At the effective time, **disable login** and revoke permissions, sessions, tokens, and credentials where required.
3. Verify access paths have been blocked.
4. Hand over resources, schedules, ownership, and administrative rights.
5. Evaluate retention, legal holds, and policy exceptions.
6. When eligible, send **account deletion** operations to each target application.
7. Read back state, monitor errors, and store evidence.
8. Securely retain necessary records without preserving login rights for the departed person.

The **Leaver** event and the **DeleteEligible** event should be treated as separate milestones in design if the organization has retention requirements.

## 4. Identifying the Right Account to Delete

The most severe risk of a Delete command is **targeting the wrong object**. One person can have multiple accounts; an email address can be reused; and applications may use different IDs.

### 4.1. Mapping Model

```text
Organizational identity: person-1045
    │
    ├── IdP account: idp-user-f75
    ├── SaaS CRM: crm-user-218
    ├── Cloud account: cloud-principal-a31
    └── Admin account: admin-user-1045

Target applications use their own targetAccountId;
IAM maintains the mapping person-1045 → targetAccountId.
```

Every delete operation must resolve the exact **target system + target account ID**. Never look up and delete accounts purely by display name or matching email, especially when old accounts, new accounts, separate admin accounts, or external guests exist.

### 4.2. Example Data for Constructing a Delete Command

```json
{
  "eventId": "offboard-2026-0421",
  "subjectId": "person-1045",
  "targetSystem": "crm-saas",
  "targetAccountId": "crm-user-218",
  "sourceStatus": "TERMINATED",
  "terminationEffectiveAt": "2026-12-15T17:00:00+07:00",
  "deleteEligibleAt": "2027-01-15T00:00:00+07:00",
  "deletePolicy": "crm-account-retention-v2",
  "requestedAction": "DELETE_ACCOUNT",
  "approvalReference": "approval-8102"
}
```

This is an **illustrative schema**, not a real API payload. Dates, policies, and IDs are synthetic data. In implementation, determine the authoritative source for `sourceStatus`, how `deleteEligibleAt` is calculated, and how to verify no recent change has invalidated the deletion command.

### 4.3. Checking Rehires and Duplicate Identities

Suppose an employee leaves and returns before the old account is deleted. A scheduled deletion job running from the old schedule could delete an account now used for the new employment if it fails to recheck source status.

Before applying Delete:

- Re-read the **current state** of the identity and employment relationship.
- Compare the **event/retention policy version** against the stored deletion plan.
- Verify the target account still maps to the exact subject and has not been reassigned to someone else.
- Halt or adjust the plan if there is an approved **rehire, reactivation, or owner change**.
- Never automatically restore old entitlements for a rehired person merely because the account has not yet been deleted.

## 5. Inventorying Dependencies Before Deletion

An account may be a **resource owner** or referenced across many business flows. Before deleting, check dependencies that cannot be resolved merely by removing permission groups.

| Dependency Type | Example | Action to Consider |
|---|---|---|
| **Files and documents** | Shared folders, user-owned documents. | Transfer owner or archive per policy before deleting account. |
| **Repositories and projects** | Personal repositories used by a project. | Transfer owner, lock branches, reassign maintainers. |
| **Schedules and automation** | Jobs configured to run with user tokens. | Replace authentication mechanism with appropriate workload identity. |
| **Cloud apps and resources** | Projects, dashboards, subscriptions, or principal-dependent resources. | Verify management rights post-deletion; hand over ownership. |
| **Approvals and workflows** | Requests pending approval by manager or old account. | Reroute to an authorized approver. |
| **Email / calendars** | Mailboxes or calendars containing handover information. | Handle per retention and privacy requirements. |
| **Related technical accounts** | Service accounts previously managed by the employee. | Transfer owner; revoke personal permissions; evaluate secrets. |
| **Logs and transaction records** | Audit trail of who created, approved, or edited data. | Retain audit per policy using stable IDs. |
| **Keys and certificates** | SSH keys, API keys, or certificates issued under the account. | Revoke or rotate as needed; verify actual access paths. |

Never **keep a Leaver's login access active** just because resources have not been handed over yet. You can disable the account first, keep data in a protected state during handover, and delete the object only after conditions are satisfied.

### 5.1. Resources to Retain vs. Personal Access to Retain

A document created by a departing person may still be a necessary business asset. Data can be transferred to another manager per policy, but that **does not require keeping the old account active**.

Similarly, an application account may be the owner of an integration. Before deleting the account, determine how to transfer ownership or reconfigure the integration rather than silently breaking production processes.

## 6. Retention Policies, Data Deletion, and Irreversibility

### 6.1. Retention and Legal Hold

Not all data attached to an account is deleted at the same time. Certain records must be kept to meet accounting, audit, safety, investigative, or legal requirements. There are **legal hold** situations that pause deletion of data within the preservation scope.

Organizations must distinguish:

- **Time to block access:** when the subject loses eligibility to use the system.
- **Time account becomes eligible for deletion:** after dependency and policy checks.
- **Time data is deleted/anonymized:** based on data type, system, and retention basis.
- **Time backups expire:** dependent on backup cycles and recovery policies.
- **Audit retention period:** may differ from the lifespan of an active account.

An account Delete command does not automatically erase all traces in backups, replicas, or logs. When fulfilling personal data deletion requests, identify **data scope**, valid retention exceptions, and execution mechanisms on each system under applicable law.

### 6.2. Soft Delete, Hard Delete, and Recovery

| Mechanism | Typical Behavior | What Must Be Clarified |
|---|---|---|
| **Disable** | Account still exists but is blocked from use. | Are old sessions/tokens and local accounts blocked? |
| **Soft delete** | Account moves to deleted state or deleted area. | How long can it be recovered, and do permissions come back? |
| **Hard delete** | Object is removed from active account store. | Where do data, backups, audits, and external links remain? |
| **Tombstone** | Retains minimal technical marker that account was deleted. | Purpose, retained fields, and duration. |
| **Anonymization** | Removes or transforms identifying info using an approved method. | Does it genuinely meet data protection goals or just rename display name? |

In some applications, deleting an account may cascade-delete resources or switch them to an "owner unknown" state. Understand each product's behavior before calling the API.

### 6.3. Recovery Plan for Accidental Deletion

If an account is still within a soft-delete window, recovery may be feasible; however, **recovering an account does not mean automatically restoring all old permissions**. The workflow must verify identity, rationale, approval, and current target permissions.

With irreversible hard deletes, the recovery option may only be **creating a new account and restoring valid data from sources/backups**, with no guarantee of restoring the entire old technical identity. Understand this risk before deleting.

## 7. Safe Account Deletion Workflow

A process can comprise stages from verification to closure.

### Step 1 — Receive an Authoritative Trigger

Receive a Leaver event, account expiration, application retirement, or valid deletion decision. Log event ID, subject, source, timestamp, and operation type. Never allow an unauthenticated request to arbitrarily specify an account ID for deletion.

### Step 2 — Verify the Target Account

Map the source identity to the application account. Read back current status to ensure the account still belongs to the right subject; check for duplicates or whether the account has already changed owners.

### Step 3 — Ensure Access Is Blocked

If the event invalidated access eligibility, disable login and revoke privileged access, groups, sessions, and revocable credentials. Do not wait for the data deletion schedule to perform this step.

### Step 4 — Gather Dependencies and Retention Conditions

List resources owned by the account, pending requests, mandatory retained data, legal holds, and handover requirements. Assess the risk of irreversible deletion.

### Step 5 — Formulate Decision and Approval

Based on policy and authorized owners, determine whether to keep disabled, soft delete, hard delete, or handle manually. For sensitive accounts, require separation between requester, executor, and verifier where policy mandates.

### Step 6 — Execute per Target System Contract

Use SCIM, custom APIs, connectors, or manual admin tasks to delete the **exact account ID**. Record request ID and outcome. For applications that disallow immediate deletion due to dependent data, track the plan and owner instead of forcing data-losing operations.

### Step 7 — Readback and Reconciliation

Re-query the target account, verify deletion state per the system's contract, along with any remaining login paths or permissions. An API 200/204 result proves only one step of the workflow and does not replace all necessary checks.

### Step 8 — Save Audit and Close Task

Save evidence, policy version, per-system results, handed-over resources, and exceptions. Schedule follow-up checks when deletion is asynchronous or involves a soft-delete window.

### 7.1. State Diagram

```mermaid
flowchart TD
    E["Valid Deletion Event"] --> V["Verify identity, account ID, and source"]
    V --> B["Block access / revoke required permissions"]
    B --> D["Check dependencies, ownership, retention"]
    D --> Q{"Eligible for deletion?"}
    Q -->|"No"| H["Keep disabled, open handover / review request"]
    H --> D
    Q -->|"Yes"| A["Approve and select soft/hard delete"]
    A --> X["SCIM / API / connector / manual operation"]
    X --> R{"Target readback meets criteria?"}
    R -->|"Yes"| L["Audit, close task, and schedule post-check"]
    R -->|"No"| F["Controlled retry / escalation"]
    F --> R
```

The diagram is an **illustrative operational model**. In urgent Leaver cases, the access-blocking step may need to run in parallel and take immediate priority at the event effective time, while handover and account deletion occur later.

## 8. Deleting Accounts via IdP, SCIM, and Connectors

### 8.1. IdP and SSO

The IdP is often a primary source for authentication, linked accounts, and groups. **Single Sign-On (SSO)** allows applications to trust authentication results from the IdP via protocols like SAML or OpenID Connect (OIDC).

When an IdP account is deleted:

- SSO applications may disallow creating new login sessions via that IdP.
- **Already-open sessions** at applications may persist depending on lifetime/mechanisms.
- Applications with **local accounts** may still allow direct login.
- Permissions or accounts provisioned via SCIM/API may still exist until handled by the deprovision workflow.
- Secrets, API keys, or tokens issued by other systems may still require separate revocation.

Therefore, **deleting an account at the IdP does not replace handling each target account**. Before deleting the IdP account itself, ensure mapping data remains available to identify targets needing cleanup; avoid losing track of lingering accounts.

### 8.2. What Is SCIM DELETE?

**System for Cross-domain Identity Management (SCIM)** provides APIs to manage standard resources such as User and Group on supporting systems. For an identified User resource, SCIM 2.0 provides a **DELETE** operation on the resource path.

Illustrative HTTP example:

```http
DELETE /scim/v2/Users/scim-user-218 HTTP/1.1
Host: example.invalid
Authorization: Bearer <access-token>
```

Upon successful SCIM processing, the server typically responds with **`204 No Content`**. A subsequent GET or query by ID after deletion may indicate the resource is no longer found, such as `404 Not Found`, per SCIM behavior. Nevertheless, follow the **actual contract and implementation documentation** of the SCIM provider; some products have soft-delete mechanisms, slow synchronization, or distinct archive states.

**Important:** The ID in `/Users/{id}` must be the **SCIM resource ID at the target application**, not defaulting to an employeeId or email from HRIS. A DELETE command with the wrong ID can delete someone else's account.

### 8.3. SCIM active=false Does Not Mean DELETE

In SCIM, the `active` attribute can represent whether the User is considered active, depending on supported features. Updating a User to `active=false` is a **state change**; it differs from calling DELETE to remove the resource.

| Command / Measure | Objective | What Still Needs Checking |
|---|---|---|
| Update `active=false` | Disable User in supporting application. | How the app handles logins, sessions, permissions, and data. |
| Remove Group membership | Revoke permissions granted via group. | Do direct roles or other groups retain permissions? |
| DELETE User | Delete User resource per SCIM/server. | Do resources, soft-delete, local accounts, logs, and tokens remain? |
| Delete a User directly in target UI | Make change bypassing provisioning source. | Will the connector recreate it upon sync? |
| Stop syncing from IdP | Halt or alter provisioning per policy. | Was the target account disabled/deleted or left untouched? |

**SCIM is not a protocol for managing every kind of secret, session, or token.** If an account has API keys or internal permissions outside SCIM's management scope, the organization needs dedicated APIs, connectors, or manual tasks to handle them.

### 8.4. Deletion Order Between IdP and Applications

Do not apply a single rigid order to all systems. A useful guideline is:

1. Block risky access paths at the effective time.
2. Preserve the **identity ↔ target account map** in the registry/audit.
3. Revoke permissions and handle dependencies per application.
4. Delete target accounts per policy.
5. Delete the source management record or central account only when reconciliation and retention conditions remain satisfied.

In practice, connectors may automatically delete targets when a source changes. Understand this behavior thoroughly and protect related data before running bulk operations.

### 8.5. Custom APIs and Applications Without Deletion Support

Some applications only allow **disable** because transaction records directly reference the account; others have only proprietary admin APIs or manual UI operations.

Where deletion is not supported, the organization can use a disabled state, hide from active views, or preserve records via an approved mechanism. The task must clearly record **product capability, achieved state, and inability to delete**, never marking deletion complete if no corresponding operation exists.

## 9. RBAC, ABAC, and Special Permissions After Deletion

### 9.1. Role-Based Permissions (RBAC)

**Role-Based Access Control (RBAC)** can grant permissions through direct roles, groups, or nested groups. When an account is deleted, verify whether related grants are actually removed per target behavior.

Example:

```text
person-1045
  ├── IdP group: operations
  │     └── Role: reports.read
  ├── Target direct role: billing-admin
  └── App-local account: legacy-admin-1045
```

Deleting the User in the reporting application **does not prove** that the `billing-admin` role in another application or the `legacy-admin-1045` account has been revoked.

### 9.2. Attributes and Context (ABAC)

**Attribute-Based Access Control (ABAC)** uses identity status, department, role, resource scope, and context to make decisions. A deleted account may still exist as a subject claim in an old token, depending on the mechanism.

Policy example:

```text
allow request when:
    subject.lifecycleState == ACTIVE
    AND account.isEnabled
    AND resource.ownerDepartment == subject.department
    AND request meets authentication conditions
```

This is **pseudocode**, not standard policy syntax. If a resource server relies only on a valid self-contained token without checking current state, deleting the account at the source may **not suffice to block the token immediately**. Consider TTL, revocation, introspection, or target-side policies per implementation capability.

### 9.3. Administrative Accounts Require Closer Inspection

For Administrators, before deleting, also examine:

- Separate administrative accounts and admin groups/roles.
- **Privileged Access Management (PAM)** and **Just-in-Time (JIT)** elevation capabilities.
- **Eligible** roles in privileged identity management systems, even if currently inactive.
- Console sessions, SSH, VPN, bastion, and access keys.
- Permissions to edit policies, assign roles, trusts, or secrets that enable **indirect self-escalation**.
- Separately governed break-glass accounts and handover mechanisms.

Do not delete an organization-wide break-glass account just because one custodian resigns. Revoke that individual's **personal access**, rotate credentials if needed, and maintain valid recovery procedures.

## 10. Deleting Workload and Service Accounts

**Service accounts, bots, workload identities, or CI/CD principals** also have lifecycles, though their trigger events may be **application retirement, pipeline cancellation, or integration changes**, rather than HRIS Leaver.

### 10.1. Why Not Automatically Delete When the Owner Resigns?

Suppose an employee created the service account `svc-payment-sync`. When the employee leaves, the process should:

1. Revoke the employee's personal access to secrets and technical accounts.
2. Check which workload the service account serves.
3. Transfer **owner team** and accountable custodian to the appropriate team.
4. Assess credentials the departing person could have accessed; rotate as needed.
5. Verify whether the service account's permissions remain appropriate for the workload's purpose.
6. Delete the service account only if the workload is retired or that identity is no longer needed.

Immediately deleting a running service account can break payments, backups, data synchronization, or production deployments. Conversely, keeping an account forever for a retired workload creates an **orphan machine identity**.

### 10.2. Service Account Deletion Flow When Workload Is Retired

| Step | Check |
|---|---|
| Verify workload decommission | Trusted source decision and accountable owner exist. |
| Check dependencies | Do cron jobs, containers, APIs, secrets, or integrations still use the principal? |
| Block new credential issuance | Prevent the old workload from obtaining new tokens or certs. |
| Revoke permissions | Remove roles, policies, bindings, trusts, and direct grants. |
| Revoke secrets/credentials | API keys, client secrets, SSH keys, certificates; verify old ones are blocked. |
| Delete account/principal | Execute via IAM or API using exact target ID. |
| Reconcile | Principal no longer exists, remaining apps run without unexpected errors. |
| Save evidence | Owner, rationale, timestamp, outcome, and exceptions. |

Machine accounts should have **inventory, owner, purpose, environment, review deadline, and decommission method** defined from creation.

## 11. Handling Errors, Duplicate Events, and Accidental Deletion

### 11.1. Idempotency

Workflows may receive the same event multiple times. If Delete already succeeded, rerunning the command may return a **resource not found** status.

This **may** align with the desired state, but must be evaluated in context:

- Was the first command ever sent to the **right target account**?
- Is there evidence the previous deletion was executed?
- Does the account genuinely not exist, or is it hidden due to permission/API errors?
- Is there a new account reusing the same name under a different ID?

**Do not treat every 404 as a successful deletion**: a 404 can also stem from a wrong ID or a target not supporting queries as expected. Combine stable IDs, request logs, and contract-based readback.

### 11.2. Out-of-Order Events

Example:

- 12/01: HRIS emits a Leaver event.
- 12/05: the person is rehired under a new decision; the identity is activated per policy.
- 12/10: the old scheduled deletion job runs without rechecking state.
- Result: the account serving the new employment is deleted by mistake.

The solution is to **revalidate before DELETE**: read current state, source version, target account mapping, eligibility timestamp, and policy conditions. Never trust that a task scheduled weeks ago remains valid at execution time.

### 11.3. Safely Re-executable Process

```text
deleteAccountWhenEligible(job):
    verifyTrustedJobAndActor(job)

    current = fetchAuthoritativeState(job.subjectId)
    target = resolveTargetAccount(job.targetSystem, job.targetAccountId)

    if current does not authorize deletion:
        recordPolicyBlock(job)
        return

    if target is ambiguous or reassigned:
        escalateForReview(job)
        return

    ensureAccessBlocked(target)

    if retentionHoldExists(target) or dependenciesNotTransferred(target):
        markPendingWithOwner(job)
        return

    result = executeTargetDeleteIdempotently(target)
    actual = readTargetAccountAndAccessState(target)

    if actual satisfies deletionPolicy:
        recordVerifiedDeletion(job, result, actual)
    else:
        scheduleControlledRetryOrEscalation(job)
```

This is **illustrative pseudocode**, not production-ready implementation. Real systems also need transaction/concurrency control, version checks, or per-account locking to prevent one flow from recreating an account while another deletes it.

### 11.4. Do Not Roll Back by Reopening Invalidated Access

If deleting target A succeeds but target B fails, do not restore the Leaver's account at A just to "stay consistent" when no valid access basis remains.

Instead, track **per-target outcomes**, retry or handle B manually, and preserve evidence. If an active person's account is deleted by mistake, use an approved recovery process with **current target permissions**.

## 12. Readback: How to Prove an Account Has Been Deleted?

A Delete task is considered complete only per **each system's verification criteria**.

### 12.1. Technical Evidence

May require:

- **Operation outcome:** request ID, API response, timestamp, and target that received the command.
- **Resource state:** query by ID confirming the account is no longer in active scope per contract.
- **Access state:** login paths, sessions, tokens, or effective permissions no longer allow access violating policy.
- **Related permissions/keys:** remaining roles, groups, direct grants, API keys, or SSH keys handled.
- **Dependent resources:** new owner, schedules, and mandatory retained data handed over.
- **Archive exceptions:** copies/records validly retained outside normal login paths.
- **Post-check metrics:** no account automatically recreated by a connector after deletion.

For soft delete, the state to verify is **having entered the policy-compliant deleted state**, while determining when subsequent purge occurs.

### 12.2. Suggested Job States

| State | Meaning |
|---|---|
| `ACCESS_BLOCKED` | Required access paths blocked, awaiting deletion conditions. |
| `RETENTION_HOLD` | Not yet deleted due to data/evidence retention requirements. |
| `TRANSFER_PENDING` | Dependent resources not yet fully handed over. |
| `DELETE_SCHEDULED` | Deletion scheduled for a valid timestamp. |
| `DELETE_REQUESTED` | Delete command sent, insufficient evidence of completion. |
| `SOFT_DELETED` | Account is in a verified soft-delete state. |
| `DELETION_VERIFIED` | Readback meets target deletion policy criteria. |
| `MANUAL_ACTION_REQUIRED` | Target requires human action or lacks suitable API support. |
| `FAILED_RETRYABLE` | Error eligible for controlled retry. |

These states are a **modeling suggestion**, not a universal standard. Never assign `DELETION_VERIFIED` when only command-sent evidence exists.

### 12.3. Reconciliation Diagram

```mermaid
sequenceDiagram
    participant S as Authoritative Source
    participant IAM as IAM / IGA
    participant T as Target Application
    participant AU as Audit

    S->>IAM: Event and deletion-eligibility timestamp
    IAM->>IAM: Revalidate source, owner, retention
    IAM->>T: Disable / Revoke per policy
    T-->>IAM: Access state
    IAM->>IAM: Check dependencies and Delete conditions
    IAM->>T: DELETE request for exact targetAccountId
    T-->>IAM: Processing response
    IAM->>T: Read back account and permissions
    T-->>IAM: Actual state
    IAM->>AU: Record outcome, evidence, exceptions
```

If the application deletes asynchronously, there must be a re-check schedule and handling mechanism if the resource still appears past the expected deadline.

## 13. End-to-End Example: Deleting a SaaS Account After Leaver

Suppose employee Linh resigns effective **17:00 on 15/12/2026**. Linh has an IdP account and a project management SaaS account. The SaaS account owns 12 team documents and is the approver on 3 pending requests.

### 13.1. Initial State

```yaml
identityId: person-linh
lifecycleState: TERMINATED
effectiveAt: "2026-12-15T17:00:00+07:00"
accounts:
  - system: central-idp
    targetAccountId: idp-user-1045
    accessState: DISABLED
  - system: project-saas
    targetAccountId: saas-user-218
    accessState: DISABLED
    ownsResources: true
    pendingApprovals: 3
    deletionState: NOT_ELIGIBLE
```

This YAML is illustrative data. The SaaS deletion milestone must be determined from policy and dependency status, not mechanically derived from the resignation date.

### 13.2. Pre-Deletion Analysis

| Item | Status | Action |
|---|---|---|
| IdP login | Disabled. | Also check sessions and app-local logins per capability. |
| SaaS roles/groups | Permissions revoked. | Read back effective access. |
| Project documents | 12 documents belong to account. | Resource owner decides ownership transfer or retention. |
| Approval requests | 3 pending requests. | Transfer to authorized approver, preserve old approver audit trail. |
| Retention policy | Waiting period per internal policy. | Schedule deletion after conditions are met. |
| Personal API token | One issued token remains. | Revoke at SaaS if supported; verify no longer accepted. |
| Activity history | Needed for audit. | Retain evidence per policy without keeping access. |

### 13.3. Execution and Verification

The process may run as follows:

1. IAM continues keeping both IdP and SaaS accounts unable to log in.
2. The project owner transfers the 12 documents to an approved owner.
3. The workflow transfers the 3 pending requests to an authorized person after policy and SoD checks.
4. The system verifies personal tokens/sessions are blocked.
5. When the account holding period expires and no other hold exists, IAM rechecks the source identity and target ID.
6. The connector executes the deletion operation matching the SaaS capability.
7. IAM reads back the account and permissions, recording `DELETION_VERIFIED` or an exception if criteria are not met.
8. Audit retains identity, source event, and outcomes per policy.

**Desired outcome:** the SaaS account is no longer an access path for Linh; the project retains valid data; logs retain traceability; no personal roles/tokens remain outside policy.

### 13.4. When the Employee Returns Before Deletion Time

If Linh is rehired before the SaaS Delete command executes, IAM must recheck status and decide to **cancel, postpone, or adjust the deletion plan** per policy. Do not execute an old job merely because it is already queued. Access permissions for the new employment must be recomputed rather than restoring old roles by default.

## 14. Deleting Contractor and Temporary Accounts

For contractors, the contract end timestamp can be a critical attribute. The process should:

- Verify contract and sponsor from an authoritative source.
- Upon expiration, revoke permissions and block login on time.
- Hand over resources or deliverables to the sponsor / resource owner.
- Retain necessary work and approval records per retention rules.
- Delete target accounts under separate conditions, not solely by the expiration date written on a profile.
- Evaluate extensions or subsequent contracts so an account legitimately reused is not deleted by mistake.

Guest, partner, and external user accounts may lack HRIS records. The authoritative source may be a **contract system, managed invitation, or application owner**. Do not require the exact same attribute set as employees and fabricate dummy data to pass validation.

## 15. Auditing and Quality Metrics for Account Deletion

### 15.1. Minimum Log Fields

An account deletion audit record may include:

```json
{
  "eventId": "account-delete-00519",
  "sourceEventId": "offboard-2026-0421",
  "subjectId": "person-1045",
  "targetSystem": "crm-saas",
  "targetAccountId": "crm-user-218",
  "policyVersion": "crm-retention-v2",
  "requestedAt": "2027-01-15T09:00:00+07:00",
  "requestedAction": "DELETE_ACCOUNT",
  "requestStatus": "APPLIED",
  "verification": {
    "status": "DELETION_VERIFIED",
    "checkedAt": "2027-01-15T09:05:00+07:00"
  }
}
```

This illustrative data intentionally excludes access tokens, passwords, or secrets. In practice, approval references, handover results, legal hold status, and readback evidence may be stored, while avoiding logging excessive personal data or secrets.

### 15.2. Operational Metrics

| Metric | Question to Answer |
|---|---|
| **Access-block latency** | How long from Leaver effective time until all necessary access paths are blocked? |
| **Deletion eligibility latency** | How long from access termination until the account becomes eligible for deletion? |
| **Deletion verification rate** | How many delete commands have readback meeting target criteria? |
| **Residual account count** | How many accounts that should have been deprovisioned still exist outside policy? |
| **Orphan account count** | How many accounts are no longer linked to a valid identity/owner? |
| **Retention hold backlog** | How many accounts cannot be deleted yet, and do they have owners/tracking deadlines? |
| **Ownership transfer completion** | How many dependent resources were properly handed over before deletion? |
| **Post-delete recreation rate** | How many accounts are recreated by connectors after deletion because the sync source remains active? |
| **Privileged residual access** | Are any admin accounts/tokens/roles still valid after they should have been revoked? |
| **Manual deletion overdue** | How many systems without API support have overdue deletion tasks? |

**Do not use the count of deleted accounts as the sole metric.** A system that deletes fast while causing data loss or leaving high-privilege tokens active is not a good deprovisioning process.

## 16. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Deleting account immediately on Leaver without checking dependent data. | Loss of documents, ownership, schedules, or pending workflows. | Block access first, hand over, and check retention before Delete. |
| Equating `active=false` with DELETE. | Reporting successful deletion while the account still exists. | Clearly define disable, soft delete, hard delete, and readback criteria. |
| Believing deleting IdP deletes all SaaS accounts. | Accounts and permissions at targets remain. | Inventory linkages, provisioning, and deprovision each target. |
| Deleting by email / display name. | May delete the wrong person with a matching name or reassigned email. | Use stable subjectId and targetAccountId. |
| Not handling tokens and sessions before deletion. | Issued access tokens or sessions may remain valid. | Revoke/session controls and verify at target. |
| Deleting source identity before finding all target accounts. | Loss of correlation, creating orphan accounts. | Retain mappings for reconciliation and audit. |
| Not checking changes since scheduling deletion. | Deleting a reactivated or reassigned account. | Revalidate source and mapping right before DELETE. |
| Not checking legal hold and retention. | Deleting mandatory retained data; hard to recover, policy violation. | Check deletion eligibility, authorization, and approval. |
| Looking only at successful API responses. | Command not yet applied or asynchronous deletion incomplete. | Readback, retry, and monitor outcomes. |
| Automatically deleting service account when creator resigns. | Production workload disruption. | Transfer owner, revoke personal rights, evaluate service. |
| Deleting account but letting connector recreate it. | Account returns after next sync cycle. | Synchronize target state and manage source-of-truth. |
| Deleting logs/audits by default along with the account. | Loss of investigation history and audit evidence. | Separate retention/audit from login rights and unneeded data. |
| Treating every 404 after DELETE as success. | Wrong ID, permission errors, or wrong endpoint may be masked. | Verify target ID, request history, and actual state. |
| Handling errors by restoring all Leaver permissions. | Reopening access paths against policy. | Track errors per target; do not roll back into invalid grants. |

## 17. Scenario Exercises

### Scenario A — Deleting an Account That Still Holds Documents

An employee resigns. IAM has disabled the SaaS account, but the employee owns a folder containing active project documents. IT proposes deleting the account immediately.

**Question:** What must be checked and done before Delete?

**Hint:** identify which owner the resources belong to, retention policy, ownership transfer rights, and handover requirements. Continue blocking login during processing; delete only after conditions are met.

### Scenario B — SCIM Reports 204

The connector sends DELETE to `/Users/scim-user-218` and receives 204. The organization marks the entire Leaver as complete, even though a legacy app still has a local account for the same employee.

**Question:** What does 204 prove, and what does it fail to prove?

**Hint:** the response applies to the SCIM operation on the called target; the resource must be read back per the target contract, and accounts, permissions, tokens, and sessions in other systems must be checked.

### Scenario C — Accidental Deletion After Rehire

Someone leaves and returns after 10 days. A 30-day scheduled account deletion job still exists. At the due date, the job does not re-read source status and deletes the active account.

**Question:** Which control is missing from the system?

**Hint:** checking source version, current identity state, plan validity, and target account mapping right before DELETE; canceling stale plans.

### Scenario D — Service Account Without an Owner

A backup application uses a service principal created by a departed employee. The service account has read access to production data; no one can identify the current owner.

**Question:** Should it be deleted immediately or kept as is?

**Hint:** verify the workload is still active, identify an authorized owner, review scope and credentials, revoke the Leaver's personal rights, establish lifecycle governance; delete only when no longer needed or under a valid decommission decision.

### Scenario E — Admin Account Deleted While Token Remains Valid

A cloud admin account was deleted from the management portal. A previously issued access token can still be accepted by the resource server until expiration.

**Question:** Why is the Delete operation insufficient to conclude access has ended?

**Hint:** inspect how the resource server handles issued tokens, revocation/blocking capabilities at target, TTL, and effective-permission readback. Removing the admin object and ceasing credential acceptance may be tasks requiring separate execution.

## 18. Checklist Before Closing an Account Deletion Task

1. Have the **event source**, authorized party, and effective timestamp been verified?
2. Is **subjectId → target system → targetAccountId** mapped accurately?
3. Does the account still belong to the exact subject, without being reused or having changed owners?
4. Was the **latest state** checked immediately before the Delete operation?
5. Have logins been blocked and related permissions, sessions, and credentials revoked according to risk level?
6. Have permissions via **RBAC/ABAC, direct grants, nested groups**, or PAM/JIT been verified?
7. Are there any data, files, schedules, repositories, or workflows requiring handover?
8. Have owners of related resources, service accounts, and bots been addressed?
9. Are any retention rules, legal holds, or data preservation obligations in effect?
10. Have **disable, soft delete, hard delete, and archive** been distinguished according to target capabilities?
11. Is there an appropriate recovery plan if deleted by mistake and the operation is reversible?
12. Does the SCIM/API command use the **exact target ID** and valid operational permissions?
13. Has it been checked whether a connector might **recreate the account after deletion**?
14. Are logs recorded for request, actor, decision, policy, timestamp, and execution result?
15. Has account and permission state been **read back** at the target system?
16. Do failed targets have controlled retries, an owner, and a resolution deadline?
17. Are mandatory retained records stored securely and separated from login permissions?
18. Has marking complete solely on an API response without sufficient evidence been avoided?
19. Has the gap between deleted account count and actual residual access been checked?
20. Does closing the Leaver meet the organization's **business and audit criteria**?

## Conclusion

**Account deletion in Account Deprovisioning** is the operation that completes a target account's lifecycle per policy, after identifying the right object, **blocking access, revoking related permissions and credentials, handing over resources, and evaluating data retention conditions**. Deleting an account does not mean deleting the organizational identity, deleting all data, or immediately terminating all sessions/tokens across every product.

In the **Joiner–Mover–Leaver** model, **IdP/SSO** supports authentication, **SCIM/APIs/connectors** update or delete account resources in target applications, **RBAC/ABAC** defines valid permissions, and **IAM/IGA, PAM, and auditing** govern decisions and prove outcomes. A sound workflow rechecks state before DELETE, processes per target, **reconciles post-execution**, and tracks exceptions until the account is no longer an out-of-policy access path, thereby reducing residual access while preserving valid data and operations.

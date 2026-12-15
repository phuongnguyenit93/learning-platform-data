# Problems IAM Solves

## 1. Starting Scenario: An Organization with Many Identities, Accounts, and Permissions

Consider an enterprise with full-time employees, interns, contractors, partners, and numerous automated services. The organization uses an HR system, email, task management tools, source code repositories, a CRM, financial data, and cloud infrastructure. One person may have accounts across many applications; one application may own multiple service accounts, API keys, and dedicated access permissions.

Within a single week, the enterprise encounters the following issues:

1. **A new employee** has started working but does not yet have accounts in required applications. IT provisions each permission manually; it is time-consuming and error-prone.
2. **A transferring employee** receives permissions for their new team while retaining edit permissions for the old team's data. Over multiple role changes, access accumulates beyond actual need.
3. **A contractor whose agreement ended** is locked out of the centralized login system, yet still has a local application account and an already-issued token.
4. **A retired service** still has an API key and data access permissions. It is unclear who is responsible for revoking the key.
5. **An auditor** asks for an explanation of an admin privilege: who requested it, who approved it, when it took effect, what it was used for, and whether it has been revoked. The enterprise only has fragmented email threads.

These are **Identity and Access Management (IAM) problems**: consistently managing identities and access across people, systems, points in time, and change events.

In the **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`** module, the focus is on **identity lifecycle management**: verifying identities, creating accounts, granting permissions, adjusting upon role changes, reviewing, and revoking when permissions are no longer valid. The **Joiner–Mover–Leaver (JML)** model helps the organization control that process; IdP, SSO, SCIM, RBAC/ABAC, service account management, and auditing support enforcement.

**Core objective:** the right identity, the right permissions, the right resources, at the right time, with an approval basis and execution evidence.

## 2. Map of IAM Problems

IAM does not merely solve “can someone log in or not.” The main problems can be categorized into multiple layers:

| Problem | Question to Answer | Risk If Ignored | Related IAM Capabilities |
| --- | --- | --- | --- |
| **Is the identity trustworthy?** | Who is this person or workload really, based on which source? | Identity spoofing, duplicate accounts, ownerless identities | Identity proofing, authoritative identity source, stable identifiers |
| **Is access secure?** | How does the subject prove its identity? | Account takeover, password sharing, difficulty revoking sessions | IdP, MFA, SSO, session and credential management |
| **Are permissions appropriate?** | Who can do what, on which resources, under what conditions? | Data exposure, unauthorized modification/deletion, overly broad privileges | RBAC, ABAC, least privilege, SoD |
| **Are accounts provisioned on time?** | Does the newcomer have the right accounts/permissions to work? | Delayed onboarding, manual errors, premature access | Joiner, provisioning, approval workflows |
| **Do role changes remove old access?** | Which permissions should be kept, added, or revoked? | Privilege accumulation across positions | Mover, target entitlement computation, access reviews |
| **Does offboarding remove all access?** | Have all related accounts, sessions, and tokens been handled? | Orphan accounts, residual access | Leaver, deprovisioning, revocation, reconciliation |
| **Are machine identities managed?** | Who owns service accounts, API keys, and workloads? | Long-lived credentials, ownerless accounts, poor traceability | Workload identity, secret lifecycle, ownership |
| **Can decisions be proven?** | Who granted the permission, why, and what is the state in target systems? | Difficult incident investigation, inability to verify compliance | IGA, audit logs, change control, monitoring |

These problems are interconnected. For example, **strong authentication** does not stop a validly logged-in user who **has too many permissions**; conversely, proper access policies on paper still fail if the target application has not executed the revocation command.

## 3. Problem 1: How Do We Know Which Identity Is Valid?

### The Problem

If every application allows self-registration and admins enter data manually, an enterprise may not know whether two accounts belong to the same person. Name and email are insufficient as immutable identifiers: an employee can change their name, change their email, change departments, or an old email may be reassigned.

For contractors, an account may remain active after a contract expires if no one emits a termination event. For workloads, creating service accounts manually can leave the organization unaware of which application owns them.

### How Does IAM Address It?

- **Define authoritative sources:** HRIS for employees; contract system/internal sponsor for contractors; service catalog or deployment system for workloads.
- **Identity proofing/verification:** check required evidence and approval workflows before trusting an identity. Verification rigor depends on entity type and risk, rather than defaulting to the same bar for employees, customers, and machines.
- **Stable IDs:** maintain an internal identifier that does not change with email; map that identifier to accounts in the IdP and each application.
- **Sourced attributes and status:** department, contract type, manager, effective dates, workload owner; define which system is authorized to modify each attribute.
- **Duplicate and rehire controls:** verify whether a new record corresponds to an existing identity before linking; do not automatically reopen all permissions from a previous employment period.

### How to Verify

Pick any account in the CRM and trace it back to an **internal identifier**, authoritative source, accountable person/department, and current status. If an account cannot be mapped to a valid identity or an owned workload, that is a signal requiring investigation.

> **Principle:** a valid identity can link to multiple accounts, but every access account must have a clearly identified subject or owner.

## 4. Problem 2: New Hires Need Access Quickly, Without Over-Provisioning

### The Problem

Manual onboarding often creates two opposing errors:

- **Under-provisioning:** the employee has started work but cannot read documentation or use tools, slowing down work.
- **Over-provisioning:** to move quickly, the new hire is added to an overly broad group like “all systems” or given default admin rights.

Provisioning speed and security must be solved together, based on job duties.

### How Does IAM Address It?

The **Joiner** process connects valid events from HRIS to access policies and application systems:

1. **Verify** identifier, personnel type, department, start date, and manager.
2. **Create identity** and account in the directory/IdP; avoid duplicate records.
3. **Compute baseline (birthright) access** matching the role, such as email and basic internal tools.
4. **Require approvals** for out-of-role or sensitive permissions like payment approval and production deployment.
5. **Provision** accounts/groups via SCIM, connectors, or application admin APIs.
6. **Activate** at the effective time; protect authentication and MFA setup.
7. **Read back target state** to confirm permissions were actually granted, while logging errors for remediation.

For example, a new engineer may receive read access to their team's repositories, while modifying production configuration requires separate approval and a time limit.

### How to Verify

A successful Joiner case can demonstrate both **readiness** (needed access works on the start date) and **validity** (no out-of-policy permissions, approvals recorded for special privileges).

## 5. Problem 3: A Person Changes Roles, but Old Permissions Persist

### The Problem

An employee transfers from Customer Support to Finance. The system grants permission to view payment reports, yet does not revoke permission to update customer information. Several such role changes produce **privilege accumulation**: the current permission set exceeds actual job needs.

This is a classic **Mover** problem. It can happen even when the user keeps using the same IdP account and always logs in properly.

### How Does IAM Address It?

IAM manages a **target entitlement set** based on the new status and duties, then compares it against the actual entitlement set.

```text
Current permissions:
  {crm.customer.read, crm.customer.update, wiki.read}

Target permissions after team transfer:
  {finance.report.read, wiki.read}

To revoke:
  {crm.customer.read, crm.customer.update}

To grant:
  {finance.report.read}

To keep:
  {wiki.read}
```

This is an example of computing a permission diff, not a replacement for other policy checks. Project permissions, approved exceptions, admin privileges, and data-level restrictions may require separate decisions.

A reliable Mover workflow must:

- Receive the **change event and effective time** from the appropriate source.
- Compute new permissions via **RBAC** (roles) and **ABAC** (attributes, resources, context) if supported.
- Identify no-longer-needed permissions, including those granted manually or via nested groups.
- Check **separation of duties (SoD)** to avoid conflicting permission sets, such as both creating and self-approving a transaction.
- Revoke old permissions, grant new ones, verify target systems, and record evidence.
- If handover is required, set an **expiration date and accountable owner** for temporarily retained old permissions.

### How to Verify

After the transfer date, compare **permissions actually existing in each application** against the allowed entitlement set; do not merely check that the user is in the new group. Any remaining old permissions must have a justification, expiration time, and approver.

## 6. Problem 4: Offboarded Users Still Retain Access Paths

### The Problem

A contractor's agreement ends. IT disables the IdP account; however:

- a SaaS app still has an independent local account;
- an earlier login session has not yet expired;
- a personal access token or API key remains valid;
- VPN accounts, SSH keys, or cloud admin permissions were not reviewed;
- data or automations owned by that person were not handed over.

This is **residual access**: an access path that still exists after the basis for access has ended.

### How Does IAM Address It?

The **Leaver** workflow needs to identify each affected layer:

| Access Layer | Expected Action | Verification Method |
| --- | --- | --- |
| IdP/directory | Block new authentications, disable identity at termination time | Read IdP status and login policy result |
| Application accounts | Disable local accounts, revoke groups/permissions via SCIM/API/connector | Check actual status in each application |
| Sessions, refresh tokens | Revoke sessions/refresh tokens within platform support | Verify session reuse behavior per policy |
| Independent access tokens | Apply revocation/status-check mechanisms; limit token lifetime | Check token lifetime and active blocking controls |
| SSH keys, API keys, PATs, secrets | Revoke or rotate related credentials | Reconcile active credential lists |
| Privileged access and exceptions | Revoke JIT grants, admin rights, VPN, and sensitive groups | Verify entitlement sets in target systems |
| Resource ownership | Hand over repositories, workflows, bots, pipelines, and service accounts | Valid replacement owner assigned |

**Specifically:** locking an IdP account **does not guarantee** all previously issued access tokens are invalidated immediately. Depending on the architecture, self-contained tokens may still be accepted by an application until expiration if no suitable check or revocation mechanism exists.

### How to Verify

Do not mark offboarding complete just because a deprovision command was sent. You must know **which target systems blocked access**, **when**, **which step failed**, **who is handling exceptions**, and **which access paths remain valid**.

**Disabling access** also differs from **deleting data**. An organization can retain records, documents, and logs under retention policies while blocking access for the departed user.

## 7. Problem 5: Every Application Is an “Account Island”

### The Problem

If an enterprise has many applications and each requires creating, editing, locking accounts, and managing groups separately, information easily drifts out of sync. An IdP account may have updated its department while the CRM still holds the old role. An application may have SSO while account creation or disabling is still done manually.

### Which Technologies Does IAM Use to Solve This?

| Component | What Part Does It Solve? | Do Not Confuse With |
| --- | --- | --- |
| **IdP (Identity Provider)** | Authenticates identities, enforces login policies, issues assertions/tokens | The sole system guaranteeing all in-app permissions have changed |
| **SSO via SAML or OIDC** | Lets users log into connected apps via the IdP | Creating/deleting accounts in every app |
| **MFA** | Raises authentication assurance, reduces account takeover risk | Deciding whether a subject can read specific data |
| **SCIM 2.0 / connector / API** | Provisions, updates attributes/groups, disables accounts in target systems | A login protocol or guarantee that old sessions were terminated |
| **RBAC and ABAC** | Makes access decisions by role, attributes, resource, and context | An automated account creation mechanism |
| **IGA/PAM** | Governs approvals, reviews, recertification, and privileged access | Replacing permission checks in application APIs |

**Example:** An employee can log into the CRM via **SSO**, have their CRM account pre-created via **SCIM**, and have customer-view permissions enforced by the app via **RBAC/ABAC**. These three mechanisms must work together and do not replace one another.

### Controlling Data Drift

IAM requires a **reconciliation** process: comparing the expected state from identity sources and policies with the actual state inside applications.

- **Provisioning drift:** groups or permissions were manually altered in the application.
- **Orphan account:** an account no longer linked to a valid identity or owner.
- **Partial failure:** one system updated successfully while another failed.
- **Delayed update:** request was sent, but the application has not applied it yet.
- **Unsupported capability:** the application lacks SCIM or does not support desired session revocation.

In these cases, error tracking, retries, and documented manual handling procedures are required when tools do not support automation.

## 8. Problem 6: Valid Identity, Unknown What Actions Are Permitted

### The Problem

**Authentication (AuthN)** answers “has the subject proven its identity?”. **Authorization (AuthZ)** answers “is this subject allowed to perform this action, on this resource, at this time?”.

An employee logging in successfully is not automatically permitted to view all customer records. An application granted a token to call an API is not automatically permitted to write to every database table.

### Role-Based Access Control: RBAC

**Role-Based Access Control (RBAC)** groups permissions into meaningful business roles.

| Example Role | Needed Permissions | Limits |
| --- | --- | --- |
| `SupportAgent` | Read/update assigned tickets | Cannot approve payments |
| `FinanceViewer` | Read permitted financial reports | Cannot alter accounting data |
| `DeployOperator` | Deploy to assigned environments | Does not get full cloud admin by default |

RBAC is useful when job groups have clear responsibilities. Creating a separate role for every project, region, and status variant can cause **role explosion**, making governance difficult.

### Attribute-Based Access Control: ABAC

**Attribute-Based Access Control (ABAC)** evaluates attributes of the subject, resource, action, and context.

The rule below is **illustrative pseudocode**, not a specific product's syntax:

```text
ALLOW invoice.read WHEN
    subject.employmentStatus == "active"
    AND subject.department == "Finance"
    AND subject.region == resource.region
    AND resource.classification != "restricted"
    AND session.mfaSatisfied == true
OTHERWISE DENY
```

ABAC is suitable when dynamic conditions are needed, such as reading invoices only for an assigned region and when the session meets stepped-up authentication. Stale attributes can cause policies to wrongly allow or deny access.

### Application Principles

- **Least privilege:** grant and maintain only the access needed for the job.
- **Deny by default:** without a valid basis to allow, deny.
- **Separation of duties:** restrict conflicting permission combinations.
- **Time-bound/JIT access:** sensitive permissions can be granted when needed and auto-expire.
- **Enforcement at app/API:** every sensitive action needs actual permission checks; having SSO on the app does not replace this check.

## 9. Problem 7: Service Accounts and Credentials Without a Lifecycle

### The Problem

A CI/CD pipeline uses an API key with no expiration. The employee who created the key transferred teams; the pipeline was later decommissioned, yet the key still has access to object storage.

This is not solely a workforce lifecycle failure. **Non-human identities**, including service accounts, workloads, bots, and API-calling apps, must also be managed.

### How Does IAM Address It?

1. **Register ownership:** each workload has an identifier name, purpose, responsible app/team, and required resources.
2. **Scope permissions per workload:** isolate permissions by service and environment; avoid shared accounts with system-wide permissions.
3. **Manage credentials:** prefer workload identity/federation or short-lived credentials where supported; manage secrets, rotation, and revocation of long-lived keys.
4. **Track changes:** when an app changes scope or transfers ownership, review permissions and credentials.
5. **Decommission:** when a workload stops, revoke roles, trust relationships, tokens/keys, and corresponding accounts.
6. **Audit activity:** identify which workload accessed which resource; avoid sharing the same credential across multiple apps.

This process aligns with the three JML stages:

| Workload Lifecycle | Scenario | Action |
| --- | --- | --- |
| **Joiner** | New service deployed | Create identity, identify owner, grant least-privilege access |
| **Mover** | Service expands or changes operations team | Recompute permissions, update owner, review keys |
| **Leaver** | Service is retired | Revoke permissions and credentials, confirm no workload still uses them |

When an employee leaves, do not blindly delete every service account they used to manage. **Transfer valid ownership** for services still in operation and **revoke credentials associated with that human user**.

## 10. Problem 8: Inability to Trace “Why Does This Person Have This Access?”

### The Problem

An account has permission to export sensitive data. During an incident, the organization must know what decision granted the permission, when it took effect, and who made the change. If evidence is scattered across tickets, emails, and application logs, investigations or reviews are slow and incomplete.

### How Does IAM Address It?

**Identity Governance and Administration (IGA)** adds access governance workflows:

- **Access request:** the user requests access, stating purpose, scope, and duration.
- **Approval:** the resource owner or authorized manager approves.
- **Policy/SoD checks:** determine whether the permission violates separation of duties.
- **Provisioning evidence:** record execution results in target systems, not just approval status.
- **Access review/recertification:** periodically verify whether access is still needed; rejection or expiration must lead to revocation.
- **Audit trail:** correlate business events, identities, permission changes, actors, outcomes, and timestamps.

An illustrative audit record:

```json
{
  "eventId": "iam-event-5821",
  "correlationId": "jml-request-724",
  "eventType": "entitlement.revoked",
  "subjectId": "person-1042",
  "targetSystem": "crm",
  "entitlement": "customer.export",
  "reason": "department-change",
  "actor": "iam-automation",
  "policyVersion": "v3",
  "result": "success",
  "enforcedAt": "2026-11-23T07:10:15Z"
}
```

This is an example schema. Records need a trustworthy source, access-controlled logs, and an appropriate retention period. **Never log passwords, access tokens, or secrets in plaintext**.

### How to Verify

An auditor can pick any permission and trace it back to the **grant basis**, approving person/module, changes across JML, and **evidence of final state** in the application.

## 11. How the Problems Connect in a JML Flow

Solving individual pieces in isolation is not enough. IAM must connect identity sources, access decisions, target systems, and monitoring.

```mermaid
flowchart TD
    S["Authoritative source<br/>HRIS / contracts / service catalog"] --> E["Joiner–Mover–Leaver event"]
    E --> I["Identity lifecycle<br/>Verification, status, mapping"]
    I --> G["Governance and policies<br/>RBAC/ABAC, approvals, SoD"]
    G --> P["Provision / update / revoke<br/>SCIM, connector, API"]
    P --> D["IdP / directory"]
    P --> A["Apps / SaaS / cloud"]
    D -->|"SSO / MFA login"| A
    A -->|"Enforce permissions"| R["APIs, data, resources"]
    P --> V["Target state reconciliation"]
    V -->|"Drift / error"| X["Retry, alert, exception handling"]
    X --> P
    E --> U["Audit / monitoring"]
    G --> U
    V --> U
```

The flow has two states that must be distinguished:

- **Desired state:** the accounts and permissions an identity **should have** according to the source of truth, policies, approvals, and effective timestamps.
- **Actual state:** the accounts and permissions **actually existing** in each application, including active credentials and sessions when assessing access risk.

**The gap between desired state and actual state** shows whether the IAM outcome has been achieved. If a Leaver event has reached IAM but the SaaS account remains active, the desired state is correct, yet the security goal has not been met.

## 12. Illustration of a Lifecycle and Failures IAM Must Handle

Consider user **Ha**, starting as a support specialist, transferring to operations, and then leaving the company.

| Point in Time | Business Event | Target Permissions | Risk If IAM Lacks Controls |
| --- | --- | --- | --- |
| Start date | HRIS confirms Ha joined | Email, internal tools, support team ticket access | Delayed accounts; granting admin rights “to move fast” |
| Team transfer | Ha moves to operations | Revoke ticket editing; grant approved log-viewing access | Retaining support data edit rights and accumulating privileges |
| Urgent project | Ha needs 1-hour production log read | Scoped and expiring JIT permission | Production access persists after the project |
| Resignation | HRIS emits Leaver event | Lock IdP, deprovision apps, revoke related credentials | Local accounts/sessions/tokens remain valid |
| Post-departure | Periodic reconciliation | No access remaining; records archived per policy | Orphan accounts go undetected |

### Partial Failure Scenario

Suppose on Ha's departure date, the IdP locks Ha successfully, but the CRM connector returns an error. An IAM system can implement the following steps:

1. Record the Leaver event and effective timestamp from the valid source.
2. **Prioritize blocking high-risk access** per policy without waiting for all handover tasks to finish.
3. Dispatch tasks to each target system and record individual statuses.
4. For the failed CRM step, mark **pending**, run controlled retries, and alert the accountable owner.
5. When the CRM recovers, read the account/permission state to confirm disabling.
6. Reconcile all linked accounts, check privileged access and credentials, and store completion evidence.

**There is no atomic transaction guarantee** across dozens of independent services. Therefore, IAM must accept the possibility of partial updates, detect drift, and have remediation mechanisms.

### A Brief Example of Processing Logic

The following is **pseudocode**, illustrating how lifecycle events translate into target permission state:

```text
processLifecycleEvent(event):
    assert trustedSource(event)
    identity = resolveByStableId(event.subjectId)
    assert event.version is newer than identity.appliedVersion

    desired = evaluatePolicy(
        lifecycleStatus = event.status,
        effectiveAttributes = event.attributes,
        validApprovals = currentApprovals,
        serviceOwnership = identity.ownership
    )

    actual = readAccountsAndEntitlements(identity)
    changes = diff(actual, desired)

    for change in orderByRisk(changes):
        result = applyIdempotently(change)
        audit(event, change, result)
        if result.failed:
            queueRetryAndEscalation(change)

    reconcile(identity, desired)
```

In real implementations, version checking must be protected against concurrent updates, and out-of-order events, duplicate events, and repeated operations must be handled. An **idempotent** operation does not create duplicate accounts or permissions when receiving the same request multiple times.

## 13. The Problem Is Not Just “Preventive” but Also “Detective and Corrective”

No IAM system guarantees instant synchronization across all applications under every circumstance. Effective controls typically combine three layers:

| Layer | Objective | Examples |
| --- | --- | --- |
| **Preventive** | Stop mis-provisioning or unauthorized access up front | MFA, RBAC/ABAC, least privilege, privileged approvals, SoD |
| **Detective** | Identify drifted accounts/permissions and suspicious behavior | Access reviews, reconciliation, admin-grant alerts, orphan account detection |
| **Corrective** | Return actual state to policy compliance | Revoke, deprovision, lock accounts, rotate secrets, remediate errors, and re-verify |

For example, a role policy may prevent invalid admin grants. However, if permissions were manually modified inside an application, **reconciliation** detects it and **corrective action** revokes it or routes it to an owner for remediation.

This also explains why **IAM involves processes, owners, and audits**, rather than just login software.

## 14. Measuring Whether IAM Solves the Problem

Metrics should reflect the **final state in target systems**, not merely the number of closed tickets.

| Metric | What It Answers | Watch-Outs |
| --- | --- | --- |
| **Joiner readiness** | Do new hires have sufficient baseline access at the right time? | Measure both readiness and over-provisioning |
| **Provisioning success rate** | How many changes are confirmed successful by target systems? | Distinguish sending a request from actual execution |
| **Mover residual access** | How many old permissions remain after a role change? | Separate approved exceptions from invalid permissions |
| **Leaver deprovisioning latency** | How long from the effective event until access is blocked in each system? | Track high-risk systems and sync incidents |
| **Orphan account count** | How many accounts cannot be tied to a valid subject/owner? | Include service accounts and local accounts |
| **Privileged access exception age** | How long do exception privileges persist? | Needs expiration times and accountable owners |
| **Access review remediation completion** | How many revocation requests from reviews were actually executed? | Do not count only how many people clicked “review” |
| **Credential hygiene** | How many long-lived/expired/ownerless credentials remain? | Measure by workload group and sensitivity level |

Target thresholds/SLAs must be chosen by the organization based on risk and business needs. No single number fits every application. A system storing sensitive data may require faster revocation priority than a low-risk internal tool.

### Effectiveness Check Questions

- Can you pull a list of **all accounts and permissions** linked to a departed identity?
- Do you know who is accountable when a connector fails and is overdue?
- Can you distinguish **approved permissions** from **actually existing permissions**?
- Do out-of-role grants have a sponsor and expiration date?
- Does an active service account have a defined purpose and owner?
- Is there evidence that old permissions were revoked after a Mover event?

If the answer is frequently “unclear,” IAM does not yet fully control the lifecycle.

## 15. Common Misconceptions About IAM Problems

| Misconception | Why It Is Insufficient | Correct Understanding |
| --- | --- | --- |
| “Using SSO solves IAM” | SSO mainly handles federated authentication; local accounts and permissions may still exist | Combine SSO with provisioning, authorization, governance, and deprovisioning |
| “If you can log in, you have access” | AuthN differs from AuthZ; a valid account can still access out-of-scope resources | Check actions and resources against policy at the app/API |
| “Locking the IdP leaves no access” | Sessions, tokens, keys, and target accounts can be independent | Revoke along each access path and verify results |
| “Changing departments only needs adding new groups” | Failing to revoke old groups creates privilege accumulation | Recompute target permissions, revoke old ones, and reconcile |
| “SCIM success response means done” | API response does not prove all permissions and sessions expired | Verify target state, sync errors, and exceptions |
| “Machine accounts don't need employee-like governance” | Machine credentials and permissions can also persist for years | Enforce owners, least privilege, rotation, and decommissioning |
| “Access review is exporting a report” | Rejected permissions may still be active | Link review outcomes to verified revocation actions |
| “Deleting an account requires deleting data too” | Data and logs may need retention per policy | Separate access termination from data retention/destruction |

## 16. Where to Start Improving IAM?

When full automation is not yet possible, prioritize problems with **clear risk and operational impact**:

1. **Map identities and systems:** authoritative sources, critical applications, local accounts, privileged access, and service accounts; identify system owners.
2. **Standardize JML events:** every join, move, and leave has a source, stable ID, effective time, and accountable owner.
3. **Prioritize Leaver and sensitive access:** block access on time; have fallback procedures for apps lacking automation; revoke sessions/credentials where possible.
4. **Establish baseline access and approval policies:** use RBAC/ABAC per actual need; separation of duties and time limits for privileges.
5. **Automate provisioning and deprovisioning:** leverage IdP, SSO, SCIM, or appropriate connectors; build retries and reconciliation from the start.
6. **Add access reviews and auditing:** inspect residual access, orphan accounts, and exceptions; track revocations to actual completion.
7. **Manage machine identities:** assign owners, least privilege, credential lifecycles, and service retirement workflows.

Exact implementation order depends on risk. For example, an organization with SSO already in place but many ownerless app accounts will benefit greatly from **reconciliation and deprovisioning**. An organization starting IAM from scratch may need to standardize IDs and identity sources first to avoid automating mismatches.

## 17. Scenario-Based Self-Check

**Scenario A:** An employee has MFA enabled but can still read customer data from a former department. What is this primarily an issue of?

*Hint:* check Mover handling, RBAC/ABAC policies, target entitlement sets, and residual access; MFA does not replace authorization.

**Scenario B:** An app uses SSO; a departed employee was locked in the IdP, yet the CRM still has an `active` account. What needs to be done?

*Hint:* determine which SCIM/API capabilities the target system supports, disable the account and relevant sessions/credentials, then reconcile the outcome.

**Scenario C:** A production API key has existed for years, has no owner, and its using workload is unknown. How should IAM address this?

*Hint:* trace source and activity, establish ownership, evaluate scope, replace with workload identity/short-lived credentials if feasible, and rotate or revoke safely.

**Scenario D:** An admin privilege was rejected during an access review, yet still remains in the cloud. The review report says “completed.” Where is the gap?

*Hint:* access governance was not tied to execution and revocation verification in the target system.

### Key Takeaways

**IAM solves mismatches between identity, job needs, and actual access.** In identity lifecycle management, an organization must verify the right subject, grant adequate access on **Joiner**, adjust and revoke old permissions on **Mover**, block all active access paths on **Leaver**, while also managing workloads and keeping audit evidence. IdP/SSO, SCIM, RBAC/ABAC, IGA, PAM, and reconciliation coordinate to **reduce residual access, cut manual work, and keep access decisions explainable and auditable**.

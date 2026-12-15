# What Is the Identity Lifecycle?

## 1. Why Does an Identity Have a “Lifecycle”?

In an enterprise, an employee may be hired, start working, transfer departments, take on a new project, take leave, return, and eventually leave the organization. At each stage, access needs for email, HR systems, source code, customer data, and production infrastructure can change.

A common mistake is that a system **adds more permissions** on every new request but **fails to revoke old permissions** when job duties change. Another mistake is locking centralized login when a user leaves, while local accounts, active sessions, or API tokens remain valid. The result is **residual access**: a person or application retains the ability to access resources even though the reason for granting access has ended.

The **identity lifecycle** is the process of managing a digital identity from the moment there is a valid basis to create it, through all status and access changes, until the identity is no longer permitted to operate and all associated accounts, permissions, and credentials are revoked or archived per policy.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, this concept is the foundation for learning how to **verify, create accounts, grant permissions, review, adjust, and revoke** under the **Joiner–Mover–Leaver (JML)** model. IAM systems enforce the lifecycle through IdP, SSO, SCIM/connectors, RBAC/ABAC, approval workflows, service account management, and auditing.

**The goal is not just knowing whether someone can log in.** An organization must be able to answer: who owns the identity, whether the identity is still valid, what access it should currently have, who approved that access, when it expires, and whether the target system has enforced the decision.

## 2. How Do Identity, Account, and Access Lifecycles Differ?

Three related but non-identical concepts:

| Object | Meaning | Example |
| --- | --- | --- |
| **Identity** | Digital representation of a person or workload, including a stable ID, attributes, and status | Employee `person-1042` in support; workload `billing-api` owned by the payments team |
| **Account** | Record of an identity in a specific system, usable for authentication or access | IdP account, Jira account, Git account, database account |
| **Entitlement** | A specific role, group, scope, or privilege assigned to a subject | `crm.ticket.read`, membership in `finance-viewers`, production deployment permission |

One identity can have **multiple accounts**, and each account can have **multiple entitlements**. Therefore, terminating an identity must trigger multiple revocation actions across multiple systems, rather than simply flipping a single status flag.

Example:

- HRIS confirms **Mai** is an active employee: Mai's workforce identity is valid.
- The IdP stores Mai's login account and groups: Mai's centralized account is active.
- The CRM and source code repository may store corresponding local accounts: those two target accounts must be synchronized separately.
- Mai transfers to another team: the identity is still Mai, but certain **permissions** and attributes must change.
- Mai leaves the company: the identity status must block access; target accounts, sessions, and related credentials must be handled per system.

We can further distinguish:

- **Identity lifecycle management:** managing the validity, attributes, ownership, and status of an identity.
- **Account lifecycle management:** creating, linking, locking, recovering, or disabling accounts at each application.
- **Access lifecycle management:** requesting, granting, adjusting, recertifying, expiring, and revoking permissions.
- **Credential/session lifecycle:** issuing, using, rotating, expiring, or revoking keys, tokens, and login sessions.

A complete identity lifecycle system must coordinate all of these lifecycles, because they often operate on different timelines and enforcement mechanisms.

## 3. Where Are the “Start” and “End” of a Lifecycle Defined?

A lifecycle should not be defined by when someone first creates an account on their own or when they last logged in. An enterprise needs an **authoritative source** to determine the business events that create, change, or terminate the need for access.

| Entity | Common Authoritative Data Source | Lifecycle Events |
| --- | --- | --- |
| Employees | Human Resources Information System (HRIS), approved HR workflows | Hiring, start date, department transfer, termination |
| Contractors / partners | Contract management system, internal sponsor, partner management workflow | Contract start, renewal, scope change, expiration |
| Customers | Registration system, account master data, or valid product events | Sign-up, verification, voluntary lock, account closure |
| Service accounts / workloads | Service catalog, deployment system, application owner | Workload creation, API permission change, ownership transfer, decommissioning |

**An identity needs a stable internal identifier**, independent of email or display name. Emails and names can change; using email as a unique key can cause duplicate accounts or mislinkage when an address is reused.

### Minimum Input Data

For workforce identities, attributes commonly needed for policy evaluation include:

- an immutable employee or partner ID in the source system;
- status and effective start/end dates;
- relationship type (employee, contractor, intern, etc.);
- department, job title or job role, manager;
- location/jurisdiction if permissions depend on this data;
- identifier of the approver, sponsor, or access owner.

Not every application needs all attributes. Synchronize only the data required to enforce policy, adhering to the principle of personal data minimization.

## 4. Typical Stages and States

The **Joiner–Mover–Leaver** model describes three main event groups:

- **Joiner:** a person or workload becomes an eligible entity needing access.
- **Mover:** the relationship, duties, attributes, or work scope changes; the appropriate entitlement set must be recomputed.
- **Leaver:** the relationship or workload ends; access must be revoked and outcomes verified.

JML is a **business model**, not a mandatory fixed set of state values for every system. An organization might define lifecycle states as follows:

| Illustrative State | Condition | Access Expectation |
| --- | --- | --- |
| **Pending / Pre-joiner** | Verified information exists, but start date has not arrived | Accounts may be pre-staged; do not grant access to sensitive data yet |
| **Active** | Relationship is effective and usage conditions are met | Grant only permissions matching current role, policies, and approvals |
| **Changing / Mover** | Department, manager, or responsibilities are changing | Sync permissions to target entitlement set, resolve old permissions |
| **Suspended** | Temporarily paused due to policy/risk; potentially reversible | Restrict or block login/permissions; retain records to allow controlled restoration |
| **Terminated / Leaver** | Relationship ended or authoritative source confirmed termination | Disable access, revoke entitlements and credentials, resolve ownership |
| **Archived / Retained** | Account/identity is inactive, but records must be kept for an appropriate period | No access permitted; remaining data serves retention/audit obligations |

Illustrative state diagram:

```mermaid
stateDiagram-v2
    [*] --> Pending: HRIS records and verifies
    Pending --> Active: Effective date reached, grant access
    Active --> Changing: Role / department change
    Changing --> Active: Revoke old access, grant new access
    Active --> Suspended: Temporarily paused
    Suspended --> Active: Permitted to restore
    Active --> Terminated: Resignation / contract end
    Suspended --> Terminated: Relationship terminated
    Pending --> Terminated: Cancelled before start date
    Terminated --> Archived: Offboarding completed and archived
    Archived --> [*]: Retention period expired
```

This is an example to explain the concept. For **rehire** cases, there must be a verification process and a decision on whether to link the old identity or create a new record; never automatically reactivate all previous permissions. The “Changing” state may also be modeled as an **event** rather than a long-lived stored state.

### Effective Time vs. Processing Time

Distinguish between:

- **Event time:** when the business event takes effect, e.g., a contract ends at 18:00.
- **Recorded time:** when the source system records the change.
- **Processing time:** when IAM receives and processes the event.
- **Enforcement time:** when the application actually applies the permission change or disables the account.

These four timestamps can differ. In offboarding, the security-meaningful metric is **when access is actually blocked in each system**, along with latency and exceptions, rather than merely when someone clicked “complete” in an admin tool.

## 5. Joiner: From Verification to Usable Access

Joiner begins when there is a valid basis to create an identity. The process should both make the newcomer ready to work and avoid granting access too early or too broadly.

### Execution Steps

1. **Verify input:** check the approved hiring/partnership event, source ID, effective date, and accountable owner. Human identity proofing may belong to HR or partner workflows.
2. **Create or link identity:** look up by stable ID to avoid duplicates; record attributes and authoritative source.
3. **Compute target entitlement set:** based on job title, department, contract type, and policy; identify special permissions requiring approval.
4. **Create target accounts:** create accounts in the IdP/directory and applications via SCIM, connectors, or appropriate APIs.
5. **Configure secure authentication:** enroll MFA/passkeys per policy; do not distribute unencrypted secrets over insecure channels.
6. **Activate at the right time:** access rights need an effective date; for pre-joiners, allow only pre-approved pre-start access.
7. **Verify target systems:** reconcile account status and granted permissions; retain approval evidence and execution results.

**Example:** A new engineer joining the development team receives email, shared documentation, and read access to relevant repositories. Production access does not appear merely because they belong to the “Engineer” group; that access requires an explicit scope, approver, and expiration time.

### “Least Privilege” Does Not Mean Creating Friction

**Birthright access** (baseline permissions appropriate to job status) can be defined for items like email, intranet, or time-tracking tools. Permissions beyond the baseline must be requested and approved based on risk.

To avoid granting too little or too much, baseline access should be designed by role and reviewed periodically. For sensitive permissions, **just-in-time (JIT)** access and validity periods can be used.

## 6. Mover: When Identity Stays the Same but Access Must Change

Mover is the stage most prone to **privilege accumulation**. A person transferring departments does not lose their identity, yet many permissions tied to their old role must expire.

Suppose **An** transfers from Customer Support to Finance:

| | Before Team Transfer | Expected After Team Transfer |
| --- | --- | --- |
| Job role | Support Agent | Finance Analyst |
| Read tickets | Yes, within assigned scope | Revoke if not needed |
| Edit tickets | Yes | Revoke |
| View financial reports | No | Grant per policy/approval |
| Approve payments | No | Do not auto-grant just for being in Finance |

An illustrative diff calculation:

```text
Current permissions = {ticket.read, ticket.update, knowledge.read}
Target permissions  = {finance.report.read, knowledge.read}

To revoke = current - target
          = {ticket.read, ticket.update}

To grant  = target - current
          = {finance.report.read}
```

This formula is a starting point for **automated role-based entitlement management**. Exception permissions from individual requests, shared project permissions, regional limits, approvals, separation of duties (SoD), and time-bound permissions must be evaluated by policy before actual revocation/provisioning.

A Mover workflow must:

1. Receive the change event from the authoritative source along with its **effective date**.
2. Read existing permissions in target systems and compare them with the target entitlement set.
3. Identify old permissions to revoke, new permissions to grant, and exception permissions requiring approval.
4. Check **separation of duties (SoD)** conflicts, such as one person both creating and approving transactions.
5. Apply changes in an order consistent with policy; handle failed tasks.
6. Re-verify actual permissions and record evidence.
7. Set explicit expiration times for temporary handover permissions; auto-revoke upon expiration.

**Note on handover permissions:** In some workflows, an old permission must be kept for a few days to complete a handover. If an exception is made, record the reason, approver, expiration date, and revocation evidence. Never let old permissions persist indefinitely for lack of a follow-up event.

## 7. Leaver: What Does Terminating an Identity Mean Revoking?

When a person resigns or a contractor's agreement ends, the goal does not stop at marking `inactive` in an HR table. **Every relevant access path** must be addressed.

| Layer to Address | Action | Reason |
| --- | --- | --- |
| **IdP/directory** | Disable identity, block new authentication attempts | Prevent centralized login |
| **SaaS/internal apps** | Lock or disable local accounts and revoke roles/groups | Some systems maintain independent account states |
| **Sessions and tokens** | Revoke sessions, refresh tokens, and revocable tokens/credentials as supported | A prior session may remain active even after IdP lockout |
| **API keys, SSH keys, PATs, secrets** | Revoke/rotate individually issued credentials; rotate shared secrets as appropriate | Credentials may not be tied to an SSO login session |
| **Privileged access** | Revoke admin access, temporary grants, VPN, cloud permissions | Reduce risk of lingering independent admin paths |
| **Resource ownership** | Transfer ownership of projects, repositories, scheduled jobs, pipelines, service accounts | Prevent system outages or ownerless accounts |
| **Audit and retention** | Retain change history, evidence, and records per policy | Traceability and operational/legal obligations |

### Disabling Differs from Deleting Data

**Disable/deactivate** prevents account usage; **delete** removes the account or data per policy. All records should not be immediately deleted when a user leaves, as work records, logs, and business data may need to be retained. Conversely, retaining records must never leave active access behind.

### Token Revocation Is Not Always Immediate

Some systems issue **self-contained access tokens** with their own lifetimes. Disabling a user at the IdP may **not immediately invalidate already-issued tokens** if the target system does not check revocation status or support a suitable session termination mechanism.

Risk mitigations may include:

- short-lived tokens that do not auto-renew once the identity is blocked;
- revoking refresh tokens/sessions where supported;
- checking status at sensitive resources or using appropriate revocation mechanisms;
- minimizing residual window duration and monitoring target systems that miss time targets.

**One must never conclude “offboarding is complete” merely because an admin API returned HTTP 200.** You must verify that target accounts/permissions and actual access paths have been handled.

## 8. Where Do IdP, SSO, SCIM, and RBAC/ABAC Fit in the Lifecycle?

The lifecycle is an orchestration problem combining **business status + access permissions + execution results**. Different IAM technologies own different pieces.

| Technology / Approach | Contribution to Identity Lifecycle | Limitations to Watch |
| --- | --- | --- |
| **Identity Provider (IdP)** | Authenticates and issues session/identity info; usually the central login lockout point | IdP may not control every local app account or credential |
| **SSO (SAML/OIDC)** | Lets users log into federated apps via a single authentication flow | Does not automatically create/delete accounts or revoke all target permissions |
| **SCIM 2.0 / connector** | Creates, updates, disables accounts and manages groups/attributes when supported | App, group, and session behaviors still depend on implementation |
| **RBAC** | Computes permissions from job roles | Old roles must be revoked on team transfer; avoid creating too many roles |
| **ABAC** | Constrains permissions based on subject, resource, action, and context attributes | Attributes must be accurate, timely, and enforced at the API/app |
| **IGA / Access review** | Approvals, separation of duties, access recertification, exception tracking | Review decisions must be enforced, not merely saved as status |
| **PAM** | Grants/revokes and monitors privileged access; supports time limits and session controls | Does not replace lifecycle management for standard accounts |
| **Audit / SIEM** | Stores and analyzes create, modify, grant, revoke, login, and error events | Logs must correlate with identity and request, and be properly protected |

A simple architecture:

```mermaid
flowchart TD
    S["Authoritative source<br/>HRIS / contracts / service catalog"] -->|JML + attributes + effective date| O["IAM / IGA Orchestrator"]
    O --> P["Compute permissions / RBAC / ABAC<br/>Policies and approvals"]
    P --> A["Provision / deprovision<br/>SCIM / connector / API"]
    A --> D["IdP / Directory"]
    A --> X["Apps / SaaS / Cloud"]
    D -->|SSO: SAML / OIDC| X
    X -->|Check permissions at access time| R["APIs / data / resources"]
    O --> Q["Audit / error queue / reconciliation"]
    A --> Q
    X --> Q
```

An illustration of a **SCIM PATCH** request setting a user account to inactive:

```http
PATCH /scim/v2/Users/7ce6d65b-9ae6-4b26-8bd5-2b2d6f6d96c2 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

Under the SCIM model, the `active` attribute represents the active status of the account. How an application disables the account, updates groups, and handles sessions still depends on the vendor's implementation. SCIM is **not a login mechanism**; SSO **does not replace deprovisioning**.

### RBAC and ABAC Support Role Changes

- **RBAC:** changes groups/roles when a user transfers departments, such as from `SupportAgent` to `FinanceViewer`.
- **ABAC:** uses `department`, `employmentStatus`, resource classification, region, or session condition attributes to make access decisions.
- **Combined:** RBAC grants baseline permissions; ABAC constrains specific actions by object and context.

Pseudocode policy example:

```text
ALLOW document.read WHEN
    subject.status == "active"
    AND subject.department == resource.ownerDepartment
    AND subject.clearance >= resource.requiredClearance
    AND session.authenticationAssurance >= resource.minimumAssurance
OTHERWISE DENY
```

The policy above is only meaningful if identity attributes are updated on time and the application/API enforces permission checks on the protected operation.

## 9. Designing a Resilient Lifecycle Workflow

A command to “add user to group” is only one technical step. A reliable lifecycle workflow must translate **business events** into a **target state/entitlement set** and verify actual results, even under network errors, duplicate events, or target system downtime.

### Illustrative Event Processing Flow

```mermaid
flowchart TD
    E["Receive JML event"] --> V{"Valid source?<br/>Correct identifier?"}
    V -->|No| REJ["Reject and log reason"]
    V -->|Yes| C["Load identity state<br/>and event version"]
    C --> T["Compute target accounts / entitlements"]
    T --> G{"Permissions need approval<br/>or SoD conflict?"}
    G -->|Yes| H["Approval / exception handling"]
    G -->|No| EX["Dispatch tasks to target systems"]
    H --> EX
    EX --> K{"App confirms<br/>expected state?"}
    K -->|Yes| OK["Record result and audit"]
    K -->|Not yet| RET["Controlled retry,<br/>alert, reconciliation"]
    RET --> K
```

### Scenarios the System Must Handle

1. **Duplicate events:** HRIS sends the same event twice. Tasks must be **idempotent**: re-running must not create duplicate accounts, grant unintended permissions, or corrupt state.
2. **Out-of-order events:** a department transfer event arrives after a termination event. Versions/sources/timestamps must be checked to prevent reactivating a terminated identity.
3. **Partial failures:** the IdP locked the user, but a SaaS app failed. The workflow must represent **partial failure**, with retries, alerts, an assigned owner, and reconciliation evidence.
4. **Attribute drift:** groups in a target system were edited manually. **Reconciliation** compares expected and actual state, detecting drift and orphan accounts.
5. **Same-day changes:** events may be scheduled for a start or end date; the system must use consistent clocks and time zones and handle time skew.
6. **Delays, cancellations, or reversals:** a new hire does not show up, changes their departure date, or is rehired. Clear rules are needed for cancelling pending records and verifying rehires without auto-restoring old permissions.

The pseudocode below illustrates **desired state** thinking in a workflow; it is not code for a specific IAM product:

```text
onLifecycleEvent(event):
    verifyTrustedSource(event)
    identity = resolveStableIdentity(event.subjectId)
    if event.isStaleComparedTo(identity.currentVersion):
        record("ignored-stale-event")
        return

    target = calculateDesiredState(
        identity = identity,
        effectiveAttributes = event.attributes,
        accessPolicy = currentPolicy,
        approvals = validApprovals
    )

    changes = diff(readActualTargetState(identity), target)

    for change in orderByRiskAndDependency(changes):
        result = applyIdempotently(change)
        recordAudit(event.id, change, result)
        if result.failed:
            queueForRetryAndAlert(change)

    reconcileTargetState(identity, target)
```

For high-risk Leaver cases, an **emergency access block** may need to execute immediately before slower handover or sync steps. The system must not delay blocking access until all secondary tasks finish.

## 10. Controlling Residual Access and Periodic Reviews

The identity lifecycle does not run only when HRIS emits an event. A permission granted months ago may no longer be appropriate even if the user still holds the same title. Therefore, **access review / recertification** and independent reconciliation are necessary.

Types of permissions requiring special attention:

- **Permissions accumulated from old roles:** not revoked after a Mover event.
- **Out-of-role permissions:** granted via tickets or special groups with no expiration date.
- **Privileged permissions:** admin access, sensitive financial operations, production access.
- **Shared or delegated access:** shared accounts, data shares, authorized OAuth apps.
- **Ownerless machine identities:** tokens/secrets/workloads still active even though the owning product or team changed.
- **Local accounts outside the IdP:** rarely logged into, yet holding independent permissions.

A useful review workflow must define **who must decide** (manager, resource owner, application owner), **what evidence they see**, **which permissions must be revoked**, and **whether revocation has completed**.

Supporting principles:

- **Least privilege:** maintain only the access needed for current duties.
- **Deny by default:** deny when allow conditions are missing.
- **Just-in-time and time-bound access:** sensitive permissions are active only when approved and for the necessary duration.
- **Separation of duties:** prevent one person from holding conflicting permission combinations.
- **Continuous verification:** reconcile target systems rather than treating a sent command report as proof of execution.

## 11. Lifecycle for Service Accounts and Workloads

The identity lifecycle also applies to **non-human identities**: service accounts, CI/CD accounts, API-calling applications, and workloads running on cloud or container platforms.

For workloads, the corresponding stages may be:

| Stage | Business Example | Management Action |
| --- | --- | --- |
| **Joiner** | Deploying the `invoice-worker` service for the first time | Create workload identity, assign owner, grant queue-read and required data-write permissions |
| **Mover** | Service changes processing scope or transfers teams | Re-evaluate permissions, update owner, update policies and credentials as needed |
| **Leaver** | Decommissioning an instance or retiring a service | Revoke roles, trust relationships, tokens/keys; delete/manage accounts per decommission workflow |

Unlike workforce identities, the authoritative source can be a **service catalog, deployment system, or application owner**, not necessarily HRIS. Every machine identity should have a **purpose, owner, environment, permissions, authentication method, and expiration rules**.

Recommended measures:

1. Prefer **workload identity/federation** and short-lived credentials when supported by infrastructure.
2. Limit long-lived API keys; manage secrets in a secret manager with rotation schedules and revocation capability.
3. Do not share a single credential across multiple services when their activities must be distinguished.
4. Separate permissions across development, staging, and production environments; scope resources to actual needs.
5. Tie the decommission process to pipelines/IaC or the service catalog so permissions are not left behind when an app is deleted.
6. When the employee owning a service account leaves, transfer ownership and review associated credentials; **do not blindly delete a workload that still serves production business needs**.

## 12. End-to-End Example: From Joining to Leaving

An employee named **Lan** joins the customer care team, later transfers to product operations, and eventually resigns.

| Milestone | Source Event | Target Action | Verification |
| --- | --- | --- | --- |
| T–7 days | HRIS records valid offer, start date | Create pending record; pre-stage baseline access not yet active | Valid stable ID, manager, and effective date |
| T0 | Starts work | Activate IdP, MFA; provision email, CRM, and corresponding support permissions | Verify actual accounts and permissions in target systems |
| T+90 days | Transfers to operations | Revoke ticket update permissions; grant properly scoped, time-bound operations access | Reconcile before/after entitlement sets; verify approval and SoD |
| T+120 days | Temporary log-read access expires | Revoke JIT access and related derived credentials | Verify corresponding entitlement/session no longer exists |
| T+240 days | Effective resignation date | Lock IdP, deprovision SaaS, revoke sessions/tokens, transfer ownership | Receive confirmation from each system, track remaining errors |
| Post-offboarding | Periodic reconciliation | Detect active accounts or orphan permissions | Compare target systems against terminated identities |

These milestones are illustrative, not a standard SLA. For high-risk events, the organization needs different handling times and may need to lock access immediately upon receiving a valid directive.

### What If a Step Fails?

Suppose the IdP has locked Lan, but the CRM returns an error when disabling the account:

- The workflow records **Leaver partially completed**; it does not mark all access as revoked.
- The system retries, alerts, and escalates the task to the accountable person if thresholds are exceeded.
- Depending on the architecture, the security team applies additional blocking controls for the CRM until resolved.
- Once the CRM confirms the state, the IAM tool reads it back, records the completion timestamp, and stores evidence.

The key point is that **desired business state** and **actual application state** must be tracked separately.

## 13. Auditing and Measuring Lifecycle Quality

A lifecycle record needs enough detail to prove that permissions were granted and revoked on a valid basis:

| Field | Meaning |
| --- | --- |
| `eventId` and `source` | Which event, from which authoritative system |
| `subjectId` | Stable identity affected |
| `eventType` and `effectiveAt` | Joiner/Mover/Leaver or specific change and effective timestamp |
| `targetSystem`, `accountId` | Target account/system affected |
| `change` and `result` | Which entitlement was granted/revoked, success or failure |
| `approvedBy`, `policyVersion` | Approval basis / applied policy |
| `enforcedAt`, `verifiedAt` | When the application enforced and confirmed it |
| `correlationId` | Links the source event, request, app logs, and error handling |

Illustrative log example:

```json
{
  "eventId": "hr-jml-20391",
  "source": "hris",
  "eventType": "employee.department.changed",
  "subjectId": "person-1042",
  "effectiveAt": "2026-11-23T08:00:00Z",
  "targetSystem": "crm",
  "change": {
    "operation": "revoke",
    "entitlement": "ticket.update"
  },
  "policyVersion": "2026-11",
  "approvedBy": "manager-82",
  "result": "success",
  "enforcedAt": "2026-11-23T08:00:37Z",
  "verifiedAt": "2026-11-23T08:00:42Z",
  "correlationId": "iam-req-771"
}
```

This schema is illustrative. In practice, logs must be protected from unauthorized modification/deletion, access-controlled, governed by retention policies, and **must not record access tokens, passwords, or secret keys in plaintext**.

### Useful Operational Metrics

| Metric | Interpretation |
| --- | --- |
| **Joiner readiness** | Percentage of new hires with full baseline access ready on their start date |
| **Leaver deprovision latency** | Time from resignation effective time / valid event until access in each target system is actually blocked |
| **Mover access drift** | Count or percentage of old permissions remaining after a role change |
| **Orphan account count** | Accounts without a valid identity or owner |
| **Provisioning success rate** | Percentage of create/modify/revoke requests confirmed by target systems |
| **Review remediation completion** | Percentage of permissions flagged as invalid that were actually revoked |
| **Overdue privileged exceptions** | Number of expired exception privileges that remain active |

Target thresholds/SLAs depend on risk, account type, and organizational requirements; no single number fits every system.

## 14. Mistakes to Avoid

| Misconception or Flawed Implementation | Consequence | Fix |
| --- | --- | --- |
| Treating an identity as an email | Hard to link accounts accurately when email changes or is reused | Use stable IDs and an account linkage table |
| Only granting access on request without revocation events | Old permissions persist for years | Track Mover events, expiry, access reviews, and reconciliation |
| Assuming SSO solves offboarding too | Local accounts and tokens can stay active | Deprovision applications and handle credentials/sessions |
| Treating “command sent successfully” as revocation complete | Missed sync errors or unapplied changes | Read back / reconcile actual state |
| Deleting all data immediately on Leaver | Loss of required logs and records, potential business disruption | Separate access lockout, ownership transfer, and data retention policies |
| Leaving service accounts unmanaged | Ownerless keys/tokens, long-term residual access | Apply ownership, least privilege, and decommission workflows |
| Not handling duplicate, late, or out-of-order events | Duplicate accounts created, revoked permissions reactivated | Idempotency, versioning, retries, and reconciliation |
| Stopping access reviews at paper approvals | Denied permissions still remain in target systems | Tie review decisions to revocation commands and completion verification |

## 15. Knowledge Self-Check

You can evaluate an identity lifecycle process with these questions:

1. Who or which workload does this identity represent? **Which source** confirms it is still valid?
2. When an identity is created, who determines **baseline access** and special permissions?
3. When a person changes roles, how does the system **revoke old permissions**?
4. When that person leaves, which **accounts, sessions, tokens, and keys** could still be active?
5. If SCIM or a connector fails, who gets alerted, when does it retry, and how is target update confirmed?
6. Do service accounts have owners, short-lived credential mechanisms, and a revocation workflow upon service retirement?
7. Who recertifies permissions, on what cadence, and is there evidence of **revocation execution**?
8. Can you trace from a business event to the access decision, approver, and outcome in the application?

### Conclusion

**The identity lifecycle is managing the validity of an identity and all permissions tied to it over time.** Joiner creates and grants the right access, Mover adjusts access to match new responsibilities, and Leaver blocks access and revokes with verification. IdP/SSO, SCIM, RBAC/ABAC, IGA/PAM, workload management, and auditing work together to ensure that **the actual state in target systems continually converges on the policy-permitted access state**, thereby curbing privilege accumulation and residual access.

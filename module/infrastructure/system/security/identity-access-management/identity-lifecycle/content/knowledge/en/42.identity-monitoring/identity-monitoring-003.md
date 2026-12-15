# Privilege Anomaly in Identity Monitoring: Detecting and Handling Privilege Anomalies in IAM

A **privilege anomaly** is a state or behavior involving **high-sensitivity access permissions** that is inconsistent with an identity's approved permissions, current duties, policy, or legitimate usage patterns. Anomalies can arise **when granting permissions, activating permissions, using permissions, modifying policies, or revoking permissions**. The goal of identity monitoring is not merely to detect that someone just performed an admin action, but to answer **where that permission came from, whether it was valid at that exact time, what its actual scope is, whether it creates a privilege escalation path, and how to respond**.

For example, Binh transfers from Finance Maker to Audit Reviewer at 09:00. The IdP removed the `payment-maker` group, yet the finance application retains a **direct role assignment** allowing Binh to create transactions. At 09:15, Binh calls the payment creation API with an old token. These are two distinct signals: **residual privilege after Mover** (*residual privilege*) and **inappropriate use of a privilege** (*privileged use anomaly*). If the SIEM only checks login logs and sees successful MFA, it can miss both.

Another example: a service principal used by CI/CD is granted `iam.roles.update` across the entire cloud account, even though the pipeline only needs to deploy one application. There is no strange human login or MFA failure; the anomaly lies in the **principal–permission–resource relationship**, not an IP address. This is also a privilege anomaly.

This lesson belongs to the **Identity monitoring** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. The module studies **Joiner–Mover–Leaver (JML)** identity lifecycle management, from verification, account creation, and permission provisioning to review and revocation when roles change; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** to reduce residual access. Privilege anomaly is a monitoring topic that directly bridges **lifecycle intent, target permission state, sessions/tokens, and API-enforced actions**.

After this lesson, you will be able to distinguish types of privilege anomalies; build data sources and baselines; design rules to detect out-of-band admin grants, privilege escalation, SoD conflicts, post-Mover/Leaver residual rights, expired JIT access, and over-privileged service identities; understand limitations of risk scoring and UEBA; perform triage, containment, revocation, and effectiveness verification; and design accountable audits, KPIs, test matrices, and operational procedures.

> **Principle:** "Anomalous" does not equate to "compromised." An admin grant may be approved during an incident, while a seemingly normal grant can be a serious escalation path. Evaluate **grant source, duties, scope, timing, subject, inheritance paths, and action evidence** before drawing conclusions or responding.

## 1. What Actually Is a Privilege Anomaly?

In IAM, **privilege** is not just a role named `admin`. It can be the capability to:
- Read, modify, or delete sensitive data.
- Create/modify users, groups, roles, and authorization policies.
- Read or rotate credentials and secrets.
- Self-grant permissions, modify trust policies, or assume a stronger role.
- Execute high-impact financial transactions.
- Modify production, backup, or audit configurations.
- Activate JIT/PAM/break-glass.
- Access resources beyond assigned tenants, projects, or environments.

An anomaly can be:

1. **Anomalously granted permission:** a new role/permission broader than needed or lacking approval.
2. **Anomalous permission path:** group inheritance, trust, delegation, or resource policy opening access outside baseline.
3. **Anomalous permission activation:** a JIT role activated outside allowed tickets, durations, or devices.
4. **Anomalous permission usage:** a valid account performing sensitive actions inconsistent with duties, timing, or target objects.
5. **Residual permission:** an entitlement required to be revoked under JML or decommission that remains effective.
6. **Self-escalation:** a principal using existing permissions to grant new permissions to itself or a principal it controls.
7. **SoD violation:** a single actor can or did perform steps requiring independence.
8. **Workload anomaly:** a service principal/CI bot granted or using permissions outside its purpose.

### 1.1. Privilege Can Exist Without an "Admin Role"

| Example | Why Is It a Sensitive Permission? |
|---|---|
| `billing.refund.create` | Can impact cash flow |
| `users.password.reset` | Can lead to account takeover |
| `groups.members.add` | Can gain other permissions via groups |
| `secrets.read` | Can retrieve system credentials |
| `iam.policy.attach` | Can expand one's own access capabilities |
| `audit.logs.delete` | Can conceal activity |
| `backups.delete` | Can destroy recovery capability |
| `cloud.role.assume` | Can reach other resources via trust |
| `database.schema.alter` | Can cause data loss or alter logic |
| `payments.approve` | Can finalize sensitive business operations |

Classify privileges based on **actual capability, resource scope, effect, and inheritance paths**, not merely searching for the string `admin` in role names.

## 2. Five Layers to Monitor: Desired, Assigned, Effective, Activated, and Used

| Layer | Question | Example |
|---|---|---|
| **Desired** | Per HR, service catalog, policy, and approvals, what permissions should exist? | Binh is `audit-reader` |
| **Assigned/Observed** | What roles, groups, ACLs, keys/trusts are currently assigned at the target? | SaaS still holds `payment-maker` |
| **Effective** | In a specific context, what actions can the system actually Permit? | API still allows `payment.create` |
| **Activated** | Are eligible permissions currently activated in a session/JIT? | Admin role active until 10:00 |
| **Used** | What actions did the subject invoke, and did the business action commit? | Created transaction at 09:15 |

**Desired ≠ Assigned ≠ Effective ≠ Activated ≠ Used.**

An assigned role may be blocked by a Deny policy; a revoked role may linger in an old token; an effective permission may never have been used. Privilege monitoring must know whether it is referring to **ownership of rights, ability to use, or executed actions**.

### 2.1. Examples of Conflating Layers

- IAM emits `REVOKE_REQUESTED` yet target times out: do not report `VERIFIED_REVOKED`.
- PAM session ends yet direct admin grants outside PAM remain: do not conclude all admin access is gone.
- Audit shows only an API Permit yet the transaction failed: cannot claim the transaction completed.
- No admin actions seen in 90 days: does not prove no admin role exists.
- User removed from IdP group yet SaaS direct assignment remains: access persists outside the IdP path.

## 3. Classifying Privilege Anomalies by Source and Behavior

| Type | Indicator | Primary Risk |
|---|---|---|
| **Unexpected grant** | New role/permission without an approved request or IaC | Out-of-band provisioning |
| **Excessive scope** | Read-only job holds `tenant.admin` | Large blast radius |
| **Privilege escalation** | Principal edits policy, group, or role to gain power | Control takeover |
| **Self-grant / self-approval** | Requester self-approves their own admin access | Authority violation |
| **Role chaining** | Assuming another role via trust or unusual delegation | Bypassing direct controls |
| **Residual entitlement** | Mover/Leaver retains direct grants, tokens, or sessions | Residual privilege |
| **Privilege creep** | Permissions accumulated across multiple roles and projects | Exceeds current need |
| **SoD conflict** | One subject can both create and approve the same workflow | Lack of independence |
| **Unusual privileged use** | Admin API outside task or change window | Misuse/compromise to investigate |
| **Break-glass misuse** | Emergency role used routinely | Bypassing normal controls |
| **Expired JIT still usable** | JIT expired yet target/API still returns Permit | Revocation not effective |
| **Shadow admin** | Local/cloud/SaaS admin outside inventory | Hard to review and revoke |
| **Dormant admin activated** | Long-unused privileged account suddenly active | May be misuse or DR |
| **Privileged service key** | API key/workload identity has IAM rights beyond purpose | NHI risk |
| **Audit-control tampering** | Admin alters logging, retention, or alert policies | Hiding tracks or blinding monitoring |
| **Unexpected delegation** | Administrative rights granted to external identity | Expanding trust boundary |

### 3.1. Configuration Anomalies vs Behavioral Anomalies

A **configuration anomaly** is an overly broad grant/trust/role even if unused. A **behavioral anomaly** is usage deviating from patterns. Both need different data:
- Configuration: target IAM snapshots, roles/ACLs/trusts, policy versions, baselines.
- Behavior: API/PAM/OS/DB audits, sessions, actions, resources, outcomes, timestamps.
- Combined: who was granted what, when, and what actions followed the grant.

SIEM login logs alone cannot detect **unused powerful permissions**. IAM config scans alone cannot detect **actions that already happened**.

## 4. Privilege Defined by Impact and Scope

Permissions can be tiered by **impact level**:

| Reference Tier | Sample Permissions | Context |
|---|---|---|
| **Routine** | Read approved internal dashboards | Daily duties |
| **Sensitive read** | View personal or financial data | Need-to-know, audit |
| **Sensitive write** | Edit employee records, invoices | Object authorization |
| **Privileged operator** | Deploy/restart production services | Change control |
| **Security admin** | Edit IAM policy, reset MFA, rotate secrets | Strict controls and SoD |
| **Recovery/root** | Recover IdP, tenant admin, delete backups | Very high privilege, break-glass |
| **Indirect privileged** | Can edit CI job to obtain cloud admin token | Indirect privilege via dependency |

This is only an **illustrative model**; organizations must evaluate actual capabilities. Notably, a permission to **edit policies or mint tokens** can be stronger than many direct data operations.

### 4.1. Scope Changes Risk Level

`reports.read` on one tenant differs from `reports.read` organization-wide. `role.admin` in staging differs from `role.admin` in production. A permission that sounds "small" by name can be **massive by resource count**.

### 4.2. Blast Radius

When classifying an anomaly, evaluate:
- How many tenants/projects/resources are affected?
- Can it modify authorization, auditing, or credentials?
- Can it pivot from one environment to another?
- Is there a path to production data or recovery?
- Is it a human, service, shared account, or third-party principal?
- Can it create additional principals or new keys?

## 5. Permission Relationships Form a Graph, Not a Flat Role List

A subject can receive permissions via:
- Direct assignment.
- Group membership, nested groups.
- Role hierarchy.
- Resource policies or ACLs.
- Trust relationships/assume-role.
- Application permissions and OAuth scopes.
- Database roles/ownership.
- Kubernetes RoleBinding/ClusterRoleBinding.
- PAM/JIT activation.
- Delegation or service-account impersonation.
- CI/CD service connections and pipeline edit rights.

```mermaid
flowchart LR
    U[Human / workload identity] -->|member of| G[Group]
    G -->|assigned| R[Role]
    U -->|direct grant| GR[Additional grant]
    R -->|permissions| P[Action on resource]
    GR -->|permissions| P
    U -->|eligible + activated| J[JIT role]
    J -->|permissions| P
    U -->|trusted delegation| T[Assumable principal]
    T -->|effective rights| P
    P -->|checked by| API[API / resource PEP]
    BASE[Approved policy + purpose] -->|expected rights| P
```

A privilege anomaly can hide in **edges**—for example, a user only has permission to edit membership of a group, yet that group holds an admin role. If dashboards count only direct admin assignments, this escalation path goes unseen.

### 5.1. Direct Privilege vs Indirect Privilege

| Permission Path | Evidence Needed |
|---|---|
| Directly assigned admin role | Grant ID, scope, approver |
| Group assigned admin | Membership history + role assignment |
| Can assume cloud role | Trust policy, allowed principals, conditions |
| Can edit CI workflow to use prod token | Repo permissions, workflow trust, CI environment policy |
| Can alter IGA role mappings | Policy edit privilege and deployment controls |
| Can read admin vault credentials | Secret path access, key/lease lifecycle |
| Can manage high-privilege service account | Impersonation/act-as policy, target bindings |

**Do not equate "no direct admin role" with "cannot reach admin privilege."** Evaluating indirect paths requires analyzing permission relationships and trust.

## 6. Privilege Baselines: "Anomalous" Compared to What?

A baseline can come from:
1. Approved **role catalog and least-privilege policies**.
2. **Access requests/approvals** with scope and expiry.
3. **HR JML status** and current duties.
4. **Service catalog/workload purpose** for non-human identities.
5. **IaC/GitOps desired state** with versions and approvals.
6. **Target IAM snapshots** for existing permissions.
7. Verified **historical usage** to evaluate behavior.
8. **Peer groups** with similar duties, without assuming the majority is always right.
9. **PAM/JIT eligibility/activation rules**.
10. **Business SoD policies** and object-level constraints.

### 6.1. Policy Baselines Differ from Behavioral Baselines

| Baseline | Question | Limitation |
|---|---|---|
| **Normative/policy** | By authority, what permissions is the subject *allowed* to hold? | Must stay updated with roles and business changes |
| **Observed state** | What permissions does the target actually grant now? | May already contain wrong grants |
| **Behavioral** | What does the subject usually do? | Doing something wrongly often does not make it right |
| **Peer-group** | What pattern do peers in the same job have? | Peer group itself may be over-privileged or ill-matched |
| **Risk/context** | At this moment, how sensitive is the action? | Signals can be missing/wrong/stale |

**Do not learn "normal" solely from previously Permitted traffic.** If an out-of-policy admin account operates daily, a behavioral baseline treats it as normal, whereas a policy baseline still flags the unauthorized right.

### 6.2. Baseline Validity Windows and Scope

A baseline record requires:
- Version.
- Owner/approver.
- Valid-from/valid-to or effectiveAt.
- Environment, tenant/resource.
- User/workload category.
- Risk tier and time-bound exceptions.
- Source and confidence.

An old baseline from before a Mover must not be used to retain old roles after the HR event takes effect.

## 7. Data Sources to Collect

| Source | Privilege Signals | Common Blind Spots |
|---|---|---|
| **HRIS/lifecycle registry** | Joiner, Mover, Leaver, owner status | Does not directly describe target grants |
| **IdP/directory** | Group/role changes, MFA, sign-in sessions | Misses local/direct SaaS grants |
| **IGA/access requests** | Approved entitlements, reviewer decisions | Desired is not effective |
| **SCIM/provisioning** | Create/update/disable, target responses | 202 Accepted is not applied |
| **Cloud IAM** | Role bindings, trusts, policy changes, assume-role | Complex cross-account delegation |
| **Kubernetes** | RoleBinding, ClusterRoleBinding, SA access | Ephemeral tokens, namespaces |
| **Database/OS** | Privileged users/roles, sudo, DDL | Audit coverage may be missing |
| **PAM/JIT** | Activation, sessions, expiry, checkout | Direct grants outside PAM remain |
| **Secrets manager/PKI** | Key/cert issuance, reads, rotations, revokes | Secret metadata does not prove usage |
| **CI/CD** | Pipeline permissions, service connections, deploy runs | Code/approval lineage may be missing |
| **API gateway/app PEP** | Privileged action Permit/Deny, resource ID | Misses endpoint bypasses |
| **SIEM/UEBA** | Correlation, behavioral anomalies | Sees only ingested sources |
| **Service/CMDB catalog** | Workload purpose/owner/decommission | Can be stale or miss manual principals |
| **Policy/IaC repository** | Desired grants, rule versions, change approvals | Misses manual drift without readback |

### 7.1. Coverage Is a Mandatory Attribute

A detection engine reporting `NO_ANOMALY` while skipping a cloud account or missing SCIM logs cannot claim the entire system is safe.

Record:
- Which tenants/accounts/projects/clusters/apps were scanned.
- Connector permissions/last successful scan.
- Log ingestion lag.
- Event types unsupported by the source.
- Data gap windows.
- Completeness state: `COMPLETE`, `PARTIAL`, `UNKNOWN`.

**Seeing no grant does not mean no grant exists** when the source is not fully read.

## 8. Normalizing Privilege Data into an Entitlement Graph

To detect cross-system anomalies, separate these entities:

| Entity | Key Fields |
|---|---|
| **Identity** | Canonical ID, human/service, lifecycle status |
| **Native account** | Provider, tenant, immutable native ID |
| **Workload** | Service ID, environment, owner, purpose |
| **Role/permission** | Action, resource type, effect |
| **Grant** | Direct/inherited, source, approval, scope, expiry |
| **Group/trust edge** | Membership, assume-role, delegation, conditions |
| **Credential/session** | Key/token/session reference, validity/state |
| **Privileged action** | Request ID, actor, resource, result |
| **Policy** | Version, effective date, SoD constraints |
| **Finding** | Anomaly type, evidence, confidence, owner, status |

### 8.1. Canonical Identity Must Not Rely on displayName

`admin-prod` can collide across multiple tenants. A Kubernetes ServiceAccount deleted and recreated with the same name has a different native UID. Human names/emails can also change.

Bind:
- Native immutable ID.
- Security boundary (tenant/account/cluster).
- Canonical identity/workload ID.
- Historical mapping by effective interval.

If mapping is uncertain, mark `MAPPING_AMBIGUOUS`; do not attribute the behavior of two principals to the same person.

### 8.2. A Single Permission Can Have Multiple Grant Paths

Suppose `reports.write` exists through:
- Approved baseline role.
- Active JIT role.
- Direct SaaS grant outside IaC.

Revoking JIT does not mean the permission loses effect if the direct grant remains. Monitoring must enumerate **all grant paths** and verify actions at the target when needed.

## 9. Privilege Anomaly Event Model

An event should carry **evidence, timing, policy context, and permission path linkage**.

```json
{
  "eventId": "iam-priv-evt-01912",
  "eventType": "PRIVILEGE_GRANT_OBSERVED",
  "principalRef": "tenant-17/principal-901",
  "canonicalIdentityId": "iam-user-1042",
  "resourceRef": "cloud-prod/project-reporting",
  "permissionRef": "iam.roleAdmin",
  "grantId": "grant-221",
  "grantSource": "DIRECT_TARGET",
  "actorRef": "iam-user-290",
  "changeRequestRef": null,
  "observedAt": "2026-11-23T02:15:00Z",
  "ingestedAt": "2026-11-23T02:15:06Z",
  "policyVersion": "iam-least-privilege-v8",
  "sourceSystem": "cloud-iam-audit",
  "correlationId": "authz-change-490",
  "observationCompleteness": "VERIFIED_FOR_SCOPE"
}
```

**This JSON is an illustrative example**. Production logs must avoid raw tokens, passwords, client secrets, and unnecessary personal data.

### 9.1. Do Not Omit the Actor Chain

A privileged action may be executed by automation on behalf of a user. Store:
- Verified human initiator if present.
- Workload principal calling the target.
- Approver or JIT ticket.
- Target resource and action.
- Policy decision and PEP enforcement.
- Business outcome.

**A service principal is not by default an "independent approver"** when one person can control the automation.

## 10. Detection Pattern 1 — Unapproved Privilege Grant

A sensitive role is assigned without a valid matching approval/policy source.

Rule logic:
1. Observe `GRANT_CREATED` at the target.
2. Resolve principal/resource/scope.
3. Classify whether the role/permission is privileged.
4. Search for an approved access request or IaC change for that **exact scope**.
5. Check effective time, approval owner, and expiry.
6. If no basis exists or approval mismatches, emit a finding.

```text
if observedGrant.isPrivileged:
    approved = findTrustedApproval(
        principalId=observedGrant.principalId,
        permission=observedGrant.permission,
        resourceScope=observedGrant.resourceScope,
        effectiveAt=observedGrant.grantedAt
    )

    if approved is ABSENT:
        emitFinding("UNAPPROVED_PRIVILEGE_GRANT")
    else if approved is INCOMPLETE_OR_UNAVAILABLE:
        emitFinding("GRANT_PROVENANCE_UNKNOWN")
```

### 10.1. Do Not Infer Approval from a Self-Entered Ticket ID

A field `ticket=CHG-123` is not enough. Read **approval status, scope, and approver** from a trusted workflow. A ticket could be closed, rejected, or intended for another resource.

### 10.2. Valid Exceptions

Emergency break-glass may follow a separate process. Confirm incident, actor, scope, TTL, and post-review. **Do not skip rules automatically simply because a role name contains `emergency`**.

## 11. Detection Pattern 2 — Privilege Creep Across Joiner–Mover–Leaver

### 11.1. Joiner

A newly hired employee has not finished onboarding yet already holds admin roles across multiple systems.

Check:
- HR effective start.
- Baseline roles per duties.
- Approvals, separation of duties.
- Target grants.
- Credential/MFA enrollment.
- Scope reconciliation post-provisioning.

A Joiner having many permissions **is not automatically a violation** if admin duties are approved; the issue is permissions mismatching purpose/approvals.

### 11.2. Mover

User changes teams yet retains old permissions:
- HR Mover effective.
- Desired entitlements recalculated.
- New roles may have been granted.
- Old group removed in IdP.
- Target direct grant/DB role remains.
- Old session/token still used.

Signal: `POST_MOVER_RESIDUAL_PRIVILEGE`.

### 11.3. Leaver

After the effective date, an account remains:
- Enabled.
- Holding cloud roles.
- PAM/JIT active.
- Holding personal access tokens.
- Calling APIs successfully.
- Retaining local OS/DB accounts.

Signal: `POST_LEAVER_PRIVILEGE_PRESENT` or `POST_LEAVER_PRIVILEGED_ACTION`.

**An effective Leaver is typically a policy access-blocking condition, not merely a risk score to average out.** If a service account created by the Leaver still runs legitimately, distinguish the human account from the workload principal.

### 11.4. Role History Must Be Versioned

If a current role snapshot shows the user only holds Reviewer, one cannot infer they **never held Maker** at the time of a transaction. Store role assignment intervals and policy versions to reconstruct historical permissions.

## 12. Detection Pattern 3 — Privilege Escalation and Indirect Escalation Paths

Privilege escalation can occur when a subject:
- Adds themselves to a privileged group.
- Self-assigns a policy/role.
- Modifies a trust policy to assume another role.
- Alters an IAM permission boundary or account policy.
- Creates a service principal and grants it strong permissions.
- Edits a pipeline able to fetch production secrets.
- Changes an approval workflow to bypass checkers.
- Modifies policy engine/default deny or rule precedence.
- Edits audit settings to hide changes.

### 12.1. Self-Escalation Is Not Only Direct Self-Grant

A user without `role.admin` who has `groups.members.add` on the Admin group has an **indirect path**. Rules must inspect privilege closure, not just `actor == direct grantee`.

### 12.2. Separate Detection from Prevention

**Detection:** alerts when IAM policies change or a new escalation path appears.

**Prevention:** authorization/PDP/permission boundaries, protected change workflows, and SoD must **block invalid actions before they are applied** wherever possible.

**Monitoring does not replace preventive controls.** An alert reaching the SOC after a root role has been granted may be too late.

### 12.3. Behavioral Sequences

A multi-event sequence can matter more than one event:
1. User receives a role able to edit groups.
2. Adds a service principal to a privileged group.
3. Service principal acquires a token.
4. Token is used to modify IAM policies.
5. Audit configuration is disabled.

Correlation based on **principal/grant/role/credential IDs, event times, and causal links** identifies escalation paths; do not join solely by IP.

## 13. Detection Pattern 4 — SoD Conflicts

**Segregation of Duties** requires conflicting duties to be separated by policy, such as:
- Creating and approving payments.
- Adding vendors and approving disbursements.
- Requesting and self-approving privileged access.
- Modifying IAM policies and self-approving the change.
- Modifying production config and deleting audits.

| SoD Type | What to Check |
|---|---|
| **Static SoD** | Does one subject simultaneously hold conflicting roles? |
| **Dynamic SoD** | Are two conflicting roles activated in the same context? |
| **Transaction SoD** | Are Maker and Checker of the same business object independent? |
| **Cross-system SoD** | Do rights across SaaS A and ERP B create a conflict? |
| **Delegation SoD** | Does automation acting for a human mask the true actor? |

### 13.1. "Having Two Accounts" Does Not Prove SoD

If Binh uses a human account to create a payment and controls bot `payment-checker` to approve it, this may be an SoD violation even though logs show two principals.

Link:
- Human initiator.
- Workload executor.
- Business object ID.
- Verified approver.
- Policy, delegation constraints.
- Action/commit outcome.

**SoD anomalies can be hard constraints**; do not wait for a behavioral model to confirm them.

## 14. Detection Pattern 5 — Privileged Use Outside Duties or History

Someone with valid permissions can still use them anomalously:
- Deleting large amounts of production data.
- Creating batches of admin accounts.
- Exporting sensitive data for the first time.
- Accessing outside change windows.
- Editing audit configurations right after privileged access.
- Running DDL on a production database without a change request.
- Resetting MFA on multiple accounts.
- Reading multiple secrets outside their operating service.

### 14.1. Context-Aware Behavioral Baselines

| Factor | Question |
|---|---|
| Work role | Is this a routine duty? |
| Resource | Production or staging? Sensitive data? |
| Action | Read, write, delete, or edit permissions? |
| Time | Change window, on-call, incident? |
| Session | Is JIT activation valid? |
| Device | Managed device and assurance? |
| Volume | How many objects, compared to normal workload? |
| Pattern | Multiple rare actions in an event sequence? |
| Outcome | API Deny or business transaction committed? |
| Approval | Is there an approved ticket matching resource/scope? |

**"First time doing something" is not automatically an attack**: a user might be newly on-call, a recent Mover, or handling an incident. Assess confidence and triage rather than permanently labeling malicious.

### 14.2. Single Event vs Event Sequence

One `users.resetPassword` may be a valid ticket. However, **dozens of resets followed by creating a new admin role and disabling logging** carries a stronger signal. Preserve chronological order, actor lineage, and service correlation.

## 15. Detection Pattern 6 — Privileged Access via PAM and JIT

PAM/JIT allows:
- Eligible principals to receive elevated roles.
- Permissions activated for a bounded duration/task.
- Access recorded via audit/sessions.
- Revocation upon expiry and target verification.

Anomalies:
1. Activating a role without an incident/change ticket.
2. Activating from an ineligible identity.
3. TTL exceeding approved limits.
4. Resource scope broader than requested.
5. One actor both requesting and approving when SoD forbids it.
6. Direct login to target bypassing PAM.
7. Session/credential remaining active past expiration.
8. Key checked out yet not rotated after a sensitive session.
9. Repeated break-glass usage replacing routine workflows.
10. Auditing or session recording disabled.

### 15.1. Session End Does Not Equal Loss of All Rights

A PAM session ends, yet:
- Direct grants outside PAM remain.
- Already-issued JWTs remain valid.
- Cloud role sessions still have TTL left.
- OS/DB accounts remain enabled.
- Checked-out credentials still work.

Thus, `JIT_EXPIRED_BUT_EFFECTIVE` requires combining **PAM logs, target readback, and PEP outcomes**.

### 15.2. Emergency Access Must Not Be Treated as Malicious by Default

Break-glass can be legitimate when incident, actor, purpose, and post-review are complete. An "emergency role activated" signal should trigger **high-assurance audit/review**, rather than auto-blocking during a normal control-plane outage with no recovery route.

## 16. Detection Pattern 7 — Non-Human Identities with Anomalous Privileges

A service identity may:
- Hold tenant-wide admin when it only needs to call one API.
- Share keys across multiple workloads.
- Be created outside IaC.
- Have a Leaver owner.
- Receive new roles without approval.
- Have workload federation trust open to all branches/repos.
- Call delete or policy-edit APIs outside purpose.
- Use production credentials from dev/staging.
- Retain permissions after workload decommissioning.

### 16.1. Comparison Table: Human vs Machine Baselines

| Dimension | Human Privileged Account | Service/Workload Identity |
|---|---|---|
| Ownership | HR + manager/team | Service catalog + technical owner |
| Authentication | MFA, device, SSO | Federation, secrets, certificates, tokens |
| Expected activity | Duties/on-call/change window | Job schedule, deployments, API purpose |
| Session anomalies | Unusual login, session hijack | Token exchange from odd issuer/branch |
| Permission anomalies | Unexpected admin grant | Overprivileged service principal |
| JML | Direct Joiner/Mover/Leaver | Owner JML + workload lifecycle |
| Revocation | Account/role/session/token | Principal/grants/trust/secret/session |
| Evidence | Human initiator, approvals | Workload run ID, CI job, owner, trust |

**Do not apply the same human MFA/GeoIP rules to multi-region workloads**, as it causes massive false positives without catching real threats.

### 16.2. Credential Exposure Is a Signal of Exploitable Privilege

If a static key is leaked and holds `iam.policy.write`, the risk is not merely "secret exposed" but **privilege accessible by possession of the credential**. You must:
- Locate all associated principals/grants.
- Revoke/rotate the key per incident response.
- Check derived tokens/sessions.
- Reconcile actual actions that occurred.
- Narrow permissions and change auth mechanisms if appropriate.

## 17. Detection Pattern 8 — Shadow Admins and Unmanaged Access

A permission can exist as:
- Local root/sudo on a host.
- Database superuser.
- Direct SaaS app administrator.
- Cloud role assigned outside IaC.
- Kubernetes ClusterRoleBinding.
- Privileged token inside CI/CD.
- Ownerless emergency account.
- Resource-level delegation.

If inventory collects only IdP roles, these permissions are "invisible."

### 17.1. Discovery and Reconciliation

Combine:
- Scheduled target scans.
- Event-driven grant changes.
- Native IAM/DB/OS/Kubernetes APIs.
- IaC desired state.
- Access request/approval registry.
- Privileged usage audits.

**Absence from the catalog does not permit immediate deletion.** It could serve backup/DR. Raise a finding with owner and deadline, verify dependencies before decommissioning, while applying risk-based containment if needed.

## 18. Detection Pattern 9 — Policy and Audit Tampering

Highly privileged actors may attempt to:
- Reduce log retention.
- Disable audit emitters.
- Delete SIEM exports.
- Edit IAM policies to permit broadly.
- Change role mappings.
- Remove security alerts.
- Disable MFA requirements for privileged roles.
- Change trust issuers or audiences.
- Bypass approval gates in CI/CD.

These events may be legitimate within approved changes, but their **defensive impact is huge**, requiring high-priority monitoring and independent audits.

### 18.1. Do Not Rely Only on Logs from the System Being Modified

If a user has rights to disable logging at the source, maintain:
- Provider-level control-plane audits when available.
- Early forwarding of logs to protected storage.
- Tamper-evident storage and access separation.
- Detectors monitoring **heartbeats/coverage**, since "no more logs" can itself be an incident signal.
- Policies blocking unauthorized disabling wherever possible.

## 19. Detection Pattern 10 — Cross-Tenant and Cross-Environment Privileges

A user/service approved in:
- Tenant A receives permissions in Tenant B.
- Staging holds a production role.
- A small project receives organization-wide rights.
- Namespace `orders` receives a cluster-wide ClusterRoleBinding.
- Read-only customer data holds export-all-tenants.

Detection must inspect **resource scope and trust boundaries**, not just permission names.

### 19.1. Never Trust Client-Supplied Tenant Claims

An API request body containing `tenantId=org-17` is not proof of authorization to access org-17. Resource ownership/classification must resolve from a **trusted target registry** or authenticated resource.

### 19.2. Cross-Account Role Assumption

A cloud principal can assume another role via trust. Escalation detection must:
- Traverse trust edges.
- Inspect conditions.
- Retrieve policies of the assumed role.
- Record the real session principal and source identity when available.
- Compare against approved workload purpose.

## 20. Rule-Based, Graph, and Behavioral Detection

Three complementary approaches:

| Method | Best Suited For | Limitations |
|---|---|---|
| **Deterministic rules** | Leaver still enabled, unapproved admin, expired JIT | Relies on metadata and accurate policy logic |
| **Graph/path analysis** | Indirect escalation, nested groups, trust chaining | Requires normalizing policies and effective status |
| **Behavior/UEBA** | Sudden usage spikes, rare actions, unusual sequences | False positives, data drift, lack of ground truth |
| **Statistical thresholds** | Grant spikes, privileged downloads | Thresholds differ across workloads |
| **Correlation/time windows** | Grant → admin action → audit disabled | Multiple sources and clock skew |
| **Target reconciliation** | Desired vs observed/effective mismatch | Snapshot intervals introduce lag |

**Do not pick one technique and discard the rest.** Rules catch a Leaver account still holding admin even with zero actions; behavioral analytics catch valid users starting dangerous actions; graphs expose indirect privilege paths.

### 20.1. Precise Rules Outweigh Generic Risk Scores

A `PRIVILEGED_GRANT_WITHOUT_APPROVAL` signal may warrant a hard rule finding. It must not be suppressed by a compliant device, familiar IP, or strong MFA.

## 21. End-to-End Detection Architecture

```mermaid
flowchart TD
    HR[HR/JML + service catalog] --> DES[Desired privilege state]
    APP[Access requests + approved changes] --> DES
    IAM[IdP/cloud/DB/K8s/PAM grants] --> OBS[Observed assignments + trust]
    LOG[API/OS/DB/CI-CD privileged usage] --> USE[Privileged action events]
    POL[Policy, SoD, risk classification] --> ENG[Correlation + rule/graph/behavior]
    DES --> ENG
    OBS --> ENG
    USE --> ENG
    ENG --> F{Anomaly / gap?}
    F -- No --> MET[Coverage + health metrics]
    F -- Yes --> FIND[Finding: type, evidence, severity]
    FIND --> TRI[Triage + owner verification]
    TRI --> ACT[Contain / revoke / remediate]
    ACT --> VER[Target readback + effective checks]
    VER --> FIN[Closure evidence and recurrence prevention]
    FIN --> ENG
```

### 21.1. Two Monitoring Paths Are Required

- **Event-driven:** fast detection when grants, sessions, or policies change.
- **Scheduled scan/reconciliation:** catches manual grants, missed events, slow propagation, and out-of-IaC rights.

Event streams alone do not guarantee completeness: connectors can go offline, and events can arrive late or drop.

## 22. Event Schema for Privilege Monitoring

A normalized event should separate **change, assignment, authorization, and usage**.

| Field | Purpose |
|---|---|
| `eventId` | Deduplication, chain of custody |
| `eventType` | GRANT/REVOKE/ACTIVATE/USE/POLICY_CHANGE |
| `subjectId` | Identity receiving permissions |
| `actorId` | Who executed the change |
| `workloadId` | If actor is automation |
| `resourceId` | Related resource |
| `permissionId` | Specific permission/role |
| `grantPath` | Direct/group/trust/JIT |
| `scope` | Tenant/project/namespace |
| `status` | REQUESTED/APPLIED/DENIED/VERIFIED |
| `occurredAt` | Source event time |
| `ingestedAt` | Ingestion time |
| `policyVersion` | Applied version |
| `approvalRef` | Permission provenance |
| `correlationId` | Links JML/request/API |
| `sourceTrust` | Authoritative source |
| `completeness` | Observation coverage |
| `evidenceRef` | Log/target readback reference |

### 22.1. Example Event

```yaml
eventId: priv-grant-20261123-501
eventType: ENTITLEMENT_ASSIGNMENT_OBSERVED
subject:
  canonicalIdentityId: iam-user-1042
  nativeAccountRef: finance-saas/account-418
actor:
  principalId: iac-provisioner-prod
resource:
  targetRef: finance-saas/tenant-org-17
  entitlement: role-payment-maker
grant:
  nativeGrantId: assign-881
  origin: DIRECT
  approvalRef: null
  observedStatus: ACTIVE
temporal:
  occurredAt: "2026-11-23T02:15:00Z"
  ingestedAt: "2026-11-23T02:15:06Z"
context:
  lifecycleStatus: MOVER_EFFECTIVE
  desiredStatus: REVOKED
  source: finance-saas-admin-audit
  completeness: VERIFIED_FOR_SCOPE
  policyVersion: jml-access-v7
correlationId: jml-mover-811
```

**This is an illustrative schema**, not a standard of SCIM, SIEM, or any cloud provider. Production must verify authority, handle versions, and avoid leaking secrets/raw tokens.

## 23. Normalizing Timestamps and Event Ordering

A JML sequence has multiple timestamps:
- `effectiveAt`: when permissions must change per HR/policy.
- `eventOccurredAt`: when the target recorded the change.
- `ingestedAt`: when SIEM received it.
- `appliedAt`: when the target actually completed it.
- `verifiedAt`: when readback occurred.
- `expiresAt`: JIT/grant deadline.
- `lastUsedAt`: latest usage evidence, with confidence level.

### 23.1. Late and Out-of-Order Events

Never assume the last event entering a queue represents the newest state. For example:
1. HR Leaver effective.
2. IAM revokes.
3. Delayed callback from an old grant arrives.
4. Provisioner attempts to regrant.

Use **version/generation checks and current lifecycle validation** to prevent old callbacks from regranting permissions.

### 23.2. Clock Skew

Two machines skewed by a few minutes can distort whether an "admin action occurred after revocation." Record time source, UTC offset, clock, and confidence. When establishing accountability, cross-reference target, IdP, and gateway logs instead of trusting a single unverified timestamp.

## 24. Desired–Observed–Effective Reconciliation Logic

A detector should evaluate cases such as:

| Desired | Observed | Effective | Finding |
|---|---|---|---|
| Read role only | Direct admin grant present | Admin Permit | EXCESS_PRIVILEGE |
| Old role must be REVOKED | Target still holds role | Can Permit | RESIDUAL_AFTER_MOVER |
| Leaver disabled | Account enabled | Session Permit | POST_LEAVER_ACCESS |
| JIT expired | Role still assigned | Token still Permits | JIT_REVOCATION_INCOMPLETE |
| No app principal | Target has service principal | Insufficient telemetry | SHADOW_IDENTITY |
| Approved admin | Target admin matches scope | Admin action in change window | Not necessarily anomalous |
| Approved admin | Target admin matches scope | Deletes audit out of policy | PRIVILEGED_MISUSE |
| No grant | Scan lacks read permission | UNKNOWN | COVERAGE_GAP, do not claim absent |

### 24.1. Effective Permissions Are Hard to Enumerate Completely

Some policies depend on ABAC, time, resource properties, deny rules, or request context. No tool can reliably enumerate every capability under every condition.

Combine:
- Readback of assignments/trusts/resource policies.
- Policy simulation where supported by the provider.
- Testing **critical actions** via non-destructive negative tests.
- Logging actual PEP Permit/Deny outcomes.
- Documenting limitations and conclusion confidence.

**Do not execute real destructive operations like deleting production data just to test privileges**. Use simulate/dry-run APIs or safe test resources if approved.

## 25. Correlation: Linking Permission Changes to Actions

An event chain:

```text
T0  HR Mover effective
T1  IAM role revoke requested
T2  SaaS direct grant still PRESENT
T3  SSO session unchanged
T4  API privileged action PERMIT
T5  Business transaction COMMITTED
T6  Security finding opened
T7  Direct grant removed
T8  Token/session invalidated or expired
T9  Effective access verified DENY
```

A trustworthy anomaly needs:
- **Causal links**: HR event → provisioning operation → target assignment.
- **Identity lineage**: human user → native account → session/token.
- **Permission path**: role/group/direct grant/trust → action.
- **Business object**: transaction/resource ID.
- **Time ordering** accounting for skew.
- **Outcome**: PEP Permit, business commit, verified revocation.

### 25.1. Correlation IDs Do Not Replace Authorization

A request with a valid ticket ID may not match the right principal, action, or resource. Matching correlation IDs in logs do not prove an approved workflow. Cross-check trusted request/approval state.

### 25.2. Limitations of Joining by IP

An IP may be NAT for thousands of people or a CI proxy. Do not conclude multiple actions from the same IP belong to the same principal without trusted account/session/credential bindings.

## 26. Privilege Anomaly Scoring: Useful, Yet Never Replaces Hard Rules

A reference scoring model:

| Signal | Illustrative Weight |
|---|---:|
| Unapproved privileged grant | +45 |
| Production resource | +15 |
| Account recently reset MFA | +10 |
| Privileged action outside change window | +15 |
| Cross-tenant/unknown resource | +20 |
| Confirmed credential exposure | +50 |
| Target grant residual after Leaver | Hard Deny / Critical finding |
| SoD transaction conflict | Hard Deny |
| Incomplete source | UNKNOWN, not 0 |

These weights are **not standard defaults** and must not be applied to production without calibration. They illustrate how signals adjust investigation priority.

### 26.1. Severity Differs from Confidence

- **Severity/impact:** if true, how large is the risk?
- **Confidence:** how trustworthy is the evidence?
- **Urgency:** how quickly must action occur?
- **Coverage:** did the detector see enough sources?

An out-of-catalog production admin role carries high severity even if provenance is unclear; triage quickly. A strange login with low confidence does not by itself prove an attacker.

### 26.2. Avoid Double Counting

One new IAM grant can emit:
- A cloud audit event.
- A SIEM normalized event.
- An IGA change event.
- An API gateway notification.

That may be **one change**, not four escalations. Deduplicate via native operation ID/source lineage.

## 27. Rule-Based Detection: Pseudocode

```text
detectPrivilegeAnomalies(identity, target, evaluationTime):
    lifecycle = trustedLifecycleState(identity, evaluationTime)
    desired = approvedEntitlements(identity, target, evaluationTime)
    observed = readTargetGrantGraph(identity, target)
    coverage = validateScanCoverage(target)

    if coverage != COMPLETE:
        openFinding("PRIVILEGE_VISIBILITY_GAP", target, coverage)
        doNotAssumeMissingGrantIsAbsent()
        return

    for grant in observed.grants:
        impact = classifyPermissionAndScope(grant)

        if lifecycle.isLeaverEffective and grant.allowsAccess:
            openFinding("POST_LEAVER_PRIVILEGE_PRESENT",
                        grant, impact)

        if lifecycle.isMoverEffective
           and grant.notAllowedBy(desired):
            openFinding("POST_MOVER_RESIDUAL_PRIVILEGE",
                        grant, impact)

        if grant.isPrivileged
           and not hasValidScopeMatchedApproval(grant):
            openFinding("UNAPPROVED_PRIVILEGE_GRANT",
                        grant, impact)

        if createsProhibitedEscalationPath(grant, observed.graph):
            openFinding("PRIVILEGE_ESCALATION_PATH",
                        grant, impact)

    for action in recentPrivilegedActionEvents(identity, target):
        if violatesTransactionSoD(action):
            openFinding("SOD_VIOLATION", action)
        if outsideApprovedPurposeOrWindow(action):
            openFinding("PRIVILEGED_USE_ANOMALY", action)
        if action.afterRevocationEffectiveAt:
            verifyWithTargetAndSessionEvidence(action)

    assignEvidenceConfidenceOwnerAndSLA()
```

**Pseudocode illustrates logic**, not a complete algorithm. Absence of approval could stem from connector failure; distinguish `APPROVAL_ABSENT` from `APPROVAL_SOURCE_UNKNOWN`. Never auto-delete production permissions when data is missing or dependencies are uninvestigated.

### 27.1. Evaluation Order

To prevent erroneously regranting permissions:
1. Authoritative lifecycle/incident restrictions.
2. Entitlements and policy/SoD.
3. Privilege graph and trust paths.
4. Contextual risk/behavior.
5. Decision/enforcement and verification.

**Do not use "normal behavior" to legitimize a permission forbidden by JML or policy**.

## 28. Alerts Must Describe Actionable Events

An alert stating only `admin anomaly detected` is insufficient.

A finding should include:

| Field | Purpose |
|---|---|
| `findingId` | Tracks triage and remediation |
| `anomalyType` | UNAPPROVED_GRANT, POST_LEAVER… |
| `severity` | Priority level |
| `confidence` | Reliability level |
| `identityId` | Canonical subject |
| `nativePrincipalRef` | Target principal |
| `permission/grantPath` | Anomalous permission path |
| `resourceScope` | Affected resources |
| `expectedState` | Approved policy/baseline |
| `observedState` | Observed grant/usage |
| `effectiveEvidence` | Readback/PDP/PEP observation |
| `sourceRefs` | Logs/snapshots/tickets |
| `correlationId` | Links events and cases |
| `firstSeen/lastSeen` | Detection window |
| `ownerTeam` | Who investigates and fixes |
| `status` | Open/Triaging/Contained/Verified… |
| `actionDeadline` | Risk-based SLA |
| `policyVersion` | Effective rule |
| `coverage` | Whether scope is complete |

### 28.1. JSON Finding Example

```json
{
  "findingId": "finding-priv-019",
  "anomalyType": "POST_MOVER_RESIDUAL_PRIVILEGE",
  "severity": "HIGH",
  "confidence": "HIGH",
  "canonicalIdentityId": "iam-user-1042",
  "targetAccountRef": "finance-saas/account-418",
  "resourceScope": "finance-saas/tenant-org-17",
  "permission": "payment.create",
  "expectedState": "REVOKED_AFTER_MOVER",
  "observedState": "DIRECT_GRANT_PRESENT",
  "effectiveEvidenceRef": "api-authz-event-510",
  "sourceRefs": [
    "hr-mover-event-118",
    "iam-revoke-request-119",
    "target-readback-120"
  ],
  "policyVersion": "jml-access-v7",
  "firstSeenAt": "2026-11-23T02:15:00Z",
  "ownerTeam": "finance-platform",
  "coverage": "COMPLETE_FOR_TARGET",
  "status": "OPEN"
}
```

**The example contains no secrets and does not assert intentional user violation**. The finding solely reflects technical evidence of residual privilege.

## 29. Triage: Do Not Treat Every Anomaly as a Confirmed Incident

When SOC/IAM receives an alert:

1. **Verify source and integrity:** Do native ID, timestamp, and source match?
2. **Determine scope:** principal, role, resource, environment, tenant.
3. **Check approvals and change windows:** Is there an approved ticket for the exact scope?
4. **Verify lifecycle:** Joiner/Mover/Leaver, decommission, on-call.
5. **Inspect permission paths:** direct/inherited/trust/JIT/credential.
6. **Assess usage:** Were there real actions? PEP Permit or committed transaction?
7. **Consult independent sources:** target readback, cloud audit, app logs.
8. **Assess business impact and blast radius**.
9. **Select containment** balancing urgency and operational impact.
10. **Record status:** Confirmed, Benign, Needs Investigation, Data Quality, etc.

### 29.1. Key Technical Questions

- Did the grant just appear, or was it newly discovered by a scan?
- Is the principal still ACTIVE?
- Does it have permission to **modify IAM policies** to restore itself after revocation?
- Are there derived tokens/sessions/credentials?
- Beyond direct permissions, are there other paths?
- Does the app have endpoints bypassing the PEP?
- Is a valid emergency workflow active?
- Is a service account using the same principal?

### 29.2. Do Not Auto-Close Alerts Merely Because Current State Looks Normal

A recently removed role does not mean no wrongful actions occurred earlier. Check **the timeline of privileged usage, transactions, and related artifacts** before closing.

## 30. Calibrating Severity by Impact and Evidence

A reference matrix:

| Scenario | Severity Likely High When | Response |
|---|---|---|
| Unapproved admin grant | Production/root/cross-tenant | Urgent triage, restrict/contain |
| Post-Leaver Permit | Sensitive API or privileged account | Block access and investigate |
| Expired JIT | Still Permits privileged actions | Revoke/verify, inspect sessions |
| Self-approval | Financial transaction/IAM policy change | Block transaction, review SoD |
| Role miscreated in dev | Low impact, unused | Controlled remediation |
| Dormant admin login | Unclear if valid DR | Check runbook and owner |
| Audit logging disabled | Can cause loss of evidence | Restore monitoring, protect other sources |
| Unowned service admin key | Static secret + global scope | Assign owner, contain/rotate |

**Severity levels are internal policy based on threat models**, not legal mandates or universal truths across all systems.

### 30.1. Confidence Must Not Be Used to Dismiss Critical Findings

A production admin grant with high severity and MEDIUM confidence should open a priority investigation to verify additional evidence. Do not conclude benign solely due to lack of API usage.

## 31. Containment and Remediation: Separating Stopping Impact from Fixing Root Cause

**Containment:** reduces ongoing impact capability.
- Temporarily suspend account/key or session.
- Revoke JIT grant or restrict trust.
- Block an action at the PEP.
- Restrict network/tenant scope with controls.
- Protect audits/backups if signs of tampering appear.

**Remediation:** brings the system back to proper policy state.
- Remove out-of-band direct grants.
- Fix role mappings/approval workflows.
- Narrow IAM policies and federation trusts.
- Transfer owners and rotate credentials.
- Sync target permissions via IaC/SCIM.
- Fix provisioning race conditions.
- Add preventive SoD or permission boundaries.

### 31.1. Caution with Production Services

Do not automatically delete a service principal or admin key serving production merely because inventory lacks an owner, unless incident policy mandates immediate containment. Identify dependencies and recovery paths, yet **do not delay indefinitely** for exposed credentials or severe active exploits.

### 31.2. Revoke Is Insufficient if the Principal Has Multiple Permission Paths

After deleting role A:
- Group B may still grant the same permission.
- Old tokens remain valid.
- Resource policies may grant access.
- Assume-role trusts remain intact.
- Other local/DB admin accounts remain active.

Reconcile **effective access across all critical paths**.

## 32. Verifying Revocation and Avoiding Residual Access

Lifecycle remediation is complete when:
1. Unjustified permissions are identified.
2. Revoke/disable commands execute on required targets.
3. Target readback confirms grants/status.
4. Related tokens/sessions/secrets are handled per platform capabilities.
5. API/PEP no longer Permits forbidden actions in necessary safe tests.
6. Reconciliation sees no remaining excess permission paths.
7. Audit and owner confirm the outcome.
8. If data is still missing, maintain `PARTIAL/UNKNOWN` rather than "Closed Verified."

### 32.1. Outcome Granularity

| Status | What Can Be Asserted |
|---|---|
| `REVOKE_REQUESTED` | Request has been sent |
| `REVOKE_APPLIED` | Target reported state changed |
| `VERIFIED_REVOKED` | Necessary evidence obtained showing access blocked |
| `PARTIAL/UNKNOWN` | Insufficient evidence or residual paths remain |

An API returning `202 Accepted` does not prove revocation completed. Targets can be eventually consistent or have lagging token caches.

### 32.2. Never Perform Destructive Tests to Prove Deny

Use:
- Policy simulators.
- Dry-run endpoints.
- Non-sensitive approved test resources.
- Revoke readbacks.
- Audits of safe Deny requests.

**Never delete users, data, or production resources just to test permissions**.

## 33. Relationship with Risk-Based Access

A privilege anomaly can serve as a **risk signal**, yet not every anomaly is merely a "point addition."

| Case | Proper Handling |
|---|---|
| Login from new network in admin session | Risk signal for adaptive controls |
| Privileged action outside window | Triage/step-up/restrict per policy |
| User lacks entitlement | Hard Deny |
| Effective Leaver | Hard Deny/deprovision |
| JIT expired | Revoke/deny per state |
| Self-approval violating SoD | Hard Deny |
| Credential confirmed exposed | Contain/revoke per incident workflow |
| Missing logs from a target | Data quality finding, do not treat as "low risk" |

**Low risk never grants permissions.** High risk does not automatically prove an attacker; however, mandatory constraints like SoD and Leaver must not wait on a risk score.

### 33.1. Adaptive Authentication Does Not Replace Dynamic Authorization

Step-up MFA establishes stronger assurance, yet APIs must still authorize actions/resources, tenants, and latest lifecycle state afterward.

## 34. Tokens, Sessions, and Stale Authorization Context

A grant may be revoked yet:
- Old JWT access tokens still carry the role claim.
- Session cookies remain valid.
- Cloud STS sessions have not expired.
- Apps cache permissions for long intervals.
- PEPs do not check revocation state.
- Database connections retain active roles.

Therefore, detectors need to:
- Know token/session issuance and expiry.
- Know whether resource servers use introspection or offline validation.
- Know revocation and invalidation capabilities.
- Log `POST_REVOKE_PRIVILEGED_PERMIT` events with appropriate confidence.
- Evaluate cache TTL and session permissions at action time.

### 34.1. "Logout" Does Not Always Revoke Every Token

SSO logout may terminate browser sessions without immediately invalidating self-contained API tokens. Never rely on a single IdP session log to declare effective admin access terminated.

### 34.2. Newer State Changes Must Override Older Snapshots

An access review selecting KEEP from last month's snapshot must not let the provisioner restore a role removed due to a subsequent Leaver or incident. Enforce versioning, policy revalidation, and stale-regrant guardrails.

## 35. Governing Special Privilege Exceptions

Some elevated rights are legitimately needed for bounded intervals:
- Data migrations.
- Production restores.
- Security incident responses.
- Infrastructure upgrades.
- Disaster recovery.
- Fixing IAM/IdP failures.

Exceptions require:
- Purpose and scope.
- Owner and independent approver if policy requires.
- Start/end times.
- Resource/tenant.
- Credential or JIT plan.
- Monitoring/recording.
- Compensating controls.
- Review and revocation evidence.

### 35.1. Do Not "Disable Rules" Indefinitely

An allowlist for a break-glass account must not cause its admin actions to **never appear in SIEM**. Valid exceptions can reduce false positives for approved privilege types, yet must continue monitoring:
- Usage outside approved time/scope.
- SoD violations.
- Grant escalations.
- Post-expiry tokens.
- Audit configuration changes.

## 36. False Alerts: False Positives and False Negatives

| Cause | False Positive Example | False Negative Example |
|---|---|---|
| Outdated baseline | Valid Mover flagged as anomalous role | Months-long privilege creep becomes "normal" |
| Missing approval mapping | Grant under approved change flagged unapproved | Fake ticket accepted as approval |
| Event ordering | Revoke arrives before grant in SIEM due to delay | Dropped revoke event masks residual rights |
| Shared identity | Bot using token blamed on creator | Executing workload goes unseen |
| Cloud trust | Valid DR assume-role triggers alert | Broad trust considered normal |
| Telemetry gap | Missing PEP logs flagged as misuse | Privileged actions go unlogged |
| Peer group bias | New on-call user acts unusually | Entire peer group is overprivileged |
| JIT cache | Old session flagged active despite being blocked | Old token Permits on another API |
| Device/IP | Corporate VPN triggers anomaly | Attacker uses known egress |

### 36.1. Feedback Loop

When analysts confirm legitimate/false positives:
- Record evidence, reviewer, and reason.
- Update baselines or detector mappings where reasonable.
- Never remove a principal entirely from all monitoring.
- Use holdout/test sets to evaluate modified rules.
- Verify dangerous cases are not missed after tuning.

**Do not treat every closed alert as "safe ground truth"**; some cases are closed due to missing data, timeout, or inability to verify.

## 37. Quality Gates for Detectors

A detector should monitor:
- Source freshness.
- Event completeness.
- Tenant/project/app coverage.
- Identity mapping confidence.
- Privilege catalog coverage.
- Approval source availability.
- Rule/policy versions.
- Late-arriving event rates.
- Duplicate/out-of-order rates.
- Target readback success.
- Case triage quality.

### 37.1. UNKNOWN Differs from ABSENT

If a target connector fails:
- `UNKNOWN`: unknown whether an admin grant currently exists.
- `ABSENT`: trusted readback confirmed absence.
- `PRESENT`: grant or permission path exists.
- `CONFLICTING`: sources report conflicting information.

Never turn `UNKNOWN` into `ABSENT` just to make dashboards look good.

### 37.2. Halt Auto-Remediation When Sources Are Untrustworthy

A compromised connector could falsely report a grant absent to trigger deleting critical accounts, or report "revoked" when it was not. Require source authentication, versioning, and risk-based **cross-checks** for high-impact changes.

## 38. Anomaly Signals in Cloud IAM

Key groups to monitor:
- New role bindings in production accounts/projects.
- Organization policy modifications.
- New trust policies for external principals.
- Access keys created for privileged service identities.
- Assume-role from principals outside baseline.
- Modified permission boundaries.
- Resource policies opened to public/cross-account.
- Ownerless admin roles.
- Managed identities assigned sensitive out-of-scope roles.
- Cloud audit services disabled or log retention reduced.

### 38.1. Privilege via Resource Policies

A principal lacking a direct IAM admin role can still access resources via **resource-based policies** or assume-role trusts. Detectors must inspect both principal policies and resource/trust policies within authorized scope.

### 38.2. Do Not Automatically Assume Every Cloud Event Is Bad

An approved Infrastructure-as-Code deployment can modify hundreds of role bindings. Distinguish planned changes, actor/pipeline identity, scope, and drift against desired state.

## 39. Signals in Kubernetes and Databases

### 39.1. Kubernetes

- ServiceAccount receiving admin ClusterRoleBindings.
- RoleBinding crossing namespaces out of scope.
- Subjects with `impersonate`, `bind`, or `escalate` verbs under Kubernetes policy.
- ServiceAccount tokens used from unfamiliar deployments.
- Modified admission/RBAC policies.
- Dev workloads granted access to production clusters.

**Do not look only for `cluster-admin`**. Verbs or permissions to create/edit workloads can create escalation paths depending on configuration.

### 39.2. Databases

- Users granted superuser/DBA.
- Application accounts receiving DDL/GRANT OPTION.
- Stored procedures or role ownership escalating permissions.
- Privileged connections from off-purpose jobs.
- Permissions lingering after application decommissioning.
- Sensitive DDL outside change windows.

DB audits can differ greatly from cloud IAM. Normalize **principal, database instance, schema, action, connection, result**, and effective permissions at the target.

## 40. Scenario Pattern 1 — Mover Retains Maker Permission After Role Transfer

Binh is a Finance Maker employee transferring to Reviewer at HR effectiveAt 09:00.

| Time | Event |
|---|---|
| 09:00 | HR Mover effective |
| 09:01 | IAM sends Maker revoke |
| 09:03 | IdP group removed |
| 09:04 | SaaS direct Maker role still PRESENT |
| 09:08 | Binh calls `payment.create` |
| 09:08 | API returns Permit |
| 09:09 | Transaction commits |
| 09:12 | Detector opens `POST_MOVER_RESIDUAL_PRIVILEGE` |
| 09:14 | Target grant removed |
| 09:17 | API action returns Deny after handling token/session |
| 09:18 | Finding moves to VERIFIED_RESOLVED |

### Analysis

- IdP group removal was insufficient because a direct grant existed.
- Successful MFA does not validate Maker permissions.
- Check whether the actual business transaction committed.
- Explain the overlapping window and approval for the new role.
- Do not delete history after the grant is revoked.

**Lesson:** Monitoring must connect JML effective times to **target grants and effective authorization**, not just HR/IdP snapshots.

## 41. Scenario Pattern 2 — Service Principal Granted Admin Outside IaC

Pipeline `report-deploy-prod` only needs to deploy the Reporting API, yet the cloud target exhibits a direct `tenant.admin` grant outside the IaC repository.

### Evidence

| Source | Outcome |
|---|---|
| Service catalog | Workload `report-deploy-prod` |
| Purpose | Deploy one service |
| IaC | Narrow deploy role only |
| Cloud IAM | Direct admin grant |
| Approval | No valid grant request found in sources with sufficient coverage |
| CI | Token recently fetched from protected environment |
| Usage | No admin actions observed in current telemetry |

### Actions

1. Verify native principal ID and grant.
2. Check permissions to create credentials or edit IAM policies.
3. Identify the actor that created the direct grant and when.
4. Assess risk and apply containment.
5. Remove excess rights following appropriate approval/incident flows.
6. Check all tokens/trusts/secrets and target readback.
7. Add detective/preventive guardrails against out-of-IaC direct grants.

**Lesson:** Not having used an admin permission does not make the grant valid; this is a **configuration anomaly**.

## 42. Scenario Pattern 3 — JIT Expired Yet Session Still Permits

An admin activates a JIT role until 10:00. At 10:05, a production API still allows modifying policies.

Possibilities:
- Role has not been removed.
- Issued token remains valid.
- Gateway caches permissions.
- Resource policy opens another path.
- Session has not been terminated.

Workflow:
1. Verify JIT expiry and activation ID.
2. Target readback and role path analysis.
3. Check token/session validity and PEP.
4. Revoke effective paths appropriately, not just closing the PAM session.
5. Run safe negative tests/check audits.
6. Record `VERIFIED_REVOKED` only with sufficient evidence.

**Lesson:** Activation expiry does not prove effective privilege expiry.

## 43. Scenario Pattern 4 — SoD Bypassed Using a Bot

Binh creates a payment with a human account, yet the system uses robot `payment-bot` to self-approve.

| Component | Check |
|---|---|
| Human initiator | Binh |
| Maker | Binh |
| Executor | `payment-bot` |
| True approver | No independent checker |
| IAM scopes | Bot holds `payment.approve` |
| Risk | Transaction SoD bypass |

Cannot conclude compliance just because logs show "two different accounts." Bind trusted initiator and transaction ID, enforce maker-checker at the business PEP, and scope service automation privileges appropriately.

**Lesson:** Privilege anomalies are not only role conflicts on a single user, but also **delegation and cross-system transactions**.

## 44. Scenario Pattern 5 — Break-Glass Used Daily

An emergency admin account intended for IdP recovery is used by operations teams for routine configuration because it is easier than requesting JIT.

Signals:
- Frequent activations outside incidents.
- Lack of post-use reviews.
- Multi-day extended activity.
- Credentials not rotated after use.
- Sessions bypassing PAM during normal system availability.

Handling:
- Do not immediately delete necessary rescue paths.
- Analyze why normal workflows fail to meet operational needs.
- Migrate routine work to properly scoped roles/JIT.
- Tighten emergency credential management and dual control.
- Add alerts and review every usage.

**Lesson:** A permission may have been validly granted initially yet later used inconsistently with its purpose.

## 45. Scenario Pattern 6 — Privilege Escalation via Trust and CI/CD

Someone has permission to edit CI config in repository A. Workload federation trust allows any branch of repository A to exchange for a production cloud role. They modify the workflow on an experimental branch and request a token.

This is an indirect path:

```text
Repository write privilege
    -> CI workflow control
    -> OIDC token with trusted subject
    -> Cloud role assumption
    -> Production admin action
```

Detection requires:
- CI commit/workflow/job provenance.
- Issuer, subject, audience, and trust policies.
- Cloud token exchange and assumed principals.
- Cloud role permissions.
- Environment/release approvals.

Remediation: narrow trust conditions, enforce protected environments/approvals, separate workload identities, reduce permissions, and revoke sessions/credentials if needed.

**Lesson:** A CI role named "developer" can still yield high privilege via a **chain of trust**.

## 46. Scenario Pattern 7 — Leaver with Still-Valid Personal Token

An leaves the company at 18:00. The IdP disables the human account, yet a personal access token still calls a SaaS API at 18:20.

Possibilities:
- Target has not revoked PATs.
- SaaS tokens are independent of SSO sessions.
- A script still runs using An's PAT.
- Token was leaked.

Do not assert An personally performed the action based solely on `creator=An` in logs. Investigation requires:
- Token ID/fingerprint, principal binding.
- Workload consumers.
- Source IP/device/CI run.
- SaaS app logs and transaction outcomes.
- Credential revocation semantics.

**Lesson:** Offboarding must detect **effective access after Leaver**, while distinguishing humans from automation.

## 47. Scenario Pattern 8 — Detector Silent Due to Lost Logs

During an incident, SIEM receives no cloud IAM events from a project. The dashboard displays zero anomalous grants.

On inspection:
- Cloud connector had failed for 36 hours.
- No heartbeat existed.
- Scanner lacked permissions in the new project.
- A direct admin grant was created during that gap.

This is a **monitoring coverage anomaly** prior to being a privilege finding. Steps:
1. Record UNKNOWN/INCOMPLETE status.
2. Restore connector/permissions.
3. Backfill audits if the source retains them.
4. Rescan targets.
5. Reconcile grants against desired state.
6. Assess impact and any irreversible events.

**Lesson:** Zero alerts does not prove zero privilege anomalies.

## 48. Scenario Pattern 9 — Identity Reviewed KEEP Yet Permissions Were Revoked

Last month's recertification reviewer selected KEEP for an admin role. Later HR Leaver took effect and IAM revoked it. A delayed callback from the old review system requests re-granting the role.

Defenses:
- Check current lifecycle and policy versions.
- Do not treat KEEP as an automatic GRANT command.
- Guard against stale callbacks with generations/CAS.
- Log alert `STALE_PRIVILEGE_REGRANT_ATTEMPT`.
- Never re-enable accounts from stale desired states.

**Lesson:** Review decisions hold for their specific time and scope; they must not override newer HR states.

## 49. Scenario Pattern 10 — Permission to Alter Audit Logs

A service principal holds `audit.retention.update` despite its purpose being monitoring-only. It lowers retention and then makes a sensitive IAM change.

Detectors need:
- Policy change events and target config readback.
- Log export heartbeats.
- Role source and owner.
- Privileged actions before/after the change.
- Independent evidence if source audits were affected.
- Incident containment and retention policy restoration.

**Lesson:** Privilege monitoring must protect **monitoring capability itself**, not only business data permissions.

## 50. Finding Handling Workflow from Detection to Closure

```mermaid
flowchart TD
    A[Privileged grant/use observed] --> B[Normalize + correlate]
    B --> C[Compare approved policy + target]
    C --> D{Anomaly or visibility gap?}
    D -- No --> E[Audit baseline state]
    D -- Yes --> F[Finding with scope + evidence]
    F --> G[Triage source, actor, approval, impact]
    G --> H{Confirmed risk?}
    H -- No, legitimate --> I[Document + tune detector]
    H -- Data missing --> J[UNKNOWN + restore visibility]
    H -- Yes --> K[Contain by risk]
    K --> L[Revoke / adjust / fix policy]
    L --> M[Readback + effective verification]
    M --> N{All mandatory paths safe?}
    N -- Yes --> O[VERIFIED_RESOLVED + audit]
    N -- No --> P[PARTIAL / FAILED + escalate]
    P --> L
    J --> G
```

### 50.1. Finding Statuses

- `OPEN`: newly detected.
- `TRIAGING`: verifying evidence.
- `CONFIRMED`: anomaly confirmed as a policy issue.
- `BENIGN_APPROVED`: valid basis exists.
- `CONTAINED`: ongoing impact capability reduced.
- `REMEDIATION_IN_PROGRESS`: fixing in progress.
- `PENDING_VERIFICATION`: insufficient readback yet.
- `PARTIAL/UNKNOWN`: remaining permission paths or missing info.
- `VERIFIED_RESOLVED`: verified compliant against criteria.
- `EXCEPTION_ACTIVE`: approved time-bound deviation.

**Do not equate `CONTAINED` with `VERIFIED_RESOLVED`**, because temporary containment can expire or indirect paths may persist.

## 51. Securing the Privilege Monitoring Pipeline

A monitoring system typically reads:
- Cloud/IdP/DB entitlements.
- Target audit logs.
- Resource classifications.
- HR lifecycle states.
- PAM activations.
- Service catalog.

These are sensitive sources. Require:
- Read-only connectors if the function is discovery-only.
- Separation of detector and remediation executor.
- Explicit approvals/policies for revocation execution rights.
- Encryption in transit and at rest.
- Authenticity verification of source events.
- Auditing all changes to detector rules/allowlists.
- Restricting exports of the privileged identity graph.
- Never logging raw tokens/passwords/API keys/SSH private keys to SIEM.
- Protecting connector secrets in a vault.
- Monitoring the scanning principals themselves.

### 51.1. Detectors Must Not Hold Unconditional Global Admin

Needing to list every grant does not mean every connector needs rights to edit IAM policies. Grant read-only access, partition by tenant/project where possible, and use a separate controlled executor for remediation.

### 51.2. Defending Against Spoofed Events

Never trust unauthenticated webhooks, client-controlled headers, or unverified ticket IDs. If an attacker can forge `USER_PRIVILEGED` events, they can trigger DoS by auto-disabling legitimate users.

## 52. Privacy, Data Minimization, and Retention

Privilege monitoring may contain:
- Identities and account IDs.
- HR JML effective dates.
- Application behaviors.
- IP/device metadata.
- Resource/data classifications.
- Business transaction IDs.
- Privileged command logs.

Requirements:
- Collect strictly for security and audit purposes.
- Collect only fields required for evaluation.
- Enforce need-to-know read permissions.
- Maintain cross-tenant separation.
- Avoid raw secrets, tokens, and unnecessary PII payloads.
- Follow approved retention schedules for raw logs, findings, and evidence.
- Apply legal/preservation holds via valid workflows.
- Monitor exports/queries of sensitive data.

### 52.1. Evidence vs Raw Payload

A finding only needs `roleId`, `resourceRef`, `actorId`, timestamp, and proof link; it does not need copying an entire HR dossier or payment payload.

### 52.2. Retention Is Not Infinite

Retain evidence long enough for investigations and audits per applicable requirements; do not keep all session transcripts, IPs, and object payloads forever "just in case." Actual durations follow Legal/Privacy/GRC, with no universal number across all organizations.

## 53. KPIs and SLOs for Privilege Anomaly Monitoring

| Metric | Meaning |
|---|---|
| **Privileged identities discovered** | Coverage of principals with sensitive rights |
| **Target privilege scan coverage** | Successfully scanned tenants/projects/apps |
| **Unmanaged privileged grants** | Rights lacking approval/IaC source |
| **Post-Mover residual privileges** | Old permissions remaining after role change |
| **Post-Leaver effective access** | Usable permissions remaining after offboarding |
| **Unverified JIT revocations** | Expired privileged access lacking verification |
| **Privilege escalation paths** | Newly emerging paths to sensitive roles |
| **Cross-tenant/cross-env privilege drift** | Rights outside trust/scope |
| **Privileged SoD conflicts** | Role or transaction conflicts |
| **Time to detect (MTTD)** | From event to finding |
| **Time to contain** | From finding to risk reduction |
| **Time to verified revoke** | From removal decision to evidence |
| **False positive rate** | Legitimate activity flagged erroneously |
| **High-risk false negatives** | Missed cases confirmed via investigation |
| **Rule precision by category** | Quality per detector |
| **Evidence completeness** | Findings having source/policy/approval/PEP evidence |
| **Privileged action log coverage** | Share of critical APIs/actions logged |
| **Event ingestion lag** | Data latency between source and SIEM |
| **Orphan privileged service identities** | Ownerless principals |
| **Emergency-use post-review completion** | Ensuring break-glass post-reviews |
| **Unauthorized audit config changes** | Protecting the monitoring pipeline |

### 53.1. Do Not Optimize Alert Volume Alone

Cutting alerts by 90% by disabling detectors improves dashboards yet destroys coverage. Evaluate **true actionable findings, false positives, coverage, remediation success, and business impact** together.

### 53.2. Latency by Stage

Separate:
- Source event time → ingestion.
- Ingestion → detection.
- Detection → triage.
- Triage → containment.
- Remediation → verified safe.

If MTTD is low yet remediation drags on, dangerous permissions persist.

## 54. Privilege Anomaly Test Matrix

| Test Case | Expected Result |
|---|---|
| Admin grant with valid, in-scope ticket | Not flagged unapproved |
| Ticket exists but unapproved | Finding |
| Ticket approved for tenant A, grant in tenant B | Scope mismatch finding |
| Admin role via direct grant outside IaC | Finding |
| Admin role via nested group | Graph detects permission path |
| Role name lacks "admin" yet can edit IAM policy | Classified privileged |
| Service principal can read vault admin secret | Evaluated as indirect privilege |
| CI repo write leads to prod role assumption | Path analysis detects |
| Workload federation trust open to untrusted branch | Finding |
| Joiner before effective start already holds admin | Lifecycle anomaly |
| Mover retains old direct grant | POST_MOVER_RESIDUAL_PRIVILEGE |
| Mover old role revoked, old token still Permits | Effective residual finding |
| Leaver account enabled | POST_LEAVER_PRIVILEGE |
| Leaver PAT calls SaaS API | Investigate principal/token/usage |
| Service principal created by Leaver still serves workload | Transfer owner, do not auto-delete |
| Role revoked yet another group grants same permission | Do not mark fully resolved |
| JIT expired and PAM session closed | Check target/tokens before VERIFIED |
| Break-glass with valid incident and review | Recognize approved exception |
| Break-glass used daily without incident | Misuse finding |
| Privileged action in change window on different target | Scope anomaly |
| Privileged action Allowed yet transaction failed | Do not report business commit |
| API privileged action Permits after revoke | Residual access finding |
| SoD maker-checker same human | Deny/finding |
| Human maker, bot checker controlled by same person | Detect delegation SoD when evidenced |
| One source missing events while SIEM shows zero alerts | Coverage UNKNOWN |
| Duplicate events from multiple connectors | Dedup to one change |
| Two distinct grants at the same timestamp | Do not erroneously dedup |
| Delayed Mover event arrives after Leaver | Do not regrant |
| Access review KEEP from stale snapshot | Do not automatically restore role |
| Same identity displayName in different tenants | Do not merge principals |
| ServiceAccount deleted/recreated with same name | Distinguish UID/generation |
| Cloud target scan lacks permission on one project | PARTIAL, not ABSENT |
| Admin role assigned in staging | Evaluate scope, not CRITICAL by default |
| Tenant-wide read on sensitive data | Evaluate blast radius |
| Personal token used for automation | Credential/owner finding |
| Policy rule disabled without change | Audit/control anomaly |
| Log retention reduced | Privileged policy change alert |
| SIEM connector health down | Visibility finding |
| Threat intel flags suspicious IP | Not by itself privilege misuse |
| PAM role self-approved violating policy | SoD/approval finding |
| Actor modifies IAM policy to elevate self | Escalation path finding |
| Cloud principal credential exposed | Containment/revoke workflow |
| Revoke API returns 202 | Pending verification |
| Revoked yet token still Permits | Not VERIFIED_REVOKED |
| No usage for 180 days | Dormancy review, do not auto-delete |
| Backup/DR admin used only quarterly | Check runbook before concluding anomaly |
| Negative test requires destructive action | Use simulation/safe test resource |
| Alert lacks owner/approval source | Escalate data quality, do not auto-close |
| Finding marked benign without evidence | Reject auto-suppression |
| Detector itself holds global admin write rights | Violates separation/read-only principle |
| Client sends forged `role=admin` header | Never trust user-controlled context |
| Reviewer requests permanent exception | Block/require expiry and approval |
| Risk LOW yet user lacks entitlement | Deny |
| Compliant device yet effective Leaver | Deny |
| Permission removed at IdP yet SaaS direct grant stays | Detector catches drift |
| Source role assignment has unresolved permissions | UNKNOWN, do not conclude non-privileged |

The test suite must prove **grant mapping, permission effectiveness, actor lineage, approval sources, JML events, coverage, and target handling outcomes**; not merely counting roles named "Admin."

## 55. Design and Operations Checklist

1. Have **privileged actions/resources** been defined by capability and impact, not role names alone?
2. Is there a complete inventory of **human/service identities**, native principals, and trust scopes?
3. Are **desired, assigned, effective, activated, and used privileges** separated?
4. Are authoritative HR/JML and service catalog sources present?
5. Is readback implemented across IdP, SaaS, cloud, Kubernetes, DB, OS, and PAM in governance scope?
6. Are **direct/inherited/group/resource/trust/JIT permissions** computed?
7. Are grants outside approval/IaC and role scopes exceeding baseline detected?
8. Is approval **not found** distinguished from approval connector **unavailable**?
9. Does every privileged grant have source, ticket/approval, owner, and expiry?
10. Is privilege creep after Mover or role changes detected?
11. Is post-Leaver access/tokens/sessions detected?
12. Are self-grants, permission boundary/trust policy edits, and escalation paths detected?
13. Is SoD checked across roles, sessions, transactions, and automation delegation?
14. Does break-glass enforce incident ties, bounded scope, credential rotation, and post-review?
15. Are JIT TTL and target revocation verified?
16. Do service identities have clear owners and purposes without unauthorized shared admin keys?
17. Are both event-driven alerts **and** scheduled reconciliation running?
18. Does identity correlation use immutable IDs and security boundaries?
19. Are policy versions, effective times, resource scopes, and action outcomes evidenced?
20. Are missing, stale, or out-of-order source telemetry detected?
21. Do unauthorized changes to audit logging/retention/security policies trigger alerts?
22. Are detector connectors read-only with least privilege?
23. Do remediation actions use workflows, approvals, and stale-regrant prevention?
24. Does triage assess confidence, impact, blast radius, dependencies, and business context?
25. Are containment, remediation, readback, and verified closure separated?
26. Are alternative token/session/trust paths handled after role revocation?
27. Are false positives from on-call, DR, migrations, and valid admin windows mitigated?
28. Are exceptions governed by scope, time limits, and independent reviewers?
29. Are all privileged access events audited without logging unnecessary raw secrets/PII?
30. Do KPIs measure coverage, latency, SoD, residual rights, false positives, and verified revokes?
31. Are safe negative tests or policy simulations run for sensitive privileges?
32. Can any finding be explained as: **"Who has what permission path, why is it invalid, what did they do, what residual risk remains, and who verified the fix?"**

## 56. Self-Check Questions

**Question 1.** Does a privilege anomaly mean the account was definitely hacked?

**Answer:** No. An anomaly is a state or behavior deviating from baseline or policy and requires verification. It could be provisioning bugs, valid incidents, manual grants, Movers, or attackers. Conclusions must rest on evidence.

**Question 2.** If a user lacks a direct admin role, do they definitely lack admin privilege?

**Answer:** No. They may obtain rights via groups, nested roles, trust, impersonation, JIT, resource policies, or editing CI workflows. **Effective permission paths** must be analyzed.

**Question 3.** Desired state says the role was revoked. Can we report the system is safe?

**Answer:** No. Compare against observed target grants, tokens/sessions, and effective API authorization. Desired is the target goal, not proof of completion.

**Question 4.** Why is post-Mover privilege usage easily missed?

**Answer:** Because the IdP group was removed while the target holds another direct grant/role or an old token. Monitoring must connect HR effectiveAt, provisioning, target readback, and PEP actions.

**Question 5.** Does a LOW risk score allow a Leaver user to keep using an old admin role?

**Answer:** No. Leaver status and entitlement/SoD are authoritative constraints; never use risk scores to reinstate expired rights.

**Question 6.** Is an off-hours admin login enough to conclude misuse?

**Answer:** Not automatically. It could be valid on-call/incident/change window work. Inspect tickets, actors, resources/actions, sessions, and business outcomes.

**Question 7.** Does an expired JIT grant mean all privileged tokens expire immediately?

**Answer:** Not necessarily. Tokens/sessions/caches and direct assignments have independent lifecycles; verify effective access at the target.

**Question 8.** Does a bot approving a payment created by Binh automatically satisfy SoD because its principal differs from Binh?

**Answer:** No. Inspect the human initiator and independent approval at the transaction level; separate usernames are insufficient.

**Question 9.** A service principal was granted tenant admin yet never used it. Is a finding needed?

**Answer:** Very likely yes. This is a **configuration anomaly** that increases blast radius if credentials leak. Do not wait for usage to address it.

**Question 10.** Why must detectors also monitor audit configuration changes?

**Answer:** Because permissions to edit/delete logs can hide privileged behavior. Monitoring must protect the evidence source itself and detect telemetry loss.

**Question 11.** Should all privileged accounts absent from CMDB be auto-deleted?

**Answer:** No. An account may serve production/DR while missing from the registry. Create a finding, triage owner/dependencies, contain per risk, and decommission with verification.

**Question 12.** A grant is first discovered by a scan today. Was it definitely created today?

**Answer:** No. `firstSeenAt` is when the detector saw it; `createdAt` must come from trusted native events/history. If absent, keep UNKNOWN rather than fabricating timelines.

**Question 13.** Once a PAM session closes, can the role be marked revoked?

**Answer:** No. Check target roles/grants, tokens, and other direct/inherited paths. Closing a session does not end all permissions.

**Question 14.** Should a target's `UNKNOWN` state be treated as no permission existing?

**Answer:** No. Unknown reflects missing data/coverage. Fix the connector and perform readback, avoiding false assurances of safety.

**Question 15.** Why are policy version and approval scope needed in a finding?

**Answer:** To prove whether the permission was allowed at that moment, whether approval covered the exact principal/action/resource/TTL, and to avoid misinterpreting history using current policy.

**Question 16.** When can a finding be closed as VERIFIED_RESOLVED?

**Answer:** When remediated per policy, read back at the target, and verified that critical permission paths no longer permit forbidden actions, with audit and owner. If tokens/sessions remain or the target is unreadable, keep PARTIAL/UNKNOWN.

**Question 17.** Why does a low alert count not automatically mean good monitoring?

**Answer:** Detectors may lack coverage, sources may be down, or rules disabled. Measure completeness, false negatives, triage quality, and time to verified remediation.

**Question 18.** Can ML-based anomaly detection alone replace entitlement reviews?

**Answer:** No. Frequent behavior is not automatically valid. **Normative policy baselines**, JML, approvals, SoD, privilege graphs, and target reconciliation are needed alongside behavioral analytics.

## Conclusion

**Privilege anomaly in Identity monitoring is the capability to identify and remediate privileged permissions or behaviors inconsistent with current duties, policies, timing, and actual scope.** Systems must distinguish **desired, assigned/observed, effective, activated, and used privileges**, while seeing **direct grants, group inheritance, trust, delegation, PAM/JIT, resource policies, and service identities** rather than simply counting "Admin" roles. Across **Joiner–Mover–Leaver**, monitor initial misprovisioning, post-Mover residual rights, post-Leaver access, and stale callbacks; across **RBAC/ABAC/PBAC, SoD, IdP/SSO, SCIM, APIs, and cloud**, connect PDP/PEP decisions to actual actions and business outcomes. Deterministic rules, graph analysis, behavioral baselines, event correlation, and scheduled reconciliation reinforce each other; zero alerts does not mean zero risk when telemetry is missing. Full operational workflows must **triage, assess impact, contain, remediate, read back, and verify effective revocation**, while safeguarding audits, credentials, and privacy. Success is not "alert sent" or "revoke requested," but **proof that invalid permissions were addressed, residual paths blocked, and root causes of recurrence mitigated**.

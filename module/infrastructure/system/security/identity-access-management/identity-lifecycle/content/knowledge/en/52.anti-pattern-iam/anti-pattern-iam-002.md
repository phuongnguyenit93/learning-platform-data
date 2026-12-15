# Permanent Access: An Anti-Pattern in IAM Identity Lifecycle Management

## 1. What Is Permanent Access?

In Identity and Access Management (IAM), **permanent access** (*indefinite entitlement*, sometimes called *standing access*) is a state in which an identity is granted permissions and can continue using them indefinitely, **without an end condition, an effective review mechanism, or a reliable revocation trigger**. The permission may be membership in a group, an administrative role, a resource permission, an API key, data access, production login access, or transaction approval authority.

In the **IAM Anti-Patterns** chapter, the issue to identify is not merely a blank `expires_at` field. The anti-pattern occurs when **an entitlement's lifetime is no longer tied to business need, employment status, and risk level**. A permission granted for two hours to resolve an incident that remains valid a year later is a classic example.

Not all standing access is wrong. An active employee performing their role may need daily read access to internal documentation for as long as they hold that role. Baseline permissions can persist across a *role lifecycle*, provided they are governed, reviewed, and revoked when the role or employment status changes. Conversely, production privileges, sensitive data export capabilities, or security configuration permissions typically require **time bounds and Just-in-Time (JIT) activation**.

Lesson objectives:

- Distinguish controlled baseline access from indefinite access granted beyond actual need.
- Analyze how *residual access* accumulates across Joiner–Mover–Leaver (JML).
- Design time-bound grants, periodic reviews, and event-driven revocation.
- Connect IdP, SSO, SCIM, RBAC/ABAC, PAM/PIM, auditing, and service identity governance.
- Build processes to detect, remediate residual access, and verify effective revocation at target systems.

## 2. Identifying the Anti-Pattern Through a Scenario

Suppose Minh is an operations engineer. In February, Minh is granted the `production-admin` role to resolve an overnight incident. The ticket is approved, but specifies no expiration. The system simply executes an **add user to IdP group** action; after the incident, there is no step to remove the group.

- **Joiner:** Minh receives standard engineer permissions granted via a role group.
- **Emergency request:** Minh is added to a privileged group, enabling deletion of data or modification of production services.
- **Mover:** Three months later, Minh transfers to a feature development team. The old role remains because the department-change workflow only adds new groups.
- **Leaver:** When Minh leaves the company, the IdP account may be locked, but personal API keys, local roles, or active sessions at target applications may not be revoked.

By the time it is discovered, the original emergency permission has become a **residual privilege**. Malicious intent is not required for risk to materialize: a stolen token, human error, compromised device, or the mis-provisioned user themselves can cause an incident.

Example of an under-specified grant ledger entry:

```text
2026-02-15 request=INC-482
subject=minh.nguyen
entitlement=production-admin
action=GRANT
approver=team-lead
expires_at=NULL
review_due=NULL
```

Version with time and purpose constraints:

```text
2026-02-15T21:00:00Z request=INC-482
subject=minh.nguyen
entitlement=production-admin
action=ACTIVATE
reason="Incident remediation INC-482"
approved_by=production-owner
activated_at=2026-02-15T21:00:00Z
expires_at=2026-02-15T23:00:00Z
max_duration=PT2H
```

The example above illustrates sample data, not a mandatory log structure of any IAM product. **An `expires_at` line is useful only if the system actually enforces expiration and confirms that permissions at the target are no longer valid.**

## 3. Why Does Unrevoked Access Accumulate?

### 3.1. One-Way Access Request Workflows

Many organizations have an approval process for **granting** access, but no owner accountable for tracking **removal**. The ticket closes once `GRANT` succeeds; there is no end date, re-verification of need, or revocation evidence.

### 3.2. Roles Only Accumulate on Role Changes

When an employee switches teams, the system grants roles for the new position while keeping all old roles out of fear of disrupting work. After several role transitions, the individual holds a permission set far exceeding current duties—sometimes even creating Separation of Duties (SoD) conflicts, such as both creating and approving the same transaction.

### 3.3. Permissions Scattered Outside the IdP

An IdP usually centralizes identities and groups, yet applications may still hold:

- Local roles existing only in the application database.
- API keys, personal access tokens, SSH keys, or cloud access keys.
- Long-lived sessions or refresh tokens not invalidated after group changes.
- Permissions granted directly on folders, data stores, cloud resources, SaaS accounts, or deployment environments.
- Emergency accounts, secondary accounts, or service identities previously operated by an individual.

Removing a person from an IdP group does not automatically prove all target-system permissions are revoked. Sync mechanisms, sessions, and alternative login paths must be verified.

### 3.4. Missing Owners and Termination Signals

The original approver may have left the project; the new manager does not know why the entitlement exists. Without an owner, business justification, grant source, grant timestamp, or review deadline, it is impossible to evaluate whether the permission is still needed.

## 4. Security and Operational Impact

| Consequence | Underlying mechanism | Example |
|---|---|---|
| Violation of **least privilege** | Old permissions keep accumulating despite job changes | A reporting analyst still holds permission to drop the production database |
| Expanded blast radius on account compromise | Attackers inherit all existing entitlements | A stolen SSO session can invoke administrative functions |
| Residual access after Mover/Leaver | Lifecycle sync fails to cover apps, tokens, or local permissions | A former employee still uses a previously issued API key |
| Separation of Duties conflicts | Multiple roles retained across team transfers | One person can both submit and approve a disbursement request |
| Difficult auditing | Missing justification, owner, last used time, or revocation proof | Auditors cannot determine why an admin role still exists |
| Operational cost and complexity | Forgotten permissions cause uncontrolled entitlement sprawl | Hundreds of privileged roles with unclear accountability |

**Inactivity does not equal safety.** A permission unused for six months can still be exploited if the account or token leaks. Conversely, a frequently used account does not automatically need every privilege it holds.

## 5. Direct Connection to the Joiner–Mover–Leaver Lifecycle

A well-managed IAM system must bind each entitlement's lifespan to **the subject, job function, access conditions, and identity state**.

| Stage | Questions to answer | Required governance controls |
|---|---|---|
| **Joiner** | Has the person been verified? Which baseline roles fit the job title? | IdP creates individual identity; assign baseline roles by position; approve exceptions; record grant source |
| **Mover** | Which permissions from the old role are no longer valid? Any SoD conflicts introduced? | Revoke old roles triggered by change events; grant new roles; review secondary accounts, sessions, and direct grants |
| **Leaver** | Are any access paths still open after termination? | Disable IdP and target accounts; remove entitlements, revoke tokens/sessions/secrets; verify completion |
| **Continuous review** | Does this entitlement still have a valid owner, purpose, user, and timeframe? | Access certification, privilege creep detection, auto-expiry, overdue-exception alerts |

**Revocation triggers are not always identical:** some permissions end when a ticket closes, when a temporary grant expires, when a project ends, when a role changes, or when a contract terminates. The design must support multiple signals and take the **earliest** applicable end time per policy.

For example: a temporary permission expires on June 30, but the employee transfers departments on June 25. If the new role is not permitted that access, June 25 must trigger revocation rather than waiting until June 30.

## 6. Distinguishing Baseline, Time-Bound, and JIT Privileges

| Model | Appropriate scope | Validity period | Mandatory conditions |
|---|---|---|---|
| Role-based **baseline access** | Reading work docs, using daily core applications | Valid while the person remains in the role and policy permits | JML checks, periodic reviews, owner, revocation when no longer appropriate |
| **Time-bound entitlement** | Project participation, vendor support, temporary document access | Explicit start and end dates | Automatic expiration; extensions must be re-evaluated |
| **JIT privilege** | Production administration, IAM changes, sensitive secrets vault access | Activated on demand, short-lived | Strong authentication, justification, risk-based approval, session limits, audit |
| **Emergency/break-glass** | Incident recovery when normal IAM paths fail | Only under defined emergency conditions | Credential safeguarding, alerting, monitoring, post-incident review, revocation |
| **Workload identity** | Machine or service calling other systems | Follows workload lifecycle, not employee schedule | Owner, least privilege, short-lived/rotated credentials, revocation on workload retirement |

Standing privileges must be restricted especially for **high privileges**. Forcing every routine permission into per-use approval creates bottlenecks without commensurate control improvements. Apply policy based on resource sensitivity, action impact, and context trust.

### A Design Principle

Every entitlement should carry an explicit **grant basis**: "employee holds accounting role", "contractor assigned to project until date X", or "engineer granted incident Y access for 60 minutes." When the basis ceases to hold, the permission must be revoked or moved back to a state requiring re-approval.

## 7. Event-Driven and Time-Bound Grant Architecture

```mermaid
flowchart TD
    HR[HR / role and employment status source] --> EVENT[Joiner / Mover / Leaver events]
    EVENT --> GOV[IGA / request and access certification governance]
    REQ[Ticket / access request] --> GOV
    GOV --> POLICY[Policy: RBAC / ABAC / SoD / duration]
    POLICY --> GRANT[Grant baseline or activate JIT]
    GRANT --> IDP[IdP / SSO / groups and roles]
    GRANT --> PAM[PAM / PIM and short-lived credentials]
    IDP --> SCIM[Provisioning / SCIM when supported]
    SCIM --> APP[Target applications and resources]
    PAM --> APP
    TIMER[Expiry / review deadline / project end] --> REVOKE[Revocation and reconciliation]
    EVENT --> REVOKE
    GOV --> REVOKE
    REVOKE --> IDP
    REVOKE --> PAM
    REVOKE --> APP
    APP --> AUDIT[Audit / residual access detection]
    REVOKE --> AUDIT
    AUDIT --> GOV
```

In this flow:

1. **Authoritative sources for people and jobs** emit Joiner/Mover/Leaver events. Do not rely solely on users self-reporting changes.
2. **The access governance layer** determines who may hold an entitlement, which owner approves, which SoD rules apply, and when it expires.
3. **IdP and SSO** handle authentication and identity propagation. RBAC binds permissions to roles; ABAC evaluates attributes such as department, project, device trust, time, and context.
4. **SCIM or provisioning connectors** synchronize supported users and groups/roles to applications. SCIM alone does not guarantee invalidation of all tokens, sessions, or out-of-band grants.
5. **PAM/PIM or short-lived credential issuers** handle sensitive privileges; roles should remain *eligible* and be *activated* only when needed.
6. **The revocation enforcer** consumes expiry or JML events, reconciles target state, detects failures, and raises alerts. Logs at every point help prove *the permission ceased to be usable*, not merely that a revoke command was dispatched.

The target application is where the final **authorization decision is enforced**. If the application caches permissions too long or maintains independent sessions, removing a role in the IdP may not take effect immediately. Acceptable latency and invalidation mechanisms must be defined per system capability.

## 8. Designing a Revocable Access Grant Record

For sensitive entitlements, sufficient metadata should be captured:

| Field | Meaning |
|---|---|
| `subject_id` | Human or workload identity receiving the permission |
| `resource_id`, `entitlement_id` | Specific resource and permission |
| `grant_type` | Baseline, time-bound, JIT, or exception |
| `grant_basis`, `request_id` | Business basis and associated request |
| `owner_id`, `approved_by` | Accountable owner and approver |
| `valid_from`, `expires_at` | Allowed window when required by policy |
| `role_version` or JML attributes | Role context upon which the grant depends |
| `review_due_at` | Mandatory review deadline for continuing access |
| `status`, `revoked_at`, `target_verified_at` | Logical state, revocation time, and target verification time |

This is an **illustrative** data structure, not a mandatory schema of SCIM, an IdP, or a PAM product:

```yaml
accessGrant:
  subjectId: "user:minh.nguyen"
  resourceId: "cloud:production"
  entitlementId: "role:production-operator"
  type: "JIT"
  reason: "INC-482 - incident remediation"
  requestId: "INC-482"
  ownerId: "team:platform-operations"
  approvedBy: "user:production-owner"
  validFrom: "2026-02-15T21:00:00Z"
  expiresAt: "2026-02-15T23:00:00Z"
  maxDurationMinutes: 120
  status: "ACTIVE"
  revokeOn:
    - "EXPIRED"
    - "ROLE_CHANGED"
    - "IDENTITY_DISABLED"
    - "INCIDENT_CLOSED"
  evidence:
    activationId: "PAM-981"
    targetSystem: "production-cloud"
```

If an entitlement is role-based baseline access, `expiresAt` may be unset, yet **role/status change events and `reviewDueAt` schedules remain mandatory**. `reviewDueAt` is the deadline for *re-certification*, not necessarily when the access auto-expires; policy must define what happens when a review becomes overdue.

## 9. Revocation Mechanisms Must Truly Work

### 9.1. Time-to-Live Expiration

Systems must deny access after `expires_at`, rather than merely sending a reminder email. This can be implemented via short-lived tokens with expiration checks, a policy engine checking entitlement validity, or a scheduler automatically removing roles. When using a scheduler, latency, retries, and target-state confirmation must be handled.

Pseudocode authorization rule:

```text
function canAccess(subject, action, resource, context, now):
    if not subject.isActive:
        return DENY

    grants = resolveCurrentGrants(subject, resource)
    for grant in grants:
        if grant.status != ACTIVE:
            continue
        if grant.validFrom > now:
            continue
        if grant.expiresAt != null and now >= grant.expiresAt:
            continue
        if not grant.basisStillValid(subject.currentRole, context):
            continue
        if grant.permits(action, resource, context):
            return ALLOW
    return DENY
```

This example illustrates only entitlement validity checking. Real implementations also need deny-precedence policies, SoD enforcement, trusted attribute checks, nested permissions, session state, and error handling. When the validity of a **sensitive privilege** cannot be determined, the design should fail closed per defined policy while preserving a separately governed emergency path.

### 9.2. Event-Driven Revocation

Expiration dates **do not replace** Mover/Leaver processing. Systems must react when:

- An employee leaves or an identity is disabled.
- A role, department, project, or contract changes.
- A resource is decommissioned or a project closes.
- An emergency ticket closes ahead of schedule.
- An owner or access reviewer denies renewal.
- An SoD conflict, credential leak, or incident response action occurs.

Synchronization must be **idempotent** and reconcile when target APIs fail. Never treat emitting a `REVOKE_REQUESTED` event as sufficient proof; verify that the permission at the target is no longer active.

### 9.3. Revoking Sessions and Derived Credentials

Losing an entitlement does not always terminate access on **previously issued sessions**. For example, an application checks roles at login and copies permissions into a long-lived session, or issued tokens carry stale claims until expiration. Consider:

- Access token and refresh token lifetimes; revocation or invalidation capabilities.
- Permission re-evaluation on sensitive operations, or strict bounds on authorization cache TTLs.
- SSO sessions and application-local sessions; logout/back-channel logout mechanisms where supported.
- API keys, access keys, SSH keys, local accounts, and permissions attached directly to resources.
- Permissions gained via nested groups or inherited roles; removing one path may not suffice if another remains.

When cutting off production privileges, the organization must define an acceptable **effective revocation latency at the target**, measure actual latency, and address non-compliant resources.

## 10. Operational Workflow: From Request to Access Termination

### Step 1 — Verify Need and Scope

The requester selects the exact resource, action, privilege level, and justification. Cross-check against least-privilege entitlements and SoD policies; classify as baseline, time-bound project access, or JIT privilege. Do not grant admin roles by default just because a task is complex.

### Step 2 — Owner-Tied and Time-Bound Approval

The resource owner or an authority commensurate with the risk approves the request. For temporary access, the requester supplies a duration; the system enforces policy caps. Extensions require a fresh decision rather than indefinite auto-renewal merely because the user remains active.

### Step 3 — Provision Through Governed Channels

Record the grant in the access governance system; execute via IdP connector, SCIM, PIM/PAM, or application API. Avoid out-of-band grants followed only by spreadsheet updates. If manual execution is unavoidable, reconcile target-state evidence.

### Step 4 — Monitor, Auto-Expire, and Revoke Early

Run expiry-check jobs and JML event handlers. When a ticket closes, a role changes, or access is no longer needed, revoke immediately per policy even if `expires_at` has not arrived. Revoke associated tokens/sessions where supported, or apply compensating controls if not.

### Step 5 — Reconcile Outcomes and Conduct Periodic Reviews

Compare **desired state** (authorized access) against **actual state** (in IdP, apps, cloud, vaults). Detect direct grants and local permissions outside governed sources. Update tickets with revocation timestamps, verification results, remaining errors, and accountable owners.

```mermaid
sequenceDiagram
    participant U as User
    participant I as IAM/PIM
    participant A as Approver
    participant T as Target resource
    participant R as Revoker / Reconciler
    U->>I: Request privilege + reason + duration
    I->>A: Check policy and route approval
    A-->>I: Approve with time limit
    I->>T: Activate privilege
    T-->>I: Confirm grant active
    I-->>U: Access within approved window
    Note over I,R: Expiration or Mover/Leaver event
    R->>T: Revoke entitlement / related sessions
    T-->>R: Post-revocation state
    R->>R: Reconcile actual state and write audit
```

## 11. When to Use RBAC, ABAC, PAM/PIM, and SCIM?

These technologies address different pieces of the same problem:

| Component | Contribution against permanent access | Limitations |
|---|---|---|
| **RBAC** | Assigns entitlements by role, simplifying bulk grant/revocation on job change | Old roles linger if Mover fails to remove them; overly broad roles cause over-privilege |
| **ABAC** | Permits access only while attributes/context remain true, e.g., active project assignment | Depends on attribute accuracy and policy evaluation at access time |
| **IdP/SSO** | Centralizes authentication, enforces MFA, and provides account status signals | Does not inherently delete local roles, standalone tokens, or target sessions |
| **SCIM/provisioning** | Syncs supported users and entitlements to applications; propagates identity status changes | Entitlement/revocation coverage varies by application, connector, and implementation |
| **IGA/access certification** | Manages owners, justifications, certification campaigns, and revocation requests | Collecting approvals without enforcing target changes leaves permissions intact |
| **PAM/PIM/JIT** | Keeps privileges eligible, activating only with time bounds and auditing | Must block bypass paths outside PAM and ensure target privileges actually stop working |

An effective design usually combines multiple components. For instance, an IdP manages identities, RBAC provides baseline access, ABAC blocks access when a project ends, PIM grants admin for 60 minutes, IGA certifies roles quarterly, and connectors reconcile cloud/application state.

## 12. Permanent Access in Service Accounts and Emergency Access

### 12.1. Service Identities (*Non-Human Identities*)

A workload may require continuous API calling permissions and therefore cannot be handled like an employee's 60-minute login shift. However, **long-lived workloads do not imply uncontrolled credentials or privileges**. Organizations should:

- Assign business and technical owners, environment, workload, purpose, permission scope, and review schedules.
- Grant least privilege per workload; avoid sharing one broad principal across multiple environments unnecessarily.
- Prefer workload identity federation, managed identities, short-lived tokens/certificates, or automated rotation instead of multi-year static access keys.
- Review upon owner transfer, architecture changes, service retirement, or integration updates.
- Revoke old tokens, secrets, and permissions after migration; verify dependencies to avoid production outages.
- Detect dormant non-human principals, unrotated static secrets, ownerless privileged roles, and service accounts used for interactive login.

**Token expiration** and **entitlement expiration** are two separate layers. Even if a 15-minute token expires on schedule, a workload can mint new tokens indefinitely if its underlying role is never reviewed or revoked. Both **credential issuance authority** and **resource access permissions** must be governed.

### 12.2. Emergency Access (*Break-Glass*)

Some environments require administrative capability outside routine IdP/SSO paths to recover from outages. Do not delete recovery capabilities solely to eliminate "permanent access." Instead, separate break-glass accounts from daily access, safeguard credentials, alert on usage, record user attribution, conduct post-incident reviews, and test operability periodically.

If a platform requires break-glass accounts to remain continuously present, the primary controls are **usage restriction and traceability**, plus session and credential revocation after each activation. Exceptions require approval and an owner, and must never become a shortcut to bypass MFA/JIT in routine operations.

## 13. Data-Driven Detection of Residual Access

A review program should inspect three dimensions: **existing grants**, **valid business basis**, and **actual usability**. Below are **illustrative** queries on a hypothetical `iam_grants` table (PostgreSQL-like syntax); they do not represent a standard schema of any specific product.

### 13.1. Find Privileged Grants Missing an Expiration Date

```sql
SELECT subject_id, resource_id, entitlement_id,
       granted_at, owner_id, review_due_at
FROM iam_grants
WHERE status = 'ACTIVE'
  AND privilege_level = 'HIGH'
  AND expires_at IS NULL
  AND grant_type <> 'BREAK_GLASS';
```

The result is a **review list**, not an automatic finding of wrongdoing. It is necessary to determine whether the permission is a valid baseline, an owned workload, or a misconfigured JIT privilege. This query does not catch cases where an expiration date exists but the target system fails to enforce it.

### 13.2. Find Expired Grants Still Marked Active

```sql
SELECT grant_id, subject_id, entitlement_id,
       expires_at, revoked_at, target_verified_at
FROM iam_grants
WHERE status = 'ACTIVE'
  AND expires_at IS NOT NULL
  AND expires_at <= CURRENT_TIMESTAMP;
```

If the data source reflects only *desired* state in IAM, target systems must also be checked. Also search for grants marked `REVOKED` whose roles/tokens still work in practice, as that is a more dangerous failure than an un-updated record.

### 13.3. Find Grants Needing Re-Certification or Missing an Owner

```sql
SELECT grant_id, subject_id, entitlement_id,
       owner_id, review_due_at, last_used_at
FROM iam_grants
WHERE status = 'ACTIVE'
  AND (
      owner_id IS NULL
      OR review_due_at < CURRENT_TIMESTAMP
      OR (
          privilege_level = 'HIGH'
          AND last_used_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
      )
  );
```

`last_used_at` is not updated in some systems, so null values or insufficient telemetry must be routed for verification rather than assumed safe. Ninety days is merely an example threshold for identifying stale access; actual review frequency should match organizational risk and regulations.

### 13.4. Watch Out for Inherited Permissions and Caches

Do not scan only direct assignments. A principal may inherit permissions through multiple nested groups, organizational roles, resource policies, target-application groups, or old credentials. When revoking a grant, evaluate **effective permissions** and confirm whether another path still leads to the same action.

## 14. Auditing: Evidence Must Connect Approval to Target State

A complete audit trail should connect:

```text
Request / business justification
    -> owner and approver
    -> policy and duration
    -> grant/activate operation
    -> principal, session, resource, action
    -> expiry / Mover / Leaver / revocation event
    -> confirmation that target access was removed
    -> alert or exception if residual access remains
```

Logs need normalized timestamps, correlation/request IDs, subject, resource, entitlement, approver, target outcome, and technical errors. Organizations must protect log integrity, restrict viewing of sensitive data, and define retention periods.

For example: an IAM system records `REVOKE_SUCCESS` because an HTTP 200 returned from a role-deletion API call. That proves only that the API returned success—not that permission caches, existing sessions, or old tokens ceased working. For high privileges, verify by querying target state and/or safely testing a denied operation using a designed verification method.

## 15. Plan to Eliminate Indefinite Entitlements

This can be rolled out in five phases:

1. **Inventory:** aggregate grants from IdP, applications, cloud IAM, databases, vaults, PAM, source control, and workload inventories; attach owners, justifications, roles, and risk levels.
2. **Classify:** separate role-based baselines, time-bound project access, JIT-required privileges, workloads, and break-glass accounts; document which entitlements lack expiry/review or cannot be revoked at the target.
3. **Prioritize:** address production admins, IAM policy modification rights, sensitive data access, permanent API keys, and Mover/Leaver residual access first.
4. **Transform:** implement owned and reviewed entitlements, time-bound grants, JIT, and SoD policies; add JML revocation triggers, expiry jobs, and target-state verification. For legacy systems, apply compensating controls with upgrade deadlines.
5. **Sustain:** run periodic reconciliation, access certifications, and drift alerts; require re-approval on extensions; measure actual revocation latency and fix recurring failures.

When replacing standing roles with JIT, test routine workflows, emergency access, and system dependencies before cutting old access. Broad changes should include observation phases and controlled rollbacks; **rollbacks must never silently re-establish ownerless or timeless privileges**.

## 16. Acceptance Criteria and Monitoring Metrics

| Criterion | Verification method |
|---|---|
| Every high privilege has a business basis and owner | Cross-check entitlements, tickets, owner lists, and grant events |
| Temporary access auto-expires within policy bounds | Run test grant, wait past `expires_at`, verify target state and safely confirm action denial |
| Movers retain no inappropriate roles | Simulate role transfer; check IdP/SCIM updates, local rights, tokens, and inherited groups |
| Leavers retain no access paths | Disable identity; revoke sessions/tokens/API keys; reconcile application and resource state |
| Overdue review grants are acted upon | Decision recorded to certify, revoke, or approve a time-bound exception |
| No residual access after revoke commands | Measure target state and elapsed time until access actually stops working |
| Workloads and break-glass are governed | Valid owner, purpose, least privilege, review schedule, logs, and emergency procedure |

Useful KPIs:

- **Standing high-privilege rate:** permanently active high-risk entitlements over total inventoried high-risk entitlements.
- **On-time temporary grant revocation rate:** distinguishing successful revoke commands from verified enforcement at the target.
- **Mover/Leaver revocation latency:** elapsed time from source event until all target access paths become unusable, measured per application.
- **Count of ownerless/review-less grants**, **overdue grants**, **overdue exceptions**, and **SoD violations**.
- **Rate of unused yet active entitlements**, adjusted for telemetry completeness.

Do not set a goal of driving all standing access to zero; the realistic objective is **access aligned with need, with an owner, a justification, and timely termination**. Interpret KPIs alongside monitored scope: an increase in detected residual access may stem from expanded inventory coverage.

## 17. Self-Check Scenarios

**Question 1.** An accountant is granted read access to the invoicing system while in the accounting department; the system removes the role on Mover and recertifies quarterly. There is no fixed `expires_at` date. Is this a badly designed permanent access?

**Answer:** Not necessarily. This is role-dependent baseline access with revocation triggers and reviews. Its enforcement mechanisms must still be verified.

**Question 2.** An engineer receives one-day admin access for an incident. At expiration, IAM marks it `EXPIRED`, yet the application session still allows deleting data for six more hours. Is the anti-pattern resolved?

**Answer:** No. Expiration in the IAM database is insufficient; it must be enforced at the target and cover sessions/tokens/caches, with acceptable revocation latency defined.

**Question 3.** An employee transferred teams yet remains in two RBAC groups, both managed via provisioning. What is the right fix?

**Answer:** Compare current job duties against both groups, revoke the obsolete group, check for SoD conflicts, and verify effective permissions after sync.

**Question 4.** A workload uses a long-lived managed identity, yet each resource call requires a 15-minute token. Does permanent-access risk remain?

**Answer:** Potentially yes. Short-lived tokens reduce credential risk, but the managed identity's underlying permissions may still be overly broad or left unrevoked when the workload retires. Entitlements and workload lifecycle must be governed.

**Question 5.** The support team renews a 24-hour admin role every single day without fresh approval. Is this genuinely JIT?

**Answer:** Formally time-bound, yet functionally equivalent to standing privilege. Activation duration must be capped, need verified per activation, activation frequency monitored, and narrower roles designed.

## Conclusion

**Permanent access becomes an anti-pattern when an organization loses control over why an identity still holds permissions and when those permissions must end.** In IAM, remediation must span Joiner–Mover–Leaver: role- and purpose-aligned grants, risk-appropriate durations, JIT privileges, event-driven revocation, target-system verification, session/credential governance, and periodic reviews. IdP, SSO, SCIM, RBAC/ABAC, and PAM/PIM realize their full value only when **least privilege** is tied to the exact moment access actually ceases to work—reducing residual access while maintaining safe operations.

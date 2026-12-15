# Identity Lifecycle Map

> **Chapter: IAM Lifecycle Summary**  
> **Scope:** Identity lifecycle management in Identity and Access Management (IAM), from verification and onboarding, account creation, access provisioning, role changes, and periodic reviews to deactivation and access revocation. This lesson connects the **Joiner–Mover–Leaver (JML)** model with **Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, machine identities (service account/workload identity), auditing**, and handling **residual access**.

## 1. Objectives and How to Read the Map

After this lesson, learners can:

1. Draw the data flow from an authoritative identity source to the IdP, applications, and audit evidence store.
2. Distinguish **identity**, **account**, **login session**, **credentials**, **role**, and **entitlement**; recognize why disabling SSO alone is not enough to revoke all access.
3. Describe the triggers, conditions, actions, and required outcomes of the three branches: **Joiner**, **Mover**, and **Leaver**.
4. Identify who is responsible for approval, execution, reconciliation, and exception handling at each stage of the lifecycle.
5. Find and remediate gaps that cause orphan accounts, unrevoked old permissions, still-valid tokens, and ownerless service identities.

**Guiding question:** *Who is who, why are they permitted to access which resource, since when, until when, and what evidence proves that the access was granted or revoked on time?*

The IAM lifecycle is a connected chain of decisions and evidence, not merely a process for creating or deleting users. An identity may outlive an account; an account may have multiple sessions; and access may remain valid via an API key or a local account even when the user cannot log in to the IdP.

## 2. Overall Map: Five Layers to View Together

```mermaid
flowchart TB
    S["Source of Truth<br/>HRIS / contractors / workload inventory"]
    V["Event & Attribute Verification<br/>stable identifier, effective time"]
    G["Lifecycle Orchestration / IGA<br/>policies, approvals, entitlement diffing"]
    I["IdP / Identity Directory<br/>authentication, MFA, status, groups"]
    P["Provisioning: SCIM / API / controlled manual tasks"]
    A["Applications and Resources<br/>roles, permissions, data, tokens, keys"]
    R["Reconciliation and Audit<br/>logs, acknowledgements, reviews, exceptions"]

    S -->|"Join / Move / Leave"| V
    V --> G
    G -->|"Create, update, lock identity"| I
    G -->|"Create, modify, lock accounts and groups"| P
    I -->|"SSO: SAML / OIDC, authentication"| A
    P -->|"SCIM / API / recorded actions"| A
    G -->|"RBAC / ABAC: determine desired access"| A
    I --> R
    P --> R
    A -->|"Actual state"| R
    R -->|"Drift, review results"| G
```

The diagram is a **logical model**; it does not require every organization to purchase a separate product for each box. In small systems, the IdP may directly orchestrate provisioning; in large systems, an Identity Governance and Administration (IGA) platform manages requests, approvals, access certifications, and reconciliation across multiple IdPs/applications. Regardless of the tooling used, the responsibilities in the diagram still need owners and mechanisms in charge.

| Layer | Question to Answer | Core Data/Outputs |
| --- | --- | --- |
| **Source of Truth** | Who is officially joining, changing roles, or ending cooperation? | Employee ID or stable subject ID; relationship type; department; manager; effective date |
| **Lifecycle Governance** | Which permissions *should* exist and who approves exceptions? | Policies, roles, approval tickets, desired access, expiration dates |
| **IdP & Authentication** | Is the subject allowed to authenticate and open a new session? | Identity status, MFA, groups, SSO sessions, sign-in logs |
| **Provisioning & Access Enforcement** | What are the actual accounts/permissions in each application? | SCIM/API, application accounts, groups, roles, ACLs, tokens, keys, and secrets |
| **Reconciliation & Evidence** | Does reality match policy, and has everything been revoked? | State query results, logs, timestamps, confirmation from target systems, open exceptions |

The key point is that communication must be **bidirectional**: access change commands flow *down* to systems, while actual state and evidence flow *back up* for confirmation. Sending a `deactivate` command that succeeds at the transport level does not mean every access path has been cut off.

### 2.1. Terms Across Different Layers

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity** | A record representing a subject within the organization's scope | Employee ID `EMP-1042`, partner ID `EXT-030` |
| **Account** | A login/execution object in a specific system | `linh@congty.example` in IdP; user ID 734 in CRM |
| **Credential** | Proof used for authentication | Passkey, security key, password, certificate, secret |
| **Session/token** | Access granted over a period of time | Browser session, refresh token, access token |
| **Role / group** | A way to group people and capabilities by policy | `Support-Agent`, group `CRM-ReadOnly` |
| **Entitlement** | The capability to perform an action on a resource | `tickets:read`, `customers:export`, billing admin privilege |
| **Resource** | The target that needs protection | Customer data, repo, bucket, SaaS, API |
| **Owner** | The person or group responsible for accepting risk and reviewing access | Direct manager, data owner, application owner |

Email should not be used as the sole unique identifier: an email address can change upon name or domain changes, and is sometimes reused. An **immutable ID** from an authoritative source is needed along with an ID mapping table across the IdP and each application. Username is only a mutable attribute.

## 3. State Map: Which Milestones Does an Identity Pass Through?

```mermaid
stateDiagram-v2
    [*] --> Pending: Onboarding request
    Pending --> Active: Verified + approved + effective date reached
    Pending --> Cancelled: Onboarding cancelled
    Active --> Active: Mover / renewal / access review
    Active --> Suspended: Temporary suspension / leave of absence
    Suspended --> Active: Re-activation approved
    Active --> Terminated: Leaver takes effect
    Suspended --> Terminated: Relationship terminated
    Terminated --> Retained: Record retained per policy
    Retained --> Purged: Retention expired and eligible for deletion
    Cancelled --> [*]
    Purged --> [*]
```

`Pending`, `Active`, `Suspended`, `Terminated`, `Retained`, and `Purged` are **illustrative logical states**, not a mandatory state set for every IdP. Depending on the system, there may also be `pre-hire`, `on leave`, `expired`, `locked`, or application-level states. When designing, you must clearly specify how each state affects **login capability, open sessions, application permissions, and data retention periods**.

Key distinctions:

- **Suspend** is typically reversible and requires an approved reactivation path.
- **Terminate/deprovision** aims to cut off access paths according to the urgency of the event; the account may still exist in a disabled state for handover, legal, or audit purposes.
- **Purge** is a data retention and data protection decision and should not be conflated with the moment access is locked.
- **Mover** is a recalculation of permissions for the same identity when attributes or responsibilities change, not the creation of a new identity.

## 4. JML Map: Trigger → Decision → Execution → Verification

| Branch | Actor and Trigger Time | Decision/Policy | Result to Verify |
| --- | --- | --- | --- |
| **Joiner** | HR/contract owner confirms new person, start date, department, manager | Verify subject; create ID; job-appropriate baseline access; sensitive access requires approval | Account matches subject; MFA; only approved access; access effective only from permitted time |
| **Mover** | Change in position, group, project, level, location, responsibilities | Compute **diff** between new and current permission sets; check Segregation of Duties | Old permissions no longer justified are revoked, new permissions approved, no indefinite dual privilege |
| **Leaver** | Contract end date reached or resignation/termination decision | Lock at exact effective time; revoke sessions, tokens, accounts, groups, and secrets; transfer ownership | No valid access path remains; target system confirms; evidence and exceptions are recorded |

Standard flow for all three branches:

```mermaid
flowchart LR
    E["Source event"] --> C{"Sufficient and valid data?"}
    C -->|No| Q["Quarantine event / enrich / notify owner"]
    C -->|Yes| D["Determine desired state and permissions"]
    D --> A{"Approval needed?"}
    A -->|Yes| W["Obtain audited decision"]
    A -->|No| X["Compute change set"]
    W --> X
    X --> P["Execute per target system"]
    P --> K{"Read back actual state"}
    K -->|Match| L["Record evidence and close event"]
    K -->|Mismatch| F["Controlled retry / alert / manual handling"]
    F --> K
```

The flow above illustrates the **reconciliation** step. In real implementations, you must limit retry counts, have an error-handling schedule, and define an escalation path to the responsible owner; avoid infinite retry loops.

### 4.1. Joiner — Creating the Right Subject, at the Right Time, with the Right Access Level

1. **Source verification:** HR or the contractor coordinator provides a verified identity, personnel type, manager/sponsor, and start/end dates. Do not create a personnel identity solely from an unverified email or chat request.
2. **Assign a stable ID and prevent duplicates:** match against the source identifier; distinguish returning workers from people with the same name. Define rules for reusing an old identity if allowed by policy.
3. **Compute baseline access:** from role, department, and relevant attributes, assign minimal groups/roles. Sensitive permissions must be approved by the data owner and, if needed, time-bound.
4. **Provisioning:** create/sync the object in the IdP, provision to applications via SCIM or API; for manual applications, assign a ticket to the owner and record completion.
5. **Authentication setup:** enroll MFA, preferring phishing-resistant methods where possible, and verify appropriate device/location policies. New hires do not receive shared passwords or use someone else's account.
6. **Verification:** read back roles/groups on the application, test permitted access paths per procedure, and store execution and approval timestamps. For `pre-hire`, clearly control which accounts are provisioned early and the scope of access before the start date.

**Example:** A new support specialist receives permission to read/handle tickets but does not automatically get permission to export all customers or administer billing. Creating a CRM account early to prepare a laptop does not mean enabling real data access as soon as the account appears.

### 4.2. Mover — New Permissions Must Replace Outdated Ones

Mover is a common source of *privilege accumulation*. For example, an employee moving from Support to Finance may receive the new role while keeping the support data-export role if the workflow only **adds** groups.

Let `E_now` be the actual permission set and `E_target` be the valid permission set after the role change; then:

```text
revoke = E_now - E_target
grant  = E_target - E_now
keep   = E_now ∩ E_target
```

This is the **target permission** calculation, not the entire business logic: temporary grants, time-bound exceptions, Segregation of Duties (SoD) conflicts, and resource ownership must still be evaluated separately. If an application supports multiple roles, effective permissions must be calculated after merging roles, because removing one group does not guarantee the permission is gone if another group or a direct grant still provides it.

Processing sequence:

1. Receive the new role event with **effective date**, new manager, and relevant data owners.
2. Compute valid permissions; detect SoD conflicts, such as the same person both creating and approving payments.
3. Plan **revocation of old permissions** and approved granting of new permissions. Minimize the window where both permission sets coexist; if handover is needed, grant a short-lived exception with an owner, purpose, and expiration date.
4. Update IdP groups, per-app roles, direct grants, and role-bound keys/API tokens; evaluate whether open sessions need refreshing or revocation.
5. Read back actual entitlements, verify sensitive permissions, and store evidence; the new manager confirms any remaining exceptions are still justified.

**Warning:** Changing a job title only in the HRIS does not automatically modify ACLs directly inside a database, document-sharing permissions, cloud roles, or local accounts unless provisioning/reconciliation connectors exist to those targets.

### 4.3. Leaver — Cutting Every Access Path While Retaining Data Per Policy

First, the **deactivation timestamp** must be determined. Planned departures usually have a future milestone, while urgent terminations may require immediate locking according to an approved procedure. When source and target systems are in different time zones, use timezone-aware timestamps to avoid drift.

A complete revocation checklist should cover:

| Target | Example Actions | Verification Evidence |
| --- | --- | --- |
| **IdP/SSO** | Disable identity; block new logins; revoke sessions and refresh tokens where supported | Locked status, terminated sessions, denied authentication logs |
| **SaaS/applications** | Disable/deprovision via SCIM/API or confirmed task | Target system reports inactive/removed; actual roles and permissions gone |
| **Direct permissions** | Remove memberships, ACLs, cloud roles, repo access, permissions on internal tools | Re-query entitlements, no residual grants |
| **Non-SSO credentials/tokens** | Revoke PATs, API keys, SSH keys, certificates, application tokens; rotate shared secrets | Token/key revoked; audited rotation when needed |
| **Devices and remote access** | Revoke VPN access, device management, and device certificates per policy | Related device/session loses connectivity capability |
| **Owned resources** | Transfer ownership of workflows, dashboards, pipelines, repositories, data/automations | New owner accepts responsibility, business tasks continue running |
| **Data and retention** | Preserve records per policy and applicable obligations; schedule secure deletion | Retention marker, approval ticket, deletion log when due |

**Execution order depends on risk**, but priority is usually blocking login and cutting off still-valid independent access paths first, followed by reconciliation and completing handover/retention. When data must be preserved for investigation or legal holds, manage it via retention policies and restricted access; do not keep an account active just so others can retrieve data.

A Leaver cannot be declared complete based solely on an `HTTP 200` response from an API. Actual state must be confirmed at target systems, including those **without SCIM** and permissions **independent of SSO**.

## 5. Protocol and Mechanism Map: Each Tool Solves One Part of the Problem

| Component | What Does It Solve? | What Does It **Not Automatically Guarantee**? |
| --- | --- | --- |
| **IdP** | Maintains authentication profiles, user status, groups, MFA, and sign-in policies | Does not automatically control every application's private tokens/API keys |
| **SSO (SAML/OIDC)** | Enables centralized authentication and passes assertions/tokens to applications | Does not mean an application account was created/deleted; some app sessions may persist after IdP locks the user |
| **SCIM** | HTTP/JSON standard to provision, update, activate/deactivate users and memberships when both sides support it | Does not decide *who deserves which permissions*; support level, sync, and `active=false` semantics vary by app |
| **RBAC** | Assigns permissions through defined roles | Overly broad or stale roles can still cause excess privilege |
| **ABAC** | Evaluates access based on subject, resource, action, and context attributes | Makes wrong decisions if attributes are stale/wrong or policy is not enforced at the access point |
| **IGA/Access Review** | Orchestrates requests, approvals, certifications, and access reviews | Does not replace connectors or enforcement mechanisms in target apps |
| **Audit & reconciliation** | Detects discrepancies and stores trails of decisions/executions | Centralized logs do not automatically revoke access without a remediation path |

### 5.1. SSO and SCIM Are Two Different Axes

For example, a SaaS app supports OIDC login via the IdP but **does not support SCIM**. When an employee leaves and the IdP is locked, they cannot easily start a new SSO session; however, the app may still retain the user, roles, and independent access tokens, or previously issued sessions may still be within their lifetime. Therefore, the implementation map must record both **how login works** and **how accounts, permissions, and sessions are revoked** for each application.

In SCIM, `User` and `Group` resources are commonly used to manage users and memberships. An update such as `active: false` is a lifecycle signal for target systems supporting the corresponding semantics; you must verify how the target actually handles permissions, sessions, and data. Do not assume `DELETE` is appropriate in every case, due to retention policies and business dependencies.

### 5.2. RBAC, ABAC, and Direct Grants

Illustrative access policy:

```text
role = Support-Agent
  -> tickets:read, tickets:update

attribute condition:
  department == "Support"
  AND employmentStatus == "active"
  AND deviceTrusted == true

temporary exception:
  customers:export
  owner = "Data Owner"
  expiresAt = "2026-12-01T17:00:00+07:00"
```

This is an **illustrative pseudo-policy**, not the syntax of a specific IdP or authorization engine. Effective access depends on how the application enforces roles/policies as well. `employmentStatus == active` in ABAC only works if the attribute is updated promptly and the target system actually evaluates it when handling requests. Direct grants, nested groups, and permissions from secondary accounts must be included in the inventory; if omitted, the permission diff at the Mover step will be incomplete.

## 6. Ownership Map and Responsibility Boundaries

| Activity | Business Accountability | Implementation/Control Focal Point |
| --- | --- | --- |
| Confirm Joiner/Mover/Leaver and effective date | HR or designated contract owner | Data source integration, validation |
| Determine permissions needed for the job | Direct manager and data/application owner | IGA/policy, role catalog |
| Approve privileged access and exceptions | Data owner, risk owner per organizational rules | Approval workflow, SoD, expiry |
| Provision, revoke, and lock access | IAM/platform team together with target app owner | IdP, provisioning, connectors, runbooks |
| Verify actual permissions and perform reviews | App owner/manager, with appropriate independent checks | Entitlement inventory, certification, audit |
| Transfer data, automations, and assets | Process owner/new owner | IT, system owner, retention policy |

You should clearly define who holds **final accountability**, who **executes**, and who **verifies outcomes** for each system. An application without an owner or without anyone handling deprovisioning tickets is a process gap even if the IdP is well configured.

## 7. Non-Human Identity Map

Machine identities such as **service accounts, service principals, workload identities, bots, and CI/CD identities** also have a lifecycle, but triggers are typically **provisioning, modifying, transferring ownership, or decommissioning a workload**, rather than an individual's hire/exit dates.

| Stage | Control Questions |
| --- | --- |
| **Request** | Which workload needs an identity? Who is the owner? Environment, scope, and usage duration? |
| **Creation** | Can short-lived workload identity/federation be used instead of long-lived static keys? Is least privilege applied? |
| **Operation** | Are secrets in a secret manager? Are there rotation, anomalous usage alerts, and dev/test/prod separation? |
| **Change** | When the workload changes purpose, owner changes teams, or custodian leaves, are permissions and credentials re-evaluated? |
| **Decommission** | Have credentials, roles, trust relationships, access tokens, and webhooks been revoked, and unnecessary dependencies removed? |

**Example:** A CI pipeline is granted a cloud role to deploy service A. When the pipeline moves to project B, it should not retain deploy permissions for both A and B indefinitely. If the pipeline's administrator leaves the company, automation does not necessarily have to stop; instead, **transfer ownership, remove personal tokens from the pipeline, rotate shared secrets if at risk**, and review the service principal's permissions.

For **break-glass** accounts used for recovery when the IdP or SSO fails, there must be a separate inventory, owner, storage mechanism, and monitoring; minimize daily use, test valid access according to procedure, and review after every use. Exception accounts must never become a bypass out of the Leaver policy.

## 8. Residual Access Map: Why Do Departed Users Still Have Access?

**Residual access** is access capability that persists after the justification for granting it no longer exists. It can arise from local accounts, direct grants, unrevoked sessions/tokens, resource sharing, nested groups, secondary accounts, or shared secrets.

| Symptom | Common Root Cause | Detection/Mitigation |
| --- | --- | --- |
| IdP disabled but SaaS still active | SSO-only integration; missing/broken deprovisioning connector | Map apps per identity, compare IdP–SaaS status, confirm lock at target |
| Employee changed departments but kept old permissions | Workflow only adds roles, does not compute `revoke` | Compare `E_now` with `E_target`, require manager confirmation of exceptions |
| Account without a valid subject | Local user, manual entry, broken HRIS link, bad ID map | Reconcile owner/subject ID; classify orphan accounts and remediate |
| Access token still usable | Token not revoked, long TTL, app does not check IdP per request | Design appropriate TTL, revoke/rotate tokens, test logout/offboarding |
| Permission persists via another group | Nested groups or multiple grant paths | Compute **effective permissions**, not just top-level memberships |
| API key belongs to departed employee | Personal token used in automation | Identify token owner, migrate to service identity, revoke old token |
| Expired contractor access | Missing `endDate`/sponsor or recertification | Enforce expiry, approved reminders/renewals, auto-lock on expiration |
| Workflow stalled on connector error | Event sent but missing confirmation or no retry | Durable queue, idempotency, bounded retries, alerts, and reconciliation |

**Reconciliation must go from the authoritative source to actual state** and vice versa. Source → target answers "do valid people have the right permissions?"; target → source finds "do existing accounts/permissions have a valid subject and justification?". The reverse direction is especially useful for finding local accounts and grants made outside IGA.

## 9. End-to-End Scenario: One Employee Through All Three Branches

Suppose a company has an HRIS, an IdP using OIDC SSO for CRM, SCIM user provisioning into CRM, a billing system with its own API, and a source code repository managing memberships independently. **Linh** has internal identity ID `EMP-1042`.

### Day 1 — Joiner

HR verifies Linh starts in the Support department. IAM creates identity `EMP-1042`, assigns group `Support-Agent`, provisions CRM, and enrolls MFA. CRM grants `tickets:read` and `tickets:update`; billing does not have an account yet. Evidence includes the HR event, policy version, sensitive role approval (if any), CRM user ID, and permission readback results.

### Month 6 — Mover

Linh transfers to Finance. Desired access after the transfer is `Finance-Analyst`, no longer `Support-Agent`. The workflow determines it must revoke ticket-editing permissions, grant billing report read access, and request separate approval if `payments:approve` is needed. An old ticket granting `customers:export` until month-end must be reviewed by the data owner or revoked immediately per the new policy. IAM reads back groups in CRM and roles in billing; if CRM still has a direct grant for `customers:export`, the Mover is not considered complete.

### Month 12 — Leaver

HR records the termination date. At the effective time, IAM disables the IdP account, handles sessions/tokens, deprovisions CRM via SCIM, disables the billing account via API, and removes code repository membership. Finance dashboards owned by Linh are transferred to a new owner; data requiring retention is preserved per policy. Audit only marks completion when there is **acknowledgement and readback status** from CRM, billing, and the code repository, or an exception has been opened with an owner, due date, and temporary blocking controls.

A minimal evidence table for an event may look like this:

| Field | Example | Why Needed |
| --- | --- | --- |
| `subjectId` | `EMP-1042` | Stable correlation across multiple systems |
| `eventId` | `HR-2026-18472` | Deduplication and source traceability |
| `eventType` | `MOVER` | Know which policy was applied |
| `effectiveAt` | `2026-11-30T17:00:00+07:00` | Evaluate at the exact effective time |
| `policyVersion` | `iam-roles-v12` | Explain why access was calculated that way |
| `approvedBy` | Approver person/group ID | Accountability; no need to store sensitive secrets |
| `targetSystems` | CRM, billing, code hosting | Know which targets must complete |
| `actualResult` | Post-update entitlements of each target | Prove the system executed the change |
| `completedAt` | Completion timestamp | Measure latency and support investigations |

Values in the example are **hypothetical for learning**, not real HR data or a default SLA for every organization.

## 10. Reliability Map: Events Can Arrive Late, Out of Order, or Fail

An automated JML flow still faces network errors, target system outages, duplicate webhooks, data conflicts, or a `MOVER` event arriving after a `LEAVER` event. To prevent permissions from being unintentionally re-granted:

1. **Use events with identifiers and versions/effective timestamps:** store `eventId`, `subjectId`, `effectiveAt`, and sequence/version if provided by the source. For out-of-order events, check the latest source state before overwriting target state.
2. **Idempotent execution:** re-running the same event does not create duplicate accounts or duplicate permissions; operations always converge toward the **desired state** rather than blindly interpreting add/remove commands.
3. **Per-target error management:** record each application's outcome, perform bounded retries with backoff, alert owners if overdue, and establish manual deactivation procedures for urgent incidents.
4. **Do not treat "sent" as "done":** use acknowledgements and reconciliation queries; account for eventual consistency if an app updates asynchronously.
5. **Protect orchestration data and permissions:** workflows require least privilege, managed secrets, logs that do not expose excessive credentials/PII, and separation of duties for sensitive actions.
6. **Perform periodic reconciliation:** even when webhooks/events work properly, scan for state drift to detect manual changes and broken connectors.

Each target system should have an **operational contract**: how accounts are identified, how provisioning/disabling works, how state is queried, whether sessions/tokens can be revoked, who is responsible, expected latency, and failure handling paths. If an application does not support automation, include an evidenced manual step in the workflow rather than assuming it is covered.

## 11. Audit and Operational Metrics Map

Evaluate the system on **coverage**, **correctness**, **timeliness**, and **evidence**.

| Suggested Metric | Interpretation and Measurement |
| --- | --- |
| **Application coverage** | Percentage of critical apps with defined owners, provisioning/deprovisioning methods, and reconciliation |
| **Joiner right-access rate** | Joiners without out-of-policy grants at check time / total Joiners in period |
| **Leaver latency** | Time from `effectiveAt`/required lock time until the **last target system** confirms loss of access; report percentiles, not just averages |
| **Mover stale-entitlement rate** | Percentage of Movers retaining invalid permissions past the defined processing window |
| **Orphan account rate** | Accounts not mapped to a valid identity/workload or designated owner / total accounts in audit scope |
| **Exception overdue** | Number of overdue exceptions, including expired temporary grants |
| **Review completion & remediation** | Number of certified permissions and rejected permissions **actually revoked**, not just clicked in review |
| **Provisioning failure/retry** | Number of unsynced events, retries, broken ID links, or reconciliation mismatches per application |

Set thresholds/SLAs based on your organization's **risk classification, HR processes, technical capabilities, and legal requirements**. There is no single standard duration applicable to all systems. Measurements must clearly define start and end milestones to avoid reporting "Leaver complete" when only the IdP was locked while secondary applications remain unhandled.

**A useful audit trail** answers: where the event originated; who/what software verified it; which policy version calculated access; who approved exceptions; which systems were called; which systems confirmed; what actual permissions remain; who owns errors; and when it completed. Protect log access and retention periods in proportion to information sensitivity.

## 12. Self-Check Exercise: Draw a Map for One Application

Choose an application used by employees or contractors and complete the following framework:

| Field to Fill | Question |
| --- | --- |
| **Source** | Where do Joiner/Mover/Leaver events come from; what is the stable ID; who can modify source data? |
| **Policy** | Which roles/attributes determine permissions; who approves sensitive access and exceptions? |
| **Provisioning** | Are users created/updated via SCIM, API, or manually; who handles connector errors? |
| **Authentication** | SSO via SAML/OIDC or local accounts; what are the MFA/session/token policies? |
| **Mover** | When changing groups, does the system revoke direct grants and old permissions? |
| **Leaver** | Who locks the account, revokes tokens/sessions/keys, and handles resource ownership? |
| **Reconciliation** | Can the list of users, roles, keys, and effective permissions be queried from the target system? |
| **Evidence** | Where are logs, event IDs, approvals, execution results, and confirmations stored? |
| **Exceptions** | What is the procedure if SCIM is unavailable or the target system is down? |
| **Machine identities** | Which service accounts does the app have, who owns them, and when must they be retired/rotated? |

A map is only considered **operationally viable** when it specifically answers three questions for each target system: **(1) Is there a way to know which permissions ought to exist? (2) Is there a way to change/revoke those permissions? (3) Is there a way to verify actual state after the change?** If a box has no answer, record it as a gap with an owner and remediation action.

## 13. Knowledge Summary

**Identity lifecycle** connects truth about a subject to access policies, actual access mechanisms, and control evidence. **Joiner** requires verification and minimal baseline access; **Mover** requires recalculating permissions and revoking those no longer valid; **Leaver** requires fully blocking all access paths, handling sessions/credentials, and handing over resources. IdP and SSO manage authentication, SCIM/APIs synchronize accounts, RBAC/ABAC determine access scope, and IGA/auditing govern and verify the process.

Remember the operational chain: **Authoritative source → Owned decision → Per-target execution → State readback → Evidence storage → Periodic reconciliation**. The endpoint of a lifecycle change is **actual permissions being correct and verifiable**, not merely an event having been sent.

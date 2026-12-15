# Access Validity Period in Access Requests: Granting on Time, Expiring on Schedule

> **Chapter:** Access request
>
> **Lesson:** Access validity period
>
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE
>
> **Context:** IAM identity lifecycle management across **Joiner–Mover–Leaver (JML)**, from identity verification, account creation, and access provisioning to review and revocation upon role changes. Connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** to reduce **residual access**.

## 1. What Is an Access Validity Period?

An employee is assigned to assist with a financial data audit for two weeks. Their manager approves the request. If after two weeks the system still allows that person to export data, the permission has persisted **beyond its justified timeframe**, even though the initial grant followed policy.

An **access validity period** is the time interval during which a **specific entitlement/grant** is permitted to take effect for a **subject, action, and resource scope** under approved IAM conditions. In an **Access Request**, the duration must be captured in the request, bounded by approval and policy, enforced on the target system, and backed by revocation evidence.

| Need | Permission | Appropriate Duration |
|---|---|---|
| Report audit | `report.export` on approved report set | Until audit cycle ends |
| Production incident handling | `service.restart` on one service | Policy-defined incident window |
| Team-transfer handover | `document.read` on three documents | Duration of handover |
| Contractor joining project | `project.contribute` on project | Never exceeds contract/assignment |
| Batch workload job | `object.read` on bucket/prefix | Tied to job or trust lifecycle |
| Routine CRM user | `crm.viewer` per baseline role | Governed by JML and access reviews |

Duration is not merely a date field on a ticket: there must be a mechanism causing **actual access to stop being accepted**, across APIs, SaaS roles, sessions/tokens, and related paths.

### 1.1. What Must an Access Request Include?

- **Who:** who requests, and who actually receives the access?
- **What:** which action/role/entitlement?
- **Where:** which resource, tenant, and environment?
- **Why:** which ticket, task, and business justification?
- **When:** when does it start and end, and in which timezone?
- **Approval:** who holds authority over the data/resource?
- **Conditions:** HR status, MFA, SoD, classification?
- **End:** who revokes, which system enforces, and what evidence verifies it?

If a duration is mandatory yet the user omits it, never treat it as infinite. Policy must ask for clarification or apply a pre-approved safe cap.

## 2. Timestamps That Must Never Be Confused

| Timestamp | Meaning | Not Equivalent To |
|---|---|---|
| **requestedAt** | Request was created | When access begins |
| **requestedFrom/Until** | Window proposed by user | Approved window |
| **approvedAt** | Approver made decision | Target has provisioned access |
| **approvedFrom/Until** | Approved window | Execution succeeded |
| **effectiveFrom** | Permitted to start per policy | When account was created |
| **effectiveUntil** | Access must terminate per policy | When cleanup job ran |
| **provisionedAt** | Grant command sent/written | Access active on target |
| **targetObservedAt** | Readback observed target state | All access paths converged |
| **revokeRequestedAt** | Revocation command dispatched | Access actually blocked |
| **enforcedRevokeAt** | Target stopped accepting access if measurable | Entire scope verified |
| **verifiedAt** | Evidence confirms targeted access removed | Automatically equal to `effectiveUntil` |

Example:

~~~text
08:50  Request: 09:00 to 17:00
08:55  Manager approves only until 15:00
09:00  IAM dispatches grant command
09:02  SaaS readback sees role ACTIVE
15:00  Access must end per policy
15:03  SaaS finally blocks role at API
15:05  IAM records VERIFIED_REVOKED
~~~

The 15:00–15:03 gap is residual access; never overwrite `effectiveUntil` to 15:03 just to make reports look cleaner.

### 2.1. Effective Time Differs From Event Receipt Time

A contract ends at 17:00, yet the HRIS event reaches the connector at 17:08. The access cutoff remains the business timestamp from the authoritative source, not when the message was processed.

### 2.2. Access Provisioned Before Start Date

Accounts may be created prior to day one, but access to sensitive resources must not open before the effective date unless policy explicitly permits it.

## 3. Validity Window Conventions and Timezones

An easily testable convention is a **half-open interval (start-inclusive, end-exclusive)**:

~~~text
[validFrom, validUntil)

PERMIT checks time when:
    now >= validFrom
    AND now < validUntil

When now == validUntil:
    the grant has expired.
~~~

Two grants can abut cleanly at the boundary without overlap:

~~~text
Grant A: [2026-11-23 09:00+07, 2026-11-23 12:00+07)
Grant B: [2026-11-23 12:00+07, 2026-11-23 15:00+07)
~~~

If a user picks "through end of day Nov 30," determine the timezone and convert to the start of Dec 1 in the corresponding local calendar, then apply the half-open interval.

### 3.1. UTC Instants and Offsets

~~~text
2026-11-23T09:00:00+07:00
2026-11-23T02:00:00Z
~~~

Both values represent the exact same instant. Never compare local wall-clock times across servers in different timezones as though they shared the same zone.

### 3.2. Date-Only Inputs and Daylight Saving Time

A calendar day in a DST-observing region is not always 24 hours. If policy relies on a business location's calendar, convert using that location's timezone rather than blindly adding 86,400 seconds.

### 3.3. Clock Skew

Synchronize clocks and monitor drift across IdP, APIs, PAM, and targets. Any grace period must be explicitly defined by policy—never silently stretch entitlements due to slow schedulers or servers.

## 4. Baseline, Time-Bound, and JIT Access

| Category | Characteristics | Primary Controls |
|---|---|---|
| **Baseline/standing** | Suits ongoing routine duties | JML, access reviews, least privilege |
| **Fixed-term** | Grant with `validFrom`/`Until` | Auto-expiry, readback |
| **Task-bound** | Ends when task/ticket closes | Early revocation and hard deadline |
| **JIT activated** | Pre-eligible, activated on demand | Approval, activation TTL, session control |
| **Delegated** | Acting for another within approved window | Scope, SoD, and delegation expiry |
| **Break-glass** | Dedicated emergency path | Alerting, post-review, and credential rotation |

A 10-minute admin grant can still be overly broad if applied cloud-wide. Short duration **does not replace narrow scope**.

### 4.1. Account Lifetime Differs From Entitlement Lifetime

A SaaS account may exist throughout employment, while export access is valid for only two days. Expiring an export grant does not require disabling the entire account.

### 4.2. Eligible Differs From Active

A user eligible to request `production operator` does not yet hold production restart access. The eligibility deadline and activation deadline are two distinct windows, each enforced separately.

## 5. Model of a Time-Bound Request

Illustrative JSON example, not an IAM vendor schema:

~~~json
{
  "requestId": "AR-2026-006",
  "requesterId": "manager-301",
  "beneficiaryId": "employee-1042",
  "beneficiaryType": "USER",
  "target": "finance-saas/tenant-a",
  "entitlement": "report.export",
  "resourceScope": ["finance-report-2026-Q4"],
  "businessReason": "AUDIT-2841",
  "requestedFrom": "2026-11-23T09:00:00+07:00",
  "requestedUntil": "2026-12-01T00:00:00+07:00",
  "approvedFrom": "2026-11-23T09:00:00+07:00",
  "approvedUntil": "2026-11-28T00:00:00+07:00",
  "approvedBy": "finance-data-owner",
  "approvalRef": "APR-2094",
  "effectiveFrom": "2026-11-23T09:00:00+07:00",
  "effectiveUntil": "2026-11-28T00:00:00+07:00",
  "policyVersion": "access-ttl-v5",
  "requestStatus": "APPROVED",
  "targetStatus": "PENDING_PROVISIONING"
}
~~~

### 5.1. Requester Can Differ From Beneficiary

Managers request for employees; automation requests for workloads. The system must verify the requester is authorized to act for the beneficiary and block post-approval beneficiary swaps without re-evaluation.

### 5.2. Request, Approval, and Grant Need Separate States

`APPROVED` does not automatically equal `ACTIVE`. A grant may be unprovisioned or awaiting `effectiveFrom`. Store separate states for approvals, entitlements, target readbacks, and audits.

### 5.3. Grant ID Separate From Account ID

One person holds multiple grants from different tickets. Each grant needs its own ID, owner, validity window, scope, and history so one permission can be revoked without accidentally deleting another.

## 6. Computing Permitted Duration From Multiple Constraints

Never treat the browser-submitted `requestedUntil` as final. IAM must evaluate:

- Approver-approved window.
- Maximum duration per policy and risk level.
- Employment or contract start/end dates.
- Assignment/project/resource deadlines.
- Delegation/ticket expiration.
- Mover or Leaver events revoking eligibility.
- Resource state, SoD, and data restrictions.

**Conceptual** formula when applicable constraints apply:

~~~text
effectiveFrom = max(
    requestedFrom,
    approvedFrom,
    employmentStart,
    policyEarliestStart
)

effectiveUntil = min(
    requestedUntil,
    approvedUntil,
    activationAt + maxPolicyDuration,
    contractEnd,
    assignmentEnd,
    resourceDeadline
)
~~~

If `effectiveFrom` is not strictly before `effectiveUntil`, **no valid grant window exists** to issue. Do not force non-applicable fields into the formula; every constraint requires provenance, semantics, and policy priority ordering.

### 6.1. Duration Truncation Example

A user requests production access for 8 hours. Policy caps it at 60 minutes, the approver approves 45 minutes, and the contract ends in six hours. Upon valid activation, the grant cannot exceed 45 minutes. If the ticket closes after 20 minutes and policy requires ticket-bound revocation, access must end even earlier.

### 6.2. Do Not Turn Missing Data Into Infinity

If a contractor lacks a contract end date or HRIS is failing, never treat `null` as forever. For sensitive privileges, demand supporting evidence or apply an approved conservative fallback rule.

### 6.3. Authoritative Sources

Contract length, role transfer dates, and HR status must come from governed HRIS/contract systems. Beneficiaries must never extend those dates via request payloads.

## 7. Request–Approve–Provision–Expire–Verify Flow

~~~mermaid
flowchart TD
    R[Requester declares subject/action/resource/time] --> V[Validate identity, contract, and policy]
    V --> E{Eligible, SoD, and scope valid?}
    E -- No --> DENY[Deny or revise request]
    E -- Yes --> A[Approver approves scope and window]
    A --> W[Compute effective window]
    W --> P{Window valid?}
    P -- No --> DENY
    P -- Yes --> PR[Provision grant on target]
    PR --> RB[Read back provisioned access]
    RB --> USE[PEP/PDP enforces action and window]
    USE --> X{Expired, ticket closed, Mover, or Leaver?}
    X -- No --> USE
    X -- Yes --> REV[Revoke and handle related sessions/credentials]
    REV --> CHECK[Verify effective access]
    CHECK --> OK{Sufficient evidence?}
    OK -- Yes --> CLOSE[VERIFIED_CLOSED + audit]
    OK -- No --> PART[PARTIAL, owner, containment, and escalation]
    PART --> CHECK
~~~

The workflow must define beforehand **how access ends**, rather than relying on someone remembering to remove a group at the end of the day.

### 7.1. Approvals Bound Both Duration and Content

An approval for two-day read access cannot be reused to grant two-month export access. Request ID, beneficiary, action, resource, tenant, duration, and policy version must match.

### 7.2. Provisioning Can Be Asynchronous

A connector returning 200 may only mean the command was accepted. Do not label it `ACTIVE` without evidence the target applied it accurately, especially for sensitive access.

### 7.3. Expiration May Require Multiple Steps

Removing a group, killing sessions, revoking credentials, and verifying are separate operations. A state like `EXPIRED_PENDING_VERIFICATION` accurately reflects an unverified target.

## 8. Approvals, Authority, and SoD

Approvers must hold authority **over the target data and entitlement**. Team A's manager cannot implicitly approve confidential Team B data access.

| Grant Type | Potentially Suitable Approval |
|---|---|
| Low-sensitivity log reading | Owner-governed auto-approval rule |
| Reading customer data | Appropriate data owner/manager |
| Exporting sensitive data | Data owner approving scope, purpose, and duration |
| Production admin | System owner/on-call lead, step-up assurance |
| IAM role/policy write | Privileged approval, Separation of Duties check |
| Break-glass | Emergency procedure with alerting and post-review |

### 8.1. Separation of Duties Does Not Vanish With Short TTLs

An invoice creator must not self-approve the same invoice when forbidden by policy, even if elevated to approver for five minutes. Likewise, a user must not self-request, self-approve, self-provision, and delete global-admin audit trails.

### 8.2. Do Not Trust Self-Asserted Approvals

User-submitted JSON containing `approvedBy="director"` proves nothing. Require a trusted approval system recording approver ID, timestamp, version, signature/decision, and supporting evidence.

### 8.3. Approvals Can Expire Before Activation

A request approved for this week's window is not automatically eligible for activation next month. If activation occurs past `approvedUntil` or after the approver loses authority per policy, revalidation is mandatory.

## 9. Immediate, Scheduled, and On-Demand Activation

Three common patterns exist:

1. **Immediate:** activates once qualifying approvals complete.
2. **Scheduled:** prepares records yet permits access only from a future `effectiveFrom`.
3. **On-demand/JIT:** user is pre-eligible and activates the role when a task arises.

### 9.1. When Does the Clock Start?

A 30-minute grant must explicitly define whether duration counts from `requestedAt`, `approvedAt`, `activatedAt`, or a fixed calendar window. Never assume all PAM/PIM/SaaS tools share the same semantics.

For example, approval arrives at 09:00, yet the user activates at 11:00. If policy specifies a "09:00–10:00 maintenance window," access must not open from 11:00–11:30 merely due to late activation.

### 9.2. Early Account Creation Does Not Mean Early Access

SCIM may provision accounts before a hire's start date. API/role enforcement must block data access prior to `effectiveFrom` unless policy permits it.

### 9.3. Task-Bound Access Still Needs a Hard Deadline

Tickets can sit forgotten in `OPEN` state. If a grant relies solely on ticket closure without a maximum duration cap, process mistakes can turn access into permanent standing privilege.

## 10. Who Enforces the Deadline: IAM, PDP, PEP, or Target?

A time limit has security value only when enforced **on the live access path**.

| Component | Responsibility |
|---|---|
| **IAM/IGA** | Requests, approvals, desired grants, revocation scheduler |
| **IdP/Authorization Server** | Identity, SSO, token issuance, and session state per contract |
| **PDP** | Decides `PERMIT`/`DENY` from roles, attributes, validity, and policy |
| **PEP** | Enforces decisions at APIs/services/databases/gateways |
| **Target SaaS/cloud/database** | Actual roles/ACLs/permissions |
| **Reconciliation service** | Readback and verification of effective access |

~~~mermaid
sequenceDiagram
    participant U as User
    participant IAM as IAM / Access Request
    participant AS as IdP / Authorization Server
    participant API as API / PEP
    participant PDP as Entitlement PDP
    participant T as Protected Resource
    U->>IAM: Request report.export until 15:00
    IAM->>IAM: Check eligibility, approval, window
    IAM->>T: Provision exact scope
    T-->>IAM: Readback
    U->>AS: SSO login
    AS-->>U: Valid token/session
    U->>API: Export at 14:30
    API->>PDP: Principal/action/resource/now
    PDP-->>API: PERMIT if grant valid
    API->>T: Execute per verified permission
    U->>API: Export at 15:01
    API->>PDP: Re-check validity window
    PDP-->>API: DENY
~~~

### 10.1. Native Expiry on the Target

If a SaaS/cloud platform supports native expiration on role assignments, use that API—while still verifying session, token, cache, and overlapping grant behavior.

### 10.2. Scheduled Role Removal

If the target lacks native expiry, IAM can schedule group/role removal at the deadline. For sensitive access, hourly schedulers are too slow; consider runtime checks, session proxies, or compensating controls.

### 10.3. Do Not Merely Hide UI Controls

The browser can hide the Export button after 15:00, yet direct HTTP requests will succeed if the API skips validation. Enforcement must live on the server/target with object-level authorization.

## 11. Tokens, Sessions, and Grants Have Distinct Lifetimes

~~~text
Entitlement valid:   09:00 -> 09:30
JWT access token:    09:20 -> 10:20
SSO session:         08:00 -> 17:00
PAM admin session:   09:10 -> 09:45
Refresh token:       Per Authorization Server policy
~~~

When an entitlement expires at 09:30, do not assume JWTs, cookies, PAM sessions, or refresh tokens automatically stop working.

### 11.1. Access Tokens Differ From ID Tokens

In OAuth 2.0, Resource Servers accept access tokens. In OIDC, ID tokens are primarily for Relying Parties to confirm sign-in outcomes. APIs must never treat ID tokens as universal access passes.

Resource Servers must validate issuer, audience, signature or introspection, expiration, and token profile, then enforce **scope plus business permissions and specific resources**.

### 11.2. JWT exp Differs From Grant validUntil

A token issued at 09:20 with `exp` 10:20 may embed a role expiring at 09:30. A valid JWT signature does not prove the role remains authorized. APIs/PDPs may require live entitlement status checks, shorter token TTLs, revocation, or session controls depending on architecture.

### 11.3. MFA Does Not Extend Entitlements

A user passing MFA at 09:29 still cannot use admin access after 09:30 once the grant expires. Authentication assurance and entitlement lifetime are separate conditions.

### 11.4. IdP Logout Does Not Automatically End All SaaS Sessions

SaaS apps can maintain local sessions/tokens or even local logins. Verify actual access cutoff mechanisms on every target.

## 12. RBAC, Groups, and Overlapping Permissions

Users can obtain access through:

- IdP groups pushed to SaaS.
- Direct application roles.
- Nested groups and inherited permissions.
- Cloud project/account policies.
- Per-object ACLs.
- JIT role activations or delegations.

### 12.1. Remove Only the Intended Entitlement

When a temporary export grant expires, the user may still need their baseline viewer role. Remove the export grant without disabling the account or deleting baseline viewer access.

### 12.2. Multiple Grants for the Same Action

If temporary grant A expires while valid grant B also grants read on the same resource, the user can still read. Verification must distinguish **the grant path to revoke** from **remaining valid effective access**.

### 12.3. Removing a Group Does Not Prove Effective Access Vanished

Direct roles, nested groups, share links, or stale tokens may continue granting access. Reconciliation must evaluate the sum of paths to the resource.

## 13. ABAC: Time as an Authorization Condition

Pseudo-policy:

~~~text
PERMIT if:
    subject.status == ACTIVE
    AND subject.tenantId == resource.tenantId
    AND action IN grant.allowedActions
    AND resource.id IN grant.allowedResources
    AND now >= grant.validFrom
    AND now < grant.validUntil
    AND grant.approvalStatus == VALID
    AND resource.classification IN subject.allowedClasses
    AND session.assurance meets policy
~~~

This is not syntax for a specific policy engine. Every authorization input must originate from authoritative sources; never trust client-supplied `validUntil` or `isApproved`.

### 13.1. Freshness of HR Status

If HRIS marks a user as Leaver while the PDP caches `ACTIVE` for too long, unauthorized actions can succeed. Define freshness requirements for subject status, entitlements, and resource attributes proportional to sensitivity.

### 13.2. Validity Window Is a Ceiling, Not a Guarantee

Suspension, resource tenant reassignment, ticket closure, or emerging SoD conflicts prior to `validUntil` can terminate access early.

### 13.3. Changing Resource State

An `APPROVED` invoice may no longer be editable even if the user holds an edit grant until tomorrow. Combine business-state conditions with clock checks.

## 14. SCIM and Entitlement Expiration

SCIM 2.0 supports provisioning Users, Groups, and memberships. It helps when a SaaS app maps groups to roles, yet **defines no universal expiration mechanism for arbitrary entitlements**.

A typical flow:

1. IAM approves `report.export` until 15:00.
2. Connector adds beneficiary to Group `finance-exporters` in SaaS.
3. SaaS maps membership to the role.
4. At expiration, a scheduler or trigger sends a member-removal call.
5. Connector reads back Group and role at the target.
6. If sessions, local grants, or API keys linger, the workflow handles them.

### 14.1. Expiring One Grant Is Not a Leaver Event

SCIM `User.active=false` fits lifecycle account deactivation. When only an export grant expires, **do not disable the entire account** if valid work permissions remain.

### 14.2. HTTP Success Does Not Prove Access Ended

HTTP 200/204 shows protocol acceptance, not that SaaS sessions, tokens, or caches updated. Perform readback or effective access checks per risk level.

### 14.3. SCIM Differs From SSO

SSO/OIDC/SAML authenticates and federates sign-in; SCIM syncs identities/groups. A user may sign in via SSO yet be denied `report.export` by the API because the entitlement expired.

## 15. Auto-Expiry and Layered Revocation

| Mechanism | Benefit | Limitation |
|---|---|---|
| Target native expiry | Target blocks role at deadline | Vendor-dependent and varies by session behavior |
| Runtime PDP/PEP check | Blocks immediately at `validUntil` | Requires reliable data and clocks |
| Scheduler removing role/group | Automates target revocation | May lag, time out, or fail |
| Event-driven revocation | Stops access on ticket close, Mover, Leaver | Events can drop or arrive out of order |
| Token/session controls | Limits stale claim usage | Does not replace resource authorization |
| Reconciliation | Catches drift and residual access | Not real-time blocking |

### 15.1. Cleanup Job Idempotency

Revocation jobs may retry after timeouts. Repeated execution must never re-grant permissions, delete unrelated valid grants, or mark `VERIFIED` before inspecting the target.

### 15.2. A Standalone Scheduler Can Be Too Slow

If a scheduler runs hourly, a grant expiring at 15:00 might stay live until 16:00. For sensitive actions, use runtime cutoffs, native expiry, or compensating controls.

### 15.3. When the Target Is Unresponsive

Never treat access as actually ended merely because the portal displays `EXPIRED`. Mark `PENDING_VERIFICATION`/`PARTIAL` with owner, deadline, alerting, and risk mitigation.

### 15.4. Temporary Access Can Spawn Long-Lived Access

A `role.assign` or `document.share` grant can create roles, API keys, or share links that outlive the parent grant. Managing **secondary grants** and derived resources is part of expiration design.

## 16. Extension, Renewal, and New Requests

A user holding access until 15:00 requests at 14:55 to extend until 17:00. Renewal is not merely editing a timestamp; re-evaluate:

1. Is the business purpose/ticket still valid?
2. Is the beneficiary still active and eligible?
3. Does the prior approver still hold authority?
4. Have action, resource, or tenant changed?
5. Would it exceed maximum/cumulative duration or renewal limits?
6. Are there Mover, Leaver, or SoD conflicts?
7. How will target/session/token mechanisms reflect the new deadline?
8. Are the renewal decision and new grant version audited?

### 16.1. Renewals Do Not Grant Retroactive Access

A grant expires at 15:00; renewal approval arrives at 15:10. Never backdate history to claim continuous valid access during the unapproved 10-minute gap.

### 16.2. Preventing Infinite Renewal Chains

Back-to-back 30-minute grants effectively become standing privilege. Policy needs cumulative duration caps, renewal limits, fresh approvals, or access reviews.

### 16.3. Scope/Action Changes Require Re-Evaluation

Extending `report.read` differs from adding `report.export`. Switching targets from tenant A to B is not a simple time extension; it needs appropriate decisions and approvals.

### 16.4. Races Between Renewal and Revocation

Worker A runs Leaver revocation while Worker B processes a renewal. Transactional state transitions and optimistic versioning are required to stop resurrected permissions.

## 17. Early Revocation

An approved duration is a **maximum ceiling**, not a guaranteed entitlement until the end.

Early revocation triggers:

- Ticket completed.
- Data owner withdraws approval.
- Mover invalidates eligible role or assignment.
- Leaver, suspension, or contract end.
- Resource changes owner/tenant/classification.
- Device loses compliance or credential compromise suspected.
- Workload completes task or changes environment.
- SoD conflict arises.

### 17.1. Earliest Condition Wins

If approved for 60 minutes yet the ticket closes after 20 minutes and policy requires ending on completion, access must terminate at 20 minutes rather than waiting for TTL.

### 17.2. Verify State From Authoritative Sources

A browser-sent `ticket.status` field is no basis for permitting or revoking. Pull ticket and role states from authoritative sources with risk-appropriate freshness.

### 17.3. Incident Response Does Not Wait for Deadlines

For compromised accounts, execute urgent containment and revocation per policy without waiting for grant expiry.

## 18. Joiner: Employment Start and Contract End

Joiner creates identities, accounts, and baseline permissions per authoritative HRIS/HR sources.

~~~text
employmentStartAt = 2026-12-01T00:00:00+07:00
contractEndAt     = 2027-01-01T00:00:00+07:00
~~~

Accounts may be provisioned before day one, yet **sensitive permissions must not open prior to `effectiveFrom`** without an approved exception.

### 18.1. Baseline Roles Remain Subject to JML

A position-based role might lack a fixed expiration date, yet it must be revoked when employment ends or the user moves out of the eligible role.

### 18.2. Stable Source IDs

Emails/usernames can change or be recycled. Use identity IDs, tenants, target resource IDs, and reliable correlation to revoke the exact account.

### 18.3. Early Onboarding Exceptions

If reading onboarding guides prior to day one is needed, grant access strictly to those materials within an approved window—never open CRM/production just because the account exists.

## 19. Mover: Old Expiry Can Arrive Before Approval

An employee transfers from Finance to Operations while staying active.

| Entitlement | Before Mover | After Mover |
|---|---|---|
| `finance.viewer` | Old job permission | Revoke |
| `operations.viewer` | Not yet held | Grant per new role |
| `finance.handover.read` | Not yet held | May grant narrowly with expiry |
| `invoice.approve` | Held | Revoke if duties ended |
| `production.restart` | Not yet held | JIT only when needed |

### 19.1. Handovers Need Separate Scope and TTL

If only three documents are needed for a two-day handover, remove the broad Finance role and grant read access to those three documents under a separate approval and `validUntil`.

### 19.2. Do Not Wait for Old Grants to Expire Naturally

A Finance grant had 90 days left, yet Mover occurred after 10 days. When policy requires team-transfer revocation, revoke on the Mover date.

### 19.3. SoD During Overlapping Transitions

During handover, a user could simultaneously hold creation and approval roles; evaluate object/action conflicts and enforce exception controls.

### 19.4. Target App Readback

An IdP group may be removed while local SaaS roles or direct shares remain. Reconciliation must check actual permissions.

## 20. Leaver: Cutoff Does Not Wait for Grant Expiration

A user leaves prior to `approvedUntil`. Under active-account policies, entitlements must stop no later than Leaver `effectiveAt`.

~~~text
approvedUntil       = 2026-12-31T23:59:00+07:00
leaverEffectiveAt   = 2026-11-25T17:00:00+07:00
accessCutoff        = 2026-11-25T17:00:00+07:00
~~~

### 20.1. Multi-Layer Revocation

1. IdP/SSO blocks new authentication.
2. IAM deactivates grants and pending activations.
3. SCIM/APIs remove roles/groups or disable Users per lifecycle.
4. PAM/PIM terminates activations/sessions where supported.
5. Cloud IAM/databases/local ACLs and share links are reconciled.
6. Tokens/sessions/API keys handled per contract.
7. Readback at every at-risk target to close `VERIFIED`/`PARTIAL`.

### 20.2. Unexpired JWTs After Leaver

A valid signature and `exp` do not prove the user retains access. Early revocation requires appropriate entitlement status/revocation/session controls, not merely disabling the IdP.

### 20.3. Do Not Delete Business Assets With the Leaver

Essential documents, invoices, service accounts, or jobs should transfer ownership while preserving data and audits; revoking personal access is separate.

## 21. Guests, Partners, and Delegation

Guest access spans at least three lifecycles:

- Invitation validity: how long does the invite link work?
- Guest/account/partner relationship validity: is the relationship still valid?
- Resource entitlement validity: are per-resource grants unexpired?

**Invitation expiration does not automatically revoke access** for guests who already redeemed invites and hold accounts.

### 21.1. Sponsors and Owners

Guests require sponsors, purposes, tenants, classifications, end dates, access reviews, and revocation mechanisms.

### 21.2. Delegated Access Can End Early

A manager delegates payment approvals for one week; returning after three days allows revoking the delegation per policy. Delegates must never self-escalate permissions or extend deadlines.

### 21.3. Federation and Trust

New group claims from a partner IdP must not automatically grant internal tenant admin privileges. Require issuer/subject mapping, approval, and separate grant windows.

## 22. Access Validity for Service Accounts and Workloads

Workloads lack employee termination dates, yet still have **owners, tasks, environments, and trust/entitlement lifecycles**.

Example:

~~~text
principal = svc-backup-prod
action = object.read
resource = backup-bucket/tenant-a/prefix
credential = short-lived workload token
grantValidity = aligned to backup mission
owner = platform-backup-team
~~~

### 22.1. Token TTL Differs From Permission Lifetime

A 5-minute client credentials access token can be re-issued endlessly if the service principal retains a standing role. **Short-lived credentials do not prove time-bound grants.**

### 22.2. Rotation Does Not Replace Revocation

Rotating secrets/certificates blocks old credentials, yet does not remove the principal's role on APIs/buckets. Manage credential validity and entitlement validity separately.

### 22.3. When a Workload Owner Becomes a Leaver

Do not immediately delete a critical backup job just because its managing engineer left. Hand over ownership, revoke personal permissions, and review service principals/trusts/grants per policy.

### 22.4. SCIM Does Not Manage All Non-Human Identities

Service principals, cloud IAM roles, certificates, API keys, and workload federations typically have dedicated lifecycle APIs. Never treat disabling a SCIM User as proof all workload access stopped.

## 23. Break-Glass and Duration-Override Exceptions

Break-glass is a prepared emergency path when normal authentication/provisioning is unavailable or unsuitable for urgent crises.

Requirements:

- Explicit activation criteria and authority.
- Narrowest feasible scope to rescue the resource.
- Protected credentials with assigned owners.
- Independent alerting, auditing, and post-review.
- Session/command evidence where infrastructure allows.
- Credential rotation/revocation afterward.
- Periodic testing of usability during primary IdP/PAM outages.
- Preventing emergency accounts from becoming unmonitored standing admins.

### 23.1. Avoid Circular Dependencies

During an IdP outage, a break-glass mechanism relying on that same IdP to issue tokens will fail. Backup paths may need independent channels, yet still require proper safeguards.

### 23.2. Never Use Exceptions to Bypass maxDuration Permanently

Exceptions extending access beyond policy require owners, risk approval, new deadlines, and revocation plans. Never call standing admin a "temporary exception" without a cutoff.

### 23.3. Do Not Assume All Break-Glass Auto-Expires

Native expiration depends on the platform. Where absent, document and execute real operational locking/rotation/post-review rather than claiming automatic expiration.

## 24. Delayed Events, Retries, State Machines, and Race Conditions

In distributed systems, events arrive out of order, duplicate, or lag.

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM Event Processor
    participant T as Target
    HR->>IAM: Mover version 101
    HR->>IAM: Leaver version 102
    IAM->>T: Revoke per state version 102
    T-->>IAM: Ack
    Note over IAM: Retried Mover version 101 arrives late
    IAM->>IAM: Check sourceVersion and desired state
    IAM-->>IAM: Discard stale event
    IAM->>T: Read back permissions
    T-->>IAM: Actual state
~~~

### 24.1. Scheduled Activation After Leaver

A request was `APPROVED` yesterday, scheduled active tomorrow. If the beneficiary becomes a Leaver today, the job must re-verify eligibility rather than activating on stale approval.

### 24.2. Competing Renewal and Revocation

Worker A revokes due to expiry while Worker B processes a renewal. Without transactional state transitions and optimistic versioning, access can resurrect or corrupt history.

### 24.3. Cache and Replica Lag

PDPs might read roles/contracts from stale read replicas or caches. For high-risk actions, enforce freshness requirements, invalidation, source versions, or suitable consistency levels.

### 24.4. Idempotent Processing

Retrying the same revocation must not create new roles or delete unrelated valid grants. Use explicit `grantId`, `eventId`, target identity, and tenant namespaces.

### 24.5. Time-of-Check to Time-of-Use

If an API verifies validity at 14:59:59 yet executes a sensitive mutation at 15:00:05, define **when validity must hold** and enforce transactional checks or versioning/fencing for critical mutations.

## 25. Implementation Examples: Policy, Java, and SQL

### 25.1. Illustrative Policy

~~~yaml
accessRequestPolicy:
  id: finance-export-timebound
  version: "2026-11-v5"
  entitlement: report.export
  resourceScope: finance-reports/tenant-a
  requireBusinessReason: true
  requireDataOwnerApproval: true
  disallowSelfApproval: true
  maximumDurationHours: 48
  enforceWindowAtRequest: true
  onTicketClosed: REVOKE_EARLY
  onMoverEligibilityLoss: REVOKE
  onLeaver: REVOKE_IMMEDIATELY
  onExpiry: REVOKE_AND_VERIFY
  onVerificationFailure: PARTIAL_AND_ESCALATE
~~~

This is an instructional schema, not a specific IAM product configuration. Verify native expiry, session revocation, and SCIM group sync capabilities per vendor.

### 25.2. Approval and Provisioning Pseudocode

~~~text
function approveAndActivate(request):
    subject = identityStore.getCurrent(request.beneficiaryId)
    resource = trustedResourceCatalog.get(request.resourceId)
    policy = policyStore.forAction(request.action, resource)

    if subject.status != ACTIVE:
        return DENY
    if not policy.eligible(subject, request):
        return DENY
    if violatesSoD(subject, request):
        return DENY

    approval = approvalStore.verifyExactRequest(request)
    if not approval.valid:
        return DENY

    effectiveFrom = computeAllowedStart(request, approval, subject, policy)
    effectiveUntil = computeAllowedEnd(request, approval, subject, policy)
    if effectiveFrom >= effectiveUntil:
        return DENY

    grant = grantStore.createVersionedGrant(
        subjectId=subject.id,
        action=request.action,
        resourceId=resource.id,
        validFrom=effectiveFrom,
        validUntil=effectiveUntil,
        lifecycleVersion=subject.lifecycleVersion
    )

    if trustedClock.now() >= grant.validUntil:
        return DENY

    target.applyGrantIdempotently(grant)
    if not target.verifyExpectedEffectiveAccess(grant):
        grantStore.markPartial(grant.id)
        return PARTIAL

    grantStore.markActive(grant.id)
    return ACTIVE_WITH_AUDIT
~~~

### 25.3. Runtime API Pseudocode

~~~text
function authorize(request):
    principal = verifyTrustedPrincipal(request)
    resource = loadTrustedResource(request.resourceId)
    grant = entitlementStore.findApplicable(
        principal.id, request.action, resource.id, resource.tenantId
    )

    if grant is NONE:
        return DENY

    now = trustedClock.now()
    if principal.status != ACTIVE:
        return DENY
    if now < grant.validFrom or now >= grant.validUntil:
        return DENY
    if grant.revoked or grant.state != ACTIVE:
        return DENY
    if not grant.approvalStillValid:
        return DENY
    if not evaluateRBAC_ABAC_SoD(principal, request.action, resource):
        return DENY

    return PERMIT_WITH_AUDIT_CONTEXT
~~~

This is pseudocode; real implementations must address concurrency, transactions, TOCTOU, stale sessions/claims, and fresh entitlement sources.

### 25.4. Java: Half-Open Access Window

~~~java
import java.time.Clock;
import java.time.Instant;

public record AccessWindow(Instant validFrom, Instant validUntil) {
    public AccessWindow {
        if (validFrom == null || validUntil == null
                || !validFrom.isBefore(validUntil)) {
            throw new IllegalArgumentException("Invalid access window");
        }
    }

    public boolean contains(Instant now) {
        return !now.isBefore(validFrom) && now.isBefore(validUntil);
    }

    public boolean activeNow(Clock clock) {
        return contains(Instant.now(clock));
    }
}
~~~

This Java code checks only the time window. It does not by itself protect APIs, authenticate principals, or enforce SoD or roles. Use an injected `Clock` for boundary tests rather than changing production system clocks.

### 25.5. SQL: Querying Valid Grants

~~~sql
SELECT grant_id, subject_id, resource_id, action
FROM access_grants
WHERE subject_id = :trustedSubjectId
  AND resource_id = :trustedResourceId
  AND tenant_id = :trustedTenantId
  AND action = :requestedAction
  AND status = 'ACTIVE'
  AND revoked_at IS NULL
  AND valid_from <= :trustedNow
  AND valid_until > :trustedNow;
~~~

Parameters must come from trusted principal/resource lookups. This SQL does not replace SoD, classification, approval authority, tenant policy, or other resource controls.

## 26. Auditing Duration and Revocation Evidence

Audits must answer: **Who requested what permission, who approved, when was it valid, where was it used, and when was it actually blocked?**

Useful fields:

- Request ID, grant ID, beneficiary, requester, and approver.
- Entitlement/action, target application, tenant/resource scope.
- Business reason/ticket, policy version, and approval evidence.
- Requested/approved/effective windows.
- Provisioning timestamp and grant readback result.
- Expiration timestamp, revoke command, and target-enforced revocation timestamp.
- Verification status, exceptions, correlation ID, and assigned owner.
- JML event/source version if modified by Mover or Leaver.

**Illustrative** JSON example:

~~~json
{
  "eventId": "ACCESS-WINDOW-2026-006",
  "requestId": "AR-2026-006",
  "grantId": "GRANT-8821",
  "principalRef": "employee-1042",
  "target": "finance-saas/tenant-a",
  "entitlement": "report.export",
  "resourceScope": "finance-report-2026-Q4",
  "requestedUntil": "2026-12-01T00:00:00+07:00",
  "approvedUntil": "2026-11-28T00:00:00+07:00",
  "effectiveUntil": "2026-11-28T00:00:00+07:00",
  "approvalRef": "APR-2094",
  "policyVersion": "access-ttl-v5",
  "revocationReason": "APPROVED_WINDOW_EXPIRED",
  "revokeRequestedAt": "2026-11-28T00:00:02+07:00",
  "targetVerifiedAt": "2026-11-28T00:00:10+07:00",
  "finalState": "VERIFIED_CLOSED",
  "correlationId": "AUDIT-2841"
}
~~~

Never log access tokens, refresh tokens, passwords, API secrets, OTPs, or unnecessary user details. Audits need read access controls, retention, and tamper detection.

### 26.1. Workflow States to Distinguish

| State | Achieved | Not Automatically Guaranteed |
|---|---|---|
| `REQUESTED` | Request received | Not yet approved |
| `APPROVED` | Scope and window accepted | Target provisioned |
| `SCHEDULED` | Waiting until `effectiveFrom` | Access usable yet |
| `PROVISIONING` | Provisioning in progress | Access effective |
| `ACTIVE` | Evidence of accurate scoped grant | Permanently eligible |
| `REVOKING` | Revoking | Access lost |
| `EXPIRED_PENDING_VERIFICATION` | Deadline passed | Target blocked |
| `VERIFIED_CLOSED` | Evidence shows targeted access blocked | User's other valid access also removed |
| `PARTIAL/ESCALATED` | Unhandled or unverified path remains | Process complete |

### 26.2. KPIs and SLOs

| Metric | Purpose |
|---|---|
| Share of grants with `effectiveUntil` | Duration governance coverage |
| Requests exceeding `maxDuration` | Policy and requester behavior |
| Renewals with proper approval | Prevents unauthorized extensions |
| Approval-to-activation latency | Business responsiveness |
| **Expiry-to-enforced lag** | Measures post-deadline residual access |
| `VERIFIED_CLOSED` rate | Verification quality |
| Oldest `PARTIAL` / pending | Tracks unresolved risk |
| Grants active post-Mover/Leaver violating policy | Detects stale access |
| Workload grants lacking owners | Non-human risk |
| Direct grants/share links outside window | Forgotten secondary paths |

A dashboard showing 100% `EXPIRED` means nothing if targets still allow actions past the deadline.

## 27. Case Study: Report Export Access for Audit

### 27.1. Context

An enterprise runs a financial reporting app on tenant A. Employee An needs to export Q4 reports for an audit. Data Owner Binh holds approval authority.

The initial request asks to export all reports for 30 days. Policy restricts access to one specific report set for at most five days.

### 27.2. Request Processing

1. An submits a request linked to ticket `AUDIT-2841`, resource, and requested window.
2. IAM verifies An is active, in the right tenant/department, role, and SoD.
3. Binh approves the exact report set until start of day Nov 28 in the business timezone.
4. IAM computes the effective window from approval, policy, and assignment.
5. Connector provisions the entitlement; readback verifies target role/scope.
6. API evaluates time, tenant, and report instance on every export.
7. At deadline or ticket closure, IAM revokes the entitlement.
8. Check local roles, groups, tokens/sessions, and remaining rights per risk.
9. If target blocks per policy, close `VERIFIED`; otherwise keep `PARTIAL` and escalate.

### 27.3. Event A: An Moves on Nov 25

An transfers to another department and no longer has audit duties. The grant must revoke early when Mover ends eligibility rather than remaining until `approvedUntil` on Nov 28.

### 27.4. Event B: SaaS Processes Revocation Slowly

IAM sends remove at 00:00 on Nov 28, yet SaaS allows exports until 00:07. Report the seven-minute lag rather than backdating when the target blocked access.

### 27.5. Event C: Requesting Extension

An requests an extension until Dec 1. The system must re-evaluate eligibility, business reason, maximum duration, approval, and data classification rather than arbitrarily editing grant history.

### 27.6. Lesson

A safe validity period requires enforcement end-to-end across **request → approval → grant → runtime enforcement → revoke → verification**. Missing any link creates residual access.

## 28. Access Validity Test Matrix

| Scenario | What to Verify |
|---|---|
| Missing `validUntil` when required by policy | No indefinite grant |
| `requestedUntil` exceeds maximum | Capped or rejected |
| `approvedUntil` shorter than requested | Does not exceed approval |
| Contractor `contractEnd` arrives earlier | Cut off at contract boundary |
| Requester differs from beneficiary | Delegated request authority checked |
| Action/scope edited post-approval | Old approval rejected |
| Request prior to `validFrom` | Denied |
| Request exactly at `validFrom` | Proceeds to authorization checks |
| Request immediately before `validUntil` | Allowed if other policies pass |
| Request exactly at `validUntil` | Denied |
| Request after `validUntil` | Denied |
| Date-only input with business timezone | Converted to exact boundary |
| API clock skewed | Does not extend access against policy |
| JWT still valid past grant end | Old entitlement unusable |
| SSO session still active | Only still-valid access usable |
| SCIM remove returns 200 yet role persists | `PARTIAL` and readback |
| Group removed yet local role stays | Residual access detected |
| Valid baseline role still grants read | Unrelated access not deleted |
| Mover loses eligibility | Early revocation |
| Leaver prior to scheduled activation | Never provisioned |
| Stale Mover event arrives after Leaver | Never re-grants |
| Renewal approved after expiry | Never backdated |
| Two workers revoke same grant | Idempotent |
| PDP caches `PERMIT` past `validUntil` | Disallowed |
| Resource changes tenant/owner | Authorization re-evaluated |
| Short workload token yet standing role exists | Uncapped grant detected |
| Share link persists past grant expiry | Secondary access path handled |
| Target outage during revocation | `PENDING`/`PARTIAL`, owner, containment |
| One target verified, another unverified | Not marked fully `VERIFIED` |
| Valid time, scope, approval | Exact action allowed and audited |

### 28.1. Boundary Testing

Test just before `validFrom`, exactly at `validFrom`, just before `validUntil`, exactly at `validUntil`, and after `validUntil`. Combine with stale tokens, cached `PERMIT`, delayed Mover/Leaver events, and overlapping grants.

### 28.2. Never Alter Production Clocks

Use an injected clock/time provider or controlled test environments with approved test accounts and data. Never simulate expiry by tampering with production host clocks.

### 28.3. Verify Real Access

Do not assert solely against `status = EXPIRED` in a database; verify APIs, target roles, groups, sessions/credentials, and related paths. A single 403 does not prove every access path is closed.

## 29. Common Misconceptions

**"RequestedUntil is the allowed end time."** No; approval, policy caps, contracts, and JML can shorten it.

**"APPROVED equals ACTIVE."** No; the target may be unprovisioned or scheduled.

**"EXPIRED in the portal means completely revoked."** Not if sessions, local roles, JWTs, or direct grants persist.

**"JWT exp is the entitlement expiration."** Those are distinct concepts and can have different lifetimes.

**"SSO logout suffices for revocation."** Not by default for SaaS sessions or local logins.

**"Expiring export means disabling the whole User."** Not if other valid job entitlements remain.

**"Renewal just bumps a timestamp."** Requires checking eligibility, scope, approval, policy, and SoD.

**"Baseline roles don't need JML."** Standing roles must still update when employees change roles or leave.

**"A single 403 proves all access ended."** Not if share links, API keys, alternate endpoints, or direct roles exist.

**"Short duration equals least privilege."** A short-lived global-admin grant can still be overly broad.

**"MFA keeps a grant valid longer."** Authentication assurance does not alter entitlement lifetime.

**"Retrying events is always safe."** Replaying old events can re-grant access without lifecycle versions and desired-state checks.

## 30. Checklist for Designing Time-Bound Access Requests

1. **Identity:** Are requester and beneficiary verified with stable IDs?
2. **Target:** Are app, tenant, environment, resource, and entitlement explicit?
3. **Purpose:** Are ticket/purpose, owner, and evidence captured?
4. **Requested window:** Do `from`/`until` have clear timezones and semantics?
5. **Maximum duration:** Does policy cap duration by risk tier?
6. **Approval:** Right approvers and approved window?
7. **SoD:** Are self-approval and conflicting roles blocked?
8. **Effective window:** Are all applicable constraints computed?
9. **Missing data:** Is `null` prevented from granting infinite access?
10. **Boundary:** Is `[from, until)` enforced accurately?
11. **Scheduled activation:** Is early activation prevented?
12. **Provisioning:** Is `ACTIVE` access read back from the target?
13. **RBAC:** Are groups, inherited roles, and direct grants evaluated?
14. **ABAC:** Are subject, tenant, resource, action, and time enforced?
15. **Token/session:** Can JWTs, SSO, or PAM outlive the entitlement?
16. **SCIM:** Are only intended memberships/roles removed without accidental disablement?
17. **Auto-expiry:** Do native expiry/runtime checks/schedulers meet SLAs?
18. **Fail-safe:** Do PDP/target outages fail closed for sensitive access?
19. **Early revoke:** Do ticket close, Mover, Leaver, and compromise trigger revocation?
20. **Renewal:** Are re-approval, cumulative caps, and anti-endless-renewal enforced?
21. **Clock:** Are UTC/offsets/timezones, DST, and clock skew handled?
22. **Events:** Are retries, out-of-order events, lifecycle versions, and idempotency handled?
23. **Source freshness:** Are employment status, entitlements, and approvals fresh enough?
24. **Multi-tenant:** Do caches/mappings/namespaces prevent cross-tenant mixing?
25. **Workload:** Do principals, credentials, trusts, and grants have owners and lifecycles?
26. **Break-glass:** Are exceptions monitored and post-reviewed?
27. **Secondary grants:** Are API keys, share links, and delegated rights reviewed?
28. **Verification:** Is effective access verified removed at the target?
29. **Partial:** Do unresolved items have owners, SLAs, escalation, and containment?
30. **Audit:** Are requested/approved/effective/enforced/verified timestamps and policy version logged?
31. **Metrics:** Are expiry lag, unresolved grants, and residual access tracked?
32. **Tests:** Are boundaries, stale tokens, role overlap, outages, and race conditions tested?

---

**Key Takeaways:** **An access validity period in an Access Request is an approved and enforced effective window**, not merely a date written on a ticket. Distinguish **requested, approved, effective, enforced, and verified times**, while bounding by **subject–action–resource–tenant**, policy, and **Joiner–Mover–Leaver**. Combining **IdP/SSO, SCIM, RBAC/ABAC, token/session controls, auto-expiry, renewal policies, reconciliation, and auditing** ensures access is **granted on time and stops working once its basis expires**, reducing **residual access**.

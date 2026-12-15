# Approval Timeout in IAM: Controlling Approval Deadlines, Escalation, and Safe Provisioning

## 1. What Is Approval Timeout?

In **Identity and Access Management (IAM)**, an **approval workflow** is the sequence of steps verifying, reviewing, and recording decisions on a request to grant, modify, extend, or revoke access. **Approval timeout** is the situation where **a step or the entire approval process fails to receive a valid decision before the specified deadline**.

For example, employee An requests the **`ReportEditor`** role for project Atlas at 09:00. Policy requires the resource owner to respond within two business days, yet no decision arrives by the deadline. The system triggers an **approval timeout**; it must never treat silence as consent.

Approval timeout has two sides:

- **Operational:** the employee lacks needed permissions, delaying project progress or stalling requests.
- **Security:** poor timeout handling can bypass approvals, grant overly broad permissions, allow unauthorized approvers to decide, or re-grant revoked access.

In the **Joiner–Mover–Leaver (JML)** lifecycle, timeouts can delay Joiner readiness, leave Movers without new permissions or with unaddressed old permissions, and stall Leaver-related tasks. However, **mandatory access revocation after Leaver must never depend on someone responding to a normal access request**.

Principle to remember:

> **Without a valid approval, access must never be auto-granted solely because the wait deadline expired.** Timeouts must lead to a pre-defined state transition, escalation, reassignment, denial/expiry, or governed exception, fully audited.

## 2. Distinguishing Timeout from Common Workflow States

| Situation | Meaning | Can new access be granted? |
| --- | --- | --- |
| **PENDING_APPROVAL** | Awaiting review from an authorized person | Not yet; unless a separate policy branch already holds independent approval basis |
| **APPROVAL_TIMEOUT** | Step/request deadline passed without a valid decision | Never automatically solely due to timeout |
| **ESCALATED** | Routed to a policy-authorized tier | Not yet; awaits the new decision |
| **REASSIGNED** | Review task handed to a valid alternate | Not yet; grant depends on a valid decision |
| **APPROVED** | Approval decision recorded for exact role/scope/duration | May proceed to provisioning after revalidation |
| **REJECTED** | Authorized person denied | No |
| **EXPIRED/CANCELLED** | Request no longer valid or cancelled | No; new request needed if valid need persists |
| **PROVISIONING_TIMEOUT** | Approved, yet applying access at target timed out | Does not mean access was not granted; must read back |
| **ACCESS_EXPIRED** | Previously granted permission reached expiration | Must revoke/block per policy; distinct from approval timeout |

**Timeout is an observed event/point in time, not necessarily a terminal state.** One system may record an **`APPROVAL_TIMED_OUT`** event and move the workflow to **`ESCALATED`**; another marks **`EXPIRED`** after a grace window. Explicit **state machines and state contracts** are required.

Do not confuse the **deadline for the approver to respond** with the **duration of the granted role**. A permission may already be approved and scheduled to start tomorrow, while the approval deadline occurred earlier.

## 3. Who Is Involved When an Approval Times Out?

| Actor/component | Role |
| --- | --- |
| **Requester** | Creates access request, states assignment and required duration |
| **Beneficiary** | Person or workload receiving access; may differ from requester |
| **Manager** | Confirms business need and priority within authority |
| **Resource owner** | Decides access for resources they own |
| **Sponsor** | Accountable for contractor/partner needs where applicable |
| **Security/IGA approver** | Evaluates privileges, SoD, sensitive data, or exceptions |
| **Backup approver/delegate** | Handles review when validly delegated |
| **IAM workflow engine** | Manages deadlines, state, notifications, escalation, and auditing |
| **Provisioning connector** | Provisions access only when valid decisions and conditions still hold |
| **IdP, SCIM target, API/PEP** | Maintains accounts, groups, roles, and effective permissions at enforcement points |

**Requesters are not automatically approvers; approvers cannot self-grant access; provisioning actors must not alter decision content.** This Segregation of Duties prevents timed-out requests from becoming an uncontrolled path to grant access.

If an approver departed, changed teams, or lost approval rights, the workflow must **re-resolve an authorized person** rather than arbitrarily routing to an administrator account.

## 4. Types of Deadlines to Distinguish

A workflow may track multiple distinct clocks:

| Deadline | Calculation basis | Meaning |
| --- | --- | --- |
| **Step approval deadline** | Starts when a step is assigned to an approver | Decision deadline for that step |
| **Overall request deadline** | From valid request intake or policy-defined anchor | Time limit for the entire workflow |
| **Escalation deadline** | After pending step reaches reminder/escalation threshold | When to route to new owner or next level |
| **Business need-by** | Date user needs to begin using permissions | Business priority; does not replace approval |
| **Approved access start/end** | Usage window approved by policy and approver | When access activates and must terminate |
| **Provisioning SLA** | After valid grant decision | Time limit for connector to apply target access |
| **Revocation cutoff** | Deadline to block access after Mover/Leaver/expiry | May take higher priority than routine requests |

For example, a Reader role may have **`step approval deadline = 1 business day`**, **`overall deadline = 3 business days`**, and **`access end = after 30 days`**. Those are **three distinct conditions**, not the same timestamp.

An **SLA** is a service-level commitment to service recipients; an **OLA** is an operational agreement among internal teams supporting the SLA. Individual approver reminder timers are often OLAs/step timers, whereas completing the access request may be measured against a broader SLA. Exact terminology follows organizational service contracts.

## 5. State Structure for Approval Timeout

A state machine should separate **pending**, **decided**, **escalated**, **expired**, and **provisioning** states. Example:

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VALIDATING
    VALIDATING --> PENDING_APPROVAL: Eligibility valid
    VALIDATING --> REJECTED: Conditions failed
    PENDING_APPROVAL --> APPROVED: Valid approver consents
    PENDING_APPROVAL --> REJECTED: Valid approver denies
    PENDING_APPROVAL --> TIMED_OUT: Step deadline passed
    PENDING_APPROVAL --> CANCELLED: Authorized cancellation
    TIMED_OUT --> ESCALATED: Escalation rule
    TIMED_OUT --> EXPIRED: Request expired
    ESCALATED --> PENDING_APPROVAL: Assign new step / new deadline
    ESCALATED --> REJECTED: Authorized person denies
    ESCALATED --> EXPIRED: Overall deadline passed
    APPROVED --> PROVISIONING: Revalidation succeeded
    APPROVED --> CANCELLED: Conditions no longer valid
    PROVISIONING --> VERIFIED: Target readback and access test pass
    PROVISIONING --> PARTIAL: Insufficient verification
    PARTIAL --> VERIFIED: Remediated and verified
    PARTIAL --> CANCELLED: Cancelled per proper process
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    VERIFIED --> [*]
~~~

This is an **illustrative state machine**, not a mandatory standard diagram. In practice, **`TIMED_OUT`** may be solely an event, transitioning directly from **`PENDING_APPROVAL → ESCALATED`**. With parallel steps, separate the state of **individual approval tasks** from the **overall request**.

Key invariants:

1. **`APPROVED`** arises strictly from a valid decision or an independently approved auto-approval policy.
2. **`TIMED_OUT`, `ESCALATED`, and `REASSIGNED`** never grant entitlements on their own.
3. Requests already **`CANCELLED`/`EXPIRED`/`REJECTED`** must never reopen via late callbacks.
4. Workflows must recheck **employment, role, scope, tenant, SoD, and policy** before provisioning.
5. Terminal states must be handled consistently so race conditions never leave a request both `APPROVED` and `EXPIRED`.

## 6. Choosing Timeout Policies by Risk Tier

Do not apply identical timeout behavior to every permission type.

| Request type | Example | Reasonable timeout policy to consider |
| --- | --- | --- |
| **Baseline/low-risk** | Internal app read access within approved role | Reminders, route to manager/resource owner, expire if unacted |
| **Moderate-risk** | Editing project documents | Escalate to backup approver and enforce total time limit |
| **High-risk** | Exporting sensitive data | No auto-approve; escalate to proper data/security owner |
| **Privileged** | IAM administrator, production deploy | Fail-closed, PAM/SoD, and mandatory independent decisions |
| **Cross-tenant** | Reading data of another legal entity | Require right owner per scope; timeout never skips owner |
| **Contractor** | Contracted third-party access | Deadline never exceeds sponsorship/contract end date |
| **Emergency access** | Handling severe incidents | Use dedicated break-glass/JIT playbook; never silently auto-approve |

Policy may allow **auto-approval** for certain baseline permissions **when conditions are pre-evaluated, registered in policy, and approved at a governance level**. Yet **"anyone silent for 48 hours grants admin"** is a dangerous flaw, not valid auto-approval.

Before configuring timeouts, answer: **which resources does the role access, how sensitive is the data, which approvers hold authority, are there SoD rules, and what business impact occurs if unapproved?**

## 7. Computing `dueAt`: Calendar Time, Business Days, and Timezones

**Deadlines** must be expressed unambiguously, not just an un-united number "48." Typical variables:

- **`startedAt`:** timestamp when task activated/assigned to approver.
- **`durationPolicy`:** 4 business hours, 24 continuous hours, or two business days.
- **`calendarId`:** working calendar applicable to the approver or service.
- **`timezone`:** operational/display timezone of the calendar.
- **`holidays`:** approved holiday dates on the calendar.
- **`pause/resume policy`:** which states stop the clock and who is permitted.
- **`dueAt`:** absolute computed timestamp for system comparison.
- **`overallDueAt`:** hard deadline for the entire request, if any.

**Hypothetical illustrative** example: a task is assigned at **16:00 Friday**, policy **4 business hours**, working hours 09:00–17:00 Monday–Friday, no holidays in range. One business hour remains on Friday, so the remaining three roll over to Monday, yielding **`dueAt = 12:00 Monday`** in the calendar's timezone—**not 20:00 Friday**.

For multinational organizations, a requester in Vietnam and a resource owner in another region may follow **different working calendars**. Specify which calendar governs the timer; UIs can display local user timezones while the backend stores **instants with offset/UTC**. Never add "2 days" as 48 hours when policy states **two business days**.

### Sample Deadline Rule

~~~text
deadlinePolicy:
  trigger: STEP_ACTIVATED
  duration: 2
  unit: BUSINESS_DAYS
  calendarId: approver-business-calendar
  timezone: Asia/Ho_Chi_Minh
  firstReminderBeforeDue: 4 BUSINESS_HOURS
  maxEscalationAttempts: 2
  maxOverallDuration: 5 BUSINESS_DAYS
  terminalAction: EXPIRE_WITHOUT_GRANT
~~~

This is an **example config**; workflow engines differ in representation. If holidays or calendars are updated mid-flight, define a policy on **preserving locked `dueAt` vs. recalculating**, log calendar versions, and notify stakeholders.

## 8. When to Start and Reset the Clock

Accurate timeouts require knowing **when the clock starts**:

| Event | Should timer start/reset? |
| --- | --- |
| Request created in `DRAFT` | Usually no |
| Request `VALIDATED` and first step assigned | Usually yes |
| Approver opens UI to view | Must not auto-reset deadline |
| Approver requests additional info | Depends on pause/clarification policy |
| Requester supplies requested info | May resume or start a defined fresh deadline |
| Approver delegates validly | May keep `dueAt` or set new deadline, per policy |
| Escalation to next tier | May start new step timer, still bounded by `overallDueAt` |
| System restart/redeploy | Must never extend deadlines |
| Workforce event invalidates request | Cancel/deny per policy; do not wait for timer |

A common bug is **every worker retry or user refresh pushing deadlines forward**, causing requests never to time out. Deadlines must persist in durable state with version binding.

**Pausing the clock** should occur only for workflow-defined reasons, such as awaiting mandatory requester documentation; every pause/resume requires actor, reason, timestamp, policy, and total cap so requesters cannot abuse it to drag approvals indefinitely.

## 9. Pre-Deadline Reminders: Notification Is Not Approval

Systems may send reminders at 50% elapsed time, four hours before due, or per policy. Content should help the approver see:

- **Request ID, beneficiary, role, target, tenant, scope, and business justification**.
- Active deadline, timezone, and risk tier.
- Secure link to an authenticated approval interface.
- Permitted options: **Approve, Reject, Request clarification**.
- Overdue consequences: escalation, expiry, or rerouting.

Never put **credentials, access tokens, passwords, or sensitive HR data** in email/chat alerts. If alerts include quick-approve buttons, the action must enforce **authentication, anti-spoofing, request/version binding, and approver authorization**.

**Successfully sending a reminder does not prove the approver read it or holds decision authority.** Systems should log notification attempts and observable delivery status, yet final outcomes must come solely from valid approval events.

### Avoiding Notification Storms

Workers may retry on network errors; enforce idempotency and rate limits on reminders. Never send hundreds of emails per minute because a deadline scanner picks up the same task repeatedly. For repeated escalations, enforce **max attempt policies and next-tier contact channels**.

## 10. Escalation: Routing Upward When Unanswered

**Escalation** moves a task to a higher-authority actor/group or designated alternate when a deadline is missed. It does not substitute for an approval decision.

Example:

~~~mermaid
flowchart TD
    R["Valid access request"] --> A["Manager approval<br/>dueAt = T1"]
    A -->|"Approve"| O["Resource owner approval<br/>dueAt = T2"]
    A -->|"Reject"| X["Rejected"]
    A -->|"T1 overdue"| M["Escalation backup manager"]
    M -->|"Valid Approve"| O
    M -->|"Overdue again"| E["Expire per overall deadline"]
    O -->|"Approve"| P["Revalidate and Provision"]
    O -->|"Reject"| X
    O -->|"Timeout"| S["Escalate to valid resource owner delegate"]
    S -->|"Valid decision"| P
    S -->|"No authority / overall expired"| E
~~~

Escalation policy must define:

1. **Trigger:** `stepDueAt`, `overallDueAt`, or an OLA threshold.
2. **Target:** backup approver, skip-level manager, owner group, or authorized governance team.
3. **Authority:** is the recipient genuinely permitted to approve that role/tenant/data classification?
4. **Decision semantics:** is the prior step closed or concurrent; which decision governs?
5. **New deadline:** does step time extend while preserving hard overall deadline?
6. **Notifications:** who is alerted, and when does incident prioritization apply?
7. **Audit:** store escalation chain and receiving actor.

**Escalation does not mean auto-approve**. A skip-level manager may hold **coordination authority** without being the **data owner** for sensitive data access. When no valid approver exists, the proper state is **`BLOCKED`/`EXPIRED`/`NEEDS_APPROVER`**, never temporary admin access.

## 11. Delegation and Reassignment: Never Lose Authority Checks

**Delegation** is governed approval substitution; **reassignment** is handing a task to someone else. They differ:

- **Pre-configured delegation:** resource owner registers a substitute during vacation with explicit role/tenant scope and timeframe.
- **Workflow reassignment:** system moves tasks because an approver is on leave, departed, lost rights, or timed out.
- **Tiered escalation:** task routes to a policy-defined alternate approver group/role.

Someone reassigned a task **does not automatically gain approval authority** unless listed as authorized. Verify:

| Criterion | Question |
| --- | --- |
| **Identity** | Is the delegate authenticated and active? |
| **Authority scope** | Do they hold approval rights for this role, tenant, and classification? |
| **SoD** | Is the delegate the requester or beneficiary barred from self-approval? |
| **Delegation validity** | Is the delegation within its approved timeframe? |
| **Original approval step** | Is the old step closed or still open concurrently? |
| **Audit provenance** | Who delegated, who reassigned, who made the final decision? |

When an approver becomes a **Leaver**, their approval tasks must be locked and transferred to a currently authorized person. Never accept clicks from an old email merely because the URL still works.

## 12. Multi-Stage Approval: Step Timeout Is Not Workflow Timeout

Sensitive requests may require **manager → resource owner → security/PAM owner**. Steps may run **sequentially** or **in parallel**, each with its own deadline.

### Sequential Approval

In sequential steps, downstream steps normally do not start until upstream steps yield valid decisions. If manager approval times out, escalate the manager step; never jump straight to resource owner when policy mandates both.

### Parallel Approval

For example, a sensitive export role requires both **resource owner** and **security approver** concurrently:

| Resource owner | Security approver | Outcome when both required |
| --- | --- | --- |
| Approve | Approve | May proceed after revalidation |
| Approve | Pending | Keep waiting |
| Approve | Timed out | Escalate/expire security branch; do not grant |
| Reject | Approve | Reject per policy |
| Approve | Reject | Reject |
| Timed out | Timed out | Incomplete approvals; do not grant |

If one branch **Rejects**, the engine must define whether to close remaining tasks or retain them for audit. For n-of-m quorums, written policy must specify **who is eligible to join quorum**; never count an Approve from someone lacking authority.

**Overall completion deadlines** must bound the entire request so repeated escalations cannot extend individual steps indefinitely.

## 13. SoD: Timeouts Must Never Bypass Independent Reviewers

**Separation of Duties (SoD)** prevents one person from holding conflicting responsibilities, such as requesting, approving, and provisioning admin access.

| Timeout scenario | Risk | Control |
| --- | --- | --- |
| Primary approver overdue; system reassigns to requester | Self-approval | Exclude requester when policy requires independence |
| Approver is beneficiary of the role | Self-granting privileges | Check beneficiary/role and conflicts |
| Resource owner overdue; transferred to provisioning operator | Technical actor self-approving | Approvals must come from authorized governance authority |
| Security review overdue; auto-marked pass | Skipping risk controls | Hard gate, escalate within security |
| Approver lost role, yet old callback arrives late | Unauthorized decision | Recheck authority at decision acceptance |

Workflows may permit **break-glass exceptions** via dedicated playbooks, yet must not turn every timeout into break-glass. Emergency access requires **activation conditions, minimal scope, time limit, independent monitoring, and post-event review**.

## 14. High-Risk Approvals: Deadlines Never Override Security Principles

Roles like **IAM administrator**, **production database owner**, **secret reader**, or **payment approver** carry major impact. On timeout:

1. **Never auto-approve** simply because business priority is high.
2. Evaluate whether **PAM/JIT** should replace standing privileges.
3. Escalate to an **equivalent-authority backup approver**, not just anyone available.
4. Preserve **SoD** across requester, beneficiary, approver, and provisioning actor.
5. Verify **phishing-resistant MFA/step-up** if policy requires at approval or usage time.
6. Set **access durations** aligned to task with automatic expiry/revocation.
7. Audit requested permissions, approver, justification, expiry, and effective access.

**Urgency alone is not sufficient evidence to bypass resource owner decisions.** For severe operational impact, follow separately authorized incident/break-glass procedures with tight scope and post-review.

## 15. Approval Timeout Differs from Policy-Based Auto-Approval

**Auto-approval** can be valid when the organization **pre-approved a policy for automatic grants**, for example:

- Joiner has verified identity, matching job code, and app is in **birthright access**.
- Viewer access scoped internally to a project where baseline entitlement already exists.
- Request fits role, tenant, duration limits with no SoD or risk flags.

In those cases, the system may skip a human approver for that specific request, yet the decision remains **grounded in policy and condition evidence**.

| Mechanism | Authorization basis | Assessment |
| --- | --- | --- |
| Approved auto-approval | Policy, eligibility, source/version, scope, and audit | May suit low-risk roles |
| Authorized human approval | Valid decision, bound to request/version | Suits roles requiring review |
| Auto-approve from overdue silence | No valid decision or rule for that specific access | **Unacceptable as a safe default** |

In all cases, **permissions exercised at APIs/resource servers must remain valid under RBAC/ABAC**, never skipping request-time policy checks simply because the approval workflow finished.

## 16. When to Reject, Expire, or Cancel a Request

Not every timeout should wait forever. Set **terminal policies**:

| Condition | Action to consider |
| --- | --- |
| Step first overdue | Reminder + escalation |
| Escalation overdue | Reassignment to backup owner or `EXPIRE` |
| Overall deadline exceeded | `EXPIRE_WITHOUT_GRANT` |
| Beneficiary loses valid relationship | `CANCEL`/`DENY` per policy; stop waiting |
| Role catalog deprecated/semantics changed | Revalidate and request fresh approval as needed |
| Resource no longer in requested scope | Cancel or prompt creating an accurate request |
| Contractor contract ends before planned grant | Deny provisioning due to ineligibility |
| Requester actively withdraws request | `CANCEL` if authorized and not past point of no return |
| Approval arrives after terminal state | Reject late decision, audit |

**`EXPIRED` does not automatically mean `REJECTED` by an approver.** `EXPIRED` indicates no valid decision arrived before deadline; `REJECTED` indicates a denial decision or policy failure. Distinguishing the two aids KPI analysis and avoids misattributing blame.

An expired request may be **re-submitted** if the need remains valid, yet the new request must evaluate current **identity, employment, role version, scope, and SoD**. Never copy a non-existent approval into a fresh one.

## 17. Joiner: Preventing Onboarding Stalls from Approval Timeouts

**Joiner** typically includes verifying the newcomer via **HRIS/sponsorship**, creating identities/accounts, provisioning app access, and verifying usability. Timeouts arise when managers/resource owners delay approving roles beyond baseline.

### Handling Principles

1. Confirm **person/worker/employment ID** and start date.
2. Separate **policy auto-granted baseline access** from permissions needing manual review.
3. For manual-review access, calculate deadlines by business days and risk tier.
4. Send reminders/escalations properly before the Joiner's needed date.
5. If overdue, **never auto-grant sensitive roles** just to meet Day 1.
6. To maintain productivity, consider an **independently approved minimal Viewer/substitute role**, never admin.
7. After valid approval, provision via IdP/SCIM/API and **read back** at target.
8. Close Joiner by gate: identity verified, account created, authentication ready, entitlements verified.

**SCIM successfully creating an account does not prove pending roles were granted.** Users can sign in via SSO while still denied unapproved actions.

### Example

A new hire needs **Reports Viewer** by baseline and **Reports Exporter** via resource owner approval. If Exporter times out, Viewer may proceed under its independent policy while **Exporter remains ungranted**. Avoid turning partial eligibility into an excuse to skip missing approvals.

## 18. Mover: New Access Times Out While Old Access Must Be Handled Properly

**Mover** changes role, project, or organization. New permissions may be **unapproved** while old permissions have already lost justification.

Suppose Lan transfers **Atlas → Nova** at 09:00 on Dec 01:

| Permission | Before transfer | Desired after transfer | If Nova approval times out |
| --- | --- | --- | --- |
| `READ` Atlas | Yes | No | Never extend indefinitely by default |
| `ADMIN` Atlas | Yes in old role | No | Revoke per schedule and risk policy |
| `READ` Nova | No | Yes upon approval/baseline | Wait or use valid independent policy branch |
| `ADMIN` Nova | No | No unless separately approved | Never auto-grant |

**Never use a new permission's timeout to auto-extend old permissions**, especially admin rights. If handover is truly required, create a **separate exception with owner, scope, and time limit**—never keep old roles merely because the new request is waiting.

When Nova is eventually approved, verify **Lan still belongs to Nova**. An approval arriving weeks later is invalid if HR/project assignments shifted again.

## 19. Leaver: Never Wait for Approval Timeouts to Execute Mandatory Revocation

When **Leaver** is confirmed by an authoritative source, permissions stemming from the ended relationship must be revoked per policy. **Mandatory revocation must never stall because an approver failed to respond**, unless explicitly defined legal/specialized holds apply.

Required actions:

- **Disable or restrict IdP sign-in** at the Leaver timestamp.
- **SCIM deactivate** Users/Groups in supported apps.
- Revoke **roles/ACLs/grants/PATs/API keys, sessions, and tokens** where necessary.
- **Cancel pending access requests** tied to the terminated relationship.
- Block stale approve callbacks, job retries, or pending provisioning from **re-granting access**.
- Reconcile **effective access** at targets, not just the IdP.

Someone retaining a valid relationship in **org-b** while departing **org-a** may still need `org-b` permissions. **Bind requests/approvals to `employmentRelation` and tenant** so only obsolete rights are withdrawn.

**A late approval arriving after the beneficiary became a Leaver must never reactivate accounts.** Provisioning flows must recheck HR/sponsor state and version prior to provisioning.

## 20. Service Accounts and Workloads: Who Approves When Owners Are Absent?

**Service accounts/workload identities** lack interactive human users. Their permissions may require approval from **service owners, platform owners, or data/resource owners** per scope.

| Workload request | Eligible approver per policy | Additional checks |
| --- | --- | --- |
| Bot reading production metrics | Monitoring/Platform owner | `serviceId`, environment, scope, and TTL |
| CI/CD deploying a service | DevOps/Production owner | SoD across commit/review/deploy, approval, and expiry |
| Client credentials reading billing | Billing data owner | Audience, tenant, secret, and least privilege |
| Service principal editing IAM policy | IAM/Security privileged owner | Privilege, Separation of Duties, JIT/PAM if supported |

If a workload owner departed or changed teams, **transfer ownership**, verify the new owner, and **reroute approval**. Never auto-allow service principal roles simply because the former reviewer timed out.

A production bot with a valid ongoing task need not be deleted when its former human owner leaves; however, review **credentials known to that person, personal PATs, permissions, and secret rotation**.

## 21. Authentication and Authorization Paths After Approval Completes

**Approval** and **effective authorization** are distinct. An `APPROVED` workflow only conditionally triggers **provisioning**; at the API, enforcement still relies on:

- **IdP/SSO/MFA:** does the user hold a valid session and authentication assurance?
- **OAuth/OIDC:** does the access token carry valid issuer, audience, signature/introspection, expiry, and scope?
- **RBAC:** is the role assigned to the right subject and organization/project?
- **ABAC/PBAC:** do employment, project, data classification, and policy attributes pass?
- **PEP:** does the API enforce decisions on the specific object?
- **SCIM:** were Users/Groups synced properly at the Service Provider?

For example, **`Reports Editor`** is approved after escalation, yet the app still grants only Viewer. You cannot mark completion just because approval was valid. Conversely, provisioning a role prior to valid approval is **a process violation**, even if the user can log in.

**Approval timeout is not OAuth token timeout.** Access token expiry, refresh token revocation, session expiry, and grant expiry are separate mechanisms requiring dedicated controls in JML.

## 22. Late Approvals: Common Race Conditions

Actors may race right at the deadline boundary:

~~~text
09:59:59.950   Approver clicks Approve
10:00:00.000   Approval task dueAt
10:00:00.010   Timeout worker marks expired
10:00:00.020   Approval API receives delayed request
10:00:00.030   Provisioning worker consumes stale event
~~~

Without consistent rules, a system might record both **`TIMED_OUT`** and **`APPROVED`**, then grant unintended roles.

### Necessary Rules

1. Every approval task has durable **`id`, `state`, `version`, and `dueAt`**.
2. Define clear time boundaries, e.g., **server receives and accepts decision before `dueAt`**; never use client-supplied clocks to legitimize late votes.
3. **Compare-and-set/optimistic locking** or transactions ensure only one competing transition wins.
4. APIs must verify **approver still holds authority, request remains valid, and decision version matches**.
5. Timeout workers transition tasks only while still **`PENDING`** at the expected version.
6. Late approvals on **`EXPIRED`/`CANCELLED`/`ESCALATED`** tasks are rejected or require fresh decisions on valid tasks—never applied silently.
7. Provisioning must **revalidate** employment, approval, and role/scope before calling targets.

An event emitted earlier that arrives late in a queue **does not guarantee validity**. Permissions are granted solely against authoritative workflow state and active policy at grant time.

## 23. Exact Timeout Timing: Clocks and Schedulers

Deadline-scanning workers must not rely on browser clocks. Use managed, synchronized backend/database timestamps.

Notes:

- Store **`dueAt` as an instant** for consistent comparison; store `calendarId`/`timezone`/`policyVersion` alongside to explain it.
- Use an architecture-appropriate trusted time source and control clock skew across nodes.
- Evaluate deadlines with clear predicates: **`now >= dueAt`** if policy treats `dueAt` as the cutoff.
- Schedulers may run late; **detection time** differs from **scheduled expiry time**.
- Never arbitrarily recompute `dueAt` on every worker restart.
- Retries must be **idempotent**: a single deadline must not spawn uncontrolled duplicate escalation tasks.
- Ensure no loopholes when users alter display timezones.

For example, a worker running every minute may detect an overdue task tens of seconds late. If stricter timing is required, engineer job scheduling and enforce **deadline checks directly inside the approval API**, rather than relying solely on batch sweepers.

## 24. Event Handling and Retries: Durable State, Idempotency, Outbox

Approval workflows span multiple systems: portal → database → event bus → email/chat → approval API → IGA → SCIM/SaaS. Network failures can duplicate or drop events.

A resilient design can use:

1. **Persist requests/tasks** with state, version, `dueAt`, approver, and authority scope.
2. **Atomic transitions** on approve/reject/timeout/cancel matching current version.
3. **Transactional outbox** to publish events in the same state-change transaction where supported.
4. **Idempotency keys** preventing duplicate escalations, notifications, or provisioning.
5. **At-least-once message consumption** with deduplication instead of assuming exactly-once delivery.
6. **Readback** from target systems after provisioning if timeouts obscure response status.
7. **Periodic reconciliation** to catch failed jobs, un-expired approvals, and residual access.

### Example Event Identity

~~~json
{
  "eventId": "approval-timeout-event-209",
  "requestId": "access-req-1042",
  "approvalTaskId": "approval-task-77",
  "taskVersion": 6,
  "eventType": "APPROVAL_TIMED_OUT",
  "dueAt": "2026-11-25T10:00:00+07:00",
  "detectedAt": "2026-11-25T10:00:07+07:00",
  "nextAction": "ESCALATE",
  "escalationPolicyVersion": "approval-policy-v12"
}
~~~

**`eventId`** and **`taskVersion`** assist deduplication/ordering, yet current state must still be checked rather than blindly trusting sequence numbers from external sources. Business events may arrive out of order; handle them via **source version, `effectiveAt`, and workflow state**.

## 25. Pseudocode for Safe Timeout Checking

The following is **business pseudocode**, independent of specific workflow products:

~~~text
handleApprovalDeadline(taskId, expectedVersion, nowInstant):
    beginTransaction()

    task = approvalStore.lockOrCompareVersion(taskId, expectedVersion)
    if task.notFound:
        rollback()
        return NOT_FOUND

    if task.state != PENDING_APPROVAL:
        commit()
        return NO_ACTION_ALREADY_TRANSITIONED

    if nowInstant < task.dueAt:
        commit()
        return NOT_DUE

    request = loadCurrentRequest(task.requestId)
    policy = loadApprovedPolicyVersion(request.policyReference)

    if request.isCancelledOrTerminal:
        markTaskClosedWithoutGrant(task)
        appendAuditEvent("CLOSED_AFTER_REQUEST_TERMINAL")
        commit()
        return CLOSED

    if not request.beneficiaryHasValidCurrentRelation():
        cancelRequestAndBlockProvisioning(request)
        appendAuditEvent("ELIGIBILITY_REVOKED")
        commit()
        return CANCELLED

    nextState = policy.timeoutActionFor(task, request)
    transitionTask(task, nextState, expectedVersion)

    writeOutboxEvent(
        idempotencyKey = task.id + task.version + nextState,
        event = "APPROVAL_DEADLINE_HANDLED",
        requestId = request.id,
        newState = nextState
    )
    appendAuditEvent("APPROVAL_TIMEOUT", task, nextState)

    commit()
    return nextState
~~~

Pseudocode assumes a transaction/state store preventing concurrent updates. In production, **`loadCurrentRequest`** and employment checks may require asynchronous handling; **never hold long database transactions open while calling remote HRIS systems** without proper availability design. Durable snapshots/versions can be stored and rechecked before provisioning.

Mandatory rule: **timeout handlers must never call `grantRole`** solely because a deadline expired. Granting depends on valid approvals or independent policies.

## 26. Pseudocode for Accepting Approval Decisions

~~~text
submitApprovalDecision(taskId, actor, decision, expectedVersion, now):
    task = loadTaskWithConcurrencyControl(taskId, expectedVersion)
    request = loadRequest(task.requestId)

    if task.state != PENDING_APPROVAL:
        return CONFLICT_STALE_TASK
    if now >= task.dueAt:
        return EXPIRED_TASK
    if request.isTerminalOrCancelled:
        return CONFLICT_STALE_REQUEST

    if not actor.isAuthenticatedWithRequiredAssurance():
        return UNAUTHORIZED_OR_STEP_UP_REQUIRED
    if not approvalPolicy.isActorAuthorized(actor, task, request):
        return FORBIDDEN
    if approvalPolicy.violatesSeparationOfDuties(actor, request):
        return FORBIDDEN_SOD

    if not matchesApprovedRequestFingerprint(
        request.beneficiary,
        request.roleId,
        request.tenant,
        request.resourceScope,
        request.duration,
        request.roleCatalogVersion
    ):
        return REVALIDATION_REQUIRED

    atomicallyRecordDecisionAndTransition(task, decision, expectedVersion)
    emitAuditAndWorkflowEvent()
    return DECISION_ACCEPTED
~~~

This defines **when a decision is accepted**; policy may pick another boundary if documented, provided it is consistent. Approvals validly accepted before `dueAt` must still undergo **pre-provisioning revalidation**, especially upon Mover/Leaver or role catalog updates.

**Never use client-supplied timestamps to backdate approvals**. An email sent before the deadline that arrives at the workflow engine after the request is **`EXPIRED`** does not automatically restore access unless an explicit, verified appeal/recovery process exists.

## 27. Data Needed to Investigate Timeouts

An approval task record should store:

| Field | Purpose |
| --- | --- |
| **requestId/taskId** | Identifies specific request and step |
| **requesterId/beneficiaryId** | Shows who requested and who receives access |
| **employmentRelationId** | Binds permissions to exact employment/tenant |
| **roleId/catalogVersion** | Preserves role meaning at review time |
| **resourceScope/targetTenant** | Bounds requested resources |
| **approvalPolicyId/version** | Basis for routing, timeouts, and exceptions |
| **assignedApproverIds/authorityScope** | Who holds decision rights |
| **createdAt/activatedAt/dueAt** | Start times and deadlines |
| **calendarId/timezone** | Explains business-day calculations |
| **state/version** | Prevents concurrent transitions |
| **reminder/escalationCount** | Tracks actions near/past deadline |
| **overallDueAt** | Workflow-wide limit |
| **decisionAt/decisionBy** | Approval/rejection evidence if any |
| **escalationHistory** | Preserves assignment/delegation chain and timeframes |
| **targetProvisioningStatus** | Separates approved from provisioned |
| **lastVerifiedAt** | When effective permissions were verified |

Never copy full HR profiles or credentials into tasks. Store **identity references, policy/versions, and minimal metadata** needed for decisions/audits.

## 28. Example JSON of a Timed-Out Workflow

~~~json
{
  "requestId": "access-req-1042",
  "requesterIdentityId": "iam-manager-17",
  "beneficiaryIdentityId": "iam-user-482",
  "employmentRelationId": "emp-org-a-01",
  "targetSystem": "reports-saas",
  "targetTenant": "org-a",
  "roleId": "reports.editor.v2",
  "roleCatalogVersion": "roles-v24",
  "resourceScope": "project-atlas",
  "status": "ESCALATED",
  "approvalTask": {
    "taskId": "approval-task-77",
    "previousApproverRef": "atlas-resource-owner",
    "currentApproverRef": "atlas-backup-owner",
    "state": "PENDING_APPROVAL",
    "attempt": 2,
    "version": 7,
    "activatedAt": "2026-11-25T10:00:07+07:00",
    "dueAt": "2026-11-26T10:00:00+07:00"
  },
  "overallDueAt": "2026-11-28T17:00:00+07:00",
  "approvalPolicyVersion": "approval-policy-v12",
  "lastTimeoutEventAt": "2026-11-25T10:00:07+07:00",
  "provisioningStatus": "NOT_STARTED",
  "effectiveAccessStatus": "NOT_GRANTED"
}
~~~

This example illustrates a **request that escalated**, with a new pending task and **access not yet provisioned**. Fields reflect internal design rather than mandatory SCIM/OIDC schemas.

In production, **`effectiveAccessStatus = NOT_GRANTED`** should only be used with evidence that the permission is absent; if unable to read the target, use **`UNKNOWN`/`UNVERIFIED`** instead of inferring from workflow state. A user might already hold another role providing the same permission, so an unprovisioned new request does not guarantee the API denies access.

## 29. Approval Timeout and HTTP/API Errors

Approval APIs must return appropriate errors when decisions arrive late or unauthorized.

| Situation | Appropriate response | Note |
| --- | --- | --- |
| Lacking valid authentication | **401 Unauthorized** | Per AuthN contract |
| User not allowed to approve this task | **403 Forbidden** | Do not leak sensitive data |
| Task timed out and transitioned state | **409 Conflict** or **410 Gone** per API contract | Reject stale decisions |
| Approval request already cancelled | **409/410** per design | Do not reopen via POST alone |
| Role/tenant data no longer valid | **400/409/422** per contract | Require edit or new request |
| Workflow/PIP unavailable | **503 Service Unavailable** may fit | Never auto-grant on error |
| Valid decision submitted and persisted | **2xx** | Proves decision accepted only, not provisioned |

Example error when task is overdue:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "APPROVAL_TASK_EXPIRED",
  "requestId": "access-req-1042",
  "taskId": "approval-task-77",
  "message": "Approval task is no longer actionable."
}
~~~

This is an **illustrative API**, not an HTTP error code standardized by SCIM/OAuth for approval timeouts. Specific status codes must follow the product's contract.

## 30. Approval Timeout Differs from Provisioning Timeout

The two failures have very different remediation paths:

| Situation | What is certain | What is unknown | Proper response |
| --- | --- | --- | --- |
| **Approval timeout** | No valid decision before deadline | Whether access already exists from another source | Never grant new access solely for timeout; escalate/expire |
| **Provisioning timeout** | Approval exists; connector sent request without timely response | Target may have granted the role | Read back target before retrying to prevent duplicates |
| **Revocation timeout** | Revoke command dispatched without completion proof | Token/role might still work | Prioritize verifying residual access; handle per cutoff SLA |

A SCIM **`PATCH Group`** call may succeed at the Service Provider while the response is lost. Blindly retrying after timeout can duplicate events, corrupt state, or improperly extend durations. Provisioning demands **idempotency and reconciliation**.

**Never use approval timeout rules to handle technical provisioning issues.** If approval is valid yet SCIM/API fails, the task belongs to provisioning/operations—do not force approvers to re-approve endlessly when no permissions changed.

## 31. Monitoring: Detecting Workflow Bottlenecks Before Expiry

Well-run systems identify **root causes of timeouts**, not just counts of late requests.

| Signal | Meaning | Suggested action |
| --- | --- | --- |
| Many tasks queued on one approver | Individual/owner bottleneck | Configure backups and balance workload |
| Many owners no longer ACTIVE | Unmanaged owner lifecycle | Sync HR/IGA, execute reassignment |
| Sensitive roles always timing out | Overlong approval chain or missing authority | Review workflow without dropping security gates |
| Completion times routinely near `dueAt` | OLA may be unrealistic | Review working calendars and capacity |
| Escalated repeatedly without resolution | Missing overall deadline | Enforce hard caps and terminal policies |
| Reminders failing to send | Notification integration error | Monitor channels and retry safely |
| Tasks with past `dueAt` still `PENDING` | Scheduler or state transition failure | Repair jobs and reconciliation |
| `APPROVED` after `EXPIRED` | Race condition or unguarded API | Check atomic transitions and audits |
| Role granted while approval still `PENDING` | Workflow/enforcement flaw | Security investigation and policy revocation |

Metrics should segment by **role risk, application, tenant, approver group, beneficiary type, and JML event**. A low overall timeout rate does not prove privileged roles are handled properly.

## 32. KPIs and SLOs for Approval Workflows

| KPI | Interpretation |
| --- | --- |
| **On-time approval rate** | Share of tasks receiving valid decisions before `dueAt` |
| **Approval timeout rate** | Share of measured tasks timing out |
| **Escalation rate** | Share of tasks requiring upward routing |
| **Mean/median/p95 time to decision** | Response latency, segmented by role tier |
| **Timeout to resolution time** | From overdue until valid/terminal outcome |
| **Pending beyond overall deadline** | Requests breaching total limit yet unresolved |
| **Unauthorized late approval attempts** | Invalid post-timeout decision attempts |
| **Approver availability coverage** | Share of roles with valid owners and backups |
| **Time to verified access** | From approval until access becomes verified effective |
| **Leaver pending requests cancelled** | Share of pending requests locked post-Leaver |
| **Privilege granted without approval** | Out-of-policy grants detected; top priority |
| **Audit completeness** | Share of tasks with full assignment, decision, escalation, and proof trails |

Sample formulas:

~~~text
Approval timeout rate
  = Number of approval tasks reaching dueAt without a valid decision
    / Total approval tasks due in period

On-time approval rate
  = Number of tasks receiving a valid decision before dueAt
    / Total tasks with dueAt in period
~~~

Define the **denominator** explicitly and handle cancelled-early tasks, auto-approved tasks, paused tasks, and superseded tasks consistently; avoid cross-team comparisons using differing formulas. **Fast approvals are not the sole goal**: bypassing SoD and resource-owner approval to improve speed degrades security.

## 33. Auditing and Protecting Evidence

A timeout event should be traceable from **initial request → task/approver → `dueAt` → reminders → escalation/expiry → decision if any → provisioning/effective access**.

Example audit record:

~~~json
{
  "eventId": "approval-audit-901",
  "correlationId": "access-req-1042",
  "approvalTaskId": "approval-task-77",
  "eventType": "APPROVAL_TIMEOUT",
  "beneficiaryRef": "iam-user-482",
  "roleRef": "reports.editor.v2",
  "targetRef": "reports-saas/org-a/project-atlas",
  "policyVersion": "approval-policy-v12",
  "approvalTaskVersion": 6,
  "originalApproverRef": "atlas-resource-owner",
  "newApproverRef": "atlas-backup-owner",
  "dueAt": "2026-11-25T10:00:00+07:00",
  "detectedAt": "2026-11-25T10:00:07+07:00",
  "transition": "PENDING_APPROVAL_TO_ESCALATED",
  "decision": "NONE",
  "provisioningTriggered": false,
  "occurredAt": "2026-11-25T10:00:07+07:00"
}
~~~

Points to record:

- Who and which role was requested, in which tenant/resource?
- To whom was the step assigned, whence their authority, any delegation?
- Under which policy/calendar/version was the deadline computed?
- How were reminders and escalations sent/received?
- Were there late, duplicate, or SoD-violating approve/reject attempts?
- Did any provisioning job run before approval or after a terminal state?
- Is actual target access **`ALLOW`, `DENY`, or `UNKNOWN`**?

**Never log access tokens, refresh tokens, session cookies, passwords, private keys, MFA seeds, or full HR profiles.** Approval logs can reveal privileged roles, org structures, projects, and identities, so apply access control, minimization, and retention policies.

## 34. Incident Handling: Approval Timed Out Yet Role Was Granted

This is far more serious than a delayed request.

~~~mermaid
flowchart TD
    A["Detect role granted while approval timed out"] --> B["Verify request, beneficiary, role, tenant, and target"]
    B --> C{"Valid independent grant basis exists?"}
    C -->|"Yes"| D["Reconcile policy, approval, and effective access"]
    C -->|"No / unverified"| E["Assess and block policy-violating access per playbook"]
    D --> F["Inspect state logic, events, and provisioning"]
    E --> F
    F --> G["Find race, wrong auto-approve, retry, late callback"]
    G --> H["Fix workflow guards, approval API, and provisioning revalidation"]
    H --> I["Test timeout, SoD, JML, and effective API access"]
    I --> J{"Evidence sufficient?"}
    J -->|"No"| K["Keep incident open with owner and deadline"]
    K --> I
    J -->|"Yes"| L["Audit, review, and close incident"]
~~~

Process:

1. Determine **actual roles and permissions** at the API, not merely group names.
2. Check if a **baseline policy, separate approval, or valid grant** explains the access.
3. If access violates policy, apply **safe blocking actions** within authority.
4. Investigate **task state/version, timestamps, event bus, retries, and approval callbacks**.
5. Check other requests potentially impacted by the same bug.
6. Fix **atomic transitions, SoD, issuer/actor validation, and provisioning gates**.
7. Reconcile tokens/sessions/ACLs that might remain accepted even after removing the role.
8. Record actual impact and evidence gaps in the report.

A **successful SCIM update** or **deleted IdP group** does not prove all tokens/sessions and direct ACLs are dead. Run readbacks and effective access tests commensurate with risk.

## 35. Testing Deadlines, Escalation, and Race Conditions

A test suite must cover normal flows and edge boundaries:

| Test | Scenario | Expected result |
| --- | --- | --- |
| T01 | Valid approver approves before `dueAt` | Decision saved accurately; advances to next step |
| T02 | Approver does not respond by deadline | Timeout event/transition per policy; no grant |
| T03 | Deadline lands on a holiday | Computed per business calendar if policy specifies |
| T04 | Approver in a different timezone | Consistent absolute `dueAt`, accurate display |
| T05 | Approver refreshes UI repeatedly | `dueAt` never resets |
| T06 | System restarts after setting timer | Deadline preserved and rescanned |
| T07 | Notification retry | No infinite sends or duplicate tasks |
| T08 | Timeout worker runs twice | Idempotent transition/escalation |
| T09 | Approve races concurrently with timeout | Only one valid transition wins |
| T10 | Approve after `EXPIRED` | Rejected; no access granted |
| T11 | Delegate lacks authority on tenant | Disallowed from approving |
| T12 | Delegate matches beneficiary and violates SoD | Blocked |
| T13 | Multi-stage: 1 step approved, 1 step timed out | Never provisions while mandatory step missing |
| T14 | Overall deadline precedes next step | Request terminates per policy; no infinite extension |
| T15 | HR shifts to Mover while waiting | Revalidate role and scope prior to decision/grant |
| T16 | Beneficiary becomes Leaver before approval | Cancel/deny, block provisioning |
| T17 | Stale Joiner event arrives after Leaver | Never reopens obsolete access request |
| T18 | Role catalog v1 changes permissions in v2 | Reverify approval fingerprint |
| T19 | High-risk role times out | Never auto-approves; escalated along valid route |
| T20 | Provisioning times out post-approval | Read back target before retrying; never confuse with approval timeout |
| T21 | Workflow engine cannot read HR/PIP | Never auto-grants; marks `BLOCKED`/`UNKNOWN` |
| T22 | Workload owner became Leaver | Routes to valid owner; never auto-grants bot roles |

**Timeout tests should drive simulated clocks** in unit/integration tests to verify before, at, and after `dueAt` instead of waiting real time. Integration tests must verify database transitions, outbox, notifications, event consumers, and target actions.

Never check only workflow **`status`**: include negative tests proving **the API/resource server denies out-of-bounds actions for users lacking valid approvals**.

## 36. Practical Scenario: Exporter Timeout Before Reporting Period

**Context:** Finance needs employee Thu to export revenue reports for **`org-a` / Project Atlas** on Friday. Thu already holds a valid Viewer role, while **`ReportExporter`** requires resource owner approval because it involves sensitive data. Request is created and assigned per policy with deadline 12:00 Thursday.

### Timeline

1. **Tuesday 09:00:** Thu submits Exporter access request stating reason, tenant, resource, and window from Friday through close of business.
2. **Tuesday 09:01:** Workflow verifies ACTIVE employment, role catalog, SoD, and conditions; task dispatches to resource owner.
3. **Thursday 08:00:** Reminder sent; still no decision.
4. **Thursday 12:00:** Step times out; engine logs event and escalates to the delegated backup resource owner.
5. **Thursday 15:00:** Backup owner authenticates and approves the exact scope after reviewing need.
6. **Thursday 15:01:** Provisioning revalidates Thu still belongs to Atlas, role/data scope is unchanged, and role window has not expired.
7. **Friday:** Exporter role activates at the approved time; API allows `EXPORT` solely on permitted reports.
8. **Window end:** System revokes/expires access and verifies `EXPORT` is no longer possible past approved window.

### Sub-Scenario A: Backup Owner Also Times Out

If the backup owner does not respond and the **overall deadline** arrives, the request moves to **`EXPIRED_WITHOUT_GRANT`**. Thu can still use independently approved Viewer access, yet cannot `EXPORT` merely because the business deadline is near. If exporting is genuinely an emergency, invoke a separate controlled playbook—never grant silently.

### Sub-Scenario B: Thu Transfers Projects While Pending

Suppose HR/project registry confirms Thu transferred to Nova before the backup approves. The stale approval request for Atlas is no longer eligible. The workflow must **revalidate beneficiary, resource scope, and assignment**, denying or requiring a new request—never provisioning Atlas Exporter.

### Sub-Scenario C: Stale Approval Arrives Late

The original approver clicks the email link after their step was escalated. The system returns **`CONFLICT_STALE_TASK`**, audits the attempt, and records no second decision. Even if the role already provisioned via the valid backup decision, the late event must not alter the approved expiration or scope.

### Self-Check Questions

**Question 1:** Past deadline, can the resource owner be assumed to have consented?

**Answer:** No. Timeout is not approval. Apply escalation, expiration, or an independently approved policy.

**Question 2:** Is escalating to the requester's manager always valid?

**Answer:** No. The recipient must hold approval authority for the exact role, tenant, and data without violating SoD.

**Question 3:** Why recheck employment relationships when a late approval arrives?

**Answer:** Because the beneficiary may have undergone Mover/Leaver, or roles/resources may have changed; request-creation conditions no longer hold.

**Question 4:** If a provisioning connector times out while the role is `APPROVED`, should SCIM retries fire immediately?

**Answer:** Do not retry blindly. Check target state first because the initial modification may have already applied.

**Question 5:** When the Exporter role takes effect and reaches `accessEndAt`, should the system wait for a new approval to revoke it?

**Answer:** No. Revoking upon expiry/policy is an independent obligation; any extension exception must be approved separately before retaining access.

## 37. Approval Timeout Design Checklist

| Question | Required evidence |
| --- | --- |
| Are task timeouts separated from overall request deadlines? | State machine, `stepDueAt`, and `overallDueAt` |
| Do deadlines match calendars and timezones? | Business days/continuous time, holidays, and `dueAt` |
| Are start triggers and pause/resume rules defined? | `activatedAt`, pause reasons, policy version |
| Are pre-due reminders sent? | Reminder plan, delivery status, idempotency |
| Are escalation targets valid? | Authority scope, backup owners, approval mappings |
| Are approvers and SoD checked at decision time? | AuthN, MFA/assurance, actor authorization, self-approval guard |
| Do timeouts default to no grant? | No grant paths triggered solely by overdue tasks |
| Do high-risk roles have dedicated paths? | Resource/security/PAM approvals and hard gates |
| Is policy-based auto-approval distinguished from silence? | Approved policy-based approvals and audits |
| Are late decisions blocked? | Atomic transitions, state/version, `dueAt` validation |
| Are duplicate events and worker retries controlled? | Idempotency keys, outbox, deduplication |
| Is the overall workflow bounded? | Max escalations, terminal actions |
| Is pre-provisioning revalidation enforced? | Employment, role version, tenant, scope, SoD, current state |
| Does Joiner handle baseline access independently? | Never block valid gates waiting on extra roles |
| Does Mover revoke old access even if new access times out? | Recompute expected access, remove stale grants |
| Does Leaver cancel pending requests? | Cancel, block late approves and retries |
| Do workloads retain valid owners/approvers? | Service catalog and delegate authority |
| Is approval timeout separated from provisioning timeout? | Accurate states, target readbacks, retry policies |
| Is actual target access verified? | Assigned/effective access, positive and negative API tests |
| Are logs and metrics sufficient to explain outcomes? | Request/task/actor/`dueAt`/policy/escalation/decision/enforcement |
| Are latency and holiday calendars tested? | Boundary tests, fake clocks, multi-timezone tests |
| Are policy/PIP outages handled fail-safe? | Fail-closed, `BLOCKED`/`INDETERMINATE` instead of Permit |

## 38. Summary

**Approval timeout** occurs when a **step or entire access review workflow passes its deadline without a valid decision**. It is both an operational efficiency issue and a security control concern. Sound mechanisms require **explicit deadlines, accurate business calendars and timezones, reminders, authorized escalation/delegation, overall time limits, strict state machines, blocking late decisions, and auditing**.

Within the **Joiner–Mover–Leaver** lifecycle, **HRIS/sponsorship sources** establish relationships and effective timestamps; **IAM/IGA** manages requests, role catalogs, eligibility, SoD, and approvals; **IdP/SSO/MFA** authenticates approvers and beneficiaries; **SCIM/API provisioning** applies Users/Groups/roles post-approval; **RBAC/ABAC/PBAC and PEPs** enforce actual permissions at resources; and **service/workload identities** require dedicated owners and approvals. **Timeouts must never become implicit approvals**, and previously valid decisions must still be **revalidated prior to provisioning**, particularly after Mover/Leaver. Only when **access is granted on valid grounds, reconciled at targets, and revoked on time** can an organization achieve responsive turnaround while curbing **residual access**.

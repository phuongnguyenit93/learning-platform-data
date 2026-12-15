# Role review

## 1. What does a role review check?

Role review is the activity of assessing whether a role remains suitable for job duties, risk levels, and organizational structure. This activity must answer two questions simultaneously: **is the role definition designed properly** and **do identities holding that role still need the permissions**.

A role initially permitting only profile viewing may gradually acquire data-export, record-editing, and transaction-approval privileges. The role name remains `support-agent`, yet its security impact has drifted far from original design. Conversely, a role remains reasonable yet an employee who transferred departments still holds it. Reviewing only member lists misses the first issue; reviewing only role definitions misses the second.

In security requirements specifications, writing "periodically review roles" is insufficient. Define review targets, input data, decision makers, deadlines, non-response handling, and evidence showing permission changes took effect.

| Review target | Primary question | Example finding |
|---|---|---|
| Role definition | Do permission sets and resource scopes still fit the duty? | Support role holds unnecessary data-deletion privilege |
| Role eligibility conditions | Which criteria allow an identity to receive the role? | Auto-grant rules still rely on a retired department code |
| Members and individual grants | Does this identity still need the role in current scope? | Transferred employee still accesses old tenant |
| Inheritance and indirect grants | Does the role carry unintended permissions? | A nested group leads to administrative privileges |
| Effective permissions | After aggregating all grant paths, what can the identity actually do? | Removing one role leaves data-export permission via another group |

Reviewing each identity's access is commonly called an access review or access recertification. Role review includes this intersection while also examining the role model itself. Each campaign's scope must be explicitly documented to avoid interpreting member confirmation as endorsing the entire permission design.

## 2. From risks to review requirements

Conducting role reviews is not merely fulfilling a formality. Each requirement should connect to a risk and a verifiable outcome.

| Risk | Requirement to specify | Expected evidence |
|---|---|---|
| Privilege accumulation across job transfers | Review upon role, department, or contract changes | HR change event linked to decision record |
| Overly broad role expansion | Review changes to permission sets, resource scopes, and inheritance | Diff between previous and current role versions |
| Users keeping special privileges no longer needed | Every special grant requires reason, approver, and expiration | Grant record and confirmation or revocation outcome |
| Same person both creates and approves transactions | Evaluate separation-of-duties conflicts on effective permissions | Conflict check results and remediation decision |
| Role owner departed | Detect ownerless roles and route for handling | Valid owner or time-bound pending-handling state |
| Revocation decisions unexecuted | Close items only after confirming changes at target systems | Post-revocation reconciliation results |

Do not mandate one uniform cadence for every role solely for administrative ease. System administration, financial operations, or sensitive data-reading roles typically require tighter scrutiny than public-info viewing roles. Specific cadences are risk-based system decisions, not constants applied to every organization.

Beyond periodic schedules, event-driven triggers may launch reviews: manager changes, department transfers, project closures, role permission edits, anomalous usage detection, or resource owner changes. Locking departing accounts and handling emergency privileges must have dedicated fast paths rather than waiting for the next review cycle.

## 3. Scope and input data

### 3.1. Fully identifying a permission grant

Role name alone cannot identify a permission needing review. `tenant-admin` in tenant A differs from the same role in tenant B; time-bound privileges differ from standing privileges.

A review item should reference at minimum:

- Stable ID and identity type: employee, partner, service account, or workload.
- Role ID, definition version, and role owner.
- Target system, tenant, environment, and resource scope.
- Grant ID, direct or indirect granting source, grant timestamp, and expiration if any.
- Business justification, original approver, and linked access request record.
- Current accountable person and data observation timestamp.

Use stable IDs instead of solely display names or emails. Account renames must not break historical links; a new account reusing an old email must not inherit decisions meant for the prior identity.

### 3.2. Separating assigned permissions from effective permissions

Permissions may come from directly assigned roles, nested groups, parent roles, attribute-based policies, or delegation mechanisms. Conversely, tenant conditions, time windows, data scopes, and deny rules may restrict permissions.

Therefore, never assume effective permissions always equal a simple union of all assigned roles. They depend on each system's policy evaluation rules. When the system cannot compute exact effective permissions, interfaces must display that limitation and offer supplementary inspection paths rather than presenting guessed data as complete conclusions.

For example, employee An holds `support-export` directly and belongs to `regional-ops`, which also permits data export. Revoking `support-export` removes only one granting path. If the decision objective is "An may no longer export customer data," all related granting paths within approved scope must be identified and handled.

### 3.3. Assessing data completeness and freshness

Reviewers must know when data was collected, from which sources, and whether any target system is missing. Review records should store policy versions, data snapshot timestamps, and sync statuses of relevant sources.

If a connector returns only a partial member list or fails to read group relationships, the campaign must not conclude "no excess permissions" from that dataset. Items must be flagged incomplete, routed to handlers, or held for re-collection within a defined deadline.

Permissions granted post-snapshot need capturing as deltas for supplemental review or a fresh wave. Permissions expired or revoked while awaiting decisions must be reconciled so stale conclusions are not reapplied to newer grants.

## 4. Who gets to decide?

Line managers know what job an employee does yet may not understand the blast radius of individual permissions. Role owners understand permission design yet may not know an employee switched projects. Data owners know data sensitivity and usage scope. High-risk privileges may require multi-party decisions.

| Accountability | What must be confirmed |
|---|---|
| Manager or business lead | Does the identity still perform duties requiring this permission? |
| Role owner | Does the permission set fit its purpose and least-privilege principles? |
| Resource or data owner | Is access appropriate for the data scope and intended purpose? |
| Access governance team | Were decisions executed and reconciled? |
| Security control team | Were exceptions, duty conflicts, and evidence handled per policy? |

Not every item needs every party. Specifications must state which role holds decision authority, when extra approvals apply, and who resolves disagreements.

Anti-conflict-of-interest constraints must also be concrete. One must not self-certify their own special privileges. Delegates must not review outside delegated scope. If a reviewer leaves, is absent, or is themselves the review subject, the system must route to an independent alternate per policy.

Service accounts need an active business or technical owner. That a workload still generates traffic proves only that the privilege is used, not that it is necessary or authorized.

## 5. Review outcomes and processing lifecycle

An item may lead to different decisions:

- **Retain:** need, scope, and grant conditions remain valid.
- **Narrow:** reduce tenant, resource, or action scope, or convert to time-bound access.
- **Revoke:** need no longer exists or lacks valid grant basis.
- **Request more info:** insufficient data to decide; this is not a confirmed retention outcome.
- **Time-bound exception:** temporarily accept a specific risk with an accountable owner and accompanying controls.

Non-response must never default automatically to "retain." For each permission category, policy must specify reminder deadlines, escalation points, and overdue actions. Some permissions may be revoked or temporarily locked per approved policy; service-disrupting privileges need suitable transition plans. Never pick one blanket automatic behavior for all privileges without impact analysis.

The lifecycle can be modeled as:

```mermaid
flowchart TD
    A[Collect data and define scope] --> B{Data complete and still relevant?}
    B -->|Insufficient| C[Supplement data or escalate handling]
    C --> B
    B -->|Sufficient| D[Authorized reviewer evaluates]
    D --> E{Decision}
    E -->|Retain| F[Record justification and next review cycle]
    E -->|Narrow or revoke| G[Execute at target systems]
    E -->|Exception| H[Approve risk and set expiration deadline]
    G --> I[Reconcile permissions post-change]
    I --> J{Desired state reached?}
    J -->|Not reached| K[Retry or escalate error handling]
    K --> G
    J -->|Reached| L[Close item with evidence]
```

Campaign implementations may use different state names, provided they separate **decision made**, **executing**, **execution failed**, and **outcome verified**. A "Done" button in the UI cannot replace evidence of permission changes at enforcement points.

## 6. Writing verifiable requirements

Numbers below exemplify a hypothetical system and require adjustment against real risk and operational capacity. They are not universal standard deadlines.

| ID | Sample requirement | Expected verification approach |
|---|---|---|
| RR-01 | System must generate review items for all active admin role grants across registered target systems at least every 30 days. | Reconcile target system grant lists against review item lists and campaign creation logs. |
| RR-02 | Each item must display granting source, tenant scope, role version, and data collection timestamp before permitting retention confirmation. | Test items with direct permissions, group-derived permissions, and missing source data. |
| RR-03 | Decision API must reject self-approval of admin permissions for the reviewing identity itself, including via bulk operations. | Send direct and bulk requests from a conflicted identity. |
| RR-04 | Reviewers must provide business justification when retaining special privileges; empty comments must be rejected. | Submit decision lacking justification and confirm error returned without changing state. |
| RR-05 | Decisions must bind to grant ID and viewed data version; if relevant permission sets or scopes change, require re-review before accepting decision. | Modify permissions between opening the screen and submitting the decision. |
| RR-06 | Under normal operations, online admin permissions in supported scope must be denied no later than 15 minutes post-revocation decision; items close only upon reconciliation. | Measure from decision acceptance to permission checks at enforcement points, including caches and active sessions. |
| RR-07 | If a target system does not confirm revocation within 15 minutes, item stays incomplete and alerts on-call; connector failures never flip to success. | Simulate timeouts, disconnects, and error responses from target systems. |
| RR-08 | Exceptions require risk acceptor, justification, scope, compensating controls, and expiration; e.g., system policy allows max 7 days for this privilege type. | Create exceptions missing fields, exceeding cap, and reaching expiration timestamp. |
| RR-09 | Decision and execution results must record actor, subject, timestamp, rationale, and correlation ID; standard reviewers cannot edit that history. | Reconcile decisions against execution evidence and attempt editing history using reviewer privileges. |

Timing requirements must specify start time, end time, and scope. If a system can invalidate tokens only by waiting out expirations exceeding 15 minutes, it cannot claim compliance with RR-06 solely by deleting the role in a database. Change the enforcement mechanism or specify a different bound with approved risk treatment.

## 7. Permission revocation must reach enforcement points

Role reviews often pinpoint problems accurately yet fail at execution. Multiple layers may need handling:

1. Permission governance sources, such as identity management systems or group directories.
2. Target systems holding copies of memberships and application permissions.
3. Authorization decision caches at applications, gateways, or middleware.
4. Existing login sessions, access tokens, refresh tokens, and previously issued credentials.
5. Asynchronous jobs or long-lived connections whose permissions were evaluated at initialization.

Not every case requires logging out all sessions or cancelling all tasks. Requirements must specify which permissions lose effect where, within what timeframe, and via which mechanism. Self-contained tokens may stay accepted until expiry unless verifiers check revocation status or permission versions. Removing a member from a group alone does not solve this limit.

When revoking one granting path while another persists, reconciliation outcomes must reflect this accurately. There are two distinct goals: "remove grant X" versus "identity may no longer perform action Y." Decision records must state which goal is approved so executors neither over-delete beyond authority nor close items prematurely.

Execution tasks must tolerate retries. Use idempotency keys based on decision ID and grant ID; retrying a revocation decision must never create a new grant or invert an already-succeeded result. If permissions were already revoked earlier, reconciliation can record the target state as achieved with matching evidence.

If some systems revoke successfully while others fail, preserve per-target outcomes and continue handling failed ones. Never re-grant already-revoked permissions just to bring all systems back to an identical state.

## 8. Example: reviewing customer support roles

A multi-tenant platform has `support-case-handler`, allowing viewing and updating support cases in an assigned tenant. Due to an incident troubleshooting need, customer-list export rights were previously added to the role. After that project ended, the privilege remained.

During a review wave, operations discovered three independent issues:

- Role definition still allowed data export even though routine case handling needs no such action.
- Binh transferred out of support yet kept a direct role grant in tenant A.
- An integration account remained inside a nested group leading to the same data-export permission; account ownership had not updated after the old team disbanded.

Appropriate decisions address each layer. The role owner removes data export from the routine role and places export needs into a separate permission requiring approval. The manager confirms revoking Binh's grant. The system owner re-establishes accountability for the integration account and evaluates actual need before deciding whether to keep, narrow, or revoke its permissions.

Role definition changes must be evaluated across all affected members, not just one individual item. Meanwhile, excess privileges must not be rubber-stamped via bulk ungrounded exceptions merely to avoid migration work.

A revocation decision record may carry the following illustrative fields. This is illustrative business data, not a mandatory schema for any specific product:

```yaml
reviewItemId: review-2026-11-tenant-a-042
subjectId: employee-184
subjectType: HUMAN
grantId: grant-7831
roleId: support-case-handler
roleVersion: 12
resourceScope:
  tenantId: tenant-a
assignmentSource: DIRECT
snapshotVersion: snapshot-2026-11-01-003
decision: REVOKE
decisionReason: Employee transferred out of tenant A support department
reviewerId: manager-061
decidedAt: '2026-11-03T03:00:00Z'
executionState: PENDING
requiredOutcome: REMOVE_THIS_GRANT
correlationId: access-review-042
```

`decision: REVOKE` paired with `executionState: PENDING` indicates a decision exists without yet concluding permissions are revoked. Post-execution, record target system results and reconciliation timestamps; original decision data must be preserved or maintain a clear change history.

## 9. Acceptance scenarios to include in specifications

The scenarios below describe expected behavior for future implementation and verification; writing them does not mean any system has been tested.

**Self-review via API:** When an identity holding an admin role submits a retain decision for themselves, the API must reject per policy even if the UI hides the confirm button. Rejection events must hold enough data for investigation without logging auth secrets.

**Permissions change after opening screen:** Reviewer opens a role version having view-only permissions. Meanwhile, data-export permission is added to the role. Decisions submitted against the old version must force re-review; approval of view-only rights cannot legitimize new permissions.

**Connector returns partial data:** One source throws errors fetching nested groups. System must display incomplete data and block certifying the full scope dependent on that source, rather than treating unreadable parts as empty lists.

**Revoked yet cache holds permissions:** Post-revocation, check an already-signed-in session at the enforcement point. If the action remains permitted past committed time bounds, the item has not reached required state even though the membership row was deleted.

**Repeated revocation and re-granted permission:** If a connector retries after successful revocation, the task maintains consistent outcomes. If a new validly approved grant occurs afterward, the old decision tied to the old `grantId` must not auto-delete the new grant; meanwhile the new permission remains subject to corresponding review and grant policies.

**Expired exception:** Upon reaching expiration timestamp, the system executes the policy-defined action, reconciles, and escalates on failure. Sending a reminder email alone is insufficient to prove the exception lost effect.

## 10. Evidence and operational metrics

Review records must answer: who viewed which dataset, what they decided, on what rationale, who executed, what target state resulted, and when that was observed. Correlating IDs connecting review campaign, item, decision, and execution task enable tracing without relying on username searches.

Only authorized personnel may view sensitive review data. Decision history must be protected against unauthorized edits or deletions; valid edits must leave trails. Retention periods must be specified per control needs and data policies rather than retaining indefinitely by default. Logs should not contain passwords, tokens, or full business payloads just to prove a permission existed.

Useful metrics include:

- Percentage of in-scope grants included in reviews, reconciled against target sources and collection statuses.
- Overdue item rates, broken down by risk tier and cause.
- Time from revocation decision until enforcement points deny permissions per requirements.
- Count of decided items with failed execution or lacking reconciliation evidence.
- Count of active, overdue, or repeatedly renewed exceptions.
- Count of roles without valid owners and unresolved separation-of-duties conflicts.

A metric of "100% of managers clicked confirm" does not prove permissions are appropriate. Metrics need clear denominators and scopes; if a target system has not synced data, completing known items cannot count as covering the whole system.

## 11. Common specification errors

| Error-prone specification | Problem | How to clarify |
|---|---|---|
| "Periodic role review" | Unknown who, what, when, and closure grounds | Specify scope, cadence, triggers, decision makers, and evidence |
| Check only recently active accounts | Frequent usage does not prove valid privilege; low usage does not prove safe deletion | Combine duties, effective permissions, owner, and operational need |
| Retain permissions if manager does not respond | Excess privileges persist across cycles | Define reminders, escalations, and risk-based overdue actions |
| Removing role ends access | Other grant paths, caches, or old tokens may remain | Reconcile against revocation objective at enforcement points |
| Allow bulk approval hiding permission scope | Easy to mis-confirm sensitive rights or self-approve | Surface critical changes and enforce per-item controls |
| Close campaign once revocation commands fire | Commands may fail or not yet apply at targets | Separate decision from execution and confirm outcomes |
| Omit service accounts from review | Machine privileges persist long-term without human oversight | Attach owner, purpose, scope, and expiration conditions |

Role review creates value when linking business need to effective permissions and carrying decisions through to enforcement. A complete specification enables verifying both decision quality and permission-handling results rather than merely recording that a campaign occurred.

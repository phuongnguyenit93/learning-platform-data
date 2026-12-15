# Account and access recertification

## 1. Purpose and position in the account lifecycle

An account granted exact permissions on day one may no longer fit six months later. Employees change teams, contractors finish parts of their work, application owners depart, or technical accounts retain rights for closed projects. With only account creation and locking workflows, organizations can still accumulate unneeded accounts and permissions exceeding current needs.

**Account recertification** is the evidence-backed reconfirmation that an account still needs to exist, has an accountable owner, and holds an appropriate status. In practice, this typically pairs with **access recertification**: reconfirming each permission or permission group the account holds. This lesson uses both perspectives while clearly distinguishing decisions about the account from decisions about permissions.

Within foundational IAM, this activity connects account lifecycle management with RBAC, ABAC, SSO, workload identities, privileged access management, and auditing. The goal is sustaining least privilege over time rather than checking rights only at provisioning.

After this lesson, learners will be able to:

- Distinguish account recertification, access recertification, and user authentication.
- Identify who has authority to confirm business need, who understands technical impact, and who executes changes.
- Design a review cycle with clear scope, deadlines, evidence, and exception handling.
- Track from revocation decisions through permissions genuinely losing effect on target systems.
- Spot signs that a review cycle was completed only on paper.

## 2. What is being recertified?

### 2.1. Three different questions

| Question | Object to inspect | Example decision |
| --- | --- | --- |
| Is this account still needed and does it have a valid owner? | Account, sponsor, employment or contract status | Keep active employee's account; disable contractor's account whose contract ended |
| Is each existing permission still needed for current duties? | Roles, groups, direct grants, resource rights, grant conditions | Keep report-read rights; revoke bulk customer data export |
| Can the accessing person or workload prove its identity? | Credentials, MFA, certificates, tokens, sessions | Require MFA on sign-in or verify workload identity when issuing tokens |

The last question belongs to authentication and session control. It helps protect access yet cannot replace the first two questions. An account with strong MFA can still lack any business reason to exist. Conversely, an account confirmed necessary must still obey authentication policies.

### 2.2. Account-level decisions do not auto-approve all permissions

Suppose Lan moves from collections to analytics. The manager confirms Lan still works at the company, so the account must stay. However, rights to modify customer billing details may no longer be appropriate.

Therefore, store two separate conclusions:

```text
Lan's account: retain, valid business need exists.
Analytics data read rights: retain per current duties.
Billing modification rights: revoke due to role change.
```

If the UI offers only an "Approve account" button, reviewers may accidentally approve every accumulated right from the past. Good design allows inspecting and deciding at sufficient granularity, especially for sensitive permissions.

### 2.3. Relationship to other IAM mechanisms

- **Joiner–Mover–Leaver:** creates, adjusts, and revokes on lifecycle events. Recertification catches missed events or job changes not yet fully reflected.
- **RBAC:** checks both whether someone holds the right roles and whether rights inside a role remain appropriate. Approving a role assignment does not mean the role's design was reviewed.
- **ABAC:** checks attribute sources, attribute accuracy, and policies using them. Inspecting only group lists misses permissions granted by department, project, data classification, or resource relationships.
- **SSO and identity federation:** checks login ability via identity providers and accounts/rights on each app. A local account may still allow access outside SSO flows.
- **Privileged access management:** confirms both active admin rights and eligibility to activate rights when needed. Having no current admin session does not mean lacking ability to obtain admin rights.

Recertification is a periodic or event-driven governance control. It does not replace immediately handling departing accounts, compromised access, or known-wrong permissions.

## 3. Scope and review units

### 3.1. Choose units granular enough for decisions

Review units are typically one of these relationships:

```text
Identity → account on application
Account → role or group
Account → direct permission on resource
Workload identity → service or data access permission
Identity → eligibility to activate privileged role
```

For sensitive rights, display both the **grant path** and **actual capability**. Group name `FIN-OPS-L2` has little value if managers do not know it allows exporting financial data or editing vendor records.

An account may have multiple paths to the same permission. If warehouse read access comes from both Group A and a direct grant, removing from Group A is insufficient to revoke read capability. Reviews must clarify whether decisions target a specific assignment or full effective permissions.

### 3.2. Risk-based scoping

| Target group | Points to watch | Signals that may trigger extra review |
| --- | --- | --- |
| Employees | Current duties, direct manager, department changes | Team move, role change, project completion |
| Contractors and partners | Sponsor, contract, expiration date | Contract renewal, scope change, lost sponsor |
| External guests | Collaboration tie and resources truly needing sharing | Project end, resource owner change |
| Admin accounts | Privilege scope, standard/admin separation, activation eligibility | Operational duty changes, system sensitivity changes |
| Service accounts and workloads | Owner, dependent apps, environment, permissions, credentials | Workload retired, app re-architected, ops team dissolved |
| Shared or emergency accounts | Reason for existence, accountable owner, traceability, testing | Changes to authorized users or response procedures |

Cadences must be defined by the organization based on sensitivity, abuse impact, and applicable requirements. For example, an organization may review admin rights monthly and normal read rights quarterly. This is an illustrative choice, not a mandatory schedule for every system.

Event-driven reviews shorten the window inappropriate rights persist between periodic cycles. A department transfer can immediately trigger checks on old-department rights instead of waiting until quarter-end.

## 4. Input data and evidence

### 4.1. Minimum record for a review item

An item needs enough info for the assignee to make a concrete decision:

| Data group | Examples to store |
| --- | --- |
| Identity link | Stable HR or partner ID, app account ID, identity kind |
| Accountability | Manager, app owner, data owner, workload owner, or sponsor |
| Lifecycle state | Active, on leave, contract ended, expiration date |
| Current rights | Roles, groups, direct grants, resources, scope, grant paths |
| Business context | Duties, project, initial grant justification, need duration |
| Risk | Admin rights, sensitive data, potential separation-of-duties conflicts |
| Usage signals | Last use and recording source, API activity, privilege activation events |
| Source and freshness | Providing system, extraction timestamp, last reconciliation timestamp |
| Decision history | Who decided, decision, rationale, timestamp, exceptions, execution outcome |

Link using stable IDs rather than only display names or emails. Emails can change, recycle, or appear across systems in different forms. Mislinking identities corrupts both approvers and revocation targets.

### 4.2. Usage data is only one signal

"No login in 90 days" can suggest an account is unneeded, yet is insufficient to conclude. A standby account may be used only during disaster recovery. Workloads may access via API without generating interactive login events. Rights for year-end work may also see rare use most of the year.

The reverse matters too: recent usage does not prove usage remains authorized. Old rights can keep getting used after someone switches roles.

Consequently, retention decisions must tie to current need, an accountable owner, and suitable deadlines. Never rely solely on last-used timestamps.

### 4.3. Missing data must stay visible

Cases like missing managers, stale HR data, broken connector syncs, or undescribed permissions must be flagged as issues requiring action. Never turn "unknown" into "approved."

If an authorized person cannot be identified yet, route the item to a designated governance contact with a resolution deadline and accountable owner. Meanwhile, status remains inconclusive or an approved exception; never record it as a standard retention decision.

## 5. Who is accountable for confirming?

Managers understand job duties, yet may not understand technical permissions. App owners understand features, yet may not know whether an employee remains assigned to those duties. These two perspectives complement one another.

| Role | Primary responsibility |
| --- | --- |
| Manager or sponsor | Confirm employment relationship, duties, and current access need |
| App owner or data owner | Confirm privilege level, data scope, and impact of keeping or revoking |
| Workload owner | Explain what the workload serves, whether it runs, and needed permissions |
| IAM or campaign admin team | Prepare data, assign items, track deadlines, store decisions, coordinate execution |
| Target system ops team | Apply changes, verify outcomes, fix errors, reconcile |
| Security or risk governance team | Assess high-risk cases, SoD conflicts, exceptions per authority |
| Auditors or independent reviewers | Inspect process provability and outcomes within assigned scope |

For sensitive rights, policy may require confirmation from both business manager and data owner. User consent cannot replace authorized approver sign-off. If a reviewer is also the recipient, route to another authorized person to avoid self-approval.

Review delegations must log delegator, delegate, scope, and deadline. Changing assignees must not obscure who actually made the decision.

## 6. Designing a recertification campaign

### 6.1. Define policy before sending approval requests

Before starting, lock in:

1. In-scope systems, account types, and permission types.
2. Data snapshot time and how changes occurring mid-campaign are handled.
3. Authorized decision-makers and escalation recipients.
4. Decision options, required evidence, and mandatory rationale.
5. Response deadlines, execution deadlines, and non-response handling.
6. Exception conditions, eligible approvers, and expiration bounds.
7. Target verification methods and campaign closure criteria.

Non-response policies must exist upfront. Default revocation after deadlines may apply to some permission groups; critical operational rights may require escalation or specific change plans. Either way, non-response must never auto-count as valid confirmation.

### 6.2. End-to-end processing flow

```mermaid
flowchart TD
    A[Define scope and policy] --> B[Collect data and correlate identities]
    B --> C[Check freshness, owners, and grant paths]
    C --> D[Assign items to authorized reviewers]
    D --> E{Decision}
    E -->|Retain| F[Save need, evidence, and next review]
    E -->|Revoke or narrow| G[Create trackable change request]
    E -->|Missing info| H[Supplement data or escalate with deadline]
    E -->|Temporary exception| I[Approve risk, compensating controls, expiry]
    H --> D
    G --> J[Execute at grant source and target systems]
    J --> K{Reconciliation confirms outcome?}
    K -->|Not yet| L[Log error and assign remediation]
    L --> J
    K -->|Yes| M[Close item with execution evidence]
    F --> N[Summarize outcomes and backlog]
    I --> N
    M --> N
```

Campaigns must distinguish **decided** from **remediated**. A permission marked "revoke" remains an active permission until changes are applied and verified.

### 6.3. Point-in-time snapshots vs. changing data

Suppose permission lists are snapshotted on Monday. By Wednesday, a user switches groups or receives extra permissions. Conclusions based on Monday's snapshot do not automatically cover Wednesday's state.

A campaign should:

- Save the data version or timestamp used for decisions.
- Detect material changes before executing revocation decisions.
- Route new rights or out-of-snapshot changes into a separate control flow.
- Reconcile at campaign end to flag items needing reopening or supplemental review.

The aim is avoiding applying decisions to stale states while not overlooking permissions emerging while the campaign runs.

## 7. Decisions and states to keep separate

### 7.1. Commonly used conclusions

| Conclusion | Meaning | Accompanying evidence or action |
| --- | --- | --- |
| Retain account or permission | Current need confirmed | Confirmer, rationale, scope, next review milestone |
| Revoke permission | An assignment or capability is no longer valid | Exact permission to drop, grant source, completion due |
| Narrow permission | Access still needed at a smaller scope | Target permissions needed and how to verify old ones ceased |
| Disable account | Account no longer needed active or lacks valid principal | Plan for sessions, dependencies, data, state reconciliation |
| Needs more information | Insufficient basis to conclude | Missing details, provider, resolution deadline |
| Time-bound exception | Temporarily retain access despite unmet policy | Risk acceptor, reason, compensating controls, expiry, post-expiry action |

Account deletion typically impacts data, audit history, and app links. Concluding "no longer needs access" usually leads first to disabling or revoking; deletion must follow separate retention and data governance workflows. Never assume review outcomes always permit immediate deletion.

### 7.2. Tracking two status axes

The example below is an illustrative model, not mandatory status names:

```text
Review status:
PENDING_REVIEW → RETAIN / REVOKE / REDUCE / NEEDS_INFO / EXCEPTION

Remediation status, applied to decisions needing changes:
NOT_STARTED → IN_PROGRESS → VERIFIED
                         ↘ FAILED → IN_PROGRESS
```

An item with `decision = REVOKE` and `remediation = FAILED` must appear in the open backlog. If a system has only a "Done" status, operators can confuse clicking approve with permissions actually being removed.

Exceptions also need separate tracking. At expiration, take policy action: revoke, reopen for review, or renew via a fresh authorized decision. Never auto-extend exceptions simply because nobody acted.

## 8. From decision to permissions genuinely revoked

### 8.1. Changing the right grant source

The grant path dictates where execution must happen:

| How permission is granted | Where to handle | Risk if editing only one spot |
| --- | --- | --- |
| Group membership in identity system | Source group and sync mechanism to apps | Editing in the app may be re-granted on next sync |
| Role or direct grant inside app | App authorization configuration | Dropping SSO group leaves direct grants intact |
| Nested groups or multiple roles | Assignment paths yielding effective rights | Dropping one group leaves access via another |
| Attribute-based policies | Attribute source and/or policy matching business reality | Faking attributes to dodge rights corrupts identity data |
| On-demand privileged access | Activation eligibility, active grants, related sessions | Current session ends yet user can re-activate |

If every member receives an inappropriate permission from the same role, the issue may lie in role design. Log a task to fix the permission model rather than repeatedly stripping individuals every review cycle.

### 8.2. Handling sessions, tokens, and federated access

Locking an account at the identity provider typically affects new logins through that flow, yet does not guarantee every app session ended. Apps may hold separate session cookies. Issued access tokens may stay accepted until expiry if systems lack corresponding checks or revocation.

Depending on architecture and system capabilities, remediation may need:

- Removing roles or rights at target apps.
- Revoking sessions and refresh tokens per supported mechanisms.
- Handling related API keys, certificates, or workload credentials.
- Checking local accounts, backup login methods, and SSO-bypassing paths.
- Determining remaining permission usability windows from caches or token lifetimes.

Never infer that a successful sync notice means all access capabilities vanished. For example, a SCIM provisioning connector may update account status while session termination and token revocation belong to a different app flow.

For privileged rights needing urgent revocation, waiting out token expiry may fail response requirements. Use blocking or revocation mechanisms supported by the architecture, documenting limits where instant cutoff is unavailable.

### 8.3. Verifying via reconciliation

Completion evidence can include:

1. Change request accepted by the target system.
2. Read-back showing account or assignment in desired state.
3. Other related grant paths evaluated.
4. Session and credential requirements handled within applicable scope.
5. No automatic re-grant detected on the next relevant sync check.

If live permission testing is needed, use approved testing methods scoped to the capability being checked. Never ask reviewers to sign in using someone else's credentials or perform actions impacting real data just to "test whether access remains."

## 9. End-to-end example: contractor retains account after project scope change

### 9.1. Data at start of review

Minh An Company has contractor Huy supporting a sales reporting project. The contract has one month left, yet payment reconciliation duties have ended.

| Component | Discovered state |
| --- | --- |
| Account in identity system | Active, sponsor is project lead |
| Group `sales-report-reader` | Needed for current work |
| Group `payment-ops` | Granted earlier, allows editing payment details |
| Direct app data-export right | No longer required in current work scope |
| Local account inside app | Still exists from before SSO integration |
| Access expiration | Not yet linked to contract expiration date |

Asking only "Does Huy still work with the company?" yields yes and leaves all old permissions intact. Questions must drill down to each permission and access path.

### 9.2. Evidence-based decisions

- Sponsor confirms Huy still needs the account for the remaining month.
- Data owner confirms only report reading is needed; payment editing and data export are no longer appropriate.
- App owner confirms the local account is no longer needed as a separate login path after dependency checks.
- IAM sets an access end milestone tied to the contract and identifies handlers if renewed.

A decision item may be saved as:

```json
{
  "campaignId": "RECERT-EXAMPLE-01",
  "identityId": "contractor-042",
  "targetAccountId": "billing-account-781",
  "reviewItemId": "item-118",
  "scope": "membership:payment-ops",
  "snapshotVersion": "snapshot-01",
  "decision": "REVOKE",
  "reason": "Payment reconciliation work ended",
  "reviewerId": "data-owner-009",
  "decidedAt": "2026-11-20T03:00:00Z",
  "remediationDueAt": "2026-11-21T03:00:00Z",
  "remediationStatus": "NOT_STARTED"
}
```

This is only one item covering group membership. Direct data-export rights and local login paths need separate or linked action items so they are not dropped under a generic "revoke payment rights" label.

### 9.3. Execution and closing items

Operations removes Huy from the source group, revokes direct rights, and handles local login paths per app design. They then re-check effective permissions and remaining sessions as required. Report-read access remains so Huy continues confirmed work.

Only after reconciliation succeeds do revocation items transition to `VERIFIED`. If a connector errors removing the group, the item remains open backlog even though sponsor and data owner finished reviewing.

On the contract expiration date, the contract-end workflow must handle the account on event. Never wait for the next recertification cycle to decide whether to stop access.

## 10. Cases requiring dedicated consideration

### 10.1. Workload identities and service accounts

You cannot ask whether a service account "still works here" using an HR model. Confirm the dependent workload or process still exists, who owns it now, and whether permission scope remains appropriate.

Records should link the account to app, environment, accountable team, and purpose. If the owner leaves, transfer accountability to a valid person or team while preserving concrete responsibility; renaming the owner alone does not prove the workload still needs all rights.

Never rely solely on "no logins" to auto-lock service accounts. Inspect machine activity, schedules, dependencies, and operational impact. When revoking, plan handling of both permissions and related credentials, with post-change verification.

### 10.2. Emergency accounts

Emergency accounts may be intentionally kept ready yet rarely used. Recertification must inspect reason for existence, eligible users, credential protection, logging, and usability in expected scenarios.

Retention decisions must cite response policies and appropriate test evidence. "Not used recently" is insufficient to delete; "this is an emergency account" is likewise insufficient for indefinite exemption from review.

### 10.3. Shared accounts and orphan accounts

Shared accounts obscure who is accountable and who actually exercised permissions. If still needed per policy, require an owner, list of authorized users, and corresponding traceability.

Orphan accounts lack reliable links to valid principals or owners. This is a data and governance issue needing handling, with urgency dictated by permissions and exposure. Investigate, escalate, and decide status by risk; never assign to an arbitrary person just to complete a form.

### 10.4. Separation of duties conflicts

Two permissions may each look reasonable alone yet conflict when held by the same person. For example, someone able to both create vendors and approve payments to those vendors may violate organizational separation-of-duties policies.

Recertification should flag permission combinations needing inspection, identify authorized handlers, and record outcomes. When accepting exceptions, specify scope, duration, and compensating controls, such as independent approval for relevant transactions.

## 11. What to automate, where to keep human accountability?

Automation helps with data collection, reviewer suggestions, flagging risky rights, deadline reminders, generating change requests, and reconciling results. These tasks reduce repetition and route anomalies to the right people.

Do not automatically treat signals like "recent login," "approved last cycle," or "manager did not respond" as proof of current need. If policy allows auto-certifying a low-risk permission group, require clear criteria, valid data, and explainability for why each item qualified.

Pseudocode for a revocation decision flow might look like:

```text
handle_revoke(review_item):
    verify_decision_authority(review_item)
    verify_target_identity_mapping(review_item)

    current_state = read_current_target_state(review_item.target)
    if material_change_since_snapshot(review_item, current_state):
        route_for_reassessment_with_deadline(review_item)
        return

    change = create_or_get_change(review_item.id, review_item.scope)
    apply_revocation_at_authoritative_source(change)

    result = reconcile_expected_and_observed_access(change)
    if result.satisfies_revocation_criteria:
        record_verified_evidence(review_item, result)
    else:
        record_open_remediation(review_item, result)
        escalate_by_policy(review_item)
```

The pseudocode reflects three requirements: identify the right target, avoid acting on substantially changed state, and close items based on reconciliation. Detecting changes must not hang items indefinitely; enforce resolution deadlines and escalation paths.

`create_or_get_change` illustrates tying change requests to a stable review-item ID. When retrying after errors, avoid creating duplicate jobs or hitting the wrong account. Exact implementation depends on connector and target system capabilities.

## 12. Metrics and audit records

### 12.1. Measure both decisions and outcomes

| Metric | Interpretation | What to avoid |
| --- | --- | --- |
| Coverage rate | Accounts or permissions entered into review over total reconciled in-scope count | Reporting 100% on an input list missing systems |
| On-time conclusion rate | Items with valid conclusions on time over total items requiring conclusion | Counting `NEEDS_INFO` or non-response as completed |
| Verified revocation rate | Items needing revocation verified complete over total items decided to revoke | Counting dispatched tasks as invalidated permissions |
| Remediation time | Time from decision to verified completion | Averaging only closed items and hiding long-stalled items |
| Overdue backlog | Count, age, and risk level of unresolved items | Mixing admin rights and normal read rights indiscriminately |
| Unidentified owner rate | Items lacking valid owners over total in-scope items | Randomly assigning owners to shrink report rates |
| Active and overdue exceptions | Volume, scope, and age of exceptions | Turning every hard issue into a non-expiring exception |

For example, a cycle has 200 items, with 30 needing revocation. If all 30 are decided yet only 24 are verified remediated, verified revocation remediation rate is `24 / 30 = 80%`. The remaining six items must stay visible as backlog. High decision rates cannot conclude that all unneeded rights were eliminated.

### 12.2. What must evidence answer?

An item's record must help answer:

- Which account or permission was reviewed, in which system, and based on data from when?
- Who had authority, who actually decided, and on what basis?
- If changes were needed, which tasks ran and what were target-system outcomes?
- Are there exceptions, sync errors, alternate access paths, or unresolved limits?
- When must it be reviewed again, and who owns follow-up?

Logs and evidence must be protected from tampering, viewer-restricted, and retained per organizational policy. Review records may hold HR data and sensitive permission descriptions; never put passwords, tokens, or access secrets into approval justifications.

## 13. Common mistakes and improvements

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Bulk-approving without seeing permission meaning | Reviewers do not know which capabilities they kept | Show permission descriptions, risk, and diffs vs. prior cycle; require rationale where needed |
| Confirming only that user still works | Old-role rights persist | Separate account decisions from meaningful permission or group decisions |
| Checking rights only at the SSO system | Misses local accounts and direct permissions | Reconcile accounts and rights on target apps, including alternate access paths |
| Keeping rights because previously approved | Errors repeat across cycles | Require current duty justification and watch lifecycle changes |
| Using recent activity as sole proof | Validates continued use of disallowed rights | Combine business need, authority, and usage signals |
| Closing item right upon filing revocation ticket | Reports completion while permissions remain | Close remediation only after reconciliation evidence |
| Removing only one grant path | Rights persist via nested groups or other grants | Inspect effective permissions and related grant paths |
| Treating non-response as keeping rights | Non-reviewers yield "approved" outcomes | Enforce deadlines, escalations, and defined defaults |
| Exceptions without expiration | Inappropriate rights become permanent state | Attach expiration date, owner, and expiry actions |
| Failing to validate input data | Process-compliant decisions on wrong target or state | Check identity links, data freshness, and connector status |

## 14. Practice: designing a small review cycle

Choose a hypothetical application with employees, contractors, one admin account, and one service account. Create a list of roughly ten permission items to practice workflow design without connecting to live systems.

1. Specify account, owner, reason for existence, and grant paths.
2. Include a department transfer, an expiring contract, and a permission granted from multiple sources.
3. Assign need confirmers and permission-level confirmers.
4. Record separate decisions for accounts and permissions needing changes.
5. Define required evidence to verify each change completed.
6. Simulate one revocation failure and one missing-owner item; define state, deadline, and escalation path.
7. Compute conclusion rate and verified remediation rate separately.

Deliverables should be a traceable decision list and an open remediation backlog. Readers of the record should see which permissions still persist, who is accountable, and when follow-up must occur.

## 15. Principles to remember

Recertification adds value when it connects **current need**, **authorized decision-makers**, **clear decisions**, and **actual system state**. Keeping an account does not mean keeping every permission; strong authentication does not prove a permission remains needed; a revocation decision also does not prove the permission ceased taking effect.

A sound workflow uses sufficiently fresh data, checks both human and workload identities, handles distinct grant paths, and tracks exceptions to expiration. The outcome is not merely a clicked-through approval list, but evidence that accounts and permissions still serve real work, with verified changes or clearly owned remediation backlogs.

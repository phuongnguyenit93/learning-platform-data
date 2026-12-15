# Account review: Reviewing accounts in the identity lifecycle

An account created under proper procedures can still become a risk months later: an employee switches roles yet keeps old rights, a contractor's contract ends, an admin account loses its accountable owner, or a task-running identity keeps higher privileges than currently needed. Account review is the activity of re-checking the appropriateness of an account and its associated permissions at a specific point in time.

In identity and access management (IAM), this activity connects provisioning, changes, and revocation into a verifiable lifecycle. The goal is not merely making the account list shorter, but confirming that every identity still has a reason to exist, an accountable owner, and only the necessary level of access.

## 1. Outcomes to achieve after this lesson

After this lesson, you will be able to:

- Distinguish reviewing account existence from reviewing effective access permissions.
- Identify data sources, scope, and authorized approvers.
- Spot orphan accounts, accounts no longer needed, and accumulated permissions after job changes.
- Design decisions to retain, reduce, suspend, or revoke with evidence and deadlines.
- Handle human identities, privileged accounts, and workload identities distinctly.
- Verify changes took effect on target systems while retaining an audit trail.

## 2. Which questions does account review answer?

A good review cycle answers at least five questions for each account in scope:

1. **Whom or which workload does the account belong to?** Is there a reliable mapping to an employee, contractor, app, or service?
2. **Does the account still need to exist?** Is the related employment, contract, or service still active?
3. **Who is accountable?** Is there a business owner and someone able to execute remediation?
4. **Are current permissions appropriate?** Which rights are still needed, which are redundant, and are there conflicting rights or unneeded privileges?
5. **Have decisions been executed?** Have target systems, sessions, tokens, and related credentials been properly handled?

Do not collapse everything into a single "Approve" checkbox. You may need to keep an employee's account so they can keep working, while simultaneously removing an admin role or narrowing permitted data scope.

### 2.1. Account review vs. access review

| Aspect | Account review | Access review |
| --- | --- | --- |
| Primary object | Account record and principal relationship | Roles, groups, attributes, policies, and effective permissions |
| Typical question | Is a departed person's account still active? | Does a transferred person still hold old data-export rights? |
| Possible decisions | Retain, update owner, suspend, revoke account | Retain, reduce, remove group, change role, time-bound access |
| Key evidence | HR status, contracts, owner, purpose | Current duties, accessible resources, grant path |

In practice, the two activities should connect. Confirming "the employee still works here" is insufficient to confirm all of that employee's permissions are reasonable.

## 3. Define scope before requesting approvals

Scope must describe systems, identity types, data cutoff time, and permission types to review. Example:

> Review accounts and access permissions for the customer support system and operational data warehouse as of 09:00 on 2026-10-12; including employees, contractors, separate admin accounts, and service identities able to read customer data.

Also state what is excluded. If this cycle only checks groups in the identity provider (IdP) without data on permissions granted directly inside apps, results must not be described as having reviewed all effective app permissions.

### 3.1. Identity types easily overlooked

- **Employee and contractor accounts:** check employment status, current role, end date, and sponsoring unit.
- **Separate admin accounts:** link to the accountable personal identity, inspect privilege need and privileged-management mechanisms if any.
- **Service accounts:** identify using apps, owner, and operational dependencies before making changes.
- **Federated workload identities:** inspect which workloads may obtain tokens, trust subjects, federation conditions, and permission scopes; there may be no traditional user account to list.
- **Emergency accounts:** verify custodians, usage controls, testing, and access trails per emergency procedures.
- **Remaining shared accounts:** require owners, justification, and traceability mechanisms; lacking attribution is a finding requiring remediation.
- **Local app accounts:** may exist independently of SSO and not appear fully in IdP user lists.

One person holding multiple accounts is not automatically wrong. Daily work accounts and admin accounts may be separated to curb privilege usage. What must be checked is their purpose and the link between them.

### 3.2. Risk-based cadence

Periodic reviews can be combined with event-driven reviews. Internal example: privileged accounts reviewed monthly, standard permissions quarterly, and contractor accounts checked at contract renewal. These are illustrative choices, not mandatory cycles for every organization.

Events that should trigger early checks include department transfers, manager changes, contract termination, service owner changes, app retirement, or anomalous access detection. Offboarding revocation must follow timely event-driven workflows; never wait until the next review cycle.

## 4. Collecting sufficient data for decisions

Each source reflects part of the truth. HR shows employment relationships; the IdP shows identity status and authentication; target apps show local accounts and actual permissions. Data must be reconciled rather than assuming one source holds complete information.

| Data group | Suggested content | Used to check |
| --- | --- | --- |
| Identity | Stable principal ID, identity type, account ID, system | Match the right account to person or workload |
| Lifecycle | Start date, end date, status, unit, manager | Employment relationship and active need |
| Ownership | Sponsor, app owner, workload owner | Accountability to decide and remediate |
| Permissions | Roles, direct and nested groups, direct grants, relevant attributes | Effective permissions and grant sources |
| Activity | Latest authentication, API call, or job run, log coverage | Usage signals and signal confidence |
| Controls | Suitable auth methods, MFA compliance status, privileges, permission expiry | Alignment with account protection requirements |
| Prior outcomes | Exceptions, expiration dates, decisions, execution evidence | Expired rights or recurring issues |

Save data collection timestamps and sources per information group. A permission export from last week and an HR export today can create time-skew discrepancies rather than true provisioning errors.

### 4.1. Correlate identities using stable IDs

Display names and emails can change or be recycled. Prefer correlating by HR ID, contractor ID, or an agreed immutable principal ID across systems. When unmatchable, mark "unidentified principal" for investigation instead of auto-assigning to someone with a similar name.

Failing to match an account to HR is also insufficient to conclude deletion: it could be a service account. However, accounts without an identified principal or confirmed owner must enter a time-bounded handling workflow.

### 4.2. Reading inactivity signals properly

"No login in 90 days" is a signal to check, not sole proof an account is no longer needed:

- Work may occur quarterly, seasonally, or during incidents.
- Service accounts may use APIs without interactive sign-ins.
- A log source may omit certain regions, apps, or auth methods.
- Active sessions or tokens may keep working without generating new login events under your counting method.

Conversely, recent logins only prove recorded activity occurred; they do not prove the activity was permitted or current rights remain needed. A departed person's account still needs processing even if it saw a recent login.

## 5. Assigning the right approvers

Approvers must understand the needs they certify. The IAM team can run campaigns, yet does not inherently know every business need for every account.

| Role | Primary responsibility |
| --- | --- |
| Manager or sponsoring unit | Confirm user retains an organizational relationship and job need |
| App owner or data owner | Confirm permission scope fits functions and data |
| Workload owner | Confirm service purpose, dependencies, and access need |
| IAM team or system admins | Collect data, organize reviews, implement and reconcile changes |
| Security or independent control team | Handle high-risk exceptions, SoD conflicts, and evidence checks when needed |

Practical principles:

- Users may provide justification, yet never self-approve their own privileges.
- Sensitive accounts may require confirmation from both manager and resource owner.
- Absent approvers need clear delegation mechanisms; never reassign to an arbitrary person just to boost completion rates.
- Non-response is an overdue state needing reminders and escalation, never implicit approval.
- If organizational policy suspends access when overdue, execution must follow published policies and operational safety workflows.

To curb rubber-stamp bulk approvals, review screens or forms should present actual permissions in business terms. "Can export full customer records" supports better judgment than an undescribed group code like `grp_ops_27`.

## 6. Review workflow from data to completion evidence

```mermaid
flowchart TD
    A[Lock scope and data cutoff] --> B[Reconcile identities and effective permissions]
    B --> C[Classify risk and assign reviewers]
    C --> D[Make decisions with rationale and deadlines]
    D --> E{Changes needed?}
    E -->|Yes| F[Execute at grant source and target systems]
    E -->|No| G[Save confirmation with evidence]
    F --> H[Read back state and verify effectiveness]
    H --> I{Desired state reached?}
    I -->|No| F
    I -->|Yes| J[Close review item and save audit trail]
    G --> J
```

### Step 1: Lock scope and data snapshot

Record campaign ID, systems, account types, data cutoff timestamp, response deadline, owner, and escalation criteria. Flag sources that are missing or insufficiently reliable.

Snapshots help reviewers and auditors see which state decisions relied upon. Even so, if new events like offboarding arrive during a review, lifecycle workflows must process them immediately and update related evidence.

### Step 2: Reconcile accounts, principals, and permissions

Link app accounts to source identities; locate ownerless accounts, expired employment relationships, or cross-system state drift. Identify all significant permission-granting paths before requesting review.

For accounts spanning multiple apps, a unified identity profile can help, yet decisions and evidence are still needed per system. Successful revocation in one app does not prove remaining apps were handled.

### Step 3: Classify and prioritize

Prioritize cases like departed employees holding active accounts, ownerless accounts with privileges, expired exceptions, accounts reaching sensitive data, or SoD-conflicting permissions.

Distinguish data errors from business conclusions. If HR data is missing or logs are incomplete, the appropriate decision may be "needs investigation," with an owner and deadline. Never use missing data as an excuse to certify keeping permissions indefinitely.

### Step 4: Record actionable decisions

A decision must specify object, action, rationale, accountable party, and deadline. Useful states include:

| Decision | When applied | Required details |
| --- | --- | --- |
| Retain | Valid principal, confirmed need, appropriate rights | Confirmer, rationale, next review milestone |
| Reduce or modify rights | Account still needed, yet permissions are excessive or wrong | Rights to remove, rights to keep, grant source |
| Suspend | Need to block access while verifying or awaiting revocation | Suspension scope, impact, reopen conditions |
| Revoke account | Need ended and disposition defined | Systems, sessions, credentials, related assets |
| Time-bound exception | Temporary need accepted by authorized party | Deadline, compensating controls, risk acceptor |
| Needs investigation | Insufficient evidence to conclude | Missing data, data provider, response due, escalation step |

"Keep because still in use" is usually insufficient. Reviewers must explain the job need or service dependency, especially for sensitive rights.

### Step 5: Execute changes

Identify the authoritative source managing permissions to prevent re-provisioning. If IdP groups sync down to apps, removing app-local permissions while leaving group membership intact can cause the next sync to restore them.

Depending on the system and decision, actions may include:

- Removing roles, groups, direct grants, or adjusting ABAC attributes.
- Disabling or revoking accounts at the right management source and target systems.
- Revoking sessions, refresh tokens, API keys, app passwords, or standalone access methods when within scope.
- Handling OAuth app consents or grants if they constitute excess or disallowed paths.
- Transferring resource ownership, scheduled jobs, and work data per workflow before deleting accounts.
- Updating provisioning policies so changes persist across subsequent syncs or provisioning runs.

Suspension does not equal deletion. Account deletion, asset handoff, and evidence retention must follow organizational data lifecycle workflows; never bulk-delete merely to hit review completion metrics.

### Step 6: Verify and close the review item

Successfully dispatched change commands or closed tickets do not prove permissions lost effect. Read back state from target systems, inspect sync outcomes, check remaining grant paths, and run authorized access tests where needed.

If systems have sync lag or permission caches, log change time and verification time. While waiting, decisions remain in progress or pending verification. When urgent blocking is required, use system-appropriate blocking measures rather than assuming sync finishes immediately.

## 7. Reviewing effective permissions instead of just role lists

A permission can originate from multiple sources. Removing one grant path may not eliminate access if another path remains.

### 7.1. RBAC and nested groups

Suppose account `u-1042` reads reports via two paths:

```text
u-1042 -> group support-tier2 -> role report-reader
u-1042 -> group incident-response -> group report-operators -> role report-reader
```

Removing `support-tier2` still leaves report reading via `incident-response`. Reviews must display effective roles and critical grant paths, not merely directly assigned groups.

Also weigh side effects: removing a shared group can strip other valid permissions. Decisions should specify which capability to revoke, and implementers must select the right change.

### 7.2. ABAC and authorization attributes

With ABAC, permissions may depend on department, project, HR status, data classification, or access context. Reviewing roles alone can miss stale attributes still permitting access.

For example, someone leaving Project A still carries `project=A`, letting policies keep granting project document reads. Check attribute update sources and effective access decisions, not merely whether the account is active.

### 7.3. SSO, OAuth/OIDC, and app sessions

The IdP may control subsequent SSO authentications, yet apps hold separate sessions, local accounts, or independent credentials. Locking a user at the IdP is not proof every access path was revoked.

With OAuth/OIDC, distinguish user accounts, login sessions, grants, access tokens, and refresh tokens. OIDC adds an identity layer atop OAuth; ID tokens do not replace resource-side permission checks. Revoking refresh tokens can block minting new access tokens per supported mechanisms, while issued access tokens may stay accepted until expiry if resources do not check revocation state.

In account reviews, what must be proved is that access decisions took effect at the resource. How that is achieved depends on each system's session, token, revocation, and policy mechanisms.

## 8. Dedicated handling for service and privileged accounts

### 8.1. Workload identities need operational evidence

Do not use "last interactive login" to conclude a service account is inactive. Appropriate evidence includes API call logs, job runs, token issuances, or workload owner confirmation.

Before revoking, know:

- Which apps, jobs, or environments depend on that identity.
- Which resources are accessed and minimum rights for the mission.
- Current owner and successor if the owner leaves.
- Where credentials are managed; never put secrets into review records.
- How to migrate identities, narrow rights, or retire services with controlled impact.

If a workload uses identity federation to obtain short-lived credentials, review trust conditions and granted scopes. Never skip it simply because no long-lived password exists.

### 8.2. Standing privileges vs. eligible-to-activate rights

When temporary elevation mechanisms exist, reviews must examine both active privileges and eligible-to-activate rights. Someone without a current admin session can still self-activate a high-impact role if eligibility remains.

Verify activation approvers, durations, auth conditions, and usage trails per organizational policy. For emergency accounts, do not revoke merely for rare usage; assess backup purpose, accountability, protection, and controlled test results.

## 9. Example: a review cycle with four distinct scenarios

Minh An Company cuts off review data on 2026-10-12 for its customer support system and reporting warehouse. Names, accounts, and dates below are synthetic.

| Account | Evidence | Decision | Verification method |
| --- | --- | --- | --- |
| `lan.work` | Lan moved from support to training; still needs docs yet retains full customer export rights | Retain account, remove unneeded data-export capability | Cross-check groups, direct rights, and test export via authorized test workflow |
| `vendor.07` | Contract ended 09/30; app still enables local account with unexpired session | Revoke access paths per contract-end workflow | Inspect IdP, target account, sessions, and related standalone credentials |
| `svc-monthly-report` | No interactive logins; logs show job ran 10/01; has owner | Retain identity, reduce from modify to read-only if task needs only reads | Confirm valid queries succeed and writes are blocked |
| `admin-legacy` | Unmatched principal; system owner unconfirmed on need; holds admin rights | Prioritize investigation, apply restrictions per risk and actual dependencies | Identify owner, inspect dependent jobs, document control effectiveness evidence |

The key point is that identical signals can lead to different actions. Low activity on an emergency account may be fitting; recent activity on an expired contractor account signals urgent action.

### 9.1. Example decision record

The illustrative record below describes reducing rights for `lan.work`. This is a reference data structure, not configuration for a specific product.

```json
{
  "reviewId": "AR-2026-10-0042",
  "snapshotAt": "2026-10-12T09:00:00+07:00",
  "subjectId": "EMP-1042",
  "accountId": "lan.work",
  "system": "customer-support",
  "accountDecision": "KEEP",
  "accessDecision": "REDUCE",
  "removeCapabilities": ["customer.bulk-export"],
  "keepCapabilities": ["training.read"],
  "reason": "Transferred to training department; no longer tasked with data export",
  "reviewers": ["manager-training", "owner-customer-data"],
  "remediationOwner": "iam-operations",
  "dueAt": "2026-10-14T17:00:00+07:00",
  "executionState": "PENDING",
  "evidenceRefs": ["hr-change-1042", "access-snapshot-20261012"]
}
```

The decision is approved yet `executionState` remains `PENDING`, so this item is not done. After execution, append execution time, concrete changes, verifier, actual state, and evidence references. Avoid placing passwords, tokens, or customer data in records merely to prove permissions.

## 10. Using automation to assist, with clear boundaries

Automation fits data aggregation, finding review candidates, overdue reminders, and post-change state reconciliation. Detection rules should return both reasons and missing data so reviewers understand why an account was listed.

```text
For each account in snapshot:
    if account is enabled and employment relationship is confirmed ended:
        create high-priority finding for revocation workflow

    if principal or owner is unidentified:
        create owner-verification request with deadline

    if exception has expired:
        require revocation or new approval before continuing exception

    if holds sensitive privileges unexplained by current duties:
        require resource owner to evaluate rights

    if no activity recorded:
        check account type and log coverage
        flag candidate for inspection only, do not conclude deletion
```

This is detection logic for review. Automated actions like suspension or revocation require sufficiently reliable criteria, defined policies, error handling, and outcome verification. Never turn missing data into a definite conclusion that an account is no longer used.

## 11. Measuring effectiveness without confusing approval with completion

A review cycle can hit 100% responses while leaving many permissions unremoved. Separate metrics by status and risk level.

| Metric | Interpretation |
| --- | --- |
| Data coverage | How many in-scope systems, account types, and permission sources had usable data |
| Decision rate | Items with valid final decisions divided by total in-scope items |
| Remediation verification rate | Items needing changes verified complete divided by total items needing changes |
| Revocation time | Time from defined trigger milestone until verified revocation |
| Overdue exceptions | Exceptions still retaining access past approved deadlines |
| Permission reappearance | Revoked permissions unintentionally re-granted afterward |
| Missing-owner findings | Accounts or workloads lacking confirmed accountable owners |

Example: a campaign has 100 items and all 100 are decided; 20 require reduction, only 12 are verified done. Decision rate is 100%, while remediation verification rate is 60%. The remaining 8 items still require tracking and must not be masked by response rates.

If the denominator is zero, display "not applicable" alongside counts rather than defaulting to 100%. Also state excluded systems and data gaps so readers do not misread coverage.

## 12. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Bulk-approving by name list | Unclear which rights reviewers actually inspected | Display access capabilities, grant sources, and business reasons |
| Confirming only that employee still works | Misses old rights after job transfers | Compare current duties against effective permissions |
| Reviewing accounts only at the IdP | Misses local accounts and standalone access paths | Reconcile target system data and actual auth mechanisms |
| Removing one group and closing ticket | Rights persist via other groups or direct grants | Verify grant paths and resource-level outcomes |
| One inactivity threshold for all accounts | Breaks periodic jobs or misses API usage | Choose evidence by identity type and operational traits |
| Leaving ownerless accounts untouched indefinitely | Accumulates unaccountable identities | Set verification deadlines, escalations, and disposition decisions |
| Non-expiring exceptions | Temporary rights become permanent | Record deadline, owner, and revocation conditions |
| Closing review right on command dispatch | Misses sync errors or permission caches | Read back state, verify effectiveness, store evidence |

## 13. Minimum evidence for handing off outcomes

Every campaign needs scope, data cutoff, used sources, coverage limits, and accountable owners. Per review item, retain:

- Account, principal, system, and permissions at review time.
- Reviewer, approval authority, decision, rationale, and decision timestamp.
- Approved exceptions with deadlines and compensating controls if any.
- Required actions, implementer, deadline, and change outcomes.
- Target verification evidence, verification time, and open issues.

Review records hold personnel and access capability details, so restrict viewers, protect against tampering, and retain per organizational policy. Never turn review reports into a central store of authentication secrets.

A deliverable outcome clearly states what was confirmed, what changed, and what still requires action. Thus, account review becomes a mechanism maintaining appropriate access throughout the identity lifecycle, rather than a one-time list sign-off.

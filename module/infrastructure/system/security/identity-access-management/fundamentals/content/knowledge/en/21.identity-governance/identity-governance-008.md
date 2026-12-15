# Privileged Access Review

## 1. What does a privileged access review answer?

**Privileged access review** is the process of re-evaluating whether an identity should retain the ability to perform actions with major impact on systems, data, or access control mechanisms.

A review decision must answer:

- Which identities hold or can activate special privileges?
- Which resources and environments do those privileges affect?
- Do current job duties still require that permission scope?
- Was the permission granted via an authorized source, under appropriate controls?
- If access must be reduced or revoked, which change actually eliminates the access capability needing removal?

In identity governance, provisioning approval is a point-in-time decision. Privileged access review re-examines that decision after work duties, personnel, resources, or policies have changed.

For example, Linh previously needed production admin access to resolve an incident. The incident closed, yet the permission group remained. A review must determine whether Linh still holds regular operational duties or only needs the ability to activate privileges during assigned on-call shifts. Asking merely "Is Linh an engineer?" is insufficient to retain permanent production admin rights indefinitely.

## 2. Identifying privileges by actual impact

Privileges do not reside solely in roles containing the word "admin." A permission can be considered privileged due to its ability to alter systems, access sensitive data, grant permissions to others, or disable monitoring mechanisms.

| Capability | Examples of impact requiring review |
| --- | --- |
| Identity administration | Creating accounts, resetting authentication factors, modifying login policies |
| Authorization changes | Assigning roles, editing policies, managing groups that grant admin rights |
| System control | Modifying production configs, deploying code, running elevated commands |
| Data administration | Reading broad datasets, editing critical records, changing database permissions |
| Secret and workload identity management | Reading secrets, issuing credentials, changing service execution identities |
| Protective control management | Disabling logging, editing alerts, altering control policies |
| IAM/PAM/IGA infrastructure administration | Editing approval flows, activation conditions, or revocation scopes |

Someone holding permission solely to edit deployment pipelines can indirectly run code under a highly privileged service identity. A group manager can add themselves or others into an admin group. These paths must be identified by actual capability, even if the initial role name is not administrator.

Nor should one conclude that every config-edit permission leads to full admin rights. Impact also depends on target resources, conditions, boundary policies, and other controls. When evidence is insufficient, document the undetermined part and assign an analyst rather than labeling it safe by default.

## 3. Defining review unit and scope

### 3.1. A "user — role" line is usually insufficient

The review unit should express relationships across:

```text
Identity
    -> execution account
    -> grant path or activation path
    -> effective permission/action
    -> resource and environment
    -> conditions, duration, and control mechanisms
```

For instance, for the same operations role, one person may activate it only with approval for short bursts while another holds standing access. The two cases do not share the same exposure and should not be reviewed under one generic description.

A review record may contain:

| Component | Information needed |
| --- | --- |
| Subject | Stable ID, identity type, employment relationship status |
| Account | Standard account, separate admin account, workload identity, or emergency account |
| Permission | Permission ID, definition version, actions, and resources |
| Source | Direct grant, group, role, delegation, identity federation, or activation mechanism |
| Scope | Project, tenant, subscription, environment, or dataset |
| Timing | Grant date, expiration date, recent activation timestamps |
| Controls | Policy-required MFA, approvals, session limits, monitoring |
| Basis | Business need, original request, owner, related exceptions |
| Outcome | Retain, reduce scope, change mechanism, revoke, or investigate |

### 3.2. Covering both human and machine identities

Scope can cover employees, contractors, partners, user admin accounts, service accounts, and workload identities.

For workloads, asking "does the employee's manager approve?" is inappropriate without an accountable service owner. One must know which application uses that identity, which permissions current functions need, who owns it, how credentials are managed, and whether a safe transition path exists.

Shared accounts, where still allowed within policy scope, require accountability tracing to individuals using them. Having a shared account owner confirm "still needed" does not substitute for reviewing who can retrieve or use the credentials.

## 4. Distinguishing standing privileges, eligible privileges, and active elevations

Privileged access management systems can separate activation eligibility from active privileges.

| Form | Capability to examine | Review question |
| --- | --- | --- |
| Standing privilege | Can use privilege whenever access conditions are met | Does the job truly require continuous access? |
| Eligible privilege | Can request activation of a special privilege | Who can activate, under what conditions, and can they alter those conditions? |
| Active elevation | Privilege currently active for a time window | Is the activation still valid, and must it be terminated early? |
| Emergency access | Capability to bypass or replace normal operational flows by design | Who can use it, when is it used, and where is post-use evidence? |

JIT—just-in-time provisioning or activation—can reduce the time privileges remain active. However, eligible privilege remains a valuable capability: if someone can self-activate high privileges without proper controls, risk is not fully mitigated.

Reviews must cover both who is eligible to activate and who can alter activation policies. An administrator who can modify approval workflows or time limits can directly undermine control effectiveness.

Removing eligibility and terminating an already-active session can be two separate operations. Do not assume completing the first has ended all privileges currently in use.

## 5. Preparing evidence so reviewers can decide

Reviewers need to see permission meaning and work context, not just a string of technical group names.

### 5.1. Baseline data needed

A useful evidence set may include:

- Current identity status and employment relationship.
- Job function, service, or assigned duties.
- Accounts linked to the identity and accountable owner.
- Permission definition, resource scope, environment, and policy version.
- Direct, inherited, and activation grant paths.
- Grant requests, prior decisions, expiration dates, and exceptions.
- Usage logs or activation logs within a defined observation window.
- Active protective controls and ability to modify them.
- Segregation of duties conflicts or notable permission combinations.
- Collection timestamp, data sources, and coverage limitations.

Do not copy passwords, private keys, tokens, or sensitive session contents into review sheets. Controlled references to evidence alongside minimized descriptions are usually sufficient.

### 5.2. Effective permissions differ from assignment lists

An assignment is only one input to authorization decisions. Effective permissions may also be shaped by nested groups, resource scopes, boundary policies, conditions, and deny rules.

Therefore, do not calculate effective permissions by simply summing every visible permission. Understand how the target system combines policies or use analysis tools suited to that system's model.

For example, an account holds admin rights through two independent groups. Revoking one assignment while leaving the other group intact may not change administrative capability. Evidence must indicate remaining paths.

### 5.3. Do not treat "no observed usage" as the sole conclusion

Missing usage logs may mean the permission is no longer needed, or it may result from:

- An observation window that is too short.
- Logs not covering the relevant action types.
- Permissions meant for rare situations.
- Missing or unsynchronized log data.
- The user acting via another account or another path.

Conversely, recent usage of a permission does not prove that usage was authorized or that current duties still require the same scope.

Usage data should inform decisions alongside business needs and policy. For emergency recovery privileges, examine readiness and control mechanisms, not only frequency of use.

## 6. Selecting reviewers and ensuring independence

Privileged reviews often require combining business understanding with technical understanding.

Direct managers can confirm which services a person still supports. System owners can confirm what a role actually allows. Data owners or appropriate controllers can evaluate data impact and permission combinations.

Workflows must define who holds final decision authority, who provides advisory context, and when additional independent reviewers are needed.

Key principles include:

- Do not let the subject under review self-certify their own privileges when policy requires independence.
- Evaluate cases where the reviewer is also the provisioner, workflow administrator, or someone holding similar privileges.
- Manage approval delegation by scope and duration; never delegate in a way that breaks independence requirements.
- Provide escalation paths when owners leave or ownership metadata becomes stale.
- Record who decided, which basis was used, and which data version was viewed.

Separating every role in a small team is not always possible. When organizational constraints exist, define appropriate verification measures and explicit policy accountability rather than letting unmonitored self-certification occur.

Review tool administrators who can edit lists, swap reviewers, or close campaigns also require controls. A completion report loses value if subjects under review can silently remove unfavorable items from scope.

## 7. From review to specifically scoped decisions

A campaign can run periodically or be triggered by risk changes: role transfers, project completion, service owner changes, role expansion, activation policy changes, or incidents.

Frequency should match impact, rate of change, and organizational policy. No single interval suits every permission type and system.

A general flow can look like:

```mermaid
flowchart TD
    A["Identify resources, identities, and privilege types"] --> B["Collect data and verify coverage"]
    B --> C["Assign to authorized reviewers"]
    C --> D["Evaluate need, scope, and controls"]
    D --> E{"Decision"}
    E --> F["Retain with appropriate justification and limits"]
    E --> G["Reduce privileges or move to time-bound activation"]
    E --> H["Revoke privilege"]
    E --> I["Supplement evidence or handle exception"]
    G --> J["Execute changes at relevant grant sources"]
    H --> J
    I --> D
    J --> K["Verify effective permissions and related sessions"]
    F --> L["Close review item with evidence"]
    K --> L
```

### 7.1. Retain privilege

A decision to retain must state current need, retained scope, and applicable conditions. "Already had it before" or "this person is trustworthy" does not explain why the permission is needed.

If retaining an exception, reference the valid exception decision, accountable owner, and expiration. A review pass must not automatically renew an expired exception.

### 7.2. Reduce scope or change mechanism

Not every decision is keep-all or delete-all. Options include:

- Restricting from multiple environments down to one required environment.
- Replacing a broad admin role with a role scoped to specific operational tasks.
- Shifting standing access to eligible activation.
- Shortening durations or removing delegation ability.
- Separating admin accounts from accounts used for regular work.
- Adding activation conditions if required by policy.

Each change must be explicitly defined and executed. Merely writing "switch to JIT" in a report does not alter access mechanics on the target system.

### 7.3. Revoke

Revocation decisions must specify which sources or access paths to remove. If the goal is terminating all production admin rights for a person, the plan must inspect other paths providing the same capability.

If only an unjustified grant is removed while effective access continues through another valid source, the report must state that outcome clearly. Do not claim "privileges eliminated" when only one duplicate path was removed.

### 7.4. Need more info or exceptions

Insufficient data is a state requiring action, not a reason to default to retaining access. Assign an owner, a deadline to supplement, and interim risk controls per policy.

If signs of unauthorized access or compromise appear, escalate to the appropriate response workflow immediately; do not wait for a periodic campaign to end before reviewing.

## 8. Executing and verifying decisions

### 8.1. Separating decision completion from remediation completion

An item may have a revocation decision while the connector is still failing. Therefore, review state and technical change state should be managed separately.

| Logical state | What is known | What must not be inferred |
|---|---|---|
| Undecided | Item awaiting evaluation | Cannot assume retained or revoked |
| Change decided | Valid decision and remediation scope exist | Actual permissions may not have changed yet |
| In execution | Action started | Command sent successfully does not mean access is gone |
| Verified | Appropriate evidence of target state exists | Must state limits of the verification check |
| Exception or failed | Part remains unresolved | Must not be presented as fully completed |

### 8.2. Re-checking data before applying changes

Review lists are usually point-in-time snapshots. While reviewers process items, groups, roles, accounts, or work relationships may have changed.

Before execution, check exact IDs, versions, and current state. If the item changed significantly, the system must re-evaluate scope or route for supplemental review.

Do not restore an old membership just to match an approved snapshot. Nor use an old revocation decision to accidentally delete a new grant validly issued for a different purpose.

One management pattern binds actions to grant IDs or grant paths alongside decision versions and scopes. New post-snapshot changes are reconciled separately rather than hidden under a "reviewed" label.

### 8.3. Checking effective permissions after changes

Verification must match the remediation goal:

- Group revocation: read back membership, check nested groups or related grant paths.
- Direct role revocation: confirm assignment is gone and check if the role is granted via other sources.
- Removing eligibility: confirm the user can no longer activate under the decided mechanism.
- Terminating active access: check active elevations and related sessions.
- Changing workload roles: confirm execution identity config and appropriate permissions while monitoring service function.
- Revoking credential use: act at the authentication layer and inspect related credentials within decision scope.

Active sessions, tokens, or cached permission data may remain valid after assignments change, depending on architecture. Identify revocation mechanisms, remaining lifetimes, and appropriate mitigations. Do not conclude a token lost validity merely because the portal stopped showing the role.

Verification checks should use administrative tools, policy analysis, or authorized checks. There is no need to collect a reviewed person's credentials to log in as them.

### 8.4. Keeping changes safe and traceable

Before removing workload permissions, understand dependencies and prepare transitions to an appropriately scoped permission set. If changes might affect operations, coordinate rollout through appropriate change management workflows.

This does not turn "could impact service" into an excuse to retain all privileges indefinitely. Delays require an accountable owner, deadline, and policy-compliant risk mitigations.

Workflows must also handle retries and ambiguous responses. Timed-out tasks must read back state before concluding failure or resending commands. Saving action IDs linked to decisions prevents duplicate changes or mistaken revocations.

## 9. Example of a production access review

An organization reviews operational permissions for a payment service. Below are illustrative data and decisions:

| Item | Primary evidence | Decision | Evidence needed post-remediation |
| --- | --- | --- | --- |
| Linh's admin account | Still on-call; holds standing broad privileges | Move to narrower role, time-bound activation per policy | Standing broad privileges gone; replacement role and activation rules match decision |
| Quang's account | Transferred out of ops yet still in admin group | Revoke unjustified path; check other paths | Relevant membership and effective permissions changed |
| Reporting workload | Only reads figures yet holds data-admin role | Design scoped read permissions and replace safely | Workload uses new permissions; old permissions removed; needed functions still work |
| Emergency account | Rarely used; still supports recovery plan | Retain under approved emergency mechanism; verify owner and controls | Usage mechanism, protection, and test evidence align with policy |

When processing Quang's item, the IAM team discovers the account also holds a direct role outside the admin group. If the goal is ending production ops privileges, removing the group is insufficient. The direct role must be evaluated and remediated within proper scope; if outside the initial decision, add a supplemental decision rather than silently expanding changes.

For Linh, staying on an eligible list is not inherently wrong. Examine on-call duties, role scope, and activation conditions. If Linh can also edit the approval mechanism itself, that is a separate privileged capability requiring review.

For the workload, lacking a human direct manager is no reason to skip it. The service owner must confirm functions and needed permissions; IAM supports mapping and verifying changes on target systems.

Emergency accounts must avoid being removed in ways that break valid recovery plans. At the same time, retaining them does not exempt controls over who can retrieve credentials, account protection, planned usability tests, and reviewing every actual usage.

## 10. Illustrative decision record

The following data describes only a logical record, not a product schema or implementation config:

```yaml
reviewItemId: PAR-2048
reviewScope: payment-production
subject:
  identityId: person-104
  accountId: admin-account-104
entitlement:
  id: production-operator
  definitionVersion: 6
  scope: payment-service
  assignmentKind: standing
grantPath:
  sourceType: groupMembership
  sourceId: payment-production-admins
  grantId: membership-7802
evidence:
  capturedAt: "2027-02-10T09:00:00+07:00"
  employmentState: active
  currentDuty: on-call-operator
  usageWindow: "Observation window recorded in evidence record"
decision:
  type: REDUCE_AND_CHANGE_ACTIVATION
  reason: "Still has on-call duty; does not need standing broad privileges"
  targetEntitlementId: payment-incident-operator
  targetAssignmentKind: eligible
  reviewerId: reviewer-021
remediation:
  status: PENDING
  ownerId: iam-operations
verification:
  status: NOT_STARTED
```

Real records need complete replacement scope, time limits, activation conditions, and decision authority. Those values cannot be inferred from a free-text justification sentence.

The key takeaway in the example is that three layers are separated: data viewed, decision to take, and execution outcome. When changes complete, verification evidence must link to the exact item and action.

## 11. Tracking effectiveness instead of just counting confirmations

A campaign can achieve high reviewer response rates while still leaving inappropriate privileges intact. Track both coverage and remediation outcomes.

| Metric | Careful interpretation |
| --- | --- |
| Proportion of privileged resources in scope | Do not measure only resources with connectors; know what remains unseen |
| Proportion of identities and accounts reconciled to owners | Unowned accounts should not be dropped from the denominator to polish metrics |
| Pending reduction or revocation decisions | Shows remaining risk after reviewers finish |
| Time from decision to verification | Reflects remediation effectiveness on live systems |
| Additional grant paths discovered | Reveals gaps between initial inventory and effective permissions |
| Overdue or unowned exceptions | Surfaces temporary decisions dragged out over time |
| Privilege changes post-snapshot | Prevents claiming coverage based on an outdated snapshot |
| Proportion of standing privileges replaced by narrower scope | Check replacement permissions and activation conditions, not just model labels |

Do not set a target requiring a fixed percentage of revocations to prove a campaign was useful. A retain decision can be right if justified; a revoke decision can be wrong if dependencies are misunderstood.

Non-response before the deadline must not become an automatic "confirmed." Workflows must define escalation, overdue handling, and risk-appropriate default actions while tracking execution of those actions.

Audit trails should preserve data sources, snapshot timestamps, decision-makers, justifications, permission versions, actions, and final evidence. Reports must state limits like unintegrated apps, incomplete logs, or unverified permissions.

## 12. Common mistakes

| Mistake | Consequence | Appropriate approach |
| --- | --- | --- |
| Reviewing only roles named admin | Misses code deployment paths, group management, or secret reading | Classify by actual impact and capabilities |
| Reviewing only direct assignments | Privileges persist via groups or other mechanisms | Analyze grant paths and effective permissions |
| Equating eligible with risk-free | Misses activation capability or ability to edit activation policy | Review eligibility, conditions, and mechanism admin rights |
| Letting users self-confirm their own privileges | Decisions lack policy-required independence | Route to appropriately authorized reviewers |
| Keeping privileges due to recent usage | Confuses usage behavior with valid need | Combine current duty, scope, and usage evidence |
| Revoking emergency rights solely for low usage | Can break critical recovery plans | Evaluate emergency function and dedicated controls |
| Closing items right after choosing revoke | Actual privileges may remain due to execution errors | Wait for verification evidence and track exceptions |
| Removing one source and declaring privileges gone | Other paths continue delivering the same capability | Reconcile effective permissions against decision goal |
| Applying old snapshots blindly to all changes | Mistakenly revokes or misses new permissions | Re-check versions, current state, and new changes |
| Deleting workload permissions without knowing function | Causes outages and makes scoping hard | Service owner confirms need, rolls out replacement, and verifies |
| Keeping open-ended exceptions | Inappropriate privileges become permanent standing state | Require owners, limits, and re-evaluation dates |

Privileged access reviews succeed when an authorized reviewer understands an identity's actual capabilities, decides based on current needs, and tracks changes to verified outcomes. A signed confirmation list is only part of the evidence; post-remediation privilege state shows how effective the decision truly was.

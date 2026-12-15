# Dual approval for firewall change

A firewall change shows two approval stamps in a ticket, yet the deployer installs a different rule. Or the approved rule keeps the same address group name, while the group's members were expanded right before deployment. The record shows "Approved," yet permitted traffic no longer matches what was reviewed.

Dual approval for firewall change is a mechanism requiring two valid, independent policy-compliant approval decisions before a firewall change executes. In Privileged Access Management (PAM), the goal is not merely adding an extra confirmation step, but preventing one principal from proposing, authorizing, and applying a privileged change without oversight.

This lesson uses a specific model: two different approvers representing two defined accountabilities, separated from both requester and executor for changes under this control. Organizations may choose other structures based on risk; define them explicitly rather than assuming every "two-person" model means the same thing.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish dual approval from MFA, technical peer review, and two-person control.
- Identify which firewall changes must be treated as privileged actions.
- Bind approvals to artifacts, baseline configurations, dependent objects, and target devices.
- Separate permissions for authoring, approving, installing, and editing approval workflows.
- Design pre-deployment checks, concurrent change handling, and partial failure handling.
- Preserve evidence, terminate privileges, and manage post-change rule lifecycles.

## 2. What does dual approval mean?

Policy must answer at least:

1. How many approvers are required?
2. Which accountabilities must they represent?
3. Who is ineligible to act as a valid approver?
4. Which exact content and targets are they approving?
5. Until when is the approval valid?
6. Which changes invalidate the approval?
7. Which system blocks execution until conditions are met?

Example policy with two slots:

| Approval slot | Accountability |
|---|---|
| Service or data owner | Confirms connectivity need, data, and related systems |
| Network security or policy owner | Evaluates exposure scope, network boundaries, controls, and impact |

Two people do not merely sign off on the same generic question. Each must know which part they are accountable for evaluating and have sufficient details for that decision.

### 2.1. Do not equate with MFA

MFA strengthens authentication for one principal. One person using two factors does not become two independent approvers.

Conversely, two people approving with weak accounts or shared credentials still carry impersonation risks. Both trustworthy identities and policy-enforced independence are required.

### 2.2. Do not equate with one writer, one approver

A workflow with a proposer and one approver may be two-person control. It does not necessarily meet a policy requiring two approvers independent of the proposer.

Documentation and systems must use consistent terminology. Do not report "dual approval" simply by counting total names appearing in a ticket.

### 2.3. Two accounts are not necessarily two people

Link accounts to trusted human identities. One person using two accounts or two people sharing one account fails this lesson's two-independent-person model.

If one person belongs to both approval groups, policy must still prevent that same person from filling both slots.

## 3. Scope of firewall changes to review

A change is more than adding one allow line.

| Change type | Impact to review |
|---|---|
| Add, modify, or delete rule | Opens or blocks flows, alters access boundaries |
| Change rule order | Alters evaluation outcome per engine semantics |
| Edit address or service objects | Affects every referencing rule |
| Edit nested groups | Indirectly widens or narrows scope |
| Change NAT | Changes translation and actual objects matched by policy |
| Change zone, interface, or related routes | Alters path, trust domain, or match scope |
| Disable logging or inspection profiles | Reduces visibility or traffic inspection |
| Modify rule schedule or expiration | Extends or shifts active timeframe |
| Modify shared policies or templates | Impacts multiple firewalls and admin domains |
| Change administrator privileges | Opens paths for future policy modifications |

Do not judge solely by diff line count. Editing one shared object can impact more rules and devices than a long local change.

### 3.1. Engine-dependent semantics

Policy evaluation order, NAT, connection state, and inspection layers vary across platforms.

Approvers need to see flows before and after resolving those semantics. Do not merely read source, destination, and port strings and assume every firewall processes them identically.

### 3.2. Temporary rules still need an owner

An incident-response rule needs an owner, purpose, review date, and termination mechanism.

Writing "temporary" in a comment does not expire a rule. A short-term opening lacking a cleanup mechanism easily turns into a permanent exception.

## 4. Separating duties and effective privileges

A reference model:

```text
Requester / change author
               |
               v
       Versioned, locked artifact
               |
       +-------+-------+
       |               |
       v               v
  Approval A      Approval B
  need            risk / policy
       |               |
       +-------+-------+
               |
               v
   Executor accepts only valid content
               |
               v
     Firewall and actual outcome
```

### 4.1. Change author

Permitted to draft proposals and prepare configurations within assigned scope. Cannot self-edit approval records or convert unapproved content into approved content.

If this person holds direct policy-installation rights via another path, govern that path or document the mechanism's limits explicitly.

### 4.2. Approvers

Permitted to read required details and decide within assigned accountability. Do not by default need rights to edit rules or install configurations.

The system must verify approvers remain authorized under active policy, approvals have not been withdrawn, and identities do not overlap excluded roles.

### 4.3. Executing person or workload

Receives capability to install only authorized content and targets. If a workload is used, its credentials are privileged and require an owner, scope, and audit.

Do not let an executor accept an approved ticket and then push arbitrary SQL, CLI, or policy payloads with broad credentials.

### 4.4. Workflow administrator

Anyone who can edit approver groups, acceptance rules, templates, and executor identities can influence the control gate.

This privilege must be governed separately. If a requester can add themselves to an approval group or alter settings to require only one signature, separation of duties has no practical effect.

## 5. Content must be sufficient for two people to decide

A proposal package should explain both purpose and effective changes.

| Category | Required information |
|---|---|
| Business need | Which service needs access, who owns it, why needed |
| Source | System principal, network, or permitted endpoint set |
| Destination | Service, data, address, or matching object |
| Protocol | Protocol, port, application, or match mechanism |
| Path | Zones, NAT, routes, and involved devices |
| Change | Before state, after state, and rule placement |
| Controls | Logging, inspection profiles, and constraints |
| Scope | Firewalls, contexts, tenants, policy packages, and push targets |
| Timing | Deployment window and rule lifecycle |
| Verification | Flows that must pass, flows that must stay blocked |
| Recovery | Rollback content, trigger conditions, and decision owner |

### 5.1. Review dependent objects too

Names like `application-servers` or `trusted-networks` do not state actual scope.

Inspect members, nested groups, service objects, and other policies affected when modifying objects. If configuration uses dynamic feeds, identify what volatility lies within approved bounds.

Do not make approvers sign off on a narrow description while an executor can expand a group afterward under the old approval.

### 5.2. Review impacted flows, not just the requested flow

A request to open HTTPS for one service might inadvertently allow an entire source subnet or additional destinations.

Specify negative checks: unauthorized sources, other ports, other destinations, or other domains must remain blocked per objective.

Do not treat one positive test by the requester as proof that all boundaries stayed intact.

### 5.3. Logging and sensitive data

Configurations and reports can expose network diagrams, internal metadata, or integration secrets. Approvers need enough information, not raw secrets.

Protect artifacts, exports, and notification channels within scope. Do not paste firewall credentials into tickets for executor convenience.

## 6. Binding approvals to the right artifact

A meaningful approval must answer: this person reviewed and authorized **which version**, on **which targets**, under **which conditions**?

An approved package can include:

- Normalized change content.
- Baseline configuration revision.
- Versions and scope of dependent objects.
- Target deployment list.
- Impact analysis and check results.
- Run window, rule lifecycle, and recovery plan.
- Identifier or digest to verify content.

### 6.1. Illustrative record example

```yaml
change_id: CHG-example-529
change_revision: 3
artifact:
  reference: immutable-policy-artifact-example
  digest: "sha256:<computed-digest>"
baseline_revision: policy-revision-example-84
targets:
  - firewall_id: FW-LAB-A
    context: payments-lab
  - firewall_id: FW-LAB-B
    context: payments-lab
approval_slots:
  - service-owner
  - network-security
deployment_window:
  starts_at: "2026-01-12T14:00:00Z"
  ends_at: "2026-01-12T14:30:00Z"
rule_lifecycle:
  mode: temporary
  expires_at: "2026-01-12T18:00:00Z"
rollback_artifact: rollback-example-revision-3
```

This is design data, not a firewall deployment manifest. The timestamps illustrate two distinct time limits.

### 6.2. Digests do not prove authority

Hashes verify content integrity, yet do not prove who approved or whether they were authorized to approve.

Approval records must be protected, linked to trusted principals, and reference the exact artifact. Clients must not be allowed to send `approved=true` alongside a digest and be accepted as fulfilling two decisions.

If someone able to edit artifacts can also alter approval records without trace, verification lacks adequate protection.

### 6.3. Changes after approval

When modifying source, destination, service, NAT, objects, logging, deployment targets, or other meaningful scope, determine whether existing approvals remain valid.

One design pattern is creating a new revision and re-requesting affected approvals per policy. Do not keep `Approved` status simply because the ticket ID stayed the same.

For dynamic data such as externally updated groups, define bindings and monitoring. Do not pretend a fixed snapshot exists if active policy permits members to keep changing.

## 7. From two Approve buttons to the execution gate

### 7.1. Validate each decision

For each approval:

- Matches exact change revision and artifact.
- Matches accountability slot.
- Valid principal, not a shared account.
- Not the requester or executor per this lesson's model.
- Not the same person occupying both slots.
- Not withdrawn or expired.
- Meets additional policy conditions.

If one approval is rejected or withdrawn, the execution decision must reflect that state. Do not keep a precomputed `approved` flag without re-checking.

### 7.2. Do not merely count records

Two approval rows from the same person do not satisfy a two-person requirement.

Two people from the same team may also fail to satisfy two distinct accountability slots. Map valid approvers to each slot, ensuring a different person fills each slot.

Native workflows may provide approval groups. For instance, FortiManager describes an approval matrix with members from each approval group participating in change acceptance. Verify actual configuration and independence of real people rather than assuming from group names. [FortiManager Workflow Approval](https://docs.fortinet.com/document/fortimanager/latest/administration-guide/446472/workflow-approval).

### 7.3. Enforce at the policy-installation point

If the UI checks two approvals yet the install API skips checks, an API key holder can bypass the workflow.

The gate must sit on the managed execution path or be enforced by the firewall platform. Govern CLI, API, controllers, pipelines, and local emergency access alike.

You do not need every function in one single application, yet approval decisions must bind to actual deployment capability.

## 8. Re-verify immediately before deployment

An approval valid at 13:00 may no longer fit at 14:00 if baseline configuration or objects changed.

### 8.1. Items to reconcile

- Is the artifact still the exact approved version?
- Are both approvals still valid?
- Has the execution window started and not ended?
- Is the executing principal right?
- Do target list, context, and policy package match?
- Did baseline or dependencies change in ways affecting the decision?
- Are someone else's pending changes bundled in?
- Is there a cancel or revocation request?

### 8.2. Avoid gaps between check and execution

A workflow that reads baseline and waits long before pushing can miss concurrent changes.

Depending on platform, use configuration locks, conditional revision checks, snapshots, or change coordination to preserve the bond between inspected and installed content.

If the platform cannot guarantee this, document limitations and risk-mitigation workflows rather than claiming one pre-check eliminates all racing edits.

### 8.3. Baseline drift must not be met with blind pushes

When relevant changes appear, halt to reconcile, rebuild diffs, and re-evaluate approvals per policy.

If native commit requires bundling unapproved changes, do not automatically widen scope just to make commit succeed. Separate changes, coordinate, or request approval for new content as actually required.

## 9. Separating validation, commit, push, and effective state

Many management systems have multiple stages. Success at a manager does not prove firewalls applied the right rule.

For example, Panorama documentation distinguishes preview, validation, commit on the management system, and push to devices. Therefore, verify exact scope and target outcomes according to deployment architecture. [Preview, Validate, and Commit Workflow](https://docs.paloaltonetworks.com/panorama/administration/administer-panorama/preview-validate-or-commit-configuration-changes).

### 9.1. Validation does not replace approval

Validation checks syntax, references, and platform-supported constraints. It does not answer whether data owners authorized the connectivity or whether exposure risk is acceptable.

Conversely, having both approvals does not guarantee valid syntax or device readiness.

Both check layers serve distinct purposes and must appear in deployment decisions.

### 9.2. Commit permission is not approval permission

A principal able to commit or install is a privileged executor. It may use that capability only when the approval gate permits.

Do not assume separating Edit and Commit buttons creates two independent approvers. Nor assume a committer installs only their own changes if the platform bundles concurrent edits.

### 9.3. Preserve installation scope

Scope must include policy package, context, device group, template, or equivalent unit.

Check defaults of install/push actions. Broad defaults may deploy to more targets than approved.

If configurations use inheritance, understand all actual affected targets. Permission gates must reconcile deployment scope rather than checking only a group name in a ticket.

### 9.4. Track jobs through actual state

Distinguish request accepted, validating, committed, pushing, succeeded, failed, and undetermined.

Store job IDs and outcomes per deployment unit. HTTP success on job creation does not prove changes took effect.

If connection to the manager drops after submission, query status before retrying. Do not trigger duplicate deployments merely because the client missed the initial response.

## 10. Reference execution decision logic

This is a process description, not a complete policy engine:

```text
1. Load request and revision from trusted source.
2. Authenticate executing principal.
3. Load locked artifact, baseline, dependencies, and target list.
4. Verify approval records and each person's authority.
5. Assign two slots to two distinct eligible people.
6. Check expiration, withdrawal/cancel state, and execution window.
7. Compare current configuration and pending changes.
8. Hold revision binding / locks per platform capability.
9. Grant narrow execution privilege and submit exact artifact.
10. Track outcome, verify at targets, and terminate privileges.
```

If a required condition cannot be verified, do not assume it holds and proceed.

### 10.1. Trust data only from authoritative sources

Clients can submit `change_id` or artifact references, yet the server must look up state and reconcile itself.

Client-asserted fields such as `approved_by`, `target_count`, or `baseline_revision` must not be trusted as proof conditions were satisfied.

### 10.2. Approval withdrawn before execution

Check the latest state at the decision point. If a job already started, define cancellation handling by stage: not yet sent, installing, or partially applied.

Do not report "canceled" merely because the UI stopped while the backend keeps pushing.

### 10.3. Approvals are not arbitrarily reusable

Approval records must bind to exact change revisions and deployment conditions.

Rerunning the same artifact after an error may be valid within authorized scope, yet baseline, expiration, and target state must be rechecked. It must not be reused by default for opening a rule in another environment or days later.

### 10.4. JIT privileges for the executor

PAM can grant a session or credential for the exact job, device, and deployment window.

If the device only supports roles broader than the specific change, add artifact controls, path controls, and audit. Explicitly document the gap; do not describe a full-privilege credential as "only edits one rule" when the engine cannot enforce it.

Short duration also does not stop an executor from creating users, keys, or altering other policies if it retains those capabilities. Permission checks and residual reviews remain necessary.

## 11. Post-installation verification

### 11.1. Reconcile effective configuration

Inspect rules, objects, and actual state on each target. Do not read only candidate config in the manager.

Verify key fields such as source, destination, service, action, placement, schedule, logging, and applied profiles. Check inherited or local configurations that may alter behavior.

### 11.2. Test permitted flows

Use sources, destinations, and conditions within authorized test scope.

The goal is proving the required business flow traverses the right path and rule, not merely seeing a connection succeed from somewhere.

Network reachability does not replace authentication and authorization at the target application. Firewalls enforce one connectivity layer, not business-level permissions for callers.

### 11.3. Test flows that must remain blocked

Pre-define targeted checks:

- Out-of-scope sources did not gain access.
- Other destinations received no unintended access.
- Unrequested services or ports remain controlled.
- Flows across other domains were not inadvertently opened.

Do not turn testing into broad probing or unauthorized access outside assigned scope.

### 11.4. Existing sessions

With stateful firewalls, modifying or deleting a rule must not be assumed to drop all prior connections. Behavior depends on platform, policy, and traffic type.

If an objective requires closing existing connections, verify and apply appropriate mechanisms within authorized scope. Do not flush the entire production session table just to validate a small change.

### 11.5. Logging and management paths

Verify traffic logs and change events record as expected. Check PAM, AAA, manager, and log destinations remain functional.

A policy change that succeeds yet breaks management or visibility must trigger defined stop or recovery criteria.

## 12. Partial failure and rollback

### 12.1. A device group may not share one state

When deploying to multiple firewalls or a redundant architecture, one target may succeed while another fails.

Know the true deployment unit and platform synchronization mechanism. Do not assume all targets form one transaction.

Records must clearly show:

| Target | Desired revision | Actual state | Next step |
|---|---|---|---|
| FW-LAB-A | Revision 3 | Verified applied | Monitor |
| FW-LAB-B | Revision 3 | Not applied, job failed | Assess retry or rollback |
| Entire change | Revision 3 | Incomplete | Do not close as succeeded |

Table illustrates status tracking, not HA mechanics of any specific product.

### 12.2. Rollback requires content and authority

Pre-define the reverse change, trigger conditions, decision owner, and scope.

A rollback included in the approved package may run under agreed conditions. If scope must expand or affect other changes, re-evaluate appropriate authority.

Do not treat rollback as carte blanche to restore an entire old configuration.

### 12.3. Do not overwrite others' valid changes

A pre-change snapshot may no longer be accurate if other work completed afterward.

Reconcile current baseline and rollback impact. Prefer scoped recovery over overwriting the whole device with an old config file.

If the platform only supports broad restoration, include that constraint in upfront impact analysis and change coordination.

### 12.4. Retries must recheck conditions

Retries may need to inspect previous job results, check target state, and confirm approvals remain valid.

Do not widen push scope or disable validation to push past errors. When errors indicate content or dependencies no longer fit, return to reconciliation.

## 13. Two deadlines: change privilege and rule lifecycle

Deployment windows and rule active durations are two separate things.

In the example record:

- The executor may apply changes from 14:00 to 14:30.
- The temporary rule is permitted until 18:00.

After 14:30, the executor's policy-editing privilege must end as designed. The rule can remain active until 18:00 because that is its approved lifecycle, not proof the executor still holds rights.

### 13.1. Standing rules

Non-temporary rules still need an owner and an appropriate review schedule. Two approvals at installation time do not prove the connectivity need lasts forever.

When services or data change, re-evaluate policy and accountability.

### 13.2. Temporary rules

Require scheduling or controller-enforced expiration per platform capabilities.

Check timezones, time sources, behavior if the manager is down, and cleanup at targets. An `expires_at` field in a ticket does not make a device stop permitting flows.

If removing or disabling the rule is a pre-defined action in the approval package, bind it to exact objects and conditions. When current state has diverged such that cleanup brings new impact, follow designed handling branches.

### 13.3. Extending is more than editing a date

Extending a rule means continuing to allow access. Verify ongoing need, scope, and current risk.

If policy requires dual approval for extensions, obtain two decisions matching the new revision. Do not let owners edit schedules alone while keeping prior approvals.

### 13.4. Rule expiration and session termination

Upon expiry, do not report all flows stopped without checking platform session behavior.

Verify the rule no longer permits flows as designed and existing connections are handled per approved objectives.

## 14. Emergencies

An incident may require rapid changes, yet "emergency" does not create authority to bypass gates arbitrarily.

Policy must prepare:

- Trigger conditions and confirming roles.
- Backup approval roles.
- Decision channels when primary ticketing or SSO is down.
- Change scope and duration.
- Temporary evidence and post-incident reconciliation.
- Termination mechanisms for resulting privileges and rules.

If the organization defines an exception path with different approval tiers, name it accurately and document authority. Post-incident review must not be misreported as two pre-deployment approvals.

### 14.1. Prepare backups for personnel

Dual approval must not depend solely on two irreplaceable individuals. Build qualified pools and ways to verify authority when needed.

Never solve staffing gaps using shared approver accounts or borrowing someone's credentials.

### 14.2. Protect break-glass paths

Local credentials or direct paths may be needed for recovery. They must be inventoried, safeguarded, and monitored.

If staff routinely use this path to push unapproved policies, normal workflows are mere theater. Capture usage evidence and reconcile resulting changes.

### 14.3. Recovery rights do not erase accountability

Regardless of path used, link decider, executor, actual change, and impact.

If primary audit fails, note evidence limits and execute authorized compensating measures. Do not claim all controls passed when unverified.

## 15. Audit and workflow protection

A useful audit chain is:

```text
Change request
   → revision and artifact
   → two independent decisions
   → pre-deployment checks
   → grant / session / executing principal
   → job and per-firewall outcome
   → traffic verification, rollback if any
   → privilege revocation and rule lifecycle
```

### 15.1. Information to store

| Group | Illustrative contents |
|---|---|
| Request | Subject, purpose, data, and service |
| Artifact | Revision, digest, baseline, and dependencies |
| Approval | Principal, slot, decision, timestamp, conditions |
| Execution | Executor, appropriate credential reference, job ID, target scope |
| Outcome | Target revision, per-target status, service checks |
| Incidents | Errors, retries, cancellations, rollbacks, undetermined states |
| Closure | Revoked privileges, handled sessions, reviewed or expired rules |

Do not store passwords or API keys inside records for correlation. Use controlled references.

### 15.2. Protecting approval modification rights

Approvers must not arbitrarily alter others' historical decisions. System administrators also need audit trails when modifying approval groups, policies, or records.

Designs must detect changes impacting decision integrity. Separate evidence administration privileges proportionally to risk; do not store everything in a single table editable by all operators.

### 15.3. Signals worth investigating

- Same person appearing in both slots under different accounts.
- Artifact or object modified immediately after obtaining two approvals.
- Push scope wider than the record.
- Executor running actions outside the artifact.
- Creating users, API keys, or altering AAA during a policy-installation session.
- Very rapid approvals lacking required review context.
- Modifying approver groups near deployment time.
- Direct access bypassing managed deployment paths.
- Temporary rules surviving past deadline or repeatedly extended.
- Partially failed jobs closed as succeeded in tickets.

Signals require reconciliation rather than jumping to fraud conclusions. The goal is spotting divergences affecting authority and scope.

### 15.4. Quality metrics

Track percentage of changes with full evidence, post-approval edits, push scope mismatches, overdue temporary rules, and resolution time for unverified states.

Do not optimize solely for approval speed or closed ticket volume. Two quick clicks add no value if approvers never saw the real content.

## 16. Practical scenario

An application needs to call a partner service over HTTPS from a defined server set. The initial change request proposes a narrow rule active during a test window.

### 16.1. Two review accountabilities

The application owner confirms service, source set, destination, and test timeframe.

The policy owner checks zones, NAT, dependent objects, rule placement, logging, flows that must stay blocked, and firewall scope.

Both approve revision 3, bound to a concrete artifact and baseline.

### 16.2. Detecting a change before push

Before execution, the executor detects another network was added to the source address group by a separate change.

Though the rule kept the same group name and port, effective scope changed from what was approved. The job halts to reconcile, rebuild impact, and handle approval appropriately.

Do not argue "only the group changed, not the rule" to reuse the old decision.

### 16.3. Executing exact scoped content

Once revision and decisions are updated, the executor installs the exact artifact on the exact targets.

Results are checked on each firewall. Legitimate flows pass; out-of-scope sources remain controlled per authorized test cases.

If one target fails, overall change state remains incomplete. Operations selects retry or rollback per approved criteria.

### 16.4. Closure

The executor's policy-installation privilege is revoked, sessions are handled, and no new credentials or grants exist outside the task.

The temporary rule is tracked to expiration. Expiration is verified on policy and connection behavior as designed. Records preserve full linkage between both decisions, installed content, and outcome.

## 17. Acceptance test suite

| Scenario | Result to prove |
|---|---|
| Zero approvals | Not deployed via controlled path |
| Only one valid approval | Does not satisfy two-decision gate |
| Same person using two accounts | Not counted as two independent people |
| One person in both groups | Cannot fill both slots in this model |
| Requester or executor self-approves | Excluded when policy prohibits |
| Approval for wrong revision or expired | Cannot be used to install |
| Approval withdrawn before execution | Decision re-evaluated |
| Artifact changed after approval | Gate detects new content |
| Dependent address group changed | Effective scope re-evaluated |
| Unexpected baseline or pending changes | Not bundled and pushed blindly |
| Target or context changed | Approval cannot apply to another target |
| Direct install API call | Does not bypass control conditions |
| Executor holds broad credentials | Path usage and out-of-artifact actions controlled and detected |
| Manager commits cleanly, one firewall fails | Status reflects partial failure |
| Job response lost | Queried before retry |
| Rollback meets newer change by others | Does not overwrite out of scope |
| Temporary rule expires | Cleanup and target check exist |
| Session opened prior to rule expiry | Behavior handled per objective |
| Executor privilege expires | Grant and session verified separately from rule lifecycle |
| Both approvals valid and content valid | Change executes with outcome evidence |

Execute tests in authorized environments, sources, and targets. Do not use acceptance testing to open unnecessary traffic or drop production management paths without a plan.

## 18. Applied exercise

An organization has a two-approval workflow in tickets, yet:

- Rule authors can edit address objects after approval.
- One person can use two accounts across two approval groups.
- Pipeline API keys can push any policy package.
- Manager marks commit succeeded even if some targets failed to receive config.
- Temporary rules only carry an expiration date in a comment.
- Cleanup and rollback are not bound to authorized scope.

Redesign:

1. Define independent approvers and excluded roles.
2. Define content locked inside the artifact.
3. Bind baseline, dependent objects, and target scope.
4. Place gates on real execution paths.
5. Handle concurrent changes, retries, and partial failures.
6. Separate executor privilege duration from rule lifecycle.
7. Design evidence and negative test suites.
8. Prepare authorized emergency and recovery branches.

A strong answer states which component enforces each condition. Adding an Approve button without controlling artifacts and push paths leaves the problem unsolved.

## 19. Completion criteria

Dual approval for firewall changes meets its goal when it can prove:

- Two people and two accountabilities are defined, authenticated, and verified independent.
- Business need, risk, and effective scope are sufficiently provided to decide.
- Approvals bind to exact revision, artifact, baseline, dependencies, and targets.
- Meaningful post-approval changes are reconciled per policy.
- CLI, API, pipelines, and managers create no unmanaged everyday deployment bypasses.
- Executor privileges have scope, duration, and usage evidence.
- Validation, commit, push, and actual target state are distinguished.
- Partial failures, cancellations, retries, and rollbacks follow clear workflows.
- Temporary rules and admin privileges have separately verified lifecycles.
- Audits link both decisions to installed content and outcome.

Two approvals have value when they bind authority to the exact firewall change executed. Signature count is one condition; independence, effective scope, and gating at the deployment path are what turn that condition into effective privilege control.

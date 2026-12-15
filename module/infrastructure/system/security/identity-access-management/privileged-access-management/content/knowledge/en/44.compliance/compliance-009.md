# Audit Finding Remediation in PAM Systems

## 1. Lesson Objective

An audit finding is a discovery backed by evidence showing reality differs from agreed control criteria. In Privileged Access Management (PAM), findings may involve shared admin accounts, unreviewed privileged rights, unrotated credentials, PAM-bypass access, or session evidence insufficient for traceability.

Remediation is the accountable process of addressing that finding: determining impact scope, containing existing risk, finding root causes, fixing controls, and proving controls work. Completing a technical ticket is only one part of this process.

After this lesson, you should be able to:

- Turn a finding into a plan with an owner, deadline, and concrete acceptance criteria.
- Distinguish immediate error correction, root-cause corrective action, compensating controls, and risk acceptance.
- Build an evidence set linking accounts, assets, access requests, credentials, sessions, and config changes.
- Test both valid access paths and the rejection of invalid access paths.
- Close findings based on verification results and monitor to detect recurrence.

Figures, deadlines, and policy names in this lesson are hypothetical internal examples. In practice, apply control criteria, scope, and authorities approved by your organization.

## 2. Reading a Finding Correctly Before Planning

A useful finding helps the handler answer five questions:

| Component | Question to Answer | PAM Example |
|---|---|---|
| Criterion | What does the organization require? | Remote administration of in-scope servers must traverse a PAM-controlled access path |
| Condition | What was observed differing from the requirement? | Several servers still accept direct administrative logins from the ops network |
| Evidence | Which data proves the condition? | Connection configs, authorized test results, and matching authentication logs |
| Scope | Which assets, accounts, and timeframe are affected? | Production servers of one operations unit during the review period |
| Risk | What consequence does the discrepancy cause? | Administrative actions may lack approval, actor attribution, or session monitoring |

Do not infer severity solely from how a finding is titled. For instance, "missing session recordings" could stem from evidence retrieval bugs, collection failures, storage failures, or an actual non-PAM access path. These cases demand different actions.

Also distinguish evidence from one inspection from conclusions about the entire scope. If an auditor checks 10 accounts and finds 3 lacking an owner, the firm conclusion is that the sample holds 3 non-compliant cases. You cannot assert the entire organization has exactly 3 such accounts.

Upon receiving a finding:

1. Confirm the verbatim criterion and finding text in use.
2. Reconcile the evidence list, timestamps, and object identifiers.
3. Explicitly note what is known, what is missing, and assumptions requiring verification.
4. Align on ambiguities with the audit lead.
5. Begin containing real risks while clarification proceeds.

If you disagree with a finding, respond with reconciled data and criterion-grounded arguments. Never alter or delete operational trails to make later system snapshots appear compliant at the audited time.

## 3. Distinguishing Four Commonly Confused Treatments

### 3.1. Correction: Fixing the Visible Wrong State

Examples: removing a departed employee's account from admin groups, assigning an owner to an ownerless service account, or fixing a connector failing to push logs.

Correction reduces current defect counts. However, if workflows keep spawning ownerless accounts, the finding will recur.

### 3.2. Corrective Action: Addressing What Generates the Defect

Examples: modifying service account creation workflows to require an active owner, establishing periodic reconciliation, and alerting when an owner changes or leaves.

Corrective action typically blends technical and procedural changes. A mandatory form field is insufficient if users can still create accounts via another path.

### 3.3. Compensating Control: Mitigating Within Defined Boundaries

A legacy system may not yet support planned PAM integration. During transition, the organization might apply restricted network paths, per-use approvals, named accounts, and heightened monitoring.

Compensating controls must specify which risk portion they reduce, what remains unaddressed, who operates them, what evidence to retain, and when they expire. They are not automatically equivalent to the base control.

### 3.4. Risk Acceptance: Accepting Remaining Risk

Risk acceptance is a decision by an authorized person regarding the relevant risk and assets. The PAM team does not automatically hold authority to accept risk merely because integration is hard or overdue.

A decision may be approved as a time-bound exception, yet management status must remain distinct from "remediated". If workflows allow closing a finding via risk acceptance, records must cite the exact closure reason and linked tracked exception.

| Action | Primary Value | What Remains Unproven |
|---|---|---|
| Remove wrong privileges from known accounts | Fixes current instances | That wrong privileges will not be re-granted |
| Fix provisioning workflow and reconciliation | Reduces likelihood of recurrence | That the control operates effectively in practice |
| Apply temporary manual monitoring | Reduces part of risk while waiting | That original control requirements are fully met |
| Approve risk acceptance | Documents an authorized decision | That the system was technically fixed |

## 4. Organizing a Controllable Remediation Lifecycle

Findings can be managed through the following state chain:

```text
Received
    -> Scope and risk confirmed
    -> Plan approved
    -> Implementing
    -> Pending verification
    -> Closed per approved outcome

At each step:
    missing evidence / failed test / wrong scope
        -> return to appropriate handling step and retain history

After closure:
    recurrence detected
        -> evaluate reopening or creating a linked finding
```

Preserve the original finding and log updates as history. If scope expands from one server cluster to multiple clusters, reflect that change rather than silently editing the original description.

A minimum accountability model includes:

- **Finding owner:** accountable for driving the finding to final outcome, coordinating dependencies, and reporting delays.
- **Control owner:** accountable for designing and operating the related control.
- **Action owner:** executes a specific action, e.g., fixing a connector, changing permission groups, or updating approval flows.
- **Risk owner:** decides on residual risk within their authority.
- **Validator:** verifies outcomes per workflow and required independence level.
- **Closure authority:** approves final outcomes per finding management workflow.

Roles may be coordinated within one unit, yet avoid having the same person implement and independently verify their own work. Audit teams may review or retest per audit agreement; fixing controls remains management and operations' responsibility.

## 5. Scoping and Prioritizing by Risk

### 5.1. Define Population Before Counting Defects

Population is the set of objects subject to the inspection criterion. In PAM, it might be all production servers, all interactive privileged accounts, or all service credentials within a managed domain.

Define at minimum:

- Asset types and environments: production, test, cloud, network appliances, or OS.
- Identity types: humans, shared accounts, services, workloads, or break-glass.
- Privilege types: OS admin, database rights, vault management, or PAM platform admin.
- Access paths: broker, jump host, direct connection, API, or automation tools.
- Time milestones: inventory snapshot time and review window.
- Exclusions: rationale, authority, and evidence for each excluded group.

Never use the "PAM-onboarded" list as the sole population for a finding about "un-onboarded assets". That query filters out the exact objects needing discovery.

Reconcile asset inventories, account catalogs, privilege configs, and access data. When sources mismatch, discrepancies are work items to resolve; do not cherry-pick whichever source produces prettier numbers.

### 5.2. Prioritizing Based on Likelihood and Consequence

Factors typically evaluated include:

- Sensitivity of data and assets the access can affect.
- Whether privileges are standing or granted only for short windows.
- Accessibility across different network zones.
- Ability to attribute actions to a specific human or workload.
- Ability to revoke credentials, tokens, sessions, and granted privileges.
- Reliability of logs, alerts, and evidence.
- Scale of affected objects and how long the condition existed.
- Other controls actually operating.

Not having seen an incident does not prove low risk. Conversely, missing logs alone are insufficient to definitively conclude unauthorized access occurred.

If signs of compromise appear, trigger corresponding incident response workflows and preserve evidence. Remediation tickets do not replace incident investigation and response.

## 6. Reducing Immediate Risk Without Breaking Operations

A severe finding may need containment before long-term plans complete. Examples:

- Revoking privileges of accounts confirmed no longer needed.
- Restricting connection sources to assets allowing direct admin access.
- Requiring extra approval and tracking for a sensitive operation group.
- Pausing automated provisioning flows assigning wrong permission groups.
- Rotating credentials evidenced as exposed per approved procedure.
- Increasing reconciliation and session reviews for assets not yet integrable.

Prior to each change, assess service impact, dependent owners, execution windows, verification methods, and rollback plans. Locking service accounts en masse or changing credentials without updating consumers can cause outages and push operators to reopen privileges via shortcuts.

For instance, an app is found still using a static password known to many people. Rotating the password is necessary in some cases, yet the plan must include:

1. Inventorying consumers and identifying who uses the credential.
2. Ensuring apps fetch replacement credentials via approved mechanisms.
3. Testing update and failure-recovery behavior.
4. Executing cutover and confirming consumers function.
5. Confirming old credentials are rejected at relevant targets.
6. Monitoring authentication errors and lingering usage paths.

A single successful rotation does not prove all secret copies, issued tokens, or active sessions ceased working. Check these mechanisms against actual system behavior.

Record containment as a time-bound action with separate evidence. The finding remains tracked until agreed closure criteria are met.

## 7. Root-Cause Analysis in PAM Environments

A conclusion like "staff forgot to do it" describes behavior near the event, yet rarely explains why the system let the defect persist undetected.

Root-cause analysis spans multiple layers:

| Layer | Analysis Question | Cause Example |
|---|---|---|
| Design | Does the control cover actual access paths? | Process only considered interactive SSH, missing admin APIs |
| Technical enforcement | Does config realize control intent? | Network policy still permits legacy source connections |
| Process | Are steps clear, gated, and owned? | Nobody reconciles new assets against the PAM list |
| Data | Are inventory, owners, and privilege levels reliable? | Asset switched teams without updating owner |
| Operation | Does the control keep running post-deployment? | Connector errored for days with no handler |
| Change | Why did misconfiguration enter the environment? | Server build template omits mandatory configs |
| Detection | Why wasn't the defect alerted sooner? | Reports count only managed accounts, missing out-of-vault accounts |

### Cause Chain Example

Finding: service accounts on a server group hold high privileges without a verifiable owner.

```text
Unable to identify accountable person for accounts
    -> owner field contains old team name
    -> system handoff workflow fails to update catalog
    -> no post-handoff reconciliation step
    -> control requires owner only at account creation time
```

A plan merely filling in owner names for existing accounts is correction. Addressing root cause may require adding handoff events to workflows, confirming new accountability, and detecting stale owners.

Do not substitute inference chains for evidence. Test every hypothesis against change records, configs, account creation flows, operational history, or suitable data. One finding may also have multiple concurrent causes.

## 8. Turning Findings into Verifiable Action Plans

A solid action specifies desired outcome, affected objects, accountable owner, target date, and evidence proving the outcome.

Compare:

> Improve admin privilege management.

with:

> Reconcile all interactive administrative accounts within the defined production server scope; remediate every account lacking an owner or approved need; execute provisioning and revocation tests; retain the reconciliation list alongside verification evidence.

The second phrasing still needs decomposing into individual actions to manage dependencies and completion dates.

A hypothetical record template:

```yaml
findingId: PAM-F-027
title: Direct administrative access paths insufficiently controlled
scope:
  populationRef: POP-PAM-027-v2
  environment: production
  capturedAt: "2026-04-03T09:00:00Z"
findingOwner: role-platform-operations-lead
controlOwner: role-pam-control-owner
status: IN_PROGRESS
actions:
  - id: A1
    outcome: Lock population and resolve inventory discrepancies
    owner: role-asset-management
    dueDate: "2026-04-08"
    evidenceRefs:
      - EV-027-POPULATION
  - id: A2
    outcome: Restrict administrative paths per approved design
    owner: role-platform-network
    dependsOn:
      - A1
    dueDate: "2026-04-15"
    evidenceRefs:
      - EV-027-CHANGE
  - id: A3
    outcome: Verify valid access and test rejection of bypass paths
    owner: role-control-validation
    dependsOn:
      - A2
    dueDate: "2026-04-18"
    evidenceRefs:
      - EV-027-RETEST
closure:
  criteriaRef: CR-PAM-027-v1
  validationStatus: NOT_STARTED
  approvalRef: null
```

This is an illustrative structure for managing findings, not a mandatory product schema. Never place passwords, private keys, tokens, or credential paths into records.

Plans also need realistic cost or resource impacts, cross-team dependencies, rollback conditions, and transition risks. When dependencies slip, the finding owner manages those dependencies; labeling "waiting on vendor" does not make risk vanish.

## 9. Defining Closure Criteria Before Implementation

Closure criteria should be agreed early to avoid delivery teams assuming completion while validators lack grounds to accept.

A criteria set typically spans four layers:

### 9.1. Scope Resolved

All objects in the population are reconciled. For each object, records specify whether it is compliant, decommissioned, validly removed from scope, or under an approved exception.

Do not lump exception items into "remediated" counts when reporting. If permitted to persist, present their status and residual risk separately.

### 9.2. Control Design Meets Criteria

Control descriptions and configs must explain how the control prevents, detects, or handles risk. For instance, "PAM enabled" fails to state whether direct paths are blocked.

### 9.3. Control Enforced and Operating

Implementation and testing evidence are required. For periodic controls, verify they actually ran over a period matching requirements and risk.

A config screenshot does not prove continuous operation. Conversely, one successful log does not prove configuration covers the full population.

### 9.4. Outcome Verified and Approved

Validators reconcile criteria, data, and retest outcomes; they document test limitations. Authorized personnel approve closure or request further work per procedure.

No single observation day count or sample size fits every finding. Duration and test method depend on control frequency, risk level, change type, and audit requirements.

## 10. Building Traceable Evidence

Good evidence allows others to reconstruct which objects were checked, when, against which criteria, and why conclusions hold.

### 10.1. Linking the Chain

A common chain in PAM:

```text
Human or workload identity
    -> access request and approval
    -> granted privilege / used credential
    -> target asset and access session
    -> observable actions or events
    -> expiration / revocation / session termination
```

Not every product shares identical data fields. Identify actual join keys, such as request ID, account ID, asset ID, session ID, and change ID.

If a privileged session cannot be tied back to a requester due to a shared account, document that limitation. Never infer operator identity solely from a technical account name.

### 10.2. Evidence Types to Consider

| Evidence Type | Role | Limitations to Note |
|---|---|---|
| Population list and reconciliation results | Proves inspected scope | May miss assets if input sources are incomplete |
| Configuration and change records | Proves design was implemented | Does not independently prove effective operation |
| Access requests and approvals | Proves authority and purpose | Does not prove timely privilege revocation |
| Grant, usage, and revocation logs | Proves relevant events | Must check completeness and time synchronization |
| Test outcomes with clear steps and conditions | Proves observed behavior | Valid only within test scope and conditions |
| Periodic review records | Proves control executed on schedule | Requires discrepancy handling |
| Exception approvals | Proves authorized decision | Does not prove risk was eliminated |

### 10.3. Recording Metadata So Others Understand Evidence

For each evidence item, store:

- Evidence ID and related finding/action.
- Source, extraction method, and filters used.
- Collection timestamp, data time range, and time zone.
- Object identifiers or consistent pseudonymization.
- Collector and controlled storage location.
- Scope of redacted or omitted data.
- Outcome supported by the item and its limitations.

When using checksums to check file integrity, remember checksums only verify collected file integrity. They do not prove source content is accurate or data is complete.

### 10.4. Protecting Evidence as Sensitive Data

Logs and recordings may contain usernames, business data, or system info. Audit evidence must not become a new secret store.

Restrict access to need-to-know; redact sensitive data on review copies; keep originals in controlled locations when needed. Apply organizational retention periods and data handling workflows, including investigative preservation holds if applicable.

Never directly attach private keys or passwords to "prove an account works". Never edit raw logs without preserving trails and explanations. When creating redacted extracts, keep source links and state transformation rules.

## 11. Retesting Remediation Outcomes

Retesting must derive from finding criteria and root causes, not merely repeating steps performed by the delivery team.

### 11.1. Check Design and Implementation

Validators verify:

- Config scope matches agreed population.
- Grant paths and access paths are covered.
- Workflows define owners and approval conditions.
- Emergency and service accounts have proper separate handling.
- The system observes failure states of the control itself.
- Changes deployed per approved change records.

### 11.2. Test Both Success and Denial Behavior

Example finding on direct administrative access:

| Scenario | Outcome to Observe |
|---|---|
| Authorized user requests access via valid PAM flow | Privilege or session granted for right asset, scope, and duration |
| Request lacks required approval conditions | No privilege granted via tested path |
| Administrative connection via prohibited direct path | Denied; evidence exists at the right control layer |
| JIT privilege expired | Cannot open new sessions using expired privilege |
| Privilege revoked during an active session | Behavior tested separately and matches session-revocation design |
| Connector or log path fails | Alerting and handling follow agreed design |

Specifically, expiring new-session rights does not automatically mean active sessions terminated. If the finding requires revoking existing access, verify that behavior separately.

For JEA or command-level privileges, test permitted operation scope and denial conditions for out-of-scope actions. Do not merely confirm the user "can log in".

Tests require authorization and belong in change or test plans. Prefer equivalent test environments to confirm behavior; when production testing is needed, use approved, low-impact, monitored methods with rollback plans. Never build bypasses or run destructive commands as evidence.

### 11.3. Check Operational Effectiveness

Post-deployment, inspect real operational data matching the control:

- Access requests handled per defined criteria.
- Granted privileges carry right durations and scope.
- New assets enter the workflow.
- Alerts have responders and get handled.
- Review discrepancies are tracked to resolution.
- Expired exceptions do not silently remain in use.

For findings on periodic access reviews, fixing a form today does not prove a review cycle ran. You may record implementation complete while operational verification remains pending.

### 11.4. Sampling Without Distorting Conclusions

When testing every transaction is impossible, record sampling method, source population, timeframe, case types, and rationale. High-risk or technically distinct cases deserve separate consideration.

Never let delivery teams supply a few easy passing sessions and call it a full retest. Also do not apply a pass on one OS to another platform without equivalence basis.

If samples uncover defects, assess expanding testing and impact scope. Never drop failing cases from samples to recalculate pass rates.

## 12. End-to-End Scenario: Admin Paths Bypassing PAM

### 12.1. Initial Condition

An operations unit manages 84 servers in remote administration scope. In this example, reconciliation confirms 17 servers still retain at least one direct administrative path failing internal criteria.

17 servers is the affected asset count, not the account count. One server can hold multiple accounts and access paths. Records must preserve both detail levels to avoid underreporting.

Further checks reveal some servers use legacy network policy templates, new servers bypassed onboarding, and some emergency paths were misclassified. Due to distinct causes, a single change will not fix the entire finding.

### 12.2. Containment and Analysis

Operations confirms critical dependencies before restricting connection sources. At-risk paths receive heightened monitoring and extra approvals during remediation.

The finding owner locks a versioned population and reconciles all 84 servers against inventory, network configs, and the PAM catalog. Assets mismatching across sources enter handling rather than being dropped from the denominator.

Root-cause analysis identifies:

- Legacy deployment templates still in use.
- Server provisioning lacks a PAM gate prior to handoff.
- No periodic reconciliation for out-of-PAM administrative paths.
- Break-glass procedures fail to specify access paths and required evidence.

### 12.3. Remediation Plan

The responsible team splits the plan into actions:

1. Fix config templates and perform controlled rollout to affected servers.
2. Complete onboarding workflow for new assets.
3. Re-verify accounts, owners, and privilege scope on relevant servers.
4. Design and validate dedicated break-glass paths with proper approvals and monitoring.
5. Establish reconciliation detecting new unmanaged assets or access paths.
6. Conduct independent retesting per agreed criteria.

Each action carries an action owner and due date. Process updates tie to execution checks, not solely signed documents.

### 12.4. Verification and Closure Decision

Validators reconcile outcomes across the entire population, check varying config groups, and run approved tests. Evidence shows valid admin paths work, prohibited direct paths block, and emergency paths operate as designed.

If 2 servers still await upgrades, reports must explicitly show whether they hold exceptions or remain non-compliant. Never present "82/84 handled" as "finding fully remediated".

Once all agreed conditions are satisfied, the closure record references:

- Final population and reconciliation method.
- Deployed changes.
- Retest outcomes and test limitations.
- Operational control evidence.
- Remaining valid exceptions, if workflow permits.
- Validator and outcome approver.

Afterward, drift checks continue to catch legacy templates or improper access paths reappearing.

## 13. Managing Overdue Items, Exceptions, and Residual Risk

Overdue findings must be managed as risk decisions, not merely updating dates in a tool.

When delays threaten:

1. State which action is delayed and its evidenced cause.
2. Reassess risk over the extended period.
3. Determine how well compensating controls perform.
4. Propose a revised schedule, interim milestones, and owners.
5. Obtain authorized approval per workflow.
6. Preserve original dates and change history for honest reporting.

A useful exception states objects, rationale, residual risk, compensating controls, operator, expiration date, and revocation conditions. At expiration, action must occur: remediate, decommission, or re-evaluate and re-approve per authority.

Never auto-renew exceptions solely because systems still work. Nor apply Asset A's exception to Asset B merely because both share a vendor.

When progress depends on a vendor, records still cover what the organization controls: managing access paths, tracking usage, checking privileges, verifying updates, and preparing alternatives.

## 14. Metrics Tracking Remediation Progress and Quality

Count of findings closed per month shows workload yet fails to reflect effectiveness. A team may close many easy findings while high-risk findings linger.

Consider tracking:

| Metric | Meaning | Careful Reading |
|---|---|---|
| Open findings by risk level | Reflects backlog | Risk levels must be rated consistently |
| Finding age and days overdue | Reflects risk exposure duration | Preserve original deadlines and extension history |
| First-pass retest pass rate | Reflects delivery and evidence quality | Requires stable retest criteria |
| Finding reopen rate | Hints at closure and recurrence-prevention quality | Separate recurrence from distinct new findings |
| Population coverage remediated | Shows actual coverage | Lock version and denominator when computing |
| Expiring and expired exceptions | Reflects residual risk governance | Do not blend into remediated counts |
| New assets non-compliant post-handoff | Measures prevention of new defects | Requires reconciling from independent inventories |

Coverage ratio example:

```text
Compliant object rate
    = objects verified compliant
      / total confirmed population objects
```

If population grows as new assets are discovered, percentages may drop even while teams actively remediate. Explain denominator changes rather than reporting an isolated percentage.

Avoid setting "zero open findings" targets in ways that incentivize hiding gaps or downgrading risk. The objective is managing risk and sustaining provable controls.

## 15. Mistakes That Cause Findings to Recur

### Closing Tickets After Config Changes

Changing configs only proves an action ran. Verify scope, behavior, and operational evidence against closure criteria.

### Fixing Only Accounts in the Audit Sample

This addresses visible instances while potentially leaving the rest of the population exposed. Evaluate full criterion scope and apply suitable verification.

### Treating Training as the Sole Action

Training may be necessary, yet if provisioning paths still lack blocking gates or reconciliation, errors persist. Tie actions to verified root causes.

### Accepting Risk via Ticket Comments

A "temporarily okay" comment does not replace an authorized decision lacking objects, duration, residual risk, and operational accountability.

### Collecting Unidentified, Timeless Screenshots

Readers cannot tell which asset, config, or timeframe an image represents. Add metadata and reconcilable data rather than multiplying screenshots.

### Leaving Bypass Paths Open After PAM Launches

PAM may govern one path while another path grants equivalent privileges. Testing must cover all paths relevant to the finding.

### Skipping Consumer Checks Post-Rotation

Credentials may rotate in the vault while apps still use old copies, fallbacks, or crash. Verify both adoption of new credentials and handling of old ones per design.

### Skipping Post-Closure Monitoring

Legacy deployment templates, staff changes, or stopped connectors can reintroduce defects. Tie controls into continuous operations and change management.

## 16. Practical Exercise

### Context

An inspection discovers service accounts holding administrative rights across 6 systems. Two accounts lack verifiable owners, three lack in-period access review evidence, and one still uses a secret stored outside the vault.

Defect groups may overlap; data does not yet confirm those 6 systems represent the entire population. No signs of compromise appear.

### Tasks

1. List data needed to determine population and impact scope.
2. Propose containment actions accounting for consumer impact.
3. Formulate at least three root-cause hypotheses and how to verify each.
4. Draft a plan with action owners, target outcomes, deadlines, and dependencies.
5. Define evidence and retest criteria per defect group.
6. Explain handling if one system cannot integrate with the vault on time.
7. Identify post-closure metrics to detect recurrence.

### Self-Check Hints

A solid approach recognizes defect counts do not equal unique accounts if groups overlap. It also distinguishes a name on a list from an owner actively confirming accountability.

For out-of-vault secrets, plans must understand consumers, distribution mechanics, and revocation capabilities before changes. For access reviews, plans require evaluation results and discrepancy handling, not merely adding a review date.

If exceptions are necessary, document residual risk and verifiable compensating controls. Never mark remediation complete merely because an exception was created.

## 17. Key Takeaways

Audit finding remediation in PAM connects risk management to concrete changes across identities, access privileges, credentials, assets, and sessions. A record closes once outcomes satisfy agreed criteria and are verified under proper authority.

Achieving that requires preserving links from finding to population, root cause, actions, changes, testing, and evidence. Correction fixes current instances; corrective action stops new defects from arising; compensating controls and risk acceptance must be documented accurately with their true nature and time limits.

Remediation quality shows in the ability to prove controls operate and catch recurrence post-closure, not merely in the count of tickets moved to a completed state.

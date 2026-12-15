# Grouping Migration Waves

## 1. Purpose of Splitting Waves in a PAM Project

A Privileged Access Management (PAM) project typically must transition many existing account types and access paths into new control mechanisms: individual administrative accounts, shared accounts, service accounts, SSH keys, automated tasks, or vendor administrative sessions. Moving everything at once risks having a connector bug or undiscovered dependency impact multiple services simultaneously.

A **migration wave** is a group of transition units organized in the same deployment cadence, with defined scope, support resources, entry conditions, and its own acceptance criteria. A wave is not just a list of servers put into a vault. It must show which privileged access paths will change, who is accountable, which applications depend on them, and how to recover if the transition fails.

For example, a wave goal might be:

> Migrate administrative SSH paths for 12 test-environment Linux servers to PAM-mediated access; map user identities, test privilege revocation capability, and collect session evidence per applicable policy.

The goal above is more specific than "onboard 12 servers," because it defines the post-transition behavior required. If 12 accounts sit in the vault while administrators still use old keys to connect directly, the control objective has not been met.

After this lesson, learners can:

- Define proper transition units instead of counting accounts in isolation.
- Group by risk, dependencies, readiness, and support capacity.
- Select a representative pilot, then expand scope under control.
- Design wave entry, acceptance, pause, and rollback conditions.
- Explain why a system was placed in a specific wave using verifiable data.

Numbers, service names, and thresholds in this lesson are examples for practicing planning. During implementation, organizations must define their own thresholds based on architecture, policies, and actual testing.

## 2. Wave, Batch, and Transition Unit

### 2.1. Distinguish Three Concepts

| Concept | Meaning | Example in PAM |
|---|---|---|
| Migration program | Full scope of transition toward the target control model | Standardize privileged access for infrastructure and applications |
| Wave | Deployment group with objective, owner, change window, and acceptance gate | Migrate administrative access for a test platform group |
| Batch | Small execution slice within a wave, verified before expanding | Deploy 2 machines, observe, then deploy 4 more |

A wave may consist of multiple batches. The first batch succeeding does not authorize automatically deploying the rest. Coordinators must check against preset continuation criteria.

Do not treat a wave as "100 accounts every week." Across 100 accounts, one group may serve only interactive administration while another participates in hundreds of background tasks. Actual effort and impact differ vastly.

### 2.2. Transition Units Must Capture Dependency Relationships

The simplest unit is often imagined as:

```text
One account -> One onboarded object
```

In practice, a unit should be described by a cluster of relationships:

```text
Identity or account
    + target resource
    + access path
    + credential usage locations
    + business and technical owners
    + target control behavior
```

A unit might be "operations admin group accessing SSH on application cluster A via broker," rather than just "root account." For service accounts, a unit might be "reporting service credential and all consumers that must update when the credential changes."

Example:

- `svc-report` is used by a scheduled task and a data-export service.
- The scheduled task fetches credentials from a configuration file.
- The data-export service caches credentials in memory until restart.
- Both use the same identity on the database.

Merely placing the credential in a vault and enabling rotation without handling both consumers may leave the system working during the day yet failing during the nightly job run. The migration unit must capture both consumers, or there must be a pre-designed and verified credential-separation change.

**Transition unit does not necessarily equal entitlement unit.** Grouping multiple consumers to coordinate changes does not mean keeping a shared privileged account is a good design. Separating identities and reducing privileges still must follow the agreed target model.

### 2.3. Key Lesson: Completing Onboarding Differs from Completing Controls

A unit may pass through several milestones:

```text
Inventoried
-> Dependencies verified
-> PAM configured
-> New access path tested
-> Credential lifecycle tested
-> Legacy access path handled per plan
-> Handed over to operations
```

Wave plans must define which milestone represents "done." Do not collapse milestones into a single unverified "done" column.

## 3. Prepare Data Before Grouping

Planning waves from an unverified inventory often produces a tidy schedule that fails in execution. Sufficient data is needed to answer: what moves, who is impacted, what depends on it, and who holds decision authority.

### 3.1. Minimum Dataset

| Data Group | Required Information | Effect on Wave Placement |
|---|---|---|
| Identification | Unit ID, account, resource, environment | Avoid scope overlap or omissions |
| Ownership | Service owner, account admin, consumer operator | Ensures someone confirms impact and acceptance |
| Criticality | Business function, outage tolerance, sensitive periods | Bounds blast radius |
| Usage pattern | Interactive, service, automation, vendor access | Selects proper transition procedure |
| Credential | Password, key, certificate, or token; consumer update mechanism | Evaluates rotation and recovery plan |
| Dependencies | Consumers, schedulers, standby nodes, trust, management paths | Determines sequence and coordination group |
| PAM technicals | Connection method, network needs, verified integration support | Prevents scheduling before prerequisites exist |
| Target controls | Least privilege, JIT/JEA if applicable, approval, recording, revocation | Defines acceptance criteria |
| Operations | Change windows, on-call schedules, observability, support | Schedules wave when errors can be handled |
| Recovery | Runbooks, emergency access, execution rights, tested duration | Evaluates recoverability |

Do not store secret values in wave tables, tickets, manifests, or acceptance docs. Those artifacts store only identifiers and references to secret management systems, if applicable.

### 3.2. Assign Confidence Levels to Data

A "has dependencies" column is insufficient without knowing where the data came from. Statuses can be used:

- **Verified:** owner and operational data support the same conclusion.
- **Reported, needs verification:** information received from app team but untested.
- **Unknown:** consumers or usage scope not yet identified.

Do not turn "unknown" into "none." Units with unknown consumers must not enter automated rotation waves simply because inventory listed no errors.

Multiple sources can verify data: authorized configs, auth logs, scheduler calendars, app diagrams, and owner confirmations. Discovering dependencies must obey granted access rights; do not collect or copy credentials for "convenient checking."

### 3.3. Separate Data Cleanup from Cutover Day

A single wave should not simultaneously discover owners, fix shared accounts, test a connector for the first time, and migrate production. Preparation tasks can be tracked as separate items:

```text
Unit U-17
  Owner: unconfirmed
  Consumers: missing standby scheduler
  Readiness: not met
  Prep work: confirm owner and rehearse updating both schedulers
  Deployment wave: uncommitted
```

Assigning a cutover date before clearing these items creates pressure to mark readiness prematurely without evidence.

## 4. Grouping Axes to Apply

No single criterion suffices to split waves. Combine the axes below and document prioritization rationale.

### 4.1. Current Security Risk

Examine existing privileges and exposure:

- Accounts with high privileges or broad lateral privileges.
- Shared credentials difficult to attribute to an individual.
- Long-lived credentials, hard to rotate, or distributed to many places.
- Direct access paths bypassing controls.
- Active accounts with unclear ownership.

High current risk increases urgency to remediate early. It does not by itself prove the system is ready for migration.

If a high-risk unit is not yet ready, prioritize preparation work and apply approved interim controls. Do not quietly push it to the end of the program just because it is hard to migrate.

### 4.2. Change Impact (Blast Radius)

This axis differs from current security risk. Evaluate:

- How many services fail if authentication breaks?
- Do standby nodes, regions, or clusters share the same credential?
- Do errors appear immediately or only during end-of-day jobs?
- Can management paths be recovered while retaining controls?
- Which window allows testing full business flows?

A low-privilege account on a payment system can still cause a major outage if the application relies on it. Conversely, an admin account in a test environment may hold high privileges with limited business impact.

### 4.3. Technical Complexity and Similarity

Units of the same type often share runbooks and test cases:

- Same interactive administration method.
- Same credential distribution mechanism to consumers.
- Same OS or device model.
- Same approval and privilege revocation style.
- Same network path to PAM components.

However, sharing an OS is insufficient for grouping. Two Linux hosts may use SSH differently: one has well-managed individual keys; the other has automation dependent on hardcoded keys. Using only a "Linux" label hides critical differences.

### 4.4. Business and Operational Dependencies

Consider:

- One consumer using credentials from multiple systems.
- Multiple accounts serving one transaction chain.
- Shared operations team, on-call rotation, or change window.
- Standby components needing preserved manageability throughout cutover.
- Admin groups sharing jump hosts or network paths.

Having dependencies does not mean everything must move simultaneously. Determine whether the constraint is **ordering**, **consistency**, or merely **coordination**.

### 4.5. Practical Readiness

A ready unit needs evidence for selected conditions, such as:

- Owner confirms scope and acceptance scenarios.
- Connectivity and required technical privileges tested.
- Consumers cataloged with update plans.
- Runbook tested in an appropriate environment.
- Executors, stop decision-maker, and support staff assigned.
- Emergency access plan verified.
- No change freezes or conflicting deployments.

A "ready" checkbox filled solely by the PAM team does not substitute for confirmation from teams owning impacted systems.

## 5. Resolve Dependencies Before Locking Waves

### 5.1. Build a Fit-for-Purpose Dependency Graph

A small diagram often catches items that cannot be executed independently:

```mermaid
flowchart LR
    A[Prepare PAM connectivity and policies] --> B[Test access flows]
    B --> C[Transition interactive admin paths]
    D[Inventory service credential consumers] --> E[Prepare consumers for new retrieval]
    E --> F[Cut over service credential]
    F --> G[Verify consumers and scheduled tasks]
    G --> H[Close legacy access paths per plan]
```

The diagram illustrates prerequisite relationships; it does not require every application to follow the exact same process.

For each edge, state its meaning clearly:

| Relationship Type | Plan Handling |
|---|---|
| A must be ready before B | Put A in prep work or an earlier wave than B |
| A and B must transition state consistently | Create a coordinated group and checkpointed runbook |
| A and B share support resources | Avoid simultaneous deployment exceeding support capacity |
| A and B are redundant components | Order transitions to retain recoverability; never break both paths at once |
| A relates to B yet operates independently | Can split waves once independence assumption is verified |

### 5.2. Group Tightly Coupled Items Without Unbounded Expansion

Suppose `svc-report` has three consumers that must update in the same cutover to avoid invalid credentials. These three consumers form a tightly coupled group.

Yet the reporting system pulls data from many other sources. That does not mean the entire data warehouse must move into the same wave. Group only components where changing one side prevents the other from meeting acceptance criteria.

If a coupled group grows too large, prep design is needed to reduce coupling: splitting identities, changing secret retrieval methods, or dividing usage flows. That is an architectural change with its own owner and tests; wave planners must not assume decoupling already exists.

### 5.3. Avoid Circular Dependencies from Hidden Assumptions

Example:

- PAM needs an administrative path to recover its own components.
- That administrative path requires all of PAM to be functioning.
- No tested emergency path exists outside this dependency chain.

Putting those components into the same wave without breaking the cycle means a PAM failure can simultaneously destroy recovery access. The plan must establish an independently managed recovery mechanism outside the failure domain under review, with authorization controls, usage logging, and post-use review.

Do not use "secretly stashed" privileged accounts as a solution. Recovery paths also require owners, protection policies, and test evidence.

## 6. Process for Building the Wave Schedule

### Step 1 — Lock Control Objectives and Acceptance Units

Express goals as observable behaviors:

```text
Insufficient: Put account into PAM.

More specific:
- Administrators use individual identities to request access.
- Privileges are scoped to approved target and duration.
- Access reaches resources via the controlled path.
- Privilege revocation and expiration are tested per design.
- Session or event evidence is collected per policy.
- Legacy access paths are addressed and reconciled.
```

JIT, JEA, vaulting, rotation, and session recording are not a single mandatory bundle for every account. Select controls matching usage pattern and verified integration capability, and clearly state which belong to the wave.

### Step 2 — Apply Non-Compensable Mandatory Gates

Before scoring, filter out non-negotiable blockers:

- No accountable owner.
- Critical dependencies unverified.
- No feasible recovery plan.
- Acceptance business flows untested.
- No mechanism to grant and revoke privileges per design.
- Change window insufficient for execution, testing, and recovery buffer.

Units failing gates stay in the preparation backlog. Their prep work can be prioritized, but cutover cannot be committed.

A high risk score must not compensate for lacking a recovery path. This is why mandatory conditions are separated from priority scoring.

### Step 3 — Form Technical and Dependency Cohorts

Group units with sufficient data into cohorts sharing similar runbooks. Then overlay constraints from the dependency graph and support capacity.

Results may look like:

- Interactive SSH admin cohort with minimal consumer dependencies.
- Service account cohort whose consumers already support the new secret retrieval mechanism.
- Automation cohort needing an adapter deployed first.
- Vendor access cohort with dedicated maintenance schedules and support teams.
- Legacy systems cohort requiring time-bounded exception plans.

Each cohort still requires subdivision by impact and environment. Do not mix production and test just to reach neat batch counts.

### Step 4 — Prioritize Using Data

Scoring can help compare units that passed mandatory gates:

```text
Illustrative priority score
    = 0.45 x current security risk
    + 0.30 x control value gained
    + 0.25 x readiness level
```

Evaluate each component on the same 1–5 scale with explicit rubrics. Weights are illustrative only, not a universal PAM formula.

Deployment complexity and impact are used next to shape wave design, rather than penalizing scores so heavily that hard-to-automate systems get pushed to the end.

A prioritization decision must record written rationale:

> Unit U-08 has high risk and verified consumers. Placed in an early wave after pilot, split into a small batch because it is production and uses a specialized on-call schedule.

### Step 5 — Select a Representative Pilot

A pilot must be small enough to handle failures, yet realistic enough to generate useful lessons:

- Uses access methods and policies similar to the expansion cohort.
- Has direct owner participation.
- Has failure scenarios to test.
- Includes revocation and emergency access testing.
- Observes results from the service side, not just PAM's side.

Selecting only unused lab hosts tests connectivity, but fails to test access request workflows, user support, or operational impact.

A pilot also does not automatically validate the design for other platforms. Whenever a new integration pattern appears, run a dedicated pilot or validation batch for that pattern.

### Step 6 — Size Waves and Batches

Sizing must fit multiple simultaneous limits: deployment capacity, test capacity, application support, recovery time, and acceptable outage scope.

Do not use account count as the sole metric. Work may be normalized into estimated effort units, calibrated with actual data from earlier waves.

### Step 7 — Lock Gates, Runbooks, and Decision Makers

Each wave needs:

- Entry criteria.
- Batch-to-batch progression criteria.
- Acceptance criteria.
- Pause or rollback triggers.
- Authorized decision maker and backup.
- Required evidence checklist.
- Post-cutover observation duration.
- Handling plan for incomplete units.

Do not invent these decisions only after an incident occurs.

## 7. Sizing Waves by Real Capacity

### 7.1. Calculate Against the Change Window

Suppose a change window is 240 minutes. Reserve:

- 30 minutes for pre-change checks.
- 45 minutes for end-of-window service checks and evidence collection.
- 45 minutes for recovery buffer.
- 120 minutes remaining for batch deployment and testing.

If one unit of the same type takes an average of 15 minutes in rehearsed conditions, one execution stream theoretically supports at most 8 units:

```text
120 minutes / 15 minutes per unit = 8 units
```

This is not yet a commitment to an 8-unit wave. Resource capacity and blast-radius limits must also be checked.

### 7.2. Take the Tightest Constraint

Suppose for the same unit type:

| Constraint | Capacity in Current Window |
|---|---:|
| PAM team deployment and technical checks | 8 units |
| Application team acceptance | 5 units |
| Support team user verification | 6 units |
| Approved blast radius | 4 units |

Wave size must not exceed 4 units to satisfy all constraints. It can split into two batches of 2 units each, with a checkpoint in between.

Taking the minimum works only when figures measure the same unit type. Do not directly compare "8 interactive accounts" against "5 apps with 20 consumers" and treat them as equal capacity.

### 7.3. Reserve Capacity for Variance

History from prior waves may show a 15-minute average while some cases took 40 minutes. Planning solely on the average risks exhausting the window before testing completes.

Use variance data, recurring errors, and real support time to size buffers. After a wave with multiple dependency errors, reduce scope or refine the runbook before accelerating.

Do not increase parallelism merely because many accounts remain in the backlog. Parallelism reduces calendar time in some cases, yet increases concurrent incidents support teams must handle.

## 8. Grouping Example for a Hypothetical Organization

An organization has the following unit groups. "Unit" in the table is a defined access or credential-plus-consumer cluster, not a raw account count.

| Group | Scope | Impact Level | Key Status |
|---|---|---|---|
| A | 6 interactive SSH units in test environment | Low | Clear owners, access and recovery paths tested |
| B | 12 interactive SSH units in production | Medium | Same integration pattern as A; needs two app teams for acceptance |
| C | 3 credential units for reporting tasks | High | Consumers known; scheduled tasks need observation |
| D | 2 automation units on legacy systems | High | Unverified credential storage locations remain |
| E | 4 vendor access units on maintenance schedule | Medium | Time-bounded access; requires after-hours support |

A reasonable grouping plan:

| Phase | Proposed Scope | Rationale and Conditions |
|---|---|---|
| Preparation | Connectivity, policies, inventory, recovery paths; resolve D's data | Clarify conditions before setting cutover dates |
| Wave 1 — pilot | 2 units from A | Validate request, access, revocation, observability, and support flows |
| Wave 2 | Remaining 4 units of A and one small batch of B in separate window | Verify repeatable runbook, then confirm production differences |
| Wave 3 | Ready units of B, split by app team and blast-radius cap | Scale the verified pattern |
| Wave 4 | C, split by consumer cluster and task schedules | Do not use interactive SSH results to substitute for service rotation tests |
| Wave 5 | E aligned with vendor and support windows | Test expiration, revocation, and support workflows |
| Cutover uncommitted | D | Prioritize dependency clarification; schedule into wave after passing gates |

Wave 4 or Wave 5 may move earlier if prerequisites are met and independent support teams exist. Wave numbers are not an immutable linear schedule; dependencies and resource limits determine what can run in parallel.

### 8.1. Why Not Combine B and C?

B is interactive access, while C affects background consumers. Different verifications are required:

- For B: access request, connection, identity mapping, privilege scope, revocation, and session evidence.
- For C: consumers retrieve current credentials, update consistently, retries avoid lockouts, and scheduled tasks succeed.

Merging B and C simply because both are production creates a wave with inconsistent runbooks and acceptance criteria.

### 8.2. Why Must D Not Disappear from the Plan?

Leaving cutover uncommitted does not remove D from the program. D needs an owner and prep completion milestones:

```text
D-01:
  Missing items: verify standby consumer and credential config location.
  Remediation owner: legacy system application team.
  Required evidence: confirmed consumer list and update rehearsal.
  Interim measure: per time-bounded risk management decision.
  Review date: recorded in the plan.
```

Relying solely on the KPI "percentage of accounts onboarded" tempts teams to finish easy items and leave the highest-risk items behind. Unready lists must be tracked transparently under project governance.

## 9. Manifest for a Wave

A manifest binds scope, evidence, and decisions into one document. The example below is an illustrative structure for this lesson, not a mandatory schema of a PAM product.

```yaml
waveId: PAM-W03
purpose: Transition administrative SSH access for internal application group
environment: production
changeRef: CHG-DEMO-030

owners:
  coordinator: pam-migration-lead
  application: internal-app-owner
  operations: platform-operations
  stopDecision: change-commander

units:
  - unitId: U-021
    accessType: interactive-ssh
    targetRef: asset-demo-021
    identityScopeRef: admin-role-demo
    dependencyRefs:
      - network-path-demo
    expectedControls:
      - individual-attribution
      - time-bounded-access
      - session-evidence
      - revocation-test
    readinessEvidenceRef: evidence/U-021/preflight
    rollbackRunbookRef: runbook/U-021/recovery

execution:
  batchPlan:
    - batchId: B1
      unitRefs: [U-021]
      continueAfter: technical-and-application-checks-pass
  observeThrough:
    - agreed-operational-checks
    - agreed-scheduled-work-if-applicable

gates:
  entryEvidenceRef: evidence/PAM-W03/entry
  acceptanceChecklistRef: checklist/PAM-W03/acceptance
  stopCriteriaRef: runbook/PAM-W03/stop
  closureEvidenceRef: evidence/PAM-W03/closure
```

References must point to real evidence and runbooks in the organization's chosen systems. Do not use a `"pass"` string inside a manifest as self-proving evidence.

Manifests should be versioned or have change history. After locking scope, adding a unit requires assessing impact on dependencies, testing, support, and recoverability; do not add units via last-minute list edits.

## 10. Deployment Gates and Stop Criteria

### 10.1. Wave Entry Gate

Before cutover, verify at minimum the items defined in design:

- Scope and owners confirmed.
- Connectivity to target resources and evidence systems works.
- Access policies tested with permitted and denied scenarios.
- Consumers and dependencies resolved.
- Rotation or credential-change workflow rehearsed if in scope.
- Emergency path and recovery runbook ready.
- Application team present with service test criteria.
- No conflicting changes affecting runbook assumptions.

An unmet item needs an explicit resolution decision. If it is a mandatory prerequisite, do not convert it to "test later."

### 10.2. Inter-Batch Gate

One batch clears the way for the next only if its checks pass:

```text
Connection succeeds
    + permitted work executes properly
    + out-of-scope work denied per design
    + no unexplained new service errors
    + required evidence collected
    + sufficient recovery buffer remains
```

If remaining time suffices only for deployment without testing and recovery, halt expansion even if the prior batch succeeded.

### 10.3. Stop Criteria Must Be Observable

Example conditions requiring pause and evaluation:

- Unable to attribute session to the requesting identity.
- Critical consumer fails authentication after credential change.
- Loss of administrative access to both primary and standby components.
- Access occurs outside approved scope.
- Mandatory evidence not collected.
- Undeclared dependency surfaces.
- Insufficient time remains to execute recovery plan.

Depending on conditions, the decision may be in-place remediation within runbook scope, rolling back one batch, or halting the whole wave. Not every error requires rolling back everything, yet expansion must stop until blast radius is understood.

Quantitative thresholds like error counts or outage duration must tie to system criticality. Do not use a generic error percentage to accept a critical service going down.

## 11. Designing Rollback for PAM Migration

### 11.1. Rollback Is Not Just Restoring Configs

A PAM change can simultaneously affect:

- Authorization policies.
- Connection methods.
- Credentials on target resources.
- Consumer configurations.
- Application caches.
- Network paths or rules blocking legacy access.

Therefore, runbooks must determine the current state of each component before choosing recovery actions.

If the credential on the target has already changed, restoring an old config file may revert consumers to an invalid value. Restoring configurations and restoring authentication capability must be verified together.

### 11.2. Safe Recovery After Rotation

Suppose cutover consists of:

```text
T0: Consumers use credential C0.
T1: Credential on target changes to C1.
T2: Consumers update to use C1.
T3: Business verification.
```

If T2 succeeds only partially, determine which consumers switched and which credential is currently active on the target. Do not assume C0 still works.

One recovery option may be updating remaining consumers to the current credential state. Another may require a coordinated new credential change. The choice must reflect actual supported mechanisms, system state, and tested runbooks.

Do not promise "reverting to the old password" in all cases. Password history policies, target mechanisms, or security rules may make that inappropriate.

### 11.3. Do Not Use Unbounded Bypasses as Rollback

If recovery requires reopening a legacy access path, specify:

- Who approves and who may use it.
- Resource scope and validity deadline.
- How access is logged.
- How that path will be re-closed.
- Who verifies completion post-recovery.

A bypass opened during an incident and never closed undermines the entire wave. Track it as an open incomplete item until remediated or converted into an owned, time-bounded exception.

### 11.4. Do Not Sever Rescue Paths Before New Paths Are Verified

Transition order must preserve appropriately managed recovery capability throughout. Yet do not leave two uncontrolled access paths open indefinitely either.

Plans need a milestone for closing legacy paths and a post-closure confirmation check. For redundant systems, sequence transitions so administrative capability for the entire cluster is never lost if one component fails.

## 12. Post-Cutover Observation and Wave Acceptance

### 12.1. Choose Observation Duration Based on Actual Behavior

An interactive administrative session yields quick results. A credential used by a weekend job may remain untested if observed only 30 minutes post-change.

List all activities that must occur:

- Routine login and administrative tasks.
- Privilege revocation or expiration.
- Rotation cycles belonging to acceptance design.
- Consumer restarts if that is when credentials reload.
- Critical scheduled tasks.
- Failover to standby components when included in the test plan.

Waiting for every natural schedule is not always mandatory if an approved equivalent test exists. However, the test must prove it accurately reflects the behavior being verified.

### 12.2. Combine Signals from PAM and Services

A green PAM dashboard does not prove applications are healthy. Acceptance requires data from both sides:

| Check Side | Evidence Example |
|---|---|
| Authorization | Request approved for exact scope and duration |
| Target resource | Authenticates and executes operations with right privileges |
| Consumer | Connects successfully, completes tasks, does not use old credential |
| Service | Critical business checks pass |
| Revocation | Revocation behavior tested and explained per designed mechanism |
| Monitoring | Required sessions, events, and alerts are searchable |
| Legacy access path | Closed or managed as a time-bounded exception |

Expiring an entitlement does not automatically terminate all open sessions immediately. Verify actual mechanism behavior and record what was accepted.

### 12.3. Classify Outcomes per Unit

Operational statuses can be used:

- **Completed:** met all agreed acceptance criteria.
- **Observing:** cutover succeeded, yet remaining scenarios await verification.
- **Remediation needed:** unmet items exist, with owner and deadline.
- **Rolled back:** reverted to verified operational state per runbook.
- **Deferred:** cutover not executed because entry gate failed.

These labels are examples for practical migration plans. Do not convert every incomplete status into "success with caveats" to polish reports.

## 13. Metrics Evaluating Wave-Grouping Quality

Onboarded account counts show partial progress, yet do not evaluate outcomes.

Track metrics against the exact defined scope:

| Metric | Question It Answers |
|---|---|
| Units passing full acceptance / in-scope units | How many units actually achieved target controls? |
| Units deferred for lack of readiness | Did preparation work produce reliable data? |
| Unknown dependencies discovered at cutover | What did inventory miss? |
| Rollback count and causes | Where are runbooks or designs weak? |
| Observed recovery times | Are buffers within windows sufficient? |
| Bypass paths active past deadline | Are new controls being bypassed? |
| Consumer incidents during observation | Were credential and dependency tests adequate? |
| Support load per batch | Did wave size exceed operational capacity? |

When computing percentages, keep denominators transparent. Do not exclude hard units from scope just to boost completion percentages. If scope changes legitimately, record the decision and publish the updated calculation.

Metrics guide adjustments for subsequent waves. If the same error repeats, scaling up deployment volume amplifies failures rather than efficiency.

## 14. Common Mistakes

### Splitting by Equal Account Counts

Two waves both have 50 accounts, yet one has only interactive administration while the other has many background consumers. Effort and risk are not equivalent.

**Resolution:** define transition units, estimate effort, and apply acceptance, support, and recovery capacity limits.

### Putting All Easy Systems into Many Early Waves

The deployment team generates fast progress yet learns nothing about handling critical apps or complex dependencies.

**Resolution:** keep pilots manageable yet representative; simultaneously prioritize preparation work for high-risk groups.

### Putting All Highest-Privilege Accounts into the First Wave

High privilege increases control urgency, yet putting all into an untested change can widen incident blast radius.

**Resolution:** apply appropriate interim measures, verify recovery paths, and transition in deliberate small batches.

### Grouping All Systems of the Same Platform

Systems may all be Windows, Linux, or network devices, yet credential usage and dependencies can vary widely.

**Resolution:** group by access pattern and credential lifecycle, then consider platform to reuse runbooks.

### Treating Vault Onboarding as Complete

Credentials are stored, yet consumers still use old copies, privileges remain unreduced, and direct access persists.

**Resolution:** accept control behavior and access paths, not merely whether objects appear in the tool.

### Expanding While Unexplained Errors Remain

One error in a small batch may signal a widespread dependency.

**Resolution:** halt expansion, determine scope, fix the runbook, and verify before the next batch.

### Rolling Back by Restoring Old Files

Old files may contain invalid credentials or reopen unmanaged access paths.

**Resolution:** base runbooks on actual state of resources, credentials, and consumers; verify both services and controls after recovery.

## 15. Practice Exercises with Guided Solutions

### Exercise 1 — One Credential with Multiple Consumers

One service account is used by four consumers. Two consumers support fetching secrets from the new mechanism. The other two only read configurations at startup. The project lead wants to put the four consumers into four waves so each wave is small.

**Question:** is that split safe simply because each wave has few consumers?

**Guided answer:**

It cannot be concluded safe. You must know how the target credential changes and whether the four consumers can operate concurrently across different credential states. If only one active credential exists and rotation invalidates the old credential, splitting independently can break unmigrated consumers.

A coordinated runbook for the entire cluster is needed, or a pre-verified identity-separation / update mechanism design. The two startup-reading consumers need specific update, restart, verification, and recovery steps.

### Exercise 2 — Two Units with Equal Priority Scores

U-A and U-B both score 4.2/5 in priority. U-A has an owner and tested recovery runbook. U-B has higher privilege but lacks complete consumer identification.

**Question:** should both enter the same wave because their scores match?

**Guided answer:**

No. Scores do not replace mandatory gates. U-B has not passed the dependency gate and must be prioritized for preparation and interim risk management. U-A can deploy if remaining conditions pass. Decisions must explicitly record the prep work needed to ready U-B rather than pushing U-B to the end without a plan.

### Exercise 3 — First Batch Succeeds, Buffer Exhausted

A wave has three batches. After batch one, connectivity and business logic look good, yet resolving a discrepancy consumed the entire buffer. The deployer wants to continue because the remaining two batches are "identical."

**Question:** what should the decision be?

**Guided answer:**

Halt expansion when insufficient time remains for testing and recovery per runbook. Batch one succeeding does not eliminate failure risk in later batches. Record the variance, update estimates, and reschedule a window for the remaining portion. Do not rely on perceived similarity to override continuation criteria.

### Exercise 4 — Weekend Task Has Not Run Yet

An account transitioned and daytime applications work. A critical task runs only on weekends, with no agreed equivalent test.

**Question:** can the wave be accepted complete on cutover day?

**Guided answer:**

Insufficient basis if that task is part of acceptance criteria. Mark status as observing, maintain support, and set a verification milestone. Early acceptance requires an owner-approved equivalent test with proper evidence; do not extrapolate from daytime flows.

## 16. Pre-Wave Publication Checklist

- [ ] Each unit has ID, owner, target resource, access path, and control objectives.
- [ ] Dependencies are classified as ordering, coordination, consistency, or resource constraints.
- [ ] Unknown data is logged with preparation tasks and accountable owners.
- [ ] Pilot is representative enough for the integration pattern being scaled.
- [ ] Mandatory gates are separated from priority scores.
- [ ] Sizing and parallelism fit acceptance, support, and recovery capacity.
- [ ] Gates exist for wave entry, inter-batch, and wave closure.
- [ ] Stop conditions are observable with assigned decision makers.
- [ ] Rollback considers credential, consumer, privilege, and access-path state.
- [ ] Observation duration covers critical behaviors and tasks.
- [ ] Legacy access paths are closed or covered by time-bounded, owned exceptions.
- [ ] Evidence contains no secrets and suffices to explain acceptance decisions.
- [ ] Deferred or rolled-back units remain in the tracking plan.

A strong wave plan turns inventory into changes that can be executed, observed, and recovered. Grouping quality shows when each wave achieves its PAM controls within acceptable blast radius while generating reliable data to calibrate the next wave.

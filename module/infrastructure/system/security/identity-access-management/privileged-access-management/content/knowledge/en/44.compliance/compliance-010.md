# Mapping Controls to Risk

## 1. Objective of Mapping

In Privileged Access Management (PAM), simply having a vault, MFA, and session recording is insufficient to answer the question: **which risks are these controls reducing, where, and how?**

Mapping controls to risk means constructing an explainable and verifiable relationship between a risk scenario and the controls used to address it. Results must show:

- Which adverse event could occur, on which asset, and causing what consequence.
- Which condition or step of the scenario the control acts upon.
- Which accounts, privileges, systems, and access paths the control covers.
- Which evidence proves the control is implemented and operating.
- Which residual risk remains, and who is accountable for handling or accepting it.

In the Compliance chapter, mapping connects governance requirements with daily PAM operations. A matrix filled with checkmarks does not by itself prove a system is secure or meets every compliance obligation. The matrix's value lies in traceability from risk down to control design, actual operation, and evidence.

### End-to-End Scenario

An enterprise operates a payment database, application servers, and vendor support accounts. It purchased a PAM solution, onboarded most administrative passwords into the vault, and enabled session recording.

However:

- Some administrators still log directly into the database.
- Vendor accounts remain active after contracts end.
- Deployment pipelines hold long-lived credentials outside the vault.
- PAM administrators can alter policies and then self-review their own logs.

Mapping solely "PAM platform → unauthorized access risk" obscures all four weaknesses. This lesson shifts from mapping product names to mapping specific control mechanisms against concrete scenarios.

## 2. Distinguishing Risk, Control Objective, and Control Activity

These concepts often get collapsed into one cell, leaving readers unsure what needs verification.

| Component | Question to Answer | PAM Example |
|---|---|---|
| Asset or process | What needs protection? | Production payment database |
| Risk scenario | Who could do what, via which condition, causing what consequence? | Someone holding a leaked admin credential logs in directly and alters payment data |
| Control objective | What is the desired state? | Only authenticated, approved, and properly scoped personnel perform administration |
| Control activity | Which concrete mechanism or activity creates that state? | Time-bound on-demand role grants, blocking direct admin paths, reconciling sessions |
| Testing | How is the control evaluated? | Test access outside allowed paths and check roles are revoked past expiry |
| Evidence | Which data supports the conclusion? | Versioned policies, role grant/revoke logs, target logs, test outcomes |
| Residual risk | What can still happen after applying controls? | An authorized user may still abuse privileges within an approved window |

"Manage privileged accounts" is usually too broad an objective or activity group. "Every production privileged account has an owner; reconciled daily against inventory; ownerless accounts quarantined per approved workflow" is actionable and testable.

### 2.1. Writing Actionable Risk Statements

A helpful template:

> Due to **weak condition**, **actor or event** can perform **adverse action** on **asset/scope**, resulting in **business consequence**.

Example:

> Because vendor accounts lack automatic expiration and are not reconciled against contract status, former support personnel can retain privileged access to production servers, leading to unauthorized changes or operational data exposure.

This phrasing beats "vendor risk" because it pinpoints the condition needing remediation: access lifecycle decoupled from contracts. MFA reduces certain identity-compromise risks yet does not expire privileges of an identity still authenticating validly.

### 2.2. Do Not Call a Missing Control the Entire Risk

"No vault" is a design or implementation gap. Elaborate further:

- Which credentials exist outside management?
- Who can retrieve or use those credentials?
- Which privileges do those credentials unlock on which targets?
- Which actions could cause loss?

Without linking to scenarios, organizations easily buy tools to check off an audit line item while leaving exploitation paths intact.

## 3. Traceability Model from Risk to Evidence

The traceability chain can be visualized as follows:

~~~mermaid
flowchart TD
    A["Risk scenario on specific asset"] --> B["Control objective"]
    B --> C["PAM control activity"]
    C --> D["Deployment scope and dependencies"]
    D --> E["Testing and operational evidence"]
    E --> F["Effectiveness assessment"]
    F --> G["Residual risk and handling decision"]
    G --> H["Change tracking and mapping review"]
    H --> A
~~~

This is not a one-to-one relationship:

- One risk may require multiple controls across layers.
- One control may support multiple risks.
- A control is effective only within its actual deployment scope.
- Multiple controls may share a common dependency and fail together when that component fails.

For example, MFA, JIT approval, and user identities may all depend on the same identity provider. Never assume three control rows equal three independent layers of defense.

### Identifiers Must Be Stable

Use dedicated IDs per object to track changes:

~~~text
R-PAM-001     Risk scenario
O-PAM-001     Control objective
C-PAM-001     Control activity
M-PAM-001     Relationship between a risk and a control
T-PAM-001     Test procedure
E-PAM-001     Evidence record
EX-PAM-001    Exception
~~~

IDs here are internal illustrative conventions, not identifiers from a standard. When risk content changes, retain versions and history rather than silently altering an ID's meaning.

## 4. Practical Mapping Workflow

### Step 1 — Lock Scope and Access Paths

Identify assets, environments, account types, and access paths before selecting controls.

For a production system, examine at least:

- Human accounts: administrators, support staff, vendors.
- Non-human accounts: services, scheduled jobs, pipelines, workloads.
- Standing privileges, on-demand privileges, and emergency privileges.
- Paths via PAM broker and direct paths like console, SSH, API, or database connections.
- Administrative permissions over the PAM system itself, evidence store, and integration configs.

Examining only sessions traversing PAM can miss the very access path that bypasses the control.

### Step 2 — Decompose Scenarios into Conditions

For the risk of altering data via leaked admin credentials, a condition chain might be:

~~~text
Credential captured
    → credential remains valid
    → target accepts connections from direct paths
    → account holds overly broad write privileges
    → action goes unblocked or undetected promptly
    → data altered with unclear actor attribution
~~~

A control must act on at least one meaningful link. If that link cannot be explained, the mapping may be mere labeling.

### Step 3 — Select Controls by Mechanism of Action

Consider three main roles:

| Role | Typical Mechanism | Limitations to State Clearly |
|---|---|---|
| Preventive | JIT/JEA, access path limits, approvals, MFA, short-lived credentials | Can be bypassed or misconfigured; effective only within covered scope |
| Detective | Behavior alerts, target-to-PAM log reconciliation, access reviews | Depends on data completeness and detection latency |
| Corrective or recovery | Privilege revocation, credential invalidation, session termination, config restore | Reduces impact only if fast enough and targeting the right objects |

One activity can play multiple roles. Post-session credential rotation limits reuse of old credentials; emergency rotation after suspected exposure is also incident response. Describe actual usage context rather than merely counting control types.

### Step 4 — Write Rationale for Each Relationship

Every risk–control link needs an explanatory statement:

> C-PAM-004 reduces reuse potential of leaked administrative credentials by rotating credentials and confirming targets reject old credentials upon rotation completion.

This sentence also suggests how to test. If only a "rotation job succeeded" log exists without target-state confirmation, evidence may not suffice to conclude the old credential ceased working.

Relationships can be classified:

- **Direct:** acts directly upon a scenario condition.
- **Supporting:** supplies identities, inventory, data, or administrative capability enabling other controls.
- **Compensating:** addresses part of an objective when intended controls cannot yet apply; requires separate scope, limits, and assessment.

"Compensating" does not mean automatically equivalent. Session recording does not fully substitute for restricting privileges or blocking unauthorized access.

### Step 5 — Assign Owners, Tests, and Evidence

A usable mapping requires accountable owners for activities and evidence sources. Distinguish:

- Risk owner decides remediation priorities and accepts risk within authority.
- Control owner owns control design and effectiveness.
- Operators execute tasks, handle errors, and retain evidence.
- Assessors test outcomes with appropriate independence.

One person may wear multiple hats in small organizations, yet separation-of-duties conflicts must be identified. Allowing one person to alter policies, pick samples, and self-certify reduces assessment credibility.

### Step 6 — Assess Residual Risk

Only after knowing which controls operate effectively and what they cover can residual risk be assessed. Never lower risk ratings solely because:

- A tool was purchased.
- A policy was signed.
- A feature is enabled.
- One session succeeded during a demo.
- An audit request has an attachment.

Residual risk must tie to real limitations, exceptions, and assessment-period data.

## 5. Risk–Control Matrix for a PAM Scope

The table below uses illustrative scenarios. Frequencies, thresholds, and durations must be chosen by the organization based on sensitivity and operational capability.

| Risk ID and Scenario | Primary Controls | Risk Reduction Mechanism | Appropriate Evidence | Points to Monitor |
|---|---|---|---|---|
| R-PAM-001: Leaked admin credential used to alter production data | JIT; path restrictions; rotation; target log reconciliation | Reduces privilege lifetime, limits usage paths, and detects bypasses | Privilege grant/revoke logs, direct-path tests, target rotation status | Sessions surviving expiry; emergency rights |
| R-PAM-002: Departed employee continues using privileged account | Identity lifecycle integration; account reconciliation; disabling linked accounts | Terminates access capability upon employment end | Termination event, linked account inventory, disable logs, and denied access tests | Local or shared accounts unlinked to real persons |
| R-PAM-003: Pipeline leaks long-lived secret with production privileges | Workload identity; short-lived credentials; minimal roles; secret issuance controls | Reduces static secrets and narrows privileges workloads receive | Token issuance policies, issuance logs, role scopes, expired token tests | Compromised workload can still request tokens within granted scope |
| R-PAM-004: Vendor accesses outside support hours and scope | Sponsor; expiration dates; ticket approvals; target and window restrictions | Constrains conditions granting third-party access | Contracts or support tickets, approvals, session logs, revocation logs | Re-granting without fresh basis; stale sponsors |
| R-PAM-005: Break-glass used as routine daily path | Controlled emergency privileges; immediate alerts; independent post-use review | Increases detection and accountability of emergency access | Credential checkout logs, alerts, incident tickets, review records, post-use rotation | Emergency mechanism must function when normal services fail |
| R-PAM-006: Admin deletes evidence to conceal actions | Ship logs to separated domain; protect storage; restrict delete rights; monitor log pipeline | Limits one actor acting and erasing all traces | Retention policies, store access logs, delete-right tests, log-drop alerts | Source logs might never be emitted or shipped |
| R-PAM-007: PAM outage disrupts production incident recovery | HA; recovery drills; controlled emergency access workflow | Maintains or restores needed administrative paths | Drill results, recovery times, post-incident access and audit results | Shared dependencies on network, identity, DNS, or decryption keys |
| R-PAM-008: PAM admin loosens policies to self-grant rights | Separation of duties; sensitive change approvals; independent logging; config reconciliation | Restricts or detects self-serving configuration changes | Policy history, distinct-person approvals, admin logs, config diffs | Super-admin rights and emergency flows may bypass routine gates |

Summary matrices help spot gaps yet do not replace detailed records. Specifically, the word "JIT" does not tell what rights are granted, to whom, on which target, or who ensures actual revocation.

## 6. Detailed Example: Leaked Database Admin Credential

### 6.1. Risk Record

~~~text
Risk ID: R-PAM-001
Asset: Production payment database
Scenario: Leaked administrative credential used for unauthorized data changes
Conditions: Long-lived credential; direct connection path open; broad write privileges
Consequence: Transaction corruption, service disruption, weak attribution
Risk owner: Payment service owner
Assessment scope: Human administrative accounts on production DB cluster
Out of current scope: Application accounts; requires separate risk/mapping record
~~~

Explicitly stating exclusions prevents misinterpreting "admin accounts controlled" as "all database access controlled".

### 6.2. Coordinated Controls

**C-PAM-001 — Time-bound privilege grants tied to personal identity.**

Administrators request roles tailored to tasks. Requests include justification, target, scope, and duration. Privileges are approved per policy and revoked when conditions end.

This reduces standing privileges and aids attribution. It does not automatically block using an out-of-process local account.

**C-PAM-002 — Restricting administrative paths to targets.**

Targets and networks allow only defined administrative paths, with separate handling for emergencies. Configs must span relevant interfaces, including APIs, consoles, or other management connections.

This reduces using credentials over unmanaged paths. Test from prohibited locations and confirm denial occurs at the expected layer.

**C-PAM-003 — Limiting execution privileges.**

Roles carry only task-necessary rights. Reading logs does not require altering data; checking status rarely requires cluster-wide admin.

JEA or equivalent mechanisms restrict actions where supported. However, an allowed binary or command may invoke other operations; restricting command names alone may not bound effective capabilities.

**C-PAM-004 — Credential lifecycle management.**

Credentials are stored and delivered through controlled mechanisms; rotation is confirmed on targets. Upon suspected exposure, handling identifies related credentials, active sessions, copies, and app dependencies.

Changing passwords should not be treated as proof that all issued sessions or tokens ceased working. Check target semantics and authentication mechanics.

**C-PAM-005 — Detecting and handling unmatched access.**

Reconcile target logs with PAM data and approved requests. Administrative events lacking valid basis require investigation. Data needs identifiers precise enough to separate users, target accounts, roles, sessions, and automated jobs.

Detective controls need alert owners and response SLAs. An unworked alert is merely generated data.

### 6.3. Explaining Relationships Instead of Adding Counts

| Control | Point of Action | Conditions for Effectiveness | What Cannot Be Concluded Alone |
|---|---|---|---|
| C-PAM-001 | Reduces privilege lifetime and scope | Correct grant/revoke; no standing rights outside policy | All direct access paths are blocked |
| C-PAM-002 | Limits paths where credentials work | Covers all admin paths; consistent target/network config | Authorized users cannot abuse rights |
| C-PAM-003 | Reduces ability to run harmful tasks | Role matches task; no unexpected escalation paths | Evidence data is complete |
| C-PAM-004 | Limits credential reuse | Target synced; sessions/tokens and dependencies handled | Users with valid sessions were kicked off |
| C-PAM-005 | Detects out-of-process actions | Complete data; reliable matching; responders act | The initial action was prevented |

These five controls form a dependent, complementary chain. There is no basis to say "each control cuts risk 20%, so risk equals zero".

## 7. Testing at Three Levels: Design, Implementation, and Operation

### 7.1. Design Effectiveness

Ask whether intended mechanisms address the scenario.

Example: policy mandates MFA at the PAM portal, yet targets still accept credentials directly from the admin network. Current design fails to fully address leaked credential usage, even though portal MFA works properly.

Design questions:

- Are there bypass paths outside the mechanism?
- What happens when dependent components disconnect?
- Who can alter policies or self-approve?
- Does expired privilege remove target rights and handle sessions as intended?
- Which exceptions reopen the risk's conditions?

### 7.2. Implementation Level

Ask whether design was applied across declared scope.

Example: JIT policy is sound yet covers only 18 of 20 DB clusters. The remaining two still hold standing admin accounts.

The right conclusion is partial implementation; not "JIT is effective across all databases". Document the two clusters, sensitivity, owner, and remediation deadline.

### 7.3. Operating Effectiveness

Ask whether the control ran consistently during the observation window.

A JIT test procedure might include:

1. Identify all grants in-period and the source used to assess completeness.
2. Inspect approved, denied, expired requests and failure cases.
3. Reconcile granted privileges against approved identity, target, scope, and duration.
4. Verify target revocation; test behavior of live sessions.
5. Inspect mid-period policy changes and impact on grants.
6. Log discrepancies, root causes, impact levels, and handling actions.

No fixed sample size fits all controls. Pick samples based on risk, scale, automation, churn, and organizational methodology. Picking only the cleanest successful sessions fails to support period-wide conclusions.

### 7.4. Negative Tests and Mismatched Data

Negative tests verify what the system must reject, such as:

- Requests exceeding privileges the user may ask for.
- Requests past vendor support windows.
- Old credentials post-rotation.
- Connections from prohibited admin paths.
- Expired privileges where old sessions attempt actions.

Run in authorized environments and windows with harmless operations. For evidence controls, simulate losing a log source or late data to confirm the system does not default to "no access occurred".

## 8. Designing Traceable Evidence

### 8.1. Evidence Must Prove What Is Claimed

A config screenshot can support "feature enabled at capture time". It does not prove continuous operation for three months, full target coverage, or handling of all exceptions.

Similarly:

- Approved tickets do not prove target privileges match the ticket.
- Grant logs do not prove privileges were revoked.
- Successful rotation logs do not prove targets reject old credentials.
- Session recordings do not prove non-PAM sessions were recorded.
- Retention policies do not prove logs reached storage intact.

An evidence package must combine configuration, operational events, and test outcomes aligned with objectives.

### 8.2. Minimum Identifier Chain

For one privileged access event, you may need to link:

~~~text
Human or workload identity
    ↔ Request/ticket and approver
    ↔ Grant ID with policy version
    ↔ Target account/role
    ↔ Session ID or operation ID
    ↔ Target events
    ↔ Revocation/rotation events and verification results
~~~

Not every target shares identical fields. When direct joins fail, document correlation methods, confidence, and limits; never attribute an event to a person solely by close timestamps.

Useful metadata includes scope, evidence window, time zone, extraction timestamp, source, collector, query or filter, control version, and storage location. Time synchronization and timestamp normalization avoid false conclusions on approval, grant, and access ordering.

### 8.3. Population Completeness

Pulling session lists from PAM as total access counts can miss bypass sessions. To assess coverage, reconcile against suitable independent sources such as inventories, target permission configs, or target audit events.

Example:

~~~text
PAM recorded 950 approved sessions.
Target recorded 30 extra uncorrelated admin connections.

Cannot conclude coverage = 100%.
Classify the 30 connections: bypass, automated job, join bug,
clock skew, duplicate event, or emergency path.
~~~

When independent sources are also incomplete, conclusions must reflect uncertainty. "No discrepancies found in available data" differs from "proven zero bypasses".

### 8.4. Protecting Evidence

PAM evidence typically holds account names, sensitive targets, and operation details. Store only necessary data; omit passwords, tokens, or private keys from mapping records. Use IDs or references to access-controlled sources.

Hashes detect post-hashing file edits if hash values themselves are reliably protected. Hashes alone do not prove who created files, source completeness, or initial accuracy.

Retention periods, access rights, and protections must align with organizational policies and obligations. Never treat an illustrative retention number as universal across all systems.

## 9. Evaluating Coverage and Residual Risk

### 9.1. Coverage Requires a Denominator

A simple metric:

~~~text
JIT Coverage =
    in-scope accounts/roles verified using JIT
    / total in-scope accounts/roles requiring JIT
~~~

Declare the counting unit. Counting accounts, roles, targets, and sessions yields different metrics; never mix them under one label.

For example, 96 of 100 accounts using JIT equals 96% count coverage. Yet if the remaining four hold identity-system and vault admin privileges, the uncovered 4% may dominate total risk.

If weighting by sensitivity, describe weighting methods and model limits. High coverage never replaces evaluating concrete attack paths.

### 9.2. Separating Coverage from Effectiveness

| Situation | Coverage | Effectiveness | Interpretation |
|---|---|---|---|
| Sound policy applied to half of targets | Low | Possibly good where applied | Expand rollout and evaluate uncovered portion |
| Policy applied everywhere yet revocation fails | High per config | Fails operational objective | Fix revocation mechanics and impact of lingering grants |
| All broker sessions recorded yet bypasses exist | Undetermined for full scope | Proven only on broker path | Inventory access paths and reconcile independent sources |
| No current-period data | Unknown | Inconclusive | Collect evidence; do not default to effective |

Use distinct statuses like "designed", "partially implemented", "insufficient evidence", "operating effectively", and "operating ineffectively". Avoid forcing everything into one green or red cell that loses nuance.

### 9.3. Qualitative Scoring Example

Suppose an organization uses 1-to-5 scales for likelihood and impact with an agreed matrix. For `R-PAM-001`:

- Before evaluating current controls: likelihood 4, impact 5.
- After verifying JIT, access path limits, and operational reconciliation: likelihood may drop to 2 per organizational criteria.
- Impact stays 5 if one successful login can still alter critical data.
- Two excepted targets may require separate assessment and a conservative aggregate rating.

If multiplying scores, `4 × 5 = 20` and `2 × 5 = 10` are conventional scores, not probabilities or expected losses. Do not interpret halving the score as halving actual financial loss with certainty.

Document basis for likelihood changes. Saying "PAM enabled" is insufficient to support conclusions.

### 9.4. Risks Introduced by Controls Themselves

Controls can introduce new dependencies or risks:

- Vault outages can disrupt administration or rotation.
- Bad rotations can break application connectivity.
- Overly tight provisioning without emergency workflows can prolong incidents.
- Central recording stores can become sensitive data exposure targets.
- Overly powerful PAM admin roles can undermine multiple controls at once.

Mappings should log dependencies and link to related scenarios rather than treating controls as pure upside.

## 10. Exceptions and Compensating Controls

A legacy target lacks short-lived credential support. Operations proposes keeping a long-lived account during transition.

Exception records must clarify:

- Excepted targets, accounts, privileges, and access paths.
- Affected risks and controls.
- Why intended controls cannot yet apply.
- Interim measures and how each reduces risk.
- Evidence, owner, and authorized risk acceptor.
- Expiration timestamp, remediation plan, and exception closure criteria.

Example compensating measures include network source restrictions, approved access requests, credential protection, independent target monitoring, and post-session reviews. Re-evaluate whether credentials could still be used outside monitored paths.

Never switch the base control's status to "compliant" merely because an exception was signed. Record:

~~~text
Base control: Partially implemented
Exception: EX-PAM-014, valid until approved milestone
Compensating: C-PAM-021 and C-PAM-022
Residual risk: Accepted by risk owner within specific scope and term
Conditions: Monitored; no new accounts added; transition plan tracked
~~~

Upon exception expiration, never silently renew. Reassess status, interim measure effectiveness, and decision authority.

## 11. Structured Mapping Record Template

The YAML example below illustrates a GRC record or control register entry. It is an educational sample in this lesson, not a mandatory PAM tool schema or lesson metadata.

~~~yaml
mappingId: M-PAM-001
version: 1
scope:
  environment: production
  assetGroup: payment-database
  identityType: human-admin
  accessPaths:
    - pam-broker
    - emergency-access
  exclusions:
    - scope: application-service-accounts
      reason: tracked-in-separate-risk-record
risk:
  id: R-PAM-001
  statement: >
    Leaked administrative credentials could be used to alter
    payment data without authorization over uncontrolled access paths.
  ownerRole: payment-service-owner
  consequence:
    - unauthorized-data-change
    - service-disruption
    - insufficient-attribution
controlLinks:
  - controlId: C-PAM-001
    relationship: direct
    mechanism: >
      Grant task-specific, time-bound roles tied to personal identity
      to reduce standing privileges.
    controlOwnerRole: privileged-access-owner
    implementationState: partial
    operatingEffectiveness: not-concluded
    dependencies:
      - identity-provider
      - target-role-provisioning
    tests:
      - T-PAM-001
    evidenceRefs:
      - E-PAM-001
    exceptionRefs:
      - EX-PAM-014
  - controlId: C-PAM-005
    relationship: direct
    mechanism: >
      Reconcile target administrative events against PAM grants and sessions
      to detect access lacking valid basis.
    controlOwnerRole: security-monitoring-owner
    implementationState: implemented
    operatingEffectiveness: not-concluded
    dependencies:
      - target-audit-events
      - time-synchronization
      - event-correlation
    tests:
      - T-PAM-005
    evidenceRefs:
      - E-PAM-005
    exceptionRefs: []
assessment:
  period: defined-in-assessment-record
  evidenceCompleteness: pending-validation
  residualRiskStatus: not-concluded
  rationale: >
    Have not lowered risk level while excepted targets remain and
    reconciliation data completeness validation is pending.
review:
  accountableRole: payment-service-owner
  triggers:
    - new-privileged-access-path
    - control-failure
    - material-policy-change
    - exception-expiry
~~~

Notably, the record distinguishes deployment scope, operating effectiveness, and risk decisions. An "implemented" status does not automatically turn `operatingEffectiveness` into "effective".

In real systems, risks, controls, mappings, tests, and evidence may be separate objects. When updating a shared control, identify which mappings need re-evaluation.

## 12. Mapping to Compliance Requirements

Compliance requirements and risks relate yet are not identical:

~~~text
Applicable requirement
    → Objective to satisfy
    → Designed controls
    → Addressed risk scenarios
    → Testing, evidence, and scoped conclusions
~~~

One requirement can involve many controls; one control can support many requirements. Yet never infer:

> Control C supports requirement A; requirement A resembles requirement B; therefore C definitely satisfies B.

Reconcile exact wording, scope, objects, assessment period, and evidence criteria per requirement. When recording references, retain exact versions and confirm applicability with responsible teams. This lesson assigns no external clause IDs because its goal is mapping methodology, not interpreting a specific standard.

Avoid the converse fallacy too: satisfying an audited requirement does not mean every asset risk is handled. For instance, complete logs still do not prevent an overly broad production role.

## 13. Maintaining Mappings Across the System Lifecycle

Mappings go stale as architecture or privilege usage evolves. Events triggering reviews include:

- Adding new targets, privileged accounts, or administrative paths.
- Shifting from interactive logins to APIs or workload identities.
- Changing policies, integration versions, or privilege revocation semantics.
- Discovering bypasses, rotation failures, log drops, or abuse.
- Changing owners, vendor contracts, data classifications, or asset sensitivity.
- Renewing or expiring exceptions.
- Recovery drills revealing control dependencies fail to behave as expected.

A practical review cycle can proceed as:

1. Change owner declares affected scope and access paths.
2. Control owner identifies impacted controls and mappings.
3. Assess new design, verify deployment, and collect appropriate evidence.
4. Update effectiveness conclusions and residual risk.
5. Risk owner decides handling for remaining risk per authority.
6. Retain version, change basis, and next review milestone.

Never rewrite historical mappings to make it appear controls existed earlier. Each period's evidence and conclusions must reflect actual state during that period.

### Meaningful Tracking Metrics

Track percentage of critical risks with control owners, percentage of mappings with current tests and valid evidence, overdue exceptions, grants failing timely revocation, uncorrelated admin events, and discrepancy remediation time.

Read metrics alongside scope and severity. Rising mapping counts do not prove falling risk; falling alert counts might reflect broken log sources.

## 14. Common Mapping Mistakes

| Mistake | Why Conclusions Are Weak | Fix |
|---|---|---|
| Mapping a product name to every risk | Fails to describe mechanism or scope | Split into control activities with owners and tests |
| Using "MFA enabled" to close over-privilege risk | Auth does not bound valid privileges | Add authorization, JIT/JEA, and access review mechanisms |
| Treating recording as default preventive control | Recording does not block actions | Classify roles accurately and add response capability |
| Using PAM data alone to conclude zero bypasses | Source misses out-of-PAM paths | Reconcile inventories, configs, and suitable target telemetry |
| Summing percentage risk reductions across controls | Ignores dependencies and overlapping links | Analyze scenarios and evaluation grounds |
| Accepting exceptions then marking control compliant | Masks undeployed scope | Track exceptions, compensating measures, and accepted risk separately |
| Having policies without operational data | Fails to prove in-period operation | Design evidence packages and test procedures |
| Letting one person alter policies and self-attest | Easily misses conflicts or cherry-picks favorable evidence | Establish appropriate independent approval/review gates |
| Concluding compliant despite missing data | Confuses lack of observation with zero discrepancies | Mark "insufficient evidence" and remediate data gaps |

## 15. Exercise: Finding Gaps in a Mapping

### Prompt

A system exhibits these traits:

- Admins enter the PAM portal with MFA.
- PAM records SSH sessions passing through the broker.
- Local server accounts still carry long-lived passwords.
- Vendors have individual accounts without expiration dates.
- Management network permits direct SSH from several support hosts.
- Operations concludes: "MFA and recording addressed vendor unauthorized access risk."

Answer:

1. Rewrite a sufficiently specific risk statement.
2. Point out which conditions the two existing controls fail to address.
3. Propose a control set and mapping rationale for each control.
4. Select evidence to test vendor access capability post-support-term.
5. State residual risk if direct SSH cannot yet be closed.

### Solution Hints

A risk statement might read:

> Because vendor accounts lack expiration dates and direct SSH using long-lived passwords remains open, personnel previously granted support access can continue privileged logins to production servers after support ends, causing unauthorized changes or data exposure.

Portal MFA fails to address accounts staying active after need ends, and fails to cover direct SSH if that path bypasses corresponding auth mechanisms. Broker recording likewise fails to prove direct paths are recorded.

The control set might include:

- Bind owner/sponsor and access duration to support requests.
- Revoke accounts, privileges, and credentials upon expiration events.
- Restrict direct SSH paths or bring them explicitly under control scope.
- Grant least privilege per task and approved window.
- Reconcile target logs to detect events lacking valid support basis.
- Verify rotation and active-session handling upon access termination.

Evidence must link support requests, approved durations, target accounts, revocation timestamps, denied access test results, and related session states. Verify account inventories to avoid missing secondary local accounts.

If direct paths remain open, record an exception specifying exact source hosts, targets, accounts, and duration. Heightened monitoring does not eliminate the chance of unauthorized action prior to detection. Risk owners need to see that limit when deciding.

## 16. Expected Output

A PAM mapping adequate for governance and audit must let anyone walk the complete chain:

> Specific risk → risk-enabling conditions → control acting on those conditions → deployment scope → testing and evidence → effectiveness conclusion → residual risk.

When reading a mapping row, test yourself with three questions:

1. If this control fails, which adverse scenario becomes more plausible?
2. What evidence would change my conclusion that the control is effective?
3. Which part of the risk persists even when the control works properly?

If those three answers stay vague, the mapping needs more detail before being used to rate risk or claim requirement satisfaction.

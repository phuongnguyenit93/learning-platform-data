# Residual Risk

## 1. Lesson Objectives

**Residual risk** is the risk that remains after accounting for treatment measures currently in effect within a defined scope.

Deploying authentication, authorization, encryption, logging, or backups does not eliminate every possibility of harm. Controls have limitations in scope, configuration, response time, dependencies, and operating conditions. You must know which portion of risk has been reduced, which portion remains, and what evidence supports your decision.

In the **Risks and Assurance Levels** chapter of the security requirements module, residual risk bridges:

- Protection objectives and threat scenarios.
- Security requirements and implementing architecture.
- Test results and assessment confidence.
- Decisions to release, operate, mitigate further, or accept conditionally.

After this lesson, you can describe residual risk without relying solely on a "low" label, identify the accountable decision-maker, write measurable control requirements, and maintain decisions throughout the development lifecycle.

Levels, deadlines, and thresholds in this lesson are **illustrative conventions** requiring organizational confirmation before use.

## 2. Understanding Residual Risk Properly

### 2.1. Recalling Risk Scenario Structure

A scenario must include:

- **Assets and objectives:** what needs protection.
- **Threat source or event:** who or what can cause harm.
- **Vulnerabilities and conditions:** why the event can occur.
- **Consequences:** loss of confidentiality, integrity, availability, or business impact.
- **Context:** environment, user scope, timeframe, and dependencies.

Example:

> An unauthorized person could retrieve student submissions via API, file download paths, or export functions if these paths do not check permissions consistently, disclosing content and affecting assessment fairness.

Assessing residual risk requires returning to that scenario after controls are deployed. Do not just ask "is security enabled?"—ask "which harm paths remain feasible, under what conditions, and with what consequences?"

### 2.2. Distinguishing Assessment States

Organizations may use different terminology. Align definitions before assessing. This lesson uses the following meanings:

| Term | Meaning in Lesson |
| --- | --- |
| Inherent risk | Assessment prior to the control group identified as the subject of review; assumptions must be stated |
| Current risk | Assessment with controls actually in effect at the time of review |
| Projected residual risk | Forecast after executing planned measures |
| Assessed residual risk | Post-treatment assessment based on deployed scope and real evidence |
| Accepted risk | Risk with an acceptance decision from an authorized party, under clear conditions and expiration |

Current risk may be the residual risk from a prior treatment cycle. You do not need to invent two different numbers just to fill two columns.

"Accepted" is a governance decision status, not an attribute that lowers likelihood or consequences. Risk does not shrink automatically after a signature.

### 2.3. Plans Are Not Active Controls

Suppose a team created a task "add authorization checks to the submission export API," scheduled for next week.

- Before implementation, the weakness still belongs to the current assessment.
- After writing code but before deployment, the running environment may still retain the old access path.
- After deployment but before verification, only change information exists—not sufficient evidence of effectiveness.
- After passing tests in the stated scope, the assessment can be updated for that scope.

Do not use projected risk as current risk to pass release gates.

### 2.4. Residual Risk Does Not Mean Every Requirement Passed

Residual risk may be assessed when:

- Requirements are met, yet harm potential remains beyond control limits.
- Some controls reduce only part of the scope.
- A requirement is unmet and requires remediation or an authorized exception.
- Evidence is missing, leaving high uncertainty in the conclusion.

However, recording residual risk does not automatically permit bypassing mandatory release conditions. If a project designated a requirement as mandatory, risk decisions must follow that condition's governance mechanism.

An unfixed finding should not be renamed "accepted residual risk" to avoid tracking missing work.

## 3. Why Does Risk Persist After Controls?

### 3.1. Controls Cover Only Certain Harm Paths

Encryption at rest can reduce risk from storage media theft. It does not stop an API from returning data to a user with the wrong permissions.

MFA can reduce certain account compromise paths. It does not fix resource-level authorization bugs or prevent every wrong action by an authenticated user.

Backups can reduce data loss consequences if restorable. They cannot recall already disclosed data.

Every control must tie to a specific effect mechanism:

| Effect Type | Example | Limitations to Record |
| --- | --- | --- |
| Preventive | Authorization check before serving submissions | Must cover direct downloads, previews, and exports |
| Scope-limiting | Separating service identities by task | Compromised identity can still cause harm within granted scope |
| Detective | Alerting on repeated out-of-scope access | Does not prevent the first unauthorized access |
| Responsive | Revoking suspected sessions | Lag exists between detection, revocation, and enforcement |
| Corrective | Restoring from independent copies | Depends on data, keys, permissions, connectivity, and execution time |

### 3.2. Time Windows Are Not Eliminated

A stolen session can be used before detection or before a revocation command takes effect. Even with a 5-minute revocation target, analyze:

- Time to detect the event.
- Time to decide and issue revocation.
- Time to propagate to all enforcement points.
- Volume of operations executable during those windows.

A requirement to "revoke within 5 minutes of recording the command" does not mean "every session compromise causes at most 5 minutes of harm." The pre-detection window still exists.

### 3.3. Assumptions and Dependencies Exist

A control may rely on:

- The identity service providing accurate status.
- APIs sharing consistent permission semantics.
- The log store receiving events and alert recipients handling them.
- Recovery keys remaining usable when primary storage fails.
- The recovery environment having sufficient capacity and connectivity.
- Operations staff executing procedures properly.

Record which assumptions are critical and how to detect when they break. Do not turn an untested dependency into a guarantee.

### 3.4. Treatments Can Introduce New Risks

Examples:

- Centralizing identity eases permission management yet can create a shared availability dependency.
- Increasing log collection aids investigation yet can create another store of sensitive data.
- Break-glass recovery prevents lockouts yet can become a control-bypass path if weakly protected.
- Permission caching improves performance yet can prolong revocation latency.

New risks introduced by treatments must be recorded separately or linked clearly to the initial scenario. Do not look only at improvements.

## 4. Assessing Residual Risk Based on Evidence

### 4.1. Practical Workflow

1. **Fix the assessment scope.** Record environment, version, functions, data, and point in time.
2. **Describe the harm scenario.** State actor or event, access paths, conditions, and consequences.
3. **List actually active controls.** Separate from newly planned measures.
4. **Gather evidence.** Inspect design, configuration, behavior, and operations matching the scenario.
5. **Analyze remaining feasibility.** Examine uncovered paths, remaining privilege scope, and latency.
6. **Assess remaining likelihood and impact.** Use agreed criteria with rationale.
7. **Record confidence and unknowns.** Do not infer low levels from missing information.
8. **Make a decision.** Mitigate further, change scope, avoid activity, or accept per authority.
9. **Set monitoring conditions.** Define signals, recipients, and reassessment triggers.

Assessment is an evidence-backed argument, not subtracting points after every control.

### 4.2. Evidence Quality

| Evidence | What Does It Show? | What Does It Not Prove on Its Own? |
| --- | --- | --- |
| Architecture diagram | Intended mechanisms and boundaries | Running configuration matches design |
| Deployed configuration | Current policy on inspected component | All access paths enforce properly |
| Behavioral testing | Tested cases behave right or wrong | Zero remaining buggy paths |
| Revocation drill | Latency under test conditions | Time to detect every account compromise |
| Recovery drill | Data and service restore in drilled scenario | Every incident type achieves identical results |
| Operational audit | Events observed within logging scope | No events occurred outside visibility |

Evidence must tie to version and environment. Results from an environment with different permissions or configs may be insufficient for concluding on the release environment.

### 4.3. Separating Risk Level and Confidence

These two conclusions differ:

> Risk is rated low with evidence covering identified access paths.

> No incidents observed, so provisionally calling risk low.

The second conclusion lacks the same foundation. Record separately:

- Likelihood and impact levels per criteria.
- Assessment confidence.
- Unverified assumptions.
- Untested scope.
- Actions needed to reduce uncertainty.

Low confidence does not force every scenario to the same risk rating. Yet it must appear in the decision, especially when potential consequences are severe.

### 4.4. Avoid Arbitrary Effectiveness Formulas

Formulas like "initial risk 100, add MFA minus 80%, encryption minus another 50%" are usually meaningless without supporting models and data.

Controls can depend on one another or address the same harm path. Do not multiply arbitrary percentages as though they were independent.

With qualitative scales, record:

- Why the access path became harder or impact scope smaller.
- Which evidence confirms the change.
- Where remaining likelihood and impact sit per criteria.
- What could invalidate the assessment.

Ordinal scores aid sorting; they do not automatically produce probabilities or expected losses.

## 5. What Should a Residual Risk Record Contain?

| Field | Content to Record |
| --- | --- |
| Risk ID | Identifier linking requirements and changes |
| Asset and owner | Business value and accountable party |
| Scenario | Source, event, conditions, access paths, and consequences |
| Scope | Environment, feature, version, and point in time |
| Pre-treatment assessment | Likelihood, impact, assumptions, and counted controls |
| Active controls | Requirement IDs, enforcement points, and deployment status |
| Evidence | Results, test conditions, version, and execution date |
| Remaining risk portion | Remaining harm paths, scope, and time windows |
| Residual assessment | Likelihood, impact, and rationale |
| Confidence | Coverage level and unknowns |
| Further treatment | Tasks, owners, and deadlines |
| Decision | Who accepts or requests changes, with rationale |
| Conditions | Limits on users, data, duration, or functions |
| Monitoring | Indicators, thresholds, recipients, and actions |
| Review | Timeline and events forcing reassessment |

Do not just write "residual risk = low." Readers must understand what threats remain, within what scope, and why the current decision is reasonable.

## 6. End-to-End Example: Submission Platform

### 6.1. Context and Objectives

A platform allows students to submit work, graders to view assigned submissions, and a grading service to process tasks. The system includes APIs, a file store, export functionality, an identity service, an audit store, and backups.

The hypothetical organization has two primary scenarios:

| ID | Scenario | Consequences to Address |
| --- | --- | --- |
| R-DATA | Unauthorized party retrieves submissions via API, file download, preview, export, or revoked session | Content disclosure, privacy and assessment fairness impact |
| R-AVAIL | Primary data store lost or deleted, recovery sources unusable or recovery too slow | Loss of submitted work, disruption of assessment schedule |

Objectives in the example:

- Learners read only their own submissions.
- Graders read only submissions within assigned scope.
- System-managed access paths stop accepting sessions within at most 5 minutes of a successful revocation command recorded at the authoritative source.
- Required recovery sources sit outside the destructive scope of ordinary operational identities.
- For defined primary store loss scenarios, targets are RPO of at most 15 minutes and RTO of at most 60 minutes.
- Do not reopen revoked permissions when restoring older data.

**RPO** is the target window for data that could be lost prior to an incident. **RTO** is the service recovery time objective per agreed measurement points.

In the example, RTO starts at incident declaration and ends when authorized users can submit and read submissions again, with data and permissions verified. Time from incident occurrence to declaration must be tracked separately so true outage duration is not hidden.

### 6.2. Architecture and Enforcement Points

```mermaid
flowchart LR
    U[Student or grader] --> A[API and authorization check]
    I[Identity and revocation service] --> A
    A --> D[Submission store]
    A --> V[Preview and file download]
    A --> E[Export job]
    E --> I
    A --> L[Audit store]
    D --> B[Protected backups]
    B --> R[Recovery environment]
    R --> I
    R --> L
```

The diagram shows controls do not reside only in the main API. Export jobs must verify permissions when serving results; the recovery environment must enforce current identity and permission states.

## 7. Writing Requirements to Reduce Risk and Generate Evidence

### 7.1. SEC-RR-01 — Authentication and Revocation

All submission reading paths not approved for public access must require an authenticated identity and a session still accepted under policy. Once a session is revoked, all in-scope receiving points must refuse serving data within at most 5 minutes from the defined revocation timestamp.

- Related risk: R-DATA.
- Coverage: API, preview, file download, export, and export result download links.
- Verification: create valid session, confirm access paths, revoke, then retry using old session and links.
- Pass criteria: no endpoint still serves data past the limit.
- Evidence: revocation timestamp, endpoint list, results, and cache configuration.

If export processing is long-running, the system must recheck permissions before serving results. Do not treat enqueue-time permissions as the sole guarantee at download time.

### 7.2. SEC-RR-02 — Resource-Level Authorization

Every request to read or export submissions must be checked against identity, action, submission, and active assignment. Students must not read others' submissions; graders must not read submissions outside their assignments.

- Related risk: R-DATA.
- Enforcement points: authorization policy and all content-serving components.
- Verification: use test accounts for different owners, unassigned graders, and out-of-task service identities.
- Pass criteria: out-of-scope operations denied; in-scope operations succeed.
- Evidence: permission matrix and results across every access path.

Being authenticated does not mean being authorized. SEC-RR-01 and SEC-RR-02 require separate verification.

### 7.3. SEC-RR-03 — Protecting Data and Copies

Submissions, previews, exports, and backups must reside in approved storage systems with appropriate access policies. Data at rest and in transit must meet confirmed protection policies; do not enable public access outside intended usage scope.

- Related risk: R-DATA and disclosure paths outside the main API.
- Verification: attempt direct unauthorized access to store or download paths; inspect protection status across storage locations and transit channels.
- Pass criteria: no out-of-policy read paths and actual configs match requirements.
- Evidence: storage inventory, effective configs, and test results.

Encryption does not reduce risk from an API that actively returns data to the wrong user. Analyze SEC-RR-03's effect strictly for the harm paths it addresses.

### 7.4. SEC-RR-04 — Auditing and Detecting Loss of Observability

Denied access attempts, data exports, permission changes, session revocations, and backup policy changes must generate events containing identity reference, action, target asset, timestamp, and outcome. Do not log submission contents or full tokens.

In this example, events must reach the central store within at most 5 minutes; audit stream loss must raise an alert within 10 minutes via a suitable stream-health check.

- Related risks: R-DATA and R-AVAIL.
- Verification: generate valid and invalid actions, measure latency, inspect fields, and simulate stopping forwarding.
- Pass criteria: complete events, no secret exposure, alerts arrive at recipients within limits.
- Evidence: scrubbed event samples, latency measurements, and alert records.

Audit events do not prove operators acted on alerts. Acknowledgment and response times must be specified separately if cited to argue risk reduction.

### 7.5. SEC-RR-05 — Protecting Recovery Sources

Ordinary operational identities must not be able to delete or render unusable all recovery sources needed for submissions within the defined retention period.

Protection scope must cover copies, retention policies, decryption keys, and access permissions needed for recovery.

- Related risk: R-AVAIL.
- Verification: using an ordinary operator role, attempt deleting copies, shortening retention, or disabling keys outside authority in a test environment.
- Pass criteria: usable recovery sources remain per design when this identity is compromised or misused.
- Evidence: effective policies, test results, and dependency list.

Separating two stores while allowing the same identity to destroy both fails the objective.

### 7.6. SEC-RR-06 — Recovering Accurate Data and Permissions

In the example's primary store loss scenario, the service must achieve RPO of at most 15 minutes and RTO of at most 60 minutes per defined measurement points. Before reopening the service, verify content, version, and current permissions.

- Related risk: R-AVAIL, while preventing reintroduction of R-DATA access paths.
- Verification: use timestamped synthetic data, revoke a permission after creating a backup, restore from the older copy, and verify.
- Pass criteria: data and timing targets met; revoked permissions do not resurrect.
- Evidence: drill report, timestamps, and functional, data, and permission check results.

Restoring a file does not prove the service is ready. Conversely, the service starting up does not prove data and permissions are accurate.

## 8. Reading Results and Assessing Remaining Risk

### 8.1. Illustrative Evidence Set

IDs and results below are hypothetical data for learning how to reason, not a test report of a real system.

| ID | Hypothetical Result | Permissible Conclusion |
| --- | --- | --- |
| E-01 | Permission matrix passed on API, preview, download, and export with test roles | Tested permission cases behave properly in the tested version |
| E-02 | Revocation enforced after 3 minutes on API and after 9 minutes on export result download path | SEC-RR-01 fails for the full scope |
| E-03 | Inspected stores have no public access; protection configs match | Inspected storage paths satisfy SEC-RR-03 |
| E-04 | Audit arrives in 2 minutes; stream-loss alert arrives in 8 minutes | Tested thresholds of SEC-RR-04 are met |
| E-05 | Operator role cannot delete or disable protected recovery sources | Tested privilege limits support SEC-RR-05 |
| E-06 | Primary store loss drill had 12-minute data loss window, service restored in 52 minutes; revoked permissions did not return | SEC-RR-06 passes for that drilled scenario and conditions |

Do not conclude "all incidents achieve 60-minute RTO" from E-06. Keep conclusions bounded to the incident type, data, volume, staffing, and dependencies tested.

### 8.2. Assessing R-DATA

What is supported by evidence:

- Authorization checks work properly in E-01 cases.
- No public paths seen in locations checked under E-03.
- Auditing supports awareness of certain behaviors per E-04.

Unmet or remaining elements:

- Export download path still accepts sessions past the 5-minute limit.
- Data legitimately downloaded prior to revocation cannot be recalled merely by deleting server-side permissions.
- Compromised accounts or sessions can act before the event is detected.
- Cases outside the test matrix are not proven by E-01.

Appropriate conclusion:

> R-DATA has measures reducing some access paths, but the revocation requirement fails on the export feature. Insufficient basis to conclude full scope meets release criteria. Remediate and re-verify the export download path; projected post-fix risk must stay separated from current risk.

If SEC-RR-01 is a mandatory release condition, do not use a "low residual risk" label to substitute for a failing result. A proposal to disable export can only enter the new state after it is executed, all related paths checked, and scope updated.

### 8.3. Assessing R-AVAIL

What is supported:

- E-05 shows the tested operator role cannot destroy recovery sources within tested scope.
- E-06 meets RPO and RTO targets for the primary store loss scenario.
- Current permissions are reapplied before reopening the service.

Remaining risk portion:

- A window of data newer than the recovery point can still be lost.
- Outage duration still occurs during restoration.
- Simultaneous failure across primary store, recovery sources, and key service was not drilled in this evidence set.
- Volume or dependency changes could make the 52-minute result unrepresentative.

A decision may accept this risk within the confirmed incident scope and conditions while requiring extra checks on shared dependencies. Do not interpret this as accepting every type of data loss.

Accepting R-AVAIL does not make R-DATA pass. Release decisions must evaluate all risks and release criteria holistically.

## 9. Treatment or Acceptance Decisions

### 9.1. Common Options

| Option | Meaning | Example |
| --- | --- | --- |
| Mitigate further | Add or fix controls | Fix export path to meet revocation target |
| Avoid activity | Do not perform or alter risky part | Withhold bulk export from release scope |
| Share or partially transfer | Allocate some duties or consequences to another party | Use service with commitments and clear duty split |
| Conditional acceptance | Allow continuing within defined scope and duration | Accept outage of drilled scenario with monitoring plan |

Using a vendor does not eliminate risks to organizational objectives. Specify who handles configuration, detection, remediation, recovery, and providing evidence.

### 9.2. Who Holds Acceptance Authority?

Approvers must hold authority over affected consequences and scope. Engineering supplies technical information yet does not implicitly decide all acceptable losses on behalf of business owners.

Roles can be divided:

- **Risk owner:** accountable for tracking and proposing treatment.
- **Engineering team:** implements controls, describes limits, and provides evidence.
- **Testing or assessment team:** verifies within assigned scope.
- **Business owner:** confirms impact and acceptance boundaries.
- **Project governance approver:** decides within delegated authority.
- **Operations:** monitors conditions, detects changes, and executes responses.

A decision cannot simply say "team agreed." Know who decided, on what information, and what conditions force revisiting the decision.

### 9.3. Conditional Acceptance Template

Example for R-AVAIL:

```text
Decision ID: ACCEPT-AVAIL-01
Scope: Submission service, evaluated version and environment.
Scenario: Primary store loss; recovery sources and dependencies active.
Evidence: E-05 and E-06 of the illustrative scenario.
Residual risk: Potential data loss window and outage duration
within confirmed targets; uncertainty remains for simultaneous failures.
Approver: Authorized role for the learning service.
Conditions: Maintain backup protections, permissions, and dependencies as assessed.
Next actions: Assess shared dependencies and uncovered scenarios.
Review deadline: After 30 days or earlier if conditions change.
Limitation: Does not replace R-DATA treatment decision.
```

Specific people, deadlines, and conditions must be filled in for real records. An unsigned template without a decision-maker is not evidence of acceptance.

Reaching a review deadline does not mean automatically disabling protections. Re-assess, renew, remediate further, or adjust operations per defined authority.

### 9.4. Acceptance Does Not Mean Close and Forget

Accepted risks still require:

- Preserving records and rationale.
- Maintaining controls on which the decision rests.
- Monitoring conditions and thresholds.
- Handling changes or incidents that invalidate the assessment.
- Reviewing on schedule.
- Recording when the risk leaves scope or is treated otherwise.

"Accepted" status does not make a broken control acceptable under every circumstance.

## 10. Monitoring Conditions to Keep Decisions Valid

### 10.1. Selecting Signals Tied to Risk Rationale

Do not collect every possible metric. Observe the conditions supporting the decision:

| Condition Relied Upon | Signal to Monitor | When Must Action Be Taken? |
| --- | --- | --- |
| Revocation meets limit | Enforcement latency at receiving points | Any point exceeds 5 minutes or verification evidence goes stale |
| Recovery sources protected | Changes to permissions, retention policies, and key usability | New rights could destroy recovery sources or change is unassessed |
| Backups sufficiently fresh | Recovery point age and copy-creation failures | Potential data loss window exceeds confirmed target |
| Timely recovery possible | Volume, dependencies, drill outcomes, and config drift | Changed conditions render prior results unrepresentative |
| Auditing active | Latency, stream loss, and alert acknowledgment | Exceeds thresholds or loses visibility |
| Appropriate data scope | Data types and actual object counts | More sensitive data added or impact scope expands |

Signals are not direct measures of total risk. For example, backup age helps evaluate RPO readiness yet does not prove data is restorable or keys remain usable.

### 10.2. Writing Requirements for Monitoring

An additional requirement might be:

> When permissions on the service's backup store or recovery keys change, the system must generate an event and route it to the accountable team within at most 5 minutes. Changes must be reconciled against active acceptance decision conditions before being marked resolved.

Verify with a synthetic change in a test environment, reconciling timestamps, recipients, and handling records. Someone must be accountable for reviewing, not just an unmonitored automated notification.

An alert metric breaching threshold should trigger defined actions: verify, restrict features, apply fallback, or escalate to authority. Do not assume every threshold breach triggers the exact same response.

### 10.3. Events Forcing Reassessment

- Adding data types or features into scope.
- Opening additional APIs, download paths, exports, or integrations.
- Expanding an identity's privileges or sharing across environments.
- Changing authentication, caching, tokens, or revocation mechanisms.
- Changing backup stores, keys, vendors, or deployment regions.
- Expanding user base or shifting critical business timing.
- Incidents, new findings, or evidence of non-functioning controls.
- Reaching review deadlines or exception expiration.

Do not wait for scheduled review cycles if a critical assumption has already broken.

## 11. Do Not Assess Each Risk in Isolation

### 11.1. Shared Dependencies Can Expand Consequence Scope

Suppose three services each have residual risk rated acceptable. Yet all three share one identity service and one backup admin account.

A failure or compromise in the shared dependency can:

- Halt multiple services simultaneously.
- Render recovery paths inaccessible together.
- Let one compromised account affect multiple data sources.
- Force recovery plans to compete for the same staff or resources.

Do not add or average ordinal ratings to conclude overall safety. Create cross-service scenarios and evaluate combined blast radius.

### 11.2. Sensitivity Testing Conclusions

A practical exercise is varying assumptions one by one:

- If volume doubles, does the RTO target still hold?
- If the identity service fails, who can initiate recovery?
- If alerts lag 30 minutes longer, what data could be taken?
- If one person holds both app permissions and backup permissions, does the boundary still hold?
- If an incident occurs right before submission deadlines, do business consequences rise?

The goal is finding assumptions that could flip decisions. When data is missing, record verification tasks instead of asserting controls remain adequate.

## 12. Traceability Across the Development Lifecycle

### 12.1. From Risk to Decision

| Risk | Requirement | Illustrative Evidence | Decision Implication |
| --- | --- | --- | --- |
| R-DATA | SEC-RR-01 | E-02 shows export path takes 9 minutes | Fails 5-minute limit; needs remediation before meeting full-scope gate |
| R-DATA | SEC-RR-02 | E-01 | Supports permission conclusions for tested cases |
| R-DATA | SEC-RR-03 | E-03 | Supports protection of inspected stores and access paths |
| R-DATA, R-AVAIL | SEC-RR-04 | E-04 | Supports detection; does not replace preventive controls |
| R-AVAIL | SEC-RR-05 | E-05 | Supports argument separating recovery-source destruction scope |
| R-AVAIL | SEC-RR-06 | E-06 | Supports conditional acceptance for drilled scenario |

Tables must update when code, configuration, scope, or evidence changes. A link to old results does not prove the new version still passes.

### 12.2. In Design, Build, and Release

During design, pre-identify unacceptable consequences and required evidence depth. This avoids picking architectures incapable of meeting revocation or recovery targets.

During build, keep projected risk separate from current status. Every requirement needs enforcement points and tests matching the harm path.

Before release, reconcile mandatory conditions, failed results, unverified assumptions, and acceptance decisions. Do not flip every status to "closed" just to clear a checklist.

### 12.3. In Operations and Decommissioning

In operations, monitor conditions and evidence representativeness. Assurance drops when controls change without verification or when observability is lost.

When retiring a feature, assess what remains: exports, accounts, tokens, logs, backups, and data at integration partners. Turning off the main API may not remove all harm paths or consequences.

A risk can be closed when it leaves scope or the harm mechanism is demonstrably eliminated. Records should still retain decisions and evidence per document management policy.

## 13. Common Mistakes

| Mistake | Why It Is Insufficient | How to Handle |
| --- | --- | --- |
| Writing "residual low" without a scenario | Unclear what remains and who assessed it | Describe harm path, consequences, scope, and rationale |
| Counting unimplemented controls | Makes current risk appear lower than reality | Separate current from projected |
| Having config equals effective control | Behavioral and bypass paths untested | Gather appropriate evidence at enforcement points |
| Each control reduces risk by an arbitrary % | No model; may double-count effects | Reason by occurrence path, scope, and evidence |
| Equating acceptance with risk reduction | Decision does not alter likelihood or impact | Record decision status separately |
| Using residual risk to bypass unmet requirements | Masks missing release gates | Record failures clearly and apply proper governance |
| Failing to distinguish unknown from low | Missing info treated as safe | Record confidence and verification plan |
| Accepting one risk and treating release as approved | Ignores other scenarios and gates | Assess holistically before deciding release scope |
| Assuming backups address every consequence | Does not fix disclosed data or undetected tampering | Select controls per consequence type |
| Using a vendor to declare zero risk | Retained duties and dependencies unexamined | Clarify shared scope and evidence |

## 14. Practice Exercise

A document management system has requirements:

- Only members of the right group can read documents.
- Permission revocation takes effect within 10 minutes.
- Service must recover within 2 hours for primary store loss.
- Do not log document contents or tokens.

The team provides these facts:

1. Authorization checks in the main API passed.
2. Direct file download paths have not been checked.
3. Permission cache currently has a 30-minute TTL.
4. Recovery drill completed in 95 minutes for a defined scenario.
5. Plan exists to add log-stream-loss alerts next month.
6. Business owner has not confirmed acceptable data-loss window.

Tasks:

1. Write two risk scenarios specifying assets, sources, conditions, and consequences.
2. Separate active controls, existing evidence, plans, and unknowns.
3. Explain why the 10-minute revocation requirement cannot yet be concluded as met.
4. State the properly scoped conclusion from the 95-minute recovery result.
5. Write one requirement for direct download paths and one for auditing.
6. Draft a residual risk record with owner, conditions, and review deadline.
7. Propose who confirms impact and who holds acceptance authority.
8. Name one change requiring immediate reassessment of the decision.

Suitable phrasing for the revocation portion:

> Current risk has not been fully assessed across all read paths. The main API has authorization check evidence, yet direct download paths remain untested and a 30-minute cache raises concern about missing the 10-minute revocation target. End-to-end behavior must be verified and addressed before concluding the requirement passes; the planned cache fix does not count toward reducing current risk.

Self-check:

- Did I describe remaining risk or merely enter a level?
- Are counted controls genuinely active?
- Does evidence match environment, version, and access paths?
- Did I distinguish detection time from revocation execution time?
- Were drill results extrapolated beyond the tested scenario?
- Are any mandatory conditions unmet or key assumptions unverified?
- Does the approver hold authority over the consequences?
- Does the decision include monitoring signals and reassessment triggers?

## 15. Key Takeaways

Residual risk is the risk remaining after accounting for active controls within a defined scope. It must be described with scenarios, likelihood, consequences, evidence, and limits; a plan or signature does not automatically shrink risk.

Acceptance decisions must tie to authority, conditions, deadlines, and monitoring accountability. Security requirements, architecture, verification tests, and risk records must stay linked as the system evolves so decisions always rest on explainable, inspectable state.

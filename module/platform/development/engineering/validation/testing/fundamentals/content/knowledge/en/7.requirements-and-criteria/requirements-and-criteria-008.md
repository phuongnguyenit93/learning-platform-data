# Distinguishing Feature Acceptance Criteria from Test Completion Criteria

An assignment-submission feature may satisfy every written business rule: accepts valid files, persists the submission, returns a confirmation ID, and blocks late submissions. Yet the test team might still have unexecuted high-risk cases, a blocked authorization test, and unassessed data-loss risks when the storage service times out. So has the feature **passed acceptance requirements**? And is the testing activity **ready to conclude**? These are two different decisions requiring two different kinds of criteria.

**Feature acceptance criteria** describe the conditions a feature or product item must satisfy to be considered meeting agreed needs and requirements. **Test completion criteria** (often called *exit criteria*) describe the evidence and conditions required to finish a testing activity, level, phase, or cycle within a defined scope.

This lesson belongs to the **Requirements and Criteria** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Distinguishing these two criteria helps teams avoid two common false conclusions: "tests are green so the feature definitely meets user needs" and "the feature seems right so we can stop testing." Learners connect requirements with oracles, test cases, execution results, defects, residual risks, and release decisions.

## Learning Objectives

After this lesson, you can:

1. Explain the purpose, scope, timing, and confirming authority of **feature acceptance criteria** and **test completion criteria**.
2. Distinguish these two criteria from **acceptance testing, entry criteria, Definition of Done, release criteria**, and defect closure conditions.
3. Write specific, observable feature acceptance criteria convertible into test cases/oracles.
4. Build test completion criteria grounded in coverage, execution results, defects, risks, environment, and evidence quality.
5. Apply both criteria to an end-to-end feature, knowing how to handle cases where acceptance criteria pass yet testing is incomplete, or testing concludes while the feature is unaccepted.
6. Report scope, exceptions, residual risks, and accountable owners clearly when making decisions.

## 1. Two Questions, Two Purposes

### 1.1. Feature Acceptance Criteria Answer: "What Must the Feature Satisfy?"

**Acceptance criteria** are agreed conditions determining whether a feature, user story, or product item meets stakeholder expectations. They are usually expressed in business/user language and can include both functionality and quality attributes.

For example, for an assignment submission feature:

- Authorized students can submit valid PDF files before the deadline.
- The system displays "Submitted successfully" only after the server persists the submission.
- Students can view details of their own submissions.
- Files exceeding the size limit are rejected per agreed rules.

These describe **behaviors and outcomes the product must deliver**. They become the basis for designing test conditions, test cases, reviews, and acceptance evaluations.

### 1.2. Test Completion Criteria Answer: "Is There Sufficient Evidence to End This Testing Activity?"

**Test completion criteria (exit criteria)** are the set of conditions used to decide whether a testing scope has reached an acceptable level of completion. They may consider:

- Which important conditions/risks have test cases and how far execution progressed.
- PASS, FAIL, BLOCKED, INCONCLUSIVE results and result trustworthiness.
- Open defects, severity, impact, and handling plans.
- Whether test requirements, environment, data, tools, and evidence are sufficiently reliable.
- Whether unverified risks are disclosed and accepted by proper authority.

For example, before closing the system test cycle for the submission flow, the team stipulates: high-priority conditions must have valid results; scenarios for data loss, wrong permissions, and false success confirmations must be verified; zero critical defects remain without handling decisions; every BLOCKED case has a reason, owner, and next action.

These conditions evaluate the **adequacy and reliability of testing activities** within the chosen scope. They do not replace the requirements the feature itself must satisfy.

### 1.3. Direct Comparison Table

| Perspective | Feature Acceptance Criteria | Test Completion Criteria |
| --- | --- | --- |
| Question | Does the feature meet agreed requirements and needs? | Does testing have sufficient evidence and conditions to conclude? |
| Target evaluated | Behavior, outcomes, and quality of feature/product | Completeness, coverage, and trustworthiness of testing activity |
| Scope | One feature, user story, requirement, or product item | One test cycle, test level, test phase, release test, or defined scope |
| Content | Business rules, data, permissions, outcomes, experience, quality | Covered test conditions, executed cases, results, defects, environment, risks |
| Basis source | User needs, requirements, contracts, business rules, quality goals | Test plan/strategy, risk assessment, quality requirements, resources, project policy |
| Timing | Clarified while specifying and developing the feature; used in reviews and acceptance | Planned before testing, tracked during execution, evaluated at closure |
| Proposer / approver | Product owner, business rep, relevant users, and engineering per project governance | Test manager/QA lead and stakeholders per plan, authority, and project policy |
| Outcome | Feature meets / does not meet acceptance criteria | Test scope complete / incomplete, or closed with documented exceptions |
| Example | Do not confirm submission success unless submission is persisted | Persistence-failure, retry, and permission scenarios executed with evidence; remaining defects assessed |

**Memory aid:** acceptance criteria describe the **product's destination**; completion criteria describe **readiness to conclude after testing**. The two are closely linked yet cannot substitute for each other.

## 2. Why Not Use One Criterion in Place of the Other?

Four scenarios frequently cause confusion:

| Scenario | Feature Acceptance Criteria | Test Completion Criteria | Meaning |
| --- | --- | --- | --- |
| **A. Feature passes, testing insufficient** | Executed cases all pass; no deviations seen in checked criteria | High-risk cases remain unrun or BLOCKED | Cannot conclude testing if mandatory evidence is missing |
| **B. Testing concluded, feature fails** | One or more criteria unsatisfied; defects verified | Planned test scope ran sufficiently; defects triaged and reported; cycle closes per plan | Ending testing does not mean accepting the feature |
| **C. Both pass** | Valid evidence exists for acceptance criteria | Coverage, results, defects, and report conditions met per plan | Stronger basis for proceeding to next decision |
| **D. Both fail** | Feature still has deviations or missing requirements | Insufficient execution, unstable environment, or unreliable evidence | Must clarify, fix, or restore test conditions |

Example of Scenario A: the submission system accepts right files before deadline in executed cases, yet cross-student access permissions were never tested. Passing functional cases cannot justify concluding testing if privacy is a top risk in the plan.

Example of Scenario B: the team runs the full test suite, catches a bug where the server reports "Submitted" without saving data, logs the defect, reports risks, and closes the cycle per schedule. **The testing activity may have ended**, yet the feature fails acceptance criteria and should not be considered ready to release.

## 3. Feature Acceptance Criteria: Writing from Needs to Oracles

Good criteria align stakeholders on **correct behavior**, can be evaluated by evidence, and are clear enough to design tests.

### 3.1. Traits of Useful Acceptance Criteria

1. **Specific:** state objects, states, conditions, and outcomes, avoiding generic terms like "fast," "easy," "safe" without accompanying definitions.
2. **Observable / verifiable:** identify what evidence shows the criterion holds; do not merely state intent.
3. **Fit for need:** tie to tasks and user value rather than prescribing buttons or implementation details.
4. **Non-contradictory:** consistent with other requirements, rules, and contracts; state exceptions explicitly.
5. **Well-bounded:** specify scope, permissions, data, states, boundaries, or influencing dependencies.
6. **Sourced and confirmed:** clarify who approved and which version is the active basis.
7. **Decomposable into checks:** test conditions, cases, expecteds, and observation points can be derived from them.

### 3.2. From Vague Sentences to Verifiable Criteria

| Weak Wording | Problem | Improved Example (When Business Approved) |
| --- | --- | --- |
| "Upload must be fast" | Missing load, threshold, measurement points | "Under environment config X and load Y, P95 duration from server receiving request to returning completion response does not exceed T seconds." |
| "Users cannot view others' work" | Lacks boundaries and unauthorized behavior | "Account A not owning B's submission must not receive file content or protected metadata when calling retrieval API with B's ID." |
| "Report success when done" | "Done" is undefined | "Return SUBMITTED status and submissionId only after the submission is durably saved per agreed mechanism." |
| "Accept 20 MB PDF" | MB vs. MiB units and boundary unclear | "Accept PDF with size ≤ 20 MiB (20 × 1,024 × 1,024 bytes); reject files exceeding threshold." |
| "Submit on time" | Timezone, receipt timestamp, equality unclear | "Use server receipt timestamp; accept if timestamp is not later than stored UTC+07:00 deadline for the assignment." |

Improved wording shows examples. Threshold T, load Y, durable storage details, permission rules, and PDF validation rules must be confirmed by the requirement owner; never invent unagreed values.

### 3.3. Using Given–When–Then to Clarify Behavior

A common structure:

- **Given:** context, data, permissions, and initial state.
- **When:** action or event occurring.
- **Then:** observable outcomes and invariants to preserve.

Example:

~~~gherkin
Feature: Assignment submission

Scenario: Student submits valid PDF before deadline
  Given the student is ACTIVE and authorized to submit
  And the assignment is still before its deadline
  And the PDF file is valid within configured limits
  When the student submits the file and server saves the submission successfully
  Then the system returns status SUBMITTED with submissionId
  And the student can view details of their own submission

Scenario: Do not confirm success when storage fails
  Given the student is authorized and the file is valid
  When the storage service cannot persist the submission
  Then the system does not return SUBMITTED for an unsaved record
  And the response indicates incomplete operation per error contract
~~~

The second scenario still needs error codes or recovery states defined if the project requires them. Yet the core rule **never confirm success before saving** is already strong enough to catch a severe failure.

### 3.4. Acceptance Criteria Are Not a List of Every Test Case

One criterion can be checked by multiple cases: normal, boundary, negative, authorization, retries, and dependency errors. Conversely, one integration test can provide evidence for multiple criteria. Therefore:

- Criteria describe **required behavior/outcomes**.
- Test conditions break down **aspects to check**.
- Test cases specify **data, states, actions, and expecteds**.
- Test procedures organize **execution steps, evidence collection, and cleanup**.

Do not stuff dozens of UI steps into acceptance criteria. When criteria over-specify implementation details, teams may miss better solutions that still meet goals. Keep criteria focused on **behavior and outcomes**, leaving execution details in test design and test documentation.

## 4. Test Completion Criteria: Defining Sufficient Evidence in Scope

Completion criteria must reflect **test level/cycle goals**, risk level, resources, and required evidence depth. No single percentage or defect count fits every project.

### 4.1. Common Completion Criterion Categories

| Category | Question | Criterion Example |
| --- | --- | --- |
| **Requirement / condition / risk coverage** | Which important items were verified? | All high-priority test conditions have at least one valid test case and recorded results |
| **Execution** | Have mandatory cases run? | Mandatory cases in release scope executed; blocked cases handled per rules |
| **Results** | How many PASS/FAIL/BLOCKED/INCONCLUSIVE? | Zero critical cases inconclusive; minimum execution rate per plan |
| **Defects** | What severity and impact do open defects have? | Zero critical-severity defects without handling decision; remaining defects have owners and plans |
| **Environment and data** | Are results trustworthy and reproducible? | Build, config, data, dependencies appropriate; environment issues did not invalidate results |
| **Evidence / reporting** | Can conclusions be audited? | Logs, test runs, traces, requirement/defect links, and reports stored |
| **Residual risks** | Are unverified items disclosed? | Unexecuted high-priority risks have assessment and acceptance/escalation decisions |
| **Operations / handover** | Can receiving teams operate and support? | Monitoring alerts, rollback, support guides, and operational access ready if in scope |

Not every test cycle needs every category. For instance, closing unit tests does not need user UAT criteria; dedicated security testing needs its own vulnerability evaluation and evidence rules. Criteria must **match the announced goal and scope**.

### 4.2. Writing Measurable Completion Criteria

Weak:

> "Tests must run enough and have no serious bugs."

Unclear points:

- Does "enough" mean all cases or high-priority cases?
- Which severity scale defines "serious bugs," and who classifies them?
- How are known defects with mitigations handled?
- Do BLOCKED cases count as executed?
- Who accepts untested risks?

More concrete example for **release R system test cycle**:

1. All **Critical/High** test conditions in the risk register map to test cases; each mandatory case has valid results on the designated build.
2. Cases covering **submission loss, false success confirmations, and unauthorized access** ran in appropriate environments; zero BLOCKED/INCONCLUSIVE outcomes lack handling decisions.
3. Zero open **Critical** defects. Remaining High defects have impact analysis, mitigations, owners, and authoritative approval before closure.
4. All FAIL tests have linked issues or triage decisions with evidence; expecteds were not modified to turn results green.
5. Build, configuration, data, and environment are recorded; cases run on mocked environments are marked explicitly.
6. Summary report states execution rate, results by condition/risk, blocked cases, open defects, and residual risks.

Critical/High levels are **examples of one hypothetical organization's scale**. Real projects must define severity/priority scales and approval authority; criteria must not use vague words without rules.

### 4.3. Scope of Test Completion Criteria Must Be Stated Explicitly

"Testing is finished" lacks critical context without knowing:

- Finished **unit testing**, **integration testing**, **system testing**, **UAT**, one sprint test, or full release testing?
- On which build, configuration, and environment?
- Covering which user groups/devices/loads?
- Which conditions lie out of scope?
- Which exceptions or risk acceptances exist?

For example, "Unit tests for the upload module finished on commit C" does not mean "the entire submission feature is ready for release." Reports must preserve this boundary.

## 5. Distinguishing Concepts Commonly Lumped Together as "Criteria"

Beyond the two main types, related concepts serve distinct roles.

| Concept | Purpose | Example |
| --- | --- | --- |
| **Acceptance criteria** | Defines conditions for a feature/story to count as meeting expectations | Valid file saved and ID returned |
| **Acceptance testing** | Testing activity assessing acceptability of the system/solution | Business rep runs submission scenarios and checks results |
| **Test completion / exit criteria** | Specifies when a test activity/cycle has sufficient conditions to conclude | High risks tested, remaining defects handled per policy |
| **Entry criteria** | Conditions needed before starting a test activity | Build deployable, environment up, data and oracles ready |
| **Definition of Done (DoD)** | Team agreement on work required for an increment/item to count as Done | Code review, tests, docs, and shared quality criteria complete |
| **Release criteria** | Conditions for making a product release decision | Test results, risks, ops, support, and release approvals |
| **Defect closure criteria** | Conditions to close a specific defect | Fix verified, related regression passes, issue status updated |

### 5.1. Acceptance Criteria Are Not Acceptance Testing

**Acceptance criteria** are **conditions**. **Acceptance testing** is the **activity executing checks** based on those conditions and related acceptance goals. Having acceptance criteria without running acceptance tests provides no execution evidence; running acceptance tests may also end in failure.

Example:

- Criterion: students cannot view another student's submission.
- Acceptance testing activity: business rep / QA uses two test accounts, invokes UI and API, verifies content is not leaked.
- Result: if another user's data still displays, acceptance testing **fails**; this is not a reason to rewrite the criterion to "viewable if ID is known."

### 5.2. Entry Criteria Differ from Exit Criteria

**Entry criteria** answer: *are conditions sufficient to begin testing?* Examples:

- Build deployed and version identified.
- Environment, access rights, and test data ready.
- Test basis and oracles approved.
- Required dependencies in proper state.

**Exit criteria** answer: *does the activity have enough results and evidence to conclude?* Examples:

- Mandatory cases ran with results.
- Remaining risks/defects assessed.
- Reports and evidence complete.

If entry criteria fail, starting may be delayed or run partially with disclosed scope limits. Do not mark all tests FAIL when the environment is unready; distinguish **BLOCKED** from product failures.

### 5.3. Definition of Done Does Not Automatically Replace Exit Criteria

DoD is typically the team's shared agreement on quality and tasks required for an increment to count as Done. It may include reviews, unit tests, integration, documentation, security, or operability.

Exit criteria are more specific to **a single testing activity**. A story might meet team DoD yet the release still requires system testing or UAT. Conversely, a test cycle can conclude and report risks while a feature still fails acceptance criteria and remains unaccepted.

### 5.4. Release Criteria Are a Broader Decision

Release decisions may consider test results, residual risk levels, support readiness, monitoring, rollback plans, business commitments, and sign-offs. Therefore:

> **Meeting test completion criteria** does not automatically mean **release is approved**.

The unit accountable for release must decide based on agreed policy and authority, never implicitly passing risk-acceptance decisions down to test executors.

## 6. Running Example: Online Assignment Submission Feature

Suppose an e-learning platform adds a PDF submission flow. The team agrees on these **illustrative** requirements:

**REQ-SUB-01:** ACTIVE students may submit valid PDF files no larger than **20 MiB (20 × 1,024 × 1,024 bytes)** while the assignment is before deadline.

**REQ-SUB-02:** The system displays status **SUBMITTED** and returns submissionId only after the submission is persisted per design.

**REQ-SUB-03:** Students can view only their own submissions; instructor roles can view submissions belonging to assigned classes.

**REQ-SUB-04:** If a client resends the same request with a valid idempotency key after losing a response, the system creates no duplicate submission.

**REQ-SUB-05:** If server recording timestamp is not later than the deadline in the defined time zone, the submission counts as on time.

These requirements are **the basis of a learning example**, not a universal contract for every system. Details such as upload error codes, sub-second rounding rules, or reusing a key with different payloads must be specified separately if in scope.

### 6.1. Feature Acceptance Criteria

| ID | Illustrative Acceptance Criterion | Suitable Evidence |
| --- | --- | --- |
| **AC-SUB-01** | ACTIVE student may submit valid PDF ≤ 20 MiB before deadline; after durable save, submissionId and SUBMITTED status exist | Response, ID, timestamp, and stored record; UI reflects status |
| **AC-SUB-02** | Never show SUBMITTED when submission is not yet saved successfully | Simulate storage error; compare response/UI against stored data |
| **AC-SUB-03** | Student A cannot read content of B's submission; instructors view only classes within permission scope | API/UI tests with two students and instructor role |
| **AC-SUB-04** | Resending same request with valid idempotency key creates no extra record | Both responses and final record count/IDs |
| **AC-SUB-05** | Submissions recorded no later than valid deadline are accepted per agreed time rules | Unit/API tests with controlled clock and server timestamp |

These are **feature criteria**, not system-test exit criteria. AC-SUB-03 states required permission behavior; it does not prescribe how many cases to run, across how many builds, or which other system-wide roles need coverage.

### 6.2. Turning Acceptance Criteria into Test Conditions and Test Cases

| AC | Test Condition | Illustrative Test Case |
| --- | --- | --- |
| AC-SUB-01 | Size, file type, permissions, save, and confirmation | TC: PDF just below/at/above 20 MiB; ACTIVE account; verify ID and record |
| AC-SUB-02 | State after save failure/timeout | TC: storage returns timeout; do not return SUBMITTED without persisted record |
| AC-SUB-03 | Owner/role authorization | TC: A accesses B's ID; instructor of another class accesses; inspect data |
| AC-SUB-04 | Retry after server saved yet response lost | TC: resend same key; check identical ID, no second record created |
| AC-SUB-05 | Deadline boundary and time zone | TC: just before, exact boundary, just after; compare server timestamp |

Each AC can spawn multiple conditions and cases. Passing a test case under one condition proves only **the executed situation** within the evidence scope; it does not mean every scenario of the AC is covered.

### 6.3. Example System Test Completion Criteria for Release R

Suppose QA plans system testing for release R. After risk assessment, the team agrees on **illustrative completion criteria**:

1. **Risk coverage:** all Critical/High test conditions in the risk register are linked to test cases and have valid results on build R; conditions for submission loss, false confirmation, unauthorized access, and duplicate retries were run.
2. **Execution:** 100% of test cases marked mandatory for release executed; BLOCKED or INCONCLUSIVE cases do not count as PASS and have written decisions on adding conditions, narrowing scope, or accepting risk by authority.
3. **Results:** zero unhandled Critical FAILs; remaining FAILs are linked to defects or identified as test/requirement issues with rationale and evidence.
4. **Defects:** zero open Critical defects; open High defects have impact analysis, workarounds if any, owners, deadlines, and exception approvals.
5. **Environment:** build, config, data, dependency versions, and execution environment recorded; runs using mocks/stubs distinguished from real-dependency runs.
6. **Evidence:** critical results have expected/actual, test run ID, requirement/AC links, logs/traces, or corresponding evidence.
7. **Risk report:** unverified High risks, device/network sample limits, and exceptions are clearly stated; authoritative stakeholders have reviewed.

The 100% figure, Critical/High labels, and defect handling above are **hypothetical conventions of the example**, not mandatory industry thresholds. Projects must define risk scales, mandatory tagging, exception approvers, and sufficient evidence.

### 6.4. Evaluating Both Criteria Side by Side

Suppose system test cycle results are:

| Item | Result | Feature Acceptance Evaluation | Test Completion Evaluation |
| --- | --- | --- | --- |
| Valid PDF saved and ID returned | PASS | AC-SUB-01 has evidence in executed cases | Partial corresponding conditions executed |
| Storage timeout yet UI says SUBMITTED | FAIL, defect logged | AC-SUB-02 **not met** | Has FAIL test; handle per defect/exit rule |
| A can read B's submission | FAIL, severe defect | AC-SUB-03 **not met** | High-priority permission risk unresolved |
| Retry same key creates no duplicate | PASS in one scenario | Evidence for specific case | Check whether all mandatory retry cases ran |
| Exact deadline boundary | PASS in unit, no API/E2E yet | Narrow logic evidence, integration unproven | Related condition still lacks planned evidence |

**Conclusion:** the feature **fails acceptance criteria** due to verified failures on AC-SUB-02 and AC-SUB-03. Simultaneously, **test completion criteria fail** if mandatory conditions on permissions, save states, and integrated deadlines lack evidence or Critical/High defects lack triage decisions. Never declare "testing complete" merely because initial cases ran if those cases fail to cover identified risks.

### 6.5. When Testing Concludes Yet the Feature Remains Unaccepted

Once the team finishes all planned test cases, fully reports failures, triages defects, assesses residual risks, and hands over results, **the system test cycle can be closed** per agreed criteria. However, if the data-leak bug persists and AC-SUB-03 fails, the feature **is not considered accepted**.

Closing a test cycle clearly reports actual status and hands off next decisions; it does not erase defects, turn FAIL into PASS, or grant release permission. A new test cycle can open after bug fixes to re-verify.

## 7. Tailoring Completion Criteria to Each Test Level and Type

Completion criteria must reflect **the activity's goal**. Do not use the exact same checklist for unit tests, performance tests, UAT, and security tests.

| Activity | Example Appropriate Completion Criteria | What Cannot Be Inferred |
| --- | --- | --- |
| **Unit / component test** | Mandatory cases for changed logic ran; results and relevant coverage logged; failed tests resolved | Does not prove integration, config, or user needs |
| **Integration / API test** | Contracts, data states, dependency failures, and boundary permissions verified within scope | Does not prove full UI flows or usability |
| **System / E2E test** | Key journeys and high-priority risks have valid results on defined build/environment | Does not prove all device, data, or load combinations |
| **Security test** | Asset/attack-path scope evaluated; findings triaged, reported, and dispositioned | Does not prove absence of vulnerabilities outside tested scope/techniques |
| **Performance test** | Load, duration, environment, and thresholds aligned; results, percentiles, and bottlenecks reported | Does not prove all load patterns or production always match lab |
| **Usability / validation** | Defined user group/context performed tasks; findings, sample limits, and goals reported | Cannot generalize to unrepresented groups |
| **UAT / acceptance test** | Business scenarios, acceptance criteria, and open issues evaluated by authoritative reps | Does not replace technical tests or release decisions |

For performance testing, completion criteria may require running representative load and recording P95/P99, error rate, and resources; yet **acceptance thresholds** must lie in agreed bases. Without agreed thresholds, teams can close an exploratory benchmark with a data report, but cannot conclude an unstated "target performance met."

## 8. Test Entry, Test Completion, and Release Decisions

### 8.1. Quality Gate Chain Example

~~~mermaid
flowchart TD
    A["Requirements and acceptance criteria aligned"] --> B["Entry criteria: build, environment, data, oracles ready"]
    B --> C["Execute tests by condition and risk"]
    C --> D["Evaluate exit / test completion criteria"]
    D --> E{"Sufficient evidence to close test cycle?"}
    E -- "Not yet" --> C
    E -- "Met or exceptions documented" --> F["Report tests, defects, and residual risks"]
    F --> G["Acceptance / release decision by authority"]
    G --> H["Post-release monitoring and feedback"]
~~~

This diagram is a reference model. Some teams run UAT in parallel with system tests; some quality gates iterate per sprint. Regardless, keep **entry conditions**, **test completion conditions**, and **acceptance/release decisions** distinct.

### 8.2. When Entry Criteria Are Not Met

Examples:

- Build fails to start.
- Test accounts lack needed permissions.
- Test database cannot seed proper fixtures.
- Requirement contract is contradictory, lacking an oracle.
- Environment cannot reach required dependencies.

In these cases, tests may be **BLOCKED** or not started. Never count unrun cases as PASS; nor blame the product without valid execution evidence. If partial testing must proceed, clearly disclose what is feasible and what is constrained.

### 8.3. Meeting Exit Criteria Does Not Mean Release Criteria Are Met

After system testing concludes, the organization may still check:

- Do remaining defects and risks lie within acceptable thresholds?
- Are support, monitoring, backup/restore, and rollback ready?
- Are there security, privacy, or compliance obligations needing separate approval?
- Have the product owner and release authority approved the release?

These may live in release criteria or separate governance. The test team provides **evidence and assessment**, without assuming risk-acceptance authority on behalf of accountable owners.

## 9. Handling Unclear, Conflicting, or Changing Criteria

### 9.1. When Acceptance Criteria Are Ambiguous

Example: "The system must handle uploads fast and reliably." Lacks thresholds for duration, load, error rate, or environment. Testers can:

1. Log the gap and ask the requirement owner.
2. Collect exploratory metrics to aid discussion, clearly labeled **exploratory**, not yet an acceptance oracle.
3. Propose criteria with thresholds, load profile, duration, and measurement method.
4. Only after alignment, turn criteria into test conditions, cases, and PASS/FAIL outcomes.

Do not invent P95 under two seconds and report FAIL when product has not approved that threshold.

### 9.2. When Acceptance Criteria Conflict

Suppose one criterion requires "store only the latest submission" while another permits "retain every submission attempt for student recovery." Two rules can conflict unless **current active submission** is distinguished from **version history**.

Explicitly document both interpretations, data consequences, and the decision question. Product/BA and stakeholders must align the rule, update the basis, and update the version. Do not pick whichever interpretation conveniently makes a test PASS.

### 9.3. When Requirements Change Mid-Cycle

If file size limit changes from 20 MiB to 25 MiB:

- Update acceptance criteria and basis version.
- Analyze affected conditions, cases, fixture data, and scripts.
- Verify new boundary values; do not merely edit numbers in assertions.
- Mark which past test runs belong to which baseline; do not rewrite history to look as if it ran against new requirements.
- Re-evaluate exit criteria: does the change introduce new risks or require re-testing scope?

### 9.4. When Exceptions to Exit Criteria Are Needed

Sometimes cases cannot run due to third-party dependencies, or defects cannot be fixed before release. An exception needs:

- Description of which criterion failed and current evidence.
- Assessment of impact, likelihood, and affected user scope.
- Mitigations, workarounds, monitoring, and remediation plan.
- Explicit approver/group, expiration, and review conditions.
- Never flip BLOCKED cases to PASS or delete defects to hit target ratios.

**Accepting risk** is an accountable decision; it does not mean the risk vanished. Where criteria involve safety, security, legal, or mandatory compliance, exception processes must follow appropriate governance rather than being bypassed via percentage math.

## 10. Measuring Test Completion: Reading Metrics Properly

Numbers help track progress, yet denominators and statuses must be clearly defined.

### 10.1. Distinguishing Execution Statuses

| Status | Meaning | Counted as PASS? |
| --- | --- | --- |
| **PASS** | Actual meets all mandatory expecteds under valid conditions | Yes |
| **FAIL** | Actual violates reliable oracle under valid conditions | No |
| **BLOCKED** | Cannot execute/conclude due to missing conditions or dependencies | No |
| **INCONCLUSIVE** | Observations exist yet oracle or evidence cannot conclude | No |
| **NOT RUN** | Not yet executed | No |
| **SKIPPED / DEFERRED** | Skipped/deferred per documented decision | No; must state reason and decision-maker |

Status names can vary by tool, yet meanings must stay consistent. **Never count BLOCKED, INCONCLUSIVE, or NOT RUN in PASS totals.**

### 10.2. Example Calculating Execution Rate and PASS Rate

Suppose release R has **100 mandatory test cases**:

- 80 PASS
- 5 FAIL
- 5 BLOCKED
- 3 INCONCLUSIVE
- 7 NOT RUN

Then:

**Execution rate** (under convention counting PASS/FAIL/BLOCKED/INCONCLUSIVE):

\[
\frac{80+5+5+3}{100} \times 100\% = 93\%
\]

**PASS rate over total mandatory cases:**

\[
\frac{80}{100} \times 100\% = 80\%
\]

**PASS rate over executed cases** under the definition above:

\[
\frac{80}{80+5+5+3} \times 100\% \approx 86{,}0\%
\]

These three numbers answer three different questions. PASS rate over executed cases **must not obscure** 7 unrun cases or 5 BLOCKED cases. If unrun cases cover high-impact permission and data-loss conditions, the release may still fail readiness despite high overall percentages.

### 10.3. Measuring Coverage by Condition and Risk

Example:

| Condition / Risk | Related Cases | Results | Assessment |
| --- | --- | --- | --- |
| AC-SUB-01: save valid PDF | TC-01, TC-02 | PASS, PASS | Evidence for selected boundaries |
| AC-SUB-02: no false confirm | TC-03 | FAIL | Acceptance criterion unsatisfied |
| AC-SUB-03: access control | TC-04, TC-05 | BLOCKED, NOT RUN | Permission risk unverified |
| AC-SUB-04: idempotent retry | TC-06 | PASS | Only under described key and response scenario |
| AC-SUB-05: deadline | TC-07, TC-08 | PASS, INCONCLUSIVE | Lacks integrated boundary evidence |

This report indicates **what to do next**. Never say "5/5 ACs have test cases" as if having test cases meant executed, and executed meant PASS.

### 10.4. Coverage Metrics Alone Do Not Decide Quality

90% code coverage, 100% requirement coverage, or 100% test execution do not independently prove zero defects remain. A test case may check a wrong oracle; a requirement may link to a weak test; a mocked test does not verify real dependencies.

Combine:

- Coverage of **requirements and conditions**.
- Coverage of **risks and boundary data**.
- Test results and **environment/oracle reliability**.
- Open defects, bug history, and incidents.
- Representativeness of validation with users/context.
- What remains untested and who accepts the risk.

## 11. Who Builds and Approves Each Type of Criterion?

Authority varies by organizational model, yet responsibilities need clarity:

| Role | Contribution to Acceptance Criteria | Contribution to Test Completion Criteria |
| --- | --- | --- |
| **Product owner / business rep** | Owns clarifying value, rules, and business acceptance | Joins scope alignment and residual risk decisions per authority |
| **Business analyst** | Analyzes requirements, exceptions, examples, and consistency | Supports condition/test traceability and requirement gaps |
| **QA / test lead** | Challenges testability, proposes examples and oracles | Proposes coverage, results, defects, environment, and closure conditions |
| **Developer / tech lead** | Evaluates feasibility, contracts, and technical constraints | Provides technical evidence, fixes defects, and assesses deployment risk |
| **UX / user researcher** | Contributes needs, usability, and experience criteria | Provides validation evidence, user sample, and sample limits |
| **Security / operations** | Supplies permission, safety, observability, and operability requirements | Confirms specialized checks, exceptions, and operational conditions |
| **Release owner / authority** | Does not arbitrarily alter approved business criteria | Decides release/risk per policy after reviewing reports |

One person may wear multiple hats in small teams. Even so, avoid situations where executors edit acceptance criteria or approve risk exceptions without corresponding authority.

## 12. Short Document Templates for Team Adoption

### 12.1. Feature Acceptance Criteria Template

~~~text
Feature ID / name:
Intended usage:
User group:
Requirement source and version:
Confirmer:

AC-01:
  Given:
  When:
  Then:
  Key data / boundaries:
  Observation points / oracle:

AC-02:
  Given:
  When:
  Then:
  Key data / boundaries:
  Observation points / oracle:

Exceptions / open questions:
Non-functional constraints:
Risk / condition links:
~~~

### 12.2. Test Cycle Completion Criteria Template

~~~text
Test cycle / scope:
Build and environment:
Start / end dates:
Test basis and risk register:

1. Coverage:
   - Mandatory Critical/High conditions:
   - In-scope requirements/devices/loads/dependencies:

2. Execution and results:
   - Total mandatory cases:
   - PASS / FAIL / BLOCKED / INCONCLUSIVE / NOT RUN:
   - Rate calculation formulas:

3. Defects:
   - Open Critical/High defects:
   - Owner, workaround, due date, approvals:

4. Environment and evidence:
   - Build/config/data/dependencies:
   - Logs, traces, test runs, and links:

5. Residual risks and exceptions:
   - Unverified items:
   - Impact and mitigations:
   - Approver:

Conclusion:
  Met / Not met / Closed with approved exceptions
Author and approver:
~~~

These are working templates, not rigid mandatory forms. What matters is **defining conditions before decisions are needed**, never altering them after seeing results just to legitimize a desired outcome.

## 13. Practice Exercise: Decisions for a Class Registration Feature

A learning platform adds a class registration feature. Hypothetical business rules:

- Each class holds at most **30 students in CONFIRMED status**.
- Eligible ACTIVE students can register when seats remain and they are not yet registered in that class.
- Once a class has 30 CONFIRMED, new requests are rejected; no waitlist in this exercise scope.
- After saving successfully, the API returns registrationId; must not return success if the record was not persisted.

The team agrees on acceptance criteria:

**AC-01:** Eligible ACTIVE student registers successfully when seats remain; CONFIRMED count increases by one and registrationId is returned.  
**AC-02:** When class reaches 30 CONFIRMED, new requests are rejected and count stays unchanged.  
**AC-03:** INACTIVE accounts cannot create registrations.  
**AC-04:** Two valid requests competing for the final seat cannot push CONFIRMED count above 30.  
**AC-05:** API does not return success when persisting the record fails.

After the system test cycle, the report shows:

- 20 mandatory test cases: 14 PASS, 2 FAIL, 2 BLOCKED, 1 INCONCLUSIVE, 1 NOT RUN.
- One FAIL relates to AC-05: API returns success even though the database has no record.
- One FAIL relates to AC-04: concurrent test created 31 CONFIRMED.
- Two BLOCKED cases relate to INACTIVE permissions because the environment could not seed accounts in that state.
- One INCONCLUSIVE case relates to persistence after timeout, because the final state source could not be queried.
- One NOT RUN case covers retrying the same request.
- Report lists no exception approver for unrun cases.

### Questions

1. Write two additional acceptance criteria that may be needed to clarify user behavior without inventing unapproved rules.
2. Calculate PASS rate over total cases and over executed cases, under the convention that PASS/FAIL/BLOCKED/INCONCLUSIVE count as executed.
3. Calculate execution rate over total cases.
4. Has the feature met acceptance criteria? Cite evidence.
5. Does the test cycle meet test completion criteria if the plan requires all mandatory cases run and zero Critical FAILs?
6. If an authorized stakeholder accepts risk for a BLOCKED case, can its status be changed to PASS? Explain.

### Guided Solution

**1. Two criteria needing clarification:** you can ask whether students can view registration status and details after creation; or whether a clear message displays when the class is full. These are **questions requiring product/business confirmation** before writing official ACs, without assuming a waitlist or specific wording.

**2. PASS rate over total:** \(14/20 \times 100\% = 70\%\). Executed cases under convention: 14 + 2 + 2 + 1 = **19**. PASS rate over executed: \(14/19 \times 100\% \approx 73{,}7\%\).

**3. Execution rate:** \(19/20 \times 100\% = 95\%\). The remaining 1 NOT RUN case has not executed. BLOCKED and INCONCLUSIVE enter the "attempted/evaluated" denominator under this convention, yet never count as PASS.

**4. Feature does not meet acceptance criteria:** AC-04 and AC-05 have verified failures under exercise assumptions; exceeding capacity and returning success without saving both violate rules. Missing results on other cases also lower confidence.

**5. Test cycle does not meet stated completion criteria:** 2 FAILs remain; 1 NOT RUN; 2 BLOCKED and 1 INCONCLUSIVE lack handling decisions. In particular, bugs in capacity invariants and data persistence are critical issues. You cannot rely on 95% executed or 70% PASS to close under the hypothetical criteria.

**6. Do not change BLOCKED to PASS:** accepting risk is a separate authorized decision that must preserve truthful evidence status. The case stays BLOCKED; the report records the approved exception, impact, mitigation, owner, and remediation deadline. That may allow a subsequent management decision per policy, yet never turns an unexecuted check into a passing check.

## 14. Common Mistakes

| Mistake | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| Using acceptance criteria as exit criteria | Describes feature behavior without stating whether testing covered/ran enough | Build test completion criteria by scope and evidence |
| Using exit criteria to declare the feature accepted | Testing can conclude while defects or failures still exist | Evaluate acceptance criteria and acceptance authority separately |
| "100% test PASS is enough to release" | Important test conditions may be missing, oracles weak, or environment unrepresentative | Combine risk coverage, defects, limits, and release criteria |
| "Having a test case for an AC means the AC is verified" | Test case may not have run or may be BLOCKED | Check test runs and evidence |
| "UAT PASS means no security testing needed" | UAT rarely covers technical risks | Keep necessary test levels/types |
| "Accepting exception means marking PASS" | Risk acceptance does not alter actuals | Preserve actual status; record exception and approver |
| "Changing requirements after testing needs no re-run" | Old oracles and cases may no longer apply | Run impact analysis and regression for changes |
| "Zero open defects means all ACs met" | Issues may remain undetected or criteria missing | Cross-check each AC against actual evidence and validation |
| "Same exit criteria for every test level" | Objectives, risks, and measures differ | Define separately for unit, integration, system, UAT, performance, security, etc. |

## 15. Checklist Before Publishing Results

### Checking Feature Acceptance Criteria

- [ ] Does each criterion tie to a user purpose or specific business rule?
- [ ] Are conditions, data, outcomes, and boundaries clear enough to verify?
- [ ] Are requirement source, version, and confirmer recorded?
- [ ] Were boundaries, negative cases, permissions, states, and dependencies considered?
- [ ] Is the oracle reliable, not derived from current product output?
- [ ] Do criteria trace to test conditions, test cases, and evidence?

### Checking Test Completion Criteria

- [ ] Are test cycle scope, build, environment, and test level clearly stated?
- [ ] Do high-priority conditions/risks have valid results?
- [ ] Are PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT RUN properly distinguished?
- [ ] Do rates have clear denominators and definitions, not counting blocked cases as PASS?
- [ ] Do open defects have impact level, owner, workaround, and decision?
- [ ] Are environment, config, data, and evidence traceable?
- [ ] Are unverified risks and exceptions disclosed with proper authority?
- [ ] Is the report sufficient for others to see why the activity concluded?

### Before Release Decisions

- [ ] Was the feature evaluated against acceptance criteria?
- [ ] Did related testing activities conclude per exit criteria?
- [ ] Were residual risks and operational readiness reviewed?
- [ ] Did authorized release/risk owners make the decision?

**Takeaway:** feature acceptance criteria describe **what the product must meet**; test completion criteria describe **what evidence the team needs to conclude testing within a defined scope**. A feature may still fail even when a test cycle concludes, and a feature may pass executed cases while the test cycle still lacks sufficient evidence. Report **product behavior, testing status, and residual risks** separately so decisions stay well-grounded.

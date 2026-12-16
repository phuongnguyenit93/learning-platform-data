# One Scenario Can Provide Evidence for Multiple Characteristics

A student logs in, opens an assignment, uploads a PDF file, and receives a submission confirmation. Within that single journey, the testing team can observe multiple aspects: does the system store the right file and status; is the response fast enough; does the operation stay safe when the network drops intermittently; can a user view someone else's submission; does the notification clearly assure the student their work was received; and does the flow work across supported browsers.

This illustrates a **test scenario providing evidence for multiple quality characteristics**. Rather than looking at a journey solely through its functional output, the team designs distinct observation points and oracles to evaluate relevant quality aspects. One execution can yield multiple kinds of evidence, yet every conclusion must still rest on appropriate criteria, measurements, and scope.

This lesson belongs to the **Test Types** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; learners design test cases, prepare data and environments, choose between manual and automated testing, log defects, and evaluate coverage by risk. This lesson focuses on designing multi-characteristic scenarios, organizing independent oracles along one journey, evaluating evidence limits, and avoiding conclusions that outstrip what was actually tested.

## Learning Objectives

After this lesson, you can:

1. Explain why one test scenario can generate evidence for multiple quality characteristics simultaneously.
2. Distinguish scenario, test case, test condition, oracle, observation, evidence, and verdict.
3. Identify quality characteristics relevant to a business journey, such as functional suitability, performance, reliability, security, interoperability, compatibility, and usability.
4. Design multiple independent oracles within a single scenario without mixing criteria or blurring conclusions.
5. Build a traceability matrix mapping characteristics, risks, test conditions, measurements, evidence, and scope.
6. Recognize when a single run provides only an initial signal versus when dedicated test suites are required for strong evidence.
7. Combine manual and automated testing across appropriate test levels and environments.
8. Report results per characteristic, stating limitations, residual risks, and next actions.

## 1. Why Can One Scenario Check Multiple Characteristics?

A user journey has more than a single outcome. When a student submits work, they must operate controls accurately, receive accurate feedback, persist data, enforce permissions, get responses within acceptable time, and keep operating safely through transient faults. Those aspects belong to different quality characteristics yet appear together in a single business activity.

For instance, the scenario "student submits assignment before deadline" can yield:

- **Functional suitability** evidence: valid file accepted, submission ID generated, and status transitions properly.
- **Performance** evidence: upload duration, processing time, and confirmation display time measured.
- **Reliability** evidence: when network responses drop, retries do not create duplicate submissions and final state stays consistent.
- **Security** evidence: other users cannot view the student's file or metadata.
- **Interoperability** evidence: API, object storage, and notification services exchange data per contracts.
- **Usability** evidence: the student understands the status and can locate the submission receipt.
- **Compatibility** evidence: the journey works across supported browsers and devices.

These characteristics are not automatically verified merely because the scenario ran to completion. The team must define upfront **what is being asked, where to measure, what is expected, and what evidence suffices**. An E2E test running in one browser provides a functional signal and one sample response time; it does not prove performance under high load, compatibility across all devices, or usability across all learner groups.

### 1.1. Benefits of Multi-Characteristic Design

Thoughtful design can:

- **Increase the value of each execution:** one journey produces data for multiple quality questions.
- **Uncover interactions between characteristics:** e.g., a security check adding latency, or a retry improving reliability yet causing duplicate records.
- **Bridge gaps between functional and non-functional teams:** teams check not only whether the API returns the right data, but also how it responds, protects, and recovers.
- **Anchor evidence to real context:** measurements sit inside real user journeys rather than isolated synthetic numbers.
- **Support risk-based prioritization:** focus on high-consequence characteristics along critical journeys.

### 1.2. Risks of Overloading Too Many Objectives

Cramming too many objectives into a single test case risks:

- Complex scenarios that are hard to reproduce and hard to diagnose on failure.
- A single setup error invalidating multiple results simultaneously.
- Conflicting oracles or unclear PASS/FAIL criteria.
- Slow, brittle, high-maintenance tests prone to flakiness.
- Single runs generating measurements with insufficient sample size to conclude.
- An overall "PASS" report masking an insufficiently tested characteristic.

Therefore, the aim is **reusing journeys and relevant evidence** while keeping each quality conclusion separate and traceable.

## 2. Key Concepts to Distinguish

### 2.1. Scenario, Test Case, and Test Condition

| Concept | Role | Example |
| --- | --- | --- |
| **Test scenario** | Describes the broad journey or situation to evaluate | Student submits a valid PDF file before the deadline |
| **Test condition** | Specific aspect or condition needing verification | File saved properly; others cannot read it; confirmation appears within time limit |
| **Test case** | Defines preconditions, data, actions, and expected results | Account A submits file F; check response, record, duration, and permissions |
| **Test procedure** | Step-by-step execution and evidence collection sequence | Seed fixture, log in, upload, wait for save, check state, and clean up |
| **Test run** | One execution of a case/procedure on a specific build and environment | Run R-104 on build 2.4.1, Browser B |

One scenario can decompose into multiple test conditions and multiple test cases. One test case can also touch multiple conditions. This forms a many-to-many relationship, requiring a traceability matrix rather than assuming a scenario has a single expected result.

### 2.2. Oracle, Observation, Evidence, and Verdict

- **Oracle:** the basis for deciding what counts as right or passing.
- **Observation:** what the team actually saw during a run.
- **Evidence:** data, logs, traces, screenshots, records, measurements, or artifacts supporting a conclusion.
- **Verdict:** the decision for a condition or criterion, such as `PASS`, `FAIL`, `BLOCKED`, or `INCONCLUSIVE`.

Example:

| Component | Submission Journey Example |
| --- | --- |
| Functional oracle | Valid submission is persisted with a submission ID |
| Observation | API returned ID S-104; database holds matching record |
| Evidence | Sanitized response, read-only DB query, request ID, and timestamp |
| Functional verdict | PASS for the submission-persistence condition |
| Performance oracle | P95 response time does not exceed agreed threshold under representative load |
| Performance observation | One request took 1.8 seconds |
| Performance evidence | Load test report with latency distribution and load config |
| Performance verdict | Inconclusive from a single request; requires adequate sample size |

Crucial point: **an observation does not automatically become sufficient evidence**. One latency measurement does not prove P95; a 200 status does not prove data persisted; a confirmation screenshot does not prove other users cannot access the file.

### 2.3. Verdicts Per Characteristic

Never collapse everything into one overall status when each characteristic carries distinct oracles and scope. A scenario might yield:

- Functional: PASS.
- Security: FAIL.
- Performance: INCONCLUSIVE due to lack of representative load.
- Usability: not evaluated due to lack of representative participants.
- Compatibility: PASS on Browser A, NOT RUN on Browser B.

The overall conclusion must reflect release readiness and risks, never hiding missing coverage behind a single PASS label.

## 3. Quality Characteristics Co-Occurring in One Journey

Product quality models evolve across standard versions and industry contexts. Always use the characteristic taxonomy agreed upon by your organization/project and reference the exact applicable version. The categories below reflect common practical viewpoints, not a rigid claim that every project uses the identical list.

### 3.1. Functional Suitability

Evaluates whether the system delivers the right functions, outputs, and accuracy required for tasks.

Submission examples:

- Accepts valid file formats and sizes.
- Enforces deadlines and submission permissions accurately.
- Creates accurate records, IDs, and statuses.
- Never confirms success before data is persisted.

Oracles typically derive from requirements, business rules, API contracts, and independent reference calculations.

### 3.2. Performance Efficiency

Evaluates response time, throughput, load capacity, and resource consumption under defined conditions.

Examples:

- Time from upload start until server confirms receipt.
- Time from server receipt until metadata and content become retrievable.
- P95/P99 latency under representative load.
- CPU, memory, storage throughput, and queue age under load.

One journey execution logs a single request time; concluding on performance requires a load model, sample size, measurement window, and suitable environment.

### 3.3. Reliability

Evaluates stable function execution over defined conditions and durations, including error handling, recovery, and state consistency.

Examples:

- Network drops after server persistence; retries do not create duplicate submissions.
- Storage times out; system does not report false success.
- Callback worker runs slow; final state still updates accurately.
- Service recovers without losing confirmed submissions.

Reliability generally demands repeated runs, controlled fault injection, or time-extended observation—never deduced from one happy-path pass.

### 3.4. Security

Evaluates protection of confidentiality, integrity, authenticity, accountability, and related policy goals.

Examples:

- Student A reads only A's submissions.
- Others cannot view files by swapping resource IDs.
- Grading actions check authorization and write audit logs.
- Expired or revoked sessions no longer permit sensitive actions.

One scenario can issue both permitted and denied requests to check multiple security rules using synthetic accounts and data in authorized environments.

### 3.5. Compatibility and Interoperability

Compatibility checks whether the system operates properly across supported environments, devices, browsers, or coexisting software. Interoperability checks whether components exchange and use data accurately per contract.

Examples:

- Submission flow works across supported browsers and versions.
- API and object storage align on metadata, checksums, and statuses.
- Notification service receives valid event schemas without unintended duplicates.

Running on one browser does not prove compatibility across the full device matrix. Calling a mocked API does not prove live integration works.

### 3.6. Usability / Interaction Capability

Evaluates whether users can understand, learn, and complete tasks effectively in the intended context.

Examples:

- Students clearly tell whether upload is in progress or finished.
- Error messages help them recover instead of blindly resubmitting.
- Receipts are easy to find and understand.
- Flows work via keyboard or assistive technologies where required.

Automation can verify element presence, states, and basic navigation; it does not prove real users comprehend the flow. Usability needs observation, representative user testing, or appropriate evaluation methods.

### 3.7. Maintainability and Modifiability

One runtime scenario rarely suffices to evaluate maintainability. Evidence usually comes from code structure, complexity, reviews, static analysis, modularity, and safe changeability.

Even so, an end-to-end change can prompt maintainability questions: does altering a submission rule force edits across too many modules? Is regression easy to run? Do traces and logs pinpoint defects? These questions need dedicated evidence from code reviews, static analysis, and change workflows.

### 3.8. Safety, Privacy, and Domain-Specific Characteristics

In certain domains, safety, privacy, accessibility, interoperability, or recoverability carry mandatory standalone criteria. Identify them from real product standards, contracts, and policies. Never bury a mandatory safety or compliance requirement inside an aggregate score.

## 4. Eight-Step Process for Designing a Multi-Characteristic Scenario

A practical design process can follow eight steps.

### Step 1 – Select a High-Value Business Journey

Pick an important journey involving multiple components or notable risks—such as logging in and viewing grades, submitting assignments, checking out, enrolling in classes, or processing refunds.

Do not force every scenario to be multi-characteristic. Choose journeys where characteristics naturally intersect and can be reasonably observed.

### Step 2 – Identify Assets, Users, and Risks

Document:

- User roles and goals.
- Data or assets requiring protection.
- Services and integration boundaries.
- Consequences of wrong behavior, slowness, loss, or unauthorized access.
- Environmental conditions that could alter outcomes.

### Step 3 – Select Relevant Characteristics

Do not mechanically check every box on a list. For each characteristic, ask:

- Does this characteristic affect the task?
- Which risk makes it important?
- Can it be observed or measured within this scenario?
- Are suitable oracles and environments available?

If a characteristic cannot be reliably measured in the same run, track it as a complementary activity or separate test suite.

### Step 4 – Write Separate Test Conditions Per Characteristic

Example:

| Characteristic | Test Condition |
| --- | --- |
| Functional | Valid file is saved and creates the right status |
| Performance | Upload processing time stays within limits under representative load |
| Reliability | Retry after lost response does not create duplicate records |
| Security | Another account cannot read the file or metadata |
| Compatibility | Journey works across supported browsers and versions |
| Usability | Students understand status and find the receipt |

### Step 5 – Define Oracles and Measurement Methods

Each condition must specify:

- Expected outcome or threshold.
- Authoritative data source.
- Measurement points and units.
- Denominators/windows for rates or percentiles.
- Rules for timeouts, inconclusive states, and exceptions.

For example, do not write "fast upload". Specify time threshold, file size, load, environment, start/end markers, and percentile if aiming for P95.

### Step 6 – Prepare Data, Environments, and Tools

Prepare accounts/roles, dummy files, deadlines, storage states, network profiles, browser matrices, tracing IDs, and cleanup scripts. Never use real data or production dependencies outside authorized bounds.

### Step 7 – Execute and Collect Evidence Per Condition

One test run can yield multiple observations. Link them to the same run ID while keeping verdicts separate. If a setup step fails, determine which conditions are impacted rather than automatically marking every characteristic FAIL.

### Step 8 – Synthesize and Identify Dedicated Follow-Up Tests

Evaluate which evidence is conclusive, which is merely an early signal, and which tests need repetition or separate environments. Spin up dedicated suites for heavy load, deep security, user-based usability, or compatibility matrices whenever a single scenario falls short.

~~~mermaid
flowchart TD
    A["Select business journey"] --> B["Identify assets and risks"]
    B --> C["Choose relevant characteristics"]
    C --> D["Write separate conditions"]
    D --> E["Define oracles and measurements"]
    E --> F["Prepare data, tools, environment"]
    F --> G["Run scenario and collect observations"]
    G --> H["Assign separate verdicts per condition"]
    H --> I["Identify coverage gaps and follow-up tests"]
~~~

## 5. Running Example: Online Assignment Submission

### 5.1. Context and Requirements

A learning platform lets students submit a PDF before a deadline. The system checks permissions, receives the file, stores content and metadata, generates a submission ID, and displays a receipt.

Suppose these business rules were agreed upon:

1. Only ACTIVE students may submit work in assigned classes.
2. Valid PDF files up to 20 MiB are accepted on or before the deadline per server timestamp.
3. `SUBMITTED` status is returned only after content and metadata are durably persisted.
4. Retrying the same submission intent with a valid idempotency key does not create a second submission.
5. Students only view and download their own submissions; assigned instructors view class submissions.
6. The UI displays status clearly and provides a retrievable receipt/code.

These are lesson assumptions. Real projects must also lock down time rounding rules, invalid file handling, slow-storage intermediate states, retention, TA permissions, and accessibility needs.

### 5.2. Primary Scenario

**SC-SUB-01 – Student submits valid PDF and confirms result**

- Actor: ACTIVE Student A assigned to the course.
- Resource: Assignment AS-10 and dummy PDF file F-01.
- Preconditions: before deadline; file ≤ 20 MiB; storage and API healthy; no existing submission for this run ID.
- Action: A logs in, opens assignment, selects F-01, and submits; system processes, persists, and responds.
- Postconditions: exactly one valid submission exists; status and receipt are consistent.

### 5.3. Mapping the Scenario to Multiple Characteristics

| Characteristic | Test Question | Observation / Evidence | Single-Run Limitation |
|---|---|---|---|
| Functional | Is the file accepted and submission created accurately? | Response, submission ID, metadata, and stored content | Verifies only this case's data/conditions |
| Performance | How long does the journey take? | Upload timestamps, server processing, confirmation | One sample cannot prove P95 or high load |
| Reliability | When responses lag or drop, does state remain consistent? | Retries, idempotency key, record counts, final state | Needs fault injection and varied recovery cases |
| Security | Can another subject read/download the file? | API requests from another principal, responses, and DB | Needs broader role, tenant, session, and resource matrix |
| Service interaction | Do storage and API exchange data cleanly? | Traces, callbacks, checksums, event schemas | Mocks do not replace real integration |
| Usability | Does the student know it succeeded and find the receipt? | Task observation, interaction errors, participant feedback | Automation cannot replace real user validation |
| Compatibility | Does the flow work on supported configs? | Same test across browser/device matrix | One browser covers only one config |
| Maintainability | Can the flow be modified and retested easily? | Code reviews, static analysis, modularity, testability | Cannot be concluded from a runtime scenario alone |

### 5.4. Separate Oracles

**Functional oracle**

- Stored file matches checksum or agreed verification method.
- Metadata binds accurate student, assignment, and server timestamp.
- Only one submission ID is created per submission intent.
- Final status equals `SUBMITTED` per contract.

**Performance oracle**

- Define start and end measurement points.
- Fix file size, network type, browser, environment, and load.
- Set latency and percentile thresholds per targets.
- Gather adequate sample size and exclude/document noise per rules.

**Reliability oracle**

- Simulate lost response after server persistence.
- Retry with identical idempotency key and payload.
- Exactly one final submission exists.
- Client queries status and receives consistent results.

**Security oracle**

- A can access A's submission.
- B cannot read A's file content or private metadata.
- Rejected requests produce zero side effects.
- Permissions enforced server-side, independent of UI buttons.

**Usability oracle**

- Participants clearly distinguish uploading, received, and failed states.
- Participants locate the receipt without unprompted help.
- Error messages guide next actions and discourage blind resubmission.

Never collapse these oracles into a single assertion checking `"page displays success"`. Evaluate them independently.

### 5.5. Organizing a Base Run and Follow-Up Runs

A functional run on a desktop browser captures response, checksum, ID, timestamp, and screenshot. Afterward:

- Rerun the journey under controlled high-latency/packet-loss network profiles to test resilience.
- Call the API with Account B to check object-level authorization.
- Repeat across supported desktop/mobile browsers in the matrix.
- Run a dedicated load generator to measure latency at target concurrency.
- Invite representative users to complete the task to evaluate usability.

This remains one **scenario family sharing a business journey**, where variants and test runs hold dedicated objectives and conditions. Teams reuse fixtures, helpers, and trace IDs while keeping environments and verdicts clearly separated.

## 6. Designing a Multi-Characteristic Traceability Matrix

A matrix shows which conditions and evidence cover each characteristic, while exposing gaps—such as characteristics listed in plans with no tests or oracles.

### 6.1. Sample Matrix

| Scenario | Characteristic | Risk / Requirement | Condition | Oracle / Measure | Evidence | Verdict |
|---|---|---|---|---|---|---|
| SC-SUB-01 | Functional | REQ-SUB-01 | Save valid PDF | ID, metadata, checksum | Response + read-only record | PASS/FAIL |
| SC-SUB-01 | Performance | NFR-SUB-02 | Confirmation latency | P95 under agreed load | Load report | PASS/FAIL/INCONCLUSIVE |
| SC-SUB-01 | Reliability | RISK-SUB-03 | Retry after lost response | Single final submission | Trace + record count | PASS/FAIL |
| SC-SUB-01 | Security | SEC-SUB-04 | Unauthorized access | Zero content leak | API response + state | PASS/FAIL |
| SC-SUB-01 | Usability | UX-SUB-05 | Status comprehension | Completion rate and notes | Session notes | PASS/FAIL/INCONCLUSIVE |
| SC-SUB-01 | Compatibility | COMP-SUB-06 | Supported browsers | Consistent behavior | Matrix report | PASS/FAIL/NOT RUN |

### 6.2. Bidirectional Traceability

Tracing forward from requirements to tests shows whether each goal has evidence. Tracing backward from findings to requirements/risks reveals what broke and which tests need updating.

Example:

~~~text
Requirement / risk
    -> Quality characteristic
        -> Test condition
            -> Scenario / test case
                -> Test procedure / fixture
                    -> Test run / observation
                        -> Evidence / verdict
                            -> Defect / decision / follow-up
~~~

If a security bug escapes to production, the team can trace back to see which policy was missing, which condition was omitted, or which test never ran. When a requirement changes, the team identifies exactly which fixtures, oracles, and test runs require updates.

### 6.3. Evaluating Coverage by Characteristic and Risk

Do not merely count scenarios. Check:

- Does every critical risk have a corresponding condition?
- Does each condition have a clear oracle and reliable evidence?
- On which builds/environments did tests run?
- Are positive/negative cases, boundaries, error states, and retries covered?
- Are any user groups, devices, or dependencies unrepresented?
- Does quantitative evidence have sufficient sample size or duration?
- Are there open findings or unhandled exceptions?

One characteristic can span multiple scenarios; one scenario can touch multiple characteristics. Coverage must reflect **evidence strength and risk**, not just ticked boxes.

## 7. When to Combine vs. When to Split?

There is no rule forcing every test to check one characteristic or forcing every test to be multi-characteristic. Decisions depend on goals, oracle independence, fault isolation, and cost.

### 7.1. Combine When

- Characteristics appear naturally along the same journey.
- Shared data and environments yield trustworthy evidence for multiple conditions.
- Observations can be separated and evaluated against independent oracles.
- Combining exposes cross-characteristic interactions, e.g., security overhead hurting latency or retries harming data integrity.
- Setup costs are high and reusing fixtures/procedures boosts efficiency without muddying conclusions.

### 7.2. Split When

- One goal requires vastly different load, duration, or sample size.
- One check risks distorting measurements or mutating data for another goal.
- Bundling makes root-cause diagnosis too difficult on failure.
- One activity demands dedicated participants or specialists, e.g., usability studies or penetration testing.
- Goals need separate environments, e.g., a performance lab vs. standard staging.
- High risks demand isolated, tightly controlled dedicated tests.

### 7.3. Example: One Run Supplies Signals, Not Substitutes for Dedicated Suites

| One E2E Scenario Can Record | Dedicated Suite Still Needed When |
|---|---|
| Response time of one journey run | P95/P99, throughput, soak, or stress metrics are needed |
| User A cannot read User B's resource in one case | Full role/tenant/object/action matrices and deep probing are needed |
| File saves properly on one configuration | Compatibility across browsers, devices, networks, and sizes is needed |
| Single retry creates no duplicate | Concurrency, retry storms, timeouts, and multi-state recovery are needed |
| Participant finishes one task | Representative usability research with valid sample and context is needed |
| API and storage interact cleanly | Contract tests, dependency faults, and version compatibility are needed |

### 7.4. Avoiding Cross-Measurement Interference

If one scenario simultaneously turns on verbose tracing, runs security scanners, injects heavy load, and measures latency, tool overhead skews results. If security checks trigger floods of 403 errors during a load test, error rates and resource metrics get distorted.

Solutions:

- Separate performance measurement runs from heavy instrumentation runs if needed.
- Document observability settings and known overhead.
- Use isolated namespaces and fixtures.
- Order runs cleanly or isolate parallel streams.
- Never compare numbers across differing environments without accounting for differences.
- Repeat key measurements and analyze variance.

## 8. Combining Manual and Automated Testing

A multi-characteristic scenario need not be 100% automated. Choose execution methods according to evidence type.

| Activity | Automated Fits Best When | Manual Fits Best When |
|---|---|---|
| Functional | Stable rules, clear expected results, frequent runs | Exploring new behaviors or ambiguous requirements |
| Performance | Generating load, timing, repeatable metric collection | Judging perceived speed and real-world usage feel |
| Reliability | Simulating timeouts, retries, faults, and state checks | Investigating complex failures, judging workarounds |
| Security | API regression, role matrices, scanners, policy checks | Threat modeling, logic review, and deep manual probing |
| Compatibility | Running browser/device matrices via automation | Inspecting rendering, touch feel, and subtle quirks |
| Usability | Accessibility smoke checks, states, basic navigation | User observation, interviews, and usability studies |
| Service interaction | Contract / integration tests | Reviewing agreements and debugging cross-system errors |

Automation brings speed, repeatability, and CI integration—yet scripts can assert wrong oracles, go flaky, or miss human behavior. Manual testing brings flexibility and rich context—yet requires clear notes, skilled testers, and reproducibility.

An effective strategy automates stable, repeatable conditions with crisp oracles, while reserving manual/validation testing for exploration, judgment, and human observation.

## 9. Relationship to Test Levels

A quality characteristic often needs evidence across multiple test levels. Multi-characteristic scenarios act as the connecting thread, while specialized tests supply depth at each level.

| Level | Example Contribution to Submission Scenario |
|---|---|
| **Unit** | Verify deadline rules, file limits, and idempotency logic in isolation |
| **Component** | Verify Submission Service handles state transitions and storage adapter errors |
| **Integration** | Verify API, database, object storage, and callbacks coordinate properly |
| **System / E2E** | Verify complete journey from login to receipt |
| **Acceptance / validation** | Verify students and instructors complete real tasks in context of use |

Do not try to verify everything at the E2E level alone. For example:

- Authorization logic belongs at unit/component and API security levels; E2E confirms the overall flow.
- Performance needs load/performance tests in proper environments, not one browser test.
- Maintainability needs reviews and static analysis, never deduced from one runtime flow.
- Usability needs representative users and real tasks, not text assertions.

## 10. Evaluating Evidence Strength

A sound conclusion states how strong the evidence is and where its limits lie.

### 10.1. Factors Affecting Strength

1. **Relevance:** does the metric genuinely represent the characteristic under review?
2. **Independence:** was the oracle derived independently of the implementation output?
3. **Representativeness:** do data, load, devices, users, and environments match scope?
4. **Repeatability:** are results reproducible, and is variance understood?
5. **Integrity:** is evidence linked accurately to build, config, run ID, and timestamps?
6. **Coverage:** which critical conditions remain untested?
7. **Authenticity:** is the evidence source trustworthy and unaltered?

### 10.2. Signals, Evidence, and Conclusions

| Level | Example | Proper Phrasing |
|---|---|---|
| Initial signal | One request completed in 1.8 seconds | "This single run recorded 1.8 seconds in the stated configuration." |
| Controlled evidence | 1,000 runs under a defined load model with latency distribution | "Under this load and environment, P95 measured X using the documented method." |
| Scoped conclusion | All test plan thresholds and conditions met on stated build/environment | "Performance met criteria within the scope of this test plan." |
| Overreach claim | "The system is always fast under all conditions." | Cannot be inferred from any finite test plan |

### 10.3. Oracles Must Be Independent

If expected totals are computed by the exact same pricing function the product uses, tests repeat the same defect in both actual and expected values. If permissions are checked using the same buggy helper, tests falsely pass.

Build oracles from authoritative sources:

- Approved business rules.
- Independent calculations.
- Authoritative records.
- API contracts.
- Quality targets / SLOs.
- Defined study criteria and observation rubrics.

An oracle need not always be numeric. For usability, it can be task completion rules, assistance limits, or observable behavior criteria.

## 11. Reporting Multi-Characteristic Results

Reports must tell readers which scenarios ran, which characteristics were assessed, what evidence supports them, and what remains unclear.

### 11.1. Suggested Report Structure

~~~text
Scenario ID / Name:
Business objective:
Build / commit:
Environment / configuration:
Test data / fixtures:
Device / browser / load:
Timestamp / executor:

Characteristic 1:
  Risk / requirement:
  Test condition:
  Oracle / threshold:
  Observation:
  Evidence reference:
  Verdict:
  Limitation:

Characteristic 2:
  Risk / requirement:
  Test condition:
  Oracle / threshold:
  Observation:
  Evidence reference:
  Verdict:
  Limitation:

Related defects / incidents:
Not run / blocked conditions:
Residual risks:
Decision / approver:
Next actions / owner / due date:
~~~

### 11.2. Short Report Example

Suppose a run on build `R-12` produced:

| Characteristic | Result | Evidence | Limitations |
|---|---|---|---|
| Functional | PASS | Submission ID returned, checksum matches, status SUBMITTED | Single PDF file and single account only |
| Performance | INCONCLUSIVE | Single upload took 2.1 seconds | Lacks representative load and P95 sample size |
| Reliability | PASS for one retry case | Identical key produced one record | Concurrent multi-client contention untested |
| Security | FAIL | Account B read Account A's metadata | File content exposure unchecked; scope investigation needed |
| Usability | NOT RUN | No user participants | Dedicated usability session required |
| Compatibility | PASS on Browser X | Automated run on logged browser version | Browser Y and mobile untested |

The overall outcome is not PASS because of the failing security finding. The report must detail affected data scope, containment steps, and policy-driven decisions. Performance and usability also lack sufficient evidence despite functional success.

### 11.3. Never Arbitrarily Average Characteristic Scores

Do not average functional, security, performance, and usability scores to claim "90% quality". A severe data leak cannot be offset by pretty UI or low latency. If an organization uses scoring models, it must define weights, mandatory gates, failure rules, and approvers. Mandatory requirements typically require hard release gates of their own.

## 12. Common Design Mistakes and Fixes

| Design Mistake | Consequence | Fix |
|---|---|---|
| One generic expected result per scenario | Unclear which characteristics actually passed | Separate conditions and oracles per characteristic |
| Treating any observation as sufficient evidence | Conclusions exceed actual proof | Assess sample size, environment, representativeness, and source |
| Using one run to conclude performance | Lacks latency distribution and representative load | Use dedicated load tests and measurement protocols |
| Checking only UI for security | APIs may still permit unauthorized actions | Test backend enforcement and persisted data states |
| Using mocks for all interoperability checks | Misses real contract drift | Combine contract and live integration tests |
| Folding usability into UI automation | Fails to test whether real users understand | Conduct validation with representative users |
| Running too many goals simultaneously | Hard to isolate faults; noisy metrics | Split runs or isolate phases per objective |
| Omitting environment/version metadata | Cannot reproduce or compare runs | Attach full metadata to every test run |
| Using one account for all roles | Fails to verify permission boundaries | Seed distinct fixtures per principal and resource |
| Marking whole scenario PASS when one condition skipped | Masks coverage gaps | Track separate verdicts; summarize by gate and risk |
| Optimizing raw test case count | More cases without stronger evidence | Evaluate condition and risk coverage |
| Failing to update tests after incidents | Old defects recur | Trace findings back to requirements, tests, and monitoring |

## 13. Practice Exercise: Class Enrollment Journey

A learning platform lets students enroll in a class. Hypothetical rules:

- ACTIVE authorized students may enroll in classes with open seats.
- A class allows at most 30 `CONFIRMED` students.
- On successful enrollment, the system generates a `registration ID` and displays confirmation.
- Two concurrent requests must never push `CONFIRMED` count past 30.
- Students view only their own enrollments.
- Assigned instructors view their assigned class roster.

The team wants to use the scenario "student enrolls in open class" to gather evidence across multiple characteristics.

### Questions

1. Pick at least five relevant quality characteristics and explain why.
2. Write a separate test condition for each characteristic.
3. Define oracles and evidence for functional, reliability, security, and performance conditions.
4. Does one run where a student receives a `registration ID` in 0.4 seconds prove performance and concurrency? Why?
5. Propose one test variant for last-seat contention and one variant for enrollment read permissions.
6. Write a brief conclusion clearly separating passing coverage from insufficient evidence.

### Suggested Solutions

**1. Relevant characteristics:**

- Functional: enrolls in right class, creates accurate ID and status.
- Performance: response latency and status-update speed.
- Reliability: concurrent last-seat requests never exceed capacity; retries avoid duplicate enrollments if idempotent.
- Security: students see only their own enrollments; instructors see only assigned classes.
- Interoperability: enrollment API, class management service, and database keep state consistent.
- Usability: students understand whether enrollment succeeded or failed.

**2. Example test conditions:**

| Characteristic | Condition |
|---|---|
| Functional | ACTIVE student enrolling in open class receives one registration |
| Performance | Response time stays within target threshold under representative load |
| Reliability | Two concurrent last-seat requests never push CONFIRMED past 30 |
| Security | Student B cannot read Student A's private enrollment |
| Interoperability | Registration service and class service synchronize state cleanly |
| Usability | Student clearly perceives outcome and finds enrollment details |

**3. Oracles / evidence:**

- Functional: before/after `CONFIRMED` count, `registration ID`, database record, and status.
- Reliability: fire two concurrent requests when one seat remains; assert at most one succeeds and final count ≤ 30.
- Security: A reads A's enrollment (allowed); B reads A's enrollment (denied); zero state changes and zero leaked payload.
- Performance: measure from request send to defined response/completion milestone; requires adequate samples, concurrency, and environment.

**4. Insufficient:** 0.4 seconds is a single-run observation. It reveals nothing about P95/P99, throughput, saturation, or concurrent seat-race behavior. Dedicated load and concurrency tests are needed.

**5. Variants:**

- Last-seat contention: seed class with 29 `CONFIRMED`; two test accounts submit concurrently; confirm only one registration succeeds and final count equals 30.
- Read permissions: A creates an enrollment; B uses B's session to call the API for A's `registration ID`; confirm zero data returned and zero side effects.

**6. Sample conclusion:**

> "On build B-12, basic enrollment functionality PASSED with an open-class fixture, producing an accurate registration ID. Last-seat contention has not yet executed, so concurrency reliability remains unassessed; performance has only one 0.4-second sample, insufficient for P95 conclusions; cross-account authorization checks FAILED because B received A's enrollment metadata. Resolve the authorization defect and rerun the permission matrix before considering release."

## 14. Multi-Characteristic Scenario Checklist

### Objectives and Risks

- [ ] Scenario anchored to a clear business journey or objective?
- [ ] Assets, actors, resources, dependencies, and risks identified?
- [ ] Characteristics chosen for real relevance rather than filling a list?
- [ ] Mandatory characteristics given dedicated release gates?

### Conditions and Oracles

- [ ] Each characteristic has its own test condition?
- [ ] Expected outcomes, thresholds, units, and oracle sources clear?
- [ ] Oracles independent of the logic under test?
- [ ] Observations, evidence, and verdicts clearly separated?
- [ ] Rules defined for `BLOCKED`, `INCONCLUSIVE`, and `NOT RUN`?

### Data, Tools, and Environment

- [ ] Fixtures cover roles, states, boundaries, and required data?
- [ ] Environment/device/load representative of target goals?
- [ ] Tooling avoids overhead or side effects distorting measurements?
- [ ] Run ID, build, config, timestamps, and cleanup in place?
- [ ] Sensitive data protected and test scope authorized?

### Execution and Conclusions

- [ ] Evidence archived and linked to exact conditions?
- [ ] Verdicts evaluated separately per characteristic?
- [ ] Single runs not over-interpreted beyond sample size/scope?
- [ ] Coverage gaps and limitations explicitly documented?
- [ ] Dedicated tests added for performance, security, compatibility, or usability when needed?
- [ ] Defects and residual risks assigned owners and next actions?

**Takeaways:** one scenario can supply evidence for multiple quality characteristics because a single journey spans multiple requirements and risks. To reach trustworthy conclusions, **separate conditions, oracles, observations, and verdicts per characteristic**, maintain traceability to builds/environments, and judge evidence strength honestly. Reusing journeys saves effort; it never turns one execution into comprehensive proof. When a characteristic needs dedicated load, samples, participants, or environments, add specialized tests and disclose limits openly before making decisions.

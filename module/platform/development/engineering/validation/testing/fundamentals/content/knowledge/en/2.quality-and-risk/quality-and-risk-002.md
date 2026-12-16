# Functional Correctness and Non-Functional Quality Characteristics

Software can execute business logic accurately yet still disappoint users: pages respond too slowly, data gets leaked, the service drops frequently, or the interface cannot be operated via keyboard. Conversely, an application with a polished UI and fast load times still fails quality standards if it computes wrong results or permits operations that violate business rules.

Therefore, quality testing must examine both **functional correctness** and **non-functional quality characteristics**. These two groups complement each other and jointly determine whether a product meets needs in its actual context of use.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing fundamentals: distinguishing error, defect, and failure; understanding verification and validation; selecting test levels, types, and techniques; designing test cases; preparing data and environments; choosing between manual and automated testing; reporting defects; and assessing risk-based coverage. Within this lesson, those concepts are applied to analyze and verify both functional and non-functional quality.

After this lesson, learners can:

- Distinguish functional requirements from non-functional quality requirements and write verifiable acceptance criteria.
- Explain the relationship between human mistakes (error), product flaws (defect), and observed incorrect behavior (failure).
- Distinguish verification from validation and choose appropriate verification approaches.
- Identify common quality characteristics and translate them into test scenarios and metrics.
- Design test cases, prepare data and environments, and select testing methods aligned with risk.
- Record results and defects with sufficient evidence, then evaluate coverage against requirements and risks.

## 1. What Does Software Quality Include?

Software quality is the degree to which a product satisfies stated requirements and the reasonable needs of stakeholders in a specific context of use. Quality does not equate merely to a program running without crashing, zero reported bugs, or having a large number of test cases.

When analyzing requirements, ask two questions:

1. **What must the software do?** This is the functional requirements group: behaviors, business rules, inputs, and outputs.
2. **How well and under what conditions must the software perform?** This is the non-functional quality requirements group: speed, reliability, safety, security, compatibility, usability, and other quality constraints.

Example for a course enrollment feature:

| Requirement Group | Example | Testing Question |
| --- | --- | --- |
| Functional | Eligible students can enroll when seats remain. | When conditions are met, does the system record the enrollment accurately? |
| Functional | A student cannot enroll in the same course twice. | Does resending the request create a duplicate record? |
| Performance | Under expected load, 95% of enrollment requests complete within 2 seconds. | Does p95 latency meet the threshold under representative load? |
| Security | Students can only view enrollment records belonging to their own account. | Can another account read records by altering the ID? |
| Reliability | When two users apply for the last seat simultaneously, the system does not overbook capacity. | Are concurrent requests processed consistently? |
| Usability | Users can complete enrollment and clearly understand why an action fails. | Can users find the primary action and understand error messages? |

A single business flow can simultaneously be subject to multiple quality requirements. For example, course enrollment must follow business rules, respond quickly enough, protect personal data, and behave consistently under concurrent usage.

### 1.1. Functional Requirements

Functional requirements describe services, actions, or rules the system must provide. They typically answer:

- Who is permitted to perform which action?
- What preconditions must hold beforehand?
- What data is received, validated, stored, or returned?
- Which business rules must be applied?
- How does system state change upon success or failure?
- Which exception cases must be handled?

Example: "When a student has completed prerequisites and seats remain in the course, the system allows enrollment. If either condition is unmet, the system rejects it and displays the reason." This statement can be broken down into conditions, actions, outcomes, and rejection cases to build test cases.

Evaluating functional suitability typically examines three facets:

- **Functional completeness:** Have all required functions been provided?
- **Functional correctness:** Are functional outputs accurate with respect to rules and data?
- **Functional appropriateness:** Does the function help users accomplish their intended work goal?

An "Enroll" button may work and save data, yet if users cannot tell whether a course has prerequisites, the functional flow may still be unsuitable for the usage goal.

### 1.2. Non-Functional Quality Requirements

Non-functional quality requirements describe the quality level, operating conditions, or limits a product must meet. Statements like "the system must be fast," "the UI must be user-friendly," or "the app must be secure" are too vague to test. They must be converted into observable and measurable criteria.

Example:

- Not verifiable: "The course catalog page must be fast."
- Verifiable: "With 500 concurrent user sessions in the agreed test environment, 95% of course catalog load requests complete within 2 seconds; server error rate is below 1%."

When writing quality requirements, specify at least: **measurement target**, **measurement conditions**, **metric**, **acceptance threshold**, and **evidence collection method**. Without these elements, development and testing teams easily interpret "fast," "stable," or "easy to use" differently.

## 2. Functional Correctness: From Requirements to Evidence

Functional correctness is the degree to which functional behavior and results match defined requirements, business rules, and data. Testers need a reliable **test basis**, such as specifications, user stories, acceptance criteria, business regulations, or API contracts.

To test a function, identify:

1. Initial conditions and actor permissions.
2. Valid, invalid, and boundary input data.
3. Business rules to apply.
4. Expected results: response, persisted data, state changes, and side effects.
5. Observed results and evidence to compare against expected results.

For example, for the rule "cannot enroll if the course is full," checking only the UI notification is insufficient. Check the stored enrollment status, remaining seat count, and behavior when multiple near-simultaneous requests arrive. If the UI reports failure while the database still creates an enrollment, the function is incorrect.

Expected results must be determined before executing tests. The source used to determine expected results is called a **test oracle**. An oracle may be business rules, independent calculations, approved reference data, API contracts, or results confirmed by a domain expert. Do not use the output of the system under test itself as the sole standard to conclude it is correct.

Functional correctness does not prove overall quality. An API may return correct data yet take 20 seconds to respond; a feature may calculate accurately yet leak data to unauthorized users. Thus, each critical flow must be evaluated against both business outcomes and relevant quality requirements.

## 3. Distinguishing Error, Defect, and Failure

These three terms describe distinct links in how an issue arises and gets discovered.

| Term | Meaning in Testing | Example |
| --- | --- | --- |
| **Error** | An incorrect human action or decision during analysis, design, coding, configuration, or operation. | A developer misunderstands the "seats remaining" condition and writes the wrong comparison. |
| **Defect** | A flaw in a work product such as requirements, design, source code, data, or configuration. | Code uses `capacity > enrolled` when the rule requires checking that remaining seats equal 0. |
| **Failure** | Observable behavior or outcome when the system fails to perform a required function under specific conditions. | A student still manages to enroll when the course is already full. |

Common relationship:

```mermaid
flowchart LR
    E[Error: human makes a mistake] --> D[Defect: flaw in the work product]
    D --> C[Triggering condition]
    C --> F[Failure: incorrect behavior observed]
```

Not every error produces a defect in the final product; reviews can catch and fix mistakes before release. Not every defect causes a failure on every run: it may manifest only under specific data, state, load, or configuration conditions. A failure may also stem from multiple combined factors, such as a code defect combined with an unsuitable environment configuration.

In everyday conversation, "error" is sometimes used to mean a runtime error message. When analyzing quality, explicitly clarify whether you mean a human mistake, a product defect, or an observed failure to avoid confusion.

When a failure is observed, testers should capture reproduction conditions and evidence, then help the team trace the underlying defect. A failure report describes what was observed; concluding root cause requires investigation evidence.

## 4. Verification and Validation

**Verification** and **validation** both build confidence in the product, yet answer two different questions:

- **Verification – Are we building the product right according to the specification?** This checks whether work products comply with defined requirements, designs, standards, or contracts.
- **Validation – Are we building the right product that users need?** This evaluates whether the product solves the problem and fits its actual usage context.

| Aspect | Verification | Validation |
| --- | --- | --- |
| Focus | Conformance to specifications and agreed criteria. | Degree to which user needs, goals, and expectations are met. |
| Question | "Does it match the requirements?" | "Do the requirements and product solve the right problem?" |
| How It Is Done | Requirements reviews, design checks, static code analysis, spec-based testing. | Acceptance testing, user trials, evaluating business workflows in real or suitably simulated contexts. |
| Example | Verify the system rejects enrollment when prerequisites are missing per the spec. | Observe academic staff and students using the enrollment workflow to confirm it supports real tasks. |

Verification can take place before running code via reviews, walkthroughs, inspections, or static analysis. Validation typically involves evaluating the product or prototype in usage context, though it can begin early with prototypes and user feedback. Dynamic testing contributes evidence to both.

A product can pass verification yet fail validation if the team accurately implemented a misunderstood requirement. Conversely, positive user feedback in a usability session does not replace thorough verification of committed rules, access controls, and limits. Both activities must be combined.

## 5. Non-Functional Quality Characteristics

The characteristics below are common groups used when analyzing product quality. Naming and grouping may vary by standard, standard version, or domain. On a project, align on a quality model and terminology with the team; most importantly, requirements must be measurable or observable.

| Characteristic | Questions to Answer | Testing Examples |
| --- | --- | --- |
| **Performance efficiency** | How fast does the system respond and how much resources does it consume at expected load? | Measure p50/p95/p99 latency, throughput, error rate, CPU, memory, and ramp-up behavior. |
| **Reliability** | Does the system stay available, handle errors, and recover properly? | Stability testing, disconnects, restarts, data recovery, and behavior when dependencies fail. |
| **Security** | Are data and functions protected against unauthorized access or modification? | Check authentication, authorization, session management, input controls, data protection, and logging. |
| **Usability and accessibility** | Can users learn, understand, and complete tasks with required interaction modes? | Task trials, keyboard navigation, screen reader labels, message clarity, and recovery from user mistakes. |
| **Compatibility** | Does the product work properly across browsers, devices, OSes, or integrated systems? | Browser/device matrix testing, integration APIs, data formats, and coexistence. |
| **Maintainability and testability** | Can the team understand, modify, analyze, and test the product with reasonable effort? | Structural reviews, complexity checks where useful, component isolation, logs, and test suite stability. |
| **Portability and deployability** | Can the product be installed, configured, or moved to supported environments? | Clean install tests, upgrades, rollbacks, config migration, and environment dependency checks. |
| **Safety** | Does the system prevent or mitigate harm to people, property, or the environment? | Safety limits, hazardous failure scenarios, stop mechanisms, and behavior when safety components or sensors fail. |

Not every product prioritizes all characteristics equally. A course management system may prioritize personal data security, enrollment consistency, and usability. Medical or industrial device control systems require far stricter safety analysis. Priorities must reflect users, business domain, failure consequences, and product commitments.

### 5.1. Turning Characteristics into Testable Criteria

A characteristic can only be evaluated consistently when the team defines how to measure it. Use the template:

> When **[actor/event]** occurs under **[conditions and load]**, the system must **[expected response]** with **[metric/threshold]**.

Examples:

- Performance: When 500 concurrent users load the course catalog during peak hours, p95 response time does not exceed 2 seconds and server error rate is below 1%.
- Reliability: When the email service is temporarily unavailable, valid enrollments are still saved once; notifications are queued for retry without creating duplicate enrollment records.
- Security: When student A alters the enrollment ID in a request to access student B's data, the system denies access and discloses none of B's data.
- Usability: New users from the target group can complete enrollment in a usability session meeting agreed completion rates and error-count thresholds.
- Compatibility: Primary login and enrollment flows work across the browser versions and screen sizes listed in the support matrix.

These thresholds are examples only. Projects must agree on thresholds based on usage data, infrastructure capacity, user needs, legal constraints, and service commitments. Do not pick an arbitrary number and treat it as a universal benchmark.

### 5.2. Balancing Between Characteristics

Characteristics can support or conflict with one another. Encryption and permission checks increase security at the cost of processing overhead; caching improves performance yet risks serving stale data; logging aids investigation yet overly verbose logs can leak sensitive data. Optimizing a single metric in isolation can degrade overall quality.

When conflicts arise, the team should:

1. Identify business goals and risks requiring control.
2. Specify affected characteristics and acceptable limits.
3. Measure on representative scenarios rather than guessing.
4. Record decisions, assumptions, and trade-offs so they can be re-evaluated when conditions change.

## 6. Choosing Test Levels and Types

Quality characteristics must be verified at appropriate levels. Four common levels are:

| Level | Scope | Course Enrollment Example |
| --- | --- | --- |
| **Unit / component** | A function or small component, often isolated with mocks or stubs when appropriate. | Test prerequisite checking logic and remaining-seat calculation. |
| **Integration** | Communication and coordination between components or systems. | Verify enrollment service, database, payment service, and notification queue interact properly. |
| **System** | Behavior of the complete system in a controlled environment. | Test end-to-end enrollment flow, performance, authorization, and recovery when a dependency fails. |
| **Acceptance** | Conformance to acceptance criteria and business needs of users or accepting parties. | Academic staff confirm class setup, enrollment, withdrawal, and roster views fit real workflows. |

Not every characteristic is tested solely at system level. Authorization checks can begin at unit and integration levels; query performance can be tested early at component level; usability requires user observation at workflow or product level. Choose levels based on where risks arise and where reliable evidence can be collected.

**Test types** are a different classification dimension from test levels:

- **Functional testing:** verifies behaviors and business rules.
- **Non-functional testing:** evaluates performance, load, endurance, reliability, security, usability, compatibility, and related attributes.
- **Structural testing:** uses knowledge of internal structure such as branches, conditions, paths, or data flows to design tests.
- **Change-related testing:** confirmation testing (retesting) to verify a fixed bug and regression testing to catch unintended side effects on previously working areas.
- **Static testing:** evaluates requirements, design, source code, or documentation without executing software, e.g., reviews and static analysis.
- **Dynamic testing:** executes software with defined data and conditions to observe outputs.

Black-box testing focuses on inputs, outputs, and observable behavior; white-box testing uses knowledge of internal structure; gray-box combines both. These are test design approaches, not test levels. A black-box test case can run at system level, while white-box branch testing often fits component level.

## 7. Designing Test Cases for Functionality and Quality

Test cases must link back to the test basis and quality objectives. A clear test case typically includes:

| Component | Content to Record |
| --- | --- |
| ID and title | Unique identifier, short objective description. |
| Reference | Related requirement, risk, acceptance criterion, or defect. |
| Preconditions | Required system state, user permissions, configuration, and data. |
| Test data | Inputs, accounts, states, and boundary values. |
| Steps | Ordered actions clear enough for another person to execute. |
| Expected result | Response, state, data, metric, or limit to meet. |
| Actual result | What was observed during execution. |
| Evidence and status | Logs, screenshots, traces, measurements; Pass, Fail, Blocked, or status per team convention. |

Useful test design techniques:

**Equivalence partitioning:** divides inputs into groups expected to be handled identically, then selects representatives. For remaining seats, partitions might be negative numbers or malformed input, zero, and positive numbers.

**Boundary value analysis:** tests around boundaries because mistakes often occur in comparisons and limits. If a course allows enrollment only while seats remain, test 1 seat left, 0 seats left, and concurrent requests competing for the last seat.

**Decision table:** enumerates combinations of conditions and actions. For course enrollment, two conditions might be "prerequisites met" and "seats available"; the table ensures coverage of all allow/reject combinations.

| Prerequisites Met? | Seats Available? | Expected Result |
| --- | --- | --- |
| Yes | Yes | Allow enrollment if all other conditions are valid. |
| Yes | No | Reject because course is full. |
| No | Yes | Reject because prerequisites are unmet. |
| No | No | Reject; message must reflect agreed precedence rule. |

**State transition testing:** identifies valid states, events, and allowed transitions. For example, enrollment may transition from `PENDING` to `CONFIRMED` or `REJECTED`; it must not move from `REJECTED` to `CONFIRMED` without a valid re-creation action.

**Pairwise / combinatorial testing:** reduces combinations when many parameters exist such as browser, role, course type, and account state. This does not replace testing high-risk combinations or rules requiring specific tuples.

**Exploratory testing:** testers simultaneously learn the system, design, and execute tests guided by a session charter. Useful for spotting usability issues, unexpected flows, and unstated assumptions. Record objectives, data, notable actions, and findings so others can trace them.

There is no need to write a separate test case for every sentence in requirements. Select techniques suited to data structures, rules, states, and failure impact; then ensure every key requirement has corresponding test evidence.

## 8. Preparing Test Data and Environments

Test results are trustworthy only when execution conditions are controlled and reproducible. Before execution, verify:

- **Version:** build, commit, or application version under test; API and dependency versions.
- **Configuration:** environment variables, feature flags, access permissions, resource limits, and service settings.
- **Infrastructure and dependencies:** databases, caches, queues, external services, network, and required certificates.
- **Devices and platforms:** OS, browser, screen sizes, screen readers, or specialized devices when in scope.
- **Observability:** logs, metrics, traces, system clocks, and access to evidence.
- **Reproducibility:** state initialization, data cleanup, and environment reset procedures after runs.

Test data should include valid, invalid, boundary, high-volume, special states, and high-risk combinations. For enrollment, prepare accounts meeting prerequisites, missing prerequisites, already enrolled, locked accounts, courses with one seat left, full courses, and concurrent sessions.

Prefer synthetic data or properly anonymized and authorized data. Never put real passwords, tokens, real personal data, or production secrets into test reports or logs. If production data copies are required, follow organizational approval, data minimization, and environment protection policies.

For performance tests, specify data size, load model, warm-up period, measurement duration, concurrent users, and hardware specs. For security testing, define scope and authorization. For reliability testing, define simulated fault events and recovery criteria. Missing these details makes measurements impossible to compare or reproduce.

## 9. Choosing Manual vs. Automated Testing

Both manual and automated testing play vital roles. Choose based on goals, risk, repetition frequency, and feature stability.

| Execution Mode | Best Suited When | Points to Watch |
| --- | --- | --- |
| **Manual** | Observing user experience, evaluating copy/content, exploring new behavior, or checking low-frequency scenarios. | Results can depend on the executor; document steps, data, and evidence for reproducibility. |
| **Automated** | Frequent regression runs, verifying API contracts, data checks, or scripted load measurements. | Requires maintaining data, environments, oracles, and test suites; unstable tests cause false alarms. |

Selection principles:

1. Automate repetitive checks with clear expected results and long-term maintenance value.
2. Keep exploratory testing and UX evaluations human-led when contextual judgment is required.
3. Place checks at the right layer: logic near unit level, contracts/integration at service level, user journeys at system or acceptance level.
4. Measure costs of authoring, running, fixing, and triaging tests; automation is counterproductive if maintenance exceeds bug-detection value.
5. Treat automation tools as evidence-gathering mechanisms. A green automated run does not prove requirements are complete or oracles are right.

Example: duplicate-enrollment rule checks belong in automated regression. Assessing whether rejection messages are clear to new students requires user testing. Testing 500 concurrent sessions requires load generators and controlled telemetry.

## 10. Logging and Handling Defects

When a test case yields an unexpected result, first verify the test basis, data, environment, and execution steps. If evidence confirms the product fails to meet requirements, file a clear defect report.

A good report typically contains:

- **Title:** concise, stating the incorrect behavior and key conditions.
- **Environment and version:** build, platform, configuration, browser, or device involved.
- **Preconditions and data:** account, state, and inputs needed to reproduce; mask sensitive info.
- **Steps to reproduce:** sequential, specific, omitting no critical step.
- **Expected and actual results:** describe the observable discrepancy.
- **Evidence:** screenshots, video, logs, scrubbed requests/responses, traces, or metrics.
- **Frequency and impact scope:** always happens, intermittent, platform-specific, or load-dependent.
- **Links:** related test case, requirement, risk, or report.

Distinguish **severity** and **priority**:

- Severity describes the seriousness of impact. For instance, personal data exposure can be high severity even if triggered only under rare conditions.
- Priority describes urgency to fix given schedule and resources. A minor UI glitch blocking an upcoming registration event might get high priority at that moment.

Do not derive priority from severity alone; consider impact, likelihood, number of affected users, release timing, and mitigations. Triage is not about blaming individuals—the goal is to describe the problem, understand causes, and reduce recurrence risk.

After a defect is fixed, run confirmation testing to verify the exact issue is resolved. Follow up with regression testing in potentially impacted areas, especially related business flows, integrations, and quality characteristics.

## 11. Evaluating Risk-Based Coverage

You cannot test every input, state, device, and load condition. Coverage must be evaluated based on what matters, failure consequences, and collected evidence.

A simple ranking approach is estimating:

\[
\text{Risk} = \text{Likelihood} \times \text{Impact}
\]

This is a prioritization aid, not an exact measurement. Some risk management methods also consider detectability, exposure, or other factors. Agree on scales and interpretations within the project.

| Scenario | Likelihood | Impact | Testing Priority Direction |
| --- | --- | --- | --- |
| Overbooking seats under concurrency | Likely during peak hours | High: wrong data and harms student fairness | Concurrency testing, consistency, recovery, and post-transaction data checks. |
| Student views another student's profile | Possible via auth flaw or ID tampering | Very high: personal data exposure | API and UI permission testing, horizontal access control tests, and log audits. |
| Slightly misaligned icon on a rarely used page | Possible | Low if it does not block tasks | Check per support scope and impact; prioritize after critical flows. |

To evaluate coverage, combine at least three viewpoints:

- **Requirement coverage:** Does each important requirement or acceptance criterion have test cases and results? Which lack evidence?
- **Risk coverage:** Have high-risk scenarios been tested under representative conditions? Were boundaries, dependency faults, load, and recovery checked where needed?
- **Structural coverage:** Where appropriate, does statement, branch, or condition coverage reveal unexecuted code? This metric helps spot gaps but does not prove correct behavior.

For instance, 90% statement coverage does not mean 90% of requirements were tested. A test may execute many lines without checking outcomes; a critical security requirement might lack tests despite high code coverage. Conversely, rarely executed fallback branches can carry severe consequences when triggered.

A simple traceability matrix helps expose gaps:

| Requirement or Risk | Test Case | Level / Type | Priority | Evidence / Status |
| --- | --- | --- | --- | --- |
| No enrollment when full | TC-ENR-BOUNDARY | System / functional | High | Run results and data state |
| No overbooking under concurrent requests | TC-ENR-CONCURRENCY | Integration, system / functional and reliability | Very high | Transaction logs, load metrics, post-run data |
| Cannot read others' profiles | TC-SEC-ACCESS | API, system / security | Very high | Scrubbed request/response and audit logs |
| Meet response time target | TC-PERF-COURSE-LIST | System / performance | High | p95, throughput, and error rate report |

Report coverage with denominators, scope, conditions, and limitations. For example: "12/15 high-priority requirements have executed test cases on build X in environment Y; 3 requirements still lack evidence." This is far more useful than an unexplained percentage.

## 12. End-to-End Example: Testing Course Enrollment

Suppose the system has the following requirements:

- Students meeting prerequisites can enroll when seats remain.
- The system rejects duplicate enrollments and displays reasons when ineligible.
- Recorded enrollments never exceed capacity, even under concurrent requests.
- Only the account owner or authorized roles can view enrollment details.
- Under agreed load, p95 enrollment latency stays within the performance threshold.

A test design workflow may proceed as follows:

1. **Clarify test basis:** confirm definitions of "prerequisites met," capacity calculation, concurrency handling rules, access roles, and target load with business/engineering.
2. **Classify requirements:** eligibility and deduplication rules are functional; response time is performance; data viewing rights are security; capacity enforcement is functional with reliability and consistency aspects.
3. **Assess risks:** data leaks and overbooking carry high impact and get priority. Identify triggers such as ID tampering or multiple users competing for the last seat.
4. **Design test cases:** use decision tables for prerequisites/capacity, boundary values for the last seat, concurrency tests for transactions, and authorization tests for access rights.
5. **Prepare data and environment:** create role-based accounts, courses at various capacity states, pre-existing enrollments, and an environment with verified configs and observability tools.
6. **Choose execution mode:** automate stable rules and regression; use load generators for performance/concurrency; run exploratory testing to catch UX and message issues.
7. **Collect evidence:** save expected/actual outcomes, data states, logs, traces, metrics, and run configs.
8. **Report and track:** file defects for reproducible failures, classify severity/priority, verify fixes, and run targeted regression.
9. **Evaluate coverage:** cross-check requirements and risks against executed tests; list untested areas, environment limits, and residual risks before making release recommendations.

This example shows a feature cannot be assessed by a single "enrollment succeeds" test. Rejection cases, boundary data, concurrent interactions, access rights, performance, and recovery must all be verified proportionally to risk.

## 13. Common Pitfalls

- **Testing only happy paths:** ignoring boundary inputs, error states, access control, and non-functional requirements.
- **Vague quality requirements:** using "fast," "stable," or "easy to use" without defining conditions and measurable thresholds.
- **Equating verification with validation:** matching the specification does not guarantee solving real-world needs.
- **Assuming every defect causes immediate failure:** defects may trigger only under specific conditions.
- **Relying solely on UI tests:** many rules, integration flaws, and security issues require API, component, or data-level checks.
- **Automating everything:** hard-to-maintain tests or unclear oracles create high cost with little value.
- **Using code coverage as the sole quality metric:** executed code does not mean results were verified.
- **Filing defects without reproduction details:** omitting build version, data, and environment hinders verification and investigation.

## 14. Practice Checklist

Before concluding a feature meets quality standards, check:

- [ ] Functional requirements and business rules are clear with verifiable expected outcomes.
- [ ] Quality requirements include measurement conditions, metrics, and appropriate acceptance thresholds.
- [ ] Potential errors/defects leading to failures and their triggers have been analyzed.
- [ ] Verification and validation activities suited to the product stage have been conducted.
- [ ] Test levels, types, and techniques were chosen based on risk.
- [ ] Test cases have clear preconditions, data, steps, and oracles.
- [ ] Environment, version, configuration, and data are describable and reproducible.
- [ ] Manual vs. automated testing choices are weighed for value.
- [ ] Failures are logged with expected/actual outcomes and necessary evidence.
- [ ] Requirement and risk coverage are reported alongside scope, limitations, and missing evidence.

## Conclusion

Functional correctness confirms the software performs committed behaviors and rules accurately. Non-functional quality characteristics show how fast, reliable, secure, usable, and compatible those behaviors are in real-world contexts. For reliable assessment, convert requirements into verifiable criteria, understand the error–defect–failure chain, combine verification with validation, design test cases with clear oracles, and prioritize testing by risk. Good quality reporting always includes evidence, tested scope, and remaining risks.

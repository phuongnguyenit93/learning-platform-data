# Planning by Objectives, Scope, and Resources

> **Learning Objectives:** After this lesson, learners can (1) translate product goals and risks into clear test objectives; (2) define test scope, out-of-scope items, and assumptions; (3) select suitable test levels, test types, and approaches; (4) estimate work, time, and realistic capacity; (5) plan for staffing, environments, data, tools, and dependencies; (6) define milestones, entry/exit criteria, and reporting mechanisms; and (7) update the plan when risks, requirements, or resources change.

This lesson belongs to the **Testing Process** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing fundamentals from distinguishing *error – defect – failure* and *verification – validation*, through test levels and types, to test case design, data/environment preparation, choosing manual vs. automated testing, defect logging, and risk-based coverage evaluation. This lesson focuses on the question: **How do we organize testing activities to produce sufficient evidence for quality decisions within time, staffing, and budget constraints?**

## 1. What Is a Test Plan For?

A team is preparing to release a new payment feature. The PO wants to launch in three weeks; developers are finishing integration; QA has two people; the partner's sandbox only operates during certain hours; test data lacks refund scenarios; operations needs time to verify alerts and rollback.

If the team only writes "QA tests all features before release day," there is no actionable plan. It remains unclear:

- Which objectives need proof and which risks must not be missed?
- Which components/journeys are in scope?
- Do we need testing at unit, integration, system, acceptance, or performance/security levels?
- Who is responsible for testing, reviewing results, preparing data, and managing environments?
- Which work must wait on partners, developers, or operations?
- How much time goes to test design, test execution, defect investigation, regression, and retesting?
- When is the team allowed to finish, and who makes the release decision?

A **test plan** describes the objectives, scope, approach, resources, schedule, responsibilities, risks, conditions, and reporting mechanisms for a specific testing effort. A plan helps the team coordinate, forecast constraints, and make evidence-based adjustments.

A plan is not a promise that every bug will be found or every test will pass. It is a **commitment to planned activities and expected evidence** within a scope, with explicit assumptions and limitations.

### 1.1. A Plan Is Not a List of Test Cases

| Document / Concept | Question Answered | Example |
|---|---|---|
| **Test strategy** | What overarching principles and approaches apply across projects/components? | Prioritize automation at unit/API levels; test high risks in integration; UAT confirmed by business. |
| **Test plan** | What are the objectives, scope, resources, schedule, and criteria for a specific test effort? | Test plan for payment release 2.5 over three weeks. |
| **Test condition / scenario** | What condition/behavior needs verification? | Payment retry after timeout does not create duplicate transactions. |
| **Test case** | What are the specific data, preconditions, steps, and expected results? | Resend the same request with the same idempotency key and check charge count. |
| **Test procedure / script** | In what sequence are the test steps executed? | Script sets up sandbox, sends request, reads status, and collects logs. |
| **Test report / summary** | What was done, what were the results, and what risks remain? | 82/90 tests pass; 2 fail; 3 blocked; 3 not run; one high risk remains. |

A good plan can link to test cases, scripts, and bug trackers; it does not need to copy all their details into one long document. **The level of detail must match the scale, risk, and coordination needs.**

### 1.2. Who Uses the Plan?

- **PO / customer / business:** knows which objectives are verified, what remains untested, and acceptance conditions.
- **QA / test lead:** organizes scope, techniques, priorities, estimates, and reporting.
- **Developer / architect:** knows what environments, integration contracts, builds, and debugging support to prepare.
- **Operations / SRE / DevOps:** plans environments, monitoring, recovery drills, and deployment.
- **Project manager / release owner:** coordinates dependencies, milestones, and decisions when changes occur.
- **Security / compliance / partners:** knows which specialized activities and approvals require their participation.

In small teams, one person may wear multiple hats. Even so, define who executes, who holds final accountability, and who has authority to accept risks.

## 2. Start from Objectives, Not Test Counts

Test objectives must connect to product outcomes or decisions the team needs to make.

Example of a vague objective:

> "Test the payment feature thoroughly."

Can be turned into:

> "Before expanding the release of version 2.5, provide evidence that core payment and refund journeys meet business rules; the same payment intent does not create two successful charges; timeouts are handled with reconcilable states; transaction access permissions follow policy; and operations can detect, handle, and recover from identified incidents."

The second objective shows **what must be proven** and helps select appropriate activities.

### 2.1. Distinguishing Product Objectives and Test Objectives

| Product / Business Objective | Corresponding Test Objective |
|---|---|
| Customers pay for orders successfully without duplicate charges. | Verify happy paths, retries, timeouts, concurrent requests, and reconciliation. |
| Customers clearly understand transaction status. | Evaluate notifications, intermediate states, and lookup usability with representative users. |
| Transaction data is protected. | Test authorization, returned payloads, auditing, and unauthorized access flows. |
| Service handles projected load. | Measure performance under defined load; check thresholds and degradation points. |
| Operations team can respond to incidents. | Rehearse alerts, runbooks, rollback, recovery, and reconciliation. |

Test objectives should not simply say "achieve 90% coverage" or "zero bugs." Those numbers alone do not show which needs the product satisfies or what level of risk remains.

### 2.2. Using SMART Objectives Pragmatically

Objectives can be expressed as specific, measurable, achievable, relevant, and time-bound. Example:

- **Specific:** verify payment retries and timeouts.
- **Measurable:** all critical test conditions in the payment matrix have results and evidence; no unresolved severe defects violate release criteria.
- **Achievable:** sandbox, test data, developer support, and sufficient time are available.
- **Relevant:** tied to duplicate-charge and unclear-status risks.
- **Time-bound:** completed before the agreed release decision milestone.

SMART is a guideline for clear phrasing, not a formula replacing risk assessment. A measurable objective that measures the wrong thing is still a poor objective.

### 2.3. Identify the Decision Questions

Before planning activities, ask:

1. What decision does the team need to make at the end of testing: accept a feature, approve deployment, or evaluate a specific risk?
2. Who uses the results?
3. If evidence falls short, does the team have options to fix, reduce scope, delay, or accept risk?
4. Which conditions are mandatory under contracts, policies, safety, security, or regulations?
5. What cannot be tested in this cycle and must be stated explicitly?

When the final decision is clear, the plan avoids collecting metrics that do not drive action.

## 3. Defining Scope: What to Test, What Not to Test, and Why

**Test scope** is the boundary of work products, features, journeys, quality attributes, and conditions tested in a given effort.

### 3.1. In-Scope and Out-of-Scope

Example for a payment release:

| In-Scope | Out-of-Scope for This Cycle |
|---|---|
| Creating payment requests for valid orders. | Unrelated UI design changes on the catalog page. |
| Success, failure, timeout, and retry states. | End-to-end testing of the third-party shipping provider's entire system. |
| Reconciling sandbox transactions and order statuses. | Independent audit of the entire enterprise infrastructure. |
| Access permissions for viewing transactions across relevant roles. | Testing browsers past end-of-support. |
| Regression testing of affected order flows. | Load testing far beyond agreed operational targets if no suitable environment exists. |

Marking something out-of-scope does not mean the risk vanishes. State the **reason**, **assumptions**, **impact**, and **alternative handling** if out-of-scope items still affect the decision.

### 3.2. Scope Across Functional and Non-Functional Dimensions

- **Functional:** main flows, exceptions, states, business rules, permissions.
- **Performance:** concurrent load, response time, throughput, resource usage.
- **Reliability:** timeouts, retries, disconnections, recovery, consistency.
- **Security / privacy:** authorization, sensitive data, auditing, input handling.
- **Usability and accessibility:** task completion, messaging, keyboard navigation, screen readers when within supported scope.
- **Compatibility:** supported browsers, devices, API versions, operating systems.
- **Operability:** observability, alerting, deployment, rollback, backup/restore when needed.

Not every feature needs every test type at equal depth. Objectives and risks determine scope.

### 3.3. Risk-Based Scoping

A simple prioritization formula:

\[
\text{Risk priority} \approx \text{Likelihood} \times \text{Impact}
\]

This is a qualitative scale when scored; it is not an exact probability. Factor in mandatory obligations, detectability, recoverability, uncertainty, and the breadth of affected users.

| Risk | Likelihood (1–3) | Impact (1–3) | Raw Score | Planned Action |
|---|---:|---:|---:|---|
| Payment retry creates duplicate charges | 2 | 3 | 6 | Integration, concurrency, reconciliation, and regression testing. |
| Unauthorized user views transactions | 1 | 3 | 3 | Mandatory security control per policy despite lower raw score. |
| Layout misalignment on secondary device | 2 | 1 | 2 | Check on supported devices and handle based on impact. |
| Timeout lacks lookup status | 2 | 3 | 6 | Dependency error testing, UX, and support workflow checks. |

**Do not rank risks solely by past defect counts.** New, low-likelihood, high-impact risks may still require priority controls.

### 3.4. Objective – Risk – Test Traceability Matrix

| Objective | Risk | Test Condition | Evidence |
|---|---|---|---|
| No duplicate charges | Retrying same intent creates second transaction | Resend same request after timeout | Sandbox transaction count, order status, trace |
| Clear status | Customer mistakes timeout for definite failure | Lost response while server processing continues | UI result, user observation, state |
| Protect transactions | Privilege escalation to view another's order | User A's token queries Order B | Response, returned data, audit |
| Recoverable | Dependent service stops mid-processing | Controlled fault injection | Metrics, alerts, runbook, recovery state |

This matrix verifies that every activity has a purpose and every critical risk has expected evidence.

## 4. Choosing Approaches and Test Levels

A plan must describe **how** the team will generate evidence, not merely list features.

### 4.1. Selecting Test Levels

| Level | Purpose | Payment Example |
|---|---|---|
| **Unit test** | Fast, isolated checks of small logic. | Amount calculation, state transition rule checks. |
| **Component test** | Check one component with controlled dependencies. | Payment adapter with contract-aligned mocks. |
| **Integration test** | Check interactions across services and systems. | Order service, database, and payment sandbox. |
| **System / E2E test** | Check end-to-end journeys across the system. | Customer places order, pays, and receives confirmation. |
| **Acceptance / UAT** | Confirm the product meets business needs and rules. | Business verifies payment states, refunds, and reconciliation. |

Lower-level tests generally give fast feedback and isolate root causes well; higher-level tests demonstrate more real interactions but are slower and more environment-dependent. Plans must balance levels rather than defaulting everything to UI E2E tests.

### 4.2. Selecting Test Types by Risk

- **Functional:** rules, main flows, exceptions.
- **Regression:** existing behavior impacted by new changes.
- **Exploratory:** uncovering unanticipated behavior, UI issues, and edge scenarios.
- **Performance / load / stress:** performance under expected load or controlled threshold-exceeding conditions.
- **Security:** authorization, data protection, abuse cases, and controls.
- **Reliability / recovery:** disconnections, timeouts, retries, restarts, rollbacks.
- **Compatibility / accessibility / usability:** defined device matrices, environments, and user groups.
- **Acceptance:** business outcomes in realistic contexts.

A plan must explain **why** specific test types, scope, and depths are chosen—not just list test types.

### 4.3. Manual or Automated?

| Criterion | Automation Fits When | Manual / Exploratory Fits When |
|---|---|---|
| Repeatability | Tests run frequently with stable inputs and expected results. | Exploration direction needs adaptation based on observation. |
| Oracle | Results can be asserted cleanly automatically. | Evaluating UX, wording, and clarity requires human judgment. |
| Data / environment | Setup/reset can be isolated and reproduced. | Real environments or complex interactions require direct observation. |
| Lifecycle cost | Re-run benefits exceed creation and maintenance costs. | Automation is brittle or maintenance cost exceeds value. |
| Risk | Critical regressions need fast, frequent signals. | Novel, unexpected scenarios, exploratory, and usability checks. |

A plan can combine approaches: automated unit/API regression; manual exploratory and UAT; specialized tools and expert review for security/performance.

**Do not set a 100% automation goal just for a pretty number.** Automating tests with wrong oracles or flaky behavior erodes team trust, increases triage time, and masks real defects.

## 5. Estimating Workload

Test estimation forecasts the resources needed to design, prepare, execute, analyze, report, and close in-scope activities.

### 5.1. Break Down Work Before Estimating

A pragmatic Work Breakdown Structure (WBS) can be used:

1. Read requirements, identify risks, and clarify oracles.
2. Build a scope/test condition matrix.
3. Design and review test cases.
4. Prepare environments, permissions, data, and sandboxes.
5. Build or update test automation.
6. Run unit/integration/system/acceptance tests.
7. Triage defects, reproduce, and coordinate fixes.
8. Retest, run regression, and verify fixes.
9. Consolidate evidence, report, and hold decision meetings.
10. Clean up data, hand over, and archive records.

Estimating only "running 100 test cases takes two days" risks forgetting design, setup, debugging, retesting, and reporting.

### 5.2. Common Estimation Techniques

**Expert judgment:** people who have done similar work evaluate complexity, dependencies, and historical data. Record assumptions and confidence levels.

**Analogous estimation:** use a prior project/cycle with similar characteristics, adjusting for current scope and conditions.

**Bottom-up estimation:** break down activities, estimate each piece, and sum them up. Works well when scope is clear enough.

**Three-point estimation:**

- \(O\): optimistic — favorable conditions.
- \(M\): most likely — realistic expectation.
- \(P\): pessimistic — unfavorable conditions.

A simple PERT-style formula:

\[
E=\frac{O+4M+P}{6}
\]

For example, designing and running integration tests with \(O=2\) days, \(M=3\) days, \(P=6\) days:

\[
E=\frac{2+4(3)+6}{6}=\frac{20}{6}\approx3.33\text{ days}
\]

This number is an **expected estimate based on assumptions**, not a hard schedule commitment. Note factors that could trigger the pessimistic scenario, such as an unstable sandbox or missing data.

### 5.3. Estimating by Work Type

| Work Item | Factors That Change the Estimate |
|---|---|
| Requirement analysis | Clarity, number of stakeholders, edge cases, constant churn. |
| Test design | Number of conditions, risks, data, combinations, and required reviews. |
| Environment setup | Number of systems, permissions, configs, sandboxes, dependencies. |
| Data preparation | Data relationships, special states, reset capability, security. |
| Automation | Existing framework, locator/API stability, setup, CI, and maintenance. |
| Execution | Test count, run duration, parallelism, devices, stability. |
| Triage / fix / retest | Expected failure rate, reproduction difficulty, dependent teams. |
| Reporting / decision | Required evidence rigor, stakeholders, and approval process. |

### 5.4. Distinguishing Effort and Elapsed Time

- **Effort:** total labor time required, e.g., 12 person-hours.
- **Elapsed time:** calendar time from start to finish, e.g., 3 days.
- **Capacity:** actual time the team can allocate to the work within a given period.

An activity requiring 24 hours of effort will not necessarily finish in one day with three people. There may be sequential tasks, environment wait times, partner dependencies, or a specialist available only a few hours. **Never divide total effort by headcount to assume a calendar schedule** unless work is completely parallelizable.

## 6. Calculating Realistic Resource Capacity

Resources are not just tester headcount. The plan must check who has the skills, time, permissions, and tools to complete the work.

### 6.1. Calculating Capacity

Suppose a QA engineer works 8 hours a day. In one week:

- 40 nominal work hours.
- 5 hours for meetings and coordination.
- 4 hours supporting other tasks.
- 3 hours reserved for known operational tasks/interruptions.

Capacity available for the plan:

\[
40-5-4-3=28\text{ hours/week}
\]

With two QAs on similar schedules, expected capacity is 56 hours/week. This is only an illustrative calculation; account for holidays, specialized skills, overlapping availability, and dependencies.

**Do not plan 100% of each person's calendar.** Without buffer, a single severe bug or environment outage will slip the entire schedule.

### 6.2. Roles and Skills

| Role / Skill | Responsibility in the Plan | Risk If Missing |
|---|---|---|
| QA / test lead | Scope, priorities, coordination, reporting | No unified picture of progress and risk. |
| Functional tester | Test cases, exploratory testing, triage | Missed business behaviors and edge cases. |
| Automation engineer | Framework, CI, regression | Slow or unstable automated tests. |
| Developer | Unit/integration tests, debugging, bug fixes | QA has to guess technical root causes. |
| BA / PO | Rules, oracles, acceptance criteria | Ambiguous or uncontrolled changes to expected results. |
| DevOps / SRE | Environments, logs, monitoring, rollback | Inability to verify operational readiness. |
| Security / performance specialist | Specialized testing | High-expertise risks remain under-evaluated. |
| Users / UAT representative | Validation, experience, real business context | Product matches code spec but fails user needs. |

One person may cover multiple roles, but real time must be allocated. A plan cannot simply state "developers support as needed" without a minimum capacity commitment during the test phase.

### 6.3. Dependencies on People and Scarce Capabilities

If only one person knows how to configure the sandbox or run security tests, that is a **single point of failure** for the test schedule. You should:

- Document primary owners and backups if available.
- Prepare documentation/runbooks.
- Book sandbox and device slots early.
- Confirm partner support windows.
- Prioritize high-dependency activities before dependencies become bottlenecks.

## 7. Planning Environments, Data, and Tools

### 7.1. Environments

A test environment must be described well enough so others understand the conditions under which results hold:

- Application, API, database schema, and dependency versions.
- Configuration, feature flags, region, locale, and timezone.
- Connections to mocks, sandboxes, or live systems.
- Resources, load limits, and access permissions.
- Logs, metrics, traces, and evidence collection mechanisms.
- Reset, backup, rollback, and cleanup procedures.

Do not use performance results from a small machine to conclude production handles high load. Do not use a sandbox whose behavior differs from the real contract without explicitly noting the limitations.

### 7.2. Data

The data plan should answer:

1. Which states and types of data are needed?
2. Who creates, validates, and refreshes the data?
3. Can data be reused across tests?
4. Can tests run in parallel without colliding?
5. Does the data contain personal/sensitive information?
6. How are data cleanup and side-effect checks handled after testing?

Prefer synthetic or appropriately sanitized data. Payment transactions, emails/SMS, and actions with external effects require sandboxes or test sinks.

### 7.3. Tools

Tools may include:

- Test management systems or tracking boards.
- Bug trackers linked to commits/builds.
- CI pipelines and test reports.
- Browser/device farms or physical devices.
- API clients, mock servers, contract testing tools.
- Load/security testing tools.
- Log/metric/trace dashboards.
- Repositories for storing evidence and reports.

Not every project needs to buy new tools. Identify **which tools already exist, access permissions, costs, operators, and integration capabilities** before putting them into the plan.

## 8. Scheduling and Sequencing Dependencies

A test schedule should reflect dependency order and decision milestones, not just divide days evenly across groups.

### 8.1. Reference Work Sequence

~~~mermaid
flowchart TD
  A["Objectives, scope, risks"] --> B["Acceptance criteria and test design"]
  B --> C["Environments, data, sandbox"]
  C --> D["Build and smoke test"]
  D --> E["Unit / integration / contract"]
  E --> F["System / E2E / exploratory"]
  F --> G["UAT and operational checks"]
  G --> H["Triage, fix, retest, regression"]
  H --> I["Reporting and release decision"]
~~~

Some activities can run in parallel:

- QA reviews requirements while developers prepare unit tests.
- DevOps prepares environments while BA confirms data and rules.
- Automation engineers update regression suites while testers design exploratory charters.

However, some work must be sequential: you cannot test an undeployed build; you cannot conclude UAT if acceptance criteria are not agreed; you cannot verify callbacks if sandbox permissions are not granted.

### 8.2. Key Milestones

| Milestone | Condition to Proceed |
|---|---|
| **Scope / criteria agreed** | Objectives, scope, risks, and critical expected results are agreed upon. |
| **Environment ready** | Build, data, permissions, dependencies, and observability are sufficient for testing. |
| **Smoke passed** | System starts up and basic flows are stable enough for deeper testing. |
| **Test execution complete** | In-scope tests executed or marked with reasons for non-execution. |
| **Defect triage complete** | Defects categorized, prioritized, and assigned owners. |
| **Retest / regression complete** | Fixes verified; related flows re-checked. |
| **UAT / operational readiness** | Business/users and operations have evidence matching defined criteria. |
| **Release decision** | Report, residual risks, and decision-maker are finalized. |

### 8.3. Buffer and Critical Path

**Critical path** is the sequence of dependent tasks that determines the earliest possible completion time. For example, waiting for a partner to provision a sandbox, then running integration tests, then running UAT may lie on the critical path.

**Buffer** absorbs reasonable variance: hard-to-reproduce defects, delayed builds, environment outages, reruns. Buffer is not "spare time to cram in more scope"; when used, record the reason and impact.

### 8.4. Three-Week Schedule Example

| Week | Key Activities | Expected Outputs | Dependencies |
|---|---|---|---|
| **Week 1** | Finalize objectives/scope; review requirements; design tests; prepare data and sandbox; early unit/contract tests. | Test basis, risk matrix, core test cases, ready environment. | PO/BA, developers, partner. |
| **Week 2** | Integration, API, retry/timeout, security, and exploratory testing; daily triage. | Integration evidence; updated defect and risk lists. | Stable build, sandbox, logs. |
| **Week 3** | System/E2E, regression, UAT, operational readiness, fix/retest, reporting, and decision. | Criteria-aligned results; open issue list; release recommendation. | Fixes, representative users, operations. |

This schedule illustrates structure. If the partner only opens the sandbox in Week 3 or UAT uncovers major defects, the team must adjust milestones and scope; do not assume a three-week schedule fits every project.

## 9. Entry Criteria and Exit Criteria

**Entry criteria** define when an activity can start with acceptable evidence quality. **Exit criteria** define when an activity can stop or produce a recommendation.

### 9.1. Example Entry Criteria

Before payment integration testing:

- Correct build version deployed to the test environment.
- Contracts/APIs and critical acceptance criteria approved.
- Sandbox, accounts, permissions, and test data operational.
- Database schema/migrations at the right version.
- Required logs/traces available for traceability.
- Basic unit/smoke tests pass agreed thresholds.
- Dependencies have clear availability schedules and support contacts.

If conditions are missing, status may be **Blocked**; do not report a product failure when the behavior could not actually be tested.

### 9.2. Example Exit Criteria

Before a release decision:

- Risk-critical test conditions have results or documented exceptions.
- No open high-severity defects lack an authorized mitigation/acceptance decision.
- Fixes have been retested and regressed across affected areas.
- UAT meets agreed business criteria or has clear decisions on unmet parts.
- Mandatory security/operational checks have evidence.
- Environments, data, monitoring, rollback, and support are ready as required.
- Report states executed, not-run, and blocked tests, limitations, and residual risks.

Do not mechanically set exit criteria to "100% tests pass" when unrelated, flaky, or blocked tests exist. However, never use exceptions to hide failing critical tests. Every exception requires a reason, impact, owner, and approval authority.

### 9.3. Do Not Equate Exit Criteria with Release Approval

QA can conclude "in-scope testing activities are complete, with two noted risks." That is a test report. The **release decision** belongs to an organizationally authorized role, which also weighs business, legal, operational, and security constraints.

## 10. Defect Management in the Plan

The plan must describe how discrepancies found during testing are handled:

1. Log defects with reproduction steps, inputs, expected/actual results, build, environment, and evidence.
2. Categorize origin: product, test code, data, environment, unclear requirement.
3. Assess severity, priority, reproducibility, and impact scope.
4. Assign an owner and resolution target.
5. When fixed, retest the defect and run regression on related areas.
6. Update risks, schedule, scope, and exit criteria if necessary.

### 10.1. Severity and Priority

- **Severity:** how serious the impact is when the failure occurs.
- **Priority:** how urgently it must be fixed relative to time, release, dependencies, and risk.
- A high-severity defect often gets high priority; however, priority also depends on likelihood, affected user count, and workarounds.
- Do not let the discoverer decide priority alone; triage needs appropriate business and technical perspectives.

### 10.2. Planning Time for Triage and Bug Fixes

If the schedule only allocates time for writing and running tests, defects will pile up at the end of the cycle. Allocate time for:

- Short, regular triage meetings.
- Developer investigation and fixes.
- QA retesting fixes.
- Regression testing for side effects.
- Reopening if a fix fails.
- Updating reports and decisions.

An initial **effort ratio assumption** can be set and tuned with historical data. For example, if the team budgets 40 hours for test execution, it might reserve 12–20 hours for triage/retest/regression depending on product stability. This is only an **illustrative planning range**, not a universal ratio.

## 11. Meaningful Progress Tracking and Reporting

A good report helps readers know **what was tested, what remains untested, why, and what the risks are**.

### 11.1. Test Statuses

Teams may use:

- **Pass:** actual matches expected under defined conditions.
- **Fail:** actual differs from expected; needs an issue/triage.
- **Blocked:** cannot execute or conclude due to dependencies/setup/environment.
- **Not run:** not yet executed.
- **Inconclusive:** executed, but evidence/oracle is insufficient to conclude.
- **Skipped / Not applicable:** intentionally not run per documented scope/conditions.

Statuses must have consistent definitions. Never flip a failing test to skipped merely to boost pass rates.

### 11.2. Progress Metrics

| Metric | Use | Caveat |
|---|---|---|
| Tests executed / planned | Track execution progress | Does not show whether critical tests ran. |
| Pass / fail / blocked / not run | Show clear status breakdown | High pass rate may hide skipped risky tests. |
| Risk coverage | Critical risks with passing tests/evidence | Requires transparent weights and calculation rules. |
| Defects by severity and area | Identify hotspots and impact | Deduplicate and separate test/env issues. |
| Triage and fix turnaround | Reflect responsiveness | Depends on complexity and team workflow. |
| Flaky test rate | Track automation reliability | Don't assume all flakiness is a test bug; could be a product race condition. |
| Environment availability | Measure usable test time | Must state measurement method and dependencies. |

### 11.3. Risk Coverage Example

Suppose the team identifies four risks with priority weights:

| Risk | Weight | Has Passing Test / Evidence? |
|---|---:|---|
| Duplicate charge on retry | 40 | Yes |
| Unclear status on timeout | 30 | Yes |
| Unauthorized transaction view | 20 | Not yet |
| Wrong email recipient | 10 | Yes |

An illustrative calculation:

\[
\text{Risk coverage}
=\frac{\text{Total weight of risks with passing evidence}}{\text{Total weight of in-scope risks}}\times100\%
\]

\[
=\frac{40+30+10}{100}\times100\%=80\%
\]

80% does not mean "80% quality" or "safe to release." Unauthorized transaction viewing has weight 20, yet it may be a mandatory security control; it must be addressed per policy regardless of the overall percentage. Never let aggregate weights mask non-negotiable conditions.

### 11.4. Short Report Structure

A test summary might include:

~~~text
Build / environment: 2.5.0-rc1 / Staging sandbox
Objective: verify payment, retry, timeout, and access permissions
Scope: AC-01..AC-08; out-of-scope items explicitly listed
Results: 86 tests run; 78 pass; 3 fail; 2 blocked; 3 inconclusive
Critical risks: 4/5 have passing evidence; transaction access control remains blocked
Defects: 1 High, 2 Medium; owners and statuses linked
Limitations: partner sandbox does not support one rare callback scenario
Recommendation: do not expand release until access control verification passes
Report author: QA Lead
Release decision: Release Owner per authority
~~~

Figures are examples. A real report must link to traceable test runs, bug reports, and evidence.

## 12. Managing Plan Changes

A plan is a living document. When requirements, builds, risks, or resources change, assess impact rather than blindly sticking to the old schedule.

### 12.1. Triggers for Updating the Plan

- Added or changed acceptance criteria.
- Architecture/API/database or dependency changes.
- Delayed builds or unavailable environments.
- Partner sandboxes or test devices becoming unavailable.
- Severe defects exposing a new risk area.
- Key testers or specialists absent.
- Release scope or launch date changes.
- Telemetry showing new failures or larger-than-expected impact.

### 12.2. Change Assessment Workflow

1. Log the change request and reason.
2. Identify affected test conditions, risks, documents, and components.
3. Estimate additional effort, time, capacity, and dependencies.
4. Propose options: add resources, adjust schedule, narrow scope under control, split release, or accept risk.
5. Escalate the decision to the authorized stakeholder.
6. Version the plan, inform stakeholders, and document untested areas.

Never silently delete tests or downgrade risk priorities to hold a schedule. If scope is cut, the report must explicitly list excluded items and their impact on the decision.

### 12.3. Example: Discovering a New Risk Mid-Cycle

In Week 2, a tester discovers that retrying after a timeout can create two transactions. This is a high-impact risk not in the original plan.

The team can:

- Pause unstarted low-risk tests.
- Add integration and concurrency tests.
- Request developer support for investigation and fixes.
- Add regression time for related payment flows.
- Revisit UAT/release milestones.
- Inform the PO/release owner about evidence and residual risks.

This is an evidence-based adjustment. A good plan helps the team adapt under control rather than pretending initial forecasts still hold.

## 13. Compact Test Plan Template

The template below suits a medium-sized feature or release. Large projects may need dedicated documents for strategy, test data, automation, performance, security, and release readiness.

~~~text
1. INFORMATION
   Feature / release name:
   Version / build:
   Author and update date:
   Stakeholders:

2. OBJECTIVES
   Decision to support:
   Outcomes / risks to prove:
   Success criteria:

3. SCOPE
   In-scope:
   Out-of-scope:
   Assumptions and limitations:

4. BASIS AND RISKS
   Requirements / acceptance criteria / API contracts:
   Critical risks:
   Priorities and owners:

5. APPROACH
   Test levels:
   Test types:
   Manual / automation:
   Test basis and test oracles:
   Required regression:

6. RESOURCES
   People / roles and capacity:
   Required skills:
   Environments:
   Data:
   Tools and access permissions:
   Dependencies / partners:

7. SCHEDULE AND MILESTONES
   Activities / timeframe / owners:
   Entry criteria:
   Exit criteria:
   Buffer and critical path:

8. DEFECT MANAGEMENT
   Logging and triage workflow:
   Severity / priority:
   Retest and regression:
   Handling blocked / flaky tests:

9. REPORTING AND DECISIONS
   Metrics and reporting cadence:
   Recipients:
   Residual risks:
   Authorized risk acceptor:
   Release conditions:

10. CHANGE MANAGEMENT
    Proposal and approval process:
    Plan version:
    Decision history:
~~~

This template is a **framework**, not a mandate to fill out dozens of fields for every change. A small bug fix may only need objectives, scope, risks, tests to run, owner, and exit conditions.

## 14. Example Plan for a Release

### 14.1. Context and Objectives

An online store is releasing version **2.5** with these changes:

- Adding a payment method.
- Allowing retries when payment responses are delayed.
- Updating order status via callbacks.
- Adding a transaction lookup screen for support staff.

**Test objective:** provide evidence that payment, retry, callback, lookup authorization, and reconciliation workflows meet approved criteria; duplicate-charge and wrong-status risks are controlled; and the system is observable and recoverable per operational requirements.

### 14.2. Scope and Risks

| ID | Risk | Priority | Planned Activities |
|---|---|---|---|
| R1 | Retry creates duplicate transaction | Very high | Integration, concurrency, idempotency, sandbox reconciliation. |
| R2 | Out-of-order callback reverts order to old state | High | Contract, state transition, event replay. |
| R3 | Unauthorized staff views transaction | High / policy-mandatory | Security / authorization tests. |
| R4 | Timeout misleads customers | High | System/E2E, usability, exploratory. |
| R5 | Support screen shows wrong date format | Medium | UI regression, timezone/locale. |

### 14.3. Illustrative Resource Allocation

| Resource | Capacity in 3 Weeks | Responsibilities |
|---|---:|---|
| QA functional | 60 hours | Test design, API/E2E, exploratory, triage. |
| QA automation | 45 hours | Regression automation, CI, and test data. |
| Representative developer | 18 hours test support | Debugging, fixes, contracts, and environments. |
| BA / PO | 10 hours | Oracles, acceptance criteria, UAT, and business decisions. |
| DevOps / SRE | 8 hours | Sandbox, logs, alerts, rollback/recovery. |
| Security specialist | 4 hours | Review and test critical access controls. |

Capacity is expected available time, not nominal work hours. If the payment partner must participate, add their schedule and contact; do not assume constant availability.

### 14.4. Work Allocation and Milestones

| Phase | Activities | Owner | Outputs |
|---|---|---|---|
| Days 1–3 | Requirement review, risk matrix, test design, test data | QA + BA | Test basis, test conditions, data |
| Days 3–5 | Build, smoke, unit/contract tests | Developer + QA automation | Testable build, contract evidence |
| Days 6–9 | Integration, retry, callback, security | QA + developer + security | Evidence for R1–R3, defect list |
| Days 10–12 | E2E, exploratory, timeout UX | QA functional | Journey results for R4–R5 |
| Days 13–14 | UAT, operational readiness | PO/BA + QA + SRE | Acceptance evidence, runbook |
| Day 15 | Retest, regression, report, decision | QA lead + release owner | Test summary and recommendation |

Phases may overlap where dependencies allow. Schedule must be updated if severe defects occur or the sandbox becomes unavailable.

### 14.5. Entry / Exit Criteria

**Entry:**

- Acceptance criteria for R1–R5 agreed.
- Build 2.5 properly deployed to staging.
- Sandbox, callback endpoint, and test transaction data operational.
- Logs/traces include correlation IDs.
- Critical unit/contract tests have no blocking failures.

**Exit:**

- R1–R4 have passing evidence within defined scope.
- R3 (authorization) verified against security requirements.
- No severe defects remain without valid handling/acceptance decisions.
- Fixes have appropriate regression tests.
- UAT and operational readiness have recorded results.
- Report states untested items, sandbox limitations, and residual risks.

If R1 fails or R3 lacks evidence, a high overall pass rate is insufficient to expand the release.

## 15. Common Planning Pitfalls

| Pitfall | Why It Causes Problems | Fix |
|---|---|---|
| Starting from old test case lists | May miss new release objectives and risks. | Start from changes, objectives, scope, and risks. |
| Scope written as "test everything" | Impossible to estimate; unclear what was or wasn't tested. | State in-scope, out-of-scope, and rationale. |
| Counting only execution time | Neglects analysis, setup, triage, retesting, regression, and reporting. | Break down work and estimate each part. |
| Planning at 100% capacity | One minor issue slips the whole schedule. | Subtract meetings, support, leave, and include reasonable buffer. |
| Omitting developer/partner time | QA stalls waiting for debugging, sandboxes, callbacks, or fixes. | Document dependencies and explicit support commitments. |
| Automating every test | Maintenance and flakiness costs may exceed benefits. | Pick repetitive, stable tests with clear oracles. |
| Exit criteria as just 100% pass | Masks blocked, not-run tests, or out-of-scope risks. | Combine risk coverage, defect severity, and evidence limits. |
| Never updating the plan | Schedule and forecasts become wrong when scope/risks shift. | Maintain change control and versioning. |
| Using bug count as sole release criterion | Does not reflect impact or mandatory requirements. | Assess risk, acceptance criteria, and evidence. |
| Failing to document untested areas | Decision-makers assume full coverage. | Disclose not-run, blocked, out-of-scope items and reasons. |

## 16. Practice Exercise: Test Planning Within Resource Constraints

### Context

A team is preparing to release an **online medical appointment booking** feature in 10 working days. Changes include:

- Searching time slots and reserving a slot.
- Confirming the appointment after deposit payment.
- Canceling appointments and refunding fees per rules.
- Sending confirmation email/SMS.
- Clinic staff appointment lookup.

Available resources:

- 1 QA functional: 6 hours/day allocated to the project.
- 1 QA automation: 4 hours/day allocated to the project.
- 1 developer: maximum 2 hours/day supporting testing.
- BA: 6 hours total for the cycle.
- SRE: 4 hours total for the cycle.
- Payment sandbox only ready from working day 3.
- UAT with clinic staff can be held on day 8 or 9.

Known risks:

| Risk | Impact |
|---|---|
| Two people reserve the last slot simultaneously | Possible double booking. |
| Payment succeeds but callback is delayed | Unclear appointment status. |
| Appointment canceled without refunding deposit | Financial impact and complaints. |
| SMS sent to wrong recipient | Exposure of appointment details. |
| UI hard to use on mobile phones | Patients cannot complete booking tasks. |

### 16.1. Tasks

1. Write a test objective that can support the release decision.
2. Divide in-scope / out-of-scope items and explain.
3. Prioritize the five risks by likelihood, impact, and mandatory obligations.
4. Calculate maximum nominal capacity for QA functional, QA automation, and developer over 10 days; then propose a lower realistic capacity factoring meetings, coordination, and buffer.
5. Select test levels/types and assign owners.
6. Build a 10-day schedule, noting sandbox availability from day 3 and UAT on day 8 or 9.
7. Write entry criteria and exit criteria.
8. Name at least two changes that would force a plan update.
9. Write a hypothetical test summary when one SMS security test remains blocked.

### 16.2. Suggested Answers

**Sample objective:** "Before release, provide evidence that slot reservation prevents double bookings under concurrent requests; appointment status and deposit remain consistent when callbacks are delayed; cancellations/refunds follow rules; notifications go only to intended recipients; and staff/patients can complete tasks in supported contexts."

**Scope:** In-scope covers slot reservation, sandbox payment, callbacks, cancellation/refunds, notifications, lookup authorization, and usability on supported devices. Out-of-scope could be shipping integration or unchanged medical record systems, but dependencies and impacts must be verified before excluding them.

**Priorities:** Double booking and wrong-recipient SMS carry high impact; callbacks/refunds pose financial and operational risks; usability affects task completion. Privacy controls must never be downgraded simply due to low historical defect rates.

**Nominal capacity over 10 days:**

- QA functional: \(6 \times 10 = 60\) hours.
- QA automation: \(4 \times 10 = 40\) hours.
- Developer: \(2 \times 10 = 20\) hours.

This is the **nominal ceiling from the problem statement**, before deducting meetings, other support, interruptions, and buffer. A realistic plan might utilize roughly 75–85% capacity depending on context, recording assumptions and adjusting to actual calendars.

**Sample Schedule:**

| Day | Activities |
|---|---|
| 1 | Finalize objectives/scope, review reservation and refund rules, prepare data. |
| 2 | Design tests, unit/API tests with mocks, prepare UAT charters and notification sink. |
| 3 | Verify sandbox, smoke/contract tests, validate callbacks. |
| 4–5 | Integration/concurrency, timeout/retry, cancellation and refunds. |
| 6 | Security/notification recipients, mobile exploratory testing, triage and fixes. |
| 7 | E2E regression, operational checks, and filling evidence gaps. |
| 8 or 9 | UAT with clinic staff, handle feedback. |
| 9 | Retest, regression, confirm blocked/residual risks. |
| 10 | Test summary and authorized release decision. |

If UAT happens on day 9, reserve sufficient time for retesting; never schedule UAT right up against release without a contingency plan.

**Entry:** Clear acceptance criteria; staging environment and test data ready; sandbox permissions granted; notification sink prevents real sends; correct build version; logs/tracing active.

**Exit:** Critical risks have evidence; no unresolved severe defects; SMS recipient accuracy and privacy verified; UAT concluded; blocked tests and residual risks escalated to the decision-maker.

**When the SMS test is blocked:** Report the exact test condition, reason (e.g., provider sandbox lacks recipient verification support), data/environment tried, privacy risk, alternative measures (mocks/contract tests and config checks), unproven areas, and the authorized risk acceptor. Never mark "pass" when a test did not run.

### Self-Check Questions

1. What is the difference between a test strategy and a test plan?
2. Why is "run all 100 test cases" not a complete quality objective?
3. How do you define in-scope and out-of-scope without hiding risks?
4. Distinguish effort, elapsed time, and capacity.
5. Why can't you divide effort by tester count to get an exact schedule?
6. How do entry criteria and exit criteria support coordination?
7. When should you choose automation vs. keeping exploratory/manual testing?
8. Does 80% risk coverage automatically allow a release?
9. If a severe defect is discovered mid-cycle, which parts of the plan need updating?
10. How does a blocked test differ from a failed test?

**Answer guidance:** (1) Strategy is the overarching approach/principles; plan organizes a specific test effort. (2) Doesn't tell if tests address the right risks, oracles, or objectives. (3) Explicitly list components, journeys, attributes, exclusion rationale, and how related risks are handled. (4) Effort is labor work, elapsed time is calendar duration, capacity is available capability. (5) Dependencies, sequential tasks, skills, and wait times exist. (6) Entry ensures starting with readiness; exit ensures evidence-based completion. (7) Automation for repetitive tests with clear oracles; exploratory for novel behavior and human evaluation. (8) No; mandatory untested risks may remain. (9) Scope, risks, effort, schedule, dependencies, owners, exit criteria, and reporting. (10) Blocked couldn't be tested due to conditions; fail observed a discrepancy from expected under test conditions.

## 17. Pre-Start Planning Checklist

- [ ] Test objectives tied to decisions and product needs?
- [ ] In-scope/out-of-scope clear, with rationale and assumptions?
- [ ] Risks identified, assessed, and assigned owners?
- [ ] Test basis, acceptance criteria, and oracles sufficiently clear?
- [ ] Test levels/types selected based on objectives and risks?
- [ ] Manual vs. automation decided with rationale?
- [ ] Work broken down enough to estimate?
- [ ] Effort, elapsed time, and capacity distinguished?
- [ ] Staff have skills, time, and backups for critical dependencies?
- [ ] Environments, data, sandboxes, permissions, and tools ready?
- [ ] Schedule reflects dependencies, critical path, and buffers?
- [ ] Entry criteria, exit criteria, and release conditions clear?
- [ ] Defect, triage, retest, and regression workflows planned?
- [ ] Reporting covers pass/fail/blocked/not run and risk coverage?
- [ ] Mechanism exists to update the plan when scope, risks, builds, or resources shift?
- [ ] Residual risks and authorized acceptors identified?

---

**Takeaway:** A good test plan starts from **objectives and risks**, defines **scope and how evidence will be produced**, and only then allocates **people, time, environments, data, and tools**. Estimates must rest on realistic effort and capacity; schedules must account for dependencies, triage, and buffers; entry/exit criteria must be transparent. When the plan changes, record the impact and decision-makers so the team tests with focus and makes evidence-based quality decisions.

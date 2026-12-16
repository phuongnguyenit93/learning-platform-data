# Overview of Activities and Outputs in a Test Process

> **Testing Process** — A lesson in the **VALIDATION_TESTING_FUNDAMENTALS** module. A test process helps a team turn quality goals into work that can be planned, executed, tracked, and evaluated. This lesson introduces the core activities, inputs, outputs, coordination practices, and an end-to-end example from requirements to a completion report.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the test process and why testing activities need to be organized into an interconnected sequence of work.
2. Describe seven common activity groups: **test planning, monitoring and control, analysis, design, implementation, execution, and completion**.
3. Identify the inputs, tasks, and work products (testware) of each activity.
4. Distinguish testing activities from the documents or tools created during the process.
5. Understand how entry criteria, exit criteria, risk, coverage, and metrics support decision-making.
6. Apply the process to a real feature and adapt it when requirements or environments change.
7. Explain why the test process is iterative, can run in parallel, and must adapt to the development lifecycle.

## 1. Why Do We Need a Test Process?

Imagine a team developing an online ordering feature. Requirements have been written, source code is complete, and a build has been handed over to QA. A tester opens the application, tries a few cases, logs the bugs they see, and sends a message: "Looks good, ready to release."

The team still cannot answer critical questions:

- Which requirements and risks were tested?
- Why were the executed cases selected? Were payment, order cancellation, or access control flows missed?
- Are the data and environment representative of the version to be released?
- Which test cases were not run, blocked, or failed?
- Which defects were fixed and retested? Was regression testing performed?
- Who decides that the available evidence is sufficient to accept the remaining risk?

This is why a **test process** is needed. A process helps the team:

- Define objectives, scope, and priorities based on risk.
- Transform the test basis into test conditions, test cases, data, and environments.
- Organize controlled execution, record results, and manage defects.
- Track progress, address blockers, and adjust when context changes.
- Synthesize evidence to evaluate completion and remaining risk.

A good process does not mean having lots of forms. It means **the right people perform the right activities, have the necessary information, and produce sufficient evidence to make decisions**.

## 2. What Is a Test Process?

A **test process** is a set of interrelated activities for planning, preparing, executing, monitoring, and completing testing work for a product or work product.

A general model typically divides the process into seven activity groups:

1. **Test planning**
2. **Test monitoring and control**
3. **Test analysis**
4. **Test design**
5. **Test implementation**
6. **Test execution**
7. **Test completion**

These activity groups are a way to structure thinking and work. They are **not seven rigid phases performed only once in strict sequence**. In real projects, a team may iterate, work in parallel, or adjust the level of detail based on scale, risk, development model, and organizational context.

### 2.1. Overview Diagram

~~~mermaid
flowchart TD
    A["Test planning<br/>Objectives, scope, approach, resources"] --> B["Test analysis<br/>Test basis and conditions to test"]
    B --> C["Test design<br/>Test cases, data, expected results"]
    C --> D["Test implementation<br/>Procedures, environment, ready test suites"]
    D --> E["Test execution<br/>Run tests, record results, report defects"]
    E --> F["Test completion<br/>Summarize, hand over, archive"]
    G["Test monitoring and control<br/>Track, evaluate, adjust"] -.-> A
    G -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    E -. "Results and changes" .-> B
    E -. "Bug fixes / retest" .-> E
    F -. "Lessons learned" .-> A
~~~

**Monitoring and control** occur continuously, not just at a single point in time. Execution results may send the team back to analysis or design. When defects are fixed, the team performs retesting and may expand regression testing. When the product or requirements change, the plan and scope must be revisited.

### 2.2. How the Test Process Fits in the Development Lifecycle

Testing can begin as soon as requirements and designs are created, without waiting for source code to be finished. Reviewing requirements, designs, data models, and acceptance criteria can uncover contradictions before an executable build exists.

In the software development lifecycle (SDLC), testing activities often align with other work:

| Development Work | Testing Activities That Can Coordinate |
| --- | --- |
| Needs analysis | Requirement reviews, risk identification, proposing acceptance criteria |
| Architecture and interface design | Design reviews, integration analysis, preparing the test strategy |
| Coding | Test design, unit testing, static checks, data preparation |
| Integration | Integration testing, API contract testing, cross-service error handling |
| Product completion | System testing, regression testing, acceptance testing |
| Release and operations | Deployment verification, smoke testing, incident and feedback monitoring |

The table above only illustrates common relationships. Depending on the organization's process, some activities may be performed continuously or by different roles.

## 3. Activity 1 — Test Planning

### 3.1. Purpose

Test planning determines **why testing is being performed, what to test, what to prioritize, who is involved, how it will be done, and when evidence is needed**.

A plan must be clear enough for practitioners to understand the scope and coordinate, while remaining flexible enough to update when changes occur.

### 3.2. Typical Inputs

- Product objectives, release objectives, or test cycle objectives.
- Business requirements, user stories, acceptance criteria, and designs.
- Architecture, component list, APIs, and dependencies.
- Product risks and project risks.
- Development schedule, handover milestones, resources, and budget.
- Experience from previous test cycles, production incidents, and defect statistics.
- Applicable regulations, standards, or quality commitments.

Not all inputs are always available. If requirements are unclear or the environment is not yet defined, the plan should record assumptions, open questions, and the person responsible for clarification.

### 3.3. Key Tasks

**Define objectives and success criteria.** For example: confirm that the ordering and payment flow meets approved requirements; focus on risks of incorrect charges, duplicate orders, and data exposure.

**Define scope.** List in-scope objects, features, flows, quality attributes, platforms, and integrations. Clarify what is out of scope, pending, and conditional.

**Select strategy and approach.** Consider test levels, test types, static/dynamic testing, manual/automated testing, test design techniques, and risk-based testing depth.

**Estimate and schedule.** Estimate effort for analysis, design, data preparation, environment setup, execution, defect investigation, retesting, and reporting. Do not count only test case execution time while neglecting preparation and result processing.

**Assign roles and responsibilities.** Identify who clarifies requirements, designs tests, prepares environments, fixes defects, validates business behavior, and accepts release risk.

**Identify tools and infrastructure.** Select tools for test management, defect tracking, automation, CI/CD, data management, and system observability as appropriate.

**Define entry and exit criteria.** Agree on the conditions required to start an activity and the conditions used to evaluate completion. These criteria must align with objectives and risks.

### 3.4. Planning Outputs

Work products (testware) may include:

- A test plan or planning details in tickets/wikis.
- Objectives, scope, assumptions, constraints, and dependencies.
- Test strategy, approach, and priorities.
- Schedule, estimates, resources, and assignments.
- Entry criteria, suspension/resumption criteria, and exit criteria.
- Test risks, mitigation plans, and expected residual risks.
- Environment, data, tool, and reporting plans.

Not every project needs a separate document for each output. They can be combined into a single plan or stored across systems, provided the information is managed and accessible.

### 3.5. Example

For a payment feature, a plan might prioritize:

- Successful and declined transactions.
- Timeouts, delayed responses, and duplicate requests.
- Accurate calculation of total amount, order status, and transaction status.
- Authorization and protection of payment information.
- Sandbox integration with the payment gateway.
- Verification on supported browsers and configurations.

If peak load performance is outside the scope of a functional cycle, the plan must state this explicitly and indicate the separate activity that will assess that risk. Excluding something from the current cycle must never be interpreted as the risk having been addressed.

## 4. Activity 2 — Test Monitoring and Control

### 4.1. Purpose

**Test monitoring** collects and analyzes actual information to understand how work is progressing compared to the plan. **Test control** uses that information to initiate corrective actions.

The two are related but distinct:

- Monitoring answers: "Where are we in reality compared to the objectives and plan?"
- Control answers: "What needs to change to achieve the objectives or control risk?"

### 4.2. What to Monitor

- Progress of analysis, design, preparation, and execution.
- Test case counts by status: not designed, ready, executed, pass, fail, blocked, not run.
- Coverage of requirements, conditions, flows, and risks.
- Defects by severity, status, defect age, and component.
- Readiness of builds, environments, data, and accounts.
- Blockers, dependencies, and requirement changes.
- Effort spent, remaining effort, and projected schedule.
- New risks emerging during execution.

Metrics must be interpreted within scope. For example, "90% of test cases executed" is incomplete if the remaining 10% not run are the highest-risk cases.

### 4.3. Control Actions

Depending on the situation, the team may:

- Reprioritize to test critical risks first.
- Add or redesign test cases when gaps are discovered.
- Reallocate staff or bring in specialist support.
- Request a new build or fix environment configurations.
- Pause execution when data or the build is unreliable.
- Expand regression testing when changes affect shared components.
- Request clarification or updates to requirements.
- Adjust schedule, scope, or criteria after agreement with authorized stakeholders.
- Escalate risks early that could affect the release decision.

Control does not mean arbitrarily lowering criteria to meet a deadline. Any change to scope or criteria must be documented, and the accountable person must understand the resulting risk.

### 4.4. Outputs

- Progress and test status reports.
- Tracking dashboards or metrics.
- Decisions adjusting priorities, resources, schedule, or scope.
- List of blockers, actions, owners, and due dates.
- Updates to risks, criteria, and plans.
- Notifications regarding conditions needed to resume or pause.

### 4.5. Example of Reading Metrics

Suppose a test cycle has 100 test cases:

| Status | Count |
| --- | ---: |
| Pass | 60 |
| Fail | 10 |
| Blocked | 15 |
| Not run | 15 |
| **Total** | **100** |

One can say 70 test cases have been executed if the team defines executed as Pass plus Fail. However, one cannot say 70% quality has been achieved. One must examine:

- Are the 15 blocked test cases caused by the environment or by product defects?
- Do the 15 not-run test cases include payment or security risks?
- Among the 10 failures, how many are severe defects, and are they reproducible?
- Do the 60 passes cover the critical requirements?
- Are there duplicate test cases or unconfirmed expected results?

Actions may include restoring the environment, prioritizing high-risk tests, triaging failures, and updating the completion forecast.

## 5. Activity 3 — Test Analysis

### 5.1. Purpose

Test analysis determines **what needs to be tested** by reviewing the test basis, identifying test conditions, and evaluating gaps and risks.

This is the activity that translates wording in requirements into aspects that can be evaluated.

### 5.2. Inputs

- Requirements, user stories, use cases, and acceptance criteria.
- Designs, data models, architecture, and API contracts.
- Business rules, standards, and applicable regulations.
- Product risks, past incidents, and operational feedback.
- Scope and objectives agreed upon in the plan.

### 5.3. Key Tasks

**Evaluate the test basis.** Check completeness, consistency, clarity, testability, and versioning of information. Record ambiguous, contradictory, or unapproved requirements.

**Identify test items and aspects to test.** Break down features, components, flows, data, roles, integrations, and quality attributes.

**Identify test conditions.** A condition is a testable aspect, for example: "the system does not record a successful payment when the gateway returns a decline."

**Assess and prioritize risks.** Consider failure likelihood and impact; prioritize conditions with severe consequences or high uncertainty.

**Establish basis and traceability.** Link conditions to corresponding requirements, risks, or sources so it is clear why testing is needed and coverage can be evaluated.

**Collaborate for clarification.** Ask questions of the product owner, business analyst, developers, operations, or security when the basis is insufficient to determine expected results.

### 5.4. Outputs

- List of test conditions.
- List of requirements or basis sources requiring clarification.
- Risk assessments and priorities.
- Traceability links from basis to conditions.
- Notes on scope, assumptions, conflicts, and gaps.
- Inputs for test design.

### 5.5. Example

Requirement: "When payment succeeds, the system confirms the order."

This sentence is not clear enough. Analysis needs to ask:

- Which gateway response defines success?
- What if the response arrives late or is sent more than once?
- Which status does the order transition to?
- Does the system need to store the transaction ID and timestamp?
- What happens if updating the transaction succeeds but updating the order fails?

Once clarified, conditions can be created:

1. A valid success response updates the transaction status.
2. The order transitions to the agreed status.
3. Duplicate responses do not create additional charges.
4. Status is not recorded as successful when the response is declined.
5. The system handles partial update failures consistently.

Test analysis does not decide business policy on its own. It surfaces questions, identifies risks, and helps authorized stakeholders confirm the test basis.

## 6. Activity 4 — Test Design

### 6.1. Purpose

Test design determines **how to test** the analyzed conditions. This activity transforms test conditions into test cases, test suites, or procedures at an appropriate level of detail.

### 6.2. Inputs

- Test conditions and priority levels.
- Clarified test basis.
- Risks and coverage objectives.
- Architecture, interfaces, and system constraints.
- Tool capabilities, environments, and expected data.

### 6.3. Key Tasks

**Select test design techniques.** Equivalence partitioning, boundary value analysis, decision tables, state transition testing, use case-based testing, experience-based testing, or other suitable techniques may be used.

**Define data and conditions.** Choose valid, invalid, boundary data, roles, states, and event sequences.

**Determine expected results.** Results must have a clear basis from agreed requirements, contracts, or rules. Do not write expected results solely based on how the system currently behaves.

**Design test cases and test procedures.** Describe objectives, preconditions, data, execution steps, expected results, and postconditions if needed.

**Evaluate coverage and traceability.** Ensure important conditions and risks have suitable tests; identify untested areas and the reasons why.

**Consider automation feasibility.** Repetitive, deterministic, and stable checks are often good candidates for automation; exploratory checks or user experience evaluations may require humans.

### 6.4. Outputs

- Test cases or test charters.
- Test datasets or data specifications.
- Expected results.
- Test procedures or test scripts.
- Traceability links to conditions, requirements, and risks.
- Technical notes, assumptions, and points needing clarification.

### 6.5. Test Case Design Example

Suppose the confirmed requirement is: orders of 1,000,000 VND or more receive free shipping; below the threshold, shipping costs 30,000 VND.

| Field | Content |
| --- | --- |
| ID | SHIP-TC-02 |
| Condition | Verify an order exactly at the free shipping threshold |
| Preconditions | Rule is enabled; address is within an eligible zone; cart is valid |
| Data | Item subtotal = 1,000,000 VND |
| Steps | Open cart, confirm subtotal, proceed to checkout |
| Expected result | Shipping fee = 0 VND; payment total adds no shipping fee |
| Evidence | Screenshot, API response, or result log with sensitive data masked |

To thoroughly test boundary conditions, also design cases for 999,999 VND and 1,000,001 VND. If a discount policy affects the subtotal used for threshold evaluation, clarify the rule before designing expected results.

## 7. Activity 5 — Test Implementation

### 7.1. Purpose

Test implementation prepares what is needed so that **the designed tests can be executed consistently**. This is where test cases are organized into test suites and procedures, environments, data, and supporting tools are prepared.

Test implementation in this context does not mean deploying software to production.

### 7.2. Inputs

- Designed test cases, test procedures, and data.
- Required environments and configurations.
- Plan, schedule, staffing, and tools.
- Build or software version ready for testing.
- Accounts, access permissions, and external dependencies.

### 7.3. Key Tasks

**Organize test cases into test suites.** Group tests by feature, risk, level, flow, or execution purpose. Define a logical order and dependencies among tests.

**Prepare test procedures and checklists.** Clearly describe how to run tests, verify results, collect evidence, and clean up data afterward.

**Prepare the environment.** Deploy the build, configurations, dependent services, certificates, permissions, and monitoring tools. Verify the environment has the right version and suits the objective.

**Prepare data.** Create necessary accounts, products, transactions, and states. Ensure data is safe, reusable, and cleaned up according to procedure.

**Prepare tools and automation.** Configure runners, test frameworks, mock services, seed data, reporting, and CI integration if needed.

**Verify readiness.** Run smoke tests or dry runs to confirm the build, environment, and basic paths are usable.

### 7.4. Outputs

- Test suites and execution order.
- Test procedures, checklists, and runbooks.
- Ready test data.
- Prepared environments and configurations.
- Configured scripts, test harnesses, and tools.
- Smoke test report or readiness status.
- List of required dependencies, accounts, and permissions.

### 7.5. Example

Before running payment tests, the team needs:

- A build with a clearly identified version.
- Test accounts with ordering permissions.
- In-stock products with known prices.
- Payment gateway sandbox with provider-specified test cards.
- Appropriate callback or webhook configuration.
- Order data that can be cleaned up.
- Logs and correlation IDs to trace requests across services.

If the sandbox is down, the team must record a blocked status and the reason. Do not swap the sandbox with a mock and report that the real integration has been verified.

## 8. Activity 6 — Test Execution

### 8.1. Purpose

Test execution runs the prepared tests, compares actual results against expected results, records evidence, and reports failures or issues found.

This activity generates a large amount of direct observational data, but its quality depends on the preceding steps.

### 8.2. Inputs

- Identified build or test object.
- Test suites, test cases, procedures, and data.
- Environment, configuration, and access permissions.
- Expected results and corresponding test basis.
- Rules for recording results and defect management process.

### 8.3. Key Tasks

**Verify execution conditions.** Check build, environment, data, and dependencies before starting. If conditions are not met, do not proceed and produce unreliable results.

**Run tests according to plan and priority.** Tests may run sequentially, in parallel, or by risk group depending on dependencies and environment capacity.

**Compare results.** Compare actual results against expected results. If they differ, recheck data, environment, basis, and execution steps before drawing conclusions.

**Record status.** Use the team's agreed statuses, such as Pass, Fail, Blocked, or Not run. Do not alter statuses just to make reports look better.

**Collect evidence.** Save logs, screenshots, videos, API responses, trace data, or version details as appropriate. Avoid storing secrets, tokens, or unnecessary personal data.

**Report defects.** Include title, environment, preconditions, steps to reproduce, expected/actual results, evidence, severity, and impact.

**Retest and regression test.** When fixes arrive, retest specific defects; select regression tests to assess impact on related areas.

### 8.4. Outputs

- Execution results per test case.
- Logs and evidence.
- Progress reports and actual coverage.
- Defect reports and links to related test cases.
- Retest and regression results.
- Updates to risk status, blockers, and unresolved issues.

### 8.5. Distinguishing Pass, Fail, Blocked, and Not Run

| Status | Meaning | Example |
| --- | --- | --- |
| **Pass** | Actual result matches expected result under defined basis and conditions. | Order at threshold has shipping fee = 0. |
| **Fail** | Confirmed discrepancy between actual and expected results. | Order at threshold is charged 30,000 VND. |
| **Blocked** | Cannot execute or evaluate reliably due to a blocker. | Payment sandbox is unresponsive; integration result cannot be determined. |
| **Not run** | Not yet executed in the current cycle. | Performance tests are not scheduled in the functional cycle. |

Some teams use different or more granular statuses. What matters is defining them clearly, using them consistently, and not confusing "blocked" with "fail." If there is an environment error, record it separately rather than attributing a product defect without evidence.

### 8.6. From Failure to Defect and Retest

Suppose a payment test expects a single order to be created after a successful transaction. In reality, clicking the confirm button twice creates two orders and two charge requests.

The report should describe:

- Build, environment, data, and account.
- Reproduction steps and timing conditions.
- Observed number of orders/transactions versus expected result.
- Logs or transaction IDs with sensitive information masked.
- Impact severity and reproduction frequency if checked.

After the fix:

1. Re-run the failed test to confirm the defect is resolved.
2. Run tests related to retries, timeouts, callbacks, and order creation for regression.
3. Update test and defect statuses based on new evidence.
4. If no longer reproducible, record the conditions tried; do not automatically conclude the bug never existed.

## 9. Activity 7 — Test Completion

### 9.1. Purpose

Test completion summarizes results, evaluates achievement of objectives, hands over useful information, and archives testware for lookup, reuse, or auditing.

**Test completion does not mean automatic release approval.** The testing team provides evidence and risk assessments; the release decision belongs to the person or governance mechanism authorized by the organization.

### 9.2. Inputs

- Execution results and test case statuses.
- Defect list and resolution statuses.
- Progress, coverage, and risk reports.
- Agreed exit criteria.
- Stakeholder feedback and final build details.
- Testware to hand over or archive.

### 9.3. Key Tasks

**Evaluate exit criteria.** Review how far scope was tested, whether critical tests were run, what defects remain open, and whether residual risks are accepted.

**Summarize results.** State objectives, scope, version, environment, metrics, defects, limitations, and conclusions within the bounds of evidence.

**Hand over and archive.** Store test plans, test cases, sanitized data, scripts, logs, defect reports, and reports per organizational policy. Hand over necessary information to operations or downstream teams.

**Clean up environments and data.** Delete or restore test data, revoke temporary accounts, disable unneeded configurations, and ensure test transactions do not affect other systems.

**Capture lessons learned.** Review what worked well, bottlenecks, escaped defects, duplicate tests, test basis quality, and improvements for the next cycle.

### 9.4. Outputs

- Test completion report or summary report.
- Summary of executed and unexecuted scope.
- Status of tests, defects, and residual risks.
- Evaluation of exit criteria and evidence limitations.
- Archived or handed-over testware.
- Post-testing action items and lessons learned.
- Confirmation of environment/data cleanup when applicable.

### 9.5. Contents of a Completion Report

A practical report may include:

| Section | Information to Include |
| --- | --- |
| Build | Version tag, commit, or release candidate identifier |
| Objectives and scope | What was tested and what was excluded |
| Environment | Configuration, real/simulated services, devices, and key data |
| Activities performed | Test types, levels, test suites, and timeline |
| Results | Pass, Fail, Blocked, Not run; defined coverage metrics |
| Defects | Severe defects, open defects, fixed defects, and retest status |
| Residual risks | Untested items, limitations, and potential impact |
| Conclusion | Degree to which objectives were met and evidence-based recommendation |
| Recipients / ownership | Handover recipients, risk acceptors, and next actions |

A good conclusion avoids absolute statements like "the product has no bugs." Instead, it might state: "Critical functional flows in scope passed according to the test suite and environment described above; two items remain blocked by sandbox dependencies, alongside one open medium-severity defect. Risks and the release decision require review by the authorized decision-maker."

## 10. Linked Inputs and Outputs Across Activities

The table below summarizes common relationships. One output can serve as an input to multiple subsequent activities.

| Activity | Typical Inputs | Core Work | Typical Outputs |
| --- | --- | --- | --- |
| Planning | Objectives, requirements, risks, resources | Select scope, approach, schedule, criteria | Test plan, scope, priorities, schedule, responsibilities |
| Monitoring / control | Plan, statuses, metrics, blockers | Compare actuals, adjust, and report | Dashboards, actions, plan/risk updates |
| Analysis | Test basis, scope, risks | Evaluate basis, identify conditions | Test conditions, traceability, open questions |
| Design | Conditions, requirements, risks | Select techniques, data, expected results | Test cases, test charters, draft test procedures |
| Implementation | Test cases, environment, data, tools | Organize suites, configure, prepare to run | Test suites, data, scripts, ready environment |
| Execution | Build, suites, procedures, environment | Run tests, compare, log defects, retest | Results, logs, defect reports, coverage status |
| Completion | Results, defects, exit criteria | Evaluate, summarize, hand over, archive | Completion report, archived testware, lessons learned |

### 10.1. Example of a Testware Chain

~~~mermaid
flowchart LR
    A["Requirement PAY-01"] --> B["Condition TCND-01<br/>Successful transaction"]
    B --> C["Test case PAY-TC-01"]
    C --> D["Test procedure<br/>and data"]
    D --> E["Execution results"]
    E --> F["Evidence / defect"]
    F --> G["Completion report"]
~~~

The IDs in the diagram are illustrative. In a real project, follow actual ID conventions. Traceability helps the team answer whether a requirement has been analyzed, which test cases cover it, whether they have been run, and what the results were.

## 11. Entry Criteria and Exit Criteria

### 11.1. Entry Criteria

Entry criteria are the conditions required to start an activity or test cycle. Examples:

- Requirements and scope are clear enough to design tests.
- Correct build version has been handed over.
- Environment and dependent services are ready.
- Necessary accounts, permissions, and data are prepared.
- Critical environment blockers have been resolved.
- Expected results and result-recording rules are agreed upon.

If entry criteria are not met, the team can pause, narrow scope in a controlled manner, or perform work that does not depend on the missing condition. Record the impact explicitly; do not start running tests as if the environment were ready.

### 11.2. Exit Criteria

Exit criteria are the conditions used to evaluate whether an activity or test cycle has reached its planned level of completion. Examples:

- High-priority test cases have been executed.
- Critical requirements have appropriate verification evidence.
- No open defects exceed the agreed severity threshold.
- Necessary regression testing is complete.
- Blocked or not-run tests are clearly documented.
- Residual risks have been assessed and accepted by an authorized stakeholder.

Exit criteria should be defined upfront and may be adjusted if objectives or risks change. Any adjustment must be transparent, approved by an accountable person, and never hide untested scope.

### 11.3. Do Not Use Criteria Just to Hit a Number

For example, "100% test cases Pass" may be inappropriate if some cases are blocked, some are not applicable, or a defect has been conditionally accepted. Conversely, "90% test cases Pass" is insufficient to conclude safety if the remaining 10% covers critical payment flows.

Criteria should reflect objectives, risks, and required evidence, not just an easy-to-measure percentage.

## 12. Metrics and Indicators in the Test Process

Metrics help observe progress and work quality, but **a single metric alone does not prove product quality**.

### 12.1. Common Indicators

| Indicator | Interpretation | Cautions |
| --- | --- | --- |
| Test execution progress | Percentage of test cases executed out of those planned in a defined scope | Must state the denominator and calculation method; blocked should not count as pass |
| Pass rate | Number of Passed tests divided by total executed tests per team definition | Does not reflect test basis quality or uncovered areas |
| Requirement coverage | Degree to which requirements are linked to conditions/tests and verified | Missing requirements can still make the ratio look high |
| Risk coverage | Degree to which identified risks have testing activities and appropriate evidence | Depends on the quality of risk identification |
| Defect trend | Trend of defects found, opened, fixed, and reopened over time | More bugs may mean better testing; fewer bugs may mean narrow scope |
| Defect severity distribution | Distribution across severity levels | Must define severity and distinguish it from priority |
| Defect age / cycle time | Time a defect remains open or from open to close | Must consider complexity, dependencies, and handling workflow |
| Test environment availability | Degree of environment readiness | Environment readiness does not mean the product is correct |
| Escaped defects | Defects discovered after the tested phase or environment | Must analyze scope, detection capability, and context; not solely for blame |

### 12.2. Percentage Calculation Example

If 80 test cases were executed, with 68 Pass and 12 Fail:

- Pass rate on executed cases = 68 / 80 × 100% = **85%**.
- If the total plan has 100 test cases, execution progress = 80 / 100 × 100% = **80%**.

The two percentages answer different questions. The 20 unexecuted tests could significantly change the overall assessment. Report blocked and not-run counts, risk levels of unexecuted parts, and defect status as well.

Do not use pass rate to rank individuals or pressure teams into turning tests "green" by ignoring failures. The goal is honest information and better quality decisions.

## 13. The Test Process Across Different Development Models

The seven activities remain useful, but how they are organized and when they occur vary with the lifecycle.

### 13.1. Sequential Models

In a sequential approach, parts of the work can be planned and completed before moving to the next step. Documentation, approvals, and handover milestones are typically explicit.

Strengths:

- Easy to define milestones, responsibilities, and deliverables.
- Suitable when requirements and approval processes are stable or documentation-heavy.
- Can facilitate traceability and auditing.

Limitations:

- Testing feedback can arrive late if the team only starts testing after development finishes.
- Late requirement changes can cause significant rework.
- Documentation can quickly become outdated if not maintained.

Improvements include introducing reviews and static testing early and clarifying acceptance criteria before handover.

### 13.2. Agile and Iterative Development

In Agile, teams typically work in short iterations. Each iteration may repeat some or all testing activities:

- Planning at the product and iteration levels.
- Analyzing user stories, risks, and acceptance criteria.
- Designing tests in parallel with requirement clarification.
- Preparing environments and test data within the sprint.
- Executing continuously as changes occur.
- Reviewing results and improving at the end of the iteration.

Testware can be lightweight and integrated into work management tools. What matters is not dropping traceability, risk, and evidence simply because the team moves quickly.

### 13.3. DevOps and CI/CD

In a DevOps environment, some activities are automated and run frequently:

- Static analysis and unit tests on commit.
- Integration tests in the pipeline.
- Smoke tests after deploying to test environments.
- Regression tests per change or schedule.
- Configuration, security, and observability checks.
- Production monitoring, alerts, and feedback to update the test basis.

Automation speeds up feedback, but it does not replace defining proper objectives, test basis, data, and expected results. A fast pipeline can still repeat the same wrong assumption.

### 13.4. Continuous Testing Does Not Mean Unplanned Testing

Continuous testing requires rules on:

- Which tests run when and on which changes.
- Reproducible environments and data.
- Pass/fail criteria and how flaky tests are handled.
- Ownership when the pipeline fails.
- How secrets, data, and permissions are managed.
- How risks and reports are consolidated for release.

Do not optimize pipeline speed at the expense of result reliability.

## 14. Roles and Collaboration in the Test Process

Depending on the organization, one person may hold multiple roles or multiple people may participate in one activity. Do not assume every team uses identical titles.

| Common Role | Contribution |
| --- | --- |
| Product owner / business representative | Clarifies objectives, rules, priorities, and acceptance criteria |
| Business analyst | Analyzes requirements, flows, and business conditions |
| Test manager / test lead | Plans, coordinates, monitors, and reports |
| Tester / QA engineer | Analyzes, designs, prepares, and executes tests |
| Developer | Provides technical context, unit tests, investigates and fixes defects |
| DevOps / platform engineer | Prepares environments, pipelines, configurations, and monitoring |
| Security specialist | Advises on or performs risk-based security testing |
| Operations / support | Provides operational context, incidents, and support conditions |
| Release authority | Evaluates residual risk and decides per organizational governance |

Testing is a collaborative responsibility. Testers cannot decide business policy alone; developers should not be the sole source validating user needs; product owners must understand evidence and limitations before accepting risk.

## 15. End-to-End Practice: One Test Cycle for an Ordering Feature

### Context

A new website release adds an ordering feature with approved requirements:

- Customers can add in-stock products to their cart.
- Total amount is calculated from price and quantity.
- Orders of 1,000,000 VND or more qualify for free shipping.
- Successful payment creates one order and stores the transaction ID.
- Declined payment must not be recorded as paid.

The cycle objective is to verify critical functional flows before release. The payment gateway sandbox is available; production access is not granted to QA.

### Tasks

1. State the objective, scope, and three priority risks for the plan.
2. Select one test condition for each requirement.
3. Design a test case for the exact free-shipping threshold value.
4. List the tasks required during test implementation before execution.
5. Suppose the sandbox times out and the real response cannot be evaluated; which status should be recorded and how should the limitation be reported?
6. After fixing a duplicate order creation defect, what needs to be retested and regression tested?
7. List the contents required in the completion report.

### Suggested Analysis

**1. Plan**

- Objective: confirm cart, total calculation, shipping fee, and payment flows meet approved requirements.
- Scope: website on supported browsers; cart; pricing; shipping fee; order creation; payment result handling; transaction ID storage.
- Priority risks: miscalculating total/fees; recording payment status inaccurately; creating duplicate orders or charges.

**2. Test Conditions**

- In-stock products can be added to the cart with accurate quantities reflected.
- Total amount updates correctly when quantities change.
- Orders at the threshold receive free shipping.
- Successful payment creates exactly one order and stores the transaction ID.
- Declined payment does not transition the order status to paid.

**3. Threshold Test Case**

| Field | Content |
| --- | --- |
| ID | ORDER-SHIP-BOUNDARY-01 |
| Preconditions | Shipping rule enabled; valid zone; in-stock product |
| Data | Item subtotal = 1,000,000 VND |
| Steps | Add product, adjust quantity to hit the exact threshold, open checkout |
| Expected | Shipping fee = 0 VND; payment total adds no fee |
| Evidence | Displayed values and fee calculation data from API if available |

Add cases for 999,999 VND and 1,000,001 VND to test both sides of the boundary.

**4. Implementation**

Prepare the build, test accounts, products and inventory, cart data, sandbox, callback configuration, test suite, logs, and data cleanup mechanism. Run a smoke test to verify the environment works.

**5. Sandbox Timeout**

If the result cannot be determined because a dependency is unresponsive, mark the test as **Blocked** per team convention, recording the timestamp, request/correlation ID, and relevant logs. The report must clearly state that real integration was not verified; do not assign Pass or Fail to the product without evidence distinguishing an application defect from an environment issue. A mock may be used to verify some response branches, but limitations must be stated.

**6. Retest and Regression**

- Retest duplicate confirmation submissions to confirm no duplicate orders are created.
- Regression test successful payment, declined payment, timeouts, retries, and status updates.
- Verify consistency across transaction ID, order, and total amount.
- Check impact on notifications and dependent components if changes touch related areas.

**7. Completion Report**

Include build, scope, sandbox environment, executed tests, Pass/Fail/Blocked/Not run counts, open defects, retest results, untested production areas, residual risks, and the owner of the release decision.

## 16. Common Pitfalls When Operating the Process

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Creating a plan and never updating it | Plan no longer reflects actual changes and blockers | Monitor continuously; update scope and schedule under control |
| Skipping analysis and writing tests from vague requirements | Expected results rely on guesswork | Clarify basis, conditions, and risks before designing |
| Designing tests without preparing environment/data | Tests become blocked or results are hard to reproduce | Prepare testware, verify environments, and run smoke tests |
| Counting only executed tests | Unknown whether critical risks were tested | Track traceability, coverage, and unexecuted portions |
| Merging Blocked into Fail or Pass | Report misrepresents the actual issue | Define statuses clearly and record root causes |
| Fixing bugs without retesting | Unknown whether the specific defect is actually resolved | Re-run failed tests and save evidence |
| Retesting without regression | Side effects may escape | Select regression tests based on change scope and risk |
| Closing a test cycle with unrun tests unreported | Decision-makers miss evidence limitations | List not-run/blocked items, reasons, and residual risks |
| Assuming test completion equals release | Decision roles become confused | Hand over evidence; authorized stakeholder decides |
| Storing testware without versions or links | Hard to reproduce, audit, and maintain | Record IDs, versions, environments, and traceability |

## 17. Knowledge Self-Check

**Question 1.** What are the seven common activity groups in a test process?

**Answer:** Test planning; monitoring and control; analysis; design; implementation; execution; test completion.

**Question 2.** Why do monitoring and control occur continuously?

**Answer:** Because progress, risks, environments, requirements, and execution results can change. The team must track reality and adjust promptly to stay on target and control risks.

**Question 3.** Which activity answers "what to test," and which answers "how to test"?

**Answer:** Test analysis identifies the conditions to test; test design determines how to test through techniques, test cases, data, and expected results.

**Question 4.** Preparing accounts, data, environments, and grouping tests belongs to which activity?

**Answer:** Primarily test implementation. Identifying environment needs can start during planning and be refined during analysis/design.

**Question 5.** Should a test that cannot run because the sandbox is down be marked Pass, Fail, or Blocked?

**Answer:** Blocked per appropriate convention, with the cause and evidence recorded. There is no basis to conclude the product Passes or Fails that check.

**Question 6.** Why does test completion not equate to release?

**Answer:** Test completion consolidates and hands over evidence and states residual risks. The release decision also depends on risk tolerance and organizational authority.

**Question 7.** Why must build version and environment be recorded in reports?

**Answer:** Because results are only meaningful under the conditions in which they were executed. Versions and environments enable reproduction, comparison, and understanding of evidence boundaries.

## 18. Summary

A test process organizes activities into an interconnected workflow, while remaining iterative and adaptable:

- **Planning** defines objectives, scope, approach, schedule, resources, and criteria.
- **Monitoring and control** track reality, detect deviations, and drive adjustments.
- **Analysis** examines the basis and identifies test items, conditions, and risks.
- **Design** translates conditions into test cases, data, and expected results.
- **Implementation** prepares suites, procedures, environments, data, and tools.
- **Execution** runs tests, compares results, logs evidence, reports defects, retests, and runs regressions.
- **Completion** evaluates exit criteria, summarizes, hands over, archives, and captures lessons learned.

Outputs from each activity become inputs for others. Process quality relies on a trustworthy basis, clear scope, risk-based prioritization, suitable environments, and honest reporting.

An effective process does not measure success solely by test case counts or Pass rates. It enables the team to answer: **what was tested, based on what basis, with what evidence, what remains untested, and who is accountable for deciding on the residual risk**. This forms the foundation for designing test cases, preparing data/environments, executing manual or automated tests, and evaluating coverage in the subsequent sections of **VALIDATION_TESTING_FUNDAMENTALS**.

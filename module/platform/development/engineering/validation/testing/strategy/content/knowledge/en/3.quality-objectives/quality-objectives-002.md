# Distinguishing Testing Objectives from Defect-Fixing or Product-Improvement Objectives

## Lesson Objectives

In the VALIDATION_TESTING_STRATEGY, an activity may relate to testing, defect fixing, and product improvement, yet these three types of objectives answer three different questions. Testing aims to gather evidence and provide information about quality or risk. Defect fixing aims to eliminate the cause preventing software from meeting expected behavior. Product improvement aims to increase the value or usability of the product according to an identified need.

Without a clear distinction, a team might use test case counts as a measure of defect-fixing success, treat a new feature request as a bug, or end testing without a decision on residual risk. This lesson helps teams define the right objective, choose appropriate evaluation criteria, and coordinate the three activities into a traceable workflow.

After this lesson, learners can:

- Distinguish testing objectives, defect-fixing objectives, and product-improvement objectives.
- Turn an issue or request into an evaluable objective.
- Select appropriate evidence and metrics for each type of objective.
- Classify test findings as defects, improvement requests, or accepted risks.
- Define how to perform retesting, regression testing, and change validation after a fix or improvement.

## 1. Why Distinguish the Three Types of Objectives?

In a project, activities often follow one another in sequence. A tester executes a scenario, observes an incorrect result, and logs a defect; a developer fixes the code; the product team proposes a change for a better experience; the tester verifies the fix and evaluates the impact of the change. Because they appear in the same workflow, these objectives are easily lumped together into a generic phrase like "improve quality."

Such a generic objective is insufficient to manage work. It does not tell us:

- What does the team need to learn, and what evidence is required?
- Which behavior is wrong relative to agreed requirements or contracts?
- What new value do users need beyond current behavior?
- Who decides the acceptable level of risk?
- What conditions allow closing the activity or shipping the change to users?

Distinguishing objectives helps the team choose the right methods and criteria. A test run can successfully fulfill its objective of providing information even if it discovers many defects. A fix can resolve the reported defect without proving that functionality elsewhere is unaffected. An improvement can be technically deployed successfully yet fail to deliver the value users need. Therefore, each type of objective must be defined and evaluated separately.

## 2. What Is a Testing Objective?

A **testing objective** describes what the team wants to achieve through testing activities: evaluating a quality attribute, verifying a requirement, uncovering risks, informing a release decision, or checking that components work together properly.

Testing produces evidence. Evidence can be pass/fail results, defect reports, logs, performance metrics, security analysis results, screenshots, session recordings, or comparisons against acceptance criteria. The team uses that evidence to understand the product's state and decide the next step.

A well-defined testing objective typically includes these components:

1. **Subject and scope:** the feature, component, version, environment, or business flow to inspect.
2. **Claim to evaluate:** which requirement, business rule, quality attribute, or assumption needs verification.
3. **Risk to reduce:** what could happen if that claim does not hold.
4. **Evidence to collect:** which checks, data, observations, or results will support the evaluation.
5. **Completion criteria:** coverage level, pass/fail conditions, or acceptance thresholds for making a decision.

For example, instead of writing "test the payment feature," the team can set a specific objective: "Verify that totals, taxes, and fees are calculated accurately according to agreed rules for primary order types, and that transactions are not recorded twice when users submit duplicate requests." This objective specifies the scope, the claim to check, and the risk to mitigate.

### 2.1. Common Testing Objectives

| Objective | Testing Question to Answer | Usable Evidence |
|---|---|---|
| Requirement verification | Does the product or component meet specified specs, designs, and defined rules? | Unit, integration, API contract test results, and requirement traceability. |
| Usage validation | Does the solution meet real user needs and actual usage patterns? | Acceptance testing, user testing, business reviews, and structured feedback. |
| Functional evaluation | Do business flows and rules produce correct results? | Results across input data, expected outputs, and boundary cases. |
| Quality attribute evaluation | Do performance, security, accessibility, reliability, or compatibility meet thresholds? | Measurements, specialized reports, and checks on representative environments and devices. |
| Defect and risk detection | Are there unwanted behaviors or conditions that could cause failure? | Reproducible defects, logs, exploratory testing results, and initial root-cause analysis. |
| Change and regression checking | Does the new change work properly, and does it break existing behavior? | Defect retesting, regression test suites, and before/after result comparisons. |
| Release decision support | Is the available evidence sufficient for authorized stakeholders to approve a release? | Test status reports, open defects, residual risks, and approved exceptions. |

These objectives can coexist within a test plan. However, the primary objective of each activity should be clearly stated to choose the right depth of testing and reporting format.

### 2.2. Testing Is Not Defect Fixing

Testers can detect and describe a defect, but executing test cases does not fix the root cause in source code or configuration by itself. Test results typically show that a condition failed, whereas fixing requires analyzing why that condition occurred and modifying the appropriate components.

Testing also does not prove that software is completely defect-free. Passing results only show that the tested cases met criteria within specific scope, data, and environments. Teams need to combine testing with risk analysis, reviews, operational monitoring, and user feedback for a more complete picture.

## 3. What Is a Defect-Fixing Objective?

A **defect-fixing objective** describes the desired outcome when resolving an incorrect behavior or a cause behind an incorrect behavior. A defect is typically identified when actual results differ from requirements, acceptance criteria, interface contracts, business rules, or committed behavior.

A defect-fixing objective needs to clarify:

- What incorrect behavior was observed and under what conditions does it occur?
- What is the required correct behavior, and based on which requirement source or decision?
- To what extent has the root cause or failure mechanism been identified?
- What change will fix the defect, and which components could be affected?
- What evidence confirms the defect is resolved without introducing severe regressions?

Example: "When a customer applies a discount code to an order containing tax-exempt items, the system incorrectly calculates tax on the discounted portion against the rules. Fix the calculation to comply with approved tax rules while ensuring totals, invoices, and transaction data remain consistent." The defect-fixing objective focuses on restoring correct behavior.

### 3.1. Basic Steps in Defect Fixing

1. **Intake and confirmation:** check whether the report includes sufficient version, environment, data, reproduction steps, actual results, and expected results.
2. **Triage and prioritization:** assess severity, scope of impact, likelihood, user impact, and urgency.
3. **Root-cause investigation:** reproduce the defect, inspect logs, trace data flows, review related changes, and identify trigger conditions.
4. **Fix the cause:** update relevant code, configuration, data, or processes; avoid merely masking symptoms while the underlying cause remains.
5. **Retesting:** re-run the previously failed case to confirm the incorrect behavior no longer occurs under the described conditions.
6. **Regression testing:** check related flows to detect unintended side effects of the fix.
7. **Evidence-based closure:** record the fixed version, test results, evidence, and decision to close or continue monitoring.

Defect fixing may include preventive measures to avoid recurrence, such as adding input validation, improving exception handling, adding automated tests, or fixing design rules. If changing how the product behaves goes beyond committed requirements, the team should log that part as a separate improvement objective.

### 3.2. Measuring Defect-Fixing Success

Defect-fixing success is evaluated by restored behavior and post-fix risk. Appropriate evidence includes:

- The original reproduction case now passes according to expected results.
- The identified cause is addressed and regression-guarding tests are in place.
- Related flows pass appropriate regression testing.
- No new severe defects appear within the affected scope.
- The reopen rate or rate of defects sharing the same root cause decreases over time.

The number of defects closed in a sprint is not enough to prove fix quality. A defect might be closed as non-reproducible, duplicate, not a defect, or accepted as a risk; those statuses must be distinguished in reports.

## 4. What Is a Product-Improvement Objective?

A **product-improvement objective** describes new value or positive change that the product needs to deliver to users, customers, or the organization. Improvements can relate to functionality, user experience, performance, accessibility, configurability, reliability, operating costs, or support workflows.

Unlike defect fixing, an improvement does not necessarily stem from behavior violating an existing requirement. A product may work strictly according to specification while users still need a faster, clearer, or better-suited way to accomplish new work.

Example: "Reduce checkout completion time for returning customers by allowing saved payment methods to be stored securely and confirming orders in fewer steps, while maintaining authentication and data protection requirements." This objective targets the outcome received by users along with quality boundaries that must be preserved.

### 4.1. Characteristics of a Good Improvement Objective

- **Grounded in need:** backed by user feedback, usage data, business goals, or operational issues.
- **Describes expected value:** states what users or the organization will be able to do better.
- **Has evaluation metrics:** specifies output or outcome metrics, current baseline if known, and target to achieve.
- **States quality boundaries:** security, privacy, accessibility, reliability, and compatibility must be maintained.
- **Defines scope and audience:** specifies affected users, platforms, business flows, and versions.

Example of a measurable objective: "Among pilot users, reduce median form completion time from 4 minutes to under 3 minutes without lowering the successful submission rate or increasing validation errors." Metrics must be measured under comparable conditions with sufficient data to avoid drawing conclusions from an overly small sample.

### 4.2. Testing an Improvement

An improvement still needs testing. The testing objective here is to provide evidence that the new capability meets requirements, achieves the expected outcome, and does not degrade quality in related areas.

For example, when adding search autocomplete:

- Functional testing verifies suggestions match keywords and authorized visible data.
- Performance testing evaluates response times with large datasets or high concurrent users.
- Security testing verifies users do not see data outside their access permissions.
- User testing evaluates whether suggestions help find content faster or create noise.
- Regression testing confirms existing search still works properly when users disable or do not use suggestions.

Test results indicate whether the improvement satisfies the stated conditions. Post-release usage metrics reveal whether the actual benefit materializes in the operating environment. Both types of evidence complement each other.

## 5. Comparing the Three Types of Objectives

| Dimension | Testing Objective | Defect-Fixing Objective | Product-Improvement Objective |
|---|---|---|---|
| Primary question | What do we need to know about quality or risk? | Which incorrect behavior needs to be resolved? | What value or experience needs to be elevated? |
| Starting point | Requirements, risks, changes, assumptions, or decisions needing evidence. | Discrepancy between actual behavior and committed behavior. | New needs, feedback, usage data, or product opportunities. |
| Direct output | Evidence and information for decision-making. | Root cause addressed and correct behavior restored. | New capability or experience delivered. |
| Evaluation criteria | Test scope, evidence reliability, pass/fail conditions, and residual risk. | Reproducible defect resolved, regressions controlled. | User value, product metrics, and quality guardrails. |
| Role of testing | Design and execute checks, analyze results, communicate risks. | Reproduce, retest, regression test, and provide evidence for the fix. | Verify new requirements, evaluate quality, and support impact measurement. |
| Example | Verify order totals are calculated accurately per rules. | Fix incorrect tax application for a specific order type. | Streamline the checkout flow for returning customers. |

The three types of objectives are interrelated but do not replace one another. A testing objective can lead to logging a defect to fix or providing evidence that an improvement succeeded. Both defect-fixing and improvement objectives can require multiple testing activities to confirm results.

## 6. Distinguishing Defects, Improvement Requests, and Accepted Risks

Not all negative feedback is a software defect. A request may be classified differently depending on contracts, specifications, acceptance criteria, and product decisions.

| Situation | Potentially Appropriate Classification | Basis to Check |
|---|---|---|
| A feature returns results different from approved requirements. | Defect to investigate and fix. | Requirements, acceptance criteria, version, and reproduction steps. |
| Users want an extra filter not included in the current scope. | Improvement request or new feature. | Product scope, user needs, and roadmap priority. |
| The system works per functional spec, but response time fails the committed performance threshold. | Quality defect or performance issue to resolve. | SLO/SLA, agreed thresholds, measurement environment, and representative load. |
| The system works per spec, but users find the workflow has too many steps. | Experience improvement opportunity. | User research, journey data, and experience goals. |
| An edge case has low probability, limited impact, and no economical solution yet. | Residual risk that may be conditionally accepted. | Risk assessment, approver, mitigation measures, and review deadline. |

Classification must be based on evidence and agreements, not on how the reporter phrased the title. If expected behavior is unclear, the team must clarify requirements with authorized stakeholders before concluding whether it is a defect or an improvement.

### 6.1. Questions to Support Classification

1. Is there a requirement, acceptance criterion, or contract describing expected behavior?
2. Does the current result violate what was committed?
3. If there is no violation, does the proposal create new value or improve outcomes for users?
4. Is there reproduction evidence, operational data, or user feedback supporting the assessment?
5. Who has the authority to confirm scope, priority, and acceptable risk levels?

If answers are not clear enough, mark the item as needing clarification. Do not turn a new requirement into a defect just to boost priority, and do not reclassify a defect violating a commitment as an "improvement" to avoid fixing it.

## 7. Linking the Three Objectives in a Workflow

An effective workflow ensures testing evidence leads to appropriate decisions and then confirms the outcomes of those decisions.

~~~mermaid
flowchart TD
    A[Ask question or receive feedback] --> B[Identify requirements and expected behavior]
    B --> C[Test and collect evidence]
    C --> D{What do results show?}
    D -->|Violates requirement| E[Log and prioritize defect]
    D -->|Meets requirement, new need exists| F[Evaluate improvement request]
    D -->|Insufficient evidence| G[Clarify or run additional tests]
    E --> H[Investigate and fix root cause]
    H --> I[Retest and regression test]
    F --> J[Define improvement value and criteria]
    J --> K[Develop change]
    K --> L[Test functionality and quality]
    I --> M[Evaluate evidence and residual risk]
    L --> M
    G --> C
    M --> N{Conditions met?}
    N -->|Yes| O[Decide to release or close work]
    N -->|No| P[Continue work or accept risk with authority]
~~~

The workflow above can be adapted to the development model. In Agile workflows, triage, testing, and feedback can occur within each iteration. In phase-gated workflows, activities may be grouped by milestones while still maintaining traceability from requirements to evidence and decisions.

### 7.1. Minimum Records Needed for Traceability

To avoid confusion, each work item should link to appropriate information:

- Original requirement or feedback source.
- Item type: testing objective, defect, improvement, or risk requiring decision.
- Scope, version, environment, and priority level.
- Expected criteria and available evidence.
- Accountable owner and decision maker when needed.
- Related source code or configuration changes.
- Retest, regression test, or improvement validation results.
- Final status, residual risk, and closure rationale.

Not every item needs the exact same set of fields. For example, a testing objective may not yet tie to a code change; an improvement may need post-release product metrics; a defect requires reproduction steps and affected versions. What matters is that the information is sufficient for others to understand the decision and re-verify the evidence.

## 8. Writing Clear and Evaluable Objectives

An objective should express the desired outcome, scope, and validation method. Avoid overly broad statements like "test more thoroughly," "fix to make it stable," or "make the product better." These statements do not establish completion conditions.

### 8.1. Testing Objective Template

~~~text
[Testing Objective]
Subject/scope: ...
Claim or attribute to evaluate: ...
Risk to reduce: ...
Evidence to collect: ...
Completion/passing criteria: ...
Limitations and residual risk: ...
~~~

Example: "Evaluate the order lookup API's ability to handle 500 concurrent requests in a representative environment. Collect p95 latency, error rate, and resource utilization. The objective passes when p95 latency is below 800 ms and error rate is under 0.5% in the agreed load scenario." Thresholds in the example are illustrative assumptions; projects must set thresholds based on actual needs and commitments.

### 8.2. Defect-Fixing Objective Template

~~~text
[Defect-Fixing Objective]
Incorrect behavior and reproduction conditions: ...
Correct behavior per reference basis: ...
Root cause or cause hypothesis: ...
Planned change: ...
Retesting: ...
Regression scope: ...
Closure conditions: ...
~~~

Example: "When a user submits the form twice due to a slow connection, the system creates two duplicate requests. Ensure the same request ID creates only one business record, retest the duplicate submission scenario, and regression-test normal form submission flows."

### 8.3. Improvement Objective Template

~~~text
[Product-Improvement Objective]
User/need: ...
Expected value: ...
Scope of change: ...
Current baseline and target metrics: ...
Quality boundaries to maintain: ...
Pre-release validation method: ...
Post-release evaluation method: ...
~~~

Example: "Help support agents find customer records faster with filters by status and update date. The target is to reduce median record lookup time by 20% in a controlled trial, without exposing unauthorized records and without increasing query errors."

## 9. Selecting Metrics Appropriate to Each Objective

Metrics must reflect what the objective intends to achieve. Do not use a single metric across all three types of objectives if its meaning differs.

| Objective Type | Appropriate Metrics or Evidence | Metrics Easily Misinterpreted When Used Alone |
|---|---|---|
| Testing | Percentage of requirements/risks with evidence; pass/fail results; test stability; response times; defects found by severity. | Total test cases or pass rate without considering scope and test quality. |
| Defect fixing | Defect reopen rate; resolution time by severity; recurring defects with the same root cause; retest and regression results. | Closed defect count or lines of code changed. |
| Product improvement | Task completion rate; execution time; adoption; conversion rate; satisfaction feedback; operational cost or efficiency. | Number of features released or feature clicks without measuring actual value. |

Key measurement considerations:

- Define calculation methods, data sources, time windows, and user segments before comparing.
- Use a baseline when evaluating improvement levels.
- Track guardrail metrics, such as error rates, when optimizing speed or conversion.
- Segment data by version, platform, or user group if aggregates hide issues.
- Avoid incentivizing metric gaming. For example, a goal to reduce reported defects can push teams to close bugs prematurely or avoid logging hard-to-reproduce defects.

## 10. End-to-End Example: Improving the Checkout Flow

Suppose an online store receives feedback that some orders display inconsistent totals after applying a discount code.

**Phase 1 — Testing Objective:** The testing team verifies how the system calculates item prices, discounts, taxes, shipping fees, and checkout totals according to approved business rules. The dataset includes regular orders, orders with tax-exempt items, percentage discount codes, fixed-amount discount codes, and orders whose value equals the eligibility threshold. The objective is to determine which conditions produce discrepancies and provide reproducible evidence.

**Phase 2 — Defect-Fixing Objective:** Results show that the system applies discount and tax calculation order incorrectly for one order type. The team fixes the calculation rule, retests the data that reproduced the defect, and runs regression tests on related order cases. Closure criteria are that order totals and invoice data align with approved rules, with no discrepancies appearing in regression cases.

**Phase 3 — Product-Improvement Objective:** Through journey analysis, the team finds users frequently navigate back to the cart page to verify the discount code's effect. The team proposes updating the total in real time and clearly explaining the discount breakdown. This is an experience improvement provided the old behavior already met committed requirements. The improvement objective could be increasing the rate of users accurately understanding their total before confirming, without increasing latency or failed transactions.

**Phase 4 — Testing the Improvement:** The team checks the accuracy of updated amounts, invalid code states, synchronization between cart and checkout steps, performance during repeated updates, accessibility, and regression flows. Post-release, the team tracks checkout completion rates, cart abandonment rates, and support feedback to evaluate benefits.

This example shows how a single finding can branch into multiple types of work, yet each piece of work still needs its own objective and criteria. Fixing the calculation restores a commitment; displaying clearer information creates new value; testing provides evidence for both.

## 11. Common Confusions

- **Treating "finding many bugs" as the sole objective of testing:** testing also evaluates requirements, quality attributes, and risks to support decisions. A test cycle finding zero bugs still provides useful evidence if the scope and methods are sound.
- **Assuming testers are responsible for fixing every bug:** testers are responsible for describing and providing evidence; investigating, fixing, and prioritizing require collaboration across relevant roles.
- **Closing a defect immediately when code changes:** proper retesting and regression testing are needed before concluding behavior is restored.
- **Calling every new desire a bug:** compare against committed requirements and scope. New needs generally belong in the improvement backlog.
- **Equating improvement with adding features:** improvements can also mean lowering latency, increasing accessibility, reducing steps, or cutting operational costs.
- **Using pass rate as the sole evidence:** pass rate does not indicate which critical cases went untested, whether data was representative, or whether tests are reliable.
- **Measuring improvements by released feature count:** check whether users achieve better outcomes and whether guardrail metrics are maintained.
- **Ignoring residual risks:** not every issue can be resolved immediately; if accepting a risk, involve an authorized owner with rationale, mitigations, and a review deadline.

## 12. Objective Review Checklist

Before starting work, verify:

- [ ] The objective is clearly defined as gathering evidence, fixing a discrepancy, or creating new value.
- [ ] Requirements, expected behavior, or user needs have a clear reference basis.
- [ ] Scope, version, subjects, and related risks are stated.
- [ ] Completion criteria fit the type of objective.
- [ ] Evidence and metrics to collect are defined in advance.
- [ ] There is an accountable owner and authorized decision maker when needed.
- [ ] For a fix, retest cases and regression scope are defined.
- [ ] For an improvement, expected value, baseline, and guardrail metrics are defined.
- [ ] Residual risks and exceptions are documented, approved, and scheduled for review.

## Conclusion

Testing objectives produce evidence to understand quality and risk; defect-fixing objectives restore correct behavior per commitments; product-improvement objectives create additional value for users or the organization. The three objectives support each other but require separate completion criteria. By identifying the right type of objective, teams can select appropriate activities, evidence, metrics, and decisions while maintaining clear traceability from the initial issue to the final outcome.

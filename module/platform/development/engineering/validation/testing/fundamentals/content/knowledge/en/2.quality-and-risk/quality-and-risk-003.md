# Distinguishing Quality Assurance, Quality Control, and Testing

In a software project, the three terms **Quality Assurance (QA)**, **Quality Control (QC)**, and **Testing** are often used interchangeably. This easily leads to an ineffective setup: every quality issue is handed off to "the QA team" at the end of the project, while requirements remain unclear, designs go unreviewed, and major risks go unidentified.

This lesson places these three concepts in their proper positions within software testing fundamentals. Learners will understand which activities build confidence in the **process of creating the product**, which activities **evaluate the product and work outputs**, and which activities use **testing techniques** to gather information about quality. From there, learners learn how to coordinate activities to prevent errors, detect deviations early, and make risk-based decisions.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain QA, QC, and Testing in terms of objectives, evaluation targets, methods, and concrete outputs.
2. Classify common tasks such as standardizing processes, reviewing requirements, checking build results, writing test cases, executing tests, and analyzing defects.
3. Describe the relationship between QA, QC, Testing and **verification** and **validation**.
4. Construct an example combining QA, QC, and testing for a feature carrying business risk.
5. Select appropriate quality indicators and release criteria rather than treating test count or bug count as the sole metric.

## 2. First: What Is "Quality"?

Software has quality when it meets agreed requirements **and** fits actual usage needs in its context. Quality is not merely "runs without errors": an application might calculate totals accurately yet be so slow that users abandon carts, or have an attractive UI while leaking personal data.

For example, an e-commerce checkout feature may simultaneously require:

| Aspect | Quality Question |
|---|---|
| Functional correctness | Are subtotals, promotions, shipping fees, and order statuses accurate? |
| Reliability | When the network flickers or users click twice, does the system create duplicate transactions? |
| Security | Are data and access rights controlled as required? |
| Performance | Does the system handle expected traffic within an acceptable time? |
| Usability | Do error messages help users correct mistakes and complete their order? |
| Maintainability | Are discount rule changes easy to control without causing regressions? |

Quality emerges from decisions throughout the product lifecycle. Thus, we need **problem prevention**, **output suitability evaluation**, and **testing to provide evidence**.

## 3. Three Core Concepts

### 3.1. QA – Quality Assurance

**Quality Assurance** is the part of quality management focused on providing **confidence that quality requirements will be fulfilled**. In software development, QA typically focuses on organizing, standardizing, monitoring, and improving processes to reduce the likelihood of producing poor-quality products.

The characteristic QA question is: **"Have we established and followed sufficiently reliable ways of working to produce a product that meets requirements?"**

Examples:

- Defining entry criteria for requirements: clear, consistent, testable, with boundary examples.
- Establishing review processes for requirements, design, and code; defining roles and approvers.
- Defining the **Definition of Done** for an item, including testing and defect-handling evidence.
- Building guidelines to manage test environments, test data, changes, and requirement traceability.
- Auditing process execution; conducting root-cause analysis on escaped production defects and improving workflows.
- Guiding teams to use risk analysis to decide how deeply to test.

**Typical outputs:** quality policies, processes, standards, checklists, completion criteria, improvement plans, and compliance audit results.

QA is usually **proactive/preventive**, though it does not occur only before coding. After an incident is recorded, QA also plays a role in adjusting processes to reduce recurrence.

### 3.2. QC – Quality Control

**Quality Control** is the part of quality management focused on **evaluating whether specific outputs meet quality requirements** and detecting non-conformities to address. QC targets can include requirements documents, designs, source code, builds, features, or deployed products.

The characteristic QC question is: **"Does this work output conform to defined criteria, and what evidence demonstrates it?"**

Examples:

- Reviewing a specification document to detect two conflicting business rules.
- Inspecting source code against correctness and maintainability criteria.
- Checking build reports, static analysis, test results, open defects, and acceptance criteria attainment.
- Checking a release candidate against agreed checklists and quality conditions.
- Auditing migrated sample data to verify integrity rules are satisfied.

**Typical outputs:** inspection/review results, discrepancy lists, defect reports, conformance evidence, acceptance decisions, or rework requests.

QC is **detective and evaluative**, yet it is neither limited to the end of a project nor solely manual. Reviewing a document right after requirements are drafted is also a form of quality control on an intermediate deliverable.

### 3.3. Testing – Software Testing

**Software Testing** is the set of activities used to evaluate the quality of a test object and discover information about remaining defects, deviations, and risks. Testing can include planning, analyzing the object, designing test cases, preparing data/environments, executing, evaluating results, and reporting.

The characteristic Testing question is: **"Under selected conditions, what behaviors and attributes does the software or document exhibit, and do those results match expectations?"**

Testing has two notable forms worth distinguishing:

- **Static testing:** examining work products without executing the program, such as requirements reviews, design reviews, or checking code with static analysis tools.
- **Dynamic testing:** executing software with specific inputs and conditions, then comparing actual results against expected results; applicable to both functional behavior and non-functional attributes.

Testing can be **manual**, **automated**, or a combination. Running an automated test suite is only part of the overall testing process; writing many scripts does not guarantee the right risks were selected for testing.

**Typical outputs:** test conditions, test cases, test data, test scripts, execution logs, pass/fail results, defect reports, coverage metrics, and residual risk assessments.

Testing is often **a key means of QC**. However, early testing activities also support **prevention**: when testers analyze requirements and point out missing scenarios before coding, teams avoid creating defects from the start.

> **Note on Industry Job Titles:** Titles such as "QA Engineer," "QC Engineer," or "Tester" do not have fixed boundaries across companies. In some places, "QA" is the blanket title for the testing group; elsewhere, QA owns processes, QC owns output evaluation, and Testers execute tests. Always distinguish the **nature of the activity** rather than inferring solely from job titles.

## 4. Direct Comparison

| Criterion | QA – Quality Assurance | QC – Quality Control | Testing |
|---|---|---|---|
| Primary goal | Build confidence in how work is organized and executed to satisfy quality requirements | Determine whether outputs meet quality criteria and identify deviations | Evaluate the test object, uncover defects, and provide information on behavior/risk |
| Primary focus | Process system, standards, responsibilities, capabilities, improvement activities | Documents, source code, products, results, and quality evidence | Requirements, designs, components, integrations, systems, and attributes under test |
| Typical question | "Is our way of working reliable and actually followed?" | "Does this output meet the criteria?" | "What happens under these test conditions?" |
| Common methods | Standardization, training, process audits, prevention, continuous improvement | Reviews, inspections, criteria checks, measurements, accept/reject | Risk analysis, test case design, static/dynamic testing, bug reporting |
| Timing | Before, during, and after development | At creation and handoff points of outputs, including very early stages | Can start as soon as requirements exist; continues across levels and after changes |
| Evidence | Standards, checklists, process execution records, improvement actions | Review/inspection results, discrepancy logs, quality decisions | Test cases, logs, execution results, defect reports, coverage |
| Example | Require every discount change to include threshold and limit examples | Review spec and find missing rounding rules | Execute cart tests right at the maximum discount cap |

### Relationship Between the Three Concepts

A helpful mental model:

~~~text
Project Quality Management
├── QA: build confidence in processes and ways of working
└── QC: evaluate the quality of outputs
    └── Testing: a key set of evaluation techniques/activities
~~~

This diagram shows a **common grouping of activities**, not a mandatory organizational rule. Both QA and QC belong to quality management; many quality management systems consider QC part of a broader QA system. Real-world activities overlap: a **requirements review** is both checking document quality (QC) and potentially static testing; mandating requirements reviews and improving the review process is a QA activity.

Classify tasks by **the objective, target, and evidence of the action**, rather than forcing every task into a single label.

## 5. Running Scenario: Checkout Promo Code

A team develops a feature to apply promo code **SAVE10** to a shopping cart. The specification clarifies:

- Valid code gives **10% off item subtotal before shipping fee**.
- Maximum discount is **100,000 VND**.
- Shipping fee is added after the discount and is not discounted.
- Total and discount amounts are calculated in whole VND; fractional discount amounts are **rounded down (floor)**.
- Expired codes do not apply; within one checkout session, the code cannot be applied twice.

Calculation rule when valid:

~~~text
giam_gia = min(floor(tien_hang * 0.10), 100000)
phai_tra = tien_hang - giam_gia + phi_giao_hang
~~~

When the code is invalid, discount equals 0. This rule serves as the **test oracle**: the source used to determine expected results for checks. In real projects, an oracle may be a business contract, legal rule, approved calculation model, or trusted reference system.

### 5.1. What Does QA Do in This Scenario?

Before coding, the team establishes working rules for all money-impacting features:

1. Requirements must state calculation rules, applicability conditions, boundary cases, and examples with expected results.
2. BA/PO and tech leads must jointly review rules; disagreements are resolved before implementation.
3. Changes to price calculation must include unit tests, order-system integration tests, and code reviews.
4. Test data includes valid, expired, and cap-boundary carts; refund or order-edit operations must undergo impact analysis.
5. Changes deploy to production only with test evidence and residual risk sign-off from an authorized owner.

This is **QA**, because the team establishes and enforces preventive/confidence-building measures for high-risk changes. QA alone cannot guarantee every pricing case is bug-free.

### 5.2. What Does QC Do?

Once requirements, designs, and builds exist, the team evaluates **those concrete outputs**:

- Spec review: does it state whether the 10% applies to item subtotal or shipping too? Are rounding rules specified? Is there an example at the 1,000,000 VND threshold?
- Code review: is the max cap applied in the right order? Can duplicate requests apply the code twice?
- Build inspection: have test reports, logged deviations, open defect severities, and acceptance criteria been met?
- Sample reconciliation: does the total saved to the order match the displayed amount and the amount sent to the payment gateway?

QC outcomes may be rework requests, release blocks, or conditional acceptance based on approved risks.

### 5.3. What Does Testing Do?

Testers select scenarios representing normal behavior, boundary cases, invalid inputs, and high-consequence risks.

| Test ID | Conditions and Data | Expected Result | Purpose |
|---|---|---|---|
| T01 | Subtotal 800,000 VND, shipping 30,000 VND, valid SAVE10 | Discount 80,000 VND; payable **750,000 VND** | 10% rule and shipping exclusion |
| T02 | Subtotal 1,000,000 VND, shipping 30,000 VND, valid SAVE10 | Discount 100,000 VND; payable **930,000 VND** | Exact max discount boundary |
| T03 | Subtotal 1,500,000 VND, shipping 30,000 VND, valid SAVE10 | Discount capped at 100,000 VND; payable **1,430,000 VND** | Does not exceed cap |
| T04 | Subtotal 800,000 VND, shipping 30,000 VND, expired SAVE10 | No discount; payable **830,000 VND** with clear message | Invalid condition |
| T05 | Subtotal 999,999 VND, shipping 0 VND, valid SAVE10 | Discount 99,999 VND via floor rounding; payable **900,000 VND** | Rounding and near-boundary |
| T06 | Same code submitted twice nearly concurrently in one checkout session | No double discount; final total reflects single application | Duplicate/concurrency risk |

A test case also needs **preconditions**, concrete actions, data, actual results, and evidence. For instance, describing T03 in Gherkin format:

~~~gherkin
Feature: Apply discount at checkout

  Scenario: Discount does not exceed 100,000 VND
    Given the cart subtotal is 1500000 VND
    And shipping fee is 30000 VND
    And code SAVE10 is valid
    When the customer applies code SAVE10
    Then the discount is 100000 VND
    And total payable is 1430000 VND
~~~

For unit-level automated testing, an equivalent check might look like:

~~~python
def tinh_tien_phai_tra(tien_hang, phi_giao_hang, ma_hop_le):
    giam_gia = min(tien_hang * 10 // 100, 100_000) if ma_hop_le else 0
    return tien_hang - giam_gia + phi_giao_hang


def test_giam_gia_khong_vuot_tran():
    assert tinh_tien_phai_tra(1_500_000, 30_000, True) == 1_430_000


def test_ma_het_han_khong_duoc_giam():
    assert tinh_tien_phai_tra(800_000, 30_000, False) == 830_000
~~~

This is **illustrative logic and unit test code**, not a simulation of the entire application. Specifically, the variable **ma_hop_le** only represents the code validation outcome; separate integration tests are needed for expiration timestamps, usage eligibility, cross-service sync, and concurrent request handling. Passing calculation unit tests does not prove the entire checkout flow passes.

### 5.4. If Wrong Pricing Is Found, Which Concepts Apply?

Suppose a developer mistakenly thinks the 10% discount applies **on top of shipping too**:

1. **Error (human mistake):** the implementer misunderstood the calculation rule.
2. **Defect (flaw):** the code uses subtotal plus shipping as the discount base.
3. **Failure (runtime misbehavior):** for suitable inputs, the software returns a lower total than expected.

Testing T01 can expose the failure; QC logs and verifies the defect; QA examines **why** a critical rule was misunderstood and whether requirements reviews, test oracles, or checklists need improvement.

This chain is just one example: not every error produces a defect, and not every defect manifests as a failure on every execution. **Finding no failures in executed tests does not prove the product has no defects.**

## 6. QA, QC, Testing, and Verification / Validation

Two frequently paired concepts are:

- **Verification:** evaluating whether a work product satisfies requirements/specifications designated for that phase. Memorable question: **"Are we building the product right according to the specification?"**
- **Validation:** evaluating whether the product satisfies intended usage needs in real contexts. Question: **"Are we building the right product that users need?"**

| Activity | Specific Purpose | Which Lens Can View It? |
|---|---|---|
| Review discount formula against approved specification | Verify design/code against requirements | QC; can also be static testing |
| Run T01–T05 and compare against expected results | Verify software behavior against rules | Testing (dynamic testing), while also supplying QC evidence |
| Let merchants trial the checkout flow on real business cases | Validate product fits usage needs | Validation via acceptance testing and user feedback |
| Mandate peer review of all monetary rules before coding | Improve process confidence | QA |

**Verification/validation describe evaluation purpose; QA/QC/Testing describe how quality activities are managed and performed.** They are distinct, overlapping lenses. An acceptance test suite both verifies acceptance criteria and helps validate user needs; you do not need to force every technique into a single box.

## 7. Coordinating the Three Activities Across the Lifecycle

To avoid dumping quality responsibility at the end of the project, define questions and evidence at each stage:

| Stage | What QA Supports | What QC Evaluates | What Testing Executes |
|---|---|---|---|
| Initiation & requirements clarification | Testable requirement standards, review processes, risk analysis | Check requirements for clarity, consistency, and verifiability | Analyze test conditions, boundary cases, join reviews |
| Design & coding | Review standards, change control rules, CI environment quality | Review design/code, check standards and static analysis results | Unit tests, component tests, static testing |
| Integration & release readiness | Defect management workflow, entry/exit criteria, traceability, decision authority | Check evidence against release conditions, identify deviations | Risk-based integration, system, regression, security/performance tests |
| Post-release | Root cause analysis, process updates, recurrence prevention | Evaluate incidents, escaped defect trends, real quality metrics | Reproduce bugs, write regression tests, verify patches |

### 7.1. Using Risk to Decide Testing Depth

Not every path needs the same number of test cases. A simple practice is prioritizing by **likelihood** and **impact if wrong**, combined with ease of detection and user importance.

| Risk | Potential Consequence | QA / QC / Testing Approach |
|---|---|---|
| Wrong total or double discount | Financial loss, reconciliation mismatch, trust erosion | QA mandates financial rule reviews; QC audits outputs and evidence; Testing focuses on boundaries, integration, concurrency |
| Expired code still accepted | Promotional budget leakage | Clarify timezone and cutoff; inspect design; test before/at/after cutoff |
| Confusing error messages | Users abandon checkout | Set copy and usability criteria; UI review; usability testing with users |
| Secondary label shifted by a few pixels | Minor annoyance, minimal business impact | Inspect visuals appropriately; prioritize below severe functional risks |

This is **relative prioritization**, not an exact probability calculation. If regulations or contracts mandate testing a requirement, do not skip it just because the team rated the risk low.

### 7.2. Entry, Exit Criteria, and Quality Gates

A team can agree on:

**Before implementation starts:** discount rules are approved, hand-calculated examples exist, expiration cutoffs are clear, and integration dependencies are identified. Defining/maintaining criteria is part of QA; checking if the spec meets criteria is QC.

**Before system testing:** environment and data are ready, build version matches, dependent services have deterministic behavior, and test oracles are locked. Testers document assumptions/environment so results are reproducible.

**Before release:** high-priority test cases are executed and passed; critical money-related defects are closed unless risk is accepted by an authorized owner per policy; reconciliation evidence is complete and untested scope is explicitly stated. QC evaluates output conformance, QA ensures the decision process was followed, and Testing supplies factual data.

Avoid vague criteria like "testing done" or "zero bugs." State **which scope was tested, under what conditions, with what outcomes, and which risks remain**.

## 8. Who Is Responsible for Quality?

Quality is a shared responsibility, even if an organization has a dedicated QA/QC/Tester group:

| Role | Typical Contributions |
|---|---|
| Product Owner / Business Analyst | Define needs, business rules, acceptance criteria; resolve ambiguities |
| Developer | Testable design, code reviews, unit/integration tests, defect fixing and prevention |
| Tester / Test Engineer | Risk analysis, test design and execution, data/environment prep, reporting results and risks |
| QA / Quality Lead | Support quality management system, test strategy, traceability, process audits, and improvement |
| DevOps / Operations / Security | Ensure build/deploy controls, environment stability, operational monitoring, and security risk control |
| Release Approver | Weigh quality evidence, business impact, and accept risks within authority |

In small teams, one person may wear multiple hats. What matters is clearly assigned ownership and evidence-backed decisions.

### 8.1. Measuring the Right Things to Improve

Indicators can help, provided their limitations are understood:

| Lens | Reference Indicators | Interpret Carefully |
|---|---|---|
| QA | % of requirements reviewed pre-dev; time to fix root causes; adherence to key processes | "Following the process" does not automatically prove the product fits needs |
| QC | Rework rate on deliverables; critical discrepancies caught in reviews; escaped post-release defects | Defect counts depend on product size/churn and detection capability |
| Testing | Requirement and risk coverage; high-priority test status; flaky test rate; defects found by impact | High test pass rate or high code coverage does not guarantee business correctness |

For example, **95% code coverage** only indicates that the corresponding lines were executed as measured by the tool; it does **not** say assertions are good, results are right, or high-risk scenarios are covered. Similarly, "ran 200 test cases" means little if those tests missed miscalculations at the max cap.

Combine **leading indicators** (such as early requirement clarification, test oracle quality) with **lagging indicators** (such as production incidents, escaped bugs, and user impact).

## 9. Common Misconceptions

| Statement | Why Inaccurate | Better Understanding |
|---|---|---|
| "QA is simply the person who runs tests" | Confuses job title with scope of work | QA builds confidence in processes; a QA Engineer may also execute tests directly |
| "QC only happens at the end of the project" | Misses catching mistakes in docs/designs | QC evaluates any deliverable that has quality criteria |
| "QC and Testing are identical" | QC also covers inspecting/reviewing/evaluating many other deliverables | Testing is a vital group of activities often falling within QC scope |
| "Testing is just running the app" | Ignores analysis, design, static reviews, and reporting | Testing encompasses both static and dynamic activities |
| "Automating everything ensures quality" | Automation repeats whatever was scripted, including incomplete tests or wrong oracles | Select the right risks, design right checks, and maintain trustworthy tests |
| "Finding no bugs means there are no bugs" | Finite datasets and conditions cannot prove absence of defects | Test results provide bounded evidence supporting residual risk assessment |
| "QA owns quality for the whole team" | Ignores product, design, operations, and release decisions | The whole team owns quality; each role provides a specific layer of control |

## 10. How to Identify an Activity in Practice

When assigned a quality-related task, ask three questions in order:

1. **Are we establishing, monitoring, or improving ways of working to increase confidence?** If yes, the focus is QA.
2. **Are we checking a specific output against quality criteria to accept or request fixes?** If yes, it is QC.
3. **Are we analyzing, designing, or executing checks on an object to uncover information about behavior, deviations, and risks?** If yes, it is Testing; this activity may simultaneously serve QC.

Classification examples:

- "Mandate every payment requirement include arithmetic examples before coding" → **QA** (standard/process).
- "Read the spec and spot a miscalculated 10% example" → **QC**, and potentially **static testing** if conducted as a review with testing goals.
- "Test a 1,500,000 VND cart to confirm the 100,000 VND cap" → **Dynamic testing**, providing evidence for **QC**.
- "Analyze escaped monetary bugs, update review checklists, and retrain" → **QA improvement**, informed by QC/Testing data.

### Checklist for a New Feature

- [ ] Functional and non-functional requirements are clear with an accountable approver.
- [ ] Risks impacting money, data, security, availability, and users are identified.
- [ ] Quality criteria exist for requirements, design, code, and releases.
- [ ] Mechanisms exist for reviewing/improving ways of working (QA) and inspecting outputs (QC).
- [ ] Test conditions, data, environments, and determinable expected results exist (Testing).
- [ ] Primary flows, invalid inputs, boundaries, and dependency interactions are covered per risk.
- [ ] Defects include reproduction steps, expected/actual, environment, impact, and evidence.
- [ ] Release decisions rely on actual status and residual risks, not test execution counts alone.

## 11. Practice

**Exercise 1 – Classify Activities.** Consider the following actions:

1. The team establishes a rule that requirements must have acceptance criteria before sprint start.
2. A reviewer catches two conflicting expiration timestamps in the specification.
3. A tester uses boundary data at expiration to verify the system rejects the code.
4. After an incident, the team adds a timezone review step to requirement refinement.
5. The release manager checks quality reports against release readiness criteria.

**Answer Guide:** (1) QA; (2) QC, potentially static testing; (3) Dynamic testing, also supplying QC evidence; (4) QA improvement; (5) QC. A single action can serve multiple lenses simultaneously when goals and techniques overlap.

**Exercise 2 – Design Quality Measures.** A product begins awarding loyalty points on order completion. There is a risk users receive double points when the system receives duplicate payment notifications. Propose:

- One **QA** measure to reduce the chance requirements and design miss duplicate notifications.
- One **QC** activity applied to the design or build.
- Two **test cases** including inputs/conditions and expected results.

**Reference Solution:** QA adds a mandatory idempotency review rule for all transaction-recording operations; QC reviews the transaction ID key design and checks build evidence; Testing executes (a) valid notification sent once → points awarded once and (b) same notification ID sent repeatedly/concurrently → total points increase only once. Duplicate-handling behavior, key storage, and network conditions must be clarified in the spec so the oracle is unambiguous.

## 12. Takeaway

**QA** focuses on organizing work to build confidence that quality can be achieved. **QC** evaluates concrete deliverables against quality criteria. **Testing** applies testing activities and techniques—from static reviews to dynamic execution—to gather information on defects, behavior, and risk; it is typically a major component of QC.

These three activities complement each other. For every feature, ask **how to prevent mistakes**, **how to evaluate outputs**, and **which conditions to test for reliable evidence**. Answers should be driven by the consequences of system failure, not solely by test counts or the name of the responsible department.

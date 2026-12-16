# Reviewing Requirements, Designs, Source Code, and Test Cases

A billing bug can originate in many places: requirements do not specify whether shipping fees are discounted; the design places the formula in the wrong component; source code includes the shipping fee in the discount base; or a test case uses a shipping fee of 0 and therefore misses the discrepancy. If a team waits until the application runs to find bugs, mistakes introduced in documents or designs can propagate across multiple stages.

**Review** is the activity of examining a work product through structured reading, analysis, and discussion to detect issues before or outside software execution. Subjects can be requirements, acceptance criteria, designs, API contracts, source code, configurations, test cases, test data, and operational documentation. Review is a form of **static testing**: participants evaluate the work product without needing to run the software being examined.

This lesson belongs to the **Static and Dynamic Testing** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Its focus is organizing purposeful reviews, distinguishing review types, defining roles, applying checklists tailored to each document type, logging and tracking findings, and understanding how reviews coordinate with tool-based static analysis and dynamic testing.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain what a review is and why reviews belong to static testing.
2. Distinguish reviews, static analysis, and dynamic testing.
3. Select a review type appropriate for the objective, risk, work product type, and available time.
4. Describe the steps of preparation, individual review, finding discussion, rework, and follow-up.
5. Identify the roles of author, reviewer, moderator/facilitator, scribe/recorder, and manager.
6. Apply checklists to review requirements, designs, source code, and test cases.
7. Classify findings, record evidence, and track resolution without jumping to the conclusion that every comment is a defect.
8. Evaluate the limitations of reviews and combine them with static analysis, unit tests, integration tests, and system tests.

## 2. What Are Reviews and Static Testing?

**Review** is the evaluation of a work product by one or more people to find deviations, omissions, risks, inconsistencies, or improvement opportunities. Participants can read independently, ask questions, check against checklists, and discuss findings.

**Static testing** is testing activity performed on work products without executing the software. Review is a key method of static testing. In addition to human-conducted reviews, static testing can also use tools to analyze code, configurations, or structured documents.

Examples:

- Reading requirements and discovering the phrase "fast response" lacks a measurable threshold.
- Reviewing a state diagram and realizing an order can transition from CANCELLED to PAID without a rule.
- Reviewing code and spotting an incorrect comparison operator in a condition.
- Reviewing a test case and noticing the expected result was copied from the application's actual result.

In these examples, reviewers can detect issues without running the application.

### 2.1. Distinguishing Reviews, Static Analysis, and Dynamic Testing

| Activity | Object / How It Is Performed | Example | Type of Evidence |
|---|---|---|---|
| **Review** | Humans read and evaluate work products against objectives/checklists | Reviewing requirements, designs, code, test cases | Review comments, findings, minutes, and decisions |
| **Static analysis** | Tools or systematic analysis inspect products without running the functionality under evaluation | Linting, type checking, detecting unused variables, dangerous data flows | Analysis reports, rule IDs, finding locations |
| **Dynamic testing** | Executing software or components under specific conditions and comparing actual vs. expected | Unit tests, API tests, system tests | Test runs, logs, responses, actual results |

The three activities complement each other. Tools can detect certain syntax errors or dangerous code patterns but do not fully understand business intent. Reviewers can spot missing rules in requirements but cannot prove runtime behavior. Dynamic tests demonstrate behavior under tested conditions but do not guarantee every branch is covered.

### 2.2. Why Are Reviews Valuable?

Reviews can:

- Detect defects before they are implemented or integrated.
- Reduce rework costs by addressing problems close to where they were created.
- Align understanding across product, BA, architect, developer, tester, and operations.
- Uncover contradictions among requirements, designs, code, and tests.
- Share domain knowledge, standards, and rules within the team.
- Improve maintainability, testability, and documentation.
- Provide evidence that a work product has been evaluated.

Reviews are not merely about finding the author's mistakes. A good review helps the team understand the product better, make evidence-based decisions, and improve overall quality.

### 2.3. Reviews Do Not Guarantee a Defect-Free Product

Reviews have limitations:

- Reviewers may not fully understand the business domain.
- Checklists may miss critical scenarios.
- Documentation may be accurate on paper while the software executes differently.
- Some defects only surface at runtime, under load, under concurrency contention, or when external dependencies fail.
- Overly long or unfocused reviews can cause participants to overlook findings.

Therefore, review results must be combined with static analysis, dynamic testing, risk-based testing, and appropriate operational evidence.

## 3. When Should Reviews Be Held?

Reviews are useful whenever a work product is stable enough to evaluate, especially before a subsequent decision such as approving requirements, finalizing design, merging code, releasing test cases, or deploying.

| Timing | Work Product | Review Objective |
|---|---|---|
| Needs discovery | Problem statement, user journey, prototype | Are needs clear and is the solution suitable for target users? |
| Requirements analysis | Requirements, user stories, acceptance criteria | Are they clear, complete, consistent, prioritized, and verifiable? |
| Design | Architecture, sequence/state diagrams, API contracts | Are data flows, permissions, states, errors, and resilience sound? |
| Coding | Source code, migrations, configurations | Is the logic correct, readable, secure, and compliant with conventions? |
| Test design | Test conditions, test cases, test data, oracles | Do test cases test the right risks and are expected results justified? |
| Release preparation | Release notes, runbooks, deployment configs | Can it be deployed, monitored, and rolled back as planned? |
| Post-incident | Incident report, root cause analysis, corrective actions | Do root causes and preventive actions have sufficient evidence? |

Not every change needs a formal review meeting. A small modification can be reviewed in a pull request; a requirement with high impact on money, access permissions, or data may require a cross-functional review with minutes and clear decisions.

## 4. Common Review Types

Organizations may name or tailor processes differently. The types below describe commonly encountered levels of structure.

### 4.1. Informal Review

This is a lightweight, low-ceremony type—for example, a colleague reading a document, asking the author about a code snippet, or leaving comments on a pull request.

**Suitable when:**

- Changes are small, low risk, or need quick feedback.
- The team needs to clarify understanding before holding a formal review.
- The work product is still evolving and will be updated continuously.

**Note:** even when informal, significant findings should still be recorded and addressed. Verbal comments should not serve as the sole evidence for high-impact decisions.

### 4.2. Walkthrough

The author presents the work product, explaining its goals, processing flows, and decisions; participants ask questions, offer comments, and identify unclear areas.

**Suitable when:**

- Knowledge or context needs to be transferred to the team.
- Documentation/design is complex and participants benefit from hearing the author explain it.
- Multiple perspectives are desired during the discussion.

**Strengths:** helps share knowledge and expose differing assumptions.

**Risks:** if participants only listen to the author present, they may do less independent checking. Send materials ahead of time, ask participants to prepare questions, and allocate time for concrete findings.

### 4.3. Technical Review

People with relevant expertise evaluate the work product to determine its fitness against requirements, standards, architecture, or technical solutions. The author may participate to explain and respond.

**Suitable when:**

- Reviewing architecture, API contracts, data designs, or security mechanisms.
- Making technical decisions affecting multiple components.
- Aligning on trade-offs, standards, or error-handling approaches.

Technical reviews require clear criteria and scope. A review session should not turn into a debate over personal preferences without justification in requirements, risks, or standards.

### 4.4. Inspection

Inspection is a structured review type with a high degree of formality. It typically has clear roles, entry/exit criteria, individual preparation, finding logging, classification, and fix tracking.

**Suitable when:**

- Work products are critical or high risk.
- Review records and strict traceability are required.
- The organization requires a formal control process per internal or external standards.

Inspection does not mean everyone reads the document for the first time in a long meeting. Independent reading and finding discovery prior to the meeting allows meeting time to focus on the issues.

### 4.5. Comparing Review Types

| Type | Formality | Roles / Preparation | Focus | When Suitable |
|---|---|---|---|---|
| Informal review | Low | Flexible, may have no dedicated roles | Fast feedback | Small changes, early clarification |
| Walkthrough | Medium | Author leads, participants prepare questions | Product understanding, knowledge sharing | Business flows/designs needing explanation |
| Technical review | Medium to high | Subject-matter experts, technical criteria | Fitness and technical decisions | Architecture, contracts, security, integration |
| Inspection | High | Explicit roles, process, checklists, and records | Systematic detection, fix tracking | Critical/high-risk products |

Do not assume inspection is always better than informal review. The appropriate type depends on objective, risk, process maturity, and cost.

## 5. Structured Review Process

A common review process can have six steps. Projects may adjust the number of steps while preserving core activities: preparation, evaluation, logging, resolution, and follow-up.

### Step 1 – Planning

Define:

- The work product and version to review.
- Objectives, scope, and evaluation criteria.
- Review type and level of formality.
- Participants, required expertise, and roles.
- Preparation time, review duration, and fix deadlines.
- How findings are logged, classified, and tracked.

For example, reviewing a payment API requires people who understand the business domain, integration architecture, security, and contract ownership. Inviting only people who know code syntax may miss transaction rules.

### Step 2 – Initiation

The author or moderator provides:

- The document/link to the exact version.
- Context, objectives, and out-of-scope items.
- Applicable test basis/standards/checklists.
- Instructions on how to log comments or findings.
- Preconditions for an effective review.

If documentation is missing, incomplete, or the wrong version, the review can be postponed or conclusions limited. Do not review an outdated version and apply the results to a new version without verifying differences.

### Step 3 – Individual Review

Each reviewer reads the work product independently before the discussion. They can:

- Cross-check against requirements or standards.
- Use checklists to inspect easily overlooked points.
- Ask questions about data, states, exceptions, and permissions.
- Mark locations and describe specific findings.
- Distinguish evidenced defects from clarification questions or improvement suggestions.

Independent reading reduces the chance of the entire group being anchored by the author's initial explanation.

### Step 4 – Communication and Analysis

The team examines the findings:

- Verify whether each finding relates to the review objective.
- Clarify evidence, conditions, and consequences.
- Classify findings: defect/anomaly, question, process issue, or improvement suggestion.
- Agree on severity and assignee when sufficient evidence exists.
- Record decisions, remaining disagreements, and items needing further investigation.

The goal is to understand and resolve issues, not to argue to win or blame the author.

### Step 5 – Fix and Rework

The author or assignee:

- Fixes the work product according to decisions.
- Answers questions or adds supporting basis.
- Updates related documents if changes have impact.
- Records what was fixed and links to the finding.

For major changes, re-review the fixes and affected components. Do not close a finding simply because a commit exists; verify the fix meets criteria.

### Step 6 – Follow-up and Closure

The moderator or designated person checks that:

- Findings are resolved or have an explicit acceptance decision.
- Evidence of fixes/re-reviews is stored.
- Open questions have owners and due dates.
- Review exit criteria are met.
- Lessons learned or process issues are recorded if needed.

Closing a review does not mean the product has zero defects. It means **the review activity within the defined scope is complete according to criteria**, with findings and residual risks reported.

### 5.1. Review Flow Diagram

~~~mermaid
flowchart TD
    A["Select product and review objective"] --> B["Prepare materials, criteria, and reviewers"]
    B --> C{"Ready for review?"}
    C -- "No" --> B
    C -- "Yes" --> D["Reviewers read independently"]
    D --> E["Log findings and questions"]
    E --> F["Discuss, classify, and decide"]
    F --> G["Author fixes / supplements"]
    G --> H{"Criteria met?"}
    H -- "No" --> D
    H -- "Yes" --> I["Follow up, store evidence, and close review"]
~~~

## 6. Roles in a Review

One person may assume multiple roles in lightweight reviews; in formal inspections, clear role separation keeps the activity fair and effective.

| Role | Responsibilities |
|---|---|
| **Author/Producer** | Creates the work product, provides context, answers questions, and performs fixes |
| **Review leader/moderator** | Plans, selects participants, keeps scope, and facilitates the review |
| **Reviewer** | Reads independently, cross-checks criteria, logs evidenced findings |
| **Scribe/Recorder** | Logs findings, questions, decisions, assignees, and statuses |
| **Manager/Owner** | Allocates resources, decides risk acceptance, or approves within authority |
| **Domain/Technical expert** | Provides necessary business/technical expertise |

### 6.1. What Skills Does a Reviewer Need?

- Understand the work product and review objective.
- Know the requirements, standards, or rules serving as the basis.
- Possess knowledge relevant to the domain or technology.
- Able to read independently, ask questions, and explain findings.
- Distinguish real issues from personal preferences.
- Communicate respectfully, focusing on the product and risk.

A reviewer does not need to know everything. When encountering issues outside their expertise, log a question and invite the right expert instead of guessing.

### 6.2. Author and Reviewer Share the Same Goal

The author understands the product's intent and context; the reviewer brings an independent perspective. Both aim for a clear, compliant, and maintainable product. Authors should not take comments personally; reviewers should not use reviews to impose personal style without justification.

## 7. Checklist for Reviewing Requirements and Acceptance Criteria

Requirements are often where defects originate before code exists. Checklists help reviewers ask systematic questions rather than merely reading for surface readability.

### 7.1. Clarity and Completeness

- [ ] Each requirement has an ID, source, owner, and version.
- [ ] Actors, triggering events, and preconditions are clear.
- [ ] Inputs specify type, unit, value domain, and mandatory/optional rules.
- [ ] Observable behaviors and results are concretely described.
- [ ] Post-processing states and key side effects are defined.
- [ ] Error branches, timeouts, retries, cancellations, and invalid data are addressed.
- [ ] Vague terms such as "fast," "secure," and "user-friendly" have appropriate evaluation criteria.
- [ ] No contradictions with other requirements, or contradictions have an explicit resolution.

### 7.2. Verifiability and Traceability

- [ ] Acceptance criteria or a reliable source for expected results exist.
- [ ] Test conditions can be identified and test cases designed.
- [ ] Non-functional requirements specify measurement conditions, load, environment, and thresholds.
- [ ] Linked to the need/risk the requirement addresses.
- [ ] Traceable to designs, tests, and acceptance decisions.
- [ ] Assumptions and unresolved questions are logged with an owner.

### 7.3. Example Finding When Reviewing Requirements

Original requirement:

> The system must process payments fast and without duplicates.

Finding:

| Field | Content |
|---|---|
| Location | Payment requirement |
| Issue | "Fast" has no threshold; "without duplicates" does not define duplicate transactions or retry scenarios |
| Risk | Cannot determine expected results for timeout/retry or performance criteria |
| Questions | From when to when is time measured? How is the same idempotency key handled? Do duplicate callbacks create new transactions? |
| Suggested action | Business/architecture owner finalizes thresholds and idempotency rules; update acceptance criteria |

Do not arbitrarily invent a "2-second" threshold or a retry policy without confirmation from an authorized person.

## 8. Checklist for Reviewing Designs and Architecture

Design determines how components interact and where defects can arise. Reviews should examine both normal flows and error conditions.

### 8.1. Architecture and Component Boundaries

- [ ] Each component's responsibilities are clear, with no critical business logic misplaced.
- [ ] Trust boundaries, authentication, and authorization are defined.
- [ ] External dependencies and availability assumptions are documented.
- [ ] Sensitive data flows and storage locations are controlled.
- [ ] Adequate mechanisms exist to observe state via logs/metrics/traces.
- [ ] The design is testable: data creation, time control, dependency isolation, and state reset.

### 8.2. API Contracts and Data

- [ ] Field names, types, units, formats, and nullability are consistent.
- [ ] Version compatibility and schema change rules are clear.
- [ ] Status codes and error structures have consistent semantics.
- [ ] Timeouts, retries, idempotency, and message ordering are defined.
- [ ] Rounding rules, timezones, encodings, and data limits are clear.
- [ ] Handling is defined when dependent services are unavailable or return invalid data.

### 8.3. State, Concurrency, and Recovery

- [ ] Valid states and prohibited state transitions are described.
- [ ] Race conditions and data update ordering are considered.
- [ ] Mechanisms exist to prevent duplicate transactions or lost updates where needed.
- [ ] Behavior after timeout/duplicate callback/partial failure is defined.
- [ ] Recovery, reconciliation, or compensation exists when multiple components do not all succeed together.

### 8.4. Design Review Example

Suppose a ticket booking design consists of reading available seats, then creating a booking. A reviewer asks: **can two concurrent requests both read the seat as available?** If so, the design must specify a mechanism ensuring only one booking is confirmed—such as a unique constraint/atomic transaction or an appropriate locking mechanism.

A finding should not just say "the design has a race condition." Record the location, trigger condition, potential consequence, and questions/proposals needing confirmation. After updating the design, add test conditions for concurrency tests and final state checks.

## 9. Source Code Review Checklist

Code reviews are typically integrated into pull requests or merge workflows. The goal is to inspect logic, safety, readability, and maintainability—not merely whether the code runs.

### 9.1. Correctness and Logic

- [ ] Code implements relevant requirements and acceptance criteria accurately.
- [ ] Boundary conditions use the correct operators and units.
- [ ] Error/exception branches are handled.
- [ ] No unreachable branches or duplicated logic causing behavioral drift.
- [ ] State is updated in the right order without losing data.
- [ ] Data types, nulls, overflows, and arithmetic operations are handled appropriately.

### 9.2. Security and Data

- [ ] Permissions are checked on the authoritative side, without trusting client-submitted data.
- [ ] Queries use parameterization or appropriate safe mechanisms.
- [ ] Outputs are contextually encoded where needed.
- [ ] Secrets are not logged or committed.
- [ ] Sensitive data is protected and accessed only within necessary scope.
- [ ] Errors do not expose stack traces, tokens, or internal information to users.

### 9.3. Maintainability and Testability

- [ ] Variable/function names accurately describe intent.
- [ ] Functions have clear responsibilities and reasonable complexity.
- [ ] Business logic can be tested independently where appropriate.
- [ ] Unit/component tests exist for important branches and boundaries.
- [ ] Tests do not depend on execution order or unintended shared data.
- [ ] Logs/metrics are sufficient for investigation without containing sensitive data.
- [ ] Changes update related documentation/API contracts and migrations.

### 9.4. Example: Reviewing a Discount Calculation Condition

Suppose the specification states a promo code gives 10% off the item amount, capped at 100,000 VND; shipping fees are added after the discount. The following code has a defect:

~~~python
def total_after_discount(item_amount: int, shipping_fee: int) -> int:
    # Bug: shipping fee is included in the discount calculation base.
    discount = min((item_amount + shipping_fee) * 10 // 100, 100_000)
    return item_amount - discount + shipping_fee
~~~

A reviewer can catch this by comparing the formula against the specification. With an item amount of 800,000 VND and shipping fee of 30,000 VND, the code discounts 83,000 VND and returns 747,000 VND, whereas expected is an 80,000 VND discount and a 750,000 VND total.

Corrected version per the assumed specification:

~~~python
def total_after_discount(item_amount: int, shipping_fee: int) -> int:
    discount = min(item_amount * 10 // 100, 100_000)
    return item_amount - discount + shipping_fee
~~~

Code review helps detect flawed logic, but unit tests with positive shipping fees and amounts below the cap are needed to confirm behavior. If only tested with a shipping fee of 0, both formulas could return the same result and the defect would go undetected.

## 10. Checklist for Reviewing Test Cases and Test Data

Reviewing test cases prevents having a large test suite with wrong expected results, data that fails to distinguish behaviors, or key risks left untested.

### 10.1. Basis and Objective

- [ ] Test case links to the correct requirement/risk ID and test basis version.
- [ ] Test objective is clear and understandable in one sentence.
- [ ] Test condition reflects a specific behavior, branch, or risk.
- [ ] Expected result has a reliable oracle, not derived from the product's actual output.
- [ ] Assumptions or open questions are clearly stated.

### 10.2. Preconditions, Data, and Execution Steps

- [ ] Preconditions establish the exact state needed for testing.
- [ ] Data includes representative, boundary, and invalid values per scope.
- [ ] Data genuinely distinguishes correct behavior from plausible faulty implementations.
- [ ] Steps are concrete, sequential, and repeatable.
- [ ] Environment, build, accounts, permissions, and dependencies are specified.
- [ ] Cleanup/reset exists to avoid affecting other tests.

### 10.3. Expected, Actual, and Evidence

- [ ] Expected clearly specifies values, units, states, messages, and related side effects.
- [ ] Actual can be recorded via responses, logs, database, screenshots, or measurements.
- [ ] Test can distinguish PASS, FAIL, BLOCKED, and NOT RUN.
- [ ] Sufficient evidence exists to reproduce and investigate.
- [ ] Test does not check only UI if requirements also involve state or transactions.
- [ ] Priority reflects the consequence if the defect is missed.

### 10.4. Example Finding in a Test Case Review

Original test case:

> Enter SAVE10, click apply, verify total amount is correct.

Finding:

| Field | Content |
|---|---|
| Issue | Missing item amount, shipping fee, code status, and concrete expected result |
| Risk | Not repeatable; data might miss a bug that wrongly discounts shipping fees |
| Improvement | Use item amount 800,000 VND, shipping 30,000 VND, valid code; expected discount 80,000 VND, total 750,000 VND |
| Addition | Add tests for exceeding cap, rounding, expired code, and shipping fee of 0 |

Reviews do not just polish wording. They evaluate whether the test can genuinely detect real discrepancies.

## 11. Logging and Classifying Findings

Not every comment is a defect. Classification helps the team know what needs fixing, what needs a decision, and what is merely a suggestion.

| Finding Type | Meaning | Example |
|---|---|---|
| **Defect/anomaly** | Work product fails to meet requirements, standards, or applicable rules | Discount formula includes shipping fee |
| **Question/clarification** | Missing information or points needing explanation from an authority | Unclear at what exact timestamp a code expires |
| **Inconsistency** | Two parts of documents/designs/code describe or behave differently | API contract says amount is in VND, client interprets it as thousands of VND |
| **Risk/concern** | A condition exists that could lead to problems and needs further investigation | Retries have no limit and impact is unclear |
| **Improvement suggestion** | Proposal to improve without necessarily being a mandatory violation | Rename function for better readability |
| **Process issue** | Problem in how work products are created, reviewed, or managed | No owner assigned for acceptance criteria decisions |

A finding should describe:

1. **Location:** file, section, line, diagram, or test ID.
2. **Condition/context:** when the issue occurs or why there is a risk.
3. **Evidence:** wording, flow, code snippet, or analysis output.
4. **Reference criterion:** which requirement, rule, standard, or checklist item.
5. **Impact:** what could happen if unaddressed.
6. **Action:** fix, clarify, investigate, accept, or log as improvement.
7. **Assignee and status:** owner, due date, and follow-up result.

### 11.1. Finding Template

| Field | Example |
|---|---|
| Finding ID | REV-PRICE-004 |
| Review artifact | pricing_service.py, specific commit version |
| Location | Function total_after_discount |
| Type | Defect/anomaly |
| Criterion | REQ-PRICE-01: do not discount shipping fees |
| Description | Formula uses item_amount + shipping_fee as the discount calculation base |
| Evidence | With 800,000 VND and 30,000 VND, formula yields 83,000 VND discount instead of 80,000 VND |
| Impact | Total amount lower than specification, reconciliation mismatch |
| Action | Fix formula; add unit test with positive shipping fee |
| Owner/status | Assigned person; Open → Fixed → Verified |

Values in this template are illustrative. Never record tokens, passwords, payment details, or raw personal data in findings.

### 11.2. Severity and Priority

- **Severity** describes the degree of impact if the issue occurs.
- **Priority** describes the order of resolution given current resources, deadlines, and risks.

A finding may have high severity, while its resolution priority depends on release conditions, exploitability, and mitigations. Do not assign levels by gut feeling alone; use project classification criteria and record the rationale.

## 12. Facilitating an Effective Review

### 12.1. Limiting Scope and Duration

Reviewing an overly long document in one session can reduce focus. Split by:

- Module/component or section.
- Business flow.
- Risk or requirement.
- Changes in a pull request.
- Work product type.

Send documents ahead of time, cap the amount of content per review, and state criteria clearly. If a major structural flaw is found, pause and request foundational rework before doing detailed reviews.

### 12.2. Focus on the Product, Not Judging People

Review language should describe behavior or evidence:

- Write: "This condition does not handle when timestamp equals expiration time; requirement R-01 specifies rejection at that boundary."
- Avoid: "You wrote the time logic very sloppily."

Good comments indicate location, basis, and impact. If unsure, ask a question rather than asserting.

### 12.3. When Should a Review Stop?

A review can conclude or pause when:

- The scope has been examined against criteria.
- Findings are logged and assigned owners.
- Blocker issues are routed for resolution.
- The document needs major rework and further detailed review is premature.
- Time has expired; the remainder is scheduled or explicitly noted as unreviewed.

Do not mark an entire product "reviewed" if only a portion was examined. Record the actual scope and limitations.

## 13. Metrics and Improving Review Activities

Measurements help teams spot bottlenecks and improve how reviews are run, not mechanically rank individuals.

| Metric | Interpretation | Questions to Ask When Interpreting |
|---|---|---|
| **Review coverage** | Share of work products/risks in scope that have been reviewed | Are critical areas missing qualified reviewers? |
| **Finding density** | Number of findings per unit of content/product size | Where are findings concentrated by artifact type or process? |
| **Defect removal effectiveness** | Proportion of issues caught before moving to the next phase or release as defined by the team | Are certain defects repeatedly appearing only after integration/production? |
| **Review turnaround time** | Time from review request to completion | Are reviews slow due to large scope, lack of reviewers, or missing docs? |
| **Rework rate** | Amount of work needing modification after review | Which requirements, standards, or guidelines need improvement? |
| **Review participation** | Engagement level of appropriate reviewers | Are business, security, or operations perspectives missing? |

Metrics require defined formulas, samples, and measurement windows. High finding density does not necessarily mean a better reviewer; input quality might be low or review scopes might differ. Few findings also do not prove a good product if checklists are weak or reviewers lack expertise.

## 14. Coordinating Reviews with Dynamic Testing and Development Workflows

Reviews and dynamic testing answer different questions:

| What Reviews/Static Testing Can Detect | What Dynamic Testing Must Supplement to Confirm |
|---|---|
| Requirement missing expiration rules | Run before, at, and after expiration boundaries once the oracle is finalized |
| Design missing seat contention handling | Send two concurrent requests, check final state in inventory/booking |
| Code calculating wrong discount base | Unit/integration tests with positive shipping fees and below-cap data |
| Test case lacking concrete expected result | Execute the case once the oracle and data are finalized |
| API contract missing retry rules | Test timeouts/duplicate callbacks in an integration environment |
| Permission configuration potentially too broad | Test access with real roles/accounts in an authorized environment |

### 14.1. A Coordinated Workflow Loop

~~~mermaid
flowchart LR
    A["Requirements"] --> B["Requirements review"]
    B --> C["Design and design review"]
    C --> D["Code + review + static analysis"]
    D --> E["Unit / component tests"]
    E --> F["Integration / system tests"]
    F --> G["Evaluate evidence"]
    G --> H["Fix and re-review"]
    H --> D
~~~

This loop can iterate per story or change. Reviews help prevent defects early; dynamic tests confirm behavior under runtime conditions; test results in turn provide feedback to improve requirements, designs, and checklists.

### 14.2. Example from Review Finding to Test

1. Requirements review detects that whether shipping fees are discounted is undefined.
2. Product/BA confirms shipping fees are not discounted and updates acceptance criteria.
3. Design review specifies that the pricing service must calculate discounts on item amount.
4. Code review spots a function adding shipping fee into the discount base.
5. Unit test with item amount 800,000 VND and shipping 30,000 VND confirms expected discount of 80,000 VND.
6. Integration test verifies consistency across API, cart, and quote.
7. Regression tests cover thresholds, expired codes, and zero-shipping cases.

Each step produces a different kind of evidence. Do not skip reviews just because unit tests exist; nor conclude code is right just because a review yielded no comments.

## 15. Practice Exercises

### Exercise 1 – Choosing a Review Type

A new API specification defines payment flows, callbacks, timeouts, and retries. Which review type is appropriate? Who should participate and why?

**Hint:** a technical review can be suitable, with an architect, payment developer, integration tester, security specialist, and domain expert. If the system is high-risk or requires formal records, inspection can be applied to critical contract/design sections. A walkthrough can supplement so the author can explain the flow.

### Exercise 2 – Finding Issues in Requirements

Requirement: "The system sends notifications immediately when an order changes."

Write at least four questions or findings.

**Hint:** how fast is "immediately"; which status changes trigger it; which channels; which recipients; how retries work if the notification service fails; is duplicate prevention implemented; is it measured as sent, delivered, or read; what happens if users disable notifications?

### Exercise 3 – Reviewing a Code Snippet

Specification sets valid quantity from 1 to 99. Review the following condition:

~~~python
def valid_quantity(quantity):
    return quantity >= 1 or quantity <= 99
~~~

**Answer:** Using OR allows many out-of-range values to be accepted. AND is needed:

~~~python
def valid_quantity(quantity):
    return 1 <= quantity <= 99
~~~

In a real system, data type, boolean, null, and input contract also need checking. Unit tests should include 0, 1, 2, 98, 99, 100, and invalid types.

### Exercise 4 – Reviewing a Test Case

A test case states: "Enter promo code, click apply, check total amount is right." List three major gaps and how to fix them.

**Hint:** Missing preconditions/code status, item amount/shipping fee data, concrete expected result, and oracle. Add a valid cart, unexpired code, item amount 800,000 VND, shipping 30,000 VND, expected discount 80,000 VND, and total 750,000 VND per approved specification.

### Exercise 5 – Classifying Findings

Classify the following comments:

1. "Unclear whether expiration timestamp is calculated in UTC or local time."
2. "Discount function includes shipping fee, violating REQ-PRICE-01."
3. "This variable name could be renamed for better readability."
4. "API contract states amount is in VND, UI interprets it as thousands of VND."

**Suggested answers:** (1) Question/clarification; (2) Defect/anomaly; (3) Improvement suggestion if it does not violate conventions; (4) Inconsistency, potentially a defect requiring investigation and fixing.

### Exercise 6 – Reviews and Dynamic Testing

Code review found no bugs in the seat reservation function. Why are integration/concurrency tests still needed?

**Hint:** Contention defects can depend on timing when two requests simultaneously read/write data and on transaction/database mechanisms. Reading code does not replace observing the final state under concurrent load.

## 16. Comprehensive Checklist for Organizing Reviews

- [ ] Work product, version, review objective, and scope are clear.
- [ ] Test basis/standards/checklists match the artifact type.
- [ ] Participants have necessary expertise and clear roles.
- [ ] Materials are sent ahead for independent reading by reviewers.
- [ ] Reviews focus on evidence, requirements, risks, and product quality.
- [ ] Findings specify location, description, basis, impact, and action.
- [ ] Defects, questions, risks, inconsistencies, and improvement suggestions are distinguished.
- [ ] Owners, due dates, and tracking statuses are assigned.
- [ ] Fixes are verified; changes are re-reviewed as needed.
- [ ] Exit criteria exist and unreviewed scope is documented.
- [ ] Review results are linked to tests, defects, and release decisions.
- [ ] Reviews are combined with appropriate static analysis and dynamic testing.

## 17. Key Takeaways

**Review is static testing performed by reading and evaluating work products without executing the software.** Reviews can apply to requirements, designs, source code, test cases, and operational documentation. Common types include informal reviews, walkthroughs, technical reviews, and inspections; choose the type based on objective, risk, and required formality.

An effective review process includes preparation, independent reading, finding discussion, classification, rework, and follow-up. Checklists should match the artifact: requirements must be clear and verifiable; designs must be consistent in flow, data, state, and dependencies; code must have sound logic, security, and maintainability; test cases must have oracles, data, expected results, and repeatability.

Reviews do not replace tool-based static analysis or dynamic testing. Combine approaches to detect issues across stages, record evidence, and feed findings back into development. The goal is to improve the product and reduce risk, not to find people to blame.
